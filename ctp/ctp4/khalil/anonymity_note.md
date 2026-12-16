# When is an export anonymous enough to leave ShopFast? (Ex 3)

Measured: plain SHA-256 of the email is reversed for 604 rows with the 600 leaked marketing emails; HMAC with a secret key: 0. Postal code + birth year + tier: 1,079 of 1,185 customers are unique (91%). Country + decade + tier with groups < 5 suppressed: every row has at least 4 look-alikes, 160 rows (13.5%) lost.

1. **A hash is pseudonymisation, not anonymisation.** Plain SHA-256 is reversed by anyone with a list of emails; an HMAC stops outsiders, but whoever holds the key can re-link, so the data stays personal data and GDPR still applies.
2. **Quasi-identifiers must be generalised until no group is small.** Postal code + birth year + tier singles out 91% of customers; only country + decade + tier with groups under 5 suppressed gives k ≥ 5, at the cost of 13.5% of rows.
3. **An export may leave ShopFast only as aggregates with k ≥ 5 (better 10, the statistics-office rule)**, no direct or pseudonymous identifiers, small counts suppressed, and only after checking it cannot be joined with another release to break k.
