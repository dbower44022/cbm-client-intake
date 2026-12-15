"""Sending a feedback survey: the recipient, the quiet period, the link and
the email (rulings BE30, BE33; decisions 3, 5 and 7, 11-20-26).

One function, ``send``, serves every send: the four automatic moments (from
the sweep, ``moments.py``) and a staff member's on-demand send. It:

1. claims the moment in ``feedback_send`` (never twice);
2. skips, recording why, a person with no address, a CBM member, an address
   the CRM marks as opted out of email, or (for an automatic send other than
   the closing survey) an address sent any feedback survey in the quiet
   period;
3. makes the person's own link in the survey engine's store;
4. emails it from the shared mailbox (``OPS_MAILBOX``).

A send by hand, the mentor's from their own mailbox and a staff member's
from the shared one, is ``feedback/flow.py`` (rulings FS1 to FS5,
``prds/feedback-send-plan.md``). It uses this module's recipient, its
``skip_reason`` and its link maker, so the three paths apply the same checks.

**One open survey per client at a time** (ruling FS4): ``send`` takes
``when_open``. The session milestone and the evaluation survey pass ``skip``:
a client who still has an unanswered survey for the engagement is not sent
another, and the skip is recorded. The closing survey passes ``replace``
(ruling FS9): it is sent, and then the open survey's link is closed, so the
client has one open survey and it is the closing one.

Nothing here raises to a caller that must not fail: ``send`` returns one
word saying what happened.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Optional

from core.espo import EspoError
from core.member_kinds import is_member_contact

from . import config as cfg
from . import email as fb_email
from .store import FAILED, SENT, SKIPPED, norm_email

log = logging.getLogger("cbm_intake.feedback")

CREATED_BY_SWEEP = "feedback sweep"

Sender = Callable[[Any, list[str], str, str], Awaitable[None]]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def link_url(base: str, token: str) -> str:
    return f"{(base or '').rstrip('/')}/survey/{token}"


async def send_shared(settings: Any, to: list[str], subject: str, body_html: str) -> None:
    """Send from the shared mailbox, as the intake survey does."""
    from comms import service as comms_service

    gmail = await comms_service.gmail_for_shared_mailbox(settings, settings.ops_mailbox)
    try:
        await comms_service.send_quick_message(
            gmail=gmail, to=to, subject=subject, body_html=body_html,
            sender_name=settings.sender_display_name)
    finally:
        await gmail.aclose()


# --- the recipient ----------------------------------------------------------------

async def contact_recipient(client: Any, contact_id: str) -> dict[str, Any]:
    """A Contact as a recipient: address, first name, name, whether the CRM
    marks the address as opted out, and the contact's types. Empty values
    when it cannot be read."""
    blank = {"contactId": contact_id or "", "email": "", "firstName": "", "name": "",
             "optedOut": False, "types": []}
    if not contact_id:
        return blank
    try:
        c = await client.get(cfg.CONTACT, contact_id, select=(
            "name,firstName,emailAddress,emailAddressIsOptedOut,cContactType"))
    except EspoError as exc:
        log.warning("feedback: contact %s not read: %s", contact_id, exc)
        return blank
    types = c.get("cContactType") or []
    return {"contactId": contact_id, "email": c.get("emailAddress") or "",
            "firstName": c.get("firstName") or "", "name": c.get("name") or "",
            "optedOut": bool(c.get("emailAddressIsOptedOut")),
            "types": types if isinstance(types, list) else [types]}


def _training_address(settings: Any, email: str) -> bool:
    """An address on the Sandbox address domain, which this system never
    sends to (``core/sandbox_addresses``): a skip, not a failure to retry."""
    from core.sandbox_addresses import is_sandbox_address

    domain = (getattr(settings, "sandbox_address_domain", "") or "").strip().lower().lstrip("@.")
    return bool(domain) and is_sandbox_address(email, domain)


def is_member(settings: Any, who: dict[str, Any]) -> bool:
    """A CBM member is never surveyed (decision 7): a Contact typed Mentor,
    Member or Administrator, or an address on the organization's own mail
    domain."""
    if is_member_contact(who.get("types")):
        return True
    domain = (getattr(settings, "mentor_email_domain", "") or "").strip().lower()
    return bool(domain) and norm_email(who.get("email") or "").endswith("@" + domain)


async def former_contacts(engagement_id: str) -> set[str]:
    """The ids of the engagement's former contacts, through the engine
    (``core/contact_details.former_on_record``): empty with
    ``CONTACT_DETAILS`` off or where the entries cannot be read, so the
    recipients are then exactly who they were before."""
    from core import contact_details

    return await contact_details.former_on_record(cfg.ENGAGEMENT, engagement_id)


async def engagement_recipient(client: Any, engagement_id: str,
                               settings: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """The engagement, and its survey recipient (decision 7): the primary
    client contact, else the first client contact with an address. A CBM
    member is passed over. Raises ``EspoError`` when the engagement cannot
    be read."""
    eng = await client.get(cfg.ENGAGEMENT, engagement_id, select=(
        "name,engagementStatus,clientOrganizationName,mentorProfileId,mentorProfileName,"
        "assignedUsersIds,primaryEngagementContactId,engagementClientId"))
    # A former contact of the engagement is never surveyed (#136, CD10): a
    # former primary contact is passed over as a member is.
    former = await former_contacts(engagement_id)
    primary_id = eng.get("primaryEngagementContactId") or ""
    who = await contact_recipient(client, "" if primary_id in former else primary_id)
    if who["email"] and not is_member(settings, who):
        return eng, who
    try:
        related = await client.list_related(cfg.ENGAGEMENT, engagement_id, "engagementContacts",
                                            select="id", max_size=50)
    except EspoError as exc:
        log.warning("feedback: contacts of engagement %s not read: %s", engagement_id, exc)
        related = {}
    for row in related.get("list", []):
        if row.get("id") == eng.get("primaryEngagementContactId") or row.get("id") in former:
            continue
        other = await contact_recipient(client, row["id"])
        if other["email"] and not is_member(settings, other):
            return eng, other
    return eng, who


def mentor_first_name(eng: dict[str, Any]) -> str:
    return ((eng.get("mentorProfileName") or "").strip().split(" ") or [""])[0]


# --- the quiet period (BE33) ------------------------------------------------------

async def in_quiet_period(store: Any, settings: Any, email: str,
                          now: Optional[datetime] = None) -> bool:
    days = int(getattr(settings, "feedback_quiet_days", 0) or 0)
    if days <= 0 or not email:
        return False
    since = (now or utcnow()) - timedelta(days=days)
    return await store.recently_sent(email, since)


# --- one send ---------------------------------------------------------------------

def _wording(settings: Any, *, survey_key: str, moment: str, who: dict[str, Any],
             context: dict[str, Any], url: str) -> dict[str, str]:
    org = settings.organization_name
    first = who.get("firstName") or ""
    if survey_key == cfg.SURVEY_EVENT:
        return fb_email.event(org=org, first_name=first, event_name=context.get("eventName", ""),
                              event_date=context.get("eventDate"), link_url=url)
    if survey_key == cfg.SURVEY_EVALUATION:
        return fb_email.evaluation_released(org=org, first_name=first,
                                            mentor_first=context.get("mentorFirst", ""),
                                            link_url=url)
    if moment == cfg.MOMENT_CLOSED:
        return fb_email.engagement_closed(org=org, first_name=first,
                                          mentor_first=context.get("mentorFirst", ""),
                                          company=context.get("company", ""), link_url=url)
    return fb_email.session_milestone(org=org, first_name=first,
                                      mentor_first=context.get("mentorFirst", ""),
                                      company=context.get("company", ""), link_url=url,
                                      on_demand=moment == cfg.MOMENT_ON_DEMAND)


async def _make_link(settings: Any, survey_store: Any, surveys: dict[str, Any], *,
                     survey_key: str, moment: str, entity_type: str, record_id: str,
                     who: dict[str, Any], data: dict[str, Any], display_name: str,
                     created_by: str, now: datetime) -> dict[str, Any]:
    """The person's own link. Its data names the survey, the moment and the
    person; a send by hand adds ``sent_by`` (``mentor`` or ``staff``) and
    ``sent_by_name`` through ``data`` (ruling FS5)."""
    from surveys.definitions import latest

    survey = latest(surveys, survey_key)
    if survey is None:
        raise LookupError(f"no {survey_key} survey definition")
    link_data = {**data, "survey_key": survey_key, "moment": moment,
                 "contact_id": who.get("contactId") or "", "email": who.get("email") or "",
                 "name": who.get("name") or ""}
    return await survey_store.create_link(
        purpose=cfg.PURPOSE, entity_type=entity_type, record_id=record_id, data=link_data,
        display_name=display_name, created_by=created_by,
        days=int(getattr(settings, "feedback_link_days", 30) or 30),
        surveys=[(survey_key, survey.ref, None)], now=now)


async def discard_link(survey_store: Any, link: Optional[dict[str, Any]], now: datetime) -> None:
    """Close a link whose email never went, and mark it unsent so no list of
    surveys sent ever shows it (ruling FS3). Best-effort, logged."""
    if link is None:
        return
    try:
        await survey_store.end_link(link["id"], now)
        await survey_store.extend_link(link["id"], {**(link.get("data") or {}), "unsent": True})
    except Exception as exc:  # noqa: BLE001
        log.warning("feedback: unsent link %s not closed: %s", link.get("id"), exc)


async def send(settings: Any, *, store: Any, survey_store: Any, surveys: dict[str, Any],
               send_key: str, survey_key: str, moment: str, entity_type: str, record_id: str,
               who: dict[str, Any], data: dict[str, Any], display_name: str,
               context: dict[str, Any], quiet: bool, created_by: str = CREATED_BY_SWEEP,
               sender: Optional[Sender] = None, now: Optional[datetime] = None,
               when_open: str = "") -> str:
    """One survey to one person for one moment, from the shared mailbox.
    Returns ``sent``, ``already`` (claimed before), ``skipped:<why>`` or
    ``failed``. Never raises.

    ``when_open`` (rulings FS4 and FS9) says what happens when the person
    still has an unanswered feedback survey for the same record: ``skip``
    records a skip; ``replace`` sends this one and then closes the open one,
    in that order, so a failed email leaves the open survey as it was. Left
    empty, open surveys are not looked at (event feedback, which is about an
    event and not an engagement)."""
    now = now or utcnow()
    try:
        claimed = await store.claim(
            send_key, moment=moment, survey_key=survey_key, entity_type=entity_type,
            record_id=record_id, email=who.get("email") or "",
            contact_id=who.get("contactId") or None, created_by=created_by, now=now)
    except Exception as exc:  # noqa: BLE001 — the next pass tries again
        log.warning("feedback %s: not claimed: %s", send_key, exc)
        return "failed"
    if not claimed:
        return "already"
    reason = await skip_reason(settings, store, who, quiet=quiet, now=now)
    waiting: list[dict[str, Any]] = []
    if not reason and when_open:
        try:
            from . import flow

            waiting = await flow.open_links(survey_store, entity_type, record_id, who, now)
            if waiting and when_open == "skip":
                reason = OPEN_SURVEY
        except Exception as exc:  # noqa: BLE001 — recorded; the next pass tries again
            await store.finish(send_key, FAILED, reason=str(exc)[:500], now=now)
            log.warning("feedback %s: open surveys not read: %s", send_key, exc)
            return "failed"
    if reason:
        await store.finish(send_key, SKIPPED, reason=reason, now=now)
        log.info("feedback %s: skipped (%s)", send_key, reason)
        return f"skipped:{reason}"
    link = None
    try:
        link = await _make_link(settings, survey_store, surveys, survey_key=survey_key,
                                moment=moment, entity_type=entity_type, record_id=record_id,
                                who=who, data=data, display_name=display_name,
                                created_by=created_by, now=now)
        filled = _wording(settings, survey_key=survey_key, moment=moment, who=who,
                          context=context, url=link_url(settings.app_base_url, link["token"]))
        await (sender or send_shared)(settings, [who["email"]], filled["subject"],
                                      filled["bodyHtml"])
    except Exception as exc:  # noqa: BLE001 — recorded; the next pass tries again
        # A link whose email never went is closed at once (ruling FS3): no
        # working link is left that the person was never given.
        await discard_link(survey_store, link, now)
        await store.finish(send_key, FAILED, link_id=link["id"] if link else None,
                           reason=str(exc)[:500], now=now)
        log.warning("feedback %s: send failed: %s", send_key, exc)
        return "failed"
    await store.finish(send_key, SENT, link_id=link["id"], now=now)
    log.info("feedback %s: %s sent (%s, link %s)", send_key, survey_key, moment, link["id"])
    if when_open == "replace":
        await replace_open(survey_store, waiting, by=link, who=who, entity_type=entity_type,
                           record_id=record_id, moment=moment, now=now)
    return "sent"


#: Who the action log names for what the sweep does by itself: the
#: project's form for a background job (``action_log.SYSTEM_ACTOR_PREFIX``).
AUTOMATIC_ACTOR = "System: feedback surveys"
#: What a replaced link's data says replaced it (``replaced_by``), and the
#: words the Feedback tab shows beside Cancelled (ruling FS9).
REPLACED_BY_CLOSING = "closing"
REPLACED_WORDS = {REPLACED_BY_CLOSING: "replaced by the closing survey"}


async def replace_open(survey_store: Any, waiting: list[dict[str, Any]], *, by: dict[str, Any],
                       who: dict[str, Any], entity_type: str, record_id: str, moment: str,
                       now: datetime) -> None:
    """The closing survey has gone: close each survey the client still had
    open (ruling FS9). Only ever called after the new email was sent, so a
    failed send closes nothing. Each closed link is marked with what replaced
    it, and the action log records it under the automatic send, with the old
    and the new as values. Answers typed into the old survey and never
    submitted stay unsubmitted: nothing of them is passed on. Best-effort per
    link: a link that could not be closed stays open and is logged."""
    from core import action_log

    for old in waiting:
        try:
            if not await survey_store.end_link(old["id"], now):
                continue
            await survey_store.extend_link(old["id"], {
                **(old.get("data") or {}), "replaced_by": REPLACED_BY_CLOSING,
                "replaced_by_link": by["id"]})
        except Exception as exc:  # noqa: BLE001
            log.warning("feedback: open survey %s not closed for the closing survey: %s",
                        old.get("id"), exc)
            continue
        log.info("feedback: open survey %s replaced by the closing survey %s", old["id"], by["id"])
        name = who.get("name") or who.get("email") or "the client"
        old_data = old.get("data") or {}
        sent_on = old["created_at"].strftime("%Y-%m-%d")
        await action_log.log_action(
            app=action_log.APP_SYSTEM, category=action_log.CAT_COMMUNICATION,
            action=action_log.ACT_FEEDBACK_REPLACED, parent_type=entity_type,
            parent_id=record_id,
            summary=f"The feedback survey sent to {name} on {sent_on} was replaced by the "
                    "closing survey. Its link no longer works.",
            actor_name=AUTOMATIC_ACTOR,
            details={"contactId": who.get("contactId") or "", "fields": {
                "openFeedbackSurvey": {
                    "from": f"{old_data.get('moment') or 'Survey'}, sent {sent_on}",
                    "to": f"{moment}, sent {now.strftime('%Y-%m-%d')}"},
                "feedbackSurveyState": {"from": "Waiting", "to": "Cancelled"}}})


#: The recorded reason an automatic survey was not sent because the person
#: still has one to answer (ruling FS4).
OPEN_SURVEY = "a survey is still open"

#: ``skip_reason``'s words about a person, as a screen says them beside the
#: person's name (ruling FS1): one list, so no screen words its own.
REASON_ON_SCREEN = {
    "no email address": "No email address",
    "a member of the organization": "A member of the organization, not a client",
    "an invented training address": "A training address, which this system never emails",
    "the address is opted out of email": "Opted out of email",
}


async def skip_reason(settings: Any, store: Any, who: dict[str, Any], *, quiet: bool,
                      now: datetime, shared: bool = True) -> Optional[str]:
    """Why this person is not sent a survey, in words; None to send. The one
    check every path uses: the automatic moments, a staff member's send and a
    mentor's own (ruling FS8). ``shared`` is False for a send that does not
    go from the shared mailbox (the mentor's own)."""
    if not (who.get("email") or "").strip():
        return "no email address"
    if is_member(settings, who):
        return "a member of the organization"
    if _training_address(settings, who.get("email") or ""):
        return "an invented training address"
    if who.get("optedOut"):
        return "the address is opted out of email"
    if quiet and await in_quiet_period(store, settings, who["email"], now):
        return "quiet period"
    if shared and not (getattr(settings, "ops_mailbox", "") or "").strip():
        return "no shared mailbox"
    return None


def on_demand_key(token: str = "") -> str:
    """The ``feedback_send`` key of a send by hand. With the pop-up's own
    token, a second press of Send, or a retry, is the same send (FS3)."""
    return f"ondemand:{token or uuid.uuid4().hex}"
