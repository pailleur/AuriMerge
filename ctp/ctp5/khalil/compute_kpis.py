"""CTP 5 - Exercise 4: compute ShopFast's 7 governance KPIs from governance_metrics_snapshots.csv.
Run from 05_CTP5/submission:  python compute_kpis.py   -> governance_kpis.csv
RAG rule (slide): GREEN >= target, AMBER within 10 points below the target, RED more than 10 points below.
"""
import pandas as pd

snap = pd.read_csv("../governance_metrics_snapshots.csv").set_index("week")

# kpi, plain definition, formula (numerator / denominator columns), target %, owner who acts when red, action if red
KPIS = [
    ("Ownership coverage", "% of models with a named owner",
     "models_with_owner", "models_total", 95, "CDO", ""),
    ("Documentation coverage", "% of columns with a business description",
     "columns_documented", "columns_total", 90, "Data Steward (Karim Benali)", ""),
    ("PII protection", "% of personal-data columns masked for analysts",
     "pii_columns_masked_for_analysts", "pii_columns_total", 100, "DPO", ""),
    ("Quality test pass rate", "% of automated quality tests passing on the last run",
     "quality_tests_passing", "quality_tests_total", 95, "Data Steward (Karim Benali)", ""),
    ("Timeliness", "% of gold daily loads delivered before 06:00",
     "gold_loads_on_time", "gold_loads_total", 95, "Data Custodian (platform team)",
     "Custodian adds a freshness alert on each gold load and the 06:00 SLA in the payments/orders contracts; "
     "root cause of the late load in W48 reported to the CDO - by 15 Dec 2026"),
    ("Access review", "% of open access grants reviewed in the last 90 days",
     "access_grants_reviewed_last_90d", "open_access_grants", 100, "Data Owners (Sales, Finance)",
     "Owners review the 2 unreviewed grants and revoke unused ones; Custodian schedules a quarterly review "
     "script that expires grants older than 90 days without review - by 9 Dec 2026"),
    ("DSAR on time", "% of data-subject requests closed within 30 days",
     "dsar_closed_within_30d", "dsar_received", 100, "DPO", ""),
]


def pct(week, num, den):
    d = snap.loc[week, den]
    return None if d == 0 else round(100 * snap.loc[week, num] / d, 1)


def rag(value, target):
    if value is None:
        return "n/a"
    if value >= target:
        return "GREEN"
    return "AMBER" if value >= target - 10 else "RED"


rows = []
for kpi, definition, num, den, target, owner, action in KPIS:
    w43, w48 = pct("2026-W43", num, den), pct("2026-W48", num, den)
    trend = " -> ".join("n/a" if pct(w, num, den) is None else f"{pct(w, num, den):g}" for w in snap.index)
    status = rag(w48, target)
    rows.append({
        "kpi": kpi, "definition_plain_words": definition,
        "formula_from_snapshots": f"{num} / {den}", "target": f"{target}%",
        "owner_who_acts_when_red": owner,
        "value_W43": f"{w43:g}% ({snap.loc['2026-W43', num]}/{snap.loc['2026-W43', den]})",
        "value_W48": f"{w48:g}% ({snap.loc['2026-W48', num]}/{snap.loc['2026-W48', den]})",
        "status_RAG": status,
        "trend_W43_to_W48_pct": trend,
        "action_if_red": action if status == "RED" else "",
    })
    assert status != "RED" or action, f"RED KPI without an action: {kpi}"

out = pd.DataFrame(rows)
out.to_csv("governance_kpis.csv", index=False, encoding="utf-8")
print(out[["kpi", "target", "value_W43", "value_W48", "status_RAG"]].to_string(index=False))
