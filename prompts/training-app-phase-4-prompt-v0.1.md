# Kickoff prompt — the training application, phase 4: mentor onboarding

Last Updated: 12-02-26 00:23 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-02-26.** Start a fresh Claude Code
session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read
this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds
phase 4 of `prds/training-app-plan.md`, ruling TR10. Its stopping points are
**stop 4a**, after the test mentor for stop 4 is prepared and before any
CRM record is changed, and **stop 4**, at the end. Between them, work
proceeds without asking, except for a decision that passes the two-part
test.

The first reply states the operating mode and the `CLAUDE.md` files loaded.
Open every reply with the local time from `date`. Raise `OPEN-ITEMS.md` #87
(the Association's baseline re-capture) at the start, as every session
touching the Association does.

**Other sessions work in this checkout.** Commit only this session's files,
staged and committed in one step, then audit with `git show --stat`. Do not
push unless Doug asks.

## Read first

- `prds/training-app-plan.md`: TR4, TR8, TR10, decision 12, design § 5.5,
  the `training_onboarding_write` table in § 6, phase 4 in § 7.
- The `courses/` package as phases 1 to 3 built it (v0.362.0 to v0.364.2):
  `catalog.py` (the `onboarding` key is already read), `store.py` (the
  `training_onboarding_write` table already exists, migration
  `0054_training_courses`), `service.py` (`courses`, hidden courses,
  `left_out`), and `router.py` (the completion endpoint).
- `core/action_log.py` (`record_action`, `log_action`) and `core/history.py`
  (`snapshot`, `field_details`): ruling Q5.4, every write records its old and
  new values, so the tick shows on the mentor profile's History tab in
  Mentor Administration rather than as "In the CRM directly". The root
  `CLAUDE.md` § *History tab and activity page*.
- `mentoradmin/service.py`: `trainingCompleted` is one of the completeness
  rules and an editable field, so a tick changes the profile's completeness.
- `training/CLAUDE.md` (the course format) and `training/reminder-test/`
  (the test course phase 2 made).

## What was read live on 12-02-26, before this prompt

On the Business Mentors Association's CRM, with the applications' key:
`CMentorProfile.trainingCompleted` (bool) and `trainingCompletionDate`
(date) exist, and neither is Read-only, so an API write will store. 26
mentor profiles are already ticked, **every training sign-in included**
(the seeder `scripts/sandbox/seed_training_data.py` ticks them). Four are
not: Test Mentor BMA DELETE-ME, Yusuf Karim, Owen Pryce and Claudia
Reinhart, none of them linked to a sign-in. crm-test and Cleveland's
production were not read (no credential file on this computer); read them
from inside the container or with Doug's credential file before stop 4.
The feature must feature-detect both fields from metadata and stay dark
where either is missing.

## What phase 4 builds

1. **A mentor onboarding test course**, `training/onboarding-test/`, with
   `onboarding: mentor`, two steps and one checkpoint, in the shape of
   `training/reminder-test/`. It must be listed in `TRAINING_HIDDEN_COURSES`
   on every deployment but the Association before Training courses is
   switched on anywhere else, exactly like `reminder-test` (#92). Otherwise
   a mentor completing it there would get their box ticked.
2. **The tick** (§ 5.5). After a completion, if the course is marked
   `onboarding: mentor` and the person has a `CMentorProfile` (found by
   its assigned user, matched in Python, never a `where` on
   `assignedUserId`), the application checks whether every onboarding course
   is completed at its current significant revision. Hidden courses do not
   count (they are nobody's, TR8). If all are complete and the box is not
   already ticked, it writes `trainingCompleted = true` and
   `trainingCompletionDate` (today, chapter time) under the org-wide key,
   reads the record back, and records the change through
   `core/action_log.py` with old and new values. It only ever sets the box,
   never clears it (TR10).
3. **Best effort.** A refused or failed write never fails the completion:
   it is shown in words on the completion screen, kept in
   `training_onboarding_write` with its outcome, and retried at the
   person's next completion. A 404 (the profile is gone) is a fact to
   state, not a warning (root `CLAUDE.md`, the 403-versus-404 gotcha).
4. Tests (each case above, the feature detection, a hidden onboarding
   course, a person with no mentor profile, an already ticked box, a
   refused write, the retry), the full suite passing, a changelog entry and
   a version bump.

## Stop 4a

Before any CRM record is changed, propose how stop 4 gets a mentor whose
box is unticked and who has a sign-in. Every training sign-in is ticked
today. The likely route is a small script (dry run by default) that unticks
one training mentor's box, Matt Mentor's for instance, on the Association
only; say what it changes, how it is undone, and that the record joins
#87's list. Wait for Doug's choice.

## Stop 4

Commit, then hand Doug a step-by-step page (the `instruction-discipline`
skill, built with `scripts/build_runbook.py`) for the check on the
Association. It names every sign-in by display name and username, never
"yourself", and starts each window's section by checking who *Signed in
as* reads. As the test mentor in a private window: complete the onboarding
test course. Then, as Doug Bower (`doug.bower@mentorsassociation.org`) in
a normal window: Mentor Administration, the test mentor's profile, the
Training completed box ticked with today's date, and the History tab row
naming the change with its old and new values. Read the CRM yourself
before and after, and do not ask Doug to read what you can. Wait for his
result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-02-26 00:23 | Doug | Approved as written. |
| 0.1 | 12-02-26 00:22 | Claude (Claude Code) | Drafted after stop 3 passed (12-02-26), with the live read of the two fields on the Association's CRM. |
