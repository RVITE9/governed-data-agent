"""Generate the synthetic bronze layer.

The data imitates a consumer goods distributor selling across Mexico.
It is fully synthetic and reproducible (fixed seed). A small share of
records is deliberately broken so the silver layer and the quality
checks have something real to catch: duplicated lines, negative
quantities, unknown products and orders with no customer.
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 7
START = date(2024, 1, 1)
END = date(2025, 12, 31)

REGIONS = {
    "Norte": ["Nuevo León", "Chihuahua", "Sonora", "Coahuila"],
    "Centro": ["Ciudad de México", "Estado de México", "Puebla", "Querétaro"],
    "Occidente": ["Jalisco", "Guanajuato", "Michoacán"],
    "Sur": ["Yucatán", "Veracruz", "Oaxaca", "Chiapas"],
}
CHANNELS = {"Modern trade": 0.35, "Traditional trade": 0.40, "On-premise": 0.15, "E-commerce": 0.10}

PRODUCTS = [
    # sku, brand, category, pack, list price (MXN)
    ("SKU-1001", "Alba", "Beverages", "600 ml", 18.0),
    ("SKU-1002", "Alba", "Beverages", "2 L", 39.0),
    ("SKU-1003", "Brisa", "Beverages", "355 ml x 6", 72.0),
    ("SKU-1004", "Brisa", "Beverages", "1.5 L", 29.0),
    ("SKU-2001", "Cerro Azul", "Snacks", "45 g", 16.0),
    ("SKU-2002", "Cerro Azul", "Snacks", "170 g", 45.0),
    ("SKU-2003", "Fogón", "Snacks", "100 g", 32.0),
    ("SKU-3001", "Nube", "Home care", "1 L", 54.0),
    ("SKU-3002", "Nube", "Home care", "5 L", 189.0),
    ("SKU-3003", "Tierra Viva", "Home care", "750 ml", 61.0),
]


def _weighted(rng: random.Random, weights: dict[str, float]) -> str:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def generate(out_dir: Path, n_customers: int = 400, n_orders: int = 24000) -> None:
    rng = random.Random(SEED)
    out_dir.mkdir(parents=True, exist_ok=True)

    customers = []
    for i in range(1, n_customers + 1):
        region = rng.choice(list(REGIONS))
        customers.append({
            "customer_id": f"C{i:05d}",
            "customer_name": f"Customer {i:05d}",
            "channel": _weighted(rng, CHANNELS),
            "state": rng.choice(REGIONS[region]),
            "region": region,
            "created_at": (START - timedelta(days=rng.randint(30, 900))).isoformat(),
        })

    products = [
        {"sku": s, "brand": b, "category": c, "pack_size": p, "list_price": lp}
        for s, b, c, p, lp in PRODUCTS
    ]

    lines = []
    days = (END - START).days + 1
    line_no = 0
    for o in range(1, n_orders + 1):
        order_date = START + timedelta(days=rng.randrange(days))
        # mild seasonality: more volume in summer and December
        if order_date.month in (5, 6, 7, 12) and rng.random() < 0.25:
            order_date = START + timedelta(days=rng.randrange(days))
        cust = rng.choice(customers)
        status = "CANCELLED" if rng.random() < 0.03 else "DELIVERED"
        for _ in range(rng.randint(1, 4)):
            line_no += 1
            prod = rng.choice(products)
            qty = rng.randint(6, 240) if cust["channel"] != "E-commerce" else rng.randint(1, 24)
            discount = rng.choice([0, 0, 0, 0.02, 0.05, 0.08, 0.10])
            price = round(prod["list_price"] * (1 + 0.06 * (order_date.year - 2024)), 2)
            lines.append({
                "line_id": f"L{line_no:07d}",
                "order_id": f"O{o:06d}",
                "order_date": order_date.isoformat(),
                "customer_id": cust["customer_id"],
                "sku": prod["sku"],
                "quantity": qty,
                "unit_price": price,
                "discount_pct": discount,
                "status": status,
                "ingested_at": datetime(order_date.year, order_date.month, order_date.day, 23, 0).isoformat(),
            })

    # Deliberate defects, as they show up in real source extracts
    for row in rng.sample(lines, k=len(lines) // 200):          # re-sent lines
        dup = dict(row)
        dup["ingested_at"] = (datetime.fromisoformat(row["ingested_at"]) + timedelta(hours=6)).isoformat()
        lines.append(dup)
    for row in rng.sample(lines, k=len(lines) // 300):          # negative quantities
        row["quantity"] = -abs(int(row["quantity"]))
    for row in rng.sample(lines, k=len(lines) // 500):          # product not in master data
        row["sku"] = "SKU-9999"
    for row in rng.sample(lines, k=len(lines) // 500):          # missing customer
        row["customer_id"] = ""

    _write(out_dir / "customers.csv", customers)
    _write(out_dir / "products.csv", products)
    _write(out_dir / "order_lines.csv", lines)


def _write(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    generate(Path(__file__).resolve().parent.parent / "data" / "bronze")
