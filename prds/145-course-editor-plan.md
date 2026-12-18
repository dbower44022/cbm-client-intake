# 145 — A tool for creating and editing training courses

Last Updated: 12-18-26 18:53 · Revision 0.9 — change log at the end.

**Status:** draft for Doug's review. Every ruling is made; the design and the tasks below await his approval.

## Where we stopped

- **Question last asked (12-18-26):** Doug's review of the whole plan, chiefly the section *Decided by the session* and the *Tasks for the coordinator*.
- **Decided:** CE1 to CE8, and the decisions the session made and announced.
- **Open:** nothing but Doug's review.
- **Next step:** on approval, remove this section, set the status line to approved, commit, and tell Doug "145 is ready".

## The problem, in Doug's words

Doug, 12-18-26: "I need to start a new topic: designing a tool that can be used for creating and editing training classes."

"Class" is written here as **course**, the word the applications and `training-courses.md` use. Doug did not object when the session named the reading (12-18-26).

## The facts

Each verified by reading the file named, 12-18-26, unless marked inferred.

- A course is a folder `training/<folder>/` holding `course.yaml` (id, title, minutes, markdown, applications, onboarding, guides, summary, teams) and one Markdown document. Verified: `training/ambassador-course/`, `training/CLAUDE.md` revision 2.8.
- The course's revision is read from the Markdown's "Last Updated" line, never written in `course.yaml`. Verified: comment in `training/ambassador-course/course.yaml`.
- The Markdown carries tokens each system fills in: `{{signin:<role>}}`, `{{training_url}}`, `{{training_crm_url}}`, `{{app_url}}`, `{{abbr}}`, `{{org}}`. One Markdown text therefore serves every chapter with that chapter's own sign-ins and address. Verified: `courses/render.py` docstring and `app_sub`; `training/ambassador-course/ambassador-demo.md`.
- `courses/catalog.py` reads every `training/*/course.yaml` once per process; `tests/test_course_governance.py` refuses a course without `summary:` or `teams:`, or with a team that opens none of its applications. Verified: `training/CLAUDE.md`.
- `courses/render.py` is the one reader of a course's Markdown, used by the course page and by `scripts/build_runbook.py`, and its shape is fixed: `## N. Section`, `### N.M Step`, the five lines Where / Action / You should see / If not / What it does, fenced copy boxes, a `**Checkpoint:**` line ending a section, and `## Change log`. Only bold, italic and code are kept; there is no picture. Verified: its docstring; a search for "image", "screenshot" and "png" in it and in `training/CLAUDE.md` found nothing.
- A trainee's tick is saved under the step's number (`3.2`) and a checkpoint answer under `cp-<section number>` (`render.step_key`, `checkpoint_key`). A minor revision keeps ticks; a significant one clears them. So a minor revision that inserts or moves a step today moves every later tick onto the wrong step, and `training/CLAUDE.md` tells a writer to make a renumbering significant. Verified: `courses/render.py`; `training-courses.md` line 61; `training/CLAUDE.md` § The Markdown.
- Revision rule: a whole-number change (1.2 to 2.0) is significant and asks everyone to retake; a change after the point is minor; below 1.0 is a draft that records completion and never reminds. The writer decides which and says why in the change log; "the review before commit checks the judgement". Verified: `training-courses.md` lines 16 and 171; `training/CLAUDE.md` § Revisions.
- Course exercises run on the **training system**, the Association's today, which tracks `main`; each system's *Training system address* setting names it. One course, User Administration's, runs on the trainee's own chapter instead (`{{app_url}}`). Chapters run the weekly `release`. Verified: `training-courses.md` lines 18 and 178; root `CLAUDE.md` § Deployment.
- The central system (`bma-central`, no CRM) takes requests from every enrolled chapter over the chapter API, one token per chapter, at API version 1.4, and signs people in through their own chapter's application (CS7). Its roles are Administrator, Support team and Committee (`central/access.py` `ROLES`, CS14), granted on its People page. Verified: `central/CLAUDE.md`, `central/access.py`, `central/contract.py`.
- A chapter reaches the central system only when `CENTRAL_REPORTING` is on and it is enrolled at `CENTRAL_SERVICES_URL`; the worker checks in every minute. The Association's test application is its own test central system. Verified: `reporting/CLAUDE.md`, `central/CLAUDE.md`, `DEPLOYMENT.md` § The production central system.
- Two test courses, `reminder-test` and `onboarding-test`, are used by the test suite (`tests/test_courses.py`, `tests/test_courses_onboarding.py`) and must be hidden everywhere but the training system. Verified: those tests; `training-courses.md` line 179.
- The training help agent (`courses/helpagent.py`) calls Claude with the course and its guides (repository files), under a monthly budget and a per-answer cost ceiling, with the chapter's own `ANTHROPIC_API_KEY`. Verified: its docstring.
- Today a new or changed course needs a developer session, a commit and a release, which puts it on every system, the chapters included. Verified by the coordinator (kickoff).

