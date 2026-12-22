"""Event registration → EspoCRM (and Zoom).

Turns a website sign-up into:

1. a **Contact** — found by email, created as a Prospect if new, null-filled if
   existing (the info-request pattern);
2. a **CEventRegistration** linked to that Contact and the event;
3. a **Zoom registrant**, so Zoom emails the person their unique join link.

This is the step that ends the lead leak: today every registrant lands in Zoom
and a Google Sheet, and the CRM never hears about them.

Rules that are easy to get wrong, so they are stated here and tested:

* **An existing Contact keeps its type** (D-09). A client, mentor or partner who
  attends a webinar must not be relabelled "Prospect". Only brand-new Contacts
  get a type at all — ``cContactType`` is excluded from the null-fill.
* **Consent is only ever written as true** (D-19/EV-12). The opt-in keys are
  omitted entirely when the box wasn't ticked, so a previous opt-out is never
  flipped by a registration.
* **One registration per person per event** (EV-13). A repeat submit updates the
  existing row and re-issues the join link rather than creating a duplicate.
* **Capacity is evaluated at delivery**, not at accept (EV-15) — the seat may
  have gone while the submission sat in the queue. Over capacity ⇒ Waitlisted
  and NOT pushed to Zoom.
* **Zoom is best-effort.** A Zoom failure leaves a complete CRM record and is
  retried by the redrive path; it never loses the registration.
* **A campaign id rides the registration** (prospect marketing § 5, Phase 2):
  validated or dropped, written on the registration when it is CREATED (a
  repeat sign-up keeps the first campaign — ruling 27's rule for the person,
  applied to the record), on a NEW Contact only, and the person moves to
  Engaged, advance-only (§ 1.8). Their type is untouched (D-09 stands).

Delivery runs through the durable pipeline (capture → worker → here), so every
create is guarded by a named resumable step and a retry converges on one clean
set of records rather than duplicating them.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from campaigns import attribution as attrib
from campaigns import config as campaign_cfg
from campaigns.attribution import Attribution
from core import contact_details
from core.crm_upsert import find_create_or_fill
from core.espo import EspoApi, EspoError
from core.phone import e164_or_none
from core.resumable import run_step_once
from events import config as cfg
from events import service as events_service
from events import visibility

from .schemas import EventRegistration

log = logging.getLogger("cbm_intake.events.registration")

CONTACT = "Contact"

# Contact fields (custom fields on a native entity carry the ``c`` prefix).
C_CONTACT_TYPE = "cContactType"
C_MARKETING_OPT_IN = "cMarketingOptIn"
C_SMS_OPT_IN = "cSmsOptIn"           # texts (ruling 9), true-only
C_TERMS_ACCEPTED = "cTermsOfUseAccepted"
C_PRIVACY_ACCEPTED = "cPrivacyPolicyAccepted"
C_CODE_OF_CONDUCT = "cCodeOfConductAccepted"

PROSPECT = "Prospect"
#: A registration is stage evidence (§ 1.8, the per-form table): Engaged.
ENGAGED = campaign_cfg.STAGE_ENGAGED

#: Fields that may be null-filled on an EXISTING Contact. Deliberately excludes
#: ``cContactType`` (D-09 — never relabel someone for attending a webinar) and
#: the match key.
_CONTACT_FILL_KEYS = (
    "firstName", "lastName", "phoneNumber", "addressPostalCode",
    C_MARKETING_OPT_IN, C_TERMS_ACCEPTED, C_PRIVACY_ACCEPTED, C_CODE_OF_CONDUCT,
    C_SMS_OPT_IN,
)
#: Consent and opt-in boxes: a tick sets True over a stored False, never the
#: reverse (Doug's ruling 10-22-26); an unticked box is simply not sent.
_TRUE_WINS = (C_MARKETING_OPT_IN, C_TERMS_ACCEPTED, C_PRIVACY_ACCEPTED,
              C_CODE_OF_CONDUCT, C_SMS_OPT_IN)


class RegistrationRefused(Exception):
    """A business refusal, not a system failure — the event is gone, cancelled,
    or closed. Surfaced to the visitor as a readable message; never retried."""


async def _find_event(client: EspoApi, slug: str) -> Optional[dict[str, Any]]:
    data = await client.list(
        cfg.EVENT,
        select=cfg.PUBLIC_SELECT,
        where=[{"type": "equals", "attribute": "slug", "value": slug}],
        max_size=1,
    )
    rows = data.get("list", [])
    return rows[0] if rows else None


async def check_open(client: EspoApi, slug: str) -> dict[str, Any]:
    """Pre-flight for the register endpoint: resolve the event and refuse
    plainly if it can't take a registration.

    Runs BEFORE durable capture so the visitor gets a real answer — with async
    delivery on, the HTTP response is sent long before the orchestrator runs, so
    a refusal raised at delivery time would never reach them.
    """
    event = await _find_event(client, slug)
    # The same visibility rule as the public pages (events/visibility.py): an
    # Internal event, or one whose display time has not come, is refused exactly
    # like a missing one — the form must not confirm it exists. Registration
    # opens at the display time (Doug's F2 ruling 3).
    if event is None or not visibility.is_shown(
        event, visibility.SURFACE_PUBLIC, ignore_cancelled=True
    ):
        raise RegistrationRefused("That event could not be found.")
    if event.get("status") == cfg.STATUS_CANCELLED:
        raise RegistrationRefused("That event has been cancelled.")
    if visibility.host_url(event):
        # D3-4: we take no registration for an event an outside host runs. With
        # no link it is shown for its recording only, and is closed (below).
        raise RegistrationRefused(
            "This event is run by an outside host. Please register on their "
            "site: " + visibility.host_url(event)
        )
    if not events_service.registration_open(event):
        raise RegistrationRefused(
            "Registration for that event has closed. Please check the calendar "
            "for upcoming sessions."
        )
    return event


async def _existing_registration(
    client: EspoApi, event_id: str, email: str
) -> Optional[dict[str, Any]]:
    """The person's existing registration for this event, if any (EV-13)."""
    data = await client.list(
        cfg.REGISTRATION,
        select=cfg.REGISTRATION_SELECT,
        where=[
            {"type": "equals", "attribute": "eventId", "value": event_id},
            {"type": "equals", "attribute": "email", "value": email},
        ],
        max_size=1,
    )
    rows = data.get("list", [])
    return rows[0] if rows else None


