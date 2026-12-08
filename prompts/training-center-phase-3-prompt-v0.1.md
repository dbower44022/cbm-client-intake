# Kickoff prompt — the Training center, phase 3: the training record and the home link

Last Updated: 12-08-26 16:24 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-08-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 3 of `prds/training-center-plan.md`. Its one stopping point is **stop 3**, at the end. Between the start and stop 3, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Commit only this session's files, staged and committed in one step, then audit with `git show --stat`. Before taking a version number, read `pyproject.toml` and the top of `CHANGELOG.md` for one another session has already claimed in the working tree. Do not push; Doug pushes. When he says push, list `git log origin/main..main` in one call and push in a separate call, so a commit another session made in between is caught.

## Where phase 2 left things

Phase 2 is v0.409.0 (migration `0060_training_attempt`), pushed 12-08-26. Stop 2 passed on the Business Mentors Association's system on 12-08-26, run by Doug as Kitty Cat (`kitty.cat@bma.test`, Client Administration Team and Mentor Team). `TRAINING_CENTER` is on at the Association and off everywhere else.

What phase 2 added that phase 3 reads:

- `training_completion` has `attempt` and `restarted_at`; the key is (user, course, revision, attempt).
- `service.history(course, completions)` lists one course's completions newest first, with revision, attempt, date and `completedAt`.
- The History pop-up shows each completion's date and time in the member's own time (`when()` in `center.js`), because two completions on one day must not read the same.

Kitty Cat's completions on the Association, read from its database on 12-08-26: *Training reminder test* 2.0, attempts 1 and 2 (17:22 and 17:26 UTC); *Business Evaluation — the training demo* 0.4 (11-21-26). Her record therefore already has three rows to print.

Two traps found on the way:

- **The training report leaves out every `bma.test` sign-in** (v0.364.2). Nothing in phase 3 may use that rule: the record is the member's own, and Kitty Cat must see hers.
- **A reload puts the Training center's Show filter back to Available.** A step page that returns to the Training center sets Show to All again.

## Read first

- `prds/training-center-plan.md` in full: decisions 10, 11 and 12 in § 4, § 5.2 (the record endpoints), phase 3 and stop 3 in § 6.
- `prds/training-app-plan.md`: rulings TR1 to TR12, which this arc does not reopen.
- `training/CLAUDE.md`.
- The `courses/` package: `router.py` (`report_download` is the CSV pattern to follow, including `_cell`, which stops a spreadsheet reading a cell as a formula), `service.py` (`history`, `summary`, `courses`), `store.py` (`completions`), and `frontend/center.html`, `assets/center.js`, `assets/report.js`.
- `core/app.py`, the `/courses/…` page routes (about line 1600): **`/courses/record` must be registered before `/courses/{course_id}`**, as `/courses/report` is, and `GET /api/courses/record` before `GET /api/courses/{course_id}`, or "record" is read as a course id.
- `portal/frontend/home.js`, the Reminders panel (`needRow`, `needMore`, about line 577), and `portal/router.py` where `trainingCenter` is set (about line 302).
- The root `CLAUDE.md`: the conventions (buttons never disabled and never hidden; no links styled as buttons; `busy.js` then `textsize.js` first; `{{org}}` and `{{abbr}}`; no bare `vh`; every grid uses the shared grid `frontend/shared/grid.js`).

## What phase 3 builds

1. **`GET /api/courses/record`** (plan decision 10): the signed-in member's own completions, every course and every attempt, newest first, each with course title, revision, attempt, date and `completedAt`. Same gate as `/mine`, behind `TRAINING_CENTER`, read per request: off, 404. The member's own record only: the endpoint takes no user id.
2. **`GET /api/courses/record.csv`**: the same rows as a CSV download, named for the member and the day, written with `_cell`. Same gate.
3. **What the record does with a course no longer offered** (removed from the repository, or hidden on this deployment by TR8): work out the rule, so that a completion never drops off a person's record, and announce it. The training report's rule (a completion stays, marked) is the precedent.
4. **The page, `/courses/record`**: the header as on the Training center (title *My training record*, *Signed in as*, Home, Training center, Sign out), the rows in the shared grid, a **Print** button and a **Download CSV** button. Printing uses the browser's own print, with a print stylesheet that drops the header buttons and keeps the member's name and the date printed. Each date also shows the time in the member's own time, as History does.
5. **The way in from the Training center**: a *My training record* button in the Training center's header.
6. **The home page link** (plan decision 11): the Reminders panel gains a *Training center* link while `TRAINING_COURSES` and `TRAINING_CENTER` are both on. Course rows in the panel still open the course. Decide where in the panel the link sits so it is found without crowding the rows, and announce it.
7. Tests for each of the above, the full suite passing, a changelog entry and a version bump. No migration is expected; if one turns out to be needed, its revision id is at most 32 characters.

Not in phase 3: the documentation (phase 4).

## Stop 3

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill), published as an artifact like stops 1 and 2, for the check on the Business Mentors Association's system after he pushes. The page:

- signs in as Kitty Cat in a private window and checks the footer version;
- opens the home page's Reminders panel and follows its *Training center* link;
- opens *My training record* from the Training center and checks the three rows named above, newest first, with their revisions, attempts, dates and times;
- prints the record (Print, then the browser's Save as PDF) and checks the printed page;
- downloads the CSV and opens it, checking the rows match the page;
- switches `TRAINING_CENTER` off in System Settings as Admin, in an ordinary window, checks the record page and the Reminders link are gone for Kitty Cat, then switches it back on.

Name every value, every window and every sign-in. Before writing the page, read Kitty Cat's completions from the Association's database again, so the page names the rows she actually has. Wait for Doug's result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-08-26 16:24 | Doug | Approved as written. |
| 0.1 | 12-08-26 16:24 | Claude (Claude Code) | Drafted from plan revision 1.4, after stop 2 passed. |
