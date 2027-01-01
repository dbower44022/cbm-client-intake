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
13. **Review** and **Template** (#179, RT7): an email template's draft that
   waits for the member's review (amber, after Question: someone waits on
   them), and the member's own draft once it is approved or returned (navy,
   after Report). Which they are is ``comms/template_reminders.py``, for the
   chapter's own templates and for the ones shared by the central system;
   :func:`template_items` only words the rows. **New wording** (navy, after
   them): a shared template the chapter has its own version of changed.
10. **Course** (green): a training course due for the member (TR6,
   prds/training-app-plan.md § 5.3), last of all: training waits, clients
   do not. Whether a course is due is ``courses.service.due`` alone, never
   re-decided here; :func:`course_items` only words the rows.

Closing is left out until a planned end date exists (answer 4).

**With ``HOME_REMINDER_RULES`` on** (prds/164-dismiss-reminders-plan.md,
rulings DR1 to DR22) the list differs in five ways:

- *No contact* gives way to **Client contact** (kind ``contact``, red, the day
  count): :func:`contact_items`, by the contact rules and the client's cadence
  (``portal/reminder_rules.py``). One row per client, the highest rule reached.
- **Partner contact** and **Funder contact** (kinds ``partner``, ``funder``)
  are the same rows for the records a member manages, read by
  ``portal/managed_contacts.py``; both types start switched off (DR22).
- *Email* and *Summary* are gone. A session with a summary still gets no
  *Notes* row.
- Every row can be dismissed for good, by the person who presses it alone.
  Each rule here gives its row a ``key`` that names exactly what a dismissal
  covers; :func:`dismissible` turns it into the row's Dismiss.
