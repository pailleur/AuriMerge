import csv
from pathlib import Path
import sys
import tempfile
import unittest

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from load_duckdb import ORDER_FIELDS, load_database


class LoadDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "data/output"
        self.output.mkdir(parents=True)
        self.write("customer_master", ["master_id", "postal_code"], [["M1", "01234"], ["M2", ""]])
        self.write("crosswalk", ["old_id", "master_id"], [["001", "M1"], ["002", "M2"]])
        self.orders = [
            ["O1", "001", "2026-01-01", "paid", "web", "FR", "1.20", "1", "M1", "matched"],
            ["O1", "001", "2026-01-01", "paid", "web", "FR", "1.20", "2", "M1", "matched"],
            ["O2", "099", "2026-01-01", "paid", "web", "FR", "2.00", "3", "", "unmatched"],
        ]
        self.write("orders_resolved", ORDER_FIELDS, self.orders)

    def write(self, name, fields, rows):
        with (self.output / f"{name}.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(fields)
            writer.writerows(rows)

    def test_keeps_text_duplicate_orders_unmatched_and_zero_orders(self):
        summary = load_database(self.root)
        self.assertEqual(summary["orders_resolved"], 3)
        query = (Path(__file__).resolve().parents[1] / "sql/orders_by_master.sql").read_text()
        with duckdb.connect(str(self.output / "aurimerge.duckdb"), read_only=True) as db:
            self.assertEqual(db.execute(query).fetchall(), [("M1", 2), ("M2", 0)])
            self.assertEqual(db.execute("SELECT postal_code FROM customer_master WHERE master_id='M1'").fetchone()[0], "01234")
            self.assertEqual(db.execute("SELECT master_id FROM orders_resolved WHERE source_record='3'").fetchone()[0], "")
        load_database(self.root)

    def test_invalid_reload_keeps_previous_database(self):
        load_database(self.root)
        self.orders[0][-2] = "M2"
        self.write("orders_resolved", ORDER_FIELDS, self.orders)
        with self.assertRaises(ValueError):
            load_database(self.root)
        with duckdb.connect(str(self.output / "aurimerge.duckdb"), read_only=True) as db:
            self.assertEqual(db.execute("SELECT master_id FROM orders_resolved WHERE source_record='1'").fetchone()[0], "M1")

    def test_duplicate_crosswalk_and_dangling_master_rejected(self):
        self.write("crosswalk", ["old_id", "master_id"], [["001", "M1"], ["001", "M2"]])
        with self.assertRaises(ValueError):
            load_database(self.root)
        self.write("crosswalk", ["old_id", "master_id"], [["001", "M1"], ["002", "M3"]])
        with self.assertRaises(ValueError):
            load_database(self.root)


if __name__ == "__main__":
    unittest.main()
