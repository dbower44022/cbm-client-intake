"""Where the Discussion beside a draft email template is kept
(``TEMPLATE_REVIEW``; prds/179-review-email-templates-plan.md, task 2).

One row per comment, with its picture if it has one. This module only stores;
every rule is in ``comms/template_review.py``. A list never reads the pictures
themselves, only whether there is one.
"""

from __future__ import annotations

import copy
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, LargeBinary, String, Table, Text, delete, or_, select, update

from core.config import Settings
from core.store import metadata, shared_engine

from .template_drafts import MemoryDraftStore, email_template_draft

email_template_comment = Table(
    "email_template_comment",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("draft_id", String(36), ForeignKey("email_template_draft.id", ondelete="CASCADE"), nullable=False),
    Column("version", Integer, nullable=False),    # the draft's version it was made on
    Column("body", Text, nullable=False),
    Column("author_id", String(64), nullable=False),
    Column("author_name", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("picture", LargeBinary),
    Column("picture_type", String(32)),            # image/png or image/jpeg
    Column("picture_text", Text),                  # what the picture shows, in words
    # Null while the comment is open.
    Column("dealt_at", DateTime(timezone=True)),
    Column("dealt_by_id", String(64)),
    Column("dealt_by_name", Text),
    Index("ix_email_template_comment_draft", "draft_id", "created_at"),
)

_LISTED = [c for c in email_template_comment.columns if c.name != "picture"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _dealt(by: Optional[tuple[str, str]]) -> dict[str, Any]:
    return {"dealt_at": _now() if by else None, "dealt_by_id": by[0] if by else None, "dealt_by_name": by[1] if by else None}


class CommentStore:
    """The comments in Postgres."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def add(self, draft_id: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        """A comment on an open draft; ``None`` when the draft has closed."""
        c, d = email_template_comment, email_template_draft.c
        async with self._engine.begin() as conn:
            # The lock keeps a release or a discard from closing it meanwhile.
            still = (await conn.execute(select(d.id).where(d.id == draft_id, d.closed_at.is_(None)).with_for_update())).first()
            if not still:
                return None
            row = (await conn.execute(c.insert().values(
                id=str(uuid.uuid4()), draft_id=draft_id, created_at=_now(), **values).returning(*_LISTED))).mappings().first()
        return dict(row)

    async def list(self, draft_id: str, template_id: str) -> list[dict[str, Any]]:
        """The comments on this draft, and on the template's released ones
        (``released_at`` says which), oldest first."""
        c, d = email_template_comment.c, email_template_draft.c
        which = [d.id == draft_id] if draft_id else []
        if template_id:
            which.append((d.template_id == template_id) & d.released_at.isnot(None))
        if not which:
            return []
        stmt = (select(*_LISTED, d.released_at).join(email_template_draft, d.id == c.draft_id)
                .where(or_(*which)).order_by(c.created_at, c.id))
        async with self._engine.begin() as conn:
            return [dict(r) for r in (await conn.execute(stmt)).mappings().all()]

    async def get(self, comment_id: str) -> Optional[dict[str, Any]]:
        stmt = select(*_LISTED).where(email_template_comment.c.id == comment_id)
        async with self._engine.begin() as conn:
            row = (await conn.execute(stmt)).mappings().first()
        return dict(row) if row else None

    async def picture(self, comment_id: str) -> Optional[tuple[str, bytes]]:
        c = email_template_comment.c
        async with self._engine.begin() as conn:
            row = (await conn.execute(select(c.picture_type, c.picture).where(c.id == comment_id))).first()
        return (row[0], bytes(row[1])) if row and row[1] else None

    async def set_dealt(self, comment_id: str, by: Optional[tuple[str, str]]) -> bool:
        """Mark it dealt with by ``by`` (id, name), or open again (``None``).
        False when it stood that way already."""
        c = email_template_comment.c
        stmt = update(email_template_comment).where(
            c.id == comment_id, c.dealt_at.is_(None) if by else c.dealt_at.isnot(None)).values(**_dealt(by))
        async with self._engine.begin() as conn:
            return bool((await conn.execute(stmt)).rowcount)

    async def delete_all(self, draft_id: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(delete(email_template_comment).where(email_template_comment.c.draft_id == draft_id))


class MemoryCommentStore:
    """The same store in memory, beside the drafts' own, for the tests and the
    local copy. ``tests/test_template_drafts_pg.py`` checks both alike."""

    def __init__(self, drafts: MemoryDraftStore) -> None:
        self.drafts = drafts
        self.rows: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _listed(row: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy({k: v for k, v in row.items() if k != "picture"})

    async def add(self, draft_id: str, values: dict[str, Any]) -> Optional[dict[str, Any]]:
        draft = self.drafts.rows.get(draft_id)
        if not draft or draft["closed_at"] is not None:
            return None
        row = {c.name: None for c in email_template_comment.columns}
        row.update({"id": str(uuid.uuid4()), "draft_id": draft_id, "created_at": _now(), **values})
        self.rows[row["id"]] = row
        return self._listed(row)

    async def list(self, draft_id: str, template_id: str) -> list[dict[str, Any]]:
        out = []
        for row in self.rows.values():
            draft = self.drafts.rows[row["draft_id"]]
            if row["draft_id"] == draft_id or (template_id and draft["template_id"] == template_id and draft["released_at"]):
                out.append({**self._listed(row), "released_at": draft["released_at"]})
        return sorted(out, key=lambda r: r["created_at"])

    async def get(self, comment_id: str) -> Optional[dict[str, Any]]:
        row = self.rows.get(comment_id)
        return self._listed(row) if row else None

    async def picture(self, comment_id: str) -> Optional[tuple[str, bytes]]:
        row = self.rows.get(comment_id)
        return (row["picture_type"], row["picture"]) if row and row["picture"] else None

    async def set_dealt(self, comment_id: str, by: Optional[tuple[str, str]]) -> bool:
        row = self.rows.get(comment_id)
        if not row or bool(row["dealt_at"]) == bool(by):
            return False
        row.update(_dealt(by))
        return True

    async def delete_all(self, draft_id: str) -> None:
        self.rows = {k: v for k, v in self.rows.items() if v["draft_id"] != draft_id}


_stores: dict[str, CommentStore] = {}
_override: Optional[Any] = None


def comment_store(settings: Settings) -> Optional[Any]:
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = CommentStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests and the local copy: serve ``store`` instead (None restores)."""
    global _override
    _override = store
