"""The Resources tab's API (prds/158-resources-design-plan.md, task 6): the
central Committee's review and the administrator's part, under
``/central/api/resources``.

Mounted on ``central.router.router``, so it signs people in as the other
central screens do (CS7, ``central/access.py``). It answers 404 unless both
``CENTRAL_SERVICES`` and ``CENTRAL_RESOURCES`` are on, read per request. Every
rule is in ``review.py``, and every action is written to the central history,
category *Resources*. What a reviewer opens is an access record, never history.

A signed address is answered as ``secretLink`` or ``secretUpload``: whoever has
it can use it until it expires, and ``busy.js`` and ``central/reports.py`` keep
a value named *secret* out of a defect report.
"""

from __future__ import annotations

import functools
import inspect
from typing import Any, Awaitable, Callable, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from core.config import get_settings

from ..service import Refused
from . import files, review, service
from .router import OFF, claude, storage
from .store import resource_store

router = APIRouter(prefix="/resources", tags=["central"])

#: A changed field, as the History tab names it.
FIELD_WORDS = {"category_id": "category", "change_note": "what changed", "video_url": "video address"}


class Desk:
    """One request: who is asking, its body, the record store and the chapters' names."""

    def __init__(self, who: dict, body: dict, store: Any, chapters: list[dict]) -> None:
        self.who, self.body, self.store, self.chapters = who, body, store, chapters
        self.names = {c["id"]: c["name"] for c in chapters}
        self.settings = get_settings()

    @property
    def reviewer(self) -> service.Person:
        return review.reviewer(self.who)

    async def log(self, action: str, summary: str, fields: Optional[dict] = None, *,
                  chapter_id: Optional[str] = None, **extra: Any) -> None:
        from ..router import _log

        cid = self.who.get("chapterId") or "" if chapter_id is None else chapter_id
        await _log(self.who, action, {"id": cid, "name": self.names.get(cid, "")}, summary,
                   {FIELD_WORDS.get(k, k): v for k, v in (fields or {}).items()},
                   category=service.CATEGORY, extra=extra)


def _on(method: str, path: str) -> Callable:
    """An endpoint: switched on, the person known, refusals in words."""
    def wrap(work: Callable[..., Awaitable[dict]]) -> Callable:
        @functools.wraps(work)
        async def run(request: Request, **ids: str) -> Any:
            from ..router import _body, _identity, _store

            settings = get_settings()
            if not settings.central_services:
                raise HTTPException(status_code=404, detail="Central services is not switched on.")
            if not settings.central_resources:
                raise HTTPException(status_code=404, detail=OFF)
            who = await _identity(request)
            store = resource_store(settings)
            if store is None:
                raise HTTPException(status_code=503, detail=(
                    "Central services needs the application database, which this deployment does not have."))
            body = await _body(request) if method == "POST" else {}
            try:
                return await work(Desk(who, body, store, await _store().list()), **ids)
            except Refused as exc:
                return JSONResponse({"detail": exc.detail}, status_code=exc.status)

        # FastAPI reads the path's names from the signature.
        names = [p for p in inspect.signature(work).parameters if p != "desk"]
        run.__signature__ = inspect.Signature(  # type: ignore[attr-defined]
            [inspect.Parameter("request", inspect.Parameter.KEYWORD_ONLY, annotation=Request),
             *(inspect.Parameter(n, inspect.Parameter.KEYWORD_ONLY, annotation=str) for n in names)])
        router.add_api_route(path, run, methods=[method])
        return work
    return wrap


