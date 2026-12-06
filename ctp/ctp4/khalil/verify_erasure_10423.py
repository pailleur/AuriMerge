"""CTP 4 - Exercise 4: PROVE that customer 10423 (and her second account 11233) is erased.
Run after erase_10423.sql, from 04_CTP4/submission:  python verify_erasure_10423.py

Her identifiers are read at run time from the request letter (erasure_request_10423.txt),
so this file and its output contain no personal data. Prints PASS/FAIL per check.
"""
import os
import re
from pathlib import Path

import psycopg2
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

ACCOUNTS = ("10423", "11233")
letter = (Path(__file__).parent.parent / "erasure_request_10423.txt").read_text(encoding="utf-8")
email = re.search(r"<([^>]+@[^>]+)>", letter).group(1).lower()
full_name = re.search(r"From:\s+(.+?)\s+<", letter).group(1)
street = re.search(r"\n\d+ (rue [^,]+),", letter).group(1)
# Full name, not surname alone: other customers are called Rousseau (namesakes must NOT be touched).
IDENTIFIERS = [email, full_name, street]
first, last = full_name.split()[0], full_name.split()[-1]

con = psycopg2.connect(host="localhost", port=int(os.environ.get("SHOPFAST_PG_PORT", "5432")), dbname="shopfast",
                       user="shopfast_admin", password=os.environ.get("SHOPFAST_PG_PASSWORD", "shopfast_admin"))
cur = con.cursor()
results = []


def check(name, ok, detail):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name:<62} {detail}")


# 1. Her identifiers appear NOWHERE: every text column of every table in raw, analytics, governance
cur.execute("""SELECT table_schema, table_name, column_name FROM information_schema.columns
               WHERE table_schema IN ('raw', 'analytics', 'governance') AND data_type IN ('text', 'character varying')
               AND table_name IN (SELECT table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE')""")
hits = 0
for schema, table, column in cur.fetchall():
    for ident in IDENTIFIERS:
        cur.execute(f'SELECT count(*) FROM "{schema}"."{table}" WHERE "{column}" ILIKE %s', (f"%{ident}%",))
        hits += cur.fetchone()[0]
check("No email / full name / street left in any text column", hits == 0, f"hits={hits}")
cur.execute("SELECT count(*) FROM raw.customers WHERE first_name ILIKE %s AND last_name ILIKE %s", (first, last))
n_name = cur.fetchone()[0]
check("No customer row with her first name + surname", n_name == 0, f"rows={n_name}")
cur.execute("SELECT count(*) FROM raw.customers WHERE last_name ILIKE %s AND customer_id <> ALL(%s)",
            (last, list(ACCOUNTS)))
n_namesakes = cur.fetchone()[0]
check("Namesakes untouched (other customers with her surname)", n_namesakes > 0, f"namesakes={n_namesakes}")

# 2. Both accounts: identity fields empty, consent withdrawn
cur.execute("""SELECT count(*) FROM raw.customers WHERE customer_id = ANY(%s) AND
               coalesce(first_name, last_name, email, phone, birth_date, address, city, postal_code) IS NULL
               AND marketing_consent = 'false'""", (list(ACCOUNTS),))
check("raw.customers: both accounts anonymised, consent = false", cur.fetchone()[0] == 2, "accounts=2")
cur.execute("""SELECT count(*) FROM analytics.customers WHERE customer_id = ANY(%s) AND
               coalesce(first_name, last_name, email, phone) IS NULL AND birth_year IS NULL""",
            ([int(a) for a in ACCOUNTS],))
check("analytics.customers: both accounts anonymised", cur.fetchone()[0] == 2, "accounts=2")

# 3. Deleted where there is no reason to keep
for table in ("raw.support_tickets", "raw.marketing_campaign_export"):
    cur.execute(f"SELECT count(*) FROM {table} WHERE customer_id = ANY(%s)", (list(ACCOUNTS),))
    n = cur.fetchone()[0]
    check(f"{table}: 0 rows left", n == 0, f"rows={n}")

# 4. She is out of every role's view (the masked view still shows an empty tombstone row)
cur.execute("SELECT count(*) FROM analytics.v_marketing_audience WHERE customer_id = ANY(%s)",
            ([int(a) for a in ACCOUNTS],))
check("Not in the marketing audience view", cur.fetchone()[0] == 0, "")

# 5. Kept for accounting: 9 orders and 9 payments, without card digits
cur.execute("SELECT count(*) FROM raw.orders WHERE customer_id = ANY(%s)", (list(ACCOUNTS),))
n_orders = cur.fetchone()[0]
cur.execute("""SELECT count(*), count(card_last4) FROM raw.payments WHERE order_id IN
               (SELECT order_id FROM raw.orders WHERE customer_id = ANY(%s))""", (list(ACCOUNTS),))
n_pay, n_card = cur.fetchone()
check("Accounting kept: orders + payments, card_last4 removed", n_orders == 9 and n_pay == 9 and n_card == 0,
      f"orders={n_orders} payments={n_pay} card_last4={n_card}")

# 6. Re-run Presidio on any text still linked to her accounts (tickets + customer fields)
nlp = NlpEngineProvider(nlp_configuration={"nlp_engine_name": "spacy",
                                           "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}).create_engine()
analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
cur.execute("""SELECT coalesce(message, '') || ' ' || coalesce(agent_notes, '') FROM raw.support_tickets
               WHERE customer_id = ANY(%s)
               UNION ALL
               SELECT concat_ws(' ', first_name, last_name, email, phone, birth_date, address, city, postal_code)
               FROM raw.customers WHERE customer_id = ANY(%s)""", (list(ACCOUNTS), list(ACCOUNTS)))
texts = [t for (t,) in cur.fetchall()]
findings = sum(len(analyzer.analyze(text=t, language="en", score_threshold=0.4)) for t in texts)
check("Presidio re-scan of everything linked to her accounts", findings == 0,
      f"texts={len(texts)} findings={findings}")

# 7. The audit log proves what / when / who, and holds no personal data
cur.execute("""SELECT count(*), count(DISTINCT object), min(executed_by) FROM governance.erasure_log
               WHERE request_id = 'DSAR-2026-014'""")
n_log, n_objects, who = cur.fetchone()
cur.execute("SELECT string_agg(concat_ws(' ', object, action, legal_reason), ' ') FROM governance.erasure_log")
log_text = (cur.fetchone()[0] or "").lower()
pii_in_log = sum(i.lower() in log_text for i in IDENTIFIERS) + ("@" in log_text)
check("Audit log: one line per decision, executed_by recorded", n_log >= 7 and who is not None,
      f"lines={n_log} objects={n_objects} by={who}")
check("Audit log contains no personal data", pii_in_log == 0, f"pii_hits={pii_in_log}")

con.close()
print("\nERASURE DSAR-2026-014:", "PROVEN" if all(results) else "NOT COMPLETE")
