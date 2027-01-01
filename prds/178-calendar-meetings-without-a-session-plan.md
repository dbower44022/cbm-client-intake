# Calendar meetings without a session — plan (#178)

Last Updated: 12-31-26 13:08 · Revision 1.0 — change log at the end.

## The problem, in Doug's words

"New topic: remind mentors of calendar meetings that have no session." (12-29-26)

A Cleveland mentor typed a client meeting straight into Google Calendar and expected it in My Events. My Events reads the system of record's sessions only, so the meeting never showed. It is also missing from the client's Sessions tab and from Analytics.

## The facts

Read in the code on 12-29-26 and 12-31-26, at commit 8dc9e4ad.

1. Verified: `core/gcalendar.py`, `CalendarClient.list_events`, reads a member's own primary calendar, acting as that member, with recurring meetings expanded. Its only caller is the time picker's busy shading (`sessions/gcal.py`).
2. Verified: `list_events` asks Google for the id, status, title, times and the member's own reply. It does not ask for guests' addresses, the description or the place.
3. Verified: the permission already granted (`calendar.events`) is the one `list_events` uses. Inferred, not checked: guests' addresses need no further permission.
4. Verified: the exchange is one-way, application to Google. A session's event id is kept in `CSession.googleCalendarEventId`, so an event the application made can be told from a hand-made one.
5. Verified: a new session with a start more than five minutes past never makes a calendar event.
6. Verified: the home page's Reminders are `portal/needs.py`, read by `portal.router.home_needs`; each kind is read as the member and fails on its own.
7. Verified: the email sync matches a message to a record by its contacts' addresses (`comms/crm.py`, `MailboxScope.records_for`), every address of a contact included.
8. Verified: a session that already holds an event id changes that event and never makes a second one (`sessions/gcal.py`, `_sync` and `_reconcile`). A change writes the title, the times and the whole guest list, so it replaces what the mentor typed.
9. Verified: a Scheduled, future session with no event id makes a new event and invites the ticked attendees. Saved from a hand-made meeting with nothing else done, it would give the client a second invitation. A past or Completed session makes none.
10. Inferred, not checked: an entry another person organizes (the client sent the invitation) cannot be changed for everybody from the mentor's calendar.
11. Verified: Reminder types, their on or off and their days are declared in `portal/reminder_rules.py` (`TYPES`) and changed on System Settings' Reminders tab, with `HOME_REMINDER_RULES` on. Dismissals are kept per member by `portal/reminder_store.py`; `portal/router.py` accepts only the kinds named in `_OWN_REMINDERS`.
12. Verified: a member's own choices are kept in `user_preference` through `/api/portal/preferences/{key}`, and a key must be named in `PREFERENCE_KEYS`. My settings is dark behind `MEMBER_SETTINGS`.
13. Verified: a new session's form ticks every contact of the record and fills in the member's preferred meeting link (`sessions/frontend/app.js`, `openEditor`).
14. Verified: `invitation_preview` asks Google nothing. It lists only differences between the form and the saved session, so today it cannot say that a guest typed into Google Calendar would be dropped.
15. Read in the coordination files, not checked live: `HOME_V2` and `MEMBER_SETTINGS` are on at Cleveland's production by System Settings (`HANDOVER.md`), as is `SESSION_INVITATIONS` (`QUEUE.md`); the client reminders are on there (`OPEN-ITEMS.md` #164).
16. Inferred, not checked: a guest's copy of a calendar entry carries the same event id as the organizer's, so an entry tied by one mentor reads as tied for a co-mentor.
17. Read in `coordination/tester.md`: Tess Tester is the Association's test member with a real chapter mailbox and calendar. Invented training addresses have no Google account (`sessions/gcal.py`), so other training members will see no calendar rows.

## The rulings

- **CW1 (Doug, 12-31-26): "read it, tell the mentor, and let them switch it off".** Option B of three. The application reads the mentor's Google Calendar for client meetings. The reminder says that it came from their Google Calendar. My settings has a switch, on at first. As put to Doug with the question: only the mentor sees the reminder, and entries that match no client are neither stored nor shown to anyone.
  - Not chosen: A, read with no notice (nothing to build, but it costs trust); C, ask first (most respectful of privacy, but reaches few of the mentors who need it).
  - Its cost: one more setting to build and explain, and reading starts before the mentor has agreed.
