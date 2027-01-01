"""The mentor's side of a client's link (#158, prds/158-resources-design-plan.md,
task 8; RS13, RS14, RS19, RS21): what Client Management's Resources tab shows,
*Send resources link* and *Switch off link*, and what a client or a member
opened.

* **The email goes as client mail goes**: from the mentor's own mailbox,
  through ``comms.service.send_message``. Its words are the CRM's email
  template :data:`TEMPLATE`; the pop-up shows them before anything is made
  (:func:`preview`), and :func:`send` refuses if they, or the link they
  replace, changed since (``mark``).
* **The secret of the link is made here and goes into that one email.** The
  central system gets its hash. The CRM's copies of the email are written
  without it (:class:`_Hiding`), no answer to the page carries it, and it is
  never logged.
* **The client is named to the central system by record ids**, never by name.
  Their names are read here, from this chapter's CRM.
* Who may do this is the caller's to have settled, by reading the engagement
  as the member.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import logging
import re
import secrets
import time
from datetime import date, datetime, timezone
from typing import Any, Mapping, Optional

from comms.released_templates import wording
from core.branding import render_text
from core.espo import EspoError

from . import client as page
from . import service
from .service import Refused

log = logging.getLogger("cbm_intake.resources")

TAB = "Resources"
ACT_SENT = "Resources Link Sent"
ACT_OFF = "Resources Link Switched Off"

# --- the email (a named template: comms/template_editor.named_templates) ------------------------

TEMPLATE = "ClientResourcesLink"
LINK_TOKEN = "resourcesLink"
SUBJECT = "Resources for your business from [[orgName]]"
BODY = "".join(f"<p>{p}</p>" for p in (
    "Hello [[firstName]],",
    "Here is your own link to the guides, templates and videos that [[orgName]] keeps for small businesses. "
    "You can search them, open and download what helps you, and tell us when something in them is wrong.",
    '<a href="[[resourcesLink]]">Open your resources</a>',
    "If the link does not open, copy this address into your browser:<br>[[resourcesLink]]",
    "The link is yours alone and needs no password, so please do not pass it on. It works while we are "
    "working together, and for a time after that.",
    "If you are not sure where to start, tell me what you are working on and I will point you to something useful.",
))

# The network's approved wording, where this release carries it (#179).
SUBJECT, BODY = wording(TEMPLATE, SUBJECT, BODY)

_TOKEN = re.compile(r"\[\[\s*([A-Za-z0-9_]+)\s*\]\]")

NO_EMAIL = ("Email cannot be sent from the {{abbr}} applications on this system, so a link cannot be sent. "
            "Tell {{abbr}} staff.")
NO_MAILBOX = ("Your profile has no {{abbr}} email address, so a link cannot be sent from your mailbox. "
              "Ask {{abbr}} staff to add one.")
NO_TEMPLATE = (f"The email template {TEMPLATE} is not in the CRM, or your sign-in may not read it, so a link "
               "cannot be sent. Tell {{abbr}} staff.")
NOT_SENT = ("The email was not sent, so the new link was switched off. {why}")


async def _template(client: Any, settings: Any) -> tuple[Any, str]:
    """The template's id, and the client that may read it: the member's own,
    else the organization's."""
    for c in (client, page.crm(settings)):
        try:
            rows = (await c.list("EmailTemplate", where=[
                {"type": "equals", "attribute": "name", "value": TEMPLATE}], select="id,name", max_size=1)).get("list")
        except EspoError as exc:
            log.info("resources: the email template was not read (%s)", type(exc).__name__)
            continue
        if rows:
            return c, rows[0]["id"]
    raise Refused(409, render_text(NO_TEMPLATE))


async def _words(settings: Any, client: Any, user: Mapping[str, Any], engagement_id: str,
                 who: Mapping[str, Any]) -> dict[str, Any]:
    """The email's words, with the link's place still marked."""
    from comms import service as comms_service
    from comms.templates import parse_template

    reader, template_id = await _template(client, settings)
    out = await parse_template(reader, template_id, parent_type="CEngagement", parent_id=engagement_id,
                               email_address=who["email"])
    values = {"firstName": who.get("firstName") or who.get("name") or "", "mentorName": user.get("name") or "",
              "orgName": render_text("{{org}}"), "orgAbbr": render_text("{{abbr}}")}
    unknown: list[str] = []

    def fill(text: str, escape: Any) -> str:
        def one(m: re.Match[str]) -> str:
            if m[1] == LINK_TOKEN:
                return f"[[{LINK_TOKEN}]]"
            if m[1] not in values:
                unknown.append(m[0])
                return m[0]
            return escape(values[m[1]])
        return _TOKEN.sub(one, text)

    subject, body = fill(out["subject"], str), fill(out["bodyHtml"], html.escape)
    if f"[[{LINK_TOKEN}]]" not in body or LINK_TOKEN in subject:
        raise Refused(409, render_text(f"The email template {TEMPLATE} must hold [[{LINK_TOKEN}]] in its text, where "
                                       "the client's link goes. Ask {{abbr}} staff to put it back."))
    if unknown:
        raise Refused(409, render_text(f"The email template {TEMPLATE} holds {unknown[0]}, which nothing fills in. "
                                       "Ask {{abbr}} staff to correct it."))
    signature = await comms_service.user_signature(client, user["userId"])
    body += signature or f"<p>{html.escape(user.get('name') or '')}<br>{html.escape(values['orgName'])}</p>"
    return {"subject": subject, "bodyHtml": body, "blank": out.get("leftoverTokens") or []}


