"""CTP 2 - Exercise 4 (completed): replay the 'cents' incident.
Run from 02_CTP2/submission:  python gx_payments.py
A naive suite (not null / unique / allowed values) PASSES on payments_batch_2.csv although every amount
is 100x too big. Only value-range and distribution expectations catch it.
Goal: history passes, the new batch fails.
"""
import pandas as pd
import great_expectations as gx

KIT = "../../shopfast-kit/data/"
files = {"payments (history)": KIT + "payments.csv", "payments_batch_2 (new)": "../payments_batch_2.csv"}

context = gx.get_context(mode="file")
source = context.data_sources.add_or_update_pandas("shopfast_payments")
asset = source.add_dataframe_asset(name="payments")
batch_def = asset.add_batch_definition_whole_dataframe("whole")
E = gx.expectations

naive = [E.ExpectColumnValuesToNotBeNull(column="payment_id"), E.ExpectColumnValuesToBeUnique(column="payment_id"),
         E.ExpectColumnValuesToNotBeNull(column="amount"), E.ExpectColumnValuesToBeInSet(column="currency", value_set=["EUR"]),
         E.ExpectColumnValuesToBeInSet(column="method", value_set=["card", "paypal", "apple_pay", "bank_transfer"])]

# History (payments.csv): min 13.70, median 184.31, mean 235.9, max 1,400.80 EUR.
# The thresholds come from the history + a business sense of a ShopFast basket, approved by the Owner.
smart = naive + [
    # 1. range per payment: a single payment above 2,000 EUR is not a ShopFast basket
    E.ExpectColumnValuesToBeBetween(column="amount", min_value=0.01, max_value=2000),
    # 2. distribution: the average payment stays in a normal band (catches a unit change even if
    #    only part of the rows switched to cents)
    E.ExpectColumnMeanToBeBetween(column="amount", min_value=50, max_value=500),
    # 3. distribution, robust to a few outliers
    E.ExpectColumnMedianToBeBetween(column="amount", min_value=50, max_value=500),
]


def run(name, expectations, df):
    suite = context.suites.add_or_update(gx.ExpectationSuite(name=name))
    for e in expectations:
        suite.add_expectation(e.copy() if hasattr(e, "copy") else e)
    suite.save()
    return batch_def.get_batch(batch_parameters={"dataframe": df}).validate(suite)


results = {}
for label, path in files.items():
    df = pd.read_csv(path, dtype=str)
    df["amount_txt"] = df["amount"]
    df["amount"] = pd.to_numeric(df["amount"])
    print(f"\n{label}: {len(df)} rows, mean {df['amount'].mean():.2f}, median {df['amount'].median():.2f}, "
          f"max {df['amount'].max():.2f}")
    for suite_name, exps in [("naive_payments", naive), ("smart_payments", smart)]:
        res = run(suite_name, exps, df)
        failed = [r.expectation_config.type for r in res.results if not r.success]
        results[(label, suite_name)] = res.success
        print(f"  {suite_name:<15} success={res.success}  failed={failed}")

ok = results[("payments (history)", "smart_payments")] and not results[("payments_batch_2 (new)", "smart_payments")]
print("\nGOAL (history passes, batch_2 fails):", "REACHED" if ok else "NOT REACHED")
