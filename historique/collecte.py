#!/usr/bin/env python3
"""Rassemble les opérations bancaires des deux sociétés et les deals du CRM dans un seul Excel.

    .venv/bin/python -m historique.collecte

Sources (toutes locales, rien n'est modifié) :
  Smartketing, Wise EUR et CHF, 27/07/2024 -> 31/12/2025 : data/smartketing/comptabilite/Declaration 24-25/RELEVES BANCAIRES/
  Smartketing, Wise 2026 : data/smartketing/work/wise_lines.csv (export Wise, lignes et frais séparés)
  Bumpslab, Qonto : data/bumpslab/qonto/transactions.json (python3 -m bumpslab.qonto_snapshot)
  CRM : data/historique/crm_deals.csv
  Refacturations : data/historique/refacturations.csv (dépenses avancées pour un client, à retirer du chiffre d'affaires)
  Étalements : data/historique/etalements.csv (paiements uniques à répartir sur la période qu'ils couvrent)
  Reste à encaisser : data/historique/reste_a_encaisser.csv (ce que les clients doivent encore payer, facturé ou non)
  Reste à payer : data/historique/reste_a_payer.csv (dettes connues non encore payées, par exemple l'URSSAF)

Les montants en CHF sont convertis en euros au taux médian du mois, relevé sur les opérations elles-mêmes.
"""
import csv
import json
import re
import statistics
from collections import defaultdict
from datetime import date, datetime

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from commun import ROOT
from historique import DATA, DEALS, ETALEMENTS, PAYER, REFACTURATIONS, RESTE, XLSX, mois_entre, previsionnel

RELEVES = ROOT / "data/smartketing/comptabilite/Declaration 24-25/RELEVES BANCAIRES"
WISE_2026 = ROOT / "data/smartketing/work/wise_lines.csv"
QONTO = ROOT / "data/bumpslab/qonto/transactions.json"

SK, BL = "SMARTKETING", "BUMPSLAB"

# --- Clients : nom du payeur sur le relevé -> nom du client dans le CRM ---------------------------------------------
CLIENTS = [
    (r"fusion partners", "FUSION PARTNERS"), (r"kidy", "KIDY"), (r"jane ?ai", "JANE"), (r"poncho", "PONCHO"),
    (r"epfl", "EPFL"), (r"stud angels", "STUD ANGELS"), (r"eldy", "ELDY"), (r"^villas", "VILLAS FWI"),
    (r"elalamy", "TORRECCHIA / HELVINA"), (r"universite de lausanne", "UNIL"), (r"la source", "LA SOURCE"),
    (r"jami ?life", "JAMILIFE"), (r"spontis", "SPONTIS"), (r"cigno", "CIGNO"), (r"qiip", "MONEYWALKIE"),
    (r"masteos", "MASTEOS"), (r"glf", "GLF"), (r"digitpro|fondetec", "FONDETEC"), (r"schole", "SCHOLÉ"),
    (r"woofy", "WOOFY"), (r"msolution|trackit", "TRACKIT"), (r"lausanne social wellness", "STUDIO MA"),
    (r"immoneos", "IMMONEOS"), (r"camargue", "CAMARGUE LOISIRS"), (r"suissassur", "SUISSASSUR"),
    (r"cloos", "CLOOS ELECTRONIC"), (r"altadif", "ALTADIF"), (r"etincelle", "L'ETINCELLE"),
    (r"jeremy sciboz", "JEREMY SCIBOZ"), (r"the machines", "THE MACHINES"), (r"xrh|haven", "HAVEN"),
    (r"pulse digital", "PULSE DIGITAL"),
]

