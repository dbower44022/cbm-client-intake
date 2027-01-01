"""The addresses of the verification and repair of defects (#170), under
``/central/api/repairs``. Three kinds, never mixed:

- **The program's** (``/work`` and ``/runs/…``) take the program's key as a
  bearer token, and nothing else: no person's session, no chapter's token, no
  publishing key. The program's key opens nothing outside these addresses.
- **A person's** (the rest but one) read the roles again on every request. Anyone but
  the support team and the committee is answered 404 in the words of a report
  that does not exist, a report's own reporter included.

- **The coordinator's** (``/approved``) takes the publishing key of the release
  notes, which the coordinator already holds: the commits approved for release,
  to read and no more.

All of them answer 404 unless ``CENTRAL_SERVICES`` and
``DEFECT_VERIFICATION`` are both on, read per request. Nothing here is part of
the chapter API. The rules are in ``service.py``.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from central import reports
from central.service import Refused
from core.config import get_settings

from . import cleaning, service
from .store import defect_store

router = APIRouter(prefix="/repairs", tags=["central-repairs"])
NO_STORE = {"Cache-Control": "private, no-store"}


def switched_on() -> bool:
    s = get_settings()
    return bool(s.central_services and s.defect_verification)


def store() -> Any:
    found = defect_store(get_settings())
    if found is None:
        raise HTTPException(status_code=503, detail=(
            "Central services needs the application database, which this deployment does not have."))
    return found


def _people() -> Any:
    from ..router import _people

    return _people()


def _reports() -> Any:
    from ..router import _reports

    return _reports()


def _on() -> None:
    if not switched_on():
        raise HTTPException(status_code=404, detail=service.OFF)


def _http(exc: Refused) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=exc.detail)


# --- the program ------------------------------------------------------------------------------


async def _program(request: Request) -> dict[str, Any]:
    """The request's body, once the key is checked."""
    _on()
    try:
        await service.check_key(store(), request.headers.get("authorization", ""))
        length = request.headers.get("content-length", "")
        raw = b"" if length.isdigit() and int(length) > service.MAX_BODY_BYTES else await request.body()
        if not raw and length not in ("", "0") or len(raw) > service.MAX_BODY_BYTES:
            raise Refused(413, "The request is too large.")
        body = json.loads(raw or b"{}")
    except Refused as exc:
        raise _http(exc)
    except ValueError:
        raise HTTPException(status_code=400, detail="The request is not JSON.")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="The request is not an object.")
    version = body.get("programVersion")
    await store().heard(service._now(), version[:40] if isinstance(version, str) else "")
    return body


@router.post("/work")
async def work(request: Request) -> dict:
    """The next run, or none and why. Asked every five minutes."""
    await _program(request)
    from ..router import _chapter_names

    return await service.take(store(), _people(), _reports(), await _chapter_names(), get_settings())


@router.post("/runs/{run_id}/{what}")
async def run(run_id: str, what: str, request: Request) -> Any:
    """``progress``, ``others``, ``screenshot``, ``findings``, ``repair`` or ``stopped``."""
    body = await _program(request)
    s, people, held, lease = store(), _people(), _reports(), body.get("lease")
    try:
        if what == "progress":
            return await service.progress(s, run_id, body)
        if what == "others":
            return {"reports": await service.others(s, held, run_id, lease)}
        if what == "screenshot":
            kind, data = await service.screenshot(s, held, run_id, lease)
            return Response(data, media_type=kind, headers=NO_STORE)
        if what == "findings":
            return await service.findings(s, people, held, run_id, body)
        if what == "repair":
            return await service.repaired(s, people, held, run_id, body)
        if what == "stopped":
            return await service.stopped(s, people, held, run_id, body)
    except Refused as exc:
        raise _http(exc)
    raise HTTPException(status_code=404, detail="Unknown request.")


# --- the coordinator --------------------------------------------------------------------------------


@router.get("/approved")
async def approved(request: Request) -> dict:
    """The commits approved for release. The coordinator releases exactly that
    commit, or nothing (``coordination/coordinator.md``)."""
    from .. import release_notes
    from ..router import _notes

    _on()
    try:
        await release_notes.check_key(_notes(), request.headers.get("authorization", ""))
    except Refused as exc:
        raise _http(exc)
    return {"approved": await service.approved(store(), await _reports().list())}


# --- the support team, the committee and the Developers --------------------------------------------


async def _staff(request: Request) -> dict[str, Any]:
    from ..router import _identity

    _on()
    who = await _identity(request)
    if not reports.sees_all(who):
        raise HTTPException(status_code=404, detail=reports.NOT_FOUND)
    return who


async def _report(request: Request, report_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    who = await _staff(request)
    row = await _reports().get(report_id)
    if not row:
        raise HTTPException(status_code=404, detail=reports.NOT_FOUND)
    return who, row


@router.get("/overview")
async def overview(request: Request) -> dict:
    who = await _staff(request)
    return await service.overview(store(), await _reports().list(), get_settings(), who)


@router.post("/one-more")
async def one_more(request: Request) -> dict:
    who = await _staff(request)
    try:
        await service.allow_one_more(store(), _people(), await _reports().list(), get_settings(), who)
    except Refused as exc:
        raise _http(exc)
    return await service.overview(store(), await _reports().list(), get_settings(), who)


@router.get("/reports/{report_id}")
async def report(report_id: str, request: Request) -> dict:
    who, row = await _report(request, report_id)
    return await service.view(store(), row, who, get_settings())


@router.get("/reports/{report_id}/cleaned")
async def cleaned(report_id: str, request: Request) -> dict:
    """What Claude is given of this report, for a person to read."""
    from ..router import _chapter_names

    _, row = await _report(request, report_id)
    names = await _chapter_names()
    return {"cleaned": cleaning.cleaned(row, await _reports().events(row["id"]), names.get(row["chapter_id"], ""))}


@router.post("/reports/{report_id}/{what}")
async def act(report_id: str, what: str, request: Request) -> dict:
    """``verify``, ``full``, ``plan`` or ``repair``; the last two carry a decision."""
    from ..router import _body

    who, row = await _report(request, report_id)
    body = await _body(request)
    s, people = store(), _people()
    try:
        if what == "verify":
            await service.verify_again(s, people, row, who)
        elif what == "full":
            await service.release_full(s, people, row, who)
        elif what == "plan":
            await service.decide_plan(s, people, row, who, body)
        elif what == "repair":
            await service.decide_repair(s, people, row, who, body)
        else:
            raise Refused(404, "Unknown change.")
    except Refused as exc:
        raise _http(exc)
    return await service.view(s, row, who, get_settings())


async def _repair(request: Request, report_id: str) -> dict[str, Any]:
    _, row = await _report(request, report_id)
    w = await service.work_of(store(), row)
    if not w.repair:
        raise HTTPException(status_code=404, detail="This report has no finished repair.")
    return w.repair


@router.get("/reports/{report_id}/patch")
async def patch(report_id: str, request: Request) -> dict:
    """The change itself, line by line, as text."""
    repair = await _repair(request, report_id)
    return {"commit": repair["commit_id"], "patch": (await store().whole("repair", repair["id"]))["patch"]}


@router.get("/reports/{report_id}/pictures/{picture_id}")
async def picture(report_id: str, picture_id: str, request: Request) -> Response:
    repair = await _repair(request, report_id)
    found = await store().whole("picture", picture_id)
    if not found or found["repair_id"] != repair["id"]:
        raise HTTPException(status_code=404, detail="There is no such picture.")
    return Response(found["data"], media_type=found["content_type"], headers=NO_STORE)
