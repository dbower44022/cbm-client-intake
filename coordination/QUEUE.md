# The queue

Last Updated: 12-19-26 02:29 · Revision 3.4 — change log at the end.

One line per topic. Only the coordinator edits this page, in the same commit as `OPEN-ITEMS.md`, where each number's detail is. States: Waiting on Doug · Ready to design · In design · Ready to build · Building · Ready to release · Released, check owed · Closed. Open items numbered below 118 are not yet on this page; the coordinator adds one when it is picked up.

## Ready to build

| Topic | State | Held by | Next step |
|---|---|---|---|
| 145-course-editor | Building | Coordinator | Doug, 12-19-26 01:43: "Build 145 now!!!" (145.3). Tasks 1 to 5 and 7 released dark in v0.504.0 (`CENTRAL_COURSES`, `COURSES_FROM_CENTRAL` off). Tasks 6 and 8 added to v0.504.0 too: all eight tasks built. Owed: Doug's look at a picture step (145.4, preview http://localhost:9145/courses/picture-demo) and at the editor; the live steps in `prds/145-course-editor-central-rollout.md`, each with Doug's go; task 8 (guides). |
| 132-release-notes | Building | Coordinator | Plan 1.0 handed over by Doug 12-18-26 ("132 is ready"; `prds/132-release-notes-plan.md`, rulings RN1 to RN7, five tasks). Task 4 (the notes routine, documents only) started 12-18-26 per RN7. Tasks 1 to 3 (code, behind `CENTRAL_RELEASE_NOTES` and `RELEASE_NOTES`) held while six or more topics wait on a test or on Doug (PI7), as 145. Task 5 (go-live) after Doug reads the notes in Help. |
| 144-tester-role | Closed | Coordinator | All four tasks done (to 0.503.1): the tester's browser, Tester Admin, Tess Tester with mail and calendar read, `tester.md` 1.0 approved by Doug. |
| 142-association-baseline | Building | Coordinator | The proof passed in the tester sitting of 12-18-26 (step 14's one receipt inferred to be new mail). Next: task 6, arm the nightly reset; task 7, the documents (helper, 12-19-26); the run sheet's two corrections. The Operations Reason box is repaired in 0.503.7 (live check owed). **Answered by Doug 12-19-26 01:36 (answer 142.9):** "Sitting 12-19: go for the four training saves (Mark Marketing for the Member check)." Covers the sitting of 12-19-26, checks 15, 17, 22 and 23. |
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
| 134-feedback-send | Released, check owed | Coordinator | Step 7.1 reworded (Mentor Administration sends the survey; Doug 134.2) released in v0.504.0. Owed: the full send with Tess Tester and a client whose address receives mail. |
| 128-decline-an-assignment | Closed | Coordinator | Closed 12-18-26: live check passed on the Association. Production and the chapters come with the chapter release (PI8). |
| 127-field-additions | Closed | Coordinator | Closed 12-18-26: live check passed on the Association. Production and the chapters come with the chapter release (PI8). |
| 126-ambassador-platforms | Closed | Coordinator | Closed 12-18-26: live check passed on the Association. Production and the chapters come with the chapter release (PI8). |
| 125-my-profile | Released, check owed | Coordinator | Passed as a mentor and as a sign-in with no member record (tester sitting 12-18-26). Owed: the check as a member typed Member. It needs one training sign-in set to Type Member, a save that needs Doug's go, in the next sitting. |
| 123-home-page | Released, check owed | Coordinator | Passed at 1440 pixels in the tester sitting of 12-18-26. Owed: the 900- and 600-pixel widths (a width command for the tester's browser first); the `system-overview` read on Cleveland's production when Doug names it; Doug reads the guides (D123). |

## Next ideas

Ranked; the top idea starts when a topic closes (PI7).

1. Generate Your list from QUEUE.md (PI9): QUEUE.md gains the fields the page shows (status, waiting on, next step, expected date, Doug's questions with their answer choices), and a script builds the page at every change; HANDOVER.md points to the queue for status.

## Answers

One line per answer from Doug, by the item's fixed ID (coordinator.md, Asking Doug, *Answer receipts*). When a combined prompt arrives, every answer is written here first, before any is acted on. Back-filled 12-19-26 from 12-17-26 01:55, when Your list was first published, to 01:43 that night; times are Cleveland local time.

| ID | Doug's choice (his words) | Arrived | What was done |
|---|---|---|---|
| 000.1 | Process: add this rule to coordination/coordinator.md, section Asking Doug, as revision 0.5 … (entries that point at a runbook) | 12-17-26 16:05 | Written into coordinator.md 0.5 (released in 0.502.0); followed since. |
| 000.2 | Process: add this rule to coordination/coordinator.md, section Asking Doug … (plain words on this page) | 12-17-26 16:05 | Written into coordinator.md 0.5 (released in 0.502.0); followed since. |
| 000.3 | Delete the three old git stashes. | 12-17-26 16:18 | Deleted (Your list 2.5). |
| 115.1 | 115: give the Sponsor Manager Role the Partner Manager Role's session access, the Association first. | 12-18-26 22:52 | Done on the Association 23:10; checked as Sally Sponsor (Harrowgate Family Trust opens with its four sessions). |
| 115.2 | 115: yes, write the script; bring me Cleveland's dry run. | 12-18-26 23:30 | Script released in 0.503.8; Cleveland's dry run 23:43 changed nothing. Next: the apply, asked as 115.3. |
| 115.3 | 115: go for giving Cleveland's Sponsor Manager Role the Partner Manager Role's session access. | 12-19-26 01:41 | The apply at 01:44 was refused by Cleveland's CRM (HTTP 400, Bad field-level data. Should be object.); nothing was written (dry run 01:45 confirms). The script is being repaired, then a new dry run, then the same change under this go if the dry run shows the identical change. |
| 121.1 | 121: stop 2 passed. | 12-17-26 15:27 | Recorded. Next: the switch at each other chapter, each with Doug's go. |
| 122.1 | 122 (a): keep retrying, but skip the History row when the failure repeats word for word. | 12-17-26 16:05 | Released in 0.502.0; live check in the sitting of 12-19-26. |
| 122.2 | 122 (b): add a line for each box typed in, by its label only. | 12-17-26 16:05 | Released in 0.502.0; live check in the sitting of 12-19-26. |
| 122.3 | 122: delete XX Practice. | 12-17-26 16:05 | Deleted by Tester Admin 12-17-26 16:37. |
| 122.4 | Sitting 12-19: go for one test defect report. | 12-19-26 01:41 | Carried out in the tester sitting of 12-19-26. |
| 124.1 | 124: yes, let's discuss where the lost figures are shown. | 12-18-26 18:23 | Kickoff written; Doug opens the design session (124.2). |
| 129.1 | 129: convert the three older Lists screens to the grid standard. | 12-17-26 12:02 | Released in 0.500.0. |
| 129.2 | 129 (a): give User Administration and the email templates the Directories' full-height layout. | 12-17-26 16:05 | Released in 0.502.0. |
| 129.3 | 129 (b): leave Period at Last year. | 12-17-26 16:05 | Left as it is. |
| 129.4 | 129 (c): open Login faults on unacknowledged faults. | 12-17-26 16:05 | Released in 0.502.0. |
| 129.5 | 129 (d): name what is counted (“8 mentors”). | 12-17-26 16:05 | Released in 0.502.0. |
| 129.6 | 129: yes, Logins and their Contacts too. | 12-17-26 16:21 | Released in 0.502.0. |
| 129.7 | Yes, switch on the daily login-fault check at the Association. | 12-17-26 17:58 | Switched on at the Association 12-17-26; Login faults shows 11 (0.503.1 notes). |
| 130.1 | 130: script the system and test accounts (crm.config, administrators, the per-team test users) now; staff and managers come through the registration form, after a design session gives it a path for members who do not mentor. | 12-17-26 16:05 | Tasks 1 and 4 built on branches; the design session's kickoff written (130.4). |
| 130.2 | 130: keep crm.config under the administrator names; the installer's admin moves to ESPO_INSTALL_ADMIN_USER / ESPO_INSTALL_ADMIN_PASS. | 12-18-26 18:23 | Task 2's script built to these names on a branch; its dry run at the Association found nothing to do. |
| 130.3 | 130: the agreed administrators are in my note. | 12-19-26 01:41 | No note came through in the pasted prompt; asked again as 130.5. |
| 131.1 | 131: the values I have are in my note. (Counties served: Cuyahoga, Lake, Portage, Medina; Postal address: 345 N. Main St, Chagrin Falls, Ohio 44022; the other three lines blank) | 12-17-26 23:52 | Counties and postal address set at System Settings 12-18-26 00:03. The blank values asked again as 131.3. |
| 131.2 | 131: the values I have are in my note. (the same note again) | 12-18-26 00:05 | Nothing more to set; the same values were already in. |
| 132.1 | 132: yes, let's discuss how release notes reach chapter leaders. | 12-17-26 16:18 | Kickoff written; the design session line put on the page. |
| 132.2 | Role: design session. Topic: 132-release-notes. … (the line pasted into the coordinator) | 12-17-26 23:52 | Coordinator explained the line goes into a new session; the page entry said so (Your list 4.1). |
| 132.3 | Role: design session. Topic: 132-release-notes. … (pasted again) | 12-18-26 00:05 | The entry lost its answer button and says where to paste the line (Your list 4.2). Doug opened the session 12-18-26. |
| 132.4 | 132 is ready | 12-18-26 23:39 | Plan merged into release-0.504.0; task 4 (the notes, the Monday routine) done; tasks 1 to 3 held by PI7. |
| 132.5 | Tag: yes, remove the leftover release-name setting from Cleveland's production at a quiet hour. | 12-19-26 01:41 | Done after 140.16 and 115.3, one change at a time, at a quiet hour. |
| 133.1 | 133: the CLAUDE.md cut is approved. | 12-17-26 12:01 | Released in 0.500.0. |
| 133.2 | 133: approve the repair of the greyed-out Close on the provisioning pop-up. | 12-17-26 12:02 | Released in 0.500.0. |
| 133.3 | Yes, keep both session arrows live and have them say why when there is nothing to move to. | 12-17-26 17:58 | Released in 0.503.1. |
| 133.4 | 133: the CLAUDE.md cut is approved; release it. | 12-18-26 18:23 | Released in 0.503.4 (18:48). |
| 133.5 | 133: only the Analytics team and administrators see named rankings. | 12-18-26 18:23 | Released in 0.503.5 (19:25); live check in the sitting of 12-19-26. |
| 133.6 | 0.503.7: yes, release it. | 12-18-26 22:52 | Released 0.503.7 on both systems (23:07). |
| 133.7 | 133: yes, breakdowns by a name field follow the same rule. | 12-18-26 22:52 | Built; released in 0.503.8 (closes the page item “Charts that list people by name, other than rankings”, old key 133group). |
| 133.8 | 0.503.8: yes, release it. | 12-18-26 23:30 | Released 0.503.8 on both systems (23:41); live check in the sitting of 12-19-26. |
| 134.1 | 134: no licensed mailbox; reword course step 7.1 so the trainee sees the send recorded but expects no email. | 12-17-26 16:05 | Read in the code: a mentor's send is recorded only once its email goes, so this cannot be built as asked. Asked again as 134.2. |
| 134.2 | 134: yes, Mentor Administration sends the survey in step 7.1; release the reworded course. | 12-19-26 01:41 | The course revision 0.10 goes into the next release. |
| 136.1 | 136 review: tasks 5, 7 and 8 and the planned end are approved. | 12-17-26 12:01 | Recorded; task 9 (the chapters) follows the chapter release (PI8). |
| 139.1 | 139: switch FILTER_SEVERAL on at the Association | 12-17-26 15:13 | Switched on at the Association (Your list 1.5). |
| 139.2 | 139: signed in as Admin | 12-17-26 15:15 | Used for the switch at the Association. |
| 139.3 | 139: reviewed; switch FILTER_SEVERAL on at Cleveland's production. | 12-17-26 16:05 | Switched on at Cleveland's production (Your list 2.1). |
| 139.4 | 139: signed in to Cleveland's live system as an administrator | 12-17-26 16:09 | Used for the switch at Cleveland's production. |
| 139.5 | 139: the rule wording is right; release it. | 12-18-26 18:23 | Released in 0.503.4 (18:48). |
| 140.1 | Go for 140: switch SESSION_INVITATIONS on at the Association's system for the live tests. | 12-17-26 11:58 | Switched on at the Association. |
| 140.2 | For 140 live tests - [two screenshots] | 12-17-26 13:49 | Answered the mailbox entry (Your list 0.7). |
| 140.3 | I do not have a outlook, or icloud account we can use.  So go with google addresses only. | 12-17-26 13:55 | Google addresses only (Your list 0.8). |
| 140.4 | 140: signed in as Joe | 12-17-26 14:19 | Joe Mentor's part of the live tests passed (Your list 0.9). |
| 140.5 | 140: signed in as Partner Manager. | 12-17-26 14:33 | Partner Manager's part passed (Your list 1.1). |
| 140.6 | 140: doug@dougbower.com got a cancellation of Live check B at about 2:20 PM | 12-17-26 14:36 | The live tests finished (Your list 1.2). |
| 140.7 | 140: results read; start task 5, the pop-ups | 12-17-26 14:38 | Task 5 built (Your list 1.6). |
| 140.8 | 140: the pop-ups are right; release task 5 and run the check at the association | 12-17-26 15:24 | Released in 0.501.0; the check at the Association started. |
| 140.9 | 140: signed in as Mia. | 12-17-26 15:45 | Mia's part of the pop-ups' check passed (Your list 1.8). |
| 140.10 | 140: signed in as Joe. | 12-17-26 15:52 | Joe Mentor's part of the pop-ups' check done (Your list 1.9). |
| 140.11 | signed in as partner manager | 12-17-26 15:59 | Partner Manager's part of the pop-ups' check run; its result is not on the page (coordinator to confirm). |
| 140.12 | 140: put the outcome in short words on the button: “Invitation sent ✓”, “Update sent ✓”, “Saved, not sent ✓”, “Cancellation sent ✓”. | 12-17-26 16:05 | Released in 0.502.0. |
| 140.13 | 140: keep the chapter-address rule only where the new invitations are switched on. | 12-17-26 16:18 | Recorded (Your list 2.5). |
| 140.14 | 140: the guides are right; release them. | 12-17-26 23:52 | Released in 0.503.2 (12-18-26 00:08). |
| 140.15 | 140: yes, run the fields plan's dry run in Cleveland's production console. | 12-18-26 22:52 | Dry run 23:11 changed nothing: seven fields to add. Next: the apply, asked as 140.16. |
| 140.16 | 140: go for adding the seven fields to Cleveland's production CRM. | 12-19-26 01:41 | Being applied as its own change with the dry run's fingerprint, then read back (started 01:47). |
| 141.1 | Go for 141 change (c): link the private networks default-nyc1 and default-nyc3. | 12-17-26 11:58 | Applied 12-17-26. |
| 141.2 | Go for 141 change (d): join bma-intake to the private network. | 12-17-26 11:59 | Applied 12-17-26. |
| 141.3 | 141: password saved in System Settings; the message is in my note. | 12-18-26 18:23 | The note did not come through; the message asked for once more. |
| 141.4 | 141: the message is in my note. Note: Message shown after saving:  password saved | 12-18-26 18:29 | Recorded (Your list 6.0). Next: the tester's settings, then the probe. |
| 142.1 | 142: run sheet read; the evening is in my note. Note: Date of the evening (12/17/2026): Start time: 11:00 | 12-17-26 17:58 | The clean night set for 12-17-26 at 11:00 PM. |
| 142.2 | 11:00 tonight | 12-17-26 22:10 | The clean night started 22:12. |
| 142.3 | 142: yes, delete the two receipts and save the clean copy now. | 12-17-26 23:52 | Done: the clean copy saved 12-18-26 00:02. |
| 142.4 | 142: run the proof tomorrow. | 12-18-26 00:05 | The proof ran 12-18-26 18:20 to 18:35 and passed. |
| 142.5 | 142: go for the proof's reset. | 12-18-26 18:23 | The reset ran; the proof passed. |
| 142.6 | Sitting: go for the training saves. | 12-18-26 18:23 | Passed to the tester for the sitting of 12-18-26 evening. |
| 142.7 | 142: go for both: the server's scheduled job and the worker settings. | 12-18-26 22:52 | Done: the CRM's nightly job installed 23:05; the worker settings on 23:07; first run 12-19-26 4:00 AM. |
| 142.8 | 142: the Google alert for info@ of 12-17-26 22:22 was me or our testing. Close that Needs-you item now. | 12-18-26 23:32 | Closed 23:35. |
| 142.9 | Sitting 12-19: go for the four training saves (Mark Marketing for the Member check). | 12-19-26 01:36 | Recorded in QUEUE.md under 142; the four saves are made in the sitting of 12-19-26 under rule 7 and reported. |
| 144.1 | 144 is ready. | 12-17-26 16:02 | Design merged; tasks 1 to 3 released in 0.502.0. |
| 144.2 | 144: Role: design session. Topic: 144-tester-role. … (the line pasted into the coordinator) | 12-17-26 16:05 | The design session was already open; nothing more. |
| 144.3 | 144: all passwords stored successfully | 12-17-26 16:14 | The six training passwords stored; the tester's first sign-ins ran (Your list 2.3). |
| 144.4 | 144: yes, submit Tess Tester's registration on the Association's system. | 12-17-26 16:18 | Submitted; it arrived (Your list 2.7). |
| 144.5 | 144: yes, make Tester Admin on the Association's system. | 12-17-26 16:18 | Tester Admin made (Your list 2.5). |
| 144.6 | 144-approve tess tester is completed with all actions passing | 12-17-26 17:44 | Recorded (Your list 3.1). |
| 144.7 | 144: yes, replace Tess Tester's password by script | 12-17-26 17:46 | Replaced; a sign-in with it was accepted (Your list 3.2). |
| 144.8 | runbook for 140 is completed | 12-17-26 17:54 | Inferred to be 144's calendar read permission (Your list 3.4 at 17:55): confirmed by script. |
| 144.9 | 144: tester.md is right; release it and drop the word draft. | 12-17-26 17:58 | Released in 0.503.1 as tester.md 1.0. |
| 145.1 | 145 is ready | 12-18-26 18:54 | Plan merged; Ready to build (QUEUE 2.7). |
| 145.2 | 145: wait until fewer than six topics are waiting. | 12-18-26 22:52 | Held; starts when the count falls below six. |
| 145.3 | Build 145 now!!! | 12-19-26 01:43 | Overrides 145.2. Tasks 1 (stable step keys) and 2 (pictures) started by a helper at 01:45; 145 is Building. |
| 141.5 | "141.5: the message is in my note." Note: "Message shown after saving: No message is displayed" | 12-19-26 09:42 | Diagnosis started: whether the save shows a message by design and whether the connection works (helper, 09:43). |
| 115.4 | "115.4: the person is named in my note; ask them." Note: "Cleveland funder manager (name): Doug Bower - doug.bower@cbmentors.org. I logged in, and viewed every funder and none showed any sessions." | 12-19-26 09:42 | Diagnosis started: whether Cleveland's funders have any sessions at all, and whether this sign-in is an administrator (helper, read only, 09:43). |
| 145.4 | "145.4: the picture step looks right." Note: "Make it so if the user clicks or double clicks on the picture it expands to be easier to see" | 12-19-26 09:42 | Approved; the enlarge-on-click is being built (helper, 09:43). |
| 145.5 | "145.5: the guide is right." | 12-19-26 09:42 | Approved; the guide is published when the editor is switched on. |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 3.4 | 12-19-26 02:29 | Claude (Claude Code, coordinator) | Release 0.504.0: 145 tasks 1 to 5 and 7 released dark; 134's step 7.1 released. |
| 3.3 | 12-19-26 01:44 | Claude (Claude Code, helper 000-answer-receipts) | New section "Answers": every answer by its fixed ID, back-filled from 12-17-26, with the six answers of 01:41 and "Build 145 now!!!" (01:43). Doug, 12-18-26: "There is no unique identifier on these items, so how can I check the status of an item?" |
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
