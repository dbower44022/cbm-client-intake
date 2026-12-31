# 130 — Scripts for the accounts that are not members

Last Updated: 12-22-26 09:57 · Revision 0.3 — change log at the end.

## Why this exists

Doug ruled on 12-14-26 that no account is ever made by hand: system accounts "should be part of a deployment script, or update process. It should NEVER be done by hand in the CRM." On 12-17-26 he ruled, from Your list: "script the system and test accounts (crm.config, administrators, the per-team test users) now; staff and managers come through the registration form, after a design session gives it a path for members who do not mentor."

This file is the task list for the first half of that ruling. The second half, staff and managers, is a design session (`coordination/kickoff/130-member-registration.md`). No design session was needed here: the ruling names the accounts, and the patterns exist.

## What the deployment guide still makes by hand, and what this list covers

Read on 12-18-26 from the guide's source, `prds/chapter-network/deployment-guide/steps/` (rendered by `scripts/render_deployment_guide.py`):

- **The configuration administrator `crm.config`.** Not in the guide at all. It is the administrator sign-in the admin scripts use on the Association's CRM (`scripts/apply_plan.sh`, chapter `bma`), and it was made by hand; a CRM restore removed it on 12-06-26 and every admin script stopped signing in (`SANDBOX-RESET.md`). **Covered: task 2.**
- **The chapter's technical person's administrator account**, step 14.3 in `stage-14.yaml`: "create one the same way as the staff accounts in step 14.2 … and set Type to Admin". Step 2.4 (`stage-02.yaml`) also lists the Association's own support administrator, "created in steps 9.3 and 9.7". **Covered: task 3.**
- **The per-team test users**, step 17.1 in `stage-17.yaml`: six Regular users made in the CRM's Users screen with a password kept in the vault, and a seventh, the Mentor Team test user, made through Mentor Administration's Add a member, which was removed in v0.471.0, so step 17.1 cannot be done as written. Step 17.9 sets the seven inactive by hand. **Covered: task 4.**
- **Staff accounts and partner or funder managers**, steps 14.1, 14.2 and 14.4. **Not covered**: they wait for the design session.
- **The CRM's first administrator `admin`** is made by the CRM's installer inside CRMBuilder's deploy wizard (step 9.3), not in the Users screen. Not covered; nothing to script here.

Already scripted, and the patterns every task below follows: `scripts/rehearsal/apply_api_half.py` (a chapter's API user `customapps` and its provisioning administrator `SHORT-LABEL.provision`, with minted secrets appended to the chapter's credential file), `scripts/migrate_training_help_user.py` (`traininghelp`), `scripts/tester/make_tester_admin.py` (`tester.admin@bma.test`, the password written straight to the test credential file and never shown) and `scripts/sandbox/training_logins.py` (sign-ins made with no password; passwords set at the keyboard by the person who keeps them). `scripts/rehearsal/stage4_users.py` made Lakeside's seven per-team test users, the Mentor Team one with its Contact and mentor profile; it is a throwaway with Lakeside's names written in.

## Rules every task keeps

- Dry run by default; `--apply` writes. The dry run's output is the plan, and Doug's go in words is needed for each chapter's `--apply`, one chapter at a time (README rule 5). The Association's system goes first.
- The administrator credential is read from the chapter's credential file (`~/.config/cbm-SHORT-LABEL/SHORT-LABEL.env`) by the script itself, with a parser; never sourced by a shell, never printed.
- A password the script mints is written straight into a credential file and never printed, logged or returned. A password a person will use is never minted: the account is made without one and the person sets their own.
- Run again, a script changes nothing. An existing account that differs from the wanted one is reported and left as it is.
- Exit codes as `make_tester_admin.py`: 0 nothing to do or done; 1 the dry run found work, or an account differs; 2 refused or failed; 3 the CRM could not be reached.
- A script refuses crm-test (never upgraded, to be shut down) and any CRM address that does not match the chapter values file it was given.

