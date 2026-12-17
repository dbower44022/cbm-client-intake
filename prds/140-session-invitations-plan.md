# Session invitations: creation and management — plan (#140)

Last Updated: 12-17-26 14:37 · Revision 1.1 — change log at the end.

A session is a meeting a manager records in Client Management, Partner Management or Funder Management (a `CSession` record). The session's invitation is the Google Calendar event the application places on the manager's own Google Calendar, with the people invited to it.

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

## Faults found in today's behaviour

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
- **SI9 (12-16-26 00:02). The scope is complete, and the draft decisions and the left-out list stand.** Doug was shown the draft decisions (now in "The chosen design") and the left-out list (now in "Left out on purpose") and asked whether that was the whole of it. Doug: "a".

## Options considered

Each ruling above names the options put to Doug. Their benefits and weaknesses, in one line each:

- **What an outside invitee is (SI2).**
  - A guest kept on the session only: quick, and no one-meeting people in the system of record; but no history, and a new place on the session to hold guests.
  - Always a Contact (chosen): one kind of invitee everywhere, a known address is reused; but every one-meeting visitor is a permanent Contact.
  - The member's choice per person: fits both cases; but the most to build and inconsistent use.
- **Where the outside invitee belongs afterwards (SI3).**
  - That session only (chosen): the record's contact list stays its own people; but the person is given again for each meeting, their mail is not filed to the record, and an access rule is needed.
  - A contact of the record: the least to build; but it contradicts the request.
  - That session, and offered again: no retyping; but more to build and more reads when the form opens.
- **The form for a new person (SI4).**
  - The composer's short form (chosen): known to members, rules already built; but one more step.
  - Nothing more: fastest; but no phone or company.
  - The full Contact form: complete; but long, in the middle of scheduling.
- **What "the email" is (SI5).**
  - The text inside Google's invitation (chosen, with three additions): one email, reply buttons, the calendar entry and the message never disagree; but the subject and layout stay Google's and nothing is filed in Communications.
  - An email the application sends, Google silent: full control and filed; but no reply buttons, no calendar entry for people outside Google without more work, and a change of time needs a second email kept in step by hand.
  - Both: reliable and flexible; but two emails when the button is used.
  - Plain message box alone: least to build; but as opaque as today.
- **Where the standard message comes from (SI6).**
  - A chapter text in System Settings (chosen): each chapter's wording, no release; but one new setting.
  - Fixed in the application: least to build; but a release to change a word.
  - An email template: kept with other wording; but built for full emails, filled by the system of record on each use, and the most to build.
- **An outside chapter member and the transcript (SI7).**
  - No automatic transcript: SI3 holds unaided; but those meetings lose the transcript.
  - Warn, and the member decides (chosen): the transcript is kept where the invitee is trusted; but SI3 then rests on the member's choice.
  - Accept silently: nothing to build; but it breaks SI3 quietly.

## The chosen design

Everything below is behind one switch, `SESSION_INVITATIONS` (a proposal; the coordinator may rename it), off by default and read per request. With the switch off, or on a system of record that lacks the new fields, the application behaves as at v0.484.2, except for task 1's retry, which has its own setting. Client Management, Partner Management and Funder Management get the same behaviour from one code path.

### What the member sees

1. **The session form: who is invited.** The attendee list keeps the record's contacts and members as today. Below them is a heading, "Others invited", listing the session's outside invitees, each with a tick, and a button **Invite someone else**. The button opens a pop-up asking for first name, last name and email address, all three required.
   - The address matches a Contact: the pop-up shows that person's name, company and whether the person is a chapter member, as the email composer does, and **Add to this session** adds them. The typed name does not overwrite the Contact's.
   - The address matches nobody: the pop-up shows the email composer's short form (phone, optional; company, optional, picked from the known companies or confirmed by name under the existing rule that a company is never made silently) and **Create and add to this session**.
   - A chapter member added this way is marked "chapter member, not on this record" and will be invited at the chapter email address. A chapter member with no chapter email address cannot be invited; the pop-up says so.
   - Unticking an outside invitee removes them from this session only.
