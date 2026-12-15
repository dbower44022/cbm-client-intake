"""Asking a client for feedback by hand (rulings FS1 to FS5 and FS8, Doug,
12-14-26; ``prds/feedback-send-plan.md``).

One flow serves both hosts: a mentor on an engagement's Feedback tab in
Client Management (from their own mailbox, with one optional personal note)
and a staff member on a mentor's Feedback tab in Mentor Administration (from
the shared mailbox, in the organization's words). The host hands in a
``Channel``; everything else is the same code, so the two can never differ.

* ``preview`` is what the pop-up shows: who it goes to, with the address and
  the reason a contact cannot be asked; the questions, read from the live
  survey definition; the email exactly as it will go; and what is already
  out. **It creates nothing** (FS1): no link, no ``feedback_send`` row, no
  action-log row.
* ``send_now`` makes the link, sends the email and records the send
  together (FS3). The row is ``sent`` only when the email has gone. A second
  press, or a retry, with the pop-up's token is the same send. An email that
  fails closes the link at once and the row is ``failed``: no working link
  is left that the client was never given, and nothing counts towards the
  quiet period.
* **One open survey per client at a time** (FS4). "Open" is a feedback link
  to that person for that engagement that is not answered, not cancelled and
  not expired, whoever or whatever sent it. While one is open, ``send_now``
  refuses and the pop-up offers ``remind``: the same link again, recorded as
  a ``feedback_send`` row with the moment ``Reminder``. A reminder makes no
  link and does not extend the quiet period. There is no limit on reminders;
  the list shows how many went and when.
* ``cancel`` closes a waiting link (the engine's ``end_link``), so the
  client's page is the engine's "no longer valid" page and a new survey may
  be sent.
* ``sent_list`` is the Feedback tab's list of every survey sent (FS5), drawn
  from the links themselves, so a row written by the older flow shows its
  true state: waiting, answered, cancelled or expired.

The automatic moments keep the same rule through ``sending.send``'s
``when_open``: the session milestone and the evaluation survey are skipped,
and the closing survey replaces the open one (ruling FS9). A replaced survey
reads Cancelled on the list, "replaced by the closing survey".

Who may do what is decided by the CRM read each route makes as the signed-in
user before calling here: a mentor or a co-mentor who can open the engagement
may send, remind and cancel on it, an automatic survey included.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional
from zoneinfo import ZoneInfo

from core.branding import render_text

from . import config as cfg
from . import email as fb_email
from . import sending
from .store import FAILED, PENDING, SENT, STALE_PENDING, norm_email

log = logging.getLogger("cbm_intake.feedback")

MENTOR, STAFF = "mentor", "staff"

#: What an automatic moment does when the client still has an open survey
#: (``sending.send``'s ``when_open``). The closing survey replaces it (Doug's
#: ruling FS9, 12-14-26): it is sent, then the open one's link is closed, so
#: both BE33 (the closing survey always goes) and FS4 (one open at a time)
#: hold. Every other engagement moment is skipped, and not sent later.
CLOSING_WHEN_OPEN = "replace"
AUTOMATIC_WHEN_OPEN = "skip"

WAITING, ANSWERED, CANCELLED, EXPIRED = "waiting", "answered", "cancelled", "expired"


class FlowError(Exception):
    """A refusal the person can read and act on. ``status`` is the HTTP
    status the route answers with; ``code`` lets the page tell an open
    survey (``open``) from any other refusal."""

    def __init__(self, message: str, status: int = 400, code: str = "") -> None:
        super().__init__(message)
        self.status, self.code = status, code


@dataclass
class Channel:
    """How one host sends. ``send(to, subject, body_html)`` returns words to
    show after a send that went but left something undone (the CRM record of
    it), or None; it raises when the email did not go."""

    kind: str
    user: dict[str, Any]
    send: Callable[[str, str, str], Awaitable[Optional[str]]]
    unavailable: str = ""
    mailbox: str = ""
    signature_html: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(at: Optional[datetime]) -> Optional[str]:
    return at.astimezone(timezone.utc).isoformat() if at else None


def _local(settings: Any, at: datetime) -> datetime:
    return at.astimezone(ZoneInfo(getattr(settings, "sms_timezone", "") or "America/New_York"))


# --- a link's person and state --------------------------------------------------

def same_person(link: dict[str, Any], who: dict[str, Any]) -> bool:
    """True when a link went to this person: the same Contact, else the same
    address."""
    data = link.get("data") or {}
    if data.get("contact_id") and who.get("contactId"):
        return data["contact_id"] == who["contactId"]
    mine = norm_email(who.get("email") or "")
    return bool(mine) and norm_email(data.get("email") or "") == mine


def state_of(link: dict[str, Any], rows: list[dict[str, Any]], now: datetime) -> str:
    """A feedback link's state (FS4, FS5). Answered wins: a survey answered
    and then closed still reads Answered."""
    if any(r.get("submitted_at") for r in rows):
        return ANSWERED
    if link.get("replaced_at"):
        return CANCELLED
    if now >= link["expires_at"]:
        return EXPIRED
    return WAITING


async def _links(survey_store: Any, entity_type: str,
                 record_ids: list[str]) -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    """Every feedback link really given to someone for these records, with
    its answer rows. A link whose email never went is left out."""
    links = [l for l in await survey_store.links_for_records(cfg.PURPOSE, entity_type, record_ids)
             if not (l.get("data") or {}).get("unsent")]
    by_link: dict[str, list[dict[str, Any]]] = {}
    for row in await survey_store.answers_for_links([l["id"] for l in links]):
        by_link.setdefault(row["link_id"], []).append(row)
    return [(l, by_link.get(l["id"], [])) for l in links]


async def open_links(survey_store: Any, entity_type: str, record_id: str, who: dict[str, Any],
                     now: Optional[datetime] = None) -> list[dict[str, Any]]:
    """The feedback surveys this person still has to answer for this record,
    oldest first (FS4)."""
    now = now or _now()
    return [l for l, rows in await _links(survey_store, entity_type, [record_id])
            if same_person(l, who) and state_of(l, rows, now) == WAITING]


# --- why a survey went, in plain words (FS5) -----------------------------------------

_ORDINALS = ("", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth",
             "ninth", "tenth")


def why_words(link: dict[str, Any], viewer: dict[str, Any], settings: Any) -> str:
    data = link.get("data") or {}
    moment = data.get("moment") or ""
    if moment == cfg.MOMENT_ON_DEMAND:
        if link.get("created_by") and link["created_by"] == (viewer.get("userName") or ""):
            return "Sent by you"
        name = (data.get("sent_by_name") or "").strip()
        if data.get("sent_by") == MENTOR:
            return f"Sent by {name}" if name else "Sent by the mentor"
        if data.get("sent_by") == STAFF:
            return "Sent by staff"
        return "Sent by hand"
    if moment == cfg.MOMENT_SESSIONS:
        n = max(1, int(getattr(settings, "feedback_session_count", 3) or 3))
        return f"After the {_ORDINALS[n]} session" if n < len(_ORDINALS) else f"After session {n}"
    if moment == cfg.MOMENT_CLOSED:
        return "When the engagement closed"
    if moment == cfg.MOMENT_EVALUATION:
        return "After the evaluation"
    if moment == cfg.MOMENT_EVENT:
        return "After the event"
    return "Sent automatically"


# --- the list of surveys sent (FS5) ------------------------------------------------

def _stamp(at: Optional[datetime]) -> str:
    return at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S") if at else ""


async def sent_list(settings: Any, *, store: Any, survey_store: Any, engagement_ids: list[str],
                    viewer: dict[str, Any], responses: Optional[list[dict[str, Any]]] = None,
                    companies: Optional[dict[str, str]] = None,
                    now: Optional[datetime] = None) -> list[dict[str, Any]]:
    """Every feedback survey sent for these engagements, newest first.
    ``responses`` are the answers this viewer may read (``views.row_view``
    rows): an answered survey names its response when it is among them."""
    now = now or _now()
    if survey_store is None or not engagement_ids:
        return []
    pairs = await _links(survey_store, cfg.ENGAGEMENT, engagement_ids)
    sends = await store.sends_for_records(cfg.ENGAGEMENT, engagement_ids) if store is not None else []
    sent_at: dict[str, datetime] = {}
    reminders: dict[str, list[datetime]] = {}
    for row in sends:
        if row.get("outcome") != SENT or not row.get("link_id"):
            continue
        if row.get("moment") == cfg.MOMENT_REMINDER:
            reminders.setdefault(row["link_id"], []).append(row["updated_at"])
        else:
            sent_at[row["link_id"]] = row["updated_at"]
    by_answer = {(r.get("engagementId"), r.get("surveyKey"), str(r.get("submittedAt") or "")[:19]): r
                 for r in (responses or [])}
    out = []
    for link, rows in pairs:
        data = link.get("data") or {}
        state = state_of(link, rows, now)
        submitted = next((r["submitted_at"] for r in rows if r.get("submitted_at")), None)
        response = by_answer.get((link["record_id"], data.get("survey_key"), _stamp(submitted))) \
            if submitted else None
        out.append({
            "linkId": link["id"],
            "engagementId": link["record_id"],
            "company": (companies or {}).get(link["record_id"]) or link.get("display_name") or "",
            "sentAt": _iso(sent_at.get(link["id"]) or link["created_at"]),
            "toName": data.get("name") or "",
            "toAddress": data.get("email") or "",
            "survey": cfg.survey_title(data.get("survey_key") or ""),
            "why": why_words(link, viewer, settings),
            "state": state,
            "until": _iso(link["expires_at"]),
            "answeredAt": _iso(submitted),
            "cancelledAt": _iso(link.get("replaced_at")) if state == CANCELLED else None,
            "cancelReason": (sending.REPLACED_WORDS.get(data.get("replaced_by") or "", "")
                             if state == CANCELLED else ""),
            "responseId": (response or {}).get("id") or "",
            "reminders": [_iso(at) for at in sorted(reminders.get(link["id"], []))],
        })
    out.sort(key=lambda r: r["sentAt"] or "", reverse=True)
    return out


# --- the people who may be asked ---------------------------------------------------

ENGAGEMENT_SELECT = ("name,engagementStatus,clientOrganizationName,mentorProfileId,"
                     "mentorProfileName,primaryEngagementContactId")


async def engagement_people(client: Any, engagement_id: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The engagement and its client contacts as recipients, the primary
    first. Raises ``EspoError`` when the engagement cannot be read."""
    from core.espo import EspoError

    eng = await client.get(cfg.ENGAGEMENT, engagement_id, select=ENGAGEMENT_SELECT)
    primary = eng.get("primaryEngagementContactId") or ""
    ids = [primary] if primary else []
    try:
        related = await client.list_related(cfg.ENGAGEMENT, engagement_id, "engagementContacts",
                                            select="id", max_size=50)
    except EspoError as exc:
        log.warning("feedback: contacts of engagement %s not read: %s", engagement_id, exc)
        related = {}
    ids += [r["id"] for r in related.get("list", []) if r.get("id") and r["id"] != primary]
    # A former contact of the engagement is not offered a survey (#136, CD10).
    former = await sending.former_contacts(engagement_id)
    ids = [cid for cid in ids if cid not in former]
    people = []
    for cid in ids:
        who = await sending.contact_recipient(client, cid)
        who["primary"] = cid == primary
        people.append(who)
    return eng, people


