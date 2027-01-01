# UI standards

Last Updated: 01-01-27 12:58 · Revision 0.61 — see the change log at the end.

This file is the one home of the user interface standards for every page this repository serves: the staff and mentor applications, the public forms and the public pages. UI-1 to UI-38 govern the applications; the public forms and pages follow only the rules their own section, Public pages, names (Doug, 12-10-26). A rule about how a page looks or behaves belongs here, and nowhere else. The root `CLAUDE.md` carries one line pointing here.

## How this file is enforced

A Claude Code session cannot change a user interface file until it has read this file in that session. The gate is a project hook, `.claude/hooks/ui_standards_gate.py`, registered in `.claude/settings.json`; both are committed, so every computer that opens the repository has them, after Claude Code's one-time "trust this folder" question. A user interface file is any file under a `frontend/` folder, and any `.html` or `.css` file. The gate judges the Edit, Write, MultiEdit and NotebookEdit tools by their file, and a shell command by whether it names a user interface file together with a writing pattern (`sed -i`, a `>` redirect, `tee`, `cp`, `mv`, `rm`, an inline Python script); reading commands pass. The first such change in a session is refused with a message to read this file with the Read tool, and that read unlocks user interface changes for the rest of the session. The gate fails open: an error inside it lets the change through rather than stop all work. `tests/test_ui_standards_gate.py` checks it.

The gate cannot see user interface written by Python code, such as the chapter website's mentor profile (`website/content.py`). The pointer line in the root `CLAUDE.md` covers that case.

A rule that a machine can check also has a guard test, named under the rule. A rule with no test depends on the reader.

**How a rule is written.** Each rule states the rule with its build notes, then **What the member sees**, written in full here rather than left in a plan, then its test. The plan a rule came from keeps the history and the reasons; when the two differ, this file governs, and the plan is corrected.

**Changing this file.** Each rule has a number that never changes and is never reused. A new rule takes the next number. A withdrawn rule stays, marked withdrawn, with the date and the reason. Every change bumps the revision and adds a change log row.

## Page setup

### UI-1 · `busy.js` loads first on every page

Every application page loads `frontend/shared/busy.js` before any other script. It wraps `fetch` and `XMLHttpRequest`, so it must come before any script that can start a request. It gives every button press a spinner, shows a *Loading…* pill while a page opens, and reports browser failures to the web log (`client-error`). It is visual only and never sets `disabled`.

Wrap every grid or panel that waits on the server in `CBMBusy.loading(el, promise)`. Manual control: `var done = CBMBusy.start(btn); … done();`.

**What the member sees.**
- A button whose press goes to the server shows a spinner inside itself until the answer arrives (Doug, 07-20-26: "immediately after any button press a spinner is displayed so the user knows the press worked"). The button keeps its size.
- A button that only changes the page, such as a tab or a Close, shows no spinner, because it already answers at once.
- A page that is opening shows a *Loading…* pill until its first data arrives.
- A grid or panel waiting on the server shows a spinner over itself, its old content dimmed, until the answer arrives.
- A link or button that opens another page shows a spinner on itself until the browser leaves or the new tab opens.

Test: `tests/test_home_mentoring.py::test_every_staff_page_applies_the_text_size_right_after_busy_js` for staff pages.

### UI-2 · `textsize.js` follows `busy.js`; no bare `vh` or `vw`

