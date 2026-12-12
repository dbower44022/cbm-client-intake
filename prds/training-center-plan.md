# The Training center — plan

Last Updated: 12-12-26 17:41 · Revision 1.9 — see change log at the end.

**Status: phase 1 built and pushed (v0.406.0, 12-07-26), switch off; stop 1 passed on the Association 12-08-26 (Doug, as Kitty Cat).** The signed-in corner moved to the top right with Sign out during the stop (v0.408.1). Phase 2's prompt is approved (`prompts/training-center-phase-2-prompt-v0.1.md`, 12-08-26). **Phase 2 built and pushed 12-08-26 (v0.409.0); stop 2 passed on the Association 12-08-26** (Doug, as Kitty Cat, every step). Phase 3's prompt approved 12-08-26 (`prompts/training-center-phase-3-prompt-v0.1.md`). **Phase 3 built and pushed 12-08-26 (v0.411.0); stop 3 passed on the Association 12-08-26** (Doug, as Kitty Cat). Phase 4, the documentation, written 12-09-26; **stop 4 passed 12-09-26** (Doug approved `training-courses.md` 2.0; published to the documentation site). **The arc is closed.** Open item `OPEN-ITEMS.md` #108.

This plan extends the training application (`prds/training-app-plan.md`, rulings TR1 to TR12). It does not reopen those rulings. The Training center is one page that lists every course a member may take, opened from the menu under the member's name on the home page.

## 1. Purpose

A member today finds a course through the Training button inside one application, the reminder bar, or the home page's Reminders panel. There is no single place to see every course, what is new, what changed and what they have finished. The Training center is that place.

## 2. Terms