# --- Marchands : libellé de carte -> nom lisible -------------------------------------------------------------------
MARCHANDS = [
    (r"facebk|facebook|meta platforms", "Facebook Ads"), (r"google\s*\*?\s*ads", "Google Ads"), (r"tiktok", "TikTok Ads"),
    (r"gsuite|google workspace", "Google Workspace"), (r"google\s*\*?\s*cloud", "Google Cloud"),
    (r"openai|chatgpt", "OpenAI"), (r"anthropic|claude", "Anthropic (Claude)"), (r"cursor", "Cursor"),
    (r"bubble", "Bubble"), (r"supabase", "Supabase"), (r"make\.com", "Make"), (r"framer", "Framer"),
    (r"webflow", "Webflow"), (r"notion", "Notion"), (r"tally", "Tally"), (r"1password", "1Password"),
    (r"figma", "Figma"), (r"skype", "Skype"), (r"swype", "Swype"), (r"sncf", "SNCF"), (r"airbnb", "Airbnb"),
    (r"payoneer", "Payoneer (freelances)"), (r"paypal \*nassimessid", "Nassim Essid (PayPal)"), (r"fiverr", "Fiverr"),
    (r"^total\b|totalenergies", "TotalEnergies"), (r"aprr", "APRR"), (r"linkedin", "LinkedIn"),
    (r"apple\.com|apple store", "Apple"), (r"finotor", "Finotor"), (r"vercel", "Vercel"), (r"railway", "Railway"),
    (r"apollo", "Apollo"), (r"dougs", "Dougs"), (r"urssaf", "URSSAF"), (r"dgfip|finances publiques|sie paris", "DGFIP"),
    (r"revenue commissioners", "Revenue Commissioners"), (r"o1 accounting|01 accounting", "01 Accounting Services"),
    (r"mairie de paris", "Mairie de Paris (stationnement)"), (r"dribbble", "Dribbble"), (r"auchan", "Auchan"),
    (r"repam", "REPAM Assurances"), (r"^clan s", "CLAN Sàrl"), (r"booking\.com", "Booking.com"),
    (r"charon hugo|hugo charon", "Hugo Charon"), (r"le balier thibault", "Thibault Le Balier"),
    (r"sqsp|squarespace", "Squarespace"), (r"autorout|\bdac\b", "Péages d'autoroute"),
]

# --- Catégories de dépenses : le premier motif qui correspond l'emporte --------------------------------------------
IMPOTS, DIRIGEANTS, FREELANCES = "Impôts et cotisations", "Rémunération des dirigeants", "Freelances et sous-traitance"
COMPTA, PUB, LOGICIELS = "Comptabilité et juridique", "Publicité", "Logiciels et abonnements"
VOYAGE, BANQUE, ASSUR = "Déplacements et repas", "Frais bancaires", "Assurances"
MATERIEL, TELECOM, AUTRES = "Matériel", "Télécom", "Autres"
CATEGORIES = [
    (r"revenue commissioners|urssaf|dgfip|finances publiques|sie paris", IMPOTS),
    (r"charon hugo|hugo charon|le balier thibault", DIRIGEANTS),
    (r"o1 accounting|01 accounting|dougs|finotor|legalstart|infogreffe|companies registration", COMPTA),
    (r"facebk|facebook|google\s*\*?\s*ads|tiktok|linkedin job|linkedin ?ads", PUB),
    (r"payoneer|paypal \*nassimessid|fiverr|upwork|malt\b|^clan s|la lost|anastasia popov", FREELANCES),
    (r"repam|alan insurance|hiscox", ASSUR),
    (r"^wise\b|wise bank details|wise card|^qonto$", BANQUE),
    (r"swype|skype|free mobile|yallo|sunrise", TELECOM),
    (r"apple\.com|apple store|hbada|amazon|fnac|ldlc|boulanger|ikea|darty|francetoner", MATERIEL),
    (r"sncf|airbnb|h[oô]tel|booking|^total\b|totalenergies|aprr|vinci|cofiroute|autoroute|parking|bipandgo|uber|sbb|cff|"
     r"easyjet|air france|ryanair|transavia|restaurant|caf[eé]|brasserie|auberge|auchan|migros|coop|carrefour|monoprix|"
     r"franprix|mcdo|burger|starbucks|paybyphone|mairie de paris|navigo|ratp|idf mob|warwick|dong fang|midas|bazg|"
     r"parkingpay|boulang|pizza|sushi|bistro|taxi|tpg|flixbus|blablacar|peage|shell|esso|\bbp\b|avia|relais|appart city|"
     r"wine bar|umamido|fripsquare|matcha|wasabi|lime|bolt\.eu|trainline|hertz|sixt|europcar|getaround|autorout|\bdac\b|"
     r"\bpub\b|wok|pasta|ristorante|denner|casa di|lacustre|country club|garage|holy energy", VOYAGE),
    (r"bubble|supabase|cursor|make\.com|framer|webflow|notion|tally|openai|chatgpt|1password|figma|google|microsoft|"
     r"netaims|flowbite|paddle|dribbble|linkedin|claude|anthropic|vercel|railway|apollo|lemlist|slack|github|canva|"
     r"adobe|zapier|airtable|brevo|o2switch|ovh|namecheap|godaddy|gandi|youdji|neotoria|cohere|rapidapi|saily|mistral|"
     r"elevenlabs|loom|calendly|typeform|zoom|miro|lovable|replit|n8n|resend|twilio|stripe|hostinger|squarespace|"
     r"wix|shopify|envato|freepik|midjourney|perplexity|uxpilot|ux pilot|x corp|twitter|render\.com|heroku|expo|"
     r"sentry|posthog|mixpanel|hubspot|pipedrive|waalaxy|phantombuster|clay|instantly|smartlead|bolt\.new|v0|"
     r"gamma|pitch|descript|capcut|remotion|lemonsqueezy|gumroad|domain|hosting|software|sqsp|writesonic|redactai|mimo|"
     r"duns|insert frame|cloudflare|fireflies|\.io\b|\.ai\b|\.app\b|\.so\b|\.dev\b", LOGICIELS),
]
XERO = {  # compte Xero d'une opération Wise 2026 -> catégorie
    "485": LOGICIELS, "4851": LOGICIELS, "4852": LOGICIELS, "4853": LOGICIELS, "4855": LOGICIELS, "463": LOGICIELS,
    "804": DIRIGEANTS, "825": IMPOTS, "830": IMPOTS, "420": VOYAGE, "493": VOYAGE, "494": VOYAGE, "449": VOYAGE,
    "400": PUB, "489": TELECOM, "404": BANQUE, "412": COMPTA, "4121": FREELANCES,
}
QONTO_CAT = {"transport": VOYAGE, "restaurant_and_bar": VOYAGE, "hotel_and_lodging": VOYAGE, "food_and_grocery": VOYAGE,
             "gas_station": VOYAGE, "tax": IMPOTS, "insurance": ASSUR, "online_service": LOGICIELS, "subscription": LOGICIELS}
