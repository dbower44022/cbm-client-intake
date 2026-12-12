# The Training center as one grid — plan

Last Updated: 12-12-26 17:42 · Revision 1.4 — see change log at the end.

**Status: phases 1 to 3 built and live (v0.425.0, v0.444.0, v0.445.0, with UI-37 from v0.447.0); stop 1 passed 12-09-26, stop 3 passed 12-12-26 with stop A1 of `prds/ui-grid-fit-and-buttons-plan.md`. Phase 4, the documentation, written 12-12-26: `training-courses.md` 3.0, `training/CLAUDE.md` 2.7, `prds/training-center-plan.md` 1.9; stop 4, Doug's approval, next.** Open item `OPEN-ITEMS.md` #113.

This plan reworks the Training center (`prds/training-center-plan.md`, rulings TC1 and TC2, closed 12-09-26) and adds rules for how courses are declared. It extends the training application (`prds/training-app-plan.md`, rulings TR1 to TR12) and does not reopen those rulings, except where ruling TCG6 below amends TC1.

## 1. Purpose

Doug, 12-09-26: clicking the Training button on Event Administration did not show *Writing email templates*, although the reminder bar on that page named it as training to complete.

The cause, read from the code and not tried live: the Training button opens `/courses/?app=events` (`frontend/shared/training.js`). Where the Training center switch (`TRAINING_CENTER`) is on, that address serves the Training center (`core/app.py`), which ignores `app` and lists every course in team panels (`courses/frontend/assets/center.js`). The course has no `teams:` line, so ruling TC1 put it under the team that opens Event Administration, the Marketing Admin Team by default, wherever that panel falls on the page. The reminder bar reads `GET /api/courses/mine?app=events`, which does put the application's courses first.

Doug's requirement, 12-09-26: a member looks for training by job from a screen that belongs to no application, and by the screen they are on when that screen has training. From anywhere, one easy step shows all training available to them, in a grid that meets the grid standard: search, filter, select, and the standard actions.

## 2. Terms

