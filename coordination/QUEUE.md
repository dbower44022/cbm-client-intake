# The queue

Last Updated: 12-16-26 17:29 · Revision 1.7 — change log at the end.

One line per topic. Only the coordinator edits this page, in the same commit as `OPEN-ITEMS.md`, where each number's detail is. States: Waiting on Doug · Ready to design · In design · Ready to build · Building · Ready to release · Released, check owed · Closed. Open items numbered below 118 are not yet on this page; the coordinator adds one when it is picked up.

## Ready to build

| Topic | State | Held by | Next step |
|---|---|---|---|
| 136-contact-details | Released, check owed | Coordinator | Tasks 1 to 8 and ruling CD13 released (to 0.492.0), both settings on at the Association only. Owed: Doug's review on the Association of tasks 5, 7 and 8 and of the planned end; the live checks listed in the item. Then task 9, chapters: Boston, Finger Lakes and Cleveland's production, each step with his go, and the guides. |
| 141-list-contact-fields | Building | Coordinator | Plan `prds/141-list-contact-fields-plan.md` (LF1 to LF11), six tasks one after another behind `CAMPAIGN_LIST_QUERY`. Task 1, connection, with a helper since 12-16-26 17:28. Then Doug's go for each of four live changes on the Association. |
| 142-association-baseline | Building | Coordinator | Plan `prds/142-association-baseline-plan.md` (AB1 to AB8), seven tasks. Task 1, reset-guard, with a helper since 12-16-26 17:28; tasks 2 and 3 follow it. Task 4, run-sheet, waits for Doug's leave for the administrator sign-in. |
| 140-session-invitations | Building | Coordinator | Plan `prds/140-session-invitations-plan.md` (SI1 to SI9), seven tasks. Tasks 1 (retry) and 2 (fields, authoring) are with helpers since 12-16-26 00:57. Then 3 to 7 one after another. Stops: Doug's go before task 2 is applied to the Association; after task 3's live tests; after task 5; after task 7. |
| 139-filter-multi-select | Waiting on Doug | Doug | Tasks 1 to 6 released (to 0.490.0) behind `FILTER_SEVERAL`, off everywhere. Waiting: his ruling on ticking every box (My Email's Show, Logins and their Contacts' Show, Following); then his go to switch the setting on at the Association and his review there; then his go for Cleveland's production; then task 7, rule, alone, with his reading of the new UI-31 text. |
| 138-trainers-guide | Building | Coordinator | Task 1's draft is approved by Doug (revision 0.3, 12-15-26 14:57) and merged for the next release. Next: the live check of its marked lines on the Association, Doug signing in as each training person in turn; then task 2, the rehearsal (it assigns a mentor to Ember Lane Florists on the Association's CRM); task 3, publishing; task 4 at the shutdown of crm-test. |
| 133-small-faults | Ready to build | Coordinator | The root `CLAUDE.md` is cut to under 80,000 characters, uncommitted, awaiting Doug's review of the diff; the readiness card for Marketing Management; the greyed-out Close on the provisioning pop-up (needs Doug's approval); the Joe Mentor calendar-note check; rankings that name people on Chapter Analytics. The addresses without a final slash and Clear sort were repaired in 0.474.1. |
| 129-grid-standard (the rest) | Waiting on Doug | Doug | The dashboard tables are released in 0.476.0 (ruling GS12). Left: Marketing Management's three older Lists screens (the plan says they retire with the old screens: convert or leave?), then the clean-up of `grid.js`; Doug's rulings still open in the item. |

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
| 121-defect-report-detail | Released, check owed | Coordinator | Doug's declaration for stop 2. |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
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