WISE_CAT = {"Travel": VOYAGE, "Entertainment": VOYAGE, "Software and web hosting": LOGICIELS, "Marketing": PUB,
            "Contract services": FREELANCES, "Tax": IMPOTS}

ENC, DEP, REMB, FIN, APPORT, AQUAL = ("Encaissement client", "Dépense", "Remboursement", "Produit financier",
                                      "Apport", "À qualifier")


def trouve(regles, texte, defaut=None):
    t = texte.lower()
    return next((v for rx, v in regles if re.search(rx, t)), defaut)


def marchand(brut):
    """Nom lisible d'un marchand de carte : « Sncf-Voyageurs PARIS » -> « SNCF », « Facebk *8n6h… » -> « Facebook Ads »."""
    connu = trouve(MARCHANDS, brut)
    if connu:
        return connu
    s = re.sub(r"\*\s*\S+", " ", brut)                    # codes de transaction
    s = re.sub(r"\s+[A-Z0-9.\-/]{2,}$", "", s.strip())     # ville ou site en majuscules, en fin de libellé
    s = re.sub(r"\s+\d{3,}.*$", "", s).strip(" -*")
    return (s[:1].upper() + s[1:]) if s else brut.strip()


def categorie(nom, defaut=AUTRES):
    return trouve(CATEGORIES, nom, defaut)


def propre(nom):
    """Nom affiché d'un bénéficiaire de virement : alias connu, sinon casse normale (« LILIA BENTAHAR » -> « Lilia Bentahar »)."""
    nom = re.sub(r"\s+", " ", nom).strip()
    connu = trouve(MARCHANDS, nom)
    if connu:
        return connu
    nom = re.sub(r"^(MONSIEUR|EI) | \(?EI\)?$", "", nom, flags=re.I).strip()
    return nom.title() if nom.isupper() or nom.islower() else nom


def ref_facture(texte):
    m = re.search(r"\b(FA?\s?-?\d{2,4}-?\d{3,7})\b", texte or "")
    return re.sub(r"\s", "", m.group(1)) if m else ""


