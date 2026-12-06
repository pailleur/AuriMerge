# Reply to the payments team — how to ship cents safely

1. Your PR is blocked on purpose: renaming `amount` to `amount_cents` removes a field that Finance, `fct_orders` and the churn model read, so `datacontract breaking` reports an ERROR — and a breaking change must be version **2.0.0**, not the 1.1.0 written in your file.
2. **v1.1.0 — 15 Dec 2026:** add `amount_cents` as a NEW **optional** integer next to `amount` and fill both; a contract rule checks `amount_cents = amount × 100` (draft ready: `payments_v1_1_0_amount_cents.yaml`, non-breaking, exit code 0).
3. **Migration — by 31 Jan 2027:** consumers switch to `amount_cents` (Finance report, `fct_orders`, churn model), each owner confirms in the PR; nothing breaks meanwhile because `amount` stays filled.
4. **v1.2.0 — 1 Feb 2027:** `amount` is marked **deprecated** in the contract with its removal date, announced to every consumer listed in the contract (one-month deprecation period).
5. **v2.0.0 — 1 Mar 2027:** remove `amount` and make `amount_cents` required, merged only after approval by both CODEOWNERS (`@shopfast/payments-team` and `@shopfast/finance-data`) and a green CI (lint → test → breaking accepted as a major version).

## Evidence
- `breaking_change_output.txt`: v2 PROPOSED → `[ 1 Error ]` (`amount` removed), exit code 1 = blocked; v1.1 non-breaking → info only, exit code 0.
- `breaking_check_v1_1_0_amount_cents.txt`: our v1.1.0 → `[ 2 Info ]` (`amount_cents` added), exit code 0.