@_on("GET", "")
async def overview(desk: Desk) -> dict:
    """What the person may do here, what waits, and what the page's forms offer."""
    may = review.reviews(desk.who)
    out = {"mayReview": may, "mayAdminister": review.administers(desk.who), "waiting": 0, "openFlags": 0,
           "types": {k: v for k, v in files.TYPES.items()}, "transcripts": list(service.TRANSCRIPTS),
           "fileMinutes": files.reading_seconds(desk.settings, "") // 60,
           "videoHours": files.reading_seconds(desk.settings, files.VIDEO) // 3600}
    if may:
        out["waiting"] = len(await desk.store.find("submission", status="waiting"))
        out["openFlags"] = sum(f["status"] == "open" for f in await review.flags(
            desk.store, desk.reviewer, desk.names))
    return out


# --- submissions ----------------------------------------------------------------------------


@_on("GET", "/submissions")
async def submission_list(desk: Desk) -> dict:
    return {"submissions": await review.submissions(desk.store, desk.reviewer, desk.names)}


@_on("GET", "/submissions/{submission_id}")
async def submission(desk: Desk, submission_id: str) -> dict:
    return {"submission": await review.submission(desk.store, desk.reviewer, submission_id, desk.names)}


@_on("POST", "/submissions/{submission_id}/open")
async def submission_open(desk: Desk, submission_id: str) -> dict:
    return {"secretLink": await review.open_submitted(
        desk.store, storage(), desk.settings, desk.reviewer, submission_id, desk.body.get("role"))}


@_on("POST", "/submissions/{submission_id}/summary")
async def submission_summary(desk: Desk, submission_id: str) -> dict:
    s, r, out = await review.summarise_submitted(
        desk.store, storage(), desk.settings, claude(desk.settings), desk.reviewer, submission_id, desk.body)
    if out.pop("changed"):
        await desk.log("Draft a summary" if out["drafted"] else "Change a summary",
                       f"{'Drafted' if out['drafted'] else 'Changed'} the summary of “{r['title']}”",
                       chapter_id=s["chapter_id"], resourceId=r["id"], submissionId=s["id"])
    return out


async def _decide(desk: Desk, submission_id: str, decision: str) -> dict:
    s, r = await review.decide(desk.store, desk.reviewer, submission_id, decision, desk.body)
    word = {"approve": "Approve a submission", "return": "Return a submission",
            "decline": "Decline a submission"}[decision]
    chapter = desk.names.get(s["chapter_id"], "")
    await desk.log(word, f"{word.split()[0]}{'d' if word.split()[0][-1] == 'e' else 'ed'} “{r['title']}” "
                         f"from {chapter}" + (f": {s['decision_note']}" if s["decision_note"] else ""),
                   {"status": {"from": "waiting", "to": s["status"]}}, chapter_id=s["chapter_id"],
                   resourceId=r["id"], submissionId=s["id"], versionId=s["version_id"])
    return {"submission": await review.submission(desk.store, desk.reviewer, submission_id, desk.names)}


@_on("POST", "/submissions/{submission_id}/approve")
async def submission_approve(desk: Desk, submission_id: str) -> dict:
    return await _decide(desk, submission_id, "approve")


@_on("POST", "/submissions/{submission_id}/return")
async def submission_return(desk: Desk, submission_id: str) -> dict:
    return await _decide(desk, submission_id, "return")


@_on("POST", "/submissions/{submission_id}/decline")
async def submission_decline(desk: Desk, submission_id: str) -> dict:
    return await _decide(desk, submission_id, "decline")


# --- flags ----------------------------------------------------------------------------------


@_on("GET", "/flags")
async def flag_list(desk: Desk) -> dict:
    return {"flags": await review.flags(desk.store, desk.reviewer, desk.names)}


@_on("POST", "/flags/{flag_id}/decide")
async def flag_decide(desk: Desk, flag_id: str) -> dict:
    r, f = await service.decide_flag(desk.store, desk.reviewer, service._ref(flag_id), desk.body)
    await desk.log("Answer a flag", f"Answered a flag on “{r['title']}”: {f['reply']}",
                   {"status": {"from": "open", "to": f["status"].replace("_", " ")}},
                   resourceId=r["id"], flagId=f["id"])
    return {"flag": {"id": f["id"], "status": f["status"], "reply": f["reply"]}}


# --- categories -----------------------------------------------------------------------------


@_on("GET", "/categories")
async def category_list(desk: Desk) -> dict:
    desk.reviewer
    return {"categories": await review.categories(desk.store)}


@_on("POST", "/categories")
async def category_add(desk: Desk) -> dict:
    desk.reviewer
    c = await review.add_category(desk.store, desk.body)
    await desk.log("Add a category", f"Added the category {c['name']}", categoryId=c["id"])
    return await category_list(desk)


@_on("POST", "/categories/{category_id}/edit")
async def category_edit(desk: Desk, category_id: str) -> dict:
    desk.reviewer
    c, changes = await review.edit_category(desk.store, category_id, desk.body)
    if changes:
        await desk.log("Edit a category", f"Changed the category {c['name']}", changes, categoryId=c["id"])
    return await category_list(desk)


@_on("POST", "/categories/{category_id}/move")
async def category_move(desk: Desk, category_id: str) -> dict:
    desk.reviewer
    by = desk.body.get("by")
    c = await review.move_category(desk.store, category_id, by)
    await desk.log("Move a category", f"Moved the category {c['name']} {'up' if by < 0 else 'down'}",
                   categoryId=c["id"])
    return await category_list(desk)


@_on("POST", "/categories/{category_id}/retire")
async def category_retire(desk: Desk, category_id: str) -> dict:
    desk.reviewer
    c = await review.retire_category(desk.store, category_id, True)
    await desk.log("Retire a category", f"Retired the category {c['name']}",
                   {"status": {"from": "offered", "to": "retired"}}, categoryId=c["id"])
    return await category_list(desk)


@_on("POST", "/categories/{category_id}/restore")
async def category_restore(desk: Desk, category_id: str) -> dict:
    desk.reviewer
    c = await review.retire_category(desk.store, category_id, False)
    await desk.log("Bring back a category", f"Brought back the category {c['name']}",
                   {"status": {"from": "retired", "to": "offered"}}, categoryId=c["id"])
    return await category_list(desk)


# --- the administrator's part (RD5, RD7) ----------------------------------------------------


@_on("GET", "/limits")
async def limit_list(desk: Desk) -> dict:
    review.administrator(desk.who)
    return await review.limits(desk.store, desk.settings, desk.chapters)


@_on("POST", "/limits/{chapter_id}")
async def limit_set(desk: Desk, chapter_id: str) -> dict:
    from ..router import _actor

    review.administrator(desk.who)
    chapter = next((c for c in desk.chapters if c["id"] == chapter_id), None)
    if "limit" not in desk.body:
        raise Refused(400, "Enter the limit in dollars a month.")
    change = await review.set_limit(desk.store, desk.settings, chapter, desk.body["limit"], _actor(desk.who))
    await desk.log("Change a chapter's limit", f"Set {chapter['name']}'s monthly limit for the assistant to "
                   f"${change['to']:,.2f}", {"monthly limit": change}, chapter_id=chapter_id)
    return await limit_list(desk)


@_on("POST", "/person")
async def person_find(desk: Desk) -> dict:
    """How much is recorded of one person. A POST, so that no id is in an address."""
    from ..router import _people

    review.administrator(desk.who)
    return {"person": await review.history_of(desk.store, _people(), desk.body, desk.names)}


@_on("POST", "/person/remove")
async def person_remove(desk: Desk) -> dict:
    """*Remove a person's history*. The entry it leaves names nobody: it would
    keep what was asked to be removed."""
    from ..router import _people

    review.administrator(desk.who)
    p = await review.forget(desk.store, _people(), desk.body, desk.names)
    await desk.log("Remove a person's history",
                   f"Removed the resources history of one {p['kind']} of {p['chapter']}: {p['opened']} opened, "
                   f"{p['rated']} rated, {p['flagged']} flagged. The counts stay.", chapter_id=p["chapterId"])
    return {"person": p}


# --- the network's resources ----------------------------------------------------------------


@_on("GET", "/library")
async def library(desk: Desk) -> dict:
    return {"resources": await review.library(desk.store, desk.reviewer, desk.names)}


async def _page(desk: Desk, resource_id: str) -> dict:
    return {"resource": await review.one(desk.store, desk.reviewer, resource_id, desk.names)}


@_on("GET", "/library/{resource_id}")
async def resource(desk: Desk, resource_id: str) -> dict:
    return await _page(desk, resource_id)


@_on("POST", "/library/{resource_id}/open")
async def resource_open(desk: Desk, resource_id: str) -> dict:
    """The file of any version, a draft's too: the Committee manages them all."""
    p = desk.reviewer
    if not desk.body.get("versionId"):
        raise Refused(404, service.NO_VERSION)
    return {"secretLink": await service.open_file(desk.store, storage(), desk.settings, p,
                                            service._ref(resource_id), desk.body)}


@_on("POST", "/library/{resource_id}/edit")
async def resource_edit(desk: Desk, resource_id: str) -> dict:
    r = await service.managed(desk.store, desk.reviewer, service._ref(resource_id))
    changes = await service.edit(desk.store, r, desk.body)
    if changes:
        if "category_id" in changes:
            name = {c["id"]: c["name"] for c in await desk.store.find("category")}
            changes["category_id"] = {k: name.get(v, "") for k, v in changes["category_id"].items()}
        await desk.log("Edit a resource", f"Changed “{r['title']}”", changes, resourceId=r["id"])
    return await _page(desk, resource_id)


@_on("POST", "/library/{resource_id}/retire")
async def resource_retire(desk: Desk, resource_id: str) -> dict:
    before = await service.managed(desk.store, desk.reviewer, service._ref(resource_id))
    await service.retire(desk.store, desk.reviewer, before["id"])
    await desk.log("Retire a resource", f"Retired “{before['title']}” for the whole network",
                   {"status": {"from": before["status"], "to": "retired"}}, resourceId=before["id"])
    return await _page(desk, resource_id)


@_on("POST", "/library/{resource_id}/versions")
async def version_new(desk: Desk, resource_id: str) -> dict:
    r, v = await review.start(desk.store, desk.reviewer, resource_id, desk.body)
    await desk.log("Prepare a revision", f"Started a new version of “{r['title']}”", resourceId=r["id"],
                   versionId=v["id"])
    return await _page(desk, resource_id)


@_on("POST", "/library/{resource_id}/versions/{version_id}/edit")
async def version_edit(desk: Desk, resource_id: str, version_id: str) -> dict:
    r, changes = await review.edit_draft(desk.store, desk.reviewer, resource_id, version_id, desk.body)
    if changes:
        await desk.log("Edit a revision", f"Changed the new version of “{r['title']}”", changes,
                       resourceId=r["id"], versionId=version_id)
    return await _page(desk, resource_id)


@_on("POST", "/library/{resource_id}/versions/{version_id}/upload")
async def version_upload(desk: Desk, resource_id: str, version_id: str) -> dict:
    """A link by which the browser sends the file straight to the storage."""
    return {"secretUpload": await service.upload(desk.store, storage(), desk.settings, desk.reviewer,
                                           service._ref(resource_id), service._ref(version_id), desk.body)}


@_on("POST", "/library/{resource_id}/versions/{version_id}/uploaded")
async def version_uploaded(desk: Desk, resource_id: str, version_id: str) -> dict:
    p = desk.reviewer
    f = await service.uploaded(desk.store, storage(), p, service._ref(resource_id),
                               service._ref(version_id), desk.body)
    r = await service.managed(desk.store, p, resource_id)
    what = "a transcript" if f["role"] == "transcript" else "a file"
    await desk.log("Send a file", f"Sent {what} for the new version of “{r['title']}”", resourceId=r["id"],
                   versionId=version_id, fileId=f["id"])
    return await _page(desk, resource_id)


@_on("POST", "/library/{resource_id}/versions/{version_id}/remove-file")
async def version_remove_file(desk: Desk, resource_id: str, version_id: str) -> dict:
    p = desk.reviewer
    f = await service.remove_file(desk.store, p, service._ref(resource_id), service._ref(version_id),
                                  desk.body.get("fileId"))
    r = await service.managed(desk.store, p, resource_id)
    what = "the transcript" if f["role"] == "transcript" else "the file"
    await desk.log("Remove a file", f"Removed {what} from the new version of “{r['title']}”",
                   resourceId=r["id"], versionId=version_id, fileId=f["id"])
    return await _page(desk, resource_id)


@_on("POST", "/library/{resource_id}/versions/{version_id}/summary")
async def version_summary(desk: Desk, resource_id: str, version_id: str) -> dict:
    p = desk.reviewer
    r, v = await service.draft(desk.store, p, service._ref(resource_id), service._ref(version_id))
    out = await review.summarise(desk.store, storage(), desk.settings, claude(desk.settings), p, r, v, desk.body)
    if out.pop("changed"):
        await desk.log("Draft a summary" if out["drafted"] else "Change a summary",
                       f"{'Drafted' if out['drafted'] else 'Changed'} the summary of “{r['title']}”",
                       resourceId=r["id"], versionId=v["id"])
    return out


@_on("POST", "/library/{resource_id}/versions/{version_id}/publish")
async def version_publish(desk: Desk, resource_id: str, version_id: str) -> dict:
    before, after = await review.publish(desk.store, desk.reviewer, resource_id, version_id, desk.body)
    await desk.log("Publish a revision", f"Published version {after['version_number']} of “{after['title']}” "
                   "for the whole network",
                   {"version": {"from": before["version_number"], "to": after["version_number"]}},
                   resourceId=after["id"], versionId=version_id)
    return await _page(desk, resource_id)