async def _reason(settings: Any, store: Any, who: dict[str, Any], now: datetime) -> Optional[str]:
    """Why this person cannot be asked, as a screen says it; None when they
    can. The automatic and staff sends' own check (FS8)."""
    reason = await sending.skip_reason(settings, store, who, quiet=False, now=now, shared=False)
    if not reason:
        return None
    return render_text(sending.REASON_ON_SCREEN.get(reason, reason[:1].upper() + reason[1:])
                       .replace("the organization", "{{abbr}}"))


def _company(eng: dict[str, Any]) -> str:
    return eng.get("clientOrganizationName") or eng.get("name") or ""


# --- the email, exactly as it will go ------------------------------------------------

def _message(settings: Any, channel: Channel, *, survey_key: str, who: dict[str, Any],
             eng: dict[str, Any], url: str, note: str = "", note_slot: bool = False) -> dict[str, str]:
    if channel.kind == MENTOR:
        return fb_email.mentor_on_demand(
            org=settings.organization_name, first_name=who.get("firstName") or "",
            company=eng.get("clientOrganizationName") or "", link_url=url, note=note,
            signature_html=channel.signature_html, mentor_name=channel.user.get("name") or "",
            note_slot=note_slot)
    return sending._wording(
        settings, survey_key=survey_key, moment=cfg.MOMENT_ON_DEMAND, who=who,
        context={"mentorFirst": sending.mentor_first_name(eng),
                 "company": eng.get("clientOrganizationName") or ""}, url=url)


