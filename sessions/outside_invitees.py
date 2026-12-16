"""Outside invitees: a person invited to ONE session who is not a contact of
the record (#140, ``prds/140-session-invitations-plan.md``, task 4; rulings
SI2, SI3, SI4).

An outside invitee is always a Contact (SI2), found by email address or made
from the email composer's short form (SI4), and linked to the session by the
attendee relationship **and to nothing else** (SI3). This module is the find
or make. It never links anybody to anything: the session's save does that,
when the page lists the Contact among the attendees.

The rules, each fixed by a test in ``tests/test_session_invitations.py`` or
``tests/test_record_contacts.py``:

* **Three values are required** (SI2, SI4): first name, last name and email
  address. A missing one is refused in words that name it. The phone and the
  company are optional.
* **Find before make.** The address is looked up under the organization-wide
  key, through ``core.contact_details.find_person`` (every email entry of a
  contact, current or ended, where ``CONTACT_DETAILS`` is on; the built-in
  address otherwise), because a partner or funder manager reads only their
  own Contacts and would otherwise make a second one. A chapter member's
  chapter email address is on the mentor profile, not on the Contact, so the
  profiles are asked first for an address on the chapter's own mail domain.
* **A match is reused and never changed.** The typed name does not overwrite
  the Contact's, and nothing is filled in.
* **Nothing is made without being asked.** ``find`` reads only. ``add``
  reuses a match and makes nothing. ``create`` reuses a match, and only where
  there is none makes one Contact, as the member, with the short form's
  values, stamped with its creator and the domain's team (the rule for every
  staff screen that creates a contact). It makes no lead and sets no Lead
  Source (a staff screen is not an outside source, ruling 48) and no contact
  type (none of the CRM's options fits a one-meeting visitor).
* **No access for the invitee** (SI3). Nothing is written on the session or
  the record, no team is joined, no sign-in is made, and the Contact is not
  linked to the record. The one write beside the create is
  ``manager_access.grant_outside_invitees``: the record's partner or funder
  managers are merged into the Contact's assigned users so that they can read
  it. Nobody is removed.
* **A chapter member** is invited at the chapter email address only, and one
  with none cannot be invited: ``add`` and ``create`` refuse in words.
* **One code path** for Client, Partner and Funder Management. A mentor
  reads every Contact, so the merge of managers does nothing there.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from core import contact_details, member_kinds
from core.branding import abbr
from core.crm_upsert import create_dropping_invalid
from core.phone import e164_or_none

from . import manager_access, service
from .config import DomainConfig
from .service import CONTACT, SessionError

log = logging.getLogger("cbm_intake.sessions.outside_invitees")

#: ``CActionLog.actionType`` for an outside invitee added through this module.
ACT_OUTSIDE_INVITEE = "Outside Invitee Added"

MODE_FIND = "find"        # read only
MODE_ADD = "add"          # reuse a known Contact; make nothing
MODE_CREATE = "create"    # reuse a known Contact, else make one
MODES = (MODE_FIND, MODE_ADD, MODE_CREATE)

#: The three values ruling SI4 requires, with the words that name each.
REQUIRED = (
    ("firstName", "first name"),
    ("lastName", "last name"),
    ("emailAddress", "email address"),
)

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SELECT = "id,name,firstName,lastName,emailAddress,accountId,accountName,cContactType"


class NotInvitable(SessionError):
    """The person is known but cannot be an outside invitee (the router
    answers 409 with the message)."""


def _text(values: dict[str, Any], key: str) -> str:
    return str(values.get(key) or "").strip()


def check(values: dict[str, Any], mode: str) -> tuple[str, str, str]:
    """The three required values, or :class:`SessionError` (a readable 400)
    naming every one that is missing."""
    if mode not in MODES:
        raise SessionError(
            "The request was not understood. Its mode is one of: " + ", ".join(MODES) + ".")
    missing = [words for key, words in REQUIRED if not _text(values, key)]
    if missing:
        raise SessionError(
            "To invite someone else, give their " + _and(missing) + ".")
    email = _text(values, "emailAddress")
    if not _EMAIL.match(email):
        raise SessionError(f"\"{email}\" is not an email address. Check it and try again.")
    return _text(values, "firstName"), _text(values, "lastName"), email


def _and(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


async def _find(system: Any, email: str) -> tuple[Optional[dict[str, Any]], bool]:
    """The Contact ``email`` identifies, read under the organization-wide
    key, and whether a mentor profile's chapter email address named it."""
    if service._internal_address(email):
        try:
            profiles = await service.member_profiles(system)
        except Exception as exc:  # noqa: BLE001 — the Contact lookup still runs
            log.warning("outside invitee: mentor profiles not read: %s", exc)
            profiles = []
        for prof in profiles:
            if (prof.get("cbmEmail") or "").strip().lower() != email.lower():
                continue
            contact_id = await service._resolve_member_contact(system, prof)
            if not contact_id:
                raise NotInvitable(
                    f"{prof.get('name') or 'This person'} is a chapter member whose profile "
                    f"has no Contact, so they cannot be added to a session. Ask {abbr()} "
                    f"staff to link the member's Contact.")
            contact = await system.get(CONTACT, contact_id, select=_SELECT)
            return {**contact, "id": contact.get("id") or contact_id}, True
    contact = await contact_details.find_person(
        system, email=email, select=_SELECT, system=system)
    return contact, False


