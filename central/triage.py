"""Triage at the central system (prds/central-services-plan.md CS13 to CS19;
phase 4).

The rules for a report's life, in one place: the two status sets and every
move between them, who may make each move (CS14), what a move needs (a
summary, a priority, a question, a target release, the version it shipped
in), the owner and its hand-over (CS17), the *Needs information* clock
(CS13), the summary members see (CS19) and the *live at your chapter* marker
(stop 4a, decision 2). The router only calls in here; it never decides.

Decided by Claude in phase 4 and announced at stop 4 (plan, details 4, 5, 7):

- **Only problems carry a priority.** CS16's scale describes broken work;
  an idea's urgency is the committee's choice of release. Converting a
  problem to an idea clears its priority.
- **The reporter never sees the owner's name**, and members see no owner at
  all: the owner changes at the hand-over, and a name invites contact outside
  the report's conversation (CS18). The support team and the committee see it.
- **An administrator may hand over every open report of one person to
  another** (People, Other Actions); a person who loses both the support and
  the committee role leaves their open reports with no owner, back in the
  support team's queue (CS17).
- **A closed report's screenshot is kept 90 days after it closes**, then
  deleted by the central system's sweep, the report kept; reopening within
  the 90 days keeps it.
- **The committee may change a priority** at its review (CS16's open detail).
- **A closed report can be reopened by the support team**, back to
  *Confirmed* or *Under review*.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from .service import Refused

# --- the status sets (CS13) -----------------------------------------------------------------

STATUS_WORDS = {
    "new": "New", "confirmed": "Confirmed", "scheduled": "Scheduled", "fixed": "Fixed",
    "cant_reproduce": "Can't reproduce", "as_designed": "As designed", "duplicate": "Duplicate",
    "under_review": "Under review", "approved": "Approved", "planned": "Planned", "built": "Built",
    "declined": "Declined", "needs_info": "Needs information",
}
STATUSES = {
    "problem": ("new", "confirmed", "scheduled", "fixed", "cant_reproduce", "as_designed",
                "duplicate", "needs_info"),
    "idea": ("new", "under_review", "approved", "planned", "built", "declined", "duplicate",
             "needs_info"),
}
CLOSED = frozenset({"fixed", "built", "cant_reproduce", "as_designed", "duplicate", "declined"})
TARGETED = frozenset({"scheduled", "planned"})
SHIPPED = frozenset({"fixed", "built"})
#: Where a triaged report starts after a reopen or a change of kind.
TRIAGED_START = {"problem": "confirmed", "idea": "under_review"}
#: What a report waiting on its reporter closes as, 30 days after the reporter
#: first saw the question (CS13).
UNANSWERED_CLOSE = {"problem": "cant_reproduce", "idea": "declined"}
INFO_DAYS = 30
#: How long a closed report keeps its screenshot (plan, detail 7).
SCREENSHOT_DAYS_AFTER_CLOSE = 90

PRIORITIES = ("critical", "high", "normal", "low")
PRIORITY_WORDS = {"critical": "Critical", "high": "High", "normal": "Normal", "low": "Low"}

SUPPORT, COMMITTEE = "support", "committee"
ROLE_WORDS = {SUPPORT: "the support team", COMMITTEE: "the committee"}
PRIOR = "prior"  # the status a report had before Needs information

#: Every move, by kind and current status: (to, the role that makes it). A
#: closed status reopens to TRIAGED_START, by the support team.
MOVES: dict[str, dict[str, tuple[tuple[str, str], ...]]] = {
    "problem": {
        "new": (("confirmed", SUPPORT), ("cant_reproduce", SUPPORT), ("as_designed", SUPPORT),
                ("duplicate", SUPPORT), ("needs_info", SUPPORT)),
        "confirmed": (("scheduled", COMMITTEE), ("cant_reproduce", SUPPORT),
                      ("as_designed", SUPPORT), ("duplicate", SUPPORT), ("needs_info", SUPPORT)),
        "scheduled": (("fixed", SUPPORT), ("confirmed", COMMITTEE), ("needs_info", SUPPORT)),
        "needs_info": ((PRIOR, SUPPORT), ("cant_reproduce", SUPPORT), ("as_designed", SUPPORT),
                       ("duplicate", SUPPORT)),
    },
    "idea": {
        "new": (("under_review", SUPPORT), ("duplicate", SUPPORT), ("needs_info", SUPPORT)),
        "under_review": (("approved", COMMITTEE), ("declined", COMMITTEE), ("duplicate", SUPPORT),
                         ("needs_info", SUPPORT)),
        "approved": (("planned", COMMITTEE), ("declined", COMMITTEE), ("needs_info", SUPPORT)),
        "planned": (("built", SUPPORT), ("approved", COMMITTEE)),
        "needs_info": ((PRIOR, SUPPORT), ("declined", COMMITTEE), ("duplicate", SUPPORT)),
    },
}

#: The words on each move, as the Change status pop-up offers it.
MOVE_WORDS = {
    ("problem", "confirmed"): "Confirm the problem", ("idea", "under_review"): "Put it under review",
    ("problem", "cant_reproduce"): "Close: can't reproduce", ("problem", "as_designed"): "Close: as designed",
    ("problem", "duplicate"): "Close as a duplicate", ("idea", "duplicate"): "Close as a duplicate",
    ("problem", "needs_info"): "Ask the reporter a question", ("idea", "needs_info"): "Ask the reporter a question",
    ("problem", "scheduled"): "Schedule it for a release", ("idea", "planned"): "Plan it for a release",
    ("problem", "fixed"): "Mark it fixed", ("idea", "built"): "Mark it built",
    ("idea", "approved"): "Approve it", ("idea", "declined"): "Decline it",
}


def status_words(status: str) -> str:
    return STATUS_WORDS.get(status or "new", status or "")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _line(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())[:limit]


def _text(value: Any, limit: int) -> str:
    s = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    s = "".join(ch for ch in s if ch in "\n\t" or ch.isprintable())
    return s.strip()[:limit]


SUMMARY_MAX = 300
MESSAGE_MAX = 4000


def roles_of(who: dict[str, Any]) -> set[str]:
    return {r for r in who.get("roles") or [] if r in (SUPPORT, COMMITTEE)}


def actor_name(who: dict[str, Any]) -> str:
    name = who.get("name") or who.get("userName") or ""
    return f"{name} ({who['chapterName']})" if who.get("chapterName") else name


def person_key(chapter_id: str, user_id: str) -> str:
    return f"{chapter_id}/{user_id}" if chapter_id and user_id else ""


# --- versions and release dates -------------------------------------------------------------

_VERSION = re.compile(r"^\d+\.\d+\.\d+$")


def version_key(version: str) -> Optional[tuple[int, ...]]:
    """``"0.460.0"`` as numbers, so 0.460.0 is later than 0.46.9; None for
    anything else."""
    m = re.match(r"^\s*v?(\d+)\.(\d+)\.(\d+)", str(version or ""))
    return tuple(int(x) for x in m.groups()) if m else None


def live_at(report: dict[str, Any], chapter: Optional[dict[str, Any]]) -> str:
    """Whether a shipped report's version runs at ``chapter`` (stop 4a,
    decision 2): ``live``, ``next`` (reaches it with its next update) or
    ``unknown`` (not heard from); empty before it ships."""
    if report.get("status") not in SHIPPED:
        return ""
    shipped = version_key(report.get("shipped_version") or "")
    running = version_key((chapter or {}).get("last_version") or "")
    if not shipped or not running:
        return "unknown"
    return "live" if running >= shipped else "next"


LIVE_WORDS = {"live": "Live at your chapter",
              "next": "Reaches your chapter with its next update",
              "unknown": "Not known yet at your chapter"}


def next_sundays(today: date, count: int = 8) -> list[date]:
    """The next Sunday releases, today's included when today is a Sunday."""
    first = today + timedelta(days=(6 - today.weekday()) % 7)
    return [first + timedelta(weeks=i) for i in range(count)]


