"""Check the live example and show automatic merges and blocked birth-date conflicts."""

import argparse
import csv
import hashlib
from pathlib import Path
import tempfile

import duckdb
import pandas as pd

from build_master import (
    DECISION_FIELDS, MASTER_FIELDS, ORDER_FIELDS as RAW_ORDER_FIELDS,
    STRATEGIES, build, read_csv, reviewed_groups, survive,
)
from load_duckdb import ORDER_FIELDS, read_table
from match import load_rules, make_review_queue, read_customers, score_customers, validate_customers


HOMONYM_PAIRS = [("10232", "10515"), ("10703", "11127"), ("10695", "10815")]


def check_current_inputs(root, db, decisions):
    """Reject saved results when an input or a review decision has changed."""
    rules = load_rules(root)
    if rules["survivorship"] != STRATEGIES:
        raise ValueError("The demo does not support these survivorship rules.")
    customers = read_customers(root / "data/output/customers_std.csv")
    scores = score_customers(customers, rules)
    groups = reviewed_groups(customers.to_dict("records"), decisions.to_dict("records"), rules, scores=scores)
    expected_masters, expected_crosswalk = [], []
    for members, status in groups:
        master, _ = survive(members, status, rules["survivorship"])
        expected_masters.append(tuple(master[field] for field in MASTER_FIELDS))
        expected_crosswalk.extend((row["customer_id"], master["master_id"]) for row in members)
    saved_crosswalk = db.execute("SELECT old_id, master_id FROM crosswalk ORDER BY old_id").fetchall()
    if saved_crosswalk != sorted(expected_crosswalk):
        raise ValueError("Database links are stale. Rebuild after the review or input change.")
    master_fields = ", ".join(MASTER_FIELDS)
    saved_masters = db.execute(f"SELECT {master_fields} FROM customer_master ORDER BY master_id").fetchall()
    if saved_masters != sorted(expected_masters):
        raise ValueError("Database master values are stale. Rebuild before the demo.")
    raw_fields, orders = read_csv(root / "data/raw/orders.csv")
    if set(raw_fields) != set(RAW_ORDER_FIELDS):
        raise ValueError("The raw order columns changed.")
    mapping = dict(expected_crosswalk)
    expected_orders = []
    for number, row in enumerate(orders, 1):
        master_id = mapping.get(row["customer_id"], "")
        expected_orders.append(tuple(row[field] for field in RAW_ORDER_FIELDS) + (
            str(number), master_id, "matched" if master_id else "unmatched",
        ))
    order_fields = ", ".join(ORDER_FIELDS)
    saved_orders = db.execute(
        f"SELECT {order_fields} FROM orders_resolved ORDER BY CAST(source_record AS BIGINT)"
    ).fetchall()
    if saved_orders != expected_orders:
        raise ValueError("Database orders are stale. Rebuild before the demo.")


def run_live_demo(root):
    root = Path(root)
    output = root / "data/output"
    decisions = read_table(root / "review/merge_decisions.csv")
    if not set(DECISION_FIELDS) <= set(decisions.columns):
        raise ValueError("The review file is missing required decision columns.")
    separate = {
        tuple(sorted((row.customer_id_l, row.customer_id_r)))
        for row in decisions.itertuples() if row.decision == "keep_separate"
    }
    if not all(tuple(sorted(pair)) in separate for pair in HOMONYM_PAIRS):
        raise ValueError("The three homonym pairs still need keep_separate review decisions.")
    database = output / "aurimerge.duckdb"
    if not database.is_file():
        raise ValueError("Run the master build and database load before the live demo.")
    with duckdb.connect(str(database), read_only=True) as db:
        check_current_inputs(root, db, decisions)
        mapping = dict(db.execute("SELECT old_id, master_id FROM crosswalk").fetchall())
        if not all(key in mapping for key in ("10423", "11233")):
            raise ValueError("The live example IDs are missing from the crosswalk.")
        if mapping["10423"] != mapping["11233"]:
            raise ValueError("The example pair is not merged. Check its score, decisions, and latest build.")
        counts = dict(db.execute((root / "sql/orders_by_master.sql").read_text(encoding="utf-8")).fetchall())
        order_count = counts.get(mapping["10423"], 0)
        if order_count != 9:
            raise ValueError("The merged example must have nine order rows.")
        for left, right in HOMONYM_PAIRS:
            if left not in mapping or right not in mapping or mapping[left] == mapping[right]:
                raise ValueError("A homonym pair is missing or has been merged.")
        unmatched = db.execute("SELECT COUNT(*) FROM orders_resolved WHERE link_status='unmatched'").fetchone()[0]
    return {"example_orders": order_count, "homonym_pairs": len(HOMONYM_PAIRS), "unmatched_orders": unmatched}


