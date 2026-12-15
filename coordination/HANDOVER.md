# Coordinator handover

Last Updated: 12-15-26 02:06 · Revision 1.0 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-15-26 02:06

- **Pushed 12-15-26 02:05:** v0.478.0 (`15394946`): topic 136's task 6, lookups, behind `CONTACT_DETAILS`, and the repair of the test that failed at random (open item 133 (7)). Read on the Association's system and on Cleveland's production after the deploy: the version on three consecutive reads, database ok, nothing waiting (see the coordinator's report of that time; read `/healthz` again). Before it tonight: v0.475.0, v0.476.0, v0.477.0. Confirm from `/healthz` on the Association's system and Cleveland's production, and from `git log origin/main -1`, never from this page. Live-checked so far: tasks 1 and 3 of topic 136, as Admin, on the Association's system (01:49 to 01:54). Not live-checked: 0.476.0's dashboard tables; 0.478.0.
- **Chapters (the `release` branch):** v0.461.0.
- **Running:** no helper. **Waiting for Doug's review (since 12-15-26 02:45):** topic 136, task 4, contact-form, with ruling CD12 (the member sets the dates), built and NOT merged to `main`: worktree `~/work/136-contact-details-contact-form`, branch `feat/136-contact-details-contact-form` (tip `14b10ec2`; it already holds v0.478.0 and the plan's revision 1.1). Its full run: 6,531 passed. Its local copy runs on port 8946, started by the coordinator as a background command (`uv run python scripts/dev/contact_details_form_preview.py` in that worktree); stop it by its own process only. Doug's review points: a date after today is refused (drafted, not ruled; one line to remove); the Edit pop-up closes and reopens around each action; Remove on every row; "staff administrator" means a CRM administrator; the label lists; the line under the lists; addresses as plain text in the form; the large, mostly empty action pop-ups; "1 field needs attention." stays after a corrected press. On his "merge it": release 0.479.0, then tasks 5 and 8 (both after 4; they touch different files). Other worktrees: `~/work/136-contact-details-design` and `~/work/137-filter-consistency-design` (Doug's design sessions; leave both).
- **Topic 136, the Association (all with Doug's go, 12-15-26):** the record type applied 01:08; the role grant 01:12; the conversion 01:38 (147 entries); `CONTACT_ALL_ADDRESSES` and `CONTACT_DETAILS` switched ON in System Settings 01:49, left on. So the Association's public forms and imports use the new lookup from v0.478.0. Test data left: the contact Bev Ahmadi (partner Northgate Chamber of Commerce) has primary `bev.ahmadi.new@bma.test` and two other addresses. What is owed is listed in open item 136. Next tasks: 5 and 8 after 4; 7 after 5 and 8; 9 last, each chapter with Doug's go.
- **Uncommitted in the Dropbox checkout, awaiting Doug's review of the diff (open item 133 (4), option A):** the root `CLAUDE.md` cut from 99,388 to 79,984 characters; new `comms/CLAUDE.md`, `portal/CLAUDE.md`, `mentorprofile/CLAUDE.md` and `DOCUMENTATION-INDEX.md`; sections added to `analytics/CLAUDE.md`, `directory/CLAUDE.md` and `servers/CLAUDE.md`. Not in 0.475.0 or 0.476.0. Owed in `analytics/CLAUDE.md` once the cut is settled: the dashboard tables paragraph the 129 helper proposed (its text is in open item 129's owed list by name only; the rule is in `UI-STANDARDS.md` UI-31 and `prds/grid-standard-plan.md` § 6).
- **Three git stashes in the Dropbox checkout**, "pre-0.474.1", "pre-0.475.0" and "pre-0.476.0 pending documents": the content of each is in its release; drop them when Doug says. This page's own changes are uncommitted, to go with the next release.
- **Untracked on purpose, leave it:** `scripts/export_client_contacts.py` (Doug's choice).
- **Next version to give:** 0.478.1 for a repair, 0.479.0 for a feature. **Next open-item number:** 139. Topics 137-filter-consistency and 138-trainers-guide are in design with Doug.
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
| 1.0 | 12-15-26 02:06 | Claude (Claude Code) | Rewritten after release 0.478.0 and the live check of tasks 1 and 3 of topic 136. |
| 0.9 | 12-15-26 01:40 | Claude (Claude Code) | Rewritten after release 0.477.0 and the conversion on the Association's CRM; tasks 4 and 6 started. |
| 0.8 | 12-15-26 01:21 | Claude (Claude Code) | Rewritten after release 0.476.0 was pushed; topic 137 opened. |
| 0.7 | 12-15-26 01:01 | Claude (Claude Code) | Rewritten after release 0.475.0 was pushed. |
| 0.6 | 12-15-26 00:22 | Claude (Claude Code) | Rewritten after release 0.474.1. |
| 0.5 | 12-14-26 22:26 | Claude (Claude Code) | Rewritten after release 0.474.0. |
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Moved from `prompts/coordinator-handover.md`; the queue and the rules moved to `QUEUE.md` and `coordinator.md`. |
| 0.1 | 12-14-26 17:55 | Claude (Claude Code) | First version. |
