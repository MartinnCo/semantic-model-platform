"""Generate a small synthetic retail dataset, the second sample model of the Studio.

Run:  python scripts/generate_sales.py [--seed 2026] [--out samples/sales]
Writes 5 CSV files. All stores, products and customers are fictional.
"""
import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

STORES = [("ST01", "Riverside", "Hanoi", "North"), ("ST02", "Old Town", "Hanoi", "North"), ("ST03", "Harbour", "Hai Phong", "North"),
          ("ST04", "Marble Hill", "Da Nang", "Central"), ("ST05", "Citadel", "Hue", "Central"), ("ST06", "Central Park", "Ho Chi Minh City", "South"),
          ("ST07", "Garden Mall", "Ho Chi Minh City", "South"), ("ST08", "Delta", "Can Tho", "South")]
PRODUCTS = [("Kitchen", ["Kettle", 32, "Rice Cooker", 58, "Knife Set", 41, "Blender", 47, "Frying Pan", 26]),
            ("Home", ["Desk Lamp", 24, "Floor Rug", 79, "Wall Clock", 19, "Throw Pillow", 14, "Storage Box", 11]),
            ("Electronics", ["Headphones", 88, "Power Bank", 29, "Smart Plug", 17, "Bluetooth Speaker", 63, "Webcam", 45]),
            ("Outdoor", ["Water Bottle", 13, "Backpack", 54, "Camping Tent", 129, "Folding Chair", 34, "Headlamp", 21])]
SEASON = [0.95, 1.25, 0.85, 0.9, 0.95, 1.0, 1.0, 0.95, 0.95, 1.0, 1.2, 1.4]


def write(folder, name, header, rows):
    with open(folder / f"{name}.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--out", type=Path, default=Path("samples/sales"))
    a = p.parse_args()
    r = random.Random(a.seed)
    a.out.mkdir(parents=True, exist_ok=True)

    products = []
    for category, items in PRODUCTS:
        for name, price in zip(items[::2], items[1::2]):
            products.append((f"PR{len(products) + 1:02d}", name, category, round(price * r.uniform(0.52, 0.72), 2), price))
    customers = [(f"CU{i + 1:04d}", r.choices(["Consumer", "Business", "Member"], [55, 15, 30])[0]) for i in range(900)]
    strength = {s[0]: w for s, w in zip(STORES, [1.3, 0.9, 0.7, 0.9, 0.5, 1.6, 1.4, 0.6])}
    popularity = [r.uniform(0.4, 1.8) for _ in products]

    lines, targets, order = [], [], 0
    day, end = date(2025, 1, 1), date(2026, 12, 31)
    while day <= end:
        expected = 4.2 * SEASON[day.month - 1] * (1.35 if day.weekday() >= 5 else 0.9) * (1.12 if day.year == 2026 else 1)
        for _ in range(max(0, round(r.gauss(expected, 1.6)))):
            order += 1
            store = r.choices(list(strength), list(strength.values()))[0]
            customer = r.choice(customers)[0]
            for k in r.sample(range(len(products)), r.choices([1, 2, 3], [58, 30, 12])[0]):
                if r.random() > popularity[k] / 1.8:
                    k = r.choices(range(len(products)), popularity)[0]
                discount = r.choices([0, 0.05, 0.1, 0.2], [60, 15, 15, 10])[0]
                returned = "Returned" if r.random() < 0.04 else "Completed"
                lines.append((f"SO{order:05d}", day, store, customer, products[k][0], r.choices([1, 2, 3, 4], [62, 24, 9, 5])[0], products[k][4], discount, returned))
        day += timedelta(days=1)
    revenue = {}
    for x in lines:
        key = (x[1].replace(day=1), x[2])
        revenue[key] = revenue.get(key, 0) + x[5] * x[6] * (1 - x[7])
    for year in (2025, 2026):
        for month in range(1, 13):
            for s in STORES:
                base = 900 * strength[s[0]] * SEASON[month - 1] * (1.1 if year == 2026 else 1)
                targets.append((date(year, month, 1), s[0], round(base * r.uniform(0.95, 1.1) * 1.78, -1)))

    write(a.out, "sales_lines", ["order_id", "order_date", "store_id", "customer_id", "product_id", "quantity", "unit_price", "discount_rate", "order_status"], lines)
    write(a.out, "products", ["product_id", "product_name", "category", "unit_cost", "list_price"], products)
    write(a.out, "stores", ["store_id", "store_name", "city", "region"], STORES)
    write(a.out, "customers", ["customer_id", "segment"], customers)
    write(a.out, "store_targets", ["target_month", "store_id", "target_amount"], targets)
    print(f"revenue {sum(revenue.values()):,.0f}, target {sum(t[2] for t in targets):,.0f}")


if __name__ == "__main__":
    main()
