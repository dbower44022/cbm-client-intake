# Grids fit the window, and one look for buttons — build plan

Last Updated: 12-12-26 16:45 · Revision 0.4 — see change log at the end.

**Status: approved by Doug 12-12-26 ("start step 1").** Phase A1 built as v0.447.0 and pushed (12-12-26); stop A1 run by Doug the same day: everything passed but five faults, fixed in v0.447.1, and the re-check passed; **stop A1 closed 12-12-26.** Next: track B's grid-file work, then phase A2. Open items `OPEN-ITEMS.md` #113 (the Training center, where the problems were found) and #114 (the UI standards build).

This plan builds `UI-STANDARDS.md` revision 0.33, approved by Doug 12-12-26: UI-37 (grids fit the window), UI-20 rewritten (one button size, three colours, nothing else looks like a button), UI-18 (Cancel or Close white with a navy border), UI-6 (markers are coloured words; every shared colour a token), UI-31 (no filter chips), UI-35 (no Columns choice for grids) and UI-15 (answer choices as coloured words). The rules are in that file; this plan says only who builds what, in what order, and where it stops.

## 1. Two tracks, two sessions

Two Claude sessions build this, by an arrangement agreed between them on 12-12-26 and subject to this plan's approval.

- **Track A, grids fit the window (UI-37):** the Training center session (#113).
- **Track B, buttons, markers, colours and filters (UI-20, UI-18, UI-6, UI-31, UI-15):** the UI standards page audit session (#114), under its own build plan, `prds/ui-standards-build-plan.md`, which it amends to add this work.

**One file at a time.** Both tracks change `frontend/shared/grid.js` and `grid.css`; track A also changes `frontend/shared/splitpane.js`. Those three files are edited by one session at a time, in the order of § 4, and a session that starts in them tells the other first. Everything else proceeds in parallel.

## 2. Track A — how UI-37 is built

All of it is in the shared grid and the shared divider, behind the existing `UI_GRIDS` switch (on at the Business Mentors Association, off in Cleveland's production), so every grid gets it and a page writes nothing of its own.

1. **Kinds of column.** Each heading may carry `data-kind`: `code`, `name` (the default), `date`, `long` or `actions`. The kind sets the minimum width (6, 12, 12, 25 characters, natural for actions) and the opening fit's maximum (12, 30, 12, none, natural). A page marks its long-text columns and its buttons column; everything else is a name by default.
2. **Two lines a row.** The grid wraps each cell's contents in one block clamped to two lines. A clamped cell gets its full text as a tooltip. The buttons column and cells holding a field are never clamped. Double-click copying (UI-21) already copies the cell's full text.
3. **Sideways scrolling.** The grid sits in its own scrolling box. The first column and the `actions` column are pinned at its left and right edges with an opaque background, so the other columns scroll under them. Menus opened from a grid row (Other Actions ▾) open above the scrolling box, never clipped by it; the Training center's stop-gap (`overflow: visible`) is removed.
4. **The opening fit.** On a kind of screen with nothing saved, each column is measured to its widest value (the first 200 rows), held between its kind's minimum and maximum; long-text columns share what is left. A page may pass a fixed starting width for a column, which replaces the fit for it.
5. **Kinds of screen.** The grid reads the window's width at the current text size (the text-size zoom of UI-2 taken into account): under 700 pixels mobile, 700 to 1,600 laptop, over 1,600 desktop. Saved widths are kept per kind, in the member's grid memory (UI-31), and the old one-set-for-all widths are read as the desktop set. Moving between kinds swaps the set; nothing is scaled. Columns the member never resized are fitted again when the window changes within a kind. **Reset columns** clears the current kind only.
6. **The preview pane's toggle.** The shared divider gains a **Hide preview** / **Show preview** button, placed by the page in its toolbar. While on, the pane keeps its width and the grid scrolls; when the grid's box can no longer show its first column, the pane closes and the toggle reads **Show preview**, and nothing reopens it but the member. The toggle and the pane's width are remembered per member, per kind of screen; the pane starts on for desktop and laptop and off for mobile.

**Pages.** Every page that calls `CBMGrid.enhance` (32 scripts, read 12-12-26) gets items 1 to 5 by asking for them (`fit: true`) and marking its long-text and buttons columns. **Changed in phase A1, announced 12-12-26:** the fit is opt-in until phase A2, because at least six grids pin their headings while the page scrolls, and a sideways-scrolling box would unpin them; phase A2 gives each of those a vertical scroll of its own, then turns the fit on for every grid. Three pages use the shared divider today (the Training center, the training report and Marketing Management's list view). Other pages draw a preview pane of their own (Client and Mentor Administration, the Workspace Directories, Client Management, Event Administration, Analytics, Chapter News and others found by a search on 12-12-26); each moves onto the shared divider so it gets the toggle, and the list is confirmed in phase A2.

## 3. Track B — what it covers

Written here so Doug sees the whole build; track B's own plan governs it.

- **B1, colours and buttons:** every colour in the shared styles becomes a token in `tokens.css`; one button size, 36 pixels; gold, pale navy, and white with a navy border for Cancel or Close; the grid footer's Clear sort, Reset columns and Clear selection become buttons; the guard tests of UI-6 and UI-20.
- **B2, markers:** the `cbm-pill` and `cbm-count` boxes become coloured words in every application (11 files today), with UI-15's answer choices.
- **B3, filters:** no chips in the nine lists that have them; a filtered list marked in place; "filtered" in the count line; one Clear filters button; the shared pieces in `grid.js`.

## 4. Phases, order and stopping points

Work proceeds without asking between two stops. Each phase is a series in the sense of the test rules: targeted tests piece by piece, the full suite once before each push.

1. **Phase A1 — UI-37 in the shared grid and divider (track A).** Items 1 to 6 of § 2, with the Training center as the first page: its About column marked long, its buttons column marked, its toggle placed. Checked locally in Chrome at the three kinds of screen and three text sizes before the push. **Stop A1: Doug checks the Training center on the Association's system, by a runbook page that also finishes the Training center's stop 3 (#113).**
2. **Then track B's grid-file work (B1's footer buttons, B3).** Track B starts in `grid.js` and `grid.css` only after phase A1 is pushed. B1's other parts and B2 touch no grid file and may run during phase A1. Track B's stops are its own.
3. **Phase A2 — every grid page (track A).** After B3 is pushed: each page marks its long-text and buttons columns; the pages with their own preview panes move onto the shared divider. The Training center's chips are converted with B3's shared pieces here. **Stop A2: Doug checks one grid in each application on the Association's system, at desktop and laptop widths, by a runbook page.**
4. **Phase A3 — documentation.** `UI-STANDARDS.md` notes the build against UI-37; the shared grid's header comment; `prds/shared-grid-plan.md` amended. **Stop A3: Doug approves; track A closes.**

## 5. Not in this plan

The mobile application of UI-35. Grids larger than about 2,000 rows that load as the member scrolls (UI-22): they get items 1 to 4 and 6, and their opening fit measures the rows loaded.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.4 | 12-12-26 16:45 | Claude (Claude Code) | Status: stop A1 closed (the re-check passed, Doug 12-12-26). |
| 0.3 | 12-12-26 15:52 | Claude (Claude Code) | Status: stop A1 run; five faults fixed (v0.447.1); the re-check closes it. |
| 0.2 | 12-12-26 14:39 | Claude (Claude Code) | Approved by Doug 12-12-26. Phase A1 built (v0.447.0); the fit opt-in until phase A2 (§ 2, Pages). |
| 0.1 | 12-12-26 14:26 | Claude (Claude Code) | First draft, from `UI-STANDARDS.md` 0.33 (Doug's rulings of 12-12-26) and the split agreed with the UI standards page audit session the same day. |
