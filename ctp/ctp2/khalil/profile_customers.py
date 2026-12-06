"""CTP 2 - Exercise 1 (completed): profile customers.csv and write the quality scorecard.
Run from 02_CTP2/submission:  python profile_customers.py
Every rule = one line of quality_scorecard.csv: failing rows, total, score, severity, who fixes.
score_pct = 100 * (1 - failing_rows / total_rows)
"""
import pandas as pd

KIT = "../../shopfast-kit/data/"
LAB_DATE = pd.Timestamp("2026-11-25")          # day of CTP 2: "today" for accuracy / timeliness rules

df = pd.read_csv(KIT + "customers.csv", dtype=str)   # dtype=str keeps the raw text (e.g. 01300)
orders = pd.read_csv(KIT + "orders.csv", dtype=str)
n = len(df)
email = df["email"].str.strip().str.lower()


def parse_any_date(v):
    """The 4 formats found in the file: the separator tells the order."""
    if pd.isna(v):
        return pd.NaT
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m-%d-%Y"):
        d = pd.to_datetime(v.strip(), format=fmt, errors="coerce")
        if pd.notna(d):
            return d
    return pd.NaT


birth = df["birth_date"].map(parse_any_date)
country = df["country"].str.strip()
is_fr = country.str.lower().isin(["fr", "fra", "france"])
order_dates = pd.to_datetime(orders["order_date"], format="%Y-%m-%d", errors="coerce")
latest_order = order_dates[order_dates <= LAB_DATE].max()

# (dimension, rule, column, how measured, failing, total, severity, who fixes)
rules = [
    ("Completeness", "Every customer has an email", "email", "email empty after trim",
     int(email.isna().sum()), n, "medium", "Owner - make email mandatory in the signup form"),
    ("Completeness", "Every customer has a country", "country", "country empty",
     int(country.isna().sum()), n, "medium", "Owner - country is mandatory for delivery and VAT"),
    ("Uniqueness", "customer_id is unique (no copied rows)", "customer_id", "rows whose customer_id already appeared above",
     int(df["customer_id"].duplicated().sum()), n, "high", "Custodian - drop exact copies at ingestion"),
    ("Uniqueness", "One account per person (email unique)", "email", "rows sharing a lower-cased email with another row",
     int(email[email.notna()].duplicated(keep=False).sum()), n, "high",
     "Steward - review / merge duplicates (golden record); Owner approves merges"),
    ("Validity", "Email looks like an email", "email", r"regex ^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$ on filled emails",
     int((~email.dropna().str.match(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")).sum()), int(email.notna().sum()), "medium",
     "Owner - validate the email in the signup form"),
    ("Validity", "Loyalty tier is bronze / silver / gold / platinum", "loyalty_tier", "exact value not in the 4 allowed",
     int((~df["loyalty_tier"].isin(["bronze", "silver", "gold", "platinum"])).sum()), n, "low",
     "Custodian - lower-case + fix 'platinium' in transform"),
    ("Validity", "French postal code has 5 digits", "postal_code", "French customers whose postal code is not 5 digits",
     int((is_fr & ~df["postal_code"].fillna("").str.fullmatch(r"\d{5}")).sum()), int(is_fr.sum()), "medium",
     "Custodian - restore the leading 0 lost by a spreadsheet export"),
    ("Consistency", "Country is an ISO-2 code (FR DE ES BE)", "country", "filled value not exactly FR / DE / ES / BE",
     int((country.notna() & ~country.isin(["FR", "DE", "ES", "BE"])).sum()), int(country.notna().sum()), "medium",
     "Steward defines the mapping; Custodian applies it (18 spellings -> 4 codes)"),
    ("Consistency", "Signup date written YYYY-MM-DD", "signup_date", "value not matching ^\\d{4}-\\d{2}-\\d{2}$",
     int((~df["signup_date"].fillna("").str.match(r"^\d{4}-\d{2}-\d{2}$")).sum()), n, "medium",
     "Custodian - convert the 4 formats to ISO in transform"),
    ("Accuracy", "Birth date is plausible (1906 .. 18 years before today)", "birth_date",
     "parsed date before 1906-01-01 or after LAB_DATE - 18 years (or unreadable)",
     int(((birth < pd.Timestamp("1906-01-01")) | (birth > LAB_DATE - pd.DateOffset(years=18)) | birth.isna()).sum()), n,
     "medium", "Owner - age check at signup (selling to minors is a legal issue)"),
    ("Timeliness", "Orders loaded within 24 h", "orders.order_date",
     f"days between LAB_DATE and latest non-future order ({latest_order.date()}); 1 failing check if > 1 day",
     int((LAB_DATE - latest_order).days > 1), 1, "high",
     "Custodian - the daily load is stale: alert + freshness SLA in the contract"),
]

scorecard = pd.DataFrame(rules, columns=["dimension", "rule_in_plain_words", "column", "how_you_measured_it",
                                         "failing_rows", "total_rows", "severity_high_medium_low",
                                         "who_should_fix_owner_steward_custodian"])
scorecard.insert(6, "score_pct", (100 * (1 - scorecard["failing_rows"] / scorecard["total_rows"])).round(1))
scorecard.to_csv("quality_scorecard.csv", index=False)

pd.set_option("display.width", 200)
print(f"customers.csv: {n} rows | latest non-future order: {latest_order.date()} "
      f"({(LAB_DATE - latest_order).days} days before {LAB_DATE.date()})\n")
print(scorecard[["dimension", "rule_in_plain_words", "failing_rows", "total_rows", "score_pct",
                 "severity_high_medium_low"]].to_string(index=False))
print(f"\n{len(scorecard)} rules over {scorecard['dimension'].nunique()} dimensions -> quality_scorecard.csv")