- **Course**: one training course served at `/courses/{id}` (the training application's term; never "training session", because a session is a mentoring meeting, `CSession`).
- **Group**: a heading on the Training center under which courses are listed, named for a team.
- **New course**: a course the member has not started, whose current significant revision was first published within the last 30 days.
- **Updated course**: a course the member completed at an earlier significant revision, so it is due again (TR4).
- **Retake**: starting a completed course again from its first step.

## 3. Doug's rulings

**TC1 — Courses are grouped by team, worked out from the applications, and the author may change the grouping** (12-07-26, option A with an author override). *Amended 12-09-26 by ruling TCG6 of `prds/training-center-grid-plan.md`: every course declares its teams, `teams:` is required and nothing is worked out; and replaced in effect by TCG2: the team panels are retired, and the teams are a column of one grid (built v0.444.0 to v0.445.0). Access is unchanged.* A course's group comes from the team that gates each application the course lists. A course writer may write `teams:` in `course.yaml`, which replaces the worked-out group. Access is unchanged: who may take a course still follows the applications' team gates (TR2).

**TC2 — Every suggested capability is built** (12-07-26): continue where you left off, what changed, completion history per revision, length and draft markers, dismissed reminders with Remind me again, a search box, my training record, the training report link, and a link from the home page.

## 4. Decisions taken in the session (announced, not asked)

1. **`teams:` changes the grouping only, never access.** A course whose `teams:` names no team the member belongs to falls back to its worked-out group, so a course the member may take is never hidden. Interpretation of TC1's "editable by the author"; Doug may correct it at review.
2. **One listing per course.** A course appears once, under the member's first matching group, with an "Also for: …" line naming the other groups. The order of groups is the order of the member's teams in the CRM.
3. **The worked-out team** of an application is the first team in its gate setting (for example `ASSIGN_ALLOWED_TEAMS` for Client Administration) that the member belongs to. An administrator who belongs to none of them sees the first team in the setting.
4. **New is measured from the change log.** The date of the first change log row at the current significant revision is the day the course became new. The 30 days is a setting, `TRAINING_NEW_DAYS`, default 30.
5. **The default view** shows every course not completed at its current revision: new, updated, in progress and not started. A filter offers **Available** (the default), **Completed** and **All**.
6. **A retake is recorded.** Starting a completed course again clears the member's ticks and answers at the current revision and keeps every completion. Finishing it records a second completion with its own date. Today the database allows one completion per person, course and revision (`uq_training_completion`), so a migration adds an attempt number to that key. The training report keeps counting a person once, by their newest completion.
7. **Restart opens a pop-up** saying what it clears and what it keeps, never the browser's confirm (the action rules, v0.394.0).
8. **The page is the existing `/courses/` list, reworked**, behind a new switch, `TRAINING_CENTER`, off by default. With the switch off, `/courses/` stays as it is today. Rollback is the switch. The new setting gets its row in the System Settings test fixture.
9. **The menu entry** sits in the home page's account menu, above My settings, while `TRAINING_COURSES` and `TRAINING_CENTER` are both on. The account menu exists only on the new home page (`HOME_V2`); the old home page gets no entry.
10. **My training record** is a printable page, `/courses/record`, listing every completion with its course, revision and date, and a CSV download of the same rows. The member's own record only.
11. **The home page link**: the Reminders panel gains a "Training center" link while the switch is on. Course rows still open the course.
12. **The action log** records nothing new: no step here changes the CRM (training plan decision 12).

## 5. Design

### 5.1 The page

The header carries the title *Training center*, *Signed in as*, Home, and the Training report link for members of the report team. Below it sit the filter (Available, Completed, All) and the search box, which filters course titles in the browser as the member types.

Each group is a panel (`frontend/shared/panel.css`) titled with the team's name. Each course is one row: title, minutes, a *Draft* marker at 0.x, a *New* or *Updated* marker, the status, and the buttons on the right. An updated course shows its change log line under the title.

The status reads as the training application words it today: *Not started*, *In progress, 7 of 12*, or *Completed 2.0 on 12-03-26*. A course whose reminder the member turned off adds *Reminder off* and a Remind me again button.

Buttons: **Start** (not started), **Continue** (in progress), **Open** and **Restart** (completed). Restart sits in Other actions ▾ beside History, which opens a pop-up listing every completion of the course with its revision and date.

### 5.2 The server

One new endpoint, `GET /api/courses/center`, returns the groups and each course's summary, status, markers, change line, dismissal and completion history. It reuses `service.status`, `service.due` and `service.dismissed`; the grouping is one new function, `service.groups`. `POST /api/courses/{id}/restart` clears the current revision's ticks and answers. `GET /api/courses/record` and `GET /api/courses/record.csv` serve the training record.

`courses/catalog.py` reads the optional `teams:` list and the first-row date of each significant revision from the change log.

## 6. Phases and stopping points

Work proceeds without asking between two stops.

- **Phase 1 — the list.** The switch, the setting, `teams:` in the catalog, the grouping, New and Updated, the filter, the search, length and draft markers, dismissed reminders, the report link, the menu entry. Tests. **Stop 1: Doug checks the page on the Association as a real non-admin in two teams.**
- **Phase 2 — retakes and history.** The migration, the restart endpoint and its pop-up, Continue and Open, the History pop-up. Tests. **Stop 2: Doug retakes a completed course on the Association and checks the second date appears and the training report still counts one completion.**
- **Phase 3 — the record and the home link.** The training record page and its CSV, the Reminders panel link. **Stop 3: Doug prints his record and opens the link.**
- **Phase 4 — documentation.** `training-courses.md` (the Training center for members, `teams:` for writers), `training/CLAUDE.md` (`teams:`), the two settings in `training-courses.md` Part 3 (decided in the phase 4 prompt; see revision 1.7). **Stop 4: Doug approves the documentation; the arc closes.**

## 7. Not in this arc

Required or assigned courses, and quizzes (TR1, TR2). A Training center entry on the old home page. Courses a member may not take, shown for browsing.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.9 | 12-12-26 17:41 | Claude (Claude Code) | TC1 marked amended by TCG6 and replaced in effect by TCG2 of `prds/training-center-grid-plan.md` (that plan's phase 4). No other change. |
| 1.8 | 12-09-26 00:17 | Claude (Claude Code) | Status: stop 4 passed; the guide published; the arc closed. |
| 1.7 | 12-09-26 00:04 | Claude (Claude Code) | Status: phase 4 written. Decided in the approved phase 4 prompt: the two settings are documented in Part 3 of `training-courses.md`, where every other training setting is, not in `SYSTEM-SETTINGS-SETUP.md`, which documents no individual feature setting; § 6's phase 4 line is read that way. |
| 1.6 | 12-08-26 23:46 | Claude (Claude Code) | Status: phase 3 pushed 12-08-26 23:22; stop 3 passed (Doug, every step). |
| 1.5 | 12-08-26 16:52 | Claude (Claude Code) | Status: phase 3 built (v0.411.0). Announced in the build: a completion never drops off the record — a hidden course keeps its title, a removed course shows its id, both marked *No longer offered*, and a course the member can no longer take stays unmarked; the CSV's times are in the browser's time zone, UTC when unknown; the Reminders panel's *Training center* link sits in the panel's heading, where *My clients* keeps its link. |
| 1.4 | 12-08-26 15:29 | Claude (Claude Code) | Status: stop 2 passed. The database holds Kitty Cat's two completions of Training reminder test (2.0, attempts 1 and 2, 17:22 and 17:26 UTC); the report's rule, run on the Association with the training-domain exclusion off, gives her one row, completed. |
| 1.3 | 12-08-26 01:25 | Claude (Claude Code) | Status: phase 2 built (v0.409.0). Announced in the build: the attempt rule (Finish returns the newest attempt at the revision unless it was restarted, else records the next one); a restart clears every tick and answer the member has in the course; a restarted completion still counts for the reminder, *Updated*, onboarding and the training report, and only the member's own status reads *In progress*; the attempt number counts within one revision, because the key does; the downgrade keeps the newest attempt. |
| 1.2 | 12-08-26 00:58 | Claude (Claude Code) | Status: stop 1 passed on the Association (Doug, as Kitty Cat); the signed-in corner fix (v0.408.1). |
| 1.1 | 12-08-26 00:08 | Claude (Claude Code) | Status: phase 1 built (v0.406.0). Announced in the build: an application for administrators only groups under *CRM administrators*; courses in a group are in title order; *Updated* counts a completion at an earlier significant revision, not a dismissal; phase 1 shows no Other actions ▾ until phase 2 fills it. |
| 1.0 | 12-07-26 22:44 | Doug | Approved as written. |
| 0.1 | 12-07-26 22:44 | Claude (Claude Code) | First draft, from Doug's request and rulings TC1 and TC2 (12-07-26). |
