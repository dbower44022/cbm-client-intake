# UI standards

Last Updated: 12-09-26 13:31 · Revision 0.1 — see the change log at the end.

This file is the one home of the user interface standards for every page this repository serves: the staff and mentor applications, the public forms and the public pages. A rule about how a page looks or behaves belongs here, and nowhere else. The root `CLAUDE.md` carries one line pointing here.

## How this file is enforced

A Claude Code session cannot change a user interface file until it has read this file in that session. The gate is a project hook, `.claude/hooks/ui_standards_gate.py`, registered in `.claude/settings.json`; both are committed, so every computer that opens the repository has them, after Claude Code's one-time "trust this folder" question. A user interface file is any file under a `frontend/` folder, and any `.html` or `.css` file. The gate judges the Edit, Write, MultiEdit and NotebookEdit tools by their file, and a shell command by whether it names a user interface file together with a writing pattern (`sed -i`, a `>` redirect, `tee`, `cp`, `mv`, `rm`, an inline Python script); reading commands pass. The first such change in a session is refused with a message to read this file with the Read tool, and that read unlocks user interface changes for the rest of the session. The gate fails open: an error inside it lets the change through rather than stop all work. `tests/test_ui_standards_gate.py` checks it.

The gate cannot see user interface written by Python code, such as the chapter website's mentor profile (`website/content.py`). The pointer line in the root `CLAUDE.md` covers that case.

A rule that a machine can check also has a guard test, named under the rule. A rule with no test depends on the reader.

**Changing this file.** Each rule has a number that never changes and is never reused. A new rule takes the next number. A withdrawn rule stays, marked withdrawn, with the date and the reason. Every change bumps the revision and adds a change log row.

## Page setup

### UI-1 · `busy.js` loads first on every page

Every application page loads `frontend/shared/busy.js` before any other script. It wraps `fetch` and `XMLHttpRequest`, so it must come before any script that can start a request. It gives every button press a spinner, shows a *Loading…* pill while a page opens, and reports browser failures to the web log (`client-error`). It is visual only and never sets `disabled`.

Wrap every grid or panel that waits on the server in `CBMBusy.loading(el, promise)`. Manual control: `var done = CBMBusy.start(btn); … done();`.

Test: `tests/test_home_mentoring.py::test_every_staff_page_applies_the_text_size_right_after_busy_js` for staff pages.

### UI-2 · `textsize.js` follows `busy.js`; no bare `vh` or `vw`

