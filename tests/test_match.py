"""Check candidate selection, input changes, and the review handoff."""

from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from demo import failure_customers
from match import (load_rules, make_review_queue, pair_id, read_customers,
                   score_customers, source_fingerprint, validate_customers)

ROOT = Path(__file__).resolve().parents[1]


class MatchingTests(unittest.TestCase):
    def setUp(self):
        self.customers = failure_customers()
        self.rules = load_rules(ROOT)

    def test_only_blocked_pairs_are_scored_and_review_is_blank(self):
        duplicate = self.customers.iloc[0].copy()
        duplicate["customer_id"] = "90005"
        data = pd.concat([self.customers, duplicate.to_frame().T], ignore_index=True)
        pairs = score_customers(data, self.rules)
        self.assertEqual(len(pairs), 1)
        self.assertEqual(set(pairs.iloc[0][["customer_id_l", "customer_id_r"]]), {"90001", "90005"})
        queue = make_review_queue(pairs, data, self.rules)
        self.assertTrue(queue[["decision", "reviewer", "approver", "reason"]].eq("").all().all())
        self.assertEqual(queue.iloc[0].source_fingerprint, source_fingerprint(data[data.customer_id.isin(["90001", "90005"])]))

    def test_missing_values_do_not_create_candidates(self):
        data = self.customers.copy()
        for field in ("email_clean", "phone_clean", "birth_date_clean", "first_name_clean", "last_name_clean"):
            data[field] = ""
        self.assertTrue(score_customers(data, self.rules).empty)

    def test_disjoint_records_produce_empty_queue(self):
        pairs = score_customers(self.customers, self.rules)
        self.assertTrue(pairs.empty)
        queue = make_review_queue(pairs, self.customers, self.rules)
        self.assertIn("source_fingerprint", queue.columns)
        self.assertTrue(queue.empty)

    def test_single_record_has_no_pairs(self):
        self.assertTrue(score_customers(self.customers.iloc[:1], self.rules).empty)

    def test_sparse_training_blocks_do_not_fail(self):
        rows = []
        for number in range(60):
            row = self.customers.iloc[0].to_dict()
            row.update(customer_id=str(number), first_name_clean=f"first{number}",
                       last_name_clean=f"last{number}", birth_date_clean="", email_clean="")
            rows.append(row)
        frame = pd.DataFrame(rows)
        self.assertTrue(score_customers(frame, self.rules).empty)
        frame.loc[:1, "email_clean"] = "shared@example.test"
        self.assertEqual(len(score_customers(frame, self.rules)), 1)

    def test_fingerprint_ignores_row_order_but_tracks_changes(self):
        frame = self.customers.iloc[:2]
        self.assertEqual(source_fingerprint(frame), source_fingerprint(frame.iloc[::-1]))
        changed = frame.copy()
        changed.loc[changed.index[0], "loyalty_tier_clean"] = "gold"
        self.assertNotEqual(source_fingerprint(frame), source_fingerprint(changed))
        self.assertEqual(pair_id("1", "2"), pair_id("2", "1"))

    def test_dense_duplicates_do_not_break_prior_estimation(self):
        rows = [dict(self.customers.iloc[0], customer_id=str(number)) for number in range(60)]
        pairs = score_customers(pd.DataFrame(rows), self.rules)
        self.assertEqual(len(pairs), 60 * 59 // 2)
        self.assertTrue(pairs.match_probability.between(0, 1).all())

    def test_schema_ids_and_values_are_checked(self):
        cases = [self.customers.assign(new_column=""), self.customers.drop(columns="email_clean")]
        for field, value in (("customer_id", "same"), ("birth_date_clean", "2026-02-30"),
                             ("marketing_consent_clean", "yes"), ("phone_clean", "0612345678"),
                             ("postal_code_clean", "123"), ("loyalty_tier_clean", "diamond")):
            changed = self.customers.copy()
            changed[field] = value
            cases.append(changed)
        for frame in cases:
            with self.subTest(columns=list(frame.columns)):
                with self.assertRaises(ValueError):
                    validate_customers(frame)

    def test_duplicate_csv_header_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "customers.csv"
            path.write_text("customer_id,customer_id\n1,2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_customers(path)

    def test_threshold_suggestions_do_not_approve_and_conflict_wins(self):
        duplicate = self.customers.iloc[0].copy()
        duplicate["customer_id"] = "90005"
        data = pd.concat([self.customers, duplicate.to_frame().T], ignore_index=True)
        pairs = score_customers(data, self.rules)
        pairs["match_probability"] = 1.0
        queue = make_review_queue(pairs, data, self.rules)
        self.assertEqual(queue.iloc[0].suggested_action, "auto_merge")
        self.assertEqual(queue.iloc[0].decision, "")
        pairs["match_probability"] = 0.99
        self.assertEqual(make_review_queue(pairs, data, self.rules).iloc[0].suggested_action, "review")
        pairs["match_probability"] = 0.9901
        self.assertEqual(make_review_queue(pairs, data, self.rules).iloc[0].suggested_action, "auto_merge")
        pairs["birth_date_conflict"] = True
        self.assertEqual(make_review_queue(pairs, data, self.rules).iloc[0].suggested_action, "keep_separate")


if __name__ == "__main__":
    unittest.main()
