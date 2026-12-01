"""Historique financier des deux sociétés (SMARTKETING LIMITED puis BUMPSLAB SARL), de juillet 2024 à aujourd'hui.

    .venv/bin/python -m historique.collecte   # banques + CRM + prévisionnel -> data/historique/historique_bumps.xlsx
    .venv/bin/python -m historique.page       # l'Excel -> data/historique/historique_bumps.html

La page est construite à partir de l'Excel : une ligne corrigée dans l'Excel (catégorie, client…) se retrouve
dans la page dès qu'on relance `historique.page`. Relancer `historique.collecte` réécrit l'Excel.
Dépendance : openpyxl (python3 -m venv .venv && .venv/bin/pip install openpyxl).
"""
from commun import ROOT

DATA = ROOT / "data" / "historique"
XLSX = DATA / "historique_bumps.xlsx"
HTML = DATA / "historique_bumps.html"
ETALEMENTS = DATA / "etalements.csv"  # paiements uniques à répartir sur plusieurs mois (décisions de Thibault)
REFACTURATIONS = DATA / "refacturations.csv"  # dépenses avancées pour un client puis refacturées (à sortir du chiffre d'affaires)
RESTE = DATA / "reste_a_encaisser.csv"  # ce que les clients doivent encore payer, facturé ou non (liste tenue par Thibault)
PAYER = DATA / "reste_a_payer.csv"  # dettes connues non encore payées (cotisations sociales…), estimées
PREV_CA = DATA / "previsionnel_ca.csv"  # prévisionnel : chiffre d'affaires attendu par client, avec sa probabilité
PREV_CHARGES = DATA / "previsionnel_charges.csv"  # prévisionnel : charges fixes mensuelles ou en part du chiffre d'affaires
PREV_COM = DATA / "previsionnel_commerciaux.csv"  # prévisionnel : une ligne par recrue commerciale (stagiaire ou salarié)
PREV_HYP = DATA / "previsionnel_hypotheses.csv"  # prévisionnel : commercial, impôt, Smartketing
DEALS = DATA / "crm_deals.csv"  # photo du CRM Notion « CRM — Deals » (pas d'accès Notion depuis les scripts)


def mois_entre(du, au):
    """Liste des mois « AAAA-MM » de `du` à `au` inclus."""
    y, m = map(int, du.split("-"))
    out = []
    while f"{y}-{m:02d}" <= au:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out