async def _seat_status(
    client: EspoApi, event: dict[str, Any], *, excluding_id: Optional[str] = None
) -> str:
    """``Registered`` or ``Waitlisted``, decided against live seat usage.

    Evaluated here rather than at accept time because the queue can be minutes
    behind on a busy launch — the last seat may already be gone.
    """
    capacity = event.get("venueCapacity")
    if not capacity or capacity <= 0:
        return cfg.REG_REGISTERED
    rows = await events_service.list_registrations(client, event["id"])
    taken = sum(
        1 for r in rows
        if r.get("attendanceStatus") in cfg.SEAT_TAKING and r.get("id") != excluding_id
    )
    return cfg.REG_REGISTERED if taken < capacity else cfg.REG_WAITLISTED


def _contact_payload(sub: EventRegistration, *, is_new: bool) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "firstName": sub.first_name,
        "lastName": sub.last_name or "",
        "emailAddress": str(sub.email),
    }
    if is_new:
        # Only a brand-new Contact gets a type. An existing one keeps whatever
        # it already is (D-09).
        payload[C_CONTACT_TYPE] = [PROSPECT]
    phone = e164_or_none(sub.phone)
    if phone:
        payload["phoneNumber"] = phone
    if sub.zip_code:
        payload["addressPostalCode"] = sub.zip_code
    if sub.consent:
        # Written as true only — omitted entirely when unticked, so a prior
        # opt-out is never flipped (EV-12).
        payload[C_MARKETING_OPT_IN] = True
        payload[C_TERMS_ACCEPTED] = True
        payload[C_PRIVACY_ACCEPTED] = True
        payload[C_CODE_OF_CONDUCT] = True
    if sub.sms_consent:
        payload[C_SMS_OPT_IN] = True
    return payload