- **CW2 (Doug, 12-31-26): "b".** Option B of three. A meeting matches a client when a guest's email address belongs to a contact of one of that mentor's own clients, or, with no such guest, when the entry's title holds the client company's name or a contact's first and last name. A match by title alone is worded as a question ("Was 'Rivera Bakery' on January 5 a meeting with this client?"), and a wrong one can be dismissed for good.
  - Not chosen: A, invited guests only (almost never wrong, but misses an entry with only a title); C, a first name alone as well (catches the most, with many wrong matches).
  - Its cost: a few reminders will be wrong, and "Call Ana" is still missed.
- **CW3 (Doug, 12-31-26): "a".** Option A of three. The hand-made entry is kept and the session is tied to it. The save changes nothing on the calendar and sends nobody anything. A later move or cancel in the application moves or cancels that same entry and tells the guests. The session form says so before a later change replaces the title and guest list the mentor typed.
  - Not chosen: B, replace the entry (every session looks the same, but the client gets a cancellation and a new invitation for an unchanged meeting); C, no tie (simplest, but every later change is made twice).
  - Its cost: the most to build. An entry somebody else organizes probably cannot be moved for them (fact 10), and the plan must say what happens then.
- **CW4 (Doug, 12-31-26): "c".** Option C of three. The reminder covers coming meetings only, for the next 14 days. The number of days is set on System Settings' Reminders tab, as other reminders' days are. As put to Doug with the question: a meeting gets one reminder, and a repeating meeting shows one reminder at a time.
  - Not chosen: A, past meetings only, for 30 days (leaves the original complaint); B, both (covers most, with a month of old meetings on the first day).
  - Its cost: a meeting typed at the last minute, or whose reminder is ignored, is never recorded.
- **CW5 (Doug, 12-31-26): "b".** Option B of two. Meetings with clients, partners and funders are all covered, by one code path.
  - Not chosen: A, clients only (smaller, but it leaves partner and funder managers with the same gap and the work is reopened later).
  - Its cost: more wrong matches by title, because partners and funders are often well-known organizations.

## The chosen design

The points below follow from the rulings. Those marked **(drafted)** were decided by the design session and were not put to Doug one by one. `UI-STANDARDS.md` 0.59 was read for every point about a screen.

### Which calendar entries count

- The member's own primary calendar only, read as that member, from now to 14 days ahead (CW4). The days are the new type's number on the Reminders tab.
- Left out **(drafted)**: a cancelled entry, an all-day entry, an entry marked free, and one the member declined.
- Left out: an entry already tied to a session, that is, whose event id is any session's `googleCalendarEventId`. This is read under the organization-wide key, because a co-mentor's session may be hidden from the member; only the ids come back.
- Left out **(drafted)**: an entry that overlaps a Scheduled session already on the matched record. The meeting is recorded; a second session would be a duplicate.

### How an entry is matched (CW2, CW5)

- Only against the records the member manages or co-manages, with the statuses the email sync uses (`comms_engagement_statuses_list`, `comms_partner_excluded_statuses_list`, every funder).
- **By guest:** a guest's address equals an address of a current contact of the record (`core.contact_details.is_current`). Addresses in the chapter's own domains never match.
- **By title,** only when no guest matched: the title holds, as whole words and without regard to capitals, accents or punctuation, the company's name (without an ending such as Inc or LLC) or a contact's first and last name side by side. **(drafted)** A company name shorter than four letters never matches.
- **(drafted)** One entry gives one row. When it matches several records, a guest match comes before a title match, then client, partner, funder, then name order.

### The Reminder

- A new type, **Calendar**, its coloured word "Calendar" in navy, ranked after Question and before New **(drafted)**, soonest meeting first.
- Matched by guest: "In your Google Calendar for Tue, Jan 12, 10:00 AM, with no session."
- Matched by title: "Is 'Rivera Bakery' in your Google Calendar, Tue, Jan 12, 10:00 AM, a meeting with this client?" (or partner, or funder).
- The time is said in the entry's own time zone, as Google returns it.
- Pressing the row opens the record's Sessions tab with a new session form filled in from the entry.
- The × dismisses the row for good (UI-19). **(drafted)** Its key is made from the entry's series, so dismissing a weekly meeting dismisses every week of it. A repeating meeting shows its next untied date only.
- The row goes when the session is saved, the entry is removed, or the meeting starts (CW4).

### Privacy (CW1)

