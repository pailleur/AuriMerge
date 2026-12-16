# ShopFast — Data Retention Policy (draft)

**Version:** 0.1 · **Owner:** Chief Data Officer · **Approved by DPO on:** ______ (pending Data Council) · **Review:** every 12 months

## 1. Purpose and scope
ShopFast today keeps everything forever. GDPR art. 5.1.e (**storage limitation**) says personal data may be kept only as long as its purpose needs it. This policy sets, for each data category, how long we keep it, from which event, why, and what happens at the end.
Scope: every system holding ShopFast customer data — PostgreSQL (`raw`, `analytics`), the dbt DuckDB file, CSV extracts and exports, OpenRefine projects, backups and logs.

## 2. Retention schedule
| Data category | Example tables | Retention period | Starts from | Legal or business reason | Action at the end (delete / anonymise / archive) |
|---|---|---|---|---|---|
| Customer account | raw.customers, analytics.customers | **3 years** | last purchase or last contact (whichever is later) | Business: relationship with an active customer; CNIL guidance for customer data = 3 years after the end of the relationship | **Anonymise** (tombstone id kept while accounting records exist) |
| Orders & invoices | raw.orders, raw.order_items, raw.payments | **10 years** | end of the financial year of the order | Legal obligation: Code de commerce art. L123-22 (accounting records) | **Delete**; card_last4 removed after 13 months (card dispute window) |
| Support tickets | raw.support_tickets | **3 years** | ticket closed | Business: follow-up of complaints and returns; limitation period for consumer claims | **Delete**; any copy used for analytics is redacted with Presidio from day 1 |
| Marketing lists | raw.marketing_campaign_export, v_marketing_audience | **Until consent is withdrawn**, at most **3 years** after the last contact | consent date / last contact | Consent (art. 6.1.a); CNIL guidance for prospect data = 3 years | **Delete** the export after each campaign (30 days); opposition list kept as keyed hash |
| Analytics aggregates | marts (fct_orders, dim_customers), dashboards | **5 years** | creation | Business trends | **Anonymise**: only aggregates with groups ≥ 10 (k-anonymity) are kept beyond 3 years |
| Logs & backups | pipeline logs, Postgres backups, governance.erasure_log | Backups **35 days**; pipeline logs **12 months**; erasure log **5 years** | creation | Recovery; security investigations; proof of GDPR compliance (accountability, art. 5.2) | **Delete** on expiry; a restored backup must re-apply all erasures (governance.erasure_log) before use |

## 3. Legal hold
A legal hold **suspends** a scheduled deletion when ShopFast must preserve data: a dispute or lawsuit with the customer, a tax or accounting audit, or a request from the police or a court.
- **Who decides:** the DPO, on a written request from Legal or Finance. Nobody else can stop a purge.
- **How it is recorded:** one row in `governance.legal_hold` (hold id, scope = customer ids or tables, reason, decided_by, start date, review date). No personal data in the reason.
- **Effect:** the purge job skips every row in an active hold and logs "skipped: legal hold <id>".
- **End:** reviewed every 6 months; when lifted, the normal schedule applies again and the skipped rows are purged at the next run.

## 4. Roles (RACI)
| Activity | Data Owner | DPO | Steward | Custodian | Data Council |
|---|---|---|---|---|---|
| Define the retention periods | R | C | C | I | **A** |
| Approve the policy | C | R | I | I | **A** |
| Map tables/columns to retention categories | I | C | **A**/R | C | I |
| Run the purge job (dry-run, then execute) | I | I | I | **A**/R | – |
| Place / lift a legal hold | C | **A**/R | I | I | I |
| Check the evidence log every quarter | I | **A**/R | C | C | I |

## 5. Evidence
Every purge run writes, without personal data: run id, date, mode (dry-run / execute), table, retention category, rows anonymised or deleted, rows skipped for a legal hold, executed_by — the same pattern as `governance.erasure_log` (CTP 4, Ex 4). The dry-run report is approved by the Steward before the execute run; the DPO reviews the log every quarter and keeps it 5 years for an auditor.
