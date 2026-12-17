# Coordinator handover

Last Updated: 12-17-26 16:59 · Revision 5.0 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-17-26 16:59

**Live:** 0.502.1 on the Association's system and on Cleveland's production (`/healthz` read 12-17-26 16:56, backlog 0). Chapters on `release`: v0.461.0. **Nothing running. No local copy. No live change half done.** Next version: 0.502.2 (repair) / 0.503.0 (feature). Next open-item number: 145.

**Doug's Your list page** (the one place requests go, `coordinator.md` 0.5 "Asking Doug"): https://claude.ai/artifact/6wnVSsUg43opuhK6vBBEEq (slug `3023e430-8255-4ad6-8a7d-e06ba11e8886`), revision 2.9. Another session (the process-review thread) also edits it: always read before editing; use `edit_version`; hide answered entries with `done:1`. Waiting on Doug there: approve Tess Tester (runbook https://claude.ai/artifact/WmLabqvG9ffi5et18mLA5Q); open the 132 release-notes design session (kickoff `coordination/kickoff/132-release-notes.md`); yes/no on switching the daily login-fault check on at the Association; yes/no on keeping the session arrows live.

**Testers sign in without Doug** (#144, `scripts/tester/browser.py`; passwords in `~/.config/cbm-bma/tester-credentials.json`, never read by a session): the six training sign-ins and `tester.admin@bma.test` (Tester Admin, made 12-17-26 16:26). Test sittings run as helpers with the tester role (`coordination/tester.md`, 0.1 draft; task 4 rewrites it).

**Topic by topic (detail in `OPEN-ITEMS.md` by number)**
- **140 invitations:** tasks 1 to 5 and the repair round released (to 0.502.1); checked live at the Association. Next: task 6 (transcript choice), then 7 (guides), then Cleveland (fields plan + switch, each with Doug's go). Doug's review owed: a cancel now records who cancelled (plan said keep the last sender). Funder Management's Assignment Permission `no` would refuse an outside guest. Test data: Mia Membertest is a Mentor, co-mentor on Brightline, co-manager on Cuyahoga.
- **144 tester role:** tasks 1 to 3 released; Tess Tester registered (Candidate). Next: Doug approves her (runbook above); then `uv run python scripts/tester/set_member_password.py` (dry run, then `--apply`, with his go); then `read_mailbox.py --check` (the read-only calendar scope probably needs adding in Google Admin); then task 4, `tester.md`.
- **139 filters:** on at the Association and Cleveland. Next: task 7, the UI-31 rule text, with Doug's reading.
- **129 grids:** rulings a, c, d released and checked (Login faults' view not seen: the daily login-fault check is off at the Association, Doug asked). UI-31's Built paragraph owed; `grid.js` clean-up owed.
- **122:** (a), (b) released; (c) done. (b) not read live (the report form shows only a count of steps).
- **134:** Doug ruled "no licensed mailbox; reword step 7.1"; but step 7.2 needs the email's link: read how the survey is reached without it, then one question.
- **130:** Doug ruled: script system and test accounts now; a design session for a non-mentor registration path. Kickoff not yet written; scripts not queued.
- **141 lists by any field:** (c) peering and (d) the app on `default-nyc1` done 12-17-26. Next: the runbook for the five connection settings (Doug types the password), the probe, the comparison report, task 3.
- **142 clean baseline:** hand steps written (branch `docs/142-hand-steps`, worktree `~/work/142-hand-steps`, not merged; run sheet 0.4). Before sending Doug the run sheet: `ASSIGNMENT_RECONCILE_SECONDS` is 86400 (read 12-17-26); check whether DigitalOcean can restart the worker alone; phase D on restart may add managers to teams. XX Practice already deleted.
- **136:** next task 9, the chapters, each with Doug's go.
- **Seen, not looked into:** Cleveland's `/healthz` `releaseTag` v0.217.0 on a 0.501.0 build; `crmConfig` unstamped. The session Edit button took about 30 s to open the form once (tester, 0.502.1).

**Worktrees left:** the seven `design/136`…`142` worktrees and `~/work/142-hand-steps`. Untracked on purpose: `scripts/export_client_contacts.py`.

**How Doug wants to be spoken to (12-17-26):** every request in plain words (what this is about; what you are asked, bold first; what waits on your answer); no plan or code label alone; steps only in a runbook, the list entry pointing at it with the note pre-filled; answers come as a pasted "Answers from Your list" prompt, each acted on in turn, one live change at a time.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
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
