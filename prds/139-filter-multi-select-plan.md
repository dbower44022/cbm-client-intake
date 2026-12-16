# Filters that take several values — plan (#139)

Last Updated: 12-16-26 02:04 · Revision 1.1 — change log at the end.

## The problem, in Doug's words

Doug, 12-15-26 12:57: "I need to start a new design session around filters. Some of the filters that only select one option need to be changed to multi-select".

Doug, 12-15-26 13:03: "I want to know why some lists were set to single selection, and others are multi-select?  Isn't multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values?"

## Facts

- Verified, read from `prds/137-filter-consistency-plan.md` at `d13e5114` (v0.484.2): ruling FC3 draws a filter that takes one value as round buttons with "Any" first, and a filter that takes several values as tick boxes.
- Verified, read from `prds/grid-standard-plan.md` § 2 at `d13e5114`: ruling GS6 (12-14-26) says "Tick boxes where several values may be chosen. A single-choice list where only one makes sense, Yes or No questions included." It gives no test for "only one makes sense" and names no filter.
- Verified, by a search of the page scripts at `d13e5114`: about 56 filters are declared `kind: "one"`, 22 `kind: "several"`, 11 `kind: "long"` (8 of those with `many: false`, one value), 9 `kind: "steps"`. No declaration of a one-value filter carries a comment giving a reason, apart from the Yes or No filters and the starting views.
- Verified, `git log -S` on the page scripts: the one-value declarations entered on 12-14-26, in the commits that moved each grid to the shared toolbar.
- Inferred, from `prds/grid-standard-plan.md` line 73 (Leads "Before: … a filter row of single-choice lists" and "After: … (single-choice lists)"), not checked grid by grid: each conversion kept the filter as it was. A filter that was a drop-down list before the grid standard stayed a one-value filter; a filter that was tick boxes stayed several. No one decided, filter by filter, that one value was right.
- Verified, read from the page scripts at `d13e5114`: some one-value filters offer choices that are not values of one field. Event Administration's Show (Needs review, Shown or scheduled, Upcoming, Past; starts on Shown or scheduled) tests each choice by its own rule. Central services' Reports' Status offers Open and Closed, which are groups, beside the thirteen statuses. Its Owner offers Me and No owner beside the names; its Target release offers Missed its target, Out of turn and No target beside the dates. Leads' Assigned to offers Mine and Nobody yet. Leads' In a campaign offers Yes, any campaign and No campaign yet beside each campaign.
- Verified, same reading: a several-value filter may already hold a starting value (Marketing Management's list of lists, Status, `start: ["Active"]`), so a starting view does not by itself require one value.
- Verified, read from `UI-STANDARDS.md` revision 0.45, UI-31: "No box ticked means no filter. A tick-box filter with nothing ticked, or with every box ticked, hides nothing".
- Verified, `frontend/shared/gridbar.js` line 425: a page's own test is called once for each row with the whole list of ticked values, never once for each value.
- Verified, `frontend/shared/gridbar.js` line 479, and by the helper for each page: the shared toolbar does not turn a list into query text. Each page builds its own request. Only User Administration's Type sends a repeated parameter; the Workspace Directories send a list inside one parameter; every other page would send the values joined by commas by accident. A value that holds a comma, such as a batch name, cannot survive that.
- Reported by the helper, `frontend/shared/gridbar.js` lines 284 to 291 and 376, not re-read: a remembered single text for a filter now declared several becomes a list of that one text, and a starting value written as one text does the same. No conversion of remembered filters is needed.
- Reported by the helper: every grid reads filter values from its page's address unless it declares otherwise. Links that carry a one-value filter today: the Training buttons (`/courses/?app=`, Application), Marketing Management's Imports (`#prospects?batch=`), Event Administration's door to the email templates (`?set=events`).
- Inferred, from the kickoff prompt, not yet read in the code: the facts under "Facts established" in `coordination/kickoff/139-filter-multi-select.md`.

## The filters in question

Read on 12-15-26 by a read-only helper from the page scripts and the server code at `d13e5114`, each with file and line. Four of its findings were re-read by this session (`gridbar.js` lines 425 and 479, `campaigns/leads.py` line 143, `activity/router.py` line 77); the rest is the helper's report, not re-read. A builder re-reads each before changing it.

**Left at one value by FM2 (a Yes or No question):** Leads' Replied, not yet converted; the list of lists' In Constant Contact; System Settings' Overridden, Needs a restart and Read-only; the Workspace Directories' Yes or No fields; Available Mentors' Has capacity; Login faults' Acknowledged.

**Applied in the browser by `field` — the declaration alone changes:** Marketing Management's Calls (Campaign) and list of lists (Type); Central services' Reports (Kind, Chapter); My reports (Kind); the Training center (Application, Team); System Settings (Read by); Mentor Administration's roster (Record, Type); Analytics' metric library (Record type, Applies to, Source, Shape) and pages list (Where it appears, Source).

**Applied in the browser by the page's own test — the test must be rewritten.** The shared toolbar calls a page's test once for each row with the whole list of ticked values, so a test written for one value fails silently:
- Hides every row: Central services' Reports (Status, Priority, Owner, Target release); My reports (Status); the Training center (Status, Reminder); Available Mentors (Type); the History panel on a record (Person).
- Shows every row, so the filter does nothing: Event Administration (Show); My Email (Show); Logins and their Contacts (Show).
- Gives a wrong answer: My reports (Following).
- Event Administration's page also compares the filter's value with one text when it turns Show to Needs review for a visit (`events/frontend/app.js`, about line 177).

**Applied on the server — the server must accept several values:**
- The Workspace Directories (Company type, Contact type, Mentor Status, Mentor Type, Partnership status, Partnership type): the server already takes a list. Declaration only.
- A campaign's Recipients (Status); a list's members (Reachable by, Brought in by); User Administration's accounts (Status: Active, Inactive); Settings history (Setting); the email templates (Category): easy, "equals" becomes "one of".
- Leads and Review (Level, Lead status, Lead Source, Service area: easy. Stopped because, Batch, Assigned to: moderate, each mixes "has none" with values, and Batch matches by "contains"). All pass through one reader, `LeadQuery.from_params`, which keeps one text per filter; the same reader serves the export, "select all matching" and the address after `#`. All of it changes together.
- Hard: Leads' and Review's In a campaign (Yes, No and a campaign each run a different query); the activity page's Person (one person is resolved to a set of names, and the system sign-in runs a different query).

**Neither plainly a list nor plainly Yes or No — settled as drafts, see Rulings:** the email templates' Template set (one choice, Event emails); Client, Partner and Funder Management's Mail (one choice, Unread only); Analytics' On a page (Used on a page, Not on any page); User Administration's Status (Active, Inactive).

## Rulings

Prefix: FM.

- **FM1** (Doug, 12-15-26 13:10): "a", in answer to "Which option, A or B?", where option A read "A rule. A filter that chooses from a list takes several values, unless a stated reason makes one value the only sensible answer. The reasons are written into `UI-STANDARDS.md` UI-31, and every one-value filter must fit one of them." His own words for the rule, 12-15-26 13:03: "multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values".
- **FM2** (Doug, 12-15-26 13:20): "a", in answer to "Which option, A or B?", where option A read "two reasons only. These filters take several values too. Ticked choices always mean 'any of these'." The two reasons that keep a filter at one value: a Yes or No question; a date or number step. A filter whose choices are views or groups (Event Administration's Show, My Email's Show, Central services' Reports' Status, Leads' Assigned to, My reports' Following) takes several values. Doug did not object to the two reasons, which were put to him as settled unless he objected.
- **FM3** (Doug, 12-15-26 13:38): "a", in answer to "Which option, A, B or C?", where option A read "after task 3. This topic starts once task 3 is released." This topic is built after topic 137's task 3 is released, against the one drawing of the panel, with the setting `FILTER_FORMS` gone.

- **FM4** (Doug, 12-15-26 14:15): "a", in answer to "Which option, A or B?", where option A read "build both, as this topic's last tasks. The easy filters are released first; these two follow, each as its own task." The activity page's Person and Leads' and Review's In a campaign take several values, each built as its own task after the others.

- **FM5** (Doug, 12-16-26 01:57): "topic 139 - Use your recommendation", in answer to a question put to him with three options; the recommendation was option B. Made after tasks 1 to 6 were built, when FM2's "any of these" met UI-31's "every box ticked hides nothing". UI-31 says a tick-box filter with every box ticked hides nothing. That holds where the choices cover every row, as statuses do. On three filters the choices are views that do not cover every row:
  - My Email's Show (Unread; Awaiting your reply);
  - Logins and their Contacts' Show (Differs from its Contact; Has no Contact);
  - Following on Across the network (Reports I follow; Reports I support; My own reports).

  On those three, every box ticked still filters: the member sees only the rows that fit a ticked choice, and the grid says "Filtered by". The example put to Doug: an inbox of 100 messages, 10 unread, 5 awaiting a reply, 2 both; ticking both boxes shows the 13 that are unread or awaiting, not all 100. Every other filter keeps "every box ticked is no filter", Event Administration's Show and every Status filter among them. Written into `UI-STANDARDS.md` UI-31 at revision 0.47, by the task that built it.

Decided by the session as drafts, told to Doug 12-15-26 13:40; he answered the question that followed and raised no objection:

- **A filter with one choice stays at one value** (the email templates' Template set; Client, Partner and Funder Management's Mail; Leads' Replied, not yet converted). Forced by the shared toolbar: verified, `frontend/shared/gridbar.js` lines 299 to 304, a several-value filter with every box ticked counts as no filter, so a single tick box could never filter.
- **A Yes or No question asked in other words stays at one value** (User Administration's Status: Active, Inactive, which the server reads as one true-or-false field; Analytics' On a page: Used on a page, Not on any page). It falls under FM2's first reason. A filter over a field's values takes several values however few they are today (Kind: Problem, Idea; Type: Dynamic, Static), because the count of values can grow and the rule must not change with the data.
- **Built behind a setting, off by default,** as this repository requires of every change, switched on at the Association's system for Doug's review, then at Cleveland's production.
- **Several values reach a server as a repeated parameter,** the form User Administration's Type already uses, never joined by commas, so a value that holds a comma survives.

## Options considered

- **A rule, or a list of filters** (FM1). A rule: every grid alike, the question never returns, the largest change. A list: small and quick, but the next filter is still one-value by accident. Doug chose the rule.
- **Which reasons keep one value** (FM2). Two reasons only (a Yes or No question; a date or number step): one meaning for tick boxes, some overlapping pairs. A third reason for filters whose choices are views or groups: no overlapping pairs, but a judgement call for each new filter. Doug chose two reasons only.
- **The order with topic 137's task 3** (FM3). After it: one drawing to build against, a wait. Before it: no wait, every filter checked twice. Folded into it: each page edited once, a tidy-up turned into a change of behaviour. Doug chose after.
- **The two hard filters** (FM4). Built last in this topic: no exceptions, the most server work. Left as recorded exceptions: a smaller topic, two filters with round buttons for a reason a member cannot see. Doug chose to build them.

## Chosen design

**The rule.** A filter that chooses from a list takes several values. Ticked choices mean "any of these". A filter keeps one value only for one of these reasons, and its declaration names the reason:

- **A Yes or No question,** in those words or others (Has capacity; Active or Inactive; Used on a page or Not on any page).
- **A date or number step** (Last 30 days; 70 or more).
- **One choice only** (Unread only; Event emails). A single tick box could never filter, because a several-value filter with every box ticked counts as no filter.

A filter over a field's values takes several values however few the values are today.

**What the member sees.**

- Each changed filter is tick boxes with no "Any" row, in the open form and under its box in the closed form (topic 137's rulings FC1 to FC3, unchanged). Nothing ticked, or everything ticked, hides nothing (UI-31), except on the three filters of FM5, where every box ticked still filters.
- The closed form's box says the chosen values in words while they fit, then "3 chosen" (topic 137, unchanged).
- The label still names the filter and never its values: "Filtered by: Status, Type".
- A choice the member made before the change arrives as one ticked box. Nothing is lost.
- A grid that opens narrowed still does: Event Administration's Show opens with Shown or scheduled ticked; Logins and their Contacts opens with Differs from its Contact ticked. Clear returns there; Show everything removes it.
- Where a filter mixes groups and values, a row is shown when it fits any ticked choice. On Central services' Reports, ticking Open and Fixed shows every open report and every fixed one. On Leads, ticking Mine and Nobody yet shows both.
- "Not set" (topic 137's ruling FC4) is one more box and joins the same "any of these".
- A link that carries one value for a filter still works: the Training buttons (Application), Marketing Management's Imports (Batch), Event Administration's door to the email templates.
- Event Administration still turns Show to Needs review alone for the visit while an event waits, without saving it.
- Exports that follow the filters (Leads, a campaign's Recipients, the activity page) follow the several values.

**How it is built.**

- **The declaration.** A converted filter is declared as several values. A filter left at one value carries `why`, one of `yes-no`, `steps` or `one-choice`. A test fails on a one-value filter with no `why`, so the rule cannot erode.
- **The setting.** `FILTER_SEVERAL` (the coordinator may rename it), off by default, read per request, reaching the pages the way `FILTER_FORMS` did (`core/branding.py`). A converted filter is also marked with what it was (`was: "one"`). While the setting is off, the shared toolbar reads a marked filter as one value, so the panel is exactly as before. The last task removes the setting and the marks.
- **A page's own test.** The shared toolbar hands a test the whole list of ticked values (verified). Every rewritten test passes a row that fits any of them, and accepts one text as well as a list, so it is right with the setting on or off. The shared toolbar gains one helper that turns either into a list.
- **To a server.** Several values travel as a repeated parameter, the form User Administration's Type already uses, built by one helper in the shared toolbar that every page calls in place of its own joining. A server reads one value or several alike, and still applies only a filter the grid declares. A page's address reads a repeated name as a list (already so, reported by the helper); the address after `#` on Leads and Review is changed to do the same.
- **Remembered filters.** No conversion (reported by the helper, `gridbar.js` lines 284 to 291; task 1 proves it with a test).

### The new text for `UI-STANDARDS.md`, UI-31 (made by task 7, not by this session)

In the bullet topic 137 wrote for the open form, replace "tick boxes where several values may be chosen, round buttons with "Any" first where only one makes sense, a date or number step included" with "tick boxes for a filter that chooses from a list, round buttons with "Any" first for a filter that takes one value". Then add, after the "Not set" bullet:

> - **A filter that chooses from a list takes several values** (Doug, 12-15-26, rulings FM1 to FM4, `prds/139-filter-multi-select-plan.md`: "multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values"). Ticked choices mean "any of these", also where the choices are views or groups, such as *Open* beside *Fixed*, or *Mine* beside *Nobody yet*.
> - **A filter takes one value only for one of three reasons,** and its declaration names the reason: a Yes or No question, in those words or others; a date or number step; a filter with one choice only. A filter over a field's values takes several however few the values are.

**Task 7 keeps the FM5 sentences.** UI-31's bullet "No box ticked means no filter" has carried, since revision 0.47, the exception of ruling FM5, from "**Exception: three filters whose choices are views that do not cover every row**" to "not all 100." Task 7 leaves those sentences as they are and adds FM5 to the rulings its new bullet cites ("rulings FM1 to FM5").

**How FM5 is built, and what task 7 does with it.** The shared toolbar reads every box of a fixed list as no filter (`completeOptions` in `frontend/shared/gridbar.js`). Each of the three filters therefore gives its choices by a function that hands back its fixed list, and carries `views: true`, which no script reads: it marks the exception for `tests/test_filter_several_views.py`, which fails on a fourth. For a list given by a function the toolbar no longer drops a value outside the list, so each page does it itself (`knownAddress` for the address, `dropUnknown` for the member's memory, the same few lines in `myemail/frontend/app.js`, `users/frontend/contact-links.js` and `reporting/frontend/app.js`). Task 7 owns the shared toolbar and may replace all of that with one declared flag that the toolbar reads ("every box ticked still filters"), keeping the fixed lists; the tests in `tests/test_filter_several_views.py` say what must still hold. When task 7 removes the `was` marks it leaves `views: true`, or its replacement, in place.

The Build paragraph gains: "A page's own test receives the list of ticked values and passes a row that fits any of them. Several values reach a server as a repeated parameter, built by the shared toolbar." The Test line gains the tests named in the tasks.

## Deliberately left out

- **"All of these".** Ticked choices never mean a record must fit every one. Not asked for.
- **Splitting a mixed filter in two,** such as In a campaign into "In any campaign" and "Which campaign". FM2 keeps each filter whole.
- **A warning for overlapping ticks,** such as Open with New. The cost FM2 accepted.
- **Date and number steps taking several values.** FM2.
- **Marketing Management's three older Lists screens,** not on the shared toolbar.
- **Filters kept in a home page panel's Options ▾** (UI-38). Each is already its own tick.

Found on the way, for the coordinator, not part of this design: `GET /prospects/counts` (`campaigns/router.py`, about line 1045) is called by no page (reported by the helper, not verified); `campaigns/frontend/list-members.js` about line 137 tests a filter's value for truth, which an empty list passes; the comment at `frontend/shared/gridbar.js` lines 472 to 473 says a list is "sent as a repeated parameter" though the toolbar sends nothing.

## Tasks for the coordinator

Line numbers and file lists below were read at `d13e5114`, before topic 137's task 3. Task 3 rewrites the declarations (`kind: "long"` goes), so each builder reads the files again. Tasks 2, 3, 4 and 6 touch no file in common and may run side by side once task 1 is released.

### 1. `toolbar` — the shared piece and the setting

- **Name:** `toolbar` (branch `feat/139-filter-multi-select-toolbar`).
- **What it delivers:** nothing a member sees. The setting exists; the shared toolbar reads a filter marked `was: "one"` as one value while the setting is off and as several while it is on; pages have one helper that turns a filter's value into a list and one that builds a request with repeated parameters.
- **Touches:** `frontend/shared/gridbar.js`, `tests/test_grid_toolbar.py`; for the setting, `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `core/branding.py` and the System Settings test fixture that lists every setting (the pattern is `FILTER_FORMS`; the builder confirms). No page script.
- **Depends on:** topic 137's task 3 released (FM3).
- **Switch:** `FILTER_SEVERAL`, off by default, read per request. Off, every panel is as task 3 left it.
- **Changes to a chapter's system:** none.
- **Checks:** tests under node that a marked filter is round buttons with the setting off and tick boxes with it on; that a remembered single text arrives as one ticked box and a remembered list, with the setting off, as its first value; that a starting value written as one text starts as one ticked box; that the request helper repeats a parameter for each value and keeps a value holding a comma whole; that an address with a repeated name is read as a list. The comment at lines 472 to 473 corrected.
- **Stop for Doug:** no stop.

### 2. `browser` — the filters the browser applies, and the Workspace Directories

- **Name:** `browser` (branch `feat/139-filter-multi-select-browser`).
- **What it delivers:** with the setting on, a member ticks several values in: Marketing Management's Calls (Campaign) and list of lists (Type); Central services' Reports (Kind, Status, Chapter, Priority, Owner, Target release); My reports (Kind, Status, Following); the Training center (Status, Reminder, Application, Team); Mentor Administration's roster (Record, Type); Analytics' metric library (Record type, Applies to, Source, Shape) and pages list (Where it appears, Source); Available Mentors (Type); the History panel on a record (Person); Event Administration (Show); My Email (Show); Logins and their Contacts (Show); the Workspace Directories (Company type, Contact type, Mentor Status, Mentor Type, Partnership status, Partnership type). Every filter left at one value on these pages carries its `why`.
- **Touches:** `campaigns/frontend/calls.js`, `campaigns/frontend/listview.js`, `central/frontend/reports.js`, `reporting/frontend/app.js`, `courses/frontend/assets/center.js`, `mentoradmin/frontend/app.js`, `analytics/frontend/app.js`, `assignments/frontend/app.js`, `frontend/shared/history.js`, `events/frontend/app.js`, `myemail/frontend/app.js`, `users/frontend/contact-links.js`, `users/frontend/app.js` (Status's `why` only), `sessions/frontend/app.js` (Mail's `why` only), `directory/frontend/app.js`; the tests `tests/test_grid_central.py`, `tests/test_grid_training.py`, `tests/test_grid_analytics.py`, `tests/test_grid_history_group.py`, `tests/test_grid_events.py`, `tests/test_grid_directories.py`, `tests/test_grid_sessions.py`. No server file: the Workspace Directories' server already takes a list (`directory/service.py` lines 342 to 357, reported by the helper).
- **Depends on:** task 1.
- **Switch:** `FILTER_SEVERAL`. Off, each filter is one value as before; each rewritten test accepts one text.
- **Changes to a chapter's system:** none.
- **Checks:** for every page test rewritten, a test under node with two ticked values that shows the rows fitting either, and with one text that shows what it showed before. The thirteen that fail silently today are named in "The filters in question"; each gets its own test, the mixed ones with a group and a value ticked together (Open with Fixed; Me with No owner; Missed its target with a date; Needs review with Past). Event Administration: the visit still shows Needs review alone and is not saved. The Training buttons still open the Training center on one Application. On the Association's system with the setting on: Central services' Reports, the Training center, Event Administration, the Mentors directory and Mentor Administration's roster, two values ticked in each, the count checked against the rows.
- **Stop for Doug:** the Association's system with the setting on, together with tasks 3 and 4. He ticks several values on the grids he uses and says whether any filter should go back to one value.

### 3. `server-small` — a list's members, Settings history, the email templates

- **Name:** `server-small` (branch `feat/139-filter-multi-select-server-small`).
- **What it delivers:** with the setting on, a member ticks several values in: a list's members (Reachable by, Brought in by); System Settings' Settings tab (Read by) and Settings history (Setting); the email templates (Category). Template set keeps one value, with its `why`.
- **Touches:** `campaigns/frontend/list-members.js`, `campaigns/lists_router.py`; `setup/frontend/app.js`, `setup/router.py`, `core/settings_store.py`; `frontend/shared/template-editor.js`, `comms/template_editor_router.py`, `comms/template_editor.py`; their tests (`tests/test_grid_marketing.py` is shared with task 4: this task adds its tests in a new file, `tests/test_filter_several_small.py`).
- **Depends on:** task 1.
- **Switch:** `FILTER_SEVERAL`. Each server accepts one value or several, so off needs no server change back.
- **Changes to a chapter's system:** none. The servers read only.
- **Checks:** for each server route, a test that two values return the rows fitting either, that one value returns what it did, that "None of these" or "Not set" joins the others as "or", and that an unknown value is still refused where it was (Reachable by answers 400 today). The truth test at `list-members.js` about line 137 corrected. On the Association's system: a list's members with Email and Text ticked; Settings history with two settings ticked.
- **Stop for Doug:** with task 2's stop.

### 4. `leads` — Leads, Review and a campaign's Recipients

- **Name:** `leads` (branch `feat/139-filter-multi-select-leads`).
- **What it delivers:** with the setting on, a member ticks several values on Leads in Assigned to, Level, Lead status, Stopped because, Lead Source, Batch and Service area; on Review in Lead Source, Batch and Service area; on a campaign's Recipients in Status. The export, "select all matching" and the page's address follow the several values. In a campaign keeps one value until task 5; Replied, not yet converted keeps one value, with its `why`.
- **Touches:** `campaigns/frontend/app.js`, `campaigns/frontend/imports.js` (its link to a batch), `campaigns/leads.py`, `campaigns/router.py`, `tests/test_grid_marketing.py` and the tests of `campaigns/leads.py`. The builder reads `campaigns/CLAUDE.md` and `prds/prospect-marketing/rulings.md` first; one session on that arc at a time.
- **Depends on:** task 1.
- **Switch:** `FILTER_SEVERAL`. The server accepts one value or several.
- **Changes to a chapter's system:** none. The server reads only.
- **Checks:** tests of `LeadQuery.from_params` and `build_where` for each filter with two values; for Assigned to with Mine, Nobody yet and a team member's id in every pair; for Stopped because with Still being worked beside a reason; for Batch with two names, one holding a comma, through the request, the export, the body of "select all matching" and the address after `#`; that the Review queue still forces its own status. A test that the export's rows equal the grid's for the same ticks. On the Association's system: Leads with two statuses and two sources ticked, the count compared with the two single counts; the export opened and its rows counted.
- **Stop for Doug:** with task 2's stop.

### 5. `in-a-campaign` — Leads' and Review's In a campaign

- **Name:** `in-a-campaign` (branch `feat/139-filter-multi-select-in-a-campaign`).
- **What it delivers:** with the setting on, a member ticks several of Yes, any campaign; No campaign yet; and the campaigns by name, on Leads and on Review, and sees every lead that fits any tick.
- **Touches:** `campaigns/leads.py`, `campaigns/frontend/app.js`, their tests.
- **Depends on:** task 4 released (the same files).
- **Switch:** `FILTER_SEVERAL`.
- **Changes to a chapter's system:** none.
- **Checks:** tests for two campaigns ticked (the union, each lead once, sorted as the grid sorts); a campaign with No campaign yet; Yes with No (no filter); the cap on a campaign's leads still reported in words when it is reached; the export and "select all matching" for the same ticks. On the Association's system: two campaigns ticked, the count compared with each alone less the leads in both.
- **Stop for Doug:** the Association's system, with task 6's.

### 6. `activity-person` — the activity page's Person

- **Name:** `activity-person` (branch `feat/139-filter-multi-select-activity-person`).
- **What it delivers:** with the setting on, a member of the System Management Team ticks several people on the activity page and sees what any of them changed, the system sign-in among them.
- **Touches:** `activity/frontend/app.js`, `activity/router.py`, `activity/service.py`, their tests. If the page's declaration turns out to live in `frontend/shared/history.js`, this task waits for task 2's release.
- **Depends on:** task 1.
- **Switch:** `FILTER_SEVERAL`.
- **Changes to a chapter's system:** none. The server reads only.
- **Checks:** tests for two people; a person with the system sign-in; the rule "a person, or both dates" met by any ticked person; the limit of lines still reported in words; the download holding the lines shown. On the Association's system: two people ticked over the last 7 days, the lines compared with each person alone.
- **Stop for Doug:** the Association's system, with task 5's.

### 7. `rule` — the written rule, and the setting removed

- **Name:** `rule` (branch `feat/139-filter-multi-select-rule`).
- **What it delivers:** every chapter has the several-value filters with no setting; the rule is in `UI-STANDARDS.md`; a one-value filter without a stated reason fails a test.
- **Carries ruling FM5:** the exception already in UI-31 stays word for word; the three filters keep filtering with every box ticked once the setting is gone (`tests/test_filter_several_views.py`); see "Task 7 keeps the FM5 sentences" above.
- **Touches:** `UI-STANDARDS.md` (UI-31, the text above, a new revision and change log row); `frontend/shared/gridbar.js` and `tests/test_grid_toolbar.py` (the setting and the `was` mark no longer read; the guard test for `why`); every page script of tasks 2 to 6 (the `was` marks removed); the setting's lines in `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `core/branding.py` and the System Settings fixture. It runs alone.
- **Depends on:** tasks 2 to 6 released, the setting on at Cleveland's production, and Doug's pass at both stops.
- **Switch:** none after it. To go back, revert the release.
- **Changes to a chapter's system:** none.
- **Checks:** the guard test; the full suite; on the Association's system, two of task 2's grids with no setting.
- **Stop for Doug:** he reads the new UI-31 text before it is merged.

### Switching the setting on

Not a task for a helper. `FILTER_SEVERAL` is switched on in System Settings at the Association's system after tasks 2, 3 and 4 are released, for Doug's review, and at Cleveland's production after his pass. Each is a change to a live system and needs Doug's go in words. The chapters on the `release` branch receive the code at the next cut with the setting off.

### The section checked against the fixed list

- FM5: built after task 6 on the branch `feat/139-filter-multi-select-every-box`; task 7 keeps its sentences in UI-31 and its three filters.
- FM1: tasks 2 to 6 convert, task 7 writes the rule and its guard. FM2: the `why` marks in tasks 2 to 4, the "any of these" tests in tasks 2 to 6. FM3: task 1's dependency. FM4: tasks 5 and 6. The four drafts: one choice and Yes or No in other words, tasks 2 to 4; the setting, task 1; the repeated parameter, task 1 and tasks 3 to 6.
- Tasks 2, 3, 4 and 6 share no file (task 3 keeps its tests out of `tests/test_grid_marketing.py`). Task 5 follows task 4. Task 7 runs alone.
- No task changes a chapter's system; switching the setting on is named above.
- Tasks 1 to 6 are switched off by `FILTER_SEVERAL`; task 7 by reverting its release.
- Task 1 can be built from its entry and "How it is built" alone.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:00 | Claude (Claude Code) | Skeleton, with the first question. |
| 0.2 | 12-15-26 13:08 | Claude (Claude Code) | Doug's second statement; why the one-value filters exist (GS6, the conversion of 12-14-26); the question of rule or list. |
| 0.3 | 12-15-26 13:16 | Claude (Claude Code) | Ruling FM1 (the rule). Facts on filters whose choices are views or groups. The question of the reasons. |
| 0.4 | 12-15-26 13:21 | Claude (Claude Code) | Ruling FM2 (two reasons only). |
| 0.5 | 12-15-26 13:25 | Claude (Claude Code) | The helper's inventory: "The filters in question", and the facts on the shared toolbar. |
| 0.6 | 12-15-26 13:40 | Claude (Claude Code) | Ruling FM3 (after topic 137's task 3). Four drafts by the session. The question of the two hard filters. |
| 1.0 | 12-15-26 14:17 | Claude (Claude Code) | Ruling FM4 (the two hard filters are built). Options considered, the chosen design, the text for UI-31, what is left out, and "Tasks for the coordinator". "Where we stopped" removed: the plan is finished. |
| 1.1 | 12-16-26 02:04 | Claude (Claude Code) | Ruling FM5 (Doug, 12-16-26 01:57): on three filters whose choices are views, My Email's Show, Logins and their Contacts' Show, and Following on Across the network, every box ticked still filters. "What the member sees" follows; how it is built and what task 7 must keep are added to the UI-31 section and to task 7. |
