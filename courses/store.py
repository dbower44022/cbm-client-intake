"""What the training courses keep in the application database
(prds/training-app-plan.md § 6, TR9). People are keyed by their CRM user id.

- ``training_progress``: one row per step ticked or checkpoint answered, by
  user, course and item; saved as the trainee goes (decision 6).
- ``training_completion``: one row per user, course, revision and attempt,
  with the checkpoint answers copied in, so a later edit of the course never
  changes what was recorded. A retake (training center phase 2, decision 6)
  sets ``restarted_at`` on the completion it starts from; the next Finish
  records the next attempt.
- ``training_dismissal``: a reminder dismissed until the next significant
  revision (phase 2): one row per user, course and N.
- ``training_onboarding_write``: the TR10 writes and their outcome (phase 4).
- ``training_help``: each question asked of the help agent, its answer and
  its cost, by course, revision and step, never by person (TR11, TR12;
  phase 5). The month's spend is summed from it.
- ``course_copy``, ``course_copy_picture``, ``course_copy_state``: the
  central system's published courses as this chapter fetched them
  (prds/145-course-editor-plan.md D9, task 4): each course's texts, each
  picture once by digest, and one row saying which published set they are
  and when the central system was last asked. ``CourseCopyStore``;
  ``courses/sync.py`` holds the rules.

Real people's records, so the sandbox reset keeps them
(``core/sandbox_reset.KEEP_TABLES``). One store per process; it borrows the
shared pool. In tests the in-memory twin is ``tests/courses_fakes.MemoryCourseStore``.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (Boolean, Column, DateTime, Float, Index, Integer, LargeBinary, String,
                        Table, Text, UniqueConstraint, and_, delete, func, select)
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import metadata, shared_engine

training_progress = Table(
    "training_progress",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("user_id", String(32), nullable=False),
    Column("course_id", String(64), nullable=False),
    Column("revision", String(16), nullable=False),
    Column("item_key", String(32), nullable=False),
    Column("done_at", DateTime(timezone=True), nullable=False),
    Column("answer", Text),
    UniqueConstraint("user_id", "course_id", "item_key", name="uq_training_progress_item"),
)

training_completion = Table(
    "training_completion",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("user_id", String(32), nullable=False),
    Column("user_name", String(255), nullable=False, server_default=""),
    Column("course_id", String(64), nullable=False),
    Column("revision", String(16), nullable=False),
    Column("completed_at", DateTime(timezone=True), nullable=False),
    Column("answers", Text, nullable=False, server_default="{}"),
    Column("attempt", Integer, nullable=False, server_default="1"),
    Column("restarted_at", DateTime(timezone=True)),
    UniqueConstraint("user_id", "course_id", "revision", "attempt",
                     name="uq_training_completion"),
    Index("ix_training_completion_course", "course_id", "completed_at"),
)

training_dismissal = Table(
    "training_dismissal",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("user_id", String(32), nullable=False),
    Column("course_id", String(64), nullable=False),
    Column("major", Integer, nullable=False),
    Column("dismissed_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("user_id", "course_id", "major", name="uq_training_dismissal"),
)

training_onboarding_write = Table(
    "training_onboarding_write",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("user_id", String(32), nullable=False),
    Column("mentor_profile_id", String(32), nullable=False),
    Column("written_at", DateTime(timezone=True), nullable=False),
    Column("outcome", Text, nullable=False),
)


training_help = Table(
    "training_help",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("course_id", String(64), nullable=False),
    Column("revision", String(16), nullable=False),
    Column("step", String(32), nullable=False),
    Column("question", Text, nullable=False),
    Column("answer", Text, nullable=False, server_default=""),
    Column("status", String(16), nullable=False, server_default="answered"),
    Column("cost", Float, nullable=False, server_default="0"),
    Column("asked_at", DateTime(timezone=True), nullable=False),
    Index("ix_training_help_course", "course_id", "asked_at"),
    Index("ix_training_help_asked", "asked_at"),
)

# --- the central system's published courses, as this chapter fetched them (task 4) -----------

course_copy = Table(
    "course_copy",
    metadata,
    Column("course_id", String(64), primary_key=True),
    Column("folder", String(120), nullable=False),
    Column("revision", String(16), nullable=False),
    Column("revision_id", String(36), nullable=False, server_default=""),
    Column("course_yaml", Text, nullable=False),
    Column("markdown_name", String(120), nullable=False),
    Column("markdown", Text, nullable=False),
    # name -> digest, as JSON
    Column("pictures", Text, nullable=False, server_default="{}"),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)

course_copy_picture = Table(
    "course_copy_picture",
    metadata,
    Column("digest", String(64), primary_key=True),
    Column("content_type", String(32), nullable=False),
    Column("size", Integer, nullable=False),
    Column("data", LargeBinary, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
)

course_copy_state = Table(
    "course_copy_state",
    metadata,
    Column("id", String(16), primary_key=True),          # always "central"
    Column("version", String(64), nullable=False, server_default=""),
    Column("count", Integer, nullable=False, server_default="0"),
    # Whether the central system offers courses, as last asked: false after a
    # 404 (courses off there) or an older API, so the repository copy is served.
    Column("offered", Boolean, nullable=False, server_default="false"),
    Column("fetched_at", DateTime(timezone=True)),
    Column("checked_at", DateTime(timezone=True)),
    Column("result", String(16), nullable=False, server_default=""),
    Column("message", Text, nullable=False, server_default=""),
)

STATE_ID = "central"


def _month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _completion(r: Any) -> dict[str, Any]:
    d = dict(r)
    try:
        d["answers"] = json.loads(d.get("answers") or "{}")
    except ValueError:
        d["answers"] = {}
    return d


class CourseStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def progress(self, user_id: str, course_id: str) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(training_progress).where(and_(
                training_progress.c.user_id == user_id,
                training_progress.c.course_id == course_id)))).mappings().all()
        return [dict(r) for r in rows]

    async def progress_counts(self, user_id: str) -> dict[str, list[dict[str, Any]]]:
        """Every course's progress rows for one person, by course."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(training_progress).where(
                training_progress.c.user_id == user_id))).mappings().all()
        out: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            out.setdefault(r["course_id"], []).append(dict(r))
        return out

    async def save_item(self, user_id: str, course_id: str, revision: str, item_key: str,
                        answer: Optional[str] = None, now: Optional[datetime] = None
                        ) -> dict[str, Any]:
        """Tick a step (``answer`` None) or save a checkpoint answer; a second
        save of the same item replaces the first."""
        now = now or _now()
        row = {"id": str(uuid.uuid4()), "user_id": user_id, "course_id": course_id,
               "revision": revision, "item_key": item_key, "done_at": now, "answer": answer}
        async with self._engine.begin() as conn:
            got = (await conn.execute(
                pg_insert(training_progress).values(**row)
                .on_conflict_do_update(constraint="uq_training_progress_item",
                                       set_={"revision": revision, "done_at": now,
                                             "answer": answer})
                .returning(training_progress))).mappings().first()
        return dict(got)

    async def clear_item(self, user_id: str, course_id: str, item_key: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(delete(training_progress).where(and_(
                training_progress.c.user_id == user_id,
                training_progress.c.course_id == course_id,
                training_progress.c.item_key == item_key)))

    async def clear_items(self, user_id: str, course_id: str, item_keys: list[str]) -> None:
        if not item_keys:
            return
        async with self._engine.begin() as conn:
            await conn.execute(delete(training_progress).where(and_(
                training_progress.c.user_id == user_id,
                training_progress.c.course_id == course_id,
                training_progress.c.item_key.in_(item_keys))))

    async def complete(self, user_id: str, user_name: str, course_id: str, revision: str,
                       answers: dict[str, Any], now: Optional[datetime] = None
                       ) -> tuple[dict[str, Any], bool]:
        """Record the completion; ``(row, created)``.

        The attempt rule (training center phase 2): the newest attempt at this
        revision not restarted is returned with False, so a second press of
        Finish never records twice; a restarted one (or none) is followed by
        the next attempt number. Two presses racing after a restart both aim
        at the same attempt, and the key keeps one."""
        now = now or _now()
        key = and_(training_completion.c.user_id == user_id,
                   training_completion.c.course_id == course_id,
                   training_completion.c.revision == revision)
        async with self._engine.begin() as conn:
            newest = (await conn.execute(select(training_completion).where(key)
                                         .order_by(training_completion.c.attempt.desc())
                                         .limit(1))).mappings().first()
            if newest is not None and newest["restarted_at"] is None:
                return _completion(newest), False
            attempt = int(newest["attempt"]) + 1 if newest is not None else 1
            row = {"id": str(uuid.uuid4()), "user_id": user_id, "user_name": user_name or "",
                   "course_id": course_id, "revision": revision, "completed_at": now,
                   "answers": json.dumps(answers), "attempt": attempt}
            got = (await conn.execute(
                pg_insert(training_completion).values(**row)
                .on_conflict_do_nothing(constraint="uq_training_completion")
                .returning(training_completion))).mappings().first()
            if got is not None:
                return _completion(got), True
            old = (await conn.execute(select(training_completion).where(and_(
                key, training_completion.c.attempt == attempt)))).mappings().first()
        return _completion(old), False

    async def restart(self, user_id: str, course_id: str, completion_id: str,
                      now: Optional[datetime] = None) -> int:
        """A retake (decision 6): mark the completion it starts from and
        clear every tick and answer the person has in the course, in one
        transaction. Every completion stays. The number of completions
        marked (0 when it was already restarted, or is not theirs)."""
        async with self._engine.begin() as conn:
            res = await conn.execute(training_completion.update().where(and_(
                training_completion.c.id == completion_id,
                training_completion.c.user_id == user_id,
                training_completion.c.course_id == course_id,
                training_completion.c.restarted_at.is_(None))).values(restarted_at=now or _now()))
            marked = int(res.rowcount or 0)
            if marked:
                await conn.execute(delete(training_progress).where(and_(
                    training_progress.c.user_id == user_id,
                    training_progress.c.course_id == course_id)))
        return marked

    async def completions(self, user_id: str) -> list[dict[str, Any]]:
        """Every completion of one person, newest first."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(training_completion).where(
                training_completion.c.user_id == user_id)
                .order_by(training_completion.c.completed_at.desc()))).mappings().all()
        return [_completion(r) for r in rows]

    async def dismissals(self, user_id: str) -> list[dict[str, Any]]:
        """Every reminder one person dismissed."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(training_dismissal).where(
                training_dismissal.c.user_id == user_id))).mappings().all()
        return [dict(r) for r in rows]

    async def dismiss(self, user_id: str, course_id: str, major: int,
                      now: Optional[datetime] = None) -> dict[str, Any]:
        """Dismiss the reminder at significant revision ``major``; a second
        dismissal at the same N keeps the first."""
        row = {"id": str(uuid.uuid4()), "user_id": user_id, "course_id": course_id,
               "major": major, "dismissed_at": now or _now()}
        async with self._engine.begin() as conn:
            got = (await conn.execute(
                pg_insert(training_dismissal).values(**row)
                .on_conflict_do_nothing(constraint="uq_training_dismissal")
                .returning(training_dismissal))).mappings().first()
            if got is None:
                got = (await conn.execute(select(training_dismissal).where(and_(
                    training_dismissal.c.user_id == user_id,
                    training_dismissal.c.course_id == course_id,
                    training_dismissal.c.major == major)))).mappings().first()
        return dict(got)

    async def undismiss(self, user_id: str, course_id: str, major: int) -> int:
        """Remove one person's dismissal at significant revision ``major``;
        the number of rows removed (0 or 1)."""
        async with self._engine.begin() as conn:
            res = await conn.execute(delete(training_dismissal).where(and_(
                training_dismissal.c.user_id == user_id,
                training_dismissal.c.course_id == course_id,
                training_dismissal.c.major == major)))
        return int(res.rowcount or 0)

    async def course_records(self, course_id: str) -> dict[str, list[dict[str, Any]]]:
        """Everyone's progress, completions and dismissals in one course: the
        training report's read (TR5, phase 3)."""
        async with self._engine.begin() as conn:
            progress = (await conn.execute(select(training_progress).where(
                training_progress.c.course_id == course_id))).mappings().all()
            done = (await conn.execute(select(training_completion).where(
                training_completion.c.course_id == course_id)
                .order_by(training_completion.c.completed_at.desc()))).mappings().all()
            dismissed = (await conn.execute(select(training_dismissal).where(
                training_dismissal.c.course_id == course_id))).mappings().all()
        return {"progress": [dict(r) for r in progress],
                "completions": [_completion(r) for r in done],
                "dismissals": [dict(r) for r in dismissed]}

    async def onboarding_writes(self, user_id: str) -> list[dict[str, Any]]:
        """One person's TR10 tick attempts, newest first (phase 4)."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(training_onboarding_write).where(
                training_onboarding_write.c.user_id == user_id)
                .order_by(training_onboarding_write.c.written_at.desc()))).mappings().all()
        return [dict(r) for r in rows]

    async def record_onboarding_write(self, user_id: str, mentor_profile_id: str, outcome: str,
                                      now: Optional[datetime] = None) -> dict[str, Any]:
        """Keep one TR10 tick attempt and its outcome."""
        row = {"id": str(uuid.uuid4()), "user_id": user_id,
               "mentor_profile_id": mentor_profile_id or "", "written_at": now or _now(),
               "outcome": outcome}
        async with self._engine.begin() as conn:
            await conn.execute(training_onboarding_write.insert().values(**row))
        return row

    async def record_help(self, course_id: str, revision: str, step: str, question: str,
                          answer: str, status: str, cost: float,
                          now: Optional[datetime] = None) -> dict[str, Any]:
        """Keep one question and its answer (TR12): no person, ever."""
        row = {"id": str(uuid.uuid4()), "course_id": course_id, "revision": revision,
               "step": step, "question": question, "answer": answer or "",
               "status": status, "cost": float(cost or 0), "asked_at": now or _now()}
        async with self._engine.begin() as conn:
            await conn.execute(training_help.insert().values(**row))
        return row

    async def help_spent_this_month(self, now: Optional[datetime] = None) -> float:
        """What the help agent has cost since the first of this month (UTC)."""
        first = _month_start(now or _now())
        async with self._engine.begin() as conn:
            total = (await conn.execute(select(func.coalesce(func.sum(training_help.c.cost), 0.0))
                                        .where(training_help.c.asked_at >= first))).scalar()
        return float(total or 0.0)

    async def help_for_course(self, course_id: str) -> list[dict[str, Any]]:
        """Every question asked in one course, newest first (TR12, the report)."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(training_help).where(
                training_help.c.course_id == course_id)
                .order_by(training_help.c.asked_at.desc()))).mappings().all()
        return [dict(r) for r in rows]