2. **The session form: the message.** A box, "Message to invitees", holds the chapter's standard message with its placeholders filled in. The member may change it for this session.
3. **The "Send invitation" pop-up.** Pressing Save on a future session whose status is *Scheduled* and which has no invitation opens it. It shows, in this order: whose calendar the invitation comes from; each person who will be invited, one per line, with the exact address; each person ticked who will not be invited, one per line, with the reason (no email address; a former contact; a chapter member with no chapter email address); the title, the date and time, the meeting link or "A Google Meet link will be made"; the message, editable; one line saying the layout around the message is Google's. Where an outside chapter member is among the invitees and the meeting will be transcribed, it warns, by name, that this person will be able to open the transcript in Google, and offers a choice: *Transcribe this meeting* or *Do not transcribe this meeting* (SI7). Buttons, left to right: **Send invitation** (the main action), **Save without inviting**, **Cancel** (returns to the form; nothing is saved).
4. **The "Send update" pop-up.** Pressing Save on a session that has an invitation, when its date, time, invitees, title or message changed, opens the same pop-up titled "Send update". It adds, at the top, what changed in plain words, one change per line ("Time: Wed, Dec 16, 2:00 PM, was Tue, Dec 15, 10:00 AM"; "Added: Pat Lee"; "Removed: Sam Jones"; "The message was changed"). Buttons: **Send update**, **Save without notifying**, **Cancel**. Under **Save without notifying** one line states the cost: the event still changes on the calendar of an invitee who uses Google Calendar, with no email, and an invitee who uses another calendar is told nothing and may lose the event. A save that changes none of those things (notes, a next step) opens no pop-up and makes no calendar request.
5. **The "Invitation" section on a saved session.** One of:
   - "Invitation sent Wed, Dec 16, 2:05 PM by Dana Mentor, from Dana Mentor's calendar", then each invitee, one per line, with the address and the answer read from Google when the session is opened: Accepted, Declined, Maybe, No answer yet, or "Not shown by this person's calendar" where Google cannot tell. The answers load after the session, never delay it, and say "The answers could not be read just now." when Google does not respond.
   - "No invitation was sent.", with **Send invitation**, which opens the pop-up of item 3.
   - "The invitation was not sent: " and the reason in words, with **Send again**. A passing limit reads "Google was busy and refused the request after several tries."; a refused address names the address.
   - "Saved without notifying on Wed, Dec 16: the invitees have not been told of the last change.", with **Send update**.
6. **Messages after a save** name the outcome in the same words as the section. "Edit and re-save the session to retry" is removed everywhere.
7. **A session cancelled** (status *Cancelled*) cancels the event and tells the invitees, as today, now acting on the organizer's calendar.

The pop-ups follow `UI-STANDARDS.md`: every button always live (UI-8), actions in pop-ups with Cancel rightmost and action buttons named by what they do (UI-10, UI-18), one main action (UI-20), lists one item per line (UI-16), every address on the saved session a compose link (UI-14), wording to UI-27.

### How it works

