# Kickoff · 145 — A tool for creating and editing training courses

Last Updated: 12-18-26 19:10 · Revision 0.1 — change log at the end.

## The line Doug types into a new session

Role: design session. Topic: 145-course-editor. Read coordination/design-session.md, then /home/doug/Dropbox/Projects/cbm-client-intake/coordination/kickoff/145-course-editor.md, and begin.

## The problem, in Doug's words

Doug, 12-18-26: "I need to start a new topic: designing a tool that can be used for creating and editing training classes."

On this page "class" is written as **course**, the word the applications and `training-courses.md` use. A "training session" is never used, because a session in this application is a mentoring meeting (`CSession`). The design session confirms with Doug that "class" means a course.

## What is known, and how each fact was verified

The coordinator verified each of these by reading the file named, 12-18-26.

- **A course is a folder of files in the repository today**, not a record anyone edits on a screen. Each course is `training/<course-name>/` holding `course.yaml` and its Markdown document. Examples are `training/ambassador-course/course.yaml` and `ambassador-demo.md`, and there are about a dozen such folders. The standard a course is written to is `training/CLAUDE.md` (revision 2.8).
- **The applications read those files and present them** through the `courses/` package (`catalog.py`, `render.py`, `service.py`, `store.py`, `router.py`). The Training center at `/courses/` lists every course a member may take. It records steps, checkpoints, attempts and completions in the application's database. The members' guide is `training-courses.md` (revision 3.2), which defines course, step, checkpoint, revision (significant and minor), due, training system and training sign-ins.
- **So creating or changing a course today needs a developer session**: the Markdown and YAML are edited, committed and released. That release is what puts the change on every system, the chapters included.
- **Related work:** topic 138, the trainer's guide (draft approved, waiting on topic 142). The Training center's design records: `prds/training-center-plan.md` and `prds/training-center-grid-plan.md`, rulings TC1 and TC2.

## What to analyse with Doug

1. Who authors and edits courses: Doug only, chapter staff, or a trainer role. This decides whether the tool is a screen in the applications or a tool on Doug's desktop computer.
2. Where a course lives once it can be edited on a screen. In the repository, released like code, it is the same everywhere. In each system's database it can differ per chapter. The cost of each is how a change reaches the chapters and how the revision rule (significant against minor, retakes) still holds.
3. What the editor edits: steps, checkpoints, sections, sign-ins named, the teams that see a course, the revision and its change log, and a preview as a member sees it.
4. The writing standard in `training/CLAUDE.md`: how an editor keeps a course to it (exact names on screen, one action per step, the training sign-ins).
5. Drafts, review and publishing, and who approves a significant revision.

## The deliverable

A plan in `prds/145-course-editor-plan.md` ending in "Tasks for the coordinator", per `coordination/design-session.md`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-18-26 19:10 | Claude (coordinator) | First version, from Doug's request of 12-18-26. |
