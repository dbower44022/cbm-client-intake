# Kickoff prompt — the Training center as one grid, phase 1: governance

Last Updated: 12-09-26 13:45 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-09-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 1 of `prds/training-center-grid-plan.md`. Its one stopping point is **stop 1**, at the end; between the start and stop 1, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Commit only this session's files, staged and committed in one step, then audit with `git show --stat`. Check the top `CHANGELOG.md` heading on `origin/main` before taking a version number. Do not push; Doug pushes.

## Read first

- `prds/training-center-grid-plan.md` in full: rulings TCG1 to TCG7, the decisions in § 4, § 5.5 (the governance tests), phase 1 in § 6.
- `prds/training-center-plan.md`: ruling TC1, which TCG6 amends, and decision 1.
- `prds/training-app-plan.md`: rulings TR1 to TR12, not reopened; TR2 (access follows the applications) and TR8 (hidden courses) matter here.
- `training/CLAUDE.md` in full, and every `training/*/course.yaml` and its course Markdown.
- `courses/catalog.py` and `courses/service.py` (`course_teams`, `may_take`, `routes_for`); `portal/router.py` `ROUTE_TEAM_SETTINGS` and `route_teams`.
- The guides each course lists under `guides:`, enough to say what the course teaches and which applications it covers.

## What phase 1 builds

1. `courses/catalog.py`: reads a required `summary:` (one or two plain sentences, branded with `{{org}}` and `{{abbr}}` like the title) and makes `teams:` required. A course missing either is not served, and is logged naming the missing line.
2. The governance tests of plan § 5.5, in one module over `training/`: a non-empty summary; a `teams:` line; no mismatch (each named team opens at least one of the course's applications by the default settings, with an application for administrators only counting as the *CRM administrators* group); every folder under `training/` holds a `course.yaml`, apart from folders the test lists as not courses (`prompts/`).
3. For each of the seven served courses, a drafted `summary:`, `teams:` and `applications:` list, written into its `course.yaml`. Review each course's applications under plan decision 6 (a course lists every application whose work it teaches). For *Writing email templates* the candidates are Client Management, Partner Management, Funder Management and Submission Admin, beside Event Administration; propose only those whose screens the course actually teaches. A change to a course's applications changes who may take it and who is reminded; say so per course.
4. For `training/chapter-news-course/` and `training/events-marketing-manager/`: read each, and propose either a served course (its `course.yaml` drafted) or a move out of `training/` (where to). Make no move before stop 1.
5. The two test courses (Training reminder test, Mentor onboarding test) get `summary:` and `teams:` too, so the tests pass on them.
6. Until phase 2 retires the grouping, the Training center's panels use the required `teams:`; note in the changelog entry that the panels may regroup when this is pushed.
7. Tests for the catalog changes, the full suite passing, a changelog entry and a version bump.

Not in phase 1: the flat list, the outline request (phase 2); the grid page (phase 3); the documentation (phase 4) — but add the two required lines to the example `course.yaml` in `training/CLAUDE.md`, because a writer working from it would otherwise produce a course the catalog refuses.

## Stop 1

Commit, then publish one review page (an artifact) for Doug: one section per course with its title, the drafted summary, teams and applications, what changes for members (who can now take it, who is now reminded), and Approve or Change for each; then one section per loose folder with the proposal. Wait for his answers. Apply every change he asks for, re-run the suite, and commit before closing the phase. Nothing is pushed by this session.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 13:45 | Doug | Approved as written, with plan revision 1.0. |
| 0.1 | 12-09-26 13:45 | Claude (Claude Code) | Drafted from plan revision 0.1. |