def failure_customers():
    rows = []
    for number in range(1, 5):
        rows.append({
            "customer_id": f"9000{number}",
            "first_name_clean": f"sample{number}", "last_name_clean": f"person{number}",
            "first_name_display": f"Sample{number}", "last_name_display": f"Person{number}",
            "email_clean": f"sample{number}@example.test", "phone_clean": "",
            "birth_date_clean": f"198{number}-01-01", "signup_date_clean": "2026-01-01",
            "address_clean": "", "city_clean": "", "postal_code_clean": "",
            "country_clean": "FR", "marketing_consent_clean": "false", "loyalty_tier_clean": "bronze",
        })
    return pd.DataFrame(rows)


def run_failure_demo(root):
    root = Path(root)
    rules = load_rules(root)
    customers = failure_customers()
    incoming = customers.iloc[0].copy()
    incoming["customer_id"] = "90005"
    incoming["birth_date_clean"] = "1999-01-01"
    customers = validate_customers(pd.concat([customers, incoming.to_frame().T], ignore_index=True))
    pairs = score_customers(customers, rules)
    queue = make_review_queue(pairs, customers, rules)
    new_pair = queue[
        queue.customer_id_l.isin(["90001", "90005"])
        & queue.customer_id_r.isin(["90001", "90005"])
    ]
    if (len(new_pair) != 1 or new_pair.iloc[0]["decision"]
            or not new_pair.iloc[0]["birth_date_conflict"]):
        raise ValueError("The conflicting duplicate must enter review without a merge decision.")
    schema_checks = 0
    changed_inputs = [customers.assign(unexpected_column=""), customers.drop(columns=["email_clean"])]
    for changed in changed_inputs:
        try:
            validate_customers(changed)
        except ValueError:
            schema_checks += 1
    if schema_checks != 2:
        raise ValueError("A changed customer schema was not rejected.")
    with tempfile.TemporaryDirectory(prefix="aurimerge-demo-") as temporary:
        demo_root = Path(temporary)
        for folder in ("data/output", "data/raw", "governance"):
            (demo_root / folder).mkdir(parents=True, exist_ok=True)
        (demo_root / "governance/rules.yaml").write_bytes((root / "governance/rules.yaml").read_bytes())
        source = demo_root / "data/output/customers_std.csv"
        customers.to_csv(source, index=False)
        with (demo_root / "data/raw/orders.csv").open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle).writerow(ORDER_FIELDS[:-3])
        source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        build(demo_root)
        crosswalk = read_table(demo_root / "data/output/crosswalk.csv")
        mapping = dict(zip(crosswalk.old_id, crosswalk.master_id))
        if mapping["90001"] == mapping["90005"]:
            raise ValueError("A duplicate with conflicting birth dates was merged.")
        if hashlib.sha256(source.read_bytes()).hexdigest() != source_hash:
            raise ValueError("The master build changed its input.")
    return {"new_pairs_for_review": len(new_pair), "conflicting_merges": 0, "schema_changes_rejected": schema_checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failure-case", action="store_true", help="Use temporary sample records; no human decisions needed.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        if args.failure_case:
            result = run_failure_demo(root)
            print(f"New conflicting pairs awaiting review: {result['new_pairs_for_review']}.")
            print("Merges with conflicting birth dates: 0. Added and missing columns: rejected.")
        else:
            result = run_live_demo(root)
            print(f"IDs 10423 and 11233: one master, {result['example_orders']} order rows.")
            print(f"Homonym pairs kept separate: {result['homonym_pairs']}.")
            print(f"Unmatched order rows kept: {result['unmatched_orders']}.")
    except Exception as error:
        message = str(error) if isinstance(error, ValueError) else "Check the review file and run the pipeline first."
        raise SystemExit(f"Demo failed: {message}") from None


if __name__ == "__main__":
    main()
