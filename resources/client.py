"""The client's page (#158, prds/158-resources-design-plan.md, task 8; RS2,
RS14, RS19): what a client sees who opened the link their mentor sent.

    GET  /resources/c/{secret}      the page; its script moves the secret out
    GET  /resources/c/              of the address and behind the #
    POST /resources/api/client/…    everything the page asks for

Behind ``RESOURCES`` and ``RESOURCES_CLIENT_LINKS``, both read per request;
off, every address answers 404.

**The link's secret** is in the email and in the client's browser. This side
hashes it and forgets it: the page sends it in a request's body, under a name
that begins ``secret`` (a defect report hides every such value), and
:class:`_NoSecret` keeps the one address that carries it out of the web log.

**Every request asks again whether the link works** (:func:`gate`): the
central system knows whether it was switched off, and only this chapter's CRM
knows whether the engagement closed (RS14).

**The client's name never reaches the central system.** A request names the client by the link's hash alone, and :func:`unnamed`
takes the client's name out of the two texts a client can type.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import date, timedelta
from html import escape
from pathlib import Path
from typing import Any, Mapping, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from core.branding import render_page
from core.config import get_settings
from core.engagement_close import CLOSED_STATUSES, ENGAGEMENT
from core.espo import DryRunEspoClient, EspoClient, EspoError, is_not_found

from . import service
from .service import Refused

log = logging.getLogger("cbm_intake.resources")

PAGE = Path(__file__).resolve().parent / "frontend" / "client" / "index.html"
PATH = "/resources/c/"
DOWN = "Resources are unavailable for the moment. Try again in a few minutes."

#: What the page says of a link that does not open, by its state. An unknown
#: link is told nothing that a stranger could learn from.
CLOSED = {
    "unknown": ("This link does not open anything", "Check that you copied the whole address from the email."),
    "off": ("This link has been switched off",
            "It no longer opens the resources. Your mentor can send you a new one."),
    "replaced": ("This link was replaced by a newer one",
                 "Your mentor sent you a new link, and this one stopped then. Open the link in the latest email."),
    "expired": ("This link has ended",
                "It worked for a time after your mentoring closed, and that time has passed."),
}
#: How the central system begins its words about a link it refuses. Its other
#: 403, a suspended chapter, is not the client's business.
_ABOUT_THE_LINK = "This link"

_SECRET = re.compile(r"[A-Za-z0-9_-]{20,128}")
_RESOURCE = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MAX_BODY = 16 * 1024
#: Unknown links one address may try before it waits.
TRIES, TRIES_SECONDS = 20, 300


class _NoSecret(logging.Filter):
    """The web server writes the address of every request to its log; the
    secret of a client's link is taken out first."""

    _at = re.compile(re.escape(PATH) + r"[^/?#\s\"]+")

    def filter(self, record: logging.LogRecord) -> bool:
        def clean(v: Any) -> Any:
            return self._at.sub(PATH + "(hidden)", v) if isinstance(v, str) else v

        record.msg = clean(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(clean(a) for a in record.args)
        return True


logging.getLogger("uvicorn.access").addFilter(_NoSecret())


def digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


async def offered(settings: Any) -> bool:
    return bool(settings.resources_client_links) and await service.offered(settings)


def crm(settings: Any) -> Any:
    """The CRM under the organization's key: a client has no sign-in."""
    if settings.espo_dry_run or not settings.espo_api_key:
        return DryRunEspoClient()
    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


# --- how long a link works (RS14) -------------------------------------------------------------


#: What :func:`last_day` reads of an engagement.
CLOSE_SELECT = "engagementStatus,closeDate,modifiedAt"


def last_day(engagement: Mapping[str, Any], settings: Any) -> Optional[date]:
    """The last day a link for this engagement works; None while it is open.
    Closed with no close date, it counts from its last change, as feedback
    surveys do."""
    if engagement.get("engagementStatus") not in CLOSED_STATUSES:
        return None
    closed = str(engagement.get("closeDate") or engagement.get("modifiedAt") or "")[:10]
    return date.fromisoformat(closed) + timedelta(days=max(0, settings.resources_client_grace_days))


# --- the client's name stays here ---------------------------------------------------------------


_names: dict[tuple[str, str], tuple[float, list[re.Pattern[str]]]] = {}


async def _known_as(settings: Any, link: Mapping[str, Any]) -> list[re.Pattern[str]]:
    """What would name this client in a text: the Contact's name, addresses and
    phone, and the company's. Kept ten minutes in memory."""
    key = (link["engagementId"], link["contactId"])
    kept = _names.get(key)
    if kept and kept[0] > time.monotonic():
        return kept[1]
    client = crm(settings)
    person, eng = await asyncio.gather(
        client.get("Contact", key[1], select="name,firstName,lastName,emailAddress,phoneNumber"),
        client.get(ENGAGEMENT, key[0], select="clientOrganizationName"))
    whole = [person.get("name"), person.get("emailAddress"), eng.get("clientOrganizationName")]
    out = [re.compile(rf"(?<!\w){re.escape(w.strip())}(?!\w)", re.I) for w in whole if (w or "").strip()]
    # One name alone is often a word too (Will, Page), so its capital counts.
    out += [re.compile(rf"(?<!\w)(?:{re.escape(w)}|{re.escape(w.upper())})(?!\w)")
            for w in ((person.get(k) or "").strip() for k in ("firstName", "lastName")) if len(w) > 1]
    digits = re.sub(r"\D", "", person.get("phoneNumber") or "")[-10:]
    if len(digits) >= 7:
        out.append(re.compile(r"(?<!\d)\+?1?\D{0,3}" + r"\D{0,3}".join(digits) + r"(?!\d)"))
    if len(_names) > 1000:
        _names.clear()
    _names[key] = (time.monotonic() + 600, out)
    return out


async def unnamed(settings: Any, link: Mapping[str, Any], text: str, instead: str) -> str:
    """``text`` without what names the client. When this chapter's CRM cannot
    say who the client is, the text goes nowhere."""
    if not text.strip():
        return ""
    try:
        for pattern in await _known_as(settings, link):
            text = pattern.sub(instead, text)
    except EspoError as exc:
        log.warning("resources: a client's text was not sent, because their name was not read (%s)",
                    type(exc).__name__)
        raise Refused(503, DOWN) from None
    return text


# --- the gate ------------------------------------------------------------------------------------


@dataclass
class Visit:
    """One request from the client's page."""

    settings: Any
    body: dict[str, Any]
    hash: str
    #: open, or a key of :data:`CLOSED`.
    state: str
    link: dict[str, Any]


async def _send(settings: Any, endpoint: str, sent: Mapping[str, Any], **ids: str) -> dict[str, Any]:
    """As ``service.send``, with words for a client: nothing of this chapter's
    or the central system's own affairs."""
    try:
        return await service.send(settings, endpoint, sent, **ids)
    except Refused as exc:
        if exc.status >= 500 or (exc.status == 403 and not exc.detail.startswith(_ABOUT_THE_LINK)):
            raise Refused(503, DOWN) from None
        raise


async def ask(v: Visit, endpoint: str, body: Optional[Mapping[str, Any]] = None, **ids: str) -> dict[str, Any]:
    """One question for the client, named by the hash of their link and by
    nothing else."""
    if not all(_RESOURCE.fullmatch(i) for i in ids.values()):
        raise Refused(404, service.NOT_FOUND)
    return await _send(v.settings, endpoint, {**(body or {}), "person": {"kind": "client", "linkHash": v.hash}}, **ids)


async def gate(settings: Any, secret: Any) -> tuple[str, dict[str, Any], str]:
    """The link's state, its record and its hash. The central system is told
    the last day whenever it changed, so it refuses the link by itself too."""
    if not isinstance(secret, str) or not _SECRET.fullmatch(secret):
        return "unknown", {}, ""
    mark = digest(secret)
    try:
        link = (await _send(settings, "resource_link_check", {"linkHash": mark})).get("link") or {}
    except Refused as exc:
        if exc.status == 403:
            return "unknown", {}, mark
        raise
    if link.get("status") == "off":
        return "replaced" if link.get("offReason") == "replaced" else "off", link, mark
    try:
        ends = last_day(await crm(settings).get(ENGAGEMENT, link["engagementId"], select=CLOSE_SELECT), settings)
    except EspoError as exc:
        if is_not_found(exc):
            return "expired", link, mark
        log.warning("resources: an engagement was not read for a client's link (%s)", type(exc).__name__)
        raise Refused(503, DOWN) from None
    except (KeyError, ValueError) as exc:
        log.warning("resources: a client's link could not be dated (%s)", type(exc).__name__)
        raise Refused(503, DOWN) from None
    day = ends.isoformat() if ends else None
    if day != link.get("expiresOn"):
        link = (await _send(settings, "resource_link_check", {"linkHash": mark, "expiresOn": day})).get("link") or {}
    status = link.get("status")
    return "open" if status == "active" else "expired" if status == "expired" else "off", link, mark


_tried: dict[str, list[float]] = {}


def _tries(request: Request) -> list[float]:
    """When this address last tried links that are not known."""
    ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
          or (request.client.host if request.client else "?"))
    if len(_tried) > 5000:
        _tried.clear()
    now = time.monotonic()
    _tried[ip] = [t for t in _tried.get(ip, []) if now - t < TRIES_SECONDS]
    return _tried[ip]


