# Raw data

Copied unchanged from [Selim's AuriMerge prototype](https://github.com/Selim-Abouleila/AuriMerge/tree/9647619e8c68b89334b0919c25761f9d2cb740dc/data/raw).
The source is the synthetic ShopFast teaching dataset, exported from PostgreSQL.

| File | Rows | Columns |
| --- | ---: | ---: |
| `data/raw/customers.csv` | 1,241 | 13 |
| `data/raw/orders.csv` | 5,207 | 7 |

Both files are UTF-8 CSVs with headers. Read values as text to keep leading zeros.
Keep these files unchanged. Put cleaned data in `data/output/`.

There are 1,233 different customer IDs and eight exact repeated customer rows.
Khalil's standardisation removes those copies. There are 5,200 different order
IDs. Keep all 5,207 order rows, including repeats. Fourteen rows refer to missing
customer IDs; keep them as unmatched.

Logs show IDs and counts only. Do not print customer names or contact values.
