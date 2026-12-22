# Architecture notes

These are the decisions that shape the project and why I made them. Most of them come from running data platforms where the hard part was never the technology, it was getting everyone to trust the same number.

## 1. The model plans, code executes

Letting a model write free-form SQL is the fastest way to a demo and the slowest way to production. The same question can produce different joins, different filters and different definitions of "revenue" from one day to the next, and nobody can review that at scale.

Here the model's job is narrow: read the question and choose from a fixed list of metrics, dimensions and filter values. The output is a JSON plan constrained by a schema that is built from the catalog itself, so the model cannot name a metric that doesn't exist. A deterministic compiler turns the plan into SQL. That compiler is ordinary code with ordinary tests.

Trade-off: the agent can only answer what the catalog covers. That is the point. When a question falls outside it, the right outcome is "we don't have that defined yet", which becomes a request to the data owner, not an improvised number.

## 2. Definitions live in one place

`config/semantic_layer.yml` is the contract. Each metric has one SQL expression, a plain-language description and an owner. The same file feeds the planner's prompt, the plan schema, the compiler and the definitions printed under every answer, so they cannot drift apart.

In a real platform this would sit in Unity Catalog metric views, a dbt semantic layer or Fabric semantic models. The principle is the same: the business agrees on the definition once, and every consumer, human or agent, reads it from there.

## 3. Bad data is quarantined, not dropped

Silver rejects rows that break basic rules (missing customer, unknown product, non-positive quantity, numbers that don't parse) and writes them to `silver.quarantine` with the reason. Dropping them silently would make the totals look clean while hiding a source problem. Keeping them gives the data owner a worklist and gives the quality checks something to measure.

Duplicates are resolved by keeping the latest version of each line, which is how most source systems behave when they re-send.

## 4. Quality checks gate the answer, not just the pipeline

The checks in `config/quality_checks.yml` cover uniqueness, nulls, referential integrity, accepted values, business rules (net never above gross) and a revenue reconciliation between silver and gold to the cent. Results are appended to `audit.dq_results` so there is a history.

The important part is what happens downstream: if any error-level check failed on the last load, every answer carries a warning that the figures are provisional. An executive should never find out from a meeting that the data behind a number was broken that morning.

## 5. Access is enforced by the compiler

Roles in `config/access_policies.yml` can deny metrics (an analyst who shouldn't see discount data) or restrict rows (a regional manager who sees only their region). The compiler applies these after it reads the plan, as SQL parameters, and rejects any plan that tries to reach outside them. The model is never asked to decide who can see what.

## 6. Prove it with evals, not anecdotes

`evals/questions.yml` is a small, deliberate set of questions: straightforward ones, Spanish ones, relative dates, rankings, and questions the agent must decline or ask about. The scorer checks the parts of the plan that change the number (metric, grouping, filters, dates), not the wording. Any change to the prompt or the catalog should be run against it first, and the set should grow every time a real user finds a gap.

## What I would add next

- Lineage from each metric back to its source columns, published with the answer.
- Freshness rules per source, with the expected arrival time, not just "data through".
- Usage logging: which questions are asked, which are declined, which metrics are missing. That log is the roadmap for the semantic layer.
- The same compiler pointed at Databricks SQL or Fabric instead of DuckDB.
