# CTP 5 — Data contracts, policies & metrics (Khalil HAOUARI)

| # | Required | File(s) | Result |
|---|---|---|---|
| 1 | `payments.yaml` — lint valid, history passes, batch_2 fails | `payments.yaml`, `lint_output.txt`, `test_history_output.txt`, `test_batch_2_output.txt` | lint valid (ODCS v3.2.0) · history: 22/22 checks pass · batch_2: **invalid** — 587 payments above 2,000 EUR, average 18,922 EUR instead of 50–500 |
| 2 | Reply to the payments team: how to ship cents safely (5 lines) | `reply_to_payments_team.md` (+ `payments_v1_1_0_amount_cents.yaml`, `breaking_change_output.txt`, `breaking_check_v1_1_0_amount_cents.txt`) | migration plan: v1.1.0 (15 Dec 2026) optional `amount_cents` → migration by 31 Jan 2027 → v1.2.0 deprecation (1 Feb 2027) → v2.0.0 removal (1 Mar 2027) |
| 3 | `data_quality_policy.md` — one page | `data_quality_policy.md` | purpose from the cents incident, gold scope, 5 principles, 4 standards with thresholds, RACI, severity table, procedures, exceptions |
| 4 | `governance_kpis.csv` — 7 KPIs with target, owner, RAG, one action per RED KPI | `governance_kpis.csv` (computed by `compute_kpis.py` from `governance_metrics_snapshots.csv`) | 3 GREEN, 2 AMBER, 2 RED (timeliness 80%, access review 75%), each RED with an action, owner and date; 6-week trend per KPI |
| 5 | `maturity_assessment.csv` — 18 Nov vs 2 Dec, with evidence | `maturity_assessment.csv` | level 1 → 3 on all 7 dimensions, each with the file that proves it and why it is not level 4 yet |

## How to rerun (from the `05_CTP5` folder, venv active)
```
datacontract lint submission/payments.yaml
datacontract test --server history submission/payments.yaml      -> valid
datacontract test --server batch_2 submission/payments.yaml      -> invalid (cents caught)
datacontract breaking submission/payments.yaml payments_contract_v2_PROPOSED.yaml   -> 1 Error, exit 1
cd submission && python compute_kpis.py
```
(The `servers` paths in the contract are the starter's, relative to the `05_CTP5` folder.)

## Key points
- Tests **detect**, lineage **explains**, contracts **prevent**: the cents batch is rejected by the producer's own contract before any consumer sees it.
- The proposed v2 renames `amount` (breaking) but calls itself 1.1.0 — a breaking change must be a major version, 2.0.0.
- KPIs are trends, not single numbers: timeliness was 100% for two weeks, then a late load in W48 made it RED.
