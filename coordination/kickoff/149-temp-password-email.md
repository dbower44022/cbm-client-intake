# Kickoff · 149 — Email a new mentor's temporary password to them

Last Updated: 12-20-26 23:33 · Revision 0.1 — change log at the end.

## The line Doug types into a new session

Role: design session. Topic: 149-temp-password-email. Read coordination/design-session.md, then /home/doug/Dropbox/Projects/cbm-client-intake/coordination/kickoff/149-temp-password-email.md, and begin.

## The problem, in Doug's words

Doug, 12-20-26 23:32 (opened at his word at 23:33: "Open the temporary-password topic now", over PI7):

"When Mentor Administration creates a new mentor's Google Workspace mailbox, email the temporary password straight to the mentor's personal email address (the one set as the mailbox's recovery email), sent from the shared mailbox, instead of showing it in the status window for staff to copy and pass on; the status window says the password was emailed and to which address, and an email to an address on the sandbox address domain is stopped by the existing sandbox guard. Doug asked for this in chat on 12-20-26; section 3.4 of the Mentor Administration onboarding course is written assuming it."

Doug has chosen the behaviour. The design session confirms the details with him, one question at a time, and writes the plan; it does not reopen the choice.

## What is known, and how each fact was verified

The coordinator verified each of these by reading the file named, 12-20-26 23:32.

- **The status window shows the temporary password today.** `mentoradmin/service.py`: `gen_temp_password()` (line ~1034) makes it; the outcome object carries `tempPassword` and `recoveryEmail` (lines ~899–924); the recovery address is the Contact's `emailAddress` (line ~986).
- **A standing rule this topic changes.** `mentoradmin/service.py` (lines ~538–544) and the root `CLAUDE.md`, Mentor Administration: "A mailbox create yields a temporary password a human must relay, so no sweep or background job ever creates one — sweeps report only." The design must say what of that rule stays (no sweep creates a mailbox) and what changes (the human relay).
- **The shared mailbox sends through the Gmail delegation, and refuses training addresses.** `core/gmail.py` (line ~288) calls `core.sandbox_addresses.sandbox_recipients` / `refusal` before a send as the shared mailbox; the setting is `SANDBOX_ADDRESS_DOMAIN`.
- **Topic 146 (training mentors)** is built and in release 0.507.0: a training mentor gets no Google mailbox at all, so no temporary password exists for them. Its ruling TM4 named this enhancement as planned. Plan: `prds/146-training-mentors-plan.md`.
- **The Mentor Administration course** (topic 146, task 3, not yet written) assumes this behaviour in its section 3.4.

Not verified (the design session reads these):
- Which shared mailbox sends it (`OPS_MAILBOX` / info@, or the alert address), and whether an email template is used (`comms/CLAUDE.md`: a template the code finds by its name goes in `named_templates()`).
- What happens when the mentor has no personal address, or the send fails after the mailbox exists (the password would otherwise be lost).
- Whether the password should ever be shown again, and what History and the action log record (never the password itself).
- What the chapters' guides and the deployment guide say about relaying the password today.

## What to analyse

1. The send: sender, recipient, subject and words, and the template if any.
2. The failure paths: no personal address; a refused or failed send; a training address stopped by the guard. What the window says for each, and how staff recover.
3. Whether the password is still shown anywhere, and the security of the email (it carries a password to a personal address; `changePasswordAtNextLogin`).
4. The standing rule's new wording.
5. The switch, if any, and the tests and live check (on the Association, a training mentor gets no mailbox, so the live check needs a real mailbox create: say how, and what it costs).

## Deliverable

`prds/149-temp-password-email-plan.md` on the design worktree `~/work/149-temp-password-email-design` (branch `design/149-temp-password-email`), ending in the section "Tasks for the coordinator", each task with its files, tests and whether members see anything (rule PI6).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-20-26 23:33 | Claude (Claude Code, coordinator) | First version, from Doug's topic of 12-20-26. |
