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

This branch contains Selim's custodian work. The full run also needs:

- Khalil's `data/output/customers_std.csv`, made by `src/standardise.py`.
- Ayoub's `review/merge_decisions.csv`, with Adam's approval for each merge.
- Adam's `governance/rules.yaml` (already present).

See the [column and review contracts](docs/matching.md). Missing decisions keep
all accounts separate. The code never fills in a reviewer or approver.

```sh
python src/pipeline.py --match-only
# Ayoub reviews review/review_queue.csv and saves merge_decisions.csv.
# Adam fills the approver column for approved merges.
python src/pipeline.py
python src/demo.py
```

The pipeline runs `standardise.py` when it is present, then matching, master
building, and DuckDB loading. Use `--from-clean` to reuse a prepared clean file.
It stops if the clean file is missing or its columns change. Review decisions
are never overwritten. Matching replaces the queue, so save decisions separately.

The live demo checks account IDs `10423` and `11233` share a master with nine
orders, and the three reviewed homonym pairs stay separate. It needs the team
inputs above; it does not create approvals to make the checks pass.

`--failure-case` runs on temporary test data. It checks that a new duplicate
goes to review, stays separate without approval, and a changed column is rejected.

### Files

- [Raw data](docs/raw_data.md): source files and row counts.
- [Matching](docs/matching.md): clean columns, scores, and review handoff.
- [Master and orders](docs/master_and_orders.md): field rules and outputs.
- `data/output/aurimerge.duckdb`: local database rebuilt by `src/load_duckdb.py`.
- `sql/orders_by_master.sql`: count order rows for each master.

Keep `.venv/`, `__pycache__/`, and the DuckDB file local. Only candidate pairs
are scored and saved. Do not copy the prototype's full pair-score file.
