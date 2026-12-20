# The grid standard — one toolbar, one filter panel — plan

Last Updated: 12-19-26 02:26 · Revision 1.10 — see the change log at the end.

**Status: the pilot was accepted by Doug on a local copy (12-14-26: "the pilot is good") and released in v0.471.0. The releases after it, up to v0.474.0, convert the grids marked Done in § 6. A dashboard's ranked list and two-field table are converted on their branch (12-15-26, not yet released), and the home page's dashboard tables are plain lists (ruling GS12). Marketing Management's three old Lists screens are converted on their branch (Doug, 12-17-26: convert them, not retire them; not yet released). The System Settings Integrations tables are left by decision, and the clean-up of `grid.js` is what remains.**

This plan records Doug's rulings GS1 to GS11 of 12-14-26 and GS12 of 12-15-26 (GS6 is replaced by rulings FC1 to FC5 of 12-15-26, `prds/137-filter-consistency-plan.md`), the pilot built from them, the recipe for converting a grid, and the grids still to convert. The rule the member sees is `UI-STANDARDS.md` UI-31, with UI-5 and UI-38; where this plan and that file differ, that file governs.

## 1. Why

Two reviews on 12-13-26 listed every grid in the product, 99 of them. Every page built its own filter controls, its own count and its own "nothing found" message. Filters came as single-choice lists, tick-box lists, loose tick boxes, toggle buttons, date pickers, typed boxes, clickable counts and filters that were on by default. The rule of 12-12-26 (one drop-down list per filter, marked in place) could not hold the larger grids: Leads has twelve filters. Doug chose the Chapter News model for every grid: one Filter button that opens one panel.

## 2. The rulings (Doug, 12-14-26, 00:04 to 00:17)

**GS1. One toolbar above every grid, in one order.** Left to right: Filter, Clear, the label and the count, the search box with its own Clear, the page's own actions (its main button and Other Actions ▾, as today), and Options ▾ at the right end. Nothing sits below a grid: the footer with Clear sort and Reset columns is gone. Doug: "You are spreading stuff all over the place! Users hate that."

**GS2. The filter model is the Chapter News one, for every grid that has a filter.** One button, Filter, opens one panel holding every filter for that grid. This replaces UI-31's "filters are drop-down lists, one per filter, marked in place" (ruled 12-12-26). Doug reversed it on purpose, after seeing that a toolbar cannot hold a grid's filters.

**GS3. Clear is a button beside Filter, always present** (UI-8). One click returns the grid to its starting view. Clearing never needs the panel open. As first ruled, a press at the starting view said so in a pop-up; GS11 withdrew that.

**GS4. The label names what is filtered and never the values.** "Filtered by: Status, Audience"; with more than three names, the first three, then "and N more". The count follows: "Filtered by: Status, Audience · 12 of 184 items". With nothing hidden there is no "Filtered by", only the count: "184 items". The noun follows the grid. A search in progress is said in the count the way UI-31 already worded it, not as a filter name.

**GS5. A grid may open already narrowed.** Client Administration's engagements open on three statuses. Then Clear returns to that starting view; the label shows whenever rows are hidden, the starting view included; and the panel has one more button, Show everything, which removes every filter, the starting ones included.

