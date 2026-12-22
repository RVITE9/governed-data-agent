"""Build the lakehouse: bronze -> silver -> gold, then run the quality checks."""

from __future__ import annotations

from pathlib import Path

import duckdb

from gda import quality
from gda.generate import generate

ROOT = Path(__file__).resolve().parent.parent
BRONZE_DIR = ROOT / "data" / "bronze"
DB_PATH = ROOT / "data" / "warehouse.duckdb"


def build(db_path: Path = DB_PATH, regenerate: bool = False) -> dict:
    if regenerate or not (BRONZE_DIR / "order_lines.csv").exists():
        generate(BRONZE_DIR)

    con = duckdb.connect(str(db_path))
    for schema in ("bronze", "silver", "gold", "audit"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    # Bronze is loaded as-is, everything as text, so nothing is lost on the way in.
    for table in ("customers", "products", "order_lines"):
        con.execute(
            f"CREATE OR REPLACE TABLE bronze.{table} AS "
            f"SELECT * FROM read_csv(?, header = true, all_varchar = true)",
            [str(BRONZE_DIR / f"{table}.csv")],
        )

    for layer in ("silver", "gold"):
        con.execute((ROOT / "sql" / f"{layer}.sql").read_text(encoding="utf-8"))

    summary = quality.run(con)
    con.close()
    return summary


if __name__ == "__main__":
    result = build()
    print(f"Quality checks: {result['passed']} passed, {result['failed']} failed "
          f"(certified: {result['certified']})")
    for check in result["checks"]:
        mark = "ok  " if check["passed"] else "FAIL"
        print(f"  {mark} [{check['severity']}] {check['name']}: {check['detail']}")
