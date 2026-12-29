"""What the central system keeps about each resource (#158,
prds/158-resources-design-plan.md, task 3). The files are in object storage
(``files.py``); everything else is here.

- ``central_resource``: one row per resource: what it is, for whom, who owns
  it (a chapter, or :data:`CENTRAL`) and which version is current.
- ``central_resource_version``: every version (RS6). It is a draft until a
  committee approves it, which gives it its ``number``; an approved version
  never changes.
- ``central_resource_file``: each uploaded file: a version's own, and a
  video's transcript. Its place in storage, its check (task 4) and its copy at
  the second provider (task 5).
- ``central_resource_submission``: a chapter's request that the central
  Committee make its resource central (RS4).
- ``central_resource_listing``: the chapter list entry (RS9). Taking a
  resource off the list ends the entry, so who listed it and when stays known.
- ``central_resource_rating``, ``central_resource_flag`` (RS17).
- ``central_resource_link``: a client's personal link (RS2), by the hash of its
  token only.
- ``central_resource_category`` (RS10).
- ``central_resource_access``: who opened what and when (RS21).
- ``central_resource_ai_use``: what each assistant question and summary cost,
  and ``central_resource_chapter``: a chapter's own monthly limit (RD7).

**No client's name is ever here.** A person is a chapter, a kind (member,
client or public) and an id of that chapter's CRM: a user's for a member, a
Contact's, with the engagement's, for a client. A member's name may be kept
beside what they did; a client's cannot be sent.

Nobody's right to see a resource is decided here: that is
``service.visible``, and the queries return what it needs to decide. One store
per process; it borrows the shared pool. The in-memory twin for tests is
``tests/central_fakes.MemoryResourceStore``. What the sandbox's nightly reset
does with these tables is in ``core/sandbox_reset.py``.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

from sqlalchemy import (BigInteger, Column, Date, DateTime, Float, Index, Integer, Numeric,
                        String, Table, Text, UniqueConstraint, and_, case, cast, func,
                        literal_column, or_, select, text, update)

from core.config import Settings
from core.store import metadata, shared_engine

#: ``central_resource.owner``: the network's own. Any other value is the id of
#: the chapter it belongs to. The column has no default, so a row can never
#: become the network's by an omission.
CENTRAL = "central"


def _when(name: str, nullable: bool = True) -> Column:
    return Column(name, DateTime(timezone=True), nullable=nullable)


def _str(name: str, size: int) -> Column:
    return Column(name, String(size), nullable=False, server_default="")


def _text(name: str) -> Column:
    return Column(name, Text, nullable=False, server_default="")


def _by(name: str, chapter: bool = False) -> list[Column]:
    """Who did it: the user's id and name and, where it may be someone of
    another chapter (the central Committee), the chapter."""
    return ([_str(f"{name}_by_chapter_id", 36)] if chapter else []) + [
        _str(f"{name}_by_user_id", 64), _str(f"{name}_by_name", 255)]


def _person() -> list[Column]:
    return [Column("chapter_id", String(36), nullable=False),
            # member, client or public
            Column("person_kind", String(16), nullable=False),
            # The CRM's user id (member) or Contact id (client); "" for the public.
            _str("person_id", 64), _str("engagement_id", 64)]


central_resource = Table(
    "central_resource", metadata,
    Column("id", String(36), primary_key=True),
    Column("owner", String(36), nullable=False),
    # The chapter that made it; it stays when the resource becomes central.
    _str("from_chapter_id", 36),
    Column("title", String(200), nullable=False),
    _text("description"),
    _str("category_id", 36),
    # members, clients or public (RS1)
    Column("audience", String(16), nullable=False),
    # draft, published or retired; "submitted" is a waiting submission
    Column("status", String(16), nullable=False, server_default="draft"),
    Column("current_version_id", String(36)),
    # The current version's summary (RS11), copied when it becomes current.
    _text("summary"),
    # A member's suggestion: "" (none), waiting, taken or declined.
    _str("suggestion", 16), _text("suggestion_note"), _text("suggestion_reply"),
    *_by("created"), _when("created_at", False), _when("updated_at"),
    *_by("retired", chapter=True), _when("retired_at"),
    Index("ix_central_resource_owner", "owner"),
)

central_resource_version = Table(
    "central_resource_version", metadata,
    Column("id", String(36), primary_key=True),
    Column("resource_id", String(36), nullable=False),
    # 1, 2, 3 in the order approved; null for a draft.
    Column("number", Integer),
    _text("change_note"),
    # A public video on a public video site (RS22); such a version has no file.
    _str("video_url", 1000),
    _text("summary"),
    # "" (none), assistant (a draft nobody has corrected) or person
    _str("summary_source", 16),
    *_by("created", chapter=True), _when("created_at", False),
    *_by("approved", chapter=True), _when("approved_at"),
    UniqueConstraint("resource_id", "number", name="uq_central_resource_version"),
)

_LIVE = text("state <> 'replaced'")
central_resource_file = Table(
    "central_resource_file", metadata,
    Column("id", String(36), primary_key=True),
    Column("resource_id", String(36), nullable=False),
    Column("version_id", String(36), nullable=False),
    # main or transcript
    Column("role", String(16), nullable=False),
    # uploading, waiting (for the check), passed, refused or replaced (by a
    # later upload)
    Column("state", String(16), nullable=False),
    # Where it is: as uploaded, while it is checked, and for good.
    _str("incoming_key", 120), _str("held_key", 120), _str("storage_key", 120),
    Column("content_type", String(120), nullable=False),
    Column("size", BigInteger, nullable=False),
    _str("etag", 80),
    # The fingerprint the restore is proved with (RD3).
    _str("sha256", 64),
    # Which rule a refused file broke, in words for the person.
    _text("message"),
    _when("created_at", False), _when("uploaded_at"), _when("lease_until"), _when("checked_at"),
    _when("backed_up_at"),
    # One file in use per version and role.
    Index("uq_central_resource_file_live", "version_id", "role", unique=True,
          postgresql_where=_LIVE),
    Index("ix_central_resource_file_state", "state"),
)

_WAITING = text("status = 'waiting'")
central_resource_submission = Table(
    "central_resource_submission", metadata,
    Column("id", String(36), primary_key=True),
    Column("resource_id", String(36), nullable=False),
    # The version the Committee reviews.
    Column("version_id", String(36), nullable=False),
    Column("chapter_id", String(36), nullable=False),
    _text("note"),
    *_by("submitted"), _when("submitted_at", False),
    # waiting, approved, returned or declined
    Column("status", String(16), nullable=False, server_default="waiting"),
    *_by("decided", chapter=True), _when("decided_at"), _text("decision_note"),
    Index("uq_central_resource_submission_waiting", "resource_id", unique=True,
          postgresql_where=_WAITING),
    Index("ix_central_resource_submission_chapter", "chapter_id"),
)

_CURRENT = text("ended_at IS NULL")
central_resource_listing = Table(
    "central_resource_listing", metadata,
    Column("id", String(36), primary_key=True),
    Column("chapter_id", String(36), nullable=False),
    Column("resource_id", String(36), nullable=False),
    *_by("listed"), _when("listed_at", False), *_by("ended"), _when("ended_at"),
    Index("uq_central_resource_listing_current", "chapter_id", "resource_id", unique=True,
          postgresql_where=_CURRENT),
)

central_resource_rating = Table(
    "central_resource_rating", metadata,
    Column("id", String(36), primary_key=True),
    Column("resource_id", String(36), nullable=False),
    *_person(),
    Column("stars", Integer, nullable=False),
    _when("created_at", False), _when("updated_at"),
    # One person, one rating, whichever engagement a client came by.
    UniqueConstraint("resource_id", "chapter_id", "person_kind", "person_id",
                     name="uq_central_resource_rating"),
)

central_resource_flag = Table(
    "central_resource_flag", metadata,
    Column("id", String(36), primary_key=True),
    Column("resource_id", String(36), nullable=False),
    Column("version_id", String(36), nullable=False),
    *_person(),
    _text("note"), _when("created_at", False),
    # open, fixed or not_a_problem. The committee that owns the resource
    # answers it, so whose queue it is in follows the resource.
    Column("status", String(16), nullable=False, server_default="open"),
    _text("reply"), *_by("decided", chapter=True), _when("decided_at"),
    Index("ix_central_resource_flag_resource", "resource_id"),
)

central_resource_link = Table(
    "central_resource_link", metadata,
    Column("id", String(36), primary_key=True),
    Column("chapter_id", String(36), nullable=False),
    Column("engagement_id", String(64), nullable=False),
    Column("contact_id", String(64), nullable=False),
    Column("token_hash", String(64), nullable=False),
    *_by("sent"), _when("sent_at", False),
    # active or off; an active link whose day has passed reads as expired
    Column("status", String(16), nullable=False, server_default="active"),
    # switched_off (by a member) or replaced (by a newer link)
    _str("off_reason", 16), *_by("off"), _when("off_at"),
    # The last day it works, as the chapter last said; null while it has none.
    Column("expires_on", Date),
    _when("last_opened_at"),
    UniqueConstraint("token_hash", name="uq_central_resource_link_token"),
    Index("ix_central_resource_link_engagement", "chapter_id", "engagement_id"),
)

central_resource_category = Table(
    "central_resource_category", metadata,
    Column("id", String(36), primary_key=True),
    Column("name", String(120), nullable=False),
    _str("description", 255),
    Column("position", Integer, nullable=False, server_default="0"),
    _when("created_at", False), _when("retired_at"),
)

central_resource_access = Table(
    "central_resource_access", metadata,
    Column("id", String(36), primary_key=True),
    _when("at", False),
    *_person(),
    # The link a client came by.
    _str("link_id", 36),
    Column("resource_id", String(36), nullable=False),
    _str("version_id", 36),
    # view (its page), download (its file) or play (its video)
    Column("action", String(16), nullable=False),
    Index("ix_central_resource_access_person", "chapter_id", "person_kind", "person_id"),
    Index("ix_central_resource_access_engagement", "chapter_id", "engagement_id"),
    Index("ix_central_resource_access_resource", "resource_id"),
)

central_resource_ai_use = Table(
    "central_resource_ai_use", metadata,
    Column("id", String(36), primary_key=True),
    _when("at", False),
    *_person(),
    # question or summary
    Column("kind", String(16), nullable=False),
    _str("resource_id", 36), _str("version_id", 36), _str("model", 64),
    Column("cost", Float, nullable=False, server_default="0"),
    Index("ix_central_resource_ai_use_chapter", "chapter_id", "at"),
)

central_resource_chapter = Table(
    "central_resource_chapter", metadata,
    Column("chapter_id", String(36), primary_key=True),
    # Dollars a month (RD7); null: RESOURCES_ASSISTANT_DEFAULT_BUDGET.
    Column("monthly_limit", Float),
    # The month, as 2026-12, whose 80 percent warning was given.
    _str("warned_month", 7),
    _when("updated_at"), _str("updated_by", 255),
)

#: A table by its short name, with the column its rows are ordered by.
TABLES: dict[str, tuple[Table, str]] = {
    "resource": (central_resource, "created_at"),
    "version": (central_resource_version, "created_at"),
    "file": (central_resource_file, "created_at"),
    "submission": (central_resource_submission, "submitted_at"),
    "listing": (central_resource_listing, "listed_at"),
    "rating": (central_resource_rating, "created_at"),
    "flag": (central_resource_flag, "created_at"),
    "link": (central_resource_link, "sent_at"),
    "category": (central_resource_category, "position"),
    "access": (central_resource_access, "at"),
    "ai_use": (central_resource_ai_use, "at"),
    "chapter": (central_resource_chapter, "chapter_id"),
}


class Conflict(Exception):
    """The change does not fit what is stored now. The words are for the person."""


WAITING = ("This resource is waiting for the central Committee's decision, so it cannot be changed "
           "until they decide.")
APPROVED = "This version is already published. Add a new version instead."
NOT_READY = "This version has no file that passed the check yet."
DECIDED = "This submission has already been decided."
OWN_CHAPTER = "Nobody decides on a resource their own chapter submitted."
RETIRED = "This resource is retired."


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def by(name: str, who: Mapping[str, str], chapter: bool = False) -> dict[str, str]:
    """The columns of :func:`_by`. ``who``: ``chapter_id``, ``user_id``, ``name``."""
    out = {f"{name}_by_user_id": who.get("user_id", ""), f"{name}_by_name": who.get("name", "")}
    if chapter:
        out[f"{name}_by_chapter_id"] = who.get("chapter_id", "")
    return out


def _weighed(column: Any, weight: str) -> Any:
    return func.setweight(func.to_tsvector(literal_column("'english'::regconfig"),
                                           func.coalesce(column, "")),
                          literal_column(f"'{weight}'::\"char\""))


class ResourceStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    # --- any table -------------------------------------------------------------------

    async def add(self, table: str, values: dict[str, Any]) -> dict[str, Any]:
        t, _ = TABLES[table]
        row = dict(values) if table == "chapter" else {"id": str(uuid.uuid4()), **values}
        async with self._engine.begin() as conn:
            r = (await conn.execute(t.insert().values(**row).returning(*t.c))).mappings().one()
        return dict(r)

    async def get(self, table: str, row_id: str) -> Optional[dict[str, Any]]:
        t, _ = TABLES[table]
        key = t.c.chapter_id if table == "chapter" else t.c.id
        async with self._engine.begin() as conn:
            r = (await conn.execute(select(t).where(key == row_id))).mappings().first()
        return dict(r) if r else None

    async def find(self, table: str, **where: Any) -> list[dict[str, Any]]:
        """The rows whose columns equal ``where`` (a list: any of its values),
        oldest first."""
        t, order = TABLES[table]
        q = select(t).where(*_matches(t, where)).order_by(t.c[order])
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q)).mappings().all()
        return [dict(r) for r in rows]

    async def change(self, table: str, row_id: str, values: dict[str, Any], **expect: Any) -> bool:
        """Change one row, only while its columns still equal ``expect``."""
        t, _ = TABLES[table]
        async with self._engine.begin() as conn:
            r = await conn.execute(update(t).where(t.c.id == row_id, *_matches(t, expect))
                                   .values(**values))
        return bool(r.rowcount)

    # --- what a person may be shown --------------------------------------------------

    async def catalogue(self, chapter_id: str, *, words: str = "", resource_id: str = ""
                        ) -> list[dict[str, Any]]:
        """Resources as ``chapter_id`` meets them: each with ``listed`` (on that
        chapter's list), its category's name, its current version's number,
        date, type, size and video address, and its rating.

        ``words`` searches title, category, description and summary with the
        database's own text search: best fit first, then best rated. **This
        filters by nobody's rights**: every row must go through
        ``service.visible``."""
        r, v, f, c, l, s = (central_resource, central_resource_version, central_resource_file,
                            central_resource_category, central_resource_listing,
                            central_resource_rating)
        rated = select(s.c.resource_id, func.avg(s.c.stars).label("average"),
                       func.count().label("n")).group_by(s.c.resource_id).subquery()
        average = func.coalesce(rated.c.average, 0)
        q = select(
            r, c.c.name.label("category_name"), v.c.number.label("version_number"),
            v.c.approved_at.label("version_at"), v.c.video_url, f.c.content_type, f.c.size,
            case((l.c.id.is_not(None), True), else_=False).label("listed"),
            cast(average, Float).label("rating_average"),
            func.coalesce(rated.c.n, 0).label("rating_count"),
        ).select_from(
            r.outerjoin(c, c.c.id == r.c.category_id)
            .outerjoin(v, v.c.id == r.c.current_version_id)
            .outerjoin(f, and_(f.c.version_id == v.c.id, f.c.role == "main", f.c.state == "passed"))
            .outerjoin(l, and_(l.c.resource_id == r.c.id, l.c.chapter_id == chapter_id,
                               l.c.ended_at.is_(None)))
            .outerjoin(rated, rated.c.resource_id == r.c.id))
        order = [func.lower(r.c.title), r.c.id]
        if resource_id:
            q = q.where(r.c.id == resource_id)
        if words:
            found = (_weighed(r.c.title, "A").op("||")(_weighed(c.c.name, "B"))
                     .op("||")(_weighed(r.c.description, "C")).op("||")(_weighed(r.c.summary, "D")))
            wanted = func.websearch_to_tsquery(literal_column("'english'::regconfig"), words)
            q = q.where(found.op("@@")(wanted))
            # Rounded, so that resources that fit about equally are in their rating's order.
            fit = func.round(cast(func.ts_rank(found, wanted), Numeric), 1)
            order = [fit.desc(), average.desc(), *order]
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q.order_by(*order))).mappings().all()
        return [dict(x) for x in rows]

    # --- versions and their files ----------------------------------------------------

    async def _lock(self, conn: Any, resource_id: str) -> dict[str, Any]:
        """The resource's row, held until the transaction ends: a version, its
        files, a submission and a decision change one at a time."""
        r = (await conn.execute(select(central_resource).where(
            central_resource.c.id == resource_id).with_for_update())).mappings().first()
        if r is None:
            raise LookupError(resource_id)
        return dict(r)

    async def _waits(self, conn: Any, resource_id: str) -> bool:
        s = central_resource_submission
        return (await conn.execute(select(s.c.id).where(
            s.c.resource_id == resource_id, s.c.status == "waiting"))).first() is not None

    async def add_file(self, values: dict[str, Any]) -> dict[str, Any]:
        """A new upload for a draft version. It takes the place of the one
        before it in the same role."""
        t, v = central_resource_file, central_resource_version
        async with self._engine.begin() as conn:
            await self._lock(conn, values["resource_id"])
            if await self._waits(conn, values["resource_id"]):
                raise Conflict(WAITING)
            number = (await conn.execute(select(v.c.number).where(
                v.c.id == values["version_id"]))).scalar_one()
            if number is not None:
                raise Conflict(APPROVED)
            await conn.execute(update(t).where(
                t.c.version_id == values["version_id"], t.c.role == values["role"], _LIVE)
                .values(state="replaced", lease_until=None))
            r = (await conn.execute(t.insert().values(id=str(uuid.uuid4()), **values)
                                    .returning(*t.c))).mappings().one()
        return dict(r)

    async def remove_file(self, resource_id: str, version_id: str, file_id: str) -> bool:
        """Take a file off a draft version, held still as :meth:`add_file` holds
        it, so that a version is never published as its file goes. The row
        reads as *replaced*, and the worker deletes the file itself."""
        t, v = central_resource_file, central_resource_version
        async with self._engine.begin() as conn:
            await self._lock(conn, resource_id)
            if await self._waits(conn, resource_id):
                raise Conflict(WAITING)
            if (await conn.execute(select(v.c.number).where(v.c.id == version_id))).scalar_one() is not None:
                raise Conflict(APPROVED)
            r = await conn.execute(update(t).where(
                t.c.id == file_id, t.c.version_id == version_id, _LIVE)
                .values(state="replaced", lease_until=None))
        return bool(r.rowcount)

    async def claim_files(self, now: datetime, lease_until: datetime, limit: int = 5
                          ) -> list[dict[str, Any]]:
        """Files waiting for their check (task 4), each held by one worker until
        ``lease_until``."""
        t = central_resource_file
        due = (select(t.c.id).where(t.c.state == "waiting",
                                    or_(t.c.lease_until.is_(None), t.c.lease_until < now))
               .order_by(t.c.created_at).limit(limit).with_for_update(skip_locked=True))
        async with self._engine.begin() as conn:
            rows = (await conn.execute(update(t).where(t.c.id.in_(due.scalar_subquery()))
                                       .values(lease_until=lease_until).returning(*t.c))).mappings().all()
        return sorted((dict(r) for r in rows), key=lambda r: r["created_at"])

    async def leftover_files(self, before: datetime, limit: int = 50) -> list[dict[str, Any]]:
        """Files with something left in the storage to delete: an upload whose
        link, given before ``before``, can no longer be used, and a refused or
        replaced file. A file waiting for its check is never among them."""
        t = central_resource_file
        q = select(t).where(or_(
            and_(t.c.state != "waiting", t.c.incoming_key != "", t.c.created_at < before),
            and_(t.c.state.in_(("refused", "replaced")), or_(t.c.held_key != "", t.c.storage_key != ""))))
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q.order_by(t.c.created_at).limit(limit))).mappings().all()
        return [dict(r) for r in rows]

    async def _ready(self, conn: Any, version_id: str) -> dict[str, Any]:
        """The version, if it holds a public video's address or a file that
        passed, and nothing that has not."""
        f, v = central_resource_file, central_resource_version
        version = (await conn.execute(select(v).where(v.c.id == version_id))).mappings().one()
        states = (await conn.execute(select(f.c.role, f.c.state).where(
            f.c.version_id == version_id, _LIVE))).all()
        if not ready(version, states):
            raise Conflict(NOT_READY)
        return dict(version)

    async def _make_current(self, conn: Any, resource_id: str, version_id: str,
                            who: Mapping[str, str], when: datetime) -> None:
        v, r = central_resource_version, central_resource
        version = await self._ready(conn, version_id)
        if version["resource_id"] != resource_id:
            raise LookupError(version_id)
        if version["number"] is None:
            last = (await conn.execute(select(func.max(v.c.number)).where(
                v.c.resource_id == resource_id))).scalar()
            await conn.execute(update(v).where(v.c.id == version_id).values(
                number=(last or 0) + 1, approved_at=when, **by("approved", who, chapter=True)))
        await conn.execute(update(r).where(r.c.id == resource_id).values(
            current_version_id=version_id, status="published", summary=version["summary"],
            updated_at=when))

    async def publish(self, resource_id: str, version_id: str, who: Mapping[str, str],
                      now: Optional[datetime] = None) -> None:
        """Approve a draft version: it gets the next number and is current from
        this moment, for every chapter that shows it."""
        async with self._engine.begin() as conn:
            resource = await self._lock(conn, resource_id)
            if resource["status"] == "retired":
                raise Conflict(RETIRED)
            if await self._waits(conn, resource_id):
                raise Conflict(WAITING)
            number = (await conn.execute(select(central_resource_version.c.number).where(
                central_resource_version.c.id == version_id))).scalar_one()
            if number is not None:
                raise Conflict(APPROVED)
            await self._make_current(conn, resource_id, version_id, who, now or now_utc())

    # --- submissions (RS4) -----------------------------------------------------------

    async def submit(self, values: dict[str, Any]) -> dict[str, Any]:
        t = central_resource_submission
        async with self._engine.begin() as conn:
            resource = await self._lock(conn, values["resource_id"])
            if resource["status"] == "retired":
                raise Conflict(RETIRED)
            if await self._waits(conn, values["resource_id"]):
                raise Conflict(WAITING)
            await self._ready(conn, values["version_id"])
            r = (await conn.execute(t.insert().values(id=str(uuid.uuid4()), **values)
                                    .returning(*t.c))).mappings().one()
        return dict(r)

    async def decide(self, submission_id: str, status: str, who: Mapping[str, str], note: str = "",
                     now: Optional[datetime] = None) -> dict[str, Any]:
        """The central Committee's decision (task 6): approved, returned or
        declined. Approved, the chapter's resource becomes the network's, with
        its versions, ratings and list entries, and the version reviewed is
        current."""
        t, when = central_resource_submission, now or now_utc()
        first = await self.get("submission", submission_id)
        if first is None:
            raise LookupError(submission_id)
        if who.get("chapter_id") == first["chapter_id"]:
            raise Conflict(OWN_CHAPTER)
        async with self._engine.begin() as conn:
            await self._lock(conn, first["resource_id"])
            r = (await conn.execute(update(t).where(t.c.id == submission_id, _WAITING).values(
                status=status, decided_at=when, decision_note=note,
                **by("decided", who, chapter=True)).returning(*t.c))).mappings().first()
            if r is None:
                raise Conflict(DECIDED)
            if status == "approved":
                await self._make_current(conn, r["resource_id"], r["version_id"], who, when)
                await conn.execute(update(central_resource).where(
                    central_resource.c.id == r["resource_id"]).values(owner=CENTRAL))
        return dict(r)

    # --- the chapter's list, ratings and links ---------------------------------------

    async def set_listed(self, chapter_id: str, resource_id: str, listed: bool,
                         who: Mapping[str, str], now: Optional[datetime] = None) -> bool:
        """Put a resource on the chapter's list, or end its entry. True when
        something changed."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        t, when = central_resource_listing, now or now_utc()
        if listed:
            q: Any = pg_insert(t).values(
                id=str(uuid.uuid4()), chapter_id=chapter_id, resource_id=resource_id, listed_at=when,
                **by("listed", who)).on_conflict_do_nothing(
                index_elements=["chapter_id", "resource_id"], index_where=_CURRENT)
        else:
            q = update(t).where(t.c.chapter_id == chapter_id, t.c.resource_id == resource_id,
                                t.c.ended_at.is_(None)).values(ended_at=when, **by("ended", who))
        async with self._engine.begin() as conn:
            return bool((await conn.execute(q)).rowcount)

    async def rate(self, resource_id: str, person: Mapping[str, str], stars: int,
                   now: Optional[datetime] = None) -> None:
        """One person's stars, replacing the ones they gave before."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        t, when = central_resource_rating, now or now_utc()
        async with self._engine.begin() as conn:
            await conn.execute(pg_insert(t).values(
                id=str(uuid.uuid4()), resource_id=resource_id, stars=stars, created_at=when, **person)
                .on_conflict_do_update(constraint="uq_central_resource_rating",
                                       set_={"stars": stars, "updated_at": when}))

    async def add_link(self, values: dict[str, Any]) -> dict[str, Any]:
        """A new link. An earlier one to the same Contact for the same
        engagement stops, so there is never a second one left to switch off."""
        t = central_resource_link
        sent = {"user_id": values.get("sent_by_user_id", ""), "name": values.get("sent_by_name", "")}
        async with self._engine.begin() as conn:
            await conn.execute(update(t).where(
                t.c.chapter_id == values["chapter_id"], t.c.engagement_id == values["engagement_id"],
                t.c.contact_id == values["contact_id"], t.c.status == "active").values(
                status="off", off_reason="replaced", off_at=values["sent_at"], **by("off", sent)))
            r = (await conn.execute(t.insert().values(id=str(uuid.uuid4()), **values)
                                    .returning(*t.c))).mappings().one()
        return dict(r)

    # --- who opened what (RS21, RD5) -------------------------------------------------

    async def accesses(self, chapter_id: str, *, engagement_id: str = "", user_id: str = "",
                       limit: int = 1000) -> list[dict[str, Any]]:
        """What the clients of one engagement, or one member, opened, newest
        first, each with the resource's title and the version's number."""
        t, r, v = central_resource_access, central_resource, central_resource_version
        whose = ([t.c.person_kind == "client", t.c.engagement_id == engagement_id] if engagement_id
                 else [t.c.person_kind == "member", t.c.person_id == user_id])
        q = (select(t, r.c.title, v.c.number.label("version_number"))
             .select_from(t.outerjoin(r, r.c.id == t.c.resource_id)
                          .outerjoin(v, v.c.id == t.c.version_id))
             .where(t.c.chapter_id == chapter_id, *whose).order_by(t.c.at.desc()).limit(limit))
        async with self._engine.begin() as conn:
            rows = (await conn.execute(q)).mappings().all()
        return [dict(x) for x in rows]

    async def forget_person(self, chapter_id: str, person_kind: str, person_id: str) -> int:
        """Take one person out of what was opened, rated and flagged, on
        request (RD5; task 6's *Remove a person's history*). The rows stay, so
        every count does. Returns how many accesses were theirs."""
        if not person_id:
            return 0
        n = 0
        async with self._engine.begin() as conn:
            for t in (central_resource_access, central_resource_rating, central_resource_flag):
                values: dict[str, Any] = {"person_id": "", "engagement_id": ""}
                if t is central_resource_access:
                    values["link_id"] = ""
                if t is central_resource_rating:   # one rating per person: each keeps its own
                    values["person_id"] = literal_column("'removed:' || id")
                r = await conn.execute(update(t).where(
                    t.c.chapter_id == chapter_id, t.c.person_kind == person_kind,
                    t.c.person_id == person_id).values(**values))
                n = r.rowcount if t is central_resource_access else n
        return n

    # --- the assistant's cost (RD6, RD7) ---------------------------------------------

    async def spent(self, chapter_id: str, since: datetime) -> float:
        t = central_resource_ai_use
        async with self._engine.begin() as conn:
            return float((await conn.execute(select(func.coalesce(func.sum(t.c.cost), 0)).where(
                t.c.chapter_id == chapter_id, t.c.at >= since))).scalar() or 0)

    async def questions(self, chapter_id: str, engagement_id: str, since: datetime) -> int:
        """The questions asked under one engagement: a new link never resets it."""
        t = central_resource_ai_use
        async with self._engine.begin() as conn:
            return int((await conn.execute(select(func.count()).select_from(t).where(
                t.c.chapter_id == chapter_id, t.c.engagement_id == engagement_id,
                t.c.person_kind == "client", t.c.kind == "question", t.c.at >= since))).scalar() or 0)

    async def set_chapter(self, chapter_id: str, values: dict[str, Any]) -> None:
        """Change a chapter's row: its monthly limit, or the warned month."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        async with self._engine.begin() as conn:
            await conn.execute(pg_insert(central_resource_chapter).values(
                chapter_id=chapter_id, **values).on_conflict_do_update(
                index_elements=["chapter_id"], set_=values))


def ready(version: Mapping[str, Any], files: Any) -> bool:
    """Whether a version may be approved or submitted. ``files``: its files in
    use, each as ``(role, state)``."""
    states = {role: state for role, state in files}
    if any(state != "passed" for state in states.values()):
        return False
    return bool(version["video_url"]) or "main" in states


def _matches(t: Table, where: Mapping[str, Any]) -> list[Any]:
    return [t.c[k].in_(v) if isinstance(v, (list, tuple, set)) else
            t.c[k].is_(None) if v is None else t.c[k] == v for k, v in where.items()]


_stores: dict[str, ResourceStore] = {}
#: A test sets this to an in-memory store.
_override: Optional[Any] = None


def resource_store(settings: Settings) -> Any:
    """One store per process when a database is configured, else None."""
    if _override is not None:
        return _override
    if not settings.store_enabled:
        return None
    store = _stores.get(settings.database_url)
    if store is None:
        store = _stores[settings.database_url] = ResourceStore(settings.database_url)
    return store


def use(store: Optional[Any]) -> None:
    """Tests: serve ``store`` in place of the Postgres one (None restores)."""
    global _override
    _override = store
