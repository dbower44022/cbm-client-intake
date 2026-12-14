# Coordinator handover

Last Updated: 12-14-26 18:11 · Revision 0.2 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-14-26 18:11

- **Live everywhere `main` deploys:** v0.473.1. Read on the Association's system and on Cleveland's production; its live re-check passed 12-14-26 17:47. Confirm from `/healthz` and `git log origin/main -1`, never from this page.
- **Chapters (the `release` branch):** v0.461.0.
- **Running:** nothing. No helper, no worktree, no feature branch.
- **Published 12-14-26:** the `coordination/` folder, the pointer in the root `CLAUDE.md` and open item 136 (documents only; no version change).
- **Untracked on purpose, leave it:** `scripts/export_client_contacts.py` (Doug's choice).
- **Next version to give:** 0.474.0. **Next open-item number:** 137.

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
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Moved from `prompts/coordinator-handover.md`; the queue and the rules moved to `QUEUE.md` and `coordinator.md`. |
| 0.1 | 12-14-26 17:55 | Claude (Claude Code) | First version. |
