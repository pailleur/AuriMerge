# Master records and orders

`src/build_master.py` adapts the prototype's master builder to the new team rules.
It reads the clean file, reviewed pair decisions, raw orders, and
`governance/rules.yaml`. No decision file means no merges.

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

Approved pairs form groups. The whole group is checked for birth-date conflicts
and decisions to keep members separate. Master IDs use a hash of the smallest
source ID. The same group gives the same ID; adding a smaller ID changes it.

## Outputs in `data/output/`

| File | Purpose |
| --- | --- |
| `customer_master.csv` | One row per approved group or separate account |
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
