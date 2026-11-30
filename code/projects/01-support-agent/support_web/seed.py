"""Create the web app's database: the book's tables plus realistic data.

uv run python -m support_web.seed          create var/support.db if missing
uv run python -m support_web.seed --reset  delete it and start again

All people, emails, and orders are fictional. Every demo account uses
the demo passwords below: fine on your laptop, never on a real server.
"""

import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from support_data import create_database

from support_web.db import EXTRA_SCHEMA, connect
from support_web.security import SCRYPT_N, hash_password

DEMO_CUSTOMER_PASSWORD = "northwind-demo"
DEMO_STAFF_PASSWORD = "staff-demo"

# Prices match the product pages in code/data/northwind_docs.
PRODUCTS = [
    ("Aurora ANC Headphones", "headphones", 149.00),
    ("Pulse In-Ear Earbuds", "earbuds", 59.00),
    ("VoltMax 65W Charger", "charger", 39.00),
    ("Lumi Smart Bulb (4-pack)", "bulb", 29.00),
]
FIRST = """Jordan Taylor Morgan Casey Riley Avery Quinn Jamie Drew Reese
Skyler Rowan Emerson Hayden Parker Sage Dakota Finley Harper Kendall
Logan Micah Noel Peyton Robin Shawn Toni Wren Ari Blake""".split()
LAST = """Nguyen Garcia Okafor Kim Rossi Silva Cohen Murphy Haddad Novak
Patel Mensah Larsen Dubois Tanaka Moreau Kowalski Reyes Bauer
Ibrahim""".split()
TICKET_REASONS = [
    "Package shows delivered but never arrived",
    "Wants a refund for a damaged charger",
    "Headphones will not pair after reset",
    "Asked to change the shipping address after dispatch",
    "Price match request from another retailer",
    "Bulbs cannot connect to Wi-Fi",
    "Return label not received",
    "Charged twice for one order",
]


def shipping(price: float) -> float:
    return 0.0 if price > 50 else 5.99  # Shipping policy: free over $50.


def tracking(rng: random.Random) -> str:
    return "NW" + "".join(rng.choices("0123456789", k=10))


def make_people(rng: random.Random, count: int) -> list[tuple[str, str]]:
    """C-100 and C-200 are the book's demo customers; the rest are new."""
    people = [("C-100", "Alex Morgan"), ("C-200", "Priya Shah")]
    names = {name for _, name in people}
    while len(people) < count:
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        if name not in names:
            names.add(name)
            people.append((f"C-{101 + len(people) - 2}", name))
    return people


def make_order(rng: random.Random, number: int, customer_id: str,
               today: date) -> tuple:  # fmt: skip
    item, item_type, price = rng.choice(PRODUCTS)
    days_ago = rng.choices(
        [rng.randint(0, 1), rng.randint(2, 5), rng.randint(6, 150)],
        weights=[1, 2, 12],
    )[0]
    placed = today - timedelta(days=days_ago)
    delivered_on = None
    if days_ago <= 1:
        status = "processing"
    elif days_ago <= 5:
        status = "in_transit"
    else:
        status = "delivered"
        arrived = placed + timedelta(days=rng.randint(2, 5))
        delivered_on = min(arrived, today).isoformat()
    hour, minute = rng.randint(8, 21), rng.randint(0, 59)
    opened = int(status == "delivered" and rng.random() < 0.6)
    return (
        f"ORD-{number}", customer_id, item, status, delivered_on, opened,
        item_type, f"{placed.isoformat()}T{hour:02d}:{minute:02d}:00+00:00",
        price + shipping(price),
        None if status == "processing" else tracking(rng),
    )  # fmt: skip