- Which types show, and their days, come from the rules, not from settings.
- **Calendar** (navy; #178): a coming meeting in the member's own Google
  Calendar that has no session. Rules, words and read:
  ``portal/calendar_meetings.py``. It has an address of its own, so the list
  never waits for Google. It ranks after Question and before New, the soonest
  meeting first.
"""

from __future__ import annotations

from core.session_kinds import is_ambassador

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

from portal import reminder_rules

#: Urgency, most urgent first (answer 7).
RANK = {"nocontact": 0, "contact": 0, "partner": 0.1, "funder": 0.2, "overdue": 1, "notes": 2, "email": 3, "reportq": 3.5, "calendar": 3.7, "summary": 4,
        "review": 3.6, "reviewed": 5.6, "wording": 5.7,
        "new": 5, "feedback": 5.2, "report": 5.5, "calls": 5.8, "declined": 5.9, "staff": 6, "course": 7}
#: Each kind's chip colour and word (plan § 5.3). No contact's word is the
#: day count, set per row.
CHIP = {
    "nocontact": ("red", ""),
    "contact": ("red", ""),
    "partner": ("red", ""),
    "funder": ("red", ""),
    "overdue": ("amber", "Overdue"),
    "notes": ("amber", "Notes"),
    "email": ("navy", "Email"),
    "summary": ("navy", "Summary"),
    "new": ("navy", "New"),
    "feedback": ("navy", "Feedback"),
    "reportq": ("amber", "Question"),
    "calendar": ("navy", "Calendar"),
    "report": ("navy", "Report"),
    "review": ("amber", "Review"),
    "reviewed": ("navy", "Template"),
    "wording": ("navy", "Wording"),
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


def _record(rid: str, tab: Optional[str] = None, slug: str = "mentorsessions") -> dict[str, str]:
    url = f"/{slug}/record/{rid}" + (f"?tab={tab}" if tab else "")
    return {"url": url, "target": f"cbm-rec-{slug}-{rid}"}


def _item(kind: str, name: str, reason: str, link: dict[str, str], *,
          key: str, age: float = 0.0, chip: Optional[str] = None) -> dict[str, Any]:
    tone, word = CHIP[kind]
    return {"key": key, "kind": kind, "tone": tone, "chip": chip or word, "name": name,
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
                         key=f"nocontact:{c['id']}", age=days, chip=f"{n} days"))
    return out


#: The Client, Partner and Funder contact rows: the statuses they are for, the
#: application a row opens, and where the gap starts for a record never
#: contacted, with its words.
CONTACT_STATUSES = {"client": NO_CONTACT_STATUSES, "partner": ("Active",), "funder": ("Active",)}
CONTACT_SLUGS = {"client": "mentorsessions", "partner": "partnersessions", "funder": "sponsorsessions"}
_GAP_STARTS = {
    "client": (("assignedDate", "the assignment"),),
    "partner": (("startedDate", "the partnership began"), ("createdAt", "the record was made")),
    "funder": (("startedDate", "the partnership began"), ("createdAt", "the record was made")),
}


def _mark(when: Optional[datetime]) -> str:
    """A moment inside a key, however the CRM wrote it."""
    return when.strftime("%Y%m%dT%H%M%S") if when else "none"


def contact_items(clients: Iterable[dict[str, Any]], now: datetime,
                  rules: tuple[reminder_rules.ContactRule, ...],
                  what: str = "client") -> list[dict[str, Any]]:
    """The Client contact rows, and with ``what`` "partner" or "funder" those
    records' (rulings DR2, DR7 and DR22). ``clients`` as for
    :func:`no_contact_items`, with ``cadence``. The gap starts at the last
    contact, else at the first of the dates in ``_GAP_STARTS``. The key names the rule and the gap: a
    dismissed 200% row leaves the 300% row to come, and new contact starts
    both again. A dismissed row hides the client until the next rule is
    reached: a lower rule never takes its place."""
    out = []
    for c in clients:
        if c.get("status") not in CONTACT_STATUSES[what]:
            continue
        last = since = parse_stamp(c.get("lastContact"))
        words = ""
        for field, said in _GAP_STARTS[what]:
            if since:
                break
            since, words = parse_stamp(c.get(field)), said
        if not since:
            continue
        days = _days(now, since)
        interval = reminder_rules.cadence_days(c.get("cadence"))
        rule = reminder_rules.reached(rules, days, interval)
        if rule is None:
            continue
        n = int(days)
        count = f"{n} day{'' if n == 1 else 's'}"
        reason = (f"You haven't contacted this {what} in {count}." if last
                  else f"You haven't contacted this {what} since {words} {count} ago.")
        if interval:
            reason += f" Agreed cadence: {str(c['cadence']).strip()}."
        out.append(_item("contact" if what == "client" else what, c["name"], reason,
                         _record(c["id"], slug=CONTACT_SLUGS[what]),
                         key=f"contact:{what}:{c['id']}:{rule.id}:{_mark(since)}",
                         age=days, chip=count))
    return out


def new_items(clients: Iterable[dict[str, Any]], now: datetime,
              new_days: int = NEW_DAYS) -> list[dict[str, Any]]:
    out = []
    for c in clients:
        status = c.get("status")
        if status not in NEW_STATUSES:
            continue
        assigned = parse_stamp(c.get("assignedDate"))
        recent = assigned is not None and _days(now, assigned) <= new_days
        if status == "Pending Acceptance":
            reason = "Assigned to you, waiting for you to accept"
        elif recent:
            reason = "Newly assigned to you"
        else:
            continue
        age = _days(now, assigned) if assigned else 0.0
        out.append(_item("new", c["name"], reason, _record(c["id"]),
                         key=f"new:{c['id']}:{_mark(assigned)}", age=age))
    return out


#: An Overdue row names the year of a session older than this many days,
#: also in the current year (#167): a wrong year is then easy to see.
OVERDUE_YEAR_DAYS = 90


def _held(when: datetime, now: datetime, *, year_after: Optional[int] = None) -> str:
    """The day of a session inside a row's words: "Oct 23", with its year
    when that is not this year (#166), or when the session is more than
    ``year_after`` days old (#167; not given: the year alone decides)."""
    old = year_after is not None and _days(now, when) > year_after
    return when.strftime("%b %-d") + (f", {when.year}" if old or when.year != now.year else "")


def session_items(sessions: Iterable[dict[str, Any]], names: dict[str, str],
                  now: datetime, *, summary_field: Optional[str], notes_days: int = NOTES_DAYS,
                  summaries: bool = True) -> list[dict[str, Any]]:
    """``sessions``: Completed sessions of the member's engagements (the
    caller has kept only those), with ``engagementId``, ``name``,
    ``dateStart``, ``sessionNotes``, ``nextSteps`` and, where the CRM has it,
    the summary field. ``names``: engagement id → the name the page shows.
    ``summaries`` False leaves out the Summary rows (ruling DR4); a session
    with a summary has no Notes row either way."""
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
        if has_summary:
            if summaries and notes_empty and days <= SUMMARY_DAYS:
                out.append(_item("summary", names[eid],
                                 f"{s.get('name') or 'A session'} ({_held(when, now)}): meeting summary to review",
                                 _record(eid, "sessions"), key=f"summary:{s.get('id')}", age=days))
        elif notes_empty and html_empty(s.get("nextSteps")) and days <= notes_days:
            out.append(_item("notes", names[eid], f"Session of {_held(when, now)}: no notes yet",
                             _record(eid, "sessions"), key=f"notes:{s.get('id')}", age=days))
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
        held = _held(parse_stamp(s.get("dateStart")), now, year_after=OVERDUE_YEAR_DAYS)
        rid = s["recordId"]
        link = {"url": f"/{rec['slug']}/record/{rid}?tab=sessions",
                "target": f"cbm-rec-{rec['slug']}-{rid}"}
        out.append(_item("overdue", rec["name"], f"Session of {held}: still marked Scheduled",
                         link, key=f"overdue:{s.get('id')}:{_mark(end)}", age=_days(now, end)))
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
        out.append(_item("email", name, reason, link, key=f"email:{c['id']}", age=_days(now, last)))
    return out


def waiting_words(n: int) -> str:
    return f"{n} waiting"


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
        item = _item("staff", label, waiting_words(n), {"url": url, "target": target},
                     key=f"staff:{a.get('queue') or ''}", age=float(n))
        item["count"] = n
        out.append(item)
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
                         key=f"declined:{r.get('declineId') or ''}",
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
                     key=f"feedback:{rid}", age=_days(now, when) if when else 0.0)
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
                         {"url": c["url"], "target": f"cbm-course-{c['id']}"},
                         key=f"course:{c['id']}:{str(c.get('revision') or '').split('.')[0]}"))
    return out


