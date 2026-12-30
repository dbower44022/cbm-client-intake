"""Where drafts of email templates are kept (``TEMPLATE_REVIEW``;
prds/179-review-email-templates-plan.md, task 1).

A draft lives here and never in the CRM, so no email window and no automatic
email can find it. This module only stores; every rule about who may do what
is in ``comms/template_review.py``.

Two things are enforced by the database itself. At most one open draft per
template (a unique index over the rows not yet closed). And every change names
the version and the state it was decided on, so two people pressing at the
same moment cannot both succeed (:meth:`change` answers ``None`` to the
second).

A release writes to the CRM, which no database transaction covers. It first
takes a claim on the draft, and while the claim stands nothing else may change
the draft. A claim left by a process that died lapses after
:data:`CLAIM_SECONDS`.
"""

from __future__ import annotations

import copy
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import (
    Column, DateTime, ForeignKey, Index, Integer, LargeBinary, String, Table, Text, delete, or_, select, text, update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError

from core.config import Settings
from core.store import metadata, shared_engine

CLAIM_SECONDS = 300


def _by(prefix: str) -> list[Column]:
    return [Column(f"{prefix}_at", DateTime(timezone=True)), Column(f"{prefix}_by_id", String(64)),
            Column(f"{prefix}_by_name", Text)]


email_template_draft = Table(
    "email_template_draft",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("template_id", String(64)),             # null until a new template is released
    Column("state", String(16), nullable=False),
    Column("version", Integer, nullable=False),    # one more at every save
    Column("name", Text, nullable=False),
    Column("subject", Text, nullable=False),
    Column("body", Text, nullable=False),
    Column("category_id", String(64), nullable=False),
    Column("category_name", Text, nullable=False),
    # [{"id", "name"}] for a file the CRM's template already has, and
    # [{"file", "name"}] for one added to the draft (the table below).
    Column("attachments", JSONB(none_as_null=True)),
    # The CRM's wording the draft started from; null for a new template.
    Column("base", JSONB(none_as_null=True)),
    # [{"id", "name"}]: everyone who saved this draft.
    Column("authors", JSONB(none_as_null=True)),
    *_by("created"),
    *_by("updated"),
    *_by("submitted"),
    *_by("approved"),
    Column("approved_version", Integer),
    *_by("returned"),
    Column("return_comment", Text),
    *_by("released"),
    # The wording as the CRM read it back after the release.
    Column("released_wording", JSONB(none_as_null=True)),
    Column("claim", String(36)),
    Column("claimed_at", DateTime(timezone=True)),
    Column("closed_at", DateTime(timezone=True)),  # released or discarded
    Index("uq_email_template_draft_open", "template_id", unique=True,
          postgresql_where=text("closed_at IS NULL")),
    Index("ix_email_template_draft_released", "template_id", "released_at"),
)

email_template_draft_file = Table(
    "email_template_draft_file",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("draft_id", String(36), ForeignKey("email_template_draft.id", ondelete="CASCADE"), nullable=False),
    Column("name", Text, nullable=False),
    Column("content_type", Text, nullable=False),
    Column("data", LargeBinary, nullable=False),
    Column("added_at", DateTime(timezone=True), nullable=False),
    Index("ix_email_template_draft_file_draft", "draft_id"),
)


class OpenDraftExists(Exception):
    """The template already has an open draft."""


def now() -> datetime:
    return datetime.now(timezone.utc)


class DraftStore:
    """The drafts in Postgres."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def _one(self, *where: Any, order: Any = None) -> Optional[dict[str, Any]]:
        stmt = select(email_template_draft).where(*where).limit(1)
        if order is not None:
            stmt = stmt.order_by(order)
        async with self._engine.begin() as conn:
            row = (await conn.execute(stmt)).mappings().first()
        return dict(row) if row else None

    async def get(self, draft_id: str) -> Optional[dict[str, Any]]:
        return await self._one(email_template_draft.c.id == draft_id)

    async def open_for(self, template_id: str) -> Optional[dict[str, Any]]:
        t = email_template_draft.c
        return await self._one(t.template_id == template_id, t.closed_at.is_(None))

    async def last_released(self, template_id: str) -> Optional[dict[str, Any]]:
        t = email_template_draft.c
        return await self._one(t.template_id == template_id, t.released_at.isnot(None), order=t.released_at.desc())

    async def open_all(self) -> list[dict[str, Any]]:
        t = email_template_draft.c
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(email_template_draft).where(t.closed_at.is_(None)))).mappings().all()
        return [dict(r) for r in rows]

    async def insert(self, values: dict[str, Any]) -> dict[str, Any]:
        row = {"id": str(uuid.uuid4()), **values}
        try:
            async with self._engine.begin() as conn:
                await conn.execute(email_template_draft.insert().values(**row))
        except IntegrityError as exc:
            raise OpenDraftExists() from exc
        return await self.get(row["id"])  # type: ignore[return-value]

    async def change(self, draft_id: str, *, version: int, state: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        """Write ``values`` if the open draft is still at ``version`` and in
        ``state`` and no release is under way; else ``None``. A lapsed claim
        ends with it, so the release that held it cannot finish."""
        t = email_template_draft.c
        return await self._update(draft_id, {"claim": None, "claimed_at": None, **values}, t.version == version, t.state == state, t.closed_at.is_(None),
                                  or_(t.claim.is_(None), t.claimed_at < now() - timedelta(seconds=CLAIM_SECONDS)))

    async def _update(self, draft_id: str, values: dict[str, Any], *where: Any) -> Optional[dict[str, Any]]:
        stmt = update(email_template_draft).where(email_template_draft.c.id == draft_id, *where).values(**values)
        async with self._engine.begin() as conn:
            row = (await conn.execute(stmt.returning(email_template_draft))).mappings().first()
        return dict(row) if row else None

    async def claim(self, draft_id: str, *, version: int, state: str) -> Optional[dict[str, Any]]:
        """Take the draft for a release; ``claim`` on the row is the token."""
        return await self.change(draft_id, version=version, state=state,
                                 values={"claim": str(uuid.uuid4()), "claimed_at": now()})

    async def finish(self, draft_id: str, token: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        """End the claim ``token`` and write ``values``; ``None`` when the
        claim is no longer this one."""
        return await self._update(draft_id, {**values, "claim": None, "claimed_at": None},
                                  email_template_draft.c.claim == token)

    async def add_file(self, draft_id: str, *, name: str, content_type: str, data: bytes) -> str:
        file_id = str(uuid.uuid4())
        async with self._engine.begin() as conn:
            await conn.execute(email_template_draft_file.insert().values(
                id=file_id, draft_id=draft_id, name=name, content_type=content_type, data=data, added_at=now()))
        return file_id

    async def files(self, draft_id: str) -> dict[str, dict[str, Any]]:
        f = email_template_draft_file
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(f).where(f.c.draft_id == draft_id))).mappings().all()
        return {r["id"]: dict(r) for r in rows}

    async def delete_files(self, draft_id: str, file_id: str = "") -> None:
        """One file of the draft, or every one."""
        f = email_template_draft_file
        stmt = delete(f).where(f.c.draft_id == draft_id)
        if file_id:
            stmt = stmt.where(f.c.id == file_id)
        async with self._engine.begin() as conn:
            await conn.execute(stmt)


class MemoryDraftStore:
    """The same store in memory, for the tests and the local copy
    (``scripts/dev/template_review_preview.py``). ``tests/test_template_drafts_pg.py``
    runs one set of checks over both."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.data: dict[str, dict[str, Any]] = {}

    async def get(self, draft_id: str) -> Optional[dict[str, Any]]:
        row = self.rows.get(draft_id)
        return copy.deepcopy(row) if row else None

    async def open_all(self) -> list[dict[str, Any]]:
        return [copy.deepcopy(r) for r in self.rows.values() if r["closed_at"] is None]

    async def open_for(self, template_id: str) -> Optional[dict[str, Any]]:
        return next((r for r in await self.open_all() if r["template_id"] == template_id), None)

    async def last_released(self, template_id: str) -> Optional[dict[str, Any]]:
        rows = [r for r in self.rows.values() if r["template_id"] == template_id and r["released_at"]]
        return copy.deepcopy(max(rows, key=lambda r: r["released_at"])) if rows else None

    async def insert(self, values: dict[str, Any]) -> dict[str, Any]:
        if values.get("template_id") and await self.open_for(values["template_id"]):
            raise OpenDraftExists()
        row = {c.name: None for c in email_template_draft.columns}
        row.update({"id": str(uuid.uuid4()), **copy.deepcopy(values)})
        self.rows[row["id"]] = row
        return copy.deepcopy(row)

    async def change(self, draft_id: str, *, version: int, state: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        row = self.rows.get(draft_id)
        if not row or row["closed_at"] is not None or row["version"] != version or row["state"] != state:
            return None
        if row["claim"] and row["claimed_at"] >= now() - timedelta(seconds=CLAIM_SECONDS):
            return None
        row.update({"claim": None, "claimed_at": None, **copy.deepcopy(values)})
        return copy.deepcopy(row)

    async def claim(self, draft_id: str, *, version: int, state: str) -> Optional[dict[str, Any]]:
        return await self.change(draft_id, version=version, state=state,
                                 values={"claim": str(uuid.uuid4()), "claimed_at": now()})

    async def finish(self, draft_id: str, token: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        row = self.rows.get(draft_id)
        if not row or row["claim"] != token:
            return None
        row.update({**copy.deepcopy(values), "claim": None, "claimed_at": None})
        return copy.deepcopy(row)

    async def add_file(self, draft_id: str, *, name: str, content_type: str, data: bytes) -> str:
        file_id = str(uuid.uuid4())
        self.data[file_id] = {"id": file_id, "draft_id": draft_id, "name": name,
                              "content_type": content_type, "data": data, "added_at": now()}
        return file_id

    async def files(self, draft_id: str) -> dict[str, dict[str, Any]]:
        return {k: dict(v) for k, v in self.data.items() if v["draft_id"] == draft_id}

    async def delete_files(self, draft_id: str, file_id: str = "") -> None:
        for k in [k for k, v in self.data.items() if v["draft_id"] == draft_id and file_id in ("", k)]:
            del self.data[k]


_stores: dict[str, DraftStore] = {}
_override: Optional[Any] = None


def draft_store(settings: Settings) -> Optional[Any]:
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = DraftStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests and the local copy: serve ``store`` in place of the Postgres one
    (None restores)."""
    global _override
    _override = store