def _reminder(settings: Any, channel: Channel, *, link: dict[str, Any], sent: datetime,
              who: dict[str, Any], eng: dict[str, Any], url: str, note: str = "",
              note_slot: bool = False) -> dict[str, str]:
    survey_key = (link.get("data") or {}).get("survey_key") or cfg.SURVEY_MENTORING
    common = dict(org=settings.organization_name, first_name=who.get("firstName") or "",
                  company=eng.get("clientOrganizationName") or "", survey_key=survey_key,
                  sent_on=_local(settings, sent), open_until=_local(settings, link["expires_at"]),
                  link_url=url)
    if channel.kind == MENTOR:
        return fb_email.reminder_mentor(**common, note=note, signature_html=channel.signature_html,
                                        mentor_name=channel.user.get("name") or "",
                                        note_slot=note_slot)
    return fb_email.reminder_staff(**common, mentor_first=sending.mentor_first_name(eng))


# --- the questions, from the live definition (FS1) ---------------------------------

def _how(q: Any) -> str:
    """How a question is answered, in words."""
    t = q.type
    if t == "score":
        ends = f" (0: {q.low}, 10: {q.high})" if q.low and q.high else ""
        return f"A number from 0 to 10{ends}"
    if t == "scale":
        ends = f" (1: {q.low}, 5: {q.high})" if q.low and q.high else ""
        return f"A number from 1 to 5{ends}"
    if t == "yes_no":
        return "Yes or No"
    if t == "long_text":
        return "A few sentences, typed"
    if t == "single_choice":
        return "One of: " + ", ".join(q.options)
    if t == "multiple_choice":
        most = f"Up to {q.max} of: " if q.max else "Any of: "
        return most + ", ".join(q.options)
    if t == "number":
        return "A number"
    if t == "currency":
        return "An amount in dollars"
    return "A short answer, typed"


