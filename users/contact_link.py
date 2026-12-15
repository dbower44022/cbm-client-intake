"""A login's link to its Contact (prds/user-administration-plan.md, U6 and
U7, phase 3a).

Every person's login points at their own Contact through
``User.cLinkedContact``. The link is derived, never guessed, from the chain
the CRM already holds: the login, the one mentor profile it is assigned to,
and that profile's ``contactRecord``. Where the chain is missing or
disagrees, nothing is written and the report says why.

The Contact owns four fields (U6): salutation, first name, last name and the
primary phone. Email is never compared or copied: the login's is the
member's mailbox and user name, the Contact's is personal. A Contact's title
is not stored, so it is not one of them.

Part 1 fills the links and reports where the four fields differ. Part 2
copies them, Contact to login, behind its own switch (``USER_CONTACT_COPY``,
which needs ``USER_CONTACT_LINK``): the nightly pass and Run the check now
copy every difference, and My Profile and Mentor Administration copy
at once when they save one of the four (``copy_on_save``). Only a linked
login is ever written: the link is the proof the chain agreed.

The report is read with whatever client the caller passes (the
administrator's own sign-in on the page, the application's key in the
worker). Writing a link to someone else's login needs a CRM administrator:
the page uses the administrator's own sign-in (U1), the worker the
provisioning administrator account (U7).
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from core.config import Settings
from core.espo import EspoError
from core.login_guard import login_ids, same_address

log = logging.getLogger("cbm_intake.users.contact_link")

USER = "User"
CONTACT = "Contact"
MENTOR_PROFILE = "CMentorProfile"
LINK = "cLinkedContact"
_PAGE = 200  # a list maxSize over 200 is a 403 (root CLAUDE.md)

#: The fields the Contact owns, with the words the report uses (U6).
FIELDS: tuple[tuple[str, str], ...] = (
    ("salutationName", "Salutation"),
    ("firstName", "First name"),
    ("lastName", "Last name"),
    ("phoneNumber", "Phone"),
)

#: What the User Administration edit form may not change on a login whose
#: Contact owns these fields (phones travel as phoneNumberData there).
OWNED_KEYS = {"salutationName", "firstName", "lastName", "phoneNumber", "phoneNumberData"}

#: Logins that never belong to a person.
NOT_PERSON_TYPES = {"api", "system", "portal", "super-admin"}

#: Why a login has no linked Contact, in the page's words. The key is the
#: report row's ``state``.
REASONS = {
    "not_person": "Not a person's login",
    "no_profile": "No mentor profile carries this login, so its Contact is not known",
    "no_contact": "Its mentor profile has no Contact",
    "two_profiles": "This login is on more than one mentor profile; a login-integrity fault",
    "email_differs": "Its mentor profile's CBM email is not this login's user name; "
                     "a login-integrity fault",
    "link_differs": "The login points at a different Contact from its mentor profile's",
    "no_field": "This CRM has no Contact link on user accounts",
}

_USER_SELECT = ("id,name,userName,type,isActive," + LINK + "Id," + LINK + "Name,"
                + ",".join(f for f, _ in FIELDS))
_PROFILE_SELECT = "id,name,cbmEmail,assignedUserId,assignedUsersIds,contactRecordId"
_CONTACT_SELECT = "id,name," + ",".join(f for f, _ in FIELDS)


async def has_link_field(client: Any) -> bool:
    """Whether this CRM's User carries ``cLinkedContact``. Reads the enclosing
    dict, never a scalar key (a scalar comes back unquoted and reads as None).
    A failed read counts as present, so a hiccup never hides the report."""
    try:
        fields = await client.metadata(f"entityDefs.{USER}.fields")
    except EspoError:
        return True
    return not isinstance(fields, dict) or LINK in fields


async def _all(client: Any, entity: str, select: str,
               where: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        kw: dict[str, Any] = {"select": select, "max_size": _PAGE, "offset": offset}
        if where:
            kw["where"] = where
        page = (await client.list(entity, **kw)).get("list", [])
        rows.extend(page)
        if len(page) < _PAGE:
            return rows
        offset += _PAGE


async def _contacts(client: Any, ids: list[str]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        rows = await _all(client, CONTACT, _CONTACT_SELECT,
                          [{"type": "in", "attribute": "id", "value": chunk}])
        out.update({r["id"]: r for r in rows})
    return await _primary_phones(client, out)


async def _primary_phones(client: Any, contacts: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Where contact details are kept with a history (#136, task 8;
    ``CONTACT_DETAILS`` on and the CRM has Contact Detail), the phone a
    sign-in takes from its Contact is the contact's **primary current
    phone**, read through the engine (``core/contact_details.py``), never
    the built-in field on its own. A contact with no phone entry at all
    (not converted yet) keeps the built-in value, and so does one whose read
    did not return the phone (a field rule that hides it must not read as
    blank). Best-effort: where the engine cannot be read, the built-in
    values stand, which the engine keeps equal to the primary current one."""
    from core import contact_details

    if not contacts:
        return contacts
    try:
        if not await contact_details.active(client):
            return contacts
        entries = await contact_details.entries_for(client, list(contacts))
    except Exception as exc:  # noqa: BLE001 — the built-in values stand
        log.warning("contact link: primary phones unreadable through the engine: %s", exc)
        return contacts
    for contact_id, mine in entries.items():
        contact = contacts.get(contact_id)
        if contact is None or "phoneNumber" not in contact:
            continue
        if not any(e["kind"] == contact_details.KIND_PHONE for e in mine):
            continue
        primary = contact_details.primary_entry(mine, contact_details.KIND_PHONE)
        contact["phoneNumber"] = primary["value"] if primary else None
    return contacts


