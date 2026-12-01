
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def load_customers():
    std = ROOT / "data/output/customers_std.csv"
    if std.exists():
        return pd.read_csv(std, dtype=str, keep_default_na=False)
    print("(customers_std.csv not found, showing the raw file)\n")
    raw = pd.read_csv(ROOT / "data/raw/customers.csv", dtype=str, keep_default_na=False)
    return raw.drop_duplicates()


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python src/show_pair.py <customer_id_1> <customer_id_2>")
    left_id, right_id = sys.argv[1], sys.argv[2]
    customers = load_customers().drop_duplicates("customer_id").set_index("customer_id")
    for cid in (left_id, right_id):
        if cid not in customers.index:
            raise SystemExit(f"Unknown customer_id: {cid}")
    left, right = customers.loc[left_id], customers.loc[right_id]

    print(f"{'field':<26}{left_id:<34}{right_id:<34}same?")
    print("-" * 100)
    for field in customers.columns:
        a, b = left[field], right[field]
        if a == "" or b == "":
            flag = "?"          # missing value: no evidence either way
        else:
            flag = "=" if a.strip().lower() == b.strip().lower() else "DIFF"
        print(f"{field:<26}{a[:32]:<34}{b[:32]:<34}{flag}")


if __name__ == "__main__":
    main()