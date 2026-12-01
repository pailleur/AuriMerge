"""
Input : data/output/pairs_scored.csv (candidate pairs from Selim) and data/output/customers_std.csv (Khalil)
Output: review/labelled_pairs.csv with an empty `label` column that the Steward fills by hand.
Run   : python src/sample_pairs.py
"""
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = 42
N_TOTAL = 100
N_CANDIDATES = 60   

MUST_HAVE = [("10703", "11127"), ("10232", "10515"), ("10695", "10815"), ("10327", "11217")]


def pair_id(left, right):
    """Same pair id as src/match.py, so the files can be joined."""
    encoded = json.dumps(sorted((str(left), str(right))), ensure_ascii=False).encode("utf-8")
    return "p_" + hashlib.sha256(encoded).hexdigest()[:20]


def main():
    pairs = pd.read_csv(ROOT / "data/output/pairs_scored.csv", dtype=str)
    customers = pd.read_csv(ROOT / "data/output/customers_std.csv", dtype=str, keep_default_na=False)
    candidate_ids = set(pairs["pair_id"])

    # 1. candidate pairs: the hard cases first, then random ones
    must_ids = [pair_id(a, b) for a, b in MUST_HAVE]
    forced = pairs[pairs["pair_id"].isin(must_ids)]
    others = pairs[~pairs["pair_id"].isin(must_ids)]
    rest = others.sample(n=min(N_CANDIDATES - len(forced), len(others)), random_state=SEED)
    candidates = pd.concat([forced, rest])[["pair_id", "customer_id_l", "customer_id_r", "match_probability"]]
    candidates["sample_group"] = "candidate"

    # 2. random pairs that the blocking rules did NOT select (enough to reach 100 pairs)
    n_random = N_TOTAL - len(candidates)
    ids = customers["customer_id"].tolist()
    rng = pd.Series(ids).sample(frac=1, random_state=SEED).tolist()
    random_rows = []
    for left, right in zip(rng[0::2], rng[1::2]):
        left, right = sorted((left, right), key=int)
        pid = pair_id(left, right)
        if pid not in candidate_ids:
            random_rows.append({"pair_id": pid, "customer_id_l": left, "customer_id_r": right,
                                "match_probability": "", "sample_group": "random"})
        if len(random_rows) == n_random:
            break

    sample = pd.concat([candidates, pd.DataFrame(random_rows)], ignore_index=True)
    # columns filled by hand by the Steward
    for col in ["label", "reason", "labelled_by", "labelled_at"]:
        sample[col] = ""
    out = ROOT / "review/labelled_pairs.csv"
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        raise SystemExit("review/labelled_pairs.csv already exists: delete it first, labels must not be lost.")
    sample.to_csv(out, index=False)
    print(f"Written {len(sample)} pairs to label: {len(candidates)} candidates + {len(random_rows)} random.")
    print(f"Hard cases included: {len(forced)} of {len(MUST_HAVE)}")


if __name__ == "__main__":
    main()