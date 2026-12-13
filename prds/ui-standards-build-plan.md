# UI standards build — plan

Last Updated: 12-13-26 00:03 · Revision 0.6 — change log at the end.

**Status: approved by Doug 12-10-26 00:55, with D1 settled (the Companies record).** Nothing is built. The standards are `UI-STANDARDS.md` revision 0.23 (UI-1 to UI-36). Open item #114.

## 1. What this plan does

It brings the existing staff and mentor screens to `UI-STANDARDS.md`. The order is: the shared pieces first, then one pilot screen that uses most of them, then the rest of the applications one at a time. Every phase is built dark behind a switch, checked on the Business Mentors Association's system as a real non-admin, and only then switched on in Cleveland's production, as every feature in this repository is.

## 2. What exists today

Counted in the repository on 12-10-26:

- 37 staff and mentor pages, each drawing its own header (34 of them with a `<header>` of their own, each with a subtitle sentence and its own Sign out).
- 32 grids on the shared grid (UI-5); about 10 page through the server rather than loading the whole list (UI-22).
- 28 files that build their own pop-ups, and 5 that still use the browser's own `confirm`, `alert` or `prompt` (UI-10).
- About 30 files that format dates by hand (UI-32).
- No shared pop-up, copy, draft, header, Help or formatting component.

## 3. Principles

- **Shared first.** No screen is converted until the pieces it needs exist, so each rule is built once.
- **Dark by default.** Each phase has its own switch at System Settings, off by default, read per request. A look-only change (colours, buttons, labels) rides a switch too: the switch adds a class to every page's body, and the new styles apply only under it. Rollback is the switch.
- **The Association first.** Each phase is switched on there and checked by Doug as a real non-admin before production.
- **Tests with the build.** Each shared piece arrives with its guard test, so the rules listed "Test: none yet" in `UI-STANDARDS.md` gain one as they are built.

## 4. The phases and their stopping points

**Changed 12-10-26 03:19 (Doug, "yes to all"):** every phase is built before any review. The stops below are no longer pauses; they name what the single final review on the Association will cover. Every phase still rides its own switch, off in production and on at the Association as it lands, and each piece is pushed once the full suite passes. The choices Doug would have made at the stops are made as drafts and listed in `prds/ui-standards-build-choices.md` for the review.

### Phase 1 — the look (UI-6 band, UI-20 buttons, UI-24 labels, UI-19 reminders)

**Built as v0.426.0 to v0.426.2.** Shared styles only: the mid navy band on every panel head, the three kinds of button with fills and compact sizes, labels above strong values on details views, and the training reminder made compact and muted with **Dismiss**. Switch `UI_LOOK`.

**Stop 1:** Doug looks at the home page, Client Management and Mentor Administration on the Association with the switch on.

### Phase 2 — pop-ups and messages (UI-8, UI-10, UI-18)

**Built as v0.427.0.** The shared pop-up component (`frontend/shared/dialog.js`): sizes, fixed head and foot, Cancel or Close rightmost in grey, no corner ×, one at a time, keyboard rules (UI-34), success on the pressed button. Then every page's messages moved into it, and the five browser dialogs removed. Guard tests: no browser dialogs, no corner ×, no message written onto a page outside a pop-up. Switch `UI_POPUPS`.

**Stop 2:** Doug runs a short check script across five applications.

### Phase 3 — the header, menu, Help shell and My Settings (UI-30, UI-33)

**Built as v0.428.0.** The shared header and member menu on every page, subtitles removed, Home, the designated-tab list, tab titles, Back buttons. The Help pop-up with links, About and What's new; the help agent, Report a defect and Request an enhancement come in phase 8. The sign-in renewal and the sign-in pop-up. Switch `UI_HEADER`.

**Stop 3:** Doug moves between applications and records on the Association, and lets a sign-in lapse.

### Phase 4 — grids (UI-22, UI-23, UI-31, UI-21, UI-32)