def _text(v: Any) -> str:
    """A value as a reader sees it: blank and missing are the same, spacing
    inside and around is not a difference."""
    return re.sub(r"\s+", " ", str(v or "")).strip()


def _phone(v: Any) -> str:
    """A phone as its digits, a leading US 1 dropped, so +12165551212 and
    (216) 555-1212 are the same number."""
    d = re.sub(r"\D", "", str(v or ""))
    return d[1:] if len(d) == 11 and d.startswith("1") else d


def differences(login: dict[str, Any], contact: dict[str, Any]) -> list[dict[str, str]]:
    """The fields the Contact owns whose values a reader would call different."""
    out = []
    for field, words in FIELDS:
        same = (_phone if field == "phoneNumber" else _text)
        if same(login.get(field)) != same(contact.get(field)):
            out.append({"field": field, "label": words,
                        "login": _text(login.get(field)), "contact": _text(contact.get(field))})
    return out


def classify(user: dict[str, Any], profiles: list[dict[str, Any]]) -> dict[str, Any]:
    """Which Contact this login's chain names, or why there is none.
    ``profiles``: every mentor profile carrying this login."""
    if (user.get("type") or "") in NOT_PERSON_TYPES:
        return {"state": "not_person"}
    if not profiles:
        return {"state": "no_profile"}
    if len(profiles) > 1:
        return {"state": "two_profiles", "profiles": [p.get("name") or p["id"] for p in profiles]}
    prof = profiles[0]
    if not same_address(prof.get("cbmEmail"), user.get("userName")):
        return {"state": "email_differs", "profile": prof.get("name") or prof["id"]}
    cid = prof.get("contactRecordId")
    if not cid:
        return {"state": "no_contact", "profile": prof.get("name") or prof["id"]}
    current = user.get(LINK + "Id")
    if current and current != cid:
        return {"state": "link_differs", "contactId": cid, "currentId": current}
    return {"state": "linked" if current else "to_link", "contactId": cid,
            "profile": prof.get("name") or prof["id"]}


async def build_report(client: Any) -> dict[str, Any]:
    """One row per login: its chain's Contact, or why there is none, and
    where the four fields differ. Reads only."""
    if not await has_link_field(client):
        return {"field": False, "rows": [], "counts": {}}
    users = await _all(client, USER, _USER_SELECT)
    profiles = await _all(client, MENTOR_PROFILE, _PROFILE_SELECT)
    carrying: dict[str, list[dict[str, Any]]] = {}
    for p in profiles:
        for uid in login_ids(p):
            carrying.setdefault(uid, []).append(p)

    rows = []
    for u in users:
        row = {"id": u["id"], "name": u.get("name") or "", "userName": u.get("userName") or "",
               "type": u.get("type") or "", "isActive": bool(u.get("isActive")),
               **classify(u, carrying.get(u["id"], []))}
        rows.append((u, row))

    wanted = sorted({r["contactId"] for _, r in rows if r.get("contactId")})
    contacts = await _contacts(client, wanted) if wanted else {}
    out = []
    counts: dict[str, int] = {}
    for u, row in rows:
        c = contacts.get(row.get("contactId") or "")
        if row["state"] in ("linked", "to_link"):
            if c is None:
                row = {**row, "state": "no_contact"}
            else:
                row["contactName"] = c.get("name") or ""
                row["differences"] = differences(u, c)
        if row["state"] in REASONS:
            row["reason"] = REASONS[row["state"]]
        counts[row["state"]] = counts.get(row["state"], 0) + 1
        if row.get("differences"):
            counts["differs"] = counts.get("differs", 0) + 1
        out.append(row)
    out.sort(key=lambda r: (r["name"] or r["userName"]).casefold())
    return {"field": True, "rows": out, "counts": counts}


