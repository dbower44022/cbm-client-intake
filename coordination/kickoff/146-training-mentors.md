# Kickoff · 146 — Training mentors get no Google mailbox and no welcome email

Last Updated: 12-20-26 22:45 · Revision 0.1 — change log at the end.

## The line Doug types into a new session

Role: design session. Topic: 146-training-mentors. Read coordination/design-session.md, then /home/doug/Dropbox/Projects/cbm-client-intake/coordination/kickoff/146-training-mentors.md, and begin.

## The problem, in Doug's words

Doug, 12-20-26 22:43 (opened at his word at 22:45: "Open the training-mentor topic now"):

"On a system whose Sandbox address domain is set, Mentor Administration never creates a Google Workspace mailbox for a mentor whose personal email is on that domain; saving such a mentor at Accepted-Provisional skips the Google lookup and create, says in the status window that no account was made because this is a training mentor, and still moves the mentor to Provisional; a CRM login made for such a mentor at Approved or Active sends no welcome email; Update Mentor Status reports such a mentor as a training mentor, not as a missing mailbox; and when the planned enhancement that emails a new mentor's temporary password exists, its email to a training address is stopped by the existing sandbox guard. Doug chose this in chat on 12-20-26 so the Mentor Administration onboarding course can have each trainee save their own applicant at every stage."

Doug has already chosen the behaviour. The design session's job is to confirm the details below with him, one question at a time, and turn the behaviour into a plan with tasks. It does not reopen the choice.

## What is known, and how each fact was verified

The coordinator verified each of these by reading the file named, 12-20-26 22:45.

- **The setting exists.** `SANDBOX_ADDRESS_DOMAIN` (System Settings → Email; `core/config.py`, `core/settings_registry.py`). Empty by default, which changes nothing. Read per call.
- **The guard exists.** `core/sandbox_addresses.py`: `sandbox_domain(settings)` and `is_sandbox_address(...)`. It already stops four paths that do not go out as the mentor's own address (a send as the shared mailbox, a Drive share, a Google group membership, the mailing service's lists) and the session calendar event. Feedback (`feedback/sending.py`, `feedback/alerts.py`), `ambassador/notify.py` and `campaigns/sandbox_demo.py` also read it.
- **Provisioning runs in two stages keyed on `mentorStatus`** (root `CLAUDE.md`, Mentor Administration; Doug's ruling 2026-08-17): `Accepted-Provisional` creates the Google Workspace account and then advances the record to `Provisional`; `Approved` / `Active` creates the EspoCRM login (under the admin service account, `core/admin_client.py`) and never writes the status. Code: `mentoradmin/service.py` and `mentoradmin/router.py`; detail in `mentoradmin/CLAUDE.md`.
- **Update Mentor Status** is `mentoradmin/router.py` (around line 185 and 234): it verifies every mentor's login User and mailbox and reports what it found.
- **The Association's system is a real chapter and the training system** (the guard's own docstring; Association rulings 72 and 77), so its shared mailbox, Drive and group stay switched on; only invented addresses are kept in.

Not verified (the design session reads these):
- Where the "welcome email" at login creation is sent from (the CRM's own new-user mail, or the application's); topic 107, "CRM sends no email", may already have changed it.
- What "the planned enhancement that emails a new mentor's temporary password" is and where it is recorded (search `OPEN-ITEMS.md`).
- What the onboarding course (`training/`) asks a trainee to do at each stage today, and which steps change.

## What to analyse

1. Each of the five behaviours: where in the code it lands, and the exact words the status window and Update Mentor Status show (Doug's wording rules: `UI-STANDARDS.md`).
2. How "a mentor whose personal email is on that domain" is decided (the Contact's email, the profile's personal email field) and what happens to a mentor whose CBM email is already set.
3. What the History tab and the action log record for a skipped mailbox.
4. Whether anything else that creates or checks a mailbox (nightly sweeps, the login-fault check, the readiness card) must also treat a training mentor the same way.
5. The onboarding course steps that this unlocks, and whether the course change is part of this topic or follows it.
6. Tests, and the live check on the Association.

## Deliverable

`prds/146-training-mentors-plan.md` on the design worktree `~/work/146-training-mentors-design` (branch `design/146-training-mentors`), ending in the section "Tasks for the coordinator", each task with its files, tests and whether members see anything (rule PI6).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-20-26 22:45 | Claude (Claude Code, coordinator) | First version, from Doug's topic of 12-20-26. |