Every staff and mentor page loads `frontend/shared/textsize.js` right after `busy.js` (Doug's ruling 11-18-26, v0.348.0). The member's text size, chosen on the home page, scales the page with CSS `zoom`. Zoom enlarges window units too, so a staff page's CSS or JavaScript never writes a bare `vh` or `vw`: write `calc(90 * var(--cbm-vh, 1vh))`. Public pages do not load `textsize.js`.

**What the member sees.**
- The home page offers three text sizes: Standard, Large and Larger (Doug, 11-18-26: "Most of our mentors are older so will probably like a larger font").
- The chosen size is kept as the member's preference, so it follows them to any computer, and every staff and mentor page opens at that size.
- At Large and Larger the whole page grows, as with the browser's own zoom, and a pop-up sized to the window still fits the window.
- The public forms and pages always show Standard.

Test: `tests/test_home_mentoring.py::test_every_staff_page_applies_the_text_size_right_after_busy_js`.

### UI-3 · No page names the organisation in its text

Every `<title>`, footer and piece of body text uses the `{{org}}` token for the organisation's name and `{{abbr}}` for its acronym, substituted as the page is served (`core/branding.py`; settings `ORGANIZATION_NAME` and `ORGANIZATION_ABBREVIATION`). Every page also carries `<meta name="cbm-org" content="{{org}}" />` in its head, which is how its scripts read the name. Server messages use `branding.abbr()`; labels built at import time use `branding.render_text()`.

`CBM`, `cbm-`, `--cbm-*` and `data-cbm-*` are identifiers, not text, and are never renamed. Chapter colours come from `CHAPTER_TOKENS_URL`, a stylesheet that may redefine `--cbm-*` on `:root` and nothing else. CRM list values and the CRM's own field labels are data, not page text, and are exempt.

**What the member sees.**
- Every page, tab title and footer names the member's own chapter, as set at System Settings, and never another chapter's name.
- A chapter's colour file changes the colours of every page; it never changes the layout or what a colour means (UI-6).

Test: `tests/test_shared_branding.py` fails on a hardcoded name and on a page without the meta tag.

## Layout

### UI-4 · Never cap page width

No page, form or panel has a maximum width. Members use 4K monitors; density comes from fields sized to their content that pack across the full width, never from a narrower page. This rule outranks any plan or prompt document: a width cap in a specification is flagged to Doug before it is built.

Two exceptions (Doug, 12-10-26). A block of running text may be held to about 75 characters a line, for reading; a field, grid or panel never is, and a small box standing on its own, such as the sign-in card, may keep its size. The public forms keep a centred column of about 750 pixels (see Public pages).

**What the member sees.**
- Every page fills the browser window, however wide.
- A form packs its fields side by side, each sized to what it holds, rather than stacking full-width boxes in a narrow column (Doug, 07-14-26: a narrow page "just makes the app look like the 1990s").

Test: none.

### UI-5 · Every grid uses the shared grid

Every grid is enhanced with `frontend/shared/grid.js` and `grid.css` (Doug's ruling 10-27-26): `CBMGrid.enhance(table, {key, onSort, toolbar})` gives resizable columns, alternating rows, sorting on several columns and, through `toolbar`, the one toolbar and filter panel of UI-31 (`frontend/shared/gridbar.js`). A server-paged grid sorts through `onSort`; its unsortable columns carry `data-sortable="false"` and say why. A grid with a preview pane puts `frontend/shared/splitpane.js` between them. A long free-text column, such as a reason or a note, goes last, so the short fields read first. Plan: `prds/shared-grid-plan.md`.

**What the member sees.**
- **How a grid fits the window** (row height, minimum widths, sideways scrolling, the preview pane's toggle, widths per kind of screen) is UI-37.
- **Resizable columns.** Every column has a handle on its right edge. Dragging it changes the column's width, and a double-click fits the column to its widest cell. A keyboard user tabs to the handle and uses the left and right arrow keys. Each grid remembers its widths for the member, on any computer, for each kind of screen (UI-31, UI-37), and **Reset columns**, in the drop-down at the right end of the grid's toolbar (UI-31), restores them.
- **Alternating rows.** Every second row is shaded. The selected row and a hovered row stay distinct from the shading.
- **Sorting on several columns.** A click on a heading sorts by that column alone, and a second click reverses it. Shift-click adds the column as the next sort key, and the heading shows its position: ▲1, ▼2. A plain click starts again from one column. **Clear sort**, in the same drop-down, returns the grid to its starting order. Numbers sort as numbers and dates as dates.
- **A grid too large to load whole** (UI-22) sorts only by the columns the server can sort; a heading that cannot sort says so in its tooltip.
- **The preview divider.** On a screen with a preview pane, a bar between the grid and the pane drags to resize both. With focus, the arrow keys move it; a double-click restores the default. Its position is remembered in that browser.
- **Column order.** A long free-text column, such as a reason or a note, comes last, so the short fields read first.
- **The toolbar** (Doug, 12-14-26, ruling GS1, replacing the order ruled for the Workspace Directories on 12-06-26): one toolbar above every grid, in one order, left to right: **Filter**, **Clear**, the label and the count, the search box with its own **Clear**, the page's own actions, and one drop-down at the right end: the grid's **Other Actions ▾** where it has one, else **Options ▾** (ruling GS10). The whole of it is UI-31.
- **Nothing sits below a grid** (Doug, 12-14-26: "You are spreading stuff all over the place! Users hate that."). The status line that held the sort in words, **Clear sort** and **Reset columns** is gone; both are in the toolbar's drop-down. A grid not yet converted to the toolbar keeps that line until it is; UI-31 says which grids are converted.
- **On the home page, a table drawn by a dashboard panel is a plain list, not a grid** (Doug, 12-15-26, ruling GS12: "make home page tables plain lists"). In Chapter Analytics and My Analytics the rows table, the ranked list and the two-field table show the same figures and rows in the order the metric gives; their headings do not sort, their columns do not resize, and nothing sits below them. My clients is not a dashboard table and keeps its grid (UI-38).
- **While it loads,** the grid shows the spinner of UI-1.

Test: `tests/test_shared_grid.py` and the `tests/test_grid_*.py` files.

### UI-6 · Reworked screens use the shared panel standard

A screen reworked after the new home page takes its look from `frontend/shared/panel.css`, the shared panel standard.

**What the member sees** (from `prds/home-page-plan.md` § 5):
- The page behind the panels is a pale grey; each panel is white, with a 1-pixel border, 8-pixel corners and no shadow.
- Rows inside a panel are separated by 1-pixel dividers, never by gaps.
- **A panel's head is a mid navy band,** `#D6E1EE`, so the top of every panel reads at a glance on a page of several panels (Doug, 12-09-26, option B2 of five drawn). It applies wherever panels are used. A button in the head has a white fill, so it stands out from the band (UI-20).
- A panel's title, in that band, is 18-pixel bold navy text in normal capitalisation; a count may follow it as a number in a coloured word, never in a box (UI-20). A heading inside a panel is a small, upper-case, letter-spaced grey label that always ranks below the title.
- A row shows the record's name in strong text and the reason in body text. Only the single most urgent row in a list may carry the red tint.
- The one main action of a page or pop-up is gold with white text; every other action has a pale navy fill with navy text; Cancel or Close is white with a navy border (UI-18, UI-20). Every button is 36 pixels high (UI-20).
- **Colour means status and urgency, and nothing else.** Everything else is navy, grey or white. The five meanings are fixed, and a chapter's colour file cannot change them:
  - red: overdue or at risk
  - amber: missing, waiting, or must be acknowledged
  - navy: information, such as an email, a summary, new or pinned
  - green: healthy, such as Active
  - purple: the staff work queue
- **Exception: the × that dismisses a row on the home page is soft red** (Doug, 12-23-26, #166; UI-19), though nothing is overdue or at risk. His reason: the word "Dismiss" repeated down the panel blended with the other text and did not look like a button.
- **Exception: the band that says a report goes to Production is red, though nothing is wrong** (Doug, 12-23-26, #169, ruling CM5), so that practice is never sent there by mistake. The band for Testing is amber and black stripes. It is for this one use: the report form, and the test copy's own Central services page, on a system with two central systems (UI-20). The words and the stripes differ as well as the colour; with a computer's high-contrast colours the outline is solid for Production and dashed for Testing.
- **A status or a marker is a coloured word, never a filled box** (Doug, 12-12-26; UI-20): *Completed* in green, *Overdue* in red, *Draft* in grey italic. Only a button has a filled shape.
- Colour never carries meaning alone: every marker is a word that says its meaning. All text reaches a contrast of 4.5 to 1 with its background.
- A panel with nothing to show says so in one plain line.

Build (Doug, 12-12-26): every colour the shared styles use, for buttons, markers, panels, the header, pop-ups and grids, is a named token in `frontend/shared/tokens.css`, and the shared styles use only tokens. One file then defines the colour scheme, and a chapter's colour file (UI-3) changes it everywhere. The five meaning colours above stay fixed. A guard test fails on a colour written directly into a shared stylesheet.

Built 12-12-26: every colour in the shared stylesheets is a token (v0.448.0, round B1a, each keeping its value as the `var()` fallback, named by colour family and depth); the markers' five meaning colours and grey are the `--cbm-marker-*` tokens (v0.451.0, round B2), behind `UI_LOOK`. The shared styles do not yet use a chapter's brand tokens for anything but gold, so a chapter's colour file changes only the main action's gold (Doug to decide whether the navy follows).

Test: `tests/test_ui_tokens.py` (a colour written directly into a shared stylesheet fails); `tests/test_ui_look.py::test_every_filled_marker_is_a_coloured_word`.

### UI-7 · No purpose line under a panel title

A panel's title is never followed by a one-line sentence saying what the panel is for (Doug, 12-03-26: "Do not add a one-line purpose ever"). Clarity comes from the title, the layout and the content. This is never offered as a fix.

An instruction the member needs is not a purpose line, but it never sits under a panel title either: an instruction about one field is that field's one-line help (UI-28), a line about the whole panel goes under the panel's main field, and a sentence that only says what the panel is for is deleted (Doug, 12-10-26).

**What the member sees.** A panel's title, then its content. Nothing between them.

Test: none.

## Buttons and actions

### UI-8 · Buttons are never disabled and never hidden

An action button is always visible and always active, including when the member lacks the permission or has not filled in a required input. On click, the page checks and shows a message pop-up (UI-18) naming the missing input or the missing permission, then does nothing else (Doug, 07-17-26 and 07-19-26: a hidden button "reads as a bug" and causes support calls). Menu items follow the same rule. A button that resets something to a standard setting, such as a grid's **Clear**, acts silently every time, also when the setting is already there: the press does act, and its result is on the screen to see (Doug, 12-14-26, ruling GS11, UI-31). Two things stay allowed: a short disable while a request is in flight ("Sending…"), and an action left out by design because it belongs to another application, which no permission would ever make appear.

Also left out by design (Doug, 12-10-26): an action whose feature is switched off for the chapter, or whose CRM field does not exist; a menu with no item the member may use; and a wizard's Back, Next and Submit, shown only on the steps where they can act.

**What the member sees.**
- Every button the screen offers is there and clickable, whatever the member's permissions and whatever they have filled in.
- A click that cannot proceed shows a pop-up saying why, in words such as "Choose a mentor first" or "You don't have permission to edit this record — ask staff if you need it". Nothing else happens.
- A button that is sending shows its spinner (UI-1) and may refuse a second click until the answer arrives.

Test: none across the product.

### UI-9 · An action is a button, never a link

An action is always a button, never text styled as a link (Doug, 11-15-26). Real navigation to another page may stay a link. Where a screen has one main action and several lesser ones, the main action is the primary button and a second button, **Other Actions ▾**, opens a drop-down list of the rest. Dialog footers follow the rule too: Back is a secondary button, not a link. Inside a pop-up, the order of the buttons is UI-18's: Cancel or Close rightmost, the actions to its left.

Action buttons and menus sit on the right of the screen, on list pages as well as record pages. Items in a drop-down list carry no description beneath them; the pop-up the item opens says what it does (Doug, 12-04-26).

**What the member sees.**
- Every action looks like a button. Blue underlined text always goes to another page and never does anything else.
- A screen's main action is one primary button. Every other action is in the drop-down list of the **Other Actions ▾** button beside it.
- The action buttons are on the right of the screen.
- A drop-down list shows only the actions' names.
- **On a grid, Other Actions ▾ also holds the grid's own choices** (Doug, 12-14-26, ruling GS10): the record's actions first, then a ruled line, then the choices about the grid itself, such as *Include archived*, **Clear sort** and **Reset columns** (UI-31). The group has no heading; the line keeps the two apart. A grid whose page has no Other Actions ▾ has **Options ▾** in its place, holding only those choices. A toolbar never has two drop-downs.

Test: `tests/test_analytics_manage_actions.py::test_no_browser_dialogs_or_link_buttons`, for the Analytics Manage view only.

### UI-10 · Every action opens a pop-up

Every action opens a pop-up window, never a form drawn above the grid (Doug, 12-04-26). A confirmation is a pop-up too, never the browser's own `confirm`, `alert` or `prompt`. Worked example: `servers/frontend/app.js` (`modal()`).

Exceptions (Doug, 12-10-26): a settings page, such as My settings, keeps its forms on the page, and they still follow UI-28's checks, without drafts; Marketing Management's Review queue keeps its typing and Enter in the row, recorded in `campaigns/CLAUDE.md`; and a control shown only in dry run is outside the standard.

**What the member sees.**
- Every action opens a pop-up window over the page: a title, the fields or the question, a place for a message, and the buttons at the foot.
- The pop-up says what the action will do, which is why the drop-down list does not (UI-9).
- A problem is shown inside the pop-up, in its foot (UI-18), and the pop-up stays open so nothing typed is lost.
- The browser's own grey dialog boxes never appear.

Every delete of data asks first in a pop-up that says what is lost (Doug, 12-12-26, the condition of UI-20's no red button); built v0.450.0 for the six deletes that acted at once.

Test: `tests/test_analytics_manage_actions.py::test_no_browser_dialogs_or_link_buttons`, for the Analytics Manage view only; `tests/test_ui_look.py::test_every_delete_asks_first`.

## Fields

### UI-11 · Every date and time uses `CBMDateTime`

Every date or date-and-time field uses `frontend/shared/datetime.js` and `datetime.css`: a date input plus a half-hour slot grid with an "Other time" choice. Never a raw `datetime-local`. The control converts between local time and the CRM's UTC; `create({value})` takes a CRM stamp and `read(el)` returns one, so no page does date arithmetic. (A raw `datetime-local` once made every event the Events editor created four hours early.)

**What the member sees.**
- A date box beside a time box. Clicking the time box opens a grid of half-hour slots, Morning (8:00 to 11:30 AM) and Afternoon and evening (12:00 to 7:30 PM), in four columns, picked with one click.
- An **Other time** choice takes any time typed by hand. There are no long minute lists.
- Where the page can read the member's calendar, a slot that clashes with something already on it is tinted and says what clashes. The slot can still be chosen.
- Every time is shown in the member's own local time.

Test: `tests/test_shared_datetime.py` fails on any new quoted `"datetime-local"`.

### UI-12 · Every rich text field uses `CBMRichText`

Every rich text field uses `frontend/shared/richtext.js`, wrapping the vendored Jodit editor; a page never builds its own `contenteditable`. Load `jodit.min.css`, `jodit.min.js` and `richtext.js` before the page's own script. The image rules, including the two editors that refuse images by ruling, are in the root `CLAUDE.md` Conventions section.

**What the member sees.**
- One editor, with the same toolbar, in every place that takes formatted text.
- Pasted text arrives cleaned of anything unsafe.
- An Insert image button appears only where the text's readers can see an image; the mentor's public website text and the email signature never take images. The signature editor has an **Insert logo** button instead, which places the chapter's public logo.

Test: none found.

### UI-13 · Every postal address takes a pasted address

Every postal-address form wires `frontend/shared/address-paste.js` and `.css`: a whole address pasted into the first input splits across the street, second line, city, state and ZIP code inputs, with an Undo. Its writes send bubbling `input` and `change` events. Plan: `prds/address-paste-parsing-plan.md`.

**What the member sees** (from the staff guide, `address-paste.md`):
- A whole address copied from a website, an email signature or a map listing is pasted into the first address box, and the street, second line, city, state and ZIP code boxes fill themselves in. For example, `1234 Main St Suite 200, Cleveland, OH 44113` gives *1234 Main St* / *Suite 200* / *Cleveland* / *OH* / *44113*.
- It copes with an address on one line or several, and a company name in front of it.
- An **Undo** appears beside the boxes and puts back what was there.
- Typing an address by hand is never touched. Anything that does not look like a United States address, or lacks a state or a ZIP code, is left alone.
- Nothing leaves the browser: the address is not looked up or checked.

Test: `tests/test_shared_address.py`; a new address page is added to `ADDRESS_PAGES` there.

### UI-14 · Every email address is a compose link

Every email address shown on a staff page opens the application's own composer, never a bare `mailto:` link. Record pages use the record's composer; every other page uses the shared `quickmail.js` widget.

**What the member sees.**
- Clicking an email address opens a pop-up composer that sends from the member's own mailbox, or from the shared mailbox on staff tools, named on screen.
- The composer is a large, resizable window with To, Cc and Bcc, a searchable template picker, attachments with their sizes and a 20 MB total, and Ctrl+Enter to send.
- Closing it with a typed message asks first, and the draft is kept in that browser, so an accidental close never loses a message.
- If the email sent but could not be recorded in the CRM, the composer says so and offers a retry.
- Where sending is not available, the click opens the member's own email program instead.

Test: `tests/test_shared_compose.py`, `tests/test_quicksend.py`.

## Showing information

### UI-15 · Answers stand out from questions

Wherever a staff page shows questions with their answers, such as survey or profile answers, and on the client's own read-only survey (Doug, 12-10-26), the answer is the prominent element: the question a small grey label, the answer dark and larger in a tinted box, each choice of a multiple-choice answer as its own coloured word (Doug, 12-12-26: nothing but a button has a filled shape, UI-20), and "Not answered" pale and in italics (Doug, 11-16-26). Such a view is drawn from structured data, never from ready-made HTML. Worked example: `surveys.answers.answer_sections`.

**What the member sees.** Each question as a small grey label; under it, the answer in larger dark text in a tinted box; a multiple-choice answer as one coloured word per choice, never a filled box; an unanswered question as pale italic "Not answered".

Built 12-12-26 (v0.451.0, round B2): the answer chips are coloured words, behind `UI_LOOK`; checked on screen on the staff pages, not yet on the client's own survey page.

Test: `tests/test_ui_look.py::test_every_filled_marker_is_a_coloured_word`.

### UI-16 · Lists put one item per line

A list of three or more items on a page puts each item on its own line, never a run joined by commas or semicolons (Doug, 09-18-26).

**What the member sees.** Three or more things are shown as a list, one per line, never as a long sentence of names separated by commas.

Test: none.

## Guided flows

### UI-17 · Setup and repair are wizards, not lists

When a page guides a member through setting something up or fixing it, it shows one question or one action at a time, each saying what it is, why it matters and how to do it. The step is checked before the next appears, and the next depends on the result. A finished or discarded item shrinks to one line. A step whose effect the page already shows is never asked (Doug, 11-13-26: "Simple, Easy, Reliable"). Rulings W1 to W6 in `prds/integrations-tab-plan.md`. The rule covers every setup, including an administrator's setup used once (Doug, 12-10-26).

**What the member sees** (rulings W1 to W6):
- One screen at a time, showing one question or one action, with what it is, why it matters and how to do it.
- A step the application can check is checked on that screen before the next appears; a step done in another company's screens is confirmed with **Done**.
- The wizard opens at the first step that fails its check; earlier steps count as done, and **Back** revisits any of them. With every check passing, it says the setup is complete and stops.
- A failed step shows the check's own words and what to do, and offers **Ask Claude about this**; Claude answers only when asked.
- A finished item shrinks to one line, and a step whose effect the page already shows is never asked.

Test: none.

### UI-18 · Messages and pop-ups

When a button press produces a message, the message appears in a pop-up window over the page, never as text placed on the page, because a member does not notice text on the page (Doug, 12-09-26). The one exception is a success with nothing to decide, which is shown on the pressed button itself. Every pop-up, whether a message or a form, is closed only by a button, never by an × in its corner (Doug, 12-09-26).

Build: one shared pop-up component serves every page; until it exists, a page follows this rule with its own `<dialog>`. Heights use `--cbm-vh` (UI-2).

Outside this rule (Doug, 12-10-26): the home page's birthday greeting, a celebration that closes on any click; the public calendar's Sign Up pop-up, copied from the marketing site and changed only with it; the public pages, which show a problem on the page (see Public pages); and the defect report form (Help → *Report a defect*), whose Send button keeps its success, such as "Sent, reference 395F4433 ✓", until the member presses Close, so the reference can be noted (Doug, 12-19-26, answer 122.6).

**What the member sees.**
- **A message pop-up** dims the page behind it and says three things: what happened, why, and what to do next. For example: "The mentor was not assigned. Their profile is Inactive. Change the status in Mentor Administration, then try again."
- **A success with nothing to decide** shows on the button that was pressed: it reads, for example, "Saved ✓" for two seconds, then returns to its label. No pop-up, no click. Every failure, warning and question uses a pop-up.
- **The buttons, at the foot of every pop-up:** the Cancel or Close button is the rightmost button, and every action button sits to its left. Cancel or Close is white with a navy border and navy text, where the main action is gold and any other action has a pale navy fill (UI-20; Doug, 12-12-26, option A of three drawn, replacing a grey fill that read as an error or as switched off).
- **Cancel or Close:** the button reads *Cancel* while closing would abandon something (unsaved typing, an action not taken), and *Close* when nothing would be lost. A pop-up always has one.
- **Action buttons are named by what they do,** such as *Delete mentor* or *Send anyway*, never a bare OK or Yes.
- **No × in the corner,** and a click outside the pop-up never closes it.
- **The header and the buttons never scroll away.** When the content is longer than the pop-up, only the middle part scrolls; the title stays at the top and the buttons stay visible below the scrolling part.
- **Size:** every pop-up covers a large part of the window, about 90% of its width and height, so it cannot be overlooked. Two exceptions: a very compact message, a sentence or two with its buttons, which would look strange in a large empty window, is sized to the message; and a pop-up the member must use alongside the page behind it, such as choosing a time beside a calendar, is sized to its content and placed so the relevant part of the page stays visible.
- **One pop-up at a time.** A message raised from inside a form pop-up, such as a failed save or "Discard your changes?", appears in that pop-up's foot in place of its buttons, with its own buttons; a second window is never stacked on the first. Nothing typed is lost.
- **Keyboard:** Escape does what Cancel or Close does; Enter does the main action, except where the main action deletes something.
- **An error a member may need to report** shows a short reference they can copy, such as the submission reference, and never technical detail.

Built 12-12-26 (v0.450.0, round B1b): Cancel or Close white with a navy border, in the shared pop-up and on every page (`look.js` marks a page's own Cancel and Close), behind `UI_LOOK`.

Test: `tests/test_ui_popups.py::test_cancel_or_close_is_the_last_button_and_grey` (the order; the colour is `look.css`'s).

### UI-19 · Reminders are compact, muted and dismissible

A reminder is a notice shown at the top of a page about something the member may do when they choose, such as *Training to complete*. A reminder is smaller and quieter than everything the page itself offers, so it is never mistaken for one of the page's actions and never stands in the way of the page's work; many members leave it in place and work normally (Doug, 12-09-26). Every reminder has a **Dismiss** button that stops it being shown again, until something happens that raises it afresh (Doug, 12-09-26).

Not reminders, and outside this rule: a message from a button press (UI-18), and a notice that blocks work until it is dealt with, such as the sign-in-changed cover and the terms page.

**The terms page** (Doug, 01-01-27, #177, rulings TS2, TS5 and TS6, `prds/177-terms-at-first-sign-in-plan.md`; behind `TERMS_AT_SIGN_IN`). A person with a sign-in who has not accepted the terms meets one cover over whichever application they opened, and goes no further until they accept.
- **It covers the whole window,** the header included, with one box on it. The page beneath can be neither clicked nor reached by keyboard, and no pop-up of that page shows over it.
- **One tick, in the public forms' words,** each document's name opening it in a new tab, and two buttons: **Accept and continue**, gold, then **Sign Out**. Accept and continue is never disabled: pressed without the tick, it says to tick the box first, in the box itself, which is already a pop-up (UI-18).
- **Escape does nothing** (an exception to UI-18): there is no Cancel, and a stray key must not sign anyone out.
- **After accepting, the page that was opened loads.** Somebody who signed in again over a page in use finds it as they left it (UI-33).
- **Somebody asked again** because the terms changed is told so, with the date.
- **An administrator whose acceptance cannot be recorded** gets a third button, **Open System Settings**, the one page still open to them, so that the page can be switched off.

Build: the training reminder (`frontend/shared/training.js` and `training.css`) is the first reminder; a new reminder uses the same bar. A dismissal is stored on the server for the member, never only in the browser.

**What the member sees.**
- **One compact line per reminder**, directly under the page header, in smaller text than the page, no taller than its buttons need.
- **A muted colour:** a pale navy tint with muted text, the information colour of UI-6. Never gold, never red or amber, and no heavy border, so it never looks like the page's main action or a warning.
- **Quiet buttons:** the reminder's own action, such as *Start*, and **Dismiss**, at the one button size (UI-20), with a white fill that stands out from the bar's navy tint, and never gold. Dismiss is the rightmost, as in UI-18.
- **Never in the way:** the reminder never covers a control, never opens a pop-up by itself, and never stops the member using the page. It appears with the page, not after the member has started working, so the page does not jump under the pointer.
- **Dismiss** removes the reminder at once, with no pop-up, from this page and from every other open tab, and it stays away on every page and every computer. A dismissal that fails says so in a pop-up (UI-18), and the reminder stays.
- **It comes back only for a new reason,** which it names. For example, a course that has changed since it was dismissed returns as "This course has changed. Please take it again", with what changed.
- **Several reminders** show as one compact line each, under one another.

**The home page's Reminders panel** (Doug, 12-22-26, rulings DR6, DR14, DR15 and DR20, `prds/164-dismiss-reminders-plan.md`; behind `HOME_REMINDER_RULES`). Its rows are reminders in a panel, not a bar, and follow the panel's look (UI-6, UI-20's quiet row action).
- **One column, always, and one line for each reminder** (Doug, 12-23-26, #166, drawing `prds/166-reminders-look/drawing-0.4.html`): the coloured word, the name, then the reason beside the name, wrapping when there is no room. Rows are about 42 pixels high, their contents centred. This withdraws his ruling of 12-02-26 that the staff and course rows sit two to a line.
- **Dismiss is a small ×, not a button with the word** (Doug, 12-23-26, #166; an exception to this rule's **Dismiss** button, to UI-6's meaning of red and to UI-20's button size and quiet row action). His reason: the word "Dismiss" repeated down the panel blended with the other text and did not look like a button. The × is 8 pixels in a white square of 20, soft red `#c8605a` with a border of `#ecc9c7`, darker red under the pointer or with the focus. It is a real button: about 40 pixels square answer the press, the tooltip says "Dismiss", the spoken name is "Dismiss: " and the row's name, and the focus ring shows (UI-34). The area that answers never covers the row's own link or the next row's ×.
- **The whole row shades** while the pointer or the focus is in it.
- **"Show 2 more overdue sessions" is one button as wide as the panel,** pale navy, darker under the pointer, with a down arrow in line with the ×s that turns up while the rows are open, when it reads "Show fewer overdue sessions". One hidden row is said in the singular: "Show 1 more client to contact".
- **A session is named by its date alone:** "Session of Oct 23: still marked Scheduled", "Session of Dec 18: no notes yet", with the year when it is not this year or, on an Overdue row, once the session is more than 90 days old (#167).
- **A Calendar row says that the meeting is in the member's own Google Calendar,** its reason "In your Google Calendar for Tue, Jan 12, 10:00 AM, with no session.", and it is worded as a question when only the title matched (#178; behind `CALENDAR_REMINDERS`).
- **Chapter News on the home page** uses the same line and the same × for an item that can be dismissed. **I have read this** keeps its filled button. The bar at the top of a page, and the preview on the publishers' Chapter News page, keep the word **Dismiss**.
- **Every row has its ×,** rightmost. It acts at once, in every open tab and on every computer, for the member who pressed it alone: a colleague's row stays.
- **A dismissal is final.** There is no list of dismissed reminders and no undo. A later reminder on the same subject, such as the next contact rule for the same client, is a new reminder.
- **A staff queue returns only when something new joins it.** If the queue grew after the page was opened, nothing is dismissed: the row shows its new count and a pop-up says why.
- **The next row moves up** as one leaves, and the second click of a double click dismisses nothing more.
- **When the dismissed reminders cannot be read,** every reminder shows and the panel says that some may show again.

Test: `tests/test_home_reminder_rules.py` and `tests/test_home_needs.py`, for the home page's rows; `tests/test_terms_browser.py` for the terms page.

### UI-20 · Buttons: one size, three colours, and nothing else looks like one

Revised 12-12-26 (Doug, from the Training center: "We have things that look like buttons and are the same color as buttons but are not buttons. We have different size buttons, and some with different colors for random reasons… A HUGE mess"). The revision of 12-09-26 had two sizes, a compact one among the content and a full one for page actions; Doug ruled one size, because different sizes make the interface look junky.

Every button on every page has the same size and the same text. Its colour says what kind of action it is, and nothing that is not a button may look like one: only a button has a filled shape. An action looks the same wherever it appears. Every button, of every kind, has a fill colour that stands out from what is behind it; the one exception is Cancel or Close (UI-18), white with a navy border.

Build: one shared button style, its colours from the tokens (UI-6). A guard test fails on a button height, a filled marker or an underlined action defined anywhere else.

**What the member sees.**
- **One size:** every button is 36 pixels high, with 14-pixel text and the same side padding: in the header, the toolbar, a grid row, a panel, the preview pane and a pop-up's foot. Rank shows by colour and place, never by size.
- **Three colours, each with one meaning:**
  - gold, white text: the one main action of a whole page or pop-up, such as **Save** in an Edit pop-up or **Send** in the composer. A page with no single main action, such as the Training center, shows no gold.
  - pale navy, navy text: every other action
  - white with a navy border, navy text: Cancel or Close (UI-18)
- **One action, one look:** an action that appears in two places, such as *Start* in a grid row and in the preview pane, looks the same in both. A preview pane is content, never a page of its own, so it has no gold.
- **Nothing else looks like a button:** a status, a marker or a count, such as *Completed*, *Draft*, *New* or "Sessions 12", is a coloured word in UI-6's meaning colours, with no box and no fill. A filled shape always means "click me".
- **Every action is a button,** including a grid's **Clear** and **Clear selection**, never an underlined link (UI-9). **Other Actions ▾** is a button; **Options ▾** is a text drop-down (UI-38). A link drawn as a button, such as **Home** or **Training report**, takes the same size and colours.
- **Every button's fill is visibly different from its background,** and its text reaches a contrast of 4.5 to 1 with the fill.

Built 12-12-26 (v0.450.0 and v0.451.0, rounds B1b and B2), behind `UI_LOOK`: the `--cbm-button-*` tokens; one size for every button; a gold button in a grid row, a panel, a preview pane or the facts takes the pale navy; no red button (Doug, 12-12-26: every delete asks first, UI-10); markers as coloured words; a clicked chip as a pale navy button, the one that is on with a navy border and bold text; an attachment's × as a **Remove** button. Client Administration shows no gold (Doug, 12-12-26).

**Exception: a row's own action inside a home page panel is quiet** (Doug, 12-13-26: the row buttons were "too big and intrusive" and competed with the row's information). *Open*, *Join*, *Register*, *Cancel* and *Try again* have no fill and no border, in 13-pixel semibold navy text, 28 pixels high, and 40 pixels high in a window narrower than 720 pixels, for a finger. Each is still a real button or link, always shown, never only on hover (UI-8), and takes the focus ring (UI-34). An action the member must take keeps its filled button: *I have read this*, on a news item that waits.

**Exception: two controls of the home page's Reminders and Chapter News have a look and a size of their own** (Doug, 12-23-26, #166): *Dismiss*, a small × in a square of 20 pixels, and *Show N more*, a button as wide as the panel and 42 pixels high. His reason: the word "Dismiss" repeated down the panel blended with the other text and did not look like a button. UI-19 describes both.

**Exception: one filled shape that is not a button** (Doug, 12-23-26, #169, ruling CM5): the band under the title of the report form, with a border of the same colours around the pop-up, that says whether the report goes to Production or to Testing. It shows once the member has chosen, and the send button then names the system: **Send to PRODUCTION** or **Send to the test system**. Before a choice there is no band and the button reads **Send report**. The test copy's own Central services page carries the striped band all the time. No other page or message uses the band (`.cbm-band`, `frontend/shared/tokens.css`).

Test: `tests/test_central_modes_browser.py`; `tests/test_ui_look.py::test_every_button_is_one_size`, `::test_gold_is_only_the_shared_main_action`, `::test_every_filled_marker_is_a_coloured_word`; `tests/test_home_header_options.py::test_a_rows_own_action_is_quiet`.

### UI-21 · A double-click copies the data

A double-click on any piece of data shown on a page, or on its label, copies that data to the clipboard (Doug, 12-09-26). Dates, phone numbers, email addresses and street addresses are copied in a standard format that pastes cleanly into other programs.

Not covered: a form or field in edit mode, where the standard editing behaviour of clicks and double-clicks applies unchanged; and a grid, where a double-click opens a row and a double-click on a column edge resizes the column. A page that needs another exception records it, with its reason, in that page's own rules, never silently.

Build: one shared script, `frontend/shared/copy.js`, wires every page; no page writes its own. It writes plain text and, for an address or formatted text, formatted text as well.

**What the member sees.**
- **A brief "Copied" mark** on the value for about a second, with no pop-up (a success with nothing to decide, UI-18). A copy the browser refuses says so in a pop-up, for example "Your browser did not allow the copy."
- **A double-click on a label copies its value,** never the label's own text: double-clicking *Phone* copies the phone number.
- **A value that is a link copies through its label.** An email address (a compose link, UI-14) or a record name keeps its normal single click; a double-click on its label copies it.
- **What is shown is what is copied:** a list value's display label, never the CRM's internal code, and a value cut short on screen with "…" copies in full.
- **The copied formats:**
  - a date: `12/09/2026`, which spreadsheets and word processors read as a date
  - a date and time: `12/09/2026 2:30 PM`, in the member's local time
  - a phone number: `(216) 555-0123`; an international number keeps its `+` form
  - an email address: the bare address, `name@example.com`, with no display name and no `mailto:`
  - a street address: one line per part, empty parts left out, pasting as a properly laid-out address in a document or an email:
    - `1234 Main St`
    - `Suite 200`
    - `Cleveland, OH 44113`
  - money and numbers: as shown, such as `$1,234.50` or `45%`, which spreadsheets read as numbers
  - a multiple-choice value: the choices separated by commas
  - formatted text: with its formatting, and plain text for programs that take none
- **A double-click on a section or panel title copies the whole section,** one "Label: value" line per field, such as a contact's name, title, phone, email and address ready to paste into an email.
- **Never copied:** a secret, such as a password or an access key. A secret is shown only where the member must copy it, once, with its own Copy button, such as a new API key or a training sign-in's password in a course. It is never copied by a double-click and never shown again (Doug, 12-10-26).
- **The member is told:** resting the pointer on a label shows the tooltip "Double-click to copy", and the training courses for each application say so in one line.

Test: none yet.

### UI-22 · Grids scroll, never page

Every grid is one continuous list that the member scrolls through, with no Next or Previous buttons and no page numbers (Doug, 12-09-26). Most grids hold few rows, so a grid loads its whole list: the first rows show at once and the rest stream in behind them, and from then on sorting, search, filters and copying happen in the browser, instantly, over the whole list. Only a grid whose list is larger than about 2,000 rows instead loads more as the member scrolls, sorting and searching on the server.

Build: the CRM hands over at most 200 rows a request and refuses a larger request (see the root `CLAUDE.md` gotcha on `maxSize`), so a grid fetches in batches of 200 whichever way it fills. The shared grid (UI-5) carries both ways; a page never writes its own.

**What the member sees.**
- **The column headings and the toolbar stay in place while the rows scroll.** The grid fills the rest of the window and scrolls inside it.
- **The first 200 rows appear at once;** the rest of the list arrives within a second or two, with the spinner of UI-1 at the foot of the list until it has.
- **The count in the toolbar** (UI-31), such as "184 mentors", always names the whole list, never only the rows loaded so far.
- **Search, filters, sorting, double-click copying (UI-21) and any select-all cover the whole list.**
- **Coming back from a record returns to the same place in the list,** not to the top.
- **A grid larger than about 2,000 rows** loads more as the member nears the bottom, with the spinner at the foot; each sort or search starts again from the top.

Test: none yet.

### UI-23 · Choosing several rows

A grid that offers an action on several rows at once has a checkbox as its leftmost column; a grid with no such action has none. The usual selection gestures work, a checkbox in the heading selects or clears every row, and an action applies to every selected row only after a warning pop-up says how many rows it will affect (Doug, 12-09-26). A plain click and a double-click never change the selection.

Build: selection is part of the shared grid (UI-5); a page never writes its own.

**What the member sees.**
- **The checkbox column** is narrow, comes first, and is never resized, sorted or copied (UI-21).
- **The usual gestures:**
  - ticking a row's checkbox adds or removes that row, leaving the others as they are
  - Ctrl-click on a row (Cmd-click on a Mac) adds or removes that row
  - Shift-click on a row or a checkbox selects every row between it and the last row chosen
  - the space bar ticks the row that has the keyboard's focus
- **A plain click and a double-click keep doing what they do,** such as opening the preview or the record, and never change the selection.
- **A Ctrl-click on a link inside a row** keeps the browser's own meaning, opening the link in a new tab; a Ctrl-click anywhere else on the row selects.
- **Shift-click selects rows, not text:** the browser's text highlighting is suppressed inside the grid.
- **Selected rows are tinted,** distinct from the alternating shading and the hover (UI-5).
- **The heading checkbox** is empty when nothing is selected, shows a dash when some rows are, and is ticked when all are. A click when it is empty or shows a dash selects every row; a click when it is ticked clears them all. "Every row" is the whole list as filtered (UI-22), not only the rows on screen.
- **The toolbar** says how many rows are selected, beside the count, such as "12 selected", with *Clear selection* (UI-31).
- **A filter or a search unselects the rows it hides,** so an action never touches a row the member cannot see. Sorting and scrolling keep the selection.
- **An action with nothing selected** stays clickable (UI-8) and opens a pop-up: "Select at least one row first."
- **The warning pop-up** (UI-18) names the action and the count, such as "Change the status of 12 engagements to Closed?", and lists the rows' names: the first ten, then "and 2 more". It names, before anything is done, the rows the member may not change: "3 you do not have permission to change will be skipped." Its main button repeats the count, *Close 12 engagements*, with Cancel on the right.
- **A long action shows its progress** in the pop-up, such as "7 of 12 done", with *Stop*, which halts the rows not yet done and reports those already done.
- **The result:** when every row succeeds, the pressed button reads, for example, "12 updated ✓" (UI-18). When any row fails, a pop-up names each failed row and its reason, and the selection keeps only the failed rows, ready for a retry.

Test: none yet.

### UI-24 · Labels recede, values stand out

Wherever a page shows a record's details as labels with their values, the two look plainly different, so a member reading a dense screen finds the values without reading every word; the difference is obvious but never distracting (Doug, 12-09-26, option B of four drawn side by side). This covers read-only details; a form in edit mode keeps its input boxes, which already separate label from value. Questions and their answers keep the stronger treatment of UI-15.

Build: one shared style serves every details view; a page never styles its own labels and values.

**What the member sees.**
- **The label above its value,** in small muted grey text, 13 pixels, the floor of UI-34 (Doug, 12-10-26).
- **The value below it,** in strong dark text, semibold and larger than the label (about 15 pixels). The values are the layer the eye lands on; the labels recede until wanted.
- **Fields packed across the full width** of the panel, several to a row (UI-4), which wins back the height the stacking adds.
- **An empty value reads "Not set"** in pale italics, so a blank never looks like a label. On a View screen, only a field marked *Always shown* appears when empty (UI-25).
- **Related fields grouped under the panel's section labels** (UI-6), so a long record breaks into groups the eye can find.
- **A label never repeats the record's name:** on a mentor's page, *Phone*, not *Mentor phone*.
- **A double-click on a label or a value copies the value** (UI-21).

**Exception: every Overview** (Doug, 12-11-26). A record's Overview (UI-36) shows its facts compactly: each label beside its value, one fact to a row, in several columns of rows on a wide screen, so the whole record reads at a glance. Labels above values remain the rule on Details, in pop-ups and in forms. Doug: "we want to optimize the UI and are willing to violate general ui standards to do it."

Test: none yet.

### UI-25 · Each record has a View screen built for reading

A grid whose rows can be viewed and edited has two separate screens, each built for its job. The View screen is designed for reading and is never the Edit screen made read-only. Fields that belong together are combined, key information is placed and highlighted so it is easy to spot, and nothing is a long list of attributes in an arbitrary order (Doug, 12-09-26).

Every field on a View screen is marked, when the screen is designed, either *Always shown*, so a member sees that it has not been entered, or *Shown when filled*, so the screen is not cluttered with empty fields (Doug, 12-09-26). The person designing the screen decides each field before it is built.

Build: each record type's View screen is designed on purpose, never generated from a list of fields. Its arrangement and every field's marking are written down in that application's own `CLAUDE.md`. A check lists any field of the record's CRM entity that its View screen neither shows nor marks, so a field added in the CRM is noticed rather than silently missing; a field with no marking fails the check. The Workspace Directories' View pop-ups, which took their arrangement from the CRM's own detail layouts, come under this rule too: the designed screen replaces the CRM's layout (Doug, 12-09-26).

**What the member sees on a View screen.**
- **A header that says who or what this is, and how it is doing:** the record's name, its status as a coloured word (UI-6, UI-20), the two or three facts that matter most for that kind of record, and the actions: *Edit* and **Other Actions ▾** (UI-9).
- **Combined fields:**
  - a street address as one block, laid out as on an envelope
  - a person's name parts as one name
  - phone and email together as one block for reaching them, as compose links (UI-14)
  - a date with its meaning, such as "Joined March 2023, 2 years ago"
  - a count against its limit, such as "2 of 3 clients", with a small bar; the mentor profile shows two plain numbers instead (Doug, 12-25-26)
  - a yes-or-no field as words, such as "Training completed ✓", never "true"
- **Groups in the order a reader needs them:** how to reach them; the current state and anything needing attention; the details; the history. The record's own bookkeeping (created, modified, by whom) comes last and muted.
- **Empty fields:** an *Always shown* field with no value reads "Not set" (UI-24), in amber where it matters, such as "Missing: phone number"; a *Shown when filled* field with no value does not appear.
- **Anything needing attention is flagged** with UI-6's colours and words, such as a red "Overdue: 2 sessions".
- **Long text,** such as notes or a description, has its own full-width section, never a narrow field cell.
- **Related records are summed up,** such as "12 sessions, last on 11/30/2026", with a way to open them, never bare ids.
- **Labels and values follow UI-24.**

**What the member sees on an Edit screen.**
- It opens from *Edit* as a pop-up (UI-10, UI-18).
- Its fields are grouped in the same order as the View screen, so a member finds a field where they last saw it.
- Its fields use the shared controls (UI-11 to UI-13).

Built: the Company and Contact records in the Workspace Directories (v0.430.0 to v0.440.1, `directory/views.py`); the mentor profile, 12-13-26, in Mentor Administration's record and Client Administration's mentor pop-up (v0.462.0, v0.463.0, `mentoradmin/views.py`), whose header holds the contact and personal details in three columns with almost no labels and whose groups are drawn denser (Doug's review, 12-13-26). Partner and Funder profiles, events and submissions are owed (`OPEN-ITEMS.md` #114).

Test: `scripts/check_view_fields.py` (every field placed or left out, read from the CRM), `tests/test_mentor_view.py`.

### UI-26 · Course steps are compact and easy to follow

A training course page lays each step out to use the width of the screen, with its labels plainly distinct from its text, and every action on a line of its own (Doug, 12-09-26: "a lot of wasted space"). The course page and the printed runbook pages share one renderer, `courses/render.py`, so this rule covers both. How a course is written stays in `training/CLAUDE.md`; this rule governs how it is shown.

**What the member sees.**
- **Labels in a bold navy column beside their text,** so each field is one line and a label is never mistaken for the text.
- **Two columns on a wide screen:** what to do on the left (Where, Action, anything to paste), what should happen on the right (You should see, If not). On a narrow window they stack.
- **Action as a bulleted list, one action per line,** never two actions on one line.
- **No indent** under the step's title; the body starts at the card's edge.
- **A copy box as wide as its value,** with its Copy button beside it.
- **"What it does" as one muted line across the foot** of the step.
- **I need help as a button in the step's title row** (UI-20).
- **A list of the course's sections down the left on a wide screen,** each ticked when its steps are done; a click goes to that section.
- **"Before you start" folds to one line** once its steps are ticked, so a returning trainee lands on the work.

Test: none yet.

### UI-27 · Screen text is clear, plain and direct

Every piece of text on a screen is written for the member in a clear, concise, executive tone: labels, buttons, messages, help text, guides and training courses alike. It uses plain words in complete, natural sentences; never jargon, never filler, never choppy fragments (Doug, 12-09-26: "Keep it simple, and easy to understand"). It applies the Writing Register standard to members.

Two recorded exceptions (Doug, 12-10-26): System Settings shows each setting's key under its label, because runbooks name settings by key; and the public pages say Sponsor where the staff tools say Funder, the word the chapters' websites use.

Build: a guard test holds the banned words and phrases below and fails on any served page or script that uses them. Text written by administrators or trainers for themselves, such as a course's setup checks, never sits on the trainee's page: it goes in a folded *For the trainer* section or in the trainer's own guide. The existing courses are rewritten to this rule one at a time, starting with the hardest.

**How text is written.**
- **What matters comes first,** in the member's terms: what happened, what to do, or what this is for.
- **Complete sentences of ordinary length,** one idea each. No telegraphic fragments ("Saved. Next. Done."), and no long sentence strung together with commas and semicolons.
- **"You" and the active voice:** "Choose a mentor", not "A mentor must be selected".
- **Things named exactly as the screen shows them,** a button or a tab in bold: **Save**, the **Sessions** tab.
- **No internal words:** no CRM entity names such as `CSponsorProfile`, no setting or switch names, no codes, no "true". The member's words instead (Funder, Company, Client), one name per thing everywhere.
- **Buttons say what they do,** as verbs: *Send invitation*, never *Submit* or *OK* (UI-18).
- **A list puts one item per line** (UI-16), never a long sentence of names.
- **No "AI speak":**
  - no cheerleading or apology: "Great!", "You're all set!", "Oops", "We're sorry, but"
  - no filler: "simply", "just", "please note that", "it looks like", "in order to"
  - no marketing words: "seamless", "leverage", "robust", "empower", "streamline", "unlock", "delve", "ensure"
  - no exclamation marks, no emoji, no asides set off with dashes

**An example**, from the analytics course's *Before you start*.
- Before: "Keep this course page in a normal window, and do every exercise in a private window. A browser holds one sign-in per site in its normal windows and another in its private windows. The training system is the same site as this course, so signing in to an exercise in the window that holds the course would sign the course out of your name."
- After: "Keep this course open in a normal window, and do the exercises in a private window. Your browser keeps one sign-in for normal windows and another for private ones, so signing in to an exercise here would sign you out of the course."

Test: the banned-words guard test above, once written.

### UI-28 · Editing a record

A record is edited in a pop-up (UI-25) whose title and buttons stay fixed while its fields scroll (UI-18), with its groups in the View screen's order (UI-25) and the shared controls for dates, rich text and addresses (UI-11 to UI-13). Nothing a member types is ever lost, and nothing reaches a record without the member pressing **Save** (Doug, 12-10-26).

Build: the form's checks, tidying and drafts are shared by every Edit pop-up; a page never writes its own. Drafts are kept in the application's own database, one per member per record, never in the CRM, and are deleted when the member saves or discards them, or after 30 days.

**What the member sees.**
- **Labels above their fields,** as on the View screen (UI-24). A hint inside an empty box never stands in for a label.
- **"Required" after the label** of a required field, in small text; an unmarked field is optional.
- **Fields sized to what they hold** and packed across the width (UI-4): a ZIP code box is short, a description box wide.
- **A long list of choices** (more than about ten) has a box to type into that narrows the list.
- **Checking happens when the member leaves a field,** never on every keystroke, and again on **Save**. A problem shows directly under its field, in red and in words, such as "Enter a 5-digit ZIP code." On Save, the pop-up's foot says how many fields need attention (UI-18), and the first is scrolled into view with the cursor in it. This is the one message that sits on the form itself, because the form is already a pop-up and the message is beside the field the member is looking at.
- **An optional field never blocks a save;** a value the CRM no longer accepts is dropped with a note, never stopping the save.
- **Values are tidied when the member leaves the field:** a phone number formatted as `(216) 555-0123`, spaces trimmed, an email address in lower case.
- **Help for a field,** where needed, is one short line under it in small text, written to UI-27.
- **Enter saves** from a one-line field (UI-18); in a multi-line box Enter starts a new line.
- **Only the changed fields are saved,** so two people editing different fields of one record never overwrite each other.
- **After Save, the pop-up closes** and the View screen shows the new values, each changed field briefly highlighted.
- **Closing the pop-up with changes** asks "Discard your changes?" in its foot (UI-18).
- **Drafts.** While the member types, the form keeps a draft every 30 seconds, and again when the tab or window closes or the member leaves the page; a crash or a lost connection can cost at most the last 30 seconds. The browser's own "Leave site?" warning is never used (UI-10).
- **Coming back to a draft:**
  - opening Edit on the record shows, in the pop-up's foot, "You have unsaved changes from 12/09 7:30 PM", with **Restore** and **Discard**
  - the record's View screen shows a line under its header, "Unsaved changes from 12/09 7:30 PM", with **Review and save**, which opens Edit with the draft restored
  - a reminder (UI-19) on the home page and in the application, "You have unsaved changes on 2 records", lists each record with a button that opens its Edit pop-up with the draft restored; on any computer the member signs in to
  - discarding drafts, from the reminder's **Dismiss** or the foot's **Discard**, asks first in a pop-up, because it throws away typing; this is the one reminder whose Dismiss asks
  - when the record was changed by someone else after the draft began, the foot says so, and that the draft replaces only the fields the member edited

Test: none yet.

### UI-29 · Pages never go blank

A grid, panel or page that has nothing to show, finds nothing, or fails to load says so in plain words and offers the way forward. It never shows a blank area, raw error text, or a spinner that never ends (Doug, 12-10-26).

**What the member sees.**
- **An empty list** says what would be there, with the first action when the member may take it: "No partners yet." with **Add a partner**; "No clients are assigned to you yet. They appear here when staff assign one."
- **A search or filter that finds nothing** names what was searched and which filters are on, never their values (UI-31), and offers the way back: "No mentors match "Smith" with the filter Industry." with **Clear search** and **Clear filters**.
- **One panel that fails** says "This panel could not load." with **Try again**, and the rest of the page keeps working.
- **A whole page that fails** shows, in place of the page, what happened, **Try again**, **Home**, and a reference to copy for support (UI-18); never technical detail.
- **A page the member may not open** names the team it is for and who can grant it: "Mentor Administration is for the Mentor Administration Team. Ask a staff administrator if you need it."
- **A record that is gone, or one the member may not see,** gets the same words either way: "This record does not exist or you do not have access to it.", with a button back to the list.
- **The CRM not answering:** "The CRM is not answering right now. Nothing was saved. Try again in a few minutes."
- **Nothing waits forever:** a load still running after about 20 seconds becomes the failure message, with **Try again**.

Test: none yet.

### UI-30 · One header, one menu, and one way to move around

Every staff and mentor page has the same header, with the same parts in the same places, drawn by one shared script. Pages and records open in the same tab, except in places designated for working on several records at once (Doug, 12-10-26).

Build: the header, its menu, the Help pop-up and the designated-tab list are shared; a page never draws its own. The designated places are listed here, under this rule, as they are named.

**The header.**
- **Left:** the chapter's name and the application's name. No subtitle or purpose sentence under the name (as UI-7 rules for panels).
- **Right:** **Home**, then the member's avatar and name, which open the menu. The avatar is the member's photo, or their initials in a circle when there is none.
- **A fixed space separates the avatar from the name** at every window width and text size; a name too long for the room ends in "…" and never runs under the avatar (Doug, 12-13-26: the two touched).
- **It stays at the top** while the page scrolls.

**The home page's header** (Doug, 12-13-26). The home page has no application name and no **Home**; between the chapter's name and the member's menu it lists the member's applications.
- **One row, never two.** The applications that fit show as links; the rest go under **More ▾**, from the right, and come back as the window widens.
- **Drop-downs are text with a small arrow,** never a filled button. A group of applications is one drop-down only when the member has two or more of its applications; with one, that application stays a plain link. A drop-down lists its applications by title.
  - **Marketing ▾**: Ambassador Review, Analytics, Chapter News, Event Administration, Marketing Management and Submission Admin. It stands where the first of them stood.
  - **System Admin ▾**: Central services, Server Administration, System Settings and User Administration. On a system with two central systems, **Central services (Production)** and **Central services (Testing)** take the place of the one entry, each opening in its own tab (Doug, 12-23-26, #169, ruling CM7). It comes after every other application. My reports is not part of it.
  - Marketing and System Admin move under **More ▾** whole, each under its name.
- **Locked at the end of the row, after More ▾, and never under it:** **Resources**, where the chapter has it (a plain link; every member looks things up there, and those with the most applications would otherwise find it under More ▾; Doug, 12-24-26, #158), then **Public pages ▾** (the chapter's public forms and its workshops and webinars page, each opening in a new tab), then **Directories ▾**, always last.
- **No Applications button at any width.** In a window narrower than 720 pixels, one drop-down, **Applications ▾**, takes the place of the row and holds everything in it: each application, and each group under its name, Resources, Public pages and Directories included.
- **One way to the Ambassador activity page:** **Log an activity**, in the member's menu. It is never a link in the row, in Marketing or in Applications, and it does not count toward Marketing's two.
- Why: the row had grown past one line, a button named Applications sat beside the applications themselves, and two controls opened the same page.

**The menu, in this order.**
- At the top, who is signed in: full name and email address, with a "Training sign-in" tag when it is one. This is information, not an item.
- The application's own items, if it has any. On the home page that is **Log an activity**, for a member who has the Ambassador activity page (Doug, 12-13-26).
- A line, then **Help**.
- A line, then **My Profile**, **My Settings** and **Sign Out**. Sign Out signs the member out of every application at once.
- **My Profile** is there for every signed-in member, on every page, and it is the one way to the member's own profile page: the page is never a link in the home page's row of applications, in one of its drop-downs or under **More ▾** or **Applications ▾** (Doug, 12-13-26; `prds/my-profile-plan.md`, ruling MP7). From the home page it opens in its own tab, as an application does; inside an application it opens in the same tab.

**Help** opens as a large pop-up over the current page (UI-18), so asking a question never loses the member's place. It holds:
- a chat with the one help agent, which knows the documentation and the page the member came from, reads but never changes anything, and works within the monthly budget
- links to the **Documentation Center** and the **Training Center**, which open in their own tab
- **Report a defect** and **Request an enhancement**, each a short form that sends the page, the version, the time and the member along with what the member writes; where they are sent is settled when Help is built
- **What's new**: a plain-language list of recent changes members will notice, written to UI-27
- **Release notes**, below What's new, which stays as it is (Doug, 12-18-26, rulings RN1 to RN7, `prds/132-release-notes-plan.md`): each published week, newest first, named by its dates in the member's date format (UI-32), such as "Week of Dec 7 to Dec 13, 2026", with an **Executive note** button for every member and a **Technical note** button for the System Management Team and CRM administrators. A note opens in place of Help as a large pop-up, drawn from its text with its revision line at the top and without its change log, with **Back to Help** and **Close**. Where the chapter is not connected to the network's central services, or its central system does not offer the notes yet, the section says so in one sentence; a failed read says "Release notes could not load." with **Try again**. Switched off, the section is not there (UI-8).
- **About**: a detailed screen for troubleshooting, showing who is signed in (name, email, teams, training sign-in or not), the software's version and release, the system it is connected to, and the browser, all copyable for support

**My Settings** holds every setting a member has: text size (UI-2), date format, password, notifications and all other personal settings. A member's own details are not among them: name, phone, photo and the rest of what a member says about themselves have one place to edit, **My Profile**, and My Settings carries a link to it (Doug, 12-13-26; `prds/my-profile-plan.md`, ruling MP4, replacing ruling MS2 of the My Settings plan).

**My Profile** is one page for every signed-in member (Doug, 12-13-26; rulings MP1 to MP7). Every member sees the sections about the person; a mentor also sees the mentoring sections and the preview of their website page; a sign-in with no member record sees the details kept on its Contact. A field that fellow members can see says so in one line under the field (UI-28), never under a panel's title (UI-7). A chosen date format changes how dates are shown on screen; the copied format of UI-21 stays fixed.

**Moving around** (Doug, 12-10-26).
- **The home page opens each application in its own tab,** so the home page is always there. Clicking an application again switches to its tab rather than opening a second one.
- **Inside an application, every page opens in the same tab** and carries **← Back to …** at its top left, naming where it returns: "← Back to Clients", "← Back to Workspace Directories". Back returns to the exact place: the same list, scroll position, filters, search and selected row (UI-22, UI-31). The browser's own Back does the same.
- **A client, partner or funder engagement record opens in its own tab,** reused when the same record is opened again, and carries only **Close**, which closes the tab and leaves the member on the page they came from. A record tab opened directly, from a bookmark or an email link, cannot be closed by the page; there Close goes to the record's list.
- **Every pop-up window over a page** keeps its **Cancel** or **Close** (UI-18), which returns to the page underneath as it was.
- **Home** closes the application's tab and makes the home tab active (Doug, 12-10-26). An application tab opened some other way, such as from a bookmark, cannot be closed by the page: there Home shows the home tab if one is open, else opens the home page in that tab.
- **Unsaved typing is never lost on Back or Close:** it is kept as a draft or asked about first (UI-28).
- **The browser tab's title names the record, then the application,** such as "Riverside Bakery · Client Management".

Test: `tests/test_release_notes_help.py` for Release notes in Help; `tests/test_home_header_options.py` (the groups and the two-or-more rule, no Applications button, the narrow drop-down, Log an activity, the avatar's gap, Public pages); `tests/test_ui_header.py` for the menu's order; `tests/test_my_profile.py` for My Profile's place in both menus and its absence from the row.

### UI-31 · Search and filters

Every grid has one toolbar, one way to filter, and one memory, and makes plain how much of the list is hidden. Rewritten 12-14-26 from Doug's rulings GS1 to GS9 (`prds/grid-standard-plan.md`), made after a review of all 99 grids in the product. It replaces the rule of 12-12-26, "filters are drop-down lists, one per filter, marked in place": Doug reversed that on purpose, because a toolbar cannot hold a grid's filters (Leads has twelve). A grid remembers each member's filters, sort and column widths between visits, on any computer, and starts every visit with an empty search (Doug, 12-10-26).

Build: **a page declares its filters; it never writes its own.** It declares its Other Actions ▾ menu the same way, and never builds the drop-down itself. The toolbar, the filter panel, the label, the count, the search, Clear, the drop-down and the nothing-found message are one shared piece, `frontend/shared/gridbar.js` with `gridbar.css`, asked for through the shared grid (UI-5): `CBMGrid.enhance(table, {key, toolbar})`. One declaration per filter gives its key, its label, its kind, where its choices come from (fixed, from the rows, from the server), its starting value, and how it is applied: in the browser by a test of each row, or on the server as query parameters. A filter's kind says what the filter is, never how it is drawn: several values, one value, steps or typed. The memory is kept in the application's own database, one entry per member per grid; for a grid on the toolbar it does not wait for a switch. The declaration's format and the recipe for converting a grid are in `prds/grid-standard-plan.md`.

A grid, here and in UI-5 and UI-22, is a table of records that can be sorted. A short list is not a grid and keeps its simple search (Doug, 12-10-26). The Training center is a grid (Doug, 12-12-26, confirming ruling TCG2 of `prds/training-center-grid-plan.md`).

A page opened with filter values in its address, as each application's Training button opens the Training center filtered to that application, starts that visit with those values in place of the remembered filters; a filter the address does not name is at its start; the remembered sort and column widths still apply, and the remembered filters return on the next visit without them (Doug, 12-12-26).

**What the member sees.**
- **One toolbar above every grid, in one order,** left to right: **Filter**, **Clear**, the label and the count, the search box with its own **Clear**, the page's own actions, and one drop-down at the right end. Nothing sits below a grid (UI-5).
- **One drop-down at the right end, never two** (Doug, 12-14-26, ruling GS10: a second drop-down on every toolbar for two rarely used items is clutter). Where the grid has an **Other Actions ▾** menu (UI-9), the grid's own choices are inside it, as a group at the bottom under a ruled line: the record's actions first, then the line, then the grid's choices, ending with **Clear sort** and **Reset columns**. Where the page's actions are plain buttons with no menu, **Options ▾** stands at the right end and holds only those choices. The group has no visible heading; a screen reader hears it named "Grid".
- **Filter opens one panel** that holds every filter of that grid. The panel is part of the page, directly under the toolbar and as wide as it, so the grid stays in view beneath it and changes as the member chooses. It is not a pop-up: a pop-up would cover the grid it filters.
- **There is exactly one way to filter a grid.** No drop-down lists in the toolbar, no chips, and no strip of small clickable counts above a grid (Doug, 12-14-26: "Counts do not matter for this operation.").
- **The grid follows each choice at once.** There is no Apply button. The panel says how many rows are shown as the choices change. A grid the server filters waits a quarter of a second for further choices, then asks once.
- **A panel has one of two forms, and never a mixture** (Doug, 12-15-26, rulings FC1 to FC5, `prds/137-filter-consistency-plan.md`, replacing ruling GS6's five kinds of control after four panels looked "random"). The shared toolbar chooses the form by counting; a page never does.
  - **The open form,** where the filters together offer 30 choices or fewer and no one filter offers more than 15: every choice is on the panel. Each filter is a column, its choices running down: tick boxes for a filter that chooses from a list, round buttons with "Any" first for a filter that takes one value. More than 8 choices run down two columns.
  - **The closed form,** for every other grid: each filter is one box of one size, which says what is chosen in words, "Any" when nothing is. Pressing the box opens the same tick boxes or round buttons under it. A list of more than 12 choices has a small box that narrows it as the member types.
  - **A typed box** only for a value no list could hold, such as a ZIP code or a city, in either form. Never two typed dates, never a typed number.
- **"Any" is the one name for no filter,** on every grid.
- **"Not set" finds the records with no value.** It is the last choice of a filter while some record's value is blank.
- **A filter that chooses from a list takes several values** (Doug, 12-15-26, rulings FM1 to FM5, `prds/139-filter-multi-select-plan.md`: "multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values"). Ticked choices mean "any of these", also where the choices are views or groups, such as *Open* beside *Fixed*, or *Mine* beside *Nobody yet*.
- **A filter takes one value only for one of three reasons,** and its declaration names the reason: a Yes or No question, in those words or others; a date or number step; a filter with one choice only. A filter over a field's values takes several however few the values are.
- **A filter with nothing to choose is not offered,** and returns when it has a choice. A filter that still holds a remembered choice stays, so it can be turned off. This is a recorded exception to UI-8.
- **Each filter has a visible label in plain words.** A filter that is on is marked inside the panel, with a navy bar and a bold label.
- **No box ticked means no filter.** A tick-box filter with nothing ticked, or with every box ticked, hides nothing; it never asks the member to tick one first. **Exception: three filters whose choices are views that do not cover every row** (Doug, 12-16-26, ruling FM5, `prds/139-filter-multi-select-plan.md`): My Email's **Show**, Logins and their Contacts' **Show**, and **Following** on Across the network. On those three, every box ticked still filters: the member sees only the rows that fit a ticked choice, and the grid says "Filtered by". An inbox of 100 conversations with **Unread** and **Awaiting your reply** both ticked shows the 13 that are unread or awaiting a reply, not all 100.
- **The panel's own buttons** are at its foot: **Clear**, **Show everything** where the grid opens narrowed, and **Close**, the rightmost (UI-18). Escape closes the panel and returns the keyboard to **Filter** (UI-34). In a narrow window the filters stack in one column (UI-35).
- **Clear returns the grid to its starting view in one click:** its starting filters, and an empty search. It is always present beside **Filter** (UI-8) and never needs the panel open.
- **Clear never shows a message** (Doug, 12-14-26, ruling GS11: a pop-up saying the grid was already there "is not helpful and costs extra clicks"). Pressed when the grid is already at its starting view, it leaves the grid there and says nothing. The same holds for the search's own **Clear**, the panel's **Clear** and **Show everything**, and **Clear sort** and **Reset columns**: each acts silently when there is nothing to change, because its result is on the grid to see.
- **The label names what is filtered and never the values:** "Filtered by: Status, Audience". With more than three names it gives the first three, then "and 2 more": "Filtered by: Status, Audience, Date and 2 more". The count follows it: "Filtered by: Status, Audience · 12 of 184 items". With nothing hidden there is no "Filtered by", only the count: "184 items". The noun follows the grid. A search alone is said in the count: "12 of 184 items, filtered".
- **Filter is marked while any filter is on,** with a navy border and bold text, the mark a panel's Options ▾ takes (UI-38).
- **A grid may open already narrowed,** as Client Administration's engagements open on three statuses. Then **Clear** returns to that starting view; the label shows whenever rows are hidden, the starting view included; and the panel has one more button, **Show everything**, which removes every filter, the starting ones included.
- **One search box per grid,** searching every column the grid shows.
- **Results narrow as the member types,** after a pause of a fraction of a second.
- **Forgiving matching:** any part of a word, capitals or not, accents ignored. Several words must all match, in any columns: "retail lakewood" finds retail clients in Lakewood.
- **The matched text is highlighted** in the rows.
- **The search box has its own Clear button.**
- **Coming back to a grid** brings back the member's filters, sort and column widths, shown by the label and the count, with the search box empty.
- **Nothing found** follows UI-29, in the grid's place: what was searched and which filters are on, with **Clear search** and **Clear filters**; where the starting view itself hides every row, **Show everything**.
- **A grid with no filter** has the same toolbar without **Filter** and **Clear**: the count, the search where the list is long, and the drop-down at the right end.
- **A control that changes what the grid is,** such as a switch between two queues or a choice of which course's people to list, is not a filter and stays where it is. A choice about the grid itself that is not a filter, such as *Include archived*, is in the drop-down at the right end (UI-9, UI-38).
- **A filter kept in a home page panel's Options ▾ (UI-38) is marked there:** its item shows a tick while it is on, Options ▾ takes the navy border and bold text while any is off, and the panel says in words what is hidden, such as "Filtered: internal events are hidden." (Doug, 12-13-26, Chapter Events). A home page panel is not a grid and has no filter panel.

Built 12-14-26: the shared piece, and the grids below converted to it, each in one version, shown whatever the `UI_GRIDS` and `UI_LOOK` switches say. Where the page has an Other Actions ▾ menu the grid's group is in it (Chapter News, User Administration's accounts); the others have Options ▾. Leads, the Workspace Directories, User Administration's accounts, the email templates and Settings history no longer page: each loads further rows as the member scrolls (UI-22), and its count comes from the server.
- **The pilot (v0.471.0):** Chapter News (the publishers' list), Leads in Marketing Management, and Client Administration's engagements.
- **Client Administration:** Available Mentors, which opens on Active.
- **Submission Admin:** the queue, which opens on every response status but Closed, and Other correspondence. The queue's strip of counts is removed.
- **System Settings:** the Settings tab, now one table under one toolbar with an *All areas* sub-tab; Show all settings; the environment difference; recent runs; Settings history. The Integrations tab's tables are short forms in rows and are left as they are.
- **The Workspace Directories:** Companies, Contacts, Mentors and Partners, their filters declared from the CRM's fields; the record pages' tables and a company's contacts.
- **User Administration:** the accounts, with Status and Type as two filters; Logins and their Contacts; the Permissions tables; Account health.
- **The email templates grid** and **My Email's inbox**.
- **The shared History panel,** on every page that shows it, and **the activity page,** which opens on the last 7 days.
- **Mentor Administration:** the roster, Update Mentor Status results, Login faults, Documents and the Ambassador tab.
- **Marketing Management (v0.473.0):** Review, Campaigns, Calls and Done today, the list of lists, a list's members page, Edit list's members, Imports with its templates and history, and a campaign's Links, Responses, Touches and Recipients. The three older Lists screens, shown only where the newer list screens are switched off, are left as they are.
- **Client, Partner and Funder Management (v0.474.0):** the record list, with Status and Mail (offered only while a record has unread mail), and every grid on a record; Documents' Include archived and Who attended's Show names are items of Options ▾. **The Feedback tab,** on every host.
- **Event Administration (v0.474.0):** the events list, whose one filter, Show, opens on *Shown or scheduled* and turns to *Needs review* for the visit while an event waits, without saving it; Registrants, with Status; the conversion report, whose typed dates became one Period filter; an event's Campaigns.
- **Training (v0.474.0):** the Training center (Show all my training removed: Clear does it); the Training report, its strip of counts now one Status filter, which the download follows; My training record.
- **Analytics (v0.474.0):** the metric library and the pages list (Deleted built-ins is a pop-up from the toolbar); Suggestions; the drill-down pop-up and a dashboard's rows table, each only where `gridbar.js` is loaded. A rows table in a panel that has its own Other actions ▾ is hosted by that menu (the count beside the panel's title, Clear sort and Reset columns under a ruled line, no toolbar row); a rows table with no panel menu has the toolbar. The drill-down loads further rows as the member scrolls.
- **A dashboard's ranked list and two-field table** (v0.476.0), on every page that shows a dashboard and loads `gridbar.js`: converted as the rows table was, hosted by the panel's Other actions ▾ where it has one, else under the toolbar with the count and Options ▾; no filter, and nothing below the table.
- **The home page's dashboard tables are plain lists** (ruling GS12, UI-5; v0.476.0): the rows table, the ranked list and the two-field table in Chapter Analytics and My Analytics are not grids, so they have no toolbar, no sort, no resizing and nothing below them. The home page is the one page that shows a dashboard without loading `gridbar.js`.
- **Central services and reporting (v0.474.0):** Reports with six filters; Chapters, People and History; My reports and Across the network; and, behind `CENTRAL_COURSES` (#145), the central system's Courses grid.
- **Server Administration and the Ambassador pages (v0.474.0):** the list of servers, a server's actions, My activity and the review list, with no filter.
- **My clients on the home page (v0.474.0)** draws no toolbar row: its panel's Options ▾ holds the grid's choices (UI-38).

Built 12-15-26 (#137, `prds/137-filter-consistency-plan.md`): the two forms of a panel, "Any" as the one name, "Not set", and a filter with nothing to choose left out, in the shared piece for every grid on the toolbar. Released behind a switch in v0.484.0 and passed by Doug on the Association's system on 12-15-26; the switch is removed in v0.485.0, so every system has them with no setting, and no page script declares how a filter looks.

Built 12-15-26 and 12-16-26 (#139, `prds/139-filter-multi-select-plan.md`, tasks 1 to 6, v0.486.0 to v0.495.0): every filter that chose one value from a list takes several, on every grid on the toolbar, the activity page's Person and Leads' and Review's In a campaign included. A page's own test receives the list of ticked values and passes a row that fits any of them. Several values reach a server as a repeated parameter, built by the shared toolbar (`CBMGridBar.query`), never joined by commas. A filter left at one value names its reason in its declaration, `why: "yes-no"`, `"steps"` or `"one-choice"`; the three filters of ruling FM5 carry `views: true`. Released behind the setting `FILTER_SEVERAL`, which is on at the Association's system and at Cleveland's production; the task that removes the setting gives every system the several-value filters with none.

**Not converted, by decision:** the System Settings Integrations tables. Marketing Management's three older Lists screens were converted in v0.500.0 (Doug, 12-17-26). A table not converted keeps the shared grid's status line below it. `prds/grid-standard-plan.md` § 6 is the list.

Test: `tests/test_grid_toolbar.py` (the shared piece under node, every converted page in its `CONVERTED` list, and the guard that fails when a converted page writes a filter control or a footer button of its own; for the two forms: the count at its edges, 30 and 31 in all and 15 and 16 in one filter, tick boxes and round buttons, the two columns above 8, the box's words, the narrowing box above 12, "Not set" offered only while a record is blank, last, counted and remembered, a remembered filter loading unchanged, and `test_no_page_script_declares_how_a_filter_looks`, the guard that fails when a page script declares `wide`, `any`, `many` or `kind: "long"`); `tests/test_grid_directories.py` and `tests/test_ui_directory_search.py` (the Directories, User Administration, the email templates and My Email); `tests/test_grid_history_group.py` (the History panel, the activity page, Mentor Administration and Available Mentors); `tests/test_grid_marketing.py`; `tests/test_grid_sessions.py`, `tests/test_grid_events.py`, `tests/test_grid_training.py`, `tests/test_grid_analytics.py`, `tests/test_grid_central.py` and `tests/test_grid_nofilter.py` (the grids of v0.474.0, My clients among them); `tests/test_grid_analytics.py` also holds the three kinds of dashboard table, and the test that on the home page each is a plain list with nothing below it (ruling GS12). For several values (#139): `tests/test_filter_several_browser.py`, `tests/test_filter_several_small.py` and `tests/test_filter_several_activity.py` (a page's own test met by any ticked value, the repeated parameter, the reasons named in `why`), and `tests/test_filter_several_views.py` (the three filters of ruling FM5, and the failure on a fourth).

### UI-32 · Dates, times and numbers on screen

Dates, times and numbers look the same on every screen, in forms that cannot be misread. A member chooses their date format in My Settings (UI-30); until they do, dates read `Dec 9, 2026` (Doug, 12-10-26). How these values are copied is UI-21's, and does not change with the member's choice.

Build: one shared set of formatting functions serves every page; a page never formats a date, time or number by hand.

**What the member sees.**
- **Dates in the member's chosen format:** `Dec 9, 2026` (the default), `12/09/2026` or `2026-12-09`.
- **The day of the week first where it matters,** on sessions, events and deadlines: `Wed, Dec 9, 2026`.
- **Times on a 12-hour clock, in the member's local time:** `2:30 PM`. A time zone is shown only on events and on anything sent to people outside the chapter: `2:30 PM ET`.
- **"Today", "Yesterday" and "Tomorrow"** in place of the date in lists of sessions, tasks and email.
- **"2 days ago"** only for activity under a week old, in activity lists and inboxes; resting the pointer on it shows the exact date and time. Everywhere else the date is shown in full.
- **Durations that read naturally:** `1 hr 30 min`, `45 min`.
- **Numbers with thousands separators:** `1,234`. Money with its symbol, and cents only where cents matter: `$1,234.50` on a contribution, `$12,000` on a grant total. Percentages as whole numbers: `45%`.
- **Counts with their noun, singular or plural as needed:** `1 client`, `3 clients`, never `3 client(s)`.
- **Phone numbers as `(216) 555-0123`.**
- **Numbers right-aligned in grid columns,** so their digits line up.

Test: none yet.

### UI-33 · A sign-in that ends never costs work

While a member is using a page, the application quietly renews their sign-in, so it never ends in the middle of work; after 8 hours with no use it is allowed to end (Doug, 12-10-26). When a sign-in has ended, the member signs in again over the page they are on, and nothing they did is lost.

Build: the renewal and the sign-in pop-up are shared by every page; a page never sends a member away to sign in. How long a CRM sign-in lasts on each system is read before this is built, and the 8-hour limit is set to match.

**What the member sees.**
- **A sign-in that stays alive** for as long as they keep working.
- **When the sign-in has ended,** the next action that needs the server opens a pop-up over the page: "Your sign-in has ended. Sign in again to continue.", with the usual sign-in box.
- **After signing in again,** the action they tried goes through, the page stays as it was, and anything typed is still there (UI-28).
- **If a different person signs in** in that pop-up, the page reloads for them: a page always acts as the person it was opened for.
- **Sign Out** (UI-30) still ends the sign-in everywhere at once, with no pop-up.

Test: none yet.

### UI-34 · Every page works by keyboard and for every reader

Every page can be used without a mouse and by a member using a screen reader. The yardstick is WCAG 2.2 level AA, the international accessibility guidelines (Doug, 12-10-26). An automated accessibility check (`axe`) is run over every page on request, when several user interface changes have built up, never on every build; its findings are fixed or recorded (Doug, 12-10-26). An automated check finds only part of the real problems, so the rules below are also checked by review.

Text size (UI-2), contrast (UI-6) and button sizes (UI-20) are covered by their own rules.

**What the member sees.**
- **A visible focus ring,** a navy outline, on whatever the keyboard is on. It is never removed.
- **Tab moves through the page in the order it reads,** and every action can be reached and used without a mouse.
- **Pop-ups (UI-18):** the keyboard moves into a pop-up when it opens, to its first field or main button; it cannot wander behind the pop-up while it is open; on close it returns to the button that opened it.
- **Menus,** such as **Other Actions ▾** and the member's menu: Enter or Space opens one, the arrow keys move through it, Escape closes it.
- **Grids:** the arrow keys move between rows, Enter opens a row as a double-click does, and Space ticks it (UI-23).
- **Screen readers:** every control has a spoken name, every picture says what it shows, a pop-up or a message is announced when it appears, and nothing relies on colour alone (UI-6).
- **No text smaller than 13 pixels** at the Standard text size, and no text drawn inside pictures.
- **Movement is brief and purposeful,** and a member whose computer is set to reduce motion gets none.
- **F1 opens Help** (UI-30) from any page.

Test: the `axe` check, run on request; review for the rest.

### UI-35 · Narrow windows and phones

The staff and mentor applications are designed for a computer. The few tasks a mentor does away from a desk are done well on a phone, in a mobile-optimized application built for phones; every other page stays usable on a narrow screen without being designed for one (Doug, 12-10-26). The public forms already work fully on phones and stay that way.

**The phone tasks,** which the mobile-optimized application covers:
- today's sessions and reminders
- a client's contact details, with tap-to-call and tap-to-email
- recording a session's notes just after a meeting
- reading and answering email
- the help agent (UI-30)

The mobile application follows these standards wherever they apply; where a phone needs something different, its own rules are added here as they are settled.

**What the member sees in a narrow window.**
- **Below about 700 pixels wide, side-by-side columns stack,** as course steps already do (UI-26).
- **Pop-ups fill the screen.**
- **A grid scrolls sideways,** with its first column and its buttons column pinned, and no column is ever hidden (UI-37; Doug, 12-12-26, withdrawing the **Columns** choice of 12-10-26).
- **On a phone, a phone number is tap-to-call,** and a long press copies a value, in place of the desktop's double-click (UI-21).

Test: none yet.

### UI-36 · Tabs on a record page

A record page's tabs come in one standard order, show what they hold, and open on **Overview** (Doug, 12-10-26; Overview ruled 12-11-26).

**What the member sees.**
- **The standard order:** **Overview** first; then **Details** where the record has a separate page for editing its sections; then the record's own work tabs, most used first (for an engagement, Sessions and Evaluations); then **Contacts**, **Documents**, **Communications** and **Analytics**; **History** last.
- **Overview is the record's View screen (UI-25).** It shows as much about the record as it can without a click. A record whose editing happens in a pop-up or an editor has no Details tab. A submission's Details tab holds its raw data, kept for support.
- **A record opens on Overview.** A link that names a tab, such as an email reminder about a session, opens on that tab instead.
- Doug's ruling, 12-11-26, option A, overturning audit question 8 for every record page: the engagement records (Client, Partner and Funder Management) first, then Contacts, Companies, events and submissions. Every Overview shows its facts compactly, each label beside its value (an exception to UI-24, ruled 12-11-26).
- **A tab shows its count** where a count means something, such as "Sessions 12"; a count needing attention is a coloured word (UI-6, UI-20), such as a red "2 overdue".
- **The tab bar stays visible** under the header while the tab's content scrolls.
- **Tabs that do not fit go under More ▾** (Doug, 12-11-26): every tab that fits on one line of the window stays in the bar; only the tabs that would wrap go under **More ▾**, fitted again when the window changes size. A tab opened from the list names itself on the button, such as "More: History ▾".
- **A tab the member may not open is still shown** (UI-8); clicking it explains why, in a pop-up. A tab left out by design, such as History in Client Management, stays left out.
- **The open tab is part of the page's address,** so reloading, Back or a link lands on that tab.

Test: none yet.

### UI-37 · Grids fit the window

A grid stays readable at any window width and any text size (Doug, 12-12-26, after the Training center's About column squeezed to one word a line beside its preview pane). Rows stay short, every column keeps a usable width, and when the columns do not fit, the grid scrolls sideways; nothing is hidden. Each kind of screen keeps its own column widths, because a layout scaled from a desktop to a laptop looks wrong.

Build: all of it is part of the shared grid (UI-5); a page never writes its own. The details Claude proposed on 12-12-26 were approved by Doug the same day.

**What the member sees.**
- **A row is at most two lines tall** (Doug, 12-12-26, option A). Longer text ends in "…". The full text is in the preview pane, and in the grid's own tooltip when the pointer rests on the cell for half a second: 16-pixel text, dark on white with a navy border, about 60 characters wide (Doug, 12-12-26: the browser's own tooltip was small and in the desktop's colours). A double-click copies the full text (UI-21). the limit applies to every column, so a name may take two lines, never three.
- **Every column keeps a minimum width.** in characters at the current text size, 6 for a short code or number, 12 for a name or a date, 25 for long text; the buttons column keeps its natural width.
- **When the columns do not fit, the grid scrolls sideways** inside its own box, with the first column (the record's name) and the buttons column pinned while the others scroll (Doug, 12-12-26, option A). No column is ever hidden, on any kind of screen (Doug, 12-12-26; UI-35). A marketing list's own column set, chosen by the list's editor and the same for every viewer, is the list's definition and not a hidden column.
- **The preview pane has an on and off toggle** the member controls (Doug, 12-12-26). While it is on, it stays beside the grid as the window narrows, and the grid's sideways scrolling absorbs the loss. Only when the grid is down to its first column alone does the pane close, and its toggle then reads off; it never reopens by itself (Doug, 12-12-26, option A). the toggle is a button in the toolbar, **Hide preview** or **Show preview**, beside the other page actions on the right (UI-9).
- **On opening, each column fits its content** between its kind's minimum and maximum, and long-text columns take the room that is left, never less than their minimum (Doug, 12-12-26, option A). A page may set a fixed starting width for a particular column of a particular grid, which replaces the fit for that column.
- **A grid always fills its box** (Doug, 12-12-26, at stop A1: empty space at full width "is inefficient"). Room left over goes to the long-text columns, whether the member resized them or not; with none, it is spread over every column but the buttons, in proportion to its width. A column may grow past the width the member set, never below it.
- **A grid is a white panel** (UI-6), its rows shaded as UI-5 says, so the pinned columns match their rows; the selected row's frame is unbroken across them, and a menu opened from a row is drawn above every row. the maximum for the opening fit is 30 characters for a name and 12 for a date or number; a grid larger than 200 rows fits to its first 200.
- **Each kind of screen keeps its own widths:** desktop, laptop and mobile, recognised by the window's width at the current text size (Doug, 12-12-26, option C, then option A): under 700 pixels is mobile, 700 to 1,600 is laptop, over 1,600 is desktop. A half-width window on a desktop uses the laptop layout. Widths are never scaled from one kind to another; a kind with nothing saved opens with the fit above.
- **Reset columns** returns the current kind of screen to its opening fit and leaves the other two kinds alone.
- a column the member never resized is fitted again when the window changes width within a kind; a column the member resized keeps its width.
- the toggle and the pane's width are remembered for the member, on any computer, for each kind of screen (with the filters, UI-31). The pane starts on for desktop and laptop and off for mobile.

Test: none yet.

### UI-38 · A panel's own controls are in one Options menu

Every panel on a page of panels has one text drop-down, **Options ▾**, at the right end of its title line, and every control that belongs to the panel as a whole is in it; none sits loose on the panel (Doug, 12-13-26: each panel had grown its own scatter of buttons and links). The home page is the first page built to this rule. It is a new rule, not part of UI-6, because UI-6 governs how a panel looks and this governs how it behaves.

Build: the menu is filled each time it opens, so its words follow the panel's state. A hidden panel is one preference, kept by the endpoint that owns it; My Settings reads and writes the same one. The drop-down is one shared script, `frontend/shared/dropmenu.js`, used by the home page's panels and by every grid's toolbar.

**A grid uses the same drop-down** (Doug, 12-14-26, rulings GS7 and GS10): the same script, keyboard and tick for a choice that is on. A grid's own choices are those about the grid itself that are not filters: first the grid's own, such as *Include archived* or *Show names*, then **Clear sort** and **Reset columns** (UI-5). Where the grid has an **Other Actions ▾** menu they are a group at its foot, under a ruled line (UI-9); only a grid with no such menu has **Options ▾**, at the right end of its toolbar (UI-31). **Clear sort** or **Reset columns** pressed with nothing to change acts silently (UI-31, ruling GS11). A grid has no Collapse and no Hide. A panel's Options ▾ is unchanged. A home page panel that holds a grid, as My clients does, may end its Options ▾ with the grid's own choices, **Clear sort** and **Reset columns**, under a ruled line, and such a panel draws no toolbar row.

**What the member sees.**
- **Options ▾ is text with a small arrow,** in the look of the header's drop-downs (UI-30), never a filled button. Enter or Space opens it, the arrow keys move through it, Escape closes it (UI-34).
- **What it holds, in this order:** the panel's link to its application, such as *Open Client Management*; the panel's own choices, such as *Past news*, and a choice that is on or off shows a tick while it is on; **Collapse** or **Expand**, whichever applies; **Hide**. Items carry no description (UI-9).
- **A filter of the panel's whole list is one of its choices,** such as *Internal events* and *Public webinars* in Chapter Events, each with its tick. While one is off, the panel says so in words and Options ▾ is marked (UI-31), so a narrowed list is never mistaken for the whole one.
- **A control that acts on one item stays with the item:** *Dismiss* on one reminder, *Join* and *Open* on one session, the buttons of one news item, the button that shows more rows of a list, a row's own link.
- **A collapsed panel keeps its title line and its Options ▾,** which then offers **Expand**.
- **Hide** removes the panel and says, in a pop-up (UI-18), where it is shown again: **My Settings**, under **Home page**, where every panel the member has is listed with a tick for shown. Where My Settings is switched off for the chapter, one drop-down at the foot of the page, **Hidden panels ▾**, shown only while something is hidden, brings a panel back.
- **A panel that may not be hidden or collapsed just now keeps both items** (UI-8); choosing one says why in a pop-up.
- **A panel with nothing to show takes one line:** its title, its one sentence, such as "No reminders right now.", and Options ▾, with no empty box below. It becomes a full panel again as soon as it has something to show. It is not a collapsed panel: a collapsed panel shows its title alone, and Collapse and Expand stay the member's own choice. A panel that failed to load keeps its full box and its message (UI-29).

Test: `tests/test_home_header_options.py`; for a grid's drop-down, `tests/test_grid_toolbar.py`.

## Public pages

The public forms (Request a Mentor, Become a Mentor, Request Information, Become a Partner, Become a Sponsor, the newsletter and event registration), the survey and password pages, the public webinars and event pages and the postcard landing page serve visitors once, often on a phone or inside a chapter's website. UI-1 to UI-38 were written for the applications (Doug, 12-10-26: "Those rules were for the application, not public facing forms that may have unique needs"). A public page follows only these:

- **UI-3**, the chapter's own name.
- **UI-13**, a pasted address, on any address form.
- **UI-27**, plain and direct wording. A button may name its object after "Submit", such as *Submit Application*.
- **UI-29**, never blank and never raw error text.
- **UI-34**, keyboard and screen readers.
- **UI-35**, working fully on phones.

And these, ruled for the public pages by Doug on 12-10-26:

- **A centred column of about 750 pixels,** inside which the boxes fill the width.
- **A one-sentence introduction** under the form's title, saying what it is for and how long it takes.
- **Problems on the page,** under the field or beside the button they concern, never in a pop-up; each names the fields concerned. The pop-up bridge does not run on public pages.
- **A wizard shows Back, Next and Submit only on the steps where they can act.**
- **"Required" in words** after a required field's label, never an asterisk alone.
- **The client's read-only survey follows UI-15.**
- **No campaign banner:** a visitor who arrives by a campaign link sees the form only; the campaign is still recorded.
- **Only the pop-up script and the page's own scripts load;** never the staff header, Help, double-click copying or staff formatting.

What the member sees: a short centred form in the chapter's colours, plain words, the problem next to where it is, and nothing from the staff applications.

Test: none yet.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.61 | 01-01-27 12:58 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | UI-19: the terms page, a notice that blocks work and so is outside that rule, recorded with its one exception to UI-18 (Escape does nothing). Doug's rulings TS2, TS5 and TS6 of 01-01-27 (#177). Built behind `TERMS_AT_SIGN_IN`. No rule number changed. |
| 0.60 | 01-01-27 12:21 | Claude (Claude Code, helper 178) | UI-19: what a Calendar row on the home page says (ruling CW1, #178). |
| 0.59 | 12-29-26 15:20 | Claude (Claude Code, helper 141-list-contact-fields) | UI-37 gains one sentence, approved by Doug 12-29-26 (141.12): a marketing list's own column set, chosen by the list's editor and the same for every viewer, is the list's definition and not a hidden column (ruling LF10, `prds/141-list-contact-fields-plan.md`, task 5). UI-35 points to UI-37 and is unchanged. Written on its branch as 0.53 and renumbered at the merge. |
| 0.58 | 12-25-26 14:03 | Claude (Claude Code, coordinator) | UI-25: the mentor profile shows its active clients and their maximum as two numbers, with no bar (Doug, 12-25-26, #173). |
| 0.57 | 12-24-26 00:43 | Claude (Claude Code, coordinator) | UI-30: **Resources** is locked at the end of the home page's row, before Public pages (Doug, 12-24-26, #158). |
| 0.56 | 12-23-26 23:18 | Claude (Claude Code, helper 169-central-modes) | Doug's rulings CM5 and CM7 of 12-23-26 (#169, `prds/169-central-modes-plan.md`, task 2). UI-6 and UI-20: two exceptions for one use, the band that says a report goes to Production (red) or to Testing (amber and black stripes). UI-30: two Central services entries under System Admin where there are two central systems. Built behind `CENTRAL_MODES`; no chapter has either. No rule number changed. |
| 0.55 | 12-23-26 01:59 | Claude (Claude Code, coordinator) | UI-19: an Overdue row names the year of a session more than 90 days old, also in the current year (#167). |
| 0.54 | 12-23-26 01:38 | Claude (Claude Code, helper 166-reminders-look) | Doug's approval of 12-23-26 of the look of the home page's Reminders (#166, `prds/166-reminders-look/`). Three exceptions, each with his reason: UI-6 (the × is soft red), UI-19 (an × in place of the **Dismiss** button on the home page's rows) and UI-20 (the × and *Show N more* have their own size and look). UI-19 also gains one column and one line for each reminder, which withdraws his ruling of 12-02-26 (staff and course rows two to a line), the row's shading, the full-width *Show N more* and a session named by its date alone. No rule number changed. |
| 0.53 | 12-23-26 00:12 | Claude (Claude Code, helper 164-home) | UI-19: the home page's Reminders rows can each be dismissed, for good and for that member alone (Doug's rulings DR6, DR14, DR15 and DR20 of 12-22-26, #164). Built behind `HOME_REMINDER_RULES`. |
| 0.52 | 12-20-26 23:34 | Claude (Claude Code, helper 132-release-notes) | UI-30's Help gains **Release notes**, below What's new, which is unchanged (Doug's rulings RN1 to RN7, `prds/132-release-notes-plan.md`, task 3): executive notes for every member, technical notes for the System Management Team and CRM administrators, a note in place of Help with Back to Help and Close, and the sentences when the notes cannot be read. Built behind `RELEASE_NOTES`. Draft for the coordinator to merge. |
| 0.51 | 12-19-26 10:56 | Claude (Claude Code, coordinator) | UI-18 "Outside this rule": the defect report form keeps its Send success with the reference until Close (Doug, 12-19-26, answer 122.6; topic 122). |
| 0.50 | 12-19-26 02:26 | Claude (Claude Code) | UI-31's list of built grids gains the central system's Courses grid (topic 145, v0.504.0), on the toolbar with one filter, Status. No rule changed. |
| 0.49 | 12-18-26 00:51 | Claude (Claude Code) | Doug's rulings FM1 to FM5 (`prds/139-filter-multi-select-plan.md`, #139), task 7's rule text. UI-31: the open form's bullet now reads "tick boxes for a filter that chooses from a list, round buttons with "Any" first for a filter that takes one value"; two new bullets after "Not set": a filter that chooses from a list takes several values, ticked choices meaning "any of these", groups and views included; a filter takes one value only for a Yes or No question, a date or number step, or one choice only, and its declaration names the reason. The FM5 exception in "No box ticked means no filter" is kept word for word. A Built paragraph and the Test line name what tasks 1 to 6 built. No rule number changed. Draft for Doug's reading before it is merged. |
| 0.48 | 12-17-26 13:20 | Claude (Claude Code) | UI-31: Marketing Management's three older Lists screens are converted (Doug's ruling 12-17-26, v0.500.0); only the Integrations tables stay unconverted, by decision. No rule changed. |
| 0.47 | 12-16-26 02:03 | Claude (Claude Code) | Doug's ruling FM5 of 12-16-26 01:57 (`prds/139-filter-multi-select-plan.md`, #139). UI-31, the bullet "No box ticked means no filter": an exception for three filters whose choices are views that do not cover every row, My Email's Show, Logins and their Contacts' Show, and Following on Across the network; on those three every box ticked still filters and the grid says "Filtered by". Every other tick-box filter is unchanged. Built behind the setting `FILTER_SEVERAL`, as the rest of #139; `tests/test_filter_several_views.py` pins the three. No rule number changed. For Doug's review before it is merged. |
| 0.46 | 12-15-26 13:48 | Claude (Claude Code) | Doug's rulings FC1 to FC5 of 12-15-26 (`prds/137-filter-consistency-plan.md`, #137), written here after he passed the two forms on the Association's system (12-15-26 13:19). UI-31: the bullet "One kind of control for each kind of question, and no others" and its five sub-bullets (ruling GS6) are replaced by four: a panel has one of two forms, the open form and the closed form, chosen by the shared toolbar by counting, with a typed box in either; "Any" is the one name for no filter; "Not set" finds the records with no value; a filter with nothing to choose is not offered, a recorded exception to UI-8. The Build paragraph says a filter's kind is what it is, never how it is drawn; a Built paragraph and the Test line name what was built and its tests. No rule number changed. For Doug's review before it is merged. |
| 0.45 | 12-15-26 01:13 | Claude (Claude Code) | Doug's ruling GS12 of 12-15-26 00:59 ("make home page tables plain lists"). UI-5: on the home page a table drawn by a dashboard panel is a plain list, not a grid; My clients keeps its grid. UI-31's Built paragraph: a dashboard's ranked list and two-field table are converted wherever `gridbar.js` is loaded, and the home page's dashboard tables are plain lists; "Not yet converted" now names only Marketing Management's three older Lists screens; the Test line names the new tests. For Doug's review. |
| 0.44 | 12-14-26 21:36 | Claude (Claude Code) | UI-31's Built paragraph and Test line name the grids converted in v0.474.0 (Client, Partner and Funder Management, the Feedback tab, Event Administration, Training, Analytics, Central services and reporting, Server Administration, the Ambassador pages, My clients); what is not yet converted is named. UI-38: a home page panel holding a grid may end its Options ▾ with the grid's Clear sort and Reset columns under a ruled line, and draws no toolbar row (My clients). For Doug's review. |
| 0.43 | 12-14-26 03:02 | Claude (Claude Code) | UI-31's Built paragraph names Marketing Management's grids, converted in v0.473.0. |
| 0.42 | 12-14-26 02:45 | Claude (Claude Code) | UI-31's Built paragraph and Test line name the grids converted as of the release after v0.471.0: Submission Admin's queue (its strip of counts removed) and Other correspondence; System Settings' grids; the four Workspace Directories and the record pages' tables; User Administration's grids; the email templates grid; My Email's inbox; the shared History panel and the activity page; Mentor Administration's grids but the Feedback tab; Available Mentors. The grids not yet converted are named. No rule changed. |
| 0.41 | 12-14-26 01:21 | Claude (Claude Code) | Doug's rulings GS1 to GS9 of 12-14-26, after a review of every grid (`prds/grid-standard-plan.md`). UI-31 rewritten: one toolbar in one order; one Filter button opening one panel in the page, replacing "drop-down lists, one per filter, marked in place" (12-12-26); Clear to the starting view; the label "Filtered by: …" that names filters and never values; a grid may open narrowed, with Show everything; one kind of control per kind of question; no strips of counts; a page declares its filters and never writes its own; the memory no longer waits for a switch. UI-5: the toolbar's order; nothing below a grid. Ruling GS10 (01:08): one drop-down at the toolbar's right end, never two; a grid's own choices, Clear sort and Reset columns among them, are a group under a ruled line in its Other Actions ▾ (UI-9), and only a grid with no such menu has Options ▾ (UI-38, which is unchanged for panels). Ruling GS11 (01:14): Clear, Clear sort, Reset columns and Show everything never show a message when there is nothing to change (UI-31, UI-8). UI-20, UI-22, UI-23 and UI-29 follow. Built for three grids, the pilot; UI-31 says the rest are not yet converted. Written on its branch as 0.40 and renumbered at the merge, where 0.40 was already taken. |
| 0.40 | 12-14-26 00:22 | Claude (Claude Code) | Doug's rulings of 12-13-26 on My Profile (`prds/my-profile-plan.md`, MP1 to MP7). UI-30: the menu's fixed order gains **My Profile** above **My Settings**, for every signed-in member on every page; the page is never in the home page's row of applications or its drop-downs; My Settings no longer holds a member's own details and links to My Profile; the page once named My Mentor Profile is My Profile, one page for every member. Written on its branch as revision 0.39 on 12-13-26 22:47; renumbered 0.40 when merged after the home page review's 0.39. |
| 0.39 | 12-13-26 22:48 | Claude (Claude Code) | Doug's review of the home page, 12-13-26. UI-20: a row's own action inside a home page panel is quiet; an action the member must take keeps its button. UI-38 and UI-31: a filter of a panel's whole list is a tick item of its Options ▾, marked there and said in words on the panel while it is off (Chapter Events). |
| 0.38 | 12-13-26 22:04 | Claude (Claude Code) | Doug's rulings of 12-13-26 on the home page. UI-30: the home page's header (one row; text drop-downs; the two-or-more rule; Marketing ▾ with Analytics and without the Ambassador activity page; System Admin ▾; Public pages ▾ and Directories ▾ locked at the end; no Applications button, one Applications ▾ drop-down below 720 pixels; Log an activity in the member's menu as the one way to that page); a fixed space between the avatar and the name. New rule UI-38: a panel's own controls are in one Options ▾ menu, item controls stay with the item, a hidden panel is shown again in My Settings, and a panel with nothing to show takes one line. |
| 0.37 | 12-13-26 15:10 | Claude (Claude Code) | UI-25's Built and Test lines: the mentor profile's View screen (v0.462.0, v0.463.0). No rule changed. |
| 0.36 | 12-13-26 11:20 | Claude (Claude Code) | UI-31: a value no list could hold stays a typed box, marked in place; a number or a date becomes steps or ranges (Doug, 12-13-26, option A on the Leads list). Build and Test lines: Analytics' Manage view, My Email and Marketing Management built (v0.456.0 to v0.459.0). |
| 0.35 | 12-13-26 00:03 | Claude (Claude Code) | Build and Test lines for UI-6, UI-10, UI-15, UI-18, UI-20 and UI-31: track B built (v0.448.0 to v0.453.0) and its guard tests named. No rule changed. |
| 0.34 | 12-12-26 15:52 | Claude (Claude Code) | UI-37, from Doug's stop A1 findings (12-12-26): the grid's own tooltip, 16-pixel text; a grid always fills its box; a grid is a white panel, with an unbroken frame on the selected row and row menus above every row. |
| 0.33 | 12-12-26 14:08 | Claude (Claude Code) | Doug's rulings of 12-12-26, from the Training center (#113). New rule UI-37, grids fit the window: rows at most two lines; minimum widths; sideways scrolling with the first and buttons columns pinned; the preview pane's toggle; the opening fit; widths per kind of screen. Approved by Doug 12-12-26, with its details. UI-15: a multiple-choice answer's choices are coloured words, not chips (Doug, 12-12-26, option A). UI-20 rewritten: one button size, 36 pixels; three colours with one meaning each; one action, one look; nothing but a button has a filled shape. UI-18: Cancel or Close white with a navy border (grey retired). UI-6: markers are coloured words; every shared colour a token. UI-31: no filter chips; filtered lists marked in place, "filtered" in the count, one Clear filters button. UI-35: no Columns choice for grids. UI-5, UI-19, UI-25, UI-26, UI-36 follow. |
| 0.32 | 12-12-26 01:02 | Claude (Claude Code) | UI-31: the Training center is a grid, not a short list (Doug, 12-12-26, confirming TCG2 of `prds/training-center-grid-plan.md`, #113); filter values in a page's address replace the remembered filters for that visit. |
| 0.31 | 12-11-26 20:25 | Claude (Claude Code) | UI-36: tabs go under More ▾ by width, not by count (Doug, 12-11-26, option B). |
| 0.30 | 12-11-26 18:15 | Claude (Claude Code) | UI-24's exception widened to every Overview: compact facts, label beside value (Doug, 12-11-26, option A). UI-36 follows. |
| 0.29 | 12-11-26 15:56 | Claude (Claude Code) | UI-36 rewritten: every record page opens on Overview, its View screen; Details only where a separate editing page exists (Doug, 12-11-26, option A, overturning audit question 8 for all record pages). |
| 0.28 | 12-11-26 15:49 | Claude (Claude Code) | UI-24: the engagement Overview keeps its compact label-beside-value facts, a recorded exception (Doug, 12-11-26). |
| 0.27 | 12-11-26 15:16 | Claude (Claude Code) | UI-36: Client, Partner and Funder Management's engagement records keep an Overview tab, first, and open on it; Details second, for editing (Doug, 12-11-26, option A; overturns audit question 8 for these three). |
| 0.26 | 12-10-26 23:34 | Claude (Claude Code) | Doug's rulings on the page audit's questions, 12-10-26 (`prds/ui-standards-page-audit.md`, questions 1 to 41). UI-4: prose may keep about 75 characters a line; public forms keep a 750-pixel column (4, 5). UI-7: instructions move under their field (16). UI-8: switched-off features, missing CRM fields, empty menus and a wizard's step buttons are left out by design (2, 3, 33). UI-10: settings pages keep their forms; Review's row entry; dry-run controls outside (10, 9, 27). UI-15: the client's read-only survey (35). UI-17: every setup (17). UI-18: the birthday greeting, the copied Sign Up pop-up and the public pages are outside it (12, 23, 28). UI-21: a secret shown once to copy (30). UI-24: labels at 13 pixels (6). UI-27: setting keys on System Settings; Sponsor on public pages (22, 36). UI-31: a grid defined (17). New section Public pages (41, with 5, 28, 32 to 35, 37, 38, 39). No rule number changed. |
| 0.25 | 12-10-26 16:03 | Claude (Claude Code) | UI-30: Home closes the application's tab and makes the home tab active (Doug, 12-10-26). |
| 0.24 | 12-10-26 15:45 | Claude (Claude Code) | UI-30's Moving around rewritten (Doug, 12-10-26): applications open in their own tab from the home page; inside an application pages open in the same tab with ← Back to …; engagement records in their own tab with Close; Home switches to the home page's tab; Back returns to the exact place. |
| 0.23 | 12-10-26 00:33 | Claude (Claude Code) | Change-log times for revisions 0.3 to 0.22 corrected to the times each was committed; they had been estimated, not read from the clock. No rule changed. |
| 0.22 | 12-10-26 00:33 | Claude (Claude Code) | New rule UI-36, tabs on a record page (Doug, 12-10-26: a record always opens on Details). |
| 0.21 | 12-10-26 00:31 | Claude (Claude Code) | New rule UI-35, narrow windows and phones (Doug, 12-10-26): five phone tasks served by a mobile-optimized application to be built; other pages stay usable when narrow. |
| 0.20 | 12-10-26 00:29 | Claude (Claude Code) | New rule UI-34, every page works by keyboard and for every reader (Doug, 12-10-26: WCAG 2.2 AA as the yardstick, the `axe` check run on request after several UI changes, not on every build). |
| 0.19 | 12-10-26 00:27 | Claude (Claude Code) | New rule UI-33, a sign-in that ends never costs work (Doug, 12-10-26: renewed while in use, ends after 8 hours idle). |
| 0.18 | 12-10-26 00:26 | Claude (Claude Code) | New rule UI-32, dates, times and numbers on screen (Doug, 12-10-26: default date `Dec 9, 2026`). |
| 0.17 | 12-10-26 00:25 | Claude (Claude Code) | New rule UI-31, search and filters (Doug, 12-10-26): filters, sort and widths remembered per member on any computer, search always empty on arrival. UI-5's widths follow the member. |
| 0.16 | 12-10-26 00:23 | Claude (Claude Code) | New rule UI-30, one header, one menu and one way to move around (Doug, 12-10-26): the menu is the application's items, Help, My Settings and Sign Out; Help is a pop-up with the help agent, documentation, training, defect and enhancement forms, What's new and About; My Settings holds the user profile and every personal setting; same tab by default, designated places open records in their own tab. |
| 0.15 | 12-10-26 00:08 | Claude (Claude Code) | New rule UI-29, pages never go blank (Doug, 12-10-26). |
| 0.14 | 12-10-26 00:07 | Claude (Claude Code) | New rule UI-28, editing a record (Doug, 12-10-26): Save closes the pop-up; unsaved work is kept as a draft in the application, never saved into the record, with a line on the View screen and a reminder to finish it. |
| 0.13 | 12-09-26 23:58 | Claude (Claude Code) | New rule UI-27, screen text is clear, plain and direct (Doug, 12-09-26; the banned-words test, trainer text off the trainee's page and the course rewrites accepted). |
| 0.12 | 12-09-26 23:54 | Claude (Claude Code) | UI-6: every panel's head is a mid navy band, `#D6E1EE`, with a white fill for any button in it (Doug, 12-09-26, option B2). |
| 0.11 | 12-09-26 23:51 | Claude (Claude Code) | New rule UI-26, course steps are compact and easy to follow (Doug, 12-09-26; all nine proposals). |
| 0.10 | 12-09-26 23:44 | Claude (Claude Code) | New rule UI-25, each record has a View screen built for reading (Doug, 12-09-26): fields marked Always shown or Shown when filled at design time; the Workspace Directories' CRM-layout pop-ups come under it. UI-24 points to it for empty fields. |
| 0.9 | 12-09-26 23:36 | Claude (Claude Code) | New rule UI-24, labels recede and values stand out (Doug, 12-09-26: option B, label above a strong value). |
| 0.8 | 12-09-26 23:31 | Claude (Claude Code) | New rule UI-23, choosing several rows (Doug, 12-09-26; Ctrl- and Shift-click as usual, plain and double clicks never select; all eleven suggestions accepted). |
| 0.7 | 12-09-26 23:23 | Claude (Claude Code) | New rule UI-22, grids scroll, never page (Doug, 12-09-26; load the whole list, the first way, with scroll-loading only above about 2,000 rows). UI-5's server-paged wording points to it. |
| 0.6 | 12-09-26 23:21 | Claude (Claude Code) | New rule UI-21, a double-click copies the data (Doug, 12-09-26; edit mode and grids excluded; all seven suggestions accepted). |
| 0.5 | 12-09-26 23:17 | Claude (Claude Code) | New rule UI-20, buttons among the content are compact, filled and calm (Doug, 12-09-26). It changes three rules: UI-6's second button and button heights, UI-18's other actions, and UI-19's reminder buttons, none of them now an outline. |
| 0.4 | 12-09-26 23:17 | Claude (Claude Code) | New rule UI-19, reminders are compact, muted and dismissible (Doug, 12-09-26). |
| 0.3 | 12-09-26 22:57 | Claude (Claude Code) | New rule UI-18, messages and pop-ups (Doug, 12-09-26; success on the pressed button, his choice of the second option). UI-8, UI-9 and UI-10 point to it. |
| 0.2 | 12-09-26 16:20 | Claude (Claude Code) | Every rule gains **What the member sees**, written out in full from its plan, guide or component (Doug, 12-09-26: yes to expanding every rule). UI-5 gains the toolbar ruling for the Workspace Directories (Doug, 12-06-26), moved here from the root `CLAUDE.md`. No rule changed. |
| 0.1 | 12-09-26 13:31 | Claude (Claude Code) | Created (Doug's decision, option C, with the gate). Gathers seventeen existing rules from the root `CLAUDE.md` and from Claude's memory folder on one computer; six of them (UI-7, UI-9, UI-10, UI-15, UI-16, UI-17) were held only in that memory folder until now. No new rule. |
