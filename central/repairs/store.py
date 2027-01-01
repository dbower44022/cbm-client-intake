"""What the central system keeps about a defect's verification and repair
(#170, prds/170-defect-resolution-plan.md, task 1).

- ``central_defect_run``: one piece of work for the program, a verification or
  a repair: who asked, whether the full report was released for it, and what
  was found.
- ``central_defect_attempt``: each time the program took a run: its lease, by
  hash only, what was set aside for it and what it cost. The month's spending
  is the sum of these rows (``service.money``).
- ``central_defect_plan`` and ``central_defect_repair``: each version of a plan
  and each finished repair with the one commit it is, and the decision on it.
  A version never changes; a new text is a new row.
- ``central_defect_picture``: the page before and after a repair.
- ``central_defect_allowance``: a Developer's permission for one more run in a
  month whose limit is reached.
- ``central_defect_key``: the program's key, by hash only, and when the
  program was last heard from.

**Every change goes through** :meth:`DefectStore.unit`, one at a time in the
whole system: on Postgres a transaction under one advisory lock, in memory a
lock and a copy. So the rules in ``service.py`` read, decide and write without
another request between, and two requests at once cannot both spend what is
left of a month.
"""

from __future__ import annotations

import asyncio
import copy
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, AsyncIterator, Optional

from sqlalchemy import (Boolean, Column, DateTime, Index, Integer, LargeBinary, Numeric, String, Table, Text,
                        UniqueConstraint, select, text, update)
from sqlalchemy.dialects.postgresql import JSONB

from core.config import Settings
from core.store import metadata, shared_engine

#: A person is named by their chapter's id and their user id there.
PERSON = 128
#: The one lock every change takes (any number no other lock here uses).
LOCK = 170_170


def _when(name: str, **kw: Any) -> Column:
    return Column(name, DateTime(timezone=True), **kw)


def _decision() -> list[Column]:
    return [_when("decided_at"), Column("decided_by", String(PERSON)), Column("decided_by_name", Text),
            Column("comment", Text)]


central_defect_run = Table(
    "central_defect_run", metadata,
    Column("id", String(36), primary_key=True),
    Column("report_id", String(36), nullable=False),
    Column("kind", String(16), nullable=False),            # verify, repair
    Column("state", String(16), nullable=False),           # waiting, running, done, stopped
    Column("how", String(16), nullable=False),             # new, again, full, returned, approved
    _when("asked_at", nullable=False),
    Column("asked_by", String(PERSON)),                    # empty: the central system itself
    Column("asked_by_name", Text),
    Column("full_report", Boolean, nullable=False),        # released for this run alone
    Column("comment", Text),                               # the Developer's, when something was returned
    Column("plan_id", String(36)),                         # a repair's approved plan
    Column("result", String(32)),
    Column("findings", JSONB(none_as_null=True)),
    Column("stopped_why", Text),
    _when("ended_at"),
    Index("ix_central_defect_run_report", "report_id", "asked_at"),
    Index("ix_central_defect_run_state", "state"),
)

central_defect_attempt = Table(
    "central_defect_attempt", metadata,
    Column("id", String(36), primary_key=True),
    Column("run_id", String(36), nullable=False),
    Column("number", Integer, nullable=False),
    Column("lease_hash", String(64), nullable=False),
    _when("started_at", nullable=False),
    _when("lease_until", nullable=False),
    Column("month", String(7), nullable=False),            # the month it began in, YYYY-MM, UTC
    Column("ceiling", Numeric(10, 4), nullable=False),     # set aside while it runs
    Column("cost", Numeric(10, 4)),                        # as last reported; empty: never reported
    Column("one_more", Boolean, nullable=False),           # begun on a Developer's permission
    _when("ended_at"),
    Column("ended_how", String(16)),                       # done, stopped, cut
    UniqueConstraint("lease_hash", name="uq_central_defect_attempt_lease"),
    Index("ix_central_defect_attempt_run", "run_id"),
    Index("ix_central_defect_attempt_month", "month"),
)

