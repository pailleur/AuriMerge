# Impact note — payments.amount switches from euros to cents

1. **What breaks** (`dbt ls --select source:shopfast_raw.payments+`): `stg_payments` → `fct_orders` (refunded_eur, net_revenue_eur) → `dim_customers` (lifetime_net_revenue_eur), and the 3 exposures: **Sales dashboard**, **Finance monthly revenue report**, and — less obvious — the **churn-prediction model**, whose revenue feature would jump ×100 for every customer with a refund.
2. **Owners to warn before the change:** Paul Girard (Head of Finance, owner of payments and of the Finance report), Sara Martin (Head of Sales, owner of fct_orders / dim_customers and the Sales dashboard), the Data Science team (churn model), and Karim Benali (Steward).
3. **Tests to add:** on `stg_payments.amount` a range test (0 < amount ≤ 2,000 EUR) and a mean test (50–500 EUR) — the CTP 2 rules that catch the cents batch — plus the unit written in the column description (done: "EUROS with 2 decimals - NOT cents").
4. **Who approves:** the consumers' owner, Paul Girard (Finance), with Sara Martin consulted; the change is a breaking change (major version) and cannot ship on the payments team's decision alone.
5. **Safe path:** add a new field `amount_cents` next to `amount`, let consumers migrate, then deprecate and remove `amount` on an agreed date — written in a data contract checked in CI (CTP 5).