def _with_link(body: str, address: str) -> str:
    return body.replace(f"[[{LINK_TOKEN}]]", html.escape(address, quote=True))


# --- the people a link may go to ----------------------------------------------------------------


async def _people(settings: Any, client: Any, engagement_id: str) -> list[dict[str, Any]]:
    """The engagement's client contacts, the primary first, each with why it
    cannot be sent a link, if it cannot: the checks a feedback survey sent by
    a mentor takes (``feedback.sending.skip_reason``)."""
    from feedback import flow, sending

    _, people = await flow.engagement_people(client, engagement_id)
    now = datetime.now(timezone.utc)
    for p in people:
        why = await sending.skip_reason(settings, None, p, quiet=False, now=now, shared=False)
        p["reason"] = render_text(sending.REASON_ON_SCREEN.get(why, why).replace(
            "the organization", "{{abbr}}")) if why else ""
    return people


async def _member_ask(settings: Any, user: Mapping[str, Any], endpoint: str, body: Mapping[str, Any],
                      **ids: str) -> dict[str, Any]:
    return await service.ask(settings, user, endpoint, body, committee=False, **ids)


async def _links(settings: Any, user: Mapping[str, Any], engagement_id: str) -> list[dict[str, Any]]:
    return (await _member_ask(settings, user, "resource_links", {"engagementId": engagement_id})).get("links") or []


def _now_on(links: list[dict[str, Any]], contact_id: str) -> list[dict[str, Any]]:
    """The links to one person that a new one would stop."""
    return [x for x in links if x.get("contactId") == contact_id and x.get("status") != "off"]


def _mark(message: Mapping[str, Any], address: str, stops: list[dict[str, Any]]) -> str:
    """What the member was shown, in short: the words, the address, and the
    link that stops."""
    parts = [message["subject"], message["bodyHtml"], address, *(x["id"] for x in stops)]
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


# --- the tab ------------------------------------------------------------------------------------


async def _names(client: Any, ids: list[str]) -> dict[str, str]:
    """The Contacts' names, read as the member."""
    async def one(i: str) -> tuple[str, str]:
        try:
            return i, str((await client.get("Contact", i, select="name")).get("name") or "")
        except EspoError:
            return i, ""
    return dict(await asyncio.gather(*(one(i) for i in ids[:50])))


async def tab(settings: Any, client: Any, user: Mapping[str, Any], engagement_id: str) -> dict[str, Any]:
    """The links sent to this client, newest first, and what they opened."""
    eng, links, opened = await asyncio.gather(
        client.get(page.ENGAGEMENT, engagement_id, select=page.CLOSE_SELECT),
        _links(settings, user, engagement_id),
        _member_ask(settings, user, "resource_access_client", {"engagementId": engagement_id}))
    rows = opened.get("accesses") or []
    ends = page.last_day(eng, settings)
    today = datetime.now(timezone.utc).date()
    contacts, members = await asyncio.gather(
        _names(client, sorted({x["contactId"] for x in links} | {a["personId"] for a in rows if a.get("personId")})),
        service.member_names(settings, [x.get(k) or "" for x in links for k in ("sentByUserId", "offByUserId")]))

    def member(user_id: Any) -> str:
        return "you" if user_id == user.get("userId") else members.get(user_id or "") or "another member"

    return {
        "graceDays": max(0, settings.resources_client_grace_days),
        "links": [{
            "id": x["id"], "to": contacts.get(x["contactId"]) or "A former contact", "sentAt": x["sentAt"],
            "sentBy": member(x.get("sentByUserId")),
            # The engagement as it is now decides, not the day last kept with the link.
            "state": _state(x, ends, today), "until": ends.isoformat() if ends else None,
            "offAt": x.get("offAt"), "offBy": member(x.get("offByUserId")) if x.get("offAt") else "",
            "lastOpenedAt": x.get("lastOpenedAt")} for x in links],
        "opened": [{**_opened(a), "who": contacts.get(a.get("personId") or "") or "A former contact"} for a in rows]}