## Tasks for the coordinator

1. **Name:** `common` → branch `feat/130-account-scripts-common`.
   - **What it delivers:** the shared pieces the three account scripts use, so each script is short and they cannot drift: read a chapter's values file and credential file, refuse a CRM address that does not match, sign in as the administrator, find-or-report a user by user name, mint a password and append it to a credential file without showing it, print a dry-run plan one line per change, and the exit codes.
   - **Touches:**
     - new `scripts/accounts/__init__.py` and `scripts/accounts/common.py`;
     - new `tests/test_account_scripts.py`.
   - **Depends on:** nothing.
   - **Switch:** none. Tools run on Doug's desktop computer; nothing the deployed systems run imports them.
   - **Changes to a chapter's system:** none.
   - **Checks:**
     - tests, with a fake CRM and a fake credential file: no function prints, logs or returns a password; a mismatched or crm-test address is refused before any sign-in; the dry run writes nothing; appending to a credential file keeps every existing line and sets the file's mode to 600.
   - **Stop for Doug:** none.

2. **Name:** `config-admin` → branch `feat/130-account-scripts-config-admin`.
   - **What it delivers:** `crm.config`, the configuration administrator the admin scripts sign in as, made by a script on any chapter's CRM and remade the same way after a restore. Type Admin, no email address, no Contact, no team, active. Its password is minted and written to the chapter's credential file.
   - **Touches:**
     - new `scripts/accounts/make_config_admin.py`;
     - `tests/test_account_scripts.py`;
     - `SANDBOX-RESET.md` (the restore section: remake `crm.config` with this script, in place of by hand).
   - **Depends on:** 1.
   - **Switch:** none, as task 1. Undone by deactivating the account in User Administration and deleting its lines from the credential file.
   - **Changes to a chapter's system:** one Admin user, `crm.config`, on each chapter's CRM it is run against. At the Association it exists already: the dry run must report it and change nothing.
   - **Checks:**
     - tests: a rerun changes nothing; an existing `crm.config` that is not Admin or is inactive is reported, never altered; no password is printed;
     - live, at the Association: the dry run reports `crm.config` present and nothing to do; User Administration lists it as Active, Admin, "Not a person".
   - **Decision for the coordinator before the build:** which key names the credential file uses. Today `bma.env` holds `crm.config`'s password under the administrator keys `ESPO_ADMIN_USER` / `ESPO_ADMIN_PASS` (`SANDBOX-RESET.md`). Recommended: on a new chapter the script reads the installer's `admin` from those keys, makes `crm.config`, and writes `crm.config`'s user name and password over them, keeping the installer's under `ESPO_INSTALL_ADMIN_USER` / `ESPO_INSTALL_ADMIN_PASS`, so every existing admin script signs in as `crm.config` with no change. Cost: the script rewrites two lines of a credential file, which the other scripts only append to.
   - **Stop for Doug:** his go for `--apply` on each chapter after reading the dry run (none needed at the Association if the dry run reports nothing to do).

