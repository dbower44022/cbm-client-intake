"""What a chapter's application keeps about its link to the central system
(prds/central-services-plan.md CS5).

- ``central_link``: one row, id ``central``. The central system's address the
  token came from, the token itself **encrypted** with ``APP_ENCRYPTION_KEY``
  (never plain), when the chapter enrolled, what the central system last said
  (the chapter's name and status there, and when it last heard from us), and
  the last attempt's result in words. ``spent_code_hash`` is the hash of the
  last enrollment code sent, accepted or refused, so a code that cannot be
  cleared (one set in the environment) is never sent twice.

The key rotation script re-locks the token (``scripts/rotate_encryption_key.py``).
The sandbox reset keeps the row (``core/sandbox_reset.KEEP_TABLES``). In tests
the in-memory twin is ``tests/central_fakes.MemoryLinkStore``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Column, DateTime, String, Table, Text, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import metadata, shared_engine

ROW_ID = "central"

central_link = Table(
    "central_link",
    metadata,
    Column("id", String(16), primary_key=True),
    Column("central_url", Text, nullable=False, server_default=""),
    Column("token", Text, nullable=False, server_default=""),
    Column("enrolled_at", DateTime(timezone=True)),
    Column("chapter_name", String(120), nullable=False, server_default=""),
    Column("chapter_status", String(16), nullable=False, server_default=""),
    Column("central_api_version", String(16), nullable=False, server_default=""),
    Column("heard_at", DateTime(timezone=True)),
    Column("attempt_at", DateTime(timezone=True)),
    Column("result", String(16), nullable=False, server_default=""),
    Column("message", Text, nullable=False, server_default=""),
    Column("spent_code_hash", String(64)),
)

COLUMNS = tuple(c.name for c in central_link.columns if c.name != "id")


class LinkStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def get(self) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_link).where(
                central_link.c.id == ROW_ID))).mappings().first()
        return dict(r) if r else None

    async def save(self, **values: Any) -> None:
        unknown = set(values) - set(COLUMNS)
        if unknown:
            raise ValueError(f"not a central_link column: {sorted(unknown)}")
        stmt = pg_insert(central_link).values(id=ROW_ID, **values)
        stmt = stmt.on_conflict_do_update(index_elements=["id"], set_=values) if values else \
            stmt.on_conflict_do_nothing(index_elements=["id"])
        async with self._engine.begin() as conn:
            await conn.execute(stmt)


_stores: dict[str, LinkStore] = {}
_override: Optional[Any] = None


def link_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = LinkStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _override
    _override = store


def utc(stamp: Optional[datetime]) -> Optional[str]:
    return stamp.isoformat() if stamp else None
