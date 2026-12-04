# Training courses — user guide

Last Updated: 12-02-26 18:14 · Revision 1.2 — see change log at the end.

> Published to the docs site as *Training Courses → Training courses — user
> guide*. Keep the two in sync: `uv run python scripts/publish_docs.py`.

Training courses teach members to use the applications, step by step, inside
the applications themselves. Each person's progress and completion are
recorded. Part 1 is for members taking a course. Part 2 is for the team that
reads the training report. Part 3 is for administrators. How a course is
written is in `training/CLAUDE.md`; the design and Doug's rulings are in
`prds/training-app-plan.md`.

**Status.** Approved by Doug 12-02-26.

## Terms

- **Course**: one step-by-step training run, such as *Business Evaluation —
  the training demo*. Each course belongs to the applications it teaches.
- **Step**: one numbered action in a course, with a tick box.
- **Checkpoint**: the box at the end of a course section where you type
  something you saw, such as a status or a reference number. The answer is
  kept as evidence. It is not marked right or wrong.
- **Revision**: the course's number, such as 1.2. A **significant revision**
  changes the whole number (1.2 to 2.0) and asks everyone to take the course
  again. A **minor revision** changes only the part after the point (1.2 to
  1.3) and asks nobody to retake it. A course below 1.0 is a **draft**: its
  completion is recorded, but it never reminds anyone.
- **Due**: a course you can take, at 1.0 or later, that you have not completed
  at its current significant revision and whose reminder you have not
  dismissed.
- **Training system**: the separate system the course exercises run on, the
  Business Mentors Association's today. Its records are made up, and it is
  restored to a fixed copy from time to time, which removes what trainees
  made.
- **Training sign-ins**: the shared logins on the training system, one per
  role, such as the Mentor sign-in. The course page shows them.

## Part 1 — For members

### Finding your courses

Every application a course teaches has a **Training** button in its header,
beside *Signed in as* (in Mentor Administration, at the right-hand end of the
header). It opens your course list in its own tab: this application's
courses first, under *This application's training courses*, then *Your other
courses*. Each course shows its length and your status.

You see the courses of every application you can open. Nobody assigns them:
if you can open Client Administration, you can take its courses.

### The reminder

When a course is due, a bar appears under the header of each application the
course belongs to. It names the course and its length, with **Start** (or
**Continue**) and **Don't remind me again**.

- The bar never covers the application. You can keep working with it open.
- **Don't remind me again** stops the reminder for that course in every
  application at once, not only the one you are in.
- When the course changes significantly, the reminder comes back, with *What
  changed in revision …* from the course's change log.
- On the home page the same reminder is a row under **Reminders**: *Course
  due: …*. Completing the course, or dismissing it in either place, clears
  both.

### Taking a course

**Keep the course page in a normal window, and do every exercise in a
private window.** A browser holds one sign-in per site in its normal windows
and another in its private windows. Where the training system is the same
site as your own application, signing in to an exercise in the course's
window would sign the course out of your name.

1. Open the course from the Training button, the reminder or the home page's Reminders panel.
2. Read **Before you start**. It shows the training sign-ins the course
   uses, with the training system's address.
3. Work through the steps. Each step says where to go, what to do, what you
   should see and what to do if you do not. Each value to type has a copy
   button.
4. Tick each step when it is done. The step folds away and the next one
   comes to the top of the window.
5. At each **checkpoint**, type what the course asks for.

Ticks and answers save as you make them. You can stop at any time and come
back on another day or another computer; the count at the top shows how far
you are.

If the page says *This course is …'s, but this browser is now signed in as
…*, an exercise was signed in to in the course's window. Nothing was saved.
Sign out of the exercise there, sign in to it in a private window instead,
and press **Reload this page**.

If the page says *This course changed significantly*, the course reached a
new significant revision while you were part way through. Your earlier ticks
and answers were cleared; start again.

### Completing a course

Press **Complete course** at the end. If anything is left, it lists the steps
not ticked and the checkpoints not answered. When everything is done, the
course is recorded as completed, with its revision and the date, and the
page says *You completed this course, revision …*.

Some courses are **mentor onboarding** courses. When a mentor has completed
every one of them, the application ticks *Training completed* on their mentor
profile, with the date. The box is never cleared afterwards, even if a
course is later revised.

### I need help

Every step has an **I need help** button. It opens a panel beside the step,
never over it. Type your question and press the button under it. An answer
takes up to a minute.

- **What help knows**: the step you are on, the whole course, the user
  guides of the course's applications, and the records on the training
  system. It looks for your own records first. Ask "why" questions (*why does
  the row say Draft Ready?*) and "what went wrong" questions (*I can't see
  the row step 4.1 describes*).
- **What help never does**: it changes nothing anywhere. It only reads.
- **Your questions are kept**, without your name, and read by the team that
  runs the training report, so it can see where trainees get stuck. A
  question that names a real person or your own client could still identify
  you, so describe the training records instead.
