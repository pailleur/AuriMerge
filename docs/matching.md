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
assumption cannot be used safely. Scores need human review; they are not a
measured accuracy result.

Outputs:

- `data/output/pairs_scored.csv`: candidate IDs, scores, and agreement flags.
- `review/review_queue.csv`: the same evidence, a suggestion, and blank review fields.

Suggestions use Adam's thresholds. A birth-date conflict suggests keeping the
pair separate. Even a high score needs a recorded human approval before a merge.
No customer names or contact values are copied into the queue.

## Saved handoff

Run on 2 December 2026 using the team's `customers_std.csv` and policy version 1:

- 1,233 cleaned accounts.
- 56 pairs in `data/output/pairs_scored.csv`.
- The same 56 pairs in `review/review_queue.csv`.
- No merges or review decisions made by this run.

Regenerate both files with `python src/match.py`. This leaves the source data,
saved decisions, and labels unchanged.

The current `merge_decisions.csv` is an empty template. For each reviewed pair,
Ayoub copies `policy_version` and `source_fingerprint` from the new queue, then
fills in the decision, reason, and reviewer. Adam fills in the approver for merges.
Keep only completed rows in the decision file; unfinished rows stay in the queue.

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
- `approver`: `Adam HAMDI` for each merge; blank for other decisions.

Only save completed decisions. Keep unfinished rows in the queue. Names are
checked without case sensitivity. These fields record the team's sign-off;
the program cannot verify who typed them. Do not fill them for someone else.

The fingerprint ties the decision to the exact cleaned pair. Changed source
values or a changed policy version require a new review. Repeated decisions,
unknown IDs, conflicting dates, or a merge that joins a pair held separate stop
the build. An `unsure` pair stays separate too.
