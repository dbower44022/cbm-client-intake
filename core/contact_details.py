"""A contact's full lists of email addresses and phone numbers (#136, task 1).

The CRM holds several email addresses and phone numbers per Contact
(``emailAddressData`` / ``phoneNumberData``), one of each marked primary.
Two facts, read live and from the CRM's source on 12-14-26
(``prds/136-contact-details-plan.md``), shape this module:

- **A list read never returns the full lists**, whatever it selects; only a
  single-record read does. So :func:`read_lists` is one read per contact.
- **A write of ``emailAddress`` or ``phoneNumber`` alone replaces the
  primary and drops the old one from the contact** (from the CRM's source,
  not yet verified live). So a write that must keep the old value sends the
  full list: :func:`with_kept_values`.

Everything here is behind ``CONTACT_ALL_ADDRESSES`` (off by default, read per
request by the web process and per pass by the worker). Off, every caller
does exactly what it did before this module existed.

This is the first slice of the engine the plan describes; it only reads one
contact's lists and writes a list that keeps the existing values.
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
