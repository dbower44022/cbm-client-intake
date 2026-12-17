# 144 — The tester's sign-in: the test credential file and the sign-in script

Last Updated: 12-17-26 15:07 · Revision 0.6 — change log at the end.

## Where we stopped

- **Question last asked (TR-Q5):** which member with a real mailbox the tester uses for checks that need a real email or calendar invitation, and how the tester reads that mailbox.
- **Decided:** TR1 credential outside the application; TR2 a Playwright browser of the tester's own; TR3 the training sign-ins; TR4 an administrator account of the tester's own, made by script.
- **Open:** TR-Q5. After it: the remaining choices are routine and will be decided and announced (file location and format, saved-state lifetime, the tool's commands).
- **Next question:** TR-Q5, awaiting Doug's answer.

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
9. Only one Chrome is connected to the Claude in Chrome extension today ("Browser 1", Linux, in use). **Verified:** `list_connected_browsers`, 12-17-26 14:48. The extension's own rule for its tools: when several browsers are connected, the session must ask the user which to use and must never pick one itself. **Verified:** read the tool's description, 12-17-26. A tester switching between several connected Chrome profiles would therefore need Doug's choice in each session.
10. Playwright is not installed in this repository's environment nor in the system Python; only its browser builds are cached (from another project). **Verified:** import attempted, 12-17-26 14:48. Using it means adding it as a development dependency (`pyproject.toml`, `uv.lock`, the coordinator's files) or a separate tool environment.
11. The training sign-ins' passwords are given to trainees by an administrator, "stay the same from session to session", and survive a restore as part of the baseline (`training/association-training-guide.md`, lines 126 and 1020). `scripts/sandbox/training_logins.py --apply` creates a sign-in with no password; `--set-passwords` asks for each at the keyboard, echoes nothing and writes nothing down. **Verified:** read both files, 12-17-26 14:50. A tester may therefore not change a training sign-in's password.
12. The Association's CRM holds three administrator sign-ins, all made before the 12-06-26 capture (`prds/142-association-baseline-plan.md`, fact 24, read live 12-16-26). One is `crm.config`, whose password is in `~/.config/cbm-bma/bma.env` and which deployment scripts use (`OPEN-ITEMS.md` #87). The only member with a real mailbox used in testing, Mia Membertest, is a test person due for removal (`OPEN-ITEMS.md` #130 (6), #87). **Verified** by reading those files, 12-17-26 14:54.
13. The application reads any mailbox on its domain through Google domain-wide delegation with the `gmail.readonly` scope, impersonating that mailbox as the subject (`core/gmail.py`). **Verified:** read the module, 12-17-26 15:06. That the Association's delegation grants `gmail.readonly` and the calendar read scope is **inferred** from `OPEN-ITEMS.md` #118 ("all 7 scopes granted"), not read.
14. Existing credential files (`~/.config/cbm-bma/bma.env`) are read by scripts, never by a session (`coordination/README.md`, rule 4).

## Options

### TR-Q1 — where the test credential lives

Two questions were folded together in the first asking: how the password reaches the application, and which browser the tester works in. Doug's option (12-17-26: "designed the login system to automatically authenticate test users on the association environment … or a daily / hourly token could be passed in as the password that would allow only named test users to bypass password entry") answers the first and leaves the second open.

- **Outside the application (credential file + sign-in script).** Nothing in the sign-in path changes. Benefit: no new way in exists on any system. Weakness: the saved sign-in a script produces is tied to a browser the script controls; a check made by clicking needs that browser connected to the tester.
- **Inside the application (test sign-in).** A switch, on only at the Association, lets a named non-administrator `@bma.test` account sign in through the ordinary form with a key that expires within the day or hour. The server holds the test passwords (encrypted System Settings secrets, written by Doug, never readable) and signs in to the CRM with them. Benefit: any browser, the ordinary form, no file on the tester's computer. Weakness: a password bypass in code that ships to every system, Cleveland's production included, held off only by a switch; the key still reaches the session that types it; it does not solve the one-sign-in-per-Chrome-profile problem.

## Rulings

- **TR1 (12-17-26).** The test credential lives outside the application: a credential file and a sign-in script; the sign-in code is not changed. Doug chose Option 1 ("1") over a test sign-in inside the application, for the reason that a password bypass would ship to every system behind only a switch.
- **TR2 (12-17-26).** The tester works in a browser of its own, driven through Playwright: the sign-in script signs a Chromium browser in as the named account and saves that state outside git and Dropbox; the tester acts one step at a time (open, click, fill, screenshot). Doug's words: "A, the Playwright browser of its own". Chosen over Chrome profiles connected to the extension (Doug would choose the browser in every session) and over Doug's own Chrome.
- **TR3 (12-17-26).** The tester signs in as the training sign-ins named in `training/association-training-guide.md` (Joe Mentor, Kitty Cat, Mentor Admin, Partner Manager, Sally Sponsor, Mark Marketing). Doug puts their existing passwords into the credential file once, through a script that asks for each and echoes nothing; the tester never changes a training password. Doug's words: "1". Chosen over accounts of the tester's own, which own no training data.
- **TR4 (12-17-26).** The tester has an administrator account of its own on the Association's CRM (for example `tester.admin@bma.test`), made by a script in the repository that refuses every other CRM, generates the password and writes it straight into the credential file, so nobody sees or types it. Rule 5 (Doug's go in words for any live change) still binds every check made as it. Doug's words: "2". Chosen over no administrator checks by the tester and over reusing `crm.config`.

## Tasks for the coordinator

To be written when the design is finished.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.6 | 12-17-26 15:07 | Claude (Claude Code) | Ruling TR4; fact 13 (mailbox reading by delegation); next question TR-Q5. |
| 0.5 | 12-17-26 14:55 | Claude (Claude Code) | Ruling TR3; fact 12 (the administrator sign-ins; Mia Membertest due for removal); next question TR-Q4. |
| 0.4 | 12-17-26 14:51 | Claude (Claude Code) | Ruling TR2; fact 11 (training passwords are shared with trainees and fixed); next question TR-Q3. |
| 0.3 | 12-17-26 14:48 | Claude (Claude Code) | Ruling TR1; facts 9 and 10 (one connected Chrome and the extension's rule on choosing browsers; Playwright not installed); next question TR-Q2. |
| 0.2 | 12-17-26 14:46 | Claude (Claude Code) | Doug's option of a test sign-in inside the application; TR-Q1 reframed as where the credential lives; fact 8, the CRM token needs the password. |
| 0.1 | 12-17-26 14:41 | Claude (Claude Code) | First version: the problem, the facts verified so far, the first question. |
