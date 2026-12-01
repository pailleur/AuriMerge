"""Step 1 of the pipeline - Quality & Privacy (Khalil HAOUARI): clean the raw customers.

Reads   data/raw/customers.csv              1,241 rows, 13 columns, dirty on purpose
Writes  data/output/customers_std.csv       1,233 rows, 15 columns = the contract read by src/match.py
        data/output/standardisation_report.csv   counts per field (no personal values)

Rules
- The raw file is never modified. Exact copies (all 13 columns identical) are removed: 1,241 -> 1,233.
- A missing or unusable value becomes an empty string, never "nan", so it can never count as a match.
- *_clean names are for COMPARING (lower case, no accents, ss instead of the German letter);
  *_display names are for SHOWING in the master (accents and capital letters kept).
- Privacy: this script prints counts only, never a name, an email or a phone number.
"""
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import pandas as pd
import phonenumbers

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw" / "customers.csv"
OUT_FILE = ROOT / "data" / "output" / "customers_std.csv"
REPORT_FILE = ROOT / "data" / "output" / "standardisation_report.csv"

# The 15 output columns, in the order of the contract (section 8.1)
COLUMNS = [
    "customer_id", "first_name_clean", "last_name_clean", "first_name_display", "last_name_display",
    "email_clean", "phone_clean", "birth_date_clean", "signup_date_clean", "address_clean", "city_clean",
    "postal_code_clean", "country_clean", "marketing_consent_clean", "loyalty_tier_clean",
]

# 17 spellings found in the file -> 4 ISO codes
COUNTRIES = {
    "fr": "FR", "fra": "FR", "france": "FR",
    "de": "DE", "deu": "DE", "germany": "DE", "allemagne": "DE",
    "es": "ES", "esp": "ES", "spain": "ES", "espagne": "ES",
    "be": "BE", "bel": "BE", "belgium": "BE", "belgique": "BE",
}
TIERS = {"bronze", "silver", "gold", "platinum"}

# 4 date formats found in the file. The separator tells the order: profiling the whole file shows
# every "/" date has a day up to 31 first (day/month), every "-" date has a day up to 31 second (month-day).
DATE_FORMATS = [
    (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),   # 1991-03-08
    (r"\d{4}/\d{2}/\d{2}", "%Y/%m/%d"),   # 1991/03/08
    (r"\d{2}/\d{2}/\d{4}", "%d/%m/%Y"),   # 08/03/1991
    (r"\d{2}-\d{2}-\d{4}", "%m-%d-%Y"),   # 03-08-1991
]


def tidy(value):
    """Remove outer spaces and collapse inner spaces. Missing -> ''."""
    if value is None or pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def remove_accents(text):
    """'Adèle' -> 'Adele', 'Heß' -> 'Hess' (so accents never block a match)."""
    text = text.replace("ß", "ss").replace("ẞ", "SS")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def clean_name(value):
    """For comparing: 'ROUSSEAU ' -> 'rousseau', 'Adèle' -> 'adele'."""
    return remove_accents(tidy(value)).lower()


def display_name(value):
    """For showing: 'camille' -> 'Camille', 'LE GALL' -> 'Le Gall' (accents kept)."""
    return tidy(value).lower().title()


def clean_email(value):
    """Lower case, no spaces, German letter -> ss: 'DUNJA.HESS@YAHOO.FR' and 'dunja.heß@yahoo.fr' become equal."""
    return re.sub(r"\s+", "", tidy(value)).lower().replace("ß", "ss")


def clean_country(value):
    return COUNTRIES.get(tidy(value).lower(), "")


def clean_phone(value, country):
    """Any of the 6 formats -> E.164 '+33612489327'. Invalid number, or local number without a country -> ''.

    Known quality issue (see docs/quality_report.md): is_valid_number checks that the number EXISTS in the
    real numbering plan. The synthetic data uses Belgian mobiles (+32 6..) that do not exist, so 243 phones
    are emptied, 157 of them Belgian. The looser is_possible_number keeps them (only 8 emptied), but the
    Splink training in match.py then fails (an m probability underflows), so we keep the contract rule
    "empty if invalid" until match.py can train with them.
    """
    text = tidy(value)
    if not text:
        return ""
    if text.startswith("00"):                      # 0033684884021 -> +33684884021
        text = "+" + text[2:]
    try:
        number = phonenumbers.parse(text, country or None)   # country is used only for local numbers (06...)
    except phonenumbers.NumberParseException:
        return ""
    if not phonenumbers.is_valid_number(number):
        return ""
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def clean_date(value):
    """One of the 4 formats -> 'YYYY-MM-DD'. Anything else, or an impossible date -> ''."""
    text = tidy(value)
    for pattern, date_format in DATE_FORMATS:
        if re.fullmatch(pattern, text):
            try:
                return datetime.strptime(text, date_format).strftime("%Y-%m-%d")
            except ValueError:                     # e.g. 31/02/1990 does not exist
                return ""
    return ""


