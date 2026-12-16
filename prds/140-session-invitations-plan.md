# Session invitations: creation and management — plan (#140)

Last Updated: 12-15-26 13:41 · Revision 0.1 — change log at the end.

A session is a meeting a manager records in Client Management, Partner Management or Funder Management (a `CSession` record). The session's invitation is the Google Calendar event the application places on the manager's own Google Calendar, with the people invited to it.

## Where we stopped

- **Question last asked (12-15-26 13:21):** may a helper read Cleveland's production web process log, read-only, for the failure Doug saw? Doug answered "a" (yes). Ruling SI1.
- **Cause of issue 1, found 12-15-26 13:41:** Google refused the request that adds the invitees with "Rate Limit Exceeded"; the application did not try again (facts 15 to 17).
- **Open:** Doug's remaining issues (he called the first one "the first issue", so more are expected); every design question.
- **Decided:** SI2, an outside invitee is always a Contact, found by email or made from a form.
- **Decided:** SI3, the outside invitee belongs to that one session and gains no access, a chapter member included.
- **Decided:** SI4, the new contact form is the composer's short form.
- **Decided:** SI5, Google's own invitation with a message box, a pop-up before every send, the choice to notify on each change, an Invitation section on the session, and automatic retry.
- **Decided:** SI6, the standard message is a chapter-wide text in System Settings.
- **Decided:** SI7, an outside chapter member: warn, and the inviting member chooses whether the meeting is transcribed.
- **Decided:** SI8, the built-in standard message.
- **Next question (asked 12-16-26 00:01):** is the scope complete (the draft decisions and the left-out list put to Doug), or does Doug have further issues or changes?
- **Queued:** live tests owed (facts 38 and 39); the chosen design written out; the tasks.

## The problem, in Doug's words

Doug, 12-15-26 13:18: "I need a new design session - Improved session invitation management and creation".

**Issue 1.** Doug, 12-15-26: "The first issue is that i got the error "Session saved. The calendar event was created. the event was created but the attendee invitations could not be sent — edit and re-save the session to retry" when saving a session edit for https://cbm-client-intake-prod-a9li7.ondigitalocean.app/partnersessions/record/6a7d3bc16cc26bfac". The system is Cleveland's production; the application is Partner Management.

**The two major changes.** Doug, 12-15-26: "We want to make two major changes to the session creation/edit process. First - We need a way to add additional users to a session notification that are not listed as contacts for the partner/funder/client.  For example an outside vendor, or someone just attending this one meeting.  And we need a way to edit the email that is being sent to change the message if necessary."

- **Change 1:** invite a person who is not a contact of the record.
- **Change 2:** edit the message of the invitation that is sent.

## Facts

All read at `origin/main` v0.484.2 (commit d13e5114) on 12-15-26. "Verified" means the design session read the lines itself; "helper" means a read-only helper reported it with line references and the design session did not re-read it.

### How an invitation is made and changed

