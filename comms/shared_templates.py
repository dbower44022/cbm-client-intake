"""What a chapter keeps about the templates shared by the central system
(``TEMPLATES_FROM_CENTRAL``; prds/179-review-email-templates-plan.md, task 5).

- ``shared_template``: one row per shared template, with the wording received
  last, where it is in this chapter's CRM (``crm``) and, when the chapter has
  its own wording of it, since when (``local``).
- ``shared_template_file``: the files those wordings carry.
- ``shared_template_state``: one row (:data:`STATE_ID`): the version received,
  what the last check said, and who a review at the central system waits for.
  A second row, :data:`PRODUCTION_ID`, only where there is a second connection,
  says the same of the reviews at the production central system (179.5).

This module only stores; the rules are in ``template_sync.py``.
"""

from __future__ import annotations

import copy
from typing import Any, Iterable, Optional

from sqlalchemy import Column, DateTime, Integer, LargeBinary, String, Table, Text, delete, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import metadata, shared_engine

STATE_ID, PRODUCTION_ID = "shared", "production"

shared_template = Table(
    "shared_template",
    metadata,
    Column("id", String(36), primary_key=True),        # the central system's id
    Column("name", Text, nullable=False),
    Column("revision", Integer, nullable=False),       # of the wording received last
    Column("wording", JSONB, nullable=False),          # subject, body, category, attachments
    # Where it is in this CRM, once written: {"id", "modified", "mark",
    # "revision", "files"}: the template, its modified time and the mark of its
    # wording as read back after the write, and what was written.
    Column("crm", JSONB(none_as_null=True)),
    # This chapter's own version: {"since", "by", "kept"}; ``kept`` is the
    # shared revision the chapter last chose its own over.
    Column("local", JSONB(none_as_null=True)),
    Column("received_at", DateTime(timezone=True), nullable=False),
    Column("retired_at", DateTime(timezone=True)),     # the chapter's own from then on
    Column("problem", Text, nullable=False, server_default=""),
)

shared_template_file = Table(
    "shared_template_file",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("name", Text, nullable=False),
    Column("content_type", Text, nullable=False),
    Column("digest", String(64), nullable=False),
    Column("data", LargeBinary, nullable=False),
)

shared_template_state = Table(
    "shared_template_state",
    metadata,
    Column("id", String(16), primary_key=True),
    Column("version", String(32), nullable=False, server_default=""),
    Column("checked_at", DateTime(timezone=True)),
    Column("result", String(16), nullable=False, server_default=""),
    Column("message", Text, nullable=False, server_default=""),
    Column("local_sent", Text, nullable=False, server_default=""),
    Column("reviews", JSONB(none_as_null=True)),       # the central system's answer about this chapter's people
    Column("emailed", JSONB(none_as_null=True)),       # the review requests emailed already
)

_FILE_IDS = shared_template_file.c.id


class SharedStore:
    """In Postgres."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def rows(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            got = (await conn.execute(select(shared_template).order_by(shared_template.c.name))).mappings().all()
        return [dict(r) for r in got]

    async def put(self, row: dict[str, Any]) -> None:
        values = {k: v for k, v in row.items() if k != "id"}
        async with self._engine.begin() as conn:
            await conn.execute(pg_insert(shared_template).values(**row).on_conflict_do_update(
                index_elements=[shared_template.c.id], set_=values))

    async def state(self, row_id: str = STATE_ID) -> dict[str, Any]:
        async with self._engine.begin() as conn:
            row = (await conn.execute(select(shared_template_state).where(
                shared_template_state.c.id == row_id))).mappings().first()
        return dict(row) if row else {}

    async def save_state(self, row_id: str = STATE_ID, **values: Any) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(pg_insert(shared_template_state).values(id=row_id, **values).on_conflict_do_update(
                index_elements=[shared_template_state.c.id], set_=values))

    async def file_ids(self) -> set[str]:
        async with self._engine.begin() as conn:
            return set((await conn.execute(select(_FILE_IDS))).scalars())

    async def put_file(self, file_id: str, *, name: str, content_type: str, digest: str, data: bytes) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(pg_insert(shared_template_file).values(
                id=file_id, name=name, content_type=content_type, digest=digest, data=data).on_conflict_do_nothing())

    async def file(self, file_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            row = (await conn.execute(select(shared_template_file).where(_FILE_IDS == file_id))).mappings().first()
        return dict(row) if row else None

    async def keep_files(self, ids: Iterable[str]) -> None:
        """Drop the files no received wording carries."""
        stmt, kept = delete(shared_template_file), sorted(ids)
        async with self._engine.begin() as conn:
            await conn.execute(stmt.where(_FILE_IDS.not_in(kept)) if kept else stmt)


class MemorySharedStore:
    """The same store in memory, for the tests and the local copy.
    ``tests/test_template_sync_pg.py`` checks both alike."""

    def __init__(self) -> None:
        self.data: dict[str, dict[str, Any]] = {}
        self.files: dict[str, dict[str, Any]] = {}
        self.now: dict[str, Any] = {}
        self.states: dict[str, dict[str, Any]] = {STATE_ID: self.now}

    async def rows(self) -> list[dict[str, Any]]:
        return sorted((copy.deepcopy(r) for r in self.data.values()), key=lambda r: r["name"])

    async def put(self, row: dict[str, Any]) -> None:
        blank = {c.name: None for c in shared_template.columns} | {"problem": ""}
        self.data[row["id"]] = {**self.data.get(row["id"], blank), **copy.deepcopy(row)}

    async def state(self, row_id: str = STATE_ID) -> dict[str, Any]:
        return copy.deepcopy(self.states.get(row_id, {}))

    async def save_state(self, row_id: str = STATE_ID, **values: Any) -> None:
        self.states.setdefault(row_id, {}).update(copy.deepcopy(values))

    async def file_ids(self) -> set[str]:
        return set(self.files)

    async def put_file(self, file_id: str, **values: Any) -> None:
        self.files.setdefault(file_id, {"id": file_id, **values})

    async def file(self, file_id: str) -> Optional[dict[str, Any]]:
        return copy.deepcopy(self.files.get(file_id))

    async def keep_files(self, ids: Iterable[str]) -> None:
        kept = set(ids)
        self.files = {k: v for k, v in self.files.items() if k in kept}


_stores: dict[str, SharedStore] = {}
_override: Optional[Any] = None


def shared_store(settings: Settings) -> Optional[Any]:
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    if settings.database_url not in _stores:
        _stores[settings.database_url] = SharedStore(settings.database_url)
    return _stores[settings.database_url]


def use(store: Optional[Any]) -> None:
    """Tests and the local copy: serve ``store`` instead (None restores)."""
    global _override
    _override = store