async def _describe(
    cfg: DomainConfig, client: Any, system: Any, parent_id: str,
    contact: dict[str, Any], typed_email: str, *, by_profile: bool = False,
) -> dict[str, Any]:
    """The person as the pop-up shows them: who they are, whether they are
    already on the record, whether they are a chapter member, the exact
    address an invitation would use, and whether they can be invited."""
    cid = str(contact["id"])
    email = (contact.get("emailAddress") or "").strip().lower()
    name = contact.get("name") or " ".join(
        w for w in (contact.get("firstName"), contact.get("lastName")) if w) or email
    people = await service.record_people(cfg, client, parent_id)
    kind = service.attendee_kind(cid, people)
    former = cid in people["former"] and kind == service.ATTENDEE_CONTACT
    typed = by_profile or member_kinds.is_member_contact(contact.get("cContactType"))
    row = {"id": cid, "email": email, **({"memberContact": True} if typed else {})}
    chapter = await service.chapter_member_emails(system, [row])
    is_member = cid in chapter or typed
    chapter_email = chapter.get(cid, "") if is_member else None
    invite_at = chapter_email if is_member else email
    reason = None
    if former:
        reason = "a former contact"
    elif is_member and not chapter_email:
        reason = "a chapter member with no chapter email address"
    elif not invite_at:
        reason = "no email address"
    message = None
    if kind == service.ATTENDEE_MEMBER:
        message = (f"{name} is one of this record's {abbr()} members. "
                   f"Tick them in the list of people to invite.")
    elif former:
        message = (f"{name} is a former contact of this record, and a former contact is not "
                   f"invited. Make them an active contact again on the Contacts tab first.")
    elif kind == service.ATTENDEE_CONTACT:
        message = (f"{name} is already a contact of this record. "
                   f"Tick them in the list of people to invite.")
    elif is_member and not chapter_email:
        message = (f"{name} is a chapter member with no chapter email address, so they cannot "
                   f"be invited. A chapter member is never invited at a personal address.")
    elif not invite_at:
        message = f"{name} has no current email address, so they cannot be invited."
    elif is_member:
        message = (f"{name} is a chapter member, not on this record. "
                   f"The invitation goes to {invite_at}.")
    elif typed_email.strip().lower() != invite_at:
        message = (f"{typed_email.strip()} belongs to {name}, whose address is now "
                   f"{invite_at}. The invitation goes to {invite_at}.")
    return {
        "id": cid,
        "name": name,
        "email": email or None,
        "companyName": contact.get("accountName") or None,
        "companyId": contact.get("accountId") or None,
        "kind": kind,
        "former": former,
        "chapterMember": is_member,
        "chapterEmail": chapter_email,
        "inviteAt": invite_at or None,
        "canInvite": reason is None,
        "reason": reason,
        "message": message,
    }


async def _company(system: Any, values: dict[str, Any]) -> Optional[str]:
    """The company the member chose for a new Contact: one picked
    (``accountId``), else one confirmed by name (``newCompanyName``), found or
    made under the organization-wide key by the email composer's own rule
    (``comms.service.resolve_company``). The page asks before it sends a
    name: a company is never made silently."""
    picked = _text(values, "accountId")
    if picked:
        return picked
    name = _text(values, "newCompanyName")
    if not name:
        return None
    from comms import service as comms_service  # lazy: comms imports widely

    return await comms_service.resolve_company(system, system, name)