Every staff and mentor page loads `frontend/shared/textsize.js` right after `busy.js` (Doug's ruling 11-18-26, v0.348.0). The member's text size, chosen on the home page, scales the page with CSS `zoom`. Zoom enlarges window units too, so a staff page's CSS or JavaScript never writes a bare `vh` or `vw`: write `calc(90 * var(--cbm-vh, 1vh))`. Public pages do not load `textsize.js`.

Test: `tests/test_home_mentoring.py::test_every_staff_page_applies_the_text_size_right_after_busy_js`.

### UI-3 · No page names the organisation in its text

Every `<title>`, footer and piece of body text uses the `{{org}}` token for the organisation's name and `{{abbr}}` for its acronym, substituted as the page is served (`core/branding.py`; settings `ORGANIZATION_NAME` and `ORGANIZATION_ABBREVIATION`). Every page also carries `<meta name="cbm-org" content="{{org}}" />` in its head, which is how its scripts read the name. Server messages use `branding.abbr()`; labels built at import time use `branding.render_text()`.

`CBM`, `cbm-`, `--cbm-*` and `data-cbm-*` are identifiers, not text, and are never renamed. Chapter colours come from `CHAPTER_TOKENS_URL`, a stylesheet that may redefine `--cbm-*` on `:root` and nothing else. CRM list values and the CRM's own field labels are data, not page text, and are exempt.

Test: `tests/test_shared_branding.py` fails on a hardcoded name and on a page without the meta tag.

## Layout

### UI-4 · Never cap page width

No page, form or panel has a maximum width. Members use 4K monitors; density comes from fields sized to their content that pack across the full width, never from a narrower page. This rule outranks any plan or prompt document: a width cap in a specification is flagged to Doug before it is built.

Test: none.

### UI-5 · Every grid uses the shared grid

Every grid is enhanced with `frontend/shared/grid.js` and `grid.css` (Doug's ruling 10-27-26): `CBMGrid.enhance(table, {key, onSort})` gives resizable columns, alternating rows and sorting on several columns. A server-paged grid sorts through `onSort`; its unsortable columns carry `data-sortable="false"` and say why. A grid with a preview pane puts `frontend/shared/splitpane.js` between them. A long free-text column, such as a reason or a note, goes last, so the short fields read first. Plan: `prds/shared-grid-plan.md`.

Test: `tests/test_shared_grid.py` and the `tests/test_grid_*.py` files.

### UI-6 · Reworked screens use the shared panel standard

A screen reworked after the new home page takes its look from `frontend/shared/panel.css`, the shared panel standard.

Test: none.

### UI-7 · No purpose line under a panel title

A panel's title is never followed by a one-line sentence saying what the panel is for (Doug, 12-03-26: "Do not add a one-line purpose ever"). Clarity comes from the title, the layout and the content. This is never offered as a fix.

Test: none.

## Buttons and actions

### UI-8 · Buttons are never disabled and never hidden

An action button is always visible and always active, including when the member lacks the permission or has not filled in a required input. On click, the page checks and shows a message naming the missing input or the missing permission, then does nothing else (Doug, 07-17-26 and 07-19-26: a hidden button "reads as a bug" and causes support calls). Menu items follow the same rule. Two things stay allowed: a short disable while a request is in flight ("Sending…"), and an action left out by design because it belongs to another application, which no permission would ever make appear.

Test: none across the product.

### UI-9 · An action is a button, never a link

An action is always a button, never text styled as a link (Doug, 11-15-26). Real navigation to another page may stay a link. Where a screen has one main action and several lesser ones, the main action is the primary button and a second button, **Other Actions ▾**, opens a drop-down list of the rest. Dialog footers follow the rule too: Back is a secondary button, not a link.

Action buttons and menus sit on the right of the screen, on list pages as well as record pages. Items in a drop-down list carry no description beneath them; the pop-up the item opens says what it does (Doug, 12-04-26).

Test: `tests/test_analytics_manage_actions.py::test_no_browser_dialogs_or_link_buttons`, for the Analytics Manage view only.

### UI-10 · Every action opens a pop-up

Every action opens a pop-up window, never a form drawn above the grid (Doug, 12-04-26). A confirmation is a pop-up too, never the browser's own `confirm`, `alert` or `prompt`. Worked example: `servers/frontend/app.js` (`modal()`).

Test: `tests/test_analytics_manage_actions.py::test_no_browser_dialogs_or_link_buttons`, for the Analytics Manage view only.

## Fields

### UI-11 · Every date and time uses `CBMDateTime`

Every date or date-and-time field uses `frontend/shared/datetime.js` and `datetime.css`: a date input plus a half-hour slot grid with an "Other time" choice. Never a raw `datetime-local`. The control converts between local time and the CRM's UTC; `create({value})` takes a CRM stamp and `read(el)` returns one, so no page does date arithmetic. (A raw `datetime-local` once made every event the Events editor created four hours early.)

Test: `tests/test_shared_datetime.py` fails on any new quoted `"datetime-local"`.

### UI-12 · Every rich text field uses `CBMRichText`

Every rich text field uses `frontend/shared/richtext.js`, wrapping the vendored Jodit editor; a page never builds its own `contenteditable`. Load `jodit.min.css`, `jodit.min.js` and `richtext.js` before the page's own script. The image rules, including the two editors that refuse images by ruling, are in the root `CLAUDE.md` Conventions section.

Test: none found.

### UI-13 · Every postal address takes a pasted address

Every postal-address form wires `frontend/shared/address-paste.js` and `.css`: a whole address pasted into the first input splits across the street, second line, city, state and ZIP code inputs, with an Undo. Its writes send bubbling `input` and `change` events. Plan: `prds/address-paste-parsing-plan.md`.

Test: `tests/test_shared_address.py`; a new address page is added to `ADDRESS_PAGES` there.

### UI-14 · Every email address is a compose link

Every email address shown on a staff page opens the application's own composer, never a bare `mailto:` link. Record pages use the record's composer; every other page uses the shared `quickmail.js` widget.

Test: `tests/test_shared_compose.py`, `tests/test_quicksend.py`.

## Showing information

### UI-15 · Answers stand out from questions

Wherever a staff page shows questions with their answers, such as survey or profile answers, the answer is the prominent element: the question a small grey label, the answer dark and larger in a tinted box, each choice of a multiple-choice answer as its own chip, and "Not answered" pale and in italics (Doug, 11-16-26). Such a view is drawn from structured data, never from ready-made HTML. Worked example: `surveys.answers.answer_sections`.

Test: none.

### UI-16 · Lists put one item per line

A list of three or more items on a page puts each item on its own line, never a run joined by commas or semicolons (Doug, 09-18-26).

Test: none.

## Guided flows

### UI-17 · Setup and repair are wizards, not lists

When a page guides a member through setting something up or fixing it, it shows one question or one action at a time, each saying what it is, why it matters and how to do it. The step is checked before the next appears, and the next depends on the result. A finished or discarded item shrinks to one line. A step whose effect the page already shows is never asked (Doug, 11-13-26: "Simple, Easy, Reliable"). Rulings W1 to W6 in `prds/integrations-tab-plan.md`.

Test: none.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-09-26 13:31 | Claude (Claude Code) | Created (Doug's decision, option C, with the gate). Gathers seventeen existing rules from the root `CLAUDE.md` and from Claude's memory folder on one computer; six of them (UI-7, UI-9, UI-10, UI-15, UI-16, UI-17) were held only in that memory folder until now. No new rule. |