1. **Verified (`sessions/gcal.py:139-211`).** Saving a session reconciles one calendar event. Status *Cancelled* with an event deletes the event. A status other than *Scheduled* is skipped. *Scheduled* with no event creates one, unless the start is more than five minutes in the past. *Scheduled* with an event patches it.
2. **Verified (`sessions/gcal.py:64`, `:156`).** A save reaches the calendar only when it is "relevant": the session is new, or its name, start, end or status changed, or its attendees were sent with the save. Helper: the session form sends the attendee list on every edit (`sessions/frontend/app.js:9612`), so every edit from the form is relevant.
3. **Verified (`sessions/gcal.py:443-515`).** A new event is made in three steps: the event is created with no invitees and Google is told to send nothing; the event's id is stored on the session (`CSession.googleCalendarEventId`); then the invitees are added and Google is told to email them. If the second step fails the event is deleted. If the third step fails the event and its id stay, and the save's answer carries `inviteError`.
4. **Verified (`sessions/gcal.py:507-515`).** When the third step fails, Google's reason is written to the web process's log only ("attendee invitations failed for event …"). The screen gets fixed wording with no cause.
5. **Verified (`sessions/gcal.py:201-211`, `core/gcalendar.py:124-134`).** A patch sends the title, start, end and the whole invitee list, and tells Google to email everyone. A failure there is caught higher up and shown as "Session saved, but the Google Calendar invitation failed: …" with the reason.
6. **Verified (`sessions/gcal.py:342-380`).** The invitees are the session's attendees. A chapter member is invited at the chapter email address only; a member with none is skipped; the organizer is left out; a former contact of the record is left out; addresses are de-duplicated. No address is checked for being well formed.
7. **Helper.** An attendee's address is the Contact's primary email address only (`sessions/service.py:814`, `:1339-1349`); a contact's other current addresses (topic 136) are not consulted.
8. **Helper.** Nothing about the invitation is kept on the session other than the event's id and the meeting link: not who was invited, not whether Google accepted the list, not anyone's reply. The application never reads the event back from Google except to fetch a Google Meet link that was not ready, and to tint busy times in the date and time control.
9. **Helper.** A new, future, *Scheduled* session asks "Create & send invite" / "Save without invite" / "Keep editing". The choice "Save without invite" is not stored, so a later edit to that session creates the event.
10. **Helper.** No screen re-sends an invitation. No session repeats. The event is always on the primary calendar of the member who saves; a save by a different manager acts on that manager's calendar (inferred by the helper: the patch then fails).
11. **Helper.** A changed meeting link does not reach an existing event.
12. **Helper.** Partner Management and Funder Management run the same calendar code as Client Management; they differ only in which links name the manager and co-managers.
13. **Helper.** `OPEN-ITEMS.md` #20: patching, cancelling and the actual delivery of invitations have never been proven on a live system; only creation has.

### Issue 1

14. **Verified.** The message Doug saw is written only on the create path (fact 3). So the session had no calendar event before that save; the save created the event, stored its id, and failed to add the invitees. The event is on Doug's calendar with nobody invited.
15. **Helper, from Cleveland's production web log (read-only, ruling SI1).** The save was at 18:15:42 UTC on 12-15-26, session `eceb8ba4f8799a703`, on Doug's own calendar. Google created the event (HTTP 200), the application stored the event's id, and 1.04 seconds after the create the request that adds the invitees was refused: HTTP 403, `usageLimits` / `rateLimitExceeded`, "Rate Limit Exceeded". The refusal names no address and is not a refusal of permission or of an invitee.
16. **Helper, same log.** The application made one attempt and did not try again. Thirteen minutes later the same two requests for another member's session both succeeded. The log reached back only to 17:50 UTC (an application start), so how often this happens is not known: one failure in two invitations is too few to call a rate.
17. **Inferred, not checked.** Google documents `rateLimitExceeded` as a refusal to repeat after a short wait. Which of Google's limits was met (the member's calendar, the whole service account's project, or the limit on invitation email) cannot be told from the answer.

### Change 1: what exists to build on (helper, 12-15-26; not re-read by the design session)

18. **The attendee list on the form holds only the record's active contacts and its members** (`sessions/frontend/app.js:9441`), and the form sends the whole attendee list on every save (`:9603-9620`). An attendee outside that list is unlinked at the next edit (`sessions/service.py:1465`, `_sync_attendees`).
19. **The server accepts any Contact as an attendee**: no check against the record (`sessions/service.py:1913`, `:2306`).
20. **An attendee the member can read is invited**, whoever they are; only the record's former contacts are left out (`sessions/gcal.py:312`, `:342`).
21. **Three screens already find or make a Contact by email address**, and all three also link the Contact to the record: the email composer's new-contact row (`frontend/shared/compose.js:1220-1400`; first name, last name, phone, company), the Contacts tab's *New contact* (`sessions/frontend/app.js:5688-5725`; the full Contact form), and the Add a partner / Add a funder dialog (`sessions/service.py:3879`). No screen links a person to a session only.
22. **The lookup by email address exists**: `GET /contactlookup` → `comms/service.py:1477`, run as the member, matching every email entry of a contact, current or ended, then the primary address. It reports whether the person is a chapter member.
23. **Access.** The Mentor Role reads every Contact. The Partner Manager and Funder Manager roles read only their *own* Contacts (`partner-manager-own-access-crm-handoff.md:44`). Nothing puts a manager on a Contact that is only a session's attendee. Inferred: a partner or funder manager could not read such a Contact back, so the person would be missing from the session's attendee list and from the invitation.
24. **A chapter member from outside the record, added as an attendee, would be invited at the personal address** (inferred from `sessions/gcal.py:376-377`): the rule that members are invited at the chapter email address covers only the acting member, the record's manager and its co-managers (`sessions/service.py:1121`).
25. **A follow-up session does not copy the closed session's attendees**; it takes the record's active contacts and members (`sessions/service.py:1731-1741`).
26. **Other readers of attendees.** Transcript matching uses every attendee's address (`sessions/transcripts.py:521`). Analytics counts sessions per attending Contact (`analytics/records.py:487-542`). Mail is filed to a record by the record's contacts only (`comms/service.py:722`), so an outside attendee's mail would not be filed to the record (inferred).

