# CTP 4 — Privacy, security & access control (Khalil HAOUARI)

| # | Required | File(s) | Result |
|---|---|---|---|
| 1 | `classification_matrix.csv` (16 columns) | `classification_matrix.csv` | 16 columns of customers, payments, support_tickets: personal Y/N, category, level, why, who sees it, masking rule |
| 2 | `support_tickets_redacted.csv` + 3-line precision note (20 findings checked) | `support_tickets_redacted.csv`, `precision_note.md`, `presidio_scan.py` | DATE_TIME 2/20 real (10%), PERSON 17/20 (85%); tuned per column + 3 custom recognizers; residual check: 0 emails, IBANs, cards, phones, dates, names, addresses left |
| 3 | `rbac.sql` + output of `test_access.py`, ALL TESTS PASS | `rbac.sql`, `test_access_output.txt` (+ `test_access_before.txt`, `ana_view_of_camille.txt`) | **9/9 PASS** (before: 4 FAIL) |
| 4 | `pseudo_kanon.py` + 3 lines: when is an export anonymous enough? | `pseudo_kanon.py`, `anonymity_note.md` | SHA-256 reversed for 604 rows, HMAC 0; 91% unique on postal code + birth year + tier; k ≥ 5 at country + decade + tier (−13.5% rows) |
| 5 | `erase_10423.sql` + completed runbook + 2 RoPA lines | `erase_10423.sql`, `erasure_runbook_10423.md`, `ropa.csv` (+ `verify_erasure_10423.py`, `erasure_before.txt`, `erasure_run_output.txt`, `erasure_evidence.txt`) | **both accounts (10423 + 11233)** handled in one transaction, 7-line audit log with no PII, 12/12 checks **PROVEN**, honest 5-line reply to the customer |
| 6 | `retention_policy.md` | `retention_policy.md` | 6 categories, legal hold, RACI, evidence |

## How it was run
```
docker compose up -d                                   (in shopfast-kit)
Get-Content 00_setup_analytics.sql | docker exec -i shopfast-db psql -U shopfast_admin -d shopfast
Get-Content rbac.sql | docker exec -i shopfast-db psql -U shopfast_admin -d shopfast
python test_access.py                                  -> ALL TESTS PASS
Get-Content erase_10423.sql | docker exec -i shopfast-db psql -U shopfast_admin -d shopfast
python verify_erasure_10423.py                         -> ERASURE DSAR-2026-014: PROVEN
```

## Key points
- The analyst's masked view still shows Camille's initial, email domain, country, tier, birth decade and all 9 orders: **pseudonymised, not anonymous**.
- Camille has **two accounts**; namesakes (other customers called Rousseau) are left untouched.
- Orders and payments are **kept 10 years** (accounting law, GDPR art. 17.3.b) without card digits; tickets and marketing row deleted; keyed-hash suppression list for the objection (art. 21).
- Open action written in the runbook: the CSV extracts feed dbt and the golden-record pipeline, so a rebuild would bring her back until they are purged.
- The Presidio findings file (it lists the personal data found) is deliberately **not** submitted.
