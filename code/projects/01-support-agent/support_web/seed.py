"""Create the web app's database: the book's tables plus realistic data.

uv run python -m support_web.seed          create var/support.db if missing
uv run python -m support_web.seed --reset  delete it and start again

All people, emails, addresses, and orders are fictional. Every demo
account uses the demo passwords below: fine on your laptop, never on a
real server.
"""

import json
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from support_data import create_database

from support_web.db import EXTRA_SCHEMA, SCHEMA_VERSION, connect
from support_web.security import SCRYPT_N, hash_password

DEMO_CUSTOMER_PASSWORD = "northwind-demo"
DEMO_STAFF_PASSWORD = "staff-demo"

# The first four match the product pages in code/data/northwind_docs.
# Only they appear in orders, because the return rule knows their types.
CATALOG = [
    ("Aurora ANC Headphones", "headphones", 149.00, 34, 4.6,
     "Over-ear wireless headphones with active noise cancellation.",
     {"battery": "30 h with ANC, 40 h without", "charging": "USB-C, "
      "10 min = 4 h", "bluetooth": "5.3 multipoint (2 devices)",
      "anc_modes": "Full, Adaptive, Transparency"}, ""),
    ("Pulse In-Ear Earbuds", "earbuds", 59.00, 0, 4.2,
     "True wireless earbuds with a pocket charging case.",
     {"battery": "6 h + 18 h in the case", "water": "IPX4 sweat "
      "resistant", "bluetooth": "5.3"}, ""),
    ("VoltMax 65W Charger", "charger", 39.00, 120, 4.8,
     "Compact two-port USB-C wall charger.",
     {"power": "65 W from one port; 45 W + 20 W with two",
      "standards": "USB Power Delivery, PPS", "in_box": "1 m USB-C "
      "cable, 100 W"}, "USB-C laptops, phones, tablets, Aurora ANC"),
    ("Lumi Smart Bulb (4-pack)", "bulb", 29.00, 58, 4.4,
     "Color-changing Wi-Fi LED bulbs, pack of four.",
     {"wifi": "2.4 GHz only", "power": "9 W (60 W equivalent)",
      "control": "Lumi Home app, smart speakers"}, ""),
    ("Aurora Replacement Ear Cushions", "accessory", 19.00, 40, 4.5,
     "Memory-foam cushions that clip on without tools.",
     {"in_box": "1 pair"}, "Aurora ANC Headphones"),
    ("VoltMax USB-C Cable 2 m", "accessory", 15.00, 200, 4.7,
     "Braided USB-C to USB-C cable rated for 100 W.",
     {"length": "2 m", "power": "100 W"}, "VoltMax 65W Charger, "
     "USB-C laptops and phones"),
    ("Lumi Smart Plug", "smart-home", 19.00, 75, 4.3,
     "Wi-Fi plug with schedules and energy monitoring.",
     {"wifi": "2.4 GHz only", "max_load": "15 A"}, "Lumi Home app"),
    ("Pulse Ear Tips (S/M/L)", "accessory", 9.00, 90, 4.1,
     "Silicone replacement ear tips in three sizes.",
     {"in_box": "3 pairs"}, "Pulse In-Ear Earbuds"),
]  # fmt: skip
PRODUCTS = [(c[0], c[1], c[2]) for c in CATALOG[:4]]

FIRST = """Jordan Taylor Morgan Casey Riley Avery Quinn Jamie Drew Reese
Skyler Rowan Emerson Hayden Parker Sage Dakota Finley Harper Kendall
Logan Micah Noel Peyton Robin Shawn Toni Wren Ari Blake""".split()
LAST = """Nguyen Garcia Okafor Kim Rossi Silva Cohen Murphy Haddad Novak
Patel Mensah Larsen Dubois Tanaka Moreau Kowalski Reyes Bauer
Ibrahim""".split()
STREETS = """Maple Ave|Oak St|Cedar Ln|Pine Rd|Elm St|Lakeview Dr|Birch Way|
Willow Ct|Harbor Blvd|Sunset Ave""".replace("\n", "").split("|")
CITIES = [
    "Portland, OR 97205", "Austin, TX 78701", "Denver, CO 80202",
    "Chicago, IL 60601", "Raleigh, NC 27601", "Toronto, ON M5V 2T6",
    "Vancouver, BC V6B 1A1", "Boston, MA 02108", "Seattle, WA 98101",
]  # fmt: skip
TICKET_REASONS = [
    ("lost_package", "Package shows delivered but never arrived"),
    ("general", "Wants a refund for a damaged charger"),
    ("warranty", "Headphones will not pair after reset"),
    ("general", "Asked to change the shipping address after dispatch"),
    ("price_match", "Price match request from another retailer"),
    ("general", "Bulbs cannot connect to Wi-Fi"),
    ("general", "Return label not received"),
    ("general", "Charged twice for one order"),
]


def shipping(price: float) -> float:
    return 0.0 if price > 50 else 5.99  # Shipping policy: free over $50.


def tracking(rng: random.Random) -> str:
    return "NW" + "".join(rng.choices("0123456789", k=10))


def address(rng: random.Random) -> str:
    street = f"{rng.randint(10, 9800)} {rng.choice(STREETS)}"
    return f"{street}, {rng.choice(CITIES)}"


