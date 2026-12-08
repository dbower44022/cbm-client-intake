"""The set-password links, in the application database (plan § 3, E1).

``password_link`` holds one row per link. Only the SHA-256 hash of the token
is stored, so a copy of the database opens no account. A link is used once:
``use`` closes it in the same statement that checks it, so two submits of one
link cannot both pass. Making a new link for an account closes that account's
open links (``replaced``), so only the newest email works.

One store per process; it borrows the shared pool (``core/store.shared_engine``).
In tests the in-memory twin is ``MemoryPasswordStore`` below.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import Column, DateTime, String, Table, and_, func, select, update

from core.config import Settings
from core.store import metadata, shared_engine

RESET, WELCOME = "reset", "welcome"
USED, REPLACED = "used", "replaced"

password_link = Table(
    "password_link",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("token_hash", String(64), nullable=False, unique=True),
    Column("user_id", String(32), nullable=False, index=True),
    Column("user_name", String(128), nullable=False),
    Column("purpose", String(16), nullable=False),
    Column("email", String(255), nullable=False),
    Column("created_by", String(128)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("closed_at", DateTime(timezone=True)),
    Column("closed_reason", String(16)),
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def hash_token(token: str) -> str:
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def new_token() -> str:
    """43 URL-safe characters, 256 bits."""
    return secrets.token_urlsafe(32)


def _row(token_hash: str, *, user_id: str, user_name: str, purpose: str, email: str,
         created_by: str, lifetime: timedelta, now: datetime) -> dict[str, Any]:
    return {"id": str(uuid.uuid4()), "token_hash": token_hash, "user_id": user_id,
            "user_name": user_name, "purpose": purpose, "email": email,
            "created_by": created_by or None, "created_at": now,
            "expires_at": now + lifetime, "closed_at": None, "closed_reason": None}


def is_open(row: Optional[dict[str, Any]], now: Optional[datetime] = None) -> bool:
    return bool(row) and row.get("closed_at") is None and row["expires_at"] > (now or _now())


class PasswordStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def create(self, *, user_id: str, user_name: str, purpose: str, email: str,
                     created_by: str, lifetime: timedelta,
                     now: Optional[datetime] = None) -> str:
        """A new link for the account; its open links are closed. Returns the token."""
        now = now or _now()
        token = new_token()
        async with self._engine.begin() as conn:
            await conn.execute(update(password_link).where(and_(
                password_link.c.user_id == user_id, password_link.c.closed_at.is_(None)))
                .values(closed_at=now, closed_reason=REPLACED))
            await conn.execute(password_link.insert().values(**_row(
                hash_token(token), user_id=user_id, user_name=user_name, purpose=purpose,
                email=email, created_by=created_by, lifetime=lifetime, now=now)))
        return token

    async def find(self, token: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            got = (await conn.execute(select(password_link).where(
                password_link.c.token_hash == hash_token(token)))).mappings().first()
        return dict(got) if got else None

    async def use(self, token: str, now: Optional[datetime] = None) -> bool:
        """Close an open link. True only for the one caller that closed it."""
        now = now or _now()
        async with self._engine.begin() as conn:
            got = (await conn.execute(update(password_link).where(and_(
                password_link.c.token_hash == hash_token(token),
                password_link.c.closed_at.is_(None),
                password_link.c.expires_at > now))
                .values(closed_at=now, closed_reason=USED)
                .returning(password_link.c.id))).first()
        return got is not None

    async def reopen(self, token: str) -> None:
        """Undo ``use`` when the CRM refused the password, so the person can try again."""
        async with self._engine.begin() as conn:
            await conn.execute(update(password_link).where(and_(
                password_link.c.token_hash == hash_token(token),
                password_link.c.closed_reason == USED))
                .values(closed_at=None, closed_reason=None))

    async def count_since(self, user_id: str, since: datetime) -> int:
        async with self._engine.begin() as conn:
            got = (await conn.execute(select(func.count()).select_from(password_link).where(and_(
                password_link.c.user_id == user_id, password_link.c.created_at >= since)))).scalar()
        return int(got or 0)


class MemoryPasswordStore:
    """The in-memory twin, for tests and for a deployment with no database."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    async def create(self, *, user_id: str, user_name: str, purpose: str, email: str,
                     created_by: str, lifetime: timedelta,
                     now: Optional[datetime] = None) -> str:
        now = now or _now()
        for r in self.rows:
            if r["user_id"] == user_id and r["closed_at"] is None:
                r.update(closed_at=now, closed_reason=REPLACED)
        token = new_token()
        self.rows.append(_row(hash_token(token), user_id=user_id, user_name=user_name,
                              purpose=purpose, email=email, created_by=created_by,
                              lifetime=lifetime, now=now))
        return token

    async def find(self, token: str) -> Optional[dict[str, Any]]:
        h = hash_token(token)
        return next((dict(r) for r in self.rows if r["token_hash"] == h), None)

    async def use(self, token: str, now: Optional[datetime] = None) -> bool:
        now = now or _now()
        h = hash_token(token)
        for r in self.rows:
            if r["token_hash"] == h and is_open(r, now):
                r.update(closed_at=now, closed_reason=USED)
                return True
        return False

    async def reopen(self, token: str) -> None:
        h = hash_token(token)
        for r in self.rows:
            if r["token_hash"] == h and r["closed_reason"] == USED:
                r.update(closed_at=None, closed_reason=None)

    async def count_since(self, user_id: str, since: datetime) -> int:
        return sum(1 for r in self.rows if r["user_id"] == user_id and r["created_at"] >= since)


def make_password_store(settings: Settings) -> Optional[PasswordStore]:
    """A store when a database is configured, else None (no link can be made)."""
    if not settings.store_enabled:
        return None
    return PasswordStore(settings.database_url)
