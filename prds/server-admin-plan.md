# Server Administration — plan

Last Updated: 12-13-26 17:45 · Revision 0.42 — change log at the end.

**Status: approved as written by Doug 12-02-26. Designed 12-02-26 in a
Claude Code session with Doug; the five rulings SA1 to SA5 are his, and he
approved SA6 to SA9 and the rest of the plan with them. Phase 0 done
12-02-26 (§ 9); phase 1 built as v0.367.0, dark behind `SERVER_ADMIN`;
**stop 1 passed 12-02-26** on the Association's server (Doug: "all steps
passed"; agent active, two database copies on disk, read 13:57). Phase 2
built as v0.368.0; **stop 2 passed 12-02-26** (Doug: "all steps completed
successfully"): reviewed as Admin and as Doug Bower, a team member who is
not an administrator; the read-only DigitalOcean token is set on the
Association; agent 1.1.0 runs there and linked itself to its droplet.
Phase 3 built as v0.369.0; **stop 3 passed 12-02-26** (Doug: "All
runbook steps completed successfully"): every action run once on the
Association's server — one snapshot per data-changing action, the security
updates installed, the reboot back within 10 minutes, the patch refused
for a release that is not later, Reboot switched off and back on in
`actions.conf`. Two faults found and fixed on the way: the snapshot token
needs `image:create` (SA12), and v0.369.0 asked for a snapshot every
minute when a write failed after the request (v0.369.1; 23 snapshots, 22
deleted). Phase 4 is next. (The stop 1 runbook named the wrong sign-in, Doug Bower;
stop 1 was done as Admin, which the CRM's action log shows.)**

## 1. Purpose

Each chapter runs its CRM on a DigitalOcean server that today is looked
after by hand: a person signs in over SSH and runs the scripts in
`scripts/` (`on_crm.sh`, `patch_php2shell.sh`, `crm_table_sizes.sh`,
`crm_signin_report.sh`). Failures have been found late — the certificate
job that can never succeed, upload folders owned by the wrong user after a
restore — because nothing watches the server.

This plan adds **Server Administration**: a page in this application that
shows a chapter's CRM server and the application's own hosting, warns when
something is wrong, and runs a fixed menu of maintenance actions, so a
chapter administrator can look after the server without SSH or a terminal.

## 2. Terms

- **Server** — one DigitalOcean droplet that runs a chapter's CRM. One
  chapter may have more than one server (Cleveland's production CRM, the
  documentation site); each is enrolled separately.
- **Agent** — the small program this plan installs on each server. It runs
  as a system service on the server itself, not inside a container.
- **Reading** — one set of figures the agent sends: processor, memory,
  disk, container states and the rest of § 5.1.
- **Report** — the message the agent sends to the application once a
  minute. It carries one reading and the results of any finished actions.
- **Action** — one entry on the fixed menu in § 5.3. An action is named,
  never written as a command.
- **Action menu** — the complete list of actions the agent knows. The
  agent refuses any name not on it.
- **Enrollment** — connecting one server's agent to one deployment of the
  application, by a one-time code.
- **Silence alarm** — the alert the application raises when a server's
  agent has sent no report for a set time.
- **Hosting account** — the DigitalOcean account that holds a server or
  the application's App Platform app. Usually one account holds both.

## 3. Rulings (Doug, 12-02-26)

- **SA1 — Reach.** The application reaches the server through the
  DigitalOcean application programming interface (API) **plus an agent**
  on the server that answers only a fixed action menu. Never a stored SSH
  key, never a general command shell. (Option C of A / B / C.)
- **SA2 — Direction.** The agent **pushes**: it calls the application once
  a minute with a report and collects any waiting actions. The server
  takes no new connections from the internet. An agent that goes quiet
  raises the silence alarm.
- **SA3 — Where the agent runs.** Directly on the server as a system
  service: one Python program, installed and updated by one script.
  (Announced as following from SA1 and SA2; Doug did not object.)
- **SA4 — One release.** Readings and actions ship together (Doug chose
  this over "watch first, act later"). Two safeguards follow: every action
  is run on the Business Mentors Association's server in the release check
  before the switch is turned on anywhere else, and every action that can
  change data takes a server snapshot first and refuses to run if the
  snapshot fails.
- **SA5 — Who acts.** The System Management Team sees the page
  (`SYSTEM_MANAGEMENT_ALLOWED_TEAMS`). **Only CRM administrators run an
  action** — the same `isAdmin` check System Settings uses. The buttons
  stay visible to every viewer; a non-administrator's press answers "Only
  a CRM administrator can run this."

- **SA10 — The safety copy before an action** (Doug, 12-02-26, after
  phase 0 found a running snapshot may hold a damaged database): the agent
  first writes a full database dump to a file on the server, then the
  snapshot is taken with the server running. A restore reloads the
  database from that dump. The CRM never goes down for a safety copy. Cost:
  one extra restore step, and each action starts later while the dump is
  written. If the dump fails, the action is refused.

- **SA11 — The nightly database copy** (Doug, 12-02-26, after phase 0
  found no dump job on the Association's server): the agent writes a
  database dump every night at 02:00 server time and keeps the newest 7 on
  the server, using the same code as SA10's safety copy. The page warns
  when the newest is older than 2 days. Sending the copy off the server is
  a later addition (§ 7, after phase 4). Cost: until then, a chapter
  without DigitalOcean backups switched on has no protection against
  losing the whole server; the page shows whether backups are on.

- **SA12 — Where the snapshot permission lives** (Doug, 12-02-26, option
  A, before phase 3): DigitalOcean has no snapshot-only permission; taking
  one is a droplet action needing `droplet:update` — and `image:create`,
  found at stop 3 when a token with `droplet:update` alone was refused
  (HTTP 403; DigitalOcean's API reference lists both for a snapshot) —
  which can also power off, resize and rebuild the droplet. The application holds a **second,
  separate token** for it (`DO_SNAPSHOT_TOKEN`, a secret), beside the
  read-only one. Empty, every action that needs a snapshot is refused (SA10).
  Cost, accepted: a broken-into application could power off, resize or
  rebuild the CRM droplet — wider than the action menu SA1 meant to be the
  limit.
- **SA14 — Where a newer CRM release is reported** (Doug, 12-05-26, page
  only): the server's Details page shows its CRM version and any newer
  release. A newer release never turns the server amber and never sends an
  alert. Cost, accepted: someone has to open the page to notice a waiting
  patch.

- **SA15 — The patch action takes minor versions** (Doug, 12-06-26, option A,
  phase 8): *Apply a CRM patch* installs a later patch or a later minor
  version of the same major (10.1 → 10.2); a major version stays by hand.
  Cost, accepted: a minor version can carry database changes a patch does
  not; a failure is caught by the migration check (8b) and undone from the
  snapshot, with the CRM down until the restore.

- **SA16 — When a patch is done** (Doug, 12-06-26, option C, phase 8):
  the CRM container's start-up log decides ready or failed, then EspoCRM's
  `app-check` must pass every line but *Cron is enabled*, which is shown
  and never decides. Cost, accepted: about a minute more per patch, and a
  server that already failed an `app-check` line reads Failed after a good
  patch, said in words.

- **SA17 — The cache guard before every patch** (Doug, 12-06-26, option
  A, phase 8): the action stops the CRM, empties EspoCRM's cache and
  proves the CRM installed with a one-off container before starting the
  new release, as `scripts/upgrade_espocrm10.sh` does. Cost, accepted:
  30 to 60 seconds more down, and slower first pages while the cache
  rebuilds.

- **SA13 — Where it is rolled out** (Doug, 12-02-26, option A, phase 4):
  Cleveland production first, then Boston. crm-test (no longer the test
  system, SSH closed from Doug's desktop computer, reset nightly) and
  Lakeside (a rehearsal server due for teardown) are not enrolled. Cost,
  accepted: crm-test stays unwatched.

Decided by the session, open to push-back:

- **SA6 — Reading history.** Minute readings kept 7 days; hourly averages
  kept one year.
- **SA7 — The application's own hosting** is shown read-only: deployment
  state, the commit it runs, `/healthz`, the worker heartbeat. No redeploy
  or rollback button — rollback stays a feature switch, as `DEPLOYMENT.md`
  rules.
- **SA8 — The server owner can switch an action off on the server itself.**
  The agent reads a local file (`/etc/cbm-agent/actions.conf`) listing the
  actions it will run; an action not listed there is refused even when the
  application asks. Default: every action on. This is the one control an
  application compromise cannot override.
- **SA9 — Two tokens, one account usually.** A deployment stores one
  DigitalOcean token for the server's hosting account and, only when it
  differs, one for the application's hosting account (Boston's application
  sits in a different account from Cleveland's).

## 4. Architecture

Three parts, all in this repository.

**4.1 The agent — `server_agent/`.** One Python file plus an install
script and a system service unit. Standard library only, so it runs on the
server's own Python with nothing to install. Once a minute it:

1. Collects a reading (§ 5.1).
2. Sends the report to `POST {APP_BASE_URL}/servers/api/agent/report`,
   carrying its server token in the `Authorization` header.
3. Receives in the answer any waiting actions, each with an id and its
   parameters.
4. Runs each action that is on the action menu and allowed by
   `actions.conf`, one at a time, with a time limit per action.
5. Sends each action's result — finished or failed, the last 200 lines of
   output — in the next report.

The agent only ever opens connections outward, over HTTPS, to the one
application address it was enrolled with. It writes nothing to the CRM
except through the actions.

**4.2 The application side — package `servers/`.** The usual shape:
`service.py` (readings, actions, the DigitalOcean API calls),
`router.py` (the page's endpoints, the team gate, the administrator check,
the agent's report endpoint), `frontend/` (the page). Route
`/servers`, page title **Server Administration**. The DigitalOcean API
client is `core/digitalocean.py`, beside the other integration clients.

The **worker** runs three jobs: the silence alarm check, the alert check
on the latest readings (§ 5.4), and the hourly roll-up and clean-up of
readings (SA6). It also polls the DigitalOcean API every 5 minutes for
what only DigitalOcean can see: backups, snapshots, the firewall, billing,
App Platform deployments.

**4.3 Storage — migration `0056_server_admin`.** Four tables:

- `server` — one row per enrolled server: name, droplet id, hosting
  account (which token), the agent token's hash, enrollment time, last
  report time, agent version.
- `server_reading` — one row per report, the reading as JSON. Kept 7 days.
- `server_reading_hourly` — hourly averages and maxima. Kept one year.
- `server_action` — one row per action: what, parameters, who asked, when,
  the snapshot id taken first, state (`waiting` / `running` / `finished` /
  `failed` / `refused`), output. Never deleted.

Every action is also recorded through `core/action_log.py` at the router.

**4.4 Settings.** Read per request, all through `/setup`:

- `SERVER_ADMIN` — the switch, off by default.
- `DO_API_TOKEN` — secret, the server's hosting account.
- `DO_APP_API_TOKEN` — secret, only when the application's hosting account
  differs.
- `SERVER_SILENCE_MINUTES` — default 5.
- The alert thresholds of § 5.4.

Each new setting gets its row in
`tests/fixtures/setup_payload_before_integrations.json`.

**4.5 Enrollment.** A CRM administrator presses **Add a server** on the
page, picks the droplet from the hosting account's list, and receives a
one-time code that lasts 30 minutes. They run the install script on the
server with that code. The agent trades the code for its permanent server
token on its first report; the application stores only the token's hash.
**Remove a server** revokes the token at once; the agent's next report is
refused and it stops.

## 5. What the page does

### 5.1 Readings

From the agent, every minute:

- Processor, memory, swap, disk used per filesystem, load.
- Each CRM container: running or not, restarts, how long up.
- The CRM's scheduled jobs: when they last ran, how many are waiting.
- The certificate: days left, and whether the renewal job last succeeded.
- The CRM image tag in use (pinned per `DEPLOYMENT.md`), shown as the CRM
  version with any newer release beside it (phase 7, SA14).
- Operating system updates waiting, security ones counted separately, and
  whether a reboot is needed.
- The latest database dump: age and size.
- Upload folder ownership (the restore trap in
  [[sandbox-reset-upload-ownership]]).
- Failed SSH sign-ins in the last hour.
- The newest 50 error lines from the CRM, the web server and PHP, sent
  only when they change.

From the DigitalOcean API, every 5 minutes: backups and their age,
snapshots, firewall rules, the droplet's size, bandwidth, and spend so far
this month; for the application, the active deployment and its commit.

### 5.2 Screens

**Replaced by phase 6** (12-03-26): a grid of servers and a page per server. What follows is the first layout, kept as the record.

One page, three tabs, wide and dense (no width cap):

- **Health** — one card per server and one for the application, each
  green / amber / red with the reason in words. Under each server card,
  24-hour and 30-day trend lines (shared `charts.js`).
- **Actions** — the action menu as buttons per server, and below it every
  past action in the shared grid: who, what, when, the snapshot taken,
  result, output on click.
- **Logs and security** — the error lines, failed sign-ins, firewall
  rules, open ports, CRM administrator accounts.

### 5.3 The action menu

Every action: needs a CRM administrator (SA5), asks for the server's name
typed to confirm, takes a snapshot first where marked, and is refused by
the agent if `actions.conf` leaves it out (SA8).

| Action | Snapshot first | What it does |
|---|---|---|
| Take a snapshot | — | A DigitalOcean snapshot, from the application |
| Restart one container | no | Restarts the chosen CRM container |
| Clear cache and rebuild | yes | The CRM's clear-cache and rebuild commands |
| Apply a CRM patch | yes | A later patch or minor version (SA15): the cache guard, EspoCRM's start-up and app-check read, nginx restarted (phase 8) |
| Apply operating system updates | yes | Security updates only, or all, as chosen |
| Reboot | yes | Reboots the server; the silence alarm is held for 10 minutes |
| Clean up disk space | yes | Removes unused container images and old logs |
| Renew the certificate | no | Renews without a terminal, then reloads the web server |
| Fix upload folder ownership | no | Sets the upload folder to the web user (33) |

A snapshot of a running droplet is believed to need no shutdown —
**inferred, not checked**; phase 0 verifies it.

### 5.4 Alerts

Sent through `core/monitoring.send_alert`, with the cool-down that module
already uses, so one problem sends one message, not one a minute:

- Silence: no report for `SERVER_SILENCE_MINUTES`.
- Disk above 85%.
- A CRM container not running for 2 minutes.
- Scheduled jobs not run for 15 minutes.
- Certificate under 14 days.
- Newest backup older than 2 days; newest database dump older than 2 days.
- Security updates waiting for more than 7 days.
- An action failed.

## 6. Security

- The agent's token lets it do one thing: send its own reports and fetch
  its own server's waiting actions. It cannot read any other data.
- The application can make the agent run only named actions on the menu,
  with checked parameters. There is no way to send a command.
- SA8 lets the server's owner remove any action locally.
- The DigitalOcean tokens are secrets in `/setup`: editable, never
  readable, stored encrypted. A custom-scoped token (droplet read, snapshot
  create, billing read, App Platform read) is preferred over a full one —
  whether DigitalOcean offers those exact scopes is **believed, not
  checked**; phase 0 verifies it.
- Every action is in `server_action` and `CActionLog`, with the person who
  pressed it.

## 7. Phases and stopping points

Work pauses at each stop for Doug's go-ahead; between stops it proceeds
without asking. Everything is built dark behind `SERVER_ADMIN`. **The
switch is turned on outside the Association only after stop 4**, so the
chapters receive readings and actions together (SA4).

- **Phase 0 — check the facts, read only.** On the Association's server
  and crm-test: the container names, where the database dumps are written,
  whether a live snapshot needs a shutdown, the token scopes DigitalOcean
  offers, the Python version on each server. Result written into § 9 of
  this plan. **Stop 0.**
- **Phase 1 — the agent and its readings.** `server_agent/`, enrollment,
  the report endpoint, migration 0056, the silence alarm, the roll-up job,
  and the nightly database copy (SA11). Built as v0.367.0 with a first,
  plain version of the page: the server cards with their state in words,
  Add a server, a new code, Remove. The DigitalOcean droplet picker in
  § 4.5 needs the API token, so it comes in phase 2; until then a server is
  added by name only. Found at stop 1: the agent writes its first database
  copy as soon as it starts (any time after 02:00), not only at the next
  02:00 — kept on purpose, so a new server has a copy from its first hour.
  Installed on the Association's server. **Stop 1: Doug sees the
  Association's server reporting, then stops the agent and receives the
  silence alarm.**
- **Phase 2 — the page and the alerts.** The three tabs, the DigitalOcean
  API polling, the alerts of § 5.4. Built as v0.368.0 with two of the three
  tabs, Health and Logs and security: the Actions tab arrives with the
  action menu in phase 3, so no tab stands empty. Bandwidth is not read —
  it needs DigitalOcean's monitoring API and adds nothing the agent's
  figures miss. A server links itself to its droplet by the public address
  its agent reports (agent 1.1.0); the hand picker stays for the rest. **Stop 2: Doug reviews the page on the
  Association as a non-administrator member of the System Management Team
  and as an administrator.**
- **Phase 3 — the actions.** The action menu, snapshot-first, the
  administrator check, `actions.conf`, the action log. Built as v0.369.0.
  An action's steps: the agent's database copy, the worker's snapshot (the
  snapshot token, SA12), then the agent's run; one action at a time per
  server; the Apply a CRM patch action takes only a later patch of the same
  version, the scripted path's major-upgrade guard. The agent runs actions
  on a background thread so its reports, and so the silence alarm, keep
  working during a long update. **Stop 3: every
  action on the menu run once on the Association's server, Doug pressing
  the first of each.**
- **Phase 4 — documentation and roll-out.** A staff guide, an addition to
  `SYSTEM-ADMIN-TROUBLESHOOTING.md`, a step in the chapter deployment
  guide, and the install on crm-test, Cleveland production and Boston.
  **Cleveland production enrolled 12-02-26** (Doug, runbook
  `prompts/server-admin-stop4-cleveland-runbook.html` 1.1, "all steps
  worked"): both tokens set, Server Administration on, the agent on
  `cbm-espocrm-prod`, linked to its droplet, one Take a snapshot Done. **Boston enrolled
  12-03-26** (Doug: "Boston is done. It went well!"; Boston on v0.373.1).
  Documentation written 12-02-26: `server-administration.md` (revision
  1.0) and `SYSTEM-ADMIN-TROUBLESHOOTING.md` revision 1.1. The deployment
  guide's step waits for Doug's ruling, since its steps are numbered by
  ruling.
  **Stop 4: Doug approves switching it on for each.**
- **Phase 5 — setup and training inside the application** (Doug, 12-02-26:
  "Plan and build while I am away", after the question whether the page
  should teach its own setup). Built while Doug is away, committed and not
  pushed; one stop at the end.
  - **5a. DigitalOcean on the Integrations tab.** An eleventh integration,
    `digitalocean`: its in-use setting, the three tokens on its sub-tab, a
    test (`integrations/checks/digitalocean.py`) that reads each permission
    the read-only token needs and names a missing one, checks the snapshot
    token is accepted and may take snapshots, and finds this application's
    own App Platform app. Its switch is the read-only token being set, so
    the nightly test covers only a deployment that has one. The set-up
    wizard's screens go in a new step of the chapter deployment guide,
    **proposed as step 12.6, "Watch the CRM server from the applications"**,
    appended to stage 12 (backups and monitoring) so no step is renumbered —
    the number and the step are Doug's to rule on at stop 5.
  - **5b. The page sets itself up.** Server Administration shows a *Set up*
    panel while anything is missing — no read-only token, no snapshot
    token, no server, a server not connected — naming the next step and
    linking to the DigitalOcean sub-tab or the Add a server box.
  - **5c. A training course**, `training/server-administration-course/`,
    behind the page's Training button: reading a card and its reasons, the
    trends and the security tab, what each action does and when it is the
    fix, the safety copy, switching an action off on the server. The
    exercises read the training system's page and never run an action:
    a trainee signs in as a non-administrator, so the page answers every
    action in words — which is itself a lesson.
  - **Stop 5**: Doug reviews 5a to 5c on the Association, and rules on
    step 12.6.
  - **Stop 5, sections 1 and 2 passed 12-02-26 23:37** (Doug: "I did all stage 5
    steps and they now work"): the DigitalOcean test (all eight checks —
    the snapshot-token check's 404 reading confirmed), the set-up screens,
    no Set up panel where nothing is missing, the Training button and the
    course list. Found on the way and fixed: billing optional for a
    Member's token (v0.372.1); an unreadable DigitalOcean is a reason, the
    spend wording, the button's place (v0.372.2); an old DigitalOcean read
    never shown as current (v0.373.1). **Not yet done:** the course itself
    (section 3; Doug, other work first). **Step 12.6 ruled 12-03-26** (Doug,
    option A): it stays the last step of stage 12; Boston followed it and
    nothing differed, so it is marked done for real (stage 12 version 0.8).
  - **Session closed 12-03-26 22:54.** Everything is pushed and live (v0.373.1 also on
    Boston and Lakeside). What is owed is `OPEN-ITEMS.md` #96; Boston's
    install has its own kickoff prompt, `prompts/boston-install-kickoff.md`.
  - Built 12-02-26 as v0.371.0, committed and not pushed. Owed before the
    course can run: a *System Management* entry in Training sign-ins on
    the Association — a training login in the System Management Team that
    is not a CRM administrator. To be checked at stop 5: that DigitalOcean
    answers 404, not 403, when a token WITH the snapshot permissions asks
    for a snapshot of a droplet it does not own (the snapshot-token check
    reads 404 as "can take snapshots").
- **Phase 6 — the server list and the server page** (Doug, 12-03-26: "I do not like the UI design with the cards for each server"). Approved by Doug 12-03-26 23:38. Doug's decisions: networking charts built now, the agent to 1.3.0 and reinstalled on each server (A); the new layout replaces the cards outright, no switch (A), rollback a revert.
  - **Stop 6.1 passed 12-04-26** (Doug: "approved"), after three changes he asked for: Run an action ▾ on the right; no descriptions in any drop-down list (each action's window says what it does); every action in a pop-up window, never drawn above the grid (Add Server and its install command, Make a new code, Link to a droplet, Remove, the nine server actions); the list's buttons on the right. A click on a row chooses it; its name or a double-click opens it (kept, as Workspace Directories do). Built as v0.382.0.
  - **6a. The list page.** The Set up panel and the hosting strip stay; under them a grid of every server in the shared grid (`frontend/shared/grid.js`: resizable columns, alternating rows, multi-column sorting). Columns: Server, Status (Normal, Needs attention, Problem, Not connected), First reason, Last report, Disk, Certificate days left, Database copy, Agent version, Droplet. A row click opens the server's page; three buttons above the grid: **Add Server** (the name box and the install command, as today), **View Server** (the selected row; with none selected it says so) and **Other Actions ▾** (Make a new code, Link to a droplet, Remove this server, each refused in words for someone who is not a CRM administrator, and acting on the selected row).
  - **6b. The server page.** Opened at `/servers/?server=<id>` so it can be bookmarked and Back returns to the list. A header with the server's name, its status and a Back to the list button; four tabs: **Details** (the card's reasons, figures, containers and DigitalOcean part, in labelled panels), **Performance**, **Actions**, **Logs and security** (today's content for this one server).
  - **6c. The Performance tab.** Four full-width charts from the shared `charts.js`: Processor % busy, Memory % used, Disk % full (each disk its own line), Network in and out (megabits per second, two lines). One choice above them, Last 24 hours or Last 30 days, sets every chart. A chart the agent does not feed says *Not collected by this agent (version N); reinstall it to collect this*.
  - **6d. The Actions tab.** The history as today, in the shared grid; the nine actions in one **Run an action ▾** button. The confirmation (typing the server's name), the snapshot first (SA10) and the refusal in words for a non-administrator (SA5) are unchanged.
  - **6e. Agent 1.3.0.** Network traffic per minute from `/proc/net/dev`, counting only the interface of the default route (`/proc/net/route`), so Docker's internal traffic is not counted twice; a counter that goes backwards (a reboot) gives no reading for that minute. The hourly roll-up gains the average and maximum in and out; the roll-up is JSON, so no migration. Standard library only, as before.
  - **6f. Documents.** `server-administration.md` (the staff guide), `servers/CLAUDE.md`, § 5.2 here, `CHANGELOG.md`, and the course rewritten for the new page (`training/server-administration-course/`, a significant revision: its steps change).
  - **Stop 6.1 — the look.** Doug reviews the list and the server page in a local preview fed with a copy of the Association's real page data (read once from its application, read only), before anything is committed. His changes are made, then the build is committed.
  - **v0.382.0 live 12-04-26** (the Association and Cleveland's production read v0.385.0 at 09:43; the Association offers agent 1.3.0, its server still runs 1.2.0). Stop 6.2's runbook: https://claude.ai/artifact/PLXAxYesKd5wjpFdtioLNX (`prompts/server-admin-stop6-2-runbook.html`).
  - **Stop 6.2 — live on the Association.** Doug pushes (the Association and Cleveland's production deploy). Doug checks the page there, then reinstalls the agent on the Association's server (a runbook); its network chart starts filling.
  - **Stop 6.2 passed 12-04-26** (read 18:54: the Association's server on agent 1.3.0, network on eth0, 37 network points in its 24-hour chart). Stop 6.3's runbook: https://claude.ai/artifact/Kbi7FmP4CH1qrEM5ZeJBRm (`prompts/server-admin-stop6-3-runbook.html`).
  - **Session closed 12-04-26 19:03.** All code is pushed and live; the closing documents were committed, not pushed. Owed: stop 6.3's report, Boston's reinstall after a release, stop 6.4 (`OPEN-ITEMS.md` #96 item 9).
  - **Stop 6.3 — the other servers.** The agent reinstalled on Cleveland's production server (`cbm-espocrm-prod`). Boston's server only after a release carries agent 1.3.0 to Boston's application, since the install command is served by the chapter's own application; until then Boston's page says *Not collected by this agent*.
  - **Stop 6.4 — the course.** Doug takes the rewritten course on the Association as Doug Bower; then stop 5 closes with it.
- **Phase 7 — the CRM version and newer releases** (Doug, 12-05-26: "Can the server administrator's details page show the current version of the CRM software and if there are any updates available?"; SA14). Approved by Doug 12-05-26. **Stop 7.1 passed 12-05-26** (Doug: "approved as is"), reviewed in a local preview fed with the two servers' readings as read from their pages; built as v0.397.0.
  - **7a. The version on the Details page.** "The CRM" panel gains a row *CRM version*, read from the image tag the agent already reports for the `espocrm` container (`10.0.12-fpm` reads as 10.0.12). The Containers table gains an Image column, so the web server's and the database's versions show too — and that the database is `mariadb:latest`, not pinned (§ 9). No agent change.
  - **7b. Newer releases.** The web process reads the list of EspoCRM releases from Docker Hub (`hub.docker.com/v2/repositories/espocrm/espocrm/tags`, no sign-in) at most once every 6 hours, kept in memory, never on the worker and never by the agent. Each server is compared with its own version, in three kinds, each named in the row *Newer release*: **a patch** (same version, a later last number: 9.3.10 → 9.3.11), which the *Apply a CRM patch* action can install; **a new minor version** (10.0 → 10.1) and **a new major version** (9 → 10), each "upgrade by hand, not by the button", because the agent's guard refuses both. Only exact releases count (`10.0.12-fpm`); moving tags such as `10-fpm` are ignored. Up to date reads "Up to date (checked 00:48)". A failed read reads "Could not check for newer releases (time)", never a stale answer shown as current.
  - **7c. The patch action fills itself in.** The *Apply a CRM patch* pop-up offers the newest patch of the server's own version, already typed in the release box and still editable; with no patch waiting, the box stays empty and says so.
  - **7d. Not done, by SA14:** no amber, no reason on the list, no email.
  - **7e. Documents.** `server-administration.md`, `servers/CLAUDE.md`, § 5.1 here, `CHANGELOG.md`; the course gains one sentence where it shows the Details tab.
  - **Stop 7.1 — the look.** Doug reviews the Details tab and the patch pop-up in a local preview fed with a copy of the Association's real page data, before anything is committed.
  - **Stop 7.2 passed 12-05-26** (Doug: "both match"): v0.397.0 live on the Association and Cleveland's production; the Association reads 10.0.12 with 10.1.5 as a new minor version, Cleveland 9.3.10 with patch 9.3.11 and 10.1.5 as a new major version; neither server's status changed. **Phase 7 is closed.**
  - **Stop 7.2 — live on the Association.** Doug pushes; Doug opens the Association's server and Cleveland's production server and reads both rows. On 12-05-26 Docker Hub showed 9.3.11 (a patch for Cleveland's 9.3.10) and 10.1.5 (a new minor version for the Association's 10.0.12), so both kinds should show.
- **Phase 8 — fix *Apply a CRM patch*** (drafted 12-06-26 21:23 from `prompts/server-admin-patch-action-fix-prompt.md`; **approved by Doug 12-06-26 21:36, stop 8.1 passed**). On 12-06-26 three EspoCRM upgrades showed the action, as built in phase 3, reports a working patch as failed, may restart the database, and leaves the CRM answering 502. Until agent 1.4.0 is live on a server, a patch there goes through `scripts/upgrade_espocrm10.sh`.
  - **8a. The faults, as confirmed.**
    1. **A working patch reads Failed.** Confirmed in the code: `act_crm_patch` waits 15 minutes for the `espocrm` container's health to read `healthy` and fails otherwise. Cleveland's production compose file gives that container no health check, so its patch of 12-06-26 11:32 (9.3.10 → 9.3.11, verified on the Details tab) ended *Failed*.
    2. **The database may restart.** Confirmed in the code: `docker compose up -d espocrm espocrm-daemon espocrm-websocket` runs without `--no-deps`. That Docker Compose then recreates Cleveland's database, whose pin by digest differs from the `mariadb:latest` it was created from, is **inferred from Docker Compose's behaviour, not observed**. Not confirmed on purpose: the fix is the same either way, and the check would mean a run on Cleveland's production.
    3. **The CRM answers 502 afterwards.** Observed on the Association's server 12-06-26 20:55: nginx keeps the recreated CRM container's old network address until nginx restarts. Confirmed in the code: the action never touches `espocrm-nginx`.
    4. **EspoCRM 10's start-up is not read.** Confirmed in the code: nothing reads the container's log, so a migration failure (a container restarting in a loop) and the image running its install action on a live CRM (`prds/espocrm-10-upgrade-plan.md` § 10 finding 4) would both go unseen until the 15 minutes ran out, then read as "did not report healthy".
    5. **Standard input: not a fault for the agent as installed.** The systemd unit written by `server_agent/install.sh` sets no `StandardInput=`, and systemd's default is `null`, so the agent's standard input is already `/dev/null`; the 12-06-26 failure was a script streamed over SSH, which the agent never is. Closed anyway (`stdin=subprocess.DEVNULL` whenever no input is given, in `run()` and in the database copy), because an agent started by hand from a terminal would otherwise share it.
  - **8b. The new action, agent 1.4.0.** In order, each step in the action's output:
    1. The guards as today: the release must be later than the server's own and within what 8d allows; the compose folder and the three PHP services must exist.
    2. The new image pulled while the CRM still runs.
    3. The compose file saved (`docker-compose.yml.pre-agent-<time>`), its EspoCRM image lines rewritten, and `docker compose config -q` must accept it, or the saved file is put back and the action is refused.
    4. The cache step, as ruled in 8e.
    5. `docker compose up -d --no-deps espocrm` (fault 2).
    6. The container's log read every 5 seconds for up to 15 minutes, from the moment of the start (fault 4): *ready to handle connections* means ready; *Migration failed* ends the action **Failed** with "EspoCRM could not move the database to <release>: customizations may be incompatible. The way back is the snapshot taken before this action."; *Running "install" action* ends it **Failed** with "EspoCRM ran its install action instead of its upgrade: restore the snapshot taken before this action." The health check is no longer waited for (fault 1); where a server has one, its state is reported, never required.
    7. `docker compose up -d --no-deps --force-recreate espocrm-websocket espocrm-daemon`.
    8. `docker restart espocrm-nginx` (fault 3).
    9. The readiness check, as ruled in 8c.
    10. `bin/command config:get version` must read the new release, or the action is Failed.
  - **8c. Readiness — SA16** (Doug, 12-06-26, option C). The start-up log decides ready or failed (8b step 6); then EspoCRM's own `bin/command app-check` runs: any failing line other than *Cron is enabled* ends the action Failed, naming the line; the cron line is shown and never decides; then the version must read back (step 10). `app-check`'s exact wording on EspoCRM 10.1.5 is read from the image itself (a throwaway container on Doug's desktop computer, no server touched) before the build.
  - **8d. Minor versions — SA15** (Doug, 12-06-26, option A). The agent and the application accept a later minor version of the same major (10.1 → 10.2) as well as a later patch; a new major version stays refused. The Details tab's minor-version row no longer says "upgrade by hand"; the pop-up fills in the newest patch, else the newest minor version, and names which kind it offers. Application side: the guard in `servers/actions.py`, the rows in `servers/frontend/app.js`, the pop-up's fill-in, `server-administration.md` § 5, 7b's wording for minor versions.
  - **8e. The cache step — SA17** (Doug, 12-06-26, option A). Step 4 of 8b, on every patch and minor version: the three PHP containers stopped, `persistent/data/cache` emptied, and a one-off `docker compose run --rm --no-deps -T --entrypoint bin/command espocrm config:get isInstalled` (standard input closed, cut off at 3 minutes) must print `true`; otherwise the saved compose file is put back, the CRM started on its old release, and the action ends Failed in words.
  - **8f. Tests** (`tests/test_servers.py`, the fakes in `tests/servers_fakes.py`): a server without a health check finishes; a server with one finishes the same way; the database never appears in any `compose up`; nginx is restarted after the CRM is ready and never before; a migration failure and an install action each end Failed in the words above; a version that reads back wrong ends Failed; the compose file is restored when it does not parse; every command the agent runs has its standard input closed. The existing guard tests kept.
  - **8g. Documents.** `CHANGELOG.md`, the version bump, `AGENT_VERSION` 1.4.0 (the page shows older agents in amber), `server-administration.md` § 5 kept true, `servers/CLAUDE.md`, § 5.3 here (the action no longer runs `patch_php2shell.sh`'s steps), `OPEN-ITEMS.md` #103 (a).
  - **Stop 8.1 — the plan.** This phase approved by Doug, its three decisions ruled; the project `CLAUDE.md` line changed to send patches through `scripts/upgrade_espocrm10.sh` until the fix is live.
  - **Built 12-06-26 as v0.400.0** (agent 1.4.0), committed locally; `app-check`'s four lines (*Migration not needed*, *Database*, *Not in maintenance mode*, *Cron is enabled*, each `: OK` or `: FAIL`) and the start-up's words read from the EspoCRM 10.1.5 image's own `AppCheck.php` and `docker-entrypoint.sh` on Doug's desktop computer. The entrypoint also prints *Migration failed: database is not ready*, caught by the same words.
  - **Stop 8.2 — the build.** Agent 1.4.0, the application side if decision 1 needs one, 8f's tests, 8g's documents; committed locally. Doug reviews and pushes.
  - **Stop 8.3 — the live check on the Association's server.** The agent reinstalled there from the Association's application. **No later EspoCRM release than 10.1.5 exists** (Docker Hub read 12-06-26 21:22: 10.1.3, 10.1.4, 10.1.5 the newest), and every server runs 10.1.5, so a real patch cannot be run yet. How to prove the action without one is put to Doug at this stop (for example a throwaway server built from the snapshot `pre-espocrm-10.1.5-20261207`, set back to 10.1.4, then patched to 10.1.5 by the button).
  - **Stop 8.3's method** (Doug, 12-06-26 22:3x: the throwaway server): droplet `bma-patch-test` (627132100, 45.55.70.156) in the Association's team, from `pre-espocrm-10.1.5-20261207` — which holds the CRM on **10.0.12**, so the button proves a minor version (10.0.12 → 10.1.4) and then a patch (10.1.4 → 10.1.5), and nothing needs setting back. Built by `scripts/patch-test/create_copy.sh` (firewall: SSH in from Doug's desktop computer only; out only HTTPS and DNS); `first-boot.yaml` drops every container's outbound traffic and the host's mail ports, and keeps the copied agent off (it carries the Association's token: `systemctl mask` cannot replace its unit file, so it is disabled; its state file showed no report after boot). Enrolled as the new server *BMA patch test* with agent 1.4.0. Runbook: https://claude.ai/artifact/YWRH6Fmv8zeqCeGFBnCeD2 (`prompts/server-admin-stop8-3-runbook.html`). Removed afterwards by `scripts/patch-test/delete_copy.sh` (the droplet, its firewall, the `sa-bma-patch-test` snapshots), and the server removed from the page.
  - **Stop 8.3, first run (12-06-26):** section 2 passed — 10.0.12 → 10.1.4 by the button, migrated, `app-check` all OK, nginx restarted, the database never restarted (started 03:32:59 UTC throughout). Section 3 ended Failed, correctly: the copy's 10.1.5 image had a 0-byte `bin/command` (inferred: written minutes before the snapshot and not yet on disk), the cache guard's check answered *exec format error*, and the action put 10.1.4 back and started it. Its words wrongly blamed an install action: fixed as agent 1.4.1 (v0.401.1). The damaged image was removed from the copy (Doug's go) and section 3 is run again.
  - **Stop 8.3 passed 12-07-26 00:00** (Doug: "Everything worked"): section 3 run again, 10.1.4 → 10.1.5 by the button, Finished. Read on the copy: all three PHP containers on 10.1.5, the CRM reports 10.1.5, nginx answers (401 for an unsigned API call, not 502), the database still started 03:32:59 UTC with no restart through all three actions. Owed: the copy deleted (`scripts/patch-test/delete_copy.sh --apply`) and *BMA patch test* removed from the page.
  - **Stop 8.4, 12-07-26:** the copy, its firewall and its three snapshots deleted 00:02 (Doug's go); pushed through v0.401.1; agent 1.4.1 reinstalled on Cleveland's production (`cbm-espocrm-prod`, from 1.3.0) and the Association's server 00:07, every CRM container untouched; the `CLAUDE.md` line restored for both. Owed: Boston's server after a release; *BMA patch test* removed from the Association's page (Doug).
  - **Session closed 12-07-26 01:57.** Phase 8 is closed but for Boston's reinstall (stop 8.4), which waits for the 12-13 release train: `prompts/server-admin-boston-agent-prompt.md`. Found the same night and fixed: `scripts/harden_crm_server.sh` read EspoCRM 9.3's config path and could read its own streamed text; Boston and the Association hardened (`OPEN-ITEMS.md` #103 (e)).
  - **Stop 8.4 finished 12-13-26 17:41** (Doug's go): Boston's server reinstalled from Boston's application (v0.461.0), agent 1.2.0 → 1.4.1, active, every CRM container untouched. `OPEN-ITEMS.md` #103 (a) closed; `CLAUDE.md` names every server on *Apply a CRM patch*. **Phase 8 is closed.**
  - **Stop 8.4 — the other servers.** The agent reinstalled on Cleveland's production and Boston's servers (Boston's only once a release carries 1.4.0 to Boston's application); `OPEN-ITEMS.md` #103 (a) closed; the `CLAUDE.md` line restored to *Apply a CRM patch*.
- **Later addition — the copy off the server** (SA11). The nightly copy is
  also sent to storage outside the server. Where to, is decided then.

## 8. Prerequisites

- A DigitalOcean token per hosting account, made by someone who holds that
  account (Boston's owner for Boston).
- A database dump job on every server — provided by the agent itself
  (SA11), so this is no longer a prerequisite.
- Outbound HTTPS from each server to the application's address — expected
  to be open; phase 0 checks.

## 9. Phase 0 findings (12-02-26, read only)

**The Association's server** (`crm`, 104.131.180.52), probed over SSH with
read-only commands:

- Ubuntu 24.04.5, Python 3.12.3 — a standard-library-only agent runs on it
  with nothing installed.
- Containers: `espocrm`, `espocrm-daemon` (runs the CRM's scheduled jobs),
  `espocrm-websocket`, `espocrm-nginx`, `espocrm-db`. Compose folder
  `/var/www/espocrm`, data under `/var/www/espocrm/data/` (`espocrm`,
  `mariadb`, `nginx`, `letsencrypt`).
- Image tags: CRM pinned at `10.0.12-fpm`, web server at `nginx:1.31.9`,
  but **the database is `mariadb:latest`, not pinned** — a restart after a
  pull could upgrade it.
- Certificate at `data/nginx/ssl/live/…/fullchain.pem`, valid to 02-08-27.
  Renewed by a root cron job (`command.sh cert-renew`, 01:00 daily); its
  last log line reads `Done`, so renewal works here.
- **No database dump job exists.** No dump file newer than 14 days anywhere
  on the disk. § 8's prerequisite is not met.
- 32 updates waiting, 9 of them security; **a reboot is required**; up 22
  days. Automatic security updates are on.
- DigitalOcean's monitoring agent (`do-agent`) is running, so server
  figures are readable from the API with `monitoring:read`.
- Firewall (ufw) allows 22, 80 and 443 only, but **port 8080, the CRM's
  websocket, is published by Docker, which bypasses ufw** — it is
  reachable from the internet.
- 965 failed SSH sign-ins in 24 hours; no fail2ban.
- Outbound HTTPS to the application: `/healthz` answered 200 in 0.15 s.
  SA2 works here.

**crm-test** (104.131.45.208): its CRM answers on 443, but **SSH (port 22)
is closed from Doug's desktop computer** — the connection times out. Not
probed. Cause unknown (a firewall rule limiting SSH, or a changed
address).

**DigitalOcean's documentation** (read 12-02-26):

- **A live snapshot is possible but not safe for a database.** DigitalOcean:
  "many databases don't guarantee data consistency on disk unless the
  database service is stopped or the entire Droplet is powered off first",
  and it recommends powering off. A snapshot of the running CRM may hold a
  damaged database. SA4's snapshot-first safeguard needs a ruling (stop 0).
- Custom-scoped tokens exist. Scopes this plan needs: `droplet:read`,
  `monitoring:read`, `snapshot:read`, `image:read` (backups are images —
  inferred), `firewall:read`, `billing:read`, `app:read`. There is **no
  `snapshot:create` scope**; taking a snapshot is a droplet action, most
  likely `droplet:update` — inferred, not checked, to be tried in phase 1.
- How long a snapshot takes is not documented.

## 10. Risks

- **An action with a bug can take a CRM down** (the cost of SA4). Held by
  snapshot-first, the Association-first check at stop 3, and SA8.
- **A compromised application can run any action on the menu.** Accepted
  under SA1; held by the menu's limits and SA8.
- **The agent is one more program to keep current on every server.** Its
  version is in every report, and the page shows a server running an old
  one in amber.
- **A deployment cannot watch the server it depends on if the application
  itself is down.** The silence alarm then cannot be sent either. An
  outside check of `/healthz` is outside this plan.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.42 | 12-13-26 17:45 | Claude (Claude Code) | Stop 8.4 finished: Boston on agent 1.4.1; phase 8 closed. |
| 0.41 | 12-07-26 01:57 | Claude (Claude Code) | Session closed; Boston's reinstall prompt. |
| 0.40 | 12-07-26 00:07 | Claude (Claude Code) | Stop 8.4: production and the Association on agent 1.4.1; Boston owed. |
| 0.39 | 12-07-26 00:00 | Claude (Claude Code) | Stop 8.3 passed. |
| 0.38 | 12-06-26 23:55 | Claude (Claude Code) | Stop 8.3's first run: section 2 passed, section 3 failed on a damaged image; agent 1.4.1. |
| 0.37 | 12-06-26 22:57 | Claude (Claude Code) | Stop 8.3's method: the throwaway copy, enrolled; its runbook. |
| 0.36 | 12-06-26 21:47 | Claude (Claude Code) | Phase 8 built as v0.400.0 (agent 1.4.0); § 5.3's row; stop 8.2 reached. |
| 0.35 | 12-06-26 21:36 | Claude (Claude Code) | Phase 8 approved; stop 8.1 passed. |
| 0.34 | 12-06-26 21:34 | Claude (Claude Code) | SA17: the cache guard before every patch (Doug, option A); 8e settled; phase 8's decisions all ruled. |
| 0.33 | 12-06-26 21:29 | Claude (Claude Code) | SA16: when a patch is done (Doug, option C); 8c settled. |
| 0.32 | 12-06-26 21:25 | Claude (Claude Code) | SA15: the patch action takes minor versions (Doug, option A); 8d settled. |
| 0.31 | 12-06-26 21:23 | Claude (Claude Code) | Phase 8 drafted: fix *Apply a CRM patch* (the 12-06-26 upgrades); three decisions open; awaiting approval. |
| 0.30 | 12-05-26 01:29 | Claude (Claude Code) | Stop 7.2 passed; phase 7 closed. |
| 0.29 | 12-05-26 01:07 | Claude (Claude Code) | Phase 7 approved; stop 7.1 passed; built as v0.397.0. |
| 0.28 | 12-05-26 00:48 | Claude (Claude Code) | SA14: a newer CRM release shown on the page only (Doug). Phase 7 drafted: the CRM version and newer releases; awaiting approval. |
| 0.27 | 12-04-26 19:03 | Claude (Claude Code) | Session closed; what is owed. |
| 0.26 | 12-04-26 18:55 | Claude (Claude Code) | Stop 6.2 passed; stop 6.3's runbook. |
| 0.25 | 12-04-26 09:44 | Claude (Claude Code) | v0.382.0 live; stop 6.2's runbook. |
| 0.24 | 12-04-26 00:59 | Claude (Claude Code) | Stop 6.1 passed; Doug's three changes; built as v0.382.0. |
| 0.23 | 12-03-26 23:35 | Claude (Claude Code) | Phase 6 drafted: the server list and the server page, networking charts and agent 1.3.0 (Doug's decisions A and A); awaiting approval. |
| 0.22 | 12-03-26 23:09 | Claude (Claude Code) | Step 12.6 ruled: stays at the end of stage 12. |
| 0.21 | 12-03-26 22:57 | Claude (Claude Code) | Boston enrolled; phase 4's roll-out to Cleveland and Boston done. |
| 0.20 | 12-03-26 22:54 | Claude (Claude Code) | Session closed; what is owed points to #96. |
| 0.19 | 12-02-26 23:37 | Claude (Claude Code) | Stop 5 sections 1 and 2 passed; the course and the 12.6 ruling still owed. |
| 0.18 | 12-02-26 22:48 | Claude (Claude Code) | Cleveland production enrolled (stop 4, first part). |
| 0.17 | 12-02-26 18:52 | Claude (Claude Code) | Phase 5 built (v0.371.0); what is owed before stop 5. |
| 0.16 | 12-02-26 18:46 | Claude (Claude Code) | Phase 5 planned: setup on the Integrations tab, the page's Set up panel, a training course (Doug: plan and build). |
| 0.15 | 12-02-26 18:30 | Claude (Claude Code) | SA13: Cleveland production, then Boston (Doug, option A). |
| 0.14 | 12-02-26 18:26 | Claude (Claude Code) | Phase 4: the staff guide and the troubleshooting guide written. |
| 0.13 | 12-02-26 18:24 | Claude (Claude Code) | Stop 3 passed (Doug); the two faults found on the way. |
| 0.12 | 12-02-26 16:50 | Claude (Claude Code) | SA12: the snapshot token also needs image:create (stop 3, the first snapshot refused with 403; nothing run). |
| 0.11 | 12-02-26 14:44 | Claude (Claude Code) | Phase 3 built (v0.369.0). |
| 0.10 | 12-02-26 14:40 | Claude (Claude Code) | SA12: a separate snapshot token (Doug, option A). |
| 0.9 | 12-02-26 14:37 | Claude (Claude Code) | Stop 2 passed (Doug). |
| 0.8 | 12-02-26 14:05 | Claude (Claude Code) | Phase 2 built (v0.368.0): two tabs now, Actions with phase 3; no bandwidth; automatic droplet linking. |
| 0.7 | 12-02-26 13:57 | Claude (Claude Code) | Stop 1 passed (Doug); the first-copy-at-start behaviour recorded. |
| 0.6 | 12-02-26 12:44 | Claude (Claude Code) | Phase 1 built (v0.367.0); the report address corrected to `/servers/api/agent/report`; the droplet picker moves to phase 2. |
| 0.5 | 12-02-26 12:24 | Claude (Claude Code) | SA11: nightly database copy kept on the server, built in phase 1; sending it off the server is a later addition (Doug). |
| 0.4 | 12-02-26 12:23 | Claude (Claude Code) | SA10: database dump, then a running snapshot, before every data-changing action (Doug). |
| 0.3 | 12-02-26 12:21 | Claude (Claude Code) | § 9 phase 0 findings: the Association's server, crm-test unreachable over SSH, DigitalOcean's snapshot and token documentation. |
| 0.2 | 12-02-26 12:18 | Claude (Claude Code) | Approved as written by Doug; status updated. |
| 0.1 | 12-02-26 12:16 | Claude (Claude Code) | First draft: Doug's rulings SA1 to SA5, the session's proposals SA6 to SA9, architecture, screens, action menu, alerts, security, phases 0 to 4 with stops, prerequisites, risks. |