async def _push_to_zoom(
    settings: Any, client: EspoApi, event: dict[str, Any],
    registration_id: str, sub: EventRegistration,
) -> dict[str, Any]:
    """Register the person on the event's Zoom webinar or meeting and keep
    their personal join link, which our confirmation carries.

    Best-effort: a failure leaves a complete CRM record, logs, and is picked up
    by a redrive. Nothing about the registration depends on it succeeding.
    """
    api, product, reason = events_service.registrant_zoom(settings, event)
    if api is None:
        return {"ok": False, "reason": reason}
    try:
        result = await api.add_registrant(
            event["zoomWebinarId"].strip(),
            email=str(sub.email),
            first_name=sub.first_name,
            last_name=sub.last_name or "",
            phone=e164_or_none(sub.phone) or "",
            zip_code=sub.zip_code or "",
            product=product,
        )
        updates = {
            "zoomRegistrantId": str(result.get("registrant_id") or ""),
            "zoomJoinUrl": result.get("join_url") or "",
        }
        await client.update(cfg.REGISTRATION, registration_id, updates)
        return {"ok": True, **updates}
    except Exception as exc:  # noqa: BLE001 — never lose a registration to Zoom
        log.warning("registration %s: Zoom push failed: %s", registration_id, exc)
        return {"ok": False, "error": str(exc)}


