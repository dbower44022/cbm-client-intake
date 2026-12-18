# 145 — A tool for creating and editing training courses

Last Updated: 12-18-26 18:50 · Revision 0.2 — change log at the end.

## Where we stopped

- **Question last asked (12-18-26):** where the one copy of a course lives once a trainer edits it on a screen — the repository, the central system, or both.
- **Decided:** CE1, a trainer team edits on a screen; one copy for every chapter.
- **Open:** where a course lives (kickoff item 2); what the editor edits (3); keeping the writing standard (4); drafts, review, publishing and who approves a significant revision (5).
- **Next question:** the answer to the question above.

## The problem, in Doug's words

Doug, 12-18-26: "I need to start a new topic: designing a tool that can be used for creating and editing training classes."

"Class" is written here as **course**, the word the applications and `training-courses.md` use (to be confirmed with Doug).

## The facts

Each verified by reading the file named, 12-18-26, unless marked inferred.

- A course is a folder `training/<folder>/` holding `course.yaml` (id, title, minutes, markdown, applications, onboarding, guides, summary, teams) and one Markdown document. Verified: `training/ambassador-course/`, `training/CLAUDE.md` revision 2.8.
- The course's revision is read from the Markdown's "Last Updated" line, never written in `course.yaml`. Verified: comment in `training/ambassador-course/course.yaml`.
- The Markdown carries placeholders the application fills: `{{signin:<role>}}`, `{{training_url}}`, `{{abbr}}`. Verified: `training/ambassador-course/ambassador-demo.md`.
- `courses/catalog.py` reads every `training/*/course.yaml` once per process; `tests/test_course_governance.py` refuses a course without `summary:` or `teams:`, or with a team that opens none of its applications. Verified: `training/CLAUDE.md`.
- The central system (`bma-central`, no CRM) already takes requests from every enrolled chapter over the chapter API, one token per chapter, and signs people in through their own chapter's application (CS7), with roles Administrator, Support team and Committee (CS14). Verified: `central/CLAUDE.md`.
- The placeholders are filled per system, so one Markdown text serves every chapter with that chapter's own sign-ins and address. Inferred from the placeholders' names; not yet read in `courses/render.py`.
- Today a new or changed course needs a developer session, a commit and a release, which puts it on every system, the chapters included. Verified by the coordinator (kickoff).

## Options

(to come)

## Rulings

- **CE1 — a trainer team edits courses on a screen; one copy serves every chapter.** Doug, 12-18-26, chose option 2: "2". Rejected: Doug only, with Claude on his desktop computer (option 1); each chapter's own staff for its own chapter (option 3).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-18-26 18:50 | Claude (design session) | CE1; central system facts. |
| 0.1 | 12-18-26 18:40 | Claude (design session) | First version: the problem, the facts, where we stopped. |
