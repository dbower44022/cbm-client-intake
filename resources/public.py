"""The public Resources page (#158, prds/158-resources-design-plan.md, task 9;
RS7, RS18): what the chapter lists for everyone, on a page of the application
that wears the chapter website's own menu, as ``/webinars/`` does.

    GET  /resources/public/            the list; ?q= searches, ?category= filters
    GET  /resources/public/{id}        one resource, counted as a view
    POST /resources/public/{id}/open   its file, asked for at the press

Behind ``RESOURCES`` and ``RESOURCES_PUBLIC_PAGE``, both read per request;
off, every address answers 404.

**The pages are made here, whole**, so a search engine, a screen reader and a
browser without scripts read the same page; ``public.js`` only makes it
quicker. No page carries the address of a file or a video: opening one is a
press, sent as a POST, which a search engine never does.

**This side decides nothing about who sees what**: the list is what the central
system answers for "the public" (``central.resources.service.visible``). An id
that is not on the list is answered here, in one way whatever it is, without
asking anyone.

**A visitor is never named.** The central system is told "the public" and
nothing else, so a visit is a count. What :class:`Limit` holds of an address is
a fingerprint under a key made when the program starts: in memory, for minutes.
"""

from __future__ import annotations

import asyncio
import functools
import hashlib
import logging
import re
import secrets
import time
import unicodedata
from collections import deque
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any, Mapping, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

from core.branding import render_page
from core.config import get_settings
from events.pages import PUBLIC_FRONTEND_DIR as WEBINARS_DIR
from events.pages import _nav_html

from . import service
from .service import Refused

log = logging.getLogger("cbm_intake.resources")

FRONTEND = Path(__file__).resolve().parent / "public_frontend"
PATH = "/resources/public/"
DOWN = "Resources are unavailable for the moment. Try again in a few minutes."
BUSY = "Many people are opening resources just now. Try again in an hour."
#: How the menu's entry for this page may end: the website's own page, or this one.
MENU = ("resources", "public")
TYPES = {"pdf": "PDF", "docx": "Word", "pptx": "PowerPoint", "xlsx": "Excel", "png": "Picture",
         "jpg": "Picture", "video": "Video"}
_RESOURCE = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
#: Programs that read pages for a search engine or a link's preview. They are
#: shown the page and are not counted as visitors, as far as they say who they are.
_READER = re.compile(r"bot\b|crawl|spider|slurp|preview|facebookexternalhit|whatsapp|archiver", re.I)