## Options considered

Each question, the options put to Doug, and the one he chose. The benefit and weakness of each are in the ruling's record of what was rejected and why.

1. Who edits: Doug only, with Claude (a desktop tool); a trainer team on a screen, one copy for every chapter; each chapter's own staff for its own chapter. Chosen: a trainer team (CE1).
2. Where a course lives: the repository, written by the screen; the central system; both side by side. Chosen: the central system (CE2).
3. How a step is written: a form per step; a Markdown text box with a preview; both. Chosen: a form (CE3).
4. Publishing: the trainer publishes everything; every change reviewed; minor direct, significant approved. Chosen: minor direct, significant approved (CE4).
5. Which revision a chapter shows: the latest everywhere; the newest a chapter's release supports. Chosen: the latest (CE5).
6. The repository's folders: deleted; kept frozen; refreshed from central at each release. Chosen: refreshed (CE6).
7. The writing standard: save-time checks; plus a Claude review on request; plus a required review. Chosen: on request (CE7).
8. Pictures: none; one per step; anywhere. Chosen: one per step (CE8).

## Rulings

- **CE1 — a trainer team edits courses on a screen; one copy serves every chapter.** Doug, 12-18-26: "2". Rejected: Doug only, with Claude on his desktop computer (nobody else can write a course; every change waits for a release); each chapter's own staff for its own chapter (courses drift apart; the largest build).
- **CE2 — the central system holds the courses.** Trainers edit there, signed in through their own chapter, under a new Trainer role; each chapter fetches published courses over the chapter API and keeps its own copy; today's repository courses are copied in once as the starting set. Doug, 12-18-26: "2". Cost accepted: the central system keeps each course's revisions and change log, and the governance test's checks move into the editor. Rejected: the screen commits to the repository (changes still wait for a release; the application would write to GitHub, against the coordinator-only rule); repository and central side by side (two kinds of course; trainers could not edit the existing dozen).
- **CE3 — a form for each step.** Step cards with one box for each of the five lines, "Add a copy box", a Checkpoint box ending each section, and plain text areas for the free sections (*Before you start*, *For the trainer*); the editor saves the layout `courses/render.py` reads and renumbers on a move. Doug, 12-18-26: "1". Rejected: a Markdown text box with a preview (trainers learn the layout; mistakes caught only at save); both (two views to build and keep in step).
- **CE4 — minor revisions publish directly; significant ones need a second person.** Every change starts as a draft seen only by trainers. The trainer publishes a minor revision alone; a significant revision, and a new course reaching 1.0, waits for a second person's approval. The editor warns when steps are added or removed under a minor revision. Doug, 12-18-26: "3". Rejected: the trainer publishes everything alone (one person can send a retake to every member unread); every change reviewed (a typo waits for a reviewer).
- **CE5 — one revision everywhere, the latest.** Trainers write each course to match the training system, and every chapter shows the newest published revision. The editor marks a course that runs on the trainee's own chapter (`{{app_url}}`), so its trainer publishes after the release that changes its screens. Doug, 12-18-26: "1". Rejected: each revision names the lowest release it needs (trainers would track release numbers; it matches the wrong system for courses run on the training system).
- **CE6 — the repository receives a copy of what is published.** At each release the coordinator runs a script that writes the central system's published courses into `training/`. A system with no central connection shows that copy; a connected system shows the central copy. Git keeps one history entry per release. Doug, 12-18-26: "3". Rejected: delete the folders after the copy-in (a local copy and dev show no real course; history leaves git); keep them as a frozen starting set (stale from the first edit, silently).
- **CE7 — save-time checks, plus a Claude review on request.** The editor's checks at save are mechanical: every line filled, one entry per copy box, tokens spelled as the reader knows them, every team named opens one of the course's applications. A "Review this draft" button sends the draft, the writing standard and the course's guides to Claude, whose notes appear beside each step for the trainer to accept or ignore. The central system holds its own Claude key and monthly budget. The approver of a significant revision sees whether the latest draft was reviewed. Doug, 12-18-26: "2". Rejected: checks only (wrong screen names reach trainees); a required review before every publish (spend and a wait on every one-word fix).
- **CE8 — one optional picture per step, under *You should see*.** The trainer uploads it in the step card; the central system stores it, and chapters fetch it with the course. Doug, 12-18-26: "2". Cost accepted: the reader, the course page, the chapter copy and the repository copy all carry pictures; pictures go out of date with the screens unnoticed; screenshots must come from the training system only. Rejected: no pictures (the session's recommendation); pictures anywhere in the text.

### Decided by the session (one viable option, or detail that follows from a ruling)

Announced to Doug in the conversation or in this plan's review; each stands unless he reopens it.

- **D1 — each step and checkpoint carries a stable hidden key.** A trainee's tick, checkpoint answer and help question are saved under it, and it does not change when the step is renumbered or retitled. Courses copied in from the repository take their current numbers as their keys (`3.2`, `cp-3`), so progress already saved still matches. A new step's key is made by the editor and never reused. In the Markdown the key rides on the step's heading as a trailing marker the reader strips from the title, written only where the key differs from the number. Reason: CE3 renumbers on a move.
- **D2 — two new central roles beside CS14's**: *Trainer* (creates courses, edits drafts, publishes minor revisions, asks for approval) and *Course approver* (approves or returns a significant revision, a first 1.0, a change to the onboarding choice, and a retirement). Both are granted on the central People page by a central Administrator, as CS14's roles are, and recorded in the central history. The approver must be someone other than the draft's author; holding Administrator alone does not approve.
- **D3 — one draft per course at a time.** Any trainer may open and edit it; a save names the version it was based on, and a save over a newer one is refused with the name of whoever saved it and when, never overwriting (the pattern of the artifact server's `base_version`). Every save is kept, so a draft can be compared with the published revision.
- **D4 — what the editor edits.** The course details: title, minutes, summary, applications (picked from the applications by their on-screen names, `portal/router.py` `ROUTE_TITLES`), teams (picked from the team names, checked as the governance test does), guides (picked from the repository's guide files, which the central system carries because it runs the same code), the onboarding choice, and the course's id (set once at creation, lower case, digits and hyphens, never changed). The body: the intro, the free sections, sections, steps, copy boxes, checkpoints and pictures. The revision is not typed: the trainer chooses *minor* or *significant* at publish, and the editor writes the next number and the change log row, whose Change text the trainer writes for the trainee.
- **D5 — tokens are chosen, not typed.** An *Insert* menu in each box offers the training system's address, this chapter's address, the organisation's name and abbreviation, and *A training sign-in*, which lists the role names the courses already use and accepts a new one with a warning that every chapter's *Training sign-ins* setting must gain it.
- **D6 — the preview** shows the course as a member sees it, through the same reader, with the tokens shown as words ("the Mentor sign-in", "the training system's address"), because the central system holds no chapter's sign-ins. It is available on every draft and on every published revision.
- **D7 — the checks at save (CE7)** are those of `tests/test_course_governance.py` plus the reader's own shape: required summary and teams; no team mismatch; every step has the five lines; one entry per copy box; a checkpoint worded for typing is not checkable and is left to the review; a picture has its description (alt text) filled. A failed check is a message beside the box, and the draft is still saved; only *Publish* and *Ask for approval* refuse, in words saying what is missing (never a greyed-out button).
- **D8 — pictures (CE8)**: PNG or JPEG, at most 2 MB, one per step, with a required description that is shown to screen readers and to the help agent. In the Markdown, a `- **Picture:**` line under *You should see*, naming a file in the course folder's `pictures/`. The Claude runbook page (`scripts/build_runbook.py`) shows the description in place of the picture.
- **D9 — how a chapter gets courses.** The worker asks the central system on its check-in for the published set's version, and fetches only when it changed. The chapter keeps the published courses and pictures in its own database and serves from there; if the central system cannot be reached, it keeps serving what it has. A chapter with no central connection serves the repository copy (CE6). A chapter's *Hidden training courses* setting still hides a course there. The two test courses stay in the repository as test material only: never copied into the central system, never overwritten by the write-back.
- **D10 — retiring a course.** A trainer asks; a Course approver approves. A retired course leaves every chapter's Training center on the next fetch; completions and answers already recorded in each chapter stay, as they do for a hidden course. Nothing is ever deleted in the central system.
- **D11 — the Claude review (CE7)** follows `courses/helpagent.py`'s pattern: one call per press, a cost ceiling per review, a monthly budget, the central system's own key. Without a key or over budget, the button stays live and says why. The notes are kept with the draft version they were made on, and the approval screen says whether the version being approved was reviewed.
- **D12 — the central API rises to 1.5** for the course endpoints; a chapter that does not offer 1.5 keeps serving its repository copy.

## The chosen design

**Trainers** are members of any enrolled chapter given the *Trainer* role on the central system's People page. They open *Central services* from their own chapter's home page (CS7) and find a **Courses** tab there.

**The Courses tab** lists every course: title, revision, status (*Published*, *Draft open*, *Waiting for approval*, *Retired*), last published, and who last edited. **New course** asks for the id and title and opens the editor at revision 0.1.

**The editor** has the course details at the top (D4), then the body as a column of cards: the intro and free sections as text areas; each section with its steps as cards holding the five lines, the copy boxes, the optional picture and, on the section's last step, the checkpoint. Cards are added, moved and removed with buttons; the numbers follow. Each box has the *Insert* menu (D5). Checks show beside the box at save (D7). Buttons at the side: *Save*, *Preview* (D6), *Review this draft* (CE7, D11), and *Publish*, which asks *minor* or *significant* and the change log text. A minor revision publishes at once, with a warning first if steps were added or removed (CE4). A significant revision, a first 1.0 or a change of the onboarding choice goes to *Waiting for approval* instead.

**The approval screen** is for Course approvers: what changed since the published revision, section by section; whether the version was reviewed and the notes; *Approve and publish* or *Return to the trainer*, with a reason. Every action is in the central history.

**Publishing** makes the revision the live one. Each chapter's worker sees the new version at its next check-in (within five minutes) and fetches the courses and pictures (D9). From there the chapter's Training center, reminders, report and help agent work exactly as today, with ticks kept under the stable keys (D1). A significant revision makes the course due again, as today.

**At each release** the coordinator runs the write-back script, which reads the published courses from the production central system and writes them into `training/` as folders the reader and the governance test already understand, pictures included. The commit carries the courses' own change log rows (CE6).

## What is deliberately left out

- Chapter-specific courses or a chapter's own version of a course (CE1 option 3).
- Showing a chapter an older revision to match its release (CE5 option 2).
- Pictures anywhere but one per step under *You should see* (CE8 option 3); video.
- Editing the course text as Markdown on the screen (CE3 option 2).
- Editing the application guides the help agent reads; they stay repository files.
- A per-chapter list of training sign-ins on the central system: the sign-ins stay each chapter's setting.
- Marking checkpoint answers: they are stored, never marked (TR1), as today.

## Tasks for the coordinator

1. **Name:** `stable-keys` (branch `feat/145-course-editor-stable-keys`)
   - **What it delivers:** a step and a checkpoint can carry a key that is not its number, and ticks, answers and help questions are saved under it. No member sees a change: every existing course keeps its number as its key.
   - **Touches:** `courses/render.py` (`step_key`, `checkpoint_key`, heading marker), `training/CLAUDE.md` (§ The Markdown), `tests/test_courses.py`.
   - **Depends on:** nothing.
   - **Switch:** none needed: with no marker in any course, every key equals today's number, so behaviour is unchanged. Undone by a revert.
   - **Changes to a chapter's system:** none.
   - **Checks:** tests that a step with a marker saves under the marker and shows no marker in its title; that every course in `training/` gives the same keys as before (a snapshot of today's keys). Live on the Association's system: a course part way through keeps its ticks after the release.
   - **Stop for Doug:** no stop.

2. **Name:** `pictures` (branch `feat/145-course-editor-pictures`)
   - **What it delivers:** a step may show one picture under *You should see*, with its description; the course page shows it, the runbook page shows the description.
   - **Touches:** `courses/render.py` (the `- **Picture:**` line), `courses/router.py` (serving a course folder's `pictures/`), `courses/frontend/` (the picture's place and style, to `UI-STANDARDS.md`), `scripts/build_runbook.py`, `training/CLAUDE.md`, `tests/test_courses.py`.
   - **Depends on:** 1 (both change `courses/render.py`).
   - **Switch:** none needed: no course has a picture until one is added. Undone by a revert.
   - **Changes to a chapter's system:** none.
   - **Checks:** tests for the reader, the missing-file case (the description shows in place) and the description being required. Live on the Association's system: a test course with one picture, shown in a member's view.
   - **Stop for Doug:** the course page with a picture, on a local copy.

3. **Name:** `central-store` (branch `feat/145-course-editor-central-store`)
   - **What it delivers:** the central system holds courses, revisions, drafts, pictures and the two new roles, and offers the published set to chapters at API 1.5. An administrator can grant *Trainer* and *Course approver* on the People page. A one-time import copies today's repository courses in (not the two test courses).
   - **Touches:** `central/access.py` (roles), a new `central/courses/` package (store, service, the chapter endpoint), `central/contract.py` (API 1.5), `central/router.py` (mounting), `central/frontend/app.js` and `index.html` (the People page's role choices only), a new alembic revision, `scripts/import_courses_to_central.py`, `central/CLAUDE.md`, tests.
   - **Depends on:** 1 and 2 (the import writes keys and pictures).
   - **Switch:** `CENTRAL_COURSES`, off by default, read per request; off, the course endpoints answer 404 and the roles are not offered.
   - **Changes to a chapter's system:** on the Association's test central system, then the production central system (`bma-central`): switch on `CENTRAL_COURSES` and run the import script on the console, dry run first. Plan file to write: `prds/145-course-editor-central-rollout.md`. Each needs Doug's go.
   - **Checks:** tests for the store, the roles, the endpoint's version and the import (round trip: the imported course read back gives the repository text). Live on the Association's test central system: the import's count matches `training/`, and the endpoint answers an enrolled chapter.
   - **Stop for Doug:** no stop.

4. **Name:** `chapter-fetch` (branch `feat/145-course-editor-chapter-fetch`)
   - **What it delivers:** a chapter serves the central system's published courses and pictures, kept in its own database, and falls back to the repository copy when it has no central connection or the central system offers no 1.5.
   - **Touches:** `reporting/service.py` (the check-in asks for the course set's version), a new `courses/sync.py`, `courses/catalog.py` (the source of courses), `courses/store.py` (the fetched copies), a new alembic revision, `core/config.py` and the setup fixture (the switch), `training/CLAUDE.md` (§ Courses served by the application), tests.
   - **Depends on:** 3.
   - **Switch:** `COURSES_FROM_CENTRAL`, off by default, read per request; off, the chapter serves the repository copy exactly as today.
   - **Changes to a chapter's system:** on the Association's system, switch on `COURSES_FROM_CENTRAL` in System Settings. Later, each chapter the same way, one at a time. Plan file: `prds/145-course-editor-central-rollout.md`. Each needs Doug's go.
   - **Checks:** tests for the fetch, the unchanged-version skip, the unreachable case and the fallback. Live on the Association's system: the Training center lists the same courses with the switch on as off, and a trainee's ticks survive the switch.
   - **Stop for Doug:** no stop.

5. **Name:** `editor` (branch `feat/145-course-editor-editor`)
   - **What it delivers:** a Trainer creates and edits a course on the central system's Courses tab, previews it, publishes a minor revision, and asks for approval of a significant one; a Course approver approves or returns it; a retirement is asked and approved.
   - **Touches:** `central/courses/` (editor service and router), new `central/frontend/courses.js` and its styles, `central/frontend/index.html` (the tab), `central/CLAUDE.md`, tests. Uses `courses/render.py` read-only for the preview.
   - **Depends on:** 3 (and 1, 2 through it).
   - **Switch:** `CENTRAL_COURSES` (task 3).
   - **Changes to a chapter's system:** none beyond task 3's.
   - **Checks:** tests for the checks at save (D7), the conflict refusal (D3), the minor publish, the approval path, the approver not being the author, and the warning on added or removed steps. Live on the Association's test central system, as a real Trainer and a real Course approver (non-administrators): create a course, publish 0.2, ask for 1.0, approve it, and see it on the Association's Training center within five minutes.
   - **Stop for Doug:** the editor and the approval screen, on the Association's test central system.

6. **Name:** `review` (branch `feat/145-course-editor-review`)
   - **What it delivers:** *Review this draft* returns Claude's notes beside each step; the approval screen says whether the version was reviewed.
   - **Touches:** new `central/courses/review.py`, `central/frontend/courses.js` (the notes), `core/config.py` and the setup fixture (the key, the monthly budget, the cost ceiling), tests.
   - **Depends on:** 5.
   - **Switch:** the button explains itself without a key; `COURSE_REVIEW_MONTHLY_BUDGET` of 0 turns it off.
   - **Changes to a chapter's system:** on the production central system, the Claude key and budget in System Settings. Needs Doug's go.
   - **Checks:** tests with a fake client: the notes' placement, the budget refusal, no sign-in password in what is sent. Live on the Association's test central system: a review of the Ambassador course returns notes.
   - **Stop for Doug:** the notes on one real course, on the Association's test central system.

7. **Name:** `write-back` (branch `feat/145-course-editor-write-back`)
   - **What it delivers:** at each release, the published courses are written into `training/`, so git holds them and unconnected systems serve them (CE6).
   - **Touches:** new `scripts/export_courses_from_central.py`, `tests/test_course_governance.py` (if the exported shape needs it), `training/CLAUDE.md` (a note that `training/` course folders are written by the script, not by hand). The coordinator adds the release step to `coordination/coordinator.md` itself.
   - **Depends on:** 3. May run beside 5 and 6: it touches none of their files.
   - **Switch:** none: a script run by hand; not running it leaves the repository as it was.
   - **Changes to a chapter's system:** none (it reads the central system).
   - **Checks:** tests that the export of an imported course gives the repository's text back, and that the two test courses are never touched. Live: one run against the Association's test central system, with the diff reviewed.
   - **Stop for Doug:** no stop.

8. **Name:** `guides` (branch `feat/145-course-editor-guides`)
   - **What it delivers:** a trainer's guide to the editor and approval (`course-editor-guide.md`), and `training-courses.md` Part 2 and Part 3 rewritten for courses that come from the central system.
   - **Touches:** new `course-editor-guide.md`, `training-courses.md`, `DOCUMENTATION-INDEX.md`.
   - **Depends on:** 5, 6 and 7.
   - **Switch:** none: documents.
   - **Changes to a chapter's system:** none.
   - **Checks:** a tester walks the guide on the Association's test central system.
   - **Stop for Doug:** the two guides, before publishing.

**Check of this section** (design-session.md): every ruling is carried — CE1 and CE2 by 3, 4 and 5; CE3 by 5; CE4 by 5; CE5 by 5 (the `{{app_url}}` mark); CE6 by 7; CE7 by 6; CE8 by 2 and 5. Tasks that may run side by side (5 and 7, 6 and 7) touch different files. Every change to a system is named, with its plan file. Every task says how it is switched off or undone.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.9 | 12-18-26 18:53 | Claude (design session) | CE8; the session's decisions D1 to D12; the options, the chosen design, what is left out, and the tasks for the coordinator. Draft for Doug's review. |
| 0.8 | 12-18-26 18:50 | Claude (design session) | CE7. |
| 0.7 | 12-18-26 18:48 | Claude (design session) | CE6; help agent and renumbering facts. |
| 0.6 | 12-18-26 18:48 | Claude (design session) | CE5; central connection and test-course facts. |
| 0.5 | 12-18-26 18:43 | Claude (design session) | CE4; the two central roles; training system facts. |
| 0.4 | 12-18-26 18:40 | Claude (design session) | CE3; stable step keys; progress-key and revision facts. |
| 0.3 | 12-18-26 18:39 | Claude (design session) | CE2; the reader's fixed shape; times corrected to the machine clock. |
| 0.2 | 12-18-26 18:38 | Claude (design session) | CE1; central system facts. |
| 0.1 | 12-18-26 18:36 | Claude (design session) | First version: the problem, the facts, where we stopped. |
