"""Planner behaviour with a stand-in client, so no API call is made."""

import json
from datetime import date
from types import SimpleNamespace

from gda.planner import make_plan, plan_schema
from gda.semantic import Catalog

PLAN = {"decision": "answer", "metrics": ["orders"], "group_by": [], "filters": [],
        "date_from": None, "date_to": None, "order_by": None, "order_direction": None,
        "limit": None, "note": "Orders, all time."}


class FakeClient:
    def __init__(self, responses):
        self.calls = []
        self._responses = list(responses)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self._responses.pop(0)


def response(stop_reason, text=None):
    content = [SimpleNamespace(type="text", text=text)] if text else []
    return SimpleNamespace(stop_reason=stop_reason, content=content)


def test_schema_only_offers_governed_names():
    catalog = Catalog.load()
    schema = plan_schema(catalog)
    assert schema["properties"]["metrics"]["items"]["enum"] == list(catalog.metrics)
    assert schema["additionalProperties"] is False


def test_plan_is_parsed():
    client = FakeClient([response("end_turn", json.dumps(PLAN))])
    plan = make_plan("how many orders?", Catalog.load(), date(2024, 1, 1), date(2025, 12, 31), client)
    assert plan == PLAN
    assert client.calls[0]["output_config"]["format"]["type"] == "json_schema"


def test_schema_failure_is_retried_once():
    client = FakeClient([response("schema_enforcement_failed"), response("end_turn", json.dumps(PLAN))])
    plan = make_plan("how many orders?", Catalog.load(), date(2024, 1, 1), date(2025, 12, 31), client)
    assert plan["decision"] == "answer" and len(client.calls) == 2


def test_refusal_becomes_out_of_scope():
    client = FakeClient([response("refusal")])
    plan = make_plan("...", Catalog.load(), date(2024, 1, 1), date(2025, 12, 31), client)
    assert plan["decision"] == "out_of_scope"
