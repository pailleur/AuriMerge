"""Load checked outputs into a local DuckDB database."""

import csv
from pathlib import Path

import duckdb
import pandas as pd


ORDER_FIELDS = [
    "order_id", "customer_id", "order_date", "status", "channel",
    "shipping_country", "total_amount_eur", "source_record", "master_id", "link_status",
]


def read_table(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        fields = reader.fieldnames or []
        rows = list(reader)
    if not fields or len(fields) != len(set(fields)):
        raise ValueError("An output CSV has missing or repeated headers.")
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("An output CSV row has the wrong number of values.")
    return pd.DataFrame(rows, columns=fields)


def validate_tables(master, crosswalk, orders):
    if "master_id" not in master.columns:
        raise ValueError("customer_master.csv needs master_id.")
    if set(crosswalk.columns) != {"old_id", "master_id"}:
        raise ValueError("crosswalk.csv needs only old_id and master_id.")
    if set(orders.columns) != set(ORDER_FIELDS):
        raise ValueError("orders_resolved.csv does not match the order schema.")
    for frame, key in ((master, "master_id"), (crosswalk, "old_id")):
        if not frame[key].is_unique or frame[key].str.strip().eq("").any():
            raise ValueError("Master and crosswalk keys must be unique and nonblank.")
    if set(crosswalk.master_id) != set(master.master_id):
        raise ValueError("The crosswalk must refer to every master and no missing master.")
    expected_records = [str(number) for number in range(1, len(orders) + 1)]
    if orders.source_record.tolist() != expected_records:
        raise ValueError("Order source records must keep their original sequence.")
    mapping = dict(zip(crosswalk.old_id, crosswalk.master_id))
    expected_ids = orders.customer_id.map(mapping).fillna("")
    expected_status = expected_ids.map(lambda value: "matched" if value else "unmatched")
    if not orders.master_id.eq(expected_ids).all() or not orders.link_status.eq(expected_status).all():
        raise ValueError("Order links must agree with the crosswalk.")


def load_database(root):
    root = Path(root)
    output = root / "data/output"
    frames = {
        name: read_table(output / f"{name}.csv")
        for name in ("customer_master", "crosswalk", "orders_resolved")
    }
    validate_tables(frames["customer_master"], frames["crosswalk"], frames["orders_resolved"])
    database = output / "aurimerge.duckdb"
    with duckdb.connect(str(database)) as connection:
        connection.execute("BEGIN TRANSACTION")
        try:
            for name, frame in frames.items():
                # All CSV values stay text, including leading zeros and blanks.
                connection.register("incoming", frame)
                columns = ", ".join(
                    'CAST("' + field.replace('"', '""') + '" AS VARCHAR) AS "'
                    + field.replace('"', '""') + '"' for field in frame.columns
                )
                connection.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT {columns} FROM incoming")
                connection.unregister("incoming")
            connection.execute("CREATE UNIQUE INDEX master_key ON customer_master(master_id)")
            connection.execute("CREATE UNIQUE INDEX old_key ON crosswalk(old_id)")
            connection.execute("CREATE UNIQUE INDEX order_row_key ON orders_resolved(source_record)")
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
    return {name: len(frame) for name, frame in frames.items()}


def main():
    try:
        summary = load_database(Path(__file__).resolve().parents[1])
    except Exception as error:
        raise SystemExit(
            f"Database load failed ({type(error).__name__}). Run the master build and check its outputs."
        ) from None
    print(f"Loaded {summary['customer_master']} masters and {summary['orders_resolved']} order rows.")


if __name__ == "__main__":
    main()
