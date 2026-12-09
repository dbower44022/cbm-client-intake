# Kickoff prompt — the CRM sends no email, stop 2

Last Updated: 12-09-26 00:38 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-09-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line. This prompt replaces `prompts/crm-email-stop2-resume-prompt.md` (12-08-26), whose open question is now ruled.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session runs **stop 2** of `prds/crm-email-elimination-plan.md` (open item `OPEN-ITEMS.md` #107) on the Business Mentors Association's system, and then writes the kickoff prompt for phase 3. It builds no code unless stop 2 finds a defect.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Its stopping points**, after each of which work pauses for Doug:

1. **Stop A — Doug's go in words** to create the test account (below). Nothing is changed on any CRM before it.
2. **Stop 2** — Doug runs the runbook page and reports back.
3. **Stop B** — the phase 3 prompt, for Doug's approval.

**Other sessions work in this checkout.** Commit only this session's files, staged and committed in one step, then audit with `git show --stat`. Do not push; Doug pushes. When he says push, `git fetch`, list `git log origin/main..main` in one call and push in a separate call; a commit he did not name means stop and ask.

## The ruling this prompt carries

**#107 (1), the second account for *Stop the password*: ruled 1 by Doug, 12-09-26 00:27.** The session creates the test account itself on the Association's CRM, with Doug's go in words, and deletes it when stop 2 closes.

- **The account:** a regular user, active, user name `pwtest.stop2`, first name `Password`, last name `Test`, email address `doug.bower+pwstop2@mentorsassociation.org`, no team and no role, created with no welcome email (`sendAccessInfo` false) and a random password that is never written down, shown or kept.
- **How:** under the provisioning administrator (`core/admin_client.py`), from a script run in the Association's **web** container (the `do-app-console-scripting` memory note; the Association's app id is `1944c6a4-ac65-4982-bad1-d3f637d91fb5`, doctl context `bma`). The console drops the first line a script prints, so print a pad line first. Read the account back after the create and name its id.
- **The go:** the automatic permission check refuses a change to a CRM without an explicit authorization of that change in the session's own conversation (`server-changes-need-explicit-go`). So the session's first reply, after the mode statement, asks Doug for his go in words, quoting what it will create and that it will delete it at the end, and stops. A menu number is not enough; ask him to write it out, for example *go: create pwtest.stop2 on the Association and delete it after stop 2*. Run the create as its own call. Never work around a refusal.
- **The delete** at the end needs no second go (it is named in the first), unless the check refuses it; then ask again in words.

## Where things stand

Phases 1 and 2 are live on the Association: v0.404.0 (the engine, User Administration's *Send password link*) and v0.407.0 (portal *Forgot your password?*, My settings' reset link, *Generate password* shown as *Stop the password and email a link*, and `PASSWORD_MIN_LENGTH`, default 10, refused below 8). `APP_PASSWORD_MAIL` is on at the Association only. Stop 1 passed 12-07-26. Doug's user name there is `doug.bower@mentorsassociation.org`.

Since then, Doug ruled (12-08-26) that **users never sign in to the CRM**: every action is in the application (the `no-user-crm-sign-in` memory note, #110). The runbook must never send Doug into the CRM. A password set by link is proved by signing in to the **application** with it.

## Read first

- `prds/crm-email-elimination-plan.md` in full, and `OPEN-ITEMS.md` #107.
- The `passwords/` package: `service.py` (`generate_and_send`, the token rules), `router.py`, `mail.py`, its `frontend/`.
- `users/service.py` and `users/router.py` for *Stop the password and email a link* and *Send password link*; `mysettings/` for *Email me a reset link instead*; `portal/` for *Forgot your password?*.
- The setting rows in `core/settings_registry.py` for `APP_PASSWORD_MAIL` (*Sign-in emails from the application*) and `PASSWORD_MIN_LENGTH` (*Minimum password length*), for their exact labels and where they sit.
- The stop 1 page, https://claude.ai/artifact/Stg7FWRaTybzZbVMQiM5pn, the model for stop 2's page.
- The `instruction-discipline` skill, and memory notes `verify-before-runbook`, `steps-name-the-sign-in`, `runbook-section-signs-in-itself`, `association-one-signin-per-browser`.

## Before the runbook

Read the system, never assume it: the Association's `/healthz` version; `APP_PASSWORD_MAIL` and *Minimum password length* as the Association's System Settings hold them (the database override, not the environment); that `pwtest.stop2` exists, is active and has the address above; that the shared mailbox can send (a recent password email in the worker or web log, or the stop 1 send). Name every value the page uses from what was read.

## Stop 2's runbook page

Published as an artifact like stop 1's, one section per place, each section opening with its own sign-in. Sign in as Admin (username `admin`) in a private window and as Doug in an ordinary one, and name which at every step. Doug's Gmail, the mailbox for `doug.bower@mentorsassociation.org`, open in its own tab.

1. **The minimum** (System Settings, the Email group, *Minimum password length*; read its exact place on the page, which depends on whether the settings sub-tabs are on; as Admin): 7 refused with its words; 12 saved.
2. ***Forgot your password?*** on the portal's sign-in page, signed out: user name `doug.bower@mentorsassociation.org` with a wrong address, then with the right one. The same words on screen both times; one email only, for the right one. Open the link: an 11-character password refused with its words, then a 12-character one accepted; sign in to the application with it.
3. **My settings → Password → *Email me a reset link instead***, as Doug: the email arrives; the link sets a new password; sign in to the application with it.
4. **User Administration → `pwtest.stop2` → *Stop the password and email a link***, as Admin: the pop-up's words; after it, the email to `doug.bower+pwstop2@mentorsassociation.org` arrives in Doug's mailbox; the link sets a password, and the application sign-in as `pwtest.stop2` works with it.
5. **Put the minimum back** to its value before step 1, read beforehand and named on the page.

Each step changing something carries its warning and its undo. Before publishing, read the page's every label against the code. Wait for Doug's report.

## After stop 2

- Delete `pwtest.stop2` and read it back gone (an administrator still reads a soft-deleted row, with `deleted: true`; treat that as gone).
- Record stop 2 in the plan and #107, and the ruling in the plan's change log.
- Write `prompts/crm-email-phase-3-prompt-v0.1.md`: phase 3, the two welcome places (User Administration's new account with *Email the sign-in*, Mentor Administration's provisioning; `sendAccessInfo` today), ending at stop 3 on the Association. Read #110 and #111 first: other sessions are changing User Administration and partner manager access, so name in the prompt what they touch and how phase 3 keeps out of their way. **Stop B.**

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 00:38 | Doug | Approved as written. |
| 0.1 | 12-09-26 00:28 | Claude (Claude Code) | Drafted after Doug ruled #107 (1) as option 1 (12-09-26 00:27). Replaces the 12-08-26 resume prompt. |
