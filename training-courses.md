# Training courses — user guide

Last Updated: 12-10-26 14:23 · Revision 2.2 — see change log at the end.

> Published to the docs site as *Training Courses → Training courses — user guide*. Keep the two in sync: `uv run python scripts/publish_docs.py`.

Training courses teach members to use the applications, step by step, inside the applications themselves. Each person's progress and completion are recorded. Part 1 is for members taking a course, and for the Training center, the one page that lists every course a member can take. Part 2 is for the team that reads the training report. Part 3 is for administrators. How a course is written is in `training/CLAUDE.md`; the design and Doug's rulings are in `prds/training-app-plan.md` and, for the Training center, `prds/training-center-plan.md`.

**Status.** Approved by Doug 12-02-26; revision 2.x, the Training center, approved by Doug 12-09-26.

## Terms

- **Course**: one step-by-step training run, such as *Business Evaluation — the training demo*. Each course belongs to the applications it teaches.
- **Step**: one numbered action in a course, with a tick box.
- **Checkpoint**: the box at the end of a course section where you type something you saw, such as a status or a reference number. The answer is kept as evidence. It is not marked right or wrong.
- **Revision**: the course's number, such as 1.2. A **significant revision** changes the whole number (1.2 to 2.0) and asks everyone to take the course again. A **minor revision** changes only the part after the point (1.2 to 1.3) and asks nobody to retake it. A course below 1.0 is a **draft**: its completion is recorded, but it never reminds anyone.
- **Due**: a course you can take, at 1.0 or later, that you have not completed at its current significant revision and whose reminder you have not dismissed.
- **Training system**: the separate system the course exercises run on, the Business Mentors Association's today. Its records are made up, and it is restored to a fixed copy from time to time, which removes what trainees made.
- **Training sign-ins**: the shared logins on the training system, one per role, such as the Mentor sign-in. The course page shows them.
- **Training center**: the one page that lists every course you can take, grouped by team. It is switched on per system; where it is off, the older course list is shown instead.
- **Group**: a heading on the Training center, named for a team, under which courses are listed.
- **New course**: a course you have not started whose current significant revision was first published recently (30 days unless an administrator changed it).
- **Updated course**: a course you completed at an earlier significant revision, so it is due again.
- **Retake**: starting a completed course again from its first step. Your earlier completion is kept.
- **Training record**: the list of every course you have completed, every time, with its revision and date.

## Part 1 — For members

### Finding your courses

Every application a course teaches has a **Training** button in its header, beside *Signed in as* (in Mentor Administration, at the right-hand end of the header). It opens your courses in their own tab.

- **Where the Training center is switched on**, the Training button opens the Training center (below). You can also open it from the home page: click your name at the top right and choose **Training center**, or click the **Training center** link in the heading of the home page's Reminders panel.
- **Where it is off**, the Training button opens the older course list: this application's courses first, under *This application's training courses*, then *Your other courses*. Each course shows its length and your status.

You see the courses of every application you can open. Nobody assigns them: if you can open Client Administration, you can take its courses.

### The reminder

When a course is due, a bar appears under the header of each application the course belongs to. It names the course and its length, with **Start** (or **Continue**) and **Don't remind me again**.

- The bar never covers the application. You can keep working with it open.
- **Don't remind me again** stops the reminder for that course in every application at once, not only the one you are in.
- When the course changes significantly, the reminder comes back, with *What changed in revision …* from the course's change log.
- On the home page the same reminder is a row under **Reminders**: *Course due: …*. Completing the course, or dismissing it in either place, clears both.

### Taking a course

**Keep the course page in a normal window, and do every exercise in a private window.** A browser holds one sign-in per site in its normal windows and another in its private windows. Where the training system is the same site as your own application, signing in to an exercise in the course's window would sign the course out of your name.

1. Open the course from the Training button, the reminder or the home page's Reminders panel.
2. Read **Before you start**. It shows the training sign-ins the course uses, with the training system's address.
3. Work through the steps. Each step says where to go, what to do, what you should see and what to do if you do not. Each value to type has a copy button.
4. Press **Done — next step** at the foot of each step when it is done (or tick its box). The step folds away and the next one opens at the top of the window. Only the step you are on is open; a step to come shows its title, and a click on the title opens it to look ahead. **I need help** sits beside **Done**. A checkpoint has its own **Save — next step**. The list of sections down the left marks where you are and how far each section is done, and stays in place as the course scrolls; drag the bar beside it to make it wider or narrower.
5. At each **checkpoint**, type what the course asks for.

Ticks and answers save as you make them. You can stop at any time and come back on another day or another computer; the count at the top shows how far you are.

If the page says *This course is …'s, but this browser is now signed in as …*, an exercise was signed in to in the course's window. Nothing was saved. Sign out of the exercise there, sign in to it in a private window instead, and press **Reload this page**.

