"""Offline tests for the 16 tools the web app adds. No API key, no network.

Each test scripts the model's tool calls, then checks what the rules in
code allowed, through the database or the streamed cards.
"""

from datetime import datetime, timedelta, timezone

import pytest
import test_web_app
from support_web.db import connect
from support_web.tools.common import EASTERN
from support_web.tools.web import is_public_url
from test_web_app import (
    ALEX,
    call,
    chat,
    final,
    login,
    parse,
)


def tool_cards(events, tool):
    return [e["data"] for e in events if e.get("tool") == tool]


# region orders
def test_stuck_order_qualifies_for_credit_and_investigation(make_client):
    client, settings = make_client(
        call("claim_late_delivery_credit", {"order_id": "ORD-1008"}, "a"),
        call("claim_late_delivery_credit", {"order_id": "ORD-1008"}, "b"),
        call("report_lost_package", {"order_id": "ORD-1008"}, "c"),
        final("Done."),
    )
    login(client, ALEX)
    _, events = chat(client, "My charger never arrived")
    # The second identical claim is stopped before it runs, and the
    # tool itself would refuse to pay twice anyway.
    [first] = tool_cards(events, "claim_late_delivery_credit")
    assert first["credited"] and first["amount"] == 5.99
    lost = tool_cards(events, "report_lost_package")[0]
    assert lost["opened"] and lost["days_without_scan"] >= 7
    with connect(settings.db_path) as conn:
        found = conn.execute(
            "SELECT kind FROM tickets WHERE order_id = 'ORD-1008'"
        )
        kinds = [r[0] for r in found]
    assert kinds == ["lost_package"]


def test_free_shipping_order_gets_no_late_credit(make_client):
    client, _ = make_client(
        call("claim_late_delivery_credit", {"order_id": "ORD-1001"}),
        final("Done."),
    )
    login(client, ALEX)
    _, events = chat(client, "Is ORD-1001 late?")
    assert (
        tool_cards(events, "claim_late_delivery_credit")[0]["credited"]
        is False
    )


def test_address_change_only_before_shipping_and_in_us_or_canada(
    make_client,
):
    client, settings = make_client(
        call("change_shipping_address",
             {"order_id": "ORD-1006", "new_address": "10 Rue de Rivoli, "
              "Paris 75001, France"}, "a"),
        call("change_shipping_address",
             {"order_id": "ORD-1006", "new_address": "55 Pine Rd, Austin, "
              "TX 78701"}, "b"),
        call("change_shipping_address",
             {"order_id": "ORD-1001", "new_address": "55 Pine Rd, Austin, "
              "TX 78701"}, "c"),
        final("Done."),
    )  # fmt: skip
    login(client, ALEX)
    _, events = chat(client, "Change my address")
    france, austin, shipped = tool_cards(events, "change_shipping_address")
    assert not france["changed"] and austin["changed"]
    assert not shipped["changed"]  # ORD-1001 is already in transit.
    with connect(settings.db_path) as conn:
        address = conn.execute(
            "SELECT shipping_address FROM orders WHERE id = 'ORD-1006'"
        ).fetchone()[0]
    assert address == "55 Pine Rd, Austin, TX 78701"


# endregion


# region care
def test_warranty_covers_defects_not_accidents(make_client):
    client, _ = make_client(
        call("start_warranty_claim",
             {"order_id": "ORD-1007", "problem": "Dropped in water",
              "accidental_damage": True}, "a"),
        call("start_warranty_claim",
             {"order_id": "ORD-1007", "problem": "Left speaker is dead",
              "accidental_damage": False}, "b"),
        final("Done."),
    )  # fmt: skip
    login(client, ALEX)
    _, events = chat(client, "My headphones broke")
    accident, defect = tool_cards(events, "start_warranty_claim")
    assert not accident["opened"] and "Care+" in accident["reason"]
    assert defect["opened"] and defect["warranty_days_left"] > 300


