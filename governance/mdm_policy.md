# Politique MDM - Golden Record (ShopFast)

- Policy version: 2
- Data Owner & Lead : Adam HAMDI
- Equipe : ASA Tech (T5 - Golden Record: One Customer, One Truth)

## 1. Perimetre et definitions

- Compte client (`customer_id`) : ligne issue de la base source ShopFast (1 241 lignes brutes, 1 233 comptes uniques apres suppression des 8 doublons exacts).
- Personne physique (`master_id` / Golden Record) : client reel unique consolide (environ 1 180 personnes attendues).
- Doublon : plusieurs comptes appartenant a la meme personne physique (ex. Camille Rousseau avec les comptes `10423` et `11233`, ou la variante Dunja Heß / Hess).
- Homonyme : deux personnes differentes qui ont le meme prenom et le meme nom mais pas la meme date de naissance, email, telephone ou ville (Julien Philippe, Margaret Navarro, Marianne Bruneau). Un homonyme ne doit jamais etre fusionne.

## 2. Matching rules and thresholds

The rules are defined in `governance/rules.yaml`:

1. Blocking: compare pairs sharing a clean email, clean phone, last name + birth date, or first name + last name.
2. Splink score suggestions:
   - `score > 0.99`: automatic merge, with no review by Ayoub or approval by Adam.
   - `0.50 <= score <= 0.99`: human review. Exactly 0.99 does not allow an automatic merge.
   - `score < 0.50`: suggest keeping the accounts separate.
3. Keep all candidates in `review/review_queue.csv`. Each master build scores the current clean data again; saved scores cannot trigger an automatic merge.
4. Known birth-date conflicts prevent joins. A `keep_separate` or `unsure` decision also prevents joining that pair, even through other accounts. These holds apply with old or blank review metadata.
5. The Data Owner owns the thresholds and field rules. Change `policy_version` when these rules change.

## 3. Automatic and manual merges

- Automatic merges use fresh scores above 0.99. They do not need a reviewer or approver, and old or missing human merge metadata does not block them. The program does not write human sign-offs.
- Data Steward (Ayoub TIR): reviews manual cases and records `merge`, `keep_separate`, or `unsure` with a reason in `review/merge_decisions.csv`.
- Data Owner & Lead (Adam HAMDI): approves manual merges. The decision must name Ayoub as reviewer and Adam as approver, with a reason, the current policy version, and the current source fingerprint. Record approval dates for the team; the code checks the names and current metadata.
- Data Custodian (Selim ABOULEILA): applies automatic and valid manual merges, checks group conflicts, and rebuilds the master and order links. Blank decision rows are skipped. Accounts without an allowed merge stay separate.
- `review_status` distinguishes `auto_merged`, `merged` (manual), and `mixed_merge` groups. Separate accounts use `single` or `held_separate`. Provenance and summary counts show the merge method.

## 4. Unmerge

If a merge was wrong:

1. Save `keep_separate` for the pair in `review/merge_decisions.csv`, with a reason. No approval is needed to enforce a hold; `unsure` also blocks a merge.
2. The Custodian reruns `src/pipeline.py`. The hold prevents a direct join or a join through other accounts, even if the score is above 0.99.
3. The build creates new groups and updates `crosswalk.csv` and `orders_resolved.csv` to use the current links.

## 5. Survivance et RGPD

- Regles par colonne : chaque champ du Golden Record suit la regle definie dans `governance/rules.yaml` (identite du compte le plus recent, bloc adresse complet pris sur une meme ligne, date d'inscription la plus ancienne `earliest`, niveau de fidelite le plus eleve).
- Consentement marketing (`false_wins`) : si au moins un compte source a `marketing_consent = false`, le Golden Record passe a `false`. Il vaut `true` uniquement si tous les comptes fusionnes sont a `true`.
- Droit a l'effacement : le `crosswalk.csv` relie chaque `old_customer_id` a son `master_id`, ce qui permet de retrouver et supprimer tous les comptes d'une personne en cas de demande RGPD.
- Logs sans donnees personnelles : `review_queue.csv` et `merge_log.csv` contiennent uniquement des identifiants (`pair_id`, `customer_id`, `master_id`), sans nom, email ni telephone.
