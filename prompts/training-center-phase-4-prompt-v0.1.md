# Kickoff prompt — the Training center, phase 4: the documentation

Last Updated: 12-09-26 00:03 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-09-26; run in the session that drafted it (Doug's choice).** Otherwise, start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session writes phase 4 of `prds/training-center-plan.md`, the last phase. Its one stopping point is **stop 4**, at the end: Doug approves the documentation, and the arc closes. Between the start and stop 4, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Commit only this session's files, staged and committed in one step, then audit with `git show --stat`. Do not push; Doug pushes. When he says push, `git fetch`, list `git log origin/main..main` in one call and push in a separate call, so a commit another session made in between is caught. Phase 4 changes documents only, so it takes no version number and no changelog entry.

## Where phase 3 left things

Phases 1 to 3 are live: v0.406.0 (the list), v0.409.0 (retakes and history, migration `0060_training_attempt`) and v0.411.0 (my training record and the home page link). Stops 1, 2 and 3 passed on the Business Mentors Association's system on 12-08-26, run by Doug as Kitty Cat (`kitty.cat@bma.test`). `TRAINING_CENTER` is on at the Association and off everywhere else.

None of it is in a guide yet. `training-courses.md` (revision 1.2, published to the documentation site) still describes the older course list at `/courses/` and nothing of the Training center.

## Read first

- `prds/training-center-plan.md` in full: the rulings TC1 and TC2, decisions 1 to 12, § 5, and the change log rows 1.1 to 1.6, which hold the rules announced during the build.
- `training-courses.md` in full, and its change log.
- `training/CLAUDE.md`: § *Courses served by the application*, *The folder: two files*.
- The pages as built, so the guide names what a member sees: `courses/frontend/center.html`, `record.html`, `assets/center.js`, `assets/record.js`; the home page's account menu and Reminders panel in `portal/frontend/home.js`; the two settings' rows in `core/settings_registry.py` (their exact labels and help text).
- `courses/catalog.py` for `teams:` and the reserved ids.
- `scripts/publish_docs.py`: `training-courses.md` is a published twin. Its live copy must not carry a live `@cbmentors.org` address or a credential.
- The root `CLAUDE.md` documentation conventions, the Writing Register and Terminology Precision blocks, and memory notes `docs-one-line-per-paragraph` and `guide-uses-reader-words-not-dev-terms`.

## What phase 4 writes

1. **`training-courses.md`, Part 1 (members)**: the Training center. Where it opens (the menu under your name on the new home page, and the Reminders panel's *Training center* link); the groups by team and the *Also for* line; the Show filter (Available, Completed, All) and that a reload puts it back to Available; the search box; the *New*, *Updated* and *Draft* markers and the length; the status words; Start, Continue and Open; Other actions ▾ with Restart and History, and what Restart clears and keeps; *Reminder off* and Remind me again; my training record, its Print and its Download CSV, and that a completion never drops off it (*No longer offered*). Say what a member sees when the Training center is off: the older course list, as today. Rewrite *Finding your courses* so the two are not described twice.
2. **`training-courses.md`, Part 2 (the report team)**: the *Training report* button in the Training center's header, for that team only; and that a retake is counted once, by the newest completion.
3. **`training-courses.md`, Part 3 (administrators)**: the two settings, *Training center* (`TRAINING_CENTER`) and the *new for* setting (`TRAINING_NEW_DAYS`, default 30), in that part's existing style, with their labels as `core/settings_registry.py` gives them. **Decided in this prompt:** the plan's § 6 names "the System Settings guide" for them, but `SYSTEM-SETTINGS-SETUP.md` documents no individual feature setting, and every other training setting is in this Part 3. They go here, and `SYSTEM-SETTINGS-SETUP.md` is not changed. Record that in the plan's change log.
4. **`training/CLAUDE.md`**: `teams:` in `course.yaml` (TC1 and decision 1: it changes the group only, never who may take the course; naming none of the member's teams, it is ignored), with an example line in the YAML block; and `center` and `record` added to the reserved ids sentence.
5. **The plan**: the status line and a change log row; § 6 phase 4 marked written. **`OPEN-ITEMS.md` #108** and the root `CLAUDE.md` *Current status* block for v0.406.0: brought up to date, the block trimmed to what stays true once the arc closes.
6. Every document changed gets its revision bumped and a change log row, with `Last Updated` from `date`. Run `uv run python scripts/publish_docs.py` and confirm `training-courses.md` is the only twin that drifts.

Not in phase 4: any code. A defect found while writing is reported at stop 4, not fixed.

## Stop 4

Commit, then publish `training-courses.md` as a private artifact page for Doug's review (it reads better than the Markdown), and list in the reply every section changed in each document. Wait for Doug's approval. **Only after he approves and says so**, publish the twin to the documentation site with `uv run python scripts/publish_docs.py --publish training-courses.md` (that site is public), run the check again to show no drift, and close #108 and the plan's status.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 00:03 | Doug | Approved as written; run in this session. |
| 0.1 | 12-08-26 23:48 | Claude (Claude Code) | Drafted from plan revision 1.6, after stop 3 passed. |
