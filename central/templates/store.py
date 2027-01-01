"""What the central system keeps about the shared email templates
(prds/179-review-email-templates-plan.md, task 4).

- ``central_template``: one row per template, with its released wording and
  its revision, one more at each release. Retired, the row stays.
- ``central_template_file``: the files attached to released templates.
- ``central_template_local``: which chapters have a local version of which
  template, and since when, as each chapter last said. Never the wording.
- ``central_template_draft``, ``central_template_draft_file`` and
  ``central_template_comment``: the drafts and their Discussion, in the same
  tables' shape and through the same stores as a chapter's own
  (``comms/template_drafts.py``, ``comms/template_comments.py``). The wording
  of each earlier revision is the ``released_wording`` of its draft.

This module only stores; the rules are in ``service.py`` and
``comms/template_review.py``. The sandbox reset keeps every table.
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Column, DateTime, Index, Integer, LargeBinary, String, Table, Text, delete, select, text, update
from sqlalchemy.dialects.postgresql import JSONB

from comms.template_comments import CommentStore, MemoryCommentStore, comment_table
from comms.template_drafts import DraftStore, MemoryDraftStore, draft_tables, now
from core.config import Settings
from core.store import metadata, shared_engine

#: A person is named by their chapter's id and their user id there.
PERSON = 128

central_template = Table(
    "central_template",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("name", Text, nullable=False),
    Column("subject", Text, nullable=False),
    Column("body", Text, nullable=False),
    Column("category", Text, nullable=False),          # a category's name, "" for none
    # [{"id", "name", "contentType", "size", "digest"}]: the files below.
    Column("attachments", JSONB(none_as_null=True)),
    Column("revision", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by_name", Text, nullable=False),
    Column("released_at", DateTime(timezone=True), nullable=False),
    Column("released_by_name", Text, nullable=False),
    Column("retired_at", DateTime(timezone=True)),
    Column("retired_by_name", Text),
    # A retired template's name is free again.
    Index("uq_central_template_name", "name", unique=True, postgresql_where=text("retired_at IS NULL")),
)

central_template_file = Table(
    "central_template_file",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("name", Text, nullable=False),
    Column("content_type", Text, nullable=False),
    Column("size", Integer, nullable=False),
    Column("digest", String(64), nullable=False),      # SHA-256 of the bytes, hex
    Column("data", LargeBinary, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

central_template_local = Table(
    "central_template_local",
    metadata,
    Column("chapter_id", String(36), primary_key=True),
    Column("template_id", String(36), primary_key=True),
    Column("made_at", DateTime(timezone=True), nullable=False),
    Column("reported_at", DateTime(timezone=True), nullable=False),
)

central_template_draft, central_template_draft_file = draft_tables("central_template_draft", PERSON)
central_template_comment = comment_table("central_template_comment", central_template_draft, PERSON)

_ABOUT_FILE = [c for c in central_template_file.columns if c.name != "data"]


class LibraryStore:
    """The released templates in Postgres."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def every(self) -> list[dict[str, Any]]:
        """Every template, the retired ones too."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_template).order_by(central_template.c.name))).mappings().all()
        return [dict(r) for r in rows]

    async def get(self, template_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            row = (await conn.execute(select(central_template).where(
                central_template.c.id == template_id))).mappings().first()
        return dict(row) if row else None

    async def insert(self, values: dict[str, Any]) -> str:
        template_id = str(uuid.uuid4())
        async with self._engine.begin() as conn:
            await conn.execute(central_template.insert().values(id=template_id, revision=1, **values))
        return template_id

    async def update(self, template_id: str, values: dict[str, Any]) -> bool:
        """A new released wording, one revision on. False when the template is
        retired or unknown."""
        t = central_template.c
        async with self._engine.begin() as conn:
            return bool((await conn.execute(update(central_template).where(
                t.id == template_id, t.retired_at.is_(None)).values(revision=t.revision + 1, **values))).rowcount)

    async def retire(self, template_id: str, by: str) -> bool:
        t = central_template.c
        async with self._engine.begin() as conn:
            done = (await conn.execute(update(central_template).where(
                t.id == template_id, t.retired_at.is_(None)).values(retired_at=now(), retired_by_name=by))).rowcount
            await conn.execute(delete(central_template_local).where(central_template_local.c.template_id == template_id))
        return bool(done)

    # --- files ---

    async def add_file(self, *, name: str, content_type: str, digest: str, data: bytes) -> str:
        file_id = str(uuid.uuid4())
        async with self._engine.begin() as conn:
            await conn.execute(central_template_file.insert().values(
                id=file_id, name=name, content_type=content_type, size=len(data), digest=digest, data=data,
                created_at=now()))
        return file_id

    async def about_files(self, ids: list[str]) -> dict[str, dict[str, Any]]:
        """The files without their bytes."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(*_ABOUT_FILE).where(
                central_template_file.c.id.in_(ids)))).mappings().all()
        return {r["id"]: dict(r) for r in rows}

    async def file(self, file_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            row = (await conn.execute(select(central_template_file).where(
                central_template_file.c.id == file_id))).mappings().first()
        return dict(row) if row else None

    # --- the chapters' local versions ---

    async def set_local(self, chapter_id: str, made: dict[str, datetime]) -> None:
        """The chapter's whole list, in place of the one before."""
        c, when = central_template_local, now()
        async with self._engine.begin() as conn:
            await conn.execute(delete(c).where(c.c.chapter_id == chapter_id))
            if made:
                await conn.execute(c.insert(), [{"chapter_id": chapter_id, "template_id": t, "made_at": at,
                                                 "reported_at": when} for t, at in made.items()])

    async def local(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_template_local).order_by(
                central_template_local.c.made_at))).mappings().all()
        return [dict(r) for r in rows]


