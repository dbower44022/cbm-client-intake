# The queue

Last Updated: 12-19-26 01:37 · Revision 3.2 — change log at the end.

One line per topic. Only the coordinator edits this page, in the same commit as `OPEN-ITEMS.md`, where each number's detail is. States: Waiting on Doug · Ready to design · In design · Ready to build · Building · Ready to release · Released, check owed · Closed. Open items numbered below 118 are not yet on this page; the coordinator adds one when it is picked up.

## Ready to build

| Topic | State | Held by | Next step |
|---|---|---|---|
| 145-course-editor | Ready to build | Coordinator | Plan 1.0 approved by Doug 12-18-26 (`prds/145-course-editor-plan.md`, rulings CE1 to CE8, eight tasks). Task 1 (stable step keys) first. Start held while 15 topics wait on a test or on Doug (PI7): Doug asked 12-18-26. |
| 132-release-notes | Building | Coordinator | Plan 1.0 handed over by Doug 12-18-26 ("132 is ready"; `prds/132-release-notes-plan.md`, rulings RN1 to RN7, five tasks). Task 4 (the notes routine, documents only) started 12-18-26 per RN7. Tasks 1 to 3 (code, behind `CENTRAL_RELEASE_NOTES` and `RELEASE_NOTES`) held while six or more topics wait on a test or on Doug (PI7), as 145. Task 5 (go-live) after Doug reads the notes in Help. |
| 144-tester-role | Closed | Coordinator | All four tasks done (to 0.503.1): the tester's browser, Tester Admin, Tess Tester with mail and calendar read, `tester.md` 1.0 approved by Doug. |
| 142-association-baseline | Building | Coordinator | The proof passed in the tester sitting of 12-18-26 (step 14's one receipt inferred to be new mail). Next: task 6, arm the nightly reset; task 7, the documents (helper, 12-19-26); the run sheet's two corrections. The Operations Reason box is repaired in 0.503.7 (live check owed). **Answered by Doug 12-19-26 01:37:** "Sitting 12-19: go for the four training saves (Mark Marketing for the Member check)." Covers the sitting of 12-19-26, checks 15, 17, 22 and 23. |
| 141-list-contact-fields | Building | Coordinator | Tasks 1 and 2 released dark (to 0.499.1); changes (a) to (d) applied on the Association. The runbook for the five connection settings is written (page "141 — the CRM database connection settings", https://claude.ai/artifact/Vj3AUbeGeg9cmiH5PDxcFy; tester brief `coordination/kickoff/141-connection-tester-brief.md`). Next: the tester's first part (three settings, the port read) in the tester sitting of 12-18-26 morning; then Doug enters the password, 12-18-26; then the probe, the comparison report and task 3 (from 12-19-26). |
| 133-small-faults | Released, check owed | Coordinator | 0.503.7 carried the date-without-time repair; 0.503.8 carries named breakdowns (a breakdown by a name or typed text field follows the ranking rule). Live checks in the tester sitting of 12-19-26: the calendar note with a time, the named rankings and breakdowns as Joe Mentor and Mark Marketing, the readiness card. The draft autosave gap stays open. |
| 130-no-hand-made-accounts | Building | Coordinator | Tasks 1 and 4 built on branches. Task 2 (configuration administrator script): key names chosen by Doug 12-18-26; helper starts 12-18-26 evening. Task 3 waits on Doug's administrator list; task 5 after 2 to 4. Design session on a registration path: Doug opens it (`coordination/kickoff/130-member-registration.md`). |
| 138-trainers-guide | Waiting | Coordinator | Draft approved and released. Its live check, rehearsal and publishing follow 142's task 7 (the guide revised to the new baseline), from 12-19-26. |

## Design

| Topic | State | Held by | Next step |
|---|---|---|---|

## Waiting on Doug

| Topic | State | Held by | Next step |
|---|---|---|---|
| 118-association-mailboxes | Closed | Coordinator | Proved 12-17-26 by Tess Tester's approval. Mia Membertest's mailbox is reset later, once 140 no longer sends from it. |
| 139-filter-multi-select | Released, check owed | Coordinator | Tasks 1 to 7 released (the UI-31 rule text in v0.503.4, approved by Doug 12-18-26). On at the Association and Cleveland's production. Next: the chapters at the next cut of `release`. |
| 140-session-invitations | Waiting on Doug | Doug | Tasks 1 to 7 released (to 0.503.2; the guides read and released). Next: Cleveland's production, the fields plan and then the switch, each step on Doug's go. Owed: the live check of task 6 (needs Meet transcripts at the Association, #131); Doug's review of a cancel recording who cancelled; the chapter-address ruling. |
| 136-contact-details | Waiting on Doug | Doug | Tester sitting 12-18-26: passed as Partner Manager and Joe Mentor. Fault being diagnosed: Sally Sponsor's funder records are refused (500 on the fields read). Small fault: an empty Contact type chip. Then, in the next sitting: Replace with a new number, Sally Sponsor's lists. Task 9 follows the chapter release (PI8). |
| 131-association-readiness | Waiting on Doug | Doug | Counties (Cuyahoga, Lake, Portage, Medina) and the postal address (345 N. Main St, Chagrin Falls, Ohio 44022) set at System Settings 12-18-26. Still open: login-fault recipients, Analytics Admin Team members, the keys for transcripts, text messages, postcards and video; Meet transcripts; the hosting ticket. |
| 124-analytics-access | Ready to design | Doug | Doug, 12-18-26: "yes, let's discuss where the lost figures are shown." Kickoff `coordination/kickoff/124-analytics-access.md`; Doug opens the design session. |
| 121-defect-report-detail | Waiting on Doug | Doug | Stop 2 passed (Doug, 12-17-26). Next: the switch at the other chapters, each with his go (they also need `UI_HEADER` and `UI_HELP`, #114). |
| 115-funder-session-access | Building | Coordinator | Granted on the Association 12-18-26 23:09. Doug, 23:30: "yes, write the script; bring me Cleveland's dry run." Script `scripts/grant_sponsor_session_access.py` released in 0.503.8. Next: its dry run in Cleveland's production web console (read only), 12-19-26; then the apply with Doug's go. |

## Released, check owed

| Topic | State | Held by | Next step |
|---|---|---|---|
| 122-test-sitting-faults | Released, check owed | Coordinator | (a) and (b) released; (c) done. Owed: the live check of (a) and (b), in the tester sitting of 12-19-26. |
| 137-filter-consistency | Released, check owed | Coordinator | Passed on the Association in the tester sitting of 12-18-26. Owed, Doug's only: the screen reader pass (D137) and whether the tester looks at Cleveland's production. The chapters come with the chapter release (PI8). |
| 129-grid-standard | Released, check owed | Coordinator | Every grid converted but the Integrations tables; the tester sitting of 12-18-26 passed every grid looked at. Owed: the three older Lists screens with `CAMPAIGN_LIST_SCREENS` off for the visit, in the next sitting; Doug's review of the helpers' judgement calls (D129). |
| 135-live-check-faults | Released, check owed | Coordinator | (3) and (4) settled 12-18-26. Owed: (1) the saved column widths (a drag command for the tester's browser first) and (5) loading on scroll, on Settings history, in the next sitting. |
| 134-feedback-send | Waiting on Doug | Doug | Pop-up and refusal passed 12-18-26. Step 7.1 reword: a mentor's send is recorded only once its email goes, so the drafted reword has Mentor Administration send the survey (branch `docs/134-step-7-1`, course 0.10); Doug chooses on Your list. The full send needs Tess Tester with a client whose address receives mail. |
| 128-decline-an-assignment | Closed | Coordinator | Closed 12-18-26: live check passed on the Association. Production and the chapters come with the chapter release (PI8). |
| 127-field-additions | Closed | Coordinator | Closed 12-18-26: live check passed on the Association. Production and the chapters come with the chapter release (PI8). |
| 126-ambassador-platforms | Closed | Coordinator | Closed 12-18-26: live check passed on the Association. Production and the chapters come with the chapter release (PI8). |
| 125-my-profile | Released, check owed | Coordinator | Passed as a mentor and as a sign-in with no member record (tester sitting 12-18-26). Owed: the check as a member typed Member. It needs one training sign-in set to Type Member, a save that needs Doug's go, in the next sitting. |
| 123-home-page | Released, check owed | Coordinator | Passed at 1440 pixels in the tester sitting of 12-18-26. Owed: the 900- and 600-pixel widths (a width command for the tester's browser first); the `system-overview` read on Cleveland's production when Doug names it; Doug reads the guides (D123). |

## Next ideas

Ranked; the top idea starts when a topic closes (PI7).

1. Generate Your list from QUEUE.md (PI9): QUEUE.md gains the fields the page shows (status, waiting on, next step, expected date, Doug's questions with their answer choices), and a script builds the page at every change; HANDOVER.md points to the queue for status.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 3.2 | 12-19-26 01:37 | Claude (Claude Code, coordinator) | 142: Doug's go for the four training saves of the 12-19-26 sitting recorded. |
| 3.1 | 12-18-26 23:39 | Claude (Claude Code, coordinator) | 132 handed over by Doug ("132 is ready"): design merged into release-0.504.0, the line moved to Ready to build; task 4 started. |
| 3.0 | 12-18-26 23:43 | Claude (Claude Code, coordinator) | Release 0.503.8: 133 named breakdowns released; 115's script released, Cleveland's dry run next; 134 waits on Doug's choice for step 7.1. |
| 2.9 | 12-18-26 22:56 | Claude (Claude Code, release helper 0.503.7) | Release 0.503.7: 133's date-without-time repair and 142's Operations Reason box repair released; their live checks are owed. |
| 2.8 | 12-18-26 19:07 | Claude (Claude Code, release helper 0.503.6) | Release 0.503.6 and the verdicts of the tester sitting of 12-18-26: 126, 127 and 128 closed; Next step of 123, 125, 129, 133 to 137 and 142 rewritten; 129's two lines merged into one; 115 added to Waiting on Doug (code repairs released, the grant waits on Doug). |
| 2.7 | 12-18-26 18:56 | Claude (Claude Code, coordinator) | 145 handed over by Doug ("145 is ready"): its design merged into main, the line moved to Ready to build. |
| 2.6 | 12-18-26 18:53 | Claude (Claude Code, helper 000-rulings-pi6-pi9) | New section "Next ideas" (PI7, Doug: "c"), with the idea "Generate Your list from QUEUE.md" at the top (PI9, Doug: "b"). |
| 2.5 | 12-18-26 19:20 | Claude (Claude Code, coordinator) | Merged: new topic 145-course-editor, ready to design (written as 2.4 on main at 19:10); 133 released, check owed. |
| 2.4 | 12-18-26 18:45 | Claude (Claude Code, helper) | Release 0.503.5: 133's line says named rankings are released; the live check is owed in the next tester sitting. |
| 2.3 | 12-18-26 18:40 | Claude (Claude Code, coordinator) | Release 0.503.4 and Doug's answers of 12-18-26: 133's cut released and named rankings being built; 129's style cleanup released; 130's key names chosen, task 2 next; 139's rule text released; 124 ready to design. The sitting moved to 12-18-26 evening. |
| 2.2 | 12-18-26 00:55 | Claude (Claude Code, helper) | Brought up to 12-18-26: 130 ready to build (Doug's ruling); 122 released, check owed; 139 and 140 wait on Doug; 142's proof and every Testing topic in the tester sitting of 12-18-26 morning; 133's readiness fix on a branch; 139's rule text drafted; 141's runbook written, its first part in the sitting; 129's `grid.js` clean-up with a helper; 131's counties and address set; a date on every Next step not waiting on Doug (rule 10). |
| 2.1 | 12-17-26 18:03 | Claude (Claude Code) | Release 0.503.1: 144 and 118 closed; 142 waits on Doug for the evening's time; 140's guides wait on his reading. |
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
