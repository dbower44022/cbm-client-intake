# Kickoff prompt — central services, phase 4: the support team's and the committee's screens

Last Updated: 12-13-26 00:27 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-13-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 4 of `prds/central-services-plan.md` (revision 1.3). It has two stopping points:

- **Stop 4a, decisions, before the status sets are built:** the two questions CS13 still leaves to Doug, *In progress* and the computed *Live at your chapter*, and the plan's detail 6 (whether an urgent problem may go to an out-of-turn release, and who decides). Bring each to Doug with the consequential decision template, one at a time. Everything that does not depend on them goes on meanwhile.
- **Stop 4, at the end:** the check below.

Between the two stops, work proceeds without asking, except for a decision that passes the two-part test. Details 4 and 5 (whether enhancements carry a priority; whether the reporter sees the owner's name; bulk reassignment) and the deferred part of detail 7 (how long a closed report's screenshot is kept) are decided by Claude and announced at stop 4, unless one passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Before choosing a version number or a migration number, read every local branch and worktree as well as `origin/main`. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/central-services-plan.md` in full. Binding for this phase: CS11 (full details only to the reporter, the support team and the committee), CS13 (the two status sets, *Needs information* and its closing clock, *As designed*), CS14 (who changes which status), CS15 (target release), CS16 (priority), CS17 (one owner, handed over automatically), CS18 (the conversation; internal notes are a detail to settle here), CS19 (the one-line summary written at triage), and the plan's details 4 to 7.
- `central/CLAUDE.md` and `reporting/CLAUDE.md`: what phases 1 to 3 built, the API versioning rule, `reports.can_see`, and the report's context. A new chapter API endpoint or answer field is a minor version bump in `central/contract.py`; never edit `tests/fixtures/central_api_v1.json`.
- `UI-STANDARDS.md` (revision 0.35 or later) before any page work: the grid, search and filters (UI-5, UI-22, UI-31, UI-37), the View screen and its tabs (UI-25, UI-36), editing (UI-28), pop-ups (UI-18), buttons (UI-20).
- `OPEN-ITEMS.md` #116.

## What phase 4 builds

1. **The report grid** on the central page's Reports tab, replacing phase 3's read-only list: filters by kind, status, chapter, priority, owner and target release, with the shared grid's search and memory (UI-31).
2. **A report's page** (UI-25, UI-36): the two status sets with each change limited by role (CS13, CS14), *Needs information* with its 30-day clock from when the reporter first sees the question, *As designed* and conversion to an idea; the one-line summary at triage (CS19); priority (CS16); owner and its automatic hand-over (CS17); target release (CS15); duplicate linking; internal notes; the conversation (CS18), written by the support team here and answered by the reporter in phase 5; the change history, with every status change logged.
3. **The committee's review view:** what is new, what is under review, what waits on its reporter, and what missed its target release.
4. **What the API carries for phase 5,** so the chapter's *My reports* can be built next: the reporter's own reports with status, target and conversation, and the triaged summaries (CS19), each answer through `reports.can_see` or the summary rule. Built and tested here; the chapter's screens are phase 5.
5. Tests for each of the above, including every status change by every role (allowed and refused), the visibility rule on every new answer, the closing clock, and a chapter behind the central system (API 1.2) still delivering reports. The full suite passing; a `CHANGELOG.md` entry and a version bump; `central/CLAUDE.md` and `OPEN-ITEMS.md` #116 updated.

Not in phase 4: *My reports*, the network's summaries, following and support in the chapter's application, and Reminders (phase 5).

## Stop 4

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's application after he pushes. Check every expected result against what the page actually shows under the shared header and the new look, not against the page's own HTML.

1. As Doug Bower (Administrator and Support team, from stop 3), triage the three reports from stop 3: confirm the problem, write its summary, set its priority, mark the idea *Under review*, and close the test report as a duplicate of the first.
2. Grant a second person the Committee role; as that person, approve the idea and plan it for a release, and schedule the problem for a release.
3. As Doug Bower, ask the reporter a question (*Needs information*) and see the report wait on its reporter in the review view.
4. As Mark Marketing, see that the central page still shows no Reports tab, and that the API refuses him every report but his own.

Wait for Doug's result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-13-26 00:27 | Doug | Approved as written. |
| 0.1 | 12-13-26 00:27 | Claude (Claude Code) | Drafted from plan revision 1.3 after stop 3 passed. |
