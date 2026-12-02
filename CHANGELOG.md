# Changelog

All notable changes to **cbm-client-intake**. Versions are the value reported by
`/healthz` and the page footer (sourced from `pyproject.toml`), and double as the
deploy marker on App Platform.


## [0.366.4] — 2026-12-02

**fix(integrations): the Google setup's shared drive button keeps a drive
already saved** (Integrations tab phase 11, Doug's option A, 12-02-26). The
button looked only for a drive named after the chapter's acronym ("BMA
Documents") and created one when none had that name. The Business Mentors
Association's drive is "Business Mentors Association Documents", and the
step has only the button, so walking the Google setup would have created an
empty drive and saved its ID over the real one. Now, when a shared drive ID
is saved and Google still has that drive (read as the delegated admin with
`useDomainAdminAccess`, since the admin need not be a member), the button
keeps it, creates nothing, and makes sure the service account is a member;
otherwise it finds or creates by name as before
(`integrations/actions._saved_drive`). The step's wording in guide step
10.5's `wizard:` text says so. Two tests in
`tests/test_integration_actions.py`. The keep path is proved only with fakes
until section 6 of the live review runs.

## [0.366.3] — 2026-12-02

**fix(setup): System Settings names the signed-in administrator** (found in
the Integrations tab phase 11 live review, Doug's option A, 12-02-26). The
header read "Signed in as" with no name since the page was built in
v0.190.0: nothing ever filled it, and the corner showed only because its
`display:flex` overrides `[hidden]`. `GET /setup/api/settings` now carries
`user.name` (the session's name, else its username), and the page writes it
into the header. The corner stays visible on every view, so Sign out is
always offered. Test in `tests/test_system_settings.py`.

## [0.366.2] — 2026-12-02

**fix(courses): a help answer's bold and code marks are drawn, not shown as
asterisks and backticks.** Found before stop 5 by one real question on the
Business Mentors Association's system (step 1.1, answered in 14 seconds):
Claude marks the things to click in **bold** and addresses in `code`, and
the panel showed the marks. The answer is escaped first, then only those
two marks become markup (`helpAnswer` in `courses/frontend/assets/course.js`).

## [0.366.1] — 2026-12-02

**fix(setup): a passing integration test reads Set up, whatever step the
setup dialog was left on** (Integrations tab phase 11, Doug's option A,
12-02-26). The Business Mentors Association's Zoom Meetings sub-tab read
*Setup not finished* with a Setup button although its test passed: on
11-18-26 its setup had stopped on the last step, "Turn Zoom Meetings on?",
holding the failure "The integration test does not pass yet", and the
status screen trusted that stored step over the passing test. A passing
test means the setup was completed (the rule `integrations/wizard.completed`
already applied), so the status screen now reads *Set up* with Test
Integration; the state *Setup not finished* is removed
(`setup/frontend/app.js` `integrationState`). `SYSTEM-SETTINGS-SETUP.md`
§ 8.3 revision 1.9; `tests/test_integration_status_screen.py` updated.

## [0.366.0] — 2026-12-02

**feat(courses): I need help on every course step** (training application
phase 5, rulings TR11 and TR12, decisions 13 to 15, plan § 5.6; dark behind
`TRAINING_HELP`). Every step of a course page has an **I need help** button.
It opens a side panel beside the step, never over it (the course gives up the
panel's width while it is open), which keeps that step as its subject until
the trainee ticks it or asks about another step, and says before the first
question that questions are kept and read by the report team. The button is
never hidden or disabled: switched off, without its CRM address or key, or
with the month's budget spent, it says help is unavailable and to ask the
trainer.

- **The agent** (`courses/helpagent.py`, `POST /api/courses/{course}/help`):
  Claude (`TRAINING_HELP_MODEL`, `claude-opus-5-5`, decided at stop 5a) reads
  the course with the step named, the guides its `course.yaml` lists under
  `guides:` (repository files only, decided at stop 5a; the evaluation course
  now lists `business-evaluation-guide.md`), and searches and reads the
  training system's records through the **read-only API user** of decision 15,
  never the application's own key. It is told the trainee's initials, so it
  looks for their own records first. Fifteen record types only, plain fields
  only; every email address and telephone number is masked, because the
  Association's CRM also holds real people's addresses. No secret's value and
  no training sign-in password reaches it or the answer. One answer stops
  itself at $1.00 or 80 seconds.
- **The budget** (`TRAINING_HELP_MONTHLY_BUDGET`, $25): each call's cost is
  kept and the month's total is checked before the next call.
- **TR12**: each question and answer is kept in `training_help` (migration
  `0055_training_help`) with course, revision and step, never the person, and
  shown on the training report under its step, newest first
  (`GET /api/courses/report/help`). The table outlives the sandbox reset.
- **Settings** (Features): Training help, Training help monthly budget,
  Training help model, Training system CRM address, Training system read-only
  API key (secret).
- **CRM, the Association only**: role *Training Help Read Role* (read all on
  the fifteen record types, nothing else) and API user `traininghelp`,
  applied and verified 12-02-26 by `scripts/migrate_training_help_user.py`
  (handoff `training-help-api-user-crm-handoff.md`): engagements read, Action
  Log refused, creating a Company refused.
- Tests: `tests/test_courses_help.py` (16).

## [0.365.1] — 2026-12-02

**fix(integrations): the Zoom Meetings attendance check passes over a past
meeting Zoom says does not exist** (Integrations tab phase 11, Doug's option
A, 12-02-26). The check took only the host's latest past meeting; Zoom
answered its participant report with HTTP 404, code 3001 ("Meeting does not
exist": never started, or deleted), so the Business Mentors Association's
Zoom Meetings test failed every night from 11-18-26 while every other check
passed. It now tries up to five past meetings
(`integrations/checks/zoom_meetings.PAST_MEETINGS_TRIED`) and reads the
first one with a report; when none has one it is skipped, in words, never
failed. A missing scope, or any other refusal (a 404 with another code
included), still fails. Three tests in `tests/test_zoom_split.py`.

## [0.365.0] — 2026-12-02

**feat(courses): mentor onboarding ticks the mentor profile's Training
completed box** (training application phase 4, TR10, plan § 5.5). A course
marked `onboarding: mentor` in its `course.yaml` counts toward the box.
After a completion, when every mentor onboarding course this deployment
offers is completed at its current significant revision (hidden courses do
not count), and the member has a `CMentorProfile` (found by its assigned
user, matched in Python), the application writes `trainingCompleted = true`
and `trainingCompletionDate` (today in chapter time) under the org-wide key,
reads the record back, and records the change in the action log with its
old and new values as *System: Training courses* (`Training Completed
Ticked`), so Mentor Administration's History tab shows it as the
application's. It only ever sets the box, never clears it. Best effort
(`courses/onboarding.py`): a refused write, or one the CRM accepted and did
not store, is said in words on the completion screen, kept in
`training_onboarding_write` and tried again at the member's next completion
of any course; a profile that is gone (404) is stated as a fact and never
retried. Feature-detected: the tick stays dark where either field is missing
or Read-only, and where there is no CRM. The completion screen shows the
outcome under the completed banner. New test course
`training/onboarding-test/` (two steps, one checkpoint, 1.0), the only
onboarding course; **it must be in `TRAINING_HIDDEN_COURSES` on every
deployment but the Association before Training courses is switched on
anywhere else**, beside `reminder-test`. No migration (the table came with
`0054_training_courses`). Still behind `TRAINING_COURSES`.

## [0.364.2] — 2026-12-02

**fix(courses): the training report leaves out every sign-in on the Sandbox
address domain.** Found at stop 3 on the Association (12-02-26): the report
left out only the training sign-ins named in System Settings, one per role,
so ten other training and invented sign-ins on `bma.test` stood among the
chapter's real members. Doug chose the recommendation: a sign-in whose
username is on the *Sandbox address domain* (or a subdomain of it) is left
out too, completions included (`courses/service.left_out`). The setting is
empty everywhere but the Association, so nothing changes elsewhere. Stop 3
passed the same night: Doug Bower's row read *Completed 2.0 on 12-02-26*
with the answer stored, and Joe Mentor, Kitty Cat and Mentor Admin were not
listed.

## [0.364.1] — 2026-11-21

**docs(ambassador): the overview, the user guide and the demo course.**
Doug asked (11-21-26) for a functional overview, a user guide and a demo
script test users can run as a page (decisions AM8 to AM10). New:
`ambassador-program-overview.md`, for program leaders and the board; the
user guide `ambassador-program.md`, rewritten in three parts (members, the
program team, administrators); and the course `training/ambassador-course/`
(`/courses/ambassador-demo`, 25 minutes, draft 0.1): a member logs a shared
post, a known contact and a referral with follow-up, corrects a report; the
program team marks the follow-up done and reads the figures; the member
sees the answer. The Ambassador Activity page carries the Training button.
The course needs a training sign-in for the role *Ambassador program team*
in System Settings. Neither document is published to the docs site yet.

## [0.364.0] — 2026-11-21

**feat(courses): Needs you's Course rows and the training report**
(training application phase 3, `prds/training-app-plan.md` TR5, TR6,
§ 5.3, § 5.4; dark behind `TRAINING_COURSES`).

- **Needs you** (`HOME_V2`) gains a seventh kind, **Course** (green), last
  in the order: "Course due: <name>", with its length, or "Due again,
  revision N.M" and the change log entry. The rows come from
  `courses/service.due_courses`, the reminder bar's own rule across every
  application the member can open, never re-decided in the portal. A click
  opens the course page in the tab the reminder uses. Dismissing or
  completing the course clears the row. Switch off or no database: no rows;
  a failed read is named in `unavailable` as `courses`.
- **The training report**, `/courses/report`, gated by the new setting
  **`TRAINING_REPORT_ALLOWED_TEAMS`** (default Mentor Administration Team;
  administrators always pass; Team gates on `/setup`). A course picker, a
  counts line whose counts filter the grid, one shared grid (name, teams,
  status, last activity, Answers) and a split pane with one person's
  checkpoint answers, the question small and grey, the answer dark in a
  tinted box: each completion with the answers copied in, newest first,
  then the answers saved so far. Read only.
- **Who is listed** (decision 10): Chapter News's member rule
  (`news.service.members`, which now also says whether a member is an
  administrator), kept to those who can open one of the course's
  applications by the portal's rule, less the `TRAINING_SIGNINS` usernames.
  A person with a completion who no longer takes the course stays, marked
  (announced at stop 3a).
- **Statuses**: Completed N.M on date; Dismissed (with progress, if any);
  In progress, x of y; Due again; Not started.
- **Download** (Doug's option B at stop 3a, 11-21-26): a CSV file,
  `training-<course>-<MM-DD-YY>.csv`, of the grid's statuses under the
  active filter. Never the answers. Cells a spreadsheet would read as a
  formula are quoted.
- **The link**: the member's course list (`/courses/`) shows *Training
  report* to those who pass the gate (`GET /api/courses/mine` gives
  `reportAllowed`).
- `CourseStore.course_records` reads one course for everyone. No
  migration. No CRM change.

## [0.363.1] — 2026-11-21

**test(training): the reminder test course at revision 2.0.** Stop 2,
section 5: a significant revision makes the course due again for those who
dismissed it at 1.0, and the returning reminder shows the 2.0 change log
entry. Sections 1 to 4 of stop 2 passed on the Association (Doug, 11-21-26).

## [0.363.0] — 2026-11-21

**feat(courses): the Training button and the course reminder** (training
application phase 2, `prds/training-app-plan.md` § 5.1; dark behind
`TRAINING_COURSES`). Every application a course lists now loads
`frontend/shared/training.js` right after `textsize.js`:

- **The Training button** sits in the header beside *Signed in as* in
  Client Administration and Client Management. Mentor Administration's
  header gains a right-hand corner for it, so it shows on the list and on
  an open mentor alike (Doug's option A, 11-21-26). It opens
  `/courses/?app=<route>` in its own named tab. It is drawn only where a
  course lists the application; with the switch off, signed out or no
  database, nothing is drawn.
- **The reminder bar** sits under the header for each course that is due:
  the course's name and length, **Start** or **Continue**, and **Don't
  remind me again**. It is in the page's flow, so it never covers a control.
  A course due again after a significant revision says so and shows that
  revision's change log entry.
- **Due** (plan § 6) is computed by `courses/service.due`: the member can
  take the course, it is not hidden, it is at 1.0 or later, and it has no
  completion and no dismissal at the current significant revision.
  `GET /api/courses/mine` gives each course its `reminder` and the member's
  id.
- **`POST /api/courses/{course}/dismiss`** writes `training_dismissal` at
  the current significant revision, with the same-person check every save
  carries. The dismissal belongs to the course, so it clears the reminder in
  every application the course lists, and in other open tabs of the same
  browser at once.
- **A test course, `training/reminder-test/`** (revision 1.0), is listed in
  all three applications for stop 2. Hide it on every other deployment with
  `TRAINING_HIDDEN_COURSES=reminder-test`.

A test fails when a course lists an application whose page does not load
`training.js` or has no slot in its header.

**fix(courses): a course save is never recorded for another person.** Found
at stop 1 on the Association, 11-21-26: Doug's 40 saves all answered 200,
yet Complete course listed 25 steps missing. The browser had signed in to
the exercises as Kitty Cat, then Joe Mentor, then Mentor Admin, and on the
Association the course page and the exercises are the same site, so each
save went in as whoever was signed in last (the web log's sign-ins at 17:41,
17:47 and 17:57 UTC match the split exactly). Every save and Complete course
now carry the person the page was opened for, and the server answers 409,
writing nothing, when the browser's sign-in is someone else; the page names
both people and offers a reload. A page loaded before this release is
refused the same way and asked to reload. The evaluation course (revision
0.4) tells the trainee to keep the course in a normal window and every
exercise in a private one.

## [0.362.1] — 2026-11-21

**fix(email): Cancel closes the email window.** Found by Doug in Client
Administration (11-21-26): after Assign, the email to the mentor opens with
the MentorAssignmentNotice template, and Cancel seemed to do nothing. It
showed one small line of text at the far left, "Discard this draft?", with
two choices that did not look like buttons, and a second Cancel did nothing.
The shared email window (`frontend/shared/quickmail.js`, every quick-compose
in the staff applications) now:

- closes at once on Cancel (or Escape) when the email is as it opened,
  template included, and keeps no draft of it;
- asks before discarding an email that was changed, with **Discard draft**
  and **Keep writing** as real buttons, and discards on a second Cancel.

Checked with real clicks on a local page with the server calls stubbed.

## [0.362.0] — 2026-11-21

**feat(courses): the training application, phase 1 — the course page.**
`prds/training-app-plan.md` § 7, dark behind `TRAINING_COURSES` (off). A
course is a folder under `training/` with its Markdown and a `course.yaml`
(id, title, minutes, applications); the application reads them once per
process, and the revision comes from the Markdown's `Last Updated` line
only. The new `courses/` package serves `/courses/` (the member's list,
`?app=<route>` first) and `/courses/{course}`: a tick box per step and a text
box per checkpoint, each saved as it is made, a progress count in a sticky
bar, collapse-and-scroll to the next open item, and **Complete course**,
which names the steps not ticked and the checkpoints not answered, then
records the completion with the answers copied in. A member may take a
course when they can open one of its applications (the portal's own rule);
any other course answers 404 like an unknown one. A minor revision keeps
ticks; ticks from an earlier significant revision are cleared, and the page
says so. The Markdown reader moved from `scripts/build_runbook.py` into
`courses/render.py`; the script imports it and makes a byte-identical page
from the same Markdown. Tokens `{{training_url}}` and `{{signin:<role>}}`:
the course page fills in the address and the sign-ins, the script's public
page prints the role's name only. Settings: `TRAINING_COURSES`,
`TRAINING_SYSTEM_URL`, `TRAINING_SIGNINS` (secret; `role | username |
password`, entries separated by semicolons) and `TRAINING_HIDDEN_COURSES`.
Migration `0054_training_courses` (0053 was taken by the Ambassador
report): `training_progress`, `training_completion`, `training_dismissal`
and `training_onboarding_write`, kept by the sandbox reset because they are
real people's records. The evaluation demo becomes the first course
(revision 0.3, still a draft): its `course.yaml`, the tokens, and each
checkpoint worded as something to type.

## [0.361.0] — 2026-11-21

**feat(portal): the portal signs in through the shared sign-in box.** The
last part of decision AM1 (Ambassador Program PRD § 3.1; Doug, 11-21-26:
"build it now as one shot"). The portal's own sign-in and reset screens are
gone from `portal/frontend/index.html`; `frontend/shared/signin.js` draws
both, as it already does on the Ambassador pages, so a change to sign-in is
made once. Nothing a member sees or does changes: the same fields, Show
button (out of the tab order, never sticky), "Forgot your password?" and
messages; the fields keep the ids and names `username` and `password`, so a
browser's saved password still matches; the sign-in reply still goes to the
portal's own entry step, so `/?next=` returns, the birthday greeting and the
new home page work as before. **Not behind a switch**: a push changes the
sign-in screen on every deployment at once.

## [0.360.2] — 2026-11-21

**fix(ambassador): Mark done and the review outcomes are stored.** Found by
Claude reading the Association's CRM after Doug's check, 11-21-26: Doug's
Mark done at 16:29:41 UTC reached the CRM (the action log has it, the
record names him as its last editor) but `followUpDone`, `followUpNote` and
`followUpBy` were not stored, nor was Lee Ortiz's review outcome. Doug's
account is also in the Mentor Team, so the Mentor Role's field rules
(mentors may not edit the follow-up fields or see the review fields) applied
to him, and the CRM dropped those fields while answering 200. Every write on
the review list now runs under the org-wide key, as the delivery does, with
the staff member named in the record and the action log; and each write is
read back, so a field that is still dropped shows a message instead of
passing silently.

## [0.360.1] — 2026-11-21

**fix(ambassador): the analytics page counts today's reports.** Found by
Doug's check on the Association 11-21-26: Active ambassadors and Activities
reported read zero with seven reports logged. The range filter asked the CRM
for activities *before* today's date, and on a date field the CRM's "before"
leaves the whole of that day out, so a report dated today was never counted.
The range is now bounded by the day before its start and the day after its
end; the session count uses exact instants. A figure computed before the fix
stays cached for up to an hour: the page's Refresh recomputes it.

## [0.360.0] — 2026-11-21

**feat(ambassador): the Ambassador Program, dark behind `AMBASSADOR_PROGRAM`.**
In place of the Google Form a volunteer proposed (Doug, 11-21-26; decisions
AM1 to AM7 in `prds/Ambassador Program/`). Members log how they spread the
word at `/ambassador/`, phone first, signing in on the page itself through
the new shared sign-in box (`frontend/shared/signin.js`). The email they type
fills in what the CRM already holds, read as the member; corrections stay on
the report. Each report is captured in `ambassador_report` (migration 0053)
before any CRM call and recorded by a resumable chain: an *Ambassador
Contact* session on every partner, funder and current engagement the contact
belongs to, with the manager or mentor emailed; a new potential client,
partner or funder created as a Prospect contact, company, lead (Lead Source
*Ambassador referral*) and, for a partner or funder, a starting profile,
credited by **Referred by**; anything else held for the program team's
review list at `/ambassador/review/`. The client intake form copies Referred
by onto the new engagement, and the partner and funder forms reuse a
referred starting profile. Follow-up requests email the program team and add
a Needs you row; Mark done emails the member. My activity with a 14-day
correction window; a read-only Ambassador tab in Mentor Administration; an
Ambassador Program page in Analytics. **Every count of sessions leaves
Ambassador Contact sessions out** (`core/session_kinds.py`: engagement
activation, the feedback milestone and closing check, the Analytics session
metrics, Needs you, the calendar), and a test fails on a new reader that
forgets. CRM: `crm-plans/ambassador.json`, `scripts/migrate_ambassador_roles.py`,
`ambassador-activity-crm-handoff.md` — applied nowhere yet. Settings: the
switch, two team gates, the free-mail domains, the correction window and the
delivery retry. Owed: `OPEN-ITEMS.md` #91.

## [0.359.4] — 2026-11-21

**fix(news): Chapter News is published by the marketing team.** Doug,
11-21-26: the default for System Settings → Team gates → *Chapter News —
publishers* (`NEWS_PUBLISH_ALLOWED_TEAMS`) is now **Marketing Admin Team**,
in place of System Management Team. Administrators still always publish. No
CRM change: publishers write under the org-wide key. A deployment that
stores its own value for the setting at `/setup` keeps that value; clear it
there to take the new default.

## [0.359.3] — 2026-11-21

**fix(feedback): no possessive of the organization's name.** Doug,
11-21-26: "{{org}}'s" read "Cleveland Business Mentors's". The three
surveys gain version 2 files whose score question reads "mentoring with
{{org}}", "the workshops and webinars from {{org}}" and "the free business
evaluation from {{org}}"; version 1 stays for the answers already given to
it on the Business Mentors Association's system. The emails (`feedback.v2`)
say "the staff of {org}". A test fails on the possessive.

## [0.359.2] — 2026-11-21

**fix(feedback): a follow-up marked done is in the action log, and a
training address is a recorded skip.** Both found in the combined check on
the Business Mentors Association's system, which closed phases 8 and 9
(`OPEN-ITEMS.md` #83).

- The action log's record link cannot name a Survey Response (its entity
  list is fixed), so every *Feedback Follow-up Done* entry was refused
  without a word. It now points at the response's engagement, else its
  event, else the mentor (`feedback/views.action_parent`), and names the
  response in its details.
- An automatic survey to an address on the Sandbox address domain is
  skipped with the reason "an invented training address" instead of being
  tried three times and failing (`feedback/sending.skip_reason`).

## [0.359.1] — 2026-11-21

**fix(feedback): a follow-up alert reaches the real team members, and a
failed one is retried hourly for a day.** Found in the combined check on
the Business Mentors Association's system (`OPEN-ITEMS.md` #83): the
Mentor Administration Team there includes invented training addresses (on
`bma.test`), and the Sandbox address guard refused the whole alert, so the
real member got nothing; the worker then retried it every minute.

- `feedback/alerts.deliverable` leaves out every address on the Sandbox
  address domain (logged) and sends to the rest; with no one left, the
  alert is recorded as skipped, never retried.
- A failed alert is tried again once an hour, for a day after its first
  try (`feedback/store.failed_alerts`); then it stays failed.

## [0.359.0] — 2026-11-21

**feat(news): View is a reading screen** (stop 3, the last, of
`prds/news-publisher-redesign-plan.md`).

- **The header**: the title, its status and importance, the summary, and
  Edit and Actions ▾ (Publish, Move back to draft, Duplicate as a new
  draft, Withdraw…). "← Back to news" or Escape returns to the grid, on
  the same row.
- **A strip of facts**: audience, when it was or goes live, when it
  expires, the button and its address, and who created and last changed
  it, when.
- **The item as members see it, opened**, beside **who has read it**: the
  count with a percentage and a bar, then the name lists; a draft says no
  member sees it yet, a withdrawn item says the counts have stopped.
- An action taken on the View screen redraws it and keeps its message
  there; the withdraw confirmation shows there too.
- `GET /news/api/items/{id}` now carries `createdByName` and
  `modifiedByName`.


## [0.358.1] — 2026-11-21

**fix(feedback): a shorter sweep interval takes effect at once.** Found in
the combined check on the Business Mentors Association's system
(`OPEN-ITEMS.md` #83): feedback surveys were switched on while the sweep
interval was still the default hour, the worker swept once, found no
moment on, and booked its next pass an hour out; setting the interval to a
minute did not move that booking, so the event moment switched on next
waited until a restart. The worker now keeps when the sweep last ran and
compares it with the interval in force on every pass
(`worker.feedback_sweep_due`, tested).

- `scripts/feedback_bma_attendee.py` and `./scripts/evaluation_bma.sh
  feedback-attendee`: one attendee on a past public event for the check
  (the CRM's own Create Event Registration form has no Event or Email
  field). Runs only against the Association's CRM.

## [0.358.0] — 2026-11-20

**feat(news): create and edit in one pop-up** (stop 2 of
`prds/news-publisher-redesign-plan.md`; ruling R1, Edit uses the same
pop-up as Create).

- **Create, Edit and Duplicate open one pop-up** nearly the size of the
  window: the form on the left in three sections — *What it says* (title
  and summary with character counts, the body), *Who and when* (audience
  as team chips with Every member, importance as three explained choices,
  publish and expiry dates), *Button* (text, address, Open this address) —
  and the member's preview on the right, Closed and Opened tabs.
- **Footer**: Cancel · Save draft · Publish (Move back to draft and Save
  changes for a published item). Every missing or mismatched input is named
  on Save, and the message goes when it is put right. A save closes the
  pop-up and returns to the grid with the row selected.
- **Closing with changes asks first**, in the pop-up (×, Cancel, Escape);
  Escape inside the editor's own link or image pop-up closes only that.
  The keyboard stays inside the pop-up while it is open.
- A withdrawn item cannot be edited; Edit says to duplicate it instead.
  Withdraw is in Actions only.
- **View** (until stop 3): the item as a member sees it, opened, with the
  read report, an Edit button and Back to news.


## [0.357.0] — 2026-11-20

**feat(news): the publishers' page opens on a standard grid** (stop 1 of
`prds/news-publisher-redesign-plan.md`, approved by Doug 11-20-26).

- **Toolbar as the Workspace Directories**: Filter with chips (left),
  search over title and summary (centre), Create · Edit · Actions ▾ (right).
- **Columns**: Title with its summary, Status, Importance, Audience,
  Publish at, Expires, Read (count and bar), Last changed — on the shared
  grid. A click selects; a double-click or Enter opens the item.
- **Shown status** adds Scheduled and Expired, worked out from the dates;
  the CRM is unchanged. Withdrawn is hidden by default; the filters are
  remembered in the browser.
- **Actions ▾**: View, Publish, Move back to draft, Duplicate as a new
  draft, Withdraw… (confirmed in the page), Send me a test digest. Every
  action that cannot apply says why; nothing is switched off.
- `GET /news/api/items` now carries each item's summary, for the search.
- Until stop 2, Create, Edit and View open the previous editor in place of
  the grid, and a save returns to the grid with the row selected.


## [0.356.5] — 2026-11-20

**fix(sessions): an invented training address gets a plain note, not
Google's raw error** (Doug's ruling 11-20-26, option A).

- **What happened**: on the Association's system, Joe Mentor
  (`joe.mentor@bma.test`) saved a Completed session with a next date, and the
  follow-up's calendar invitation failed with `invalid_grant: Invalid email
  or User ID` and the advice "open it and re-save to retry". `bma.test` has
  no Google accounts, so no retry could ever work.
- **`sessions/gcal._client_for_user`** now checks the mentor's mailbox
  against the Sandbox address domain (`core/sandbox_addresses.py`) before
  calling Google. A match returns `disabled` with `sandbox` and a `note`;
  the Client, Partner and Funder Management screens show "no calendar event:
  … is an invented training address (on bma.test) …" as a success, with no
  retry advice. The time picker's busy shading degrades quietly, as it does
  for a mentor with no mailbox.
- An empty setting (production, crm-test) changes nothing.


## [0.356.4] — 2026-11-20

**fix(ops): a script that patches each CRM server against NGINX2Root
(CVE-2026-123007, CVE-2026-123633; disclosed 11-18-26, critical, public
exploit code).** Scripts only; nothing in the application changes.

- **Every CRM server ran an affected NGINX with HTTP/2 on** (read 11-20-26):
  crm-test 1.29.7, production 1.31.1, Boston 1.31.6, Lakeside 1.31.4, the
  Association 1.31.8. CRMBuilder writes the bare `nginx` image, so each
  server kept whatever was latest when it was built.
- **`scripts/patch_nginx2root.sh`** pins `espocrm-nginx` to `nginx:1.31.9`
  (Doug's ruling 11-20-26, option A), after pulling the image and passing
  the server's own configuration through `nginx -t`, and recreates only that
  container. Undo is in the script's header.
- **`scripts/on_crm.sh` reaches the Association's CRM** as `bma`.
- **Applied 11-20-26 to all five CRM servers** (crm-test, the Association,
  Lakeside, Boston, production): each reported `RESULT: patched (nginx
  1.31.9)`, and the four with known addresses answered 200 over HTTP/2 from
  outside.
- **The docs server** (11-20-26): BookStack's built-in NGINX 1.30.4 was not
  reachable from outside (Caddy answers the public), and was updated anyway
  at Doug's request: `scripts/update_bookstack_nginx2root.sh` took BookStack
  to v26.09.3 with NGINX 1.30.7, after a database dump.
- Owed: EspoCRM's installer, run by CRMBuilder, still writes the bare
  image; `prompts/crmbuilder-pin-nginx-prompt-v0.1.md` hands it over.


## [0.356.3] — 2026-11-20

**fix(news): a button address on this application saves; a refused value
says what to correct; publisher actions reach the action log.** Found by
Doug in the big test (11-20-26), from the test system's log.

- **Publish answered 504 for an item whose button address was
  `/mentorsessions/`.** The CRM's address field takes only a full address,
  refused it (HTTP 400), and the application passed that on as a server
  fault. An address starting with `/` is now stored in full, from
  `APP_BASE_URL` (on the test system,
  `https://apps.businessmentorsassociation.org/mentorsessions/`).
- **A value the CRM refuses now answers 400 with the field in the page's own
  words** ("The CRM did not accept the button address. Correct it and save
  again."), never a server error.
- **Every Chapter News action-log write was refused** (HTTP 400): the CRM's
  action log cannot point at a Chapter News item. The entries are now written
  without a record link, the item's id in their details and its title in the
  summary.
- Tests: `tests/test_chapter_news.py`.


## [0.356.2] — 2026-11-20

**fix(news): large pictures, and a click anywhere on a news row.** Doug's two
findings during the big test (11-20-26).

- **A large picture no longer vanishes from the editor.** A phone photo
  was over the 5 MB image limit, so the upload was refused (HTTP 400, seen
  three times in the test system's log) and the editor removed it. The
  Chapter News page now redraws any picture over 1,600 pixels on its longest
  side, or over 1 MB, as a JPEG of at most 1,600 pixels before it uploads
  (a 46 MB test picture went up as 922 KB). A picture the browser cannot
  read (such as HEIC) is refused with a message saying to save it as a JPEG
  or PNG.
- **A click or double click anywhere on a news row opens the item**, on the
  home page, in past news and in the publisher's preview. A second click
  within 0.6 seconds is the same gesture, so a double click leaves the item
  open. Clicks on the buttons, links and the opened body are left alone.
- Tests: `tests/test_chapter_news.py`.


## [0.356.1] — 2026-11-20

**fix(news): Send me a test digest reaches an administrator in no team.**
An administrator login in no team is not counted as a news member, so the
test digest found no address for it and refused. It now reads that login's
own address from the CRM. Test: `tests/test_chapter_news.py`.


## [0.356.0] — 2026-11-20

**feat(news): the weekly Chapter News digest.** Phase 7 of
`prds/home-page-plan.md` (§ 6.3, § 8), dark behind the new switch
`NEWS_DIGEST` (and `CHAPTER_NEWS`).

- **Once a week the worker emails each member one list** of their unread
  news, from the shared mailbox (`OPS_MAILBOX`): exactly the home page's News
  section (`news/rules.unread`), items to confirm first and named so. Nothing
  goes to a member with nothing unread. An expired item to acknowledge has
  stopped prompting and is not listed.
- **When**: `NEWS_DIGEST_WEEKDAY` (0 Monday … 6 Sunday, default 0) at
  `NEWS_DIGEST_HOUR` (default 8) in the chapter's own time zone; both read on
  every pass, and a change reschedules. A worker started within 12 hours
  after the hour sends that week's digest at once.
- **Once a week, whatever happens**: each member's last sent week is kept in
  the application database (the per-user store, key `news.digest.sent`,
  never exposed by the preferences API), so a restart or a second run in the
  week sends nothing twice.
- **Training addresses are never mailed**: an address on the sandbox
  domain (`core/sandbox_addresses.py`) is counted and logged, never sent and
  never an error. The worker logs one line a week with every count.
- **The member's opt-out**: *Email me a weekly digest of unread news* under
  Chapter News on the home page, shown while the digest is on; the
  preference `news.digest` (`{"weekly": false}` stops it).
- **Send me a test digest** on the Chapter News page: the publisher's own
  digest, sent at once to their own address (with nothing unread it lists
  every live item they may see), so a check needs no wait for the weekly
  hour. It is not counted as the week's digest. Recorded in the action log.
- The worker reports the switch on Feature readiness (`core/worker_switches.py`).
- Tests: `tests/test_chapter_news.py` (who gets what, the once-a-week
  record, the opt-out, the switches off, the training-address guard, the
  weekly hour in the chapter's time zone, the test digest).


## [0.355.0] — 2026-11-20

**feat(news): read reports on the Chapter News page.** Phase 6 of
`prds/home-page-plan.md` (§ 6.2), behind `CHAPTER_NEWS`.

- **A Read column** in the list: for each item that has gone out, how many of
  its audience have read it, out of how many ("3 of 12"). A draft shows "—".
- **A Read report** under the preview for the open item: the count in words,
  and who has not read it yet; for an item to acknowledge, who acknowledged
  and when, and who has not. Refresh reads it again.
- **The audience is counted from the CRM's members** under the org-wide key:
  every active login of type regular, and an administrator in at least one
  team, whose teams meet the item's audience. The service accounts (no team)
  and portal users are left out. A receipt from someone no longer in the
  audience is not counted. The member list is kept for the process for five
  minutes; receipts are read per request.
- `GET /news/api/items` gains `readCount` (and `readUnavailable` when the
  counts fail on their own); `GET /news/api/items/{id}/report`.
- Tests: `tests/test_chapter_news.py` (who is a member, the counts, the
  routes).


## [0.354.0] — 2026-11-20

**feat(feedback): feedback surveys, with the recommendation score, alerts,
the quiet period, four automatic moments and the Feedback page in Analytics.**
Business Evaluation phases 8 and 9, built in one session (Doug's choice B,
11-20-26). Rulings BE29 to BE33. All eight decisions were taken by Doug at
stopping point (a) on 11-20-26, every one as recommended; they are listed in
`feedback/CLAUDE.md`. **Dark** behind the new switch `FEEDBACK_SURVEYS`, with
one switch per automatic moment, all default off. Off, every page is as
before and every route answers 404. The combined check on the Business
Mentors Association's system is owed (`OPEN-ITEMS.md` #83).

- **The `feedback` survey purpose** (`feedback/`): the second purpose on the
  survey engine, with three surveys as versioned files: mentoring feedback,
  event feedback and evaluation feedback. Each opens with the required 0-to-10
  recommendation score; every other question is optional. Each question
  carries its `# For:` line.
- **The 0-to-10 question type**, `score`, in the survey engine: eleven
  buttons with a word at each end, checked on the server, shown as "4 out of
  10". Survey text may now use `{{org}}`, filled in on the page.
- **The Survey Response record** (`crm-plans/survey-response.json`,
  `scripts/migrate_feedback_roles.py`, `survey-response-crm-handoff.md`).
  - Submit writes the score, the answers as text and as JSON, the moment,
    and links to the engagement and its mentor at the time, or the event,
    and the contact.
  - A response about an engagement carries the engagement's
    `assignedUsers`, and the nightly reconciliation includes it.
  - The Mentor Role reads own only. The Mentor Administration Role and the
    Marketing Admin Role read and edit every response.
  - The plan is not applied anywhere yet; the Association's dry run reads
    fingerprint `b3aff8f4964e`.
- **Follow-up**:
  - A score of 6 or below, a yes to "contact me", or a yes to an event's
    "talk with a mentor" sets `needsFollowUp`.
  - Each member of the responsible team gets one email at once, from the
    shared mailbox: the Mentor Administration Team for mentoring and
    evaluation feedback, the Marketing Admin Team for event feedback.
  - The home page's Needs you list gains a *Feedback to follow up* row.
  - **Mark follow-up done** needs a note and is recorded in the action log
    with old and new values.
- **Where people work**:
  - A **Feedback** tab in Client Management: a mentor reads their
    engagement's responses and sends the mentoring survey from their own
    mailbox, through the composer.
  - A **Feedback** tab on a mentor in Mentor Administration: staff read
    every response about the mentor's engagements, close follow-ups, and
    send a survey from the shared mailbox.
  - A **Feedback** tab on an event in Event Administration. While feedback
    surveys are on, the Follow-up tab's **Survey** card sends each attendee
    their own link.
  - All three are drawn by one shared panel, `frontend/shared/feedback.js`.
- **The quiet period** (`FEEDBACK_QUIET_DAYS`, 30): an address sent any
  feedback survey in that time is skipped by the automatic sends, and the
  skip is recorded. It never stops the closing survey or a survey sent by
  hand.
- **The four automatic moments**, found by a worker sweep every
  `FEEDBACK_SWEEP_SECONDS`, each with its own switch:
  - an engagement closes, with at least one Completed session;
  - the `FEEDBACK_SESSION_COUNT`-th Completed session (default 3), the day
    after it;
  - a Public event, 24 hours to 14 days after it ends, to each attendee;
  - an evaluation round, 3 days after its first release.

  Only moments from the last `FEEDBACK_LOOKBACK_DAYS` (7) count. A moment
  is never sent twice (table `feedback_send`, migration
  `0052_feedback_send`), and the sweep retries failed alerts.
- **Analytics**:
  - A **Feedback** page for the Analytics Admin, Mentor Administration and
    Marketing Admin teams. It shows responses, the net promoter score with
    the average, each survey's average by month, by mentor (Mentor
    Administration and Analytics Admin only), by event (Marketing Admin and
    Analytics Admin only), and the open follow-ups.
  - Two panels on the mentor's record tab.
  - Survey Responses in the metric builder.
  - Mentors see no figures.
- Tests: `tests/test_feedback.py` (39) and `tests/test_feedback_store_pg.py`
  (the store against the local Postgres; migration up, down and up checked).

## [0.353.0] — 2026-11-20

**feat(news): Chapter News — the News section, past news and the publishers'
page.** Phase 5 of `prds/home-page-plan.md` (§ 6), dark behind the new
switch `CHAPTER_NEWS` and, for the home page's part, `HOME_V2`. Built in one
session with phases 6 and 7 at Doug's direction (11-20-26); the decisions
taken in advance are recorded in the plan's § 8.

- **The CRM build**: `CChapterNews` (title, summary, body, status, publish
  and expiry times, importance, audience teams, call to action) and
  `CChapterNewsReceipt` (item, member, Dismissed or Acknowledged, when).
  `cchapternews-entities-crm-handoff.md`; built by
  `scripts/migrate_chapter_news_schema.py` from `crm-plans/chapter-news.json`,
  which refuses every CRM but the Business Mentors Association's. **Applied
  there on 11-20-26** and read back; the API role creates, reads and edits
  both; a real write under the key was probed and removed. **The audience is
  a multi-select of team names, not a link to Team**: EspoCRM refuses any
  link to Team (not customizable; read from its own `LinkManager` on the
  Association's CRM), so decision 2's fallback was built. The script keeps
  the options in step with the CRM's teams.
- **One rule, `news/rules.py`**, which every surface calls: Published, its
  publish time come, the member in its audience (an empty audience is every
  member; being an administrator does not widen it); live until it expires;
  unread until dismissed or acknowledged; ordered must acknowledge, pinned,
  the rest, newest first. Teams are read now, so a member who joins later
  sees the team's live items.
- **The News section**, first on the home page: title and summary, opened by
  a click to the body and its call-to-action button; **Dismiss**, or **I have
  read this** for an item to acknowledge; with nothing unread, one line and
  **Past news**. The section cannot be hidden or collapsed while an item to
  acknowledge waits (the Hide button stays and says why). **Past news**
  lists every item the member could see with its state: Dismissed,
  Acknowledged, Unread, Expired or Not acknowledged.
- **The Chapter News page** (`/news/`, a tile and named tab for publishers
  only, `NEWS_PUBLISH_ALLOWED_TEAMS`, default System Management Team): the
  list in the shared grid, the editor (`CBMRichText` with images stored as
  inline attachments on the item's body, `CBMDateTime` for the two times),
  a live preview drawn by the member's own renderer (`frontend/shared/news.js`),
  and **Withdraw**. Every save, publish and withdraw is written to the action
  log naming the publisher.
- **Reads**: `GET /api/portal/home/news` and `/past`; the items are kept for
  the whole process for 60 seconds and dropped at once when a publisher
  saves or withdraws; a member's receipts are read per request. Members'
  images come through `/api/portal/home/news/{id}/images/{attachment}`,
  served only for an item the member may see and an image its body
  references; an item a member may not see answers 404 in the same words
  as an unknown id. Everything runs under the org-wide key: no member or
  publisher role changes.
- Docs: `chapter-news.md` (publishers' guide), `SYSTEM-SETTINGS-SETUP.md` § 4.
- Tests: `tests/test_chapter_news.py`.


## [0.352.0] — 2026-11-20

**feat(home): the header bar never scrolls away.** `OPEN-ITEMS.md` #89 part
(8) (Doug, 11-19-26: "If there is a scroll bar, the menu at the top (sign
out row) should never disappear"); dark behind `HOME_V2`.

- The new home page's white bar (the applications, the Directories menu,
  the text size and Sign out) is sticky at the top of the window. It sits
  directly in the page body beside the sections, so the footer cannot push
  it off at the bottom of the page.
- On a narrow screen an open Applications menu taller than the window
  scrolls inside the bar, so Sign out stays reachable.
- Checked in a browser at a wide and a narrow width at Standard, Large and
  Larger, with the Applications and Directories menus open.
- Test: `tests/test_home_v2.py::test_the_header_bar_never_scrolls_away`.


## [0.351.0] — 2026-11-20

**feat(home): At the chapter — the chapter's year beside the member's own,
and where the member is needed.** Phase 4 of `prds/home-page-plan.md`, dark
behind `HOME_V2`; Doug's eight answers at the phase's first stop, 11-20-26,
all as recommended.

- **Three numbers for the calendar year**, from 1 January in the chapter's
  own time zone: *clients served* (engagements with a Completed session
  this year; a client with two engagements counts twice), *sessions held*
  (Completed sessions) and *hours mentored* (their total length). Every
  member sees the chapter's, read with the chapter-wide CRM key as totals
  with no names.
- **"yours" beside each**, for members of the mentor team with a profile:
  the same three over their owned and co-mentored engagements, closed ones
  included (a co-mentored session counts for both mentors). It reuses
  Today's engagement read; no extra CRM call.
- **Where you're needed**: each Running call campaign naming one of the
  member's teams (the Calls tab's rule), with the calls still to make as
  the Calls tab counts them, opening the Calls tab in Marketing
  Management's tab. A row opens on a click anywhere. Presenter-wanted asks
  stay out until a data source exists.
- **The Analytics dashboard has its own panel**, *Analytics*, at the end of
  the page, shown only where it comes up for the member; At the chapter
  no longer holds it. Upcoming workshops stay in the Upcoming events panel.
- **One new read**, `GET /api/portal/home/chapter`; each part fails on its
  own and is named in `unavailable`. The chapter's figures and the running
  call campaigns are kept for every member for 15 minutes; the asks cost
  one CRM call per allowed campaign at each sign-in.
- Tests: `tests/test_home_chapter.py` (the year boundary, the figures, the
  calls count, every member's chapter figure, the member's own with
  co-mentored and closed engagements, a failing read, the shared figures,
  the asks' team rule, the Analytics frame, the page).

## [0.350.1] — 2026-11-20

**fix(home, myemail): a click anywhere on a row opens it.** Doug at stop 3
of the home page's phase 3, 11-20-26.

- **Needs you**: a click or double click anywhere on a row opens the item,
  exactly as the bold name does; a double click opens it once.
- **My Email**: the record's name in a row is a label, no longer a link to
  the record, so a click anywhere on the row opens the email. The record
  still opens from the email's window ("Open … — reply there", which lands
  on its Communications tab with the conversation open, v0.349.1).
- Tests: `tests/test_home_needs.py`.

## [0.350.0] — 2026-11-19

**feat(evaluation): the mentor match — Client Administration's AI analysis.**
Business Evaluation phase 7, ruling BE28, dark behind the new switch
`MENTOR_MATCH` (default off; needs the Anthropic key, not
`BUSINESS_EVALUATION`). Doug's choices at stopping point (a), 11-19-26, all
as recommended.

- **A fourth tab, *Mentor match*,** in the engagement popup (choice A). *Run
  AI analysis* returns what the client needs, the kind of mentor who would
  suit, up to three named mentors with a reason and their room, and points
  to check. **Advice only**: the tab itself has no Assign action. A
  mentor's name opens the read-only mentor popup with this engagement in
  context, so its *Assign this mentor* button assigns through the usual
  confirmation (Doug, 11-20-26: a button that only explained was confusing). Each suggestion also shows when the
  mentor was last given a new client (Doug, 11-20-26), so staff can prefer the
  one who has waited longer between two close matches. On an engagement that already has
  a mentor the button explains that the match is for engagements waiting
  for one.
- **What is sent** (choice A): the company name, the intake's focus areas
  and needs, the business profile answers and the areas picked; for each
  eligible mentor (the Assign list's rule) the profile lists, the three
  website texts (Headline, Short summary, About you; HTML removed), the date
  last given a new client and the room, app-computed. **No contact
  details**: no mentor email address, `analysis.scrub` on every free text,
  and the client's primary contact's name replaced by `[name]` in their own
  text. A mentor at capacity is sent, marked, and suggested only when
  clearly the best fit (prompt rule 2, choice A).
- **The prompt is a versioned file**, `evaluation/match_prompts/mentor-match.v1.yaml`
  (BE9), approved by Doug as drafted. Structured output through
  `client.beta.messages.parse`, adaptive thinking at effort medium, the
  server-side fallback on a refusal. A suggestion naming a mentor who was not
  sent is dropped, and a mentor id written into the text is shown as the
  mentor's name (the samples did it).
- **Every run is kept** (choice A): table `mentor_match`, migration
  `0051_mentor_match`, emptied by the sandbox reset; the tab opens on the
  latest run, saying when and by whom, with *Run again*.
- **The action log** records every run that reached the AI service (Mentor
  Match Run, category Assignment, the cost and the mentors suggested); no
  stream note, because a mentor reads the engagement's stream.
- A refused or failed call is a message on the tab, never a 500.
- `scripts/evaluation_match_samples.py`: sample matches from four made-up
  clients against the Association's eligible mentors (read only), and three
  against a made-up roster of 50 for the hard rules and the cost.
- Settings `MENTOR_MATCH` and `MENTOR_MATCH_MODEL` (`claude-opus-5-5`).
- Tests: `tests/test_evaluation_match.py`.

## [0.349.1] — 2026-11-19

**fix(home): an email waiting for a reply opens where the reply is written.**
Doug at stop 3 of the home page's phase 3, 11-19-26 (option C): My Email's
conversation window cannot reply, and its "Open … — reply there" button
landed on the record's Overview tab, so a mentor had to hunt for the email.

- **Needs you's Email rows** open the record's Communications tab with the
  conversation's window already open: **↩ Reply** is one click away. A
  conversation on several records opens on the engagement first, then a
  partner, then a funder; My Email's own link only when no record has a
  page (`portal/needs.conversation_link`).
- **My Email's "Open … — reply there" button** opens the same place, in the
  record's own named tab: two clicks from My Email to a reply.
- **A record page opened with `?tab=communications&conversation=<id>`**
  opens that conversation's window once, as the page opens (Client,
  Partner and Funder Management alike).
- Tests: `tests/test_home_needs.py` (the row's link, the engagement first,
  the fallback, the record page, My Email's button).

## [0.349.0] — 2026-11-18

**feat(home): Needs you — the home page's attention list.** Phase 3 of
`prds/home-page-plan.md`, dark behind `HOME_V2`; Doug's eight answers at
the phase's first stop, 11-18-26, all as recommended.

- **One list, most urgent first**, each row a coloured chip with its word,
  the client's name, a short reason and a link that opens the owning
  application on the record in its own named tab. Nothing is acted on in
  place: a row leaves when its application resolves it. The single most
  urgent row is tinted red when it is a red row.
- **Five mentoring kinds**, read as the member, owned and co-mentored
  engagements alike: **no contact** past the threshold (red, the day
  count; from the last contact, else the assignment; never On-Hold);
  **Notes** (amber: a Completed session of the last 30 days with neither
  session notes nor next steps and no meeting summary); **Email** (navy:
  My Email's own awaiting-reply rule, once the message has waited a working
  day); **Summary** (navy: a Completed session of the last 14 days with a
  meeting summary and empty session notes; only the session notes count,
  because the note taker writes its action items into an empty next steps
  field); **New** (navy: Pending Acceptance, or assigned in the last 7
  days). **Closing is left out**: the CRM's close date is stamped when an
  engagement closes (ruling 70), so no planned end date exists to warn
  about.
- **Staff rows** (purple): today's attention counts, one row per queue with
  items, after every mentoring row, largest first. Ruling 3 holds: the
  waiting-clients row is Client Administration's alone.
- **The threshold** is a System Settings value, *No-contact threshold*
  (`HOME_NO_CONTACT_DAYS`, default 21 days, read per request; 0 leaves the
  kind out).
- **One new read**, `GET /api/portal/home/needs`, separate from Today's, so
  a failure in one never empties the other. Each kind fails on its own: a
  failed kind is left out, logged and named in `unavailable`, and the panel
  says one line. **The engagement read is shared** with
  `GET /api/portal/home/mentoring` for 20 seconds per sign-in, so Needs you
  adds one CRM call for the Completed sessions; the Email rows and My
  Email's unread badge come from one run of My Email's inbox.
- **The bar's count badges** move into the list while Needs you holds them;
  they come back on the applications if its read fails.
- **The greeting** adds "N items need you" after the session count.
- **My Email opens one conversation from a link**:
  `/myemail/?conversation=<id>`; signing in on the way keeps the link.
- Client Management's list passes `engagementAssignedDate` through on each
  row (`DomainConfig.list_passthrough`); its grid is unchanged.
- Tests: `tests/test_home_needs.py` (each kind, co-mentored rows, the sort,
  ruling 3, the threshold, a failing kind, the shared read, the inbox run,
  the page and the My Email link); the setting's row in the System Settings
  fixture.

## [0.348.0] — 2026-11-18

**feat(home): a Directories menu, Upcoming events in its own panel, and a
text size for every application page.** Doug's changes after stop 2 of the
home page's phase 2, 11-18-26 (the text size: option A).

- **Directories**: the four directory links in the home page's bar are one
  *Directories* menu (Companies, Contacts, Mentors, Partners). On a narrow
  screen it opens in place inside the Applications menu.
- **Upcoming events** is its own panel, beside *At the chapter* (two to one)
  on a wide screen and below it on a narrow one; *At the chapter* keeps the
  Analytics numbers. Shown where the portal calendar is on; it collapses
  and hides like every panel.
- **Text size**: Standard, Large or Larger, chosen in the home page's bar,
  kept as the member's preference `ui.textSize` (so it follows them to any
  computer) and applied on every staff and mentor page by the new
  `frontend/shared/textsize.js`, loaded right after `busy.js`. Public pages
  do not load it. It scales the whole page with CSS `zoom` (1.15 and 1.3),
  because the pages size text partly in px and partly in rem. Standard
  changes nothing.
- **Window-relative sizes survive the zoom.** Zoom enlarges `vh` and `vw`
  too (measured in Chrome: a 100vh box is 130% of the window at 1.3), so
  every one of the 80 in the staff pages' stylesheets and `quickmail.js` is
  written `calc(N * var(--cbm-vh, 1vh))`; the script sets `--cbm-vh` to
  `1vh` divided by the zoom. A test fails on a bare `vh` or `vw` there.
- Tests: `tests/test_home_mentoring.py` (every staff page loads the script,
  public pages do not, no bare window unit, the preference key, the events
  frame, the menu).

## [0.347.0] — 2026-11-18

**feat(setup): fix buttons on the Event hosting card.** Plan
`prds/events/event-hosting-plan.md` § 8 item 3 (ruling R2, Doug 11-18-26: a
fix an administrator confirms, never set silently). A not-ready line that the
application can fix offers a button. The first click says exactly what will
change; a second click within 15 seconds does it (`POST
/api/setup/readiness/fix`, recorded in the action history).

- **Create the missing templates.** It creates every missing event email
  template with default wording, as the provisioning administrator; existing
  ones are never touched. The wording moved to `events/email_templates.py`,
  which `scripts/seed_event_templates.py` now reads too.
- **Set host-only sharing and co-host** for the event host user, through
  Zoom: `PATCH /users/{id}/settings`, setting screen sharing on, Who can
  share? to Host Only, and co-host on. The new settings are read back. If
  Zoom accepts the change but still reports the old value, the button says
  so; Zoom has been reported doing that. If the Zoom app lacks the
  permission, the button names it: `user:update:settings:admin`, read from a
  mirror of Zoom's reference, not Zoom's own page.
- Tests: 9 more in `tests/test_hosting_readiness.py`. Full suite: 4214 passed.

## [0.346.0] — 2026-11-18

**feat(home): Today and My clients on the new home page.** Plan
`prds/home-page-plan.md` § 4.1 and § 8, phase 2; Doug's answers at the
phase's first stop, 11-18-26, all as recommended. Dark behind `HOME_V2`.

- **One read, as the member.** `GET /api/portal/home/mentoring` calls Client
  Management's own `sessions.service.list_records` with the member's token:
  owned and co-mentored engagements, the member's ACL. About five CRM calls
  (inferred from the code; the `timing` log line measures it). 404 while the
  switch is off; 403 outside the mentor team. A member with no linked mentor
  profile, or one the strict rule refuses, gets one plain line; a failing
  read empties only the two sections, with a line.
- **Today**: the member's Scheduled sessions on their own day, by time, with
  the client, the session's name and type, **Join** when the session has a
  video meeting link (the next one to start is the gold button; opens the
  link in a new tab) and **Open**, the record on its Sessions tab in its own
  named tab. Then "Coming up", the next seven days. The greeting's date line
  gains "N sessions today".
- **My clients**: the engagements in the four active statuses
  (`ACTIVE_CLIENT_STATUSES`), on the shared grid, sortable. Status pills:
  Active green, Assigned navy, Pending Acceptance and On-Hold amber. A
  co-mentored engagement says "co-mentor" after the name. The name opens the
  record on Overview; **Open Client Management** heads the section. The next
  session comes from real sessions only, never `nextSessionDateTime`.
- `sessions.service._attach_sessions_near_now` now reads each session's id,
  name, type and video meeting link as well, and `list_records` names the
  profile it read as (`profileId`). Client Management's grid ignores both.
- Tests: `tests/test_home_mentoring.py`.

## [0.345.0] — 2026-11-18

**feat(setup): the Settings tab in sub-tabs, one per application.** Plan
`prds/settings-page-areas-plan.md`, rulings Q1 to Q8 (Doug, 11-18-26, all
option A). Dark behind **`SETTINGS_AREAS`** (*Settings page sub-tabs*, off,
read per request); off, the page is exactly as before.

- **Ten sub-tabs**: Marketing Management, Events, Business Evaluation, Staff
  and mentor tools, Email, Documents, calendar and meetings, Website and
  branding, Team gates, Connected services, Platform. Every setting is placed
  in `core/settings_areas.py`; a test fails on one that is not.
- **Main switch first, then A to Z** under each heading, sorted on the server.
- **Search matches each word** in any order, across every sub-tab, with a
  count on each sub-tab's label.
- **Restart-required settings** live in their own sub-tabs (Q1); a waiting
  restart is named above the sub-tabs, each name linked to its setting.
- **With the Integrations tab on**, Connected services is left out and feature
  settings stay in their sub-tabs, as well as on the service's sub-tab (Q8).
- The last sub-tab opened is remembered in the browser; opening a setting by
  name (History, "Used by", the restart notice) selects its sub-tab first.

## [0.344.0] — 2026-11-18

**feat(setup): the Event hosting card on Feature readiness, and the worker
reports its switches.** Plan `prds/events/event-hosting-plan.md` § 8, items 1
and 2 (ruling R1, Doug 11-18-26: a card on Feature readiness). Read-only
throughout; no switch.

- **The worker reports what it runs with.** Each heartbeat carries the
  worker's switches: Events, confirmations, reminders, Gmail sync, whether
  the shared mailbox is set, Zoom Webinars, Zoom Meetings, the attendance pull
  and dry run (`core/worker_switches.py`; migration `0050_heartbeat_switches`
  adds one column). Feature readiness compares them with the web part's. A
  difference is shown as a not-ready line on that feature, in words: "Events
  & Webinars is on for the web part and off for the worker." That was the
  first failure on the Association's system, 11-18-26, and nothing on System
  Settings could show it.
- **The Event hosting card**, first on Feature readiness (`events/readiness.py`).
  It reads live:
  - the worker's Events switch and everything the confirmation needs;
  - the eight event email templates;
  - the CRM's hosting method options and the Portal registration source;
  - with Zoom Meetings on, the event host user's screen sharing (host only)
    and co-host.

  Each line reads ready, not ready with the reason and what to do, or unknown.
  Zoom's "all participants" reads not ready. "Host only" is expected as
  `"host"`, not yet confirmed against Zoom's reference, so any other value
  reads unknown, never ready.
- Against the Association's CRM (read-only, as its administrator, before
  deploying), all three CRM lines read ready: the templates created on
  11-18-26, the four methods, and the Portal source.
- Tests: `tests/test_hosting_readiness.py` (16) and a database test for the
  heartbeat's switches. Full suite: 4198 passed.

## [0.343.0] — 2026-11-18

**feat(portal): the new home page, phase 1 — the frame.** Plan
`prds/home-page-plan.md` § 8 phase 1 (rulings 1 to 9); `OPEN-ITEMS.md` #89.
Dark behind the new switch **`HOME_V2`** (System Settings → Features, *New
home page*), read per request. Off, today's home page is unchanged: its
markup gains two stylesheet links and one script, all of which apply only
once the switch has drawn the new page.

Doug's answers at stopping point (a), 11-18-26, all as recommended:
the new page is a second view inside today's `portal/frontend/index.html`
(one sign-in, no second copy of the session code); the events rail and the
analytics panel move into At the chapter, the CRM and Documentation links
into the header, the public pages into a last frame; the application row
wraps on a wide screen and collapses into one *Applications* menu below
720 px.

- **The tokens** of plan § 5.1 in `frontend/shared/tokens.css`:
  `--cbm-page`, `--cbm-panel`, `--cbm-panel-border`, `--cbm-panel-radius`,
  `--cbm-text-strong`, `--cbm-text-muted`.
- **`frontend/shared/panel.css`**: panel, section label, count, row, chip
  (`cbm-kind-chip`), status pill, the three buttons (`cbm-action`,
  `--second`, `--quiet`) and the five colour meanings as `cbm-tone--*`.
  Named to avoid the `cbm-chip` and `cbm-btn` classes already used by
  Marketing Management, the session tools and My Mentor Profile.
- **The page** (`portal/frontend/home.js`, `home.css`): the header with the
  organisation name, the member's applications and directories from the
  same entitlement lists as today's tiles, each in its stable named tab,
  with today's attention badges on them; the greeting with the first name
  and today's date; the frames Today, Needs you, My clients, At the chapter
  and Public pages, each shown only when the member's teams entitle them
  to it (`home.sections` in the session payload). Frames with nothing yet
  say so in one line. The birthday overlay is unchanged.
- **Collapse and hide**: each frame collapses from its header and can be
  hidden; hidden frames come back from a line at the foot of the page. The
  choice is the new preference key `home.sections`.
- **Tests** (`tests/test_home_v2.py`): off serves today's page and payload;
  on, the sections follow the teams; the preference and its size limit;
  every text-on-background pair in `panel.css` and the new tokens reach
  4.5 to 1. The System Settings snapshot fixture gains the switch, and the
  sandbox address help line that `7be3782b` changed without updating it.

## [0.342.2] — 2026-11-18

**fix(events): the confirmation sent at delivery renders, and a repeat
sign-up keeps its Zoom link.** Found on the step 6 live check on the
Business Mentors Association's system (worker log, 11-18-26 05:57 UTC).

- **Every confirmation a worker tried to send failed.** `core/resumable.py`'s
  `ResumableClient`, which wraps the CRM client during delivery, had no
  `email_template_prepare`, so the template render raised
  `'ResumableClient' object has no attribute 'email_template_prepare'`. It
  now passes through; it writes nothing. This is the first confirmation a
  worker had ever attempted: the D3 live pass was never run.
- **A repeat sign-up no longer asks Zoom again** while the registration holds
  a live personal link. Zoom allows three registrant calls per address per
  day and answered the fourth with HTTP 429. A reinstated cancellation is
  still registered again, because its seat was freed in Zoom.
- **`REGISTRATION_SELECT` reads `zoomJoinUrl`.** The member page's personal
  link (v0.341.0) and the check above both depend on it; without it the
  member page showed no link.

## [0.342.1] — 2026-11-17

**fix(events): the check before creating an event names no Zoom event.**
Creating an event never calls Zoom: only a later save with "Show this event"
ticked, or the Zoom button, does. Before this fix, the check before a create
said "This creates a Zoom Meeting, not a webinar" when nothing would be
created. Found while writing the step 6 runbook. A test pins it.

## [0.342.0] — 2026-11-17

**feat(events): the hosting method on the event form — event hosting step
5.** Plan `prds/events/event-hosting-plan.md` § 7 step 5 (rulings EH4 to EH6,
EH14); `OPEN-ITEMS.md` #84. No new switch. The new parts appear only where the
CRM has `CEvent.hostedBy`, and a method whose integration is off is offered
with its reason.

- **The Hosting method choice** (renamed from *Hosted by*) is offered on every
  Virtual or Hybrid event, members-only included. Under it, one line says
  what the choice means for attendees. A method whose integration is not set
  up is never hidden: its option reads "(not set up)" and its line ends "Not
  set up — set it up in System Settings" (EH4). Once anyone has registered,
  the line says the choice is fixed; the server already refuses the change.
- **Defaults per audience** (EH5). A new event starts on its audience's
  default. The default follows the audience until staff pick a method
  themselves. The server applies the same default when a create carries no
  method.
- **The check before a save** (`POST /events/api/events/check` and
  `/events/{id}/check`, `service.check_event`; writes nothing).
  - It returns the refusal the save would meet, and what staff confirm: the
    platform in words ("This creates a Zoom Meeting, not a webinar", EH6), a
    method not set up, the hybrid capacity warning and the Zoom overlap.
  - With anything to confirm, Save becomes **Save and go ahead**, and a second
    click saves. Changing the form checks again.
  - The **Create / sync Zoom event** button (renamed from *… webinar*) works
    the same way: its first click names the platform, and the second click,
    within a minute, acts.
- **Capacity guard** (EH6, EH14): a fully online Zoom Meetings event above
  `zoom_meetings_capacity` is refused with the reason. A hybrid one is saved
  and warned: "Capacity 140 is above Zoom Meetings' 100. If more than 100 join
  online, the rest cannot get in."
- **Overlap warning** (EH6, plan § 6 point 5): another Zoom event, webinar or
  meeting, under the same event host user, counting from 30 minutes before
  each start. It warns before the save and after it, and never refuses.
  Webinars on their own account do not clash with meetings.
- **Join URL**: hidden on a Zoom Meetings event, members-only included, since
  Zoom fills it. On an Other-platform event it is labelled *Shared join link
  (sent to registrants only)*. This closes #84 item 5c.
- Saves report the hosting warnings as well as visibility's. The save notice
  names the Zoom product, or says why nothing was created.
- Guides: `event-administration.md` § "How an online event is hosted" (with a
  revision block added), and `EVENTS-SETUP.md` 1.2.
- Tests: 18 more in `tests/test_events_hosting.py` (72 in all). The form was
  checked in a browser against stubbed data: defaults, explanations, the
  refusal, the two-click confirm, and the Join URL rules. Full suite: 4161
  passed.

## [0.341.0] — 2026-11-17

**feat(events): Zoom Meetings and Other platform in Events — event hosting
step 4.** Plan `prds/events/event-hosting-plan.md` § 7 step 4 (rulings EH2 to
EH4, EH11 to EH13); `OPEN-ITEMS.md` #84. Dark: Zoom Meetings behind
`ZOOM_MEETINGS_EVENTS` (step 2's switch), Other platform behind the new
`EVENTS_OTHER_PLATFORM`; both off. The CRM options exist only on the Business
Mentors Association's CRM.

- **One rule for the hosting method**, `events/hosting.py`. Stored `CBM Zoom`
  is Zoom Webinars; empty or unknown on a public event is Zoom Webinars, as
  before. **Members-only events are hosted on Zoom Meetings too** (Doug,
  11-17-26, option B); any other value on a members-only event keeps the
  typed link, so a team meeting stored as `CBM Zoom` never gets a webinar (D2).
- **Zoom Meetings** (`core/zoom.py`): create, update, cancel, get, and the
  registrant calls on `/meetings`. Every meeting is set up like a webinar
  (EH11): muted, cameras off, nobody before the host, no waiting room, no
  recording, every Zoom email off. Who may share the screen and the co-host
  feature are not per-meeting settings in Zoom's API. They stay the event host
  user's and the account's settings, and are not set here. A members-only
  meeting takes registration only when the event does; otherwise every member
  sees its one link. Switching registrations on or off later changes the
  meeting in Zoom to match.
- **The Zoom sync** (`events/zoom_sync.py`) works with both products. Moving an
  event from one Zoom product to the other cancels the old Zoom event and
  creates the new one. Moving it to Other platform or Outside host cancels it,
  keeping a link the same save typed and clearing Zoom's own. Each product
  needs its own integration on; a meeting never falls back to webinars.
- **Registrations**: the public door, waitlist promotion and the portal
  register on the meeting and keep the personal join link. A member
  re-registering after a cancellation is registered with Zoom again. Cancelling
  frees the meeting seat (`service.registrant_zoom`). The member page shows a
  registered member their own meeting link.
- **Attendance** reads a meeting's participant report, matched by email as
  for webinars. Each product's events are pulled only while its integration
  is on.
- **The confirmation** (`hosting.confirmation_link`) carries the personal link
  for both Zoom methods and waits without one. For Other platform it carries
  the shared link with EH13's line, "This join link is the same for everyone
  attending. Please keep it to yourself."
- **Other platform**: staff type the shared link (`https://` required) only
  while the switch is on. Off, the event has no link and stays unshown (D3-1).
  The public event payload no longer carries the Join URL of an Other-platform
  or Zoom Meetings event (EH13). Event Administration shows "Public, other
  platform", and the save warning says what is missing.
- **EH4 on the server**: once anyone is Registered or Waitlisted, changing the
  hosting method is refused. This widens D3-3's refusal, which covered only a
  switch to Outside host. An audience edit is not a method change.
- **EH12**: the no-show follow-up's preview warns when an Other-platform event
  has nobody marked Attended or No-Show.
- New setting `events_other_platform` (Features). Tests:
  `tests/test_events_hosting.py` (54). Full suite: 4143 passed.

## [0.340.3] — 2026-11-17

**fix(tokens): main buttons and body text readable — the gold and grey
design tokens darkened for contrast.** Doug's ruling 11-17-26
(`prds/home-page-plan.md` ruling 8, option A). White text on Cleveland's gold
`#CB963B`, on every main action button, measured 2.6 to 1, and the body text
grey `#7A7A7A` 4.3 to 1; the accessibility minimum for normal text is 4.5 to 1.
No switch: every page that does not load a chapter colour file changes.

- `frontend/shared/tokens.css`: `--cbm-gold` `#8F6420` (white text 5.2 to 1),
  `--cbm-btn-bg-hover` `#7A5518`, `--cbm-text` `#5B6676` (5.8 to 1). New
  `--cbm-gold-light` keeps the original `#CB963B` for decoration that carries
  no text; nothing uses it yet. `--cbm-gold` itself is changed because most
  buttons read it directly (20 uses, against 3 of `--cbm-btn-bg`).
- Marketing Management's list-members gold button hovered to a fixed
  `#b8842f`, lighter than the new gold; it now reads `--cbm-btn-bg-hover`.
- `chapter-colours.md` revision 1.2: the new values, and a contrast check for
  each chapter's button colour. Boston's fails it (`OPEN-ITEMS.md` #89).
- Also new: `prds/home-page-plan.md`, the plan for the home page, its
  design-system rules and Chapter News.

## [0.340.2] — 2026-11-17

**chore(sandbox): the Association's mentor directory and short training
sign-ins.** Scripts, tests and documents only; nothing the applications run
changed.

- **`scripts/sandbox/seed_mentor_directory.py`** (Doug, 11-17-26, option B):
  twelve of the training seed's Active mentors get finished website profiles
  — title, summary, About text, expertise, industries, languages, years,
  sector, LinkedIn on the Contact, a photograph — and the public-profile tick.
  The photographs (`scripts/sandbox/mentor-photos/`) are machine-generated
  faces with their metadata stripped (option A), so no real person is shown
  as an invented mentor. Joe Mentor's and Matt Mentor's website text and
  photo are replaced; Matt's had been a real person's biography and a phone
  photo carrying its GPS location (#88). Converges rather than null-fills;
  `--preview` draws the page through `website/content` with no CRM.
  Applied on the Association's CRM 11-17-26: the website lists 12 mentors.
- **The Association's training domain is `bma.test`** (Association ruling 79,
  amending ruling 77; Doug, 11-17-26, option A): `targets.py`'s target, with
  `tt` → `tommy.tranell` and `mentoradmin` → `mentor.admin` on that system
  only (`Target.login_renames`, used by `seed_training_data.py` and
  `training_logins.py`). **`scripts/sandbox/move_sandbox_domain.py`** moved
  the records already loaded — logins, every email address, member emails,
  leads, the website address, email messages, action log entries and stream
  posts — as the CRM administrator: 138 records 11-17-26, a second dry run
  reporting none. The Sandbox address domain setting changed to `bma.test`
  at the Association's `/setup`; sign-ins checked by Doug.
- The baseline re-capture is owed and deliberately waits (#87); until then,
  rerun both scripts after any restore (`SANDBOX-RESET.md` 1.6).
- Tests: `tests/test_sandbox_seed_scripts.py` — each target's sign-in names,
  the seeder finding a renamed sign-in, and the move renaming only a whole
  local part (`matt@` never becomes `matommy.tranell@`).
- The Sandbox address domain's help text still gives the old domain as its
  example: a snapshot test pins what staff see.

## [0.340.1] — 2026-11-16

**fix(evaluation): the Business profile tab's answers stand out from the
questions.** Behind **`INTAKE_SURVEY`**. Doug's finding in the phase 6 check on
the Business Mentors Association's system, 11-16-26: the questions were bold
and the answers plain grey; his choice B.

- Each question is a small grey label; each answer is dark, larger, in a
  tinted box with a coloured left edge; a multi-select answer is one chip
  per choice; "Not answered" is pale italics. Sections keep their headings.
- The tab now receives the answers as data (`surveys.answers.answer_sections`,
  `evaluation.intake.profile_sections`) instead of HTML, and draws them itself.
  The mentor's Evaluations tab keeps its look.
- Tests: `tests/test_evaluation_intake.py` checks the structure and the chips.

## [0.340.0] — 2026-11-16

**feat(website): the mentor directory and one shared mentor profile.** Doug's
request 11-16-26, and decision 4.5 of `prds/chapter-website-plan.md` answered
again: B, one shared template, replacing the 11-07-26 answer A. Find a Mentor
(behind `WEBSITE_API` and the Find a Mentor page switch, as before): every card
is one link to the profile and ends in a **See Profile** button; the cards are
shuffled in the visitor's browser on each visit, so no cache can freeze the
order; and the search reads the whole About text as well as the name, title,
summary, expertise, industries and languages, and says when nothing matches.
The profile is drawn by one function, `website/content.profile_html`, in the
My Mentor Profile layout (top band with photo, name and title; side column
with summary, request and LinkedIn buttons, industry and languages; expertise
and About; a closing panel), still `cmw-` classes in the chapter's colours.
Cleveland's "Questions?" block is left out (dead links, Cleveland's address).
A bare `linkedin.com/…` gains `https://`; any other scheme is dropped. **My
Mentor Profile's preview is drawn by the same function** from the mentor's
unsaved values (`POST /mentorprofile/api/preview`, the website's stylesheet at
`/mentorprofile/api/preview.css`, the Website group's colours), dark behind the
new **`MENTOR_PREVIEW_SHARED`** (off; read per request), so Cleveland keeps its
former preview until it is switched on. Tests in `tests/test_website_pages.py`
and `tests/test_mentorprofile.py`. 4086 passed. `OPEN-ITEMS.md` #86.

## [0.339.2] — 2026-11-16

**fix(setup): Zoom's token is tried before the host is entered.** Dark behind
**`INTEGRATIONS_TAB`**. Doug's finding in the phase 11 live review: Zoom
Meetings' setup step 12, *Paste the client secret*, could never pass. Its check
is the token, and the token waited for every setting, the event host user
included, which the setup asks for three steps later. Zoom Webinars had the
same order. The token now needs only the account ID, client ID and client
secret; the host checks say "Not checked: the event host user is not set"
until it is. *Settings present* still fails while the host is missing, so the
whole test still fails until it is set. Tests in `tests/test_zoom_split.py`
and `tests/test_integration_test.py`. 4077 passed. `OPEN-ITEMS.md` #82.

## [0.339.1] — 2026-11-16

**feat(setup): View on every secret box in the setup dialog.** Dark behind
**`INTEGRATIONS_TAB`**. Doug's request in the phase 11 live review
(Anthropic's Paste the API key step): a way to check that the clipboard held
the right text before it is saved. **View** shows what is in the box and
becomes **Hide**. It never shows the stored secret, which never reaches the
page: a set secret's box still starts empty. Test in
`tests/test_integration_status_screen.py`. 4075 passed. `OPEN-ITEMS.md` #82.

## [0.339.0] — 2026-11-16

**feat(evaluation): Business Evaluation phase 6 — the intake survey.** Dark
behind the new switch **`INTAKE_SURVEY`** (default off), which needs
**`BUSINESS_EVALUATION`** too. Plan § 3b use 1, rulings BE24 to BE27. Doug's
choices at stopping point (a), 11-16-26, all as recommended. `OPEN-ITEMS.md` #83.

- **The intake survey email** (BE24, `evaluation/intake.py`, wording
  `intake.v1` in `evaluation/email.py`): once a client intake is delivered,
  a link opening the business profile survey only, emailed from
  `OPS_MAILBOX`. Best-effort: a failure is logged and never fails the
  intake. One intake link per engagement, so a re-driven delivery sends
  nothing. A client whose business profile is already on file gets no
  email. No shared mailbox, no Business Evaluation record type or no
  database: nothing is made.
- **A form's after-delivery step** (`FormSpec.after_delivery`,
  `core.forms.run_after_delivery`), run by the worker and by the immediate
  delivery alike; client intake's is the intake survey.
- **The intake link's own page words and "Do you have time to provide more
  details?"** (BE25): the survey engine gains two general hooks, a
  purpose's words for one link (`SurveyPurpose.page_for`) and an offer of
  more surveys once every survey on a link is submitted
  (`SurveyPurpose.offer` / `answer_offer`, `POST /api/survey/{token}/offer`,
  `SurveyStore.extend_link`). No Business Evaluation code in `surveys/`
  (BE23). A yes opens the area picker (two or three advised, more allowed);
  each area becomes a Business Evaluation record, round 1, status Sent,
  under the org-wide key, on the same link. A no can still become a yes
  (Doug's choice A).
- **Client Administration's Business profile tab** (BE26): the engagement
  popup's third tab, read-only, the business profile answers and the areas
  picked with their status, never a report. The staff member's own read of
  the engagement gates it; the areas are read under the org-wide key (Doug's
  choice A: no CRM change).
- **Assign moves the evaluation records** (BE26): Assign and Reassign merge
  the engagement's assigned users onto its Business Evaluation records under
  the org-wide key; a first assignment emails the mentor about a draft
  already written (BE27).
- **Analyze before assignment** (BE27): `EVALUATION_ANALYZE_UNASSIGNED`,
  default off. Off, the analysis pass skips a Submitted record whose
  engagement has no mentor (`unassigned` on its summary line).
- Tests: `tests/test_evaluation_intake.py` (21); the settings snapshot gains
  the two new settings. 4074 passed.

## [0.338.1] — 2026-11-15

**fix(setup): Continue setup only for a setup never completed.** Dark behind
**`INTEGRATIONS_TAB`**. Doug's finding in the phase 11 live review: the
Association's EspoCRM, set up by the deployment guide and now failing on five
missing email templates, read *Setup in progress* and **Continue setup**
because a walk had left its setup open at step 3. His ruling, 11-15-26: once
a setup has been completed, a later failure is **Fix**, even after the setup
was reopened and left (option A). `OPEN-ITEMS.md` #82.

- **"Completed"** is any one of: the setup reached its last step; the
  integration's test passed (a manual test or a setup step's test stores a
  marker; the last run passing counts too, which covers the nightly run);
  every credential was set when the setup was first opened, which covers an
  integration set up before the setup dialog existed. A setup row from
  before this release reads the credentials as they are now
  (`wizard.completed`, `wizard.credentials_set`).
- The marker and the first-opened credentials are kept through **Review the
  setup** and **Start the setup again** (`wizard.KEPT`).
- Tests: three in `tests/test_integration_wizard.py`. 4053 passed.

## [0.338.0] — 2026-11-15

**feat(evaluation): Business Evaluation phase 5 — release the client version,
and action items as records.** Dark behind **`BUSINESS_EVALUATION`**. Plan
§ 3 step 7, rulings BE19 and BE20; open question 1 answered. Doug's choices
at stopping point (a), 11-15-26, all as recommended, testing on the
Business Mentors Association's system rather than crm-test. `OPEN-ITEMS.md` #83.

- **Release to client** on the review screen, one area at a time
  (`evaluation/release.py`, `GET`/`POST …/evaluations/{id}/release`): only
  the engagement's mentor, only an Approved report whose round has its
  review session. The dialog lists the action items read from the reviewed
  report's table, each ticked if the client agreed, with an owner (the
  client's contacts, the mentor and co-mentors) and a due date defaulting
  from the item's "When" after the review session, plus *Add an item*; the
  client's copy shown below.
- **The client version** (BE19) is the reviewed report without every
  `data-internal` element, never the draft, under a header (the
  organisation, "{Area} evaluation: {Company}", "Prepared with you by
  {mentor} · Reviewed together on {date}"), with *Action items we agreed*
  and a closing note. **Filed as a PDF** on the engagement's Documents tab
  under the new, picker-hidden type *Evaluation report*: Google Docs renders
  it (`DriveClient.html_to_pdf`, a temporary Google Doc exported and
  deleted; `docs.service.file_generated_pdf` reuses a same-named document,
  so pressing Release again never files two).
- **The release email** (`email.release`, `release.v1`, wording approved
  11-15-26) opens in the shared composer from the mentor's own mailbox with
  the PDF attached: the composer gained `pre.documents`.
- **A released report is final**: Reviewed with Client is shown read-only on
  the review screen, and a save or a second release is refused with the
  reason.
- **Action items are `CActionItem` records** (BE20; `crm-plans/action-item.json`,
  `action-item-crm-handoff.md`): engagement, Business Evaluation, owner
  (a Contact), due date, status Open/Done/Dropped, priority, time horizon,
  reason; stamped with the engagement's `assignedUsers` and included in the
  nightly assignment reconciliation. Listed on the Evaluations tab under
  *Action items*, where the status is changed. Feature-detected: a CRM
  without the record type releases without items and says so.
- **Every release, item and status change is in the action log** with old and
  new values (`Evaluation Released`, `Action Item Agreed`, `Action Item
  Status Changed`).
- `scripts/migrate_evaluation_roles.py` grants `CActionItem` (API role
  create/read all/edit all; Mentor Role create/read own/edit own) when the
  CRM has it. `scripts/evaluation_sample_reports.py --env-file` makes sample
  drafts on the Association's training system; `scripts/evaluation_bma.sh`
  wraps the check, the apply and the samples there.
- Tests: `tests/test_evaluation_release.py` (29).
- **Checked by Doug 11-16-26 on the Business Mentors Association's system**
  as Joe Mentor (release, the PDF, the action items) and Matt Mentor
  (refused). Both CRM plans and the grants applied there 11-15-26.

## [0.337.0] — 2026-11-15

**feat(setup): each Integrations sub-tab becomes a status screen, and the
setup runs in a dialog.** Dark behind **`INTEGRATIONS_TAB`**. Doug's finding
in the phase 11 live review on the Business Mentors Association's system
("Buttons all over the screen, no hierarchy"), and his rulings of 11-15-26:
a status screen, every step-by-step process in a dialog, one button —
Setup, Fix or Test Integration — and never a link styled as a button
(Other Actions ▾ for the rest). Mock-up approved 11-15-26, with the state
dots, Check again and Continue setup. `OPEN-ITEMS.md` #82.

- **The status screen**: the integration's name and its state (Set up,
  Needs attention, Not set up, Not tested yet, Setup not finished, Setup in
  progress, Not used by this chapter), the status line, **one button**
  chosen by the state (`integrationState` in `setup/frontend/app.js`),
  **Other Actions ▾** with Test Integration, Review the setup and Start
  the setup again, each with a line saying what it does; the last test's
  checks with failed ones first; the facts; the settings, Google's
  sections, Used by and the runbooks folded under one *Settings and what
  uses …* (remembered per browser). A coloured dot on each sub-tab shows
  its state.
- **The setup dialog**: one step at a time, the step and a progress bar in
  its heading, ← Back on the left of its foot, the strong button on the
  right, Ask Claude as a button beside it. **Fix opens with the stored
  test's failure already shown.** Done reads **Check again** on a failed
  step, and the step's How follows it. Close, Escape or a click outside
  closes it and keeps the place; a setup someone left shows **Continue
  setup**. Returning from Constant Contact's Connect reopens the dialog on
  that step.
- **Removed**: the inline wizard panel, the separate Integration test panel
  and its Test Integration button, and Fix with the wizard (the button is
  Fix). The nightly alert's link opens the status screen, whose button
  reads Fix. The engine and every endpoint are unchanged; the wizard view
  gains `inProgress`.
- Tests: `tests/test_integration_status_screen.py` (3, running the page's
  state rules in node); the removal and wizard tests follow. 4021 passed.

## [0.336.1] — 2026-11-15

**fix(setup): the set-up wizard's Back reaches every earlier screen, and a
set-up integration can be reviewed.** Dark behind **`INTEGRATIONS_TAB`**.
Doug's finding in the phase 11 live review on the Business Mentors
Association's system: the EspoCRM wizard opened at screen 2 (screen 1
passes, as ruling W5 says) and offered no way back to screen 1, nor to the
question "Will the applications create mentors' CRM logins?". W5 says Back
revisits any screen taken as done; Back worked only within the screens
shown in this run. Fixed by Doug's option A, 11-15-26; `OPEN-ITEMS.md` #82.

- **Back** from the screen the wizard opened at goes to the applicable
  screen before it, shown in this run or not (`wizard.previous_screen`,
  `wizard.shown`). The page offers Back on every screen but the first.
- **Review the screens**, beside Start the wizard again on "… is set up",
  opens the first screen, keeping the answers given. Opening it calls no
  outside service.
- Tests: four in `tests/test_integration_wizard.py`. 4018 passed.

## [0.336.0] — 2026-11-15

**feat: Business Evaluation, phase 4 — review and approval.** Dark behind
**`BUSINESS_EVALUATION`**. Plan `prds/business-evaluation-plan.md` § 3 steps 5
and 6, rulings BE17 and BE18; `OPEN-ITEMS.md` #83.

- **The review screen** on Client Management's Evaluations tab: the reviewed
  report in the shared `CBMRichText` editor, with the draft (read-only, never
  written), the client's answers and the business profile on tabs beside it.
  Every reviewer (the mentor and every co-mentor) edits as themself; the CRM's
  own access decides. Save sends only a changed report. No images (Doug's
  choice, 11-14-26: the client version is emailed).
- **A save over someone else's newer save is refused** (409), naming who saved.
- **Approve**: the engagement's mentor only. A co-mentor is told why, with the
  mentor named; the button is never hidden. Approved, `approvedAt` and
  `approvedBy` are written. **A saved change to an approved report withdraws
  the approval** (Doug's choice, 11-14-26; message wording his, 11-15-26).
- **A save that drops the reviewers-only marker** on Points to check, while
  keeping the section, is warned. The marker survives the editor and the CRM.
- **Schedule review session** on each round's line, offered once every report
  with a draft is approved: an upcoming session of the engagement, or a new one
  made in the session editor, linked to every record of the round
  (`reviewSession`).
- Every save, approval and link in the action log (Record Edit, Status Change,
  Session). `evaluation/review.py`; tests `tests/test_evaluation_review.py`.
- **Checked by Doug 11-15-26** on a local run against crm-test as Joe Mentor
  and Matt Mentor (co-mentor), Brightline Bakehouse.


## [0.335.0] — 2026-11-15

**feat(setup): the Integrations tab, phase 10 — the set-up wizard replaces
the setup checklist, setup plans and fix plans.** Dark behind
**`INTEGRATIONS_TAB`**. Plan `prds/integrations-tab-plan.md` § 10, ruling
W4 (removal approved by Doug 11-13-26); the removal list approved 11-15-26,
option A; `OPEN-ITEMS.md` #82.

- **Removed**: the setup checklist's display on every sub-tab, its hand
  ticks, their endpoint and their History tab rows; the setup assistant
  (Set up with Claude) and its setup plans; Diagnose with Claude and its fix
  plans with Approve and apply, and the runner that carried them out
  (`_carry_out`, `_execute_step`). Eight endpoints are gone
  (`…/checklist/{step}`, `…/diagnose`, `…/setup`, `…/fixplan`,
  `…/setupplan`, `…/fixplan/{id}/apply`, `…/steps/{n}/done`, `…/discard`),
  with `integrations/ticks.py` and `integrations/fixplans.py`.
- **Kept underneath**: the integration tests, the nightly test, the coded
  actions (the wizard's button screens; their tests move to
  `tests/test_integration_actions.py`) and, in `integrations/diagnosis.py`,
  only what Ask Claude uses: the read-only tools, the web tools held to the
  documentation sites, the loop. The `get_checklist` tool becomes
  `list_guide_steps`, and `read_guide_step` reads only the integration's
  own steps. `integrations/checklist.py` keeps only the reading of the step
  files, which the wizard uses.
- **Fix with the wizard**: a failed integration test on the sub-tab offers
  it; it starts the wizard again, at the first screen whose check fails
  (W5). The nightly alert's one link is now
  `/setup/#integrations/<key>/wizard`, which opens the sub-tab at the wizard
  and changes nothing on its own.
- **The monthly budget counts Ask Claude alone**, and the Ask Claude button
  shows what it has spent. Migration **`0049_drop_checklist_fix_plans`**
  first copies every fix or setup plan that cost something into
  `integration_agent_call` (status `fix plan` or `setup plan`), so this
  month's spending is kept, then drops `integration_checklist_tick` and
  `integration_fix_plan`. Downgrade recreates both empty and deletes the
  copies. Run up and down on Postgres with rows.
- **The step files lose `check.auto`** (stages 4, 5, 8, 9, 10, 11; 22 lines):
  nothing read it once the checklist was gone. `integration:` stays.
  `steps/README.md` 0.10; the rendered guide changes only in each stage's
  revision line.
- **A trap found on the way**: Alembic's `version_num` column holds 32
  characters, and the first name chosen for 0049 had 33, which would have
  failed every deploy's migrate job. A test now checks every revision.
- The action log's two checklist words stay in `core/action_log.py` for now:
  another session has uncommitted work in that file.

## [0.334.0] — 2026-11-15

**feat(setup): the Integrations tab, phase 9 part two — a set-up wizard for
every integration.** Dark behind **`INTEGRATIONS_TAB`**. Plan
`prds/integrations-tab-plan.md` § 10, rulings W1 to W6; Google Workspace's
scope (B: the wizard starts from an existing Workspace account) and the
screens of all eight approved by Doug 11-15-26 at stopping points 3 and 4
(`prompts/integrations-tab-phase9-google-review.md`,
`prompts/integrations-tab-phase9-seven-review.md`); `OPEN-ITEMS.md` #82.

- **The screens, in the guide's step files**: EspoCRM 9 (steps 8.5, 9.7,
  9.9), Google Workspace 44 (4.2 to 4.10, 10.1 to 10.5, 11.14 to 11.18),
  Fathom 7, Constant Contact 12, Lob 11, Twilio 15, Anthropic 8, YouTube 6.
  Work done before the application exists (Google's stage 4 account build,
  the CRM server's build in stages 9.3 to 9.5) stays in the guide alone.
  Not printed: the rendered guide changes only in each stage's revision
  line (stages 4, 5, 8, 9, 10, 11; `steps/README.md` 0.9).
- **New screen kinds** (`integrations/wizard.py`, `setup/router.py`, the
  page): `runs:` runs a phase 7 coded action from a button and saves what it
  proposes through the checked save path (Google's shared drive, Twilio's
  sender number); `connect: mailing` shows Constant Contact's Connect, whose
  callback now returns to the Constant Contact sub-tab while the
  Integrations tab is on; a box may `sets:` further settings with it (Lob's
  live key switches test mode off).
- **Checks**: a `test:` check may join lines with commas; a line skipped
  because its feature is off counts as passing; a `copy:` value may hold
  `{APP_BASE_URL}`, filled in from the setting. The screen check refuses an
  unknown coded action, Connect, `sets:` key or test line.
- **The Google test gains `grant`**, "Delegation: the whole grant": a token
  for every scope of guide step 10.3, whatever is switched on, as the
  delegated admin or else the shared mailbox. Skipped at night (the nightly
  run still checks only what switched-on features need) and with neither
  address set.
- Tests: `tests/test_integration_wizard_phase9.py` (13); the Google grant
  test; the wizard tests follow every integration having screens.

## [0.333.0] — 2026-11-15

**feat(setup): the Integrations tab, phase 9 part one — Zoom splits into Zoom
Meetings and Zoom Webinars.** Dark behind **`INTEGRATIONS_TAB`** (the sub-tabs)
and **`ZOOM_MEETINGS_EVENTS`** (off). Rulings EH1, EH5 to EH8 and EH11 of
`prds/events/event-hosting-plan.md`; the settings, checks and screens approved
by Doug 11-15-26 at stopping point 1 (option A for the webinar credentials);
`OPEN-ITEMS.md` #82 and #84. Only the System Settings side: the Events side
(creating meetings, registrants, attendance, the event form) is the event
hosting build's step 4.

- **Two integrations** (EH1): a new **Zoom Meetings** (`zoom_meetings`) and
  **Zoom Webinars**, the old `zoom` renamed. Zoom Webinars keeps its setting
  keys, relabelled, so no chapter's stored override is stranded.
- **New settings**: `zoom_meetings_in_use`; the switch
  `zoom_meetings_events`; `zoom_meetings_account_id`, `_client_id`,
  `_client_secret` (secret, verified tier); `zoom_event_host_email`, the event
  host user (EH8); `zoom_meetings_capacity` (EH6, default 100);
  `zoom_webinars_same_account` (EH7, default Yes); and on the Settings tab
  `events_default_method_public` / `_members` (EH5), the CRM's stored values
  with `CBM Zoom` shown as Zoom Webinars (a choice setting may now carry
  labels the page shows). Names listed in `setup/CLAUDE.md`.
- **One rule for the webinar credentials** (`core/zoom.webinars_account`,
  Doug's option A): Zoom Meetings' app and event host user when "same
  account" is Yes and all three Zoom Meetings credentials are set, otherwise
  Zoom Webinars' own. A deployment holding only Webinars credentials —
  Cleveland's production — is unchanged. `make_client`, the webinar sync's
  host, `Settings.zoom_active`, readiness, the status line and the test read
  it; `make_meetings_client` and `Settings.zoom_meetings_active` are new.
- **Zoom Meetings' test** (`integrations/checks/zoom_meetings.py`): settings,
  token, the eleven meeting scopes (each missing one named; Zoom's own words
  for a code 4711 refusal), the event host user Licensed, co-host on (EH11),
  Zoom's meeting capacity beside the limit setting, the host's meetings, the
  attendance report. **No past meeting or webinar is now skipped, not
  unknown**, so a new account can pass — Zoom Webinars' attendance check too.
- **The guide**: step 5.5 becomes Zoom Meetings (the events@ host on a paid
  plan, the app's eleven scopes through Add Scopes, co-host, the values
  entered on the sub-tab), with 18 wizard screens; new step 5.18 is Zoom
  Webinars, the pilot's 14 screens reworded plus the same-account question
  and a licence screen per answer. Step 5.6 names events@. Stage 5 0.21.
- **The wizard**: a `when:` condition reads a question not answered in this
  run from the setting its answer saved, so Start again keeps the branch;
  the screen check now refuses a `test:` check its test does not have and a
  `when:` naming no question and answer.
- Feature readiness gains a Zoom meetings row; the nightly test covers Zoom
  Meetings once its switch is on.
- Tests: `tests/test_zoom_split.py` (19); the Integrations tests follow the
  rename; the Settings page snapshot gains the new settings and labels.
  4032 passed.

## [0.332.4] — 2026-11-15

**fix(setup): the Google Workspace integration test no longer fails features
that act as each mentor's own mailbox just because no delegated admin is set.**
Found on crm-test 11-15-26: the test failed Gmail sync, lead outreach and
Calendar with "No delegated admin is set", although those features never use
the delegated admin. Doug's ruling, option B (11-15-26):

- **One active mentor's work address stands in** for "each mentor's mailbox"
  when no delegated admin is set (`integrations/checks/google.py`, read with
  the org-wide CRM key: an Active `CMentorProfile` with a `cbmEmail`). It is
  used **for a token only**: the delegation line proves the grant, and no
  mentor's mail, calendar or drive is read. Gmail sync, lead outreach, event
  confirmations and reminders, Calendar, Meet, and Drive in user mode use it.
- **A stand-in Google refuses is unknown, not failed** ("set a delegated admin
  to check"): on crm-test every work address is a sandbox address, which
  says nothing about the grant. A scope the grant lacks still fails.
- The Calendar read, and the shared-drive read in user mode, need the
  delegated admin itself; without one they now say so as unknown.
- The directory scopes still need the delegated admin, so mentor
  provisioning with none set still fails, correctly.
- The fact **"Scopes missing" becomes "Scopes failed"** and lists every scope
  line that failed, not only those the grant lacks (it said "none" beside
  five failed lines). A new fact names the standing-in mentor.
- Tests: six new in `tests/test_integration_test.py`.

## [0.332.3] — 2026-11-15

**feat(crm): the hosting method on the event record.** Event hosting plan
`prds/events/event-hosting-plan.md` § 7 step 3; `OPEN-ITEMS.md` #84.

- **`scripts/plans/cevent-hosting-method.json`** and
  `cevent-hosting-method-crm-handoff.md`: `CEvent.hostedBy` gains Zoom
  Meetings and Other platform; the stored `CBM Zoom` is shown as Zoom
  Webinars; the tooltip describes all four. Nothing removed, no record
  changed. The Zoom ids serve both Zoom methods (no meeting twin).
- **Applied on the Business Mentors Association's CRM 11-15-26** by Doug,
  after the Hosted by field itself (`cevent-hostedby.json`), and read back.
  Not applied on crm-test (Doug: test on the Association, #85).
- **`scripts/apply_crm_plan.py`** compares option labels and the tooltip
  against the CRM's translations, so an existing option can be relabelled,
  and its read-back now checks every enum change (options, labels,
  tooltip); it checked none before. `I18n` answers every scope keyed by
  name, whatever `scope` asks: the first read-back misread that.
- **The Association's CRM has a configuration administrator, `crm.config`**,
  made by Doug 11-15-26; the stored `admin` login had stopped working.
  `scripts/set_admin_cred.py` writes such a credential into an env file
  without a shell; `scripts/apply_plan.sh` knows the Association as `bma`.

## [0.332.2] — 2026-11-15

**feat(scripts): the Zoom probe reports whether the co-host feature is on**
(`in_meeting.co_host`). Ruling EH11 (Doug, 11-15-26, plan
`prds/events/event-hosting-plan.md`): every Zoom Meeting the application
creates is set up like a webinar — attendees muted with cameras off, only the
host shares, nobody before the host, no waiting room, the passcode inside the
personal link, no automatic recording — so a co-presenter shares by being
made co-host, which needs that feature on the chapter's account.

## [0.332.1] — 2026-11-15

**feat(scripts): the Zoom probe learns Zoom Meetings.** Event hosting plan
`prds/events/event-hosting-plan.md` § 7 step 1; `OPEN-ITEMS.md` #84. Nothing
the application does changed.

- **`scripts/probe_zoom.py --meetings`**, read-only: the scopes Zoom granted,
  the host's licence, meeting capacity and default meeting settings, the
  meeting list and a past meeting's participant report.
- **`--write-test`**: one meeting a week out with registration, one
  registrant with Zoom's emails off, the registration cancelled, the meeting
  deleted whatever fails on the way.
- **`--live-start` and `--live-report`** (Doug's choice B, 11-15-26): a
  meeting starting now with one registrant and their personal join link,
  kept until part 2 reads the participant report, matches each row to the
  registration by registrant id or email, and deletes it.
- The probe asks at the terminal for any value not in the environment, the
  secret without echo.
- **Run on the Business Mentors Association's account 11-15-26** (Doug,
  host `admin@mentorsassociation.org`, Pro without Webinars): ten meeting
  scopes added to its app (twelve in all); host Licensed, meeting capacity
  100; a meeting with registration created, Doug registered, joined through
  his personal join link without the host, left after 90 seconds; the
  participant report carried his `user_email`, which matched the
  registration, and no `registrant_id`; the meeting deleted.

## [0.332.0] — 2026-11-14

**feat: Business Evaluation, phase 3 — the analysis.** Dark behind
**`BUSINESS_EVALUATION`**, and off again behind **`EVALUATION_ANALYSIS_SECONDS`**
(default 0). Plan `prds/business-evaluation-plan.md` § 3 step 4, rulings BE6,
BE9, BE15, BE16, BE17; `OPEN-ITEMS.md` #83.

- **The prompts and rubrics** for Finance and Marketing, versioned files beside
  the surveys (`evaluation/prompts/`, `evaluation/rubrics/`; BE9): five rubric
  dimensions each, levels 1 to 5 described. Approved by Doug at stopping point
  (a), revised on his review of the samples, 11-14-26: a measured voice, areas
  worth looking at and the questions that would settle them, never a cause or
  figure the survey cannot show.
- **The report** (`evaluation/report.py`, BE16): one schema for the structured
  output and one template for `draftReport` — Summary, Scores, Strengths, Gaps,
  Recommended action items, Questions to explore, and Points to check, marked
  `data-internal` for the client version in phase 5. A dimension the answers
  cannot support reads "Not scored".
- **The worker pass** (`evaluation/analysis.py`): each Submitted record, one
  Claude API call per area (`claude-opus-5-5`, `EVALUATION_MODEL`; structured
  output, server-side fallback), writes the draft, the reviewed copy, the
  scores, the versions and Draft Ready. The CRM status is the queue (no table).
  Email addresses, phone numbers and street addresses are removed before the
  call; a test reads the request. Tokens and cost logged per call. An area
  submitted before the business profile waits up to 24 hours for it. The
  pass's CRM client allows 60 seconds: a draft is a large write.
- **Failure and Retry** (BE15): a failed call sets Analysis Failed with
  `analysisError`; **Retry draft report** in the Evaluations tab's dialog, in
  the action log, sets Submitted again.
- **The mentor is emailed** (Doug's choice A) from the shared mailbox to the
  engagement mentor's `cbmEmail`, with a link to
  `/mentorsessions/record/{id}?tab=evaluations`; the record page now opens on
  the tab a `?tab=` names. Best-effort.
- **The Evaluations tab** shows the draft above the answers, read-only and
  labelled as unseen by the client (BE17), in a dialog filling 90% of the
  window with margins (Doug, 11-14-26).
- `scripts/evaluation_sample_reports.py`: sample reports on a crm-test
  engagement from made-up answers. Two rounds on Brightline Bakehouse,
  reviewed by Doug 11-14-26; about $0.12 per area.
- Tests: `tests/test_evaluation_analysis.py` (37). The Settings page snapshot
  gains the two settings.

## [0.331.0] — 2026-11-14

**feat: the Integrations tab, phase 8 — the set-up wizard, piloted on Zoom.**
Dark behind **`INTEGRATIONS_TAB`**. Plan `prds/integrations-tab-plan.md` § 10,
rulings W1 to W6 (Doug, 11-13-26 and 11-14-26, after his review of crm-test's
Zoom sub-tab: three overlapping lists of steps); Zoom's 14 screens approved by
Doug 11-14-26; `OPEN-ITEMS.md` #82.

- **The screens live in the guide**: a step may carry `wizard:` — one screen
  per action, each with what, why and how, and a question (`ask:` with
  branches), a box (`enters:`) or Done; `check:` is `decided:`, `setting_set:`
  or `test:<integration>[/<check>]`. Step 5.5 holds Zoom's 14. Not printed: a
  test renders every stage with and without them. Stage 5 0.20,
  `steps/README.md` 0.8.
- **The engine** (`integrations/wizard.py`): starts at the first screen whose
  check fails (W5), judged from the settings and the last stored test, so
  opening the page calls no outside service; every check passing reads "set
  up". One screen at a time; Back; Start again. An answer's setting and a
  box's value are saved through the checked save path; a screen's test check
  runs the integration test at once, and a failure stays on its screen with
  the check's words and the guide's "if not". Progress is kept for the whole
  deployment (`integration_wizard`, migration `0048`).
- **Ask Claude about this** on a failed screen only (W6): the agent's
  read-only tools and the vendor's documentation, a short answer on that
  screen (`diagnosis.explain`, `ASK_SYSTEM`), in the background; its cost in
  `integration_agent_call` and counted against the monthly budget.
- **The page**: a Set-up wizard panel first on the sub-tab, beside the old
  sections until phase 10 removes them.
- Tests: `tests/test_integration_wizard.py` (16).

## [0.330.0] — 2026-11-13

**refactor: Business Evaluation, phase 2b — the survey engine (ruling BE23).**
Dark behind **`BUSINESS_EVALUATION`**. Plan `prds/business-evaluation-plan.md`
(revision 0.5); `OPEN-ITEMS.md` #83. Nothing a client, a mentor or a staff
member sees changed: the survey page's words are phase 1's, word for word.

- **The survey engine, `surveys/`**, holding no Business Evaluation code: the
  definition format and loader (`definitions.py`, with `LoaderRules` for a
  purpose's own keys and checks), answer checking and the readable text
  (`answers.py`), the link store and saved answers (`store.py`), the submit
  retry (`service.py`), and the public page (`router.py`, `frontend/`) at
  `/survey/{token}`, `/api/survey/…` and `/survey-assets/…`. A test fails if
  `surveys/` imports from `evaluation/`. How to add a purpose:
  `surveys/CLAUDE.md`.
- **The purpose registry** (`surveys/registry.py`): a survey purpose
  declares its key, its switch, link expiry and retry settings, its
  definitions folder and loader rules, the surveys a link opens, the page's
  words, and its submit, first-save and client functions. **Business
  Evaluation registers itself** in `evaluation/purpose.py`; its settings kept
  their names (`EVALUATION_LINK_DAYS`, `EVALUATION_RETRY_SECONDS`).
- **The switch**: while no purpose's switch is on, every survey address
  answers 404 before any database read (`_dark_surveys` in `core/app.py`,
  replacing `_dark_evaluation`); a link whose purpose is off answers as an
  unknown one. The "no longer valid" page is shared by every purpose and
  keeps phase 1's words (Doug's option A).
- **The old address**: `/evaluation/{token}` answers 301 to `/survey/{token}`,
  so a link already emailed still opens; the old API and asset paths are
  gone. New emails carry `/survey/…`.
- **Migration 0047**: `evaluation_link` and `evaluation_answer` become
  `survey_link` and `survey_answer`; a link gains `purpose`, `entity_type`,
  `record_id`, `data` (JSON) and `display_name`, filled on every existing row
  as Business Evaluation's, and loses the six columns they replace. The
  downgrade restores both tables (tested up, down and up on tables with
  rows). The sandbox reset clears the new names.
- **The worker** runs the engine's retry once per purpose, on each purpose's
  own switch and interval.
- **Tests**: Business Evaluation's tests pass with their imports and paths
  changed, plus the setup and link-shape lines Doug approved at stopping
  point (a); `tests/survey_fakes.py` replaces `tests/evaluation_fakes.py`.
  New: `tests/test_survey_engine.py` (a test purpose end to end, the switch,
  the redirect, the import guard), `tests/test_survey_migration_pg.py`,
  `tests/test_survey_store_pg.py`. The sandbox table guard learned renames.
- **Live-checked 11-13-26** by Doug on a local run against crm-test: an old
  `/evaluation/…` link redirected, a new `/survey/…` link opened, Brightline
  Bakehouse's Finance survey saved, was closed and reopened with its answers,
  and submitted; the record read back Submitted with 16 answers, consent and
  submit times, Joe Mentor and Matt Mentor assigned.

## [0.329.0] — 2026-11-13

**feat: the Integrations tab, phase 7 — the setup assistant and setup plans.**
Dark behind **`INTEGRATIONS_TAB`**. Plan `prds/integrations-tab-plan.md`
§ 6.5, rulings I11 and I12; the design Doug approved 11-13-26;
`OPEN-ITEMS.md` #82.

- **Set up with Claude** in the setup checklist of any sub-tab with open
  steps: the same agent, tools, sites, budget and approval as the diagnosis,
  asked to plan the open steps (`integrations/diagnosis.py`,
  `SETUP_SYSTEM` and `submit_setup_plan`; `POST /setup/api/integrations/{key}/setup`).
  A setup plan is `kind = "setup"` in the fix-plan table.
- **Four kinds of step**: setting change, **setting reset** (new, in fix
  plans too — the first live diagnosis saved the deployment's value instead
  of removing an override), coded action, manual step. A manual step may name
  the checklist step it completes.
- **Every setup step waits for confirmation** (ruling I12). A coded action
  shows its dry run while it waits and runs for real on confirmation; the
  values it proposes are saved through the checked save path as the
  confirming administrator. A confirmed manual step linked to an automatic
  checklist step stays open, with the reason, until that check passes. A
  failed step stays open; the plan carries on when it succeeds.
- **The coded actions** (`integrations/actions.py`): create the Google shared
  drive (find-or-create, a fixed `requestId` per deployment and name, the
  service account added, its ID saved); look up the Twilio sender number
  (proposes it when the account has exactly one texting number); confirm the
  Zoom host (a licensed user). Applying CRM structure from a button was left
  out (Doug, 11-13-26): it would bypass the crm-test-first runbook. Manual
  steps confirmed against each vendor's documentation: Google's delegation
  grant, Zoom's Server-to-Server OAuth app, Constant Contact's developer
  application, and the Anthropic, Lob and Fathom keys have no API.
- `put_setting`'s reset became `_checked_reset`, shared with plans.
  `TwilioSmsClient.list_numbers`.
- **No real setup plan was run yet**: it runs on crm-test once pushed.
- Tests: `tests/test_integration_setup.py` (16).

## [0.328.1] — 2026-11-13

**fix: the Integrations tab — three defects found by the first real diagnosis
on crm-test.** Dark behind **`INTEGRATIONS_TAB`**. `OPEN-ITEMS.md` #82.

The first real diagnosis ran on crm-test 11-13-26 12:23 (Doug, from the
runbook https://claude.ai/artifact/GpJK8C5zCf27g82BieDqz8): $0.26, under a
minute, a correct diagnosis — the Zoom account ID, client ID and client secret
were never set — that also caught the deliberate host change and made the
client secret a manual step. It found:

- **The setup checklist went stale after a test** ("has not been run yet" for
  a test that had just failed): the page refreshed the result but not the
  checklist, which the server works out from the stored runs. The page now
  reads its data again after Test Integration, when a diagnosis finishes, and
  after a plan action (`refreshPage` in `setup/frontend/app.js`).
- **The agent's spend went stale after a diagnosis** ("$0.00 of $25.00"
  after one costing $0.26). Same fix.
- **The confidence appeared twice and disagreed**: the agent wrote its own
  inside the diagnosis. The system prompt now keeps the overall confidence in
  the confidence field only; the diagnosis may still say which parts are more
  or less certain.

## [0.328.0] — 2026-11-13

**feat: Business Evaluation, phase 2 — the mentor side.** Dark behind
**`BUSINESS_EVALUATION`** (off in production; on at crm-test's `/setup` since
phase 1's check). Plan `prds/business-evaluation-plan.md` § 3 steps 1–2,
rulings BE3, BE5, BE10, BE12, BE14, BE18; `OPEN-ITEMS.md` #83; detail
`evaluation/CLAUDE.md`. Checked by Doug 11-13-26 on a local run against
crm-test, signed in as Joe Mentor (a real non-admin) on Brightline Bakehouse:
every step of the runbook matched.

- **The Mentor Role's grant on `CBusinessEvaluation`**: create, read own,
  edit own, stream own (`scripts/migrate_evaluation_roles.py`; "own" is the
  role's level on `CEngagement`, read on crm-test). Applied and read back on
  crm-test 11-13-26; production and Boston owed with the phase 1 CRM change
  (`business-evaluation-crm-handoff.md`).
- **The Evaluations tab** in Client Management, right after Sessions
  (`DomainConfig.evaluations_tab`, mentor domain only; Partner and Funder
  Management never register the routes). One row per Business Evaluation
  record, newest round first: round, area, status, sent, submitted, the
  link's state. A row opens the client's answers and the business profile,
  read-only. A CRM without the entity answers `available: false` with the
  reason. Read as the user, and fetched afresh on every visit.
- **Send Evaluation** (`evaluation/sending.send`, which
  `scripts/evaluation_make_link.py` now calls too): the areas from the
  survey files; two or three advised, a warning above three, and still sent
  (BE10). One record per area (Sent, the next round, the engagement's
  assigned users), created as the mentor; only a 403 on the create is
  retried under the org-wide key, since the Mentor Role's Assignment
  Permission is `team`.
- **The email** (`evaluation/email.py`, `invitation.v1`; Doug approved the
  wording and chose the repository over a CRM template, 11-13-26): the shared
  composer opens from the mentor's own mailbox, addressed to the
  engagement's primary contact, with the subject, the body and the link
  filled in. The mentor edits it there and nothing goes until Send. The link
  leaves the server only inside this email. `frontend/shared/compose.js`
  gained `pre.bodyHtml` (a prefilled message that counts as unsent work, the
  signature below it) and `pre.draftName` (its draft kept apart).
- **Resend, Expire, Record a decline**, per round: Resend issues a new link,
  ends the old one and carries the client's saved answers and consent over
  (Doug's choice 11-13-26), reopening Expired areas; Expire ends the link and
  sets open areas Expired; Record a decline sets Declined on everything not
  submitted and ends the link. Each is recorded through
  `core/action_log.py` with old and new values (ruling Q5.4), under the
  existing Record Edit and Status Change categories (the category is a CRM
  enum). Store: `links_for_engagement`, `end_link`, `replace_link`.
- Tests: `tests/test_evaluation_mentor.py` (32), two more Postgres store tests,
  and the in-memory store moved to `tests/evaluation_fakes.py`.

## [0.327.0] — 2026-11-13

**feat: the Integrations tab, phase 6 — the diagnosis agent and fix plans.**
Dark behind **`INTEGRATIONS_TAB`**. Plan `prds/integrations-tab-plan.md` § 6
and § 7, rulings I7, I9, I10 and the fix-plan half of I12; the design Doug
approved 11-13-26 (the narrowed recent-errors table, a $25 monthly budget);
`OPEN-ITEMS.md` #82.

- **Diagnose with Claude** on a sub-tab whose last test failed
  (`integrations/diagnosis.py`). The agent reads a snapshot taken at the
  start — the failed test, the sub-tab's settings, readiness, the setup
  checklist and its guide steps, the runbooks, the recent errors — through
  read-only tools, and Anthropic's web search and fetch held to the
  integration's documentation sites (ruling I9; `Integration.doc_sites`,
  each checked 11-13-26; Google's admin help moved to
  `knowledge.workspace.google.com`). **A secret reaches the Claude API only
  as set or not set** with when it last changed; every tool result is
  scrubbed again on the way out. `claude-opus-5-5` (the new
  `INTEGRATION_AGENT_MODEL`), adaptive thinking, effort high, streaming, the
  server-side refusal fallback. A manual loop like `enrichment/research.py`,
  not the SDK's Tool Runner: SDK 0.116's runner does not resume a paused
  server-tool turn. At most 15 tool calls, 5 searches, 6 fetches, $5 a
  diagnosis. It runs in the background; the page polls.
- **The plan is checked when it arrives**: a setting change must name a
  setting on that sub-tab that is neither secret nor read-only; a refused plan
  goes back to the agent with the reasons, twice at most. The re-test is
  appended by the application, never by the agent.
- **Fix plans** (`integrations/fixplans.py`, migration `0046`): one row per
  diagnosis with its cost, fingerprinted. **Approve and apply** is refused if
  the plan changed; the application carries it out (ruling I10): each setting
  change through the checked save path as the approving administrator, noted
  "applied from a fix plan" — `put_setting`'s body became `_checked_save` so
  both take the same path — pausing at each manual step until a person
  confirms it, stopping at the first failure, ending with the re-test.
  Discard. Every action recorded.
- **The monthly budget**: `INTEGRATION_AGENT_MONTHLY_BUDGET` (default $25);
  Diagnose is refused once the month's diagnoses reach it. The two new
  settings are on the Anthropic sub-tab and hidden with the switch off.
- **Recent errors** (§ 6.6, `integrations/events.py`): the top-level error
  handler of 14 worker jobs and the calendar sync writes one scrubbed line,
  at most once an hour, kept 14 days (pruned by the nightly run). Mentor
  provisioning does not write yet.
- **No real diagnosis was run**: no Anthropic key is held locally. The first
  one is owed on crm-test once pushed (`OPEN-ITEMS.md` #82).
- Tests: `tests/test_integration_diagnosis.py` (28), with a fake Anthropic
  client: nothing sent carries a secret.

## [0.326.0] — 2026-11-13

**feat: the Integrations tab, phase 5 — the nightly integration test.** Runs
only while **`INTEGRATIONS_TAB`** is on. Plan `prds/integrations-tab-plan.md`
§ 5, ruling I8; the design Doug approved 11-13-26 (option A); `OPEN-ITEMS.md`
#82.

- **The worker runs it once a day** at `INTEGRATION_TEST_HOUR` (default 6) in
  `INTEGRATION_TEST_TZ` (default America/New_York), both new settings in the
  Reliability group, shown only while the tab is on so the switched-off page
  stays exactly as before. It covers EspoCRM always, and each integration in
  use with a feature switched on; YouTube, with no switch, never runs at
  night. It runs as a background task, one pass at a time, so a delivery is
  never held up. Each run is stored as `nightly`, run by nobody
  (`integrations/nightly.py`).
- **Option A: values only the web process is given are skipped at night,
  never failed** — the EspoCRM provisioning account, Lob's webhook secret and
  Google's All Members group, unless the value reached the worker through
  `/setup`. `Context.web_only` and a night flag in `integrations/testing.py`.
- **The alert** goes through `core/monitoring.send_alert` with a link to the
  sub-tab, and remembers through the stored runs, so a deploy never repeats
  one: a failure alerts when its failed checks differ from the last settled
  night; "unknown" alerts once, on the third night in a row; a recovery is
  reported once. `TestRunStore.recent`.
- **Run by hand against crm-test 11-13-26** from a laptop, stored in memory
  with alerts captured: EspoCRM passed (the provisioning check skipped at
  night, as designed), Fathom passed, no alert due.
- Tests: `tests/test_integration_nightly.py` (17).

## [0.325.0] — 2026-11-13

**feat: the Integrations tab, phase 4 — the setup checklist.** Still dark
behind **`INTEGRATIONS_TAB`**. Plan `prds/integrations-tab-plan.md` § 4 and
§ 7; the mapping Doug approved 11-13-26 (phase 4 stopping point 1);
`OPEN-ITEMS.md` #82.

- **The steps stay in the deployment guide.** A step joins an integration's
  checklist through two new keys in its stage file: `integration:` (the
  sub-tabs that show it) and `check.auto:` (its automatic checks). The plan's
  `check:` became `check.auto`, because `check` already held `how` and
  `probe`. Neither key is printed: a test renders every stage with and without
  them and compares. 32 existing steps tagged; `steps/README.md` 0.7.
- **Nine new guide steps**, appended so no step number changed: 5.13 Fathom,
  5.14 Lob, 5.15 and 5.16 Twilio and the carrier registration, 5.17
  Anthropic, 10.6 YouTube, 11.19 connecting Constant Contact, 11.20 Lob's
  delivery webhook, 11.21 the Twilio number's replies. Fathom and the
  Constant Contact connection had no steps either, beyond the four the plan
  named. Step list 0.29; stages 4, 5, 8, 9, 10, 11 and 12 re-rendered.
- **The checks** (`integrations/checklist.py`): `setting_set:<key>` (the
  stored Email Setup counts for the two Google settings it holds),
  `test_passed:<integration>` and `mailing_connected`. Each checklist opens
  with "Decide whether this chapter uses …" (ticked once the "in use"
  setting is deliberately saved or set in the deployment; none for EspoCRM)
  and ends with "The integration test passes". `crm_field` was dropped: no
  step needs it. Opening the page reads only the settings, this
  application's database and the step files.
- **Hand ticks** (`integrations/ticks.py`, migration `0045`, after the
  Business Evaluation's `0044`): a log, one row per tick or untick, the
  latest row the state; one set for the whole deployment, so a step on two
  sub-tabs is ticked once. `POST /setup/api/integrations/{key}/checklist/{step}`
  refuses an automatic step (409), records the action through
  `core/action_log.py`, and the tick joins the History tab as
  "checklist <step>". In `RESET_TABLES`.
- **The page**: the checklist section on each sub-tab, "N of M done", folded
  while the integration is not used by this chapter; a box on each manual
  step, the state and the reason on each automatic one. The placeholder goes.
- Tests: `tests/test_integration_checklist.py` (22).

## [0.324.0] — 2026-11-13

**feat: Business Evaluation, phase 1 — the foundation.** Dark behind
**`BUSINESS_EVALUATION`** (off): while it is off, every `/evaluation` address
answers 404 and no existing page changes. Plan `prds/business-evaluation-plan.md`
§ 3 step 3 and § 5, rulings BE8, BE9, BE11–BE14; `OPEN-ITEMS.md` #83; detail
`evaluation/CLAUDE.md`. Live-checked by Doug 11-13-26 on a local run against
crm-test: the business profile, Finance and Marketing surveys of Halstead Print
Works submitted and read back from the CRM.

- **The CRM change** (`crm-plans/business-evaluation.json`, handoff
  `business-evaluation-crm-handoff.md`): `CBusinessEvaluation` with 18 fields,
  links to the engagement, the client profile, the approving user and the
  review session, Multiple Assigned Users and Collaborators; on
  `CClientProfile`, `evaluationProfile` and `evaluationProfileAt`. Applied and
  read back on crm-test 11-13-26 (fingerprint `89d89d28b53b`), with the
  application role's grant (`scripts/migrate_evaluation_roles.py`). Production
  and Boston untouched. No field is Read-only (ruling 40), the draft report
  included; `engagement` and `clientProfile` are required by the application.
- **The applier learned `entityParams`** (`scripts/apply_crm_plan.py`): entity
  settings switched by `EntityManager/action/updateEntity`, sending only what
  differs and reading each back from `scopes.<Entity>`. EspoCRM switches on
  Multiple Assigned Users and Collaborators only by an update (both are update
  hooks; read from the source on crm-test).
- **Survey definitions** (`evaluation/surveys.py`, `evaluation/surveys/*.yaml`):
  the format, a loader that refuses an invalid file by name, and the business
  profile (14 questions), Finance (17) and Marketing (15) drafts Doug approved.
  Finance's payment question gained a subscription option at Doug's request.
  PyYAML is now a declared dependency.
- **The link store** (migration 0044, `evaluation/store.py`): `evaluation_link`
  and `evaluation_answer` on the shared pool, emptied by the sandbox reset.
  Settings `EVALUATION_LINK_DAYS` (30) and `EVALUATION_RETRY_SECONDS` (300).
- **`scripts/evaluation_make_link.py`** makes the records (status Sent, the
  engagement's assigned users, the next round) and a link, for testing.
- **The public survey page `/evaluation/{token}`**: one polite page for any
  link that is no longer valid, never calling the CRM; consent first; answers
  saved as the client goes; submit checks the answers and writes the CRM under
  the org-wide key, and a refusal is retried by the worker with the answers
  kept; a submitted survey can be viewed, not changed; honeypot and submission
  token; no CRM id in the page or its requests. After a refused submit, every
  missing answer is marked, the message names the sections, and Submit shows on
  every section (Doug's choice B).
- **The nightly assignment reconciliation includes Business Evaluation
  records** once the CRM holds the entity.
- Tests: the loader, the link states, saving, submit in dry run, the
  CRM-failure path and retry, the switch off, the branding guard, the store on
  real Postgres, the applier's new section, the reconciliation.


## [0.323.0] — 2026-11-13

**feat: the Integrations tab, phase 3 — the integration test for Fathom,
Constant Contact, Lob, Twilio, Anthropic and YouTube.** Still dark behind
**`INTEGRATIONS_TAB`**. Plan `prds/integrations-tab-plan.md` § 3 part 2; the
check lists Doug approved 11-13-26 (phase 3 stopping point 1);
`OPEN-ITEMS.md` #82. All nine sub-tabs now carry the Test Integration button.
Every call is a read: nothing is sent, mailed, texted or written to any
outside service.

- **Fathom** (`integrations/checks/fathom.py`): the key; one page of
  `GET /meetings` for the last 30 days. Facts: meetings seen, who recorded
  them. Plan § 3's "the account the key belongs to" became "who recorded the
  meetings it sees": Fathom's reference has no call naming a key's account.
  `FathomError` gains `status_code`; `FathomClient.meetings_page`.
- **Constant Contact** (`integrations/checks/constant_contact.py`): the
  credentials; the stored connection (absent, needing re-authorisation, a
  missing scope: failed); the account summary; the named list with its
  `membership_count` (absent is ok: the first push creates it); the lead-code
  field while list sync is on. **The token is refreshed only when due**
  (Doug's ruling 11-13-26, option A): the test adds no refresh of its own.
  `MailingClient.lists(membership_count=)`; `MailingError.status_code`.
- **Lob** (`integrations/checks/lob.py`): the key; **test or live from the
  key's `test_`/`live_` prefix**, failed when it disagrees with the test mode
  setting (a live key with test mode on would really print); `GET
  /postcards?limit=1`; the webhook secret while Lob is chosen. The address
  check is never called (billed in live mode). Plan § 3's "account" fact
  dropped: Lob has no account read. `PostalUnavailable`;
  `LobPostalClient.list_postcards`.
- **Twilio** (`integrations/checks/twilio.py`): the settings; the account
  (`status`, `type`; a 403 says test credentials were entered); the sender
  number among the account's numbers and its `capabilities.sms`; the sending
  hours and time zone, checked locally (a typo used to fall back to 9-20 in
  silence). `TwilioSmsClient.get_account` / `find_number`; `SmsError` keeps
  `status_code` and `code`.
- **Anthropic** (`integrations/checks/anthropic_api.py`): the key; the Models
  API list; each configured model (summary, research) retrieved, failed only
  while its feature is on. No message is sent, so the test costs nothing.
- **YouTube** (`integrations/checks/youtube.py`): the key and playlist IDs;
  one `playlists.list` call for all of them. `quotaExceeded` is unknown, the
  API not enabled is failed, a missing playlist is failed and named. Facts:
  each title and video count. `YouTubeClient.playlists`; `YouTubeError`
  keeps `status_code` and `reason`.
- **Run for real from a laptop 11-13-26** with the keys in `.env`: Fathom
  passed (0 meetings in 30 days on that key); **YouTube failed on one of the
  five configured playlists**, which YouTube does not find (the other four
  read: 4, 2, 1 and 7 videos).
- Tests: `tests/test_integration_test_phase3.py` (54); the phase 2 file's
  "only three testable" and "phase 3 placeholder" tests updated.

## [0.322.0] — 2026-11-13

**feat: the Integrations tab, phase 2 — the integration test for EspoCRM,
Google Workspace and Zoom.** Still dark behind **`INTEGRATIONS_TAB`**. Plan
`prds/integrations-tab-plan.md` § 3 part 2 and § 7; the check lists Doug
approved 11-13-26; `OPEN-ITEMS.md` #82.

- **The framework**, `integrations/testing.py`. A check answers **ok**,
  **failed** or **unknown** with one line of detail and never raises (an
  exception or a timeout is unknown); a switched-off feature's check shows as
  "Not checked — switched off" and never counts. 12 seconds per check, 30 for
  the whole test, one test per integration at a time. Every detail line and
  fact is **scrubbed of every secret setting's value** (and of a stored
  service-account key) before it is returned or stored. `Integration` gains
  `test_module`; EspoCRM, Google Workspace and Zoom have one.
- **EspoCRM** (`integrations/checks/espocrm.py`): sign in with the API key
  (`App/user`); conformance, reusing `scripts/preflight_crm.run`; read one
  record of each entity, plus the Events and Marketing Management entities
  when those are on; the enum options of `core/schema_contract.py`; the
  provisioning account is an administrator. Facts: the **EspoCRM version**
  (`App/user` → `settings.version`, the open point of plan § 9: found on
  crm-test, 9.3.10), the API user and its roles (`User/{id}`), the entities
  found. Dropped from plan § 3: the droplet's image tag, which the
  application cannot see. **Run live against crm-test 11-13-26: passed in
  5 s**, the provisioning check with the configuration admin.
- **Google Workspace** (`integrations/checks/google.py`): the key (a token as
  the service account itself), then **one delegation line per scope a
  switched-on feature needs**, each a token minted for that scope as the
  account the feature uses (the shared mailbox as itself), so
  `unauthorized_client` names the missing scope; then each switched-on
  feature's read: the shared drive (`drives/{id}`, as the service account in
  service mode, else as the delegated admin with domain administrator
  access), the shared mailbox's profile, a day of the delegated admin's
  calendar, the directory (an administrator; the All Members group when
  provisioning is on). Meet's token is its whole check. The key is found as
  the features find it: the stored Email Setup first. Facts: the service
  account, its client ID, the delegated admin, the shared drive, the shared
  mailbox, the scopes granted and missing.
- **Zoom** (`integrations/checks/zoom.py`): settings present; the token
  (`ZoomClient.scopes` now keeps the token's `scope`); the host user; the
  webinar licence (`/users/{host}/settings` → `feature.webinar`, failed only
  while `zoom_events` is on); the host's webinars; the attendance report of
  the latest past webinar (unknown when there is none). `core/zoom.py` gains
  `ZoomTransportError`, a `status_code` on `ZoomError`, and three reads.
- **`integration_test_run`** (migration `0043`, `integrations/store.py`, the
  shared engine): one row per test, manual now, `nightly` ready for phase 5.
  In the sandbox's `RESET_TABLES`.
- **`POST` and `GET /setup/api/integrations/{key}/test`**: admin-only, absent
  (404) with the switch off, 409 for an integration whose test comes in
  phase 3. A run is stored and recorded with `core/action_log.py`
  (`Integration Test Run`, the outcome of each check, no detail).
- **The page**: on those three sub-tabs, the Test Integration button, the
  last result as one line per check, and the integration facts. The status
  line says "last test passed 11-13-26 01:19" (or failed, or could not be
  completed) instead of "Not tested yet". The other six keep their
  placeholder, saying phase 3. Opening the page reads the last runs from the
  application's database only, and only with the switch on.
- Tests: `tests/test_integration_test.py` (41) and
  `tests/test_integration_test_store_pg.py` (2, with a database). Suite
  3,717 passed with the database attached, nothing skipped.

## [0.321.0] — 2026-11-13

**feat: the Integrations tab of System Settings, phase 1 — the framework.**
Built dark behind **`INTEGRATIONS_TAB`** (Features group, default off, read per
request). Plan `prds/integrations-tab-plan.md` (rulings I1–I13 and the mapping
Doug approved 11-13-26); `OPEN-ITEMS.md` #82.

- **The integration registry**, `integrations/registry.py`: EspoCRM, Google
  Workspace, Zoom, Fathom, Constant Contact, Lob, Twilio, Anthropic, YouTube, in
  that order. Each names its "in use" setting, its sections (Google Workspace:
  Credentials, Drive, Calendar, Meet, Gmail and the shared mailbox, Workspace
  accounts), its switches, its "Used by" entries, its credentials, the readiness
  features it serves and its runbooks.
- **Settings know their integration**: `SettingSpec` gains `integration` and
  `section`, set from one table, `core/settings_registry.INTEGRATION_TAGS`.
  Every setting of the old Integrations and CRM connection groups is tagged.
- **Eight "in use" settings** (`google_workspace_in_use`, `zoom_in_use`, …;
  bool, default true, component both). EspoCRM has none: always in use, its
  warnings never hidden. **Two refusals, in the save and reset paths**
  (`integrations/guard.py`, HTTP 409): marking an integration not in use while
  any of its switches is on (the message names each), and switching a feature
  on while its integration is not in use (rulings I5, I13). Lob's switch is
  `postal_provider = lob`, Twilio's `sms_provider = twilio`. The used-by
  features that cannot work without the integration count too:
  `campaigns_sms`; `campaigns_email`, `campaign_send_report`;
  `events_confirmations`, `events_reminders`, `lead_outreach`,
  `mentor_provision_users`. A scoped override counts as on.
- **With the switch on**: an Integrations tab beside Settings, one sub-tab per
  integration with the status line (in use, on/off, credentials, "Not tested
  yet"), one-line placeholders for the integration test, diagnosis and setup
  checklist, the settings (the Settings tab's own rows, dialog and checked save
  path), Google's collapsible sections, and the "Used by" list linking to the
  Settings tab. Tagged settings leave the Settings tab; the Integrations and CRM
  connection groups disappear. Deep links: `/setup/#integrations/zoom`. Feature
  readiness links each row to its sub-tab, carries `counts`, and leaves a
  not-in-use integration's warnings out of them, saying so on the row.
- **With the switch off the page is exactly as before** — a test compares the
  settings payload with one captured before this release
  (`tests/fixtures/setup_payload_before_integrations.json`); the only addition
  is the switch's own row. No outside service is called by anything here.

## [0.320.0] — 2026-11-12

**feat: an event run by an outside host.** Rulings D3-3 and D3-4 (Doug,
11-12-26, `prds/events/CBM_Events_Finalization_Plan.md` row D3, amending
D3-1): a partner may host an event CBM promotes on a platform we cannot create
in our Zoom. Found on crm-test: "AI for Small Business", Public and Hybrid,
was on no page because it had no Join URL. `OPEN-ITEMS.md` #80.

- **New CRM field `CEvent.hostedBy`** (CBM Zoom / Outside host,
  `cevent-hostedby-crm-handoff.md`, plan `scripts/plans/cevent-hostedby.json`;
  on crm-test since 11-12-26). Feature-detected: a CRM without it behaves
  exactly as before. Empty reads as CBM Zoom.
- **Event Administration** offers *Hosted by* on a Public Virtual or Hybrid
  event. Chosen Outside host, the Join URL box opens as *Host's link (join or
  registration page)*, `https://` required. Switching to Outside host is
  refused while anyone is Registered or Waitlisted with us, naming how many.
  The grid shows *Public, outside host*; the Registrants and Follow-up tabs
  say registrations are taken on the host's site.
- **Zoom webinar provisioning stands down**: it never creates a webinar for
  such an event, cancels one the event already had, and keeps the host's link
  when it does (the cancel used to clear the Join URL).
- **The public pages**: the payload carries `hostUrl`; the calendar card and
  the event page read *Register with the host* and open the link in a new
  tab; the event page hides our sign-up form. The register endpoint refuses
  with the link. No registrations, confirmations or attendance for such an
  event (D3-4, "for now").
- **One rule**: `events/visibility.hosted_outside`, counted only on a Public
  online event. A spec field may now carry several conditions
  (`cfg.rules_of`): `show_when` all of them, `editable_when` any;
  `/events/api/fields` sends both as lists.
- Staff guide: `event-administration.md`, *An event run by an outside host*.

## [0.319.0] — 2026-11-12

**feat: invented training addresses never leave the system; the training-data
scripts can load the Association's system.** Association ruling 77 (11-12-26)
loads crm-test's training data into the Business Mentors Association's system,
which is a real chapter as well as the training system, so its shared mailbox,
Drive and members group stay switched on. Plan:
`prds/chapter-network/deployment-guide/association-training-data-plan.md`
(Doug chose option A, 11-12-26).

- **New setting `SANDBOX_ADDRESS_DOMAIN`** (System Settings → Email → *Sandbox
  address domain*, read per call, **empty by default, so nothing changes until
  it is set**). Set, the applications never send mail to (`core/gmail.py`,
  refused before Google is called; a compose shows the reason, not "try
  again"), share a Drive folder with (`core/gdrive.py`, recorded as "not
  possible", so no retry and no alert), add to a Google group
  (`core/google_directory.py`) or push to the mailing service
  (`core/mailing_sync.py`; one already on a list is removed) an address on that
  domain or its subdomains. One module, `core/sandbox_addresses.py`.
- **The demo campaign links job** (`campaigns/sandbox_demo.py`) also runs on a
  deployment that sets the sandbox address domain. The nightly reset itself
  still refuses everything but crm-test.
- **The sandbox scripts name the two training systems and refuse every other
  CRM** (`scripts/sandbox/targets.py`: crm-test and
  crm.businessmentorsassociation.org, matched by exact host name — the old
  test only looked for "crm-test" anywhere in the address). Each takes
  `--env-file` for the Association's credentials (read with a parser; its
  values win). Records are written in crm-test's terms and localised: the
  address domain, the organization's name and the application's address
  become the target's. crm-test's dry runs are unchanged. The training
  sign-ins are named before the @, and the domain after it comes from the
  target (`cbmentors.org` on crm-test, `sandbox.mentorsassociation.org` on the
  Association's system).


## [0.318.4] — 2026-11-11

**fix: one database connection pool per process.** `OPEN-ITEMS.md` #79,
Doug's ruling 11-11-26. Production's deploy of v0.318.2 was rolled back
because the new container found no free database connection: production's
database allows 22, and every data store built its own pool (twelve per
process, in both the web and the worker), each keeping a connection open once
used. Every store now borrows one engine per database and event loop
(`core/store.shared_engine`; 5 kept plus 5 overflow). A store's own `dispose`
no longer closes anything, because several stores are built and disposed per
request; the lifespan, the worker's exit and the boot-time settings read close
the shared pool (`dispose_shared_engines`). Measured locally (web plus worker
on Postgres 17): 4 connections before, 2 after. A guard test fails on a store
that builds its own engine. Alembic and the scripts keep their own engines;
they run in their own processes.


## [0.318.3] — 2026-11-11

**fix: Add Co-Mentors opens the picker alone.** Found on crm-test checking
v0.318.2: the open co-mentor picker also drew the old one-item menu under the
button, because the menu was drawn whenever the button's open state matched.
The menu is now drawn only for the menu state (`sessions/frontend/app.js`).


## [0.318.2] — 2026-11-11

**feat: Client Management's add buttons say what they add.** Doug's request
11-11-26 (`OPEN-ITEMS.md` #78). On an engagement's Details tab the Client
Contacts card's "+ Add" now reads **Add Client Contacts** and still offers
*Select existing contact* or *Create new contact*. The CBM Contacts card's
"+ Add" now reads **Add Co-Mentors** and opens the co-mentor picker at once;
its one-item menu is gone, and the picker is titled "Add a co-mentor". Partner
and Funder Management are unchanged (`sessions/frontend/app.js`, one shared
frontend keyed by the page's address).


## [0.318.1] — 2026-11-11

**fix: a CBM member can no longer be attached as a client record's contact.**
Doug's report 11-11-26 (`OPEN-ITEMS.md` #77). On production a mentor attached
Doug's own Contact to a client engagement with the Contacts tab's "add
existing contact" picker, then removed it. The attach had copied the
engagement's company onto the Contact, and removing it leaves the company by
design, so every CBM contacts card showed Doug with that client's company.
Creating a contact already refused a member's email; attaching one did not.
Both paths now give the same refusal ("… is a CBM member. Add them on the CBM
contacts card instead.") before anything is written (`sessions/details.py`,
`_refuse_cbm_member`). The production Contact was repaired by hand the same
day.


## [0.318.0] — 2026-11-10

**feat: Client Administration shows the Last Contact Date; column edges are
easier to grab on every grid.** Doug's request 11-10-26.

- **Last Contact Date column** in the engagement grid, between Assigned Date
  and Days Pending. It reads `CEngagement.lastContactDate`, the field Client
  Management keeps current. It is sortable and searchable, and shows "—" when
  no contact is recorded. Display only.
- **Resize handles (shared grid, `frontend/shared/grid.css` and `grid.js`).**
  A pinned heading is drawn as its own layer, so the 9px handle that hung 4px
  over the next heading lost that half under it, leaving a 5px target on
  Client Administration, Submission Admin and Marketing Management. The handle
  now sits wholly inside its own heading, 12px wide, with a full-height line
  on the column edge. Dragging keeps the resize cursor and selects no text.
  The last column's edge now resizes too; before, that column always took the
  leftover room, so dragging its edge did nothing. Reset columns restores the
  fill.


## [0.317.2] — 2026-11-09

**fix: the mentor request's review step names the chosen mentor.** Found on
crm-test at Stop 6 of `prds/chapter-website-plan.md`. A visitor sent from a
mentor's profile on the chapter website arrives with that mentor already
selected on step 2, but Review & Submit did not list them, so the visitor
could not see the choice still stood. The review now shows **Requested
mentor**, by name, or "—" when none is chosen. The row appears only when the
mentor list was offered on the form. Display only; what is submitted is
unchanged.


## [0.317.1] — 2026-11-07

**fix: a newsletter signup lost its campaign.** Found on crm-test at Stop 5 of
`prds/chapter-website-plan.md`. The capture lookup worked: the link token
arrived at delivery as the right campaign. Delivery then checked Contact for
the campaign link under its custom-entity name, `outreachCampaign`, but on
Contact and Account the CRM stores it as `cOutreachCampaign`. So it dropped
the campaign, logging "Contact has no outreachCampaign link". The newsletter
form is the first public form whose only record is a Contact.
`attribution.valid_campaign` now checks the prefixed name on native entities.
A new test covers this.


## [0.317.0] — 2026-11-07

**feat: campaigns through the chapter website, and the newsletter signup form —
pieces D and E of `prds/chapter-website-plan.md`.**

- **A campaign link can now open a page on the chapter website** (Association
  ruling 35), on a deployment with `WEBSITE_API` on. The Links tab has a new choice, *A page on the chapter website*,
  where staff type the page's path, such as `/mentors/`. The link sends the
  visitor to that path on **Organisation website** with `?cmp=<link token>`.
  The website address comes from the setting, never from what staff type, so a
  link can never send anyone to another site. A person's lead code does not
  travel through the website.
- **A link token alone now credits its campaign** (decision 4.1). Before this,
  a form arriving with `link=` and no `campaign=` saved the token and credited
  nothing. Capture now looks the token up in the applications' own database
  (never the CRM) and fills in the campaign. An unknown token credits nothing,
  and the submission is never at stake.
- **The website button that brought a visitor is written on the lead**
  (decision 4.4). The forms read `?placement=` into the payload's
  `button_placement`, and a new lead records it in `CProspect.buttonPlacement`
  when the CRM has that field.
- **The newsletter signup form at `/newsletter/`** (Association ruling 43),
  behind the new switch `NEWSLETTER_FORM`. While the switch is off, its page
  and its intake address answer 404 (the new `FormSpec.enabled_flag`).
  - A new subscriber becomes a Prospect Contact with `cMarketingOptIn` set, so
    the existing mailing-list sync passes them on.
  - A known person gains the consent and has an empty first or last name
    filled in; nothing else about them changes.
  - The consent tick is required.
  - The lead source is *Newsletter signup*.
- **The CRM change** (`crm-plans/chapter-website.json`,
  `chapter-website-crm-handoff.md`) adds the `buttonPlacement` field, the
  *Newsletter signup* lead source and the *Newsletter* receipt form value.
  Applied through the API on crm-test; production and Boston are owed.

The newsletter form has no SMS tick, because it asks for no phone number. The
guard test that requires one on every public form now exempts it, with the
reason; the question is open for Doug.


## [0.316.0] — 2026-11-07

**feat: forms in website frames — piece C of `prds/chapter-website-plan.md`.**
Built dark: `FORM_FRAMING` is off by default. While it is off, nothing changes
for any site that frames a form today.

- **With `FORM_FRAMING` on, the frame allow-list applies.** Each public form
  page sends `Content-Security-Policy: frame-ancestors 'self'` followed by the
  chapter website addresses (`WEBSITE_ORIGINS`), so only the chapter website
  may show a form in a frame.
  **Cleveland's website frames three production forms today** (the contact
  page, request a mentor, and the QR code page). It must be in
  `WEBSITE_ORIGINS` before production switches this on (`OPEN-ITEMS.md` #72).
- **Every public form loads `/assets/frame.js`.** Inside a frame, the form
  reports its height so the frame fits it with no scroll bar of its own. The
  height is sent only to the chapter website's addresses; the prototype sent
  it to any website. While the switch is off, the script is empty.
- **A form opened with `?embed=1` loads `/assets/embed.css`.** That stylesheet
  is built from the Website colours and fonts, and drops the form's own
  heading, footer and background (WT-56b, decision 4.2). A colour that fails
  its check is left out.
- **The intake form reads `?mentor=`.** It takes either the mentor's page name
  or the mentor's CRM id, and preselects that mentor when they are on the
  roster. An unknown value leaves the dropdown unselected.
- A Feature readiness row for the switch.

Checked in a browser: a page on another port framed the intake form. The frame
took the form's height (692 pixels), the form's own heading and footer were
gone, and the test colour applied.

The full-screen link for a frame that fails (WT-58) is the chapter
connector's job; the prototype already shows one.


## [0.315.0] — 2026-11-07

**feat: the chapter website's key pages — piece B of `prds/chapter-website-plan.md`.**
Still behind `WEBSITE_API`, and each page also needs its own switch in the
Website group.

- **Mentors, events and recordings can now be switched on.** Partners, sponsors
  and client stories are still refused.
- **`GET /api/website/pages/{mentors|events|recordings}` and
  `/pages/mentors/{slug}`** answer `{title, description, html}`. This is the
  content the chapter connector places into the website's pages.
  - A mentor appears when Active and Public profile is ticked.
  - A mentor not taking clients still appears. Their button explains why it
    leads to the general request form.
  - The mentor's About text is cleaned: no scripts, no styles, no class names,
    and only http, https and mailto links.
  - Events and recordings reuse the public programme's own reads and
    visibility rule.
- **`/api/website/sitemap`, `/api/website/mentors.json?q=` and
  `/api/website/mentors/{slug}/photo`** serve the sitemap, the mentor search and
  the mentor photographs.
- **`/assets/website.css` and `/assets/search.js`** are the prototype's styles
  and search script, copied in.
- **Every class name starts with `cmw-`.** A test now checks every page and the
  stylesheet (ruling 33, WT-44).
- **The CRM is read at most once per `WEBSITE_CACHE_SECONDS`** (300 by default,
  a new setting in the Website group). The search filters that copy, so a
  visitor typing never reaches the CRM. When the CRM cannot be reached, the last
  copy is served; with no copy at all, the address answers 503.

Checked read-only against crm-test's real data: 2 mentors appear, their
photographs load, and the search works.


## [0.314.0] — 2026-11-07

**feat: the chapter website's settings — piece A of `prds/chapter-website-plan.md`.**
Built dark: `WEBSITE_API` is off by default, and while it is off every new
public address answers 404.

- **A Website group in System Settings** (decision 4.2). The organisation
  name, acronym, postal address, logo address, website address, website menu
  and design-token override moved there from Presentation. Their keys did not
  change, so nothing that reads them changed. The group adds:
  - the website's eight colours and two fonts;
  - the chapter's contact email, telephone, employer identification number,
    donation payment page and social media addresses;
  - one switch per key page.

  Each value is checked on save.
- **A key page this release cannot serve is refused on save**, with the reason
  (WT-10). In this release that is every page. It also reads off in what the
  website receives, whatever is stored.
- **`GET /api/website/settings`** answers in the shape the Association's chapter
  connector already reads (contract version 1). A value that fails its check
  is left out rather than passed on.
- **The logo and header graphic are uploaded in System Settings** (decision 4.3),
  stored in the new `website_image` table (migration 0042, kept by the sandbox
  reset) and served at `/api/website/images/{logo|header}`. Only PNG, JPEG and
  WebP up to 2 MB are accepted, checked by the file's own bytes. SVG is refused,
  because it can carry a script. When no logo is uploaded, the hosted
  Organisation logo URL is used instead.
- **`WEBSITE_ORIGINS`** names the chapter website. Only that website may read
  `/api/website/…` from a visitor's browser. The website is never added to
  `allowed_origins`, which covers every address of the application.
- A Feature readiness row for the connection.

Not in this release: applying the Website colours to the applications' own
pages and forms. Doing that now would change Cleveland's production colours,
so it comes with the framed forms (piece C), behind that piece's switch.


## [0.313.2] — 2026-11-06

**fix: old-and-new values, from the independent review of v0.312.0**
(mentor login integrity step 5b). The review found no way to reach a
History tab in Client Management.

- **The Partner and Funder Details save posted a new stream note on every
  save in production, whatever `RECORD_HISTORY_TAB` said** — on the
  partner, its company or its contact, which a mentor may also read. It now
  writes the action history only (`log_action`), as this save posted no
  note before.
- **The event save could record every field as changed**: the form sends
  every field, and a failed read before the save made all of them look
  new. It now compares the read it already made with the record the save
  returns — before Zoom's own writes, so a Zoom join link is never
  recorded as the person's change — and two extra reads are gone.
  Generally, without both reads only the field names are recorded.
- A link whose name does not come back is recorded by field, never by id;
  long text is clipped to 2,000 characters when recorded; an unlabelled
  field reads humanised in the summary.
- The engagement popup's Edit button no longer hides on the History tab.

Not changed, for Doug: Company and Contact edits made from a partner's
Details tab are recorded on the company or contact, which have no History
tab; and the ruling's "each mutating endpoint" is not yet met by presenter
edits, contributions, grants and deliverables, co-manager changes and the
close-date stamp (`OPEN-ITEMS.md` #66).

## [0.313.1] — 2026-11-06

**fix: the activity page, from the independent review of v0.313.0**
(mentor login integrity step 6).

- **An application action's changes to linked records read as "In the
  CRM directly".** An Assign merges the mentor onto the engagement's
  contacts, client profile and company as the signed-in person, and each
  of those records' Assign notes stood alone. A CRM note by the same person
  within the minute of an application action is now credited to that
  application, keeping its own record.
- **A person's System Settings changes were missing**: that page records
  the login name, not the display name. The action history is now asked
  for the person's name, login name and email address.
- **"System" with the application's account unidentified** would have
  listed everybody's CRM changes; it now lists none and says why.
- **The two sources are cut to the span both cover** when either stops at
  its 1,000-row cap, so no note loses the row it folds into.
- **The CRM-notes read keeps the pages it had** when its 12 seconds run
  out, and says so in words for staff — one notice, not two.
- Notes on email, conversations, intake receipts, the action log, logins
  and notes are left out in the query itself (their names are subjects or
  submitters, and they used up the row cap).
- The person asked about must be a login id; an unknown one is a 400 in
  words, and nothing else reaches the CRM's address.
- The branding guard now scans `activity/`; the `/setup` gate is labelled
  "System Management"; `scripts/measure_note_read.py` times the page's own
  read, every page.

Not changed, for Doug: the page's address answers while the switch is off
(the data does not), as Marketing Management's does; user ids ride in the
person list's values, never shown.

## [0.313.0] — 2026-11-06

**feat: the activity page** (mentor login integrity plan, step 6 — § 4.5;
`OPEN-ITEMS.md` #66). New switch `ACTIVITY_PAGE`, **off by default**, at
`/setup` → Features, and its team gate `SYSTEM_MANAGEMENT_ALLOWED_TEAMS`
(default `System Management Team`) at `/setup` → Gates. No migration; no
CRM change. **The team does not exist yet on any CRM**, and its name waits
on Doug's ruling (reuse, rename or a new team); administrators pass
regardless, so the page can be reviewed before the team exists.

- **`/activity/`** (portal tile "Activity"): choose a person — any login,
  active or not, or "System" for the application's own jobs — or a date
  range, or both, and see every change found, newest first, in the History
  tab's line format plus a **Record** column ("Mentor: Matt Mentor"; never
  an id). The History panel's date, person and kind filters then narrow
  it, and **Export CSV** writes what they show, one row per field change
  (a cell starting with `=`, `+`, `-` or `@` is defused for spreadsheets).
- **Both sources, under the key-based account:** `CActionLog` by the
  person's name (or every `System: …` actor) and date, and the CRM's own
  Create, Update and Assign notes across record types by author and date
  (crm-test, 11-06-26: 120–160 ms). Each record's lines are merged with the
  History tab's rule, so an application save folds its CRM note there too.
  Notes on the action log itself, on logins and on notes are left out.
- **When the CRM-notes read takes over 12 seconds** — production, until
  step 0's production half lands — the page lists the application history
  alone and says so. `scripts/note_reads.sh` (read-only, production's web
  container) times that read once this release is deployed.
- Mentor Status-Admin entries keep their two-team restriction here too.

## [0.312.1] — 2026-11-06

**fix: the History engine, from the independent review of v0.311.0**
(mentor login integrity step 5a). The review checked the merge rule
against real notes on crm-test (Matt Mentor's training record, changed and
put back): an ordinary Mentor Administration save shows once, labelled
Mentor Administration, with old and new values; a direct change shows as
"In the CRM directly" under the right person; Posts are excluded; no id
reaches the browser. It found nine faults, all fixed:

- **Provisioning, a save that repaired the login link, and the status
  sweep's login fix showed their CRM notes as "In the CRM directly".** A
  Provisioning row now explains the Update and Assign notes it caused; a
  row that moved a login link explains an Assign note.
- **A direct edit made within the minute could hide inside an application
  line** when it shared one field. A note folds only when every field it
  carries is one the row moved.
- **The values table inside a line was a nested table**, whose headings
  the shared grid took for its own (sorting by "Old value", resizing over
  closed lines). It is a grid of cells now.
- A 200 with an unreadable body from either source now degrades to the
  other source instead of failing the tab.
- A failed read of the key-based account is no longer cached for an hour.
- A recorded sentence is cleaned of record ids and quoted CRM error bodies.
- A status change whose field the note also lists no longer reads "set to
  blank", and a status change is always kind Status Change.
- An Assign line no longer shows an empty values table; the panel sends a
  signed-out person to the portal; two quick clicks cannot draw the older
  answer.

Still owed from the review: the stream read as a real non-administrator on
the Mentor Administration Team (no such login was available).

## [0.312.0] — 2026-11-06

**feat: the History tab in Client Administration, Partner and Funder
Management and Event Administration, and old and new values everywhere**
(mentor login integrity plan, step 5b — § 4.5; ruling Q5.4;
`OPEN-ITEMS.md` #66). Same switch as v0.311.0, `RECORD_HISTORY_TAB`,
**off by default**. No migration; no CRM change.

- **Client Administration:** the engagement popup gains Details | History
  tabs (hidden while editing). `GET /assignments/api/engagements/{id}/history`.
- **Partner and Funder Management** (one code path, `DomainConfig.history_tab`):
  a History tab last in the tab bar.
  `GET /{partnersessions|sponsorsessions}/api/records/{id}/history`.
  **Never Client Management:** the same router factory serves it, and its
  endpoint answers 404 on the server whatever the switch says.
- **Event Administration:** a History tab beside Campaigns.
  `GET /events/api/events/{id}/history`.
- **Ruling Q5.4 (Doug, 11-06-26, option A): old and new values.** Each
  endpoint reads the fields it writes before and after the write
  (`core.history.snapshot`, best-effort) and records only what moved in
  `CActionLog.details["fields"]`, with `same_value`'s normalising rule; a
  link by its name, never its id; never a password or a key. The stream
  note stays value-free. Where the read after the write fails, the field
  names alone are recorded — never a guess.
  - Client Administration: the Edit-mode save, the Internal notes cell
    (now recorded at all — in `CActionLog` only, no stream note, because a
    mentor reads the engagement's stream), Assign and Reassign (the mentor
    and the status).
  - Partner and Funder Management: the Details tab save of the profile,
    its company and its contacts (each recorded on the record saved — it
    was not recorded at all before), the status picker, the primary
    contact. The status picker records values in all three domains.
  - Event Administration: the event save.
- Values appear from this release on; older lines show field names only
  and say so.

## [0.311.0] — 2026-11-06

**feat: the History tab in Mentor Administration** (mentor login integrity
plan, step 5a — § 4.5; `OPEN-ITEMS.md` #66). New switch
`RECORD_HISTORY_TAB`, **off by default**, at `/setup` → Features. No
migration; no CRM change.

- **A History tab on each mentor profile** lists what changed, newest
  first: when (in the reader's local time), who (a person, or "System" and
  the job), where (which application, or "In the CRM directly") and what,
  in one sentence. Opening a line shows each field's old and new value.
  Filters: date range, person, kind of change.
- **Two sources, one rule** (`core/history.py`). The application's action
  history (`CActionLog`, read under the key-based account — no staff or
  mentor role reads it) is the authority for application actions. From
  the CRM's own record notes, read as the signed-in person, only Create,
  Update and Assign notes are taken, never a Post. An Update note with the
  same person, overlapping fields and within 90 seconds of an action
  history row is folded into that row, so an application save shows once
  and supplies the values the row lacks. A change by the key-based account
  is "System". The person is matched by name: `CActionLog` keeps no actor
  id (read on crm-test 11-06-26).
- **The signed-in person's own read of the profile gates the tab.** Every
  read is paged at 200 and stops at 1,000 rows per source, saying so.
- **Never shown:** record ids (a value that looks like one is blanked),
  raw data, markup, passwords or keys. Lines recorded before values were
  kept say that only the field names are known.
- **Tracked fields are detected** from the CRM's own definitions; a record
  type with none (production, until the tracked-fields handoff) still shows
  the action history and says why the CRM's changes are missing.
- **Mentor Status-Admin entries** (the staff-notes plan, not built yet)
  are shown only to the Mentor Administration and Client Administration
  teams: `history.RESTRICTED_ACTIONS`, keyed on the action type
  `Mentor Status-Admin`.
- **Shared parts for the next releases:** `frontend/shared/history.js` and
  `history.css` (the panel, on the shared grid, with a CSV writer for the
  activity page) and `core.history.value_changes` / `same_value`, the
  one normalising rule ruling Q5.4's value recording uses. Mentor
  Administration's `_same_value` is now that rule.

## [0.310.0] — 2026-11-05

**feat: the report on work in the CRM's own screens, and shared-account
sign-ins** (mentor login integrity plan, step 4c, items 8 and 9 — § 4.2;
`OPEN-ITEMS.md` #66). **Doug's C2 ruling, 11-05-26: they run on the web
component**, which already holds the administrator account; the worker is
not given it. New switch `INTEGRITY_CRM_USE_REPORT`, **off by default**,
at `/setup` → Features, and three settings at `/setup` → Email:
`INTEGRITY_SHARED_ACCOUNTS`, `INTEGRITY_EXCLUDED_LOGINS` (default
`crm.config`), `INTEGRITY_APP_ADDRESSES`. No migration; no CRM change.

- **Once a day, an hour before the check**, the web component reads the
  last 24 hours of the CRM's Action History (creates, changes, deletes)
  and sign-in log as the administrator, and records two new conditions in
  the login fault list and the integrity digest: **8** — a person who
  created, changed or deleted records in the CRM's own screens, with
  counts per record type; **9** — a sign-in to the CRM's own screens by a
  shared account (`admin`, and `admin@` and `mentoradmin@` the mentor
  email domain, unless the setting names others).
- **Screens versus this application** is told by network address, as in
  `scripts/crm_direct_use_report.sh`: an address is the application's
  when the key-based account used it, when three or more logins used it in
  the window, or when `INTEGRITY_APP_ADDRESSES` lists it. Summaries never
  print an address. The configuration, provisioning and key-based
  accounts are never reported for edits.
- **From the release review:** the "three or more logins on one address"
  rule is not used — three staff behind one office connection would hide
  the use this reports. With no application address known (the key made
  no change and no logged sign-in that day, and the setting is empty) the
  run reports nothing and says why. A failed run — the administrator
  sign-in refused, say — is retried once, 30 minutes later, then waits a
  day: a sign-in retried all day would lock the provisioning account out.
  Lists are paged by id, so rows sharing one second are never skipped.
  Before switching on in production, set `INTEGRITY_APP_ADDRESSES` to
  production's outgoing addresses if the key alone does not reveal them.
- **Once a day without a separate guard**: each finding's key carries the
  day, so a restart or a second web copy records nothing twice, and a
  restart past the hour waits for tomorrow. The next daily check closes the
  previous day's findings. A day with more than 20,000 rows in either list
  fails the run and records nothing; production's sign-in log measurement
  (`scripts/c2_reads.sh`) is owed before the switch goes on there.



**feat: the no-profile sign-in alert (condition 7)** (mentor login
integrity plan, step 4c, first part — § 4.2; `OPEN-ITEMS.md` #66). New
switch `INTEGRITY_SIGNIN_ALERT`, **off by default**, at `/setup` →
Features (web). No migration; no CRM change.

- When a login with no mentor profile opens **Client Management** or **My
  Mentor Profile**, the web component records it as a condition-7 fault
  and, while `INTEGRITY_DIGEST` (the emailing switch) is on, emails the
  integrity recipients at once. At most once per login per day (in
  `LOGIN_INTEGRITY_TZ`); the event shows in the Login faults list and the
  next daily run closes it.
- **Only a login on a mentor team** (Mentor, Partner Management or
  Sponsor Management — the teams condition 5 reads) is reported; an
  administrator or staff member with no profile opens the page freely.
  Each process reads the CRM for a given login once a day at most, however
  often the page reloads. An event closes at the first daily run of a
  later day.
- **Confirmed under the key first**: the page read the profiles as the
  person; a profile the key-based account can see is no fault. Runs after
  the response, so the page never waits; a failure only logs. A login on
  several profiles (the strict choice refusing) is condition 1's job, not
  this one; Partner and Funder Management do not trigger it.
- **Owed, waiting on Doug's ruling (check C2):** the direct-use report and
  the shared-account report. `scripts/measure_signin_log_read.py`,
  read-only, times one day's read of the sign-in log and Action History as
  the administrator, in the web container, to inform that ruling.

## [0.308.0] — 2026-11-05

**feat: the integrity digest, the login fault list, acknowledging and the
badge** (mentor login integrity plan, step 4b — § 4.2; `OPEN-ITEMS.md`
#66). New switch `INTEGRITY_DIGEST`, **off by default**, at `/setup` →
Features, and the recipients setting `INTEGRITY_DIGEST_TO` (*Login fault
recipients*, `/setup` → Email; empty falls back to `ALERT_EMAIL_TO`). No
migration; no CRM change.

- **Emailing is its own switch.** `LOGIN_INTEGRITY_CHECK` (4a) records;
  `INTEGRITY_DIGEST` tells people. This is how "the first run on
  production and Boston reports only" is met: Doug turns the digest on for
  an instance after reading its 4a report. No code decides what a first
  run is — an empty fault table would make every crm-test night a first
  run, and crm-test would never email.
- **The integrity digest** (named so beside the existing daily email
  digest): straight after each daily check, one email listing every open
  fault nobody has acknowledged, grouped by condition, new ones marked
  `NEW`, each with a link to its mentor in Mentor Administration
  (`/mentoradmin/?mentor=<id>`), plus counts of acknowledged and fixed
  faults and a link to the list (`/mentoradmin/?faults=1`). It repeats
  each day while any fault is open and unacknowledged; nothing open, no
  email. Sent through the alert mailer as "Login Integrity".
- **The fault list** in Mentor Administration (**Login faults** on the
  roster's toolbar, red with a count when any is unacknowledged): each
  open fault, its mentor linked, when first found, and **Acknowledge** —
  a note is required ("known — being handled"). The acknowledgement stays
  in the list (who, when, the note), leaves the email, and is recorded in
  the action history as *Login Fault Acknowledged* (`CActionLog` only —
  no note on the mentor's own stream, which the mentor can read).
- **The badge**: a red second badge on the portal's Mentor Administration
  tile counts open, unacknowledged faults, beside the tile's own
  new-applications count, for the Mentor Administration Team.
- **"Staff have been told" is now true.** `MANAGER_PROFILE_STRICT`'s
  message (v0.305.0) says so. Step 2's guards report a refused repair as a
  log line only; condition 1 finds the same fault at the next daily run,
  so with the digest on, staff are told the next morning. Turn
  `MANAGER_PROFILE_STRICT` on in production only after `INTEGRITY_DIGEST`.

## [0.307.0] — 2026-11-05

**feat: the daily login integrity check, report only** (mentor login
integrity plan, step 4a — `prds/mentor-login-integrity-plan.md` § 4.2;
`OPEN-ITEMS.md` #66). New switch `LOGIN_INTEGRITY_CHECK`, **off by
default**, at `/setup` → Features (worker). **Migration
`0041_login_integrity_fault`**; no CRM change. **Sends no email of any
kind.**

- **Once a day** the worker reads every mentor profile, every login and
  every mentor's own Contact under the key-based account (check C1) and
  records six conditions as faults: one login on several mentor profiles;
  a CBM email that differs from its login; one CBM email on several mentor
  profiles; an Approved or Active mentor with no login; an active login on
  the Mentor, Partner Management or Sponsor Management team linked to no
  mentor profile; a mentor's own Contact carrying a login that is not its
  profile's. Address comparisons ignore case.
- **When:** `LOGIN_INTEGRITY_HOUR` (default 7) in `LOGIN_INTEGRITY_TZ`
  (default America/New_York), both at `/setup` → Email. On crm-test a time
  between 04:00 and 06:00 UTC moves to 06:00 UTC: the CRM is restored at
  04:00 and the application's database at 05:00, and between the two the
  data disagrees by design. The switch and the hour are read on every
  pass; switching on waits for the next scheduled hour.
- **Fault state lives in the application's database**
  (`login_integrity_fault`), so a deploy resends nothing, a fault the check
  no longer finds closes itself, and a fault that comes back is a new row.
  A CRM read that fails part-way changes nothing. On crm-test the table is
  emptied by the nightly reset (`RESET_TABLES`), so every fault reads as
  new each morning; that is expected.
- **How to read it:** one line in the worker log per run —
  `login integrity check: N open (c1=… c6=… c7=…), N new, N closed; read …`
  — and `scripts/integrity_report.py`, read-only, run inside the container:
  without arguments it prints the open faults; with `--live` it runs the
  six conditions against the CRM now and records nothing, which is how a
  production or Boston backlog is read before the switch is on.
- **A short read fails the run** (from the release review): a login, a
  Contact or a team the CRM's list left out — a narrowed grant, a renamed
  team — makes the run change nothing and log why, rather than close faults
  it did not see or report every mentor's login as missing. A login or
  Contact that answers 404 on its own is really gone and is reported as such.
  A team gate naming a team this CRM lacks fails every run until corrected.
- David Weissman's record (§ 6) is found under conditions 1, 3, 5 and 6.
  That is correct; it is not repaired by this release.

## [0.306.0] — 2026-11-05

**feat: the mentor CBM email locks once a login exists, and is checked
before then** (mentor login integrity plan, step 3 —
`prds/mentor-login-integrity-plan.md` § 4.4; `OPEN-ITEMS.md` #66). New
switch `CBM_EMAIL_LOCK`, **off by default**, at `/setup` → Features. No
migration; no CRM change.

- **With a login**, Mentor Administration shows the CBM email as the
  login's user name, read-only, with a line saying why: "Locked: this
  mentor has a login (…). An administrator changes the login, the Google
  mailbox and this field together." The server refuses a change too, before
  anything is written. On 10-16-26 someone typed Doug's address into David
  Weissman's profile; this is that field.
- **Before a login exists**, a typed address is saved only when it is on
  the chapter's mail domain (`MENTOR_EMAIL_DOMAIN`), is no login's user
  name, and is no other mentor profile's CBM email — and it is saved in
  lower case. A lookup that fails stores nothing. The checks are the ones
  `_reserve_cbm_email` already makes for provisioning; the login lookup
  runs under the key-based account.
- A surname change still has no path in the application (plan § 4.4: an
  administrator changes the login, the mailbox and the field together).


## [0.305.0] — 2026-11-05

**feat: login repairs stop when the login data disagrees; a stricter
mentor profile choice** (mentor login integrity plan, step 2 —
`prds/mentor-login-integrity-plan.md` § 4.3; `OPEN-ITEMS.md` #66). Two new
switches, both **off by default**, both at `/setup` → Features. No
migration; no CRM change.

- **`LOGIN_REPAIR_GUARDS`** — the three places that copy a login between a
  mentor profile and its Contact act only when the data agrees, and
  otherwise leave it and log a fault (a WARNING starting
  `login-integrity:` in the runtime log; the daily check of step 4 will
  carry it to staff):
  - the **nightly clean-up's Phase A** copies a profile's login onto its
    Contact only when that login is on that one profile and matches its
    CBM email (ignoring case). Its summary line gains `loginConflicts`.
    This is the job that spread the 10-16-26 fault the next night.
  - **`reconcile_user_links`** (every Mentor Administration save and
    Update Mentor Status) applies the same rule in that direction, and
    fills an empty profile login from the Contact only when the Contact
    carries exactly one login, no other profile carries it, and it
    matches the CBM email. A check that cannot run refuses.
  - **provisioning** links an existing login found by the CBM email only
    when no other mentor profile carries it; otherwise the status window
    says so and nothing is linked or created.
  - **My Mentor Profile's heal-on-access** (a fourth path, found in
    review) copies the signed-in login onto the profile's Contact under
    the same rule as Phase A.
  - With the switch on but no key-based account to check with, nothing is
    copied.
  The guard reads run under the application's key-based account (staff
  roles cannot read logins; the key reads them all — check C1).
- **`MANAGER_PROFILE_STRICT`** — a login on several mentor profiles opens
  only the one Active profile whose CBM email matches the login. Otherwise
  Client Management and My Mentor Profile show no records and the plan's
  message, "Your login is linked to more than one mentor profile — staff
  have been told." The login's user name is read with the key-based
  account; the fault is logged at most once an hour per login. Every
  other caller of the profile choice (My Email,
  calendar, templates, events) follows the same rule. With production's
  data as it stands, Doug's own login still resolves to his profile (C5).


## [0.304.0] — 2026-11-05

**feat: Mentor Administration records every change in the action history**
(mentor login integrity plan, step 1 — `prds/mentor-login-integrity-plan.md`
§ 4.1; `OPEN-ITEMS.md` #66). No switch: it rides the existing `CActionLog`
feature detection. No migration; no CRM change.

- **Every mutating Mentor Administration action** writes an action history
  entry: the save (each field that moved, before and after), the teams
  change (teams added and removed, by name), document upload, archive and
  restore, and **Update Mentor Status** (one entry per mentor it changed:
  a login link it wrote, or a record status it updated). Before this, only
  provisioning was recorded.
- **The stream note names what changed, never the values** (nor a
  document's file name) — a mentor can read their own profile's stream. The values go only to `CActionLog`,
  which no mentor, partner or funder role reads (check C8, both CRMs).
- **The login links a save or the sweep writes are now reported**
  (`service.reconcile_user_links` returns what it wrote). This is the path
  that spread the 10-16-26 fault; it is now visible.
- **Two background jobs record their writes**, as "System: nightly
  clean-up, …": Phase A (a login added to a mentor's Contact, on the mentor
  profile) and the partner and funder team reconciliation (one entry per
  record it healed). No stream note: nobody acted.
- **Fix:** a failed provisioning run was logged with outcome `Failure`,
  which is not one of the CRM's options (`Success` / `Partial` / `Failed`,
  both CRMs), so the CRM refused every such row. It now sends `Failed`.
- A save reads the record once more first, to know what moved (two CRM
  reads). Nothing moved, nothing recorded.


## [0.303.5] — 2026-11-04

**fix: closing the CRM connection pool no longer touches a dead event
loop** (`OPEN-ITEMS.md` #67). No switch change; no migration; no CRM change;
no change in a running app.

- `core/espo.close_shared_http` drops a pool built on an earlier event loop
  instead of closing it. Closing it raised "Event loop is closed", which
  failed `test_disabled_returns_503` in every full test run (it passed
  alone). Only tests run more than one loop; in the app the pool always
  belongs to the running loop and is closed exactly as before.
- New test: a pool from a dead loop is dropped, and the running loop's pool
  still closes. The full suite runs clean (3,283 passed).


## [0.303.4] — 2026-11-04

**fix: three small faults in Marketing Management, found on the M5 live
pass.** No switch change; no migration; no CRM change.

- The Leads grid's *Last activity* column showed the date a lead was
  created. Its read never asked the CRM for the last change
  (`campaigns/leads.search` now selects `modifiedAt`).
- The *Log a call* dialog kept a refusal on screen after the choice that
  caused it was changed. Picking an outcome or typing a note now clears it.
- The Leads and Review grids' status line read "Sorted by createdAt". The
  default order has no column of its own; the shared grid now takes words
  for such a key from `opts.labels`, and the two grids name it *Arrived*.


## [0.303.3] — 2026-11-04

**fix: two small faults on Promote this event, found on the M10 live pass.**
No switch change; no migration; no CRM change.

- The Promote form cleared an earlier refusal only when the next answer
  came back, so the old red words sat beside a request that was already
  succeeding. It now clears them on the press.
- The list of people behind a number on the event's Campaigns tab wrapped
  in a narrow column; it now fills the width in columns of at least 22rem.


## [0.303.2] — 2026-11-04

**fix: the worker's event emails follow System Settings** (Doug's rulings
11-03-26 and 11-04-26, option 1 each; found during the production events
go-live). No migration; no CRM change; every switch keeps its value.

- **Event reminder emails** is read on every pass. The worker used to decide
  once at start-up, before System Settings' overrides load, so the switch
  did nothing there (the fault `OPEN-ITEMS.md` #34 records for the mail
  switches). Switching it on now runs the first pass at once. Each change of
  state is logged once: `event reminders enabled …`, `… switched off`, or
  `event reminders are switched on but cannot send: …`, naming what the
  worker lacks.
- **Worker-side event emails and the Zoom attendance pull need only the
  Events switch** (`EVENTS_ENABLED`), not staff sign-in. They checked
  `events_active`, which also needs `SESSION_SECRET`, a web-only secret, so
  on production every reminder, every confirmation sent at delivery and
  every attendance pull would have been refused (the worker log,
  11-04-26 05:23 UTC). `events/notify.notify_active` and
  `events/attendance.run_attendance_cycle` read the switch alone; the
  attendance pull is also decided per pass.
- Production's worker gets the switch from System Settings: *Events &
  Webinars* set On there reaches it on the next refresh. Web already has it
  from the deployment file, so nothing changes there.

## [0.303.1] — 2026-11-04

**feat: the encryption key can be rotated without re-entering a secret**
(`OPEN-ITEMS.md` #33, Doug's option B, 11-04-26). No migration; no switch.

- `APP_ENCRYPTION_KEY` may hold several keys separated by commas, newest
  first (`NEW,OLD`): new values are encrypted with the first, a value under
  any of them still decrypts (`core/crypto.SecretCipher`, Fernet's
  MultiFernet). One key behaves exactly as before.
- `scripts/rotate_encryption_key.sh` (inside the web container): a dry run
  counts every stored secret as on the newest key, to re-encrypt, or
  unreadable; `apply` re-encrypts the older ones in one transaction and reads
  each back. It covers the /setup secrets (value and previous value), Email
  Setup's Google service-account blob and the Constant Contact tokens, and
  never prints a secret. Then the key is set to the new one alone.

## [0.303.0] — 2026-11-03

**feat: Promote this event, the event's Campaigns tab, and the Calls tab's
side panel** (build plan §§ 7e.9 and 7e.10, step M10; rulings 97, 116 and
126's caller's link; plan approved by Doug 11-03-26, "run all four stops").
Two new switches, both off and read per request; no migration; no CRM
change.

- **`EVENT_PROMOTE`** (needs Marketing Management and Campaign lists).
  *Promote this event* on an event's page in Event Administration opens a
  form: one row per channel (email, text, postcard ticked; calls offered),
  each with a name and a list, preset to the channel's ready-made list. It
  makes one Draft campaign per ticked channel through the normal create
  path (`campaigns/promote.py`), each linked to the event, given a link to
  the event's page and sent to the chosen list. Everything is checked
  before anything is written; a channel switched off on the deployment is
  refused in words. The user needs both the Event Administration team and
  the Marketing Management team. Routes: `GET /campaigns/api/promote/options`,
  `POST /campaigns/api/promote`.
- **The event's Campaigns tab**: one row per campaign linked to the event,
  plus any other campaign a registration for it is credited to ("not
  linked"), with Reached (touches sent, delivered, returned or called),
  Registered and Attended, and a *No campaign* row. Each number opens the
  people behind it. Read under the org-wide key after the user's own read
  of the event. Routes: `GET /events/api/events/{id}/campaigns` and
  `…/campaigns/people`. A CRM without the registration's campaign field
  counts everyone under *No campaign* and says so.
- **`CALLS_PANEL`**: the Calls tab as ruling 116 drafts it — the count line
  ("3 left to call · 2 called today"), the brief at the top (folding), the
  columns Business, Person, Number, Level, Last attempt, Attempts and
  Campaign, a row planned for later at the bottom with its time, *Done
  today*, and a side panel with what we know, the person's own link with
  Copy, the call notes and four outcomes: No answer, Call again (a time
  from the shared date-and-time control), Interested, Not interested
  (stored as Declined). Recording one opens the next row.
- **The caller's link** (§ 7d.2, ruling 126): building a call list with the
  panel on mints each person's lead code under the API key; the panel shows
  the campaign's first active link plus the code. Codes and levels are read
  in one batched read per record type, never one per row.
- `calls.record_outcome` takes `call_again_at`; a time already past is
  refused. Off, the call list answers exactly as before.

## [0.302.4] — 2026-11-01

**fix: a search list with no room below opens upward** (open item #65,
part 2; Doug's ruling 11-01-26, option A). The company list in the email
composer's new-contact row opened below its box inside the dialog's
scrolling area, whose edge cut it off — only *No company* showed until the
dialog was scrolled. No switch; no migration; no CRM change.

- The list measures the room below and above its box inside any scrolling
  area; when below is too tight and above has more, it opens upward. Its
  height is capped to the roomier side.
- Both copies of the list — `frontend/shared/compose.js` and the Add a
  partner / Add a funder dialog's in `sessions/frontend/app.js` — carry
  the same `placeList`; a test keeps them identical.

## [0.302.3] — 2026-11-01

**fix: the email composer's note about unknown recipients names the
record** (Doug's wording 11-01-26). It said "isn't a contact on this
record"; it now says which record and what kind: "This recipient isn't a
contact on this partner (Cuyahoga Small Business Alliance). Leave "Add to
this record" checked to link them as a contact for Cuyahoga Small Business
Alliance …". Partner, funder and engagement on the three Management
screens; the plural reads "These recipients aren't contacts … as contacts
for …". A host that does not say the record's kind keeps the old wording.
No switch; no migration; no CRM change.

- `frontend/shared/compose.js` builds the note from `record.kind` and
  `record.name`; `sessions/frontend/app.js` passes the kind from each
  screen's record label.

## [0.302.2] — 2026-10-31

**fix: the email composer's company list holds every company, not the
first 50** (open item #65, part 1; plan approved by Doug 10-31-26). The
new-contact row's Company search box listed only the first 50 companies
alphabetically, so a company late in the alphabet never appeared as you
typed. No switch; no migration; no CRM change.

- `comms.service.search_companies` with no search text reads every
  company the user can read, 200 at a time (a bigger page is refused by
  the CRM) up to 1,000 — the same reach as the Add a partner dialog's
  list. With search text it still returns up to 50 matches, which is how
  Add & Send checks a typed name.

## [0.302.1] — 2026-10-31

**fix: a company chosen for a new contact in the email composer is the
contact's company** (Doug's ruling 10-30-26, option A — found on the
v0.302.0 live pass). The row's company, picked or typed as new, rode to
the server as `accountId` inside the field changes, where the Contact
field whitelist dropped it; the record's own company was stamped instead.
Every company chosen in that row since at least July was lost, and a new
one was created with nothing linked to it. No switch; no migration; no CRM
change.

- `sessions/router.py` takes the chosen company out of the changes and
  passes it to `sessions.details.create_contact` as `company_id`, which
  wins over the record's company. No company chosen: the record's
  company, as before.
- A contact matched by email is still reused and only null-filled; its
  company is not changed.

## [0.302.0] — 2026-10-30

**feat: the email composer asks before creating a company it does not
know** (Doug's ruling 10-30-26, option A — the Add a partner dialog's rule,
inside the composer row). Emailing an address the CRM lacks offers an *Add
to this record* row with a Company search box; its "+ New company…" entry
vanished once the typed text matched nothing, and a company typed but never
picked was dropped without a word — the contact was created with no
company. Client, Partner and Funder Management's Communications tabs (the
lead's page has no such row). No switch; no migration; no CRM change.

- **At Add & Send, a typed company is resolved first.** Exactly one
  company with that name is used as if picked. Otherwise the row asks
  "… isn't a company we know. Create it as a new company?", with the name
  editable, *No company*, and the near matches as links — and nothing is
  sent until it is answered.
- **The server is asked for the typed name** before calling it unknown:
  the row's list holds only the first 50 companies.
- **The company search returns the website**, so two same-named companies
  read apart (`comms.service.search_companies`).
- The rule is `companyIntent` in `frontend/shared/compose.js`; a test runs
  it against the dialog's `qaddCompanyIntent` on the same cases.
- **Known, not changed:** the row's search list still offers only the
  first 50 companies as you type.

## [0.301.2] — 2026-10-30

**fix: the partner or funder name follows a company name corrected on the
new-company confirmation** (Doug's ruling 10-30-26, from the v0.301.1 live
pass). The crm-test check corrected "Rocky Rivr Test Bakery" to "Rocky
River Test Bakery" on the confirmation; the company took the correction
and the partner kept the typo. No switch; no migration; no CRM change.

- When the Partner name / Funder name still reads exactly as the
  misspelled company name (capitals and spacing ignored), it takes the
  corrected name — even if someone typed it. Any other name is left alone.
- The rule is `qaddFollowsCorrection` in `sessions/frontend/app.js`,
  tested under node with the other dialog cases.

## [0.301.1] — 2026-10-30

**fix: a new company can be entered in the Add a partner / Add a funder
dialog** (Doug's report and ruling 10-30-26, option C). The Company search
box hid its "+ New company…" entry as soon as the typed text matched no
company, so the save said "choose + New company…" when there was none to
choose. No switch; no migration; no CRM change.

- **A name typed but never picked is resolved at Create.** Exactly one
  company with that name (capitals and spacing ignored) is used as if
  picked. Otherwise the form gives way to a confirmation: "… isn't a
  company we know. Create it as a new company?", the name editable, the
  near matches offered as links, and *Back* / *Create company and
  partner* (or *funder*).
- **Two companies with the same name are never guessed between** — the
  confirmation says so and offers both.
- **A corrected name that now matches one company uses it**, never a
  duplicate. An empty Partner name / Funder name is filled from the
  confirmed company; every other required field is checked first.
- The decision is `qaddCompanyIntent` in `sessions/frontend/app.js`,
  tested under node (`tests/test_quick_add_company_confirm.py`).
- **Known, not changed:** the email composer's new-contact company box
  (`frontend/shared/compose.js`) has the same hidden entry, and there a
  typed but unpicked company is dropped without a message.

## [0.301.0] — 2026-10-30

**feat: who attended a partner's or funder's events, by company**
(`prds/partner-attendance-report-plan.md`; decision 3 of the association
plan, Doug's option A). No switch; no migration; no CRM change.

- **On the Events tab** of Partner Management and Funder Management: *Who
  attended* on each event and *Who attended — all events*. A panel lists
  each company that had someone attend and how many (and, for all events,
  which events), from `events.reporting.sponsor_attendance` through
  `GET /records/{id}/sponsoredevents/attendance?event=`.
- **Only people marked Attended.** A person counts under the company they
  were with when they registered, else their company now, else *No company
  on file* (listed last, named).
- **Show names** (off by default) adds a People column; **Copy** (one
  company a line) and **Download (CSV)** carry names only while it is on.
- The Events tab's gate: the user's own read of the record, then the
  org-wide key. An event not linked to the record answers 404.

## [0.300.3] — 2026-10-29

**fix: a company's Events tab names the person even when the company has
one contact** — the live check of v0.300.2 showed the Person column blank on
a one-contact company.

## [0.300.2] — 2026-10-29

**fix: a company's Events tab** (`OPEN-ITEMS.md` #62). On a company's
record page the tab read the company's id as a contact and showed "Request
failed (504)". It now lists every registration of the company's contacts,
newest first, with a Person column naming who went
(`events.reporting.people_history`); the user's own read of the company and
its contacts gates it, and the history rides the org-wide key, as the
contact tab does. Older than v0.300.0.

## [0.300.1] — 2026-10-29

**fix: the directory edit window's Save is never disabled.** It was greyed
out until a field changed; it now stays clickable, and a Save with nothing
changed says "Nothing has changed yet — edit a field, then save." instead
of closing the window. Only the in-flight disable while a save runs
remains.

## [0.300.0] — 2026-10-29

**feat: the shared grid everywhere** (rollout 5, `prds/shared-grid-plan.md`
§ 12; Doug: "complete these all, so the grids are consistent everywhere").
No switch; no migration; no CRM change.

- **Submission Admin** — the queue and Other correspondence. Response and
  Intake status sort by their place in the work queue, not A–Z.
- **The Workspace Directories** — the directory grids, the company pop-up's
  contacts, and a record page's Events, Contacts and Communications. The
  directory grid is paged by the server, so its route takes
  `sort=col:dir,…` (sortable columns only, at most four): several columns
  through the CRM's `SortedList` endpoint where it is installed, else the
  first column with a one-time note. The default stays name A–Z.
- **My Email** — the inbox.
- **Event Administration** — the event list, the registrants and the
  conversion report.
- **System Settings** — the settings, the environment diff, the job runs
  and the history; the settings tables gain a Setting / Value / Source
  heading row and, like the run history, resize and shade but do not sort.
- **Analytics** — every *rows* panel (dashboards and every record's
  Analytics tab) and the Metrics and Pages library lists.
- **Fixed:** the directory's Prev and Next buttons were disabled at the
  ends; they stay clickable and say "This is the first page." / "This is
  the last page."
- **Changed:** every first click sorts ascending; an event with no show
  rate now sorts last both ways.

## [0.299.0] — 2026-10-28

**feat: the shared grid on Client Administration** (rollout 4,
`prds/shared-grid-plan.md` § 11). No switch; no migration; no CRM change.

- **The engagement list** and **Available Mentors** have resizable
  columns, shaded rows and sorting on several columns (shift-click adds
  one), remembered per browser; the old one-column sort is gone. The list
  keeps the server's order (newest first) until a heading is clicked;
  Available Mentors still opens on Max Clients, highest first, with
  *Unlimited* above every number and blank counts last.
- **Changed:** every first click sorts ascending (dates, Days Pending and
  the mentor counts used to start highest first). The mentor window now
  opens at once with a spinner while the roster loads.
- **Fixed:** the engagement list read one page of 200 and stopped, so a
  status filter matching more than 200 engagements silently showed the
  newest 200. It now pages through every match.

## [0.298.0] — 2026-10-28

**feat: the shared grid on Client, Partner and Funder Management** (rollout
3, `prds/shared-grid-plan.md` § 10). One shared frontend, so all three at
once. No switch; no migration; no CRM change.

- **Every grid** — the record list, Sessions, Communications, Documents, a
  session's attendees, Events, Referred Clients, Campaigns, Contributions
  and its totals by period, Grants and a grant's Deliverables — has
  resizable columns, shaded rows and sorting on several columns
  (shift-click adds one), remembered per browser. The application's own
  one-column sort and drag grips are gone.
- **Changed:** the first click on a date column now sorts oldest first,
  as on every other screen; the second click reverses it.
- **The Contacts tables** on the Details tab resize and shade but do not
  sort — a contact's Edit opens its form as the next row.
- **Spinners** over the record list and each tab's grid while they load.
- **Fixed:** *Open in Drive* was disabled when a file had no Drive address
  — it now stays clickable and says why; the Documents action cell fills
  its row.
- **The shared grid** keeps its column widths when a page rebuilds the
  heading row (the Leads grid lost them on every load), and its status
  line hides with an empty, hidden grid.

## [0.297.0] — 2026-10-28

**feat: the shared grid on Mentor Administration** (rollout 2,
`prds/shared-grid-plan.md` § 9). No switch; no migration; no CRM change.

- **The roster** sorts on several columns (shift-click adds one), with
  resizable columns and shaded rows; the search and filters are unchanged.
  *Unlimited* still sorts above every number in Available, and a blank count
  sorts last either way. The sort is remembered in the browser.
- **The Update Mentor Status results** and **a mentor's Documents** get the
  same grid; the Documents action column never sorts.
- **Spinners** over the roster, the mentor's record and the Documents list
  while they load.
- **Fixed:** the Documents action cell was a flex box, so it did not fill its
  row; and *Open in Drive* was disabled when a file had no Drive address —
  it now stays clickable and says why it cannot open.

## [0.296.0] — 2026-10-28

**feat: the shared grid on the rest of Marketing Management** (rollout 1,
`prds/shared-grid-plan.md` § 8; Doug's ruling 10-28-26). No switch; no
migration. **CRM change:** the multi-column sorted list endpoint
(`sorted-list-crm-handoff.md`; installed on crm-test 10-28-26, owed on
production and Boston). Feature-detected: a CRM without it sorts Leads and
Review by one column, as before.

- **Every grid on the Campaigns, Calls and Imports tabs and on a campaign's
  page** (Campaigns, Call list, the three Imports grids, Links, Responses,
  Touches): resizable columns, shaded rows, sort on several columns in the
  browser (shift-click adds a column), and a spinner while it loads.
- **Leads and Review** sort on the server. A sort on more than one column
  reads the page through the CRM's new `SortedList` endpoint
  (`EspoClient.sorted_list`, `leads.parse_order`); the total still comes
  from the standard list. A CRM without the endpoint sorts by the first
  column, and the page says so once.
- **Recipients** sorts on the server too (`sort=name:asc,status:desc`).
- `grid.js` sorts dates as the pages print them ("Oct 27, 2026"), and a
  heading with no text (a tick-box column) never sorts.

## [0.295.1] — 2026-10-28

**fix: two faults the partner association live pass found.**

- **The backfill's dry run named nothing.** Its plan listed CRM ids; it now
  names the partners, funders and companies, so the plan can be checked.
- **Refer to a partner's picker showed before the button was pressed.** The
  card's row style set `display:flex`, which beats the `hidden` attribute;
  the picker is now shown and hidden by style.

## [0.295.0] — 2026-10-28

**feat: partner and funder associations, and lists that select by them**
(`prds/partner-association-plan.md`; Doug's rulings 10-28-26). **CRM change:**
`CPartnerAssociation` and `CEventRegistration.registrationCompany`
(`partner-association-crm-handoff.md`; applied on crm-test 10-28-26, owed on
production and Boston). Feature-detected: a CRM without it is untouched. No
switch; no migration.

- **One association per tie** between a partner or funder and a business:
  the partner referred it to CBM, someone from it attended the partner's or
  funder's event, or a mentor referred it to the partner. Held by the
  company — every contact there, now or later, counts — else by the person
  or the lead until there is a company, then it moves there and stays. A
  second partner is a second association; the application never deletes one.
  All written by `core/partner_links.py` under the org-wide key.
- **Written by:** lead conversion (the lead's referring partner and its ties
  move to the new company); the import (a different partner on a known lead
  adds a second association); client intake (each referring partner);
  attendance at an event with partners or funders (attended only — never a
  no-show); a mentor's **Refer to a partner** on the engagement's Overview in
  Client Management, which also logs it on the engagement; and a nightly move
  to the company once a person or lead has one.
- **The registration remembers the company** the person was with when they
  registered, so a company's attendance survives the person leaving.
- **Backfill:** the Operations job *Partner and funder associations* at
  `/setup` — dry run, then apply — writes what the records already imply
  (leads' and engagements' referring partners, past attendance).
- **Lists:** two new groups — *Associated with a partner or funder*
  (optionally by reason) and *Attended an event* (or registered) — reaching
  the person, or every contact at the company when ticked. The list view
  gains **Partners, Events and Funders** columns from the list's own groups;
  Preview shows them and each campaign's under *Used by*.
- **Not in this release:** the partner's attendance report (decision 3 is its
  requirement); `OPEN-ITEMS.md`.
- **Live-passed on crm-test 10-28-26** by Claude (results page
  https://claude.ai/artifact/94RW44pjS43iQJdMLe9hkh): the backfill wrote 7
  associations and a re-run none; lists by partner, funder, reason and event
  counted correctly; Joe Mentor (not an administrator) recorded *Refer to a
  partner* on Ashgrove Cabinetry — the association names the engagement and
  the history says "Referred to the partner Harborview Legal Clinic." Two
  faults, fixed in 0.295.1.

## [0.294.0] — 2026-10-27

**feat(shared): resizable columns, alternating rows, multi-column sorting,
a preview divider and loading spinners** (`prds/shared-grid-plan.md`;
Doug's ruling 10-27-26, option B — built once, the Lists screens first).
No switch; no migration.

- **`frontend/shared/grid.js` and `grid.css`.** Any table gains column
  handles (drag, double-click to fit, arrow keys; widths remembered per
  browser, *Reset columns*), shaded alternate rows, and multi-column
  sorting: click to sort, Shift-click to add a key, ▲1 / ▼2 on the
  headings, the order in words under the grid with *Clear sort*. Sorting
  runs in the browser, or is handed to the screen for a grid the server
  pages; a column the server cannot sort says so.
- **`frontend/shared/splitpane.js` and `.css`.** A draggable divider before
  a preview pane: arrow keys, double-click to reset, width remembered; it
  hides while the pane is hidden or the panes stack.
- **`busy.js`, on every page.** `CBMBusy.loading` puts a spinner over a grid
  or panel while it waits; a link that opens another page spins until the
  browser leaves (a moment for a new tab); a *Loading…* pill shows while a
  page opens, after 400 ms so a fast page never flashes it.
- **The Lists screens use them.** The list view (sorted in the browser,
  every column) with the divider before Preview; Edit's member grid and
  *Who this change moves*; View, sorted by the server over name, type, the
  group that brought each person in and the three reach columns (the
  members route takes `sort=name:asc,type:desc`). Spinners over the grid,
  Preview, Edit, the member grids and the Add people results.
- **The standard** is in the root `CLAUDE.md`; the other applications follow
  one per release (`OPEN-ITEMS.md` #60).
- **Live-passed on crm-test 10-28-26 00:23** by Claude (results page
  https://claude.ai/artifact/AWjNEvmyq7mrwLVyDd2yJF): every check passed, nothing to fix.

## [0.293.1] — 2026-10-27

**fix(campaigns): two faults the M11 live pass found** (build plan § 7e.14).

- **"Reach nobody" overstated it.** The count covers email, text and
  postcard only; a call list's members can still be phoned. Preview now says
  *by none of email, text or postcard*, View's summary *by none of these*,
  and View's filter is *None of these*.
- **Leave out left View's summary behind.** Taking a person off a dynamic
  list in View now recounts the list in the background, so the summary
  matches the grid.

## [0.293.0] — 2026-10-27

**feat(campaigns): the Lists tab redesigned — a list view with Preview, and
Edit and View as screens of their own** (build plan § 7e.14, step M11 of the
Marketing Management redesign; rulings 129–132). The new screens are behind
a new switch, **`CAMPAIGN_LIST_SCREENS`** (*Campaign list screens* at /setup;
needs *Campaign lists*); off, the Lists tab is the one built before. The
stored counts and their nightly pass ride *Campaign lists*, with
**`CAMPAIGN_LIST_COUNT_SECONDS`** (a day). **Migration 0040.** No CRM change.

- **The list view.** The tab opens on every list: a search over names and
  notes, filters (type, in Constant Contact, retired), and a sortable grid
  with the full name, type, members, last used, updated, the Constant
  Contact copy and the notes. The arrow keys move the selection; Enter opens
  Edit, V opens View, / goes to the search.
- **Preview** is a switch on the list view, remembered per browser: the
  selected list's reach per channel, who is on it, the campaigns using it
  and its details, with Edit, View members and Refresh.
- **Edit** replaces the list view on the same page. Settings first (name,
  notes, the Constant Contact copy); then, on a dynamic list, the Include and
  Leave out builder, recounted a moment after each change, with *Who this
  change moves* (who comes on and who drops off against the last run) and
  the campaigns the save reaches; on a static list, its members, *Remove
  from this list* and an *Add people* panel. One save bar while anything is
  unsaved; Copy, Retire and Delete under *More*.
- **View** opens one list's members in a browser tab of its own
  (`/campaigns/lists/{id}/members`, reused per list): the reach summary,
  filters by channel and by the group that brought each person in, extra
  columns read as the signed-in user, *Leave out…*, Refresh, Export.
- **Counts are stored and kept current** (ruling 131). Each list keeps its
  people and reach per channel, and each member its own reach. A worker pass
  re-runs every active dynamic list and counts every active list ten minutes
  after start and then daily; *Refresh* does one list. A signed-off campaign
  keeps the list version it recorded, so a nightly run never changes what it
  sends to.
- **Live-passed on crm-test 10-27-26 21:25 Eastern** by Claude as Mark
  Marketing (results page https://claude.ai/artifact/7s79Cw5ybA4dnjinomPYsu): every screen, the
  ready-made refusal, Leave out, Add people and Remove, Delete, and the
  worker's pass ("9 of 9 list(s) counted in 5.1s"). Two display faults
  found, fixed in 0.293.1.

## [0.292.0] — 2026-10-27

**feat(campaigns): the Constant Contact send report and the Recipients tab**
(build plan § 7e.9, step M9 of the Marketing Management redesign; ruling 96).
Behind a new switch, **`CAMPAIGN_SEND_REPORT`** (*Campaign send report* at
/setup; needs *Campaign lists* and *Campaign list copies*), with
`CAMPAIGN_SEND_REPORT_SECONDS` (a day). No migration. **CRM change:**
`COutreachTouch.openCount` and `firstOpenedAt`
(`coutreach-touch-opens-crm-handoff.md`; applied on crm-test 10-27-26,
owed on production and Boston), feature-detected.

- **The report** (`campaigns/send_report.py`). For each Running email
  campaign whose sent email was picked, the worker reads the email's sends,
  bounces, opens and clicks from Constant Contact for 30 days and writes one
  touch per recipient, updated in place: Delivered, or Returned with the
  bounce code; opens and clicks with their first times; an empty outcome
  becomes Clicked. Recipients are matched to Contacts through the campaign's
  list, then by email, then by a member's chapter address; an address that
  matches nobody is counted and named, never created. When the 30 days end
  the campaign moves to Complete. **The vendor's tracking endpoints are
  inferred** from its V3 reference and not yet called; the live pass checks
  them.
- **Recipients tab** (with lists only on): every touch on the campaign,
  paged, searchable by name or address, filtered by status, exportable as
  CSV, with delivery columns (Opens when the CRM has the field). *Read the
  report now* on an email campaign reads its report at once (at most 300
  writes; the nightly pass finishes the rest). It replaces the Touches table
  under Responses.
- **Live-passed on crm-test 10-27-26 18:50** on the M7 send: one touch, Delivered,
  1 open, 1 click; a second read changed nothing. Every inferred tracking shape
  confirmed except the bounce, which the send did not produce.
- **A call sign-off records the list's size** (`pieceCount`), so a running
  call campaign shows its Reached count (found by the M8 live pass).
- **Tests.** `tests/test_campaign_send_report.py` (11): one row per address
  from the four reports; one touch per matched recipient, a member matched by
  chapter address, a stranger counted and not created; a second read writes
  nothing and a new open updates only the open fields; a human outcome kept;
  no open fields, the rest recorded; the web cap; completion at 30 days; the
  refusals; the worker pass; the routes, paging, search, status filter and
  export. The call sign-off test now expects the size. Checked in the
  browser against the test fakes.

## [0.291.1] — 2026-10-27

**fix(campaigns): the stage strip no longer doubles a bracket.** Found by the
M8 live pass on crm-test, 10-27-26: a text campaign without wording read
*Next: write the text message first (the campaign's form, Text message)
(Audience and content).* `campaigns/strip.py` now drops the content problem's
own bracket and says where the wording is changed: *Next: write the text
message first — press Edit to change it (Audience and content).*

- **M8 live-passed on crm-test 10-27-26 18:15** with v0.291.0: each
  campaign built by a rule box rebuilt to the same people from its
  ready-made list (postcard 3, text 0, calls 8); the refusals, Copy, the
  strip, the short form, the grid and its filters checked. Build plan
  § 7e.13 holds the detail.
- Not fixed: a signed-off call campaign shows no Reached count (the call
  sign-off stores no piece count; it predates M8).

## [0.291.0] — 2026-10-27

**feat(campaigns): every campaign sends to a list, and the campaign page gets
its stage strip** (build plan § 7e.9 second half and § 7e.12 Draft 9, step M8
of the Marketing Management redesign; rulings 99–102, 112). Behind a new
switch, **`CAMPAIGN_LISTS_ONLY`** (*Campaigns send to lists only* at /setup,
read per request, needs *Campaign lists*). Off, the rule boxes, the page and
the grid work exactly as before. **Migration 0039.**

- **The ready-made lists** (`campaigns/ready_made.py`; migration 0039 adds
  `audience_list.system` and creates them under fixed ids): *All leads for
  postcards*, *Opted-in prospects (Engaged and later)*, *Prospects with text
  consent*, *Leads and prospects with a phone*, *Dormant clients (a year)*.
  Four are Include and Leave out conditions; *Dormant clients* is a built-in
  selection (a new group kind, `builtin`), because "every engagement closed,
  the latest over a year ago" is not a one-record condition (Doug's ruling at
  the M8 plan). Delete, rename, change, retire and Exclude refuse a
  ready-made list in words; Copy makes an ordinary static list. A list saved
  through the API may not carry a built-in selection. The worker re-creates a
  missing ready-made list at start and every five minutes, and after the
  sandbox reset; opening the Lists tab does too.
- **Lists only** (ruling 99). With the switch on, a build reads the
  campaign's list for every kind; a `rule` payload is refused, and a campaign
  with no list is refused at build in words. `resolve_targets` keeps every
  per-channel check (consent, exits, dead addresses, one card per business).
  **A Draft or Awaiting sign-off campaign last built by a rule box is given
  its kind's ready-made list** the first time it is opened or built
  (decision 1 at the M8 plan) and carries on unchanged.
- **The strip** (ruling 100; `campaigns/strip.py`): Draft, Ready, Signed off,
  Sent, Results from today's `campaignStatus` — no CRM change — the current
  stage highlighted and the one next action named, with a button to its tab.
- **The tabs.** Overview; *Audience and content* (new: the list picker with
  the ready-made lists first, the per-channel counts from the list's last
  run, the kind's run card and content — the rule boxes hidden); Links (the
  landing page's link first, then the forms); Responses; *Results* (the
  Analytics tab, renamed). The Recipients tab is M9; the Touches table stays
  under Responses until then.
- **The grid** (ruling 101): Campaign, Channel, Stage, Event, Partners,
  Funders, Owner, Dates, Reached, Responses; Channel, Stage, Event, Partner
  and Funder filter in the browser. Partners, funders and events are read for
  every row up to 200, eight reads at a time — the CRM carries no field that
  returns a campaign's relationships on the list read (checked on crm-test),
  so the 60-row cutoff goes without a single batched read. The Event cell
  opens the event's page; its roll-up is M10.
- **+ New campaign** (ruling 102): channel, name, owner (the creator by
  default), and optionally events, partners and funders; it creates the
  Draft and opens it in its own tab.
- **Tests.** `tests/test_campaign_lists_only.py` (24): each ready-made list
  resolves to exactly what its kind's `select_targets` selected over the same
  fake CRM; the consent checks through a list; the refusals and Copy; the
  build with and without the switch; the adoption; the strip per kind and
  status; the grid past 60 rows; the migration's frozen copy equals
  `ready_made.LISTS`. The migration ran on a local Postgres 16: up from 0038
  (a pre-existing list kept), down (the five removed, the column dropped), up
  again. Checked in the browser against the test fakes, switch on and off.

## [0.290.1] — 2026-10-27

**fix(mailing): one Constant Contact connection store per process, not one
per request.** Found by the M7 live send on crm-test, 10-27-26 11:35:
*Pick this email* answered 500 twice, and the web log showed
`asyncpg TooManyConnectionsError` from `ConnectionStore.access_token`.

- **Cause.** `campaigns/list_sync.mail_clients` (new in v0.290.0) built a new
  `ConnectionStore` — a new database engine with its own pool — on every web
  request that talked to Constant Contact (*Sync now*, sign-off, opening
  *Pick the email*, picking), and nothing closed it. Four such requests used
  up crm-test's database connections. The worker's `core/mailing_sync._clients`
  built one per pass the same way.
- **Fix.** `core/mailing.shared_connection_store` returns one store per event
  loop (one per deployed process) for a given database and key; `mail_clients`
  and `_clients` use it. `create_app` keeps building the app's own store once.
- **Test.** `tests/test_mailing_shared_store.py`: repeat web and worker calls
  share one store, and nothing outside `core/mailing.py` and `core/app.py`
  calls `make_connection_store` (fails on v0.290.0).
- **M7 live-passed on crm-test 10-27-26 12:22** with this release: the
  custom-field endpoints, the `cf:cbm_lead_code` import column, the merge
  tag `[[custom.cbm_lead_code]]` (the delivered link opened with the
  contact's code), the sign-off sync, the email listing and the pick all
  confirmed; the list rename not exercised (build plan § 7e.12 Draft 8).
- Not this change: `tests/test_comms_endpoints.py::test_disabled_returns_503`
  fails in the full run on v0.290.0 too (event loop closed; passes alone).

## [0.290.0] — 2026-10-26

**feat(campaigns): a list keeps a copy in Constant Contact, and the email
campaign sends to it** (build plan § 7e.9 first half and § 7d.2's email half,
step M7 of the Marketing Management redesign; rulings 95, 100, 112, 126).
Behind a new switch, **`CAMPAIGN_LIST_SYNC`** (*Campaign list copies* at
/setup; read per request and per pass; needs `CAMPAIGN_LISTS` and the mailing
connection). Off, lists and email campaigns work exactly as before.
**Migration 0038.**

- **A list's copy** (ruling 95). The list page's top line gains *Keep a copy
  in Constant Contact*, the copy's status in words (the counts, or the last
  error) and *Sync now* (`PUT /lists/{id}/cc-copy`, `POST /lists/{id}/sync-now`,
  both action-logged; *Sync now* gives up waiting after 50 seconds and the
  next pass finishes). The copy holds the list's members as the email channel
  reaches them (`audience.resolve_targets`: the person's consent, a usable
  address, a chapter member at their `cbmEmail`); a dynamic list is run for
  its sync. An unsubscribe at the vendor is never re-added; a person who
  leaves the list leaves the copy and stays in the account. Renaming a list
  renames its copy (`PUT /contact_lists/{id}`); unticking or retiring stops
  the sync and keeps the copy. A copy is refused the standing list's name and
  another copy's.
- **The copy is found by its id, then by its name**, so the nightly sandbox
  reset (which empties `audience_list`) never makes a second one.
- **One mailing pass for every list** (`campaigns/list_sync.run_pass`, the
  worker's push with the switch on): the vendor's unsubscribes and the custom
  field are read once, the standing *Event notices* list is pushed as before,
  then every active list with its copy on. One list's failure is recorded on
  its own row and alerted under its own key (`mailing_list_<id>_failed`)
  without stopping the others. `core/mailing_sync.build_plan` / `run_push`
  take the people, the stored id, the unsubscribes and the code column as
  parameters; without them the standing push is unchanged.
- **The lead code at the vendor** (§ 7d.2, ruling 126). The custom field
  `cbm_lead_code` is created when the connection is made and checked on
  every push (Readiness: *custom field cbm_lead_code*, read from the last
  push's summary — *missing* when the vendor refused it, a warning when it had
  to be made again). Every push writes each person's code as the import's
  `cf:cbm_lead_code` column, minting one under the org-wide key for a contact
  without one (at most 500 a pass), and imports the people already on a list
  again so a new or replaced code reaches the vendor. The Links tab of an
  email campaign shows each link a second time as the address to paste into
  a notice, `…/c/{link}/[[custom.cbm_lead_code]]`, with Copy.
- **The email campaign** (ruling 95; Doug's two rulings at the M7 plan,
  10-26-26). An email campaign must choose a list (its rule card is gone;
  the other kinds keep theirs until M8). *Build the list* counts who the
  email reaches and **writes no touch** — the send report of M9 writes one
  per real recipient; Planned touches from an earlier build are cancelled.
  *Sign off and sync* requires the list's copy, takes the typed count,
  syncs the copy and moves the campaign to Signed off. The card then says
  "Next: send it in Constant Contact to <list>, then pick that email here".
  *Pick the email* (`GET /campaigns/{id}/emails`,
  `POST /campaigns/{id}/pick-email`) lists the emails sent to the copy in the
  last 30 days, stores the pick on `COutreachCampaign.vendorEmailId`
  (feature-detected; refused in words on a CRM without it) and moves the
  campaign to Running. *Mark as sent* is refused with copies on; it and the
  per-campaign push (`push_campaign`, `Campaign — <name>`) remain for the
  switch-off path and go when the switch is retired.
- **The default list fields** gain the lead's level and phone (owed from M6;
  the ready-made lists of M8 filter on the level).
- **Inferred, not yet called** (Draft 8), each marked in `core/mailing.py`:
  the custom-field endpoints, the `cf:` import column and the merge tag's
  spelling, the list rename, the email-campaign listing and its per-list
  filter. The live send on crm-test is the check.
- Tests: `tests/test_list_sync.py` (20) and `tests/test_list_copy_routes.py`
  (13) new; two vendor-client tests in `tests/test_mailing.py`. Migration 0038
  run against a local Postgres: upgrade over an existing list, downgrade,
  upgrade again. Checked in the browser against the real application over the
  test fakes.

## [0.289.1] — 2026-10-26

**fix(core): an action with no CRM record writes its history row.** Every
campaign-list action since v0.270.0 sent its `CActionLog` row with an empty
record reference, and the CRM refused it (HTTP 400, `field: record, type:
pattern`; eight refusals during M6's live pass, found on its read-back). A
list lives in the application database, so it has no record to point at:
`core/action_log.log_action` now leaves the reference out when there is
none, and `record_action` skips the stream note (there is no stream to post
on). Proven against crm-test's CRM: a record-less row stores. One new test.

## [0.289.0] — 2026-10-26

**feat(campaigns): lists described by Include and Leave out** (build plan
§ 7e.8, step M6 of the Marketing Management redesign; rulings 90–94 and 98).
Rides the existing **`CAMPAIGN_LISTS`** switch — no new switch. **Migration
0037.** A campaign that names a list still builds from it; the curated field
list, `resolve_targets` and every send-time check are unchanged.

- **A dynamic list is a search and nothing else** (rulings 90–92): its recipe
  is `{"include": [group], "exclude": [group]}`. A group is records of one
  type matching all its conditions, everyone on another list, or the records
  a file names. Members are the union of the Include groups minus the union
  of the Leave out groups; Leave out always wins and groups have no order.
  Step order, *Keep only*, the per-step counts and the standing entries are
  gone. The run report has one count per group.
- **A static list is the people added by hand and nothing else** (rulings
  91, 94): no recipe, never run, no "never run" refusal at build time.
  *Add people* finds by name or email across all five record types
  (`GET /lists/search/records?type=all`), or by one type's conditions
  (`POST /lists/{id}/find`), with tick, select all and *Add ticked*
  (`POST /lists/{id}/add-people`), copied once. *Remove* takes a person off.
- **Exclude** on a dynamic list's member grid (ruling 92,
  `POST /lists/{id}/exclude`): adds the person to a static exclusion list —
  an existing one, or a new one named "<list> — do not include" — and makes
  the dynamic list leave that list out if it does not already. The new-list
  dialog offers an exclusion list to leave out from the start.
- **The kind is fixed** (ruling 93): the Static / Dynamic switch is gone and
  `PUT /lists/{id}` refuses a change in words. *Copy to a new static list*
  (`POST /lists/{id}/copy`) takes the current members (a dynamic list is run
  for it); campaigns stay on the original.
- **The list page** (ruling 98): the top line names the list, its kind and
  its members per channel — Email, Text, Postcard, each `resolve_targets`
  read as a count (`GET /lists/{id}/counts`, computed on demand from the
  members the grid shows, never stored). A dynamic list says who is on it in
  one sentence per group (`audience.describe_group`), and *Edit* opens the
  Include and Leave out panels. The member grid has search, sort and CSV
  export (`GET /lists/{id}/export`), and on a dynamic list *Brought in by*
  (the first Include group that matched, `audience_list_member.group_index`)
  and *Exclude*. *Used by* lists each campaign with its date and reach
  (`GET /lists/{id}/used-by`). The index shows name, kind, members and last
  used.
- **Migration 0037** converts the crm-test test lists: *Add* → an Include
  group, *Remove* → a Leave out group, *Add list* / *Remove list* → list
  groups, *import* → an Include file group. A list with *Keep only*, or
  where an adding step followed a removing one, is converted as far as it
  goes and marked **`needs_rebuild`** (the page says so until it is saved
  again). Each dynamic list's *always exclude* entries become a static list
  "<list> — exceptions" that it leaves out; *always include* entries are
  dropped, each named in the migration log. A static list's members become
  hand rows and its recipe is emptied. `audience_list_member.step` becomes
  `group_index`; `audience_list_entry` is dropped. Run against Postgres
  locally, including a downgrade and a second upgrade (which must not empty
  a converted list — it now leaves a new-shape recipe alone).
- **Smaller:** a list another list names in a group cannot be deleted (it is
  named in the refusal); the contacts rule's message and two skip reasons
  on the campaign page no longer cite a ruling number; the sandbox reset's table guard now subtracts tables a
  later migration drops.

## [0.288.0] — 2026-10-26

**feat(campaigns): personal outreach from the lead's page, on the shared
composer** (build plan § 7e.5, step M5 of the Marketing Management redesign;
rulings 107–109, 115, 118–120, 122, 128). Dark behind **`LEAD_OUTREACH`**
(read per request); needs the redesign's CRM handoff (the lead's Assigned to
and Replied fields, the conversation ↔ lead link), the Gmail integration and
the new **`CHAPTER_POSTAL_ADDRESS`** setting (Presentation at /setup).

- **The composer is one shared component** (ruling 128):
  `frontend/shared/compose.js` + `compose.css`, lifted from the session
  tools' page script with its styles. The session tools hand it their own
  modal, their API and every feature; the lead's page hands it a fixed
  recipient and runs it without Cc/Bcc, the record's Documents or reply.
  No behaviour change in the session tools; their compose rules left
  `sessions/frontend/styles.css` for the shared sheet.
- **Email** on a lead's page: one message to the lead's own address from the
  sender's own chapter mailbox — the mentor profile's address, else the
  user's own on the mail domain (ruling 120; `comms.crm.user_mailbox`,
  `comms.service.sender_mailbox`). The server refuses in words a lead that
  is not Contactable or Referred, has a side exit, has no email, or is not
  assigned to the sender ("Assign the lead to yourself first"), and any
  recipient but the lead. Every message ends with the opt-out sentence AND
  the chapter's postal address, appended when missing (ruling 122); an empty
  address setting refuses the send naming it. Templates: the *Marketing*
  category when any template has it, else every template; `{CProspect.*}`
  resolves. One *Personal email* touch per send (Sent, the subject as its
  name, no campaign, the sender and the Marketing Admin Team stamped);
  action-log row *Lead Emailed* with the subject, never the body.
- **Log a call**: one *Personal call* touch with Interested, Not interested
  (note required) or No reply yet — stored as the campaign calls' own
  words, Interested / Declined / No answer, because the touch's outcome
  options are those (ruling 115: one kind of call, one vocabulary). The
  consequences are the campaign calls' code, now shared as
  `calls.apply_outcome`: Interested converts under the org-wide key (an
  email or a website; otherwise the answer says why), Not interested stops
  the lead by Declined with the note and never over another exit, No reply
  yet writes the touch only; then placement. Action-log row *Lead Called*.
- **The sync** (rulings 109, 118): `CProspect` joins `PARENT_LINKS`
  (`prospects`) and the watched entities; every lead with an assignee and
  an email joins the scope of the assignee's mailbox, resolved by the same
  rule — a marketer with no mentor profile gets a scope of their own from
  their leads alone. A reply from the lead's own address, exactly, links
  the conversation to the lead and sets `CProspect.replied`; conversion
  clears it. The three `PARENT_LINKS` loops take the new entry; My Email
  opens a lead's conversation on the lead's page.
- **The lead's page**: *Email* and *Log a call* work (each says why not in
  words when it cannot), a **Conversations** block lists the lead's threads
  as the user and opens each with the shared renderer, the **Replied** bar
  with its prompt and a Convert button, the Activity timeline carries the
  personal touches, and the Leads tab's counts gain **Mine** — the
  Assigned-to filter preset to the signed-in user, one chip.
- Endpoints on `/campaigns/api`: `GET /mailbox`, `GET /emailtemplates`,
  `POST /prospects/{id}/emailtemplates/{tid}/parse`,
  `POST /prospects/{id}/messages`, `POST /prospects/{id}/calls`,
  `GET /prospects/{id}/conversations`, `GET /conversations/{id}`,
  `POST /emailwriteback` (`campaigns/outreach_router.py`; the rules in
  `campaigns/outreach.py`). Tests: `tests/test_shared_compose.py`,
  `tests/test_campaign_outreach.py`, and the lead source in
  `tests/test_comms_scopes.py` and `tests/test_comms_sync.py`.
- With the switch off nothing changes: the two buttons say the feature is
  not switched on, the sync is as before.

## [0.287.0] — 2026-10-25

**feat(campaigns): one request writes an import batch at a time.** Found on
round two of the M4 live pass: two presses of Confirm for one batch within a
second — two tabs, a fast double press, an automation retry — ran two
applies that both passed the "already created" check before either had
recorded a row, and every lead was created twice. **Migration 0036** adds
`write_lease_at` / `write_lease_by` to `prospect_import_batch`; the apply
(each part) and Undo (each part) claim the lease in one statement
(`store.claim_write`) and release it when the request ends, success or
failure. A second request while it is held answers 409: *This import is
being written by Mark Marketing right now. Wait for it to finish, then look
at the History block before trying again.* A lease older than five minutes
belongs to a request that died and is taken over.

## [0.286.4] — 2026-10-25

**fix(campaigns): an ignored column is not a new column.** Recognition listed
the template's ignored `notes` column as "New column — rides along"; it is
known to the template. Found on round two of the M4 pass.

## [0.286.3] — 2026-10-25

**fix(campaigns): the apply creates the rows the preview marked stale.**
v0.286.2 taught the preview that a known hash whose lead is gone is a new
row, but the apply's own across-batch "already created" check still saw the
stale ledger rows and skipped the two creates (round two of the M4 pass:
"1 New leads" for three). The preview marks such entries `stale`; the apply
drops their ledger rows (`store.forget_hashes`) before the check.

## [0.286.2] — 2026-10-25

**fix(campaigns): a ledger row whose lead is gone is a new row again.** Found
on round two of the M4 live pass (Claude, in Doug's signed-in tab): round
one's Undo forgot only the October batch's ledger rows, so the November
batch's two *fills* rows still named the deleted leads, their hashes stayed
known, and the worker planned them as repeat rows with nothing to fill
(`create 2, knownRow 2` instead of `create 4`). Two changes: `_fill_candidates`
marks a known hash whose lead the CRM no longer has as *gone* and the plan
creates the row; `store.forget_rows` drops every ledger row naming a deleted
lead, other batches' fills included.

## [0.286.1] — 2026-10-25

**fix(campaigns): Undo kept its promise on the M4 live pass's rehearsal.**
Found at section 8 of the pass (Doug, 10-25-26 ~20:00 Eastern), read back
from crm-test's leads and web log:

- **A lead a later import filled is touched whatever the clock says.** The
  October rows were written at 23:55 UTC and the November fills at 23:59 —
  inside Undo's five-minute "the import's own write" window — so the two
  filled leads read as untouched and were deleted with their fills. The
  ledger knows every fill: `store.filled_by_later_batch` now names the
  later import, and `touched_reasons` lists *filled by a later import
  (<batch>)*. The window stays for everything the ledger cannot see.
- **The *Import Undone* history row hung on a lead that had just been
  deleted**, which the CRM refuses (*Can't relate with non-existing
  record*), and its stream note was posted under the org-wide key, which
  may not post. The row now hangs on a touched lead that still exists,
  posted as the user; when every lead was deleted there is no record to
  carry it, so the batch row's `undo_result` is the record and the web log
  names every id.
- **The in-parts *Leads Imported* summary counted excluded rows as
  created** ("4 leads" for three). It subtracts them now.

## [0.286.0] — 2026-10-25

**feat(campaigns): the import tool** — step M4 of the Marketing Management
redesign (build plan § 7e.7; rulings 79–88, 111, 123, 127). Dark behind
**`IMPORT_TEMPLATES`** (off, read per request); with it off the Imports tab
and both import endpoints behave exactly as before. One new dependency,
`openpyxl`. **Migration 0035**: the `import_template` table, and on
`prospect_import_batch` the preview-job columns (`plan_status`,
`plan_error`, `plan_progress`, `plan_claimed_at`), `excluded_rows`, the
Undo stamp (`undone_at`, `undone_by`, `undo_result`), `template_id` and
`file_name`. `import_template` resets nightly on the sandbox; the worker
puts the one demo template back after each reset (`campaigns/sandbox_demo`).

- **Templates, shared by the team** (ruling 79): name, Lead Source, list
  source, *Qualified by*, *Enters at* (ruling 111 — the template carries the
  qualifying judgement; with ruling 42's floor kept: a row with neither a
  website nor an email enters Unqualified whatever the template says), the
  referrer partner, and the column mapping with the four fixes (ruling 82):
  split a full name, join columns, a fixed value, ignore a column. Every
  create, change and delete is action-logged on the first lead of the
  template's last batch; with no batch yet there is no record to hang the
  row on and the entry is skipped, as the import's own history row is.
  `GET/POST/PUT/DELETE /campaigns/api/import-templates[/{id}]`.
- **Excel and CSV** (ruling 80): `imports.read_file`, `openpyxl` read-only
  with values only, the first row as headings, whole numbers without a
  trailing `.0`; a workbook with several sheets answers 409 with the names
  and the page asks which; `.xls` is refused with "save it as .xlsx". The
  file travels as base64 inside the JSON post, like the CSV text always
  has. 5 MB and 5,000 rows still.
- **Recognition** (ruling 81, `POST /prospects/import/recognise`): every
  template scored by the share of its columns present; the best above one
  half is suggested, never applied without the person's confirm; new,
  missing and likely-renamed columns (difflib ratio ≥ 0.8) listed; a
  required field (business name; the four address parts) unmapped stops
  the import with the field named. The renames can be saved to the
  template.
- **The preview is a worker job** (rulings 83, 123): `plan` stores the
  mapped rows on a queued batch and answers at once; the delivery worker
  (`imports.run_plan_cycle`, every `IMPORT_PLAN_POLL_SECONDS`, default 5)
  claims it, runs the plan with progress (`rows checked of n`), and marks
  it ready or failed with the reason; the page polls
  `GET /prospects/import/{batchId}` every three seconds and after two
  minutes with no movement says the worker may be down. Dry-run (dev)
  plans inline. The walk-through sets the spreadsheet values beside the
  lead fields; the counts are filters; each problem row names its reason;
  *Exclude* per row (`PUT …/excluded`) is stored on the batch, skipped at
  apply and counted.
- **A repeat row fills a lead's empty fields** (ruling 84, the fourth
  outcome `fills`): the ledger maps the row hash to the lead it created,
  the lead's fillable fields are read in id batches of 100, only EMPTY ones
  are planned and (re-checked) written as the user, then placement. A row
  with nothing to fill is a repeat row as before; a Company or Contact
  match keeps the Duplicate lead (ruling 85).
- **The level per row** (ruling 111): `placed(facts(row))` with the
  template's partner as the referrer fact; the apply writes exactly what
  the preview showed (the plan carries whether the ladder was on).
- **Undo** (rulings 87, 127; `POST /prospects/import/{batchId}/undo`, in
  parts of 100 like the apply): a lead the batch created is *touched* when
  it has a touch, sits on a campaign list, has a conversation
  (feature-detected on `CProspect.conversations`), its status changed or
  its level was set by hand after the write, it stopped (a side exit other
  than the import's own Duplicate), or it was edited since — a change
  inside five minutes of the write is the import's own. Untouched leads are
  **deleted under the org-wide key**, their ledger rows forgotten so the
  row imports again; touched leads are listed and left; fills stay; the
  batch is stamped undone, one action-log row naming who pressed it and
  every id deleted. **The API role needs delete on `CProspect`**
  (`scripts/migrate_outreach_roles.py` gains the cell; the handoff's § 4).
- **The Imports tab** (ruling 88, `campaigns/frontend/imports.js`, ids
  `im_`): templates (list, editor with the mapping grid and a fix picker
  beside each column) and history on one tab, *Import…* its one entry
  point; the flow file → sheet → template suggested with the differences,
  or the columns mapped by hand (and saved as a template) → preview →
  confirm → the summary with *Show these leads* (`#prospects?batch=`);
  history rows gain *Undo this import* (two presses) and the undone stamp
  with the touched list. The modal is the page's, never `confirm()`.
- **Sandbox**: `import_template` in `RESET_TABLES`; the demo template
  *State filing — Ohio Secretary of State* restored by the worker after
  the nightly reset, by the Operations job *Sandbox demo campaign links*,
  and by `scripts/sandbox/seed_import_templates.py --apply` where the
  application database is reachable.
- Tests: `tests/test_campaign_import_templates.py` (31). The CSV path's
  tests stay green with the switch off.

## [0.285.1] — 2026-10-25

**fix(campaigns): a Review row's business link opened the old pop-up instead
of the lead's page** when the page had been opened straight on the Review
tab. Found at step 6 of the M3 live pass: `openLead` read the ladder flag
from the Leads grid alone, which a page reloaded on `#review` has never
loaded, so the link fell back to the facts pop-up, which shows no level.
It now reads either grid's answer. `campaigns/frontend/app.js` only.

## [0.285.0] — 2026-10-25

**feat(campaigns): Review is the research queue, in two modes** — step M3
of the Marketing Management redesign (build plan § 7e.6; rulings 110, 121;
ruling 43 stands). Rides **`LEAD_LADDER`** for the contacts mode and adds no
switch of its own; with the ladder off, Review is exactly the tab it was.

- **Two modes, one switch above the queue.** *Judge Unqualified leads* is
  today's queue unchanged (Unqualified, no exit, oldest first; website or
  email typed into the row, Enter qualifies). *Find contacts for Identified
  leads* lists Qualified leads still at Identified, oldest first, each row
  with First name, Last name, Phone and Email boxes; Enter writes whatever
  was typed as the user (`leads.contacts_payload`, the lead page's
  normalisation), placement runs under the org-wide key, and the row leaves
  the queue when the lead becomes Contactable or Referred. A lead given only
  a name stays, and the notice says what it still needs. The mode rides the
  address (`#review?mode=contacts`); the contacts switch is shown only when
  the grid answer says `ladder`, and a CRM without the ladder's fields
  refuses the contacts queue in words (400), never silently answering the
  judge queue. The Review thead is drawn by script from the mode.
- **The guard covers the level.** The contacts row sends what the reviewer
  saw — `seenStatus`, `seenExit` and the new `seenLevel` — and
  `leads.changed_since` answers 409 naming who moved the lead
  ("Already Contactable, by Pat at …").
- **AI research on every row**, judge and contacts alike. With Proposed
  findings on the lead the button fills the row's empty boxes from them
  (`GET /campaigns/api/prospects/{id}/suggestions`: the newest Proposed value
  per box, a Person's name split first / last, read under the org-wide key)
  and Enter then writes the values and closes those findings Accepted
  (`enrichment.runs.close_findings`, `decidedBy` the reviewer, values never
  rewritten). With none it starts a research run for that one lead; while a
  run is queued or running it says so; when AI research is dark it says why
  on click. The button is always shown.
- **Ruling 121 in `enrichment.runs.decide`:** accepting a Person finding on
  a lead fills the lead's own empty `firstName`, `lastName` and `email`
  (`split_name`, the same split `_create_person` uses), creates no Contact,
  and runs placement; a Person the lead already holds closes as Accepted
  with nothing written. The old refusal ("stays on the lead until first
  contact") is gone.
- New endpoint `POST /campaigns/api/prospects/{id}/contacts` (body the four
  boxes, the seen fields, `findingIds`; answers `{prospect, written, level,
  stays, needs, findings}`), one action-log row *Lead Contact Found*.
- Tests: `tests/test_campaign_review_contacts.py` (new), the two modes and
  the level guard in `test_campaign_leads.py`, ruling 121, the suggestions
  mapping and `close_findings` in `test_enrichment_research.py`. Checked in
  the browser against the stub harness: the mode switch, the fill, Enter
  (one save for two presses), the stays path, the 409 drop, the ladder-off
  fallback, the judge row's fill-and-qualify.

## [0.284.1] — 2026-10-25

**fix(campaigns): an inline gap on the lead's page saved twice.** Found at
step 14 of the M2 live pass: Enter saved the value and the page redrew,
which blurred the box, and the blur saved the same value again — the
second write answered "Nothing changed." in red over a save that had
worked. The box now remembers what it saved and refuses a second save of
the same value while one is in flight. `campaigns/frontend/app.js` only.

## [0.284.0] — 2026-10-25

**feat(campaigns): the qualification ladder and the Leads tab** — step M2 of
the Marketing Management redesign (build plan §§ 7e.3 and 7e.4; rulings
104–106, 108, 111, 113, 117). Dark behind **`LEAD_LADDER`** (off, read per
request) and feature-detected: a CRM without `marketing-redesign-crm-handoff.md`
shows the Leads tab as before.

- **The ladder** (`campaigns/ladder.py`): the level inside Qualified —
  Identified, Contactable, Referred — placed by the system from what the lead
  holds (a named person, a phone, an email, a referrer), settable by hand, and
  never moved backwards. After a hand setting it moves forward only when a
  fact absent at the setting is now present; the facts snapshot is the
  application's (`lead_level_manual`, migration 0034, reset nightly on the
  sandbox), and a hand-set level with no snapshot is never moved. Placement
  runs after every application write to a lead — review, bulk actions,
  enrichment's `land` and `decide`, the postcard response, call outcomes,
  conversion, the lead page's edits — and the import computes the level into
  the create. A worker sweep (`LEAD_LEVEL_SWEEP_SECONDS`, 900) re-places
  leads edited since its last pass, which is how an edit in the CRM's own
  screens gets its level; `/setup` → Operations → *Lead levels* backfills
  every lead. Every placement write is the org-wide key's.
- **The Leads tab**: six counts across the top, each a filter (Unqualified,
  Identified, Contactable, Referred, *Replied, not yet converted*,
  Disqualified), one CRM `total` each under the other filters; the filter row
  shrinks to search, Assigned to (with *Mine* and *Nobody yet*), Lead Source,
  batch and place, the rest behind *More filters*; columns Business, Level,
  Contact person, Reach (card, phone, email — email lit only for a Contactable
  or Referred lead), Fit, Assigned to, Lead Source, Last activity; bulk
  *Assign to…* for Marketing Admin Team members, guarded like the other bulk
  actions; the export gains the ladder's columns. The Import button leaves
  the Leads tab (the Imports tab has its own).
- **The lead's page**, `/campaigns/lead/{id}`, served like the campaign
  record page with the single-tab guard: level, assignee and *How we can
  reach them* in the header; the actions *Set level*, *Assign*, *Convert*,
  and *Email* / *Log a call*, which say they arrive with personal outreach;
  *What we know* in Business, Person and Fit with every empty field an inline
  gap written as the user; *Where it came from*; one Activity timeline from
  touches and the action history; the enrichment findings panel; the notes.
  Set level, Assign, Convert and every edit record through the action log.
- ***New code*** (build plan § 7d.1; ruling 126 rides it on M2) on the
  lead's page and on the Contact's record page in the directory, for
  Marketing Admin Team members: a fresh personal-link code written under the
  org-wide key to the lead and its converted Contact (or the Contact and its
  lead), the old code stopping at once; action-logged with the old code's
  last four characters only. `leadcode.replace_for_lead` /
  `replace_for_contact`; `POST /campaigns/api/prospects/{id}/code` and
  `POST /directory/contacts/api/records/{id}/leadcode`; the directory session
  carries `leadCodeAdmin`.
- Settings `LEAD_LADDER` and `LEAD_LEVEL_SWEEP_SECONDS` on `/setup`; the
  sandbox seeder gives its Qualified demo leads a level (Tremont Coffee
  Roasters gains a named person, Marcus Bell a referrer). Tests:
  `test_campaign_ladder.py`, `test_campaign_leads_ladder.py`,
  `test_campaign_lead_page.py`. Live pass on crm-test owed (`OPEN-ITEMS.md`
  #57).

## [0.283.1] — 2026-10-25

**feat(events): the Follow-up tab, the email ledger, and Submission Admin
search by name (Track D D2).**

- **Follow-up tab** on an event in Event Administration: one card per
  follow-up kind (Reminder, Recording, No Show, Mentor CTA, Survey) with its
  template name and audience. **Preview** runs the sender's own planner as a
  dry run and lists who would receive it and who is skipped and why;
  **Send** is two clicks — the first previews and names the count, the second
  sends — and explains itself when sending is not configured or nobody would
  receive it. The tab's note says whether the stack is configured, whether
  reminders go out automatically, and whether registration confirmations are
  on. `GET /events/api/followups` now also names the confirmation kinds and
  their switch.
- **Emails column** on the Registrants tab: the confirmation's date and each
  follow-up kind the person has received, from the ledgers on the row
  (`REGISTRATION_SELECT` gains `followUpsSent` and `confirmationSentAt`).
- **Submission Admin's search box matches the submitter's name and company**
  (the list query now carries `first_name`, `last_name` and `company` from
  the payload). Found by Doug on the production events test, 10-19-26:
  "Registrant" matched nothing although four rows existed.

No CRM change, no flag; the tab shows on every event. Verified by tests only.

## [0.280.0] — 2026-10-24

**feat(sessions): a login linked to several mentor profiles resolves to the
Active one, and the grid names the others.** Found on the Lakeside rehearsal
CRM 10-23-26: Jordan Mentor saw "No client engagements found" although the
Jordan Mentor profile owned five. A mass *Assigned Users* edit on 2026-09-15
had put that login on three `CMentorProfile` records, and
`resolve_manager_profile` took the first one the CRM returned — an empty
Under Review profile. The resolver now gathers every profile linked to the
login (`resolve_manager_profiles`) and `choose_manager_profile` prefers the
one whose `mentorStatus` is Active, else the first in CRM order as before;
more than one match logs a WARNING naming them. Client Management's list
response carries `profileChoice` (the chosen id and every candidate with its
status) whenever more than one profile matched, and the page shows a
warning notice above the grid: the profiles, the one the page acts as, and
the repair (remove the login from the others' Assigned Users). Every other
caller of the resolver (My Mentor Profile, My Email, email sync, templates,
the member page) gets the same choice silently. The data on Lakeside was
repaired by hand first; the guard is for the next time. Tests only — the
live pass is `OPEN-ITEMS.md` #58.

## [0.279.1] — 2026-10-23

**fix(campaigns): leaving an unsaved list discards the edit.** Found writing
the M1 live-pass runbook: after *Leave them* on the unsaved-changes dialog,
coming back to the Lists tab still showed the abandoned edit, unsaved. The
list is now re-read from the server when the person chooses to leave, so the
tab shows what is saved. `campaigns/frontend/lists.js` only.

## [0.279.0] — 2026-10-23

**feat(campaigns): Marketing Management is one page with six tabs** — step M1
of the redesign (build plan § 7e.2; rulings 89, 112, 114). Lists and Calls,
until now pages of their own opened in named browser tabs, are panels of
`campaigns/frontend/index.html`, drawn by `lists.js` and `calls.js`, which
load after `app.js` and reach the page through one shared object,
`window.CBMMarketing` (one api, one notice, one modal, one session, the tab
registry). Their element ids are prefixed `ls_` / `cl_`, so the modal, notice
and user corner exist once (the three pages shared eleven ids). Switching away
from a list with unsaved changes asks first, in the page's own dialog; the
open list rides the hash (`#lists?list=<id>`). `lists.html` and `calls.html`
redirect to their tabs, so old bookmarks and the campaign page's copied
address keep working.

- **A caller from another team opens Marketing Management and sees only the
  Calls tab** (ruling 114). `GET /campaigns/api/session` answers
  `callerOnly: true` (plus `callsOn`) to a signed-in user outside
  `CAMPAIGNS_ALLOWED_TEAMS` instead of 403; **every other endpoint keeps its
  team gate**, and the call list is still checked per campaign. The portal
  gains a **Campaign calls** tile for such a caller when a running call
  campaign names a team they are in (`calls.may_call_any`, read under the
  org-wide key, best-effort — a failing read means no tile, never a failed
  sign-in).
- **No screen cites a ruling number** (ruling 112): every hint in the served
  campaigns files is rewritten in plain words, and a guard test fails on
  `ruling \d` or `CM-\d` in `campaigns/frontend/` or `landing_frontend/`.
- No CRM change, no new setting. Tests: `tests/test_campaigns_one_page.py`;
  the two tests that pinned the old 403 now pin `callerOnly`.

## [0.278.4] — 2026-10-22

**fix(forms): a ticked consent sets true over a stored false, never the
reverse.** Doug's ruling 10-22-26 (approved on the recommendation). Found by
the production events test: Doug's own contact held opt-in `false`, he ticked
the consent box on a registration, and the null-fill — which treats a stored
`false` as a real value — left it `false`, so the tick left no trace. Now
`core/crm_upsert.find_create_or_fill` takes `true_wins`, the boolean keys
where a desired `True` is written over `False`; every public door passes its
consent and opt-in keys (events: marketing, texts, the three documents;
client intake the same; volunteer, partner and sponsor: texts and the three
documents). An unticked box still writes nothing, and nothing ever writes
`False` over `True`. No CRM change, no flag.

## [0.278.3] — 2026-10-22

**fix(campaigns): a campaign link's company prefill reaches the information
request, partner and funder forms.** Their company box is `company`, which
the shared `campaign-link.js` never filled, so a lead code (v0.276.0) — and
before it a landing-page handoff — left the company empty on those three
forms. Found writing the D1 live pass.

## [0.278.2] — 2026-10-22

**fix(campaigns): the Lists page is headed "Lists".** Doug, 10-22-26: the
heading and the browser-tab title now match the tab's name (they read
"Campaign lists"). `campaigns/frontend/lists.html` only.

## [0.278.1] — 2026-10-22

**fix(campaigns): the Lists page shows the same six tabs as Marketing
Management.** Doug, 10-22-26: the Lists page showed only Campaigns, Lists
and Calls, which read as a different app.

- `campaigns/frontend/lists.html`: the tabs are now Leads, Lists, Campaigns,
  Review, Calls, Imports. Leads, Campaigns, Review and Imports open the
  Marketing Management page on that tab, in its own browser tab as before.
- `campaigns/frontend/app.js`: when that page is already open, it now
  switches tab on the address change instead of staying where it was.
- The Calls page keeps its short header (a Marketing Management button and
  Portal): callers come from any team named on a campaign (ruling 36), so
  most of them cannot open the other tabs.

## [0.278.0] — 2026-10-22

**feat(campaigns): Campaign Management is now Marketing Management, and it
opens on Leads.** Doug's request 10-22-26.

- The new name shows on the portal tile, the page title and heading, the
  Calls page's link back, the `/setup` labels (the feature switch, the team
  gate, the readiness check) and every message that named the app. The
  action history records new actions under *Marketing Management*; rows
  already written keep the old name.
- The tabs run Leads, Lists, Campaigns, Review, Calls, Imports. Leads is the
  tab the app opens on; a link or reload naming another tab still opens that
  tab, and the Campaigns and Imports tabs now record themselves in the
  address so a reload stays put.
- Unchanged by design: the address `/campaigns/`, the setting names
  (`CAMPAIGNS_*`), the Marketing Admin Team gate, and the word *campaign* for
  the records themselves.

## [0.277.1] — 2026-10-22

**fix(enrichment): a finding no longer proposes a value the record already
holds.** Found by Doug on crm-test: the Great Lakes Brewing Company lead
holds `https://greatlakesbrewing.com`, AI research proposed
`https://www.greatlakesbrewing.com`, and Accept refused it ("The record
already holds … a finding never replaces a value"). Landing compared values
ignoring only capitals and a trailing slash. The new `runs.same_value`
compares a website under `core/crm_upsert.website_key` (scheme, `www.` and a
trailing slash ignored, the path kept), an email address whatever its
capitals, a phone number by its digits, anything else as before; a value the
record already holds is skipped, never filed. A finding filed before this
release closes with Accept: it is marked Accepted with the note "the record
already holds this", and nothing is written to the record. A different value
is still refused.

## [0.277.0] — 2026-10-22

**feat(events): the registration confirmation — CBM's own, the only email a
registrant gets (Track D, D3).** Doug's rulings 10-22-26: the confirmation is
the ticket and a public online event is never offered without its Zoom
webinar (D3-1); one email, ours, with the personal join link, Zoom's
confirmations off (D3-2). Built dark behind `EVENTS_CONFIRMATIONS`
(`/setup` → Features → *Registration confirmation emails*). Design:
`prds/events/CBM_Events_Confirmation_Email_Design.md`.

- `events/confirm.py`: three single-recipient sends from EspoCRM templates
  — **Confirmation** (`EventConfirmation`, at delivery, with when, where, the
  registrant's personal Zoom join link or the venue, a calendar file and the
  cancel link), **Waitlisted** (`EventWaitlisted`, no link, no file) and
  **Seat Offered** (`EventSeatOffered`, when a cancellation promotes the
  longest-waiting person, who is now pushed to Zoom first). Ledgered on
  `confirmationSentAt` and, for Seat Offered, on `followUpsSent` (new option,
  `scripts/plans/cevent-confirmation.json`, applied on crm-test). Once per
  registration; cancelled gets nothing; no template, no email. **A public
  online registrant without a personal join link is not confirmed** — the
  send waits for the next delivery (a redrive), because a ticket without a
  way in is worse than a late one.
- **App tokens** `{{firstName}} {{eventName}} {{when}} {{where}} {{joinUrl}}
  {{joinBlock}} {{cancelUrl}} {{eventUrl}} {{recordingUrl}} {{orgName}}
  {{orgAbbr}}`, substituted after EspoCRM's render, in the three new sends
  AND the five follow-ups — so the reminder carries this person's join link.
- `events/ics.py`: the one-event calendar file (UTC, RFC 5545 escaping and
  folding), attached as `event.ics`.
- **The gate (D3-1)** in `events/visibility.py`: a Public event in an online
  format with no Join URL is on no page, takes no registrations, shows
  **Awaiting join link** in Event Administration and warns on save. No
  switch. The two link-less webinars on production's calendar fall under it.
- **Zoom's registrant emails are off** on every webinar the application
  creates (`core/zoom.webinar_settings`).
- `scripts/seed_event_templates.py`: creates the eight event templates (the
  three above and the five follow-ups) once with default wording, never
  touching one that exists — Track D D1 becomes "edit", not "write". Run on
  crm-test 10-22-26 (eight created).
- Both registration doors (the public form at delivery, the portal member
  registration at save) call the same sender; the result rides the delivery
  record as `confirmation`.

Verified by tests only (2,851 green); nothing has reached a mailbox. The live
pass is design § 10; the online half waits for Track C.

## [0.276.0] — 2026-10-22

**feat(campaigns): the lead code in every link — D1, the code and the
resolver** (build plan § 7d, rulings 71–75 and 77). Needs the CRM change in
`lead-code-crm-handoff.md` (applied on crm-test 10-22-26); on a CRM without
the two code fields nothing below happens and every page behaves as before.

- **One code per person, for life** (`campaigns/leadcode.py`): twelve
  characters, held on the lead (`CProspect.leadCode`) and on the contact
  (`Contact.cLeadCode`), minted the first time a campaign needs it. A
  conversion copies the lead's code to its contact and never mints a second
  (`conversion.mark_converted`). Every write runs under the org-wide or intake
  API key, because the Marketing Admin Role may only read the two fields.
- **A postcard prints the person's code.** The card's address keeps its
  shape, `/c/{link}/{code}`, but the code is now the lead's (or the list
  contact's) instead of a per-card token, so the card, the landing page and
  every later link name the same person the same way. A card to a company,
  and every card on a CRM without the fields, keeps a per-card token. Cards
  already printed still open.
- **`/c/{link}/{code}` serves every kind.** A form, event or programme link
  302s on with `&lead=<code>`; a landing link still opens `/p/{code}`. The
  redirect still never waits on the CRM (ruling 31): the click is written on
  the person's touch for that campaign by a background task after the answer
  has gone — `clickCount` every time, `firstClickedAt` once, outcome
  *Clicked* only when the touch has none (a call's outcome or a scan is never
  overwritten). A forwarded link, or one whose person has no touch on the
  campaign, records nothing and still carries the code to the form.
- **The forms carry `lead_code`**: a new hidden field on the five public
  forms, carried by the event page, the webinar list and the programme page's
  event links. `prospect_id` stays for one release so a submission captured
  before this still delivers. At delivery `attribution.valid_lead` reads the
  code first; an unknown code drops the attribution, never the submission. A
  code naming a contact with no lead behind it is reported as
  `leadContactId`.
- **The per-form lookup** `GET /api/campaigns/public/lead/{code}?form=<form>`
  answers only what ruling 75 allows that form (`cfg.PREFILL_FIELDS`), from
  the contact and its company when there are any, else from the lead. Every
  failure is the same 404. In this release the forms fill only the company
  half from it; the person's own details wait for D2 and its "Not you?" line.
  The old `/api/campaigns/prospect/{id}` stays for one release.
- **The landing page hands the forms the code**, not the CRM id, minting it
  for a lead on an older card. When one code sits on two cards (a contact on
  two list campaigns), the campaign of the link the card was opened through
  picks the card.
- **The sandbox**: the nightly demo-link restore also gives the five demo
  cards' leads their card token as their lead code
  (`sandbox_demo.restore_demo_codes`), so demo links stay fixed with no
  baseline recapture.

## [0.275.1] — 2026-10-22

**fix(campaigns): handing a campaign to a colleague** (ruling 78). The live
check of v0.275.0 on crm-test, as Mark Marketing, found the CRM refusing
every owner change except to oneself: the Marketing Admin Role could not
read the User the campaign would point at. `scripts/migrate_outreach_roles.py`
now grants that role `User` read all, edit own (the Client Assignment Role's
shape); it is a CRM change, owed on crm-test, production and Boston. Campaign
Management's permission messages now read as a sentence that names the step
("Could not change the campaign's owner: your CRM role is missing …") instead
of starting mid-phrase.

## [0.275.0] — 2026-10-22

**feat(campaigns): a campaign's owner can be changed** (ruling 76). The
Owner line on a campaign's Overview is now a dropdown with its own *Save
owner* button. It lists the active people in the Campaign Management team
(`CAMPAIGNS_ALLOWED_TEAMS`, the Marketing Admin Team by default), read under
the org-wide API key; API and portal users and inactive users are left out.
Any member of the team may hand a campaign to any other. The save writes the
campaign's Assigned User as the signed-in user, so the CRM's own assignment
check applies, and is action-logged as *Campaign Owner Changed* with the old
and new owner. New endpoints: `GET /campaigns/api/owner-options` and
`PUT /campaigns/api/campaigns/{id}/owner`. The general campaign save still
drops `assignedUserId`, so no other save changes the owner. Saving the same
owner writes nothing. An owner who is not on the team is shown as
"(not on the team)" and can be replaced. No CRM change; behind
`CAMPAIGNS_ENABLED` like the rest of Campaign Management.

## [0.274.0] — 2026-10-22

**feat(enrichment): the AI research pass, started by staff** (lead enrichment
build phase 2, `prds/lead-enrichment/build-plan-phase-2.md`, rulings E7–E19).
A person starts a run on one lead (the lead's window in Campaign
Management), on ticked or matching leads (*AI research…* on the Leads grid's
bulk bar) or on a client's company (a new *Business picture* panel in the
Client Administration popup). The worker researches two businesses at a time
with Claude Opus 5.5, web search and web fetch, and the server-side refusal
fallback. The model reports which facts it saw on each page; the application
counts them under E12 (name plus street, postal code or an associate is
Verified; name plus city is Likely; anything less is dropped). Each value
becomes a `CEnrichmentFinding` record; a Verified website or email fills an
EMPTY field on a lead at once (E14); everything on a client waits for the
Client Administration Team to Accept or Reject it (E19), and an accepted
person becomes a Contact carrying the company's owners and never opted in to
marketing (E10). Every run shows its estimate against the monthly budget and
is refused past it (E8, E9); real cost comes from the API's own usage, kept
in `enrichment_run` / `enrichment_run_item` (migration 0033, kept through the
sandbox reset). A run sends only E7's business facts.

Needs `CEnrichmentFinding` (`enrichment-finding-crm-handoff.md`,
`scripts/plans/cenrichment-finding.json`, `scripts/migrate_enrichment_roles.py`)
— **applied and verified on crm-test 10-22-26** — and `ANTHROPIC_API_KEY`.
Ships dark behind `ENRICHMENT_AI`. Verified by 21 new tests (two against a
real Postgres) and the migration applied to a fresh database; **never run
against the real model** — the first runs are the staff test (E18).

## [0.273.0] — 2026-10-21

**feat: an engagement's close date is stamped when it closes** (ruling 70).
The campaign lists L2 live pass found `CEngagement.closeDate` Read-only on
crm-test and production with no formula, so every write was dropped and no
engagement on either CRM holds a close date. Now, when an engagement moves
into **Completed, Inactive or Abandoned** — from the Overview status badge,
the Details tab or Client Administration's popup — the application writes
today's date into Close date if it is empty (`core/engagement_close.py`);
a date typed in the same save wins, a held date is never overwritten, and a
failure never fails the save. **Inert until each CRM clears Read-only**
(`cengagement-close-date-crm-handoff.md`, plan fingerprint `c80d9070da1d`,
`scripts/prospect_crm_test.sh closedate`): the stamp reads the flag first.
Until a date exists, ruling 25's dormant-client rule keeps its created-date
fallback. A backfill of engagements already closed is a later question.
Verified by 5 new tests and the full suite.

## [0.272.0] — 2026-10-21

**feat(sessions): the status picker on the partner and funder Overview** —
Doug's request the same evening: partners and funders "in exactly the same
manner as the client engagement page". The Overview's status fact is the
coloured badge with a ▾ that opens a menu of the CRM's own options and
writes the pick as the signed-in user, with a history note — the
engagement's mechanism (`DomainConfig.status_edit_attr`), now set on every
domain: `partnershipStatus` for partners, `funderStatus` for funders
(ruling 67). The funder's fact is read and shown only once the CRM has the
field (`DomainConfig.detail_optional_select`, the detail read's twin of the
grid's `list_optional_select`), so production shows nothing new until its
CRM change. Badge colours added for Meetings held, Prospective and Lapsed
(amber) and Ended (red). No CRM change, no switch; rollback is a revert.
Verified by tests only; the live check is a real Partner Manager and Sponsor
Manager changing a status from the Overview on crm-test.

## [0.271.0] — 2026-10-21

**feat(campaigns): campaign lists L2 — clients, partners and funders**
(build plan § 7c.7, rulings 58–68). A list step can now select **clients**
(an engagement), **partners** and **funders** as well as leads and contacts,
with § 7c.3's default fields, all read from crm-test's live metadata. **A
field can follow links**: `engagementClient.industrySector` is the client
profile's sector, and `engagementClient.linkedCompany.billingAddressPostalCode`
walks on to the Company — a one-to-one hop whose key sits on the Company is
walked backwards. Link fields (a partner's manager, a client's referring
partner) offer the linked records by name. A date can be **more than N days
ago** (how "clients closed over a year ago" is written). Three new step kinds:
**add / remove the members of another list** (a standing exclusion list; a
list that would include itself is refused at Save) and **add from a file** —
CRM ids, or email addresses for leads and contacts, pasted or read in the
browser; a row matching nothing is counted, never created.

**Recipients (ruling 59):** a client, partner or funder reaches its primary
contact, or every contact on the record when the campaign ticks the new
**Include every contact on the record**; a record with neither is skipped and
counted. Its postcard goes to its Company's address (a client's through its
client profile when the engagement names none), limited only by this
campaign (ruling 68). The Lists page searches all five types for hand edits.

**Funder status (ruling 67):** Funder Management shows it on the Details
tab's Funding panel and as a grid column, read only when the CRM has the
field (`DomainConfig.list_optional_select`); the CRM change is
`csponsor-funder-status-crm-handoff.md`, dry-run clean on crm-test
(`scripts/prospect_crm_test.sh funderstatus`, fingerprint `84636d15191f`).
No other CRM change; no migration. Still dark behind `CAMPAIGN_LISTS` (on
for crm-test only). Verified by 9 new tests, the full suite, and every
default field and recipient path run read-only against crm-test.

## [0.270.1] — 2026-10-20

**fix(enrichment): the *Lead fit scores* plan no longer moves while the worker
runs.** Found on crm-test's live pass: the dry run showed how many leads were
still unscored, and the worker scores 200 every 15 minutes, so the count — and
with it the plan's fingerprint — changed under the reviewer, and *Apply the
plan* would be refused as "the plan changed". The plan now names the rule
version, the settings and how the ten oldest open leads score; the apply's
result line says how many it scored. A test proves a worker batch in between
leaves the plan unchanged. (The pass's first refusal was a different thing:
the card's reason box is required to apply, and the step page did not say
so.)

## [0.270.0] — 2026-10-20

**feat(campaigns): campaign audiences as named lists — L1, leads and
contacts** (build plan § 7c, approved 10-20-26; rulings 58–68). A campaign
can now send to a **named list** instead of its kind's fixed rule. A list is
an ordered recipe of steps — *Add matching* (widens), *Keep only matching*
(narrows the members of its own type), *Remove matching* — each step showing
how many it added or dropped (ruling 62). A **static** list runs once and is
frozen; hand ticks then change it and *Run again* keeps them. A **dynamic**
list runs again at every campaign build; a hand edit on it is a standing
*always include* / *always exclude* entry with who, when and a note (ruling
65). The fields a step may use are a curated list per record type, the new
setting **`CAMPAIGN_LIST_FIELDS`**, checked against the CRM when saved at
`/setup` (ruling 63); a contacts *Add* must name the contact types it reaches,
with "No type" for an untyped Contact (ruling 60). Lists are named records on
the new **Lists page** (`/campaigns/lists.html`, linked from the top bar), a
list in use is retired, never deleted (ruling 64), and each campaign records
the list and version it last built from.

**On the campaign:** a *Who this campaign reaches* card picks the list; *Build
the list* then resolves each member to its recipient by channel (§ 7c.2) and
applies every send-time check — consent (rulings 9, 19), a lead's exit or
Disqualified status, a dead address (ruling 15), one card per business for a
lead (rulings 14, 68) — and names each skip reason with its count. A postcard
to a contact goes to its Company's address, else its own; **a Mentor, Member
or Administrator is emailed at their `cbmEmail` only** (ruling 60) — the push
now applies that to every email campaign. A campaign that names no list
builds exactly as before.

Lists live in the application database — migration **0032** (five tables:
`audience_list`, `audience_list_version`, `audience_list_member`,
`audience_list_entry`, `campaign_audience`), reset nightly on the sandbox.
**No CRM change.** Ruling 66's lead `industry` is offered once its handoff is
applied (`cprospect-industry-crm-handoff.md`; until then it is listed as
missing and never used). Ships dark behind **`CAMPAIGN_LISTS`** (off; read
per request). Steps reorder with up/down buttons rather than drag (a
simplification of § 7c.6); the field list is a text setting at `/setup`
rather than a panel per type. L2 — clients, partners and funders, *Include
every contact*, lists of lists and the import step — is next. Verified by 20
new tests and the full suite; never against a live CRM.

*Fix before push (10-21-26):* "No type" also matches a Contact whose type
is stored as one blank value — 14 of crm-test's 61 untyped Contacts are
`[""]`, which `arrayIsEmpty` misses (read live).

## [0.269.0] — 2026-10-20

**feat(enrichment): the free pass — every open lead gets a fit score** (lead
enrichment build phase 1, `prds/lead-enrichment/build-plan-phase-1.md`,
design rulings E1–E17). A new package, `enrichment/`: the worker scores a
batch of open leads every `ENRICHMENT_SWEEP_SECONDS` — the service-area gate
first (E13: a lead confirmed outside `CHAPTER_COUNTIES` scores 0 and reads
*Out of area*; a registered agent's address reads *Location unknown*), then
three signals averaged by `FIT_WEIGHTS`: operating business (trade or holding
words, a recent filing, a serial filer), segment (50 until the chapter's list
exists) and findability. Postal code to county comes from a shipped table
built from the Census Bureau's 2020 relationship file; a code that crosses
into a chapter county passes. The optional web check (`ENRICHMENT_WEB_CHECKS`)
guesses a few web addresses from the name and keeps one only when the page
shows the name and the street address, postal code or an associate (E12),
writing it into an EMPTY website field only (E14). The rule version carries a
hash of every chapter setting, so changing the counties, weights or lists
rescores every lead. `/setup` → Operations → *Lead fit scores* is the dry run
and the run-it-now. A lead's status is never changed.

Needs nine fields on `CProspect` (`lead-fit-score-crm-handoff.md`,
`scripts/plans/cprospect-fit-score.json`) — **applied and verified on
crm-test 10-20-26**; feature-detected, failing closed. Ships dark:
`ENRICHMENT_FREE_PASS` and `ENRICHMENT_WEB_CHECKS` default off. **The Leads
grid** gains Fit, Service area and County columns (sortable by fit; a score
opens its reasons), the *Service area* and *Fit at least* filters and three
export columns; **the Review grid** gains a Fit column and the same filters,
so *Out of area* plus the existing bulk Disqualify is E13's one step. All of
it appears only when the CRM has the fields (`campaigns/leads.fit_available`;
a CRM without them is never asked for them). Verified by 35 new tests and a
read-only dry run against crm-test's 3,409 open leads.

## [0.268.0] — 2026-10-20

**feat(campaigns): a campaign names its funders, and every funder record has
a Campaigns tab** (ruling 57, Doug 10-20-26 — CM-2 and CM-5's twins, under
his rule that Partner and Funder Management never differ). A **Funders**
picker beside Partners on the campaign form, a *Funders* card on the
campaign's Overview, and Funder Management's **Campaigns** tab with the
partner tab's links, visits and submissions. Funders get no credit on the
records a campaign brings in (CM-4 stays partner-only).

Needs one CRM link, `COutreachCampaign.funderProfiles` ↔
`CSponsorProfile.sponsoredCampaigns` (`scripts/plans/coutreach-funders.json`,
`coutreach-funders-crm-handoff.md`); feature-detected, so a CRM without it
shows no picker and a tab that says why. The outreach seeder relates
Harrowgate Family Trust to the September postcard once the link exists.
Rollback is a revert.

## [0.267.2] — 2026-10-20

**fix(campaigns): a month-sized import plans in seconds, applies in parts,
and a timeout says so in words.** Found on the grids' live pass (step 5.5):
planning the 800-row sample filing made 1,001 CRM calls one after another
(61.6 s in the crm-test log), the page gave up at 60 s, and the person saw
the browser's own "signal is aborted without reason".

- The already-known check (ruling 12) reads the whole file's names,
  websites and emails in batches (`imports.KnownIndex`): the same file now
  plans in 2.9 s with 30 reads, the same counts.
- The apply writes 100 rows per request and the page repeats until done,
  showing progress; the ledger keeps every part resumable, and the batch is
  marked applied, with one history row, only when the last part lands.
- Every request on the Campaign Management page that times out or cannot
  reach the server now says what happened and what to do.

No CRM change. Rollback is a revert.

## [0.267.1] — 2026-10-20

**fix(campaigns): a typed filter applies on Enter and on Tab.** Found on the
grids' live pass (step 3.4): the search, Batch and ZIP or city boxes applied
only half a second after the last key, so pressing Enter or Tab after a ZIP
looked like nothing happened. They now apply at once on Enter or on leaving
the box, and the same search is never sent twice. No CRM change.

## [0.267.0] — 2026-10-20

**feat(campaigns): the Leads and Review grids handle tens of thousands of
leads** (build plan § 7b, Doug's requirement and five answers 10-20-26). The
two grids loaded every lead in one go and stopped silently at 2,000; at
about 10,000 leads a year that would have hidden leads within months.

- **The CRM searches, sorts and counts**, 50 to a page, with the true total
  (`campaigns/leads.py`). One search box over the business name, the
  person, email, phone (dashes ignored), website, street, city, ZIP and
  filing number; combinable filters for status, reason, Lead Source, import
  batch, ZIP or city, the arrival date range and *in a campaign* (yes, no,
  or a named campaign). The search rides the page address, so it can be
  bookmarked.
- **Bulk Disqualify and Do Not Contact** on ticked rows or on everything the
  filters match (at most 2,000 per action), the count named first, applied
  50 at a time; each lead re-read and skipped, never overwritten, when it
  changed since it was seen. One action-history row per batch.
- **Export** downloads the matching leads as a CSV file.
- **Review is a work queue:** oldest first, a *Search the web* link per row,
  Website and Email boxes, and *Qualify* saving what was typed and
  qualifying in one step (ruling 42 still holds); Enter qualifies and the
  cursor moves to the next lead. A decision someone else made first is
  refused, naming who (HTTP 409).
- Every whole-population read (a postcard selection, the reporting counts)
  now reads up to 50,000 rows, not 2,000, and logs when it stops at the cap.

No CRM change, no switch (dark behind `CAMPAIGNS_ENABLED` like the rest).
`scripts/sandbox/make_volume_leads.py` fills crm-test with throwaway leads
for the live pass. Rollback is a revert.

## [0.266.0] — 2026-10-20

**feat(sandbox): Campaign Management has demo data that survives the night.**
The nightly reset truncates every CRM table newer than the 09-07-26
baseline, the lead and campaign tables among them, and empties the
application's campaign-links table whatever the baseline holds — so every
morning Campaign Management on crm-test was empty, and a seeded postcard's
card address would have answered 404. Two parts:

- `scripts/sandbox/seed_outreach_data.py`, the fourth seeder: seventeen
  leads at every status and side exit, the converted ones' Company and
  Contact typed Prospect at each funnel stage, one campaign of each kind
  with its partners, events and ten touches, an engagement with two
  referring partners, and an additional manager on the partner and funder
  showcase records. Runs as the CRM administrator (the org-wide key may not
  create a campaign); every field checked against live metadata, idempotent
  by name, never overwrites.
- `campaigns/sandbox_demo.py`: the worker puts six fixed demo links back
  straight after it empties the links table (Doug's ruling 10-20-26), with
  fixed codes so the card addresses in `demo-records.md` never change; also
  `/setup` → Operations → *Sandbox demo campaign links*. Refused on any CRM
  but crm-test. `CampaignStore.create_link` takes an optional fixed token
  for it.

No CRM change, no flag. The seeder was applied on crm-test 10-20-26; the
recapture that keeps it is `OPEN-ITEMS.md` #45. Rollback is a revert.

## [0.265.3] — 2026-10-19

**fix(campaigns): the call screen fills in what the lead holds, and an
opened call can be cancelled.** Found on the lead model's live pass (F6):
a lead that already held an email showed an empty Email box, with the email
mentioned only in a long hint, so the caller could not see it; the Email and
Website boxes now start with the lead's own values (the caller reads the lead
anyway). And an accidental *Record the call* could only be closed by the
row's own button, which read *Close* and was missed; the opened call now has
a **Cancel** button that writes nothing. No CRM change; rollback is a revert.

## [0.265.2] — 2026-10-19

**fix(campaigns): a marketing user can name who calls.** Found on the lead
model's live pass (step F1): saving a call campaign with *Who calls* ticked
was refused for Mark Marketing — linking a Team needs read on the Team, and
the Marketing Admin Role holds none. The Phase 3 pass had created its call
campaign as an administrator, who skips the check. `service.set_teams` now
writes as the user first and retries only that refusal as the admin account
(the `_link_or_escalate` precedent), on create and on the *Who calls* edit.
A campaign created before the fix exists without its teams; Edit, tick the
team, Save. No CRM change; rollback is a revert.

## [0.265.1] — 2026-10-19

**fix(campaigns): the lead's page shows its notes.** Found on the lead model's
live pass (step C5): Disqualify and Qualify write who, when and why to the
lead's notes (`description`), and the stored text was right, but the lead's
popup listed no Notes row, so the reason could not be seen in the
application. The popup now ends its facts with the notes, line breaks kept.
No CRM change; rollback is a revert.

## [0.265.0] — 2026-10-19

**feat(campaigns): the lead model** (prospect marketing build plan § 7a.5
step 2; rulings 41–53). Every record from an outside source is a **lead** with
a **lead status** (Unqualified · Qualified · Disqualified · Converted) and a
**Lead Source**; a Company or Contact is created only at first contact, and
carries the stages **Prospect · Engaged · Opportunity**. Behind the existing
campaign switches; every campaign read now also requires `CProspect.leadStatus`,
so a CRM without the lead-model handoff reads *not available* (production until
its Sunday slot).

- **Import:** every row becomes a lead and nothing else; a state-filing row with
  a website or an email enters Qualified on the filter's verdict, every other
  row Unqualified (ruling 53). *Already known* is now **Duplicate**, and a row
  matching a converted lead's Company or Contact is a duplicate too. A matched
  Contact is named in the reason note, never linked as *converted*. The partner
  file is its own Lead Source.
- **Review:** Qualify only with a website or an email (ruling 42); Disqualify
  takes a note and is a status, not a reason (ruling 50).
- **Conversion** (`campaigns/conversion.py`, new): one rule for the landing
  response, a call marked Interested and a public form naming a lead. An email
  or a website converts; a business lead becomes a Company (matched by website,
  then name and postal code) and the Contact for the email, linked (ruling 52).
- **Landing page:** a scan is recorded and changes no status (ruling 51); a
  response converts when it, or the lead, holds a website or an email.
- **Calls:** select leads at Unqualified/Qualified (ruling 44) and Contacts at a
  stage; Interested asks for an email and a website and converts only with one
  (ruling 47), else says why and offers *Call again*.
- **Postcards:** select Unqualified and Qualified leads; Companies typed
  Prospect only when ticked. Email and texts select on the new stages.
- **Public forms (ruling 48):** a lead the form names is Converted and linked;
  otherwise a new Company or Contact gets a lead, Converted at once, its Lead
  Source the form (the volunteer form and an approved info@ message included).
  Retry-safe through the delivery's recorded creates; never costs the
  submission. Information request and registration write **Engaged** — only
  on a CRM whose stage field carries the new options. Production and Boston
  still hold the old ladder until their slot, and EspoCRM refuses an unknown
  enum value outright, so there they write no stage at all rather than 400
  the create.
- **Stale sweep:** Unqualified and Qualified leads, by `leadStatusChangedAt`.
- **Reporting (ruling 46):** Responded, Converted (a lead became a Prospect —
  responses and calls) and *Became a client, partner or funder* on the
  Responses tab, the Analytics *Campaigns* table and the campaign dashboard;
  *Leads by Lead Source*; the funnel over lead statuses then stages.
- **Screens:** Leads, Lead status, Lead Source, *Stopped because*, Disqualify.
- **CRM, with the release:** `scripts/plans/coutreach-touch-positions.json`
  (touch positions gain Unqualified, Prospect, Engaged — crm-test fingerprint
  `6c2e1d42af30`), `scripts/apply_lead_layouts.py` (handoff § 7), and the value
  move now covers touches and drops Qualified without a website or email
  (ruling 42). Wrapper words: `touchpos`, `leadlayouts`, `leadmove`.

Verified by tests (suite 2,653 passed) and the three scripts' dry runs on
crm-test; never against a live lead. Rollback is a revert.

## [0.264.4] — 2026-10-19

**fix(events): a registered sign-up form locks.** Found by Doug on the
production events test (10-19-26): after *You're registered!* the calendar's
Sign Up dialog emptied its fields and left them editable, and the event page's
own form left everything live, so a second click posted the same registration
again (into the near-duplicate hold). Both doors now lock their fields, the
consent boxes and the button (reading *Registered*) once a registration is
accepted, keeping what was entered on screen under the confirmation; the
dialog unlocks when it is opened for another event. An error leaves the form
editable, as before. No CRM change, no flag; rollback is a revert.

## [0.264.3] — 2026-10-18

**chore(scripts): the CRM plan applier accepts integer enum options; the
event duration plan.** `scripts/apply_crm_plan.py` raised `TypeError` on an
`enumOptions` entry whose values are integers, which is what EspoCRM's
`duration` field holds, so no plan could add a duration choice. The two
report lines now stringify. New plan `scripts/plans/cevent-duration-options.json`
adds 75 minutes, 90 minutes and 3.5 hours to `CEvent.duration` (the Zoom
webinars, the in-person workshops and the holiday social on the website's
programme all run one of those; the list stopped at 1 hour, 2 hours, 3 hours).
Dry run on crm-test prints fingerprint `47e42699f2d3`. Found writing the
production events test (`OPEN-ITEMS.md` #42). **The Event Administration
editor now reads the Duration choices from the CRM field** (`duration` joins
the option-field list in `events/service.py`): the shared control already
preferred a list it was given, but the editor never gave it one, so the CRM
change alone would have shown nothing. A CRM without the new options behaves
exactly as before. No flag; rollback is a revert.

## [0.264.2] — 2026-10-18

**fix(sessions): the Contacts tab reuses a contact whose email the CRM
already holds.** Doug's ruling 10-18-26: the staff screens are doors, so the
doors' contact rule applies to them. *New contact* on a record's Contacts tab
(Client, Partner and Funder Management alike) used to create a second
Contact for a person already in the CRM. It now matches by email under the
intake API client (a role reading contacts at *own* or *team* cannot see the
existing one), links the match to the record, null-fills its empty fields as
the user (best-effort; nothing is overwritten) and says so in the success
message. A CBM member's email is refused with a pointer to the CBM contacts
card. No CRM change, no flag; rollback is a revert. Verified by tests only.
Cost: where the user's role cannot edit the matched contact, the link is
refused with the CRM's 403 message instead of a duplicate being made.

## [0.264.1] — 2026-10-18

**fix(prospects): a campaign's rule and sign-off are stored at last — ruling
40.** Doug's Phase 4 pass, step B2: after *Build the list* the card's ticks
went back to the defaults. The eight campaign fields the application writes
(the rule and its summary, the signed-off count and cost, who signed off and
when, the run's start and finish) were built Read-only, and EspoCRM enforces
Read-only as a global restriction on every writer — the application's own key
included — dropping the write with HTTP 200 (`Acl/GlobalRestriction`, read on
crm-test). None of them had stored on any campaign since Phase 1.

- `scripts/plans/coutreach-campaign-app-fields.json` (fingerprint
  `965d932407f3`) clears Read-only on the eight; `scripts/apply_crm_plan.py`
  gained a `fieldParams` change type to do it, with a read-back.
- `scripts/migrate_outreach_roles.py` sets the Marketing Admin Role's field
  rule *read, not edit* on the eight — the one restriction the script makes.
- The application writes the eight under the org-wide API key
  (`service.stamp_campaign`): the person's own change (the status) as the
  user first, then the stamps.
- Owed on every CRM: `prospect_crm_test.sh appfields` + `roles`; the same
  two words in `prospect_crm_prod.sh`. The `espo-crm-changes` skill's
  reference and the memory note that said Read-only was UI-only are
  corrected.

## [0.264.0] — 2026-10-18

**feat(prospects): Phase 4, part 3 — the email kind (build plan § 3.3;
rulings 19, 25; dark behind `CAMPAIGNS_EMAIL`).** The application never sends
email: an email campaign's people are pushed to the mailing service as the
campaign's **own** list, and staff send the notice there.

- **Selection** (`campaigns/email.py`): no cold email — Contacts who opted in
  with a usable address (the standing list's own audience rule), typed
  Prospect at the chosen rungs and still on the ladder; and, ruling 25's
  term, clients whose engagements are all closed, the latest more than N
  days ago (default 365). One address, one person.
- **Sign off and push**: the typed count; refused without the mailing
  connection, or if the campaign's list name (`Campaign — <name>`) would be
  the standing list's. The worker pushes on the campaign-run timer: it finds
  or creates the campaign's own list, imports the planned people, and
  **never reads or writes the standing list or its stored id**; an address
  the vendor holds as unsubscribed or on hold is withheld and its touch
  cancelled; a person is never pushed twice.
- **Mark as sent**, after the notice goes out at the vendor: every pushed
  person reads Sent and the campaign completes (until the mailing plan's
  Phase D reads the send report). Refused while anyone still waits for the
  push.
- The record page's *Email list* card: the rule with the dormant-client
  term, the counts (to push, on the list, withheld, sent) and the three
  buttons.

Verified by tests only (3 new); the Constant Contact half has run on
crm-test's trial account for the standing list (10-09-26), never for a
campaign list.

## [0.263.0] — 2026-10-18

**feat(prospects): Phase 4, part 2 — the funnel, the campaign's dashboard,
Opportunity on attendance.** No flag: each reads what the CRM holds.

- **The funnel** (`campaigns/reporting.funnel`, metric `prospect_funnel`,
  first panel on the *Campaigns* Analytics page): a count per rung over § 6
  item 1's union, nothing counted twice — prospect records on the ladder and
  never promoted, Companies typed Prospect, Contacts typed Prospect not
  counted under a Company typed Prospect (§ 1.8), then **Candidate** (an
  engagement Submitted, Pending Acceptance, Assigned or Assignment Dormant —
  no session yet) and **Client** (Active or On-Hold — the first completed
  session is what moves an engagement to Active).
- **The campaign's Analytics tab** (CM-9): a new dashboard scope,
  `COutreachCampaign`, with a starter page *Campaign Analytics* — Candidates,
  Clients, Registered, Attended, Information requests, Partner profiles,
  Funder profiles, each the records carrying the campaign. **The counts run
  under the org-wide key after the user's own read of the campaign** — the
  Marketing Admin Role holds no engagement read, and these are aggregates
  (the Events tab's precedent, v0.249.2). Campaigns join the Analytics
  builder's entity list.
- **Opportunity on attendance** (§ 6): attendance recorded on a registration
  whose Contact is typed Prospect — a manual mark, a door check-in or the
  Zoom pull — moves the Contact to Opportunity, advance-only, never on a
  record holding a relationship type (ruling 37). Under the org-wide key;
  best-effort, it never fails the attendance save.

Verified by tests only (4 new).

## [0.262.0] — 2026-10-18

**feat(prospects): Phase 4, part 1 — the text-message kind, sent by the
application (rulings 38, 39; dark behind `CAMPAIGNS_SMS`).** Doug answered
build plan question 11 "b" (against the recommendation): the application sends
the texts. Ruling 39: the wording is a field on the campaign in the CRM,
`COutreachCampaign.smsMessage` — `scripts/plans/coutreach-sms-message.json`
(fingerprint `7a68865149b4`), owed on every CRM (`prospect_crm_test.sh
smstext`, `prospect_crm_prod.sh smstext`); feature-detected, so a CRM without
it shows the kind with a notice and writes nothing.

- **`core/sms.py`** — Twilio behind a `DryRunSmsClient` that is the default
  (`SMS_PROVIDER`); the Twilio adapter is written from the published API and
  **never run**. Message parts (GSM-7 160/153, UCS-2 70/67), the STOP words,
  the texting hours (`SMS_SEND_HOURS`, `SMS_TIMEZONE`), Twilio's request
  signature.
- **`campaigns/sms.py`** — the selection (ruling 9: a Contact typed Prospect
  with the text tick, a usable number, not opted out, still on the ladder),
  *Build the list*, *Sign off and send* (refuses no wording and wording
  without STOP; the typed recipient count; the wording frozen after), and the
  worker's send on the campaign-run timer, inside the texting hours only.
  **A touch is marked *sending* before each call and a touch left in that
  state is never resent by itself** (Twilio takes no idempotency key); a
  number refused for good cancels its touch; consent withdrawn before the send
  cancels it too.
- **Callbacks** `POST /api/campaigns/sms/inbound` (a STOP reply sets every
  Contact holding the number to `cSmsOptIn` false at once) and
  `/api/campaigns/sms/status` (Delivered, or the failure noted) — signed,
  404 until `SMS_PROVIDER=twilio` and the auth token are set. In the dry run,
  *Simulate delivered* and *Simulate a STOP reply* on each sent row.
- The campaign form's *Text message* box counts characters and parts; the
  record page's *Text message* card shows the list, the wording, its parts
  and the refusals.

New settings: `CAMPAIGNS_SMS` (off), `SMS_PROVIDER` (dryrun), `SMS_ACCOUNT_SID`,
`SMS_AUTH_TOKEN` (secret), `SMS_FROM_NUMBER`, `SMS_SEND_HOURS` (9-20),
`SMS_TIMEZONE`. Verified by tests only (12 new).

## [0.261.1] — 2026-10-18

**fix(prospects): a mentor can record a call.** Doug's Phase 3 pass, step H6:
Joe Mentor's *No answer* was refused — *Assignment failure*. EspoCRM refuses,
for a role at Assignment Permission *team* (the Mentor Role), any save of a
record carrying neither a team nor an assigned user, even one that changes no
assignment (`Acl/AssignmentChecker/Helper::isPermittedTeamsEmpty`, read on
crm-test). Call records were created with neither. Now every call record the
call kind creates carries its campaign's teams, and before a caller's write
the API client gives an existing record its campaign's teams, merge-only
(`calls.ensure_touch_teams`) — teams already on a record are not re-checked
on an update, so the caller's own write passes. The caller still writes the
call as themself (ruling 36); no role change. Verified by tests; the live
check is step H6 again.

## [0.261.0] — 2026-10-18

**feat(prospects): Phase 3 — lists, review, calls (dark behind
`CAMPAIGNS_CALLS`).** Prospect marketing build plan § 7 Phase 3; rulings 36 and
37 recorded at the start of the session. No CRM change except the Mentor
Role's grants for ruling 36 (`scripts/migrate_outreach_roles.py`, merge-only —
two `WOULD set` lines on crm-test; Doug applies with
`scripts/prospect_crm_test.sh roles`).

- **The list import** — the Unverified door was already shared with the
  state-filing import in Phase 1; the screen now says where a list's rows go,
  and the tests prove a list row with an email or website still promotes.
- **The Review tab** — the Prospects grid pre-filtered to Unverified with
  *Qualify* (reviewer in `qualifiedBy`, time in `qualifiedAt`) and
  *Unqualified* (note required, reviewer named in the note); *Do Not Contact*
  and *Not the same company* (clears *Already known* and the
  `alreadyKnownCompany` link, under the API client) on every prospect record's
  popup. `campaigns/review.py`. No side exit is ever written over another.
  Every action is action-logged.
- **The call kind** (`campaigns/calls.py`) — the selection (a phone on a
  prospect record, or on a Contact typed Prospect not opted out and not
  do-not-call; the chosen rungs; no side exit; never Declined anywhere; a
  promoted record is its Contact), *Build the list*, *Sign off and start
  calling* (no piece count; the list runs at once and completes itself when
  the last row is recorded). **The Calls page** `/campaigns/calls.html`:
  every Planned call of every Running call campaign whose teams include the
  caller (ruling 36; a campaign naming no team is the Marketing Admin
  Team's), the warning that an unrecorded call reads as never contacted, and
  the three outcomes — *No answer* (with *Call again*), *Interested* (Lead,
  advance-only), *Declined* (the `Declined` side exit on a prospect record).
  The touch is written as the caller; the rung, the exit, the fresh row and
  the completion under the API client. **Who calls is set on the campaign's
  form** (*Who calls* — the campaign's own teams, `PUT …/teams`, written as
  the user; options listed under the org-wide key).
- **The Stale sweep** (`campaigns/stale.py`) — an Unverified or Qualified
  record with no touch for `PROSPECT_STALE_DAYS` (180) and no planned touch
  leaves by `Stale`; the worker runs it every `PROSPECT_STALE_SWEEP_SECONDS`
  (nightly) while Campaign Management is on, and `/setup` → Operations runs
  it as dry run → apply (*Prospect Stale sweep*).
- **The two Analytics reads** — *Touches by campaign* and *Entry rung per
  door* on a new built-in Analytics page *Campaigns* (`analytics/campaigns.py`),
  every number from the new `campaigns/reporting.py`, which the record page
  and the Responses tab now read too.

New settings: `CAMPAIGNS_CALLS` (off), `PROSPECT_STALE_DAYS`,
`PROSPECT_STALE_SWEEP_SECONDS`. Verified by tests (26 new) and in a stub
harness (the Calls page, the Review tab, the call card, the team picker);
never against a live CRM.

## [0.260.3] — 2026-10-18

**chore(prospects): the production slot as one word per step.**
`scripts/prospect_crm_prod.sh` runs the whole Phase 1 CRM change from inside
the production web container — `whoami`, `sms`, `outreach`, `receipt`,
`roles`, `labels`, `ui`, `verify`, each a dry run, `apply` as the second word
— with the three plan fingerprints pinned. `scripts/apply_outreach_ui.py` is
the handoff's § 3.2–3.3 (the tab list; the three entities' detail and list
layouts, which a new entity ships with `name` alone) as an idempotent,
dry-run-first script, and `--verify` is § 5 steps 1–2 as the org-wide key.
Both dry-run clean against crm-test (nothing to do; every check passes). No
behaviour change; the bump is so `/healthz` proves the image carries them.
## [0.260.2] — 2026-10-18

**fix(prospects): no Warm Lead on a record that already holds a relationship —
ruling 37.** The Phase 2 live pass (10-17-26) saw the information request door
write `cFunnelStage = Warm Lead` on Pia Phase, a Contact already typed Client.
Doug's ruling at 00:13 (option A): the ladder is for prospects only. The
information request and registration doors now leave the rung alone on a
matched Contact whose `cContactType` holds Client, Partner, Sponsor or Mentor,
and on a promoted Company whose `cCompanyType` holds Client, Partner or
Sponsor (`campaigns/attribution.holds_relationship`, checked inside
`advance_rung`; both doors now select the type). A record typed only Prospect,
or untyped, still advances. Rungs already written that way are left alone.
Verified by tests only.

## [0.260.1] — 2026-10-18

**fix(logging): a browser error report that writes no line says why.** One
report on the Phase 2 live pass (10-17-26 23:14) produced no `client-error`
line, and the reason went to debug, which is not recorded. An unknown kind or
an unreadable body now writes an INFO `client-error-unread` line naming the
kind and the keys the report carried.

## [0.260.0] — 2026-10-17

**feat(logging): the browser reports its own failures to the server log.**
On the Phase 2 live pass a Campaign Management save failed in Doug's browser
with "Failed to fetch", and no log anywhere recorded it — the request never
reached the server. Doug's ruling the same evening (option A):

- **`frontend/shared/busy.js`**, which every page loads first and which every
  request passes through, now reports a request that got no answer, a
  timeout, a 5xx answer, an uncaught script error and an unhandled promise
  rejection to **`POST /api/client-errors`** (`core/client_errors.py`). Each
  report becomes one WARNING line in the web log, prefix **`client-error`**:
  the kind, the page, the method and path, the status, the time, the
  signed-in user (from the session, never the report), the browser and the
  message. Never a body, a form field or a query string. A report a broken
  connection could not send waits in the tab's session storage and goes with
  the next request that works (`queued=Ns` on the line). At most twenty per
  page; the endpoint has its own per-address limit (thirty per five minutes)
  so reports can never use up a visitor's submission allowance; it always
  answers 204 and never errors back.
- **The timing line** now writes every 5xx at WARNING whatever
  `REQUEST_TIMING_LOG_MS` says, and a request that crashed gets its line at
  ERROR with the traceback — before, a crash skipped the line.
- No switch; rollback is a revert. Verified by tests (9 new); the browser
  half has not run in a real browser yet.

## [0.259.1] — 2026-10-17

**fix(prospects): the worker dropped every campaign at delivery.** Found on
Doug's Phase 2 live pass, step B6: the client intake submission carried the
campaign id, but its engagement had none and no referring partner. The worker
delivers through `core/resumable.ResumableClient`, which passed through
neither `metadata` nor `list_related`; the attribution's feature checks fail
closed, so every worker-delivered door dropped the campaign and the
campaign's partners. Both reads now pass through, and a test delivers through
the wrapper. A submission delivered under v0.259.0 cannot be repaired by a
re-drive (the engagement create is in its progress ledger); the live pass
re-runs with a fresh person.

## [0.259.0] — 2026-10-17

**feat(prospects): Phase 2 — the doors honour the ids** (prospect marketing
build plan § 5, § 1.9, § 3.7, § 7 Phase 2; rulings 21, 27, 30 and the new
**ruling 34**). Dark by nature: a submission that carries no campaign id and
no prospect id is delivered exactly as before, and every write below
feature-detects its link or field from CRM metadata, so a CRM without the
Phase 1 change (production until its Sunday slot) drops the attribution with
a logged note. No CRM change, no switch; rollback is a revert.

- **The five orchestrators** (client intake, information request, event
  registration, partner, sponsor) go through one new module,
  `campaigns/attribution.py`: a validate-or-drop read of the campaign and of
  the prospect record (an unknown, stale, cancelled or forged id drops the
  attribution, never the submission); the campaign written on the
  relationship record every time and on the Contact and the Company only when
  this submission created them (ruling 27); a prospect record's promoted
  company used **by id before any name match**, its promotion links set if
  empty; the rung evidence per door (information request and registration:
  Warm Lead on the Contact, advance-only, and the entry stage written once on
  a new record); the notes line *"Arrived through the campaign <name>."*.
- **Step 6a on the engagement (CM-4, ruling 30):** `referringPartners` holds
  every referring partner — the partner link's partner when one arrived, plus
  every partner the campaign names — related after the create under the
  intake API client; the single `referringPartner` stays the partner link's
  own and is never written by a campaign; a notes line *"Referring partners
  set from the campaign <name>: <names>."*. **The three readers take the
  union**, deduplicated by engagement: the Client Administration popup's
  *Referred by* band names every partner (the single link first), the
  partner's Referred Clients tab reads `engagements` plus
  `referredEngagements`, and the Partner Analytics metrics (*Clients
  referred*, *Referrals per month*) count both links once.
- **The relabel at conversion is one rule** (§ 1.9): `core/crm_upsert.merged_types`
  appends a type and removes `Prospect` only for Client, Partner, Sponsor or
  Mentor; `merge_company_type` gains it, and the new `merge_contact_type` is
  the ONE reason a door touches a matched contact's type. Every door that
  appends a relationship type goes through the two functions
  (`find_create_or_fill` gained `select_extra` and an `on_match` hook so the
  relabel costs no second read); the staff quick-add inherits the rule.
- **Ruling 34 (10-17-26, build plan § 9 question 7, option A):** the
  information request door creates its company typed **Prospect** with
  `cClientStatus` untouched; a company the CRM already knows keeps the types
  it has (it used to gain Client); the write feature-detects the `Prospect`
  option and falls back to the old shape until a CRM carries it.
  `scripts/relabel_info_request_companies.py` (dry-run by default) relabels
  the companies created under the old shape — exactly `[Client]` with status
  Prospect and no client profile — once per CRM; Doug runs it.
- **The programme page's carry-through** (§ 3.7): `/webinars/?campaign=&link=`
  appends both to every event address it renders (`CBMEvents.config.eventUrlQuery`
  in the renderer, set by the page's own script), so the event page's form
  receives them as the calendar modal already did. Honest limit: a visitor
  who types an event's address afresh has left the campaign.
- **The Responses tab** leads with *Responded* and *Converted* (§ 6 item 2:
  every counted submission; those whose delivery created an engagement, a
  partner or a funder profile) and links through to each record: the
  engagement in Client Administration's popup (new deep link
  `/assignments/?engagement=<id>`), a partner or funder on its record page,
  the registration on its event in Event Administration (new deep link
  `/events/?event=<id>`), the information request in Submission Admin.
- **Submission Admin's form filter** lists `event-registration` and
  `prospect-response` (the Phase 1 pass's note).
- Tests: `tests/test_campaign_attribution.py` (38) plus the ruling-34 and
  union updates in `test_info_request.py`, `test_client_intake.py` and
  `test_partner_management.py`. Verified by tests only; Doug's six-step live
  pass is `OPEN-ITEMS.md` #51.

## [0.258.6] — 2026-10-15

**fix(sessions): attendee linking escalates a foreign-record 403 to the admin.**
A mentor whose Mentor Role reads/edits `CSession` at "own" could not attach an
attendee assigned to someone else. EspoCRM checks edit on BOTH sides of a
relate, so the `sessionAttendees` link 403'd with `noAccessToForeignRecord`,
and the save reported "1 attendee change(s) could not be applied" (Greg
Malkin, production 2026-10-15; the Betsy Nero intake session). This is the
same wall co-mentor linking hit on 2026-07-26 and was fixed for.

- **`sessions/service.py`** — `_sync_attendees` and the create-path relate
  loop route through `_link_or_escalate` instead of calling `relate` /
  `unrelate` directly. Only a `noAccessToForeignRecord` denial is retried
  under the provisioning admin, after the user's own access to the SESSION
  has passed; a denial on the session half still raises. `create_session`
  and `update_session` take an `admin_factory`.
- **`sessions/router.py`** — both the create and update handlers pass the
  same `admin_client_factory(get_settings())` the co-mentor endpoints use.
- The success-with-warning fallback is unchanged and fires only when no admin
  is configured or the admin fallback also fails. No switch; rollback is a
  revert. Verified by tests (2 new); the live pass is `OPEN-ITEMS.md` #53 —
  a real non-admin mentor attaching an attendee assigned to someone else.

## [0.258.5] — 2026-10-15

**fix(campaigns): a promoted company was selected beside its own prospect
record — two cards to one business, against ruling 14.** Found on the live
pass's first run (5 pieces for 4 businesses). The selection now treats a
prospect record as standing for the company it was promoted to, and a card
sent to either side counts for both.

## [0.258.4] — 2026-10-15

**fix(campaigns): the API role needs edit on the campaign.** The worker's run
moves a signed-off campaign to Running and Complete under the org-wide key, and
the grant list in build plan § 7 gave that role read only — so the run was
refused every minute with *No edit access* (crm-test, 10-15-26 15:37, Doug's
live pass). `scripts/migrate_outreach_roles.py` now grants
`COutreachCampaign` edit all to `CustomAppAPIRole` (merge-only; re-run it);
the handoff's § 4 table says so.

## [0.258.3] — 2026-10-15

**fix(campaigns): three import defects from Doug's live pass (section 3).**
(1) Creating the prospect record as the signed-in user **403'd whenever it
carried a Company link** (`No foreign record access for link operation
(CProspect:alreadyKnownCompany)`): EspoCRM checks read access on the foreign
record when a link rides a create, and the Marketing Admin Role reads no
Company. The record is still created as the user (ruling 33); its links to the
Company and the Contact are now the API client's second write. (2) A partially
applied batch left its landed rows unrecognised and its promoted Company and
Contact made the failed rows read "already known" on the next plan: a recorded
ledger row now counts whatever happened to the rest of its batch, a Company or
Contact typed Prospect is never an already-known match (it is a promoted
prospect — rulings 12 and 21), and the promotion step reuses one that exists.
(3) `GET /prospects/imports` was shadowed by `/prospects/{id}` (a 502 on the
Imports tab), and the import's action-log entry carried no record id and was
refused; it now hangs on the first prospect record the batch made.

## [0.258.2] — 2026-10-15

**fix(campaigns): hidden panels rendered through the `hidden` attribute.** The
page's panels are `display: grid`, which beats `[hidden]` — the trap CLAUDE.md
already names — so the blocked view and the "not available" view both showed on
a working record page (Doug's live pass, 10-15-26 10:27). Both stylesheets now
carry `[hidden] { display: none !important; }`, guarded by a test. The v0.258.1
block was this, not a second tab.

## [0.258.1] — 2026-10-15

**fix(campaigns): a record tab blocked by the single-tab lock can be opened
anyway, and the lock names what answered.** Doug's live pass, section 4: "This
campaign is open in another tab" with one tab open. The election yields only
when another tab answers, so something did; the browser console now logs that
message (`record lock yielded`), and the blocked view offers **Open here
anyway** beside Reload — the person decides, since the lock exists to stop
editing one record in two tabs, not to lock them out of it.

## [0.258.0] — 2026-10-15

**feat(campaigns): Campaign Management, prospect marketing Phase 1 — one real
card, one real scan.** Built from `prompts/prospect-marketing-phase-1-build-prompt-v0.1.md`
against `prds/prospect-marketing/build-plan.md` v0.4 and rulings 1–33. Ships
**dark**: `CAMPAIGNS_ENABLED` (off) and `CAMPAIGNS_LANDING_PUBLIC` (off), both
read per request, so a `/setup` flip needs no restart; the mail vendor defaults
to the dry run (`POSTAL_PROVIDER=dryrun`, `POSTAL_TEST_MODE=true`). Needs the
Phase 1 CRM change (`coutreach-entities-crm-handoff.md`, on crm-test since
10-15-26; production and Boston owed) — every read feature-detects it and a CRM
without it answers "not available" with the reason.

- **`campaigns/`** — the house shape: `config.py` (the stored CRM names, the one
  declared campaign field spec that is both layout and whitelist), `service.py`
  (as the signed-in user; aggregates under the org key), `router.py`
  (`/campaigns/api`, Marketing Admin Team, every mutation action-logged),
  `public.py` (the link resolve `/c/{token}`, a card's `/c/{token}/{scan}` and
  its QR PNG, the name-only banner lookup, the printed-only prospect prefill,
  the vendor webhook), `landing.py` + `landing_frontend/` (`/p/{token}`),
  `imports.py` (plan, then apply; the already-known check of ruling 12; a
  re-upload is a no-op), `postcard.py` (selection under rulings 10, 14 and 15;
  sign-off by typed piece count — ruling 13; the worker run; the vendor's
  events), `store.py` (four application tables — ruling 31) and `frontend/`
  (the Campaigns grid, a record page per campaign in its own stable tab with
  Overview / Links / Responses, the Prospects grid, Imports).
- **Rulings 32 and 33 recorded on the way**: the ruling-27 partner reverse on
  the campaign is `attributedPartnerProfiles`; the import's Company and Contact
  writes run under the intake API client (the Marketing Admin Role holds no
  Account grant).
- **`core/postal.py`** — `DryRunPostalClient` (default; mails nothing, accepts
  every piece under `dryrun-<touch id>`) and `LobPostalClient`, written from the
  vendor's published API and never run against it (question 4 is Doug's). The
  idempotency key on every create is the touch id. `POSTAL_UNIT_COST` and
  `POSTAL_CURRENCY` give the sign-off its estimate; the dry run is zero.
- **`core/qr.py`** — QR codes from `segno` (pure Python, no dependencies, PNG
  through the standard library). New dependency.
- **The sixth form kind, `forms/prospect_response/`** — the landing page's
  response, delivered by the worker: corrections to the prospect record, the
  person promoted by email and the business by website (ruling 21), a
  same-named company at another web address held as `held_company`, consent
  written true-only, the rung to Lead advance-only. `duplicate_scope_key`
  is the card's token. Its receipt value needs the `Prospect Response` option
  (`scripts/plans/cintake-submission-prospect-response.json`); until then the
  receipt is written without a form, with a warning.
- **Every public door** carries `campaign_id`, `campaign_link` and
  `prospect_id` (declared on `BaseSubmission` so capture keeps them; **captured
  and ignored at delivery** — Phase 2 honours them) and an **SMS consent tick**
  worded for texts, written true-only to `Contact.cSmsOptIn` (ruling 9): the
  five intake forms, the event page's form and the calendar modal. The shared
  `frontend/shared/campaign-link.js` fills the hidden fields from
  `?campaign=&link=&prospect=`, shows the banner from the name-only lookup, and
  prefills what the card printed; the person's own details travel from the
  landing page in `sessionStorage` only (ruling 16).
- **The partner's Campaigns tab** (CM-5): `DomainConfig.sponsored_campaigns_link`
  on the partner domain gates the tab and `/records/{id}/sponsoredcampaigns`;
  the user's own read gates it, the campaigns and their counts read under the
  org key, feature-detected.
- **Worker**: `run_campaign_cycle` every `CAMPAIGNS_RUN_SECONDS` (60) — the
  CRM's campaign status is the queue (Signed off is picked up, Running
  resumed, Complete left).
- **Portal tile** *Campaign Management*; alias `/campaigns`; the GET rate limit
  now covers `/c/` and `/api/campaigns/public/` (a public GET was otherwise
  unthrottled); migration `0031_campaign_links`; the four tables classified as
  reset-nightly on the sandbox.
- Verified by tests only (36 new in `tests/test_campaigns.py`; the suite green).
  The live pass is Doug's, from the step page named in `OPEN-ITEMS.md` #51.

## [0.257.0] — 2026-10-14

**feat(sessions): a quick-add from the other door's company inherits its
primary contact.** Doug's request 2026-10-14: *"When a user creates a
partner, and selects the company record of a funder and does not add any
contact information, copy the funder primary contact as the partner
primary contact. The same in reverse."*

- `service._inherit_primary_contact`: when the Company was **picked** (the
  v0.254.0 picker) and the contact block was left empty, the other door's
  records on that company are read under the org-wide API client (a
  Sponsor Manager cannot read partner records, nor the reverse); the
  **newest one that names a primary contact** wins (several per company
  are allowed since 2026-08-14). That contact becomes the new record's
  primary contact and is linked into its contacts list, and it gains the
  creator and this door's team (merge-only, best-effort) so a team-read
  role can see what it inherited. A refused user-side link is retried
  under the org key, since the contact belongs to the other door's team.
- An entered contact always wins; a typed company name (even one that
  matches) takes no lookup — the inheritance is a property of choosing a
  record. No other-door contact ⇒ exactly the empty-block behaviour.
- The create notice says *"Primary contact copied from the company's
  funder record."* (`contactInheritedFrom` on the result).
- Verified by tests only (six new); the live case is "+ Add partner" on
  crm-test as partner.manager, picking a funder's company and leaving the
  contact empty — the partner's Contacts table shows the funder's primary
  contact, marked Primary.

## [0.256.3] — 2026-10-12

**fix(assignments): the edit form's own display rule gets the same
`:not([hidden])` gate.** Found by the v0.256.2 live check, which this time
read computed styles: `#modalEdit` kept `display: flex` through its
`hidden` attribute. Harmless today only because the script empties the
form on exit (a zero-height box), so this closes the latent half of the
same defect and the guard test now covers `.edit-form`. Live on crm-test
and production 21:05; **verified in the browser 21:08** by computed style
(view: Edit alone, form and Cancel/Save at display none; edit: swapped;
Cancel returns to view) and by screenshot.

## [0.256.2] — 2026-10-12

**fix(assignments): the popup's Cancel and Save buttons no longer show in
VIEW mode; the referring-partner band renders on every engagement.**
Doug's screenshot 2026-10-12 18:45 settled the Cancel report that v0.256.1
could not reproduce: the view screen carried **Edit, Cancel AND Save
changes** together, and Cancel did nothing because there was no edit to
cancel.

- **Cause:** `.modal__footactions { display: flex }` — a bare display rule
  beats the `hidden` attribute the script toggles, so the edit-mode pair
  has rendered in view mode since the popup became editable (v0.210.0).
  The v0.256.1 reproduction read the attribute, not the rendered state,
  which is exactly the trap `[[harness-js-clicks-bypass-overlays]]` names.
  The rule is now `.modal__footactions:not([hidden])`, the pattern the
  rest of the stylesheet already uses, and
  `tests/test_assignments_frontend_guards.py` fails on any toggled
  container that sets `display` without the gate.
- **The referring-partner band is always there** (Doug: "this is the page
  that should also be showing the referral partner"): a muted *Referring
  partner: none recorded* when the engagement has none, the gold
  *Referred by <partner>* when it has one — an empty slot that vanishes
  reads as a missing feature.
- The v0.256.1 wording change (Keep editing / Discard changes) stands; it
  was not the fault.

## [0.256.1] — 2026-10-12

**fix(assignments): the popup's Internal Notes render as rich text on a
rich field; the discard dialog's buttons say what they do.** Doug's two
reports 2026-10-12 on the engagement popup ("View details").

- **Internal Notes showed the stored `<p>` tags as literal text.** The
  view rendered `CEngagement.description` with `textContent`, which was
  right while the field was plain text — crm-test and production converted
  it to wysiwyg on 10-11-26 (v0.252.x), and the edit form and the grid's
  Notes column followed the live type while the view did not. It now
  renders through the shared sanitizing rich renderer when the server
  reports the field rich (`notesRich`), up-converting a legacy plain note's
  line breaks, and stays plain text on a plain field.
- **"Cancel does nothing."** *(Superseded by v0.256.2: the fault was the
  edit-mode buttons rendering in view mode, which this reproduction missed
  by reading the `hidden` attribute instead of the rendered state.)*
  Reproduced in the browser on crm-test (every
  row) and production (ten rows, untouched, a changed input and a typed
  rich editor): Cancel exits an untouched form and raises *Discard your
  changes?* on a touched one in every case, with no console error. The
  one path that reads as nothing happening is the dialog's own *Cancel*
  button, which keeps editing — a Cancel reached by pressing Cancel. The
  dialog's buttons are now **Keep editing** / **Discard changes**, on both
  doors (the Cancel button and the popup's ×). If the report was something
  else, the browser the report came from is the next place to look.

## [0.256.0] — 2026-10-12

**feat(assignments): the referring partner is named prominently in the
engagement popup.** Doug's request 2026-10-12, following v0.255.0: when a
request arrives through a partner's intake link, Client Administration
should show who referred it where it cannot be missed. The popup's head
now carries a gold-tinted **"Referred by <partner>"** band under the title,
and because the head sits outside the body that view and edit mode swap,
the band is visible in **both** — the edit form's Attribution picker still
changes the value, and a save refreshes the band. No partner, no band; a
partner record that no longer exists says so rather than hiding.
`service.get_engagement_detail` reads `referringPartnerId/Name` and
answers `referringPartner: {id, name}` with the same name fallback the
requested mentor has. Verified by tests only; the live check rides
`OPEN-ITEMS.md` #50.

## [0.255.0] — 2026-10-12

**feat(client-intake): a partner's own intake link credits them as the
referring partner.** Doug's requirement 2026-10-12: a link a partner can
place in an email or on their website so that every mentor request made
through it names that partner on the engagement. Link form ruled **the CRM
id** (over a signed token or a readable code): no CRM change, nothing to
administer, works today for every partner; the ids are random
seventeen-character values, so the cost is only that a swapped id credits
the wrong partner, which staff can correct in Client Administration.

- **The form reads `?partner=<CPartnerProfile id>`** from its launch URL
  into a hidden field that rides the whole wizard and the captured payload
  (`referring_partner_id`, bounded like the requested mentor), so a held
  submission delivered later still attributes.
- **The applicant sees it**: a banner under the heading, "You were referred
  by <partner>", and "How did you hear" preset to *Partner Referral* (still
  editable). Both come from a new public lookup,
  `GET /api/client-intake/partner/{id}`, which answers the name only and
  404s on a malformed id, an unknown record or a CRM outage, so a bad link
  leaves the form exactly as it was. The review step shows "Referred by".
- **Delivery writes `CEngagement.referringPartnerId`** after the same
  validate-or-drop read the requested mentor gets (an unknown id drops the
  attribution, never the submission), and appends *"Referred through
  <partner>'s client intake link."* to the engagement notes, because an app
  write and a staff hand-edit of that field are indistinguishable in the
  CRM history. The Referred Clients tab on the partner record, which
  already existed, is where the result shows.
- **The link is on the partner's Details tab** with a Copy button, in a
  card under the summary strip. `DomainConfig.intake_link_form`
  (partner only) gates it; the router derives the address from
  `APP_BASE_URL` (else the request's origin) through
  `service.intake_referral_link`, so each chapter hands out links to its
  own form with nothing configured and nothing stored on the record.
- Deliberately not built: click tracking (only completed submissions are
  known), a partner-status check (a Candidate's link still attributes), the
  parameter on the other forms, a "Referred by" chip in Submission Admin.
- No flag; rollback is a revert. Verified by tests only — the live pass is
  `OPEN-ITEMS.md` #50.

## [0.254.0] — 2026-10-12

**feat(sessions): the quick-add's Company is a picker.** Doug's question
2026-10-12: *"is there a way to select a company instead of hoping to match
the company name / website?"* There was not — the Add-partner / Add-funder
form's Company was a typed name behind a name-and-website match, so making
a company that is both a partner and a funder meant copying the name
exactly. Now:

- The Company box on both quick-adds is the type-ahead the Details tab and
  the compose dialog already use, listing every company with its website
  beside the name (two same-named companies tell apart), plus **+ New
  company…**, which reveals the typed-name box — the original path, with
  the name match and the website rule unchanged.
- A chosen company rides as `companyId` beside the spec's fields (not a
  spec field — never laid out or written as one). `service.create_record`
  takes it ahead of the typed name: no match, no website check, the same
  follow-through as a match (website null-filled, the domain's type merged
  in, owner stamps merged), and the record named after the company when no
  name was typed. An id the CRM no longer has is a readable refusal, never
  a create under the typed name.
- `GET /createcompanies` serves the options **under the org-wide API
  client**, as the match runs: a team-read role would otherwise see only
  the companies its team already owns — exactly the ones it does not need
  a picker for. Paged at 200 to a cap of 1,000. Behind the same quick-add
  switch as the form; without the list the form falls back to the typed
  name.
- Verified by tests only (nine new); the live case is "+ Add funder" on
  crm-test as sally.sponsor picking a company that already has a partner
  profile, and reading `cCompanyType` as `Partner, Sponsor` afterwards.

## [0.253.0] — 2026-10-12

**feat(sessions): "Make primary" on a partner's or funder's CBM contacts.**
Doug's request 2026-10-12: *"Now that there are multiple CBM contacts on a
partner or funder, we need a function to identify which is the primary
contact … Add a button on each contact that will change that contact to
the primary contact much like we do on engagements."*

- The CBM Contacts card on the Details tab puts **Make primary** on every
  additional-manager row (the manager's own row carries the role badge and
  no button — `primary` on the Details row, `managerSettable` on the
  payload). One click, no arming, the client-contacts button's pattern; a
  user without edit on the record gets the reason on click, never a hidden
  button.
- `service.promote_comanager`, behind `POST
  /records/{id}/comentors/{profile}/primary` on the partner and funder
  routers only (the engagement's mentor stays Client Administration's by
  ruling). Three writes in an order that strands nobody: the manager link
  (`partnerManager` / `cBMSponsorManager`) first, as the signed-in user —
  the Details picker's own write, so EspoCRM's ACL is the gate; then the
  new manager leaves `additionalManagers`; then **the former manager joins
  them** — Doug's ruling 2026-10-12 (option 1): the swap is non-destructive,
  the former manager keeps the record in their grid, My Email and Drive
  grant, and one click on their row undoes it. Both links ride
  `_link_or_escalate` (a foreign-record denial on the mentor profile is
  retried as the provisioning admin). A refused step 3 is a `warning` on a
  successful promotion, never a failure. History note on the record, a
  `Manager Set` action-log row, and the Drive grants re-synced because the
  reverse links moved.
- Verified by tests only (four new); the live case is a funder with an
  additional manager on crm-test as sally.sponsor — the swap, the Overview
  following, and the former manager's My Email still listing the record.

## [0.252.2] — 2026-10-11

**fix(sessions): a plain-text note opened in the rich editor keeps its line
breaks.** Found by review of the funder-notes handoff before Doug's pass:
the handoff promised that "the editor up-converts line breaks when it
opens", which was true of the Client Administration Notes column (its own
`plainToHtml`, v0.218.0) and not of the session tools. A funder note typed
as plain text before the field went wysiwyg was handed straight to the
editor and to every HTML read view, where HTML collapses its line breaks
into one run, and the first save would have stored it that way. The
session tools now carry the same helper (a guard test pins the two bodies
byte for byte): the rich editor and its legacy fallback open on the
converted value, and every record-notes render — the Overview panel and
its View pop-up, the Overview's rich blocks, the Details facts — goes
through `notesHtml` (up-convert, then sanitize). A transcript and an AI
summary are plain text by design and keep the bare sanitizer. Verified by
tests only (eight new, the helper run under node); the live check is step
2.2 of the rollout page as sally.sponsor.

## [0.252.1] — 2026-10-11

**fix(sessions): the live notes-type read asked for a scalar metadata key,
which EspoCRM answers unquoted.** Found live by Doug on crm-test within
minutes of v0.252.0: the field was converted (the administrator read showed
`wysiwyg`) and the Funder Notes panel still opened the plain box. The web
log showed the read of `…fields.description.type`; EspoCRM answers a scalar
key as a bare `wysiwyg`, not `"wysiwyg"`, which is not JSON, so
`_json_or_none` returned None and the read fell back to the configured
default. `live_notes_type` now reads the field's defs (a dict) and takes
`type` from it. Standing rule in the Gotchas: never read a scalar metadata
key through the client; read the enclosing dict. Verified by tests (the
fake now refuses a scalar key); the live check is section 2 of the rollout
page again.

## [0.252.0] — 2026-10-11

**feat(sessions): the Overview notes editor follows the field's live CRM
type — rich Funder Notes once the CRM converts the field; fix(portal): the
password Show button leaves the sign-in tab order.** Two requests from Doug,
2026-10-11.

- **Funder Notes as rich text.** `CSponsorProfile.description` is a plain
  `text` field on both CRMs, and the Overview panel was configured
  `longtext`. The panel's editor kind is now decided per load by the
  field's LIVE type (`service.live_notes_type`, the `live_wysiwyg_fields`
  pattern): wysiwyg ⇒ the shared rich editor with images, text ⇒ the plain
  box, a failed read ⇒ the configured default. The Details tab already
  rendered from live metadata, and the image upload hook already refuses a
  non-wysiwyg field, so nothing else changes. **The CRM half is a file-level
  type change per instance** — Entity Manager cannot change a field's type
  — written up in `csponsorprofile-description-wysiwyg-crm-handoff.md`
  (the engagement-notes recipe); crm-test first, by Doug over SSH. The
  quick-add form's Notes box stays plain text.
- **Sign-in tab order.** The **Show** button beside the password field is
  `tabindex="-1"`, so Tab goes Username → Password → Sign in; the button
  still works by mouse and stays in the accessibility tree. A guard test
  pins it.

Verified by tests only (one new sessions test, one portal test).

## [0.251.0] — 2026-10-11

**feat(sessions): additional managers on partner and funder records — the
co-mentor model on both doors.** Doug's requirement 2026-10-11: *"We need
the ability to add multiple CBM contacts to a funder record. Much like
co-mentors on an engagement there is a primary funder contact, but we may
need to add additional users who have contact with funder and need to
review or add information to the funder"* — and, asked, the same for
partners ("this applies to both"). Every Sponsor Management Team member
could already open and edit every funder record (team-level role, the
records teamed since v0.250.0); what the manager link controls is
attribution and email. An additional manager now gets the four things a
co-mentor gets: a place on the record, their mail with the record's
contacts captured on its Communications tab, the record in their My Email,
and an invitation to its sessions.

- **CRM:** one many-to-many link per record type to `CMentorProfile` —
  `CPartnerProfile.additionalManagers` ↔ `CMentorProfile.comanagedPartners`
  and `CSponsorProfile.additionalManagers` ↔ `CMentorProfile.comanagedSponsors`
  (`scripts/plans/additional-managers.json`, fingerprint `f2d6a41ea16c`;
  handoff `cpartner-csponsor-additional-managers-crm-handoff.md`).
  **Feature-detected**: a CRM without the link shows and offers nothing
  (`service.comanager_link_available`, the cached metadata read), so the
  code is dark until each CRM is built.
- **App:** `DomainConfig` gains `comanager_link` (the parent's hasMany),
  `comanager_word` and the two role labels; partner and funder set
  `supports_comentor`, `manager_comentor_link` and the link names. The
  co-mentor routes, the CBM-contacts card on the Details tab (Add / Remove)
  and the Overview's CBM Contacts list are the same code on all three doors;
  `add_comentor` / `remove_comentor` take the domain and, off the
  engagement, do the link plus a history note only — no visibility stamps
  (those roles read at team level and the record types carry the single
  `assignedUser`) and no session backfill. History: *Additional Manager
  Added / Removed*.
- **Email scope** (`comms/crm._DOMAINS`): each domain's second reverse link
  — `engagements`, `comanagedPartners`, `comanagedSponsors` — is read beside
  the owned one, so an additional manager's mailbox covers the record. A
  link the CRM lacks answers 404 and is skipped at debug, never an hourly
  warning. **Finding on the way:** co-mentored engagements were not in the
  sync scope before this (only `engagements1` was), so a co-mentor's mail
  with the client was never captured; it is now. My Email already followed
  `manager_comentor_link`.
- **Drive folder grants** (`docs/grants.entitled_emails`): additional
  managers are entitled to the record's folder, as co-mentors are; a 404
  on the link entitles nobody extra.
- Details tab: the CBM Contacts card names the manager by the domain's own
  link (`partnerManager`, `cBMSponsorManager`) with the role labels *Partner
  Manager* / *Funder Manager* and *Additional manager*; the engagement-only
  stamping of a newly linked contact is guarded by entity, not by the flag.

Verified by tests only (five new across sessions, comms scopes and
documents). **crm-test's CRM change is owed to Doug** — the applier's apply
is blocked for the assistant — then the live pass as partner.manager and
sally.sponsor; production and Boston at a Sunday slot. The frontend needed
no change: every string already said "CBM contact".

## [0.250.0] — 2026-10-11

**feat(sandbox): the demo events carry presenters, a partner and a funder —
and the seeders make them, so a re-baseline keeps them.** Doug asked for
training data that shows events with presenters that are also related to a
partner and a funder. The droplet's reset log answered the second half of the
question before it was asked: the golden baseline dates from 09-07-26, and
`c_event_presenter` and `c_partner_profile_event` are the two record tables
newer than it, truncated at 04:00 UTC every night. Anything added by hand was
gone by morning; only a seeder stage plus a recapture survives.

- **`enrich_training_data.py` gained `add_event_showcase`** (`EVENT_SHOWCASE`):
  on `Hiring Your First Employee` Joe Mentor and the partner's contact
  Terrence Boyd present, Cuyahoga Small Business Alliance is the partner and
  Harrowgate Family Trust the funder; `Pricing for Profit` adds Matt Mentor,
  Northgate Chamber of Commerce and the funder it already had; `Marketing on
  a Shoestring` adds a guest presenter who exists only as a `Presenter`-typed
  Contact (Lena Okafor), the showcase partner and Blue Heron Foundation. The
  other two events get topics only. Presenters go through the application's
  own `events.service.add_presenter`, so a mentor's biography, title and
  photo are the copies a real add makes and a guest is created the way the
  editor's "new person" path creates one. Topics ride here because the reset
  empties `CEvent.topics` too. Every part is feature-detected as the
  application detects it (presenter entity, each sponsorship link, the
  topics field, the biographies switch) and skipped with a note on a CRM
  without it; a link already held is kept, never removed.
- **`seed_training_data.py` gained `stamp_management_teams`** — every partner
  and funder profile carries its management team, merge-only
  (`OPEN-ITEMS.md` #40a: the hand fix of 10-07 had already been reset away).
- **`deepen_showcase_records.py` related the partner through `hostedEvents`**,
  the single host link removed from crm-test on 10-07-26, so that write had
  failed quietly on every run since; it names `sponsoredEvents` now.
- Dry runs against crm-test are clean; `tests/test_sandbox_seed_scripts.py`
  proves idempotency, merge-only and the feature-detection skips against a
  fake CRM. Owed: the apply and the re-baseline (`OPEN-ITEMS.md` #45,
  `SANDBOX-RESET.md` § *Re-baseline*, which now says why a CRM change that
  adds a table always needs one).

## [0.250.0] — 2026-10-11

**feat(stamps): the nightly reconciliation puts every partner and funder
record, its company and its contacts into the domain team.** `OPEN-ITEMS.md`
#40, Doug's ruling 2026-10-11 (option B over a one-off script). The Sponsor
Manager Role reads funders, companies and contacts at *team*, and a record
that belongs to no team is invisible to every non-administrator on the team.
A read-only count on 10-11-26: production had 4 funder records with 1 in the
Sponsor Management Team, and 31 partner records with 17 in the Partner
Management Team (partners are unaffected today, the Partner Manager Role
reading at *all*, and would vanish the day the standard tightens it);
crm-test had 8 funders with 2 and 9 partners with 1 — the six sandbox
funders put in the team by hand on 10-07 were un-teamed again by the nightly
snapshot restore, as #40 predicted.

- **Phase C of `assignments/stamps.run_stamp_reconciliation`**
  (`run_team_reconciliation`): for each of `CPartnerProfile` /
  `CSponsorProfile`, resolve the domain team by the `partner_team_name` /
  `sponsor_team_name` setting, then merge it onto every record, the company
  its FK names and every contact its contacts link lists. Merge-only (a team
  is added, never removed), best-effort per record, one warning and a skip
  for a CRM without the team. Same timer (`ASSIGNMENT_RECONCILE_SECONDS`,
  daily), same summary line, which now carries `teamRecords` and
  `teamHealed`. Runs on every deployment including Boston, and re-heals
  the training sandbox every morning after its reset, so no re-baseline
  is needed. The accepted cost is the reconciliation's own: a record
  deliberately removed from its team is put back the next night.
- The quick-add stamps new records at source since v0.249.1; this pass
  converges what predates it.

Verified by tests only (four new in `tests/test_stamps.py`; the fake now
keeps list rows in step with updates). The live check is the first nightly
summary line on each worker after the deploy — `teamHealed` near the
counts above on the first night, then 0.

## [0.249.3] — 2026-10-11

**fix(sessions): the quick-added partner / funder record is owner-stamped in
both spellings.** Found while counting ownership for `OPEN-ITEMS.md` #40:
`CPartnerProfile` and `CSponsorProfile` carry the SINGLE `assignedUser`
field on crm-test (no `assignedUsers`), so the `assignedUsersIds` the
quick-add wrote since v0.195.0 was silently ignored there — the counts read
0 assigned users across 17 records — and the team was the only thing making
a new record visible to its creator (which, for a funder manager with no
Team read, never resolved before v0.249.1). `create_record` now writes
`assignedUserId` and `assignedUsersIds` both (`_owner_stamps`), the
contact's and company's rule. Production's `CSponsorProfile` answered one
record WITH a multi-user value, so the two CRMs may differ on the field;
writing both covers either. Verified by tests only.

## [0.249.2] — 2026-10-11

**fix(events): the contact and engagement Events tabs read registrations
under the application key, after the user's own read gates the tab.**
Found live by Doug as Pat Partner (Mentor Team + Partner Management Team,
not an administrator) on a contact's Events tab in the directory: *your
CRM role is missing read access to CEventRegistration records*. Verified on
crm-test as administrator and in the 08-31-26 capture of production's
roles: the Mentor Role, the Partner Manager Role and the Sponsor Manager
Role hold no access to `CEventRegistration` at all, so the tab — which read
the registrations as the signed-in user — has 403'd for every
non-administrator since Phase 6c shipped (administrators bypass ACL, which
is how it went unseen). The engagement record's Events tab in Client
Management read the same records the same way.

Doug's ruling 2026-10-11, option B over a role change on three CRMs: the
user's own read (the contact; the engagement's contacts) still gates the
tab, answering the same 403 / 404 as the rest of the record, and the history
itself rides the org-wide key — the partner / funder Events tab's rule and
the mentor-availability aggregate's. The cost, named: on these two screens
the CRM role no longer decides who sees which webinars a person attended;
anyone who may read the contact may. A keyless deploy reads as the user.

Verified by tests only (a guard test pins both routers' shape). The live
check is the same contact's Events tab as Pat Partner.

## [0.249.1] — 2026-10-09

**fix(sessions): the quick-add matches and owns the COMPANY under the
application key too; a refused link read is named as one.** The live check
of v0.249.0 as Sally Sponsor on crm-test got past the assignment check and
hit the next refusal, which the 403 wording again blamed on the Contact
grant. The web log had the real body: `HTTP 403 [No foreign record access
for link operation (Contact:account).] … cannotRelateForbidden … Account …
read`. The contact's `accountId` link needs the user to READ the company,
and the company had been created unowned under the org-wide key.

The same run found the worse defect: the company MATCH ran as the user, and
a role reading Account at *team* cannot see an unowned company — so each
attempt created another same-named Account (three "Acme Bank" rows on
crm-test by 02:36 UTC), exactly what the website rule exists to prevent. And
the Sponsor Manager Role holds no Team read, so the team lookup, also as
the user, silently resolved nothing: no record the funder manager created
carried the Sponsor Management Team.

- **Company match, website null-fill, type merge, team lookup and create all
  run under the intake API client** (`_find_or_create_company`,
  `_quick_add_team_ids`): its role reads Account and Team at *all* and holds
  Account create and edit. The user's read scope no longer decides whether
  a company is found — the public forms' behaviour. The Details tab's
  "+ New company" picker shares the function and gains the same.
- **The company is owned like the contact**: a NEW Account carries the
  creator and the domain team; a REUSED one GAINS them when missing
  (`_merge_owner_stamps`, org key, merge-only, best-effort). The contact's
  email match moved under the API client for the same duplicate reason; a
  reused contact gains the stamps the same way, and its null-fill still
  runs as the user, as does every create, so the CRM records the creator.
- **`forbidden_hint` names a refused link read**: a `cannotRelateForbidden`
  body on a create or update now reads *read access to the Account record
  this Contact links to — the linked record, not the Contact itself*.

Verified by tests only (one new quick-add test, one hint test, the Details
picker tests moved onto the API fake). The live check is unchanged:
"+ Add funder" on crm-test as Sally Sponsor saves and its Contacts table
shows the contact. The three stray Accounts go with the nightly reset.

## [0.249.0] — 2026-10-09

**fix(sessions): the quick-add contact is owned by its creator and team, on
both doors; a 403 that is an assignment refusal says so.** Found live by Doug
on crm-test as Sally Sponsor (Sponsor Management Team, not an administrator):
"+ Add funder" answered *your CRM role is missing create access to Contact
records*. The role holds Contact create. What the CRM actually answered was
`HTTP 403 [Assignment failure: assigned user or team not allowed.]` — the
Sponsor Manager Role's Assignment Permission is *not-set* (which EspoCRM
reads as *no*: a regular user may only create a record assigned to themself),
and the contact was created with no assigned user and no team. The company
step had already run under the org-wide key, so one `Account` was left behind
on crm-test (removed by the nightly reset).

- **The contact is owner-stamped like the profile.** `_create_quick_contact`
  now writes the creator as `assignedUserId` + `assignedUsersIds` (both
  spellings, the new-session precedent) and the domain's team as `teamsIds`
  on a NEW contact — exactly what the profile already carried. Partner and
  funder share the function, so both doors behave the same (Doug's ruling
  2026-10-09: "they are very similar actions, so they should not be
  different"). The Partner Manager Role only ever passed because it carries
  Assignment Permission *all* and reads Contact at *all* on both CRMs; the
  Sponsor Manager Role is *not-set* and *team* on both. A reused contact is
  not re-stamped — a team-read role can only match a contact it already
  reads. **Why the app and not the role:** the stamp also makes the contact
  visible to a team-read role, which no role change does, and it survives
  the roles standard tightening. The company is still created unowned under
  the org-wide key; whether a team-read role can see it is `OPEN-ITEMS.md`
  #40's question.
- **`forbidden_hint` names an assignment refusal.** A 403 whose body carries
  `Assignment failure` is the AssignmentChecker, not the scope table; the
  hint now reads *the Assignment Permission its Contact write needs — the
  CRM refused the record's assigned user or team, not the Contact grant
  itself*, so nobody is sent to ask for a grant they already hold. The Track
  F production apply page's section 4, step 10 names the old wording; both
  wordings mean the same thing there.

Verified by tests only (two new in `tests/test_quick_add.py`, one in
`tests/test_espo_errors.py`). The live check is "+ Add funder" on crm-test
as Sally Sponsor: the funder saves, and its Contacts table shows the new
contact. No flag; rollback is a revert.

## [0.248.0] — 2026-10-09

**fix(receipts): the hourly sweep stops rewriting every receipt; perf: every
API request logs what it cost.** Two changes, the last two items of the
10-09-26 performance review.

- **The receipt comparison converges.** On production the hourly sweep
  reported "211 checked, 0 created, 206 updated" — a rewrite of nearly every
  receipt, every hour, ~400 needless CRM calls an hour. `sync_row` compared
  the stored value to the expected one with a bare `!=`, and a text value the
  CRM hands back is not byte-for-byte what was sent (an empty string reads
  back as null; line endings and trailing whitespace are normalised).
  `_same` now compares text the way a reader would (None ≡ "", CRLF ≡ LF,
  trailing whitespace ignored), so a write happens only when the receipt
  would actually say something different. **Which key was differing on
  production is inferred, not verified** — crm-test holds no receipts and
  production's key is not readable from a workstation — so the sweep's
  summary line now ends with `differing keys: intakeMessage=206, …`, and a
  per-receipt DEBUG line gives the stored/expected lengths (never the
  content). The first production sweep after this deploys answers the
  question; if the count does not fall, the named key is the next fix.
- **A timing line per API request.** The web log had no request durations,
  so slowness could only be felt. `_request_timing` logs
  `timing GET /…/api/… 200 812ms crm=9/640ms` for every request whose path
  contains `/api/` (pages, assets and `/healthz` are skipped): total time,
  and how many CRM calls the request made and their total time, counted in
  `EspoClient._request` through a per-request contextvar. The same figures
  ride a `Server-Timing` header, so the browser's network panel shows them.
  `REQUEST_TIMING_LOG_MS` (default 0 = every API request; `/setup` →
  Reliability, web) raises the bar to only slower requests.

## [0.247.0] — 2026-10-09

**perf(comms): the Gmail sync rebuilds its mailbox scopes only when the CRM
has changed.** `crm.build_scopes` read every manager's engagements, partners
and funders and each record's contacts on every five-minute pass — about 400
CRM reads a pass on production, most of the worker's CRM load (the 10-09-26
review: ~87 CRM calls a minute). `comms/scopes.scopes_for_pass` now keeps the
previous pass's scopes and asks the CRM five one-row questions instead — any
`CMentorProfile` / `CEngagement` / `CPartnerProfile` / `CSponsorProfile` /
`Contact` row modified since the last build? — rebuilding when one says yes,
when the check cannot be answered (fail open to freshness), or when the scopes
are older than `COMMS_SCOPE_REBUILD_SECONDS` (default 3600, `/setup` → Email;
0 rebuilds every pass, the old behaviour). The watermark sits 60 s behind the
build so a write racing the read is not missed. **Doug's ruling 10-09-26,
option A**: the one path the check does not see at once is linking an
already-known contact to an existing record, which (inferred, not checked)
leaves the record's modification time alone — a message from that person
inside the hour is skipped by the stale scope and, because a skipped message's
cursor moves on, is not captured for that record; the hourly rebuild bounds
it. Verified against crm-test that the modified-after filter answers a count
for all five entities. Third of the four review items; the receipt-sweep
defect is still owed.

## [0.246.0] — 2026-10-09

**perf(espo): CRM metadata is remembered for a minute.** Field definitions,
layouts, translated labels and enum options were read from the CRM on every
request — a session-tool record page made six such reads in a row (~0.77 s on
production), and the per-request caches in `directory/` and `sessions/` ended
with the request. `EspoClient.metadata` / `layout` / `i18n` /
`metadata_enum_options` now serve repeat reads from a process-wide cache for
`CRM_METADATA_CACHE_SECONDS` (default 60, `/setup` → Reliability; 0 reads
the CRM every time), keyed by CRM address **and caller identity** (a digest of
the credential — a user with a team layout set, or an admin, never sees
another's copy). Values are deep-copied out; errors are never cached; an
absent key (200 + empty body → None) is, so a feature-detected field shows
within a minute of its build. **Armed, not merely configured**: only
`create_app` and `worker.main` switch it on, so a script that builds its own
client — the CRM-plan applier above all, which reads metadata back after a
build to prove it landed — keeps exact reads. `tests/conftest.py` disarms and
empties it before every test. Second of the four 10-09-26 review items; the
receipt-sweep defect and the Gmail scope rebuild are still owed.

## [0.245.0] — 2026-10-09

**perf(espo): every CRM call shares one connection pool.** `EspoClient._request`
opened a fresh `httpx.AsyncClient` per call, so each call paid a TCP + TLS
handshake. Doug reported pages getting slower; the review (10-09-26) found a
session-tool record page making nine such calls in a row (~0.8 s on
production) and measured a fresh-connection call at ~100-125 ms against ~37 ms
reused. All calls now go through one process-wide pool (`core/espo.shared_http`,
keep-alive 55 s — under the CRM's nginx 65 s — 20 connections, 10 kept), bound
to the running loop and closed by the web lifespan and the worker's exit.
Credentials still ride per request in the headers, so the per-user token
clients and the API-key client share sockets safely. A pooled socket the server
closed while idle is retried once on a fresh one for a **GET only** — a write
is never replayed. Measured against crm-test, eight sequential metadata reads:
~1,530 ms per-call client → ~940 ms pooled (−40%). No flag; the rollback is a
revert. The other integration clients (Drive, Calendar, Zoom, Directory,
mailing) still open a client per call — lower volume, a follow-up. Also from
the review and still owed: a short-TTL metadata cache, the hourly receipt
sweep rewriting 206 of 211 production receipts (a comparison that never
converges — a defect), and the Gmail sync rebuilding every manager's scope
every five minutes (~87 CRM calls/min on production).

## [0.244.1] — 2026-10-09

**fix(mailing): a vendor contact on Temporary Hold is withheld from the push,
as ruling 2 says.** The plan swept only `status=unsubscribed`; it now sweeps
`temp_hold` too (`WITHHOLD_STATUSES`), so a contact staff put on hold at the
mailing service is never re-added by the nightly push. Found in the crm-test
live pass: the vendor's contact screen offers staff only *Subscribed* and
*Temporary Hold* — a contact can be unsubscribed only by the recipient
clicking an email's link — so Temporary Hold is both a real state and the
only way to exercise the withhold path on a trial account. The pull still
applies unsubscribes only (§ 11.6, bounces unverified). Live pass so far:
sections 2 and 3 passed (first secret ever stored from /setup on a live
deployment; Connect round trip; connected as the trial account); § 4's dry
run, apply (list created, three sandbox contacts imported) and the vendor's
list verified by Doug.

## [0.244.0] — 2026-10-09

**feat(mailing): the audience push and the unsubscribe pull (Phase C piece
3, plan § 11.5–11.8).** `core/mailing_sync.py`: the audience is every CRM
Contact with the marketing opt-in and a usable primary address (opted-out and
invalid addresses excluded, read under the org-wide key at the CRM's page
limit); the plan adds the audience minus the list, removes the list minus
the audience (removed from the list, never deleted), and **withholds anyone
the vendor holds as unsubscribed** (ruling 2); the list is found by name and
created when absent. The pull reads unsubscribes since the cursor and marks
the matching Contact address opted out through `emailAddressData`,
advance-only, skipping anyone the CRM does not hold; the cursor moves only
after a clean pass and to the pass's start. Two **Operations jobs**,
*Mailing list push* and *Mailing list unsubscribe pull*, each dry-run then
apply-that-plan, so the first run is read before it writes; the **worker**
runs the same functions nightly and hourly behind `MAILING_SYNC`, with
alerts said once (re-authorisation weekly, a failed or partial pass daily).
The Readiness line shows the last push's counts. Twenty-one tests.

## [0.243.0] — 2026-10-09

**feat(mailing): the mailing service can be connected from System Settings
(Phase C, pieces 1 and 2 of `prds/mailing-list-and-event-sponsorship-plan.md`
§ 11).** `core/mailing.py` is the whole vendor boundary for Constant Contact:
OAuth2 state signing and the authorise address, the code exchange and
rotating refresh with Basic auth, a one-row `mailing_connection` table
(migration 0030, kept by the sandbox reset) holding the token pair as Fernet
ciphertext and **refused without `APP_ENCRYPTION_KEY`**, the
one-refresher-at-a-time rule under `SELECT … FOR UPDATE`, and an API client
paced at the vendor's four a second with one refresh-and-retry on 401 and
one Retry-After wait on 429. Seven settings under the *Mailing service*
label (`MAILING_SYNC` off by default on the worker; the client ID and secret,
the secret masked and encrypted; list name, push and pull intervals, base
URL). The **Feature readiness** tab gains *Mailing list sync* with a
connection line no other feature has (connected as / not connected / needs
re-authorisation), the redirect address computed from `APP_BASE_URL` with a
Copy button, and **Connect** / **Disconnect**; `/api/setup/mailing/connect`,
`/callback` and `/disconnect` sit behind the page's admin gate and the
outcome lands on the Readiness tab as a banner. Every connect and disconnect
is action-logged, naming the account and never a token. **Nothing pushes or
pulls yet** — that is section 4 of `MAILING-SETUP.md`, the next piece. The
five vendor shapes the guide pages do not state are marked *inferred* in
the module docstring and listed in plan § 11.10 for the first dry-run.
Fifty-six tests; the store's four Postgres tests ran green against a
throwaway Postgres 16, and one caught a mark rolled back inside the locked
transaction.

## [0.242.0] — 2026-10-09

**feat(events): an event carries several curated topics (Track F, F1).**
Design `prds/events/CBM_Events_Topics_Design.md` (Doug's ruling 10-08-26:
no user-entered topic — staff pick from the list or change the list in the
CRM; one decision, D1, ruled the same night). A new multiple-choice field on
the event, `topics`, holds every subject with the same ten values as the
single `topic` it supersedes; the editor shows **Topics** as the existing
tick list where Topic stood; the recorded library's filter offers every
topic any recording carries and a chosen topic matches a recording carrying
it among others (F1-2); the event page's eyebrow and the staff grid's chips
name all of them; the public payloads keep `category` (the first topic) and
gain `categories`; the Events tabs' Topic column names every topic.
**Feature-detected, no switch** (the F2/F3 pattern): a CRM without `topics`
behaves exactly as v0.241.2, and on a CRM with it the single `topic` is
retired from the editor, the write whitelist and every read
(`service.event_topics` — the retired column stays in the CRM). The public
filter's order now follows the live field's option order, with
`cfg.TOPIC_ORDER` as the fallback. `scripts/migrate_event_topics.py` copies
each event's single topic into the new field once (dry-run by default,
idempotent, refuses to run before the plan, names a value outside the list
rather than writing it); it ships in the image so production's copy runs
from inside the container. Plan file `scripts/plans/cevent-topics.json`.
Fifteen tests.

## [0.241.2] — 2026-10-08

**chore(crm): the CRM-plan applier ships in the image.** The applier that
built `CEventPresenter` on crm-test (`apply_crm_plan.py`, with its credential
helper `espo_admin.py` and the `run_with_admin.py` launcher) lived only in the
CRM-changes skill directory under `.claude/`, which is not tracked, so it was
in no deployed container, and production's structural changes run from inside
the deployed web container. All three now live under `scripts/` and the skill
directory keeps shims that run them, so a plan file under `scripts/plans/` can
be applied to production the same way it was applied to crm-test, with the
same fingerprint. A new test pins the naming rules and the presenters plan's
dry-run fingerprint (`5a78484e6b9c`) on a CRM without the entity, and the
refusal of a non-crm-test target without `--production`. No application code
changed; the version moves so `/healthz` can say whether a container carries
the applier (`cevent-presenters-crm-handoff.md` § 5).

## [0.241.1] — 2026-10-08

**fix(events): a new presenter's typed title lands on the presenter entry.**
Found by the live pass (`OPEN-ITEMS.md` #39, section 3 step 10): the guest's
card showed the company but no title. EspoCRM's `Contact.title` is not a
stored field — it is a read-only mirror of the person's role at their primary
Company (`notStorable`, selected from `accountContactPrimary.role`), so a
Contact with no Company has no title and the typed one was discarded. The add
no longer sends it to the Contact and copies it onto the entry's
`presenterTitle` instead (where D2 put every presenter fact). The same pass
found the Marketing Admin Role needs **Assignment Permission `all`**, not
`team` (EspoCRM refuses, at the team level, a new record with neither a team
nor an assigned user); `scripts/migrate_presenter_roles.py` now sets it, and
crm-test has it. One test changed.

## [0.241.0] — 2026-10-08

**feat(events): presenters on an event, with a biography and photo per
event (Track F, F4).** Design `prds/events/CBM_Events_Presenters_Design.md`
(Doug's eight requirements and two decisions, 10-07/08-26). A new CRM record
type, `CEventPresenter`, joins one event to one presenter and carries the
biography, title, company, photo and display order — **copies** made when the
presenter is added and never refreshed from the person (F4-1, F4-2, F4-6). The
event editor gains a Presenters group: search the CRM's Contacts by name or
email, or add a new person, whose unknown email creates a `Presenter`-typed
Contact (F4-3); a mentor's biography, title and photo are copied in once;
edit in place (biography in the shared rich-text editor with no image button —
public text), replace the photo for this event only, reorder, remove. One
switch per event, **Show presenter biographies** (F4-4). The public and portal
event pages show a presenter card per entry — name, title · company, photo or
initials, biography when the switch is on — through the shared body renderer
and a new shared stylesheet. Every staff read and write runs **as the
signed-in user**; the Marketing Admin Role gains Contact create + read and
mentor-profile read (`scripts/migrate_presenter_roles.py`, decision D1); the
org-wide API role gains read on the new entity for the page reads. Ships
**dark**: `EVENT_PRESENTERS` (off, `/setup` → Features) **and** CRM feature
detection, which fails closed. **crm-test's CRM side is done** (plan
`scripts/plans/cevent-presenters.json` applied and read back; the role script
applied; the org key reads the entity); production and Boston are owed
(`cevent-presenters-crm-handoff.md`). Twenty-one tests. **Verified by tests
only** — the live pass is `OPEN-ITEMS.md` #39.

## [0.240.0] — 2026-10-07

**feat(events): an Internal event's Join URL can be typed in Event
Administration (F5 design D3, `OPEN-ITEMS.md` #38).** Found by the F5 live
pass: the Join URL was app-managed and filled only by Zoom, and Zoom is for
Public events only, so the member page's join-link rule had nothing to show
for an Internal event and the staff guide sent people to the description.
Doug's ruling (10-07-26): editable for Internal events only; Zoom keeps owning
it for Public ones. The field spec gains `editable_when`, a rule that offers an
app-managed field in the editor while another field holds a listed value and
lets the update path admit it under the same condition, judged against the
record **as saved** — so a Public event's posted-back value (the editor posts
every field) is dropped rather than written over Zoom's, and a CRM without the
audience field unlocks nothing. The Join URL moves to the Place & capacity
group with help text naming the rule. Guide line replaced in
`event-administration.md`. Nine tests. Verified by tests only.

## [0.239.1] — 2026-10-07

**fix(portal): the member page no longer blames the public-pages switch for a
Public event that has no web address.** Found in the F5 live pass, section 5
step 12: crm-test's seeded webinar "AI Tools for Small Business" has no slug,
so it has no page anywhere (its public calendar card has no link either), and
the member page said "the public webinar pages are not switched on in this
deployment" — untrue, and pointing staff at the wrong fix. The detail payload
now carries `publicPagesActive`, and the page says which of the two it is; for
a missing address it tells staff that saving the event in Event
Administration gives it one (the update path assigns a slug when there is
none). One test.

## [0.239.0] — 2026-10-07

**feat(events): partners and funders on an event, and an Events tab on the
Partner and Funder records (Phase B of
`prds/mailing-list-and-event-sponsorship-plan.md`).** Doug's rulings
2026-10-07: many partners per event through one many-to-many link; the
Partner and Funder Management records show their events with registered,
attended and became-a-client counts; "requested a mentor" is not a separate
count. No feature flag — everything is feature-detected from the live CRM's
links, so a CRM without the partner build (production, Boston) shows no
Partners picker and an explanatory Events tab until Phase A lands there.

- **Event Administration**: a *Sponsorship* group in the editor with a
  Partners and a Funders picker (checkbox list with a filter; a stored link
  the list no longer offers stays visible and ticked), the same two on the
  Overview facts ("—" when empty or unreadable). The pickers are
  **relationships**, so they ride their own request —
  `PUT /events/api/events/{id}/sponsors` with the exact set per link — never
  the record PUT, where a `*Ids` value is silently ignored. Written as the
  signed-in user; ONLY a `noAccessToForeignRecord` denial is retried as the
  provisioning admin (`events/service._relate_or_escalate`, the co-mentor
  precedent), because the Marketing Admin Role now reads partner and funder
  profiles and does not edit them. A forbidden option list degrades the
  picker to read-only with the current names and an explanation, never an
  empty list. `GET /fields` carries `links`; `GET /events/{id}` carries
  `sponsors`. Action-logged as "Event Sponsors Updated".
- **Partner and Funder Management**: an **Events** tab just before
  Communications (`DomainConfig.sponsored_events_link = "sponsoredEvents"`,
  gating both the tab and `GET /records/{id}/sponsoredevents`; the mentor
  router never carries it). Totals tiles plus one sortable row per linked
  event: date, title, status, registered, attended, became clients. Computed
  in ONE place, `events/reporting.sponsor_rollup`, with the programme's
  conversion rule scoped to the event (an attendee whose engagement was
  created after it started); clients are unique people in the totals. Two
  best-effort layers: unreadable registrations make every count `None`
  (rendered "—", never 0), unreadable engagements only the client count.
  **The counts run under the org-wide API key** once the user's own client
  has read the parent record — the Partner Manager and Sponsor Manager roles
  hold no access to events, registrations or engagements (read live on
  crm-test 2026-10-07), and the numbers are non-sensitive aggregates, the
  directory-availability precedent. A keyless deploy reads as the user.
- `events/config.SPONSOR_LINKS` is the spec: name, label, far entity and
  reverse link, verified against crm-test's metadata on 2026-10-07.
- **`CEngagement` has no `contactId`** — found live on crm-test 2026-10-07 by
  the non-admin pass: the client count's engagement lookup answered *400 Not
  existing attribute 'contactId' in where* and every "Became clients" read
  "—". Both the per-partner rollup and the programme conversion report
  (latent since Phase 6c — never run against a real CRM) now query
  `primaryEngagementContactId`, the belongsTo the intake sets on every
  engagement (`events/reporting.ENGAGEMENT_CONTACT_FK`).
- Tests: `tests/test_event_sponsorship.py` (24). **Live pass on crm-test
  2026-10-07**: by Doug as an administrator (every step), then by Claude in
  the browser as the three sandbox logins — the pickers list for Mark
  Marketing, a relate AND an unrelate as him succeed with the log showing
  *retrying as the provisioning admin*, the Events tab fills for Partner
  Manager and for Sally Sponsor (whose roles hold no event access). The
  client-count fix is the one thing not yet seen live; `OPEN-ITEMS.md` #39.

## [0.238.1] — 2026-10-07

**fix(receipts): a receipt-status option built in the CRM activates without a
restart.** Applying `Held-Duplicate` / `Held-Company` on crm-test (item 11)
showed that `core/receipts.py` read each gated field's option list once per
process and kept it until restart, so "activates with no deploy" was true only
of a process started after the option existed. Both caches (`intakeStatus`,
`form`) now share `_cached_options`: a routine refresh every
`OPTIONS_TTL_SECONDS` (15 min) **and a re-read on a miss** — when the value
about to be downgraded or dropped is not in a list older than
`OPTIONS_MISS_RECHECK_SECONDS` (60 s). A hit never re-reads, so the steady
state costs nothing; an unreadable re-read keeps the last good list. Four
tests.

## [0.238.0] — 2026-10-07

**feat(intake): a public submission naming a company that exists at a
DIFFERENT web address is HELD for staff, not delivered.** The public-form
twin of v0.237.0's quick-add rule, by Doug's ruling the same day: the forms
cannot refuse (the submitter is an anonymous visitor who cannot fix CRM data,
and naming the company on file to them hands our records to anyone who types
a name) and must not merge (one business would land on another's record —
for a client, on another business's client profile and engagement). Plan:
`prds/company-website-hold-plan.md`.

- `core/crm_upsert.CompanyConflict` + `conflicting_website` +
  `fill_company_website`; the client-intake, partner and sponsor
  orchestrators raise the conflict on a matched company **before any record
  is written**, null-fill a missing website otherwise. Pre-startup client
  intake collects no website and never conflicts. The quick-add now shares
  the same comparison helper.
- **`held_company`**, a new store status: in `OPEN_REVIEW_STATUSES` (a new
  item in Submission Admin, counted in the portal badge and the analytics
  attention metric) and in the redrive guard. The worker and the synchronous
  path both catch the conflict and hold the row with the explanation; the
  visitor sees "received" either way. Storeless (dev) writes a direct
  receipt.
- **`delivery_overrides`** (migration 0029): staff-supplied values the worker
  merges OVER the captured payload before validation. The captured payload is
  never rewritten — it is the record of what the visitor sent.
- **Submission Admin**: a **Company ▾** control on a Held-Company row with
  two decisions, both re-queue — *Same company* blanks the submitted website
  so the name match reuses the company on file; *Different company* takes a
  qualified name (refused if blank or identical to the one on file) and
  delivers as a new company. `POST /ops/api/submissions/{id}/company`. The
  form's `company_keys` on its `FormSpec` say which payload keys those are.
  Discard stays available; a plain Re-drive is deliberately not offered (it
  would hit the same conflict).
- **Receipt vocabulary**: `Held-Company`, feature-gated like Held-Duplicate
  (falls back to `Received` with the explanation in `intakeMessage` until the
  CRM option exists). Handoff: `cintake-submission-company-status.md`,
  `OPEN-ITEMS.md` #11.
- Tests: `tests/test_company_hold.py` (23) — helpers, the three
  orchestrators, the worker hold and both override merges, the receipt word
  and gate, and the resolution endpoint's six cases.

## [0.237.0] — 2026-10-07

**feat(sessions): "+ Add partner" / "+ Add funder" refuse a same-named company
at a different web address.** Doug's request on 2026-10-07, following the
v0.236.0 discussion of how a company is matched (exact name, nothing else):
two businesses can share a name, and the name match would silently merge the
second into the first's record. Ruling the same day: **refuse and explain**,
never create a second same-named Account — EspoCRM's own duplicate check
rejects one, and every name-based match in the CRM (the four public forms,
the quick-add, EspoCRM's detection) would be ambiguous from then on.

- `sessions.service._find_or_create_company`, the one function behind both
  quick-add buttons AND the Details tab's "+ New company" picker: when the
  user enters a website and the same-named company's stored website is a
  different address, the save stops with a 400 naming the existing company
  and its website, and nothing is written. The message tells the user to
  qualify the name (a city, say) if it is a different company, or clear the
  website if it is the same one.
- A same-named company with **no** website stored still matches and gains the
  website by null-fill (best-effort). No website entered ⇒ the name match as
  before.
- `core/crm_upsert.website_key` is the comparison: scheme, a leading `www.`,
  case, a trailing slash, query and fragment never count as a difference;
  the path does (`example.org/program-a` is not `example.org/program-b`,
  and a programme inside an organisation is often exactly what a second
  partner record is). `COMPANY_SELECT` now reads `website` too.
- The public intake forms are unchanged — they collect a website but match
  by name only, as before. Extending the rule there is a separate decision.
- Tests: seven for the key, four quick-add cases (refused / same site in
  another form / no stored site filled / no site entered), two for the
  Details picker including the route's 400.

## [0.236.0] — 2026-10-07

**feat(intake): a company the CRM already knows gains the new door's role.**
Doug's question on 2026-10-06: a funder wants to become a partner — what is
the proper way to set them up? The answer exposed a split. The staff quick-add
in Partner / Funder Management merged the new `cCompanyType` value into a
reused company; the four public forms (client intake, information request,
partner, sponsor) found the same company by name, reused it and left its type
list untouched. A funder's company that applied as a partner stayed typed
`Sponsor` only, so every grid, filter and report keyed on the Partner type
missed it. Doug ruled option 2 on 2026-10-07: enforce the one rule on every
door.

- `core/crm_upsert.merge_company_type` — the shared rule. Merge-only (a value
  already present is never removed), one update when a value is missing,
  best-effort (a refused update is logged and the submission carries on — the
  type is a classification, never a reason to lose a lead). `COMPANY_SELECT`
  is what a company find must select for the merge to append rather than
  overwrite.
- All four public-form orchestrators call it on a matched company;
  `sessions.service._find_or_create_company` (quick-add) now calls the same
  helper instead of its own copy, so the five doors cannot drift again.
- **Deliberately unchanged:** an existing Contact's `cContactType` and company
  link. Both stay null-fill-only — rewriting a person's type on a repeat
  submission is the curated-data overwrite the null-fill rule exists to
  prevent. A separate ruling if contacts should accrue roles the same way.
- No feature flag: the rule was already the application's rule on one door.
  Rollback is a revert.
- Tests: five for the helper, one existing-company case per form (the
  sponsor and client-intake matched-account tests gained the assertion),
  quick-add's existing test unchanged and green.

## [0.235.1] — 2026-10-01

**fix(events): Event Administration 500'd on production — a metadata key the
CRM does not have answers HTTP 200 with an EMPTY body.** Reported by Doug on
2026-10-01 ("request failed (500)"); root cause verified on crm-test the same
hour: `Metadata?key=entityDefs.CEvent.fields.nonexistentField.options` → 200,
`''`. `EspoClient.metadata_enum_options` called `resp.json()` on that, which
raises `JSONDecodeError` — **not an `EspoError`**, so `service.field_options`'
best-effort catch never saw it and `GET /events/api/fields` died on the first
F2/F3 enum field (`audience`) production's CRM does not have yet. **Latent
since v0.233.0 reached production on 2026-09-29**; crm-test never hit it
because every field exists there, and nobody had opened Event Administration
on production since. Not caused by v0.235.0, but found the day after it.

- `core/espo.py`: `metadata()` and `metadata_enum_options()` read an empty or
  non-JSON body as **None** ("not there"), never as a crash — through one
  helper, `_json_or_none`, whose docstring records the EspoCRM behaviour.
- `events/service.field_options` also catches `ValueError`, so a field the CRM
  lacks yields an empty option list whatever the transport hands back.
- Three client tests with real `httpx.Response` bodies, one service test.
- **The lesson for the feature-detect convention**: "the code is dark until
  the CRM has the field" was true of every read that went through
  `live_event_fields`, and false of the one that asked the CRM for each enum's
  options by name. A feature-detected field's *options* read must tolerate the
  field being absent, and the client now guarantees it for every caller.

## [0.235.0] — 2026-09-30

**feat(portal): upcoming events on the portal home page, and a member page per
event (Track F, F5).** Doug's six rulings of 09-30-26 and the two design
decisions (D1, D2); design record `prds/events/CBM_Events_Portal_Calendar_Design.md`.
**Ships dark** behind `PORTAL_CALENDAR` (off; `/setup` → Features), which also
needs Events & Webinars on.

- **The rail.** The home view is two columns: a 22rem rail of upcoming events on
  the left and the existing sections filling the width on the right. The
  portal's 750px width cap (and the 1200px container cap under it) are gone —
  the no-width-caps ruling. The rail lists the next `PORTAL_EVENTS_WINDOW_DAYS`
  (default 30) in full and folds the rest behind "*N* more events later"
  (F5-2). Rows are title, "Tue 14 Oct · 6:00 PM - 7:00 PM", and marks: Public,
  Team (limited to teams you belong to), Registered / Waitlisted (F5-6 keeps
  rows short). On a phone (≤767px) the rail becomes a one-line strip — "Next:
  Mentor Roundtable · Tue 14 Oct · 3 more" — that expands on a tap (F5-5).
- **Two switches**, Internal events and Public webinars, both on by default,
  saved to the member's account through the F3 preference store
  (`events.calendar`); hiding both shows "You have hidden all events. Show
  them" rather than a blank rail (F5-3).
- **Register in the row and on the page**, one action in both, each behind a
  one-line confirmation ("Register for Board Meeting on Thu 23 Oct? Yes / No");
  Cancel likewise, through the new `POST /api/portal/events/{id}/cancel`, which
  finds the member's OWN registration by their resolved address and runs the
  same cancellation as the emailed link (seat freed, Zoom removal, waitlist
  promotion). Refusals show in the row in the server's words; the button is
  never disabled or hidden for a permission reason (F5-4).
- **The member page**, `/portal/events/{id}` (D1: the id — Internal events often
  have no slug). Behind the portal sign-in: a signed-out visitor is sent to
  `/?next=…`, and the portal now forwards a `next` under `/portal/events/`. It
  renders the same body as the public event page through the new shared
  `frontend/shared/event-body.js` (hero, eyebrow, title, when-line, summary,
  facts, overview, syllabus), which the public page now uses too (F5-1). The
  action box is Register / Registered + Cancel for an Internal event that takes
  registrations, "Registration has closed" when it did and closed, nothing for
  an event that takes none, and **View on the website / Sign up on the
  website** for a Public webinar (F5-6). **The join link (D2)**: an online
  Internal event's link goes to every member when the event takes no
  registrations, and only to registered members when it does — decided
  server-side, so an unregistered member's payload never carries it.
- **New reads, all under the organisation-wide key with `visibility.is_shown`
  on the portal surface:** `GET /api/portal/events/{id}` (the calendar row plus
  overview, syllabus, join link and the member's own registration) and
  `GET /api/portal/events/{id}/image` (the graphic, keyed on the id because the
  public route is keyed on the slug and gated on the public surface, which made
  every Internal event's picture unreachable). Outside the member's teams,
  unticked and unknown all answer 404 with the same words, so an address
  confirms nothing. The calendar payload gains `windowDays`, `myRegistration`
  and `takesRegistrations`, from one paged registration read per hundred
  events — never one per row.
- **`GET /api/portal/session`** gains `eventsCalendar`, which is what tells the
  home page to render the rail at all.
- **Verified by tests only** (25 new; suite green). Nothing has been seen in a
  browser or as a real member — `OPEN-ITEMS.md` #37 is the live pass, and the
  switch stays off until it runs.

## [0.234.1] — 2026-09-29

**feat(assignments): CoMentors in the mentor detail popup's stats line**, between
Active and Max — the same value as the roster column, from the same row.

## [0.234.0] — 2026-09-29

**feat(assignments): a CoMentors column in Available Mentors, and On-Hold counts
as an active client.** Doug's rulings of 09-29-26.

- **CoMentors** sits between Active Clients and Max Clients in Client
  Administration → Available Mentors. It counts the active engagements where the
  mentor is a **non-primary** mentor (`CEngagement.additionalMentors`), read
  through each mentor's `engagements` reverse link — one related-list read per
  mentor, eight at a time (`service.mentor_comentor_counts`). An engagement where
  the mentor is also the primary is left out, because it is already in Active
  Clients. It is sortable. A failed read for one mentor shows "—", never 0.
- **CoMentors does not change Available.** Available is still Max Clients minus
  Active Clients.
- Only this roster asks for the count (`list_all_mentors(include_comentors=True)`).
  Mentor Administration uses the same function and makes no extra reads.
- **On-Hold now counts as an active client everywhere.** It is added to
  `ACTIVE_CLIENT_STATUSES`, which feeds Active Clients, Available and Assigned
  (30d) in both mentor grids and the Mentor Administration detail card, plus the
  directory's availability bar. The Analytics metrics already counted it, so
  every screen now reports the same number.
- Verified by tests, and by one read against crm-test with the organisation-wide
  key: 26 mentors, no failed reads, Joe Mentor and Matt Mentor showing 1 each.
  Not yet seen in a browser. Not yet read as a real Client Administration
  non-admin.

## [0.233.0] — 2026-09-29

**feat(events): event audience and display time — Track F, features F2 and F3.**
Doug's rulings of 09-27/28/29-26; design
`prds/events/CBM_Events_Audience_and_Display_Design.md` (decisions D1–D4).

- **One visibility rule**, `events/visibility.py`. "Show this event" (the CRM's
  `publishToWebsite`, relabelled) decides *whether*; the new **Audience**
  (Internal / Public) decides *where*; the display time (`eventReleaseDate`,
  reused by ruling D1) decides *when*. Every public read, the public
  registration form and the portal calendar call it, and a guard test fails on
  any other read of the tick. **An empty audience carries over from the tick**
  (ticked → Public, unticked → Internal), so every existing event keeps its
  behaviour with no data change, and a CRM without the fields behaves exactly
  as before.
- **Fixed on the way:** the public registration form checked only the tick, so
  it would have taken sign-ups for an Internal event, or one before its display
  time. It now refuses both as "not found".
- **Event Administration** gains Audience, Reach, Chapters, Limit to teams,
  Takes registrations and Display from — each feature-detected, shown only when
  it applies — a multiple-choice control, non-blocking save warnings, and a
  **Shown** column (Hidden / Appears *date* / Public / Internal / Internal,
  limited). New events start Public, reach this chapter. The creating chapter is
  always added to the reach, server-side.
- **Zoom webinars for Public events only** (ruling D2); an existing webinar is
  never cancelled by an audience change.
- **Portal endpoints for F5** (open to every signed-in user, organisation-wide
  key): `GET /api/portal/events` (Internal events to the member's teams plus the
  chapter's Public events, all past their display time) and
  `POST /api/portal/events/{id}/register` (Internal events that take
  registrations; source `Portal`; linked to the member's own Contact, never a new
  one). The team limit is a display filter, not confidentiality (ruling D4).
- **Per-user preferences**: table `user_preference` (migration **0028**, kept by
  the sandbox reset) and `GET`/`PUT /api/portal/preferences/events.calendar`.
- New setting **`CHAPTER_KEY`** (default `cleveland`; `/setup` → Presentation).
- **CRM**: `scripts/plans/cevent-audience-display.json`, applied to **crm-test**
  2026-09-29 and verified; production and Boston owed —
  `cevent-audience-display-crm-handoff.md`,
  `scripts/migrate_event_audience_schema.py`.
- Verified by tests (48 new) and a stub-harness browser pass of the editor;
  the live review as real non-admin members is owed (`OPEN-ITEMS.md` #35).

## [0.232.0] — 2026-09-25

**feat(branding): the chapter's acronym replaces "CBM" in every UI string.**
Doug's ruling (2026-09-25), after Boston's build showed CBM on every page:
*"create a setting for capturing the Chapter Acronym that will be inserted in
all UI strings that today contain CBM."*

- New setting **`ORGANIZATION_ABBREVIATION`** (default `CBM`; `/setup` →
  Presentation → *Chapter acronym*; the chapter settings generator reads it from
  `chapter.abbreviation`). Same safety property as the name: an unconfigured
  deployment renders exactly what it always did, and every existing test passed
  unchanged.
- Token **`{{abbr}}`** beside `{{org}}` in `core/branding.py`, substituted as
  `.html` and `.js` files are served — 59 places across the public forms, the
  portal, Client Administration, Mentor Administration, My Mentor Profile, the
  session tools, the directory and My Email ("ask CBM staff", the "CBM
  Contacts" table, "CBM — …" tab titles, "no CBM email on your profile").
- **`branding.abbr()`** for server-side messages (46 places: the permission
  messages in eight routers, profile-not-linked messages, the sign-in and
  password-reset errors, calendar-event text, the daily digest subject, the
  alert sender name, event and Zoom fallback titles) and **`render_text()`**
  for labels built at import time (field labels, overview items, analytics
  subtitles, the settings page's own captions), rendered where they are served.
- The public programme's gold band default is now `{{abbr}} Workshops Program …`
  and all three hero settings honour the tokens, so Boston's page stops saying
  CBM the moment it takes this release.
- Guard: `tests/test_shared_branding.py` fails on any served page or script
  that types the word CBM outside a comment or identifier. **Not swept, by
  design:** the CRM list values "CBM Client or Volunteer" / "CBM Email" (data
  synced from the CRM) and the CRM's own field labels — both are CRM-standard
  decisions, `prds/chapter-network/TASKS.md` G1 item 26. Inventory:
  `prds/chapter-network/chapter-neutral-wording-inventory.md`.

## [0.231.1] — 2026-09-16

**Released 2026-09-23 as tag `v0.231.1`** (the release lane had stood at
v0.228.1 since 09-13). The tag also carries, with no runtime change: the chapter
spec script fixes (a valid `APP_ENCRYPTION_KEY`, every chapter setting in the
spec), the chapter information form (`scripts/chapter_form/`), and the removal
of three committed overlay backups, one of which exposed production's
`APP_ENCRYPTION_KEY` (`OPEN-ITEMS.md` #33).

**fix(sandbox): the nightly reset left the CRM unable to write attachments —
and the editor hid the error.** Doug: *"The upload graphic function does not
seem to work."*

**The cause was on the crm-test droplet, not in the app.** The reset script
restores the golden `data/upload` archive every night and then `chown`s it to
`1000:1000` — the host user — while the EspoCRM container runs as `www-data`
(uid 33). Read access survived (every existing attachment still served), write
access did not: since the reset went live on 2026-08-22, **every** attachment
create on crm-test has failed with *"Permission denied for
data/upload/<id>"* (`POST /Attachment` → 500, surfaced by the app as 502). The
event graphic is only where it was noticed; mentor photos, inline images and
document uploads on the sandbox were equally broken. Production has no reset
and is unaffected. `scripts/sandbox/reset_crm_sandbox.py` now takes the owner
from the parent data directory (`upload_owner`), never a hard-coded id; the
deployed copy and a one-off `chown` of the live folder are owed on the droplet
(`OPEN-ITEMS.md` #32).

**The editor now shows a message raised while it is open.** The page banner
sits *behind* the modal overlay, so "Graphic saved." and the CRM's error alike
went unseen — which is what made a 500 read as "nothing happened". While the
modal is up, `notice()` writes into the modal's own message slot.

Tests: 3 new. Suite green.

## [0.231.0] — 2026-09-16

**feat(events): the Overview tab shows the whole record.** Doug's rule: the
view screen shows all the data about an event, so a person can check it
without opening the editor — and the website-facing content sits on the right.

**Facts on the left, content on the right.** The facts column is now driven by
the same field spec the editor is built from (`EVENT_FIELDS`, via `/fields`),
in the editor's own groups and order, so a field added to the spec appears on
the view screen without a second edit; the CRM's own Status and the app's
derived facts (public page, registration open, the date as the website shows
it) follow. The content column carries the **event graphic**, the **Summary**,
the **Full description** and the **Syllabus** — the last two rendered as HTML
the way the public page renders them, through the shared CBMRichText sanitizer,
because staff-authored is not the same as trusted.

**Every slot renders even when empty.** The graphic figure is always there
(only its image hides; the figure says "—"), and an empty description or
syllabus shows a dash rather than nothing — a slot that vanishes reads as a
missing feature.

**The record read now carries `registrationUrl`** (added to `PUBLIC_SELECT`),
which the spec declared and the Zoom sync wrote but no read ever selected — so
the Zoom registration link is on the record for the first time. A guard test
asserts every spec field is selected.

Two columns that both grow with the window, no width cap; they stack below
1000px. Verified in a fetch-stubbed browser harness at 3137px: 21 facts in
seven groups, the graphic proxied through the staff route, a `<script>` and an
`onerror` in the description stripped, and the empty record showing dashes in
every slot. Not yet run against a live CRM.

Tests: 8 new (`tests/test_events_overview_ui.py`).

## [0.230.1] — 2026-09-14

**fix(events): the topic comes before the search, and clearing the search
restores the list.** Both from Doug after using the filter for real.

**The topic selector now sits above the search box**, because the search runs
*inside* the chosen topic and reading order is the only thing telling a visitor
which narrows which. The placeholder says so too: with a topic chosen it reads
*"Search within Technology & Digital…"*. Without that, an empty result while a
topic is set looks like the search is broken rather than scoped.

**Clearing the box reloads on its own.** The native clear control in a search
field is an "x" that looks like it undoes the search, so leaving the old results
up until *Search* is pressed again reads as broken. It listens on `input` rather
than the `search` event, because Firefox does not raise that one, and fires only
when the box **becomes** empty — so it is not a search-as-you-type, and an empty
box being tapped costs nothing.

Driven in a browser against seven recordings across four topics: seven, then two
for a search, then seven again on clearing with no button pressed; choosing a
topic gave its two, and searching within it gave one.

Tests: 4 new. Suite 2,044 green.

## [0.230.0] — 2026-09-14

**feat(events): the recorded library can be filtered by topic.** Doug's request:
a dropdown on the public programme page that narrows the recorded webinars to
one subject. It sits under the existing search box, in the panel's own styling,
and filters the moment it is changed — a dropdown that needs a second button
pressed reads as broken.

**It only ever offers topics that have a recording.** The list is derived from
the library rather than from the CRM's ten curated options, because a filter
offering an empty subject is a dead end: the visitor picks it and the panel
empties. It is also computed from the **whole** library rather than from the
current results, so the options do not shift under the reader as they search.
Below two topics the control hides itself, since a dropdown with one choice is
furniture.

**Search and topic compose**, both server-side (EV-04), so the browser never
receives the archive to sift. An unknown topic returns nothing rather than
everything — failing open there would quietly show the whole library under a
label claiming otherwise.

**One read serves all three answers.** `list_recordings` already fetched every
published event and filtered in Python, so it split into
`published_recordings` (the read) plus two **pure** functions,
`filter_recordings` and `recording_topics`. The endpoint calls the read once and
derives the results, the topic list and the count from it — no extra query for
the dropdown. Both pure functions are testable with no CRM at all.

**Ordering follows the CRM, not the alphabet**, via a new `TOPIC_ORDER` in
`events/config.py`, so the public filter reads the way the dropdown in Event
Administration does. A stored value that has drifted out of the enum still
appears rather than vanishing — the CRM stays the source of truth and this is
only an ordering.

The renderer and the website's own stylesheet are untouched: the control is host
markup, like the search box beside it.

Tests: 8 new. Suite 2,040 green. Driven in a browser against a seven-recording
library across four topics: choosing one narrowed the list to exactly its two.

## [0.229.1] — 2026-09-14

**fix(events): publishing an imported recording no longer fails, and a rejected
field says which one.** Found by Doug on the first real production review:
ticking *Publish to website* and saving returned a failed request every time,
while setting the topic as well saved fine.

**Publishing was never the problem.** The editor posts **every** field rather
than only the changed ones, so an event with no topic sends `topic: ""`.
EspoCRM's `topic` enum has no empty option, and it answers
`400 Field validation failure; field: topic`. Choosing a topic replaced the
empty string with a real option, which is why the second save worked and why
the cause looked like the publish flag. Every one of the ten imported
recordings would have hit it, since the import deliberately sets no topic.

An unset enum is now sent as `null`, which is what EspoCRM means by "no value":
accepted for an optional enum, correctly refused for a required one. The list of
enum fields is derived from the same field spec that drives the form, so a new
one cannot be forgotten.

**And the error was unactionable.** The router mapped every non-403 CRM failure
to a 502 — "the CRM could not complete this request" — so a rejected *field*
read as an outage. `core.espo.validation_failure` now parses a 400 and names the
field, and the events router returns a 400 with it. The user is told which value
to fix instead of being told the system is down.

The server-side read confirmed the diagnosis before any code changed: no event
in production was published without a topic, so the timed-out save had written
nothing. The logs then named the cause exactly.

Tests: 4 new. Suite 2,032 green.

## [0.229.0] — 2026-09-13

**fix(events): registering for a second session on one day no longer loses it.**
The last blocker on the redirect (`OPEN-ITEMS.md` 19f), and a live defect since
event registration first rode the shared pipeline.

**What was happening.** A guard holds a second submission of the same form from
the same email inside `DUPLICATE_HOLD_SECONDS` (24h) and captures it as
`held_duplicate` for staff review, without delivering it. That guard exists for
two real production incidents where a client re-filled the intake form minutes
later, each producing a second `CClientProfile` that — because `linkedCompany`
is a hasOne — silently stripped the company and contact off the first. It is
right there, and event registration inherited it as collateral. So a person
signing up for two **different** webinars on one day had the second captured and
never delivered: no registration, no Zoom push, and a normal thank-you on screen.
Nobody was told, at either end.

**The fix.** `FormSpec` gains an optional `duplicate_scope_key` — ONE more
payload key that joins the match. Event registration sets it to `event_slug`, so
the match is form + email + event. A repeat for the **same** event still holds,
which is the case the guard is actually for. Every other form is untouched and
matches on form + email exactly as before.

Two details worth keeping:

- **No value for the key means no hold**, rather than falling back to the broad
  match. The fallback would *be* the defect, quietly, on any submission whose
  payload lacked the key.
- The hold's log line now names what it matched on, so "why was this held?" is
  answerable from the logs rather than by reading this entry.

**Tested against real SQL, not a fake.** The clause is a JSONB comparison, so a
fake store proves nothing about it. `docker compose up -d db` and
`TEST_DATABASE_URL=…` turn on the 21 Postgres tests that are otherwise skipped;
four new ones cover two events delivering, the same event still holding, an
unscoped form unchanged, and a scoped form with no value holding nothing. Two
more drive the **real public endpoint** to prove the event survives the URL, the
pre-flight check and the schema before it reaches the guard.

Suite 2,053 green with the database attached, and **nothing skipped** — worth
doing that way whenever the store changes.

**One caveat if you do.** `tests/test_settings_store_pg.py::test_override_round_
trip_and_history` fails when a developer's own `.env` is present: it asserts the
override history is exactly two entries, and the environment file changes what
the surrounding tests write. **Reproduced on v0.228.1 with the same `.env`**, so
it predates this change and is not caused by it — the same class of problem as
the playlist test repaired in v0.225.1, where a test read the machine it happened
to be running on. Worth fixing on its own; it is invisible in normal runs because
these tests are skipped without `TEST_DATABASE_URL`.

## [0.228.2] — 2026-09-13

> **Never stamped as its own version.** Two sessions were numbering in
> parallel on 2026-09-13: `pyproject.toml` had already moved to 0.229.0 when
> this landed, so this change shipped **inside 0.229.0** and no deployment
> ever reported 0.228.2. The entry is kept under its own heading because the
> work is separate; the number is not a release. (0.228.1 *was* real — the
> Lakeside chapter app reported it.)

**fix(chapters): a policy change does not move an app to the branch tip, and
the script now says so.** Found putting `lakeside-intake` on Latest Stable: the
spec update triggered a deployment that rebuilt **the commit it was already
running** (v0.226.0) rather than the `release` tip pushed ten minutes earlier,
so the app came up reporting no release at all — the variable gone and the old
image carrying no stamp file. A manual `create-deployment` fetched the tip and
it reported `0.228.1 / v0.228.1` with nothing set, which is the mechanism
proven end to end on a real chapter deployment.

`scripts/set_updates_policy.py` gains `--deploy`, and without it prints the
exact command and the reason. Ordinary Sundays are unaffected: the push to
`release` is the trigger, and a push does re-resolve the branch — this bites
only on the transition *into* Latest Stable.

## [0.228.1] — 2026-09-13

**fix(chapters): an empty `RELEASE_TAG` is an absence, not an override.** Found
by verifying v0.228.0 on the dev app minutes after cutting it: version 0.228.0,
`releaseTag` **null**, with the correct value sitting unread in
`release-tag.txt`.

The Dockerfile carries `ARG RELEASE_TAG=""` and `ENV RELEASE_TAG=$RELEASE_TAG`,
so **every** image has the variable set and empty whether or not anyone passed
one — and pydantic reads an empty environment value as a value, which beat the
stamp everywhere. The whole mechanism was inert in a container while passing
every test on a laptop, where the variable simply does not exist. `Settings`
now falls back to the stamp when the variable is empty; a real tag still
overrides. Regression test added for all three cases: absent, empty, set.

## [0.228.0] — 2026-09-13

**feat(chapters): upgrading a chapter is one operation.** Doug's judgement on
the nine-step Lakeside upgrade put in front of him this week: *"This is way too
difficult."* Ruled the same day — make the weekly cut cheap enough that it
actually happens weekly, and leave the console button to CRMBuilder, where it
is already ruled to live (proposal 8).

- **The release tag travels in the source, not in every deployment's spec.**
  `scripts/cut_release.sh` writes it into **`release-tag.txt`** in the very
  commit the tag names, and the image carries it (`COPY . .`). Promoting a
  deployment is therefore *build this commit*, one operation, where it used to
  be *set `RELEASE_TAG`, then trigger a build* — and a half-done promotion made
  `/healthz` report the previous promotion as if it were the new one.
- **The stamp counts only when it names this build's version**
  (`core.version.release_stamp`). The cut writes `v<version>` at the commit
  where `pyproject.toml` declares that version, so the two agree there and
  nowhere else: the next commit bumps the version and the stamp stops applying.
  That is what keeps the soak copy, which tracks `main`, reporting **no**
  release rather than the last one it went past. `RELEASE_TAG` in the
  environment still overrides the file, so the Dockerfile ARG and any
  hand-pinned deployment keep working; no deployment should need it.
- **`scripts/set_updates_policy.py`** (new) sets one deployment's Updates
  policy — `development` (main, auto), `latest-stable` (release, auto, the
  chapter default), `on-demand` (release, manual) — across **all three**
  components at once, because setting one and not the others half-updates the
  app and nothing on the platform says so. It drops the now-redundant
  `RELEASE_TAG` (`--keep-release-tag` retains it), reads the result back, and
  `--status` is the per-app policy-vs-spec detector Phase 5 asked for. Dry run
  by default; it edits the **live** spec via `doctl`, never an overlay file, so
  `EV[…]` secrets round-trip untouched.
- **`scripts/promote.py` waits for the new container before judging.**
  DigitalOcean reports ACTIVE a few seconds before the public address serves the
  new revision, so the single health read after the wait loop saw the old
  container and the script declared a false failure on the 2026-09-13
  `lakeside-intake` promotion to v0.226.0 — which had in fact landed, verified
  five minutes later. It now polls `/healthz` for up to two minutes for the tag.
- **`scripts/align_crmtest_roles.py`** (new) brought crm-test's roles to the
  standard: the **seven cells** the 2026-08-31 comparison ruled and nobody
  applied. Not new rulings — production was named the standard then, with the
  application role's wider `delete` grants the one sanctioned staging
  deviation. Four of the seven *reduce* what crm-test grants, deliberately: a
  sandbox more permissive than production is what let the Client Assignment
  Role reach production unable to assign a mentor (v0.221.1). Applied and
  verified 2026-09-13 — 194 cells now agree, 16 are the sanctioned deviation,
  and the only remaining difference is the Client Assignment Role's `User`
  grant, which is production's to receive. `role` is a KEEP table in the
  sandbox reset, so it survives the nightly restore with no re-baseline.
  crm-test-only by a hard refusal on the instance name.
- **Owed, in this order**: push, cut the tag (the cut now writes the stamp), push
  the tag and `release`, then put Lakeside on `latest-stable`. The order matters
  — dropping the variable before a stamped commit exists on `release` would make
  Lakeside report null until the next cut. Cleveland's three apps are untouched
  and keep their overlay variable; they track `main`, so what they should report
  is Doug's call (`OPEN-ITEMS.md`).

## [0.227.0] — 2026-09-13

**feat(events): registering now asks for consent, and records what was actually
agreed.** Doug's ruling, 2026-09-13, option A: an active tick, not better small
print. This was the last blocker on the redirect that was a decision rather than
work (`OPEN-ITEMS.md` 19d).

**What was wrong.** A registration creates a Contact carrying three separate
agreements — terms of use, privacy policy, code of conduct. The only sentence a
visitor saw promised *emails about our webinars* and named none of them. Ticking
three boxes on the strength of that would have recorded acceptances nobody was
shown, so both public doors sent **false** and a registration recorded **no
consent at all**. Harmless while nothing pointed at the page; not harmless the
moment the site redirects.

**Both doors now ask, and neither will register without it.** The calendar's
sign-up dialog and the event page's own form each carry a tick naming all three
documents with a link to each, and each refuses on click with a readable message
rather than sitting there disabled. They had to move together: one door
recording consent and the other not would be worse than neither doing so.

**The links come from the host page, not the renderer.**
`wp-plugin/cbm-events/assets/cbm-events.js` is served with **no** template
substitution (it rides a plain `StaticFiles` mount so the preview exercises the
exact shipping file), so it cannot carry `{{policyTerms}}` itself. The page
hands them over as `CBMEvents.config.policies`, filled from the four existing
`POLICY_*_URL` settings, so a chapter points at its own documents with no code
change. With none configured the three are still **named**, so the sentence
never claims less than the record does.

**This is the first deliberate departure of `cbm-events.css` from the website's
own.** The rule was to keep it verbatim because the plugin would inject markup
into the live page; that page is now being retired behind a redirect and this
stylesheet dresses ours. The three new classes are in the class contract
(`HOST_CLASSES`/`RENDERER_CLASSES`) so the guard still holds, and the departure
is commented where it sits.

Tests: 4 new. Suite 2,019 green. Verified in a browser on both doors: the event
page's markup carries all three links to the live documents, and the dialog
opens with the tick and its label.

## [0.226.0] — 2026-09-13

**feat(events): the grid opens on the work, and an event without a picture can
have one.** Both came out of the first real import.

**"Needs review" on the event list.** Doug ran the import, then asked where the
ten events had gone. They were there; the grid was hiding them. It opens on a
filter called *Published to the website*, which exists for a good reason — that
entity doubles as the organisation's internal calendar, so opening on everything
shows ninety team meetings instead of the workshop programme. But the import
creates events **unpublished on purpose**, so a person checks the date before
anything reaches the public page. The tool where that review happens therefore
hid, by default, exactly the records needing it, and an import looked like it
had done nothing.

A new scope leads the dropdown, and the grid **switches to it automatically when
there is anything in it** — once, and never again after the user picks a view
for themselves, so a reload cannot yank them out of the one they chose. The
option carries its own count.

*Needs review* is `unpublished AND has a recording link`. The precision is what
makes the automatic switch safe rather than annoying: that is exactly what the
import creates and nothing else in this CRM looks like it — an internal team
meeting has no recording link. Verified against the live sandbox mid-review: 16
events, 8 published, and the rule selected precisely the 8 still waiting.

**A default event graphic** (`EVENTS_DEFAULT_GRAPHIC_URL`, empty by default). It
is the **last** fallback, after the event's own uploaded graphic and after a
recording's video thumbnail — a recorded webinar's own still frame says more
about it than a house card, so the default only fills a hole neither of the
other two could. What it actually fixes is quieter than the name suggests: an
event with no graphic had an **empty `og:image`**, so sharing its page produced
a card with no picture at all, and that is every upcoming event until someone
uploads one. Empty keeps today's behaviour exactly.

Tests: 11 new. Suite 2,015 green.

## [0.225.1] — 2026-09-13

**fix(events): the import stops calling a cross-playlist duplicate "already in
the CRM".** Found on the first real dry run, against the five live playlists:
13 items, *"3 already in the CRM"* — against a CRM holding **zero** events with
a recording link. The three were recordings that appear in more than one topic
playlist.

The old single count was near enough true while one playlist was read, because
the only way to meet a video twice was a playlist listing it twice. v0.225.0
made the second case ordinary and the label then actively misled: it told an
operator that three videos were already imported into a CRM that had none of
them. A count that is wrong in a way the reader cannot check is worse than no
count. `plan_import` now returns the two separately and the run prints three
lines — listed in more than one playlist, already in the CRM, to import.

Nothing about which events get created changed; 10 was right before and is right
now.

**A test was reading the developer's own `.env`.** `test_no_playlist_configured_
reads_as_none` asserted on `Settings()`, which pydantic-settings fills from
`.env` — so it passed until the day real playlist ids were configured locally,
which is the worst possible moment for a test to start lying. It now names the
field explicitly.

Tests: 3 new, 1 repaired. Suite 2,008 green.

## [0.225.0] — 2026-09-13

**feat(events): the recorded-library import reads every playlist, because there
are five.** Doug, 2026-09-13: the recordings are not one library but five topic
playlists — *Startup*, *New Product Development*, *AI and Tech*, *Business
Planning and Strategy*, *Nonprofit*. The website's page shows them mixed
together, so all five have to be imported. `YOUTUBE_PLAYLIST_ID` now takes one
id **or several separated by commas**; a single id behaves exactly as before.

**Planned once over the combined list, not once per playlist.** That is the
whole point rather than a detail: a recording that sits in two topic playlists —
an AI webinar aimed at nonprofits — would be created **twice under two slugs**
by two separate runs. `plan_import` already deduplicated on the video id within
a list, so feeding it the concatenation gets cross-playlist dedup for free and
the pure function is untouched. A duplicated id in the setting is collapsed on
read, so a configuration slip cannot hide behind that dedup either. One
unreadable playlist is reported and skipped rather than losing the other four.

**The playlist does NOT set the event's topic, deliberately.** It is tempting —
the names look like categories and it would halve the post-import review. But
they are a different taxonomy from the CRM's ten curated `topic` values (read
live from crm-test): *AI and Tech* → Technology & Digital and *Nonprofit* →
Industry-Specific map cleanly, *Startup* and *Business Planning and Strategy*
would both collapse onto Business Fundamentals, and *New Product Development*
has no home at all. A wrong category on a public page is worse than an empty
one, and a video in two playlists would take whichever was read first. The topic
stays part of the same human review the date already needs.

Tests: 6 new. Suite 2,006 green.

## [0.224.0] — 2026-09-12

**fix(setup): every setting really is on the Settings page now, and a guard
keeps it that way.** Doug asked whether Events should get its own section there.
Looking properly turned up something worse than a missing section: **nine
settings were not registered at all**, so they fell into the catch-all group
behind "show all", where rows are **read-only**. Forgetting one does not fail —
it quietly turns that setting back into an overlay edit plus `doctl`, which is
the exact friction the page exists to remove (Doug's ruling, 2026-08-28).

Six of the nine were mine, shipped in v0.222.0 and v0.223.0: the organisation's
website, the site menu, the three hero lines and the programme contact address —
between them the **entire visible wording of the new public page**. The other
three: `events_reminders`, the feature flag for the only time-driven follow-up,
and the sandbox wipe's hour and timezone. All nine are registered now, each in
the group that matches what a reader needs to know about it — the page's wording
under Presentation, the worker cadences with the other worker cadences, the wipe
schedule beside the switch that arms it.

**Three guards** so there is no tenth: every settings field must be registered,
no key twice, and no spec for a key that is not a setting.

**No Events group, by ruling.** The page groups by KIND — Features,
Integrations, Team gates, Presentation, Restart required — and every feature is
spread across it the same way, analytics and Drive and Gmail included. A single
feature-shaped group would be the first of its kind, leaving events either the
odd one out or the start of a second organising scheme. Doug chose the existing
**feature-readiness panel** as the per-feature view instead, and it gains what
Events was missing:

- **Recorded webinar library** — names `YOUTUBE_API_KEY` and
  `YOUTUBE_PLAYLIST_ID` and says plainly that the library renders **empty** until
  `scripts/import_youtube_events.py` has been run, which is the live blocker
  behind the redirect (`OPEN-ITEMS.md` 19i). It also records that those two are
  needed only by that import, never by the page.
- **Event reminder emails** — the worker flag, and the `EventReminder` template
  every send refuses by name without.
- The public-API entry is renamed **Public programme pages**, because since
  v0.222.0 that flag serves the visitor-facing pages at `/webinars/` and not
  just a read API. It is the switch the marketing site's redirect lands on.

Two further guards check that no readiness entry names a flag or a required
setting that does not exist — either would read as a permanent, unfixable gap.

**`APP_ENCRYPTION_KEY` added to both deployment overlays** (gitignored; not in
this commit). Without a cipher the settings store **refuses** to write a secret
rather than storing it in plain text, so `YOUTUBE_API_KEY` and
`ZOOM_CLIENT_SECRET` were rows on the page that could never be saved on either
environment. A distinct Fernet key per deployment, and the **same key on the web
service and the delivery-worker** within each — they share one `app_setting`
table, and a worker without the cipher decrypts a stored secret to an **empty
string** and logs a warning, which would have left the Zoom secret it needs for
the attendance pull silently blank. `migrate` is deliberately left without one;
it runs `alembic upgrade head` and reads no setting. This closes the half of
`OPEN-ITEMS.md` #20 that was blocked on crm-test having no key. **Both overlays
still need applying with `doctl`.**

Tests: 6 new. Suite 2,000 green.

## [0.223.0] — 2026-09-12

**feat(events): the public programme page opens the way the page it replaces
does.** Found by putting the two side by side, which is the pass
`OPEN-ITEMS.md` 19e exists for. Four differences, three of them fixed here.

- **The hero and the gold band came across.** The marketing page opens with a
  navy hero — the organisation's name, *Free Education for Every Stage of Your
  Business*, *Launch • Grow • Thrive* — over a gold strapline band. That is
  content on the page that now redirects away, exactly like the presenting
  invitation, and it was missed for the same reason: nobody had looked at the
  two together. Three settings carry it — `EVENTS_HERO_TAGLINE`,
  `EVENTS_HERO_PILLARS`, `EVENTS_HERO_BAND` — each defaulting to Cleveland's
  live wording and each **emptiable**, so a chapter with nothing to say there
  gets a clean page rather than a placeholder. The heading itself is not a
  setting: it is `{{org}} Webinars`, substituted like every other page's.
- **The organisation's menu came across**, server-side, in
  `ORGANIZATION_SITE_NAV` — `Label|path` pairs, a leading `/` resolved against
  `ORGANIZATION_WEBSITE_URL`, so a chapter whose site has the same shape changes
  **one** setting rather than seven. Built in the page rather than fetched, for
  the reason the organisation's name is: a menu that appears a moment after the
  page is worse than none, and this is the visitor's only way on to the rest of
  the site. The site's own Webinars entry is marked `aria-current`, since after
  the redirect it leads back here — matched on the last path segment, so a
  chapter that renames the page gets no highlight rather than a wrong one.
- **The panel wording is the site's again.** "Calendar of Upcoming Webinars" and
  "Find a Recorded Webinar", not the "Upcoming Sessions" and "Recorded Library"
  I invented; the site's line above the search box explaining that results link
  directly to the recording; and its **Most Recent** label, shown only for the
  default list, because search results are not that. The per-panel counts I had
  added are gone — the site has none.

**The fourth difference is a blocker and is NOT fixed: the recorded library
would go from full to empty.** The live page's library is drawn straight from
the YouTube playlist by the Apps Script. Ours is drawn from `CEvent` rows
carrying a `recordingUrl`, and crm-test has **six events and zero recordings**.
Redirecting today would replace a populated section of the page with
"No recordings matched". `scripts/import_youtube_events.py` is exactly the fix
and has never been run: it needs `YOUTUBE_API_KEY` and `YOUTUBE_PLAYLIST_ID`,
**neither of which is configured in `.env` or in either overlay**, and the
playlist identifier is not recoverable from the live page's source. Both are
Doug's to supply. Tracked as `OPEN-ITEMS.md` 19i.

Tests: 8 new, covering the hero, each line being emptiable, the menu rendering
server-side, the menu following the configured website, the menu being turnable
off, a menu label being escaped, the event page carrying it too, and the panel
wording. Suite 1,994 green.

## [0.222.0] — 2026-09-11

**feat(events): the workshops-and-webinars programme is a page this app serves,
at `/webinars/`.** Doug, 2026-09-11: *"Maybe we do not run it in an iframe, and
just launch it directly."* That replaces Phase 4 of the events plan — the
WordPress plugin, its server-side proxy, its thumbnail proxy and its rewrite
rules are all struck. The marketing site's `/webinars/` redirects here instead,
and the "Interested in Presenting or Hosting?" invitation moves onto this page,
because the page it lived on now redirects away.

**Why this is less work AND a better result, not a trade.** Three things the
plugin route had to solve stop existing:

- **The registration modal.** Inside an inline frame a modal positions itself
  against the frame's own viewport, so on a tall frame it opens below what the
  visitor is looking at — and that modal is the click that creates every
  Contact. On an ordinary page it simply works.
- **The site's image policy.** The live page sends
  `content-security-policy: img-src 'self' data: https://drive.google.com
  https://*.googleusercontent.com`. A plugin drawing our event graphics and
  YouTube thumbnails into that page would have had every one of them blocked
  unless proxied through WordPress. Our own document carries no such policy.
- **Per-event sharing.** `clevelandbusinessmentors.org/webinars/<slug>` returns
  **404 today** — there are no per-event pages to lose. These are new, and
  because we render them we own the `<head>`, so a shared link carries that
  event's own title, description and image.

What is given up, honestly: a shared webinar's social card is served from the
app's domain rather than the marketing domain, and if this app is unreachable
the visitor gets our error page where a WordPress proxy would have served a
cached copy. The page sets a 60-second public `Cache-Control`, so a reload
during a brief blip is answered by the visitor's own browser.

**What shipped**

- **`events/pages.py`** — two server-rendered routes, registered only when
  `EVENTS_PUBLIC_API` is on. `/webinars/` is the programme; `/webinars/{slug}`
  is one event. They are routes rather than static files for two reasons that
  a static file cannot cover: a social crawler runs no JavaScript, so the
  per-event `<head>` has to be filled before the bytes leave; and an
  unpublished event must **404**, because `CEvent` doubles as the internal
  calendar and a page that merely rendered empty would still confirm the record
  exists. Branding tokens render first, this page's values second, every value
  HTML-escaped — so CRM-authored content is never rescanned for a token.
- **`events/public_frontend/`** — the two page templates, one stylesheet and
  two scripts. The body is driven by the **same** renderer the staff preview
  drives (`/events-plugin/cbm-events.js`) wearing the **same** site stylesheet,
  so the preview and the live page stay one code path rather than two that have
  to be kept in step.
- **The per-event page** carries the event graphic, the wysiwyg overview and
  syllabus (scripts, embeds and inline handlers stripped — staff-authored is
  not the same as trusted), the facts rail, and its own registration form.
  Sign-up from the calendar stays a modal, per Doug's 2026-08-16 ruling.
- **`ORGANIZATION_WEBSITE_URL`** (new, defaults to Cleveland's site, like
  `DOCS_SITE_URL` already did) — every public page links back to it, so a
  visitor who arrived from the site's menu is never stranded.
  **`EVENTS_CONTACT_EMAIL`** (new, empty falls back to `OPS_MAILBOX`) — the
  address the presenting invitation writes to; with neither set the invitation
  still reads and simply carries no address rather than a broken `mailto:`.
- **The portal's bottom section is now "Public pages"** and leads with
  Workshops and Webinars, beside the five intake forms. It is a public address
  staff get asked for, which is the same reason the forms are listed there.

**`EVENTS_PUBLIC_BASE_URL` now defaults to empty, and empty means this app.**
It used to default to the marketing site's `/webinars`, from when a plugin was
going to own those addresses. That address 404s, so every `url` in the public
payload — the one a shared link uses — pointed at nothing. Empty now derives
`APP_BASE_URL` + `/webinars`; with even that unset the `url` is blank, and the
renderer already draws a blank-url title as plain text. An empty link is
recoverable. One pointing at a 404 is not.

**Three defects the tests did not catch, and a browser did.** All three were
found by opening the page, which is the whole argument for doing it:

1. **The recorded library rendered unstyled.** The site's stylesheet has two
   separate wrapper scopes — `.cbm-wb` for the calendar, `.cbm-yt` for the
   library — each carrying its own CSS variables, and every rule is written as
   `.cbm-wb .panel …` / `.cbm-yt .panel …`. The first cut gave both panels
   `class="cbm-wb panel"`, so the library's 42 rules never matched and the
   calendar's panel box lost its own. **`cbm-wb` and `cbm-yt` are now in the
   class contract** (`HOST_CLASSES` in `tests/test_events_graphic.py`), which
   they never were — this is the same silent-unstyling class of bug as the
   `video-info__*` drift of 2026-08-16.
2. **The organisation logo rendered as a broken image.** It ships `hidden`
   until a URL is configured, and `.pub__logo { display: block }` beat the
   `hidden` **attribute** — the same trap that has produced a page-covering
   invisible overlay in this repo before. `public.css` now opens with
   `[hidden] { display: none !important; }`.
3. **The event date read "September 2026 26".** The payload's `month` is the
   full "September 2026" and `day` the bare "26", because the calendar renders
   them as a two-line chip; joined in payload order they come out backwards.

**A guard test was fixed on the way.** `test_preview_css_does_not_restyle_the_
contract_classes` matched a class name inside a **comment**, so the file
documenting "nothing here may style `.cbm-wb`" failed the rule it was stating.
Both CSS guards now strip comments before looking.

Tests: 24 new (`tests/test_events_pages.py`), covering the mount gates, the
publish gate, server-side social tags, escaping of CRM content into the head,
the wrapper structure, the branding substitution, and the three `url` cases.
Full suite green.

**Still owed before the redirect goes live:** the consent wording
(`OPEN-ITEMS.md` 19d) — the modal's line promises emails about our sessions
while `consent: true` would also stamp terms-of-use, privacy-policy and
code-of-conduct acceptance, so both doors send **false** today and record no
opt-in at all; and the near-duplicate hold scoped per event (19f), which today
holds a person's *second* session of the day for staff review.

## [0.221.1] — 2026-09-07

**fix(crm): the Client Assignment Role can assign a mentor on its own** — a
role defect found by the Lakeside rehearsal instance, not an app change. A
Client Administration Team member with no other team seat pressed Assign and
the CRM refused the first write:
`403 No foreign record access for link operation (CEngagement:assignedUsers)`
(`cannotRelateForbidden`, foreign entity `User`, action `read`). Stamping
`assignedUsers` is a link write, and EspoCRM's link check — read from source on
both droplets, identical in 9.3.4 and 10.0.6 — requires the acting user to
*read* every User being linked. The role granted nothing on `User`. Cleveland
never saw it because every Client Administration Team member on crm-test is an
admin or also sits on the Mentor Team / Mentor Administration Team, whose roles
carry User read.

- **Doug's ruling (2026-09-07):** the role becomes self-sufficient —
  `User: read all, edit own`, the shape production's `ClientMentorIntakeRole`
  already has — over the narrower `read: team` that would have kept the
  accidental Mentor-Team coupling.
- **`scripts/migrate_client_assignment_role.py`** applies it: idempotent,
  merge-only (never lowers a level), dry-run by default, admin login from the
  environment, reads the role back and rebuilds. One script, three targets.
- **Lakeside and crm-test: applied and proven.** On each, a throwaway
  single-team user read the mentor's User as 403 before and 200 after, then was
  deleted. Doug confirmed Assign working live as `lakeside.clientadmin`.
  **Production is owed** (`OPEN-ITEMS.md` #28), Sunday slot, same script from
  inside the container.
- **`crm.config` recreated on crm-test** without an admin login, from inside
  the container (EspoCRM's own `Application` bootstrap under
  `docker exec -u www-data`, password minted on the droplet and piped into
  `.env`, never printed), and the sandbox re-baselined the same evening so it
  survives the nightly reset.
- **The roles standard's crm-test capture has drifted** — a fresh database
  read is saved as `prds/chapter-network/roles-standard/crmtest-capture-2026-09-07/`;
  the ruling on ~60 changed cells is Doug's (`OPEN-ITEMS.md` #28).
- Settles the `espo-crm-changes` capability map's open row: roles are readable
  and writable through the API as an administrator; the hand-edit limit was the
  credential.

## [0.221.0] — 2026-09-01

**feat(mentors): employment status surfaced on both mentor detail screens**
(Doug's request, 2026-09-01, after the v0.220.0 popup went live: the volunteer
form's "are you currently employed" answer — `Contact.cEmploymentStatus` —
had no staff-facing surface).

- **Client Administration's mentor detail popup**: the Contact panel gains an
  "Employment status" row (between Phone and Address), read best-effort from
  the linked Contact like the rest of the panel.
- **Mentor Administration, Status tab**: `cEmploymentStatus` joins
  `EDITABLE_FIELDS` as an editable enum sharing a row with Mentor start date
  (`row: "startrow"`). It routes to the linked **Contact** on save (the
  existing `CONTACT_NAMES` path — a mentor with no Contact still fails fast
  with the readable 400), its options come **live from Contact metadata**
  (`field_options` now reads both entities; a static list is exactly what
  drifted and 400'd a prod save once before), and it is drift-sanitized like
  the profile enums — `_sanitize_enum_changes` now covers the Contact payload
  too, so one stale value warns instead of failing the save.
- No frontend changes needed in Mentor Administration — the form renders from
  the field spec and `fieldOptions` by name.
- Tests: +2 new, 4 extended (spec layout/row, Contact-metadata options,
  route-and-sanitize, popup panel row).

## [0.220.0] — 2026-09-01

**feat(assignments): a mentor's name in the Available Mentors list opens a
read-only detail popup of ALL their field values — with Assign in its footer.**
Plan and rulings: `prds/mentor-detail-popup-plan.md` (Doug, 2026-09-01: include
the button "to save time for the user if the mentor is the right fit").

- **The popup** stacks above the roster modal in the engagement-popup shape
  (90% of the window, resizable, pinned title/footer): a header strip with the
  row's own app-computed counts (Active/Max/Available/30d/Last assigned), then
  the CRM's own `CMentorProfile` detail-layout panels with live labels and
  type-aware rendering, a best-effort **Contact** panel from the linked
  Contact, and a final **"Other fields"** panel sweeping every stored scalar
  the layout omits — so "all fields" is literal, not "whatever the CRM admin
  placed". Empty values render "—" rather than vanishing.
- **`GET /assignments/api/mentors/{id}/detail`** behind the Client
  Administration gate, reading as the signed-in user so their field ACL
  applies (an ACL-stripped field is simply absent). **View-only by ruling** —
  every `editable` flag is forced off; editing stays in Mentor Administration.
- **Assign from the popup**: the Assign/Reassign picker card gained **"Browse
  the full mentor list…"**, which opens the roster scoped to that engagement;
  the popup's footer button then runs the existing confirm →
  `performAssign`/`performReassign` paths (stale-write guard, quick-compose,
  grid refresh all unchanged). Opened unscoped from the toolbar, the button
  stays visible and explains itself on click (buttons never disabled).
- **Reuse, not a fourth mentor view**: `directory/frontend/detail-render.js`
  moved to **`frontend/shared/detail-render.js`** (same `CBMDirRender` global;
  the three directory pages now load the shared path, and `panelsInto` grew an
  opt-in `showEmpty`), and `directory.service.detail` grew opt-in
  `include_unplaced` — the directory pop-up itself is byte-for-byte unchanged
  by default.
- **No feature flag** (additive read-only UI, the v0.209/v0.210 precedent) —
  rollback is a revert. Tests: +8 (read-only enforcement, panel order, Contact
  degradation, endpoint gate, unplaced sweep, shared-renderer paths). **Owed:**
  the live pass as a real Client Administration non-admin — no test issues a
  real list/layout request (`OPEN-ITEMS.md` #31).

## [0.219.0] — 2026-08-31

**feat(signature): an organisation logo for email signatures — the safe way.**
Follow-on to v0.218.0's ruling that signatures refuse uploaded images (an
attachment lives behind the app's login, so every external recipient would see
a broken picture). The supported alternative is now built in:

- **`ORGANIZATION_LOGO_URL`** (new setting, default empty, on `/setup` under
  Presentation) — a publicly-hosted https image, typically the logo already on
  the org's website. Per-chapter, like `ORGANIZATION_NAME`. Read per request,
  so a `/setup` change applies with no restart.
- **The signature editor grew an "Insert logo" toolbar button**
  (`CBMRichText` `opts.logo`): one click inserts
  `<img src="<the URL>" alt="<org> logo" height="48">` — a height *attribute*,
  not a style, because mail clients strip styles. The button is always present
  (buttons are never hidden — the standing ruling): with the setting empty it
  explains that no logo is configured and where an admin sets it; a non-https
  value is refused with the same courtesy. `GET /mentorprofile/api/signature`
  now carries `logoUrl`/`logoAlt`; the editor builds after that response.
- The blocked-image notice in the signature editor now points at the button.
- Save path verified: `sanitize_template_html` keeps an https `<img>`, and
  compose seeds the signature HTML as-is.
- Caveat for the docs: like every URL-based logo (including big companies'),
  some mail clients hide remote images until the reader clicks "show images".
  Verified by tests (1956 passed); the click-through is added to the
  `OPEN-ITEMS.md` #29 live pass.

## [0.218.0] — 2026-08-31

**feat(richtext): the editors grew up — more formatting, and images you can
actually insert.** Doug's report: "some of the text editors in the apps do not
allow users to select an image file."

- **Every CBMRichText toolbar** (all apps at once — one shared `BUTTONS` list
  in `frontend/shared/richtext.js`) gains font size, alignment, and
  indent/outdent.
- **An Insert-image button appears wherever the editor can actually store an
  image** — i.e. wherever the host page supplies the `uploadImage` hook. A
  picked file is inserted as a base64 data URI (Jodit's
  `insertImageAsBase64URI`) and immediately funnels through the SAME
  `handleEmbeddedImages` pipeline pasted images already use: uploaded as an
  EspoCRM Inline Attachment, base64 swapped for the attachment reference.
  One pipeline for pasted, dropped and picked images. No hook = no button,
  and pasting keeps stripping with a notice.
- **Session tools**: the session editor's notes fields had the pipeline
  already and now get the button. New: Details-tab wysiwyg fields (e.g.
  `CPartnerProfile.partnerNotes`, `CEngagement.engagementNotes`) take images
  too — `/inlineimages` accepts an `entity`, allowlisted like the details PUT
  and gated on live metadata saying the field is an editable wysiwyg. Details
  and Overview-notes saves now rewrite proxy image URLs back to the CRM-native
  stored form (they never carried images before, so this was latent).
- **Client Administration**: new `/inlineimages` + `/attachments/{id}`
  endpoints on `CEngagement`. The popup's two wysiwyg fields (Mentoring needs,
  Engagement notes) take images now. **The grid's Notes column
  (`description`) is feature-detected**: the CRM still holds it as plain
  `text`, so nothing changes until it is converted to wysiwyg —
  `cengagement-description-wysiwyg-crm-handoff.md`, crm-test first, prod at
  the Sunday slot — at which point the served edit spec, the Notes editor and
  the upload whitelist all upgrade with no deploy (`live_wysiwyg_fields`).
  Plain legacy notes up-convert (escape + `<br>`) when the rich editor opens,
  so line breaks survive. The modal sanitizer now allows `<img>`, but ONLY
  with the app's own attachment-proxy src.
- **My Mentor Profile**: images in the two INTERNAL bio fields
  (`mentorProfessionalBio`, `mentoringWhyInterested`) via its own
  `/inlineimages` + `/attachments/{id}`. **Deliberately refused**:
  `aboutMentor` (feeds the public website, whose visitors can't reach the
  app's proxy) and the email signature (recipients can't either) — each
  editor says why when an image is pasted. The directory's mentor page renders
  bio images through a new attachments proxy on its router.
- Tests: 297 across the four touched suites; upload validation, the live-type
  gate, the served-spec flip, and the aboutMentor/signature exclusion are all
  pinned. **Verified by tests only** — the live pass (including whether the
  staff/mentor roles hold Attachment create, which an admin test cannot
  prove) is `OPEN-ITEMS.md` #29.

## [0.217.0] — 2026-08-31

**feat(chapters): a chapter's own mail domain is a setting, not Cleveland's
constant.** Found on the Lakeside dress rehearsal the moment a second Google
Workspace came into view: two places still hardcoded `cbmentors.org`, and both
would have misbehaved silently on a chapter with its own domain.

- **`MENTOR_EMAIL_DOMAIN`** (new, default `cbmentors.org`, on `/setup` under
  Email) — the domain mentor logins and mailboxes are minted in
  (`firstname.lastname@<domain>`). `mentoradmin/service.py` read a module
  constant; it now reads the setting. `chapter-values.md` § D had listed this
  row as "derived today" — it was a constant.
- **`COMMS_INTERNAL_DOMAINS` now governs every "is this one of ours" check.**
  `comms/service.py` decided whether an address was a CBM member's with three
  literal `endswith("@cbmentors.org")` tests — while the setting that exists for
  exactly that question was consulted only by the sync scope. A new
  `_is_internal_address` helper reads the setting (case-insensitive, any of the
  listed domains); the three call sites use it.

No behaviour change for Cleveland: both defaults are the old literals, and
`tests/test_chapter_mail_domain.py` pins that alongside the chapter case. No
flag, same reasoning as Phase 0 — an unconfigured deployment is byte-identical.

## [0.216.4] — 2026-08-29

**fix(setup): a CRM address that answers but is not a CRM is now refused.**
The `OPEN-ITEMS.md` #20 live pass, check (2): setting **CRM address** to
`https://www.example.com` on crm-test was **accepted** — the deployment ran
against example.com for eleven seconds until the override was cleared by hand.
The log shows why: example.com answered the metadata call with **HTTP 404**,
and `setup/verify._crm_reachable` classed every exception other than a 401/403
as *"could not reach the CRM"* — the `unknown` outcome, which by design never
blocks a save. The post-apply check took the same branch, so it did not revert
either. Two halves of the verification, one misclassification.

Now only an `EspoTransportError` (DNS, connect, TLS, timeout) is `unknown`. Any
HTTP answer means the host was reached: 401/403 is a rejected key, anything
else is *"That address answered, but it is not a CRM this application can
use"* — `failed`, which refuses the save and reverts a post-apply failure. Two
tests pin it, one being the exact live case. Check (1) passed on the same run:
a wrong **CRM API key** was refused with the CRM's own `HTTP 401`.

## [0.216.3] — 2026-08-29

**fix(setup): switching *This Settings page* off now takes effect without a
restart.** Found while watching the confirm-or-revert countdown run for real on
crm-test (it fired correctly — set 15:47:47Z, reverted by the sweep at
15:57:53Z, History row and all). During those ten minutes the page never went
away: `setup_enabled` was read once at boot, where `create_app` mounts the
`/setup` router and frontend behind `setup_active`, and nothing checked it per
request. So the override stored, `/healthz` reported `page: false`, and every
admin kept using the page — the countdown was guarding a lockout that could
not happen before the next restart.

The API's admin gate (`setup/router._require_admin`) and the static `/setup`
mount now read `setup_active` live on every request and answer **404** when it
is off — the same answer an unmounted page gives, because a switched-off page
is absent, not forbidden. The override refresh mutates the one `Settings`
object in place, so the switch bites within `SETUP_REFRESH_SECONDS` (45 s) and
the revert brings the page straight back. A test flips the live setting after
boot and checks both the API and the page in both directions.

## [0.216.2] — 2026-08-29

**fix(setup): saving any override returned HTTP 500 — the history table was
missing a column the code writes.** Found on the very first live run of the
verified-settings path (the confirm-or-revert countdown test on crm-test, owed by
`OPEN-ITEMS.md` #20): switching *This Settings page* off failed with `HTTP 500`
in the editor and nothing was stored. The log said why —
`sqlalchemy.exc.CompileError: Unconsumed column names: encrypted`. Migration 0027
added `encrypted` to **both** `app_setting` and `app_setting_history`, and
`SettingsStore.set` writes it to the history row, but the `app_setting_history`
Table in `core/settings_store.py` never declared it, so SQLAlchemy refused to
compile the insert before touching the database. **Every override save on every
deployment has failed since v0.216.0 shipped** (`clear` and `revert` did not
name the column, so they were unaffected). The database itself was always
right; the fix is the one-line Table declaration.

Why 1,894 green tests missed it: nothing compiled the statement. The Postgres
store tests skip without `TEST_DATABASE_URL`, and the router tests use a fake
store. `tests/test_settings_store_schema.py` now replays migration 0027's
`add_column` calls against the store's Table metadata and compiles the exact
history insert for the Postgres dialect — both without a database, and both fail
on the previous code.

## [0.216.1] — 2026-08-29

**fix(setup): the Release tag row moves out of "Restart required".** Noticed by
Doug reading the page. That group means *"change this here and it takes effect on
the next restart"* — and the release tag cannot be changed there at all: it is
stamped into the container image, so no restart applies anything to it. Sitting
among nine settings a restart genuinely does apply implied a promise the system
cannot keep. It now sits under **Foundations** with Database and Encryption key,
the other two that are visible, read-only and changed only in the deployment
configuration.

Also a vocabulary correction with no code in it: the product calls this a
**release tag**, on the page and at `/healthz`, and status write-ups should use
that name rather than inventing a friendlier synonym for something that already
has a name on screen.

## [0.216.0] — 2026-08-28

**feat(setup): every setting is editable, and the system proves a dangerous
change before and after it is made.** Doug's ruling: *"All settings should be
editable, unless a change would make the system unusable. Then there must be a
verification that the system is still functional."*

Twenty settings that could never be changed from the page now can be: the CRM
address and API key, dry-run, the provisioning account, every integration
credential, the session secret and cookie flag, allowed origins, the peer
settings, the sandbox wipe, and both switches that guard this page. **The
denylist is down from twenty-three keys to three.**

The argument for the change, which is worth keeping: **hiding a setting never
made it safe.** It moved the risk to whoever edits the deployment configuration
by hand — where there is no check, no health verification and no undo at all.

**Three mechanisms make editable-and-dangerous defensible** (new `setup/verify.py`):

- **Pre-flight.** The value is tried before it is stored. A CRM key the CRM
  rejects is refused with the CRM's own error; an address that answers but holds
  none of this application's entities is refused as "not a CRM this application
  can use", so pointing at a stranger's EspoCRM fails at the page rather than on
  every later write. A probe that cannot *reach* what it is testing returns
  **unknown, never ok** — and unknown deliberately does **not** block the save,
  because an admin fixing configuration during an outage must not be blocked by
  the outage.
- **Post-apply.** With the change installed, the system is checked. One that left
  it non-functional is **reverted automatically**, and the page says so instead
  of reporting a success.
- **Confirm-or-revert.** The settings that can lock an admin out of this page get
  a **10-minute countdown** and undo themselves unless someone confirms. Neither
  check above can catch a lockout — the application would be working perfectly
  and simply refusing to let anyone back in — so this is the only mechanism that
  survives it, and reaching the confirm button *is* the proof. The sweep runs in
  **both** processes on the existing settings timer, and operates directly on the
  database so it still fires when the change under test was
  `settings_overrides=false`, which switches off the very layer that would
  otherwise undo it.

**Secrets become editable but never readable.** Set a new one; never read the old
one back. Stored encrypted with the Fernet key that already protects the Google
configuration — and where no cipher is configured a secret is **refused rather
than written in plain text**. History stores `(secret set)`, never the value.

**A pre-existing leak fixed on the way:** `DATABASE_URL` was rendered in full in
the read-only "show all" list, and a Postgres URL carries the password inside it.
It is now masked as a secret as well as read-only.

**What remains impossible, each visible and read-only with its reason:**
`DATABASE_URL` (the override table lives *inside* the database it names — an
override moving the app elsewhere would be left behind in the database being
abandoned, and the app would read its configuration from the new one and move
straight back), `APP_ENCRYPTION_KEY` (rotating it makes every already-encrypted
stored secret permanently unreadable: data loss, which no verification can undo)
and `RELEASE_TAG` (stamped into the image).

Migration `0027_app_setting_verified` adds `encrypted`, `previous_value`,
`revert_at` and `confirmed`. The revert columns are deliberately separate from
the existing `temporary`/`review_at` pair, which is advisory by ruling 5 —
"reported, never auto-reverted". The two look alike and mean opposite things.

23 new tests; full suite green at 1938.

## [0.215.0] — 2026-08-28

**feat(setup): every setting is on the Settings page, including the ones that
need a restart.** Doug's ruling: *"It is unacceptable to have settings hidden in
places that cannot be easily viewed and edited, so the rule going forward is that
all settings should be in the settings page."*

Ten settings were previously hidden from `/setup` — `analytics_enabled`,
`events_enabled`, `events_public_api`, `assignments_enabled`, `log_level`, the
three `intake_*` limits, `crm_config_refresh_seconds` and `release_tag`. They now
appear in a new **Restart required** group that explains what it is, and each row
shows the value **in force** beside the stored one, badged *Waiting for restart*
when they differ. The group heading carries a summary listing exactly which
changes are pending.

**This reverses the v0.190.1 lesson rather than forgetting it.** That failure was
a setting that *silently did nothing*: offered with a "takes effect on next
deploy" badge while `create_app` mounted routers from the environment and the
override layer loaded afterwards — so the override never applied at all, not even
after a redeploy, and toggling `events_enabled` produced a portal tile whose
routes did not exist. Hiding them was the cheap fix. Two changes make showing
them the honest one:

- **New `core/boot_overrides.py`.** `load_at_boot` installs the override layer at
  the very top of `create_app`, before routers are mounted, middleware built or
  logging configured — so "takes effect on restart" is now true rather than a
  promise. It **never raises** (a failure here would stop the app booting) and on
  a database failure it degrades to the **deployment's own values, never the code
  defaults**, which is settled ruling 6 of the System Settings design. It also
  detects a running event loop and skips rather than deadlocking.
- **The page reports what the process is really running.** For these keys the
  live `Settings` object is not the truth: the periodic refresh installs a newer
  value into it while the already-built routers carry on with the old one, so
  reading it back would report a change as taken effect when it had not.
  `boot_overrides` snapshots the real boot values and that snapshot is what the
  row reports as `inForce`. The page also says when the boot-time load itself
  *failed*, because then none of the stored settings are in force whatever the
  rows say.

`DENYLIST` now holds only secrets, infrastructure and the break-glass pair —
plus **`release_tag`**, which is curated **read-only** rather than hidden: it is
stamped into the container image, so a stored override would survive a restart
and make the deployment misreport which image it is running. Visible and
explained beats absent; `SettingSpec` gains a `readonly` flag for that case, and
the import-time sanity check permits curated-and-denylisted only when it is set.

Also: the save path's blocking `window.alert` is replaced with an inline,
dismissible banner. A modal interrupted the person to repeat what the row now
says beside the value.

24 new tests (`tests/test_boot_overrides.py`, plus rewrites in
`tests/test_system_settings.py` and `tests/test_version_stamps.py` that assert
the new rule and say why it replaced the old one). Full suite green. Verified in
a stub harness against a payload generated by the real service: the group, both
explanatory notes, the per-row "Running X now — will become Y when the app
restarts" line, the pending summary, the read-only row rendering no control, and
the new styles applied.

## [0.214.0] — 2026-08-28

**feat(healthz): the release train's two version stamps.** `/healthz` has always
answered one version question and there are three. `version` comes from
`pyproject.toml` and identifies **the code**. It does not identify which
*promotion* this is — after a hotfix rebuild two deployments can carry the same
`version` and be different builds — and it says nothing about what configuration
the CRM behind the app holds. Both gaps are load-bearing for the chapter network
(`prds/chapter-network/`), where a promotion pins a **pair**,
`(releaseTag, standardVersion)`, and an instance is conformant when it holds the
pair the train pinned rather than when each half independently looks plausible.

**`releaseTag`** — baked into the image at build time, since a container has no
`.git`: a `RELEASE_TAG` build arg in the `Dockerfile`, supplied per deployment
as a `RUN_AND_BUILD_TIME` variable and read as `Settings.release_tag`. Null on
an untagged build, which is every build today and is the honest answer rather
than a guess. Deliberately **not** added to the page footer — `version` is what
a human needs there; this is for machines and the fleet console.

**`crmConfig`** — `{state, version, appliedAt, fingerprint}`, read from the
`CNetworkStandard` record in the CRM behind this deployment (ruled 2026-08-26;
built on crm-test 2026-08-27). New `core/network_standard.py`. Three properties
it exists to hold:

- **`/healthz` never waits on the CRM.** The health check deliberately does not
  ping EspoCRM — a CRM outage must not take the web tier down — so the value is
  cached by a background refresh and the handler serves the cache. A test asserts
  that priming it once is the only call however many health checks follow.
- **Absent, forbidden and unreachable stay three different facts.** Collapsing
  them turns "your API key lost its role" into "your CRM is missing an entity",
  which is the exact defect `preflight_crm.py` was rewritten to stop making. Not
  hypothetical: production's `CNetworkStandard` is owed at a Sunday release slot,
  so `absent` is production's expected reading until then and must not read as a
  fault — and `forbidden` is precisely the grant that was missed on crm-test.
  Hence the `state` key alongside the three documented ones, which are always
  present and null so a consumer that only knows the documented contract still
  works. States: `stamped` / `unstamped` / `absent` / `forbidden` / `unreachable`
  / `disabled`.
- **Nothing here can fail a health check.** Every path is wrapped; the worst
  outcome is a null block and a log line.

**Ships dark**, per the repo's standing gate: `CRM_CONFIG_REFRESH_SECONDS`
defaults to **0**, which disables the probe entirely, and it is switched on per
deployment with crm-test first. Both new keys are **denylisted at `/setup`** as
boot-read — the refresh task is created once in the lifespan and `RELEASE_TAG`
is baked into the image, so an override for either would be inert, and offering
an inert override is the v0.190.1 mistake.

**Also: `scripts/cut_release.sh`, and this repo's first git tag.** The train
leaves weekly, which is about fifty tags a year; if cutting one is a ritual of
remembered commands it will not happen fifty times and the cadence becomes "when
someone remembers". The script asserts a clean tree on `main`, reads the version
from `pyproject.toml`, refuses to move an existing tag, creates an **annotated**
tag (it carries the tagger and date the fleet console wants) and prints the push
command rather than pushing. A tag is a marker: it changes no deployment and
promotes nothing. Taking `deploy_on_push` off and moving to pinned-tag deploys
is the release-train phase and is deliberately not part of this.

## [0.213.1] — 2026-08-24

**fix(ops): closing a submission whose CRM record was deleted is no longer
reported as a failure.** Reported live: closing an `info-request` submission
answered *"Saved here, but the CRM information-request record couldn't be
updated — its Request Status may be out of date. (… HTTP 404 [Record … not
found.])"* in red, which reads as data drift somebody has to go and repair.

The close itself had worked — it always does, the write-through is best-effort
and runs after the app-side save. What had happened is simply that the
`CInformationRequest` the delivery created is **gone from the CRM**: deleted by
hand, or, on crm-test, removed by the nightly restore, which puts the CRM back
at 04:00 UTC an hour before the app's own tables are cleared at 05:00 (so for
that hour a submission row outlives the record it points at). Confirmed against
the running crm-test instance: the id in the message is a 404 there and the
entity holds **zero** records.

So the 404 is now told apart from every other CRM failure, because the two mean
opposite things to the person reading the message: a 403 or a 5xx means the
write failed and the app and the CRM may now disagree — worth alarming about,
and worth retrying — while a 404 means there is nothing left to keep in step and
no retry can ever change that. `_writethrough_request_status` returns
`(updated, warning, note)`; the deleted case takes the `note` path, the response
carries `crmNote` instead of `crmWarning`, and the page shows the ordinary green
*"Closed — <reason>."* with the fact appended rather than a red error. Logged at
INFO, not WARNING. Applies to the request-status endpoint on the same terms.

New `core.espo.is_not_found`, the sibling of `is_forbidden` — worth having
beyond this call site, since every best-effort mirror onto a CRM record has the
same "the record is gone" case hiding inside its `except EspoError`.

**Also in this release — `/ops` opens on the work queue, not the archive.** The
response filter now boots on **Open (not closed)** rather than showing
everything, so a closed submission is out of the way until someone asks for it.
"Clear filters" still clears to *everything* — that is what clear means, and it
stays the one control that reaches closed rows in the grid. The filter selects
are synced at boot so the control shows the state it actually starts in.

## [0.213.0] — 2026-08-23

**docs(crm)+scripts: the grant CRM build, verified against the running CRM
instead of written from memory** — after Doug reported the previous handoff was
too thin to build from, and that the relationship instructions have been wrong
repeatedly.

**The finding that prompted the rewrite:** the three entities created on
crm-test are **`CCGrant`, `CCGrantDeliverable`, `CCGrantReport`** — a double C.
EspoCRM's `NameUtil::addCustomPrefix()` prepends the `C` itself, unconditionally
(`customPrefixDisabled` is `false` here), so the old handoff's *"Name: `CGrant`"*
was wrong: **you type `Grant` and get `CGrant`.** All three are bare BasePlus
shells with no custom fields, links or records, so deleting and recreating is
clean — handoff §0 and §2.

Everything in `cgrant-entities-crm-handoff.md` is now read from the running
instance rather than recalled: the **dialog layout from its own template**
(`client/res/templates/admin/link-manager/modals/edit.tpl` — a 3×3 grid where
the Name box under the LEFT panel is `linkForeign`, the link created on the
*other* entity, and the box under the RIGHT panel is `link`), the three
different **naming rules** (entities always prefixed; fields prefixed only on a
non-custom scope; link names prefixed per side — so nothing in the grant build
gets a `C`, while the CRating→Contact link does), the valid **link types** from
`Tools/LinkManager/Type.php`, and the field types from
`Resources/metadata/fields/`. The file now has per-field steps for all 32 fields
and a box-by-box table for each of the 6 links.

**`scripts/migrate_grant_schema.py`** does the whole build through the admin API
— **no dialog, so no inverted boxes**; in the API `link` is stored on `entity`
and `linkForeign` on `entityForeign` with no inversion at all. Modelled on
`migrate_event_schema.py` (which is why the contract is known rather than
guessed), idempotent, **dry-run by default**, and it reads every link back
afterwards to confirm it landed on the intended side — a reversed link is
invisible in a success response. It deliberately does **not** delete the
mis-named entities or set role grants.

`crating-entity-crm-handoff.md` §2.3 — flagged in v0.212.0 as the one step
written without being able to read the dialog — is now settled from
`LinkManager.php`: `Children to Parent` takes no foreign entity, its
`parentEntityTypeList` becomes the `linkParent` field's `entityList` (so a third
subject really is a config edit), the foreign link name **is** prefixed because
there is no foreign entity, and the parent entities do **not** get a `ratings`
panel automatically — the earlier claim that they would was wrong.

Three new guard tests assert the script and the app's field specs stay the same
schema, that the entity names omit the `C`, and that each link is declared on
the side that stores it. Suite green (39 in this file). No application code
changed.

## [0.212.0] — 2026-08-23

**feat(sessions): Grants on the funder record — awards, deliverables and
progress** (phase 2 of `prds/grant-management-plan.md`; Doug's rulings
2026-08-23). Funder Management gains a **Grants** tab beside Contributions: four
tiles (active grants · awarded · deliverables met · next report due), a sortable
grid, and a **full-window grant popup** (the v0.210.0 engagement-popup
treatment — 90% of the window, resizable, pinned Save/Cancel around a scrolling
body) holding the award fields *and its deliverables inside it*, because that is
what a deliverable is: a promise attached to one grant.

The model follows the rulings exactly. **The grant is the hub** — existing
`CContribution` rows become its payments and deliverables are its obligations,
**siblings under it rather than a chain** (a deliverable running the whole grant
year has no single payment to hang off, and a grant paid in four tranches has no
single deliverable to hang each payment off). Deliverables carry a type
(`Numeric` · `Rate` · `Percentage` · `Milestone` · `Narrative`), a target, a
unit, and a progress figure; `deliverable_progress()` is the single place that
decides what a number means — clamped at 100%, binary for a milestone, **no
percentage at all for a narrative** (a written answer is not a quantity, and an
empty bar reads as zero), Behind when past due and short, and **a stored status
always beats the arithmetic**, which is the point of a manual phase.

**Phase 2 is manual measurement**: `currentValue` is typed in with a note on
where it came from. `measureKey` is collected but not yet computed — phase 3
wires the measures (`events.held` counting a funder's own seminars,
`sessions.hours`, and `analytics:<key>` delegating to a builder metric) and only
`grtProgressCell()` and one service function change.

Shipped **dark, twice over**: `GRANTS_ENABLED` (off by default, checked **per
request** like `record_quick_add`, so `/setup` can flip it without a deploy —
deliberately not boot-read), **and** live CRM feature detection. The three
entities do not exist in either CRM yet, so `grants_available()` probes for
`CGrant` + `CGrantDeliverable` and **fails closed**; every field is filtered
against live metadata before it is served, so the spec-is-the-whitelist contract
drops an absent field from the form *and* the write. Switching the flag on ahead
of the CRM build shows an explanatory panel, never a broken tab.

Also carried over from the ledger: the parent record is read first as the ACL
gate (a forbidden funder never leaks its grant book), a bare grant or
deliverable id never resolves from outside the funder workspace, enum drift is
dropped and fails open, the deliverable rollup is **one** list call rather than
N+1 and degrades to zeroes rather than breaking the grid, and any save setting
`awardAmount` backfills `awardAmountCurrency` — the exact defect that 400'd the
contributions ledger in v0.123.2. **No delete surface anywhere**: a grant that
falls through is `Declined` or `Cancelled`.

CRM prerequisite: `cgrant-entities-crm-handoff.md` (three entities, six links,
Sponsor Management Team create/read/edit, no delete). Rating-based deliverables
stay manual until the rating engine lands — `prds/rating-engine-plan.md`,
`crating-entity-crm-handoff.md`. 36 new tests; full suite green (1873).
**Verified by tests only — no live CRM has these entities yet.**

## [0.211.0] — 2026-08-23

**fix(sessions): accessibility pass on Client/Partner/Funder Management — sort
headers keyboard-operable + search inputs labelled** (from a Web Interface
Guidelines review of the shared sessions frontend). The sortable table headers
(`<th data-sort>`) across every grid — records, sessions, referred-clients,
events, contributions, inbox — were click-to-sort only, unreachable by keyboard.
A new `onActivate(el, fn)` helper makes each one focusable and activatable by
Enter/Space as well as click (it keeps its `columnheader` role — no role
override), with a `:focus-visible` outline so the focus is visible; the six sort
wirings now route through it. The three search inputs (records, referred
clients, events) had a placeholder but no accessible name — each now carries an
`aria-label`. Frontend-only (`sessions/frontend/app.js` / `index.html` /
`styles.css`); no behavior change for mouse users. Guard/frontend tests green
(365). Remaining review items (native-`<select>` dark-mode colors, modal
`overscroll-behavior`, `theme-color`, hardcoded `en-US` locale in two
formatters) are noted for a later pass.

## [0.210.0] — 2026-08-23

**feat(assignments): the engagement popup fills the window, and it can be
edited.**

Two changes to the same screen — View details in Client Administration.

- **Size.** The popup was capped at `1040px` wide, so on the 4K monitors these
  grids are worked on it occupied about a third of the display while its own
  two-column body wrapped. It now opens at **90% of the window** in both
  dimensions and is still resizable from the corner (it always was — the cap was
  what made the grip necessary). The dialog became a flex **column**: title bar
  and action bar pinned, only the middle scrolls, so Edit / Save / Cancel are on
  screen however long the form is and however far the grip is dragged in.

- **Edit.** An **Edit** button turns the read view into a form over the
  engagement's own fields — name, status, meeting cadence, focus areas, the
  referring partner and requested-mentor links, mentoring needs, engagement
  notes and the staff-internal notes. Enough to fix bad intake data without
  opening the CRM.

  - `service.ENGAGEMENT_EDIT_FIELDS` is **one declared spec serving as both the
    form layout and the server-side update whitelist** — the pattern the rest of
    the suite already follows, so a field that is not listed cannot be written
    through this endpoint however the request is hand-rolled.
  - Enum options are read **live from CRM metadata** (`ENGAGEMENT_STATUSES` is
    the fallback for Status only, so it can never become unpickable), and the
    link pickers are **paged at 200** — EspoCRM refuses a larger page with a 403
    rather than truncating it, which a best-effort handler turns into a picker
    that offers nothing. A list the user's role forbids degrades the field to
    read-only instead of showing an empty select, and a **stored value outside
    the option list keeps its place**, so saving one field can never silently
    drop another.
  - **Save sends only what changed** (diffed against the render-time snapshot):
    re-sending an unchanged value that has since drifted out of its CRM enum
    would drop it for no reason. A drifted value that *was* changed is dropped
    rather than allowed to 400 the whole save, and named in the result — except
    on a required field, which is left alone instead of blanked.
  - **The assigned mentor is deliberately not an editable field here.** Swapping
    `mentorProfile` re-homes the contacts, client profile, company and sessions,
    stamps the mentor, posts the history note and re-derives the Drive grants —
    that is Assign / Reassign, so the row shows the current mentor and hands off
    to the existing picker rather than writing the link as if it were a field.
  - Every save is recorded through `core/action_log.py` (stream note + a
    `CActionLog` row), because an app write to a CRM record is indistinguishable
    from a hand edit in EspoCRM's own history.
  - Closing the popup — the ×, the backdrop or Escape — with unsaved edits asks
    before discarding them.

- **Fixed:** `performAssign` dereferenced the grid row unconditionally, so an
  assign started with the row filtered out of the grid threw. It now guards the
  row like `performReassign` always has.

## [0.209.0] — 2026-08-23

**feat(assignments): Status and Company are their own columns in Client
Administration.**

The grid carried the engagement's status as a chip under its name and the
client name in the same grey meta line — readable one row at a time, useless
for scanning a queue, and neither could be sorted on. Both now have a dedicated
sortable column, and the company is a real company rather than the client
profile's name.

- **Status** column (`CEngagement.engagementStatus`), the same chip, moved out
  of the Engagement cell. It is what the status filter filters on, so it now
  reads back in the place staff are looking.
- **Company** column. The engagement's own `clientOrganization` link is used
  when set — but **intake-created engagements leave it null**, carrying the
  Account on `CClientProfile.linkedCompany` only, so the column is resolved
  through the client profile when the direct link is empty (one read per
  distinct profile, `service._fill_company_names`, mirroring
  `sessions.service.fill_company_fallback`). A profile the user cannot read, or
  a client with no company at all, renders "—" rather than vanishing.
- The Engagement cell's meta line keeps the client-profile name only when it
  differs from the company — on most rows the two are the same string, and
  repeating it would cost width without saying anything. Contact and created
  date are unchanged.
- Search covers the company text; both new columns sort in both directions.

## [0.208.1] — 2026-08-23

**fix(setup): the Operations tab shows you the plan it just produced.**

A dry run rendered its report into the job's panel and then called
`loadJobs()`, which rebuilds that panel's `innerHTML` — so the plan appeared
for a moment and was destroyed, leaving a history row reading `done` with
nothing to read. That has been true for every job since the tab shipped, and
it hollowed out the ruling the tab exists to enforce: *dry-run first, review
the plan, apply that exact plan*. There was no way to review anything.

- The last result per job is now kept, and a re-render of the job list
  restores it. The list is still rebuilt on every run (it has to be — the
  history table lives inside it); the report survives it.
- **Recent runs gained a Report column.** Each run's output is one click away
  under its row, so a plan is still readable after the fact — which is what
  makes an apply auditable against the plan it came from. The API had been
  returning `output` on every history row all along; nothing rendered it.

## [0.208.0] — 2026-08-23

**feat(comms): inbound mail stops filing calendar invites as documents — and a
job that archives the ones it already filed.**

Attachment auto-filing had no notion of file type: the only filter was
structural (a real attachment, not an inline signature image) and the only
limit was size. So every `invite.ics` a client's calendar sent arrived in the
record's **Documents** tab as a document. They multiply in a way the dedup
cannot stop — a reschedule sends a fresh `METHOD:REQUEST` with a bumped
`SEQUENCE`, a cancellation sends `METHOD:CANCEL`, each attendee's acceptance
sends `METHOD:REPLY`, and every one of those is different bytes, so the
per-record SHA-256 dedup sees a new file each time. One rescheduled meeting
could deposit half a dozen "documents" and push the real contracts down the
list.

There is no value in the file itself: nothing in the app or Drive renders an
`.ics` usefully, the meeting is already on the manager's calendar and in
`CSession`, and the invite email stays fully readable through **View
original** — excluding a part removes only its promotion to a document, never
the bytes.

- **`COMMS_ATTACHMENT_EXCLUDED_TYPES`** is the managed list, editable at
  `/setup` → Email → *Never file these attachments* with no deploy. An entry
  containing `/` matches the MIME type **without its parameters** (so
  `text/calendar` catches `text/calendar; method=REQUEST` and its CANCEL and
  REPLY variants); anything else matches the filename, as an extension
  (`.ics`) or a whole name (`winmail.dat`). Default:
  `text/calendar, text/x-vcalendar, application/ics, .ics,
  application/pkcs7-signature, .p7s, application/ms-tnef, winmail.dat` — the
  invites plus the two other things that arrive looking like a document and
  are not one, S/MIME signature blobs and Outlook's TNEF envelope. **Emptying
  the setting restores the old behaviour exactly**, which is the rollback:
  one field, both environments, instant.
- **Deliberately not applied in `GmailAttachment.is_attachment`** — an
  excluded part is still a real attachment of the message. It is filtered at
  the filing step only.
- **No ledger row for a newly-arriving excluded part.** A chip reading "not
  filed" under every invite would be the same noise in a different place. A
  row that already existed (a `failed` `.ics` from before the list) is retired
  to a new terminal `excluded` status by the retry sweep instead of being
  re-fetched from Gmail forever, and those rows render as
  "— not filed (excluded file type)".
- **The cleanup for what was already filed**: `/setup` → Operations →
  *Clean up excluded email attachments*, the house dry-run-then-apply pair
  (`scripts/cleanup_excluded_attachments.py`, also runnable in a container).
  The plan lists every active document whose `doc_type` is **Email
  attachment** and whose type the list would refuse today; applying
  **archives** them — the same move a staff member's Archive button makes,
  into the record folder's `_Archived` subfolder, restorable, nothing deleted.
  A file a person uploaded is never touched even if it is an `.ics`, because
  the sweep is scoped to the email-attachment document type. Failures are
  per-document and the run is re-runnable.

## [0.207.0] — 2026-08-22

**feat(assignments): a mentor's profile records when they were last given a new
client.**

Client Administration already stamped the *engagement* with
`engagementAssignedDate`. The mentor's own record kept nothing, so "who hasn't
been given a client lately?" could only be answered inside this app, from the
derived metrics sweep — never as a roster column, a search filter or a report in
the CRM. `CMentorProfile.lastClientAssignedDate` is that value, and the two
actions that hand a mentor a client are what write it.

| Action | Stamps | Which mentor |
|---|---|---|
| **Assign** | yes | the mentor being assigned |
| **Reassign Mentor** | yes | the **new** mentor only — the outgoing one is untouched, because the field records gaining a client, not losing one |
| **Repair assignment…** | no | a repair re-runs the re-homing for an assignment that already happened; that is why it leaves `engagementAssignedDate` alone too |

- **Feature-detected**, so this shipped ahead of the CRM build and starts
  writing the moment the field exists — no deploy, no coordination window. A
  metadata *failure* is treated as "unknown", not "absent", and is never cached:
  a CRM hiccup does not switch the feature off for the next ten minutes.
- **Advance-only** (the `touch_last_contact` rule): a stored value at or after
  the new one is left alone, so the date can never move backward.
- **Best-effort.** The write runs as the signed-in staffer, so their EspoCRM ACL
  applies — a Client Administration role without **edit on `CMentorProfile`**
  gets the stamp refused, logged as a warning, and the assignment that was
  already written still stands. The response and the action-log entry carry
  `mentorLastAssignedDate` (null when nothing was written).

**It is a column in the mentor picker.** *Available Mentors* (Review Mentors in
Client Administration) gains a sortable **Last Assigned** column, between
Assigned (30d) and Lifetime. Sorted ascending it puts the mentors who have gone
longest without a client — and the never-assigned ones, which show "—" — at the
top, which is the question the column exists to answer. The field is added to
the roster query by the same feature detection, not hardcoded into the select:
what EspoCRM does with an unknown attribute in `select` is not something to bet
a staff grid on.

**The CRM field is not built yet** — Date-Time, named exactly
`lastClientAssignedDate`, on **both** CRMs. The build steps, the layout
placements that make it useful, the ACL grant to confirm, a five-step
verification, and why a stored field was chosen over deriving the value are all
in **`cmentorprofile-last-client-assigned-field.md`** (tracked as
`OPEN-ITEMS.md` #24).

## [0.206.2] — 2026-08-22

**feat(portal): the sign-in screen can show the password you typed.**

A **Show / Hide** link sits on the Password label line of the portal login form,
flipping the input between `password` and `text` so a user can check what they
typed before submitting — the usual remedy for a mistyped password on a keyboard
whose layout or caps state is not what the typist expects.

- **Reveal is never sticky.** It resets to hidden whenever the sign-in form is
  shown (including the round trip through "Forgot your password?") and again
  after a successful sign-in, so a revealed password is not left on screen for
  the next person at the machine.
- The toggle keeps the caret where it was — changing an input's `type` moves it
  to the end otherwise — and carries `aria-pressed` plus an explicit
  "Show password" / "Hide password" label for screen readers. It is
  `type="button"`, so Enter in the password box still submits the form.
- Fixed alongside it: `.cbm-field input[type="password"]` was missing from the
  shared control styles in `tokens.css`, so the password box rendered at the
  browser's default width while the username box above it was full width. This
  is the only password input in the suite.

## [0.206.1] — 2026-08-22

**feat(sessions): a mentor can rename an engagement.**

Intake names every engagement `First Last — Intake <date>`. That is a useful
label for the arrival and a poor one for the record a mentor then works for a
year, and until now nothing in the app could change it: `name` sat in
`DETAILS_REMOVED_FIELDS.CEngagement`, so the Details tab neither showed it nor
placed it on the Engagement panel (the layout is `noExtras`, so an unplaced
field renders nowhere).

It is an ordinary editable field now, leading the **Engagement** panel on the
Details tab as "Engagement name", beside the referring-partner picker. Nothing
server-side changed — `save_details` already whitelisted it from live CRM
metadata, and the PUT already allowed `CEngagement` on this domain, so the block
was purely the frontend exclusion.

- It stays **off the summary strip**: `stripCells` skips every entity's `name`
  because the page header shows it. A rename lands in that header straight away
  — `refreshRecordViews` re-reads the record after any Details save.
- The client-side profile, partner and funder record names remain excluded, and
  deliberately: those mirror the company name rather than describing the work.

## [0.206.0] — 2026-08-20

**fix(forms): the consent checkbox linked to Cleveland's STAGING website.**
Found during the Phase 0 de-Clevelanding inventory; this is the fix.

`frontend/shared/legal-links.js` is what turns the phrases inside the consent
checkbox into links, on **client-intake, volunteer, partner and sponsor** — the
documents a member of the public is told they are agreeing to. Three of its four
URLs pointed at `cbmentostagdev.wpenginepowered.com`:

| Link | Was | Now |
|---|---|---|
| Client Code of Conduct | **staging** | `clevelandbusinessmentors.org/client-code-of-conduct/` |
| Terms of Use | **staging** | `…/legal-notices/` |
| Privacy Policy | **staging** | `…/privacy-policy/` |
| Mentor Code of Ethics | live (correct) | unchanged |

All four documents were verified live on 2026-08-20 at the **same slugs** on the
production site — real pages, no redirects — so there was never an unknown URL
to decide, only a stale host. (Worth noting: the page at
`/client-code-of-conduct/` is titled "Client Code of *Ethics*" while the
checkbox says "Client Code of Conduct". The slug is right; the wording differs.)

**They are settings now, not constants** — `POLICY_CLIENT_CONDUCT_URL`,
`POLICY_MENTOR_ETHICS_URL`, `POLICY_TERMS_URL`, `POLICY_PRIVACY_URL`, all on
`/setup` — so a chapter points at its own policy documents without a code
change. This completes Phase 0's last real item: the plan classified these as
"setting", and until now they were the one place the product's owner was
hardcoded outside a page title.

**The branding rewrite now covers `.js` as well as `.html`**, which is what
makes that possible. It stays cheap and safe: anything under a `vendor/` path is
excluded outright, and a file containing no token is remembered as token-free
and handed straight back to `StaticFiles` with its normal streamed response and
ETag. Values substituted into JS are escaped for a **string-literal** context,
so a policy URL cannot close its own literal — tested.

Two of the four tests added here failed first for reasons that were my own
fault, and both are worth recording: one asserted a staging link in a
*provenance comment* was a live link, and one stripped the backslash that was
doing the escaping and then reported the escaping missing.

## [0.205.1] — 2026-08-20

**fix(branding): the branded HTML path honours `If-Modified-Since` too.**

**Correction to what this entry first said.** It was written as a regression —
"branded HTML revalidates again" — on the strength of the branded pages having
no `ETag` in production while untouched assets did. A control test afterwards
showed that reading was wrong, and the entry below has been rewritten to say
what is actually true.

Serving HTML through the branding rewrite replaced Starlette's `FileResponse`
with a plain `Response`, and the replacement honoured `If-None-Match` but not
`If-Modified-Since`. That was a real gap — `FileResponse` honours both — and it
is closed here, so the branded path now behaves exactly as the one it replaced.

**But it changed nothing in production, and no regression had shipped.**
Measured against prod on 2026-08-20:

| | untouched asset (`/shared/tokens.css`) | branded HTML (`/volunteer/`) |
|---|---|---|
| local origin, by ETag | `304` | `304` |
| local origin, by date | `304` | `304` |
| **through the edge, by ETag** | `304` | **no ETag to send — stripped** |
| **through the edge, by date** | **`200`** | **`200`** |

The edge strips the `ETag` from HTML responses *and* does not act on
`If-Modified-Since` for anything, assets included. So **HTML has never answered
`304` in production** — not before v0.205.0 and not after. The
`_revalidate_frontend` middleware's docstring, which says StaticFiles answers
with a cheap `304`, is true at the origin and not true through the edge; that
is now recorded as a gotcha in `CLAUDE.md` rather than left to mislead the next
person, as it misled this one.

The fix is not just "also check the date". A rewritten page's content changes
when the **setting** changes, not when the file does, so a `Last-Modified` taken
from the file's mtime would tell a browser "unchanged" and leave the previous
organisation's name on screen. `Last-Modified` is now the later of the file's
mtime and a **strictly increasing brand epoch** that moves on every change of
branding — including a *revert* to a previously-used name, which is a change
like any other and which a per-name memo would have got wrong. The `+1s` step
matters because HTTP dates have one-second resolution and two renames inside the
same second would otherwise compare equal.

Four tests cover it: revalidation by date, a rename defeating a date
revalidation, a revert doing the same, and `If-None-Match` winning outright when
present (RFC 9110 §13.1.3) rather than being second-guessed by a date. The
change is kept because it is correct and restores parity with `FileResponse` —
not because it fixed anything users were seeing.

## [0.205.0] — 2026-08-20

**feat(branding): the product no longer tells every user it belongs to
Cleveland.** Phase 0 of `prds/multi-chapter-deployment-plan.md`, whose whole
point is that it is worth doing whether or not a second chapter ever exists.

The name was the literal string "Cleveland Business Mentors" in **18 frontend
HTML files, 48 places** — every `<title>`, 17 footers, and 13 pieces of body
prose read by members of the public on the intake forms — plus four surfaces
outside HTML. It is now one setting, `ORGANIZATION_NAME`, substituted into the
markup as a `{{org}}` token **server-side as the page is served**
(`core/branding.py`).

- **Server-side, not a `data-` attribute filled by JS.** The `footer.js`
  pattern is right for the *version*, which nobody reads at first paint; it is
  wrong for the organisation's name, where the browser tab would flicker and
  the public forms' prose would visibly repaint after the `/healthz`
  round-trip. Substituting on serve flickers nowhere.
- **Cleveland is the default, not a special case.** With nothing configured
  every page renders what it rendered before — verified page by page against
  `origin/main`: **14 pages differ only by one invisible
  `<meta name="cbm-org">`, 2 not at all, and 4 carry the deliberate
  "…Mentoring" → "…Mentors" copy fix below.** That is what makes this
  shippable on `main` with `deploy_on_push` on three apps and **no feature
  flag**. The meta is how the two scripts that need the name at runtime (the
  portal birthday card, the directory mentor page's title) read it
  synchronously instead of racing a fetch.
- **The value is escaped for where it lands** — HTML, the inside of a JS
  string literal, or plain text. It is settable from `/setup` and it reaches
  the public intake forms, so an admin who can reconfigure the platform is not
  thereby handed a stored-XSS vector aimed at members of the public.
- **`ops_mailbox_name` now defaults to the organisation name** through the new
  `Settings.sender_display_name`, so a chapter says who it is once. Setting it
  explicitly still wins; today's behaviour is unchanged.
- **`/healthz` reports `organization`** next to `version` and `environment` —
  what the fleet console (plan phase 5) will label an instance by.
- **A chapter's `tokens.css` override** arrived with it: `CHAPTER_TOKENS_URL`
  names a stylesheet loaded immediately after `/shared/tokens.css`, so the
  cascade does the work — an override shadows only the `--cbm-*` properties it
  names and cannot break the base. Empty (every deployment today) injects
  nothing.
- **A guard test** (`tests/test_shared_branding.py`, 24 cases) fails when a new
  page hardcodes the name, when a new page omits it entirely, and when the
  served output still contains a token. It also **fences off
  brand-as-identifier**: `--cbm-*` (52 properties, 1223 uses), `cbm-` classes
  (2298), `window.CBM*` (12) and `data-cbm-*` are identifiers, never renamed,
  and two of them are live contracts with a chapter's WordPress site.

**The product also stopped saying "Cleveland Business *Mentoring*".** Seven
occurrences — the "How did you hear about …?" label on four public forms and the
lead paragraph on three — used the wrong name. It reached the forms through
commit `7cc6a8f`, which rebranded SCORE wording on the volunteer form; the later
forms copied the phrasing. **Doug ruled it a copy bug** (2026-08-20), so the
token vocabulary stays at one token and a test now fails if the wording
reappears. The organisation is "Cleveland Business Mentors"; "…Mentoring" names
the process-definition repository, which is not public-facing copy.

**Left deliberately undone, and flagged rather than guessed:**

- **`frontend/shared/legal-links.js`** hardcodes four Cleveland policy URLs —
  client code of conduct, mentor code of ethics, terms of use, privacy policy —
  injected into the consent checkbox on all four consent-bearing public forms.
  **Three of the four still point at the WPEngine *staging* host.** That is a
  live Cleveland defect as much as a chapter blocker, and where those links
  should point is Doug's call, not a mechanical substitution.
- **No logo slot.** The app contains no image asset at all today; introducing
  one is a feature, not a find-and-replace.

## [0.204.0] — 2026-08-17

**feat(mentoradmin): a mentor's Google account is created at
Accepted-Provisional, not at approval.** Doug: "we want to create the gmail
account and add them to the All Members group when their record is saved with a
status of Accepted Provisional. This will allow us to communicate to them during
their provisional period. Then when they are accepted we will create the crm
account as we do today."

Provisioning is now **two events**, and `Accepted-Provisional` is a **signal**
status rather than a resting one — it means *accepted, and still needs a Google
account*:

- **`Accepted-Provisional` → the Workspace account + the All Members group, then
  the record advances to `Provisional`.** No EspoCRM login. Doug's framing: the
  two provisional statuses describe the same period, and the difference between
  them is whether the account exists yet — so creating it is what moves the
  mentor on. `provision_mentor_email_steps`.
- **`Approved` / `Active` → the EspoCRM login, exactly as before**, on top of the
  same mailbox stage — so a mentor who jumps straight from Accepted-Provisional to
  Approved still gets everything. It **never writes the status**: that would
  demote them, and there is a test whose only job is to keep it that way.
- **The status advance requires a *confirmed* account** — created and live, or
  already there. The mailbox check still fails open for the login (a Google outage
  can't freeze approvals), but "has an account" must never be recorded on a guess,
  so an UNKNOWN check, or a mailbox that hasn't gone live yet, leaves the mentor at
  `Accepted-Provisional` for the next run to finish. Which makes a stuck
  `Accepted-Provisional` the "account still owed" signal — **Update Mentor Status**
  now names those mentors above its table.
- **Which event runs is decided server-side from the mentor's status**, in the
  `/provision` router, so the state machine lives in one place and the browser only
  has to ask. Both stay in the SSE status window rather than the PUT, because
  creating a mailbox yields a **temporary password a human has to relay** — the
  same reason the sweep reports group membership but never joins anyone.
- **Group membership is new plumbing**: `GoogleDirectory.add_group_member` /
  `is_group_member` (409 = already a member = success, 404 = wrong group address
  and never silently "added"), behind a **third** domain-wide-delegation scope,
  `admin.directory.group`. The add is **non-fatal** — a distribution list is not
  the account's existence — and an empty group address skips the step entirely.
  The address is its own switch (`GOOGLE_MEMBERS_GROUP`, or the new field in Email
  Setup, which as always takes precedence); Doug's group address is still to come,
  so it ships blank and inert.
- **`_reserve_cbm_email` keeps the duplicate-login guard sound.** That guard reads
  "the profile already has a `cbmEmail`" as "the User with that userName IS this
  mentor's login" — the fix for the doug.bower2/doug.bower3 pile-up. Since every
  mentor now reaches approval carrying an address, the address is checked free
  *before* it is stored: no EspoCRM User holds it as a userName, and no *other*
  mentor profile holds it. A mailbox that merely exists is deliberately NOT
  "taken" — an admin pre-creating one is the long-standing normal case. Side
  benefit: the suffixed-login inconsistency is gone, where a `jane.doe2@` userName
  was paired with a `jane.doe@` cbmEmail.
- **The provisioning run is now action-logged** (`Provisioning` /
  *Mailbox Provisioned* / *Login Provisioned*), which it never was — it is the
  highest-privilege flow in the app and it now changes a mentor's status on its
  own initiative, which EspoCRM's history cannot distinguish from a hand edit.
  **The temp password is stripped** from both the CActionLog row and the stream
  note; it goes to the browser and nowhere else.
- Verified by 20 new tests plus the whole existing provisioning matrix unchanged
  (the regression guard). **Not yet verified live** — the live pass needs the
  group address, the `admin.directory.group` scope authorized, and "Create missing
  mailboxes" confirmed on for the environment (`OPEN-ITEMS.md` #22).

## [0.203.2] — 2026-08-17

**fix(events): the preview's panels grow with the window, and stack cleanly on a
phone.** Doug: "the panels should resize when the web page is expanded. And the
two panels should stack up vertically on a small screen or phone."

- **Expanding the browser did nothing** for two reasons, both now gone: the
  Width selector defaulted to *Desktop — 1200px*, which caps the stage, and the
  columns were boxed at the site's 1140px. **Full window is now the default**
  (on the event page too) and `.pv__columns` carries no cap, so the panels
  follow the browser — 1059px each on a 2170px viewport, measured.
- **Stacking was already right, but the stacked column could not shrink.**
  `1fr` is `minmax(auto, 1fr)`, so the single column sat at its 407px
  min-content inside a 390px phone and pushed the page sideways. Both stacked
  rules now use `minmax(0, 1fr)`. Verified at 390 / 700 / 1000px: stacked,
  stacked, side-by-side — no horizontal overflow at any of them.
- **A real clipping bug came out of the phone pass**, and it ships in the
  plugin because the site has it too: the library's search row is a flex row
  whose input keeps `min-width: auto`, so it refuses to shrink and
  `.panel { overflow: hidden }` cuts the **Search button** off the right edge.
  One line in the stylesheet's Additions block (`.cbm-yt .search-input
  { min-width: 0; }`) and the row fits any width. The site has no rule for it
  because its two panels have only ever been looked at side by side on a
  desktop.
- Two deliberate departures from the live page are now recorded in the preview's
  own note: no 1140px box, and equal halves (`minmax(0, 1fr)`) rather than the
  site's lopsided squeeze just above its breakpoint. Pick a fixed Width to
  compare like with like.

## [0.203.1] — 2026-08-16

**feat(events): the preview lays the two panels out the way the site does —
calendar left, recorded library right.** Doug: "the website has the upcoming
events on the left side of the page, and the recorded on the right."

- Read off the live page's own stylesheet rather than eyeballed: the two widgets
  sit in an Elementor grid container with
  `--e-con-grid-template-columns: repeat(2, 1fr)`, a 20px gap and a boxed
  container at `min(100%, 1140px)` — which is why each panel measures exactly
  560px on a desktop viewport — dropping to `repeat(1, 1fr)` at ≤767px. The
  preview now reproduces all of it, verified at 560px + 560px + 20px.
- **The plugin deliberately does not own this.** It ships one shortcode per
  panel, and at cutover they drop into the two cells Elementor already provides;
  a layout in the plugin as well would be a second source of truth for the same
  grid. A test asserts `pv__columns` never appears in the plugin's stylesheet.
- The Width selector now reproduces the site's breakpoint too: 1200 and 768 give
  two columns, 390 stacks. It narrows the stage rather than the window, so a
  media query alone would never fire — the selector adds an `is-narrow` class.
  A **container query** would have been the tidier tool and is deliberately not
  used: `container-type` makes the element a containing block for
  fixed-position descendants, which would trap the sign-up modal inside a
  column instead of covering the page.
- Note the site squeezes rather than balances its columns at exactly 768px (the
  search input and button set a min-content floor the `1fr` cannot go below).
  Reproduced as-is: the preview's job is to show what the site does.

## [0.203.0] — 2026-08-16

**feat(events): the website preview now uses the website's own stylesheet, and
a webinar's title opens its page.** Doug: "The events preview page does not use
the same colors as the original CBM site… when a user clicks on the webinar, it
does not show a detailed view."

- **The preview was styled by an approximation.** `events/frontend/preview.css`
  said so at the top — a green `#00693e` accent on Roboto — while the site is
  navy `#00205B` / gold `#B58113` on Montserrat, in a white rounded panel with a
  navy header bar. The live page carries its CSS **inline inside the two
  Elementor HTML widgets**, so there was nothing to guess: both `<style>` blocks
  are now copied verbatim into **`wp-plugin/cbm-events/assets/cbm-events.css`**,
  scoped `.cbm-wb` / `.cbm-yt`, with the same "keep in sync with the live page"
  banner the mentor-page copy in `mentorprofile/frontend/styles.css` carries.
  The preview loads that shipping file (as it already did the renderer) and
  wraps both sections in the site's own `.panel` markup. `preview.css` is now
  harness chrome only.
- The stylesheet has to ship with the plugin regardless: **cutover replaces the
  widgets**, and the widgets are where the CSS lives today. Without it the page
  unstyles the moment it switches over.
- **It immediately exposed a live defect.** The renderer emitted `video-date` /
  `video-title` / `video-summary` inside `.video-info`, but the site styles
  `video-info__date` / `__title` / `__meta`, and its play button expects an
  inline `<svg>` inside `.cbm-play-overlay`. Under the real CSS the recorded
  library rendered as unstyled text with no play triangle. Present since the
  renderer was first committed (9e75b70, 2026-07-25) and invisible because
  `preview.css` styled our wrong names. Fixed, and a test now asserts every
  contract class the renderer emits has a rule in the stylesheet.
- **Clicking a webinar goes nowhere no longer.** The title linked to the
  payload's `url`, which is always `events_public_base_url` + slug — the LIVE
  site's `/webinars/<slug>`, i.e. the Phase 4 rewrite rule, which does not
  exist. So a title click left the preview and 404'd, and only the Sign Up
  button reached the stand-in page. The renderer now takes
  `CBMEvents.config.eventUrlBase`: the preview points it at
  `preview-event.html?slug=`, the plugin will point it at its own page URL.
- **Sign-up stays a modal on the calendar** (Doug's call): the renderer gained
  `CBMEvents.mountSignupModal()`, emitting the site's exact modal DOM — the
  markup that lives in the Elementor widget today — with the host supplying the
  POST. The event page is for reading about the event; registering from the list
  keeps its one click.
- Also matched to the site: the 140-character summary with an inline More/Less
  toggle on both panels, and the site's own empty-state wording. Two rules the
  site has no counterpart for are kept in a separate **Additions** block so the
  verbatim copy stays diffable: the title-link colour, and a muted
  `:disabled` sign-up button (a closed event's button was gold and looked open).
- **Consent, flagged not decided**: the modal's line promises emails about
  webinars, while `consent: true` also records terms-of-use, privacy-policy and
  code-of-conduct acceptance on the Contact. The preview sends **false**, so
  nothing is claimed that the visitor was not shown. Recording the marketing
  opt-in honestly needs either a checkbox or reworded consent text — an open
  question for the Phase 4 build.

## [0.202.2] — 2026-08-16

**fix(sessions): every curated link picker was empty — the option list asked
EspoCRM for a page size it refuses.** Doug: "the company drop down only shows
(none), and there is no way to select an existing company." Yes, it should list
every company the user can read — it never did, for anyone.

- `build_details` fetched the options with `maxSize=500`. EspoCRM does not
  truncate an oversized page, it **403s**: *"Max size should not exceed 200. Use
  offset and limit."* The best-effort `except EspoError` — there so a forbidden
  list degrades the picker instead of breaking the tab — swallowed it, and the
  payload simply carried no options.
- So this hit **every picker on every domain for every user, admins included**:
  Company, Partner manager, Funder manager and the engagement's Referring
  partner. A picker with a value still showed that value (the frontend
  re-inserts the stored record so a save can't drop it), which is why it looked
  like it worked until someone tried to *change* one.
- Options are now **paged** at the CRM's limit (`_OPTIONS_PAGE = 200`, ceiling
  2000) and walked by offset until complete. Verified against live crm-test: 93
  Accounts, 44 mentor profiles, 16 partner profiles — all previously zero.
- The regression guard is in the fakes: every test client now raises the real
  403 when `max_size` exceeds 200, so a caller that asks for one oversized page
  fails the suite. Restoring the 500 fails four tests.
- Nothing else in the codebase asks for more than 200 in a page (swept).

## [0.202.1] — 2026-08-16

**fix(sessions): a partner with no company showed nothing about Company, so the
picker looked like it didn't exist.** Doug's report: "the ability to select or
create a company that is related to the partner seems to be missing." It was
there — Details tab → **Edit** on the Partnership panel → the Company picker and
its "+ New company" (v0.198.0) — but nothing on the screen said so.

- The Details summary strip omits empty fields on purpose (density). For a
  *link picker* that is wrong: the strip cell is the only signpost to a control
  that lives behind Edit, so an unset picker vanished — and the record with no
  company is precisely the one the picker was built to repair. An unset picker
  now renders "—", the same rule the Overview rail already follows (an empty
  slot that disappears reads as a missing feature). Applies to Company, Partner
  manager, Funder manager and Referring partner.
- Company now leads the partner/funder strip rather than sorting to the end
  behind the dates — the same reason it leads the edit form: it identifies the
  organisation the relationship is with.
- Verified against a stubbed record page: before, the strip read Status · Type ·
  Started · Partner manager with no Company cell at all; after, it leads with
  "Company —", and Edit opens the picker (readable Accounts + "(none)") with
  "+ New company" creating and selecting the Account for the panel's Save.
- Nothing changed server-side: the field spec already offered the picker with
  `creatable`, confirmed against live crm-test metadata.

## [0.202.0] — 2026-08-16

**feat(events): the Add / Edit event screens are a CBM workspace, not a
760px dialog.** The editor was a fixed-width pop-up that scrolled as one piece —
on a 4K monitor it used a fifth of the screen, Save and Cancel sat below the
fold, and the website's own event copy was typed as raw HTML into a six-row
textarea.

- **Resizable, and sized for the screen it is worked on.** The card opens at
  80vw × 86vh with no width cap (the no-page-width-caps ruling) and can be
  dragged to any size from its bottom-right grip. The compact dialogs (Add
  registrant, Recording, walk-in) keep dialog proportions — `openModal` takes a
  `wide` flag and clears any size dragged onto the card last time.
- **Save and Cancel are always on screen.** The card is a flex column: the
  title and the footer have their own slots and only the body scrolls, so a
  scrollbar moves content and never the buttons. Same shape as the session
  tools' compose window.
- **Full description and Syllabus are the shared rich-text editor**
  (`CBMRichText`/Jodit, the product-wide convention) at 280px minimum height,
  each taking the full width of the panel. They fall back to a plain textarea
  if the vendor bundle doesn't load, and an untouched empty editor still reads
  back as `""` rather than Jodit's blank paragraph.
- **Panels gain columns instead of stretching.** Each group is now a grid
  (`auto-fill`, 18rem floor) rather than a wrapping flex row, so fields line up
  and a lone Title no longer spans 1900px; it collapses to one clean column when
  the card is dragged narrow, with no horizontal scrollbar at any width.
- **The Duration select no longer collides with the Starts control.** Every
  single-line control is one height, and form controls are `border-box` — the
  shared date+time control sizes its two inputs in percentages, so under
  content-box they overflowed their own wrapper into the select beside them.
- **Buttons match the rest of CBM.** The page had its own `.cbm-button`
  definition and was the only place where a secondary button was a white
  outline; it now uses `/shared/tokens.css` like every other staff tool, with
  only the padding tuned for a dense toolbar. The graphic control's raw file
  input is hidden behind a real **Choose image…** button, with the chosen
  filename reported beside Upload / Remove graphic.
- Guard tests cover the wiring: the page loads the vendor bundle before
  `richtext.js` before `app.js`, both Content fields stay `wysiwyg` and render
  and read back through `CBMRichText`, the footer stays outside the scrolling
  body, and the page does not redefine the shared button.

## [0.201.2] — 2026-08-16

**fix(docs): the nightly Drive reconciliation stops re-granting the same folders
forever.** Three crm-test folders re-created an identical Commenter grant for
`doug.bower@cbmentors.org` every night for at least six days (08-10, 08-11,
08-16). Diagnosed by listing the folder's real permissions from the worker
container: he is a **member of the shared drive**, which is exactly what the
access model calls for (PRD v1.5 §3.4 — the two designated administrators are
the only members), and Drive therefore reports his access on every folder as
*inherited*, merged into a single permission per person.

- `apply_folder_grants` skipped inherited permissions when building the current
  state, concluded he had no grant, and issued a create. Drive merged it back
  into the membership permission, which still reads as inherited — so the next
  pass did it again. It could never converge.
- Now: inherited roles are read from `permissionDetails` across **every**
  permission (including one that carries both a membership and a file grant),
  and at-least-Commenter inherited access satisfies the entitlement. Those
  people are reported in **`driveMembers`** — no create, and no delete either,
  since membership is not this folder's to revoke and Drive refuses the delete.
- Below Commenter (a member with reader) still gets the file-level grant.
- The pass summary now ends `… N already covered by drive membership`, and its
  `granted` count stops being inflated by grants that never took effect.

## [0.201.1] — 2026-08-16

**fix(sessions): Save on an unchanged Details panel closes it instead of doing
nothing.** Doug's report: open a partner → Details → Edit the Company card →
press **Save changes**, and nothing happens — the app reads as unresponsive.
The button was created `disabled` and only enabled once the form was dirty, so
the click was silently ignored.

- That is the **buttons-are-never-disabled** standing rule, broken in the one
  place it is most confusing: a form with a visible Save that refuses to
  respond gives the user no way to tell a no-op from a hang.
- `panelEditForm` no longer disables Save, and the dirty scan no longer toggles
  it — the "No changes yet" / "N fields changed" status still narrates what a
  save would write. The in-flight disable during the request stays (transient
  disables are explicitly allowed).
- Saving a clean form was already handled correctly by `savePanel`: it closes
  the panel and writes nothing. So Save on an unchanged form now means "I'm
  done here" and costs no CRM call.
- Applies to every Details panel — the record strip, the Company / profile
  cards and each contact row — not just the Company card where it was found.

## [0.201.0] — 2026-08-16

**feat(events): Phase 6b — follow-up email (EV-60…EV-64).** Off by default and
inert unless Events, Gmail sync and the shared mailbox are all configured.
**Phase 6 is now built in full.**

Five sends — **reminder**, **recording available**, **no-show re-engagement**,
**mentor-connection CTA**, **feedback survey** — all going out as the shared
info@ identity and rendered from EspoCRM templates, so staff change the wording
without a deploy.

- **Once per registrant, per event, per kind (EV-62).** The ledger is
  `CEventRegistration.followUpsSent` on the row itself, so a retry, a redrive, a
  second click or a worker restart cannot produce a second copy. It is written
  **after** a successful send: a crash in between risks one duplicate, which is
  far better than the reverse — a ledger claiming sent when nobody received it.
- **The ledger write is enum-checked first.** An out-of-enum multiEnum value
  400s the whole update, which is exactly how every event registration lost its
  receipt in v0.192.3. If a kind is missing from the CRM's options the send is
  not recorded and says so loudly, rather than silently corrupting the row.
- **Cancelled and opted-out are excluded (EV-63).** A cancelled registration
  gets nothing. The two marketing-flavoured sends additionally require the
  Contact's opt-in; reminder, recording and no-show do not — they concern
  something the person signed up for.
- **No template, no email.** A missing EspoCRM template is a refusal with a
  clear message, never an improvised email in CBM's name. The lookup matches the
  name **exactly**, so an "EventReminder (old)" cannot be picked up by a
  contains-search.
- **Preview is the default (EV-64).** `POST …/followups` previews unless told
  otherwise, listing who would receive it and who would be skipped **with the
  reason** — a silent skip reads as a bug. Sending requires `preview: false`, so
  a mis-scripted call cannot email a roster.
- Reminders are the only time-driven send: worker timer `EVENTS_REMINDERS` /
  `EVENTS_REMINDER_SECONDS`, going out `EVENTS_REMINDER_LEAD_HOURS` ahead (24 by
  default) and never after an event has started — a worker that was down through
  the window misses it rather than emailing about something already under way.

**Verified:** 14 new tests — the ledger's append/idempotence/enum guard, every
skip reason, opt-in required only where it should be, and preview never sending.
Full suite 1696 green.

⚠️ **Needs five EspoCRM email templates before it can send anything**:
`EventReminder`, `EventRecordingAvailable`, `EventNoShow`, `EventMentorCTA`,
`EventSurvey`. Until they exist each send refuses with that name. Never driven
against real Gmail.

## [0.200.0] — 2026-08-16

**feat(events): Phase 6d (EV-42) — backfill the YouTube playlist into past
events.** `scripts/import_youtube_events.py`, dry-run by default, `--write` to
apply. No app change; nothing runs unless someone runs it.

- Each playlist video becomes a **past** `CEvent` carrying the recording link,
  so the recorded library can be served from the CRM like everything else.
- **Imported events arrive UNPUBLISHED**, and that is the design, not a
  precaution. A video's upload date is not the event date (R-6) — often days
  later, sometimes years if the archive went up in a batch. Importing published
  would put wrong dates in front of visitors for as long as the review takes;
  importing dark means a human checks the date and topic, then publishes.
- **Idempotent**: a video whose id already appears in some event's
  `recordingUrl` is skipped, so a re-run after a partial failure adds only what
  is missing. A playlist that lists the same video twice yields one event.
- **A video id the URL helpers refuse is skipped**, rather than creating an
  event with no `recordingUrl` — which could never appear in the library and
  would have to be found and deleted by hand.
- Slugs are allocated against both the existing events and the ones being
  created in the same pass, so a batch of same-titled recordings can't collide.

**Verified:** 9 new tests over the pure planning functions — existing links
recognised, duplicates skipped both ways, slug collisions avoided, nothing
published, unusable ids ignored, and the payload shape including the required
`dateEnd`. Full suite 1682 green. **Not run against the real playlist** — it
needs `YOUTUBE_API_KEY` and `YOUTUBE_PLAYLIST_ID`, neither of which is set on
any deployment.

## [0.199.1] — 2026-08-16

**feat(events): EV-71 — a person's event history on the contact record.** The
last piece of Phase 6c. The endpoint existed since v0.194.0 with nothing calling
it.

- An **Events tab** on the directory Contact record page: every CBM event that
  person registered for, newest first, with date, event, topic, outcome and
  minutes attended. The outcome column shows the raw status on purpose — a past
  event still reading *Registered* means attendance was never resolved, which is
  worth seeing rather than smoothing away.
- **Served by the directory router, not the events app.** `/events/api` is gated
  to the Marketing Admin Team; the people who read a contact record are the
  Mentor Team, so calling the events endpoint from this page would have 403'd
  for its actual audience. Same computation (`events.reporting.contact_history`),
  the gate that fits the page.
- The tab appears only for a **Contact** (not the Company record page) and only
  when Events is enabled; with the feature off the endpoint returns an empty,
  successful payload so the panel stays hidden rather than erroring.

**Verified:** 2 new tests (the endpoint is on the directory router with the
shared computation and an empty-not-error path when Events is off; the tab,
panel and renderer are wired and gated). Full suite 1673 green.

**Phase 6c is now complete** — EV-70 (per-event counts) already existed, EV-71,
EV-72 and EV-73/74 are built with their frontends.

## [0.199.0] — 2026-08-16

**feat(events): Phase 6c frontend — the Events tab and the programme reports.**
v0.194.0 shipped the 6c endpoints and advertised the tab but never wrote a
renderer, so it opened empty. This completes it.

- **Events tab on a client engagement (EV-72)** — events attended across ALL of
  the engagement's contacts, deduplicated by event, newest first, each row
  naming who went. Sortable columns, search, and an empty state that says
  nobody has attended rather than showing a bare table.
- **Programme reports in `/events`** — a Reports view over the two existing
  endpoints: totals (events held, unique attendees, total attendances, repeat
  attendees, repeat rate) and conversion (attendees, became clients, rate, plus
  the underlying list). Defaults to the last twelve months. The conversion panel
  states its own rule on screen, since "converted" is a judgement, not a count.
- **A guard in `renderEvents`** so a missing panel returns quietly instead of
  throwing — see below for why that is not hypothetical.

⚠️ **Note on history.** The renderer and its CSS were swept into
**`c798e65`** (`feat(partners, funders)… v0.198.0`) by a parallel session
running `git add -A` while this work was in the tree. Nothing was lost, but that
commit's message does not describe half of what it contains, and because it was
pushed before the matching markup, `main` briefly carried a tab that threw when
clicked. This release closes that gap. The standing rule applies:
**stage and commit atomically, then audit with `git show --stat`.**

**Verified:** 2 new wiring tests (the panel, the tab route and the renderer all
exist; the reports view calls both endpoints). Full suite 1671 green.

## [0.198.0] — 2026-08-16

**feat(partners, funders): a record's company can be assigned — or created —
from the Details tab.** Doug's 2026-08-13 report started here: a partner whose
Company read "(details)" on the Overview, with no Company section on the Details
tab and nothing anywhere in the app that could put one back. Four live records
were in that state (3 partners, and prod's only funder), and three of them had
no Account in the CRM to point at, so a picker alone would have fixed exactly
one of them.

- `sessions/details.py` — `partnerCompany` and `sponsorCompany` join
  `_ENTITY_LINK_FIELDS` as curated link pickers over `Account`, leading the
  **Partnership** and **Funding** panels because they identify the organisation.
  Both are marked `creatable`, which is what puts **"+ New company"** beside the
  dropdown.
- **Creating and linking are deliberately separate.** `create_company()`
  find-or-creates the Account and returns it; the picker selects it; the panel's
  own **Save** writes the link through the same whitelisted PUT as every other
  field. So one save covers the company alongside any other edit, there is a
  single write path to the link, and an abandoned create leaves a reusable
  company rather than a half-changed record.
- Company creation follows the intake orchestrators' policy
  (`service._find_or_create_company`): a same-named Account is **reused** with
  the domain's `cCompanyType` merged in when missing (merge-only — an existing
  type is never removed), and the CREATE runs through the intake API client
  because the staff gate roles don't hold Account create.
- `POST /{slug}/api/records/{id}/company`, registered only where
  `DomainConfig.company_link_editable` is set (partner + funder). The mentor
  domain never gets the route: an engagement's company resolves through the
  client profile, where re-pointing it would fight `company_fallback`. The route
  is **not** gated by `RECORD_QUICK_ADD` — this is a repair path for records
  that already exist.
- A real create is recorded in the action log (`Company Created`) against the
  record it was created from; reusing a company CBM already knows is a lookup,
  not a staff action, so it isn't logged.
- Link-picker option lists now read up to 500 (was 200) and **log a warning when
  the CRM holds more than they show** — Accounts grow with every intake, and a
  silently truncated list reads as a missing company. Live counts on the day:
  97 on prod, 93 on crm-test.

**Context — the CRM change behind it.** `Account.cCompanyPartnerProfile` was
`hasOne`, so linking a company to a second partner profile silently *moved* it
off the first; that is how the reported record lost its company (a duplicate
partner entered nine hours later reused the same Account). Doug's ruling: a
company can hold **many** partner records — a partnership is with a programme
inside an organisation as often as with the organisation itself. The
relationship was recreated as many-to-one on **production 2026-08-14** and
**crm-test 2026-08-15**, verified in both: no link lost, and two partner records
now share one company with neither losing it. No application code was needed for
that half. `CSponsorProfile.sponsorCompany` is still `hasOne` — see
`OPEN-ITEMS.md`.

## [0.197.1] — 2026-08-13

**feat(funders): the funder manager can be re-assigned in Funder Management.**
The other half of v0.197.0 — `CSponsorProfile.cBMSponsorManager` (reverse of
`CMentorProfile.managedSponsors`) had exactly the partner gap: shown in the
grid's "Funder Manager" column, settable only in the EspoCRM UI.

- `sessions/details.py` — `cBMSponsorManager` joins `_ENTITY_LINK_FIELDS` as a
  curated link picker over `CMentorProfile`, leading the **Funding panel's**
  row ahead of last contribution and last contacted.
- The label reads "Funder manager" because that is this domain's display
  wording; the CRM field and entity names stay `cBMSponsorManager` /
  `CSponsorProfile`.
- Behaviour is identical to the partner picker: view mode lists it (empty
  renders "—"), "(none)" clears the link, a stored manager outside the option
  list stays selected, and a forbidden option list degrades the picker to
  read-only rather than breaking the tab.

## [0.197.0] — 2026-08-13

**feat(partners): the partner manager can be re-assigned in Partner
Management.** `CPartnerProfile.partnerManager` decides *whose* partner a record
is — it is the belongsTo behind `CMentorProfile.managedPartners`, the link the
Partner Management grid shows as its "Partner Manager" column. It was readable
everywhere and settable nowhere in the app: the only way to move a partner to a
different manager was the EspoCRM UI. This is the same gap Doug reported on
2026-07-22 for the engagement's referring partner, and it is fixed the same way.

- `sessions/details.py` — `partnerManager` joins `_ENTITY_LINK_FIELDS` as a
  curated link picker over `CMentorProfile`. The Details tab now **lists
  "Partner manager"** in view mode (empty renders "—", never vanishing), and
  Edit renders a dropdown of every mentor profile the signed-in user can read.
- The picker sits in the **Partnership panel's top row**, alongside status and
  type. Selecting "(none)" clears the link; the stored manager stays selected
  even when they fall outside the option list, so a save can never silently
  drop them.
- No new machinery — the metadata feature-detect, the `{name}Id` write path,
  the ACL-scoped option list and its best-effort 403 degrade were all built for
  the referring-partner picker and are reused as-is. The field appears only if
  the CRM really has the link.

## [0.196.1] — 2026-08-13

**fix(docs): a mentor with no Google account is no longer a nightly "grant
reconciliation is FAILING" alert.** Drive rejects a *silent* share
(`sendNotificationEmail=false`, the PRD rule) to an address Google doesn't
know — HTTP 400, *"Since there is no Google account associated with this email
address…"*. The nightly reconciliation counted that as an error, so the folder
failed every pass forever and alerted on the second one. Found on crm-test
(engagement `6a07783d64f353a92`, co-mentor `cici.caver@cbmentors.org`), where
people deliberately have no Workspace mailbox and this would recur constantly.

- `core/gdrive.create_permission` now raises **`DriveNoAccountError`** for that
  one 400, matched on Google's own "no Google account" wording. Every other
  400 — including the rest of `invalidSharingRequest`, e.g. a domain sharing
  restriction — stays a hard `DriveError` and still alerts.
- `docs.grants.apply_folder_grants` returns those addresses in a new
  **`unfulfillable`** list instead of `errors`, so they neither count as errors
  nor arm the consecutive-failure alert. The rest of the folder still applies.
- The attempt still repeats every pass (one API call): the grant appears by
  itself on the first pass after the mailbox exists — nothing to re-drive.
- The pass summary gained `noGoogleAccount`, and each address is named in the
  worker log at INFO, so the condition stays discoverable without alerting.

## [0.196.0] — 2026-08-13

**feat(shared): paste a whole address and it splits itself across the fields.**
Copy an address off a website — `1234 Main St Suite 200, Cleveland, OH 44113` —
paste it into the first address input, and Street / line 2 / City / State / ZIP
fill themselves. Until now every one of those was retyped by hand.

- **One shared control**, `frontend/shared/address-paste.js` (+ `.css`), joining
  `datetime.js` / `richtext.js` / `phone-format.js`. Hosts pass the input
  ELEMENTS and nothing else; the module owns the parse, the writes, the undo
  line and the highlight. Plan and rulings: `prds/address-paste-parsing-plan.md`.
- **Local heuristic only** (Doug's ruling): no network, no API key, no Google
  Places, no USPS. It splits a string; it does not validate that the address
  exists. Anchors on the tail — ZIP, then state, then city — and handles the
  shapes people actually copy: one-line comma form, multi-line blocks, a leading
  business name (Google Maps), full state names, ZIP+4, `PO Box`, unit
  designators, and trailing phone/URL/email noise.
- **Refusing is half the feature.** No state and no ZIP, a non-US country or
  postcode, or a single unpunctuated segment ⇒ it does nothing at all. It fires
  on paste and blur, never per keystroke, and the blur path additionally
  requires a comma, newline or ZIP-shaped token, so ordinary typing is untouched.
- **Never silent, never lossy**: an inline *"Filled City, State and ZIP from
  what you pasted — Undo"* line names the fields it changed, the changed fields
  highlight briefly, and Undo restores the exact pre-paste values. A component
  the parse did not find never blanks an existing value.
- **Six surfaces.** The session tools' Details tab (one hook in `addressBlock`
  covers the Contact address plus Company billing and shipping, in all three
  tools), Mentor Administration, My Mentor Profile, the Workspace Directories
  edit modal, and the volunteer and client-intake forms.
- **Writes dispatch bubbling `input`/`change` events** — required, not
  cosmetic: the directory binds dirty-tracking to them and the session tools run
  the "Same as billing" mirror off a delegated `input` listener.
- **Public forms differ by necessity.** Neither collects City or State — there
  is no input, no schema field and no orchestrator mapping — so volunteer folds
  city and state into the Street text (nothing pasted is lost) and client intake
  runs **ZIP rescue**: that field is `maxlength="10"`, so a pasted address was
  silently truncated to a ten-character fragment and submitted. It now yields
  the ZIP. The paste handler reads the clipboard rather than the field for
  exactly this reason.
- `tests/test_shared_address.py` guards the wiring on every page and runs a
  20-case parse table through the real module under node, skipping where no JS
  runtime exists.

## [0.195.0] — 2026-08-12

**feat(sessions): add a partner / funder from the grid.** Partner and Funder
Management gain a **"+ Add partner" / "+ Add funder"** button that runs the same
three-record sequence the public intake forms do — Account → Contact →
profile → relate — from one modal, as the signed-in user (their EspoCRM ACL is
the boundary and they are recorded as the creator). Until now a partner CBM met
outside the website had to be built by hand in the CRM.

- **One spec, both jobs** — `CreateSpec` on `DomainConfig` (the
  `contributions_link` gating precedent) declares the domain's half of the
  form; `service.create_field_spec` composes it with the shared company and
  contact fields. That list is BOTH the form layout and the server-side write
  whitelist, and the enum options come live from CRM metadata. The mentor domain
  has no spec — a client engagement arrives through intake — so its router
  never registers the routes at all.
- **Deduping follows the intake policy exactly**: a same-named Account and a
  same-email Contact are reused and only null-filled, never duplicated and never
  overwritten. A reused company gains the domain's `cCompanyType` value
  (merge-only) — a Client that becomes a Partner must carry both, since that
  multiEnum is the discriminator the CRM filters on.
- **Lean by decision** (Doug, 2026-08-12): company + website, contact name /
  email / phone / title, the profile's own status + type + notes, and a manager
  picker defaulting to the creator's own `CMentorProfile`. Everything else is
  filled in afterwards on the Details tab, which already edits every field.
- The **contact block is optional** — an organization-only partner is a real
  thing — but a nameless contact is refused before anything is written. A
  drifted enum is dropped, not fatal; an implausible phone is dropped, not
  fatal; the new profile is team-stamped and owner-stamped.
- The Account create goes through the **intake API client** (staff gate roles
  may not hold Account create — the `resolve_company` precedent); everything
  else is written as the user.
- **Flag-gated**: `RECORD_QUICK_ADD`, off by default and read **per request**,
  so `/setup` can turn it on and off without a redeploy. Off ⇒ the button is
  absent (not disabled) and the endpoints 503.
- Result reporting says what was **created versus reused** ("Linked to the
  existing company", "Matched the existing contact") with an Open-it link to the
  new record, and the action is recorded via `core/action_log.py`
  (`Record Created`).

**UI follow-ups the same day** (all three found by Doug on the deployed page,
fixed in `40a1700` + `b646feb`): the grid's Refresh button was stranded
mid-toolbar because `.sx__filters #refreshBtn` already carried
`margin-left:auto` and the new `.sx__addrecord` rule added a second one —
two auto margins split the free space. Refresh and Add are now a right-aligned
pair. In the modal, the shared `.sx__modal-body` is `padding: 0.4rem 0` (no
horizontal padding), so the hint text and field panels ran flush to the card
edge; the body is now inset 16px for this modal. The action row moved from
left-aligned to bottom-right, with **Create rightmost** (the contribution
editor keeps Save-then-Cancel — its row is still left-aligned).

**Verified:** 24 new tests (`tests/test_quick_add.py`) — the create sequence and
its links, company reuse + type merge, contact null-fill, the optional/nameless
contact rules, enum drift, the field whitelist, a failed contact link not
failing the create, the funder variant, and the flag/registration gating. The UI
was driven end-to-end in the preview harness: validation names the missing
fields on click (the button is never disabled), the discard guard arms once, and
the POST carries only what was filled.

## [0.194.0] — 2026-08-10

**feat(events): Phase 6c — reporting (EV-71…EV-74).** Four questions the
programme needs answered, all computed live from the registration rows. Nothing
is stored, so no total can drift from the records it counts (EV-35, the
funder-contributions precedent). EV-70 already existed in `service.summarise`
and was not duplicated.

- **`events/reporting.py`** — one module, four reports, all chunked so a growing
  archive never becomes one query per row.
- **EV-72 engagement rollup — the Events tab on a client engagement** (Doug's
  explicit requirement). Events attended across **all** of the engagement's
  contacts, **deduplicated by event**, newest first, each row naming who went.
  Three colleagues at one webinar is one row: the question is whether the
  *client* engaged with the programme, not how many seats were filled. Gated by
  a new `DomainConfig.events_tab`, mentor domain only — the partner and funder
  routers never register the endpoint, following the referred-clients
  precedent.
- **EV-71 person history** — every event one Contact registered for, newest
  first, with status and minutes.
- **EV-74 programme totals** — events held, unique attendees, repeat rate for a
  period. "Held" excludes cancelled events. The repeat rate counts only repeats
  **within the window**, since attendance before it is not evidence about it. An
  unmatched attendee still counts as a person (identified by email when no
  Contact is linked).
- **EV-73 attendee → client conversion** — attendees whose engagement was
  created **after** their first attended event. The ordering is the whole point:
  an existing client who happens to attend a webinar is not a conversion, and
  counting them would flatter the programme.
- Endpoints: `/events/api/reports/program`, `/events/api/reports/conversion`,
  `/events/api/contacts/{id}/events`, and `/mentorsessions/api/records/{id}/events`.

**Verified:** 11 new tests — rollup dedup and attendee naming, attendance-only
counting, newest-first history, repeat-rate arithmetic, cancelled and
out-of-period events excluded, unmatched attendees counted, conversion requiring
the engagement to postdate the event, and the tab registered on the mentor
domain alone. One existing assertion updated: the mentor domain's tab list now
carries Events. Full suite 1581 green.

## [0.193.0] — 2026-08-10

**feat(events): Phase 6a — attendance from the Zoom participant report**
(EV-30…EV-35). Gated OFF: inert unless `EVENTS_ENABLED` **and** Zoom are both
configured, so this deploys as a no-op everywhere today.

- **`events/attendance.py`** — the worker pulls each finished online event's
  Zoom report and matches participants to registrations **by email**
  (case-insensitive), recording attended / no-show, first join, last leave and
  total minutes. A participant who dropped and rejoined folds into one row:
  earliest join, latest leave, summed minutes.
- **An empty report is "not ready", never "nobody came" (EV-31).** Zoom does not
  publish the report the instant a webinar ends. An empty result leaves the
  event unresolved for the next pass; reading it as zero attendance would mark
  an entire roster No-Show and staff would have to undo it by hand.
- **A human correction is never overwritten (EV-34).** Any registration whose
  `attendanceSource` is `Manual` or `Check-in` is skipped by every later
  automatic pull. A cancelled registration is left alone rather than being
  counted a no-show.
- **An unmatched attendee is recorded, not dropped (EV-32)** — a forwarded link
  or a panelist becomes a registration flagged `unmatchedParticipant`, source
  `Import`, for staff review. **No Contact is invented**; who that person is, is
  a decision for a human.
- **Nothing is denormalised (EV-35)** — no totals are stored; counts and
  show-rates stay computed from the rows.
- Worker timer `EVENTS_ATTENDANCE_SECONDS` (default 30 min), bounded by
  `EVENTS_ATTENDANCE_GRACE_MINUTES` (20) and `EVENTS_ATTENDANCE_GIVE_UP_HOURS`
  (72) so an event that was never held is not polled forever — the
  transcript-retrieval pattern. Per-pass totals are logged (EV-86); one bad
  event never stops the rest.

**Verified:** 12 new tests — email matching, rejoin folding, attended/no-show
writes, both protected sources, cancelled left alone, unmatched recorded with no
Contact, an empty report writing nothing, an already-resolved event not re-asked,
and the cycle inert without Zoom. Full suite 1570 green.

⚠️ **Never driven against real Zoom.** `ZOOM_EVENTS` has not been switched on in
any environment, so Phase 2 and now 6a are both unexercised against the live
account. Live verification needs a real webinar with real participants.

## [0.192.4] — 2026-08-10

**fix(events): Duration could not be saved at all, and now matches the session
editor.** Doug set a duration, saved, and the record still read
`duration: null, dateEnd: null`. Two faults in one field.

**It was never storable.** EspoCRM's `duration` is **virtual** — it is
`dateEnd - dateStart`, not a column — so writing it does nothing. The session
editor has always known this and sends a recomputed `dateEnd` instead; the
Events editor sent `duration` and EspoCRM discarded it silently. Every event
created through it has no end time, which also means the public card shows a
bare start instead of a range, and a Zoom webinar would have no length.

**And the control was wrong.** A raw number box in minutes, against the session
editor's select of human-labelled presets — the inconsistency Doug asked to
close.

- **Duration joins the shared control** (`frontend/shared/datetime.js`):
  `createDuration` / `readDuration` render the preset select ("30 min",
  "1 hour", "2 hours"), plus `durationBetween` and `endStamp` for the
  virtual-field arithmetic. A stored length outside the presets is still
  offered, so an existing value is never lost.
- **Sessions now uses those helpers too** — its local `DURATION_OPTIONS`,
  `fmtDuration`, `sessionDurationSeconds` and `stampPlusSeconds` are thin
  wrappers over the shared ones, so the two editors cannot drift. The option set
  is byte-identical to what sessions offered; a shared default is not licence to
  change a live tool's choices.
- **Events translates Duration into `dateEnd` on save** and drops the virtual
  field, exactly as sessions does. The initial value is *derived* from the two
  stamps rather than read from `duration`, which is usually null.
- **`EventField.hidden`** — a new flag for a field that is writable but not
  rendered. `dateEnd` needed it: without being in the spec the server dropped
  it, and with `app_managed` it would have been dropped too. Writable, invisible.

**Verified:** 5 new tests (the helpers are shared, sessions uses them, events
translates to `dateEnd` and drops `duration`, `dateEnd` is in the update
whitelist while hidden from the form, and the option set is unchanged) plus a
Node check of the arithmetic: `16:00:00 + 5400s = 17:30:00`, and
`16:00 → 17:30` reads back as 5400. Full suite 1558 green.

⚠️ Existing crm-test events still have no end time — re-open each and set
Duration now that it saves.

## [0.192.3] — 2026-08-10

**fix(receipts): event registrations were delivering with no receipt at all.**
Found by Doug's first real registration through the preview page. The Contact
and CEventRegistration were created correctly and the submission auto-closed —
and the receipt write 400'd, visible only as a WARNING in the worker log:

    POST /api/v1/CIntakeSubmission -> 400
    Field validation failure; field: form, type: valid

`CIntakeSubmission.form` had no option for the `event-registration` slug, and
EspoCRM rejects an out-of-enum value outright, so the WHOLE receipt was lost.
The platform's "a receipt for every arrival" guarantee was quietly false for an
entire form kind, and would have been equally false on production.

- **`_gate_form` drops an unrecognised `form` instead of losing the receipt**,
  the sibling of the existing `_gate_status`. A missing classification is a far
  smaller loss than a missing arrival record. Applied at all three write paths
  (create, update, sweep). Fails open when metadata is unreadable, and the label
  activates by itself once the CRM option exists — no deploy.
- **`event-registration → "Event Registration"`** added to `_FORM_VALUES`. Doug
  built the enum option on **both** CRMs (verified live on crm-test and prod
  before shipping this), so registrations now classify correctly.

The hourly reconciliation sweep will backfill the receipt for the registration
that already went through — missing receipts are created, which is exactly the
case it exists for.

**Verified:** 4 new tests — an unknown form is dropped while the rest of the
receipt is written, a known one is kept, the gate fails open on unreadable
metadata, and the slug maps to the CRM value. Full suite 1553 green.

## [0.192.2] — 2026-08-10

**fix(events): every event was stored four hours early — and the date/time
picker is now a project standard.** Doug entered 2:41 PM; the Overview, the
public payload and the preview all showed 10:41 AM. My first guess — that the
field had picked up a creation timestamp — was wrong.

The Events editor treated CRM datetimes as **local** in both directions while
the rest of the system correctly treats them as **UTC**. It read a UTC stamp
into a `datetime-local` input and wrote the input's local wall time straight
back, so the form looked self-consistent while `parse_crm_datetime` — and
therefore every reader — saw an instant four hours off. The session tools had
always done this correctly (`parseNaive` / `fromLocalInput`), which is what
prompted the ask: make that picker the standard.

- **`frontend/shared/datetime.js` + `datetime.css`** — the session editor's
  control extracted as `CBMDateTime`, joining `busy.js`, `richtext.js`,
  `conversation.js` and the rest of the shared set. A Date input plus a
  half-hour slot grid ("Morning", "Afternoon & evening", four columns) with an
  "Other time" escape hatch. `create({value})` takes a CRM UTC stamp and shows
  local; `read(el)` returns a CRM UTC stamp. **No caller does date arithmetic**,
  which is the whole point — the bug was a caller doing its own.
- **Calendar-conflict shading stays injectable** via `busyFetch`, so sessions
  keeps it and events simply doesn't pass one. Nothing calendar-specific leaked
  into the shared component. The slot range is an option, defaulting to today's
  8:00 AM–7:30 PM.
- **Sessions converted, original removed.** `sessions/frontend/app.js` is one
  shared IIFE where a later duplicate declaration silently wins, so the 142-line
  widget and its CSS were deleted rather than shadowed; thin wrappers keep the
  existing call sites unchanged. A test asserts the old symbols are gone.
- **Events adopted it**, which is what fixes the shift. Also fixed there:
  `input.name = name` on the control's `<div>` set a JS property, not the
  attribute, so `querySelectorAll("[name]")` would never have collected it —
  now `setAttribute`.
- Convention recorded in `CLAUDE.md`; a guard test fails on any new quoted
  `"datetime-local"` in either editor.

⚠️ **Events already created on crm-test carry the old four-hour shift.** They
are test data; correct or delete them. Nothing on production is affected —
Events is off there.

**Verified:** 7 new tests (asset served, both pages load it, no raw
`datetime-local`, the extraction removed rather than shadowed the original) plus
a Node round-trip check: local 14:41 → `2026-08-20 18:41:00` UTC → back to
14:41, the 240-minute EDT offset applied. Full suite 1549 green.

## [0.192.1] — 2026-08-09

**feat(events): the per-event page joins the preview.** 0.192.0 previewed the
two list sections but not the page a visitor lands on after clicking through —
Sign Up pointed at `https://clevelandbusinessmentors.org/webinars/<slug>`, where
the page *will* live once the WordPress plugin exists. Phase 4 is not built, so
that address 404s and the preview dead-ended.

- **`/events/preview-event.html?slug=…`** renders the event page from
  `GET /api/events/{slug}`: hero graphic, title, when, summary, facts (location,
  type, seats remaining, registration open/closed) and the wysiwyg overview and
  syllabus. Sign Up in the calendar preview now goes here.
- **A working registration form**, posting to the real
  `POST /api/events/{slug}/register`. This is the only way to exercise
  `EVENTS-SETUP.md` §4.3 without hand-rolling a `curl`. Labelled in the page:
  on this deployment it creates a genuine Contact and CEventRegistration.
  It sends `submission_token` (a fresh one per click, so two deliberate test
  registrations are two submissions rather than one deduplicated away) and the
  `company_url` honeypot — every form's base schema requires the token and 422s
  without it.
- Wysiwyg content is rendered as HTML, as the website will, but `script`,
  `style`, `iframe`, `object`, `embed`, inline `on*` handlers and
  `javascript:` hrefs are stripped first. Staff-authored is not the same as
  trusted.
- Publish-gated like everything public: an unpublished slug 404s, and the page
  says so in those terms rather than showing a bare error.

**Verified:** 4 new tests — the page and its script are served, and the
registration payload shape validates against `EventRegistration`. Full suite
1542 green.

## [0.192.0] — 2026-08-09

**feat(events): a website preview, before the WordPress cutover exists.**
Asked for directly: how do you see the customer-facing page without integrating
it into the site first? Until now you couldn't — the renderer had no host page,
and the only previous preview was a one-off console session driven inside the
live page.

- **`/events/preview.html`** — served by the app, so it is same-origin and no
  CORS is involved. Renders the upcoming calendar and the recorded library from
  this deployment's own public API, with a width switcher (desktop / tablet /
  phone / full) and a working recordings search.
- **It loads the real plugin asset**, mounted at `/events-plugin/` straight from
  `wp-plugin/cbm-events/assets/`. The preview therefore exercises the exact file
  the plugin will ship rather than a copy that drifts — which was the whole risk
  of previewing at all.
- Reads only the **public** endpoints, so it shows precisely what an anonymous
  visitor gets: published, non-cancelled events and nothing else. An unpublished
  event is as absent here as it will be on the site.
- Sign-up and play clicks report where they *would* go instead of navigating, so
  the preview stays put.
- Reached from a **Website preview** button in Event Administration's top bar.

⚠️ **Styling is approximate.** `preview.css` styles the EV-01 class contract
(`month-label`, `event-list`, `event-item`, `video-item`, …) only enough to be
legible; the website's own Elementor stylesheet is not in this repo. Treat the
data and structure as accurate and the look as indicative — the definitive check
is still the side-by-side against the live page at cutover.

**Verified:** 2 new tests — the page and the plugin asset are both served and
the page really points at `/events-plugin/cbm-events.js`, and both vanish when
Events is switched off. Full suite 1540 green.

## [0.191.2] — 2026-08-09

**fix(events): unpublishing an event did not take its image offline.** Doug
unticked **Publish to website** and the picture kept loading from its public
URL.

The gate itself was working — the route re-derives the event through
`get_by_slug` on every request and 404s for an unpublished one. The leak was the
**cache header**: v0.191.0 sent `Cache-Control: public, max-age=604800,
immutable` whenever the payload's `?v=<attachment id>` was present. The
reasoning was that the URL changes whenever the picture does, so it can be
cached forever — which is true of the *content* and false of the
*availability*. This resource is revocable, and an `immutable` response cannot
be revoked: the browser had been told not to ask again for a week, so it never
noticed the 404.

- The image now carries `public, max-age=<EVENTS_CACHE_SECONDS>,
  must-revalidate` — the same bound as the calendar payload, which already
  limits how long an unpublished event can linger anywhere. `must-revalidate`
  stops any cache serving it past the TTL while the origin says 404.
- Two tests replace the one that asserted the old behaviour: the header is never
  `immutable` on either URL form, and the TTL follows the setting.

⚠️ **A browser that already cached an image under the old header will keep
showing it for up to a week.** Hard-reload, or open the URL in a private window,
to confirm the fix. Nothing on the public site was affected — the WordPress
cutover has not happened.

## [0.191.1] — 2026-08-09

**fix(events): the uploaded graphic was invisible on the event view.** Reported
straight after 0.191.0: the upload worked, but opening the event showed no
picture anywhere.

The Overview tab renders a tile row and a facts list, and I had added the
graphic to the **edit form** and the **public payload** only — so the one screen
staff actually look at to check an event never displayed it. An upload with no
visible result reads as a failed upload.

- The **Overview tab now shows the graphic**, served through the staff proxy so
  it appears for unpublished events too (the public route is publish-gated).
- A **"Website graphic"** row joins the facts list, reading `uploaded` or
  `none — the card falls back to the recording thumbnail`. Named even when
  absent, per the house rule that a vanishing row reads as a missing feature —
  and it is the answer to "why has the website card got no picture?".
- Uploading or removing **re-renders the Overview immediately**, so the result
  is visible without saving or reopening the record.
- `.ev__overviewgraphic[hidden] { display: none }` — `display:flex` beats the
  `[hidden]` attribute, which would have left an empty frame on every event
  without a graphic.

## [0.191.0] — 2026-08-09

**feat(events): an event graphic for the website.** Asked for after the first
walk through the Create Event form: there was no way to give an event a picture.

`CEvent.eventGraphic` already existed on both CRMs — a file field nobody was
using. Nothing surfaced it: it wasn't in `EVENT_FIELDS`, so the editor couldn't
show it and the server wouldn't accept it, and the public payload had no image
key at all. `thumbnailUrl` is *derived* from the YouTube video id in
`recordingUrl`, which means an **upcoming** event — the case that matters most —
had no picture available anywhere.

- **Upload + remove** (`events/service.set_event_graphic` / `clear_event_graphic`)
  — the Attachment is created bound to `CEvent.eventGraphic` and its id stored in
  `eventGraphicId`, the same shape as the mentor profile photo. JPEG/PNG/WebP/GIF
  under 5 MB, checked before the upload rather than after.
- **Two proxies, because the browser cannot reach EspoCRM.** A staff one
  (`GET /events/api/events/{id}/graphic`, authenticated, works on an unpublished
  event) and a public one (`GET /api/events/{slug}/image`).
- **The public route is keyed on the SLUG, never an attachment id**, so it goes
  through `get_by_slug` and inherits the `publishToWebsite` gate: an internal
  calendar entry's image is exactly as unreachable as its page. An id-keyed
  endpoint would have served any attachment in the CRM, mentor resumes included.
  Unpublished returns 404 without even asking the CRM for the bytes.
- **`imageUrl` joins the public payload** (calendar and recordings), absolute
  when `APP_BASE_URL` is set and carrying `?v=<attachment id>` so the response is
  cacheable-immutable yet changes when the picture does.
- **The renderer prefers it**: `wp-plugin/cbm-events/assets/cbm-events.js` now
  tries the graphic, then the proxied YouTube thumbnail, then the raw
  `thumbnailUrl`. A `config.imageProxy` hook keeps it same-origin like the
  existing thumbnail proxy.
- **Editor control** in the Content group — preview, file picker, Upload and
  Remove, never-disabled buttons that validate on click. A new event is asked to
  save first, since the graphic attaches to a specific record.
- Field spec: declared with `type: "image"` and `app_managed`, so the editor
  renders the control while the key stays out of the generic update whitelist —
  a file field can't ride the field PUT.

**Design call, stated because it wasn't asked:** an uploaded graphic **wins**
over the derived YouTube thumbnail, including for past events, so staff can
replace an unflattering auto-generated video frame. `thumbnailUrl` is untouched
and remains the fallback.

**Verified:** 18 new tests — the publish gate on the image route (unpublished,
cancelled, unknown slug, no graphic), cache headers with and without the version,
the route absent when the public API is off, the attachment bound to the right
field, non-image and oversized uploads refused, and the graphic beating the
thumbnail in the payload. Full suite 1537 green (the pre-existing date-sensitive
`test_a_full_event_is_NOT_refused` failure is unrelated).

**No CRM change needed** — the field is already on crm-test and prod.

## [0.190.2] — 2026-08-09

**fix(setup): a boot-read flag could be toggled into a tile with no routes.**
Found immediately after 0.190.1 by turning `events_enabled` on from the Settings
page: the portal grew an **Event Administration** tile, and clicking it produced
`{"detail":"Not Found"}`.

`create_app` mounts routers, static files and portal aliases from the
**environment**, and the override layer loads afterwards in the startup hook. So
an override for a mount-time flag never takes effect — and, unlike what 0.190.0
claimed on those rows, *not even after a redeploy*, because the redeploy re-runs
mounting before overrides load. Meanwhile the portal evaluates its tiles per
request, so it happily advertised an app that did not exist.

- **`BOOT_READ_KEYS` joins the denylist**: `analytics_enabled`,
  `events_enabled`, `events_public_api`, `assignments_enabled`,
  `intake_rate_limit`, `intake_rate_window_seconds`, `intake_max_body_mb`,
  `log_level`. They now appear under *Show all* as **Never editable** and are
  changed in the deployment overlay, which is the only thing that can change
  them. The misleading "takes effect on next deploy" badge is gone with them.
- **The denylist is filtered on READ as well as write** (`global_overrides` and
  the scoped set). A row can outlive the rule that allowed it, exactly as the
  stored `events_enabled` override did — filtering on read makes a
  newly-denylisted key inert with no cleanup migration and no manual delete.
- Docs corrected in `SYSTEM-SETTINGS-SETUP.md` and `CLAUDE.md`, which both
  described the badge behaviour that turned out to be wrong.

**Verified:** 2 new tests — every `BOOT_READ_KEY` is refused by
`validate_value`, and a stored denylisted row is dropped at load. Full suite
1519 green (the pre-existing date-sensitive `test_a_full_event_is_NOT_refused`
failure is unrelated).

## [0.190.1] — 2026-08-09

**fix(setup): an override saved correctly and changed nothing.** Found within
minutes of switching the page on for crm-test: setting **Environment label** to
`Test Bench` stored fine (`/healthz` showed `overrideCount: 3`) but every page
footer still read `(Test)`.

`create_app` captures a `Settings` object once at boot and its request handlers
close over that object — `/healthz` and the intake handlers among them. v0.190.0
implemented overrides by building a NEW `Settings` and returning it from
`get_settings()`, so every reference captured at boot stayed frozen at its boot
values. Only code that called `get_settings()` per request ever saw an override,
which is most of the app but conspicuously not the parts that report what the app
thinks it is.

- **`apply_overrides` now mutates the single instance in place**, field by field,
  from a validated merge. `get_settings()` always returns that same object, so a
  boot-captured reference stays live. No call sites had to change.
- **`core/config.env_values()`** exposes the deployment's own values, captured
  once before any override touched the instance. The live object can no longer
  answer "what does the overlay say?", and ruling 2 depends on being able to show
  both — without this the page would have displayed the override twice as
  "overlay says X · override says X". `setup/service.py`, `setup/snapshot.py` and
  the store's validation now read the baseline from there.
- **A bad override now leaves the configuration untouched** rather than reverting
  to the environment mid-flight — the last known-good state is the safer floor,
  and still never the code defaults (ruling 6).

**Verified:** 2 new regression tests — a reference captured before
`apply_overrides` sees the change, and clearing an override restores the
deployment value. Full suite 1517 green (the pre-existing date-sensitive
`test_a_full_event_is_NOT_refused` failure is unrelated).

## [0.190.0] — 2026-08-09

**feat(setup): System Settings — the `/setup` admin page.** Gated OFF by
`SETUP_ENABLED`; also needs a database. Plan and Doug's eight rulings:
`prds/system-settings-plan.md`. Runbook: `SYSTEM-SETTINGS-SETUP.md`.

Changing a feature flag meant editing a gitignored overlay and running
`doctl apps update` — a redeploy to change one boolean, one step away from the
`EV[…]` trap, with no record of who turned what on. Since all three apps track
`main` with `deploy_on_push: true`, that overlay edit *is* the promotion gate.
This makes it a toggle.

- **The override layer** (`core/settings_store.py`, migration `0025_app_setting`)
  — `app_setting` holds ONLY overridden keys plus an append-only
  `app_setting_history`. `get_settings()` stays the single accessor the whole
  codebase calls; it merges the overrides over the env baseline, and refreshing
  is out of band so reads stay synchronous. Values are TEXT, coerced and
  validated by `Settings` on the way in — an unparseable value is refused at
  write time rather than poisoning every other override at refresh.
- **Degrade to the overlay, never to the code default.** Any failure of the
  override lookup returns the env value and logs. `get_settings.cache_clear()`
  keeps working (many tests call it) and now resets both layers.
- **`core/settings_registry.py`** — 90 curated settings in six groups, a
  21-key **denylist** enforced server-side (every secret, `ESPO_BASE_URL`,
  `ESPO_DRY_RUN`, `DATABASE_URL`, `SESSION_SECRET`, and the two switches
  guarding this feature), and a `restart` flag for the mount-time settings that
  cannot take effect live however the override layer behaves. An import-time
  assertion catches a key that is both curated and denylisted.
- **The page** (`setup/`) — Settings, Feature readiness, Environment diff,
  Operations and History tabs. Rows show where the value came from and, when an
  override disagrees with the overlay, **both values**. Secrets render as
  "set / not set" and never leave the server.
- **Temporary changes** (never auto-reverting) with a review date, banner-flagged
  when overdue and logged hourly by the worker.
- **Scoped rollout** — per team or per user, web-side settings only, since the
  worker has no signed-in user to evaluate a scope against. A scoped override is
  excluded from the process-wide configuration by construction.
- **Feature readiness** (`setup/readiness.py`) — per feature: flag · required
  settings present · CRM entities/fields detected · which component reads it ·
  worker heartbeat age. Targets the two long-standing failure modes: the flag set
  on the wrong component, and a feature dark because its CRM field doesn't exist.
- **Environment diff** (`setup/snapshot.py`) — a token-authorised, read-only
  snapshot each deployment can serve to its peer (`GET /api/setup/snapshot`,
  mounted only when a token is set, constant-time comparison). Secrets contribute
  presence only, so the diff can say "prod has no Fathom key" without moving one.
  Stores nothing: history comes from each side's `app_setting_history` on demand.
- **Operations** (`setup/jobs.py`, migration `0026_app_job`) — mutating jobs are
  **dry-run → apply that exact plan**: the apply re-derives the plan, compares
  fingerprints, and refuses if it moved. Applying needs a reason. Routines with no
  plan-producing pass are listed as **not runnable** and say why, rather than
  offering a button that skips the review.
- **Break-glass** `SETTINGS_OVERRIDES=false` disables the layer entirely; the page
  still renders and says so.
- Wiring: portal tile (admins only), `/setup` + `/settings` aliases, static mount,
  a refresh task in both web and worker, and a `settings` block on `/healthz`
  carrying `settingsVersion` so you can watch the worker catch up.

**Verified:** 41 new tests (36 unit + 5 Postgres round-trip, skipped without
`TEST_DATABASE_URL`); full suite 1515 green — the pre-existing date-sensitive
`test_a_full_event_is_NOT_refused` failure is unrelated. Covered: coercion and
fail-safe fallback, the denylist refused at the store, scoped overrides excluded
from global config, secrets absent from both the page payload and the snapshot,
the admin gate (401/403/404 paths), the peer token closed when unset, and a
mutating job refusing a plan that moved.

**Not yet driven against a live deployment** — the page has not been opened
against a real database or a real peer. Switch it on for crm-test first.

## [0.189.0] — 2026-07-28

**feat(directory): Contacts tab on the Company record page.** The people at
this company on a dedicated tab, with a preview pane on the right that shows
the selected contact's full CRM-arranged detail — the Contacts-directory
pattern, embedded in the tab. Frontend-only; no new backend endpoints.

- `directory/frontend/record.html` gains the tab button (hidden by default,
  `session.companyPage` shows it) and a two-column body: a name / phone /
  email table on the left, a preview aside on the right.
- `directory/frontend/record.js` — `renderContacts()` populates the list from
  `detail.contacts` (already in the /records/{id} payload via
  `_company_contacts`). Row click auto-selects and previews via
  `renderContactPreview(id)`; name click opens the full View Contact page in a
  stable `cbm-contact-{id}` window (mirrors the directory grid's row-name
  behavior — modifier and middle clicks fall through to the real href).
- The preview reuses the same `/contactdetail/{id}` endpoint the Companies
  pop-up already calls, and renders through the shared `CBMDirRender.panelsInto`
  — so the tab and the pop-up show the same CRM view. Previews are cached
  per-session to avoid re-fetching.
- Auto-selects the first row so the preview isn't empty on first open. Guards
  against a race where a slower fetch would overwrite a newer selection.
- `directory/frontend/record.css` adds `.cr__contacts` (flex split, min-height,
  wraps to column below 700px) + selected/hover row styles.

Contact and Mentor record pages are unaffected — the tab stays hidden there.

**Verified.** Full suite 1479 green — no Python changes, the tab is JS/HTML/CSS
only. Manual driving still owed (see below).

**Not yet driven live.** After deploy: open a Company record page →
Contacts tab → confirm the list shows the same people as the pop-up did,
selecting a row previews their details on the right, clicking the name opens
the full View Contact page in a stable named window (a second click reuses
the same tab). The tab does not appear on Contact or Mentor record pages.

## [0.188.0] — 2026-07-28

**feat: analytics reach the last two record surfaces** — Company gets a real
record page, the engagement view stacks a client dashboard section beneath its
own. Doug's rulings 2026-07-28, `prds/analytics-app-plan.md` §17.5. Closes the
"two surfaces have nowhere to live" open item from v0.187.0. No migration.

- **`analytics/records.py`** seeds two more starters: `record-client`
  (`CClientProfile` — total engagements, currently active, sessions across all
  engagements per month, engagements list) and `record-company` (`Account` —
  contacts at the company, engagements as client, activity over time, contacts
  list). Role-agnostic on Company by design — a mixed-role Account (client and
  partner and funder) shows all four panels without a role check; role-specific
  metrics stay on the mentor/funder/partner starters.
- **`analytics/router.py`** adds `CClientProfile` to `BUILDER_ENTITIES` so the
  record endpoint accepts it as a scope (Company was already there).
- **`directory/`** — a `company_page` flag on `DirectoryConfig` (sibling of
  `contact_page` / `mentor_page`) mounts `/directory/companies/record/{id}`
  and drives the Companies grid's row-name click into the new page. The Company
  page shares `record.html`/`record.js` with the View Contact page — the
  Communications tab hides when `session.contactPage` is off, the Analytics tab
  URL uses `session.entity`, the tab lock is kind-scoped, and the fallback
  strings are neutral. The View pop-up, dblclick preview, and preview strip stay
  for quick browsing.
- **`sessions/`** — the engagement Analytics tab now renders two stacked
  dashboards when the engagement carries a linked `CClientProfile`: the
  engagement's own on top, the client's below, each labelled with the page's
  title. `renderAnalytics` was refactored into `fetchDashboard` /
  `paintDashboardSection`, and `/records/{id}` gained `clientProfileId`
  (`engagementClientId` on the parent, `None` otherwise). Non-engagement
  domains keep the single unlabelled dashboard they had; engagements whose
  client link is empty render only the engagement dashboard.
- **`frontend/shared/charts.css`** — `.an__section-head` styles the divider
  that labels each dashboard inside the shared 12-col grid.

**Verified:** 5 new tests (full suite 1479 green — the pre-existing
date-sensitive `test_a_full_event_is_NOT_refused` failure is unrelated). The
seed pages render real values against the same `FakeEspo` used for the
v0.187.0 starters; the /session endpoint reports `companyPage: true`; the
record route registers only for the page kinds; the engagement detail carries
`clientProfileId`.

**Not yet driven live.** After deploy on crm-test: click a Companies row's
name and confirm the new page has Overview + Analytics (no Communications),
title = the company name, the Analytics tab renders four panels for that
company. Open an engagement in Client Management and confirm the Analytics
tab shows two labelled dashboards — engagement on top, client below — with
real numbers. Confirm a partner/funder Analytics tab looks unchanged.

## [0.187.0] — 2026-07-28

**feat(analytics): starter dashboards on the record views — Phase E** (Doug's
rulings 2026-07-27, `prds/analytics-app-plan.md` §17: analytics belong where the
work is done; placement is per **dashboard**, not per chart; **one dashboard per
record type**). Five record types gain an Analytics tab with a dashboard already
built, so the tab shows real numbers on day one instead of "nobody has set this
up yet". No migration.

- **`analytics/records.py`** seeds one page per record type — Mentor,
  Engagement, Partner, Funder, Contact — each with four panels spanning all four
  renderers (stat / series / breakdown / table). Highlights: an engagement's
  sessions completed + days since last contact; a partner's referrals and
  meetings; a funder's total **Received** and pledged-&-committed money
  (currency-formatted, the funder ledger's Received-only rule); a contact's
  meetings attended and email threads.
- **Every attribute these filter on was probed live against crm-test** before
  the code was written — `CSession.engagementId` / `partnerSessionId` /
  `sponsorProfileId`, `CEngagement.mentorProfileId` / `referringPartnerId` /
  `lastContactDate`, the `CContribution` money fields, and the two `linkedWith`
  reads a Contact needs. Unit tests with a fake CRM cannot catch a wrong
  attribute name (EspoCRM 400s on an unknown where-attribute); this is what the
  probe is for.
- **Like every built-in, they're defaults** — an analytics admin can edit one
  (materialising an editable copy), delete it, or reset it (v0.168/0.171).
- **Hosts**: the three session tools (Client / Partner / Funder Management) get
  the tab last in the bar via `_detail_tabs(cfg, analytics=…)`, following the
  app-level `ANALYTICS_ENABLED` flag — the parent entity is a supported record
  scope on all three, so no per-domain flag was warranted. The directory's View
  Contact page gets the same tab. Both render through the shared `CBMCharts`,
  and both pages now load `/shared/charts.{js,css}`. Mentor Administration
  already had its tab (v0.162.0).
- **One dashboard per record type is enforced at save**
  (`_assert_one_page_per_record_type`): a second page for a record type is
  refused with a 409 naming the existing dashboard to edit instead, because a
  record's tab renders exactly one and the second would be silently ignored.
  System pages stay unlimited — that is how the portal dashboard is kept
  separate from the analytics viewer.
- **Record metrics remain uncached and as-the-user** (the engine already skips
  the cache when a record is in context), so ACL scope can never leak between
  viewers. A record metric placed on a system page degrades to a readable
  message rather than erroring.

**Verified:** 18 new tests (full suite 1474 green), including value spot-checks
so a wrong filter can't pass as "it rendered". Both new hosts driven in a real
browser with a stubbed API: the tab appears, all four renderers draw, the 12-col
grid honours panel widths with no horizontal overflow, Refresh re-fetches, the
no-dashboard empty state explains itself, and the console stays clean. Four
Phase C tests were retargeted to Companies — the record type that (still) has no
starter dashboard — since their scope now collides with the one-per-type rule.

**Not yet driven live.** After deploy, on crm-test: open a real engagement,
partner, funder, mentor and contact and confirm each tab's numbers against the
record. **Company and Client still have no tab** — neither has a record screen to
host one (OPEN-ITEMS item 0).

## [0.186.0] — 2026-07-28

**fix(intake): the Company type stamp writes `cCompanyType` — the field that
actually exists** (closes the standing OPEN-ITEMS drift). The Account entity is
presented as **Company** in the CRM and its type discriminator is
**`cCompanyType`**; the former `cAccountType` has been removed from **both**
instances (probed live 2026-07-28 — prod via the app console, crm-test
directly). All four intake orchestrators wrote `cAccountType`, and EspoCRM
silently ignores unknown attributes, so **every intake-created company has been
landing with no type at all** on both environments. Now:

- **client-intake** and **info-request** write `cCompanyType=["Client"]` (the
  duplicate `cAccountType` line is gone — these two already kept `cCompanyType`
  in sync, so their stamp was the one that still worked).
- **partner** writes `cCompanyType=["Partner"]` — the option the field lacked
  when the partner form was built, which is why that form deliberately left
  `cCompanyType` unset.
- **sponsor** writes `cCompanyType=["Sponsor"]`. The old value `"Donor/Sponsor"`
  **is not an option** and the CRM rejects it outright (verified: the create
  400s, no record made) — so this is a required value change, not a rename.
- `core/schema_contract.py` retargets the drift watch from
  `("Account", "cAccountType")` to `("Account", "cCompanyType")` with
  `["Client", "Partner", "Sponsor"]`. The old entry watched a field that no
  longer exists on either CRM, so it could never have warned about this.

No feature detection: `cCompanyType` is identical on both instances (multiEnum,
`['', 'Client', 'Sponsor', 'Partner', 'Other']`), so a single field name is
correct everywhere. Verified: full suite green (1463 passed), with the
orchestrator payload assertions updated per form; and a live probe against
crm-test created a company at each of the three values and read each back
stored, while `"Donor/Sponsor"` was refused. **Live cleanup:** delete the three
`ZZTEST-COMPANYTYPE …` Accounts in the crm-test UI (`6a682c8b3b6038e12`,
`6a682c8b788683d2e`, `6a682c8bb25b0f76d`) — the intake API user is create-only.

## [0.185.0] — 2026-07-27

**feat: duplicate submissions are held for review, and a client can name the
mentor they want.** Driven by two production incidents in which a client
re-filled the whole intake form a couple of minutes after submitting it.

**What actually happened** (both cases; diagnosed from the durable store):
they were NOT double-clicks. Each was a fresh page load (different
`submission_token`) with *edited* content, and in both the substantive change
was naming a mentor — `vpolunas@flowingrivercs.com` 2026-07-27 ("Requesting to
work with Brad Swimmer…", 2m15s later) and `chris@redhousestudio.net`
2026-07-17 ("Requesting Tony Sacco.", 2m21s later). The form had nowhere to say
that, so people re-submitted to say it in the description. Every existing guard
(in-flight submit lock, disabled button, token idempotency) worked correctly and
none of them could have caught this.

**The damage was worse than redundancy.** Account and Contact deduped fine
(find-or-create), but `CClientProfile` and `CEngagement` were unconditional
creates — and `CClientProfile.linkedCompany` is a **hasOne** link, so the second
profile silently MOVED the company and contact off the first one. On the Maurer
case the engagement staff assigned to Anthony Sacco is the one hanging off the
stripped hub (no company, no contact), while the duplicate they Declined kept
the good links.

Four changes:

- **Near-duplicate hold.** A second submission of the same form from the same
  email within `DUPLICATE_HOLD_SECONDS` (default 86400 — 24h, all five forms) is
  captured durably but NOT delivered: new store status `held_duplicate`, new
  `submission.duplicate_of` column (**Alembic 0024** — pre-deploy migrate)
  recording which earlier submission it appears to duplicate. It waits in
  Submission Admin, where **Approve** delivers it normally (it is a redrive) and
  **Discard** drops it. The visitor is acknowledged exactly as before — from
  their side nothing is wrong. Spam still wins over duplicate; an already-held
  duplicate is not itself a "prior submission", so a third submission is measured
  against the original. Matching is form + email only, deliberately: both real
  cases differed in their free-text answers, so comparing payloads would have
  missed both. **Fails open** — any store error logs a warning and delivers, since
  this guard exists to save cleanup work and must never cost a lead.
  `DUPLICATE_HOLD_SECONDS=0` disables it.
- **One client, one profile hub.** `CClientProfile` is now find-or-create
  (matched on `linkedCompanyId`, null-filling empty fields) instead of an
  unconditional create, so it can never orphan an existing profile again — a real
  bug independent of duplicates, which would also have fired for any returning
  client. A returning client correctly gets a NEW engagement on their EXISTING
  profile. (The hasOne filterability was probe-verified live before relying on it.)
- **Optional "preferred mentor" on the intake form.** A dropdown of mentors who
  are Active + accepting new clients + already listed publicly on the website
  (Doug's ruling), written to the **existing** `CEngagement.requestedMentor` link
  — no CRM build needed. A request, not an assignment: Client Administration
  still makes the actual assignment with its whole side-effect chain. The id is
  verified against the live roster before writing (a spoofed/stale id would make
  EspoCRM reject the whole engagement create), and an unusable one is dropped
  rather than losing the submission. Served by a new public
  `GET /api/client-intake/mentors` — names and ids only, 5-minute in-process
  cache, stale-on-outage, and the field stays HIDDEN unless the roster loads
  non-empty (so the form degrades to exactly its old behavior).
- **Submission Admin** speaks the new word: `Held-Duplicate` in the Intake-status
  column/filter/chips, "Awaiting review" as its Response status, and the
  **Approve** button (rather than "Re-drive") on a held duplicate.

**CRM prerequisite (one enum option, both CRMs):** add `Held-Duplicate` to
`CIntakeSubmission.intakeStatus` — handoff
`cintake-submission-duplicate-status.md`. **Not blocking:** the receipt engine
feature-detects the option and falls back to `Received` (with the full
explanation in `intakeMessage`) until it exists, then activates with no deploy.

Verified: 1463 tests green (30 new); migration 0024 up+down and the whole
duplicate sequence — including the exact Polunas shape — round-tripped against
live local Postgres; the form driven in a real browser (dropdown populates and
submits the id, "No preference" sends null, roster-unavailable leaves the field
hidden with `display:none`, no console errors). **NOT yet driven live.**

## [0.184.2] — 2026-07-27

**fix(ops): the Submission Admin control bar orphaned the "Refresh" button.**
When the control bar wrapped to a second line, the per-button
`.ops__controls .cbm-button { margin-left: auto }` floated *each* action button
right independently — so "Refresh" dropped to its own second line, alone on the
far right (widened selects + the count chips pushed the bar past one line). The
three action buttons (Other correspondence / Sync receipts / Refresh) now ride in
one `.ops__actions` group that carries the `margin-left: auto`, so they stay side
by side and wrap together as a unit. Markup + CSS only; harness-verified (all
three buttons share one row, grouped and right-aligned; console clean).

## [0.184.1] — 2026-07-27

**feat(ops): replying to a Held-Email approves it first (with a confirmation),
+ "Intake status" labels on the detail.** Two follow-ups to 0.184.0:
- **Reply-approves-held-email (Option A).** A submission that arrived by email
  (`info-email`, `held_review`) has no CRM records until it's Approved — but the
  detail's "Reply to the submitter" button let staff email the person while the
  submission stayed **Held-Email** forever (no Contact, no Information Request),
  which breaks the "every business transaction is auditable from the CRM" rule.
  Now, clicking Reply on a Held-Email first shows a **confirmation modal** that
  states the status change and why — *"Sending a reply approves it: the Intake
  status changes from Held-Email to Received, and the CRM records (a Contact and
  an Information Request) are created — because replying to a submitter is a real
  request."* On confirm it **approves (re-drives) the submission, then opens the
  compose**; on Cancel nothing is sent and nothing changes. Approval failure
  keeps the compose closed with a readable notice. (Non-held submissions open the
  compose directly, unchanged.) New lightweight `confirmDialog` helper +
  `.ops__confirm-*` styles.
- **"Intake status" labels.** The detail **Overview** facts rail and the
  **Details** tab now label the processing status **"Intake status"** (was just
  "Status"), matching the new grid column.

Frontend-only; no schema/endpoint change. Verified in the stub-browser harness
(the confirm modal fires only for Held-Email, names the status change, holds the
send until OK, then re-drives once and opens the compose; header badge flips to
Received and the action bar drops Approve/Discard for Close; console clean).

## [0.184.0] — 2026-07-27

**feat(ops): split Submission Admin's blended "State" into Intake status +
Response status, with all-value filters and clickable count chips** (Doug's
review of the intake-receipt redesign). The grid's single derived **State**
column — which mashed together the CRM processing status, the live email reply
state, and a delivery sub-badge — is replaced by **two plainly-separate
columns**:
- **Intake status** — the receipt vocabulary (Received / Completed / Held-Spam /
  Held-Email / Error / Discarded): *what happened to this arrival?*
- **Response status** — *where does the reply conversation stand?* (New → In
  progress → Reply owed / Waiting on them → Responded → Closed; Delivery failed
  on a bounce), derived from the stored `request_status` + `closed_at`, sharpened
  by the live Gmail reply signal (`comms` `_replyState`). **The reply lifecycle
  only applies to a live request** (`LIVE_REQUEST` = a delivered form or an
  *approved* email): a not-yet-triaged **Held-Email** reads **"Awaiting review"**
  (never a reply direction — so the nonsensical "Held-Email + Waiting on them"
  can't occur), and a Held-Spam / Error / Discarded arrival reads **"—"** (no
  conversation). Reply-state probing is likewise skipped for those rows.

The old **Open / Resolved / All** select is gone; the **Response status** filter
carries every value plus an **Open (not closed)** shortcut, and a new **Intake
status** filter carries all six receipt words. All filtering now runs
**client-side** over the loaded rows, so the top-of-page **count chips are
themselves one-click filters** — clicking `Error`, `Held-Email`, `open`,
`resolved`, … applies the filter that produced the count (click again to clear;
`total` clears all), and the matching dropdown stays in step. Frontend-only
(`ops/frontend/app.js` / `index.html` / `styles.css`); no schema, endpoint, or
backend change — the underlying stored fields (`status`, `request_status`,
`resolved_at`/`closed_at`) are unchanged, just presented as two clear axes
instead of one blended one. Verified in the stub-browser harness (both columns'
derivations across held/completed/error/closed rows, all three filters, and
every count-chip filter incl. toggle-off, active-highlight, and select sync; no
console errors). Staff reference updated in `submission-admin.md`.

## [0.183.0] — 2026-07-27

**fix(directory): the all-fields Mentors search returned nothing (0.180.0
regression) — the CRM `where` serializer couldn't encode an OR group.** Doug
reported that on 0.181 searching any term in the Mentors directory found no
results. Root cause: `EspoClient.list` serialized each `where` clause by reading
`clause["attribute"]` unconditionally, but the all-fields search builds an
`{"type": "or", "value": [<contains>, ...]}` **group** clause, which has no
`attribute` — so every search raised `KeyError` before the request left the
app. (The 0.180.0 service tests used a fake client that receives the `where`
list directly, so they never exercised the query-param serialization where the
bug lived.)

- **`core.espo._encode_where_clause`** (new): recursively serializes a `where`
  clause into EspoCRM's bracketed query-param form, so nested `and`/`or` groups
  encode their sub-clauses (`where[i][value][j][type]`, `…[attribute]`, `…
  [value]`). Flat clauses (`contains`/`in`/…) produce byte-for-byte the same
  params as before, so existing filters are unaffected. `EspoClient.list` now
  uses it.
- **Verified live against crm-test**: `contains` works on every field type the
  search includes — varchar, text, enum, AND multiEnum (`areaOfExpertise`
  "Market" matched 3 mentors) — and the full `list_records` path now unions
  correctly ("Market" → expertise/industry, "Bower" → name, "Active" →
  mentorStatus).
- 4 new tests locking in the serialization (flat clause unchanged, indexed
  array value, OR-group recursion, and `EspoClient.list` not raising on a group
  clause). Version-race note: `CHANGELOG.md` is shared with a parallel
  intake-receipt session (0.181.0/0.182.1) — only this fix's hunks are staged.

## [0.182.1] — 2026-07-27

**fix(intake): a deleted Contact no longer blocks a submission's receipt.**
Live-found in the FIRST deployed receipt sweeps (both envs, minutes after the
v0.181.0 deploy): a Completed row whose Contact was later deleted in the CRM
(ZZTEST cleanups, mostly) failed its whole receipt write — EspoCRM rejects any
write carrying a dangling link ("Can't relate with non-existing record") — and
would have re-failed every hourly sweep and tripped the drift alert forever
(crm-test: 2 rows, prod: 11). `core/receipts._prune_dangling_contact` now
verifies the Contact exists (one GET, only on writes that carry one) and
drops the link when it doesn't; the receipt stores with everything else and
subsequent sweeps settle as no-drift. New regression test; 1433 green.

## [0.181.0] — 2026-07-27

**feat(intake): the intake-receipt redesign — the CRM as the single source of
truth for every arrival** (Doug's approved design,
`prds/intake-receipt-redesign-plan.md`; CRM handoff
`cintake-submission-redesign.md`; all three phases in one release).

- **One status vocabulary** — `Received / Completed / Held-Spam / Held-Email /
  Error / Discarded` — spoken identically by the CRM receipt
  (`CIntakeSubmission.intakeStatus`) and every Submission Admin screen. The
  old `reason`+`status` pair is no longer written (fields deleted CRM-side
  after migration); `core/submission_log.py` is retired.
- **A receipt for every arrival, updated as it changes** (`core/receipts.py`,
  the row-driven engine): created at capture — web forms as `Received` (or
  `Held-Spam`, message "The {form} spam trap was triggered"), **info@ emails
  as `Held-Email` immediately at capture** ("All emails need review", the
  email content in `payload` + a Gmail `emailLink`) — and updated on outcome:
  `Completed` links the Contact; `Error` carries a long what-happened-and-
  how-to-fix message (attempts, the CRM's own rejection, records already
  created, tailored fix hints). New app column `crm_receipt_id` (**Alembic
  0023** — pre-deploy migrate) links row ↔ receipt; creates first try to
  ADOPT an existing receipt by token (replays/migration never duplicate).
- **Dispositions are recorded business decisions**: `Discard` now REQUIRES a
  reason (reason-picker popover replaces the two-step button, row + detail;
  bare POSTs 422) and stamps `dispositionedBy/At/Reason` on the receipt (the
  app row closes too — `store.discard(reason=…)`; Re-drive reopens);
  Approve/Re-drive stamp by/at. Only humans ever produce `Discarded`.
- **The guarantee**: `run_receipt_sweep` reconciles every row's receipt
  hourly in the worker (`RECEIPT_RECONCILE_SECONDS`, default 3600) —
  missing → created, stale → updated, matching → untouched; a **"Sync
  receipts"** button in Submission Admin (`POST /ops/api/receipts/sync`)
  runs it on demand; persistent write failures alert admins on the existing
  channel (cooldown-guarded).
- **Vocabulary everywhere** (Phase C): the /ops grid chips, state sub-badges,
  detail Status, and the status filter (labelled "Received — waiting /
  delivering / retrying" etc.) show only the new words; docs updated
  (`submission-admin.md`, `intake-processing-overview.md`, the flow
  diagram's tab 0 is now ONE vocabulary).
- **Migration**: `scripts/migrate_intake_receipts.py` (dry-run default) maps
  reason→intakeStatus, fills message/payload from the old description, and
  back-links receipts to app rows by token. **RUN + GET-VERIFIED on crm-test**
  (57 records, 0 failures — also proving the API user's new edit grant
  there); a live probe verified create + disposition end-to-end (ZZTEST
  receipt `6a66f5b4bbe3805ee` to delete in the UI). **Prod: run the script in
  the deployed console after deploy**, then the handoff §7 live pass, then
  delete `reason`/`status` in Entity Manager (§6).
- Verified: 1428 tests green (24 new in `tests/test_receipts.py` +
  discard-reason coverage); migration 0023 + the new store surface
  round-tripped on live local Postgres (discard-with-reason closes, re-drive
  reopens). Version-race note: parallel sessions share `CHANGELOG.md`,
  `ops/frontend/*`, and `submission-admin.md` — only this feature's hunks
  are staged.

## [0.180.0] — 2026-07-27

**feat(directory): the Mentors directory search matches the whole mentor
record, not just the name** (Doug's request). Typing in the Mentors grid's
search box now finds a mentor by any of their stored text-ish fields — title,
about, areas of expertise, industry experience, CBM email, status, etc. — so a
new mentor can locate colleagues by what they know, not only who they are.

- **`DirectoryConfig.search_all_fields`** (new, `True` for MENTORS only): when
  set, the top-center search box matches ANY stored text-ish field on the
  entity (varchar/text/enum/multiEnum/email/phone/url) instead of just
  `search_attr`. The other directories (Companies/Contacts/Partners) are
  unchanged — still a name search.
- **Searchable fields resolved live from metadata**
  (`directory.service._search_fields`): every field of a searchable type that
  is actually STORED. Non-stored computed/foreign fields (e.g. an
  `availableCapacity` formula) are excluded — a `contains` on one would error
  CRM-side and break the whole search. multiEnum/array fields are stored as
  JSON text, so a `contains` matches a value within them (e.g. "Marketing"
  finds a mentor whose `areaOfExpertise` includes it).
- **`_where`** builds a single `contains` for one field (unchanged fast path)
  or an `or` group of `contains` across all searchable fields otherwise. All
  reads stay ACL-scoped as the signed-in user.
- 3 new tests (mentor multi-field search, non-stored-field exclusion, and that
  Companies still search only the name); full suite green (1422). **NOT yet
  driven live** — after deploy, open `/directory/mentors` and search for an
  expertise/title term and confirm it matches.

## [0.179.0] — 2026-07-26

**feat(portal): birthdays are a CBM-wide moment — every member is greeted, and
everyone else is asked to wish them well** (Doug's follow-up to 0.177.0). Two
changes on top of that release: the greeting is no longer Mentor-Team-only, and
a member signing in on a colleague's birthday now sees
**"Wish &lt;Name&gt; a Happy Birthday!"** with the same fireworks. No CRM
changes, no migration, no new setting.

- **CBM member = their `CMentorProfile`**, whatever team they're on (mentors,
  partner and funder managers, staff) — so the own-birthday greeting now
  reaches all of them. A signed-in user with no member record simply has no own
  greeting; they still see the announcement.
- **One read serves the whole organization.** `portal/birthday.py` was rebuilt
  around a **roster** — all member profiles + their Contacts' `cBirthday`, in
  two CRM calls (`CMentorProfile` list, then ONE batched Contact `in` query) —
  fetched **once per process per hour under the org-wide API key** and cached
  (the directory mentor-availability precedent). Consequences worth stating:
  a portal request now costs **no CRM call at all** (0.177.0 spent up to three
  per sign-in), the answer can't vary with the viewer's ACL, and the per-session
  cache + its `_BIRTHDAY_KEY` are gone. A failed read caches "nobody" for 60s
  rather than the hour, so a CRM blip self-heals quickly.
- **Who is announced vs. who is greeted** — deliberately different: the
  announcement is limited to CURRENT members (`ANNOUNCED_STATUSES` = Active /
  Approved / Provisional / Accepted-Provisional / Paused), so applicants
  (Prospect, Candidate, Under Review) and former members (Resigned, Retired,
  Terminated, Declined, Inactive, Dormant) are never announced as though they
  were still here; but ANY member who can sign in gets their **own** greeting,
  status notwithstanding. You are never asked to wish yourself well — your own
  entry is removed from the announcement list.
- **Only names are exposed** — no birth date, no year, no age — and the roster
  read is metadata-cheap (six attributes per profile, five per contact).
- **The overlay gained a second mode** (`CBMBirthday.celebrate({own, others})`):
  own → "Happy Birthday, Ada!"; announcement → "Wish **Grace Hopper** a Happy
  Birthday!" with the name in gold inside the sentence (built from DOM nodes,
  never markup — names are data). Several people share a day gracefully
  ("Wish A, B and C…"), and when it's your birthday AND a colleague's you get
  your own greeting plus an "Also celebrating today: …" line. Payload key
  changed from `birthday` to **`birthdays` = `{date, own, others}`** (or null).
- 33 tests (13 new; `tests/test_portal_birthday.py` rewritten): the date rule,
  self-exclusion, own-plus-colleague, every non-current status excluded from the
  announcement but still greeted personally, collaborators-shaped assignment,
  members with no linked Contact, the swallowed CRM failure, the keyless deploy,
  and the cache (one read for many viewers; a new day re-reads). Full suite
  green (1419). Both modes driven in a real browser — one, two and three names,
  the also-celebrating line, live sign-in → overlay → home, the once-per-day
  gate, no console errors.
- **NOT yet driven live.** After deploy the check is: a member whose Contact
  `cBirthday` is today signs in (own greeting), and a second member signs in
  (announcement naming the first). Note the roster is cached for up to an hour,
  so a birthday corrected in the CRM shows within the hour, not instantly.

## [0.178.0] — 2026-07-26

**feat(analytics): "Items awaiting processing" ships on the System Analytics
page out of the box** (Doug's ruling — follow-up to 0.176.0, which registered
the metric in the library only). The seeded `system-overview` page gains the
panel (table, width 6, next to "Oldest unassigned engagements";
`analytics/dashboard.py`). Since that page is also the portal-home dashboard,
analytics viewers see the work queue right on the portal too. Note: a
CUSTOMIZED System Analytics page (a DB override created via Manage → Pages →
Edit/customize) keeps its own panel list and won't pick this up — add the
panel there by hand, or Reset the page to default. One new test.

## [0.177.0] — 2026-07-26

**feat(portal): a mentor signing in on their birthday gets fireworks and
"Happy Birthday" before their screen.** No CRM changes, no migration, no new
setting.

- **The date comes from the CRM the mentor already maintains**: their linked
  Contact's **`cBirthday`** — the field they edit themselves in
  `/mentorprofile` under "Personal details". A mentor who has never filled it
  in simply never gets a greeting.
- **`portal/birthday.py`** resolves it entirely server-side from the session's
  user id: own `CMentorProfile` (`resolve_manager_profile` — the Python-side
  `assignedUser` match, never a `where` on `assignedUserId`) → its
  `contactRecordId` → the Contact. Read **as the signed-in user**, so EspoCRM's
  own ACL applies and no record id is ever taken from the client. The day is
  Cleveland's calendar day (`America/New_York`), not the server's UTC day —
  otherwise the greeting would start and end five hours early. A **29 February**
  birthday is greeted on 28 February in common years (the alternative is once
  every four years).
- **Best-effort throughout, by design**: no linked profile, no linked Contact,
  an empty birthday, or ANY CRM failure means "no greeting" and a normal
  sign-in — a birthday must never be able to block the front door. Mentor Team
  only (admins who aren't mentors aren't greeted), and the answer is cached in
  the session under the day's date, so refreshing the portal costs no CRM read
  and the cache lapses on its own at midnight.
- **`portal/frontend/birthday.js`** — a self-contained overlay:
  `CBMBirthday.celebrate({name, onDone})` paints a canvas fireworks display
  (rising shells that burst into drifting, twinkling embers; additive
  compositing, comet trails, the CBM gold in the palette) behind
  "Happy Birthday, {first name}!". Launch speed is DERIVED from each shell's
  target height (`v² = 2·g·rise`) and burst size scales with the window, so the
  display fills a 4K screen instead of fizzling near the taskbar. Dismisses on
  the Continue button, any click, Escape/Enter/Space, or after 9 seconds —
  whichever comes first; `onDone` fires exactly once and the caller continues,
  so a failure here can never strand someone at sign-in.
  **`prefers-reduced-motion`: the same greeting, no animation.**
- **Placed in `enter()`** (`portal/frontend/app.js`) so it precedes BOTH the
  home render and a `?next=` redirect — a mentor signing in on the way to
  Client Management still sees it. Shown **once per birthday per browser**
  (`localStorage`, stamped with the server's Cleveland date, so a refresh, a
  second sign-in, or a traveller's clock can't re-trigger it).
- 20 new tests (`tests/test_portal_birthday.py`): the date rule incl. leap day
  and unusable values, the resolution chain (no profile / no contact /
  collaborators-shaped assignment), the swallowed-CRM-failure contract, the
  mentor-only gate (a non-mentor costs zero CRM calls), and the session cache.
  Full suite green. The overlay was driven in a real browser (fireworks paint,
  dismissal paths, once-per-day gate, reduced-motion variant, no console
  errors).
- **NOT yet driven live** — after deploy, the check is a real mentor whose
  Contact `cBirthday` is today (or temporarily set to today in the CRM) signing
  in at the portal.

## [0.176.0] — 2026-07-26

**feat(portal+analytics): awaiting-processing badges on the portal tiles + an
"Items awaiting processing" analytics panel** (Doug's request — see what needs
attention right from the dashboard). No migration; no CRM changes.

- **One home for the definitions — `core/attention.py`** (shared by both
  surfaces): Client Administration = engagements `engagementStatus=Submitted`;
  Mentor Administration = mentor profiles `mentorStatus=Candidate`; Partner
  Management = partner profiles `partnershipStatus=Candidate`; Funder
  Management = funder profiles with **no Funder Manager assigned**
  (CSponsorProfile has no candidate status — the unmanaged set is the signal);
  Submission Admin = the open admin queue. The store side is the new
  `core/store.OPEN_REVIEW_STATUSES` (open = `closed_at IS NULL` AND status in
  `held_review` / `needs_attention` / `completed` — in-flight worker statuses
  and held_honeypot deliberately excluded) with new `open_review_count()` +
  `list_open_review()` on the submission store (verified against live local
  Postgres: pending doesn't count, completed-but-open does, Close drops it).
- **Portal tile badges**: new `GET /api/portal/attention` computes the counts
  **as the signed-in user** (their CRM ACL = what each app will show them),
  only for the apps their teams entitle them to (admins: all; the ops count
  needs the durable store), concurrently and best-effort — a failing count is
  omitted (no badge), never an error. The portal home badges each app tile
  with its count (shared `badgeTile` helper; the My Email unread badge now
  rides it too; count in the tooltip).
- **Analytics panel**: new built-in **rows** metric `attention_queue` ("Items
  awaiting processing", live, system scope, `analytics/computed.py`) blending
  the four CRM categories with the store's open submissions — oldest waiting
  first across categories, each row **linked to the item**: engagements/
  mentors deep-link their CRM record, partners/funders their app record page
  (`/partnersessions|/sponsorsessions/record/{id}`), submissions the
  `/ops/?submission=` deep link (open-submission rows carry a plain-language
  reason: awaiting approval / delivery failed / reply owed). Each source is
  best-effort (a failing one is logged + skipped; all failing = an
  "unavailable" panel). Not placed on the seeded System Analytics page — add
  it to any page via Manage → Pages (the metric library lists it). The shared
  rows renderer (`frontend/shared/charts.js`) now honors a per-row `href`.
- 11 new tests (`tests/test_attention.py`); full suite green. **Version-race
  note:** a parallel session (portal birthday greeting) shares
  `portal/router.py` + `portal/frontend/app.js` + `CHANGELOG.md` — this
  release stages only its own hunks in those files.
- **Live check after deploy:** sign in to the portal as an admin on crm-test —
  the four tiles show counts matching the apps' own grids; in `/analytics`,
  add "Items awaiting processing" to a page and confirm the links open the
  right item (CRM records, partner/funder record pages, `/ops` deep link).

## [0.175.1] — 2026-07-26

**change(ops): Submission Admin's resolution filter defaults to All** (Doug's
request). The Open / Resolved / All select on the Submission Admin grid opened
on **Open** (the work-queue view), which hid every resolved submission until
you changed the filter — including rows reached from an alert deep link. The
select now lists **All** first and the grid state starts unfiltered; Open and
Resolved remain one click away. Frontend only (`ops/frontend/app.js` initial
`state.resolution`, `ops/frontend/index.html` option order); the staff
reference `submission-admin.md` updated to match.

## [0.175.0] — 2026-07-26

**feat(directory): Mentor Profile page — full-width layout, richer "Get to know
them", + mentoring availability** (Doug's follow-up to v0.172.0). Four changes
to the read-only mentor profile page (`/directory/mentors/record/{id}`):

- **Uses the whole screen.** The page-width cap is gone (per the product rule —
  CBM runs on large monitors); the body is a two-lane grid that widens with the
  window, with a firm ~460px side lane on ≥1500px screens and long-form text
  (about / bio / interests) capped at a readable measure so wide ≠ unreadable.
- **"Get to know them" is easier to read** — the personal facts are now a
  spacious labeled grid (bigger values, real breathing room) instead of the
  cramped right-column rows.
- **City added** to the personal facts, alongside spouse name and birthday
  (month + day only). City = `Contact.addressCity`.
- **Mentoring availability** — a new card shows current openings
  (`maximumClientCapacity` − active clients) with a slot bar, so a browser can
  see whether a mentor is **fully committed** even when still marked
  "accepting". Computed under the **org-wide API key** (a peer mentor can't read
  another's engagements as themselves; the number is a non-sensitive aggregate)
  via the `CMentorProfile.engagements1` reverse link, best-effort — falls back
  to the stated capacity, or hides, when it can't be computed. New
  `directory.service.mentor_availability` + `directory.router._system_client`;
  the profile read now also returns `professional.maxCapacity`, `personal.city`,
  and a router-attached `availability`.

4 new tests; full suite green (1375). Verified in the stub-browser harness at
1920px (full-width grid, availability card + slot bar, personal grid with
city), 1500px (side lane caps), and mobile (single column, no h-overflow).
**NOT yet driven live** — after deploy, confirm the availability number against
a real mentor with active engagements (needs the intake API key's CEngagement
read, which it has).

## [0.174.0] — 2026-07-26

**fix(sessions): adding a CBM contact (co-mentor) to an engagement no longer
403s for non-admin mentors** (Doug's report; caught live in the prod run logs
minutes later).

**Diagnosis.** `POST /CEngagement/6a64edad3c2ef2094/additionalMentors` → **403
`noAccessToForeignRecord`** for `sharon.test@cbmentors.org`. EspoCRM checks
edit on **both** sides of a link, so attaching a co-mentor needs edit on the
OTHER mentor's `CMentorProfile` — and prod's **Mentor Role has
`CMentorProfile.edit = own`** while crm-test has `all`. The two roles were last
modified 2½ minutes apart on **2026-07-16 19:45 / 19:47**: the exception Doug
ruled on 2026-07-15 ("Mentor Role keeps `CMentorProfile` edit=all — required for
co-mentor linking") was applied to crm-test and not to prod. It stayed invisible
because the accounts testing until now (`sharon.rose`, `doug.bower`) are CRM
**admins**, which bypass ACL; the first `type=regular` mentor to try it hit the
wall. Doug's call: fix the CRM now **and** make the app immune to the drift.

- **Narrow, audited escalation** — `sessions.service._link_or_escalate`: the
  co-mentor relate/unrelate runs as the signed-in user **first**, so EspoCRM's
  check on the ENGAGEMENT is still the real authorization gate; **only** a
  `noAccessToForeignRecord` denial (which by definition means the engagement
  half already passed) is retried under the provisioning admin. A denial on the
  engagement itself, or any other error, raises unchanged; with no admin
  credentials configured the original readable 403 is what the user gets, and if
  the admin login fails the USER's error is re-raised (the missing grant is the
  actionable fact). Deliberate trade, stated plainly: this lets a mentor link
  any mentor profile to an engagement they may edit — exactly what `edit=all`
  would allow, but reachable only through this one operation instead of granting
  every mentor edit on every mentor profile.
- **`core/admin_client.py`** — the provisioning-admin login (token cache,
  re-login on expiry, "not configured" answer) extracted from
  `mentoradmin/router.py` and shared. Mentor Admin keeps its own
  `mentor_provision_users` gate on top; the session tools gate on the
  credentials alone.
- **The permission message names what the user picked.** `forbidden_hint` had
  been answering "edit access to the record being linked (the
  “additionalMentors” link)" — developer-speak in a mentor's face. Known links
  now read as their subject: *"your CRM role is missing edit access to the CBM
  member you selected (their mentor profile) — not to the CEngagement"*
  (`_LINK_SUBJECT`, also covering the session-attendee and contact links).
  Unknown links keep the generic wording.

Verified: 1373 tests green (7 new — escalation on a foreign 403 for both
add and remove, no-admin-configured surfaces the original 403, an
engagement-side denial is NEVER escalated, an admin-login failure reports the
user's error, plus the reworded hints). **Not yet deployed.** CRM action
(Doug, in parallel): set prod's Mentor Role `CMentorProfile` edit to **all** to
match crm-test — that unblocks mentors immediately, without waiting for this
deploy.

## [0.173.0] — 2026-07-26

**fix(alerting): a closed failure stops alerting, and the alert says what
failed and links to it** (Doug's report: admin@ kept receiving *"1
submission(s) need attention — delivery to the CRM failed. Review them in the
operations console (/ops)."*).

**Diagnosis (prod, live).** ONE submission was stuck: a **sponsor** application
received 2026-06-30 whose Contact create was rejected by EspoCRM with
`validationFailure {"field":"phoneNumber","type":"valid"}` — the applicant had
typed the junk phone `123123213332`, which passes `core.phone.e164_or_none`
(10–15 digits) but not the CRM's own phone validation. Anita **closed** it in
Submission Admin on 2026-07-25 ("No response needed") — the decision the alert
was asking for — but a submission's machine `status` is deliberately not
human-editable, so it stayed `needs_attention`, the hourly alert never cleared,
and the console's default **Open** filter meant the admin who followed the link
saw nothing to act on. crm-test has no stuck rows; every email came from prod.

Four changes:

- **Alerts count only OPEN failures.** New `metrics()["needsAttentionOpen"]`
  (`needs_attention` rows with no `closed_at`); `run_alert_check` uses it and
  falls back to the raw count on a store that doesn't report it. Closing a
  failed submission now genuinely ends the alert. The `/ops` summary line reads
  the same number, so console and inbox agree.
- **The alert says what needs doing.** Instead of a bare count it now names each
  submission (up to 5): the **form title**, the submitter's email, when it
  arrived ("2026-06-30 17:39 UTC (25 days ago)"), the attempt count, **why it
  failed in plain language** (`validation_message` — "The CRM did not accept the
  save: “Phone Number” has a value the CRM does not accept"), and a **direct
  link** to that submission. It closes with what to do (Re-drive or Close with a
  reason) and the console link. The backlog / stranded / worker-liveness /
  schema-drift alerts gained the environment name and the console link too.
  Detail lookup is best-effort — an alert never fails over its own detail.
- **`?submission=<id>` deep link in Submission Admin.** The alert's link opens
  that submission's detail directly; it fetches by id, so it works even when
  the row is filtered out of the grid (a closed one under the default Open
  filter — exactly the trap above). Needs **`APP_BASE_URL`**, now set on web +
  worker in both overlays (prod → `https://apps.clevelandbusinessmentors.org`)
  and documented in `.env.example`; without it the alert degrades to ids and a
  named page rather than going silent.
- **A CRM-rejected phone no longer sinks the whole submission.** New
  `core.crm_upsert.create_dropping_invalid`: when a create is rejected with
  `validationFailure` `valid`/`pattern` on a **droppable** field
  (`phoneNumber`/`phone` — never the match key, a link, or a discriminator),
  the field is dropped and the create retried once, logging a WARNING; the raw
  value survives in the `CIntakeSubmission` audit log. Wired into
  `find_create_or_fill` (every form's Contact step) and the info-request
  orchestrator's direct Contact / CInformationRequest creates. A `required`
  failure or any other error still raises unchanged. Also new:
  `core.espo.validation_field` (the `(field, rule)` pair `validation_message`
  already parsed).

Verified: 1368 tests green (13 new — alert body/link/closed-row/fallback,
drop-and-retry incl. the identity-field and `required` negatives); the new
`needsAttentionOpen` metric round-tripped against a real local Postgres
(close → count drops, status unchanged); the deep link driven in a browser
harness (closed row opens from `?submission=`, no param = normal dashboard, no
console errors). **Not yet deployed** — the prod alert repeats until this ships
(or the stuck row is discarded).

## [0.172.0] — 2026-07-26

**feat(directory): rich, read-only Mentor Profile page — "get to know your
colleagues"** (Doug's request 2026-07-26: significantly improve the mentor
directory so a new mentor can get to know the other mentors). Clicking a
mentor's **name** in the Mentors directory (`/directory/mentors`) now opens a
new dedicated profile page (`/directory/mentors/record/{id}`, stable named tab
`cbm-mentor-<id>`) instead of jumping to the linked Contact's View Contact page
— which fixes the inconsistency Doug noticed (the row-select preview showed more
than the name-click did, because the name went to the *Contact* record, not the
*mentor*). The new page is a warm, internal, **read-only** view — deliberately
NOT the CRM-layout pop-up and NOT the external public-website look:

- **Hero** — circular photo (or an initials placeholder when none), name,
  headline (`mentorTitle`), and status chips (accepting-new-clients / status /
  type).
- **Professional lane** — a stat strip showing **both** years of service
  ("N years mentoring (since YYYY)" from `mentorStartDate` **and** "N years in
  their field" from `yearsOfExperience`), expertise / industries / preferred
  business stages / languages chips, and the About + professional-background
  narratives (sanitized wysiwyg).
- **Personal lane** ("Get to know them") — **Personal interests**, birthday
  (month + day only), and spouse name.
- **Reach out** — CBM email, personal email, phone, LinkedIn (emails are
  compose links via the shared quick-compose, mailto fallback).

Data comes from `CMentorProfile` + its linked `Contact`; every read runs as the
signed-in user (ACL-enforced), and the Contact read is best-effort (a mentor may
be readable while their Contact is not). **No new CRM field** — the "Personal
interests" text is the existing `CMentorProfile.description` ("Internal CBM
Description"), repurposed per Doug's ruling; **My Profile is where mentors edit
everything** (that field is relabelled "Personal interests" there, with a hint
that it's shown to fellow CBM members). Backend: `directory.config` gains
`mentor_page`; `directory.service.mentor_profile`/`mentor_photo`; the mentors
router gains `GET /profile/{id}` + `GET /photo/{id}`; `core/app.py` serves the
new `mentor.html`. Frontend: new `directory/frontend/mentor.{html,js,css}`; the
grid name-click rewired. 4 new tests; full suite green (1360). Verified in the
stub-browser harness (hero/placeholder, both year stats, chips, sanitized
about/bio, personal card, reach-out with formatted phone; no console errors, no
horizontal overflow). **NOT yet driven live** — after deploy, open a real
mentor from the directory as a Mentor Team member and confirm the photo,
personal fields, and compose links.

## [0.171.0] — 2026-07-26

**feat(analytics): built-in metrics are now Edit/Delete like user metrics**
(Doug: "the admin should be able to edit or delete built-in metrics — they should
not be any different"). The two-tier "Customize / built-in" UX is gone: every
built-in shows plain **Edit** and **Delete**.

- **Edit** a built-in → materializes an editable copy that overrides it (same
  key), opening the normal editor. A **Reset to default** link then reverts it.
- **Delete** a built-in → hidden everywhere (library, pickers, dashboards) via a
  ``source='suppressed'`` marker row (built-ins can't be removed from code; no
  migration — reuses the existing column). **Deleted built-ins list at the bottom
  with a Restore link.** The metric resolver (`_metric_lookup`, viewer + worker)
  and the metric list honor suppression; a page panel whose metric was deleted is
  now **dropped cleanly** instead of showing a broken tile
  (`service.render_page`). New endpoints
  `POST /admin/metrics/{key}/{suppress,restore}`.
- The 3 **operational** built-ins (submissions/queue/contributions) read the app's
  own data and can't be redefined in the visual builder — they show "reads app
  data" instead of Edit, but are still deletable/restorable.
- 3 new tests; full suite green (1356). Guide §5.1 updated.

## [0.170.0] — 2026-07-26

**feat(events): Events & Webinars — Phase 5 (the `/events` staff app)**. Gated
OFF by `EVENTS_ENABLED`; team-gated on `EVENTS_ALLOWED_TEAMS` (Marketing Admin
Team by default, admins pass). No migration.

Before this, creating an event meant hand-editing a `CEvent` in EspoCRM and
remembering to tick `publishToWebsite`. Now it is a workflow.

- **`events/router.py`** — 14 endpoints under `/events/api`, all running **as the
  signed-in user** so EspoCRM enforces their ACL and records them as modifier.
  A CRM 403 is translated by `forbidden_hint` into the exact missing grant
  rather than an opaque 502. Every mutation goes through the standard
  action-log path.
- **Service writes** — `create_event` (with a unique slug), `update_event`
  (whitelisted; backfills a missing slug but **never moves an existing one**, so
  a typo fix can't break links already shared), `set_recording` (validates it
  looks like YouTube), `set_attendance`, `check_in`, `add_registrant`, and
  `field_options` read live from CRM metadata.
- **The field spec IS the whitelist** — a smuggled `zoomWebinarId` or an
  invented attribute never reaches the CRM (tested).
- **Staff-added registrants reuse the public path's Contact rules**, so a
  walk-in at the door becomes a Prospect Contact with a linked registration —
  a lead, not a name on a list. Someone who gives no email is still recorded.
- **Manual attendance stamps `attendanceSource="Manual"`**, which is what will
  stop the automatic Zoom pull (Phase 6) from overwriting a human's correction.
- **Frontend** (`events/frontend/`, vanilla JS, no build step): sortable
  searchable grid with a scope filter (defaults to published, so the grid opens
  on the workshop programme rather than 92 internal calendar rows), detail with
  Overview / Registrants / Check-in tabs, a grouped modal editor driven by the
  field spec, and a check-in view sized for a phone at the door. Buttons are
  never disabled — Zoom-not-configured explains itself on click.
- Portal tile + `/events` alias; `busy.js` loaded first per convention.

**Verified:** 20 new tests (full suite 1354 green) and the whole UI driven in a
browser against crm-test — grid, filter, detail, tabs, and a real walk-in that
was GET-verified in the CRM as a Prospect Contact + Attended registration. All
test records deleted afterwards (back to 92 events / 0 registrations).

**Three defects the browser pass caught that tests did not:**
1. **N+1 on the grid** — it ran one registration query PER EVENT: 98 sequential
   CRM round-trips and a blank page for several seconds. `summaries_for` now
   batches with an `in` filter: **1 query, 0.46s**.
2. **`display:flex` beat the `[hidden]` attribute** on `.ev__panel`, so the
   detail panel rendered on top of the list. Guarded — the third time this
   exact trap has hit this codebase.
3. **The check-in tab reset to Overview after every save**, meaning a re-click
   per person in the queue. `refreshDetail` now preserves the active tab.

## [0.169.0] — 2026-07-26

**fix(analytics): the page editor's panel Remove is now always visible** (Doug:
"each page should be able to remove a metric that was previously added"). Each
panel's ↑ Up / ↓ Down / **✕ Remove** controls moved into an always-visible panel
header (they previously sat in a right-hand column that the wide field grid pushed
off-screen, so Remove needed a horizontal scroll to reach); the fields below now
wrap responsively (`auto-fit` grid). Removing a panel then Save drops that metric
from the page. Frontend-only; harness-verified (3 panels → Remove → 2, correct
one dropped, no console errors).

## [0.168.0] — 2026-07-25

**feat(analytics): built-in dashboards & metrics are now editable — the main
page can be customized** (Doug's request: edit the seeded analytics, add/remove
panels on the first page, and put a new metric on the main page). Built-ins act
as **defaults** that a **Customize** action materializes into an editable DB copy
which **overrides** the built-in (same key); **Reset to default** deletes the copy
to revert.

- **Pages**: a DB page now overrides the built-in of the same key
  (`_all_page_specs` / `_resolve_page` flipped to DB-wins). Composer → Pages shows
  each built-in with **Edit / customize** (`POST /admin/pages/customize/{key}`
  copies its panels into a DB row, idempotent) → opens the page editor pre-loaded,
  so the **System Analytics** dashboard's panels can be added/removed/reordered
  (incl. your own metrics) and the portal-home flag toggled.
- **Metrics**: the 5 CRM built-ins gained `builder_definition`s, so **Customize**
  (`POST /admin/metrics/customize/{key}`) materializes them into editable builder
  metrics. Store/computed built-ins have no builder form → no Customize (still
  placeable). A customized built-in can be **Reset** even while a page uses it (the
  built-in takes over — the delete guard exempts built-in keys).
- List endpoints flag `customizable` / `customized` / `overridesBuiltin`; the
  composer de-dups (a customized built-in shows once, as its DB row).
- `analytics-guide.md` §5.3 documents editing the main dashboard + adding a metric
  to it. 6 new tests; analytics suite green (46).

## [0.167.0] — 2026-07-25

**feat(events): Events & Webinars — Phase 3 (public registration into the CRM)**.
Gated OFF by `EVENTS_ENABLED` + `EVENTS_PUBLIC_API`; no migration. **This is the
phase that ends the lead leak** — today every registrant lands in Zoom and a
Google Sheet and the CRM never hears about them.

- **`forms/event_registration/`** registered as a form kind, so registration
  inherits the whole V2 pipeline for free: durable capture BEFORE any external
  call, idempotency by submission token, retries with backoff, resumable
  delivery, and Submission Admin visibility when something goes wrong.
  Registered as **delivery-only** — the public entry point is
  `POST /api/events/{slug}/register`, which needs the event slug from the URL.
- **`_process_submission`** extracted from `_make_handler` in `core/app.py` so
  the Events register route reuses that machinery instead of reimplementing
  capture, the honeypot, async hand-off and the audit log. Behaviour of the five
  existing forms is unchanged.
- **Pre-flight refusals (EV-14)**: the register endpoint checks the event BEFORE
  capture and returns a readable 409 for unknown/unpublished/cancelled/closed.
  This has to happen up front — with async delivery on, the HTTP response is
  sent long before the orchestrator runs, so a refusal raised at delivery time
  would never reach the visitor. Being **full** is deliberately not a refusal:
  it means waitlisted.
- **The orchestrator's data rules**, each tested: an **existing Contact keeps its
  type** (D-09 — a client or mentor who attends a webinar is never relabelled
  "Prospect"; `cContactType` is excluded from the null-fill); **consent is only
  ever written true** (EV-12 — the opt-in keys are omitted entirely when the box
  is unticked, so a prior opt-out can't be flipped); **one registration per email
  per event** (EV-13 — a repeat submit updates and re-issues rather than
  duplicating); attendance history is never overwritten by a repeat submit.
- **Capacity evaluated at delivery, not accept** (EV-15) — the last seat may have
  gone while the submission sat in the queue. Over capacity ⇒ Waitlisted, and a
  waitlisted person is **never** pushed to Zoom (a join link they can't use would
  be a lie).
- **Self-service cancel (EV-16)** via `POST /api/events/registrations/{token}/cancel`:
  the token is an **HMAC of the registration id** keyed by the app secret
  (`events/tokens.py`) — derived, not stored, so there is no table and no
  expiry to manage, and rotating the secret invalidates every outstanding link.
  Constant-time compare, and every failure mode returns the same message so the
  endpoint can't be used to probe which ids exist. Cancelling frees the seat,
  removes the Zoom registrant, and **promotes the longest-waiting person** off
  the waitlist.
- The dynamic register path is covered by the body cap and per-IP rate limit —
  it would otherwise have been the one public POST with neither.
- `ResumableClient` gained `list`/`get` pass-throughs (naturally idempotent
  reads, like the existing `find_one`).

**Verified:** 34 new tests (full suite 1332 green) and driven **LIVE against
crm-test** end to end: register → Contact created as Prospect with consent, zip
and E.164 phone, plus a linked registration; same email again → updated, same
id, no duplicate; capacity 2 → third person Waitlisted; cancel → seat freed and
the waitlisted person **auto-promoted to Registered**; forged token → 404;
unknown and cancelled events → readable 409s. All test records deleted, no
residue.

**A bug only the live run could find:** `registrationSource` was being written
as `"Website"`, which is not in the CRM enum (the public-channel value is
`"Online"`) — EspoCRM 400s the whole create. Fixed, the real values are now
named in `events/config.py`, and the handoff records it so nobody re-invents
the value. Unit tests with a fake CRM cannot catch enum mismatches; this is
what live verification is for.

## [0.166.0] — 2026-07-25

**feat(analytics): relative-date filters in the metric builder** (Doug's
request — "Count of all sessions created in last 30 days"). The metric
builder's filter operators gain **"in the last…"** and **"older than…"**; the
value becomes a number + a **days / weeks / months** unit. At compute time
`analytics/builder.resolve_filters` turns each into a concrete EspoCRM
`after` / `before` date clause (evaluated then, so a *count* stays a cheap
server-side query and a cached metric's window rolls forward each refresh).
Applies to any date field on a builder metric, all aggregation kinds. The
`after` date filter was verified live against crm-test (30 of 61 CSessions
created after a cutoff, no error). 2 new tests; analytics suite green (43).

## [0.165.0] — 2026-07-25

**feat(events): Events & Webinars — Phase 2 (Zoom client + webinar
provisioning)**. Gated OFF by `ZOOM_EVENTS`; no migration. With it off the
feature still works for in-person events and simply provisions no webinars.

- **`core/zoom.py`** — `ZoomClient` over Server-to-Server OAuth: token cache +
  refresh (and one forced re-auth on a mid-life 401, since a token can be
  revoked server-side), create/patch/cancel webinar, add/cancel registrant, and
  the paged participant report. 429/5xx retried with backoff honouring
  `Retry-After`. The module docstring is the **verified integration contract**
  (the `comms/templates.py` convention) and records the traps: `duration` is
  MINUTES while the CRM stores seconds; `PATCH` answers 204 with no body; the
  `id` in an add-registrant response is the WEBINAR id, not the registrant's;
  and an empty participant report means "not ready yet", never "nobody came".
  Auth errors deliberately never echo the response body, which can carry the
  client id.
- **Zoom's own emails (EV-24)** — confirmation stays **on** (the join link is
  per-registrant, so only Zoom can send it, D-13); reminders and follow-ups are
  turned **off**, because CBM sends branded ones. Leaving both on would send
  every registrant two of everything.
- **`events/zoom_sync.py`** — the decision layer, with the matrix as a **pure
  function** (`decide`) so it is fully testable without a Zoom account: publish →
  create, material edit → patch, cancel → cancel, in-person → skip, unpublished →
  skip unless a staff action forces it, and an existing webinar can be adopted
  by id (EV-23). Only title/time/duration/description count as material —
  patching for a capacity or category tweak is pointless traffic and can make
  Zoom mail every registrant about an "update". Switching an online event to
  in-person **cancels** its webinar, so registrants aren't left holding a link
  to a room nobody will host.
- **Persist-before-anything-else** (the v0.86.0 calendar lesson): the webinar id
  is written to the CRM immediately after creation; if that write fails the
  webinar is deleted rather than orphaned, and if the delete ALSO fails the id
  is reported so it can be cancelled by hand. An unrecorded webinar is invisible
  to the app forever.
- **Best-effort throughout**: the module never raises, so Zoom being down cannot
  undo an event save. Results ride back as `{"ok": …, "action": …}` for the UI.
- **`scripts/probe_zoom.py`** — read-only Phase 0 gate: authenticates, reads the
  host account and its webinar licence/capacity, lists webinars, and reads a
  past participant report — the check most likely to fail, since attendance
  needs a paid plan and the report scope. Exits non-zero with named blockers.
- Settings: `zoom_events`, `zoom_account_id`, `zoom_client_id`,
  `zoom_client_secret` (SECRET), `zoom_host_email` (`zweb@cbmentors.org`),
  `zoom_base_url`, plus `zoom_active`.

**Verified:** 41 new tests (full suite 1296 green) covering the transport
(token caching, forced re-auth, rate-limit and 5xx backoff, transport failure),
the request shapes, the reminder-suppression settings, and the whole decision
matrix including the orphan-prevention paths. **NOT driven against a real Zoom
account** — by design: the Server-to-Server OAuth app does not exist yet. Run
`scripts/probe_zoom.py` first when it does.

## [0.164.0] — 2026-07-25

**feat(events): Events & Webinars — Phase 1 (CRM read layer + public read API)**
(prds/events/CBM_Events_PRD.md, CBM_Events_Implementation_Plan.md). Gated OFF by
`EVENTS_ENABLED` + `EVENTS_PUBLIC_API`; no migration; nothing deploys behaviour
until both flags are set.

The public `/webinars/` page runs today on a Google Apps Script plus a
browser-side YouTube Data API call (key visible in the page source), with
EspoCRM involved at no point — so every registrant is an invisible lead. This
phase puts the data behind our own API, sourced from the CRM.

- **`events/config.py`** — entity/field names, the enum values the code branches
  on, and `EVENT_FIELDS` (one spec = the future editor layout AND the
  server-side write whitelist, the `SESSION_FIELDS`/`CONTRIBUTION_FIELDS`
  pattern). Records the **vocabulary trap**: the website's existing payload uses
  Zoom's language where `topic` means the event TITLE, while `CEvent.topic` is
  the 10-value subject category — so the public payload keeps `topic` = title
  and exposes the category as `category`. Aligning those names would blank every
  title on the live site.
- **`events/service.py`** — the read/derive layer. Every public read goes through
  `_public_where` (`publishToWebsite` true AND not cancelled): `CEvent` doubles
  as the org calendar and holds 92 internal team meetings and session mirrors,
  so that flag is the only thing keeping them off the website. Counts
  (registered/attended/show-rate/seats remaining) are **computed on every read,
  never stored** (the funder-contributions ruling), so they cannot drift.
  Datetimes are parsed as UTC and rendered in America/New_York — the v0.39.2
  lesson, which is what makes the time band read `2:00 PM - 3:30 PM | WEBINAR`
  rather than 4-5 hours out. Slugs with collision suffixes for the per-event
  pages.
- **`events/public.py`** — `GET /api/events/upcoming`, `/recordings?q=&limit=`,
  `/{slug}`. Deliberately shaped to the keys the page already consumes so the
  rendering code ports across with near-zero change. No registrant PII ever
  (EV-82); in-process TTL cache + `Cache-Control` so a traffic burst costs the
  CRM one query; a CRM outage returns a plain 502 that leaks nothing (the
  WordPress plugin serves its cached copy). Router mounted only when both flags
  are on, so an unconfigured deploy exposes nothing.
- **`core/youtube.py`** — video-id parsing and thumbnail URLs derived with **no
  API key and no network call** (`i.ytimg.com` by id), which is what gets the key
  out of the browser (EV-05); plus a small playlist client used only by the
  Phase 6 backfill.
- Settings: `events_enabled`, `events_public_api`, `events_allowed_teams`,
  `events_cache_seconds`, `events_public_base_url`, `youtube_api_key`,
  `youtube_playlist_id`, with `events_active` / `events_public_active`.

**Verified:** 60 new tests (full suite 1255 green), and driven **LIVE against
crm-test** — three real `CEvent` records created via the API (a published
upcoming workshop, a past one with a recording, and an unpublished internal
meeting), then read back through the app: correct Cleveland-local time strings,
the internal meeting absent from the calendar AND 404 on its own slug, recording
search + derived thumbnail working, per-event detail correct. All three test
records deleted afterwards — no residue.

**Phase 2 (Zoom client) is next and needs no new decisions.** The Zoom
Server-to-Server OAuth app is still outstanding, but only the Phase 2 *live*
verification depends on it.

## [0.163.0] — 2026-07-25

**feat(analytics): Analytics platform — Phase D (portal dashboard + computed
metrics + polish) — COMPLETES the plan** (prds/analytics-app-plan.md, Phases
A–D all built). No migration.

- **Portal dashboard**: the system page flagged **portal_dashboard** renders on
  the **portal home** (Doug: full page, not a summary). New self-gating
  `GET /analytics/api/portal` (renders the flagged page the user may view, else
  `available:false`); the portal home fetches it and shows the panels above the
  app tiles (charts assets added to the portal). The page composer gains a "Show
  this dashboard on the portal home" checkbox (system pages).
- **Operational + computed metrics** (`analytics/computed.py`, the app's OWN data,
  not just the CRM): **Submissions received per month** + **Submission queue by
  status** (the durable submission store — new `PostgresStore.submissions_by_month`),
  and **Contributions received per month** (a currency CRM rollup, Received only).
  The engine now threads the submission store into `MetricContext`
  (`render_page(submission_store=…)`, the worker warm-job too).
- **Currency formatting**: `CBMCharts` formats `format:"currency"` values as `$…`
  on stats, series axes/tooltips, and breakdown bars/pie (verified: axis `$0`/
  `$23,900`, stat `$128,500`; non-currency series stay plain).
- 7 new tests (`tests/test_analytics_portal.py`); suite green (1195). **NOT yet
  driven live** — after deploy, the portal home shows the dashboard for analytics
  viewers; the operational metrics need `DATABASE_URL` (the durable store).
- **Remaining (explicitly deferred)**: drill-through (§9), CSV export,
  user-personalized dashboards, scheduled report delivery; deeper cross-source
  blends (intake→first-session latency, email volume per mentor) pending a
  data-model decision on how a submission links to its engagement/sessions.

## [0.162.0] — 2026-07-25

**feat(analytics): Analytics platform — Phase C (record-scoped analytics +
embedded Mentor tab)** (prds/analytics-app-plan.md). Analytics attach to a CRM
record: an author builds a record-scoped metric + page, and it renders as an
**Analytics tab on the mentor record** (`/mentoradmin`), scoped to that mentor.

- **Record context**: a metric declares `applies_to` (record types) + a
  `context_param` (the field that equals the record's id, e.g. `mentorProfileId`);
  the record view injects the current record's id as that filter (the engine's
  `RecordRef` was already wired in Phase A). Record-scoped metrics **always run
  live** (never cached) — they run AS THE USER, ACL-bounded, so a shared
  per-record cache can't leak one viewer's scope to another.
- **Record-render endpoint** `GET /analytics/api/record/{entity}/{id}`: reads the
  parent record **as the user first** (the ACL gate — 403/hide if they can't),
  then renders the record-scoped page(s) for that entity with the record injected.
  Gate is the record ACL + per-panel visibility — **not** the analytics view team,
  so any staffer who can open the record sees its analytics.
- **Authoring**: the metric builder gains an "Applies to" multi-select + a
  record-link-field picker (belongsTo links from metadata); the page composer
  gains a **Scope** selector (System / a record type) that filters the panel
  metric list to metrics valid for that scope. Server validates both.
- **Embedded Mentor tab**: `/mentoradmin` shows an **Analytics** tab (gated on
  `analytics_active`) that fetches the record endpoint and renders panels with the
  shared `CBMCharts`. The panel grid/card styles moved to `frontend/shared/charts.css`
  so any host renders identically (verified standalone).
- 8 new tests (`tests/test_analytics_record.py`); suite green (1188). New
  action-log verbs already in place. **NOT yet driven live** — after deploy: as an
  author, build a mentor-scoped `count` metric (e.g. engagements by `mentorProfileId`)
  → a CMentorProfile page → open a mentor in `/mentoradmin` → the Analytics tab
  shows that mentor's numbers; a staffer who can't read the mentor is denied.
  Follow-ups: extend to CEngagement/Account/Contact/partner/sponsor surfaces;
  drill-through (§9).

## [0.161.0] — 2026-07-25

**feat(analytics): Analytics platform — Phase B (self-serve authoring)**
(prds/analytics-app-plan.md). Admins/authors build metrics and pages in-app —
no deploy. Gated on `ANALYTICS_ADMIN_ALLOWED_TEAMS` (default `Analytics Admin
Team`); needs the analytics database (definitions live there).

- **Definition tables** (Alembic **0022** — pre-deploy migrate):
  `analytics_metric` (the reusable metric library) + `analytics_page` (panels
  stored INLINE as JSON — a deliberate simplification over a separate
  reusable-panel table; metrics are the reusable unit). Store CRUD +
  `metric_key_in_use` (delete guard) on `AnalyticsStore` + `MemoryAnalyticsStore`.
- **Builder metrics** (`analytics/builder.py`): a stored entity + filters +
  aggregation is wrapped as a `MetricSpec` (`builder_spec`) so panels reference
  it by key exactly like a code metric. Aggregations: `count` (cheap list total),
  `sum`/`avg` (numeric field), `group_by` (breakdown), `bucket` (monthly series),
  `list` (rows); the kind derives the result shape. Shared CRM sweep/count + date
  helpers extracted to `analytics/crm.py` (dashboard + builder both use them).
- **Unified resolution**: the viewer merges code-seeded + authored pages and
  code + DB metrics (`render_page` takes a `metric_lookup`); the worker warm-job
  now keeps authored pages' cached metrics fresh too.
- **Authoring endpoints** (`/analytics/api/admin/*`, admin-gated): `entities` +
  metadata-driven `fields` (types/labels/enum options), metric CRUD (server
  derives shape/viz/time-aware; unique-key + code-collision guards; delete
  blocked while a page uses it), `preview` (compute a draft live, no save), page
  CRUD (validates each panel's metric exists + viz compatibility). Every write is
  action-logged (`core/action_log.py` `APP_ANALYTICS`, feature-gated CActionLog).
- **Authoring UI** (`analytics/frontend/`): a **Manage** view (shown to authors)
  with a **metric library** (custom + read-only built-ins, usage counts), a
  **metric builder** modal (record type → measure → field → filters → viz →
  live Preview) and a **page composer** (title/range/team-gate + inline panels
  with per-panel metric/viz/width/visibility, reorderable). Verified in a
  stub-browser harness (builder dynamic fields + live preview render, page
  composer panel rows; fixed a `display:flex`-beats-`[hidden]` field-row bug).
- 12 new tests (`tests/test_analytics_authoring.py`); full suite green (1180).
  **NOT yet driven live** — after deploy (migrate runs 0022): as an Analytics
  Admin Team member, build a `count` metric with Preview, save, compose a page
  with it, and confirm it renders in the viewer against real CRM data.

## [0.160.0] — 2026-07-25

**feat(analytics): Analytics platform — Phase A (flagship system dashboard)**
(prds/analytics-app-plan.md). A new standalone `/analytics` app: a metric
library → panels → pages engine, code-seeded in Phase A with the **System
Analytics** dashboard. Gated OFF by `ANALYTICS_ENABLED` (default false) — inert
on deploy until enabled per env + the `Analytics Admin Team` exists in the CRM.

- **Engine** (`analytics/`): the result-shape taxonomy (`scalar` / `series` /
  `breakdown` / `rows`) ties each metric to one of four panel renderers. Metrics
  are code-registered (`analytics/registry.py` `@metric`), resolved by
  `analytics/service.py` with a hybrid cache — cheap counts run **live** (the
  EspoCRM list `total` envelope), sweeps are **cached**. A metric error degrades
  to an "unavailable" panel, never a 500.
- **Seeded dashboard** (`analytics/dashboard.py`): Total Active Mentors [stat],
  Active Client Engagements [stat], New client engagements per month [series],
  Engagements by status [breakdown], Oldest unassigned engagements [rows] — all
  from EspoCRM under the org-wide API key (system aggregates; the team gate +
  per-panel visibility are the access boundary).
- **App**: mounted at `/analytics` (portal tile "Analytics", alias `/analytics`)
  under `analytics_active`; per-request gate on `ANALYTICS_VIEW_ALLOWED_TEAMS`
  (default `Analytics Admin Team`; admins pass). Endpoints
  `GET /analytics/api/{session,pages,pages/{key}}` + `POST …/pages/{key}/refresh`;
  global time-range selector (last 7d/30d/90d/quarter/YTD/12mo/all) + per-page
  Refresh.
- **Frontend** (`analytics/frontend/`, vanilla JS): the panel grid + the four
  **hand-rolled SVG/HTML renderers** in the shared `frontend/shared/charts.{js,css}`
  (no charting library — §11 decision A). Verified in a stub-browser harness
  (all four shapes + the pie variant, edge-label fix, no console errors).
- **Storage**: `analytics_cache` table (Alembic **0021** — pre-deploy migrate);
  `analytics/store.py` (`AnalyticsStore` + `MemoryAnalyticsStore`). Without
  `DATABASE_URL` the app runs live-only (recompute each view). The metric/panel/
  page **definition** tables are deferred to Phase B (they ship with the
  authoring UI that fills them — Phase A pages/metrics are code-seeded).
- **Worker**: `analytics/refresh.py` warms the system dashboard's cached metrics
  on `ANALYTICS_REFRESH_SECONDS` (default 3600; 0 disables). Inert without a
  store or a real CRM client.
- Config: `analytics_enabled`, `analytics_refresh_seconds`,
  `analytics_default_cache_ttl_seconds`, `analytics_admin_allowed_teams`,
  `analytics_view_allowed_teams`. 14 new tests; full suite green (1182).
  **NOT yet driven live** — after deploy: create `Analytics Admin Team`, set
  `ANALYTICS_ENABLED=true` (web + worker) + run the pre-deploy migrate, then open
  `/analytics` as a member and confirm the five panels against real CRM data.

## [0.159.0] — 2026-07-25

**feat(ops): Email Quality Phase 3 — info@ poller window + Other
correspondence** (§5 of `prds/email-quality-improvement-plan.md`; the plan is
now feature-complete). No migration. NOT yet driven live.

### Fixed
- **The inbound info@ poll no longer misses a burst.** It swept only the
  newest ~100 inbox messages; a busier interval could scroll a new request
  off the page. It now reads a time-bounded window (Gmail `newer_than:Nd`,
  `OPS_INBOUND_WINDOW_DAYS` default 2) and paginates the WHOLE window (25-page
  safety cap, logged if hit). Dedup is unchanged, so re-listing the window
  each cycle stays cheap.

### Added
- **Other correspondence** in Submission Admin (F15): a list of inbound
  info@ threads NOT tied to a submission — replies to notices staff sent as
  info@ (from a record's Communications tab or the quick-compose links),
  which the poller ignores by design so they never became visible in-app.
  A live Gmail read of the shared mailbox: `GET /ops/api/correspondence`
  (non-anchored threads where info@ has both sent and received, newest first,
  a "Reply owed" flag when they spoke last) + `GET /ops/api/correspondence/
  {threadId}` (the cleaned thread). Read + **Reply** in-app — the reply goes
  as info@ and stays on the same Gmail thread (the quick-compose reply path,
  no submission anchor). Nothing stored; shared-mailbox mode only; the button
  appears only when OPS_MAILBOX is configured. Marketing Admin no longer has
  to watch raw Gmail for these. Reused: the conversation message-cleaner
  (factored to `_clean_shared_messages`) and the `msgCard` renderer.

### Config
- `ops_inbound_window_days` (default 2) — the inbound poll's lookback window.

### Verified
- 1154 tests green (new: poller pagination; correspondence list/thread/
  shared-mailbox-required). The Other correspondence view (list → reader →
  reply on the thread, no submissionId) driven in the stub harness with no
  console errors. Also fixed a test-isolation leak the new digest tests
  introduced (get_settings lru_cache not cleared → a later file saw a stray
  DATABASE_URL). **NOT yet driven live** — after deploy to the shared-mailbox
  env, reply to an info@ notice from an external address and confirm it
  appears under Other correspondence, reads, and replies on the same thread.

## [0.158.0] — 2026-07-25

**feat(sessions): auto-maintained "Last Contact Date"** — Doug's follow-up to
the Referred Clients tab. "Last Contact" now reads a dedicated, auto-updated
field instead of the session-date proxy.

- **Fields (already built on the CRM).** `CEngagement` gains a new datetime
  **`lastContactDate`**; partners & funders **reuse** their existing date
  `lastContacted` (no new field there — Doug's ruling). Reference +
  prod-parity checklist: `clastcontactdate-field.md`. New
  `DomainConfig.last_contact_attr` / `last_contact_type` per domain.
- **Auto-update — `service.touch_last_contact`** (advance-only; never moves the
  date backward, never sets a future date; best-effort — a failure never fails
  the operation it rode in on). Two triggers:
  - **Session recorded** — `create_session` / `update_session` advance the field
    to the session's `dateStart` (a future scheduled session is skipped;
    marking it Completed later advances it then).
  - **Outbound email** — a record's Communications-tab send advances the field
    to now after a successful send. Quick-compose / My Email / info@ replies
    aren't tied to one of these records and don't touch it.
- **Shown everywhere (config-driven, no per-field UI code).** Referred Clients
  tab "Last Contact" column now reads `lastContactDate`; the mentor **Client
  Management** grid gains a "Last Contact" column; the engagement **Overview**
  gains a "Last contact" fact (renders "—" when empty). Partner/funder grids +
  Overview already showed "Last Contacted" (v0.154.0). The engagement field is
  **read-only in the app** (excluded from the Details edit form — it's
  auto-maintained); correct it in the EspoCRM UI if ever needed.
- Verified: 7 new `touch_last_contact` tests (advance-only, future-skip, date
  vs datetime, no-op, error-swallow) + the Referred Clients tab test repointed
  at the new field; full suite green (1154).

**NOT yet driven live** — after deploy, on crm-test: record a session on an
engagement and confirm its Last Contact advances; send an email from a partner's
Communications tab and confirm the partner's Last Contacted advances; confirm a
future-scheduled session doesn't advance it. Prod must carry
`CEngagement.lastContactDate`.

## [0.157.0] — 2026-07-25

**feat(comms): Email Quality Phase 2 — forward with attachments + unread
awareness** (§4 of `prds/email-quality-improvement-plan.md`; the plan's four
unread surfaces plus server-side forward and the References chain). No
migration. NOT yet driven live.

### Added
- **Forward carries the original's attachments.** The thread's ↪ Forward
  pre-fills the message's real (non-inline) attachments as removable chips
  (with sizes, against the 20 MB total); the SERVER fetches each file's bytes
  from the source mailbox at send time (service delegation, provenance-logged
  — the View-original path). A chip that can't be fetched **blocks the send**
  (ET-131 — a forward never silently drops the file that was the reason to
  forward). New: `comms.service.list_forward_attachments` /
  `fetch_forward_attachment` (keyed by the stable `part_index`),
  `GET /{slug}/api/records/{id}/communications/{cid}/attachments`, the
  `_resolve_forward_attachments` send pre-pass, and the compose's
  `{forwardCommunicationId, partIndex}` chip (draft-persisted).
- **References header on replies/forwards.** `send_message` builds the
  conversation's RFC-id chain (`_reference_chain`) so non-Gmail clients thread
  the reply too (Gmail already rode In-Reply-To + threadId).
- **Grid unread/awaiting chips** (Client / Partner / Funder Management): a
  per-row blue **"● N unread"** / amber **"● awaiting reply"** chip and an
  **Unread only** filter. `POST /{slug}/api/records/unread` (the frontend
  posts the visible ids, called AFTER render — never blocks the grid; pure
  decoration). New shared primitive `comms.service.record_unread_map`.
- **Portal My Email tile badge**: the tile shows the signed-in user's total
  unread conversation count (`GET /myemail/api/unread-count` →
  `myemail.service.total_unread`; deduped across shared records; fetched after
  the tiles render, absent on any failure).
- **Daily email digest** (worker, `COMMS_DIGEST`, default off): each morning,
  every manager with pending mail gets a summary of their records with unread
  / awaiting-reply conversations, each a deep link. Sent from the shared
  identity (`OPS_MAILBOX` / `OPS_MAILBOX_NAME`) to their `cbmEmail`; **no empty
  digests**. Anchored to `COMMS_DIGEST_HOUR` (default 7) in `COMMS_DIGEST_TZ`
  (default America/New_York), restart-safe (a restart past the hour schedules
  tomorrow). New `comms/digest.py`; needs `APP_BASE_URL` for the deep links.

### Config
- `comms_digest` / `comms_digest_seconds` / `comms_digest_hour` /
  `comms_digest_tz`, and `app_base_url` (the app's public base URL, for digest
  record links — empty renders the digest without hyperlinks).

### Verified
- 1143 tests green (incl. new tests for the References chain, forward-attachment
  resolve/block/list, `record_unread_map`, and the digest send/no-empty/gate).
  Grid chips + Unread-only filter and the full forward-with-attachments flow
  (prefill → remove one → send payload shape) driven in the stub harness with
  no console errors. **NOT yet driven live** — see the plan status header for
  the live checklist (forward a real PDF; grid chips + tile badge as a real
  mentor; turn `COMMS_DIGEST` on + `APP_BASE_URL` and confirm a morning digest).

### Note
- Built alongside the parallel 0.156.0 (Referred Clients tab) release; the two
  touched the same `sessions/frontend/*` + `sessions/router.py` files. HEAD is
  coherent — 0.156.0 committed first, this commit carries only the Phase 2
  delta on those shared files.

## [0.156.0] — 2026-07-25

**feat(partnersessions): Referred Clients tab on the Partner View** — Doug's
request. The partner record detail gains a **Referred Clients** tab (inserted
right after Sessions, partner domain only) listing the client engagements that
name this partner as their **referring partner**
(`CEngagement.referringPartner` → this `CPartnerProfile`, read through the
reverse link `CPartnerProfile.engagements`, verified live 2026-07-25).

The tab mirrors the main-grid look: a **status filter** on the left, a
full-text **search** box in the middle, and a sortable/resizable grid with the
columns Doug specified — **Client Engagement · Date Started · Last Contact ·
Assigned Mentor · Primary Contact · Sessions**. "Last Contact" reads the
engagement's `lastSessionDate` (CEngagement has no dedicated last-contacted
field — its most recent session *is* the last client contact). The assigned
mentor and primary contact cells open the standard read-only pop-ups; an empty
value renders "—". Clicking the **engagement name** opens the engagement in the
**mentor domain's own record page** (`/mentorsessions/record/{id}`) in a stable
per-record window, so re-clicking reuses the tab and that page's single-tab
guard blocks a genuine duplicate ("duplicate tab control").

Gating follows the contributions/discussion precedent: a new
`DomainConfig.referred_clients_link` (`"engagements"` on the partner domain)
drives BOTH the tab insertion in `_detail_tabs` and the
`GET /{slug}/api/records/{id}/referredclients` endpoint registration, so the
mentor/sponsor routers never carry either. Read-only; no CRM changes, no new
migration. New service function `service.list_referred_clients`. Verified: 5 new
tests + the full flow (tab render, filter, search, numeric-aware sort, engagement
link target) in a real browser harness.

**NOT yet driven live** — after deploy, open a real partner with referred
engagements on crm-test/prod and confirm the tab lists them, the filter/search
work, and an engagement name opens the mentor record page.

## [0.155.0] — 2026-07-25

**feat(mentoradmin): assign a mentor to Permission Teams from the Status tab** —
Doug's request. The mentor-detail Status tab gains a **Permission teams**
multi-select (a checkbox grid of every EspoCRM `Team`, the mentor's current
teams checked) with its own **Save teams** button.

Permission Teams live on the mentor's linked **login `User`** (they are the
access-control unit), so the whole feature runs under the **provisioning admin
service account** — regular Mentor-Admin staff tokens can read/write neither
`User` nor `Team`. It is therefore available only where mentor-login
provisioning is configured (`MENTOR_PROVISION_USERS` + `ESPO_PROVISION_*`, on
both prod and crm-test); elsewhere the control shows a note.

- **Backend** (`mentoradmin/service.py`): `list_permission_teams` (admin client;
  `Team` list), `get_mentor_teams` (all teams + the login User's current
  `teamsIds` + `provisioned` flag; the login-User link is read as the staff
  user, teams via the admin client), and `set_mentor_teams` (writes
  `User.teamsIds`, dropping ids not in the live Team list and keeping
  `defaultTeam` consistent — re-pointed to the first selection when the old
  default is no longer a member, cleared when no teams remain). A mentor with no
  login User raises `MentorAdminError` with Doug's exact message,
  *"The Mentor is not Active yet, and so cannot be assigned teams."*
- **Endpoints** (`mentoradmin/router.py`): `GET /mentoradmin/api/mentors/{id}/teams`
  (state for the control; `{available:false}` when provisioning isn't
  configured) and `PUT …/teams` `{teamIds:[…]}` (→ readable 400 when the mentor
  has no login yet). Both use the shared `_provision_factory` admin client via a
  new `_team_admin_client` helper.
- **Frontend** (`mentoradmin/frontend/`): the control is injected at the bottom
  of the Status panel, loaded lazily when the Status tab is first opened. It is
  **always active** even without a login (Doug's ruling, per
  [[buttons-never-disabled-validate-on-click]]) — clicking a team then reverts
  the check and shows the message; **Save teams** does the same. Unsaved team
  changes join the detail view's discard-changes warning. Verified end-to-end in
  a stub-browser harness (control renders with current teams checked, Save sends
  the PUT, no-login revert + message on both toggle and Save; no console
  errors). 13 new tests.

**CRM prerequisite:** none — it uses the existing provisioning admin service
account and the standard `User`/`Team` entities. **Live check after deploy**
(crm-test, then prod): open an Active mentor → Status tab → the mentor's current
teams are checked; toggle + Save teams → GET-verify the login User's
`teamsIds`; open a Candidate mentor with no login → clicking a team shows the
"not Active yet" message and saves nothing.

## [0.154.0] — 2026-07-25

**feat(sessions): Last Contacted grid column + clickable contact name/email on
Partner & Funder Management** — Doug's three follow-up requests, all in the two
non-mentor domains.

1. **Last Contacted column on the partner and funder grids.** A new
   `date`-typed column reads `CPartnerProfile`/`CSponsorProfile.lastContacted`
   (already on both `detail_select`s; added to each `list_select`). On the
   partner grid it sits **between the Partnership status and Company columns**;
   the funder grid has no status column, so it sits **just before Company** (the
   analogous position). Empty on a record → the grid's usual "—". Config-only
   (`sessions/config.py`) — the grid already renders `type="date"` columns.
2. **Contact name is a link to the contact pop-up.** In the Details-tab contacts
   table, each contact's name is now a button that opens the read-only Contact
   peek (`openPeek("Contact", …)`) whenever a Contact id resolves — client rows
   always, CBM rows when the profile's contact resolved. Styled to keep the
   existing bold-navy look with a pointer + hover underline
   (`button.sxd__cnamelink`). Applies to every domain's contacts table (the
   directory-grid convention), which covers the requested partner/funder pages.
3. **Email highlighted as a link.** The contacts-table email cell (already a
   click-to-compose link) is now visibly a link — link-blue + underlined
   (`td.sxd__cemail a`) — so staff know it opens an email. Behavior unchanged
   (record-scoped compose, mailto fallback); frontend/CSS only.

## [0.153.0] — 2026-07-25

**feat(sessions): Partner & Funder Management review pass** — eight items from
Doug's 2026-07-24 walkthrough of the partner app, plus the funder parity each
one implies.

1. **The assigned manager is on the Overview rail.** The grid had a Partner
   Manager column since v0.89.0 but the rail never showed it — the item wasn't
   configured and `partnerManagerName`/`Id` weren't even in the domain's
   `detail_select`. Both domains now carry the fact (Partner Manager / Funder
   Manager), linked to the same `CMentorProfile` pop-up the grid column opens
   (its CBM + personal email rows are compose links).
2. **Sponsor → Funder in this app's own labels** (Doug: the terms are
   interchangeable, funder wins for internal communication). Grid columns
   ("Funder", "Funder Manager"), `parent_label`, the empty state, the notes
   panel ("Funder Notes"), the Details strip title ("Funding"), the profile
   edit group + notes field, and the peek label. **Deliberately unchanged:** the
   CRM entities, the `/sponsorsessions` route, the `Sponsor Session` CSession
   type value, the public "Become a Sponsor" form, Submission Admin's `sponsor`
   form slug, and CRM-derived field labels (they mirror what staff see in
   EspoCRM).
3. **Rail facts no longer vanish when empty.** Agreement date and Last contacted
   were configured but empty on nearly every real partner, so they dropped out
   and read as missing features (the v0.133.0 Referring-partner lesson). Every
   scalar fact on the partner + funder rails is now `always` — an empty slot
   renders "—".
4. **A splitter between Session notes and Discussion.** The Discussion pane
   (v0.142.0) had a fixed track; the Overview grid now has a second draggable,
   keyboard-adjustable handle setting `--ov-right` (measured from the grid's
   right edge). Hidden with the pane, so a domain without Discussion keeps its
   3-column grid.
5. **`partnerEmail` explains itself.** It is an EspoCRM *foreign* field
   (`readOnly: true`) mirroring `primaryPartnercontact.emailAddress`, which is
   why it appears on the Details tab but nowhere in Edit Partnership — it's
   changed by editing the contact. Relabelled "Primary contact email" (per-entity
   `details._FIELD_LABELS`) and rendered as a compose link on both the summary
   strip and the card rows (`display: "email"`, set for any read-only mirror of
   an email address).
6. **Company industry on the rail.** The partner/funder profiles carry no
   industry of their own (Doug's ruling: it belongs to the company), so the rail
   composes an Industry fact from the linked Account's
   industry/sector/subsector, deduped (`DomainConfig.company_industry_fact`,
   `service._fill_company_industry`). Best-effort: no company, an unreadable
   Account, or a failed read just shows "—".
7. **The Account's partner twins are gone from the app.** `cPartnerStatus`,
   `cPartnerContactCadence`, `cPartnerType`, `cPartnershipStartDate` and
   `cPartnershipAgreementDate` duplicated `CPartnerProfile` fields and had
   drifted apart from them in live data (Glide's Account said Monthly, its
   partnership said As-Needed; every Account said `cPartnerStatus=Prospect`
   regardless of the real status). Doug deleted them CRM-side 2026-07-24; the
   Company card's Partnership group is rebuilt down to organization type +
   announcements and the "Cadence … partner contact" view row is removed.
8. **The contacts table fits partners/funders.** Card title from the domain
   ("Partner Contacts" / "Funder Contacts"); the **Role** column (every contact
   has the same relationship to CBM) and the **Agreements** badge (a
   client-intake concept) are dropped on those domains and kept on mentor; the
   record's primary contact carries a gold **Primary** chip and sorts to the
   top; and a **Make primary** row action designates any related contact —
   `POST /{slug}/api/records/{id}/primarycontact` → `service.set_primary_contact`
   (writes the parent's primary-contact FK as the signed-in user, rejects a
   contact that isn't on the record, no-ops when unchanged, stream note +
   `CActionLog` via the new `ACT_PRIMARY_CONTACT_SET`). Registered ONLY where
   the domain owns that link (the contributions/accept precedent — the mentor
   domain's primary contact comes from intake, so the route doesn't exist
   there). One click, no arming: it's non-destructive and instantly reversible.

New `DomainConfig` fields: `contacts_label`, `contacts_show_role`,
`contacts_show_agreements`, `primary_contact_settable`,
`company_industry_fact`; `/session` carries a `contacts` block and
`build_details` carries `primaryContactId`. `details._company_id_attr` moved to
`service.company_id_attr` (one definition, used by both).

23 new tests (1119 green). Verified in the stub-browser harness on the partner
domain: rail (manager, industry, "—" facts), both splitters dragging
independently, the 3-column fallback with Discussion off, the contacts table
(headers, Primary chip + sort, Make primary → POST → chip moves → the Overview's
Primary contact fact follows), the strip's compose link, and the Company card
without the retired cadence row — no console errors. **Not yet driven live**;
the funder domain was verified through config/tests rather than its own harness
pass. **CRM note:** the five Account fields are deleted on crm-test — do the
same on prod (the app change is safe either way, it simply stops showing them).

## [0.152.0] — 2026-07-24

**feat(sessions): click the Overview status badge to change engagement status**
(Doug's request — previously only "Pending Acceptance" could be changed, from
the grid). The Overview "Status" fact (mentor domain) is now a clickable picker:
click the badge → a menu of the live `engagementStatus` options (read from CRM
metadata, so no drift) → pick one → it's written as the signed-in user (ACL
enforced), a stream note stamps the change into history naming the actor, the
badge + everything derived from status refresh, and a success notice shows.
An invalid/stale pick 400s (nothing written); an unchanged pick is a no-op.
Buttons-never-disabled: the picker is always available and reports on click
(a CRM 403 surfaces the readable "ask CBM staff" message).

Backend: `DomainConfig.status_edit_attr` (set to `engagementStatus` on the
mentor domain); `service.status_edit_options` + `service.set_status`;
`GET /{slug}/api/statusoptions` + `POST /{slug}/api/records/{id}/status`;
`/session` carries `statusEdit`; the Overview status item is marked
`statusEdit`. Frontend: `renderValue` makes the marked badge a picker
(`makeStatusEditable` / `openStatusMenu` / `changeStatus`). Registered ONLY
where a domain declares `status_edit_attr` (the accept-endpoint precedent —
partner/sponsor never register it). 5 new tests (154 sessions green); the full
picker loop verified in the stub-browser harness (menu of 8 options, current
marked, pick → POST → badge refresh → notice; no console errors).

Note: the service/router/frontend/test halves shipped in the v0.151.0 commit
(a parallel-session index sweep); this release adds the `config.py` +
`styles.css` halves that activate the feature.

## [0.151.0] — 2026-07-24

**feat(sessions/mentorprofile): mentor-supplied Zoom — a profile preference
uses the mentor's Zoom Personal Meeting room instead of a generated Google
Meet** (Doug's ruling: support the tool the mentor already has; no CBM Zoom
account, no Zoom API). Two NEW feature-detected `CMentorProfile` fields —
`preferredMeetingProvider` (enum `Google Meet` / `Zoom Personal Meeting`,
default Google Meet) + `zoomPersonalLink` (url) — **NOT built in the CRM
yet**; build spec `cmentorprofile-meeting-fields.md` (the `mentorSummary`
precedent: everything below activates on its own once both fields exist, no
deploy needed).

- `/mentorprofile` → Mentoring preferences gains "Preferred meeting service"
  + "Zoom personal meeting link" side by side (both in
  `FEATURE_GATED_FIELDS`; enum options read live from metadata; `makeInput`'s
  url renderer now honors a per-field `placeholder`).
- `sessions/service.default_meeting_link(client, user_id)`: feature-detects
  both fields, resolves the acting user's own profile, and returns the PMI
  link only when the preference is `Zoom Personal Meeting` (verbatim —
  `ZOOM_PMI_PROVIDER`) AND a link is stored; best-effort, any failure = None.
  Served as `defaultMeetingLink` on every session router's `GET /fields`.
- The session editor pre-fills a NEW session's "Video meeting link" with it —
  the user sees exactly what will be used and can clear it to opt back into a
  generated Meet for that one session. No calendar-hook change: a present
  link already means "external link, no Meet" (`gcal._create` `wants_meet`),
  the event carries the Zoom URL, and Fathom's URL-normalized +
  invitee-overlap matching (v0.126.0) already handles reused personal rooms.
- 7 new tests (1091 green): PMI link returned/trimmed, gated off until the
  CRM has the fields, Meet-preference/blank-link/no-profile/failure → None,
  profile-editor gating + smuggle-drop + live options.
- Also this session: `prds/transcription-services-overview.md` — the
  executive overview of note-taker vendor options (Fireflies/Otter/Read/
  tl;dv/Zoom AI Companion/Recall.ai, integration models, tiered-support
  proposal) for Doug's discussion of what CBM should support.

**Live check after the CRM build (crm-test):** set the preference + link in
`/mentorprofile` → New session pre-fills it → save Scheduled → calendar event
carries the Zoom link, no Meet minted; clear-the-link path still creates a
Meet.

## [0.150.2] — 2026-07-24

**fix(sessions): upcoming sessions read distinct from past on the Overview
feed** (Doug's request — future and past session cards weren't distinct
enough). The temporal state was carried only by the card's HEADER band, so
once you were reading the notes body a future card looked identical to a past
one. Moved the signal to the WHOLE card: an upcoming session now gets a
full-height blue accent rail (`--session-future-rail`, 5px) plus a light-blue
wash across the entire card (`--session-card-future-bg` `#eaf3fe`, body
included); past cards stay neutral white with a gray border; a session TODAY
keeps its red band and gains a matching red rail. The card element carries a
`sx__scard--future/--today/--past` class (was header-only). Frontend-only
(`sessions/frontend/app.js` + `styles.css`); verified in a browser harness
(future card blue top-to-bottom, past neutral, today red).

## [0.150.1] — 2026-07-24

**fix(sessions): pasted-image upload was 403'd by the CRM — "Not allowed file
type."** (Doug's live report an hour after 0.150.0 deployed.) EspoCRM
validates an inline attachment by deriving the mime type **from the filename
extension** and requiring it to equal the declared type
(`Tools/Attachment/Checker.php` `checkTypeImage`, read from the prod source) —
and the upload named the file `pasted-image` with no extension, so every paste
failed. `service.upload_inline_image` now always stores the canonical
extension for the content type (`pasted-image` → `pasted-image.png`; a wrong
extension is rebuilt on the stem; `.jpeg` accepted for image/jpeg). 1085 tests
green (1 new covering the four filename cases). The live check from 0.150.0
still stands — this was its first blocker.

## [0.150.0] — 2026-07-24

**feat(sessions): inline images in session notes — pasted images now actually
store** (Doug's follow-up to 0.148.0: "I use tons of products that support
inline images"). Those products upload the image behind the scenes and insert a
reference — never the raw bytes in the text — and EspoCRM's own editor works
exactly that way, so this rides the CRM-native mechanism end-to-end:

- **Paste → CRM attachment.** The shared CBMRichText editor gains an
  `opts.uploadImage(dataUri) → Promise<displayUrl|null>` hook: a pasted/dropped
  image (dimmed while in flight) is uploaded and its base64 swapped for the
  returned URL; no hook / a failed or declined upload = the 0.148.0
  remove-with-notice fallback. `getValue()` never returns a base64 image even
  mid-upload (final guard). The session editors (sessionNotes / nextSteps)
  supply the hook.
- **Stored the EspoCRM-native way.** New `POST /{slug}/api/inlineimages`
  (session tools) creates an EspoCRM Attachment with **`role="Inline
  Attachment"`** bound to `CSession.<field>`
  (`service.upload_inline_image` — image types only, 5 MB cap
  (`INLINE_IMAGE_MAX_MB`), wysiwyg-field whitelist; `EspoClient
  .upload_attachment` gained the `role` param), and the saved HTML carries
  `<img src="?entryPoint=attachment&amp;id=X">` — the exact form EspoCRM's own
  wysiwyg stores. Verified against the EspoCRM 9.x source
  (`FieldProcessing/Wysiwyg/Saver.php`): on record save the CRM scans for that
  pattern and binds each attachment to the session (`relatedId`), so the
  nightly cleanup never collects it, its ACL follows the session, **and the
  image renders in the EspoCRM UI too**.
- **Display via an ACL-gated proxy.** The browser can't reach the CRM, so
  `GET /{slug}/api/attachments/{id}` streams the bytes AS THE SIGNED-IN USER
  (EspoCRM checks access against the related session — a co-mentor sees the
  image iff they can read the session); responses are
  `private, max-age=31536000, immutable` (attachment content is immutable by
  id). The sessions frontend rewrites stored references to the proxy at its
  display choke point (`sanitizeHtml`) — editor, Overview notes feed, session
  view, details — and rewrites back to the stored form on save
  (`inlineImgToDisplay`/`inlineImgToStored`/`storedFormChanges`).
- The 0.148.0 base64 strip + oversize guard stay as the server-side fallback
  for anything that bypasses the hook (legacy editor, stale cached frontend);
  the tiny `?entryPoint` references pass it untouched.

Verified: 1084 tests green (7 new — inline-attachment role/field/size/type
validation, entryPoint refs pass the save strip untouched, upload + fetch
endpoints incl. cache header and readable 400); the editor hook driven in a
real browser harness (no-hook strip, paste → dimmed → swapped to attachment
URL, pre-existing image untouched, in-flight `getValue()` clean, failed upload
removed with its own notice; no console errors). **Live check after deploy
(crm-test as a mentor):** paste an image into session notes → save → image
renders on the Overview feed + session view + in the EspoCRM UI; open the
same session as a co-mentor (image loads) and as a user with no access to the
session (image 403s); confirm the Attachment record shows `relatedId` = the
session after save. Scope note (Doug's ruling): session notes first — the
other wysiwyg surfaces (record notes, mentor bio, details forms) keep the
remove-with-notice behavior until this is proven live.

## [0.149.0] — 2026-07-24

**fix(myemail): "Open … reply there" / record-chip links were 404ing**
(Doug's report — the engagement link at the bottom-left of a My Email thread
showed a raw `{"detail":"Not Found"}`). My Email built its record deep links
with a trailing slash (`/{slug}/record/{id}/`), but the record-page route is
registered without one (`/{slug}/record/{record_id}`), and the `/{slug}`
StaticFiles mount swallowed the trailing-slash path into a 404 before the
slash-redirect could fire. Dropped the trailing slash so the links match the
route — the same no-trailing-slash form the sessions grid and the directory
already use. Frontend-only, `myemail/frontend/app.js` (both the inbox row chip
and the thread-modal footer button). Pre-existing since v0.105.0.

## [0.148.0] — 2026-07-24

**fix(sessions): a pasted image no longer breaks the session save — and save
failures explain themselves** (Doug's report: saving a session with an image
pasted into the notes returned a bare 504). Root cause, diagnosed from the prod
run logs + the prod CRM server log: the Jodit editor embeds a pasted image as a
base64 `data:` URI inside the notes HTML; the resulting text exceeded the CRM's
`session_notes` column (MEDIUMTEXT, 16 MB — MySQL 1406 "Data too long"), EspoCRM
answered a bare HTTP 500, the app relayed it as a raw 502, and the user saw an
unexplained 504. Four layers:

- **Editor (product-wide, `frontend/shared/richtext.js`):** a base64 `data:`
  image appearing in any CBMRichText editor after a user gesture (paste/drop)
  is removed on the spot, with an inline amber notice — "Pasted images can't be
  stored in this text and were removed — attach the image as a file instead
  (e.g. on the Documents tab)." (`opts.imageBlockedMessage` overrides the
  wording.) Insertion-time only: stored content is never altered on load, and
  surrounding pasted text is kept. Covers every app using the shared editor.
- **Server (`sessions/service.py`):** `_strip_embedded_images` removes
  `data:`-URI `<img>` tags from session create/update payloads before the CRM
  call and reports it via the existing save-response `warning` (shown in the
  save notice, naming the field + the Documents tab). After stripping, any text
  field still over `_MAX_TEXT_FIELD_CHARS` (4 M chars — far beyond typed
  content, safely under the column's worst-case byte capacity) raises
  `SessionError` → a readable 400 naming the field, instead of the CRM 500.
- **Router (`sessions/router.py`):** the session create/update endpoints catch
  `SessionError` → 400; and `_crm_failure` maps any CRM **5xx** to a 502 whose
  detail says what's known and what is NOT lost ("the CRM reported an internal
  error… Nothing you typed has been lost — it is still in this editor…"),
  instead of echoing the raw `HTTP 500`.
- **Frontend (`sessions/frontend/app.js`):** a save failure with no readable
  detail (e.g. an edge 504) no longer shows bare "Request failed (NNN)" — the
  message now says the text is kept in the editor + auto-saved as a draft, retry
  is safe, and what to tell CBM staff.

Verified: 1079 tests green (7 new — image strip on create/update with warning,
non-data images untouched, oversize → readable 400, CRM-500 → readable 502,
SessionError → 400); the editor-side strip driven in a real browser harness
(image paste removed + notice; mixed text+image paste keeps the text; no
console errors). The failed prod save (CSession `6a604b7b26efd8e3f`, 04:37 UTC
2026-07-24) was never stored — after deploy, re-save those notes without the
embedded image and upload the image on the Documents tab.

## [0.147.1] — 2026-07-24

**fix(comms): conversation-card spacing + sent-card contrast** (Doug's review of
0.147.0). Received cards sat flush against the page/panel edge — added a 0.6rem
left inset (plus a little right room) so they never touch the edge. Sent cards
used `--cbm-surface`, which is the same colour as the conversation page
background, so they blended in — switched to a warm gold-tinted fill (`#FBF1D9`
with a matching border) that stands out against both a white and a
surface-coloured page and reinforces the gold "sent" rail. Applied in the shared
`conversation.css` (all four viewers) and mirrored in `ops/frontend/styles.css`.
Frontend-only; verified in-browser against a surface-coloured page.

## [0.147.0] — 2026-07-24

**feat(comms): redesigned email-conversation window — one visual language
everywhere** (Doug's request: make a thread easy to read at a glance and show
who initiated each part). Every message used to render as an identical card, so
inbound and outbound were indistinguishable. New shared component
`frontend/shared/conversation.js` (`window.CBMConversation`) +
`conversation.css`, used by all four conversation viewers — directory View
Contact (`directory/frontend/record.js`), the session tools' Communications tab
(`sessions/frontend/app.js`), My Email (`myemail/frontend/app.js`), and
Submission Admin (`ops/frontend/app.js`):

- **Colored direction rail** — blue = received (inbound), gold = sent
  (outbound); outbound messages sit in an indented, subtly tinted right-hand
  lane, so the two directions read as distinct lanes.
- **Initials avatar, colored per person** (stable hash of the email) — a mentor
  and a co-mentor writing on the same thread get different avatar colors,
  fixing the "which of us was talking?" ambiguity the old `from → to` line hid.
- **Labelled pill** — "▼ Received" / "▲ Sent" / "Delivery failed" — so direction
  never relies on color alone (accessible).
- **Recipient on sent messages** ("to X") and a **"X started this conversation"**
  divider above the first message, making who-initiated explicit.
- Bounces keep the distinct red treatment; "View original" / "Open in Gmail"
  links and attachment chips are preserved. Ops keeps its subject +
  expandable-snippet behavior, restyled to the same rail/avatar/badge language.

Frontend-only. Verified against the real shared component in a browser (no
console errors; computed styles confirm the rails, tints, per-person avatar
colors, and outbound indent). Each app's page now loads `/shared/conversation.css`
+ `/shared/conversation.js`. NOT yet driven live — worth one eyeball on a real
thread after deploy.

## [0.146.0] — 2026-07-23

**feat(sessions): no calendar event for past-dated sessions + the grid's
"+ New session" button is now "+ Add session"** (Doug's request). A session
recorded after the fact must not create a Google Calendar event or email
invitations for a meeting that already happened:

- **Server guard** (`sessions/gcal.py`): the event-CREATE branch (new
  session, and the missing-event backfill on update) skips when
  `dateStart` is more than 5 minutes in the past (the grace keeps a
  "starting right now" session eligible), returning
  `calendar: {ok, skipped, past}` — the save itself is untouched. A
  session saved with status **Completed** already never created an event
  (the existing only-Scheduled rule); the docstring now names both rules.
  An EXISTING event still patches/cancels as usual (fixing the real time
  on an already-invited meeting stays possible).
- **Frontend mirror** (`sessions/frontend/app.js`): the pre-save
  "create & send invite?" prompt no longer pops for a new Scheduled
  session whose start is in the past — the server wouldn't create the
  event, so asking about invitations was misleading. New `startsInPast`
  helper next to `parseNaive` (same 5-minute grace).
- **Button rename**: the record detail's "+ New session" button reads
  "+ Add session" (`sessions/frontend/index.html`); the follow-up-failure
  notice's "add it from New Session" reference updated to match.
- Tests: `tests/test_sessions_calendar.py` fixtures now use DYNAMIC
  future stamps (the old fixed 2026-07-20 dates had aged into the past —
  they'd have tripped the new guard, and would rot again); two new tests
  cover the past-date skip on create and on the update backfill. 35
  calendar tests green; full suite 1073 passed.
- Version-race note: the parallel shared-conversation-component session's
  uncommitted hunks in `sessions/frontend/{app.js,index.html}` (the
  CBMConversation swap + conversation.css/js tags) are NOT in this
  commit — staged selectively via `git apply --cached`.

## [0.145.1] — 2026-07-23

**fix(comms): the worker's gmail sync cycle died on the latent circular
import — cycles were failing live.** Caught in the crm-test worker run logs
while activating the v0.145.0 resync ("gmail sync cycle failed: cannot
import name 'MailboxScope' from partially initialized module 'comms.crm'"):
`run_gmail_cycle` imports `comms.summarize` BEFORE `comms.sync`, and
summarize's `from .crm import …` made comms.crm the process's first comms
module — whose module-level `from assignments.service import
assigned_user_id` walks assignments.router → comms.quicksend →
comms.service → comms.sync → back into the half-initialized crm. This is
the same latent cycle CHANGELOG 0.127.0 documented for single-file test
collection, now biting at runtime. Fix: the assignments import in
`comms/crm.py` is LAZY (inside `build_scopes`), which breaks the cycle for
every import order — `pytest tests/test_comms_sync.py` alone now collects
too. **Deploy urgency: with GMAIL_RESYNC set on both workers, no resync
pass can run until this ships.**

## [0.145.0] — 2026-07-23

**feat(comms): internal CBM-to-CBM email now syncs — to the members' own
Contact records** (Doug's follow-up to the View Contact page: "it works great
for emails we have sent to clients, but does not show emails with other
CBMentors… now they make sense because we have a place to view them"). His
rulings: internal conversations link to **member Contacts only, never
records** (the v0.127.0 fix for record-tab noise holds); **mixed client
threads also link** the Contacts of any CBM members on them; **backfill both
envs** from Gmail.

- `build_scopes` builds a shared **member map** (`CMentorProfile.cbmEmail →
  contactRecordId`) carried on every sweep scope; a manager with NO active
  records now sweeps too (their member↔member mail is worth capturing).
- `ingest_message`: an all-internal message ingests when a mapped member
  OTHER than the mailbox owner is on it — linked via the conversation's
  `contacts` many-to-many to every mapped participant's Contact (owner
  included) and to no record; with no mapped counterpart (a note to self,
  an unmapped shared address like info@) it stays skipped, as does
  everything under a scope with no member map (explicit-action scopes are
  unchanged). EVERY ingested message — internal or client — now also links
  its internal participants' member Contacts (`link_records` gained
  `member_contact_ids`, honoring the per-contact excludes, so a View
  Contact page "Remove" survives the sweep).
- Both sides' mailboxes see the same internal message; the rfc-id dedup
  stores it once and the second sweep adds its links + owner stamp.
- Verified: 1071 tests green (5 new in tests/test_comms_sync.py — internal
  ingest + member links, no-counterpart skip, mixed-thread member link,
  contact-exclude durability, member map + recordless-manager scope).
- **Ops after deploy (Doug): one-shot `GMAIL_RESYNC=true` per env** (worker)
  to re-ingest history — including the 373 internal conversations purged
  from prod 2026-07-23, which come back as fresh records linked to member
  Contacts instead of engagements. Remove the flag right after the pass
  (the standing gotcha: while set, every deploy re-reads all mailboxes).

## [0.144.0] — 2026-07-23

**feat(directory): View Contact page — Overview + a contact-scoped
Communications tab** (Doug's request: from the Contacts and Mentors
directories, open a contact in its own tab with an overview and all of MY
conversations with that person, with the engagement tab's create/reply/add
functions scoped to the one contact).

- **Launch (Doug's ruling): the grid NAME click opens the page** in a stable
  named browser tab (`cbm-contact-<id>` — re-clicking reuses it; modifier/
  middle clicks fall through to the real href). The in-page View pop-up +
  preview pane are unchanged, still on the View button. A **Mentors row opens
  its linked contact's page** (`contactRecordId`, now on mentor grid rows via
  `DirectoryConfig.contact_ref_attr`); a mentor with no linked contact gets a
  readable notice (buttons-never-dead rule). Companies/partners unchanged.
- **The page** (`GET /directory/contacts/record/{id}`, the sessions
  record-page pattern in `core/app.py` — base-href injection + no-store;
  registered only for kinds with the new `DirectoryConfig.contact_page`
  flag): its own frontend (`directory/frontend/record.html`/`record.js`/
  `record.css`), single-tab BroadcastChannel guard keyed `contact:<id>`,
  busy.js first, no width caps. **Overview** = the same CRM-layout-driven
  panels as the pop-up (shared renderers extracted to
  `directory/frontend/detail-render.js`, used by both pages). 401 → portal
  with `next` back to the page.
- **Communications tab — ONLY MY CONVERSATIONS (Doug's ruling):** the list
  reads the Contact-side `cConversations` reverse link (probe-verified live
  on crm-test 2026-07-23; `comms.service.list_contact_conversations`) and the
  ROUTER filters to conversations the signed-in user's own mailbox
  participates in (`comms.crm.participants_contain` against
  `resolve_user_mailbox` — server-side: manager roles read CConversation
  broadly, so this filter is the privacy boundary; direct thread opens are
  checked too, a non-participant conversation 404s). No linked CBM mailbox →
  a readable notice, never an error. Unread/awaiting-reply/delivery-failed
  enrichment, thread view (View original + Open in Gmail included),
  reply/reply-all/forward, and the full compose (recipient checklist =
  the contact's addresses, templates — parsed with the contact as the
  `{Parent.*}` context — signature seed, local + template attachments, draft
  persistence keyed `contact:<id>`, write-back retry) are ports of the
  session tools' tab. "Add emails…" attaches a mailbox thread to the
  contact; "Not related — remove" detaches it (two-step).
- **Comms layer parameterized, not forked** (`comms/`): `send_message` /
  `include_thread` accept a pre-built `ref` (new
  `comms.service.contact_ref`) and key their include overrides off
  `(ref.entity, ref.id)` — a contact-scoped send links the conversation to
  the contact via the `contacts` many-to-many and to NO parent record, and
  the contact's own addresses are the unknown-recipient allowlist (the
  compose's unknown panel offers "add this address to the contact" /
  send-anyway — no create-contact branch, that lives on record pages).
  `exclude_conversation("Contact", …)` unrelates the `contacts` link;
  `crm.link_records` now honors per-contact excludes in its contact loop so
  a contact-page Remove survives the background sync re-matching the contact
  through a record scope, and handles Contact refs (contacts link only).
  New endpoints in `directory/comms_router.py` (contacts kind only), riding
  the existing quicksend `/mailbox`/`/emailtemplates`/`/emailwriteback`;
  exclude/include/send/address-add are action-logged (`core/action_log`,
  first use of ACT_EMAIL_SENT/ACT_CONVERSATION_LINKED/REMOVED — sessions
  sends are deliberately not action-logged yet, noted divergence).
  `/session` gains `contactPage` + `commsEnabled`.
- Verified: 1066 tests green (20 new in
  `tests/test_directory_contactpage.py` — participants filter, Contact refs,
  contact-keyed overrides, exclude-durability regression, record route,
  contactId rows); the full loop driven in the stub-browser harness
  (overview, list chips + unread tab count, thread, reply w/ signature+quote,
  template apply incl. leftover-token warning + attachment chip, placeholder
  send-anyway gate, XHR send payload, unknown-recipient add-address flow,
  exclude two-step, mailsearch include, both grids' launch behaviors,
  two-tab blocked view; no console errors). **NOT yet driven live** — see
  the live checklist in CLAUDE.md Current status.

## [0.143.0] — 2026-07-23

**feat(sessions): the create/edit contact form is curated for a fast add**
(Doug's request — "the create contact UI is terrible… allow a user to
quickly add a new contact to a session, partner, funder, etc as fast as
possible"). The Details-tab **Contact** layout was the only entity layout
without `noExtras`, so every field the layout didn't place dumped into a
sprawling "Additional details" pile (Account Role, Opportunity Role, the
three Acceptance Status enums, LinkedIn, Spouse Name, Birthday, Personal
Profile, Suffix, Middle Name, How-heard, Employment Status, Meeting
Preference, Description) plus the three consent checkboxes. Now the layout
is `noExtras` with a lean, packed set — the same treatment every other
entity got (mockup-v4). Frontend-only; the change serves BOTH the "Create
new contact" panel and the row-edit form (they share the layout).
- **Kept (the essentials, two packing bands):** Name (Salutation / First /
  Last / Preferred) · Contact information (Email / Phone / Job title /
  Contact type) · Address · Preferences (Contact via / Notification
  preference / Do not call / Marketing opt-in).
- **Dropped:** the CRM fields this app never uses — Opportunity Role, the
  three Acceptance Status enums, Account Role, plus Spouse Name, Birthday,
  Personal Profile, Suffix, Middle Name, How-heard, Employment Status,
  Meeting Preference, LinkedIn, Description.
- **Removed the consent checkboxes** (Privacy policy / Terms of use / Code
  of conduct accepted): the staffer creating a contact can't accept these
  on the person's behalf, so the boxes don't belong on the form. The
  Client-Contacts table's computed "Agreements" badge is unaffected (it
  reads the stored values directly).
- Verified in the sessions stub harness: the form renders as two compact
  bands (Name | Contact information; Address | Preferences), all 18
  junk/consent fields are gone (17 useful fields remain), and Create
  contact still POSTs only the filled fields to
  `/records/{id}/contacts`.

## [0.142.0] — 2026-07-23

**feat(sessions): Discussion pane on the Partner & Funder Overview**
(Doug's request; decisions settled 2026-07-23 —
`prompts/record-discussion-pane-prompt.md`). The Submission-Admin
Discussion UI is ported onto the Overview tab of Partner Management
(`/partnersessions`) and Funder Management (`/sponsorsessions`) as a fourth
column — **facts rail | Session Notes | Discussion (far right)**. It's a
staff-internal, attributed, timestamped, **append-only** comment stream (no
edit/delete) where a record's managers leave running notes to each other,
separate from the record's own Notes field.
- **Storage:** a NEW generalized `record_comment` Postgres table keyed by
  `(parent_type, parent_id)` (Alembic **0020** — pre-deploy migrate), a
  sibling of `submission_comment`; the existing Submission-Admin comment path
  is untouched. **App-only** — comments are NEVER written to the CRM or shown
  to the partner/funder. `PostgresStore.add_record_comment` /
  `list_record_comments`.
- **Gating:** a per-domain `DomainConfig.discussion_enabled` flag (True on
  partner + sponsor; mentor can be switched on later) gates BOTH the endpoint
  registration and the frontend pane, exactly like `contributions_link` gates
  the contributions routes — the mentor router never registers it. Visibility
  is the domain's existing per-request team gate (team-wide, staff-internal).
- **Endpoints** (registered only when `discussion_enabled`):
  `GET/POST /{slug}/api/records/{parent_id}/comments` — the parent record is
  read AS THE USER first (the ACL gate), comments read/written via the durable
  store; attributed to `userName`/`name` (display name → avatar initials);
  503 when no store is configured. The `GET /records/{parent_id}` detail merges
  a `comments` list best-effort at the ROUTER (the service `get_detail` stays
  pure) — a store failure never fails the detail.
- **Frontend:** a `#discussionPane` column right of the notes; `renderDiscussion`
  (ported `initials`/`avatar` + comment rows + add box) appends on success (no
  refetch — the /ops pattern). `config.discussionEnabled` off, or a detail
  without `comments` (no store), hides the pane and keeps the 3-column grid.
  Press feedback rides the shared `busy.js` (no manual spinner).
- 9 new router/config tests + a live-Postgres `record_comment` round-trip;
  migration 0020 up+down verified; the pane verified in the sessions
  stub-harness with **real computed styles** — 4 grid tracks
  (`340px 6px notes Discussion`), left-to-right order facts→notes→Discussion,
  add-comment POST recorded + appended + trimmed. The harness caught (and the
  fix confirmed) a `display:flex`-beats-`[hidden]` bug on the pane
  (`.sx__ov-discussion[hidden]{display:none!important}`). Full suite green.

## [0.141.0] — 2026-07-23

**feat(sessions): the session editor's time picker shades calendar
conflicts** (Doug's request 2026-07-23). With a date chosen, opening the
Time selector checks the signed-in user's OWN Google calendar and renders
each half-hour slot that overlaps an existing meeting with a light-red
background + a tooltip naming the busy event(s), plus a one-line note in
the popover. **Advisory only:** a shaded slot stays fully selectable — the
user may deliberately double-book and deconflict manually (the ruling).
One shared frontend covers every Create/Edit Session surface (all three
session domains + the dedicated record page); both session-editor datetime
fields (Start and Next session) get the shading, while Details-tab datetime
fields stay plain.
- Backend: new `GET /{slug}/api/calendar/busy?timeMin=&timeMax=[&session=]`
  (UTC stamps, window capped at 8 days) → `sessions.gcal.calendar_busy` →
  the delegated `CalendarClient.list_events` (Calendar `events.list`,
  recurrences expanded — covered by the ALREADY-authorized
  `calendar.events` DWD scope, so no Google-side work) →
  `core.gcalendar.busy_intervals` (skips cancelled / transparent-"free" /
  all-day / user-declined events; `session=` excludes the edited session's
  own event via its stored `googleCalendarEventId`). Rides the existing
  `GCAL_EVENTS` gate; best-effort everywhere — any failure (flag off, no
  service account, no cbmEmail, Google down, bad window) degrades to
  `{"available": false, "busy": []}` and the picker simply shows no
  shading. Never blocks a save.
- Frontend: `makeDateTimeInput` gains an optional busy-fetch hook (marked
  on popover open + on date change while open; stale responses discarded);
  per-day result cache cleared on each editor open; slot buttons get
  `.conflict` (declared before `.sel`, so a selected conflicting slot still
  renders navy).
- 13 new tests (busy_intervals, list_events request shape, calendar_busy
  incl. exclude/degrade paths, router gating). 1046 green.

## [0.140.0] — 2026-07-23

**feat(monitoring): worker-liveness alerting — the dead-worker gap is closed**
(the D4 follow-up; combination ruled by Doug 2026-07-23):
- **In-app:** the WEB process (which survives a dead worker) runs
  `core.monitoring.run_worker_liveness_check` on a timer
  (`WORKER_LIVENESS_CHECK_SECONDS` default 120, 0 disables; gated on a
  durable store + ASYNC_DELIVERY): alerts via the existing email/webhook
  channels when the worker heartbeat is older than
  `WORKER_HEARTBEAT_ALERT_SECONDS` (default 180), with the standard
  cooldown, a one-time recovery all-clear (which also resets the cooldown
  so the next incident alerts immediately), and a boot grace window for a
  never-stamped fresh environment. ALERT_EMAIL_TO/FROM added to the WEB
  component of both overlays (previously worker-only).
- **External:** a DO Uptime check on the prod `/healthz`
  (`cbm-intake-prod-healthz`) with a 2-minute **down** alert emailing
  admin@cbmentors.org — covers the whole-app-down case the in-app watch
  cannot see. (DO uptime checks can't inspect JSON, which is why the
  heartbeat half lives in-app.)
1024 tests green (4 new). Also this day (ops, no code): **D4 prod DB
conversion** (see DEPLOYMENT.md — managed cluster, daily backups verified)
and **espo@ retired** (Doug: CRM-native sends now deliver as info@; the
espo@ group account is deactivated).

## [0.139.0] — 2026-07-22

**feat(scripts): internal-conversation cleanup gains `--delete`** — the prod
report found **373 internal-only conversations / 798 messages** (over half
the Communications data; pre-v0.127.0 sweep residue) plus 48 empty shells,
far beyond UI deletion. `list_internal_conversations.py --delete` removes
each internal-only conversation's CCommunications then the CConversation,
authenticated as the ADMIN provisioning service account
(ESPO_PROVISION_USERNAME/PASSWORD, already in the deployed containers; the
intake API key has no delete grant by design). `--delete-shells` also
removes empty shells older than `--shell-age-days` (default 2 — a fresh
shell may be a send mid-flight). Per-record failures never abort. New
`EspoClient.delete` (admin-credentialed clients only). Report-only remains
the default. Also this session: `repair_outbound_bodies.py --write` RUN on
prod — 1 truncated row repaired (651 already correct; the sole error is the
ZZTEST probe record with no Gmail id).
**RUN ON PROD 2026-07-22 (Doug approved):** `--delete --delete-shells` from
the WEB component's console (the provisioning creds live on web, NOT the
worker) — **373 conversations + 798 messages + 48 shells deleted, zero
failures**; re-scan clean (313 conversations / 720 messages remain, none
internal-only). Note for future runs: the deletion belongs on the web
console; the worker env lacks ESPO_PROVISION_*.

## [0.138.1] — 2026-07-22

**fix(ops): the detail-header action buttons are all the same height.** On the
submission detail page, Re-drive / Approve / Discard used the compact grid
`row-btn` size and a squeezed header wrapped the wider labels, so they didn't
match the Close button. They now render full-size (`big` flag, no `row-btn`) and
the detail-action buttons never wrap (`.ops__detail-actions .cbm-button {
white-space: nowrap }`), so Close / Re-drive / Approve / Discard / Reopen are a
uniform height (verified in the harness — all 46px). Frontend only.

## [0.138.0] — 2026-07-22

**feat(ops): record-creating submissions auto-close as "Process completed".**
Doug's ruling: a client-intake / volunteer / partner / sponsor submission that
delivers its CRM records needs no Submission-Admin action — the downstream
admin team (Client / Partner / Funder Administration) owns it from there. So on
successful delivery those are now **closed automatically** with the system
reason **"Process completed"**, dropping out of the open queue and leaving it to
the info-request / info-email items that actually need a reply
(`core/store.ADMIN_REVIEW_FORMS` = the only forms that stay open;
`autoclose_reason`). The close is written **atomically inside `mark_completed`**
(completed + closed + resolved + `requestStatus="Closed"` + a `closed` activity,
actor "system") on both delivery paths — the async worker and the sync
store path. "Process completed" is deliberately NOT in the manual Close menu
(never a staff disposition); a closed row now shows its **reason** in the grid
State cell (so these read "Process completed", manual ones read their
disposition). **Migration 0019** back-closes the already-delivered
record-creating submissions sitting "completed but open" in the queue (leaves
info-request/info-email and any already-closed row untouched; preserves an
existing resolved stamp). Verified: full suite green (1020; new worker +
pg-store tests) + the atomic auto-close and the 0019 backfill exercised against
live Postgres (volunteer → closed "Process completed", info-request → stays
open). Pre-deploy migrate runs 0019.

## [0.137.0] — 2026-07-22

**feat(ops): Submission Admin becomes a multi-admin review-and-respond
workspace.** Doug's design (elicited this session; plan +
approved rulings in `prds/submission-admin-collaboration-plan.md`): a group
of Marketing-Admin staff share one queue with **no owner** — coordination
comes from *visibility*, not assignment. Four parts:

- **Discussion + Activity, side by side (Overview).** The single `notes`
  blob is replaced by an attributed, timestamped **comment stream**
  (`submission_comment`, migration 0016 — the old notes value is folded in
  as a `legacy` seed comment, no history lost); beside it an automatic
  **activity feed** (`submission_activity`, migration 0017) logging every
  event — submitted / delivered / inbound / comment / reply sent / status
  change / resolved / reopened / closed / redriven / discarded.
- **Presence — the anti-double-reply cue.** The detail page shows who else is
  looking ("Marcus viewed 4 min ago"), and the grid gains a **Last activity —
  who / when** column. Each admin's view is upserted to `submission_presence`
  (migration 0017) and polled every ~20s. `last_activity_at/by` (migration
  0018) is bumped by staff-meaningful events only (never system delivery).
- **Direct send, attributed.** Replies still send as the shared *Cleveland
  Business Mentors* identity, but each send now logs a `reply_sent` activity
  stamped with the admin who sent it (the `_ops_after_send` hook).
- **Derived state + one Close-with-reason.** The grid's old Status / Request /
  Reply columns collapse into a single **State**, derived server-side
  (`store.base_state` + the live reply overlay): Closed · Reply owed · Waiting
  on them · In progress · New (a delivery problem shows as a sub-badge). The
  manual request-status dropdown and the separate Mark-resolved control are
  replaced by **one terminal Close action with a disposition reason**
  (Responded — resolved / Referred / Duplicate / No response needed / Spam)
  that sets closed + resolved + `requestStatus="Closed"` together (with the
  v0.134.0 CRM write-through) so the queue and the CRM never drift; Reopen
  undoes it. A submitter who **replies on the anchored thread after Close**
  auto-reopens the item (the inbound poller, `_reopen_after_close`, fires only
  for a message that arrived after the close).

New endpoints: `POST /ops/api/submissions/{id}/comments`, `/close`, `/reopen`,
`GET …/presence`; the detail GET carries `comments`/`activity`/`viewers`/
`baseState`; the list carries `baseState` + `last_activity_*`. Migrations
0016–0018 (pre-deploy migrate). Verified: full suite green (1017 + new store/
router tests; pg round-trip of comments/activity/close/reopen/presence/
thread-lookup against live Postgres; migration up/down + the notes→comment
fold); the frontend driven in the stub-browser harness (grid state column,
presence line, Discussion + Activity, add-comment, Close popover; no console
errors). Design mockup + plan: `prds/submission-admin-collaboration-plan.md`.
**NOT yet driven live** (deploy runs migrations 0016–0018; then a two-admin
pass: comment, presence, reply attribution, Close-with-reason → CRM
`requestStatus`, auto-reopen on an anchored reply). Staff reference updated in
`submission-admin.md`.

## [0.136.0] — 2026-07-22

**feat(sessions): closing a session books the agreed next session; the grid's
Next Session column stops trusting the stored engagement field.** Doug's
design (from the Calvin Boss ghost-date investigation): the session editor's
"Next session" field captures *what was agreed at the end of a session about
when to meet next* — and closing the session should turn that agreement into
a real booked session, not just a note. All four of his rulings implemented
(trigger, save-time invite prompt, all-contacts attendees, drop the grid
fallback):

- **Auto-created follow-up** (`sessions/service._maybe_create_follow_up`,
  called from `create_session` + `update_session`, all three domains): any
  save that leaves a session **Completed** with a **future** "Next session"
  date creates a new **Scheduled** session on the record at that date/time —
  default one-hour slot, name `YYYY-MM-DD - <record name>`, invited to every
  client contact plus every CBM contact (assigned manager + co-mentors via
  `_cbm_contacts`, the same default-invitee set as a hand-created session).
  Reuses the normal create path, so owner/team stamping, enum sanitizing, and
  the Google Calendar hook all apply; no recursion (the follow-up is
  Scheduled).
- **Guards** (all quiet no-ops): a **past** next date is reference data —
  never booked; a session already at exactly that date/time (any status,
  incl. Cancelled) skips; ANY upcoming Scheduled session on the record skips
  (the next meeting is already on the books — also prevents a later notes
  edit resurrecting an old agreed date after a reschedule). On update the
  rule is payload-gated (fires only when the save touched `status` or
  `nextSessionDateTime`), the engagement-activation pattern. Best-effort:
  a CRM failure never fails the closing save — the response carries
  `followUp:{created:false,error}` and the UI says to add it manually.
- **Save-time invite prompt** (frontend, `gcalEnabled` only): when a save
  will book the follow-up, a confirm asks "Send calendar invitations now?" —
  Send invites / Don't send invites / Keep editing. Declining still creates
  the session (`skipFollowUpInvite` on the session POST/PUT →
  `skip_calendar` on the inner create). The frontend mirrors the server
  guards so the prompt only appears when a booking will actually happen.
  The save notice reports the outcome ("The next session was scheduled for
  …"); an auto-booking is also action-logged (`core/action_log`).
- **Grid: stored `CEngagement.nextSessionDateTime` no longer shows.** The
  Next Session column now derives ONLY from real upcoming Scheduled
  sessions; the stored engagement-level field — hand-editable in the EspoCRM
  UI, which is how a stale July 21 "next session" with no session behind it
  reached the grid (Calvin Boss engagement `6a58730a41bff3de8`, field set by
  hand in the CRM 2026-07-20) — is deliberately discarded. That field stays
  visible read-only on the Details summary strip.

Verified: 1009 tests green (8 new in tests/test_sessions.py: booking with
attendees, notes-only/past-date/upcoming-session/cancelled-at-date guards,
invite decline, create-as-Completed, best-effort failure); full editor flow
driven in the stub harness (prompt wording/buttons, decline → PUT carries
`skipFollowUpInvite:true` + diffed fields only, accept → `false`, save
notice, grid cell blank despite a stored value; no console errors).
**VERIFIED LIVE 2026-07-23** — Doug drove it on the deployed app ("worked
great"): closing a session with a next date booked the follow-up, and the
Calvin Boss ghost date is gone from the grid. Clearing the stored
engagement field in the CRM remains optional cleanup — the grid ignores it.

## [0.135.0] — 2026-07-22

**feat(assignments): Client Administration default status filter = the
action-needed set.** First load of the engagements grid (no `?status=`
params) now filters to **Submitted + Assignment Declined + Assignment
Dormant** — every `engagementStatus` value that requires staff action —
instead of Submitted alone (Doug's request). Server-side default
(`assignments/service.DEFAULT_FILTER_STATUSES`, applied in the router when
no valid statuses arrive), so the frontend adopts it from
`selectedStatuses` with no JS change; the filter's initial summary text
updated to match ("Status: 3 selected"). Explicit status selections behave
exactly as before.

## [0.134.0] — 2026-07-22

**feat(ops): Submission Admin — editable Request status + the complete
submission on the Overview** (Doug's report: "the detail page does not show
all of the fields and we need a way to … set the Response and request
status"; his rulings: app field with CRM write-through, one field where
"Responded" is a status value, all fields as labeled facts).

- **Request status (New / In Progress / Responded / Closed)** — the staff
  work state of the request itself, deliberately the same vocabulary as the
  CRM's `CInformationRequest.requestStatus` (which the app previously set to
  "New" on create and never touched again). New nullable
  `submission.request_status` column (**Alembic 0015** — rides the
  PRE_DEPLOY migrate; NULL reads as "New", so pre-existing rows are
  untouched), `store.set_request_status` (acted_by stamped), and
  `PUT /ops/api/submissions/{id}/requeststatus` (value validated against the
  vocabulary → 422 naming the options). **CRM write-through, best-effort:**
  when the submission's delivery created a `CInformationRequest`
  (`result.informationRequestId`), the same value is written to that
  record's `requestStatus` via the shared API-key client (the API role has
  the edit grant; ops admins' own tokens don't) and the change is recorded
  per the action-history convention (`record_action` — stream note on the
  info-request + CActionLog row, actor named). A CRM failure never loses
  the app-side save — the response carries a readable `crmWarning` the UI
  surfaces. Forms that create no info-request simply keep the app-side
  status.
- **UI:** the detail header gains an always-active **Request status**
  dropdown (saves on change; success notice says when the CRM record was
  updated too) next to Mark resolved; the Overview facts rail shows the
  value; the grid gains a sortable **Request** column (after Status; also
  searchable). Note the machine delivery `status` (completed/pending/…)
  stays non-editable by design — Re-drive/Discard remain its only controls.
- **Overview shows the COMPLETE submission:** after the curated facts,
  every remaining payload field renders as a humanized labeled fact
  (arrays joined, booleans Yes/No, file uploads as "name (N KB)" — never
  base64; internal fields hidden: honeypot `company_url`,
  `submission_token`, `gmail_thread_id`; empties skipped). Raw JSON stays
  on the Details tab as the technical view.
- Verified: 1000 tests green (18 new — router validation/write-through/
  failure-keeps-save + the store round-trip); migration 0015 applied and
  round-tripped on live local Postgres; the whole flow driven in the stub
  harness (grid column, select → PUT → notice + fact + grid row update,
  volunteer detail rendering all 25 fields with the resume summarized;
  no console errors). NOT yet driven live — after deploy, flip a real
  info-request's status and confirm the CRM record + stream note.

## [0.133.0] — 2026-07-22

**feat(sessions): the engagement's Referring partner is visible AND settable
in the app** (Doug's report: the Overview's partner fact "disappeared" and
Details had nowhere to select one). Investigation found no regression — the
Overview drops empty facts by design (only 4 of 37 crm-test engagements have
a partner linked), and the app NEVER had a partner selector: link-type fields
were excluded from the metadata-driven Details forms, and nothing in the app
writes `referringPartnerId` (the values on record were set in the EspoCRM
UI). Two changes close it:

- **The Overview "Referring partner" fact always renders** on engagements —
  "—" when unlinked (`OverviewItem.always`, mentor domain) — so the slot
  stays discoverable instead of silently vanishing.
- **Curated link-field pickers in Details**
  (`sessions/details.py:_ENTITY_LINK_FIELDS` — the app's first Details link
  editor): the Engagement strip's edit form gains a "Referring partner"
  select over the CPartnerProfiles the user can read (`linkOptions` on the
  details payload, alphabetical, best-effort — a forbidden partner list just
  renders the field read-only). Feature-detected from metadata (present only
  when the CRM has the link); the stored value renders selected even when
  it's outside the option list; the blank option clears the link (explicit
  `null`); writes go through the existing whitelisted
  `PUT /details/CEngagement/{id}` as the signed-in user; the summary strip
  shows the linked partner's name.

Verified: 997 tests green (8 new in `tests/test_details_linkfields.py`);
full loop driven in the stub harness (always-"—" fact, picker options,
"1 field changed" diff → PUT `{referringPartnerId}`, strip + Overview
refresh with the partner peek, clear-to-null; no console errors). Live
check: pick a partner on a real engagement as a mentor — the write needs
the role's CEngagement edit (the same grant the status/notes edits use).

## [0.132.1] — 2026-07-22

**Two fixes found by the crm-test live verification of 0.132.0** (both were
invisible to the harness because they only show against the real Gmail/CRM):

- **Bounces on stored conversations survive triage.** The junk filter drops
  mailer-daemon/DSN mail before storage, so a bounce never reached a record
  thread and the §3.4 red card/chip could never fire (the plan's premise
  that "the sync ingests bounces as ordinary replies" was wrong). A bounce
  that thread-follows a STORED conversation — the fate of our own sent
  message — is now exempt from the junk drop; a bounce with no stored
  thread behind it stays junk.
- **The unread/awaiting-reply enrichment pages at EspoCRM's 200 cap.** The
  batched newest-message query asked for maxSize=400; EspoCRM hard-caps
  list pages at 200 and 403s the call, and the decoration contract
  swallowed it — so the **awaiting-reply chip (v0.105/v0.108) had never
  worked in production** ("awaiting-reply enrichment failed: HTTP 403 [Max
  size should not exceed 200]" in the crm-test run logs), and the new
  bounce chip failed identically. Now newest-first pages of 200 (bounded),
  stopping once every listed conversation has its newest message.

Also this session: `scripts/repair_outbound_bodies.py` run on crm-test
(dry-run eyeballed → `--write`: 4 truncated outbound bodies repaired, 0
errors; PROD run still pending), and the §3.5 live checks that don't need
these fixes passed on the deployed 0.132.0 — see the plan's status header.
989 tests green.

## [0.132.0] — 2026-07-22

**feat(comms): Email Quality Phase 1 — never lose information**
(`prds/email-quality-improvement-plan.md` §3, Doug's 2026-07-21 rulings).
Four pieces, all riding existing Google scopes and CRM schema (no new
grants, no entity changes; one Alembic migration — **0014**, pre-deploy
migrate required):

- **Inbound attachments auto-file to the record Documents tab (§3.1).**
  `parse_message` now collects attachment parts (`GmailAttachment`;
  `GmailClient.get_attachment` fetches bytes via `gmail.readonly`). REAL
  attachments only (Content-Disposition: attachment — inline/cid signature
  images never file, per the ruling); inbound messages only. The sync's
  ingest files each qualifying attachment onto every record the
  conversation links to (all three domains), through the existing documents
  pipeline (`comms/attachments.py` → `docs.service.upload_document`) under
  the **service identity**, docType **"Email attachment"** (accepted by the
  pipeline, never shown in the upload picker), `uploaded_by` = the source
  mailbox. **Dedup per record by SHA-256**: `app_document.content_sha256`
  (now computed for ALL uploads, user uploads included) — a five-reply
  thread re-attaching the same PDF stores it once (`duplicate` ledger row
  pointing at the existing document). New **`comm_attachment`** ledger
  (PK: rfc id + part + record) = the thread-view chip source AND the retry
  ledger: a failure marks the row `failed` and later passes re-attempt it
  (sweep bounded to 25/pass, give-up WARN after 10 attempts); over-cap
  files mark `too_large` without fetching. Best-effort throughout — filing
  never fails message ingest. Gated by GMAIL_SYNC + GDRIVE_DOCS +
  DATABASE_URL + GDRIVE_SHARED_DRIVE_ID + **GDRIVE_IDENTITY=service** (all
  already set on both deployed envs). **Thread-view chips**: each message
  renders its attachments — filed/duplicate chips open the record's
  document via the existing content proxy; too_large/failed chips say so
  and point at View original. Backfill for historical mail:
  `scripts/backfill_email_attachments.py` (dry-run default, `--write`
  applies; run per env from the worker console AFTER the feature is
  verified live).
- **"View original" in-app (§3.2).** New
  `GET /{slug}/api/communications/{id}/original` (+ `…/original/cid/{cid}`
  for inline images): the stored CCommunication is read AS THE SIGNED-IN
  USER (the same ACL gate as the thread read), then the complete original
  is fetched from the SOURCE mailbox under the service delegation — any
  viewer entitled to the record sees the full message, real formatting and
  inline images intact (`sanitize_original_html`: scripts/handlers/js-URLs
  stripped, formatting kept, `cid:` refs rewritten to the companion
  endpoint). Renders in the conversation modal inside a sandboxed iframe
  (styles isolated, scripts blocked) with a Back button. Every access is
  provenance-logged (mailbox, message, acting user). Message deleted in
  Gmail → readable 404. This is the systemic answer to over-stripping: the
  cleaner's placeholder now reads "(no new text — use View original…)".
- **"Open in Gmail" fixed (§3.3).** The link now searches the VIEWER'S own
  mailbox by RFC Message-ID
  (`…/mail/u/<viewer cbmEmail>/#search/rfc822msgid:<id>`) — the old link
  used the sync's source mailbox + a Gmail message id, which is
  mailbox-specific, so it failed for everyone but that mailbox's owner.
  Non-participants get an empty search; the tooltip points at View
  original as the guaranteed path.
- **Bounce visibility in record threads (§3.4, closes F14).** The v0.130.0
  /ops treatment extended to the record surfaces, classified at
  render/enrichment time from stored fields (self-heals on deploy, no data
  migration): thread view renders a bounce as a red "Delivery failed" card
  (Reply no longer targets mailer-daemon); `enrich_conversation_rows`
  reports a bounce-terminated thread as **`bounced`** — a red "✕ delivery
  failed" chip on the Communications conversation list AND My Email rows —
  instead of unread/awaiting-reply.

982 tests green (24 new: `tests/test_email_attachments.py` + endpoint
coverage in test_comms_endpoints). Migration 0014 + the ledger/dedup store
surface round-tripped on live local Postgres; both frontends
(sessions record page + My Email) driven end-to-end in the stub harness —
chips, bounce cards/chips, View original incl. Back, the new Gmail href,
`?parentId` scoping — no console errors. **NOT yet driven live** — the
§3.5 live verification (real PDF + signature-logo email → files once, logo
doesn't; duplicate re-attach; View original for mentor AND co-mentor;
viewer-mailbox Gmail link; a real bounce) is the next step, along with the
still-pending `scripts/repair_outbound_bodies.py` run per env (v0.125.0).

## [0.131.0] — 2026-07-21

**feat(comms): shared-identity display name is "Cleveland Business Mentors"**
(Doug's ruling: new contacts don't know the CBM acronym, and the full name
is more professional). `OPS_MAILBOX_NAME` default changed from "CBM Info" —
no overlay sets it, so the new default takes effect on deploy for every
shared-identity surface (/ops replies, assignments/mentoradmin
quick-compose, the compose From line). The info-email form kind's display
title follows ("Email to Cleveland Business Mentors"). User-facing docs
(email-executive-summary / email-management / submission-admin /
submission-email-flow) updated. 967 tests green.
**Doug-side:** the PROD CRM's Outbound Emails From Name reads "Cleveland
Business Mentoring" (with -ing) — fix to "Cleveland Business Mentors" in
Administration → Outbound Emails so CRM-native sends match (crm-test is
already correct).

## [0.130.0] — 2026-07-21

**feat(ops): bounce visibility — a failed delivery is never silent again**
(the info@ rollout plan's Phase 4 follow-up; closes the gap behind the
2026-07-21 allen.ingram incident, where a bounced /ops reply looked sent
and nobody learned otherwise). New `core.gmail.looks_like_bounce`
(mailer-daemon/postmaster sender, DSN-style subjects — sender is the
strong signal, subjects catch odd MTAs; a rare cosmetic false positive
beats a missed bounce). Wired into both /ops surfaces:
- **Conversation view:** a bounce message (they thread with the original
  send, so the anchored-thread fetch already receives them) is marked
  `bounce: true` and renders as a red "Delivery failed" card with a
  plain-language note (check the address for typos; open the notice for
  the mail system's reason) instead of an ordinary received message.
- **Awaiting-reply column:** when the newest message on a submission's
  threads is a bounce, the state is **`bounced`** — a red "✕ delivery
  failed" chip — instead of masquerading as "reply owed" (or worse,
  the send counting as "waiting on them"). Both shared and legacy modes.
967 tests green (3 new).

## [0.129.0] — 2026-07-21

**feat(comms): Client Administration + Mentor Administration quick-compose
sends as the shared info@ identity** (info@ rollout Phase 2, Doug's ruling
2026-07-21 — `prds/info-mailbox-rollout-plan.md`). The ops
shared-mailbox resolver is promoted to `comms.quicksend.shared_staff_mailbox`
(reads `OPS_MAILBOX`/`OPS_MAILBOX_NAME`) and passed to `register_quicksend`
on the assignments + mentoradmin routers; /ops now imports the same helper.
With `OPS_MAILBOX` set, those apps' composes (incl. the MentorAssignmentNotice
flow) go out as "CBM Info <info@cbmentors.org>" with no personal signature;
unset = the per-user cbmEmail behavior, unchanged. The **session tools stay
per-user by design** (mentor↔client relationship mail comes from a person) —
covered by a regression test. The compose dialog's From line shows the display
name ("CBM Info (info@cbmentors.org)") when a shared identity is active
(`quickmail.js` `fromDisplay`). 964 tests green (3 new).
Consequence (accepted in the plan): replies to these notices land in the
info@ Gmail inbox — not /ops (outbound-initiated threads are skipped by
inbound capture) and not the personal-mailbox sync — the Marketing Admin
Team watches that inbox.

## [0.128.0] — 2026-07-21

**fix(espo): error messages carry EspoCRM's X-Status-Reason header.** EspoCRM
puts the human reason for many 4xx denials in the `X-Status-Reason` response
HEADER with an empty body, so `EspoError` messages read as a bare
"HTTP 403" — which cost a live diagnosis round-trip during the info@ rollout
(the Email write-back 403 was actually the `CheckFromAddress` hook's
"Not allowed 'from' address.", visible only in the CRM server log). New
`core.espo.http_error_detail(resp)` formats `HTTP <status> [<reason>] <body>`
and every raise site uses it; `validation_message`/`is_forbidden`/
`forbidden_hint` parsing unaffected (op prefix + first HTTP code unchanged).
960 tests green (1 new).
- **Rollout finding recorded in `prds/info-mailbox-rollout-plan.md`:** the
  shared-mailbox Email write-back (`from: info@`) requires info@ to be the
  CRM's SHARED system outbound address (or a shared Group Email Account) —
  fix is Administration → Outbound Emails → From Address = info@ (which also
  retires espo@ for CRM-native sends, most of Phase 3).

## [0.127.0] — 2026-07-21

**fix(comms): the Gmail sweep no longer ingests internal cbmentor↔cbmentor
mail** (Doug's ruling: the sync exists for mentor↔client correspondence —
staff-to-staff email is useless in the CRM). Root cause of the noise: some
mentors' own Contact records (with @cbmentors.org addresses) are linked to
engagements as contacts, so those addresses entered the match scope and
EVERY mentor's sweep ingested all their internal mail with those people.
Two layers, driven by the new **`COMMS_INTERNAL_DOMAINS`** setting (default
`cbmentors.org`, comma-separated):
- **Scope filter** (`comms/crm.py:build_scopes`): contact addresses at an
  internal domain never enter a record's match scope (so the address-book
  backfill queries don't fetch internal mail and history-feed candidates
  don't match on it); a record whose only contacts are internal contributes
  no scope at all.
- **Ingest guard** (`comms/sync.py:ingest_message`): a message whose EVERY
  participant (From/To/Cc) is at an internal domain is never auto-stored —
  covers thread-following, so an internal-only reply on a stored client
  thread stays out. Any external participant ⇒ normal ingest.
Explicit user actions are exempt (their scopes carry no internal_domains):
the record-page compose write-through and "Add emails" thread include still
store deliberate internal sends on the record. Already-stored internal
conversations are NOT auto-deleted (the API user can't delete) — the new
READ-ONLY **`scripts/list_internal_conversations.py`** lists the cleanup
candidates (every conversation whose messages' From/To/Cc are all at an
internal domain — subject, message count, date span, addresses, direct CRM
link; empty shells reported separately) for deletion in the EspoCRM UI
(delete the conversation's CCommunications too — they don't cascade).
Verified live against crm-test. 960 tests green (3 new).
Note: `tests/test_comms_sync.py` fails COLLECTION when run as a single
file (pre-existing latent circular import comms.crm → assignments →
comms.quicksend → comms.service → comms.sync; full-suite runs import
assignments first and are unaffected) — verified present on the parent
commit, not introduced here.

## [0.126.0] — 2026-07-21

**fix(comms): sent emails no longer look cut off — outbound messages keep
everything the author wrote.** Doug's report (example: Douglas Bower →
mindy@mindybower.com, 2026-07-17): the Communications viewer renders the
stored `bodyCleaned`, and at ingest OUTBOUND messages were run through the
same aggressive inbound signature-stripping heuristics as received mail.
Reproduced three truncation modes on realistic app-composed bodies:
- an early "Thanks," / "Best," line deleted every paragraph after it
  (`_strip_signature_block` — its has-real-sentences guard also fails on
  lines starting with "I …", since `_NAME_LINE`-style regexes require a
  lowercase run after the capital);
- introducing a person ("Jane Smith / Marketing Consultant / jane@…")
  truncated the rest of the message (`_strip_standalone_signature`);
- even a normal sign-off + signature was removed, so sent mail read as
  chopped mid-thought.
Fix: `clean_email(..., outbound=True)` — for messages OUR user wrote (app
compose write-through, their own mailbox's sent copies in the sync, /ops
shared-mailbox sent messages) only the **quoted reply history** is still
removed (quotequail + quote containers + "On … wrote:" / `>`-tails; Doug's
2026-07-11 new-text-only ruling holds); the signature/valediction/
boilerplate heuristics are skipped entirely, incl. the structural
`gmail_signature` removal and the text-search unsubscribe cutoff (both can
eat authored content; faithful storage wins for outbound). Inbound cleaning
is byte-identical to before. Wired: `comms/sync.py` (direction computed
before cleaning), `ops/router.py` conversation view (cleans per-request, so
it self-heals on deploy).
- **Stored rows do NOT self-heal** (the sync's rfc-id dedup never re-stores
  a message) — new **`scripts/repair_outbound_bodies.py`**: re-fetches every
  Outbound CCommunication's raw from Gmail (sourceMailbox + gmailMessageId,
  the sync's delegation), re-cleans with `outbound=True`, reports the diffs;
  `--write` updates `bodyCleaned` + `snippet`. Needs
  GOOGLE_SERVICE_ACCOUNT_JSON, so run it where the env has it (e.g.
  `doctl apps console <app> delivery-worker` → `python
  scripts/repair_outbound_bodies.py` then `--write`), per env.
- 952 tests green (6 new in tests/test_email_clean.py: outbound keeps
  content after an early valediction / a person introduction / the sign-off
  + signature; still strips quoted history in HTML and plain text; inbound
  default unchanged).

## [0.125.0] — 2026-07-21

**feat(fathom): invitee-overlap match preference — reused links (personal
Zoom rooms) can't grab the wrong recording.** Doug's follow-up to "how do
you match a personal meeting URL that never changes": time proximity alone
picks the closest recording in the room, which could be someone else's
meeting. `_best_meeting` now prefers, among the window-matched recordings,
those whose Fathom `calendar_invitees` overlap the session's expected
people — the session's attendee contacts' emails plus its assigned users'
cbmEmails (`_session_attendee_emails`: one `sessionAttendees` relationship
read per fetched session + the cycle's existing mentor-mailbox map, now a
shared lazy `mailbox_map()`); closest start breaks ties and remains the
fallback when nothing overlaps or no emails are known. Preference only —
the resolver failing (or the role lacking the attendee read) never blocks
a match. `FathomTranscriptSource` gains `attendee_emails=` (async callable,
injected by the cycle and by `scripts/probe_fathom.py`). 957 tests green at commit
(5 new).

## [0.124.1] — 2026-07-21

**fix(fathom): align to the REAL API shapes + VERIFIED LIVE against a real
Fathom recording on crm-test.** Driven with Doug's individual API key (a
user-level key sees own + team-shared recordings — fine for testing): the
"Doug-Racine Meeting" (Zoom, 2026-03-31) delivered end-to-end into a ZZTEST
CSession via `scripts/probe_fathom.py --deliver` and GET-verified — 70,574
chars / 300 speaker turns into `sessionTranscription`, 4 action items with
assignees into the EMPTY `nextSteps`, an 11,546-char summary with rendered
timestamp links into `sessionAiSummary` (field probe-verified built on
crm-test), Fathom share URL into `transcriptDocUrl`.
- Contract fixes from the live probe: the summary rides
  **`default_summary`** `{markdown_formatted, template_name}` (documented
  name `summary` kept as fallback), and `summary_html` now renders the
  markdown links real summaries are dense with (`[text](https://…)` →
  safe anchor, http(s) only, escaped first).
- New **`scripts/probe_fathom.py`**: read-only key probe (listing +
  normalized correlation keys, `--match` pairs CRM candidate sessions);
  `--deliver SESSION_ID` is the explicit one-session write test; key from
  $FATHOM_API_KEY / .env / --key; `--days` drives the source window so old
  test recordings stay matchable.
- 946 tests green (2 new). **Cleanup:** ZZTEST CSession
  `6a5f011bce8e19a19` ("ZZTEST-FATHOM Doug-Racine probe") left in crm-test
  — parentless, so invisible in the session tools; view/delete in the
  EspoCRM UI. **Remaining for real activation:** team key or per-mentor
  decision (team sharing), `FATHOM_TRANSCRIPTS`+`FATHOM_API_KEY` on the
  crm-test worker overlay, and an in-UI eyeball of the AI SUMMARY zone on
  a parented session.

## [0.124.0] — 2026-07-21

**feat(transcripts): Fathom note-taker transcript source — the retrieval
pipeline now supports either note taker** (plan:
`prds/fathom-transcript-integration.md`, drafted + ruled this session; gated
OFF by `FATHOM_TRANSCRIPTS`, default false). Doug's rulings: one team API
key; **Fathom first, Meet-native fallback**; store everything Fathom offers
(transcript + AI summary + action items); poll, don't webhook; action items
go into the EXISTING `nextSteps` when it's empty, otherwise append to the
new `sessionAiSummary` field (2026-07-21 amendment).

- **`core/fathom.py`** (new): `FathomClient` — Fathom external API v1
  (`X-Api-Key`, cursor pagination, 429/5xx backoff honoring Retry-After,
  60/min rate limit is Fathom-side) — plus pure helpers:
  `normalize_meeting_url` (Meet code / Zoom id / Teams id — the correlation
  key between `CSession.videoMeetingLink` and Fathom's `meeting_url`),
  `format_transcript_html` (same speaker-attributed shape as the gmeet
  formatter, so both providers render identically), `summary_html` (escaped
  markdown subset), `action_items_html`.
- **`sessions/transcripts.py`**: the provider seam is now an **ordered
  source list** (`run_transcript_cycle(sources=…)`; order IS precedence —
  Fathom then Meet when both are enabled). `FathomTranscriptSource`: ONE
  `GET /meetings` listing sweep per cycle (lazy, cached on the instance),
  indexed by normalized join URL; match = same URL + start within the
  existing ±36h window, closest start wins (reused links); only matched
  sessions cost a per-recording transcript call; a listing failure idles
  the source for the cycle (Meet fallback still runs). Sources declare
  `needs_mailbox` (Fathom false — no DWD) and `link_contains` (the
  candidate query widens from Meet-only to any non-empty link ONLY when a
  wide source is active). Per-source fetch failures fall through to the
  next source instead of skipping the session.
- **Write-back routing** (`_write_back` + `richtext_empty`): transcript →
  `sessionTranscription` (clamped, unchanged); link → `transcriptDocUrl`
  now carries the Google Doc OR the Fathom `share_url`; action items →
  an EMPTY `nextSteps` (null or blank markup like `<p><br></p>`), else
  appended to `sessionAiSummary` under an "Action items" heading — human
  content never overwritten, and since write-back fires once per session
  (candidates are transcript-null) later mentor edits can't be clobbered;
  summary → `sessionAiSummary` (feature-detected; missing field ⇒ skipped
  with a log line, transcript still stored).
- **New CRM field (handoff: `csession-ai-summary-field.md`, NOT built)**:
  `CSession.sessionAiSummary` (wysiwyg, app-managed). Feature-detected —
  everything else works before it exists. No new grants (CustomAppAPIRole
  already has CSession read+edit).
- **UI**: session view gains a read-only **AI SUMMARY** zone above the
  Transcript zone (renders only when the field exists and is non-empty);
  the facts-grid link row is relabelled "Transcript / recording link".
- **Settings**: `FATHOM_TRANSCRIPTS` + `FATHOM_API_KEY` (SECRET) +
  `FATHOM_BASE_URL` — worker component only (there is no schedule-time
  Fathom hook; Fathom auto-joins from the mentor's own calendar; the Meet
  auto-transcription enable is untouched). Shares
  `MEET_TRANSCRIPTS_POLL_SECONDS`/`TRANSCRIPT_GIVE_UP_DAYS`; the worker
  timer now runs on either flag.
- Tests: 944 green (23 new — `tests/test_fathom.py` client/helpers;
  multi-source ordering/fallback/widening + routing + FathomTranscriptSource
  in `tests/test_transcripts.py`).
- **NOT yet activated — Phase 0 is Doug-side** (plan §prerequisites):
  Fathom plan tier includes API access; a CBM service/admin Fathom account
  owns the key; mentors' recordings **shared to the CBM team** (user-level
  keys read only own + team-shared meetings — the load-bearing unknown);
  the read-only listing probe; then `sessionAiSummary` on crm-test and the
  flag on the crm-test worker overlay.

## [0.123.2] — 2026-07-21

**fix(sessions): saving a contribution amount no longer trips EspoCRM's
validCurrency check.** Doug's live report: editing an amount onto a
contribution created without one failed — "'Amount' failed the CRM's
'validCurrency' check". EspoCRM's currency type validates ``amount`` against
``amountCurrency``, and the editor collects only the number; a record whose
stored currency is null (created amount-less) rejected the bare value.
Any save that sets an amount now carries a currency
(`sessions/service._backfill_amount_currency`, on create AND update): the
record's existing ``amountCurrency`` when present, else USD (CBM is
USD-only). Clearing an amount adds nothing. 1 new test (4 cases).
**VERIFIED LIVE on crm-test 2026-07-21** (Doug: amount edit on the
previously-failing record saved cleanly) — closing the contributions
feature's live checklist: create, edit, soft delete, and the amount fix
have all now been exercised against the real CRM.

## [0.123.0] — 2026-07-20

**feat(history): action-history + cross-record reporting — Phase 1 foundation
and the first wired actions** (plan: `prds/action-history-plan.md`). Staff
actions have been hard to reconstruct because the fields that change most aren't
audited and most multi-record actions post no note. This starts the fix.

- **New `core/action_log.py`.** `record_action()` dual-writes an on-record
  **Stream note** (as the acting user) **and** a **`CActionLog`** reporting row
  (via the shared API key, so the log never depends on a per-user grant;
  `actorName`/`actorId` stored explicitly). `log_action()` writes just the
  reporting row where a stream note already exists. `actionType` is **free-text**
  over a code-kept vocabulary (with a small stable `category` enum), so a new
  action can never be rejected by an enum. `CActionLog` is **feature-gated**:
  the log write is skipped (and the stream note still posts) until the CRM entity
  exists, then activates automatically — so this ships ahead of the CRM build.
  Best-effort throughout: a failure warns and never breaks the operation.
- **Wired (each now writes a `CActionLog` row with actor + before→after):**
  Client Administration *Mentor Assigned / Reassigned / Assignment Repaired*;
  the session tools *Engagement Accepted*, *Session Recorded*, *Engagement
  Activated* (on create and update), *Co-mentor Added / Removed*.
- **Not yet wired** (follow-ups): mentor provisioning (SSE flow) + mentoradmin
  edits, session Details edits / contact link-unlink / contributions, My Mentor
  Profile self-edits, directory edits, documents, email sends.
- **CRM prerequisites (Doug, Phase 0):** create the `CActionLog` entity + grants
  (§4.2/§7), mark the key fields Audited, enable Stream on `CContribution`.

10 new tests (7 `test_action_log` + wiring integration); 911 green. Inert
against the CRM until `CActionLog` is built.

## [0.123.1] — 2026-07-20

### Fixed
- **Calendar member classification hardened: the acting organizer's own
  profile is always in the member map** (`cbm_member_email_map` gains
  `acting_user_id`, resolved via `resolve_manager_profile`). The v0.122.0 map
  only classified people ON the record (assigned manager + co-mentors), so
  the self-invitation could recur through a side door: the organizer's
  Contact linked to the record as a plain client contact, or (partner/
  sponsor domains) the acting manager not being the record's assigned
  manager. Now the organizer is classified regardless — their contact
  resolves to the organizer mailbox and drops out of the invite list.
  Prod retroactive audit run the same day: 3 affected sessions (2 upcoming;
  plan = cancel+recreate the reported one whose event is already deleted,
  re-save the other post-deploy).

## [0.122.0] — 2026-07-20

### Fixed
- **Calendar invites address CBM members at their CBM email ONLY (Doug's
  ruling), fixing the self-invite duplicate-event report.** A live customer
  report (engagement `6a54610ba4b6d1b24`): after creating a Scheduled
  session, the mentor got an event on their calendar AND an invitation email
  to accept; accepting created a second copy, and deleting the wrong copy
  (the organizer's) cancelled the meeting for the client too. Root cause: the
  default-invitee set resolves CBM members (assigned mentor + co-mentors) to
  their CRM **Contact** records, and the calendar hook invited each attendee
  at the Contact's primary email — usually the member's PERSONAL address. The
  organizer-exclusion only matched the `cbmEmail` mailbox, so the acting
  mentor was invited to their own meeting at their personal address. Fix:
  `sessions/service.cbm_member_email_map` classifies the record's CBM members
  (contact id → `cbmEmail`), and `sessions/gcal._attendee_emails` substitutes
  the CBM mailbox for every member on both the create and re-patch paths —
  the acting organizer's own contact then resolves to the organizer mailbox
  and is excluded entirely (no self-invite), co-mentors get exactly one
  invitation at their CBM address, and a member whose profile has no
  `cbmEmail` is skipped, never invited personally (logged). Clients are
  unaffected — their Contact email is the right one. Best-effort per read: an
  unreadable profile degrades that one person to client-contact treatment
  with a warning; the calendar sync never fails over classification.

### Added
- **`scripts/audit_calendar_invites.py`** — read-only report of the
  retroactive blast radius: upcoming Scheduled sessions whose existing Google
  event invited a CBM member at a personal address (CRM reads only, never
  touches Google). Run live against crm-test: 1 upcoming session flagged
  (plus it surfaces the known dangling Tom Cook `mentorProfile` FK as a
  warning). Repair for a flagged session after deploy: re-save it with a
  schedule-relevant change so the hook re-patches the event — Google then
  emails the removed personal address a cancellation, clearing the duplicate
  copy — or just notify the mentor.

## [0.121.0] — 2026-07-20

### Fixed
- **ROOT CAUSE (Doug's challenge): mentor provisioning now stamps the
  mentor's own Contact.** Approving a mentor created their login User and
  linked it to the PROFILE only — every newly provisioned mentor was BORN
  with an unstamped Contact, guaranteed to 403 their own /mentorprofile
  contact-field saves until a later staff re-save or status sweep happened
  to reconcile it. The provisioning flow (both the SSE window and the
  inline path) now merges the new User onto the linked Contact right after
  the profile link, via the admin credential (merge-only: an existing
  owner/collaborator is preserved, the single `assignedUserId` only set
  when empty). Non-fatal: a stamp failure emits a status note naming the
  recovery ("run Update Mentor Status") — the login itself always
  completes. With this, every known CREATION path assigns correctly at the
  source; the heal-on-access and nightly reconciliation remain as the
  control for drift the app can't prevent (hand edits, CRM schema
  changes) and as the one-time migration for the July-16 collaborators
  switch, which orphaned all previously-stored single-user assignments.

## [0.120.0] — 2026-07-20

The SECOND stamp-drift class, live-reported an hour after layers 1–4 were
built (a mentor's "/mentorprofile → Could not save your profile: … missing
edit access to Contact records"): the mentor's OWN linked Contact
(`CMentorProfile.contactRecord`) missing their own User — a different record
class from the engagement client records the original plan covered. Immediate
staff workaround (deployed code, no push needed): /mentoradmin → **Update
Mentor Status** re-stamps every mentor's own Contact roster-wide.

### Added
- **The stamp engine now covers mentor personnel records.** The nightly
  reconciliation gains a phase over every `CMentorProfile`: a profile with a
  linked User and a linked Contact gets the User merged onto the Contact's
  `assignedUsers` when missing (merge-only, like everything else). The audit
  CLI reports + `--heal`s the same class, and its exit summary counts both
  classes.
- **`/mentorprofile` heals its own Contact on access.** Opening the profile
  (and saving contact fields) now checks the signed-in mentor's linked
  Contact and merges their User onto it when missing — under the app's
  API-key identity, because the mentor themselves CANNOT fix it (that's the
  defect). Tightly scoped: only the caller's own server-resolved Contact,
  only their own user id, merge-only, best-effort (a heal failure never
  blocks the page; the nightly job is the backstop). The reported failure
  mode — open profile, edit phone, Save → 403 — now self-corrects before
  the save ever runs.
- Verified: the extended audit ran read-only against crm-test — all 43
  mentor own-Contacts are correctly stamped there (the v0.82.0 sweep healed
  them on 2026-07-18), so the class is prod-specific data drift; prod heals
  on the first reconciliation pass after deploy, or immediately via Update
  Mentor Status.

## [0.119.0] — 2026-07-20

**feat(ui): request timeout on every app's `api()` helper** (Doug's follow-up
to 0.114.0 — extends the sessions-only timeout to the rest). New shared
`CBMBusy.fetch(url, opts)` in `frontend/shared/busy.js`: an AbortController
aborts a request that hangs past 60 s so it ends in a readable message
("The server took too long to respond. Nothing you typed has been lost — check
whether your change was saved before trying again.") instead of a silent stuck
button. It calls the busy-wrapped `window.fetch`, so the press spinner still
applies, and it throws a `.timeout` Error that propagates to the caller's catch
exactly as a network error already does. Wired into the `api()` helper of every
remaining app — assignments, mentoradmin, mentorprofile, myemail, ops,
directory, portal — as a one-line swap (`await CBMBusy.fetch(…)` with a plain
`fetch` fallback if busy.js somehow didn't load). The sessions app keeps its own
tailored timeout, whose message can promise no duplicate because its creates
carry an idempotency token (0.112.0); this shared one is deliberately neutral
since those apps' writes aren't all idempotent. Verified against the running app
(login spins through `CBMBusy.fetch` and clears; the timeout path throws the
readable error; no console errors).

Also settled this session — **the engagement-activation question from 0.112.0,
now answered and NOT a systemic problem.** Using an admin CRM read: the Mentor
Role has **no field-level lock** on `CEngagement` (the silent-strip theory is
wrong), `edit` scope is `own` and the assigned mentor is in `assignedUsers`, and
"Active" is a valid `engagementStatus` option. Blast radius: of the **16**
engagements with a Completed session, **15 are correctly Active** (each with an
app-written "→ Active" stream note, multiple mentors/dates) — the activation
feature works. **Only Christopher Maurer (`6a5a2c6ab50ca311f`) is stuck at
Assigned**, and it is exactly the engagement that got the triple-duplicate-save.
Its stream shows the status set to Assigned at 17:01 and never changed again —
activation left no trace, so the best-effort write was swallowed during the
duplicate-save storm and no later Completed save retried it. With duplicate
saves now prevented (0.112.0) the trigger is gone, and the rule self-heals on
the next Completed-session save; the one record can be set to Active by hand.

## [0.118.0] — 2026-07-20

Stamp-drift prevention **layers 2 + 3** — completes the plan (1: audit
script, 4: email alerts in v0.117.0). The Anthony-Sacco class (client
records missing the mentor team's `assignedUsers` stamps) is now prevented
at creation AND self-healing.

### Added
- **Layer 2 — contacts are stamped when attached.** Linking or creating a
  contact on an ASSIGNED engagement (the Details tab's + Add flows, and the
  comms add-contact path that routes through them) now merges the
  engagement's mentor team (assigned mentor + co-mentors) into the contact's
  `assignedUsers` — previously such a contact was born unstamped and the
  mentors' own-scope roles couldn't touch it. Mentor domain only;
  merge-only; best-effort (a stamp failure logs and never fails the link —
  the nightly reconciliation is the backstop).
- **Layer 3 — nightly assignment-stamp reconciliation.** The worker runs
  `assignments.stamps.run_stamp_reconciliation` on its own timer
  (**`ASSIGNMENT_RECONCILE_SECONDS`**, default daily; 0 disables; inert in
  dry-run): for every assigned, non-terminal engagement it re-derives the
  entitled users from the CRM's own links (`mentorProfile` +
  `additionalMentors`) and MERGES any missing onto the engagement /
  contacts / client profile / company. Merge-only — it never removes
  anyone, so it cannot revoke access; the CRM links are the source of truth
  (Doug's accepted trade-off: a deliberate hand-REMOVAL gets re-added
  nightly). Corrections log at INFO; mentors with no linked login User log
  at WARNING. Covers drift from any cause: pre-stamp-era records, the
  collaborators switch, hand edits in the CRM UI.
- The audit CLI (`scripts/audit_assignment_stamps.py`) now runs on the same
  shared engine (`assignments/stamps.py`) as the reconciliation — one
  derivation of "who should hold access", two consumers. Re-verified
  read-only against crm-test: identical findings to v0.117.0's run.

## [0.117.0] — 2026-07-20

Layers 1 + 4 of the assignment-stamp prevention plan (Doug's ruling after the
Anthony Sacco incident; layers 2 + 3 — stamp-on-contact-link and the nightly
reconciliation — are next).

### Added
- **Alerts by EMAIL.** CBM uses no messaging service, so `send_alert` gains
  an email channel over the EXISTING Gmail service-account delegation:
  set **`ALERT_EMAIL_TO`** (comma list — any addresses, personal Gmail
  included) and **`ALERT_EMAIL_FROM`** (a real `@cbmentors.org` Workspace
  mailbox to send as; falls back to `OPS_MAILBOX`) on the **worker**. Every
  alert — needs-attention, stranded rows, Gmail sync failures/dead-letters,
  Drive-grant reconciliation, schema drift — arrives as
  "[CBM Intake — production] <first line>". The webhook still works
  (either or both); no channel (or all failing) = the WARNING log, as
  always. 5 new tests.
- **`scripts/audit_assignment_stamps.py`** — finds every assigned engagement
  whose engagement/contacts/client profile/company are missing the assigned
  mentor's + co-mentors' users in `assignedUsers` (the drift class behind
  Anthony's attendee 403). Read-only report by default; `--heal` merges the
  missing users (merge-only, never removes; the same write as Repair
  assignment). Also flags mentors with no linked login User and dangling
  mentorProfile references. **First run against crm-test (read-only): 20 of
  29 audited engagements had missing stamps** — confirming the class is
  widespread, not a one-off; crm-test left unhealed pending Doug's call.

## [0.116.0] — 2026-07-20

Four fixes from the Anthony Sacco log investigation (2026-07-20): a mentor
whose engagement's client contact was never stamped with his user hit an
attendee-attach 403 that (a) named the wrong record, (b) failed the exact
recovery step the app suggested, and (c) had no in-app repair; meanwhile his
mailbox's Gmail sync churned dead-letter alerts on messages that no longer
exist. 10 new/updated tests (872 green); the repair door driven end-to-end in
the stub harness.

### Fixed
- **Permission errors on linking now name the RIGHT record.** A
  relate/unrelate 403 carrying EspoCRM's `noAccessToForeignRecord` means the
  denial is on the record BEING LINKED (edit is required on both sides) —
  `forbidden_hint` now says "edit access to the record being linked (the
  “sessionAttendees” link) — the linked record itself, not the CSession"
  instead of blaming the wrong entity (Anthony was told his role lacked edit
  on CSession when the gap was the client Contact's assigned users).
- **Re-saving a session's attendees can no longer fail the whole save.** The
  update path now gives attendee relate/unrelate failures the create path's
  treatment: per-contact best-effort, save succeeds, and the response carries
  a warning naming the permission problem and the fix ("ask CBM staff to
  check the contact's assigned users"). Previously the create-path warning
  told users to "open the session and re-save its attendees" — and that
  exact step then failed outright.
- **Gmail sync: a message that 404s on fetch is SKIPPED, not retried.** A
  `messages.get` 404 (`MessageGoneError`) means the message no longer exists
  — deleted before the fetch, or a Meet/Chat history artifact; there is
  nothing to ingest and nothing to lose. These were churning the P1-5
  machinery: 5 retry passes holding the cursor, then DEAD-LETTERED errors +
  alerts, in batches (8–13 at a time across two mailboxes on 2026-07-20).
  Real failures (5xx, CRM rejections) still hold the cursor exactly as
  before.

### Added
- **Client Administration: “Repair assignment…”** on an assigned row's
  right-click menu — the missing UI door to the v0.86.0 repair run (the
  backend accepted assign-with-the-same-mentor as a repair, but assigned
  rows offered no Assign control and Reassign excludes the current mentor,
  so it was unreachable). Confirm modal → re-executes the idempotent
  re-homing (mentor + co-mentor users merged onto the engagement's
  contacts, client profile, and company), leaves status/date untouched,
  posts the repair stream note, and deliberately does NOT open the
  assignment-notice email compose. This is the one-click fix for "mentor
  can't add a client contact to a session".

## [0.115.0] — 2026-07-20

**feat(sessions): Funder Contributions tab — the funder ledger**
(`prds/funder-contributions-plan.md`, built to plan; the `CContribution` CRM
entity already exists on both CRMs — verified live on crm-test 2026-07-20).
Funder Management's record detail gains a **Contributions** tab (inserted
after Sessions; sponsor domain only — the mentor/partner routers never
register the endpoints):

- **Dashboard tiles** (status=Received ONLY, Cancelled/Unsuccessful excluded
  everywhere): contribution count · total received $ · rolling-12-months $ ·
  **Scheduled (upcoming) $** (future-dated Pledged + Committed; Applied
  deliberately excluded). Under them, a **recency callout** — "Last received:
  $X on DATE — N months ago" (amber past a 6-month gap) + "Next expected" —
  the everything-relative-to-last-contribution principle.
- **Totals by period**: rolling 6-month (or yearly) windows anchored at the
  LAST received contribution, walking back; empty windows still render so
  giving gaps show. All math computed on the fly server-side in ONE tested
  place (`sessions/service.contribution_summary`); effective date =
  receivedDate → expectedPaymentDate → commitmentDate → applicationDate.
- **Grid**: sortable + drag-resizable columns (the Sessions-tab treatment);
  future-dated scheduled rows get the upcoming accent, Cancelled/Unsuccessful
  rows render dimmed with a "not counted" tag (visible for audit).
- **Editor** (modal): grouped panels driven by `CONTRIBUTION_FIELDS` in
  `sessions/config.py` — ONE spec for the form layout AND the server-side
  whitelist (`update/create` drop anything else, incl. FK smuggling); enum
  options + required flags read live from CRM metadata; in-kind fields shown
  only for In-Kind gifts; auto title "{date} — {funder} {type}" (user edits
  win); diffed saves; drifted enum values sanitized server-side (fails open);
  two-step discard guard on a dirty close. **No delete anywhere** — soft
  delete = status Cancelled through the normal edit (Doug's ruling).
- Endpoints (`/sponsorsessions/api`): `GET /contributionfields`,
  `GET|POST /records/{id}/contributions`, `GET|PUT /contributions/{id}` —
  all as the signed-in user; the parent funder is read first (the ACL gate),
  a contribution id never resolves outside a readable funder record, and a
  new contribution's donor links default from the funder's company + primary
  contact.

Verified: 864 tests green (25 new in `tests/test_contributions.py` — summary
math incl. anchor/empty-window/rolling rules, whitelist, scope checks,
sponsor-only registration); the full UI loop driven in the stub harness
(tiles/recency/rollup incl. the yearly toggle, create with diffed payload,
required-field block, in-kind show/hide — plus the `[hidden]`-vs-display:flex
CSS guard, soft-delete via status → tiles recompute, dirty-close guard,
stubbed 502 keeps the editor open with a readable error; no console errors).
**NOT yet driven live.** CRM prerequisite: the sponsor team's role needs
**CContribution create + read + edit** (Read = All to match the v0.113.0
CSponsorProfile decision; NO delete grant). Prod's CContribution enum options
should be eyeballed against crm-test (unprobeable locally — EV-encrypted key).

## [0.114.0] — 2026-07-20

**feat(ui): a spinner on every button press that waits on the server, and a
timeout so a request can no longer hang forever** (Doug's ruling, closing the
two follow-ups left open by 0.112.0's duplicate-session fix). A button whose
action went to the server looked identical before and after the click, so a
save that was really in flight read as "nothing happened" — the condition that
produced three identical sessions on one engagement.

- **New shared `frontend/shared/busy.js`, wired into every app page** (all five
  public forms, portal, sessions ×3 incl. the dedicated record page,
  assignments, mentoradmin, mentorprofile, ops, myemail, directory ×4). It is
  self-wiring — one script tag, no per-app code — and must load **first**,
  because it wraps `fetch` and `XMLHttpRequest` (quickmail sends via XHR for
  upload progress).
- **How it decides:** a spinner is for waiting on the SERVER, so it appears on
  the clicked button only when that click actually starts a request (attributed
  within 150 ms of the click) and stays until every request from that click has
  settled — success or failure. A button that only changes the page locally (a
  wizard's Next, a tab switch, a modal close) starts no request and gets no
  spinner: it already gives instant feedback and a flicker there would be noise.
  Verified both ways in the harness and against the running app.
- **Visual only — it never sets `disabled`.** Apps own their own in-flight
  guards (the session editor's, 0.112.0), and the product rule is that action
  buttons stay clickable and validate on click
  ([[buttons-never-disabled-validate-on-click]]). Honors
  `prefers-reduced-motion`. `CBMBusy.start(el)` is available for a wait this
  module cannot see.
- **`api()` in the sessions frontend now times out at 60s** (AbortController),
  with a message that tells the user the truth now that creates are idempotent:
  "…Nothing you typed has been lost. Refresh the record to see whether it saved
  — and if it didn't, saving again is safe (it won't create a duplicate)." The
  editor stays open with their work and the button is usable again. Generous by
  design: a real save can legitimately take a while (large notes body, the CRM
  write, the calendar hook).

Verified in the stub harness (spinner present on the press, still spinning
mid-request, cleared on settle, animation running; timeout path drives all the
way to the readable notice with the editor intact) and against the **real app**
(portal Sign in spins and clears; the volunteer wizard's Next does not; no
console errors). The timeout needed a stub that honors `AbortSignal` the way
real `fetch` does — a stub that ignores the signal silently never times out.

**Still open** (unchanged by this release): the sessions `api()` timeout is not
yet applied to the other apps' own `api()` helpers, and the engagement
activation failure noted in 0.112.0 still needs a CRM-side answer.

## [0.113.0] — 2026-07-20

**feat(sessions): Funder Management lists ALL sponsors to every sponsor-team
member (the partner-domain pattern).** Doug's report: the sponsor grid failed
with "Could not load records: your CRM role is missing read access to
CMentorProfile records" even though the team's users are meant to see the
funders — the old list resolved the signed-in user's own `CMentorProfile`
(then read the `managedSponsors` reverse link), so a sponsor-team role with
no CMentorProfile grant could never load the page, and even with the grant a
user only saw the sponsors THEY manage. Changes:

- **`sessions/config.py`: the sponsor domain is now `list_all=True`** (the
  v0.89.0 partner precedent) — the grid is a plain paginated `CSponsorProfile`
  list; the user's CRM ACL is the visibility gate, `profileFound` is always
  true, and **the list never reads CMentorProfile at all** (which is what was
  403ing).
- **New "Sponsor Manager" grid column** (`cBMSponsorManagerName`, riding the
  existing `list_manager_id_attr` plumbing like the partner grid) linking to
  the manager's mentor-profile pop-up, so users can tell who manages each
  funder in the shared list ("—" when unmanaged). Note: opening that pop-up
  still needs CMentorProfile read — without it the click shows the standard
  readable permission message; the LIST no longer depends on it.
- **The sponsor intake form stamps the sponsor team on new CSponsorProfiles**
  (`SPONSOR_TEAM_NAME`, default `Sponsor Management Team`; best-effort, the
  partner form's `_partner_team_ids` pattern — an unresolvable team logs a
  WARNING and never blocks the application), so team-scoped roles see
  intake-created funders too.

**CRM prerequisites for the "all funders" widening** (mirror of the partner
v0.89.0 checklist): the sponsor team's role must read `CSponsorProfile` at
**team** scope (or all), existing sponsor records must be backfilled with the
team in the CRM, and the intake API role needs Team read for the stamp (until
then the stamp is skipped with a WARNING). If the real CRM team is named
something other than `Sponsor Management Team` (e.g. "Sponsor Admin Team"),
set BOTH `SESSION_SPONSOR_ALLOWED_TEAMS` (the app gate) and
`SPONSOR_TEAM_NAME` (the intake stamp) in the overlay.

## [0.112.0] — 2026-07-20

**fix(sessions): saving a session twice can no longer create two sessions.**
A mentor reported creating three sessions from one editor; the engagement
(`6a5a2c6ab50ca311f`) held three byte-identical `CSession` records — same
name, status Completed, `dateStart` 2026-07-17 13:00, same 39,866-character
notes — created 17:27:20, 17:28:04 and 17:28:06 UTC and never modified since.
Nothing was retyped between them: one editor was saved three times because the
save appeared not to work. (The "no date entered" recollection is not what
happened — `dateStart` is required in CRM metadata and the editor blocks an
empty save before any request goes out.) Three fixes:

- **The in-flight guard moved off the Save button and into `saveSession`
  itself.** `saveSession` has THREE entry points — the Save button, the
  unsaved-changes dialog's "Save changes", and the calendar prompt's two
  buttons — but only the button could be `disabled`, so a save in flight
  could be fired again from either of the other two. Reproduced in the stub
  harness: save, then "Back to record" → "Save changes" twice = **3 POSTs**
  without the guard, **1** with it.
- **Session creates are now idempotent.** The frontend mints one token per
  open new-session editor and sends it with every save attempt of that
  editor; `POST /records/{id}/sessions` keys off `(domain, user, parent,
  token)` and returns the session already created (`idempotent: true`)
  instead of making a second one. A per-key lock makes a concurrent second
  submit wait for the first and take its result. In-memory, TTL 15 min —
  both deployed apps run a single web instance, mirroring the storeless
  idempotency path in `core/app.py`. No token (an older cached frontend) =
  previous behavior.
- **A failed post-create re-read no longer reports as "Could not create
  session."** `create_session` already treated a failed attendee-relate as
  success-with-warning precisely because a failure message "invites a retry
  that duplicates it", but the `get_session` re-read on the next line was
  unguarded — a session that WAS created could be reported as a failure. It
  now falls back to the created record and warns "Do not create it again."

Six new tests (repeat token = one create, distinct tokens = two, no token =
unchanged, same token on different records, failed post-create read).

Two related findings, **not** fixed here — both need a CRM-side decision:
this engagement is still `Assigned` despite three Completed sessions, so
`_activate_engagement_on_completed` failed all three times (it is
best-effort, so the failure was swallowed into a log warning); and `api()`
in the sessions frontend still has no timeout, so a slow save gives the user
no feedback and nothing to abort — the condition that starts this whole
sequence.

## [0.111.0] — 2026-07-20

**feat(portal): Documentation link on the home page.** The portal home page
(the signed-in view) gains a **Documentation** section linking to the CBM
documentation site — `https://docs.clevelandbusinessmentors.org` — so users
can open the user guides for any of the apps. Shown to every signed-in user
(the guides span all the apps; no team gate), opens in a new tab. The URL is
the new `DOCS_SITE_URL` setting (defaults to the live site; empty hides the
section), surfaced on the portal payload as `docsUrl`.

## [0.110.0] — 2026-07-19

**feat(ops): the shared info@ mailbox model — thread-anchored conversations,
send as CBM Info, and inbound info@ email captured into the /ops queue**
(Doug's rulings this session: info@cbmentors.org becomes a real mailbox and
the single identity for the information-request process; the inbound-requests
table + Information Requests are the single source of truth; triage-first —
no CRM records until staff approve; replies use the generic "CBM Info" alias,
never a staffer's name). Fixes his report that submissions — volunteer ones
especially — were "picking up numerous unrelated emails": the conversation
was a `from:X OR to:X` search over the whole mailbox.

- **Thread anchoring** (migration **0013**, `submission.thread_ids` +
  store `add_thread_id`/`existing_tokens`/`known_gmail_threads`): every /ops
  send records the resulting Gmail thread on its submission (the compose
  passes `submissionId`; `register_quicksend` gained an `after_send` hook and
  `send_quick_message` now returns `gmailThreadId`). The conversation view
  and the Reply column read EXACTLY the anchored threads — never an address
  search — so unrelated mail cannot appear.
- **Shared mailbox** (`OPS_MAILBOX`, default empty = old behavior;
  `OPS_MAILBOX_NAME`, default "CBM Info"): /ops sends as info@ under the
  generic name with NO personal signature (`register_quicksend` gained
  `shared_mailbox`; GET /mailbox reports the shared identity; the CRM Email
  write-back stamps info@ as sender), and reads conversations from that one
  mailbox — every admin sees the same conversation (the v0.106.0 per-admin
  caveat is gone in shared mode). Acting user still logged on every send.
- **Inbound capture** (`ops/inbound.py`, worker timer `OPS_INBOUND_SECONDS`,
  default 300): the worker lists the info@ inbox and captures each NEW
  inbound thread as a **held** (`held_review`) **info-email** submission —
  sender name/address, subject, cleaned message text, origin thread id.
  Dedup is stateless and layered: the submission token IS the thread id
  (unique key), and threads anchored to ANY submission are skipped — a
  submitter's reply to a form-submission conversation joins that
  conversation instead of becoming a new item. Outbound-initiated threads
  and mailer-daemon bounces are ignored. Never validated at capture (spam
  must be capturable); per-thread best-effort.
- **Triage-first delivery**: new form kind **info-email**
  (`forms/info_email`, registered for worker delivery only — deliberately NO
  public endpoint), whose orchestrator reuses the info-request mapping with
  email wording: Contact description stamped "[Information request via
  email…]", `CInformationRequest.form="info-email"`, `source="Email"`,
  subject folded into the message. In /ops the row's action reads
  **Approve** ("Create CRM records?") — redrive under the hood — and
  **Discard** removes it with zero CRM residue. `held_review` added to the
  redrive guard; the guard also now allows `discarded` (the UI has offered
  undo-discard since v0.106.0 but the store refused it — latent bug fixed).
- Legacy mode hardening: without OPS_MAILBOX the per-admin search is now
  **time-boxed to the submission's lifetime** (`after:` received, `before:`
  resolved + 2 days).
- Verified: 829 tests green (31 new across test_ops/test_ops_inbound);
  migration 0013 + anchoring/token/thread lookups + held_review/discarded
  redrive round-tripped on live local Postgres.
- **Activation (Doug-side, in order):** (1) make info@cbmentors.org a REAL
  licensed Workspace mailbox (delegation can't impersonate groups/aliases —
  the existing DWD grant then covers it automatically); (2) set
  `OPS_MAILBOX=info@cbmentors.org` on **web AND worker** (+ optionally
  `OPS_MAILBOX_NAME`/`OPS_INBOUND_SECONDS`) in the overlays; the pre-deploy
  migrate runs 0013; (3) CRM build: add an **"Email"** option to
  `CIntakeSubmission.form` (the audit log for approved email submissions
  writes `form="Email"`; until built that best-effort write logs a WARNING);
  (4) separately, stop CRM-direct mail going out with the
  espo@cbmentors.org return address — that is EspoCRM's own outbound SMTP /
  group email account configuration (CRM Admin), not this app.

## [0.109.0] — 2026-07-19

**feat(sessions): one record, one tab** (Doug's request — the same engagement
open in two browser tabs invites dirty-data edits, each tab saving values stale
relative to the other). Client Management / the session tools now guard against
it two ways (frontend-only, all three domains):

- **Reuse the tab**: the grid opens each record in a STABLE per-record window
  (`window.open(url, "cbm-rec-<slug>-<id>")`), so re-clicking the same
  engagement focuses its existing tab instead of spawning a duplicate; different
  records still open side by side. Modifier/middle clicks fall through to the
  browser and are caught by the block below.
- **Block a duplicate**: the dedicated record page (`/{slug}/record/{id}`)
  elects ONE owner tab per record via a `BroadcastChannel` (deterministic
  `(openedAt, tabId)` tiebreak so simultaneous opens still pick one owner). A
  second tab on the same record shows a "This record is already open in another
  browser tab" block INSTEAD of the editor — so no stale save is possible. When
  the owner tab closes, a blocked tab reloads and takes over. Degrades to
  allow-with-named-tab-reuse where `BroadcastChannel` is unavailable.

Verified in a two-tab stub harness: owner renders the record, the second tab is
blocked, the owner leaving hands off to the blocked tab, the grid link opens a
named (not `_blank`) tab; no console errors.

## [0.108.0] — 2026-07-19

**Submission Admin: resolution workflow, awaiting-reply queue, reply
threading, canned-reply template** (the four 0.106.0 follow-ups, Doug's
approval).

### Added
- **Resolved / Open workflow** (migration **0012**: `resolved_at` +
  `resolved_by`): a one-click **Mark resolved / Reopen** button on the
  detail (independent of the delivery status), a Resolved ✓ chip + fact,
  an **Open / Resolved / All** filter defaulting to **Open** (the grid is a
  work queue), and open/resolved count chips.
- **Awaiting-reply column** ("Reply"): who spoke last with each OPEN
  submitter — "↳ reply owed" (their message is newest), "waiting on them"
  (ours is), "—" (no conversation). Loaded asynchronously after the grid
  renders (`POST /ops/api/replystates`, capped at 30 open rows; 1 Gmail
  search + 1 headers-only fetch per row — new
  `GmailClient.get_message_headers`); sortable; empty when email is off.
- **Reply threading**: with an existing conversation, "Email the submitter"
  becomes **"↩ Reply to the submitter"** — the compose opens with the
  "Re:" subject and the send stays on the original Gmail thread
  (`threadId` + In-Reply-To/References through the whole quick-send path:
  quickmail widget → `POST /sendmail` → `send_quick_message` →
  `build_mime`/`gmail.send`). Fresh sends are unchanged.
- **Canned reply pre-applied**: starting a NEW conversation on an
  info-request opens the compose with the **`InfoRequestReply`** EspoCRM
  template already applied (subject + body; `OPS_REPLY_TEMPLATE` overrides
  the name; a missing template silently falls back to a blank compose).
- Boot null-guard so a stale cached index.html can't crash the new app.js.

## [0.107.0] — 2026-07-19

**feat(directory): Company pop-up enhancements** (Doug's requests, all
Account-specific — the engine is unchanged). Records the work from ffbaf90
(which shipped unversioned during a parallel-session version race) plus the
address/email fix:

- **Type-matched profile panel**: the detail pop-up shows only the profile
  panel matching the company's `cCompanyType` — a Client shows *Client
  Profile* and hides *Partner Profile* (and vice versa; Sponsor/Other shows
  neither). Generic: a panel titled "<Type> Profile" appears only when the
  record's type includes that type; ordinary panels are never filtered.
- **Company contacts list** at the bottom of the pop-up (name / phone /
  email), each name a link opening a nested read-only contact-detail modal;
  phone/email are tel/compose links. New `DirectoryConfig.contacts_link` +
  `GET /api/contactdetail/{id}`.
- **Composite address fields now render** (`shippingAddress` / `billingAddress`
  are EspoCRM `address` fields, so reading them as one attribute returned
  empty). They're composed from the sub-fields for display (multi-line) and
  expanded into editable Street/City/State/ZIP/Country inputs in edit mode
  (`DirectoryConfig.type_field` unrelated; see `_address_field`). The company
  **email** already rendered when present — confirmed live.

Verified live against crm-test (Client → Client Profile only + its contacts;
Partner → Partner Profile only; Agape's shipping address now composes) and the
full UI loop in the stub harness (contacts table + nested modal; address
multi-line view + 5 sub-field edit inputs with change-detection). 19
directory tests (7 new); 809 total green.

## [0.106.0] — 2026-07-19

**Submission Admin rebuilt** (Doug's spec: bring /ops up to the other apps'
standard, then make it a place to RESOLVE a request, not just re-drive it).

### Changed — list page
- Full-height grid that fills the window and scrolls internally with a
  sticky header; **sortable columns** (click; Received/Attempts default
  newest/most first), **drag-resizable columns** (grip on each header),
  **alternating row colours**, and whole-row click-through to the detail.
- **Live search box centered in the top bar** (reference/form/status/
  submitter/error/notes/date); "Signed in as … / Sign out" in the top-right
  corner; one control line (status + form filters, counts chips, worker
  metrics, Refresh).
- Re-drive/Discard now use the product's **two-step confirm** (no more
  browser confirm dialogs).

### Added — detail view (replaces the modal; sessions-style tabs)
- **Overview**: submitter + delivery facts on the LEFT (name, email as a
  compose link, phone, company, message, status, received, attempts);
  an editable **Submission notes** card top-center (new `notes` column,
  migration **0011** — staff-only triage notes, saved with `acted_by`);
  the **email conversation with the submitter** listed below the notes
  (latest 5, newest first) so the history is visible at a glance.
- **Details** tab: the payload / progress / result / error view that
  clicking the id used to show — plus **deep links into EspoCRM** for each
  record the delivery created (Contact/Account/CInformationRequest/…).
- **Communications** tab: the full email history with expandable, cleaned
  bodies (quoted replies demoted), Refresh, and **“Email the submitter”**
  opening the shared quick-compose (admin's own @cbmentors.org mailbox,
  templates + signature; `register_quicksend` on the ops router).
- `GET /ops/api/submissions/{id}/messages`: a live Gmail search of the
  signed-in admin's OWN mailbox (`from:X OR to:X`, capped at 25) — nothing
  stored; degrades to a readable reason (Gmail off / no linked CBM mailbox /
  no submitter email). NOTE: each admin sees the thread from their own
  mailbox — a conversation another admin ran lives in THEIR mailbox.

### Activation
- Pre-deploy migrate runs 0011 automatically. Email features light up where
  `GMAIL_SYNC=true` AND the admin's login is linked to a profile with a
  `cbmEmail` (same requirement as every compose surface).

## [0.105.0] — 2026-07-19

**Email, round two** (Doug picked items 1–4 of the functionality review):
the unified **My Email** inbox, unread + awaiting-reply tracking, **Forward**,
and **attach-from-Documents**. Pre-deploy migrate required (Alembic **0010**,
`conversation_seen`).

### Added
- **My Email (`/myemail/`, portal tile, aliases `/myemail` + `/email`)** — one
  inbox across every record the signed-in manager handles (all three domains:
  owned + co-mentored, the same reverse-link scope as the grids — NOT
  "everything the ACL can read"). Filters (All / Unread / Awaiting your
  reply, with counts), live search, thread view with per-message cards, and
  **"Open in record — reply there"** deep links into the session tools'
  record pages. "Mark all as read" clears the backlog. Gated to members of
  any management-tool team; shown on the portal only when the Gmail
  integration is on. New package `myemail/` (router + service + frontend).
- **Unread + "Awaiting reply" flags** on My Email AND every record
  Communications tab: unread = the last message is newer than when this user
  last opened the thread (per-user `conversation_seen` table, Alembic 0010;
  a never-opened conversation counts as unread only within the last 30 days,
  so day one doesn't bold a year of history); awaiting = the conversation's
  last message is inbound — the ball is in your court (derived, one batched
  CCommunication query per page). Unread rows read bold with the inbox dot;
  the record's Communications tab button carries its unread count; opening a
  thread clears both immediately.
- **Forward** (record compose): the thread view gains ↪ Forward — a
  Gmail-style forwarded block (From/Date/Subject/To + the message), nobody
  pre-selected, "Fwd:" subject, and a forward with no added comment sends
  (the forwarded block IS the message — the empty-body guard now knows).
- **Attach from documents** (record compose, when the document integration is
  on): a picker over the record's Documents tab — no download/re-upload
  round-trip. Chips carry ``{documentId}``; the SERVER fetches the original
  bytes at send time through the same record-scoped path as the Download
  action (Google-native files go as their Office equivalent), and a fetch
  failure BLOCKS the send (the ET-131 contract). Archived documents and
  already-attached ones stay out of the picker; document chips persist in
  the compose draft.

## [0.104.0] — 2026-07-19

**Session-tool display names** (Doug's ruling): **Mentor Sessions →
"Client Management"**, **Partner Sessions → "Partner Management"**,
**Sponsor Sessions → "Funder Management"** — on the portal home page, each
app's page heading, and the browser-tab titles (all read from
`DomainConfig.title` / the portal app list). Routes, packages, slugs, and
team gates are unchanged (`/mentorsessions` etc.). Subtitles touched
minimally ("client engagements", "funders you manage"); the CRM entities
keep their sponsor naming, and deeper sponsor→funder copy (grid columns,
Sponsor Notes) was deliberately not swept.

## [0.103.0] — 2026-07-19

**feat(directory): add a Partners directory** (`CPartnerProfile`) as a fourth
Workspace directory — `/directory/partners/`, inline-editable for owned records
(no handoff), filters `partnershipStatus` + `partnershipType`. The engine is
unchanged (columns/detail read live from the CRM layout); routes + the static
mount + the portal launcher tile all derive from the `DIRECTORIES` registry, so
adding the config is all it took. The portal's directory list is now built from
the registry (a new kind appears automatically). Verified live against crm-test
(14 partners; columns Name/CBM Partner Manager/Primary Partner Contact/Last
Contacted; detail panels Overview + Partner Profile). 791 tests green (2 new).

## [0.102.0] — 2026-07-19

**fix(directory): the detail pop-up's overlay covered the whole page on load,
blocking access to every directory grid.** `.dir__modal` (and
`.dir__filterpanel`) set `display: flex` in CSS, which overrides the `hidden`
attribute's UA `display: none` — so the full-screen modal backdrop rendered
immediately and intercepted all clicks. Fixed with `[hidden] { display: none
!important; }` so the attribute is authoritative. Verified with a REAL mouse
click (the prior stub-harness pass used JS `.click()`, which bypasses an
overlay — an attribute check `el.hidden === true` is NOT the same as visually
hidden when CSS sets `display`).

## [0.101.0] — 2026-07-19

**Edit-loss protection extended to the session editor** (Doug's follow-up
to 0.99.0 — the most-typed surface in the app). Frontend-only.

### Added
- **Draft autosave**: as the user works in the session editor, changed
  fields AND a changed attendee selection stash to localStorage — an
  existing session under its id (`cbmEditDraft:…:CSession:<id>`), a new
  session per record (`…:CSession:<recordId>:new`). Reopening offers a
  "You have unsaved changes to this session from earlier" banner
  (Restore them / Discard); restored fields count as changes (sentinel
  snapshot) so an update-save sends exactly what was restored, and
  restored attendees re-check the boxes without touching the diff
  baseline. A successful save — or choosing Discard in the existing
  leave-editor confirm — clears the draft; a hidden editor never stashes
  (no late-debounce resurrection).
- **`beforeunload` coverage**: an open session editor with unsaved changes
  (the existing `editorHasUnsavedChanges` check) now also triggers the
  leave-page warning. (The in-app leave path already had the
  Save / Discard / Keep-editing confirm since v0.31.0 — unchanged.)

## [0.100.0] — 2026-07-19

**Workspace Directories — Phase 1** (the CRM-style workspace Doug asked for:
a central launcher that opens browsable directory grids in de-duplicated
browser tabs). Plan: `prds/workspace-directories-plan.md`.

- **New `directory/` package** (one engine + one router per kind, the
  `sessions/` pattern): three directories — **Companies** (Account),
  **Contacts** (Contact), **Mentors** (CMentorProfile) — at
  `/directory/{kind}`, gated by the new `WORKSPACE_ALLOWED_TEAMS` (default
  `Mentor Team`). Every read/write runs as the signed-in user, so EspoCRM
  ACL is the data scope (the Mentor Role already reads all Contacts/Accounts,
  so those grids are org-wide with no CRM change).
- **Columns + detail arrangement are read LIVE from the CRM's own layouts**
  (`EspoClient.layout` / `.i18n`, both new): the grid columns are exactly the
  CRM list view (`{entity}/layout/list`) and the pop-up shows all data in the
  CRM's own detail arrangement (`{entity}/layout/detail`) — nothing hardcoded,
  auto-syncing when a layout changes. Labels from CRM i18n (humanizer
  fallback); email/phone fields render as compose/tel links even when stored
  as varchar.
- **Grid** (server-side searched / filtered / sorted / paginated) with the
  toolbar Doug specified: **Filter** (top-left, live options from metadata),
  **Search** (top-center), **View / Edit** (top-right, act on the selected
  row; never disabled — they message on empty selection or missing
  permission). Sortable + resizable columns; row-select fills a **preview
  pane** (read-only, CRM-arranged, information-dense).
- **Detail pop-up**: all data in **view mode**, an **Edit** button switches
  to an inline editor for records the user **owns** (reuses the sessions
  Details whitelist/gate — editable scalar fields only, drifted enum values
  dropped, gold changed-dot + "N fields changed"). **Mentors** are inline
  read-only — Edit hands off to **My Mentor Profile** (own row only).
- **Portal → Workspace launcher**: the home page gains a **Directories** tile
  section (above Applications); directory + app tiles open in **stable named
  browser tabs** (`window.open(url, "cbm-…")`) so re-clicking reuses the tab
  instead of opening a duplicate. Payload adds `directories` + a per-app
  `target`.
- Verified: 789 tests green (12 new — live-layout columns, list/search/
  filter/paginate, view+edit payload, owned-record edit gate, save
  whitelist, mentor handoff, router gate); the whole read path exercised
  live against crm-test (68 companies / 128 contacts / 43 mentors); full UI
  loop (grid → preview → view → edit → save, filter, sort, launcher tab
  de-dup) verified in the stubbed-browser harness with no console errors.
  **NOT yet driven live** as a real non-admin mentor (needs a portal login);
  Phase 2 = inline Contact/Company edit is already built here, Phase 3
  (open-tab badges, saved filters) is future.

## [0.99.0] — 2026-07-19

**Edit-loss protection** (Doug approved the two recommendations after the
0.98.0 top/bottom Save bars). Frontend-only, all three session domains.

### Added
- **Discard confirmation**: Cancel on a dirty edit form (Details sections +
  the Overview notes editor) two-steps to "Discard changes?" before
  throwing typed work away; the notes editor computes dirtiness at click
  time (never trusts the debounce). A `beforeunload` guard warns before
  closing/refreshing the page with unsaved edits.
- **Draft autosave**: dirty edit-form fields autosave to localStorage
  (`cbmEditDraft:` keys, 7-day expiry — the v0.88.0 compose pattern).
  Reopening a Details form with a stashed draft shows a banner
  ("You have unsaved changes on this form from earlier" — Restore / Discard);
  restoring merges the values in and counts them as changes, so Save writes
  exactly what was restored. The notes editor reopens straight INTO its
  draft with a "Start fresh" escape. A successful save or confirmed discard
  clears the draft; late debounce ticks can't resurrect it.

### Fixed (during build)
- The new helpers originally collided with the v0.88.0 record-compose
  draft functions (`draftKey`/`clearDraft` — in one shared scope the later
  function declaration wins, silently mis-keying edit drafts) — renamed to
  `editDraftKey`/`saveEditDraft`/`readEditDraft`/`clearEditDraft`.

## [0.98.0] — 2026-07-19

**Save/Cancel at the top AND bottom of every edit form** (Doug's ruling:
saving must never require scrolling). Frontend-only.

### Changed
- The Details-tab section edit forms (strip, org cards, contact rows,
  create-contact) render a second Save/Cancel bar at the TOP of the form,
  paired with the existing sticky bottom bar; both share one state (the
  "N fields changed" narration, the dirty-gated enable, and the in-flight
  disable update together). A save error scrolls into view so it's seen
  from either bar.
- The Overview notes inline editor gets the same treatment: Save/Cancel in
  the panel header (always in reach on a tall editor) plus the bottom pair.

## [0.97.1] — 2026-07-19

### Added
- **Double-click the Overview notes panel to open the full-page View**
  (Doug's follow-up to 0.97.0: the fastest route wins). A double-click on
  a button or the drag bar keeps doing its own job.

## [0.97.0] — 2026-07-19

**Overview notes panel: height cap, drag-resize, and a full-page View**
(Doug's request for long engagement/partner/sponsor notes). Frontend-only.

### Added
- The record-notes panel body caps at **50% of the page height** by default
  and scrolls inside; a **drag bar** under it resizes the cap (min 6rem,
  max 90% of the viewport; the chosen height sticks across re-renders on
  the page).
- A **View** button next to Edit opens the complete notes in a full-page
  pop-up (92vw × 86vh — no width cap, per the ruling) that is **freely
  resizable** (drag the corner) with its own scroll; Close / Escape /
  backdrop-click dismiss it.
- **Right-click** anywhere on the notes panel opens a context menu with
  View / Edit (the assignments every-function-right-clickable convention);
  click-away / Escape closes it.

## [0.96.0] — 2026-07-19

**Edit buttons are never hidden** (Doug's ruling, extending the
never-disabled convention: a hidden button reads as a bug and generates
"the button is missing" support calls).

### Changed
- Every ACL-gated action on the Details tab now always renders and explains
  itself on click when the user lacks the CRM grant, instead of being
  omitted: the parent strip's Edit ("You don't have permission to edit the
  Partnership — ask CBM staff if you need it."), the org-card Edit
  (Company / profile cards), each contact row's Edit (names the contact),
  and each row's Remove ("…to change this record's contacts…" — the
  unrelate is a parent write; the two-step arm never starts without the
  grant). Design exclusions are unchanged (the assigned-Mentor row still
  has no Remove — that link belongs to Client Administration).
- Frontend-only; the server-side ACL verdicts and readable save-time 403s
  are unchanged. Memory updated:
  buttons-never-disabled-validate-on-click now covers hiding.

## [0.95.0] — 2026-07-18

**Record notes edit in place on the Overview** (Doug's ruling: notes are the
most important item on partners/sponsors — no trip to the Details tab).

### Added
- The Overview's record-notes panel (Partner Notes / Sponsor Notes /
  Engagement Notes — all three domains) gains an **Edit** button: the panel
  swaps to an inline editor (CBMRichText for wysiwyg notes, a textarea for
  the sponsor's plain-text notes), Save PUTs through the same whitelisted
  `/details/{entity}/{id}` path the Details tab uses, and the panel
  re-renders with the saved value — no reload, no tab switch. Cancel
  restores the read view untouched. The Details tab's cached copy is
  invalidated so it re-reads on next activation. The Edit button is always
  active — a user without the CRM edit grant gets the readable
  permission message on Save (buttons-never-disabled convention).
- `GET /records/{id}` `overallNotes` now carries `entity` + `attr` (the
  write target) alongside label/value/type.

## [0.94.0] — 2026-07-18

Reliability hardening **Phase 6 — infra/ops** — the FINAL phase of the
2026-07-17 reliability review (`reliability-review-2026-07-17.md`); the
whole P0/P1/P2 plan in `prompts/reliability-hardening-prompt-v0.1.md` is now
implemented. Doug's decisions this session: **D3 = 2 MB body cap + 30
submissions/IP/10 min**, **D4 = production-tier upgrade for both managed
DBs** (runbook written; console action is Doug's). 11 new tests (777 green);
SIGTERM drill run live (clean stop, exit 0); the pinned Docker tags verified
against both registries.

### Added
- **Web-tier startup banner + fail-fast config.** `create_app` logs the
  effective mode (environment, dryRun, store, async, staff stack, feature
  flags — the worker has had one since V2) and now REFUSES to boot two
  contradictory configs that used to fail silently at runtime:
  `ESPO_DRY_RUN=false` without `ESPO_API_KEY` (every CRM call 401'd) and
  `ASYNC_DELIVERY=true` without `DATABASE_URL` (silently fell back to sync).
- **Public intake limits (D3).** `/api/*/intake` rejects bodies over 2 MB
  early (Content-Length, before buffering; the volunteer form keeps an 8 MB
  cap for its in-JSON base64 resume) and rate-limits each IP to 30
  submissions per 10 minutes (in-memory sliding window; readable 413/429
  responses; `INTAKE_MAX_BODY_MB` / `INTAKE_RATE_LIMIT` /
  `INTAKE_RATE_WINDOW_SECONDS`, 0 disables). Previously the edge passed
  ≥60 MB bodies into `request.json()` and a token-varying bot could write
  unbounded rows.
- **Worker graceful shutdown.** SIGTERM/SIGINT finish the current item,
  stop claiming (mid-batch items return via lease expiry), and exit
  cleanly — every deploy used to kill the worker mid-delivery and roll the
  duplicate-create dice.
- **`metrics()` windowed latency**: `recentAvgLatencySeconds` over the last
  50 completions, so a fresh regression is visible next to the lifetime
  average.
- **DEPLOYMENT.md "Reliability operations"**: the D4 backup decision +
  restore runbook (both DBs are dev-tier = NO backups today — the console
  upgrade is the open action); DO uptime/alert guidance for the new
  `/healthz` worker fields (alert when `worker.lastHeartbeatAgeSeconds`
  exceeds ~120s); the worker `instance_count: 1` invariant; the
  overlay-recovery paragraph naming which secret VALUES are unrecoverable
  (ESPO_API_KEY, SESSION_SECRET, SA JSON, APP_ENCRYPTION_KEY,
  ESPO_PROVISION_PASSWORD).

### Changed
- **Schema comes from Alembic only.** The web app and worker no longer run
  `create_all()` at boot — a fresh environment booted before its migrate
  job used to build current tables with no `alembic_version` stamp,
  wedging every later `upgrade head`. Missing tables now surface as
  visible capture 503s / worker cycle errors until the migration runs.
- **Docker base images pinned**: `python:3.12.8-slim` +
  `ghcr.io/astral-sh/uv:0.10.6` (the uv that generated `uv.lock`) — a
  rebuild months later gets the same toolchain; bump the pins deliberately.
- **`GDRIVE_IDENTITY` is a `Literal["user","service"]`** — a typo now fails
  the boot loudly instead of silently meaning "user".

## [0.93.0] — 2026-07-18

**Sponsor editing parity with the 0.91.0 partner fixes** (Doug's follow-up
ruling). Frontend-only.

### Changed
- **Curated Sponsorship edit form** (`DETAILS_LAYOUTS.CSponsorProfile`,
  `noExtras`): Sponsorship (last contribution / last contacted) + a
  full-width **Sponsor notes** editor — `CSponsorProfile.description` IS the
  sponsor-notes field (it feeds the Overview's Sponsor Notes panel), so it
  stays editable under that label instead of being excluded like the
  partner's. The record name and the computed total-contribution's currency
  companion are excluded (the figure itself stays on the strip).
- **Sponsor-domain Company form/view hides `description`, `cClientNotes`,
  and the Account-level `cSponsorNotes` twin** — client-specific notes have
  no place on a sponsor's company, and notes typed into the Account twin
  could never reach the Overview. One notes field, and saves reflect on the
  Overview immediately (the 0.91.0 `refreshRecordViews` covers all domains).

## [0.91.0] — 2026-07-18

**Partner editing fixes** (Doug's report: partner notes typed in the edit
screen never showed on the Overview; the edit screen exposed client
notes/description fields that don't belong on a partner).

### Fixed
- **A Details-tab save now refreshes the Overview** (`refreshRecordViews`
  after every section/contact save): the record payload is re-fetched and
  the Overview + Sessions tabs re-render, so Partner Notes (and any other
  edit) appears immediately instead of only after a full page reload.
- **One Partner Notes field.** The partner domain's Company form carried the
  Account-level `cPartnerNotes` twin — notes typed there could never reach
  the Overview (which reads `CPartnerProfile.partnerNotes`). The twin is
  retired from the partner Company form/view; the Partnership form's Partner
  Notes is the one notes field and feeds the Overview panel.

### Changed
- **Curated Partnership edit form** (`DETAILS_LAYOUTS.CPartnerProfile`,
  `noExtras`): Partnership (status/type/cadence + dates) · Value & goals ·
  a full-width Partner notes editor — replaces the generic "Additional
  details" dump. The record name is excluded (mirrors the company; the
  header shows it).
- **`CPartnerProfile.description` is server-excluded** from the Details view
  (`_ENTITY_EXCLUDED`) — it holds the intake form's enum-drift triage note
  (the CEngagement.description precedent); a smuggled write is dropped.
- **Partner-domain Company form/view hides `description` and `cClientNotes`**
  ("Client notes") — client-specific fields have no place on a partner's
  company. The Account layout's empty "Notes" group collapses. (Sponsor
  domain untouched — its Company form still shows them; flag if unwanted.)

## [0.92.0] — 2026-07-18

Reliability hardening **Phase 5 — Drive + intake-pipeline residuals**
(P1-13 + the P2 Drive/intake items, per
`prompts/reliability-hardening-prompt-v0.1.md`). 16 new tests (766 green,
incl. the "lying Drive" simulations); no new migration; the docs store's new
surface round-tripped on live local Postgres.

### Fixed
- **Drive uploads are create-safe (P1-13; strategy: pre-generated ids,
  documented in `docs/service.py`).** Every upload pre-assigns a
  server-generated id (`files.generateIds`): a retried create can't
  duplicate (a 409 on the duplicate id resolves to the already-committed
  file), and when the upload RESPONSE is lost after Drive committed — the
  orphan-then-user-retry-duplicates window — the rollback target is still
  known and the file is deleted before the error surfaces. Non-idempotent
  creates WITHOUT a pre-set id are never blind-retried; a failed folder
  create re-runs find-or-create instead (a committed-then-5xx'd folder is
  found, not duplicated).
- **A stale cached record folder self-heals.** A folder deleted in the
  Drive console used to 404 every subsequent upload for that record
  forever; the upload now clears the folder cache
  (`DocumentStore.clear_folder_cache`), rebuilds the path, and retries
  once.
- **The grants engine enforces the access model against org-wide shares
  (docs-F9).** Non-inherited `group`/`domain`/`anyone` permissions — never
  justified by the CRM, which entitles individual people only — are revoked
  like any stray grant (previously a console-added domain share survived
  every reconciliation). The nightly reconciliation also alerts when the
  SAME folder keeps erroring on consecutive passes (silent grant drift),
  not just on removals.
- **The document content proxy streams original downloads.** `?original=true`
  now streams the stored bytes in chunks (both the session tools and
  `/mentoradmin`) instead of buffering whole files — a few concurrent large
  downloads could OOM a small instance. Google-native files (no native
  bytes) keep the buffered export path, which Drive itself caps.
- **The docs LIST endpoint gained the per-record ACL read (docs-D6).**
  Upload/content/refresh already read the parent as the user; the list
  didn't — document metadata (filenames, uploaders, Drive links) was
  enumerable across ACL boundaries by anyone past the team gate.
- **Intake residuals:** a DB outage at accept now logs the payload at ERROR
  (its only copy at that moment) and answers a controlled 503 "please
  retry" instead of a raw 500; malformed JSON answers 422; the
  sync-with-store path delivers through `ResumableClient` (P1-8 — a partial
  failure carries progress, so an /ops redrive RESUMES instead of
  duplicating the plain creates); `Sponsor` joined the
  `Contact.cContactType` schema-drift contract (the sponsor orchestrator
  has written it since 2026-06-22); and the info-request description APPEND
  is guarded by a named progress step (`ResumableClient.mark_step` /
  `run_step_once`) so a re-delivery can't double-append staff-visible text
  (pipeline-M1).

## [0.90.0] — 2026-07-18

### Fixed
- **Applied email templates no longer betray themselves through mismatched
  fonts** (Doug's report: EspoCRM fills the placeholder fields in a
  different font color/style than the authored template text — the
  recipient could tell it was a template). Root cause: EspoCRM's template
  editor wraps hand-typed runs in styled spans (font-family/size/color)
  while substituted placeholder values land outside them, and the app kept
  those inline styles verbatim. The template parse
  (`comms/templates.parse_template`, both compose surfaces) now
  **neutralizes all font-identity styling** in the rendered body —
  font-family, font-size, color, background, and legacy `<font>` tags —
  so the authored text, the filled-in values, and whatever the user types
  next all render in the compose's one default font, like a personally
  written email. Structure survives (bold/italic via font-weight/style,
  links, lists, headings, non-font inline styles such as margins).
  The user's own SIGNATURE deliberately keeps its authored styling
  (`sanitize_template_html` is unchanged for that path — a signature's
  look is the sender's own design, not a template tell).

## [0.89.0] — 2026-07-18

**Partner Sessions: all partners, Partner Notes on top, Partner Manager
quick-email** (Doug's three requests).

### Changed
- **The partner grid lists ALL partners** the signed-in user's CRM ACL can
  read (`DomainConfig.list_all` — a plain paginated `CPartnerProfile` list
  replaces the managed-partners reverse-link read; `profileFound` is always
  true, so a team member without a linked CMentorProfile still sees the
  shared list). Visibility is governed CRM-side by team permissions — see
  the CRM prerequisites below.
- **The Overview's record-level notes panel always renders** (all three
  domains): an empty Partner Notes / Engagement Notes / Sponsor Notes field
  now shows the panel with a muted "No … recorded yet." placeholder at the
  top of the notes pane, above the session summaries, instead of omitting
  it (blank wysiwyg markup like `<p><br></p>` counts as empty).

### Added
- **Partner Manager grid column** (partner domain): links to the manager's
  standard CMentorProfile pop-up, whose CBM/personal email rows open the
  quick-compose — a partner manager is two clicks from an email. The
  mentor-domain Assigned Mentor link now shares the same config-driven
  mechanics (`DomainConfig.list_manager_id_attr`).
- **New partner intake submissions stamp the Partner Management Team** onto
  the created CPartnerProfile (`PARTNER_TEAM_NAME`, default
  `Partner Management Team`) so team-scoped roles see new partners.
  Best-effort: an unresolvable team (the intake API role has no Team read
  grant yet) logs a WARNING and never blocks the application.

### CRM prerequisites (to activate the all-partners visibility)
1. Partner Management Team role: `CPartnerProfile` read scope → **team**
   (or all).
2. Backfill existing CPartnerProfile records' Teams field with
   `Partner Management Team` (the app only stamps NEW intake-created ones).
3. Grant the intake API role (`CustomAppAPIRole`) **Team read** so the
   intake form can resolve the team id (until then partners are created
   without the stamp, logged as a WARNING).

Version-race note: this feature's `core/config.py` (`partner_team_name`) and
`sessions/frontend/app.js` (overall-notes placeholder + manager-link comment)
halves were swept into the parallel session's 743a3db (v0.87.0) release
commit — HEAD is coherent at/after this release's commit.

## [0.88.0] — 2026-07-18

**Compose email overhaul** — every finding from the compose-UX review, both
surfaces (the session tools' record compose + the shared quick-compose
widget), per Doug's "do them all" + resizable-at-90% ruling.

### Added
- **Cc/Bcc** end-to-end: reveal links on the recipients line (both dialogs);
  server support through `send_message`/`send_quick_message`/`build_mime`
  (Bcc header — Gmail delivers and strips it), the Espo Email write-back
  (`cc`/`bcc` fields), and both request schemas. An address duplicated
  across lists keeps its strongest slot (To > Cc > Bcc); a Cc-only send
  promotes to To.
- **Draft protection**: closing a compose with real content (Escape, ×,
  backdrop, Cancel) asks "Discard this draft?" first; every draft also
  autosaves to localStorage (debounced, 7-day expiry, keyed by record+reply
  or app+recipient) and restores on reopen with a "Start fresh" escape —
  a crash, tab close, or session expiry never loses a typed message.
- **Reply improvements** (record compose): the original message rides into
  the draft as a quoted block ("On <date>, <name> wrote:"), **Reply all**
  appears when the thread has multiple participants (own mailbox excluded),
  and Cancel/close returns to the conversation view instead of dumping out.
- **Recipient hygiene**: `Name <email>` parsing, comma/semicolon splitting,
  address-shape validation with the bad tokens named; a live "Sending to N
  recipients (2 To, 1 Cc)" summary in the pinned footer; All/None toggles
  when a record has >5 contacts.
- **Send-time guards** (validate-on-click, never disabled): empty body
  blocks with "Write a message first."; a missing subject or unresolved
  `{X.y}` template placeholders turn Send into a one-click-armed
  **"Send anyway"** with an amber explanation.
- **Attachments**: per-file sizes on chips + a running "Total X of 20 MB"
  line; over-cap files are refused with the file named. Upload **progress
  percent** on the Send button for big messages (XHR send path).
- **Keyboard**: autofocus lands on the first empty field, Tab is trapped
  inside the dialog, **Ctrl/Cmd+Enter sends**.
- **Template picker** is a single searchable combobox; picking **"No
  template" restores the pre-template draft** (subject/body/attachment
  chips); the placeholder warning is now amber and re-checked at send time.
- The unknown-recipient step is explicit: the button relabels to
  **"Add & Send"** while the add-to-record panel is open, the panel scrolls
  into view, and any recipient edit resets the panel. The create-contact
  row's company picker is a cached type-ahead (one /companies fetch per
  compose) instead of a full select per row.

### Changed
- **Both dialogs open at 90% of the window and are user-resizable**
  (bottom-right grip; header + Send/Cancel footer pinned, only the body
  scrolls) — the record compose had been capped at 46rem by a later CSS
  rule silently overriding the intended workspace width (styles.css:508,
  now removed), with Send/Cancel below the fold. Footer button order is
  Send-rightmost in both dialogs; validation errors show in the pinned
  footer (always visible). The compose header now names the record; the
  message editor sizes to the workspace.
- The editor-leave "Unsaved changes" prompt was generalized into a shared
  `openConfirm` helper (all labels set per call) used by both flows.

## [0.87.0] — 2026-07-18

Reliability hardening **Phase 4 — Gmail sync loss prevention** (P1-5, findings
F1–F6, per `prompts/reliability-hardening-prompt-v0.1.md`; Doug's decision
**D6 = dead-letter after 5 consecutive failing passes**). 25 new tests (740
green); migration **0009** + the new store surface verified against live local
Postgres. NOT driven against live Gmail (by design this phase) — live
re-verify items listed in CLAUDE.md.

### Fixed
- **The sync cursor can no longer advance past a failed message.** A message
  whose ingest fails (Gmail fetch error, CRM 400 like the robert.cohen
  length rejections) now HOLDS the mailbox cursor: the next pass re-reads it
  (Message-ID dedup makes the replay cheap) instead of silently losing it
  forever. Failures are counted per message (`failed` in the pass totals —
  the incident pass had logged "0 sync errors"); after **5 consecutive
  failing passes (D6)** the id is dead-lettered — skipped, logged at ERROR,
  visible in `/ops/api/metrics` (`gmailSync` block), recoverable via
  `GMAIL_RESYNC` (which also resets the failure tracking). Webhook alerts
  fire when a message keeps failing (2nd pass) and again on dead-letter.
- **`last_synced_at` only advances on a fully-successful pass.** It is the
  expired-cursor backfill window source — the error path used to bump it,
  so a two-week mailbox outage would have re-queried "since yesterday" and
  silently skipped the whole span.
- **History pagination never skips unfetched pages.** When the page cap
  truncates a long history listing, the cursor now saves the last PROCESSED
  entry's id (resuming next pass) instead of the current tip, which
  permanently skipped everything unfetched after a long outage.
- **Gmail transport hardening.** `GmailClient` gets the DriveClient
  treatment: bounded exponential backoff on 429/5xx honoring Retry-After
  (quota bursts during backfills previously surfaced as runs of per-message
  failures); one shared HTTP connection per client lifetime (a sync pass no
  longer re-handshakes TLS per call; the sync closes clients per mailbox);
  and sends get their own 120s timeout sized for ~27 MB bodies with NO
  retries (non-idempotent — a retry could double-send; full send idempotency
  is out of scope, Gmail's API has no dedup token for messages.send).
- **Empty conversation shells are reused, not duplicated.** A conversation
  whose first message create failed was unfindable (CConversation has no
  thread-id field), so the retry minted a duplicate shell — the five
  hand-deleted crm-test shells. A local `(mailbox, thread id) →
  conversation` map (Postgres, migration 0009) now makes shells findable;
  no CRM build needed.
- **A confirmed send to non-contacts can no longer orphan its thread.** The
  include override is persisted BEFORE the best-effort write-through ingest
  (resolving/creating the conversation via the thread map) — previously one
  Espo blip during write-through meant the override was never recorded and
  the sync could never match the thread (unknown recipients match nothing).
  A write-through failure now also surfaces in the compose dialog ("sent,
  but it may not appear here yet") instead of silence.

## [0.86.0] — 2026-07-18

Reliability hardening **Phase 3 — staff-tool write chains** (P1-9/11/12 + six
P2 items, per `prompts/reliability-hardening-prompt-v0.1.md`; Doug's decision
**D5 = the exclude unlink runs as the signed-in user**). 20+ new tests (723
green + PG integration with migration **0008** run live); the assign-repair
flow and the session-create warning verified in the stubbed-browser harness;
the membership TTL verified against real local sessions (TestClient).

### Fixed
- **P1-9 — a half-assigned engagement is repairable in-app.** When Client
  Administration's stale-guard trips but the stored mentor EQUALS the
  requested mentor (a previous assignment died mid re-homing), Assign now
  runs a **repair**: the idempotent re-homing re-executes and a
  repair-labelled stream note posts, instead of the 400 that left the state
  unfixable. The response (and grid notice) say "repair run"; the engagement
  record itself is not rewritten, and a mentor who has since paused new
  clients can still have their own assignment finished.
- **P1-11 — /ops redrive is guarded and audited.** `store.redrive` only
  accepts `needs_attention` / `retry` / `held_honeypot` rows (redriving a
  completed row re-delivered CRM side effects; a processing row raced the
  live worker into duplicate creates); redrive/discard record the acting
  username in the new **`acted_by`** column (Alembic **0008** — pre-deploy
  migrate) so "who discarded this?" is answerable from the row itself.
- **P1-12 — stale cookie entitlements expire.** A new middleware re-reads the
  session's team membership from the CRM (as the user) on staff API requests
  once the stamp is older than **`MEMBERSHIP_REFRESH_SECONDS`** (default
  900); a dead/revoked token clears the session → 401. Closes the hole where
  a staffer removed from a team kept app access by bookmarking an app — /ops
  worst of all, since it makes no CRM calls that would ever catch it.
- **Own-profile resolution tests membership, not the first collaborator.**
  `resolve_manager_profile` (sessions/mentorprofile/comms) matches the user
  against ALL `assignedUsersIds` via the new `is_assigned_to` helper — a
  profile listing someone else first no longer makes the mentor's own profile
  unresolvable on the collaborators shape.
- **Calendar id-before-invite.** The Google Calendar hook now creates the
  event QUIETLY (no attendees, `sendUpdates=none`), persists the event id to
  the CRM, and only then patches the attendees in with `sendUpdates=all`. A
  failed id write-back deletes the never-invited event (no orphan, no
  double-invite on the next save); a failed invite patch reports
  `inviteError` on a successful save (re-save retries). The hook stays
  best-effort throughout.
- **Session-create follow-up failures are warnings, not phantom errors.** A
  failed attendee attach after the CSession exists returns
  success-with-warning ("open the session and re-save its attendees — do not
  create it again") instead of "Could not create session", which invited a
  duplicate. The save notice shows the warning.
- **Provisioning can no longer mint duplicate Users.** `cbmEmail` is written
  onto the profile BEFORE the EspoCRM User is created, so a failed link write
  leaves the reuse guard armed for the next save (previously it minted
  `jane.doe2@…` + a second welcome email). The provisioning admin's auth
  token is now **cached per process** (re-login only on 401) — a rotated
  password no longer turns every sweep into repeated failed password logins
  that could brute-force-lock the service account.
- **The mentor status-check sweep is no longer O(mentors × engagements).**
  `verify_all_mentor_statuses` computes the engagement metrics ONCE for the
  roster and passes them through (`get_mentor(metrics=…)`).
- **Hide-conversation (exclude) is ordered and honest (D5).** The CRM unlink
  runs FIRST, **as the signed-in user** (their ACL, their name in Espo
  history — not the privileged API key), and only a successful unlink records
  the durable exclusion; a failed unlink surfaces a readable 403/502 with
  nothing recorded — the "hidden in the app, still linked in the CRM" split
  state can't happen. A store failure after the unlink reports "hide it again
  to finish".

## [0.85.0] — 2026-07-18

### Changed
- **Client Administration: the engagement grid's "Days Assigned" column is now
  "Days Pending"** — it counts whole calendar days an engagement has been
  waiting in **Pending Acceptance** (from `engagementAssignedDate`, which the
  Assign action stamps at the same moment it sets that status). Rows in any
  other status — and hand-set pending rows with no stamp — show "—"; sorting
  still defaults to longest-waiting-first. Frontend-only.

### Fixed
- The Days Pending value now actually centers under its header: the generic
  `.assign__table td { text-align: left }` rule outranked the cell's
  `text-align: center` (CSS specificity), leaving the value left-aligned.

## [0.84.0] — 2026-07-18

Reliability hardening **Phase 2 — "see the failures"** (worker liveness +
logging/telemetry, per `prompts/reliability-hardening-prompt-v0.1.md`; Doug's
decisions D1 = keep the DB-down 503, D2 = metadata-only PII logging). 54 new
assertions across 8 test files (707 green + PG integration run live); the
end-to-end trace, `/healthz` worker block, and shared log format all verified
in a local two-process run.

### Added
- **Worker liveness is externally visible (P1-6).** The worker upserts a
  one-row `worker_heartbeat` stamp each loop (Alembic **0007**); `/healthz`
  gains a best-effort `worker` block — `lastHeartbeatAgeSeconds`, `backlog`,
  `oldestPendingAgeSeconds`, `stranded` — so an external uptime check can see
  a dead/wedged worker (the in-worker alerter can't alert on its own death).
  Those reads NEVER fail `/healthz`; only the DB ping 503s (decision D1).
  `store.metrics()` counts lease-expired `processing` rows as **stranded**
  (they were invisible to every alert — the P0-1 visibility gap), surfaced in
  `/ops/api/metrics` and a new alert in `run_alert_check`.
- **One shared logging config for both processes** (`core/logging_setup.py`):
  level + logger name + seconds-precision timestamps, level from the new
  **`LOG_LEVEL`** setting (default INFO — DEBUG now reachable without a
  deploy). Kills the divergent `basicConfig`s (worker lines previously had NO
  timestamps at all).
- **Submission correlation by token.** Async accept logs one INFO line
  (slug, token, durable reference); the worker's claim / delivered / retry /
  needs_attention lines carry slug + token alongside the row UUID — one
  submission is now traceable across both processes with a single grep.
- **Actor logging across the staff tools.** Every staff router's
  `_crm_failure` WARNING names the acting user; staff write successes log one
  INFO line (user, entity/id, changed FIELD NAMES — never values): sessions
  details/session saves, assignments notes/assign/reassign, mentoradmin
  mentor saves, mentorprofile own-profile saves. Portal logins log success
  AND failure (username, never the password). `/ops` redrive/discard log the
  actor. The provisioning SSE flow (mailbox + User creation — the
  highest-privilege action in the app) now logs each step server-side at
  INFO (step/status/message only — the temp password never logs).
- **The silent `except: pass` inventory now logs.** One WARNING each at the
  review's eight sites — most critically the assignments co-mentor read
  (P1-10), whose failure means the `assignedUsers` write may silently drop
  co-mentors; plus the same guard on the newer reassign path, mentoradmin's
  `reconcile_user_links` / `recordStatus` persist / status-check admin-login
  downgrade, sessions' linkedCompany fallback, comms' contact-link and
  Uncertain-stamp failures, and the portal membership fallback read.

### Changed
- **PII no longer dumps into the logs when the CRM audit write fails
  (decision D2).** With a durable store active, `log_submission`'s failure
  WARNING is metadata-only (form, token, error) — the payload is already safe
  in Postgres. The full-payload dump remains only in storeless dev mode,
  where the log line is the sole copy.

## [0.83.0] — 2026-07-18

**Meeting Transcript integration — Google Meet (Phases 1+2 of
`prds/meet-transcript-integration.md`), gated OFF by `MEET_TRANSCRIPTS`.**
Every Meet the session tools schedule gets automatic transcription turned on,
and a new worker job retrieves finished transcripts into the CRM — lighting up
the session view's Transcript zone (feature-gated since v0.37.0) and adding a
permanent Google Doc link. Inert until the CRM fields exist
(`csession-transcript-fields.md`) and the flag is set (web + worker).

### Added
- **`core/gmeet.py`** — `MeetClient` (Meet REST v2, the gcalendar
  service-account + DWD pattern, scope `meetings.space.created`): space lookup
  by meeting code, auto-transcription enable (`spaces.patch`), conference
  records filtered by meeting code + start-time window, paged transcript
  entries + participants; pure helpers for meeting-code extraction and
  speaker-attributed, elapsed-timestamped, escaped transcript HTML.
- **Schedule-time auto-enable** (`sessions/gcal.py`): after the calendar hook
  creates an event with a *generated* Meet conference, the Meet space's
  `autoTranscriptionGeneration` is set ON as the organizer (Doug's ruling: no
  per-session opt-in; participants see Google's standard in-meeting notice).
  Best-effort — the result rides the existing `calendar:{...}` save notice as
  `transcription:{ok,...}`; hand-typed links are never configured.
- **Worker retrieval job** (`sessions/transcripts.py`, timer
  `MEET_TRANSCRIPTS_POLL_SECONDS`, default 1800): under the API-key client,
  finds past Meet-linked sessions still missing a transcript (window:
  `TRANSCRIPT_GIVE_UP_DAYS`, default 14 — inside Google's 30-day entries
  retention; status deliberately NOT required to be Completed), resolves the
  organizer (session's assigned users → `CMentorProfile.cbmEmail`, parent
  manager profile fallback), fetches the ended transcript via a provider seam
  (`TranscriptSource` — Meet now, Zoom can slot in later), and writes back
  `sessionTranscription` + `transcriptDocUrl` in one update (oversize
  transcripts clamped at a paragraph boundary with a note pointing to the
  Doc). Best-effort per session; nothing is stored for retries — a session
  simply stays a candidate until it resolves or ages out.
- **Session view**: a copyable "Transcript document" row in the facts grid
  (feature-detected `transcriptDocUrl` selected by `get_session`).
- **CRM handoff**: `csession-transcript-fields.md` — `sessionTranscription`
  (wysiwyg) + `transcriptDocUrl` (url) + the CustomAppAPIRole CSession
  read/edit grant; Google-side prerequisites incl. the **licensing gate**
  (Meet transcripts need Business Standard+ for organizers).
- Settings: `meet_transcripts`, `meet_transcripts_poll_seconds`,
  `transcript_give_up_days`; runbook blocks in `.env.example` +
  `DEPLOYMENT.md`.

## [0.82.0] — 2026-07-17

Fix: **every mentor read "Incomplete — no User assigned to the Contact"** after
the CRM's Contact entity was switched to Multiple Assigned Users (intentional,
2026-07-16, so co-mentors can be assigned to client contacts; Account was
switched too). The switch disables the single `assignedUser` field — reads
return null (hiding every previously-stored assignment) and writes to it are
silently ignored — but the apps still read/wrote only that field on Contact.

### Fixed
- **Mentor Administration completeness** (`check_completeness`): the Contact
  check now accepts either assignment shape — the single `assignedUserId` OR
  membership in the multi-user `assignedUsersIds` — so an assigned Contact no
  longer reads as unassigned (and the "different User" rule is a membership
  test). An unreadable Contact now reports only the read failure, not a bogus
  "no User assigned" on top.
- **Save-time reconciliation** (`reconcile_user_links`): the Contact write
  carries both shapes and MERGES into the contact's existing `assignedUsers`
  (co-mentor stamps survive; the disabled single field is ignored harmlessly).
- **Client Administration re-homing**: `Contact` joined `USES_ASSIGNED_USERS`
  (dual-write everywhere); Assign re-homes contacts via the merge payload and
  Reassign via the swap-merge (old mentor's User out unless a co-mentor shares
  it, co-mentors preserved) — previously the contact write was a silent no-op
  under the new schema, and before that an overwrite.

### Added
- **"Update Mentor Status" heals the roster**: the sweep runs
  `reconcile_user_links` per mentor (best-effort) before recomputing
  completeness, so one click re-stamps every Contact from its member's User
  and flips the drifted Incomplete records back to Complete.

## [0.81.0] — 2026-07-17

Client Administration: **Reassign Mentor** — replace an engagement's primary
mentor from the grid, with full access re-homing and a history stamp.

### Added
- **Row selection + Reassign Mentor button.** Clicking a grid row selects it
  (click again to deselect); the new toolbar button acts on the selected row.
  Never disabled: no row selected, or a row with no mentor yet, gets a notice
  explaining what to do instead.
- **Right-click context menu on every row**, covering all row functions:
  View details, Reassign mentor… (assigned rows) / Assign mentor… (unassigned
  rows, same picker driving the existing assign endpoint), Edit notes, and
  Refresh list. Right-click also selects the row; Escape/click-away closes.
- **Mentor picker dialog** (assign + reassign modes): eligible mentors with
  capacity labels, the current mentor excluded in reassign mode; confirming
  with nothing selected shows an inline "Select a mentor first."
- **`POST /assignments/api/engagements/{id}/reassign`** →
  `service.reassign_engagement`: validates the new mentor to the same bar as
  an initial assignment (Active + accepting + linked User) and requires an
  existing, different mentor; swaps `mentorProfile`; re-stamps
  `engagementAssignedDate`; and re-homes access so the new mentor can edit
  everything — engagement + every related Contact + CClientProfile + Account
  (swap-merge on `assignedUsers`: old mentor's User out unless a co-mentor
  shares it, co-mentors always preserved — the v0.76.1 merge rule) + every
  CSession on the engagement (old User removed except from sessions they
  personally own, the remove_comentor convention). `engagementStatus` is
  deliberately untouched (no re-acceptance round). Downstream failures are
  per-record best-effort (`reassignmentErrors`), reported in the UI and the
  note. DOC-09 Drive grants re-derived after, like assign.
- **History**: a stream note on the engagement with Doug's required wording —
  "Mentor X was replaced with Mentor Y on MM/DD/YYYY by user NAME." (date in
  Cleveland time) — plus the re-homing outcome.
- After a successful reassign, the MentorAssignmentNotice compose opens for
  the NEW mentor (same silent-fallback behavior as assign). 6 new tests.

## [0.80.0] — 2026-07-17

Client Administration layout pass (Doug's review of 0.79.0). Frontend-only.

### Changed
- **User profile corner.** "Signed in as …" + Sign out moved to the upper
  right of the page header, where a typical account chip lives; the old
  toolbar row is gone.
- **One control line.** Review Mentors + Refresh moved down onto the same
  horizontal line as the Status filter, with a new **full-text search** box
  between them: filters the loaded rows live across engagement name, status,
  client, contact, mentor name, notes, and the created/assigned dates. A
  search with no matches shows "No engagements match your search."
- **Buttons are never grayed out** (Doug's ruling, product-wide going
  forward): the Assign button is always active; clicking it without choosing
  a mentor shows a notice naming what's needed and focuses the dropdown
  (replaces the disabled-until-selected gating).

## [0.79.0] — 2026-07-17

Client Administration engagement grid: fill the window, show how long ago each
assignment happened, and offer the assignment-notice email right after an
Assign. Frontend-only (no API/schema change).

### Added
- **Days Assigned column** between Assigned Date and Notes: the number of whole
  calendar days between the engagement's assigned date and today (local
  calendar, matching the Assigned Date display). Unassigned / unstamped rows
  show "—". Sortable like the other columns; the first click puts the
  longest-assigned rows on top.
- **Assignment-notice compose after Assign.** When an assignment succeeds, the
  standard quick-compose dialog opens with the mentor's CBM email address as
  the To: recipient and the EspoCRM **MentorAssignmentNotice** template
  pre-applied (subject/body rendered server-side, `{Person.*}` resolved from
  the To address, signature re-appended, template attachments chipped). Silent
  best-effort: if the template doesn't exist or its parse fails, the blank
  compose opens instead (no error note); if app-sending is unavailable
  (Gmail integration off / no CBM mailbox) nothing opens. The shared
  `quickmail.js` widget gained `composeIfEnabled(email, {template})` +
  template pre-selection for this — available to every quickmail surface.

### Changed
- **The engagement grid fills the window.** The page is a full-height flex
  column: the grid takes all vertical space left under the toolbar/filters and
  scrolls internally with a sticky header, so a large monitor shows more rows;
  the footer stays put. The page's width cap was removed (density ruling: never
  max-width a page). On a short window the grid keeps a 12rem minimum and the
  page scrolls as before.

## [0.78.0] — 2026-07-17

Mentor Sessions grid: accept an engagement in place, and reach the mentor
personally from the pop-up. 9 new tests (662 green); both flows verified in
the stubbed-browser harness (arm → accept → row re-renders Assigned + success
notice; stale 400 → readable error + grid reload; peek shows Personal email
as a compose link right after CBM email). Not yet driven against the live CRM.

### Added
- **Personal (home) email in the mentor pop-up.** The Assigned Mentor peek
  (grid column, Overview rail — every `CMentorProfile` pop-up) now shows the
  mentor's linked Contact's email address as a **"Personal email"** row right
  after the CBM address, rendered as the standard compose/mailto link, so a
  colleague can email them personally in two clicks. Best-effort: no linked
  Contact, or a forbidden Contact read, just omits the row
  (`sessions/service.peek` + `_mentor_personal_email`).
- **Accept an engagement from the grid's Status column.** A mentor-domain
  engagement in **Pending Acceptance** renders its status cell as an amber
  pill button: first click arms it ("Accept — set to Assigned?"), second
  click moves the engagement to **Assigned** via the new
  `POST /{slug}/api/records/{id}/accept` (registered only where the domain
  declares the transition — `DomainConfig.list_status_accept`, mentor only).
  The server re-reads the status first and rejects with a readable 400 when
  the row went stale (nothing written — the v0.72.1 stale-guard shape); the
  frontend then reloads the grid. A best-effort stream note stamps the
  acceptance into the engagement's history naming the acting user (the
  v0.74.0 audit-trail convention). Written as the signed-in user, so the
  mentor's own ACL applies (mentors are in the engagement's assignedUsers).
- The mentor pop-up's kind label now reads "Mentor profile" (was the raw
  entity name `CMENTORPROFILE`).

## [0.77.0] — 2026-07-17

Reliability hardening **Phase 1** — the four P0 findings of the 2026-07-17
reliability review (`reliability-review-2026-07-17.md`; kickoff prompt
`prompts/reliability-hardening-prompt-v0.1.md`) plus the worker-traceback
logging fix. 13 new tests (653 green); poisoned-row drill run live against
local Postgres (worker survives, marks `needs_attention` with a traceback,
delivers the rest; sync-mode worker verified not claiming).

### Fixed
- **P0-1 — a poison payload can no longer crash-loop the worker.** Payload
  validation now runs inside the classify-and-route net: a submission the
  current schema rejects (e.g. a form schema tightened after capture) is a
  permanent failure routed to `needs_attention` instead of an escaping
  `ValidationError` that killed the process (and, via the lease, re-killed it
  every ~15 minutes forever, invisibly). A new top-level guard
  (`worker.run_cycle`) additionally ensures NO exception — store failure,
  claim error, anything — can kill the delivery loop: it logs the traceback
  and continues after the poll interval.
- **P0-2 — the documented rollback no longer double-delivers.** The worker's
  claim loop is gated on `ASYNC_DELIVERY`: with the flag off (sync mode, the
  documented instant rollback) the web tier delivers synchronously and the
  worker no longer also claims the same `pending` rows — previously both
  delivered every submission concurrently, duplicating CRM records. The
  worker stays up (monitoring/comms timers keep running) and logs a mode
  banner naming the disabled claim loop.
- **P0-3 — CRM transport failures now surface as `EspoError`.** Every
  `EspoClient` HTTP call funnels through one `_request` helper that wraps
  httpx transport exceptions (DNS, connect, TLS, timeout) as
  **`EspoTransportError(EspoError)`** — message names the operation + CRM
  host, never credentials. Previously raw `ConnectError`/`ReadTimeout`
  bypassed every `except EspoError` net: the intake sync path 500'd without
  `mark_failed`, staff routers' `_crm_failure` mapping was skipped (blank
  500/edge-504 exactly when the CRM was slow), `refresh_membership`'s
  fail-open didn't fire (the portal went down with the CRM), and assignments'
  per-target error accumulation aborted mid re-homing. All of those nets now
  catch outages too; the worker keeps classifying transport errors as
  transient (retryable).
- **P0-4 — sessions Details PUT gained the missing entity allowlist.**
  `PUT /{slug}/api/details/{entity}/{id}` now rejects any entity outside the
  domain's configured `details_entities` + `Contact` with a 404 (mirroring
  the peek allowlist; 404 so probing can't confirm entity names). It was a
  generic write proxy bounded only by the caller's CRM ACL — and the Mentor
  Role deliberately carries `CMentorProfile edit=all`, so any Mentor Team
  member could set `mentorStatus`/dues/compliance on anyone's profile,
  bypassing the mentorprofile whitelist and the Mentor Administration gate.

### Added
- **Worker `needs_attention` rows are now diagnosable from /ops.** Permanent
  failures log with the full traceback (`log.exception`) and store a
  traceback tail alongside the message in `last_error` — a code bug (e.g.
  `KeyError`) no longer lands as an unusable four-character string.

## [0.76.2] — 2026-07-17

### Fixed
- **`{CMentorProfile.name}` in email templates now resolves** (Doug's live
  report: selecting a template referencing the mentor name warned
  "Some placeholders couldn't be filled: {CMentorProfile.name}"). EspoCRM's
  parse only substitutes entities present in its render context —
  `{User.*}` = the sender, `{Person.*}`/`{Contact.*}` = the recipient,
  `{Parent.*}` + the parent's own type = the record — and CMentorProfile is
  none of those. The parse API accepts ONE extra record
  (`relatedType`/`relatedId`, added to the context under its own type), so
  the app now passes the **record's manager profile** automatically: the
  engagement's assigned mentor / the partner or sponsor manager
  (`parent_manager_link`, now set on all three domains), falling back to
  the **sender's own linked profile** (also what the record-less
  quick-compose uses). `comms/templates.related_manager_profile`;
  best-effort — an unresolvable profile just leaves the token + warning.
  Template-author guidance added to communications-tab.md (placeholder
  cheat sheet: {CMentorProfile.*} = the record's mentor/manager,
  {User.name} = whoever is sending, {Person.*} = the recipient,
  {Parent.*} = the record). 6 new/updated tests (612 green).

## [0.76.1] — 2026-07-17

### Fixed
- **Client Administration: assigning a mentor no longer strips co-mentor
  access from the client profile / company.** The re-home step wrote
  `assignedUsersIds: [<new mentor>]` to CClientProfile and Account — a hard
  overwrite that silently revoked the co-mentor `assignedUsers` stamps the
  session tools maintain on those records (the engagement write already
  merged co-mentors since v0.51.0; the client records didn't). The re-home
  now MERGES: each record's existing assigned users are kept and the new
  mentor + the engagement's co-mentors' users are folded in
  (`assignments/service._merged_assignment_payload`). Contacts were never
  affected (they take only the single `assignedUserId`).

### Added
- **Co-mentor stream notes name the acting user.** The engagement-stream
  notes posted on co-mentor add/remove (v0.74.0) now say who did it
  ("… via the session tools by Jane Staff") on every variant — success,
  no-linked-user, and stamp-failure. The Note's author already identifies
  the actor in the stream UI; naming them in the text keeps the history
  self-contained in API reads, exports, and quotes.

## [0.76.0] — 2026-07-17

### Added
- **Documents: CRM integration and lifecycle (DOC-MGMT Phase 3, PRD v1.3).**
  Three pieces, closing the PRD's phased plan:
  - **Drive access grants (DOC-09, the v1.3 access model):** the app now
    maintains per-person, folder-level **Commenter** grants on record
    folders, mirroring CRM entitlements — engagement folders → the assigned
    mentor + co-mentors, partner/sponsor folders → their manager, and
    `Mentors/` (Contact) folders → **no one** (application-only). Grants are
    issued/revoked best-effort by the same app actions that change the
    entitlement (Client Administration's Assign, the session tools'
    co-mentor add/remove, first upload for a record) with Google's sharing
    emails suppressed, and a **nightly reconciliation job** in the worker
    (`GDRIVE_RECONCILE_SECONDS`, default daily) re-derives the complete
    grant set from the CRM, corrects both directions of drift, logs
    corrections, and alerts on removals. Active only under
    `GDRIVE_IDENTITY=service` (the ruled access model). New:
    `docs/grants.py`, `docs/reconcile.py`, DriveClient permission methods.
  - **Archive / restore (DOC-07):** the Documents tabs' Archive button is
    live (two-step confirm) — the Drive file moves to the record folder's
    `/_Archived` subfolder FIRST, then the row's status flips (a mid-failure
    moves the file back — Doug's ruling: the two are never left
    inconsistent); the row leaves the default list, an **"Include archived"**
    toggle reveals archived rows (dimmed, "Archived" tag), and **Restore**
    reverses both steps. Hard deletion stays out of the app. New endpoints
    `POST …/documents/{id}/archive|restore` + `?includeArchived=` on the
    list/refresh, in the session tools and `/mentoradmin`.
  - **CRM link write-back (DOC-08):** on upload, the record's
    `documentsFolderUrl` field (CEngagement + Contact) is set to the record
    FOLDER's permanent Drive link (one stable link per record, D-05).
    Feature-detected from CRM metadata — inert until the field is built
    (spec handoff: `documentsfolderurl-crm-field.md`); idempotent (no write
    when it already matches); self-healing best-effort per Doug's ruling (a
    failure heals on the next upload or the nightly re-check — no retry
    queue). Written as the app's API user.

  Verified in unit/router tests (43 new; 649 total green) and both UIs in
  the stubbed-browser harness (archive → toggle → restore loops, two-step
  confirm, no console errors). **NOT yet driven against the real shared
  drive/CRM** — activation prerequisites (SA drive membership, human-member
  removal, `GDRIVE_IDENTITY=service` on web + worker, the CRM field build)
  are in `GDRIVE-DOCS-SETUP.md` Task 6.

## [0.75.1] — 2026-07-17

### Added
- **Communications grid: sortable + resizable columns** — the same
  capabilities the Sessions grid gained in v0.72.0, applied to the record
  detail's conversation list. All four headers (Status / Participants /
  Conversation / Last activity) sort (first click sorts — text A→Z, Last
  activity newest-first — second reverses, ▲/▼ + `aria-sort`); columns resize
  via the drag grip on each header's right edge (reuses
  `makeColumnsResizable`; first drag freezes widths via `table-layout:
  fixed`). Default widths give Participants generous room (26%); the head is
  built once and kept across tab revisits, so resized widths and the sort
  choice survive leaving and returning to the tab. Sample-data scaffold
  (comms off) unchanged. Verified in the stubbed-browser harness (sort
  orders + indicator movement, drag widens only the dragged column, grip
  clicks never sort, widths/sort persist across a Sessions↔Communications
  round trip, row click still opens the thread; no console errors). Note:
  the `app.js` half was swept into the parallel session's v0.75.0 release
  commit (068f44d) — this release carries the matching CSS, which HEAD
  needs for the grips/arrows to position correctly.

## [0.75.0] — 2026-07-17

### Added
- **Email signatures in every compose dialog.** The signature is the user's
  **EspoCRM `Preferences.signature`** (Doug's rulings 2026-07-16: EspoCRM
  Preferences as the source; auto-insert on open; re-append after a
  template; editable in My Mentor Profile). Gmail never appends its own
  signature to API-sent raw MIME, so the compose seeds it instead:
  - Both dialogs (record compose + the shared quick-compose) open a new
    message with the signature at the bottom of the rich-text body — plain
    editable text from there. It rides the existing `GET /mailbox` response
    (`signature`, sanitized; `comms/service.user_signature`, best-effort).
  - Applying an **email template** replaces the body with the rendered
    draft and **re-appends the signature below it** (EspoCRM's own compose
    behavior) — templates shouldn't carry their own sign-off.
  - A body still equal to the untouched seeded signature counts as
    **empty**: picking a template right after opening doesn't ask
    "Replace current content?", and the quick-compose's "Write a message
    first" guard still fires.
  - **My Mentor Profile gains an "Email signature" panel** (CBMRichText,
    own Save, placed above Internal CRM description): reads/writes the
    caller's own EspoCRM Preferences via new
    `GET/PUT /mentorprofile/api/signature` (sanitized server-side; users
    can already write their own Preferences — no grant work). Non-mentor
    staff can author theirs in EspoCRM → Preferences → Email Signature;
    the compose reads it wherever it was written.
  - Verified in the stubbed-browser harness (seed on open, no-prompt over
    the seed, re-append after template, prompt over real content, sent
    body carries the signature, quick-compose empty-guard, profile panel
    load/edit/save; no console errors) + 12 new tests (600 green). NOT yet
    driven live.

## [0.74.0] — 2026-07-16

### Added
- **Stream notes: app-side assignment and co-mentor changes now leave a durable
  audit line in the engagement's Espo history.** The staff tools act as the
  signed-in user, so their writes were indistinguishable in the stream from
  hand edits in the CRM UI by the same person — the root of the 2026-07-16
  double-assignment forensics. New `core/stream.post_stream_note` posts a Note
  (`type=Post`) parented to the engagement, best-effort (a rejected note never
  fails the operation). Client Administration's Assign posts "Assigned to X via
  the Client Administration app — status set to Pending Acceptance; re-homed …
  N/N contact(s), client profile, company" (with per-target no-link/FAILED
  detail and an error count); the session tools' co-mentor add/remove post what
  was granted/revoked and to how many records.

### Fixed
- **Adding a co-mentor now grants them access to the client's records, not just
  the engagement** (Doug's defect report): the Details tab's CBM Contacts + Add
  stamped the co-mentor's user into `CEngagement.assignedUsers` only — the
  related contact(s), client profile, and company kept only the original
  mentor, so under read-own roles the co-mentor couldn't see/work them.
  `sessions/service.add_comentor` now also merges the user into
  `assignedUsersIds` on every related contact, the CClientProfile, and the
  Account (resolved via `clientOrganization` with the client profile's
  `linkedCompany` fallback for intake-created engagements); `remove_comentor`
  un-stamps them symmetrically (unless shared with the assigned mentor or a
  remaining co-mentor). Only the multi-user collaborators field is touched —
  the single `assignedUser` (primary owner) is never changed. Per-record
  best-effort; the stream note reports the actual stamped count. CRM
  prerequisite: the entity must have "Multiple Assigned Users" enabled —
  Contact was missing it on prod (Doug enabled it 2026-07-16); crm-test should
  be checked for parity.

## [0.72.1] — 2026-07-16

### Fixed
- **Client Administration: a stale browser can no longer overwrite a saved
  assignment.** The Assign action (`assignments/service.assign_engagement`)
  now re-reads the engagement before writing anything and rejects the call
  with a readable message when it already has a mentor (names the current
  mentor) or its status is no longer `Submitted` (names the current status) —
  previously a second browser/tab whose grid predated another user's
  assignment would silently re-assign the engagement, reset it to Pending
  Acceptance, re-stamp `engagementAssignedDate`, and re-home its
  contacts/client/account to the second mentor (observed live as a
  double-assignment in an engagement's Espo history). Nothing is written on
  rejection; the frontend re-fetches the grid on any 400 from Assign so the
  stale row immediately shows the real state.

## [0.72.0] — 2026-07-16

### Added
- **Sessions grid (record detail → Sessions tab): sortable, resizable, with a
  Participants column.** Every column header sorts (same interaction as the
  Client Administration grids: first click sorts — text A→Z, When
  newest-first, Duration numeric — second click reverses; ▲/▼ + `aria-sort`);
  columns resize by dragging a grip on each header's right edge (first drag
  freezes current widths via `table-layout: fixed` so one column's change
  doesn't reflow the rest; widths live on the `th`s, surviving re-renders and
  sorts; grip clicks never trigger a sort). New **Participants** column lists
  each session's attendees, widest by default (28% vs Session's 22%) — the
  names were already fetched for the Overview note feed, so `get_detail` just
  mirrors them onto the session rows (`participants`), zero extra CRM calls.
  All three domains (shared frontend). Verified in the stubbed-browser
  harness (sort orders incl. numeric duration + blank-participants rows,
  indicator movement, controlled drag → only that column widens, no stuck
  drag state, no console errors). Note: the `app.js` half of this feature was
  accidentally swept into the parallel session's v0.71.0 release commit
  (e01d4cd) — this release carries the matching headers/CSS/backend, which
  HEAD needs for the grid to render correctly.

## [0.73.0] — 2026-07-16

### Added
- **Documents: Download action — the original file, for the locally
  installed application** (Doug's report: downloading from the xlsx viewer
  yielded the PDF *rendering*, not the spreadsheet — the browser PDF
  viewer's own download button saves what's displayed; and the
  convert-on-view round-trip is slow when the goal is working with the
  file, not reading it). A browser can't launch Excel/Word directly
  against a remote file, so the equivalent: every document row (session
  tools + Mentor Administration) gains a **Download** action, and the
  in-app viewer header gains **"Download original"** — both stream the
  stored file's EXACT bytes (`?original=true` on the content proxy,
  `Content-Disposition: attachment`), formulas and all, no conversion, no
  conversion delay; the user opens the download in whatever their machine
  has installed for the type. Google-native files (no native bytes)
  download as their Office equivalent — Sheets → `.xlsx`, Docs → `.docx`,
  Slides → `.pptx` — matching Drive's own Download behavior
  (`GOOGLE_NATIVE_DOWNLOADS`; `DriveClient.export_file` generalizes the
  PDF export). Same immutable browser-cache headers, versioned URL.
  6 new tests (590 green); verified in the stub harness (row + viewer
  buttons, attachment download without page navigation).

## [0.71.0] — 2026-07-16

### Added
- **Documents: service-account identity mode + in-app Office viewing**
  (Doug's rulings: users must NOT have Google Drive access — membership was
  never granted broadly, so the PRD's impersonate-the-manager model only
  ever worked for actual drive members; and Office files must be viewable
  in-app).
  - **`GDRIVE_IDENTITY=service`** (new env, default `user` = the old
    behavior): the service account performs ALL Drive operations as ITSELF
    — managers need no shared-drive membership and no Drive access of any
    kind; the app's CRM ACL check is the sole viewing/upload gate, and the
    app-level `uploaded_by` still records the real person (a missing
    `cbmEmail` no longer blocks anything in this mode — it was only ever
    needed as the impersonation subject). **Activation: add the service
    account's `client_email` as a member (Content Manager) of the "CBM
    Documents" shared drive, then set the env on the web component.**
  - **Office formats (Word/Excel/PowerPoint + OpenDocument + CSV) now view
    in-app**: the server converts on view — `files.copy` with conversion to
    the matching Google editor format (a temp file), `files.export` to PDF,
    temp deleted even on failure — and streams the PDF into the same
    viewer. The stored original is never modified (D-04 holds; this is
    read-time conversion). First view of an Office file costs the
    conversion round-trip (a few seconds for typical files); the browser
    cache makes repeat views instant. Files whose export exceeds Drive's
    cap surface the readable failure message.
  - Frontend: Office MIME types moved from the "can't preview" fallback to
    the viewer frame in both UIs.
  4 new tests (584 green); ruff clean; xlsx-view path verified in the stub
  harness. Open ruling (recorded in CLAUDE.md): whether Open in Drive is
  removed entirely (option 2) or backed by per-user additive grants
  (option 4) — the button currently still opens the webViewLink, which
  only works for actual drive members.

## [0.70.1] — 2026-07-16

### Fixed
- **Document uploads can no longer fail silently** (Doug's report: a
  PowerPoint upload "just stopped" and reset to the Upload button with no
  message — the exact failure couldn't be diagnosed afterward because the
  deploy had rotated the app instance and its logs; probable cause was the
  in-flight upload dying during that instance swap). Hardened on both
  surfaces (session tools + Mentor Administration):
  - Upload failures now display in the **notice bar above the table**
    (styled, scrolled into view) instead of a small line below it that
    could sit out of view; the staged file + type are kept so retry is one
    click.
  - A connection that dies mid-upload shows a plain-language "upload was
    interrupted — check your connection and try again" message (previously
    the browser's cryptic "Failed to fetch", or nothing visible).
  - Uploads switched from fetch to XHR so the button shows **live progress
    ("Uploading… 62%")** — a large file on a slow uplink no longer looks
    frozen.
  - **Client-side size gate:** picking a file over the server cap
    (`GDRIVE_MAX_FILE_MB`, now reported as `maxFileMb` on the documents
    list/refresh responses) is rejected immediately with the size and the
    limit, instead of starting a doomed upload.
  - **Server receipt log:** every upload logs who/filename/bytes at INFO
    the moment the body arrives, so the next report is diagnosable from
    `doctl apps logs` even if later steps fail.
  Verified in the stubbed-browser harness (oversize gate, success, server
  400 with the exact detail shown, dropped-connection message; button and
  staged file recover in every failure). Probe note: the DO edge accepted
  test bodies up to 60 MB, so no platform size wall sits in front of the
  100 MB app cap.

## [0.70.0] — 2026-07-16

### Added
- **Documents: in-app viewing goes live — DOC-MGMT Phase 2** (DOC-03/04/06 +
  the DOC-02 lazy refresh, per the PRD's Phase 2, adapted to the web
  architecture with Doug's rulings: in-app overlay viewer + the browser as
  the cache). In the session tools AND Mentor Administration:
  - **View (DOC-03):** each document row's View button opens a
    workspace-sized overlay rendering the file inside the app, streamed
    through a new proxy endpoint
    (`GET …/documents/{id}/content` — the parent record is read AS THE USER
    first, so their CRM ACL gates viewing; the Drive fetch then runs under
    their own delegated CBM identity, keeping the D-01 audit trail). PDFs
    render in the browser's native PDF viewer (iframe), images inline,
    plain text inline; formats the browser can't render (docx/xlsx/…)
    show a clear message with an Open in Drive button.
  - **Google-native formats (DOC-04):** Docs/Sheets/Slides have no native
    bytes — the proxy serves them via `files.export` to PDF
    (`DriveClient.export_pdf`; an export over Drive's cap surfaces the
    readable 502 + Open in Drive fallback). `checksum_md5` stays null;
    `modified_time` is the sole invalidation key.
  - **Cache (DOC-06, web adaptation — Doug's ruling):** no server-side
    cache (App Platform's disk is ephemeral); the proxy response is
    `Cache-Control: private, max-age=31536000, immutable` and the frontend
    versions the URL with the row's `modifiedTime`, so each browser holds
    the bytes, cache hits are instant with zero network, and a Drive edit
    (new modifiedTime → new URL) invalidates automatically.
  - **Lazy modifiedTime refresh (DOC-02 completion):** opening the
    Documents tab renders from metadata immediately, then fires
    `POST …/documents/refresh` — ONE `files.list` scoped to the record
    folder (`DriveClient.list_folder_files`) re-syncs each row's
    modifiedTime/checksum/view-link (`DocumentStore.update_file_state`);
    rows edited in Drive since last sync come back flagged and show an
    amber **"Updated in Drive"** tag. Best-effort: a refresh failure leaves
    the metadata render standing.
  - New service surface: `docs/service.fetch_document` /
    `refresh_documents` / `content_headers` / `is_google_native`;
    `DocumentStore.get_document` is scoped to the anchor record, so a doc
    id can never be fetched through another record's route.
  Verified: 17 new tests (57 documents tests, 580 total green) + both UIs
  driven end-to-end in the stubbed-browser harness (metadata render → auto
  refresh → flag; PDF/image/Google-native/fallback viewer modes; versioned
  URLs pick up the refreshed modifiedTime; overlay close; no console
  errors). **NOT yet driven against the real shared drive** — needs a
  deploy (see the live checklist in the session close-out). No new env
  vars, no new migration; Archive stays a disabled Phase 3 placeholder.

## [0.69.0] — 2026-07-16

### Added
- **Documents: "Open in Drive" is live** (DOC-05 pulled forward from Phase 2
  — Doug's call after the first successful live upload; the `webViewLink`
  was already stored on every row, so this is frontend-only). The button on
  each document row (session tools + Mentor Administration) now opens the
  file's Drive page in a new tab (noopener; authorization happens at click
  time via the user's Workspace session); a row without a stored link keeps
  the disabled state. View and Archive remain Phase 2/3 placeholders.
  Verified in the stubbed-browser harness (enabled state, window.open
  target/features, View/Archive still disabled).

## [0.68.1] — 2026-07-16

### Fixed
- **The session tools' Details tab no longer dies with "Could not load
  details: your account doesn't have permission…" when ONE card's entity is
  unreadable** (Doug's report — a run of these errors from staff). The
  Company (Account) / Client Business Profile card reads weren't
  403-tolerant, so a role missing a single read grant lost the whole tab.
  A card the user can't read now renders as a titled "restricted" card
  naming the entity ("no read access to Account records — ask CBM staff"),
  and a forbidden contacts read shows the same note on the Client Contacts
  card; everything else loads (`sessions/details.py`, matching the peek
  pop-ups' existing tolerance).

### Changed
- **Permission-denied errors now name the exact missing grant, product-wide.**
  New `core.espo.forbidden_hint` parses the denied CRM operation and the
  messages read "…: your CRM role is missing read access to CClientProfile
  records — ask CBM staff to grant it" instead of the generic "doesn't have
  permission to do this in the CRM". Applied to the session tools, My Mentor
  Profile, Client Administration, and Mentor Administration (the latter two
  previously surfaced CRM 403s as raw 502s; Client Administration's
  engagement-detail endpoint now also gets the 401-on-expired-session
  handling).

## [0.68.0] — 2026-07-16

### Added
- **Documents: PRD v1.2 alignment — engagement folders nest under their
  client, mentor documents anchor to the Contact, top-level display labels**
  (Doug's updated `CBM-DocMgmt-Implementation-PRD.docx` v1.1/1.2 + the revised
  Phase 1 prompt; his rulings this session: mentor documents live in **Mentor
  Administration**, and the partner/sponsor tabs stay functional under their
  own labels).
  - **Folder tree (PRD §3.2, D-07):** top-level Drive folders are now
    configurable **display labels** (`GDRIVE_ENTITY_LABELS`, default
    `Contact=Mentors,CEngagement=Clients,CPartnerProfile=Partners,
    CSponsorProfile=Sponsors`). A client-work upload resolves the
    engagement's parent client at upload time (own `clientOrganization` link
    with the client-profile `linkedCompany` fallback — the same
    `fill_company_fallback` the rest of the tools use) and lands in
    `Clients/{Client Name} (clientId)/{Engagement Name} (engagementId)/`; an
    unresolvable client nests directly under `Clients/` rather than blocking
    the upload. Mentor/partner/sponsor anchors stay single-level under their
    label.
  - **`client_record_id`** added to `app_document` (Alembic
    `0006_app_document_client`, nullable + indexed) — the parent client id,
    denormalized on engagement-anchored rows for cross-engagement client
    reporting; returned as `clientRecordId`.
  - **Mentor Administration gains a Documents tab** (`/mentoradmin` detail,
    shown when `GDRIVE_DOCS` is on): list + upload anchored to the mentor's
    **linked Contact** record (`Mentors/{Name} (contactId)/`); a mentor with
    no linked Contact gets a readable 400 before any write. New endpoints
    `GET/POST /mentoradmin/api/mentors/{id}/documents` (same raw-bytes
    contract, gates, and rollback as the session tools); View / Open in
    Drive / Archive rendered disabled (Phase 2/3).
  - 18 new/updated tests (75 documents tests total, suite green); migration +
    `client_record_id` round-trip verified against a live local Postgres;
    both UIs verified in the stubbed-browser harness. Still NOT driven
    against real Google Drive — activation checklist unchanged
    (GDRIVE-DOCS-SETUP.md; the folder tree there is updated).

## [0.67.0] — 2026-07-16

### Added
- **Email templates in every compose dialog (ET)** — per the Email Template
  Integration PRD (`prompts/email templates/…`), adapted into this app per
  Doug's rulings (target = the Communications tab + everywhere the compose
  UI shows; write-back BOTH ways; user attachments in v1; templates on the
  quick-compose too). EspoCRM renders, the app sends (Decision ET-D1 — the
  app never substitutes placeholders):
  - **Picker** in the record compose (session tools) and the shared
    quick-compose widget (assignments/mentoradmin/grid peeks): the EspoCRM
    email templates the ACTING USER may see (role/team visibility, ET-101),
    name-ordered with type-ahead filtering. New endpoints
    `GET /{slug}/api/emailtemplates` (+ the quicksend surface) backed by
    `comms/templates.py`; `EspoClient.email_template_prepare` wraps the
    EspoCRM 9.x `POST EmailTemplate/{id}/prepare` action (signature verified
    live on crm-test 9.3.6 — closes PRD open issue ET-OI-4).
  - **Rendering**: selection calls parse with the record as `{Parent.*}`
    context and the first recipient's address for `{Person.*}` (an address
    alone resolves the person — closes ET-OI-1, and is how the record-less
    quick-compose personalizes). The rendered subject/HTML body load into
    the editor as a plain editable draft; unresolved placeholders (which
    EspoCRM leaves as literal `{X.y}` tokens) trigger a review-before-send
    notice (the ET-OI-2 warning). Selecting over a non-empty draft asks
    "Replace current content?" first (ET-113); a parse failure shows a
    readable error and leaves the draft untouched (ET-114).
  - **Attachments**: template standing attachments appear as removable
    chips (ids only — bytes stay in the CRM until send, ET-B3), and users
    can attach their own local files (both dialogs; 20 MB total cap, both
    sides). At send time the server downloads retained template attachments
    as the acting user and builds a multipart/mixed message
    (`core/gmail.build_mime` attachments support,
    `comms/service.resolve_attachments`); ANY attachment failure BLOCKS the
    send (ET-131).
  - **Write-back**: on top of the existing CConversation/CCommunication
    write-through ingest, every app send now also creates a native EspoCRM
    **Email** record (status Sent, parented to the recipient's Contact when
    one matches, created as the acting user so History shows them —
    ET-140..143). A write-back failure after a confirmed send switches the
    dialog to a retry screen (`POST …/emailwriteback`) — never silent
    (ET-142).
  - **Quick-compose upgraded**: the widget's body is now the standard
    CBMRichText editor (assignments pages load the Jodit assets; plain
    textarea remains the script-load fallback), so template HTML renders
    and sends as HTML.
  - **Optional context filter via native template categories**: a template
    whose Category is named `Engagement`/`Partner`/`Sponsor` shows only in
    that domain's session-tool picker; no category or any other category
    name shows everywhere. No CRM build — admins just create/assign the
    categories. (EmailTemplate is `customizable:false` — not in Entity
    Manager, so the originally-planned custom field was impossible;
    corrected same day.)
  - Verified in the stubbed-browser harness (both dialogs: picker +
    type-ahead, apply, replace-confirm keep/replace, chip removal, local
    upload, send payload, token warning, parse-failure draft preservation,
    write-back retry loop; no console errors) + 23 new tests (549 green).
    **NOT yet driven against the live CRM/Gmail.** CRM prerequisite: the
    Partner Manager + Sponsor Manager roles need EmailTemplate read (+
    Email create) grants — Mentor Role and Standard User already have them
    (read live 2026-07-16).

## [0.66.0] — 2026-07-16

### Changed
- **Communications: conversation messages are headed by WHO WROTE THEM**
  (Doug's report: outbound showed "To: <address>", inbound the sender — so
  with a mentor and co-mentor both sending on the same engagement, the
  thread never said which of them was talking). The conversation view now
  leads every message with the sender's name (or address) for both
  directions; outbound keeps the recipients after an arrow ("Doug Bower →
  james@acme.test"). The sample-data scaffold (comms off) matches. Backend
  data was already there (`from`/`fromAddress` on every message) —
  frontend-only display change (`sessions/frontend/app.js`
  `viewConversation`).
- **Sends stamp the manager's display name on the From header** ("Doug
  Bower <doug.bower@cbmentors.org>"): `core/gmail.build_mime` gains
  `sender_name`, passed by both the record compose (`send_message`, the
  signed-in user's name) and the grid quick-compose (`send_quick_message`
  via `comms/quicksend.py`). Without it a tab-sent message's write-through
  ingest stored a bare address as the sender, so the new sender-first
  display would have shown addresses instead of names for app-sent mail
  (synced Gmail mail already carried display names). Recipients see the
  name too. Messages stored before this change keep whatever the header
  carried. NOT yet driven against live Gmail; verified by tests
  (526 green).

## [0.65.0] — 2026-07-16

### Added
- **Documents tab goes live — Google Drive document management, DOC-MGMT
  Phase 1** (PRD: `prompts/Google Drive Documents/
  CBM-DocMgmt-Implementation-PRD.docx` v1.0, adapted from its desktop-app
  framing to this web app per Doug's rulings: built into the session tools'
  existing Documents placeholder tab; Drive auth via the existing
  service-account + domain-wide-delegation stack impersonating the signed-in
  manager's own `cbmEmail` — Drive audit logs still attribute every upload to
  the real person — instead of the PRD's desktop keyring/loopback OAuth).
  Gated by **`GDRIVE_DOCS`** (+ `GDRIVE_SHARED_DRIVE_ID`; needs
  `DATABASE_URL`) — off, the tab shows a "coming soon" placeholder and the
  endpoints 503. What shipped:
  - **Upload (DOC-01):** file picker + doc-type select in the tab; raw-bytes
    POST to `/{slug}/api/records/{id}/documents`; the file lands on the
    "CBM Documents" shared drive under
    `/{Entity Type}/{Record Name} ({recordId})/` (both folder levels created
    on first upload, folder id cached via the metadata rows); native MIME
    preserved (never converted, D-04); resumable Drive upload for files over
    5 MB; Drive rate-limit/5xx retried with backoff (NFR-02). Rollback rule
    enforced: a metadata-write failure deletes the Drive file, a Drive
    failure writes no row. Uploader identity + Drive impersonation subject
    both come from the manager's CRM-resolved CBM mailbox, never request
    input. Size cap `GDRIVE_MAX_FILE_MB` (100); doc types `GDRIVE_DOC_TYPES`.
  - **Per-record list (DOC-02, partial):** filename / type chip / uploader /
    upload date, newest first, rendered from the new **`app_document`**
    Postgres table only (no Drive call; Alembic `0005_app_document`, PRD §4
    schema incl. the `(entity_type, record_id, status)` composite index).
    View / Open in Drive / Archive render disabled ("Coming soon") — they are
    Phase 2/3, deliberately not built.
  - New: `core/gdrive.py` (`DriveClient`, gcalendar pattern), `docs/`
    (`store.py` + `service.py`), 40 new tests (metadata layer incl. a live
    local-Postgres pass, folder scheme, rollback both directions,
    impersonation-subject rule, endpoint gates/validation, upload-mode
    selection). Verified in the stubbed-browser harness (list, upload
    round-trip with correct params/bytes/MIME, error + cancel paths,
    flag-off placeholder). NOT yet driven against real Google Drive — needs
    the manual prerequisites (shared drive + memberships, `drive` scope on
    the DWD grant) and a live smoke test; activation runbook in
    DEPLOYMENT.md.

## [0.64.2] — 2026-07-16

### Fixed
- **Clicking an email inside a contact/company pop-up on the GRID page now
  opens a compose dialog** (Doug's live report: contact-name pop-up → email →
  nothing happened). The v0.64.0 session-tools wiring fell back to `mailto:`
  whenever no record was open — which is every peek launched from the list
  page (contact, company, assigned-mentor columns), and a machine without a
  mail handler shows nothing at all. Grid-page peeks now use the shared
  quick-compose dialog: the session routers gained `POST /sendmail`
  (`comms/quicksend.py`, reused) and their `GET /mailbox` reports
  `sendEnabled`; the frontend delegates to the quickmail widget when no
  record is open (in-record peeks keep the full record-scoped compose).
  Verified in the stubbed-browser harness: grid peek → quick dialog →
  send payload posted; record peek → full compose over the pop-up with the
  clicked contact pre-checked.

## [0.64.0] — 2026-07-16

### Added
- **Every email address shown in the staff UIs is now a compose link** —
  clicking it opens the app's own email dialog instead of the browser's
  mailto: handler (Doug's ruling: a quick email from wherever you see an
  address). Three surfaces:
  - **Session tools**: the Details cards/contact tables, the company
    directory block, the session view's attendee grid (address is clickable,
    the ⧉ copy button stays), and the peek pop-ups all open the existing
    record-scoped compose dialog pre-filled with that address (contact
    add/create routing, reply threading, record linking all apply).
  - **Client Administration + Mentor Administration**: a new lightweight
    quick-compose modal (`frontend/shared/quickmail.js`) backed by new
    `GET /mailbox` + `POST /sendmail` endpoints on both apps
    (`comms/quicksend.py`) — sends To/Subject/Message as the signed-in
    user's own `@cbmentors.org` mailbox via the same delegated-Gmail stack
    (`comms/service.send_quick_message`). No record linking; the regular
    Gmail sync ingests the sent copy when it matches a record the sender
    manages, exactly like mail sent from Gmail itself.
  - **Fallback**: links keep a real `mailto:` href (middle-click/copy-link
    unchanged), and a plain click falls back to the browser mail handler
    whenever app-sending isn't available — Gmail integration off (the dev
    app), no CBM mailbox on the user's profile, or (session tools) no open
    record to send from. The static help@cbmentors.org support link on My
    Mentor Profile deliberately stays a plain mailto:.

## [0.64.1] — 2026-07-16

### Changed
- **Assigned Mentor grid column is a pop-up link**: clicking the mentor's
  name opens the standard mentor-profile pop-up (type, status, CBM email,
  expertise, industry), where the CBM email is a compose/mailto link — a
  co-mentor can email the primary mentor in two clicks. `list_records` rows
  carry `mentorId` (`mentorProfileId` added to the mentor-domain select).
  Verified in the stubbed-browser harness (name click → pop-up → mailto
  href present).

## [0.63.0] — 2026-07-16

### Fixed
- **Mentor Sessions grid: the Next Session column actually shows values.**
  It read the stored `CEngagement.nextSessionDateTime`, which nothing in the
  CRM populates — every row showed "—" despite scheduled future sessions.
  The 0.62.0 upcoming-sessions sweep now has no upper bound (all sessions
  from now−36h onward, soonest first, one ACL-scoped query) and the cell
  derives from it: the soonest SCHEDULED session that is today
  (viewer-local) or later. Falls back to the stored value; column sorting
  works on the derived date.

### Added
- **Assigned Mentor column** at the far right of the Mentor Sessions
  engagements grid (`CEngagement.mentorProfileName`) — a co-mentor can see
  who the primary mentor on each engagement is. Verified in the
  stubbed-browser harness (next-session derivation for today/future/none,
  mentor names render, today flag intact; no console errors).

## [0.62.0] — 2026-07-16

### Fixed
- **Overview session feed: the Upcoming / Past sections now ALWAYS render**
  when the record has any sessions (Doug's report: they showed on James
  Koran but not Randa Jackson — the old heuristic only labelled the split
  when both groups existed and one had 3+, so a record with only past
  sessions got no sections). An empty group shows a muted note ("No
  upcoming sessions scheduled." / "No past sessions yet."). A Scheduled
  session dated today files under Upcoming even after its start time
  passes.

### Added
- **Clearer temporal color coding + TODAY flagging in the session tools.**
  Upcoming session cards (and the session-view band) are now clearly blue
  (`#d8e8fc` + a navy left accent) against the neutral-gray past cards.
  A session **scheduled for today** (the viewer's local today) gets a **red
  header band with bold white text** on its Overview card and session view.
  The **engagements grid on the landing page** flags records the same way:
  a record with a session scheduled today renders its name **red + bold**
  (tooltip "Session scheduled today"). Server side, `list_records` attaches
  `sessionsNearNow` (one ACL-scoped CSession query over a ±36h window,
  best-effort) so the frontend can resolve "today" in the viewer's own
  timezone. Verified in the stubbed-browser harness (today/future/past
  cards, past-only feed shows both sections + the empty note, grid row red
  + bold only for the today record; no console errors).

## [0.61.0] — 2026-07-16

### Added
- **Mentor Sessions: the first completed session activates the engagement.**
  Saving a session with status **Completed** (create, or an edit that changes
  the status to Completed) on an engagement whose `engagementStatus` is
  **Assigned** or **Assignment Dormant** moves the engagement to **Active**
  (`sessions/service._activate_engagement_on_completed`). The engagement-status
  guard makes it a first-completed-session rule: once Active (or any other
  status a staffer set — On-Hold, Dormant, Completed, …) later saves are
  no-ops, and a notes-only edit to an already-completed session never
  re-activates a parked engagement (the frontend diffs, so an unchanged status
  isn't in the payload; the server additionally only reacts to a payload
  status of Completed). Mentor domain only — partner/sponsor parents have no
  engagement lifecycle. Best-effort like the calendar hook: a CRM failure
  (e.g. a role that can't edit CEngagement) never fails the session save; the
  save response carries `engagement:{activated,from,to|error}` and the save
  notice tells the user ("The engagement status is now Active." / could-not-
  update note). The detail view re-fetches after save, so the status badge and
  grid refresh on their own.

## [0.60.0] — 2026-07-16

### Changed
- **Communications: the compose email body is the standard rich-text editor
  (CBMRichText/Jodit).** The plain textarea in the session tools' compose
  dialog is replaced by the shared editor — bold/italic/lists/links/color/
  tables, formatted paste — and Send now transmits the message as HTML
  (`sessions/frontend` `commField`/`commBodyValue`; no backend change —
  `comms.service.send_message` was already HTML-native and derives the
  plain-text MIME alternative server-side). The compose modal widens to
  46rem to fit the toolbar and give email-writing room; the plain textarea
  remains only as a script-load fallback (plain text is upconverted
  server-side). Verified in the stubbed-browser harness (editor renders in
  the modal, formatted body arrives at the send endpoint as sanitized HTML,
  reply flow unchanged; no console errors). First live Gmail SEND from the
  tab is still an open item — unchanged by this.

## [0.59.2] — 2026-07-16

### Fixed
- **Uniform control heights + spacing in the Details edit panels** (Doug's
  report: dropdowns rendered a different height than adjacent date/text
  inputs, and some controls touched). Every single-line control (text /
  number / email / tel / date / datetime / select, incl. the time-picker
  input) inside `.sxf` is now pinned to exactly 2.4rem with border-box
  sizing; row/address/checkbox gaps unified to one rhythm (12px vertical ×
  16px horizontal; checkbox grids 8px) so no two controls touch. Applies to
  the Engagement, Company, and Client Business Profile forms alike (shared
  CSS). Verified in the stubbed-browser harness: all 45 single-line
  controls across the three open forms measure 38.4px, minimum gap between
  adjacent controls ≈16px.

## [0.59.1] — 2026-07-16

### Changed
- **Engagement panel edit form gets the mockup-v4 treatment** (completing
  the set: Company 0.57–0.58, profile 0.59.0). Full schema triage against
  live CRM metadata, `noExtras`, packable panels: **Engagement** (status /
  start date / read-only Mentor / cadence; hold-end + close date + close
  reason) | **Outcomes** (the four outcome checkboxes + revenue/employment
  increase %) on the first band, **Mentoring need & focus** (focus-area
  chips + needs description) | **Engagement notes** on the second. Fields
  that used to fall into "Additional details" now have homes. Excluded from
  EDIT (still shown on the summary strip, which composes independently):
  the record name (the page header shows it), the Assign-action date stamp,
  and the CRM/app-maintained session statistics (total sessions/hours,
  last-30-days, last/next session). Verified in the stubbed-browser harness
  (strip keeps the stats, no excluded field renders in the form, Mentor
  read-only, bands fill the window, save PUT carries exactly the edited
  fields; no console errors). NOT yet eyeballed against the live CRM.

## [0.59.0] — 2026-07-16

### Changed
- **Client Business Profile edit form gets the mockup-v4 treatment** (same
  process as the Company form): full schema triage against live CRM metadata
  — every field explicitly placed or excluded, `noExtras` (no more
  "Additional details" dump) — with the groups as packable panels
  (Business structure | Financials, Sales & market | Certifications &
  demographics, Goals; bands always fill the window). Six previously
  dumped fields got homes: State of Formation + Industry Sector + Number of
  Employees + Fiscal Year End Month → Business structure, Social Media
  Presence → Sales & market, Local Licenses and Permits → Business
  structure. The read-only Most Recent Full Year Revenue figure shows
  inside Financials. Excluded from the form (CRM untouched): the record
  `name` (intake-derived; the card title identifies the record) and the
  revenue Currency/Converted companions. `DETAILS_REMOVED_FIELDS` is now a
  per-entity map, and the profile VIEW card consumes the exclude list like
  the Company card does. Verified in the stubbed-browser harness (panels
  band + fill width, excluded fields absent even with values, all six new
  placements render, dirty dots + sticky bar narrate, save PUT carries
  exactly the edited fields incl. int + multiEnum chips; no console
  errors). NOT yet eyeballed against the live CRM.

## [0.58.1] — 2026-07-16

### Changed
- **Edit-form group panels darkened** (Doug's follow-up to 0.58.0): panel
  background `#fbfcfd` → `#f2f5f8` (border `#e7ebef` → `#dfe3e8`) so the
  groups delineate more clearly against the white card; the approved mockup
  (`prompts/company-edit-form-mockup-v4.html`) updated to match.

## [0.58.0] — 2026-07-16

### Changed
- **Details edit forms: full-width packed group panels** (design review with
  Doug; approved mockup `prompts/company-edit-form-mockup-v4.html`). The
  measured problem at ~2580px: single-column groups left ~40% of the form
  area empty (Web presence used 55% of its band), long-text fields spanned
  the whole monitor, packing orphaned fields onto random lines, and the form
  was 1,232px tall. Now each group renders as a light PANEL with a natural
  width (`grow`/`basis` on the layout group) and panels pack left-to-right —
  **every band always fills the full window width** (Doug's ruling: aligned
  right edges, no ragged panels). Wide screens put several groups on one
  band (Identity | Web presence | Addresses, Notes below; everything on one
  band on 4K); laptops stack as before. Each layout row is one flex line
  (no orphan fields); long-text cells cap at a readable 72rem inside their
  panel. Applies to all Details edit forms (Company/profile/engagement
  strip/contact rows/create-contact).

### Added
- **Changed-field dots + sticky save bar** on the Details edit forms: a gold
  dot marks each field whose value differs from what was loaded (reusing the
  save's own snapshot diff, so it exactly predicts the write); Save/Cancel
  ride the bottom of the viewport with a live "N fields changed" narration;
  Save is disabled until something actually changed. Verified in the
  stubbed-browser harness (bands fill width at 2580px and stack narrow, dot
  count rises/falls with edits and reverts, save PUT carries only the
  changed field, same-as-billing mirror + Contact Country intact, no console
  errors). NOT yet eyeballed against the live CRM.

## [0.57.1] — 2026-07-16

### Fixed
- **Edit-form width cap removed** (Doug's ruling on seeing 0.57.0: "the app
  is supposed to utilize as much of the screen as possible" — the 960px
  constraint came from prompt v0.2's standing rule 1, now reversed in the
  prompt doc's v0.3 revision). `.sxf` is full-width again with the v0.41.2
  content-sized PACKING field widths (flex wrap; a row holds as many fields
  as the screen fits). Everything else from 0.57.0 stands: the four Company
  groups in mockup order, the field triage/exclusions, Country inside both
  address blocks, the inline "Same as billing" checkbox, and `noExtras`
  (no "Additional details" dump). Verified in the stubbed-browser harness.

## [0.57.0] — 2026-07-15

### Changed
- **Company edit form rebuilt to mockup v3** (`prompts/
  section-edit-screens-prompt-v0.2.md`, approved; design target
  `prompts/company-edit-form-mockup-v3.html`). The session tools' Edit
  Company form is now the four approved groups in order — **Identity**
  (Company name 6 / Phone 3 / Email 3; Organization type / Business stage /
  Industry / SIC code ×3; Industry sector 6 / subsector 6), **Web presence**
  (Website 6 / LinkedIn page 6), **Addresses** (billing + shipping side by
  side, Country inside each block, "Same as billing" inline in the Shipping
  sub-header), **Notes** (Description + Client notes full width). Four
  fields are removed from the app's form entirely (CRM untouched): Annual
  Pledge Amount Currency, Target Population, Applicant Since Timestamp
  (system-managed), Contact Role. Standing rules (all edit forms, per the
  prompt): **`.sxf` is a centered `max-width: 960px` container** — Doug's
  approved exception to the no-width-cap ruling, which still governs pages
  and grids — with a **true 12-column grid** whose spans match the mockups
  (replaces the v0.41.2 flex packing), max ~4 inputs per row; and **unplaced
  schema fields never auto-render** (the Account layout's `noExtras` flag
  kills the "Additional details" dumping ground — placing a new CRM field is
  an explicit layout decision). Partner/sponsor domains keep their curated
  relationship groups, which now place `cPartnerNotes`/`cSponsorNotes`
  explicitly (previously reached the form via the leftovers group).
  Verified in the stubbed-browser harness: 960px centered, groups/spans per
  mockup, Country in both blocks + inherited by the Contact form, same-as-
  billing dims/mirrors/restores and the save payload carries only genuinely
  changed fields, none of the four excluded fields render even with values,
  no Additional-details group, no raw time inputs, no console errors. NOT
  yet eyeballed against the live CRM. (Race note: the `app.js` side of this
  work was swept into commit 3dc9509 (v0.56.0) by the parallel session; this
  release carries the CSS, so 0.57.0 is the version where the form actually
  renders to spec.)

## [0.56.0] — 2026-07-15

### Added
- **Session tools: pre-save prompt before auto-creating a calendar invite.**
  Saving a NEW Scheduled session (with a start time, calendar integration
  active) now pops a styled confirm — "Create a calendar invite?" — before
  anything is written: **Create & send invite** proceeds as before (Google
  Calendar event + Meet link + emailed invitations), **Save without invite**
  saves the session but skips the event entirely (for meetings the user wants
  to schedule manually; the save notice says so), **Keep editing** (or
  Escape/backdrop) returns to the editor without saving. Edits to existing
  sessions are unchanged (never prompted — the patch/cancel matrix still
  applies). Plumbing: `/session` config exposes `gcalEnabled`; the create
  POST carries `skipCalendar`; `service.create_session(skip_calendar=True)`
  bypasses the gcal hook and reports `calendar:{ok,skipped,declined}`.
  Verified in the stubbed-browser harness (prompt appears before any POST;
  all three buttons + Escape; declined save sends `skipCalendar:true` and
  shows the manual-scheduling notice; Completed sessions and gcal-disabled
  deploys save directly with no prompt; no console errors). Not yet driven
  against live Google.

## [0.55.1] — 2026-07-15

### Fixed
- **Session tools: a CRM permission rejection now surfaces as a readable
  403, never a blank 502/504.** Found during the Details-tab live
  write-through verification (crm-test, as the non-admin mentor
  matt.mentor): "+ Add → Create new contact" hit EspoCRM's `POST /Contact`
  403 (the Mentor Role has no Contact create grant) and "Select existing"
  hit `noAccessToForeignRecord` on the relate (EspoCRM requires edit on the
  contact being linked) — both came back to the browser as "Request failed
  (504)". `sessions/router._crm_failure` now maps a CRM 403 to HTTP 403
  with a plain-language "your account doesn't have permission… ask CBM
  staff" message (covers every session-tools route); real CRM 5xx still
  maps to 502. 3 new tests.

### Verified (no code change)
- **Details-tab section saves VERIFIED LIVE on crm-test as a non-admin
  mentor** — closes the section-edit-screens acceptance criterion 6 (the
  v0.41.x open item): engagement strip (`meetingCadence` enum), Client
  Business Profile (bool), and contact-row edit (`title`) each saved
  through the UI, GET-verified on a fresh CRM read, and reverted; failed
  saves keep the form open with an inline error. ACL gating confirmed on
  real permissions: the Account section came back `editable:false` (no Edit
  button on the Company card) and the engagement form's Mentor field is
  absent (read-only by design). **CRM-side gaps found (Doug to decide):**
  the Mentor Role lacks the Contact *create* grant, and linking an existing
  contact needs edit access on that contact — so both "+ Add" flows are
  unavailable to mentors until granted (staff can use them via roles with
  broader Contact access).

## [0.55.0] — 2026-07-15

### Changed
- **Communications: conversation Participants now list everyone on the
  emails, deduped by address.** Doug's ruling: knowing who was *included* on
  an email matters, not just who wrote — so the sync now folds the sender
  AND all To/Cc recipients of each ingested message into the conversation's
  participants list (previously senders only, so a client CC'd on every
  message but never replying was invisible in the column). Entries are
  stored as `Name <address>` (bare address until a message supplies the
  display name) and deduped by email address, which also fixes the same
  person appearing twice as "Jane Smith" and "jane@acme.com"; a bare-address
  or legacy name-only entry upgrades in place once the name/address is
  learned. The list clamps to whole entries within the CRM's 500-char field.
  Existing conversations backfill naturally as new mail arrives on the
  thread (`comms/sync.py`, `comms/crm.py:merge_participants`,
  `core/gmail.py` now keeps To/Cc display names).

## [0.54.1] — 2026-07-15

### Fixed
- **Details tab: saving a company/contact with a human-formatted phone number
  no longer fails.** Doug's live report on crm-test: a company update was
  rejected with "'Phone Number' has a value the CRM does not accept." EspoCRM
  only accepts E.164 (`+12165551234`), but the session tools' Details-tab
  save sent the typed value verbatim (the field spec mapped the CRM `phone`
  type to a plain varchar, losing the phone-ness). Phone-type fields are now
  normalized via `core.phone.to_e164` on save — same policy as the Mentor
  Administration Contact tab — covering the company/profile/contact edit
  forms and the create-new-contact flow. Blank still clears the field; an
  already-E.164 value passes through unchanged.

## [0.54.0] — 2026-07-15

### Added
- **"Forgot your password?" on the portal sign-in** (the single login screen
  for all the staff apps). The link opens a small reset form (username +
  email); `POST /api/portal/forgot-password` proxies EspoCRM's own
  unauthenticated `User/passwordChangeRequest` endpoint, so the CRM does the
  matching/throttling and sends its standard recovery email — the app never
  sees or sets a password. The user follows the emailed link (the CRM's
  change-password screen), then signs back in at the portal. Errors are
  exact and readable (no matching user/email; recovery disabled or a link
  already sent recently; CRM unreachable). Requires password recovery
  enabled in the CRM — probe-verified ENABLED on both crm-test and prod
  (a bogus-user request returns 404, not the disabled 403). Also styled the
  portal's login error/success messages locally (`.form-error` was only
  defined in wizard.css, which the portal doesn't load).

### Changed
- **CBMRichText (Jodit) rolled out to ALL wysiwyg fields** — completes the
  v0.50.0 POC per Doug's approval. `/mentoradmin` (Bio tab: About the mentor /
  Professional bio / Why interested) and `/mentorprofile` (About you /
  Professional bio / Why you mentor) now render every wysiwyg field through
  the shared `CBMRichText` component; the hand-rolled contenteditable editors
  remain only as a script-load fallback. mentorprofile's live website preview
  is driven by the component's `onInput` hook (Jodit toolbar actions don't
  fire a native bubbling `input`, so the form's delegated listener alone
  would miss them); mentoradmin's jump-to-issue focus handles the new editor.
  Both apps' diffed-save machinery verified intact in the stubbed-browser
  harness (snapshots stable against Jodit's async HTML normalization,
  untouched save sends no/empty changes, an edit sends only the changed
  field, live preview updates on Jodit edits; no console errors). Every
  wysiwyg surface product-wide now uses the standard editor.

## [0.52.0] — 2026-07-15

### Fixed
- **Co-mentors see ALL sessions on the engagement** (follow-up to 0.51.0,
  which made the engagement itself visible). `CSession` is read at "own" by
  the Mentor Role, so a session was visible only to the user stamped on it —
  a co-mentor couldn't see the history, and the assigned mentor couldn't see
  a co-mentor's sessions. Three stamps (mentor domain only):
  - **New sessions** stamp the engagement's whole mentor team into
    `assignedUsers` — the creator + the assigned mentor + every co-mentor —
    so everyone on the engagement sees every new session, whoever writes it.
  - **Adding a co-mentor backfills** their User onto the engagement's
    existing sessions (per-session best-effort: under edit=own the acting
    mentor can only stamp sessions they own; others are logged and skipped).
  - **Removing a co-mentor un-stamps** them from those sessions — except
    sessions they personally own (their `assignedUser`), which stay theirs.

## [0.51.0] — 2026-07-15

### Fixed
- **Co-mentors now see the engagement in their own engagement list.** Adding
  a CBM contact on the Details tab related the mentor profile
  (`CEngagement.additionalMentors`) but the engagement never appeared for
  them, for two independent reasons — both fixed:
  1. **List scope:** `/mentorsessions` read only `engagements1` (reverse of
     `CEngagement.mentorProfile` — engagements they're the ASSIGNED mentor
     of). It now also reads the co-mentor reverse link **`engagements`**
     (reverse of `additionalMentors`; link name verified live on crm-test AND
     prod) and merges the rows, deduped
     (`DomainConfig.manager_comentor_link`, mentor domain only).
  2. **CRM visibility:** the Mentor Role reads `CEngagement` at "own", which
     (with `assignedUser` disabled) means membership in the **`assignedUsers`**
     collaborators field. Adding a co-mentor now also appends their linked
     login User to the engagement's `assignedUsers` (their role's
     `assignmentPermission=team` allows assigning fellow Mentor Team members).
     Best-effort: no linked User / a rejected write keeps the relate and
     returns a readable warning the Details tab shows. Removing a co-mentor
     removes their User again — unless the assigned mentor or a remaining
     co-mentor shares it.
- **Client Administration reassignment no longer strips co-mentor access.**
  `assign_engagement` overwrote `assignedUsersIds` with just the new mentor;
  it now merges the current co-mentors' Users into the write (best-effort).

## [0.50.0] — 2026-07-15

### Added
- **Standard rich-text editor (CBMRichText / Jodit) — proof of concept on the
  session tools.** The hand-rolled contenteditable wysiwyg is replaced by a
  proper editor: **Jodit 4.13.3** (MIT) vendored at
  `frontend/shared/vendor/jodit/` and wrapped by the new shared component
  `frontend/shared/richtext.js` (`CBMRichText.create`) — full toolbar (bold/
  italic/underline/strikethrough, color, paragraph format, lists, link, table,
  hr, clear-format, undo/redo), spellcheck, silent formatted paste. CRM HTML
  is stripped on load AND on read (the app's sanitize pass, independent of
  Jodit's own filtering); an untouched editor reads back the exact
  render-time value (gesture-gated), so Jodit's async HTML normalization
  (`<b>`→`<strong>` etc.) can't fake an unsaved change or widen a save diff.
  Wired into the sessions frontend only for now (`makeInput`/`readField`
  wysiwyg path — session editor + Details tab), with the legacy
  contenteditable kept solely as a script-load fallback. Verified in the
  stubbed-browser harness (loads formatted CRM HTML, clean-back shows no
  unsaved-changes prompt, edit → PUT carries only the changed field with
  event-handler attributes stripped, new-session create sends `""` for an
  empty editor + the typed HTML, no console errors).
  **Convention (Doug's ruling): every future wysiwyg field product-wide uses
  CBMRichText** — mentoradmin/mentorprofile migration is the planned rollout
  after this POC is approved.

## [0.49.0] — 2026-07-15

### Added
- **Client Administration: column sorting on the engagements grid.** All four
  headers (Engagement / Assign to mentor / Assigned Date / Notes) are
  clickable — first click sorts (text A→Z, Assigned Date newest-first),
  second click reverses; ▲/▼ + `aria-sort` mark the active column (the same
  interaction as the Review Mentors grid). Client-side over the loaded rows;
  the sort persists across Refresh and post-assign reloads. Unsorted default
  stays the server order (newest created first).

## [0.48.0] — 2026-07-15

### Added
- **Client Administration: Assigned Date column on the engagements grid**,
  between "Assign to mentor" and Notes — when the mentor was assigned
  (`CEngagement.engagementAssignedDate`, the stamp the Assign action writes;
  shown as the local calendar date). Unassigned rows and pre-0.27.0
  assignments (which have no stamp) show "—".

## [0.47.0] — 2026-07-15

### Added
- **Mentor Administration: LinkedIn field on the Profile tab.** The mentor
  detail editor's Profile tab gains a "LinkedIn profile" input. The value is
  stored on the linked Contact's `cLinkedInProfile` (the same field the My
  Mentor Profile tool and the public-website mentor page use), so saves route
  to the Contact record; a mentor with no linked Contact gets the existing
  clear 400 before any write.

## [0.46.2] — 2026-07-15

### Removed
- **Sessions tab no longer shows the "CBM Contacts" panel** (mentor sessions
  app): the co-mentor list + add picker under the sessions table was the old
  pre-Details duplicate. CBM contacts are viewed and managed on the Details
  tab's CBM Contacts table (add/remove there is unchanged), and co-mentors
  still show on the Overview rail.

## [0.46.1] — 2026-07-15

### Added
- **Communications compose shows the From address** (session tools, all three
  domains): the compose/reply dialog's first row is now "From: <the signed-in
  user's own CBM mailbox>" so the user knows which account the message goes
  out as. New `GET /{slug}/api/mailbox` resolves it via the same
  `cbmEmail` lookup the send path uses (fetched once per page, cached); a
  profile with no CBM email shows "no CBM email on your profile — sending
  won't work" instead of an address.

## [0.46.0] — 2026-07-15

### Changed
- **Communications compose defaults to ALL record contacts as To recipients**
  (session tools, all three domains): the compose dialog now lists every
  contact on the record that has an email address as a checkbox — all checked
  by default — so the user deselects anyone to leave off rather than typing
  addresses. An "Other recipients" field takes addresses not on the record
  (they still route through the existing add-to-record / create-contact
  flow). Reply pre-checks only the address(es) being replied to; contacts
  without an email address are omitted. Send now requires at least one
  recipient (readable message instead of a server 400).

## [0.45.5] — 2026-07-14

### Changed
- **`/mentorprofile`: photo, "Mentoring since" badge, and status toggles share
  ONE horizontal top row** (badge centered between them, top-aligned) — the
  0.45.4 badge-on-its-own-line layout pushed the photo/toggles down, wasting
  vertical space.

## [0.45.4] — 2026-07-14

### Changed
- **`/mentorprofile`: the "Mentoring since" badge is now a centered line at
  the TOP of the form section** (its own row above the photo/toggles bar) —
  it previously floated vertically centered in the bar, looking unanchored.
  (0.45.3 left unused — a version-number race with a parallel session.)

## [0.45.2] — 2026-07-14

### Changed
- **`/mentorprofile`: "Mentoring since mm/dd/yyyy" moved out of the page
  header** into the top bar, centered between the profile photo and the
  status toggles — reclaims header height on smaller screens. Also (unversioned
  in 0.45.x): the footer now matches the other apps ("All rights reserved." +
  the " · " separator before "vX.Y.Z (Test/Production)").

## [0.45.1] — 2026-07-14

### Added
- **Client Administration: Internal Notes in the engagement popup.** The
  engagement detail modal gains a full-width "Internal Notes" section showing
  the grid's internal process notes (`CEngagement.description`), rendered as
  plain text with line breaks preserved (via `textContent` — markup shows
  literally). "—" when empty. The detail read selects `description` and
  returns it as `internalNotes` (distinct from `notes` = `engagementNotes`).

## [0.45.0] — 2026-07-14

### Changed
- **`/mentorprofile` layout + field pass (Doug's review):**
  - **"Show my profile on the website" and "Accepting new clients" moved to a
    prominent top-right status panel** opposite the profile photo — large
    (18px bold) toggle cards with big checkboxes that read GREEN when on and
    AMBER when off, so a mentor can't miss their visibility/availability
    state.
  - **"Mentoring since mm/dd/yyyy"** badge in the page header (read-only
    `mentorStartDate`; hidden when unset).
  - New **Personal details panel** to the right of Contact information:
    Birthday (`Contact.cBirthday`) + Spouse name (`Contact.cSpouseName`) —
    both fields verified existing on crm-test AND prod — plus Years of
    experience (moved from Mentoring preferences).
  - **Max client capacity** (`maximumClientCapacity`) is now mentor-editable,
    placed left of Pause start / Pause end in Mentoring preferences.
  - **Internal CRM description** (`description`) as a large text box at the
    very bottom. (Rendered as plain text, not rich-text: the CRM field is
    type text, so HTML markup would show as raw tags in the CRM UI.)

## [0.44.0] — 2026-07-14

### Added
- **Client Administration: click-to-edit Notes column** on the engagements grid
  (new rightmost column). Clicking a cell opens an inline editor (Save / Cancel,
  Escape cancels); notes are stored in **`CEngagement.description`** via the new
  `PUT /assignments/api/engagements/{id}/notes` endpoint
  (`service.update_engagement_notes`), written as the signed-in user. These are
  staff-internal process notes about the assignment: `description` is surfaced
  in no other user interface — the session tools' metadata-driven Details tab
  now explicitly excludes it for CEngagement (`sessions/details.py`
  `_ENTITY_EXCLUDED`), on both render and save. Note: the intake orchestrator's
  enum-drift follow-up note also lands in `description`, so it shows in the
  Notes column — by design (it is exactly triage material); editing the cell
  replaces it.

## [0.43.0] — 2026-07-14

### Added
- **My Mentor Profile release marker** — first deploy of the `/mentorprofile`
  tool (v0.42.0 + v0.42.1 below). `CMentorProfile.mentorSummary` was built on
  crm-test (Text, verified live 2026-07-14), so the feature-gated summary box
  activates there on this deploy. Prod still lacks
  `mentorTitle`/`profilePhoto`/`mentorSummary` — the tool deploys inert-ish
  there (summary box hidden by the gate; headline/photo need the prod field
  build per `cmentorprofile-summary-field.md` + CLAUDE.md).

## [0.42.1] — 2026-07-14

### Changed
- **The `/mentorprofile` website preview is now an EXACT reproduction of the
  live mentor page** (Doug's ruling: mentors edit to look good on the website,
  so the preview must be what the site renders). The page's own HTML + CSS
  (the Elementor widget on clevelandbusinessmentors.org/mentor/…, fetched
  2026-07-14) are copied verbatim into the preview — navy hero with the
  gold-ringed circular photo (gradient placeholder when no photo, same as the
  site's fallback), name + gold title line, the 1fr/2fr profile grid (gold
  "ABOUT {FIRST}" label + summary + Request-a-Mentor / LinkedIn buttons +
  Industry Experience box left; Areas-of-Expertise gold-dot list + navy-ruled
  About box right), and the navy bottom panel ("Ready to Connect with
  {first}?" / Meet All Our Mentors / Questions). Rendered at the site's
  1200px desktop width and scaled to fit the pane; expertise/industry fill
  logic mirrors the page's own script; static links are inert (a real
  LinkedIn URL opens new-tab); first name flows into all four name slots.

### Added
- **`mentorSummary` — the website's short summary paragraph, feature-gated.**
  Doug's ruling: a new dedicated CRM field feeds the left-column summary
  (distinct from `aboutMentor`). NOT built in the CRM yet — the app
  feature-detects it from metadata (`sessionTranscription` precedent): the
  editor box, reads, and saves activate on their own once the CRM team builds
  it (spec: `cmentorprofile-summary-field.md`, incl. the full page-slot ↔ CRM
  field mapping for the website feed).

## [0.42.0] — 2026-07-14

### Added
- **My Mentor Profile (`/mentorprofile`)** — a self-service tool where a mentor
  edits their OWN `CMentorProfile` + linked Contact from one screen, with a
  **live preview styled like the public website mentor page** (the CRM feeds
  the website, so the pane shows exactly what the site will render: photo =
  `profilePhoto`, name = Contact first/last, headline = `mentorTitle`,
  Areas of Expertise = `areaOfExpertise`, Industries Served =
  `industryExperience`, About = `aboutMentor`, LinkedIn = Contact
  `cLinkedInProfile`). Linked from the portal for **Mentor Team** members
  (`MENTOR_PROFILE_ALLOWED_TEAMS`, default `Mentor Team`; friendly aliases
  `/mentorprofile`, `/myprofile`).
  - **Always "me":** no record id is ever taken from the request — every
    endpoint resolves the caller's own profile server-side
    (`sessions.service.resolve_manager_profile`), and all reads/writes run as
    the logged-in user (EspoCRM enforces their ACL).
  - **Non-administrative field set** (`mentorprofile/service.py:PROFILE_FIELDS`
    — the single source for the form layout AND the server-side whitelist):
    public-profile fields (photo, headline, publish toggle, expertise,
    industries, about, LinkedIn), contact info (name/email/phone/address, on
    the linked Contact), mentoring preferences (accepting, pause window,
    business stages, languages, years), and the internal bios. Status,
    compliance, dues, capacity, departure etc. are absent from the whitelist,
    so a smuggled change is dropped. Same protections as Mentor Admin: diffed
    saves, drifted-enum sanitization with plain-language warnings, E.164
    phone, CRM-required fields enforced from metadata.
  - **Photo upload/remove** — `CMentorProfile.profilePhoto` (image field):
    JPEG/PNG/WebP/GIF ≤5 MB, uploaded immediately as an Attachment; the app
    proxies the image bytes (`GET /mentorprofile/api/photo`, new
    `EspoClient.download_attachment`) since the browser can't reach the CRM.
  - Full-width layout with a drag splitter (form left, preview right); the
    unpublished state shows a banner + dimmed preview.
  - **CRM prerequisites** (crm-test has the fields; see CLAUDE.md): prod needs
    `mentorTitle` + `profilePhoto` built; the Mentor Team role needs
    CMentorProfile read/edit-own, Contact edit-own, and Attachment
    create/read for the photo.

## [0.41.2] — 2026-07-14

### Changed
- **No page-width cap — fields pack instead** (Doug's ruling: users are on 4K
  monitors; density comes from more data per row, not a narrower page). The
  0.41.1 `max-width: 1080px` is gone. Edit-form fields are now CONTENT-SIZED
  flex items that wrap: each width class is a sensible size for that field's
  data, and a line holds as many fields as the screen fits (5+ Identity fields
  per line at ~1700px, more at 4K; graceful wrap on laptops). Checkbox sets
  flow into as many columns as fit. The postal address block keeps its fixed
  internal proportions and packs as one cell (billing/shipping side by side
  whenever they fit).

## [0.41.1] — 2026-07-14

### Changed
- **Edit-form density pass** (Doug's review of 0.41.0): forms cap at 1080px
  wide, so a span-8 street field is ~40 characters instead of 100+; tighter
  group/row rhythm. **Billing and shipping addresses sit side by side** on one
  panel (billing left, shipping right, each with its own heading) — half the
  vertical space; the Contact address block is half-width too. **Country now
  lives inside the address block** (it was orphaned in Additional details).
  Company Identity groups all three industry fields on one row (Industry |
  Industry sector | Industry subsector — subsector was stranded at the bottom)
  and gains Email address. "Same as billing" now restores the original
  shipping values when unchecked (checking still copies billing over them).
- LinkedIn field labels render as "LinkedIn …" — the label generator no
  longer splits the brand into "Linked In" (`sessions/details.py:_label`).

## [0.41.0] — 2026-07-13

### Added
- **Section edit screens (prompt v0.1 / mockup v2)** for the session tools'
  Details tab: every section/contact edit form is now a curated, grouped
  12-column layout instead of a flat auto-fill field dump
  (`sessions/frontend/app.js` `DETAILS_LAYOUTS` + `layoutForm`).
  - **Edit Engagement** — Status | Start date | Mentor (read-only — Doug's
    ruling: reassignment stays in Client Administration) | Session cadence on
    one row; every other editable engagement field in "Additional details".
  - **Edit Company** — Identity (name/website/phone; org type/stage/industry/
    sector) + Billing address + Shipping address. **On the mentor domain the
    Partnership & account group is removed by design** (Account type, Client
    status, Partner/Sponsor fields, Public announcement) and the Company VIEW
    card's Account/Cadence/Announcements rows are gone — the right column now
    carries Business + Shipping. Partner/sponsor domains keep a curated group
    of their own relationship fields (Doug's scoping ruling); the system
    discriminators (`cAccountType`/`cClientStatus`/`cCompanyType`/`type`) are
    edited nowhere.
  - **Edit Client Business Profile** — Business structure / Financials /
    Sales & market / Certifications & owner demographics / Goals, with
    checkbox sets and mockup wording.
  - **Edit Contact** — Name / Contact information / Address / Preferences &
    agreements; used by row edits AND the + Add → Create-new-contact flow
    (same grouped form, empty).
  - Uncurated editable fields always land in an "Additional details" group —
    nothing the CRM exposes becomes uneditable; a missing field skips cleanly.
- **Reusable postal address block** (billing/shipping/contact): Address line
  1 (8) | line 2 (4); City (6) | State (2, US-state select) | ZIP (4). The two
  street lines map to EspoCRM's single multi-line street field (split on
  render, rejoined on save). The shipping instance gets a **"Same as billing
  address"** checkbox — checked dims/disables shipping and mirrors billing
  values live (the CRM models this as copied values; there is no flag).
- **Time-picker standard for every time field app-wide**: datetime fields are
  now a Date input + a time field opening a popover — half-hour slots
  ("Morning" 8:00–11:30 AM, "Afternoon & evening" 12:00–7:30 PM, 4 columns,
  navy selection) with an "Other time" free-entry escape (Enter commits;
  invalid input flags red). Replaces the browser `datetime-local` control
  (and its minute spinner) everywhere in the session tools, including the
  session editor's Start (UTC round-trip and the duration→dateEnd derivation
  unchanged; required-field check still fires when date or time is missing).
- **Multi-value fields are tap-to-toggle chip selectors** (funding sources,
  sales channels, certifications, contact type, meeting type, …) — never
  multi-select list boxes or checkbox grids. Options come from the CRM field
  definitions; a stored value that has drifted out of the options still
  renders selected so a save can't silently drop it.

### Changed
- `sessions/details.py` no longer hides `name` from the field spec, so
  Company name (and other varchar `name` fields) is editable on the forms;
  Contact's `personName`-typed name is still composed from first/last. The
  view suppresses the redundant "Name" row/cell (the card title/page header
  already shows it).

## [0.40.2] — 2026-07-13

### Changed
- **New sessions pre-invite ALL related contacts, not just CBM contacts**
  (Doug's ruling, widening the CBM-only default of v0.37.1): the attendee
  picker on a NEW session starts with every client/partner/sponsor contact
  AND every CBM contact checked (`defaultAttendees()` in the sessions
  frontend). Unchecking stays an explicit choice, and — with the calendar
  integration on — the Google Calendar invitations now reach the client
  contacts by default too. Editing an existing session still shows its
  actual attendee set.

## [0.40.1] — 2026-07-13

### Added
- **The meeting link is now visible and copyable** (Doug's live report after
  the first successful calendar event: the Meet URL existed only behind the
  Start Session button, with no way to copy it). It now shows as a clickable,
  truncating URL with a ⧉ copy-to-clipboard button in two places: the
  Overview's **Next session** callout (under the date, above Start Session)
  and the read-only **session view**'s facts grid (a "Meeting link" row,
  next to Meeting type/Location). New `linkWithCopy` helper reusing the
  attendees-grid copy machinery; `addKV` gains a `copylink` type. Verified in
  the stub harness (render, href, copy-failure notice path).

## [0.40.0] — 2026-07-13

### Added
- **Sessions create Google Calendar events with Meet links.** Saving a
  **Scheduled** session in any session tool now creates a Google Calendar
  event on the manager's OWN calendar (delegated as their
  `CMentorProfile.cbmEmail` via the shared service account — the same
  domain-wide-delegation stack the comms Gmail integration uses), with a
  **Google Meet** conference whose URL is written back to
  `CSession.videoMeetingLink`, and the session's attendee contacts invited
  (Google emails the invitations, `sendUpdates=all`). Later edits to
  time/title/attendees **patch the same event**; setting the status to
  Cancelled **cancels it** (clearing the stored event id and the generated
  Meet link — a hand-typed non-Meet link is never touched, and a session with
  a hand-typed link gets an event without a Meet conference, the link carried
  in the event's location). Logging a Completed past session never creates an
  event, and a notes-only edit never touches the calendar. New:
  `core/gcalendar.py` (delegated Calendar REST client), `sessions/gcal.py`
  (the best-effort sync hook — a Google failure never fails the session save;
  the outcome rides the save response as `calendar:{ok,...}` and shows as a
  notice in the UI). **Gated OFF by `GCAL_EVENTS`** and additionally inert
  until the CRM gains `CSession.googleCalendarEventId`
  (feature-detected via metadata; CRM handoff: `csession-calendar-field.md`).
  Activation also needs the Google Calendar API enabled in the GCP project
  and the `calendar.events` scope added to the service account's
  domain-wide-delegation grant. Replaces the crm-test-only EspoCRM
  server-side calendar sync experiment (personal account) — **disable that
  before enabling this**, or sessions get double events; production never had
  it (the app owns all email + calendar operations). 28 new tests.

## [0.39.2] — 2026-07-13

### Fixed
- **Session times now convert between the viewer's timezone and UTC** (live
  report: Google Calendar meetings didn't match the time shown in the app).
  The app itself creates no calendar events — EspoCRM's server-side Google
  Calendar sync does, from the `CSession.dateStart`/`dateEnd` the app writes,
  and the EspoCRM API treats those datetimes as **UTC**. The sessions frontend
  was sending the user's local wall-clock digits verbatim (and displaying
  stored digits verbatim), so a session entered as 3:30 PM Cleveland was
  stored as 3:30 UTC and the synced calendar event landed hours off. The
  frontend datetime boundary now converts both ways
  (`sessions/frontend/app.js`: `parseNaive` parses stamps as UTC,
  `fromLocalInput`/`toLocalInput` convert the datetime-local editor value
  local ↔ UTC, `stampPlusSeconds` emits UTC for the derived `dateEnd`,
  `fmtWhen` displays local) — the app, the EspoCRM UI, and Google Calendar
  now agree, each rendering in the viewer's own timezone. Date-only values
  (e.g. `formationDate`) still parse as local calendar dates, so they don't
  shift a day. Backend unchanged (it already assumed CRM datetimes are UTC).
  **Note:** sessions saved *before* this fix stored local digits as UTC and
  remain offset until manually re-saved with the correct time (Doug's ruling —
  no backfill, since a script can't distinguish app-created sessions from
  ones entered correctly via the CRM UI).

## [0.39.1] — 2026-07-13

### Fixed
- **CBM Contacts "+ Add" never opened its menu** (Details tab, live report).
  `repaintDetails` mapped any key starting with "c" to the Client Contacts
  card — and the CBM card's own key `cbmContacts` starts with "c", so every
  CBM-card repaint redrew the client card instead and the + Add menu (and the
  pick-a-mentor panel) never appeared. Row-edit keys (`c0…`/`b0…`) are now
  matched exactly. Verified in the stub harness: CBM + Add → menu → picker
  loads; client/CBM row Edit still expand.

## [0.39.0] — 2026-07-12

### Added
- **Session tools Details tab: contacts can now be removed.** Every Client
  Contacts row and every co-mentor row in CBM Contacts gets a **Remove** action
  (two-step inline confirm — "Remove" → "Really remove?" — no browser dialogs).
  Removal detaches the relation only (`engagementContacts`/`contacts`/
  `sponsorContacts`, or `additionalMentors` for co-mentors): the contact /
  mentor profile record itself stays in the CRM. The **assigned Mentor row is
  not removable** — that link is managed in Client Administration. Remove is
  shown only when the signed-in user can edit the parent record (the unrelate
  is a parent-relation write), and is hidden while the row's edit form is open.
  New endpoints: `DELETE /{slug}/api/records/{id}/contacts/{contactId}` and
  (mentor domain) `DELETE /{slug}/api/records/{id}/comentors/{profileId}`.
  Add flows (select existing / create new / pick CBM contact) already existed
  (v0.33.0); this completes the add/remove pair.

## [0.38.2] — 2026-07-12

### Added
- **Assigned mentor on the engagement Overview** (it wasn't displayed anywhere
  on the page): a key fact on the upper-left rail, right above Meeting
  cadence, linked to a pop-up of the mentor's profile (`CMentorProfile` added
  to the peek allowlist — mentor type, status, CBM email, areas of expertise,
  industry experience).

## [0.38.1] — 2026-07-12

### Fixed
- **Company now shows for intake-created engagements** (prod report: the Agape
  — James Koran engagement had a blank Company in the mentor sessions grid
  despite the client and company existing in the CRM). Root cause: the grid —
  and the Overview / Details / contact-company stamping — read
  `CEngagement.clientOrganization`, but the client-intake orchestrator never
  wrote that link; intake puts the Account on the CLIENT PROFILE
  (`CClientProfile.linkedCompany`) only. Two-part fix: (1) the orchestrator now
  links the Account to the engagement itself on create, and (2) for existing
  records the session tools fall back through the client profile's
  `linkedCompany` (`DomainConfig.company_fallback`) — the grid Company column +
  pop-up, the Overview's aggregated Company link, the Details company card, and
  the company stamped onto added/created contacts all resolve it. Best-effort:
  a profile the user can't read just leaves the company blank.

## [0.38.0] — 2026-07-12

### Changed
- **Records open as a dedicated page — `/{slug}/record/{id}` — not a mode of
  the list** (Doug's ruling: a record in another tab must be a real page, and
  "Back to list" goes away). Clicking a record on the grid opens
  `/mentorsessions/record/<id>` (partner/sponsor likewise) in a new tab: the
  server serves the shared frontend with a `<base href="/{slug}/">` so its
  assets resolve, and the JS boots **straight into that record** — no records
  list is fetched at all on a record page, and the browser tab is titled with
  the record's name. The list page is now purely a launcher; the "← Back to
  list" button and the old `?record=` deep-link mode are removed. Session
  editor/view navigation within a record page is unchanged ("Back to record").

## [0.37.2] — 2026-07-12

### Fixed
- **CBM contacts really are invited by default now** (0.37.1's default came up
  empty on live data, found by Doug on first use). Two live-data realities the
  0.37.1 implementation missed: engagements almost never carry
  `additionalMentors` (the CBM person on the record is the **assigned mentor**
  on `CEngagement.mentorProfile`), and several mentor profiles have **no
  linked contactRecord**. The invitee set is now resolved server-side
  (`cbmContacts` on the detail read): the assigned manager's profile plus any
  co-mentors, each resolved to a Contact via `contactRecordId` with a
  fallback Contact lookup by the profile's `cbmEmail` (the comms precedent),
  deduped. Profiles that resolve to no Contact are skipped — the durable fix
  for those is linking the profile's contactRecord (or cbmEmail) in the CRM.

## [0.37.1] — 2026-07-12

### Changed
- **CBM contacts are invited by default on new sessions** (Doug's ruling): the
  attendee picker now lists the engagement's CBM contacts (co-mentors with a
  linked Contact, tagged "(CBM)") alongside the client contacts, and a NEW
  session starts with every CBM contact pre-checked — in the dirty-tracking
  baseline, so unchecking is an explicit choice. Client contacts start
  unchecked as before.
- **Session view band, refined:** the "Client Session" type chip is gone — the
  type renders only when it differs from the domain's default, so it appears
  exactly when it says something. The **status badge (Scheduled/Held/…) moves
  to the center of the band and renders larger** — it is the key value. Date
  range stays left; Start Session / Open Meeting Link stays right.

## [0.37.0] — 2026-07-12

### Changed
- **Session detail View — Doug's session-details design rulings applied
  (Display Standard §12 extended).** Every fact appears exactly once:
  - **The band carries the time RANGE** ("Thursday, July 9 — 2:00 PM–3:00 PM",
    end computed from `dateEnd`); the Duration key-value row is gone.
  - **The video link is the band's action** — "Start Session" on a future
    session, "Open Meeting Link" on a past one — not a grid row.
  - **New ATTENDEES grid** replaces the attendee name-chips: Name / Role /
    Company / Email / Phone / Status. Names open the contact peek, companies
    the Account peek; email and phone carry per-cell ⧉ copy; the zone header
    offers **⧉ Copy grid** (TSV with headers — pastes into Excel/Sheets as
    columns) and **⧉ Copy emails** (comma-separated recipient list). Role
    derives from the open record (related contact → Client, co-mentor's
    contact → CBM); Status derives from the session (Held → Attended,
    No Show → Expected, else Invited) — per-person invited-vs-attended state
    is a pending CRM modeling ruling. §12.4's "Expected attendees" wording
    stays for No Shows. The table scrolls inside its card on narrow windows.
  - **Transcript zone (§12.5 lifted, feature-gated).** When the CRM gains the
    `sessionTranscription` field, the view renders it: attached → the text in
    its own scrolling allotment with **Find in transcript** (honest match
    count, first-match jump, text-node-safe highlighting); empty → "No
    transcript is attached… paste the meeting transcript into the Transcript
    box in Edit" (omitted for Cancelled/No Show per §12.4). The editor gains
    the Transcript box the same way — `/fields` serves it only when the CRM
    field exists, so a save can never send what the CRM must reject. Until
    the field lands, nothing renders (§12.5's no-stub rule stands).
  - Backend: `GET /sessions/{id}` now answers `attendeeDetails` (email/phone/
    company via the richer `sessionAttendees` read) and
    `transcriptFieldExists`; the transcript column is selected only when it
    exists (it will be the record's longest text — it never rides reads that
    don't render it).

### Fixed
- **The session view never showed Session Notes.** It read `s.notes`, but
  `GET /sessions/{id}` serves the raw CRM name `sessionNotes` (only the
  Overview feed maps to `notes`) — so the zone always fell to the empty
  copy. Verified rendering on the stubbed-API preview harness.

## [0.36.6] — 2026-07-12

### Added
- **Records grid (all three session tools):**
  - **Company column is a link** opening the standard aggregated
    company/client pop-up (the same peek the Overview uses: Account + the
    client/partnership/sponsorship profile). Sections the user's ACL can't
    read are now **omitted** — an unassigned user just sees the company
    information, with no permission noise (this also applies to the
    Overview's Company pop-up).
  - **Records open in a separate browser tab**: the name column is a real
    link (`?record=<id>` deep link, target=_blank), so several engagements
    can be worked simultaneously. The URL tracks the open record (refresh
    stays on it; Back to list clears it).
  - Column-header sorting already existed (click to toggle ▲/▼) — verified
    working; no change.

## [0.36.5] — 2026-07-12

### Fixed
- **`EspoClient.unrelate` used a URL form this EspoCRM rejects** (found live
  while unlinking Mindy Bower from the Agape engagement: the path-suffix
  DELETE 404'd; the documented body form succeeded). Now sends the id in the
  request body. This method backs the sessions attendee sync and the
  Communications "Not related — remove" unlink, both of which would have
  silently warn-logged on failure.

## [0.36.4] — 2026-07-12

### Fixed
- **A CBM member added from compose landed under "Other Contacts"** (Doug's
  report). A member reached via the personal address on their Mentor-typed
  Contact had no mentorProfileId in the lookup (the profile scan only ran
  for @cbmentors.org addresses), so the dialog fell back to a client-contact
  link. The lookup now also resolves the profile through its Contact link,
  and a CBM member is NEVER linked as a client contact — with no co-mentor
  path (partner/sponsor domains), their row shows a disabled "Will receive
  the email" instead.

## [0.36.3] — 2026-07-12

### Fixed
- **CBM members now get the "Add" checkbox in compose** (Doug's report: no
  checkbox for a CBM recipient). Two causes: the frontend skipped
  `@cbmentors.org` addresses entirely, and the CRM lookup only searched
  Contact email addresses while a member's work address lives on their
  MENTOR PROFILE (`cbmEmail`). The lookup now matches mentor profiles too,
  and a CBM member's row shows **"Add as CBM contact"** — on the mentor
  domain, checking it adds them as a co-mentor (the record's CBM-contact
  relationship), not a client contact. The server-side send guard still
  never blocks internal addresses.

## [0.36.2] — 2026-07-12

### Changed
- **Compose dialog redesigned to checkbox rows + one Send** (Doug's design):
  every non-record recipient gets an "Add to this record" checkbox (default
  on) — an existing CRM contact of ANY type (client, non-client, CBM member)
  shows who they are and links on Send; a new address shows the
  first/last/phone/company form (existing-Account picker or new company);
  unchecked rows send as a one-off (thread still followed, conversation
  still attached). A single Send click links/creates all checked rows, then
  sends. The compose/view modal is now a workspace-sized dialog
  (min(90rem, 94vw), 16rem message area) instead of a 40rem pop-up.

## [0.36.1] — 2026-07-12

### Changed
- **Compose dialog: CRM-wide lookup before offering to create a contact**
  (Doug's refinement of the non-contact recipient flow). Each unknown
  recipient's address is first searched across the whole CRM
  (`GET /{slug}/api/contactlookup`): an existing contact gets one button —
  "Add to this record & send" (links the existing contact; no duplicate) —
  and a CBM-member match short-circuits to "Send anyway". Only a
  genuinely-new address shows the create form, which now collects first/last
  **+ phone + company** — company picked from existing Accounts
  (`GET /{slug}/api/companies`) or typed as a new name (find-or-create via
  the intake API user, mirroring the intake orchestrators' policy;
  `ContactAddIn.newCompanyName`).

## [0.36.0] — 2026-07-11

### Changed
- **Staff tools: minor CRM rejections no longer stop a save, and what does
  fail speaks plain language — never a raw 502/504.** Two layers (extending
  the non-required-enums-never-block policy to Mentor Administration):
  1. **Mentor Administration saves sanitize enums server-side** (mirroring the
     sessions engine): an enum/multi-enum value the live CRM no longer offers
     is dropped before the write — the rest of the save proceeds, the drop is
     logged, and the save response carries plain-language `warnings` that the
     editor shows in a new amber "Saved, with a note:" notice. Fails open when
     options can't be fetched.
  2. **All three staff routers (mentoradmin / sessions / assignments) translate
     EspoCRM `validationFailure` 400s** into a readable 400 naming the field
     ("The CRM did not accept the save: 'How Did You Hear About CBM' has a
     value the CRM does not accept…") via the new `core.espo.validation_message`
     helper, instead of wrapping the raw CRM body in a 502 (which the edge
     showed as a 504). Genuine server faults still 502; expired sessions
     still 401.

## [0.35.2] — 2026-07-11

### Added / Fixed

*(also folds in the same-day activation fixes originally logged as a duplicate 0.35.1):*

- **Communications live-activation fixes** (found activating on crm-test —
  the CRM entities were built + probe-verified the same day):
  - `requests` was a missing dependency of google-auth's token transport
    (latent since v0.11.0 — first live Gmail call exposed it).
  - All varchar writes clamp to the as-built 100-char CRM fields (the first
    backfill 400'd on `snippet` maxLength, storing conversations but no
    messages); spec updated with as-built lengths.
  - Gmail **drafts are never ingested** (each draft revision is its own
    message — the source of a duplicated "Re:" pair and one never-sent
    "conversation"); SPAM/TRASH skipped too.
  - Quoted chains no longer leak into stored bodies: the "On … wrote:"
    header is matched even when line-wrapped, and `>`-prefixed quoting
    inside HTML bodies is truncated.
  - **Per Doug: `bodyCleaned` is now the author's NEW TEXT ONLY** — the
    demoted quoted-reply zone is no longer stored or rendered; a quote-only/
    image-only message stores a small placeholder instead of raw quoted text.
- **`GMAIL_RESYNC` one-shot ops lever**: set on the worker + deploy to clear
  every mailbox's sync cursor so the backfill re-runs idempotently; unset
  after one pass. Used twice during activation to re-drive dropped messages.

- **Non-contact recipients: the full design** (from Doug's scenario review —
  sending from a record to someone who isn't a record contact):
  - **Thread-following ingest** (correctness fix): a message now qualifies for
    ingest when it involves a record contact's address OR belongs to a Gmail
    thread that is already a stored conversation. Replies to any
    manually-established conversation (confirmed send, "Add emails…") keep
    arriving even when the correspondent is on no contact record — previously
    they were silently skipped.
  - **Durable attachment on confirmed sends**: a send confirmed to non-contact
    recipients now writes the same include override "Add emails…" writes, so
    a resync can never drop the conversation (the Sam-Smith-test lesson).
  - **Guided compose dialog**: instead of a bare "Send anyway", the compose
    modal now routes each non-contact recipient to the right fix — add the
    address to an existing contact (the durable fix; auto-resends as a normal
    matched send), create-and-link a new contact on the record, or an explicit
    one-off "Send anyway — attach this conversation only".
  - **CBM-internal recipients (`@cbmentors.org`) are never "unknown"** —
    emailing a co-mentor/staff about the record no longer trips the guard
    (their copy dedups by Message-ID when their own mailbox syncs).

## [0.35.1] — 2026-07-11

### Fixed
- **Mentor Administration: saving a mentor 400'd (surfaced as 502/504) after
  picking a "How they heard about CBM" value.** The CRM converted
  `CMentorProfile.howDidYouHearAboutCBM` from free-text to a real enum, but the
  editor still offered a hard-coded list from the free-text era (only "Other"
  was still valid), and the frontend prefers a field's static list over live
  options — so a picked value failed EspoCRM validation and blocked the whole
  save (hit live on prod saving Allen Ingram). The static `HOW_HEARD_OPTIONS`
  list is gone; the field's options are now pulled live from CRM metadata like
  every other enum (`service.field_options`), so the dropdown always offers
  exactly what the CRM accepts.

## [0.35.0] — 2026-07-10

### Added
- **Communications: the Gmail conversation integration is BUILT** (app side —
  per `prds/communications-gmail-integration.md`; gated OFF by `GMAIL_SYNC`
  until the CRM entities + Google scopes exist):
  - **Gmail access** (`core/gmail.py`): the existing Google service account
    with domain-wide delegation, extended to `gmail.readonly`/`gmail.send`,
    minting per-mailbox tokens. The impersonation subject is always derived
    server-side (the sync's enumerated managers; the signed-in user's own
    `cbmEmail` for search/send) — never from request input. Every access
    is logged.
  - **Email cleaning** (`core/email_clean.py`): the CRM_Extender pipeline
    ported (dual-track: quotequail + BeautifulSoup structural stripping with
    the tuned edge-case guards, mail-parser-reply + regex fallback), producing
    two-zone output — the author's new content, plus the quoted reply chain
    demoted into `<blockquote class="quoted-reply">`. Signatures, disclaimers,
    and boilerplate are deleted; the raw original stays in Gmail (deep links).
  - **Sync engine** (`comms/`): per-mailbox Gmail `historyId` incremental sync
    with expired-cursor date-window backfill and new-address targeted
    backfill; scope = ACTIVE records' contact addresses only; RFC Message-ID
    dedup across co-mentor mailboxes; conversation formation (thread id +
    cross-mailbox References merge); triage (no-reply/OOO/marketing mail is
    never stored); CRM upsert as `CConversation`/`CCommunication` linked to
    the engagement/partner/sponsor + contacts, owner-stamped via
    `assignedUsers`. Runs in the delivery worker on its own timer. State in
    Postgres (Alembic `0004_comms_sync`: cursors + curation overrides).
  - **Optional AI summaries** (`comms/summarize.py`, `COMMS_AI_SUMMARY`,
    default off): Claude summaries/status/action items per conversation via
    structured outputs, refreshed when new mail arrives; failures degrade to
    `Uncertain`. No Anthropic key or data egress when off.
  - **Endpoints** (per session-tool domain): conversation list + thread read
    (as the user, ACL-enforced), record-level exclude, mailbox search +
    include-thread, add-contact-address, and **send/reply as the manager's own
    @cbmentors.org address** (proper In-Reply-To/References threading, sent
    into their real Sent folder, written through immediately; recipients
    outside the record's contacts require an explicit confirm).
  - **Frontend**: the Communications tab now renders real conversations when
    enabled (status/participants/summary list → thread view with two-zone
    bodies, action-items callout, Open-in-Gmail links, reply/compose wired,
    "Not related — remove" and "Add emails…" curation). With the flag off it
    keeps the sample-data scaffold.
  - **CRM handoff spec**: `cconversation-entity.md` (entities, links, grants,
    layouts) — the CRM-side build is the activation prerequisite, along with
    authorizing the two Gmail scopes on the delegation grant.
  Verified: 25 new unit tests (cleaning corpus, sync engine with fakes,
  endpoint gating) — 342 total green — plus the full UI loop in the stubbed
  browser harness. NOT yet run against a real mailbox or CRM (blocked on the
  CRM entities + scope authorization).

## [0.34.1] — 2026-07-10

### Added
- **Session duration across the session tools.** `CSession.duration` is
  EspoCRM's *virtual* duration type — not stored, computed as
  `dateEnd − dateStart` (presets 5 min–3 hours, default 1 hour) — so the app
  writes `dateEnd` and displays the difference:
  - **Editor (session detail form):** a **Duration** select on the
    Status/Type/Start line, with the preset choices read live from CRM
    metadata (a stored non-preset value is offered as-is so it is never
    lost; new sessions default to 1 hour). On save the frontend recomputes
    and sends `dateEnd` whenever the start or the duration changed — moving
    the start keeps the duration; the virtual `duration` key never reaches
    the CRM (`SESSION_EDIT_NAMES` now excludes it and whitelists `dateEnd`).
  - **Engagement/record view:** the Sessions tab table gains a **Duration**
    column.
  - **Session summary cards** (Overview note feed): the duration is stamped
    next to the session date in the header band.
  - **Read-only session view:** a **Duration** entry in the key-value grid.
  Sessions without a `dateEnd` (recorded before this change) simply show no
  duration. Verified in the stubbed-API browser harness (cards/table/view
  render; update sends only `dateEnd`; create sends start + 1h; moving the
  start preserves the duration) — not yet driven against the live CRM.

## [0.34.0] — 2026-07-10

### Fixed
- **The portal now reviews ALL of a user's current teams — two causes fixed.**
  Reported as "when I log in, it only shows mentor admin, even though I am also
  on other teams."
  1. **Stale cached membership.** Teams/roles were captured into the signed
     session cookie at LOGIN time and never re-checked, so a team granted in
     the CRM after sign-in stayed invisible until a full sign-out/sign-in —
     and revisiting the portal "logs you in" silently from the cookie, so it
     looked like a fresh login was ignoring teams. `GET /api/portal/session`
     now **re-reads the user's teams, roles, and admin flag from the CRM**
     (as the user, via their token — `assignments.auth.refresh_membership`)
     on every session restore and re-saves the session, so the portal links
     AND the staff apps' per-request gates always see current membership.
     Best-effort on CRM blips (keeps cached values); an expired token now
     signs the user out (401) instead of serving stale entitlements.
     Verified live against crm-test (login → session restore → CRM re-read).
  2. **`ASSIGN_ALLOWED_TEAMS` defaulted to empty**, unlike every other gate —
     a deploy (or local run) that didn't set it hid Client Administration from
     every non-admin regardless of their teams. It now defaults to
     `Client Administration Team`, matching the real team name in both CRMs
     (an env override still wins).

## [0.33.3] — 2026-07-10

### Fixed
- **Website links open the actual site in a new tab.** The contact/company
  pop-up (peek) rendered a stored bare-domain website (`agapew8loss.com`) as a
  relative href, so clicking it tried to open
  `/mentorsessions/agapew8loss.com` on the app itself. All external-link
  renders in the sessions frontend now share one `externalHref()` helper
  (prepends `https://` when the stored value has no scheme; trims whitespace):
  the peek Website/LinkedIn fields, the Company card's directory link, the
  session view's video-meeting link, and the Next-session Start button. All
  open with `target="_blank"` + `noopener`.

## [0.33.2] — 2026-07-10

### Changed
- **Phone numbers display in the standard US format `(216)-555-1234`
  everywhere in the product.** One shared formatter serves every frontend
  (`frontend/shared/phone-format.js`, loaded by the sessions / Mentor
  Administration / Client Administration apps) with a Python twin
  (`core.phone.format_us`) for server-composed text. Applied to: the sessions
  Details tab (Client Contacts + CBM Contacts tables, the Company card's
  directory block), the contact/company pop-up peek (now a `tel:` link showing
  the formatted number), the peek's copy-to-clipboard contact card,
  `/mentoradmin`'s detail summary (its local formatter — previously
  `(216) 555-1234` — now delegates to the shared one), and `/assignments`'
  engagement contact panel. Display-only: the CRM keeps storing E.164, edit
  inputs and `tel:` hrefs keep the raw value, and anything that isn't a
  10-digit US number (international, extensions) renders as-is rather than
  being mangled.

## [0.33.1] — 2026-07-10

### Added
- **Sessions apps: distinct empty state when the login has no linked profile.**
  When `/records` returns `profileFound: false` (no `CMentorProfile` has the
  signed-in user as its Assigned User, so nothing can be scoped to them), the
  grid now explains that and says an administrator must link the user — instead
  of the domain's generic "No partners/sponsors/engagements found." The message
  ships in the `/session` config (`noProfileMessage`, `sessions/router.py`).
  Diagnosed live on crm-test: a hand-created "Partner Manager" profile managed
  3 partners but had no Assigned User, so `/partnersessions` looked empty with
  no hint why.

## [0.33.0] — 2026-07-10

### Changed
- **Details tab rebuilt to the approved mockup v4 layout**
  (`prds/Details Screen files2/`): top to bottom, single column —
  1. **Engagement summary strip** (replaces the Engagement panel): a slim labeled
     bar under the tab row — Status as a navy pill, then Started / Mentor / Cadence /
     Sessions and every other engagement field that carries information (long-form
     text stays on the Overview and in the edit form; empties and "No" omitted),
     with the strip's own **Edit** flipping it into the full engagement form.
  2. **Company** and **Client Business Profile** cards: a **two-column labeled row
     grid** (fixed small uppercase labels, composed bold values with light `|`
     separators) — Company leads with a directory block (name, billing address,
     phone · website) then Business / Shipping-when-different rows, with Account /
     Cadence / Announcements (red "Not allowed" badge) on the right; the profile
     composes Entity / Revenue / Sells / On-file rows with Certifications + Funding
     chips and the quoted Client goal. Any informative field the curated rows don't
     cover still renders as a generic labeled row (columns kept balanced); empty /
     false fields are hidden except operationally meaningful negatives.
  3. **Client Contacts** card: ALL related contacts in one true table — Name
     (muted salutation + navy bold), Role chips (contact type + title), Phone,
     Email, City, Contact via, and the three acceptance flags collapsed to **one
     Agreements badge** (green "Complete" / red "N pending"); empty cells stay
     empty. Per-row **Edit** expands the full contact form inline under the row.
  4. **CBM Contacts** card: the same table (no City/Agreements) for the CBM-side
     people, populated from the real CRM relations — the assigned mentor
     (`CEngagement.mentorProfile`) + co-mentors (`additionalMentors`), each
     resolved through the profile's linked Contact (`contactRecord`) for
     phone/email; verified live against crm-test, there is no other staff link on
     the engagement.
- No page-global Edit/Save/Cancel bar remains; every section (strip, card,
  contact row) edits independently with inline errors on failure.

### Added
- **+ Add contact flows** on both contact cards. Client side: a two-option menu —
  **Select existing contact…** (live search over CRM contacts as the signed-in
  user; picking one relates it via the domain's contacts link
  (`engagementContacts` / `contacts` / `sponsorContacts`) and backfills the
  contact's company affiliation (`Contact.account`) only when it has none) and
  **Create new contact…** (the full contact form; create + link is one compound
  operation, with the company stamped at create). CBM side: select an existing
  mentor profile (attached via `additionalMentors` — new CBM people are onboarded
  through Mentor Administration, so no create-new there). New endpoints:
  `GET /{slug}/api/contacts?q=` (picker search) and
  `POST /{slug}/api/records/{id}/contacts` (`contactId` to link, `changes` to
  create-and-link), both running as the user.
- **Grid columns rework (mentor list)** — carried in from the prior session
  (previously uncommitted): Next Session (friendly datetime) + Start Date columns
  inline, Company/Client moved right; `Column.type` drives date/datetime cells.
- **Communications tab email-inbox UI scaffold** — carried in from the prior
  session (previously uncommitted): an inbox grid + view/reply/compose modal,
  **frontend-only** (no CRM email data yet; the wiring contract is documented in
  CLAUDE.md); Overview CBM contacts now link to each co-mentor's Contact pop-up
  (`coMentors[].contactId`).

## [0.32.12] — 2026-07-10

### Changed
- **Details tab redesigned: per-panel editing + summary view (no field grids).**
  The single page-global Edit / Save / Cancel bar is gone; each panel — **Engagement**
  (new, shown first), **Company**, **Client Business Profile**, and each **Contact** —
  now carries its own **Edit** button that flips only that panel into a field-level
  form with its own **Save changes** / **Cancel** (saves write through per entity;
  on a 403/error the edit view stays open and the reason shows inline).
- **View mode composes fields into readable, directory-style blocks** instead of
  label/value grids: a **Contact** reads like a directory entry (salutation + name,
  preferred name in parens, address, phone, `mailto:` email; a secondary line for
  contact type / preferred method / notification, and the privacy/terms/code-of-conduct
  flags surfaced **only when not accepted**); **Company** reads letterhead-style
  (billing address block + phone + website, then a prose line composing
  organization type / stage / industry, account facts, and a shipping line only when
  it differs from billing); **Client Business Profile** as grouped structure/financial
  summary lines, the client's description quoted, with certifications and funding as
  badge rows; **Engagement** as a status-pill header + key dates / mentor / cadence /
  session count. Empty and false fields are hidden in view mode (except the three
  acceptance flags). Edit mode keeps the full field-level form.
- A new **Engagement** panel (mentor domain) / profile-first ordering (partner/sponsor)
  leads the Details tab; the engagement's mentor / assigned users / program are read
  as display-only extras alongside the editable scalar fields.

## [0.32.11] — 2026-07-10

### Added
- **Unsaved-changes guard on the session editor.** Clicking **Back** with unsaved
  edits (any field or the attendee set changed) now opens a dialog — **Save changes**
  (persists, then returns), **Discard** (drops them, returns), or **Keep editing** —
  so you don't have to go back and press Save separately. No prompt when nothing
  changed.

## [0.32.10] — 2026-07-10

### Changed
- **Session detail View redesigned to Display Standard §12.** The page title +
  metadata strip become a **summary header card** — tinted band (per-status, reusing
  the summary card's band/chip tokens) with the humanized date, status & type chips,
  and the engagement line, over an auto-fit **key-value grid** (meeting type,
  location, video link, next session, attendees). **Session Notes** render as a
  full-width reading block (no clamp); **Action items / next steps** as the gold
  callout. Per-status variants per §12.4 (No Show → "Expected attendees", omitted
  action-items/transcript boxes rather than empty ones). The Back / ‹ N of M › /
  Edit navigation row is unchanged. Auto-generated session titles never appear.
- **Transcript zone omitted (§12.5):** `CSession` has no transcript long-text field
  yet (documented as unbuilt `sessionTranscription`), so the transcript section is
  not rendered — no stub — until the CRM field lands.

## [0.32.9] — 2026-07-09

### Changed
- **Next session** panel date now matches the session-summary format —
  "Mon, July 14 — 4:00 PM" (abbreviated weekday), with the year rule and an ISO
  hover tooltip.

## [0.32.7] — 2026-07-09

### Changed
- **Overview "Session notes" — Session Summary Display Standard (v0.2).** Each
  session renders as a two-zone card: a tinted **header band** (pale blue for a
  Scheduled *future* session, neutral gray for past/Completed/Cancelled/No Show)
  carrying the date, type & status chips, and View/Edit; and a body with an
  **attendees** column beside the notes (clamped to 4 lines) with the gold
  **Next steps** callout. Status chips: Scheduled (blue) / Completed (green) /
  Cancelled (gray) / No Show (red) — state is never color-only. Dates read
  "Weekday, Month D — h:mm AM/PM" (year omitted in the current year; ISO in the
  hover tooltip). The feed groups **Upcoming** (soonest first) then **Past** (most
  recent first), with labels when a group has 3+. A Scheduled session shows
  "Scheduled — notes are recorded when the session is held." instead of "no notes."
- New sessions default to status **Scheduled** (the CRM's Scheduled/Completed/
  Cancelled/No Show vocabulary).

## [0.32.6] — 2026-07-09

### Changed
- **Mentor grid shows all engagement statuses** (was restricted to active/pending)
  so the Status filter can offer every status; the user narrows as they like.
- **Compact header:** "Signed in as …" + Sign out moved to the upper-right corner;
  Refresh moved into the filter row — reclaiming a full toolbar row of height.

## [0.32.5] — 2026-07-09

### Added
- **Records grid: filter, sort, and richer columns.** A **Status** filter (the
  statuses present in the grid); **click any column header to sort** (toggles
  asc/desc, arrow indicator); alternating row shading for readability. The
  **Created** column is now **Start Date** (the engagement/partnership start date).
- **Primary contact is a link** — clicking it opens the contact pop-up with the
  email as a `mailto:` link (opens the user's mail client) and a combined address.
- **Copy contact details.** The contact pop-up has a **⧉ Copy** button (top-right)
  that copies a paste-ready block — name, full address, email, phone — to the
  clipboard. `service.peek` returns a `copyText` card + a combined Address field
  for contacts; `get_session`/grid rows carry the needed ids.

## [0.32.4] — 2026-07-09

### Added
- **Read-only Session view.** Clicking a session's name (in the Overview note feed
  or the Sessions tab) or its **View** button opens a view-optimized page showing
  the whole session at a glance — a compact facts grid (status, type, start,
  meeting type, location, video link, next session, topics, **attendees**) plus the
  prominent Session notes / Action items blocks. **‹ / ›** buttons (and ← / →
  keys) walk to the previous / next session so a user can quickly page through the
  record's sessions; **Edit** jumps to the editor. `get_session` now returns
  `attendeeNames` for display.

## [0.32.3] — 2026-07-09

### Changed
- **Session editor layout.** The two most important fields — **Session notes** and
  **Action items / next steps** — are now large, prominent editors side by side
  (stacked on narrow screens). Removed the meeting **End** date; **Status /
  Session type / Start** now share one line. Tighter, more efficient use of space.

## [0.32.2] — 2026-07-09

### Fixed
- **Details tab respects the user's edit permission** — reads the ACL and, for an
  `edit: own` role, checks per-record ownership; sections you can't edit are
  read-only (no doomed edit → 403). Save is per-entity with a plain-language
  permission message.
- **Attendees now read and write correctly.** `sessionAttendees` is a CRM
  *relationship*, not a select-field: reads go through the link (`list_related`,
  like co-mentors) — reading `sessionAttendeesIds` off the record always returned
  empty, which is why attendees never displayed and edits looked lost. Writes sync
  via the relationship endpoints (relate added / unrelate removed). Both the
  session editor and the Overview note feed use the link read.
- **Friendlier empty grid** — "No client engagements / partners / sponsors found"
  instead of the "ask an administrator to link your profile" error.

### Changed
- **Next session** panel: dropped the session name/type line; added a button that
  opens the upcoming session for editing — **Start Session** (also launches the
  call) when it has a video link, else **Open Session**.

## [0.32.0] — 2026-07-09

### Changed
- **Session Management — redesigned record detail into a tabbed, information-
  dense view.** Opening an engagement / partner / sponsor now shows a tab bar
  common to all three domains: **Overview · Details · Sessions · Communications ·
  Documents** (`/session` → `detailTabs`). Phase-one delivery builds **Overview**,
  **Details**, and **Sessions**; **Communications** (email/SMS threads) and
  **Documents** (uploads) ship as placeholders.
- **Details tab** — a **read-optimized** view of the org records behind a record
  (the company Account, the client/partnership/sponsor profile, and each related
  contact), with an **Edit** button that flips the whole page into a field editor
  (Save / Cancel). Fields are read **live from CRM metadata** (filtered to the
  editable scalar fields, humanized labels) so it tracks the schema; the read view
  hides empties for scannability, the edit view exposes every editable field.
  Enum/multiEnum drift is dropped on save (per the non-required-enum policy);
  each changed entity is saved with its own `PUT` as the logged-in user (ACL
  enforced). New endpoints `GET/PUT /{slug}/api/details/…` (`sessions/details.py`).
- **Overview tab** — a full-width, review-oriented screen:
  - **Facts rail** (left, resizable via a drag splitter): key identity (status
    badge, a single aggregated **Company** link, primary contact, meeting
    cadence, referring partner), session activity (start/last/next counts, focus
    areas), **Other contacts** + **CBM Contacts**, and the mentoring need.
  - The **Company** link aggregates the company Account **and** its profile
    (client business / partnership / sponsor) into one pop-up; contact/referring-
    partner links open their own pop-up (read-only `/{slug}/api/peek`, entity
    allowlisted, ACL-enforced).
  - **Overall notes** (Engagement / Partner / Sponsor Notes) above an aggregated
    **session-notes feed** — every session's notes + next steps, most-recent
    first, each stamped with date/time and its **attendees**.
  - A bold **Next session** callout (soonest upcoming session, derived from the
    records).
- Detail tabs are built from config; the standalone Contacts tab folds into
  Overview (Other/CBM Contacts) and the forthcoming Details tab.

## [0.31.0] — 2026-07-09

### Added
- **Session Management tools** — three staff-only, team-gated routes
  (`/mentorsessions`, `/partnersessions`, `/sponsorsessions`) from one
  configurable engine. Each manager (mentor / partner manager / sponsor manager)
  reviews the records they own (engagements / managed partners / managed
  sponsors), opens one to a read-only detail (parent + related contacts +
  existing sessions), and creates/edits **`CSession`** meetings (notes, next
  steps, attendees, status). Mentors can also attach co-mentors. It's one
  `CSession` entity with the parent link swapped, driven by a per-domain
  `DomainConfig`; reuses the portal SSO, per-request team gate, per-user
  EspoClient, and the type-driven field editor. New settings:
  `SESSION_{MENTOR,PARTNER,SPONSOR}_ALLOWED_TEAMS`. Phase 1 (CRUD); Google
  Calendar/Meet + transcription are later phases. On branch, not yet deployed.

### Fixed
- **Sessions are stamped with their creator** (`assignedUser`/`assignedUsers`)
  on create, so a role whose `CSession` scope is read-own can see the session it
  just made.
- **Enum drift can't 400 a session save.** The editor sends only changed fields
  (diffed against a render-time snapshot), and the service drops enum/multiEnum
  values not in the live CRM options before create/update (fails open) — so a
  stored value that has drifted out of its field's options no longer fails the
  whole save.
- **Required fields are enforced in the editor**, read live from CRM metadata
  (e.g. `CSession.dateStart`): required fields show a `*` and Save is blocked
  with a readable message instead of surfacing a raw CRM `validationFailure`.
- **Session name is pre-filled and the user's value wins.** The New Session
  editor pre-fills a default title (`YYYY-MM-DD - <parent name>`) so the user
  sees what will be stored; create now sends the name verbatim. Pairs with the
  CRM name formula being set to keep any value already present (else it would
  overwrite the app's name).

### Changed
- App log lines are timestamped — `LEVEL: YYYY-MM-DD HH:MM - message` — so run
  logs show when each event (session create, CRM error) happened.

### Notes
- Mentor domain driven live end-to-end on crm-test. CRM prerequisites to run
  the tool (per CLAUDE.md): create the Partner/Sponsor Management Teams, grant
  the gate roles CSession create + read-own/edit-own, enable `assignedUsers`
  (collaborators) on `CSession` (so read-own credits the creator — otherwise
  create 403s and sessions are invisible), and make the `CSession` name formula
  keep-if-present.

## [0.30.1] — 2026-07-07

### Changed
- Portal home page: section labels (Applications / CRM / Public intake forms)
  are larger (1.45rem serif with an underline rule) and the links beneath them
  render in the standard link blue — headings and links are now clearly
  distinct.

## [0.30.0] — 2026-07-07

### Added
- **Authenticated portal at `/` with single sign-on for all apps.** The root
  page (on deployments with the staff stack, i.e. `SESSION_SECRET` set) is now
  a CRM login; after signing in, the user sees exactly the links their EspoCRM
  **teams** entitle them to: every signed-in user gets the five public
  intake-form links; **Mentor Team** adds a link to the CRM itself; **Client
  Administration Team** → `/assignments/`; **Mentor Administration Team** →
  `/mentoradmin/`; **Marketing Admin Team** → `/ops/` (**Submission Admin** —
  retitled from "Submission Operations"). CRM admins see everything. New
  `portal/` package (`/api/portal/login|session|logout` + the page); the login
  is **ungated** (any active internal user) — the portal listing is a
  convenience, never the security boundary.

### Changed
- **One login, no second prompts.** All staff apps now share one session
  (sign in once at the portal) and enforce their team gates **per request**
  instead of at login: 401 sends the browser to `/?next=<app>` (and back after
  login); 403 shows exactly which team is required. The per-app login
  screens/endpoints are gone; per-user CRM access (ACL, audit) is unchanged —
  every call still runs under the signed-in user's own token.
- `/ops` is now gated by its own `OPS_ALLOWED_TEAMS` (default **"Marketing
  Admin Team"** — the team must be created in the CRM) instead of sharing the
  assignments gate.
- The public form index at `/` remains only on deployments without the staff
  stack (the dry-run dev app); the forms themselves stay public everywhere by
  direct URL.

## [0.29.0] — 2026-07-07

### Added
- The `/mentoradmin` detail editor gains a **Contact tab** to view and edit the
  mentor's contact information — first/last name, email, phone, and street /
  city / state / ZIP. These fields live on the mentor's linked **Contact**
  record (the profile only mirrors them read-only in the summary card), so the
  save routes them to the Contact while profile fields keep writing to
  `CMentorProfile`. Phone is normalized to E.164 at the CRM boundary (EspoCRM
  rejects other formats). Saving contact fields on a mentor with **no linked
  Contact** fails fast — before anything is written — with a clear message
  (400), instead of half-saving.

## [0.28.0] — 2026-07-07

### Added
- The `/assignments` engagement **status filter now has an "All" option** at the
  top of the dropdown — one click selects (or clears) every status. It shows a
  checked/indeterminate state as individual statuses are toggled, and the
  summary reads "Status: All" when everything is selected.

## [0.27.4] — 2026-07-07

### Fixed
- The `/mentoradmin` **mentor detail summary card now shows the same five
  client counts as the roster grid** (Active clients · Max clients · Available ·
  Assigned (30d) · Lifetime clients), computed from CEngagement via the shared
  `client_counts_for` helper — attached to the detail response as
  `clientCounts` (a save refreshes it, since the save returns through the same
  read). Previously the card showed the CRM's computed
  `currentActiveClients`/`availableCapacity` (known-buggy formula) and omitted
  any null value, so counts were wrong, incomplete, or vanished entirely. The
  five counts are always rendered ("—" when unknown); the CRM-computed fields
  are no longer read.

## [0.27.3] — 2026-07-07

### Fixed
- The mentor-type filter in both staff mentor grids now offers **every**
  `mentorType` enum value (Mentor, Co-Mentor Only, Subject Matter Expert,
  Presenter, Volunteer, Other) — previously it listed only the types present in
  the loaded roster, so types with no current mentor couldn't be selected. The
  roster response carries the live CRM enum (`mentorTypeOptions`, best-effort);
  the frontend unions it with any stored value the enum no longer declares.

## [0.27.2] — 2026-07-06

### Changed
- Client-count column order in both staff mentor grids is now **Active Clients ·
  Max Clients · Available · Assigned (30d) · Lifetime** (Available moved before
  Assigned (30d)).

## [0.27.1] — 2026-07-06

### Changed
- Numeric columns in both staff mentor grids (the five client-count columns)
  are now **centered** under their headings (were right-aligned).

## [0.27.0] — 2026-07-06

### Added (both staff mentor grids)
- **Mentor client-count analytics** in the `/mentoradmin` roster and the
  `/assignments` "Review Mentors" grid — five columns, all sortable:
  **Active Clients** (engagements with status Active / Assigned / Pending
  Acceptance), **Max Clients** (the stored `maximumClientCapacity`),
  **Assigned (30d)** (active-set engagements whose `engagementAssignedDate` is
  within the last 30 days), **Available** (Max − Active, app-computed), and
  **Lifetime** (every engagement ever linked to the mentor, any status).
  Counts are computed by the app from `CEngagement` in one paginated sweep
  (grouped by `mentorProfile`) — the CRM's own computed
  `currentActiveClients`/`availableCapacity` fields are no longer read (the
  crm-test formula computes 1 for every mentor). The "Has capacity" filter and
  the assign dropdown's "(capacity N)" label use the same computed Available,
  so the grid and eligibility can't disagree.
- The **Assign action now stamps `CEngagement.engagementAssignedDate`** (UTC
  now) alongside mentor + Pending Acceptance — nothing CRM-side fills it, and
  the Assigned-(30d) count depends on it. Engagements assigned before 0.27.0
  have no date and won't count until backfilled CRM-side.

### Changed
- `GET /assignments/api/mentors` and `GET /mentoradmin/api/mentors` responses
  gained `metricsAvailable`. If the logged-in staffer's EspoCRM role can't read
  `CEngagement`, the roster still loads with blank count columns and the count
  line says so (grant CEngagement read to the staff Teams' role to fix).

## [0.26.0] — 2026-07-06

### Added (Mentor Administration `/mentoradmin`)
- **"Update Mentor Status"** — a roster-toolbar action that sweeps every mentor
  and reports, per mentor: does the linked EspoCRM **login User actually exist**
  (a dangling link to a deleted User, a deactivated User, and "no User linked"
  are all distinguished) and does the **@cbmentors.org mailbox exist** in Google
  Workspace. The sweep also recomputes completeness and **re-syncs the stored
  Record status** for every mentor (same write rules as the detail view — only
  on change, never over a manual Duplicate), so the whole grid self-heals in one
  click. Results shown in a wide modal table; the roster reloads after.
  Endpoint: `POST /mentoradmin/api/mentors/status-check` (staff session
  required). User reads run as the provisioning admin service account when
  configured (regular staff can't read Users — reported "could not verify"
  instead of failing). The mailbox column reports **"n/a — check not
  configured"** until the Google Directory integration is connected in Email
  Setup; nothing fails when it's absent.

## [0.25.2] — 2026-07-06

### Fixed
- **Partner form failed for anyone choosing partnership type "other".** The CRM's
  `partnershipType` enum gained a (lowercase) `"other"` value; the options sync
  correctly put it in the form dropdown, but the Pydantic schema still hard-coded
  the original six values as a `Literal`, so picking it 422'd the whole submission
  — shown to the user as the generic "Please check your entries and try again."
  All schema fields whose dropdowns are CRM-synced are now free strings
  (partner `partnership_type`; client-intake `business_stage`/
  `meeting_preference`/`notification_preference`; volunteer `contact_preference`/
  `currently_employed`) — the orchestrators already sanitize each against the
  live CRM enum, which is the single source of truth. A future CRM enum change
  can no longer break a form.
- **Follow-up (same day):** the CRM entry was corrected to Title-case **`Other`**
  on both CRMs; the partner dropdown was re-synced (`sync_form_options.py --write`).
  Prod parity checked read-only: all 16 managed lists match prod except a harmless
  ordering difference in volunteer how-did-you-hear (same values). Volunteer
  `phone_type` (static list, no CRM target) was loosened to a free string too —
  policy: **a non-required field must never block a submission over an
  unrecognized enumerated value.**
- **Error messages now state the exact reason — never generic.** Validation
  failures return a human-readable `detail` string naming each failing field and
  why (structured list preserved under `errors`), and are logged at WARNING so
  they're visible in the run logs. The shared wizard and the client-intake form
  display the server's reason verbatim; the only remaining fallback (a bodyless
  response) names the HTTP status.

## [0.25.1] — 2026-07-06

### Changed
- **Landing page shows each entry's shortcut path.** Every form and staff-tool
  link on `GET /` now displays its normalized alias (e.g. `/clientintake`,
  `/mentoradmin`) in a small code chip, so nobody has to remember where the
  dashes or capitals go.

## [0.25.0] — 2026-07-06

### Added
- **Friendly URL aliases.** A single-segment path is normalized (lowercase,
  alphanumerics only) and redirected (307) to the matching form or staff tool —
  so `/clientintake`, `/ClientIntake`, `/client_intake` all land directly on
  `/client-intake/` without showing the index. Works for all five forms and
  (when the staff tools are mounted) `/assignments`, `/ops`, `/mentoradmin`.
  Unknown paths still 404. Built for the upcoming
  `apps.clevelandbusinessmentors.org` custom domain, but live on every deploy.

## [0.24.1] — 2026-07-06

### Fixed
- **Volunteer consent now sets `CMentorProfile.ethicsAgreementAccepted`.** The
  mentor-intake consent checkbox set `termsAccepted` + `mentorCodeAccepted` (and the
  three Contact bools) but NOT the ethics flag `/mentoradmin`'s completeness rule
  requires — so every form-submitted mentor started with an "ethics agreement"
  completeness gap staff had to tick manually. Verified live on crm-test (left
  `ZZTEST-ETHICS LiveCheck` Contact `6a4b2bc43a7dd4681` + CMentorProfile
  `6a4b2bc4c3c1f0d55` to clean up in the UI).

### Changed
- **Mentor code-of-conduct link.** On the volunteer (mentor intake) form, the
  consent checkbox's "Code of Conduct" now links to the mentor code of ethics —
  `https://clevelandbusinessmentors.org/mentor-code-of-ethics/`. The other forms'
  Code of Conduct keeps pointing at the client code (`frontend/shared/legal-links.js`).
- **Mentor Administration: "Mentoring skills" editor removed** from the Bio tab
  (dropped from `EDITABLE_FIELDS`, so it also leaves the server-side update
  whitelist; the CRM field itself is untouched).

## [0.24.0] — 2026-07-05

### Changed (Client Administration `/assignments` — Available Mentors)
- **Focus Areas column removed** from the mentor grid (the engagement's focus areas
  are still shown in the engagement detail popup — that's a client-request field,
  not a mentor attribute).
- **Industry column now shows `CMentorProfile.industryExperience`** (the multi-value
  field the volunteer form writes) instead of the legacy single `industrySector`;
  rendered as chips, header "Industry Experience", sortable.
- **Filters reworked:** the "All industries" (industrySector) and "All focus areas"
  filters are replaced by **Industry Experience** and **Areas of Expertise** filters
  (each matches any of the mentor's values). Search now covers name, type, industry
  experience, and expertise.
- **Capacity column shows the stored value.** It now displays
  `maximumClientCapacity` exactly as on the CRM record (blank = "—"), instead of the
  CRM-computed `availableCapacity` (which showed "Unlimited" for −1 and drifted from
  what staff saw on the record). The "Has capacity" checkbox and the assign
  dropdown's "(capacity N)" label still use the computed available capacity, since
  those express eligibility to take a new client.
- **Available Mentors opens much wider** — the dialog defaults to ~96% of the window
  (the engagement detail popup keeps its previous sizing; both remain drag-resizable).

## [0.23.1] — 2026-07-02

### Changed (Mentor Administration `/mentoradmin` — completeness)
- **`publicProfile` no longer affects completeness.** Removed the publicProfile-gated
  checks (About-the-mentor text + area of expertise) from the completeness rule
  (server + frontend pre-save modal + docs). The Public-profile checkbox stays an
  editable field on the Status tab; it just no longer drives Complete/Incomplete.
- **Background check is optional.** Removed `backgroundCheckCompleted` from the
  required sign-off flags, so a mentor is no longer flagged Incomplete for a missing
  background check. The field (and its date) remain editable on the Compliance tab.
- Completeness now requires: a linked Contact + ethics/training/terms; plus, if
  Active, a CBM email and matching User on the member and its Contact.

## [0.23.0] — 2026-07-02

### Changed (Client Administration `/assignments`)
- **Engagements that already have a mentor no longer show the picker.** The grid's
  "Assign to mentor" column now shows the **assigned mentor's name** for any
  engagement that already has one (`CEngagement.mentorProfile`), instead of the
  Select-a-Mentor dropdown + Assign button. The picker/button appear **only** when
  no mentor is assigned. So filtering to Active (or any status whose engagements are
  already assigned) shows the mentor, not a redundant assign control. `list_engagements`
  now returns `mentorId`/`mentorName`; after an assign the grid reloads and the row
  flips to showing the name.

## [0.22.3] — 2026-07-02

### Changed (Mentor Administration `/mentoradmin`)
- **Mentor Email in the roster is now a `mailto:` link** — clicking it opens the
  staffer's email client addressed to the mentor's CBM email. Blank emails still
  render as "—".

## [0.22.2] — 2026-07-02

### Changed (Mentor Administration `/mentoradmin`)
- **Removed Industry sector from the mentor admin app.** Dropped the Industry column
  and industry filter from the roster grid and the Industry-sector field from the
  Expertise detail tab. (`industrySector` is unchanged in the Client Administration
  tool, which still uses it.)
- **Roster grid gained Mentor Email + Type.** New columns: **Mentor Email** (the CBM
  `@cbmentors.org` login address, `cbmEmail`) and **Type** (`mentorType`), with a
  matching mentor-type filter replacing the old industry filter. Column order is now
  Mentor · Mentor Email · Record · Status · Type · Created · Assigned · Capacity.
- **Completeness: dropped the industry-sector requirement.** A public-profile mentor
  no longer needs an Industry sector to count as Complete (still requires About text +
  ≥1 area of expertise), consistent with removing the field. Server, frontend mirror,
  and docs updated.

## [0.22.1] — 2026-07-02

### Fixed (Mentor Administration `/mentoradmin`)
- **Roster "Record" column no longer goes stale vs. the detail badge.** The grid
  reads the stored `recordStatus`, which was only written on Save; a record made
  complete outside a save-through-this-tool (e.g. the v0.11.2 login-link fix) stayed
  Incomplete in the grid while the detail page computed Complete (reported for prod's
  Douglas Bower). The detail GET now **persists the recomputed status on view** when
  it changed (`sync_record_status`, still a no-op when unchanged and still preserving a
  manual `Duplicate`), so the stored value self-heals; the frontend reloads the roster
  on return when the status changed.

## [0.22.0] — 2026-07-02

### Changed (Mentor Administration `/mentoradmin`)
- **Expertise tab now edits `industryExperience` instead of `mentoringFocusAreas`.**
  The mentoring-focus-areas multi-select was replaced by an Industry experience
  multi-select (the field the mentor intake form now writes). Auto-propagates to the
  detail-select, update whitelist, and live enum-options.
- **Status tab gained a mentor-pause window.** `mentorPauseStartDate` +
  `mentorPauseEndDate` (date) render on their own line directly beneath the
  Status/Type selectors (which now share a row).
- **"Back to list" warns on unsaved edits.** Leaving the detail view with changed,
  unsaved fields now pops a styled "Discard unsaved changes?" modal listing the
  changed fields ("Keep editing" / "Discard changes"). A clean save re-baselines the
  snapshots, so no false warning after saving.
- **Completeness rule: dropped the mentoring-focus-area requirement.** A public-profile
  mentor no longer needs ≥1 mentoring focus area to count as Complete (still requires
  About text + ≥1 area of expertise + an industry sector) — keeps the rule satisfiable
  now that focus areas aren't editable here. Updated server, frontend mirror, and docs.

## [0.21.3] — 2026-07-01

### Fixed
- **Volunteer/mentor form now records "How did you hear" on the Contact too.** It
  was written only to `CMentorProfile.howDidYouHearAboutCBM`, so the person's
  Contact ("client") record showed a blank "How did you hear" while the other three
  forms populate `Contact.cHowDidYouHear`. The volunteer orchestrator now also writes
  `Contact.cHowDidYouHear` (sanitized against the Contact enum, added to the null-fill
  keys) alongside the existing profile field. Not enum drift — the form's dropdown
  values match both fields verbatim on crm-test and prod. Existing records are not
  backfilled; a repeat submission from the same email null-fills the blank Contact field.

## [0.21.2] — 2026-07-01

### Changed
- **Three mentor-form fields are now required on the form:** "How should we contact
  you?", "Are you currently employed?", and "How did you hear about Cleveland Business
  Mentoring?" — each `<select>` got the `required` attribute + a required-asterisk
  label, so the wizard's `checkValidity()` blocks the step until they're chosen
  (required in the form regardless of the CRM's own optionality). Frontend-level
  enforcement; the schema still accepts them as optional for a direct API call.

## [0.21.1] — 2026-06-30

### Fixed (code-review cleanups — no behavior change)
- **Corrected the stale field-coverage docstring** in `client_intake/orchestrator.py`
  (it claimed marketing-consent / how-heard / year-formed / # employees / meeting +
  notification preference / terms were "NOT DEPLOYED / omitted" — they're all written
  now; only industry-subsector + applicant-since remain deferred).
- **Aligned the volunteer how-did-you-hear dropdown to its write target.** It was
  synced to `Contact.cHowDidYouHear` but written to
  `CMentorProfile.howDidYouHearAboutCBM` — identical options today, but two separate
  enums that could drift and silently drop the value. The form now syncs to the field
  it actually writes.
- Fixed a stale `# varchar` comment on `P_HOW_HEARD` (it's an enum, sanitized).

## [0.21.0] — 2026-06-30

### Changed (field-mapping — mentor areas of expertise)
- **Volunteer "Areas of Expertise" now maps to the skills field.** It previously
  wrote 42 *industry* values to `CMentorProfile.mentoringFocusAreas` — redundant with
  the "Industry Experience" question (which maps to `industryExperience`). It now
  writes to the purpose-named **`CMentorProfile.areaOfExpertise`** (31 *skill* values:
  Business Strategy, Digital Marketing, Leadership, Sales, Strategic Planning, …),
  giving a clean split: Industry Experience = industries, Areas of Expertise = skills.
  The form dropdown is re-synced to that field; `areaOfExpertise` is identical on both
  CRMs (31 values). `mentoringFocusAreas` is no longer set by the volunteer form (it
  remains the client-engagement field on CEngagement). Live-verified on crm-test.
  (Revises the earlier Pass B decision to keep it on `mentoringFocusAreas`.)

## [0.20.0] — 2026-06-30

### Changed (form keyboard UX)
- **Cursor starts in the first field, and Tab moves field-to-field.** Every form now
  focuses the first data-entry control of the active step on load (and when moving
  between steps). The consent policy links (Code of Conduct / Terms / Privacy) are
  pulled out of the tab order (`tabindex=-1`, still mouse-clickable) so tabbing flows
  between data fields. Labels were never tabbable; the nav buttons (Back/Next/Submit)
  stay tabbable so keyboard users can still reach them. Implemented in the shared
  `wizard.js` (covers volunteer/info-request/partner/sponsor) and in
  `client_intake/app.js` (it has its own wizard), plus `legal-links.js`. Verified
  in-browser across all five forms.

## [0.19.0] — 2026-06-30

### Changed
- **Environment indicator moved from the corner badge into the footer.** Instead of
  the colored top-right tag, the deploy environment now appears as the server name
  right after the version, e.g. `v0.19.0 (Production)` / `(Test)` / `(Dev)`. Applies
  to both the forms (shared `footer.js`) and the server-rendered landing page; the
  `.cbm-env-badge` styles and the index badge HTML were removed.

## [0.18.0] — 2026-06-30

### Added (field-mapping — meeting preference; mapping effort COMPLETE)
- **Client-intake "Meeting preference" now stores** to `Contact.cMeetingPreference`
  (`Video`/`Phone`/`Email`/`In Person`/`No Preference`) — the field was reconciled to
  an identical, typo-free option set on both CRMs, the form dropdown is CRM-backed and
  re-synced, and the orchestrator writes it via the sanitizer with null-fill.
  Live-verified on crm-test (`In Person` stored; works on prod, same options).
- **This completes the field-mapping effort** (`field-mapping-completion-plan.md`):
  every input collected across all five forms now maps to its intended CRM field. No
  collected field is silently dropped anymore.

## [0.17.0] — 2026-06-30

### Added (field-mapping — notification preference)
- **Client-intake "Notification preference" now stores.** The CRM team added
  `Contact.cNotificationPreference` (enum: `Email`/`Text`) on both CRMs, so the form
  value now writes there (was collected but dropped). The form dropdown is CRM-backed
  and re-synced (`Text Message` → `Text` to match the enum). Live-verified on crm-test;
  works on prod (same field/options). **Meeting preference** (`cMeetingPreference`)
  also now exists but is **not yet mapped** — its CRM options need a cleanup first
  (a `No Preferrence` typo on both CRMs + an `In Person`/`In-Person` divergence
  between them); tracked in `crm-field-handoff.md`.

## [0.16.0] — 2026-06-30

### Added (field-mapping — consent on partner & sponsor)
- **Partner & sponsor forms now collect consent.** Both gained the same single
  required consent checkbox ("I have read and agree to the Code of Conduct, Terms of
  Use, and Privacy Policy", with the policies linkified via `shared/legal-links.js`)
  on their final step. On submit it sets the three Contact bools
  `cTermsOfUseAccepted` + `cPrivacyPolicyAccepted` + `cCodeOfConductAccepted` (like
  client-intake). Submission is gated on it (schema `model_validator`). This
  **completes the consent model across all four forms.** Live-verified on crm-test
  (both forms wrote all three bools) and the checkbox + policy links confirmed
  rendering in the browser. 209 tests green (2 new).

## [0.15.0] — 2026-06-30

### Added (field-mapping — consent capture)
- **The single consent checkbox now records all three acceptances in the CRM.** The
  forms' one checkbox ("I have read and agree to the Code of Conduct, Terms of Use,
  and Privacy Policy") now sets all three Contact bools — `cTermsOfUseAccepted`,
  `cPrivacyPolicyAccepted`, `cCodeOfConductAccepted` — on **client-intake** and
  **volunteer**, plus `CMentorProfile.mentorCodeAccepted` (the mentor-specific
  code-of-conduct) for volunteers. All four bools exist on both CRMs (crm-test +
  prod, verified), so this works on production immediately. Live-verified on crm-test.
  (Consent capture for **partner & sponsor** is pending — those forms need the
  checkbox added; tracked as the next step.)

## [0.14.0] — 2026-06-30

### Changed (field-mapping — mentor industry experience)
- **Mentor "Industry Experience" now captures ALL selections.** The multi-select
  (up to 6) previously stored only the **first** pick into the single-enum
  `CMentorProfile.industrySector`; it now writes every selection to the multiEnum
  **`CMentorProfile.industryExperience`**. The CRM team made that field a multiEnum
  with a canonical 28-value list on both CRMs (crm-test + prod, verified identical),
  so this works on production immediately. The volunteer form's industry dropdown is
  re-synced to that field (28 CBM industry values, replacing the 20 NAICS sectors).
  Live-verified on crm-test (a 3-industry submission stored all three). `industrySector`
  is no longer written for mentors.

## [0.13.0] — 2026-06-30

### Added (field-mapping completion — Pass A)
- **More collected fields now land on the CRM.** Previously-dropped inputs are
  written to the fields the business intends (see `field-mapping-completion-plan.md`):
  - **client-intake** → Contact `cHowDidYouHear` / `cMarketingOptIn` /
    `cTermsOfUseAccepted`; CClientProfile `numberOfEmployees` and `formationDate`
    (the form's year → `YYYY-01-01`).
  - **volunteer** → Contact `cPreferredContactMethod` (from "how should we contact
    you") and `cEmploymentStatus` (from "are you employed").
  - **partner** + **sponsor** → Contact `cHowDidYouHear`.
  The how-did-you-hear / contact-method / employment dropdowns are now **CRM-backed**
  (synced from the live Contact enums via `scripts/sync_form_options.py`) so a value
  outside the enum is dropped by the sanitizer rather than 400-ing the create.
- **Repeat submitters backfill empty fields without clobbering.** New
  `core/crm_upsert.find_create_or_fill`: a Contact matched by email is reused and
  only its **null/empty** fields are filled — a value the CRM already holds (or a
  staffer curated) is never overwritten. Replaces the old "matched → reuse as-is".
  Verified live against crm-test (a second submission backfilled a null phone while
  leaving the existing how-heard untouched).

All four orchestrators share one `EnumSanitizer` across the Contact + profile
steps. 207 tests green (8 new). Live-verified end-to-end on crm-test; ZZTEST-PASSA
records left for UI cleanup (ids in the commit/chat).

## [0.12.1] — 2026-06-29

### Added
- **Environment badge now also on the landing page.** The form index (`GET /`) is
  server-rendered without the shared `footer.js`, so the 0.12.0 badge appeared on
  the forms but not on the home page. The badge is now rendered server-side into
  the index HTML (`_env_badge_html`, self-contained inline styles matching
  `.cbm-env-badge`) using `settings.environment` — so the prod/test/dev home pages
  each show their badge too.

## [0.12.0] — 2026-06-29

### Added
- **Environment badge on every form.** Each form now shows a color-coded badge in
  the top-right corner indicating the deploy target — 🟢 `PRODUCTION`, 🟡 `TEST`,
  🔴 `DEV · DRY-RUN` — so testers and staff can tell at a glance whether a form
  writes to the production CRM, crm-test, or nothing (dry-run). The label is
  derived server-side from the CRM target (`core/config.Settings.environment`:
  dry-run ⇒ `dev`, a `crm-test` base URL ⇒ `test`, any other live CRM ⇒
  `production`), surfaced on `/healthz` as `environment`, and rendered by the
  shared `frontend/shared/footer.js` (one change covers all five forms; no
  per-form HTML edits, no build step). Auto-resolves correctly for all three App
  Platform apps with no overlay changes; set `ENV_LABEL` to override the wording.

## [0.11.2] — 2026-06-26

### Fixed
- **Mentor login now actually links on production (the "approved mentor isn't
  selectable" bug).** Prod's `CMentorProfile` has the single `assignedUser` field
  **disabled** and uses the multi-user `assignedUsers` (collaborators) field — like
  `CEngagement`/`CClientProfile`. The app wrote `assignedUserId`, which prod
  accepts with HTTP 200 but silently stores nothing, so provisioned mentors stayed
  userless: never "truly Active", never eligible for the assignment dropdown,
  always "Incomplete: no User assigned". The mentor's User link is now **written as
  both** `assignedUserId` + `assignedUsersIds` and **read from whichever holds it**
  (`assigned_user_id`/`assigned_user_name` helpers) across both staff tools —
  assignments (`_mentor_row`, `list_eligible_mentors`, `assign_engagement`) and
  mentoradmin (provision link, `reconcile_user_links`, `check_completeness`,
  `update_mentor`, the `/provision` idempotency guard). Verified live on the
  production CRM.
- **Approval no longer creates duplicate login Users.** When the link write
  silently failed, each re-save re-provisioned and created `firstname.lastname`,
  then `…2`, then `…3`. Provisioning now **reuses** the mentor's existing CBM login
  (when the profile already has a `cbmEmail`) instead of creating a suffixed
  duplicate; the suffix path remains only for a genuinely new email that clashes
  with a different person.
- **"Couldn't load mentors" (504) on Client Administration in production.** The
  eligible-mentor query filtered `CMentorProfile` by `assignedUserId` in a `where`
  clause, which prod EspoCRM forbids ("Forbidden attribute 'assignedUserId' in
  where" → 400, surfaced as 502/504). The clause is dropped; userless rows are
  filtered in Python (the field is still readable in `select`). Works on crm-test
  and prod.

### Added
- **`scripts/sync_form_options.py`** — refresh the static form dropdown lists from
  the live EspoCRM enums. Rewrites only the arrays wrapped in `crm-enum` marker
  comments in `forms/*/frontend/options.js` (presentational lists untouched);
  dry-run by default (diff + non-zero exit on drift, so it doubles as a CI check),
  `--write` to apply. First sync aligned the volunteer industry list (it had
  drifted to a different taxonomy on both crm-test and prod).

## [0.11.1] — 2026-06-25

### Added
- **Step-by-step Google Workspace setup guide on the Email Setup page.** The page
  is now a two-column layout: the config form on the left, and a sticky "How to
  set this up" instructions box on the right (Google Cloud Console → service
  account + JSON key; Workspace Admin → domain-wide delegation with both Directory
  scopes, each with a copy button; then the steps back in the app). Per-field
  helper text ties each input to the relevant step. (Version bump doubles as the
  deploy marker for this UI change.)

## [0.11.0] — 2026-06-24

### Added
- **Mentor approval now creates the CBM Google Workspace mailbox when it's
  missing, with a live status window.** Approving a mentor (`/mentoradmin`)
  auto-fills `cbmEmail` (`firstname.lastname@cbmentors.org`) if blank, checks
  Google Workspace for that mailbox, and — when `GOOGLE_CREATE_MAILBOX` is on —
  **creates** the mailbox (temp password + change-at-first-login + the mentor's
  personal email as Google recovery) instead of blocking, polls up to ~60s for it
  to go live, then creates the EspoCRM login + welcome email. The Save button
  opens a **streaming status modal** (Server-Sent Events) that narrates each step
  ("Checking for the mentor email account…", "No account found, creating…",
  "Creating the EspoCRM login…") and shows the temp password to relay.
  (`core/google_directory.py` `create_user`/`resolve_google_directory`,
  `mentoradmin/service.py` `provision_mentor_user_steps`, the SSE
  `POST /mentoradmin/api/mentors/{id}/provision`.)
- **Admin-only "Email Setup" screen** in `/mentoradmin` to configure the Google
  Workspace authentication at runtime (service-account JSON, delegated admin,
  check/create toggles, a **Test connection** button). The service-account key is
  stored **encrypted at rest** in Postgres (Fernet, keyed by the new
  `APP_ENCRYPTION_KEY`) and takes precedence over the `GOOGLE_*` env vars.
  (`core/crypto.py`, `core/app_config.py`, Alembic `0003_app_config`,
  `GET/PUT/POST /mentoradmin/api/setup/google`.)

### Notes
- Creating a mailbox needs the service account's **read-write** Directory scope
  (`admin.directory.user`) authorized for domain-wide delegation, in addition to
  the existing read-only scope. The GCP service account + delegation must still be
  set up in Google Admin (the Email Setup *Test* button verifies it).
- New deploy secret: `APP_ENCRYPTION_KEY` (web + worker). `GOOGLE_CREATE_MAILBOX`
  defaults off. Alembic `0003` adds the `app_config` table (pre-deploy migrate).

## [0.10.5] — 2026-06-24

### Changed
- **The mentor-assignment confirmation is now a styled modal**, matching the
  `modal-card` popups used elsewhere in the app (e.g. Mentor Administration),
  instead of the browser's native `window.confirm()`. Same Assign/Cancel flow,
  Escape/backdrop to dismiss (`assignments/frontend/app.js` + `styles.css`).

## [0.10.4] — 2026-06-24

> **Live in production** (`cbm-client-intake-prod`) — `/healthz` reports `0.10.4`.
> The CRM-side fix is applied: `CIntakeSubmission.submitterEmail` is now `varchar`
> in dev + prod, and a live test submission confirmed the email is stored.

### Changed
- **Reverted 0.10.3's `submitterEmailData` approach — the real fix is CRM-side.**
  Live testing showed `CIntakeSubmission.submitterEmail` stays null whether the app
  sends a plain string **or** the `submitterEmailData` array, because the field was
  built as EspoCRM type **`email`**, which is bound to the entity's single primary
  `emailAddress` field — a custom-named email-type field stores nothing. The fix is
  to change that field's type to **varchar** in the CRM (the sister
  `CInformationRequest.submitterEmail` is varchar and stores fine). The log reverts
  to the simple string write, which works once the field is varchar
  (`core/submission_log.py`). **CRM action required** — see
  `cintake-submission-entity.md`.

## [0.10.3] — 2026-06-24

### Fixed
- *(superseded by 0.10.4 — the `submitterEmailData` array did not work either; the
  field type itself is the problem.)* Attempted to store
  `CIntakeSubmission.submitterEmail` via the `submitterEmailData` array.

## [0.10.2] — 2026-06-24

### Changed
- **The form index is served with `Cache-Control: no-store`**, so a freshly
  deployed landing page is never shown stale from a browser/edge cache (a
  redeploy briefly served the previous index from cache otherwise)
  (`core/app.py` `index`).

## [0.10.1] — 2026-06-24

### Changed
- **The form index opens each form/staff-tool link in a new browser tab**
  (`target="_blank"` + `rel="noopener"`), so the landing page stays put when a
  user opens a form or staff tool (`core/app.py` `_index_html`).

## [0.10.0] — 2026-06-24

### Added
- **Mentor provisioning hard-gates on the Google Workspace mailbox.** Before
  creating an EspoCRM login (and firing its `sendAccessInfo` welcome email) for an
  approved mentor, the app can verify their `firstname.lastname@cbmentors.org`
  mailbox actually exists in Google Workspace — otherwise the credentials email
  bounces and the mentor is stranded with a login they can't receive. A
  *confirmed-missing* mailbox blocks provisioning with a clear error ("create it
  before approving"); an inconclusive check (not configured, API/auth error) fails
  **open** so a Google outage can't freeze approvals. New `core/google_directory.py`
  (`GoogleDirectory.mailbox_status` → `EXISTS`/`MISSING`/`UNKNOWN`, via the Admin
  SDK Directory API with a domain-wide-delegated service account, read-only scope).
  **Off by default** — a no-op until `GOOGLE_DIRECTORY_CHECK=true` +
  `GOOGLE_SERVICE_ACCOUNT_JSON` + `GOOGLE_DELEGATED_ADMIN` are set, so prod is
  unchanged until the Google credentials exist.

## [0.9.1] — 2026-06-24

### Fixed
- **Mentor Admin no longer silently hides "no login created" on approval.** When a
  mentor is saved at `Approved`/`Active` but login provisioning is disabled on the
  server (no admin service account configured — the production state), the save now
  returns `provision={ok:false, disabled:true}` and the UI shows *"Status saved, but
  no login was created — mentor login provisioning is turned off on this server."*
  Previously this case was indistinguishable from a successful approval, so an
  approval in prod silently created no EspoCRM User and no welcome email
  (`mentoradmin/service.py`, `mentoradmin/frontend/app.js`).

## [0.8.0] — 2026-06-23

### Fixed
- **Implausible phone numbers no longer fail the Contact create.** A submission
  with a bogus phone (e.g. `12345` → `+12345`) was 400'ing EspoCRM's `phoneNumber`
  "valid" check and losing the whole lead. `core/phone.e164_or_none` normalizes to
  E.164 but returns `None` when the result can't be a real number (<10 or >15
  digits); every orchestrator (volunteer, client-intake, partner, sponsor,
  info-request — both the Contact and the `CInformationRequest` phone fields) now
  **omits** `phoneNumber` when invalid. Email stays the contact channel and the
  raw value is preserved in the `CIntakeSubmission` audit log.
  *(This was the one stuck volunteer re-drive that still failed after enum
  resilience landed.)*

## [0.7.0] — 2026-06-23

### Added
- **Enum-drift resilience extended to client-intake and partner.** `EnumSanitizer`
  generalized to span a whole create chain (entity passed per call, options cached
  per `(entity, field)`, one aggregated note):
  - **client-intake** — sanitizes `cBusinessStage` + `cIndustrySector` (Account)
    and `mentoringFocusAreas` (CEngagement); drop-note on `CEngagement.description`.
  - **partner** — sanitizes `partnershipType` + `partnershipValue`; drop-note on
    `CPartnerProfile.description`.
  - **sponsor** — no change (writes no user-supplied enum, only system
    discriminators + a free-text message).
- System discriminators (`cAccountType`/`cContactType`/status) are deliberately
  **not** sanitized — they're required/monitored and must fail loudly if they drift.

## [0.6.0] — 2026-06-23

### Added
- **Enum-drift resilience (volunteer).** New `core/enum_filter.py` `EnumSanitizer`
  validates enum/multiEnum payload values against the live CRM options and **drops**
  unrecognized ones instead of letting a single drifted value 400 the whole create.
  The volunteer orchestrator sanitizes `industrySector` / `mentoringFocusAreas` /
  `fluentLanguages`; dropped values are noted on `CMentorProfile.description` for
  staff follow-up. Fails open (keeps the value if options can't be fetched, e.g.
  dry-run). `metadata_enum_options` added to the `EspoApi` protocol +
  `DryRunEspoClient` + `ResumableClient`. **Effect:** re-driving a drift-failed
  submission now creates the record (with the valid data + contact info) instead
  of failing — no discarding needed.

## [0.5.0] — 2026-06-23

### Added
- **`/ops` Discard action.** A stuck submission that can't be delivered (e.g. a bad
  payload that re-driving would just replay) can be moved to a terminal `discarded`
  status, so it leaves the worker queue and stops counting toward the
  needs-attention alert. The row is kept for audit; a completed delivery can never
  be discarded; Re-drive also covers `discarded` so a mistaken discard can be
  undone. (`store.discard()`, `POST /ops/api/submissions/{id}/discard`, Discard
  button on stuck rows.)

## [0.4.0] — 2026-06-23

First version bump of the session — the footer/`/healthz` had been stuck at 0.3.0,
so it gave no signal for whether a new build was live. `core/__init__.__version__`
now reads from `pyproject.toml` (single source) instead of a stale hardcoded value.
Bundles the following work, all shipped under this version:

### Added
- **Client Administration (`/assignments`) — Available Mentors grid:** a **Type**
  column + filter (sortable) and an **Accepting** (new clients) column. `mentorType`
  is normalized so a single enum or multi-enum both render/filter/search.
- **Client Administration — Requested Mentor (DAT-026).** The engagement detail
  popup now shows the `CEngagement.requestedMentor` link (belongsTo CMentorProfile)
  when set, resolving the name defensively (inline accessor → CMentorProfile read;
  a deleted target shows "(no longer in the system)"). Hidden when unset.
- **Worker crash-recovery (lease).** `claim_batch` now leases each claimed row
  (`locked_until = now + worker_lease_seconds`, default 900s) and reclaims
  `processing` rows whose lease expired — a worker killed mid-delivery
  (redeploy/OOM/SIGKILL) no longer strands a submission in `processing` forever
  (safe because delivery is resumable). Alembic migration `0002_processing_lease`
  adds `locked_until` + a claim index.
- **`/healthz` database check.** Pings the durable store and returns `503` +
  `database:"error"` when it's configured but unreachable. The CRM is deliberately
  not pinged (a CRM outage must not take the web tier down — durable capture +
  the async worker exist to ride it out).

### Changed
- **Public intake forms (all five) — UX.** The submission **reference number** is
  now shown on the confirmation screen; a **30s request timeout** (AbortController)
  with a retryable message replaces an indefinite "Submitting…"; validation errors
  are **announced + focused** (`role="alert"`); a double-submit guard; clearer phone
  placeholders + explicit "(optional)" labels. (Applied in both the shared
  `wizard.js` and client-intake's standalone `app.js`.)
- **Staff tools — UX.** All three (`/assignments`, `/ops`, `/mentoradmin`) now
  distinguish a 5xx/network boot failure ("server isn't responding") from "not
  signed in". `/mentoradmin`: cancelling the incomplete-record modal jumps to the
  first unresolved field; a field-spec load failure warns instead of a blank
  editor. `/assignments`: labeled load errors (mentors vs engagements). `/ops`:
  surfaces "metrics unavailable" instead of swallowing the error.

### Fixed
- **Schema drift — volunteer industry/language.** The form's `industryExperience`
  (20 NAICS sectors) had **zero overlap** with the live `CMentorProfile.industrySector`
  enum (28 CBM values), and `fluentLanguages` offered 36 vs the CRM's 2 — so every
  industry pick (and most language picks) 400'd. Aligned both lists to the live
  enums (verbatim, including the CRM's typos). Extended `core/schema_contract.py` to
  cover the volunteer form's enum fields so the Phase-3 drift monitor warns before
  the next such failure (they were previously unmonitored).
- **`session_expired`** now matches the *first* `HTTP <code>` in the EspoError
  message, so a 502 whose body merely contains "HTTP 401" is no longer misread as
  token expiry.
- **`assign_engagement` partial-failure reporting.** The downstream re-homing
  (contacts/client/account) is now best-effort and per-target — a CRM failure on
  one record is captured in `reassignmentErrors` and reported to the staffer,
  instead of raising after the engagement was already assigned. Steps 1–2 (the core
  assignment) stay fail-fast.

---

For per-feature design notes and live-verification records, see `CLAUDE.md`. The
V2 reliability platform (durable capture + async worker + ops + alerting) is
specified in `prds/v2/`.
