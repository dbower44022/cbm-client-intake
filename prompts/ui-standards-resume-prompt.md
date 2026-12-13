# Resume: the UI standards build (#114)

Last Updated: 12-13-26 17:37 · Revision 0.4 — change log at the end.

**Operating mode: DETAIL** (the repository's default).

## Where things stand

Work happens in the worktree `~/work/ui-phase6` on branch `ui-phase6`, pushed with `git push origin ui-phase6:main` after one full suite (`uv run pytest -q -n auto`, about 1.5 minutes). Every user interface change stays behind its switch (`UI_LOOK`, `UI_POPUPS`, `UI_HEADER`, `UI_GRIDS`, `UI_PILOT`, `UI_SESSIONS` and the others), on at the Business Mentors Association, off in Cleveland's production.

Built and live, 12-10-26 to 12-13-26: the page audit and Doug's rulings; Client, Partner and Funder Management converted; the date control; the Contact and Company View screens; UI-31 search and filters on every grid planned, finished 12-13-26 with Analytics' Manage view, My Email and Marketing Management (v0.456.0 to v0.459.0; Marketing's lists through `campaigns/frontend/uilist.js`); track B of `prds/ui-grid-fit-and-buttons-plan.md` (tokens, buttons, markers, filters without chips). The mentor profile's designed View screen (UI-25), 12-13-26: Mentor Administration's Details tab and Edit pop-up, and Client Administration's mentor pop-up (v0.462.0, v0.463.0, both pushed, both stops passed); Available Mentors keeps its filters on screen. The rules are `UI-STANDARDS.md` revision 0.37; the plan is `prds/ui-standards-build-plan.md` revision 0.6; the audit is `prds/ui-standards-page-audit.md` revision 0.36; what is owed is `OPEN-ITEMS.md` #114.

## How Doug works this build

- One look round at a time on the local copy (`~/work/ui-phase6/scripts/local_association.sh`, port 8010, Doug signs in; a restart signs everyone out), giving him the clickable addresses every time; one push per round. Claude may restart the local copy itself when a server change needs it (Doug, 12-13-26; run the script in the background, wait for `/healthz`, then ask him to sign in in the Claude tab group's tab). The local copy reads its version at start, so restart after a version bump too.
- Chrome: two browsers may be connected; the local copy is reachable only from "Browser 1" (select it with `select_browser` if pages fail to load).
- What Doug asked of the mentor screen applies to the next View screens: everything about the record at a glance at the top, three columns with almost no labels, less white space and more data (`compact`).
- **Client, Partner and Funder Management must not deviate from one another** (Doug, 12-13-26): any change to their Overview or Details is made to all three together, or not at all.
- Runbook pages for anything over three steps, with the link beside the action item every time; tell him to press Tab, not Enter, after typing in a pop-up field (Enter saves).
- Never a greyed-out button; every delete asks first in a pop-up.
- Another Claude session (the Training center, #113) shares the shared grid files (`frontend/shared/grid.js`, `grid.css`, `splitpane.js`) and `UI-STANDARDS.md`: tell it before editing them and when the push lands; whoever reaches main second renumbers its version.

## Next, in the order recommended

1. **Partner and Funder profile View screens — a decision is open.** The field draft is in this session's last turns and below; Doug has not approved it as such. Doug stopped the session on the placement question: Client, Partner and Funder Management's Overviews must stay alike. Ask him to choose:
   - **Option 1:** change all three Overviews together — a mentor-style header across the top (name, status, key facts, three columns) in place of the narrow facts column; the Details tab becomes the read-first screen for all three. Needs a further draft for the engagement (Client Management) header and fields first.
   - **Option 2 (Claude's recommendation):** leave all three Overviews exactly as they are; only the Details tab becomes a read-first screen (the approved fields in groups, each with an Edit that opens today's pop-up), for partners and funders now and engagements later.
   The draft (from the Association's CRM, read 12-13-26). Partner: status Partnership status; facts Partnership type, Partner manager, Contact cadence; columns: primary contact (name, email, phone), the company (website, phone, address), what the partnership brings (Partnership value, Value we provide); groups Partnership (Status, Type, Partner manager *Always*; Start date, Agreement date, Relationship goals set, Contact cadence, Last contacted with "ago" in amber past the cadence, Referred by, Outreach campaign), The company as a partner (Company link, Industry sector, Partner organization type, Liaison, Public announcements allowed, Target population), Activity (sessions, referred clients, events), Record. Funder: status Funder status; facts Funder manager, Total contribution, Last contribution; columns: primary contact, the company, the company as a funder (Sponsorship level, Renewal date, Annual pledge); groups Funding (Status, Funder manager *Always*; Total and Last contribution, Last contacted, Referred by, Outreach campaign), The company as a funder (Sponsorship start date, Funder notes), Activity (contributions, sessions), Record. Notes stay on the Overview. Left out: the partner's old `account` link (duplicates its Company), the funder's second `sponsorManager` link (the manager is `cBMSponsorManager`), `partnerEmail` (a mirror), teams, assigned users. Reuse `mentoradmin/views.py`'s pattern and `frontend/shared/viewscreen.js` (photo, alerts, header columns, `parts`, `count`, `compact`).
2. Doug's look at Marketing Management on the Association (round 3's stop): Leads, Lists, Campaigns, Calls, Imports, Links and Responses.
3. Then events and submissions' View screens, each starting with a field-by-field draft.
4. Doug's question: should the shared navy follow a chapter's colour file, as gold does?
5. Check the client's own survey page under UI-15, and My Email and Server Administration on the Association.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.4 | 12-13-26 17:37 | Claude (Claude Code) | Session closed by Doug: the mentor View screen done; the Partner and Funder placement question open, with the draft; the no-deviation rule for the three record applications; local restarts and the browser to use. |
| 0.3 | 12-13-26 15:10 | Claude (Claude Code) | The mentor profile's View screen built; next is stop 2, then Partner and Funder profiles. |
| 0.2 | 12-13-26 11:20 | Claude (Claude Code) | UI-31 finished on Analytics, My Email and Marketing Management; next step 1 is Doug's stop 3 look. |
| 0.1 | 12-13-26 00:10 | Claude (Claude Code) | First version, at the close of the session that built phase 6 and track B. |
