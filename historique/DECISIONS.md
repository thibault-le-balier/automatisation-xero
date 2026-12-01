# Décisions et hypothèses

Tout ce qui suit date du 01/12/2026, dernière mise à jour en fin de journée. Les valeurs à jour sont dans les fichiers de `data/historique/` ; ce document dit
pourquoi elles sont là et ce qui reste à confirmer.

## Historique : décisions de Thibault

**Paiements étalés** (`etalements.csv`). Un paiement unique qui couvre plusieurs mois est réparti à parts égales sur ces
mois, dans la vue « Retraitée » seulement.

| Paiement | Réparti sur | Raison |
|---|---|---|
| CLAN Sàrl, premier virement (Smartketing) | août 2024 à août 2025 | couvre l'activité depuis le début jusqu'au paiement |
| CLAN Sàrl, second virement (Bumpslab) | septembre 2025 à août 2026 | couvre la période entre les deux virements |
| Revenue Commissioners du 24/08/2026 | août 2024 à décembre 2025 | impôt sur les sociétés du premier exercice irlandais |
| Charges salariales irlandaises de janvier 2026 (deux paiements) | année 2025 | charges sur les salaires 2025, déclenchés fin décembre |
| dont une part reclassée en rémunération des dirigeants | année 2025 | part remboursée à titre personnel à Thibault et Hugo |
| Salaires 2025 de Hugo et de Thibault versés en bloc | année 2025 | le mail de Hugo au cabinet irlandais confirme que son virement de janvier 2026 est son salaire 2025 |

**Publicité refacturée** (`refacturations.csv`). Le budget publicitaire avancé pour Jane puis remboursé n'est ni une
vraie dépense ni du vrai chiffre d'affaires : il est retiré des deux, d'octobre 2024 à juillet 2025, au prorata de la
dépense publicitaire de chaque mois.

**Vue Groupe.** Sans société choisie, la page réunit les deux sociétés en une seule série, sans les distinguer.

**Reste à encaisser** (`reste_a_encaisser.csv`). Liste dictée par Thibault. Une ligne avec un numéro de facture est déjà
facturée dans Qonto ; sans numéro, elle reste à facturer.

## Historique : hypothèses posées par Claude, à confirmer

- **Rémunérations 2026 versées par Bumpslab :** étalées sur juillet à décembre pour Thibault et août à décembre pour
  Hugo, d'après les libellés des virements. Les prélèvements URSSAF suivent les mêmes mois.
- **Reste à payer à l'URSSAF :** provision passée par le comptable à la clôture du 30/09/2026, moins ce qui a été
  prélevé depuis. L'échéance de décembre de Hugo est supposée égale à celle d'octobre : son échéancier n'a pas été vu.
- **Solde d'impôt sur les sociétés du premier exercice :** chiffre du bilan Dougs, à régler mi-janvier 2027.
- **Factures L'Etincelle impayées :** deux factures de 2026 figurent dans Qonto mais pas dans la liste de Thibault ;
  elles ne sont pas comptées dans le reste à encaisser.
- **Virements de Bumpslab aux dirigeants :** ils mêlent rémunération et remboursements de frais, classés ensemble.
- **Une entrée « À qualifier » :** un virement de restitution de capital reçu en janvier 2026.

## Prévisionnel : décisions de Thibault

- **Probabilités :** 80 % pour les clients actuels, 50 % pour les nouveaux clients, 25 % pour les pistes.
- **Rythme :** tout montant est par trimestre, même quand ce n'est pas précisé.
- **Montants des clients nommés :** revus à la baisse après un premier jet jugé trop optimiste. Le total retenu sur 2027
  est maintenant proche de ce que l'activité a encaissé en 2026.
- **Devise :** 60 % du chiffre d'affaires est en CHF.
- **Scénarios :** un seul, le pondéré. Les scénarios « Prudent » et « Tout signé » ont été retirés.
- **Rémunération des gérants :** versée par Bumpslab toute l'année ; elle augmente à partir de juillet 2027.
  Cotisations URSSAF à 45 %.
- **Sous-traitance :** montant fixe par an, indépendant du chiffre d'affaires.
- **Stagiaires commerciaux :** un en moyenne sur 2027, deux en permanence sur 2028. Leur nombre de rendez-vous et leur
  taux de signature ont été revus à la baisse après comparaison avec l'historique.