3. **Name:** `admins` → branch `feat/130-account-scripts-admins`.
   - **What it delivers:** the agreed administrator accounts of step 14.3, made by script: the chapter's technical person's and the Association's own support administrator. The agreed list is read from a private file on the computer that runs the script, never from the repository (ruling 130.8, below). Each account is made Admin, active, with the person's chapter email address as user name and email, and **no password**; the person sets their own through "Forgot your password?" on the applications' sign-in page. The same run lists every Admin account on the CRM and flags any that is not on the agreed list, the provisioning administrator, `crm.config` or the installer's `admin` (step 14.3's check). It never changes or demotes one it did not make.
   - **Touches:**
     - new `scripts/accounts/make_admins.py`;
     - `tests/test_account_scripts.py`;
     - ~~the chapter information form: a new entry `administrators`~~ withdrawn by ruling 130.8: no name or address goes into a values file, the blank form or a placeholder;
     - the guide's `stage-14.yaml` step 14.3 and `stage-02.yaml` step 2.4 (moved here from task 5 by the coordinator's brief, 12-20-26), and the rendered pages.
   - **Ruling 130.8 (Doug, 12-20-26 01:50):** the list of administrators (names and email addresses) is kept off GitHub, in a private file on Doug's computer, one per chapter, because the repository is public. The script takes the file's path with `--admins` (default `~/.config/cbm-admins/administrators-SHORT-LABEL.yaml`, mode 600) and never copies a name or address into the repository, a committed log, a test fixture or a commit message. Tests use invented addresses at example.com.
   - **Depends on:** 1.
   - **Switch:** none, as task 1. Undone by deactivating the account in User Administration.
   - **Changes to a chapter's system:** one Admin user per agreed administrator not yet present. At the Association and Boston the people may already hold accounts made by hand: the dry run reports them, and makes nothing for a person who already has one.
   - **Checks:**
     - tests: no password is set or minted; a person already present (by user name or email) is reported, never duplicated; an Admin not on the list is flagged and left as it is; a rerun changes nothing;
     - live, at the Association: the dry run lists the agreed administrators and the flagged ones; after Doug's go, User Administration shows each new account Active and Admin with no sign-in yet, and "Forgot your password?" sends that person the CRM's reset email (the tester reads it only if the address is a test mailbox; otherwise Doug confirms receipt).
   - **Decision for the coordinator before the build:** the Association's agreed list. The files do not name the chapter's technical person for the Association, Boston or Cleveland; Doug gives the names and addresses, or the values files already hold them (coordinator to confirm). Answered 130.5 (12-19-26) and placed by 130.8: the names are in Doug's private file `~/.config/cbm-admins/administrators-130.yaml`, sections `association`, `boston` and `cleveland`.
   - **Stop for Doug:** the agreed list; his go for `--apply` on each chapter after reading the dry run.

