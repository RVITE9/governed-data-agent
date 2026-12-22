# Architecture

```text
 bronze  raw CSV, loaded as text, nothing lost on the way in
   │     dedupe, type, validate ── rejected rows go to silver.quarantine with a reason
 silver  clean, typed records
   │     conform, exclude cancelled orders
 gold    fct_sales + dim_customer, dim_product, dim_date
   │     quality checks ── results kept in audit.dq_results; the load is certified or not
   ▼
 semantic layer (config/semantic_layer.yml) + access policies (config/access_policies.yml)
   ▲                                    │
   │ query plan (JSON, schema-bound)    │ compiled, parameterized SQL
 Claude ◄── question                    ▼
                                     answer + definitions + scope + certification
```

There are two halves, and they are deliberately unequal.

**The foundation** does most of the work: it receives messy source data, cleans it without hiding problems, checks it, and publishes a small, well-defined model in gold. This is ordinary data engineering. It would be worth doing even without any AI on top.

**The agent** is thin. It reads a question, chooses metrics, dimensions, filters and a date range from the governed catalog, and returns that choice as a structured plan. It never sees rows of data and never writes SQL. A compiler written in plain Python checks the plan, applies the caller's access rules and builds the query.

## Why split it this way

A model that writes SQL directly can be right most of the time and still be unusable for management reporting, because "most of the time" means two people can get two different numbers for the same question. Narrowing the model's job to *choosing from an approved list* removes that variance. Whatever it picks, the metric is computed the same way every time, from the same tables, with the same exclusions.

## Technology

The project runs on DuckDB so anyone can clone it and run it in seconds, with no cloud account. Every piece maps directly to an enterprise platform:

| Here | On Databricks | On Microsoft Fabric |
|---|---|---|
| DuckDB schemas `bronze`, `silver`, `gold` | Delta tables in Unity Catalog schemas | Lakehouse tables |
| `config/semantic_layer.yml` | Unity Catalog metric views | Semantic model (measures) |
| `config/access_policies.yml` | Row filters and column masks in Unity Catalog | Row-level security on the semantic model |
| `config/quality_checks.yml` | Lakeflow expectations | Data quality rules in pipelines |
| `audit.dq_results` | System tables or a quality results table | Lakehouse audit table |
