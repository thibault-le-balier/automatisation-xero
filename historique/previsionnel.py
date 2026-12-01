"""Prévisionnel de Bumpslab, calculé à partir de quatre fichiers d'hypothèses tenus à la main (data/historique/) :

  previsionnel_ca.csv           une ligne par client nommé : montant, rythme (trimestre ou ponctuel), probabilité
  previsionnel_commerciaux.csv  une ligne par recrue commerciale : arrivée, départ, coût mensuel chargé, rendez-vous, signature
  previsionnel_charges.csv      une ligne par poste et par période : montant mensuel fixe ou part du chiffre d'affaires
  previsionnel_hypotheses.csv   cycle d'un client signé, part en francs suisses, effectif de base, impôt, Smartketing

Un seul scénario, « Pondéré » : chaque ligne de client compte pour sa probabilité, plus les clients apportés par l'équipe
commerciale. La liste SCENARIOS permet d'en ajouter (nom, fonction appliquée à la probabilité, apport des commerciaux compté
ou non). Montants en euros hors taxes. Appelé par historique.collecte, qui écrit le résultat dans l'Excel.
"""
import csv
from collections import defaultdict

from openpyxl.utils import get_column_letter

from historique import PREV_CA, PREV_CHARGES, PREV_COM, PREV_HYP, mois_entre

SCENARIOS = [("Pondéré", lambda p: p, True)]
COMMERCIAL = "Apport des commerciaux"
CA, CHARGES, IMPOT, TRESO = "Chiffre d'affaires", "Charges", "Impôt", "Trésorerie"
COUTS = {"Stagiaire": "Stagiaires commerciaux", "CDI": "Salariés commerciaux, cotisations patronales comprises"}


def num(s):
    return float(str(s).replace(",", ".").replace(" ", ""))


def rang(m):
    return int(m[:4]) * 12 + int(m[5:]) - 1


def lire(chemin):
    lignes = list(csv.DictReader(open(chemin, encoding="utf-8"), delimiter=";"))
    for i, l in enumerate(lignes, 2):
        if None in l or None in l.values():   # un « ; » dans un commentaire, ou une colonne manquante
            raise SystemExit(f"{chemin.name}, ligne {i} : nombre de colonnes incorrect (pas de point-virgule dans les commentaires)")
    return lignes


def ca_mensuel(ligne, mois):
    """Chiffre d'affaires brut (avant probabilité et conversion) d'une ligne, mois par mois."""
    montant = num(ligne["Montant"])
    if ligne["Rythme"] == "ponctuel":
        return {ligne["Du"]: montant} if ligne["Du"] in mois else {}
    if ligne["Rythme"] != "trimestre":
        raise SystemExit(f"previsionnel_ca.csv : rythme inconnu « {ligne['Rythme']} » pour {ligne['Client']}")
    return {m: montant / 3 for m in mois_entre(ligne["Du"], ligne["Au"]) if m in mois}


def commercial(h, mois, equipe):
    """Chaque recrue présente amène chaque mois (rendez-vous × taux de signature) clients. Un client démarre après le
    délai, suit le profil trimestre après trimestre (POC, plein régime, décrue), puis ne garde qu'un récurrent de support.
    Rend (clients signés, clients en déploiement et en support le dernier mois, chiffre d'affaires par mois)."""
    profil, maintien = [num(x) for x in h["profil_trimestres"].split("|")], num(h["maintenance_trimestre"])
    signes_par_mois = defaultdict(float)
    for p in equipe:
        for m in mois_entre(p["Arrivée"], p["Départ"]):
            if m in mois:
                signes_par_mois[m] += num(p["Rendez-vous par semaine"]) * 52 / 12 * num(p["Taux de signature"])
    out, deploiement, en_maintien = defaultdict(float), 0.0, 0.0
    for c, clients in signes_par_mois.items():
        for m in mois:
            age = rang(m) - rang(c) - int(num(h["delai_mois"]))
            if age >= 0:
                trim = age // 3
                out[m] += clients * (profil[trim] if trim < len(profil) else maintien) / 3
                if m == mois[-1]:
                    deploiement, en_maintien = deploiement + clients * (trim < len(profil)), en_maintien + clients * (trim >= len(profil))
    return sum(signes_par_mois.values()), deploiement, en_maintien, out


def impot(resultat, h):
    if resultat <= 0:
        return 0.0
    plafond = num(h["is_plafond_reduit"])
    return min(resultat, plafond) * num(h["is_taux_reduit"]) + max(0.0, resultat - plafond) * num(h["is_taux_normal"])


