# 145 — A tool for creating and editing training courses

Last Updated: 12-18-26 18:45 · Revision 0.3 — change log at the end.

## Where we stopped

- **Question last asked (12-18-26):** the shape of the editor — a form per step, a Markdown text box with a preview, or both.
- **Decided:** CE1, a trainer team edits on a screen, one copy for every chapter; CE2, the central system holds the courses and chapters fetch them.
- **Open:** what the editor edits (3); keeping the writing standard (4); drafts, review, publishing and who approves a significant revision (5).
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
- The placeholders are filled per system, so one Markdown text serves every chapter with that chapter's own sign-ins and address. Verified: `courses/render.py` docstring and `app_sub` (tokens `{{training_url}}`, `{{training_crm_url}}`, `{{app_url}}`, `{{signin:<role>}}`).
- `courses/render.py` is the one reader of a course's Markdown, and its shape is fixed: `## N. Section`, `### N.M Step`, the five lines Where / Action / You should see / If not / What it does, fenced copy boxes, a `**Checkpoint:**` line ending a section, and `## Change log`. Verified: its docstring.
- Today a new or changed course needs a developer session, a commit and a release, which puts it on every system, the chapters included. Verified by the coordinator (kickoff).

## Options

(to come)

## Rulings

- **CE1 — a trainer team edits courses on a screen; one copy serves every chapter.** Doug, 12-18-26, chose option 2: "2". Rejected: Doug only, with Claude on his desktop computer (option 1); each chapter's own staff for its own chapter (option 3).
- **CE2 — the central system holds the courses.** Trainers edit there, signed in through their own chapter, under a new Trainer role; each chapter fetches published courses over the chapter API and keeps its own copy; today's repository courses are copied in once as the starting set. Doug, 12-18-26: "2". Cost accepted: the central system keeps each course's revisions and change log, and the governance test's checks move into the editor. Rejected: the screen commits to the repository (option 1); repository and central side by side (option 3).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-18-26 18:45 | Claude (design session) | CE2; the reader's fixed shape; times corrected to the machine clock. |
| 0.2 | 12-18-26 18:38 | Claude (design session) | CE1; central system facts. |
| 0.1 | 12-18-26 18:36 | Claude (design session) | First version: the problem, the facts, where we stopped. |
