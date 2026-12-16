"""CTP 4 - Exercise 3 (completed): pseudonymisation is not anonymisation.
Run from 04_CTP4/submission:  python pseudo_kanon.py
Part A: an UNSALTED hash of an email can be reversed by anyone who has a list of emails.
Part B: k-anonymity of a 'harmless' export (postal code + birth year + tier).
"""
import hashlib
import hmac
import os
import re
import secrets

import pandas as pd

KIT = "../../shopfast-kit/data/"
c = pd.read_csv(KIT + "customers.csv", dtype=str).drop_duplicates()
c["email"] = c["email"].str.strip().str.lower()
c = c[c["email"].notna()]

# ---------- Part A ----------
c["email_sha256"] = c["email"].map(lambda e: hashlib.sha256(e.encode()).hexdigest())   # what a junior engineer ships

# TODO A1: keyed hash (HMAC). The key lives OUTSIDE Git (env var / secret manager), never next to the data.
SECRET = os.environ.get("SHOPFAST_PSEUDO_KEY", "").encode() or secrets.token_bytes(32)  # demo: random if unset
c["email_hmac"] = c["email"].map(lambda e: hmac.new(SECRET, e.encode(), hashlib.sha256).hexdigest())

leaked = pd.read_csv(KIT + "marketing_campaign_export.csv", dtype=str)   # attacker has a list of emails
lookup = {hashlib.sha256(e.strip().lower().encode()).hexdigest(): e for e in leaked["email"].dropna()}
reid_plain = c["email_sha256"].map(lookup).notna().sum()
print(f"Part A - re-identified with a list of {len(lookup)} emails: plain SHA-256 = {reid_plain}")

# TODO A2: same attack on the HMAC column. The attacker can hash his list, but without the key
# his hashes never equal ours -> 0. (With the key, it is reversible again: still pseudonymised data.)
reid_hmac = c["email_hmac"].map(lookup).notna().sum()
print(f"Part A - same attack on HMAC-SHA256 (secret key)         = {reid_hmac}")

# ---------- Part B ----------
c["birth_year"] = c["birth_date"].map(
    lambda v: int(re.search(r"(\d{4})", str(v)).group(1)) if re.search(r"(\d{4})", str(v)) else None)
n = len(c)


def k_report(df, qi, label):
    k = df.groupby(qi, dropna=False)["customer_id"].transform("count")
    print(f"Part B - {label:<38} unique (k=1): {int((k == 1).sum()):>4} / {len(df)}"
          f"   k<5: {int((k < 5).sum()):>4}   median k: {int(k.median())}")
    return k


qi = ["postal_code", "birth_year", "loyalty_tier"]          # quasi-identifiers of a 'harmless' export
k_report(c, qi, "postal code + birth year + tier")

# TODO B1: generalise - postal code -> 2-digit department, birth year -> decade
c["department"] = c["postal_code"].str.zfill(5).str[:2]
c["birth_decade"] = (c["birth_year"] // 10 * 10).astype("Int64")
k_report(c, ["department", "birth_decade", "loyalty_tier"], "department + decade + tier")

# TODO B2: generalise more - country instead of department (tier kept: it is the useful column)
c["country_iso"] = c["country"].str.strip().str.lower().map(
    {"fr": "FR", "fra": "FR", "france": "FR", "de": "DE", "deu": "DE", "germany": "DE", "allemagne": "DE",
     "be": "BE", "bel": "BE", "belgium": "BE", "belgique": "BE", "es": "ES", "spain": "ES", "espagne": "ES"})
qi_final = ["country_iso", "birth_decade", "loyalty_tier"]
k = k_report(c, qi_final, "country + decade + tier")

# TODO B3: suppress the rows still in groups smaller than 5
export = c.loc[k >= 5, qi_final]
lost = n - len(export)
print(f"Part B - suppressed {lost} rows ({lost / n:.1%}); export keeps {len(export)} rows, "
      f"{export.groupby(qi_final, dropna=False).ngroups} groups, smallest group = "
      f"{export.groupby(qi_final, dropna=False).size().min()}")

# Answer (3 lines) -> see anonymity_note in the submission README:
# 1. A hash is not anonymisation: plain SHA-256 is reversed by a simple dictionary of emails; HMAC stops
#    outsiders but whoever holds the key can re-link, so it stays personal data under GDPR.
# 2. postal code + birth year + tier singles out most customers; only country + decade + tier with
#    groups >= 5 (small groups suppressed) gives every row at least 4 look-alikes.
# 3. An export may leave ShopFast only as aggregates with k >= 5 (better 10, the stats-office rule),
#    no direct identifiers, and after checking it cannot be joined with another release to break k.