async def _body(request: Request) -> dict[str, Any]:
    raw = bytearray()
    async for piece in request.stream():
        raw += piece
        if len(raw) > MAX_BODY:
            raise HTTPException(status_code=413, detail="That is too long to send.")
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="The request could not be read. Try again.")
    return body


async def _visit(request: Request, *, closed: bool = False) -> Visit:
    """Who asks and whether their link opens. ``closed``: answer a link that
    does not open too, for the page that says so."""
    settings = get_settings()
    if not await offered(settings):
        raise HTTPException(status_code=404, detail=service.OFF)
    tries = _tries(request)
    if len(tries) >= TRIES:
        raise HTTPException(status_code=429, detail="Too many links that do not open were tried from here. "
                                                    "Wait five minutes, then try again.")
    body = await _body(request)
    state, link, mark = await _told(gate(settings, body.get("secretLink")))
    if state == "unknown":
        tries.append(time.monotonic())
    if state != "open" and not closed:
        raise HTTPException(status_code=403, detail=CLOSED[state][0] + ".")
    return Visit(settings, body, mark, state, link)


async def _told(work: Any) -> Any:
    try:
        return await work
    except Refused as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from None


# --- what the page is given ------------------------------------------------------------------------


_CARD = ("id", "title", "description", "category", "type", "size", "rating", "version", "publishedAt")
_WHOLE = _CARD + ("summary", "yourStars", "yourFlags", "versions")