**Built as v0.429.0 (the shared pieces; each grid's search, selection and whole-list loading are switched on as its screen is converted in phase 6).** The shared grid loads whole lists, gains selection with the warning and results pop-ups, forgiving search, filter chips, counts, and per-member memory (a new table, one entry per member per grid). Double-click copying (`copy.js`) and the shared formatting functions arrive here, because grids use them most. Switch `UI_GRIDS`.

**Stop 4:** Doug works three grids, including one with a several-row action.

### Phase 5 — the pilot screen (UI-25, UI-28, UI-36)

**Built as v0.430.0, the Workspace Directories' Company record.** One record type converted end to end: its designed View screen with marked fields and the field check, its Edit pop-up with checks, tidying and drafts (a new table), and its tabs. The pilot is chosen in decision D1 below. Switch `UI_PILOT`.

**Stop 5:** Doug reviews the pilot as a member would. What it teaches is written into `UI-STANDARDS.md` before any other screen is converted.

### Phase 6 — the rest, one application at a time

Each application gets its View screens, Edit pop-ups and tabs, in an order Doug sets at stop 5. One stop per application.

### Phase 7 — courses and screen text (UI-26, UI-27)

**Built as v0.431.0 (the per-course plain-language rewrites are owed).** The course page and runbook pages rebuilt to UI-26; the banned-words guard test; trainer text moved off the trainee's page; then the courses rewritten one at a time, hardest first.

**Stop 7:** Doug takes one rewritten course on the Association.

### Phase 8 — Help completed

**Built as v0.432.0 (the course and Analytics agents keep their own; D2 drafted as email).** The one help agent (bringing in the course and Analytics agents), Report a defect, Request an enhancement, and My Settings' date format and user profile.

**Stop 8:** Doug asks the agent three questions from three applications and files one defect.

### Phase 9 — the accessibility check (UI-34)

The `axe` check run over every page; findings fixed or recorded. Run again whenever several user interface changes have built up.

### Phase 10 — track B: colours, buttons, markers and filters (UI-6, UI-15, UI-18, UI-20, UI-31)

Added 12-12-26 (Doug's go: "start track B"), from `UI-STANDARDS.md` revision 0.34 and `prds/ui-grid-fit-and-buttons-plan.md` revision 0.4, whose track A (UI-37, grids fit the window) the Training center session builds. **The shared grid files** (`frontend/shared/grid.js`, `grid.css`, `splitpane.js`) are edited by one session at a time: this session tells the Training center session before it starts in them and when its push lands.

**How each round runs (Doug, 12-12-26).** One look round at a time on the local copy (`http://localhost:8010/`), with its clickable addresses given to Doug every time; Doug's changes are made on the local copy in the same round; one push per round, after the full suite (`uv run pytest -q -n auto`). Every change stays behind its switch (`UI_LOOK` for colours, buttons and markers; `UI_GRIDS` for filters), off in Cleveland's production. A change that alters nothing on screen, such as a colour moved into a token with the same value, needs no switch.

**Status (12-13-26): track B is built and live, switches off in Cleveland's production.** B1a as v0.448.0 (no change on screen, checked by comparing six pages); B1b as v0.450.0, stop B1 passed (Doug's decisions: Client Administration shows no gold; no red buttons, on condition every delete asks first, so six deletes gained a pop-up; the course page's Done button to its own session); B2 as v0.451.0, stop B2 passed; B3 as v0.453.0, stop B3 passed on the local copy and, for Submission Admin and Event Administration, on the Association (Event Administration's held v0.447.0 build shipped here without its chip); B4, `UI-STANDARDS.md` revision 0.35. The Training center's two B3 edits are its own session's. Two departures recorded in the change log of revision 0.6: the B1a tokens are named by colour family and depth, not by purpose; the shared styles do not follow a chapter's brand tokens except for gold.

**Round B1a — every shared colour a token (UI-6).** Each colour written into a shared stylesheet (`frontend/shared/*.css`, about 600 today across 23 files) becomes a named token in `tokens.css` with the same value, so nothing on screen changes. Tokens are named by purpose (button, marker, panel, header, pop-up, grid, chart), and the five meaning colours (red, amber, navy, green, purple) are their own tokens, never changed by a chapter's colour file. Guard test: a colour written directly into a shared stylesheet other than `tokens.css` fails. *No look round:* checked by Claude comparing pages before and after; pushed after the full suite.

**Round B1b — buttons (UI-20, UI-18).** One shared button style, 36 pixels high with 14-pixel text, its colours from the tokens: gold for the one main action of a page or pop-up, pale navy for every other action, white with a navy border for Cancel or Close (replacing the grey fill in the shared pop-up and in the pages that copied it). Every page that shows more than one gold button gets one main action or none; Claude drafts which, page by page, and Doug decides at the stop. The grid footer's Clear sort, Reset columns and Clear selection become buttons (`grid.js`, `grid.css`; the Training center session told first). Guard test: a button height or a gold fill defined outside the shared style fails. **Stop B1: Doug looks on the local copy** at the home page, Client Management's record and Edit pop-up, Client Administration, Mentor Administration, the Workspace Directories and the Training center, at the addresses given; changes are made in the same round; then the push.

**Round B2 — markers as coloured words (UI-6, UI-15, UI-20).** The `cbm-pill` and `cbm-count` boxes in the shared panel styles, and every page's own status pills, badges and count boxes, become coloured words in the meaning colours with no box and no fill: *Completed* in green, *Overdue* in red, *Draft* in grey italic. A search lists them before the round starts (`cbm-pill` and `cbm-count` are in 11 files; about 25 pages draw a pill, badge or chip of their own). UI-15's answer choices become one coloured word per choice. Guard test: a filled marker (a background on a pill, badge, chip or count class) fails. **Stop B2: Doug looks on the local copy** at the home page, Client Management's list and record, Submission Admin's statuses, a survey's answers and Chapter News; then the push.

**Round B3 — filters without chips (UI-31).** In the shared grid (`grid.js`, `grid.css`; the Training center session told first): the chip line is replaced by a filtered drop-down list marked in place (a navy border, its value in bold), "filtered" in the count line ("12 of 184 mentors, filtered"), and one Clear filters button always present beside the filters, which says so in a pop-up when nothing is filtered. Applied to the nine lists with chips today (Client, Partner and Funder Management's records; the four Workspace Directories; Client Administration's engagements and Available Mentors; Mentor Administration's roster; Submission Admin's queue), to Event Administration's list (v0.448.0, built with a chip and held unpushed: it is folded into this round) and to the Training center. **Stop B3: Doug looks on the local copy** at Client Management, the Companies directory, Client Administration and the Training center; Submission Admin and Event Administration, switched off on the local copy, are looked at on the Association after the push; then the push.

**Round B4 — the record.** `UI-STANDARDS.md` notes each rule as built and names its guard tests; the build choices and the page audit are brought up to date. No stop; Doug reads it at the end.

## 5. Decisions for Doug

- **D1 — the pilot screen. Settled: the Workspace Directories' Companies record** (Doug, 12-10-26). It needs a grid, a designed View screen, an Edit pop-up, tabs and filters, so it exercises every shared piece; it is staff-facing and low-risk; and UI-25 already rules its CRM-layout pop-up out. The alternative is Client Management's engagement record, the screen mentors use most: the biggest gain, but the biggest risk if the pilot teaches something that changes the rules.
- **D2 — where Report a defect and Request an enhancement are sent** (phase 8). Drafted: a queue in Submission Admin (`prds/ui-standards-build-choices.md`); Doug confirms or changes it at the final review.

## 6. Not in this plan

- The mobile-optimized application for phones (UI-35), which gets its own plan.
- New features: this plan changes how existing screens look and behave, not what they do.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.6 | 12-13-26 00:03 | Claude (Claude Code) | Phase 10 status: track B built and live (v0.448.0 to v0.453.0), stops B1 to B3 passed, B4 written. |
| 0.5 | 12-12-26 17:52 | Claude (Claude Code) | Phase 10, track B of `prds/ui-grid-fit-and-buttons-plan.md`: rounds B1a (tokens), B1b (buttons), B2 (markers), B3 (filters) and B4 (the record), with stops B1 to B3 on the local copy and one push per round (Doug, 12-12-26). |
| 0.4 | 12-10-26 03:19 | Claude (Claude Code) | Doug: build all nine phases, then one final review; stops become the review's checklist; choices drafted in `prds/ui-standards-build-choices.md`; standing permission to push each piece after a green full suite, dark in production. |
| 0.3 | 12-10-26 01:03 | Claude (Claude Code) | Phase 1 built as v0.426.0 behind `UI_LOOK`; stop 1 owed. |
| 0.2 | 12-10-26 00:55 | Claude (Claude Code) | Approved by Doug; D1 settled: the pilot is the Workspace Directories' Companies record. |
| 0.1 | 12-10-26 00:47 | Claude (Claude Code) | First draft, from `UI-STANDARDS.md` revision 0.23 and a count of the repository's screens. |