class MemoryLibraryStore:
    """The same store in memory, for the tests and the local copy.
    ``tests/test_central_templates_store_pg.py`` checks both alike."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.data: dict[str, dict[str, Any]] = {}
        self.locals: dict[tuple[str, str], dict[str, Any]] = {}

    async def every(self) -> list[dict[str, Any]]:
        return sorted((copy.deepcopy(r) for r in self.rows.values()), key=lambda r: r["name"])

    async def get(self, template_id: str) -> Optional[dict[str, Any]]:
        return copy.deepcopy(self.rows.get(template_id))

    async def insert(self, values: dict[str, Any]) -> str:
        assert not [r for r in self.rows.values() if r["name"] == values["name"] and not r["retired_at"]]
        template_id = str(uuid.uuid4())
        self.rows[template_id] = {**{c.name: None for c in central_template.columns}, "id": template_id,
                                  "revision": 1, **copy.deepcopy(values)}
        return template_id

    async def update(self, template_id: str, values: dict[str, Any]) -> bool:
        row = self.rows.get(template_id)
        if not row or row["retired_at"]:
            return False
        row.update(copy.deepcopy(values), revision=row["revision"] + 1)
        return True

    async def retire(self, template_id: str, by: str) -> bool:
        row = self.rows.get(template_id)
        if not row or row["retired_at"]:
            return False
        row.update(retired_at=now(), retired_by_name=by)
        self.locals = {k: v for k, v in self.locals.items() if k[1] != template_id}
        return True

    async def add_file(self, *, name: str, content_type: str, digest: str, data: bytes) -> str:
        file_id = str(uuid.uuid4())
        self.data[file_id] = {"id": file_id, "name": name, "content_type": content_type, "size": len(data),
                              "digest": digest, "data": data, "created_at": now()}
        return file_id

    async def about_files(self, ids: list[str]) -> dict[str, dict[str, Any]]:
        return {i: {k: v for k, v in self.data[i].items() if k != "data"} for i in ids if i in self.data}

    async def file(self, file_id: str) -> Optional[dict[str, Any]]:
        return dict(self.data[file_id]) if file_id in self.data else None

    async def set_local(self, chapter_id: str, made: dict[str, datetime]) -> None:
        self.locals = {k: v for k, v in self.locals.items() if k[0] != chapter_id}
        for t, at in made.items():
            self.locals[chapter_id, t] = {"chapter_id": chapter_id, "template_id": t, "made_at": at, "reported_at": now()}

    async def local(self) -> list[dict[str, Any]]:
        return sorted((dict(r) for r in self.locals.values()), key=lambda r: r["made_at"])


@dataclass(frozen=True)
class Stores:
    """The three stores the tab works with."""
    library: Any
    drafts: Any
    talk: Any


def memory_stores() -> Stores:
    drafts = MemoryDraftStore()
    return Stores(MemoryLibraryStore(), drafts, MemoryCommentStore(drafts))


_stores: dict[str, Stores] = {}
_override: Optional[Stores] = None


def template_stores(settings: Settings) -> Optional[Stores]:
    """One set per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    url = settings.database_url
    if url not in _stores:
        _stores[url] = Stores(LibraryStore(url),
                              DraftStore(url, (central_template_draft, central_template_draft_file)),
                              CommentStore(url, central_template_comment, central_template_draft))
    return _stores[url]


def use(stores: Optional[Stores]) -> None:
    """Tests and the local copy: serve ``stores`` instead (None restores)."""
    global _override
    _override = stores
