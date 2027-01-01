# mentoradmin/ — Mentor Administration

Last Updated: 01-01-27 13:06 · Revision 1.25

Detail for the Mentor Administration application (`/mentoradmin`): the roster, the editable mentor record, completeness, provisioning and the status sweep.

Claude Code loads this file only when a session reads or edits files in this
folder. The rules other packages depend on stay in the root `CLAUDE.md`, which
also points here. Moved word for word from the root file on 10-20-26, when it
outgrew Claude Code's size limit; edit it here from now on.

## Mentor Administration — `/mentoradmin`

Staff-only, page title "Mentor Administration". The full mentor roster plus a
detail screen that edits any whitelisted field on `CMentorProfile`.

- **`EDITABLE_FIELDS` in `mentoradmin/service.py`** is the single source for the
  tabbed layout and the update whitelist. Fields marked `entity: "Contact"`
  route to the mentor's **linked Contact** (no linked Contact ⇒ a readable 400
  *before any write*).
- **Save sends only changed fields** (diffed against a render-time snapshot).
  Re-sending an unchanged value that has since drifted out of its CRM enum would
  400 the whole update.
- **Completeness badge** — a mentor is Complete when a Contact is linked and
  ethics/training/terms are all true (**background check is optional**); plus,
  if Active, a CBM email and a User assigned to *both* the member and its
  Contact. `publicProfile` is deliberately not part of completeness. The
  computed value persists to `recordStatus` on save **and on view** when it
  changed, so the grid self-heals; a manual `Duplicate` is never overwritten.
- **`reconcile_user_links` runs on every save** (best-effort), assigning the
  mentor's User to both the member and its Contact — this is what self-heals
  one-sided assignments.
