# Erasure runbook — request DSAR-2026-014 (customer 10423)

**Received:** Tue 1 Dec 2026, 08:12 (privacy@shopfast.example) · **Deadline:** **Fri 1 Jan 2027** (one month, GDPR art. 12.3)
**Owner of the decision (A):** DPO · **Data Owner (Customer domain) informed on:** 1 Dec 2026
**Executed by (custodian, R):** Khalil (Custodian) · **Inventory (C):** Steward · **Answer sent by:** DPO

RACI used (CM 1): Delete a customer's data → DPO **A**, Custodian **R**, Steward **C**, Owner **I**.
Request type: erasure (art. 17) **and** objection to marketing (art. 21) — "please stop sending me promotional emails".
Identity check: the request comes from the email address registered on the account → identity accepted.

## 1. Identify the person (all accounts!)
| System / table | How we searched | IDs found |
|---|---|---|
| raw.customers | account id from the request (10423) + same email, phone, birth date, address | **10423** |
| raw.customers | golden-record crosswalk (Topic 5): both ids map to master **M10423** (same email, phone, birth date, address; name written in lower/upper case) | **11233** (second account, signed up 2025) |
| raw.customers | namesakes checked and **excluded**: other customers called Rousseau (different first name, email, birth date) | not her — not touched |

## 2. Inventory of her data (CM 2 inventory + CTP 3 lineage)
| Where | What | Action: DELETE / ANONYMISE / KEEP | Legal reason if kept | Rows |
|---|---|---|---|---|
| raw.customers | 2 accounts: name, email, phone, birth date, address, consent, tier | **ANONYMISE** (id kept as empty tombstone, consent = false) | id only, as key of the accounting records below | 2 |
| raw.orders | 9 orders (7 + 2), Feb 2025 → Oct 2026, amounts | **KEEP** | Code de commerce L123-22: accounting records 10 years → GDPR art. 17.3.b (legal obligation). Linked only to the anonymised id | 9 |
| raw.order_items | order lines of those 9 orders | **KEEP** | same (part of the invoice) | lines of 9 orders |
| raw.payments | 9 payments; 5 with card_last4 | **ANONYMISE**: card_last4 removed, amounts kept | amounts = accounting (10 years); card digits not required | 9 |
| raw.support_tickets | 2 tickets: her erasure request (name, email, phone) and a delivery ticket (address; agent note with birth date) | **DELETE** | none (tickets closed); the request itself is evidenced by this runbook + log, not by the ticket text | 2 |
| raw.marketing_campaign_export | 1 row (spring_2026 campaign: email, first name, tier) | **DELETE** + keyed hash in `governance.marketing_suppression` | suppression list = art. 21: proof she must never be re-imported into a campaign | 1 |
| analytics.customers | clean copy of raw.customers (2 accounts) | **ANONYMISE** | — | 2 |
| analytics.orders | clean copy of raw.orders | **KEEP** | accounting, as above | 9 |
| analytics views (v_customers_masked, v_marketing_audience, v_ds_churn_features) | computed from analytics.customers, store nothing | nothing to run — verified she is out of the marketing audience | — | 0 |
| CSV extracts `shopfast-kit/data/*.csv` + Postgres init script | **source files of 3 pipelines**: the DB init, the CTP 3 dbt project and the Topic 5 golden-record pipeline read these CSVs directly | **OPEN ACTION** for the extract owner: purge her rows from the extracts, then rebuild dbt + golden record. Until then any rebuild or `docker compose down -v` brings her back → re-run `erase_10423.sql` after every restore/rebuild | — (shared training kit, not modified here) | 2 + 9 + 2 + 1 |
| dbt DuckDB file (CTP 3 `shopfast.duckdb`) | built from the CSVs | **DELETE file and rebuild** after the extracts are purged | — | — |
| Golden record (`topic5-golden-record/golden_record.duckdb`, outputs) | stg_customers, customer_master M10423, crosswalk | **DELETE file and rebuild** after the extracts are purged (crosswalk.csv holds ids only) | — | 2 + 1 |
| Presidio working files (`pii_findings*.csv`) | extracted PII text, including hers | **DELETE** (working files, never committed); `support_tickets_redacted.csv` regenerated without her tickets | — | — |
| OpenRefine projects, laptops, email tool | CTP 2 cleaning projects may hold customers.csv | **DELETE** the projects; marketing email tool: add her to the tool's unsubscribe list | — | — |
| Backups and logs | Postgres volume / backups; pipeline logs | **KEEP until backup expiry** (not restored for normal use); if restored, re-run `erase_10423.sql` before use. Pipeline logs hold ids and counts only (tested) | backups expire on their normal cycle | — |

## 3. Execution (SQL file name, date, who)
- File: `erase_10423.sql` — **one transaction** (all or nothing), identifies her by account ids only (no PII in the file).
- Every step writes one line to `governance.erasure_log`: request id, table, action, row count, legal reason, `executed_by`, `executed_at`. No personal data in the log.
- Executed: 1 Dec 2026 by `shopfast_admin` (Custodian) — see the log output in `erasure_evidence.txt`.

## 4. Verification (queries proving nothing is left, Presidio re-scan)
`verify_erasure_10423.py` (identifiers read at run time from the request letter, so no PII in code or output):
1. Her email, full name and street appear in **no text column** of raw, analytics or governance.
2. No customer row with her first name + surname; **namesakes untouched**.
3. Both accounts anonymised in raw and analytics, consent = false.
4. 0 tickets, 0 marketing-export rows; not in the marketing audience view.
5. Accounting kept: 9 orders, 9 payments, 0 card digits.
6. **Presidio re-scan** of every text still linked to her accounts: 0 findings.
7. Audit log: one line per decision with who and when; **no personal data in it**.
Result: see `erasure_evidence.txt`.

## 5. Answer to the customer (5 lines)
> Dear Ms Rousseau, we received your request on 1 December 2026 and have completed it. We found **two accounts** in your name and erased both: your name, email, phone, birth date and address, your two messages to customer service, and your entry in our marketing list; you will receive no more promotional emails.
> We keep the records of your 9 orders and their payments, without your identity or card digits, because French accounting law requires us to keep them for 10 years (Code de commerce art. L123-22); they will be deleted after that period.
> To guarantee you are never added to a campaign again, we keep a coded (hashed) version of your email in our opposition list; it cannot be used to contact you.
> Our backups still contain your data until they expire on their normal cycle; they are not used for any purpose, and if one were ever restored, your erasure would be applied again before use.
> You can contact our DPO at privacy@shopfast.example, and you have the right to lodge a complaint with the CNIL (www.cnil.fr).