### Facts the chosen design depends on (helper, 12-15-26; not re-read by the design session)

27. **The event belongs to whoever saved first, and nothing records who that was.** Every create, patch and cancel acts on the primary calendar of the member saving now (`sessions/gcal.py:161`, `:188`, `:196`, `:279-305`). `CSession` holds no organizer; `assignedUserId`, set to the creator on create (`sessions/service.py:1950-1955`), is the only stand-in, and the transcript job already uses it as the organizer (`sessions/transcripts.py:571-583`).
28. **A second member's edit fails or misleads.** A patch by a co-mentor or co-manager is sent to that member's calendar and shows "Session saved, but the Google Calendar invitation failed: Calendar PATCH … HTTP 404 …". A cancel by a second member is taken as success, because a missing event counts as deleted (`core/gcalendar.py:165-175`): the application clears the event's id and says the event was cancelled, while the organizer's event may still stand (the last part inferred). No test covers a second person editing.
29. **"Save without invite" is forgotten at once.** The choice is sent on the first save only and is stored nowhere (`sessions/service.py:2022-2023`). Any later save of that future *Scheduled* session, a change to its notes included, creates the event and emails the invitations with no question (`sessions/gcal.py:156`, `:180-192`).
30. **Being an attendee gives no access in the application.** Only the creator, the record's mentor and co-mentors or its managers are put on a session; Google Drive grants go to the same people; the home page's My Events lists the records a member manages. (Check (a) under SI3: met in the application's own code. The system of record's roles are not read here.)
31. **Transcripts.** The application switches on automatic transcription for a Google Meet it generated and changes no sharing setting (`core/gmeet.py:122-147`). The transcript text and its link are written to the session, readable by whoever can read the session. `prds/meet-transcript-integration.md:48-50` says participants get no automatic access; Google's own documentation is being checked (check (b) under SI3).
32. **The calendar client never retries** (`core/gcalendar.py:95-101`). The Gmail client retries 429 and 5xx up to four times (`core/gmail.py:86-102`); the Google Drive client also retries a 403 whose body says `rateLimitExceeded` (`core/gdrive.py:101`, `:129-135`). Neither is shared code.
33. **Fields.** The session's editable fields are `SESSION_FIELDS` in `sessions/config.py:422-469`. Fields the application manages are detected from the system of record's metadata on each read (`sessions/service.py:1314-1353`), so a feature stays dark until its field exists. `scripts/migrate_event_audience_schema.py` is the pattern for adding a field by script: a plan file, a dry run unless `--apply`, skip what exists, read back.
34. **A chapter-wide text in System Settings exists as a pattern:** `chapter_postal_address` (`core/config.py:58-62`, `core/settings_registry.py:1352`), and texts that take the chapter's name, `events_hero_tagline` (`core/config.py:1242-1248`). Email templates are used for email only.

### What Google documents (helper, 12-15-26, from Google's own pages; quotes not re-opened by the design session; no live test run)

