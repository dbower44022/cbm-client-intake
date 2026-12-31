# Plan · 149 — Email a new mentor's temporary password to them

Last Updated: 12-31-26 14:15 · Revision 1.1 — change log at the end.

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
7. **Documents that describe the relay today:** `mentor-administration.md` (lines ~84 and ~210) and the chapter deployment guide, `prds/chapter-network/deployment-guide/steps/stage-11.yaml`, rendered to `prds/chapter-network/deployment-guide/guide/11-deploy-the-chapter-s-applications.md` (lines ~726–741: "a temporary password shown once. Copy it into the Operations vault", then a sign-in at mail.google.com with it). Verified.
8. **The standing rule**, in the root `CLAUDE.md` (Mentor Administration) and in `mentoradmin/service.py` and `mentoradmin/router.py` docstrings: "A mailbox create yields a temporary password a human must relay, so no sweep or background job ever creates one — sweeps report only." Verified.
9. **UI-21** already allows a secret to be shown "only where the member must copy it, once, with its own Copy button". Verified (`UI-STANDARDS.md`). Not needed after TP1.
10. **Mentor Administration staff can change the personal email.** `mentoradmin/service.py` `EDITABLE_FIELDS` includes the Contact's `emailAddress`, labelled "Email". Verified.
11. **The Google permission the mailbox create already uses** (`DIRECTORY_WRITE_SCOPE`, `admin.directory.user`, in `core/google_directory.py`) also allows reading a user's recovery email and administrator flag, and setting a user's password and recovery email. Inferred from the permission's name and Google's documentation; not tried against Google. Task 2's first step proves it on the Association.
12. **The chapter email is already locked by an existing switch.** `CBM_EMAIL_LOCK` (`core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `mentoradmin/service.py` `_check_cbm_email_change`, mentor login integrity step 3): once a mentor has a login, Mentor Administration refuses any change to the chapter email ("An administrator changes the login, the Google mailbox and this field together"); before then a typed address must be on the chapter's domain and held by no login and no other profile. Off by default; on at the Association since 12-05-26 (`OPEN-ITEMS.md` #104). Whether it is on in Cleveland's production and at the chapters is not verified.
13. **A mentor edits their own personal email** in My Profile (`mentorprofile/service.py`, `emailAddress`, saved by `update_own_profile`). My Profile does not offer the chapter email (`cbmEmail` is only read there). Verified.
14. **Mentor Administration's record page has no Other Actions ▾ today**: its header holds **← Back to list** and **Save changes** (`mentoradmin/frontend/index.html`); `frontend/shared/dropmenu.js` is already loaded on the page. Verified.
15. **The shared mailbox setting** is `OPS_MAILBOX` (`core/config.py`, default empty). Whether it is set at the Association and at each chapter is not verified.
16. A Contact made by the volunteer or member form always has an email address, because the form requires one. Inferred; not checked against every path that can make a mentor profile.
17. **Adding a System Settings entry** needs its row in `tests/fixtures/setup_payload_before_integrations.json`, or `tests/test_integrations_tab.py::test_switch_off_payload_is_unchanged` fails (project memory, 11-18-26). Removing one needs the row removed.

## Options considered

The behaviour itself is Doug's choice of 12-20-26 and was not reopened. The options below are the ones each ruling chose between; the full wording of each is in the session of 12-21-26.

- **When the email cannot go** (TP1): A, show the password as a fallback (never lost, but staff see it); **B, never show it and add "Send a new temporary password"** (no exceptions, and useful for a forgotten password later; more to build); C, never show it and send staff to Google's console (least to build, against the app-first rule).
- **Where a new password goes** (TP2): **A, Google's recovery email only, never an administrator account** (a CRM edit cannot redirect it; a changed personal address needs Google updated); B, the CRM's Email, CRM administrators only (current address, but administrators can redirect); C, the CRM's Email for recently made mailboxes (simple, but the hole stays open in the window).
- **The chapter email lock** (TP3): **A, permanent** (no drift anywhere; chapters with it off get it without a stop); B, keep the switch and turn it on everywhere (reversible; a production change per system).
- **Keeping the personal email and Google's recovery email in step** (TP4): A, warn only (nothing to build; a trip to Google each time); **B, sync on the mentor's own change in My Profile, warn on the rest** (the usual case keeps itself; one more best-effort Google write); C, sync on every change (reopens TP2's hole).
- **A mailbox with no recovery email** (TP5): **A, refuse and say why, after a read-only count**; B, let a CRM administrator set it from the record (narrow form of the hole); C, a one-time bulk fill (a change to each Workspace; relies on today's records).

## Rulings

Prefix: **TP**. Times are when Doug answered, read from the clock.

- **TP1 (12-21-26 10:46): the password is never shown to staff.** Doug chose option B ("b"), after asking: "Why do you not favor B? That seems like the better solution?" When the email cannot go (no personal address, no shared mailbox, Gmail refuses or fails), the window says why and points to a new Mentor Administration action, **Send a new temporary password**, which sets a new password in Google and emails it the same way. The action also serves a mentor who lost the email or forgot the password later. Its pop-up says plainly that it replaces the mentor's current password.
- **TP2 (12-21-26 10:51): a new password goes only to the recovery email stored in Google.** Doug chose option A ("a"). The action reads the recovery email from Google, never the CRM's Email field, so an edit in the CRM can never redirect a password; it refuses any account Google marks as an administrator. The first email, at mailbox creation, goes to the same address, because the app sets the recovery email from the Contact at that moment. A mentor whose personal address has since changed needs the recovery email updated in Google first (TP4 covers the usual case).
- **TP3 (12-21-26 10:51): the chapter email lock is permanent.** Doug chose option A ("a"), after asking for staff to be stopped from changing a member's chapter email in the app, "to try and prevent a situation where the email in the app and in google are different". The `CBM_EMAIL_LOCK` switch is removed and its behaviour applies on every system: once a mentor has a login, Mentor Administration refuses any change to the chapter email; before then a typed address must be on the chapter's domain and held by no login and no other profile. A chapter that has the switch off gets the lock with the release that removes it.
- **TP4 (12-21-26 10:55): a mentor's own change of personal email updates Google.** Doug chose option B ("b"), after confirming that the question was about the personal email, not the chapter email. When a member changes their personal email in My Profile and has a chapter mailbox, the app also sets that address as the mailbox's recovery email in Google; best-effort, reported and never failing the save. A change made by staff in Mentor Administration never touches Google, so TP2 holds. The action's pop-up says when the record's Email and Google's recovery email differ.
- **TP5 (12-21-26 10:58): no recovery email in Google means a refusal, after a count.** Doug: "your recommendation". For a mailbox with no recovery email, "Send a new temporary password" refuses and says why; an administrator adds one in Google. Before the build, a read-only count of the mailboxes with no recovery email is made on each Google Workspace the chapters use; if it is large, a one-time script that fills them from the records is added as its own task, with Doug's go on each system.
- **TP6 (12-21-26 11:19): the two emails and the window's words, as drafted.** Doug: "yes", to the text in § *The chosen design* below, and to four points announced with it: the sender is the shared mailbox (`OPS_MAILBOX`) through the code `passwords/mail.py` uses; the words are written in code, with no CRM template; the Mentor Administration Team may press the action; the password goes in the email itself, as Doug chose, and a one-time link was considered and left out.

## The chosen design

### When Mentor Administration creates a mailbox

Nothing changes before the create: the address is reserved, Google is checked, and a training mentor still gets no mailbox (topic 146). The create still sets a random temporary password, `changePasswordAtNextLogin`, and the Contact's personal email as the recovery email.

Right after Google accepts the create, and before the wait for the mailbox to become active, the app emails the password from the shared mailbox to the recovery email it has just set. The password then leaves the process: it is never returned to the browser, never stored and never logged (fact 3 stays true).

**Email 1** (TP6):

> **Subject:** Your {{org}} email account
>
> Hello {first name},
>
> Your {{org}} email account is ready.
>
> Email address: {chapter email}
> Temporary password: {password}
>
> Sign in at https://mail.google.com with these. Google will ask you to choose your own password the first time, and the temporary one then stops working.
>
> If you did not expect this email, reply to it and tell us.

With no first name, the greeting is "Hello,". `{{org}}` is filled by `core/branding.render_text`, as in `passwords/mail.py`.

**The status window**, on the mailbox step:

- Sent: "The temporary password was emailed to jane@gmail.com."
- Not sent, each with its reason and then "Use **Send a new temporary password** in **Other Actions ▾** once this is fixed.":
  - no personal email: "The temporary password was not emailed: this mentor has no personal email."
  - no shared mailbox set: "The temporary password was not emailed: no shared mailbox is set up for sending."
  - the sandbox guard: "The temporary password was not emailed: jane@sandbox.example is a training address." (Unreachable in practice, fact 6; kept so the guard's refusal is never a crash.)
  - Gmail refuses or fails: "The temporary password was not emailed: {the send's own short reason}."

A failed send never fails the run: the mailbox exists, the run carries on to the group and the status advance exactly as today, and the window shows the step in amber with the words above. "Member" replaces "mentor" for a profile typed Member, as the window already does (`person_word`).

The box that printed the password (`showCreds`) is removed. The "created but not active yet" ending no longer carries the password; its message adds that the password was emailed, or the not-sent words above.

### Send a new temporary password

A new item in a new **Other Actions ▾** on Mentor Administration's record page, beside **Save changes** (UI-9). Mentor Administration Team, as the page itself. It is always offered while the feature is on (UI-8); a press that cannot act opens a pop-up that says why.

The pop-up (UI-10, UI-18) reads, before anything is done:

> This sets a new temporary password for jane.smith@cbmentors.org and emails it to jane@gmail.com, the recovery email held by Google. Jane's current password stops working at once.

When the record's Email differs from Google's recovery email, it adds: "The record's email is jane@outlook.com, which is different. The password goes only to the address Google holds. To change that address, Jane updates her email in My Profile, or an administrator changes the recovery email in Google." Buttons: **Send new password** (main), **Cancel** (rightmost).

On **Send new password** the server, in this order:

1. Reads the mentor's chapter email from the profile. None, or a training mentor: refuse ("Jane has no chapter email account, so there is no password to send.").
2. Reads the user from Google: recovery email and administrator flag. Not found: refuse ("Google has no account for jane.smith@cbmentors.org."). An administrator (super administrator or delegated administrator): refuse ("jane.smith@cbmentors.org is a Google administrator account. Its password is changed in Google only."). No recovery email: refuse ("Google holds no recovery email for jane.smith@cbmentors.org, so no password can be sent. An administrator adds one in Google, then tries again."). No shared mailbox set: refuse, before any change, with the not-sent words above.
3. Makes a new password and sets it in Google with `changePasswordAtNextLogin`.
4. Emails it (Email 2) to Google's recovery email.
5. Answers "A new temporary password was emailed to jane@gmail.com." in the pop-up's foot, or, when the email failed after step 3, "A new password was set, but the email did not go: {reason}. Press **Send new password** again once this is fixed." Pressing again sets another password; nothing is shown.

**Email 2** (TP6):

> **Subject:** A new password for your {{org}} email account
>
> Hello {first name},
>
> A new temporary password has been set for your {{org}} email account. Your previous password no longer works.
>
> Email address: {chapter email}
> Temporary password: {password}
>
> Sign in at https://mail.google.com with these. Google will ask you to choose your own password the first time.
>
> If you did not ask for this, reply to this email and tell us.

### My Profile keeps Google's recovery email in step (TP4)

When a member saves a changed personal email in My Profile, and their profile has a chapter email, the app sets that address as the recovery email of the chapter mailbox in Google, after the CRM save. Best-effort: a failure is logged and never fails the save; the save's response carries a warning, which the page shows in a pop-up (UI-18): "Your email is saved here, but Google still has your old address for password emails. Ask your chapter's administrator to update it in Google." (Doug's answer 149.4, 12-21-26.) The email list's changes of the primary address do the same (149.5). A training mentor (no Google account) and a member with no chapter email are skipped silently. An address on the Sandbox address domain is never written to Google. Staff saves in Mentor Administration never call Google for this.

### The chapter email lock (TP3)

`CBM_EMAIL_LOCK` is removed from `core/config.py`, `core/settings_registry.py` and `core/settings_areas.py`; `cbm_email_lock_on()` and its callers act as though it were on. A stored override row for it in `app_setting` is ignored (the helper confirms `core/settings_store.py` ignores an unknown key, and says so in the task's report).

### History and the action log

Every run and every press records an action-log entry (`core/action_log.py`, at the router), never with the password: "Temporary password emailed to jane@gmail.com", "Temporary password not emailed: {reason}", "New temporary password emailed to jane@gmail.com", or the refusal's reason. The History tab shows them. A My Profile recovery-email update is recorded as the member's own action: "Recovery email for jane.smith@cbmentors.org updated in Google".

### The switch

`TEMP_PASSWORD_EMAIL`, off by default, read per request, on the System Settings page with the Mentor Administration settings (a row in the fixture of fact 17). Off: today's behaviour exactly (the password shown in the window, no Other Actions item, no Google write from My Profile). On: everything in this section but the lock. Rollback is switching it off. The lock (TP3) has no switch; its rollback is a release that restores the switch.

### The standing rule's new wording

Root `CLAUDE.md`, Mentor Administration, replacing "A mailbox create yields a temporary password a human must relay, so no sweep or background job ever creates one — sweeps report only.":

> **No sweep or background job ever creates a mailbox — sweeps report only.** A mailbox is created only from the status window, which a person watches. Its temporary password is emailed from the shared mailbox to the recovery email held by Google and is never shown to staff, stored or logged (topic 149, TP1, TP2); staff recover a lost one with **Send a new temporary password**, never by reading it.

The coordinator makes this edit (only the coordinator edits the root `CLAUDE.md`). The same words replace the docstrings of fact 8.

## Deliberately left out

- Changing Google's recovery email from Mentor Administration. Only the member's own My Profile change writes it (TP4); staff never can (TP2).
- Showing the password anywhere, even once (TP1).
- A one-time link in place of the password in the email (TP6).
- A password for the CRM sign-in. That is the separate welcome email of `passwords/` (#107) at Approved or Active, unchanged.
- Filling missing recovery emails in bulk, unless task 1's count calls for it (TP5).
- Anything for a training mentor, who gets no mailbox (topic 146).

## Tasks for the coordinator

1. **Name:** `recovery-count`. Branch `feat/149-temp-password-email-recovery-count`.
   - **What it delivers:** Doug learns, for each Google Workspace in use, how many active non-administrator accounts have no recovery email, and whether the Google permission already granted can read and set what this design needs (fact 11).
   - **Touches:** a new read-only script, `scripts/count_missing_recovery_email.py`, and its test `tests/test_count_missing_recovery_email.py`. No application file.
   - **Depends on:** nothing.
   - **Switch:** none; a script run by hand that only reads.
   - **Changes to a chapter's system:** none. Running it reads each Workspace through the existing Email Setup connection, inside the web container (`[[do-app-console-scripting]]`); it writes nothing. Each run needs Doug's go, as it reads a production system. The script prints counts and the first ten addresses, never a password.
   - **Checks:** the test runs the script against a fake directory (accounts with and without a recovery email, an administrator, a suspended account) and checks the counts. Live: the counts for the Association, Cleveland's production, Boston and Lakeside, recorded in `OPEN-ITEMS.md` #149. The same run reads one user's recovery email and administrator flag with the write permission, proving fact 11's read half.
   - **Stop for Doug:** the counts. If any is more than about ten, Doug decides whether to add a bulk-fill task (TP5) before task 5.
2. **Name:** `lock`. Branch `feat/149-temp-password-email-lock`.
   - **What it delivers:** on every system, staff cannot change a member's chapter email in Mentor Administration once the member has a login (TP3).
   - **Touches:** `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `mentoradmin/service.py` (`cbm_email_lock_on` and its callers), `mentoradmin/router.py`, `mentoradmin/frontend/app.js` (only where it branches on the lock being off), `tests/test_cbm_email_lock.py`, `tests/fixtures/setup_payload_before_integrations.json`, `mentoradmin/CLAUDE.md`, `mentor-administration.md` (the lock's paragraph only).
   - **Depends on:** nothing.
   - **Switch:** none; it removes `CBM_EMAIL_LOCK`. Undo is a release that restores the switch.
   - **Changes to a chapter's system:** none by script. Behaviour changes, with the release, on any system where the switch is off today (Cleveland's production, Boston and Lakeside, not verified). The release notes say so.
   - **Checks:** `tests/test_cbm_email_lock.py` rewritten for no switch: a change refused once a login exists; a typed address off the domain or already held refused; a stored `CBM_EMAIL_LOCK` override ignored. Live on the Association (where it is already on): a member with a login, Edit, change the chapter email, Save, refused with the existing words. The page shows no difference there.
   - **Stop for Doug:** no stop.
3. **Name:** `emailed-at-create`. Branch `feat/149-temp-password-email-at-create`.
   - **What it delivers:** with `TEMP_PASSWORD_EMAIL` on, a new mailbox's temporary password is emailed to the mentor and never shown; the window says where it went or why it did not go.
   - **Touches:** `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` (the new setting), `tests/fixtures/setup_payload_before_integrations.json`, a new `mentoradmin/password_mail.py` (the two emails' words and the send, after `passwords/mail.py`), `mentoradmin/service.py` (`provision_mentor_mailbox_steps`, `MailboxOutcome`, the docstrings of fact 8), `mentoradmin/router.py` (action log), `mentoradmin/frontend/app.js` (`showCreds` removed while the switch is on, the amber not-sent step), a new `tests/test_temp_password_email.py`.
   - **Depends on:** 2 (both touch `mentoradmin/service.py`, `mentoradmin/router.py`, `core/config.py` and the settings files).
   - **Switch:** `TEMP_PASSWORD_EMAIL`, off by default; off is today's behaviour.
   - **Changes to a chapter's system:** none by script. Switching it on is a System Settings change per system, each with Doug's go, after task 5's stop.
   - **Checks:** tests: the email sent to the recovery email from `OPS_MAILBOX` with the words of Email 1; the password absent from every event sent to the browser, from the action log and from the web log; each not-sent case (no personal email, no shared mailbox, `SandboxAddressRefused`, a Gmail error) gives its words, an amber step, and a run that still finishes; the switch off gives today's events byte for byte. Live: with task 4, at task 5's stop.
   - **Stop for Doug:** no stop; the live check is task 5's.
4. **Name:** `send-new-password`. Branch `feat/149-temp-password-email-send-new`.
   - **What it delivers:** staff can send a mentor a new temporary password from Mentor Administration's record page, safely (TP1, TP2), and a member's own change of personal email in My Profile keeps Google's recovery email in step (TP4).
   - **Touches:** `core/google_directory.py` (read a user's recovery email and administrator flag; set a password with change-at-next-login; set the recovery email), `mentoradmin/service.py`, `mentoradmin/router.py` (the new endpoint, gate, action log), `mentoradmin/frontend/index.html` and `mentoradmin/frontend/app.js` (Other Actions ▾ beside Save changes, the pop-up), `mentoradmin/password_mail.py` (Email 2), `mentorprofile/service.py` and `mentorprofile/router.py` (the recovery-email update after a save), a new `tests/test_send_new_temp_password.py`, `tests/test_my_profile.py` (the sync cases).
   - **Depends on:** 3.
   - **Switch:** `TEMP_PASSWORD_EMAIL` (task 3's). Off: no Other Actions item and no Google write from My Profile.
   - **Changes to a chapter's system:** none.
   - **Checks:** tests: each refusal of step 1 and 2 with its words and no Google write; an administrator account refused; the password set with change-at-next-login, then emailed to Google's recovery email and never to the record's Email when they differ; the mismatch line in the pop-up; a failed email after the set gives the foot's words; the password nowhere in the response or the logs. My Profile: a changed personal email writes Google's recovery email once; a staff save in Mentor Administration never does; a training mentor, a member with no chapter email and a sandbox address skip; a Google failure reports a warning and the save stands. The page follows UI-8, UI-9, UI-10, UI-18 and UI-27.
   - **Stop for Doug:** no stop; the live check is task 5's.
5. **Name:** `live-check-and-guides`. Branch `feat/149-temp-password-email-guides`.
   - **What it delivers:** the feature proved on the Association with a real mailbox, and every guide saying what now happens.
   - **Touches:** `mentor-administration.md` (lines ~84 and ~210), `prds/chapter-network/deployment-guide/steps/stage-11.yaml` and its render `prds/chapter-network/deployment-guide/guide/11-deploy-the-chapter-s-applications.md` (through `scripts/render_deployment_guide.py`; the step that copied the password into the Operations vault reads the emailed password from the test address instead), `mentoradmin/CLAUDE.md`. The root `CLAUDE.md` rule (§ *The standing rule's new wording*) is the coordinator's own edit. Topic 146's course section 3.4 is written by its own task and only checked here.
   - **Depends on:** 3 and 4 released.
   - **Switch:** none of its own.
   - **Changes to a chapter's system:** `TEMP_PASSWORD_EMAIL` switched on at the Association's System Settings, with Doug's go. One licensed Google account is created there for the check and deleted afterwards in Google Workspace; the nightly reset removes the CRM records but not the Google account. Before the check, the helper reads that `OPS_MAILBOX` is set at the Association (fact 15).
   - **Checks (live, on the Association, by the tester with a runbook):** Doug chooses a personal address he can read, not on the Sandbox address domain. A volunteer application with that address, approved to Accepted-Provisional: the window says "The temporary password was emailed to …" and shows no password; Email 1 arrives from the shared mailbox; signing in at mail.google.com with it asks for a new password. Then **Send a new temporary password**: the pop-up names the address; Email 2 arrives; the first password no longer works. Then staff change the record's Email: the pop-up shows the mismatch line and still names Google's address. Then, signed in as the test member, My Profile's email changed: Google's recovery email reads the new address (read by the helper). History shows each entry and no password. Then the test mailbox is deleted in Google.
   - **Stop for Doug:** the live check's results and the guides' changed paragraphs, before the switch goes on in Cleveland's production or at a chapter.

Check of this section against the design session's list, 12-21-26 11:20: every ruling is carried (TP1 by 3 and 4; TP2 by 4; TP3 by 2; TP4 by 4; TP5 by 1 and 4; TP6 by 3 and 4). Tasks 2, 3 and 4 share files and run one after another; task 1 touches no shared file and can run beside task 2. Every change to a chapter's system is named, with Doug's go. Every task says how it is undone. Task 1 is buildable from its entry alone.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-31-26 14:15 | Claude (Claude Code, finishing session) | My Profile's warning as Doug reworded it (149.4), and the email list's primary changes (149.5). |
| 1.0 | 12-21-26 11:20 | Claude (Claude Code, design session) | TP6 recorded. Plan finished: options considered, the chosen design, what is left out, the standing rule's new wording, the switch, and five tasks for the coordinator. Facts 14, 15 and 17 added. "Where we stopped" removed. Ruling times and the change log times of revisions 0.2 to 0.6 corrected to the clock; they had been estimated a few minutes ahead. |
| 0.6 | 12-21-26 10:58 | Claude (Claude Code, design session) | TP5 recorded; TP6 asked. |
| 0.5 | 12-21-26 10:55 | Claude (Claude Code, design session) | TP4 recorded; TP5 asked. |
| 0.4 | 12-21-26 10:51 | Claude (Claude Code, design session) | TP3 recorded; TP4 asked. |
| 0.3 | 12-21-26 10:51 | Claude (Claude Code, design session) | TP2 recorded; facts 12 and 13 added; TP3 asked. |
| 0.2 | 12-21-26 10:46 | Claude (Claude Code, design session) | TP1 recorded; facts 10 and 11 added; TP2 asked. |
| 0.1 | 12-21-26 01:30 | Claude (Claude Code, design session) | Skeleton: problem, facts, first question. |