- **Course**: one training course served at `/courses/{id}` (the training application's term).
- **Application**: one of the staff and mentor tools, named by its user-facing name (Event Administration), never by its route (`events`). A course lists its applications in `course.yaml`.
- **Team**: a CRM team. A course's teams are the jobs it is for.
- **Starting filter**: the filter values the grid opens with, set by where the Training center was opened from.
- **Preview pane**: the panel beside the grid that shows the selected course.
- **Mismatch**: a team named in a course's `teams:` line that cannot open any application the course lists, so its members could not take the course.

## 3. Doug's rulings (12-09-26)

**TCG1 — The Training button opens the Training center filtered to its application.** The application comes from the address (`?app=<route>`), as it does for the older course list.

**TCG2 — The Training center is one grid.** The team panels are retired. The grid uses the shared grid (`frontend/shared/grid.js` and `grid.css`): resizable columns, alternating rows, multi-column sorting. An earlier ruling the same day, that a course in an application's panel would also stay in its team panel ("shown twice"), assumed panels and falls away with them.

**TCG3 — The columns**, left to right: Course, Status, Reminder, Applications, Teams, Length, Revision, Last completed, Marker, About, then the buttons on the right. Detail in § 5.2.

**TCG4 — Selecting a row opens a preview pane.** One row at a time; no bulk actions. The pane shows the course's About text, its outline, its change log, the member's completion history, and the Start, Continue or Open button.

**TCG5 — Opened from a screen that belongs to no application, the grid shows every course the member may take, sorted by Team, then Course.** No filter is set. Every course a member may take already belongs to one of their teams, so filtering to "my teams" would change nothing; the sort gives the grouping by job.

**TCG6 — Every course declares its teams, and a test fails on a mismatch.** `teams:` becomes required in `course.yaml`. This amends TC1, under which `teams:` was optional and the group was worked out from the applications. Access is unchanged: who may take a course still follows its applications' team gates (TR2). A test fails on a course with no `teams:` line, and on a course naming a team that cannot open any of its applications.

**TCG7 — Every course declares a summary.** A new required `summary:` line in `course.yaml`, one or two plain sentences on what the course teaches and who it is for. It fills the About column and the preview pane, and the search reads it.

## 4. Decisions announced in the session (not asked; Doug may correct them at review)

1. **Filters**: one drop-down list each, as in the Directories (Doug, 12-06-26): Status, Reminder, Application, Team.
2. **Search** matches the Course, About and Applications text. *Superseded 12-12-26 (v0.447.2): the search reads every column the grid shows, as UI-31 says.*
3. **Status starts on All**, not Available. Available hides completed courses; at stop 1 of the Training center (12-08-26) it hid a whole group and briefly looked like a defect.
4. **Opened from an application's Training button**, the Application filter starts on that application, and the sort is still Team, then Course.
5. **A Show all my training button** clears every filter and the search. It is always visible.
6. **A course lists every application whose work it teaches.** This is the rule by which phase 1 reviews each course's applications.
7. **Every folder under `training/` is either a served course or moves out of the folder.** A test fails on a course folder with no `course.yaml`; folders that are not courses (`prompts/`) are listed in the test as exceptions.
8. **Test courses are hidden everywhere but the Business Mentors Association** (Training reminder test, Mentor onboarding test), through the existing hidden-courses setting at each chapter.
9. **Two columns are left out on purpose.** *What changed* (the change log line, empty on most rows) belongs in the preview pane and History. *Onboarding* matters to the training report team, not to a member choosing a course.

## 5. Design

### 5.1 The page

`/courses/` with `TRAINING_CENTER` on. A heading, the toolbar (the four filters, the search box, Show all my training, My training record, and the training report link for the report team), the grid, and the preview pane to its right behind the shared divider (`frontend/shared/splitpane.js`). No page width cap.

The grid follows UI-31 of `UI-STANDARDS.md` (Doug, 12-12-26, after UI-31 had named the Training center a short list): the shared grid remembers each member's filters, sort and column widths between visits, and every visit starts with an empty search. The address overrides the remembered filters for one visit: `?app=<route>` sets the Application filter alone (TCG1). With no `app`, the remembered filters apply; on a member's first visit there are none, so TCG5 holds (every course, sorted by Team). Show all my training clears the filters and the search.

**Changed from revision 1.0, announced 12-12-26:** decision 3 (Status starts on All) applies on a first visit only, and the remembered filters replace it after. Revision 1.0 said filters were never remembered; UI-31, ruled after it, governs every grid.

With `TRAINING_CENTER` off, `/courses/` keeps serving the older course list (`index.html`), unchanged.

### 5.2 The columns

1. **Course**: the title.
2. **Status**: *Not started*, *In progress, 7 of 12*, or *Completed*. Sorts in that order.
3. **Reminder**: *Due*, *Due again* (the course changed since the member completed it), *Off* (Don't remind me again was pressed at this revision), or blank.
4. **Applications**: the user-facing names, comma-separated. Sorts by its text, so a course with several applications sorts under its first; the Application filter is the exact answer.
5. **Teams**: from `teams:`. Sorts by its text, the same limit as Applications.
6. **Length**: minutes, sorted as a number.
7. **Revision**: the current revision, with *Draft* beside it below 1.0.
8. **Last completed**: the date and the revision of the member's latest completion; blank if never.
9. **Marker**: *New* or *Updated*, by the Training center's existing rule (`courses/service.markers`).
10. **About**: the summary. The long text column, so it is last.
11. **Buttons**: Start, Continue or Open on the right; Other actions ▾ with Restart, History and Remind me again, each opening a pop-up, never the browser's confirm or alert.

The starting sort is Status, then Course, within the Team sort of TCG5: Team, then Status, then Course.

### 5.3 The preview pane

Clicking a row (not its buttons) selects it and fills the pane: the title, About, the outline (the course's step headings), the change log, the member's completion history, and the same Start, Continue or Open button. Nothing is selected when the page opens; the pane then says to choose a course.

### 5.4 The server

- `GET /api/courses/center` returns one flat list of rows instead of groups: each course's summary, status, reminder, markers, dismissal, history, applications (with their user-facing names) and teams. It accepts `app`, echoed back for the starting filter.
- `GET /api/courses/{id}/outline` returns the step headings and the change log of a course the member may take; the same 404 as the course page otherwise.
- `courses/catalog.py` reads `summary:` and requires `summary:` and `teams:`. A course file missing either is not served, and the test of § 5.5 fails first.
- `courses/service.groups` and `course_teams`' worked-out fallback are retired with the panels.

### 5.5 The governance tests

One test module over `training/`:

1. Every course has a non-empty `summary:`.
2. Every course has a `teams:` line.
3. No mismatch: each named team opens at least one of the course's applications, by the default team settings (`portal.router.route_teams`). An application for administrators only (no team gate) counts as opened by the *CRM administrators* group.
4. Every folder under `training/` holds a `course.yaml`, apart from the folders the test lists as not courses.

A chapter that renames a team in its settings can still produce a mismatch the test cannot see. The Training center then lists the course under the named team, and access still follows the applications; the training guide's writer section says so.

## 6. Phases and stopping points

Work proceeds without asking between two stops.

- **Phase 1 — governance.** `summary:` and required `teams:` in the catalog, the tests of § 5.5, and for each of the five real courses a drafted summary, teams and applications list. Writing email templates' applications are reviewed under decision 6: Client, Partner and Funder Management and Submission Admin are the candidates. `training/chapter-news-course/` and `training/events-marketing-manager/` are each proposed as a course or a move. The two test courses get `teams:` and `summary:` too. **Stop 1: Doug approves each course's summary, teams and applications, and the two folders.**
- **Phase 2 — the server.** The flat list, `app`, the outline request, and the retirement of the grouping. Tests. No stop; it is checked at stop 3.
- **Phase 3 — the grid page.** The toolbar, the grid, the preview pane, the starting filters, the Training button's address unchanged (it already carries `app`). Tests. **Stop 3: Doug checks the page on the Business Mentors Association's system as a real non-admin in two teams, from the home page and from Event Administration's Training button, by a runbook page.**
- **Phase 4 — documentation.** `training-courses.md` (the grid for members; `summary:` and `teams:` for writers), republished to the documentation site; `training/CLAUDE.md` (the two required lines and the tests); `prds/training-center-plan.md` noting TC1's amendment. **Stop 4: Doug approves the documentation; the arc closes.**

## 7. Not in this arc

Topic categories (Doug chose job and screen, 12-09-26). Bulk actions. Courses a member may not take, shown for browsing. Required or assigned courses, and quizzes (TR1, TR2).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.4 | 12-12-26 17:42 | Claude (Claude Code) | Status: phase 4 written; stop 4 next. |
| 1.3 | 12-12-26 16:44 | Claude (Claude Code) | Decision 2 superseded: the search reads every column (Doug, 12-12-26; v0.447.2). Stop 3 passed with stop A1 of `prds/ui-grid-fit-and-buttons-plan.md` the same day. |
| 1.2 | 12-12-26 01:13 | Claude (Claude Code) | Status line: phases 2 and 3 built (v0.444.0, v0.445.0). No design change. |
| 1.1 | 12-12-26 01:02 | Claude (Claude Code) | Status: phase 1 built and stop 1 passed. TCG2 confirmed by Doug 12-12-26 against UI-31 (which had named the Training center a short list); UI-31 amended in `UI-STANDARDS.md` 0.32. § 5.1 follows UI-31: filters remembered per member, the address's `app` overriding them for one visit. |
| 1.0 | 12-09-26 13:45 | Doug | Approved as written. |
| 0.1 | 12-09-26 13:38 | Claude (Claude Code) | First draft, from Doug's report and his rulings in the session of 12-09-26 (TCG1 to TCG7). |
