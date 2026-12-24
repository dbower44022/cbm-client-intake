"""The chapter's side of Resources (#158, prds/158-resources-design-plan.md,
task 7; RS8, RS15).

Every resource is kept once, on the central system (RS20). This side checks
who the member is and whether they are in the chapter's resources committee,
which only it can, asks the central system with the chapter's token, and words
the answer. **It decides nothing about who sees what**: that is
``central.resources.service.visible``.

A member is named to the central system by their internal user id. Their name
goes too only when they make or decide something the central system keeps with
the name of who did it (``named``); never when they look, open, rate or flag.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, Awaitable, Iterable, Mapping, Optional

import httpx

from assignments.auth import is_member
from central import contract
from central.resources import files
from core.email_clean import hide_client_links
from reporting import service as central

log = logging.getLogger("cbm_intake.resources")

APP = "Resources"
OFF = "Not found."
DOWN = ("Resources are unavailable for the moment, because the network's central system does not "
        "answer. The rest of this site works as usual. Try again in a few minutes.")
NOT_ON = "Resources are not switched on at the network's central system yet."
NOT_FOUND = "There is no such resource."
NO_TRANSCRIPT = "This video has no transcript."

#: The file types a member may send, by extension: the central system's own list.
ACCEPTS = dict(files.TYPES)
TRANSCRIPTS = ("txt", "vtt", "srt")

_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

#: How long an answer of the assistant is waited for: longer than the central
#: system gives Claude (``central.resources.assistant.TIME_LIMIT_S``), shorter
#: than the page waits.
ASSISTANT_SECONDS = 55.0
#: The same for a draft summary (``central.resources.summary.TIME_LIMIT_S``).
#: The central system finishes and keeps the draft when nobody waits any more.
DRAFT_SECONDS = 95.0
DRAFT_LATE = ("The draft is taking longer than usual. Close this window, then choose Publish again in a minute or two: "
              "a finished draft is kept and will be here. You can also write the summary by hand.")
ASSISTANT_DOWN = ("The assistant did not answer. Try again in a few minutes. "
                  "You can still search and browse the list.")


class Refused(Exception):
    """The request is refused, with the words to show and the status."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status, self.detail = status, detail


class Late(Refused):
    """The central system is still at work on a draft summary."""


def connected(settings: Any, link: Optional[Mapping[str, Any]]) -> bool:
    """Whether the application is offered: the switch on, this chapter enrolled
    at the address now set, and the central system, as last heard, offering
    Resources (API 1.7). It asks nobody, so a central system that is down
    leaves the application in place, where the page says so."""
    link = link or {}
    url = central._url(settings)
    return bool(settings.resources and settings.central_reporting and url and link.get("token")
                and link.get("central_url") == url
                and contract.offers(link.get("central_api_version") or "", "resources"))


async def offered(settings: Any) -> bool:
    if not settings.resources:
        return False
    from reporting.store import link_store

    try:
        store = link_store(settings)
        return connected(settings, await store.get() if store is not None else None)
    except Exception as exc:  # noqa: BLE001 — an unread link never breaks another page
        log.warning("resources: the link to the central system could not be read (%s)", type(exc).__name__)
        return False


def in_committee(settings: Any, user: Mapping[str, Any]) -> bool:
    """RS15: the chapter's resources committee, a setting; administrators pass."""
    return is_member(dict(user), settings.resources_committee_teams_list)


def _person(settings: Any, user: Mapping[str, Any], *, committee: bool, named: bool) -> dict[str, Any]:
    out: dict[str, Any] = {"kind": "member", "userId": str(user.get("userId") or ""),
                           "committee": committee and in_committee(settings, user)}
    if named:
        out["name"] = str(user.get("name") or user.get("userName") or "")[:255]
    return out


async def ask(settings: Any, user: Mapping[str, Any], endpoint: str,
              body: Optional[Mapping[str, Any]] = None, *, committee: bool = True, named: bool = False,
              **ids: str) -> dict[str, Any]:
    """One question to the central system for ``user``. ``body`` never carries
    a person: who asks comes from the sign-in alone."""
    person = _person(settings, user, committee=committee, named=named)
    return await send(settings, endpoint, {**(body or {}), "person": person}, **ids)


class _Patient(httpx.AsyncHTTPTransport):
    """The way to the central system with a longer wait than its other calls
    have: Claude reads a file or the whole library before it answers."""

    def __init__(self, seconds: float) -> None:
        super().__init__()
        self.seconds = seconds

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        request.extensions = {**request.extensions, "timeout": httpx.Timeout(self.seconds, connect=central.TIMEOUT_SECONDS).as_dict()}
        return await super().handle_async_request(request)