def target_words(report: dict[str, Any]) -> str:
    d = report.get("target_date")
    if not d:
        return ""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    words = f"{d.strftime('%b')} {d.day}, {d.year}"
    if report.get("target_out_of_turn"):
        return f"An out-of-turn release, expected {words}"
    return f"The {d.month:02d}-{d.day:02d} release ({words})"


def missed_target(report: dict[str, Any], today: date) -> bool:
    d = report.get("target_date")
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return bool(d and report.get("status") in TARGETED and d < today)


def _read_target(body: dict, report: dict[str, Any], today: date) -> tuple[date, bool]:
    raw = str(body.get("targetDate") or "").strip()
    try:
        when = date.fromisoformat(raw[:10])
    except ValueError:
        raise Refused(400, "Choose the release: a Sunday release, or a date for an out-of-turn release.")
    out = bool(body.get("outOfTurn"))
    if when < today:
        raise Refused(400, "That release date has passed. Choose today or a later date.")
    if out:
        if report.get("kind") != "problem":
            raise Refused(400, "Only a problem can go to an out-of-turn release. Plan an idea for a "
                               "Sunday release.")
        if report.get("priority") != "critical":
            raise Refused(400, "Only a Critical problem can go to an out-of-turn release. Set the "
                               "priority to Critical first, or choose a Sunday release.")
    elif when.weekday() != 6:
        raise Refused(400, "Releases go out on Sundays. Choose a Sunday, or tick out-of-turn release "
                           "for a Critical problem.")
    return when, out


# --- the event row ---------------------------------------------------------------------------