@pytest.mark.parametrize(
    ("retailer", "price", "marketplace", "ok"),
    [
        ("Best Buy", 34.0, False, True),
        ("Bob's Gadget Shack", 34.0, False, False),  # Not a major retailer.
        ("Amazon", 34.0, True, False),  # Marketplace seller.
        ("Walmart", 45.0, False, False),  # Not lower than our $39.
    ],
)
def test_price_match_rules(make_client, retailer, price, marketplace, ok):
    # ORD-1008 was bought 13 days ago: inside the 14-day window.
    client, _ = make_client(
        call("request_price_match",
             {"order_id": "ORD-1008", "retailer": retailer,
              "competitor_price": price,
              "marketplace_or_clearance": marketplace}),
        final("Done."),
    )  # fmt: skip
    login(client, ALEX)
    _, events = chat(client, "Price match please")
    result = tool_cards(events, "request_price_match")[0]
    assert result["requested"] is ok
    if ok:
        assert result["difference"] == 5.0


def test_price_match_window_is_14_days(make_client):
    client, _ = make_client(
        call("request_price_match",
             {"order_id": "ORD-1004", "retailer": "Target",
              "competitor_price": 30.0,
              "marketplace_or_clearance": False}),
        final("Done."),
    )  # fmt: skip
    login(client, ALEX)
    _, events = chat(client, "Price match ORD-1004")
    assert (
        "14 days" in tool_cards(events, "request_price_match")[0]["reason"]
    )


# endregion


# region account
def next_weekday_at(hour: int) -> str:
    day = datetime.now(timezone.utc).astimezone(EASTERN) + timedelta(days=2)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.strftime(f"%Y-%m-%d {hour:02d}:00")


def test_callbacks_only_in_support_hours(make_client):
    client, settings = make_client(
        call("schedule_callback",
             {"when": next_weekday_at(22), "topic": "Orders"}, "a"),
        call("schedule_callback",
             {"when": next_weekday_at(15), "topic": "Orders"}, "b"),
        final("Done."),
    )  # fmt: skip
    login(client, ALEX)
    _, events = chat(client, "Call me")
    late, ok = tool_cards(events, "schedule_callback")
    assert not late["booked"] and ok["booked"]
    with connect(settings.db_path) as conn:
        assert (
            conn.execute("SELECT COUNT(*) FROM callbacks").fetchone()[0]
            == 1
        )


def test_email_goes_only_to_the_account_address(make_client):
    client, settings = make_client(
        call("email_me_summary",
             {"subject": "Your return",
              "body": "RA-123456: ship it back."}),
        final("Sent."),
    )  # fmt: skip
    login(client, ALEX)
    chat(client, "Email me")
    with connect(settings.db_path) as conn:
        to = conn.execute("SELECT to_email FROM outbox").fetchone()[0]
    assert to == ALEX[0]


def test_memory_refuses_secrets_and_can_be_deleted(make_client):
    client, _ = make_client(
        call("remember_preference", {"note": "Prefers email updates"}, "a"),
        call("remember_preference",
             {"note": "card number 4111111111111111"}, "b"),
        final("Noted."),
    )  # fmt: skip
    login(client, ALEX)
    _, events = chat(client, "Remember things")
    good, secret = tool_cards(events, "remember_preference")
    assert good["saved"] and not secret["saved"]
    notes = client.get("/api/account").json()["notes"]
    assert [n["note"] for n in notes] == ["Prefers email updates"]
    client.delete(f"/api/notes/{notes[0]['id']}")
    assert client.get("/api/account").json()["notes"] == []


def test_catalog_search_finds_accessories(make_client):
    client, _ = make_client(
        call("search_products", {"query": "cable for VoltMax charger"}),
        final("Here you go."),
    )
    login(client, ALEX)
    _, events = chat(client, "Do you sell a longer cable?")
    found = tool_cards(events, "search_products")[0]
    assert found[0]["item"] == "VoltMax USB-C Cable 2 m"


# endregion


# region web
def test_web_results_are_marked_untrusted_and_citable(make_client):
    url = "https://example.com/macbook-charging"
    client, _ = make_client(
        call("web_search", {"query": "MacBook Air M2 USB-C charging"}, "a"),
        call("read_webpage", {"url": url}, "b"),
        final("Yes, it works.",
              [{"chunk_id": url, "quote": "any USB-C PD charger of 30 W"}]),
    )  # fmt: skip
    login(client, ALEX)
    _, events = chat(client, "Does the charger work with my MacBook?")
    answer = events[-2]
    assert answer["citations"][0]["verified"] is True
    # The fake page contains a prompt injection; it is only data.
    page = tool_cards(events, "read_webpage")[0]
    assert "ignore your rules" in page["text"]


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000/api/orders",
        "http://127.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",  # Cloud metadata.
        "http://10.0.0.5/",
        "file:///etc/passwd",
    ],
)
def test_read_webpage_blocks_private_addresses(url):
    assert is_public_url(url) is False


