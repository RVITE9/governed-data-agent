"""Generate the catalog chapters of the book from config/.

The book reads the same files the code enforces, so a definition
changed in config/ shows up in the documentation on the next build.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
OUT = Path(__file__).resolve().parent / "src" / "generated"


def cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def metrics() -> str:
    layer = yaml.safe_load((CONFIG / "semantic_layer.yml").read_text(encoding="utf-8"))
    rows = ["| Metric | Definition | Owner | Format |", "|---|---|---|---|"]
    for name, m in layer["metrics"].items():
        rows.append(f"| **{cell(m['label'])}** (`{name}`) | {cell(m['description'])} | {cell(m['owner'])} | {m['format']} |")
    rows += ["", "### Calculation", "", "| Metric | SQL |", "|---|---|"]
    for name, m in layer["metrics"].items():
        rows.append(f"| `{name}` | `{cell(m['sql'])}` |")
    rows += ["", "### Dimensions", "", "| Dimension | Source column |", "|---|---|"]
    for name, d in layer["dimensions"].items():
        rows.append(f"| **{cell(d['label'])}** (`{name}`) | `{cell(d['sql'])}` |")
    return "\n".join(rows) + "\n"


def quality() -> str:
    checks = yaml.safe_load((CONFIG / "quality_checks.yml").read_text(encoding="utf-8"))["checks"]
    rows = ["| Rule | Type | Severity | What it checks |", "|---|---|---|---|"]
    for c in checks:
        if c["type"] == "unique":
            what = f"`{c['column']}` is unique in `{c['table']}`"
        elif c["type"] == "not_null":
            what = f"no nulls in {', '.join('`' + x + '`' for x in c['columns'])}"
        elif c["type"] == "relationship":
            what = f"every `{c['column']}` exists in `{c['references']}`"
        elif c["type"] == "expression":
            what = f"`{c['condition']}` holds for every row of `{c['table']}`"
        elif c["type"] == "accepted_values":
            what = f"`{c['column']}` is one of: {', '.join(c['values'])}"
        elif c["type"] == "reconciliation":
            what = f"silver and gold totals match within {c['tolerance']}"
        elif c["type"] == "threshold":
            what = f"value stays at or below {c['max']}"
        else:
            what = ""
        rows.append(f"| `{c['name']}` | {c['type']} | {c['severity']} | {cell(what)} |")
    return "\n".join(rows) + "\n"


def roles() -> str:
    roles = yaml.safe_load((CONFIG / "access_policies.yml").read_text(encoding="utf-8"))["roles"]
    rows = ["| Role | Description | Denied metrics | Row filters |", "|---|---|---|---|"]
    for name, r in roles.items():
        denied = ", ".join(f"`{m}`" for m in r.get("denied_metrics", [])) or "none"
        filters = "; ".join(f"{d} = {', '.join(v)}" for d, v in r.get("row_filters", {}).items()) or "none"
        rows.append(f"| `{name}` | {cell(r['description'])} | {denied} | {filters} |")
    return "\n".join(rows) + "\n"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.md").write_text(metrics(), encoding="utf-8")
    (OUT / "quality.md").write_text(quality(), encoding="utf-8")
    (OUT / "roles.md").write_text(roles(), encoding="utf-8")
    print(f"Wrote catalog chapters to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
