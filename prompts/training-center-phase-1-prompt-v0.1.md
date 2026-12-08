# Kickoff prompt — the Training center, phase 1: the list

Last Updated: 12-07-26 22:44 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-07-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 1 of `prds/training-center-plan.md`. Its one stopping point is **stop 1**, at the end; between the start and stop 1, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Commit only this session's files, staged and committed in one step, then audit with `git show --stat`. Do not push; Doug pushes.

## Read first

- `prds/training-center-plan.md` in full: rulings TC1 and TC2, the decisions in § 4, the design § 5, phase 1 in § 6.
- `prds/training-app-plan.md`: rulings TR1 to TR12, which this arc does not reopen.
- `training/CLAUDE.md`, and `training-courses.md` for how members use courses today.
- The `courses/` package in full: `catalog.py`, `service.py` (`routes_for`, `status`, `due`, `dismissed`, `summary`), `router.py` (`GET /mine`, `/remind`), `frontend/index.html` and its script — the page this phase reworks.
- `portal/router.py` `_apps_for` (the team gate of each application) and `portal/frontend/home.js` (the account menu, where My settings is added).
- The root `CLAUDE.md`: the conventions (`busy.js` then `textsize.js` first, `panel.css`, `{{org}}` and `{{abbr}}`, buttons never disabled, no bare `vh`, no links styled as buttons, Other actions ▾, pop-ups never the browser's confirm), and the System Settings section.
- `setup/CLAUDE.md`, and the memory on the setup fixture: every new setting needs its row in `tests/fixtures/setup_payload_before_integrations.json`.

## What phase 1 builds

1. The switch `TRAINING_CENTER` (off) and the setting `TRAINING_NEW_DAYS` (30), each on the System Settings page with its fixture row. Both read per request.
2. `courses/catalog.py`: the optional `teams:` list in `course.yaml`, and the date each significant revision was first published, read from the change log's first row at that revision.
3. `service.groups` (plan decisions 1 to 3): a course's worked-out team for each application it lists, from that application's gate setting; `teams:` replacing it when the member belongs to a team it names; one listing per course under the member's first matching group, with the other groups as "Also for". The route-to-gate-setting map is one table beside `_apps_for`, with a test that every route a course may list is in it.
4. The markers: *New* (decision 4), *Updated* (due again, TR4) with its change log line, *Draft* at 0.x, minutes.
5. `GET /api/courses/center`: groups, each course's summary, status, markers, change line and dismissal, and `reportAllowed`. Same gate as `/mine`.
6. The page at `/courses/` while the switch is on (§ 5.1): the header with the report link, the filter (Available, Completed, All), the search box, the group panels, each row's buttons — Start, Continue, Open; Remind me again on a dismissed reminder (the existing `/remind` endpoint). Restart and History are phase 2: leave their place in Other actions ▾ empty. With the switch off, `/courses/` is unchanged.
7. The menu entry "Training center" in the home page's account menu, above My settings, while `TRAINING_COURSES` and `TRAINING_CENTER` are both on; the home payload says whether.
8. Tests for each of the above, the full suite passing, a changelog entry and a version bump.

Not in phase 1: restart, retakes, the migration and the History pop-up (phase 2); the training record and the Reminders panel link (phase 3); the documentation (phase 4).

## Stop 1

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's system after he pushes: switch on `TRAINING_CENTER` at System Settings; then, signed in as a real non-admin training sign-in that belongs to at least two teams (read its teams on the CRM first and name it in the page), open the Training center from the menu under the name and check the groups, the "Also for" line, the filter, the search, and a course with `teams:` set (give one test course a `teams:` line for this). Wait for his result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-07-26 22:45 | Doug | Approved as written. |
| 0.1 | 12-07-26 22:44 | Claude (Claude Code) | Drafted from plan revision 1.0, approved by Doug 12-07-26. |
