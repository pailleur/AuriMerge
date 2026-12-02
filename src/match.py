"""Score candidate customer pairs with Splink and prepare human review."""

import csv
from datetime import date
import hashlib
import json
import logging
from pathlib import Path
import re

import duckdb
import pandas as pd
from splink import DuckDBAPI, Linker, SettingsCreator, block_on
import splink.comparison_library as cl
import yaml


CUSTOMER_COLUMNS = [
    "customer_id", "first_name_clean", "last_name_clean",
    "first_name_display", "last_name_display", "email_clean", "phone_clean",
    "birth_date_clean", "signup_date_clean", "address_clean", "city_clean",
    "postal_code_clean", "country_clean", "marketing_consent_clean", "loyalty_tier_clean",
]
EVIDENCE_FIELDS = [
    "first_name_clean", "last_name_clean", "email_clean", "phone_clean",
    "birth_date_clean", "address_clean", "city_clean", "postal_code_clean", "country_clean",
]
ID_COLUMNS = ["customer_id_l", "customer_id_r"]
SEED = 42


def pair_id(left, right):
    encoded = json.dumps(sorted((str(left), str(right))), ensure_ascii=False).encode("utf-8")
    return "p_" + hashlib.sha256(encoded).hexdigest()[:20]


def source_fingerprint(records):
    """Bind a decision to the exact cleaned records that were reviewed."""
    if isinstance(records, pd.DataFrame):
        records = records.to_dict("records")
    rows = [{field: row[field] for field in CUSTOMER_COLUMNS} for row in records]
    rows.sort(key=lambda row: row["customer_id"])
    text = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_customers(frame):
    if (len(frame.columns) != len(CUSTOMER_COLUMNS)
            or set(frame.columns) != set(CUSTOMER_COLUMNS)):
        raise ValueError("Customer schema changed. Check the customers_std.csv column contract.")
    if frame.empty or frame.isna().any().any():
        raise ValueError("Customer input must contain records and use blank text for missing values.")
    if not all(isinstance(value, str) for value in frame.to_numpy().flat):
        raise ValueError("Read all customer columns as text.")
    if (frame.customer_id.str.strip().eq("").any() or not frame.customer_id.is_unique
            or frame.customer_id.ne(frame.customer_id.str.strip()).any()):
        raise ValueError("Customer IDs must be unique, nonblank, and have no outer spaces.")
    for field in ("birth_date_clean", "signup_date_clean"):
        for value in frame[field]:
            try:
                if value and date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                raise ValueError("Cleaned dates must use YYYY-MM-DD or be blank.") from None
    allowed = {
        "marketing_consent_clean": {"", "true", "false"},
        "loyalty_tier_clean": {"", "bronze", "silver", "gold", "platinum"},
        "country_clean": {"", "FR", "DE", "ES", "BE"},
    }
    for field, values in allowed.items():
        if not frame[field].isin(values).all():
            raise ValueError(f"Unsupported value in {field}.")
    for value in frame.phone_clean:
        if value and not re.fullmatch(r"\+[1-9][0-9]{6,14}", value):
            raise ValueError("Cleaned phone numbers must use E.164 or be blank.")
    for value in frame.postal_code_clean:
        if value and not re.fullmatch(r"[0-9]{5}", value):
            raise ValueError("Cleaned postal codes must have five digits or be blank.")
    return frame[CUSTOMER_COLUMNS].sort_values("customer_id").reset_index(drop=True)


