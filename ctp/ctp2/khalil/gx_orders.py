"""CTP 2 - Exercise 3 (completed): expectation suite for ShopFast orders (GX Core 1.x), 12 expectations.
Run from 02_CTP2/submission:  python gx_orders.py
Data Docs: gx/uncommitted/data_docs/local_site/index.html
Each expectation is a business rule: the comment says WHY and its severity if it fails.
"""
import pandas as pd
import great_expectations as gx

KIT = "../../shopfast-kit/data/"
LAB_DATE = pd.Timestamp("2026-11-25")   # day of CTP 2 = "today" for the future-date rule

orders = pd.read_csv(KIT + "orders.csv", dtype=str)
customers = pd.read_csv(KIT + "customers.csv", dtype=str)
orders["total_amount_eur"] = pd.to_numeric(orders["total_amount_eur"], errors="coerce")
orders["order_date_dt"] = pd.to_datetime(orders["order_date"], format="%Y-%m-%d", errors="coerce")  # typed copy

context = gx.get_context(mode="file")                       # creates ./gx/ (config + Data Docs)
source = context.data_sources.add_or_update_pandas("shopfast")
asset = source.add_dataframe_asset(name="orders")
batch_def = asset.add_batch_definition_whole_dataframe("all_orders")

suite = context.suites.add_or_update(gx.ExpectationSuite(name="orders_suite"))
E = gx.expectations
for e in [
    # volume: a half-empty file must not load silently (critical)
    E.ExpectTableRowCountToBeBetween(min_value=1000, max_value=100000),
    # primary key (critical: a duplicate order is counted twice in revenue)
    E.ExpectColumnValuesToNotBeNull(column="order_id"),
    E.ExpectColumnValuesToBeUnique(column="order_id"),
    # TODO 1 - every order belongs to someone (high)
    E.ExpectColumnValuesToNotBeNull(column="customer_id"),
    # TODO 2 - foreign key: the customer exists (high -> quarantine orphan orders, don't invent a customer)
    E.ExpectColumnValuesToBeInSet(column="customer_id", value_set=set(customers["customer_id"].dropna())),
    # TODO 3 - order date filled and ISO (high: revenue per month needs a date)
    E.ExpectColumnValuesToNotBeNull(column="order_date"),
    E.ExpectColumnValuesToMatchRegex(column="order_date", regex=r"^\d{4}-\d{2}-\d{2}$"),
    # TODO 4 - no order in the future (high: future-dated revenue in the board report)
    E.ExpectColumnValuesToBeBetween(column="order_date_dt", min_value=pd.Timestamp("2020-01-01"),
                                    max_value=LAB_DATE),
    # TODO 5 - status life cycle agreed with the Owner (medium: fix spelling in transform)
    E.ExpectColumnValuesToBeInSet(column="status",
                                  value_set=["pending", "shipped", "delivered", "cancelled", "returned"]),
    # TODO 6 - allowed values, chosen after looking at the data (value_counts)
    E.ExpectColumnValuesToBeInSet(column="channel", value_set=["web", "mobile_app", "marketplace"]),
    E.ExpectColumnValuesToBeInSet(column="shipping_country", value_set=["FR", "BE", "DE", "ES"]),
    # TODO 7 - amount strictly positive and below a sensible maximum (critical: money)
    #          history max is 1,400.79 EUR; 5,000 leaves room for a big basket, catches x100 errors
    E.ExpectColumnValuesToBeBetween(column="total_amount_eur", min_value=0.01, max_value=5000),
]:
    suite.add_expectation(e)
suite.save()

vd = context.validation_definitions.add_or_update(
    gx.ValidationDefinition(name="orders_validation", data=batch_def, suite=suite))
checkpoint = context.checkpoints.add_or_update(
    gx.Checkpoint(name="orders_checkpoint", validation_definitions=[vd],
                  actions=[gx.checkpoint.UpdateDataDocsAction(name="docs")]))
result = checkpoint.run(batch_parameters={"dataframe": orders})

print(f"\nExpectations: {len(suite.expectations)} | suite passed: {result.success}\n")

# Ex 3 step 6: every FAILING expectation goes into the scorecard with severity + action
ACTIONS = {  # (expectation, column) -> (dimension, rule, severity, action / who)
    ("expect_column_values_to_be_unique", "order_id"):
        ("Uniqueness", "order_id is unique", "critical", "Stop the load; Custodian dedupes at ingestion, Owner informed"),
    ("expect_column_values_to_be_in_set", "customer_id"):
        ("Validity", "Order's customer exists (foreign key)", "high", "Load but quarantine orphan orders; Steward checks the source next morning"),
    ("expect_column_values_to_not_be_null", "order_date"):
        ("Completeness", "Order date is filled", "high", "Quarantine; Owner fixes the order export"),
    ("expect_column_values_to_be_between", "order_date_dt"):
        ("Accuracy", "No order dated in the future", "high", "Quarantine; Steward asks the source team (clock or typo)"),
    ("expect_column_values_to_be_in_set", "status"):
        ("Validity", "Status is one of the 5 agreed values", "medium", "Load; Custodian normalises case/spelling in transform, weekly report"),
    ("expect_column_values_to_be_between", "total_amount_eur"):
        ("Accuracy", "Order amount is > 0 and < 5,000 EUR", "critical", "Stop the load (money); Custodian on call + Owner"),
}
rows = []
for run in result.run_results.values():
    for r in run.results:
        cfg = r.expectation_config
        col = cfg.kwargs.get("column", "(table)")
        unexpected = r.result.get("unexpected_count", "")
        print(f"{'PASS' if r.success else 'FAIL'}  {cfg.type:<42} {col:<18} unexpected={unexpected}")
        if not r.success and (cfg.type, col) in ACTIONS:
            dim, rule, sev, action = ACTIONS[(cfg.type, col)]
            rows.append({"dimension": dim, "rule_in_plain_words": f"[orders] {rule}", "column": f"orders.{col}",
                         "how_you_measured_it": f"GX {cfg.type}", "failing_rows": unexpected,
                         "total_rows": len(orders), "score_pct": round(100 * (1 - unexpected / len(orders)), 1),
                         "severity_high_medium_low": sev, "who_should_fix_owner_steward_custodian": action})

card = pd.read_csv("quality_scorecard.csv")                          # produced by profile_customers.py
card = card[~card["rule_in_plain_words"].str.startswith("[orders]")]  # re-runnable
pd.concat([card, pd.DataFrame(rows)]).to_csv("quality_scorecard.csv", index=False)
print(f"\n{len(rows)} failing order rules added to quality_scorecard.csv")
