# Central services, the chapter's side — `reporting/`

Plan and rulings: `prds/central-services-plan.md`. The central role is
`central/` (`central/CLAUDE.md`, which also holds the API versioning rule).

- **Behind `CENTRAL_REPORTING`**, read per worker pass and per request. Two
  more settings: `CENTRAL_SERVICES_URL` (the central system's web address)
  and `CENTRAL_ENROLLMENT_CODE` (a secret: editable, never readable).
- **`service.run_once` is the one path**, called by the worker every minute
  and by System Settings' *Check now* (`POST /setup/api/central/check`). It
  sends a waiting code, then checks in right after enrolling and every
  `HANDSHAKE_SECONDS` (300).
- **The token is kept encrypted** with `APP_ENCRYPTION_KEY` in `central_link`
  (one row for each connection), never plain, and re-locked by `scripts/rotate_encryption_key.py`.
  No encryption key, no enrollment.
- **A token is only sent to the address it came from.** A changed
  `CENTRAL_SERVICES_URL` sends nothing until a new code is entered.
- **Two connections (#169, `prds/169-central-modes-plan.md`, task 1; behind
  `CENTRAL_MODES`, off by default).** `store.FIRST` (`central`) is the one
  every chapter has; `store.PRODUCTION` (`production`) is a second, to the
  production central system, for an application that is itself a central
  system (the Association, whose first goes to its own test copy). Each is a
  row of `central_link` with its own address, code and token
  (`CENTRAL_PRODUCTION_URL`, `CENTRAL_PRODUCTION_ENROLLMENT_CODE`).
  - **The link store decides the connection**: `link_store(settings,
    PRODUCTION)`, and every function given a store uses that store's address
    (`store.connection_of`). A function given only the link's row takes
    `connection`. `link_store(settings)` is always the first.
  - `service.switched_on` says whether a connection may send at all; the
    second needs `CENTRAL_MODES`, `CENTRAL_SERVICES` and `CENTRAL_REPORTING`,
    so never a chapter. `service.usable` is the one condition under which a
    token is sent (on, enrolled, at the address it came from); never test
    those parts by hand. `service.modes_in_effect` is what a page asks.
  - **A report goes to its stored `destination`**, a connection's id, set by
    `delivery.capture` and never changed; it waits for that one and never
    falls back. Rows from before revision 0078 go by the first.
  - **Release notes, shared courses and shared email templates use the first only**: the second is
    asked nothing outside `service.PRODUCTION_ENDPOINTS`.
  - **Ruling 179.5 (Doug, 01-01-27) widens the second by one question**: with
    `TEMPLATES_FROM_CENTRAL` also on, it asks who a template review waits for or
    was decided for (`email_template_reviews`), and never for a template
    (`comms/template_sync.check_production_reviews`).
  - `service.run_all` and `delivery.deliver_all` run both side by side; one
    failing or slow never stops the other. The worker and *Check now* call
    these, never `run_once` or `deliver_due` alone.
  - Both set to the same address: the second sends nothing and says so.
- **Production or Testing on screen (#169, task 2, CM3 to CM7).**
  `members.in_effect` is what every page and address asks; false, all of it is
  as in a chapter. The member's word for `production` is Production, for
  `central` Testing (`members.SYSTEM_WORDS`).
  - **`?system=` names the central system** in a link and an API address
    (`/reporting/open`, `?report=`, `seen`, `reply`, `follow`). Without it, the
    first connection: links made before the switch go on working. A new link
    to a report must name its system, or it opens at the wrong one.
  - The form (`destinations: true`) asks first where the report goes. The
    choice is never kept in the draft, and `POST /reporting/api/reports`
    refuses a report that names none.
  - `my_reports_in_both` and `reminders_in_both` read both side by side; a
    system that fails is named and never hides the other. *Across the
    network*, following and the form's suggestions are production's alone; the
    suggestions show only once Production is chosen, because supporting one
    acts there.
  - `GET /reporting/api/test-copy`, without a sign-in, puts the striped band
    on this application's own Central services page.
  - Tests: `tests/test_central_modes_form.py`, `tests/test_central_modes_browser.py`.
  - Tests: `tests/test_central_modes.py`, `tests/test_central_modes_pg.py`;
    local copy: `scripts/dev/central_modes_preview.py` (with no database, task 2's
    screens; with one, System Settings).
- **A code is sent once**: `spent_code_hash` is the last code sent, accepted
  or refused. A used code is cleared from System Settings
  (`settings_store.clear`); one set in the deployment's configuration cannot
  be, and the status says to remove it there.
- **Every request carries the handshake** (`service.headers`): this
  application's version, release tag and API version.
- **What System Settings shows** is `service.status`: words, never the token.
  It is the Feature readiness card *Central services — this chapter's
  connection* (`setup/readiness.central_block`, drawn by `renderCentral` in
  `setup/frontend/app.js`).
- **The *Central services* tile** (phase 2, CS7) is every signed-in
  member's, shown by `portal.router._central_tile` while `service.can_open`
  holds: the connection on, enrolled at the address now set, and the central
  system's last `apiVersion` offering `handoff` (1.1). It replaces the CRM
  administrators' own `/central/` tile. It opens `GET /reporting/open`
  (`router.py`), which re-reads the person's sign-in from the CRM (an ended
  sign-in or a deleted account opens nothing), asks the central system for a
  ticket naming the person by **internal user id** (`service.open_central`),
  and redirects only to the central system's own `/central/handoff`. A
  refusal is a page in words with Home.
- **Reports (phase 3, CS8, CS10, CS20, `delivery.py`).** Help's two buttons
  open the central report form while `delivery.can_report` holds (connection
  on, enrolled at the address now set, the central system last heard at API
  1.2 or later); `header.js` asks `GET /reporting/api/state` each time Help
  opens, and otherwise keeps the email form. The form is
  `frontend/shared/reportform.js`. `POST /reporting/api/reports` saves the
  report in `reporting_report` **before anything is sent**, adding what the
  page may not supply (chapter, version, release tag, reporter and their
  access from the sign-in, browser, time, record id read from the address),
  then tries once at once; the worker sends the rest every minute
  (`deliver_due`, a lease per report), waits 1, 2, 5, then 10 minutes after a
  failure, treats 400/413/422 as refused for good, and **deletes the
  chapter's screenshot once the central system accepts the report**.
- **More detail (`REPORT_DETAIL`, #121, CS10 widened 12-13-26).** With the
  switch on, the report also carries what the member did, the form, the
  console, the page's age and what the last 10 requests sent and received
  (`busy.js` keeps them; the bodies in the page's memory only). `delivery`
  keeps them only with the switch on, cleaned by the central system's own
  `clean_*` rules, and drops the bodies first when a report would pass 2.4 MB.
  `tests/test_client_errors.py` still holds the `client-error` lines to "never
  a body"; never send a body anywhere else.
  `alert_stuck` raises the alert once for a report 24 hours old or refused.
  System Settings' central card counts what waits; *Check now* sends all.
  A waiting report cannot be edited.
- **The screenshot** is made by `CBMPicture.capture` in
  `frontend/shared/picture.js`, which the email templates' Discussion uses too
  (#179), with the vendored modern-screenshot
  (`frontend/shared/vendor/modern-screenshot/`, MIT, in `NOTICE`) and the
  form marked `data-cbm-noshot` so it is left out. `pageFonts`, in the same
  file, puts the page's web fonts into it; a picture drawn before that (#172) shows wrapped,
  overlapping words the member did not have. Embedded frames come out
  blank. The page's state and values are read before the form opens;
  passwords, and any field named like a password, secret or token, never.
- **My reports (phase 5, CS18 to CS20, `members.py`).** The page
  `/reporting/reports/` (served by `core/app.py`, 404 while the switch is
  off; `frontend/`), a home page tile (`portal.router._my_reports_tile`) and
  a button in Help (`/reporting/api/state`'s `myReports`), all while
  `members.connected` holds (the central system last heard at API 1.3 or
  later). `members.features` says what the central system offers; following
  needs 1.4 and stays dark below it. **This side decides no visibility**:
  it asks (`service.ask_central`) and words the answer; a 404 from the
  central system stays a 404 in the same words. Reports saved here and not
  yet accepted show first, as *Waiting to send* (`QueueStore.waiting_for`),
  whether or not the central system answers.
- **My reports' two grids are on the grid standard** (`UI-STANDARDS.md`
  UI-31): `MINE_FILTERS` (Kind, Status) and `NETWORK_FILTERS` (Kind, Status,
  Following, offered only while `features.follow` holds) in
  `frontend/app.js`, applied in the browser to what `/reporting/api/mine`
  and `/reporting/api/network` already answer; no filter is ever sent to
  the central system. The two tabs switch what the page shows and are not
  filters. Local copy: `scripts/dev/grid_central_preview.py`; tests:
  `tests/test_grid_central.py`.
- **The report Reminders** are `members.reminders`, called by
  `portal.router.home_needs` (kinds `reportq` and `report` in
  `portal/needs.py`): a question waiting on the member, a new message from
  the support team, and a report's `milestone` (their own, or one they
  follow, reached after they began to follow). Each carries a `dismiss` key;
  `POST /reporting/api/reminders/dismiss` stores it in `reporting_dismissal`
  for the member, and a newer change has a new key (UI-19).
- **The report form's suggestions** (`frontend/shared/reportform.js`) read
  `/reporting/api/network` once per form and match the title's words against
  each open summary in the browser; *This is my problem too* posts
  `/reporting/api/reports/{id}/follow` with support.
- **Release notes in Help (topic 132, task 3, `notes.py`, rulings RN1 to
  RN3).** Behind `RELEASE_NOTES`, read per request; off, Help has no
  section and `GET /reporting/api/release-notes` and `…/{id}` answer 404;
  the central system alone shows none. The notes are read from the central
  system's `release_notes` (API 1.6, `contract.offers`) and kept ten
  minutes per process (`notes.CACHE_SECONDS`; a failed read is never kept).
  **This server decides who reads what**: every member the executive notes,
  `SYSTEM_MANAGEMENT_ALLOWED_TEAMS` and CRM administrators (`is_member`)
  the technical ones too; a technical note asked for by anyone else answers
  404 in `notes.NOT_FOUND`'s words, the same as a missing note. A note is
  drawn from its Markdown by `core/note_render.py` (no change log, no first
  heading) and sent as a tree of whitelisted tags and text
  (`note_render.nodes`) that `header.js` builds node by node: Help never
  parses HTML (`tests/test_ui_header.py` forbids `innerHTML`). Not
  connected, or a central system older than 1.6 or with its own switch off:
  a sentence in words (`notes.UNCONNECTED`, `notes.OLDER`). Tests:
  `tests/test_release_notes_help.py`; local copy:
  `scripts/dev/release_notes_help_preview.py`.
- Tests: `tests/test_central_members.py` (phase 5); `tests/test_central_reports.py` (phase 3); `tests/test_central.py` and `tests/test_central_signin.py` drive
  this side against the central app through `httpx.ASGITransport`;
  `tests/central_fakes.MemoryLinkStore`.
