"""The chapter API's endpoints for the shared email templates
(prds/179-review-email-templates-plan.md, task 4; API 1.8). Mounted on
``central.router.chapter_router``. They answer 404 unless ``CENTRAL_SERVICES``
and ``CENTRAL_TEMPLATES`` are both on, read per request. What each answers is
in ``central/contract.py``; the rules are in ``service.py``.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from fastapi import APIRouter, HTTPException, Request

from core.config import get_settings

from .. import contract
from .. import service as central_service
from . import service
from .store import Stores, template_stores

chapter_router = APIRouter(prefix="/email-templates", tags=["central-chapters"])

#: A chapter's list of local versions, and no more.
MAX_BODY = 256 * 1024


def switched_on() -> None:
    settings = get_settings()
    if not settings.central_services:
        raise HTTPException(status_code=404, detail="Central services is not switched on.")
    if not settings.central_templates:
        raise HTTPException(status_code=404, detail=service.OFF)


def stores() -> Stores:
    got = template_stores(get_settings())
    if got is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return got


async def _ask(request: Request, run: Callable[[dict[str, Any], dict[str, Any]], Awaitable[dict[str, Any]]]) -> Any:
    """Settle which chapter asks, then ``run(chapter, body)``."""
    from ..router import _chapter_body, _refused, _store

    switched_on()
    try:
        body = await _chapter_body(request, MAX_BODY)
        chapter = await central_service.authenticate(_store(), request.headers.get("authorization", ""), request.headers)
        try:
            answer = await run(chapter, body)
        except LookupError as exc:
            raise central_service.Refused(404, str(exc))
        except ValueError as exc:
            raise central_service.Refused(400, str(exc))
        return {"apiVersion": contract.API_VERSION, "majors": list(contract.MAJORS), **answer}
    except central_service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/version")
async def templates_version(request: Request) -> Any:
    return await _ask(request, lambda chapter, body: service.version(stores().library))


@chapter_router.post("")
async def templates(request: Request) -> Any:
    return await _ask(request, lambda chapter, body: service.released(stores().library))


@chapter_router.post("/files/{file_id}")
async def template_file(file_id: str, request: Request) -> Any:
    async def run(chapter: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
        return {"file": await service.file(stores().library, file_id)}
    return await _ask(request, run)


@chapter_router.post("/local")
async def templates_local(request: Request) -> Any:
    async def run(chapter: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
        return {"count": await service.set_local(stores().library, chapter["id"], body.get("templates"))}
    return await _ask(request, run)


@chapter_router.post("/reviews")
async def template_reviews(request: Request) -> Any:
    async def run(chapter: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
        from ..router import _people

        return {"people": await service.reviews(stores().drafts, await _people().list(), chapter["id"],
                                                str(body.get("userId") or ""))}
    return await _ask(request, run)
