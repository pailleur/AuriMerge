# Politique MDM - Golden Record (ShopFast)

- Version de la politique : 1
- Data Owner & Lead : Adam HAMDI
- Equipe : ASA Tech (T5 - Golden Record: One Customer, One Truth)

## 1. Perimetre et definitions

- Compte client (`customer_id`) : ligne issue de la base source ShopFast (1 241 lignes brutes, 1 233 comptes uniques apres suppression des 8 doublons exacts).
- Personne physique (`master_id` / Golden Record) : client reel unique consolide (environ 1 180 personnes attendues).
- Doublon : plusieurs comptes appartenant a la meme personne physique (ex. Camille Rousseau avec les comptes `10423` et `11233`, ou la variante Dunja Heß / Hess).
- Homonyme : deux personnes differentes qui ont le meme prenom et le meme nom mais pas la meme date de naissance, email, telephone ou ville (Julien Philippe, Margaret Navarro, Marianne Bruneau). Un homonyme ne doit jamais etre fusionne.

## 2. Regles de matching et seuils

Les regles sont definies dans `governance/rules.yaml` :

1. Blocking : une paire est comparee si elle partage au moins un critere fort (email nettoye, telephone nettoye, nom + date de naissance, ou prenom + nom).
2. Seuils de score (`Splink`) :
   - `score >= 0.99` : fusion automatique (`auto_merge`), uniquement s'il n'y a pas de conflit sur la date de naissance.
   - `0.50 <= score < 0.99` : envoye dans `review/review_queue.csv` pour revue humaine.
   - `score < 0.50` : comptes gardes separes.
3. Conflit de date de naissance : si deux fiches ont deux dates de naissance connues differentes, la fusion automatique est bloquee (`never_auto_merge`) et la paire passe en revue humaine.
4. Changement de seuil : toute modification des seuils ou des regles de survivance doit etre validee par le Data Owner avec mise a jour de `policy_version`.

## 3. Validation des fusions

- Data Steward (Ayoub TIR) : verifie les paires de `review_queue.csv` dans `customers_std.csv`, choisit `merge`, `keep_separate` ou `unsure` et ajoute une justification dans `review/merge_decisions.csv`.
- Data Owner & Lead (Adam HAMDI) : relit les decisions et remplit `approver` et `approved_at`.
- Data Custodian (Selim ABOULEILA) : applique uniquement les fusions `auto_merge` valides et les lignes `merge` qui ont un `approver` renseigne. Le statut `unsure` reste separe tant qu'il n'est pas tranche.

## 4. Annulation d'une fusion (Unmerge)

Si une fusion a ete faite par erreur :

1. Le Steward passe la ligne concernee a `keep_separate` dans `review/merge_decisions.csv` en precisant la raison, puis le Data Owner valide (`approved_at`).
2. Le Custodian relance `src/pipeline.py` (`build_master.py`). Le fichier `crosswalk.csv` reattribue un `master_id` propre a chaque compte separe.
3. Le fichier `orders_resolved.csv` est regenere via le nouveau `crosswalk.csv` pour rattacher les commandes au bon client.

## 5. Survivance et RGPD

- Regles par colonne : chaque champ du Golden Record suit la regle definie dans `governance/rules.yaml` (identite du compte le plus recent, bloc adresse complet pris sur une meme ligne, date d'inscription la plus ancienne `earliest`, niveau de fidelite le plus eleve).
- Consentement marketing (`false_wins`) : si au moins un compte source a `marketing_consent = false`, le Golden Record passe a `false`. Il vaut `true` uniquement si tous les comptes fusionnes sont a `true`.
- Droit a l'effacement : le `crosswalk.csv` relie chaque `old_customer_id` a son `master_id`, ce qui permet de retrouver et supprimer tous les comptes d'une personne en cas de demande RGPD.
- Logs sans donnees personnelles : `review_queue.csv` et `merge_log.csv` contiennent uniquement des identifiants (`pair_id`, `customer_id`, `master_id`), sans nom, email ni telephone.