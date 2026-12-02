"""Quality & Privacy (Khalil HAOUARI): prove that review files, reports and logs contain NO personal data.

Two kinds of checks on every file that is supposed to hold ids and counts only:
  1. patterns: anything that looks like an email (x@y.z) or a phone number (+33612345678, 06 12 34 56 78)
  2. real values: every email, phone and full name of the 1,233 customers (from customers_std.csv)
Exit code 1 if anything is found (usable in a pipeline or CI). The output never prints the value found,
only the file and the kind of hit, so this check cannot leak data itself.
"""
from pathlib import Path
import re
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CUSTOMERS = ROOT / "data" / "output" / "customers_std.csv"

# Files that must contain ids and counts only (personal data lives in customers_std / customer_master)
FILES = [
    "review/review_queue.csv", "review/merge_decisions.csv", "review/labelled_pairs.csv",
    "data/output/pairs_scored.csv", "data/output/crosswalk.csv", "data/output/standardisation_report.csv",
    "data/output/master_summary.json", "data/output/merge_log.csv", "docs/quality_report.md",
]
LOG_DIRS = ["logs"]

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+\d{9,15}\b|\b0\d(?:[ .]?\d{2}){4}\b")


def known_values():
    """The real personal values we must never see outside the customer files."""
    c = pd.read_csv(CUSTOMERS, dtype=str, keep_default_na=False)
    emails = {e for e in c["email_clean"] if e}
    phones = {p for p in c["phone_clean"] if p}
    names = {f"{f} {l}".lower() for f, l in zip(c["first_name_display"], c["last_name_display"]) if f and l}
    return {"email": emails, "phone": phones, "full name": names}


def scan_text(text, values):
    """Return the kinds of personal data found in text (never the values)."""
    hits = []
    if EMAIL.search(text):
        hits.append("email pattern")
    if PHONE.search(text):
        hits.append("phone pattern")
    lower = text.lower()
    for kind, items in values.items():
        if any(item.lower() in lower for item in items):
            hits.append(f"real customer {kind}")
    return hits


def main():
    values = known_values()
    paths = [ROOT / f for f in FILES if (ROOT / f).is_file()]
    for d in LOG_DIRS:
        if (ROOT / d).is_dir():
            paths += sorted((ROOT / d).rglob("*.log"))
    problems = 0
    for path in paths:
        hits = scan_text(path.read_text(encoding="utf-8", errors="ignore"), values)
        status = "FAIL " + ", ".join(hits) if hits else "ok"
        problems += bool(hits)
        print(f"{status:<40} {path.relative_to(ROOT)}")
    print(f"\nFiles checked: {len(paths)} | with personal data: {problems}")
    print("NO PII CHECK:", "PASSED" if problems == 0 else "FAILED")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
