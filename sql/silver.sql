-- Silver: typed, deduplicated and validated records.
-- Rows that fail a rule are not dropped silently: they go to
-- silver.quarantine with the reason, so the data owner can fix the source.

CREATE OR REPLACE TABLE silver.customers AS
SELECT
    customer_id,
    customer_name,
    channel,
    state,
    region,
    CAST(created_at AS DATE) AS created_at
FROM bronze.customers;

CREATE OR REPLACE TABLE silver.products AS
SELECT sku, brand, category, pack_size, CAST(list_price AS DECIMAL(12, 2)) AS list_price
FROM bronze.products;

-- Keep the latest version of each line when the source re-sends it.
CREATE OR REPLACE TEMP TABLE order_lines_latest AS
SELECT
    * REPLACE (
        TRY_CAST(quantity AS INTEGER) AS quantity,
        TRY_CAST(unit_price AS DECIMAL(12, 2)) AS unit_price,
        TRY_CAST(discount_pct AS DECIMAL(5, 4)) AS discount_pct
    )
FROM bronze.order_lines
QUALIFY ROW_NUMBER() OVER (PARTITION BY line_id ORDER BY ingested_at DESC) = 1;

CREATE OR REPLACE TEMP TABLE order_lines_checked AS
SELECT
    l.*,
    CASE
        WHEN l.customer_id IS NULL OR l.customer_id = '' THEN 'missing_customer'
        WHEN c.customer_id IS NULL THEN 'unknown_customer'
        WHEN p.sku IS NULL THEN 'unknown_product'
        WHEN l.quantity IS NULL OR l.unit_price IS NULL OR l.discount_pct IS NULL THEN 'unparseable_number'
        WHEN l.quantity <= 0 THEN 'non_positive_quantity'
        WHEN l.unit_price <= 0 THEN 'non_positive_price'
        WHEN l.discount_pct < 0 OR l.discount_pct > 0.5 THEN 'discount_out_of_range'
        ELSE NULL
    END AS rejection_reason
FROM order_lines_latest l
LEFT JOIN silver.customers c USING (customer_id)
LEFT JOIN silver.products p USING (sku);

CREATE OR REPLACE TABLE silver.order_lines AS
SELECT
    line_id,
    order_id,
    CAST(order_date AS DATE) AS order_date,
    customer_id,
    sku,
    CAST(quantity AS INTEGER) AS quantity,
    CAST(unit_price AS DECIMAL(12, 2)) AS unit_price,
    CAST(discount_pct AS DECIMAL(5, 4)) AS discount_pct,
    status
FROM order_lines_checked
WHERE rejection_reason IS NULL;

CREATE OR REPLACE TABLE silver.quarantine AS
SELECT line_id, order_id, order_date, customer_id, sku, quantity, rejection_reason
FROM order_lines_checked
WHERE rejection_reason IS NOT NULL;
