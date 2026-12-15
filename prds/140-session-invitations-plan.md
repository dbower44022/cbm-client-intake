# Session invitations: creation and management — plan (#140)

Last Updated: 12-15-26 13:41 · Revision 0.1 — change log at the end.

A session is a meeting a manager records in Client Management, Partner Management or Funder Management (a `CSession` record). The session's invitation is the Google Calendar event the application places on the manager's own Google Calendar, with the people invited to it.

## Where we stopped

- **Question last asked (12-15-26 13:21):** may a helper read Cleveland's production web process log, read-only, for the failure Doug saw? Doug answered "a" (yes). Ruling SI1.
- **Decided:** SI1 only.
- **Open:** the cause of the failure in issue 1 (a helper is reading the log); Doug's remaining issues (he called the first one "the first issue", so more are expected); every design question.
- **Next question:** after the log is read, report the cause, then ask Doug for his next issue.

## The problem, in Doug's words

Doug, 12-15-26 13:18: "I need a new design session - Improved session invitation management and creation".

**Issue 1.** Doug, 12-15-26: "The first issue is that i got the error "Session saved. The calendar event was created. the event was created but the attendee invitations could not be sent — edit and re-save the session to retry" when saving a session edit for https://cbm-client-intake-prod-a9li7.ondigitalocean.app/partnersessions/record/6a7d3bc16cc26bfac". The system is Cleveland's production; the application is Partner Management.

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
15. **Not known yet.** Why Google refused. A helper is reading production's web log (ruling SI1).

## Faults visible so far (not yet discussed with Doug)

- The reason for a failed invitation is hidden from the member (fact 4).
- "Edit and re-save the session to retry" repeats the same failure when the cause is in the invitee list, and then shows a different message (facts 4 and 5).
- Nothing on the session afterwards shows that no one was invited (fact 8).

## Rulings

- **SI1 (12-15-26 13:41).** A helper may read Cleveland's production web process log, read-only, for the failure in issue 1. Doug: "a".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:41 | Claude (Claude Code) | First version: Doug's words, issue 1, the facts read from the code, ruling SI1. Design not started. |