class _NoVisitor(logging.Filter):
    """The web server writes each request to its log with the caller's address.
    For these pages the address and the search words are taken out first."""

    def filter(self, record: logging.LogRecord) -> bool:
        a = record.args
        if isinstance(a, tuple) and len(a) == 5 and str(a[2]).startswith(PATH.rstrip("/")):
            record.args = ("-", a[1], str(a[2]).split("?")[0], *a[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(_NoVisitor())


# --- the limits ----------------------------------------------------------------------------------


_KEY = secrets.token_bytes(32)


def _visitor(request: Request) -> str:
    ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
          or (request.client.host if request.client else "?"))
    return hashlib.blake2b(ip.encode(), key=_KEY, digest_size=12).hexdigest()


class Limit:
    """How much may be asked in ``seconds``: by one visitor, and by everybody
    together, which holds whatever addresses a flood comes from."""

    def __init__(self, each: int, seconds: int, everybody: int, all_seconds: int) -> None:
        self.each, self.seconds, self.everybody, self.all_seconds = each, seconds, everybody, all_seconds
        self.forget()

    def forget(self) -> None:
        self._by: dict[str, deque[float]] = {}
        self._all: deque[tuple[float, int]] = deque()
        self._sum = 0

    def wait(self, visitor: str, amount: int = 1) -> tuple[int, bool]:
        """Count one request of ``amount``. ``(0, …)``: go on. Otherwise the
        seconds to wait, uncounted, and whether it is everybody's limit."""
        now = time.monotonic()
        while self._all and now - self._all[0][0] >= self.all_seconds:
            self._sum -= self._all.popleft()[1]
        if self.each:
            if len(self._by) > 5000:
                self._by = {k: v for k, v in self._by.items() if v and now - v[-1] < self.seconds}
            mine = self._by.setdefault(visitor, deque())
            while mine and now - mine[0] >= self.seconds:
                mine.popleft()
            if len(mine) >= self.each:
                return max(1, int(self.seconds - (now - mine[0]))), False
        if self._sum + amount > self.everybody:
            return max(1, int(self.all_seconds - (now - self._all[0][0])) if self._all else self.all_seconds), True
        if self.each:
            mine.append(now)
        self._all.append((now, amount))
        self._sum += amount
        return 0, False


#: Searches that read inside the resources, and views, asked of the central
#: system. Beyond them the page still answers, from the list it holds.
SEARCHES = Limit(30, 300, 600, 3600)
VIEWS = Limit(60, 300, 3000, 3600)
#: Files and videos opened. A class behind one address opens 40 in ten minutes.
OPENS = Limit(40, 600, 300, 3600)
#: What the links given in a day may add up to, at the size of each file.
GIB = 1024 ** 3
DAY = Limit(0, 0, 50 * GIB, 86400)


# --- the list, held for a while --------------------------------------------------------------------


#: After a refusal the central system is left alone this long.
AFTER_DOWN = 10


class Library:
    """What the central system answered for the public, for as long as
    ``RESOURCES_PUBLIC_CACHE_SECONDS`` says, and never less than a second, so
    that a crowd asks once."""

    def __init__(self) -> None:
        self.forget()

    def forget(self) -> None:
        self.until, self.rows, self.refused = 0.0, {}, None
        self.found: dict[str, list[str]] = {}
        #: Each resource's last whole answer, for a reader that is not counted.
        self.whole: dict[str, dict[str, Any]] = {}
        self._asking = asyncio.Lock()

    async def get(self, settings: Any) -> dict[str, dict[str, Any]]:
        """The rows by id, in the central system's order. Raises ``Refused``."""
        if time.monotonic() >= self.until:
            async with self._asking:
                if time.monotonic() >= self.until:
                    await self._ask(settings)
        if self.refused:
            raise Refused(*self.refused)
        return self.rows

    async def _ask(self, settings: Any) -> None:
        keep: float = max(1, settings.resources_public_cache_seconds)
        self.rows, self.found, self.refused = {}, {}, None
        if not await service.offered(settings):
            self.refused, keep = (404, service.OFF), min(keep, AFTER_DOWN)
        else:
            try:
                rows = (await _ask(settings, "resources")).get("resources") or []
                self.rows = {r["id"]: r for r in rows if _RESOURCE.fullmatch(str(r.get("id")))}
            except Refused as exc:
                self.refused, keep = (exc.status, exc.detail), min(keep, AFTER_DOWN)
        self.whole = {i: w for i, w in self.whole.items() if i in self.rows}
        self.until = time.monotonic() + keep


LIBRARY = Library()


async def _ask(settings: Any, endpoint: str, body: Optional[Mapping[str, Any]] = None, **ids: str) -> dict[str, Any]:
    """One question for the public, which is all that is said of who asks. A
    fault of the chapter's or the central system's own is :data:`DOWN`."""
    try:
        return await service.send(settings, endpoint, {**(body or {}), "person": {"kind": "public"}}, **ids)
    except Refused as exc:
        if exc.status == 404 or (exc.status == 409 and endpoint == "resource_open"):
            raise
        raise Refused(503, DOWN) from None


async def _rows(settings: Any) -> dict[str, dict[str, Any]]:
    """The list, or 404 while the page is off."""
    if not (settings.resources and settings.resources_public_page):
        raise HTTPException(status_code=404, detail=service.OFF)
    try:
        return await LIBRARY.get(settings)
    except Refused as exc:
        if exc.status == 404:
            raise HTTPException(status_code=404, detail=service.OFF) from None
        raise


def _fold(text: Any) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if not unicodedata.combining(c)).lower()


async def _search(request: Request, settings: Any, rows: dict[str, dict[str, Any]], q: str) -> list[dict[str, Any]]:
    """Best first: what the central system finds, which also reads inside each
    resource, then what holds every word in the text the list shows."""
    words = " ".join(_fold(q).split())
    if not words:
        return list(rows.values())
    ids = LIBRARY.found.get(words)
    if ids is None:
        ids = []
        if not SEARCHES.wait(_visitor(request))[0]:
            try:
                ids = [r.get("id") for r in (await _ask(settings, "resources", {"words": q})).get("resources") or []]
                if len(LIBRARY.found) < 200:
                    LIBRARY.found[words] = ids
            except Refused:   # the words the list shows still answer
                pass
    texts = {i: _fold(" ".join([r["title"], r["description"], r["category"], TYPES.get(r["type"], "")]))
             for i, r in rows.items()}
    more = [i for i, t in texts.items() if i not in ids and all(w in t for w in words.split())]
    return [rows[i] for i in [*ids, *more] if i in rows]


