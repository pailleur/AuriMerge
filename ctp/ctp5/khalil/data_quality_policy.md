# ShopFast — Data Quality Policy (1 page)

**Version** 1.0 · **Owner** Chief Data Officer · **Approved by the Data Council on** 2 Dec 2026 · **Review** every 12 months

## 1. Purpose
In November the payments team switched `amount` from euros to cents: every value was valid, all naive checks passed, and revenue dashboards were 100× wrong. This policy makes sure gold data is owned, tested and protected by a contract, so a change like that is stopped before it reaches a report.

## 2. Scope
**In (year 1):** gold-tier data used by executives and finance — customers, orders, payments, `fct_orders`, `dim_customers`. **Out for now:** silver data (products, order items), ad-hoc exports and sandboxes; they join in year 2.

## 3. Principles (what, not how)
- Every gold dataset has a named **Owner** who sets its quality thresholds, and a **Steward** who maintains its rules.
- A quality rule is **written in plain words, then automated**; no gold data is published without passing its tests.
- Data exchanged between teams is covered by a **data contract**; breaking changes follow versioning and need the consumer's approval.
- Failures are handled by **severity** — money and the law first — and are never fixed silently.
- Quality is **measured and reported** every month, with a trend.

## 4. Standards (apply to all gold data)
| Dimension | Standard | Threshold |
|---|---|---|
| Completeness | Mandatory fields are filled (ids, dates, amounts, email) | ≥ 99% per field |
| Uniqueness | Primary keys are unique; duplicate people are flagged for review | 100% unique keys |
| Validity | Values match format and allowed lists (ISO dates and codes, contract value ranges) | 100%; amounts within the contract range |
| Timeliness | Gold tables are loaded before 06:00 Europe/Paris | ≥ 95% of daily loads on time |

## 5. Roles (RACI)
| Activity | Owner | Steward | Custodian | Data Council |
|---|---|---|---|---|
| Set a threshold (e.g. ≤ 1% missing emails) | A | R | C | I |
| Write the rule in plain words | C | A/R | C | – |
| Code the test, run it on every load | I | C | A/R | – |
| Fix the source (form, export, producer) | A | R | C | I |
| Approve a policy change or exception | C | C | I | A |

## 6. Incident handling (CTP 2 severity table)
| Severity | Example | Action | Who is told, how fast |
|---|---|---|---|
| Critical | duplicate key, amount ×100 | stop the load, keep yesterday's data | Custodian on call + Owner, within 1 hour |
| High | orphan orders | load, quarantine bad rows | Steward, next morning |
| Medium | status spelled `SHIPPED` | fix in transform, log it | Steward, weekly report |
| Low | missing phone | count in the scorecard | monthly review |

## 7. Procedures (how — in Git)
Quality rules and Great Expectations suites (`ctp/ctp2`), dbt tests and governance check in CI (`ctp/ctp3`), data contracts with CI breaking-change gate and CODEOWNERS (`ctp/ctp5`), erasure runbook and access tests (`ctp/ctp4`).

## 8. Exceptions and review
Only the Data Council grants an exception, in writing, for at most 90 days, with an owner and a fix date. This policy is reviewed every 12 months or after any critical incident.
