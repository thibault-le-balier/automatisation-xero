# Le prévisionnel : comment il est calculé et comment le régler

Le calcul est dans `previsionnel.py`. Il travaille mois par mois, en euros hors taxes, pour la seule société Bumpslab,
sur la période fixée par `horizon_du` et `horizon_au`. Il se règle entièrement dans quatre fichiers de
`data/historique/` ; après une modification, relancer `historique.collecte` puis `historique.page`.

Ces fichiers sont séparés par des points-virgules : il ne faut donc pas en mettre dans un commentaire. Le calcul
s'arrête avec un message si une ligne n'a pas le bon nombre de colonnes.

## 1. Chiffre d'affaires des clients nommés : `previsionnel_ca.csv`

Une ligne par client (ou groupe de clients).

| Colonne | Sens |
|---|---|
| Groupe | sert à regrouper et à colorer les lignes : Clients actuels, Nouveaux clients, Pistes |
| Probabilité | entre 0 et 1 |
| Montant | par trimestre si Rythme vaut `trimestre`, en une fois le mois `Du` s'il vaut `ponctuel` |
| Du, Au | premier et dernier mois, au format `AAAA-MM` |
| Clients CRM | noms du CRM séparés par `|`, pour afficher ce que ces clients ont payé ou doivent sur 2026 |

Montant retenu chaque mois = Montant ÷ 3 × Probabilité × coefficient de devise.

## 2. Équipe commerciale : `previsionnel_commerciaux.csv`

Une ligne par personne recrutée pour prospecter, stagiaire ou salarié.

| Colonne | Sens |
|---|---|
| Type | `Stagiaire` ou `CDI` : fixe la ligne de charges où son coût apparaît |
| Arrivée, Départ | premier et dernier mois de présence |
| Coût mensuel | coût complet pour la société, cotisations patronales comprises |
| Rendez-vous par semaine, Taux de signature | ce que la personne produit tant qu'elle est présente |

Chaque mois de présence, une personne signe : rendez-vous par semaine × 52 ÷ 12 × taux de signature clients.
Ce sont des fractions de client : le modèle raisonne en moyenne, pas en nombre entier.

## 3. Cycle d'un client signé : `previsionnel_hypotheses.csv`

| Clé | Sens |
|---|---|
| `delai_mois` | mois entre le premier contact et la première facturation |
| `profil_trimestres` | montants facturés trimestre après trimestre, séparés par `|` : POC, plein régime, décrue |
| `maintenance_trimestre` | récurrent de support par trimestre une fois le profil terminé, sans limite de durée |

Un client signé au mois M commence à payer au mois M + délai, suit le profil, puis reste au montant de support.
Aucun client ne part : pour modéliser des départs, il faudrait rajouter un taux de perte dans `commercial()`.

## 4. Devise

`part_chf` est la part du chiffre d'affaires facturée en francs suisses. Les montants saisis sont alors lus comme des
CHF et convertis au dernier taux connu de l'onglet « Taux CHF ».

Coefficient de devise = 1 + part_chf × (taux − 1). Il s'applique à tout le chiffre d'affaires, clients nommés et
clients apportés par l'équipe commerciale.

## 5. Charges : `previsionnel_charges.csv`

Une ligne par poste et par période. Deux lignes du même poste s'additionnent : c'est ainsi qu'une rémunération change
de montant en cours d'année.

| Colonne | Sens |
|---|---|
| Montant mensuel | montant fixe par mois |
| Part du CA | à la place du montant : part du chiffre d'affaires du mois, entre 0 et 1 |
| Suit l'effectif | `oui` : le montant est multiplié par (effectif de base + recrues présentes) ÷ effectif de base |
| Du, Au | premier et dernier mois |

`effectif_base` (dans les hypothèses) est le nombre de personnes pour lequel ces montants sont chiffrés : les deux
gérants. Chaque personne de l'équipe commerciale présente dans le mois compte pour une.

