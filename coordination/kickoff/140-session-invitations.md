# Kickoff prompt — improved session invitation management and creation (design session)

Last Updated: 12-15-26 13:18 · Revision 0.1 — change log at the end.

Doug starts this design session by opening a new Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and typing: `Role: design session. Topic: 140-session-invitations. Read coordination/design-session.md, then coordination/kickoff/140-session-invitations.md, and begin.` The session reads everything below the line.

---

Role: design session. Topic: 140-session-invitations. Read coordination/design-session.md.

Operating mode: DETAIL.

## What this session is for

Doug wants the way a session's invitation is created and managed to be improved. A session is a meeting a manager records in Client, Partner or Funder Management; its invitation is the calendar event the application puts on the manager's own Google Calendar, with the people invited to it. This session gathers what he wants, analyses it and produces a plan. **It writes no application code and changes no live system.** Its one deliverable is a plan document, `prds/140-session-invitations-plan.md`, with Doug's rulings recorded word for word and, as its last section, "Tasks for the coordinator".

Work the way Doug works: one question per reply, each option with its benefit and its weakness, one recommendation with its cost, then stop. Use full terms, define any named thing before asking about it, and read the time from `date` for every reply. Never use a popup question widget.

The session that wrote this prompt is the coordinator. It assigns every version number and every `OPEN-ITEMS.md` number and merges to `main`. This session does not push, does not edit the root `CLAUDE.md`, `CHANGELOG.md`, `pyproject.toml`, `uv.lock`, `OPEN-ITEMS.md` or anything under `coordination/`, and works in the worktree `~/work/140-session-invitations-design` on the branch `design/140-session-invitations`, created from `origin/main` (never inside Dropbox). **The Dropbox checkout was behind `origin/main` when this was written** (at v0.482.0; `origin/main` was v0.484.2), so read code and plans from the worktree made from `origin/main`, not from the Dropbox folder.

## The problem, in Doug's words

Doug, 12-15-26 13:18: "I need a new design session - Improved session invitation management and creation". **He has not yet said what is wrong with invitations today, or what "management" should cover.** The coordinator did not ask, because design discussion belongs here. The first job of this session is to gather that: what he or a mentor was doing, on which screen, what happened, and what he expected instead. When Doug says "discuss" or "define", he means gather his requirements first.

## Facts established — verify any you build on

From the root `CLAUDE.md` ("Calendar, meetings and transcripts"), `sessions/CLAUDE.md` and the helpers' reports of 12-15-26, at `origin/main` v0.484.2. None was re-read in the code by the coordinator for this prompt; read `sessions/gcal.py`, `core/gcalendar.py`, `core/gmeet.py`, `sessions/service.py` and the session form in `sessions/frontend/app.js` before relying on any.

- **How an invitation is made today** (`GCAL_EVENTS`, a setting of the web process, live at Cleveland's production and the Association): saving a session whose status is *Scheduled* reconciles one event on the manager's own Google Calendar. Scheduled with no event creates one; a change patches it; *Cancelled* cancels it; *Completed* and *No Show* are skipped. A start more than five minutes in the past never creates a new event, though an existing event is still patched. It is best-effort: the save never fails because of the calendar, and the save's answer carries `calendar: {ok, …}`.
- **The video link:** a Google Meet conference is generated only when the session's video meeting link is blank. A mentor may instead set, in their profile, their own Zoom Personal Meeting room; session meetings never use a chapter's Zoom account (the chapter's Zoom account is for public webinars only).
- **Who is invited:** the session's attendees (`sessionAttendees`, a relationship read with `list_related`, never as a field), and co-mentors. **A chapter member is invited at their chapter email address only**, never at their Contact's personal address; this rule ended a fault in which a mentor was invited to their own meeting twice.
- **Since v0.480.0 (12-15-26), behind the setting `CONTACT_DETAILS`:** a former contact of the record is not invited, even where a session still lists them as an attendee (`sessions/gcal.py`), and is not offered as an attendee.
- **Since v0.482.0, behind the same setting:** a contact may hold several current email addresses; the composer lets a member pick one. Which address an invitation uses for such a contact is to be read in the code; the coordinator does not know.
- **A training sign-in with an invented address** gets a plain calendar note instead of an invitation (v0.356.5); its live check as Joe Mentor is still owed (open item 133 (2)).
- **A follow-up session** can be created from a completed session with a next date (`sessions.service._maybe_create_follow_up`), with the active contacts as attendees.
- **Transcripts** (Fathom first, Google Meet second) are matched to a session by its meeting link within a window of time, so a change to how links are made or reused touches transcripts.
- **The home page's My Events panel** and the *Join* button read the session's meeting link.
- **Partner and Funder Management never differ:** every capability is built for both, one code path.
- **Related topics in flight:** topic 136 (a contact's several addresses and the history of a record's contacts) is released behind its settings at the Association only; topic 139 and topic 137 concern grid filters and do not touch sessions' invitations.

## What to analyse, once Doug has said what he wants

- The whole life of an invitation as built: created, changed, re-sent, cancelled, who receives what from Google, and what the manager sees in the application at each point (the save's answer, any message, the session's row).
- What "management" can mean and which of it exists: seeing who was invited and who accepted, adding or removing an invitee after the fact, re-sending, changing the time, a session with no invitation, a recurring series.
- What "creation" can mean: the session form's fields and their order, choosing invitees, choosing the video link, the calendar's free and busy times (the shared date and time control can tint a clashing slot where the page can read the member's calendar).
- The limits Google sets (what the service account acting as the manager may read and write) and what must stay best-effort.

## The deliverable

`prds/140-session-invitations-plan.md`: the problem in Doug's words, the facts with how each was verified, the options considered, his rulings word for word, the chosen design, what is deliberately left out, and "Tasks for the coordinator" (each task: name, what it delivers, files touched, what it depends on, its switch if any, checks, and where it stops for Doug).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:18 | Claude (Claude Code) | First version, written by the coordinator when Doug opened the topic. |
