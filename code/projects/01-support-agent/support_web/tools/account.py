"""Account, memory, callback, email, and product-catalog tools."""

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from langchain.tools import ToolRuntime, tool
from pydantic import Field
from support_tools import Customer

from support_web.db import connect, now, rows
from support_web.tools.common import EASTERN

OPEN_HOUR, CLOSE_HOUR = 8, 20  # FAQ: Monday to Friday, 8 a.m. to 8 p.m. ET.
MAX_NOTES = 20


def make_account_tools(db_path: Path):
    @tool
    def get_my_account(runtime: ToolRuntime[Customer]) -> dict:
        """The customer's profile: tier, address, store credit, open
        tickets, booked callbacks, and saved preferences."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            me = dict(
                conn.execute(
                    "SELECT name, email, tier, joined_on, address "
                    "FROM customers WHERE id = ?",
                    (customer_id,),
                ).fetchone()
            )
            me["store_credit"] = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM credits "
                "WHERE customer_id = ?",
                (customer_id,),
            ).fetchone()[0]
            me["open_tickets"] = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, kind, reason FROM tickets WHERE "
                    "customer_id = ? AND status = 'open'",
                    (customer_id,),
                )
            ]
            me["callbacks"] = [
                dict(r)
                for r in conn.execute(
                    "SELECT slot, topic FROM callbacks WHERE "
                    "customer_id = ? AND status = 'booked'",
                    (customer_id,),
                )
            ]
            me["saved_preferences"] = [
                r[0]
                for r in conn.execute(
                    "SELECT note FROM notes WHERE customer_id = ?",
                    (customer_id,),
                )
            ]
        return me

    @tool
    def remember_preference(
        note: Annotated[str, Field(min_length=3, max_length=200)],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Save a lasting preference the customer states, such as "prefers
        email over phone" or "has a MacBook Air M2". Only facts the
        customer said; never payment details or passwords."""
        if re.search(r"\d{12,}|password|cvv|card number", note, re.I):
            return {"saved": False, "reason": "Sensitive data is never "
                    "stored."}  # fmt: skip
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM notes WHERE customer_id = ?",
                (customer_id,),
            ).fetchone()[0]
            if count >= MAX_NOTES:
                return {"saved": False, "reason": "Too many saved notes."}
            conn.execute(
                "INSERT INTO notes (customer_id, note, created_at) "
                "VALUES (?, ?, ?)",
                (customer_id, note.strip(), now()),
            )
        return {"saved": True, "note": note.strip()}

    @tool
    def schedule_callback(
        when: Annotated[
            str,
            Field(
                pattern=r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$",
                description="Eastern Time, 'YYYY-MM-DD HH:MM'",
            ),
        ],
        topic: Annotated[str, Field(min_length=3, max_length=200)],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Book a 30-minute phone call with a person, during support
        hours: Monday to Friday, 8 a.m. to 8 p.m. Eastern Time."""
        slot = datetime.strptime(when, "%Y-%m-%d %H:%M")
        slot = slot.replace(minute=0 if slot.minute < 30 else 30,
                            tzinfo=EASTERN)  # fmt: skip
        now_et = datetime.now(timezone.utc).astimezone(EASTERN)
        problem = None
        if slot < now_et + timedelta(minutes=30):
            problem = "That time is in the past or too soon."
        elif slot > now_et + timedelta(days=14):
            problem = "Callbacks can be booked up to 14 days ahead."
        elif slot.weekday() >= 5:
            problem = "Support is closed on weekends."
        elif not OPEN_HOUR <= slot.hour < CLOSE_HOUR or (
            slot.hour == CLOSE_HOUR - 1 and slot.minute == 30
        ):
            problem = "Calls run from 8:00 a.m. to 7:30 p.m. ET."
        if problem:
            return {
                "booked": False,
                "reason": problem,
                "now_eastern": now_et.strftime("%A %Y-%m-%d %H:%M"),
            }
        with connect(db_path) as conn:
            phone = conn.execute(
                "SELECT name FROM customers WHERE id = ?",
                (runtime.context.customer_id,),
            ).fetchone()
            callback_id = conn.execute(
                "INSERT INTO callbacks (customer_id, slot, topic, "
                "created_at) VALUES (?, ?, ?, ?)",
                (runtime.context.customer_id, slot.isoformat(), topic,
                 now()),
            ).lastrowid  # fmt: skip
        return {
            "booked": True,
            "callback_id": callback_id,
            "for": phone["name"],
            "slot": slot.strftime("%A, %B %d at %I:%M %p ET"),
            "topic": topic,
        }

    @tool
    def email_me_summary(
        subject: Annotated[str, Field(min_length=3, max_length=120)],
        body: Annotated[str, Field(min_length=10, max_length=4000)],
        runtime: ToolRuntime[Customer],
    ) -> dict:
        """Email the customer a summary (RA numbers, steps, ticket IDs).
        It always goes to the email on their account, never elsewhere."""
        customer_id = runtime.context.customer_id
        with connect(db_path) as conn:
            email = conn.execute(
                "SELECT email FROM customers WHERE id = ?", (customer_id,)
            ).fetchone()["email"]
            conn.execute(
                "INSERT INTO outbox (customer_id, to_email, subject, body, "
                "created_at) VALUES (?, ?, ?, ?, ?)",
                (customer_id, email, subject, body, now()),
            )
        return {"sent": True, "to": email, "subject": subject}

    @tool
    def search_products(
        query: Annotated[str, Field(max_length=200)],
        max_price: float | None = None,
    ) -> list[dict]:
        """Search the Northwind catalog: price, stock, rating, specs, and
        what each product works with. Use it for recommendations,
        accessories, and "is it in stock" questions."""
        words = [w for w in re.findall(r"[a-z0-9]+", query.lower())
                 if len(w) > 2]  # fmt: skip
        with connect(db_path) as conn:
            products = rows(conn.execute("SELECT * FROM products"))
        scored = []
        for p in products:
            text = " ".join(
                str(p[k])
                for k in (
                    "item",
                    "item_type",
                    "summary",
                    "specs",
                    "works_with",
                )  # fmt: skip
            ).lower()
            if max_price is not None and p["price"] > max_price:
                continue
            p["specs"] = json.loads(p["specs"])
            p["in_stock"] = p["stock"] > 0
            p["match"] = sum(text.count(w) for w in words)
            scored.append(p)
        # Best matches first; with no match, the best-rated products, so
        # the agent always sees options instead of searching again.
        scored.sort(key=lambda p: (-p["match"], -p["rating"], p["price"]))
        return scored[:5]

    return [
        get_my_account,
        remember_preference,
        schedule_callback,
        email_me_summary,
        search_products,
    ]