# --- Lecture des trois sources -------------------------------------------------------------------------------------
def wise_2024_2025():
    """Relevés Wise EUR (csv) et CHF (xlsx) fournis à l'expert-comptable pour 2024-2025."""
    lignes = []
    for p in sorted(RELEVES.glob("statement_*.csv")):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            r["ID"] = r.pop("TransferWise ID")
            r["Date"] = datetime.strptime(r["Date"], "%d-%m-%Y").date()
            lignes.append(r)
    for p in sorted(RELEVES.glob("statement_*.xlsx")):
        rows = list(openpyxl.load_workbook(p).active.iter_rows(values_only=True))
        for row in rows[1:]:
            r = dict(zip(rows[0], row))
            r["Date"] = r["Date"].date()
            lignes.append(r)
    out, taux = [], []
    for r in lignes:
        montant, sens, detail = float(r["Amount"]), r["Transaction Type"], r["Transaction Details Type"]
        desc, ref = r["Description"] or "", r["Payment Reference"] or ""
        if r.get("Exchange Rate") and {r["Exchange From"], r["Exchange To"]} == {"EUR", "CHF"}:
            x = float(r["Exchange Rate"])
            taux.append((r["Date"], x if r["Exchange From"] == "CHF" else 1 / x))
        client = ""
        if detail == "CARD":
            nom = marchand(r["Merchant"] or desc)
            nature, cat = (REMB if sens == "CREDIT" else DEP), categorie((r["Merchant"] or desc) + " " + nom)
        elif sens == "CREDIT" and detail == "DEPOSIT":
            nom = (r["Payer Name"] or "").strip()
            if re.search(r"mehedi islam", nom.lower()):       # un freelance qui rembourse un trop-perçu
                nature, cat = REMB, FREELANCES
            else:
                client = trouve(CLIENTS, nom, nom.upper())
                nature, cat = ENC, "Chiffre d'affaires"
        elif sens == "CREDIT" and "cashback" in desc.lower():
            nom, nature, cat = "Wise (rémunération du solde)", FIN, "Produits financiers"
        elif sens == "CREDIT" and detail == "MONEY_ADDED":
            nom, nature, cat = "Alimentation du compte", APPORT, "Apports"
        elif sens == "CREDIT":                                 # virement sortant revenu
            nom = propre(re.sub(r"^Sent money to | \(.*\)$", "", desc))
            nature, cat = REMB, FREELANCES
        else:
            nom = (r["Payee Name"] or re.sub(r"^Paid to ", "", desc)).strip()
            nature = DEP
            cat = categorie(nom + " " + desc, FREELANCES if detail == "TRANSFER" else AUTRES)
            nom = propre(nom)
            if "bipandgo" in desc.lower():
                nom, cat = "Bip&Go (télépéage)", VOYAGE
        out.append({"date": r["Date"], "societe": SK, "compte": f"Wise {r['Currency']}", "montant": montant,
                    "devise": r["Currency"], "contrepartie": nom, "client": client, "categorie": cat, "nature": nature,
                    "libelle": desc, "facture": ref_facture(ref + " " + desc) if nature == ENC else "",
                    "type": detail.lower(), "id": r["ID"]})
    return out, taux


def wise_2026():
    out, taux = [], []
    for r in csv.DictReader(open(WISE_2026, encoding="utf-8")):
        d, devise, nom = date.fromisoformat(r["date"]), r["currency"], r["counterparty"]
        montant = float(r["amount"]) * (1 if r["type"] == "RECEIVE" else -1)
        if r["line"] == "main" and r["orig_currency"] in ("EUR", "CHF") and r["orig_currency"] != devise and float(r["orig_amount"] or 0):
            x = float(r["amount"]) / float(r["orig_amount"])
            taux.append((d, x if devise == "EUR" else 1 / x))
        client, facture = "", ""
        if r["line"] == "fee":
            nom, nature, cat = "Wise (frais)", DEP, BANQUE
        elif r["type"] == "RECEIVE" and r["status_wise"] == "REFUNDED":
            nature, cat = REMB, XERO.get(r["xero_account_code"]) or categorie(nom, WISE_CAT.get(r["category"], AUTRES))
        elif r["type"] == "RECEIVE" and r["kind"] == "BALANCE_CASHBACK":
            nom, nature, cat = "Wise (rémunération du solde)", FIN, "Produits financiers"
        elif r["type"] == "RECEIVE" and r["kind"] == "TRANSFER" and trouve(CLIENTS, nom):
            client, nature, cat, facture = trouve(CLIENTS, nom), ENC, "Chiffre d'affaires", ref_facture(r["reference"])
        elif r["type"] == "RECEIVE" and r["kind"] == "CARD_TRANSACTION":
            nature, cat = REMB, XERO.get(r["xero_account_code"]) or categorie(nom, WISE_CAT.get(r["category"], AUTRES))
        elif r["type"] == "RECEIVE":
            nature, cat = AQUAL, "Autres entrées"
        else:
            nature = DEP
            cat = (trouve(CATEGORIES[:3], nom) or XERO.get(r["xero_account_code"])
                   or categorie(nom + " " + r["reference"], WISE_CAT.get(r["category"]) or
                                (FREELANCES if r["kind"] == "TRANSFER" else AUTRES)))
        out.append({"date": d, "societe": SK, "compte": f"Wise {devise}", "montant": montant, "devise": devise,
                    "contrepartie": nom if client or r["line"] == "fee" else propre(nom), "client": client,
                    "categorie": cat, "nature": nature,
                    "libelle": " ".join(x for x in (r["counterparty"], r["reference"]) if x), "facture": facture,
                    "type": r["kind"].lower().replace("_transaction", ""), "id": r["wise_id"] + ("/frais" if r["line"] == "fee" else "")})
    return out, taux