- My settings gains a **Google Calendar** section with one switch: "Remind me of meetings in my Google Calendar that have no session." On at first. Preference key `calendar.reminders`; `{"on": false}` is off, absent means on.
- Off, or a preference that cannot be read: the calendar is not opened at all **(drafted)**.
- Nothing about an entry that matches no client, partner or funder is stored or logged; it is dropped at once. Log lines carry counts only. Matched rows are kept in the web process's memory for at most ten minutes, so the home page does not ask Google at each load **(drafted)**. A dismissal stores the key alone, never the title. An entry's title is stored only when the member saves it as a session.
- No administrator's screen shows another member's rows.

### The home page is not slowed (drafted)

The rows have their own read, `GET /api/portal/home/needs/calendar`. The Reminders panel draws without waiting for it and puts the rows in their place when they come. Contacts are read only when at least one entry is still unaccounted for. A failure leaves the rows out and is named in the panel as other unread kinds are.

### Saving a session from an entry (CW3)

- The form is filled with the entry's title, date, time and length. Its meeting link is the entry's own, or blank; the member's preferred link is not filled in, since the guests were never given it.
- Ticked: the member, and the guests who are contacts of the record; for a title match, the contact whose name matched, or nobody **(drafted)**.
- One line of help under the title field (UI-28) says: "This session uses the entry already in your Google Calendar. Saving it sends nothing."
- The save carries the entry's id. The server reads the entry again as the member, refuses one that is gone or already tied, creates the session with the id and the organizer in place, and makes no write to Google. `invitationStatus` stays blank, which is how a tied, never updated entry is known later. No new field is needed.
- **If the entry cannot be read again at the save,** nothing is saved and a pop-up says why, with **Save an ordinary session** and **Cancel** **(drafted)**. Nothing typed is lost.

### A later change (CW3)

- The Send update pop-up, for a session with an event and a blank `invitationStatus`, first reads the entry and adds what the update will replace: "Title in Google Calendar: 'Rivera Bakery' becomes …" and "Guest removed: …" for each guest who is not ticked. After the first update the session behaves as any other.
- **An entry somebody else organizes** **(drafted)**: the application sends Google no change and no cancel. The session is saved and a pop-up says "This meeting is on Ana Rivera's calendar. Ask them to move it there." (or "to cancel it there"). On a cancel the id stays on the session, so the entry does not raise a new Reminder. This follows the stored state, not the switch, so it still holds if the feature is switched off.

### Where it is on

One new switch, `CALENDAR_REMINDERS`, off by default, read per request. It does nothing unless `GCAL_EVENTS`, `HOME_V2`, `HOME_REMINDER_RULES`, `MEMBER_SETTINGS` and `SESSION_INVITATIONS` (with its seven fields) are on: the opt-out, the days and the tie need them. System Settings names whichever is missing.

## Deliberately left out

- Meetings already held (CW4).
- A first name alone in a title (CW2).
- A notice by email. The Reminder is on the home page only.
- A new session typed by hand, without pressing the Reminder, for a time that already has a matching entry: it makes a second entry, as today.
- Copying the entry's description or its later changes into the session. A meeting moved in Google Calendar does not move the session.
- Calendars other than the member's primary one.

## Tasks for the coordinator

The four tasks run one after another; no two run side by side.

**1. Tie a session to an existing calendar entry**

