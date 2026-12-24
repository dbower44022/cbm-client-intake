"""The Resources application's API (#158, task 7). Behind ``RESOURCES``, read
per request; off, or while the central system does not offer Resources, every
address answers 404.

Two gates, both here on the server: every signed-in member (RS8), and, for
everything under ``/committee``, the chapter's resources committee (RS15,
``RESOURCES_COMMITTEE_TEAMS``). ``service.ask`` is the one way out."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request, Response

from assignments.auth import current_user, team_requirement
from core.config import get_settings

from . import client, public, service

#: What the application mounts: the members' and committee's addresses, and the
#: client's page (``client.py``) and the public one (``public.py``), joined at
#: the foot of this file.
router = APIRouter()
members = APIRouter(prefix="/resources/api", tags=["resources"])

DETAILS = ("title", "description", "categoryId", "audience")


async def _member(request: Request) -> tuple[Any, dict[str, Any]]:
    settings = get_settings()
    if not settings.resources:
        raise HTTPException(status_code=404, detail=service.OFF)
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if not await service.offered(settings):
        raise HTTPException(status_code=404, detail=service.OFF)
    return settings, user


async def _committee(request: Request) -> tuple[Any, dict[str, Any]]:
    settings, user = await _member(request)
    if not service.in_committee(settings, user):
        teams = team_requirement(settings.resources_committee_teams_list)
        raise HTTPException(status_code=403, detail=(
            f"This is for the chapter's resources committee, which is {teams}. "
            "Ask a staff administrator if you need it."))
    return settings, user


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="The request could not be read. Try again.")
    return body


async def _ask(who: tuple[Any, dict[str, Any]], endpoint: str, body: Optional[dict] = None, **kw: Any
               ) -> dict[str, Any]:
    try:
        return await service.ask(who[0], who[1], endpoint, body, **kw)
    except service.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)


async def _log(user: dict[str, Any], action: str, summary: str, **details: Any) -> None:
    """This chapter's own action history, beside the central system's."""
    from core.action_log import log_action

    await log_action(app=service.APP, category=service.APP, action=action, parent_type="", parent_id="",
                     summary=summary, actor_id=user.get("userId") or "",
                     actor_name=user.get("name") or user.get("userName") or "", details=details)


# --- every member (RS8) ----------------------------------------------------------------------


@members.get("/list")
async def resources(request: Request, scope: str = "all") -> dict:
    """Every resource the member may see: the whole network's and the
    chapter's, or with ``scope=chapter`` what this chapter lists or made."""
    who = await _member(request)
    found, categories, assistant = await asyncio.gather(
        _ask(who, "resources", {"scope": "chapter" if scope == "chapter" else "all"}),
        _ask(who, "resource_categories"), service.assistant_on(service.ask(*who, "resource_usage")))
    return {"resources": found.get("resources") or [], "categories": categories.get("categories") or [],
            "assistant": assistant, "committee": service.in_committee(*who), "accepts": service.ACCEPTS,
            "transcripts": service.TRANSCRIPTS}


@members.get("/search")
async def search(request: Request, words: str = "", scope: str = "all") -> dict:
    """The ids that fit ``words``, best first: the central system's own search,
    which also reads what is inside each resource."""
    who = await _member(request)
    if not words.strip():
        return {"ids": []}
    found = await _ask(who, "resources", {"words": words[:200],
                                          "scope": "chapter" if scope == "chapter" else "all"})
    return {"ids": [r.get("id") for r in found.get("resources") or []]}


@members.post("/ask")
async def ask_assistant(request: Request) -> dict:
    """*Describe what you need* (RS10). Neither the question nor the answer is
    kept or logged."""
    who = await _member(request)
    question = (await _body(request)).get("secretQuestion")
    try:
        return service.answered(await service.ask_assistant(*who, question))
    except service.Refused as exc:
        words = service.ASSISTANT_DOWN if exc.status >= 500 else exc.detail
        raise HTTPException(status_code=exc.status, detail=words) from None


@members.get("/items/{resource_id}")
async def resource(request: Request, resource_id: str) -> dict:
    """A resource's page. Reading it is recorded as a view (RS21)."""
    who = await _member(request)
    answer = await _ask(who, "resource", resource_id=resource_id)
    return {"resource": answer.get("resource") or {}, "committee": service.in_committee(*who)}


@members.post("/items/{resource_id}/open")
async def open_file(request: Request, response: Response, resource_id: str) -> dict:
    """A fresh link, asked for at the press and kept nowhere (RD2)."""
    who = await _member(request)
    body = service.only(await _body(request), ("version", "versionId", "role"))
    try:
        answer = await service.ask(*who, "resource_open", body, resource_id=resource_id)
        link = service.opened(answer.get("link") or {})
    except service.Refused as exc:
        if exc.status == 409 and body.get("role") == "transcript":
            raise HTTPException(status_code=409, detail=service.NO_TRANSCRIPT)
        raise HTTPException(status_code=exc.status, detail=exc.detail)
    response.headers["Cache-Control"] = "no-store"
    return {"link": link}


