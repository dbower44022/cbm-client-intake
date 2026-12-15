# Filter consistency — plan (#137)

Last Updated: 12-15-26 13:38 · Revision 1.1 — change log at the end.

## The problem, in Doug's words

Doug, 12-15-26: "The drop down filter pane seems to use random control types to define the filters." He sent four screens from the Association's system (v0.476.0): Mentor Administration, My reports, the Activity page, and Marketing Management's Leads.

## Facts

- Verified, from Doug's four screens: the panel draws four looks: open tick boxes; a closed drop-down list; a scrolling list of round buttons with a "Type to narrow this list" box; a typed box.
- Verified, same screens: Status is open tick boxes in Mentor Administration and a closed drop-down list in My reports.
- Verified, same screens: the look does not follow the size of the list. Batch (three choices) is a scrolling list with a narrowing box; Lead Source is a closed drop-down list.
- Verified, same screens: tick boxes run down one column in Mentor Administration and across seven columns on the Activity page.
- Verified, same screens: the "no filter" choice is named "Any", "All" and "Anyone".
- Verified, read from `frontend/shared/gridbar.js` at `4f73ff26`: a page declares each filter's kind, one of `several`, `one`, `steps`, `typed`, `long`. The page chooses; the shared toolbar does not.
- Verified, read from `prds/grid-standard-plan.md` § 2: ruling GS6 (12-14-26) allows "one kind of control for each kind of question". The mixed panel follows GS6; GS6 is what changes.
- Done 12-15-26: the inventory below.

## Inventory of filters (12-15-26)

Read from every grid's filter declaration in the working copy at `4f73ff26` by three read-only helpers; not checked on screen. "Exact" is a count read from the code. "Estimate" is a count taken from a copy of the chapter's list in the repository, or from the grid's own rows, and the live system decides the real number. Counts leave out the "Any" choice. A typed box is not counted as a list filter. About 60 further grids have no filter and are not listed.

| Grid | List filters | Choices in each | Total choices | Largest |
|---|---|---|---|---|
| Marketing Management, Leads | 11, plus 1 typed | 2, 3, 1, 4, 5, 10 to 11, up to 25, 4, 2 + every campaign, 3, 5 | 65 or more | In a campaign, unbounded (estimate) |
| Marketing Management, Review | 6, plus 1 typed | 10 to 11, up to 25, 4, 2 + every campaign, 3, 5 | 50 or more | In a campaign, unbounded (estimate) |
| Central services, Reports | 6 | 2, 15, one per chapter, 5, 2 + owners, 3 + target dates | 30 or more, growing | Status 15 (exact) |
| Workspace Directories, Mentors | 5 | about 11, 6, 28, 31, 2 | about 78 | Areas of expertise 31 (estimate) |
| Client Administration, Available Mentors | 5 | up to 14, 6, 2, up to 28, up to 31 | about 81 | Area of expertise 31 (estimate) |
| Analytics, metric library | 5 | up to 13, about 10, 3, 2, up to 8 | about 36 | Record type 13 (estimate) |
| Marketing Management, Campaigns (lists only) | 5 | 5, 6, every event, every partner, every funder | unbounded | Event, unbounded |
| System Settings, Settings tab | 5 | 2, 2, 2, 3, 2 | 11 | 3 (exact) |
| Chapter News | 4 | 5, 3, about 12 to 18, 4 | about 27 | Audience 12 to 18 (estimate) |
| Training center | 4 | 3, 4, up to 10, up to 7 | up to 24 | Application 10 (estimate) |
| Activity page | 3 | every sign-in (40 to 60 or more), 5, up to 12 | 60 or more | Person (estimate) |
| Mentor Administration, roster | 3 | up to 14, up to 3, 6 | up to 23 | Status 14 (estimate) |
| Submission Admin, queue | 3 | 8, 9, 8 | 25 | Response status 9 (exact) |
| History panel, on a record | 3 | 5, about 1 to 10, up to 12 | up to 27 | Kind of change 12 (estimate) |
| My reports, Across the network | 3 | 2, up to 15, 3 | up to 20 | Status 15 |
| Marketing Management, list of lists | 3 | 2, 2, 2 | 6 | 2 (exact) |
| System Settings, change history | 2 | about 370, 4 | about 374 | Setting 370 (estimate) |
| My reports, Mine | 2 | 2, up to 15 | up to 17 | Status 15 |
| Client Management, record list | 2 | up to 12, 1 | up to 13 | Status 12 |
| Analytics, pages list | 2 | about 2 to 10, 3 | up to 13 | 10 (estimate) |
| Marketing Management, Campaigns | 2 | 6 intended, 5 | 11 | 6 |
| Workspace Directories, Partners | 2 | about 3 to 5, 7 to 8 | about 12 | 8 (estimate) |
| User Administration, accounts | 2 | 2, 4 | 6 | 4 (exact) |
| Marketing Management, a list's members | 2 | 4, 2 to 4 | up to 8 | 4 (exact) |
| Partner Management, record list | 2 | about 4, 1 | about 5 | 4 (estimate) |
| Email templates | 2 | 1, about 2 | 3 | 2 (estimate) |
| Client Administration, engagements | 1 | 12 | 12 | 12 (exact) |
| Partner Management, referred clients | 1 | up to 12 | 12 | 12 |
| Workspace Directories, Contacts | 1 | about 7 | 7 | 7 (estimate) |
| Marketing Management, Recipients | 1 | up to 6 | 6 | 6 |
| Event Administration, Registrants | 1 | 5 | 5 | 5 (exact) |
| Event Administration, conversion report | 1 | 5 | 5 | 5 (exact) |
| Training report | 1 | 5 | 5 | 5 (exact) |
| Marketing Management, Calls (two layouts) | 1 | about 1 to 5 | 5 | 5 (estimate) |
| Workspace Directories, Companies | 1 | 4 | 4 | 4 (estimate) |
| Event Administration, events list | 1 | 4 | 4 | 4 (exact) |
| User Administration, logins and their Contacts | 1 | 2 | 2 | 2 (exact) |
| Mentor Administration, login faults | 1 | 2 | 2 | 2 (exact) |
| My Email, inbox | 1 | 2 | 2 | 2 (exact) |
| Funder Management, record list | 1 | 1 | 1 | 1 (exact) |

