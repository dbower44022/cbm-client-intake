# Kickoff — 132-release-notes: how chapter leaders learn what changed

Last Updated: 12-17-26 16:27 · Revision 0.1 — change log at the end.

## The problem, in Doug's words

12-14-26: an executive and a technical note for each week, "from Monday through Sunday nights deployment"; the executive notes are for chapter leaders. 12-17-26, answering Your list: "132: yes, let's discuss how release notes reach chapter leaders."

## Facts already known

- Two weeks of notes are drafted, revision 0.2 each, in `release-notes/` (read 12-17-26): 11-30-26 to 12-06-26 and 12-07-26 to 12-13-26, an executive and a technical note for each (`OPEN-ITEMS.md` #132; search by number).
- Chapters take releases from the `release` branch, cut on Sunday 17:00 UTC (root `CLAUDE.md`, Deployment). Boston and Finger Lakes run v0.461.0 today (`/healthz` read by the coordinator 12-17-26).
- The applications already have ways to reach members: Chapter News on the home page (`news/`), email from the shared mailbox, the docs site (`scripts/publish_docs.py`), and the central services system that chapters report to (`central/`). Which of these chapter leaders read is not known.
- Not recorded in the notes: which switches are on at Boston and Finger Lakes; whether the hosting service answered Boston's request.

## What to analyse

1. Who the readers are at each chapter, and what they need to do with a note (nothing, switch a feature on, tell their members).
2. The ways a note could reach them, with what each costs: an email, a Chapter News item on their home page, a page on the docs site, a notice through central services, or another.
3. Who writes and approves each week's note, and when it goes out relative to the Sunday release.
4. What happens to the two drafted weeks.

## The deliverable

`prds/132-release-notes-plan.md`: the rulings, and a last section "Tasks for the coordinator".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-17-26 16:27 | Claude (Claude Code) | First version. |
