"""The chapter API's Resources endpoints (#158, task 3; API 1.7). Mounted on
``central.router.chapter_router``, so they sit under ``/central/api/v1`` with
every other route chapters call. They answer 404 unless both
``CENTRAL_SERVICES`` and ``CENTRAL_RESOURCES`` are on (read per request). A
chapter proves itself with its token, as for every other call; the rules are
in ``service.py``.

What a chapter's committee or a mentor does is written to the central history,
category *Resources*. What anyone opens is an access record, never history.
"""

from __future__ import annotations

import functools
import logging
from typing import Any, Awaitable, Callable, Optional

from fastapi import APIRouter, HTTPException, Request

from core.config import get_settings

from .. import contract
from .. import service as central_service
from . import assistant, files, service, spending
from .service import Person
from .store import resource_store

log = logging.getLogger("cbm_intake.central.resources")
chapter_router = APIRouter(prefix="/resources", tags=["central-chapters"])

OFF = "Resources are not switched on at the central system."

#: A test sets this to a store of its own.
_storage: Optional[files.Storage] = None


def use_storage(storage: Optional[files.Storage]) -> None:
    global _storage
    _storage = storage


def storage() -> Optional[files.Storage]:
    if _storage is not None:
        return _storage
    try:
        return files.storage(get_settings())
    except files.StorageError as exc:   # a region or a bucket that cannot be one
        log.error("resources: %s", exc)
        return None


#: A test sets this to a client of its own.
_claude: Any = None


def use_claude(client: Any) -> None:
    global _claude
    _claude = client


def claude(settings: Any) -> Any:
    """The client that drafts summaries and answers questions, on this system's own key; None without one."""
    if _claude is not None or not (settings.anthropic_api_key or "").strip():
        return _claude
    import anthropic

    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key.strip(), timeout=90.0, max_retries=1)


class Ask:
    """One request: the chapter, its body, the record store and who is asking."""

    def __init__(self, chapter: dict, body: dict, store: Any) -> None:
        self.chapter, self.body, self.store = chapter, body, store

    async def person(self) -> Person:
        return await service.person_of(self.store, self.chapter, self.body)

    async def log(self, person: Person, action: str, summary: str, **details: Any) -> None:
        """The central history. Best-effort: it never fails the action."""
        from ..store import people_store

        people = people_store(get_settings())
        if people is None:
            return
        name = person.name or "A member"
        try:
            await people.add_history({
                "actor_chapter_id": person.chapter_id, "actor_user_id": person.id,
                "actor_name": f"{name} ({self.chapter['name']})"[:255], "category": service.CATEGORY,
                "action": action, "summary": summary,
                "details": {"chapterId": person.chapter_id, "chapter": self.chapter["name"], **details}})
        except Exception as exc:  # noqa: BLE001 — history never fails the action
            log.warning("central history write failed (%s): %s", action, type(exc).__name__)


def _post(path: str) -> Callable:
    """An endpoint: switched on, the chapter known, refusals in words, and the
    version on every answer."""
    def wrap(work: Callable[..., Awaitable[dict]]) -> Callable:
        import inspect

        @functools.wraps(work)
        async def run(request: Request, **ids: str) -> Any:
            from ..router import _chapter_body, _refused, _store

            settings = get_settings()
            if not settings.central_services:
                raise HTTPException(status_code=404, detail="Central services is not switched on.")
            if not settings.central_resources:
                raise HTTPException(status_code=404, detail=OFF)
            store = resource_store(settings)
            if store is None:
                raise HTTPException(status_code=503, detail=(
                    "Central services needs the application database, which this deployment does "
                    "not have."))
            try:
                if not all(service._ref(i) for i in ids.values()):
                    raise central_service.Refused(404, service.NOT_FOUND)
                body = await _chapter_body(request)
                chapter = await central_service.authenticate(
                    _store(), request.headers.get("authorization", ""), request.headers)
                answer = await work(Ask(chapter, body, store), **ids)
            except central_service.Refused as exc:
                return _refused(exc)
            return {"apiVersion": contract.API_VERSION, "majors": list(contract.MAJORS), **answer}

        # FastAPI reads the path's names from the signature.
        names = [p for p in inspect.signature(work).parameters if p != "ask"]
        run.__signature__ = inspect.Signature(  # type: ignore[attr-defined]
            [inspect.Parameter("request", inspect.Parameter.KEYWORD_ONLY, annotation=Request),
             *(inspect.Parameter(n, inspect.Parameter.KEYWORD_ONLY, annotation=str) for n in names)])
        chapter_router.add_api_route(path, run, methods=["POST"])
        return work
    return wrap


# --- for everyone ---------------------------------------------------------------------------


@_post("")
async def resources(ask: Ask) -> dict:
    """The list and the search: what the person may see, and nothing else."""
    return {"resources": await service.cards(ask.store, await ask.person(), ask.body)}