- **The organizer.** The session records the User who owns the calendar event (`calendarOrganizerId`). Create sets it to the member saving. Every later read, change or cancel is made as the organizer's mailbox, whoever is signed in. A session made before this design has no value; the application then uses `assignedUserId`, as the transcript job does (fact 27), and writes the field at the first change. An organizer who has left (no mailbox) gives a message in words naming the organizer; the event is not moved to another calendar.
- **The invitation's state** is kept on the session: `invitationStatus` (Sent, Not invited, Not sent, Not notified), `invitationSentAt`, `invitationSentBy` (the member's name), `invitationNote` (the failure in words), `invitationMessage`, `meetingTranscribed` (true or false; blank means today's rule). All are written by the application and none is built Read-only.
- **"Save without inviting" is remembered** as `invitationStatus = Not invited`. No later save creates an event for that session unless the member presses **Send invitation** (ends fact 29).
- **Attendees are compared, not assumed changed.** The server compares the attendees sent with those stored and treats the save as changing the invitation only when they differ (ends the cause of fact 29).
- **The message** is the event's description, sent as plain text with line breaks. The standard message is the setting `SESSION_INVITATION_MESSAGE` (System Settings, a text; empty means the built-in text of SI8). Placeholders: the member's name, the chapter's name, the member's chapter email address; the syntax follows the existing settings texts (`{{org}}`) and is the builder's choice for the other two.
- **Three ways to save** reach the server with the save: send (Google told to notify everyone), without notifying (the event is changed, Google told to notify no one), and without inviting (no event). The server never chooses to notify without one of these from the member, except a cancel, which notifies as today.
- **Retry.** `core/gcalendar.py` retries a 429, a 5xx and a 403 whose body says `rateLimitExceeded` or `userRateLimitExceeded`, up to four attempts with waits of half a second doubling each time, honouring `Retry-After`, bounded so a save waits at most about eight seconds (fact 35). A refusal after the last attempt is reported in words.
- **An outside invitee** is a Contact linked to the session by the existing attendee relationship and to nothing else. "Outside" is worked out, not stored: an attendee who is neither a contact of the record nor one of its members.
  - **Find or make:** one new endpoint. It looks the address up through `core/contact_details.find_person` under the organization-wide key (every email entry, then the primary address), reuses a match and never overwrites it, or creates the Contact as the member with the short form's values. It creates no lead and sets no Lead Source: a staff screen is not an outside source (ruling 48). The Contact's type is the builder's proposal from the system of record's own options, confirmed by the coordinator with Doug if none fits.
  - **Kept through saves:** the form lists the session's outside invitees, so a save no longer unlinks them (ends fact 18).
  - **Readable by partner and funder managers:** when an outside invitee is linked to a session, the session's manager and co-managers are merged into that Contact's assigned users under the organization-wide key, never removed (fact 23). Mentors read every Contact and need nothing.
  - **No access for the invitee** (SI3): nothing is stamped on the session or the record for an attendee, as today (fact 30). A test fixes it.
  - **Chapter members:** any attendee whose Contact belongs to a chapter member is invited at the chapter email address, on or off the record (ends fact 24).
  - **Follow-up sessions** do not carry outside invitees (SI3; already so, fact 25).
- **The transcript choice** (SI7). `meetingTranscribed = false` means the application does not switch automatic transcription on for a generated Google Meet, and switches it off when the choice is made after the meeting was created. Whether Google allows switching it off afterwards is to be verified in task 6; if it does not, the pop-up for a member added later says the meeting is already set to be transcribed and offers to invite or not.
- **Recorded actions.** Every send, update, save without notifying, save without inviting and added outside invitee is recorded through `core/action_log.py` at the router, with old and new values as `{"from", "to"}` where a field changed.

### To be settled by live test at the Association before the pop-ups' wording is final (task 3)

Google does not document these (facts 38 and 39): what the recipient's invitation email contains (subject, whether the message is in the body, the calendar file for a recipient outside Google, the reply buttons); whether a change of time resets replies; whether a removed invitee is sent a cancellation; whether an invitee outside the chapter's Google Workspace can open a transcript. The results are written into this plan's facts, and the pop-ups promise only what was seen.

### Results of the live tests at the Association, 12-17-26 (task 3)

Run 12-17-26 06:27 to 19:35 UTC by helpers in Doug's Chrome, as Mia Membertest (organizer; a real mailbox on the Association's mail domain), Joe Mentor, and Partner Manager, none an administrator, on the engagement Brightline Bakehouse and the partner Cuyahoga Small Business Alliance. Invitees: doug.bower@cbmentors.org and doug@dougbower.com, **both read in Gmail** (Doug, 12-17-26: no mailbox outside Google is available). Sequences A to D passed in both domains; the session fields store and read back as the mentor and partner manager roles.

