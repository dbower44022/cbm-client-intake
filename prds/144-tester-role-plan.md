# 144 — The tester's sign-in: the test credential file and the sign-in script

Last Updated: 12-17-26 14:41 · Revision 0.1 — change log at the end.

## Where we stopped

- **Question last asked (TR-Q1):** how a tester's browser is signed in as a named test account without the password passing through a session.
- **Decided:** nothing yet.
- **Open:** TR-Q1; where the credential file lives and who writes it; whether the tester keeps using Doug's Chrome; the accounts the training guide does not name.
- **Next question:** TR-Q1, awaiting Doug's answer.

## The problem, in Doug's words (12-17-26)

"Testing gets its own role and standard. … test passwords live in a credential file outside git that a sign-in script uses, so the tester signs in without Doug and no session ever reads the file."

## The facts

1. The applications' sign-in is `POST /api/portal/login` with a user name and password; on success the server sets a signed session cookie, `cbm_assign_session`, holding the member's CRM token. **Verified:** read `portal/router.py` (`login`) and `core/app.py` (SessionMiddleware, `session_cookie="cbm_assign_session"`), 12-17-26.
2. That cookie sets no `max_age`, so it lasts Starlette's default of 14 days; membership is re-read from the CRM on each session restore. **Verified** for the missing `max_age` (read `core/app.py`); the 14-day default is Starlette's documented default, **inferred, not tried**.
3. Today a live check runs in Doug's own Chrome through the Claude in Chrome extension; one Chrome profile holds one sign-in for all its tabs, so each change of test account is a hand sign-in by Doug. **Verified** by the kickoff session, 12-17-26 (topic 140 needed three).
4. `SIGNIN_GUARD` (`core/signin_guard.py`) covers an open page with a pop-up when the browser's sign-in changes in another tab. **Verified:** read the module, 12-17-26. A tester that changes the sign-in in Doug's Chrome would therefore cover Doug's own open pages.
5. Google Chrome is installed (`/usr/bin/google-chrome`), and Playwright's Chromium builds are cached in `~/.cache/ms-playwright` (builds 1208 and 1228). **Verified** by listing, 12-17-26. Whether this repository's environment can import Playwright is **not checked**.
6. The Claude in Chrome extension offers tools to list, select and switch connected browsers. Whether two Chrome profiles on one computer can each be connected and switched between is **inferred from the tool names, not tried**.
7. Training passwords are set by `scripts/sandbox/training_logins.py --set-passwords` at the keyboard and kept in Doug's password vault. **Verified** by the kickoff session (read its header).
8. Existing credential files (`~/.config/cbm-bma/bma.env`) are read by scripts, never by a session (`coordination/README.md`, rule 4).

## Options

### TR-Q1 — how the tester's browser is signed in

To be written after Doug's ruling.

## Rulings

None yet.

## Tasks for the coordinator

To be written when the design is finished.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-17-26 14:41 | Claude (Claude Code) | First version: the problem, the facts verified so far, the first question. |