def event(report_id: str, kind: str, who: Optional[dict[str, Any]], text: str = "",
          details: Optional[dict[str, Any]] = None, side: str = "staff",
          now: Optional[datetime] = None) -> dict[str, Any]:
    who = who or {}
    return {"id": str(uuid.uuid4()), "report_id": report_id, "at": now or _now(), "kind": kind,
            "side": side, "actor_chapter_id": who.get("chapterId") or "",
            "actor_user_id": who.get("userId") or "",
            "actor_name": "The central system" if side == "system" else actor_name(who),
            "text": text, "details": details or {}}


def _change(fields: dict[str, Any], report: dict[str, Any], key: str, value: Any) -> None:
    """Record ``key`` as changing to ``value`` when it differs: ``{"from", "to"}``."""
    was = report.get(key)
    if isinstance(was, (date, datetime)):
        was = was.isoformat()
    to = value.isoformat() if isinstance(value, (date, datetime)) else value
    if (was or None) != (to or None):
        fields[key] = {"from": was if was not in ("",) else None, "to": to if to not in ("",) else None}


# --- who may do what -------------------------------------------------------------------------


def _need(who: dict[str, Any], role: str, what: str) -> None:
    if role not in roles_of(who):
        raise Refused(403, f"{what} is for {ROLE_WORDS[role]}. Ask a central services "
                           "administrator if you need that role.")


def _need_any(who: dict[str, Any], what: str) -> None:
    if not roles_of(who):
        raise Refused(403, f"{what} is for the support team and the committee.")


def moves_for(report: dict[str, Any], who: dict[str, Any]) -> list[dict[str, Any]]:
    """The moves from the report's status, each marked with whether ``who``
    may make it and, if not, who can (UI-8: the pop-up offers all of them)."""
    kind, status = report.get("kind") or "problem", report.get("status") or "new"
    mine = roles_of(who)
    out = []
    table = MOVES.get(kind, {})
    options = table.get(status, ())
    if status in CLOSED:
        options = ((TRIAGED_START[kind], SUPPORT),)
    for to, role in options:
        target = report.get("prior_status") or "new" if to == PRIOR else to
        if to == PRIOR:
            label = f"Stop waiting: back to {status_words(target)}"
        elif status in CLOSED:
            label = f"Reopen it: back to {status_words(to)}"
        else:
            label = MOVE_WORDS.get((kind, to), status_words(to))
        out.append({"to": to, "status": target, "statusWords": status_words(target), "label": label,
                    "role": role, "allowed": role in mine,
                    "why": "" if role in mine else f"Only {ROLE_WORDS[role]} can do this."})
    return out


def _needs_summary(report: dict[str, Any], to: str) -> bool:
    """CS19: a report leaving New is triaged, and triage writes the summary.
    Asking the reporter first, and closing as a duplicate, need none."""
    return (report.get("status") or "new") == "new" and to not in ("needs_info", "duplicate")


def summarised(report: dict[str, Any]) -> bool:
    """Whether members may see the report's summary (CS19): triaged, summary
    written, and not a duplicate (the original is shown instead)."""
    status = report.get("status") or "new"
    if status in ("new", "duplicate") or not (report.get("summary") or "").strip():
        return False
    return not (status == "needs_info" and (report.get("prior_status") or "new") == "new")


# --- a status change (CS13, CS14, CS15, CS17) -------------------------------------------------