def clean_postal_code(value, country):
    """Keep 5 digits. A French code that lost its leading 0 in a spreadsheet (1276) gets it back (01276)."""
    text = tidy(value)
    if country == "FR" and re.fullmatch(r"\d{4}", text):
        text = text.zfill(5)
    return text if re.fullmatch(r"\d{5}", text) else ""


def clean_consent(value):
    text = tidy(value).lower()
    return text if text in {"true", "false"} else ""      # never invent a consent


def clean_tier(value):
    text = tidy(value).lower().replace("platinium", "platinum")
    return text if text in TIERS else ""


def standardise(raw):
    """raw = the 13 source columns as text. Returns (customers_std, report)."""
    prepared = raw.drop_duplicates()                       # exact copies only: every column identical
    if not prepared["customer_id"].is_unique:
        raise ValueError("A customer_id appears twice with different values: check the source before cleaning.")

    out = pd.DataFrame({"customer_id": prepared["customer_id"].map(tidy)})
    out["country_clean"] = prepared["country"].map(clean_country)        # first: phone and postal code need it
    out["first_name_clean"] = prepared["first_name"].map(clean_name)
    out["last_name_clean"] = prepared["last_name"].map(clean_name)
    out["first_name_display"] = prepared["first_name"].map(display_name)
    out["last_name_display"] = prepared["last_name"].map(display_name)
    out["email_clean"] = prepared["email"].map(clean_email)
    out["phone_clean"] = [clean_phone(p, c) for p, c in zip(prepared["phone"], out["country_clean"])]
    out["birth_date_clean"] = prepared["birth_date"].map(clean_date)
    out["signup_date_clean"] = prepared["signup_date"].map(clean_date)
    out["address_clean"] = prepared["address"].map(tidy)
    out["city_clean"] = prepared["city"].map(tidy)
    out["postal_code_clean"] = [clean_postal_code(p, c) for p, c in zip(prepared["postal_code"], out["country_clean"])]
    out["marketing_consent_clean"] = prepared["marketing_consent"].map(clean_consent)
    out["loyalty_tier_clean"] = prepared["loyalty_tier"].map(clean_tier)
    out = out[COLUMNS].fillna("").astype(str).sort_values("customer_id").reset_index(drop=True)

    # Report: for each cleaned field, how many were empty in the source and how many became
    # empty because the value was unusable. Counts only - no personal value is written.
    source_of = {"first_name_clean": "first_name", "last_name_clean": "last_name", "email_clean": "email",
                 "phone_clean": "phone", "birth_date_clean": "birth_date", "signup_date_clean": "signup_date",
                 "address_clean": "address", "city_clean": "city", "postal_code_clean": "postal_code",
                 "country_clean": "country", "marketing_consent_clean": "marketing_consent",
                 "loyalty_tier_clean": "loyalty_tier"}
    source = prepared.reset_index(drop=True).sort_values("customer_id").reset_index(drop=True)
    rows = [{"check": "raw_rows", "count": len(raw)},
            {"check": "exact_copies_removed", "count": len(raw) - len(prepared)},
            {"check": "output_rows", "count": len(out)}]
    for clean_col, source_col in source_of.items():
        empty_source = source[source_col].map(tidy).eq("")
        empty_clean = out[clean_col].eq("")
        rows.append({"check": f"{clean_col}: empty in source", "count": int(empty_source.sum())})
        rows.append({"check": f"{clean_col}: unusable -> emptied", "count": int((empty_clean & ~empty_source).sum())})
    return out, pd.DataFrame(rows)


def main():
    raw = pd.read_csv(RAW_FILE, dtype=str, keep_default_na=False)   # everything as text; '' stays ''
    customers, report = standardise(raw)
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    customers.to_csv(OUT_FILE, index=False, encoding="utf-8")
    report.to_csv(REPORT_FILE, index=False, encoding="utf-8")
    counts = dict(zip(report["check"], report["count"]))
    print(f"Raw rows: {counts['raw_rows']} | exact copies removed: {counts['exact_copies_removed']} "
          f"| customers written: {counts['output_rows']}")
    emptied = report[report["check"].str.endswith("emptied") & report["count"].gt(0)]
    for _, row in emptied.iterrows():
        print(f"  {row['check']}: {row['count']}")
    print(f"Saved {OUT_FILE.relative_to(ROOT)} and {REPORT_FILE.relative_to(ROOT)} (counts only, no personal data).")


if __name__ == "__main__":
    main()
