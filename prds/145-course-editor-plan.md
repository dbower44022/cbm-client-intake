# 145 — A tool for creating and editing training courses

Last Updated: 12-18-26 18:50 · Revision 0.8 — change log at the end.

## Where we stopped

- **Question last asked (12-18-26):** whether a step may carry a picture (a screenshot), which today's reader does not allow.
- **Decided:** CE1, a trainer team edits on a screen, one copy for every chapter; CE2, the central system holds the courses and chapters fetch them; CE3, a form for each step; CE4, minor revisions publish directly, significant ones need a second person; CE5, one revision everywhere, the latest, written to match the training system; CE6, the repository receives a copy of what is published at each release; CE7, save-time checks plus a Claude review on request. Decided by the session and announced: stable hidden step keys; the Trainer and Course approver roles (below).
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
- Course exercises run on the **training system**, the Association's today, which tracks `main`; each system's *Training system address* setting names it (`{{training_url}}`). One course, User Administration's, runs on the trainee's own chapter instead (`{{app_url}}`). Chapters run the weekly `release`. Verified: `training-courses.md` lines 18 and 178; `courses/render.py` docstring; root `CLAUDE.md` § Deployment.
- A chapter reaches the central system only when `CENTRAL_REPORTING` is on and it is enrolled at `CENTRAL_SERVICES_URL`; the worker checks in every minute. The Association's test application is its own test central system. Verified: `reporting/CLAUDE.md`, `central/CLAUDE.md`, `DEPLOYMENT.md` § The production central system.
- Two test courses, `reminder-test` and `onboarding-test`, are used by the test suite (`tests/test_courses.py`, `tests/test_courses_onboarding.py`) and must be hidden everywhere but the training system. Verified: those tests; `training-courses.md` line 179.
- The training help agent (`courses/helpagent.py`) already calls Claude with the course and its guides, under a monthly budget and a per-answer cost ceiling, with the chapter's own `ANTHROPIC_API_KEY`. Verified: its docstring.
- Today a renumbered step loses the ticks of trainees part way through, so `training/CLAUDE.md` tells a writer to make a renumbering a significant revision; "the review before commit checks the judgement" of minor against significant. Verified: `training/CLAUDE.md` § The Markdown and § Revisions.
- Today a new or changed course needs a developer session, a commit and a release, which puts it on every system, the chapters included. Verified by the coordinator (kickoff).

## Options

(to come)

## Rulings

- **CE1 — a trainer team edits courses on a screen; one copy serves every chapter.** Doug, 12-18-26, chose option 2: "2". Rejected: Doug only, with Claude on his desktop computer (option 1); each chapter's own staff for its own chapter (option 3).
- **CE2 — the central system holds the courses.** Trainers edit there, signed in through their own chapter, under a new Trainer role; each chapter fetches published courses over the chapter API and keeps its own copy; today's repository courses are copied in once as the starting set. Doug, 12-18-26: "2". Cost accepted: the central system keeps each course's revisions and change log, and the governance test's checks move into the editor. Rejected: the screen commits to the repository (option 1); repository and central side by side (option 3).
- **CE3 — a form for each step.** Step cards with one box for each of the five lines, "Add a copy box", a Checkpoint box ending each section, and plain text areas for the free sections (*Before you start*, *For the trainer*); the editor saves the layout `courses/render.py` reads and renumbers on a move. Doug, 12-18-26: "1". Rejected: a Markdown text box with a preview (option 2); both (option 3).

- **CE4 — minor revisions publish directly; significant ones need a second person.** Every change starts as a draft seen only by trainers. The trainer publishes a minor revision alone; a significant revision, and a new course reaching 1.0, waits for a second person's approval. The editor warns when steps are added or removed under a minor revision. Doug, 12-18-26: "3". Rejected: the trainer publishes everything alone (option 1); every change reviewed (option 2).

- **CE5 — one revision everywhere, the latest.** Trainers write each course to match the training system, and every chapter shows the newest published revision. The editor marks a course that runs on the trainee's own chapter (`{{app_url}}`), so its trainer publishes after the release that changes its screens. Doug, 12-18-26: "1". Rejected: each revision names the lowest release it needs (option 2).

- **CE6 — the repository receives a copy of what is published.** At each release the coordinator runs a script that writes the central system's published courses into `training/`. A system with no central connection shows that copy; a connected system shows the central copy. Git keeps one history entry per release. Doug, 12-18-26: "3". Rejected: delete the folders after the copy-in (option 1); keep them as a frozen starting set (option 2).

- **CE7 — save-time checks, plus a Claude review on request.** The editor's checks at save are mechanical: every line filled, one entry per copy box, tokens spelled as the reader knows them, every team named opens one of the course's applications. A "Review this draft" button sends the draft, the writing standard and the course's guides to Claude, whose notes appear beside each step for the trainer to accept or ignore. The central system holds its own Claude key and monthly budget. The approver of a significant revision sees whether the latest draft was reviewed. Doug, 12-18-26: "2". Rejected: checks only (option 1); a required review before every publish (option 3).

### Decided by the session (one viable option; announced to Doug)

- **Each step and checkpoint carries a stable hidden key** that does not change when the step is renumbered or retitled, and a trainee's tick and answer are saved under it. Reason: CE3 renumbers on a move, and today's number-keyed ticks would then land on the wrong step after a minor revision. Courses copied in from the repository take their current numbers as their keys, so progress already saved still matches.
- **Two new central roles beside CS14's**: *Trainer* (edits drafts, publishes minor revisions) and *Course approver* (approves a significant revision or a first 1.0). Both are granted on the central People page by a central Administrator, as CS14's roles are. The approver must be someone other than the draft's author; holding Administrator alone does not approve.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.8 | 12-18-26 18:50 | Claude (design session) | CE7. |
| 0.7 | 12-18-26 18:48 | Claude (design session) | CE6; help agent and renumbering facts. |
| 0.6 | 12-18-26 18:48 | Claude (design session) | CE5; central connection and test-course facts. |
| 0.5 | 12-18-26 18:43 | Claude (design session) | CE4; the two central roles; training system facts. |
| 0.4 | 12-18-26 18:40 | Claude (design session) | CE3; stable step keys; progress-key and revision facts. |
| 0.3 | 12-18-26 18:39 | Claude (design session) | CE2; the reader's fixed shape; times corrected to the machine clock. |
| 0.2 | 12-18-26 18:38 | Claude (design session) | CE1; central system facts. |
| 0.1 | 12-18-26 18:36 | Claude (design session) | First version: the problem, the facts, where we stopped. |
