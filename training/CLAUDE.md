# training/ — training material for the CBM applications

Last Updated: 12-21-26 02:31 · Revision 2.14

Detail for the training material: where a course lives, the sandbox it is
delivered on, the audiences it is written for, the names it must use, and the
standard a walkthrough is written to.

Claude Code loads this file only when a session reads or edits files in this
folder. It does **not** replace the root `CLAUDE.md` — Claude Code walks up the
tree, so a session rooted here loads both. Keep course detail here and do
not restate an application rule that already lives in the root file or in an
application folder's own `CLAUDE.md`; point at it instead.

## What this folder is

A **training course** teaches a person to use one of the staff or mentor
applications. This folder holds the courses, and the material used to deliver
training live on the sandbox. Neither is documentation of how a feature works —
that belongs with the application, in the references the root `CLAUDE.md`
lists.

**The word "programme" is not used here** (Doug, 11-04-26). The deliverable is
a **course**; the slate of public workshops and webinars that Event
Administration manages is the **workshops and webinars page**, which is what
the application itself calls it on screen.

The difference decides where a document goes:

- *How does the held-company control behave?* → `submission-admin.md`, an
  application guide.
- *What do I put in front of a room of new Client Administration staff for
  forty minutes, and what do they click?* → a course here.

## One folder per course

`training/<course-name>/`, named for its audience and its purpose, holding
that course's own documents. A course is a deliverable in its own right,
so it carries revision control and a change log like every other document.

Three training documents live in this folder beside the courses:

- `association-training-guide.md` — the trainer's guide for the Business
  Mentors Association's training system: training by role, one
  demonstration (one client's journey), the reset. Draft (topic 138,
  `prds/138-trainers-guide-plan.md`); to be published beside
  `training-guide.md`, which it replaces when crm-test is shut down. Its
  section 4 (and step 2.3) give each training person's sign-in address
  (Doug, 12-15-26), between two `sign-in addresses` marker comments that the
  publishing step leaves out unless Doug rules otherwise; never a password.
- `training-guide.md` — what to do when delivering a session on crm-test:
  the per-audience walkthroughs, the ground rules, the reset. Published to the
  docs site; retired when crm-test is shut down (ruling TG7).
- `demo-records.md` — the data reference behind it: which record to open for
  each user type, and what is on each of its tabs. Not published.