async def change_status(store: Any, report: dict[str, Any], who: dict[str, Any], body: dict,
                        people: Any = None, now: Optional[datetime] = None) -> dict[str, Any]:
    """Make one move. ``body``: ``to`` (a status or ``prior``), ``from`` (the
    status the person saw: a report changed meanwhile is refused with 409),
    and what the move needs. Returns the values written."""
    when = now or _now()
    today = when.date()
    kind, status = report.get("kind") or "problem", report.get("status") or "new"
    seen = str(body.get("from") or status)
    if seen != status:
        raise Refused(409, f"Someone changed this report while you were looking at it: it is now "
                           f"{status_words(status)}. Close this and look again.")
    to = str(body.get("to") or "")
    move = next((m for m in moves_for(report, who) if m["to"] == to), None)
    if move is None:
        raise Refused(400, f"A {kind} that is {status_words(status)} cannot move to "
                           f"{status_words(to) or 'that status'}.")
    if not move["allowed"]:
        raise Refused(403, move["why"] + " Ask a central services administrator if you need that role.")
    new_status = move["status"]
    values: dict[str, Any] = {"status": new_status, "updated_at": when}
    fields: dict[str, Any] = {}
    events: list[dict[str, Any]] = []
    text = ""

    summary = _line(body.get("summary"), SUMMARY_MAX)
    if summary and summary != (report.get("summary") or ""):
        values["summary"] = summary
    if _needs_summary(report, to) and not (summary or report.get("summary")):
        raise Refused(400, "Write the one-line summary first. Members of every chapter will read it, "
                           "so leave out names and anything sensitive.")
    priority = str(body.get("priority") or "")
    if priority:
        if kind != "problem":
            raise Refused(400, "Only problems carry a priority.")
        if priority not in PRIORITIES:
            raise Refused(400, "Choose a priority: Critical, High, Normal or Low.")
        values["priority"] = priority
    if kind == "problem" and to == "confirmed" and status == "new" \
            and not (priority or report.get("priority")):
        raise Refused(400, "Set the priority: Critical, High, Normal or Low.")

    if to == "needs_info":
        question = _text(body.get("question"), MESSAGE_MAX)
        if not question:
            raise Refused(400, "Write the question for the reporter. They read it in their chapter's "
                               "application, and the report waits until they answer.")
        values.update(prior_status=status, info_asked_at=when, info_seen_at=None)
        events.append(event(report["id"], "message", who, question, {"question": True}, now=when))
    if status == "needs_info":
        values.update(prior_status="", info_asked_at=None, info_seen_at=None)

    if to == "duplicate":
        original = str(body.get("duplicateOf") or "").strip()
        if not original:
            raise Refused(400, "Choose the report this one repeats.")
        if original == report["id"]:
            raise Refused(400, "A report cannot be a duplicate of itself.")
        first = await store.get(original)
        if not first:
            raise Refused(400, "The report you chose as the original does not exist.")
        # Point at the original, never at another duplicate.
        while first.get("status") == "duplicate" and first.get("duplicate_of") \
                and first["duplicate_of"] != report["id"]:
            nxt = await store.get(first["duplicate_of"])
            if not nxt:
                break
            first = nxt
        if first["id"] == report["id"]:
            raise Refused(400, "A report cannot be a duplicate of itself.")
        values["duplicate_of"] = first["id"]
        text = f"Duplicate of {first['reference']}"

    if to in TARGETED:
        target, out = _read_target(body, report, today)
        values.update(target_date=target, target_out_of_turn=out)
        # CS17: ownership passes to the developer who will build it.
        dev = str(body.get("developer") or "").strip()
        if dev:
            values.update(await _owner_values(people, dev))
    elif status in TARGETED and to not in SHIPPED and to != "needs_info":
        values.update(target_date=None, target_out_of_turn=False)

    if to in SHIPPED:
        version = _line(body.get("version"), 32).lstrip("v")
        if not _VERSION.match(version):
            raise Refused(400, "Give the version it shipped in, such as 0.460.0.")
        values["shipped_version"] = version
    if new_status in CLOSED:
        values["closed_at"] = when
    elif status in CLOSED:
        values.update(closed_at=None, shipped_version="", duplicate_of="", target_date=None,
                      target_out_of_turn=False)

    # CS17: the support team member who triages a report becomes its owner.
    if status == "new" and to != "needs_info" and not report.get("owner_user_id") \
            and SUPPORT in roles_of(who) and "owner_user_id" not in values:
        values.update(owner_chapter_id=who.get("chapterId") or "", owner_user_id=who.get("userId") or "",
                      owner_name=who.get("name") or who.get("userName") or "")
    if status == "new" and not report.get("triaged_at") and to not in ("needs_info",):
        values["triaged_at"] = when

    # The duplicate link is named by the event's text ("Duplicate of R1"),
    # never as a bare id.
    for key in ("status", "summary", "priority", "target_date", "target_out_of_turn",
                "shipped_version", "owner_name"):
        if key in values:
            _change(fields, report, key, values[key])
    events.insert(0, event(report["id"], "status", who, text, {"fields": fields, "to": new_status},
                           now=when))
    ok = await store.update(report["id"], values, events, expect_status=status)
    if not ok:
        raise Refused(409, "Someone changed this report while you were looking at it. Close this "
                           "and look again.")
    return values


async def _owner_values(people: Any, key: str) -> dict[str, Any]:
    chapter_id, _, user_id = key.partition("/")
    person = await people.get(chapter_id, user_id) if people is not None else None
    if not person:
        raise Refused(400, "The person you chose is not on the people list.")
    if not set(person.get("roles") or []) & {SUPPORT, COMMITTEE, "administrator"}:
        raise Refused(400, f"{person.get('name') or 'That person'} holds no central services role, so "
                           "they cannot own a report. Grant them a role on the People tab first.")
    return {"owner_chapter_id": chapter_id, "owner_user_id": user_id,
            "owner_name": person.get("name") or person.get("user_name") or ""}


# --- the other changes on a report's page ------------------------------------------------------


