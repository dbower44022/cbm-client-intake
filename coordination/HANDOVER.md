# Coordinator handover

Last Updated: 12-15-26 13:40 · Revision 1.9 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-15-26 13:40

- **Live on both systems (read 12:51, healthy):** v0.484.2 (`d13e5114`, pushed 12:46): Funder Management names its status column (`sessions/config.py`, `SPONSOR.list_status_key`), the live cause of the missing Filter there; v0.484.1's repair (Status declared by `field`) was needed too but did not cure the live page. **New on every system:** Funder Management's Filter offers Status wherever a funder has a status. Before it on 12-15-26: v0.475.0 to v0.484.1. Confirm from `/healthz` and `git log origin/main -1`, never from this page. Live-checked: tasks 1 and 3 of topic 136; topic 137's tasks 1 and 2 with `FILTER_FORMS` on (seven grids passed 12:09 to 12:15). Not live-checked: 0.476.0's dashboard tables; topic 136's tasks 4 to 8.
- **Chapters (the `release` branch):** v0.461.0.
- **Running:** no helper. **Topic 137, task 3, rule, is BUILT and waits for Doug's read of the new UI-31 text (asked 12-15-26 13:57):** worktree `~/work/137-filter-consistency-rule`, branch `feat/137-filter-consistency-rule`, seven commits from v0.484.2, tip `ece4b487`; its full run 6,741 passed; NOT merged. The UI-31 text is commit `733b70e6` alone. On his approval: merge into `~/work/release-0.485.0`, replace "the release after v0.484.2" in UI-31's Built paragraph with the version, add the helper's proposed lines to the root `CLAUDE.md` (Conventions) and to `directory/`, `assignments/` and `campaigns/` `CLAUDE.md`, settle item 129's two filter questions, release, then the live check on the Association with no switch (four grids). Commit `ece4b487` alone gives "Not set" to Available Mentors' Type and Campaigns' Event, Partner and Funder (revert it alone if Doug does not want Campaigns to offer three filters with "Not set" nearly always). The Association's saved override `filter_forms = true` becomes inert (tests prove the page and the boot ignore it); it stays in its database. **No other helper may work in page scripts until this is merged.** **Topic 138, task 1: the draft guide is written and waits for Doug's read (since 12-15-26 13:48):** `~/work/138-trainers-guide-guide-text/training/association-training-guide.md`, branch `feat/138-trainers-guide-guide-text` (tip `a3f69969`), NOT merged; title *Training sessions and demonstrations on the Association's system*. For Doug: the private-window rule departs from the plan (one browser shares one private sign-in; a second browser or profile for two sign-ins); the guide holds the training system's web addresses; Joe Mentor as the mentor assigned to Ember Lane Florists is the helper's choice. After his read: the live check of its marked lines in his Chrome, signed in as each training person (Joe Mentor, Kitty Cat, Mentor Admin, Partner Manager, Sally Sponsor, Mark Marketing, an administrator), each password typed by him; the helper's report lists every line to confirm. The release worktree `~/work/release-0.485.0` (branch `release-0.485.0`) holds v0.484.2 plus the design branches of 138 and of 137's FC6. **The Dropbox checkout is caught up to v0.484.2 (13:39, at Doug's word); Doug's local copy on port 8010 still runs the code it started with until he restarts it.** Uncommitted there, to go with the next release: this page, `OPEN-ITEMS.md` (items 139 and 140; updates to 137 and 138), `coordination/QUEUE.md`, the kickoff files of 139 and 140, and the `CLAUDE.md` cut. Design worktrees, all Doug's, leave them: `~/work/136-contact-details-design` (holds ruling CD13, not yet handed over), `~/work/137-filter-consistency-design` (merged), `~/work/138-trainers-guide-design` (merged), `~/work/139-filter-multi-select-design`, `~/work/140-session-invitations-design`.
- **Topic 136, the Association (all with Doug's go, 12-15-26):** the record type applied 01:08; the role grant 01:12; the conversion 01:38 (147 entries); `CONTACT_ALL_ADDRESSES` and `CONTACT_DETAILS` switched ON in System Settings 01:49, left on. So the Association's public forms and imports use the new lookup from v0.478.0. Test data left: the contact Bev Ahmadi (partner Northgate Chamber of Commerce) has primary `bev.ahmadi.new@bma.test` and two other addresses. What is owed is listed in open item 136. Next tasks: 5 and 8 after 4; 7 after 5 and 8; 9 last, each chapter with Doug's go.
- **Uncommitted in the Dropbox checkout, awaiting Doug's review of the diff (open item 133 (4), option A):** the root `CLAUDE.md` cut from 99,388 to 79,984 characters; new `comms/CLAUDE.md`, `portal/CLAUDE.md`, `mentorprofile/CLAUDE.md` and `DOCUMENTATION-INDEX.md`; sections added to `analytics/CLAUDE.md`, `directory/CLAUDE.md` and `servers/CLAUDE.md`. Not in 0.475.0 or 0.476.0. Owed in `analytics/CLAUDE.md` once the cut is settled: the dashboard tables paragraph the 129 helper proposed (its text is in open item 129's owed list by name only; the rule is in `UI-STANDARDS.md` UI-31 and `prds/grid-standard-plan.md` § 6).
- **Three git stashes in the Dropbox checkout**, "pre-0.474.1", "pre-0.475.0" and "pre-0.476.0 pending documents": the content of each is in its release; drop them when Doug says. This page's own changes are uncommitted, to go with the next release.
- **Untracked on purpose, leave it:** `scripts/export_client_contacts.py` (Doug's choice).
- **Next version to give:** 0.484.3 for a repair, 0.485.0 for a feature (its worktree exists). **Next open-item number:** 141. Topics 139 and 140 are in design with Doug; their items and queue lines are written (uncommitted).
- **Open item 118:** the login repair is live; Doug saved Mia Membertest again and all three steps passed. Owed: the proof with a new test member (the temporary password must show), and Mia's mailbox reset or deleted in Google Workspace. Runbook: https://claude.ai/artifact/JeRDnd7Lr346XxBAjwNGSe
- **Owed from 0.474.1's live check:** a mentor's Documents grid at 600 pixels (no training mentor has documents) and the Correct your report pop-up opened on a real report (needs a sign-in linked to a mentor profile, such as Joe Mentor).
- **Waiting for Doug's rulings (open item 129):** the count's noun on a ranked list and a two-field table ("8 records" for 8 mentors; a truthful noun needs a small change to `panelMenu` in `analytics-drill.js`); whether Marketing Management's three older Lists screens are converted or left to retire; whether UI-31 gains "a filter with nothing to choose is not offered"; the roster's width with the UI switches off; the first line under the title on My activity and Login faults; a "(none)" choice for a blank status. Topic 137 may settle the filter questions.
- **Lessons:** helpers share the scratchpad, so each brief names a folder of its own there; the Dropbox checkout is caught up with `git stash push` of the pending documents and `git merge --ff-only origin/main`, which discards nothing and needs no `git reset --hard`; Doug's Chrome window may not resize, so a narrow-width live check loads the page in a 600-pixel frame.

## Live systems, as left

- **The Association's system:** every feature switched on for functional testing (open item 131); *Create missing mailboxes* On since 12-14-26 03:22 (open item 118). Test data left there: Mia Membertest (no sign-in), three test defect reports, the template "XX Practice", the sign-in pwtest.stop2.
- **Cleveland's production:** nothing changed by the coordinator but releases. Doug added Claire Dorsett to his think[box] partner with `claire.dorsett@case.edu`; her mail arrives from `ced109@case.edu`, so it still does not file (topic 136). The bridge: the partner's Communications tab, **+ Add emails…**, add the thread "Re: Next steps for think[box] entrepreneurship support". A second partner record, "Think Box" (David Weissman), looks like a duplicate; Doug has not ruled.
- **Doug's Chrome:** signed in as Admin on the Association's system, and as himself on Cleveland's production, when last used.

## Do not

- Apply `scripts/migrate_event_schema.py` (it would create a field that is no longer wanted).
- Publish the documentation site; Doug reviews the guide drafts first.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.9 | 12-15-26 13:40 | Claude (Claude Code) | The checkout caught up; 138 handed over; items 139 and 140 written. |
| 1.8 | 12-15-26 12:51 | Claude (Claude Code) | Rewritten after release 0.484.2. |
| 1.7 | 12-15-26 12:27 | Claude (Claude Code) | Rewritten after release 0.484.1 and the first live look at topic 137. |
| 1.6 | 12-15-26 12:06 | Claude (Claude Code) | Rewritten after release 0.484.0. |
| 1.5 | 12-15-26 11:44 | Claude (Claude Code) | Rewritten after release 0.483.0; the Dropbox checkout left behind while Doug's local copy runs from it. |
| 1.4 | 12-15-26 03:55 | Claude (Claude Code) | Rewritten after release 0.482.0: topic 136's tasks 1 to 8 are released. |
| 1.3 | 12-15-26 03:35 | Claude (Claude Code) | Rewritten after release 0.481.0; task 7 of topic 136 started. |
| 1.2 | 12-15-26 03:22 | Claude (Claude Code) | Rewritten after release 0.480.0; topic 137 handed over and its task 1 started. |
| 1.1 | 12-15-26 02:53 | Claude (Claude Code) | Rewritten after release 0.479.0; tasks 5 and 8 started. |
| 1.0 | 12-15-26 02:06 | Claude (Claude Code) | Rewritten after release 0.478.0 and the live check of tasks 1 and 3 of topic 136. |
| 0.9 | 12-15-26 01:40 | Claude (Claude Code) | Rewritten after release 0.477.0 and the conversion on the Association's CRM; tasks 4 and 6 started. |
| 0.8 | 12-15-26 01:21 | Claude (Claude Code) | Rewritten after release 0.476.0 was pushed; topic 137 opened. |
| 0.7 | 12-15-26 01:01 | Claude (Claude Code) | Rewritten after release 0.475.0 was pushed. |
| 0.6 | 12-15-26 00:22 | Claude (Claude Code) | Rewritten after release 0.474.1. |
| 0.5 | 12-14-26 22:26 | Claude (Claude Code) | Rewritten after release 0.474.0. |
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Moved from `prompts/coordinator-handover.md`; the queue and the rules moved to `QUEUE.md` and `coordinator.md`. |
| 0.1 | 12-14-26 17:55 | Claude (Claude Code) | First version. |
