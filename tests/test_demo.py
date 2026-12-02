import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from build_master import DECISION_FIELDS, ORDER_FIELDS, build, write_csv
from demo import HOMONYM_PAIRS, failure_customers, run_failure_demo, run_live_demo
from load_duckdb import load_database
from match import load_rules, source_fingerprint


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class DemoTests(unittest.TestCase):
    def prepare_live(self, root):
        for folder in ("data/output", "data/raw", "review", "sql", "governance"):
            (root / folder).mkdir(parents=True)
        shutil.copyfile(PROJECT_ROOT / "sql/orders_by_master.sql", root / "sql/orders_by_master.sql")
        shutil.copyfile(PROJECT_ROOT / "governance/rules.yaml", root / "governance/rules.yaml")
        templates = failure_customers().to_dict("records")
        pairs = [("10423", "11233"), *HOMONYM_PAIRS]
        customers = [{**template, "customer_id": value}
                     for template, pair in zip(templates, pairs) for value in pair]
        lookup = {row["customer_id"]: row for row in customers}
        write_csv(root / "data/output/customers_std.csv", list(templates[0]), customers)
        decisions = []
        for left, right in HOMONYM_PAIRS:
            decisions.append({
                "customer_id_l": left, "customer_id_r": right, "decision": "keep_separate",
                "reason": "Test fixture.", "reviewer": "Ayoub TIR",
                "approver": "", "policy_version": str(load_rules(root)["policy_version"]),
                "source_fingerprint": source_fingerprint([lookup[left], lookup[right]]),
            })
        write_csv(root / "review/merge_decisions.csv", DECISION_FIELDS, decisions)
        orders = [{**dict.fromkeys(ORDER_FIELDS, ""), "order_id": str(number),
                   "customer_id": "10423" if number < 5 else "11233"} for number in range(1, 10)]
        orders.append({**dict.fromkeys(ORDER_FIELDS, ""), "order_id": "10", "customer_id": "missing"})
        write_csv(root / "data/raw/orders.csv", ORDER_FIELDS, orders)
        build(root)
        load_database(root)
        return decisions, orders

    def test_birth_conflict_requires_review_and_source_is_unchanged(self):
        path = PROJECT_ROOT / "governance/rules.yaml"
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        result = run_failure_demo(PROJECT_ROOT)
        self.assertEqual(result, {
            "new_pairs_for_review": 1, "conflicting_merges": 0, "schema_changes_rejected": 2,
        })
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_live_demo_checks_order_rows_and_homonyms(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.prepare_live(root)
            database = root / "data/output/aurimerge.duckdb"
            self.assertEqual(run_live_demo(root), {"example_orders": 9, "homonym_pairs": 3, "unmatched_orders": 1})
            with duckdb.connect(str(database)) as db:
                status = db.execute("SELECT review_status FROM customer_master WHERE customer_id='10423'").fetchone()[0]
                self.assertEqual(status, "auto_merged")
                db.execute("DELETE FROM orders_resolved WHERE source_record='9'")
            with self.assertRaisesRegex(ValueError, "orders are stale"):
                run_live_demo(root)

    def test_new_veto_cannot_use_old_automatically_merged_database(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            decisions, _ = self.prepare_live(root)
            decisions.append({
                **dict.fromkeys(DECISION_FIELDS, ""),
                "customer_id_l": "10423", "customer_id_r": "11233",
                "decision": "unsure", "reason": "Needs another check.",
            })
            write_csv(root / "review/merge_decisions.csv", DECISION_FIELDS, decisions)
            with self.assertRaisesRegex(ValueError, "links are stale"):
                run_live_demo(root)

    def test_changed_raw_orders_cannot_use_old_database(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, orders = self.prepare_live(root)
            orders[0]["total_amount_eur"] = "10.00"
            write_csv(root / "data/raw/orders.csv", ORDER_FIELDS, orders)
            with self.assertRaisesRegex(ValueError, "orders are stale"):
                run_live_demo(root)


if __name__ == "__main__":
    unittest.main()
