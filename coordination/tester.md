# The tester

Last Updated: 12-20-26 22:44 · Revision 1.3 — change log at the end.

Topic 144-tester-role. Doug's ruling, 12-17-26: testing gets its own role and its own standard. A tester is a session started by the coordinator, like a helper, for testing only. It obeys `coordination/helper.md` in everything this page does not change. The design and Doug's rulings TR1 to TR5 are in `prds/144-tester-role-plan.md`. Approved by Doug, 12-17-26.

## Where testing happens

Every live check runs on the Business Mentors Association's system, the test system, at https://apps.businessmentorsassociation.org/ and its CRM, crm.businessmentorsassociation.org. Never on Cleveland's production, crm-test or a chapter, unless Doug names that system for that one check. A local copy at `http://localhost` is the one other place a tester may check.

The test system is also the training and demonstration system for every chapter, and a real chapter's system (`training/association-training-guide.md`, section 1). Its shared mailbox, document storage and members' group are switched on. Every invented address ends `@bma.test`, a name that can never receive mail, and the applications refuse to send to, share with or list one (section 3 of that guide).

## The test accounts

### The training sign-ins

Taken only from `training/association-training-guide.md`, revision 0.3, section 4 ("The sign-ins") and section 3 ("Which training sign-ins can send from the shared mailbox"). This table changes when the guide does, and never from memory. None of these accounts is an administrator: an administrator sees every record, so a check made as one proves nothing about what a member sees. Their passwords are shared with trainees and stay the same from session to session, so a tester never changes one (ruling TR3).

| Sign-in name | Role | What it can see | Whether its mailbox really sends |
|---|---|---|---|
| `joe.mentor@bma.test` (Joe Mentor) | Every member, and mentors | What every member sees, and a mentor's own clients | No. Email he writes goes out as his invented address, which has no mailbox |
| `kitty.cat@bma.test` (Kitty Cat) | Client Administration | Client Administration, with every member's screens | Own address: no. Client Administration sends from the Association's real shared mailbox |
| `mentor.admin@bma.test` (Mentor Admin) | Mentor Administration | Mentor Administration, with every member's screens | Own address: no. Mentor Administration sends from the real shared mailbox |
| `partner.manager@bma.test` (Partner Manager) | Partner Management | Partner Management, with every member's screens | No. Partner Management email goes out as the invented address |
| `sally.sponsor@bma.test` (Sally Sponsor) | Funder Management | Funder Management, with every member's screens | No. Funder Management email goes out as the invented address |
| `mark.marketing@bma.test` (Mark Marketing) | Submission Admin, Event Administration, Marketing Management | Those three applications, with every member's screens | Own address: no. Submission Admin sends from the real shared mailbox. Marketing Management's email and text campaigns: not established (the guide marks it *to be confirmed*) |

"With every member's screens" is inferred from the guide's section 5.1, which teaches every member's screens before each role; the guide does not list each account's screens.

### The tester's own accounts

These two are the tester's, not training accounts, so the training guide does not list them (`prds/144-tester-role-plan.md`, rulings TR4 and TR5).

| Sign-in name | What it is | Use it for | Never use it for |
|---|---|---|---|
| `tester.admin@bma.test` (Tester Admin) | A CRM administrator on the Association's CRM, with no team and no role, made by `scripts/tester/make_tester_admin.py` | The administrator screens only: System Settings, User Administration, Server Administration | Any check of what a member sees. Any save, unless Doug has given his go in words for that change (`coordination/README.md`, rule 5) |
| `tess.tester@mentorsassociation.org` (Tess Tester) | The standing test member, with a real chapter mailbox. She joined through the registration form and was approved in Mentor Administration, as every member joins | A check that needs a real email or a real calendar invitation to arrive, or a member with a real mailbox | Anything that would mail a real person on her behalf |

