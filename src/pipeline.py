"""Run the custodian stages using the team's cleaned data and decisions."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

from build_master import build
from load_duckdb import load_database
from match import read_customers, run_matching


def run_pipeline(root, from_clean=False, match_only=False):
    root = Path(root)
    raw_files = [root / "data/raw/customers.csv", root / "data/raw/orders.csv"]
    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in raw_files}
    standardise = root / "src/standardise.py"
    if not from_clean and standardise.is_file():
        result = subprocess.run([sys.executable, str(standardise)], cwd=root, capture_output=True)
        if result.returncode:
            raise RuntimeError("Standardisation failed. Check its inputs and column contract.")
    read_customers(root / "data/output/customers_std.csv")
    matching = run_matching(root)
    print(f"Candidate pairs ready for review: {matching['candidate_pairs']}.")
    summary = {"matching": matching}
    if not match_only:
        summary["master"] = build(root)
        summary["database"] = load_database(root)
        print(f"Master records: {summary['master']['master_customers']}; "
              f"approved groups: {summary['master']['merged_groups']}.")
        print(f"Orders kept: {summary['master']['orders']}; "
              f"unmatched: {summary['master']['unmatched_orders']}.")
    if any(hashlib.sha256(path.read_bytes()).hexdigest() != before[path] for path in raw_files):
        raise RuntimeError("A raw file changed during the run.")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-clean", action="store_true", help="Use the existing customers_std.csv.")
    parser.add_argument("--match-only", action="store_true", help="Stop after creating the review queue.")
    args = parser.parse_args()
    try:
        run_pipeline(Path(__file__).resolve().parents[1], args.from_clean, args.match_only)
    except (FileNotFoundError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
    except Exception as error:
        raise SystemExit(f"Pipeline failed ({type(error).__name__}). Check inputs, decisions, and rules.") from None


if __name__ == "__main__":
    main()