If the page says *This course changed significantly*, the course reached a new significant revision while you were part way through. Your earlier ticks and answers were cleared; start again.

### The Training center

The Training center lists every course you can take on one page. Each course is listed once, in a panel named for one of your teams. When a course is for more than one of your teams, its row adds *Also for:* and the other teams' names. A course for an application only CRM administrators open is listed under *CRM administrators*.

Each row shows:

- the course title, with a **Draft** marker below revision 1.0, a **New** marker on a new course and an **Updated** marker on an updated course. An updated course adds *What changed:* and the line from the course's change log;
- its length, *About N minutes*;
- your status: *Not started*, *In progress, 7 of 12*, or *Completed 2.0 on 12-03-26*. When you turned the course's reminder off, the status adds *Reminder off*;
- the buttons on the right: **Start** (not started), **Continue** (in progress) or **Open** (completed), and **Other actions ▾** once you have completed the course at least once. When the reminder is off, **Remind me again** turns it back on.

Above the panels:

- **Show** chooses which courses are listed. **Available**, the default, lists every course you have not completed at its current revision: new, updated, in progress and not started. **Completed** lists the ones you have. **All** lists every course. Reloading the page puts Show back to Available, so a panel whose courses you have all completed disappears until you choose Completed or All.
- **Search course titles** narrows the list as you type. The line beside it says how many courses are shown.

The header carries *Signed in as*, **Training report** (for the report team only, see Part 2), **My training record**, **Home** and **Sign out**.

### Taking a course again

**Other actions ▾** on a completed course holds two entries.

- **History** opens a pop-up listing every completion of the course, newest first: the revision, the attempt (1 the first time, 2 the second) and the date and time in your own time.
- **Restart** opens a pop-up saying what it does before anything happens. It clears your ticks and checkpoint answers in the course, so you can work it from the first step. It keeps every completion and its date. Press **Restart** to go ahead or **Cancel** to leave everything as it was.

After a restart the row reads *In progress* with **Continue**, and the course page says you are taking the course again and that your earlier completion is kept. Finishing it records a second completion beside the first. While you retake a course, your earlier completion still counts: the reminder stays away, and the course still counts towards mentor onboarding.

### Your training record

**My training record** in the Training center's header opens a page listing every course you have completed, every time, newest first. Each row gives the course, the revision, the attempt, and the date and time of the completion in your own time. Only you see your record; nobody else's is shown there.

- **Print** opens your browser's print window. The printed page leaves out the buttons and adds *Training record of* your name, *printed* and the date. To keep a copy as a file, choose *Save as PDF* as the destination.
- **Download CSV** saves the same rows as a spreadsheet file, named `training-record-<your name>-<date>.csv`. Its times are in your own time zone, which the heading of its fourth column names.

A completion never drops off your record. When a course is later withdrawn from your system, its rows stay, marked *No longer offered*. When you leave a team and can no longer take a course, its rows stay too.

### Completing a course

Press **Complete course** at the end. If anything is left, it lists the steps not ticked and the checkpoints not answered. When everything is done, the course is recorded as completed, with its revision and the date, and the page says *You completed this course, revision …*.

Some courses are **mentor onboarding** courses. When a mentor has completed every one of them, the application ticks *Training completed* on their mentor profile, with the date. The box is never cleared afterwards, even if a course is later revised.

### I need help

Every step has an **I need help** button. It opens a panel beside the step, never over it. Type your question and press the button under it. An answer takes up to a minute.

- **What help knows**: the step you are on, the whole course, the user guides of the course's applications, and the records on the training system. It looks for your own records first. Ask "why" questions (*why does the row say Draft Ready?*) and "what went wrong" questions (*I can't see the row step 4.1 describes*).
- **What help never does**: it changes nothing anywhere. It only reads.
- **Your questions are kept**, without your name, and read by the team that runs the training report, so it can see where trainees get stuck. A question that names a real person or your own client could still identify you, so describe the training records instead.
- *Help is unavailable … Ask your trainer* means help is switched off on this system, or has spent this month's budget. The course still works; ask the person running the training.

Help can be wrong. If an answer does not match what you see, trust the screen, and tell your trainer.

## Part 2 — For the report team

### Opening the report

Members of the team named in System Settings (the Mentor Administration Team unless changed) see a **Training report** button in the Training center's header, or a **Training report** link on the older course list. It opens `/courses/report`.

### Reading the report

1. Choose a course in the picker.
2. The counts line shows how many people are in each status. Click a count to show only those people; click it again to show everyone.
3. The grid lists each person who can take the course: name, teams, status and last activity. The statuses are:
   - **Completed 1.2 on 11-28-26**: completed at the current significant revision.
   - **Dismissed**: the person turned the reminder off (with how far they got, if they started).
   - **In progress, 12 of 30**: steps and checkpoints done so far.
   - **Due again**: completed or dismissed at an earlier significant revision, and not yet taken again.
   - **Not started**.
