"""What a chapter's application keeps about its link to the central system
(prds/central-services-plan.md CS5).

- ``central_link``: one row, id ``central``. The central system's address the
  token came from, the token itself **encrypted** with ``APP_ENCRYPTION_KEY``
  (never plain), when the chapter enrolled, what the central system last said
  (the chapter's name and status there, and when it last heard from us), and
  the last attempt's result in words. ``spent_code_hash`` is the hash of the
  last enrollment code sent, accepted or refused, so a code that cannot be
  cleared (one set in the environment) is never sent twice.

- ``reporting_report`` (phase 3): the chapter's queue of reports, saved before
  anything is sent (CS20). The screenshot is deleted once delivered.

The key rotation script re-locks the token (``scripts/rotate_encryption_key.py``).
The sandbox reset keeps the row (``core/sandbox_reset.KEEP_TABLES``). In tests
the in-memory twin is ``tests/central_fakes.MemoryLinkStore``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Column, DateTime, Integer, LargeBinary, String, Table, Text, select, update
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


# --- phase 3: the chapter's queue of reports (CS20) -----------------------------------------

reporting_report = Table(
    "reporting_report",
    metadata,
    # The report's id, sent to the central system as ``reportId``: a report
    # delivered twice is stored there once.
    Column("id", String(36), primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("user_id", String(64), nullable=False),
    Column("user_name", String(255), nullable=False, server_default=""),
    # Everything the central system receives but the screenshot, as JSON.
    Column("payload", Text, nullable=False),
    # Deleted once the central system has accepted the report (CS20).
    Column("screenshot", LargeBinary),
    Column("screenshot_type", String(32), nullable=False, server_default=""),
    # waiting, delivered, or refused (the central system will never take it).
    Column("status", String(16), nullable=False, server_default="waiting"),
    Column("attempts", Integer, nullable=False, server_default="0"),
    Column("next_attempt_at", DateTime(timezone=True), nullable=False),
    Column("last_error", Text, nullable=False, server_default=""),
    Column("delivered_at", DateTime(timezone=True)),
    Column("central_reference", String(16), nullable=False, server_default=""),
    # When the stuck-report alert named it, so it is named once.
    Column("alerted_at", DateTime(timezone=True)),
)


class QueueStore:
    """Postgres store of the chapter's reports waiting to be sent."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def add(self, row: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(reporting_report.insert().values(**row))

    async def get(self, report_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(reporting_report).where(
                reporting_report.c.id == report_id))).mappings().first()
        return dict(r) if r else None

    async def claim_due(self, now: datetime, lease_until: datetime, limit: int = 20,
                        report_id: str = "", every: bool = False) -> list[dict[str, Any]]:
        """Waiting reports due now (or every waiting one), each leased until
        ``lease_until`` so a second process (the web's immediate try, another
        worker) skips them while one is sending."""
        t = reporting_report
        pick = select(t.c.id).where(t.c.status == "waiting")
        if not every:
            pick = pick.where(t.c.next_attempt_at <= now)
        if report_id:
            pick = pick.where(t.c.id == report_id)
        pick = pick.order_by(t.c.created_at).limit(limit).with_for_update(skip_locked=True)
        async with self._engine.begin() as conn:
            rows = (await conn.execute(update(t).where(t.c.id.in_(pick.scalar_subquery()))
                                       .values(next_attempt_at=lease_until)
                                       .returning(*t.c))).mappings().all()
        return [dict(r) for r in rows]

    async def update(self, report_id: str, **values: Any) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(reporting_report).where(
                reporting_report.c.id == report_id).values(**values))

    async def stuck(self, before: datetime) -> list[dict[str, Any]]:
        """Waiting reports saved before ``before`` that no alert has named."""
        t = reporting_report
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(t.c.id, t.c.created_at, t.c.user_name, t.c.attempts,
                                              t.c.last_error, t.c.status).where(
                t.c.status.in_(("waiting", "refused")), t.c.created_at < before,
                t.c.alerted_at.is_(None)).order_by(t.c.created_at))).mappings().all()
        return [dict(r) for r in rows]

    async def waiting(self) -> int:
        from sqlalchemy import func

        async with self._engine.begin() as conn:
            return int((await conn.execute(select(func.count()).select_from(reporting_report).where(
                reporting_report.c.status == "waiting"))).scalar() or 0)


_queues: dict[str, QueueStore] = {}
_queue_override: Optional[Any] = None


def queue_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _queue_override is not None:
        return _queue_override
    if not settings.store_enabled:
        return None
    store = _queues.get(settings.database_url)
    if store is None:
        store = _queues[settings.database_url] = QueueStore(settings.database_url)
    return store


def use_queue(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _queue_override
    _queue_override = store


def utc(stamp: Optional[datetime]) -> Optional[str]:
    return stamp.isoformat() if stamp else None
