# 144 — The tester's sign-in: the test credential file and the sign-in script

Last Updated: 12-17-26 14:46 · Revision 0.2 — change log at the end.

## Where we stopped

- **Question last asked (TR-Q1, reframed 12-17-26 14:46 after Doug proposed a test sign-in built into the application):** does the test credential live outside the application (a credential file and a sign-in script) or inside it (a test sign-in on the Association's system that takes a short-lived key in place of a password)?
- **Decided:** nothing yet.
- **Open:** TR-Q1; then which browser the tester works in (Playwright, separate Chrome profiles, or Doug's Chrome); where the credential lives and who writes it; the accounts the training guide does not name.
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
8. The application cannot act as a member without that member's CRM token, and the only way it gets one is EspoCRM's `App/user` with the member's user name and password. Every page then reads and writes as that token. **Verified:** read `assignments/auth.py` (`authenticate`, `_SESSION_FIELDS` holds `token`), 12-17-26. A sign-in that skips the password in the application must therefore still hold the password, or another way to obtain a CRM token, on the server. Whether EspoCRM lets an administrator mint a token for another user through its API is **inferred not available, not checked**.
9. Existing credential files (`~/.config/cbm-bma/bma.env`) are read by scripts, never by a session (`coordination/README.md`, rule 4).

## Options

### TR-Q1 — where the test credential lives

Two questions were folded together in the first asking: how the password reaches the application, and which browser the tester works in. Doug's option (12-17-26: "designed the login system to automatically authenticate test users on the association environment … or a daily / hourly token could be passed in as the password that would allow only named test users to bypass password entry") answers the first and leaves the second open.

- **Outside the application (credential file + sign-in script).** Nothing in the sign-in path changes. Benefit: no new way in exists on any system. Weakness: the saved sign-in a script produces is tied to a browser the script controls; a check made by clicking needs that browser connected to the tester.
- **Inside the application (test sign-in).** A switch, on only at the Association, lets a named non-administrator `@bma.test` account sign in through the ordinary form with a key that expires within the day or hour. The server holds the test passwords (encrypted System Settings secrets, written by Doug, never readable) and signs in to the CRM with them. Benefit: any browser, the ordinary form, no file on the tester's computer. Weakness: a password bypass in code that ships to every system, Cleveland's production included, held off only by a switch; the key still reaches the session that types it; it does not solve the one-sign-in-per-Chrome-profile problem.

## Rulings

None yet.

## Tasks for the coordinator

To be written when the design is finished.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-17-26 14:46 | Claude (Claude Code) | Doug's option of a test sign-in inside the application; TR-Q1 reframed as where the credential lives; fact 8, the CRM token needs the password. |
| 0.1 | 12-17-26 14:41 | Claude (Claude Code) | First version: the problem, the facts verified so far, the first question. |
