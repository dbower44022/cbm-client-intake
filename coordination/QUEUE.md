# The queue

Last Updated: 12-17-26 17:42 · Revision 2.0 — change log at the end.

One line per topic. Only the coordinator edits this page, in the same commit as `OPEN-ITEMS.md`, where each number's detail is. States: Waiting on Doug · Ready to design · In design · Ready to build · Building · Ready to release · Released, check owed · Closed. Open items numbered below 118 are not yet on this page; the coordinator adds one when it is picked up.

## Ready to build

| Topic | State | Held by | Next step |
|---|---|---|---|
| 144-tester-role | Waiting on Doug | Doug | Tasks 1 to 3 released (to 0.502.1); Tester Admin made; Tess Tester registered (Candidate). Waiting: Doug approves Tess Tester (runbook https://claude.ai/artifact/WmLabqvG9ffi5et18mLA5Q). Then `scripts/tester/set_member_password.py` (dry run, then `--apply` on his go), `read_mailbox.py --check`, then task 4 (`tester.md`). |
| 136-contact-details | Released, check owed | Coordinator | Tasks 1 to 8 and ruling CD13 released (to 0.492.0), both settings on at the Association only. Doug approved tasks 5, 7 and 8 and the planned end on the Association (12-17-26). Owed: the live checks listed in the item. Next: task 9, chapters: Boston, Finger Lakes and Cleveland's production, each step with his go, and the guides. |
| 141-list-contact-fields | Building | Coordinator | Tasks 1 and 2 released dark (to 0.499.1). On the Association, changes (a) to (d) applied (the private networks linked and the application joined, 12-17-26). Next: the coordinator writes the runbook for the five connection settings (Doug types the password); then the probe, the comparison report and task 3. |
| 142-association-baseline | Building | Coordinator | All code released dark (to 0.499.0). The run sheet's hand steps are written (revision 0.4, branch `docs/142-hand-steps`, not merged). Next: a helper confirms the worker's start-up reconciliation and whether the worker restarts alone (started 12-17-26); then Doug reads the run sheet and names the evening; then task 5 (the evening), 6 (arm), 7 (documents). |
| 140-session-invitations | Building | Coordinator | Tasks 1 to 5 and their repair round released (to 0.502.1) and checked at the Association. Task 6, the transcript choice, released in 0.503.0 (live check owed; it needs meeting transcripts working at the Association, #131). Next: task 7, the guides (stop after 7); then Cleveland's production, each step on Doug's go. Owed: Doug's review of a cancel recording who cancelled; the chapter-address ruling. |
| 139-filter-multi-select | Building | Coordinator | Tasks 1 to 6 released; on at the Association and at Cleveland's production. Next: task 7, the UI-31 rule text, with Doug's reading. |
| 138-trainers-guide | Waiting | Coordinator | Draft approved and released. Its live check, rehearsal and publishing are held until 142's task 7 revises the guide to the new baseline (told to Doug 12-16-26). |
| 133-small-faults | Ready to build | Coordinator | The root `CLAUDE.md` cut is approved by Doug (12-17-26) and released in 0.500.0 (about 81,000 characters, still over the limit); the readiness card for Marketing Management; the greyed-out Close on the provisioning pop-up (released in 0.500.0); the Joe Mentor calendar-note check; rankings that name people on Chapter Analytics. The addresses without a final slash and Clear sort were repaired in 0.474.1. |
| 129-grid-standard (the rest) | Building | Coordinator | The dashboard tables are released in 0.476.0 (ruling GS12). Marketing Management's three older Lists screens converted and released in 0.500.0. Then the clean-up of `grid.js`; Doug's rulings still open in the item. |

## Design

| Topic | State | Held by | Next step |
|---|---|---|---|

## Waiting on Doug

| Topic | State | Held by | Next step |
|---|---|---|---|
| 118-association-mailboxes | Waiting on Doug | Doug | The login repair is live (0.474.0); Mia Membertest saved again and all three steps passed. Owed: the proof with a new test member (the temporary password must show), and Mia's mailbox reset or deleted in Google Workspace: https://claude.ai/artifact/JeRDnd7Lr346XxBAjwNGSe |
| 131-association-readiness | Waiting on Doug | Doug | Counties, postal address, login-fault recipients, Analytics Admin Team members; the keys for transcripts, text messages, postcards and video; Meet transcripts; the hosting ticket. |
| 132-release-notes | Waiting on Doug | Doug | How the two weeks' notes reach chapter leaders. |
| 130-no-hand-made-accounts | Waiting on Doug | Doug | The deployment guide's stages that still create accounts by hand: scripts for them. |
| 124-analytics-access | Waiting on Doug | Doug | Where the figures two teams lost are to be shown. |
| 122-test-sitting-faults | Waiting on Doug | Doug | The decisions listed in the item. |

## Released, check owed

| Topic | State | Held by | Next step |
|---|---|---|---|
| 137-filter-consistency | Released, check owed | Coordinator | All three tasks released (to 0.485.0); the setting is gone. Owed: the live check on the Association and on Cleveland's production; the chapters at the next cut of `release`. |
| 129-grid-standard (second wave, 0.474.0, and its repairs, 0.474.1) | Released, check owed | Coordinator | Live check of 0.474.1's repairs on the Association's system; the check as real non-administrators; Doug's review of the helpers' judgement calls. |
| 129-grid-standard (dashboard tables, 0.476.0) | Released, check owed | Coordinator | Live check on the Association's system: the home page's two analytics panels, an Analytics dashboard, a record's Analytics tab. |
| 135-live-check-faults | Released, check owed | Coordinator | (2) closed in 0.474.0; (1), (3), (4), (5) still owed. |
| 134-feedback-send | Released, check owed | Coordinator | Live check as Joe Mentor (needs Doug's sign-in); the course's sending mailbox. |
| 129-grid-standard (first wave, Marketing) | Released, check owed | Coordinator | Live check as a mentor, as Mark Marketing and as Client Administration staff (need Doug's sign-ins). |
| 128-decline-an-assignment | Released, check owed | Coordinator | Live check on the Association's system as a mentor. |
| 127-field-additions | Released, check owed | Coordinator | Live check on the Association's system. |
| 126-ambassador-platforms | Released, check owed | Coordinator | Live check on the Association's system. |
| 125-my-profile | Released, check owed | Coordinator | Live check as a member who does not mentor. |
| 123-home-page | Released, check owed | Coordinator | Live check as a mentor; the guides. |
| 121-defect-report-detail | Released, check owed | Coordinator | Stop 2 passed (Doug, 12-17-26). Next: the switch at the other chapters, each with his go (they also need `UI_HEADER` and `UI_HELP`, #114). |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 2.0 | 12-17-26 17:42 | Claude (Claude Code) | Release 0.503.0: 140's task 6. |
| 1.9 | 12-17-26 17:33 | Claude (Claude Code) | Brought up to the handover of 12-17-26 16:59: 144 waits on Doug's approval of Tess Tester; 141's changes (c) and (d) applied; 139 on at Cleveland's production; 140's task 6 and 142's fact checks started. |
| 1.8 | 12-17-26 00:35 | Claude (Claude Code) | 141 waits on Doug for changes (c) and (d); 142's code is all released; 138 held until 142's task 7. |
| 1.7 | 12-16-26 17:29 | Claude (Claude Code) | 141 and 142 handed over by Doug; task 1 of each started. |
| 1.6 | 12-16-26 13:29 | Claude (Claude Code) | Topic 143-training-ui withdrawn by Doug; its line removed. |
| 1.5 | 12-16-26 12:51 | Claude (Claude Code) | New topic 143-training-ui, ready to design. |
| 1.4 | 12-16-26 02:10 | Claude (Claude Code) | New topic 142-association-baseline, ready to design. |
| 1.3 | 12-16-26 02:08 | Claude (Claude Code) | New topic 141-list-contact-fields, ready to design. |
| 1.2 | 12-16-26 00:57 | Claude (Claude Code) | 140 handed over by Doug ("140 is ready"): its design merged into `release-0.491.0`, tasks 1 and 2 started. 139: tasks 1 to 6 released, waiting on Doug. |
| 1.1 | 12-15-26 14:59 | Claude (Claude Code) | 136's revision 1.2 handed over and started; 138's draft approved and merged. Release 0.486.1, the Mine repair. |
| 1.0 | 12-15-26 14:29 | Claude (Claude Code) | 139 handed over by Doug ("139 is ready."): its design merged into `release-0.486.0`, task 1 started. |
| 0.9 | 12-15-26 14:20 | Claude (Claude Code) | Release 0.485.0: 137's task 3; 137 moved to *Released, check owed*. |
| 0.8 | 12-15-26 13:40 | Claude (Claude Code) | 137 passed Doug's review, task 3 started; 138 handed over, task 1 started; new topics 139 and 140, in design. |
| 0.7 | 12-15-26 03:18 | Claude (Claude Code) | 137 handed over by Doug ("137 is ready."): its design merged into `release-0.480.0`, task 1 started. |
| 0.6 | 12-15-26 01:49 | Claude (Claude Code) | New topic 138-trainers-guide, in design with Doug (number only, no kickoff); 137 is in design. |
| 0.5 | 12-15-26 01:15 | Claude (Claude Code) | New topic 137-filter-consistency, ready to design. |
| 0.4 | 12-15-26 00:45 | Claude (Claude Code) | 136 handed over by Doug ("136 is ready."): its design merged into `release-0.475.0`, the line moved to building, tasks 1 and 2 started. 133: the root `CLAUDE.md` cut, awaiting review. |
| 0.3 | 12-15-26 00:09 | Claude (Claude Code) | Release 0.474.1: the repairs from the live check of 0.474.0; 136 is in design with its plan at revision 1.0; 118's line brought up to date. |
| 0.2 | 12-14-26 21:56 | Claude (Claude Code) | Release 0.474.0: the grid standard's second wave moved to *Released, check owed*; 118's failed proof and its repair; what is left of 129 and 133. |
| 0.1 | 12-14-26 18:11 | Claude (Claude Code) | First version, from the coordinator's state on 12-14-26. Draft for Doug's review. |
