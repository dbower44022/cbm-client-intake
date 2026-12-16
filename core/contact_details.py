"""A contact's emails, phones, postal addresses, companies and place on a
record (#136, ``prds/136-contact-details-plan.md``).

Two parts, each behind its own switch.

**Task 1, ``CONTACT_ALL_ADDRESSES``.** The CRM holds several email addresses
and phone numbers per Contact (``emailAddressData`` / ``phoneNumberData``),
one of each marked primary. Two facts, read live and from the CRM's source on
12-14-26, shape it:

- **A list read never returns the full lists**, whatever it selects; only a
  single-record read does. So :func:`read_lists` is one read per contact.
- **A write of ``emailAddress`` or ``phoneNumber`` alone replaces the
  primary and drops the old one from the contact** (from the CRM's source,
  not yet verified live). So a write that must keep the old value sends the
  full list: :func:`with_kept_values`.

Off, every caller of that part does exactly what it did before this module
existed.

**Task 3, the engine, ``CONTACT_DETAILS``** (rulings CD3 to CD11). The record
type ``CContactDetail`` holds one record per dated fact about a contact: an
email, a phone, a postal address, a company, or the contact's place on a
partner, funder or client engagement. An entry that stops being used is
ended, never deleted. The CRM's built-in fields keep the current values only,
and every action writes both. The engine offers:

- **Read** (:func:`read`, :func:`entries_for`).
- **The actions** (:func:`add`, :func:`correct`, :func:`replace`,
  :func:`end`, :func:`make_primary`, :func:`remove`), each returning the old
  and new values for the History tab as ``{"from", "to"}``.
- **The shared lookup** (:func:`lookup`, :func:`find_contact`): a contact
  found by an email or a phone, current before ended, the latest ended
  otherwise (CD4).
- **A record's contacts** (:func:`record_contacts`), active, or active and
  former (CD10, CD11).

**What "current" means** (ruling CD13): an entry is current when it has no
end date or its end date is after today (:func:`is_current`; "today" is
:func:`today_iso`, UTC). End accepts an end date after today, a planned end:
the entry stays current until that day. Every reader takes an entry's
``current`` from :func:`_entry`; none tests an end date for emptiness.

**Access.** Contact Detail is read and written under the organisation-wide
key (``system``), after the member's own read or write of the Contact
(``client``) has passed. Only the organisation-wide key's role is granted the
record type.

**Feature detection.** Where the CRM has no ``CContactDetail``
(:func:`available`) or the switch is off (:func:`on`), reading, the lookup
and a record's contacts work from the built-in fields alone, as before; the
actions, which exist only to keep a history, refuse in words
(:class:`ContactDetailsUnavailable`).

The nightly check and the conversion are ``core/contact_details_check.py``.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from core.config import get_settings

log = logging.getLogger("cbm_intake.contact_details")

CONTACT = "Contact"
EMAIL = "emailAddress"
PHONE = "phoneNumber"
EMAIL_DATA = "emailAddressData"
PHONE_DATA = "phoneNumberData"

# One single-record read. The two email marks ride along so a primary the CRM
# returned without its list entry can be rebuilt with them (see add_email).
_SELECT = (
    "emailAddress,emailAddressData,emailAddressIsOptedOut,emailAddressIsInvalid,"
    "phoneNumber,phoneNumberData"
)
# The kind a new phone number gets when the CRM's own default cannot be read
# (User Administration's default too).
_DEFAULT_PHONE_TYPE = "Mobile"


def enabled(settings: Any = None) -> bool:
    """Whether ``CONTACT_ALL_ADDRESSES`` is on. Pass the settings object the
    caller already holds (the worker's per-pass one); else the per-request
    settings are read."""
    if settings is None:
        settings = get_settings()
    return bool(getattr(settings, "contact_all_addresses", False))


async def read_lists(client: Any, contact_id: str) -> dict[str, Any]:
    """One contact's primary values and full lists, by a single-record read
    (a list read never returns the lists). Raises what the client raises."""
    return await client.get(CONTACT, contact_id, select=_SELECT)


def _rows(contact: dict[str, Any], data_key: str, value_key: str) -> list[dict[str, Any]]:
    """The CRM's own list entries, copied, each kept exactly as returned
    (its opt-out and invalid marks, a phone's kind)."""
    out = []
    for entry in contact.get(data_key) or []:
        if isinstance(entry, dict) and str(entry.get(value_key) or "").strip():
            out.append(dict(entry))
    return out


def email_addresses(contact: dict[str, Any]) -> list[str]:
    """Every address the contact holds, lower case, the primary first."""
    out: list[str] = []
    primary = str(contact.get(EMAIL) or "").strip().lower()
    if primary:
        out.append(primary)
    for entry in _rows(contact, EMAIL_DATA, EMAIL):
        addr = str(entry[EMAIL]).strip().lower()
        if addr not in out:
            if entry.get("primary") and not primary:
                out.insert(0, addr)
            else:
                out.append(addr)
    return out


def other_emails(contact: dict[str, Any]) -> list[str]:
    """The contact's addresses other than its primary, lower case."""
    primary = str(contact.get(EMAIL) or "").strip().lower()
    all_ = email_addresses(contact)
    if not primary and all_:
        return all_[1:]
    return [a for a in all_ if a != primary]


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def emails_with_primary(contact: dict[str, Any], new: Any) -> Optional[list[dict[str, Any]]]:
    """The full list to send so that ``new`` becomes the primary address and
    every address the contact holds today stays. None when the plain write
    should go as it is: the value is being cleared, it is unchanged, or the
    CRM returned no list to build on."""
    new = str(new or "").strip()
    rows = _rows(contact, EMAIL_DATA, EMAIL)
    if not new or not rows:
        return None
    if new.lower() == str(contact.get(EMAIL) or "").strip().lower():
        return None
    known = next((r for r in rows if str(r[EMAIL]).strip().lower() == new.lower()), None)
    for r in rows:
        r["primary"] = r is known
    if known is None:
        rows.insert(0, {EMAIL: new, "lower": new.lower(), "primary": True,
                        "optOut": False, "invalid": False})
    return rows


def phones_with_primary(
    contact: dict[str, Any], new: Any, default_type: str = _DEFAULT_PHONE_TYPE
) -> Optional[list[dict[str, Any]]]:
    """As :func:`emails_with_primary`, for phone numbers. Two numbers are the
    same when their digits are."""
    new = str(new or "").strip()
    rows = _rows(contact, PHONE_DATA, PHONE)
    if not new or not rows or not _digits(new):
        return None
    if _digits(new) == _digits(contact.get(PHONE)):
        return None
    known = next((r for r in rows if _digits(r[PHONE]) == _digits(new)), None)
    for r in rows:
        r["primary"] = r is known
    if known is None:
        rows.insert(0, {PHONE: new, "primary": True, "type": default_type or _DEFAULT_PHONE_TYPE,
                        "optOut": False, "invalid": False})
    return rows


def emails_with_added(contact: dict[str, Any], address: str) -> Optional[list[dict[str, Any]]]:
    """The full list to send so that ``address`` is one more address of the
    contact. None when the contact already holds it. Where the CRM returned a
    primary but no list, the primary's entry is rebuilt WITH its opt-out and
    invalid marks (the old code rebuilt it without them, which cleared an
    opt-out)."""
    address = str(address or "").strip().lower()
    rows = _rows(contact, EMAIL_DATA, EMAIL)
    primary = str(contact.get(EMAIL) or "").strip()
    if not rows and primary:
        rows = [{EMAIL: primary, "lower": primary.lower(), "primary": True,
                 "optOut": bool(contact.get("emailAddressIsOptedOut")),
                 "invalid": bool(contact.get("emailAddressIsInvalid"))}]
    if any(str(r[EMAIL]).strip().lower() == address for r in rows):
        return None
    rows.append({EMAIL: address, "lower": address, "primary": not rows,
                 "optOut": False, "invalid": False})
    return rows


async def _default_phone_type(client: Any) -> str:
    """The kind the CRM itself gives a new phone number of a Contact."""
    try:
        meta = await client.metadata(f"entityDefs.{CONTACT}.fields.{PHONE}")
        return str((meta or {}).get("defaultType") or _DEFAULT_PHONE_TYPE)
    except Exception as exc:  # noqa: BLE001 — a default, never a failed save
        log.debug("contact details: phone default type unreadable: %s", exc)
        return _DEFAULT_PHONE_TYPE


async def with_kept_values(client: Any, contact_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """The payload to send for a Contact save, so that a changed primary
    email or phone keeps the old value as a further value of the contact.

    Returns ``payload`` itself, untouched, when the switch is off, when the
    save touches neither field, or when the contact cannot be read (the save
    then goes exactly as it did before; best-effort, never a failed save).
    Otherwise a copy with the full list added beside the single value. A
    cleared value is sent as it is: there is no primary to keep the old one
    beside."""
    if not ({EMAIL, PHONE} & set(payload)) or not enabled():
        return payload
    try:
        current = await read_lists(client, contact_id)
    except Exception as exc:  # noqa: BLE001 — the plain write still goes
        log.warning("contact details: %s unreadable before its save (%s); "
                    "sending the single values", contact_id, exc)
        return payload
    out = dict(payload)
    if EMAIL in payload:
        rows = emails_with_primary(current, payload[EMAIL])
        if rows is not None:
            out[EMAIL_DATA] = rows
    if PHONE in payload:
        rows = phones_with_primary(current, payload[PHONE], await _default_phone_type(client))
        if rows is not None:
            out[PHONE_DATA] = rows
    return out


async def add_email(client: Any, contact_id: str, address: str) -> bool:
    """Add one more email address to a contact, keeping every value and mark
    it holds. True when written, False when the contact already held it."""
    current = await read_lists(client, contact_id)
    rows = emails_with_added(current, address)
    if rows is None:
        return False
    await client.update(CONTACT, contact_id, {EMAIL_DATA: rows})
    return True


# =====================================================================================
# The engine (#136, task 3) — behind CONTACT_DETAILS and the CContactDetail record type
# =====================================================================================

ENTITY = "CContactDetail"
KIND_EMAIL = "Email"
KIND_PHONE = "Phone"
KIND_ADDRESS = "Postal address"
KIND_COMPANY = "Company"
KIND_RECORD = "Record contact"
KINDS = (KIND_EMAIL, KIND_PHONE, KIND_ADDRESS, KIND_COMPANY, KIND_RECORD)
#: The kinds that carry one primary current entry per contact.
PRIMARY_KINDS = (KIND_EMAIL, KIND_PHONE, KIND_ADDRESS, KIND_COMPANY)

#: A record that has contacts: its record type -> (the link on Contact Detail
#: that names it, the record's own link to its contacts).
RECORD_LINKS: dict[str, tuple[str, str]] = {
    "CPartnerProfile": ("partnerProfile", "contacts"),
    "CSponsorProfile": ("sponsorProfile", "sponsorContacts"),
    "CEngagement": ("engagement", "engagementContacts"),
}

#: A list page. Above 200 the CRM answers 403, not a shorter page (root CLAUDE.md).
PAGE = 200
#: Ids per ``in`` filter. The plan says up to 200 contacts per read; 80 keeps
#: the request line under a proxy's 8 KB limit (``core/partner_links`` uses the
#: same number). The page of entries that comes back is still up to 200.
ID_BATCH = 80
_LIST_CAP = 100_000

ADDRESS_PARTS = ("Street", "City", "State", "PostalCode", "Country")
_ENTRY_ADDRESS = "postalAddress"       # on Contact Detail
_CONTACT_ADDRESS = "address"           # on Contact
_NAME_MAX = 150
LABEL_MAX = 50
TITLE_MAX = 100
VALUE_MAX = 255

ENTRY_SELECT = (
    "id,name,kind,value,title,label,isPrimary,startDate,endDate,note,createdAt,"
    "contactId,contactName,companyId,companyName,"
    "partnerProfileId,partnerProfileName,sponsorProfileId,sponsorProfileName,"
    "engagementId,engagementName,"
    + ",".join(_ENTRY_ADDRESS + p for p in ADDRESS_PARTS)
)
#: One single-record read of a Contact holds every built-in value the engine
#: mirrors (a list read returns neither the lists nor the companies).
BUILTIN_SELECT = (
    "id,name,modifiedAt,deleted,"
    + _SELECT + ","
    + ",".join(_CONTACT_ADDRESS + p for p in ADDRESS_PARTS)
    + ",accountId,accountName,accountsIds,accountsNames,accountsColumns"
)

#: The note the nightly check leaves on a record-contact entry it ended
#: because the contact was no longer linked to the record. A contact linked
#: again later starts a new entry; a contact ended on purpose stays linked
#: and stays former (``core/contact_details_check.py``).
UNLINKED_NOTE = "No longer linked to the record"
#: The note on an entry made for a company link that was already inactive.
END_UNKNOWN_NOTE = "End date not known"


class ContactDetailError(Exception):
    """An action that cannot run, in words a member can read."""


class ContactDetailsUnavailable(ContactDetailError):
    """The switch is off, or this CRM has no Contact Detail record type."""


def on(settings: Any = None) -> bool:
    """Whether ``CONTACT_DETAILS`` is on. Pass the settings object the caller
    already holds (the worker's per-pass one); else the per-request settings
    are read."""
    if settings is None:
        settings = get_settings()
    return bool(getattr(settings, "contact_details", False))


async def available(system: Any) -> bool:
    """Whether this CRM has the Contact Detail record type. Fails closed:
    an unreadable answer is "not here". The enclosing dict is read, never a
    scalar key (a scalar comes back unquoted and reads as missing)."""
    try:
        fields = await system.metadata(f"entityDefs.{ENTITY}.fields")
    except Exception as exc:  # noqa: BLE001 — unreadable is "not here"
        log.debug("contact details: %s metadata unreadable: %s", ENTITY, exc)
        return False
    return isinstance(fields, dict) and "kind" in fields and "endDate" in fields


async def active(system: Any, settings: Any = None) -> bool:
    """The switch is on AND the CRM has the record type."""
    return bool(system is not None and on(settings) and await available(system))


def system_client(settings: Any = None) -> Any:
    """The organisation-wide key's client, or None in dry-run mode or with no
    key. Contact Detail is read and written with it and nothing else."""
    if settings is None:
        settings = get_settings()
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    from core.espo import EspoClient

    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


def today_iso() -> str:
    """Today's date as the CRM stores a date (UTC, as the CRM's own clock)."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).date().isoformat()


# --- what "current" means (ruling CD13) --------------------------------------------------
# An entry is current when it has no end date or its end date is after today.
# "Today" is :func:`today_iso` and nothing else. This is the one definition:
# every reader in the application takes an entry's ``current`` from
# :func:`_entry`, which asks here, and the engine's own code asks here too.

#: The line the engine keeps in the note of an entry whose end date was set
#: ahead (a planned end). While the entry is still current it means nothing.
#: Once the date has come it tells the nightly check that the value was left
#: in the built-in fields on purpose and is now to be taken out of them, and
#: is not a value somebody put back in the CRM (which the check adopts as
#: new, CD8). The check removes the line when it has done so. Never shown on
#: a page (:func:`plain_note`).
PLANNED_NOTE = "Planned end"


def is_current(entry: Optional[dict[str, Any]], today: Optional[str] = None) -> bool:
    """Whether an entry is current: no end date, or an end date after today
    (CD13). ``today`` is the engine's own date unless a caller that works on
    one fixed day (the nightly check) names it."""
    end = str((entry or {}).get("endDate") or "").strip()[:10]
    return not end or end > (today or today_iso())


def has_planned_mark(entry: Optional[dict[str, Any]]) -> bool:
    return PLANNED_NOTE in str((entry or {}).get("note") or "").splitlines()


def plain_note(note: Any) -> str:
    """A note as a person reads it: without the engine's own line."""
    return "\n".join(line for line in str(note or "").splitlines() if line != PLANNED_NOTE).strip()


def marked_note(entry: dict[str, Any], today: Optional[str] = None) -> str:
    """The note to store: with :data:`PLANNED_NOTE` while the entry has an
    end date that is still ahead, without it otherwise."""
    note = plain_note(entry.get("note"))
    if entry.get("endDate") and is_current(entry, today):
        return (note + "\n" + PLANNED_NOTE).strip()
    return note


def awaiting_check(entry: Optional[dict[str, Any]], today: Optional[str] = None) -> bool:
    """A planned end that has come, whose value the nightly check has not
    yet taken out of the built-in fields."""
    return bool(entry) and has_planned_mark(entry) and not is_current(entry, today)


# --- comparing as a reader would -------------------------------------------------------
# A CRM text value does not read back byte-for-byte (root CLAUDE.md): an empty
# string reads back as null, whitespace and line endings are normalised. Every
# comparison between a built-in value and an entry goes through one of these
# keys, never a bare ``!=``.

def text_key(value: Any) -> str:
    """A text value as a reader sees it: no case, single spaces, no ends."""
    return " ".join(str(value or "").replace("\r", "\n").split()).casefold()


def email_key(value: Any) -> str:
    return str(value or "").strip().lower()


def phone_key(value: Any) -> str:
    """Two numbers are the same when their international digits are."""
    from core.phone import to_e164

    raw = str(value or "").strip()
    return _digits(to_e164(raw)) if raw else ""


def phone_value(value: Any) -> str:
    """A phone number as an entry stores it: international form where the
    number can be one, else as typed."""
    from core.phone import e164_or_none

    raw = str(value or "").strip()
    return e164_or_none(raw) or raw


def address_of(row: dict[str, Any], prefix: str) -> dict[str, str]:
    """The five parts of an address field, read from its sub-fields (the
    composite attribute itself reads back empty)."""
    return {p: str(row.get(prefix + p) or "").strip() for p in ADDRESS_PARTS}


def address_key(address: Optional[dict[str, Any]]) -> tuple[str, ...]:
    address = address or {}
    return tuple(text_key(address.get(p)) for p in ADDRESS_PARTS)


def address_empty(address: Optional[dict[str, Any]]) -> bool:
    return not any(address_key(address))


def address_line(address: Optional[dict[str, Any]]) -> str:
    address = address or {}
    return ", ".join(str(address[p]).strip() for p in ADDRESS_PARTS if str(address.get(p) or "").strip())


def value_key(kind: str, entry: dict[str, Any]) -> Any:
    """What makes two entries of one kind the same fact."""
    if kind == KIND_EMAIL:
        return email_key(entry.get("value"))
    if kind == KIND_PHONE:
        return phone_key(entry.get("value"))
    if kind == KIND_ADDRESS:
        return address_key(entry.get("address"))
    if kind == KIND_COMPANY:
        return entry.get("companyId") or ""
    return (entry.get("recordType") or "", entry.get("recordId") or "")


# --- an entry ----------------------------------------------------------------------------

def _entry(row: dict[str, Any]) -> dict[str, Any]:
    """One Contact Detail record as the engine hands it out."""
    record_type = record_id = record_name = ""
    for entity, (link, _contacts) in RECORD_LINKS.items():
        if row.get(link + "Id"):
            record_type, record_id, record_name = entity, row[link + "Id"], row.get(link + "Name") or ""
            break
    end = str(row.get("endDate") or "").strip()
    return {
        "id": row.get("id") or "",
        "contactId": row.get("contactId") or "",
        "contactName": row.get("contactName") or "",
        "kind": row.get("kind") or "",
        "value": str(row.get("value") or "").strip(),
        "address": address_of(row, _ENTRY_ADDRESS),
        "companyId": row.get("companyId") or "",
        "companyName": row.get("companyName") or "",
        "title": str(row.get("title") or "").strip(),
        "recordType": record_type, "recordId": record_id, "recordName": record_name,
        "label": str(row.get("label") or "").strip(),
        "primary": bool(row.get("isPrimary")),
        "startDate": str(row.get("startDate") or "").strip(),
        "endDate": end,
        "note": str(row.get("note") or "").strip(),
        "createdAt": str(row.get("createdAt") or ""),
        "current": is_current({"endDate": end}),
        # The end date of an entry that is still current: a planned end (CD13).
        "plannedEnd": end if end and is_current({"endDate": end}) else "",
    }


def describe(entry: Optional[dict[str, Any]]) -> Optional[str]:
    """An entry in words, for a History value and a report line."""
    if not entry:
        return None
    kind = entry.get("kind")
    if kind == KIND_ADDRESS:
        text = address_line(entry.get("address"))
    elif kind == KIND_COMPANY:
        text = entry.get("companyName") or entry.get("companyId") or ""
        if entry.get("title"):
            text += f", {entry['title']}"
    elif kind == KIND_RECORD:
        text = entry.get("recordName") or entry.get("recordId") or ""
    else:
        text = entry.get("value") or ""
    if entry.get("label"):
        text += f" ({entry['label']})"
    return text


def _state(entry: Optional[dict[str, Any]]) -> Optional[str]:
    """An entry and where it stands, for a History value."""
    if not entry:
        return None
    text = describe(entry) or ""
    if entry.get("endDate") and not is_current(entry):
        return f"{text}, ended {entry['endDate']}"
    text = f"{text}, primary" if entry.get("primary") else text
    return f"{text}, ends {entry['endDate']}" if entry.get("endDate") else text


def entry_name(kind: str, entry: dict[str, Any], contact_name: str = "") -> str:
    """The record's own Name in the CRM: readable, never used by the code."""
    text = describe({**entry, "kind": kind, "label": ""}) or ""
    who = f"{contact_name}: " if contact_name else ""
    return f"{who}{kind} — {text}"[:_NAME_MAX]


def entry_payload(contact_id: str, kind: str, entry: dict[str, Any], contact_name: str = "") -> dict[str, Any]:
    """The fields to send to create one entry. Empty values are left out."""
    payload: dict[str, Any] = {
        "name": entry_name(kind, entry, contact_name),
        "kind": kind,
        "contactId": contact_id,
        "isPrimary": bool(entry.get("primary")) and is_current(entry),
        "label": str(entry.get("label") or "")[:LABEL_MAX] or None,
        "startDate": entry.get("startDate") or None,
        "endDate": entry.get("endDate") or None,
        "note": entry.get("note") or None,
    }
    if kind == KIND_EMAIL:
        payload["value"] = email_key(entry.get("value"))[:VALUE_MAX]
    elif kind == KIND_PHONE:
        payload["value"] = phone_value(entry.get("value"))[:VALUE_MAX]
    elif kind == KIND_ADDRESS:
        for part in ADDRESS_PARTS:
            payload[_ENTRY_ADDRESS + part] = str((entry.get("address") or {}).get(part) or "").strip() or None
    elif kind == KIND_COMPANY:
        payload["companyId"] = entry.get("companyId")
        payload["title"] = str(entry.get("title") or "")[:TITLE_MAX] or None
    elif kind == KIND_RECORD:
        link = RECORD_LINKS[entry["recordType"]][0]
        payload[link + "Id"] = entry["recordId"]
    return {k: v for k, v in payload.items() if v is not None}


# --- read ----------------------------------------------------------------------------------

async def list_entries(system: Any, where: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every Contact Detail record matching ``where``, a page of at most 200
    at a time, oldest first so the pages are stable."""
    out: list[dict[str, Any]] = []
    offset = 0
    while offset < _LIST_CAP:
        page = await system.list(ENTITY, where=where, select=ENTRY_SELECT, max_size=PAGE,
                                 offset=offset, order_by="createdAt", order="asc")
        rows = page.get("list") or []
        out.extend(_entry(r) for r in rows)
        offset += len(rows)
        if len(rows) < PAGE:
            break
    return out


async def entries_for(system: Any, contact_ids: Any) -> dict[str, list[dict[str, Any]]]:
    """Every entry, current and ended, of each contact: one list read per
    batch of contacts, never one per contact."""
    ids = [c for c in dict.fromkeys(contact_ids) if c]
    out: dict[str, list[dict[str, Any]]] = {c: [] for c in ids}
    for n in range(0, len(ids), ID_BATCH):
        batch = ids[n:n + ID_BATCH]
        for entry in await list_entries(system, [{"type": "in", "attribute": "contactId", "value": batch}]):
            out.setdefault(entry["contactId"], []).append(entry)
    return out


async def company_entries(system: Any, company_id: str) -> list[dict[str, Any]]:
    """Every company entry, current and ended, that names one company (#136,
    task 8): the people of a company as the engine knows them. One list
    read per page of 200."""
    if not company_id:
        return []
    return await list_entries(system, [
        {"type": "equals", "attribute": "kind", "value": KIND_COMPANY},
        {"type": "equals", "attribute": "companyId", "value": company_id},
    ])


def successor(entries: list[dict[str, Any]], kind: str,
              today: Optional[str] = None) -> Optional[dict[str, Any]]:
    """The entry that becomes the primary when the planned end of the
    primary entry of ``kind`` arrives: the longest-held remaining current
    entry (the earliest start date; a start date that is not known counts as
    the earliest; then the oldest record). None when none remains.

    Drafted with ruling CD13 and not ruled. This function is the whole of
    that rule: the nightly check and :func:`primary_entry` both ask here."""
    current = [e for e in entries if e["kind"] == kind and is_current(e, today)]
    return min(current, key=lambda e: (e.get("startDate") or "", e.get("createdAt") or ""), default=None)


def primary_entry(entries: list[dict[str, Any]], kind: str) -> Optional[dict[str, Any]]:
    """The primary current entry of ``kind`` among a contact's entries, or
    None (#136, task 8). Where the primary entry's planned end has come and
    the nightly check has not yet run, the entry the check will make the
    primary (:func:`successor`), so nothing reads as blank for a day."""
    found = next((e for e in entries if e["kind"] == kind and e["current"] and e["primary"]), None)
    if found is None and any(e["kind"] == kind and e["primary"] and awaiting_check(e) for e in entries):
        return successor(entries, kind)
    return found


async def read_builtin(client: Any, contact_id: str) -> dict[str, Any]:
    """One contact's built-in values, by a single-record read. Raises what
    the client raises: a member who may not read the Contact stops here."""
    return await client.get(CONTACT, contact_id, select=BUILTIN_SELECT)


def builtin_emails(contact: dict[str, Any]) -> list[dict[str, Any]]:
    """The contact's built-in email addresses as entries, the primary marked."""
    rows = _rows(contact, EMAIL_DATA, EMAIL)
    primary = email_key(contact.get(EMAIL))
    if not rows and primary:
        rows = [{EMAIL: primary, "primary": True}]
    if rows and not primary:
        primary = email_key(next((r for r in rows if r.get("primary")), rows[0])[EMAIL])
    out, seen = [], set()
    for row in rows:
        key = email_key(row[EMAIL])
        if key in seen:
            continue
        seen.add(key)
        out.append({"kind": KIND_EMAIL, "value": key, "primary": key == primary, "label": "",
                    "optOut": bool(row.get("optOut")), "invalid": bool(row.get("invalid"))})
    return out


def builtin_phones(contact: dict[str, Any]) -> list[dict[str, Any]]:
    """The contact's built-in phone numbers as entries; a number's kind in the
    CRM is its label."""
    rows = _rows(contact, PHONE_DATA, PHONE)
    primary = phone_key(contact.get(PHONE))
    if not rows and primary:
        rows = [{PHONE: contact.get(PHONE), "primary": True}]
    if rows and not primary:
        primary = phone_key(next((r for r in rows if r.get("primary")), rows[0])[PHONE])
    out, seen = [], set()
    for row in rows:
        key = phone_key(row[PHONE])
        if not key or key in seen:
            continue
        seen.add(key)
        out.append({"kind": KIND_PHONE, "value": phone_value(row[PHONE]), "primary": key == primary,
                    "label": str(row.get("type") or "").strip()})
    return out


def builtin_address(contact: dict[str, Any]) -> list[dict[str, Any]]:
    """The contact's one built-in postal address as an entry, or nothing."""
    address = address_of(contact, _CONTACT_ADDRESS)
    if address_empty(address):
        return []
    return [{"kind": KIND_ADDRESS, "address": address, "primary": True, "label": ""}]


def builtin_companies(contact: dict[str, Any]) -> list[dict[str, Any]]:
    """The contact's built-in company links as entries: the title and the
    inactive mark from the link, the primary from the contact's own company."""
    ids = [c for c in (contact.get("accountsIds") or []) if c]
    primary = contact.get("accountId") or ""
    if primary and primary not in ids:
        ids.insert(0, primary)
    names = contact.get("accountsNames") if isinstance(contact.get("accountsNames"), dict) else {}
    columns = contact.get("accountsColumns") if isinstance(contact.get("accountsColumns"), dict) else {}
    out = []
    for company_id in dict.fromkeys(ids):
        column = columns.get(company_id) if isinstance(columns.get(company_id), dict) else {}
        inactive = bool(column.get("isInactive"))
        name = names.get(company_id) or (contact.get("accountName") if company_id == primary else "") or ""
        out.append({"kind": KIND_COMPANY, "companyId": company_id, "companyName": name,
                    "title": str(column.get("role") or "").strip(),
                    "primary": company_id == primary and not inactive, "inactive": inactive, "label": ""})
    return out


def builtin_entries(contact: dict[str, Any]) -> list[dict[str, Any]]:
    """Everything the built-in fields hold, as entries with no id and no
    dates: what the engine works from where there is no Contact Detail. A
    company link marked inactive is given as ended, its date not known."""
    out = []
    for item in builtin_emails(contact) + builtin_phones(contact) + builtin_address(contact):
        out.append({**_entry({}), **item, "contactId": contact.get("id") or "", "current": True})
    for item in builtin_companies(contact):
        inactive = item.pop("inactive")
        out.append({**_entry({}), **item, "contactId": contact.get("id") or "", "current": not inactive,
                    "note": END_UNKNOWN_NOTE if inactive else ""})
    return out


async def read(client: Any, system: Any, contact_id: str, settings: Any = None) -> dict[str, Any]:
    """One contact's details. The member's own read of the Contact comes
    first and is the gate. ``source`` says where the entries came from:
    ``"entries"`` (Contact Detail, with dates and ended entries) or
    ``"builtin"`` (the built-in fields alone)."""
    contact = await read_builtin(client, contact_id)
    if await active(system, settings):
        entries = (await entries_for(system, [contact_id])).get(contact_id, [])
        return {"source": "entries", "contact": contact, "entries": entries}
    return {"source": "builtin", "contact": contact, "entries": builtin_entries(contact)}


# --- the shared lookup (CD4) -----------------------------------------------------------

def _rank(entry: dict[str, Any]) -> tuple:
    """Current before ended; among current the primary, then the oldest;
    among ended the most recently ended."""
    if entry["current"]:
        return (0, 0 if entry["primary"] else 1, entry["startDate"] or "", entry["createdAt"])
    return (1, tuple(-ord(c) for c in entry["endDate"]), entry["createdAt"])


async def lookup(system: Any, *, email: Any = None, phone: Any = None,
                 settings: Any = None) -> list[dict[str, Any]]:
    """The entries that hold an email or a phone, best first: a contact for
    whom the value is current wins over one for whom it is ended, and among
    ended holders the most recently ended wins. Empty where the engine is not
    active or nobody holds the value. One contact appears once."""
    kind, value = (KIND_EMAIL, email_key(email)) if email else (KIND_PHONE, phone_value(phone))
    if not value or not await active(system, settings):
        return []
    found = await list_entries(system, [
        {"type": "equals", "attribute": "kind", "value": kind},
        {"type": "equals", "attribute": "value", "value": value},
    ])
    out, seen = [], set()
    for entry in sorted(found, key=_rank):
        if entry["contactId"] and entry["contactId"] not in seen:
            seen.add(entry["contactId"])
            out.append(entry)
    return out


async def find_contact(client: Any, system: Any, *, email: Any = None, phone: Any = None,
                       select: str = "id", settings: Any = None) -> Optional[dict[str, Any]]:
    """The contact an email or a phone identifies, read with ``client``.

    Contact Detail is asked first (current before ended, CD4). A holder that
    is gone (404: deleted) is passed over, never an error. Where no entry
    holds the value, or the engine is not active, the built-in fields are
    asked, as every lookup did before: a value the nightly check has not yet
    adopted is still found."""
    from core.espo import EspoError, is_not_found

    for entry in await lookup(system, email=email, phone=phone, settings=settings):
        try:
            contact = await client.get(CONTACT, entry["contactId"], select=select)
        except EspoError as exc:
            if is_not_found(exc):
                continue
            raise
        if contact and not contact.get("deleted"):
            return contact
    attribute, value = (EMAIL, str(email).strip()) if email else (PHONE, str(phone or "").strip())
    if not value:
        return None
    return await client.find_one(CONTACT, attribute, value, select=select)


# --- the lookup as every other place calls it (#136, task 6) ----------------------------
# A public form, an event registration, an import, a text message reply: each
# finds a person by an address or a number through one of the three functions
# below, never through a ``find_one`` of its own (``tests/test_contact_lookups.py``
# fails on a new one). Each is best-effort: with the switch off it is exactly
# the read the place made before, and a lookup that fails falls back to that
# read, logged, so a submission is never lost to it.

#: Values per ``in`` filter on ``value``. An address is longer than an id.
VALUE_BATCH = 40


async def find_person(client: Any, *, email: Any = None, phone: Any = None, select: str = "id",
                      system: Any = None, settings: Any = None) -> Optional[dict[str, Any]]:
    """The contact an email or a phone identifies, or None.

    **Switch off:** ``client.find_one("Contact", …)`` with the value exactly
    as given, and nothing else: what every caller did before.

    **Switch on:** :func:`find_contact` (Contact Detail first, current before
    ended, then the built-in fields), read with ``client``, the entries under
    ``system`` (the organisation-wide key's client when none is given). Any
    failure there is logged and the plain read is made instead; what the
    plain read raises is raised, as before."""
    attribute, value = (EMAIL, email) if email is not None else (PHONE, phone)
    if value and on(settings):
        try:
            if system is None:
                system = system_client(settings)
            if system is not None:
                return await find_contact(client, system, email=email, phone=phone,
                                          select=select, settings=settings)
        except Exception as exc:  # noqa: BLE001 — the plain lookup still runs
            log.warning("contact details: lookup by %s failed (%s); looking up as before",
                        attribute, exc)
    return await client.find_one(CONTACT, attribute, value, select=select)


async def lookup_many(system: Any, *, emails: Any = (), phones: Any = (),
                      settings: Any = None) -> dict[str, list[dict[str, Any]]]:
    """:func:`lookup` for many values of one kind in a few list reads: each
    value (an address in lower case, a number in international form) with the
    entries that hold it, best first, one entry per contact. A value nobody
    holds is absent. Empty where the engine is not active."""
    if emails:
        kind, values = KIND_EMAIL, [email_key(v) for v in emails]
    else:
        kind, values = KIND_PHONE, [phone_value(v) for v in phones]
    values = [v for v in dict.fromkeys(values) if v]
    if not values or not await active(system, settings):
        return {}
    found: dict[str, list[dict[str, Any]]] = {}
    for n in range(0, len(values), VALUE_BATCH):
        for entry in await list_entries(system, [
            {"type": "equals", "attribute": "kind", "value": kind},
            {"type": "in", "attribute": "value", "value": values[n:n + VALUE_BATCH]},
        ]):
            key = email_key(entry["value"]) if kind == KIND_EMAIL else phone_value(entry["value"])
            found.setdefault(key, []).append(entry)
    out: dict[str, list[dict[str, Any]]] = {}
    for key, entries in found.items():
        seen: set[str] = set()
        for entry in sorted(entries, key=_rank):
            if entry["contactId"] and entry["contactId"] not in seen:
                seen.add(entry["contactId"])
                out.setdefault(key, []).append(entry)
    return out


async def find_people(client: Any, *, emails: Any = (), phones: Any = (), select: str = "id,name",
                      system: Any = None, settings: Any = None) -> dict[str, dict[str, Any]]:
    """Many addresses (or numbers) to the contact each identifies, from
    Contact Detail alone: ``{value: contact}``, the value keyed as
    :func:`lookup_many` keys it, the contact read with ``client`` (a list
    read by id, 200 a page at most; a deleted contact is not returned, so
    the next holder is taken).

    Best-effort and additive: ``{}`` with the switch off, where the engine is
    not active, and on any failure (logged). The caller keeps the read it
    made before for the values this does not return."""
    if not on(settings):
        return {}
    try:
        if system is None:
            system = system_client(settings)
        if system is None:
            return {}
        held = await lookup_many(system, emails=emails, phones=phones, settings=settings)
        ids = list(dict.fromkeys(e["contactId"] for entries in held.values() for e in entries))
        contacts: dict[str, dict[str, Any]] = {}
        fields = ",".join(dict.fromkeys(["id", *[s for s in select.split(",") if s]]))
        for n in range(0, len(ids), ID_BATCH):
            page = await client.list(CONTACT, select=fields, max_size=PAGE,
                                     where=[{"type": "in", "attribute": "id", "value": ids[n:n + ID_BATCH]}])
            for row in page.get("list") or []:
                if row.get("id") and not row.get("deleted"):
                    contacts[row["id"]] = row
        out: dict[str, dict[str, Any]] = {}
        for value, entries in held.items():
            best = next((contacts[e["contactId"]] for e in entries if e["contactId"] in contacts), None)
            if best is not None:
                out[value] = best
        return out
    except Exception as exc:  # noqa: BLE001 — the caller's own read still runs
        log.warning("contact details: lookup of %s values failed (%s); looking up as before",
                    len(list(emails or phones)), exc)
        return {}


async def holders(client: Any, *, email: Any = None, phone: Any = None, select: str = "id",
                  system: Any = None, settings: Any = None) -> list[dict[str, Any]]:
    """Every contact a value speaks for (CD4): each contact for whom it is
    current; where it is current for nobody, the one contact for whom it
    ended most recently. From Contact Detail alone, each contact read with
    ``client``; a contact that is gone is passed over. Best-effort: ``[]``
    with the switch off, where the engine is not active, and on any failure
    (logged). For a place that acts on everyone holding a value, as a STOP
    reply to a text message does."""
    if not on(settings):
        return []
    try:
        if system is None:
            system = system_client(settings)
        if system is None:
            return []
        entries = await lookup(system, email=email, phone=phone, settings=settings)
        current = [e for e in entries if e["current"]]
        out: list[dict[str, Any]] = []
        for entry in current or entries:
            try:
                contact = await client.get(CONTACT, entry["contactId"], select=select)
            except Exception as exc:  # noqa: BLE001 — gone or unreadable: passed over
                log.debug("contact details: holder %s not read: %s", entry["contactId"], exc)
                continue
            if contact and not contact.get("deleted"):
                out.append(contact)
                if not current:        # ended for everyone: the latest readable holder alone
                    break
        return out
    except Exception as exc:  # noqa: BLE001 — the caller's own read still runs
        log.warning("contact details: holders of a value not read (%s); looking up as before", exc)
        return []


# --- a record's contacts (CD10, CD11) ---------------------------------------------------

def _record_where(entity: str, record_id: Any) -> list[dict[str, Any]]:
    link = RECORD_LINKS[entity][0]
    by_record = ({"type": "in", "attribute": link + "Id", "value": list(record_id)}
                 if isinstance(record_id, (list, tuple, set)) else
                 {"type": "equals", "attribute": link + "Id", "value": record_id})
    return [{"type": "equals", "attribute": "kind", "value": KIND_RECORD}, by_record]


def standing(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Where a contact stands on a record, from its entries there: active
    with a current entry or with no entry at all (not yet adopted by the
    check), former with ended entries only."""
    current = [e for e in entries if e["current"]]
    if current or not entries:
        first = min(current, key=lambda e: e["startDate"] or "") if current else None
        # A planned end (CD13): still active, and the day they stop being so.
        planned = ("" if not current or any(not e["endDate"] for e in current)
                   else max(e["endDate"] for e in current))
        return {"active": True, "startDate": first["startDate"] if first else "", "endDate": "",
                "entryId": first["id"] if first else "", "plannedEnd": planned}
    last = max(entries, key=lambda e: e["endDate"])
    return {"active": False, "startDate": last["startDate"], "endDate": last["endDate"],
            "entryId": last["id"], "plannedEnd": ""}


async def record_contacts(client: Any, system: Any, entity: str, record_id: str, *,
                          include_former: bool = False, select: str = "name,emailAddress",
                          settings: Any = None) -> list[dict[str, Any]]:
    """The contacts of a partner, funder or client engagement, read with
    ``client`` from the record's own link (the link is never removed, so a
    former contact is still on it). Each row gains ``active``, ``startDate``
    and ``endDate``. Former contacts are returned only when asked for. Where
    the engine is not active every linked contact is active, as before."""
    link = RECORD_LINKS[entity][1]
    page = await client.list_related(entity, record_id, link, select=select, max_size=PAGE)
    rows = [dict(r) for r in page.get("list") or []]
    by_contact: dict[str, list[dict[str, Any]]] = {}
    if rows and await active(system, settings):
        for entry in await list_entries(system, _record_where(entity, record_id)):
            by_contact.setdefault(entry["contactId"], []).append(entry)
    out = []
    for row in rows:
        row.update(standing(by_contact.get(row.get("id"), [])))
        if row["active"] or include_former:
            out.append(row)
    return sorted(out, key=lambda r: not r["active"])


async def end_on_record(system: Any, entity: str, record_id: str, contact_id: str, *,
                        contact_name: str = "", record_name: str = "", today: Optional[str] = None,
                        settings: Any = None, end_date: Optional[str] = None,
                        member_dates: bool = False, cancel_planned: bool = False) -> dict[str, Any]:
    """*End on this record*: the contact becomes a former contact. Nobody is
    unlinked. A contact with no entry yet gets one, already ended, so the
    record remembers them. Returns the History values.

    ``end_date`` is the day it ended, today when not given (``today`` is the
    older name of the same argument). ``member_dates`` says a member gave it
    (CD12): it is then checked against the start date of the contact's
    current entry on the record, and recorded.

    **A planned end** (CD13): an end date after today is accepted. The
    person stays an active contact until that day and is a former contact
    from that day on; nothing else has to happen on the day, because the
    link is never removed and only the entry says who is former. Ending
    again a contact whose end is still ahead changes the day;
    ``cancel_planned`` removes it, and the person stays an active contact."""
    await _require(system, settings)
    if member_dates and end_date:
        _, end_date = _check_end_date(None, end_date)   # before anything is read
    today = end_date or today or today_iso()
    entries = [e for e in await list_entries(system, _record_where(entity, record_id))
               if e["contactId"] == contact_id]
    current = [e for e in entries if e["current"]]
    if entries and not current:
        raise ContactDetailError("This person is already a former contact of this record.")
    was = max((e["plannedEnd"] for e in current), default="")
    if cancel_planned and was:      # with no planned end there is none to remove: an End as before
        for entry in current:
            if entry["plannedEnd"]:
                await system.update(ENTITY, entry["id"], {"endDate": None,
                                                          "note": plain_note(entry["note"]) or None})
        fields = {RECORD_FIELD: {"from": f"Active until {was}", "to": "Active"},
                  END_FIELD: {"from": was, "to": None}}
        return {"fields": fields, "endDate": "", "planned": "removed"}
    if member_dates and end_date:
        for entry in current:
            _check_end_date(entry["startDate"], end_date)
    planned = is_current({"endDate": today})
    for entry in current:
        ended = {**entry, "endDate": today}
        payload: dict[str, Any] = {"endDate": today}
        if not planned:
            payload["isPrimary"] = False
        if marked_note(ended) != entry["note"]:
            payload["note"] = marked_note(ended) or None
        await system.update(ENTITY, entry["id"], payload)
    if not entries:
        fresh = {"recordType": entity, "recordId": record_id, "recordName": record_name, "endDate": today}
        fresh["note"] = marked_note(fresh)
        await system.create(ENTITY, entry_payload(contact_id, KIND_RECORD, fresh, contact_name))
    before = f"Active until {was}" if was else "Active"
    fields = {RECORD_FIELD: {"from": before,
                             "to": f"Active until {today}" if planned else f"Former, ended {today}"}}
    if member_dates and end_date:
        _date_history(fields, END_FIELD, was or None, today)
    return {"fields": fields, "endDate": today, "planned": "set" if planned else ""}


async def start_on_record(system: Any, entity: str, record_id: str, contact_id: str, *,
                          contact_name: str = "", record_name: str = "", today: Optional[str] = None,
                          settings: Any = None, start_date: Optional[str] = None,
                          member_dates: bool = False) -> dict[str, Any]:
    """A contact added to a record, or a former contact made active again:
    a new entry starts today. The caller writes the record's own link.

    ``start_date`` is the day it started, today when not given (``today`` is
    the older name of the same argument). ``member_dates`` says a member gave
    it (CD12): it is then checked (a complete date, not after today, and not
    before the day the contact last ended on this record), and recorded."""
    await _require(system, settings)
    if member_dates and start_date:
        start_date, _ = _check_dates(start_date, None)       # before anything is read
    today = start_date or today or today_iso()
    entries = [e for e in await list_entries(system, _record_where(entity, record_id))
               if e["contactId"] == contact_id]
    if any(e["current"] for e in entries):
        raise ContactDetailError("This person is already an active contact of this record.")
    if member_dates and start_date:
        last_end = max((e["endDate"] for e in entries), default="")
        if last_end and start_date < last_end:
            raise ContactDetailDateError(START_BEFORE_LAST_END, "startDate")
    await system.create(ENTITY, entry_payload(contact_id, KIND_RECORD, {
        "recordType": entity, "recordId": record_id, "recordName": record_name, "startDate": today,
    }, contact_name))
    fields: dict[str, Any] = {RECORD_FIELD: {"from": "Former" if entries else None,
                                             "to": f"Active, started {today}"}}
    if member_dates and start_date:
        _date_history(fields, START_FIELD, None, today)
    return {"fields": fields, "startDate": today}


# --- a record's contacts, for the readers of task 5 (#136) --------------------------------
# Added for the Contacts tab and the places that write to a record's contacts
# (the composer's list, session invitations, surveys). Nothing above changed
# its behaviour: these are new functions.

#: The History tab's name for a contact's place on a record.
RECORD_FIELD = "Contact on this record"
#: Making a former contact active again with a start date before the day
#: they last ended on the record is refused (the two entries would overlap).
START_BEFORE_LAST_END = "The start date cannot be before the day this person last ended on this record."


async def record_standings(system: Any, entity: str, record_id: str, *,
                           settings: Any = None) -> Optional[dict[str, dict[str, Any]]]:
    """Where each contact stands on one record, from its entries alone:
    ``{contact id: standing}`` (see :func:`standing`). None where the engine
    is not active. A contact with no entry is absent, and is active."""
    if not await active(system, settings):
        return None
    by_contact: dict[str, list[dict[str, Any]]] = {}
    for entry in await list_entries(system, _record_where(entity, record_id)):
        by_contact.setdefault(entry["contactId"], []).append(entry)
    return {contact_id: standing(entries) for contact_id, entries in by_contact.items()}


async def former_on_record(entity: str, record_id: str, *, system: Any = None,
                           settings: Any = None) -> set[str]:
    """The ids of a record's former contacts (CD10): the people nothing is
    sent to on this record's account. Best-effort, for a place that already
    holds the contacts and only needs to leave the former ones out: an empty
    set with the switch off, where the engine is not active, and on any
    failure (logged), so the place then does exactly what it did before."""
    if not record_id or not on(settings):
        return set()
    try:
        if system is None:
            system = system_client(settings)
        standings = await record_standings(system, entity, record_id, settings=settings)
    except Exception as exc:  # noqa: BLE001 — the caller carries on as before
        log.warning("contact details: former contacts of %s/%s not read (%s); treating every "
                    "contact as active", entity, record_id, exc)
        return set()
    return {cid for cid, where in (standings or {}).items() if not where["active"]}


async def contact_records(system: Any, contact_id: str, *, settings: Any = None) -> list[dict[str, Any]]:
    """The records on which one contact is an ACTIVE contact, from the
    contact's own record-contact entries: ``[{"recordType", "recordId",
    "recordName", "startDate", "entryId"}]``. Empty where the engine is not
    active. A contact linked to a record with no entry yet (not adopted by
    the nightly check) is not listed."""
    if not await active(system, settings):
        return []
    found = await list_entries(system, [
        {"type": "equals", "attribute": "kind", "value": KIND_RECORD},
        {"type": "equals", "attribute": "contactId", "value": contact_id},
    ])
    by_record: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for entry in found:
        if entry["recordType"] and entry["recordId"]:
            by_record.setdefault((entry["recordType"], entry["recordId"]), []).append(entry)
    out = []
    for (record_type, record_id), entries in by_record.items():
        where = standing(entries)
        if where["active"]:
            out.append({"recordType": record_type, "recordId": record_id,
                        "recordName": entries[-1]["recordName"], "startDate": where["startDate"],
                        "entryId": where["entryId"]})
    return out


# --- the copy to the built-in fields ----------------------------------------------------

async def phone_types(client: Any) -> list[str]:
    """The kinds of phone number this CRM knows (a phone entry's label is
    copied to the built-in kind only when it is one of them)."""
    try:
        meta = await client.metadata(f"entityDefs.{CONTACT}.fields.{PHONE}")
        options = (meta or {}).get("typeList")
        return [str(o) for o in options] if isinstance(options, list) else []
    except Exception as exc:  # noqa: BLE001 — a label is never worth a failed save
        log.debug("contact details: phone kinds unreadable: %s", exc)
        return []


def builtin_payload(kind: str, contact: dict[str, Any], entries: list[dict[str, Any]], *,
                    phone_kinds: Optional[list[str]] = None,
                    default_phone_kind: str = _DEFAULT_PHONE_TYPE,
                    today: Optional[str] = None) -> dict[str, Any]:
    """The Contact fields to send so the built-in fields hold exactly the
    current entries of ``kind`` (``entries`` is every entry of that kind as
    it will stand after the action).

    - **Email, Phone:** the full list, so nothing the action did not end is
      discarded; a value the contact already holds keeps its opt-out and
      invalid marks.
    - **Postal address:** the primary current address, or blank.
    - **Company:** every company stays linked; a company with no current
      entry is marked inactive; the primary current company is the contact's
      built-in company.
    """
    current = [e for e in entries if is_current(e, today)]
    primary = next((e for e in current if e.get("primary")), None)
    if kind == KIND_EMAIL:
        kept = {email_key(r[EMAIL]): r for r in _rows(contact, EMAIL_DATA, EMAIL)}
        rows = []
        for e in current:
            key = email_key(e["value"])
            row = dict(kept.get(key) or {EMAIL: key, "lower": key, "optOut": False, "invalid": False})
            row["primary"] = e is primary
            rows.append(row)
        return {EMAIL: email_key(primary["value"]) if primary else None, EMAIL_DATA: rows}
    if kind == KIND_PHONE:
        kept = {phone_key(r[PHONE]): r for r in _rows(contact, PHONE_DATA, PHONE)}
        rows = []
        for e in current:
            row = dict(kept.get(phone_key(e["value"]))
                       or {PHONE: phone_value(e["value"]), "type": default_phone_kind,
                           "optOut": False, "invalid": False})
            row[PHONE] = phone_value(e["value"])
            if e.get("label") and e["label"] in (phone_kinds or []):
                row["type"] = e["label"]
            row["primary"] = e is primary
            rows.append(row)
        return {PHONE: phone_value(primary["value"]) if primary else None, PHONE_DATA: rows}
    if kind == KIND_ADDRESS:
        address = (primary or {}).get("address") or {}
        return {_CONTACT_ADDRESS + p: str(address.get(p) or "").strip() or None for p in ADDRESS_PARTS}
    if kind == KIND_COMPANY:
        linked = [c for c in (contact.get("accountsIds") or []) if c]
        ids = list(dict.fromkeys(linked + [e["companyId"] for e in entries if e.get("companyId")]))
        old = contact.get("accountsColumns") if isinstance(contact.get("accountsColumns"), dict) else {}
        columns: dict[str, dict[str, Any]] = {}
        for company_id in ids:
            mine = [e for e in entries if e.get("companyId") == company_id]
            live = [e for e in mine if is_current(e, today)]
            before = old.get(company_id) if isinstance(old.get(company_id), dict) else {}
            if not mine:        # a link the entries say nothing about is left as it is
                columns[company_id] = {"role": before.get("role"), "isInactive": bool(before.get("isInactive"))}
                continue
            title = (live[0] if live else max(mine, key=lambda e: e.get("endDate") or "")).get("title") or None
            columns[company_id] = {"role": title, "isInactive": not live}
        return {"accountId": primary["companyId"] if primary else None,
                "accountsIds": ids, "accountsColumns": columns}
    return {}


def _builtin_differs(kind: str, contact: dict[str, Any], payload: dict[str, Any]) -> bool:
    """Whether the Contact write is needed: the built-in fields, compared as
    a reader would, do not already say what the payload says."""
    if kind == KIND_EMAIL:
        have = [(e["value"], e["primary"]) for e in builtin_emails(contact)]
        want = [(email_key(r[EMAIL]), bool(r.get("primary"))) for r in payload[EMAIL_DATA]]
        return sorted(have) != sorted(want)
    if kind == KIND_PHONE:
        have = [(phone_key(e["value"]), e["primary"], e["label"]) for e in builtin_phones(contact)]
        want = [(phone_key(r[PHONE]), bool(r.get("primary")), str(r.get("type") or ""))
                for r in payload[PHONE_DATA]]
        return sorted(have) != sorted(want)
    if kind == KIND_ADDRESS:
        want = {p: payload.get(_CONTACT_ADDRESS + p) for p in ADDRESS_PARTS}
        return address_key(address_of(contact, _CONTACT_ADDRESS)) != address_key(want)
    if kind == KIND_COMPANY:
        have = {c["companyId"]: (text_key(c["title"]), c["inactive"]) for c in builtin_companies(contact)}
        want = {cid: (text_key(col.get("role")), bool(col.get("isInactive")))
                for cid, col in payload["accountsColumns"].items()}
        return have != want or (contact.get("accountId") or None) != payload["accountId"]
    return False


# --- the actions (CD7) -------------------------------------------------------------------

async def _require(system: Any, settings: Any = None) -> None:
    if system is None or not on(settings):
        raise ContactDetailsUnavailable("Contact details with a history are not switched on here.")
    if not await available(system):
        raise ContactDetailsUnavailable(
            "This chapter's CRM does not have the Contact Detail record type yet, "
            "so a history of contact details cannot be kept.")


def _clean(kind: str, *, value: Any = None, address: Any = None, company_id: Any = None,
           company_name: Any = None, title: Any = None, label: Any = None, note: Any = None) -> dict[str, Any]:
    """What a member entered for one entry, checked, in words where refused."""
    out: dict[str, Any] = {"kind": kind, "label": str(label or "").strip(), "note": str(note or "").strip()}
    if len(out["label"]) > LABEL_MAX:
        raise ContactDetailError(f"A label can be at most {LABEL_MAX} characters.")
    if kind == KIND_EMAIL:
        out["value"] = email_key(value)
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", out["value"]):
            raise ContactDetailError("Enter a complete email address, such as name@example.com.")
    elif kind == KIND_PHONE:
        out["value"] = phone_value(value)
        from core.phone import e164_or_none

        if not e164_or_none(str(value or "")):
            raise ContactDetailError("Enter a phone number with 10 to 15 digits.")
    elif kind == KIND_ADDRESS:
        out["address"] = {p: str((address or {}).get(p) or "").strip() for p in ADDRESS_PARTS}
        if address_empty(out["address"]):
            raise ContactDetailError("Enter at least one line of the postal address.")
    elif kind == KIND_COMPANY:
        out["companyId"] = str(company_id or "").strip()
        out["companyName"] = str(company_name or "").strip()
        out["title"] = str(title or "").strip()
        out["label"] = ""          # a company has no label; the title serves
        if not out["companyId"]:
            raise ContactDetailError("Choose a company.")
        if len(out["title"]) > TITLE_MAX:
            raise ContactDetailError(f"A title can be at most {TITLE_MAX} characters.")
    else:
        raise ContactDetailError("A contact's place on a record is changed on the record's Contacts tab.")
    return out


def _of_kind(entries: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [dict(e) for e in entries if e["kind"] == kind]


def _find(entries: list[dict[str, Any]], entry_id: str) -> dict[str, Any]:
    entry = next((e for e in entries if e["id"] == entry_id), None)
    if entry is None or entry["kind"] == KIND_RECORD:
        raise ContactDetailError("That entry is no longer there. Reload the contact and try again.")
    return entry


def _only_primary(entries: list[dict[str, Any]], chosen: Optional[dict[str, Any]]) -> None:
    """Exactly one primary among the current entries: ``chosen`` when given
    and current, else the one already marked, else the oldest current."""
    current = [e for e in entries if is_current(e)]
    if chosen is None or not is_current(chosen):
        chosen = next((e for e in current if e.get("primary")), current[0] if current else None)
    for e in entries:
        e["primary"] = e is chosen


async def _commit(client: Any, system: Any, contact: dict[str, Any], kind: str,
                  before: list[dict[str, Any]], after: list[dict[str, Any]],
                  removed: Optional[dict[str, Any]] = None,
                  drop_company: str = "") -> dict[str, Any]:
    """Write one action: the Contact's built-in fields first, as the member
    (a refusal there stops everything, so the member's access to the Contact
    is the gate), then Contact Detail under the organisation-wide key.

    A Contact Detail write that fails after the Contact was written does not
    fail the action: the built-in fields hold the current values, the
    nightly check adopts the difference, and ``warning`` says so."""
    contact_id = contact["id"]
    payload = builtin_payload(kind, contact, after, phone_kinds=await phone_types(client),
                              default_phone_kind=await _default_phone_type(client))
    if drop_company:       # Remove of a company no other entry names: the link goes too
        payload["accountsIds"] = [c for c in payload["accountsIds"] if c != drop_company]
        payload["accountsColumns"].pop(drop_company, None)
    wrote_builtin = False
    if _builtin_differs(kind, contact, payload):
        await client.update(CONTACT, contact_id, payload)
        wrote_builtin = True
    by_id = {e["id"]: e for e in before if e.get("id")}
    for entry in after:        # the engine's own line follows the end date (CD13)
        entry["note"] = marked_note(entry)
    warning = None
    try:
        if removed is not None:
            await system.delete(ENTITY, removed["id"])
        for entry in after:
            old = by_id.get(entry.get("id") or "")
            if old is None:
                created = await system.create(
                    ENTITY, entry_payload(contact_id, kind, entry, contact.get("name") or ""))
                entry["id"] = (created or {}).get("id") or ""
                continue
            change = _entry_change(kind, old, entry, contact.get("name") or "")
            if change:
                await system.update(ENTITY, entry["id"], change)
    except Exception as exc:  # noqa: BLE001 — the built-in fields are written; the check heals
        log.warning("contact details: %s of %s written to the Contact but not to %s (%s); "
                    "the nightly check adopts it", kind, contact_id, ENTITY, exc)
        warning = ("The change is saved on the contact, but its history could not be written. "
                   "The nightly check of contact details will put it right.")
    return {"contactId": contact_id, "kind": kind, "builtin": wrote_builtin,
            "entries": after, "warning": warning}


def _entry_change(kind: str, old: dict[str, Any], new: dict[str, Any], contact_name: str) -> dict[str, Any]:
    """The Contact Detail fields that differ between two states of an entry,
    compared as a reader would."""
    change: dict[str, Any] = {}
    if value_key(kind, old) != value_key(kind, new) or (
            kind == KIND_COMPANY and text_key(old.get("title")) != text_key(new.get("title"))):
        fresh = entry_payload(old.get("contactId") or "", kind, new, contact_name)
        for key in ("name", "value", "companyId", "title", *(_ENTRY_ADDRESS + p for p in ADDRESS_PARTS)):
            if key in fresh:
                change[key] = fresh[key]
            elif key == "title" or key.startswith(_ENTRY_ADDRESS):
                change[key] = None
    for key, attr in (("label", "label"), ("note", "note"), ("startDate", "startDate"), ("endDate", "endDate")):
        if text_key(old.get(key)) != text_key(new.get(key)):
            change[attr] = new.get(key) or None
    if bool(old.get("primary")) != bool(new.get("primary")):
        change["isPrimary"] = bool(new.get("primary"))
    return change


async def _load(client: Any, system: Any, contact_id: str, settings: Any) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    await _require(system, settings)
    contact = await read_builtin(client, contact_id)      # the member's read: the gate
    entries = (await entries_for(system, [contact_id])).get(contact_id, [])
    return contact, entries


def _history(kind: str, old: Optional[dict[str, Any]], new: Optional[dict[str, Any]],
             before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[str, Any]:
    """The old and new values of one action, for ``CActionLog.details["fields"]``."""
    fields: dict[str, dict[str, Any]] = {}
    if _state(old) != _state(new):
        fields[kind] = {"from": _state(old), "to": _state(new)}
    was = next((e for e in before if e.get("primary") and is_current(e)), None)
    now = next((e for e in after if e.get("primary") and is_current(e)), None)
    if describe(was) != describe(now):
        fields[f"Primary {kind.lower()}"] = {"from": describe(was), "to": describe(now)}
    return fields


def _no_duplicate(kind: str, entries: list[dict[str, Any]], new: dict[str, Any], *, but: str = "") -> None:
    key = value_key(kind, new)
    if any(is_current(e) and e["id"] != but and value_key(kind, e) == key for e in entries):
        raise ContactDetailError(f"This contact already has that {kind.lower()} as a current entry.")


# --- the dates a member sets (ruling CD12) ----------------------------------------------
# Each action's pop-up shows its date, set to today, and the member may change
# it. A date a member gave is checked here and nowhere else, and only when the
# caller says a member gave it (``member_dates``) or uses an argument that did
# not exist before CD12: every earlier caller (the null-fill of the public
# forms, the nightly check) runs none of this.

#: ``correct(start_date=…, end_date=…)``: leave the date as it is.
UNCHANGED: Any = object()
DATE_UNKNOWN = "Not known"
START_FIELD = "Start date"
END_FIELD = "End date"
DATE_INCOMPLETE = "Enter a complete date, such as 12/09/2026."
END_BEFORE_START = "The end date cannot be before the start date."
START_AFTER_TODAY = "The start date cannot be after today."
END_AFTER_TODAY = "The end date cannot be after today."
#: Correct on an entry that is still current, a planned end included (CD13).
STILL_CURRENT = "This entry is still current. Use End to give it an end date."
STILL_CURRENT_PLANNED = "This entry is still current. Use End to change or remove its planned end date."


class ContactDetailDateError(ContactDetailError):
    """A date a member gave is refused. ``field`` says which one
    (``"startDate"`` or ``"endDate"``), so a form can show the words under
    that field (UI-28)."""

    def __init__(self, message: str, field: str) -> None:
        super().__init__(message)
        self.field = field


def _date(value: Any, field: str) -> str:
    """A date as the CRM stores it (``YYYY-MM-DD``), or "" for none."""
    from datetime import date

    text = str(value or "").strip()
    if not text:
        return ""
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        raise ContactDetailDateError(DATE_INCOMPLETE, field) from None


def _not_after_today(start: str, end: str) -> None:
    """Drafted with CD12 and not yet ruled: a date after today is refused,
    as for the application's other dates of record. This function and its
    one call in :func:`_check_dates` are the whole of that rule."""
    today = today_iso()
    if start and start > today:
        raise ContactDetailDateError(START_AFTER_TODAY, "startDate")
    if end and end > today:
        raise ContactDetailDateError(END_AFTER_TODAY, "endDate")


def _check_order(start: Any, end: Any) -> tuple[str, str]:
    """Each a complete date or none, and the end never before the start."""
    start, end = _date(start, "startDate"), _date(end, "endDate")
    if start and end and end < start:
        raise ContactDetailDateError(END_BEFORE_START, "endDate")
    return start, end


def _check_dates(start: Any, end: Any) -> tuple[str, str]:
    """The start and end dates of one entry, as a member gave them: each a
    complete date or none, and the end never before the start (CD12). Used
    by Add, Replace, Correct and *Make active again*: there a date after
    today is refused (drafted with CD12 and CD13, not ruled)."""
    start, end = _check_order(start, end)
    _not_after_today(start, end)        # drafted, not ruled: the one line to remove
    return start, end


def _check_end_date(start: Any, end: Any) -> tuple[str, str]:
    """The end date a member gave on **End** (ruling CD13): a complete date,
    never before the entry's start date, and it may be after today (a
    planned end). ``start`` is the entry's own stored start date."""
    return _check_order(start, end)


def check_end_date(start: Any, end: Any) -> tuple[str, str]:
    """:func:`_check_end_date`, for a caller that must refuse an End's date
    before it writes anything else. Raises :class:`ContactDetailDateError`."""
    return _check_end_date(start, end)


def check_dates(start: Any, end: Any) -> tuple[str, str]:
    """The engine's own checks of a start and an end date a member gave
    (:func:`_check_dates`), for a caller that must refuse a date before it
    writes anything else. Raises :class:`ContactDetailDateError`."""
    return _check_dates(start, end)


def _date_history(fields: dict[str, Any], name: str, was: Any, now: Any) -> None:
    """A date a member set or changed, for the History tab."""
    if (was or "") != (now or ""):
        fields[name] = {"from": was or None, "to": now or DATE_UNKNOWN}


async def add(client: Any, system: Any, contact_id: str, kind: str, *, primary: bool = False,
              start_date: Optional[str] = None, settings: Any = None, member_dates: bool = False,
              **entered: Any) -> dict[str, Any]:
    """**Add**: a new current entry, starting today (or ``start_date``). The
    first entry of its kind is the primary. ``member_dates`` says a member
    gave ``start_date`` (CD12): it is then checked and recorded."""
    if member_dates and start_date:
        start_date, _ = _check_dates(start_date, None)       # before anything is read
    contact, entries = await _load(client, system, contact_id, settings)
    before = _of_kind(entries, kind)
    new = {**_entry({}), **_clean(kind, **entered), "contactId": contact_id,
           "startDate": start_date or today_iso(), "current": True}
    _no_duplicate(kind, before, new)
    after = [dict(e) for e in before] + [new]
    _only_primary(after, new if primary else None)
    result = await _commit(client, system, contact, kind, before, after)
    fields = _history(kind, None, new, before, after)
    if member_dates:
        _date_history(fields, START_FIELD, None, new["startDate"])
    return {**result, "entry": new, "fields": fields}


async def correct(client: Any, system: Any, contact_id: str, entry_id: str, *,
                  settings: Any = None, start_date: Any = UNCHANGED, end_date: Any = UNCHANGED,
                  **entered: Any) -> dict[str, Any]:
    """**Correct**: fix a mistake in place. No history is kept; the entry's
    dates stand unless ``start_date`` or ``end_date`` is given (CD12): a
    start date may be set, changed or cleared (it then reads "Not known");
    the end date of an ended entry may be changed, never cleared, and a
    current entry is given one by End, not here. A planned end (CD13) is
    set, changed and removed by End: here it stands as it is."""
    contact, entries = await _load(client, system, contact_id, settings)
    old = _find(entries, entry_id)
    kind = old["kind"]
    before = _of_kind(entries, kind)
    after = [dict(e) for e in before]
    new = next(e for e in after if e["id"] == entry_id)
    given = {k: v for k, v in entered.items() if v is not None}
    merged = {"value": new["value"], "address": new["address"], "company_id": new["companyId"],
              "company_name": new["companyName"], "title": new["title"], "label": new["label"],
              "note": new["note"], **given}
    new.update(_clean(kind, **merged))
    if start_date is not UNCHANGED or end_date is not UNCHANGED:
        start = old["startDate"] if start_date is UNCHANGED else start_date
        finish = old["endDate"] if end_date is UNCHANGED else end_date
        if end_date is not UNCHANGED and not old["endDate"] and str(finish or "").strip():
            raise ContactDetailDateError(STILL_CURRENT, "endDate")
        if old["plannedEnd"]:
            # A planned end (CD13) is set, changed and removed by End alone.
            if end_date is not UNCHANGED and str(finish or "").strip()[:10] != old["endDate"]:
                raise ContactDetailDateError(STILL_CURRENT_PLANNED, "endDate")
            start, _ = _check_dates(start, None)
            new["startDate"], new["endDate"] = _check_order(start, old["endDate"])
        else:
            if end_date is not UNCHANGED and old["endDate"] and not str(finish or "").strip():
                raise ContactDetailDateError(
                    "An ended entry keeps an end date. To use it again, add it as a new entry.", "endDate")
            new["startDate"], new["endDate"] = _check_dates(start, finish)
    if is_current(new):
        _no_duplicate(kind, after, new, but=entry_id)
    if any(awaiting_check(e) for e in before):
        # A planned end has come and the check has not run: this save takes
        # the value out of the built-in fields, so the primary moves now.
        _only_primary(after, None)
    result = await _commit(client, system, contact, kind, before, after)
    fields = _history(kind, old, new, before, after)
    if start_date is not UNCHANGED:
        _date_history(fields, START_FIELD, old["startDate"] or DATE_UNKNOWN, new["startDate"] or DATE_UNKNOWN)
    if end_date is not UNCHANGED:
        _date_history(fields, END_FIELD, old["endDate"], new["endDate"])
    return {**result, "entry": new, "fields": fields}


async def end(client: Any, system: Any, contact_id: str, entry_id: str, *,
              end_date: Optional[str] = None, new_primary_id: Optional[str] = None,
              settings: Any = None, member_dates: bool = False,
              cancel_planned: bool = False) -> dict[str, Any]:
    """**End**: the entry is no longer used, with nothing taking its place.
    It stays, with its end date (today, or ``end_date``), and still
    identifies the contact (CD4). Ending the primary makes
    ``new_primary_id`` the primary, else the oldest remaining current entry.
    ``member_dates`` says a member gave ``end_date`` (CD12): it is then
    checked against the entry's start date.

    **A planned end** (CD13): an end date after today is accepted. The entry
    stays current, and stays the primary if it is, until that day; the
    built-in fields are not touched now. On the day, the nightly check takes
    the value out of them and, where the entry was the primary, makes the
    longest-held remaining current entry the primary
    (``core/contact_details_check.py``). Ending again an entry whose end is
    still ahead changes the day; ``cancel_planned`` removes it. The result's
    ``planned`` says which: ``"set"``, ``"removed"`` or ``""``."""
    contact, entries = await _load(client, system, contact_id, settings)
    old = _find(entries, entry_id)
    if old["endDate"] and not old["current"]:
        raise ContactDetailError("That entry has already been ended.")
    cancel_planned = cancel_planned and bool(old["plannedEnd"])     # none to remove: an End as before
    if member_dates and end_date and not cancel_planned:
        _, end_date = _check_end_date(old["startDate"], end_date)
    kind = old["kind"]
    before = _of_kind(entries, kind)
    after = [dict(e) for e in before]
    ended = next(e for e in after if e["id"] == entry_id)
    ended["endDate"] = "" if cancel_planned else (end_date or today_iso())
    still = is_current(ended)
    ended.update({"current": still, "plannedEnd": ended["endDate"] if still else "",
                  "primary": bool(ended["primary"]) and still})
    # The primary moves now only when the entry ends now; a planned end
    # keeps it until the day.
    chosen = None if still else next((e for e in after if e["id"] == new_primary_id), None)
    _only_primary(after, chosen)
    result = await _commit(client, system, contact, kind, before, after)
    fields = _history(kind, old, ended, before, after)
    if still or old["plannedEnd"]:
        fields[END_FIELD] = {"from": old["endDate"] or None, "to": ended["endDate"] or None}
    return {**result, "entry": ended, "fields": fields,
            "planned": "removed" if cancel_planned else "set" if still else ""}


async def replace(client: Any, system: Any, contact_id: str, entry_id: str, *,
                  today: Optional[str] = None, settings: Any = None,
                  start_date: Optional[str] = None, end_date: Optional[str] = None,
                  **entered: Any) -> dict[str, Any]:
    """**Replace**: the old entry is ended today and a new one starts today.
    The new entry takes the old one's primary mark, and its label unless one
    is given. A member may give the day the old one ended (``end_date``) and
    the day the new one started (``start_date``), each today when not given
    (CD12)."""
    contact, entries = await _load(client, system, contact_id, settings)
    old = _find(entries, entry_id)
    if old["endDate"] and not old["current"]:
        raise ContactDetailError("That entry has already been ended; use Add for a new one.")
    kind = old["kind"]
    today = today or today_iso()
    dated = bool(start_date or end_date)
    if end_date:
        _, end_date = _check_dates(old["startDate"], end_date)
    if start_date:
        start_date, _ = _check_dates(start_date, None)
    before = _of_kind(entries, kind)
    after = [dict(e) for e in before]
    ended = next(e for e in after if e["id"] == entry_id)
    entered = {"label": old["label"], **{k: v for k, v in entered.items() if v is not None}}
    new = {**_entry({}), **_clean(kind, **entered), "contactId": contact_id,
           "startDate": start_date or today, "current": True, "primary": old["primary"]}
    if value_key(kind, new) == value_key(kind, old) and (
            kind != KIND_COMPANY or text_key(new["title"]) == text_key(old["title"])):
        raise ContactDetailError("The new entry is the same as the old one. Nothing was changed.")
    ended.update({"endDate": end_date or today, "current": False, "plannedEnd": "", "primary": False})
    _no_duplicate(kind, after, new)
    after.append(new)
    _only_primary(after, new if old["primary"] else None)
    result = await _commit(client, system, contact, kind, before, after)
    fields = _history(kind, old, new, before, after)
    if dated:
        _date_history(fields, END_FIELD, None, ended["endDate"])
        _date_history(fields, START_FIELD, None, new["startDate"])
    return {**result, "entry": new, "ended": ended, "fields": fields}


async def make_primary(client: Any, system: Any, contact_id: str, entry_id: str, *,
                       settings: Any = None) -> dict[str, Any]:
    """**Make primary**: this current entry becomes the one the application
    writes to; the built-in primary follows."""
    contact, entries = await _load(client, system, contact_id, settings)
    old = _find(entries, entry_id)
    if old["endDate"] and not old["current"]:
        raise ContactDetailError("An ended entry cannot be the primary. Add it again as a new entry first.")
    kind = old["kind"]
    before = _of_kind(entries, kind)
    after = [dict(e) for e in before]
    chosen = next(e for e in after if e["id"] == entry_id)
    _only_primary(after, chosen)
    result = await _commit(client, system, contact, kind, before, after)
    return {**result, "entry": chosen, "fields": _history(kind, old, chosen, before, after)}


async def remove(client: Any, system: Any, contact_id: str, entry_id: str, *,
                 is_admin: bool, settings: Any = None) -> dict[str, Any]:
    """**Remove**: an entry made by mistake is deleted, with its history.
    Staff administrators only (CD7). A current entry also leaves the
    built-in fields."""
    if not is_admin:
        raise ContactDetailError("Only a staff administrator can remove an entry. "
                                 "Use End for a value that is no longer used.")
    contact, entries = await _load(client, system, contact_id, settings)
    old = _find(entries, entry_id)
    kind = old["kind"]
    before = _of_kind(entries, kind)
    after = [dict(e) for e in before if e["id"] != entry_id]
    _only_primary(after, None)
    drop = (old["companyId"] if kind == KIND_COMPANY
            and not any(e["companyId"] == old["companyId"] for e in after) else "")
    result = await _commit(client, system, contact, kind, before, after, removed=old, drop_company=drop)
    return {**result, "entry": None, "fields": _history(kind, old, None, before, after)}