They were moved here from the repository root on 10-30-26 (Doug's ruling), and
every reference to them now carries the `training/` path — `publish_docs.py` and
its test, `scripts/sandbox/enrich_training_data.py`, the root `CLAUDE.md`,
`OPEN-ITEMS.md`, `SANDBOX-RESET.md` and the chapter deployment guide's training
method. `CHANGELOG.md` deliberately keeps the old paths, because it is history.

Treat them as the sandbox training material, not as the template for a
course: they are two documents covering nine audiences on one sandbox, which is
where the existing training started, not where a course has to end up.

## Courses served by the application

A course is served inside the application at `/courses/{id}`, behind
`TRAINING_COURSES`, with each person's ticks, checkpoint answers and
completion recorded (the training application, `prds/training-app-plan.md`,
phases 1 to 5, v0.362.0 to v0.366.9). The staff guide to taking courses, the
report and the settings is `training-courses.md` at the repository root; the
trainer's guide to writing and publishing a course in the central system's
course editor is `course-editor-guide.md`, beside it. This section is for the
course writer.

### Course folders are written by the script, not by hand

Once the central system holds the courses (topic 145, CE2), a course is
edited there, on its Courses tab, and nowhere else. At each release the
coordinator runs `scripts/export_courses_from_central.py` (dry run, then
`--write`), which writes every published course into its folder here,
`course.yaml`, Markdown and `pictures/`, byte for byte, over the chapter
API (CE6). An edit made by hand in a course folder is overwritten at the
next release; a folder the central system does not publish is named and
left for the coordinator. The two test courses are the exception: they
are never written by the script and are still edited here.

### The folder: two files

`training/<folder>/` holds the course's Markdown and a `course.yaml`. The
application reads every `training/*/course.yaml` once per process
(`courses/catalog.py`); a malformed one is logged and left out, never fatal.

```yaml
id: evaluation-demo            # the address, /courses/<id>: lower case, digits, hyphens
title: Business Evaluation — the training demo
minutes: 90                    # the length shown on the list and the reminder
markdown: evaluation-demo.md   # may be left out when the folder holds one .md
applications: [assignments, mentorsessions, mentoradmin]   # routes (TR3)
onboarding: mentor             # optional; a decision, see below
guides: [business-evaluation-guide.md]   # optional; what I need help reads
summary: The whole evaluation journey, one part at a time. For Client Administration staff and mentors.   # required
teams: [Client Administration Team, Mentor Team]   # required; the jobs it is for, never access
```

**`summary:` and `teams:` are required** (rulings TCG6 and TCG7 of
`prds/training-center-grid-plan.md`): a course missing either is not served,
and `tests/test_course_governance.py` fails.

`tests/test_course_governance.py` checks four things over `training/`, and
fails on any of them:

1. every course has a non-empty `summary:`;
2. every course has a `teams:` line;
3. no team is a **mismatch**: each team named opens at least one of the
   course's applications by the default team settings
   (`portal.router.route_teams`); an application for administrators only
   counts as opened by *CRM administrators*;
4. every folder under `training/` holds a served `course.yaml`, apart from
   the folders the test lists as not courses (`prompts/`).

A chapter that renames a team in its own settings can still make a mismatch
the test cannot see. The Training center then shows the course with the
team named here, and who may take it still follows the applications.

- **`id`** must be unique and may not be `report`, `assets`, `api`, `mine`,
  `center` or `record`.
- **`applications`** are routes, not page titles. **List every application
  whose work the course teaches** (decision 6 of
  `prds/training-center-grid-plan.md`): the Training button of each opens the
  Training center filtered to that application (TCG1), and whoever can open
  one of them can take it. The Training center shows each application by its
  user-facing name (`portal/router.py`, `ROUTE_TITLES`).
  Every listed application's page must load `frontend/shared/training.js`
  and have a slot in its header; a test fails otherwise.
- **`guides`** are repository files, by their path from the repository root
  (stop 5a, 12-02-26). A guide published on the documentation site is read
  from its repository original.
- **`summary`** is one or two plain sentences: what the course teaches,
  then who it is for, written to UI-27 (*Read, write and use an email
  template in the applications. For staff who write the chapter's emails.*).
  It fills the Training center's About column and its preview pane, and the
  search reads it. `{{org}}` and `{{abbr}}` are filled in as in the title.
- **`teams`** names the jobs the course is for, by their CRM team names
  (`teams: [Marketing Admin Team]`). The Training center shows them in its
  Teams column, filters and sorts by them, and opens sorted by them (TCG5).
  It is **never who may take the course**, which still follows the
  applications (TR2), and it must not be a mismatch (above). It replaces
  the grouping of ruling TC1, whose team panels were retired (TCG2).
- **The revision is never in `course.yaml`.** It is read from the Markdown's
  `Last Updated` line only (`Revision N.M`); without one the course is left
  out.

### The Markdown

The one reader is `courses/render.py` (its docstring is the reference), used
by both the course page and `scripts/build_runbook.py`.

- `# Title`, then the `Last Updated: … · Revision N.M` line, then intro
  paragraphs.
- `## Before you start`, and any other `##` section without steps, is shown
  as text.
- `## N. Section` holds steps, each `### N.M Step title`. A step's **key**
  is what its ticks and help questions are kept under: the step number,
  unless the heading ends with a key marker, `### 3.2 Open the page {#k7}`
  (topic 145, D1). The marker is never shown; it is lower case, digits,
  dots and hyphens, at most 32 characters, and unique in the course. No
  course carries one yet, so every key is still the number, and renumbering
  steps loses the ticks of anyone part way through: make it a significant
  revision. A marker is written only where the key differs from the number,
  which the course editor does when it moves a step; never reuse one.
- In a step, the lines `- **Where:**`, `- **Action:**`, `- **You should
  see:**`, `- **If not:**` and `- **What it does:**`, written to the
  Step-by-Step Instructions standard (below). Each fenced block becomes one
  copy box, labelled by the paragraph above it.
- **One picture per step, at most**, as a line under *You should see*:
  `- **Picture:** ![The Settings tab, with Save at the foot](pictures/settings-tab.png)`
  (topic 145, CE8 and D8). The file is a PNG or JPEG in the course folder's
  `pictures/`, named in letters, digits, dots, hyphens and underscores. **The
  description is required**: it is what a screen reader says, what help
  reads, and what shows in the picture's place on the Claude page made by
  `build_runbook.py` and on the course page while the file is missing. A
  picture with no description is never shown, and
  `tests/test_courses.py` fails on it, on a second picture in one step, and
  on a named file that is not there. Take every screenshot on the training
  system, with training records only; a picture goes out of date with the
  screen unnoticed, so check them when a screen changes.
- **`**Checkpoint:** …` ends a section**, as the last paragraph of its last
  step, and is saved under `cp-<section number>`, or under the key marker
  that ends the line (`**Checkpoint:** type the score. {#cp-k9}`). **Word every checkpoint as
  something the trainee types** ("type the Status the Finance row shows"):
  the answer is stored, never marked (TR1).
- Only **bold**, *italic* and `code` are kept; everything else is escaped.
- `## Change log` is left off the page. Its table is read: the Change cell of
  the current revision's row is what a returning reminder shows, so write it
  for the trainee.

### Revisions

- **A change to N of N.M makes the course due again** for everyone who
  completed it or dismissed it, and clears ticks made against the old N
  (TR4). A change to M reaches nobody. The writer decides which and records
  why in the change log; the review before commit checks the judgement. A
  real change marked minor reaches nobody, so when in doubt it is
  significant.
- **A course at 0.x is a draft**: completion is recorded, it is listed as
  *Draft*, and it never reminds anyone. Reaching 1.0 is a significant
  revision.
- A changed course reaches every chapter with the release that carries it,
  or, where *Training courses — from the central system* is on, at the
  chapter's next check-in after it is published there (below).

### Tokens

- `{{org}}`, as on every page.
- `{{training_url}}`: the training system's address, from *Training system
  address* (`TRAINING_SYSTEM_URL`).
- `{{training_crm_url}}`: the training system's CRM, from *Training system CRM
  address* (`TRAINING_SYSTEM_CRM_URL`), for a course whose steps happen in the
  CRM itself. No course uses it since the email templates course 1.0
  (12-09-26): users never sign in to the CRM (Doug's rule, 12-08-26), and
  `tests/test_course_email_templates.py` keeps that course out of the CRM.
- `{{app_url}}`: the address of the applications serving the course
  (`APP_BASE_URL`), for a course taken on the trainee's own chapter with
  their own sign-in rather than on the training system (User
  Administration's course, 12-04-26: only a CRM administrator can open
  that page, and no training sign-in is one).
- `{{signin:<role>}}`: that role's training sign-in, from *Training sign-ins*
  (`TRAINING_SIGNINS`), whose role names must match exactly. In use:
  `Client Administration`, `Mentor`, `Mentor Administration`, `Ambassador
  program team`, `Analytics author` (the Analytics courses, 12-09-26: a member
  of the Analytics Admin Team, Mark Marketing on the Association). A new role
  needs its entry added to the setting on the training system.

**Never write the training system's address or a sign-in into a course.**
The repository is public. The page `build_runbook.py` makes prints each
sign-in as its role's name, and help is given the role's name too, so no
password reaches either.

### The two windows

**The course page stays in a normal window and every exercise sign-in in a
private window**, and the course must say so in *Before you start*. Where the
training system is the same site as the course (the Association), a browser
holds one sign-in per site for its normal windows. Stop 1 found saves going
in as the exercise login; since v0.362.2 the server refuses them (409) and
the page asks for a reload. Since v0.403.0, with `SIGNIN_GUARD` on, every
application page does the same (`core/signin_guard.py`), and the page stops
with a pop-up the moment another tab signs in or out, so a course whose
exercises run in the course's own window is stopped at once.

**A course taken as its own exercise sign-in needs one window, not two**
(the email templates course 1.0, 12-09-26): the trainee signs in once, as
the training sign-in, in a private window, and the course page and every
exercise are tabs of that window. No sign-in changes, so nothing is
stopped. Its *Before you start* must say so instead.

### What help reads, and what the writer does for it

I need help (TR11) is given the step on screen, the whole course and the
guides under `guides:`, and reads the training system's records through a
read-only API user (`courses/helpagent.py`; the user and its role are
`training-help-api-user-crm-handoff.md`). It is told the trainee's initials.
So:

- **Write steps a stranger can follow.** Help can only explain what the
  course and its guides say; an unstated assumption becomes a wrong answer.
- **List the guides of every application the course uses** under `guides:`,
  and keep those guides current: they are help's only source on how a screen
  behaves.
- **Say how the course's records are named and linked.** Engagements are
  named after the client's contact, not the business; help said one did not
  exist until v0.366.6 taught it to follow the links.
- **Have the trainee put their initials on every record they make**, so
  help, and two trainees, can tell theirs apart (plan decision 1).
- A record help needs must be one of the types in `helpagent.RECORD_TYPES`
  and readable by the *Training Help Read Role*. A course that uses another
  record type needs both widened, which is a CRM change.
- Questions and answers are kept by course, revision and step, without the
  name, and shown on the training report under their step. Many questions at
  one step mean the step needs rewriting.

### Mentor onboarding

**`onboarding: mentor` in a `course.yaml` is a decision, not a label**
(TR10, v0.365.0): completing every such course ticks *Training completed* on
the member's mentor profile, on every chapter where the course is not
hidden, and the box is never cleared. Only the test course `onboarding-test`
carries it today, and a test fails on another. Marking a real course is
Doug's decision.

### Test courses

`reminder-test` and `onboarding-test` exist for the training system only.
**List both in *Hidden training courses* (`TRAINING_HIDDEN_COURSES`) on every
other deployment before Training courses is switched on there.**
`onboarding-test` would otherwise tick a real mentor's box.

### Courses from the central system

**`COURSES_FROM_CENTRAL`** (*Training courses — from the central system*,
off by default, read per request; prds/145-course-editor-plan.md D9, D12,
CE6, task 4) makes a chapter serve the central system's published courses
instead of the ones its release carries. The rules are `courses/sync.py`;
the one place that chooses the source is `courses/catalog.catalog`.

- **The worker fetches on its check-in** (`reporting/service.run_once`):
  it asks for the published set's version (`courses_version`, API 1.5) at
  most every five minutes, and fetches the courses and the pictures it does
  not hold only when the version changed. The set is kept in this chapter's
  database (`course_copy`, `course_copy_picture`, `course_copy_state`, kept
  by the sandbox reset) and replaced whole, in one transaction. A picture is
  kept only when its bytes match its digest.
- **The copy is served** while the switch is on, the chapter is connected
  (enrolled at the address now set, the central system last heard at 1.5
  or later), the central system offered courses when last asked, and the
  set holds a course. **Otherwise the repository copy is served**, exactly
  as with the switch off: no central connection, an older central system,
  courses switched off there (a 404), or an empty set. An unreachable
  central system keeps the copy fetched last.
- Each process writes the copy into a folder of its own, in the layout of
  `training/`, and reads it with the same reader, so the course page, its
  pictures and help see one shape whatever the source. A process re-reads
  the copy at most every 30 seconds; until its first read it serves the
  repository copy.
- **The two test courses are never fetched**: the repository's two are
  served beside the fetched set. *Hidden training courses* still hides a
  course from either source.
- **A trainee's ticks survive the switch**: an imported course keeps its
  numbers as its keys (D1), and the tests compare every course's keys from
  both sources.

### The Claude page is retired for courses

The step-by-step Claude page that `scripts/build_runbook.py` made from the
evaluation demo is retired (training application phase 6, Doug 12-02-26):
the course page replaces it. The script stays, for runbooks that are not
courses.

## The training system

**Training is delivered on the Business Mentors Association's system**
(Doug, 11-14-26; Association rulings 15 and 77), not crm-test: the
applications at apps.businessmentorsassociation.org, the CRM at
crm.businessmentorsassociation.org. It is a real chapter too, so it is
contained differently from crm-test: its invented addresses and training
sign-ins sit on `bma.test`, and the setting *Sandbox address domain* stops
anything being sent to them. Runbook: `SANDBOX-RESET.md` § *A second
training system*.

What this means for a course:

- **It is reset every night** (since 12-19-26, topic 142): the CRM is
  restored to its baseline at 09:00 UTC, with its dates moved forward, and
  the applications' record tables are emptied at 10:00 UTC. A trainee's
  records last until that morning, so a course is finished in one sitting,
  and trainees on the same day see each other's records. That is why every
  record a trainee makes carries their initials. System Settings → *Hold
  the nightly reset through* keeps a night; `SANDBOX-RESET.md` § *A second
  training system* is the runbook.
- **A reset removes everything made since the baseline**, earlier
  trainees' records included. A course needing records in place names records
  from the baseline (`training/demo-records.md`), never ones a trainee made.
- **Permanent demo data belongs in the baseline**, through a seeder and a
  re-capture, not through a hand-built record. The re-capture is owed
  (`OPEN-ITEMS.md` #87).
- The application's own training records (progress, completions, help
  questions) are real people's records, and every reset keeps them.

crm-test still resets nightly (the root `CLAUDE.md` describes it) and is
still a sandbox, but courses are no longer delivered there.

## The audiences, and why the sign-in matters

The existing walkthroughs cover nine audiences, each gated by a team:

- Mentors (`/mentorprofile`, `/mentorsessions`, `/directory`)
- Client Administration (`/assignments`)
- Mentor Administration (`/mentoradmin`)
- Partner Management (`/partnersessions`)
- Funder Management (`/sponsorsessions`)
- Submission Admin (`/ops`)
- Workspace Directories (`/directory`)
- Events (`/events`)
- Marketing Management (`/campaigns`)

**Rehearse as a real non-admin in the audience's own team.** EspoCRM
administrators bypass ACL entirely, so a course walked through on an admin
login proves nothing about what the room will see — it is how several
mentor-only bugs stayed invisible for weeks. The portal gate is per
application, and a missing team shows as a 403 naming the team required.

## Use the user-facing names, never the package or route name

A course is read by staff, so it uses the words on the screen. The traps:

- **Client Administration** is the page title; the package and route stay
  `assignments`.
- **Client Management** is `/mentorsessions`; **Partner Management** is
  `/partnersessions`; **Funder Management** is `/sponsorsessions`.
- **Funder** is display wording only — the CRM entities stay `CSponsorProfile`.
- **Company** is how the Account entity is presented everywhere.
- The organisation's name is a token in served pages (`{{org}}`) because the
  application serves Cleveland, Boston and Lakeside. A course naming a
  chapter's web address, colours or sign-ins is **Cleveland-specific** unless
  it says otherwise. The chapter-facing training method is
  `prds/chapter-network/deployment-guide/7-Methods-Training.md`.

## How a walkthrough is written

Every step a human carries out is governed by the **Step-by-Step Instructions**
standard mirrored in `~/.claude/CLAUDE.md`, and the `instruction-discipline`
skill is its operational form — load it before writing steps. The rules that
bite hardest here:

- One action per step.
- Every location exact: the application, then the window or page, then the tab,
  then the panel, then the control. A bare tab name is unusable to someone with
  several applications and the CRM open.
- Every entry click-to-copy, one entry per block.
- **Every form value written out, every time.** Never "use the values from the
  previous step".
- An expected result that says where on screen it appears, and a failure path.
- A "Before you start" block, and a checkpoint naming what to report back.

Three steps or fewer may sit in prose; anything longer is a runbook page.

## Publishing

`scripts/publish_docs.py` is the only publish path, and its `PUBLISHED` tuple is
the registry — a new published course needs an entry there plus a book and
page on the docs site. The site is **readable without signing in**, so a publish
is refused if the text still carries a live `@cbmentors.org` address or a
credential, and `training-guide.md`'s published copy deliberately omits the six
sign-in usernames. Do not "helpfully" restore them.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 2.14 | 12-21-26 02:31 | Claude (Claude Code, helper 146-training-mentors) | § The training system: the Association's system is reset every night since 12-19-26 (topic 142; CRM at 09:00 UTC, the applications' record tables at 10:00 UTC, the hold in System Settings), not restored on demand; "a restore" becomes "a reset" (topic 146, task 3). |
| 2.13 | 12-19-26 02:41 | Claude (Claude Code, helper 145-course-editor) | Where the staff guide `training-courses.md` is named, the trainer's guide `course-editor-guide.md` is named beside it (topic 145, task 8). Doug, 12-19-26: "Build 145 now!!!" |
| 2.12 | 12-19-26 02:11 | Claude (Claude Code, helper 145-course-editor) | § Courses served by the application: course folders are written by `scripts/export_courses_from_central.py` at each release, not by hand; the two test courses excepted (topic 145, task 7, CE6). Merged with task 4's 2.11 row below; both sections kept. Doug, 12-19-26: "Build 145 now!!!" |
| 2.11 | 12-19-26 02:09 | Claude (Claude Code, helper 145-course-editor) | § Courses from the central system: `COURSES_FROM_CENTRAL`, the fetch on the check-in, when the copy is served and when the repository copy is, the test courses, ticks kept (topic 145, task 4, D9, D12, CE6). Doug, 12-19-26: "Build 145 now!!!" |
| 2.10 | 12-19-26 01:52 | Claude (Claude Code, helper 145-course-editor) | § The Markdown: one picture per step, a `- **Picture:**` line under *You should see* naming a file in the course folder's `pictures/`, with a required description (topic 145, task 2, CE8, D8). Doug, 12-19-26: "Build 145 now!!!" |
| 2.9 | 12-19-26 01:47 | Claude (Claude Code, helper 145-course-editor) | § The Markdown: a step heading or a checkpoint line may end with a key marker, `{#key}`, under which ticks, answers and help questions are kept (topic 145, task 1, D1). Doug, 12-19-26: "Build 145 now!!!" No course carries a marker, so every key is unchanged. |
| 2.8 | 12-15-26 13:46 | Claude (Claude Code) | The list of training documents names `association-training-guide.md`, the trainer's guide for the Association's system (topic 138, task 1); `training-guide.md` is marked as the crm-test guide, retired at its shutdown. The new guide's sign-in addresses (Doug, 12-15-26) sit between marker comments that publishing leaves out. |
| 2.7 | 12-12-26 17:41 | Claude (Claude Code) | The Training center as one grid, phase 4: `summary:` and `teams:` written up for the writer (what each is for, how to write it); the four governance tests and the mismatch a renamed team can make; a course lists every application whose work it teaches. The `teams:` bullet no longer describes the retired team panels. |
| 2.6 | 12-09-26 16:10 | Claude (Claude Code) | The example `course.yaml` carries the two required lines, `summary:` and `teams:` (the Training center as one grid, phase 1). |
| 2.5 | 12-09-26 05:06 | Claude (Claude Code) | The `Analytics author` training sign-in role, for the two Analytics courses. |
| 2.4 | 12-09-26 00:27 | Claude (Claude Code) | The one-window case: a course taken as its own exercise sign-in (the email templates course 1.0). `{{training_crm_url}}` no longer used by any course. |
| 2.3 | 12-09-26 00:04 | Claude (Claude Code) | `teams:` in `course.yaml` (the Training center, TC1); `center` and `record` added to the reserved ids. |
| 2.2 | 12-07-26 23:05 | Claude (Claude Code) | The two windows: every page now stops on a sign-in change (`SIGNIN_GUARD`, v0.403.0). |
| 2.1 | 12-04-26 19:16 | Claude (Claude Code) | The `{{app_url}}` token (v0.391.1), for User Administration's course on the trainee's own chapter. |
| 2.0 | 12-02-26 12:24 | Claude (Claude Code) | Training application phase 6: the course format in full (every `course.yaml` key; the Markdown's step, checkpoint, change log and revision rules; the tokens), what help reads and what a writer does for it, the test courses, the evaluation demo's Claude page retired (Doug, 12-02-26). The sandbox section rewritten: training is delivered on the Business Mentors Association's system, restored on demand, not on crm-test. |
| 1.4 | 12-02-26 00:48 | Claude (Claude Code) | Mentor onboarding courses (training app phase 4, v0.365.0): what `onboarding: mentor` does, and the test courses to hide outside the training system. |
| 1.3 | 11-21-26 22:35 | Claude (Claude Code) | Courses served by the application (training app phase 1, v0.362.0 and v0.362.2): the course folder's two files, the revision rule, the tokens, typed checkpoints, and the normal-window rule found at stop 1. |
| 1.2 | 11-04-26 10:35 | Claude (Claude Code) | Doug, 11-04-26: the word "programme" is not used. Replaced throughout this folder — the deliverable is a course, and the events sense is the workshops and webinars page, the application's own words. The application still says Programme in four user-visible places; that is `OPEN-ITEMS.md` work, not this file's. |
| 1.1 | 10-30-26 01:28 | Claude (Claude Code) | `training-guide.md` and `demo-records.md` moved into this folder from the repository root on Doug's ruling, with all 22 references across eight files repointed; `CHANGELOG.md` left carrying the old paths as history. The open question in revision 1.0 is settled. |
| 1.0 | 10-30-26 01:17 | Claude (Claude Code) | Created, after Doug's ruling 10-30-26 that the training courses live in this repository rather than a separate project folder. Holds the orientation for a training session: what a course is, the nightly sandbox reset constraint, the nine audiences and the non-admin rehearsal rule, the user-facing names, the step standard, and the publish path. The move of `training-guide.md` and `demo-records.md` under this folder is left open. |
