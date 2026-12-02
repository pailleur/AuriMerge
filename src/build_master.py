"""Apply safe automatic or reviewed merges, and keep every order row."""

import csv
import hashlib
import json
import math
from pathlib import Path

from match import load_rules, pair_id, read_customers, score_customers, source_fingerprint


ADDRESS_FIELDS = ["address", "city", "postal_code", "country"]
CUSTOMER_FIELDS = [
    "customer_id", "first_name", "last_name", "email", "phone", "birth_date",
    *ADDRESS_FIELDS, "signup_date", "marketing_consent", "loyalty_tier",
]
MASTER_FIELDS = ["master_id", *CUSTOMER_FIELDS, "source_customer_ids", "record_count", "review_status"]
ORDER_FIELDS = [
    "order_id", "customer_id", "order_date", "status", "channel",
    "shipping_country", "total_amount_eur",
]
ORDER_EXTRA_FIELDS = ["source_record", "master_id", "link_status"]
DECISION_FIELDS = [
    "customer_id_l", "customer_id_r", "decision", "reason", "reviewer",
    "approver", "policy_version", "source_fingerprint",
]
PROVENANCE_FIELDS = ["master_id", "field", "value", "source_customer_ids", "rule", "reason"]
STRATEGIES = {
    "first_name": "display_value_of_most_recent_account",
    "last_name": "display_value_of_most_recent_account",
    "email": "most_recent_non_empty",
    "phone": "most_recent_non_empty",
    "birth_date": "same_value_required",
    "address_bundle": "most_complete_row",
    "signup_date": "earliest",
    "marketing_consent": "false_wins",
    "loyalty_tier": "highest",
}
TIERS = {"": 0, "bronze": 1, "silver": 2, "gold": 3, "platinum": 4}


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        columns = reader.fieldnames or []
        rows = list(reader)
    if not columns or len(set(columns)) != len(columns):
        raise ValueError("A source file has missing or repeated headers.")
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("A source CSV row has the wrong number of values.")
    return columns, rows


