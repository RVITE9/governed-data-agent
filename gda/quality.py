"""Run the quality rules in config/quality_checks.yml and keep the history."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import duckdb
import yaml

CONFIG = Path(__file__).resolve().parent.parent / "config" / "quality_checks.yml"


def _count(con: duckdb.DuckDBPyConnection, sql: str) -> int:
    return int(con.execute(sql).fetchone()[0] or 0)


def _evaluate(con: duckdb.DuckDBPyConnection, check: dict) -> tuple[bool, str]:
    kind = check["type"]
    table = check.get("table")

    if kind == "unique":
        col = check["column"]
        dupes = _count(con, f"SELECT COUNT(*) - COUNT(DISTINCT {col}) FROM {table}")
        return dupes == 0, f"{dupes} duplicated values"

    if kind == "not_null":
        cond = " OR ".join(f"{c} IS NULL" for c in check["columns"])
        bad = _count(con, f"SELECT COUNT(*) FROM {table} WHERE {cond}")
        return bad == 0, f"{bad} rows with null keys"

    if kind == "relationship":
        ref_table, ref_col = check["references"].rsplit(".", 1)
        col = check["column"]
        orphans = _count(
            con,
            f"SELECT COUNT(*) FROM {table} t LEFT JOIN {ref_table} r ON t.{col} = r.{ref_col} "
            f"WHERE r.{ref_col} IS NULL",
        )
        return orphans == 0, f"{orphans} rows without a match in {check['references']}"

    if kind == "expression":
        bad = _count(con, f"SELECT COUNT(*) FROM {table} WHERE NOT ({check['condition']})")
        return bad == 0, f"{bad} rows break '{check['condition']}'"

    if kind == "accepted_values":
        values = ", ".join("'" + v.replace("'", "''") + "'" for v in check["values"])
        bad = _count(con, f"SELECT COUNT(*) FROM {table} WHERE {check['column']} NOT IN ({values})")
        return bad == 0, f"{bad} rows with values outside the accepted list"

    if kind == "reconciliation":
        left = float(con.execute(check["left"]).fetchone()[0] or 0)
        right = float(con.execute(check["right"]).fetchone()[0] or 0)
        diff = abs(left - right)
        return diff <= float(check.get("tolerance", 0)), f"silver {left:,.2f} vs gold {right:,.2f} (diff {diff:,.2f})"

    if kind == "threshold":
        value = float(con.execute(check["sql"]).fetchone()[0] or 0)
        return value <= float(check["max"]), f"{value:.2f} (max {check['max']})"

    raise ValueError(f"Unknown check type: {kind}")


def run(con: duckdb.DuckDBPyConnection, config: Path = CONFIG) -> dict:
    checks = yaml.safe_load(config.read_text(encoding="utf-8"))["checks"]
    run_at = datetime.now(timezone.utc).replace(microsecond=0)

    results = []
    for check in checks:
        passed, detail = _evaluate(con, check)
        results.append({
            "name": check["name"],
            "severity": check["severity"],
            "passed": passed,
            "detail": detail,
        })

    con.execute("""
        CREATE TABLE IF NOT EXISTS audit.dq_results (
            run_at TIMESTAMP, name VARCHAR, severity VARCHAR, passed BOOLEAN, detail VARCHAR
        )
    """)
    con.executemany(
        "INSERT INTO audit.dq_results VALUES (?, ?, ?, ?, ?)",
        [(run_at, r["name"], r["severity"], r["passed"], r["detail"]) for r in results],
    )

    failed_errors = [r for r in results if not r["passed"] and r["severity"] == "error"]
    return {
        "run_at": run_at.isoformat(),
        "checks": results,
        "passed": sum(r["passed"] for r in results),
        "failed": sum(not r["passed"] for r in results),
        "certified": not failed_errors,
    }


def latest_status(con: duckdb.DuckDBPyConnection) -> dict:
    """Certification status of the most recent run, for the agent to report."""
    row = con.execute("SELECT MAX(run_at) FROM audit.dq_results").fetchone()
    if not row or row[0] is None:
        return {"run_at": None, "certified": False, "failed": ["no quality run found"]}
    failed = [
        r[0] for r in con.execute(
            "SELECT name FROM audit.dq_results WHERE run_at = ? AND severity = 'error' AND NOT passed",
            [row[0]],
        ).fetchall()
    ]
    return {"run_at": row[0].isoformat(), "certified": not failed, "failed": failed}
