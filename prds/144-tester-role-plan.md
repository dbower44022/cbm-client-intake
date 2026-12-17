# 144 — The tester's sign-in: the test credential file and the sign-in script

Last Updated: 12-17-26 15:09 · Revision 1.0 — change log at the end.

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
14. `POST /api/portal/logout` clears the application's session cookie only; it does not end the CRM token. **Verified:** read `portal/router.py`, 12-17-26 15:08.
15. `~/.config` and `~/.cache` are ordinary folders in Doug's home folder, not inside Dropbox. **Verified:** `readlink -f`, 12-17-26 15:08. The repository's development tools are the `dev` group in `pyproject.toml` (pytest and its plugins today). **Verified:** read it.
16. Existing credential files (`~/.config/cbm-bma/bma.env`) are read by scripts, never by a session (`coordination/README.md`, rule 4).

## Options considered

- **TR-Q1, where the credential lives.** Outside the application (a credential file and a sign-in script), or inside it: Doug's own proposal, a test sign-in at the Association that takes a daily or hourly key in place of a password. Inside: any browser and the ordinary form, but a password bypass in code that ships to every system behind only a switch, the server still holding the passwords (fact 8), and the key still passing through a session. Ruled outside (TR1).
- **TR-Q2, which browser.** (A) a Playwright browser of the tester's own; (B) one Chrome profile per account connected to the Claude in Chrome extension, which needs Doug to choose the browser in every session (fact 9); (C) Doug's own Chrome, which signs him out and covers his pages (fact 4). Ruled A (TR2).
- **TR-Q3, which accounts.** The training sign-ins (what a trainee and a runbook meet; Doug types six passwords once) or accounts of the tester's own (nobody types a password, but they own no training data and drift from the training sign-ins' teams). Ruled the training sign-ins (TR3).
- **TR-Q4, an administrator.** None (Doug keeps every administrator check); an administrator account of the tester's own made by script; or `crm.config` (a deployment password copied into a second file). Ruled the tester's own (TR4).
- **TR-Q5, a real mailbox.** A standing test member read by delegation; no standing member (checks go to Doug); or keeping Mia Membertest (made by a removed screen, due for removal). Ruled the standing member (TR5).

## Rulings

- **TR1 (12-17-26).** The test credential lives outside the application: a credential file and a sign-in script; the sign-in code is not changed. Doug chose Option 1 ("1") over a test sign-in inside the application, for the reason that a password bypass would ship to every system behind only a switch.
- **TR2 (12-17-26).** The tester works in a browser of its own, driven through Playwright: the sign-in script signs a Chromium browser in as the named account and saves that state outside git and Dropbox; the tester acts one step at a time (open, click, fill, screenshot). Doug's words: "A, the Playwright browser of its own". Chosen over Chrome profiles connected to the extension (Doug would choose the browser in every session) and over Doug's own Chrome.
- **TR3 (12-17-26).** The tester signs in as the training sign-ins named in `training/association-training-guide.md` (Joe Mentor, Kitty Cat, Mentor Admin, Partner Manager, Sally Sponsor, Mark Marketing). Doug puts their existing passwords into the credential file once, through a script that asks for each and echoes nothing; the tester never changes a training password. Doug's words: "1". Chosen over accounts of the tester's own, which own no training data.
- **TR4 (12-17-26).** The tester has an administrator account of its own on the Association's CRM (for example `tester.admin@bma.test`), made by a script in the repository that refuses every other CRM, generates the password and writes it straight into the credential file, so nobody sees or types it. Rule 5 (Doug's go in words for any live change) still binds every check made as it. Doug's words: "2". Chosen over no administrator checks by the tester and over reusing `crm.config`.
- **TR5 (12-17-26).** A standing test member with a real `@mentorsassociation.org` mailbox, who joins as every member does (the registration form, review, provisioning). The tester never signs in to Google: a read-only script reads that one mailbox and its calendar through the Association's domain-wide delegation. Mia Membertest is removed as `OPEN-ITEMS.md` #130 (6) and #87 already plan. Doug's words: "1". Chosen over sending such checks to Doug and over keeping Mia Membertest.

