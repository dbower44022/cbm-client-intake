"""What the central system keeps about each chapter (prds/central-services-plan.md
CS5, CS6).

- ``central_chapter``: one row per chapter. Identity (name, abbreviation, short
  name), status (enrolling, active, suspended, left), the application's and the
  CRM's web addresses, support contacts, the enrollment and token state, and
  what the chapter's last request said: its version, release tag and API
  version, and when it was heard.

Codes and tokens are never stored, only their SHA-256 hashes
(``core.enrollment.digest``): the live code's, the live token's, the last used
code's (so a second use is refused as used, not as unknown) and the revoked
token's (so a revoked chapter is told so, with its status, not "not known").

Real configuration, never training data: the sandbox reset keeps it
(``core/sandbox_reset.KEEP_TABLES``). One store per process; it borrows the
shared pool. The in-memory twin for tests is ``tests/central_fakes.MemoryChapterStore``.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column, DateTime, Index, String, Table, Text, or_, select, update

from core.config import Settings
from core.store import metadata, shared_engine

central_chapter = Table(
    "central_chapter",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("name", String(120), nullable=False),
    Column("abbreviation", String(16), nullable=False, server_default=""),
    Column("short_name", String(60), nullable=False, server_default=""),
    Column("status", String(16), nullable=False, server_default="enrolling"),
    Column("app_url", Text, nullable=False, server_default=""),
    Column("crm_url", Text, nullable=False, server_default=""),
    Column("support_contacts", Text, nullable=False, server_default="[]"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", String(255), nullable=False, server_default=""),
    Column("updated_at", DateTime(timezone=True)),
    Column("enroll_code_hash", String(64)),
    Column("enroll_expires_at", DateTime(timezone=True)),
    Column("enroll_issued_at", DateTime(timezone=True)),
    Column("enroll_issued_by", String(255), nullable=False, server_default=""),
    Column("used_code_hash", String(64)),
    Column("token_hash", String(64)),
    Column("enrolled_at", DateTime(timezone=True)),
    Column("revoked_token_hash", String(64)),
    Column("revoked_at", DateTime(timezone=True)),
    Column("revoked_by", String(255), nullable=False, server_default=""),
    Column("last_version", String(32), nullable=False, server_default=""),
    Column("last_release_tag", String(64), nullable=False, server_default=""),
    Column("last_api_version", String(16), nullable=False, server_default=""),
    Column("last_heard_at", DateTime(timezone=True)),
    Index("ix_central_chapter_token", "token_hash"),
    Index("ix_central_chapter_code", "enroll_code_hash"),
    Index("ix_central_chapter_used", "used_code_hash"),
    Index("ix_central_chapter_revoked", "revoked_token_hash"),
)

#: The columns an administrator edits (Edit), as stored.
EDITABLE = ("name", "abbreviation", "short_name", "app_url", "crm_url", "support_contacts")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _row(r: Any) -> dict[str, Any]:
    d = dict(r)
    try:
        d["support_contacts"] = json.loads(d.get("support_contacts") or "[]")
    except ValueError:
        d["support_contacts"] = []
    return d


def _stored(values: dict[str, Any]) -> dict[str, Any]:
    out = dict(values)
    if "support_contacts" in out and not isinstance(out["support_contacts"], str):
        out["support_contacts"] = json.dumps(out["support_contacts"])
    return out


class ChapterStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def create(self, values: dict[str, Any], created_by: str = "",
                     now: Optional[datetime] = None) -> dict[str, Any]:
        row = {"id": str(uuid.uuid4()), "created_at": now or _now(), "created_by": created_by,
               "status": "enrolling", **_stored(values)}
        async with self._engine.begin() as conn:
            await conn.execute(central_chapter.insert().values(**row))
        return await self.get(row["id"])  # type: ignore[return-value]

    async def get(self, chapter_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_chapter).where(
                central_chapter.c.id == chapter_id))).mappings().first()
        return _row(r) if r else None

    async def list(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_chapter).order_by(
                central_chapter.c.name))).mappings().all()
        return [_row(r) for r in rows]

    async def find(self, column: str, value: str) -> Optional[dict[str, Any]]:
        """The chapter whose hash ``column`` holds ``value``: one of the four
        hash columns."""
        if column not in ("token_hash", "enroll_code_hash", "used_code_hash", "revoked_token_hash"):
            raise ValueError(column)
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_chapter).where(
                central_chapter.c[column] == value))).mappings().first()
        return _row(r) if r else None

    async def update(self, chapter_id: str, values: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(central_chapter).where(
                central_chapter.c.id == chapter_id).values(**_stored(values)))

    async def enroll(self, chapter_id: str, code_hash: str, token_hash: str,
                     now: Optional[datetime] = None) -> bool:
        """Trade the live code for a token, once: False when another request
        took the code first."""
        when = now or _now()
        async with self._engine.begin() as conn:
            res = await conn.execute(update(central_chapter).where(
                central_chapter.c.id == chapter_id,
                central_chapter.c.enroll_code_hash == code_hash).values(
                token_hash=token_hash, enrolled_at=when, status="active",
                used_code_hash=code_hash, enroll_code_hash=None, enroll_expires_at=None,
                revoked_token_hash=None, updated_at=when))
        return bool(res.rowcount)

    async def heard(self, chapter_id: str, version: str, release_tag: str, api_version: str,
                    now: Optional[datetime] = None) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(central_chapter).where(
                central_chapter.c.id == chapter_id).values(
                last_version=version[:32], last_release_tag=release_tag[:64],
                last_api_version=api_version[:16], last_heard_at=now or _now()))

    async def name_taken(self, name: str, abbreviation: str, but: str = "") -> Optional[str]:
        """The field already used by another chapter, if any."""
        conds = [central_chapter.c.name.ilike(name)]
        if abbreviation:
            conds.append(central_chapter.c.abbreviation.ilike(abbreviation))
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_chapter).where(or_(*conds)))).mappings().all()
        for r in rows:
            if r["id"] == but:
                continue
            return "name" if r["name"].lower() == name.lower() else "abbreviation"
        return None


_stores: dict[str, ChapterStore] = {}
#: A test sets this to an in-memory store.
_override: Optional[Any] = None


def chapter_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = ChapterStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _override
    _override = store
