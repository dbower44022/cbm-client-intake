"""The chapter's side of the central sign-in (prds/central-services-plan.md
CS7, phase 2).

``GET /reporting/open`` is what the home page's *Central services* tile opens.
It re-reads the person's sign-in from this chapter's CRM, so a sign-in that
has ended, or an account that was deleted, opens nothing; asks the central
system for a one-time ticket; and sends the browser there. A refusal is shown
in words on a page of its own.
"""

from __future__ import annotations

import logging
from html import escape

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from assignments.auth import AuthError, clear_session, current_user, refresh_membership, set_session
from core.config import get_settings

from . import service
from .store import link_store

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
