# 169 · Central services on the Association: Production Mode and Testing Mode

Last Updated: 12-23-26 13:19 · Revision 0.1 — draft; see change log at the end.

**Where we stopped.** The design is approved except one question: what a training sign-in may do (open question 1). Nothing is built and no live system is changed. Next: Doug's answer, then he types "169 is ready" to the coordinator.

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
9. `set_session` also runs when membership is refreshed and in `/reporting/open`, not only at sign-in. The return to Production Mode belongs in the sign-in itself.
10. Inferred, not checked: an Association account newer than the nightly baseline is gone the next morning, so a production role given to it is lost.
11. Production runs the `release` branch, v0.461.0 today. It next moves with the chapter release of 01-04-27 (stated by the coordinator).

## Options considered

- **Two separate lists, as today.** Benefit: nothing to build. Weakness: a real defect found in testing is easily missed.
- **Point the Association at production, with crm-test as the practice chapter.** Benefit: one list. Weakness: release notes break until production is updated, and crm-test must be kept running.
- **A mode for the whole application.** Benefit: simpler. Weakness: one person leaving it in Testing Mode hides everyone's real defects.
- **A mode per person (chosen).** Benefit: one tester cannot redirect another. Weakness: more to build, and two people may see different lists.

## Rulings (Doug, 12-23-26)

- **CM1.** The mode belongs to the person, not the application. Doug: "I like A".
- **CM2.** Every sign-in starts in Production Mode; Testing Mode is temporary. Doug: "the system should default back to production mode on each login. It can be switched to "Training/Testing" Mode temperarily."
- **CM3.** A very visible indicator, shown only on the Association's system, says which central system is connected. Doug: "a very visual indicator that only shows on the association system".
- **CM4.** Three signals: the send button names the destination; the defect form has a band and border; the header of every page has a label. Doug: "yes".
- **CM5.** The band is an exception to the interface rules, for this one use: red without a problem (UI-6) and a filled shape that is not a button (UI-20). Doug: "yes".
- **CM6.** No confirmation pop-up before sending. Approved with CM4.

## The design

**Two connections.** The present connection stays as it is and serves Testing Mode. A second connection, to production, is added beside it with its own address, enrollment code and token. It carries only reports, *My reports* and the way in to the Central services screens. Release notes and shared courses always use the first connection, whatever the mode.

**The Association keeps its central role.** The test copy goes on receiving Testing Mode reports and holding its courses (topic 145) and release notes (topic 132). Their testing is unaffected.

**Only on the Association.** The feature is behind a new switch, `CENTRAL_MODES`, off by default. It takes effect only when the production connection is enrolled and the application is itself a central system (`CENTRAL_SERVICES`). A chapter never shows any of it.

**The mode** is kept in the person's signed-in session. A sign-in sets Production Mode; a membership refresh does not change it. The nightly reset does not touch it: whoever signs in again starts in Production Mode.

**The destination is fixed when the report is filed.** The form sends the destination it displayed, and the server stores it with the report. A mode changed in another tab cannot send a report somewhere other than the button said. If production cannot be reached, the report waits for production and is never sent to the test copy instead.

**Keeping practice away from production's readers.** A Testing Mode report goes only to the test copy's database, so the people who read production's list never see it. If someone files practice in Production Mode by mistake, the report is marked as coming from the Association, and the support team can close it.

**What follows the mode:** the defect form, *My reports*, the report Reminders on the home page, and the Central services menu entry.

**The signals**

| Where | Production Mode | Testing Mode |
|---|---|---|
| Send button | **Send to PRODUCTION** | **Send to the test system** |
| Band and border on the form | Solid red: "PRODUCTION: this goes to the real support list for all chapters." | Amber and black stripes: "TESTING: this is practice. No one will act on it." |
| Button in the band | **Switch to Testing** | **Switch to Production** |
| Header label, every page | Central services: PRODUCTION | Central services: TESTING |

