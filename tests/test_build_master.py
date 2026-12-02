"""Check approvals, field rules, and order preservation with small examples."""

import copy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from build_master import (
    DECISION_FIELDS, ORDER_FIELDS, STRATEGIES, build, read_csv, reviewed_groups,
    survive, write_csv,
)
from match import load_rules, pair_id, source_fingerprint


ROOT = Path(__file__).resolve().parents[1]


def customer(customer_id, **changes):
    row = {
        "customer_id": customer_id,
        "first_name_clean": "test", "last_name_clean": "person",
        "first_name_display": "Test", "last_name_display": "Person",
        "email_clean": "test@example.invalid", "phone_clean": "",
        "birth_date_clean": "1990-01-01", "signup_date_clean": "2020-01-01",
        "address_clean": "test street", "city_clean": "test city",
        "postal_code_clean": "00001", "country_clean": "FR",
        "marketing_consent_clean": "true", "loyalty_tier_clean": "bronze",
    }
    row.update(changes)
    return row


def decision(left, right, action="merge", **changes):
    row = {
        "customer_id_l": left["customer_id"], "customer_id_r": right["customer_id"],
        "decision": action, "reason": "Test fixture.", "reviewer": "Ayoub TIR",
        "approver": "Adam HAMDI" if action == "merge" else "",
        "policy_version": str(load_rules(ROOT)["policy_version"]),
        "source_fingerprint": source_fingerprint([left, right]),
    }
    row.update(changes)
    return row


def pair_scores(*pairs):
    return pd.DataFrame(pairs, columns=["customer_id_l", "customer_id_r", "match_probability"])


class MasterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "governance").mkdir()
        shutil.copyfile(ROOT / "governance/rules.yaml", self.root / "governance/rules.yaml")
        self.rules = load_rules(self.root)
        self.records = [customer("a"), customer("b", signup_date_clean="2021-01-01")]
        scorer = patch("build_master.score_customers", return_value=pair_scores(("a", "b", 0.9)))
        self.scorer = scorer.start()
        self.addCleanup(scorer.stop)

    def prepare(self, records=None, decisions=None, orders=None):
        records = self.records if records is None else records
        write_csv(self.root / "data/output/customers_std.csv", list(records[0]), records)
        if decisions is not None:
            write_csv(self.root / "review/merge_decisions.csv", DECISION_FIELDS, decisions)
        if orders is None:
            orders = [dict.fromkeys(ORDER_FIELDS, "")]
            orders[0].update(order_id="o1", customer_id="a")
        write_csv(self.root / "data/raw/orders.csv", ORDER_FIELDS, orders)

    def test_missing_decisions_leave_accounts_separate(self):
        self.prepare()
        summary = build(self.root)
        self.assertEqual(summary["master_customers"], 2)
        self.assertEqual(summary["merged_groups"], 0)
        _, rows = read_csv(self.root / "data/output/crosswalk.csv")
        self.assertEqual(len({row["master_id"] for row in rows}), 2)

    def test_automatic_threshold_is_strict(self):
        for probability, expected_count in ((0.9899, 2), (0.99, 2), (0.9901, 1)):
            with self.subTest(probability=probability):
                groups = reviewed_groups(self.records, [], self.rules,
                                         scores=pair_scores(("a", "b", probability)))
                self.assertEqual(len(groups), expected_count)
                if expected_count == 1:
                    self.assertEqual(groups[0][1], "auto_merged")

    def test_automatic_merge_needs_no_decision_file(self):
        self.prepare()
        self.scorer.return_value = pair_scores(("a", "b", 0.9901))
        summary = build(self.root)
        self.assertEqual(summary["master_customers"], 1)
        self.assertEqual(summary["automatic_groups"], 1)
        self.assertEqual(summary["human_groups"], 0)
        _, masters = read_csv(self.root / "data/output/customer_master.csv")
        self.assertEqual(masters[0]["review_status"], "auto_merged")
        _, audit = read_csv(self.root / "data/output/field_provenance.csv")
        review_entry = next(row for row in audit if row["field"] == "review_status")
        self.assertEqual(review_entry["value"], "auto_merged")
        self.assertIn("automatic threshold", review_entry["reason"])

    def test_blank_review_template_does_not_block_safe_automatic_merge(self):
        pending = decision(*self.records, action="", reason="", reviewer="", approver="",
                           source_fingerprint="", policy_version="")
        self.prepare(decisions=[pending])
        self.scorer.return_value = pair_scores(("a", "b", 0.999))
        summary = build(self.root)
        self.assertEqual(summary["automatic_groups"], 1)

    def test_legacy_merge_fields_are_not_used_as_automatic_approval(self):
        old = decision(*self.records, reason="", reviewer="", approver="",
                       source_fingerprint="", policy_version="0")
        groups = reviewed_groups(self.records, [old], self.rules,
                                 scores=pair_scores(("a", "b", 0.999)))
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0][1], "auto_merged")

    def test_old_separate_or_unsure_decisions_still_veto_automatic_merge(self):
        for action in ("keep_separate", "unsure"):
            veto = decision(*self.records, action=action, reason="", reviewer="", approver="",
                            source_fingerprint="", policy_version="0")
            with self.subTest(action=action):
                groups = reviewed_groups(self.records, [veto], self.rules,
                                         scores=pair_scores(("a", "b", 0.999)))
                self.assertEqual(len(groups), 2)
                self.assertTrue(all(status == "held_separate" for _, status in groups))

    def test_automatic_chain_cannot_bypass_veto(self):
        records = [customer("a"), customer("b"), customer("c")]
        veto = decision(records[0], records[2], action="keep_separate", source_fingerprint="", policy_version="0")
        scores = pair_scores(("b", "c", 0.998), ("a", "c", 0.997), ("a", "b", 0.999))
        first = reviewed_groups(records, [veto], self.rules, scores=scores)
        second = reviewed_groups(list(reversed(records)), [veto], self.rules, scores=scores.iloc[::-1])
        self.assertEqual(first, second)
        self.assertEqual([[row["customer_id"] for row in group] for group, _ in first], [["a", "b"], ["c"]])
        self.assertEqual(first[0][1], "auto_merged")

    def test_automatic_birth_conflict_skips_edge_instead_of_joining(self):
        records = [customer("a"), customer("b", birth_date_clean="1991-01-01")]
        groups = reviewed_groups(records, [], self.rules, scores=pair_scores(("a", "b", 0.999)))
        self.assertEqual(len(groups), 2)

    def test_automatic_birth_conflict_through_blank_bridge_is_blocked(self):
        records = [customer("a"), customer("b", birth_date_clean=""),
                   customer("c", birth_date_clean="1991-01-01")]
        scores = pair_scores(("b", "c", 0.998), ("a", "b", 0.999))
        groups = reviewed_groups(records, [], self.rules, scores=scores)
        self.assertEqual([[row["customer_id"] for row in group] for group, _ in groups], [["a", "b"], ["c"]])

    def test_manual_pairs_are_applied_before_automatic_pairs(self):
        records = [customer("a"), customer("b", birth_date_clean=""),
                   customer("c", birth_date_clean="1991-01-01")]
        decisions = [decision(records[1], records[2])]
        scores = pair_scores(("a", "b", 0.999), ("b", "c", 0.9))
        groups = reviewed_groups(records, decisions, self.rules, scores=scores)
        self.assertEqual([[row["customer_id"] for row in group] for group, _ in groups], [["a"], ["b", "c"]])
        self.assertEqual(groups[1][1], "merged")

    def test_manual_and_automatic_edges_record_mixed_method(self):
        records = [customer("a"), customer("b"), customer("c")]
        groups = reviewed_groups(records, [decision(records[0], records[1])], self.rules,
                                 scores=pair_scores(("a", "b", 0.9), ("b", "c", 0.999)))
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0][1], "mixed_merge")

    def test_invalid_probability_is_rejected(self):
        for probability in (-0.1, 1.1, float("nan"), float("inf")):
            with self.subTest(probability=probability), self.assertRaisesRegex(ValueError, "valid probability"):
                reviewed_groups(self.records, [], self.rules, scores=pair_scores(("a", "b", probability)))

    def test_bad_decisions_are_not_hidden_by_automatic_scores(self):
        high_scores = pair_scores(("a", "b", 0.999))
        invalid = [
            [decision(*self.records, action="unknown")],
            [decision(*self.records, action="", customer_id_r="missing")],
            [decision(*self.records, action=""), decision(*reversed(self.records), action="")],
        ]
        for decisions in invalid:
            with self.subTest(decisions=decisions), self.assertRaises(ValueError):
                reviewed_groups(self.records, decisions, self.rules, scores=high_scores)

    def test_score_at_threshold_still_needs_current_human_approval(self):
        at_threshold = pair_scores(("a", "b", 0.99))
        for changes in ({"approver": ""}, {"source_fingerprint": ""}, {"policy_version": "0"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                reviewed_groups(self.records, [decision(*self.records, **changes)], self.rules,
                                 scores=at_threshold)
        groups = reviewed_groups(self.records, [decision(*self.records)], self.rules, scores=at_threshold)
        self.assertEqual(groups[0][1], "merged")

    def test_build_uses_current_records_instead_of_saved_scores(self):
        self.prepare()
        pair_scores(("a", "b", 0.999)).to_csv(self.root / "data/output/pairs_scored.csv", index=False)

        def score_current(customers, rules):
            probability = 0.999 if customers.email_clean.nunique() == 1 else 0.1
            return pair_scores(("a", "b", probability))

        self.scorer.side_effect = score_current
        self.assertEqual(build(self.root)["automatic_groups"], 1)
        self.records[1]["email_clean"] = "changed@example.invalid"
        self.prepare()
        self.assertEqual(build(self.root)["master_customers"], 2)
        self.assertEqual(self.scorer.call_count, 2)
        scored_customers = self.scorer.call_args.args[0]
        self.assertEqual(scored_customers.set_index("customer_id").loc["b", "email_clean"], "changed@example.invalid")

    def test_approved_merge_keeps_all_orders_and_unmatched_rows(self):
        order = dict.fromkeys(ORDER_FIELDS, "")
        order.update(order_id="same-order-id", customer_id="a", total_amount_eur="12,50")
        orders = [order, order.copy(), {**order, "customer_id": "b"}, {**order, "customer_id": "missing"}]
        self.prepare(decisions=[decision(*self.records)], orders=orders)
        original_bytes = (self.root / "data/raw/orders.csv").read_bytes()
        summary = build(self.root)
        self.assertEqual(summary["master_customers"], 1)
        self.assertEqual(summary["orders"], 4)
        self.assertEqual(summary["unmatched_orders"], 1)
        _, resolved = read_csv(self.root / "data/output/orders_resolved.csv")
        self.assertEqual([{key: row[key] for key in ORDER_FIELDS} for row in resolved], orders)
        self.assertEqual([row["source_record"] for row in resolved], ["1", "2", "3", "4"])
        self.assertEqual(resolved[-1]["master_id"], "")
        self.assertEqual((self.root / "data/raw/orders.csv").read_bytes(), original_bytes)

    def test_unapproved_or_wrong_reviewer_cannot_merge(self):
        for changes in ({"approver": ""}, {"approver": "Ayoub TIR"}, {"reviewer": "other"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                reviewed_groups(self.records, [decision(*self.records, **changes)], self.rules)

    def test_changed_source_or_policy_needs_new_review(self):
        approved = decision(*self.records)
        changed = copy.deepcopy(self.records)
        changed[0]["email_clean"] = "changed@example.invalid"
        with self.assertRaisesRegex(ValueError, "source changed"):
            reviewed_groups(changed, [approved], self.rules)
        with self.assertRaisesRegex(ValueError, "policy version"):
            reviewed_groups(self.records, [{**approved, "policy_version": "0"}], self.rules)

    def test_duplicate_reversed_decisions_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "more than one decision"):
            reviewed_groups(self.records, [decision(*self.records), decision(*reversed(self.records))], self.rules)

    def test_pair_identifier_must_match_members(self):
        approved = decision(*self.records, pair_id=pair_id("a", "wrong"))
        with self.assertRaisesRegex(ValueError, "wrong pair ID"):
            reviewed_groups(self.records, [approved], self.rules)

    def test_birth_conflict_across_blank_bridge_blocks_group(self):
        records = [customer("a"), customer("b", birth_date_clean=""),
                   customer("c", birth_date_clean="1991-01-01")]
        decisions = [decision(records[0], records[1]), decision(records[1], records[2])]
        with self.assertRaisesRegex(ValueError, "conflicting birth dates"):
            reviewed_groups(records, decisions, self.rules)

    def test_separate_or_unsure_cannot_be_bypassed_by_transitive_merge(self):
        records = [customer("a"), customer("b"), customer("c")]
        for action in ("keep_separate", "unsure"):
            decisions = [decision(records[0], records[1]), decision(records[1], records[2]),
                         decision(records[0], records[2], action)]
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, "held separate or unsure"):
                reviewed_groups(records, decisions, self.rules)

    def test_field_rules_use_recent_display_values_and_whole_address(self):
        old = customer("a", first_name_display="Old", email_clean="old@example.invalid",
                       phone_clean="+33000000000", loyalty_tier_clean="platinum", marketing_consent_clean="false")
        new = customer("b", first_name_display="New", signup_date_clean="2022-01-01",
                       email_clean="new@example.invalid", address_clean="new street", postal_code_clean="",
                       country_clean="", loyalty_tier_clean="gold")
        master, audit = survive([new, old], "merged", STRATEGIES)
        self.assertEqual(master["first_name"], "New")
        self.assertEqual(master["email"], "new@example.invalid")
        self.assertEqual(master["phone"], "+33000000000")
        self.assertEqual(master["address"], old["address_clean"])
        self.assertEqual(master["postal_code"], "00001")
        self.assertEqual(master["signup_date"], "2020-01-01")
        self.assertEqual(master["marketing_consent"], "false")
        self.assertEqual(master["loyalty_tier"], "platinum")
        self.assertEqual(set(master), {row["field"] for row in audit})

    def test_unknown_consent_is_not_true_and_ties_are_stable(self):
        records = [customer("b", first_name_display="Second", marketing_consent_clean=""),
                   customer("a", first_name_display="First")]
        forward, _ = survive(records, "merged", STRATEGIES)
        backward, _ = survive(list(reversed(records)), "merged", STRATEGIES)
        self.assertEqual(forward, backward)
        self.assertEqual(forward["first_name"], "First")
        self.assertEqual(forward["marketing_consent"], "")

    def test_invalid_merge_writes_no_outputs(self):
        self.prepare(decisions=[decision(*self.records, approver="")])
        with self.assertRaises(ValueError):
            build(self.root)
        self.assertFalse((self.root / "data/output/customer_master.csv").exists())

    def test_order_schema_change_stops_before_writing(self):
        self.prepare(decisions=[decision(*self.records)])
        write_csv(self.root / "data/raw/orders.csv", [*ORDER_FIELDS, "new_field"], [])
        with self.assertRaisesRegex(ValueError, "order columns changed"):
            build(self.root)
        self.assertFalse((self.root / "data/output/customer_master.csv").exists())

    def test_unknown_survival_rule_is_rejected(self):
        self.prepare()
        path = self.root / "governance/rules.yaml"
        path.write_text(path.read_text(encoding="utf-8").replace("loyalty_tier: highest", "loyalty_tier: lowest"),
                        encoding="utf-8")
        with self.assertRaises(ValueError):
            build(self.root)


if __name__ == "__main__":
    unittest.main()
