# Kickoff prompt — central services, phase 5: the member's side

Last Updated: 12-13-26 02:04 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-13-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 5 of `prds/central-services-plan.md` (revision 1.4). It has two stopping points:

- **Stop 5a, decisions, before the screens are built:** the plan's detail 8 (whether support counts are shown to members) and CS19's open detail (whether followers get Reminders on status changes), each brought to Doug with the consequential decision template, one at a time, only if it passes the two-part test; otherwise decided and announced at stop 5. Everything that does not depend on them goes on meanwhile.
- **Stop 5, at the end:** the check below.

Between the two stops, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Before choosing a version number or a migration number, read every local branch and worktree as well as `origin/main`. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/central-services-plan.md` in full. Binding for this phase: CS11 (full details only to the reporter, the support team and the committee), CS13 (*Needs information* and its clock, which starts when the reporter first sees the question), CS18 (the conversation inside the application, new messages in Reminders, no email), CS19 (own reports in full, others only as a triaged summary, the similar-report suggestions, *This is my problem too*, following and support), CS20 (*waiting to send*, and "central services are unavailable" when the central system is down), and stop 4a's *Live at your chapter*.
- `central/CLAUDE.md` and `reporting/CLAUDE.md`: what phases 1 to 4 built, the API versioning rule, `reports.can_see`, `triage.summarised`, `triage.reporter_view` and `triage.summary_view`, and the chapter's `reporting.service.ask_central`. A new chapter API endpoint or answer field is a minor version bump in `central/contract.py`; never edit `tests/fixtures/central_api_v1.json`.
- `UI-STANDARDS.md` (revision 0.35 or later) before any page work: the grid, search and filters (UI-5, UI-22, UI-31, UI-37), the View screen and its tabs (UI-25, UI-36), pop-ups (UI-18), buttons (UI-20), Reminders (UI-19).
- `portal/needs.py` and `prds/home-page-plan.md`: how the home page's Reminders are built, and the rule that a reminder is dismissible and stored on the server.
- `OPEN-ITEMS.md` #116.

## What phase 5 builds

1. ***My reports* in the chapter's application:** the member's own reports in full (CS19), each with its status, target release, the version it shipped in and whether it is live at their chapter, and its conversation, where the member answers a question (the API's `report_reply`; opening a report calls `report_seen`, which starts the 30-day clock). A report saved at the chapter and not yet delivered shows as *waiting to send* (CS20). When the central system cannot be reached, the page says so in words.
2. **The network's reports:** every triaged report across the network, shown only by its summary (`report_summaries`), with search and filters by kind and status.
3. **The report form's suggestions:** as the member types a title, similar triaged reports appear by their summaries, with *This is my problem too*, which makes the member a follower and adds their support instead of filing a new report (CS19). The committee sees the support count on the central screens.
4. **Following and support:** a member follows any triaged report; following, support and their counts are new central API fields and endpoints (a minor version bump), each answer still through `reports.can_see` or `triage.summarised`.
5. **Reminders:** a new message on a member's report, a question waiting on them, and (by stop 5a's answer) a status change on a report they follow, on the home page's Reminders, each dismissible (UI-19). The owner's alerts (comments, missed targets) on the central screens, as phase 4 announced.
6. Tests for each of the above, including the visibility rule on every new answer, a chapter whose central system is older (API 1.3) keeping the new parts dark, and the central system down. The full suite passing; a `CHANGELOG.md` entry and a version bump; `central/CLAUDE.md`, `reporting/CLAUDE.md` and `OPEN-ITEMS.md` #116 updated.

Not in phase 5: the production central deployment, the guides, and the ClickUp and deployment guide updates (phase 6).

## Stop 5

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's application after he pushes. Check every expected result against what the page actually shows under the shared header and the new look, not against the page's own HTML.

1. As Mark Marketing, a real non-admin member, open *My reports*, see the stop 4 question waiting on him, and answer it; as Doug Bower, see the report return to *Scheduled*.
2. As Mark Marketing, follow a triaged report, and see a status change on it reach Reminders.
3. As Mark Marketing, type a title like an existing report's and use *This is my problem too*; as Doug Bower, see the support count.
4. As Mark Marketing, confirm that another member's *New* report is not shown, and that a triaged one shows only its summary.

Wait for Doug's result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-13-26 02:04 | Doug | Approved as written. |
| 0.1 | 12-13-26 01:58 | Claude (Claude Code) | Drafted from plan revision 1.4 after stop 4 passed. |
