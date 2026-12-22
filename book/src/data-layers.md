# Data layers

## Bronze: as received

Source extracts land as CSV and are loaded with every column as text. Nothing is cast, filtered or fixed here. If a source sends something strange, bronze keeps it exactly as it arrived, which is what you need when you go back to the source owner.

The synthetic generator (`gda/generate.py`) plants the defects that real extracts usually carry:

- **Re-sent lines.** The same order line arrives twice with a later ingestion time.
- **Negative quantities.** Returns or keying errors posted as sales.
- **Unknown products.** A SKU that is not in the product master.
- **Orders with no customer.**

## Silver: clean, with nothing hidden

`sql/silver.sql` does three things:

1. **Deduplicates** by keeping the latest version of each line, which is how most source systems behave when they re-send.
2. **Types** every column. Values that don't parse are flagged instead of becoming silent nulls.
3. **Validates** each line and sends failures to `silver.quarantine` with the reason.

Quarantine is the important part. Dropping bad rows makes totals look clean while hiding a source problem. Keeping them gives the data owner a worklist and gives the quality gate something to measure.

| Rejection reason | Meaning |
|---|---|
| `missing_customer` | The line has no customer id |
| `unknown_customer` | The customer id is not in the customer master |
| `unknown_product` | The SKU is not in the product master |
| `non_positive_quantity` | Quantity is zero or negative |
| `non_positive_price` | Unit price is zero or negative |
| `discount_out_of_range` | Discount is below 0% or above 50% |
| `unparseable_number` | Quantity, price or discount is not a number |

## Gold: the model people read

`sql/gold.sql` publishes one fact table and three dimensions:

- `fct_sales`: one row per delivered order line, with gross, discount and net amounts.
- `dim_customer`: channel, state and region.
- `dim_product`: brand, category and pack size.
- `dim_date`: year, quarter and month.

Cancelled orders stay in silver for audit but are not revenue, so they never reach `fct_sales`. That rule lives in one place, not in every report.
