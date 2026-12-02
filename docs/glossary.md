# Business glossary - Golden Record (ShopFast)

Steward: Ayoub TIR · Owner of the definitions: Adam HAMDI (Data Owner) · Policy version: 2
Status of every term: **proposed** by the Steward, **approved** when the Data Owner merges the pull request that adds it.
Rule: one term = one definition. If two teams use a word differently, the Data Owner decides and we write it here.

| Term | Definition (one sentence) | Rule / how we recognise it | Example | Where in the project |
|---|---|---|---|---|
| Customer account | One row of the ShopFast customer table, identified by `customer_id`. | 1 241 raw rows - 8 exact duplicates = 1 233 accounts. | 10423 and 11233 are two accounts. | `data/raw/customers.csv`, `customers_std.csv` |
| Person | A real human being, who can own one or several customer accounts. | Two accounts are the same person only if several identity fields agree (email, phone, birth date, name). | Camille Rousseau = 1 person with 2 accounts. | `customer_master.csv` |
| Golden record (master record) | The single best record we keep for one person, built from all her accounts. | One row per person, every field chosen with a survivorship rule. | About 1 180 golden records for 1 233 accounts. | `data/output/customer_master.csv` |
| master_id | The identifier of a golden record. | `M_` + hash of the smallest `customer_id` of the group, so it is stable between runs. | Camille's accounts both point to the same `M_...`. | `customer_master.csv`, `crosswalk.csv` |
| Crosswalk | The table that translates every old `customer_id` into its `master_id`. | Each of the 1 233 accounts appears exactly once (`old_id` -> `master_id`). | `10423 -> M_x` and `11233 -> M_x`. | `data/output/crosswalk.csv` |
| Exact duplicate | Two raw rows where every column, including `customer_id`, is identical. | Removed automatically during standardisation, no review needed. | 8 exact duplicates in the raw file. | `src/standardise.py` |
| Duplicate | Two or more different accounts that belong to the same person. | A fresh score above 0.99 allows an automatic merge; other merges need human approval. Birth-date conflicts and explicit holds prevent joins. | Accounts 10423 and 11233. | `data/output/pairs_scored.csv`, `review/merge_decisions.csv` |
| Homonym | Two different people who have the same first name and last name. | A known birth-date conflict or `keep_separate` decision prevents a join. A shared name is not proof of identity. | Julien Philippe (10703 / 11127), Margaret Navarro, Marianne Bruneau. | `review/merge_decisions.csv` (keep_separate) |
| Candidate pair | Two accounts that share at least one blocking rule and are scored by Splink. | Blocking rules in `governance/rules.yaml` (same email, same phone, same last name + birth date, same first + last name). | 10423 / 11233 share the same email. | `data/output/pairs_scored.csv` |
| Match probability | The model's estimate, from 0 to 1, that two accounts are the same person. | Above 0.99 allows automatic merging; 0.50 to 0.99 needs review; below 0.50 suggests keeping separate. Conflicts and holds still prevent joins. | Exactly 0.99 does not allow an automatic merge. | `pairs_scored.csv`, `review_queue.csv` |
| Review queue | All scored candidate pairs with evidence and a suggested action. | Contains `auto_merge`, `review`, and `keep_separate` suggestions; no customer names or contact values. | `suggested_action = auto_merge` needs no human sign-off. | `review/review_queue.csv` |
| Merge decision | A saved human decision to merge a pair, keep it separate, or leave it unsure. | Manual merges need current review metadata and approval. Automatic merges do not. `keep_separate` and `unsure` always prevent joining the pair. | Homonyms -> `keep_separate`. | `review/merge_decisions.csv` |
| Survivorship rule | The rule that chooses which value of the accounts goes into the golden record. | One rule per column in `governance/rules.yaml`. | `marketing_consent`: false wins (GDPR). `signup_date`: earliest. | `governance/rules.yaml` |
| Unmerge | Cancelling a wrong merge. | Save `keep_separate` for the pair and rebuild. This hold also blocks automatic joins through other accounts. | If two homonyms had been merged by mistake. | `governance/mdm_policy.md` section 4 |
| Labelled pair | A pair of accounts checked by hand and marked same person (1) or not (0). | 100 pairs, used only to measure quality, never to tune the rules. | Heß pair labelled 1, Julien Philippe pair labelled 0. | `review/labelled_pairs.csv` |
| Precision | Among the merges we made, the share that are correct. | correct merges / all merges. | Merging a homonym lowers precision. | `docs/quality_report.md` |
| Recall | Among the real duplicates, the share we found. | duplicates found / all real duplicates. | Missing Heß because of the ß lowers recall. | `docs/quality_report.md` |

## Decisions written down

| Date | Decision | Decided by |
|---|---|---|
| 2026-12-01 | "Customer" in reports means **account**. When we talk about real humans we say **person** (golden record). | Adam HAMDI (Data Owner) |
| 2026-12-01 | A shared name alone is never enough to say two accounts are the same person. | Adam HAMDI (Data Owner) |