def read_customers(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError("Missing data/output/customers_std.csv. Run Khalil's standardisation first.")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        header = next(reader, [])
        rows = list(reader)
    if any(len(row) != len(header) for row in rows):
        raise ValueError("A customer CSV row has the wrong number of columns.")
    return validate_customers(pd.DataFrame(rows, columns=header))


def load_rules(root):
    rules = yaml.safe_load((Path(root) / "governance/rules.yaml").read_text(encoding="utf-8"))
    try:
        matching = rules["matching"]
        blocks = matching["blocking_rules"]
        thresholds = matching["thresholds"]
        if (not isinstance(blocks, list) or not blocks
                or any(not isinstance(rule, list) or not rule
                       or not set(rule) <= set(EVIDENCE_FIELDS) for rule in blocks)):
            raise ValueError
        if not 0 <= thresholds["review_min"] <= thresholds["auto_merge"] <= 1:
            raise ValueError
        if matching["birth_date_conflict"] != "never_auto_merge":
            raise ValueError
        if rules["approval"] != {"reviewer_role": "Steward", "approver_role": "Owner & Lead"}:
            raise ValueError
        if not isinstance(rules["policy_version"], int) or rules["policy_version"] < 1:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("Unsupported matching or approval rules. Check governance/rules.yaml.") from None
    return rules


def add_evidence(pairs, customers, candidate_rules):
    result = pairs.copy()
    lookup = customers.set_index("customer_id").replace("", None)
    agreement = {}
    for field in EVIDENCE_FIELDS:
        left = result.customer_id_l.map(lookup[field])
        right = result.customer_id_r.map(lookup[field])
        both_present = left.notna() & right.notna()
        agreement[field] = both_present & left.eq(right)
        result["same_" + field.removesuffix("_clean")] = agreement[field]
        if field == "birth_date_clean":
            result["birth_date_conflict"] = both_present & left.ne(right)
    rule_count = pd.Series(0, index=result.index, dtype="int64")
    for fields in candidate_rules:
        matches = pd.Series(True, index=result.index)
        for field in fields:
            matches &= agreement[field]
        rule_count += matches.astype(int)
    result["matched_rule_count"] = rule_count
    result["is_candidate"] = rule_count.gt(0)
    result.insert(0, "pair_id", [pair_id(left, right) for left, right in
                                 zip(result.customer_id_l, result.customer_id_r)])
    if not result.pair_id.is_unique:
        raise ValueError("The scored pairs contain a repeated pair identifier.")
    return result


def score_customers(frame, rules):
    customers = validate_customers(frame)
    matching = rules["matching"]
    blocks = matching["blocking_rules"]
    empty = pd.DataFrame(columns=[*ID_COLUMNS, "match_weight", "match_probability"])

    def has_pairs(fields):
        present = customers[fields].ne("").all(axis=1)
        return customers.loc[present, fields].duplicated().any()

    if len(customers) < 2 or not any(has_pairs(fields) for fields in blocks):
        return add_evidence(empty, customers, blocks)
    data = customers[["customer_id", *EVIDENCE_FIELDS]].replace("", None)
    comparisons = [cl.ExactMatch(field).configure(term_frequency_adjustments=True)
                   for field in ("email_clean", "phone_clean", "birth_date_clean")]
    comparisons += [cl.JaroWinklerAtThresholds(field, [0.85])
                    for field in ("first_name_clean", "last_name_clean", "address_clean", "city_clean")]
    settings = SettingsCreator(
        link_type="dedupe_only", unique_id_column_name="customer_id",
        comparisons=comparisons,
        blocking_rules_to_generate_predictions=[block_on(*fields) for fields in blocks],
        retain_matching_columns=False, retain_intermediate_calculation_columns=False,
        max_iterations=100, em_convergence=0.0001, linker_uid="aurimerge",
    )
    with duckdb.connect(config={"threads": 1}) as connection:
        api = DuckDBAPI(connection)
        registered = api.register(data, dataset_display_name="customers")
        linker = Linker(registered, settings, log_level=logging.ERROR)
        # Tiny demo fixtures use Splink's starting parameters; training needs more data.
        if len(customers) >= 50:
            prior_fields = [["email_clean", "birth_date_clean"],
                            ["first_name_clean", "last_name_clean", "birth_date_clean"]]
            prior_bound = 0
            for fields in prior_fields:
                sizes = customers.loc[customers[fields].ne("").all(axis=1)].groupby(fields).size()
                prior_bound += int((sizes * (sizes - 1) // 2).sum())
            total_pairs = len(customers) * (len(customers) - 1) // 2
            # Overlapping blocks make this an upper bound. Dense priors keep the default.
            if 0 < prior_bound < 0.7 * total_pairs:
                linker.training.estimate_probability_two_random_records_match(
                    [block_on(*fields) for fields in prior_fields], recall=0.7,
                )
            linker.training.estimate_u_using_random_sampling(
                max_pairs=min(total_pairs, 1_000_000),
                seed=SEED, min_count_per_level=None, num_chunks=1,
            )
            for field in ("first_name_clean", "last_name_clean"):
                if has_pairs([field]):
                    linker.training.estimate_parameters_using_expectation_maximisation(block_on(field))
        predictions = linker.inference.predict().as_pandas_dataframe()
    pairs = predictions[[*ID_COLUMNS, "match_weight", "match_probability"]].copy()
    pairs = pairs.sort_values(ID_COLUMNS).reset_index(drop=True)
    pairs = add_evidence(pairs, customers, blocks)
    if not pairs.match_probability.between(0, 1).all() or not pairs.is_candidate.all():
        raise ValueError("The matcher produced invalid candidate scores.")
    return pairs


def make_review_queue(pairs, customers, rules):
    lookup = customers.set_index("customer_id", drop=False).to_dict("index")
    queue = pairs.sort_values(["match_probability", *ID_COLUMNS], ascending=[False, True, True]).copy()
    thresholds = rules["matching"]["thresholds"]
    queue["suggested_action"] = [
        "keep_separate" if conflict else "auto_merge" if score > thresholds["auto_merge"]
        else "review" if score >= thresholds["review_min"] else "keep_separate"
        for score, conflict in zip(queue.match_probability, queue.birth_date_conflict)
    ]
    queue["policy_version"] = str(rules["policy_version"])
    queue["source_fingerprint"] = [source_fingerprint([lookup[left], lookup[right]])
                                    for left, right in zip(queue.customer_id_l, queue.customer_id_r)]
    for field in ("decision", "reason", "reviewer", "approver"):
        queue[field] = ""
    return queue


def run_matching(root):
    root = Path(root)
    rules = load_rules(root)
    customers = read_customers(root / "data/output/customers_std.csv")
    pairs = score_customers(customers, rules)
    queue = make_review_queue(pairs, customers, rules)
    (root / "data/output").mkdir(parents=True, exist_ok=True)
    (root / "review").mkdir(parents=True, exist_ok=True)
    pairs.to_csv(root / "data/output/pairs_scored.csv", index=False, lineterminator="\n")
    queue.to_csv(root / "review/review_queue.csv", index=False, lineterminator="\n")
    return {"records": len(customers), "candidate_pairs": len(pairs), "person_merges_performed": 0}


def main():
    try:
        summary = run_matching(Path(__file__).resolve().parents[1])
    except FileNotFoundError as error:
        raise SystemExit(str(error)) from None
    except Exception as error:
        raise SystemExit(f"Matching failed ({type(error).__name__}). Check inputs and dependencies.") from None
    print(f"Customer records: {summary['records']}; candidate pairs: {summary['candidate_pairs']}.")
    print("Saved scores and review queue. No merges performed.")


if __name__ == "__main__":
    main()
