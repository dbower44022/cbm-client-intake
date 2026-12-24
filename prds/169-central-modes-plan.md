# 169 · Central services on the Association: reports to Production or Testing

Last Updated: 12-23-26 19:20 · Revision 1.0 — finished; see change log at the end.

## The problem, in Doug's words

- "I submitted a couple of defects from the cleveland chapter, but do not see them on the central services app when I logged in to the Association."
- "I think we need the association to report defects since it is our test platform. [...] losing the ability to log defects during testing seems like a major disadvantage."
- "we put a very visual indicator that only shows on the association system, that indicates that the central services is connected to PRODUCTION, so that we do not flood the central server with test data."

Two central systems exist. Production (https://central.businessmentorsassociation.org) receives Cleveland, Boston and Finger Lakes. The test copy is part of the Association's application (https://apps.businessmentorsassociation.org/central/) and receives only the Association. Real defects found while testing sit in a list apart from the chapters'.

## Facts

Verified 12-23-26 by reading the code or the live logs, unless marked.

1. Reports work across versions: production (v0.461.0) received three reports from Cleveland on 12-22-26; Cleveland ran v0.517.1 on 12-23-26.
2. An older central system accepts a report and drops the context fields it does not know (`central/reports.clean_context` at v0.461.0). Features it lacks stay hidden (`central.contract.offers`).
3. A chapter holds one connection: one row in `central_link`, one web address. A changed address sends nothing until a new enrollment code is entered (`reporting/service.py`).
4. Reports, *My reports*, the Central services screens, release notes and shared courses all use that one connection.
5. Release notes need API 1.6 and shared courses 1.5. Production serves 1.4. Moving the whole connection today would take release notes away from the Association's Help.
6. A waiting report (`reporting_report`) does not record which central system it is for.
7. The nightly reset keeps `central_link`, `reporting_report` and the test copy's reports, people and roles (`core/sandbox_reset.KEEP_TABLES`).
8. Each central system holds its own roles, keyed by chapter and internal user id.
9. Inferred, not checked: an Association account newer than the nightly baseline is gone the next morning, so a production role given to it is lost.
10. Production runs the `release` branch, v0.461.0 today. It next moves with the chapter release of 01-04-27 (stated by the coordinator).

## Options considered

- **Two separate lists, as today.** Benefit: nothing to build. Weakness: a real defect found in testing is easily missed.
- **Point the Association at production, with crm-test as the practice chapter.** Benefit: one list. Weakness: release notes break until production is updated, and crm-test must be kept running.
- **A mode for the whole application.** Benefit: simpler. Weakness: one person leaving it in Testing Mode hides everyone's real defects.
- **A mode per person** (approved first, then replaced). Benefit: one tester cannot redirect another. Weakness: a mode to notice, switch and reset, and no good starting value for a training sign-in.
- **Two check boxes on the form, one or both.** Benefit: covers a report wanted in both places. Weakness: two copies, with two references and two conversations, each to be closed.
- **One required choice on the form, nothing chosen at first (chosen).** Benefit: decided for each report where it is sent, with nothing to switch or reset. Weakness: one extra click on every report.

## Rulings (Doug, 12-23-26)

- **CM1.** Withdrawn, replaced by CM7. It gave each person a mode. Doug: "I like A".
- **CM2.** Withdrawn, replaced by CM7. It returned the mode to Production at each login. Doug: "the system should default back to production mode on each login".
- **CM3.** A very visible indicator, shown only on the Association's system, warns that a report goes to production, "so that we do not flood the central server with test data".
- **CM4.** The send button names the destination, and the form has a band and border. Doug: "yes". The third signal approved with it, a label in the header, is withdrawn by CM7.
- **CM5.** The band is an exception to the interface rules, for this one use: red without a problem (UI-6) and a filled shape that is not a button (UI-20). Doug: "yes".
- **CM6.** No confirmation pop-up before sending. Approved with CM4.
- **CM7.** Each report asks for its destination, Production or Testing: one choice, required, with nothing chosen at first. There is no mode. The menu has an entry for each central system, and *My reports* shows both. It began with Doug's "How about changing the UI to include two check boxes"; offered one choice or both, he answered "a", one choice. It applies to every sign-in, training sign-ins included.

## The design

**Two connections.** The present connection stays as it is and is Testing. A second connection, to production, is added beside it with its own address, enrollment code and token. It carries only reports, *My reports* and the way in to the Central services screens. Release notes and shared courses always use the first connection.

**The Association keeps its central role.** The test copy goes on receiving Testing reports and holding its courses (topic 145) and release notes (topic 132). Their testing is unaffected.

**Only on the Association.** The feature is behind a new switch, `CENTRAL_MODES`, off by default. It takes effect only when the production connection is enrolled and the application is itself a central system (`CENTRAL_SERVICES`). A chapter never shows any of it.

**The choice, at the top of the form.** "Where should this report go?", marked Required, with two round buttons and nothing chosen:
- **PRODUCTION**: "A real defect or idea. Goes to the support list for all chapters."
- **TESTING**: "Practice only. No one will act on it."

| After choosing | Production | Testing |
|---|---|---|
| Band and border on the form | Solid red: "PRODUCTION: this goes to the real support list for all chapters." | Amber and black stripes: "TESTING: this is practice. No one will act on it." |
| Send button | **Send to PRODUCTION** | **Send to the test system** |

- Before a choice there is no band and the button reads **Send report**. Pressing it says to choose Production or Testing first (UI-8).
- The choice can be changed until the report is sent. Typing and the screenshot are kept.
- A draft brought back does not bring back the choice; it is made again.
- The words and the stripes differ as well as the colour (UI-34).

**The destination is stored with the report.** The server refuses a report that names none while the feature is on. If production cannot be reached, the report waits for production and is never sent to the test copy instead.

**Reading reports.**
- The menu has **Central services (Production)** and **Central services (Testing)** in place of the one entry.
- *My reports* lists the person's reports from both, with a column and a filter, *Sent to*. If one system cannot answer, the other's still show, with a sentence saying which is missing.
- *Across the network*, following a report and the form's "Already reported?" suggestions use production only, so nobody is matched to a practice report.
- Report Reminders on the home page come from both.
- The test copy's own Central services page always carries the striped band. The production system's page is not changed.

**Keeping practice away from production's readers.** A Testing report goes only to the test copy's database. Practice sent to production by mistake is marked as coming from the Association, and the support team can close it.

**The nightly reset** has nothing to reset, because no mode is kept. It keeps both connections and every report (fact 7). Practice reports therefore pile up on the test copy.

**Build order.** Nothing here needs production's next version: reports, *My reports*, following and the sign-in are all served at API 1.4. The work can go live before or after 01-04-27.

## Left out

- Moving existing reports, or a report sent to the wrong place, from one system to the other.
- Clearing practice reports from the test copy. Worth considering once the real defects already there are dealt with.
- Any change to the production central system's code.
- A choice of system for release notes or shared courses.

## Tasks for the coordinator

### 1. two-connections

- **Name** — two-connections (`feat/169-central-modes-connections`).
- **What it delivers** — An administrator can enroll the Association at production beside its present connection, and see both on the Feature readiness card. Nothing changes for members.
- **Touches** — `reporting/store.py` (a second row in `central_link`; a destination column on `reporting_report`, existing rows meaning the present connection) and one Alembic migration (revision id of 32 characters or fewer); `reporting/service.py`, `reporting/delivery.py`, `reporting/members.py` (each takes the connection to use); `worker.py`; `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` and the setup fixture; `setup/router.py`, `setup/readiness.py`, `setup/frontend/app.js`; `reporting/CLAUDE.md`; tests.
- **Depends on** — nothing.
- **Switch** — `CENTRAL_MODES`, off by default, read per request and per worker pass. Off: today's behaviour; a report already waiting for production keeps its destination and waits.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: each token goes only to its own address; a report is delivered only to its stored destination; one connection failing does not stop the other; release notes and courses use the first connection only; `scripts/rotate_encryption_key.py` re-locks both tokens; with the switch off, the existing central services tests pass unchanged. Live: a released build with the switch off leaves the Association's present connection enrolled.
- **Stop for Doug** — no stop.

### 2. choose-the-destination

- **Name** — choose-the-destination (`feat/169-central-modes-form`).
- **What it delivers** — On the Association, every report asks whether it goes to Production or Testing, and a person can open and follow both.
- **Touches** — `frontend/shared/reportform.js`, `frontend/shared/header.js` and their stylesheets; `frontend/shared/tokens.css`; `reporting/router.py` (the state Help reads, the destination on a report, `/reporting/open` for each system), `reporting/members.py`, `reporting/frontend/`; `portal/router.py` and `portal/frontend/home.js` (the two menu entries, the Reminders); `central/frontend/` (the band on the test copy); `UI-STANDARDS.md` (CM5's exceptions under UI-6 and UI-20; the two entries in UI-30's System Admin list); `reporting/CLAUDE.md`; tests.
- **Depends on** — 1.
- **Switch** — `CENTRAL_MODES`. Off: no question, no band, one menu entry, and the button reads **Send report**.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: nothing is chosen when the form opens, a restored draft included; sending without a choice is refused by the page in words and by the server; changing the choice keeps the typing and the screenshot; *My reports* shows both systems, and one failing does not hide the other; suggestions never offer a Testing report; a chapter shows none of it even with the switch on; no button is disabled (UI-8).
- **Stop for Doug** — He reviews the form in both choices, and *My reports*, on a local copy.

### 3. connect-the-association

- **Name** — connect-the-association (`docs/169-central-modes-guides`, and the live steps).
- **What it delivers** — The Association's real defects appear beside the chapters' in production.
- **Touches** — `DEPLOYMENT.md` (it says the Association never enrolls at production), `central-services-admin-guide.md`, `central-services-member-guide.md`, `central/CLAUDE.md`.
- **Depends on** — 1 and 2 released.
- **Switch** — `CENTRAL_MODES` goes on at the Association in this task. Switched off again, new reports return to the test copy.
- **Changes to a chapter's system** — Four live changes, one at a time, each with Doug's go in words:
  1. Production central system: the Association added as a chapter, and an enrollment code issued. Undo: mark it as left.
  2. The Association's System Settings: production's address and the enrollment code entered. Undo: clear them.
  3. The Association's System Settings: `CENTRAL_MODES` on. Undo: off.
  4. Production central system: the Support team role for the Association sign-ins Doug names. Undo: remove the role.
- **Checks** — Live, on the Association: one report sent to each arrives in its own list and not in the other; *My reports* shows both, each marked with where it went; each menu entry opens its own system; release notes still open in Help. Both check reports are then closed.
- **Stop for Doug** — He looks at both lists before the check reports are closed.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-23-26 19:20 | Claude (Claude Code) | Ruling CM7: one required choice on each report replaces the mode. CM1, CM2 and the header label are withdrawn; the open question on training sign-ins is closed by it. Design and task 2 rewritten. |
| 0.1 | 12-23-26 13:19 | Claude (Claude Code) | First draft, from the discussion with Doug on 12-23-26: rulings CM1 to CM6, one open question, three tasks. |
