"""A local copy of the session invitation pop-ups (#140, task 5), for review.

The pages, their scripts and stylesheets are the application's own, served
by the real application, as in ``grid_sessions_preview.py`` (Client, Partner
and Funder Management, signed in as Joe Mentor). Everything about sessions
and their invitations is canned here, kept in memory until the server stops:
the session records, the preview the pop-ups ask for, the Invitation
section's answers, the sends, and the look-up and making of an outside
invitee. No CRM, no Google, no database, no sign-in: nothing here touches a
live system, and no email is sent.

Start it (from the repository root)::

    uv run python scripts/dev/session_invitations_preview.py

It prints its links. On each application's record, the **Sessions** tab
lists eight sessions, the first seven one for each state of the Invitation
section:

- *Quarterly check-in*: sent, on another member's calendar (Mia
  Membertest's), with an answer from each invitee.
- *Planning call*: saved without inviting ("No invitation was sent.").
- *Budget review*: not sent, Google was busy ("Send again").
- *Workshop follow-up*: saved without notifying ("Send update"); Dana
  Whitfield, a chapter member not on this record, is not on the
  invitation yet.
- *Board introduction*: sent, and the answers could not be read.
- *Site visit*: made before the feature, no invitation.
- *Kick-off*: completed, no Invitation section.
- *Winter review*: 60 days ago and still Scheduled, with an invitation (#167).

**A date in the past** (#167): saving a Scheduled session whose start has
passed asks "Is that right?" first, for a new session or a changed start or
status; *Winter review* saved for its notes alone is not asked about.

**Add session** opens the Send invitation pop-up on Save; **Edit** on a
sent session, with the time or the invitees changed, opens Send update; a
change to the notes alone saves at once. **Invite someone else** knows four
addresses: ``pat.lee@vendor.example`` (a contact known to the CRM, not on
this record), ``dana.whitfield@sbm.example`` (a chapter member not on this
record), ``omar.haddad@sbm.example`` (a chapter member with no chapter
address, refused) and ``rosa@riversidebakery.example`` (already a contact of
the record). Any other address offers the short form.

``?invitations=off`` on a link shows the application with session
invitations switched off: the old "Create a calendar invite?" dialog and the
old editor (``?invitations=on`` returns). ``?sends=fail`` makes every send
fail as Google does when it is busy (``?sends=ok`` returns). Each choice is
kept in a cookie. ``/reset`` puts the sample sessions and people back
(``/reset?ahead=off``: with every session Completed). ``--plain``
starts it with the UI standards switches off; ``--slow 2`` makes the
invitation preview answer after two seconds, so a save pressed while the
editor is still loading can be tried.
"""
from __future__ import annotations

import argparse
import copy
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PORT = 8936
SLUGS = ("mentorsessions", "partnersessions", "sponsorsessions")
CHAPTER = "Sample Business Mentors"


