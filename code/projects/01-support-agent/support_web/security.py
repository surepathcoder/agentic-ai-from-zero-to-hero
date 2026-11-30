"""Passwords, sessions, and rate limits."""

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

SESSION_COOKIE = "nw_session"
SCRYPT_N = 2**14  # Cost factor. Higher is slower to crack (and to log in).


# region passwords
def hash_password(password: str, n: int = SCRYPT_N) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode(), salt=salt, n=n, r=8, p=1, dklen=32
    )
    return f"scrypt${n}${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    _, n, salt, expected = stored.split("$")
    digest = hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=int(n),
        r=8,
        p=1,
        dklen=32,
    )
    return hmac.compare_digest(digest.hex(), expected)


# Checked when the email is unknown, so a wrong email takes as long as a
# wrong password and attackers can't discover which emails have accounts.
DUMMY_HASH = hash_password(secrets.token_hex(8))
# endregion


# region sessions
def _token_hash(token: str) -> str:
    # Only a hash is stored: a leaked database can't be used to log in.
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(conn, user_id: str, role: str, hours: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=hours)
    conn.execute(
        "INSERT INTO sessions VALUES (?, ?, ?, ?)",
        (_token_hash(token), user_id, role, expires.isoformat()),
    )
    return token


def lookup_session(conn, token: str | None) -> tuple[str, str] | None:
    if not token:
        return None
    row = conn.execute(
        "SELECT user_id, role, expires_at FROM sessions "
        "WHERE token_hash = ?",
        (_token_hash(token),),
    ).fetchone()
    if row is None:
        return None
    if datetime.fromisoformat(row["expires_at"]) < datetime.now(
        timezone.utc
    ):
        delete_session(conn, token)
        return None
    return row["user_id"], row["role"]


def delete_session(conn, token: str) -> None:
    conn.execute(
        "DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),)
    )


# endregion


# region rate_limit
class RateLimiter:
    """At most `limit` events per key in any 60-second window.

    In memory, so it is per process. With several servers, use Redis as
    in Chapter 35.
    """

    def __init__(self, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self.events: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        stamps, cutoff = self.events[key], time.monotonic() - self.window
        while stamps and stamps[0] < cutoff:
            stamps.popleft()
        if len(stamps) >= self.limit:
            return False
        stamps.append(time.monotonic())
        return True


# endregion