@_post("/categories")
async def resource_categories(ask: Ask) -> dict:
    return {"categories": await service.categories(ask.store)}


@_post("/ask")
async def resource_ask(ask: Ask) -> dict:
    """*Describe what you need*: the assistant's recommendations (RS10)."""
    settings = get_settings()
    return await assistant.answer(ask.store, settings, claude(settings), ask.person, ask.body)


@_post("/usage")
async def resource_usage(ask: Ask) -> dict:
    """What the assistant cost this chapter this month, against its limit."""
    return await spending.usage(ask.store, get_settings(), ask.chapter["id"])


# --- a member's suggestion, and the committee's work ----------------------------------------


@_post("/suggest")
async def resource_suggest(ask: Ask) -> dict:
    p = await ask.person()
    r, v = await service.suggest(ask.store, p, ask.body)
    await ask.log(p, "Suggest a resource", f"Suggested “{r['title']}”", resourceId=r["id"])
    return {"resourceId": r["id"], "versionId": v["id"]}


@_post("/own")
async def resources_own(ask: Ask) -> dict:
    return {"resources": await service.own_list(ask.store, await ask.person())}


@_post("/queues")
async def resource_queues(ask: Ask) -> dict:
    return await service.queues(ask.store, await ask.person())


@_post("/new")
async def resource_new(ask: Ask) -> dict:
    p = await ask.person()
    r = await service.create(ask.store, p, ask.body)
    await ask.log(p, "Add a resource", f"Added “{r['title']}” as a draft", resourceId=r["id"])
    return {"resourceId": r["id"]}


@_post("/flags/{flag_id}/decide")
async def resource_flag_decide(ask: Ask, flag_id: str) -> dict:
    p = await ask.person()
    r, f = await service.decide_flag(ask.store, p, flag_id, ask.body)
    await ask.log(p, "Answer a flag", f"Answered a flag on “{r['title']}”", resourceId=r["id"],
                  flagId=f["id"], fields={"status": {"from": "open", "to": f["status"]}})
    return {"flag": {"id": f["id"], "status": f["status"], "reply": f["reply"]}}


# --- the client's link, and who opened what -------------------------------------------------


@_post("/links")
async def resource_links(ask: Ask) -> dict:
    return {"links": await service.links(ask.store, await ask.person(), ask.body)}


@_post("/links/new")
async def resource_link_new(ask: Ask) -> dict:
    p = await ask.person()
    link = await service.new_link(ask.store, p, ask.body)
    await ask.log(p, "Send a resources link", "Sent a client a link to the resources",
                  linkId=link["id"], engagementId=link["engagement_id"])
    return {"link": service.link_view(link)}


@_post("/links/check")
async def resource_link_check(ask: Ask) -> dict:
    return {"link": await service.check_link(ask.store, ask.chapter, ask.body)}


@_post("/links/{link_id}/off")
async def resource_link_off(ask: Ask, link_id: str) -> dict:
    p = await ask.person()
    link, changed = await service.switch_off(ask.store, p, link_id)
    if changed:
        await ask.log(p, "Switch off a resources link", "Switched off a client's link to the resources",
                      linkId=link["id"], engagementId=link["engagement_id"])
    return {"link": service.link_view(link)}


@_post("/access/client")
async def resource_access_client(ask: Ask) -> dict:
    return {"accesses": await service.accesses(
        ask.store, await ask.person(), engagement_id=ask.body.get("engagementId") or "")}


@_post("/access/member")
async def resource_access_member(ask: Ask) -> dict:
    return {"accesses": await service.accesses(
        ask.store, await ask.person(), user_id=ask.body.get("userId"))}


# --- one resource ---------------------------------------------------------------------------


@_post("/{resource_id}")
async def resource(ask: Ask, resource_id: str) -> dict:
    """A resource's page, recorded as a view."""
    return {"resource": await service.page(ask.store, await ask.person(), resource_id)}


@_post("/{resource_id}/open")
async def resource_open(ask: Ask, resource_id: str) -> dict:
    """A link to its file, recorded before it is returned."""
    return {"link": await service.open_file(ask.store, storage(), get_settings(), await ask.person(),
                                            resource_id, ask.body)}


@_post("/{resource_id}/rate")
async def resource_rate(ask: Ask, resource_id: str) -> dict:
    return await service.rate(ask.store, await ask.person(), resource_id, ask.body.get("stars"))


@_post("/{resource_id}/flag")
async def resource_flag(ask: Ask, resource_id: str) -> dict:
    return {"flag": await service.flag(ask.store, await ask.person(), resource_id, ask.body.get("note"))}


@_post("/{resource_id}/own")
async def resource_own(ask: Ask, resource_id: str) -> dict:
    return {"resource": await service.own_page(ask.store, await ask.person(), resource_id)}


