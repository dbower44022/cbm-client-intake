"""What the central system keeps about each chapter (prds/central-services-plan.md
CS5, CS6).

- ``central_chapter``: one row per chapter. Identity (name, abbreviation, short
  name), status (enrolling, active, suspended, left), the application's and the
  CRM's web addresses, support contacts, the enrollment and token state, and
  what the chapter's last request said: its version, release tag and API
  version, and when it was heard.

Codes and tokens are never stored, only their SHA-256 hashes
(``core.enrollment.digest``): the live code's, the live token's, the last used
code's (so a second use is refused as used, not as unknown) and the revoked
token's (so a revoked chapter is told so, with its status, not "not known").

- ``central_person`` (phase 2): the people list, keyed by chapter and the
  chapter's internal user id, with the central roles each holds.
- ``central_handoff`` (phase 2): the one-time sign-in tickets, by hash only.
- ``central_report`` and ``central_report_screenshot`` (phase 3), with the
  triage columns of phase 4, and ``central_report_event`` (phase 4): each
  report's history, conversation and internal notes.
- ``central_report_follower`` (phase 5, CS19): who follows a triaged report
  and who supports it, by chapter and internal user id.
- ``central_history`` and ``central_admin_code`` (phase 6): the central
  system's own administrator history, and the one-time administrator codes
  the deployment's console issues, by hash only.
- ``central_release_note`` and ``central_publish_key`` (prds/132-release-notes-plan.md,
  task 1): the published release notes, one per week and kind, and the
  publishing key's hash (``ReleaseNoteStore``).

Real configuration, never training data: the sandbox reset keeps it
(``core/sandbox_reset.KEEP_TABLES``). One store per process; it borrows the
shared pool. The in-memory twin for tests is ``tests/central_fakes.MemoryChapterStore``.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import (Boolean, Column, Date, DateTime, Index, Integer, LargeBinary, String, Table, Text,
                        UniqueConstraint, false, or_, select, update)

from core.config import Settings
from core.store import metadata, shared_engine

central_chapter = Table(
    "central_chapter",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("name", String(120), nullable=False),
    Column("abbreviation", String(16), nullable=False, server_default=""),
    Column("short_name", String(60), nullable=False, server_default=""),
    Column("status", String(16), nullable=False, server_default="enrolling"),
    Column("app_url", Text, nullable=False, server_default=""),
    Column("crm_url", Text, nullable=False, server_default=""),
    Column("support_contacts", Text, nullable=False, server_default="[]"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", String(255), nullable=False, server_default=""),
    Column("updated_at", DateTime(timezone=True)),
    Column("enroll_code_hash", String(64)),
    Column("enroll_expires_at", DateTime(timezone=True)),
    Column("enroll_issued_at", DateTime(timezone=True)),
    Column("enroll_issued_by", String(255), nullable=False, server_default=""),
    Column("used_code_hash", String(64)),
    Column("token_hash", String(64)),
    Column("enrolled_at", DateTime(timezone=True)),
    Column("revoked_token_hash", String(64)),
    Column("revoked_at", DateTime(timezone=True)),
    Column("revoked_by", String(255), nullable=False, server_default=""),
    Column("last_version", String(32), nullable=False, server_default=""),
    Column("last_release_tag", String(64), nullable=False, server_default=""),
    Column("last_api_version", String(16), nullable=False, server_default=""),
    Column("last_heard_at", DateTime(timezone=True)),
    Index("ix_central_chapter_token", "token_hash"),
    Index("ix_central_chapter_code", "enroll_code_hash"),
    Index("ix_central_chapter_used", "used_code_hash"),
    Index("ix_central_chapter_revoked", "revoked_token_hash"),
)

#: The columns an administrator edits (Edit), as stored.
EDITABLE = ("name", "abbreviation", "short_name", "app_url", "crm_url", "support_contacts")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _row(r: Any) -> dict[str, Any]:
    d = dict(r)
    try:
        d["support_contacts"] = json.loads(d.get("support_contacts") or "[]")
    except ValueError:
        d["support_contacts"] = []
    return d


def _stored(values: dict[str, Any]) -> dict[str, Any]:
    out = dict(values)
    if "support_contacts" in out and not isinstance(out["support_contacts"], str):
        out["support_contacts"] = json.dumps(out["support_contacts"])
    return out


class ChapterStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def create(self, values: dict[str, Any], created_by: str = "",
                     now: Optional[datetime] = None) -> dict[str, Any]:
        row = {"id": str(uuid.uuid4()), "created_at": now or _now(), "created_by": created_by,
               "status": "enrolling", **_stored(values)}
        async with self._engine.begin() as conn:
            await conn.execute(central_chapter.insert().values(**row))
        return await self.get(row["id"])  # type: ignore[return-value]

    async def get(self, chapter_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_chapter).where(
                central_chapter.c.id == chapter_id))).mappings().first()
        return _row(r) if r else None

    async def list(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_chapter).order_by(
                central_chapter.c.name))).mappings().all()
        return [_row(r) for r in rows]

    async def find(self, column: str, value: str) -> Optional[dict[str, Any]]:
        """The chapter whose hash ``column`` holds ``value``: one of the four
        hash columns."""
        if column not in ("token_hash", "enroll_code_hash", "used_code_hash", "revoked_token_hash"):
            raise ValueError(column)
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_chapter).where(
                central_chapter.c[column] == value))).mappings().first()
        return _row(r) if r else None

    async def update(self, chapter_id: str, values: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(central_chapter).where(
                central_chapter.c.id == chapter_id).values(**_stored(values)))

    async def enroll(self, chapter_id: str, code_hash: str, token_hash: str,
                     now: Optional[datetime] = None) -> bool:
        """Trade the live code for a token, once: False when another request
        took the code first."""
        when = now or _now()
        async with self._engine.begin() as conn:
            res = await conn.execute(update(central_chapter).where(
                central_chapter.c.id == chapter_id,
                central_chapter.c.enroll_code_hash == code_hash).values(
                token_hash=token_hash, enrolled_at=when, status="active",
                used_code_hash=code_hash, enroll_code_hash=None, enroll_expires_at=None,
                revoked_token_hash=None, updated_at=when))
        return bool(res.rowcount)

    async def heard(self, chapter_id: str, version: str, release_tag: str, api_version: str,
                    now: Optional[datetime] = None) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(central_chapter).where(
                central_chapter.c.id == chapter_id).values(
                last_version=version[:32], last_release_tag=release_tag[:64],
                last_api_version=api_version[:16], last_heard_at=now or _now()))

    async def name_taken(self, name: str, abbreviation: str, but: str = "") -> Optional[str]:
        """The field already used by another chapter, if any."""
        conds = [central_chapter.c.name.ilike(name)]
        if abbreviation:
            conds.append(central_chapter.c.abbreviation.ilike(abbreviation))
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_chapter).where(or_(*conds)))).mappings().all()
        for r in rows:
            if r["id"] == but:
                continue
            return "name" if r["name"].lower() == name.lower() else "abbreviation"
        return None


# --- phase 2: the people list and the sign-in tickets (CS7, CS9, CS14) -------------------

central_person = Table(
    "central_person",
    metadata,
    Column("chapter_id", String(36), primary_key=True),
    # The chapter's internal user id, never the user name (CS7, amended 12-12-26).
    Column("user_id", String(64), primary_key=True),
    Column("user_name", String(255), nullable=False, server_default=""),
    Column("name", String(255), nullable=False, server_default=""),
    Column("email", String(255), nullable=False, server_default=""),
    # The central roles held, comma-separated; empty is a member.
    Column("roles", Text, nullable=False, server_default=""),
    Column("first_seen_at", DateTime(timezone=True), nullable=False),
    Column("last_seen_at", DateTime(timezone=True), nullable=False),
    Column("roles_changed_at", DateTime(timezone=True)),
    Column("roles_changed_by", String(255), nullable=False, server_default=""),
)

central_handoff = Table(
    "central_handoff",
    metadata,
    Column("ticket_hash", String(64), primary_key=True),
    Column("chapter_id", String(36), nullable=False),
    Column("user_id", String(64), nullable=False),
    Column("user_name", String(255), nullable=False, server_default=""),
    Column("name", String(255), nullable=False, server_default=""),
    Column("email", String(255), nullable=False, server_default=""),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("used_at", DateTime(timezone=True)),
    Index("ix_central_handoff_created", "created_at"),
)

#: The central system's own administrator history (phase 6, OPEN-ITEMS #116
#: item 4): what ``core.action_log`` writes through a CRM, kept here, so a
#: central deployment with no CRM loses none of it. ``details`` is JSON, with
#: ``fields`` as ``{"from", "to"}`` like the CRM's action log.
central_history = Table(
    "central_history",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("at", DateTime(timezone=True), nullable=False),
    Column("actor_chapter_id", String(36), nullable=False, server_default=""),
    Column("actor_user_id", String(64), nullable=False, server_default=""),
    Column("actor_name", String(255), nullable=False, server_default=""),
    Column("category", String(40), nullable=False, server_default=""),
    Column("action", String(80), nullable=False, server_default=""),
    Column("summary", Text, nullable=False, server_default=""),
    Column("details", Text, nullable=False, server_default="{}"),
    Index("ix_central_history_at", "at"),
)

#: One-time administrator codes (phase 6, stop 6a ruling 1): issued by
#: ``python -m central.bootstrap`` in the deployment's console, claimed once
#: from the member's page. Only the hash is kept.
central_admin_code = Table(
    "central_admin_code",
    metadata,
    Column("code_hash", String(64), primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("used_at", DateTime(timezone=True)),
    Column("used_by", String(255), nullable=False, server_default=""),
)


def _person(r: Any) -> dict[str, Any]:
    d = dict(r)
    d["roles"] = [x for x in (d.get("roles") or "").split(",") if x]
    return d


class PeopleStore:
    """Postgres store of the people list and the one-time sign-in tickets."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def seen(self, chapter_id: str, user_id: str, user_name: str, name: str, email: str,
                   now: Optional[datetime] = None) -> dict[str, Any]:
        """Record a sign-in: a new row as a member, or the name and email
        refreshed on a known one. Roles are never touched here."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        when = now or _now()
        values = {"user_name": user_name[:255], "name": name[:255], "email": email[:255],
                  "last_seen_at": when}
        stmt = pg_insert(central_person).values(chapter_id=chapter_id, user_id=user_id,
                                                first_seen_at=when, roles="", **values)
        stmt = stmt.on_conflict_do_update(index_elements=["chapter_id", "user_id"], set_=values)
        async with self._engine.begin() as conn:
            await conn.execute(stmt)
        return await self.get(chapter_id, user_id)  # type: ignore[return-value]

    async def get(self, chapter_id: str, user_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_person).where(
                central_person.c.chapter_id == chapter_id,
                central_person.c.user_id == user_id))).mappings().first()
        return _person(r) if r else None

    async def list(self) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_person).order_by(
                central_person.c.name))).mappings().all()
        return [_person(r) for r in rows]

    async def set_roles(self, chapter_id: str, user_id: str, roles: list[str], by: str,
                        now: Optional[datetime] = None) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(update(central_person).where(
                central_person.c.chapter_id == chapter_id,
                central_person.c.user_id == user_id).values(
                roles=",".join(roles), roles_changed_at=now or _now(), roles_changed_by=by[:255]))

    async def add_ticket(self, values: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            # Tickets older than a day are of no use, even as a record.
            await conn.execute(central_handoff.delete().where(
                central_handoff.c.created_at < _now() - timedelta(days=1)))
            await conn.execute(central_handoff.insert().values(**values))

    async def take_ticket(self, ticket_hash: str, now: Optional[datetime] = None
                          ) -> tuple[Optional[dict[str, Any]], bool]:
        """The ticket and whether this call used it: once only, even when two
        requests race."""
        when = now or _now()
        async with self._engine.begin() as conn:
            res = await conn.execute(update(central_handoff).where(
                central_handoff.c.ticket_hash == ticket_hash,
                central_handoff.c.used_at.is_(None)).values(used_at=when))
            r = (await conn.execute(select(central_handoff).where(
                central_handoff.c.ticket_hash == ticket_hash))).mappings().first()
        return (dict(r) if r else None), bool(res.rowcount)

    # --- the central system's own history (phase 6) ----------------------------------

    async def add_history(self, values: dict[str, Any]) -> None:
        row = dict(values)
        row.setdefault("id", str(uuid.uuid4()))
        row.setdefault("at", _now())
        row["details"] = json.dumps(row.get("details") or {}, default=str)
        async with self._engine.begin() as conn:
            await conn.execute(central_history.insert().values(**row))

    async def list_history(self, limit: int = 1000) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_history).order_by(
                central_history.c.at.desc()).limit(limit))).mappings().all()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["details"] = json.loads(d.get("details") or "{}")
            except ValueError:
                d["details"] = {}
            out.append(d)
        return out

    # --- one-time administrator codes (phase 6) ---------------------------------------

    async def add_admin_code(self, values: dict[str, Any]) -> None:
        async with self._engine.begin() as conn:
            # An unused code is replaced by the newer one: only the last works.
            await conn.execute(central_admin_code.delete().where(
                central_admin_code.c.used_at.is_(None)))
            await conn.execute(central_admin_code.insert().values(**values))

    async def live_admin_code(self, now: Optional[datetime] = None) -> bool:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_admin_code.c.code_hash).where(
                central_admin_code.c.used_at.is_(None),
                central_admin_code.c.expires_at > (now or _now())))).first()
        return r is not None

    async def take_admin_code(self, code_hash: str, by: str, now: Optional[datetime] = None
                              ) -> tuple[Optional[dict[str, Any]], bool]:
        """The code and whether this call used it: once only, even in a race."""
        when = now or _now()
        async with self._engine.begin() as conn:
            res = await conn.execute(update(central_admin_code).where(
                central_admin_code.c.code_hash == code_hash,
                central_admin_code.c.used_at.is_(None)).values(used_at=when, used_by=by[:255]))
            r = (await conn.execute(select(central_admin_code).where(
                central_admin_code.c.code_hash == code_hash))).mappings().first()
        return (dict(r) if r else None), bool(res.rowcount)


_people: dict[str, PeopleStore] = {}
_people_override: Optional[Any] = None


def people_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _people_override is not None:
        return _people_override
    if not settings.store_enabled:
        return None
    store = _people.get(settings.database_url)
    if store is None:
        store = _people[settings.database_url] = PeopleStore(settings.database_url)
    return store


def use_people(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _people_override
    _people_override = store


_stores: dict[str, ChapterStore] = {}
#: A test sets this to an in-memory store.
_override: Optional[Any] = None


def chapter_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = ChapterStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _override
    _override = store


# --- phase 3: reports and their screenshots (CS10, CS11, CS20) ---------------------------

central_report = Table(
    "central_report",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("chapter_id", String(36), nullable=False),
    # The chapter's own id for the report: a report delivered twice is stored once.
    Column("chapter_report_id", String(64), nullable=False),
    Column("reference", String(16), nullable=False),
    Column("kind", String(16), nullable=False),
    Column("title", String(200), nullable=False),
    Column("trying", Text, nullable=False, server_default=""),
    Column("happened", Text, nullable=False, server_default=""),
    Column("expected", Text, nullable=False, server_default=""),
    Column("urgency", String(32), nullable=False, server_default=""),
    # The automatic context (CS10), as JSON: application, page, record id,
    # version, release tag, browser and the browser's recent failures.
    Column("context", Text, nullable=False, server_default="{}"),
    Column("reporter_user_id", String(64), nullable=False),
    Column("reporter_user_name", String(255), nullable=False, server_default=""),
    Column("reporter_name", String(255), nullable=False, server_default=""),
    Column("reporter_email", String(255), nullable=False, server_default=""),
    Column("status", String(32), nullable=False, server_default="new"),
    Column("has_screenshot", Boolean, nullable=False, server_default=false()),
    Column("filed_at", DateTime(timezone=True)),
    Column("received_at", DateTime(timezone=True), nullable=False),
    # Phase 4, triage (CS13 to CS19, central/triage.py).
    Column("summary", String(300), nullable=False, server_default=""),
    Column("priority", String(16), nullable=False, server_default=""),
    Column("owner_chapter_id", String(36), nullable=False, server_default=""),
    Column("owner_user_id", String(64), nullable=False, server_default=""),
    Column("owner_name", String(255), nullable=False, server_default=""),
    Column("target_date", Date),
    Column("target_out_of_turn", Boolean, nullable=False, server_default=false()),
    Column("shipped_version", String(32), nullable=False, server_default=""),
    Column("duplicate_of", String(36), nullable=False, server_default=""),
    Column("prior_status", String(32), nullable=False, server_default=""),
    Column("info_asked_at", DateTime(timezone=True)),
    Column("info_seen_at", DateTime(timezone=True)),
    Column("triaged_at", DateTime(timezone=True)),
    Column("closed_at", DateTime(timezone=True)),
    Column("updated_at", DateTime(timezone=True)),
    UniqueConstraint("chapter_id", "chapter_report_id", name="uq_central_report_chapter_id"),
    Index("ix_central_report_received", "received_at"),
    Index("ix_central_report_reporter", "chapter_id", "reporter_user_id"),
)

central_report_screenshot = Table(
    "central_report_screenshot",
    metadata,
    Column("report_id", String(36), primary_key=True),
    Column("content_type", String(32), nullable=False),
    Column("data", LargeBinary, nullable=False),
    Column("size", Integer, nullable=False),
)

#: A report's history, conversation and internal notes (phase 4, CS14, CS18):
#: one row per event. ``kind`` is ``status`` (a status change), ``field`` (a
#: field changed), ``message`` (the conversation, which the reporter reads)
#: or ``note`` (an internal note the reporter never sees). ``side`` is
#: ``staff``, ``reporter`` or ``system``.
central_report_event = Table(
    "central_report_event",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("report_id", String(36), nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
    Column("kind", String(16), nullable=False),
    Column("side", String(16), nullable=False, server_default="staff"),
    Column("actor_chapter_id", String(36), nullable=False, server_default=""),
    Column("actor_user_id", String(64), nullable=False, server_default=""),
    Column("actor_name", String(255), nullable=False, server_default=""),
    Column("text", Text, nullable=False, server_default=""),
    Column("details", Text, nullable=False, server_default="{}"),
    Index("ix_central_report_event_report", "report_id", "at"),
)

#: Who follows a report, and who supports it (phase 5, CS19): one row per
#: person per report, keyed like the people list by chapter and the chapter's
#: internal user id. Support implies following; the count is the committee's
#: (stop 5a, decision 1: members see only their own support).
central_report_follower = Table(
    "central_report_follower",
    metadata,
    Column("report_id", String(36), primary_key=True),
    Column("chapter_id", String(36), primary_key=True),
    Column("user_id", String(64), primary_key=True),
    Column("supports", Boolean, nullable=False, server_default=false()),
    Column("followed_at", DateTime(timezone=True), nullable=False),
    Column("supported_at", DateTime(timezone=True)),
    Index("ix_central_report_follower_person", "chapter_id", "user_id"),
)

_REPORT_COLUMNS = tuple(c.name for c in central_report.columns)
_EVENT_COLUMNS = tuple(c.name for c in central_report_event.columns)


def _event(r: Any) -> dict[str, Any]:
    d = dict(r)
    try:
        d["details"] = json.loads(d.get("details") or "{}")
    except ValueError:
        d["details"] = {}
    return d


def _report(r: Any) -> dict[str, Any]:
    d = dict(r)
    try:
        d["context"] = json.loads(d.get("context") or "{}")
    except ValueError:
        d["context"] = {}
    return d


class ReportStore:
    """Postgres store of the reports the chapters send."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def add(self, values: dict[str, Any], screenshot: Optional[tuple[str, bytes]] = None
                  ) -> tuple[dict[str, Any], bool]:
        """Store a report once: the stored report and whether this call added
        it (False when the chapter had delivered it before)."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        row = {k: v for k, v in values.items() if k in _REPORT_COLUMNS}
        row["context"] = json.dumps(row.get("context") or {})
        row["has_screenshot"] = screenshot is not None
        async with self._engine.begin() as conn:
            res = await conn.execute(pg_insert(central_report).values(**row).on_conflict_do_nothing(
                index_elements=["chapter_id", "chapter_report_id"]))
            added = bool(res.rowcount)
            if added and screenshot is not None:
                await conn.execute(central_report_screenshot.insert().values(
                    report_id=row["id"], content_type=screenshot[0], data=screenshot[1],
                    size=len(screenshot[1])))
            r = (await conn.execute(select(central_report).where(
                central_report.c.chapter_id == row["chapter_id"],
                central_report.c.chapter_report_id == row["chapter_report_id"]))).mappings().first()
        return _report(r), added

    async def get(self, report_id: str) -> Optional[dict[str, Any]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_report).where(
                central_report.c.id == report_id))).mappings().first()
        return _report(r) if r else None

    async def list(self, chapter_id: str = "", user_id: str = "") -> list[dict[str, Any]]:
        """Every report, newest first; or one person's own."""
        q = select(central_report).order_by(central_report.c.received_at.desc())
        if chapter_id or user_id:
            q = q.where(central_report.c.chapter_id == chapter_id,
                        central_report.c.reporter_user_id == user_id)
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q)).mappings().all()
        return [_report(r) for r in rows]

    async def screenshot(self, report_id: str) -> Optional[tuple[str, bytes]]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_report_screenshot).where(
                central_report_screenshot.c.report_id == report_id))).mappings().first()
        return (r["content_type"], bytes(r["data"])) if r else None

    async def update(self, report_id: str, values: dict[str, Any], events: list[dict[str, Any]],
                     expect_status: Optional[str] = None) -> bool:
        """Change a report and record its events in one transaction. With
        ``expect_status``, only while the report still has that status: False
        when someone else changed it first."""
        row = {k: v for k, v in values.items() if k in _REPORT_COLUMNS}
        if "context" in row:
            row["context"] = json.dumps(row["context"] or {})
        q = update(central_report).where(central_report.c.id == report_id)
        if expect_status is not None:
            q = q.where(central_report.c.status == expect_status)
        async with self._engine.begin() as conn:
            if row:
                res = await conn.execute(q.values(**row))
                if not res.rowcount:
                    return False
            for e in events:
                ev = {k: v for k, v in e.items() if k in _EVENT_COLUMNS}
                ev["details"] = json.dumps(ev.get("details") or {})
                await conn.execute(central_report_event.insert().values(**ev))
        return True

    async def events(self, report_id: str) -> list[dict[str, Any]]:
        """A report's events, oldest first."""
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(central_report_event).where(
                central_report_event.c.report_id == report_id).order_by(
                central_report_event.c.at, central_report_event.c.id))).mappings().all()
        return [_event(r) for r in rows]

    async def drop_screenshot(self, report_id: str, note: str) -> None:
        """Delete a report's screenshot, keeping the report (plan, detail 7)."""
        async with self._engine.begin() as conn:
            await conn.execute(central_report_screenshot.delete().where(
                central_report_screenshot.c.report_id == report_id))
            r = (await conn.execute(select(central_report.c.context).where(
                central_report.c.id == report_id))).mappings().first()
            ctx = {}
            if r:
                try:
                    ctx = json.loads(r["context"] or "{}")
                except ValueError:
                    ctx = {}
            ctx["screenshotNote"] = note
            await conn.execute(update(central_report).where(central_report.c.id == report_id).values(
                has_screenshot=False, context=json.dumps(ctx)))

    # --- phase 5: following and support (CS19) ---------------------------------------------

    async def follower(self, report_id: str, chapter_id: str, user_id: str) -> Optional[dict[str, Any]]:
        t = central_report_follower
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(t).where(t.c.report_id == report_id, t.c.chapter_id == chapter_id,
                                                    t.c.user_id == user_id))).mappings().first()
        return dict(r) if r else None

    async def set_follower(self, report_id: str, chapter_id: str, user_id: str,
                           values: Optional[dict[str, Any]]) -> None:
        """Store one person's following of a report, or remove it (None)."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        t = central_report_follower
        async with self._engine.begin() as conn:
            if values is None:
                await conn.execute(t.delete().where(t.c.report_id == report_id, t.c.chapter_id == chapter_id,
                                                    t.c.user_id == user_id))
                return
            row = {"report_id": report_id, "chapter_id": chapter_id, "user_id": user_id, **values}
            await conn.execute(pg_insert(t).values(**row).on_conflict_do_update(
                index_elements=["report_id", "chapter_id", "user_id"], set_=values))

    async def followed_by(self, chapter_id: str, user_id: str) -> list[dict[str, Any]]:
        """The reports one person follows: their follower rows."""
        t = central_report_follower
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(t).where(t.c.chapter_id == chapter_id,
                                                       t.c.user_id == user_id))).mappings().all()
        return [dict(r) for r in rows]

    async def follow_counts(self) -> dict[str, dict[str, int]]:
        """Each followed report's follower and supporter counts."""
        from sqlalchemy import func

        t = central_report_follower
        q = select(t.c.report_id, func.count().label("followers"),
                   func.count().filter(t.c.supports.is_(True)).label("supporters")).group_by(t.c.report_id)
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q)).mappings().all()
        return {r["report_id"]: {"followers": int(r["followers"]), "supporters": int(r["supporters"])}
                for r in rows}