def write_csv(path, columns, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def json_ids(ids):
    return json.dumps(sorted(ids), ensure_ascii=False, separators=(",", ":"))


def reviewed_groups(records, decisions, rules, scores=None):
    """Apply reviewed pairs first, then safe pairs above the automatic threshold."""
    lookup = {row["customer_id"]: row for row in records}
    if len(lookup) != len(records) or any(not key.strip() for key in lookup):
        raise ValueError("Customer IDs must be unique and nonblank.")
    parents = {key: key for key in lookup}
    members = {key: {key} for key in lookup}
    methods = {key: set() for key in lookup}

    def find(key):
        while parents[key] != key:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key

    def join(left, right, method):
        left, right = find(left), find(right)
        if left == right:
            return
        first, second = sorted((left, right))
        parents[second] = first
        members[first].update(members.pop(second))
        methods[first].update(methods.pop(second))
        methods[first].add(method)

    def birth_conflict(ids):
        return len({lookup[key]["birth_date_clean"] for key in ids if lookup[key]["birth_date_clean"]}) > 1

    threshold = rules["matching"]["thresholds"]["auto_merge"]
    automatic = {}
    if scores is not None:
        if not {"customer_id_l", "customer_id_r", "match_probability"} <= set(scores.columns):
            raise ValueError("Pair scores are missing required columns.")
        scored_pairs = set()
        for row in scores.to_dict("records"):
            ids = tuple(sorted((row["customer_id_l"], row["customer_id_r"])))
            if ids[0] == ids[1] or not set(ids) <= lookup.keys():
                raise ValueError("A scored pair needs two different known customer IDs.")
            key = pair_id(*ids)
            if key in scored_pairs:
                raise ValueError("A pair has more than one score.")
            scored_pairs.add(key)
            try:
                probability = float(row["match_probability"])
            except (TypeError, ValueError):
                raise ValueError("A pair score is not a valid probability.") from None
            if not math.isfinite(probability) or not 0 <= probability <= 1:
                raise ValueError("A pair score is not a valid probability.")
            if probability > threshold:
                automatic[key] = (probability, *ids)

    seen, separate, reviewed = set(), [], set()
    for decision in decisions:
        ids = (decision["customer_id_l"], decision["customer_id_r"])
        if ids[0] == ids[1] or not set(ids) <= lookup.keys():
            raise ValueError("A decision needs two different known customer IDs.")
        key = pair_id(*ids)
        if key in seen:
            raise ValueError("A pair has more than one decision.")
        if decision.get("pair_id", key) != key:
            raise ValueError("A decision has the wrong pair ID.")
        seen.add(key)
        action = decision["decision"].strip()
        if action not in {"", "merge", "keep_separate", "unsure"}:
            raise ValueError("A decision must be blank, merge, keep_separate, or unsure.")
        if not action:
            continue
        reviewed.update(ids)
        if action in {"keep_separate", "unsure"}:
            # Old restrictions still protect a pair when its source or policy changes.
            separate.append(frozenset(ids))
            continue
        if key in automatic:
            # This pair follows the automatic rule, without claiming human approval.
            continue
        if decision["policy_version"] != str(rules["policy_version"]):
            raise ValueError("A decision uses a different policy version.")
        if decision["source_fingerprint"] != source_fingerprint([lookup[item] for item in ids]):
            raise ValueError("A reviewed source changed; review its pair again.")
        if not decision["reason"].strip():
            raise ValueError("Every decision needs a reason.")
        if decision["reviewer"].strip().casefold() != "ayoub tir":
            raise ValueError("Every decision needs the assigned steward as reviewer.")
        if decision["approver"].strip().casefold() != "adam hamdi":
            raise ValueError("A merge needs the assigned owner as approver.")
        join(*ids, "human")

    for pair in separate:
        left, right = pair
        if find(left) == find(right):
            raise ValueError("Approved pairs would join a pair held separate or unsure.")
    if any(birth_conflict(ids) for ids in members.values()):
        raise ValueError("An approved group contains conflicting birth dates.")

    for _, left, right in sorted(automatic.values(), key=lambda item: (-item[0], item[1], item[2])):
        left_root, right_root = find(left), find(right)
        if left_root == right_root:
            continue
        combined = members[left_root] | members[right_root]
        if birth_conflict(combined) or any(pair <= combined for pair in separate):
            reviewed.update((left, right))
            continue
        join(left, right, "automatic")

    groups = {}
    for key in sorted(lookup):
        groups.setdefault(find(key), []).append(lookup[key])
    result = []
    for key, group in groups.items():
        if len(group) > 1:
            status = "mixed_merge" if len(methods[key]) > 1 else (
                "auto_merged" if "automatic" in methods[key] else "merged"
            )
        else:
            status = "held_separate" if group[0]["customer_id"] in reviewed else "single"
        result.append((group, status))
    return result


def survive(members, status, policy):
    """Apply the field rules, with the smallest ID used to break ties."""
    ids = sorted(row["customer_id"] for row in members)
    by_id = sorted(members, key=lambda row: row["customer_id"])
    recent = sorted(by_id, key=lambda row: row["signup_date_clean"], reverse=True)
    address = min(by_id, key=lambda row: (
        -sum(bool(row[field + "_clean"]) for field in ADDRESS_FIELDS), row["customer_id"],
    ))
    master_id = "M_" + hashlib.sha256(ids[0].encode("utf-8")).hexdigest()[:16]
    master, provenance = {}, []

    def save(field, value, sources, rule, reason):
        master[field] = value
        provenance.append({
            "master_id": master_id, "field": field, "value": value,
            "source_customer_ids": json_ids(sources), "rule": rule, "reason": reason,
        })

    save("master_id", master_id, [ids[0]], "minimum_id_hash", "Hash of the smallest source ID.")
    save("customer_id", ids[0], [ids[0]], "minimum_customer_id", "Smallest source ID.")
    for field in ("first_name", "last_name"):
        row = recent[0]
        save(field, row[field + "_display"], [row["customer_id"]], policy[field],
             "Display value from the newest account; ties use the smallest ID.")
    for field in ("email", "phone"):
        row = next((row for row in recent if row[field + "_clean"]), None)
        save(field, row[field + "_clean"] if row else "", [row["customer_id"]] if row else ids,
             policy[field], "Newest known value; blank when no value is known.")
    dates = {row["birth_date_clean"] for row in members if row["birth_date_clean"]}
    if len(dates) > 1:
        raise ValueError("Conflicting birth dates cannot survive a merge.")
    birth_date = next(iter(dates), "")
    save("birth_date", birth_date,
         [row["customer_id"] for row in members if row["birth_date_clean"] == birth_date],
         policy["birth_date"], "Use the only known birth date; do not guess missing dates.")
    for field in ADDRESS_FIELDS:
        save(field, address[field + "_clean"], [address["customer_id"]], policy["address_bundle"],
             "Keep the most complete address together; ties use the smallest ID.")
    signup = min((row["signup_date_clean"] for row in members if row["signup_date_clean"]), default="")
    save("signup_date", signup,
         [row["customer_id"] for row in members if row["signup_date_clean"] == signup],
         policy["signup_date"], "Earliest known signup date.")
    consent_values = [row["marketing_consent_clean"] for row in members]
    consent = "false" if "false" in consent_values else "true" if all(
        value == "true" for value in consent_values
    ) else ""
    consent_sources = [row["customer_id"] for row in members if row["marketing_consent_clean"] == "false"]
    save("marketing_consent", consent, consent_sources if consent == "false" else ids,
         policy["marketing_consent"], "Any false wins; true needs true on every source.")
    tier = max((row["loyalty_tier_clean"] for row in members), key=TIERS.__getitem__)
    save("loyalty_tier", tier,
         [row["customer_id"] for row in members if row["loyalty_tier_clean"] == tier],
         policy["loyalty_tier"], "Highest known tier: bronze, silver, gold, platinum.")
    save("source_customer_ids", json_ids(ids), ids, "sorted_source_ids", "All source IDs in this group.")
    save("record_count", str(len(ids)), ids, "source_count", "Number of source accounts.")
    status_reasons = {
        "auto_merged": "Joined by scores above the automatic threshold, with safety checks.",
        "merged": "Joined by current human reviews and approvals.",
        "mixed_merge": "Joined by both current human approvals and safe automatic matches.",
        "held_separate": "A review decision or safety check keeps this account separate.",
        "single": "No merge rule joined this account.",
    }
    save("review_status", status, ids, "merge_method", status_reasons[status])
    return master, provenance


def build(root):
    root = Path(root)
    rules = load_rules(root)
    policy = rules["survivorship"]
    if policy != STRATEGIES:
        raise ValueError("The master builder does not support these survivorship rules.")
    if rules.get("approval") != {"reviewer_role": "Steward", "approver_role": "Owner & Lead"}:
        raise ValueError("The master builder does not support these approval roles.")
    customers = read_customers(root / "data/output/customers_std.csv")
    records = customers.to_dict("records")
    for row in records:
        if row["loyalty_tier_clean"] not in TIERS:
            raise ValueError("A clean loyalty tier is not supported.")
        if row["marketing_consent_clean"] not in {"", "true", "false"}:
            raise ValueError("Clean consent must be true, false, or blank.")
    decisions_path = root / "review/merge_decisions.csv"
    decisions = []
    if decisions_path.is_file():
        columns, decisions = read_csv(decisions_path)
        if not set(DECISION_FIELDS) <= set(columns):
            raise ValueError("The decision file is missing required columns.")
    # Saved scores can be stale. Always score the current input and current rules.
    scores = score_customers(customers, rules)
    groups = reviewed_groups(records, decisions, rules, scores=scores)
    masters, crosswalk, provenance = [], [], []
    for members, status in groups:
        master, audit = survive(members, status, policy)
        masters.append(master)
        provenance.extend(audit)
        crosswalk.extend({"old_id": row["customer_id"], "master_id": master["master_id"]} for row in members)
    if len({row["master_id"] for row in masters}) != len(masters):
        raise ValueError("Two customer groups produced the same master ID.")
    mapping = {row["old_id"]: row["master_id"] for row in crosswalk}
    if len(mapping) != len(records):
        raise ValueError("The crosswalk must cover each source customer exactly once.")
    order_fields, orders = read_csv(root / "data/raw/orders.csv")
    if set(order_fields) != set(ORDER_FIELDS):
        raise ValueError("The order columns changed; check the source schema.")
    resolved = []
    for number, order in enumerate(orders, 1):
        master_id = mapping.get(order["customer_id"], "")
        resolved.append({**order, "source_record": str(number), "master_id": master_id,
                         "link_status": "matched" if master_id else "unmatched"})
    unmatched = [row for row in resolved if row["link_status"] == "unmatched"]
    output = root / "data/output"
    write_csv(output / "customer_master.csv", MASTER_FIELDS, sorted(masters, key=lambda row: row["master_id"]))
    write_csv(output / "crosswalk.csv", ["old_id", "master_id"], sorted(crosswalk, key=lambda row: row["old_id"]))
    write_csv(output / "orders_resolved.csv", order_fields + ORDER_EXTRA_FIELDS, resolved)
    write_csv(output / "unmatched_orders.csv", order_fields + ORDER_EXTRA_FIELDS, unmatched)
    write_csv(output / "field_provenance.csv", PROVENANCE_FIELDS,
              sorted(provenance, key=lambda row: (row["master_id"], row["field"])))
    summary = {
        "source_customers": len(records), "master_customers": len(masters),
        "merged_groups": sum(row["review_status"] in {"merged", "auto_merged", "mixed_merge"} for row in masters),
        "automatic_groups": sum(row["review_status"] == "auto_merged" for row in masters),
        "human_groups": sum(row["review_status"] == "merged" for row in masters),
        "mixed_groups": sum(row["review_status"] == "mixed_merge" for row in masters),
        "held_separate_customers": sum(row["review_status"] == "held_separate" for row in masters),
        "crosswalk_rows": len(crosswalk), "orders": len(orders), "unmatched_orders": len(unmatched),
        "provenance_rows": len(provenance), "decisions": len(decisions),
    }
    (output / "master_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    try:
        summary = build(Path(__file__).resolve().parents[1])
    except Exception as error:
        raise SystemExit(f"Master build failed ({type(error).__name__}). Check inputs, decisions, and rules.") from None
    print(f"Customer records: {summary['source_customers']} -> {summary['master_customers']} masters")
    print(f"Merged groups: {summary['merged_groups']}; automatic: {summary['automatic_groups']}; "
          f"human: {summary['human_groups']}; mixed: {summary['mixed_groups']}")
    print(f"Orders kept: {summary['orders']}; unmatched: {summary['unmatched_orders']}")


if __name__ == "__main__":
    main()