4. **Answers** on a row opens that person's checkpoint answers in the pane beside the grid: each completion with its answers, newest first, then the answers saved so far.

A person who took the course more than once is listed once, by their newest completion; their earlier completions are in **Answers**. A person who completed the course but can no longer open its applications stays listed, marked *No longer takes this course*. The training sign-ins, and every sign-in on the training system's invented addresses, are left out.

The report is read only. Who can take a course follows the applications' team gates, so nobody is added or removed here.

### Downloading the statuses

**Download** saves the grid's statuses, under the filter in force, as a spreadsheet file (`training-<course>-<date>.csv`). The checkpoint answers are never in the file; they stay on screen.

### Help questions, by step

Below the grid, *Help questions, by step* lists what trainees asked I need help, and what it answered, newest first under each step. No name is kept with a question.

### When a step gathers questions

Several questions at one step usually mean the step is unclear, or the training system no longer matches it.

1. Read the answers help gave. If one is wrong, note the step and the question.
2. Tell the course writer which step, what trainees asked, and any wrong answer.
3. The fix is a change to the course in the repository. The writer decides whether it is minor (nobody retakes it) or significant (everyone is asked to take it again), and records why in the course's change log. A changed course reaches each chapter with the next release.

## Part 3 — For administrators

Every setting below is in **System Settings** (`/setup`), on the Settings tab, under Features unless named otherwise.

- **Switching it on:** *Training courses*. Off, there is no Training button, no reminder and no Reminders row, and the course pages answer Not found. It needs the application's database. Records already kept stay when it is switched off.
- **The training system:** *Training system address* is the address the courses' exercises open. *Training sign-ins* holds one entry per role, separated by semicolons, each written `role | username | password`, for example `Client Administration | trainee.admin | secret1; Mentor | trainee.mentor | secret2`. The role names must match the courses' words (Client Administration, Mentor, Mentor Administration, Ambassador program team). The setting is stored encrypted and shown only on course pages. **Every member who can open a course's application can read these passwords**, so they must be training logins only.
- **Hiding a course:** *Hidden training courses* lists course ids, separated by commas. A hidden course is not listed and its page answers Not found. **Two test courses, `reminder-test` and `onboarding-test`, must be hidden on every system except the training system before Training courses is switched on there.** `onboarding-test` counts as mentor onboarding, so completing it would tick a real mentor's *Training completed* box.
- **The Training center:** *Training center* switches it on. It needs *Training courses*. Off, the Training button and the home page open the older course list, the home page's menu entry and Reminders link are gone, and *My training record* answers Not found. Completions, retakes and records already kept stay when it is switched off. It is read on every request, so switching it needs no restart.
- **How long a course is New:** *Training center — new for* (default 30 days), counted from the date of the first change log row at the course's current significant revision.
- **Who reads the report:** Team gates → *Training report*. Administrators always pass.
- **Who the report leaves out:** the usernames in *Training sign-ins*, and every sign-in on the domain in *Sandbox address domain* (Email group).
- **Help:**
  - *Training help* is help's own switch. Off, the button stays and says help is unavailable.
  - *Training help monthly budget* (default $25). An answer costs about $0.30 and takes up to a minute.
  - *Training help model* (default `claude-opus-5-5`).
  - *Training system CRM address* and *Training system read-only API key*: help reads the training system's CRM as a read-only API user of its own, never with the application's key. Creating that user and its role is a CRM change on the training system: `training-help-api-user-crm-handoff.md`.
  - Help also needs the Anthropic key the other AI features use.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 2.2 | 12-10-26 14:23 | Claude (Claude Code) | The course page's one-step-at-a-time layout (UI-26, with UI standards: course pages on): Done — next step, Save — next step for checkpoints, the section list's progress and splitter. To be published after Doug's review. |
| 2.1 | 12-09-26 00:16 | Claude (Claude Code) | Approved by Doug at stop 4 of the Training center (12-09-26) and published to the documentation site (his OK). |
| 2.0 | 12-09-26 00:04 | Claude (Claude Code) | The Training center (`prds/training-center-plan.md`, phases 1 to 3): new terms; *Finding your courses* rewritten; new sections *The Training center*, *Taking a course again* and *Your training record*; the report's button and its count of retakes; the two settings in Part 3. Every paragraph now on one line, with no other word changed. Draft for Doug's review (stop 4). |
| 1.2 | 12-02-26 18:14 | Claude (Claude Code) | The home page's Needs you panel is now Reminders. Republished to the documentation site 12-03-26 (Doug's OK). |
| 1.1 | 12-02-26 12:33 | Claude (Claude Code) | Published to the documentation site (Doug's OK, 12-02-26). |
| 1.0 | 12-02-26 12:31 | Claude (Claude Code) | Approved by Doug at stop 6. |
| 0.1 | 12-02-26 12:21 | Claude (Claude Code) | Created (training application phase 6), on the outline Doug approved at stop 6a. |
