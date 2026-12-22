# How the agent answers

## The flow

1. **The question arrives** in plain language, in English or Spanish.
2. **Claude builds a plan.** It receives the catalog (metric and dimension names with their descriptions, the valid filter values and the date range of the data) and returns a JSON plan. The JSON schema is built from the catalog itself, so the model cannot name a metric or dimension that does not exist.
3. **The plan has one of three outcomes:**
   - `answer`: the question maps cleanly to governed metrics.
   - `clarify`: the question could mean two different things. The agent asks one short question.
   - `out_of_scope`: the question needs something the catalog does not have, such as margin, a forecast or an individual customer. The agent says what is missing.
4. **The compiler checks the plan.** Metric and dimension names, filter values (matched to the stored values, ignoring case and accents), dates and the caller's access rules. Any problem stops here with a message for the user.
5. **The query runs** as parameterized SQL against gold.
6. **The answer is presented** with what was understood, the result, the definition and owner of each metric, the scope applied, the date of the latest data and the result of the last quality run.

## An example

```text
$ python ask.py --role regional_manager_norte --plan examples/top_states_volume_q4.json

Top 5 states by units delivered in Q4 2025, traditional trade only.

State       Volume (units)
----------  --------------
Coahuila            24,606
Sonora              21,383
Chihuahua           18,604
Nuevo León          12,788

Definitions
  Volume (units): Units delivered. Owner: Sales Operations.
Scope: period 2025-10-01 to 2025-12-31; channel = Traditional trade; region limited to Norte by your role.
Data through 2025-12-31.
Quality checks passed on the last load.
```

Four states come back, not five, because the role only sees Norte and Norte has four states. The scope line says so.

## What the model never does

- It never writes SQL.
- It never sees rows of data.
- It never decides who can see what.
- It never invents a metric. A question about margin gets "we don't have margin defined", not a guess built from revenue and discounts.

## Handling the model's edge cases

- If the response does not match the schema, the planner retries once and then stops with an error.
- If the model declines the request, the planner returns `out_of_scope` instead of failing.
- Server-side refusal fallback is enabled, so a declined request can be answered by a fallback model inside the same call.
- Relative dates ("last quarter") are read against the latest date in the data, not today's calendar date, so historical datasets give sensible answers.