def calcule(ops, reste, payer, taux_chf):
    lignes_ca, lignes_ch, equipe, hyp = lire(PREV_CA), lire(PREV_CHARGES), lire(PREV_COM), lire(PREV_HYP)
    h = {r["Clé"]: r["Valeur"] for r in hyp}
    mois = mois_entre(h["horizon_du"], h["horizon_au"])
    trims = mois   # périodes affichées : une colonne par mois
    annees = list(dict.fromkeys(m[:4] for m in mois))
    par_trim = lambda d: [round(d.get(m, 0.0), 2) for m in mois]
    devise = 1 + num(h["part_chf"]) * (taux_chf - 1)   # une part du chiffre d'affaires est saisie en CHF
    signes, deploiement, en_maintien, com = commercial(h, mois, equipe)
    com = {m: v * devise for m, v in com.items()}
    recrues = defaultdict(int)   # mois -> recrues commerciales présentes
    couts = {t: defaultdict(float) for t in dict.fromkeys(p["Type"] for p in equipe)}
    for p in equipe:
        for m in mois_entre(p["Arrivée"], p["Départ"]):
            if m in mois:
                recrues[m] += 1
                couts[p["Type"]][m] += num(p["Coût mensuel"])
    base = num(h["effectif_base"])
    ouverture = (round(sum(o["montant_eur"] for o in ops if o["societe"] == "BUMPSLAB"), 2),
                 round(sum(r["montant_eur"] for r in reste if r["societe"] == "BUMPSLAB"), 2),
                 round(sum(r["montant"] for r in payer if r["societe"] == "BUMPSLAB"), 2))
    groupes = list(dict.fromkeys(l["Groupe"] for l in lignes_ca))
    brut = [sum(ca_mensuel(l, mois).values()) for l in lignes_ca]
    lignes = []
    for nom, proba, avec_com in SCENARIOS:
        ca = {g: defaultdict(float) for g in groupes}
        for l in lignes_ca:
            for m, v in ca_mensuel(l, mois).items():
                ca[l["Groupe"]][m] += v * proba(num(l["Probabilité"])) * devise
        ca[COMMERCIAL] = dict(com) if avec_com else {}
        total = {m: sum(g.get(m, 0.0) for g in ca.values()) for m in mois}
        for g, d in ca.items():
            lignes.append([nom, CA, g, par_trim(d), ""])
        # charges : les lignes d'un même poste s'additionnent ; l'équipe commerciale vient après les deux premiers postes
        postes = {}
        for c in lignes_ch:
            d, notes = postes.setdefault(c["Poste"], (defaultdict(float), []))
            for m in mois_entre(c["Du"], c["Au"]):
                if m in mois:
                    v = num(c["Montant mensuel"]) if c["Montant mensuel"] else num(c["Part du CA"]) * total[m]
                    d[m] += v * ((base + recrues[m]) / base if c["Suit l'effectif"] else 1)
            if c["Commentaire"]:
                notes.append(c["Commentaire"])
        ordre = list(postes.items())
        ordre[min(2, len(ordre)):min(2, len(ordre))] = [
            (COUTS.get(t, t), (d, [f"Coût mensuel chargé de chaque personne présente (voir l'équipe commerciale) ; {sum(p['Type'] == t for p in equipe)} personnes sur la période"]))
            for t, d in couts.items()]
        charges = defaultdict(float)
        for poste, (d, notes) in ordre:
            for m, v in d.items():
                charges[m] += v
            lignes.append([nom, CHARGES, poste, par_trim(d), " ; ".join(notes)])
        resultat = [a - b for a, b in zip(par_trim(total), par_trim(charges))]
        # impôt du mois = impôt sur le résultat cumulé depuis janvier de l'année, moins celui déjà compté
        cumul, deja, impots, annee = 0.0, 0.0, [], None
        for t, r in zip(trims, resultat):
            if t[:4] != annee:   # nouvelle année civile : l'impôt repart de zéro
                cumul, deja, annee = 0.0, 0.0, t[:4]
            cumul += r
            impots.append(round(impot(cumul, h) - deja, 2))
            deja = impot(cumul, h)
        lignes.append([nom, IMPOT, "Impôt sur les sociétés (estimé)", impots,
                       "Calculé sur le résultat de l'année civile ; l'exercice réel va d'octobre à septembre"])
        solde, treso = ouverture[0] + ouverture[1] - ouverture[2], []
        for r, i in zip(resultat, impots):
            solde += r - i
            treso.append(round(solde, 2))
        lignes.append([nom, TRESO, "Trésorerie de Bumpslab en fin de mois", treso,
                       "Départ : banque + reste à encaisser − reste à payer ; chaque mois est supposé encaissé et payé dans le mois"])
    retenu = [[round(sum(x for m, x in ca_mensuel(l, mois).items() if m[:4] == a) * proba(num(l["Probabilité"])) * devise, 2)
               for _, proba, _ in SCENARIOS for a in annees] for l in lignes_ca]
    effectif = [base + recrues[m] for m in mois]
    calc = lambda cle, valeur, note: {"Clé": cle, "Valeur": valeur, "Commentaire": "Calculé : " + note}
    return {"trims": trims, "annees": annees, "lignes": lignes, "ca": lignes_ca, "brut": brut, "retenu": retenu, "charges": lignes_ch,
            "equipe": equipe, "effectif": effectif,
            "hyp": hyp + [calc("taux_chf", taux_chf, "euros pour 1 CHF, dernier taux connu (onglet « Taux CHF »)"),
                          calc("coefficient_devise", round(devise, 4), "multiplicateur appliqué aux montants saisis"),
                          calc("clients_signes", round(signes, 1), "clients signés par l'équipe commerciale sur la période"),
                          calc("clients_en_deploiement_fin", round(deploiement, 1), "clients de l'équipe commerciale encore en déploiement le dernier mois"),
                          calc("clients_en_maintien_fin", round(en_maintien, 1), "clients de l'équipe commerciale passés en support le dernier mois"),
                          calc("ouverture_banque", ouverture[0], "solde du compte Qonto de Bumpslab"),
                          calc("ouverture_a_encaisser", ouverture[1], "onglet « Reste à encaisser »"),
                          calc("ouverture_a_payer", ouverture[2], "onglet « Reste à payer »")]}