def survey_view(survey_key: str, surveys: dict[str, Any]) -> dict[str, Any]:
    """The survey as the client will see it: its questions in order, each
    with how it is answered and whether it is required, and the line about
    who reads the answers. Read from the live definition."""
    from surveys.definitions import latest

    from .purpose import WHO_READS

    survey = latest(surveys, survey_key)
    if survey is None:
        raise FlowError("The survey's questions could not be read on this system, so nothing "
                        "can be sent. Tell {{abbr}} staff.".replace("{{abbr}}", render_text("{{abbr}}")),
                        status=503)
    return {
        "key": survey.key, "title": render_text(survey.title),
        "introduction": render_text(survey.introduction),
        "whoReads": render_text(WHO_READS),
        "questions": [{"label": render_text(q.label), "type": q.type, "required": bool(q.required),
                       "how": render_text(_how(q))}
                      for s in survey.sections for q in s.questions],
    }


# --- the pop-up (FS1) -------------------------------------------------------------

def _stores(store: Any, survey_store: Any, surveys: Any) -> None:
    if store is None or survey_store is None or not surveys:
        raise FlowError(render_text(
            "Feedback surveys cannot be sent from this system: it has no database, or the "
            "survey's questions could not be read. Nothing was created. Tell {{abbr}} staff."),
            status=503)