async def fill_links(writer: Any, report: dict[str, Any]) -> list[dict[str, Any]]:
    """Write the chain's Contact onto every login whose link is empty. Never
    replaces a link that is set (a differing one is reported, not changed).
    Returns what was written, one entry per login, with any refusal."""
    done = []
    for row in report.get("rows") or []:
        if row.get("state") != "to_link":
            continue
        entry = {"userId": row["id"], "userName": row["userName"],
                 "contactId": row["contactId"], "contactName": row.get("contactName") or ""}
        try:
            await writer.update(USER, row["id"], {LINK + "Id": row["contactId"]})
            entry["ok"] = True
        except EspoError as exc:
            log.warning("contact link: could not link %s to Contact %s: %s",
                        row["userName"], row["contactId"], exc)
            entry["ok"], entry["error"] = False, str(exc)
        done.append(entry)
    return done


def copying(settings: Settings) -> bool:
    """Part 2's switch, which needs part 1's."""
    return bool(settings.user_contact_link and settings.user_contact_copy)


def copy_payload(diffs: list[dict[str, str]], contact: dict[str, Any]) -> dict[str, Any]:
    """The Contact's value for each differing field; blank is sent as None.
    The phone is written as ``phoneNumber``, which the CRM makes the login's
    primary number, leaving any other number on the login alone."""
    return {d["field"]: (_text(contact.get(d["field"])) or None) for d in diffs}


def copyable(user: dict[str, Any], contact: dict[str, Any]) -> list[dict[str, str]]:
    """The differences that may be copied. A field the Contact read did not
    return is skipped (a field rule that hides it would otherwise read as
    blank and erase the login's value), and a blank last name is never
    sent: a login must keep one."""
    return [d for d in differences(user, contact)
            if d["field"] in contact and not (d["field"] == "lastName" and not d["contact"])]


async def _copy_one(writer: Any, user: dict[str, Any], contact: dict[str, Any]) -> Optional[dict[str, Any]]:
    diffs = copyable(user, contact)
    if not diffs:
        return None
    entry: dict[str, Any] = {
        "userId": user["id"], "userName": user.get("userName") or "",
        "contactName": contact.get("name") or "",
        "fields": {d["field"]: {"from": d["login"] or None, "to": d["contact"] or None} for d in diffs},
    }
    try:
        await writer.update(USER, user["id"], copy_payload(diffs, contact))
        entry["ok"] = True
    except EspoError as exc:
        log.warning("contact link: could not copy %s's Contact to the login: %s",
                    entry["userName"], exc)
        entry["ok"], entry["error"] = False, str(exc)
    return entry


async def copy_to_logins(reader: Any, writer: Any) -> list[dict[str, Any]]:
    """Copy the four fields from each linked login's Contact wherever they
    differ (the nightly pass and Run the check now). Reads afresh, so a login
    linked a moment ago is copied in the same pass."""
    report = await build_report(reader)
    users = {u["id"]: u for u in await _all(reader, USER, _USER_SELECT)}
    wanted = sorted({r["contactId"] for r in report["rows"]
                     if r["state"] == "linked" and r.get("differences")})
    contacts = await _contacts(reader, wanted) if wanted else {}
    done = []
    for r in report["rows"]:
        c = contacts.get(r.get("contactId") or "")
        if r["state"] != "linked" or c is None or r["id"] not in users:
            continue
        entry = await _copy_one(writer, users[r["id"]], c)
        if entry:
            done.append(entry)
    return done


async def copy_on_save(contact_id: str) -> list[str]:
    """After an application screen saved a Contact (U6): copy its four fields
    to every login linked to it, at once, as the administrator account.
    Best-effort: never raises; returns the words to show when a copy failed,
    so the Contact save still succeeds and says so. Empty when copying is
    off or nothing differed."""
    from assignments.stamps import system_client
    from core.admin_client import admin_client_factory
    from core.config import get_settings

    settings = get_settings()
    if not copying(settings) or settings.espo_dry_run or not settings.espo_api_key or not contact_id:
        return []
    failed = ("The Contact was saved, but its name or phone was not copied to the person's "
              "login; tonight's check copies it.")
    try:
        reader = system_client(settings)
        users = await _all(reader, USER, _USER_SELECT,
                           [{"type": "equals", "attribute": LINK + "Id", "value": contact_id}])
        if not users:
            return []
        # Only a login whose chain still agrees (the same rule as the nightly
        # pass): a stale or hand-set link to this Contact is never written.
        profiles = await _all(reader, MENTOR_PROFILE, _PROFILE_SELECT)
        def agrees(u: dict[str, Any]) -> bool:
            row = classify(u, [p for p in profiles if u["id"] in login_ids(p)])
            return row["state"] == "linked" and row.get("contactId") == contact_id

        users = [u for u in users if agrees(u)]
        if not users:
            return []
        contact = await reader.get(CONTACT, contact_id, select=_CONTACT_SELECT)
        contact = (await _primary_phones(reader, {contact_id: contact}))[contact_id]
        pending = [u for u in users if copyable(u, contact)]
        if not pending:
            return []
        factory = admin_client_factory(settings)
        if factory is None:
            log.warning("contact link: no administrator sign-in on this component; "
                        "Contact %s not copied to its login", contact_id)
            return [failed]
        writer = await factory()
        done = [e for e in [await _copy_one(writer, u, contact) for u in pending] if e]
        await record(done, actor_id="", actor_name="System: copied from the Contact on save")
        return [failed] if any(not d["ok"] for d in done) else []
    except Exception as exc:  # noqa: BLE001 — a side effect never fails the user's save
        log.warning("contact link: copy on save failed for Contact %s: %s", contact_id, exc)
        return [failed]