central_defect_plan = Table(
    "central_defect_plan", metadata,
    Column("id", String(36), primary_key=True),
    Column("report_id", String(36), nullable=False),
    Column("run_id", String(36), nullable=False),
    Column("version", Integer, nullable=False),
    Column("state", String(16), nullable=False),           # waiting, approved, returned, rejected, replaced
    Column("plan", JSONB, nullable=False),
    _when("made_at", nullable=False),
    *_decision(),
    UniqueConstraint("report_id", "version", name="uq_central_defect_plan_version"),
)

central_defect_repair = Table(
    "central_defect_repair", metadata,
    Column("id", String(36), primary_key=True),
    Column("report_id", String(36), nullable=False),
    Column("run_id", String(36), nullable=False),
    Column("plan_id", String(36), nullable=False),
    Column("version", Integer, nullable=False),
    Column("state", String(16), nullable=False),
    Column("branch", Text, nullable=False),
    Column("commit_id", String(40), nullable=False),
    Column("repair", JSONB, nullable=False),
    Column("patch", Text, nullable=False),                 # left out of every list; read by itself
    _when("made_at", nullable=False),
    *_decision(),
    UniqueConstraint("report_id", "version", name="uq_central_defect_repair_version"),
)

central_defect_picture = Table(
    "central_defect_picture", metadata,
    Column("id", String(36), primary_key=True),
    Column("repair_id", String(36), nullable=False),
    Column("position", Integer, nullable=False),
    Column("moment", String(8), nullable=False),           # before, after
    Column("label", Text, nullable=False),
    Column("content_type", String(32), nullable=False),
    Column("data", LargeBinary, nullable=False),
    Index("ix_central_defect_picture_repair", "repair_id"),
)

central_defect_allowance = Table(
    "central_defect_allowance", metadata,
    Column("id", String(36), primary_key=True),
    Column("month", String(7), nullable=False),
    _when("given_at", nullable=False),
    Column("given_by", String(PERSON), nullable=False),
    Column("given_by_name", Text, nullable=False),
    Column("attempt_id", String(36)),                      # the run it was used for
)

central_defect_key = Table(
    "central_defect_key", metadata,
    Column("id", Integer, primary_key=True),               # always 1: a new key replaces the old
    Column("key_hash", String(64), nullable=False),
    _when("created_at", nullable=False),
    _when("last_heard_at"),
    Column("program_version", Text),
)

TABLES: dict[str, Table] = {
    "run": central_defect_run, "attempt": central_defect_attempt, "plan": central_defect_plan,
    "repair": central_defect_repair, "picture": central_defect_picture, "allowance": central_defect_allowance}
#: Left out of every list: read one at a time.
_LARGE = {"repair": "patch", "picture": "data"}
_ORDER = {"run": "asked_at", "attempt": "started_at", "plan": "version", "repair": "version", "picture": "position",
          "allowance": "given_at"}


def _listed(name: str) -> list[Column]:
    return [c for c in TABLES[name].columns if c.name != _LARGE.get(name)]


def _out(row: Any) -> dict[str, Any]:
    return {k: float(v) if k in ("ceiling", "cost") and v is not None else v for k, v in dict(row).items()}


