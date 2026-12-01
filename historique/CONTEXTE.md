# Contexte : historique financier et prévisionnel de bumps

Ce dossier produit une page web locale et un classeur Excel qui montrent ce que l'activité a encaissé et dépensé
depuis août 2024, ce qui reste à encaisser et à payer, et un prévisionnel sur 2027 et 2028.

Trois fichiers de contexte :

- `CONTEXTE.md` (celui-ci) : les sociétés, les sources, les fichiers, comment régénérer.
- `DECISIONS.md` : les choix faits par Thibault et les hypothèses encore à confirmer.
- `PREVISIONNEL.md` : comment le prévisionnel est calculé et comment le régler.

Les montants ne sont pas recopiés ici : ils vivent dans les fichiers de `data/historique/` et changent souvent.

## Les deux sociétés

| | SMARTKETING LIMITED | BUMPSLAB SARL |
|---|---|---|
| Pays | Irlande | France |
| Période d'activité | août 2024 à fin 2026, en cours de fermeture | depuis janvier 2026 |
| Banque | Wise, un compte en EUR et un en CHF | Qonto |
| Comptabilité | cabinet irlandais 01 Accounting Services, suivi dans Xero | Dougs |
| Exercice | année civile | du 1er octobre au 30 septembre (le premier va du 16/01/2026 au 30/09/2026) |
| Dirigeants | Thibault et Hugo, salariés en Irlande | Thibault et Hugo, gérants travailleurs indépendants, chacun avec son compte URSSAF |

L'activité est la même et a glissé d'une société à l'autre en 2026 : la page les présente ensemble sous le nom
« Groupe », avec la possibilité de les voir séparément. Une grande partie des clients sont suisses et paient en CHF.

## D'où viennent les données

| Donnée | Source | Limite |
|---|---|---|
| Opérations Smartketing 2024-2025 | relevés Wise en CSV, dans `data/smartketing/comptabilite/` | |
| Opérations Smartketing 2026 | `data/smartketing/work/wise_lines.csv` | s'arrête au 28/10/2026 : la clé de l'API Wise n'est pas renseignée |
| Opérations Bumpslab | `data/bumpslab/qonto/transactions.json`, produit par `bumpslab/qonto_snapshot.py` | à relancer pour avoir les dernières opérations |
| Deals | `data/historique/crm_deals.csv`, recopié à la main depuis la base Notion « CRM — Deals » | photo du 01/12/2026 : les scripts n'ont pas accès à Notion. Sert à la frise des clients et au réalisé du graphique du prévisionnel |
| Factures clients impayées, bilan, provisions | lus dans Qonto et Dougs pendant les sessions | pas automatisé, reporté à la main dans les fichiers ci-dessous |

Les CHF sont convertis en euros au taux médian du mois, calculé sur les opérations elles-mêmes (onglet « Taux CHF »).
Les encaissements de clients français sont TTC ; les montants du CRM et du prévisionnel sont hors taxes.

## Régénérer

Depuis la racine du dépôt :

```
.venv/bin/python -m historique.collecte   # banques + CRM + prévisionnel -> data/historique/historique_bumps.xlsx
.venv/bin/python -m historique.page       # l'Excel -> data/historique/historique_bumps.html
```

La page se construit à partir de l'Excel. Relancer `historique.collecte` réécrit l'Excel entier : une correction faite à
la main dans l'Excel est donc perdue, il faut la faire dans les fichiers CSV.

## Les fichiers

Code, dans `historique/` :

| Fichier | Rôle |
|---|---|
| `__init__.py` | chemins des fichiers |
| `collecte.py` | lit les banques et le CRM, classe chaque opération (client, catégorie, nature), écrit l'Excel |
| `previsionnel.py` | calcule le prévisionnel, appelé par `collecte.py` |
| `page.py` | lit l'Excel et remplit le gabarit |
| `page.html` | gabarit de la page : mise en forme et graphiques, sans dépendance externe |

Données tenues à la main, dans `data/historique/` (non versionné) :

| Fichier | Contenu |
|---|---|
| `crm_deals.csv` | les deals du CRM |
| `etalements.csv` | paiements uniques à répartir sur les mois qu'ils couvrent |
| `refacturations.csv` | dépenses avancées pour un client puis refacturées |
| `reste_a_encaisser.csv` | ce que les clients doivent encore payer, facturé ou non |
| `reste_a_payer.csv` | dettes connues non encore payées |
| `previsionnel_ca.csv` | chiffre d'affaires attendu par client nommé |
| `previsionnel_commerciaux.csv` | recrues commerciales : dates, coût, rendez-vous, taux de signature |
| `previsionnel_charges.csv` | charges mensuelles |
| `previsionnel_hypotheses.csv` | cycle d'un client signé, part en CHF, impôt, Smartketing |

Sorties : `data/historique/historique_bumps.xlsx` et `data/historique/historique_bumps.html`.

## Vocabulaire de la page

- **Nature d'une opération :** encaissement client, dépense, remboursement (vient en déduction des dépenses), produit
  financier, apport, à qualifier.
- **Vue « Brute » :** chaque mouvement à la date et au montant du relevé bancaire.
- **Vue « Retraitée » :** les gros paiements sont étalés sur les mois qu'ils couvrent, et la publicité refacturée est
  retirée des entrées comme des sorties. La trésorerie reste toujours à la date réelle des paiements.
- **Groupe :** les deux sociétés réunies en une seule série.
- **Encaissé et réalisé :** partout dans la page, le passé est ce qui est arrivé en banque, à la date du paiement.
  Seule exception, le graphique du prévisionnel, qui place les missions du CRM aux mois où elles ont été faites.

## Les sections de la page, de haut en bas

1. Chiffres clés, entrées et sorties par mois, trésorerie cumulée.
2. Reste à encaisser, puis reste à payer.
3. Prévisionnel : chiffres par année, graphique depuis le début de l'activité, compte de résultat mois par mois,
   origine du chiffre d'affaires, équipe commerciale, hypothèses.
4. Clients qui ont payé et postes de dépense.
5. Synthèse par année, retraitements de la vue « Retraitée ».
6. Frise des clients et deals du CRM, puis toutes les opérations bancaires.

Les filtres Société, Année et Vue du haut de page ne s'appliquent pas au reste à encaisser, au reste à payer ni au
prévisionnel.

## Préférences de Thibault

- Une page web se livre en fichier HTML local généré par un script, pas en page hébergée.
- Les listes s'exportent en CSV (séparateur `;`) ; l'Excel de ce dossier est une demande explicite.
- Les pièces justificatives se rangent dans `data/<société>/invoices/<identifiant de l'opération>/`.
