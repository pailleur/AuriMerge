{% docs gross_revenue %}
**Gross revenue (EUR)** — total amount paid by the customer for an order, VAT included, shipping included, before refunds.
Owner: Head of Sales · Steward: Karim Benali · Status: approved (2026-11-10)
{% enddocs %}

{% docs net_revenue %}
**Net revenue (EUR)** — what ShopFast really earns on an order: amount paid minus refunds, **excluding VAT**, shipping fees included.
Formula: `(gross_revenue_eur − refunded_eur) / 1.20` · Example: €120 paid, no refund → **€100**; €120 paid, €24 refunded → (120 − 24) / 1.20 = **€80**.
Owner: Paul Girard (Head of Finance) · Steward: Karim Benali · Status: approved (2026-11-25).
Open issue: 1.20 is the French VAT rate; orders shipped to BE (21%), DE (19%) and ES (21%) need their own rate (34% of orders).
Sales' "net revenue incl. VAT" is **not** this term: it is `gross_revenue` minus refunds.
{% enddocs %}

{% docs active_customer %}
**Active customer** — a customer account with at least one **non-cancelled** order in the **last 12 months** (rolling, counted back from the reporting date).
Rule: `max(order_date where status <> 'cancelled') >= reporting_date − 12 months` · Example: on 2026-11-25, an account whose last non-cancelled order is 2026-03-02 is active; an account whose only recent order was cancelled is not.
Owner: Sara Martin (Head of Sales, owner of the Customer domain), Finance consulted · Steward: Karim Benali · Status: approved (2026-11-25).
Used for the board report and the annual accounts (years must be comparable). Sales' 6-month view is the separate term **recently active customer**.
{% enddocs %}

{% docs recently_active_customer %}
**Recently active customer** — same rule as *active customer* but over the **last 6 months**. Used by the daily Sales dashboard and campaign targeting (matches the seasonal collections).
Owner: Sara Martin (Head of Sales) · Steward: Karim Benali · Status: approved (2026-11-25).
{% enddocs %}

{% docs churned_customer %}
**Churned customer** — a customer account that was active before (at least one non-cancelled order ever) but has **no non-cancelled order in the last 12 months**.
Rule: `lifetime non-cancelled orders >= 1 AND NOT active_customer` · Example: last non-cancelled order on 2025-06-10, reporting date 2026-11-25 → churned.
Owner: Sara Martin (Head of Sales) · Steward: Karim Benali · Status: approved (2026-11-25). Target of the churn-prediction model.
{% enddocs %}

{% docs customer %}
**Customer** — a ShopFast **account** identified by `customer_id`, created at signup. One real person may hold several accounts (about 60 people share an email); merging them into one person is the job of the golden-record (MDM) project, which adds a `master_id`.
Owner: Sara Martin (Head of Sales) · Steward: Karim Benali · Status: approved (2026-11-25).
{% enddocs %}

{% docs order %}
**Order** — one purchase placed by a customer account on the web shop, the mobile app or a marketplace, identified by `order_id` and counted **once** (duplicate rows removed). Its status follows pending → shipped → delivered, or cancelled / returned.
Owner: Sara Martin (Head of Sales) · Steward: Karim Benali · Status: approved (2026-11-25).
{% enddocs %}
