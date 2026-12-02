# Golden Record - One Customer, One Truth

Team ASA Tech - Data Governance for Engineers (EFREI Paris, M2 Data Engineering)

## Problem and scope

The raw ShopFast customer table (`data/raw/customers.csv`) has 1,241 rows (1,233 unique accounts after removing 8 exact duplicates), representing around 1,180 real people. Keeping raw accounts as-is creates three issues:

- Duplicate profiles for the same person with formatting or case differences (for example Camille Rousseau on accounts `10423` and `11233` with 9 orders, or Dunja Heß / Hess).
- Homonyms sharing the same first and last name who are different people and must stay separate (Julien Philippe, Margaret Navarro, Marianne Bruneau).
- GDPR compliance gaps when marketing opt-out (`marketing_consent = false`) or erasure requests are not applied across all accounts of the same person.

The goal is to build a governed customer master (`customer_master.csv`), map every source account via `crosswalk.csv`, and link all 5,207 orders in `orders_resolved.csv`.

## Architecture and governance

```text
data/raw/customers.csv (1,241 rows)
  | 1. Standardisation & exact deduplication (Khalil - Quality & Privacy)
  v
data/output/customers_std.csv (1,233 accounts)
  | 2. Probabilistic matching with Splink + DuckDB (Selim - Custodian)
  v
data/output/pairs_scored.csv + review/review_queue.csv
  |
  v
governance/rules.yaml + review/merge_decisions.csv (manual decisions and holds)
  | 3. Automatic or approved merge & master build (Selim - Custodian)
  v
customer_master.csv (~1,180) + crosswalk.csv (1,233) + orders_resolved.csv (5,207)
```

Governance documents:

- [MDM policy](governance/mdm_policy.md): definitions (`customer` vs `person`), matching thresholds, unmerge procedure, and GDPR rules.
- [Executable rules](governance/rules.yaml): blocking rules, thresholds (`auto_merge: 0.99`, `review_min: 0.50`), and field survivorship rules.
- [RACI matrix](governance/raci.md): role responsibilities with one Accountable (`A`) per activity.

Policy version 2 merges pairs with a fresh score **above 0.99** without review
by Ayoub or approval by Adam. A score of exactly 0.99 still needs manual approval.
Known birth-date conflicts and `keep_separate` or `unsure` decisions block a merge,
including links through other accounts. Manual merges need Ayoub's review and
Adam's approval.

## Team

| Member | Role | Main deliverables |
| :--- | :--- | :--- |
| Adam HAMDI | Owner & Lead | MDM policy, `rules.yaml`, RACI matrix, merge approvals, project framing & slides |
| Ayoub TIR | Steward | Business glossary, human review (`merge_decisions.csv`), 100 labelled pairs, data dictionary |
| Selim ABOULEILA | Custodian | Splink matching (`match.py`), master & crosswalk builder (`build_master.py`), DuckDB/SQL & demo |
| Khalil HAOUARI | Quality & Privacy | Standardisation (`standardise.py`), precision/recall evaluation (`evaluate.py`), PII check |

## Run

Use Python 3.11 and Git. Docker and Git LFS are not needed.

### Windows (PowerShell)

```powershell
git clone https://github.com/pailleur/AuriMerge.git
cd AuriMerge
git switch SELIM
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
.\.venv\Scripts\python.exe src/demo.py --failure-case
```

### macOS

```sh
git clone https://github.com/pailleur/AuriMerge.git
cd AuriMerge
git switch SELIM
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
.venv/bin/python src/demo.py --failure-case
```

For the commands below, use the Python path for your system shown above.

### Team inputs

The pipeline uses:

- Khalil's `data/output/customers_std.csv`, made by `src/standardise.py`.
- Optional `review/merge_decisions.csv` for manual merges and decisions to keep pairs separate.
- Adam's `governance/rules.yaml` (already present).

See the [column and review contracts](docs/matching.md). Missing decisions allow
automatic merges above 0.99; other accounts stay separate. The code never fills
in a reviewer or approver.

The saved matching outputs contain 56 pairs from 1,233 cleaned accounts:
[`review_queue.csv`](review/review_queue.csv) and
[`pairs_scored.csv`](data/output/pairs_scored.csv).
The saved human decisions use policy version 1 and have blank fingerprints.
They do not gate automatic merges. Refresh the metadata before applying a manual
merge under version 2. Existing `keep_separate` and `unsure` decisions still apply.
See the [handoff steps](docs/matching.md#saved-handoff).

```sh
python src/pipeline.py --match-only
# Pairs above 0.99 can merge automatically in the next step.
# Manual merges need current review metadata and Adam's approval.
python src/pipeline.py
python src/demo.py
```

The pipeline runs `standardise.py` when it is present, then matching, master
building, and DuckDB loading. Each build scores the current clean data again;
saved score CSVs cannot trigger an automatic merge. Use `--from-clean` to reuse
a prepared clean file.
It stops if the clean file is missing or its columns change. Review decisions
are never overwritten. Matching replaces the queue, so save decisions separately.

The live demo checks account IDs `10423` and `11233` share a master with nine
orders, and the three reviewed homonym pairs stay separate. It needs the team
inputs above; it does not create approvals to make the checks pass.

`--failure-case` runs on temporary test data. It checks that a duplicate with a
birth-date conflict stays separate and a changed column is rejected.

### File execution order

```mermaid
flowchart LR
    subgraph P["src/pipeline.py (runs 1 → 2 → 3 → 4 · flags: --from-clean, --match-only)"]
        direction LR
        S1["1. src/standardise.py (subprocess · 1,241 → 1,233)"]
        S2["2. src/match.py (run_matching · 759k → 56 pairs)"]
        S3["3. src/build_master.py (build + re-score · Master + 5,207 orders)"]
        S4["4. src/load_duckdb.py (load_database · aurimerge.duckdb)"]
        S1 --> S2 --> S3 --> S4
    end

    S5["5. src/demo.py (+ sql/orders_by_master.sql)"]
    S4 -.-> S5

    SP["src/sample_pairs.py (eval only · 100 pairs)"]
    SH["src/show_pair.py (CLI inspect 2 IDs)"]
    MD["review/merge_decisions.csv (human review & holds)"]
    TS["tests/test_*.py (6 files · independent, run anytime)"]

    S2 -.-> SP
    S2 -.-> SH
    S2 -.-> MD
    MD --> S3
```

### Files

- [Raw data](docs/raw_data.md): source files and row counts.
- [Matching](docs/matching.md): clean columns, scores, and review handoff.
- [Master and orders](docs/master_and_orders.md): field rules and outputs.
- [Ad-hoc DuckDB queries](docs/duckdb_queries.md): copy-pasteable commands to query `aurimerge.duckdb`.
- `data/output/aurimerge.duckdb`: local database rebuilt by `src/load_duckdb.py`.
- `sql/orders_by_master.sql`: count order rows for each master.

Keep `.venv/`, `__pycache__/`, and the DuckDB file local. Only candidate pairs
are scored and saved. Do not copy the prototype's full pair-score file.
