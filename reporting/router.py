"""The chapter's side of the central sign-in (prds/central-services-plan.md
CS7, phase 2).

Phase 3 (CS8, CS10, CS20): ``GET /reporting/api/state`` tells Help whether
its two buttons open the central report form, and ``POST /reporting/api/reports``
saves a report here before anything is sent, then tries to send it at once;
the worker sends whatever is still waiting.

``GET /reporting/open`` is what the home page's *Central services* tile opens.
It re-reads the person's sign-in from this chapter's CRM, so a sign-in that
has ended, or an account that was deleted, opens nothing; asks the central
system for a one-time ticket; and sends the browser there. A refusal is shown
in words on a page of its own.
"""

from __future__ import annotations

import logging
from html import escape

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from assignments.auth import AuthError, clear_session, current_user, refresh_membership, set_session
from core.config import get_settings

from . import delivery, service
from .store import link_store, queue_store

router = APIRouter(tags=["reporting"])
log = logging.getLogger("cbm_intake.reporting")


def _page(text: str, status: int) -> HTMLResponse:
    from core import branding

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="cbm-org" content="{{{{org}}}}" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Central services · {{{{org}}}}</title>
  <link rel="stylesheet" href="/shared/tokens.css" />
  <link rel="stylesheet" href="/central/styles.css" />
</head>
<body>
  <main class="cbm-container cs">
    <header class="cs__header"><div><h1>Central services</h1></div></header>
    <p class="cs__pagemsg" role="alert">{escape(text)}</p>
    <p><a class="cbm-button cbm-button--secondary" href="/">Home</a></p>
  </main>
  <script src="/shared/busy.js"></script>
  <script src="/shared/textsize.js"></script>
</body>
</html>"""
    return HTMLResponse(branding.render_text(page), status_code=status)


@router.get("/reporting/open")
async def open_central(request: Request):
    settings = get_settings()
    user = current_user(request)
    if not user:
        return RedirectResponse("/?next=" + "/reporting/open", status_code=303)
    try:
        # The chapter sign-in must still be alive, and the email comes with it.
        user = await refresh_membership(settings, user)
        set_session(request, user)
    except AuthError:
        clear_session(request)
        return RedirectResponse("/?next=" + "/reporting/open", status_code=303)
    try:
        target = await service.open_central(settings, link_store(settings), user)
    except service.NotOpened as exc:
        log.info("central services: not opened for %s: %s", user.get("userName"), exc)
        return _page(str(exc), 409)
    return RedirectResponse(target, status_code=303)


# --- phase 3: reports (CS8, CS10, CS20) ------------------------------------------------------


async def _can_report(settings) -> bool:
    if not settings.central_reporting:
        return False
    try:
        store = link_store(settings)
        return delivery.can_report(settings, await store.get() if store is not None else None)
    except Exception as exc:  # noqa: BLE001 — Help falls back to email, never breaks
        log.warning("central services: the link could not be read: %s", exc)
        return False


@router.get("/reporting/api/state")
async def report_state(request: Request) -> dict:
    """Whether Help's two buttons open the central report form."""
    if not current_user(request):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return {"reports": await _can_report(get_settings())}


async def _send_now(report_id: str) -> None:
    settings = get_settings()
    try:
        await delivery.deliver_due(settings, link_store(settings), queue_store(settings),
                                   report_id=report_id)
    except Exception as exc:  # noqa: BLE001 — the worker tries again within a minute
        log.warning("central services: the first try to send report %s failed: %s",
                    report_id[:8].upper(), exc)


@router.post("/reporting/api/reports")
async def file_report(request: Request, background: BackgroundTasks) -> dict:
    """Save a report here first (CS20); the member is told it is saved."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    if not await _can_report(settings):
        raise HTTPException(status_code=409, detail=(
            "Reports to central services are not available on this application now. Close this "
            "form and open Help again: Report a defect will send your report by email instead."))
    raw = await request.body()
    from central.reports import MAX_REPORT_BODY_BYTES

    if len(raw) > MAX_REPORT_BODY_BYTES:
        raise HTTPException(status_code=413, detail=(
            "The report is too large to send. Remove the screenshot and send it again."))
    import json

    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(status_code=400, detail="The report could not be read. Try again.")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="The report could not be read. Try again.")
    try:
        saved = await delivery.capture(settings, queue_store(settings), user, body,
                                       browser=request.headers.get("user-agent", ""))
    except delivery.NotSaved as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    background.add_task(_send_now, saved["id"])
    return {"status": "saved", **saved}