async def deliver(
    sub: EventRegistration, client: EspoApi, *, settings: Any = None
) -> dict[str, Any]:
    """Create the Contact + registration, then push to Zoom."""
    event = await _find_event(client, sub.event_slug)
    if event is None:
        # Permanent: no retry will conjure the event. Surfaces in /ops as
        # needs_attention with this message.
        raise RegistrationRefused(
            f"No event exists with the slug {sub.event_slug!r}."
        )

    # The campaign id the programme page or the event page carried, validated
    # or dropped (prospect marketing § 5 step 1).
    attr = await attrib.resolve(client, sub, entity=cfg.REGISTRATION)
    rung = await attrib.rung_available(client, CONTACT)

    email = str(sub.email)
    # The shared lookup (#136): off, the find_one on emailAddress it always was.
    existing_contact = await contact_details.find_person(
        client, email=email, select=f"id,cContactType,{attrib.FUNNEL_STAGE}"
    )
    contact_payload = _contact_payload(sub, is_new=existing_contact is None)
    if existing_contact is None:
        # A NEW contact carries the campaign (ruling 27) and enters at Engaged.
        attrib.stamp_new(contact_payload, attr, stage=ENGAGED if rung else None)
    contact_id, action = await find_create_or_fill(
        client, CONTACT,
        match_attr="emailAddress", match_value=email,
        create_payload=contact_payload,
        fill_keys=_CONTACT_FILL_KEYS, true_wins=_TRUE_WINS,
    )
    if existing_contact is not None and rung:
        # Advance-only: registering is evidence, never a demotion.
        await attrib.advance_rung(client, CONTACT, existing_contact, ENGAGED)

    existing = await _existing_registration(client, event["id"], email)
    status = await _seat_status(
        client, event, excluding_id=existing.get("id") if existing else None
    )

    name = f"{event.get('name') or 'Event'} — {sub.first_name} {sub.last_name or ''}".strip()
    payload: dict[str, Any] = {
        "name": name[:255],
        "eventId": event["id"],
        "contactId": contact_id,
        "email": email,
        "firstName": sub.first_name,
        "lastName": sub.last_name or "",
        "registrationSource": cfg.SOURCE_ONLINE,
        "marketingOptIn": bool(sub.consent),
    }

    if existing:
        registration_id = existing["id"]
        updates = dict(payload)
        # A cancelled registrant who signs up again is reinstated; anyone
        # already attended/no-showed keeps that history.
        if existing.get("attendanceStatus") in (None, "", cfg.REG_REGISTERED,
                                                cfg.REG_WAITLISTED, cfg.REG_CANCELLED):
            updates["attendanceStatus"] = status
        await run_step_once(
            client, "update-registration",
            lambda: client.update(cfg.REGISTRATION, registration_id, updates),
        )
        outcome = "updated"
    else:
        payload["attendanceStatus"] = status
        payload["registrationDate"] = datetime.now(timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        if attr.campaign:
            # The campaign lands on the relationship record (ruling 27) — on
            # the create only, so a repeat sign-up keeps the first.
            payload[attrib.CAMPAIGN_FK] = attr.campaign["id"]
        created = await client.create(cfg.REGISTRATION, payload)
        registration_id = created["id"]
        outcome = "created"
        # The company the person was with when they registered (partner
        # associations, decision 3). Best-effort.
        from core.partner_links import stamp_registration_company
        await stamp_registration_company(client, registration_id, payload.get("contactId"))

    # Ruling 48: the lead the form named is Converted, or a new Contact gets a
    # lead behind it, Converted at once, its Lead Source Event registration.
    await attrib.record_lead(client, attr, source=campaign_cfg.SOURCE_EVENT_REGISTRATION,
                             contact_id=contact_id, values=attrib.lead_values(sub))
    ids: dict[str, Any] = {
        "contactId": contact_id,
        "contactAction": action,
        "eventId": event["id"],
        "eventRegistrationId": registration_id,
        "registrationStatus": status,
        "outcome": outcome,
        **attr.result(),
    }

    # A repeat sign-up from someone who already holds a live personal link
    # keeps it: Zoom returns the same link for the same address, and it allows
    # only three registrant calls per address per day (HTTP 429, seen on the
    # Association 11-18-26), so asking again can only fail. A reinstated
    # cancellation is asked again: its seat was freed in Zoom.
    held_link = (
        existing
        and existing.get("attendanceStatus") != cfg.REG_CANCELLED
        and (existing.get("zoomJoinUrl") or "").strip()
    )
    if status == cfg.REG_REGISTERED and held_link:
        ids["zoom"] = {"ok": True, "reason": "already registered with Zoom",
                       "zoomJoinUrl": existing["zoomJoinUrl"]}
    elif status == cfg.REG_REGISTERED:
        zoom_result = await _push_to_zoom(
            settings, client, event, registration_id, sub
        )
        ids["zoom"] = zoom_result
    else:
        # A waitlisted person must NOT get a Zoom join link — they have no seat.
        ids["zoom"] = {"ok": False, "reason": "waitlisted"}
    # D3: the confirmation (or the waiting-list note) — CBM's own, the only
    # email the person gets. Best-effort by construction; a public online
    # registration whose Zoom push failed is skipped, not sent without a link.
    try:
        from events import confirm
        ids["confirmation"] = await confirm.after_registration(
            settings, client, event, registration_id, status
        )
    except Exception as exc:  # noqa: BLE001 — never lose a registration to an email
        log.warning("registration %s: confirmation failed: %s", registration_id, exc)
        ids["confirmation"] = {"ok": False, "error": str(exc)}

    log.info(
        "event registration %s for event %s (%s, %s)",
        registration_id, event["id"], status, outcome,
    )
    return ids


async def orchestrate(sub: EventRegistration, client: EspoApi) -> dict[str, Any]:
    """The registry entry point (settings come from the process config)."""
    from core.config import get_settings

    return await deliver(sub, client, settings=get_settings())
