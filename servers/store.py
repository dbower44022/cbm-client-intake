"""What Server Administration keeps in the application database
(prds/server-admin-plan.md § 4.3).

- ``server``: one row per enrolled server — its name, the agent token's hash
  (never the token), the one-time enrollment code's hash while it lasts, the
  latest reading and when it came, and the silence alarm's state.
- ``server_reading``: one row per report, the reading as JSON. Kept 7 days
  (SA6).
- ``server_reading_hourly``: hourly averages and maxima. Kept one year (SA6).
- ``server_action``: one row per action (phase 3). Never deleted.

- ``server_cloud``: what the worker last read from the DigitalOcean API, one
  row per key (phase 2).

Real servers, never training data, so the sandbox reset keeps all five
(``core/sandbox_reset.KEEP_TABLES``). One store per process; it borrows the
shared pool. In tests the in-memory twin is ``tests/servers_fakes.MemoryServerStore``.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import (Column, DateTime, Index, String, Table, Text, and_, delete, func,
                        select, update)
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import metadata, shared_engine

server = Table(
    "server",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("name", String(120), nullable=False),
    Column("droplet_id", String(32), nullable=False, server_default=""),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", String(255), nullable=False, server_default=""),
    Column("enroll_code_hash", String(64)),
    Column("enroll_expires_at", DateTime(timezone=True)),
    Column("token_hash", String(64)),
    Column("enrolled_at", DateTime(timezone=True)),
    Column("removed_at", DateTime(timezone=True)),
    Column("last_report_at", DateTime(timezone=True)),
    Column("agent_version", String(32), nullable=False, server_default=""),
    Column("last_reading", Text, nullable=False, server_default="{}"),
    Column("last_errors", Text, nullable=False, server_default="[]"),
    Column("silence_alerted_at", DateTime(timezone=True)),
    Column("alert_state", Text, nullable=False, server_default="{}"),
    Column("silence_hold_until", DateTime(timezone=True)),
    Index("ix_server_token", "token_hash"),
    Index("ix_server_code", "enroll_code_hash"),
)

server_reading = Table(
    "server_reading",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("server_id", String(36), nullable=False),
    Column("taken_at", DateTime(timezone=True), nullable=False),
    Column("reading", Text, nullable=False),
    Index("ix_server_reading_server", "server_id", "taken_at"),
)

server_reading_hourly = Table(
    "server_reading_hourly",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("server_id", String(36), nullable=False),
    Column("hour", DateTime(timezone=True), nullable=False),
    Column("figures", Text, nullable=False),
    Index("ix_server_hourly_server", "server_id", "hour", unique=True),
)

server_cloud = Table(
    "server_cloud",
    metadata,
    Column("key", String(64), primary_key=True),
    Column("value", Text, nullable=False),
    Column("read_at", DateTime(timezone=True), nullable=False),
)

server_action = Table(
    "server_action",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("server_id", String(36), nullable=False),
    Column("action", String(64), nullable=False),
    Column("params", Text, nullable=False, server_default="{}"),
    Column("asked_by", String(255), nullable=False, server_default=""),
    Column("asked_at", DateTime(timezone=True), nullable=False),
    Column("snapshot_id", String(64), nullable=False, server_default=""),
    Column("state", String(16), nullable=False, server_default="waiting"),
    Column("finished_at", DateTime(timezone=True)),
    Column("output", Text, nullable=False, server_default=""),
    Column("step_at", DateTime(timezone=True)),
    Column("do_action_id", String(32), nullable=False, server_default=""),
    Column("dump_path", Text, nullable=False, server_default=""),
    Index("ix_server_action_server", "server_id", "asked_at"),
)

READING_DAYS = 7
HOURLY_DAYS = 365


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _server(r: Any) -> dict[str, Any]:
    d = dict(r)
    for key, empty in (("last_reading", {}), ("last_errors", []), ("alert_state", {})):
        try:
            d[key] = json.loads(d.get(key) or json.dumps(empty))
        except ValueError:
            d[key] = empty
    return d


def _action(r: Any) -> dict[str, Any]:
    d = dict(r)
    try:
        d["params"] = json.loads(d.get("params") or "{}")
    except ValueError:
        d["params"] = {}
    return d


class ServerStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def create_server(self, name: str, code_hash: str, expires_at: datetime,
                            created_by: str = "", now: Optional[datetime] = None) -> dict[str, Any]:
        row = {"id": str(uuid.uuid4()), "name": name, "created_at": now or _now(),
               "created_by": created_by, "enroll_code_hash": code_hash,
               "enroll_expires_at": expires_at}
        async with self._engine.begin() as conn:
            await conn.execute(server.insert().values(**row))
        return await self.get_server(row["id"])  # type: ignore[return-value]

    async def get_server(self, server_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(server).where(server.c.id == server_id))).mappings().first()
        return _server(r) if r else None

    async def list_servers(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(server).where(server.c.removed_at.is_(None))
                                       .order_by(server.c.name))).mappings().all()
        return [_server(r) for r in rows]

    async def find_by_token(self, token_hash: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(server).where(and_(
                server.c.token_hash == token_hash, server.c.removed_at.is_(None))))).mappings().first()
        return _server(r) if r else None

    async def find_by_code(self, code_hash: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(server).where(and_(
                server.c.enroll_code_hash == code_hash, server.c.removed_at.is_(None))))).mappings().first()
        return _server(r) if r else None

    async def new_code(self, server_id: str, code_hash: str, expires_at: datetime) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(server).where(server.c.id == server_id).values(
                enroll_code_hash=code_hash, enroll_expires_at=expires_at))

    async def enroll(self, server_id: str, token_hash: str, now: Optional[datetime] = None) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(server).where(server.c.id == server_id).values(
                token_hash=token_hash, enrolled_at=now or _now(),
                enroll_code_hash=None, enroll_expires_at=None))

    async def remove(self, server_id: str, now: Optional[datetime] = None) -> bool:
        async with self._engine.begin() as conn:
            res = await conn.execute(update(server).where(and_(
                server.c.id == server_id, server.c.removed_at.is_(None))).values(
                removed_at=now or _now(), token_hash=None, enroll_code_hash=None))
        return bool(res.rowcount)

    async def record_report(self, server_id: str, reading: dict[str, Any], agent_version: str,
                            errors: Optional[list[str]] = None,
                            now: Optional[datetime] = None) -> None:
        when = now or _now()
        values: dict[str, Any] = {"last_report_at": when, "agent_version": agent_version[:32],
                                  "last_reading": json.dumps(reading)}
        if errors is not None:
            values["last_errors"] = json.dumps(errors)
        async with self._engine.begin() as conn:
            await conn.execute(server_reading.insert().values(
                id=str(uuid.uuid4()), server_id=server_id, taken_at=when,
                reading=json.dumps(reading)))
            await conn.execute(update(server).where(server.c.id == server_id).values(**values))

    async def set_silence(self, server_id: str, alerted_at: Optional[datetime]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(server).where(server.c.id == server_id).values(
                silence_alerted_at=alerted_at))

    async def set_alert_state(self, server_id: str, state: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(server).where(server.c.id == server_id).values(
                alert_state=json.dumps(state)))

    async def set_droplet(self, server_id: str, droplet_id: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(server).where(server.c.id == server_id).values(
                droplet_id=droplet_id))

    async def put_cloud(self, key: str, value: dict[str, Any], now: Optional[datetime] = None) -> None:
        row = {"key": key, "value": json.dumps(value, default=str), "read_at": now or _now()}
        stmt = pg_insert(server_cloud).values(**row)
        stmt = stmt.on_conflict_do_update(index_elements=["key"],
                                          set_={"value": row["value"], "read_at": row["read_at"]})
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def cloud(self) -> dict[str, dict[str, Any]]:
        """Every stored DigitalOcean read, by key, each with its read time."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(server_cloud))).mappings().all()
        out = {}
        for r in rows:
            try:
                value = json.loads(r["value"])
            except ValueError:
                value = {}
            out[r["key"]] = {**value, "read_at": r["read_at"]} if isinstance(value, dict) else value
        return out

    async def set_silence_hold(self, server_id: str, until: Optional[datetime]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(server).where(server.c.id == server_id).values(
                silence_hold_until=until))

    # --- actions (phase 3) ---------------------------------------------------------

    async def add_action(self, server_id: str, action: str, params: dict[str, Any], asked_by: str,
                         state: str, now: Optional[datetime] = None) -> dict[str, Any]:
        when = now or _now()
        row = {"id": str(uuid.uuid4()), "server_id": server_id, "action": action,
               "params": json.dumps(params), "asked_by": asked_by, "asked_at": when,
               "state": state, "step_at": when}
        async with self._engine.begin() as conn:
            await conn.execute(server_action.insert().values(**row))
        return await self.get_action(row["id"])  # type: ignore[return-value]

    async def get_action(self, action_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(server_action).where(
                server_action.c.id == action_id))).mappings().first()
        return _action(r) if r else None

    async def actions(self, server_id: Optional[str] = None, states: Optional[list[str]] = None,
                      limit: int = 200) -> list[dict[str, Any]]:
        q = select(server_action)
        if server_id:
            q = q.where(server_action.c.server_id == server_id)
        if states:
            q = q.where(server_action.c.state.in_(states))
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q.order_by(server_action.c.asked_at.desc()).limit(limit))).mappings().all()
        return [_action(r) for r in rows]

    async def update_action(self, action_id: str, now: Optional[datetime] = None,
                            **values: Any) -> None:
        values["step_at"] = now or _now()
        if "output" in values:
            values["output"] = str(values["output"] or "")[-20000:]
        for key, size in (("snapshot_id", 64), ("do_action_id", 32)):
            if key in values:
                values[key] = str(values[key] or "")[:size]
        async with self._engine.begin() as conn:
            await conn.execute(update(server_action).where(server_action.c.id == action_id)
                               .values(**values))

    async def readings(self, server_id: str, since: datetime,
                       until: Optional[datetime] = None) -> list[dict[str, Any]]:
        cond = [server_reading.c.server_id == server_id, server_reading.c.taken_at >= since]
        if until is not None:
            cond.append(server_reading.c.taken_at < until)
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(server_reading).where(and_(*cond))
                                       .order_by(server_reading.c.taken_at))).mappings().all()
        return [{**dict(r), "reading": json.loads(r["reading"])} for r in rows]

    async def last_hour_rolled(self, server_id: str) -> Optional[datetime]:
        async with self._engine.begin() as conn:
            return (await conn.execute(select(func.max(server_reading_hourly.c.hour)).where(
                server_reading_hourly.c.server_id == server_id))).scalar()

    async def save_hour(self, server_id: str, hour: datetime, figures: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(server_reading_hourly.insert().values(
                id=str(uuid.uuid4()), server_id=server_id, hour=hour, figures=json.dumps(figures)))

    async def hours(self, server_id: str, since: datetime) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(server_reading_hourly).where(and_(
                server_reading_hourly.c.server_id == server_id,
                server_reading_hourly.c.hour >= since)).order_by(server_reading_hourly.c.hour))).mappings().all()
        return [{**dict(r), "figures": json.loads(r["figures"])} for r in rows]

    async def prune(self, now: Optional[datetime] = None) -> tuple[int, int]:
        """Drop minute readings past 7 days and hourly ones past a year (SA6)."""
        when = now or _now()
        async with self._engine.begin() as conn:
            a = await conn.execute(delete(server_reading).where(
                server_reading.c.taken_at < when - timedelta(days=READING_DAYS)))
            b = await conn.execute(delete(server_reading_hourly).where(
                server_reading_hourly.c.hour < when - timedelta(days=HOURLY_DAYS)))
        return int(a.rowcount or 0), int(b.rowcount or 0)


_stores: dict[str, ServerStore] = {}
#: A test sets this to an in-memory store.
_override: Optional[Any] = None


def server_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = ServerStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _override
    _override = store
