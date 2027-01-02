# Central services, the central role — `central/`

Plan and rulings: `prds/central-services-plan.md` (CS1 to CS20 are binding).
The chapter's side is `reporting/` (`reporting/CLAUDE.md`).

- **Production** is `bma-central` at https://central.businessmentorsassociation.org,
  tracking `release`, with no CRM (`DEPLOYMENT.md` § *The production central
  system*). The Association's test application is its own test central system,
  and stays one: its first connection goes there. With `CENTRAL_MODES` on (#169;
  off everywhere in v0.521.0 until the live steps of
  `prds/169-central-modes-plan.md` are done) it is also enrolled at production,
  as a chapter like any other, by a second connection for reports only
  (`reporting/CLAUDE.md`, "Two connections"). Nothing on this side knows the
  difference: production sees a chapter named *Business Mentors Association*
  that runs a newer version. The test copy's own page then carries the striped
  Testing band.
- **Behind `CENTRAL_SERVICES`**, read per request. Off, the page's API and
  the chapter API answer 404. The page is `/central/`.
- **People sign in through their own chapter's application** (CS7, phase 2,
  `access.py`). The chapter's application asks for a one-time ticket over the
  chapter API (`handoff`, API 1.1) with its token; the browser brings it to
  `GET /central/handoff`, which uses it once (60 seconds) and opens a central
  session (`session["central_user"]`, beside the chapter's own) for two
  hours, never renewed from here. **Only the ticket's hash is stored.** It is
  a ticket, not a signature the browser carries, because the central system
  holds only the hash of each token: a signature it could check with that
  hash could be forged by anyone who read the database (decided in phase 2,
  announced at stop 2).
- **Every request re-reads the roles and the chapter's status**
  (`access.identity`): a removed role, or a suspended, revoked or departed
  chapter, is refused on the next request, and the session of a chapter that
  is no longer active is ended.
- **The people list** (`central_person`) is keyed by chapter and the
  chapter's **internal user id, never the user name**. Everyone who signs in
  is recorded as a member; a role is Administrator, Support team or
  Committee, several at once (CS14). The chapter screens and the People page
  need Administrator; anyone else gets the member's page. Grant and Remove
  are logged, category *People*, with `{"roles": {"from", "to"}}`.
- **The first administrator**: while no administrator is listed, a CRM
  administrator of this deployment, signed in with its own sign-in, acts as
  one (`bootstrap`), so the first can be named; once one is listed, only the
  list decides (CS9: no chapter's administrators control central services).
  The last administrator's role cannot be removed. **A central deployment
  with no CRM** names its first administrator with the console command
  `python -m central.bootstrap` (`bootstrap.py`, stop 6a ruling 1, Doug
  12-13-26): `add-chapter` lists a chapter and prints its enrollment code,
  `issue-code` prints a new one, `admin-code` prints a one-time administrator
  code (72 hours, hash only, a newer one replaces an unused one). The member's
  page offers *Claim the administrator role* while no administrator is
  listed or a code is waiting (`bootstrap.claim_offered`); the same command
  is the way back in when the only administrator's account is gone.
- **Only hashes are stored** (CS5): the live enrollment code, the last used
  code (so a second use is refused as *used*), the live token and the
  revoked token (so a revoked chapter is told so, with its status). The
  helpers are `core/enrollment.py`, shared with Server Administration. The
  page payload is `service.public_chapter`, which never carries a hash; a
  test fails if it does.
- **An enrollment code works once, for 72 hours** (`service.CODE_HOURS`,
  decided in phase 1 and announced at stop 1): the chapter's administrator
  receives it by message and may enter it days later. A new code replaces
  an unused one. A code is issued only to a chapter with no token, not
  suspended and not left.
- **One token per chapter serves every central service** (decided in phase
  1 and announced at stop 1). Services are told apart by their path; the
  token says only which chapter is asking. A service that needs a narrower
  permission adds it on the central side, never a second token.
- **Statuses**: `enrolling` (no live token), `active` (enrolled), `suspended`
  (token kept, every request refused with 403 in words), `left` (token
  revoked). Revoke returns an active chapter to `enrolling`. Restore returns a
  suspended chapter to `active`, a chapter that left to `enrolling`.
- **Every administrator action is recorded** in the central system's own
  history, `central_history` (phase 6, the **History** tab, administrators
  only), with `details["fields"]` as `{"from", "to"}`, and also with
  `core.action_log.log_action` where the deployment has a CRM. The console's
  actions are recorded there too, as *The deployment's console*.
- **The central system alone** (phase 6, `CENTRAL_ONLY`, honoured only with
  `CENTRAL_SERVICES` on and the CRM in dry run: `Settings.central_only_active`).
  One rule, `core/central_only.py`, read per request: the home address opens
  `/central/`; the central screens, `/shared/`, `/healthz`, the browser's
  error reports and three portal addresses are served; every other path,
  the public forms and the portal sign-in included, answers 404 in words.
  The portal's `/me` and preferences answer from the central session there
  (the header names the person and never offers the CRM sign-in; a grid's
  filters are kept under `central:` and a digest of chapter and user). The
  worker runs only its heartbeat and the central sweep. `/healthz` and the
  footer say *Central*.
- **Every request a chapter sends carries the handshake** (CS4): headers
  `X-CBM-Version`, `X-CBM-Release-Tag` and `X-CBM-Central-API`, recorded on
  the chapter by `service.authenticate` (and by the enrollment trade) with
  the time. A suspended chapter is still recorded as heard.

- **Reports (phase 3, CS10, CS11, `reports.py`).** A chapter's worker sends
  each report to `POST /central/api/v1/reports` (API 1.2, a 2.4 MB body for
  the screenshot), stored once per chapter and chapter report id
  (`central_report`, screenshot apart in `central_report_screenshot`). **One
  rule says who sees a report, `reports.can_see`**: the support team and the
  committee see every report in full, the reporter their own, anyone else
  gets 404 in the same words as a missing report. Every answer that shows a
  report goes through it: the list, a report, its screenshot (`no-store`). The
  administrator role alone sees none (stop 3 has Doug grant himself Support
  team), and changes none. The page names
  the person's role under the shared header (`#roleLine`); never start that
  line with "Signed in as", which the header folds away.
  Since #121 a report may carry `actions`, `console`, `form`, `pageAgeMs` and
  `bodies` in its context; `clean_bodies` masks secret values a second time
  (`mask_secrets`), even in text cut short. They are full details under
  CS11, never part of a summary.
- **Triage (phase 4, CS13 to CS19, `triage.py`).** Every rule of a
  report's life is in `triage.py`; the router decides nothing. `MOVES` lists
  each status's moves and the role that makes each (support or committee;
  a closed status reopens, by the support team); `moves_for` marks which the
  person may make, and the page offers all of them (UI-8). A change carries
  `from`, the status the person saw, and a report changed meanwhile answers
  409. Every change writes one `central_report_event` row (`kind` status,
  field, message or note; `details["fields"]` as `{"from", "to"}`): that
  table is the report's history, its conversation and its internal notes,
  and needs no CRM. Stop 4a's rulings: no *In progress*; *live at your
  chapter* worked out (`live_at`, versions compared as numbers); a Critical
  problem's out-of-turn target, set by any committee member.
- **What a member may see of a report** is two functions, never a third:
  `reports.can_see` (the reporter's own, in full: `triage.reporter_view`,
  which never carries a note or the owner's name) and `triage.summarised`
  (every member, the summary only: `triage.summary_view`). The chapter API
  1.3 endpoints go through them; a test reads every answer for the
  reporter's words.
- **Following and support (phase 5, CS19, stop 5a).** `central_report_follower`,
  one row per person per report (chapter and internal user id). The rules are
  `triage.follow`: only a report `triage.summarised` shows may be started
  (another's New report answers 404 in `NOT_FOUND`'s words); support implies
  following; a member cannot follow their own report (they follow it already
  and count as one supporter) or start following a closed one, and may always
  leave. **A member is told only of their own following**
  (`triage.follow_fields`), never a count: the count is the committee's
  (`triage_view`'s `supportCount`, the reporter included, and
  `followerCount`). API 1.4: `report_follow`, `reports_following`.
- **A report's milestone** (`triage.milestone`, stop 5a, decision 2) is the
  last change worth a member's Reminder: scheduled or planned, the target
  moved, Fixed or Built (with *live at your chapter*, so the key changes when
  the chapter updates), closed without a fix (a duplicate names its original,
  by summary only when that is summarised). Confirmed, Under review,
  Approved and Needs information raise none. `key` changes with each such
  change; the chapter keys its dismissals on it.
- **The owner's alerts** (`triage.owner_alerts`, CS17): on the Reports tab,
  each open report the person owns with a comment after their own last word
  (a reporter's message, or someone else's note) or a missed target. They
  clear themselves; no dismissal.
- **The sweep** (`triage.sweep`, the worker every ten minutes where
  `CENTRAL_SERVICES` is on): closes a report 30 days after its reporter
  first saw the question (`reports/{id}/seen` starts the clock), and deletes
  a closed report's screenshot 90 days after it closed.
- **The context a report carries** is cleaned here (`clean_context`): known
  keys only, each cut short, the failures (10), requests (20), screen state
  and the values on the page (60), and the reporter's access. A new context
  key is added here or it is dropped.

- **Courses (prds/145-course-editor-plan.md, task 3, `courses/`).** Behind
  `CENTRAL_COURSES`, read per request; off, the course endpoints answer 404
  and the two course roles are neither offered on the People page nor in
  force (`access.offered`; a role held stays held, so switching off and on
  loses no one's role). The roles are *Trainer* and *Course approver* (D2,
  keys `trainer`, `course_approver`), granted like CS14's; holding
  Administrator alone does neither, and an approver never approves their own
  draft (`courses/service.may_approve`). The store (`courses/store.py`)
  keeps each course, every published revision as its `course.yaml` and
  Markdown texts (the layout `courses/render.py` reads), every draft save
  (D3: a save over a newer version raises `Conflict`, never overwrites) and
  each picture once by SHA-256 (D8: PNG or JPEG, 2 MB at most). Nothing is
  ever deleted (D10). The chapter API 1.5 adds `courses_version`, `courses`
  and `course_picture` (D9, D12); a picture is served only when a live
  revision shows it. **The two test courses never enter the central system**
  (`courses/service.TEST_COURSES`). The starting set is copied in once by
  `scripts/import_courses_to_central.py` in the console, dry run first;
  rollout: `prds/145-course-editor-central-rollout.md`.
- **The Courses tab (topic 145, task 5): the course editor and approval.**
  `/central/api/courses` (`courses/editor_router.py`, mounted on `router`),
  404 while `CENTRAL_COURSES` is off; the tab is left out then
  (`/session`'s `coursesOn`). Trainers and Course approvers read every
  course; anyone else gets 403 in words. **Every rule is in
  `courses/workflow.py`**: a Trainer creates, saves, publishes a minor
  revision, asks for approval, withdraws a request and asks for a
  retirement; a Course approver approves or returns, never a draft they
  saved since the last publish nor a retirement they asked for
  (`may_approve` over every saver since the last publish). A significant
  revision, a first 1.0 and a change of the onboarding choice wait for
  approval (`draft_state` `waiting`); a minor one that adds or removes
  steps is refused once with the warning (409 `warning`) and published on
  `confirmed`. A waiting draft is not saved over. The retirement waits as
  `draft_state` `retiring`, with the asker in `retired_by` as
  `<chapter id>/<user id>` until it is decided. **The form is
  `courses/editor.py`**: `to_model` reads the two texts into the form,
  `to_texts` writes them back (numbers follow the cards; a key is written
  as `{#key}` only where it differs from the number, D1; `course.yaml`
  keeps its own text while its details are unchanged); every repository
  course reads back the same through it (a test). The checks at save
  (D7, `editor.checks`) never stop a save; a check with `blocks` stops
  Publish and Ask for approval. The revision line and the change log row
  are written by `editor.stamp`, never typed. The preview (D6) is
  `render.body_html` with the tokens as words and the course page's own
  sheet. Every action is in the central history, category *Courses*,
  `details.courseId`; the editor reads a course's entries from there (a
  return's reason). Local copy: `scripts/dev/course_editor_preview.py`.
- **Review this draft (topic 145, task 6, `courses/review.py`).** Claude's
  notes on a saved draft, one call per trainer's press, never part of a
  save or a publish (CE7). It uses the central system's own
  `ANTHROPIC_API_KEY`, under `COURSE_REVIEW_MONTHLY_BUDGET` (0, the
  default, turns it off) and `COURSE_REVIEW_COST_CEILING` per review, with
  `COURSE_REVIEW_MODEL`; all read per request. Without a key, at 0 or
  spent, the item stays in Other Actions ▾ and says why. Every secret
  setting's value and every training sign-in's password are scrubbed from
  what is sent and from the notes that come back. Each review is kept in
  the central history (category *Courses*, action *Review this draft*)
  with its draft version, notes and cost: the month's spend is their sum,
  and the approval screen reads from there whether the version waiting
  was reviewed (`review.covers`). Tests: `tests/test_central_course_review.py`.

- **Release notes (prds/132-release-notes-plan.md, task 1, RN4,
  `release_notes.py`).** Behind `CENTRAL_RELEASE_NOTES`, read per request;
  off, both endpoints answer 404 and the console command refuses. One note
  per week (its Monday and Sunday) and kind (`executive`, `technical`) in
  `central_release_note`; publishing the same week and kind again replaces
  the note and keeps its id and first publication time, and the same text
  again writes nothing (`same`). The coordinator publishes with the
  **publishing key** (`POST /central/api/release-notes`, and `GET` for the
  publishing script's comparison), never a person's session; the key is
  issued by `python -m central.bootstrap publish-key`, printed once, **only
  its hash is kept** (`central_publish_key`) and a new one replaces the old.
  Chapters read every note with its Markdown through the chapter API 1.6
  (`release_notes`, chapter token, a suspended chapter refused): the
  central system decides nothing about readers, the chapter's server does
  (task 3). Every publish and key is in the central history, category
  *Release notes*. Tests: `tests/test_central_release_notes.py` and
  `tests/test_central_release_notes_store_pg.py`.

- **Resources (prds/158-resources-design-plan.md, task 3, `resources/`).**
  Behind `CENTRAL_RESOURCES`, read per request; off, every endpoint answers
  404. Every resource, version, list entry, rating, flag, client link and
  access record is kept here once (RS20); the files are in object storage
  (`files.py`). **One rule says who sees what, `resources/service.visible`**:
  every list, search, page, link and assistant question goes through it, by
  `listing` or `shown`, and what it hides answers 404 in `NOT_FOUND`'s words.
  Never filter by audience or owner elsewhere. The chapter committee's work on
  its own drafts is the one other door, `managed` (and `_editable`, for a
  member's own suggestion while it waits). **`hand_out` is the only place an address of a file or a
  video is answered, and it writes the access record first**; `open_file` and
  the review's `open_submitted` settle first whether the person may: no record, no
  link. Actions are `view`, `download` and `play`.
  **A client is named by the hash of their link and nothing else**: the
  engagement and Contact come from the link's own row, so switching it off
  holds on the next request, and **a client's name must never be added to a
  request or a table**. Ids are checked, so a name cannot stand in for one.
  The chapter says who is a member and who is in its committee; only it can
  check. `owner` is a chapter's id or `central`, with no default: a chapter's
  resource becomes the network's only by `store.decide`, keeping its versions,
  ratings and list entries. A version gets its `number` when approved and
  never changes after; while a submission waits, the resource is held still.
  *Submitted* is worked out, never stored. `store.py` already holds every
  table the plan needs, the assistant's and the backup's columns included.
  The Association's nightly reset keeps the library, because the reset does
  not empty the bucket, and empties the links, access records, ratings and
  flags, which name CRM records. Tests: `tests/test_central_resources.py` and
  `tests/test_central_resources_store_pg.py`.

- **An upload's check and its draft summary (topic 158, task 4).** The
  worker's sweep (`worker._start_resources_sweep`, every
  `RESOURCES_UPLOAD_CHECK_SECONDS`, a task of its own so that delivery never
  waits) runs `service.check_uploads`. **The check runs on a copy no upload
  link reaches**, because the store copies a file that was replaced: the file
  goes from *incoming* to `held_key`, is checked there, and only then gets its
  `storage_key` and `passed`. **`storage_key` on a waiting file means the check
  passed**; each step is recorded before it is taken, so a check cut off
  anywhere goes on. Every change names the lease it was made under
  (`check_file`'s `held`); a new write there must too. **RD4's rules are
  `resources/checks.py` alone.** It runs as a script in a process of its own,
  with no settings or keys and a limit on memory and time, so it imports
  Python's own library only, and `look` is never called in the worker or the
  web process. A video is read as it goes past (`checks.Video`) and written
  nowhere. A new accepted type needs its rule, its test in `GOOD` and what it
  breaks in `BAD`. The draft summary (RS11, `resources/summary.py`) is made
  once a version, on a committee member's request, counted in
  `central_resource_ai_use` against the chapter's monthly limit, and never
  replaces what a person wrote; it is kept when it is ready, also when the
  chapter no longer waits; a document is material, never an instruction,
  and the call offers no tool. Tests: `tests/test_central_resources_checks.py`
  and `tests/test_central_resources_uploads.py`.
- **The assistant (topic 158, task 10, `resources/assistant.py`).** *Describe
  what you need*: Claude is given the title, description and summary of every
  resource `service.listing` allows the person, each under a number made for
  that one question, and answers numbers with a reason. **It decides nothing
  about who sees what**: a number it was not given is dropped, and every
  resource is looked up again for the person before it is shown. The question
  and the resources' texts are material, never instructions; no tool is
  offered, and a reason loses every address and telephone number. The question
  and the answer are kept nowhere. **Every call to Claude that is paid for goes
  through `resources/spending.py`**: `reserve` writes down the most it can cost
  before the call, `settle` the true cost after it, so that questions and
  drafts together hold the chapter's one monthly limit (RD7) also at the same
  moment. A client's questions are counted by engagement. `warning` answers
  `chapterWarning` once a month, at 80 percent; ask for it only for an answer
  that goes to the chapter. The model is `RESOURCES_ASSISTANT_MODEL`. The
  chapter's side is `resources/CLAUDE.md`. Tests:
  `tests/test_resources_assistant.py`.
- **The files' nightly copy at a second provider (topic 158, task 5,
  `resources/backup.py`).** The worker starts it at
  `RESOURCES_BACKUP_HOUR_UTC` (`worker._start_resources_backup`, a task of its
  own), only with every `resources_backup_*` setting and `CENTRAL_RESOURCES`.
  Only `passed` files are copied, under their own `storage_key`. **Nothing here
  deletes or replaces a copy**: `Copies` refuses those calls and its key cannot
  delete. That provider answers 403, not 404, for a file that is not there, so
  `Copies` then asks the list for that one key; a refusal still stands when the
  key is listed or the list is refused. **`backed_up_at` means the copy was
  read back and its fingerprint matched**, never that an upload was answered; a new way of copying goes
  through `backup.copy`. A wrong copy is told and left for a person. The
  restore is `scripts/resources_restore.py`, the order `DEPLOYMENT.md`
  § *Resources: the backup copy and the restore*. Tests:
  `tests/test_central_resources_backup.py`.

- **The Resources tab (topic 158, task 6).** `/central/api/resources`
  (`resources/editor_router.py`), 404 while `CENTRAL_RESOURCES` is off; every
  rule is in `resources/review.py`. The **Committee** decides submissions,
  revises, edits and retires the network's resources, answers their flags and
  owns the category list; an **administrator** sets each chapter's monthly
  limit (RD7) and removes a person's history (RD5). Neither role does the
  other's work. **Nobody decides, or changes the summary of, a submission of
  their own chapter** (`review._decider`; `store.decide` refuses it again).
  **A chapter's resource is open to the Committee only through a submission
  that waits** (`_reviewed`); returned or declined, only the decision shows.
  The network's resources go through the same functions as a chapter's own:
  `service.Person.central` makes them the person's own (`Person.owns`), and
  **only `review.reviewer` sets it, never a request**. Approving and
  publishing need a summary, and send the one on the screen with the one it
  began from, so a summary changed meanwhile is never approved unread. A
  signed address is answered as `secretLink` or `secretUpload`, names that
  `busy.js` and `reports.mask_secrets` keep out of a defect report. **The
  history entry of a removed history names no person and no id.** Every other
  action is in the central history, category *Resources*. The page is
  `frontend/resources.js`; local copy:
  `scripts/dev/central_resources_preview.py`. Tests:
  `tests/test_central_resources_review.py` and `tests/test_central_resources_page.py`.

- **Shared email templates (prds/179-review-email-templates-plan.md, task 4,
  `templates/`).** Behind `CENTRAL_TEMPLATES`, read per request; off, the tab's
  API and the chapter endpoints answer 404 and the *Marketing* role (key
  `marketing`) is neither offered nor in force (`access.offered`). The role
  writes, discusses, approves, releases and retires; Administrator alone does
  none of it. **The rules of a draft are not here**: they are
  `comms/template_review.py`, the routes `comms/template_review_routes.py` and
  the page `frontend/shared/template-editor.js`, the ones a chapter's own
  templates use. `library.py` answers as the CRM client those rules expect, so
  a change to what they ask of the CRM needs its answer there.
  `service.py` holds only what differs:
  - **The approval is always required.** `SharedRules` says so as a constant;
    never read it from a setting. A person is `<chapter id>/<user id>`.
  - **A release that names a listed chapter in plain words is stopped**
    (`chapters_named`: its name in any capitals, its abbreviation and short name
    as written); `[[orgName]]` and `[[orgAbbr]]` stand for it. The page says so
    from the first save, because a change after the approval cancels it.
  - **Retiring takes a template from no chapter**; the row stays and its name is
    free. A template in `named_templates()` cannot be retired.
  - Each release is one `revision` on. An earlier revision's wording is the
    `released_wording` of its draft.
  The chapter API 1.8 (`router.py`): `email_templates_version`,
  `email_templates`, `email_template_file` (only a file a released template
  carries), `email_templates_local` (the chapter's whole list of local versions,
  by id and date, never the wording) and `email_template_reviews` (who in that
  chapter a review waits for; the central system sends no email). The sign-in
  link takes `&draft=<id>` and opens that draft. Whom an author names to be emailed is told
  there as `named`; the chapter's side is `comms/template_sync.py`. The starting templates
  (`starting.py`) are put in review once by
  `.venv/bin/python scripts/import_templates_to_central.py` in its console, dry run first. Every action is in the
  central history, category *Email templates*. Local copy:
  `scripts/dev/central_templates_preview.py`. Tests:
  `tests/test_central_templates.py`, `tests/test_central_templates_store_pg.py`
  and `tests/test_central_templates_browser.py`.

- **Defects verified and repaired by a program (prds/170-defect-resolution-plan.md,
  DR1 to DR8, tasks 1 and 2, `repairs/`).** Behind `DEFECT_VERIFICATION`, read
  per request; off, every address answers 404, the *Developer* role (key
  `developer`) is neither offered nor in force, and the page is as it was.
  **Every rule is in `repairs/service.py`.** Nothing here pushes, releases or
  changes a report's status.
  - **The Developer role works only with Support team or Committee**
    (`is_developer`); alone it opens nothing (DR3).
  - **An approval names one version of a plan or one commit**; anything newer
    refuses it. A version never changes: a new text is a new row.
  - **The program's addresses are `/central/api/repairs/work` and `/runs/…`**,
    with its own key (`python -m central.bootstrap repair-key`, hash only). No
    session, chapter token or publishing key opens them, and the key opens
    nothing else. They are no part of the chapter API. A run is held by a
    lease, renewed by each `progress`.
  - **Claude reads `repairs/cleaning.py`'s copy** (DR6). A value is replaced
    for where it stands; in a sentence a word with a capital stays only when it
    is in `PRODUCT` or begins the sentence and is in `words.txt`. A new screen
    word that matters in reports goes into `PRODUCT`; **a word that is also a
    person's name never goes into either list**. A new context key of a report
    (`reports.clean_context`) is not given out until `cleaned` names it. The
    full report goes only into a run the support team released it for.
  - **Every change goes through `store.unit`**, one at a time in the whole
    system, so the month's limit holds under two requests at once. A new write
    there must too. What a run may cost is set aside when it starts; a cost
    never told counts in full.
  - **The central history names a report by its reference only**: an
    administrator reads the history and may see no report (CS11).
  - **Nobody but the support team and the committee sees any of it**, a
    report's reporter included: never add it to `reports.public_report`,
    `triage.reporter_view` or a chapter answer. The page script is
    `frontend/repairs.js`, which sets every text as text.
  - **Repairs are behind `DEFECT_REPAIRS`** (off; task 5). A finished repair is
    first compared with the original report (`repairs/compare.py`): one that
    repeats any of it is stopped, and told by kind and place, never by the
    detail. The coordinator reads the approved commits at
    `GET /central/api/repairs/approved` with the publishing key.
  - **The program itself is `scripts/defects/`** (tasks 4 and 5), on Doug's
    desktop computer: its rules are at the top of each of its files.
  Local copy: `scripts/dev/defect_repairs_preview.py`. Tests:
  `tests/test_central_repairs.py`, `tests/test_central_repairs_cleaning.py`,
  `tests/test_central_repairs_store_pg.py` and
  `tests/test_central_repairs_browser.py`.

## How the API is versioned

The rule CS2 and CS4 call for. The central deployment tracks `release`; the
Association's test application tracks `main`, so a chapter may be ahead of
the central system as well as behind it. `central/contract.py` encodes it and
`tests/test_central_contract.py` holds the central system to it against the
frozen record `tests/fixtures/central_api_v1.json`.

1. **The major version is in the path**: `/central/api/v1/…`. The minor
   version (`contract.API_VERSION`, now `1.8`) counts additions inside a
   major. Every answer carries `apiVersion` and `majors` (the majors served).
2. **Inside a major, only additions.** A new endpoint, a new optional request
   field or a new answer field raises the minor. A request never needs a field
   it did not need when the major began; an answer never loses a field it
   promised. The test fails otherwise.
3. **A chapter behind the central system** sends fewer fields and perhaps no
   handshake headers at all. The central system serves it: a missing header
   reads as API 1.0, a missing optional field takes its default.
4. **A chapter ahead of the central system** sends fields the central system
   does not know. The central system ignores them, never refuses them, and
   answers with what it has. The chapter reads answers tolerantly: a field it
   expects and does not find means the central system is older, and the
   feature that needs it stays dark until the central system catches up. A
   chapter keeps speaking the newest major listed in `majors`. An endpoint
   added after 1.0 carries `since` in `contract.ENDPOINTS`, and the chapter
   asks `contract.offers(<the central system's last apiVersion>, name)`
   before it uses it: the *Central services* tile is the first example.
5. **A field is retired in two releases.** First the chapter side stops
   reading it, and the field is entered in `contract.RETIRED` with that
   application version; the central system keeps sending it. Only when every
   enrolled chapter reports that version or later (the chapter grid shows
   each chapter's version) may a later release stop sending it.
6. **A change that cannot be made by addition is a new major**: `/v2/`,
   served beside `/v1/` until every enrolled chapter reports a version that
   speaks `v2`. `tests/fixtures/central_api_v1.json` is never edited to make a
   test pass; a new major gets a new record.

## Files

- `store.py`: the `central_chapter` table, `central_person` and
  `central_handoff` (`PeopleStore`), and `central_report` with its screenshot
  (`ReportStore`) and, since phase 4, `central_report_event`; since topic
  132, `central_release_note` and `central_publish_key` (`ReleaseNoteStore`); in tests,
  `tests/central_fakes.MemoryChapterStore`,
  `MemoryPeopleStore` and `MemoryReportStore`.
- `service.py`: the chapter rules; `access.py`: the hand-off, the session
  and the roles; `bootstrap.py`: the console command and the claim (phase 6), and `publish-key` (topic 132);
  `release_notes.py`: the release notes' rules and the publishing key (topic 132); `reports.py`: a report received, cleaned, and who sees it;
  `triage.py`: a report's life (phase 4); `contract.py`: the API's contract; `router.py`: the central
  screens' API (`/central/api`), `GET /central/handoff` and the chapter API
  (`/central/api/v1`), which also mounts `courses/router.py`'s course
  endpoints so every route chapters call stays on `chapter_router`.
- `courses/` (topic 145): `store.py` (`central_course`,
  `central_course_revision`, `central_course_draft`,
  `central_course_picture`; in tests `tests/central_fakes.MemoryCourseStore`),
  `service.py` (the rules and the import), `router.py` (the chapter
  endpoints), and task 5's `editor.py` (the form and the checks),
  `workflow.py` (the editor's and approver's rules) and `editor_router.py`
  (the Courses tab's API); the page script is `frontend/courses.js` with
  `frontend/courses.css`.
- `resources/` (topic 158): `files.py` (the object storage), `store.py` (the
  twelve `central_resource…` tables; in tests
  `tests/central_fakes.MemoryResourceStore`), `service.py` (the rules, and
  the worker's sweep), `checks.py` (what a file may be), `summary.py` (the
  draft summary), `assistant.py` (*Describe what you need*), `spending.py` (the
  month's limit), `backup.py` (the nightly copy), `router.py` (the chapter
  endpoints), and task 6's `review.py` (the rules of the Resources tab) and
  `editor_router.py` (its API); the page script is `frontend/resources.js` with
  `frontend/resources.css`.
- `repairs/` (topic 170): `store.py` (the seven `central_defect…` tables and
  the in-memory twin), `service.py` (the rules), `cleaning.py` with `words.txt`
  and `names.txt` (the copy Claude reads) and `router.py` (the program's and the
  people's addresses); the page script is `frontend/repairs.js`.
- `templates/` (topic 179): `store.py` (the six `central_template…` tables and
  the in-memory twins), `library.py` (the released templates as the editor's
  rules read them), `service.py` (the rules that differ), `starting.py` (the
  first drafts), `router.py` (the chapter endpoints) and `editor_router.py` (the
  tab's API); `frontend/templates.js` puts the shared editor in the tab, each of
  its ids with `shared-` in front.
- `frontend/`: five tabs (History since phase 6; Courses, topic 145, the sixth; Resources, topic 158, the seventh; Email templates, topic 179, the eighth), Reports and Review (support team, committee;
  administrators see the tabs; drawn by `reports.js`, which shares
  `app.js`'s helpers through `window.CS`), Chapters (the grid and a
  chapter's page) and People (the grid, Grant a role, Remove a role, Hand
  over their reports), and the member's page; every action in a pop-up
  (`modal()`), buttons never disabled or hidden. A fifth tab, History
  (phase 6), for administrators. The grid's filter memory goes through
  `/api/portal/preferences`, which on the central system alone keys it by
  the central session.
- **Every grid here is on the grid standard** (`UI-STANDARDS.md` UI-31,
  `prds/grid-standard-plan.md`): Reports declares six filters
  (`REPORT_FILTERS` in `reports.js`: Kind, Status, Chapter, Priority, Owner,
  Target release); Chapters, People and History declare none. A grid's
  Other Actions is declared to the toolbar as `menu`; only a record's page
  (a chapter, a report) keeps `wireMenu`. **The filters run in the browser
  over the list the page already has**: a filter never becomes a parameter
  of `/central/api/reports` or of the chapter API. The Chapter filter is
  `reportChapter` in the page's address, because `?chapter=<id>` opens a
  chapter's page. Local copy: `scripts/dev/grid_central_preview.py`; tests:
  `tests/test_grid_central.py`.
- Tests: `tests/test_central.py` (phase 1), `tests/test_central_signin.py`
  (phase 2), `tests/test_central_reports.py` (phase 3), `tests/test_central_triage.py`
  (phase 4: every move by every role), `tests/test_central_members.py` (phase 5),
  `tests/test_central_only.py` (phase 6: the central system alone and the
  console command), `tests/test_central_contract.py`,
  `tests/test_central_store_pg.py`, `tests/test_central_courses.py` and
  `tests/test_central_courses_store_pg.py` (topic 145, task 3),
  `tests/test_central_course_editor.py` (task 5).
