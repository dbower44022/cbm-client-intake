# training/ — training material for the CBM applications

Last Updated: 12-02-26 00:48 · Revision 1.4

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

Two training documents exist already and live in this folder:

- `training-guide.md` — what to do when delivering a session on the sandbox:
  the per-audience walkthroughs, the ground rules, the reset. Published to the
  docs site.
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

Since v0.362.0 (training app phase 1, `prds/training-app-plan.md`) a course
can be served inside the application at `/courses/{id}`, behind
`TRAINING_COURSES`, with each person's ticks, checkpoint answers and
completion recorded. The rules for a course folder:

- **Two files**: the Markdown, in the shape `courses/render.py` reads (its
  docstring describes it), and a `course.yaml` naming `id`, `title`,
  `minutes`, `markdown` and `applications` (routes, such as `assignments`).
  The revision is read from the Markdown's `Last Updated` line only.
- **A change to the N of N.M makes the course due again** for everyone who
  completed it (TR4); a change to M does not. A course at 0.x is a draft.
  Record which, and why, in the change log.
- **Never write the training system's address or a sign-in into a course.**
  Write `{{training_url}}` and `{{signin:<role>}}`; the values live in
  System Settings, and the repository is public.
- **Every checkpoint is worded as something the trainee types.**
- **The course page stays in a normal window and every exercise sign-in in
  a private window.** Where the training system is the same site as the
  course (the Association), one browser holds one sign-in for both; stop 1
  found saves going in as the exercise login (fixed v0.362.2 by refusing
  them, but the course must still say so).
- `scripts/build_runbook.py` still makes the public Claude page from the
  same Markdown, printing each sign-in as its role's name.
- **`onboarding: mentor` in a `course.yaml` is a decision, not a label**
  (TR10, v0.365.0): completing every such course ticks *Training completed*
  on the member's mentor profile, on every chapter where the course is not
  hidden, and the box is never cleared. Only the test course
  `onboarding-test` carries it today, and a test fails on another.
- **Test courses** (`reminder-test`, `onboarding-test`) are for the training
  system only: list them in *Hidden training courses*
  (`TRAINING_HIDDEN_COURSES`) on every other deployment before Training
  courses is switched on there.

The training system is now the Business Mentors Association's, not crm-test
(Doug, 11-14-26); the section below still describes crm-test and is
rewritten in the arc's phase 6.

## The sandbox reverts every night — a course cannot rely on its own data

Training is delivered on **crm-test**, which doubles as the training sandbox and
is restored to a fixed snapshot nightly in two halves: the CRM at **04:00 UTC**
(droplet cron) and the application's own Postgres an hour later (the
`delivery-worker`, `SANDBOX_NIGHTLY_RESET`). Runbook: `SANDBOX-RESET.md`.

What this means for a course:

- **Anything created during the day is gone by morning.** A course whose
  exercise depends on a record someone made for the rehearsal will work once
  and fail the second time it is delivered.
- **Permanent demo data belongs in the baseline**, through a seeder stage and a
  re-baseline, not through a hand-built record. A CRM change that adds a table
  or a column needs its own seeder stage, or the nightly reset truncates it.
- **Between 04:00 and 05:00 UTC the two halves disagree** — application rows
  outlive the CRM records they point at. Do not schedule a rehearsal there and
  do not write a course step that reads as a defect in that hour.
- A night can be paused with `touch /var/www/espocrm/.sandbox-hold` on the
  droplet (the CRM half only; the worker flag is separate). Droplet commands
  are Doug's to run.

What survives by design: the CRM team's Entity Manager work, the `/setup`
overrides, roles, teams, email templates and the integration credentials.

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
| 1.4 | 12-02-26 00:48 | Claude (Claude Code) | Mentor onboarding courses (training app phase 4, v0.365.0): what `onboarding: mentor` does, and the test courses to hide outside the training system. |
| 1.3 | 11-21-26 22:35 | Claude (Claude Code) | Courses served by the application (training app phase 1, v0.362.0 and v0.362.2): the course folder's two files, the revision rule, the tokens, typed checkpoints, and the normal-window rule found at stop 1. |
| 1.2 | 11-04-26 10:35 | Claude (Claude Code) | Doug, 11-04-26: the word "programme" is not used. Replaced throughout this folder — the deliverable is a course, and the events sense is the workshops and webinars page, the application's own words. The application still says Programme in four user-visible places; that is `OPEN-ITEMS.md` work, not this file's. |
| 1.1 | 10-30-26 01:28 | Claude (Claude Code) | `training-guide.md` and `demo-records.md` moved into this folder from the repository root on Doug's ruling, with all 22 references across eight files repointed; `CHANGELOG.md` left carrying the old paths as history. The open question in revision 1.0 is settled. |
| 1.0 | 10-30-26 01:17 | Claude (Claude Code) | Created, after Doug's ruling 10-30-26 that the training courses live in this repository rather than a separate project folder. Holds the orientation for a training session: what a course is, the nightly sandbox reset constraint, the nine audiences and the non-admin rehearsal rule, the user-facing names, the step standard, and the publish path. The move of `training-guide.md` and `demo-records.md` under this folder is left open. |
