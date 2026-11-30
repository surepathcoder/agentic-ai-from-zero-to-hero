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
from support_web.db import connect, now, rows

STATIC_DIR = Path(__file__).resolve().parent / "static"
log = logging.getLogger("support")


# region models
class Login(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class ChatMessage(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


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
    from support_agent import make_checkpointer

    from support_web.agent import build_index, build_web_agent, open_store
    from support_web.seed import seed

    if not settings.db_path.exists():
        log.info("No database yet: creating demo data")
        seed(settings.db_path)
    store = open_store(settings.chroma_dir)
    if not store.get(limit=1)["ids"]:
        log.info("Indexed %d help-center chunks", build_index(store))
    conn = await aiosqlite.connect(settings.checkpoints_path)
    # Same safety settings as the book's checkpointer: only our two
    # answer classes may be restored from saved state.
    saver = AsyncSqliteSaver(conn, serde=make_checkpointer().serde)
    model = init_chat_model(settings.model, timeout=60, max_retries=2)
    agent = build_web_agent(model, store, settings.db_path, saver)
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
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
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
                    "SELECT id, order_id, reason, status, resolution, "
                    "created_at FROM tickets WHERE customer_id = ? "
                    "ORDER BY id DESC",
                    (user.id,),
                )
            )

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
                "INSERT INTO conversations VALUES (?, ?, ?, ?, ?)",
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

        async def events():
            # Server-Sent Events: one "data:" line per event.
            async for event in run_turn(
                app.state.agent,
                settings.db_path,
                user.id,
                conversation_id,
                body.text.strip(),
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
        user: User = Depends(staff),
    ) -> list[dict]:
        where = "" if status == "all" else "WHERE t.status = ?"
        with db() as conn:
            return rows(
                conn.execute(
                    "SELECT t.*, c.name AS customer_name, "
                    "c.email AS customer_email FROM tickets t "
                    f"JOIN customers c ON c.id = t.customer_id {where} "
                    "ORDER BY t.id DESC",
                    () if status == "all" else (status,),
                )
            )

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
                "AS open_tickets "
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
            "SELECT id, role, content, citations, verified, escalated, "
            "feedback, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        )
    )
    for m in found:
        m["citations"] = json.loads(m["citations"])
    return found