async def set_field(store: Any, report: dict[str, Any], who: dict[str, Any], what: str, body: dict,
                    people: Any = None, now: Optional[datetime] = None) -> dict[str, Any]:
    """Summary (support), priority (support, committee), owner (either),
    target (committee) or kind (support). Returns the values written."""
    when = now or _now()
    kind, status = report.get("kind") or "problem", report.get("status") or "new"
    values: dict[str, Any] = {}
    text = ""
    if what == "summary":
        _need(who, SUPPORT, "Writing the summary")
        summary = _line(body.get("summary"), SUMMARY_MAX)
        if not summary and status not in ("new", "duplicate"):
            raise Refused(400, "A triaged report keeps a summary: members read it. Write a shorter one "
                               "instead of none.")
        values["summary"] = summary
    elif what == "priority":
        _need_any(who, "Setting the priority")
        if kind != "problem":
            raise Refused(400, "Only problems carry a priority. An idea's urgency is the release the "
                               "committee plans it for.")
        priority = str(body.get("priority") or "")
        if priority not in PRIORITIES:
            raise Refused(400, "Choose a priority: Critical, High, Normal or Low.")
        values["priority"] = priority
    elif what == "owner":
        _need_any(who, "Changing the owner")
        key = str(body.get("owner") or "").strip()
        if key:
            values.update(await _owner_values(people, key))
        else:
            values.update(owner_chapter_id="", owner_user_id="", owner_name="")
    elif what == "target":
        _need(who, COMMITTEE, "Moving the target release")
        if status not in TARGETED:
            raise Refused(400, "Only a scheduled problem or a planned idea has a target release. Use "
                               "Change status to schedule or plan it.")
        target, out = _read_target(body, report, when.date())
        values.update(target_date=target, target_out_of_turn=out)
    elif what == "kind":
        _need(who, SUPPORT, "Changing a report between a problem and an idea")
        to = str(body.get("kind") or "")
        if to not in STATUSES or to == kind:
            raise Refused(400, "Choose the other kind: a problem or an idea.")
        if status in SHIPPED:
            raise Refused(400, f"This report is {status_words(status)} and shipped. File a new "
                               "report for what is still wanted.")
        values.update(kind=to, status="new" if status == "new" else TRIAGED_START[to],
                      priority="" if to == "idea" else report.get("priority") or "",
                      target_date=None, target_out_of_turn=False, shipped_version="",
                      duplicate_of="", prior_status="", info_asked_at=None, info_seen_at=None,
                      closed_at=None)
        text = ("Changed from a problem to an idea" if to == "idea"
                else "Changed from an idea to a problem")
    else:
        raise Refused(404, "Unknown change.")
    values["updated_at"] = when
    fields: dict[str, Any] = {}
    for key in ("summary", "priority", "owner_name", "target_date", "target_out_of_turn", "kind",
                "status"):
        if key in values:
            _change(fields, report, key, values[key])
    if not fields:
        return {}
    kind_of = "status" if "status" in fields else "field"
    ev = event(report["id"], kind_of, who, text, {"fields": fields}, now=when)
    if not await store.update(report["id"], values, [ev], expect_status=status):
        raise Refused(409, "Someone changed this report while you were looking at it. Close this "
                           "and look again.")
    return values


async def write(store: Any, report: dict[str, Any], who: dict[str, Any], kind: str, text: str,
                now: Optional[datetime] = None) -> dict[str, Any]:
    """A message to the reporter (``message``) or an internal note (``note``),
    by the support team or the committee."""
    _need_any(who, "Writing to the reporter" if kind == "message" else "Adding an internal note")
    body = _text(text, MESSAGE_MAX)
    if not body:
        raise Refused(400, "Write something first.")
    ev = event(report["id"], kind, who, body, now=now)
    await store.update(report["id"], {"updated_at": now or _now()}, [ev])
    return ev


async def hand_over(store: Any, chapter_id: str, user_id: str, to: Optional[dict[str, Any]],
                    who: dict[str, Any], why: str, now: Optional[datetime] = None) -> int:
    """Move every open report ``chapter_id``/``user_id`` owns to ``to`` (a
    person row), or to no owner, back in the support team's queue (CS17).
    The count moved."""
    when = now or _now()
    moved = 0
    for r in await store.list():
        if (r.get("owner_chapter_id"), r.get("owner_user_id")) != (chapter_id, user_id) \
                or (r.get("status") or "new") in CLOSED:
            continue
        values = ({"owner_chapter_id": to["chapter_id"], "owner_user_id": to["user_id"],
                   "owner_name": to.get("name") or to.get("user_name") or ""} if to else
                  {"owner_chapter_id": "", "owner_user_id": "", "owner_name": ""})
        values["updated_at"] = when
        fields: dict[str, Any] = {}
        _change(fields, r, "owner_name", values["owner_name"])
        ev = event(r["id"], "field", who, why, {"fields": fields}, now=when)
        if await store.update(r["id"], values, [ev]):
            moved += 1
    return moved


# --- the reporter's side, through the chapter API (CS13, CS18) --------------------------------


