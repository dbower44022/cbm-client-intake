# Plan · 149 — Email a new mentor's temporary password to them

Last Updated: 12-21-26 11:01 · Revision 0.6 — change log at the end.

## Where we stopped

- **Question last asked (12-21-26 11:01):** the two emails' words, from a draft (TP6).
- **Decided:** TP1 to TP5 (below).
- **Open:** TP6; then the plan's remaining sections (the standing rule's new wording, the switch, the live check), which follow from the rulings and go to Doug as a draft.
- **Next question:** TP6 (above).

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
10. **Mentor Administration staff can change the personal email.** `mentoradmin/service.py` `EDITABLE_FIELDS` includes the Contact's `emailAddress`, labelled "Email". Verified.
11. **The Google permission the mailbox create already uses** (`DIRECTORY_WRITE_SCOPE`, `admin.directory.user`, in `core/google_directory.py`) also allows setting a user's password. Inferred from the permission's name and Google's documentation; not tried against Google.
12. **The chapter email is already locked by an existing switch.** `CBM_EMAIL_LOCK` (`core/config.py`, `mentoradmin/service.py` `_check_cbm_email_change`, mentor login integrity step 3): once a mentor has a login, Mentor Administration refuses any change to the chapter email ("An administrator changes the login, the Google mailbox and this field together"); before then a typed address must be on the chapter's domain and held by no login and no other profile. Off by default; on at the Association since 12-05-26 (`OPEN-ITEMS.md` #104). Whether it is on in Cleveland's production and at the chapters is not verified.
13. **A mentor edits their own personal email** in My Profile (`mentorprofile/service.py`, `emailAddress`). Verified.
14. A Contact made by the volunteer or member form always has an email address, because the form requires one. Inferred; not checked against every path that can make a mentor profile.

## Rulings

Prefix: **TP**.

- **TP1 (12-21-26 10:46): the password is never shown to staff.** Doug chose option B ("b"), after asking: "Why do you not favor B? That seems like the better solution?" When the email cannot go (no personal address, no shared mailbox, Gmail refuses or fails), the window says why and points to a new Mentor Administration action, **Send a new temporary password**, which sets a new password in Google and emails it the same way. The action also serves a mentor who lost the email or forgot the password later. Its pop-up says plainly that it replaces the mentor's current password.
- **TP2 (12-21-26 10:51): a new password goes only to the recovery email stored in Google.** Doug chose option A ("a"). The action reads the recovery email from Google, never the CRM's Email field, so an edit in the CRM can never redirect a password; it refuses any account Google marks as an administrator. The first email, at mailbox creation, goes to the same address, because the app sets the recovery email from the Contact at that moment. A mentor whose personal address has since changed needs the recovery email updated in Google first; changing it from the app is left out of this topic.
- **TP3 (12-21-26 10:55): the chapter email lock is permanent.** Doug chose option A ("a"), after asking for staff to be stopped from changing a member's chapter email in the app, "to try and prevent a situation where the email in the app and in google are different". The `CBM_EMAIL_LOCK` switch is removed and its behaviour applies on every system: once a mentor has a login, Mentor Administration refuses any change to the chapter email; before then a typed address must be on the chapter's domain and held by no login and no other profile. A chapter that has the switch off gets the lock with the release that removes it.
- **TP4 (12-21-26 10:57): a mentor's own change of personal email updates Google.** Doug chose option B ("b"). When a member changes their personal email in My Profile and has a chapter mailbox, the app also sets that address as the mailbox's recovery email in Google; best-effort, reported and never failing the save. A change made by staff in Mentor Administration never touches Google, so TP2 holds. The action's pop-up says when the record's Email and Google's recovery email differ. This reverses the note in TP2 that changing the recovery email from the app was left out of the topic.
- **TP5 (12-21-26 10:59): no recovery email in Google means a refusal, after a count.** Doug: "your recommendation". For a mailbox with no recovery email, "Send a new temporary password" refuses and says why; an administrator adds one in Google. Before the build, a read-only count of the mailboxes with no recovery email is made on each chapter's Google Workspace; if it is large, a one-time script that fills them from the records is added as its own task, with Doug's go on each system.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.6 | 12-21-26 11:01 | Claude (Claude Code, design session) | TP5 recorded; TP6 asked. |
| 0.5 | 12-21-26 10:58 | Claude (Claude Code, design session) | TP4 recorded; TP5 asked. |
| 0.4 | 12-21-26 10:56 | Claude (Claude Code, design session) | TP3 recorded; TP4 asked. |
| 0.3 | 12-21-26 10:52 | Claude (Claude Code, design session) | TP2 recorded; facts 12 and 13 added; TP3 asked. |
| 0.2 | 12-21-26 10:48 | Claude (Claude Code, design session) | TP1 recorded; facts 10 and 11 added; TP2 asked. |
| 0.1 | 12-21-26 01:30 | Claude (Claude Code, design session) | Skeleton: problem, facts, first question. |