What the inventory shows:

- A status list routinely has 12 to 15 choices: an engagement's status 12 (exact), a mentor's status 14, a report's status 15. A limit of 8 choices would close most status filters.
- The number of filters alone misleads. System Settings' Settings tab has 5 filters and 11 choices in all; the Activity page has 3 filters and more than 60 choices.
- The shared toolbar already holds two size rules that `UI-STANDARDS.md` does not state: tick boxes move into columns across the panel above 8 choices (`gridbar.js`, about line 544), and the Workspace Directories switch a several-choice filter to the scrolling list above 24 choices (`directory/frontend/app.js`, `LONG_LIST`).
- Many choice lists are built from the grid's own rows, so the count changes with the data.

Found on the way, not part of this design: Marketing Management's Campaigns grid declares a Status filter whose choices the server probably never sends (`campaignStatus` is not in `CAMPAIGN_ENUM_NAMES`, `campaigns/config.py`). Reported by a helper, not verified. For the coordinator as a possible fault.

## Options considered

How many looks a filter that chooses from a list may have:

- **A. A closed drop-down for every list.** Even rows of identical boxes on every grid. Choices are one press away, never visible at a glance.
- **B. Open tick boxes for every list.** Every choice visible. Marketing Management's Leads panel, with ten list filters, becomes taller than the window.
- **C. Keep GS6's looks and fix which question gets which.** Smallest change. A panel still mixes three looks.

## Rulings

- **FC1** (Doug, 12-15-26 01:38): "I like the tick box options when the number of columns is small, and none of the fields have a very large number of options. But if we cannot create a clean layout, or there are too many columns or options then we should switch to option A for that grid." Open tick boxes for a small grid; option A, for the whole grid, for a large one.
- **FC2** (Doug, 12-15-26 02:00): "a", in answer to "Which option, A or B, and do 30 and 15 suit you?", where the recommendation read "Option A, with 30 and 15". The rule counts the choices on the whole panel: open form when all the filters together hold 30 choices or fewer and no one filter holds more than 15; closed form otherwise. The shared toolbar decides, never the page. The numbers 30 and 15 are taken from the recommendation Doug chose; he did not restate them.
- **FC3** (Doug, 12-15-26 02:02): "a", in answer to "in the open form, how is a filter that takes only one value drawn?" Round buttons, running down, with "Any" first. Tick boxes stay for a filter that takes several values. No drop-down list appears in an open panel.
- **FC4** (Doug, 12-15-26 03:14): "a", in answer to "does a filter offer a choice for records whose value is blank?" A "Not set" choice, last in the list, shown only while some record is blank. On a grid the server filters, the server answers "blank" for each filter. The choice counts toward FC2's numbers. It settles open item 129's second question.
- **FC5** (Doug, 12-15-26 03:17): "a", in answer to "is a filter with nothing to choose shown or left out?" Left out, as release 0.474.1 built it; a filter that still holds a remembered choice stays, so it can be turned off. `UI-STANDARDS.md` gains the sentence, as a recorded exception to UI-8. It settles open item 129's first question.
- **FC6** (Doug, 12-15-26 13:38): "update docs and close. 137 passed". Doug's review on the Association's system, with `FILTER_FORMS` on (tasks 1 and 2, released to v0.484.2), passed. The pass covers what task 1's stop put to him: the closed form's details as built, the numbers 30 and 15, and "Any" as the one name for no filter. They are no longer proposals. Task 3 may run.