- **Name:** `tie-engine`
- **What it delivers:** the server can describe one entry of the member's own calendar for the session form, save a session tied to it with nothing sent, and later change or cancel it correctly, an entry organized by somebody else included. Nothing is visible yet.
- **Touches:** `core/gcalendar.py` (a new read, `list_meetings`, with guests' addresses, organizer, place, link and series id; `list_events` stays as it is, so the time picker learns nothing new), `sessions/gcal.py`, `sessions/service.py`, `sessions/router.py`, `core/config.py` and the `setup/` settings list (the switch, with its row in the setup test fixture), `sessions/CLAUDE.md`.
- **Depends on:** nothing.
- **Switch:** `CALENDAR_REMINDERS`, off by default. Off: the new endpoint answers 404 and a save ignores an entry id. The rule for an entry somebody else organizes follows the stored state and stays.
- **Changes to a chapter's system:** none.
- **Checks:** tests that a tied save makes no write to Google; that an entry already tied, cancelled or not on the member's own calendar is refused; that the mailbox comes from the sign-in and never from the request; that a later change patches the same id; that an entry organized by another person is never patched or deleted; that a cancel then keeps the id; that a session not tied behaves exactly as before. Live, read-only first: facts 3, 10 and 16 on Tess Tester's calendar.
- **Stop for Doug:** no stop.

**2. The session form opened from an entry, and the warning before a change**

- **Name:** `session-form`
- **What it delivers:** the address `/<application>/record/<id>?tab=sessions&fromCalendar=<entry id>` opens a new session filled in from the entry, says that saving sends nothing, and saves it tied. The Send update pop-up says which typed title and guests an update will replace.
- **Touches:** `sessions/frontend/app.js` (and its stylesheet only if needed), `sessions/gcal.py` (`invitation_preview`), `sessions/CLAUDE.md`.
- **Depends on:** 1.
- **Switch:** `CALENDAR_REMINDERS`. Off: the address opens the Sessions tab as today.
- **Changes to a chapter's system:** none.
- **Checks:** tests of the preview's words, and that a session with a sent invitation gets none of them; the three applications alike; an unreadable entry offers an ordinary session. Read `UI-STANDARDS.md` first; no button is ever greyed out.
- **Stop for Doug:** yes, on a local copy with invented entries: the filled form, the sentence on it and the pop-ups' words, for a client and a partner.

**3. The Calendar Reminder and its switch in My settings**

- **Name:** `reminder`
- **What it delivers:** a member with a client, partner or funder meeting in the next 14 days and no session sees it under Reminders, can open it, dismiss it, or stop the reading in My settings. An administrator can switch the type off and set its days.
- **Touches:** a new `portal/calendar_meetings.py` (the matching rules as plain functions, and the read), `portal/needs.py`, `portal/reminder_rules.py`, `portal/router.py` (the read, `_OWN_REMINDERS`, `PREFERENCE_KEYS`), `portal/frontend/home.js`, `mysettings/router.py`, `mysettings/frontend/`, `portal/CLAUDE.md`, `mysettings/CLAUDE.md`.
- **Depends on:** 1 and 2, so that the row never opens a form that would send a second invitation.
- **Switch:** `CALENDAR_REMINDERS`. Off: no calendar is read, no type on the Reminders tab, no section in My settings.
- **Changes to a chapter's system:** none.
- **Checks:** tests of every rule under "Which calendar entries count" and "How an entry is matched"; that the preference off, or unreadable, makes no request to Google; that nothing about an entry reaches the log; that a dismissed series stays dismissed; that Reminders draw before this read answers. Live on the Association's system as Tess Tester, whose calendar is a real one: an entry with a client guest, one with only the company's name, a repeating one, one that matches nothing, a save with no email sent, a later move that reaches the guest, and My settings off.
- **Stop for Doug:** yes, on the Association's system: the row's words and the section in My settings.

**4. The guides, then Cleveland's switch**

- **Name:** `guides`
- **What it delivers:** members read what is looked at, what is not kept, and how to stop it; administrators read what must be on.
- **Touches:** `my-settings.md`, `GCAL-GOOGLE-SETUP.md`, `SYSTEM-SETTINGS-SETUP.md`, and the Reminders guide of #164 task 6.
- **Depends on:** 3.
- **Switch:** none for the documents. Switched off again by `CALENDAR_REMINDERS` off at System Settings; sessions already tied stay tied.
- **Changes to a chapter's system:** one, after the guides are read: `CALENDAR_REMINDERS` on at Cleveland's production, in System Settings, on Doug's go in words. No plan file.
- **Checks:** every sentence quoted from a screen matches the built screen; the five settings the feature needs are read on Cleveland's production before the switch.
- **Stop for Doug:** yes: he reads the My settings and Reminders passages before Cleveland's switch, since that is part of how mentors are told (CW1).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-31-26 13:08 | Claude (Claude Code, design session) | Ruling CW5; facts 11 to 17; the design, what is left out, and the tasks. Finished. |
| 0.4 | 12-31-26 13:05 | Claude (Claude Code, design session) | Ruling CW4. |
| 0.3 | 12-31-26 13:04 | Claude (Claude Code, design session) | Ruling CW3. |
| 0.2 | 12-31-26 13:01 | Claude (Claude Code, design session) | Ruling CW2; facts 7 to 10. |
| 0.1 | 12-31-26 12:59 | Claude (Claude Code, design session) | First version: the problem, the facts and ruling CW1. |
