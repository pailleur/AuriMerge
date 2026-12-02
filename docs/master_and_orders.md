# Master records and orders

`src/build_master.py` adapts the prototype's master builder to the new team rules.
It reads the clean file, pair decisions, raw orders, and `governance/rules.yaml`.
Each build scores the current clean data again. Under policy version 2, a score
**above 0.99** allows an automatic merge without a reviewer or approver.
Saved score CSVs and old human merge metadata do not decide automatic merges.

A score of exactly 0.99 or below needs a valid manual `merge` decision: current
policy version and source fingerprint, a reason, Ayoub as reviewer, and Adam as
approver. Blank decision rows are skipped. Missing decisions do not block
automatic merges; other accounts stay separate.

## Field choices

- Names: display values from the account with the latest known signup date.
- Email and phone: latest nonblank value by signup date.
- Birth date: the only known date. Conflicting dates block a merge.
- Address, city, postal code, and country: keep one complete bundle together.
- Signup date: earliest known date.
- Marketing consent: any `false` wins. Use `true` only when all sources say `true`.
- Loyalty tier: highest of bronze, silver, gold, and platinum.

Ties use the smallest customer ID as text. Unknown signup dates sort last.
The address bundle is ranked by its number of nonblank fields. Unsupported rule
changes stop the run so the code cannot silently use an old rule.

Automatic and manually approved pairs form groups. Known birth-date conflicts
and explicit `keep_separate` or `unsure` decisions prevent joins, including
joins through other accounts. These holds apply even when their review metadata
is old or blank. Master IDs use a hash of the smallest
source ID. The same group gives the same ID; adding a smaller ID changes it.

`review_status` records how each group was built: `auto_merged` for automatic
joins, `merged` for manual joins, or `mixed_merge` for both. Separate accounts use
`single` or `held_separate`. Provenance and the build summary distinguish the
merge methods; automatic merges never claim human approval.

Tested on the ShopFast data with policy version 2: 53 automatic groups produced
1,180 masters and kept all 5,207 order rows, including 14 unmatched rows. The
nine-order example and all three separate homonym pairs passed the live checks.
The automatic result also passed with no decision file.

## Outputs in `data/output/`

| File | Purpose |
| --- | --- |
| `customer_master.csv` | One row per automatic or approved group, or separate account |
| `crosswalk.csv` | Each old customer ID mapped to one master ID |
| `orders_resolved.csv` | Every original order row plus its master link |
| `unmatched_orders.csv` | Orders whose customer ID is missing |
| `field_provenance.csv` | Source IDs and rule for each chosen field |
| `master_summary.json` | Counts from the last build |
| `aurimerge.duckdb` | Local tables for SQL and the demo |

Orders keep their original values, repeated IDs, and row order. `source_record`
numbers the original rows from 1. Missing customer references get a blank master
ID and `link_status=unmatched`. No replacement customer is invented.

`src/load_duckdb.py` loads the master, crosswalk, and orders as text. It checks
links before replacing the database tables. `sql/orders_by_master.sql` counts
order rows per master, including zero-order masters. Repeated order IDs count
as separate rows. Unmatched orders remain in the database with no master link.
