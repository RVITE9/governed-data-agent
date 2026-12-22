| Rule | Type | Severity | What it checks |
|---|---|---|---|
| `fct_sales_line_id_unique` | unique | error | `line_id` is unique in `gold.fct_sales` |
| `fct_sales_no_null_keys` | not_null | error | no nulls in `order_id`, `order_date`, `customer_id`, `sku` |
| `fct_sales_customer_exists` | relationship | error | every `customer_id` exists in `gold.dim_customer.customer_id` |
| `fct_sales_product_exists` | relationship | error | every `sku` exists in `gold.dim_product.sku` |
| `fct_sales_positive_quantity` | expression | error | `quantity > 0` holds for every row of `gold.fct_sales` |
| `fct_sales_net_not_above_gross` | expression | error | `net_amount <= gross_amount` holds for every row of `gold.fct_sales` |
| `dim_customer_channel_accepted` | accepted_values | error | `channel` is one of: Modern trade, Traditional trade, On-premise, E-commerce |
| `revenue_reconciles_silver_to_gold` | reconciliation | error | silver and gold totals match within 0.01 |
| `quarantine_rate_below_2pct` | threshold | warning | value stays at or below 2.0 |
