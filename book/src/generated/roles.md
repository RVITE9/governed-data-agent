| Role | Description | Denied metrics | Row filters |
|---|---|---|---|
| `executive` | Full view of every metric and region. | none | none |
| `regional_manager_norte` | Sees only the Norte region. | none | region = Norte |
| `commercial_analyst` | All regions, but not discount data, which Revenue Management keeps restricted. | `discount_rate` | none |