# --- the pages ----------------------------------------------------------------------------------------


_e = escape


def _count(n: int, noun: str) -> str:
    return f"{n:,} {noun}{'' if n == 1 else 's'}"


def _day(value: Any) -> str:
    """As the chapter dates it: ``Dec 9, 2026``."""
    try:
        d = datetime.fromisoformat(str(value))
    except ValueError:
        return ""
    if d.tzinfo:
        d = d.astimezone(ZoneInfo(get_settings().sms_timezone or "America/New_York"))
    return f"{d:%b} {d.day}, {d.year}"


def _size(n: int) -> str:
    return f"{n / 1e6:.{1 if n < 1e7 else 0}f} MB" if n >= 1e6 else f"{max(1, round(n / 1000))} KB"


def _short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def _facts(r: Mapping[str, Any]) -> str:
    """Type and size, category, and the rating, in words as well as stars (RS18)."""
    rating = r.get("rating") or {}
    kind = TYPES.get(r["type"], "File") + (f", {_size(r['size'])}" if r.get("size") else "")
    parts = [f"<span>{_e(p)}</span>" for p in (kind, r.get("category")) if p]
    if rating.get("count"):
        average = float(rating["average"])
        parts.append(f'<span><span class="rp__stars" style="--full:{average * 20:.0f}%" aria-hidden="true">★★★★★</span> '
                     f'{average:.1f} of 5 stars, {_count(rating["count"], "rating")}</span>')
    else:
        parts.append("<span>Not rated yet</span>")
    return f'<p class="rp__facts">{"".join(parts)}</p>'


def _item(r: Mapping[str, Any]) -> str:
    return (f'<li class="rp__item"><h2><a href="{PATH}{r["id"]}">{_e(r["title"])}</a></h2>{_facts(r)}'
            f'<p class="rp__about">{_e(_short(r["description"], 260))}</p></li>')


def _list_body(rows: dict[str, dict[str, Any]], shown: list[dict[str, Any]], q: str, category: str) -> str:
    names = sorted({r["category"] for r in rows.values() if r["category"]}, key=str.lower)
    options = "".join(f'<option value="{_e(c)}"{" selected" if c == category else ""}>{_e(c or "All categories")}</option>'
                      for c in ["", *names])
    said = ("There are no resources here yet." if not rows
            else "Nothing fits what you typed or chose. Try other words, or all categories." if not shown
            else _count(len(rows), "resource") if len(shown) == len(rows)
            else f"{len(shown):,} of {_count(len(rows), 'resource')}")
    return (
        '<p class="rp__intro">Search or choose a category, then open a resource to read about it and download it. '
        "Everything here is free, and you need no account.</p>"
        f'<form class="rp__find" id="findForm" role="search" method="get" action="{PATH}">'
        '<div class="rp__field"><label for="q">Search</label>'
        f'<input type="search" id="q" name="q" maxlength="200" autocomplete="off" value="{_e(q)}" /></div>'
        f'<div class="rp__field"><label for="category">Category</label><select id="category" name="category">{options}</select></div>'
        '<button type="submit" class="cbm-button">Search</button></form>'
        f'<p class="rp__count" id="count" role="status">{said}</p>'
        f'<ul class="rp__list" id="list">{"".join(map(_item, shown))}</ul>')


CRUMB = f'<p class="rp__crumb"><a id="back" href="{PATH}">&larr; All resources</a></p>'


def _open_form(r: Mapping[str, Any], label: str, *, act: str, role: str = "") -> str:
    """The press that opens a file. ``act`` is what the page's script does with it."""
    return (f'<form method="post" action="{PATH}{r["id"]}/open{"?role=" + role if role else ""}" data-act="{act}"'
            f'{' target="_blank" rel="noopener"' if act == "site" else ""}>'
            f'<button type="submit" class="cbm-button{" cbm-button--secondary" if role else ""}">{label}</button></form>')