**GS6. Replaced by rulings FC1 to FC5** (Doug, 12-15-26, `prds/137-filter-consistency-plan.md`, #137), after four panels built to it looked "random": the page chose each filter's control, so one panel mixed open tick boxes, closed drop-down lists and scrolling lists. A panel now has one of two forms, the open form or the closed form, chosen by the shared toolbar by counting the choices; "Any" is the one name for no filter; "Not set" finds the records with no value; a filter with nothing to choose is not offered. The rule is `UI-STANDARDS.md` UI-31. What still stands of GS6: Each filter has a visible label in plain words. The panel says how many rows match as choices change, has Clear, Show everything (only where GS5 applies) and Close, closes on Escape with focus back on Filter, is fully usable by keyboard (UI-34), and takes the full width on a narrow window (UI-35).

GS6 as ruled on 12-14-26, kept for the record and no longer in force: "Inside the panel, one kind of control for each kind of question, and no others. Tick boxes where several values may be chosen. A single-choice list where only one makes sense, Yes or No questions included. A list of steps for a date or a number ("Last 7 days", "Last 30 days", "This year"; "Fit at least 70"), never two typed date boxes or a typed number. A typed box only for a value no list could hold (a ZIP code, a city). Where the choices run into dozens, a list that scrolls inside the panel with a small box that narrows it as the member types."

**GS7. Options ▾ on a grid holds the choices about the grid itself that are not filters.** Clear sort, Reset columns, and, where a grid has them, the controls that look like filters but change what the grid is, such as "Include archived", "Show names", or which columns show. The same look, keyboard behaviour and tick-item convention as a home page panel's Options ▾ (UI-38). As first ruled, Clear sort and Reset columns pressed with nothing to do said so in a pop-up; GS11 withdrew that, and GS10 moved where these choices sit.

**GS8. No count chips.** The strips of small clickable counts above Submission Admin's queue, Leads and the Training report are removed. Doug: "Counts do not matter for this operation." There is exactly one way to filter a grid.

**GS9. Memory.** A member's filters, sort and column widths are remembered per member per grid on the server (`/api/portal/preferences/grid.<key>`), on any computer. Every visit starts with an empty search. A page opened with filter values in its address starts that visit with them, as UI-31 already ruled. Chapter News's own browser memory is replaced; an old stored value must do no harm.

**GS10. One drop-down at the toolbar's right end, never two** (Doug, 12-14-26 01:08, option A; it changes GS7). A grid's own choices live inside the grid's existing Other Actions ▾ menu, as a separate group at the bottom under a ruled line: the record's actions first, then the line, then the page's own grid choices (such as "Include archived"), Clear sort and Reset columns. A grid with no Other Actions ▾ menu gets Options ▾ at the right end, holding only those choices. A page whose actions are plain buttons is not given an Other Actions ▾ to hold them. Doug's reason: a second drop-down on every toolbar for two rarely used items is clutter; the line keeps actions and grid choices apart.

**GS11. Clear resets the grid to its starting view, every time, and never shows a message** (Doug, 12-14-26 01:14, after using the pilot; it amends GS3 and GS7). Pressed when the grid is already there it leaves it there and says nothing. Doug: "It keeps popping up a message saying that it was already at that condition, but that is not helpful and costs extra clicks." The button stays always present and live (UI-8): the press does act, since the grid is at its standard setting afterwards. For one behaviour across the toolbar, Clear sort, Reset columns, the search's own Clear, the panel's Clear and Show everything also act silently when there is nothing to change. Feedback is kept only where it tells a member something they cannot see; here, only "This list has one order" on a grid whose order is fixed. Focus stays on the pressed button.

**GS12. On the home page, a table drawn by a dashboard panel is a plain list** (Doug, 12-15-26 00:59: "make home page tables plain lists"). In Chapter Analytics and My Analytics, the rows table, the ranked list and the two-field table are not grids: their headings are not clickable and do not sort, their columns do not resize, and nothing sits below them, no status line, no Clear sort and no Reset columns. The rows stay in the order the metric gives, and the same figures, rows and panels are shown. My clients is not a dashboard table: it keeps its grid and its panel's Options ▾ (UI-38). Inside the Analytics application, and on every other page that shows a dashboard, the ranked list and the two-field table are converted to the standard exactly as the rows table was: hosted by the panel's own Other actions ▾ where the panel has one, else under the toolbar with the count and Options ▾; no filter; nothing below the table.

**Also settled.** A control that switches what a grid is, such as a mode switch, is not a filter and stays where it is. A grid with no filter gets the same toolbar without Filter and Clear: the count, the search where the list is long, Options ▾.

## 3. Decisions made while building, accepted by Doug

Each is small and follows the rulings. Doug accepted them with the pilot (12-14-26); they stand as built.

- **The panel is part of the page, not a pop-up.** It sits directly under the toolbar and is as wide as the toolbar. GS6 asks that the grid update as choices change; a pop-up at UI-18's size would cover the grid it filters. The panel is at most about 60% of the window's height and scrolls inside itself, so with twelve filters the grid is still in view under it. Cost: opening it pushes the grid down the page.
- **No Apply button, on any grid.** A browser-filtered grid follows each choice at once. A server-filtered grid waits a quarter of a second after a tick or a list choice, and half a second after typing, then asks once; a later answer never replaces a newer one.
- **Clear also empties the search.** The starting view is the starting filters and an empty search (GS9). The search keeps its own Clear for the search alone.
- **How the label names a filter.** By the label written in its declaration ("Status", "ZIP or city"), in the order the filters are declared. A filter is on when its value narrows the list. The label shows only while rows are hidden (GS4); the Filter button is marked, with a navy border and bold text, whenever any filter is on, so a filter that happens to hide nothing is still visible.
- **A search alone reads "12 of 184 items, filtered"**, UI-31's earlier wording, as GS4 asks.
- **No box ticked means no filter.** A tick-box filter with nothing ticked, or with every box ticked, shows everything. Client Administration's "Select at least one status" error is gone.
- **Show everything ticks every box** of a tick-box filter that opens narrowed, so the member sees what changed; every other filter goes to its "no filter" choice.
- **Nothing found names the filters, not their values**, to match GS4: "No leads match "smith" with the filters Lead status and Arrived." At a starting view that hides every row it offers Show everything in place of Clear filters.
- **A date step is a range of days ending today:** "Last 30 days" is the last 30 days up to today; "This year" is the calendar year.
- **Arriving by an address does not rewrite the memory.** The address's values are saved only once the member changes a filter in that visit.

- **The grid group has no visible heading** (GS10). The ruled line already separates it, a heading would be a row in the menu that does nothing, and UI-9 gives a menu only its items' names. A screen reader hears the group named "Grid".
- **Other Actions ▾ is a filled button; Options ▾ stays a text drop-down.** UI-9 calls Other Actions ▾ a button; its opened list has the shared drop-down's look either way.

## 4. The pilot

### 4.1 The shared piece

- `frontend/shared/gridbar.js` and `gridbar.css`: the toolbar, the panel, the label and the count, the search, Clear, Show everything, Options ▾, nothing found, and scroll-loading for a server-searched grid. A file beside `grid.js`, not inside it: about 60 pages load `grid.js` and do not change in the pilot, and the pure part of the new file (the filters' state and rules) runs under node on its own.
- `frontend/shared/dropmenu.js`: the text drop-down, moved out of `portal/frontend/home.js`, so a panel's Options ▾ and a grid's Options ▾ are one piece of code. The home page passes its own class names; its markup, look and behaviour are unchanged.
- `frontend/shared/grid.js`: a new option, `toolbar`. A grid that gives it gets `grid.bar`, draws no status line below itself, and remembers on the server whatever `UI_GRIDS` says. A grid without it is unchanged.

The toolbar's look is its own, from the colour tokens, so it is the same with `UI_LOOK` on or off. With the UI switches off, two things differ: the page's own action buttons keep the page's older look, and the one message the toolbar can still raise (a grid whose order is fixed) is a small pop-up of its own, because the shared pop-up script is not loaded.

### 4.2 The three grids

**Chapter News, the publishers' list** (`/news/`). Before: a Filter button opening a panel of three tick-box groups and two typed dates, a chip per active group, Reset filters, a count line under the grid, browser memory. After: Status (tick boxes, opening on four of five, so Withdrawn is hidden — a real starting view, GS5), Importance (tick boxes), Audience (tick boxes), Publish date (steps). The search now reads every column and highlights.

**Leads, in Marketing Management.** Before: a strip of seven clickable counts; a filter row of single-choice lists, typed boxes, two typed dates and a typed number, half of it behind More filters; two hidden filters (Level, Replied) that only a count could set; a pager. After, twelve declared filters: Assigned to, Level, Replied not yet converted, Lead status, Stopped because, Lead Source, Service area (single-choice lists); Batch, In a campaign (long lists, one choice); ZIP or city (typed); Arrived, Fit at least (steps). Level and Replied are new controls, so nothing a count could do is lost. The server still filters, sorts and counts; the list loads 100 leads, then further batches as the member scrolls (UI-22); the count is "x of y leads" from the server.

**Client Administration's engagements.** Before: a hand-built Status drop-down of tick boxes with an All toggle, an error when none was ticked, a search box, and with `UI_GRIDS` a Clear filters button and a count line. After: one declared filter, Status (tick boxes), opening on the server's three (`service.DEFAULT_FILTER_STATUSES`, now named in the session answer with every status). Available Mentors, Assign and the rest of the page are untouched.

**The right end of each toolbar (GS10).** Chapter News: Create, Edit, **Other Actions ▾** (View, Publish, Move back to draft, Duplicate as a new draft, Withdraw…, a line, Send me a test digest, a line, Clear sort, Reset columns); it was named "Actions ▾" and built by the page. Leads: Export, Refresh, **Options ▾** (Clear sort, Reset columns). The engagements: Reassign Mentor, Review Mentors, Refresh, **Options ▾** (Clear sort, Reset columns). Chapter News keeps Edit as a button beside its main action, where UI-9 would put it in the menu; left for Doug.

### 4.3 Where the standard meets the prospect marketing arc

`prds/prospect-marketing/rulings.md` ruling 113 (10-23-26) approved the Leads tab "as drafted": counts per level across the top, each a filter, and a short filter row with More filters. GS8 removes those counts and GS2 replaces the filter row; Doug named Leads in both. The pilot follows the later rulings on the branch. **Ruling 138 of that file (12-14-26) records it:** the grid standard replaces those two parts of ruling 113, Level and *Replied, not yet converted* are filters in the panel, the list scrolls, and nothing else in ruling 113 changes. The level counts' endpoint (`GET /prospects/counts`) is left in place and no longer called by the page.

### 4.4 The local copy

`uv run python scripts/dev/grid_pilot_preview.py`, then `http://localhost:8981/preview`. Canned data; no live system.

## 5. The recipe: converting a grid

### 5.1 The declaration

A page asks for the toolbar through the grid it already has:

```js
var grid = CBMGrid.enhance(table, {
  key: "mentoradmin.roster",                 // unchanged: the member's memory
  sort: [{ col: "name", dir: "asc" }],        // the starting sort, so Clear sort knows it
  toolbar: {
    host: document.getElementById("rosterBar"),   // an empty element above the grid
    noun: "mentor|mentors",
    filters: [ /* one spec per filter, below */ ],
    text: function (row) { return row.name + " " + row.status; },  // what the search reads
    actions: document.getElementById("rosterActions"),   // the page's own buttons
    menu: { label: "Other Actions",               // only where the page has such a menu
            items: function () { return [{ label: "Deactivate…", run: deactivate },
                                         { label: "Export", line: true, run: exportRows }]; } },
    options: function () { return [{ label: "Include archived", ticked: archived, run: toggleArchived }]; },
    empty: "No mentors yet.",
    onChange: draw,                             // redraw (browser) or reload (server)
  },
});
grid.bar.ready.then(firstLoad);                 // the remembered view is in place
```

The drop-down at the right end is drawn by the shared piece, never by the page (GS10). A page that has an Other Actions ▾ menu declares it as `menu`: its label, and a function returning its items (`label`, `run(button)`, `line: true` for a ruled line above the item, `danger: true`). The shared piece appends a ruled line and the grid's group: the `options` items, then Clear sort and Reset columns. A page that gives no `menu` gets Options ▾ with that group alone. Do not make a `menu` to hold plain buttons, and never give a page both.

The page then uses four calls: `grid.bar.test(row)` (browser: does this row pass the filters and the search), `grid.bar.params()` (server: the filters as query parameters), `grid.bar.view().search` (the search text, for a server), and `grid.bar.drawn({ shown, total, tbody })` after it has drawn its rows, which writes the label and the count, highlights the search's words and shows nothing found. `total` is the whole list; pass `null` when it is not known.

### 5.2 One worked example per kind of filter

Several values may be chosen: tick boxes.

```js
{ key: "status", label: "Status", kind: "several", options: ["Draft", "Published", "Withdrawn"],
  start: ["Draft", "Published"],              // GS5: omit when the grid opens on everything
  field: "status" }                           // the row's value; or test: function (row, chosen) {…}
```

Only one makes sense, a Yes or No question included: round buttons, with "Any" first.

```js
{ key: "capacity", label: "Has capacity", kind: "one", options: [{ value: "yes", label: "Yes" }, { value: "no", label: "No" }],
  test: function (row, value) { return (row.available > 0) === (value === "yes"); } }
```

A date: steps, drawn as round buttons. `dates: true` gives Last 7 days, Last 30 days, Last 90 days and This year, and tests `field`.

```js
{ key: "arrived", label: "Arrived", kind: "steps", dates: true, field: "createdAt" }
```

A number: steps.

```js
{ key: "fit", label: "Fit at least", kind: "steps",
  options: [{ value: "50", label: "50 or more" }, { value: "70", label: "70 or more" }],
  test: function (row, value) { return row.fitScore >= Number(value); } }
```

A value no list could hold: a typed box.

```js
{ key: "place", label: "ZIP or city", kind: "typed", placeholder: "44102 or Lakewood", field: "city" }
```

Dozens of choices: the same declaration. The page says only whether several values may be chosen or one; the shared toolbar counts the choices and draws the panel.

```js
{ key: "batch", label: "Batch", kind: "one", param: "batch",
  load: function () { return api("/imports").then(function (r) { return r.batches.map(function (b) { return b.name; }); }); } }
```

**A declaration says what a filter is, never how it looks** (rulings FC1 to FC5, #137). There are four kinds: `several`, `one`, `steps` and `typed`. There is no `long` kind and no `wide`, `any` or `many`; `tests/test_grid_toolbar.py::test_no_page_script_declares_how_a_filter_looks` fails on a page script that writes one. The shared toolbar draws the whole panel in one form: the open form where the filters together offer 30 choices or fewer and no one filter more than 15, the closed form otherwise. The "no filter" choice reads "Any" on every grid.

**"Not set"** (ruling FC4) is the last choice of a list filter while some record's value is blank. A filter the browser tests by `field` gets it with no declaration: the toolbar watches the rows the page tests. So declare a filter by `field` wherever the row holds the value; `field` may be a function of the row that returns the value or a list of values. A filter with a `test` of its own gets "Not set" only by declaring `notSet` (true, or a function asked each time), and its `test` then receives `CBMGridBar.NOT_SET`. On a grid the server filters, the page asks with `grid.bar.askNotSet(key, ask)`, and the server turns the reserved value into an "is empty" condition through `core/grid_filters.py`. `notSet: false` says the value is never blank, as for a Yes or No field.

Where the choices come from: `options` as a fixed list; `options` as a function, called each time the panel is drawn, for choices worked out from the rows; `load`, a function returning a promise, for choices from the server; or `grid.bar.setOptions(key, list)` when the page already has them. A filter that only some chapters' CRMs can answer gives `when: function () { return fitOn; }` and calls `grid.bar.refresh()` when that changes.

### 5.3 A browser-filtered grid

The page holds every row and draws the ones that pass (Chapter News, `news/frontend/app.js`):

```js
function draw() {
  var rows = items.filter(function (it) { return grid.bar.test(it); });
  tbody.innerHTML = "";
  rows.forEach(function (it) { tbody.appendChild(rowFor(it)); });
  grid.refresh();
  grid.bar.drawn({ shown: rows.length, total: items.length, tbody: tbody });
}
```

### 5.4 A server-filtered grid

Each filter names its query parameter with `param`, a name or a function; the toolbar says `server: true` (Leads, `campaigns/frontend/app.js`):

```js
{ key: "status", label: "Lead status", kind: "one", param: "status" },
{ key: "arrived", label: "Arrived", kind: "steps", dates: true,
  param: function (value, range) { return { arrivedFrom: range.from }; } },

toolbar: { server: true, onChange: load, … }

async function load() {
  await grid.bar.ready;
  var query = grid.bar.params();                    // { status: "Qualified", arrivedFrom: "2026-11-14" }
  if (grid.bar.view().search) query.q = grid.bar.view().search;
  var res = await api("/prospects?" + qs(query));
  drawRows(res.rows);
  grid.bar.drawn({ shown: res.total, total: wholeListTotal, tbody: tbody });   // both from the server
}
```

A several-choice value comes from `params()` as an array, to send as a repeated parameter. A grid the server searches a batch at a time scrolls, and never pages (UI-22): `CBMGridBar.scrollLoad(table, loadMore)`, where `loadMore` adds the next batch and resolves true while there may be more; call its `reset()` after each new search.

A page that keeps its filters somewhere other than the query string (Leads keeps them after the `#`) passes `address`, the filter values by key, and calls `grid.bar.fromAddress(values)` when only the address changes.

### 5.5 What to delete from the page

- Every filter control in the page's HTML and script: lists, tick boxes, date and number boxes, toggle buttons, a More filters fold.
- The page's search box, its Clear, and its own matching and highlighting code.
- The count line, the "x of y, filtered" wording, and any strip of clickable counts.
- The page's own Other Actions ▾ or Actions ▾ markup, wiring and styles for the grid: declare the items as `menu` instead.
- Clear filters and Reset filters buttons, and the "nothing is filtered" message.
- The "nothing found" element and its buttons.
- Calls to `CBMGrid.filterChips`, `CBMGrid.countText`, `CBMGrid.multiFilter`, `grid.saveFilters`, the `onFilters` option, and the page's use of `CMList`.
- Any filter memory in the browser's own storage. Remove the old stored value in one line; the new memory ignores every earlier shape.
- Both versions of the grid: the one behind `UI_GRIDS` and the one without. A converted grid has one version.
- Next and Previous buttons, page numbers and a rows-per-page choice (UI-22).
- The stylesheet rules for all of the above.

Move the page's own action buttons into one element and pass it as `actions`. Move a control that is not a filter but a choice about the grid (Include archived, Show names) into `options`. Leave a control that changes what the grid is (a mode switch, a choice of data set) where it is.

Add to the page, before `grid.js`: `/shared/gridbar.css`, `/shared/dropmenu.js`, `/shared/gridbar.js`.

### 5.6 How to test

- Add the page to `CONVERTED` in `tests/test_grid_toolbar.py`, with the start and end of the grid's part of its HTML and of its script. The guard then fails if that part writes a filter control, a count, a Clear, a footer button or a drop-down of its own.
- Add one test naming the page's declared filters and, for a server-filtered grid, their parameters. The guard `test_no_page_script_declares_how_a_filter_looks` reads every page script by itself.
- Update the tests that pinned the old controls (`tests/test_ui_admin_lists.py`, `tests/test_ui_directory_search.py`, `tests/test_ui_sessions.py`).
- Add the page to `scripts/dev/grid_pilot_preview.py`, or to its own preview, with enough canned rows to make filtering mean something, and check in a real browser at 1600, 1120 and 600 pixels: the toolbar's order; each control; the label in each state; Clear at the starting view (silent); the one drop-down at the right end; the memory across a reload; the address; the keyboard alone; nothing overflowing sideways; nothing below the grid.
- Run `uv run pytest -q -n auto tests/test_grid_toolbar.py tests/test_shared_grid.py tests/test_ui_grids.py` and the page's own test files.

## 6. The grids: converted, and still to convert

Each was marked easy, medium or hard, with its main obstacle, from the two reviews of 12-13-26. **Done** marks a grid converted in a release after v0.471.0 (v0.474.0 where no version is named), with what was decided while building where it differs from this plan; the detail is in that application's own `CLAUDE.md`. A line with no mark is still to convert. The three pilot grids of § 4.2 (Chapter News, Leads, Client Administration's engagements) are converted and not listed here.

### Marketing Management

**Done in v0.473.0, every grid below but the three old Lists screens** (prospect marketing ruling 139 records what the standard replaced). **The three old Lists screens are Done on branch `feat/129-old-lists-grids`** (Doug, 12-17-26: convert them; they had been left to retire with the old screens).

- Review (the lead research queue): hard. The server filters and pages; typed dates and a typed number; a mode switch (Judge, Find contacts) that changes the queue and its columns and stays where it is; typing in the row.
- Campaigns: easy. Up to five single-choice lists whose choices come from the rows.
- Calls, both layouts: easy. One filter, Campaign; a form row rides under its call row.
- Calls, Done today: easy. Hand-built; needs the shared grid first.
- The list of lists: easy. Two looks today, by the switch; its preview switch belongs in the toolbar's actions (UI-37).
- A list's members page: medium. The server filters and pages; Columns ▾ hides columns, which UI-37 withdrew; a rows-per-page choice.
- Edit list, its members: medium. The server pages; its own tick column.
- The old Lists screens (three), shown only while `CAMPAIGN_LIST_SCREENS` is off: **Done** (`campaigns/frontend/lists.js`). The list of lists: Type and Status, tested in the browser by the row's values; it opens on Active (GS5), and Show everything takes the place of the Show retired tick box. A list's Used by: no filter and no search, the count and Options ▾. A list's members: no filter; the server searches by name, sorts and counts, and further members load as the member scrolls in place of Previous and Next; Export is among the toolbar's actions. Decided while building: **Versions moved to a card of its own under Used by**, so nothing sits below that grid; **no filter was added to the members** (the newer members page has Reachable by and Brought in by; the old screen never had a filter); **Add people's search results stay as they are**: a picker inside a form, with its own tick boxes and Select all, not a grid of records.
- Imports, import history, import templates: easy. Search only.
- A campaign's Links, Responses, Touches: easy. Search only, or neither.
- A campaign's Recipients: medium. The server filters and pages; its Status choices carry counts.

### Submission Admin

- The submission queue: **Done.** Three tick-box filters (Intake status, Response status, Form), applied in the browser; the strip of counts is removed (GS8); it opens on every response status but Closed (GS5), and Show everything reaches the closed rows.
- Other correspondence: **Done.** No filter: the count, the search and Options ▾.

### Event Administration

- The events list: **Done.** Decided while building: **Show is a filter** (one choice) with a starting view, *Shown or scheduled*; All events is Show everything. **Needs review takes over once a visit** while an event waits, set with the toolbar's `bar.visit`, so it is never saved as the member's choice.
- Registrants: **Done.** The search and one filter, Status (tick boxes).
- Attendee-to-client conversion: **Done.** The typed dates and Run became one filter, **Period**, a list of steps the server answers; it opens on Last 12 months, and the programme totals follow it.
- An event's Campaigns: **Done.** No filter: the count, Refresh and Options ▾. Feedback: **Done,** with the shared Feedback tab.

### The History panel and the activity page

- The shared History panel (`frontend/shared/history.js`; Mentor Administration, Client Administration, Partner and Funder Management, Event Administration): **Done,** on every host at once. When (steps, never typed dates), Person and Kind of change, with a search, remembered under each host's own key; a record page's address never sets its filters.
- The activity page: **Done.** One toolbar and no form; the server answers its filters, and Kind of change is tested in the browser. **It opens on the last 7 days for everyone**, a starting view (GS5), decided while building: the whole history across records is too long to open on.

### System Settings

- The settings tables: **Done.** Decided while building: **the Settings tab became one table** under one toolbar, each group of settings a heading row in it, never a table of its own. Five filters (Overridden, Kind of override, Needs a restart, Read by, Read-only), which with the search always cover every setting. The sub-tabs are navigation and always behave the same way, with a new first one, *All areas*; each carries its count of matches while a search or a filter is on.
- Show all settings, the environment difference, recent runs: **Done.** No filter: the count, the search (recent runs has none) and Options ▾.
- The Integrations tables: **left as they are, by decision.** Each is a short form in rows inside a fold, several to a sub-tab, not a list of records; they keep the shared grid's widths and nothing else.
- Settings history: **Done.** Decided while building: **the server filters, searches and counts it** (`GET /setup/api/history`), and it loads further batches as the administrator scrolls; it is listed newest first and does not sort.

### Workspace Directories

- Companies, Contacts, Mentors, Partners: **Done.** The declaration is built at run time from the CRM's fields; the CRM searches, filters, sorts and counts; the list scrolls and never pages. Decided while building: **the page needed a full-height layout**, the list scrolling inside its own box so the toolbar, the headings and the preview stay in place; and the server applies only a filter the grid declares, with a staff-only field never among them.
- A company's contacts, and a record's tables: **Done.** No filter: the count and Options ▾.

### Client Administration

- Available Mentors: **Done.** Five filters; it opens on Status: Active (GS5). Members who do not mentor are left out when it is opened from an engagement: a rule of the context, never a filter, said in one line above the grid.
- An engagement's History: **Done,** with the shared History panel.

### Client, Partner and Funder Management

- The record list: **Done,** for the three applications by one declaration block. Status (tick boxes, from the statuses the list holds) and **Mail** (All or Unread only, offered only while a record has unread mail), with a search.
- Sessions, Contacts, Evaluations and their action items, Communications, Contributions, Grants and their deliverables, Campaigns, on a record: **Done.** No filter: the count and Options ▾.
- Documents: **Done.** Include archived is an Options ▾ item (GS7). Decided while building: **no type filter**; the grid has the count and Options ▾ only.
- Referred clients, Events: **Done.** Status and a search; a search.
- A sponsored event's attendance: **Done.** Show names is an Options ▾ item (GS7).
- Feedback (`frontend/shared/feedback.js`): **Done,** with the count and Options ▾ on every host.

### Mentor Administration

- The roster: **Done.** Status (several values), Record and Type.
- Update Mentor Status results (Verify), Documents, Ambassador, Login faults: **Done.** Documents' Include archived is an Options ▾ item (GS7). Decided while building: **Login faults gained one filter, Acknowledged** (Yes or No).
- Feedback (`frontend/shared/feedback.js`): **Done.** No filter; with Client, Partner and Funder Management's Feedback tab.

### My Email

- The inbox: **Done.** One filter, Show, in one version.

### User Administration

- Accounts: **Done.** Status (one choice, opening on Active) and Type (tick boxes), filtered by the server; the list scrolls; its Other Actions ▾ is declared to the toolbar.
- Logins and their Contacts: **Done.** One browser filter, Show, opening on the logins that differ (GS5).
- Permissions (its Compare tables included), Account health: **Done.** No filter.

### Email templates

- The templates grid: **Done.** Two filters, answered by the server; the list scrolls and its count is of the whole list.

### Training

- The Training center: **Done.** Status, Reminder, Application and Team; Show all my training is removed, because Clear does it.
- The Training report: **Done.** The strip of counts became one Status filter (GS8); the Course choice changes the data set and stays above the toolbar. Decided while building: **the download follows the Status filter**, not the search.
- My training record: **Done.** No filter: the count, its two actions and Options ▾.

### Analytics

- The metric library and the pages list: **Done.** Five and two single-choice lists. Decided while building: **Deleted built-ins opens as a pop-up** from a toolbar button, so nothing sits below the grid.
- Suggestions, and a dashboard's rows table: **Done.** No filter: the count and Options ▾; a dashboard's page-level controls are not grid filters and stay. Decided while building: **the rows table takes the toolbar only where `gridbar.js` is loaded**; on the home page it is a plain list (GS12).
- The drill-down pop-up: **Done.** No filter: the count of the whole list and Other Actions ▾ (Export to Excel and the grid's choices); further rows load as the member scrolls, in place of Show more. On a page without `gridbar.js`, the home page, it is as it was.
- The ranked list and the two-field table (`frontend/shared/charts.js`): **Done in v0.476.0.** As the rows table: hosted by the panel's Other actions ▾ where it has one, else the toolbar with the count and Options ▾; no filter. Decided while building: **one function in `charts.js`, `tableGrid`, serves the three kinds of table**, so none can differ from the others; **each panel's table has its own memory** (`analytics.rank.<panel>`, `analytics.matrix.<panel>`, where one key had served every ranked list and one every two-field table), so a sort chosen on one panel does not reorder another; **the count reads "N records" for all three kinds**, the wording the rows table and the panel's menu already had, although a ranked list's and a two-field table's rows are groups, not records: left for Doug.
- The home page's dashboard tables: **plain lists (GS12), on the same branch.** `charts.js` makes a table a grid only where `gridbar.js` is loaded, and the home page is the one page that shows a dashboard without it; a test fails if a second such page appears. Both views of the home page are covered, the older one (`HOME_V2` off) included, since they are one page.

### Central services and reporting

- Central reports: **Done.** Six labelled filters (Kind, Status, Chapter, Priority, Owner, Target release), applied in the browser; nothing a chapter and the central system say to each other changed.
- My reports, Across the network: **Done.** Kind and Status, and Following where the central system offers it.
- Courses (central system, topic 145): **Done.** The Courses tab's grid is on the shared toolbar (`central.courses`), behind `CENTRAL_COURSES`.
- People, History, Chapters: **Done.** No filter; their Other Actions ▾ is declared to the toolbar.

### Server Administration, the Ambassador Program, the home page

- Servers, a server's actions, My activity, the Ambassador review list: **Done.** No filter. Servers has no search, because the list is short; its Other Actions ▾ and a server's Run an action ▾ are declared to the toolbar.
- My clients on the home page: **Done,** differently. Decided while building: **its panel keeps its one Options ▾ (UI-38) and draws no toolbar row**; the grid asks for `toolbar: { hosted: true }` and gives Clear sort and Reset columns to the panel's menu, under a ruled line.

### Suggested order

Every step of the order is done (v0.473.0 and v0.474.0; the ranked list and the two-field table on their branch, 12-15-26). What is left:

1. ~~Marketing Management's three old Lists screens~~: converted on their branch (12-17-26).

The System Settings Integrations tables stay as they are, by decision.

The clean-up below no longer waits on any grid; it was not run with the three screens.

When the last grid is converted: remove `filterChips`, `countText`, `multiFilter`, the `search` option, the status line and the `UI_GRIDS` test on the memory from `grid.js`; remove `campaigns/frontend/uilist.js`; and correct UI-31's Built paragraph.

## 7. What remains

- A live check on the Association's system: the three pilot grids and the grids marked Done in § 6, as a real non-administrator, with `UI_GRIDS` on and off.
- The release of the three old Lists screens' conversion, and their live check on the Association's system with `CAMPAIGN_LIST_SCREENS` off.
- The clean-up of `grid.js` (§ 6, Suggested order).
- The release of the dashboard tables' conversion and of ruling GS12, and their live check: the home page's two analytics panels, and a dashboard holding a ranked list and a two-field table.
- Doug's answer on the count's wording for a ranked list and a two-field table (§ 6, Analytics).
- The staff guides and courses that describe the old controls on a converted page, where the session that converted it did not already correct them.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.10 | 12-19-26 02:26 | Claude (Claude Code) | § 6 marks the central system's Courses grid (topic 145) as Done. The clean-up of `grid.js` was not run. |
| 1.9 | 12-17-26 12:12 | Claude (Claude Code) | Doug's ruling of 12-17-26: the three old Lists screens are converted, not retired. § 6 marks them Done on branch `feat/129-old-lists-grids`, with the decisions made while building; the status line, the suggested order and § 7 say what is left. The clean-up of `grid.js` was not run. |
| 1.8 | 12-15-26 13:48 | Claude (Claude Code) | Rulings FC1 to FC5 (Doug, 12-15-26, `prds/137-filter-consistency-plan.md`, #137), after he passed them on the Association's system. § 2: GS6 is marked replaced, with what still stands of it and its first wording kept for the record. § 5.2, the recipe: a declaration says what a filter is, never how it looks; the kinds are `several`, `one`, `steps` and `typed`; `kind: "long"`, `wide`, `any` and `many` are gone from the examples and a guard test fails on them; how a filter gets "Not set". § 5.6 names the guard. |
| 1.7 | 12-15-26 01:13 | Claude (Claude Code) | Ruling GS12 (Doug, 12-15-26 00:59): on the home page a dashboard panel's table is a plain list; elsewhere the ranked list and the two-field table are converted as the rows table was. § 6 Analytics marks both Done on their branch, with the decisions made while building; the suggested order and § 7 say what is left. The clean-up of `grid.js` was not run. |
| 1.6 | 12-14-26 21:36 | Claude (Claude Code) | § 6 marks the grids converted in v0.474.0 as Done: Event Administration, Client, Partner and Funder Management with the Feedback tab, Training, Analytics, Central services and reporting, Server Administration, the Ambassador pages, and My clients through its panel's Options ▾. The decisions made while building are recorded; the suggested order and the status line say what is left. |
| 1.5 | 12-14-26 03:02 | Claude (Claude Code) | § 6: Marketing Management's grids are Done in v0.473.0, but the three old Lists screens. |
| 1.4 | 12-14-26 02:46 | Claude (Claude Code) | § 6 marks the grids converted in the release after v0.471.0 as Done, with the decisions made while building: System Settings' Settings tab became one table with an All areas sub-tab; the Integrations tables are left as they are; Settings history is filtered by the server; the Directories needed a full-height layout; Login faults gained an Acknowledged filter; the activity page opens on the last 7 days. § 3 retitled: Doug accepted its decisions. § 5.2: `wide: true`. The status line, the suggested order and § 7 follow. |
| 1.3 | 12-14-26 01:22 | Claude (Claude Code) | Doug accepted the pilot; § 3's decisions stand as built. § 4.3 names ruling 138 of the prospect marketing arc. |
| 1.2 | 12-14-26 01:16 | Claude (Claude Code) | Ruling GS11 (Doug, 12-14-26 01:14): Clear, Clear sort, Reset columns, the search's Clear and Show everything act silently when there is nothing to change; the pop-ups are removed. GS3 and GS7 amended. |
| 1.1 | 12-14-26 01:13 | Claude (Claude Code) | Ruling GS10 (Doug, 12-14-26 01:08): one drop-down at the toolbar's right end; the grid's choices as a group in Other Actions ▾ where a grid has one, else Options ▾. Built; Chapter News's menu renamed Other Actions ▾ and declared to the toolbar. The recipe and the right end of each pilot toolbar. |
| 1.0 | 12-14-26 00:52 | Claude (Claude Code) | Created. Doug's rulings GS1 to GS9 of 12-14-26; the pilot (the shared piece, Chapter News, Leads, Client Administration's engagements); the decisions made while building; the recipe for converting a grid; the grids still to convert and a suggested order. |
