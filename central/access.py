"""Who may use the central screens, and as what (prds/central-services-plan.md
CS7, CS9, CS14; phase 2).

**The hand-off (CS7).** A person opens *Central services* from their own
chapter's application. That application asks the central system, server to
server and with its chapter token, for a one-time ticket naming the person
(:func:`issue_ticket`, the chapter API's ``handoff``); the browser carries the
ticket to ``/central/handoff``, which uses it once (:func:`redeem`) and opens
a central session. Only the ticket's hash is stored. A ticket works once, for
:data:`TICKET_SECONDS`; a forged, used or expired one is refused in words.

Decided in phase 2 and announced at stop 2: the plan's "signed hand-off" is
built as this ticket, not as a signature the browser carries. The central
system stores only the hash of each chapter's token, so a signature it could
check with that hash could also be forged by anyone who read the hash from
its database. The ticket needs nothing but the token the chapter already
sends, and every check on the token (revoked, suspended, left) applies to it.

**The central session** lasts :data:`SESSION_MINUTES` and is never renewed
from the central side: the person opens the tile again, and their chapter's
application re-reads their sign-in from its CRM before it asks for a new
ticket. A person whose chapter sign-in has ended, or whose account was
deleted, therefore loses the central screens within that time. Every request
re-reads the person's roles and the chapter's status, so a removed role or a
suspended chapter takes effect on the next request.

**The people list (CS7, CS14)** is keyed by chapter and the chapter's internal
user id, never the user name. Everyone who signs in is recorded, as a member
until given a role; a member needs no row to sign in.

**The first administrator** (decided in phase 2 and announced at stop 2):
while the list holds no administrator, a CRM administrator of the central
deployment itself, signed in with its own sign-in (phase 1's way in), acts as
administrator so the first one can be named. Once one is listed, the central
screens follow the list alone, as CS9 wants: no chapter's administrators
control the central services. The last administrator's role cannot be
removed.
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from core.enrollment import digest

from . import contract
from .service import STATUS_WORDS, Refused

#: How long a ticket works: the browser carries it at once.
TICKET_SECONDS = 60
#: How long a central session lasts before the person opens the tile again.
SESSION_MINUTES = 120
#: The central session's key in the signed cookie, beside the chapter's own.
SESSION_KEY = "central_user"

#: The central services roles (CS14).
SERVICE_ROLES = ("administrator", "support", "committee")
#: The two course roles (prds/145-course-editor-plan.md D2), offered only while
#: ``CENTRAL_COURSES`` is on: off, they are neither offered nor in force.
COURSE_ROLES = ("trainer", "course_approver")
#: The role that writes and approves the shared email templates
#: (prds/179-review-email-templates-plan.md, task 4), offered only while
#: ``CENTRAL_TEMPLATES`` is on, as the course roles are with their switch.
TEMPLATE_ROLES = ("marketing",)
#: The role that approves repair plans and finished repairs
#: (prds/170-defect-resolution-plan.md, DR3), offered only while
#: ``DEFECT_VERIFICATION`` is on. It works only for a person who also holds
#: Support team or Committee (``repairs/service.is_developer``).
DEVELOPER = "developer"
REPAIR_ROLES = (DEVELOPER,)
#: Every role, in the order they are shown.
ROLES = SERVICE_ROLES + COURSE_ROLES + TEMPLATE_ROLES + REPAIR_ROLES
ROLE_WORDS = {"administrator": "Administrator", "support": "Support team",
              "committee": "Committee", "trainer": "Trainer",
              "course_approver": "Course approver", "marketing": "Marketing",
              DEVELOPER: "Developer", "member": "Member"}


def offered(courses: bool, templates: bool = False, repairs: bool = False) -> tuple[str, ...]:
    """The roles offered and in force: the course roles only while
    ``CENTRAL_COURSES`` is on, Marketing only while ``CENTRAL_TEMPLATES`` is,
    Developer only while ``DEFECT_VERIFICATION`` is (each read per request by
    the caller)."""
    return (SERVICE_ROLES + (COURSE_ROLES if courses else ()) + (TEMPLATE_ROLES if templates else ())
            + (REPAIR_ROLES if repairs else ()))

AGAIN = "Open Central services again from your chapter's application."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())[:limit]


# --- the chapter API: a ticket ---------------------------------------------------------------


async def issue_ticket(people: Any, chapter: dict[str, Any], body: dict,
                       now: Optional[datetime] = None) -> dict[str, Any]:
    """A one-time ticket for the person ``body`` names, from an authenticated
    chapter. Fields this central system does not know are ignored."""
    when = now or _now()
    user_id = _clean(body.get("userId"), 64)
    if not user_id:
        raise Refused(400, "The request names no person: it carries no user id.")
    ticket = secrets.token_urlsafe(32)
    expires = when + timedelta(seconds=TICKET_SECONDS)
    await people.add_ticket({
        "ticket_hash": digest(ticket), "chapter_id": chapter["id"], "user_id": user_id,
        "user_name": _clean(body.get("userName"), 255), "name": _clean(body.get("name"), 255),
        "email": _clean(body.get("email"), 255).lower(), "created_at": when, "expires_at": expires})
    return {"apiVersion": contract.API_VERSION, "majors": list(contract.MAJORS),
            "ticket": ticket, "url": "/central/handoff?ticket=" + ticket,
            "expiresAt": expires.isoformat()}


# --- the browser's arrival ------------------------------------------------------------------


def check_chapter(chapter: Optional[dict[str, Any]]) -> dict[str, Any]:
    """The chapter, if its people may use the central screens now."""
    if not chapter:
        raise Refused(403, "Your chapter is no longer listed at the central system, so central "
                           "services cannot be opened. Ask your chapter's administrator.")
    name = chapter["name"]
    if chapter["status"] == "suspended":
        raise Refused(403, f"{name} is suspended at the central system, so its people cannot use "
                           "central services. Ask the central system's administrator.")
    if chapter["status"] != "active" or not chapter.get("token_hash"):
        words = STATUS_WORDS.get(chapter["status"], chapter["status"]).lower()
        raise Refused(403, f"{name} is not enrolled at the central system now (it is listed as "
                           f"{words}), so its people cannot use central services. Ask your "
                           "chapter's administrator.")
    return chapter


async def redeem(chapters: Any, people: Any, ticket: str,
                 now: Optional[datetime] = None) -> dict[str, Any]:
    """Use a ticket once; the central session it opens."""
    when = now or _now()
    ticket = (ticket or "").strip()
    if not ticket:
        raise Refused(400, "This sign-in link carries no ticket. " + AGAIN)
    row, took = await people.take_ticket(digest(ticket), now=when)
    if not row:
        raise Refused(401, "The central system does not know this sign-in link. " + AGAIN)
    if not took:
        raise Refused(401, "This sign-in link has already been used, and each one works once. "
                           + AGAIN)
    if row["expires_at"] <= when:
        raise Refused(401, "This sign-in link has expired: each one works for one minute. " + AGAIN)
    chapter = check_chapter(await chapters.get(row["chapter_id"]))
    await people.seen(chapter["id"], row["user_id"], row.get("user_name") or "",
                      row.get("name") or "", row.get("email") or "", now=when)
    return {"chapterId": chapter["id"], "userId": row["user_id"],
            "userName": row.get("user_name") or "", "name": row.get("name") or "",
            "email": row.get("email") or "", "chapterName": chapter["name"],
            "signedInAt": when.timestamp(),
            "endsAt": (when + timedelta(minutes=SESSION_MINUTES)).timestamp()}


# --- every request ---------------------------------------------------------------------------


async def _administrators(people: Any) -> list[dict[str, Any]]:
    return [p for p in await people.list() if "administrator" in p["roles"]]


async def identity(session: Optional[dict[str, Any]], own: Optional[dict[str, Any]],
                   chapters: Any, people: Any, now: Optional[datetime] = None,
                   roles_in_force: tuple[str, ...] = SERVICE_ROLES) -> dict[str, Any]:
    """Who is asking, with the roles they hold now. Raises :class:`Refused`
    with the words to show; ``expired`` on it says the central session must go.
    A role held but not in ``roles_in_force`` (a course role while
    ``CENTRAL_COURSES`` is off) is left out."""
    when = now or _now()
    bootstrap = bool(own and own.get("isAdmin")) and not await _administrators(people)
    if session and float(session.get("endsAt") or 0) <= when.timestamp():
        if not bootstrap:
            exc = Refused(401, "Your central services sign-in has ended after "
                               f"{SESSION_MINUTES // 60} hours. " + AGAIN)
            exc.expired = True  # type: ignore[attr-defined]
            raise exc
        session = None
    if session:
        try:
            chapter = check_chapter(await chapters.get(session.get("chapterId") or ""))
        except Refused as exc:
            exc.expired = True  # type: ignore[attr-defined]
            raise
        person = await people.get(chapter["id"], session.get("userId") or "") or {}
        roles = [r for r in person.get("roles") or [] if r in roles_in_force]
        if bootstrap and "administrator" not in roles:
            roles.append("administrator")
        return {"via": "chapter", "chapterId": chapter["id"], "chapterName": chapter["name"],
                "userId": session.get("userId") or "", "userName": session.get("userName") or "",
                "name": person.get("name") or session.get("name") or "",
                "email": person.get("email") or session.get("email") or "",
                "roles": roles, "bootstrap": bootstrap, "endsAt": session.get("endsAt")}
    if bootstrap:
        return {"via": "own", "chapterId": "", "chapterName": "", "userId": own.get("userId") or "",
                "userName": own.get("userName") or "", "name": own.get("name") or "",
                "email": "", "roles": ["administrator"], "bootstrap": True, "endsAt": None}
    raise Refused(401, "Central services is opened from your chapter's application: click "
                       "Central services on its home page.")


def role_words(roles: list[str]) -> list[str]:
    return [ROLE_WORDS[r] for r in ROLES if r in roles] or [ROLE_WORDS["member"]]


# --- the People page -------------------------------------------------------------------------


def public_person(p: dict[str, Any], chapter_names: dict[str, str],
                  roles_in_force: tuple[str, ...] = SERVICE_ROLES) -> dict[str, Any]:
    roles = [r for r in p.get("roles") or [] if r in roles_in_force]
    return {"chapterId": p["chapter_id"], "chapterName": chapter_names.get(p["chapter_id"], ""),
            "userId": p["user_id"], "userName": p.get("user_name") or "",
            "name": p.get("name") or "", "email": p.get("email") or "",
            "roles": roles, "roleWords": role_words(roles),
            "firstSeenAt": p.get("first_seen_at"), "lastSeenAt": p.get("last_seen_at"),
            "rolesChangedAt": p.get("roles_changed_at"),
            "rolesChangedBy": p.get("roles_changed_by") or ""}


def _who(p: dict[str, Any]) -> str:
    return p.get("name") or p.get("user_name") or "This person"


def _choose(roles: tuple[str, ...]) -> str:
    words = [ROLE_WORDS[r] for r in roles]
    return "Choose a role: " + ", ".join(words[:-1]) + " or " + words[-1] + "."


async def change_role(people: Any, chapter_id: str, user_id: str, role: str, grant: bool,
                      actor: str, now: Optional[datetime] = None,
                      roles_in_force: tuple[str, ...] = SERVICE_ROLES
                      ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Grant or remove one role; the person and ``{"roles": {"from", "to"}}``.
    Only a role in ``roles_in_force`` is granted or removed; a course role held
    while ``CENTRAL_COURSES`` is off is kept as it is."""
    if role not in roles_in_force:
        raise ValueError(_choose(roles_in_force))
    person = await people.get(chapter_id, user_id)
    if not person:
        raise LookupError("This person is not on the people list.")
    held = [r for r in person["roles"] if r in ROLES]
    was = [r for r in held if r in roles_in_force]
    if grant:
        if role in was:
            raise ValueError(f"{_who(person)} already holds the {ROLE_WORDS[role]} role.")
        to = [r for r in ROLES if r in was or r == role]
    else:
        if role not in was:
            raise ValueError(f"{_who(person)} does not hold the {ROLE_WORDS[role]} role.")
        if role == "administrator" and len(await _administrators(people)) <= 1:
            raise ValueError(f"{_who(person)} is the only administrator. Grant the Administrator "
                             "role to someone else first.")
        to = [r for r in was if r != role]
    # A role not in force now is kept as held: switching CENTRAL_COURSES off and
    # on again loses no one's course role.
    kept = [r for r in held if r not in roles_in_force]
    await people.set_roles(chapter_id, user_id, [r for r in ROLES if r in to or r in kept],
                           by=actor, now=now)
    return await people.get(chapter_id, user_id), {"roles": {"from": was, "to": to}}
