"""Semantic layer, access policies and the query compiler.

The model never writes SQL. It proposes a query plan in terms of governed
metrics and dimensions; this module checks the plan against the catalog
and the caller's role, and only then turns it into SQL.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb
import yaml

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
MAX_ROWS = 50


class PlanError(ValueError):
    """The plan cannot be answered as asked. The message is shown to the user."""


@dataclass
class Catalog:
    source: str
    date_column: str
    metrics: dict
    dimensions: dict
    roles: dict
    dimension_values: dict = field(default_factory=dict)

    @classmethod
    def load(cls, con: duckdb.DuckDBPyConnection | None = None, config_dir: Path = CONFIG_DIR) -> "Catalog":
        layer = yaml.safe_load((config_dir / "semantic_layer.yml").read_text(encoding="utf-8"))
        roles = yaml.safe_load((config_dir / "access_policies.yml").read_text(encoding="utf-8"))["roles"]
        catalog = cls(
            source=layer["source"].strip(),
            date_column=layer["date_column"],
            metrics=layer["metrics"],
            dimensions=layer["dimensions"],
            roles=roles,
        )
        if con is not None:
            catalog.dimension_values = {
                name: [str(r[0]) for r in con.execute(
                    f"SELECT DISTINCT {dim['sql']} FROM {catalog.source} ORDER BY 1"
                ).fetchall()]
                for name, dim in catalog.dimensions.items()
            }
        return catalog

    def date_range(self, con: duckdb.DuckDBPyConnection) -> tuple[date, date]:
        return con.execute(f"SELECT MIN({self.date_column}), MAX({self.date_column}) FROM {self.source}").fetchone()


@dataclass
class CompiledQuery:
    sql: str
    params: list
    metrics: list[str]
    group_by: list[str]
    applied_filters: dict
    policy_filters: dict
    date_from: str | None
    date_to: str | None


def _match_values(catalog: Catalog, dimension: str, values: list[str]) -> list[str]:
    """Map the values in the plan to the exact values stored, ignoring case and accents."""
    known = catalog.dimension_values.get(dimension)
    if not known:
        return values

    def norm(text: str) -> str:
        import unicodedata
        text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
        return text.strip().lower()

    lookup = {norm(v): v for v in known}
    matched, unknown = [], []
    for value in values:
        hit = lookup.get(norm(value))
        (matched if hit else unknown).append(hit or value)
    if unknown:
        raise PlanError(
            f"I don't have {', '.join(repr(u) for u in unknown)} as a {dimension}. "
            f"Available values: {', '.join(known[:20])}."
        )
    return matched


def compile_plan(plan: dict, catalog: Catalog, role: str) -> CompiledQuery:
    if role not in catalog.roles:
        raise PlanError(f"Unknown role '{role}'.")
    policy = catalog.roles[role]

    metrics = plan.get("metrics") or []
    if not metrics:
        raise PlanError("The question does not map to any governed metric.")
    for m in metrics:
        if m not in catalog.metrics:
            raise PlanError(f"'{m}' is not a governed metric.")
        if m in policy.get("denied_metrics", []):
            raise PlanError(f"Your role ({role}) does not have access to {catalog.metrics[m]['label'].lower()}.")

    group_by = plan.get("group_by") or []
    for d in group_by:
        if d not in catalog.dimensions:
            raise PlanError(f"'{d}' is not a governed dimension.")

    where, params = [], []
    applied: dict[str, list[str]] = {}
    for f in plan.get("filters") or []:
        dim = f["dimension"]
        if dim not in catalog.dimensions:
            raise PlanError(f"'{dim}' is not a governed dimension.")
        values = _match_values(catalog, dim, f["values"])
        applied[dim] = values
        where.append(f"{catalog.dimensions[dim]['sql']} IN ({', '.join('?' for _ in values)})")
        params.extend(values)

    # Row-level security is added here, after the plan, and cannot be removed by it.
    policy_filters = policy.get("row_filters", {})
    for dim, allowed in policy_filters.items():
        if dim in applied and not set(applied[dim]) <= set(allowed):
            raise PlanError(f"Your role ({role}) can only see {dim} {', '.join(allowed)}.")
        where.append(f"{catalog.dimensions[dim]['sql']} IN ({', '.join('?' for _ in allowed)})")
        params.extend(allowed)

    date_from, date_to = plan.get("date_from"), plan.get("date_to")
    for label, value in (("start", date_from), ("end", date_to)):
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise PlanError(f"Invalid {label} date '{value}'.") from exc
    if date_from:
        where.append(f"{catalog.date_column} >= ?")
        params.append(date_from)
    if date_to:
        where.append(f"{catalog.date_column} <= ?")
        params.append(date_to)

    select = [f"{catalog.dimensions[d]['sql']} AS {d}" for d in group_by]
    select += [f"{catalog.metrics[m]['sql']} AS {m}" for m in metrics]

    sql = f"SELECT {', '.join(select)}\nFROM {catalog.source}"
    if where:
        sql += "\nWHERE " + "\n  AND ".join(where)
    if group_by:
        sql += "\nGROUP BY " + ", ".join(str(i + 1) for i in range(len(group_by)))

    order_metric = plan.get("order_by")
    if order_metric and order_metric in metrics:
        direction = "ASC" if plan.get("order_direction") == "asc" else "DESC"
        sql += f"\nORDER BY {order_metric} {direction}"
    elif group_by:
        sql += "\nORDER BY " + ", ".join(str(i + 1) for i in range(len(group_by)))

    limit = plan.get("limit") or MAX_ROWS
    sql += f"\nLIMIT {min(int(limit), MAX_ROWS)}"

    return CompiledQuery(sql, params, metrics, group_by, applied, policy_filters, date_from, date_to)