def _state(link: Mapping[str, Any], ends: Optional[date], today: date) -> str:
    if link.get("status") == "off":
        return "replaced" if link.get("offReason") == "replaced" else "off"
    return "expired" if ends and ends < today else "on"


def _opened(a: Mapping[str, Any]) -> dict[str, Any]:
    return {k: a.get(k) for k in ("at", "action", "title", "version")}


async def member_opened(settings: Any, user: Mapping[str, Any], user_id: str) -> list[dict[str, Any]]:
    """What one member opened, newest first (RS21), for their Mentor
    Administration record."""
    answer = await _member_ask(settings, user, "resource_access_member", {"userId": user_id})
    return [_opened(a) for a in answer.get("accesses") or []]


# --- sending --------------------------------------------------------------------------------------


async def _ready(settings: Any, client: Any, user: Mapping[str, Any], engagement_id: str) -> Optional[date]:
    """Refuse, in words, a send that cannot work. Answers the last day a link
    would work, if the engagement has closed."""
    from comms import service as comms_service
    from sessions import service as sessions_service

    ends = page.last_day(await client.get(page.ENGAGEMENT, engagement_id, select=page.CLOSE_SELECT), settings)
    if ends and ends < datetime.now(timezone.utc).date():
        days = max(0, settings.resources_client_grace_days)
        raise Refused(409, f"This engagement is closed. A client's link works for {days} {'day' if days == 1 else 'days'} "
                           "after the close, and that time has passed, so a new link would not open.")
    if not settings.gmail_sync or comms_service.get_store(settings) is None:
        raise Refused(409, render_text(NO_EMAIL))
    if not await sessions_service.resolve_user_mailbox(client, user["userId"]):
        raise Refused(409, render_text(NO_MAILBOX))
    return ends


async def preview(settings: Any, client: Any, user: Mapping[str, Any], engagement_id: str,
                  contact_id: str = "") -> dict[str, Any]:
    """Everything the *Send resources link* pop-up shows. It makes nothing."""
    ends = await _ready(settings, client, user, engagement_id)
    people, links = await asyncio.gather(_people(settings, client, engagement_id), _links(settings, user, engagement_id))
    able = [p for p in people if not p["reason"]]
    chosen = next((p for p in able if p["contactId"] == contact_id), able[0] if able else None)
    out: dict[str, Any] = {
        "until": ends.isoformat() if ends else None, "graceDays": max(0, settings.resources_client_grace_days),
        "contacts": [{"id": p["contactId"], "name": p["name"], "address": p["email"], "primary": p["primary"],
                      "reason": p["reason"]} for p in people],
        "chosen": chosen["contactId"] if chosen else "", "message": None, "stops": []}
    if chosen:
        message = await _words(settings, client, user, engagement_id, chosen)
        stops = _now_on(links, chosen["contactId"])
        out["message"] = {"subject": message["subject"], "blank": message["blank"],
                          "bodyHtml": _with_link(message["bodyHtml"], page_address(settings, "…"))}
        out["stops"] = [{"sentAt": x["sentAt"]} for x in stops]
        out["mark"] = _mark(message, chosen["email"], stops)
    return out


def page_address(settings: Any, secret: str) -> str:
    return f"{settings.app_base_url.rstrip('/')}{page.PATH}{secret}"


