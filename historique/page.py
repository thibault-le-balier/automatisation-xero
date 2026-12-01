#!/usr/bin/env python3
"""Construit la page web de l'historique à partir de l'Excel (onglets « Opérations », « Deals CRM », « Étalements », « Refacturations », « Reste à encaisser », « Reste à payer », « Prévisionnel… »).

    .venv/bin/python -m historique.page

La page est un seul fichier HTML, sans dépendance externe : elle s'ouvre hors connexion dans n'importe quel navigateur.
"""
import json
from datetime import date
from pathlib import Path

import openpyxl

from commun import ROOT
from historique import HTML, XLSX

GABARIT = Path(__file__).with_name("page.html")


def lignes(ws):
    rows = ws.iter_rows(values_only=True)
    entete = next(rows)
    return [dict(zip(entete, r)) for r in rows if r[0] is not None]


def iso(d):
    return d.isoformat()[:10] if hasattr(d, "isoformat") else str(d)[:10]


def main():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    ops = lignes(wb["Opérations"])
    deals = lignes(wb["Deals CRM"])
    soc = {"SMARTKETING": 0, "BUMPSLAB": 1}
    couverture = {}
    for o in ops:
        k = f"{o['Société'].capitalize()} · {o['Compte']}"
        a, b = couverture.get(k, (iso(o["Date"]), iso(o["Date"])))
        couverture[k] = (min(a, iso(o["Date"])), max(b, iso(o["Date"])))
    pv = list(wb["Prévisionnel"].iter_rows(values_only=True))
    trims = [c for c in pv[0][3:] if c[:2] == "20" and c[4] == "-"]   # colonnes « AAAA-MM »
    annees = list(dict.fromkeys(int(t[:4]) for t in trims))
    scenarios = list(dict.fromkeys(r[0] for r in pv[1:] if r[0]))
    ca = list(wb["Prévisionnel CA"].iter_rows(values_only=True))
    prev = {
        "mois": trims,
        "annees": annees,
        "scenarios": scenarios,
        "lignes": [[r[0], r[1], r[2], [float(v) for v in r[3:3 + len(trims)]], r[-1] or ""] for r in pv[1:] if r[0]],
        "ca": [[r[0], float(r[1]), r[2], float(r[3]), r[4], r[5], r[6], r[7] or "", r[8] or "", float(r[9]),
                [[float(v) for v in r[10 + i * len(annees):10 + (i + 1) * len(annees)]] for i in range(len(scenarios))]]
               for r in ca[1:] if r[0]],
        "charges": [[r[0], r[5] or ""] for r in wb["Prévisionnel charges"].iter_rows(min_row=2, values_only=True) if r[0]],
        "equipe": [[r[0], r[1], r[2], r[3], float(r[4]), float(r[5]), float(r[6]), r[7] or ""]
                   for r in wb["Prévisionnel commerciaux"].iter_rows(min_row=2, values_only=True) if r[0]],
        "effectif": [float(v) for v in next(r for r in pv[1:] if r[1] == "Effectif")[3:3 + len(trims)]],
        "hyp": {r[0]: r[1] for r in wb["Prévisionnel hypothèses"].iter_rows(min_row=2, values_only=True) if r[0]},
    }
    data = {
        "genere": f"{date.today():%d/%m/%Y}",
        "couverture": [[k, a, b] for k, (a, b) in sorted(couverture.items())],
        "ops": [[iso(o["Date"]), soc[o["Société"]], o["Compte"], round(float(o["Montant EUR"]), 2), round(float(o["Montant"]), 2),
                 o["Devise"], o["Contrepartie"] or "", o["Client"] or "", o["Catégorie"] or "", o["Nature"] or "",
                 (o["Libellé du relevé"] or "")[:90], o["Identifiant"]] for o in ops],
        "etal": [[e["Identifiant"], float(e["Part EUR"]), e["Du"], e["Au"], e["Catégorie"], e["Commentaire"] or ""]
                 for e in lignes(wb["Étalements"])],
        "refact": [[r["Mois"], soc[r["Société"]], r["Client"], r["Catégorie"], float(r["Montant EUR"]), r["Commentaire"] or ""]
                   for r in lignes(wb["Refacturations"])],
        "reste": [[r["Client"], soc[r["Société"]], float(r["Montant"]), r["Devise"], round(float(r["Montant EUR"]), 2), r["Facture"] or "",
                   iso(r["Échéance"]) if r["Échéance"] else "", r["Commentaire"] or ""] for r in lignes(wb["Reste à encaisser"])],
        "payer": [[r["Bénéficiaire"], soc[r["Société"]], float(r["Montant EUR"]), r["Catégorie"] or "", r["Échéance"] or "", r["Commentaire"] or ""]
                  for r in lignes(wb["Reste à payer"])],
        "prev": prev,
        "taux_reste": next((t[1] for t in reversed(list(wb["Taux CHF"].iter_rows(min_row=2, values_only=True))) if f"{t[0]}" <= f"{date.today():%Y-%m}"), 1),
        "deals": [[d["Deal"], d["Client"], d["Statut"], d["Type"], soc[d["Société"]], float(d["Montant HT"]), d["Devise"],
                   round(float(d["Montant EUR"]), 2), iso(d["Début"]), iso(d["Fin"])] for d in deals],
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    HTML.write_text(GABARIT.read_text(encoding="utf-8").replace("__DONNEES__", blob), encoding="utf-8")
    print(f"{len(ops)} opérations, {len(deals)} deals -> {HTML.relative_to(ROOT)} ({HTML.stat().st_size // 1024} Ko)")


if __name__ == "__main__":
    main()
