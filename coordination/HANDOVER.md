# Coordinator handover

Last Updated: 12-15-26 01:21 · Revision 0.8 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-15-26 01:21

- **Pushed 12-15-26 01:21:** v0.476.0 (`a992caa8`): the dashboard tables of topic 129 (ruling GS12) and the kickoff for topic 137. Before it, v0.475.0 (01:01): tasks 1 and 2 of topic 136, task 1 dark behind `CONTACT_ALL_ADDRESSES`. Read on the Association's system and on Cleveland's production at 12-15-26 01:23: v0.476.0 on three consecutive reads, database ok, nothing waiting. Confirm from `/healthz` and `git log origin/main -1`, never from this page. No live check of 0.475.0 or 0.476.0 has been done.
- **Chapters (the `release` branch):** v0.461.0.
- **Running (since 12-15-26 01:12):** one helper, topic 136, task 3, engine: worktree `~/work/136-contact-details-engine`, branch `feat/136-contact-details-engine`, from v0.475.0; it runs nothing against a live system. Also a worktree: the finished design session's, `~/work/136-contact-details-design` (merged; remove it once Doug has closed that session).
- **Topic 136:** the Contact Detail record type is on the Association's CRM (plan applied 12-15-26 01:08, read back from metadata; role grant on `CustomAppAPIRole` applied 01:12, read back; both with Doug's go). Owed there: a list read of Contact Detail as the application's key answering 200; each field's type and that none is Read-only, read from metadata. After the task 3 helper reports: the conversion's dry run on the Association and its numbers to Doug for his go (the plan's stop). Still owed: the live check of task 1 at the Association.
- **Uncommitted in the Dropbox checkout, awaiting Doug's review of the diff (open item 133 (4), option A):** the root `CLAUDE.md` cut from 99,388 to 79,984 characters; new `comms/CLAUDE.md`, `portal/CLAUDE.md`, `mentorprofile/CLAUDE.md` and `DOCUMENTATION-INDEX.md`; sections added to `analytics/CLAUDE.md`, `directory/CLAUDE.md` and `servers/CLAUDE.md`. Not in 0.475.0 or 0.476.0. Owed in `analytics/CLAUDE.md` once the cut is settled: the dashboard tables paragraph the 129 helper proposed (its text is in open item 129's owed list by name only; the rule is in `UI-STANDARDS.md` UI-31 and `prds/grid-standard-plan.md` § 6).
- **Three git stashes in the Dropbox checkout**, "pre-0.474.1", "pre-0.475.0" and "pre-0.476.0 pending documents": the content of each is in its release; drop them when Doug says. This page's own changes after 01:21 are uncommitted.
- **Untracked on purpose, leave it:** `scripts/export_client_contacts.py` (Doug's choice).
- **Next version to give:** 0.476.1 for a repair, 0.477.0 for a feature. **Next open-item number:** 138. Topic 137-filter-consistency is ready to design; Doug has its kickoff line.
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
| 0.8 | 12-15-26 01:21 | Claude (Claude Code) | Rewritten after release 0.476.0 was pushed; topic 137 opened. |
| 0.7 | 12-15-26 01:01 | Claude (Claude Code) | Rewritten after release 0.475.0 was pushed. |
| 0.6 | 12-15-26 00:22 | Claude (Claude Code) | Rewritten after release 0.474.1. |
| 0.5 | 12-14-26 22:26 | Claude (Claude Code) | Rewritten after release 0.474.0. |
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Moved from `prompts/coordinator-handover.md`; the queue and the rules moved to `QUEUE.md` and `coordinator.md`. |
| 0.1 | 12-14-26 17:55 | Claude (Claude Code) | First version. |
