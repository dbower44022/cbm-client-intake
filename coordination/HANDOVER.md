# Coordinator handover

Last Updated: 12-14-26 22:26 · Revision 0.5 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-14-26 22:26

- **Live everywhere `main` deploys:** v0.474.0 (pushed 12-14-26 22:03, `9b3a5756`). Read on the Association's system and on Cleveland's production at 22:05. Its live check as Admin passed 12-14-26 22:20, with small faults recorded in open items 129 and 133. Confirm from `/healthz` and `git log origin/main -1`, never from this page.
- **Chapters (the `release` branch):** v0.461.0.
- **Running:** nothing. No helper. The only worktree is Doug's design session, `~/work/136-contact-details-design`; leave it.
- **Uncommitted in the Dropbox checkout, to go with the next release:** this page; `CHANGELOG.md` (one line re-wrapped to 78 characters); `OPEN-ITEMS.md` (updates to 118 and 129 after the live check).
- **Untracked on purpose, leave it:** `scripts/export_client_contacts.py` (Doug's choice).
- **Next version to give:** 0.474.1 for a repair, 0.475.0 for a feature. **Next open-item number:** 137.
- **Open item 118:** the login repair is live; Doug saved Mia Membertest again and all three steps passed. Owed: the proof with a new test member (the temporary password must show), and Mia's mailbox reset or deleted in Google Workspace. Runbook: https://claude.ai/artifact/JeRDnd7Lr346XxBAjwNGSe
- **Rulings made 12-14-26:** CO6, the coordinator names each helper's model (`coordinator.md`). The release branch is `release-<version>`, and every git command names its worktree with `git -C`.
- **Lessons of this release:** helpers share the scratchpad, so each brief names a folder of its own there; a usage limit stopped four helpers mid-run and `SendMessage` resumed each from its saved work; the automatic check refuses `git reset --hard` in the Dropbox checkout and forced worktree removal until Doug asks for them in words.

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
| 0.5 | 12-14-26 22:26 | Claude (Claude Code) | Rewritten after release 0.474.0. |
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Moved from `prompts/coordinator-handover.md`; the queue and the rules moved to `QUEUE.md` and `coordinator.md`. |
| 0.1 | 12-14-26 17:55 | Claude (Claude Code) | First version. |