1. **The invitation email** (Doug's screenshots): subject "Invitation: <title> @ <day, date, time> (<zone>) (<recipient address>)"; from the organizer's name and mailbox; the member's message is in the body with its line break kept (two paragraphs); Yes, No and Maybe buttons; an `invite.ics` attachment; a Google Meet link and dial-in. **Not seen:** what a recipient outside Google receives. The pop-ups promise nothing about it.
2. **A change of time resets replies:** an Accepted answer (from each address) read "No answer yet" after a second member moved the session.
3. **A removed invitee is sent a cancellation** (Doug read it in doug@dougbower.com).
4. **A second member's change and cancel go out as the organizer:** the organizer stayed Mia after Joe Mentor's and Partner Manager's changes; the emails came from Mia's calendar.
5. **Cancel clears the stored organizer and invitation status** (`sessions/gcal.py`, the cancel branch) and keeps who last sent and when. Built so; for Doug at task 5.
6. **Not run:** the stored note of a failed send (the outside-invitee path refuses a bad address before any send); transcript access for an outside invitee (task 6); what doug@dougbower.com saw after D1, a move without notifying.
7. **Found while preparing:** every training sign-in has a `bma.test` address, from which no calendar event is made, so a test of invitations needs a member with a real mailbox (Mia Membertest was made a mentor and co-manager for it, Doug's go 12-17-26). The Sponsor Manager Role's Assignment Permission is `no`, so a funder manager's outside invitee would be refused (task 4's check); Partner Manager Role passes.

## Left out on purpose

- A separate email to the invitees written in the application's composer (SI5). It can be added later.
- A session that repeats on a schedule.
- Choosing which of a contact's several current addresses is invited (topic 136). The primary address is used and shown in the pop-up.
- Remembering outside invitees for a record's later sessions (SI3).
- Filing the invitation, or an outside invitee's mail, in the record's Communications.
- Moving an event to another member's calendar when the organizer leaves.
- Any change to public webinars and events, which have their own invitations.
- Any change to what a cancelled session does, beyond acting on the organizer's calendar.
- Sharing the retry code between the calendar, Gmail and Google Drive clients; the calendar client gets its own.

## Tasks for the coordinator

Switch, setting and field names are proposals; the coordinator may rename them. "The Association" is the test system. A change to a chapter's system is by script, dry run first, with Doug's go in words for each. Tasks 1 and 2 may run side by side. Tasks 3 to 7 change the same files (`sessions/gcal.py`, `sessions/service.py`, `sessions/router.py`, `sessions/frontend/app.js`) and are built one after another, in order. The stopping points are: before task 2's change is applied; after task 3's live tests; after task 5; after task 7.

### 1. retry

- **Name** — retry (`feat/140-session-invitations-retry`).
- **What it delivers** — A member who saves a session when Google answers "Rate Limit Exceeded" no longer sees a failure: the application tries again for a few seconds and the invitation goes out. When it still fails, the message gives the reason in words and no longer says "edit and re-save the session to retry". This repairs Doug's first issue on every system at once.
- **Touches** — `core/gcalendar.py` (`_request`: the retry of the chosen design, "Retry"); `sessions/gcal.py` (only the wording of `inviteError`, which now carries the reason, and the log line); `sessions/frontend/app.js` (only the three strings that say "re-save"); `core/config.py`, `core/settings_registry.py` and `tests/fixtures/setup_payload_before_integrations.json` (one setting); `tests/test_gcalendar.py`, `tests/test_sessions_calendar.py`.
- **Depends on** — nothing.
- **Switch** — the setting `GCAL_RETRY_ATTEMPTS`, default 4, read per request; 1 restores today's single attempt.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: a 403 `rateLimitExceeded` then a 200 succeeds with no `inviteError`; four refusals give the reason in words; a 403 for another reason is not retried; a 404 is not retried; `Retry-After` is honoured; the total wait is bounded; `GCAL_RETRY_ATTEMPTS=1` makes one attempt. Live at the Association: save a new future session as a real mentor who is not an administrator and see "Session saved. The calendar invitations were sent."; the web log shows no `attendee invitations failed`.
- **Stop for Doug** — no stop. After release the coordinator tells Doug that session `eceb8ba4f8799a703` on Cleveland's production still has an event with nobody invited, and that opening it and pressing Save sends the invitations.

### 2. fields

- **Name** — fields (`feat/140-session-invitations-fields`).
- **What it delivers** — The Association's system of record holds the session's new fields. Nothing uses them yet.
- **Touches** — new `scripts/plans/session-invitations.json` (on `CSession`: `calendarOrganizerId` varchar 24; `invitationStatus` enum with Sent, Not invited, Not sent, Not notified and blank; `invitationSentAt` date-time; `invitationSentBy` varchar 150; `invitationNote` varchar 255; `invitationMessage` text; `meetingTranscribed` boolean stored so that "not set" can be told from false, the builder's choice of type); new `csession-invitation-fields-crm-handoff.md`, in Entity Manager terms; `data-model.md` (the new fields; the coordinator publishes its twin).
- **Depends on** — nothing. May run beside task 1.
- **Switch** — none: nothing reads the fields until task 3, which is feature-detected and switched.
- **Changes to a chapter's system** — the Association's system of record: the plan `scripts/plans/session-invitations.json` by `scripts/apply_plan.sh bma`, dry run then apply. No field Read-only (a Read-only field drops every write). Later, each by the same plan and each on Doug's go: Cleveland's production, Boston, Lakeside. crm-test is not changed.
- **Checks** — The applier's read-back from metadata: each field on `CSession`, named exactly as planned (a field on a custom record type takes no prefix), none Read-only, the enum's options as planned. As the organization-wide key, and as a real mentor and a real partner manager who are not administrators: write each field on a test session and read it back, to prove no role's field rule strips it.
- **Stop for Doug** — his go, in words, for the Association's change before it is applied. No review after.

### 3. engine

- **Name** — engine (`feat/140-session-invitations-engine`).
- **What it delivers** — With the switch on at the Association, a session remembers who owns its calendar event and what happened to its invitation; a co-mentor or co-manager can change the time and the invitees are told; a session saved without an invitation stays uninvited at later saves; a save that changes only the notes makes no calendar request; the invitation carries the member's message. The session form is unchanged in this task: the server takes the new choices, with today's behaviour as the default when the page sends none.
- **Touches** — `sessions/gcal.py` (the organizer; acting as the organizer; the three ways to save; the message as the description; the state fields; the read of replies); `sessions/service.py` (feature detection of the new fields in `get_session`; the attendee comparison; the save paths passing the member's choice; the follow-up session's invitation choice stored as the same state); `sessions/router.py` (the save accepts `invitation` and `invitationMessage`; new `POST …/sessions/invitation/preview`, `GET …/sessions/{id}/invitation`, `POST …/sessions/{id}/invitation/send`; `record_action` for each); `core/gcalendar.py` (reading attendees' replies; `send_updates` passed through on patch); `core/config.py`, `core/settings_registry.py`, `tests/fixtures/setup_payload_before_integrations.json` (`SESSION_INVITATIONS`, `SESSION_INVITATION_MESSAGE`); `sessions/CLAUDE.md`; `tests/test_sessions_calendar.py`, new `tests/test_session_invitations.py`.
- **Depends on** — 1 (the same lines of `core/gcalendar.py` and `sessions/gcal.py`) and 2 (for the live check).
- **Switch** — `SESSION_INVITATIONS`, off by default, read per request. Off, or the fields absent: v0.484.2's behaviour exactly, which a test fixes.
- **Changes to a chapter's system** — none beyond task 2.
- **Checks** — Tests: the organizer is stored on create; a second member's change is sent as the organizer's mailbox; a second member's cancel deletes the organizer's event; a session with no stored organizer falls back to `assignedUserId` and then stores it; "without inviting" stores Not invited and a later notes-only save creates no event; unchanged attendees make no calendar request; "without notifying" patches with `none` and stores Not notified; a failed send stores Not sent with the reason in words; the preview lists invited and not-invited people with reasons and the changes in words; the standard message fills its placeholders and an empty setting gives SI8's text; replies map to the four words and a calendar failure returns none without an error; switch off equals today. Live at the Association, as a real mentor and a real partner manager who are not administrators, driving the endpoints: the four sequences above. **The live tests owed** (the chosen design, "To be settled by live test"), with one invitee on Google Calendar and one on another mail system, the results written into this plan's facts.
- **Stop for Doug** — he reads the live tests' results (what a recipient's email actually contains) before the pop-ups are built, and corrects the pop-ups' wording if Google's behaviour differs from what he was told.

### 4. outside-invitees

- **Name** — outside-invitees (`feat/140-session-invitations-outside-invitees`).
- **What it delivers** — On the server, a session can hold an invitee who is not a contact of the record: found by email address or made from the short form, invited, kept through later saves, readable by the session's partner or funder managers, and given no access. A chapter member is invited at the chapter email address whether on the record or not.
- **Touches** — `sessions/details.py` or a new `sessions/outside_invitees.py` (find or make; the builder's choice, not both); `sessions/service.py` (`attendeeDetails` marks each attendee as contact of the record, member of the record, or outside, and as chapter member or not; `_sync_attendees` keeps what the save lists; `cbm_member_email_map` widened to every attendee who is a chapter member); `sessions/manager_access.py` (the managers merged onto an outside invitee's Contact); `sessions/gcal.py` (`_attendee_emails` only as far as the widened map requires); `sessions/router.py` (new `POST …/records/{id}/outside-invitees`; `record_action`); `sessions/CLAUDE.md`; `tests/test_session_invitations.py`, `tests/test_record_contacts.py`.
- **Depends on** — 3.
- **Switch** — `SESSION_INVITATIONS`. Off: the endpoint answers 404 and attendees behave as today. The chapter-address rule for members off the record applies with the switch off as well, because it is the ruling of 07-20-26 correctly applied; the coordinator may hold it behind the switch if Doug prefers.
- **Changes to a chapter's system** — none by script. Contacts are created by members through the application, as the composer already does. **Roles to confirm, read-only, before the live check:** that the Partner Manager and Funder Manager roles may create a Contact with no company, and that their Assignment Permission allows it (the root `CLAUDE.md` gotcha on unassigned records); a role change, if one is needed, is a separate change with its own handoff and Doug's go.
- **Checks** — Tests: a known address is reused and not overwritten, matched on any email entry; an unknown address creates one Contact with the short form's values, no lead and no Lead Source; a second call with the same address creates nothing; the Contact is linked to the session and not to the record; the managers are merged onto it and nobody is removed; no stamp is written on the session or record for the invitee; an outside chapter member is invited at the chapter address and one with none is reported, not invited; a save listing the outside invitee keeps them and one omitting them unlinks them; a follow-up session does not carry them; partner and funder domains give identical results. Live at the Association, as a real partner manager who is not an administrator: add a person with a new address, read the session back and see them among the attendees with their address; sign in as that person's chapter sign-in where the person is a chapter member and confirm the record and the session cannot be opened.
- **Stop for Doug** — no stop.

### 5. pop-ups

- **Name** — pop-ups (`feat/140-session-invitations-pop-ups`).
- **What it delivers** — Everything in "What the member sees", items 1 to 6, except the transcript warning: the "Others invited" list and **Invite someone else**; the "Message to invitees" box; the "Send invitation" and "Send update" pop-ups in place of today's "Create & send invite" dialog; the "Invitation" section with replies, **Send invitation**, **Send again** and **Send update**; the new messages after a save.
- **Touches** — `sessions/frontend/app.js`, `sessions/frontend/index.html`, the sessions stylesheet under `sessions/frontend/`; `frontend/shared/compose.js` only if the short form must be exported for reuse, with no change to the composer's own behaviour; `tests/test_session_invitations.py` (page-script tests under node, as the grid tests do); `tests/test_ui_popups.py` if it lists pop-ups. The helper reads `UI-STANDARDS.md` first.
- **Depends on** — 3 and 4.
- **Switch** — `SESSION_INVITATIONS`, reported to the page with the session's detail. Off: today's dialog and form, which a test fixes.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: the pop-up opens on a new future *Scheduled* session and on a change of date, time, invitees, title or message, and not on a notes-only save; its lists are one person per line with the address; **Cancel** saves nothing; each button sends the matching choice; no button is ever disabled, and a press that cannot act says why; the section shows each of its four states; the three required fields of **Invite someone else** are checked on the press; a match shows name, company and member status; switch off shows today's dialog. A local copy for Doug with canned answers, covering every state of the pop-ups and the section in all three applications.
- **Stop for Doug** — he reviews the local copy, then the same on the Association as a real mentor and a real partner manager, sending himself invitations at an address on Google Calendar and one elsewhere. Task 6 starts on his go.

### 6. transcript-choice

- **Name** — transcript-choice (`feat/140-session-invitations-transcript-choice`).
- **What it delivers** — When a chapter member who is not on the record is among the invitees and the meeting would be transcribed, the pop-up warns by name and the member chooses *Transcribe this meeting* or *Do not transcribe this meeting*; the choice is kept on the session and followed.
- **Touches** — `core/gmeet.py` (switching automatic transcription off; first verified against Google's interface on the Association, and if Google refuses, the fallback wording in "How it works"); `sessions/gcal.py` (`_enable_transcription` follows `meetingTranscribed`); `sessions/service.py` (the preview's warning); `sessions/frontend/app.js` (the warning and the choice in the pop-up); `prds/meet-transcript-integration.md` (lines 48 to 50 corrected: Google opens the transcript to invitees in the host's organization, fact 40); `tests/test_gmeet.py`, `tests/test_session_invitations.py`.
- **Depends on** — 5.
- **Switch** — `SESSION_INVITATIONS`. Off: every generated Google Meet is transcribed as today.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: the warning appears only for a chapter member who is not on the record and only when the meeting would be transcribed; each choice is stored; "do not transcribe" skips the switch-on at create and requests the switch-off after; a co-mentor draws no warning. Live at the Association: invite an outside chapter member with "do not transcribe", hold a short meeting, and confirm no transcript is attached to the event; repeat with "transcribe" and confirm the invitee can open it, which proves fact 40 live.
- **Stop for Doug** — no stop.

### 7. guides

- **Name** — guides (`feat/140-session-invitations-guides`).
- **What it delivers** — The staff guides and the training course that cover recording a session describe the new pop-ups, outside invitees and the Invitation section; System Settings' guide names the two new settings; the release is ready to switch on beyond the Association.
- **Touches** — the guide or guides that cover recording a session and its calendar invitation (found through `DOCUMENTATION-INDEX.md`; `GCAL-GOOGLE-SETUP.md` among them); `SYSTEM-SETTINGS-SETUP.md`; the matching course under `training/`; `sessions/CLAUDE.md` (the rules other packages rely on, final). No application code.
- **Depends on** — 6.
- **Switch** — none: documents.
- **Changes to a chapter's system** — none in this task. Switching on at Cleveland's production, Boston and Lakeside needs task 2's plan applied to each system of record first, each on Doug's go, then the switch.
- **Checks** — `scripts/publish_docs.py` reports no drift for any published twin touched; every screen name and button in the guides matches the built pages.
- **Stop for Doug** — he reviews the guides and decides when the switch goes on at Cleveland's production. `OPEN-ITEMS.md` #20 (patching, cancelling and delivery never proven live) is closed by the live checks of tasks 3 and 5, which the coordinator records.

### How each ruling is carried

SI1: done in the design session. SI2: tasks 4 and 5. SI3: task 4 (no access, one session only, the chapter address) and task 5 (the separate heading). SI4: tasks 4 and 5. SI5: task 1 (retry), task 3 (the message, the three ways to save, the state), task 5 (the pop-ups and the section). SI6: task 3. SI7: task 6. SI8: task 3. SI9: the whole list, and "Left out on purpose".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:41 | Claude (Claude Code) | First version: Doug's words, issue 1, the facts read from the code, ruling SI1. Design not started. |
| 1.0 | 12-16-26 00:02 | Claude (Claude Code) | The finished plan: rulings SI1 to SI9, the options considered, the chosen design, what is left out, and seven tasks for the coordinator. "Where we stopped" removed. For Doug's review. |
| 1.1 | 12-17-26 14:37 | Claude (Claude Code) | Results of task 3's live tests at the Association, 12-17-26. |