async def reporter_reply(store: Any, report: dict[str, Any], who: dict[str, Any], text: str,
                         now: Optional[datetime] = None) -> dict[str, Any]:
    """The reporter answers in the conversation. A report waiting on them
    returns to the status it had before (CS13). A reporter never changes a
    status any other way (CS14)."""
    when = now or _now()
    body = _text(text, MESSAGE_MAX)
    if not body:
        raise Refused(400, "The reply is empty.")
    values: dict[str, Any] = {"updated_at": when}
    events = [event(report["id"], "message", who, body, side="reporter", now=when)]
    status = report.get("status") or "new"
    if status == "needs_info":
        back = report.get("prior_status") or "new"
        values.update(status=back, prior_status="", info_asked_at=None, info_seen_at=None)
        events.append(event(report["id"], "status", who, "The reporter answered",
                            {"fields": {"status": {"from": status, "to": back}}, "to": back},
                            side="reporter", now=when))
    await store.update(report["id"], values, events)
    return values


async def reporter_saw(store: Any, report: dict[str, Any], now: Optional[datetime] = None) -> bool:
    """The reporter has opened the report: the closing clock starts the first
    time they see a question (CS13). True when this started it."""
    if report.get("status") != "needs_info" or report.get("info_seen_at"):
        return False
    when = now or _now()
    await store.update(report["id"], {"info_seen_at": when}, [], expect_status="needs_info")
    return True


# --- the sweep: the closing clock and old screenshots --------------------------------------


async def sweep(store: Any, now: Optional[datetime] = None) -> dict[str, int]:
    """Close what waited on its reporter 30 days after they first saw the
    question; drop a closed report's screenshot 90 days after it closed. Run
    by the worker where the central system is switched on."""
    when = now or _now()
    closed = dropped = 0
    for r in await store.list():
        status = r.get("status") or "new"
        seen = r.get("info_seen_at")
        if status == "needs_info" and seen and when - seen >= timedelta(days=INFO_DAYS):
            to = UNANSWERED_CLOSE[r.get("kind") or "problem"]
            ev = event(r["id"], "status", None,
                       f"Closed: the reporter did not answer within {INFO_DAYS} days of seeing the question",
                       {"fields": {"status": {"from": status, "to": to}}, "to": to},
                       side="system", now=when)
            if await store.update(r["id"], {"status": to, "closed_at": when, "prior_status": "",
                                            "updated_at": when}, [ev], expect_status="needs_info"):
                closed += 1
            continue
        done = r.get("closed_at")
        if status in CLOSED and r.get("has_screenshot") and done \
                and when - done >= timedelta(days=SCREENSHOT_DAYS_AFTER_CLOSE):
            await store.drop_screenshot(r["id"], f"The screenshot was deleted "
                                        f"{SCREENSHOT_DAYS_AFTER_CLOSE} days after the report closed.")
            dropped += 1
    return {"closed": closed, "screenshotsDropped": dropped}


# --- what each person sees ---------------------------------------------------------------------


def triage_view(r: dict[str, Any], today: date, chapters: dict[str, dict[str, Any]],
                counts: Optional[dict[str, dict[str, int]]] = None) -> dict[str, Any]:
    """The triage fields, for the support team and the committee. ``counts``:
    :meth:`follow_counts`, so the committee sees each report's support (CS19);
    the reporter counts as one supporter."""
    status = r.get("status") or "new"
    d = r.get("target_date")
    n = (counts or {}).get(r["id"], {})
    return {
        "followerCount": int(n.get("followers", 0)),
        "supportCount": int(n.get("supporters", 0)) + 1,
        "summary": r.get("summary") or "", "priority": r.get("priority") or "",
        "priorityWords": PRIORITY_WORDS.get(r.get("priority") or "", ""),
        "owner": person_key(r.get("owner_chapter_id") or "", r.get("owner_user_id") or ""),
        "ownerName": r.get("owner_name") or "",
        "targetDate": d.isoformat() if isinstance(d, date) else (d or ""),
        "outOfTurn": bool(r.get("target_out_of_turn")), "targetWords": target_words(r),
        "missedTarget": missed_target(r, today),
        "shippedVersion": r.get("shipped_version") or "", "duplicateOf": r.get("duplicate_of") or "",
        "priorStatus": r.get("prior_status") or "",
        "infoAskedAt": r.get("info_asked_at"), "infoSeenAt": r.get("info_seen_at"),
        "closesAt": (r["info_seen_at"] + timedelta(days=INFO_DAYS)) if status == "needs_info"
        and r.get("info_seen_at") else None,
        "triagedAt": r.get("triaged_at"), "closedAt": r.get("closed_at"),
        "updatedAt": r.get("updated_at"), "closed": status in CLOSED,
        "liveAt": [{"chapterId": cid, "chapterName": c.get("name") or "",
                    "version": c.get("last_version") or "", "live": live_at(r, c),
                    "liveWords": LIVE_WORDS.get(live_at(r, c), "").replace("your chapter", c.get("name") or "the chapter")}
                   for cid, c in sorted(chapters.items(), key=lambda kv: kv[1].get("name") or "")
                   if c.get("status") == "active"] if status in SHIPPED else [],
    }