@_post("/{resource_id}/edit")
async def resource_edit(ask: Ask, resource_id: str) -> dict:
    p = await ask.person()
    r = await service.managed(ask.store, p, resource_id)
    changes = await service.edit(ask.store, r, ask.body)
    if changes:
        await ask.log(p, "Edit a resource", f"Changed “{r['title']}”", resourceId=r["id"], fields=changes)
    return {"resource": await service.own_page(ask.store, p, resource_id)}


@_post("/{resource_id}/list")
async def resource_list(ask: Ask, resource_id: str) -> dict:
    """Put it on the chapter's published list, or take it off."""
    p = await ask.person()
    listed = ask.body.get("listed")
    r, changed = await service.set_listed(ask.store, p, resource_id, listed)
    if changed:
        await ask.log(p, "List a resource" if listed else "Take a resource off the list",
                      f"{'Put' if listed else 'Took'} “{r['title']}” "
                      f"{'on' if listed else 'off'} the chapter's list",
                      resourceId=r["id"], fields={"listed": {"from": not listed, "to": listed}})
    return {"resourceId": r["id"], "listed": listed}


@_post("/{resource_id}/submit")
async def resource_submit(ask: Ask, resource_id: str) -> dict:
    p = await ask.person()
    s = await service.submit(ask.store, p, resource_id, ask.body)
    r = await service.managed(ask.store, p, resource_id)
    await ask.log(p, "Submit a resource", f"Submitted “{r['title']}” to the central Committee",
                  resourceId=r["id"], submissionId=s["id"])
    return {"submission": {"id": s["id"], "status": s["status"]}}


@_post("/{resource_id}/retire")
async def resource_retire(ask: Ask, resource_id: str) -> dict:
    p = await ask.person()
    before = await service.managed(ask.store, p, resource_id)
    r = await service.retire(ask.store, p, resource_id)
    await ask.log(p, "Retire a resource", f"Retired “{r['title']}”", resourceId=r["id"],
                  fields={"status": {"from": before["status"], "to": "retired"}})
    return {"resource": await service.own_page(ask.store, p, resource_id)}


@_post("/{resource_id}/suggestion")
async def resource_suggestion_decide(ask: Ask, resource_id: str) -> dict:
    p = await ask.person()
    r = await service.decide_suggestion(ask.store, p, resource_id, ask.body)
    await ask.log(p, "Decide a suggestion", f"Suggestion “{r['title']}”: {r['suggestion']}",
                  resourceId=r["id"], fields={"suggestion": {"from": "waiting", "to": r["suggestion"]}})
    return {"resource": await service.own_page(ask.store, p, resource_id)}


# --- its versions ---------------------------------------------------------------------------


@_post("/{resource_id}/versions/new")
async def resource_version_new(ask: Ask, resource_id: str) -> dict:
    p = await ask.person()
    r = await service.managed(ask.store, p, resource_id)
    v = await service.add_version(ask.store, p, r, ask.body)
    await ask.log(p, "Add a version", f"Added a draft version of “{r['title']}”", resourceId=r["id"],
                  versionId=v["id"])
    return {"versionId": v["id"]}


@_post("/{resource_id}/versions/{version_id}/upload")
async def resource_upload(ask: Ask, resource_id: str, version_id: str) -> dict:
    """A link by which the browser sends the file straight to the storage."""
    return {"upload": await service.upload(ask.store, storage(), get_settings(), await ask.person(),
                                           resource_id, version_id, ask.body)}


@_post("/{resource_id}/versions/{version_id}/uploaded")
async def resource_uploaded(ask: Ask, resource_id: str, version_id: str) -> dict:
    return {"file": await service.uploaded(ask.store, storage(), await ask.person(), resource_id,
                                           version_id, ask.body)}


@_post("/{resource_id}/versions/{version_id}/summary")
async def resource_summary(ask: Ask, resource_id: str, version_id: str) -> dict:
    """Save the summary, or ask for a draft (RS11). Without a key, or past the
    chapter's limit, the answer says to write it by hand."""
    settings = get_settings()
    return await service.summarise(ask.store, await ask.person(), resource_id, version_id, ask.body,
                                   storage=storage(), settings=settings, claude=claude(settings))


@_post("/{resource_id}/versions/{version_id}/publish")
async def resource_publish(ask: Ask, resource_id: str, version_id: str) -> dict:
    p = await ask.person()
    before = await service.managed(ask.store, p, resource_id)
    r = await service.publish(ask.store, p, resource_id, version_id)
    await ask.log(p, "Publish a version", f"Published version {r['version_number']} of “{r['title']}”",
                  resourceId=r["id"], versionId=version_id,
                  fields={"version": {"from": before["version_number"], "to": r["version_number"]}})
    return {"resource": await service.own_page(ask.store, p, resource_id)}