Le coût de l'équipe commerciale n'est pas dans ce fichier : il vient de la colonne « Coût mensuel » de
`previsionnel_commerciaux.csv`, et apparaît sur une ligne de charges par type de recrue.

## 6. Impôt et trésorerie

- **Impôt sur les sociétés :** taux réduit jusqu'au plafond, taux normal au-delà (clés `is_taux_reduit`,
  `is_plafond_reduit`, `is_taux_normal`). Il est calculé sur le résultat cumulé depuis janvier de chaque année ; l'impôt
  d'un mois est la différence avec celui déjà compté.
- **Trésorerie de départ :** solde du compte Qonto + reste à encaisser − reste à payer de Bumpslab.
- **Trésorerie de fin de mois :** trésorerie précédente + résultat du mois − impôt du mois. Tout est supposé encaissé
  et payé dans le mois.
- **Smartketing :** `tresorerie_smartketing` et `dividendes_smartketing` ne servent qu'à une phrase d'information dans
  la page ; ils n'entrent pas dans le calcul.

## 7. Scénarios

Un seul scénario existe, « Pondéré ». La liste `SCENARIOS` de `previsionnel.py` permet d'en ajouter : chaque scénario
est un nom, une fonction appliquée à la probabilité de chaque ligne, et un indicateur disant si l'apport de l'équipe
commerciale est compté. Dès qu'il y en a deux, la page affiche un sélecteur.

## 8. Ce qui sort

Dans l'Excel :

| Onglet | Contenu |
|---|---|
| Prévisionnel | une ligne par poste, une colonne par mois, puis un total par année |
| Prévisionnel CA | les lignes de clients, avec le montant retenu par année |
| Prévisionnel commerciaux, Prévisionnel charges | les fichiers d'entrée tels quels |
| Prévisionnel hypothèses | les hypothèses, suivies des valeurs calculées (taux de change, clients signés, trésorerie de départ) |

Dans la page, section « Prévisionnel » : les chiffres de l'année, le graphique décrit ci-dessous, le
compte de résultat mois par mois, l'origine du chiffre d'affaires, l'équipe commerciale et les hypothèses.

## 9. Le graphique : réalisé, prévu et tendance

Une barre par mois, du début de l'activité à la fin de l'horizon. Tout est calculé dans `page.html`, fonction
`previsionnel()`.

- **Réalisé (barres grises) :** les deals au statut « Gagné » de `crm_deals.csv`, hors taxes. Le montant de chaque
  deal est réparti jour par jour entre le début et la fin de sa prestation, puis additionné par mois. Ce n'est donc pas
  la date d'encaissement. Au survol, la bulle rappelle ce qui a été encaissé en banque ce mois-là.
- **Prévu (barres de couleur) :** les lignes « Chiffre d'affaires » de l'onglet « Prévisionnel », empilées par groupe.
  Les trois groupes de clients nommés partagent une teinte, du plus sûr au moins sûr ; l'apport des commerciaux a la sienne.
- **Tendance lissée (courbe) :** une régression locale pondérée (LOESS) sur toute la série. Pour chaque mois, une
  droite est ajustée sur les mois voisins, pondérés par (1 − d³)³ où d est leur distance divisée par la demi-fenêtre ;
  la courbe prend la valeur de cette droite au mois considéré. La demi-fenêtre est la constante `DEMI`, 9 mois :
  plus elle est grande, plus la courbe est lisse et moins elle réagit aux changements récents.

Le réalisé du graphique dépend entièrement de la tenue du CRM : un deal absent ou mal daté fausse la courbe.

## 10. Limites connues

Voir `DECISIONS.md`, partie « Prévisionnel : hypothèses posées par Claude ». Les trois qui pèsent le plus :

1. Les clients nommés gardent le même montant pendant toute la période.
2. Rien n'est prévu pour produire le chiffre d'affaires apporté par l'équipe commerciale.
3. Les réglages du business developer en CDI sont supposés.