- **Provisioning happens in TWO stages, keyed on `mentorStatus`** (Doug's ruling
  2026-08-17). `Accepted-Provisional` is a **signal** status, not a resting one:
  it means *accepted, still needs a Google account*.
  - **`Accepted-Provisional` → the Google Workspace account** (+ the All Members
    group), then the app **advances the record to `Provisional`** — so CBM can
    reach them during the provisional period. No EspoCRM login.
    `provision_mentor_email_steps`.
  - **`Approved` / `Active` → the EspoCRM login**, unchanged, on top of the same
    mailbox stage — so a mentor who jumps straight here still gets everything.
    It **never writes the status**: that would demote them.
  - The status advance requires a **confirmed** account (created and live, or
    already there). An UNKNOWN Directory check fails open for the *login* but must
    never advance the status — we don't record "has an account" on a guess. A
    stuck `Accepted-Provisional` is therefore the "account still owed" signal, and
    the sweep flags it.
  - Which stage runs is decided **server-side in the router** from the mentor's
    status; the frontend only asks. Both run in the SSE status window and never in
    `update_mentor`. **No sweep or background job ever creates a mailbox** —
    sweeps report only: a mailbox is created only from the status window, which a
    person watches (see *The temporary password* below).
  - The group add is **non-fatal** (a distribution list is not the account), and
    an empty `GOOGLE_MEMBERS_GROUP` / Email-Setup address skips it — the address is
    its own switch. It needs a **third** DWD scope, `admin.directory.group`.
  - `_reserve_cbm_email` is what keeps the login-reuse guard sound now that every
    mentor reaches approval carrying a `cbmEmail`: an address is only stored if no
    User holds it as a userName and no *other* mentor profile holds it. A merely
    *existing* mailbox is not "taken" — a pre-created mailbox is the normal case.
  - The login half creates an EspoCRM User (`firstname.lastname@` the
    `MENTOR_EMAIL_DOMAIN` setting, default `cbmentors.org` — v0.217.0,
    welcome email via `sendAccessInfo`), places it in `MENTOR_TEAM_NAME`, links it
    as `assignedUser`, back-fills `cbmEmail`, and stamps the User onto the linked
    Contact. **Privilege split — EspoCRM makes User creation admin-only; API keys
    and `api`-type users cannot do it and a *regular* user with roles 403s.** So
    this runs as a **dedicated admin service account** (`ESPO_PROVISION_*`,
    Type=Admin) via `core/admin_client.py` — Mentor Admin staff stay non-admin.
  - Best-effort: a failure returns `provision:{ok:false,error}` and never rolls
    back the saved status. Every run is action-logged (it changes a status on the
    app's own initiative), with the temp password stripped.
  - **A slow CRM is not a failed create** (#118, 12-14-26): when the User
    create ends in `EspoTransportError` (the CRM saved the User, then timed
    out sending its welcome email), the run looks the User up by the user
    name it sent, and if found links it through the same login guard as a
    reuse. Not found: the error says the login *may* have been made and that
    saving again links it. A failed read of the existing User stops the run
    with nothing created; it never falls through to a create, which would
    mint `name2@…`.
  - **The temporary password** (topic 149, `TEMP_PASSWORD_EMAIL`, off by
    default, read per request; rulings TP1 to TP6 in
    `prds/149-temp-password-email-plan.md`). Never stored or logged either way.
    - **On:** right after Google accepts the create, `password_mail.py` emails
      it from `OPS_MAILBOX` to the recovery email just set. It is never returned
      to the browser. `MailboxOutcome.credentials()` carries only what became of
      the email, and a failed send is an amber step that never fails the run.
    - **On:** **Send a new temporary password** (`check_new_temp_password`,
      `send_new_temp_password`) sets a new one and emails it. **It goes only to
      the recovery email read from Google, never the record's Email**, so a CRM
      edit can never redirect a password; a Google administrator's account is
      refused. Staff never write Google's recovery email: only the member's own
      change in My Profile does (`mentorprofile/router._sync_recovery_email`).
    - **Off:** every ending of a run that created the mailbox carries the
      password (`tempPassword` in `credentials()`), on the done step and on
      every error step, and the window shows it for staff to pass on. The
      router logs step, status and message, and the action log strips it.
- **Permission teams** on the Status tab write the linked **User's** `teamsIds`
  (teams live on the User, not the profile), also under the admin account.
  Always clickable; a login-less mentor gets an explanatory message.
- **"Update Mentor Status"** sweeps the roster: verifies each login User, checks
  the mailbox and its members-group membership, flags anyone stranded at
  `Accepted-Provisional`, runs `reconcile_user_links`, and bulk re-syncs
  `recordStatus`. This is the staff-facing repair button for stamp drift. It
  **reports, never creates** — see the rule on mailbox creation above.
- **The three grids use the shared grid** (v0.297.0,
  `prds/shared-grid-plan.md` § 9): the roster's rows are drawn by
  `renderTable` after the search and filters and ordered by
  `CBMGrid.sortBy` with `sortVal` (the grid only holds the keys,
  `mentoradmin.roster`); the sweep's results and Documents sort in the
  browser.
- **Every grid here is on the one shared toolbar** (UI-31,
  `prds/grid-standard-plan.md`; converted 12-14-26, on a branch until the
  coordinator's release), except the Feedback tab, which is
  `frontend/shared/feedback.js`'s. `app.js` declares each grid's filters and
  writes no filter control, count, search or nothing-found message of its
  own; every grid's `CBMGrid.enhance` gives `toolbar`.
  - **The roster** declares Status (several values), Record and Type (one
    each), tested in the browser; its choices come from the roster, and Type
    also offers every type the CRM has. Its own actions (Login faults,
    Update Mentor Status, Email Setup, Refresh) are the toolbar's `actions`.
    Who is signed in and Sign out moved to the page's header corner, as in
    Client Administration. Blank client counts are said in the list's notice
    line, no longer on the count.
  - **Update Mentor Status results** and **the Ambassador tab** have no
    filter: the count, the search (`bar.prune` over the rows drawn) and
    Options ▾.
  - **Login faults** declares one filter, Acknowledged (Yes or No), tested
    in the browser on the state every fault already carries.
  - **Documents** has no filter and no search. **Include archived** is an
    item of Options ▾ (GS7), ticked while on, and asks the server again
    (`mdocArchived`); Upload document is the toolbar's action.
  - **The History tab** is the shared History panel, which declares When
    (steps, never typed dates), Person and Kind of change, with a search,
    remembered under `mentoradmin.history`.
- **Every change is in the action history** (v0.304.0, mentor login
  integrity step 1): the save, teams, documents and each mentor the status
  sweep changed. The stream note on the profile names what changed, never
  the values or a file name — a mentor reads their own profile's stream;
  before and after go only to `CActionLog`. `reconcile_user_links` returns
  what it wrote so the login links it changes are visible.
- **`LOGIN_REPAIR_GUARDS`** (v0.305.0, step 2, off by default): every path
  that copies a login between a mentor profile and its Contact goes
  through `core/login_guard.py` — `reconcile_user_links`, provisioning's
  login reuse, the nightly clean-up's Phase A and My Mentor Profile's
  heal-on-access. A new path that copies a login must use it too.
- **The CBM email lock** (v0.306.0, step 3; permanent, with no switch, since
  topic 149, ruling TP3 — `CBM_EMAIL_LOCK` is removed and a stored override
  for it is ignored): with a login the CBM email field shows the login's
  user name, read-only; the server refuses a change before any write.
  Before a login, `_check_cbm_email_change` accepts only a free address on
  the chapter's domain, in lower case. Never bring the switch back.
- **Login faults** (v0.307.0–v0.309.0, step 4): the daily check lives in
  `integrity/` (the worker runs it; `scripts/integrity_report.py` reads
  it). With `INTEGRITY_DIGEST` on, this app shows the **Login faults**
  list (`/integrity/faults`, Acknowledge with a required note, recorded
  in `CActionLog` only — never a stream note) and answers the digest's
  deep links `?mentor=<id>` and `?faults=1`. Do not repair a fault here
  that the plan's § 6 says to repair in the CRM.
- **The History tab** (v0.311.0, step 5a, `RECORD_HISTORY_TAB`): the
  engine is `core/history.py`, the panel `frontend/shared/history.js`,
  shared by every History-tab application and the activity page. It merges
  `CActionLog` (read under the key) with the CRM's Create, Update and
  Assign notes (as the user, never Post), folding a note into the action
  row with the same person (by name — `CActionLog` keeps no actor id), the
  same minute and only fields that row moved. **For a note to fold, record
  the fields an action moves in `details["fields"]`** — a new action that
  writes tracked fields without them shows its CRM note as "In the CRM
  directly". `_same_value` is `history.same_value`.
- **The Feedback tab** (feedback surveys, phases 8 and 9,
  `FEEDBACK_SURVEYS`): every response about the mentor's engagements, read
  as the staff member; **Mark follow-up done** with a required note
  (action-logged, old and new values); a mentoring or evaluation survey sent
  by hand from the shared mailbox, through **Send feedback survey**: the same
  pop-up and the same flow as a mentor's own (`feedback/flow.py`, rulings FS1
  to FS5, 12-14-26), with no personal note; and the list of every survey
  sent for the mentor's engagements, with **Send a reminder** and **Cancel
  the survey**. Staff keep the figures. A follow-up alert links
  `?mentor=<id>&tab=feedback&response=<id>`. Detail in `feedback/CLAUDE.md`.
- **The designed View screen** (UI-25, `UI_PILOT`, v0.462.0; approved by
  Doug 12-13-26, its header redrawn at his review the same day). Declared in
  `mentoradmin/views.py` (`MENTOR_VIEW`, covered by
  `scripts/check_view_fields.py`) and built by `views.load_view` /
  `build_view`, which Client Administration's mentor pop-up shares. The
  record opens on **Details**: the photo, the name, Status as the coloured
  word, Type, "5 of 5 clients" and Accepting new clients; anything needing
  attention under the name (incomplete record, dues unpaid or overdue, a
  current pause); then three columns with almost no labels — chapter and
  personal email, phone, LinkedIn profile; home address, birthday, spouse
  (the last two read from the linked Contact); personal interests (the
  profile's `description`). Groups, in reading order, drawn denser than the
  Contact and Company screens (`compact`):
  - **Mentor Status** (Doug, 12-25-26, #173: these and no others): Status,
    Type, Accepting new clients, Active clients and Max active clients (two
    plain numbers, no bar; the application's own count), Last client assigned,
    Pause date (one line), Status notes — *Always shown*.
  - **Client Preferences** (#173): Preferred stages and Client preference
    notes — *Always shown*, so an empty one reads "Not set"; left out for a
    member who does not mentor. **Client preference notes**
    (`CMentorProfile.clientPreferences`, Doug's ruling 12-13-26) is what the
    mentor wrote in My Profile for the Client Administration team: plain
    text, its line breaks kept, read-only here (the pattern of the other
    fields a mentor enters in My Profile and the CRM may not have yet:
    `VIEW_EXTRAS`, feature-detected). It is not in `EDITABLE_FIELDS`. No
    member-facing page reads it: `directory.service.STAFF_ONLY_FIELDS`.
  - **Expertise:** Areas of expertise and Industry experience *Always*; the
    rest *Shown when filled*.
  - **Joining and compliance:** Joined, Agreements (one line), Training,
    Dues (one line), Record check, Public profile *Always*; Background check,
    Employment status, How they heard about us, Onboarding notes *Shown when
    filled*; Felony conviction only when yes.
  - **Application outcome**, **Departure** (one line), **About them** (full
    width), **Files** (the résumé) — *Shown when filled*.
  - **Mentor Settings** (#173), directly above Record: Meeting provider, Zoom
    personal room — *Shown when filled*.
  - **Record:** Sessions as one line, the Contact, the Login, then the bookkeeping, muted.
  Left out on purpose, with the reason in `views.py`: the name and photo
  (the header), the Contact mirror fields, the CRM's computed capacity, teams,
  assigned users and the engagements link. **Edit** opens a pop-up of the
  form's own fields in the same order (Name; Contact and personal; Mentor
  Status; Expertise; Joining and compliance; Departure; About them; Permission
  teams), saved by the same Save — the fields stay inside `#editForm`, which
  Save reads. Birthday and spouse are not in it: they are edited on the
  Contact or in My Mentor Profile.
- **Mentor Administration never creates a member** (Doug, 12-14-26; *Add a
  member* and the switch `MEMBER_ADD` were removed that day). Every member of
  any kind, mentoring or not, joins through the public registration form (the
  volunteer form), where they accept the terms and are reviewed; this
  application then edits the profile and provisions the mailbox and the
  sign-in. Do not add a staff screen, here or elsewhere, that makes a Contact
  and a mentor profile; `tests/test_mentoradmin_member.py` fails on one here.
  What stays for members: the Type (Mentor or Member, `core/member_kinds.py`),
  the Contact's type following a change of Type (`swap_contact_member_type`),
  and the sign-in window naming a member as a member (`person_word`).
- **No account is ever created by hand, not in an application screen and
  not in the CRM** (Doug, 12-14-26; User Administration's *New Account* was
  removed that day). A person's sign-in is made by Mentor Administration's
  provisioning when they are approved after registering through the
  registration form. An account that is not a person (an API user, a system
  account) is created only by a deployment script or an update script kept in
  this repository, run with a dry run first; the script is the record of why
  the account exists (patterns: `scripts/rehearsal/apply_api_half.py`,
  `scripts/migrate_training_help_user.py`; detail in `users/CLAUDE.md`).
  `provision_mentor_user_steps` is therefore the only place the applications
  create a person's sign-in (at Approved or Active, as the dedicated
  administrator account); it uses nothing of `users/` but
  `users.contact_link.copy_on_save`.
- Functional reference for staff: `mentor-administration.md`.

## The linked Contact's emails, phones, postal addresses and companies (#136, task 8)

Behind `CONTACT_DETAILS`, and only where the CRM has the Contact Detail record type; the record's `contactLists` says so. Off, the form is as it was. The lists, labels, actions, words and endpoints are `core/contact_detail_lists.py`'s; the page script is the one shared piece, `frontend/shared/contact-details.js`. Never write a second set here.

- **The form** leaves out Email, Phone and the four address boxes (`CONTACT_LIST_FIELDS` in `app.js`) and draws the Contact's four lists in their place: under the Contact tab's boxes, or, with the designed View screen, in the Edit pop-up's section *Emails, phones, postal addresses and companies*. An action's pop-up never opens over the Edit pop-up: the Edit pop-up steps aside, keeping what was typed, and comes back.
- **The View screen** (`views._contact_details`, `details=True` on `MENTOR_VIEW`; Client Administration's mentor pop-up shares it): in the header, the other current emails, phones and addresses follow the personal email, the phone and the home address, each tagged with its label; a **Companies** group and a **History** group (ended entries, as text with their dates) come before Record. The chapter email (`cbmEmail`) is the profile's field and is not one of the entries.
- **Endpoints**: `GET|POST /mentors/{mentor_id}/contactdetails`, `PUT|DELETE …/{entry_id}`, `POST …/{entry_id}/replace|end|primary`, `GET …/contactdetails/companies`, `GET …/{entry_id}/records`. The page names the mentor; `service.contact_of` finds the Contact. Remove is for a staff administrator and says so.
- **History**: every action is recorded on the mentor profile through `_record`, with old and new values in `details["fields"]`; the stream note names what was done, never a value.
- **A save that still sends an email, phone or address** (`update_mentor`) goes through the engine (`save_single_values`): a changed value is a Replace, the old one kept as ended.
- **Ending a company asks about that company's records** (task 5's rule): the page passes `companyRecords`.

## Feedback figures (#124, task 4)

The Analytics Feedback page drawn inside Mentor Administration (Doug's rulings AA2, AA3 and AA4, 12-19-26; `prds/124-analytics-access-plan.md`), behind `HOSTED_FIGURES` and feedback surveys. The server decides everything shown: `analytics/hosts.py`, host `mentoradmin`, gated by `MENTOR_ADMIN_ALLOWED_TEAMS`, never the Analytics view team. Never add a second way to these figures here.

- **The button**, *Feedback figures*, is one of the roster toolbar's page actions (`#rosterActions`). `/session` sends `hostedFigures`; the button is left out while it or `feedbackEnabled` is false (UI-8's switched-off exception).
- **The page** is `frontend/figures.html`, in the same tab: `CBMHostedPage.mount(el, {host: "mentoradmin", page: "feedback"})` (`frontend/shared/hosted-page.js`) draws the date range, Refresh, the panels, drill-downs and downloads. Seven panels: *By mentor* is there (AA3), *By event* is not (its Visible to). It writes no figure of its own.
- **Back**, "← Back to Mentors", uses the browser's Back where the roster opened the page, else opens the roster. The roster's filters and sort are the toolbar's own memory; its search and scroll are kept in `sessionStorage` (`mentoradmin.rosterReturn`) for the one return (`openFigures` / `restoreRoster` in `app.js`).
- Local copy: `scripts/dev/hosted_mentoradmin_preview.py`. Tests: `tests/test_hosted_mentoradmin.py`.

## Training mentors (#146, task 1)

Behind `TRAINING_MENTORS` (System Settings → Platform → Training sandbox, off by default), acting only while `SANDBOX_ADDRESS_DOMAIN` is also set (`prds/146-training-mentors-plan.md`, rulings TM1 to TM4). A mentor whose linked Contact's email is on the sandbox domain is a **training mentor**; `core.sandbox_addresses.is_training_mentor` is the one rule, never re-decided here. For a training mentor provisioning makes no Google lookup, create or group step: at Accepted-Provisional the address is reserved as firstname.lastname@ the sandbox domain (unique, through `_reserve_cbm_email(domain=…)`; one already set is kept), stored at once, and the status still moves to Provisional; at Approved or Active the login is created with `sendAccessInfo` false and no password set or shown. The window, Update Mentor Status (`trainingMentor`, mailbox and group status `training`, left out of the banner), the History summaries and User Administration's account view use the TM3 wording word for word; the tests in `tests/test_mentoradmin.py` under *training mentors* pin it. Off, or with the domain empty, every path is as before.

`get_mentor` carries `trainingMentor` (from `core.sandbox_addresses.is_training_mentor`), which the set-up window's title, its banner and its still-working line read (#146).

## The Resources tab (#158, task 8)

What this member opened in Resources, read only (ruling RS21): `GET /mentors/{mentor_id}/resources`, 404 unless `resources.client.offered`. The central system keeps the record by the member's user id, so the route reads the login of the profile as the staff member; a member with no sign-in has opened nothing, and the tab says so. Drawn by `/resources/links.js` (`CBMResourceLinks.opened`), a grid on the shared toolbar with no filter. Detail: `resources/CLAUDE.md`.

## Teams chosen before approval (#130, task 2)

Behind `MEMBER_REGISTRATION`, read per request (`prds/130-member-registration-plan.md`, rulings MR4 to MR6, decisions D1 to D3 and D6). Off, everything here is as it was and a stored choice is ignored. `registration_store.for_request` answers None while it is off, and the service functions take the store as `registration=`; None is the old behaviour. Never read the switch a second way in the provisioning code.

- **The Permission teams control** works before a sign-in exists. The choice is kept in the application database (`member_team_choice`, one row per profile), never in the CRM. A mentor with no choice is shown with the Mentor Team ticked, because that is what approval gives; saving with none ticked deletes the choice.
- **Approval.** A save that puts a Member at `Approved` or `Active`, with no sign-in and no teams chosen, is refused before any write (`MemberTeamsRequired`, HTTP 400, `X-CBM-Refusal: member-teams`). The page also refuses to approve while ticked teams are unsaved. `/provision` refuses the same Member before the mailbox step.
- **Provisioning** creates the sign-in on exactly the chosen teams, the first being the default team, and deletes the choice once the sign-in is linked. A sign-in that already exists, found by its user name, gains the chosen teams, never loses one and keeps its default team (`_add_user_teams`; the coordinator, 12-22-26); when its teams cannot be read, nothing is written and the run stops. A choice that cannot be read, or that names a team no longer in the CRM, stops the run with nothing created: teams are never given on a guess.
- **History.** Choosing teams is *Teams Changed* with `details["fields"]["teamsChosenBeforeApproval"]`; the stream note names no team. The provisioning row carries `details["fields"]["permissionTeams"]`.
- **A Member's record**: completeness does not ask for the ethics agreement (D3), and the Agreements line counts Terms alone; `mentoringWhyInterested` is the first group, *About this applicant*, on the View screen and has that label in the form; `appliedToMentor` (`member_applied_to_mentor`, written by the plan's task 3) shows "Applied to mentor on …, submission …" under the name.
- Local copy: `scripts/dev/member_teams_preview.py` (`--off`, `--tabs`). Tests: `tests/test_mentoradmin_member_teams.py`.
- **Who has accepted the terms at sign-in** (#177, TS6; while `TERMS_AT_SIGN_IN` is on): the roster's filter *Terms accepted* and the day after *Agreements*. Read as the provisioning administrator, because no staff role reads the User records. Decided by `core/terms.py` alone (`everyone`, `of_profile`), never here; off, nothing on the screen changes. An answer that cannot be read is said in words, never shown as *No*.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.25 | 01-01-27 13:06 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | Who has accepted the terms (#177, task 4). |
| 1.24 | 12-31-26 14:15 | Claude (Claude Code, finishing session 149) | The temporary password with `TEMP_PASSWORD_EMAIL` on and off; the rule on mailbox creation reworded (#149, task 5). |
| 1.23 | 12-25-26 14:03 | Claude (Claude Code, coordinator) | The mentor's screen: Mentor Status, Client Preferences and Mentor Settings (Doug, 12-25-26, #173). |
| 1.22 | 12-24-26 01:02 | Claude (Claude Code, helper 158-client-link) | The Resources tab (#158, task 8). |
| 1.21 | 12-22-26 10:30 | Claude (Claude Code, helper 150-sitting-faults) | Where `TRAINING_MENTORS` is on System Settings; no page here names Cleveland's email domain (#150). |
| 1.20 | 12-22-26 09:38 | Claude (Claude Code, helper 130-registration-teams) | Teams chosen before approval, a Member's completeness and record (#130, task 2). |
| 1.19 | 12-21-26 11:30 | Claude (Claude Code, helper 149-lock) | The CBM email lock is permanent; `CBM_EMAIL_LOCK` removed (#149, task 2, ruling TP3). |
| 1.18 | 12-21-26 01:27 | Claude (Claude Code, helper 000-release-0.508.2) | Training mentors: `get_mentor` carries `trainingMentor`, read by the set-up window's title, banner and still-working line (#146). |
| 1.17 | 12-20-26 23:13 | Claude (Claude Code, helper 146-training-mentors-mentoradmin) | Training mentors: no Google account, no welcome email, the TM3 wording (#146, task 1). |
| 1.16 | 12-19-26 10:59 | Claude (Claude Code, helper 124-mentoradmin-figures) | Feedback figures: the Feedback page in Mentor Administration (#124, task 4). |
| 1.15 | 12-15-26 03:25 | Claude (Claude Code) | The linked Contact's emails, phones, postal addresses and companies as lists, from the engine (#136, task 8). |
| 1.14 | 12-14-26 21:49 | Claude (Claude Code) | Provisioning: a slow CRM during the login create is checked by user name before it is a failure; every ending of a run that made the mailbox carries its temporary password; a failed existing-login read creates nothing (#118). |
| 1.13 | 12-14-26 02:45 | Claude (Claude Code) | The Feedback tab's send goes through the shared pop-up, renamed Send feedback survey; the list of surveys sent (rulings FS1 to FS5). |
| 1.12 | 12-14-26 02:33 | Claude (Claude Code) | Every grid but the Feedback tab on the shared toolbar and filter panel (the grid standard, rulings GS1 to GS11): the roster, Update Mentor Status results, Login faults, Documents, the Ambassador tab and the History tab. Written on its branch; renumber at the merge if 1.12 is taken. |
| 1.11 | 12-14-26 01:30 | Claude (Claude Code) | Provisioning is the only place a person's sign-in is made; no account is ever created by hand, in an application or in the CRM (Doug's rulings 12-14-26). |
| 1.10 | 12-14-26 00:50 | Claude (Claude Code) | Mentor Administration never creates a member: *Add a member* and `MEMBER_ADD` removed (Doug's decision 12-14-26). |
| 1.9 | 12-14-26 00:05 | Claude (Claude Code) | Client preferences on the View screen, read-only (Doug's ruling 12-13-26, F3). |
| 1.8 | 12-13-26 15:05 | Claude (Claude Code) | The designed View screen (v0.462.0, UI-25). |
| 1.7 | 11-20-26 02:20 | Claude (Claude Code) | The Feedback tab (feedback surveys, phases 8 and 9). |
| 1.6 | 11-06-26 02:16 | Claude (Claude Code) | The History tab (v0.311.0). |
| 1.5 | 11-05-26 22:49 | Claude (Claude Code) | The login fault list (v0.308.0). |
| 1.4 | 11-05-26 18:05 | Claude (Claude Code) | The CBM email lock (v0.306.0). |
| 1.3 | 11-05-26 17:41 | Claude (Claude Code) | The login repair guards (v0.305.0). |
| 1.2 | 11-05-26 17:24 | Claude (Claude Code) | Every change in the action history (v0.304.0). |
| 1.1 | 10-28-26 20:45 | Claude (Claude Code) | The three grids on the shared grid (v0.297.0). |
| 1.0 | 10-20-26 17:30 | Claude (Claude Code) | Created from the root `CLAUDE.md` section, word for word (Doug's approval 10-20-26). |