def _copy(r: Any) -> dict[str, Any]:
    d = dict(r)
    try:
        d["pictures"] = json.loads(d.get("pictures") or "{}")
    except ValueError:
        d["pictures"] = {}
    return d


class CourseCopyStore:
    """The fetched copies (task 4), in Postgres. In tests the in-memory twin
    is ``tests/courses_fakes.MemoryCopyStore``."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def state(self) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            row = (await conn.execute(select(course_copy_state).where(
                course_copy_state.c.id == STATE_ID))).mappings().first()
        return dict(row) if row else None

    async def save_state(self, **values: Any) -> None:
        """Upsert the one state row with ``values``."""
        async with self._engine.begin() as conn:
            stmt = pg_insert(course_copy_state).values(id=STATE_ID, **values)
            await conn.execute(stmt.on_conflict_do_update(
                index_elements=[course_copy_state.c.id], set_=values))

    async def copies(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(course_copy).order_by(
                course_copy.c.folder))).mappings().all()
        return [_copy(r) for r in rows]

    async def picture_digests(self) -> set[str]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(course_copy_picture.c.digest))).all()
        return {r[0] for r in rows}

    async def put_picture(self, digest: str, content_type: str, data: bytes,
                          now: Optional[datetime] = None) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(pg_insert(course_copy_picture).values(
                digest=digest, content_type=content_type, size=len(data), data=bytes(data),
                fetched_at=now or _now()).on_conflict_do_nothing(
                index_elements=[course_copy_picture.c.digest]))

    async def pictures(self, digests: set[str]) -> dict[str, dict[str, Any]]:
        if not digests:
            return {}
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(course_copy_picture).where(
                course_copy_picture.c.digest.in_(sorted(digests))))).mappings().all()
        return {r["digest"]: dict(r) for r in rows}

    async def replace(self, version: str, courses: list[dict[str, Any]],
                      now: Optional[datetime] = None) -> None:
        """Make ``courses`` the copy, in one transaction, and record
        ``version``: a chapter never serves half of one set and half of
        another. Pictures no course shows any more are dropped."""
        when = now or _now()
        keep: set[str] = set()
        async with self._engine.begin() as conn:
            await conn.execute(delete(course_copy))
            for c in courses:
                keep.update((c.get("pictures") or {}).values())
                await conn.execute(course_copy.insert().values(
                    course_id=c["id"], folder=c["folder"], revision=c["revision"],
                    revision_id=c.get("revisionId") or "", course_yaml=c["courseYaml"],
                    markdown_name=c["markdownName"], markdown=c["markdown"],
                    pictures=json.dumps(c.get("pictures") or {}, sort_keys=True),
                    fetched_at=when))
            drop = delete(course_copy_picture)
            if keep:
                drop = drop.where(course_copy_picture.c.digest.not_in(sorted(keep)))
            await conn.execute(drop)
            values = {"version": version, "count": len(courses), "offered": True,
                      "fetched_at": when, "checked_at": when, "result": "ok", "message": ""}
            await conn.execute(pg_insert(course_copy_state).values(id=STATE_ID, **values)
                               .on_conflict_do_update(index_elements=[course_copy_state.c.id],
                                                      set_=values))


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


_copy_stores: dict[str, CourseCopyStore] = {}
_copy_override: Optional[Any] = None


def copy_store(settings: Settings):
    """The fetched copies' store, one per process, or None without a database."""
    if _copy_override is not None:
        return _copy_override
    if not settings.store_enabled:
        return None
    store = _copy_stores.get(settings.database_url)
    if store is None:
        store = _copy_stores[settings.database_url] = CourseCopyStore(settings.database_url)
    return store


def use_copies(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres copy store (None restores)."""
    global _copy_override
    _copy_override = store