def ecrire(wb, feuille, p):
    n, ans = len(p["trims"]), p["annees"]
    par_an = lambda v, a, fin: [x for t, x in zip(p["trims"], v) if t.startswith(a)][-1] if fin else round(sum(x for t, x in zip(p["trims"], v) if t.startswith(a)), 2)
    feuille(wb, "Prévisionnel", ["Scénario", "Section", "Ligne"] + p["trims"] + [f"Année {a}" for a in ans] + ["Commentaire"],
            [[s, sec, lib] + v + [par_an(v, a, sec == TRESO) for a in ans] + [note] for s, sec, lib, v, note in p["lignes"]]
            + [["", "Effectif", "Personnes présentes dans le mois, gérants compris"] + p["effectif"] + [""] * len(ans) + [""]],
            [12, 20, 44] + [10] * n + [12] * len(ans) + [110], {get_column_letter(4 + i): "#,##0.##" for i in range(n + len(ans))})
    feuille(wb, "Prévisionnel CA",
            ["Groupe", "Probabilité", "Client", "Montant", "Rythme", "Du", "Au", "Clients CRM", "Commentaire", "Brut sur la période"]
            + [f"Retenu {s} {a}" for s, _, _ in SCENARIOS for a in ans],
            [[l["Groupe"], num(l["Probabilité"]), l["Client"], num(l["Montant"]), l["Rythme"], l["Du"], l["Au"], l["Clients CRM"],
              l["Commentaire"], round(b, 2)] + r for l, b, r in zip(p["ca"], p["brut"], p["retenu"])],
            [18, 11, 40, 11, 11, 9, 9, 28, 60, 18] + [20] * (len(SCENARIOS) * len(ans)),
            {"B": "0%", "D": "#,##0", **{get_column_letter(10 + i): "#,##0" for i in range(1 + len(SCENARIOS) * len(ans))}})
    feuille(wb, "Prévisionnel commerciaux",
            ["Nom", "Type", "Arrivée", "Départ", "Coût mensuel", "Rendez-vous par semaine", "Taux de signature", "Commentaire"],
            [[e["Nom"], e["Type"], e["Arrivée"], e["Départ"], num(e["Coût mensuel"]), num(e["Rendez-vous par semaine"]),
              num(e["Taux de signature"]), e["Commentaire"]] for e in p["equipe"]], [28, 11, 10, 10, 14, 22, 17, 120], {"E": "#,##0", "G": "0%"})
    feuille(wb, "Prévisionnel charges", ["Poste", "Montant mensuel", "Part du CA", "Suit l'effectif", "Du", "Au", "Commentaire"],
            [[c["Poste"], num(c["Montant mensuel"]) if c["Montant mensuel"] else None, num(c["Part du CA"]) if c["Part du CA"] else None,
              c["Suit l'effectif"], c["Du"], c["Au"], c["Commentaire"]] for c in p["charges"]], [42, 16, 12, 14, 9, 9, 120], {"B": "#,##0", "C": "0%"})
    feuille(wb, "Prévisionnel hypothèses", ["Clé", "Valeur", "Commentaire"],
            [[r["Clé"], r["Valeur"], r["Commentaire"]] for r in p["hyp"]], [26, 20, 100])
