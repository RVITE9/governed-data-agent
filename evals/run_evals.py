"""Run the planner against evals/questions.yml and score each case.

Needs Claude API credentials and makes one billed request per case.
    python -m evals.run_evals
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import yaml

from gda.pipeline import DB_PATH, build
from gda.planner import make_plan
from gda.semantic import Catalog

CASES = Path(__file__).with_name("questions.yml")


def score(case: dict, plan: dict) -> list[str]:
    problems = []
    if plan["decision"] != case["decision"]:
        return [f"decision {plan['decision']} (expected {case['decision']})"]
    if case["decision"] != "answer":
        return problems
    for key in ("metrics", "group_by"):
        if key in case and sorted(case[key]) != sorted(plan.get(key) or []):
            problems.append(f"{key} {plan.get(key)} (expected {case[key]})")
    got_filters = {f["dimension"]: sorted(v.lower() for v in f["values"]) for f in plan.get("filters") or []}
    for dim, values in (case.get("filters") or {}).items():
        if got_filters.get(dim) != sorted(v.lower() for v in values):
            problems.append(f"filter {dim}={got_filters.get(dim)} (expected {values})")
    for key in ("date_from", "date_to", "limit"):
        if key in case and plan.get(key) != case[key]:
            problems.append(f"{key} {plan.get(key)} (expected {case[key]})")
    return problems


def main() -> int:
    if not DB_PATH.exists():
        build()
    con = duckdb.connect(str(DB_PATH), read_only=True)
    catalog = Catalog.load(con)
    data_from, data_to = catalog.date_range(con)

    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
    passed = 0
    for case in cases:
        plan = make_plan(case["question"], catalog, data_from, data_to)
        problems = score(case, plan)
        passed += not problems
        print(f"{'PASS' if not problems else 'FAIL'}  {case['question']}")
        for p in problems:
            print(f"      {p}")
    print(f"\n{passed}/{len(cases)} passed")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
