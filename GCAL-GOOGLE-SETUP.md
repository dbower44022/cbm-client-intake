# Google-side setup for session calendar events (v0.40.0) — step by step

Last Updated: 01-01-27 12:10 · Revision 1.3 — change log at the end.

Session invitations (`SESSION_INVITATIONS`, #140), which change what a member sees when a session's invitation is sent, are in the section *Session invitations* below.

Everything Google-side needed to activate the sessions Google Calendar + Meet
integration (`GCAL_EVENTS`). Two tasks, both reusing the service account the
Gmail integration already runs on — **no new service account, no new JSON key,
no change to any app secret**.

The facts you'll need (from the Gmail activation record, 2026-07-11):

| Item | Value |
|---|---|
| GCP project | `espcrm-498315` |
| Service account | `espocrm@espcrm-498315.iam.gserviceaccount.com` |
| Its OAuth2 **Client ID** (the DWD row key) | `109317126943210877831` |
| Scopes currently on the DWD row | `gmail.readonly`, `gmail.send` |
| Accounts to use | GCP console: the Google account that owns the project (created under `admin@cbmentors.org`). Admin console: a **super-admin** of `cbmentors.org` |

---

## Task 1 — Enable the Google Calendar API on the GCP project

Without this, every calendar call fails with HTTP 403
`accessNotConfigured` / "Google Calendar API has not been used in project
espcrm-498315 before or it is disabled".

1. Go to **https://console.cloud.google.com** and sign in with the account
   that owns the project.
2. In the **project picker** (top bar, left of the search box), select
   **`espcrm-498315`**. Verify the picker shows that project id before
   continuing — enabling the API on the wrong project does nothing.
3. Open the left-hand menu (☰) → **APIs & Services → Library**.
   (Direct URL: https://console.cloud.google.com/apis/library?project=espcrm-498315)
4. In the Library search box type **`Google Calendar API`** and open the
   result named exactly **Google Calendar API** (by Google Enterprise API).
5. Click **Enable**. If the button already reads **Manage**, it's enabled —
   nothing to do.
6. Sanity check: **APIs & Services → Enabled APIs & services** should now
   list **Google Calendar API** alongside **Gmail API**.

That's all in GCP. Do **not** add IAM roles to the service account — its
power comes from the Workspace delegation (Task 2), not GCP IAM. Do **not**
create a new key.

---

## Task 2 — Add the Calendar scope to the existing delegation row

This authorizes the service account to act on users' calendars. It's an
**edit of the existing row**, not a new row: Google keys delegation rows by
Client ID, and **all scopes for one Client ID must live in that single row** —
adding a second row for the same ID replaces/conflicts rather than merging.

1. Go to **https://admin.google.com** and sign in as a `cbmentors.org`
   **super-admin**.
2. Left menu → **Security → Access and data control → API controls**.
3. In the "Domain wide delegation" panel at the bottom, click
   **MANAGE DOMAIN WIDE DELEGATION**.
4. Find the row whose **Client ID** is `109317126943210877831` (it currently
   lists the two Gmail scopes). Hover the row and click **Edit** (pencil).
5. In **OAuth scopes**, set the value to exactly these **three** scopes,
   comma-separated, no spaces, no line breaks (copy-paste this whole line):

   ```
   https://www.googleapis.com/auth/gmail.readonly,https://www.googleapis.com/auth/gmail.send,https://www.googleapis.com/auth/calendar.events
   ```

   ⚠️ The field REPLACES the previous list — the two Gmail scopes must be in
   it or the Communications integration breaks. Paste the full three-scope
   line, don't type just the new one.
6. Click **AUTHORIZE**.
7. Verify: the row now shows three scopes. Common paste mistakes that make
   authorization silently fail for one scope: a trailing period, a space
   after a comma, `http://` instead of `https://`, or the shorter
   `auth/calendar` scope (we deliberately use the narrower
   `auth/calendar.events` — events only, no calendar settings/ACL access).

**Propagation:** usually takes effect within a few minutes; Google documents
up to 24 hours. If a test right after authorizing fails with
`unauthorized_client` / "delegation denied", wait and retry before changing
anything.

---

## What does NOT need doing in Google

- **No new service account / key / OAuth consent screen** — the existing
  `GOOGLE_SERVICE_ACCOUNT_JSON` secret already deployed on the apps is the
  credential; delegation is keyed to its Client ID.
- **No per-user setup** — delegation covers every `@cbmentors.org` user; the
  app only ever impersonates the signed-in manager's own mailbox
  (their `CMentorProfile.cbmEmail`). With Session invitations on, every change after the first is made as the organizer's mailbox, the member who first sent the invitation, whoever saves; the same delegation covers it.
- **No extra scope for the time picker's conflict shading (v0.141.0)** —
  the session editor's busy-slot lookup reads the manager's own calendar via
  `events.list`, which the same `calendar.events` scope covers. It activates
  with the same `GCAL_EVENTS` flag; nothing separate to authorize.
- **No extra scope for the Calendar reminders** (`CALENDAR_REMINDERS`): they read each member's own calendar through the same `events.list` and the same `calendar.events` scope.
- **No Meet-specific API or scope** — Meet links are created through the
  Calendar API (`conferenceData.createRequest`), covered by
  `calendar.events`. Only prerequisite: the **Google Meet service is ON** for
  the org (Admin console → Apps → Google Workspace → Google Meet — it is on
  by default; check only if Meet was ever turned off, and confirm "Let users
  ... video calls" is enabled).

---

## After Google (the rest of the activation, for context)

Google alone doesn't turn anything on — the app stays inert until:

1. The CRM team builds **`CSession.googleCalendarEventId`** on crm-test
   (`csession-calendar-field.md`).
2. **EspoCRM's own Google Calendar integration is disabled on crm-test**
   (the personal-account experiment) — otherwise every session gets two
   events. Production never had it.
3. **`GCAL_EVENTS=true`** is set on the crm-test **web** component
   (`doctl apps update … --spec .do/app.prod.yaml` with the flag added; the
   worker is not involved).

Then verify live in `/mentorsessions`: create a Scheduled session with a
start time → the event appears on the manager's Google calendar, the
attendees receive invitations, and the session's `videoMeetingLink` gains a
`meet.google.com` URL; edit the time → the event moves; set status Cancelled
→ the event is cancelled. Also (v0.141.0): pick a date on a day with an
existing meeting and open the **Time** selector → the overlapping half-hour
slots render with a light-red background and a tooltip naming the meeting;
they remain selectable (double-booking is allowed — the user deconflicts
manually), and editing an existing session never flags its own event.

**How attendees are addressed (v0.122.0/v0.123.1, verified live on prod
2026-07-21):** client contacts are invited at their Contact record's email.
**CBM members** (the assigned mentor, co-mentors, and the acting organizer)
are invited at their **`cbmEmail` only** — never the personal email on their
Contact record — and the organizer is never invited at all (Google shows the
event on their calendar as organizer). A member whose profile has no
`cbmEmail` is silently skipped (logged), not invited personally. This closed
the duplicate-event report: the organizer used to get a self-invitation at
their personal address, and accepting it created a second event copy.

With Session invitations on, a member who is skipped is no longer silent: the member saving sees them under "Ticked but not invited" with the reason, before anything is sent. A chapter member who is not on the record, invited through **Invite someone else**, is also invited at the chapter email address only.

**User guidance worth repeating in the mentor guide:** the meeting lives on
the mentor's `@cbmentors.org` calendar and the CRM session record is the
source of truth — cancel/reschedule from the app, not Google Calendar.
Deleting the event by hand in Google cancels it for the client too, and the
CRM never learns of Google-side deletions (sync is one-way, app → Google).

## Session invitations (`SESSION_INVITATIONS`, #140)

A session's invitation is the Google Calendar event the application places on the organizer's Google Calendar, with the people invited to it. With **Session invitations** on, the member sees who will be invited and what the invitation says before anything is sent, may invite a person who is not a contact of the record, and reads each invitee's answer on the saved session. Client Management, Partner Management and Funder Management behave the same way. Plan and rulings: `prds/140-session-invitations-plan.md` (rulings SI1 to SI9).

With the switch off, a session's calendar event works as described above: a new Scheduled session opens the "Create a calendar invite?" pop-up, with **Create & send invite**, **Save without invite** and **Keep editing**.

### Switching it on

1. **Google Calendar events must already work** (`GCAL_EVENTS`, Tasks 1 and 2 above). With it off, the new parts of the session form still show, but a save makes no calendar event and opens no pop-up; **Send invitation** in the *Invitation* section says "Google Calendar events are switched off on this system." Session invitations needs no new Google scope.
2. **The system of record needs the seven invitation fields on the session record** (`CSession`): `calendarOrganizerId`, `invitationStatus`, `invitationSentAt`, `invitationSentBy`, `invitationNote`, `invitationMessage` and `meetingTranscribed`. The handoff is `csession-invitation-fields-crm-handoff.md`; the plan is `scripts/plans/session-invitations.json`, applied with `scripts/apply_plan.sh`, dry run first, each system on Doug's go. None of the seven may be Read-only. Until all seven exist, the switch changes nothing.
3. **Check the funder manager role.** At the Association on 12-17-26 the Sponsor Manager Role's Assignment Permission was `no`, so a funder manager's **Create and add to this session** would be refused; the Partner Manager Role passed. Read the role on each system before switching on. A role change is a change of its own, with its own handoff and Doug's go.
4. **Switch it on** in System Settings (`/setup`): the sub-tab *Documents, calendar and meetings*, heading *Calendar*, setting **Session invitations** (`SESSION_INVITATIONS`). It is read on every request: no restart.
5. **Set the chapter's standard message, if the built-in one does not suit**: **Session invitation message** (`SESSION_INVITATION_MESSAGE`), under the same heading. Details in `SYSTEM-SETTINGS-SETUP.md`, section *Session invitations*.

Switching it off brings the old pop-up back at once. What the seven fields hold stays on each session and is used again when the switch goes back on. One rule follows the switch, by Doug's ruling of 12-17-26: with it on, a chapter member who is not on the record is invited at the chapter email address only; with it off, at the address on their contact record, as before.

### What the member sees

**The session form.** Under *Attendees*, the record's contacts and members are listed as before. Below them come two new parts.

- **Others invited** lists the people invited to this session who are not contacts of the record, one per line, each with a tick and the address the invitation goes to. A chapter member is marked "chapter member, not on this record". With nobody, it reads "Nobody else is invited." Unticking a person and saving removes them from this session only.
- **Message to invitees** holds the chapter's standard message with its placeholders filled in. The line under it reads: "This is the text of the calendar invitation for this session. A change here is for this session only."

**Invite someone else.** The button beside *Others invited* opens a pop-up of the same name.

1. Type **First name**, **Last name** and **Email address**. All three are required; a press with one missing says which.
2. Press **Look up**.
3. If someone already has that address, the pop-up shows their name and company, and one line saying whether they are a chapter member and which address the invitation goes to. Press **Add to this session**. The name typed does not change the stored contact. If the person is already a contact or member of this record, the line says so, and **Add to this session** ticks them in the *Attendees* list instead.
4. If nobody has that address, the pop-up says "Nobody with this address is known yet. A new contact is made for this person; the phone and the company are optional." and shows **Phone** and **Company**. Press **Create and add to this session**. A company name that is typed but not picked from the list is never created silently: the first press asks, and a second press creates it.
5. A chapter member with no chapter email address cannot be invited; the pop-up says so.

A person added this way is invited to this one session only. **Being invited gives no access** to the record, the session or its notes, and that holds for a chapter member too. A chapter member becomes a co-mentor or co-manager only by being added as one on the record. For another meeting, invite the person again; a follow-up session booked from a "Next session" date does not carry them. In Partner Management and Funder Management the record's managers are given read of the new person's contact record, so a co-manager's save keeps them on the session; mentors already read every contact.

**A date in the past.** Pressing **Save session** first asks "This date is in the past: Jan 4, 2026. Is that right?" when the session's status is *Scheduled* and its start has already passed. It asks for a new session, and for a saved one whose start or status was changed; a saved session whose notes alone were changed is not asked about. **Save with this date** goes on with the save, and any pop-up below follows. **Change the date** returns to the form with everything typed kept. This question does not depend on the Session invitations switch.

**The "Send invitation" pop-up.** Pressing **Save session** opens it when the session's status is *Scheduled*, it starts in the future, and it has no invitation yet. It shows, in this order:

- whose calendar the invitation comes from, for example "The invitation comes from your calendar (dana@example.org).";
- *Invited*, one person per line with the exact address;
- *Ticked but not invited*, one person per line with the reason: no email address; a former contact; a chapter member with no chapter email address; the organizer, whose own calendar holds the event; the same email address as another invitee; or a contact who could not be read;
- *Title*, *Date and time* (in the member's own time) and *Meeting link*, which reads "A Google Meet link will be made." when no link was typed;
- *Message to invitees*, editable here too, and the line "Google lays out the rest of the invitation around this message.";
- the *Transcript* choice, only in the case described under *The transcript choice* below.

Its buttons are **Send invitation**, **Save without inviting** and **Cancel**. **Save without inviting** saves the session and makes no calendar event; later saves do not ask again, and the invitation can be sent from the saved session's *Invitation* section. **Cancel** returns to the form and saves nothing.

**The "Send update" pop-up.** Pressing **Save session** on a session that has an invitation opens it when the title, the date, the time, the length, the invitees or the message changed. It adds, at the top, *What changed*, one change per line: "Time: …, was …", "Length: 90 minutes, was 60 minutes", "Added: …", "Removed: …", "Title: …, was …", "The message was changed". Under the message it may add "A change of time sets every invitee's answer back to No answer yet." and "Google sends each person removed a cancellation." Its buttons are **Send update**, **Save without notifying** and **Cancel**. The line above them reads: "Save without notifying sends no email. The invitees are not told of this change until you send an update." A save that changes none of those things, such as one that changes only the notes, opens no pop-up and makes no calendar request.

**Whose calendar the invitation comes from.** The event belongs to the member who first sent the invitation: the organizer. Every later update, cancellation and reading of answers is made on the organizer's calendar, whoever saves. When a co-mentor or co-manager changes the time, the pop-up reads "The update comes from Dana Mentor's calendar (…). The event is on that calendar, so every change goes out from it." The event is never moved to another member's calendar. If the organizer has no chapter mailbox any more, the message names the organizer and nothing is sent.

**What an invitee receives** (seen at the Association on 12-17-26, both test addresses read in Gmail): the subject "Invitation: [title] @ [day, date, time] ([time zone]) ([recipient's address])"; the organizer's name and mailbox as the sender; the message in the body with its line breaks kept; Yes, No and Maybe buttons; an `invite.ics` attachment; the Google Meet link and dial-in. A change of time sets each answer back to no answer, and a person removed is sent a cancellation. What a recipient outside Google receives was not seen.

**The *Invitation* section on the saved session.** Opening a session from the record's *Sessions* tab shows one of these:

- "Invitation sent [when] by [name], from [whose] calendar.", then each invitee on a line with their address and answer: Accepted, Declined, Maybe, No answer yet, or "Not on the invitation yet". The answers are read from Google after the session opens, and never delay it. When Google does not answer, the section says "The answers could not be read. Open the session again in a minute."
- "No invitation was sent.", with **Send invitation**, which opens the "Send invitation" pop-up with only **Send invitation** and **Cancel**.
- "The invitation was not sent: " and the reason, with **Send again**, which sends at once.
- "Saved without notifying on [day]: the invitees have not been told of the last change.", with **Send update**, which opens the "Send update" pop-up.
- For a cancelled session, "Cancelled [when] by [name]. The invitees were sent a cancellation.", or, when the cancellation failed, "The cancellation was not sent." with the reason and "Open the session and press Save session to try again."

The section shows on a session that is scheduled in the future or has had an invitation, cancelled or not.

**After a save.** The pressed button names the outcome in short words: "Invitation sent", "Update sent", "Saved, not sent" (after **Save without inviting** or **Save without notifying**) or "Cancellation sent". A failure is a sentence instead, for example "Session saved, but the invitation was not sent. Google was busy and refused the request after several tries. Wait a minute, then open the session and press Send again." Before any failure is shown, a refusal Google means as "wait and repeat" is tried again, up to **Google Calendar tries when Google is busy** (`GCAL_RETRY_ATTEMPTS`, default 4) and never more than about eight seconds for one save. That retry applies with Session invitations on or off.

**A cancelled session** (status *Cancelled*) cancels the event on the organizer's calendar and sends the invitees a cancellation, as before.

### The transcript choice

Google lets every invitee from the chapter's own Google Workspace open a meeting's transcript. A chapter member invited from outside the record could therefore read the transcript in Google, although the application gives them no access to the session. The "Send invitation" and "Send update" pop-ups therefore warn, by name, when two things are both true: an invitee is a chapter member who is not on this record, and the meeting would be transcribed (meeting transcripts, `MEET_TRANSCRIPTS`, are on, and the meeting is the Google Meet the application made). The warning reads, for one person: "[name] is a chapter member who is not on this record. Google lets every invitee from the chapter open the meeting's transcript, so [name] will be able to open this meeting's transcript in Google."

The member then chooses **Transcribe this meeting** or **Do not transcribe this meeting**. A send without a choice says "Choose Transcribe this meeting or Do not transcribe this meeting first."; **Save without inviting** needs no choice. The choice is kept on the session.

**"Do not transcribe this meeting" stops only automatic transcription.** A participant in the meeting who is allowed to transcribe can still start a transcript by hand, and the application then files that transcript on the session as it files any other. If Google refuses to change a meeting that already exists, the message after the save says the meeting is still set as it was, and asks the member to save again. As of v0.503.0, switching automatic transcription off is built from Google's own reference and has not yet been proven in a live meeting.

### What to tell members

- The invitation comes from the organizer's calendar, the member who first sent it, whatever member changes the session later.
- Nothing is sent without the pop-up: read who is invited and the message, then press **Send invitation** or **Send update**.
- Change or cancel a meeting in the application, never in Google Calendar.
- A person invited with **Invite someone else** gets no access to the record, the session or its notes.
- **Do not transcribe this meeting** stops only automatic transcription; anyone in the meeting may still start a transcript by hand.

## Calendar meetings without a session (`CALENDAR_REMINDERS`, #178)

A member who types a client meeting straight into Google Calendar sees a **Calendar** reminder on the home page, and can save the meeting as a session without a second invitation going out. Clients, partners and funders are covered alike. Plan and rulings: `prds/178-calendar-meetings-without-a-session-plan.md` (rulings CW1 to CW5).

### What it needs

The switch does nothing until all of these are on:

- **Google Calendar events** (`GCAL_EVENTS`)
- **Session invitations** (`SESSION_INVITATIONS`), with its seven fields in the system of record
- **New home page** (`HOME_V2`)
- **Reminders by rules** (`HOME_REMINDER_RULES`)
- **My settings** (`MEMBER_SETTINGS`), because that is where a member stops it
- **The application's database**, which keeps each member's choice

System Settings, the **Feature readiness** tab, card *Calendar meetings without a session*, lists each one with a tick or a cross.

**Internal domains** (`COMMS_INTERNAL_DOMAINS`) should name the chapter's own domains. An address in one of them, or in the domain of the member's own mailbox, never counts as a client's.

### Switching it on

Tell the mentors first. The reading starts for everyone at once, and each member can stop it: the guide for them is the section *Google Calendar* in `my-settings.md`.

1. In System Settings, click the **Settings** tab, click in the search box and type the line below. You should see the setting **Calendar meetings without a session**.

   ```
   calendar_reminders
   ```

2. Click the name **Calendar meetings without a session**. You should see a pop-up with that title.
3. In **Value**, choose **On**.
4. In **Reason**, type the line below.

   ```
   Calendar reminders switched on
   ```

5. Click **Save**. The pop-up closes, and the setting's row should show **On**. It is in force at once: no restart.
6. Click the **Feature readiness** tab and find the card *Calendar meetings without a session*. Every line should have a tick. If one has a cross, the feature is doing nothing yet: switch on what that line names.

The number of days ahead, 14 to begin with, is **Calendar** on the **Reminders** tab.

To undo it, set the setting back to **Off**. The reminders, the section in My settings and the row on the Reminders tab go, and no calendar is read. A session already saved from a calendar entry stays tied to it.

### What is read and what is kept

- **Read:** each member's own primary calendar, as that member, when they open the home page, for the coming days only. Left out are cancelled entries, all-day entries, entries marked free, entries the member declined, and entries that already have a session.
- **Matched:** against the records the member manages or co-manages, in the statuses the email sync uses. A guest who is a current contact of the record comes first; otherwise the title must hold the company's name, or a contact's first and last name.
- **Kept:** nothing about an entry that matches nobody, in the database or in a log. What matched stays in the web process's memory for ten minutes at most. A dismissal stores the entry's id, never its title. Log lines carry counts.
- **Not read at all:** the calendar of a member who switched it off, or whose choice cannot be read.
- **Shown to the member alone.** No administrator's screen shows another member's entries.

### What the member sees

The row says *In your Google Calendar for Tue, Jan 12, 10:00 AM, with no session.* When only the title matched, it asks: *Is 'Rivera Bakery' in your Google Calendar, Tue, Jan 12, 10:00 AM, a meeting with this client?*

The row opens a new session filled in from the entry. Under its title the form says: *This session uses the entry already in your Google Calendar. Saving it sends nothing.* A later change in the application changes that same entry and tells the guests. An entry that another person organizes is never changed from here; the page says whose calendar it is on, in words such as *This meeting is on Ana Rivera's calendar. Ask them to move it there.*

## Troubleshooting

| Symptom (app log / UI notice) | Cause / fix |
|---|---|
| `Calendar auth failed … unauthorized_client` or `access_denied` | The DWD row doesn't (yet) carry `calendar.events`: re-check Task 2 step 5 for paste errors, or wait out propagation |
| `HTTP 403 … accessNotConfigured` / "API has not been used in project" | Task 1 missed or done on the wrong project |
| `HTTP 403 … forbidden` on a specific mailbox | The impersonated user doesn't exist / is suspended in Workspace (check the mentor's `cbmEmail` matches a real account) |
| Event created but no Meet link | Meet service disabled for the org, or the link was still pending (the app retries once; re-saving the session's time backfills it) |
| "your profile has no CBM email address" notice | Not Google — the manager's `CMentorProfile.cbmEmail` is blank in the CRM |
| Mentor sees TWO copies of the meeting / is asked to accept their own meeting | Fixed in v0.122.0/v0.123.1 (members were invited at their Contact's personal email). On an older event, re-save the session with a schedule-relevant change — the re-patch removes the personal-address invite (Google emails it a cancellation) |
| Mentor deleted the event in Google Calendar; the CRM still shows the session | By design — sync is one-way (app → Google). Deleting the organizer copy cancels it for all guests. Cancel the session in the app (tolerates the already-deleted event) and create a fresh one if the meeting should still happen |
| A CBM member on the attendees got no invitation | Their `CMentorProfile.cbmEmail` is blank (members are never invited at personal addresses) — set the CBM email, or check the run log warning naming them |
| With Session invitations on, *Others invited* and *Message to invitees* never appear | The system of record lacks one of the seven invitation fields. Read the fields on `CSession` in the CRM's metadata |
| "The invitation was not sent: Google was busy and refused the request after several tries." | Google's rate limit outlasted the retries (`GCAL_RETRY_ATTEMPTS`). Wait a minute, then open the session and press **Send again** |
| "Session saved, but the invitation could not be changed." naming the organizer | The organizer's chapter mailbox is gone (the member left). The event is never moved to another calendar, so the application cannot change it. Ask the Google Workspace administrator about the departed member's calendar, and tell the invitees directly |
| No Calendar reminder for a meeting that should have one | Check, in this order: the Feature readiness card; the member's choice in My settings; that the entry is on the member's main calendar, has a start time, is not marked free and is within the days ahead; that the guest's address is on a current contact of a record the member manages; that the record has no Scheduled session at that time. A new entry can take ten minutes to show |
| "Some items could not be read and are not shown." under Reminders, on every load | Look in the web log for `calendar meetings:`. It names the kind of failure and nothing about the entries |
| A funder manager's **Create and add to this session** is refused | The Funder Manager role's Assignment Permission is `no` (found on the Association's Sponsor Manager Role, 12-17-26). The role needs Contact create and an Assignment Permission of `team` or `all`; a role change needs its own handoff and Doug's go |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.3 | 01-01-27 12:10 | Claude (Claude Code, helper 178) | New section *Calendar meetings without a session* (#178): what it needs, switching it on, what is read and kept, what the member sees; two troubleshooting rows. |
| 1.2 | 12-23-26 01:55 | Claude (Claude Code, helper 167-past-session-dates) | The question before a Scheduled session is saved with a date in the past (#167). |
| 1.1 | 12-17-26 17:48 | Claude (Claude Code) | Session invitations (#140, v0.491.0 to v0.503.0): switching them on, what the member sees (Others invited, Invite someone else, Message to invitees, the Send invitation and Send update pop-ups, the Invitation section, the words after a save), what an invitee receives, the transcript choice and its limit, what to tell members, four troubleshooting rows. Two earlier paragraphs gain a sentence on the organizer's mailbox and on members who cannot be invited. Revision header and change log added. |
| 1.0 | — | — | The document as it stood before the revision header was added. |