- **Business developer confirmé en CDI :** à partir de 2028, avec un fixe et un variable, cotisations patronales comprises.
- **Cycle d'un client signé :** délai de signature, POC, deux trimestres de plein régime, un trimestre de décrue, puis
  un récurrent de support d'un jour par mois. Ce cycle remplace le taux de perte de clients essayé auparavant.
- **Logiciels et frais administratifs :** ils augmentent en proportion de l'effectif.
- **Smartketing :** des dividendes en sortent en 2027 pour rémunérer les associés, avant la fermeture de la société.
  Ils ne passent pas dans les comptes de Bumpslab.
- **Horizon :** jusqu'à fin 2028, affiché mois par mois.
- **Réalisé par date de mission :** dans le graphique du prévisionnel, le passé n'est pas ce qui a été encaissé en
  banque mais les deals gagnés du CRM, répartis sur les mois de chaque prestation. Raison donnée par Thibault : la date
  d'encaissement ne dit pas quand le travail a été fait.
- **Une seule courbe de tendance :** une courbe lissée qui suit toute la période, réalisé puis prévu.

### Essayé puis retiré à la demande de Thibault

À ne pas remettre sans qu'il le demande.

- Les scénarios « Prudent » et « Tout signé ».
- Un taux de perte de clients par trimestre, remplacé par le cycle d'un client signé.
- La sous-traitance en part du chiffre d'affaires, remplacée par un montant fixe.
- La vue par trimestre, remplacée par la vue par mois.
- La moyenne glissante sur 6 mois (elle zigzague) et la droite de tendance sur toute la période (trop rigide).
- La droite du réalisé prolongée en pointillés.
- Le seuil de rentabilité, sur le graphique comme dans le compte de résultat.

## Prévisionnel : hypothèses posées par Claude, à confirmer

- **Performance du business developer :** Thibault a demandé un taux de signature plus élevé que les stagiaires, sans
  chiffre. Les valeurs retenues sont ses chiffres de départ pour le commercial. Elles font l'essentiel de 2028.
- **Cotisations patronales du CDI :** taux estimé pour un cadre dans une société de moins de 11 salariés, à faire
  confirmer par le comptable. Le variable est compté à 100 %.
- **Coût d'un stagiaire :** calculé d'après la franchise de cotisations de 2026 ; elle est revalorisée chaque année.
- **Clients nommés :** leur montant reste constant sur toute la période et démarre en janvier 2027, sans passage en
  support. Le cycle de vie ne s'applique qu'aux clients apportés par l'équipe commerciale.
- **Charges courantes :** déplacements, logiciels et frais administratifs repris des moyennes de 2026.
- **Aucune ligne de production :** rien n'est prévu pour livrer le chiffre d'affaires apporté par l'équipe commerciale
  en 2028, hormis les deux gérants et la sous-traitance fixe. C'est la principale faiblesse du prévisionnel.
- **Non comptés :** matériel des recrues, frais de recrutement, TVA, CFE, frais de fermeture de Smartketing.
- **Simplifications :** décembre 2026 n'est pas modélisé ; chaque mois est supposé encaissé et payé dans le mois ;
  l'impôt est calculé sur l'année civile alors que l'exercice va d'octobre à septembre.

## Constats à garder en tête

- **Les encaissements 2026 flattent l'année.** Une partie paie des missions de 2025. Vue par date de mission, l'activité
  recule tout au long de 2026 et finit l'année nettement sous son niveau de 2025.
- **Le prévisionnel démarre au-dessus du rythme récent des missions,** même après la révision à la baisse des montants.
- **2028 repose sur l'équipe commerciale :** elle apporte plus de la moitié du chiffre d'affaires de l'année.
- **Ces lectures dépendent de la tenue du CRM.** Des missions non saisies ou des dates approximatives exagèrent la
  baisse de 2026.
- **Historique des clients :** la plupart paient peu et peu longtemps ; seuls quelques-uns dépassent le montant annuel
  que le premier prévisionnel supposait pour chaque nouveau client.

## Points juridiques relevés, non vérifiés

- Un stage est limité à 6 mois, avec un délai d'attente avant d'en reprendre un sur le même poste.
- L'aide à l'embauche d'un alternant s'arrête pour les contrats qui démarrent après le 31/12/2026.
- Le régime fiscal des dividendes irlandais annoncé par Thibault n'a pas été vérifié.
