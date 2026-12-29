"""The member's side of central services, in the chapter's application
(prds/central-services-plan.md CS18 to CS20; phase 5).

*My reports*: the member's own reports in full, those still waiting to send
(CS20), and every triaged report across the network as its summary (CS19),
with following and support. What a member may see is decided by the central
system (``reports.can_see`` and ``triage.summarised``); this module only asks
and words the answer. When the central system cannot answer, every read says
so in words ("Central services are unavailable", CS20).

Stop 5a (Doug, 12-13-26): a member sees only their own support, never a count
(decision 1, option B); a followed report raises a Reminder only for the
changes that answer "when do I get it?" (decision 2, option B), which the
central system names as the report's ``milestone``. A reporter's own report
also raises one for a new message from the support team, and for a question
waiting on them.

Each part is asked only when the central system offers it
(``central.contract.offers``): a central system at API 1.3 shows own reports
and summaries, and keeps following, support and the Reminders' milestones
dark until it reaches 1.4 (central/CLAUDE.md, "How the API is versioned").

Every read and act here goes to the central system of the link store it is
given (``store.connection_of``; prds/169-central-modes-plan.md): with the
second connection's store it asks production, and nothing here ever asks the
other one instead.

**Production and Testing side by side** (task 2; the end of this file), only
while :func:`in_effect` holds: *My reports* and the Reminders come from both
central systems, each row naming its own, and one that fails never hides the
other's. *Across the network* and following are production's alone.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from central import contract

from . import delivery, service
from . import store as stores
from .store import CONNECTIONS, FIRST, PRODUCTION, connection_of

log = logging.getLogger("cbm_intake.reporting")

#: Where a Reminder opens a report.
PAGE = "/reporting/reports/"
TARGET = "cbm-reporting"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _api(link: Optional[dict[str, Any]]) -> str:
    return (link or {}).get("central_api_version") or ""


def connected(settings: Any, link: Optional[dict[str, Any]], connection: str = FIRST) -> bool:
    """Whether *My reports* can read anything: the connection on, enrolled at
    the address now set, and the central system offering own reports (1.3)."""
    return delivery.can_report(settings, link, connection) and contract.offers(_api(link), "reports_mine")


def features(link: Optional[dict[str, Any]]) -> dict[str, bool]:
    """What the page may offer, by the central system's last API version."""
    api = _api(link)
    return {"mine": contract.offers(api, "reports_mine"),
            "network": contract.offers(api, "report_summaries"),
            "follow": contract.offers(api, "report_follow"),
            "following": contract.offers(api, "reports_following")}


def _person(user: dict[str, Any]) -> dict[str, str]:
    return {"userId": str(user.get("userId") or ""), "name": str(user.get("name") or "")}


def waiting_view(row: dict[str, Any]) -> dict[str, Any]:
    """A report saved here and not yet accepted by the central system: what
    the member wrote, shown as "Waiting to send" (CS20)."""
    try:
        payload = json.loads(row.get("payload") or "{}")
    except ValueError:
        payload = {}
    refused = row.get("status") == "refused"
    created = row.get("created_at")
    return {"id": row["id"], "reference": row["id"][:8].upper(), "waiting": True,
            "destination": row.get("destination") or FIRST,
            "kind": payload.get("kind") or "problem",
            "kindWords": "Problem" if payload.get("kind") != "idea" else "Idea",
            "title": payload.get("title") or "", "trying": payload.get("trying") or "",
            "happened": payload.get("happened") or "", "expected": payload.get("expected") or "",
            "status": "refused" if refused else "waiting",
            "statusWords": "Not accepted" if refused else "Waiting to send",
            "waitingWords": ("The central system did not accept this report. Your chapter's "
                             "administrators have been told." if refused else
                             "Saved here. It is sent as soon as the central system answers."),
            "filedAt": created.isoformat() if isinstance(created, datetime) else created,
            "conversation": []}


async def my_reports(settings: Any, link_store: Any, queue: Any, user: dict[str, Any], *,
                     transport: Any = None, waiting_too: bool = True) -> dict[str, Any]:
    """The member's own reports: those waiting here first, then the central
    system's answer. The waiting ones are the member's whatever their
    destination, each naming it; a caller reading both central systems asks
    for them once (``waiting_too``). ``unavailable`` carries the words when the central system
    cannot be read; the waiting ones are shown either way."""
    uid = _person(user)["userId"]
    waiting = ([waiting_view(r) for r in await queue.waiting_for(uid)]
               if waiting_too and queue is not None and uid else [])
    link = await link_store.get() if link_store is not None else None
    out: dict[str, Any] = {"waiting": waiting, "reports": [], "unavailable": "", "features": features(link)}
    try:
        answer = await service.ask_central(settings, link_store, "reports_mine", _person(user),
                                           transport=transport)
        out["reports"] = answer.get("reports") or []
    except service.Unavailable as exc:
        out["unavailable"] = str(exc)
    return out


