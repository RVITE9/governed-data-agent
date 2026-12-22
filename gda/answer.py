"""Run a compiled plan and present the result with its provenance."""

from __future__ import annotations

from dataclasses import dataclass

import duckdb

from gda import quality
from gda.semantic import Catalog, CompiledQuery


@dataclass
class Answer:
    understood: str
    columns: list[str]
    rows: list[tuple]
    query: CompiledQuery
    certification: dict
    data_to: str

    def render(self, catalog: Catalog) -> str:
        out = [self.understood, ""]
        out.append(_table(self.columns, self.rows, catalog))
        out.append("")
        out.append("Definitions")
        for m in self.query.metrics:
            meta = catalog.metrics[m]
            out.append(f"  {meta['label']}: {meta['description']} Owner: {meta['owner']}.")
        scope = []
        if self.query.date_from or self.query.date_to:
            scope.append(f"period {self.query.date_from or 'start'} to {self.query.date_to or self.data_to}")
        for dim, values in self.query.applied_filters.items():
            scope.append(f"{dim} = {', '.join(values)}")
        for dim, values in self.query.policy_filters.items():
            scope.append(f"{dim} limited to {', '.join(values)} by your role")
        if scope:
            out.append("Scope: " + "; ".join(scope) + ".")
        out.append(f"Data through {self.data_to}.")
        if self.certification["certified"]:
            out.append(f"Quality checks passed on the last load ({self.certification['run_at']}).")
        else:
            out.append("WARNING: the last load did not pass quality checks "
                       f"({', '.join(self.certification['failed'])}). Treat these figures as provisional.")
        return "\n".join(out)


def run(con: duckdb.DuckDBPyConnection, query: CompiledQuery, understood: str, catalog: Catalog) -> Answer:
    cursor = con.execute(query.sql, query.params)
    columns = [d[0] for d in cursor.description]
    rows = cursor.fetchall()
    _, data_to = catalog.date_range(con)
    return Answer(understood, columns, rows, query, quality.latest_status(con), str(data_to))


def _fmt(value, fmt: str | None) -> str:
    if value is None:
        return "-"
    if fmt == "currency":
        return f"${float(value):,.0f}"
    if fmt == "percent":
        return f"{float(value) * 100:.1f}%"
    if fmt == "integer":
        return f"{int(value):,}"
    return str(value)


def _table(columns: list[str], rows: list[tuple], catalog: Catalog) -> str:
    if not rows:
        return "No data for that selection."
    headers = [
        catalog.metrics.get(c, {}).get("label") or catalog.dimensions.get(c, {}).get("label") or c
        for c in columns
    ]
    formats = [catalog.metrics.get(c, {}).get("format") for c in columns]
    body = [[_fmt(v, f) for v, f in zip(row, formats)] for row in rows]
    widths = [max(len(h), *(len(r[i]) for r in body)) for i, h in enumerate(headers)]
    numeric = [f is not None for f in formats]

    def line(cells):
        return "  ".join(c.rjust(w) if n else c.ljust(w) for c, w, n in zip(cells, widths, numeric))

    return "\n".join([line(headers), line(["-" * w for w in widths]), *(line(r) for r in body)])
