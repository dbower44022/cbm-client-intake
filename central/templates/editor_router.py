"""The *Email templates* tab's API (prds/179-review-email-templates-plan.md,
task 4), under ``/central/api/email-templates``.

The same addresses and answers as a chapter's template editor
(``comms/template_editor_router.py``), so one page script serves both; the
routes of a draft, its review and its Discussion are the same ones
(``comms/template_review_routes.py``). Every request re-reads the person's
roles (``central/access.py``). It answers 404 unless ``CENTRAL_SERVICES`` and
``CENTRAL_TEMPLATES`` are both on, and 403 in words without the Marketing
role. Every action is in the central history, category *Email templates*.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from comms import template_editor as editor
from comms import template_review as review
from comms.template_review_routes import Desk, PreviewIn, Seat, add_routes
from core.config import get_settings
from core.espo import EspoError, is_not_found

from . import service
from .library import Library
from .router import stores, switched_on

router = APIRouter(prefix="/email-templates", tags=["central"])
log = logging.getLogger("cbm_intake.central.templates")


async def _chapters() -> list[dict[str, Any]]:
    from ..router import _store

    return await _store().list()


async def _record(user: dict[str, Any], action: str, summary: str, *, template: dict[str, Any], fields: Any = None,
                  body_changed: bool = False) -> None:
    from ..router import _log

    extra = {k: v for k, v in template.items() if v}
    if body_changed:
        extra["bodyChanged"] = True
    await _log(user, action, {"id": user["chapterId"], "name": user["chapterName"]}, summary, fields,
               category=service.CATEGORY, extra=extra)


class _Desk(Desk):
    """The shared templates: the central system's own library and drafts."""

    async def seat(self, request: Request) -> Seat:
        from ..router import _actor, _identity

        switched_on()
        user = await _identity(request)
        if service.ROLE not in user["roles"]:
            raise HTTPException(status_code=403, detail=service.NO_ROLE)
        s, who = stores(), service.person(user, _actor(user))
        return Seat(user, Library(s.library, who.name), s.drafts, s.talk, who, service.rules(get_settings()))

    def refused_by_record(self, request: Request, exc: EspoError, message: str) -> HTTPException:
        if is_not_found(exc):
            return HTTPException(status_code=404, detail=(
                f"{message}: it is no longer on the central system. Someone may have retired the template."))
        log.warning("%s: %s", message, exc)
        return HTTPException(status_code=502, detail=f"{message}. Try again.")

    async def record(self, seat: Seat, done: review.Done) -> None:
        d = done.draft
        await _record(seat.user, done.action, done.summary, fields=done.fields, body_changed=done.body_changed, template={
            "templateId": d["template_id"], "template": d["name"], "draftId": d["id"], "draftVersion": d["version"]})

    async def page(self, seat: Seat, **which: Any) -> dict[str, Any]:
        return await service.more(stores(), await _chapters(), await super().page(seat, **which))

    async def group(self, seat: Seat) -> list[dict[str, str]]:
        from ..router import _chapter_names, _people

        return service.marketing(await _people().list(), await _chapter_names())

    async def tell(self, seat: Seat, draft: dict[str, Any]) -> list[str]:
        """The central system sends no email: each person's own chapter does,
        from what ``email_template_reviews`` tells it."""
        return [f"Their own chapter emails them within a few minutes: {', '.join(p['name'] for p in draft['notify'])}."]

    async def release(self, seat: Seat, draft_id: str, version: int) -> review.Done:
        return await service.release(seat.client, stores(), seat.who, seat.rules, await _chapters(), draft_id,
                                     version=version)


desk = _Desk()


@router.get("/session")
async def session(request: Request) -> dict:
    s = await desk.seat(request)
    return {"userName": s.user["userName"], "name": s.user["name"], "isAdmin": False, "review": True,
            "eventNames": list(editor.set_names(editor.SET_EVENTS) or ())}


@router.get("/templates")
async def list_templates(
    request: Request,
    q: str = Query(default=""),
    category: list[str] = Query(default=[]),
    set: str = Query(default=""),  # noqa: A002 — the filter's name on both pages
    draft: list[str] = Query(default=[]),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=editor.PAGE_SIZE, ge=1, le=editor.MAX_PAGE),
    orderBy: str = Query(default="name"),
    order: str = Query(default="asc"),
) -> dict:
    s = await desk.seat(request)
    with desk.in_words(request, "The templates could not be listed"):
        return await service.more_rows(stores(), await review.list_page(
            s.client, s.store, states=draft, q=q, category_id=category, which=set, offset=offset, limit=limit,
            order_by=orderBy, order=order, settings=s.rules))


@router.get("/categories")
async def list_categories(request: Request) -> dict:
    return await editor.categories((await desk.seat(request)).client)


@router.get("/templates/{template_id}")
async def read_template(template_id: str, request: Request) -> dict:
    s = await desk.seat(request)
    with desk.in_words(request, "The template could not be opened"):
        return await desk.page(s, template_id=template_id)


@router.post("/templates/{template_id}/preview")
async def preview_template(template_id: str, body: PreviewIn, request: Request) -> dict:
    s = await desk.seat(request)
    with desk.in_words(request, "The preview could not be made"):
        row = await stores().library.get(template_id)
        return service.preview(await editor.read_one(s.client, template_id, s.rules), (row or {}).get("revision") or 0)


@router.delete("/templates/{template_id}")
async def retire_template(template_id: str, request: Request) -> dict:
    """Retire it, and discard its open draft with it."""
    s = await desk.seat(request)
    with desk.in_words(request, "The template could not be retired"):
        before = await service.retire(s.client, template_id, s.rules)
    await _record(s.user, "Template retired", f"Retired the shared email template “{before['name']}”",
                  template={"templateId": template_id, "template": before["name"]},
                  fields={"state": {"from": review.IN_USE, "to": "Retired"}})
    try:
        with desk.in_words(request, "Its draft could not be discarded"):
            done = await review.template_deleted(s.store, s.talk, template_id)
            if done:
                await desk.record(s, done)
    except HTTPException as exc:       # the template is retired; its draft says so itself
        log.warning("the draft of retired template %s stays open: %s", template_id, exc.detail)
    return {"status": "ok", "name": before["name"]}


add_routes(router, desk)