@members.post("/items/{resource_id}/rate")
async def rate(request: Request, resource_id: str) -> dict:
    who = await _member(request)
    return await _ask(who, "resource_rate", service.only(await _body(request), ("stars",)),
                      resource_id=resource_id)


@members.post("/items/{resource_id}/flag")
async def flag(request: Request, resource_id: str) -> dict:
    who = await _member(request)
    return await _ask(who, "resource_flag", service.only(await _body(request), ("note",)),
                      resource_id=resource_id)


@members.get("/mine")
async def mine(request: Request) -> dict:
    """The member's own suggestions, a committee member's too. Each that
    waits says how its file fared, so that a file refused after the member
    left the page is not missed."""
    who = await _member(request)
    rows = (await _ask(who, "resources_own", committee=False)).get("resources") or []
    waiting = [r for r in rows if r.get("suggestion") == "waiting" and r.get("status") == "draft"][:20]

    async def fared(r: dict) -> None:
        try:
            page = (await service.ask(*who, "resource_own", committee=False, resource_id=r["id"]))["resource"]
        except (service.Refused, KeyError):
            return   # the list stands without it
        files = [f for v in page.get("versions") or [] for f in v.get("files") or [] if f.get("role") == "main"]
        r["file"] = files[0].get("state") if files else ""

    await asyncio.gather(*(fared(r) for r in waiting))
    return {"resources": rows}


@members.get("/mine/{resource_id}")
async def my_suggestion(request: Request, resource_id: str) -> dict:
    who = await _member(request)
    return await _ask(who, "resource_own", committee=False, resource_id=resource_id)


@members.post("/suggest")
async def suggest(request: Request) -> dict:
    who = await _member(request)
    body = service.only(await _body(request), ("title", "description", "categoryId", "note"))
    answer = await _ask(who, "resource_suggest", body, named=True)
    await _log(who[1], "Suggest a resource", f"Suggested “{body.get('title')}”",
               resourceId=answer.get("resourceId"))
    return answer


@members.post("/items/{resource_id}/versions/{version_id}/upload")
async def upload(request: Request, response: Response, resource_id: str, version_id: str) -> dict:
    """The link by which the browser sends one file straight to the storage.
    The committee's, or a member's own suggestion's: the central system says."""
    who = await _member(request)
    answer = await _ask(who, "resource_upload",
                        service.only(await _body(request), ("contentType", "size", "role")),
                        resource_id=resource_id, version_id=version_id)
    up = answer.get("upload") or {}
    response.headers["Cache-Control"] = "no-store"
    return {"upload": {"fileId": up.get("fileId"), "secretUrl": up.get("url"),
                       "headers": up.get("headers") or {}}}


@members.post("/items/{resource_id}/versions/{version_id}/uploaded")
async def uploaded(request: Request, resource_id: str, version_id: str) -> dict:
    who = await _member(request)
    return await _ask(who, "resource_uploaded", service.only(await _body(request), ("fileId",)),
                      resource_id=resource_id, version_id=version_id)


# --- the chapter's resources committee (RS15) ------------------------------------------------


@members.get("/committee/own")
async def own(request: Request) -> dict:
    who = await _committee(request)
    return {"resources": (await _ask(who, "resources_own")).get("resources") or []}


@members.get("/committee/queues")
async def queues(request: Request) -> dict:
    who = await _committee(request)
    answer = await _ask(who, "resource_queues")
    flags = answer.get("flags") or []
    names = await service.member_names(who[0], [f.get("personId") for f in flags
                                                if f.get("personKind") == "member"])
    out = []
    for f in flags:
        by = "A client" if f.get("personKind") == "client" else names.get(f.get("personId") or "") or "A member"
        out.append({**{k: f.get(k) for k in ("id", "resourceId", "title", "version", "note", "at")}, "by": by})
    return {"suggestions": answer.get("suggestions") or [], "flags": out,
            "submissions": answer.get("submissions") or []}


@members.get("/committee/items/{resource_id}")
async def own_resource(request: Request, resource_id: str) -> dict:
    return await _ask(await _committee(request), "resource_own", resource_id=resource_id)


@members.post("/committee/new")
async def new(request: Request) -> dict:
    who = await _committee(request)
    body = service.only(await _body(request), DETAILS)
    answer = await _ask(who, "resource_new", body, named=True)
    await _log(who[1], "Add a resource", f"Added “{body.get('title')}” as a draft",
               resourceId=answer.get("resourceId"))
    return answer


@members.post("/committee/flags/{flag_id}/decide")
async def decide_flag(request: Request, flag_id: str) -> dict:
    who = await _committee(request)
    body = service.only(await _body(request), ("status", "reply"))
    answer = await _ask(who, "resource_flag_decide", body, named=True, flag_id=flag_id)
    await _log(who[1], "Answer a flag", "Answered a flag on a resource", flagId=flag_id,
               fields={"status": {"from": "open", "to": body.get("status")}})
    return answer


def _title(answer: dict[str, Any]) -> str:
    return (answer.get("resource") or {}).get("title") or "a resource"