def call_items(asks: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """``asks``: the call campaigns naming one of the member's teams, as
    ``portal.chapter.ask_row`` words them (``name``, ``reason``, ``calls``,
    ``url``, ``target``). One Reminder each; the age slot carries the count,
    so the campaign with the most calls comes first."""
    return [_item("calls", a["name"], a["reason"], {"url": a["url"], "target": a["target"]},
                  key=f"calls:{a.get('id') or ''}", age=float(a.get("calls") or 0))
            for a in asks]


def report_items(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """``reporting.members.reminders`` rows as Reminders, each carrying its
    ``dismiss`` key (UI-19)."""
    out = []
    for r in rows:
        item = _item(r["kind"], r["name"], r["reason"], {"url": r["url"], "target": r["target"]},
                     key=f"report:{r['key']}", age=float(r.get("age") or 0.0))
        item["dismiss"] = r["key"]
        out.append(item)
    return out


def template_items(rows: Iterable[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """``rows``: ``comms.template_reminders.rows`` (``kind``, ``state``,
    ``name``, ``by``, ``at``, ``url``, ``target``, ``key``, ``shared``, and
    ``system``, the central system's word where there are two)."""
    out = []
    for r in rows:
        what = "Shared email template" if r.get("shared") else "Email template"
        by = f" by {r['by']}" if r.get("by") else ""
        if r["kind"] == "wording":
            reason = "The network has new wording. Compare it with this chapter's own version"
        elif r["kind"] == "review":
            reason = f"{what} to review, sent{by}"
        elif r["state"] == "approved":
            reason = f"{what} approved{by}. It can be released"
        else:
            reason = f"{what} returned{by}, with comments"
        if r.get("system"):
            reason = f"{r['system']}: {reason}"
        out.append(_item(r["kind"], r["name"], reason, r, key=f"{r['kind']}:{r['key']}",
                         age=_days(now, r["at"]) if r.get("at") else 0.0))
    return out


#: The one address that takes every dismissal while HOME_REMINDER_RULES is on.
DISMISS_URL = "/api/portal/home/reminders/dismiss"


def dismissible(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every row with its Dismiss, all through the one address (DR6)."""
    return [{**{k: v for k, v in i.items() if k != "key"},
             "dismiss": i["key"], "dismissUrl": DISMISS_URL} for i in items]


def without_keys(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows as they are with HOME_REMINDER_RULES off: only a report row
    and a feedback row carry a Dismiss of their own."""
    return [{k: v for k, v in i.items() if k not in ("key", "count")} for i in items]


def ranked_before(kind: str) -> list[str]:
    """The kinds listed above ``kind``, for rows that arrive after the list."""
    return [k for k, n in RANK.items() if n < RANK[kind]]


def ordered(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Most urgent kind first, then the oldest (for staff rows, the largest)
    first; the first row is marked urgent when it is a red one (plan § 5.2:
    the single most urgent row may carry the red tint)."""
    rows = sorted(items, key=lambda i: (RANK[i["kind"]], -i["age"], i["name"]))
    for i, r in enumerate(rows):
        r["urgent"] = i == 0 and r["tone"] == "red"
    return rows
