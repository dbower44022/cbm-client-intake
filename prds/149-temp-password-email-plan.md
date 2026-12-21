# Plan · 149 — Email a new mentor's temporary password to them

Last Updated: 12-21-26 01:30 · Revision 0.1 — change log at the end.

## Where we stopped

- **Question last asked (12-21-26 01:30):** when the email cannot go out after the mailbox exists (no personal address, no shared mailbox set, Gmail refuses or fails), does the status window fall back to showing the password, or never show it?
- **Decided:** nothing yet. The behaviour itself is Doug's choice of 12-20-26 and is not reopened.
- **Open:** the failure path; the email's words; the standing rule's new wording; the switch; the live check.
- **Next question:** the failure path (above).

## The problem, in Doug's words

Doug, 12-20-26 23:32: "When Mentor Administration creates a new mentor's Google Workspace mailbox, email the temporary password straight to the mentor's personal email address (the one set as the mailbox's recovery email), sent from the shared mailbox, instead of showing it in the status window for staff to copy and pass on; the status window says the password was emailed and to which address, and an email to an address on the sandbox address domain is stopped by the existing sandbox guard. Doug asked for this in chat on 12-20-26; section 3.4 of the Mentor Administration onboarding course is written assuming it."

## Facts

Each verified by reading the file named on 12-21-26, at `origin/main` 1184e05d, unless marked inferred.

1. **The password is made in one place.** `mentoradmin/service.py` `provision_mentor_mailbox_steps`: `gen_temp_password()` (from `core/google_directory.py`), then `directory.create_user(..., recovery_email=..., temp_password=...)`, which sets `changePasswordAtNextLogin: true`. The recovery address is the linked Contact's `emailAddress`, `None` when the Contact has none. Verified.
2. **Every ending of a run that created a mailbox carries the password to the browser** (`MailboxOutcome.credentials()`, #118), the "created but not active yet" error included. `showCreds` in `mentoradmin/frontend/app.js` prints the sign-in, the temporary password and the recovery address. Verified.
3. **The password is never stored or logged**: `mentoradmin/router.py` strips `tempPassword` before `_log_save` and `_log_provision`. Verified.
4. **A precedent sends a sign-in email from the shared mailbox today.** `passwords/mail.py` (#107, the CRM sends no email) writes the welcome and reset emails in code, with no CRM template, and sends from `OPS_MAILBOX` through `comms.service.gmail_for_shared_mailbox` and `send_quick_message`. Verified.
5. **The sandbox guard is inside the Gmail send.** `core/gmail.py` `GmailClient.send` raises `SandboxAddressRefused` before any call to Google when a recipient is on the Sandbox address domain. Verified.
6. **A training mentor never reaches the mailbox create** (topic 146): `provision_mentor_mailbox_steps` returns before the Google lookup when the personal email is a training address. The guard in fact 5 is therefore a second net here, not the first. Verified.
7. **Documents that describe the relay today:** `mentor-administration.md` (lines ~84 and ~210) and the chapter deployment guide, `prds/chapter-network/deployment-guide/guide/11-deploy-the-chapter-s-applications.md` (lines ~726–741: "a temporary password shown once. Copy it into the Operations vault", then a sign-in at mail.google.com with it). Verified.
8. **The standing rule**, in the root `CLAUDE.md` (Mentor Administration) and in `mentoradmin/service.py` and `mentoradmin/router.py` docstrings: "A mailbox create yields a temporary password a human must relay, so no sweep or background job ever creates one — sweeps report only." Verified.
9. **UI-21** already allows a secret to be shown "only where the member must copy it, once, with its own Copy button". Verified (`UI-STANDARDS.md`).
10. A Contact made by the volunteer or member form always has an email address, because the form requires one. Inferred; not checked against every path that can make a mentor profile.

## Rulings

None yet. Prefix: **TP**.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-21-26 01:30 | Claude (Claude Code, design session) | Skeleton: problem, facts, first question. |
