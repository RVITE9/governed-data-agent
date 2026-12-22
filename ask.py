"""Ask the sales data a question in plain language.

    python ask.py "What was net revenue by region in 2025?"
    python ask.py --role regional_manager_norte "Top 5 states by volume last quarter"
    python ask.py --plan plan.json            # run a saved plan, no API call
"""

from __future__ import annotations

import argparse
import json
import sys

import duckdb

from gda import answer
from gda.pipeline import DB_PATH, build
from gda.semantic import Catalog, PlanError, compile_plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("question", nargs="?", help="Question in plain language")
    parser.add_argument("--role", default="executive", help="Access role (see config/access_policies.yml)")
    parser.add_argument("--plan", help="Path to a saved query plan (JSON), skips the model")
    parser.add_argument("--show-sql", action="store_true", help="Print the SQL that was run")
    args = parser.parse_args()

    if not args.question and not args.plan:
        parser.error("give a question or --plan")

    if not DB_PATH.exists():
        print("Building the warehouse for the first time...", file=sys.stderr)
        build()

    con = duckdb.connect(str(DB_PATH), read_only=True)
    catalog = Catalog.load(con)

    if args.plan:
        with open(args.plan, encoding="utf-8") as f:
            plan = json.load(f)
    else:
        from gda.planner import make_plan
        data_from, data_to = catalog.date_range(con)
        plan = make_plan(args.question, catalog, data_from, data_to)

    if plan["decision"] != "answer":
        print(plan["note"])
        return 0

    try:
        query = compile_plan(plan, catalog, args.role)
    except PlanError as exc:
        print(exc)
        return 0

    result = answer.run(con, query, plan.get("note", ""), catalog)
    print(result.render(catalog))
    if args.show_sql:
        print("\n" + query.sql)
    return 0


if __name__ == "__main__":
    sys.exit(main())