4. **Name:** `test-users` → branch `feat/130-account-scripts-test-users`.
   - **What it delivers:** the seven per-team test users of step 17.1, made by script, and switched off and on again by the same script for step 17.9:
     - six Regular users, `SHORT-LABEL.test.clientadmin`, `.mentoradmin`, `.partner`, `.funder`, `.marketing` and `.analytics`, each on exactly one team, as step 17.1 lists them;
     - the seventh, `SHORT-LABEL.test.mentor` on the Mentor Team, with the Contact (typed Mentor) and mentor profile (Active, accepting new clients, `mentorType` Mentor, linked to the user) the Assign list needs, as `stage4_users.py` made them on Lakeside. Its mentor profile carries no chapter email address, so no Google mailbox is made and no licence is taken (step 17.1's warning goes away).
     Each password is minted and written to the chapter's credential file under the user name; at the Association it goes to the test credential file through `scripts/tester/credentials.py`, so the tester signs in as each one without Doug. `--deactivate` sets all seven inactive and the test mentor's profile Inactive (step 17.9); `--reactivate` reverses it for a later release's check.
   - **Touches:**
     - new `scripts/accounts/make_test_users.py`;
     - `tests/test_account_scripts.py`;
     - `scripts/rehearsal/stage4_users.py` deleted, or its header pointed at the new script (the coordinator's choice; it holds Lakeside's names).
   - **Depends on:** 1. At the Association, on topic 144's `scripts/tester/credentials.py`, which is released.
   - **Switch:** none, as task 1. Undone by `--deactivate`.
   - **Changes to a chapter's system:** seven users, one Contact and one mentor profile per chapter it is run against. Test records in a chapter's CRM: the run's dry-run output names every record, and Doug's go is needed per chapter.
   - **Checks:**
     - tests: each of the six has exactly one team and type Regular; the seventh's profile is linked to its user and typed Mentor; a rerun changes nothing; `--deactivate` then `--reactivate` returns the same state; no password is printed;
     - live, at the Association (the tester's sitting): signed in as each of the seven, the home page shows the pages of exactly one team; the test mentor appears in Client Administration's Assign list; after `--deactivate`, each is refused at sign-in.
   - **Note for the coordinator:** the Association already has training sign-ins on these teams (`scripts/sandbox/training_logins.py`). Whether it also needs the seven test users, or the training sign-ins serve as its test users, is the coordinator's call; the script is for a new chapter's step 17 either way.
   - **Stop for Doug:** his go for `--apply` on each chapter after reading the dry run.

5. **Name:** `guide` → branch `docs/130-account-scripts-guide`.
   - **What it delivers:** the deployment guide makes these accounts by script, never in the CRM's Users screen. In the guide's YAML:
     - `stage-09.yaml`: a new step after 9.7 (or an action in 9.7), "Make the configuration administrator", running task 2's script, dry run then `--apply`, with `crm.config` among the produced values;
     - `stage-14.yaml`: step 14.3 rewritten to run task 3's script (dry run, then `--apply`), the technical person setting their own password through "Forgot your password?", and the flagged-administrators check from the script's output; the stage's `why`, `who` and `unlocks` follow; version 0.5 with a change entry. Steps 14.1, 14.2 and 14.4 are **not** rewritten here: they wait for `prds/130-member-registration-plan.md`;
     - `stage-17.yaml`: step 17.1 rewritten to run task 4's script; step 17.9's "set each of the seven test users to inactive" and "set Test Mentor's status to Inactive" replaced by `--deactivate`, and its Google mailbox action removed; the check's "refused at sign-in" kept; version 0.7 with a change entry;
     - `stage-02.yaml` step 2.4: the Association's CRM administrator "created in steps 9.3 and 9.7" corrected to the step task 3 adds;
     - `STAFF-DEPLOYMENT-GUIDE.md`: "create that admin account first" replaced by the script (the phrase is not in `DEPLOYMENT.md`, checked 12-18-26).
     Then `uv run python scripts/render_deployment_guide.py` to regenerate `guide/`, and its `--check`.
   - **Touches:** the four YAML files and the document above; the generated pages under `prds/chapter-network/deployment-guide/guide/`.
   - **Depends on:** 2, 3 and 4 (the guide names their exact commands and output).
   - **Switch:** none. Documentation.
   - **Changes to a chapter's system:** none.
   - **Checks:** `render_deployment_guide.py --check` passes; the rendered steps 14.3, 17.1 and 17.9 read correctly on the rendered page, not only in the YAML; a search of the actions in `steps/` for "Create User", "Administration, then Users", "add a mentor", "create a test mentor" and "enter each one directly" finds nothing. Google Workspace users made in the admin console (stages 4 and 5) are mailboxes, not accounts on the CRM, and are allowed.
   - **Stop for Doug:** none; the release review.

## Deliberately left out

- Staff accounts, partner and funder managers, ambassadors: the design session decides their path.
- The User Administration course's practice of Edit, Deactivate and Delete, which needs a scripted test account (`OPEN-ITEMS.md` item 130, point 4): task 4's test users could serve it; the coordinator decides whether to open it as a task.
- Removing the test member Mia Membertest from the Association's CRM (item 130, point 6, item 87): a record deletion, not an account to make.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-22-26 09:57 | Claude (Claude Code, helper 130-guide-stage-14) | Task 5's search check reworded: after stage 14's rewrite for the member form, no step makes an account by hand, so the search finds nothing. |
| 0.2 | 12-20-26 01:55 | Claude (Claude Code, helper 130-no-hand-made-accounts) | Doug's ruling 130.8 recorded in task 3: the agreed administrators are a private file off GitHub, one per chapter, never a values file; the values-file and placeholder entries withdrawn; the guide's steps 14.3 and 2.4 done in task 3. |
| 0.1 | 12-18-26 01:05 | Claude (Claude Code) | First version, from Doug's ruling of 12-17-26 on topic 130. |
