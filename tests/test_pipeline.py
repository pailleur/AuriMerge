"""Run the custodian stages on a small temporary project."""

import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from build_master import DECISION_FIELDS, ORDER_FIELDS, write_csv
from demo import failure_customers
from pipeline import run_pipeline

ROOT = Path(__file__).resolve().parents[1]


class PipelineTests(unittest.TestCase):
    def test_auto_merge_and_later_veto_keep_all_orders(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for folder in ("data/raw", "data/output", "governance", "review"):
                (root / folder).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "governance/rules.yaml", root / "governance/rules.yaml")
            customers = failure_customers()
            duplicate = customers.iloc[0].copy()
            duplicate["customer_id"] = "90005"
            customers = pd.concat([customers, duplicate.to_frame().T], ignore_index=True)
            customers.to_csv(root / "data/output/customers_std.csv", index=False)
            customers.to_csv(root / "data/raw/customers.csv", index=False)
            orders = []
            for customer_id in ["90001"] * 4 + ["90005"] * 5:
                row = dict.fromkeys(ORDER_FIELDS, "")
                row.update(order_id="repeated", customer_id=customer_id)
                orders.append(row)
            write_csv(root / "data/raw/orders.csv", ORDER_FIELDS, orders)
            summary = run_pipeline(root, from_clean=True)
            self.assertEqual(summary["master"]["master_customers"], 4)
            self.assertEqual(summary["master"]["merged_groups"], 1)
            self.assertFalse((root / "review/merge_decisions.csv").exists())
            resolved = pd.read_csv(root / "data/output/orders_resolved.csv", dtype=str)
            self.assertEqual(len(resolved), 9)
            self.assertEqual(resolved.master_id.nunique(), 1)
            veto = dict.fromkeys(DECISION_FIELDS, "")
            veto.update(customer_id_l="90001", customer_id_r="90005", decision="keep_separate")
            write_csv(root / "review/merge_decisions.csv", DECISION_FIELDS, [veto])
            summary = run_pipeline(root, from_clean=True)
            self.assertEqual(summary["master"]["master_customers"], 5)
            self.assertEqual(summary["master"]["merged_groups"], 0)
            resolved = pd.read_csv(root / "data/output/orders_resolved.csv", dtype=str)
            self.assertEqual(len(resolved), 9)
            self.assertEqual(resolved.master_id.nunique(), 2)

    def test_clean_run_is_repeatable_and_keeps_source_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for folder in ("data/raw", "data/output", "governance", "review"):
                (root / folder).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "governance/rules.yaml", root / "governance/rules.yaml")
            source = root / "data/raw/customers.csv"
            source.write_text("customer_id\n90001\n", encoding="utf-8")
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            failure_customers().to_csv(root / "data/output/customers_std.csv", index=False)
            rows = [{field: "" for field in ORDER_FIELDS} for _ in range(3)]
            for row, customer in zip(rows, ["90001", "90001", "missing"]):
                row.update(order_id="repeated", customer_id=customer)
            pd.DataFrame(rows).to_csv(root / "data/raw/orders.csv", index=False)
            first = run_pipeline(root, from_clean=True)
            second = run_pipeline(root, from_clean=True)
            self.assertEqual(first, second)
            self.assertEqual(first["master"]["orders"], 3)
            self.assertEqual(first["master"]["unmatched_orders"], 1)
            self.assertEqual(first["master"]["merged_groups"], 0)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)
            self.assertFalse((root / "review/merge_decisions.csv").exists())

    def test_missing_team_input_stops_with_a_clear_message(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "data/raw").mkdir(parents=True)
            for name in ("customers.csv", "orders.csv"):
                (root / "data/raw" / name).write_text("customer_id\n", encoding="utf-8")
            with self.assertRaisesRegex(FileNotFoundError, "standardisation"):
                run_pipeline(root)


if __name__ == "__main__":
    unittest.main()