def _only(row: Mapping[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    return {n: row.get(n) for n in names}


# Listed by ``resources.router``, whose router the application mounts.
router = APIRouter()
api = APIRouter(prefix="/resources/api/client", tags=["resources-client"])


@router.get("/resources/c", include_in_schema=False)
@router.get(PATH, include_in_schema=False)
@router.get(PATH + "{secret}", include_in_schema=False)
async def page(secret: str = "") -> HTMLResponse:
    """The page's shell, the same for every link: whether the link opens is
    asked by the page, so the address says nothing to anyone else."""
    settings = get_settings()
    if not await offered(settings):
        raise HTTPException(status_code=404, detail=service.OFF)
    html = PAGE.read_text(encoding="utf-8")
    for slot, value in (("email", settings.chapter_email.strip() or settings.events_contact_address),
                        ("phone", settings.chapter_phone.strip())):
        html = html.replace(f"[[{slot}]]", escape(value, quote=True))
    return HTMLResponse(render_page(html, settings), headers={
        "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow"})


@api.post("/open")
async def opened(request: Request) -> dict:
    """The page's first question: does the link open, and to what."""
    v = await _visit(request, closed=True)
    if v.state != "open":
        title, words = CLOSED[v.state]
        return {"state": "closed", "title": title, "words": words}
    found, categories = await asyncio.gather(_told(ask(v, "resources")), _told(ask(v, "resource_categories")))
    return {"state": "open", "until": v.link.get("expiresOn"),
            "resources": [_only(r, _CARD) for r in found.get("resources") or []],
            "categories": [c.get("name") for c in categories.get("categories") or []]}


@api.post("/search")
async def search(request: Request) -> dict:
    """The ids that fit the words, best first, read inside each resource too."""
    v = await _visit(request)
    words = await _told(unnamed(v.settings, v.link, str(v.body.get("words") or "")[:200], " "))
    if not words.strip():
        return {"ids": []}
    found = await _told(ask(v, "resources", {"words": words}))
    return {"ids": [r.get("id") for r in found.get("resources") or []]}


@api.post("/items/{resource_id}")
async def resource(request: Request, resource_id: str) -> dict:
    """One resource. Reading it is recorded as a view (RS21)."""
    answer = await _told(ask(await _visit(request), "resource", resource_id=resource_id))
    return {"resource": _only(answer.get("resource") or {}, _WHOLE)}


@api.post("/items/{resource_id}/open")
async def open_file(request: Request, response: Response, resource_id: str) -> dict:
    """A fresh link to the file, asked for at the press and kept nowhere (RD2)."""
    v = await _visit(request)
    transcript = v.body.get("role") == "transcript"
    try:
        answer = await ask(v, "resource_open", {"role": "transcript"} if transcript else {}, resource_id=resource_id)
        link = service.opened(answer.get("link") or {})
    except Refused as exc:
        words = service.NO_TRANSCRIPT if transcript and exc.status == 409 else DOWN if exc.status >= 500 else exc.detail
        raise HTTPException(status_code=exc.status, detail=words) from None
    response.headers["Cache-Control"] = "no-store"
    return {"link": link}


@api.post("/items/{resource_id}/rate")
async def rate(request: Request, resource_id: str) -> dict:
    v = await _visit(request)
    return await _told(ask(v, "resource_rate", service.only(v.body, ("stars",)), resource_id=resource_id))


@api.post("/items/{resource_id}/flag")
async def flag(request: Request, resource_id: str) -> dict:
    """A problem the client reports. The note is answered as it was kept, so
    the page shows what was taken out of it."""
    v = await _visit(request)
    note = await _told(unnamed(v.settings, v.link, str(v.body.get("note") or ""), "(name removed)"))
    answer = await _told(ask(v, "resource_flag", {"note": note}, resource_id=resource_id))
    return {"flag": {**(answer.get("flag") or {}), "note": note.strip()}}


router.include_router(api)