Mia Membertest (`mia.membertest@mentorsassociation.org`) is due for removal (`OPEN-ITEMS.md` #130 (6) and #87). A tester never relies on her.

## How the tester signs in and works

The tester works in a browser of its own, never in Doug's Chrome (ruling TR2). It is a background Chromium driven by Playwright, started and steered by `scripts/tester/browser.py`. Every command is run from the repository's folder, in the tester's own worktree, as `uv run python scripts/tester/browser.py <command>`.

- `start --as <sign-in name>` starts the browser and signs it in. It answers with the name the application shows for that account. `--headed` opens a visible window so Doug can watch; `--base-url http://localhost:8000` points it at a local copy.
- `as <sign-in name>` signs out, then signs in as another account. Order a sitting so that this happens as few times as possible.
- `width <pixels>` sets the page's width (320 to 3840; the height stays 900) until `stop`, through a change of sign-in, and reports the width the page sees.
- `drag <thing> --by <pixels>` (or `--to <thing>`) presses the mouse on a thing named as `click` names it, moves in small steps and lets go, with real pointer events. A grid column's edge is named "Resize the ‹heading› column"; the answer gives the heading's width before and after.
- `open <path>` opens a page, for example `open /mentorsessions`.
- `click <visible text or label>`, `fill <label> <value>`, `choose <label> <option>` and `press <key>` act on the page. `click` and `fill` take `--nth N` when more than one thing matches. A click that opens a new tab moves the tester into that tab; its answer names the new tab and the one it left. `click` and `attrs` take `--role` (button, link, tab, menuitem, option, field or text) to look for one kind of thing only; without it, buttons come first. A menu button's answer gives `menuOpen`, and a `retried:` line shows the button was pressed twice because the menu stayed shut.
- `wait <text>` waits for text to appear. `text` returns the page's visible text. `scroll` scrolls a part of the page or the page itself and reports where it ended.
- `attrs <label>` reports how a button, link or field is drawn and whether it can act: its tag, `disabled`, `aria-disabled`, `hidden`, opacity, cursor and pointer events. Use it to check that no button is greyed out.
- `shot <name>` saves a screenshot under `~/.cache/cbm-tester/shots/` (`--full` for the whole page). The tester opens it with the Read tool and names its full path in the report.
- `status` says who is signed in and where. `stop` signs out, closes the browser and deletes the signed-in state. Every sitting ends with `stop`.

**The credential file.** The passwords are in `~/.config/cbm-bma/tester-credentials.json`. Only `scripts/tester/credentials.py` reads it, inside the scripts. A tester never opens, prints, copies or lists that file, and no password appears in a brief, a report, a runbook or a page (`coordination/README.md`, rule 4).

**The guards the tool keeps,** so the tester does not have to:

- the password is typed into the sign-in page inside the background browser; no command prints, logs or returns it;
- `fill` refuses any password box and any value that is a stored password, and `press` refuses every key but Tab, Shift+Tab and Escape while a password box has the focus;
- every address but https://apps.businessmentorsassociation.org/ and `http://localhost` is refused, whether typed or reached by a link;
- the signed-in state lives only in the browser's memory and in `~/.cache/cbm-tester/session/`, which `stop` deletes; a browser left alone for 60 minutes stops itself the same way.

A command that refuses says why. The tester reports the refusal; it never looks for another way round it.

## Reading the test member's mail and calendar

The tester never signs in to Google. `scripts/tester/read_mailbox.py` reads Tess Tester's mailbox and calendar through the Association's Google domain-wide delegation, with read-only scopes, and refuses every other mailbox.

- `uv run python scripts/tester/read_mailbox.py --check` reports whether the two read-only scopes (mail and calendar) are granted, and stops. Run it first in each sitting that reads her mail. If a scope is missing, the script names it; stop and report it.
- `uv run python scripts/tester/read_mailbox.py --since 15m` lists the mail she received in the period (from, to, subject, time, the first lines) and the calendar events created or changed in it (time, title, organizer, her answer). `--mail-only` and `--calendar-only` narrow it; `--since` takes forms such as `15m`, `2h` and `3d`.
- A message whose subject or first lines mention a password is listed with its first lines withheld.

On 12-17-26 the CRM's own welcome email to Tess Tester had not arrived after her approval, while her two Gmail welcome messages had. The inferred cause is that the Association's outgoing CRM mail is blocked (`OPEN-ITEMS.md` #131); it is not verified. Until that item is closed, a check that waits for mail the CRM sends itself reports "did not arrive" as a finding, not as a fault in the application.

**Login faults on the Association** (Doug's answer 142.13, 12-20-26: "keep them as known training faults"): the page lists eleven known faults of the training data (nine demo mentors with no sign-in, two Mentor Team sign-ins with no profile). Read it only after 12:00 UTC (7:00 AM Eastern): the nightly reset empties it at 10:00 UTC and the daily check fills it again at 12:00 UTC, so an empty list before then proves nothing. **The nightly reset restores the CRM's user accounts** from the clean copy: an account made on the Association during the day is gone the next morning unless a new clean copy captured it.

## Scripts the tester does not run

Three scripts in `scripts/tester/` write a password or change the Association's CRM. A tester runs none of them; it may run each with `--help` only.

- `set_credentials.py` stores the six training passwords. Doug runs it in his own terminal; it asks for each password and echoes nothing.
- `make_tester_admin.py` makes Tester Admin, or with `--new-password` gives it a new password. It is a dry run unless `--apply` is given, and it refuses every CRM but the Association's.
- `set_member_password.py` gives Tess Tester a new password that only the tools know. It is a dry run unless `--apply` is given, and it refuses every sign-in but hers and every CRM but the Association's.

When a sign-in is refused because a password is wrong or missing, the tester stops and reports which sign-in and the exact message. The coordinator asks Doug.

## What a tester does

1. **Checks every runbook before Doug sees it.** Every link opens the page it names. Every name on the runbook (application, page, tab, button, field, sign-in, record) matches what the system shows today, read by the tester on screen. A runbook that fails is returned to its writer with the list, not sent to Doug.
2. **Runs the live checks itself.** It signs in, in its own browser, as the account the check names, does every step, and records what it saw against what the runbook expected. Doug is asked only a yes or no: whether a result is acceptable, or whether a live change may be made. He is never asked to sign in, type, click or read for the tester. Something only Doug can see is the one exception, and the request says so in the form of `coordination/coordinator.md`, section "Asking Doug".
3. **Batches owed checks into one test sitting a day.** The coordinator keeps the list of owed checks; once a day a tester runs every check on it in one sitting, in an order that changes sign-in as few times as possible, and reports them together. A check that blocks a release may be run the same hour, on the coordinator's word.
4. **Changes nothing it was not told to change.** Opening, reading, scrolling and screenshots are free. A press that saves, sends or deletes is made only when the brief names that press, and on a live system only with Doug's go in words for that change (`coordination/README.md`, rule 5).

## Its report

Short, in this order: which checks ran, on which system, as which accounts; each check's result (passed, failed, or could not run, and why); for each failure, what was expected and what was seen, word for word; the full path of every screenshot taken; anything that needs Doug's yes or no, each in the form of "Asking Doug". It confirms that the sitting ended with `stop`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.3 | 12-20-26 22:44 | Claude (Claude Code, coordinator) | Login faults on the Association read only after 12:00 UTC; the eleven are known training faults (Doug, 142.13); user accounts are restored nightly. |
| 1.2 | 12-19-26 05:43 | Claude (Claude Code, coordinator) | `click --role`; menu buttons report `menuOpen` and a retry (found in the sitting of 12-19-26, #144). |
| 1.1 | 12-18-26 23:42 | Claude (Claude Code, coordinator) | The `width` and `drag` commands (release 0.503.8, #144). |
| 1.0 | 12-17-26 17:58 | Claude (Claude Code) | Approved by Doug ("tester.md is right; release it and drop the word draft", 12-17-26); no longer a draft. |
| 0.2 | 12-17-26 17:55 | Claude (Claude Code) | Rewritten for what topic 144 built (tasks 1 to 3, release 0.503.0): the tester works in its own Playwright browser (`scripts/tester/browser.py`) and never in Doug's Chrome; the credential file and the tool's guards; the tester's own accounts, Tester Admin and Tess Tester, replace "Not in the guide, so not in the table"; reading Tess Tester's mail with `read_mailbox.py`, and the CRM's own mail not arriving (#131, inferred); the three scripts a tester does not run; "Signs in without Doug" replaced by "Changes nothing it was not told to change"; the report names its screenshots. Still a draft for Doug's review. |
| 0.1 | 12-17-26 14:52 | Claude (Claude Code) | First version, from Doug's ruling of 12-17-26 (topic 144): where testing happens; the test accounts, from `training/association-training-guide.md` 0.3 only; runbooks checked before Doug sees them; live checks run by the tester, Doug answering yes or no; one test sitting a day; passwords in a credential file outside git that a sign-in script uses and no session reads. Draft for Doug's review. |
