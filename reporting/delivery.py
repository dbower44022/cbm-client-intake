"""Reports from this chapter's application, kept and sent
(prds/central-services-plan.md CS8, CS10, CS20; phase 3).

- :func:`can_report`: whether Help's *Report a defect* and *Request an
  enhancement* open the central report form. They do while the connection is
  on, this chapter is enrolled at the address now set, and the central system,
  as last heard, offers reports (API 1.2). Otherwise they keep emailing the
  alert address, unchanged (``helpdesk/router.py``).
- :func:`capture`: the report saved in this chapter's own database before
  anything is sent, with the context the application adds (CS10). The member
  is told it is saved.
- :func:`deliver_due`: called by the worker every minute, and once at once by
  the web process right after a report is saved. Each report is sent with its
  id, so a report delivered twice is stored once at the central system. A
  report that fails waits and is tried again after :data:`BACKOFF_SECONDS`.
  Once the central system accepts it, this chapter's copy of the screenshot is
  deleted, so a client's screenshot is not kept in two places.
- **A report goes to its stored destination and nowhere else** (``destination``,
  prds/169-central-modes-plan.md): :func:`deliver_due` sends the reports of
  its link store's connection by that connection, and :func:`deliver_all`
  runs both. A report whose connection cannot send waits for it.
- :func:`alert_stuck`: a report still not delivered :data:`STUCK_HOURS` after
  it was saved, or one the central system refused outright, raises this
  chapter's alert once (plan, detail 9).

Decided in phase 3 and announced at stop 3 (plan, details 7 and 9): at most
ten of the browser's recent failures are attached; a screenshot is at most
1.5 MB; the stuck-report alert's limit is 24 hours; a report waiting to be
sent cannot be edited (it normally leaves within a minute, and phase 5's
conversation is where a reporter adds to a report).
"""

from __future__ import annotations

import base64
import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import parse_qs, urlparse

import httpx

from central import contract
from central import reports as rules
from core.version import __version__

from . import service
from .store import CONNECTIONS, FIRST, PRODUCTION, connection_of

log = logging.getLogger("cbm_intake.reporting")

#: How long a failed report waits before the next try: 1, 2, 5, then every
#: 10 minutes. Reports are few, so a short wait costs nothing and a report
#: filed while the central system was switched off leaves soon after it is back.
BACKOFF_SECONDS = (60, 120, 300, 600)
#: The stuck-report alert's limit (plan, detail 9).
STUCK_HOURS = 24
#: How long a claimed report is left to one process before another may try it.
LEASE_SECONDS = 120
#: Central answers that mean the report itself will never be taken.
PERMANENT = (400, 413, 422)

