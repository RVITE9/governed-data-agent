# Evaluation

An agent that answers numbers needs the same discipline as any other report: you test it before you change it.

`evals/questions.yml` is a small, deliberate set of questions:

- Straightforward ones ("net revenue by region in 2025").
- Spanish ones ("¿Cuántas unidades vendimos en Jalisco el año pasado?").
- Relative dates and rankings.
- Questions the agent **must decline** (margin, forecasts, individual customers).
- A question it **must clarify** ("How are sales doing?").

The scorer checks the parts of the plan that change the number: decision, metrics, grouping, filters, dates and limit. It ignores wording.

```bash
python -m evals.run_evals
```

Each case makes one billed API call. Run the set before changing the prompt, the catalog or the model, and add a case every time a real user finds a gap.

## Tests that need no model

`tests/` covers everything that is not the model: quarantine catches the planted defects, duplicates are removed, cancelled orders are not revenue, a broken load is not certified, unknown filter values are rejected instead of guessed, denied metrics are blocked, row filters cannot be widened, filter values are parameters and never SQL, and metric totals match gold exactly. The planner tests use a stand-in client to check parsing, the retry and the refusal path.

```bash
python -m pytest
```
