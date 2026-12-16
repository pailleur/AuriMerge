# CTP 2 — Data quality: measure, clean, test (Khalil)

Run from this folder with the course venv active (`..\..\shopfast-kit\.venv\Scripts\activate`).

| # | Required | File | Result |
|---|---|---|---|
| 1 | Quality scorecard, 8+ rules over 5+ dimensions, severity + who fixes | `quality_scorecard.csv` (made by `profile_customers.py`, failing order rules added by `gx_orders.py`) | 17 rules, all 6 dimensions |
| 2 | Clean CSV + replayable OpenRefine recipe | `customers_clean.csv`, `openrefine_customers_recipe.json` | 14 operations; 1,241 → 1,233 rows; 104 customers flagged `is_duplicate_email` (not deleted); **replayed on the original file in a fresh project → identical output** |
| 3 | Orders suite (12 expectations) + Data Docs screenshot | `gx_orders.py`, `gx_data_docs_orders_validation.png` | 12 expectations: 6 pass, 6 fail = 6 findings in the scorecard |
| 4 | Payments: history passes, batch_2 fails | `gx_payments.py`, `gx_payments_output.txt` | naive suite passes on the cents batch; smart suite: history passes, batch_2 fails 3 rules |
| 5 | One sentence | below | |

## Which governance guard was missing at ShopFast? (one sentence)
ShopFast had no **data contract** fixing the unit of `amount` (euros, 2 decimals) between the payments team and its consumers, and no **owner-approved value-range test** on that field, so a change that was valid for every naive check (not null, unique, allowed values) but 100× wrong reached the dashboards silently.

## Replay the OpenRefine recipe yourself
OpenRefine (`http://127.0.0.1:3333`) → Create project from `shopfast-kit/data/customers.csv` (untick *Parse cell text into numbers*) → **Undo / Redo** tab → **Apply…** → paste `openrefine_customers_recipe.json` → **Perform operations** → Export › CSV.

## Key findings
- **Uniqueness:** 8 copied customer rows; 120 rows share an email (people registered twice); 7 order_ids appear twice (14 rows) → critical, stop the load.
- **Consistency:** country written 18 ways (75% score), signup dates in 4 formats (76%).
- **Validity / accuracy on orders:** 14 orphan orders (quarantine), 9 badly spelled statuses (fix in transform), 6 amounts ≤ 0 and 5 future dates.
- **Timeliness:** the latest real order is 13 days old on the lab date → the daily load is stale.
- **Cents batch:** mean 18,923 € vs 236 € in history — only range / mean / median expectations see it.
