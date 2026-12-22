| Metric | Definition | Owner | Format |
|---|---|---|---|
| **Net revenue** (`net_revenue`) | Invoiced value after discounts, delivered orders only. Cancelled orders are excluded. | Finance | currency |
| **Gross revenue** (`gross_revenue`) | Quantity times unit price before discounts, delivered orders only. | Finance | currency |
| **Discount rate** (`discount_rate`) | Discounts as a share of gross revenue. | Revenue Management | percent |
| **Volume (units)** (`volume_units`) | Units delivered. | Sales Operations | integer |
| **Orders** (`orders`) | Distinct delivered orders. | Sales Operations | integer |
| **Average order value** (`avg_order_value`) | Net revenue divided by delivered orders. | Finance | currency |
| **Active customers** (`active_customers`) | Customers with at least one delivered order in the period. | Sales Operations | integer |

### Calculation

| Metric | SQL |
|---|---|
| `net_revenue` | `SUM(f.net_amount)` |
| `gross_revenue` | `SUM(f.gross_amount)` |
| `discount_rate` | `SUM(f.discount_amount) / NULLIF(SUM(f.gross_amount), 0)` |
| `volume_units` | `SUM(f.quantity)` |
| `orders` | `COUNT(DISTINCT f.order_id)` |
| `avg_order_value` | `SUM(f.net_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0)` |
| `active_customers` | `COUNT(DISTINCT f.customer_id)` |

### Dimensions

| Dimension | Source column |
|---|---|
| **Year** (`year`) | `d.year` |
| **Quarter** (`quarter`) | `d.quarter` |
| **Month** (`month`) | `d.month` |
| **Region** (`region`) | `c.region` |
| **State** (`state`) | `c.state` |
| **Channel** (`channel`) | `c.channel` |
| **Brand** (`brand`) | `p.brand` |
| **Category** (`category`) | `p.category` |
