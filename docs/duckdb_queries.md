# Ad-hoc DuckDB queries

Copy-paste any command below from the repository root (`AuriMerge`) to query `data/output/aurimerge.duckdb` directly and print the results.

## Before you run

Build the local DuckDB file first if it does not exist yet:

```powershell
.\.venv\Scripts\python.exe src/pipeline.py
```

Notes:
- Commands below use Windows `.venv` (`.\.venv\Scripts\python.exe`). On macOS/Linux, replace that with `.venv/bin/python`.
- `aurimerge.duckdb` contains three `VARCHAR` tables: `customer_master`, `crosswalk`, and `orders_resolved`.
- Numeric columns are stored as text to preserve leading zeros, so queries cast numbers (`CAST`, `TRY_CAST`) when sorting or summing.
- Following the project privacy rule, these queries inspect IDs, counts, and order totals without printing personal names, emails, or phone numbers.

---

## 1. Run the saved project query (`sql/orders_by_master.sql`)

Counts order rows for every master (including zero-order masters, first 10 rows):

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute(open('sql/orders_by_master.sql').read()).df().head(10).to_string(index=False))"
```

---

## 2. Golden record breakdown by `review_status`

Shows how the 1,180 master records were formed (`single`, `auto_merged`, `held_separate`, etc.):

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT review_status, COUNT(*) AS masters FROM customer_master GROUP BY review_status ORDER BY masters DESC').df().to_string(index=False))"
```

---

## 3. Inspect merged golden records (`record_count > 1`)

Lists merged groups with their consolidated `source_customer_ids` (first 10 rows):

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT master_id, source_customer_ids, record_count, review_status FROM customer_master WHERE CAST(record_count AS INT) > 1 ORDER BY master_id LIMIT 10').df().to_string(index=False))"
```

---

## 4. Verify the Camille Rousseau merge (`10423` & `11233`)

Confirms both source IDs resolve to one `master_id` with 9 combined orders:

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT c.old_id, m.master_id, m.record_count, m.review_status, COUNT(o.source_record) AS order_count FROM crosswalk c JOIN customer_master m ON m.master_id = c.master_id LEFT JOIN orders_resolved o ON o.master_id = m.master_id WHERE c.old_id IN (?, ?) GROUP BY c.old_id, m.master_id, m.record_count, m.review_status ORDER BY c.old_id', ['10423', '11233']).df().to_string(index=False))"
```

---

## 5. Verify the 3 homonym pairs stayed separate

Confirms all 6 accounts (`10232/10515`, `10695/10815`, `10703/11127`) have distinct `master_id`s and `held_separate` status:

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT c.old_id, m.master_id, m.review_status FROM crosswalk c JOIN customer_master m ON m.master_id = c.master_id WHERE c.old_id IN (?, ?, ?, ?, ?, ?) ORDER BY c.old_id', ['10232', '10515', '10695', '10815', '10703', '11127']).df().to_string(index=False))"
```

---

## 6. Top 10 golden records by total spend (EUR)

Joins `customer_master` and `orders_resolved` to compute consolidated customer spend:

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT m.master_id, m.loyalty_tier, ROUND(SUM(TRY_CAST(o.total_amount_eur AS DOUBLE)), 2) AS total_spent_eur, COUNT(o.source_record) AS order_count FROM customer_master m JOIN orders_resolved o ON o.master_id = m.master_id GROUP BY m.master_id, m.loyalty_tier ORDER BY total_spent_eur DESC LIMIT 10').df().to_string(index=False))"
```

---

## 7. Count golden records with zero orders

Checks how many masters have no matching rows in `orders_resolved`:

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT COUNT(*) AS zero_order_masters FROM customer_master m LEFT JOIN orders_resolved o ON o.master_id = m.master_id WHERE o.source_record IS NULL').df().to_string(index=False))"
```

---

## 8. List all 14 unmatched orders

Shows orders whose `customer_id` is missing from the cleaned customer table:

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT order_id, customer_id, order_date, total_amount_eur, source_record FROM orders_resolved WHERE link_status = ? ORDER BY CAST(source_record AS INT)', ['unmatched']).df().to_string(index=False))"
```

---

## 9. Find repeated `order_id`s preserved from raw orders

Lists the 7 `order_id` values that appear twice across the 5,207 preserved order rows:

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT order_id, COUNT(*) AS row_count FROM orders_resolved GROUP BY order_id HAVING COUNT(*) > 1 ORDER BY order_id').df().to_string(index=False))"
```

---

## 10. Orders by `channel` and `status`

Summarizes order counts and revenue per channel/status (also showing uncleaned raw casing/spacing preserved in orders):

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT channel, status, COUNT(*) AS orders, ROUND(SUM(TRY_CAST(total_amount_eur AS DOUBLE)), 2) AS revenue_eur FROM orders_resolved GROUP BY channel, status ORDER BY channel, orders DESC').df().to_string(index=False))"
```

---

## 11. GDPR marketing consent breakdown (`false_wins`)

Counts consolidated consent values across all golden records:

```bat
.\.venv\Scripts\python.exe -c "import duckdb; print(duckdb.connect('data/output/aurimerge.duckdb', read_only=True).execute('SELECT marketing_consent, COUNT(*) AS masters FROM customer_master GROUP BY marketing_consent ORDER BY masters DESC').df().to_string(index=False))"
```