def qonto():
    out, taux = [], []
    for t in json.load(open(QONTO, encoding="utf-8")):
        if t["status"] not in ("completed", "pending"):
            continue
        d, label, op = date.fromisoformat(t["emitted_at"][:10]), t["label"], t["operation_type"]
        montant = float(t["amount"]) * (1 if t["side"] == "credit" else -1)
        if t.get("local_currency") == "CHF" and float(t["local_amount"]):
            taux.append((d, float(t["amount"]) / float(t["local_amount"])))
        client, nom = "", marchand(label) if op == "card" else (label if t["side"] == "credit" else propre(label))
        if t["side"] == "credit" and op in ("income", "swift_income"):
            client = trouve(CLIENTS, label)
            nature, cat = (ENC, "Chiffre d'affaires") if client else (AQUAL, "Autres entrées")
            client = client or ""
        elif t["side"] == "credit":
            nature, cat = REMB, BANQUE if op == "qonto_fee" else categorie(label, QONTO_CAT.get(t.get("category"), AUTRES))
        elif op == "qonto_fee":
            nom, nature, cat = "Qonto (abonnement et frais)", DEP, BANQUE
        else:
            nature = DEP
            cat = categorie(label, QONTO_CAT.get(t.get("category")) or (FREELANCES if op == "transfer" else AUTRES))
        out.append({"date": d, "societe": BL, "compte": "Qonto EUR", "montant": montant, "devise": "EUR",
                    "contrepartie": nom, "client": client, "categorie": cat, "nature": nature,
                    "libelle": " ".join(x for x in (label, t.get("reference") or "") if x),
                    "facture": ref_facture(t.get("reference") or "") if nature == ENC else "",
                    "type": op + (" (en attente)" if t["status"] == "pending" else ""), "id": t["id"]})
    return out, taux


def taux_mensuels(echantillons, mois):
    """Euros pour 1 CHF : médiane des taux relevés dans le mois, sinon le mois connu le plus proche."""
    par_mois = defaultdict(list)
    for d, x in echantillons:
        if 0.9 < x < 1.25:
            par_mois[f"{d:%Y-%m}"].append(x)
    connus = {m: statistics.median(v) for m, v in par_mois.items()}
    idx = {m: i for i, m in enumerate(mois)}
    out = {}
    for m in mois:
        proche = min(connus, key=lambda k: abs(idx.get(k, 10 ** 6) - idx[m]))
        out[m] = (round(connus.get(m, connus[proche]), 4), len(par_mois.get(m, [])))
    return out


def lire_deals(taux):
    deals = []
    der = max(taux)
    for r in csv.DictReader(open(DEALS, encoding="utf-8"), delimiter=";"):
        montant, debut = float(r["Montant"]), date.fromisoformat(r["Début"])
        x = 1 if r["Devise"] == "EUR" else taux.get(f"{debut:%Y-%m}", taux[der if f"{debut:%Y-%m}" > der else min(taux)])[0]
        deals.append({"deal": r["Deal"], "client": r["Deal"].split(" — ")[0].strip(), "statut": r["Statut"], "type": r["Type"],
                      "societe": r["Structure"], "montant": montant, "devise": r["Devise"], "montant_eur": round(montant * x, 2),
                      "debut": debut, "fin": date.fromisoformat(r["Fin"])})
    return deals


def lire_etalements(ops):
    """Décisions de Thibault (01/12/2026) : un paiement unique qui couvre plusieurs mois est réparti sur ces mois.
    Une opération peut avoir plusieurs parts (catégories différentes) ; ce qui n'est pas étalé reste à la date du paiement."""
    par_id = {o["id"]: o for o in ops}
    out = []
    for r in csv.DictReader(open(ETALEMENTS, encoding="utf-8"), delimiter=";"):
        o = par_id.get(r["Identifiant"])
        if not o:
            raise SystemExit(f"etalements.csv : opération inconnue {r['Identifiant']}")
        part = float(r["Part EUR"].replace(",", ".")) if r["Part EUR"] else -o["montant_eur"]
        mois = mois_entre(r["Du"], r["Au"])
        out.append({"id": o["id"], "op": o, "part": round(part, 2), "du": r["Du"], "au": r["Au"], "mois": mois,
                    "categorie": r["Catégorie"] or o["categorie"], "note": r["Commentaire"]})
    for i in {e["id"] for e in out}:
        if sum(e["part"] for e in out if e["id"] == i) > -par_id[i]["montant_eur"] + 0.01:
            raise SystemExit(f"etalements.csv : les parts de {i} dépassent le montant payé")
    return out


