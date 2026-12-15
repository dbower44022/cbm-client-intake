# Filter consistency — plan (#137)

Last Updated: 12-15-26 01:38 · Revision 0.1 — change log at the end.

## Where we stopped

- **Question last asked:** who decides whether a grid's filter panel is drawn open (tick boxes) or closed (drop-downs), and at what sizes: the shared toolbar by counting (suggested: at most 4 list filters and at most 8 choices in each), or each page by declaration.
- **Decided:** FC1.
- **Still open:** the sizes; the open form's look for a single-choice filter; one name for the "no filter" choice ("Any", "All", "Anyone" today); the direction tick boxes run; what a remembered filter does when its control changes; the two questions carried in open item 129 (a filter with nothing to choose; a "(none)" choice for a blank status).
- **Next question:** the one above.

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
- Not yet done: a list of every filter declaration across the converted grids (key, label, kind, number of choices). Owed before the sizes are fixed.

## Options considered

How many looks a filter that chooses from a list may have:

- **A. A closed drop-down for every list.** Even rows of identical boxes on every grid. Choices are one press away, never visible at a glance.
- **B. Open tick boxes for every list.** Every choice visible. Marketing Management's Leads panel, with ten list filters, becomes taller than the window.
- **C. Keep GS6's looks and fix which question gets which.** Smallest change. A panel still mixes three looks.

## Rulings

- **FC1** (Doug, 12-15-26 01:38): "I like the tick box options when the number of columns is small, and none of the fields have a very large number of options. But if we cannot create a clean layout, or there are too many columns or options then we should switch to option A for that grid." Open tick boxes for a small grid; option A, for the whole grid, for a large one.

## Chosen design

Not yet written.

## Deliberately left out

Not yet written.

## Tasks for the coordinator

Not yet written.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 01:38 | Claude (Claude Code) | First version: the problem, the facts from Doug's four screens, options A to C, ruling FC1. |