async def _make(
    cfg: DomainConfig, client: Any, system: Any, values: dict[str, Any],
    first: str, last: str, email: str, user_id: str,
) -> tuple[dict[str, Any], bool]:
    """Create the Contact as the member (the CRM records them as its
    creator), stamped with the creator and the domain's team so that a role
    whose Assignment Permission is *team* accepts it and a role that reads
    at *team* or *own* can read it back. Returns (the Contact, whether the
    typed phone was dropped as implausible)."""
    payload: dict[str, Any] = {"firstName": first, "lastName": last, "emailAddress": email}
    phone = _text(values, "phoneNumber")
    normalized = e164_or_none(phone) if phone else None
    if normalized:
        payload["phoneNumber"] = normalized
    company_id = await _company(system, values)
    if company_id:
        payload["accountId"] = company_id
    payload.update(service._owner_stamps(
        user_id, await service._quick_add_team_ids(cfg, system)))
    created = await create_dropping_invalid(client, CONTACT, payload)
    log.info("outside invitee: Contact/%s created by %s", created.get("id"), user_id)
    try:
        contact = await system.get(CONTACT, created["id"], select=_SELECT)
    except Exception as exc:  # noqa: BLE001 — the Contact exists; describe what was sent
        log.warning("outside invitee: new Contact/%s not read back: %s", created.get("id"), exc)
        contact = dict(payload)
    return {**contact, "id": created["id"]}, bool(phone and not normalized)


async def find_or_make(
    cfg: DomainConfig, client: Any, system: Any, parent_id: str, values: dict[str, Any],
    *, mode: str = MODE_FIND, user_id: str = "",
) -> dict[str, Any]:
    """Find the person an email address identifies, or make their Contact,
    for an outside invitee of one of this record's sessions.

    ``client`` is the member's own, ``system`` the organization-wide key's.
    ``values`` holds ``firstName``, ``lastName`` and ``emailAddress`` (all
    required) and, for a new Contact, ``phoneNumber``, ``accountId`` or
    ``newCompanyName`` (all optional). ``mode`` is one of :data:`MODES`.

    Returns ``{"found", "created", "added", "contact", "message",
    "phoneDropped", "access"}``. ``added`` true means the page may list
    ``contact.id`` among the session's attendees: the Contact exists, the
    record's managers can read it, and it can be invited. The Contact is NOT
    linked to the session here; the session's save does that.

    Raises :class:`SessionError` for a missing or malformed value,
    :class:`NotInvitable` where the person is known and cannot be invited,
    and what the CRM raises for the member's read of the record or their
    create of the Contact."""
    first, last, email = check(values, mode)
    # The member's own read of the record is the gate: everything after it
    # may run under the organization-wide key.
    await client.get(cfg.parent_entity, parent_id, select="name")
    contact, by_profile = await _find(system, email)
    found = contact is not None
    answer: dict[str, Any] = {
        "found": found, "created": False, "added": False, "contact": None,
        "message": None, "phoneDropped": False, "access": None,
    }
    if not found:
        if mode != MODE_CREATE:
            return answer
        contact, answer["phoneDropped"] = await _make(
            cfg, client, system, values, first, last, email, user_id)
        answer["created"] = True
    person = await _describe(cfg, client, system, parent_id, contact, email,
                             by_profile=by_profile)
    answer["contact"], answer["message"] = person, person["message"]
    if mode == MODE_FIND:
        return answer
    if person["kind"] != service.ATTENDEE_OUTSIDE:
        return answer          # already on the record: nothing to add or write
    if not person["canInvite"]:
        raise NotInvitable(person["message"] or "This person cannot be invited.")
    answer["access"] = await manager_access.grant_outside_invitees(
        cfg, parent_id, [person["id"]], client=system)
    answer["added"] = True
    return answer


def summary(result: dict[str, Any]) -> str:
    """The action history's sentence for an added outside invitee."""
    person = result.get("contact") or {}
    how = "a new contact" if result.get("created") else "a contact already known"
    return (f"Outside invitee added for a session: {person.get('name') or 'a contact'} "
            f"({how}). Not a contact of this record.")
