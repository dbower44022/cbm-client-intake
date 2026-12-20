"""What the central system keeps about each course (prds/145-course-editor-plan.md
CE2, CE4, CE8, D1, D3, D8, D10; task 3).

- ``central_course``: one row per course, keyed by the course's id (set once,
  never changed, D4). Which revision is live (``published_revision_id``),
  whether it is retired (D10: nothing is ever deleted), and the state of its
  one draft (D3).
- ``central_course_revision``: every published revision, never changed once
  written: the ``course.yaml`` text, the Markdown text and the pictures it
  shows, by name and digest. The Markdown is the layout ``courses/render.py``
  reads (CE3), so the revision is the course exactly as a chapter serves it.
- ``central_course_draft``: every save of a course's draft, numbered from 1
  (D3). A save names the version it was based on; a save over a newer one is
  refused, never written.
- ``central_course_picture``: each picture once, by the SHA-256 of its bytes
  (CE8, D8). A revision and a draft name pictures by digest, so a picture
  shared by two revisions is stored once and none is ever lost.

Real configuration, never training data: the sandbox reset keeps it
(``core/sandbox_reset.KEEP_TABLES``). One store per process; it borrows the
shared pool. The in-memory twin for tests is
``tests/central_fakes.MemoryCourseStore``.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (Column, DateTime, Index, Integer, LargeBinary, String, Table, Text,
                        UniqueConstraint, func, select, update)

from core.config import Settings
from core.store import metadata, shared_engine

central_course = Table(
    "central_course",
    metadata,
    # The course's id: its address on every chapter, /courses/<id>.
    Column("id", String(64), primary_key=True),
    # The folder name it is written back to in training/ (CE6).
    Column("folder", String(120), nullable=False),
    Column("published_revision_id", String(36)),
    Column("published_at", DateTime(timezone=True)),
    Column("published_by", String(255), nullable=False, server_default=""),
    # D3: "" (no draft), "open" or "waiting" (for a Course approver, CE4).
    Column("draft_state", String(16), nullable=False, server_default=""),
    Column("draft_version", Integer, nullable=False, server_default="0"),
    Column("retired_at", DateTime(timezone=True)),
    Column("retired_by", String(255), nullable=False, server_default=""),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", String(255), nullable=False, server_default=""),
    Column("updated_at", DateTime(timezone=True)),
)

central_course_revision = Table(
    "central_course_revision",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("course_id", String(64), nullable=False),
    # "N.M", read from the Markdown's Last Updated line.
    Column("revision", String(16), nullable=False),
    # "import" (copied in from the repository), "minor" or "significant" (CE4).
    Column("kind", String(16), nullable=False),
    Column("course_yaml", Text, nullable=False),
    Column("markdown_name", String(120), nullable=False),
    Column("markdown", Text, nullable=False),
    # JSON: {file name in pictures/: digest}.
    Column("pictures", Text, nullable=False, server_default="{}"),
    # The change log text the trainee reads (D4).
    Column("change", Text, nullable=False, server_default=""),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", String(255), nullable=False, server_default=""),
    Column("approved_by", String(255), nullable=False, server_default=""),
    # The draft save it was published from; null for an import.
    Column("draft_version", Integer),
    UniqueConstraint("course_id", "revision", name="uq_central_course_revision"),
    Index("ix_central_course_revision_course", "course_id"),
)

central_course_draft = Table(
    "central_course_draft",
    metadata,
    Column("course_id", String(64), primary_key=True),
    Column("version", Integer, primary_key=True),
    # The version this save was made over (0: the published revision).
    Column("based_on", Integer, nullable=False, server_default="0"),
    Column("course_yaml", Text, nullable=False),
    Column("markdown_name", String(120), nullable=False),
    Column("markdown", Text, nullable=False),
    Column("pictures", Text, nullable=False, server_default="{}"),
    Column("saved_at", DateTime(timezone=True), nullable=False),
    # The person, by chapter and the chapter's internal user id (CS7).
    Column("saved_by_chapter_id", String(36), nullable=False, server_default=""),
    Column("saved_by_user_id", String(64), nullable=False, server_default=""),
    Column("saved_by_name", String(255), nullable=False, server_default=""),
)

central_course_picture = Table(
    "central_course_picture",
    metadata,
    # SHA-256 of the bytes, hex.
    Column("digest", String(64), primary_key=True),
    Column("content_type", String(32), nullable=False),
    Column("size", Integer, nullable=False),
    Column("data", LargeBinary, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

#: The columns a draft save or a revision carries as the course's text.
TEXT_COLUMNS = ("course_yaml", "markdown_name", "markdown", "pictures")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _pictures_in(row: Any) -> dict[str, Any]:
    d = dict(row)
    try:
        d["pictures"] = json.loads(d.get("pictures") or "{}")
    except ValueError:
        d["pictures"] = {}
    return d


def _pictures_out(values: dict[str, Any]) -> dict[str, Any]:
    out = dict(values)
    if "pictures" in out and not isinstance(out["pictures"], str):
        out["pictures"] = json.dumps(out["pictures"], sort_keys=True)
    return out


class Conflict(Exception):
    """A draft save over a version newer than the one it was based on (D3).
    ``latest`` is the newer save: who made it and when."""

    def __init__(self, latest: dict[str, Any]) -> None:
        super().__init__("conflict")
        self.latest = latest


class CourseStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    # --- courses ---------------------------------------------------------------------

    async def create_course(self, course_id: str, folder: str, created_by: str = "",
                            now: Optional[datetime] = None) -> dict[str, Any]:
        async with self._engine.begin() as conn:
            await conn.execute(central_course.insert().values(
                id=course_id, folder=folder, created_at=now or _now(), created_by=created_by[:255]))
        return await self.get_course(course_id)  # type: ignore[return-value]

    async def get_course(self, course_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_course).where(
                central_course.c.id == course_id))).mappings().first()
        return dict(r) if r else None

    async def list_courses(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_course).order_by(
                central_course.c.id))).mappings().all()
        return [dict(r) for r in rows]

    async def update_course(self, course_id: str, values: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(central_course).where(
                central_course.c.id == course_id).values(updated_at=_now(), **values))

    # --- revisions -------------------------------------------------------------------

    async def add_revision(self, values: dict[str, Any], now: Optional[datetime] = None
                           ) -> dict[str, Any]:
        row = {"id": str(uuid.uuid4()), "created_at": now or _now(), **_pictures_out(values)}
        async with self._engine.begin() as conn:
            await conn.execute(central_course_revision.insert().values(**row))
        return await self.get_revision(row["id"])  # type: ignore[return-value]

    async def get_revision(self, revision_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_course_revision).where(
                central_course_revision.c.id == revision_id))).mappings().first()
        return _pictures_in(r) if r else None

    async def list_revisions(self, course_id: str) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_course_revision).where(
                central_course_revision.c.course_id == course_id).order_by(
                central_course_revision.c.created_at))).mappings().all()
        return [_pictures_in(r) for r in rows]

    async def publish(self, course_id: str, revision_id: str, by: str,
                      now: Optional[datetime] = None) -> None:
        """Make ``revision_id`` the course's live revision."""
        when = now or _now()
        async with self._engine.begin() as conn:
            await conn.execute(update(central_course).where(central_course.c.id == course_id).values(
                published_revision_id=revision_id, published_at=when, published_by=by[:255],
                updated_at=when))

    async def published(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        """Every course with a live revision and not retired, with that revision."""
        async with self._engine.begin() as conn:
            courses = (await conn.execute(select(central_course).where(
                central_course.c.retired_at.is_(None),
                central_course.c.published_revision_id.is_not(None)).order_by(
                central_course.c.id))).mappings().all()
            ids = [c["published_revision_id"] for c in courses]
            revs = (await conn.execute(select(central_course_revision).where(
                central_course_revision.c.id.in_(ids)))).mappings().all() if ids else []
        by_id = {r["id"]: _pictures_in(r) for r in revs}
        return [(dict(c), by_id[c["published_revision_id"]]) for c in courses
                if c["published_revision_id"] in by_id]

    # --- drafts (D3) -----------------------------------------------------------------

    async def save_draft(self, course_id: str, based_on: int, values: dict[str, Any],
                         who: dict[str, Any], now: Optional[datetime] = None) -> dict[str, Any]:
        """Save a new version of the course's draft over ``based_on``. Raises
        :class:`Conflict` naming the newer save when ``based_on`` is not the
        latest: never overwrites."""
        when = now or _now()
        async with self._engine.begin() as conn:
            # Lock the course's row: two saves over the same version cannot both win.
            course = (await conn.execute(select(central_course).where(
                central_course.c.id == course_id).with_for_update())).mappings().first()
            if course is None:
                raise LookupError(course_id)
            latest = int(course["draft_version"] or 0)
            if based_on != latest:
                r = (await conn.execute(select(central_course_draft).where(
                    central_course_draft.c.course_id == course_id,
                    central_course_draft.c.version == latest))).mappings().first()
                raise Conflict(_pictures_in(r) if r else {"version": latest})
            version = latest + 1
            await conn.execute(central_course_draft.insert().values(
                course_id=course_id, version=version, based_on=based_on, saved_at=when,
                saved_by_chapter_id=str(who.get("chapterId") or "")[:36],
                saved_by_user_id=str(who.get("userId") or "")[:64],
                saved_by_name=str(who.get("name") or "")[:255],
                **_pictures_out({k: values[k] for k in TEXT_COLUMNS if k in values})))
            await conn.execute(update(central_course).where(central_course.c.id == course_id).values(
                draft_version=version, draft_state=course["draft_state"] or "open", updated_at=when))
        return await self.get_draft(course_id, version)  # type: ignore[return-value]

    async def get_draft(self, course_id: str, version: int) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_course_draft).where(
                central_course_draft.c.course_id == course_id,
                central_course_draft.c.version == version))).mappings().first()
        return _pictures_in(r) if r else None

    async def list_drafts(self, course_id: str) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_course_draft).where(
                central_course_draft.c.course_id == course_id).order_by(
                central_course_draft.c.version))).mappings().all()
        return [_pictures_in(r) for r in rows]

    # --- pictures (CE8, D8) ----------------------------------------------------------

    async def put_picture(self, digest: str, content_type: str, data: bytes,
                          now: Optional[datetime] = None) -> None:
        """Store a picture once: a second put of the same bytes is a no-op."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        stmt = pg_insert(central_course_picture).values(
            digest=digest, content_type=content_type, size=len(data), data=data,
            created_at=now or _now()).on_conflict_do_nothing(index_elements=["digest"])
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def get_picture(self, digest: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_course_picture).where(
                central_course_picture.c.digest == digest))).mappings().first()
        return dict(r) if r else None

    async def count(self) -> int:
        async with self._engine.begin() as conn:
            return int((await conn.execute(select(func.count()).select_from(central_course))).scalar() or 0)


_stores: dict[str, CourseStore] = {}
#: A test sets this to an in-memory store.
_override: Optional[Any] = None


def course_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = CourseStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _override
    _override = store