URGENCY = tuple(rules.URGENCY_WORDS)
_CRM_ID = re.compile(r"^[0-9a-f]{17}$|^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_ID_PARAMS = ("id", "record", "recordId", "engagement", "chapter", "event", "submission", "report")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def can_report(settings: Any, link: Optional[dict[str, Any]], connection: str = FIRST) -> bool:
    """Whether reports can go by ``connection``, whose row is ``link``. For the
    first, whether Help's two buttons open the central report form (CS8)."""
    return service.usable(settings, link, connection) and contract.offers(
        (link or {}).get("central_api_version") or "", "report")


def record_id(page: str) -> str:
    """The record the page shows, read from its address: a CRM id or an
    application id in the query or the path. Empty when there is none."""
    parts = urlparse(page or "")
    query = parse_qs(parts.query)
    for name in _ID_PARAMS:
        for value in query.get(name, []):
            if _CRM_ID.match(value.strip().lower()):
                return value.strip()
    for seg in reversed([s for s in parts.path.split("/") if s]):
        if _CRM_ID.match(seg.lower()):
            return seg
    return ""


class NotSaved(Exception):
    """The report could not be saved; the words to show."""


async def capture(settings: Any, queue: Any, user: dict[str, Any], body: dict, *,
                  browser: str = "", now: Optional[datetime] = None,
                  destination: str = FIRST) -> dict[str, Any]:
    """Save one report in this chapter's database (CS20). ``body`` is what the
    form sends; the chapter, the version, the release tag, the reporter, the
    browser, the time and the record id are added here, never taken from the
    page. ``destination`` is the connection the report goes by, kept with it
    for good; production is refused unless the second connection is in effect.
    Raises :class:`NotSaved` in words."""
    when = now or _now()
    if destination not in CONNECTIONS:
        raise NotSaved("Choose where the report goes.")
    if queue is None:
        raise NotSaved("Reports cannot be kept on this application: it has no database. "
                       "Tell a staff administrator.")
    kind = str(body.get("kind") or "").strip().lower()
    if kind not in rules.KINDS:
        raise NotSaved("Choose Problem or Idea.")
    title = re.sub(r"\s+", " ", str(body.get("title") or "").strip())
    if not title:
        raise NotSaved("Give the report a short title.")
    answers = {k: rules._text(body.get(k), rules.ANSWER_MAX) for k in ("trying", "happened", "expected")}
    if not any(answers.values()):
        raise NotSaved("Answer at least one of the three questions.")
    urgency = str(body.get("urgency") or "").strip()
    if urgency not in URGENCY:
        raise NotSaved("Choose how urgent it is.")
    shot, note = rules.read_screenshot(body.get("screenshot"))
    page = str(body.get("page") or "")[:500]
    try:
        from courses.service import signin_usernames

        training = (str(user.get("userName") or "")).lower() in signin_usernames(settings)
    except Exception:  # noqa: BLE001 — a nicety
        training = False
    link = await _link(settings, destination)
    if destination == PRODUCTION and not service.modes_in_effect(settings, link):
        raise NotSaved("Reports cannot go to the production central system from this application "
                       "now. Ask your chapter's administrator.")
    report_id = str(uuid.uuid4())
    payload = {
        "reportId": report_id, "kind": kind, "title": title[:rules.TITLE_MAX], **answers,
        "urgency": urgency, "filedAt": when.isoformat(),
        "context": {
            "chapterName": (link or {}).get("chapter_name") or getattr(settings, "organization_name", ""),
            "app": str(body.get("app") or "")[:120], "page": page, "recordId": record_id(page),
            "version": __version__, "releaseTag": getattr(settings, "release_tag", "") or "",
            "browser": browser[:300], "failures": rules.clean_failures(body.get("failures")),
            "requests": rules.clean_failures(body.get("requests"), rules.MAX_REQUESTS),
            "state": rules.clean_state(body.get("state")),
            # The reporter's access, from the sign-in, never from the page:
            # many problems show only for a non-administrator in one team.
            "access": rules.clean_access({"teams": list(user.get("teams") or []),
                                          "isAdmin": bool(user.get("isAdmin")),
                                          "training": training}),
            **({"screenshotNote": note} if note else {}),
            # More for support (#121; CS10 widened 12-13-26, option B), only
            # where the chapter's REPORT_DETAIL switch is on.
            **(_detail(body) if getattr(settings, "report_detail", False) else {}),
        },
        "reporter": {"userId": str(user.get("userId") or ""), "userName": str(user.get("userName") or ""),
                     "name": str(user.get("name") or ""), "email": str(user.get("email") or "")},
    }
    # The central system reads at most MAX_REPORT_BODY_BYTES: what the page
    # sent and received is dropped first, with a note, never the words.
    if payload["context"].get("bodies"):
        from central.reports import MAX_REPORT_BODY_BYTES

        size = len(json.dumps(payload)) + (len(shot[1]) * 4 // 3 + 64 if shot else 0)
        if size > MAX_REPORT_BODY_BYTES - 50_000:
            payload["context"]["bodies"] = []
            payload["context"]["bodiesNote"] = ("What the page sent and received was left out: "
                                                "with the screenshot it was too large to send.")
    if not payload["reporter"]["userId"]:
        raise NotSaved("Your sign-in carries no user id, so the report cannot name you. Sign in again.")
    await queue.add({
        "id": report_id, "created_at": when, "user_id": payload["reporter"]["userId"],
        "user_name": payload["reporter"]["userName"], "payload": json.dumps(payload),
        "screenshot": shot[1] if shot else None, "screenshot_type": shot[0] if shot else "",
        "status": "waiting", "attempts": 0, "next_attempt_at": when, "last_error": "",
        "destination": destination,
    })
    log.info("central services: report %s saved for %s (%s, by the %s connection)",
             report_id[:8].upper(), payload["reporter"]["userName"], kind, destination)
    return {"id": report_id, "reference": report_id[:8].upper(), "screenshotKept": bool(shot),
            "screenshotNote": note}


def _detail(body: dict) -> dict[str, Any]:
    """The pieces REPORT_DETAIL adds, cleaned by the central system's own
    rules so the chapter keeps nothing the central system would refuse."""
    out: dict[str, Any] = {
        "actions": rules.clean_actions(body.get("actions")),
        "console": rules.clean_console(body.get("console")),
        "bodies": rules.clean_bodies(body.get("bodies")),
        "form": rules.clean_form(body.get("form")),
    }
    age = rules._int(body.get("pageAgeMs"))
    if age is not None and age >= 0:
        out["pageAgeMs"] = age
    if body.get("bodiesNote"):
        out["bodiesNote"] = ("What the page sent and received was left out: with the screenshot it "
                             "was too large to send.")
    elif "bodies" not in body:
        out["bodiesNote"] = "The reporter left out what the page sent and received."
    return out


async def _link(settings: Any, connection: str = FIRST) -> Optional[dict[str, Any]]:
    from .store import link_store

    store = link_store(settings, connection)
    try:
        return await store.get() if store is not None else None
    except Exception:  # noqa: BLE001 — the chapter's name is a nicety
        return None


def _wait(attempts: int) -> int:
    return BACKOFF_SECONDS[min(attempts, len(BACKOFF_SECONDS)) - 1] if attempts else BACKOFF_SECONDS[0]


def _body(row: dict[str, Any]) -> dict[str, Any]:
    payload = json.loads(row["payload"])
    if row.get("screenshot"):
        payload["screenshot"] = (f"data:{row['screenshot_type']};base64,"
                                 + base64.b64encode(bytes(row["screenshot"])).decode("ascii"))
    return payload


async def _send(settings: Any, url: str, token: str, row: dict[str, Any], transport: Any
                ) -> httpx.Response:
    async with httpx.AsyncClient(transport=transport, timeout=service.TIMEOUT_SECONDS * 2) as client:
        return await client.post(url + contract.ENDPOINTS["report"]["path"], json=_body(row),
                                 headers=service.headers(settings, token))


async def deliver_due(settings: Any, link_store: Any, queue: Any, *, transport: Any = None,
                      now: Optional[datetime] = None, report_id: str = "",
                      every: bool = False) -> dict[str, int]:
    """Send the due reports of ``link_store``'s connection by that connection:
    every one, or only ``report_id``; ``every`` sends each waiting report whatever its wait (Check now). A
    report waits, untried, while this chapter cannot send (not enrolled, or
    the central system as last heard does not take reports)."""
    when = now or _now()
    out = {"delivered": 0, "waiting": 0, "refused": 0}
    connection = connection_of(link_store)
    if queue is None or link_store is None or not service.switched_on(settings, connection):
        return out
    link = await link_store.get() or {}
    if not can_report(settings, link, connection):
        return out
    cipher = service._cipher(settings)
    try:
        token = cipher.decrypt(link["token"]) if cipher is not None else ""
    except Exception:  # noqa: BLE001 — a token locked with a retired key
        token = ""
    if not token:
        return out
    url = service._url(settings, connection)
    for row in await queue.claim_due(when, when + timedelta(seconds=LEASE_SECONDS),
                                     report_id=report_id, every=every,
                                     destination=connection):
        attempts = int(row.get("attempts") or 0) + 1
        ref = row["id"][:8].upper()
        try:
            resp = await _send(settings, url, token, row, transport)
        except httpx.HTTPError as exc:
            why = f"The central system at {url} could not be reached ({exc.__class__.__name__})."
            resp = None
        if resp is not None and resp.status_code == 200:
            try:
                answer = resp.json()
            except ValueError:
                answer = {}
            await queue.update(row["id"], status="delivered", delivered_at=when, attempts=attempts,
                               last_error="", screenshot=None,
                               central_reference=str((answer or {}).get("reference") or "")[:16])
            out["delivered"] += 1
            log.info("central services: report %s delivered", ref)
            continue
        if resp is not None:
            why = service._detail(resp)
        if resp is not None and resp.status_code in PERMANENT:
            await queue.update(row["id"], status="refused", attempts=attempts,
                               last_error=f"The central system refused this report: {why}")
            out["refused"] += 1
            log.warning("central services: report %s refused: %s", ref, why)
            continue
        await queue.update(row["id"], attempts=attempts, last_error=why,
                           next_attempt_at=when + timedelta(seconds=_wait(attempts)))
        out["waiting"] += 1
        log.info("central services: report %s waits (try %s): %s", ref, attempts, why)
    return out


async def deliver_all(settings: Any, queue: Any, *, transport: Any = None,
                      now: Optional[datetime] = None, report_id: str = "",
                      every: bool = False) -> dict[str, dict[str, int]]:
    """:func:`deliver_due` for each connection: the worker's pass, and Check
    now. A connection that fails never stops the other's reports."""
    return await service.each_connection(settings, lambda store: deliver_due(
        settings, store, queue, transport=transport, now=now, report_id=report_id, every=every))


async def alert_stuck(settings: Any, queue: Any, *, now: Optional[datetime] = None,
                      send: Optional[Callable[[Any, str], Awaitable[None]]] = None) -> int:
    """Raise this chapter's alert once for each report stuck past the limit,
    or refused by the central system. The number named."""
    when = now or _now()
    if queue is None:
        return 0
    rows = await queue.stuck(when - timedelta(hours=STUCK_HOURS))
    if not rows:
        return 0
    if send is None:
        from core.monitoring import send_alert as send
    lines = [f"{len(rows)} report{'s' if len(rows) != 1 else ''} to central services "
             f"{'have' if len(rows) != 1 else 'has'} not been delivered:"]
    for r in rows:
        state = ("refused by the central system" if r["status"] == "refused"
                 else f"waiting since {r['created_at']:%Y-%m-%d %H:%M} UTC, {r['attempts']} tries")
        where = " for the production central system" if r.get("destination") == PRODUCTION else ""
        lines.append(f"- {r['id'][:8].upper()} from {r['user_name'] or 'a member'}{where}: {state}. "
                     f"{r.get('last_error') or ''}".rstrip())
    lines.append("System Settings, Feature readiness, shows this chapter's connection to "
                 "central services. A waiting report is kept and sent once the connection works; "
                 "a refused one is kept in this chapter's database for support to look at.")
    await send(settings, "\n".join(lines))
    for r in rows:
        await queue.update(r["id"], alerted_at=when)
    log.warning("central services: %s report(s) stuck; alert raised", len(rows))
    return len(rows)
