# 145 — A tool for creating and editing training courses

Last Updated: 12-18-26 18:40 · Revision 0.1 — change log at the end.

## Where we stopped

- **Question last asked (12-18-26):** who creates and edits courses — Doug only, a trainer team, or each chapter's own staff for its own chapter.
- **Decided:** nothing yet.
- **Open:** who authors (kickoff item 1); where a course lives (2); what the editor edits (3); keeping the writing standard (4); drafts, review, publishing and who approves a significant revision (5).
- **Next question:** the answer to the question above decides whether the tool is a screen in the applications or a tool on Doug's desktop computer.

## The problem, in Doug's words

Doug, 12-18-26: "I need to start a new topic: designing a tool that can be used for creating and editing training classes."

"Class" is written here as **course**, the word the applications and `training-courses.md` use (to be confirmed with Doug).

## The facts

Each verified by reading the file named, 12-18-26, unless marked inferred.

- A course is a folder `training/<folder>/` holding `course.yaml` (id, title, minutes, markdown, applications, onboarding, guides, summary, teams) and one Markdown document. Verified: `training/ambassador-course/`, `training/CLAUDE.md` revision 2.8.
- The course's revision is read from the Markdown's "Last Updated" line, never written in `course.yaml`. Verified: comment in `training/ambassador-course/course.yaml`.
- The Markdown carries placeholders the application fills: `{{signin:<role>}}`, `{{training_url}}`, `{{abbr}}`. Verified: `training/ambassador-course/ambassador-demo.md`.
- `courses/catalog.py` reads every `training/*/course.yaml` once per process; `tests/test_course_governance.py` refuses a course without `summary:` or `teams:`, or with a team that opens none of its applications. Verified: `training/CLAUDE.md`.
- Today a new or changed course needs a developer session, a commit and a release, which puts it on every system, the chapters included. Verified by the coordinator (kickoff).

## Options

(to come)

## Rulings

(none yet)

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-18-26 18:40 | Claude (design session) | First version: the problem, the facts, where we stopped. |
