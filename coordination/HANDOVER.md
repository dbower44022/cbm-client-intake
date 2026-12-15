# Coordinator handover

Last Updated: 12-15-26 00:22 · Revision 0.6 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-15-26 00:22

- **Live everywhere `main` deploys:** v0.474.1 (pushed 12-15-26 00:14, `ccd228bc`). Read on the Association's system and on Cleveland's production at 00:16. Its live check as Admin on the Association's system passed 12-15-26 00:22 (open item 129). Confirm from `/healthz` and `git log origin/main -1`, never from this page.
- **Chapters (the `release` branch):** v0.461.0.
- **Running (since 12-15-26 00:45):** two helpers on topic 136, release 0.475.0. Task 1, all-addresses: worktree `~/work/136-contact-details-all-addresses`, branch `feat/136-contact-details-all-addresses`. Task 2, record-type: worktree `~/work/136-contact-details-record-type`, branch `feat/136-contact-details-record-type` (authoring only; nothing applied to any CRM). The release worktree `~/work/release-0.475.0` holds the merged design branch. The design worktree `~/work/136-contact-details-design` is merged and may be removed at the release. The plan's stops for Doug are in its last section.
- **Uncommitted in the Dropbox checkout, to go with the next release:** this page; `OPEN-ITEMS.md` (item 129, the live check of 0.474.1).
- **Also uncommitted, awaiting Doug's review of the diff (open item 133 (4), option A, 12-15-26 00:39):** the root `CLAUDE.md` cut from 99,388 to 79,984 characters; new `comms/CLAUDE.md`, `portal/CLAUDE.md`, `mentorprofile/CLAUDE.md` and `DOCUMENTATION-INDEX.md`; sections added to `analytics/CLAUDE.md`, `directory/CLAUDE.md` and `servers/CLAUDE.md`. The file as it was: `/tmp/claude-1000/s/917758733025/scratchpad/trim/CLAUDE.before.md` (lost at a reboot; `git diff` shows the same).
- **A git stash in the Dropbox checkout**, "pre-0.474.1 pending documents (already in ccd228bc)": its content is in the release; drop it when Doug says.
- **Untracked on purpose, leave it:** `scripts/export_client_contacts.py` (Doug's choice).
- **Next version to give:** 0.474.2 for a repair, 0.475.0 for a feature. **Next open-item number:** 137.
- **Open item 118:** the login repair is live; Doug saved Mia Membertest again and all three steps passed. Owed: the proof with a new test member (the temporary password must show), and Mia's mailbox reset or deleted in Google Workspace. Runbook: https://claude.ai/artifact/JeRDnd7Lr346XxBAjwNGSe
- **Owed from 0.474.1's live check:** a mentor's Documents grid at 600 pixels (no training mentor has documents) and the Correct your report pop-up opened on a real report (needs a sign-in linked to a mentor profile, such as Joe Mentor).
- **Waiting for Doug's rulings (open item 129):** whether UI-31 gains "a filter with nothing to choose is not offered"; the line and Clear sort button under dashboard tables on the home page and on Analytics' ranked lists (not yet converted); the roster's width with the UI switches off; the first line under the title on My activity and Login faults.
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
| 0.6 | 12-15-26 00:22 | Claude (Claude Code) | Rewritten after release 0.474.1. |
| 0.5 | 12-14-26 22:26 | Claude (Claude Code) | Rewritten after release 0.474.0. |
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Moved from `prompts/coordinator-handover.md`; the queue and the rules moved to `QUEUE.md` and `coordinator.md`. |
| 0.1 | 12-14-26 17:55 | Claude (Claude Code) | First version. |
