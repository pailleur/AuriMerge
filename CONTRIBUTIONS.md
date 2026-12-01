# Contributions - ASA Tech

Project: Golden Record - One Customer, One Truth (ShopFast)
Repository: https://github.com/pailleur/AuriMerge

## Development approach

We started by building an initial proof-of-concept to test and validate the Splink and DuckDB entity resolution logic on the ShopFast dataset. Using this technical baseline, the team structured the final repository around four governance roles:

1. Formalizing business rules, thresholds, RACI responsibilities, and GDPR controls in `governance/`.
2. Completing manual pair labelling (`review/labelled_pairs.csv`) and the Steward-to-Owner review workflow (`review/merge_decisions.csv`).
3. Optimizing storage by saving only candidate pairs in `data/output/pairs_scored.csv` instead of the full Cartesian pair table.

## Team members and responsibilities

### Adam HAMDI - Owner & Lead (GitHub: `pailleur`)
- Initialized the repository structure and coordinated branch integration.
- Defined business definitions, matching thresholds (`auto_merge: 0.99`, `review_min: 0.50`), unmerge procedure, and GDPR rules in `governance/mdm_policy.md`.
- Authored executable matching and survivorship rules in `governance/rules.yaml`.
- Created the responsibility matrix in `governance/raci.md` with one Accountable (`A`) per activity.
- Reviewed and approved merge decisions (`approver` and `approved_at` columns in `review/merge_decisions.csv`).
- Wrote the project overview in `README.md`, `CONTRIBUTIONS.md`, and the presentation deck in `slides/golden_record.pdf`.

### Ayoub TIR - Steward
- Defined key domain terms (`customer`, `person`, `golden record`, `crosswalk`, `homonym`) in `docs/glossary.md`.
- Reviewed candidate pairs from `review/review_queue.csv` and documented each decision in `review/merge_decisions.csv` (keeping the three homonym pairs separate).
- Implemented `src/sample_pairs.py` and labelled the 100-pair evaluation sample in `review/labelled_pairs.csv`.
- Documented output schemas and survivorship rules in `docs/data_dictionary.csv`.

### Selim ABOULEILA - Custodian (GitHub: `Selim-Abouleila`)
- Built the Splink + DuckDB probabilistic matching module (`src/match.py`) and candidate queue export.
- Implemented master record consolidation, crosswalk mapping, and order resolution (`src/build_master.py`).
- Created the DuckDB loader (`src/load_duckdb.py`), validation query (`sql/orders_by_master.sql`), pipeline orchestrator (`src/pipeline.py`), and live demo script (`src/demo.py`).
- Wrote the technical setup and execution instructions in `README.md`.

### Khalil HAOUARI - Quality & Privacy
- Implemented data cleaning and exact duplicate removal (`src/standardise.py`) along with unit tests (`tests/test_standardise.py`).
- Created the data classification matrix in `governance/classification_matrix.csv`.
- Implemented precision/recall evaluation (`src/evaluate.py`) and wrote `docs/quality_report.md`.
- Implemented the automated PII check (`src/check_no_pii.py`) to verify that logs and reports contain no personal data.