def _stamp(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _at(days: float, hour: int = 15) -> str:
    """A UTC stamp ``days`` from today at ``hour``:00 UTC."""
    base = datetime.now(timezone.utc).replace(hour=hour, minute=0, second=0, microsecond=0)
    return _stamp(base + timedelta(days=days))


def _plus(stamp: str, minutes: int) -> str:
    return _stamp(datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S") + timedelta(minutes=minutes))


# Everyone the copy knows. ``chapter`` is a chapter member's chapter address
# ("" = a member with none); ``kind`` is their place on the sample record.
PEOPLE: dict[str, dict[str, Any]] = {
    "C1": {"name": "Rosa Rivera", "email": "rosa@riversidebakery.example", "company": "Riverside Bakery", "kind": "contact"},
    "C3": {"name": "Luis Rivera", "email": "luis@riversidebakery.example", "company": "Riverside Bakery", "kind": "contact"},
    "C7": {"name": "Kim Park", "email": "", "company": "Riverside Bakery", "kind": "contact"},
    "c-joe": {"name": "Joe Mentor", "email": "joe.home@example.com", "chapter": "joe.mentor@sbm.example", "kind": "member"},
    "c-mia": {"name": "Mia Membertest", "email": "mia.home@example.com", "chapter": "mia.membertest@sbm.example", "kind": "member"},
    "X1": {"name": "Pat Lee", "email": "pat.lee@vendor.example", "company": "Lee Design Studio", "kind": "outside"},
    "X2": {"name": "Dana Whitfield", "email": "dana.home@example.com", "chapter": "dana.whitfield@sbm.example", "kind": "outside"},
    "X3": {"name": "Omar Haddad", "email": "omar.home@example.com", "chapter": "", "kind": "outside"},
}
BY_ADDRESS = {"pat.lee@vendor.example": "X1", "dana.whitfield@sbm.example": "X2", "dana.home@example.com": "X2",
              "omar.haddad@sbm.example": "X3", "omar.home@example.com": "X3",
              "rosa@riversidebakery.example": "C1", "luis@riversidebakery.example": "C3"}
COMPANIES = [{"id": "A1", "name": "Lee Design Studio"}, {"id": "A2", "name": "Lakewood Chamber of Commerce"},
             {"id": "A3", "name": "Key Bank"}, {"id": "A4", "name": "Key Bank"},
             {"id": "A5", "name": "Riverside Bakery"}]
ORGANIZERS = {"u-joe": ("Joe Mentor", "joe.mentor@sbm.example"), "u-mia": ("Mia Membertest", "mia.membertest@sbm.example")}
YOU = "u-joe"
_START = (copy.deepcopy(PEOPLE), dict(BY_ADDRESS))
RECORD_PEOPLE = ["C1", "C3", "C7"]


def standard_message(name: str, mailbox: str) -> str:
    return (f"{name} of {CHAPTER} has scheduled this meeting with you.\n\n"
            "Use the meeting link in this invitation to join.\n\n"
            f"To change the time, or to add someone to the meeting, reply to {name} at {mailbox}.")


def _session(sid: str, name: str, status: str, start: str, attendees: list[str], *, state: Optional[str] = None,
             event: bool = False, organizer: Optional[str] = None, sent_at: Optional[str] = None,
             sent_by: Optional[str] = None, note: Optional[str] = None, replies: Optional[dict[str, str]] = None,
             replies_read: bool = True, on_event: Optional[list[str]] = None) -> dict[str, Any]:
    org = organizer or (YOU if event else None)
    return {
        "id": sid, "name": name, "status": status, "sessionType": "Partner Meeting", "dateStart": start,
        "dateEnd": _plus(start, 60), "attendees": attendees, "videoMeetingLink": "https://meet.google.com/abc-defg-hij" if event else "",
        "meetingType": ["Video"], "sessionNotes": "", "nextSteps": "",
        "googleCalendarEventId": "ev-" + sid if event else None, "calendarOrganizerId": org,
        "invitationStatus": state, "invitationSentAt": sent_at, "invitationSentBy": sent_by,
        "invitationNote": note,
        "invitationMessage": standard_message(*ORGANIZERS[org]) if (event and org) else None,
        "_replies": replies or {}, "_repliesRead": replies_read, "_onEvent": on_event,
    }


def sample() -> dict[str, dict[str, Any]]:
    rows = [
        _session("iS1", "Quarterly check-in", "Scheduled", _at(6), ["C1", "C3", "c-mia", "X1"], state="Sent", event=True,
                 organizer="u-mia", sent_at=_at(-1, 19), sent_by="Mia Membertest",
                 replies={"rosa@riversidebakery.example": "Accepted", "luis@riversidebakery.example": "Declined",
                          "pat.lee@vendor.example": "Maybe"}),
        _session("iS2", "Planning call", "Scheduled", _at(9), ["C1", "c-joe"], state="Not invited"),
        _session("iS3", "Budget review", "Scheduled", _at(12), ["C1", "C3", "c-joe"], state="Not sent",
                 note="Google was busy and refused the request after several tries."),
        _session("iS4", "Workshop follow-up", "Scheduled", _at(15), ["C1", "C3", "X2", "c-joe"], state="Not notified",
                 event=True, sent_at=_at(-2, 20), sent_by="Joe Mentor",
                 replies={"rosa@riversidebakery.example": "No answer yet", "luis@riversidebakery.example": "Accepted"},
                 on_event=["rosa@riversidebakery.example", "luis@riversidebakery.example"]),
        _session("iS5", "Board introduction", "Scheduled", _at(20), ["C1", "C7", "c-joe"], state="Sent", event=True,
                 sent_at=_at(-3, 14), sent_by="Joe Mentor", replies_read=False),
        _session("iS6", "Site visit", "Scheduled", _at(25), ["C1", "C3"]),
        _session("iS8", "Winter review", "Scheduled", _at(-60), ["C1", "c-joe"], state="Sent", event=True,
                 sent_at=_at(-70, 18), sent_by="Joe Mentor"),
        _session("iS7", "Kick-off", "Completed", _at(-30), ["C1", "C3", "c-joe"]),
    ]
    rows[-1]["sessionNotes"] = "<p>Agreed the first three goals.</p>"
    return {r["id"]: r for r in rows}


STORE: dict[str, dict[str, dict[str, Any]]] = {}
SEQ = {"n": 100}


def store(slug: str) -> dict[str, dict[str, Any]]:
    if slug not in STORE:
        STORE[slug] = sample()
    return STORE[slug]


def person(pid: str) -> dict[str, Any]:
    return PEOPLE.get(pid) or {"name": "A contact", "email": "", "kind": "outside"}


def invite_at(pid: str) -> str:
    p = person(pid)
    return p["chapter"] if "chapter" in p else p.get("email", "")


def summary(s: dict[str, Any]) -> dict[str, Any]:
    return {"status": s.get("invitationStatus"), "sentAt": s.get("invitationSentAt"),
            "sentBy": s.get("invitationSentBy"), "note": s.get("invitationNote"),
            "message": s.get("invitationMessage"), "organizerId": s.get("calendarOrganizerId"),
            "transcribed": None, "hasEvent": bool(s.get("googleCalendarEventId"))}


def public(s: dict[str, Any], on: bool) -> dict[str, Any]:
    """A session as ``GET /sessions/{id}`` answers, after ``mark_attendees``."""
    out = {k: v for k, v in s.items() if not k.startswith("_")}
    details = []
    for pid in s["attendees"]:
        p = person(pid)
        row = {"id": pid, "name": p["name"], "email": p.get("email") or None, "phone": None,
               "companyName": p.get("company"), "companyId": None}
        if on:
            row.update({"kind": p["kind"], "former": False, "chapterMember": "chapter" in p})
            if "chapter" in p:
                row["chapterEmail"] = p["chapter"]
        details.append(row)
    out["attendeeDetails"] = details
    out["attendeeNames"] = [d["name"] for d in details]
    out.update({"transcriptFieldExists": False, "aiSummaryFieldExists": False,
                "googleCalendarEventIdFieldExists": True})
    if on:
        out["invitationsEnabled"] = True
        out["invitation"] = summary(s)
        out["outsideInvitees"] = [d["id"] for d in details if d["kind"] == "outside"]
    else:
        for k in [k for k in out if k.startswith("invitation") or k == "calendarOrganizerId"]:
            out.pop(k)
    return out


def classify(attendees: list[str], mailbox: str) -> tuple[list[dict], list[dict]]:
    invited, left, seen = [], [], set()
    for pid in attendees:
        p = person(pid)
        row = {"id": pid, "name": p["name"]}
        member = "chapter" in p
        email = invite_at(pid)
        if member and not email:
            left.append({**row, "reason": "a chapter member with no chapter email address", "code": "memberNoEmail"})
        elif not email:
            left.append({**row, "reason": "no email address", "code": "noEmail"})
        elif email == mailbox:
            left.append({**row, "reason": "the organizer: the event is on this person's own calendar", "code": "organizer"})
        elif email in seen:
            left.append({**row, "reason": "the same email address as another invitee", "code": "duplicate"})
        else:
            seen.add(email)
            invited.append({**row, "email": email, "member": member})
    return invited, left


def when_words(stamp: Optional[str], tz: str) -> str:
    if not stamp:
        return "no time"
    when = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    suffix = " UTC"
    try:
        from zoneinfo import ZoneInfo

        when, suffix = when.astimezone(ZoneInfo(tz)), ""
    except Exception:  # noqa: BLE001
        pass
    return f"{when:%a}, {when:%b} {when.day}, {when.hour % 12 or 12}:{when:%M} {when:%p}{suffix}"


def preview(slug: str, body: dict[str, Any]) -> dict[str, Any]:
    sid = body.get("sessionId")
    changes = body.get("changes") or {}
    stored = copy.deepcopy(store(slug)[sid]) if sid else {"attendees": [], "status": "Scheduled"}
    draft = dict(stored)
    for k in ("name", "dateStart", "dateEnd", "status", "videoMeetingLink"):
        if k in changes:
            draft[k] = changes[k]
    attendees = body.get("attendees")
    ids = list(attendees) if attendees is not None else list(stored["attendees"])
    event = bool(stored.get("googleCalendarEventId"))
    org = stored.get("calendarOrganizerId") if event else YOU
    name, mailbox = ORGANIZERS[org or YOU]
    invited, left = classify(ids, mailbox)
    state = summary(stored) if sid else {}
    standard = standard_message(name, mailbox)
    message = body.get("invitationMessage")
    text = (message or standard) if message is not None else (state.get("message") or standard)
    tz = body.get("timeZone") or ""
    words, items = [], []
    if sid:
        if (draft.get("name") or "") != (stored.get("name") or ""):
            words.append(f"Title: {draft.get('name')}, was {stored.get('name')}")
            items.append({"what": "title"})
        if (draft.get("dateStart") or "") != (stored.get("dateStart") or ""):
            words.append(f"Time: {when_words(draft.get('dateStart'), tz)}, was {when_words(stored.get('dateStart'), tz)}")
            items.append({"what": "time"})
        if attendees is not None:
            for pid in ids:
                if pid not in stored["attendees"]:
                    words.append(f"Added: {person(pid)['name']}")
                    items.append({"what": "added", "id": pid})
            for pid in stored["attendees"]:
                if pid not in ids:
                    words.append(f"Removed: {person(pid)['name']}")
                    items.append({"what": "removed", "id": pid})
        if message is not None and message.strip() and message.strip() != (state.get("message") or "").strip():
            words.append("The message was changed")
            items.append({"what": "message"})
    start = draft.get("dateStart")
    past = bool(start) and datetime.strptime(start, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc) < (
        datetime.now(timezone.utc) - timedelta(minutes=5))
    status = draft.get("status") or ""
    if status == "Cancelled":
        kind = "cancel" if event else "none"
    elif status != "Scheduled":
        kind = "none"
    elif not event:
        kind = "invitation" if start and not past else "none"
    else:
        kind = "update" if words or state.get("status") in ("Not sent", "Not notified") else "none"
    link = (draft.get("videoMeetingLink") or "").strip()
    return {"enabled": True, "kind": kind, "status": state.get("status"), "hasEvent": event, "past": past,
            "organizer": {"userId": org or YOU, "name": name, "mailbox": mailbox, "isYou": (org or YOU) == YOU},
            "problem": None, "invited": invited, "notInvited": left, "title": draft.get("name") or "Session",
            "dateStart": start, "dateEnd": draft.get("dateEnd"), "meetingLink": link or None,
            "meetWillBeMade": not link and not event, "message": text, "standardMessage": standard,
            "changes": words, "changeItems": items}


def apply_choice(s: dict[str, Any], choice: Optional[str], message: Optional[str], *, relevant: bool,
                 fail: bool, force: bool = False) -> dict[str, Any]:
    """What the engine does with a save's choice, in short."""
    event = bool(s.get("googleCalendarEventId"))
    was = s.get("invitationStatus")
    if message is not None:
        s["invitationMessage"] = message
    if s["status"] == "Cancelled":
        if not event:
            return {"ok": True, "skipped": True}
        # The cancellation went out: when and by whom are kept (repair round).
        s.update({"googleCalendarEventId": None, "calendarOrganizerId": None, "invitationStatus": None,
                  "invitationNote": None, "invitationSentAt": _stamp(datetime.now(timezone.utc)),
                  "invitationSentBy": "Joe Mentor"})
        if "meet.google.com" in (s.get("videoMeetingLink") or ""):
            s["videoMeetingLink"] = ""
        return {"ok": True, "cancelled": True, "action": "cancelled"}
    if s["status"] != "Scheduled":
        return {"ok": True, "skipped": True}
    quiet = choice in ("withoutNotifying", "withoutInviting")
    if not event:
        if quiet:
            s.update({"invitationStatus": "Not invited", "invitationNote": None})
            return {"ok": True, "skipped": True, "declined": True, **({"action": "notInvited"} if was != "Not invited" else {})}
        if was == "Not invited" and choice != "send" and not force:
            return {"ok": True, "skipped": True, "notInvited": True}
        if not (force or choice == "send" or relevant or was == "Not sent"):
            return {"ok": True, "skipped": True}
        if fail:
            words = "Google was busy and refused the request after several tries."
            s.update({"invitationStatus": "Not sent", "invitationNote": words})
            return {"ok": False, "failed": "create", "reason": words, "passing": True,
                    "error": words + " Wait a minute, then open the session and press Save session to try again.",
                    "action": "failed"}
        s.update({"googleCalendarEventId": "ev-" + s["id"], "calendarOrganizerId": YOU,
                  "videoMeetingLink": s.get("videoMeetingLink") or "https://meet.google.com/new-meet-xyz",
                  "invitationStatus": "Sent", "invitationSentAt": _stamp(datetime.now(timezone.utc)),
                  "invitationSentBy": "Joe Mentor", "invitationNote": None})
        s["invitationMessage"] = s.get("invitationMessage") or standard_message(*ORGANIZERS[YOU])
        s["_replies"], s["_onEvent"] = {}, None
        return {"ok": True, "eventId": s["googleCalendarEventId"], "meetLink": s["videoMeetingLink"], "action": "sent"}
    act = relevant if quiet else (force or relevant or was == "Not sent" or (choice == "send" and was == "Not notified"))
    if not act:
        return {"ok": True, "skipped": True}
    if fail and not quiet:
        words = "Google was busy and refused the request after several tries."
        s.update({"invitationStatus": "Not sent", "invitationNote": words})
        return {"ok": False, "failed": "update", "reason": words, "passing": True,
                "error": words + " Wait a minute, then open the session and press Save session to try again.",
                "action": "failed"}
    s.update({"invitationStatus": "Not notified" if quiet else "Sent",
              "invitationSentAt": _stamp(datetime.now(timezone.utc)), "invitationSentBy": "Joe Mentor",
              "invitationNote": None})
    if not quiet:
        # A change of time sets every answer back (live test, 12-17-26).
        s["_replies"] = {e: "No answer yet" for e in s.get("_replies") or {}}
        s["_onEvent"] = None
    action = "notNotified" if quiet else ("sent" if was in ("Not sent", "Not invited") else "updated")
    return {"ok": True, "eventId": s["googleCalendarEventId"], "updated": True, "notified": not quiet, "action": action}


#: ``--slow``: the preview answers after this many seconds, as the live
#: system's does after about one, so a save pressed before it can be tried.
SLOW = {"seconds": 0.0}


def build(plain: bool = False):
    import grid_sessions_preview as grids
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse, Response
    from starlette.routing import Route

    inner = grids.build(plain)

    def on(request) -> bool:
        return request.cookies.get("si_inv") != "off"

    def failing(request) -> bool:
        return request.cookies.get("si_sends") == "fail"

    def slug_of(request) -> str:
        return request.path_params["slug"]

    async def from_inner(request, path: str) -> Any:
        import httpx

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=inner), base_url="http://preview",
                                     cookies=request.cookies) as client:
            res = await client.get(path)
            return res.json()

    async def config(request):
        out = await from_inner(request, f"/{slug_of(request)}/api/session")
        out["gcalEnabled"] = True
        return JSONResponse(out)

    async def fields(request):
        # The session's statuses, so a session can be cancelled here too.
        out = await from_inner(request, f"/{slug_of(request)}/api/fields")
        opts = out.setdefault("options", {})
        if not opts.get("status"):
            opts["status"] = ["Scheduled", "Completed", "Cancelled", "No Show"]
        return JSONResponse(out)

    def session_rows(slug: str) -> list[dict[str, Any]]:
        return [{"id": s["id"], "name": s["name"], "status": s["status"], "sessionType": s["sessionType"],
                 "dateStart": s["dateStart"], "dateEnd": s["dateEnd"],
                 "participants": [person(p)["name"] for p in s["attendees"]]}
                for s in sorted(store(slug).values(), key=lambda r: r["dateStart"] or "", reverse=True)]

    async def record(request):
        slug = slug_of(request)
        out = await from_inner(request, f"/{slug}/api/records/{request.path_params['rid']}")
        out["contacts"] = [{"id": pid, "name": person(pid)["name"], "email": person(pid)["email"] or None,
                            "phone": None, "title": None} for pid in RECORD_PEOPLE]
        out["cbmContacts"] = [{"contactId": "c-joe", "name": "Joe Mentor"}, {"contactId": "c-mia", "name": "Mia Membertest"}]
        out["sessions"] = session_rows(slug)
        return JSONResponse(out)

    async def session_get(request):
        s = store(slug_of(request)).get(request.path_params["sid"])
        if not s:
            return JSONResponse({"detail": "This session does not exist or you do not have access to it."}, 404)
        return JSONResponse(public(s, on(request)))

    def _save(request, s: dict[str, Any], body: dict[str, Any], is_new: bool) -> dict[str, Any]:
        changes = dict(body.get("changes") or {})
        before = copy.deepcopy(s)
        for k, v in changes.items():
            if k in ("name", "status", "sessionType", "dateStart", "dateEnd", "videoMeetingLink", "sessionNotes",
                     "nextSteps", "meetingType", "nextSessionDateTime"):
                s[k] = v
        if body.get("attendees") is not None:
            s["attendees"] = list(body["attendees"])
        if not on(request):
            # As before the feature: a new Scheduled session's event, unless skipped.
            if is_new and s["status"] == "Scheduled" and not body.get("skipCalendar"):
                s["googleCalendarEventId"] = "ev-" + s["id"]
                return {"ok": True, "meetLink": "https://meet.google.com/new-meet-xyz"}
            return {"ok": True, "updated": True} if s.get("googleCalendarEventId") else {"ok": True, "skipped": True}
        message = body.get("invitationMessage")
        relevant = is_new or any(before.get(k) != s.get(k) for k in ("name", "dateStart", "dateEnd", "status")) or \
            sorted(before["attendees"]) != sorted(s["attendees"]) or (
                message is not None and message.strip() != (before.get("invitationMessage") or "").strip())
        cal = apply_choice(s, body.get("invitation"), message, relevant=relevant, fail=failing(request))
        cal["invitation"] = summary(s)
        return cal

    async def session_put(request):
        s = store(slug_of(request)).get(request.path_params["sid"])
        if not s:
            return JSONResponse({"detail": "This session does not exist or you do not have access to it."}, 404)
        cal = _save(request, s, await request.json(), False)
        out = public(s, on(request))
        out["calendar"] = cal
        return JSONResponse(out)

    async def session_create(request):
        body = await request.json()
        SEQ["n"] += 1
        sid = f"iN{SEQ['n']}"
        s = _session(sid, "", "Scheduled", _at(7), [])
        store(slug_of(request))[sid] = s
        cal = _save(request, s, body, True)
        out = public(s, on(request))
        out["calendar"] = cal
        return JSONResponse(out)

    async def preview_view(request):
        if not on(request):
            return JSONResponse({"detail": "Not found"}, 404)
        if SLOW["seconds"]:
            import asyncio

            await asyncio.sleep(SLOW["seconds"])
        return JSONResponse(preview(slug_of(request), await request.json()))

    async def state_view(request):
        if not on(request):
            return JSONResponse({"detail": "Not found"}, 404)
        s = store(slug_of(request))[request.path_params["sid"]]
        event = bool(s.get("googleCalendarEventId"))
        org = s.get("calendarOrganizerId") or YOU
        name, mailbox = ORGANIZERS[org]
        invited, left = classify(s["attendees"], mailbox)
        read = event and s.get("_repliesRead", True)
        for p in invited:
            on_event = s.get("_onEvent")
            p["onEvent"] = (p["email"] in on_event if on_event is not None else True) if read else None
            p["answer"] = (s["_replies"].get(p["email"], "No answer yet") if p["onEvent"] else None) if read else None
        return JSONResponse({"enabled": True, **summary(s),
                             "organizer": {"userId": org, "name": name, "mailbox": mailbox, "isYou": org == YOU,
                                           "stored": True},
                             "invitees": invited, "notInvited": left, "others": [], "repliesRead": bool(read)})

    async def send_view(request):
        if not on(request):
            return JSONResponse({"detail": "Not found"}, 404)
        s = store(slug_of(request))[request.path_params["sid"]]
        body = await request.json()
        if s["status"] != "Scheduled":
            cal = {"ok": False, "refused": True,
                   "error": "Only a session whose status is Scheduled has an invitation, so nothing was sent."}
        else:
            cal = apply_choice(s, "send", body.get("invitationMessage"), relevant=True, fail=failing(request),
                               force=True)
        cal["invitation"] = summary(s)
        out = public(s, True)
        out["calendar"] = cal
        return JSONResponse(out)

    async def outside_view(request):
        if not on(request):
            return JSONResponse({"detail": "Not found"}, 404)
        body = await request.json()
        missing = [w for k, w in (("firstName", "first name"), ("lastName", "last name"),
                                  ("emailAddress", "email address")) if not str(body.get(k) or "").strip()]
        if missing:
            return JSONResponse({"detail": "To invite someone else, give their " + " and ".join(missing) + "."}, 400)
        email = body["emailAddress"].strip().lower()
        mode = body.get("mode") or "find"
        pid = BY_ADDRESS.get(email)
        answer: dict[str, Any] = {"found": bool(pid), "created": False, "added": False, "contact": None,
                                  "message": None, "phoneDropped": False, "access": None}
        if not pid:
            if mode != "create":
                return JSONResponse(answer)
            SEQ["n"] += 1
            pid = f"X{SEQ['n']}"
            company = next((c["name"] for c in COMPANIES if c["id"] == body.get("accountId")), None) or body.get("newCompanyName")
            PEOPLE[pid] = {"name": f"{body['firstName'].strip()} {body['lastName'].strip()}", "email": email,
                           "company": company, "kind": "outside"}
            BY_ADDRESS[email] = pid
            answer["created"] = True
            phone = "".join(ch for ch in str(body.get("phoneNumber") or "") if ch.isdigit())
            answer["phoneDropped"] = bool(body.get("phoneNumber")) and not 10 <= len(phone) <= 15
        p = person(pid)
        member = "chapter" in p
        at = invite_at(pid)
        reason = None
        msg = None
        if p["kind"] == "contact":
            msg = f"{p['name']} is already a contact of this record. Tick them in the list of people to invite."
        elif member and not at:
            reason = "a chapter member with no chapter email address"
            msg = (f"{p['name']} is a chapter member with no chapter email address, so they cannot be invited. "
                   "A chapter member is never invited at a personal address.")
        elif member:
            msg = f"{p['name']} is a chapter member, not on this record. The invitation goes to {at}."
        contact = {"id": pid, "name": p["name"], "email": p.get("email") or None, "companyName": p.get("company"),
                   "companyId": None, "kind": p["kind"], "former": False, "chapterMember": member,
                   "chapterEmail": p.get("chapter") if member else None, "inviteAt": at or None,
                   "canInvite": reason is None, "reason": reason, "message": msg}
        answer["contact"], answer["message"] = contact, msg
        if mode == "find" or p["kind"] != "outside":
            return JSONResponse(answer)
        if reason:
            return JSONResponse({"detail": msg}, 409)
        answer["added"] = True
        return JSONResponse(answer)

    async def companies(request):
        q = (request.query_params.get("q") or "").strip().lower()
        return JSONResponse({"companies": [c for c in COMPANIES if q and q in c["name"].lower()]})

    async def choice(request):
        keep = "&".join(f"{k}={v}" for k, v in request.query_params.items() if k not in ("invitations", "sends"))
        res = Response(status_code=307, headers={"Location": request.url.path + ("?" + keep if keep else "")})
        for key, cookie in (("invitations", "si_inv"), ("sends", "si_sends")):
            if key in request.query_params:
                res.set_cookie(cookie, request.query_params[key], path="/")
        return res

    async def reset(request):
        STORE.clear()
        PEOPLE.clear(); PEOPLE.update(copy.deepcopy(_START[0]))
        BY_ADDRESS.clear(); BY_ADDRESS.update(_START[1])
        # ``/reset?ahead=off``: no record has a Scheduled session still to come.
        if request.query_params.get("ahead") == "off":
            for slug in SLUGS:
                for s in store(slug).values():
                    s["status"] = "Completed"
        return Response("The sample sessions are back.\n", media_type="text/plain")

    api = "/{slug}/api"
    routes = Starlette(routes=[
        Route("/reset", reset),
        Route(api + "/session", config),
        Route(api + "/fields", fields),
        Route(api + "/records/{rid}", record),
        Route(api + "/records/{rid}/sessions", session_create, methods=["POST"]),
        Route(api + "/records/{rid}/outside-invitees", outside_view, methods=["POST"]),
        Route(api + "/sessions/invitation/preview", preview_view, methods=["POST"]),
        Route(api + "/sessions/{sid}/invitation/send", send_view, methods=["POST"]),
        Route(api + "/sessions/{sid}/invitation", state_view),
        Route(api + "/sessions/{sid}", session_get),
        Route(api + "/sessions/{sid}", session_put, methods=["PUT"]),
        Route(api + "/contactcompanies", companies),
    ])
    mine = ("session", "records", "sessions", "contactcompanies", "fields")

    class Outer:
        async def __call__(self, scope, receive, send):
            if scope["type"] == "http":
                path, query = scope["path"], scope.get("query_string", b"").decode()
                parts = path.strip("/").split("/")
                if path == "/reset":
                    await routes(scope, receive, send)
                    return
                if parts[0] in SLUGS and ("invitations=" in query or "sends=" in query):
                    await Starlette(routes=[Route("/{rest:path}", choice)])(scope, receive, send)
                    return
                api_call = len(parts) >= 3 and parts[0] in SLUGS and parts[1] == "api" and parts[2] in mine
                # The record list stays the grid copy's; one record is this copy's.
                if api_call and not (parts[2] == "records" and len(parts) == 3) and \
                        not (parts[2] == "records" and len(parts) >= 4 and parts[3] == "unread"):
                    await routes(scope, receive, send)
                    return
            await inner(scope, receive, send)

    return Outer()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--plain", action="store_true", help="UI standards switches off")
    parser.add_argument("--slow", type=float, default=0.0,
                        help="seconds the invitation preview takes to answer (the live system takes about 1)")
    args = parser.parse_args()
    SLOW["seconds"] = args.slow
    app = build(args.plain)
    import uvicorn

    base = f"http://localhost:{args.port}"
    print("Session invitations (#140, task 5), as Joe Mentor. Nothing is sent anywhere.")
    for slug, name in zip(SLUGS, ("Client Management", "Partner Management", "Funder Management")):
        print(f"  {base}/{slug}/record/E1?tab=sessions   {name}")
    print(f"  {base}/partnersessions/record/E1?tab=sessions&invitations=off   switched off (=on returns)")
    print(f"  {base}/partnersessions/record/E1?tab=sessions&sends=fail        every send fails (=ok returns)")
    print(f"  {base}/reset                                                    the sample sessions back")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