# region seed
def seed(
    db_path: Path,
    today: date | None = None,
    customers: int = 50,
    orders: int = 300,
    rng_seed: int = 7,
    scrypt_n: int = SCRYPT_N,
) -> Path:
    """The book's demo orders for C-100/C-200, then generated data."""
    today = today or date.today()
    rng = random.Random(rng_seed)  # Same seed, same data, every time.
    now = datetime.now(timezone.utc)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    create_database(db_path, today=today)  # Book schema + demo orders.
    price = {name: p for name, _, p in PRODUCTS}

    with connect(db_path) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(EXTRA_SCHEMA)
        conn.executemany("INSERT INTO products VALUES (?, ?, ?)", PRODUCTS)

        # 1. Customers and one staff member.
        people = make_people(rng, customers)
        for customer_id, name in people:
            email = name.lower().replace(" ", ".") + "@example.com"
            joined = today - timedelta(days=rng.randint(200, 900))
            conn.execute(
                "INSERT INTO customers VALUES (?, ?, ?, ?, ?)",
                (customer_id, name, email,
                 hash_password(DEMO_CUSTOMER_PASSWORD, n=scrypt_n),
                 joined.isoformat()),
            )  # fmt: skip
        conn.execute(
            "INSERT INTO staff VALUES ('S-1', 'Sam Rivera', "
            "'support@example.com', ?)",
            (hash_password(DEMO_STAFF_PASSWORD, n=scrypt_n),),
        )

        # 2. Fill in the new columns for the book's demo orders.
        for order in conn.execute("SELECT * FROM orders").fetchall():
            placed = today - timedelta(days=2)
            if order["delivered_on"]:
                placed = date.fromisoformat(order["delivered_on"])
                placed -= timedelta(days=4)
            item_price = price[order["item"]]
            shipped = order["status"] != "processing"
            conn.execute(
                "UPDATE orders SET placed_at = ?, total = ?, "
                "tracking_number = ? WHERE id = ?",
                (f"{placed.isoformat()}T15:20:00+00:00",
                 item_price + shipping(item_price),
                 tracking(rng) if shipped else None, order["id"]),
            )  # fmt: skip

        # 3. Two more for Alex: one still cancellable, one to return.
        twenty_min_ago = now - timedelta(minutes=20)
        new_orders = [
            ("ORD-1006", "C-100", "Lumi Smart Bulb (4-pack)", "processing",
             None, 0, "bulb", twenty_min_ago.isoformat(timespec="seconds"),
             29.0 + 5.99, None),
            ("ORD-1007", "C-100", "Aurora ANC Headphones", "delivered",
             (today - timedelta(days=8)).isoformat(), 1, "headphones",
             f"{(today - timedelta(days=12)).isoformat()}T10:05:00+00:00",
             149.0, tracking(rng)),
        ]  # fmt: skip

        # 4. Generated order history for everyone else.
        others = [cid for cid, _ in people if cid != "C-100"]
        first, count = 1008, orders - len(new_orders) - 5
        for number in range(first, first + max(count, 0)):
            new_orders.append(
                make_order(rng, number, rng.choice(others), today)
            )
        conn.executemany(
            "INSERT INTO orders (id, customer_id, item, status, "
            "delivered_on, opened, item_type, placed_at, total, "
            "tracking_number) VALUES (?,?,?,?,?,?,?,?,?,?)",
            new_orders,
        )

        # 5. Past tickets, so the staff desk has a history.
        for i, reason in enumerate(TICKET_REASONS):
            customer_id = others[i * 3 % len(others)]
            order = conn.execute(
                "SELECT id FROM orders WHERE customer_id = ? LIMIT 1",
                (customer_id,),
            ).fetchone()
            created = now - timedelta(days=len(TICKET_REASONS) - i)
            done = i < 5
            conn.execute(
                "INSERT INTO tickets (customer_id, order_id, reason, "
                "created_at, status, resolution, resolved_by, "
                "resolved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (customer_id, order["id"] if order else None, reason,
                 created.isoformat(timespec="seconds"),
                 "resolved" if done else "open",
                 "Contacted the customer and fixed it." if done else None,
                 "Sam Rivera" if done else None,
                 (created + timedelta(hours=5)).isoformat(
                     timespec="seconds") if done else None),
            )  # fmt: skip
    return db_path


# endregion


if __name__ == "__main__":
    from support_web.config import load_settings

    settings = load_settings()
    if settings.db_path.exists() and "--reset" not in sys.argv:
        print(f"{settings.db_path} exists. Use --reset to recreate it.")
    else:
        settings.checkpoints_path.unlink(missing_ok=True)
        print("Database:", seed(settings.db_path))
        print("Customer login: alex.morgan@example.com /",
              DEMO_CUSTOMER_PASSWORD)  # fmt: skip
        print("Staff login:    support@example.com /", DEMO_STAFF_PASSWORD)
