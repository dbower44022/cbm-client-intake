"""The terms a person accepted, and when (topic 177, ``prds/177-terms-at-first-sign-in-plan.md``).

The date of acceptance is kept in the CRM, in ``cTermsAcceptedOn`` on the
Contact and on the User (ruling TS4, decision D1). The registration forms
write the Contact's; the terms page writes both. Everything here
feature-detects the field, so a CRM without it behaves as before.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

log = logging.getLogger("cbm_intake.terms")

#: The date field, stored under the same name on Contact and on User.
FIELD = "cTermsAcceptedOn"


def day_of(settings: Any, at: Optional[datetime] = None) -> str:
    """The calendar day of ``at`` (now, when None) where the chapter is, as
    ``YYYY-MM-DD``. The chapter's own day, not the UTC one: an evening
    acceptance must not carry the next day's date, which could put it after a
    change in the terms that the person never saw."""
    at = at or datetime.now(timezone.utc)
    name = getattr(settings, "sms_timezone", "") or "America/New_York"
    try:
        zone = ZoneInfo(name)
    except Exception:  # noqa: BLE001 — a mistyped zone never fails a submission
        zone = ZoneInfo("America/New_York")
    return at.astimezone(zone).date().isoformat()


async def field_ready(client: Any, entity: str) -> bool:
    """Whether the CRM has the date on ``entity`` and will store a write to it.
    A Read-only field drops every write with HTTP 200, so it counts as absent.
    Raises what the metadata read raises."""
    fields = await client.metadata(f"entityDefs.{entity}.fields")
    have = fields.get(FIELD) if isinstance(fields, dict) else None
    return isinstance(have, dict) and have.get("type") == "date" and not have.get("readOnly")


async def submission_date(client: Any, settings: Any, submission: Any) -> dict[str, str]:
    """``{cTermsAcceptedOn: day}`` for a registration form's Contact, or nothing.

    The day is the day the person submitted the form, not the day a later
    retry delivered it. Nothing when the box was not ticked, when the CRM has
    no such field, and when its fields cannot be read: the three consents are
    written either way, and a date is never worth a lost registration."""
    if not getattr(submission, "terms_accepted", False):
        return {}
    try:
        if not await field_ready(client, "Contact"):
            return {}
    except Exception as exc:  # noqa: BLE001 — best-effort, the registration goes on
        log.warning("terms: Contact's fields could not be read, no date written: %s", exc)
        return {}
    return {FIELD: day_of(settings, getattr(submission, "_received_at", None))}
