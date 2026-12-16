# CTP 3 — Catalog, lineage & glossary (Khalil)

The YAML files live in `03_CTP3/shopfast_dbt/models/`; copies are here. Re-run from `shopfast_dbt` with the venv active:
`dbt build` → `python check_governance.py` → `dbt docs generate` → `dbt docs serve --port 8080`.

| # | Required | File | Result |
|---|---|---|---|
| 1 | `_staging.yml` + `_marts.yml`, check_governance PASSED (paste output) | `_staging.yml`, `_marts.yml`, `governance_check_before.txt`, `governance_check_after.txt` | before: **FAILED (7 problems)**, 2/5 columns documented → after: **PASSED, 58/58 columns**; 30 data tests (29 pass, 1 warning by design) |
| 2 | `exposures.yml` with 3 exposures + 5-line impact note | `exposures.yml`, `impact_payments_cents.md`, `lineage_payments_downstream.txt` | Sales dashboard, Finance monthly report, churn model; payments impacts all 3 |
| 3 | Glossary (5 terms) + `glossary.md` docs blocks | `glossary_template.csv`, `glossary.md` | 5 terms + "recently active customer"; `net_revenue_eur` and `gross_revenue_eur` show the glossary definition via `{{ doc() }}` |
| 4 | Data dictionary, 15 columns of orders + payments | `data_dictionary_template.csv` (+ `data_dictionary_from_dbt.csv` generated from the YAML) | 15 columns, all 12 fields filled |

## Governance check output (after)
```
Models: 7 | documented columns: 58/58
GOVERNANCE CHECK: PASSED
```

## What changed, in plain words
- **Every model** has a description, an owner (who decides), a steward (who maintains), a domain and a tier (gold = used by executives).
- **14 personal columns** are tagged `pii` with a classification (internal / confidential / restricted): search "pii" in the docs site to find them all.
- **New tests**: allowed values for country, tier, status, channel, method, currency, payment status; a foreign-key test orders → customers set to **warn** (14 orphan orders are a known issue to quarantine, not a reason to stop the build).
- **The cents incident** is written where it belongs: `stg_payments.amount` = "EUROS with 2 decimals - NOT cents".

## Decisions and findings
- **Active customer** = a non-cancelled order in the last 12 months (board, comparable years). Sales' 6-month view is a separate term, **recently active customer** — one term = one definition.
- **Net revenue** = (gross − refunds) / 1.20, excluding VAT, shipping included. Sales' "incl. VAT" figure is gross revenue minus refunds, a different term.
- **Open issue for Finance:** 1.20 is the French VAT rate, but 34% of orders ship to BE (21%), DE (19%) or ES (21%).
- **Known gap:** `dim_customers.last_order_date` counts cancelled orders, so it cannot decide alone whether a customer is active (documented on the column).
- **Head vs code** (step 5 of Ex 4): comparing my dictionary with `data_dictionary_from_dbt.csv`, the YAML has no classification for 13 non-personal columns (e.g. `amount` is confidential), and no types, units, ranges, nullability, examples or source systems — business knowledge still only in people's heads.
