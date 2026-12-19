# Plan 132 — how chapter leaders learn what changed (release notes)

Last Updated: 12-18-26 23:36 · Revision 0.8 — change log at the end.

## Where we stopped

- **Question last asked:** RN-Q7, answered (RN7). Writing the chosen design and the tasks.
- **Decided:** RN1 — nobody is sent the notes; they are published in Help under Release notes. RN2 — every signed-in member reads the executive notes; the technical notes are for one team and CRM administrators. RN3 — that team is the System Management Team. RN4 — the notes are kept on the central services system and each chapter's Help reads them from there. RN5 — the coordinator drafts both notes on Monday; Doug reviews; the coordinator publishes each on Doug's yes. RN6 — What's new stays; Release notes is a separate section of Help. RN7 — the weekly routine starts now; every week from 11-30-26 is published after Doug's review once the build is live.
- **Still open:** nothing Doug must rule; the remaining choices are build choices, announced in the plan.
- **Next step:** write the chosen design and the tasks for the coordinator.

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

## Options

(To be written as the discussion proceeds.)

## Rulings

- **RN1 (12-18-26).** Doug: "Nobody is sent the release notes. They should be published in the help application under release notes so that any of the administrators can review them at any time." No email, no Chapter News item, no notice through central services: the notes are a section of Help, read when the reader chooses.
- **RN2 (12-18-26).** Doug, answering RN-Q2: "C for executive release notes, and B for all members of the System Administration team." Every signed-in member reads the executive notes. The technical notes are read by the members of one team, and by CRM administrators, who pass every team gate. Which team is RN-Q3.
- **RN3 (12-18-26).** Doug, answering RN-Q3: "System Management Team". The technical notes are gated on `SYSTEM_MANAGEMENT_ALLOWED_TEAMS`, the same gate as the activity page; CRM administrators pass. Production's older System Administration Team is not used.
- **RN4 (12-18-26).** Doug, answering RN-Q4 (A in the repository, B on the central services system, C on the documentation site): "b". The notes are published once on the central services system; each chapter's application fetches them over its existing connection, so a note can be read everywhere as soon as it is published and corrected the same way. Accepted costs: new work on the central system and the chapter side; a chapter not connected to central services sees no notes.
- **RN5 (12-18-26).** Doug, answering RN-Q5: "a". The coordinator drafts the executive and technical notes on Monday, after Sunday night's deployment; Doug reviews them; the coordinator publishes each note on Doug's yes. Nothing is published without it. Accepted cost: a week with no notes when Doug cannot review.
- **RN6 (12-18-26).** Doug, answering RN-Q6 (A keep both, B Release notes replaces What's new, C a summary list inside each note): "a". Help keeps What's new, fed by `frontend/shared/whats-new.json`, as the short list of changes members will notice; Release notes is added as a separate section. UI-30 gains Release notes beside What's new; nothing in What's new changes. Accepted cost: two places describe changes and must be kept in step.
- **RN7 (12-18-26).** Doug, answering RN-Q7 (A publish the two drafts at go-live, B publish nothing from before the build, C start the weekly routine now): "c". From Monday 12-21-26 the coordinator drafts each week's two notes on Monday and keeps them in `release-notes/` until the build is live. The two drafted weeks are brought into line with RN2 (written for every member, not only chapter leaders) and their "not recorded" items are read on the live systems. At go-live, after Doug's review, every week from 11-30-26 is published. Accepted cost: a larger first review.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.8 | 12-18-26 23:36 | Claude (Claude Code) | RN7 recorded. |
| 0.7 | 12-18-26 23:35 | Claude (Claude Code) | RN6 recorded; RN-Q7 asked. |
| 0.6 | 12-18-26 01:09 | Claude (Claude Code) | RN5 recorded; RN-Q6 asked. |
| 0.5 | 12-18-26 01:08 | Claude (Claude Code) | RN4 recorded; the central connection noted as a fact; RN-Q5 asked. |
| 0.4 | 12-18-26 01:06 | Claude (Claude Code) | RN3 recorded; RN-Q4 asked. |
| 0.3 | 12-18-26 00:53 | Claude (Claude Code) | RN2 recorded; the two similarly named teams noted; RN-Q3 asked. Revision 0.2's time corrected. |
| 0.2 | 12-18-26 00:49 | Claude (Claude Code) | RN1 recorded; facts on Help and What's new; RN-Q2 asked. |
| 0.1 | 12-18-26 00:47 | Claude (Claude Code) | Skeleton: the problem, the first facts, where we stopped. |