- Switching inside the form changes the person's mode and keeps everything typed, and the screenshot.
- The header label is a button; pressing it changes the mode.
- The words and the stripes differ as well as the colour (UI-34).
- The test copy's own Central services page always carries the striped band, because that page is always the test copy.
- The production system's page is not changed. It runs its own version and knows nothing of modes.

**Build order.** Nothing here needs production's next version: reports, *My reports* and the sign-in are all served at API 1.4. The work can go live before or after 01-04-27.

## Open question

**1. What may a training sign-in do?** Claude proposed on 12-23-26 that training sign-ins always go to the test copy, and Doug did not rule on it. It conflicts with the purpose: a tester signed in as a training mentor could not report a real defect. Recommended instead: a training sign-in starts in Testing Mode and may switch to Production. That would be an exception to CM2.

## Left out

- Moving existing reports from the test copy to production.
- Any change to the production central system's code.
- Separate modes for release notes or shared courses.

## Tasks for the coordinator

### 1. two-connections

- **Name** — two-connections (`feat/169-central-modes-connections`).
- **What it delivers** — An administrator can enroll the Association at production beside its present connection, and see both on the Feature readiness card. Nothing changes for members.
- **Touches** — `reporting/store.py` (a second row in `central_link`; a destination column on `reporting_report`, existing rows meaning the present connection) and one Alembic migration (revision id of 32 characters or fewer); `reporting/service.py`, `reporting/delivery.py`, `reporting/members.py` (each takes the connection to use); `worker.py`; `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` and the setup fixture; `setup/router.py`, `setup/readiness.py`, `setup/frontend/app.js`; `reporting/CLAUDE.md`; tests.
- **Depends on** — nothing.
- **Switch** — `CENTRAL_MODES`, off by default, read per request and per worker pass. Off: today's behaviour; a report already waiting for production keeps its destination and waits.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: each token goes only to its own address; a report is delivered only to its stored destination, including after a mode change; one connection failing does not stop the other; release notes and courses use the first connection only; `scripts/rotate_encryption_key.py` re-locks both tokens; with the switch off, the existing central services tests pass unchanged. Live: a released build with the switch off leaves the Association's present connection enrolled.
- **Stop for Doug** — no stop.

### 2. modes-and-signals

- **Name** — modes-and-signals (`feat/169-central-modes-signals`).
- **What it delivers** — A person on the Association sees which central system they are connected to, switches mode, and files a report where the button says.
- **Touches** — `portal/router.py` (sign-in sets the mode; the menu entry; the Reminders); `reporting/router.py` (the state, the change of mode, the destination on a report, `/reporting/open`); `reporting/frontend/`; `frontend/shared/header.js`, `frontend/shared/reportform.js` and their stylesheets; `frontend/shared/tokens.css`; `central/frontend/` (the band on the test copy); `UI-STANDARDS.md` (CM5's exceptions under UI-6 and UI-20, the header label under UI-30); `reporting/CLAUDE.md`; tests.
- **Depends on** — 1, and Doug's answer to open question 1.
- **Switch** — `CENTRAL_MODES`. Off: no label, no band, and the button reads **Send report**.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: every way of signing in, the shared sign-in box included, starts in the ruled mode; a membership refresh keeps the mode; a mode changed in another tab does not redirect an open form; switching keeps the typing and the screenshot; a chapter shows none of it even with the switch on; no button is disabled (UI-8).
- **Stop for Doug** — He reviews both modes on a local copy.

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
- **Checks** — Live, on the Association: one report in each mode arrives in its own list and not in the other; signing out and in returns to the ruled mode; *My reports* follows the mode; release notes still open in Help. Both check reports are then closed.
- **Stop for Doug** — He looks at both lists before the check reports are closed.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-23-26 13:19 | Claude (Claude Code) | First draft, from the discussion with Doug on 12-23-26: rulings CM1 to CM6, one open question, three tasks. |