_reports: dict[str, ReportStore] = {}
_reports_override: Optional[Any] = None


def report_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _reports_override is not None:
        return _reports_override
    if not settings.store_enabled:
        return None
    store = _reports.get(settings.database_url)
    if store is None:
        store = _reports[settings.database_url] = ReportStore(settings.database_url)
    return store


def use_reports(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _reports_override
    _reports_override = store


# --- release notes (prds/132-release-notes-plan.md, task 1, RN4) ----------------------------

central_release_note = Table(
    "central_release_note",
    metadata,
    Column("id", String(36), primary_key=True),
    # The week: its Monday and its Sunday.
    Column("week_start", Date, nullable=False),
    Column("week_end", Date, nullable=False),
    # "executive" (every member) or "technical" (the System Management Team).
    Column("kind", String(16), nullable=False),
    Column("title", String(255), nullable=False),
    # "N.M", from the note's Last Updated line.
    Column("revision", String(16), nullable=False, server_default=""),
    Column("markdown", Text, nullable=False),
    # Kept when the note is published again; ``published_at`` moves.
    Column("first_published_at", DateTime(timezone=True), nullable=False),
    Column("published_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("week_start", "kind", name="uq_central_release_note"),
)

central_publish_key = Table(
    "central_publish_key",
    metadata,
    # Always 1: there is one publishing key, and a new one replaces it.
    Column("id", Integer, primary_key=True),
    Column("key_hash", String(64), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

#: What a publish may change on a note.
NOTE_TEXT = ("week_end", "title", "revision", "markdown")


class ReleaseNoteStore:
    """Postgres store of the release notes and the publishing key's hash. The
    in-memory twin for tests is ``tests/test_central_release_notes.MemoryReleaseNoteStore``."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def list(self) -> list[dict[str, Any]]:
        t = central_release_note
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(t).order_by(t.c.week_start.desc(), t.c.kind))).mappings().all()
        return [dict(r) for r in rows]

    async def put(self, values: dict[str, Any], now: Optional[datetime] = None
                  ) -> tuple[dict[str, Any], str]:
        """Publish one note: ``values`` carries ``week_start``, ``kind`` and
        :data:`NOTE_TEXT`. Returns the note and ``new``, ``changed`` or
        ``same``. A note published again keeps its id and first publication
        time; one whose text is unchanged is not written."""
        when = now or _now()
        t = central_release_note
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(t).where(
                t.c.week_start == values["week_start"], t.c.kind == values["kind"]
            ).with_for_update())).mappings().first()
            if r is None:
                row = {"id": str(uuid.uuid4()), "week_start": values["week_start"], "kind": values["kind"],
                       "first_published_at": when, "published_at": when,
                       **{k: values[k] for k in NOTE_TEXT}}
                await conn.execute(t.insert().values(**row))
                return row, "new"
            if all(r[k] == values[k] for k in NOTE_TEXT):
                return dict(r), "same"
            change = {**{k: values[k] for k in NOTE_TEXT}, "published_at": when}
            await conn.execute(update(t).where(t.c.id == r["id"]).values(**change))
            return {**dict(r), **change}, "changed"

    async def key_hash(self) -> Optional[str]:
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(central_publish_key.c.key_hash).where(
                central_publish_key.c.id == 1))).first()
        return r[0] if r else None

    async def set_key_hash(self, key_hash: str, now: Optional[datetime] = None) -> None:
        """Keep a new key's hash; the old key stops working at once."""
        async with self._engine.begin() as conn:
            await conn.execute(central_publish_key.delete())
            await conn.execute(central_publish_key.insert().values(
                id=1, key_hash=key_hash, created_at=now or _now()))


_notes: dict[str, ReleaseNoteStore] = {}
_notes_override: Optional[Any] = None


def release_note_store(settings: Settings):
    """One store per process when a database is configured, else None."""
    if _notes_override is not None:
        return _notes_override
    if not settings.store_enabled:
        return None
    store = _notes.get(settings.database_url)
    if store is None:
        store = _notes[settings.database_url] = ReleaseNoteStore(settings.database_url)
    return store


def use_release_notes(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _notes_override
    _notes_override = store
