# Coordinator handover

Last Updated: 12-18-26 00:22 · Revision 6.1 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-18-26 00:09

**Live:** 0.503.2 on the Association's system and on Cleveland's production (`/healthz` read 12-18-26 00:08, backlog 0). Chapters on `release`: v0.461.0. **Nothing running. No local copy. No live change half done.** Next version: 0.503.3 (repair) / 0.504.0 (feature). Next open-item number: 145.

**Doug's Your list page:** https://claude.ai/artifact/6wnVSsUg43opuhK6vBBEEq (slug `3023e430-8255-4ad6-8a7d-e06ba11e8886`), revision 4.3. Waiting on Doug there: 131 (login-fault email recipients, who else is on the Analytics team, the integration keys; not blocking); 124 (a discussion on where the lost figures are shown); 132 (he opens its design session himself; kickoff `coordination/kickoff/132-release-notes.md`).

**Topic by topic (detail in `OPEN-ITEMS.md` by number)**
- **142 clean baseline:** the clean night ran 12-17-26 22:12 to 12-18-26 00:02. New baseline captured `2026-12-18_045435` (UTC); the old one is kept at `/var/lib/cbm-sandbox/golden-12-08-26` on 104.131.180.52. **Next, this morning: step (m), the proof, run by a tester helper from `coordination/kickoff/142-proof-tester-brief.md`** (rule 9: every hand step of sections 7 to 11 of the runbook page "142 — the clean night: hand steps", https://claude.ai/artifact/E2k4oyvRpwgCajEX6hwwvB, goes to the tester as Tester Admin). Doug's go in words is asked on Your list before the reset, since a reset cannot be undone for the day's changes; his own sections are as listed on Your list (none today). Then task 6 (arm the nightly reset), then task 7 (documents, with the run sheet's corrections: XX Practice is gone after the restore; Holly Check came back with the restore; Tester Admin and Tess Tester are counted, 20 users; the hourly receipt sweep remakes receipts from app rows; the k4 dry run lists a sample, not the unscored count; the worker's phase D gives access and fails 12 manager-team joins each run, #111). Step (k)'s worker restarts use `doctl apps restart … --components delivery-worker`.
- **Google "Critical security alert"** to info@mentorsassociation.org, 12-17-26 22:22: a blocked sign-in to info@. Told to Doug on Your list; not looked into.
- **140 invitations:** tasks 1 to 7 released (the guides in 0.503.2). Next: Cleveland (fields plan, then the switch, each with Doug's go). The live check of task 6 needs Meet transcripts at the Association (#131). Doug's review owed: a cancel records who cancelled.
- **144 tester role and 118:** closed.
- **133:** the session arrows released (0.503.1); the rest of 133 open.
- **129 grids:** Login faults list on at the Association; its checks owed.
- **141 lists by any field:** next, the runbook for the five connection settings (Doug types the password).
- **136:** next task 9, the chapters, each with Doug's go.
- **139 filters:** next task 7, the UI-31 rule text.
- **134 and 130:** as in `QUEUE.md`.

**Test accounts:** Tester Admin and Tess Tester remade on the night of 12-17-26; passwords in `~/.config/cbm-bma/tester-credentials.json` (never read by a session).

**Worktrees left:** the seven `design/136`…`142` worktrees under `~/work` (design branches). Untracked on purpose: `scripts/export_client_contacts.py`.

The handover holds state only; every rule is in `coordination/coordinator.md`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 6.1 | 12-18-26 00:22 | Claude (Claude Code, helper) | 142's Next: the proof runs this morning from `coordination/kickoff/142-proof-tester-brief.md`; Doug's go asked before the reset; his own sections as listed on Your list (rule 9). |
| 6.0 | 12-18-26 00:09 | Claude (Claude Code, helper for the coordinator) | Rewritten after release 0.503.2 and topic 142's clean night: the proof (step m) is next, in the morning; 144 and 118 closed; Your list at revision 4.3. |
| 5.1 | 12-17-26 23:32 | Claude (Claude Code) | The paragraph on how Doug wants to be spoken to is replaced by a pointer to coordinator.md, section Asking Doug: the handover holds state only. |
| 5.0 | 12-17-26 16:59 | Claude (Claude Code) | Rewritten after releases 0.500.0 to 0.502.1: Your list page, the tester role (#144), the day's rulings. |
| 4.0 | 12-17-26 00:35 | Claude (Claude Code) | Rewritten from scratch before a planned restart, after releases 0.496.0 to 0.499.1 and topic 141's live changes (a) and (b) on the Association. Topics 141 and 142 handed over and largely built; 143 opened and withdrawn. |
| 3.2 | 12-16-26 02:13 | Claude (Claude Code) | Release 0.495.0: topic 139's ruling FM5; topics 141 and 142 opened. |
| 3.1 | 12-16-26 02:02 | Claude (Claude Code) | Release 0.494.0: topic 140's task 4. |
| 3.0 | 12-16-26 01:38 | Claude (Claude Code) | Release 0.493.0: topic 140's engine; task 4 started; the live tests wait on Doug. |
| 2.9 | 12-16-26 01:21 | Claude (Claude Code) | Release 0.492.0: topic 136's ruling CD13. |
| 2.8 | 12-16-26 01:11 | Claude (Claude Code) | Release 0.491.0: topic 140's tasks 1 and 2; task 3 started. |
| 2.7 | 12-16-26 00:57 | Claude (Claude Code) | Topic 140 handed over; its tasks 1 and 2 started. |
| 2.6 | 12-15-26 15:49 | Claude (Claude Code) | Release 0.490.0: topic 139's task 5; tasks 1 to 6 all released. |
| 2.5 | 12-15-26 15:25 | Claude (Claude Code) | Release 0.489.0: topic 139's task 4; task 5 started. |
| 2.4 | 12-15-26 15:16 | Claude (Claude Code) | Release 0.488.0: topic 139's tasks 2 and 3. |
| 2.3 | 12-15-26 15:05 | Claude (Claude Code) | Release 0.487.0 pushed; 0.486.1 confirmed live. |
| 2.2 | 12-15-26 14:59 | Claude (Claude Code) | Release 0.486.1; 136's CD13 started; 138's draft approved. |
| 2.1 | 12-15-26 14:46 | Claude (Claude Code) | Rewritten after release 0.486.0; four helpers started on topic 139. |
| 2.0 | 12-15-26 14:27 | Claude (Claude Code) | Rewritten after release 0.485.0: topic 137 released whole, the setting removed. |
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