async def network(settings: Any, link_store: Any, user: dict[str, Any], *,
                  transport: Any = None) -> dict[str, Any]:
    """Every triaged report across the network, as its summary only (CS19)."""
    link = await link_store.get() if link_store is not None else None
    out: dict[str, Any] = {"reports": [], "unavailable": "", "features": features(link)}
    try:
        answer = await service.ask_central(settings, link_store, "report_summaries", _person(user),
                                           transport=transport)
        out["reports"] = answer.get("reports") or []
    except service.Unavailable as exc:
        out["unavailable"] = str(exc)
    return out


async def act(settings: Any, link_store: Any, user: dict[str, Any], endpoint: str, report_id: str,
              body: Optional[dict[str, Any]] = None, *, transport: Any = None) -> dict[str, Any]:
    """Reply, seen, or follow: one call, its answer's report. Raises
    :class:`service.Unavailable` with the central system's words."""
    answer = await service.ask_central(settings, link_store, endpoint, {**_person(user), **(body or {})},
                                       transport=transport, report_id=report_id)
    return answer.get("report") or {}


# --- Reminders (CS18; stop 5a, decision 2; UI-19) ---------------------------------------------


def _stamp(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not value:
        return None
    try:
        out = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        try:
            out = datetime.fromisoformat(str(value)[:10])
        except ValueError:
            return None
    return out if out.tzinfo else out.replace(tzinfo=timezone.utc)


def _row(kind: str, key: str, name: str, reason: str, report_id: str, at: Any, now: datetime) -> dict[str, Any]:
    when = _stamp(at)
    age = (now - when).total_seconds() / 86400 if when else 0.0
    return {"kind": kind, "key": key, "name": name, "reason": reason,
            "url": f"{PAGE}?report={report_id}", "target": TARGET, "age": round(max(age, 0.0), 3)}


def own_rows(reports: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """A reporter's own reports: a question waiting on them, else a new
    message from the support team (the last word in the conversation is the
    support team's), and the report's milestone."""
    out = []
    for r in reports:
        name = r.get("title") or r.get("reference") or "Your report"
        talk = r.get("conversation") or []
        last = talk[-1] if talk else None
        if r.get("waitingOnYou"):
            asked = next((m for m in reversed(talk) if m.get("question")), last)
            mid = (asked or {}).get("id") or r.get("updatedAt") or ""
            out.append(_row("reportq", f"q:{r['id']}:{mid}", name,
                            "The support team asked you a question. The report waits for your answer.",
                            r["id"], (asked or {}).get("at"), now))
        elif last and last.get("from") == "support":
            out.append(_row("report", f"m:{r['id']}:{last.get('id')}", name,
                            "New message from the support team", r["id"], last.get("at"), now))
        stone = r.get("milestone")
        if stone:
            out.append(_row("report", f"s:{r['id']}:{stone['key']}", name, stone["words"], r["id"],
                            stone.get("at"), now))
    return out


def followed_rows(reports: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """Reports the member follows: a milestone reached after they began to
    follow (stop 5a, decision 2). A report followed after it was scheduled
    says nothing until its next such change."""
    out = []
    for r in reports:
        stone = r.get("milestone")
        if not stone:
            continue
        since, at = _stamp(r.get("followedAt")), _stamp(stone.get("at"))
        if since and at and at < since:
            continue
        out.append(_row("report", f"f:{r['id']}:{stone['key']}", r.get("summary") or r.get("reference") or "",
                        stone["words"], r["id"], stone.get("at"), now))
    return out


async def reminders(settings: Any, link_store: Any, dismissals: Any, user: dict[str, Any], *,
                    transport: Any = None, now: Optional[datetime] = None,
                    followed: bool = True) -> list[dict[str, Any]]:
    """The member's report Reminders for the home page, those they dismissed
    left out; ``followed`` false leaves out the reports they follow. Raises :class:`service.Unavailable` when the central system
    cannot be read, so the home page names the kind it could not read."""
    when = now or _now()
    link = await link_store.get() if link_store is not None else None
    if not connected(settings, link, connection_of(link_store)):
        return []
    rows = own_rows((await service.ask_central(settings, link_store, "reports_mine", _person(user),
                                               transport=transport)).get("reports") or [], when)
    if followed and contract.offers(_api(link), "reports_following"):
        rows += followed_rows((await service.ask_central(settings, link_store, "reports_following",
                                                         _person(user), transport=transport)).get("reports") or [],
                              when)
    gone = await dismissals.keys(_person(user)["userId"]) if dismissals is not None else set()
    return [r for r in rows if r["key"] not in gone]


# --- Production and Testing side by side (prds/169-central-modes-plan.md, CM7) -----------------

#: What a member reads for each connection.
SYSTEM_WORDS = {PRODUCTION: "Production", FIRST: "Testing"}


async def in_effect(settings: Any) -> bool:
    """Whether a report chooses between Production and Testing
    (``service.modes_in_effect``). A chapter's database is not even read."""
    if not service.switched_on(settings, PRODUCTION):
        return False
    store = stores.link_store(settings, PRODUCTION)
    return store is not None and service.modes_in_effect(settings, await store.get())


async def any_connection(settings: Any, rule: Callable[..., bool]) -> bool:
    """Whether ``rule`` (``delivery.can_report``, :func:`connected`) holds for
    a connection in use: the first alone, or either while :func:`in_effect`."""
    for connection in (CONNECTIONS if await in_effect(settings) else (FIRST,)):
        store = stores.link_store(settings, connection)
        if rule(settings, await store.get() if store is not None else None, connection):
            return True
    return False


async def _from_both(settings: Any, read: Callable[[Any], Any]) -> dict[str, Any]:
    """``read(store)`` for production, then the test copy, side by side: each
    one's answer, or the exception it raised."""
    order = (PRODUCTION, FIRST)
    answers = await asyncio.gather(*(read(stores.link_store(settings, c)) for c in order),
                                   return_exceptions=True)
    for a in answers:
        if isinstance(a, BaseException) and not isinstance(a, Exception):
            raise a
    return dict(zip(order, answers))


def _sent_to(report: dict[str, Any], connection: str) -> dict[str, Any]:
    return {**report, "destination": connection, "sentTo": SYSTEM_WORDS[connection]}


async def my_reports_in_both(settings: Any, queue: Any, user: dict[str, Any], *,
                             transport: Any = None) -> dict[str, Any]:
    """:func:`my_reports` of both central systems as one list, newest first,
    each report naming where it was sent. ``unavailable`` names each system
    that did not answer; the other's reports are there all the same."""
    uid = _person(user)["userId"]
    waiting = [waiting_view(r) for r in await queue.waiting_for(uid)] if queue is not None and uid else []
    answers = await _from_both(settings, lambda store: my_reports(
        settings, store, None, user, transport=transport, waiting_too=False))
    found: list[dict[str, Any]] = []
    missing = []
    for connection, answer in answers.items():
        if isinstance(answer, Exception):
            log.warning("my reports: %s could not be read: %s", connection, answer)
            answer = {"reports": [], "unavailable": "Its answer could not be read. Try again in a few minutes."}
        found += [_sent_to(r, connection) for r in answer["reports"]]
        if answer["unavailable"]:
            missing.append(f"Your {SYSTEM_WORDS[connection]} reports are missing from this list. "
                           + answer["unavailable"])
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    found.sort(key=lambda r: _stamp(r.get("receivedAt") or r.get("filedAt")) or oldest, reverse=True)
    production = answers[PRODUCTION]
    return {"waiting": [_sent_to(w, w["destination"]) for w in waiting], "reports": found,
            "unavailable": "\n".join(missing), "systems": True,
            "features": production["features"] if isinstance(production, dict) else features(None)}


async def reminders_in_both(settings: Any, dismissals: Any, user: dict[str, Any], *, transport: Any = None,
                            now: Optional[datetime] = None) -> tuple[list[dict[str, Any]], list[Exception]]:
    """:func:`reminders` of both central systems, each row's link and words
    naming its own, and what went wrong at either. Reports are followed in
    production alone, so a followed practice report raises none."""
    answers = await _from_both(settings, lambda store: reminders(
        settings, store, dismissals, user, transport=transport, now=now,
        followed=connection_of(store) == PRODUCTION))
    rows: list[dict[str, Any]] = []
    for connection, answer in answers.items():
        if not isinstance(answer, Exception):
            rows += [{**r, "url": f"{r['url']}&system={connection}",
                      "reason": f"{SYSTEM_WORDS[connection]}: {r['reason']}"} for r in answer]
    return rows, [a for a in answers.values() if isinstance(a, Exception)]