def reason_for(row: dict[str, Any]) -> str:
    return REASONS.get(row.get("state") or "", "")


async def explain(client: Any, user: dict[str, Any]) -> str:
    """Why one login has no linked Contact, for the user page. Empty when
    the reason cannot be read (the page then shows a dash)."""
    try:
        if not await has_link_field(client):
            return REASONS["no_field"]
        if (user.get("type") or "") in NOT_PERSON_TYPES:
            return REASONS["not_person"]
        profiles = [p for p in await _all(client, MENTOR_PROFILE, _PROFILE_SELECT)
                    if user["id"] in login_ids(p)]
        row = classify(user, profiles)
    except EspoError as exc:
        log.info("contact link: could not explain %s: %s", user.get("id"), exc)
        return ""
    if row["state"] == "to_link":
        return "Not linked yet: its Contact is " + (row.get("profile") or "") + "'s. " \
               "The nightly check, or Run the check now, links it."
    return REASONS.get(row["state"], "")


async def run_nightly(settings: Settings) -> Optional[dict[str, int]]:
    """The worker's pass (U7): read with the application's key, write the
    links as the provisioning administrator, record each link in the action
    history. None when it cannot run here."""
    from assignments.stamps import system_client
    from core.admin_client import admin_client_factory

    if settings.espo_dry_run or not settings.espo_api_key or not settings.user_contact_link:
        return None
    report = await build_report(system_client(settings))
    if not report["field"]:
        log.info("contact link: this CRM has no %s on User; nothing to do", LINK)
        return None
    pending = [r for r in report["rows"] if r["state"] == "to_link"]
    summary = {"logins": len(report["rows"]), "toLink": len(pending), "linked": 0,
               "differs": report["counts"].get("differs", 0), "errors": 0}
    if pending:
        factory = admin_client_factory(settings)
        if factory is None:
            log.warning("contact link: %d login(s) to link, but the worker has no administrator "
                        "sign-in (ESPO_PROVISION_USERNAME / _PASSWORD)", len(pending))
            summary["errors"] = len(pending)
        else:
            done = await fill_links(await factory(), report)
            await record(done, actor_id="", actor_name="System: nightly Contact link")
            summary["linked"] = sum(1 for d in done if d["ok"])
            summary["errors"] = sum(1 for d in done if not d["ok"])
    summary["copied"] = 0
    if copying(settings) and summary["differs"]:
        factory = admin_client_factory(settings)
        if factory is None:
            log.warning("contact link: %d login(s) differ from their Contact, but the worker "
                        "has no administrator sign-in to copy them", summary["differs"])
        else:
            copied = await copy_to_logins(system_client(settings), await factory())
            await record(copied, actor_id="", actor_name="System: nightly copy from the Contact")
            summary["copied"] = sum(1 for d in copied if d["ok"])
            summary["errors"] += sum(1 for d in copied if not d["ok"])
    log.info("contact link: %(logins)d logins, %(linked)d linked, %(copied)d copied from their "
             "Contact, %(errors)d errors, %(differs)d differed", summary)
    return summary


async def record(done: list[dict[str, Any]], *, actor_id: str, actor_name: str) -> None:
    """One action-history row per link written, old and new values (Q5.4)."""
    from core.action_log import log_action

    from .service import APP

    for d in done:
        if not d.get("ok"):
            continue
        if "fields" in d:  # a copy from the Contact
            names = ", ".join(w for f, w in FIELDS if f in d["fields"])
            action, summary = ("Copy from Contact",
                               f"Copied {names} from the Contact {d['contactName']} to {d['userName']}")
            fields = d["fields"]
        else:  # a link
            action, summary = ("Link Contact",
                               f"Linked {d['userName']} to the Contact {d['contactName']}")
            fields = {LINK: {"from": None, "to": d["contactName"] or d["contactId"]}}
        await log_action(app=APP, category="Users", action=action,
                         parent_type="", parent_id="", summary=summary,
                         actor_id=actor_id, actor_name=actor_name,
                         details={"userId": d["userId"], "fields": fields})