def stamp(day: date, hour: int = 15, minute: int = 20) -> str:
    return f"{day.isoformat()}T{hour:02d}:{minute:02d}:00+00:00"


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
               ship_to: str, today: date) -> tuple:  # fmt: skip
    item, item_type, price = rng.choice(PRODUCTS)
    days_ago = rng.choices(
        [rng.randint(0, 1), rng.randint(2, 5), rng.randint(6, 150)],
        weights=[1, 2, 12],
    )[0]
    placed = today - timedelta(days=days_ago)
    delivered_on, last_scan = None, None
    if days_ago <= 1:
        status = "processing"
    elif days_ago <= 5:
        status = "in_transit"
        last_scan = stamp(today - timedelta(days=rng.randint(0, 1)), 9)
    else:
        status = "delivered"
        arrived = min(placed + timedelta(days=rng.randint(2, 6)), today)
        delivered_on = arrived.isoformat()
        last_scan = stamp(arrived, 13)
    opened = int(status == "delivered" and rng.random() < 0.6)
    fee = shipping(price)
    return (
        f"ORD-{number}", customer_id, item, status, delivered_on, opened,
        item_type, stamp(placed, rng.randint(8, 21), rng.randint(0, 59)),
        price + fee, None if status == "processing" else tracking(rng),
        ship_to, fee, last_scan,
    )  # fmt: skip


ORDER_COLUMNS = (
    "id, customer_id, item, status, delivered_on, opened, item_type, "
    "placed_at, total, tracking_number, shipping_address, shipping_cost, "
    "last_scan_at"
)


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
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.executemany(
            "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(*c[:6], json.dumps(c[6]), c[7]) for c in CATALOG],
        )

        # 1. Customers and one staff member.
        people = make_people(rng, customers)
        homes = {}
        for customer_id, name in people:
            email = name.lower().replace(" ", ".") + "@example.com"
            joined = today - timedelta(days=rng.randint(200, 900))
            homes[customer_id] = address(rng)
            if customer_id == "C-100":
                homes[customer_id] = "418 Maple Ave, Portland, OR 97205"
            tier = "Plus" if rng.random() < 0.25 else "Member"
            conn.execute(
                "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?)",
                (customer_id, name, email,
                 hash_password(DEMO_CUSTOMER_PASSWORD, n=scrypt_n),
                 joined.isoformat(), homes[customer_id],
                 "Plus" if customer_id == "C-100" else tier),
            )  # fmt: skip
        conn.execute(
            "INSERT INTO staff VALUES ('S-1', 'Sam Rivera', "
            "'support@example.com', ?)",
            (hash_password(DEMO_STAFF_PASSWORD, n=scrypt_n),),
        )

        # 2. Fill in the new columns for the book's demo orders.
        for order in conn.execute("SELECT * FROM orders").fetchall():
            placed = today - timedelta(days=2)
            last_scan = stamp(today - timedelta(days=1), 9)
            if order["delivered_on"]:
                arrived = date.fromisoformat(order["delivered_on"])
                placed, last_scan = (
                    arrived - timedelta(days=4),
                    stamp(arrived, 13),
                )
            fee = shipping(price[order["item"]])
            shipped = order["status"] != "processing"
            conn.execute(
                "UPDATE orders SET placed_at = ?, total = ?, "
                "tracking_number = ?, shipping_address = ?, "
                "shipping_cost = ?, last_scan_at = ? WHERE id = ?",
                (stamp(placed), price[order["item"]] + fee,
                 tracking(rng) if shipped else None,
                 homes.get(order["customer_id"], address(rng)), fee,
                 last_scan if shipped else None, order["id"]),
            )  # fmt: skip

        # 3. Three more for Alex: one still cancellable, one to return,
        # and one stuck in transit (late and no scans for 9 days).
        twenty_min_ago = now - timedelta(minutes=20)
        alex = homes["C-100"]
        new_orders = [
            ("ORD-1006", "C-100", "Lumi Smart Bulb (4-pack)", "processing",
             None, 0, "bulb", twenty_min_ago.isoformat(timespec="seconds"),
             29.0 + 5.99, None, alex, 5.99, None),
            ("ORD-1007", "C-100", "Aurora ANC Headphones", "delivered",
             (today - timedelta(days=8)).isoformat(), 1, "headphones",
             stamp(today - timedelta(days=12), 10, 5), 149.0,
             tracking(rng), alex, 0.0,
             stamp(today - timedelta(days=8), 13)),
            ("ORD-1008", "C-100", "VoltMax 65W Charger", "in_transit",
             None, 0, "charger", stamp(today - timedelta(days=13), 11),
             39.0 + 5.99, tracking(rng), alex, 5.99,
             stamp(today - timedelta(days=9), 7, 40)),
        ]  # fmt: skip

        # 4. Generated order history for everyone else.
        others = [cid for cid, _ in people if cid != "C-100"]
        first, count = 1010, orders - len(new_orders) - 5
        for number in range(first, first + max(count, 0)):
            owner = rng.choice(others)
            new_orders.append(
                make_order(rng, number, owner, homes[owner], today)
            )
        conn.executemany(
            f"INSERT INTO orders ({ORDER_COLUMNS}) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            new_orders,
        )

        # 5. Past tickets, so the staff desk has a history.
        for i, (kind, reason) in enumerate(TICKET_REASONS):
            customer_id = others[i * 3 % len(others)]
            order = conn.execute(
                "SELECT id FROM orders WHERE customer_id = ? LIMIT 1",
                (customer_id,),
            ).fetchone()
            created = now - timedelta(days=len(TICKET_REASONS) - i)
            done = i < 5
            conn.execute(
                "INSERT INTO tickets (customer_id, order_id, reason, "
                "created_at, kind, status, resolution, resolved_by, "
                "resolved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (customer_id, order["id"] if order else None, reason,
                 created.isoformat(timespec="seconds"), kind,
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
