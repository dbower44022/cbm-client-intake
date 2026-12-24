"""What a chapter's application keeps about its link to the central system
(prds/central-services-plan.md CS5).

- ``central_link``: one row for each connection (``core/config.py``
  ``central_modes``, prds/169-central-modes-plan.md). Id ``central``
  (:data:`FIRST`) is the connection every chapter has; id ``production``
  (:data:`PRODUCTION`) is the second one, held only by an application that is
  itself a central system. Each row holds the central system's address the
  token came from, the token itself **encrypted** with ``APP_ENCRYPTION_KEY``
  (never plain), when the chapter enrolled, what the central system last said
  (the chapter's name and status there, and when it last heard from us), and
  the last attempt's result in words. ``spent_code_hash`` is the hash of the
  last enrollment code sent, accepted or refused, so a code that cannot be
  cleared (one set in the environment) is never sent twice.

- ``reporting_report`` (phase 3): the chapter's queue of reports, saved before
  anything is sent (CS20). ``destination`` is the connection the report goes
  by, decided when it is saved and never changed. The screenshot is deleted
  once delivered.

The key rotation script re-locks every row's token
(``scripts/rotate_encryption_key.py``). The sandbox reset keeps both tables
(``core/sandbox_reset.KEEP_TABLES``). In tests
the in-memory twin is ``tests/central_fakes.MemoryLinkStore``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Column, DateTime, Integer, LargeBinary, String, Table, Text, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import metadata, shared_engine

#: The two connections: each is a ``central_link`` row's id and a report's
#: ``destination``. The first is the one every chapter has, whatever central
#: system it is enrolled at; on the Association that is its own test copy.
FIRST = "central"
PRODUCTION = "production"
CONNECTIONS = (FIRST, PRODUCTION)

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


def connection_of(store: Any) -> str:
    """The connection a link store holds. The token and the connection travel
    together, so no caller can pair one connection's token with the other's
    settings."""
    return getattr(store, "connection", FIRST)


class LinkStore:
    """Postgres store of one connection's row."""

    def __init__(self, database_url: str, connection: str = FIRST) -> None:
        if connection not in CONNECTIONS:
            raise ValueError(f"not a connection: {connection!r}")
        self._engine = shared_engine(database_url)
        self.connection = connection

    async def get(self) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_link).where(
                central_link.c.id == self.connection))).mappings().first()
        return dict(r) if r else None

    async def save(self, **values: Any) -> None:
        unknown = set(values) - set(COLUMNS)
        if unknown:
            raise ValueError(f"not a central_link column: {sorted(unknown)}")
        stmt = pg_insert(central_link).values(id=self.connection, **values)
        stmt = stmt.on_conflict_do_update(index_elements=["id"], set_=values) if values else \
            stmt.on_conflict_do_nothing(index_elements=["id"])
        async with self._engine.begin() as conn:
            await conn.execute(stmt)


_stores: dict[tuple[str, str], LinkStore] = {}
_overrides: dict[str, Any] = {}


def link_store(settings: Settings, connection: str = FIRST):
    """One store per process and connection when a database is configured,
    else None. Without a connection named, the first: release notes and the
    shared courses read that one and no other."""
    if connection not in CONNECTIONS:
        raise ValueError(f"not a connection: {connection!r}")
    if connection in _overrides:
        return _overrides[connection]
    if not settings.store_enabled:
        return None
    key = (settings.database_url, connection)
    store = _stores.get(key)
    if store is None:
        store = _stores[key] = LinkStore(settings.database_url, connection)
    return store


def use(store: Optional[Any], connection: str = FIRST) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    if store is None:
        _overrides.pop(connection, None)
    else:
        _overrides[connection] = store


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
    # The connection it goes by, and only that one. A row from before
    # revision 0078 goes by the first.
    Column("destination", String(16), nullable=False, server_default=FIRST),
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
                        report_id: str = "", every: bool = False,
                        destination: str = FIRST) -> list[dict[str, Any]]:
        """Waiting reports for ``destination`` due now (or every waiting one),
        each leased until
        ``lease_until`` so a second process (the web's immediate try, another
        worker) skips them while one is sending."""
        t = reporting_report
        pick = select(t.c.id).where(t.c.status == "waiting", t.c.destination == destination)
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
        if "destination" in values:
            raise ValueError("a report's destination is decided when it is saved")
        async with self._engine.begin() as conn:
            await conn.execute(update(reporting_report).where(
                reporting_report.c.id == report_id).values(**values))

    async def stuck(self, before: datetime) -> list[dict[str, Any]]:
        """Waiting reports saved before ``before`` that no alert has named."""
        t = reporting_report
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(t.c.id, t.c.created_at, t.c.user_name, t.c.attempts,
                                              t.c.last_error, t.c.status, t.c.destination).where(
                t.c.status.in_(("waiting", "refused")), t.c.created_at < before,
                t.c.alerted_at.is_(None)).order_by(t.c.created_at))).mappings().all()
        return [dict(r) for r in rows]

    async def waiting(self, destination: str = "") -> int:
        """How many wait: all, or those for one ``destination``."""
        from sqlalchemy import func

        pick = select(func.count()).select_from(reporting_report).where(
            reporting_report.c.status == "waiting")
        if destination:
            pick = pick.where(reporting_report.c.destination == destination)
        async with self._engine.begin() as conn:
            return int((await conn.execute(pick)).scalar() or 0)

    async def waiting_for(self, user_id: str) -> list[dict[str, Any]]:
        """One member's reports not yet accepted by the central system
        (waiting or refused), oldest first: *My reports* shows them as
        "waiting to send" (CS20)."""
        t = reporting_report
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(t.c.id, t.c.created_at, t.c.payload, t.c.status, t.c.attempts,
                                              t.c.last_error, t.c.destination).where(
                t.c.user_id == user_id, t.c.status.in_(("waiting", "refused"))).order_by(
                t.c.created_at))).mappings().all()
        return [dict(r) for r in rows]


# --- phase 5: the member's dismissed report Reminders (UI-19) -------------------------------

#: One row per member per dismissed Reminder. ``key`` names the change that
#: raised it (a message id, a question, or a report's milestone), so a newer
#: change raises the Reminder again (UI-19: "It comes back only for a new
#: reason").
reporting_dismissal = Table(
    "reporting_dismissal",
    metadata,
    Column("user_id", String(64), primary_key=True),
    Column("key", String(200), primary_key=True),
    Column("at", DateTime(timezone=True), nullable=False),
)


class DismissalStore:
    """Postgres store of the Reminders each member has dismissed."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def keys(self, user_id: str) -> set[str]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(reporting_dismissal.c.key).where(
                reporting_dismissal.c.user_id == user_id))).all()
        return {r[0] for r in rows}

    async def add(self, user_id: str, key: str, at: datetime) -> None:
        stmt = pg_insert(reporting_dismissal).values(user_id=user_id, key=key[:200], at=at)
        async with self._engine.begin() as conn:
            await conn.execute(stmt.on_conflict_do_nothing(index_elements=["user_id", "key"]))


_dismissals: dict[str, DismissalStore] = {}
_dismissal_override: Optional[Any] = None


def dismissal_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _dismissal_override is not None:
        return _dismissal_override
    if not settings.store_enabled:
        return None
    store = _dismissals.get(settings.database_url)
    if store is None:
        store = _dismissals[settings.database_url] = DismissalStore(settings.database_url)
    return store


def use_dismissals(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _dismissal_override
    _dismissal_override = store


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
