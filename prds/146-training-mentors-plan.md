# 146 — Training mentors get no Google mailbox and no welcome email

Last Updated: 12-20-26 23:04 · Revision 0.7 — change log at the end.

## Where we stopped

- **Question last asked (TM7):** what the course covers: the joining path only, or the whole of Mentor Administration.
- **Decided:** TM1 to TM6. Announced, not asked: the trigger, the members group, History, the future temporary-password email, which forms accept a training address.
- **Open:** TM7; then the course's length and checkpoints, the plan's tasks.
- **Next question:** TM7.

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

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.7 | 12-20-26 23:04 | Claude (Claude Code, design session) | TM6 recorded with its follow-ons; next question TM7. |
| 0.6 | 12-20-26 23:03 | Claude (Claude Code, design session) | TM5 recorded; facts 12 and 13; next question TM6. |
| 0.5 | 12-20-26 22:57 | Claude (Claude Code, design session) | TM4 recorded; the group, History and the future email announced; next question TM5. |
| 0.4 | 12-20-26 22:55 | Claude (Claude Code, design session) | TM3 recorded; fact 11 verified; next question TM4. |
| 0.3 | 12-20-26 22:53 | Claude (Claude Code, design session) | TM2 recorded; fact 11 (the login's password); next question TM3. |
| 0.2 | 12-20-26 22:52 | Claude (Claude Code, design session) | TM1 recorded; the trigger announced; next question TM2. |
| 0.1 | 12-20-26 22:51 | Claude (Claude Code, design session) | First version: problem, facts, first question. |
