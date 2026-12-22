"""Member registration's two small records, in the application database
(#130, ``prds/130-member-registration-plan.md``, decisions D1 and D2).

``member_team_choice`` holds the Permission Teams the reviewer chose for a
person who has no sign-in yet. Provisioning reads it, creates the sign-in on
those teams and deletes the row: from then on the CRM user's own teams are
the record. ``member_applied_to_mentor`` says that a member filled in the
volunteer form, with the date and the submission; Submission Admin writes it
(the plan's task 3), and Mentor Administration shows it.

Everything here is behind ``MEMBER_REGISTRATION``, read per request:
:func:`for_request` answers None while it is off, and a stored choice is then
ignored. One store per process; it borrows the shared pool
(``core/store.shared_engine``). ``MemoryRegistrationStore`` is the twin for
tests and local copies.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Column, DateTime, String, Table, delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.config import Settings
from core.store import metadata, shared_engine, submission

team_choice = Table(
    "member_team_choice",
    metadata,
    Column("mentor_profile_id", String(32), primary_key=True),
    Column("team_ids", JSON, nullable=False),   # in order: the first is the default team
    Column("chosen_by", String(128)),
    Column("chosen_at", DateTime(timezone=True), nullable=False),
)

applied_to_mentor = Table(
    "member_applied_to_mentor",
    metadata,
    Column("mentor_profile_id", String(32), primary_key=True),
    Column("submission_id", String(36), nullable=False),
    Column("applied_at", DateTime(timezone=True), nullable=False),
)


class RegistrationStore:
    """Postgres store."""

    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def team_choice(self, mentor_id: str) -> list[str]:
        """The chosen team ids in order; empty when none are chosen."""
        async with self._engine.begin() as conn:
            got = (await conn.execute(select(team_choice.c.team_ids).where(
                team_choice.c.mentor_profile_id == mentor_id))).scalar()
        return list(got or [])

    async def save_team_choice(self, mentor_id: str, team_ids: list[str], by: str = "") -> None:
        values = {"team_ids": list(team_ids), "chosen_by": (by or None) and by[:128],
                  "chosen_at": datetime.now(timezone.utc)}
        async with self._engine.begin() as conn:
            await conn.execute(pg_insert(team_choice)
                               .values(mentor_profile_id=mentor_id, **values)
                               .on_conflict_do_update(
                                   index_elements=[team_choice.c.mentor_profile_id], set_=values))

    async def delete_team_choice(self, mentor_id: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(delete(team_choice).where(
                team_choice.c.mentor_profile_id == mentor_id))

    async def applied(self, mentor_id: str) -> Optional[dict[str, Any]]:
        """``{"submission_id", "applied_at"}`` when the member applied to mentor."""
        async with self._engine.begin() as conn:
            got = (await conn.execute(select(
                applied_to_mentor.c.submission_id, applied_to_mentor.c.applied_at).where(
                applied_to_mentor.c.mentor_profile_id == mentor_id))).mappings().first()
        return dict(got) if got else None

    async def save_application(self, mentor_id: str, submission_id: str) -> None:
        """Record that the member applied to mentor with this submission, dated
        when the submission arrived. One row per member: the same submission
        again (a delivery retry) changes nothing, a later one replaces it."""
        async with self._engine.begin() as conn:
            received = (await conn.execute(select(submission.c.received_at).where(
                submission.c.id == submission_id))).scalar()
            values = {"submission_id": submission_id,
                      "applied_at": received or datetime.now(timezone.utc)}
            await conn.execute(pg_insert(applied_to_mentor)
                               .values(mentor_profile_id=mentor_id, **values)
                               .on_conflict_do_update(
                                   index_elements=[applied_to_mentor.c.mentor_profile_id],
                                   set_=values,
                                   where=applied_to_mentor.c.submission_id != submission_id))


class MemoryRegistrationStore:
    """The in-memory twin."""

    def __init__(self) -> None:
        self.choices: dict[str, list[str]] = {}
        self.applications: dict[str, dict[str, Any]] = {}

    async def team_choice(self, mentor_id: str) -> list[str]:
        return list(self.choices.get(mentor_id) or [])

    async def save_team_choice(self, mentor_id: str, team_ids: list[str], by: str = "") -> None:
        self.choices[mentor_id] = list(team_ids)

    async def delete_team_choice(self, mentor_id: str) -> None:
        self.choices.pop(mentor_id, None)

    async def applied(self, mentor_id: str) -> Optional[dict[str, Any]]:
        return self.applications.get(mentor_id)

    async def save_application(self, mentor_id: str, submission_id: str) -> None:
        if (self.applications.get(mentor_id) or {}).get("submission_id") != submission_id:
            self.applications[mentor_id] = {"submission_id": submission_id,
                                            "applied_at": datetime.now(timezone.utc)}


class NoDatabase:
    """The switch is on but there is no database: nothing can be kept, so
    every call fails and the callers refuse rather than guess."""

    def __getattr__(self, name: str) -> Any:
        async def fail(*args: Any, **kwargs: Any) -> None:
            raise RuntimeError("member registration needs the application database (DATABASE_URL)")
        return fail


_STORE: Any = None


def use(store: Any) -> None:
    """For tests and local copies: the store to answer with."""
    global _STORE
    _STORE = store


def for_request(settings: Settings) -> Any:
    """The store while ``MEMBER_REGISTRATION`` is on, else None."""
    global _STORE
    if not settings.member_registration:
        return None
    if _STORE is None:
        if not settings.store_enabled:
            return NoDatabase()
        _STORE = RegistrationStore(settings.database_url)
    return _STORE
