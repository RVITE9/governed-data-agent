"""Turn a question in plain language into a query plan, using Claude.

Claude only fills in a structured plan against the governed catalog.
It does not see the data and does not write SQL.
"""

from __future__ import annotations

import json
from datetime import date

import anthropic

from gda.semantic import Catalog

MODEL = "claude-opus-5-6"


def plan_schema(catalog: Catalog) -> dict:
    metric_names = list(catalog.metrics)
    dim_names = list(catalog.dimensions)
    nullable_str = {"anyOf": [{"type": "string"}, {"type": "null"}]}
    return {
        "type": "object",
        "properties": {
            "decision": {"type": "string", "enum": ["answer", "clarify", "out_of_scope"]},
            "metrics": {"type": "array", "items": {"type": "string", "enum": metric_names}},
            "group_by": {"type": "array", "items": {"type": "string", "enum": dim_names}},
            "filters": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "dimension": {"type": "string", "enum": dim_names},
                        "values": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["dimension", "values"],
                    "additionalProperties": False,
                },
            },
            "date_from": nullable_str,
            "date_to": nullable_str,
            "order_by": {"anyOf": [{"type": "string", "enum": metric_names}, {"type": "null"}]},
            "order_direction": {"anyOf": [{"type": "string", "enum": ["asc", "desc"]}, {"type": "null"}]},
            "limit": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
            "note": {"type": "string"},
        },
        "required": [
            "decision", "metrics", "group_by", "filters", "date_from", "date_to",
            "order_by", "order_direction", "limit", "note",
        ],
        "additionalProperties": False,
    }


def system_prompt(catalog: Catalog, data_from: date, data_to: date) -> str:
    metrics = "\n".join(
        f"- {name}: {m['label']}. {m['description']}" for name, m in catalog.metrics.items()
    )
    dims = "\n".join(
        f"- {name}: {d['label']}"
        + (f" (values: {', '.join(catalog.dimension_values[name][:25])})" if catalog.dimension_values.get(name) else "")
        for name, d in catalog.dimensions.items()
    )
    return f"""You translate business questions into query plans for a governed sales data model.

You can only use these metrics:
{metrics}

And these dimensions:
{dims}

Data is available from {data_from} to {data_to}. Read relative dates ("last year", "this quarter",
"last month") against {data_to}, the latest day with data, not against today's calendar date.

How to decide:
- "answer" when the question maps cleanly to the metrics and dimensions above.
- "clarify" when it could reasonably mean two different things (for example "sales" with no hint of
  revenue or units). Put one short question in note.
- "out_of_scope" when it needs something the catalog doesn't have (profit, margin, forecasts,
  individual customers, anything outside sales). Say in note what is missing, plainly.
Never stretch a metric to cover something it doesn't measure. A wrong number is worse than no number.

For "answer", put a one-line restatement of what you understood in note, so the reader can confirm it.
Use ISO dates (YYYY-MM-DD) for date_from and date_to. Use filters with the exact values listed.
For rankings ("top 5 states"), set order_by, order_direction and limit."""


def make_plan(question: str, catalog: Catalog, data_from: date, data_to: date,
              client: anthropic.Anthropic | None = None) -> dict:
    client = client or anthropic.Anthropic()
    schema = plan_schema(catalog)

    for attempt in range(2):
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
            system=system_prompt(catalog, data_from, data_to),
            messages=[{"role": "user", "content": question}],
        )
        if response.stop_reason == "end_turn":
            text = next(b.text for b in reversed(response.content) if b.type == "text")
            return json.loads(text)
        if response.stop_reason == "schema_enforcement_failed" and attempt == 0:
            continue
        if response.stop_reason == "refusal":
            return {"decision": "out_of_scope", "metrics": [], "group_by": [], "filters": [],
                    "date_from": None, "date_to": None, "order_by": None, "order_direction": None,
                    "limit": None, "note": "This question can't be answered here."}
        raise RuntimeError(f"Planner returned no usable plan (stop_reason={response.stop_reason}).")
    raise RuntimeError("Planner returned no usable plan.")