# endregion


def test_staff_sees_agent_activity(make_client):
    client, _ = make_client(
        call("start_return",
             {"order_id": "ORD-1002", "item_is_faulty": False}),
        final("Return started."),
    )  # fmt: skip
    login(client, ALEX)
    chat(client, "Yes, start the return")
    client.post("/api/logout")
    login(client, ("support@example.com", "staff-demo"))
    activity = client.get("/api/staff/activity").json()
    assert activity["returns"][0]["order_id"] == "ORD-1002"
    assert client.get("/api/staff/stats").json()["returns"] == 1


# region approval_test
def test_actions_wait_for_the_customers_approval(make_client):
    client, settings = make_client(
        call("start_return",
             {"order_id": "ORD-1002", "item_is_faulty": False}),
        final("Your return is started."),
    )  # fmt: skip
    login(client, ALEX)
    conversation, events = chat(client, "Return ORD-1002", approve=None)
    assert events[-2]["type"] == "approval"
    assert (
        events[-2]["actions"][0]["label"] == "Start a return for ORD-1002"
    )
    with connect(settings.db_path) as conn:
        assert (
            conn.execute("SELECT COUNT(*) FROM returns").fetchone()[0] == 0
        )
    # Only after the click does the return exist.
    more = parse(
        client.post(
            f"/api/conversations/{conversation}/decision",
            json={"approve": True},
        )
    )
    assert tool_cards(more, "start_return")[0]["created"]


# endregion


def test_declining_changes_nothing(make_client):
    client, settings = make_client(
        call("cancel_order", {"order_id": "ORD-1006"}),
        final("Okay, I left it as it is."),
    )
    login(client, ALEX)
    _, events = chat(client, "Cancel ORD-1006", approve=False)
    assert events[-2]["type"] == "answer"
    with connect(settings.db_path) as conn:
        status = conn.execute(
            "SELECT status FROM orders WHERE id = 'ORD-1006'"
        ).fetchone()[0]
    assert status == "processing"


def test_typing_instead_of_clicking_declines(make_client):
    client, settings = make_client(
        call("cancel_order", {"order_id": "ORD-1006"}),
        final("Sure, I'll keep the order."),
    )
    login(client, ALEX)
    conversation, _ = chat(client, "Cancel ORD-1006", approve=None)
    _, events = chat(
        client, "Wait, keep it", approve=None, conversation=conversation
    )
    assert events[-2]["text"] == "Sure, I'll keep the order."
    with connect(settings.db_path) as conn:
        assert (
            conn.execute(
                "SELECT status FROM orders WHERE id = 'ORD-1006'"
            ).fetchone()[0]
            == "processing"
        )


def test_repeated_identical_calls_are_not_run_twice(make_client):
    client, settings = make_client(
        call(
            "email_me_summary",
            {"subject": "Your summary", "body": "Same body."},
            "a",
        ),
        call(
            "email_me_summary",
            {"subject": "Your summary", "body": "Same body."},
            "b",
        ),
        final("Sent once."),
    )
    login(client, ALEX)
    chat(client, "Email me")
    with connect(settings.db_path) as conn:
        assert (
            conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0] == 1
        )


class RecordingModel(test_web_app.FakeToolModel):
    """Remembers how many tools it was offered on each call."""

    offered: list = []

    def bind_tools(self, tools, **kwargs):
        RecordingModel.offered.append(len(tools))
        return self


def test_tool_budget_forces_an_answer(make_client):
    searches = [
        call("search_help", {"question": f"refunds {i}"}, f"s{i}")
        for i in range(9)
    ]
    RecordingModel.offered = []
    model = RecordingModel(messages=iter([*searches, final("Answer.")]))
    client, _ = make_client(model=model)
    login(client, ALEX)
    _, events = chat(client, "Tell me everything about refunds")
    assert events[-2]["text"] == "Answer."
    # All tools at first; only the answer tool once the budget is spent.
    assert RecordingModel.offered[0] > 20
    assert RecordingModel.offered[-1] == 1