def _survey_for(channel: Channel, survey_key: str) -> str:
    if channel.kind == MENTOR:
        return cfg.SURVEY_MENTORING
    if survey_key not in (cfg.SURVEY_MENTORING, cfg.SURVEY_EVALUATION):
        raise FlowError("Choose the mentoring or the evaluation survey.")
    return survey_key


def _open_view(settings: Any, link: dict[str, Any], sent: Optional[datetime], viewer: dict[str, Any],
               reminders: list[datetime]) -> dict[str, Any]:
    data = link.get("data") or {}
    return {"linkId": link["id"], "sentAt": _iso(sent or link["created_at"]),
            "until": _iso(link["expires_at"]), "why": why_words(link, viewer, settings),
            "survey": cfg.survey_title(data.get("survey_key") or ""),
            "toName": data.get("name") or "", "toAddress": data.get("email") or "",
            "reminders": [_iso(at) for at in sorted(reminders)]}


async def _send_times(store: Any, engagement_id: str) -> tuple[dict[str, datetime], dict[str, list[datetime]]]:
    sent: dict[str, datetime] = {}
    reminders: dict[str, list[datetime]] = {}
    for row in (await store.sends_for_records(cfg.ENGAGEMENT, [engagement_id]) if store else []):
        if row.get("outcome") != SENT or not row.get("link_id"):
            continue
        if row.get("moment") == cfg.MOMENT_REMINDER:
            reminders.setdefault(row["link_id"], []).append(row["updated_at"])
        else:
            sent[row["link_id"]] = row["updated_at"]
    return sent, reminders


async def _who_for_link(client: Any, link: dict[str, Any]) -> dict[str, Any]:
    """The person a link went to, at the address it went to, with what the
    CRM says about them now (opted out since, for one)."""
    data = link.get("data") or {}
    who = await sending.contact_recipient(client, data.get("contact_id") or "")
    who["email"] = data.get("email") or who.get("email") or ""
    who["name"] = who.get("name") or data.get("name") or ""
    if not who.get("firstName"):
        who["firstName"] = (who["name"].split(" ") or [""])[0]
    who.setdefault("primary", False)
    return who


async def preview(settings: Any, *, client: Any, store: Any, survey_store: Any, surveys: Any,
                  channel: Channel, engagement_id: str, survey_key: str = "",
                  link_id: str = "", now: Optional[datetime] = None) -> dict[str, Any]:
    """Everything the pop-up shows, and nothing made (FS1). With ``link_id``
    it is the pop-up for one survey already sent (its reminder)."""
    now = now or _now()
    survey_key = _survey_for(channel, survey_key or cfg.SURVEY_MENTORING)
    _stores(store, survey_store, surveys)
    eng, people = await engagement_people(client, engagement_id)
    pairs = await _links(survey_store, cfg.ENGAGEMENT, [engagement_id])
    sent, reminders = await _send_times(store, engagement_id)
    if link_id:
        link = next((l for l, _ in pairs if l["id"] == link_id), None)
        if link is None:
            raise FlowError("That survey is not on this engagement.", status=404)
        who = await _who_for_link(client, link)
        known = next((p for p in people if same_person(link, p)), None)
        who["primary"] = bool(known and known.get("primary"))
        people = [who]
    contacts = []
    for who in people:
        reason = await _reason(settings, store, who, now)
        waiting = [l for l, rows in pairs
                   if same_person(l, who) and state_of(l, rows, now) == WAITING]
        if link_id:
            waiting = [l for l in waiting if l["id"] == link_id]
        message = None
        if not reason:
            if waiting:
                newest = waiting[-1]
                filled = _reminder(settings, channel, link=newest,
                                   sent=sent.get(newest["id"]) or newest["created_at"], who=who,
                                   eng=eng, url=fb_email.PREVIEW_LINK, note_slot=True)
                kind = "reminder"
            else:
                filled = _message(settings, channel, survey_key=survey_key, who=who, eng=eng,
                                  url=fb_email.PREVIEW_LINK, note_slot=True)
                kind = "survey"
            message = {"kind": kind, "subject": filled["subject"],
                       "bodyHtml": fb_email.for_preview(filled["bodyHtml"])}
        contacts.append({
            "id": who.get("contactId") or "", "name": who.get("name") or "",
            "address": who.get("email") or "", "primary": bool(who.get("primary")),
            "reason": reason, "message": message,
            "open": [_open_view(settings, l, sent.get(l["id"]), channel.user,
                                reminders.get(l["id"], [])) for l in waiting],
        })
    default = next((c["id"] for c in contacts if not c["reason"]), "") \
        or (contacts[0]["id"] if contacts else "")
    key_for_view = ((next((l for l, _ in pairs if l["id"] == link_id), {}).get("data") or {})
                    .get("survey_key") if link_id else "") or survey_key
    return {
        "host": channel.kind,
        "engagementId": engagement_id,
        "company": _company(eng),
        "linkId": link_id,
        "survey": survey_view(key_for_view, surveys),
        "sending": {"available": not channel.unavailable, "reason": channel.unavailable,
                    "from": channel.mailbox},
        "note": {"allowed": channel.kind == MENTOR, "max": cfg.NOTE_MAX,
                 "slot": fb_email.NOTE_SLOT},
        "linkDays": int(getattr(settings, "feedback_link_days", 30) or 30),
        "contacts": contacts,
        "defaultContactId": default,
    }