def _drafts(endpoint: str, sent: Mapping[str, Any]) -> bool:
    """Whether Claude is asked for a draft summary; with ``summary``, one is saved."""
    return endpoint == "resource_summary" and "summary" not in sent


def _way(endpoint: str, sent: Mapping[str, Any]) -> Optional[httpx.AsyncBaseTransport]:
    if endpoint == "resource_ask":
        return _Patient(ASSISTANT_SECONDS)
    return _Patient(DRAFT_SECONDS) if _drafts(endpoint, sent) else None


async def send(settings: Any, endpoint: str, sent: Mapping[str, Any], **ids: str) -> dict[str, Any]:
    """The one way out. Its callers settle who asks: :func:`ask` from the
    sign-in, ``client.ask`` from the hash of the client's link. A client's link
    that someone pasted into a question or a note goes without its secret."""
    from reporting.store import link_store

    if not all(_ID.fullmatch(i) for i in ids.values()):
        raise Refused(404, NOT_FOUND)
    sent = json.loads(hide_client_links(json.dumps(dict(sent))))
    try:
        answer = await central.ask_central(settings, link_store(settings), endpoint, sent,
                                           transport=_way(endpoint, sent), **ids)
    except central.Unavailable as exc:
        # 504 and 524: a gateway on the way stopped waiting.
        if _drafts(endpoint, sent) and (isinstance(exc.__context__, httpx.ReadTimeout)
                                        or getattr(exc, "status", 0) in (504, 524)):
            raise Late(503, DRAFT_LATE) from None
        raise _refusal(endpoint, exc) from None
    except Exception as exc:  # noqa: BLE001 — this chapter's own link could not be read
        log.warning("resources: %s could not be asked (%s)", endpoint, type(exc).__name__)
        raise Refused(503, DOWN) from None
    if not isinstance(answer, dict):
        raise Refused(503, DOWN)
    # The 80 percent warning is not for who asked: it goes to the chapter's administrators (RD7).
    if isinstance(told := answer.get("chapterWarning"), dict):
        task = asyncio.get_running_loop().create_task(_warn(settings, told))
        _telling.add(task)
        task.add_done_callback(_telling.discard)
    return {k: v for k, v in answer.items() if k not in ("apiVersion", "majors", "chapterWarning")}


def _refusal(endpoint: str, exc: Exception) -> Refused:
    """The central system's words where they are for the member; otherwise that
    resources are unavailable. **Never a 401**: this chapter's refused token is
    not the member's sign-in, and a page answers 401 by sending them away."""
    status, words = getattr(exc, "status", 0), str(exc)
    # A gateway's answer carries no words of the central system's.
    spoken = bool(words) and not words.startswith("The central system answered")
    if status == 404 and "switched on" in words:
        return Refused(503, NOT_ON)
    if status == 413:
        return Refused(400, words)
    if status in (400, 404, 409) and spoken:
        return Refused(status, words)
    # At these, a 403 can only be the chapter's own standing, such as suspended.
    if status == 403 and spoken and endpoint not in ("resources", "resource_categories", "resources_own"):
        return Refused(403, words)
    if status == 503 and spoken:
        return Refused(503, words)
    log.warning("resources: %s was not answered (%s)", endpoint, status or words[:200])
    return Refused(503, DOWN)


def only(body: Mapping[str, Any], names: Iterable[str]) -> dict[str, Any]:
    """The named fields a page sent, and nothing else of what it sent."""
    return {n: body[n] for n in names if n in body}


def opened(link: Mapping[str, Any]) -> dict[str, Any]:
    """A fresh link as the page receives it. Its address is named
    ``secretUrl``, because the page keeps its last answers for a defect report
    and leaves out every value so named (``busy.js``)."""
    url = str(link.get("url") or "")
    if not url.startswith(("https://", "http://")):
        raise Refused(503, "The central system's answer carried no address to open. Try again in a few minutes.")
    return {"secretUrl": url, "play": bool(link.get("play")), "site": bool(link.get("site")),
            "type": link.get("type") or "", "version": link.get("version")}


async def member_names(settings: Any, ids: Iterable[str]) -> dict[str, str]:
    """This chapter's members by user id, read here: the central system is sent
    no name with a flag. A name that cannot be read is left out."""
    wanted = sorted({i for i in ids if i})
    if not wanted or settings.espo_dry_run or not settings.espo_api_key:
        return {}
    from core.espo import EspoClient

    client = EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)
    out: dict[str, str] = {}
    for user_id in wanted[:50]:
        try:
            out[user_id] = str((await client.get("User", user_id, select="name")).get("name") or "")
        except Exception as exc:  # noqa: BLE001 — "A member" stands in
            log.info("resources: a member's name could not be read (%s)", type(exc).__name__)
    return out