def _one_body(r: Mapping[str, Any], wrong: str = "") -> str:
    video, site = r["type"] == "video", r["type"] == "video" and not r.get("size")
    acts = _open_form(r, "Watch the video" if site else "Play video" if video else "Download",
                      act="site" if site else "play" if video else "save")
    if video and not site:
        acts += _open_form(r, "Get the transcript", act="save", role="transcript")
    out = [f'{CRUMB}<article class="rp__one" id="one"><h1 class="rp__title">{_e(r["title"])}</h1>{_facts(r)}',
           f'<p class="rp__text">{_e(r["description"])}</p><div id="stage"></div><div class="rp__acts">{acts}</div>',
           '<p class="rp__note">The video is on another website and opens in a new tab.</p>' if site else "",
           f'<p class="rp__wrong" id="wrong" role="alert">{_e(wrong)}</p>']
    if r.get("summary"):
        out.append(f'<h2>What is inside</h2><p class="rp__text">{_e(r["summary"])}</p>')
    day = _day(r.get("publishedAt"))
    if r.get("version") and day:
        out.append(f'<p class="rp__note">Version {r["version"]}, {day}</p>')
    versions = r.get("versions") or []
    if len(versions) > 1:
        out.append('<details class="rp__versions"><summary>What changed in each version</summary><ul>' + "".join(
            f'<li><b>Version {v["number"]}</b>, {_day(v["publishedAt"])}. {_e(v["changeNote"])}</li>' for v in versions)
            + "</ul></details>")
    return "".join(out) + "</article>"


@functools.lru_cache(maxsize=1)
def _template() -> str:
    return (FRONTEND / "page.html").read_text(encoding="utf-8")


def _page(settings: Any, body: str, *, status: int = 200, title: str = "Resources", about: str = "",
          at: str = "", hero: bool = True) -> HTMLResponse:
    """A whole page. ``body`` is made here, every value in it escaped. ``at``
    is its own address for a search engine; without one it is not to be kept
    by any."""
    base = (settings.app_base_url or "").rstrip("/")
    logo = (settings.organization_logo_url or "").strip()
    heading = ('<section class="pub__hero"><h1>{{org}} Resources</h1>'
               '<p class="pub__tagline">Free guides, templates and videos for your business</p></section>')
    html = render_page(_template().replace("[[hero]]", heading if hero else ""),
                       settings)
    link = f'<link rel="canonical" href="{_e(base + at)}" /><meta property="og:url" content="{_e(base + at)}" />'
    values = {
        "title": _e(title), "about": _e(about or "Free guides, templates and videos for your business."),
        "address": link if at else '<meta name="robots" content="noindex" />',
        "site": _e((settings.organization_website_url or "").strip() or PATH),
        "logo": f'<img class="pub__logo" src="{_e(logo)}" alt="" />' if logo else "",
        "menu": _nav_html(settings, here=MENU), "body": body}
    # In one pass, so that nothing put in is ever read for a slot.
    html = re.sub(r"\[\[(\w+)\]\]", lambda m: values[m[1]], html)
    return HTMLResponse(html, status_code=status, headers={"Cache-Control": "no-cache"})


def _message(settings: Any, heading: str, words: str, status: int) -> HTMLResponse:
    """A page that has only something to say, with the website's menu."""
    ways = [(f"mailto:{m}", m) for m in [settings.chapter_email.strip() or settings.events_contact_address] if m]
    ways += [("tel:" + re.sub(r"[^\d+]", "", p), p) for p in [settings.chapter_phone.strip()] if p]
    contact = " or ".join(f'<a href="{_e(href)}">{_e(text)}</a>' for href, text in ways)
    again = f'<p><a class="cbm-button" href="{PATH}">{"Try again" if status == 503 else "See all resources"}</a></p>'
    resp = _page(settings, f'<section class="rp__closed"><h2>{_e(heading)}</h2><p>{_e(words)}</p>'
                 + (f"<p>If you need help, contact us: {contact}.</p>" if contact else "") + again + "</section>",
                 status=status, title=heading)
    if status == 503:
        resp.headers["Retry-After"] = "60"
    return resp


def _down(settings: Any) -> HTMLResponse:
    return _message(settings, "Resources are unavailable for the moment",
                    "Try again in a few minutes. The rest of our website works as usual.", 503)


def _unknown(settings: Any) -> HTMLResponse:
    """One answer for a resource that is not there and one that is not public."""
    return _message(settings, "There is no such resource",
                    "It may have been taken down, or the address may be incomplete.", 404)


# Listed by ``resources.router``, whose router the application mounts.
router = APIRouter(tags=["resources-public"])


@router.get(PATH.rstrip("/"), include_in_schema=False)
async def slash(request: Request) -> Response:
    settings = get_settings()
    if not (settings.resources and settings.resources_public_page):
        raise HTTPException(status_code=404, detail=service.OFF)
    return RedirectResponse(PATH + (f"?{request.url.query}" if request.url.query else ""), status_code=307)


