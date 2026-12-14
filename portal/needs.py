"""The home page's Needs you list (HOME_V2, phase 3; prds/home-page-plan.md
§ 4.2, Doug's answers at the phase's first stop, 11-18-26, all eight as
recommended).

The rules live here, as plain functions over rows already read, so each kind
is tested on its own. The reads are in :func:`portal.router.home_needs`.

The kinds, most urgent first (answer 7):

1. **No contact** (red, the day count): an Active, Assigned or Pending
   Acceptance engagement whose last contact, else its assignment, is older
   than the threshold (``HOME_NO_CONTACT_DAYS``, default 21). On-Hold is
   left out (answer 6).
2. **Overdue** (amber; HOME_OVERDUE_SESSIONS, Doug's four answers
   12-07-26): a session still Scheduled after its end time, or an hour
   after its start when it has none (answer B), with no look-back limit
   (answer B), on the client, partner and funder records the member
   manages or co-manages (answer B). It ranks before Notes (answer B):
   a session has to be Completed before Notes can ask for its notes.
3. **Notes** (amber): a Completed session of the last 30 days with neither
   session notes nor next steps, and no meeting summary (answer 1).
4. **Email** (navy): a conversation My Email marks awaiting a reply whose
   last message is at least one working day old (answer 3). The row opens
   the record's Communications tab with the conversation open, so Reply is
   one click away (Doug, 11-19-26).
5. **Summary** (navy): a Completed session of the last 14 days with a
   meeting summary and empty session notes (answer 2). Only the session
   notes count here: the note taker writes its action items into an empty
   next steps field, so next steps say nothing about a person's review.
6. **New** (navy): an engagement at Pending Acceptance, or assigned in the
   last 7 days (answer 5).
7. **Staff** (purple): each staff queue with items, after every mentoring
   row, largest count first (answer 7; ruling 3 is kept by the attention
   counts' own team gates).
8. **Report** (central services, phase 5; prds/central-services-plan.md
   CS18, CS19 and stop 5a's decision 2): a question waiting on the member
   (amber, *Question*, ranked after Email: the report waits on them) and,
   after New, a new message on their own report or a change on a report they
   follow that answers "when do I get it?" (navy, *Report*). Worked out by
   ``reporting.members.reminders``; each is **dismissible** (UI-19), the only
   kind here that is, because nothing else resolves it.
9. **Calls** (navy; Doug's ruling R6, 12-13-26): each Running call
   campaign that names one of the member's teams, with the calls still to
   make. It was *Where you're needed* on the At the chapter panel; it is a
   to-do, so it is a Reminder. The same rows, links and counting
   (``portal.chapter.calls_to_make`` and ``ask_row``, the Calls tab's own
   count); :func:`call_items` only makes them Reminders. After every
   mentoring and report row, before the staff queues; the campaign with the
   most calls first.
11. **Declined** (purple; Doug's ruling D6, 12-13-26): each client whose
   assignment a mentor declined and staff have not yet reassigned, for the
   Client Administration team. One row per engagement, the oldest decline
   first, opening the engagement in Client Administration. It ranks with
   the staff queues and before their counts: a client is waiting. The staff
   counts never counted these (the waiting-clients count is *Submitted*
   alone), so nothing is counted twice. Which engagements they are is
   ``core.assignment_declines.waiting`` alone; :func:`declined_items` only
   words the rows. Nothing on a CRM without the decline record type.
12. **Feedback** (navy; ruling FS7, 12-14-26, prds/feedback-send-plan.md):
   a client's answer to a feedback survey about one of the member's own
   engagements that the member has not opened yet, "New feedback from
   <contact>, <company>". It opens that answer on the engagement's Feedback
   tab. It goes once the member has opened the answer, can be dismissed
   (UI-19), and stops being listed after 30 days. **It never carries the
   score or the client's words**, and reads the same for an answer flagged
   for follow-up: staff's own alert is unchanged. Ranked after New.
   :func:`feedback_items` only words the rows.
10. **Course** (green): a training course due for the member (TR6,
   prds/training-app-plan.md § 5.3), last of all: training waits, clients
   do not. Whether a course is due is ``courses.service.due`` alone, never
   re-decided here; :func:`course_items` only words the rows.

Closing is left out until a planned end date exists (answer 4).
"""

from __future__ import annotations

from core.session_kinds import is_ambassador

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

#: Urgency, most urgent first (answer 7).
RANK = {"nocontact": 0, "overdue": 1, "notes": 2, "email": 3, "reportq": 3.5, "summary": 4,
        "new": 5, "feedback": 5.2, "report": 5.5, "calls": 5.8, "declined": 5.9, "staff": 6, "course": 7}
