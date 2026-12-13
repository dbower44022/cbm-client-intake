# Resume: the UI standards build (#114)

Last Updated: 12-13-26 15:10 · Revision 0.3 — change log at the end.

**Operating mode: DETAIL** (the repository's default).

## Where things stand

Work happens in the worktree `~/work/ui-phase6` on branch `ui-phase6`, pushed with `git push origin ui-phase6:main` after one full suite (`uv run pytest -q -n auto`, about 1.5 minutes). Every user interface change stays behind its switch (`UI_LOOK`, `UI_POPUPS`, `UI_HEADER`, `UI_GRIDS`, `UI_PILOT`, `UI_SESSIONS` and the others), on at the Business Mentors Association, off in Cleveland's production.

Built and live, 12-10-26 to 12-13-26: the page audit and Doug's rulings; Client, Partner and Funder Management converted; the date control; the Contact and Company View screens; UI-31 search and filters on every grid planned, finished 12-13-26 with Analytics' Manage view, My Email and Marketing Management (v0.456.0 to v0.459.0; Marketing's lists through `campaigns/frontend/uilist.js`); track B of `prds/ui-grid-fit-and-buttons-plan.md` (tokens, buttons, markers, filters without chips). The rules are `UI-STANDARDS.md` revision 0.36; the plan is `prds/ui-standards-build-plan.md` revision 0.6; the audit is `prds/ui-standards-page-audit.md` revision 0.34; what is owed is `OPEN-ITEMS.md` #114.

## How Doug works this build

- One look round at a time on the local copy (`~/work/ui-phase6/scripts/local_association.sh`, port 8010, Doug signs in; a restart signs everyone out), giving him the clickable addresses every time; one push per round.
- Runbook pages for anything over three steps, with the link beside the action item every time; tell him to press Tab, not Enter, after typing in a pop-up field (Enter saves).
- Never a greyed-out button; every delete asks first in a pop-up.
- Another Claude session (the Training center, #113) shares the shared grid files (`frontend/shared/grid.js`, `grid.css`, `splitpane.js`) and `UI-STANDARDS.md`: tell it before editing them and when the push lands; whoever reaches main second renumbers its version.

## Next, in the order recommended

1. Doug's look at stop 3 on the Association: Marketing Management's Leads, Lists, Campaigns, Calls, Imports, Links and Responses (the Calls, Lists and import tool switches are off on the local copy).
2. Designed View screens (UI-25): the mentor profile is built (v0.462.0, v0.463.0; `mentoradmin/views.py`, its arrangement in `mentoradmin/CLAUDE.md`), stop 2 owed — Doug's look at Client Administration's mentor pop-up. Next: Partner and Funder profiles, then events and submissions, each starting with a field-by-field draft for Doug's approval; reuse `mentoradmin/views.py`'s pattern (header columns, `compact`) where Doug's mentor review applies.
3. Doug's question: should the shared navy follow a chapter's colour file, as gold does?
4. Check the client's own survey page under UI-15, and My Email and Server Administration on the Association.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-13-26 15:10 | Claude (Claude Code) | The mentor profile's View screen built; next is stop 2, then Partner and Funder profiles. |
| 0.2 | 12-13-26 11:20 | Claude (Claude Code) | UI-31 finished on Analytics, My Email and Marketing Management; next step 1 is Doug's stop 3 look. |
| 0.1 | 12-13-26 00:10 | Claude (Claude Code) | First version, at the close of the session that built phase 6 and track B. |
