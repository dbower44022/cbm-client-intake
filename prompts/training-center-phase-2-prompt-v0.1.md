# Kickoff prompt — the Training center, phase 2: retakes and history

Last Updated: 12-08-26 01:19 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-08-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 2 of `prds/training-center-plan.md`. Its one stopping point is **stop 2**, at the end. Between the start and stop 2, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Commit only this session's files, staged and committed in one step, then audit with `git show --stat`. Before taking a version number, read `pyproject.toml` and the top of `CHANGELOG.md` for one another session has already claimed in the working tree. Do not push; Doug pushes.

## Where phase 1 left things

Phase 1 is v0.406.0, with the signed-in corner moved to the top right in v0.408.1. Stop 1 passed on the Business Mentors Association's system on 12-08-26, run by Doug as Kitty Cat (`kitty.cat@bma.test`, Client Administration Team and Mentor Team). `TRAINING_CENTER` is on at the Association and off everywhere else. Phase 1 left the place for Restart and History in Other actions ▾ empty.

One thing stop 1 taught: a reload puts the Show filter back to Available, which hides completed courses and can empty a whole panel. That is by design (plan decision 5). A step page for stop 2 sets Show to All after every reload.

## Read first

- `prds/training-center-plan.md` in full: decisions 6 and 7 in § 4, § 5.1 (the buttons), § 5.2 (the restart endpoint), phase 2 and stop 2 in § 6.
- `prds/training-app-plan.md`: rulings TR1 to TR12, which this arc does not reopen. TR4 (due again) and TR10 (onboarding ticks *Training completed*) both read completions.
- `training/CLAUDE.md`.
- The `courses/` package in full. In particular:
  - `store.py`: `training_completion` and its key `uq_training_completion` (user, course, revision); `complete`, whose `on_conflict_do_nothing` makes a second press at the same revision return the first row; `clear_items`.
  - `service.py`: `current_completion`, `status`, `due`, `markers`, `center`, and the report's counting.
  - `onboarding.py`: what a completion triggers.
  - `router.py` and `frontend/assets/center.js`, `course.js`.
- `alembic/versions/0054_training_courses.py` (where the key was made) and the newest migration (`0059_password_link.py` when this prompt was written). **An Alembic revision id is at most 32 characters**; a test checks it.
- The root `CLAUDE.md`: the conventions (buttons never disabled and never hidden; no links styled as buttons; Other actions ▾; every action in a pop-up, never the browser's confirm or alert; `busy.js` then `textsize.js` first; `{{org}}` and `{{abbr}}`; no bare `vh`).

## What phase 2 builds

1. **The migration.** Add an attempt number to `training_completion` and to its unique key, so the key becomes (user, course, revision, attempt). Every existing row is attempt 1. The downgrade is written and tested.
2. **The restart endpoint**, `POST /api/courses/{id}/restart` (plan decision 6). It clears the member's ticks and answers at the course's current revision and keeps every completion. Same gate as `/mine`, behind `TRAINING_CENTER`. Refused, with a message saying why, when the course is not completed at its current revision.
3. **A second completion after a restart.** Finishing a restarted course records a new completion with the next attempt number and its own date. **The double-press guard must survive:** a second press of Finish with no restart in between still returns the first row. Work out the rule that tells the two apart, test both cases, and announce it.
4. **What reads a completion keeps working.** Due again (TR4), the markers, onboarding (TR10, which must not tick twice or fail on a second completion) and the training report. The training report keeps counting a person once per course, by their newest completion (plan decision 6).
5. **The status while retaking.** A course restarted but not yet finished reads *In progress* with its tick count and the button Continue, not Completed. Its earlier completions stay in History.
6. **The pop-ups.** Other actions ▾ on a course row holds **Restart** (completed courses only) and **History** (any course with at least one completion). Restart opens a pop-up saying what it clears (your ticks and answers at this revision) and what it keeps (every completion and its date), with Restart and Cancel. History opens a pop-up listing every completion of the course, newest first, with its revision, attempt and date. Both follow the Manage view's action rules.
7. **The course page**, if it shows a completed course as finished, lets a restarted course be worked again from its first step.
8. Tests for each of the above, the full suite passing, a changelog entry and a version bump.

Not in phase 2: the training record page and the Reminders panel link (phase 3); the documentation (phase 4).

## Stop 2

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's system after he pushes. The page:

- signs in as Kitty Cat in a private window and opens the Training center from the menu under her name;
- sets Show to All;
- finishes *Training reminder test* (about 2 minutes, not started for Kitty Cat at stop 1), so a short course is completed; *Business Evaluation — the training demo* is 90 minutes and is not retaken;
- restarts *Training reminder test* through Other actions ▾, reading the pop-up's words first;
- checks the row now reads *In progress* with Continue;
- finishes it again and checks History lists two completions with two dates;
- as a member of the report team, opens the training report and checks that Kitty Cat is counted once for that course.

Name every value, every window and every sign-in, and check before writing the page that the course to retake is still completed for Kitty Cat. Wait for Doug's result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-08-26 01:19 | Doug | Approved as written. |
| 0.1 | 12-08-26 01:12 | Claude (Claude Code) | Drafted from plan revision 1.2, after stop 1 passed. |
