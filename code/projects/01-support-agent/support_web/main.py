"""The web server: accounts, conversations, streaming chat, staff desk."""

import json
import logging
import secrets
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from support_web import security
from support_web.agent import run_turn
from support_web.config import Settings
from support_web.db import (
    SCHEMA_VERSION,
    connect,
    now,
    rows,
    schema_version,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
log = logging.getLogger("support")


# region models
class Login(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class ChatMessage(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class Decision(BaseModel):
    approve: bool


class Feedback(BaseModel):
    rating: Literal[1, -1]


class Resolve(BaseModel):
    resolution: str = Field(min_length=3, max_length=2000)


@dataclass
class User:
    id: str
    role: str
    name: str


# endregion


# region startup
async def start_agent(settings: Settings):
    """Real model, Chroma index, and SQLite checkpoints (needs API key)."""
    import aiosqlite
    from langchain.chat_models import init_chat_model
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    from support_web.agent import (
        build_index,
        build_web_agent,
        make_web_checkpointer,
        open_store,
    )
    from support_web.seed import seed

    if schema_version(settings.db_path) != SCHEMA_VERSION:
        log.info("No database, or an older demo one: creating demo data")
        settings.checkpoints_path.unlink(missing_ok=True)
        seed(settings.db_path)
    store = open_store(settings.chroma_dir)
    if not store.get(limit=1)["ids"]:
        log.info("Indexed %d help-center chunks", build_index(store))
    conn = await aiosqlite.connect(settings.checkpoints_path)
    # Same safety settings as the book's checkpointer: only our answer
    # classes may be restored from saved state.
    saver = make_web_checkpointer(AsyncSqliteSaver, conn)
    model = init_chat_model(settings.model, timeout=60, max_retries=1)
    fallback = None
    if settings.fallback_model:
        fallback = init_chat_model(settings.fallback_model, timeout=60)
        log.info("Fallback model: %s", settings.fallback_model)
    agent = build_web_agent(
        model, store, settings.db_path, saver, fallback=fallback
    )
    return agent, conn


# endregion


def create_app(settings: Settings, agent=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if agent is not None:  # Tests pass in a fake agent.
            app.state.agent = agent
            yield
            return
        app.state.agent, conn = await start_agent(settings)
        yield
        await conn.close()

    app = FastAPI(title="Northwind Support", lifespan=lifespan)
    limiter = security.RateLimiter(settings.chat_per_minute)
    login_limiter = security.RateLimiter(10)

    def db():
        return connect(settings.db_path)

    # region security
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.url.path.endswith((".html", ".js", ".css", "/")):
            # Revalidate on every load, so a new version shows up at once.
            response.headers["Cache-Control"] = "no-cache"
        return response

    def current_user(request: Request) -> User:
        token = request.cookies.get(security.SESSION_COOKIE)
        with db() as conn:
            found = security.lookup_session(conn, token)
            if found is None:
                raise HTTPException(401, "Please log in.")
            user_id, role = found
            table = "customers" if role == "customer" else "staff"
            row = conn.execute(
                f"SELECT name FROM {table} WHERE id = ?", (user_id,)
            ).fetchone()
        if row is None:
            raise HTTPException(401, "Please log in.")
        return User(user_id, role, row["name"])

    def customer(user: User = Depends(current_user)) -> User:
        if user.role != "customer":
            raise HTTPException(403, "Customers only.")
        return user

    def staff(user: User = Depends(current_user)) -> User:
        if user.role != "staff":
            raise HTTPException(403, "Staff only.")
        return user

    def own_conversation(conn, conversation_id: str, user: User) -> dict:
        row = conn.execute(
            "SELECT * FROM conversations WHERE id = ? AND customer_id = ?",
            (conversation_id, user.id),
        ).fetchone()
        if row is None:  # 404, not 403: don't confirm that it exists.
            raise HTTPException(404, "Conversation not found.")
        return dict(row)

    # endregion

    # region accounts
    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response) -> dict:
        if not login_limiter.allow(request.client.host if request.client
                                   else "local"):  # fmt: skip
            raise HTTPException(429, "Too many attempts. Wait a minute.")
        email = body.email.strip().lower()
        with db() as conn:
            for role, table in (("customer", "customers"),
                                ("staff", "staff")):  # fmt: skip
                row = conn.execute(
                    f"SELECT id, name, password_hash FROM {table} "
                    "WHERE email = ?",
                    (email,),
                ).fetchone()
                if row:
                    break
            stored = row["password_hash"] if row else security.DUMMY_HASH
            if (
                not security.check_password(body.password, stored)
                or not row
            ):
                raise HTTPException(401, "Wrong email or password.")
            token = security.create_session(
                conn, row["id"], role, settings.session_hours
            )
        response.set_cookie(
            security.SESSION_COOKIE,
            token,
            max_age=settings.session_hours * 3600,
            httponly=True,  # JavaScript can't read it.
            samesite="strict",  # Not sent from other sites (CSRF).
            secure=settings.secure_cookies,
        )
        return {"role": role, "name": row["name"]}

    @app.post("/api/logout")
    def logout(request: Request, response: Response) -> dict:
        token = request.cookies.get(security.SESSION_COOKIE)
        if token:
            with db() as conn:
                security.delete_session(conn, token)
        response.delete_cookie(security.SESSION_COOKIE)
        return {"ok": True}

    @app.get("/api/me")
    def me(user: User = Depends(current_user)) -> dict:
        return {"id": user.id, "role": user.role, "name": user.name}

    # endregion

    # region customer
    @app.get("/api/orders")
    def my_orders(user: User = Depends(customer)) -> list[dict]:
        with db() as conn:
            return rows(
                conn.execute(
                    "SELECT id, item, status, placed_at, delivered_on, "
                    "total, tracking_number FROM orders "
                    "WHERE customer_id = ? ORDER BY placed_at DESC",
                    (user.id,),
                )
            )

    @app.get("/api/tickets")
    def my_tickets(user: User = Depends(customer)) -> list[dict]:
        with db() as conn:
            return rows(
                conn.execute(
                    "SELECT id, kind, order_id, reason, status, "
                    "resolution, created_at FROM tickets "
                    "WHERE customer_id = ? ORDER BY id DESC",
                    (user.id,),
                )
            )

    @app.get("/api/account")
    def account(user: User = Depends(customer)) -> dict:
        with db() as conn:
            me = dict(
                conn.execute(
                    "SELECT id, name, email, tier, joined_on, address "
                    "FROM customers WHERE id = ?",
                    (user.id,),
                ).fetchone()
            )
            me["store_credit"] = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM credits "
                "WHERE customer_id = ?",
                (user.id,),
            ).fetchone()[0]
            me["notes"] = rows(
                conn.execute(
                    "SELECT id, note FROM notes WHERE customer_id = ? "
                    "ORDER BY id",
                    (user.id,),
                )
            )
            me["callbacks"] = rows(
                conn.execute(
                    "SELECT id, slot, topic FROM callbacks WHERE "
                    "customer_id = ? AND status = 'booked' ORDER BY slot",
                    (user.id,),
                )
            )
            me["returns"] = rows(
                conn.execute(
                    "SELECT ra_number, order_id, fee, status FROM returns "
                    "WHERE customer_id = ? ORDER BY created_at DESC",
                    (user.id,),
                )
            )
        return me

    @app.delete("/api/notes/{note_id}")
    def forget(note_id: int, user: User = Depends(customer)) -> dict:
        # Customers can see and delete everything the agent remembers.
        with db() as conn:
            deleted = conn.execute(
                "DELETE FROM notes WHERE id = ? AND customer_id = ?",
                (note_id, user.id),
            ).rowcount
        if not deleted:
            raise HTTPException(404, "Note not found.")
        return {"ok": True}

    @app.get("/api/conversations")
    def conversations(user: User = Depends(customer)) -> list[dict]:
        with db() as conn:
            return rows(
                conn.execute(
                    "SELECT id, title, updated_at FROM conversations "
                    "WHERE customer_id = ? ORDER BY updated_at DESC",
                    (user.id,),
                )
            )

    @app.post("/api/conversations")
    def new_conversation(user: User = Depends(customer)) -> dict:
        conversation_id = secrets.token_urlsafe(12)
        with db() as conn:
            conn.execute(
                "INSERT INTO conversations (id, customer_id, title, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (conversation_id, user.id, "New conversation", now(),
                 now()),
            )  # fmt: skip
        return {"id": conversation_id, "title": "New conversation"}

    @app.get("/api/conversations/{conversation_id}/messages")
    def history(
        conversation_id: str, user: User = Depends(customer)
    ) -> list[dict]:
        with db() as conn:
            own_conversation(conn, conversation_id, user)
            return transcript(conn, conversation_id)

    @app.post("/api/conversations/{conversation_id}/messages")
    async def chat(
        conversation_id: str,
        body: ChatMessage,
        user: User = Depends(customer),
    ) -> StreamingResponse:
        if not limiter.allow(user.id):
            raise HTTPException(429, "Too many messages. Wait a minute.")
        with db() as conn:
            convo = own_conversation(conn, conversation_id, user)
            if convo["title"] == "New conversation":
                title = " ".join(body.text.split())[:60]
                conn.execute(
                    "UPDATE conversations SET title = ? WHERE id = ?",
                    (title, conversation_id),
                )

        return stream(user, conversation_id, text=body.text.strip())

    @app.post("/api/conversations/{conversation_id}/decision")
    async def decide(
        conversation_id: str,
        body: Decision,
        user: User = Depends(customer),
    ) -> StreamingResponse:
        """Approve or decline the actions the agent asked to take."""
        with db() as conn:
            convo = own_conversation(conn, conversation_id, user)
        if not convo["pending"]:
            raise HTTPException(409, "Nothing is waiting for approval.")
        return stream(user, conversation_id, approve=body.approve)

    def stream(
        user: User, conversation_id: str, **turn
    ) -> StreamingResponse:
        async def events():
            # Server-Sent Events: one "data:" line per event.
            async for event in run_turn(
                app.state.agent,
                settings.db_path,
                user.id,
                conversation_id,
                **turn,
            ):
                yield f"data: {json.dumps(event)}\n\n"
            yield 'data: {"type": "done"}\n\n'

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    @app.post("/api/messages/{message_id}/feedback")
    def feedback(
        message_id: int, body: Feedback, user: User = Depends(customer)
    ) -> dict:
        with db() as conn:
            updated = conn.execute(
                "UPDATE messages SET feedback = ? WHERE id = ? AND "
                "role = 'assistant' AND conversation_id IN (SELECT id "
                "FROM conversations WHERE customer_id = ?)",
                (body.rating, message_id, user.id),
            ).rowcount
        if not updated:
            raise HTTPException(404, "Message not found.")
        return {"ok": True}

    # endregion

    # region staff
    @app.get("/api/staff/tickets")
    def all_tickets(
        status: Literal["open", "resolved", "all"] = "open",
        kind: str | None = None,
        user: User = Depends(staff),
    ) -> list[dict]:
        where, params = ["1 = 1"], []
        if status != "all":
            where.append("t.status = ?")
            params.append(status)
        if kind:
            where.append("t.kind = ?")
            params.append(kind)
        with db() as conn:
            return rows(
                conn.execute(
                    "SELECT t.*, c.name AS customer_name, "
                    "c.email AS customer_email FROM tickets t "
                    "JOIN customers c ON c.id = t.customer_id WHERE "
                    + " AND ".join(where)
                    + " ORDER BY t.id DESC",
                    params,
                )
            )

    @app.get("/api/staff/activity")
    def activity(user: User = Depends(staff)) -> dict:
        """What the agent did for customers: callbacks, emails, credits."""
        with db() as conn:
            return {
                "callbacks": rows(
                    conn.execute(
                        "SELECT b.*, c.name AS customer_name FROM "
                        "callbacks b JOIN customers c ON c.id = "
                        "b.customer_id ORDER BY b.slot"
                    )
                ),
                "emails": rows(
                    conn.execute(
                        "SELECT * FROM outbox ORDER BY id DESC LIMIT 20"
                    )
                ),
                "credits": rows(
                    conn.execute(
                        "SELECT k.*, c.name AS customer_name "
                        "FROM credits k JOIN customers c "
                        "ON c.id = k.customer_id ORDER BY k.id DESC"
                    )
                ),
                "returns": rows(
                    conn.execute(
                        "SELECT r.*, c.name AS customer_name "
                        "FROM returns r JOIN customers c "
                        "ON c.id = r.customer_id ORDER BY r.created_at DESC"
                    )
                ),
            }

    @app.get("/api/staff/tickets/{ticket_id}")
    def ticket_detail(ticket_id: int, user: User = Depends(staff)) -> dict:
        with db() as conn:
            ticket = conn.execute(
                "SELECT t.*, c.name AS customer_name, "
                "c.email AS customer_email FROM tickets t JOIN customers c "
                "ON c.id = t.customer_id WHERE t.id = ?",
                (ticket_id,),
            ).fetchone()
            if ticket is None:
                raise HTTPException(404, "Ticket not found.")
            ticket = dict(ticket)
            order = conn.execute(
                "SELECT * FROM orders WHERE id = ?", (ticket["order_id"],)
            ).fetchone()
            messages = (
                transcript(conn, ticket["conversation_id"])
                if ticket["conversation_id"]
                else []
            )
        return {
            "ticket": ticket,
            "order": dict(order) if order else None,
            "messages": messages,
        }

    @app.post("/api/staff/tickets/{ticket_id}/resolve")
    def resolve(
        ticket_id: int, body: Resolve, user: User = Depends(staff)
    ) -> dict:
        with db() as conn:
            updated = conn.execute(
                "UPDATE tickets SET status = 'resolved', resolution = ?, "
                "resolved_by = ?, resolved_at = ? "
                "WHERE id = ? AND status = 'open'",
                (body.resolution, user.name, now(), ticket_id),
            ).rowcount
        if not updated:
            raise HTTPException(409, "Ticket is not open.")
        return {"ok": True}

    @app.get("/api/staff/stats")
    def stats(user: User = Depends(staff)) -> dict:
        with db() as conn:
            row = conn.execute(
                "SELECT "
                "(SELECT COUNT(*) FROM conversations) AS conversations, "
                "COUNT(*) AS answers, "
                "COALESCE(SUM(escalated), 0) AS escalated, "
                "COUNT(verified) AS with_citations, "
                "COALESCE(SUM(verified), 0) AS verified, "
                "COALESCE(SUM(feedback = 1), 0) AS helpful, "
                "COALESCE(SUM(feedback = -1), 0) AS not_helpful, "
                "CAST(AVG(latency_ms) AS INTEGER) AS avg_latency_ms, "
                "(SELECT COUNT(*) FROM tickets WHERE status = 'open') "
                "AS open_tickets, "
                "(SELECT COUNT(*) FROM returns) AS returns, "
                "(SELECT COUNT(*) FROM callbacks) AS callbacks, "
                "(SELECT COALESCE(SUM(amount), 0) FROM credits) AS credits "
                "FROM messages WHERE role = 'assistant'"
            ).fetchone()
        return dict(row)

    # endregion

    @app.get("/healthz")
    def health() -> dict:
        return {"ok": True}

    @app.get("/")
    def home() -> RedirectResponse:
        return RedirectResponse("/login.html")

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True))
    return app


def transcript(conn, conversation_id: str) -> list[dict]:
    found = rows(
        conn.execute(
            "SELECT id, role, content, citations, cards, suggestions, "
            "verified, escalated, feedback, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        )
    )
    for m in found:
        for key in ("citations", "cards", "suggestions"):
            m[key] = json.loads(m[key])
    return found