# --- the assistant (task 10) ------------------------------------------------------------------


async def assistant_on(usage: Awaitable[dict[str, Any]]) -> bool:
    """Whether this chapter has the assistant: a monthly limit above 0 (RD7),
    by the central system's ``resource_usage``. When it does not say, the page
    is shown without the assistant."""
    try:
        limit = (await usage).get("limit")
    except Refused:
        return False
    return isinstance(limit, (int, float)) and limit > 0


_EMAIL = re.compile(r"[^\s@<>()]+@[^\s@<>()]+")
_PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)|\+\d[\d\s().-]{7,}\d")
#: The names of people, and of businesses.
Names = tuple[list[str], list[str]]
_clients: dict[str, tuple[float, Names]] = {}


async def client_names(settings: Any, user: Mapping[str, Any]) -> Names:
    """The people and businesses this member mentors, from Client Management's
    own list, read as the member. Kept ten minutes in memory. Raises when the
    list cannot be read."""
    if settings.espo_dry_run or not is_member(dict(user), settings.session_mentor_allowed_teams_list):
        return [], []
    key = str(user.get("userId") or "")
    kept = _clients.get(key)
    if kept and kept[0] > time.monotonic():
        return kept[1]
    from assignments.espo_user import client_for
    from sessions.config import MENTOR
    from sessions.service import list_records

    rows = (await list_records(MENTOR, client_for(settings, dict(user)), dict(user))).get("records") or []

    def named(*columns: str) -> list[str]:
        return sorted({str(r.get(c) or "").strip() for r in rows for c in columns} - {""})
    names = named("contact"), named("company", "client")
    if len(_clients) > 1000:
        _clients.clear()
    _clients[key] = (time.monotonic() + 600, names)
    return names


def without_names(text: str, names: Names = ([], [])) -> str:
    """``text`` without these people and businesses, and without any email
    address or telephone number. Each word of a person's name goes too; of a
    business's, only the whole. A single word is often an ordinary word as
    well (Will, Page), so there its capital counts."""
    text = _PHONE.sub("(number removed)", _EMAIL.sub("(address removed)", text))
    people, businesses = names
    whole = {n for n in (*people, *businesses) if len(n) > 1}
    single = {n for n in whole if " " not in n} | {w for n in people for w in n.split() if len(w) > 1}
    for n in sorted(whole - single, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)", "(name removed)", text, flags=re.I)
    for w in sorted(single, key=len, reverse=True):
        text = re.sub(rf"(?<!\w)(?:{re.escape(w)}|{re.escape(w.upper())})(?!\w)", "(name removed)", text)
    return text


async def ask_assistant(settings: Any, user: Mapping[str, Any], question: Any) -> dict[str, Any]:
    """A member's question. The names of their own clients are taken out here;
    when those cannot be read, the question goes nowhere."""
    text = str(question if question is not None else "")
    try:
        names = await client_names(settings, user)
    except Exception as exc:  # noqa: BLE001 — whatever the cause, no names means no question
        log.warning("resources: a question was not sent, because the member's clients were not read (%s)",
                    type(exc).__name__)
        raise Refused(503, ASSISTANT_DOWN) from None
    return await ask(settings, user, "resource_ask", {"question": without_names(text, names)}, committee=False)


_RECOMMENDED = ("id", "title", "description", "category", "type", "size", "rating", "reason")


def answered(answer: Mapping[str, Any]) -> dict[str, Any]:
    """The assistant's answer as a page receives it. The page keeps its last
    answers for a defect report, so this one goes under a name that begins
    ``secret`` and is left out (``busy.js``)."""
    return {"secretAnswer": {
        "available": answer.get("available") is True, "message": str(answer.get("message") or ""),
        "recommendations": [{n: r.get(n) for n in _RECOMMENDED}
                            for r in answer.get("recommendations") or [] if isinstance(r, dict)]}}


_telling: set[asyncio.Task] = set()


async def _warn(settings: Any, told: Mapping[str, Any]) -> None:
    from core.monitoring import send_alert

    await send_alert(settings, (
        "The Resources assistant has used 80 percent of this month's limit.\n\n"
        f"Spent in {told.get('month')}: ${float(told.get('spent') or 0):.2f} of ${float(told.get('limit') or 0):.2f}, "
        "questions and draft summaries together.\n\n"
        "At the limit the assistant stops until next month, and searching the resources keeps working. "
        "The administrator of the network's central system can raise the limit."))
