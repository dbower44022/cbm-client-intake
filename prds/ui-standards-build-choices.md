# UI standards build — choices for the final review

Last Updated: 12-10-26 03:30 · Revision 0.2 — change log at the end.

Doug ruled on 12-10-26 that every phase of `prds/ui-standards-build-plan.md` is built before one final review. Every choice he would have made at a stop is made here as a draft. The review goes through this list first. Each entry names the rule, the choice, and where it shows.

## Phase 1 — the look (`UI_LOOK`, v0.426.0 to v0.426.2)

1. **Second buttons are pale navy `#D6E1EE` with navy text,** the same colour as the panel band; inside the band they are white (UI-6, UI-20). Shows: every page.
2. **Compact means 32 pixels high with 13-pixel text,** for buttons in table cells, panel bodies and rows, panel heads, and every quiet button (UI-20). Shows: the home page's Collapse and Hide, Show N more, grid row buttons.
3. **The training reminder is a pale navy line `#EEF3F9`** with white compact buttons (UI-19). Shows: under the header of any application with a due course.
4. **"Only gold for the main action" is not applied yet**: it needs each screen's main action named, so it comes with that screen's conversion (phase 6).

## Phase 2 — pop-ups and messages (`UI_POPUPS`, v0.427.0)

5. **Page messages reach pop-ups through a bridge, not by editing each page.** Any message a page writes into an alert region, a `.form-error`, or a class naming an error, outside a pop-up, opens as a compact message pop-up titled "Please note", and the page's copy is hidden (UI-18). Shows: every page, for example a failed save or a refused assignment.
6. **Messages already inside an application's own pop-ups stay where they are,** in that pop-up (UI-18's "message in the pop-up's foot"). The bridge recognises an application's own pop-up by a `dialog` element, `role="dialog"`, `aria-modal`, or a class naming an overlay, modal or dialog.
7. **Status lines ("Saved.", "Loading…") are not moved yet.** The bridge cannot tell a plain success from a warning, so success-on-the-button comes with each screen's conversion (phase 6).
8. **Applications' own pop-ups keep their present look and button order until their screen is converted** (phase 6); new pop-ups use the shared one.
9. **"Keep editing" is the grey, rightmost way back** in the "Discard your changes?" question.
10. **Danger actions are red** (`#9B1C1C`) and Enter never runs them.

## Decisions drafted

- **D2 — Report a defect and Request an enhancement go to a queue in Submission Admin** (phase 8).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-10-26 03:30 | Claude (Claude Code) | Phase 2's choices (5 to 10). |
| 0.1 | 12-10-26 03:19 | Claude (Claude Code) | Created, with phase 1's choices and D2. |