@members.post("/committee/items/{resource_id}/edit")
async def edit(request: Request, resource_id: str) -> dict:
    who = await _committee(request)
    body = service.only(await _body(request), DETAILS)
    answer = await _ask(who, "resource_edit", body, named=True, resource_id=resource_id)
    await _log(who[1], "Edit a resource", f"Changed “{_title(answer)}”", resourceId=resource_id,
               changed=sorted(body))
    return answer


@members.post("/committee/items/{resource_id}/list")
async def set_listed(request: Request, resource_id: str) -> dict:
    """Put a resource, the network's or our own, on our chapter's list, or take it off."""
    who = await _committee(request)
    body = service.only(await _body(request), ("listed",))
    answer = await _ask(who, "resource_list", body, named=True, resource_id=resource_id)
    on = answer.get("listed") is True
    await _log(who[1], "List a resource" if on else "Take a resource off the list",
               f"{'Put a resource on' if on else 'Took a resource off'} the chapter's list",
               resourceId=resource_id, fields={"listed": {"from": not on, "to": on}})
    return answer


@members.post("/committee/items/{resource_id}/submit")
async def submit(request: Request, resource_id: str) -> dict:
    who = await _committee(request)
    body = service.only(await _body(request), ("versionId", "note"))
    answer = await _ask(who, "resource_submit", body, named=True, resource_id=resource_id)
    await _log(who[1], "Submit a resource", "Submitted a resource to the central Committee",
               resourceId=resource_id)
    return answer


@members.post("/committee/items/{resource_id}/retire")
async def retire(request: Request, resource_id: str) -> dict:
    who = await _committee(request)
    answer = await _ask(who, "resource_retire", named=True, resource_id=resource_id)
    await _log(who[1], "Retire a resource", f"Retired “{_title(answer)}”", resourceId=resource_id)
    return answer


@members.post("/committee/items/{resource_id}/suggestion")
async def decide_suggestion(request: Request, resource_id: str) -> dict:
    who = await _committee(request)
    body = service.only(await _body(request), ("decision", "reply"))
    answer = await _ask(who, "resource_suggestion_decide", body, named=True, resource_id=resource_id)
    await _log(who[1], "Decide a suggestion", f"Suggestion “{_title(answer)}”: {body.get('decision')}",
               resourceId=resource_id, fields={"suggestion": {"from": "waiting", "to": body.get("decision")}})
    return answer


@members.post("/committee/items/{resource_id}/versions/new")
async def new_version(request: Request, resource_id: str) -> dict:
    who = await _committee(request)
    body = service.only(await _body(request), ("changeNote", "videoUrl"))
    answer = await _ask(who, "resource_version_new", body, named=True, resource_id=resource_id)
    await _log(who[1], "Add a version", "Added a draft version of a resource", resourceId=resource_id,
               versionId=answer.get("versionId"))
    return answer


@members.post("/committee/items/{resource_id}/versions/{version_id}/summary")
async def summary(request: Request, resource_id: str, version_id: str) -> dict:
    """Save the summary the committee wrote, or, without one, ask for a draft
    (RS11). A draft that takes longer than the wait is no fault: it is kept."""
    who = await _committee(request)
    try:
        return await service.ask(*who, "resource_summary", service.only(await _body(request), ("summary",)),
                                 named=True, resource_id=resource_id, version_id=version_id)
    except service.Late as exc:
        return {"summary": "", "drafted": False, "late": True, "message": exc.detail}
    except service.Refused as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)


@members.post("/committee/items/{resource_id}/versions/{version_id}/publish")
async def publish(request: Request, resource_id: str, version_id: str) -> dict:
    who = await _committee(request)
    answer = await _ask(who, "resource_publish", named=True, resource_id=resource_id, version_id=version_id)
    r = answer.get("resource") or {}
    await _log(who[1], "Publish a version", f"Published version {r.get('version')} of “{_title(answer)}”",
               resourceId=resource_id, versionId=version_id)
    return answer


# --- the assistant on a client's page (task 10) ------------------------------------------------

clients = APIRouter(prefix=client.api.prefix, tags=["resources-client"])


@clients.post("/assistant")
async def client_assistant(request: Request) -> dict:
    """Whether the page offers the assistant, and how many questions a month."""
    v = await client._visit(request)
    n = max(0, v.settings.resources_client_questions)
    return {"on": n > 0 and await service.assistant_on(client.ask(v, "resource_usage")), "questions": n}


@clients.post("/ask")
async def client_ask(request: Request) -> dict:
    """A client's question, without what names them (``client.unnamed``)."""
    v = await client._visit(request)
    try:
        text = await client.unnamed(v.settings, v.link, str(v.body.get("secretQuestion") or ""), "(name removed)")
        answer = await client.ask(v, "resource_ask", {
            "question": service.without_names(text), "questionLimit": max(0, v.settings.resources_client_questions)})
    except service.Refused as exc:
        words = service.ASSISTANT_DOWN if exc.status >= 500 else exc.detail
        raise HTTPException(status_code=exc.status, detail=words) from None
    return service.answered(answer)


router.include_router(members)
router.include_router(clients)
router.include_router(client.router)
router.include_router(public.router)