- *Help is unavailable … Ask your trainer* means help is switched off on
  this system, or has spent this month's budget. The course still works;
  ask the person running the training.

Help can be wrong. If an answer does not match what you see, trust the
screen, and tell your trainer.

## Part 2 — For the report team

### Opening the report

Members of the team named in System Settings (the Mentor Administration Team
unless changed) see a **Training report** link on their course list. It
opens `/courses/report`.

### Reading the report

1. Choose a course in the picker.
2. The counts line shows how many people are in each status. Click a count
   to show only those people; click it again to show everyone.
3. The grid lists each person who can take the course: name, teams, status
   and last activity. The statuses are:
   - **Completed 1.2 on 11-28-26**: completed at the current significant
     revision.
   - **Dismissed**: the person turned the reminder off (with how far they
     got, if they started).
   - **In progress, 12 of 30**: steps and checkpoints done so far.
   - **Due again**: completed or dismissed at an earlier significant
     revision, and not yet taken again.
   - **Not started**.
4. **Answers** on a row opens that person's checkpoint answers in the pane
   beside the grid: each completion with its answers, newest first, then
   the answers saved so far.

A person who completed the course but can no longer open its applications
stays listed, marked *No longer takes this course*. The training sign-ins,
and every sign-in on the training system's invented addresses, are left
out.

The report is read only. Who can take a course follows the applications'
team gates, so nobody is added or removed here.

### Downloading the statuses

**Download** saves the grid's statuses, under the filter in force, as a
spreadsheet file (`training-<course>-<date>.csv`). The checkpoint answers are
never in the file; they stay on screen.

### Help questions, by step

Below the grid, *Help questions, by step* lists what trainees asked I need
help, and what it answered, newest first under each step. No name is kept
with a question.

### When a step gathers questions

Several questions at one step usually mean the step is unclear, or the
training system no longer matches it.

1. Read the answers help gave. If one is wrong, note the step and the
   question.
2. Tell the course writer which step, what trainees asked, and any wrong
   answer.
3. The fix is a change to the course in the repository. The writer decides
   whether it is minor (nobody retakes it) or significant (everyone is asked
   to take it again), and records why in the course's change log. A changed
   course reaches each chapter with the next release.

## Part 3 — For administrators

Every setting below is in **System Settings** (`/setup`), on the Settings
tab, under Features unless named otherwise.

- **Switching it on:** *Training courses*. Off, there is no Training button,
  no reminder and no Reminders row, and the course pages answer Not found.
  It needs the application's database. Records already kept stay when it is
  switched off.
- **The training system:** *Training system address* is the address the
  courses' exercises open. *Training sign-ins* holds one entry per role,
  separated by semicolons, each written `role | username | password`, for
  example `Client Administration | trainee.admin | secret1; Mentor |
  trainee.mentor | secret2`. The role names must match the courses' words
  (Client Administration, Mentor, Mentor Administration, Ambassador program
  team). The setting is stored encrypted and shown only on course pages.
  **Every member who can open a course's application can read these
  passwords**, so they must be training logins only.
- **Hiding a course:** *Hidden training courses* lists course ids, separated
  by commas. A hidden course is not listed and its page answers Not found.
  **Two test courses, `reminder-test` and `onboarding-test`, must be hidden
  on every system except the training system before Training courses is
  switched on there.** `onboarding-test` counts as mentor onboarding, so
  completing it would tick a real mentor's *Training completed* box.
- **Who reads the report:** Team gates → *Training report*. Administrators
  always pass.
- **Who the report leaves out:** the usernames in *Training sign-ins*, and
  every sign-in on the domain in *Sandbox address domain* (Email group).
- **Help:**
  - *Training help* is help's own switch. Off, the button stays and says
    help is unavailable.
  - *Training help monthly budget* (default $25). An answer costs about
    $0.30 and takes up to a minute.
  - *Training help model* (default `claude-opus-5-5`).
  - *Training system CRM address* and *Training system read-only API key*:
    help reads the training system's CRM as a read-only API user of its own,
    never with the application's key. Creating that user and its role is a
    CRM change on the training system: `training-help-api-user-crm-handoff.md`.
  - Help also needs the Anthropic key the other AI features use.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.2 | 12-02-26 18:14 | Claude (Claude Code) | The home page's Needs you panel is now Reminders. Republished to the documentation site 12-03-26 (Doug's OK). |
| 1.1 | 12-02-26 12:33 | Claude (Claude Code) | Published to the documentation site (Doug's OK, 12-02-26). |
| 1.0 | 12-02-26 12:31 | Claude (Claude Code) | Approved by Doug at stop 6. |
| 0.1 | 12-02-26 12:21 | Claude (Claude Code) | Created (training application phase 6), on the outline Doug approved at stop 6a. |
