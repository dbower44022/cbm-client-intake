# Resume prompt: the Overdue reminder — row limit, then production's switch

Last Updated: 12-08-26 01:31 · Revision 0.2

**Done 12-08-26.** The row limit was built as v0.408.0 and passed on the Association. Production's switch is held until the new home page is fully tested (Doug); see `OPEN-ITEMS.md` #109. Do not resume from this prompt.

Operating mode: DETAIL.

## Where things stand

- **v0.402.0, the Overdue reminder, is pushed and live everywhere main deploys, switched off** (`HOME_OVERDUE_SESSIONS`). A session still marked Scheduled after its end time (an hour after its start when it has none) is listed under Reminders with an amber Overdue chip, after No contact and before Notes, with no look-back limit, on the client, partner and funder records the member manages or co-manages. Doug's four answers 12-07-26, all B. Code: `portal/needs.overdue_items`, `portal/router._needs_overdue`.
- **Stop 3 passed on the Association 12-07-26** (Doug, as Joe Mentor; runbook `prompts/overdue-reminder-live-check-runbook.html`, https://claude.ai/artifact/76fumwFZ1qHNfzweu8MhNk). The switch is on there.
- **Production is not switched on.** `scripts/count_overdue_sessions.py` read 97 overdue sessions there (12-08-26 04:16 UTC); the longest list is Robert Fedor's, 27 rows. Doug's decision 12-07-26: limit the Reminders panel's rows before switching production on.
- What else is owed: `OPEN-ITEMS.md` #109.

## The row limit — decided, plan awaiting Doug's approval

Doug chose **C** (12-07-26): a limit per kind, with a "Show more" button for each kind that overflows. Claude decided the details below and announced them; Doug's reply was to close the session, so **ask him to approve the plan before building**.

- 3 rows per kind for No contact, Overdue, Notes, Email, Summary and New. Staff and Course rows are not limited (each is a different queue or course, already two to a line).
- Under the third row of a kind, a real button (never a link): *Show 24 more overdue sessions*; pressed, the rest of that kind opens in place and the button reads *Show fewer*. Words per kind: clients with no contact, overdue sessions, sessions without notes, emails waiting for a reply, meeting summaries to review, newly assigned clients.
- Not remembered: every page load starts closed.
- The greeting's count and the panel's count stay the full totals.
- Page only: `portal/frontend/home.js` (`fillNeeds`, `needRow`) and its stylesheet; no server change, no switch.

**Plan, one stop:** (1) build the limit and button, a test (`tests/test_home_needs.py` holds the page's source checks), the changelog; commit locally with `git commit -m … -- <paths>` (the index is shared with other sessions); (2) stop 1: Doug reviews; (3) after his push, he checks it on the Association as Joe Mentor (`joe.mentor@bma.test`), whose eight Overdue rows become 3 plus *Show 5 more overdue sessions*; then he decides production's switch.

## Read first

- `OPEN-ITEMS.md` #109.
- `portal/frontend/home.js`, the Reminders section (`needRow`, `fillNeeds`).
- `frontend/shared/panel.css` (the panel standard) and the memory notes on buttons (never disabled, never styled as links).
