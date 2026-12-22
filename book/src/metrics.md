# Metric catalog

These are the only metrics the agent can use. Each one has a single definition, a single owner and a single source. The tables below are generated from `config/semantic_layer.yml`, the same file the compiler reads, so what you see here is exactly what runs.

When a business question needs something that is not in this list, the agent says so. That gap is not a failure of the agent: it is a request for the data owner to define a new metric, agree it with the business and add it here.

{{#include generated/metrics.md}}

## Joins

Every metric is computed over the same join, defined once:

```sql
gold.fct_sales f
JOIN gold.dim_customer c ON f.customer_id = c.customer_id
JOIN gold.dim_product  p ON f.sku = p.sku
JOIN gold.dim_date     d ON f.order_date = d.date
```
