# Matching

`src/match.py` adapts the Splink matcher from Selim's AuriMerge prototype.
It reads `data/output/customers_std.csv` and `governance/rules.yaml`.

## Clean file contract

Use exactly these columns, in any order. All values are text; missing values are blank.

| Columns | Format |
| --- | --- |
| `customer_id` | Unique, nonblank ID |
| `first_name_clean`, `last_name_clean` | Lowercase, no accents; `ss` for `ß` |
| `first_name_display`, `last_name_display` | Names for display |
| `email_clean` | Lowercase, no spaces |
| `phone_clean` | E.164, such as `+33600000000` |
| `birth_date_clean`, `signup_date_clean` | `YYYY-MM-DD` |
| `address_clean`, `city_clean` | Clean text |
| `postal_code_clean` | Five digits |
| `country_clean` | `FR`, `DE`, `ES`, or `BE` |
| `marketing_consent_clean` | `true` or `false` |
| `loyalty_tier_clean` | `bronze`, `silver`, `gold`, or `platinum` |

Missing, extra, or repeated columns stop the run. Duplicate IDs, invalid dates,
and invalid coded values also stop it. Cleaning belongs to `standardise.py`.

## Scores

Only pairs that meet a blocking rule in `rules.yaml` are scored. A missing value
never counts as agreement. Email, phone, and birth date use exact comparison.
Names, address, and city also use a fuzzy comparison at 0.85.

The model uses the prototype's training approach: prior recall assumption 0.7,
random seed 42, then training on first-name and last-name blocks. Runs with fewer
than 50 records use Splink's starting parameters for small tests. Empty training
blocks are skipped; parameters without training evidence keep their starting
values. Very dense prior blocks also keep the starting prior when the recall
assumption cannot be used safely. Scores are model estimates, not measured accuracy.

Outputs:

- `data/output/pairs_scored.csv`: candidate IDs, scores, and agreement flags.
- `review/review_queue.csv`: the same evidence, a suggestion, and blank review fields.

Policy version 2 uses these suggestions:

- `auto_merge`: score **above 0.99**, with no known birth-date conflict.
- `review`: score from 0.50 to 0.99, including exactly 0.99.
- `keep_separate`: score below 0.50, or a known birth-date conflict.

All candidate pairs stay in the queue. Automatic merges need neither Ayoub's
review nor Adam's approval. `build_master.py` scores the current clean data again;
it never trusts a saved score CSV to approve an automatic merge. A saved
`keep_separate` or `unsure` decision still blocks the merge, even through other
accounts. No customer names or contact values are copied into the queue.

## Saved handoff

The matching outputs use the team's `customers_std.csv`:

- 1,233 cleaned accounts.
- 56 pairs in `data/output/pairs_scored.csv`.
- The same 56 pairs in `review/review_queue.csv`.
- Matching only writes scores and a queue; it does not merge accounts.

Regenerate both files with `python src/match.py`. This leaves the source data,
saved decisions, and labels unchanged.

The saved decision file has 53 `merge` and 3 `keep_separate` rows. It still uses
policy version 1 and has blank fingerprints. These old merge details do not gate
automatic merges. For a manual merge, Ayoub must review the current pair and copy
`policy_version` and `source_fingerprint` from the new queue. Adam then approves it.
Existing `keep_separate` and `unsure` rows remain active, even with old metadata.

## Review handoff

Ayoub saves reviewed rows in `review/merge_decisions.csv`. Keep these columns:

```text
customer_id_l,customer_id_r,decision,reason,reviewer,approver,policy_version,source_fingerprint
```

The queue already provides both IDs, the policy version, and the fingerprint.
It can be copied with all its columns; extra evidence columns are allowed.

- `decision`: `merge`, `keep_separate`, or `unsure`.
- `reason`: a short reason using IDs and field names, without personal values.
- `reviewer`: `Ayoub TIR`.
- `approver`: `Adam HAMDI` for a manual merge; not required for automatic merges or holds.

Rows with a blank decision are pending and skipped. A manual merge needs a reason,
the current policy version and fingerprint, Ayoub as reviewer, and Adam as approver.
An incomplete manual `merge` row stops the build.
Names are checked without case sensitivity. These fields record the team's sign-off;
the program cannot verify who typed them. Automatic merges do not create sign-offs.

The fingerprint ties a manual merge decision to the exact cleaned pair. Changed
source values or a changed policy version require a new review for that manual
merge. Automatic merges use fresh scores and do not depend on old or missing
merge approval metadata. Known birth-date conflicts prevent a merge. Explicit
`keep_separate` and `unsure` decisions always keep their two accounts apart,
including when other pairs would link them into the same group.
