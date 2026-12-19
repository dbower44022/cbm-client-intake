# Plan 132 — how chapter leaders learn what changed (release notes)

Last Updated: 12-18-26 23:38 · Revision 1.0 — change log at the end.

## The problem, in Doug's words

12-14-26: an executive and a technical note for each week, "from Monday through Sunday nights deployment"; the executive notes are for chapter leaders. 12-17-26: "132: yes, let's discuss how release notes reach chapter leaders."

## Facts

- Two weeks are drafted, revision 0.2 each, in `release-notes/`: 11-30-26 to 12-06-26 and 12-07-26 to 12-13-26, one executive and one technical note per week, with a `README.md` that states the week boundary rule. Verified: read 12-18-26.
- The executive note's own definition of its reader: "chapter leaders, the people who run a chapter". Its "What your chapter needs to do" section addresses three different people: the chapter leader, the chapter's administrator, and staff. Verified: read 12-18-26.
- Chapters take releases from the `release` branch, cut on Sunday 17:00 UTC; Boston and Finger Lakes run v0.461.0 (coordinator's `/healthz` read, 12-17-26, per the kickoff). Inferred from the kickoff, not re-read.

- Help is one pop-up opened from the shared header's menu or F1 (`frontend/shared/header.js`, UI-30), shown only where `UI_HEADER` is on. It holds the help assistant, *Guides and training*, *Tell us*, **What's new** and About. Verified: read the code 12-18-26.
- What's new reads a static file shipped with the code, `frontend/shared/whats-new.json`, and shows its first eight items to every signed-in member. UI-30 defines it as "a plain-language list of recent changes members will notice". Verified: read the code and `UI-STANDARDS.md` 12-18-26.
- `whats-new.json` holds three items, all dated "Dec 2026", all about the user interface standards; it has been changed once, by v0.428.0 (`fdcc326c`). Verified: read 12-18-26.
- Because the file ships with the code, a chapter on the `release` branch shows the What's new of its own release, not Cleveland's. Inferred from how the file is served; not checked on a chapter.
- A chapter's application already holds an authenticated connection to the central services system (`reporting/`, behind `CENTRAL_REPORTING`): it checks in every 300 seconds, every request carries its version, release tag and API version, and Help already asks `GET /reporting/api/state` each time it opens. Verified: `reporting/CLAUDE.md`, read 12-18-26. Cleveland, Boston and Finger Lakes are connected: stated by the 12-07-26 executive note, not re-read on the live systems.
- A team gate already exists for system pages: `SYSTEM_MANAGEMENT_ALLOWED_TEAMS` (System Management Team), which opens the activity page and lets members see Server Administration. CRM administrators pass every team gate. Verified: root `CLAUDE.md`.
- Two teams carry similar names. The **System Management Team** was created for the application's system pages by Doug's ruling Q5.5 (11-06-26), on crm-test, Cleveland's production (12-02-26), Boston (12-02-26) and the Association (11-09-26). Cleveland's production CRM also holds an older **System Administration Team** (2 members, an internal event audience), which Q5.5 deliberately did not reuse. Verified: `system-management-team-crm-handoff.md`, `prds/mentor-login-integrity-plan.md` Q5.5, `OPEN-ITEMS.md` #76 and #82, read 12-18-26. Whether Boston, Finger Lakes or the Association hold a System Administration Team: not checked.

## Options considered

Each question, the options put to Doug, and the one chosen. Each option's benefit and weakness were set out in the discussion of 12-18-26 and are summarised here.

- **RN-Q1, who receives the executive note.** A the chapter leader only; B the leader and the chapter's administrator; C every staff member. Recommended B. Overtaken by RN1: nobody is sent anything.
- **RN-Q2, who sees Release notes in Help.** A CRM administrators only (no leader without full power); B administrators plus a chosen team; C every signed-in member (goes past "administrators", exposes internals). Chosen: C for the executive note, B for the technical note (RN2).
- **RN-Q3, which team.** A the System Management Team (exists everywhere; joining it also opens the activity page and the server view); B production's System Administration Team (Cleveland only; an event audience). Chosen A (RN3).
- **RN-Q4, where the notes are kept.** A shipped with the code (a week late at the chapters, corrected only by a release); B the central services system (new work on both sides; a chapter not connected sees nothing); C the documentation site (public, so it breaks RN2). Chosen B (RN4).
- **RN-Q5, who writes and approves.** A the coordinator drafts on Monday, Doug approves, the coordinator publishes; B publish without waiting, correct afterwards; C technical at once, executive after approval. Chosen A (RN5).
- **RN-Q6, What's new.** A keep both; B Release notes replaces What's new; C a summary list inside each note. Recommended B; chosen A (RN6).
- **RN-Q7, the drafted weeks.** A publish the two drafts at go-live, leaving a gap; B publish nothing from before the build; C start the weekly routine now and publish every week from 11-30-26 at go-live. Chosen C (RN7).

## Rulings

- **RN1 (12-18-26).** Doug: "Nobody is sent the release notes. They should be published in the help application under release notes so that any of the administrators can review them at any time." No email, no Chapter News item, no notice through central services: the notes are a section of Help, read when the reader chooses.
- **RN2 (12-18-26).** Doug, answering RN-Q2: "C for executive release notes, and B for all members of the System Administration team." Every signed-in member reads the executive notes. The technical notes are read by the members of one team, and by CRM administrators, who pass every team gate. Which team is RN-Q3.
- **RN3 (12-18-26).** Doug, answering RN-Q3: "System Management Team". The technical notes are gated on `SYSTEM_MANAGEMENT_ALLOWED_TEAMS`, the same gate as the activity page; CRM administrators pass. Production's older System Administration Team is not used.
- **RN4 (12-18-26).** Doug, answering RN-Q4 (A in the repository, B on the central services system, C on the documentation site): "b". The notes are published once on the central services system; each chapter's application fetches them over its existing connection, so a note can be read everywhere as soon as it is published and corrected the same way. Accepted costs: new work on the central system and the chapter side; a chapter not connected to central services sees no notes.
- **RN5 (12-18-26).** Doug, answering RN-Q5: "a". The coordinator drafts the executive and technical notes on Monday, after Sunday night's deployment; Doug reviews them; the coordinator publishes each note on Doug's yes. Nothing is published without it. Accepted cost: a week with no notes when Doug cannot review.
- **RN6 (12-18-26).** Doug, answering RN-Q6 (A keep both, B Release notes replaces What's new, C a summary list inside each note): "a". Help keeps What's new, fed by `frontend/shared/whats-new.json`, as the short list of changes members will notice; Release notes is added as a separate section. UI-30 gains Release notes beside What's new; nothing in What's new changes. Accepted cost: two places describe changes and must be kept in step.
- **RN7 (12-18-26).** Doug, answering RN-Q7 (A publish the two drafts at go-live, B publish nothing from before the build, C start the weekly routine now): "c". From Monday 12-21-26 the coordinator drafts each week's two notes on Monday and keeps them in `release-notes/` until the build is live. The two drafted weeks are brought into line with RN2 (written for every member, not only chapter leaders) and their "not recorded" items are read on the live systems. At go-live, after Doug's review, every week from 11-30-26 is published. Accepted cost: a larger first review.

## The chosen design

**What a member sees.** Help (UI-30) gains a section **Release notes**, below What's new. It lists the published weeks, newest first, each named by its dates in the member's date format (UI-32), such as "Week of Dec 7 to Dec 13, 2026". Every signed-in member sees each week's executive note. A member of the System Management Team, or a CRM administrator, also sees each week's technical note, listed under the executive one as "Technical note". Clicking one opens the note in place of Help as a large pop-up (UI-18; one pop-up at a time, as Help's report forms already do), with **Back to Help** and **Close**. The note is drawn from its Markdown, with its revision line at the top and without its change log. What's new is unchanged (RN6).

**Where the notes live.** The central services system holds every published note (RN4): its week, its kind (executive or technical), its title, its Markdown, its revision, and when it was first published and last changed. A chapter's application reads them over its existing connection, through a new chapter API endpoint, added by addition under the versioning rule (`central/CLAUDE.md`, *How the API is versioned*; the next minor version, 1.5 when written). The chapter's server decides who sees what: it asks the central system for the list, keeps it for ten minutes, and gives the browser only the notes the member may see. A technical note asked for by someone outside the gate answers 404 in the same words as a missing note.

**How a note is published.** The repository's `release-notes/` folder is the source of every note, one file per note, named as today: `YYYY-MM-DD-to-MM-DD-executive.md` and `…-technical.md`. A script, `scripts/publish_release_notes.py`, compares the folder with a central system and lists each note as new, changed or the same. It is a dry run by default and exits non-zero on a difference, in the manner of `scripts/publish_docs.py`; `--publish <file>` sends one note. It sends to a publishing endpoint on the central system that takes a **publishing key**. The central system keeps only the key's hash; the key is issued by the console command `python -m central.bootstrap publish-key`, printed once, and a new one replaces the old. A correction is an edit to the file and a second publish (RN4).

**The weekly routine (RN5, RN7).** Each Monday the coordinator drafts the two notes of the week that ended with Sunday night's deployment, under the boundary rule in `release-notes/README.md`. It publishes both to the Association's application, which is the test central system, so Doug reads them in Help there. On Doug's yes it publishes them to the production central system, `bma-central`. Until the build is live, the drafts wait in `release-notes/`. At go-live, every week from 11-30-26 is reviewed and published.

**A chapter that cannot show notes.** Where the chapter is not connected, or its central system is older than the endpoint, the section stays in Help and says why in one sentence (UI-29): "Release notes come from the network's central services, which this chapter is not connected to. Ask your chapter's administrator." A failed read says "Release notes could not load." with **Try again**.

### Build choices, announced (not Doug's rulings)

1. Publishing is by a repository script and a publishing key, not by a screen on the central system. The notes' source stays in the repository, and the coordinator publishes without signing in as a person. Cost: one more secret, kept by the coordinator outside the repository (`~/.config/cbm-central/publish.env`), with only its hash on the central system.
2. The notes are drawn from Markdown by a new shared renderer, `core/note_render.py`: headings, paragraphs, lists, tables, **bold**, *italic* and `code`, with everything else escaped. The courses' reader (`courses/render.py`) has no tables, which the technical notes need. The chapter renders, never the central system, so no HTML crosses the connection.
3. Doug reviews each week as published on the Association's Help, not as Markdown files.
4. The central system alone (`CENTRAL_ONLY`) shows no Release notes section: its people are members of a chapter and read the notes there.
5. The chapter's list is kept for ten minutes per process, so a publish shows within ten minutes.

## Deliberately left out

- No email, Chapter News item, digest or notice of a new note (RN1).
- No "unread" mark or Reminder for a new note.
- No notes per chapter: every chapter reads the same notes, which already say what reached Cleveland and what reached the chapters.
- No editing screen on the central system.
- What's new is not touched (RN6).

## Tasks for the coordinator

1. **Name:** central-store
   - **What it delivers:** the central system holds release notes and serves them: a publishing endpoint that takes the publishing key, the console command that issues the key, and a chapter API endpoint that lists the notes with their Markdown.
   - **Touches:** `central/` (new `release_notes.py`; `store.py`, `router.py`, `contract.py`, `bootstrap.py`, `CLAUDE.md`); a new migration in `alembic/versions/` (the next number; revision id at most 32 characters); `tests/fixtures/central_api_v1.json`, by addition only, as the versioning rule allows; `core/config.py`; `core/settings_registry.py` and the System Settings test fixture; new tests under `tests/`.
   - **Depends on:** nothing.
   - **Switch:** `CENTRAL_RELEASE_NOTES`, off by default, read per request. Off, both endpoints answer 404 and the console command refuses. Switched off again the same way.
   - **Changes to a chapter's system:** none at build. At go-live (task 5): on `bma-central` and on the Association, the switch on and `python -m central.bootstrap publish-key` run in the console. Each needs Doug's go.
   - **Checks:** tests: the contract record gains the endpoint with `since`; only the key's hash is stored, and a wrong or replaced key is refused; the chapter endpoint needs a chapter token and refuses a suspended chapter; publishing the same week and kind again replaces the note and keeps its first publication time. Live on the Association: publish one test note, read it back through the chapter endpoint.
   - **Stop for Doug:** no stop.

2. **Name:** publish-script
   - **What it delivers:** the coordinator can see which notes differ from a central system, and publish one.
   - **Touches:** new `scripts/publish_release_notes.py` and its tests under `tests/`. Nothing else.
   - **Depends on:** 1.
   - **Switch:** none: a script run by hand, a dry run by default.
   - **Changes to a chapter's system:** none.
   - **Checks:** tests against a fake central system: the dry run lists new, changed and same, and exits non-zero on a difference; `--publish` sends the week, kind, title, revision and Markdown taken from the file's name and text; the key is read from `~/.config/cbm-central/publish.env` and never printed. Live: the dry run against the Association lists the drafted weeks as new.
   - **Stop for Doug:** no stop.

3. **Name:** help-section
   - **What it delivers:** every member reads the executive notes in Help; the System Management Team and CRM administrators also read the technical notes.
   - **Touches:** `reporting/` (new `notes.py`; `router.py`, `CLAUDE.md`); new `core/note_render.py`; `frontend/shared/header.js` and `frontend/shared/header.css`; `core/config.py`; `core/settings_registry.py` and the System Settings test fixture; `UI-STANDARDS.md` UI-30 (Release notes added to Help's list, below What's new; the coordinator merges it); new tests under `tests/`.
   - **Depends on:** 1. It shares `core/config.py` and `core/settings_registry.py` with task 1, so it never runs beside it. It may run beside task 2.
   - **Switch:** `RELEASE_NOTES`, off by default, read per request. Off, the section is absent from Help and the endpoints answer 404 (UI-8 allows leaving out a switched-off feature). Switched off again the same way.
   - **Changes to a chapter's system:** none at build. At go-live (task 5): the switch on at each application, through System Settings, each with Doug's go.
   - **Checks:** tests: an ordinary member's list holds only executive notes, and a technical note's id answers 404 in the missing-note words; a System Management Team member and a CRM administrator get both; the renderer escapes everything outside its marks and draws tables; the unconnected and older-central cases give the sentence; the change log is left off; the dates follow UI-32. Live on the Association: as a real non-administrator in no system team (administrators bypass the gate), then as a member of the System Management Team.
   - **Stop for Doug:** Doug opens Help on the Association as both people and reads one week. Before task 5.

4. **Name:** notes-routine (no code; the coordinator's own work, with a read-only helper for the live reads)
   - **What it delivers:** the notes ready to publish. The two drafted weeks are brought into line with RN2: written for every member, which changes the "For:" line and the opening paragraph. Their *not recorded* items are read on the live systems: which switches are on at Boston and Finger Lakes, and whether the hosting service answered Boston's request. A note is drafted for each week from 12-14-26, on its Monday.
   - **Touches:** `release-notes/` only, its `README.md` included (the routine and the script described there). The coordinator adds the Monday routine to `coordination/coordinator.md`.
   - **Depends on:** nothing. It starts at once and runs every Monday (RN7).
   - **Switch:** none: documents.
   - **Changes to a chapter's system:** none; the live reads are read-only.
   - **Checks:** each note follows the boundary rule; no item is left *not recorded* that a live read can settle.
   - **Stop for Doug:** none until task 5.

5. **Name:** go-live
   - **What it delivers:** every chapter reads the release notes from 11-30-26 onward, and the weekly routine publishes from then on.
   - **Touches:** no code. `release-notes/` (revisions after Doug's review).
   - **Depends on:** 1, 2 and 3 released, and task 1 in a release cut to `release`, since `bma-central` tracks that branch.
   - **Switch:** uses `CENTRAL_RELEASE_NOTES` and `RELEASE_NOTES`; switching either off withdraws the section.
   - **Changes to a chapter's system:** on the Association: `CENTRAL_RELEASE_NOTES` and `RELEASE_NOTES` on, and the publishing key issued. On `bma-central`: `CENTRAL_RELEASE_NOTES` on, and the publishing key issued. At Cleveland's production, Boston and Finger Lakes: `RELEASE_NOTES` on. Each through System Settings or the console command, each with Doug's go. First check that each application is connected to the central system it should read. This design did not check it: the 12-07-26 note says Cleveland, Boston and Finger Lakes are connected to `bma-central`, and whether the Association reads its own test central system is not known.
   - **Checks:** after publishing, the script's dry run against `bma-central` lists no difference; Help at each chapter lists every week from 11-30-26.
   - **Stop for Doug:** Doug reviews every week from 11-30-26 on the Association's Help and says yes before anything is published to `bma-central`.

### Check of this section

Every ruling is carried: RN1 (task 3 and the left-out list), RN2 and RN3 (task 3), RN4 (tasks 1 and 3), RN5 (task 4, the routine and task 5's stop), RN6 (task 3, which adds to UI-30 and leaves What's new alone), RN7 (tasks 4 and 5). Tasks that may run side by side touch different files: 2 with 3, and 4 with any. Every change to a live system is named, in tasks 1 and 5. Every task says how it is switched off.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-18-26 23:38 | Claude (Claude Code) | Plan finished: options considered, the chosen design, build choices, what is left out, tasks for the coordinator. "Where we stopped" removed. |
| 0.8 | 12-18-26 23:36 | Claude (Claude Code) | RN7 recorded. |
| 0.7 | 12-18-26 23:35 | Claude (Claude Code) | RN6 recorded; RN-Q7 asked. |
| 0.6 | 12-18-26 01:09 | Claude (Claude Code) | RN5 recorded; RN-Q6 asked. |
| 0.5 | 12-18-26 01:08 | Claude (Claude Code) | RN4 recorded; the central connection noted as a fact; RN-Q5 asked. |
| 0.4 | 12-18-26 01:06 | Claude (Claude Code) | RN3 recorded; RN-Q4 asked. |
| 0.3 | 12-18-26 00:53 | Claude (Claude Code) | RN2 recorded; the two similarly named teams noted; RN-Q3 asked. Revision 0.2's time corrected. |
| 0.2 | 12-18-26 00:49 | Claude (Claude Code) | RN1 recorded; facts on Help and What's new; RN-Q2 asked. |
| 0.1 | 12-18-26 00:47 | Claude (Claude Code) | Skeleton: the problem, the first facts, where we stopped. |
