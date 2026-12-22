-- Gold: the model the business and the agent read from.
-- One fact table at order-line grain, three conformed dimensions.
-- Cancelled orders stay in silver for audit but are not revenue.

CREATE OR REPLACE TABLE gold.dim_customer AS
SELECT customer_id, customer_name, channel, state, region
FROM silver.customers;

CREATE OR REPLACE TABLE gold.dim_product AS
SELECT sku, brand, category, pack_size
FROM silver.products;

CREATE OR REPLACE TABLE gold.dim_date AS
SELECT
    d::DATE AS date,
    YEAR(d) AS year,
    'Q' || QUARTER(d) AS quarter,
    STRFTIME(d, '%Y-%m') AS month
FROM generate_series(
    (SELECT MIN(order_date) FROM silver.order_lines),
    (SELECT MAX(order_date) FROM silver.order_lines),
    INTERVAL 1 DAY
) AS t(d);

CREATE OR REPLACE TABLE gold.fct_sales AS
SELECT
    line_id,
    order_id,
    order_date,
    customer_id,
    sku,
    quantity,
    ROUND(quantity * unit_price, 2) AS gross_amount,
    ROUND(quantity * unit_price * discount_pct, 2) AS discount_amount,
    ROUND(quantity * unit_price * (1 - discount_pct), 2) AS net_amount
FROM silver.order_lines
WHERE status = 'DELIVERED';
