# assignments/ — Client Administration

Last Updated: 12-29-26 13:48 · Revision 1.15

Detail for the Client Administration application (`/assignments`): the engagement grid, Assign and Reassign, the mentor roster and the editable engagement popup.

Claude Code loads this file only when a session reads or edits files in this
folder. The rules other packages depend on stay in the root `CLAUDE.md`, which
also points here. Moved word for word from the root file on 10-20-26, when it
outgrew Claude Code's size limit; edit it here from now on.

## Client Administration — `/assignments`

Staff-only. Page title is "Client Administration"; the package and route stay
`assignments`. Lists `CEngagement` records in a sortable, searchable,
full-height grid with a Status filter, and assigns each to a mentor.

- **The engagement list is on the one shared toolbar** (UI-31,
  `prds/grid-standard-plan.md`, pilot of 12-14-26, on a branch until Doug's
  review): `app.js` declares one filter, Status, and writes no filter
  control, count or search of its own. It opens on the server's three
  statuses (`service.DEFAULT_FILTER_STATUSES`, named with every status in
  the `/session` answer); Clear returns there, Show everything lifts it, and
  **no status ticked means every status** — the page then sends all twelve
  `status=` values, because the endpoint reads none as its default three.
- **Available Mentors is on the shared toolbar too** (converted 12-14-26,
  on a branch until the coordinator's release). `app.js` declares five
  filters, all tested in the browser: Status (several values; the list
  OPENS on Active, its starting view, GS5), Type and Has capacity (one
  each, Has capacity as Yes or No), Industry experience and Area of
  expertise (scrolling tick lists; a mentor with any ticked value passes).
  The choices are set from the roster once it loads (`mentorFilterOptions`).
  The toolbar passes `address: false`: the page's address belongs to the
  engagement list. **Members who do not mentor are left out when the pop-up
  is opened from an engagement** (`mentorPool`, `core/member_kinds.py`):
  that is a rule of the context, never a filter, so Show everything does not
  bring them back, the count is against the list without them, and one line
  above the grid says so in words (`mentorContextNote`, which also says when
  client counts could not be read). Opened from Review Mentors the list
  holds members and shows no line. The search starts empty on every open.
  The engagement pop-up's History tab is the shared History panel
  (`frontend/shared/history.js`), with its own declared filters.

- **Mentor dropdown** = `CMentorProfile` where `acceptingNewClients=true` AND
  `mentorStatus="Active"` AND `assignedUser` set. An empty dropdown means no
  mentor passes all three.
- **Client counts are app-computed from `CEngagement`, never the CRM's own
  `currentActiveClients`/`availableCapacity`** (crm-test's formula is
  known-buggy). `ACTIVE_CLIENT_STATUSES` = Active, Assigned, Pending Acceptance
  **and On-Hold** (Doug's ruling 2026-09-29 — the same set Analytics uses, so
  every screen agrees). Available = Max Clients − Active Clients, **never
  below 0**: a mentor at or over the limit reads 0, and -1 means only "no
  limit" (#150).
  **CoMentors** (v0.234.0) counts the active engagements where the mentor is a
  *non-primary* mentor, read per mentor through the `engagements` reverse link
  of `CEngagement.additionalMentors` (a relationship — `additionalMentorsIds`
  on a list read is always empty). It does **not** reduce Available, and only
  the Client Administration roster asks for it
  (`list_all_mentors(include_comentors=True)`) — Mentor Administration shares
  the function and makes no extra reads. A failed per-mentor read renders "—",
  never 0.
- **A mentor's name in the Available Mentors list opens a read-only detail
  popup** (v0.220.0): the CRM's own `CMentorProfile` detail layout rendered by
  the shared `/shared/detail-render.js`, plus a Contact panel and an "Other
  fields" sweep (`directory.service.detail(..., include_unplaced=True)` via
  `service.mentor_detail`), read as the signed-in user. Its footer
  Assign/Reassign button completes the assignment when the roster was opened
  from an engagement's Assign/Reassign card ("Browse the full mentor list…");
  unscoped it explains itself on click. View-only by ruling — editing stays in
  Mentor Administration. **With `UI_PILOT` on** (v0.463.0) the body is the
  mentor's designed View screen instead (`GET /mentors/{id}/view`, the same
  `mentoradmin/views.load_view` as Mentor Administration, read as the user;
  photo and résumé through `/assignments/api/mentors/{id}/photo|resume`),
  with *Open in Mentor Administration*; the client count is the roster row's,
  so the pop-up and the list agree, and the completeness check stays in
  Mentor Administration. **The pop-up is where the team reads a mentor's
  Client Preferences** (`CMentorProfile.clientPreferences`, Doug's ruling
  12-13-26): plain text the mentor writes in My Profile, its line breaks
  kept, shown where the CRM has the field — in *Client Preferences* on the View
  screen, in *Other fields* on the older pop-up, which reads through
  `directory.service.detail(..., staff=True)`, the one caller allowed the
  directory's `STAFF_ONLY_FIELDS`. It is never a column of the roster and is
  not sent to the mentor match.