def _member_common(r: dict[str, Any], chapter: Optional[dict[str, Any]]) -> dict[str, Any]:
    status = r.get("status") or "new"
    marker = live_at(r, chapter)
    return {"id": r["id"], "reference": r["reference"], "kind": r["kind"],
            "kindWords": "Problem" if r["kind"] == "problem" else "Idea",
            "status": status, "statusWords": status_words(status),
            "targetDate": r["target_date"].isoformat() if isinstance(r.get("target_date"), date)
            else (r.get("target_date") or ""),
            "outOfTurn": bool(r.get("target_out_of_turn")), "targetWords": target_words(r),
            "shippedVersion": r.get("shipped_version") or "",
            "live": marker, "liveWords": LIVE_WORDS.get(marker, "")}


def summary_view(r: dict[str, Any], chapter: Optional[dict[str, Any]]) -> dict[str, Any]:
    """What every member may see of a triaged report (CS19): the summary,
    kind, status, target and shipped version, and never the reporter's text,
    the screenshot, the page address, the error lines, the reporter's name or
    the conversation (CS11). Only for a report :func:`summarised` allows."""
    out = _member_common(r, chapter)
    out["summary"] = r.get("summary") or ""
    return out


def reporter_view(r: dict[str, Any], chapter: Optional[dict[str, Any]],
                  events: list[dict[str, Any]], original: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """A reporter's own report in full, with the conversation (CS18, CS19):
    never the internal notes and never the owner's name (detail 5). Since API
    1.4 it carries ``milestone`` (stop 5a, decision 2) and ``updatedAt``."""
    out = _member_common(r, chapter)
    out["milestone"] = milestone(r, chapter, events, original)
    out["updatedAt"] = r.get("updated_at")
    out.update({
        "title": r["title"], "trying": r.get("trying") or "", "happened": r.get("happened") or "",
        "expected": r.get("expected") or "", "urgency": r.get("urgency") or "",
        "summary": r.get("summary") or "" if (r.get("status") or "new") != "new" else "",
        "filedAt": r.get("filed_at"), "receivedAt": r.get("received_at"),
        "waitingOnYou": (r.get("status") or "new") == "needs_info",
        "conversation": [{"id": e["id"], "at": e["at"], "from": "you" if e["side"] == "reporter"
                          else "support", "text": e["text"],
                          "question": bool((e.get("details") or {}).get("question"))}
                         for e in events if e["kind"] == "message"],
    })
    return out


# --- following and support (phase 5, CS19; stop 5a's rulings) ---------------------------------
#
# Decision 1 (Doug, 12-13-26, option B): a member sees only their own support,
# "You support this"; the count is the committee's. Decision 2 (option B): a
# follower's Reminder comes only for the changes that answer "when do I get
# it?": scheduled or planned, the target moved, Fixed or Built, live at their
# chapter, and closed without a fix. The same rule serves a reporter's own
# report, beside its new messages and questions.


async def follow(store: Any, report: dict[str, Any], who: dict[str, Any], *, following: bool,
                 supporting: bool, now: Optional[datetime] = None) -> dict[str, Any]:
    """Follow, support, withdraw support or stop following. Support implies
    following; stopping following withdraws support. A member may start to
    follow only a report :func:`summarised` allows; one they already follow
    they may always leave. Their own report they follow already (CS18).
    Returns the member's follower row, or {} when they no longer follow."""
    when = now or _now()
    chapter_id, user_id = who.get("chapterId") or "", who.get("userId") or ""
    if report.get("chapter_id") == chapter_id and report.get("reporter_user_id") == user_id:
        raise Refused(400, "This is your own report. You follow it already, and it counts your "
                           "support. Read it under My reports.")
    was = await store.follower(report["id"], chapter_id, user_id)
    if not was and not summarised(report):
        from .reports import NOT_FOUND

        raise Refused(404, NOT_FOUND)
    if not (following or supporting):
        await store.set_follower(report["id"], chapter_id, user_id, None)
        return {}
    if not was and (report.get("status") or "new") in CLOSED:
        raise Refused(400, f"This report is closed ({status_words(report.get('status') or '')}), so "
                           "there is nothing more to follow. File a new report if the problem is back.")
    values = {"followed_at": (was or {}).get("followed_at") or when, "supports": bool(supporting),
              "supported_at": ((was or {}).get("supported_at") or when) if supporting else None}
    await store.set_follower(report["id"], chapter_id, user_id, values)
    return {"report_id": report["id"], **values}


def follow_fields(row: Optional[dict[str, Any]]) -> dict[str, Any]:
    """What a member is told of their own following: never a count."""
    row = row or {}
    return {"following": bool(row), "supporting": bool(row.get("supports")),
            "followedAt": row.get("followed_at")}


def _day(d: Any) -> str:
    return d.isoformat() if isinstance(d, date) else (d or "")


def milestone(r: dict[str, Any], chapter: Optional[dict[str, Any]], events: list[dict[str, Any]],
              original: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    """The report's last change worth a Reminder (stop 5a, decision 2), as
    ``{"key", "words", "at"}``, or None. ``key`` changes with each such
    change, so a dismissed Reminder returns only for a new one (UI-19).
    ``original``: the report a duplicate repeats, named by its summary only
    when :func:`summarised` allows."""
    status = r.get("status") or "new"
    if status in TARGETED:
        at, moved = None, False
        for e in events:
            fields = (e.get("details") or {}).get("fields") or {}
            if e.get("kind") == "status" and (e.get("details") or {}).get("to") == status:
                at, moved = e["at"], False
            elif e.get("kind") == "field" and "target_date" in fields:
                at, moved = e["at"], True
        verb = ("Moved to " if moved else "Scheduled for " if status == "scheduled" else "Planned for ")
        target = target_words(r)
        words = verb + (target[0].lower() + target[1:] if target else "a release")
        return {"key": f"{status}:{_day(r.get('target_date'))}:{int(bool(r.get('target_out_of_turn')))}",
                "words": words, "at": at or r.get("updated_at")}
    if status in SHIPPED:
        live = live_at(r, chapter)
        version = r.get("shipped_version") or ""
        words = f"{status_words(status)} in {version}. {LIVE_WORDS.get(live, '')}".strip()
        return {"key": f"{status}:{version}:{live}", "words": words, "at": r.get("closed_at")}
    if status in CLOSED:
        if status == "duplicate":
            words = "Closed as a duplicate"
            if original:
                words += f" of {original.get('reference')}"
                if summarised(original):
                    words += f": {original.get('summary')}"
        else:
            words = f"Closed: {status_words(status)}"
        return {"key": f"{status}:{_day(r.get('closed_at'))[:19]}", "words": words, "at": r.get("closed_at")}
    return None


def owner_alerts(rows: list[dict[str, Any]], events_by: dict[str, list[dict[str, Any]]],
                 who: dict[str, Any], today: date) -> list[dict[str, Any]]:
    """The owner's alerts on the central screens (CS17, announced in phase 4):
    on each open report ``who`` owns, a comment they have not answered (a
    reporter's message, or a note by someone else, after the owner's own last
    word) and a missed target. Each clears itself when the owner writes or the
    report moves on, so none needs a dismissal."""
    me = (who.get("chapterId") or "", who.get("userId") or "")
    out = []
    for r in rows:
        if (r.get("owner_chapter_id"), r.get("owner_user_id")) != me or (r.get("status") or "new") in CLOSED:
            continue
        last_mine, comment = None, None
        for e in events_by.get(r["id"], []):
            mine = (e.get("actor_chapter_id"), e.get("actor_user_id")) == me and e.get("side") == "staff"
            if mine:
                last_mine, comment = e["at"], None
            elif e.get("kind") == "message" and e.get("side") == "reporter":
                comment = e
            elif e.get("kind") == "note" and e.get("side") == "staff":
                comment = e
        if comment is not None and (last_mine is None or comment["at"] > last_mine):
            what = "The reporter wrote" if comment.get("side") == "reporter" else \
                f"{comment.get('actor_name') or 'Someone'} added a note"
            out.append({"id": r["id"], "reference": r["reference"], "title": r["title"], "kind": "comment",
                        "words": what, "at": comment["at"]})
        if missed_target(r, today):
            out.append({"id": r["id"], "reference": r["reference"], "title": r["title"], "kind": "missed",
                        "words": f"Missed its target: {target_words(r)}", "at": r.get("target_date")})
    return out


def review(rows: list[dict[str, Any]], today: date) -> dict[str, list[dict[str, Any]]]:
    """The committee's review view: what is new, under review, waiting on its
    reporter, missed its target, and going out of turn."""
    out: dict[str, list[dict[str, Any]]] = {"new": [], "underReview": [], "waiting": [], "missed": [],
                                            "outOfTurn": []}
    for r in rows:
        status = r.get("status") or "new"
        if status == "new":
            out["new"].append(r)
        elif status == "under_review":
            out["underReview"].append(r)
        elif status == "needs_info":
            out["waiting"].append(r)
        if missed_target(r, today):
            out["missed"].append(r)
        if status in TARGETED and r.get("target_out_of_turn"):
            out["outOfTurn"].append(r)
    return out


def offered_versions(chapters: list[dict[str, Any]], own: str) -> list[str]:
    """The versions to offer when marking Fixed or Built: those the chapters
    have reported, and this system's own, newest first."""
    seen = {v for v in [own] + [c.get("last_version") or "" for c in chapters] if version_key(v)}
    return sorted(seen, key=lambda v: version_key(v) or (), reverse=True)
