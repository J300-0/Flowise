"""Generate the demo online-shop database. Same seed, same data, every time.

Run: uv run python -m data_service.seed
"""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "shop.db"

# Comments are kept by SQLite and served to the model as part of the schema.
SCHEMA = """
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    country TEXT NOT NULL,          -- full name, e.g. 'India', 'Germany'
    segment TEXT NOT NULL,          -- 'consumer' or 'business'
    signup_date TEXT NOT NULL       -- ISO date, YYYY-MM-DD
);
CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL              -- e.g. 'Electronics'
);
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category_id INTEGER NOT NULL REFERENCES categories(category_id),
    cost REAL NOT NULL              -- what the shop pays per unit
);
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date TEXT NOT NULL,       -- ISO date, YYYY-MM-DD
    status TEXT NOT NULL            -- 'completed', 'cancelled' or 'returned'
);
CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,       -- price charged per unit; revenue = quantity * unit_price
    PRIMARY KEY (order_id, product_id)
);
CREATE TABLE reviews (
    review_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    rating INTEGER NOT NULL         -- 1 (worst) to 5 (best)
);
"""

COUNTRIES = ["India", "Germany", "United States", "Brazil", "Japan"]
FIRST = ["Asha", "Ben", "Chen", "Dara", "Elif", "Femi", "Gita", "Hugo", "Ines", "Jun"]
LAST = ["Rao", "Meyer", "Silva", "Tanaka", "Okafor", "Novak", "Khan", "Lopez", "Berg", "Patel"]
CATALOG = {
    "Electronics": [("Headphones", 89), ("Keyboard", 59), ("Webcam", 45), ("Monitor", 210), ("Speaker", 70)],
    "Home": [("Lamp", 35), ("Kettle", 42), ("Blanket", 28), ("Clock", 22), ("Vase", 18)],
    "Sports": [("Yoga Mat", 25), ("Dumbbells", 55), ("Football", 20), ("Tent", 140), ("Backpack", 65)],
    "Books": [("Cookbook", 24), ("Atlas", 38), ("Novel", 12), ("Biography", 16), ("Dictionary", 30)],
}


def seed(path: Path = DB_PATH) -> None:
    rng = random.Random(42)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)

    start = date(2024, 1, 1)
    customers = []
    for i, (first, last) in enumerate(((f, l) for f in FIRST for l in LAST), 1):
        signup = start + timedelta(days=rng.randrange(500))
        customers.append((i, f"{first} {last}", rng.choice(COUNTRIES), rng.choice(["consumer", "consumer", "business"]), signup))
    db.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", [(*c[:4], c[4].isoformat()) for c in customers])

    prices = {}
    for category_id, (category, items) in enumerate(CATALOG.items(), 1):
        db.execute("INSERT INTO categories VALUES (?,?)", (category_id, category))
        for name, price in items:
            product_id = len(prices) + 1
            prices[product_id] = price
            db.execute("INSERT INTO products VALUES (?,?,?,?)", (product_id, name, category_id, round(price * rng.uniform(0.4, 0.7), 2)))

    # The last ten customers never order, so "customers without orders" has an answer.
    for order_id in range(1, 1201):
        customer_id, *_, signup = rng.choice(customers[:-10])
        order_date = signup + timedelta(days=rng.randrange((date(2025, 12, 31) - signup).days + 1))
        status = rng.choices(["completed", "cancelled", "returned"], [85, 8, 7])[0]
        db.execute("INSERT INTO orders VALUES (?,?,?,?)", (order_id, customer_id, order_date.isoformat(), status))
        for product_id in rng.sample(list(prices), rng.randint(1, 4)):
            unit_price = round(prices[product_id] * rng.choice([1, 1, 1, 0.9]), 2)
            db.execute("INSERT INTO order_items VALUES (?,?,?,?)", (order_id, product_id, rng.randint(1, 5), unit_price))

    for review_id in range(1, 401):
        rating = rng.choices([1, 2, 3, 4, 5], [5, 8, 17, 35, 35])[0]
        db.execute("INSERT INTO reviews VALUES (?,?,?,?)", (review_id, rng.choice(list(prices)), rng.choice(customers)[0], rating))

    db.commit()
    db.close()


if __name__ == "__main__":
    seed()
    print(f"Wrote {DB_PATH}")
