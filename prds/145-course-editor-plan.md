# 145 — A tool for creating and editing training courses

Last Updated: 12-18-26 18:44 · Revision 0.4 — change log at the end.

## Where we stopped

- **Question last asked (12-18-26):** drafts, review and publishing — who publishes a change, and who approves a significant revision.
- **Decided:** CE1, a trainer team edits on a screen, one copy for every chapter; CE2, the central system holds the courses and chapters fetch them; CE3, a form for each step. Decided by the session and announced: each step and checkpoint gets a stable hidden key (below).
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
- A trainee's tick is saved under the step's number (`3.2`) and a checkpoint answer under `cp-<section number>` (`render.step_key`, `checkpoint_key`). A minor revision keeps ticks; a significant one clears them. So a minor revision that inserts or moves a step today moves every later tick onto the wrong step. Verified: `courses/render.py`; `training-courses.md` line 61.
- Revision rule: a whole-number change (1.2 to 2.0) is significant and asks everyone to retake; a change after the point is minor; below 1.0 is a draft that records completion and never reminds. The writer decides which and says why in the change log. Verified: `training-courses.md` lines 16 and 171; `training/CLAUDE.md` line 175.
- Today a new or changed course needs a developer session, a commit and a release, which puts it on every system, the chapters included. Verified by the coordinator (kickoff).

## Options

(to come)

## Rulings

- **CE1 — a trainer team edits courses on a screen; one copy serves every chapter.** Doug, 12-18-26, chose option 2: "2". Rejected: Doug only, with Claude on his desktop computer (option 1); each chapter's own staff for its own chapter (option 3).
- **CE2 — the central system holds the courses.** Trainers edit there, signed in through their own chapter, under a new Trainer role; each chapter fetches published courses over the chapter API and keeps its own copy; today's repository courses are copied in once as the starting set. Doug, 12-18-26: "2". Cost accepted: the central system keeps each course's revisions and change log, and the governance test's checks move into the editor. Rejected: the screen commits to the repository (option 1); repository and central side by side (option 3).
- **CE3 — a form for each step.** Step cards with one box for each of the five lines, "Add a copy box", a Checkpoint box ending each section, and plain text areas for the free sections (*Before you start*, *For the trainer*); the editor saves the layout `courses/render.py` reads and renumbers on a move. Doug, 12-18-26: "1". Rejected: a Markdown text box with a preview (option 2); both (option 3).

### Decided by the session (one viable option; announced to Doug)

- **Each step and checkpoint carries a stable hidden key** that does not change when the step is renumbered or retitled, and a trainee's tick and answer are saved under it. Reason: CE3 renumbers on a move, and today's number-keyed ticks would then land on the wrong step after a minor revision. Courses copied in from the repository take their current numbers as their keys, so progress already saved still matches.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.4 | 12-18-26 18:44 | Claude (design session) | CE3; stable step keys; progress-key and revision facts. |
| 0.3 | 12-18-26 18:39 | Claude (design session) | CE2; the reader's fixed shape; times corrected to the machine clock. |
| 0.2 | 12-18-26 18:38 | Claude (design session) | CE1; central system facts. |
| 0.1 | 12-18-26 18:36 | Claude (design session) | First version: the problem, the facts, where we stopped. |