- **Last Contact Date** (v0.318.0) is a display-only grid column reading
  `CEngagement.lastContactDate`. Client Administration never writes it; Client
  Management advances it.
- **Assign** (`service.assign_engagement`) sets `mentorProfile` +
  `engagementStatus="Pending Acceptance"`, stamps `engagementAssignedDate`, and
  re-homes assigned users across every related Contact, the CClientProfile and
  the Account. **Merge, never overwrite** (`_merged_assignment_payload`) — an
  overwrite silently revokes co-mentor access.
- **The mentor gets a stamp too** — `CMentorProfile.lastClientAssignedDate`, the
  last date that mentor was given a NEW client. Written by Assign and by
  Reassign (the **new** mentor only; the field records gaining a client, not
  losing one), never by a repair. Advance-only, feature-detected, and
  best-effort — a role without `CMentorProfile` edit logs a warning rather than
  losing an assignment already written. It is a sortable **Last Assigned**
  column in the Available Mentors picker (ascending = who is most overdue), and
  the roster query asks for the field only when the CRM has it. Spec:
  `cmentorprofile-last-client-assigned-field.md`.
- **Assign needs `User: read` on the acting role.** The assignedUsers stamp is
  a link write, and EspoCRM refuses it (403 `cannotRelateForbidden`, identical
  in 9.3.4 and 10.0.6) unless the user can read every User being linked. The
  Client Assignment Role carried no User grant until 2026-09-07; Cleveland's
  client admins only ever passed through a second team seat (Mentor Team).
  Ruling: `User: read all, edit own` on the role itself —
  `scripts/migrate_client_assignment_role.py`, Lakeside done, crm-test and
  prod owed (`OPEN-ITEMS.md` #28).
- **Stale-write guard**: the engagement is re-read before any write and the call
  is rejected (400, nothing written) if it already has a mentor or is no longer
  `Submitted`. The frontend reloads the grid on any Assign 400.
- **Assigning the SAME mentor again is a repair run**, not an error — it
  re-executes the idempotent re-homing. Reachable from the row's right-click
  menu ("Repair assignment…"), which is the only way to reach it since assigned rows
  have no Assign control.
- **Reassign Mentor** swaps `mentorProfile`, re-stamps the date, re-homes
  everything including every CSession (swap-merge: the old mentor is removed
  unless a co-mentor shares the user or they personally own the session),
  and deliberately **leaves `engagementStatus` untouched**, with ONE
  exception (Doug's ruling D10, 12-14-26): an engagement at *Assignment
  Declined* at the moment of the reassign moves to *Pending Acceptance* in
  the same write, so the new mentor is offered Accept and Decline like any
  newly assigned mentor. It keys on the status alone, never on whether the
  CRM has the decline record type (a status set by hand in the CRM leaves
  the new mentor needing to be asked just the same). The response carries
  `acceptanceRestarted`; the confirmation says "The new mentor will be asked
  to accept this client."; the action log records the status old and new.
- A successful Assign/Reassign opens the quick-compose with the mentor's
  `cbmEmail` and the EspoCRM `MentorAssignmentNotice` template pre-applied.
- Every row function is also on the **right-click context menu**. The Notes
  column edits `CEngagement.description` inline — staff-internal by design, and
  excluded from the session tools' Details tab for that reason. **Whether it
  is a rich editor or a plain textarea is feature-detected per load** from the
  field's live CRM type (`service.live_wysiwyg_fields`): wysiwyg ⇒ the shared
  editor with images, text ⇒ the textarea, because only a wysiwyg field binds
  its inline attachments (an unbound one is collected by EspoCRM's cleanup).
  crm-test and production are converted (production 10-11-26,
  `scripts/convert_notes_wysiwyg.sh`); Boston is owed
  (`cengagement-description-wysiwyg-crm-handoff.md`). The popup's
  Engagement-notes and Mentoring-needs fields are wysiwyg on both CRMs and take
  images now.
- **The View-details popup is editable** (v0.210.0). It opens at 90% of the
  window, resizable, with the title bar and the Save/Cancel bar pinned around a
  scrolling body. `service.ENGAGEMENT_EDIT_FIELDS` is **one spec serving as both
  the form layout and the update whitelist**; enum options come from live CRM
  metadata, link-picker options are **paged at 200** (an oversized page is a 403,
  not a truncation), a forbidden list degrades the field to read-only, a stored
  value outside the option list keeps its place, and Save sends only what
  changed. **The referring partner is named in the popup's HEAD** (v0.256.0,
  Doug's request 2026-10-12): a "Referred by <partner>" band under the
  title, visible in view and edit mode alike because the head is outside
  the swapped body; no partner, no band. **The assigned mentor is deliberately not an editable field** —
  swapping `mentorProfile` re-homes contacts, client profile, company and
  sessions, so the row hands off to Assign/Reassign instead.
- **The History tab** (v0.312.0, mentor login integrity step 5b,
  `RECORD_HISTORY_TAB`): the popup's Details | History tabs, hidden while
  editing; `GET /engagements/{id}/history` over `core/history.py`. **Every
  write records old and new values** (ruling Q5.4): the Edit-mode save,
  Assign and Reassign (mentor and status) read the written attributes
  before and after through `history.snapshot` and put what moved in
  `CActionLog.details["fields"]`; the stream note stays value-free. The
  Internal notes cell is recorded in `CActionLog` only — no stream note,
  because a mentor reads the engagement's stream. A new write here does
  the same.

- **The Business profile tab** (v0.339.0, Business Evaluation phase 6,
  `INTAKE_SURVEY`): the popup's third tab, read-only — the client's business
  profile answers and the evaluation areas they picked with their status,
  never a report (BE17, BE26). Detail: `evaluation/CLAUDE.md`. **Assign and
  Reassign also move the engagement's Business Evaluation records**
  (`_move_evaluations`, best-effort, under the org-wide key).
- **The Mentor match tab** (v0.350.0, Business Evaluation phase 7,
  `MENTOR_MATCH`): the popup's fourth tab, an AI analysis of an engagement
  waiting for a mentor. **Advice only: the tab has no Assign button**; a
  suggested mentor's name opens the mentor popup with this engagement in
  context, whose *Assign this mentor* assigns (Doug, 11-20-26). It sends the
  Assign list's mentors, never their email addresses. Detail:
  `evaluation/CLAUDE.md`.

- **Declined assignments** (Doug's rulings D5 to D7, 12-13-26;
  `core/assignment_declines.py`, dark until the CRM has
  `CAssignmentDecline`). A mentor declines in Client Management; here the
  engagement's pop-up lists its declines under **Declined by** (who, when,
  the reason in full, newest first; `declines` on `GET /engagements/{id}`),
  and every grid row carries `declinedBy` (no reasons). Wherever mentors are
  offered for THAT engagement — the row's list, the Assign and Reassign
  picker, Available Mentors opened from it, the Mentor match tab — a mentor
  who declined it shows "Declined" and the date, stays selectable, and the
  confirmation gains one sentence (`declinedNote`); a declined mentor chosen
  in the picker goes through that confirmation. Both reads run under the
  org-wide key after the staff member's own read. A declined engagement keeps its
  mentor and waits at *Assignment Declined* for Reassign, which returns it
  to *Pending Acceptance* (ruling D10, above); every earlier decline stays
  listed and every earlier mark stays on that engagement's mentor lists. The History tab shows the decline with the
  reason as a recorded value. Reminders: `portal/needs.py`, kind `declined`.

## The nightly repair covers sessions (`stamps.py`, #176)

Doug, 12-29-26: "yes, repair it every night." The nightly pass and `scripts/audit_assignment_stamps.py` also merge the engagement's mentor and co-mentors onto its sessions.

- **Who gains a session is the rule a new session follows** (`sessions.service._engagement_mentor_user_ids`): the assigned mentor and every co-mentor, whatever the session's type, Ambassador Contacts included. A test holds the two together. A replaced mentor or a removed co-mentor is not in the CRM's links, so neither is added back.
- **Never read or never changed:** a partner's or funder's session; a session that has a partner or funder besides its engagement (`has_other_parent`); a session of an engagement with no mentor or in `TERMINAL_STATUSES`. The audit's `--all-statuses` reaches the last kind.
- **One sweep of all engagement sessions, 200 a request**, never one request per engagement. A session that looks incomplete is read again before the merge, so a partial row never removes anyone.
- **Repair assignment does not reach sessions**; Reassign does.
- `related_records` stays without sessions: `sessions/manager_access.py` uses it to work out what a manager reaches.

## Filters and "Not set" (UI-31, #137)

Available Mentors' Type is declared by `field`, so it offers "Not set" while a mentor has no type. Has capacity is a computed Yes or No and is never blank. A filter's declaration says what it is (`several`, `one`, `steps`, `typed`), never how it looks.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.15 | 12-29-26 13:48 | Claude (Claude Code, helper 176-first-week-findings) | The nightly repair covers sessions (#176). |
| 1.14 | 12-25-26 14:03 | Claude (Claude Code, coordinator) | The mentor pop-up's Client Preferences section (Doug, 12-25-26, #173). |
| 1.13 | 12-22-26 10:30 | Claude (Claude Code, helper 150-sitting-faults) | Available never goes below 0; Available Mentors is read again after an Assign or Reassign (#150). |
| 1.12 | 12-15-26 14:20 | Claude (Claude Code) | New section *Filters and "Not set" (UI-31, #137)* (open item 137, task 3, v0.485.0). |
| 1.11 | 12-14-26 02:33 | Claude (Claude Code) | Available Mentors on the shared toolbar and filter panel (the grid standard): five declared filters, a starting view of Active, and the members rule of the context stated in words. Written on its branch; renumber at the merge if 1.11 is taken. |
| 1.10 | 12-14-26 01:21 | Claude (Claude Code) | The engagement list on the shared toolbar and filter panel (grid standard pilot, rulings GS1 to GS9). Written on its branch as 1.7; renumbered at the merge. |
| 1.9 | 12-14-26 00:29 | Claude (Claude Code) | Reassign from Assignment Declined returns the engagement to Pending Acceptance (ruling D10). |
| 1.8 | 12-14-26 00:24 | Claude (Claude Code) | Declined assignments: the pop-up's list, the marks and the confirmation's sentence (rulings D5 to D7). |
| 1.7 | 12-14-26 00:05 | Claude (Claude Code) | The mentor pop-up shows Client Preferences (Doug's ruling 12-13-26, F3). |
| 1.6 | 12-13-26 15:05 | Claude (Claude Code) | The mentor pop-up shows the designed View screen with `UI_PILOT` on (v0.463.0, UI-25). |
| 1.5 | 11-21-26 01:01 | Claude (Claude Code) | The Mentor match tab: Assign this mentor from a suggested mentor's popup (Doug, 11-20-26). |
| 1.4 | 11-19-26 23:36 | Claude (Claude Code) | The Mentor match tab (v0.350.0). |
| 1.3 | 11-16-26 13:30 | Claude (Claude Code) | The Business profile tab; Assign moves evaluation records (v0.339.0). |
| 1.2 | 11-10-26 20:25 | Claude (Claude Code) | The Last Contact Date column (v0.318.0). |
| 1.1 | 11-06-26 02:16 | Claude (Claude Code) | The History tab and old-and-new values (v0.312.0). |
| 1.0 | 10-20-26 17:30 | Claude (Claude Code) | Created from the root `CLAUDE.md` section, word for word (Doug's approval 10-20-26). |
