"""The chapter API's course endpoints (prds/145-course-editor-plan.md D9, D12;
API 1.5). Mounted on ``central.router.chapter_router``, so they sit under
``/central/api/v1`` with every other route chapters call, and answer 404
unless both ``CENTRAL_SERVICES`` and ``CENTRAL_COURSES`` are on (read per
request). A chapter proves itself with its token, as for every other call.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from core.config import get_settings

from .. import contract
from .. import service as central_service
from . import service
from .store import course_store

chapter_router = APIRouter(tags=["central-chapters"])

OFF = "Courses are not switched on at the central system."


def _on() -> None:
    settings = get_settings()
    if not settings.central_services:
        raise HTTPException(status_code=404, detail="Central services is not switched on.")
    if not settings.central_courses:
        raise HTTPException(status_code=404, detail=OFF)


def _courses():
    store = course_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return store


async def _chapter(request: Request) -> dict:
    """The authenticated chapter; its request body is read and ignored (a
    chapter ahead of this central system may send fields it does not know)."""
    from ..router import _chapter_body, _store

    await _chapter_body(request)
    return await central_service.authenticate(_store(), request.headers.get("authorization", ""),
                                              request.headers)


def _versioned(**fields) -> dict:
    return {"apiVersion": contract.API_VERSION, "majors": list(contract.MAJORS), **fields}


@chapter_router.post("/courses/version")
async def courses_version(request: Request):
    """The published set's version and count (D9): the chapter fetches only
    when the version changed."""
    from ..router import _refused

    _on()
    try:
        await _chapter(request)
        return _versioned(**await service.published_version(_courses()))
    except central_service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/courses")
async def courses(request: Request):
    """Every published course, as its texts and its pictures by name and digest."""
    from ..router import _refused

    _on()
    try:
        await _chapter(request)
        return _versioned(**await service.published_set(_courses()))
    except central_service.Refused as exc:
        return _refused(exc)


@chapter_router.post("/courses/pictures/{digest}")
async def course_picture(digest: str, request: Request):
    """One picture a published revision shows, as a data address. Any other
    digest answers 404 in the same words, a draft's picture included."""
    from ..router import _refused

    _on()
    try:
        await _chapter(request)
        try:
            picture = await service.published_picture(_courses(), digest)
        except LookupError as exc:
            raise central_service.Refused(404, str(exc))
        return _versioned(picture=picture)
    except central_service.Refused as exc:
        return _refused(exc)