class _Unit:
    """Reading and writing inside one transaction."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    async def rows(self, name: str, **equal: Any) -> list[dict[str, Any]]:
        t = TABLES[name]
        q = select(*_listed(name)).order_by(t.c[_ORDER[name]], t.c.id)
        for k, v in equal.items():
            q = q.where(t.c[k] == v)
        return [_out(r) for r in (await self._conn.execute(q)).mappings().all()]

    async def add(self, name: str, values: dict[str, Any]) -> dict[str, Any]:
        row = {"id": str(uuid.uuid4()), **values}
        await self._conn.execute(TABLES[name].insert().values(**row))
        return row

    async def change(self, name: str, row_id: str, values: dict[str, Any]) -> None:
        t = TABLES[name]
        await self._conn.execute(update(t).where(t.c.id == row_id).values(**values))


class DefectStore:
    """The Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    @asynccontextmanager
    async def unit(self) -> AsyncIterator[Any]:
        """One change at a time in the whole system. An error undoes it all."""
        async with self._engine.begin() as conn:
            await conn.execute(text("SELECT pg_advisory_xact_lock(:n)"), {"n": LOCK})
            yield _Unit(conn)

    async def rows(self, name: str, **equal: Any) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            return await _Unit(conn).rows(name, **equal)

    async def whole(self, name: str, row_id: str) -> Optional[dict[str, Any]]:
        """One row with its large column."""
        t = TABLES[name]
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(t).where(t.c.id == row_id))).mappings().first()
        return _out(r) if r else None

    async def key(self) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_defect_key).where(central_defect_key.c.id == 1))).mappings().first()
        return dict(r) if r else None

    async def set_key(self, key_hash: str, now: datetime) -> None:
        """A new key's hash; the old key stops working at once."""
        async with self._engine.begin() as conn:
            await conn.execute(central_defect_key.delete())
            await conn.execute(central_defect_key.insert().values(id=1, key_hash=key_hash, created_at=now))

    async def heard(self, now: datetime, version: str = "") -> None:
        values: dict[str, Any] = {"last_heard_at": now}
        if version:
            values["program_version"] = version
        async with self._engine.begin() as conn:
            await conn.execute(update(central_defect_key).where(central_defect_key.c.id == 1).values(**values))


class MemoryDefectStore:
    """The same store in memory, for the tests and the local copy.
    ``tests/test_central_repairs_store_pg.py`` checks both alike."""

    def __init__(self) -> None:
        self.data: dict[str, dict[str, dict[str, Any]]] = {name: {} for name in TABLES}
        self.key_row: Optional[dict[str, Any]] = None
        self._lock = asyncio.Lock()

    @asynccontextmanager
    async def unit(self) -> AsyncIterator[Any]:
        async with self._lock:
            before = copy.deepcopy(self.data)
            try:
                yield self
            except BaseException:
                self.data = before
                raise

    async def rows(self, name: str, **equal: Any) -> list[dict[str, Any]]:
        await asyncio.sleep(0)          # as the database does, so that another request can run here
        found = [r for r in self.data[name].values() if all(r[k] == v for k, v in equal.items())]
        keep = {c.name for c in _listed(name)}
        return [copy.deepcopy({k: v for k, v in r.items() if k in keep})
                for r in sorted(found, key=lambda r: (r[_ORDER[name]], r["id"]))]

    async def add(self, name: str, values: dict[str, Any]) -> dict[str, Any]:
        assert set(values) <= {c.name for c in TABLES[name].columns}, values
        row = {**{c.name: None for c in TABLES[name].columns}, "id": str(uuid.uuid4()), **copy.deepcopy(values)}
        self.data[name][row["id"]] = row
        return copy.deepcopy(row)

    async def change(self, name: str, row_id: str, values: dict[str, Any]) -> None:
        assert set(values) <= {c.name for c in TABLES[name].columns}, values
        self.data[name][row_id].update(copy.deepcopy(values))

    async def whole(self, name: str, row_id: str) -> Optional[dict[str, Any]]:
        return copy.deepcopy(self.data[name].get(row_id))

    async def key(self) -> Optional[dict[str, Any]]:
        return dict(self.key_row) if self.key_row else None

    async def set_key(self, key_hash: str, now: datetime) -> None:
        self.key_row = {"id": 1, "key_hash": key_hash, "created_at": now, "last_heard_at": None, "program_version": None}

    async def heard(self, now: datetime, version: str = "") -> None:
        if self.key_row:
            self.key_row.update({"last_heard_at": now, **({"program_version": version} if version else {})})


_stores: dict[str, DefectStore] = {}
_override: Optional[Any] = None


def defect_store(settings: Settings) -> Optional[Any]:
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    if settings.database_url not in _stores:
        _stores[settings.database_url] = DefectStore(settings.database_url)
    return _stores[settings.database_url]


def use(store: Optional[Any]) -> None:
    """Tests and the local copy: serve ``store`` instead (None restores)."""
    global _override
    _override = store