# --- Send (FS3) ---------------------------------------------------------------------

def _clean_note(channel: Channel, note: str) -> str:
    note = (note or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if channel.kind != MENTOR:
        return ""
    if len(note) > cfg.NOTE_MAX:
        raise FlowError(f"Your note is {len(note)} characters long. The most a note can hold is "
                        f"{cfg.NOTE_MAX}. Shorten it, then press Send again. Nothing was sent.")
    return note


def _token(token: str) -> str:
    token = "".join(ch for ch in (token or "") if ch.isalnum() or ch in "-_")[:64]
    if len(token) < 8:
        raise FlowError("This window is out of date. Close it, open it again and press Send. "
                        "Nothing was sent.")
    return token


def _why_failed(exc: BaseException) -> str:
    """The reason an email did not go, in words fit for the person."""
    from comms.service import CommsError

    if isinstance(exc, CommsError):
        return str(exc).rstrip(".") + "."
    return "The mailbox could not be reached."


async def _already(store: Any, key: str, what: str) -> dict[str, Any]:
    row = await store.get(key) or {}
    if row.get("outcome") == SENT:
        return {"status": "sent", "already": True, "linkId": row.get("link_id") or ""}
    if row.get("outcome") == FAILED:
        raise FlowError(f"{what} could not be sent after three tries. Close this window, open "
                        "it again and try once more. Nothing was sent.", status=409)
    raise FlowError(f"{what} is still being sent. Wait a moment; this window closes when it "
                    "has gone.", status=409, code="busy")


def _open_words(view: dict[str, Any]) -> str:
    who = view.get("toName") or view.get("toAddress") or "this client"
    return (f"A survey sent to {who} has not been answered yet, so a second one was not sent. "
            "Send a reminder, which repeats the same link, or cancel that survey on the "
            "Feedback tab and then send a new one.")


async def send_now(settings: Any, *, client: Any, store: Any, survey_store: Any, surveys: Any,
                   channel: Channel, engagement_id: str, contact_id: str, survey_key: str = "",
                   note: str = "", token: str = "",
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """Make the link, send the email and record the send, together (FS3).
    Returns what the route logs and answers with. Raises ``FlowError`` with
    words for the person; ``EspoError`` when the engagement cannot be read."""
    now = now or _now()
    survey_key = _survey_for(channel, survey_key or cfg.SURVEY_MENTORING)
    _stores(store, survey_store, surveys)
    if channel.unavailable:
        raise FlowError(channel.unavailable + " Nothing was created.", status=503)
    note = _clean_note(channel, note)
    token = _token(token)
    if not contact_id:
        raise FlowError("Choose the client contact to ask. Nothing was sent.")
    eng, people = await engagement_people(client, engagement_id)
    who = next((p for p in people if p.get("contactId") == contact_id), None)
    if who is None:
        raise FlowError("That person is not a client contact on this engagement. Nothing was sent.")
    name = who.get("name") or "That contact"
    reason = await _reason(settings, store, who, now)
    if reason:
        raise FlowError(f"{name} cannot be asked: {reason[:1].lower() + reason[1:]}. "
                        "Nothing was sent.")
    key = sending.on_demand_key(token)
    # A second press of Send, or a retry after a lost answer, is this same
    # send: it is answered from the first one and never sends again.
    mine = await store.get(key)
    if mine and mine.get("outcome") == SENT:
        return {"status": "sent", "already": True, "linkId": mine.get("link_id") or ""}
    if mine and mine.get("outcome") == PENDING and mine["updated_at"] >= now - STALE_PENDING:
        return await _already(store, key, "This survey")
    waiting = await open_links(survey_store, cfg.ENGAGEMENT, engagement_id, who, now)
    if waiting:
        raise FlowError(_open_words({"toName": who.get("name"), "toAddress": who.get("email")}),
                        status=409, code="open")
    if not await store.claim(key, moment=cfg.MOMENT_ON_DEMAND, survey_key=survey_key,
                             entity_type=cfg.ENGAGEMENT, record_id=engagement_id,
                             email=who["email"], contact_id=who.get("contactId") or None,
                             created_by=channel.user.get("userName") or "", now=now):
        return await _already(store, key, "This survey")
    link = None
    try:
        link = await sending._make_link(
            settings, survey_store, surveys, survey_key=survey_key,
            moment=cfg.MOMENT_ON_DEMAND, entity_type=cfg.ENGAGEMENT, record_id=engagement_id,
            who=who, data={"engagement_id": engagement_id,
                           "mentor_profile_id": eng.get("mentorProfileId") or "",
                           "sent_by": channel.kind,
                           "sent_by_name": channel.user.get("name") or ""},
            display_name=_company(eng), created_by=channel.user.get("userName") or "", now=now)
        # Two windows pressing Send at the same moment: the earlier link
        # stands, this one is closed before any email goes (FS4).
        others = [l for l in await open_links(survey_store, cfg.ENGAGEMENT, engagement_id, who, now)
                  if l["id"] != link["id"]
                  and (l["created_at"], l["id"]) <= (link["created_at"], link["id"])]
        if others:
            await sending.discard_link(survey_store, link, now)
            await store.finish(key, FAILED, link_id=link["id"],
                               reason="another survey was sent first", now=now)
            raise FlowError(_open_words({"toName": who.get("name"), "toAddress": who.get("email")}),
                            status=409, code="open")
        filled = _message(settings, channel, survey_key=survey_key, who=who, eng=eng,
                          url=sending.link_url(settings.app_base_url, link["token"]), note=note)
        warning = await channel.send(who["email"], filled["subject"], filled["bodyHtml"])
    except FlowError:
        raise
    except Exception as exc:  # noqa: BLE001 — the person is told; nothing is left behind
        await sending.discard_link(survey_store, link, now)
        await store.finish(key, FAILED, link_id=link["id"] if link else None,
                           reason=str(exc)[:500], now=now)
        log.warning("feedback %s: send by hand failed: %s", key, exc)
        raise FlowError(
            f"The email to {name} was not sent. {_why_failed(exc)} No survey is out: the link "
            "was closed and nothing counts as sent. Press Send to try again.",
            status=502, code="failed") from exc
    await store.finish(key, SENT, link_id=link["id"], now=now)
    log.info("feedback %s: %s sent by hand by %s (link %s)", key, survey_key,
             channel.user.get("userName"), link["id"])
    return {"status": "sent", "already": False, "linkId": link["id"], "surveyKey": survey_key,
            "toName": who.get("name") or "", "toAddress": who["email"],
            "contactId": who.get("contactId") or "", "note": note,
            "until": _iso(link["expires_at"]), "warning": warning or ""}


# --- a reminder and a cancel (FS4, FS5) -------------------------------------------------

async def _waiting_link(survey_store: Any, engagement_id: str, link_id: str, now: datetime,
                        doing: str) -> dict[str, Any]:
    pairs = await _links(survey_store, cfg.ENGAGEMENT, [engagement_id])
    found = next(((l, rows) for l, rows in pairs if l["id"] == link_id), None)
    if found is None:
        raise FlowError("That survey is not on this engagement.", status=404)
    link, rows = found
    state = state_of(link, rows, now)
    if state != WAITING:
        said = {ANSWERED: "has been answered", CANCELLED: "was cancelled",
                EXPIRED: "has expired"}[state]
        raise FlowError(f"That survey {said}, so {doing}. Reload the Feedback tab to see it "
                        "as it is now.", status=409, code="closed")
    return link


async def remind(settings: Any, *, client: Any, store: Any, survey_store: Any, surveys: Any,
                 channel: Channel, engagement_id: str, link_id: str, note: str = "",
                 token: str = "", now: Optional[datetime] = None) -> dict[str, Any]:
    """Email the same link again (FS4). Recorded as a ``feedback_send`` row
    with the moment ``Reminder``; no link is made."""
    now = now or _now()
    _stores(store, survey_store, surveys)
    if channel.unavailable:
        raise FlowError(channel.unavailable + " No reminder was sent.", status=503)
    note = _clean_note(channel, note)
    token = _token(token)
    link = await _waiting_link(survey_store, engagement_id, link_id, now, "no reminder was sent")
    eng = await client.get(cfg.ENGAGEMENT, engagement_id, select=ENGAGEMENT_SELECT)
    who = await _who_for_link(client, link)
    name = who.get("name") or "That contact"
    reason = await _reason(settings, store, who, now)
    if reason:
        raise FlowError(f"{name} cannot be sent a reminder: {reason[:1].lower() + reason[1:]}. "
                        "No reminder was sent.")
    key = f"remind:{link_id}:{token}"
    data = link.get("data") or {}
    if not await store.claim(key, moment=cfg.MOMENT_REMINDER,
                             survey_key=data.get("survey_key") or cfg.SURVEY_MENTORING,
                             entity_type=cfg.ENGAGEMENT, record_id=engagement_id,
                             email=who["email"], contact_id=who.get("contactId") or None,
                             created_by=channel.user.get("userName") or "", now=now):
        return await _already(store, key, "This reminder")
    sent, _ = await _send_times(store, engagement_id)
    try:
        filled = _reminder(settings, channel, link=link,
                           sent=sent.get(link_id) or link["created_at"], who=who, eng=eng,
                           url=sending.link_url(settings.app_base_url, link["token"]), note=note)
        warning = await channel.send(who["email"], filled["subject"], filled["bodyHtml"])
    except Exception as exc:  # noqa: BLE001
        await store.finish(key, FAILED, link_id=link_id, reason=str(exc)[:500], now=now)
        log.warning("feedback %s: reminder failed: %s", key, exc)
        raise FlowError(
            f"The reminder to {name} was not sent. {_why_failed(exc)} The survey is still open "
            "and unchanged. Press Send a reminder to try again.",
            status=502, code="failed") from exc
    await store.finish(key, SENT, link_id=link_id, now=now)
    return {"status": "sent", "already": False, "linkId": link_id,
            "surveyKey": data.get("survey_key") or "", "toName": who.get("name") or "",
            "toAddress": who["email"], "contactId": who.get("contactId") or "", "note": note,
            "until": _iso(link["expires_at"]), "warning": warning or ""}


async def cancel(settings: Any, *, survey_store: Any, engagement_id: str, link_id: str,
                 now: Optional[datetime] = None) -> dict[str, Any]:
    """Close a waiting survey's link (FS5): the client's page becomes the
    engine's "no longer valid" page, and a new survey may be sent."""
    now = now or _now()
    if survey_store is None:
        raise FlowError(render_text("Surveys cannot be cancelled on this system: it has no "
                                    "database. Tell {{abbr}} staff."), status=503)
    link = await _waiting_link(survey_store, engagement_id, link_id, now, "there is nothing to cancel")
    await survey_store.end_link(link_id, now)
    data = link.get("data") or {}
    return {"linkId": link_id, "surveyKey": data.get("survey_key") or "",
            "toName": data.get("name") or "", "toAddress": data.get("email") or "",
            "contactId": data.get("contact_id") or ""}
