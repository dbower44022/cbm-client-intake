# 146 — Training mentors get no Google mailbox and no welcome email

Last Updated: 12-20-26 23:06 · Revision 1.0 — change log at the end.

## The problem, in Doug's words

Doug, 12-20-26 22:43: "On a system whose Sandbox address domain is set, Mentor Administration never creates a Google Workspace mailbox for a mentor whose personal email is on that domain; saving such a mentor at Accepted-Provisional skips the Google lookup and create, says in the status window that no account was made because this is a training mentor, and still moves the mentor to Provisional; a CRM login made for such a mentor at Approved or Active sends no welcome email; Update Mentor Status reports such a mentor as a training mentor, not as a missing mailbox; and when the planned enhancement that emails a new mentor's temporary password exists, its email to a training address is stopped by the existing sandbox guard. Doug chose this in chat on 12-20-26 so the Mentor Administration onboarding course can have each trainee save their own applicant at every stage."

## The facts

Read in the code at origin/main 18d29f71 on 12-20-26, by a read-only helper and by this session.

1. **The mailbox address is not the personal email.** Verified (`mentoradmin/service.py` 990-991, 757). The mailbox is `cbmEmail` when set; otherwise `_reserve_cbm_email` builds firstname.lastname@ the CBM domain from the Contact's name. The personal email (`Contact.emailAddress`) is used only as Google's recovery address (981-986). `CMentorProfile.personalEmail` mirrors the Contact's email.
2. **The login's user name and email are the CBM address.** Verified (`service.py` 1347-1360): `userName` from `_unique_user_name(cbm)`, `emailAddress: cbm`, and `cbmEmail` is written before the User is created.
3. **The welcome email is the CRM's own access-info email**, `sendAccessInfo: True`, sent to the CBM address. Verified (`service.py` 1355). The window then says "Created login {user_name} in {team_name} and sent a welcome email." (`router.py` 1465). The application's own set-password mail (`passwords/`, `APP_PASSWORD_MAIL`) is not called from Mentor Administration. Verified by search.
4. **Advance to Provisional** happens only when the mailbox outcome is confirmed (`_advance_to_provisional_steps`, `service.py` 1111-1147). Verified.
5. **Update Mentor Status** is `verify_mentor_status` (`service.py` 1499-1639); `needsEmailAccount` is Accepted-Provisional with no mailbox (1634). The page shows "no mailbox for {email}" and the banner "{n} accepted mentor(s) have no email account yet…" (`mentoradmin/frontend/app.js` 642, 702), and after a save opens the provisioning window when `needsEmailAccount(m)` holds (app.js 1910, 1953-1956). Verified.
6. **History** records category `Provisioning`, action `Mailbox Provisioned` or `Login Provisioned` (`router.py` 1306-1349); a `skipped` result is not recorded. Verified.
7. **No other place creates a mailbox.** `core/google_directory.create_user` is called only by Mentor Administration. The daily login-fault check (`integrity/check.py` 207-211) checks logins, not mailboxes; the readiness card has no per-mentor check; no worker sweep touches mailboxes. Verified by search. User Administration's account view reports "There is no Google Workspace mailbox {user_name}." (`users/service.py` 558).
8. **The temporary-password email has no item of its own.** `OPEN-ITEMS.md` #118 (the temporary password shown for staff to relay) and #107 phases 3-5 ("the two welcome emails") are the nearest. Inferred: the "planned enhancement" is #107's welcome-email phase.
9. **There is no Mentor Administration onboarding course in `training/`.** The nearest material is `training/association-training-guide.md` § 5.4, which changes no status. Verified by reading.
10. **Training sign-in names end `@bma.test`** on the Association (`training/association-training-guide.md` 128). Verified by reading the guide; the live value is still "to be confirmed" there.
11. **A new login's password reaches the mentor only by the CRM's welcome email.** Verified (`service.py` 1216-1500): the Approved/Active stage sets no password; the temporary password the window shows is the Google mailbox's (#118). User Administration's *Generate a new password* and *Send a password link* both have the CRM email the account (`users/service.py` 822-853), so neither reaches a training address. With the welcome email stopped, nobody can learn a training mentor's password. Verified by reading.
12. **Courses are edited in the central system, not in `training/`.** Verified (`training/CLAUDE.md`, "Course folders are written by the script"): since topic 145 (CE2) a course is written in the central system's course editor, and `scripts/export_courses_from_central.py` copies it into `training/<folder>/` at each release; a hand edit in the folder is overwritten.
13. **The volunteer form refuses a `.test` address.** Verified (`forms/volunteer/schemas.py` 58-59, `email: EmailStr`; pydantic refuses special-use names, found live 11-21-26). So a trainee cannot apply through the volunteer form with a `bma.test` address today.

