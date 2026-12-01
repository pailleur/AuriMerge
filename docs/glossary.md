# Business glossary - Golden Record (ShopFast)

Steward: Ayoub TIR · Owner of the definitions: Adam HAMDI (Data Owner) · Policy version: 1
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
| Duplicate | Two or more different accounts that belong to the same person. | Found by matching, then merged only if the policy allows it (score + human approval). | 53 pairs, for example Camille (10423 / 11233) and Dunja Heß / HESS. | `review/merge_decisions.csv` |
| Homonym | Two different people who have the same first name and last name. | Same name but different birth date, email, phone or city -> never merged. | Julien Philippe (10703 / 11127), Margaret Navarro, Marianne Bruneau. | `review/merge_decisions.csv` (keep_separate) |
| Candidate pair | Two accounts that share at least one blocking rule and are scored by Splink. | Blocking rules in `governance/rules.yaml` (same email, same phone, same last name + birth date, same first + last name). | 10423 / 11233 share the same email. | `data/output/pairs_scored.csv` |
| Match probability | The Splink score between 0 and 1 saying how likely two accounts are the same person. | >= 0.99 auto merge (if no birth date conflict), 0.50-0.99 human review, < 0.50 kept separate. | Camille's pair is close to 1. | `pairs_scored.csv`, `review_queue.csv` |
| Review queue | The list of candidate pairs a human must check before any merge. | Pairs with a score >= 0.50, with only IDs and agree/disagree flags (no names). | `suggested_action = review`. | `review/review_queue.csv` |
| Merge decision | The decision of the Steward on one pair, approved by the Data Owner. | `merge`, `keep_separate` or `unsure` + a reason; only `merge` with an approver is applied. `unsure` stays separate. | Homonyms -> `keep_separate`. | `review/merge_decisions.csv` |
| Survivorship rule | The rule that chooses which value of the accounts goes into the golden record. | One rule per column in `governance/rules.yaml`. | `marketing_consent`: false wins (GDPR). `signup_date`: earliest. | `governance/rules.yaml` |
| Unmerge | Cancelling a wrong merge. | Steward changes the decision to `keep_separate`, Data Owner approves, Custodian reruns the pipeline. | If two homonyms had been merged by mistake. | `governance/mdm_policy.md` section 4 |
| Labelled pair | A pair of accounts checked by hand and marked same person (1) or not (0). | 100 pairs, used only to measure quality, never to tune the rules. | Heß pair labelled 1, Julien Philippe pair labelled 0. | `review/labelled_pairs.csv` |
| Precision | Among the merges we made, the share that are correct. | correct merges / all merges. | Merging a homonym lowers precision. | `docs/quality_report.md` |
| Recall | Among the real duplicates, the share we found. | duplicates found / all real duplicates. | Missing Heß because of the ß lowers recall. | `docs/quality_report.md` |

## Decisions written down

| Date | Decision | Decided by |
|---|---|---|
| 2026-12-01 | "Customer" in reports means **account**. When we talk about real humans we say **person** (golden record). | Adam HAMDI (Data Owner) |
| 2026-12-01 | A shared name alone is never enough to say two accounts are the same person. | Adam HAMDI (Data Owner) |