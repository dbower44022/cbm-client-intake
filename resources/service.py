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

import logging
import re
from typing import Any, Iterable, Mapping, Optional

from assignments.auth import is_member
from central import contract
from central.resources import files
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


class Refused(Exception):
    """The request is refused, with the words to show and the status."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status, self.detail = status, detail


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


async def send(settings: Any, endpoint: str, sent: Mapping[str, Any], **ids: str) -> dict[str, Any]:
    """The one way out. Its callers settle who asks: :func:`ask` from the
    sign-in, ``client.ask`` from the hash of the client's link."""
    from reporting.store import link_store

    if not all(_ID.fullmatch(i) for i in ids.values()):
        raise Refused(404, NOT_FOUND)
    try:
        answer = await central.ask_central(settings, link_store(settings), endpoint, dict(sent), **ids)
    except central.Unavailable as exc:
        raise _refusal(endpoint, exc) from None
    except Exception as exc:  # noqa: BLE001 — this chapter's own link could not be read
        log.warning("resources: %s could not be asked (%s)", endpoint, type(exc).__name__)
        raise Refused(503, DOWN) from None
    if not isinstance(answer, dict):
        raise Refused(503, DOWN)
    return {k: v for k, v in answer.items() if k not in ("apiVersion", "majors")}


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
