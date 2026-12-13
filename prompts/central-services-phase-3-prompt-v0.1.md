# Kickoff prompt — central services, phase 3: reporting from every page

Last Updated: 12-12-26 23:27 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-12-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 3 of `prds/central-services-plan.md` (revision 1.2). It has two stopping points:

- **Stop 3a, a decision, before the screenshot is built:** the plan's detail 1, how the screenshot is taken. Bring it to Doug with the consequential decision template (a page-drawing script in the browser, with no prompt but not pixel-perfect, or the browser's own screen-capture request, exact but asked each time). Everything that does not depend on it goes on meanwhile.
- **Stop 3, at the end:** the check below.

Between the two stops, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Before choosing a version number or a migration number, read every local branch and worktree as well as `origin/main`: phase 2 found its version taken by an unpushed branch. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/central-services-plan.md` in full. Binding for this phase: CS8 as amended 12-12-26 (Help is the way in), CS10 (what a report captures), CS11 (full details only to the reporter, the support team and the committee, in every screen and every API answer), CS20 (kept by the chapter first, delivered with retries, the chapter's copy of the screenshot deleted once accepted), and the plan's details 1, 7 and 9.
- `central/CLAUDE.md` (the API versioning rule, the hand-off, the roles) and `reporting/CLAUDE.md`: what phases 1 and 2 built. A report is a new chapter API endpoint: a minor version bump in `central/contract.py` with `since`, and the chapter asks `contract.offers` before using it. Never edit `tests/fixtures/central_api_v1.json`.
- `frontend/shared/header.js`, the Help pop-up's *Tell us* section and `reportForm`, and `prds/ui-standards-build-choices.md` choice 44: what Help's two buttons do today (email to the alert address). That path stays wherever central reporting is not available.
- `core/client_errors.py` and `frontend/shared/busy.js`: where the browser's recent failures come from (CS10).
- The V2 delivery worker (`worker.py`, `core/store.py`) and `core/monitoring.py`: the pattern for capture first, delivery with back-off, and an alert.
- `OPEN-ITEMS.md` #116, and `UI-STANDARDS.md` before any page work.

## What phase 3 builds

1. **The way in (CS8, amended).** Help's *Report a defect* and *Request an enhancement* open the central report form while `CENTRAL_REPORTING` is on, the chapter is enrolled, and the central system offers reports. Otherwise they keep emailing, unchanged. *Report a defect* chooses *Problem*, *Request an enhancement* chooses *Idea*; the form lets the member change it.
2. **The form (CS10).** Title; *What were you trying to do?*, *What happened?*, *What did you expect?*; *How urgent is it?*; the warning against typing a client's name. The application adds the chapter, application, page address, record id, version and release tag, the reporter (by internal user id, name and email), the browser, the time, and the browser's last few failures. The screenshot follows stop 3a, shown before sending with a button to remove it. The form follows UI-18 and UI-28.
3. **The chapter's queue (CS20).** The report and its screenshot are saved in the chapter's own database before anything is sent, and the member is told it is saved. The worker delivers with retries and back-off, idempotently (a report delivered twice is stored once). A report stuck past the limit raises the chapter's alert. Once the central system accepts a report, the chapter deletes its copy of the screenshot.
4. **The central side (CS11).** Reports and screenshots stored at the central system, with the visibility rule applied in every answer: full details only to the reporter, the support team and the committee. Phase 4 builds the real screens, but stop 3 needs to see reports arrive, so the central page gains a plain read-only **Reports** tab for the support team, the committee and administrators: the shared grid, and a report's full details in a pop-up. A member sees no Reports tab.
5. **The role on the central page.** Since the shared header replaced the page's own *Signed in as* line, the page no longer says which central role a person holds (found at stop 2). Show it again, inside the page, following UI-30.
6. **Details 7 and 9:** how many browser failures are attached, the screenshot's size limit and how long screenshots are kept, the stuck-report alert's limit, and whether a waiting report can be edited. Decide each and announce it at stop 3, unless it passes the two-part test.
7. Tests for each of the above, including delivery while the central system is switched off and then on again, a repeated delivery stored once, the visibility rule on every answer that shows a report, a chapter whose central system is at API 1.1 falling back to email, and a chapter ahead of the central system. The full suite passing; a `CHANGELOG.md` entry and a version bump; `central/CLAUDE.md`, `reporting/CLAUDE.md` and `OPEN-ITEMS.md` #116 updated.

Not in phase 3: triage, statuses, owners and the committee's views (phase 4); *My reports*, summaries and following (phase 5).

## Stop 3

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's application after he pushes. The Association's application is still both the central system and the enrolled chapter. Check every expected result against what the page actually shows under the shared header and the new look (`UI_LOOK`), not against the page's own HTML: stop 2's runbook described a line the shared header had hidden.

1. As Doug Bower, grant himself the support team role.
2. As Mark Marketing, file a problem from one application and an idea from another, through Help.
3. Switch Central services off at System Settings, file one more report as Mark Marketing, see it saved and waiting, switch Central services on, and see it delivered.
4. As Doug Bower, see all three reports arrive on the Reports tab, each with its context, failures and screenshot; as Mark Marketing, see that the central page shows no Reports tab.

Wait for Doug's result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-12-26 23:27 | Doug | Approved as written. |
| 0.1 | 12-12-26 23:24 | Claude (Claude Code) | Drafted from plan revision 1.2 after stop 2 passed and Doug's ruling on CS8 (option A). |