class _Hiding:
    """A CRM client that writes everything but the link's secret: the CRM's
    copies of the email are read by everyone who can open the record."""

    def __init__(self, inner: Any, secret: str) -> None:
        self._inner, self._secret = inner, secret

    def _clean(self, v: Any) -> Any:
        if isinstance(v, str):
            return v.replace(self._secret, "(hidden)")
        if isinstance(v, dict):
            return {k: self._clean(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return type(v)(self._clean(x) for x in v)
        return v

    def __getattr__(self, name: str) -> Any:
        found = getattr(self._inner, name)
        if not callable(found):
            return found
        return lambda *a, **kw: found(*self._clean(a), **self._clean(kw))


async def _email(settings: Any, client: Any, user: Mapping[str, Any], cfg: Any, engagement_id: str, gmail: Any,
                 to: str, message: Mapping[str, Any], secret: str) -> str:
    """Send it, as every email a mentor sends a client goes. Answers words for
    what was left undone, or ""."""
    from comms import service as comms_service

    result = await comms_service.send_message(
        settings=settings, api_client=_Hiding(page.crm(settings), secret), store=comms_service.get_store(settings),
        gmail=gmail, cfg=cfg, parent_id=engagement_id, user=dict(user), to=[to], subject=message["subject"],
        body_html=_with_link(message["bodyHtml"], page_address(settings, secret)),
        allow_unknown_recipients=True, user_client=_Hiding(client, secret))
    notes = []
    if not (result.get("writeBack") or {}).get("ok", True):
        notes.append("The email was sent, but recording it in the CRM failed.")
    if result.get("ingestWarning"):
        notes.append(result["ingestWarning"])
    return " ".join(notes)


#: One send at a time for an engagement, and what each press answered, so that
#: a second press of Send is the first one.
_locks: dict[str, asyncio.Lock] = {}
_pressed: dict[str, tuple[float, dict[str, Any]]] = {}


async def send(settings: Any, client: Any, user: Mapping[str, Any], cfg: Any, engagement_id: str, *,
               contact_id: str, mark: str, press: str) -> dict[str, Any]:
    """Make a link, record its hash, and email it. The earlier link to the
    same person stops. If the email does not go, the new link is switched off:
    no link is left that nobody was given."""
    if len(_locks) > 1000:
        _locks.clear()
    async with _locks.setdefault(engagement_id, asyncio.Lock()):
        now = time.monotonic()
        for k in [k for k, (until, _) in _pressed.items() if until < now]:
            del _pressed[k]
        key = f"{user['userId']}|{engagement_id}|{press}"
        if press and key in _pressed:
            return {**_pressed[key][1], "already": True}
        result = await _send_once(settings, client, user, cfg, engagement_id, contact_id, mark)
        if press:
            _pressed[key] = (now + 900, result)
        return result


async def _send_once(settings: Any, client: Any, user: Mapping[str, Any], cfg: Any, engagement_id: str,
                     contact_id: str, mark: str) -> dict[str, Any]:
    from comms import service as comms_service
    from sessions import service as sessions_service

    ends = await _ready(settings, client, user, engagement_id)
    people, links = await asyncio.gather(_people(settings, client, engagement_id), _links(settings, user, engagement_id))
    who = next((p for p in people if p["contactId"] == contact_id), None)
    if who is None:
        raise Refused(400, "Choose one of this client's contacts.")
    if who["reason"]:
        raise Refused(409, f"{who['name']} cannot be sent a link: {who['reason']}.")
    message = await _words(settings, client, user, engagement_id, who)
    stops = _now_on(links, contact_id)
    if not secrets.compare_digest(_mark(message, who["email"], stops), mark):
        raise Refused(409, "Something changed since this window was opened: the email's words, the client's address "
                           "or the link that is on. Close this window and open it again to see what will be sent.")
    try:
        gmail = await comms_service.gmail_for_user(settings, client, dict(user))
    except comms_service.CommsError as exc:
        raise Refused(409, str(exc)) from None
    secret = secrets.token_urlsafe(32)
    try:
        link = (await service.ask(settings, user, "resource_link_new", {
            "engagementId": engagement_id, "contactId": contact_id, "tokenHash": page.digest(secret),
            "expiresOn": ends.isoformat() if ends else None}, committee=False, named=True)).get("link") or {}
        try:
            warning = await _email(settings, client, user, cfg, engagement_id, gmail, who["email"], message, secret)
        except Exception as exc:  # noqa: BLE001 — whatever the cause, the link must not stay on
            log.warning("resources: a client's link was not emailed (%s)", type(exc).__name__)
            why = str(exc) if isinstance(exc, comms_service.CommsError) and secret not in str(exc) else "Try again."
            words = NOT_SENT.format(why=why)
            if stops:
                words += f" The earlier link to {who['name']} has stopped too, so send a new one when you can."
            try:
                await service.ask(settings, user, "resource_link_off", {}, committee=False, named=True,
                                  link_id=str(link.get("id") or ""))
            except Refused:
                words = ("The email was not sent, and the new link could not be switched off. Nobody was given it. "
                         f"Switch it off in the list of links. {why}")
            raise Refused(502, words) from None
    finally:
        close = getattr(gmail, "aclose", None)
        if close is not None:
            await close()
    await sessions_service.touch_last_contact(cfg, client, engagement_id, datetime.now(timezone.utc))
    return {"linkId": link.get("id"), "toName": who["name"], "toAddress": who["email"], "warning": warning,
            "until": ends.isoformat() if ends else None, "stopped": [x["sentAt"] for x in stops]}


async def switch_off(settings: Any, client: Any, user: Mapping[str, Any], engagement_id: str, link_id: str
                     ) -> dict[str, Any]:
    """Stop one of this engagement's links at once (RS19)."""
    link = next((x for x in await _links(settings, user, engagement_id) if x["id"] == link_id), None)
    if link is None:
        raise Refused(404, "There is no such link on this engagement.")
    name = (await _names(client, [link["contactId"]])).get(link["contactId"]) or "a former contact"
    if link["status"] == "off":
        return {"toName": name, "sentAt": link["sentAt"], "already": True}
    await service.ask(settings, user, "resource_link_off", {}, committee=False, named=True, link_id=link_id)
    return {"toName": name, "sentAt": link["sentAt"], "was": link["status"]}
