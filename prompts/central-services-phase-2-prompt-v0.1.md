# Kickoff prompt — central services, phase 2: signing in to the central screens

Last Updated: 12-12-26 21:18 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-12-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 2 of `prds/central-services-plan.md` (revision 1.1, from Doug's review of 12-12-26). Its one stopping point is **stop 2**, at the end; until then, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/central-services-plan.md` in full, at revision 1.1. Binding for this phase: CS5 (the enrollment token), CS7 (people sign in through their own chapter's application; the central list keys each person by chapter and the chapter's **internal user id, never the user name**; access ends when the chapter sign-in ends; a deleted chapter account takes its central role with it), CS9 (no central-only users: every officer is a chapter member and signs in through their own chapter), CS14 (the roles).
- `central/CLAUDE.md` (with the API versioning rule) and `reporting/CLAUDE.md`: what phase 1 built. The hand-off is a new chapter API endpoint, so it follows the versioning rule: a minor version bump in `central/contract.py`, never an edit to `tests/fixtures/central_api_v1.json`.
- `OPEN-ITEMS.md` #116: stop 1's result and the list of what a central deployment needs to run with no CRM. Item (2) of that list, sign-in, is what this phase solves.
- `core/signin_guard.py` and `assignments/auth.py`: how a page acts only as the person it was opened for, and what a session holds.
- `portal/router.py` (`ROUTE_TEAM_SETTINGS`, `ROUTE_TITLES`, the tiles) and `UI-STANDARDS.md` before any page work.

## What phase 2 builds

1. **The hand-off (CS7).** A *Central services* tile in a chapter's application, shown while `CENTRAL_REPORTING` is on and the chapter is enrolled. A click asks the chapter's own application for a short-lived hand-off, signed with the chapter's enrollment token, naming the chapter, the person's internal user id, name and email, and an expiry. The browser carries it to the central system, which checks the signature against the chapter's token hash, refuses an expired or replayed hand-off in words, and opens a central session for that person. The central session lasts no longer than the hand-off allows a re-check; a person whose chapter sign-in has ended cannot open a new one.
2. **The people list (CS7, CS14).** A central table keyed by chapter and internal user id, holding each person's role: administrator, support team, committee, or member. Every signed-in person of an enrolled chapter is a member by default and needs no row. The administrator's screens gain a People page: the shared grid, *Grant a role* and *Remove a role*, each in a pop-up and recorded with from/to.
3. **The roles' limits.** Phase 1's chapter screens become administrator-only by central role, not by CRM administrator. A member who opens the central screens sees what a member may see, which in phase 2 is a page that says what is coming, never an empty screen.
4. **The first administrator.** Decide how the first central administrator is named when the people list is empty, and announce it at stop 2 unless it passes the two-part test. Whether phase 1's own-sign-in route is kept as a way in, or removed, is part of this decision.
5. Tests for each of the above, including a forged, expired and replayed hand-off, a hand-off from a revoked or suspended chapter, and a chapter ahead of and behind the central system; the full suite passing; a `CHANGELOG.md` entry and a version bump; `central/CLAUDE.md` and `reporting/CLAUDE.md` updated.

Not in phase 2: reports of any kind (phase 3).

## Stop 2

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's test application after he pushes. The Association's application is still both the central system and the enrolled chapter.

1. As the administrator, grant Doug Bower (`doug.bower@mentorsassociation.org`) the central administrator role.
2. Signed in to the Association's application as Doug Bower, open the central screens from the *Central services* tile and see the chapter grid and the People page.
3. Signed in as a real non-admin in a private window (Mark Marketing, `mark.marketing@bma.test`), open the tile and see the member's page, and that the chapter screens and the People page refuse in words.
4. Remove a role and see that person's next request refused in words.

Wait for Doug's result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-12-26 21:18 | Doug | Approved as written. |
| 0.1 | 12-12-26 21:16 | Claude (Claude Code) | Drafted from plan revision 1.1 after stop 1 passed. |