35. **`rateLimitExceeded` is to be retried.** Google: such errors "can return either 403 or 429" and "should be responded to in the same way, by using exponential backoff" (developers.google.com/workspace/calendar/api/guides/errors). The quota page adds that limits "might be triggered at any time, such as if you attempt to write to a single calendar in quick succession", which is what the create-then-add-invitees sequence does one second apart (fact 15). This replaces fact 17's "inferred".
36. **Telling Google to send nothing is documented as risky.** For `sendUpdates=none` Google warns of "events not syncing to external calendars or events being lost altogether for some users". An invitee who does not use Google Calendar learns of an event only from the notification email. So "Save without notifying" (SI5) leaves such an invitee with nothing at all.
37. **There is no way through the interface the application uses to add a one-off note to an update.** The only text the application controls is the event's description, which "Can contain HTML" (tags not listed).
38. **Replies.** The values are accepted, declined, tentative and needs action. Google says a reply cannot be read for a guest who uses another calendar, such as Outlook. Whether a change of time resets replies, and whether a removed invitee is sent a cancellation, are not documented: each needs a live test.
39. **What a recipient's invitation email contains** (subject wording, the description in the body, the calendar file, the reply buttons) is not described on any official page found: it needs a live test before the pop-up's wording promises anything.
40. **A Google Meet transcript is attached to the calendar event, and "All invitees in the host's organization can open the attachment"** (support.google.com/meet/answer/12849897), up to 200 invitees. A recording is likewise opened to participants in the organizer's organization. No documented setting or field turns that sharing off; only generation can be switched on or off. Guests outside the organization are not addressed. **This contradicts `prds/meet-transcript-integration.md:48-50` ("participants get no automatic access") and touches SI3:** a chapter member invited to one session at the chapter email address could open that meeting's transcript in Google, outside the application. (Check (b) under SI3: the answer is yes, by Google's documentation; not tested live.)

## Faults visible so far (not yet discussed with Doug)

- The reason for a failed invitation is hidden from the member (fact 4).
- "Edit and re-save the session to retry" repeats the same failure when the cause is in the invitee list, and then shows a different message (facts 4 and 5).
- Nothing on the session afterwards shows that no one was invited (fact 8).
- A refusal Google means as "wait and repeat" is treated as final after one attempt (facts 15 to 17).
- A session saved without an invitation invites everyone at its next save, unasked (fact 29).
- A co-mentor or co-manager cannot change or cancel the invitation, and a cancel by one reports success (facts 27 and 28).

## Rulings

- **SI1 (12-15-26 13:41).** A helper may read Cleveland's production web process log, read-only, for the failure in issue 1. Doug: "a".

- **SI2 (12-15-26 14:27). A person who is not a contact of the record is always a Contact.** The options were: a guest kept on the session only; always a Contact; the member's choice per person. Doug: "B - The user should provide the first and last name in addition to the email.  The system will detect if a contact already exists, and if not it displays the form to enter contact info." So: the member gives first name, last name and email address; the application looks for a Contact that already exists; where there is none, the application shows a form for the contact's information and makes the Contact; the Contact is linked to the session as an attendee and invited. As asked, the option said the Contact is not made a contact of the partner, funder or client.

- **SI3 (12-15-26 14:34). An outside invitee belongs to that one session only, and being invited gives no access.** The options were: that session only; a contact of the record; that session, and offered again on the record's later sessions. Doug: "a - They do not have permission to view the engagement or the session notes even if they are a CBM user/mentor.  They are NOT a co-mentor unless specifically added as an additional chapter contact to the engagement." So: the person is an attendee of the one session; the session form shows them apart from the record's contacts; for another meeting the member gives the email address again. An invitation never lets the invitee open the record, the session or its notes, and that holds for a chapter member too. A chapter member becomes a co-mentor or co-manager only by being added as one on the record, never by being invited.
  - *Follows from SI3 and the ruling of 07-20-26, decided without a question:* a chapter member invited from outside the record is invited at the chapter email address, never the personal one (today's code would use the personal one, fact 24).
  - *To check before the design is fixed (not yet verified):* (a) that linking a member's Contact to a session as an attendee gives that member's sign-in no read of the session in the system of record; (b) whether Google shares a Google Meet transcript or recording with an invitee who is in the chapter's own Google Workspace, which would hand a member invitee the meeting's transcript outside the application; (c) the event's description names the record ("Partner: <name>"), which every invitee sees.

- **SI4 (12-15-26 14:40). The form for a new outside invitee is the email composer's short form.** The options were: the composer's short form (phone, optional; company, optional, picked or confirmed by name); nothing beyond the three values typed; the full Contact form. Doug: "a". No field in it is required beyond the first name, last name and email address already typed.

- **SI5 (12-15-26 22:32). The invitation stays Google's own, made visible and controllable.** Three options were put first: the member edits the text inside Google's invitation; the application sends its own email and Google sends none; both. Doug asked what the sender and each recipient would see, and what a change of date or time does, then said: "it appears as if option a is the most seemless, but the least flexible.  However, it is somewhat transparent because the user creating the session cannot see, or effect what is sent to the clients.  Is there a way to make this process more efficient and less opaque for the user?  Could we give the option to send an update email on every date/time change?  What is your suggestions?" Three additions to the first option were proposed, against the same option plus a separate "Email the invitees" button, and the plain message box alone. Doug: "a". So:
  1. **A message box.** The session carries a "Message to invitees", a standard text the member may change. It becomes the event's description, so Google's invitation email and the calendar entry both carry it.
  2. **A "Send invitation" pop-up before anything is sent.** It lists each person who will be invited, one per line, with the exact address used; anyone ticked who will not be invited, with the reason; the title, the date and time, the meeting link; and the message, editable there. Buttons: Send invitation, Save without inviting, Cancel. One line says that the layout around the message is Google's.
  3. **The same pop-up on every change,** as "Send update", when a saved session's date, time, invitees, title or message changes. It says what changed in plain words. Buttons: Send update, Save without notifying, Cancel. "Save without notifying" states its cost: the event still moves on the calendars of invitees who use Google Calendar, with no email, and other invitees keep the old time until told.
  4. **An "Invitation" section on the saved session:** when the invitation or last update was sent and by whom; each invitee with their answer read from Google when the session is opened (Accepted, Declined, Maybe, No answer); on a failure, the reason in words and a Send again button in place of "edit and re-save".
  5. **A refusal Google means as "wait and repeat" is retried automatically** for a few seconds before the member is told anything (issue 1).
  - *Left out by this ruling:* a separate email to the invitees written in the application's composer. It can be added later without changing the above.
  - *Costs Doug accepted:* a larger build; one more pop-up on each change; a short wait when a session opens while Google is read, failing quietly; new fields on the session in each chapter's system of record (inferred, to be confirmed); the subject line and layout stay Google's; the invitation is not filed in the record's Communications.

- **SI6 (12-15-26 23:57). The standard message is one text per chapter, edited in System Settings.** The options were: one text per chapter in System Settings, with placeholders the application fills; a fixed text built into the application; an email template. Doug: "a". An empty setting falls back to a built-in text, whose wording Doug is still to give.

- **SI7 (12-16-26 00:00). When a chapter member is invited to one session as an outsider, the member inviting is warned and decides about the transcript.** The options were: no automatic transcript for that meeting; warn, and let the member decide; accept it and say nothing. Doug: "b". So the "Send invitation" pop-up says that the named chapter member will be able to open the meeting's transcript in Google, and offers **Invite and transcribe** or **Invite without a transcript**. Cost Doug accepted: SI3 then rests, for the transcript, on the member's choice. To verify before building: that automatic transcription can be switched off on a Google Meet already created, for a member added after the first invitation.

- **SI8 (12-16-26 00:01). The built-in standard message** is the draft below; the words in square brackets are filled in by the application. The options were: this draft; Doug's own wording; today's two lines. Doug: "a". Cost accepted: the message no longer names the partner, funder or client.

  > [Member's name] of [chapter's name] has scheduled this meeting with you.
  >
  > Use the meeting link in this invitation to join.
  >
  > To change the time, or to add someone to the meeting, reply to [member's name] at [member's chapter email address].

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:41 | Claude (Claude Code) | First version: Doug's words, issue 1, the facts read from the code, ruling SI1. Design not started. |