def lire_refacturations(ops):
    """Décision de Thibault (01/12/2026) : la publicité payée pour Jane puis refacturée n'est ni une dépense ni du chiffre
    d'affaires. Le montant est réparti sur les mois de la période, au prorata des dépenses de la catégorie ce mois-là."""
    out = []
    for r in csv.DictReader(open(REFACTURATIONS, encoding="utf-8"), delimiter=";"):
        mois = mois_entre(r["Du"], r["Au"])
        base = defaultdict(float)
        for o in ops:
            if o["societe"] == r["Société"] and o["categorie"] == r["Catégorie"] and o["nature"] in (DEP, REMB) and o["mois"] in mois:
                base[o["mois"]] -= o["montant_eur"]
        total, montant = sum(max(0, v) for v in base.values()), float(r["Montant EUR"].replace(",", "."))
        if montant > total + 0.01:
            raise SystemExit(f"refacturations.csv : {montant:.0f} EUR à retirer, mais {total:.0f} EUR de « {r['Catégorie']} » sur la période")
        for m in mois:
            if base[m] > 0:
                out.append({"mois": m, "societe": r["Société"], "client": r["Client"], "categorie": r["Catégorie"],
                            "montant": round(montant * base[m] / total, 2), "note": r["Commentaire"]})
    return out


def lire_reste(taux_chf):
    """Liste de Thibault (01/12/2026) : ce que chaque client doit encore payer. Une ligne avec un numéro de facture est
    déjà facturée et attend son paiement ; sans numéro, elle reste à facturer. Les CHF sont convertis au dernier taux connu."""
    out = []
    for r in csv.DictReader(open(RESTE, encoding="utf-8"), delimiter=";"):
        montant = float(r["Montant"].replace(",", "."))
        out.append({"client": r["Client"], "societe": r["Société"], "montant": montant, "devise": r["Devise"],
                    "montant_eur": round(montant * (taux_chf if r["Devise"] == "CHF" else 1), 2), "facture": r["Facture"],
                    "echeance": date.fromisoformat(r["Échéance"]) if r["Échéance"] else None, "note": r["Commentaire"]})
    return out


def lire_payer():
    """Dettes connues et pas encore payées (01/12/2026 : le solde des cotisations URSSAF des gérants, estimé d'après la
    provision passée par le comptable à la clôture du 30/09/2026)."""
    return [{"qui": r["Bénéficiaire"], "societe": r["Société"], "montant": float(r["Montant EUR"].replace(",", ".")),
             "categorie": r["Catégorie"], "echeance": r["Échéance"], "note": r["Commentaire"]}
            for r in csv.DictReader(open(PAYER, encoding="utf-8"), delimiter=";")]


def sorties_etalees(ops, etal):
    """(mois, société) -> sorties, en répartissant les paiements étalés."""
    out = defaultdict(float)
    etale = defaultdict(float)
    for e in etal:
        etale[e["id"]] += e["part"]
        for m in e["mois"]:
            out[(m, e["op"]["societe"])] += e["part"] / len(e["mois"])
    for o in ops:
        if o["nature"] in (DEP, REMB):
            out[(o["mois"], o["societe"])] += -o["montant_eur"] - etale.get(o["id"], 0)
    return out


# --- Écriture de l'Excel -------------------------------------------------------------------------------------------
ENTETE = PatternFill("solid", fgColor="1F2A44")


