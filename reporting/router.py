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

**Production and Testing** (prds/169-central-modes-plan.md CM7), while
``members.in_effect`` holds: an address names its central system with
``?system=`` (a connection's id, ``production`` or ``central``). One without a
name, from an older link, means the first connection.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from html import escape
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from assignments.auth import AuthError, clear_session, current_user, refresh_membership, set_session
from core.config import get_settings

from . import delivery, service
from .store import CONNECTIONS, FIRST, PRODUCTION, link_store, queue_store

router = APIRouter(tags=["reporting"])
log = logging.getLogger("cbm_intake.reporting")

# How long the form's Send waits for the first try to reach the central
# system (#122, Doug 12-19-26: the reference on the button). The reference
# a member follows in My reports is the central system's, which exists only
# once the report is accepted; a slower answer leaves the try running and
# the member is told the report is saved and waiting.
FIRST_SEND_WAIT_SECONDS = 6.0
_first_sends: set[asyncio.Task] = set()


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
async def open_central(request: Request, system: str = FIRST, draft: str = ""):
    """``draft`` is a shared email template's draft to open there first (#179);
    only an id is passed on."""
    settings = get_settings()
    if system not in CONNECTIONS:
        return _page("This link does not name a central system. Open Central services from the home page.", 404)
    try:
        draft = str(uuid.UUID(draft)) if draft else ""
    except ValueError:
        draft = ""
    parts = ([f"system={system}"] if system != FIRST else []) + ([f"draft={draft}"] if draft else [])
    asked = "?" + "&".join(parts) if parts else ""
    back = "/?next=/reporting/open" + quote(asked)
    user = current_user(request)
    if not user:
        return RedirectResponse(back, status_code=303)
    try:
        # The chapter sign-in must still be alive, and the email comes with it.
        user = await refresh_membership(settings, user)
        set_session(request, user)
    except AuthError:
        clear_session(request)
        return RedirectResponse(back, status_code=303)
    try:
        target = await service.open_central(settings, link_store(settings, system), user)
    except service.NotOpened as exc:
        log.info("central services: not opened for %s: %s", user.get("userName"), exc)
        return _page(str(exc), 409)
    return RedirectResponse(target + (f"&draft={draft}" if draft else ""), status_code=303)


# --- phase 3: reports (CS8, CS10, CS20) ------------------------------------------------------


async def _can_report(settings) -> bool:
    if not settings.central_reporting:
        return False
    from . import members

    try:
        return await members.any_connection(settings, delivery.can_report)
    except Exception as exc:  # noqa: BLE001 — Help falls back to email, never breaks
        log.warning("central services: the link could not be read: %s", exc)
        return False


@router.get("/reporting/api/state")
async def report_state(request: Request) -> dict:
    """Whether Help's two buttons open the central report form."""
    if not current_user(request):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    ok = await _can_report(settings)
    mine = both = False
    if ok:
        from . import members

        try:
            mine = await members.any_connection(settings, members.connected)
            both = await members.in_effect(settings)
        except Exception:  # noqa: BLE001 — Help still opens
            mine = False
    # More detail in a report (#121): Help passes it to the report form.
    out = {"reports": ok, "myReports": mine, "detail": bool(ok and settings.report_detail)}
    if both:  # the form asks where the report goes (#169, CM7)
        out["destinations"] = True
    return out


@router.get("/reporting/api/test-copy")
async def test_copy() -> dict:
    """Whether this application's own Central services page is the test copy
    beside production, so that the page carries its band (#169). It is asked
    without a sign-in: the band is there on every view of that page."""
    from . import members

    settings = get_settings()
    try:
        return {"testCopy": await members.in_effect(settings)}
    except Exception as exc:  # noqa: BLE001 — a warning is shown rather than lost
        log.warning("central services: the production link could not be read: %s", exc)
        return {"testCopy": True}


# --- release notes (prds/132-release-notes-plan.md, task 3) ----------------------------------


def _notes_reader(request: Request) -> dict:
    """The signed-in member, while ``RELEASE_NOTES`` is on; 404 otherwise.
    The central system alone shows no section (build choice 4)."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    if not settings.release_notes or settings.central_only_active:
        raise HTTPException(status_code=404, detail="Not found.")
    return user


@router.get("/reporting/api/release-notes")
async def release_notes(request: Request) -> dict:
    """The weeks the member may read, newest first (RN2). When the notes
    cannot be read here, ``state`` says why and ``words`` says it to the
    member: ``unconnected`` and ``older`` in a sentence (UI-29); a failed
    read is a 503 in words, which Help shows with Try again."""
    from . import notes

    user = _notes_reader(request)
    settings = get_settings()
    technical = notes.may_read_technical(settings, user)
    try:
        listed = await notes.fetch(settings, link_store(settings))
    except notes.NotShown as exc:
        if exc.state == "failed":
            raise HTTPException(status_code=503, detail=str(exc))
        return {"state": exc.state, "words": str(exc), "weeks": [], "technical": technical}
    return {"state": "ready", "words": "", "weeks": notes.weeks(listed, technical),
            "technical": technical}


@router.get("/reporting/api/release-notes/{note_id}")
async def release_note(note_id: str, request: Request) -> dict:
    """One note, drawn from its Markdown. A technical note asked for by a
    member outside the gate answers 404 in the missing-note words (RN3)."""
    from . import notes

    user = _notes_reader(request)
    settings = get_settings()
    try:
        listed = await notes.fetch(settings, link_store(settings))
    except notes.NotShown as exc:
        raise HTTPException(status_code=503 if exc.state == "failed" else 409, detail=str(exc))
    found = notes.find(listed, note_id, notes.may_read_technical(settings, user))
    if found is None:
        raise HTTPException(status_code=404, detail=notes.NOT_FOUND)
    return {"note": notes.page(found)}


async def _send_now(report_id: str) -> None:
    settings = get_settings()
    try:
        # By whichever connection the report names, and no other.
        await delivery.deliver_all(settings, queue_store(settings), report_id=report_id)
    except Exception as exc:  # noqa: BLE001 — the worker tries again within a minute
        log.warning("central services: the first try to send report %s failed: %s",
                    report_id[:8].upper(), exc)


@router.post("/reporting/api/reports")
async def file_report(request: Request) -> dict:
    """Save a report here first (CS20), then try to send it at once. The
    answer carries ``sent`` and, when the central system accepted it in
    time, its ``reference``: the one My reports shows (#122)."""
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
    from . import members

    destination = str(body.get("destination") or "")
    if not destination and await members.in_effect(settings):
        # Never assumed (CM7). A page opened before the switch asks nothing.
        raise HTTPException(status_code=422, detail=(
            "Choose Production or Testing first. If the form does not ask, reload the page and open "
            "it again: your typing is offered back."))
    try:
        saved = await delivery.capture(settings, queue_store(settings), user, body,
                                       browser=request.headers.get("user-agent", ""),
                                       destination=destination or FIRST)
    except delivery.NotSaved as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    # The first try runs as its own task: a slow central system never holds
    # the answer longer than the wait, and the try is never cancelled.
    task = asyncio.ensure_future(_send_now(saved["id"]))
    _first_sends.add(task)
    task.add_done_callback(_first_sends.discard)
    finished, _ = await asyncio.wait({task}, timeout=FIRST_SEND_WAIT_SECONDS)
    row = await queue_store(settings).get(saved["id"]) if finished else None
    central = str((row or {}).get("central_reference") or "")
    sent = bool(row and row.get("status") == "delivered" and central)
    # Until it is sent, the reference is this chapter's own: My reports
    # lists the report under it while it waits.
    return {"status": "saved", **saved, "sent": sent, "reference": central if sent else saved["reference"]}


# --- phase 5: My reports and the network's reports (CS18 to CS20) -----------------------------


def _member(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if not get_settings().central_reporting:
        raise HTTPException(status_code=404, detail="Not found.")
    return user


def _unavailable(exc: service.Unavailable) -> HTTPException:
    """The central system's words, kept: a 404 from its visibility rule stays
    a 404 in the same words as a missing report (CS11)."""
    status = getattr(exc, "status", 0)
    if status in (400, 404, 409, 413, 422):
        return HTTPException(status_code=status, detail=str(exc))
    return HTTPException(status_code=503, detail=str(exc))


@router.get("/reporting/api/mine")
async def my_reports(request: Request) -> dict:
    """The member's own reports, those waiting to send first (CS20); from
    both central systems, each naming its own, while there are two (#169)."""
    from . import members

    user = _member(request)
    settings = get_settings()
    if await members.in_effect(settings):
        return await members.my_reports_in_both(settings, queue_store(settings), user)
    return await members.my_reports(settings, link_store(settings), queue_store(settings), user)


@router.get("/reporting/api/network")
async def network_reports(request: Request) -> dict:
    """Every triaged report across the network, by its summary (CS19): only
    production's while there are two central systems, so that nobody is matched
    to a practice report (#169)."""
    from . import members

    user = _member(request)
    settings = get_settings()
    if await members.in_effect(settings):
        return {**await members.network(settings, link_store(settings, PRODUCTION), user),
                "system": PRODUCTION}
    return await members.network(settings, link_store(settings), user)


async def _act(request: Request, endpoint: str, report_id: str, body: dict | None = None,
               system: str = "") -> dict:
    """One act at the central system that holds the report (``system``)."""
    from . import members

    user = _member(request)
    settings = get_settings()
    if system and system not in CONNECTIONS:
        raise HTTPException(status_code=400, detail="This link does not name a central system. Reload the page.")
    try:
        report = await members.act(settings, link_store(settings, system or FIRST), user, endpoint,
                                   report_id, body)
    except service.Unavailable as exc:
        raise _unavailable(exc)
    return {"report": report}


async def _json(request: Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="The request could not be read. Try again.")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="The request could not be read. Try again.")
    return body


@router.post("/reporting/api/reports/{report_id}/seen")
async def report_seen(report_id: str, request: Request, system: str = "") -> dict:
    """The member opened their report: a question's 30-day clock starts the
    first time they see it (CS13)."""
    return await _act(request, "report_seen", report_id, system=system)


@router.post("/reporting/api/reports/{report_id}/reply")
async def report_reply(report_id: str, request: Request, system: str = "") -> dict:
    """The member answers in the conversation (CS18)."""
    body = await _json(request)
    text = str(body.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Write your reply first.")
    return await _act(request, "report_reply", report_id, {"text": text[:4000]}, system)


@router.post("/reporting/api/reports/{report_id}/follow")
async def report_follow(report_id: str, request: Request, system: str = "") -> dict:
    """Follow, support (*This is my problem too*), withdraw support, or stop
    following (CS19). A practice report is never followed (#169)."""
    from . import members

    _member(request)
    body = await _json(request)
    if system != PRODUCTION and await members.in_effect(get_settings()):
        raise HTTPException(status_code=409, detail="Only Production reports can be followed. Reload the page.")
    return await _act(request, "report_follow", report_id,
                      {"following": bool(body.get("following")), "supporting": bool(body.get("supporting"))}, system)


@router.post("/reporting/api/reminders/dismiss")
async def dismiss_reminder(request: Request) -> dict:
    """Dismiss one report Reminder for this member, on every computer, until
    a newer change raises it (UI-19)."""
    from datetime import datetime, timezone

    from .store import dismissal_store

    user = _member(request)
    body = await _json(request)
    key = str(body.get("key") or "").strip()
    if not key or ":" not in key:
        raise HTTPException(status_code=400, detail="This reminder cannot be dismissed. Reload the page.")
    store = dismissal_store(get_settings())
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Reminders cannot be dismissed on this application: it has no database. Tell a staff "
            "administrator."))
    await store.add(str(user.get("userId") or ""), key, datetime.now(timezone.utc))
    return {"dismissed": key}