#: Each kind's chip colour and word (plan § 5.3). No contact's word is the
#: day count, set per row.
CHIP = {
    "nocontact": ("red", ""),
    "overdue": ("amber", "Overdue"),
    "notes": ("amber", "Notes"),
    "email": ("navy", "Email"),
    "summary": ("navy", "Summary"),
    "new": ("navy", "New"),
    "feedback": ("navy", "Feedback"),
    "reportq": ("amber", "Question"),
    "report": ("navy", "Report"),
    "calls": ("navy", "Calls"),
    "declined": ("purple", "Declined"),
    "staff": ("purple", "Staff"),
    "course": ("green", "Course"),
}
#: The statuses the no-contact rule watches (answer 6: never On-Hold).
NO_CONTACT_STATUSES = ("Active", "Assigned", "Pending Acceptance")
#: The statuses an engagement may be "new" in.
NEW_STATUSES = ("Active", "Assigned", "Pending Acceptance")
NOTES_DAYS = 30
SUMMARY_DAYS = 14
NEW_DAYS = 7
EMAIL_WORKING_DAYS = 1
#: How long a session with no end time is taken to last (answer B).
OVERDUE_DEFAULT_HOURS = 1

CM = "/mentorsessions/"


def parse_stamp(value: Any) -> Optional[datetime]:
    """A CRM stamp ("2026-11-18 14:00:00", UTC) or date ("2026-11-18") as an
    aware UTC datetime; None for anything else."""
    if not value:
        return None
    s = str(value).strip().replace("T", " ")[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def html_empty(value: Any) -> bool:
    """True when a rich-text field holds no words: tags, non-breaking spaces
    and whitespace only."""
    text = re.sub(r"<[^>]+>|&nbsp;|&#160;", "", str(value or ""))
    return not text.strip()


def add_working_days(start: datetime, days: int) -> datetime:
    """``start`` moved forward by ``days`` weekdays (Saturday and Sunday are
    skipped), keeping the time of day."""
    out = start
    left = days
    while left > 0:
        out += timedelta(days=1)
        if out.weekday() < 5:
            left -= 1
    return out


def _record(rid: str, tab: Optional[str] = None) -> dict[str, str]:
    url = f"{CM}record/{rid}" + (f"?tab={tab}" if tab else "")
    return {"url": url, "target": f"cbm-rec-mentorsessions-{rid}"}


def _item(kind: str, name: str, reason: str, link: dict[str, str], *,
          age: float = 0.0, chip: Optional[str] = None) -> dict[str, Any]:
    tone, word = CHIP[kind]
    return {"kind": kind, "tone": tone, "chip": chip or word, "name": name,
            "reason": reason, "url": link["url"], "target": link["target"],
            "age": round(age, 3)}


def _days(now: datetime, then: datetime) -> float:
    return (now - then).total_seconds() / 86400


def no_contact_items(clients: Iterable[dict[str, Any]], now: datetime,
                     threshold: int) -> list[dict[str, Any]]:
    """``clients``: the home page's engagement rows (``id``, ``name``,
    ``status``, ``lastContact``, ``assignedDate``). A threshold of 0 or less
    switches the kind off."""
    if threshold <= 0:
        return []
    out = []
    for c in clients:
        if c.get("status") not in NO_CONTACT_STATUSES:
            continue
        last = parse_stamp(c.get("lastContact"))
        since = last or parse_stamp(c.get("assignedDate"))
        if not since:
            continue
        days = _days(now, since)
        if days <= threshold:
            continue
        n = int(days)
        reason = (f"No contact for {n} days" if last
                  else f"No contact since assigned {n} days ago")
        out.append(_item("nocontact", c["name"], reason, _record(c["id"]),
                         age=days, chip=f"{n} days"))
    return out


def new_items(clients: Iterable[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    out = []
    for c in clients:
        status = c.get("status")
        if status not in NEW_STATUSES:
            continue
        assigned = parse_stamp(c.get("assignedDate"))
        recent = assigned is not None and _days(now, assigned) <= NEW_DAYS
        if status == "Pending Acceptance":
            reason = "Assigned to you, waiting for you to accept"
        elif recent:
            reason = "Newly assigned to you"
        else:
            continue
        age = _days(now, assigned) if assigned else 0.0
        out.append(_item("new", c["name"], reason, _record(c["id"]), age=age))
    return out


def session_items(sessions: Iterable[dict[str, Any]], names: dict[str, str],
                  now: datetime, *, summary_field: Optional[str]) -> list[dict[str, Any]]:
    """``sessions``: Completed sessions of the member's engagements (the
    caller has kept only those), with ``engagementId``, ``name``,
    ``dateStart``, ``sessionNotes``, ``nextSteps`` and, where the CRM has it,
    the summary field. ``names``: engagement id → the name the page shows."""
    out = []
    for s in sessions:
        if s.get("status") not in (None, "Completed") or is_ambassador(s):
            continue
        eid = s.get("engagementId")
        when = parse_stamp(s.get("dateStart"))
        if not eid or eid not in names or not when or when > now:
            continue
        days = _days(now, when)
        has_summary = bool(summary_field) and not html_empty(s.get(summary_field))
        notes_empty = html_empty(s.get("sessionNotes"))
        label = s.get("name") or "A session"
        held = when.strftime("%b %-d")
        if has_summary:
            if notes_empty and days <= SUMMARY_DAYS:
                out.append(_item("summary", names[eid],
                                 f"{label} ({held}): meeting summary to review",
                                 _record(eid, "sessions"), age=days))
        elif notes_empty and html_empty(s.get("nextSteps")) and days <= NOTES_DAYS:
            out.append(_item("notes", names[eid], f"{label} ({held}): no notes yet",
                             _record(eid, "sessions"), age=days))
    return out


def session_due_end(session: dict[str, Any]) -> Optional[datetime]:
    """When a session should have ended: its end time, else an hour after
    its start (answer B). None when it has no start."""
    start = parse_stamp(session.get("dateStart"))
    if start is None:
        return None
    end = parse_stamp(session.get("dateEnd"))
    if end is None or end < start:
        end = start + timedelta(hours=OVERDUE_DEFAULT_HOURS)
    return end


def overdue_items(sessions: Iterable[dict[str, Any]], records: dict[str, dict[str, str]],
                  now: datetime) -> list[dict[str, Any]]:
    """``sessions``: Scheduled sessions on the member's own records, each
    carrying ``recordId``. ``records``: record id → ``{"name", "slug"}``, the
    name the page shows and the application that opens it. A session is
    overdue once its end time has passed; no look-back limit (answer B)."""
    out = []
    for s in sessions:
        if s.get("status") not in (None, "Scheduled") or is_ambassador(s):
            continue
        rec = records.get(s.get("recordId") or "")
        end = session_due_end(s)
        if not rec or end is None or end >= now:
            continue
        start = parse_stamp(s.get("dateStart"))
        held = start.strftime("%b %-d") + (f", {start.year}" if start.year != now.year else "")
        label = s.get("name") or "A session"
        rid = s["recordId"]
        link = {"url": f"/{rec['slug']}/record/{rid}?tab=sessions",
                "target": f"cbm-rec-{rec['slug']}-{rid}"}
        out.append(_item("overdue", rec["name"], f"{label} ({held}): still marked Scheduled",
                         link, age=_days(now, end)))
    return out


#: Which record a conversation on several records opens on: the client's
#: engagement first (Needs you is mainly about clients).
RECORD_ORDER = ("CEngagement", "CPartnerProfile", "CSponsorProfile")


def conversation_link(conversation_id: str, records: list[dict[str, Any]]) -> dict[str, str]:
    """Where an Email row opens: the record's Communications tab with the
    conversation's window already open, so Reply is one click away (Doug,
    11-19-26, option C). My Email's own link only when no record has a page."""
    usable = [r for r in records if r.get("slug") and r.get("id")]
    if not usable:
        return {"url": f"/myemail/?conversation={conversation_id}", "target": "cbm-myemail"}
    rank = {e: i for i, e in enumerate(RECORD_ORDER)}
    rec = min(usable, key=lambda r: rank.get(r.get("entity"), len(rank)))
    return {
        "url": (f"/{rec['slug']}/record/{rec['id']}"
                f"?tab=communications&conversation={conversation_id}"),
        "target": f"cbm-rec-{rec['slug']}-{rec['id']}",
    }


def email_items(conversations: Iterable[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """My Email's own rows (``build_inbox``): awaiting a reply, and waiting
    at least one working day."""
    out = []
    for c in conversations:
        if not c.get("awaitingReply"):
            continue
        last = parse_stamp(c.get("lastMessageAt"))
        if not last or add_working_days(last, EMAIL_WORKING_DAYS) > now:
            continue
        records = c.get("records") or []
        name = (records[0].get("name") if records else "") or "A conversation"
        subject = (c.get("subject") or c.get("name") or "").strip()
        reason = "Waiting for your reply" + (f": {subject}" if subject else "")
        link = conversation_link(c["id"], records)
        out.append(_item("email", name, reason, link, age=_days(now, last)))
    return out


def staff_items(attention: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Today's attention counts (``GET /api/portal/attention`` items), one
    row per queue with items. The age slot carries the count, so the sort
    puts the largest queue first."""
    out = []
    for a in attention:
        n = int(a.get("count") or 0)
        if n <= 0:
            continue
        url = a.get("url") or "/"
        target = "cbm-" + url.strip("/").split("/")[0] if url.strip("/") else "_blank"
        label = a.get("label") or "Items awaiting processing"
        out.append(_item("staff", label, f"{n} waiting", {"url": url, "target": target},
                         age=float(n)))
    return out


def declined_items(rows: Iterable[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """``rows``: ``core.assignment_declines.waiting`` (``id``, ``name``,
    ``mentorName``, ``declinedAt``). One Reminder each, opening the
    engagement in Client Administration; the oldest decline first."""
    out = []
    for r in rows:
        when = parse_stamp(r.get("declinedAt"))
        day = (when.strftime("%b %-d") + (f", {when.year}" if when.year != now.year else "")) if when else ""
        who = r.get("mentorName") or "The mentor"
        reason = f"{who} declined this client" + (f" on {day}" if day else "") + ". Choose another mentor"
        out.append(_item("declined", r["name"], reason,
                         {"url": f"/assignments/?engagement={r['id']}", "target": "cbm-assignments"},
                         age=_days(now, when) if when else 0.0))
    return out


#: Where a Feedback row's Dismiss is recorded (``portal.router``).
FEEDBACK_DISMISS_URL = "/api/portal/home/feedback/dismiss"


def feedback_items(responses: Iterable[dict[str, Any]], names: dict[str, str],
                   now: datetime) -> list[dict[str, Any]]:
    """``responses``: the answers about the member's own engagements that
    they have not opened (``id``, ``engagementId``, ``contactName``,
    ``surveyKey``, ``submittedAt``). ``names``: engagement id → the name the
    page shows. One row each, with no score and none of the client's words
    (ruling FS7), opening the answer on the engagement's Feedback tab."""
    out = []
    for r in responses:
        eid, rid = r.get("engagementId") or "", r.get("id") or ""
        if not rid or eid not in names:
            continue
        when = parse_stamp(r.get("submittedAt"))
        who = (r.get("contactName") or "").strip() or "your client"
        day = (when.strftime("%b %-d") + (f", {when.year}" if when.year != now.year else "")) if when else ""
        kind = "Evaluation feedback" if r.get("surveyKey") == "evaluation-feedback" else "Mentoring feedback"
        item = _item("feedback", f"New feedback from {who}, {names[eid]}",
                     kind + (f", received {day}" if day else ""),
                     {"url": f"{CM}record/{eid}?tab=feedback&response={rid}",
                      "target": f"cbm-rec-mentorsessions-{eid}"},
                     age=_days(now, when) if when else 0.0)
        item["dismiss"] = f"feedback:{rid}"
        item["dismissUrl"] = FEEDBACK_DISMISS_URL
        out.append(item)
    return out


def course_items(due: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """``due``: the member's due courses from ``courses.service.due_courses``
    (``id``, ``title``, ``minutes``, ``url``, ``reminder``). One row each,
    "Course due: <name>", opening the course page in the tab the in-application
    reminder uses. A course due again names its change, as the reminder does."""
    out = []
    for c in due:
        reminder = c.get("reminder") or {}
        minutes = int(c.get("minutes") or 0)
        length = f"About {minutes} minutes" if minutes else "A training course"
        if reminder.get("again"):
            change = (reminder.get("change") or "").strip()
            reason = f"Due again, revision {c.get('revision')}" + (f": {change}" if change else "")
        else:
            reason = length
        out.append(_item("course", f"Course due: {c['title']}", reason,
                         {"url": c["url"], "target": f"cbm-course-{c['id']}"}))
    return out


def call_items(asks: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """``asks``: the call campaigns naming one of the member's teams, as
    ``portal.chapter.ask_row`` words them (``name``, ``reason``, ``calls``,
    ``url``, ``target``). One Reminder each; the age slot carries the count,
    so the campaign with the most calls comes first."""
    return [_item("calls", a["name"], a["reason"], {"url": a["url"], "target": a["target"]},
                  age=float(a.get("calls") or 0))
            for a in asks]


def report_items(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """``reporting.members.reminders`` rows as Reminders, each carrying its
    ``dismiss`` key (UI-19)."""
    out = []
    for r in rows:
        item = _item(r["kind"], r["name"], r["reason"], {"url": r["url"], "target": r["target"]},
                     age=float(r.get("age") or 0.0))
        item["dismiss"] = r["key"]
        out.append(item)
    return out


def ordered(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Most urgent kind first, then the oldest (for staff rows, the largest)
    first; the first row is marked urgent when it is a red one (plan § 5.2:
    the single most urgent row may carry the red tint)."""
    rows = sorted(items, key=lambda i: (RANK[i["kind"]], -i["age"], i["name"]))
    for i, r in enumerate(rows):
        r["urgent"] = i == 0 and r["tone"] == "red"
    return rows