def feuille(wb, titre, colonnes, lignes, largeurs, formats=None):
    ws = wb.create_sheet(titre)
    ws.append(colonnes)
    for c in ws[1]:
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), ENTETE, Alignment(vertical="center")
    for ligne in lignes:
        ws.append(ligne)
    for i, w in enumerate(largeurs, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for col, fmt in (formats or {}).items():
        for c in ws[col][1:]:
            c.number_format = fmt
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def main():
    ops, ech = [], []
    for source in (wise_2024_2025, wise_2026, qonto):
        o, t = source()
        ops += o
        ech += t
    ops.sort(key=lambda o: (o["date"], o["id"]))
    debut, fin = ops[0]["date"], max(date.today(), ops[-1]["date"])
    mois = [f"{y}-{m:02d}" for y in range(debut.year, fin.year + 2) for m in range(1, 13)]
    mois = [m for m in mois if f"{debut:%Y-%m}" <= m <= f"{fin.year + 1}-12"]
    taux = taux_mensuels(ech, mois)
    for o in ops:
        o["mois"] = f"{o['date']:%Y-%m}"
        o["montant_eur"] = round(o["montant"] * (taux[o["mois"]][0] if o["devise"] == "CHF" else 1), 2)
    deals = lire_deals(taux)
    etal = lire_etalements(ops)
    refact = lire_refacturations(ops)
    payer = lire_payer()
    reste = lire_reste(taux[f"{date.today():%Y-%m}"][0])

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    couv = {}
    for o in ops:
        k = (o["societe"], o["compte"])
        couv[k] = (min(couv.get(k, (o["date"],))[0], o["date"]), o["date"])
    ws = wb.create_sheet("Lisez-moi")
    for ligne in [
        ["Historique financier SMARTKETING LIMITED (Irlande) puis BUMPSLAB SARL (France)"],
        [f"Généré le {date.today():%d/%m/%Y} par : python -m historique.collecte"],
        [],
        ["Onglet « Opérations » : une ligne par mouvement bancaire. Montant positif = entrée, négatif = sortie."],
        ["Colonnes modifiables à la main : Client, Catégorie, Nature. Relancer ensuite : python -m historique.page"],
        ["Nature : Encaissement client / Dépense / Remboursement (vient en déduction des dépenses) / Produit financier / Apport / À qualifier."],
        ["« Montant EUR » : les CHF sont convertis au taux médian du mois (onglet « Taux CHF »)."],
        ["Onglet « Refacturations » : dépenses avancées pour un client puis refacturées, retirées des entrées et des sorties dans la vue retraitée."],
        ["Onglet « Étalements » : paiements uniques répartis sur les mois qu'ils couvrent (source : data/historique/etalements.csv)."],
        ["Onglet « Reste à encaisser » : ce que les clients doivent encore payer, facturé ou non (source : data/historique/reste_a_encaisser.csv)."],
        ["Onglet « Reste à payer » : dettes connues non encore payées, estimées (source : data/historique/reste_a_payer.csv)."],
        ["Onglets « Prévisionnel… » : prévisionnel de Bumpslab et ses hypothèses (sources : data/historique/previsionnel_*.csv)."],
        ["Onglet « Deals CRM » : photo de la base Notion « CRM — Deals » (montants hors taxes, tous statuts)."],
        ["Les encaissements Qonto de clients français sont TTC (TVA 20 %) ; les montants du CRM sont hors taxes."],
        [],
        ["Période couverte par compte"],
    ] + [[f"{s} · {c} : du {a:%d/%m/%Y} au {b:%d/%m/%Y}"] for (s, c), (a, b) in sorted(couv.items())]:
        ws.append(ligne)
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 130

    feuille(wb, "Opérations",
            ["Date", "Mois", "Société", "Compte", "Montant", "Devise", "Montant EUR", "Contrepartie", "Client", "Catégorie",
             "Nature", "Facture", "Type", "Libellé du relevé", "Identifiant"],
            [[o["date"], o["mois"], o["societe"], o["compte"], o["montant"], o["devise"], o["montant_eur"], o["contrepartie"],
              o["client"], o["categorie"], o["nature"], o["facture"], o["type"], o["libelle"], o["id"]] for o in ops],
            [11, 9, 14, 11, 12, 7, 13, 34, 24, 28, 20, 14, 16, 70, 34],
            {"A": "DD/MM/YYYY", "E": "#,##0.00", "G": "#,##0.00"})
    feuille(wb, "Deals CRM",
            ["Deal", "Client", "Statut", "Type", "Société", "Montant HT", "Devise", "Montant EUR", "Début", "Fin"],
            [[d["deal"], d["client"], d["statut"], d["type"], d["societe"], d["montant"], d["devise"], d["montant_eur"],
              d["debut"], d["fin"]] for d in deals],
            [52, 22, 16, 12, 14, 12, 7, 13, 11, 11],
            {"F": "#,##0.00", "H": "#,##0.00", "I": "DD/MM/YYYY", "J": "DD/MM/YYYY"})
    utiles = sorted({o["mois"] for o in ops} | {f"{d['debut']:%Y-%m}" for d in deals})
    feuille(wb, "Taux CHF", ["Mois", "Euros pour 1 CHF", "Opérations ayant servi au calcul"],
            [[m, taux[m][0], taux[m][1]] for m in mois if utiles[0] <= m <= utiles[-1]], [10, 18, 34], {"B": "0.0000"})

    # Deux onglets de synthèse, en valeurs, pour lire l'Excel sans la page
    men = defaultdict(lambda: defaultdict(float))
    for o in ops:
        k = "Entrées" if o["nature"] in (ENC, FIN, APPORT, AQUAL) else "Sorties"
        men[(o["mois"], o["societe"])][k] += o["montant_eur"] if k == "Entrées" else -o["montant_eur"]
    feuille(wb, "Étalements",
            ["Identifiant", "Date du paiement", "Société", "Contrepartie", "Part EUR", "Du", "Au", "Nombre de mois", "Par mois EUR",
             "Catégorie", "Commentaire"],
            [[e["id"], e["op"]["date"], e["op"]["societe"], e["op"]["contrepartie"], e["part"], e["du"], e["au"], len(e["mois"]),
              round(e["part"] / len(e["mois"]), 2), e["categorie"], e["note"]] for e in etal],
            [36, 16, 14, 24, 12, 9, 9, 15, 13, 28, 80], {"B": "DD/MM/YYYY", "E": "#,##0.00", "I": "#,##0.00"})
    feuille(wb, "Refacturations", ["Mois", "Société", "Client", "Catégorie", "Montant EUR", "Commentaire"],
            [[r["mois"], r["societe"], r["client"], r["categorie"], r["montant"], r["note"]] for r in refact],
            [10, 14, 16, 22, 13, 100], {"E": "#,##0.00"})
    feuille(wb, "Reste à encaisser",
            ["Client", "Société", "Montant", "Devise", "Montant EUR", "État", "Facture", "Échéance", "Commentaire"],
            [[r["client"], r["societe"], r["montant"], r["devise"], r["montant_eur"], "Facturé" if r["facture"] else "À facturer",
              r["facture"], r["echeance"], r["note"]] for r in reste],
            [22, 14, 12, 7, 13, 12, 13, 11, 80], {"C": "#,##0.00", "E": "#,##0.00", "H": "DD/MM/YYYY"})
    feuille(wb, "Reste à payer", ["Bénéficiaire", "Société", "Montant EUR", "Catégorie", "Échéance", "Commentaire"],
            [[r["qui"], r["societe"], r["montant"], r["categorie"], r["echeance"], r["note"]] for r in payer],
            [22, 14, 13, 24, 26, 110], {"C": "#,##0.00"})
    prev = previsionnel.calcule(ops, reste, payer, taux[f"{date.today():%Y-%m}"][0])
    previsionnel.ecrire(wb, feuille, prev)
    lisse = sorties_etalees(ops, etal)
    neutre = defaultdict(float)   # refacturé : à retirer des entrées comme des sorties
    for r in refact:
        neutre[(r["mois"], r["societe"])] += r["montant"]
    cles = sorted(set(men) | set(lisse))
    feuille(wb, "Synthèse mensuelle",
            ["Mois", "Société", "Entrées EUR", "Sorties payées EUR", "Solde du mois EUR", "Entrées retraitées EUR",
             "Sorties retraitées EUR", "Solde retraité EUR"],
            [[m, s, round(men[(m, s)]["Entrées"], 2), round(men[(m, s)]["Sorties"], 2),
              round(men[(m, s)]["Entrées"] - men[(m, s)]["Sorties"], 2), round(men[(m, s)]["Entrées"] - neutre[(m, s)], 2),
              round(lisse[(m, s)] - neutre[(m, s)], 2), round(men[(m, s)]["Entrées"] - lisse[(m, s)], 2)] for m, s in cles],
            [10, 14, 14, 18, 18, 22, 22, 19],
            {"C": "#,##0.00", "D": "#,##0.00", "E": "#,##0.00", "F": "#,##0.00", "G": "#,##0.00", "H": "#,##0.00"})
    cli = defaultdict(lambda: [0.0, 0, None, None])
    for o in ops:
        if o["nature"] == ENC:
            c = cli[(o["client"], o["societe"])]
            c[0] += o["montant_eur"]
            c[1] += 1
            c[2], c[3] = min(c[2] or o["date"], o["date"]), max(c[3] or o["date"], o["date"])
    feuille(wb, "Synthèse clients", ["Client", "Société", "Encaissé EUR", "Nombre de paiements", "Premier paiement", "Dernier paiement"],
            [[k[0], k[1], round(v[0], 2), v[1], v[2], v[3]] for k, v in sorted(cli.items(), key=lambda x: -x[1][0])],
            [28, 14, 14, 20, 17, 17], {"C": "#,##0.00", "E": "DD/MM/YYYY", "F": "DD/MM/YYYY"})

    DATA.mkdir(parents=True, exist_ok=True)
    wb.save(XLSX)
    tot = defaultdict(float)
    for o in ops:
        tot[(o["societe"], o["nature"])] += o["montant_eur"]
    print(f"{len(ops)} opérations du {debut:%d/%m/%Y} au {ops[-1]['date']:%d/%m/%Y}, {len(deals)} deals -> {XLSX.relative_to(ROOT)}")
    for s, sec, lib, v, _ in prev["lignes"]:
        if sec == previsionnel.TRESO:
            ca = sum(sum(x[3]) for x in prev["lignes"] if x[0] == s and x[1] == previsionnel.CA)
            print(f"  prévisionnel {s:10s} : CA {ca:>10,.0f} EUR, trésorerie Bumpslab fin de période {v[-1]:>10,.0f} EUR")
    print(f"  reste à payer : {sum(r['montant'] for r in payer):,.2f} EUR sur {len(payer)} lignes")
    print(f"  reste à encaisser : {sum(r['montant_eur'] for r in reste):,.2f} EUR sur {len(reste)} lignes")
    for k, v in sorted(tot.items()):
        print(f"  {k[0]:12s} {k[1]:22s} {v:>12,.2f} EUR")


if __name__ == "__main__":
    main()