Decided by the session as drafts, told to Doug 12-15-26 02:02, no objection yet: the "no filter" choice is named "Any" on every grid; the count for FC2 is taken from the choices a filter offers when the panel opens.

## Chosen design

**One panel, one form.** The shared toolbar (`frontend/shared/gridbar.js`) draws a grid's filter panel in one of two forms and never mixes them. The page does not choose; it only declares its filters, as now.

**The rule (FC2).** When the panel opens, the shared toolbar counts the choices each list filter offers, leaving out "Any" and counting "Not set". Open form when the filters together hold 30 choices or fewer and no one filter holds more than 15. Closed form otherwise. A typed box is not counted and appears in either form. A filter left out because it has nothing to choose (FC5) is not counted.

**The open form (FC1, FC3).**
- Each filter is one column: its label, then its choices running down.
- A filter that takes several values is tick boxes. A filter that takes one value, a date or number step included, is round buttons with "Any" first.
- A filter with more than 8 choices runs its choices down two columns side by side, still under its one label. Choices never run across the panel in a row.
- No drop-down list and no scrolling list appears in an open panel.

**The closed form (FC1; details drawn in the mockup, https://claude.ai/artifact/3T8ueWUbiq7CFq9nagNRZn, proposed by the session, and passed by Doug as built, FC6).**
- Each filter is one box, 36 pixels high, the same width, packed across the panel in rows.
- The box says what is chosen: "Any" when nothing is; the chosen values in words while they fit; "3 chosen" beyond that. A filter that is on keeps the navy bar and bold label of UI-31, and its box takes a navy border.
- Pressing a box opens its list directly under it: the same tick boxes or round buttons the open form uses. A several-value list stays open while the member ticks; a one-value list closes on the choice. A press outside or Escape closes the list; a second Escape closes the panel.
- A list with more than 12 choices has the "Type to narrow this list" box at its top and scrolls. A shorter list has neither.
- One list open at a time. Keyboard as a menu (UI-34): Enter or Space opens, arrow keys move, Space ticks.

**In both forms.**
- The "no filter" choice reads "Any" on every grid (the session's draft, passed by Doug as built, FC6). A page's own wording ("All", "Anyone", "Everyone", "Any time", "All events") is no longer used.
- "Not set" (FC4) is the last choice of a filter while some record's value for it is blank. In the browser, the shared toolbar adds it itself for a filter declared with `field`. A filter declared with its own `test`, and a filter the server answers, adds it by declaration.
- A filter with nothing to choose is left out (FC5).
- The grid still follows each choice at once; the label, the count, Clear, Show everything and Close are unchanged.

**What a member's remembered filters do.** Nothing changes for them. Filter keys and values are unchanged, so a remembered choice shows in the new drawing. "Not set" is stored as one reserved value that no real choice can equal.

**What the declaration becomes.** A page declares what a filter is, never how it looks: several values or one, steps, or typed. `kind: "long"` is read as several (or one, with `many: false`), `wide` and `any` are ignored, and the Workspace Directories' `LONG_LIST = 24` rule goes. Task 1 reads the old declarations unchanged, so no page is touched until task 3 tidies them.

### The new text for `UI-STANDARDS.md`, UI-31 (made by task 3, not by this session)

Replace the bullet "**One kind of control for each kind of question, and no others:**" and its five sub-bullets with:

> - **A panel has one of two forms, and never a mixture** (Doug, 12-15-26, rulings FC1 to FC5, `prds/137-filter-consistency-plan.md`, replacing ruling GS6's five kinds of control after four panels looked "random"). The shared toolbar chooses the form by counting; a page never does.
>   - **The open form,** where the filters together offer 30 choices or fewer and no one filter offers more than 15: every choice is on the panel. Each filter is a column, its choices running down: tick boxes where several values may be chosen, round buttons with "Any" first where only one makes sense, a date or number step included. More than 8 choices run down two columns.
>   - **The closed form,** for every other grid: each filter is one box of one size, which says what is chosen in words, "Any" when nothing is. Pressing the box opens the same tick boxes or round buttons under it. A list of more than 12 choices has a small box that narrows it as the member types.
>   - **A typed box** only for a value no list could hold, such as a ZIP code or a city, in either form. Never two typed dates, never a typed number.
> - **"Any" is the one name for no filter,** on every grid.
> - **"Not set" finds the records with no value.** It is the last choice of a filter while some record's value is blank.
> - **A filter with nothing to choose is not offered,** and returns when it has a choice. A filter that still holds a remembered choice stays, so it can be turned off. This is a recorded exception to UI-8.

The Build paragraph's sentence "One declaration per filter gives its key, its label, its kind, …" keeps its words, with "its kind" read as: several values, one value, steps or typed. The Test line gains the new tests named in the tasks.

## Deliberately left out

- **Tick boxes for every list** (the option not chosen at FC3): a one-value filter stays one-value. No server learns to take several values.
- **The record Analytics tab's own row of drop-down lists** (`frontend/shared/analytics-drill.js`, `filterBar`, about line 359). It is hand-built, not declared to the shared toolbar. Reported by a helper, not verified. It is a matter for the grid conversion, open item 129.
- **A home page panel's filters,** which are tick items of its Options ▾ (UI-38) and not a filter panel.
- **Grids not yet converted** to the shared toolbar (open item 129).
- **The possible fault in Marketing Management's Campaigns Status filter,** named under the inventory, for the coordinator.
- **Changing which filters a grid has, their labels or their starting views.** Only the drawing changes.

## Tasks for the coordinator

### 1. `forms` — the shared toolbar draws the two forms

- **Name:** `forms` (branch `feat/137-filter-consistency-forms`).
- **What it delivers:** with the switch on, every grid's filter panel is drawn in the open form or the closed form by the rule of FC2, with round buttons for a one-value filter (FC3), "Any" as the one name for no filter, and the closed form as described under "Chosen design". A member's remembered filters show unchanged. With the switch off, every panel is as it is at v0.476.0.
- **Touches:** `frontend/shared/gridbar.js`, `frontend/shared/gridbar.css`, `tests/test_grid_toolbar.py`; for the switch, `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `core/branding.py` (how `UI_GRIDS` reaches the pages is the pattern; inferred, the builder confirms) and the System Settings test fixture that lists every setting. No page script and no application folder.
- **Depends on:** nothing. The helper converting the dashboard tables for release 0.476.0 (`feat/129-grid-standard-dashboard-tables`) touches `frontend/shared/charts.js`; the coordinator checks it has merged, or does not touch `gridbar.js`, before starting.
- **Switch:** `FILTER_FORMS`, off by default, read per request. Off restores today's panel.
- **Changes to a chapter's system:** none.
- **Checks:** tests under node for the count rule at its edges (30 and 31 in all; 15 and 16 in one filter; "Any" not counted; a typed box not counted; a left-out filter not counted), for each old `kind` mapping to tick boxes or round buttons, for the box's words ("Any", values, "3 chosen"), for the two columns above 8 and the narrowing box above 12, and that a remembered value survives. Keyboard and Escape behaviour by review (UI-34). On the Association's system with the switch on: Mentor Administration's roster and My reports open in the open form; Marketing Management's Leads and the Activity page in the closed form; no panel mixes forms.
- **Stop for Doug:** first a local copy showing the four grids of his screenshots, where he reviews the closed form's details (the box's words, the opened list, the narrowing box) and the numbers 30 and 15; then the Association's system with the switch on. Task 2 may be built meanwhile; task 3 waits for his pass.

### 2. `not-set` — a "Not set" choice for blank values

- **Name:** `not-set` (branch `feat/137-filter-consistency-not-set`).
- **What it delivers:** a member can filter any grid to the records whose status, type or other filtered value is blank (FC4). The choice shows only while some record is blank, last in its list, and counts toward FC2's numbers.
- **Touches:** `frontend/shared/gridbar.js` and `tests/test_grid_toolbar.py` (the choice, its reserved value, the automatic case for a filter declared with `field`). For grids the server filters and whose filtered field can be blank: `directory/service.py` and `directory/frontend/app.js` (the four Workspace Directories); `campaigns/router.py`, `campaigns/service.py` and `campaigns/frontend/app.js` (Leads and Review: Lead status, Lead Source); `comms/template_editor.py` and `frontend/shared/template-editor.js` (Category). Which other server-filtered filters can hold a blank is inferred, not verified: the builder reads each (User Administration's accounts, a list's members, Recipients, Client Administration's engagements, Settings history, the Activity page) and adds none where the value is never blank.
- **Depends on:** task 1 (the same shared file).
- **Switch:** `FILTER_FORMS`, the same switch. Off, no "Not set" is offered and no server is asked for blanks.
- **Changes to a chapter's system:** none. The server reads only.
- **Checks:** tests that the choice appears only while a row is blank, is last, is counted, is remembered and restored, and never collides with a real value named "Not set"; for each server touched, a test that the blank request reaches the chapter's system of record as an "is empty" condition and that a filter the grid does not declare is still refused (the Workspace Directories' rule in the root `CLAUDE.md`). On the Association's system: Funder Management's list offers Status with "Not set" while funders have no status; the Mentors directory finds mentors with no type.
- **Stop for Doug:** the Association's system, together with task 1's review. No separate stop.

### 3. `rule` — the written rule and the tidy-up

- **Name:** `rule` (branch `feat/137-filter-consistency-rule`).
- **What it delivers:** the rule is written where every session reads it, the switch is gone so every chapter has the two forms, and no page declares a look.
- **Touches:** `UI-STANDARDS.md` (UI-31, the exact text above, a new revision and change log row); `prds/grid-standard-plan.md` (GS6 marked replaced by FC1 to FC5; the recipe in § 5); `frontend/shared/gridbar.js`, `gridbar.css` and `tests/test_grid_toolbar.py` (the old drawing and the switch removed; the header comment's declaration format); the switch's lines in `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `core/branding.py` and the System Settings fixture; and every page script that declares `kind: "long"`, `wide` or `any`, to drop them: `activity/frontend/app.js`, `assignments/frontend/app.js`, `campaigns/frontend/app.js`, `campaigns/frontend/calls.js`, `campaigns/frontend/listview.js`, `campaigns/frontend/list-members.js`, `directory/frontend/app.js` (with `LONG_LIST`), `events/frontend/app.js`, `frontend/shared/history.js`, `frontend/shared/template-editor.js`, `myemail/frontend/app.js`, `news/frontend/app.js`, `ops/frontend/app.js`, `sessions/frontend/app.js`, `setup/frontend/app.js`, `users/frontend/app.js`, `users/frontend/contact-links.js`, `analytics/frontend/app.js`, `central/frontend/reports.js`, `reporting/frontend/app.js`. The list is from the inventory; the builder confirms it with a search. The root `CLAUDE.md`'s Conventions line on grids and `OPEN-ITEMS.md` item 129's two questions are the coordinator's to update.
- **Depends on:** tasks 1 and 2 released, and Doug's pass at task 1's stop. It touches many page scripts, so it runs alone, not beside another helper in those files.
- **Switch:** none after it; it removes `FILTER_FORMS`. To go back, revert the release.
- **Changes to a chapter's system:** none.
- **Checks:** a guard test that fails when a page script declares `wide`, `any` or `kind: "long"`; the existing `CONVERTED` guard still passes; the full suite. On the Association's system, the same four grids as task 1, with no switch set.
- **Stop for Doug:** he reads the new UI-31 text before it is merged. No live stop beyond task 1's.

### The section checked against the fixed list

- FC1 and FC2: task 1. FC3: task 1. FC4: task 2. FC5: already built in release 0.474.1; its sentence is written by task 3. The "Any" draft: task 1, tidied in task 3.
- No two tasks run side by side in the same files: 2 depends on 1, 3 on both.
- No task changes a chapter's system.
- Tasks 1 and 2 are switched off by `FILTER_FORMS`; task 3 by reverting its release.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 01:38 | Claude (Claude Code) | First version: the problem, the facts from Doug's four screens, options A to C, ruling FC1. |
| 0.2 | 12-15-26 01:48 | Claude (Claude Code) | The inventory of every grid's filters and choice counts, and what it shows. The mockup's link. |
| 0.3 | 12-15-26 02:00 | Claude (Claude Code) | Ruling FC2: the rule counts the panel's choices, 30 in all and 15 in one filter. |
| 0.4 | 12-15-26 02:02 | Claude (Claude Code) | Ruling FC3: round buttons for a one-value filter in the open form. Two drafts noted. |
| 0.5 | 12-15-26 03:14 | Claude (Claude Code) | Ruling FC4: a "Not set" choice for blank values. |
| 1.0 | 12-15-26 03:17 | Claude (Claude Code) | Ruling FC5. The chosen design, the new UI-31 text, what is left out, and the tasks for the coordinator. "Where we stopped" removed: the plan is finished. |
| 1.1 | 12-15-26 13:38 | Claude (Claude Code) | Ruling FC6: Doug's review on the Association's system passed; the closed form's details, the numbers 30 and 15 and "Any" are confirmed. Task 3 may run. |