## The chosen design

### The credential file

- **Where:** `~/.config/cbm-bma/tester-credentials.json`, mode 600, in a folder outside git and Dropbox (fact 15). `coordination/README.md` rule 4 already forbids any session to read or print anything under `~/.config/cbm-*`, so no new rule is needed.
- **Format:** one JSON object, sign-in name to password, for example `{"joe.mentor@bma.test": "…"}`. Nothing else is in it.
- **Who writes it:**
  - the six training passwords: Doug, once, by running `scripts/tester/set_credentials.py` in his own terminal. It asks for each password and echoes nothing. It tries each one against `POST /api/portal/login` and reports only "accepted" or "refused" per sign-in. It writes the file and prints no password (TR3);
  - the tester's administrator and the test member: the scripts that make or set them generate the password and write it straight in (TR4, TR5).
- **Who reads it:** only `scripts/tester/credentials.py`, which those scripts and the browser tool import. No command prints, logs or returns a password. A test checks this with a fake file.

### The tester's browser tool, `scripts/tester/browser.py` (TR2)

- `start --as <sign-in>` starts a background Chromium driven by Playwright, headless by default (`--headed` lets Doug watch). It reads the password through `credentials.py`, signs in through the ordinary sign-in page, and reports only the name the application shows for the account.
- The steps, each one command talking to that background browser over a local socket: `open <path>`, `click <visible text or label>`, `fill <label> <value>`, `choose <label> <option>`, `text` (the page's visible text), `shot` (a screenshot to `~/.cache/cbm-tester/shots/`, which the tester opens with the Read tool), `as <sign-in>` (sign out, then sign in as another account), and `stop`.
- **Guards:**
  - `fill` refuses any password box, so a session cannot type a password even by mistake;
  - the tool refuses every address except `https://apps.businessmentorsassociation.org/` and `http://localhost` (a local copy);
  - the signed-in state lives only in the background browser's memory and a mode-600 folder under `~/.cache/cbm-tester/`, which `stop` deletes. A sign-in therefore lasts one test sitting, not Starlette's 14 days (fact 2).
- **Playwright** joins the `dev` group in `pyproject.toml`, and its Chromium is installed with `uv run playwright install chromium`. Both files are the coordinator's (README rule 3).

### The tester's administrator (TR4)

`scripts/tester/make_tester_admin.py`, on the pattern of `scripts/rehearsal/apply_api_half.py`:
- it is a dry run unless `--apply` is given;
- it uses the CRM administrator's sign-in from `~/.config/cbm-bma/bma.env` (`--env-file`) and refuses every CRM except `crm.businessmentorsassociation.org`;
- it creates one Admin user, `tester.admin@bma.test`, named "Tester Admin", generates its password, sets it, writes it into the credential file and never prints it;
- run again, it changes nothing except, with `--new-password`, the password.
The application's `bma.test` guard keeps the account from ever being sent mail.

### The test member (TR5)

- **Joining.** The test member, "Tess Tester", is the chapter mailbox `tess.tester@mentorsassociation.org`. The name is a placeholder Doug may change. She joins through the Association's registration form, which the tester may fill in with Doug's go, with the personal email `tess.tester@example.com` (a public form refuses `.test`). Mentor Administration then reviews and approves her, which makes the mailbox and the CRM sign-in.
- **The approval is Doug's.** Provisioning shows a temporary password on screen, and a tester's screenshot would capture it. Doug therefore does this one approval himself, in Mentor Administration, and closes the pop-up.
- **Her application password.** `scripts/tester/set_member_password.py` (dry run by default; Association only; refuses any sign-in but the test member's) generates a password, sets it on her CRM sign-in, and writes it into the credential file. The temporary password Doug saw is then dead.
- **Reading her mail and calendar.** `scripts/tester/read_mailbox.py` lists the test member's mail (from, to, subject, time, the first lines) and her calendar events for a period, such as `--since 2h`. It uses the Association's Google key, `~/.config/cbm-bma/google-key.json`, with the read-only mail and calendar scopes. It refuses every mailbox except the test member's, so it can never read a real person's mail. Before it is relied on, it checks that the delegation grants those two scopes (fact 13 is inferred).
- **Her licence.** She holds one Google Workspace licence for good. Its cost under the Association's plan has not been checked.

### What the tester's standard says

`coordination/tester.md`:
- its section "Signs in without Doug" describes the tool, the credential file and the guards;
- its account table gains "Tester Admin" (administrator; to be used only for the administrator screens, and rule 5 binds every change) and "Tess Tester" (a member with a real mailbox, read by `read_mailbox.py`);
- its line "Not in the guide, so not in the table" is replaced.
`training/association-training-guide.md` is not changed: these two are the tester's accounts, not training accounts.

## Deliberately left out

- Any change to the application's sign-in (TR1).
- Checks that use the Claude in Chrome extension or any Chrome profile (TR2). That stays possible later without touching the credential file.
- A Google sign-in for the test member; nothing signs in to Google.
- Removing Mia Membertest. That remains `OPEN-ITEMS.md` #130 (6) and #87; this plan only stops anything from relying on her.
- Checks on any system but the Association's or a local copy.

## Tasks for the coordinator

1. **Name:** `browser` → branch `feat/144-tester-role-browser`.
   - **What it delivers:** a tester signs in as any of the six training sign-ins and works through a page by commands and screenshots, without Doug. Doug stores the six passwords once, through a script that shows nothing.
   - **Touches:**
     - new `scripts/tester/__init__.py`, `scripts/tester/credentials.py`, `scripts/tester/browser.py` and `scripts/tester/set_credentials.py`;
     - new `tests/test_tester_tools.py`;
     - `pyproject.toml` and `uv.lock` (Playwright in the `dev` group; the coordinator's files).
   - **Depends on:** nothing.
   - **Switch:** none. These are tools run on Doug's desktop computer, not part of the application. Nothing the deployed systems run imports them. Switched off by not running them; removed by deleting `scripts/tester/` and the credential file.
   - **Changes to a chapter's system:** none. Signing in as a training sign-in changes nothing.
   - **Checks:**
     - tests: no command prints, logs or returns a password (fake credential file); `fill` refuses a password box; any address but the Association's or localhost is refused; a missing or mode-wrong credential file is refused with a message naming the fix; `stop` leaves no state behind;
     - live, at the Association: signed in as Joe Mentor, the home page names Joe Mentor and Client Management lists his engagements; `as kitty.cat@bma.test` then opens Client Administration; `stop` leaves `~/.cache/cbm-tester/` empty of signed-in state.
   - **Stop for Doug:** he runs `set_credentials.py` in his own terminal (step-by-step instructions given in chat; fewer than four steps), then reviews the live check's report and screenshots.
2. **Name:** `admin` → branch `feat/144-tester-role-admin`.
   - **What it delivers:** the tester checks System Settings, User Administration and Server Administration at the Association as its own administrator, without Doug.
   - **Touches:**
     - new `scripts/tester/make_tester_admin.py`;
     - new `tests/test_tester_admin.py`.
   - **Depends on:** 1 (`credentials.py`). It does not change `credentials.py`, so it may run beside task 3.
   - **Switch:** none, as task 1. Undone by deactivating the account in User Administration and deleting its line from the credential file.
   - **Changes to a chapter's system:** one Admin user, `tester.admin@bma.test`, on the Association's CRM. The dry run's output is the plan; Doug's go is needed before `--apply`.
   - **Checks:**
     - tests: every CRM but the Association's is refused; the dry run writes nothing; no password is printed; a rerun changes nothing;
     - live: signed in as Tester Admin, System Settings opens and shows its tabs (nothing saved), and User Administration lists `tester.admin@bma.test` as Active and Admin.
   - **Stop for Doug:** his go for `--apply` after reading the dry run.
3. **Name:** `mailbox` → branch `feat/144-tester-role-mailbox`.
   - **What it delivers:** checks that need a real email or calendar invitation run without Doug. The tester reads what reached the test member.
   - **Touches:**
     - new `scripts/tester/set_member_password.py` and `scripts/tester/read_mailbox.py`;
     - new `tests/test_tester_mailbox.py`.
   - **Depends on:** 1. It may run beside task 2.
   - **Switch:** none, as task 1. Undone by deleting the member's line from the credential file. Removing the member herself is a member removal, done by the usual means, with Doug's go.
   - **Changes to a chapter's system, each with Doug's go, one at a time:**
     - the registration form submitted for Tess Tester at the Association;
     - her approval in Mentor Administration, done by Doug himself (fact: provisioning shows a temporary password), which makes her mailbox, with one Google Workspace licence, and her CRM sign-in;
     - her CRM password replaced by `set_member_password.py` (dry run first).
   - **Checks:**
     - tests: the read script refuses every mailbox but the test member's; the password script refuses every sign-in but hers and every CRM but the Association's; no password is printed;
     - live: `read_mailbox.py` first reports whether the read-only mail and calendar scopes are granted. If not, it stops and names the missing scope for Doug. Then, signed in as Mentor Admin, an email sent from Mentor Administration to Tess Tester is listed by `read_mailbox.py --since 15m` with its subject, and the tester signs in as Tess Tester and sees her home page.
   - **Stop for Doug:**
     - his go for the registration;
     - his own approval in Mentor Administration (instructions given as a runbook page);
     - his go for the password script;
     - a review of the live check's report.
4. **Name:** `standard` → branch `feat/144-tester-role-standard`.
   - **What it delivers:** `coordination/tester.md` tells a tester how it signs in and which accounts exist, and the "Not in the guide" gap is closed.
   - **Touches:** `coordination/tester.md` only. It is committed for the first time by this task, from the draft at `/home/doug/Dropbox/Projects/cbm-client-intake/coordination/tester.md` (revision 0.1, not on `main`).
   - **Depends on:** 1, 2 and 3, so that it describes what exists.
   - **Switch:** none, a document.
   - **Changes to a chapter's system:** none.
   - **Checks:**
     - the commands and file names in the page match `scripts/tester/` as built;
     - the page names no password and no value from the credential file.
   - **Stop for Doug:** he reviews `coordination/tester.md`, since it is a draft for his review.

**Check of this section** (12-17-26 15:09):
- every ruling is carried: TR1 by tasks 1 to 3 (no application change), TR2 by 1, TR3 by 1, TR4 by 2, TR5 by 3;
- tasks 2 and 3 may run side by side and touch different files; task 1 alone touches `credentials.py` and the coordinator's `pyproject.toml` and `uv.lock`;
- every change to a chapter's system is named (tasks 2 and 3);
- every task says how it is switched off;
- task 1 can be built from its entry and "The chosen design".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-17-26 15:09 | Claude (Claude Code) | Ruling TR5; facts 14 and 15; the options considered, the chosen design, what is left out and the tasks for the coordinator. "Where we stopped" removed: the design is finished. |
| 0.6 | 12-17-26 15:07 | Claude (Claude Code) | Ruling TR4; fact 13 (mailbox reading by delegation); next question TR-Q5. |
| 0.5 | 12-17-26 14:55 | Claude (Claude Code) | Ruling TR3; fact 12 (the administrator sign-ins; Mia Membertest due for removal); next question TR-Q4. |
| 0.4 | 12-17-26 14:51 | Claude (Claude Code) | Ruling TR2; fact 11 (training passwords are shared with trainees and fixed); next question TR-Q3. |
| 0.3 | 12-17-26 14:48 | Claude (Claude Code) | Ruling TR1; facts 9 and 10 (one connected Chrome and the extension's rule on choosing browsers; Playwright not installed); next question TR-Q2. |
| 0.2 | 12-17-26 14:46 | Claude (Claude Code) | Doug's option of a test sign-in inside the application; TR-Q1 reframed as where the credential lives; fact 8, the CRM token needs the password. |
| 0.1 | 12-17-26 14:41 | Claude (Claude Code) | First version: the problem, the facts verified so far, the first question. |
