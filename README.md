# Governed Data Agent

Ask a sales question in plain language and get a number you can defend.

Most "chat with your data" demos let a language model write SQL against raw tables. That works in a demo and fails in a boardroom: two people ask the same question, get two different numbers, and nobody can say which one Finance would sign off on. This project takes the opposite approach. The model never writes SQL and never sees the data. It only maps the question to metrics and dimensions that already have an agreed definition, an owner and quality checks behind them. Everything else is code you can test.

```
$ python ask.py "Net revenue, orders and average ticket by region in 2025"

Net revenue, orders and average order value by region for 2025.

Region     Net revenue  Orders  Average order value
---------  -----------  ------  -------------------
Centro     $51,978,689   3,232              $16,083
Occidente  $48,947,321   3,092              $15,830
Sur        $43,064,471   2,708              $15,903
Norte      $39,727,128   2,504              $15,865

Definitions
  Net revenue: Invoiced value after discounts, delivered orders only. Cancelled orders are excluded. Owner: Finance.
  Orders: Distinct delivered orders. Owner: Sales Operations.
  Average order value: Net revenue divided by delivered orders. Owner: Finance.
Scope: period 2025-01-01 to 2025-12-31.
Data through 2025-12-31.
Quality checks passed on the last load (2026-12-22T16:28:28).
```

Every answer says what was understood, how each metric is defined, who owns it, what scope was applied and whether the last load passed its quality checks.

## How it works

```
 bronze (raw CSV, as received)
   │  dedupe, type, validate ── rejected rows go to silver.quarantine with a reason
 silver
   │  conform, exclude cancelled orders
 gold  (fct_sales + dim_customer, dim_product, dim_date)
   │  quality checks ── results kept in audit.dq_results, run certified or not
   ▼
 semantic layer (config/semantic_layer.yml) + access policies (config/access_policies.yml)
   ▲                                   │
   │ query plan (JSON, schema-bound)   │ compiled, parameterized SQL
 Claude  ◄── question                  ▼
                                    answer + definitions + scope + certification
```

1. **Data foundation.** A synthetic, reproducible dataset for a consumer goods distributor in Mexico, with defects planted on purpose: re-sent lines, negative quantities, products missing from master data, orders without a customer. Silver catches them and keeps them in quarantine rather than dropping them silently.
2. **Quality gate.** Nine rules in `config/quality_checks.yml`, including a silver-to-gold revenue reconciliation to the cent. If an error-level rule fails, the run is not certified and every answer says so.
3. **Semantic layer.** Seven metrics and eight dimensions, each defined once. This is the only vocabulary the agent can use.
4. **Planner.** Claude reads the question and returns a structured plan constrained to that vocabulary. If the question needs something the catalog doesn't have (margin, forecasts, individual customers) it says so. If the question is ambiguous it asks.
5. **Compiler.** Code validates the plan, matches filter values to what actually exists, applies the caller's access policy and builds parameterized SQL. Row-level security is added after the plan and the plan cannot remove it.

The full explanation, including the metric catalog, the quality rules and the design decisions, is in the project book under [`book/`](book/src/SUMMARY.md). The catalog chapters are generated from `config/`, so the documentation cannot drift from what the code enforces.

DMBOK map: [how this project maps to the DAMA-DMBOK knowledge areas](https://github.com/RVITE9/RVITE9/blob/main/dmbok-alignment.md), next to the other reference project.

## Run it

```bash
pip install -r requirements.txt
python -m gda.pipeline          # builds bronze, silver, gold and runs the quality checks
python -m pytest                # tests, no API calls
python ask.py --plan examples/revenue_by_region_2025.json      # runs a saved plan, no API call
```

To ask questions in plain language you need Claude API access:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python ask.py "¿Cuántas unidades vendimos en Jalisco el año pasado?"
python ask.py --role regional_manager_norte "Top 5 states by volume last quarter" --show-sql
python ask.py --role commercial_analyst "Discount rate by channel"
```

The planner uses Claude Opus 5.6 with structured outputs and server-side refusal fallback enabled. That model requires 30-day data retention on the API account.

## Evaluation

`evals/questions.yml` holds ten questions in English and Spanish, including ones the agent must decline or ask about. Run them before changing the prompt or the catalog:

```bash
python -m evals.run_evals
```

Each case makes one billed API call.

## Project layout

```
config/       semantic layer, access policies, quality rules
sql/          silver and gold transformations
gda/          pipeline, quality runner, compiler, planner, answer formatting
evals/        question set and scorer for the planner
tests/        governance and planner tests
examples/     saved query plans
book/         project book (mdBook); catalog chapters generated from config/
```

## About the data

All data is synthetic and generated by `gda/generate.py` with a fixed seed. Brands, customers and figures are invented. Nothing here comes from any employer or client.