## Rulings

- **TM1 — a training mentor's CBM address is on the sandbox domain.** Doug, 12-20-26 22:52: "a" (option A of: the sandbox domain; the usual CBM domain with no mailbox; no CBM address). The address builder makes firstname.lastname@ the sandbox domain (`pat.trainee@bma.test`), the profile's CBM address holds it, and the login made at Approved or Active takes it as its user name and email. Every trace of a trainee stays on the invented domain, where the existing guard already works.
- **The trigger (announced, follows from Doug's words).** A mentor is a training mentor when the Sandbox address domain is set and the Contact's email (`Contact.emailAddress`, which `CMentorProfile.personalEmail` mirrors) is on it. A training mentor whose CBM address is already set keeps it, and no Google lookup or create is made for them whatever it holds: Doug's words are "never creates a Google Workspace mailbox for a mentor whose personal email is on that domain".
- **TM2 — its own switch, off by default.** Doug, 12-20-26 22:53: "a" (option A of: its own switch; the Sandbox address domain alone). A new System Settings switch, off by default, turns the behaviour on; it acts only where the Sandbox address domain is also set. Turning it off restores today's behaviour and leaves the four existing sandbox guards untouched. Needs its row in the setup test fixture.
- **TM3 — the wording.** Doug, 12-20-26 22:55: "yes", to this draft (Pat Trainee, `pat.trainee@bma.test`, as the example):
  - Accepted-Provisional window, in place of the Google lines: "Pat Trainee is a training mentor, so no email account was made. Their mentor address is pat.trainee@bma.test." Then "Status set to Provisional." (unchanged). Final line: "Pat Trainee is ready as a training mentor, with no email account."
  - Approved or Active window, in place of "Created login … and sent a welcome email.": "Created the login pat.trainee@bma.test in Mentor Team. No welcome email was sent, because Pat Trainee is a training mentor." ("Mentor Team" stands for the team the login is created in.)
  - Update Mentor Status: the mailbox column reads "training mentor, no email account"; the mentor is left out of the "have no email account yet" banner; the page's after-save check opens the window once, to advance the status and say why.
- **TM4 — nobody signs in as a training mentor.** Doug, 12-20-26 22:57: "A" (option A of: the login exists and nobody signs in to it; the application sets a password and shows it once). The login is created with the CRM's welcome email switched off (`sendAccessInfo` false) and no password is set or shown. A course that follows a new mentor into the applications is a later topic.

### Decided and announced, following from the rulings

- **The members group step is skipped** for a training mentor, with no line in the window: the group add already refuses a sandbox address (`core/google_directory.py` 204-209), and there is no account to add. Update Mentor Status's group column reads "training mentor" in place of "not in {group}" (the TM3 wording rule applied to one more column).
- **History** records the step as today, category `Provisioning`, action `Mailbox Provisioned` at Accepted-Provisional and `Login Provisioned` at Approved or Active, outcome Success, with these summaries: "Training mentor pat.trainee@bma.test: no email account made; status moved to Provisional." and "CRM login pat.trainee@bma.test created for a training mentor; no welcome email sent."
- **The future temporary-password email** (Doug's fifth behaviour) has no code yet (fact 8). The plan adds a line to `OPEN-ITEMS.md` #107, phases 3-5, that any welcome or password email the application sends must pass `core.sandbox_addresses.is_sandbox_address` before sending, as the four existing guards do. Nothing is built for it now.
- **TM5 — this topic also designs and writes the course.** Doug, 12-20-26 23:01: "B" (option B of: the code only, with the course a new topic; this topic also designs the course as its last task). The Mentor Administration onboarding course is the plan's last task; its questions follow TM5.
- **TM6 — the trainee applies through the registration form with an invented address.** Doug, 12-20-26 23:04: "A" (option A of: the trainee applies through the volunteer form; a fixed set of applicants in the Association's baseline). The form accepts an address on the Sandbox address domain; nothing is added to the baseline; any number of trainees can take the course at once.

### Decided and announced, following from TM6

- **Which forms accept a training address.** The two registration forms that make a mentor profile, the volunteer form and the member form (`/member/`, #130), accept an address on the Sandbox address domain, and only while the TM2 switch is on and the domain is set. Every other reserved name (`.test`, `.example`, `.invalid`, `.localhost` outside the domain) is still refused, and the other four public forms are unchanged. One shared check, so the two forms cannot drift.
- **Nothing the form sends reaches the address.** The volunteer delivery sends no email of its own (`forms/volunteer/orchestrator.py`, searched for a send, none found); any reply staff send from Submission Admin goes as the shared mailbox, which the existing guard already stops for a sandbox address. Verified by search for the delivery; the guard verified in `core/sandbox_addresses.py`.
- **The trainee's applicant arrives through delivery**, so the course tells the trainee to wait for it and to use an address no other trainee uses (their own name at the sandbox domain), which keeps clear of the near-duplicate hold and the volunteer profile hold.
- **The room signs in as the Mentor Administration training person**, `mentor.admin@bma.test` (`training/association-training-guide.md` § 4). The Approved or Active login is created by the provisioning administrator account, as today, so that person needs no new grant. Inferred from fact 2 and `core/admin_client.py`; the live check proves it.
- **TM7 — the course covers the whole application.** Doug, 12-20-26 23:05: "The whole application, B" (option B of: the joining path only, about 30 minutes; the whole application with the joining path as its core, about 60 minutes). The extra sections reuse the trainee's own mentor: the roster and its filters, editing a profile's fields, pausing the mentor and returning them to Active.

### Decided and announced, following from TM7

- **Where the course is written.** As `training/mentor-administration-course/` (`course.yaml` and Markdown), because the central system does not yet hold courses (topic 145: `CENTRAL_COURSES` off, its import awaiting Doug's go, QUEUE 145.6). If the central system holds courses by the time this task is released, the coordinator copies it in with `scripts/import_courses_to_central.py`, which imports a new folder and leaves every existing course as it is, with Doug's go.
- **`course.yaml`:** `id: mentor-administration`, `applications: [mentoradmin]`, `teams: [Mentor Administration Team]`, `minutes: 60`, a UI-27 summary ("Take an applicant from application to active mentor, and look after the roster. For Mentor Administration staff.").
- **No training mentor is published to the website:** the website shows a mentor only with the *Public profile* tick set (`website/content.py` 101-105), the volunteer form never sets it, and the course never ticks it.
- **User Administration's account view** says "This is a training account, with no email account." in place of "There is no Google Workspace mailbox {user_name}." for an account on the Sandbox address domain while the switch is on (the TM3 rule applied to the one other screen that reports a missing mailbox, fact 7).

## The chosen design

On a system where the new switch **Training mentors have no email account** (`TRAINING_MENTORS`, System Settings → Email, off by default) is on and the Sandbox address domain is set:

1. **A training mentor** is one whose Contact's email is on the Sandbox address domain (`core/sandbox_addresses.is_training_mentor`, one rule for every caller).
2. **The two registration forms**, volunteer and member, accept an email on the Sandbox address domain; every other reserved name is still refused (TM6).
3. **Accepted-Provisional:** no Google lookup or create and no group step. A training mentor with no CBM address is given firstname.lastname@ the sandbox domain (TM1), reserved as unique like any CBM address; one who has one keeps it. The status moves to Provisional. The window says the TM3 lines.
4. **Approved or Active:** the login is created as today, with the CBM address as user name and email, but with `sendAccessInfo` false and no password set or shown (TM4). The window says the TM3 line.
5. **Update Mentor Status** and the page's after-save check treat a training mentor as TM3 says; the group column reads "training mentor".
6. **History** records the summaries announced after TM4.
7. **User Administration's account view** reports a training account as above.
8. **Any future welcome or password email** the application sends passes the sandbox guard (a line in `OPEN-ITEMS.md` #107).
9. **The course** `mentor-administration` teaches the whole application on the trainee's own applicant (TM5, TM7).

With the switch off, or the domain empty, every path behaves exactly as today.

## Left out, on purpose

- Signing in as a training mentor; no password is set or shown (TM4). A later topic if a course needs it.
- A fixed set of applicants in the Association's baseline (TM6, option B).
- The four public forms that make no mentor profile still refuse a `.test` address.
- The future temporary-password email itself: only the rule that it passes the guard is recorded (#107).
- The trainer's guide (`training/association-training-guide.md` § 5.4, topic 138's draft on its own branch) is not edited here; topic 138's owner adds a one-paragraph pointer to the course, as its ruling TG6 does for every application with a course.

## Tasks for the coordinator

1. **Name:** `mentoradmin` (branch `feat/146-training-mentors-mentoradmin`).
   - **What it delivers:** a Mentor Administration member saves a training mentor at Accepted-Provisional, Approved and Active; no Google account is made, no welcome email is sent, the status still moves to Provisional, and Update Mentor Status, History and User Administration's account view say "training mentor" in the TM3 wording. An administrator turns this on or off in System Settings → Email. Members see this (PI6): new sentences in Mentor Administration's status window and Update Mentor Status, and one in User Administration.
   - **Touches:** `core/config.py` (`training_mentors: bool = False`), `core/settings_registry.py` (the setting, beside `sandbox_address_domain`, group Email, component both), `tests/fixtures/setup_payload_before_integrations.json` (its row, by text edit), `core/sandbox_addresses.py` (`is_training_mentor`), `mentoradmin/service.py` (`provision_mentor_mailbox_steps`, `provision_mentor_email_steps`, `provision_mentor_user_steps`, `_reserve_cbm_email` and `cbm_email_for`, `verify_mentor_status`, `update_mentor`), `mentoradmin/router.py` (the window's final lines, `_log_provision` summaries), `mentoradmin/frontend/app.js` (Update Mentor Status columns and banner, `needsEmailAccount`), `users/service.py` (the mailbox line at 558), `mentoradmin/CLAUDE.md` (one paragraph), tests in `tests/test_sandbox_addresses.py`, the Mentor Administration provisioning tests and the User Administration service tests.
   - **Depends on:** nothing.
   - **Switch:** `TRAINING_MENTORS`, off by default; turning it off restores today's behaviour. It acts only where `SANDBOX_ADDRESS_DOMAIN` is also set.
   - **Changes to a chapter's system:** none by script. Switching `TRAINING_MENTORS` on at the Association's System Settings needs Doug's go.
   - **Checks:** tests that, with the switch on and the domain set, a training mentor at Accepted-Provisional calls no directory method, gets `firstname.lastname@<domain>` (unique), reaches Provisional and yields the TM3 lines word for word; at Approved the User payload has `sendAccessInfo` false and the TM3 line; the History summaries as announced; Update Mentor Status's training reading and the banner's omission; User Administration's line; with the switch off or the domain empty, each path is unchanged (the existing tests pass untouched). Live on the Association, after task 2 is released: apply as `pat.trainee@bma.test` through the volunteer form, sign in as `mentor.admin@bma.test`, save the applicant at Accepted-Provisional, Approved and Active, and see the TM3 lines, Provisional, a login with no welcome email, the History rows, and Update Mentor Status's reading; Google Workspace's admin console holds no new account.
   - **Stop for Doug:** Doug reads the window and Update Mentor Status on the Association with a training applicant, after task 2 is released (the live check above). The coordinator also adds the #107 line (design item 8) to `OPEN-ITEMS.md` when this task is released.

2. **Name:** `forms` (branch `feat/146-training-mentors-forms`).
   - **What it delivers:** a trainee applies through the volunteer form or the member form with an address on the training domain, and the application arrives in Mentor Administration as a Candidate. Members see nothing new; the public forms look the same.
   - **Touches:** `core/forms.py` (one shared email check: a reserved name is accepted only when it is on the Sandbox address domain and `TRAINING_MENTORS` is on), `forms/volunteer/schemas.py` and `forms/member/schemas.py` (the `email` and `confirm_email` fields use it), tests for both forms.
   - **Depends on:** 1 (the switch and `core/sandbox_addresses.py`).
   - **Switch:** `TRAINING_MENTORS` (task 1); off, both forms refuse a `.test` address as today.
   - **Changes to a chapter's system:** none.
   - **Checks:** tests that each form accepts `pat.trainee@bma.test` with the switch on and the domain `bma.test`; refuses it with the switch off or the domain empty; refuses `someone@other.test` with the switch on; the other four forms still refuse a `.test` address. Live on the Association: the volunteer form submitted with `pat.trainee@bma.test` arrives as a Candidate in Mentor Administration.
   - **Stop for Doug:** no stop of its own; it is read in task 1's live check.

3. **Name:** `course` (branch `feat/146-training-mentors-course`).
   - **What it delivers:** a new Mentor Administration staff member takes the course *Mentor Administration* (about 60 minutes) on the Association's training system: applies as their own invented applicant, finds and reads them in the roster with its filters, saves them at Accepted-Provisional, Approved and Active, edits their profile's fields, pauses them and returns them to Active, runs Update Mentor Status and reads the History tab, with a typed checkpoint at the end of each section. Members see this (PI6): a new course in the Training center.
   - **Touches:** `training/mentor-administration-course/course.yaml` and `training/mentor-administration-course/mentor-administration-course.md` (new), written to `training/CLAUDE.md` and UI-26 and UI-27; nothing else.
   - **Depends on:** 1 and 2 released and `TRAINING_MENTORS` on at the Association, because the steps' *You should see* lines are copied from the live screens.
   - **Switch:** none of its own; courses are served behind the existing `TRAINING_COURSES`. To withdraw it, the coordinator removes the folder (or unpublishes it in the central system, if it was copied in).
   - **Changes to a chapter's system:** none by this task. If the central system holds courses by then, copying the course in with `scripts/import_courses_to_central.py` (dry run, then `--apply`) needs Doug's go.
   - **Checks:** `tests/test_course_governance.py` and `tests/test_courses.py` pass with the new folder. Live: a tester walks every step on the Association in one sitting (the nightly reset removes the applicant), signed in as `mentor.admin@bma.test`, and reports any step whose screen differs from the text.
   - **Stop for Doug:** Doug reads the course on the Association's Training center after the tester's walk, before it is announced to staff.

### Check of this section

- Every ruling is carried: TM1, TM3 and TM4 by task 1; TM2 by tasks 1 and 2; TM6 by task 2; TM5 and TM7 by task 3.
- Tasks 1 and 2 share no file (task 2 reads `core/sandbox_addresses.py`, which task 1 writes, hence the dependency); task 3 touches only its own new folder.
- Every change to a chapter's system is named: the switch at the Association (task 1), the optional import into the central system (task 3).
- Every task says how it is switched off.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-20-26 23:06 | Claude (Claude Code, design session) | TM7 recorded; the chosen design, what is left out and the tasks for the coordinator written; the Where we stopped section removed. Plan finished. |
| 0.7 | 12-20-26 23:04 | Claude (Claude Code, design session) | TM6 recorded with its follow-ons; next question TM7. |
| 0.6 | 12-20-26 23:03 | Claude (Claude Code, design session) | TM5 recorded; facts 12 and 13; next question TM6. |
| 0.5 | 12-20-26 22:57 | Claude (Claude Code, design session) | TM4 recorded; the group, History and the future email announced; next question TM5. |
| 0.4 | 12-20-26 22:55 | Claude (Claude Code, design session) | TM3 recorded; fact 11 verified; next question TM4. |
| 0.3 | 12-20-26 22:53 | Claude (Claude Code, design session) | TM2 recorded; fact 11 (the login's password); next question TM3. |
| 0.2 | 12-20-26 22:52 | Claude (Claude Code, design session) | TM1 recorded; the trigger announced; next question TM2. |
| 0.1 | 12-20-26 22:51 | Claude (Claude Code, design session) | First version: problem, facts, first question. |