@router.get(PATH + "site.css", include_in_schema=False)
async def site_css() -> FileResponse:
    """The public webinars pages' own stylesheet: the bar, the menu and the
    heading are one look, kept in one file."""
    return FileResponse(WEBINARS_DIR / "public.css", media_type="text/css")


@router.get(PATH, include_in_schema=False)
async def library(request: Request, q: str = "", category: str = "") -> Response:
    settings = get_settings()
    try:
        rows = await _rows(settings)
    except Refused:
        return _down(settings)
    q = " ".join(q.split())[:200]
    if category not in {r["category"] for r in rows.values()}:
        category = ""
    found = await _search(request, settings, rows, q)
    shown = [r for r in found if not category or r["category"] == category]
    return _page(settings, _list_body(rows, shown, q, category), at=PATH)


async def _whole(request: Request, settings: Any, row: dict[str, Any]) -> dict[str, Any]:
    """A resource with its summary and versions. Asking is what counts the
    view, so everyone's visit asks; a program that reads pages, and a visitor
    beyond the limit, get the last answer, or the list's own row."""
    kept = LIBRARY.whole.get(row["id"])
    fresh = kept if kept and kept.get("version") == row.get("version") else None
    reader = _READER.search(request.headers.get("user-agent", "")) or "prefetch" in request.headers.get("sec-purpose", "")
    if (reader and fresh) or VIEWS.wait(_visitor(request))[0]:
        return {**(fresh or {}), **row}
    answer = (await _ask(settings, "resource", resource_id=row["id"])).get("resource") or {}
    LIBRARY.whole[row["id"]] = answer
    return answer


@router.get(PATH + "{resource_id}", include_in_schema=False)
async def one(request: Request, resource_id: str) -> Response:
    settings = get_settings()
    try:
        row = (await _rows(settings)).get(resource_id)
        if row is None:
            return _unknown(settings)
        r = await _whole(request, settings, row)
    except Refused as exc:
        if exc.status == 404:   # taken off since the list was read
            LIBRARY.until = 0.0
            return _unknown(settings)
        return _down(settings)
    return _page(settings, _one_body(r), title=r["title"], about=_short(r["description"], 200),
                 at=PATH + r["id"], hero=False)


def _minutes(seconds: int) -> str:
    return _count(max(1, -(-seconds // 60)), "minute")


def _may_open(request: Request, row: Mapping[str, Any], transcript: bool) -> None:
    wait, everybody = OPENS.wait(_visitor(request))
    if wait:
        raise Refused(429, BUSY if everybody else
                      f"You have opened many files in a short time. Wait {_minutes(wait)}, then try again.")
    if not transcript and DAY.wait("", int(row.get("size") or 0))[0]:
        log.warning("resources: the public page gave links to %d GiB in a day, and gives no more for now", DAY.everybody // GIB)
        raise Refused(429, "So much was downloaded today that downloads are paused. Try again tomorrow.")


@router.post(PATH + "{resource_id}/open", include_in_schema=False)
async def open_file(request: Request, resource_id: str, role: str = "") -> Response:
    """A fresh link to the file, asked for at the press and kept nowhere (RD2).
    The page's script reads it; without the script the browser is sent there."""
    settings = get_settings()
    script = "application/json" in request.headers.get("accept", "")
    transcript, row = role == "transcript", None
    try:
        row = (await _rows(settings)).get(resource_id)
        if row is None:
            raise Refused(404, service.NOT_FOUND)
        _may_open(request, row, transcript)
        answer = await _ask(settings, "resource_open", {"role": "transcript"} if transcript else {}, resource_id=resource_id)
        try:
            link = service.opened(answer.get("link") or {})
        except Refused:
            raise Refused(503, DOWN) from None
    except Refused as exc:
        words = (service.NO_TRANSCRIPT if transcript else DOWN) if exc.status == 409 else exc.detail
        if exc.status == 404:
            LIBRARY.until = 0.0 if row else LIBRARY.until
        if script:
            return JSONResponse({"detail": words}, status_code=exc.status, headers={"Cache-Control": "no-store"})
        if exc.status == 404:
            return _unknown(settings)
        if row is None:
            return _down(settings)
        return _page(settings, _one_body(row, words), status=exc.status, title=row["title"], hero=False)
    if script:
        return JSONResponse({"link": link}, headers={"Cache-Control": "no-store"})
    return RedirectResponse(link["secretUrl"], status_code=303, headers={"Cache-Control": "no-store"})
