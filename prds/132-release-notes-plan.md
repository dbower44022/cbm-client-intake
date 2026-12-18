# Plan 132 — how chapter leaders learn what changed (release notes)

Last Updated: 12-18-26 00:55 · Revision 0.2 — change log at the end.

## Where we stopped

- **Question last asked:** RN-Q2 — which administrators see Release notes in Help.
- **Decided:** RN1 — nobody is sent the notes; they are published in Help under Release notes.
- **Still open:** who sees them (RN-Q2); how Release notes relates to Help's existing What's new; whether a chapter sees notes only up to its own release; who writes and approves each week's note and when it is published; what happens to the two drafted weeks.
- **Next question:** RN-Q2, waiting for Doug's answer.

## The problem, in Doug's words

12-14-26: an executive and a technical note for each week, "from Monday through Sunday nights deployment"; the executive notes are for chapter leaders. 12-17-26: "132: yes, let's discuss how release notes reach chapter leaders."

## Facts

- Two weeks are drafted, revision 0.2 each, in `release-notes/`: 11-30-26 to 12-06-26 and 12-07-26 to 12-13-26, one executive and one technical note per week, with a `README.md` that states the week boundary rule. Verified: read 12-18-26.
- The executive note's own definition of its reader: "chapter leaders, the people who run a chapter". Its "What your chapter needs to do" section addresses three different people: the chapter leader, the chapter's administrator, and staff. Verified: read 12-18-26.
- Chapters take releases from the `release` branch, cut on Sunday 17:00 UTC; Boston and Finger Lakes run v0.461.0 (coordinator's `/healthz` read, 12-17-26, per the kickoff). Inferred from the kickoff, not re-read.

- Help is one pop-up opened from the shared header's menu or F1 (`frontend/shared/header.js`, UI-30), shown only where `UI_HEADER` is on. It holds the help assistant, *Guides and training*, *Tell us*, **What's new** and About. Verified: read the code 12-18-26.
- What's new reads a static file shipped with the code, `frontend/shared/whats-new.json`, and shows its first eight items to every signed-in member. UI-30 defines it as "a plain-language list of recent changes members will notice". Verified: read the code and `UI-STANDARDS.md` 12-18-26.
- Because the file ships with the code, a chapter on the `release` branch shows the What's new of its own release, not Cleveland's. Inferred from how the file is served; not checked on a chapter.
- A team gate already exists for system pages: `SYSTEM_MANAGEMENT_ALLOWED_TEAMS` (System Management Team), which opens the activity page and lets members see Server Administration. CRM administrators pass every team gate. Verified: root `CLAUDE.md`.

## Options

(To be written as the discussion proceeds.)

## Rulings

- **RN1 (12-18-26).** Doug: "Nobody is sent the release notes. They should be published in the help application under release notes so that any of the administrators can review them at any time." No email, no Chapter News item, no notice through central services: the notes are a section of Help, read when the reader chooses.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-18-26 00:55 | Claude (Claude Code) | RN1 recorded; facts on Help and What's new; RN-Q2 asked. |
| 0.1 | 12-18-26 00:47 | Claude (Claude Code) | Skeleton: the problem, the first facts, where we stopped. |
