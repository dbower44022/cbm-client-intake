"""The account health report (prds/user-administration-plan.md § 6.4, phase 4).

One page of standing problems with the CRM's user accounts, each section
naming its fix:

1. Active accounts with no team.
2. Every administrator account, with its last sign-in.
3. Active accounts that have not signed in for 90 days.
4. Active accounts whose mentor profile says the member has left.
5. Accounts created more than 14 days ago that have never signed in.

Read only, as the signed-in administrator (U1). Only person accounts
(regular and administrator) are judged; API, system and portal accounts are
left out. Each fix is done on the account's own page (Edit, or Other
actions ▾ → Deactivate): bulk changes are § 6.6, held (U5).

**Last sign-in.** The CRM's ``lastAccess`` comes from its access tokens,
which it purges, so an empty value does not mean "never": the sign-in log
(``AuthLogRecord``, successful rows) is read for those, as the delete check
does. A log that cannot be read leaves the sign-in unknown, and an unknown
sign-in is never reported as "never signed in".
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from core.espo import EspoError
from core.login_guard import login_ids

log = logging.getLogger("cbm_intake.users.health")

USER = "User"
MENTOR_PROFILE = "CMentorProfile"
_PAGE = 200
PERSON_TYPES = ("regular", "admin")
IDLE_DAYS = 90
NEW_DAYS = 14

#: A mentor profile in one of these statuses, or with a departure date on or
#: before today, says the member has left.
LEFT_STATUSES = frozenset({"Resigned", "Retired", "Terminated", "Declined"})

UNKNOWN = "unknown"

SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("noTeam", "Active regular accounts with no team",
     "An account in no team sees almost nothing and is refused by every application. "
     "Fix: open the account, click Edit, and give it its team."),
    ("admins", "Administrator accounts",
     "Every administrator account, which may do anything in the CRM. Fix: an "
     "administrator account nobody uses, or one a person does not need, is turned into "
     "a Regular account (Edit) or deactivated (Other actions ▾)."),
    ("idle", f"Active accounts not signed in for {IDLE_DAYS} days",
     "An account nobody uses is a way in that nobody is watching. Fix: ask the person; "
     "deactivate the account (Other actions ▾) if they no longer need it."),
    ("left", "Active accounts of members who have left",
     "The mentor profile says the member has left (its status, or a departure date), "
     "but the account can still sign in. Fix: deactivate the account (Other actions ▾)."),
    ("neverSignedIn", f"Accounts never signed in, {NEW_DAYS} days after they were made",
     "The person may never have received their sign-in. Fix: open the account and use "
     "Other actions ▾ → Email a password-change link, or deactivate it if it is not needed."),
)


def _stamp(v: Any) -> Optional[datetime]:
    """A CRM date-time (UTC, no offset) as an aware datetime, or None."""
    if not v:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace(" ", "T").replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


async def _all(client: Any, entity: str, select: str, **kw: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        page = (await client.list(entity, select=select, max_size=_PAGE,
                                  offset=offset, **kw)).get("list", [])
        rows.extend(page)
        if len(page) < _PAGE:
            return rows
        offset += _PAGE


async def last_sign_in(client: Any, user_id: str) -> Any:
    """The account's last sign-in as a datetime, None for never, or
    :data:`UNKNOWN` when the CRM could not say."""
    try:
        rec = await client.get(USER, user_id, select="id,lastAccess")
        seen = _stamp(rec.get("lastAccess"))
        if seen:
            return seen
        logged = await client.list("AuthLogRecord", select="id,createdAt", max_size=1,
                                   order_by="createdAt", order="desc", where=[
                                       {"type": "equals", "attribute": "userId", "value": user_id},
                                       {"type": "isFalse", "attribute": "isDenied"}])
        rows = logged.get("list") or []
        return _stamp(rows[0].get("createdAt")) if rows else None
    except EspoError as exc:
        log.info("users: last sign-in unreadable for %s: %s", user_id, exc)
        return UNKNOWN


def _left(p: dict[str, Any], today: date) -> Optional[str]:
    """Why a mentor profile says its member has left, or None."""
    status = p.get("mentorStatus") or ""
    if status in LEFT_STATUSES:
        return f"mentor profile status {status}"
    dep = p.get("departureDate")
    if dep:
        try:
            if date.fromisoformat(str(dep)[:10]) <= today:
                return f"departure date {str(dep)[:10]}"
        except ValueError:
            pass
    return None


#: What kind of account a row is (Doug, 12-04-26, stop 4 step 2.2: two
#: administrator rows "don't look like users").
KIND_PERSON = "Person"
KIND_PROVISIONING = "Program: this application's provisioning sign-in"
KIND_PROGRAM = "Not a person: no email address and no linked Contact"
KIND_BUILT_IN = "The CRM's own first administrator, made when it was installed"


def kind_of(u: dict[str, Any], provision_user: str = "") -> str:
    """A person, or a sign-in a program uses. The application's own
    provisioning sign-in is named from its setting; any other account with
    neither an email address nor a linked Contact is taken to be a program's
    (``crm.config``, the CRM configuration administrator, is one)."""
    name = (u.get("userName") or "").strip().lower()
    if provision_user and name == provision_user.strip().lower():
        return KIND_PROVISIONING
    if name == "admin":
        # EspoCRM's installer makes it; people sign in with it, but it is
        # nobody's own account.
        return KIND_BUILT_IN
    if not (u.get("emailAddress") or "").strip() and not u.get("cLinkedContactId"):
        return KIND_PROGRAM
    return KIND_PERSON


async def report(client: Any, *, now: Optional[datetime] = None,
                 provision_user: str = "") -> dict[str, Any]:
    """The five sections, each with its rows."""
    now = now or datetime.now(timezone.utc)
    users = [u for u in await _all(client, USER,
                                   "id,name,userName,type,isActive,teamsIds,createdAt,"
                                   "emailAddress,cLinkedContactId")
             if (u.get("type") or "") in PERSON_TYPES]

    sem = asyncio.Semaphore(8)

    async def seen(u: dict[str, Any]) -> Any:
        async with sem:
            return await last_sign_in(client, u["id"])

    last = dict(zip([u["id"] for u in users], await asyncio.gather(*(seen(u) for u in users))))

    profiles_note = ""
    try:
        profiles = await _all(client, MENTOR_PROFILE,
                              "id,name,mentorStatus,departureDate,assignedUserId,assignedUsersIds")
    except EspoError as exc:
        log.info("users: mentor profiles unreadable for the health report: %s", exc)
        profiles, profiles_note = [], ("The mentor profiles could not be read, so members who "
                                       "have left are not listed.")
    left_by_user: dict[str, list[str]] = {}
    today = now.astimezone(timezone.utc).date()
    for p in profiles:
        why = _left(p, today)
        if why:
            for uid in login_ids(p):
                left_by_user.setdefault(uid, []).append(f"{p.get('name') or p['id']}: {why}")

    def row(u: dict[str, Any], detail: str = "") -> dict[str, Any]:
        s = last[u["id"]]
        return {"id": u["id"], "name": u.get("name") or "", "userName": u.get("userName") or "",
                "isActive": bool(u.get("isActive")),
                "lastSignIn": None if s in (None, UNKNOWN) else s.isoformat(),
                "lastSignInUnknown": s == UNKNOWN, "detail": detail,
                "kind": kind_of(u, provision_user)}

    rows: dict[str, list[dict[str, Any]]] = {k: [] for k, _, _ in SECTIONS}
    for u in users:
        active = bool(u.get("isActive"))
        s = last[u["id"]]
        created = _stamp(u.get("createdAt"))
        # An administrator passes every check without a team, so only a
        # regular account with none is a problem.
        if active and (u.get("type") or "") == "regular" and not (u.get("teamsIds") or []):
            rows["noTeam"].append(row(u))
        if (u.get("type") or "") == "admin":
            rows["admins"].append(row(u, "" if active else "Inactive"))
        if active and isinstance(s, datetime) and now - s > timedelta(days=IDLE_DAYS):
            rows["idle"].append(row(u, f"{(now - s).days} days"))
        if active and u["id"] in left_by_user:
            rows["left"].append(row(u, "; ".join(left_by_user[u["id"]])))
        if active and s is None and created and now - created > timedelta(days=NEW_DAYS):
            rows["neverSignedIn"].append(row(u, f"made {created.date().isoformat()}"))

    for k in rows:
        rows[k].sort(key=lambda r: (r["name"] or r["userName"]).casefold())
    unknown = sum(1 for u in users if last[u["id"]] == UNKNOWN)
    notes = [n for n in (profiles_note,) if n]
    if unknown:
        notes.append(f"The last sign-in of {unknown} account(s) could not be read; they are "
                     "left out of the two sign-in sections.")
    return {"sections": [{"key": k, "title": t, "fix": f, "rows": rows[k]} for k, t, f in SECTIONS],
            "checked": len(users), "notes": notes, "at": now.isoformat()}
