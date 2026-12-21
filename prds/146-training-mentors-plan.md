# 146 — Training mentors get no Google mailbox and no welcome email

Last Updated: 12-20-26 22:55 · Revision 0.4 — change log at the end.

## Where we stopped

- **Question last asked (TM4):** whether a trainee must be able to sign in as the training mentor they created (fact 11).
- **Decided:** TM1 (the CBM address on the sandbox domain), TM2 (its own switch, off by default), TM3 (the wording). Announced, not asked: the trigger.
- **Open:** TM4; then History, the temporary-password email, the course.
- **Next question:** TM4.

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

## Rulings

- **TM1 — a training mentor's CBM address is on the sandbox domain.** Doug, 12-20-26 22:52: "a" (option A of: the sandbox domain; the usual CBM domain with no mailbox; no CBM address). The address builder makes firstname.lastname@ the sandbox domain (`pat.trainee@bma.test`), the profile's CBM address holds it, and the login made at Approved or Active takes it as its user name and email. Every trace of a trainee stays on the invented domain, where the existing guard already works.
- **The trigger (announced, follows from Doug's words).** A mentor is a training mentor when the Sandbox address domain is set and the Contact's email (`Contact.emailAddress`, which `CMentorProfile.personalEmail` mirrors) is on it. A training mentor whose CBM address is already set keeps it, and no Google lookup or create is made for them whatever it holds: Doug's words are "never creates a Google Workspace mailbox for a mentor whose personal email is on that domain".
- **TM2 — its own switch, off by default.** Doug, 12-20-26 22:53: "a" (option A of: its own switch; the Sandbox address domain alone). A new System Settings switch, off by default, turns the behaviour on; it acts only where the Sandbox address domain is also set. Turning it off restores today's behaviour and leaves the four existing sandbox guards untouched. Needs its row in the setup test fixture.
- **TM3 — the wording.** Doug, 12-20-26 22:55: "yes", to this draft (Pat Trainee, `pat.trainee@bma.test`, as the example):
  - Accepted-Provisional window, in place of the Google lines: "Pat Trainee is a training mentor, so no email account was made. Their mentor address is pat.trainee@bma.test." Then "Status set to Provisional." (unchanged). Final line: "Pat Trainee is ready as a training mentor, with no email account."
  - Approved or Active window, in place of "Created login … and sent a welcome email.": "Created the login pat.trainee@bma.test in Mentor Team. No welcome email was sent, because Pat Trainee is a training mentor." ("Mentor Team" stands for the team the login is created in.)
  - Update Mentor Status: the mailbox column reads "training mentor, no email account"; the mentor is left out of the "have no email account yet" banner; the page's after-save check opens the window once, to advance the status and say why.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.4 | 12-20-26 22:55 | Claude (Claude Code, design session) | TM3 recorded; fact 11 verified; next question TM4. |
| 0.3 | 12-20-26 22:53 | Claude (Claude Code, design session) | TM2 recorded; fact 11 (the login's password); next question TM3. |
| 0.2 | 12-20-26 22:52 | Claude (Claude Code, design session) | TM1 recorded; the trigger announced; next question TM2. |
| 0.1 | 12-20-26 22:51 | Claude (Claude Code, design session) | First version: problem, facts, first question. |
