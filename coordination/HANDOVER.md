# Coordinator handover

Last Updated: 12-22-26 13:39 · Revision 10.3 — change log at the end.

What is in flight, for a new coordinator. State only: the queue and Doug's answers are `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a terminal on Doug's desktop computer (host name doug-System-Product-Name), type `cd ~/Dropbox/Projects/cbm-client-intake`, then `claude`, and paste: `Role: coordinator. Read coordination/coordinator.md and carry on.`

## State at 12-22-26 13:39

**In flight (12-23-26 22:31):** 0.520.0 (#158 tasks 3 and 4) pushed 22:31 on Doug's "a". Two helpers build #158 task 6 (`feat/158-resources-design-central-review`) and task 7 (`feat/158-resources-design-members-app`), each ending in Doug's look at a local copy. **Task 6 is built** (`4a631a0d`); this session runs its local copy, http://127.0.0.1:9069/central/dev/as/both, and Doug's look is asked as 158.6 (12-23-26 22:56). To carry over: the production bucket's rule must also allow `https://central.businessmentorsassociation.org`; ask whether one Committee member may publish a revision alone; the Submissions grid cuts its Decision column at 1440 pixels. Task 5 (the backup) and #169 task 1 both change `worker.py`, so one waits for the other: #169 task 1 is built (`75550ae2`, `feat/169-central-modes-connections`; not merged), and the backup is being built on top of it since 12-23-26 22:56 (`feat/158-resources-design-backup`). **12-23-26 23:04:** #158 task 7 is built (`7f7fb718`; its local copy runs at http://127.0.0.1:9158/, process 842897, not of this session's tasks); #169 task 1, #158 tasks 6 and 7 and #158 task 5 (the backup, built, 12-23-26 23:14) are merged on `release-0.521.0` (`~/work/release-0.521.0`; no version set; full suite 12-23-26 23:19: 9,893 passed, 1 failed, a test since corrected; run it again on the final version; waits for Doug's looks 158.6 and 158.7). For Doug later: 158.9, the backup account at Backblaze (steps 5 to 9 of `prds/158-resources-rollout.md`), who owns and pays it, before real use only. **#169 task 2 is built** (12-23-26 23:35, `791bf77f`) and merged there too; this session runs its local copy at http://127.0.0.1:9169/as/tess; Doug's looks passed (12-23-26 23:55: 158.6, 158.7, 169.3). 0.521.0 is assembled there (12-24-26 00:43, `d76dff29`), live. #169 task 3's documents and Doug's runbook are merged (12-24-26 00:56). Its live steps are in `prds/169-central-modes-plan.md`, "Task 3: the live steps", in that order: the address is entered (169.4); now Doug's runbook, https://claude.ai/artifact/HhG4kU7uc4mXBjPv4vChFX, which ends with "169: the production code is entered", then the switch within 72 hours. **12-24-26 01:05:** #158 task 8 is built (`10b8a348`, `feat/158-resources-design-client-link`, not merged; its local copy runs at http://127.0.0.1:9181/, process 1102121); Doug's look is 158.12. Task 9, the public page, is built (12-24-26 01:19, `db703775`, `feat/158-resources-design-public-page`, on top of task 8; its local copy runs at http://127.0.0.1:9191/); Doug's look is 158.13; its branch calls the go for the switch 158.9, which is taken: renumber it when merged. **12-24-26 01:43:** task 10, the assistant, is built too (local copy http://127.0.0.1:9201/). Tasks 8 to 10 are merged on `release-0.522.0` (`~/work/release-0.522.0`, on top of 0.521.1; no version or suite yet). Task 11's documents are merged there too (12-24-26 01:52); `fix/158-loose-ends` too. **0.522.0 is assembled there (`446e6cf3`; it holds 0.521.1), full suite passed 12-24-26 02:15; not pushed: Doug's looks passed 12-24-26 10:25; it waits for his yes (158.26).** **12-24-26 10:29: 0.522.1 (branch `release-0.522.1`, the same worktree) adds two repairs of #172 and replaces it; full suite running.** #172's three questions and the answers to the reporters: `prds/172-cleveland-reports/README.md`. No helper is running. **For Doug, from the guide's helper, one at a time, none before the Association's switches:** the backup account's owner; the AI model and each chapter's limit; the first categories; the server size (about $10 to $14 a month more); where `bma-central`'s alerts go; which chapter is first (recommended Finger Lakes); who approves what Cleveland submits (nobody may approve their own chapter's); how long old versions are kept (recommended 30 days); whether the second chapter release moves from 01-18-27 to 01-25-27 (recommended). `resources-guide.md` joins the help assistant's list in `helpdesk/agent.py` when Resources goes on. The Association can start before 01-04-27; production central and the chapters cannot. Doug's looks are 158.12 (client link), 158.13 (public page) and the assistant's screens; the gos in `prds/158-resources-rollout.md` are 158.8, 158.9, 158.14, 158.15 (the paid comparison, up to $3) and 158.16. Earlier: the second is done: the repairs are assembled as 0.521.1 (`~/work/release-0.521.1`, full suite passed 12-24-26 01:33, its push asked of Doug), being the repairs (`fix/171-repairs`: #168 (12), #171 (1) and (2), the masking of clients' links). Tell him then: every member of the Association sees *System Admin ▾* with two entries. #169's live steps 1 to 3 fall within 72 hours, the life of an enrollment code. Before real use: one large video copied on the test bucket, because `Storage.move` compares MD5 marks. For task 6 or 7: a *Remove* for a refused file in a draft. For Doug: sound and film inside a PowerPoint, and an Excel file linked to another, are refused (RD4 read strictly). For task 10: the 5.6 models have no price in `enrichment/research.py`. Next for Doug , one at a time: how trainees reach the Google mailbox (156.6), the Sponsor Manager Role's two rights (153.2), the action log's record type for Submission Admin (#168 (11)), two out-of-date lines in the root `CLAUDE.md` (609 and 1257; asked, not answered). Topics 169 and 170 are in design, each in its own session.

**Live:** 0.521.0 on the Association's system and on Cleveland's production, read 12-24-26 00:50; pushed 12-24-26 00:48; 0.520.0 on both systems before it. Chapters on `release`: v0.461.0; the first chapter release is Monday 01-04-27 (Doug's 000.5), its batch question on Your list 12-31-26. Next version: 0.521.1 (repair) / 0.522.0 (feature). Next open-item number: 173. Every entry under "Live changes" is safe to leave.

**The hold on pushes ended 12-22-26 14:37:** the session "Cleveland feature flags" reports its seven changes to Cleveland's production CRM finished and read back; roles changed there: CustomAppAPIRole, Mentor Role, Mentor Administration Role, Marketing Admin Role (new record types only). Its entry is under Live changes; its branch `feat/89-chapter-news-cleveland` (`a9c22459`) goes into the next release.

**A date to work towards (12-22-26 22:56):** Doug's session for Cleveland is Wednesday 01-20-27, a demonstration and discussion for mentors and some partner and funder managers, shown mostly on the Association's system; no course is taken in the room (told by the session "Cleveland feature flags", which is drafting the script). It uses `training/association-training-guide.md` 0.8 and sections 1 to 3 and 7 of the Business Evaluation course, so 124's corrected course text must be live before it. **Keep 01-19-27 and 01-20-27 free of any release and any clean night at the Association.** Planned, not approved: the nightly reset held through 2027-01-20, with a sample client, a survey answer and a news item made on 01-19-27. The second chapter release falls on Monday 01-18-27: decide then whether it moves.

**After 0.512.4 (12-22-26 22:56):** on Cleveland's production no conversation was marked by a failed summary (834 summarised, 77 a real Uncertain, 0 failures), so nothing is put back. Owed: in tomorrow's sitting, a mentor's first and last name searched in the Mentors grid. No hold on pushes; Doug has not run the training sign-ins command, and the session "Cleveland feature flags" messages before he does.

**In flight (12-22-26 13:39):** no helper is running. **Release 0.512.0** (154's filter, 153's repairs) is assembled and tested in `~/work/release-0.512.0` (`ede98098`), pushed 12-22-26 14:37 on Doug's 154.1. **Built, waiting on Doug:** 141's columns (`feat/141-list-contact-fields-columns`, 141.11; migration 0075; this session runs the local copy on port 9054), 152's seeder (`feat/152-training-records`, 152.2; not to be merged before it), 130's guide (`docs/130-member-registration-guide`, 130.11), 124's course texts (`docs/124-analytics-access-courses-and-guides`; released only once `HOSTED_FIGURES` is on at the Association), 155's plan (155.1), 156's plan (156.1, and 156.2: whose Constant Contact account the Association is connected to; on "real or not sure", switch *Mailing list sync* and *Campaign list copies* off there). **The sitting of 12-23-26** is planned in `coordination/kickoff/tester-sitting-12-23-26.md` (30 checks, from 10:15 UTC, no push while it runs; its password email check needs 000.15). This session has it scheduled for 5:19 AM; a new coordinator must start it itself. Add to it 154's two lists and 153's repairs once 0.512.0 is live.

**Doug's Your list page:** https://claude.ai/artifact/6wnVSsUg43opuhK6vBBEEq (slug `3023e430-8255-4ad6-8a7d-e06ba11e8886`), revision 7.97 or later. Open questions: 000.15, 124.5, 130.10, 130.11, 130.12, 141.10, 141.11, 149.8, 150.2, 150.3, 152.2, 153.1, 153.2, 154.1, 155.1, 156.1, 156.2, 158.1 (a personal address for 149's live check; Doug's +demo address, which worked for 134, is the coordinator's suggestion, not yet his answer). Every answer is under "Answers" in `QUEUE.md`.

**Dropbox checkout:** `main` ahead of `origin/main` by documents only (142's updates for the new copy, the 12-22 sitting report, coordination notes); pushed at hand-over. Untracked: `scripts/export_client_contacts.py` (on purpose).

**Branches and worktrees:** as under In flight.

**Closed 12-20 to 12-22:** 121, 122, 123, 125, 129, 131, 133, 134, 135, 136, 137, 139, 146. Leftovers in open items 147 (ten points, several for Doug) and 148 (the Association's blank settings).

**Topic by topic (open):**
- **149 temporary password by email:** tasks 1 to 4 live (0.508.4 to 0.509.2), the lock on everywhere, the email and Send a new temporary password switched off (`TEMP_PASSWORD_EMAIL`; never on before the live check). Task 5: the live check on the Association with a real mailbox (go 149.6 given; address owed, 149.8), then the guides, `mentoradmin/CLAUDE.md` and the root CLAUDE.md rule; then the switch per system with Doug's go. Topic 146's course step 3.4 changes when it is switched on.
- **142 clean baseline:** second clean night done (copy `2026-12-22_044404`), morning proof passed 12-22-26; documents updated. Owed: step 4.4, the first whole week, on 12-28-26 or later; then close.
- **140 session invitations:** On at Cleveland's production since 12-20-26 23:20; calendar grant confirmed. Closes when a real Cleveland session shows invitationStatus Sent.
- **132 release notes:** code live; notes in Help on the Association (weeks to 12-14-26 published). Task 5 (go-live at `bma-central` and the chapters) with the chapter release of 01-04-27, each step with Doug's go. Monday routine each week.
- **145 course editor:** step 2 (`bma-central`) after the chapter release, with its runbook and Doug's go.
- **141 list engine:** released dark (0.506.0); the live check at the Association (switch on, three lists' counts unchanged, a campaign build unchanged, one list of each link kind, switch off) is go-and-report on a test system; not yet run.
- **130 no hand-made accounts:** scripts tasks 1 to 4 released; the Association's support administrator made by script and in the clean copy; task 5 and the registration track (tasks 2 to 4) open.
- **124 analytics access:** task 1's readings (the Association read 12-20-26: Mark Marketing only), task 7, and each system's change with Doug's go.
- **138 trainer's guide:** its live check, rehearsal and publishing, now that 142's documents are done.

**Test accounts:** Tester Admin and Tess Tester; passwords in `~/.config/cbm-bma/tester-credentials.json` (never read by a session).

**Topic by topic (detail in `OPEN-ITEMS.md` by number, state in `QUEUE.md`)**
- **145 course editor:** all eight tasks in 0.504.0, dark (`CENTRAL_COURSES`, `COURSES_FROM_CENTRAL`); picture enlarge on `main` (145.4); guide approved (145.5). Owed: the live steps in `prds/145-course-editor-central-rollout.md`, each with Doug's go; a tester walking the guide on the Association's test central system; the Business Evaluation demo course has 30 steps missing a line (cannot be published from the editor until filled).
- **132 release notes:** the notes and the Monday routine done (task 4); code tasks 1 to 3 held by PI7. Next notes Monday 12-21-26.
- **134 feedback send:** step 7.1 released in 0.504.0. Owed: the full send with Tess Tester and a client whose address receives mail.
- **142 clean baseline:** the first nightly reset ran cleanly 12-19-26 (sitting checks T142-1 to T142-5 passed). Next: 142.10 (Doug reads the first morning), then the hold test (task 6's checks), then task 7, the documents (the root `CLAUDE.md` line "does not reset nightly" and `SANDBOX-RESET.md` are now untrue).
- **141 list contact fields:** cause of the failed connection found (Live changes, 141). Next: 141.6, the route; then the re-save (by Doug or a sitting whose permission check allows it), the probe, the comparison report, task 3.
- **115 funder session access:** granted on the Association and on Cleveland's production (Live changes). Doug's 115.4: as Doug Bower at Cleveland no funder shows a session. Open: 115.5, whether to close Cleveland's access again.
- **140 session invitations:** the seven fields are on Cleveland's production (Live changes). The switch at Cleveland is its own question to Doug, not yet asked.
- **133 small faults:** the date refusal and the time pick passed in the sitting; the "Please check" pop-up released in 0.504.0. Owed: the named rankings, which need a ranking that names people (none on the panels looked at); the draft autosave gap stays open.
- **136 contact details:** Replace with a new number and Sally Sponsor's Funder Management passed (sitting 12-19-26); the empty chip repaired in 0.504.0. Task 9 follows the chapter release (PI8).
- **122 test sitting faults:** (b) passed with a finding (searches now counted, 0.504.0); no reference shown after sending (122.5 asks). (a) could not run: no profile with an unfinished provisioning.
- **123 home page:** 900 and 600 pixels passed. Owed: the `system-overview` read on Cleveland's production, Doug's reading of the guides (D123).
- **125 My Profile:** owed the check as a member typed Member; Mark Marketing has no member profile, so it needs a sign-in that has one.
- **129 grid standard:** owed the three older Lists screens with `CAMPAIGN_LIST_SCREENS` off for the visit; Doug's review of the judgement calls (D129).
- **135 live check faults:** (1) the saved column widths and (5) loading on scroll passed 12-19-26.
- **137 filter consistency:** owed Doug's screen reader pass (D137); the chapters with the chapter release.
- **130 no hand-made accounts:** tasks 1, 2, 4 on branches; task 3 waits on the administrator names (130.5); the registration design session (130.4).
- **131 Association readiness:** the remaining values (131.3).
- **124 analytics access:** Doug opens the design session (124.2).
- **138 trainer's guide:** follows 142's task 7.
- **139 filter multi-select:** the chapters at the next cut of `release`.
- **121 defect report detail:** the switch at the other chapters, each with Doug's go.

**Next tester sitting:** still owed from `coordination/sittings/2026-12-19-report.md`: 129's switch-off visit, 141's re-save, 125 with a sign-in that has a member profile, 122 (a) with a profile whose provisioning did not complete, 133's named rankings with a ranking that names people. The tester's permission check refused every save on System Settings (T141-2, T129-6): a sitting check that saves a setting needs that settled first, or goes to Doug with the reason (rule 9).

## Live changes

One entry per change to a live system that is not finished or not safe to leave. A new coordinator's first reply lists every entry marked "no" before anything else (`coordinator.md`, "Starting as a new coordinator").

**115 · Cleveland's production: the Sponsor Manager Role gained session access**
- **System:** Cleveland's production CRM (crm.clevelandbusinessmentors.org), role table.
- **What changed:** the Sponsor Manager Role gained `CSession`: create yes, read all, edit team, delete no, stream all (the Partner Manager Role's entry). The dry run after it reports "Nothing to do".
- **When:** 12-19-26 01:57 (the first apply at 01:44 was refused and wrote nothing).
- **Doug's go:** "115: go for giving Cleveland's Sponsor Manager Role the Partner Manager Role's session access." (115.3)
- **Saved copies and undo:** the role before the run is in `~/.config/cbm-cleveland/undo-115/115-cleveland-apply-2.txt`. Undo, in the production web console: `scripts/grant_sponsor_session_access.py --undo absent` (dry run), then with `--apply --production`.
- **What could silently undo it:** a role import from an older copy; a restore of Cleveland's CRM from before 12-19-26.
- **Next:** 115.5, Doug's choice whether to close it again (his 115.4: no funder at Cleveland shows a session).
- **Safe to leave as it is: yes.**

**140 · Cleveland's production: seven session-invitation fields**
- **System:** Cleveland's production CRM, entity `CSession`.
- **What changed:** seven fields added by `scripts/apply_crm_plan.py scripts/plans/session-invitations.json`, fingerprint `7b280139f555`; read back against the CRM's metadata; the dry run after reports nothing to do (fingerprint `4f53cda18c2b`). The feature's switch stays off at Cleveland.
- **When:** 12-19-26 01:51.
- **Doug's go:** "140: go for adding the seven fields to Cleveland's production CRM." (140.16)
- **Saved copies and undo:** output `~/.config/cbm-cleveland/140-apply.txt`. Undo: remove the seven fields by hand in Entity Manager (no script).
- **What could silently undo it:** a restore of Cleveland's CRM from before 12-19-26.
- **Next:** the switch at Cleveland, its own question to Doug.
- **Safe to leave as it is: yes.** Nothing reads the fields while the switch is off.

**132 · Cleveland's production: the leftover release-name setting removed**
- **System:** DigitalOcean application `aa1ddf69-f359-4b53-91ba-035cbed7bd53` (Cleveland's production), web component.
- **What changed:** `RELEASE_TAG` (`v0.217.0`) removed. Deployment `690c910d` ACTIVE.
- **When:** 12-19-26 02:00.
- **Doug's go:** "Tag: yes, remove the leftover release-name setting from Cleveland's production at a quiet hour." (132.5)
- **Saved copies and undo:** `doctl apps update aa1ddf69-f359-4b53-91ba-035cbed7bd53 --spec /home/doug/.config/cbm-cleveland/prod-spec.before-tag-2026-12-19-0158.yaml` (the spec after is `prod-spec.after-tag-2026-12-19-0158.yaml` beside it).
- **What could silently undo it:** a `doctl apps update` from an older specification, such as the stale local overlay `.do/app.prod-crm.yaml`.
- **Next:** none.
- **Safe to leave as it is: yes.**

**142 · The Association's clean test data: the clean night**
- **System:** the Association's CRM server, 104.131.180.52.
- **What changed:** the CRM was put back to its saved copy of 12-08-26, the test records were removed, the deleted rows were erased for good, and a new clean copy was saved over the old one. The script that resets the CRM was replaced by the released one.
- **When:** 12-17-26 22:12 to 12-18-26 00:02; the new copy is `2026-12-18_045435` (UTC).
- **Doug's go:** "142: yes, delete the two receipts and save the clean copy now." (142.3)
- **Saved copies and undo:** the old clean copy is kept at `/var/lib/cbm-sandbox/golden-12-08-26`; the old reset script at `/usr/local/sbin/reset_crm_sandbox.py.before-142`. No undo command written: the run sheet (`prds/142-association-baseline/clean-night-run-sheet.md`, steps b4 and l7) says "copy the four files of `/var/lib/cbm-sandbox/golden-12-08-26` back into `/var/lib/cbm-sandbox/golden`" and "copy `/usr/local/sbin/reset_crm_sandbox.py.before-142` back over it". Neither brings back the records removed; the restore and the erasing cannot be undone.
- **What could silently undo it:** a restore of the server from a backup taken before 12-18-26 (whether one exists is not checked). A reset with `--apply` goes to the new copy, which is intended.
- **Next:** none for this entry; the nightly reset below.
- **Safe to leave as it is: yes.** The proof passed 12-18-26; the first nightly reset to this copy passed 12-19-26.

**142 · Task 6a: the Association's nightly CRM reset, the server's scheduled job**
- **System:** the Association's CRM server, 104.131.180.52 (root's scheduled jobs).
- **What changed:** one line added to root's crontab: `0 9 * * * /usr/bin/python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates >> /var/log/cbm-sandbox-reset.log 2>&1`.
- **When:** 12-19-26 04:05 UTC. First run 12-19-26 09:00 UTC: ran cleanly (sitting of 12-19-26, T142-1 to T142-5 passed).
- **Doug's go:** "142: go for both: the server's scheduled job and the worker settings." (142.7)
- **Saved copy and undo:** the old crontab is `/root/crontab.before-142-arm-2026-12-19-0405`. Undo: `ssh -i ~/.ssh/crm-bma root@104.131.180.52 'crontab /root/crontab.before-142-arm-2026-12-19-0405 && crontab -l'`.
- **What could silently undo it:** the crontab replaced from an older copy; a restore of the server from before 12-19-26; the old script copied back over the released one (it fails on `--shift-dates`). A hold (`.sandbox-hold`) skips a night and only writes to the log, with no alert.
- **Next:** 142.10, then the hold test (task 6's checks).
- **Safe to leave as it is: yes.** It resets only to the clean copy the proof passed.

**142 · Task 6b: the Association's nightly reset, the application's worker settings**
- **System:** DigitalOcean application `bma-intake` (`1944c6a4-ac65-4982-bad1-d3f637d91fb5`, context `bma`), component `delivery-worker`.
- **What changed:** four environment values: `SANDBOX_NIGHTLY_RESET=true`, `SANDBOX_RESET_HOUR=10`, `SANDBOX_RESET_TZ=UTC`, `SANDBOX_CRM_RESET_HOUR_UTC=9`. Deployment `ae46d3b0` ACTIVE 12-19-26 04:07 UTC.
- **When:** 12-19-26 04:07 UTC. First run 12-19-26 10:00 UTC: ran cleanly (same sitting).
- **Doug's go:** "142: go for both: the server's scheduled job and the worker settings." (142.7)
- **Saved copy and undo:** `doctl --context bma apps update 1944c6a4-ac65-4982-bad1-d3f637d91fb5 --spec ~/.config/cbm-bma/bma-intake-spec.before-142-arm-2026-12-19.yaml`.
- **What could silently undo it:** any older specification applied; a `/setup` override of the hour or the time zone.
- **Next:** as 6a, then task 7, the documents.
- **Safe to leave as it is: yes.**

**115 · The Association's Sponsor Manager Role gained session access**
- **System:** the Association's CRM (crm.businessmentorsassociation.org), role table.
- **What changed:** the Sponsor Manager Role gained `CSession`: create yes, read all, edit team, delete no, stream all. Checked as Sally Sponsor 12-18-26 and again in the sitting of 12-19-26 (T136-2b).
- **When:** 12-18-26 23:09.
- **Doug's go:** "115: give the Sponsor Manager Role the Partner Manager Role's session access, the Association first." (115.1)
- **Saved copy and undo:** files in `~/.config/cbm-bma/undo-115/`. Undo: run `grant_sponsor_sessions.py --restore sponsor-manager-role-before-20261218-230909.json` under `scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env`.
- **What could silently undo it:** a role import from an older copy. The nightly reset keeps the role table (`KEEP_TABLES`).
- **Next:** none.
- **Safe to leave as it is: yes.**

**145 · The Association: *Central services — courses* switched on**
- **System:** the Association's application `bma-intake`, System Settings override `central_courses`.
- **What changed:** Off to On by Tester Admin, Reason "145.6: Doug's go, step 1 of the course rollout"; overrides 139 to 140. The import's dry run matched the rollout file (9 would import, 2 left out). The import itself refused: the script reads only the deployment's environment, not System Settings; nothing written. Fix on `fix/145-import-overrides` for release 0.505.0; the import runs after that release under the same go.
- **When:** 12-19-26 11:22:59.
- **Doug's go:** "145.6: go for step 1 on the Association's test central system: switch on, dry run, import."
- **Saved copies and undo:** Off at System Settings, or *Reset to deployment value* (false). Screenshots `/home/doug/.cache/cbm-tester/shots/20261219-1122*.png`.
- **What could silently undo it:** a reset of the setting; the nightly reset keeps `app_setting`.
- **Import done 12-19-26 18:31 to 18:34** on 0.505.0: 9 courses imported, 2 test courses left out; a second dry run reports all 9 held. The import cannot be undone from a screen; no chapter reads the courses while `COURSES_FROM_CENTRAL` is off.
- **Next:** the History tab's line read by the tester; step 3.1 in the sitting of 12-20-26.
- **Safe to leave as it is: yes.** No chapter fetches courses while `COURSES_FROM_CENTRAL` is off.

**142 · The hold test: the Association's nightly reset held for 12-20-26**
- **System:** the Association's application `bma-intake`, System Settings override `SANDBOX_RESET_HOLD_THROUGH`; one training record.
- **What changed:** the hold set to 2026-12-20 (Reason "142.10: Doug's go, the hold test"), 16:36 UTC; /healthz shows `resetHold.inForce true`, and `reset_crm_sandbox.py status` on the CRM server reports the hold. Marker: Wally Walrus's Personal interests changed from "Fictional sandbox mentor — training data only." to "Hold test 12-19-26", 16:37 UTC.
- **Doug's go:** "142.10: the first morning is good; go on to the hold test."
- **Undo:** empty the setting at System Settings; the marker is restored by the next unheld reset (12-21-26).
- **Next, 12-20-26 after 10:00 UTC:** `tail -n 40 /var/log/cbm-sandbox-reset.log` on the CRM server shows the hold and no restore; the worker log shows a skip; Wally's text still reads "Hold test 12-19-26"; then clear the hold and confirm /healthz. On 12-21-26, check the reset resumed (Wally's text restored).
- **Safe to leave as it is: yes.** It lapses by itself after 12-20-26.

**141 · Marketing lists by any field: the CRM database connection**
- **System:** the Association's CRM server (104.131.180.52), its DigitalOcean account (context `bma`) and its application `bma-intake`.
- **What changed:** (a) a database user, `cbm_reader`, that can only read; (b) the database's port opened on the server's private address only, with firewall rules admitting only the private network; (c) the account's two private networks linked; (d) the application joined to the private network `default-nyc1`. All six connection settings present; Doug saved the password (141.4); a re-save showed no message (141.5).
- **Cause found 12-19-26:** the connection fails because the CRM server has no route back to `10.116.0.0/20`; its replies leave by the public gateway. Proposed fix, awaiting Doug's go (141.6): `ip route replace 10.116.0.0/20 via 10.108.0.1 dev eth1`, and the same line in `/usr/local/sbin/cbm-crm-db-firewall` so it survives a reboot. Not yet written in `OPEN-ITEMS.md` or the plan.
- **When and Doug's go:** (a) 12-16-26 23:34, "go" (23:33); (b) 12-16-26 23:58 to 12-17-26 00:33, "go" (23:57); (c) 12-17-26 11:58, "Go for 141 change (c): link the private networks default-nyc1 and default-nyc3." (141.1); (d) 12-17-26 12:00, "Go for 141 change (d): join bma-intake to the private network." (141.2).
- **Saved copies and undo** (`prds/141-crm-database-access-plan.md`, revision 0.5): (a) `undo-user --apply`; (b) `undo-firewall --apply`, `undo-port --apply` (the CRM's file was saved as `/var/www/espocrm/docker-compose.yml.pre-cbm-db-port-20261217-053315`) and `doctl compute firewall remove-rules b56133f8-9acd-4d3d-af6e-3c0a15e5cdd7 --inbound-rules "protocol:tcp,ports:3306,address:10.116.0.0/20"` (the cloud firewall `crm-crm.businessmentorsassociation.org`); (c) `doctl vpcs peerings delete bf6e1567-a225-4794-9e25-077cd5683ab0`; (d) no undo command written yet (the specification without the private network, a second redeploy; no copy of the old specification is recorded).
- **What could silently undo it:** for (b), the CRM command script's `restore` of an older backup, or copying back a `docker-compose.yml.pre-…` saved before 12-17-26 00:33, takes the port away (never wider). For (d), a `doctl apps update` from a specification without the `vpc` key, such as the stale local overlay. A push to `main` keeps the specification.
- **(e) The route, 12-19-26 about 11:20, Doug's go 141.6 ("141.6: go for adding the route on the Association's CRM server."):** `ip route replace 10.116.0.0/20 via 10.108.0.1 dev eth1` on the CRM server, and the same line added at the end of `/usr/local/sbin/cbm-crm-db-firewall` (run at boot by `cbm-crm-db-firewall.service`). Read back: `ip route get 10.116.0.5` goes via 10.108.0.1 dev eth1; other traffic still leaves by eth0. Saved copies: `/root/route.before-141-20261219-155113`, `/usr/local/sbin/cbm-crm-db-firewall.before-141-route`. Undo: `ip route del 10.116.0.0/20 via 10.108.0.1 dev eth1` and `cp -p /usr/local/sbin/cbm-crm-db-firewall.before-141-route /usr/local/sbin/cbm-crm-db-firewall`. Silently undone if `scripts/crm_db_reader.py` rewrites the firewall script (the generator writes it since `c2d97fd3`, in release 0.505.0: `firewall --private-address 10.108.0.2 --admit 10.116.0.0/20 --route-via 10.108.0.1 --route-dev eth1`). SSH note: never port-check this server with `/dev/tcp`; fail2ban banned a helper's address for it.
- **Proved 12-19-26 16:38 UTC:** the tester re-saved "CRM database user"; the probe answered `read_only` ("Connected, encrypted and read-only. This user can read 175 tables."). **Next:** the comparison report and task 3.
- **Safe to leave as it is: yes.** Doug's checks, 12-18-26 about 01:10: the port does not answer on the public address; `cbm_reader` is refused a write. The list feature's switch stays off.

**140 · Cleveland's production: Session invitations switched on**
- **System:** Cleveland's production application, System Settings override `session_invitations`.
- **What changed:** Off (Default) to On (Override), Reason "140: Doug's go, Decision 4 (12-20-26)", saved 12-20-26 23:20:40 (04:20:40 UTC) in Doug's signed-in Chrome tab; Google Calendar events On by deployment.
- **Doug's go:** "Decision 4: switch session invitations on at Cleveland now." (000.9)
- **Undo:** System Settings → Integrations → Google Workspace → Calendar → Session invitations → Reset to deployment value.
- **What could silently undo it:** a reset of the setting.
- **Next:** check the Calendar delegation's scopes (the panel lists none for calendar); a real session seen with the new invitation.
- **Safe to leave as it is: yes.** An hour's log watch saw no error.

**146 · The Association: Training mentors switched on**
- **System:** the Association's application, System Settings override `training_mentors`, 12-21-26 04:37 UTC, Reason "146: live check after 0.507.0" (standing approval, rule 7).
- **Undo:** Off, or Reset to deployment value.
- **Safe to leave as it is: yes.**

**132 · The Association: release notes in Help**
- **What changed:** System Settings overrides `central_release_notes` On (12-21-26 00:16) and `release_notes` On (01:41), Reason "132.6: Doug's go"; a publishing key issued in the web console (its hash kept; the key only in `~/.config/cbm-central/publish.env`); six notes published to the Association's own central system.
- **Doug's go:** "132.6: go for the four steps on the Association."
- **Undo:** both switches Off at System Settings; the notes stay in the central store (replaced by publishing again).
- **Safe to leave as it is: yes.** The nightly reset keeps the notes, the key's hash and the overrides.

**142 · The Association: the second clean copy**
- **What changed:** 12-21-26 21:00 to 23:44 (Cleveland time), under Doug's 142.12, 142.14 and 142.15: the CRM restored to the 12-18 copy, the support administrator made again, the training-data fixes applied (sessions ahead, Halstead Print Works Active), the applications' record tables emptied and demo links remade, and a new clean copy captured, `2026-12-22_044404`.
- **Undo:** copy the four files of `/var/lib/cbm-sandbox/golden-12-18-26` back into `/var/lib/cbm-sandbox/golden` (the run sheet's § 5); it cannot bring back anything made since.
- **Next:** the morning's proof after 10:05 UTC 12-22-26.
- **Safe to leave as it is: yes.**

**Cleveland's production CRM: seven changes, 12-22-26** (made by the session "Cleveland feature flags"; its report, not checked by the coordinator)
- **System:** crm.clevelandbusinessmentors.org, from the production web console, `scripts/apply_crm_plan.py --apply --production --expect <fingerprint>`; every plan ended "Applied and verified".
- **What changed:** (1) Business Evaluation: CBusinessEvaluation (`89d89d28b53b`), CActionItem (`1dd0c354c974`), two CClientProfile fields; (2) feedback surveys: CSurveyResponse (`b3aff8f4964e`); (3) Ambassador Program: CAmbassadorActivity, four referredBy links, two options (`cd9452b2eb67`); (4) contact details: CContactDetail (`9b8a3e37d7f5`); (5) event hosting: CEvent.hostedBy (`6eb4fc2d5940`) and its options (`dc0909bb8b7a`), which has no switch, so by the code Event Administration there offers the hosting method from now on (not looked at on screen); (6) newsletter: CProspect.buttonPlacement and two options (`6d5b54718c79`); (7) member form: two options (`ef0b5fceb5ea`). Roles, new record types only: CustomAppAPIRole, Mentor Role, Mentor Administration Role, Marketing Admin Role. No switch changed.
- **When:** 12-22-26 14:28 to 14:36.
- **Doug's go:** given in that session: asked to approve checking for a recent backup and applying changes 1 to 7 with their permissions today, and preparing the Chapter News release that allows Cleveland, he answered "yes".
- **Saved copies and undo:** `~/.config/cbm-cleveland/undo-group3/` (all 12 roles before the run, and the outputs); server backup 04:04 UTC and database dump 02:00 UTC that day, both from before. No undo script: remove by hand in Entity Manager; put a role back from the saved copy.
- **What could silently undo it:** a restore from before 12-22-26 14:28; a role import from an older copy.
- **Proved 12-22-26 14:41 on 0.512.0:** a dry run after the apply of every plan and of the role grants reads nothing to do (outputs beside the saved copies). **Next:** that session has asked Doug whether to switch on Business Evaluation, Feedback surveys, Ambassador Program, Contact details and the Email template editor at Cleveland; it messages the coordinator before starting. Held there, not applied: Grants, and managers reaching their own partners and funders.
- **Safe to leave as it is: yes.**

**Cleveland's production: four features switched on, 12-22-26** (by the session "Cleveland feature flags"; its report)
- **System:** Cleveland's production application, System Settings overrides `business_evaluation`, `feedback_surveys`, `ambassador_program`, `email_template_editor`.
- **What changed:** each from Off (default) to On (override), 14:44 to 14:47, signed in as Admin; overrides 34 to 38. Each page opens. Still Off: `intake_survey`, `evaluation_analyze_unassigned`, the four `feedback_on_` moments, `contact_details`; `evaluation_analysis_seconds` is 0.
- **Doug's go:** "approved", in that session, to switching on Business Evaluation, Feedback surveys, Ambassador Program and the Email template editor at Cleveland.
- **Undo:** the same page, Off or *Reset to deployment value*, one at a time.
- **What could silently undo it:** a reset of a setting.
- **Next:** a check as an ordinary member of each team (the tester works only on the Association, so Doug names who); Contact details waits on its conversion's dry run and `OPEN-ITEMS.md` 147 (9); 147 (10), whether mentors see each response's own score, now matters at Cleveland.
- **Safe to leave as it is: yes.**

**89 · Cleveland's production CRM: Chapter News added, 12-22-26** (by the session "Cleveland feature flags"; its report)
- **System:** crm.clevelandbusinessmentors.org, from the production web console on 0.512.1.
- **What changed:** CChapterNews and CChapterNewsReceipt, 11 fields, 2 links (fingerprint `1713fd55b492`); create, read all, edit all on both for CustomAppAPIRole. The dry run after reads everything already correct.
- **When:** 12-22-26 14:56 to 14:59. **Doug's go:** "Yes make the changes now."
- **Saved copies and undo:** `~/.config/cbm-cleveland/undo-group3/` (`chapter-news-dry-run.txt`, `chapter-news-apply.txt`, `roles-before-2026-12-22.json`); by hand in Entity Manager, and the role from the saved copy.
- **What could silently undo it:** a restore from before 14:56; a role import from an older copy.
- **Next:** the switch, its own question to Doug; `CHAPTER_NEWS`, `NEWS_DIGEST` and `HOME_V2` are off there.
- **Safe to leave as it is: yes.**

**Cleveland's production: the new interface switched on, 12-22-26** (by the session "Cleveland feature flags"; its report)
- **System:** Cleveland's production application, System Settings overrides `ui_look`, `ui_popups`, `ui_header`, `ui_grids`, `ui_pilot`, `ui_sessions`, `ui_courses`, `ui_help`, `home_v2`, `member_settings`.
- **What changed:** each from Off (default) to On (override), 15:27 to 15:30, as Admin; overrides 38 to 48. The main pages open; no error or warning in the log.
- **Doug's go:** "Signed in as Admin. Switch on all ten now", in that session.
- **Undo:** Off or *Reset to deployment value*, `home_v2` first, `ui_header` after it.
- **What could silently undo it:** a reset of a setting.
- **Next:** the home page seen as an ordinary member; two old Analytics pages flagged for the home page (`OPEN-ITEMS.md` 123); Help's assistant has no key there.
- **Safe to leave as it is: yes.**

**89 · Cleveland's production: Chapter News switched on, 12-22-26 about 16:05** (by the session "Cleveland feature flags"; its report)
- **What changed:** System Settings override `chapter_news`, Off (default) to On, as Admin; overrides 48 to 49. `news_digest` stays Off. Publishers: Marketing Admin Team (default).
- **Doug's go:** "lets turn on chapter announcements". **Undo:** Off or *Reset to deployment value*.
- **What could silently undo it:** a reset of the setting. **Next:** the home page seen as an ordinary member.
- **Safe to leave as it is: yes.**

**Cleveland's production: nine more settings on, 12-22-26 16:10 to 16:12** (by the session "Cleveland feature flags"; its report)
- **What changed:** System Settings overrides to On, as Admin: `home_overdue_sessions`, `record_history_tab`, `activity_page`, `report_detail`, `contact_all_addresses`, `login_repair_guards`, `analytics_upgrade`, `settings_areas` (each Off by default before) and `portal_calendar` (an override of Off since 10-22-26). Overrides 49 to 57.
- **Doug's go:** "c", to that session's option "Switch on the rest"; it lifts his hold of 12-13-26 on `analytics_upgrade`.
- **Undo:** each to Off (`portal_calendar` was Off by override) or *Reset to deployment value*.
- **What could silently undo it:** a reset of a setting.
- **Next:** all of it seen as an ordinary member. Held for Doug: `training_courses`, `training_center` (no training system address or sign-ins there). `analytics_agent` off (no key).
- **Safe to leave as it is: yes.**

**Cleveland's production: two training values, 12-22-26 16:15** (by the session "Cleveland feature flags"; its report)
- **What changed:** System Settings overrides `training_hidden_courses` (reminder-test,onboarding-test) and `training_system_url` (https://apps.businessmentorsassociation.org), both empty before, as Admin; overrides 57 to 59.
- **Doug's go:** "a", to setting the courses up properly and then switching on. **Undo:** *Reset to deployment value* on each.
- **What could silently undo it:** a reset of a setting. **Next:** Doug types the training sign-ins (six roles; System Management has no sign-in); then `training_courses` and `training_center`.
- **Safe to leave as it is: yes.** The courses are off.

**Cleveland's production: the Training center on, 12-22-26 about 16:30** (by the session "Cleveland feature flags"; its report)
- **What changed:** System Settings overrides `training_courses`, `training_center`, `events_other_platform`, each Off (default) to On, as Admin; overrides 59 to 62. The Training center lists 10 courses; three show Due (Client Administration, Mentor Administration, Writing email templates). No reminder goes out by email (read in the code by that session).
- **Doug's go:** "can you turn on all key functions - trainin center is missing". **Undo:** Off or *Reset to deployment value*, `training_center` first.
- **What could silently undo it:** a reset of a setting. **Next:** the training sign-ins, typed by Doug.
- **Safe to leave as it is: yes.**

**Cleveland's production: settings changed outside any session, 12-22-26** (read 18:13 by the session "Cleveland feature flags"; 12-22-26 18:13)
- **What changed:** under the administrator sign-in, 18:07 to 18:11: `anthropic_api_key` set, and `enrichment_ai`, `comms_ai_summary`, `courses_from_central`, `training_help`, `central_courses` On, `analytics_agent_model` "opus" (not a full model id). By another member, 16:50: `mailing_client_id` and `mailing_client_secret`. Overrides 62 to 71.
- **Doug's go:** not established; that session is asking him.
- **Corrected 12-22-26 about 21:41 by that session, on Doug's "yes.":** `comms_ai_summary`, `central_courses` and `courses_from_central` Off (kept as overrides), `analytics_agent_model` emptied; overrides 71 to 70. About 830 conversations were summarised before it stopped; 4,387 of 5,221 wait. No failed summary seen in the last 9,000 worker log lines; earlier lines not read.
- **Read 12-22-26 18:14 by that session:** the Training center there still lists its 10 courses; 5,199 conversations wait for a summary, one pass of 20 seen; its estimate for the whole backlog is $50 to $190. Doug has been asked for the corrections and has not answered.
- **Undo:** *Reset to deployment value* on each.
- **Next:** `courses_from_central` and `central_courses` should go back to Off (the production central system holds no courses); summaries are working through 5,204 old conversations at a cost, with fault 163; whether Constant Contact is meant to be connected at Cleveland, where the contacts are real.
- **Safe to leave as it is: yes** since 21:41. Open: whether Doug knew of the Constant Contact entry (`mailing_sync` is off); `anthropic_api_key`, `enrichment_ai` and `training_help` stay as set.

**Cleveland's production: three AI features on, 12-22-26 about 21:58** (by the session "Cleveland feature flags"; its report)
- **What changed:** System Settings overrides, as Admin: `mentor_match` and `analytics_agent` Off to On, `evaluation_analysis_seconds` 0 to 300; overrides 70 to 73. `evaluation_analyze_unassigned` and `comms_ai_summary` stay off.
- **Doug's go:** "yes, switch on the AI features". **Undo:** Off, Off, and 0.
- **What could silently undo it:** a reset of a setting. **Next:** the first evaluation report written there (that path is unproved); mentor match run once.
- **Safe to leave as it is: yes.** Each spends on the chapter's Anthropic key when used.

**164 · The Association's CRM: cadence choices, 12-23-26 00:10**
- **What changed:** `crm-plans/reminder-cadence.json` applied by `scripts/apply_plan.sh bma` (fingerprint `7d90965d21f3`), read back: choices added to `CEngagement.meetingCadence` and `CPartnerProfile.partnerContactCadence`; new enum `CSponsorProfile.funderContactCadence`. No record changed.
- **Doug's go:** "yes" (164.2), for the Association now and Cleveland once its trial run shows exactly the same.
- **Undo:** by hand in Entity Manager: remove the new choices and the new field.
- **What could silently undo it:** a restore of the CRM's files from before 12-23-26; the nightly reset keeps fields and choices.
- **Safe to leave as it is: yes.**

**164 · Cleveland's production CRM: the same cadence choices, 12-23-26 00:18**
- **What changed:** the same plan, from the web console, after a trial run that printed the same fingerprint `7d90965d21f3`; applied and verified. No record changed. **Doug's go:** "yes" (164.2).
- **Saved copies:** `~/.config/cbm-cleveland/undo-164/` (`cadence-dry-run.txt` lists the choices before; `cadence-apply.txt`). **Undo:** by hand in Entity Manager.
- **What could silently undo it:** a restore of the CRM from before 12-23-26 00:18. **Safe to leave as it is: yes.**

**164 · Cleveland's production CRM: last contact dates corrected, 12-23-26 00:24 to 00:25**
- **What changed:** *Bring last contact dates up to date*, run in the web console through the application's own job, so it stands under System Settings, Operations, Recent runs: 94 records moved forward (67 clients, 25 partners, 2 funders), 0 left, 0 not written, each read back.
- **Doug's go:** "yes" (164.3), to correcting the last contact date on these 94 records.
- **Saved copies and undo:** every old and new value in `~/.config/cbm-cleveland/undo-164/contact-dates-apply.txt` (and `contact-dates-dry-run.txt`); putting them back is a script, not written.
- **What could silently undo it:** a restore of the CRM from before 00:24.
- **Next:** `CONTACT_DATE_RULES` on there, so the dates stay right. **Safe to leave as it is: yes.**

**164 · Cleveland's production: the new reminders switched on, 12-23-26 by 01:09** (by the session "Cleveland feature flags"; its report)
- **What changed:** System Settings overrides `contact_date_rules`, then `home_reminder_rules`, false (default) to true, as Admin, on 0.514.0; overrides 73 to 75. The same two are on at the Association since 00:24.
- **Doug's go:** "This must deploy tonight or else." (12-22-26 23:59), and "yes" in that session to these two settings.
- **Undo:** Off, `home_reminder_rules` first.
- **What could silently undo it:** a reset of a setting. **Next:** a mentor's own home page seen there; an email from Gmail seen to move a date.
- **Safe to leave as it is: yes.**

**169 · The Association reports to production, 12-24-26 01:10** (by the coordinator, in Doug's Chrome, signed in as Admin; the chapter and its code by Doug, 01:01 to 01:08)
- **What changed:** Business Mentors Association (BMA) is a chapter of the production central system, enrolled 01:11 and listed Active. System Settings, `central_modes` On; overrides 153 before the used code cleared itself. The first connection reads as before (heard from 01:11).
- **Seen after it:** two entries under System Admin; *Sent to* on My reports, five old reports marked Testing; the release notes still in Help, newest week Dec 14 to 20.
- **Doug's go:** "a" (169.6), after "runbook is done" (169.5). **Undo:** `central_modes` Off (the enrollment stays); at production, *Mark as left*.
- **Check reports (12-24-26 01:17):** 7CB9E2EA at Production, 15EB4306 at Testing, each only in its own list. **Next:** Doug's look and his word to close them (169.8; on the test copy Admin holds Administrator and Committee, not Support team, which closing needs); then the Support team role at production for the sign-ins he names. **Safe to leave as it is: yes.**

**169 · The Association: production central's address entered, 12-24-26 01:00** (by the coordinator, in Doug's Chrome, signed in as Admin)
- **What changed:** System Settings, `central_production_url` = `https://central.businessmentorsassociation.org`; overrides 150 to 151. Nothing is sent while `central_modes` is Off. Read before: `central_services` and `central_reporting` On, `central_services_url` the Association's own address, `courses_from_central` Off.
- **Doug's go:** "yes" (169.4). **Undo:** Reset to deployment value on that row.
- **Next:** Doug's runbook (the chapter and its code), then the switch within 72 hours of the code. Feature readiness was not read yet; read it before the switch. **Safe to leave as it is: yes.**

**158 · The Association's DigitalOcean account: file storage and a test bucket, 12-23-26 15:51** (by the coordinator, in Doug's Chrome)
- **What changed:** the Spaces subscription started at $5.00 a month; the bucket `bma-resources-test` in nyc3, Standard Storage, no CDN, listing restricted, in first-project; one CORS rule: `https://apps.businessmentorsassociation.org`, PUT, headers `content-type` and `x-amz-acl`, max age 5. No key exists.
- **Doug's go:** "a" (158.2). **Undo:** the bucket's Settings, Delete; the charge ends with the last bucket.
- **Next:** the settings, the key and the trial. **Safe to leave as it is: yes** (it costs $5 a month).

**164 · Cleveland's production: Partner contact and Funder contact reminders on, 12-23-26, recorded 12-23-26 01:37** (by the coordinator, in Doug's Chrome signed in as Admin)
- **What changed:** System Settings, Reminders tab: the two types from Off to On. Read back after a reload; the read-only count shows 0 Active partners, 0 Active funders and 0 reminders, so nobody sees a new row yet.
- **Doug's go:** "a" (164.5). **Undo:** the same tab, Change, Off.
- **What could silently undo it:** a reset of the reminder rules. **Next:** managers mark their partners and funders Active.
- **Safe to leave as it is: yes.**

**164 · The Active status for partners, 12-23-26 01:34 and 01:35**
- **What changed:** one choice, Active, added to `CPartnerProfile.partnershipStatus` on the Association's CRM and on Cleveland's production CRM (`crm-plans/active-status.json`, fingerprint `0793a1f9921d` on both); applied, verified, and a dry run after it reads nothing to do. `CSponsorProfile.funderStatus` already offered Active. No record changed.
- **Doug's go:** "Lets add an active status to partners and funders." (164.4). **Saved copies:** `~/.config/cbm-cleveland/undo-164/active-status-*.txt`. **Undo:** remove the choice by hand in Entity Manager while no record holds it.
- **What could silently undo it:** a restore of either CRM from before it. **Next:** managers mark their partners and funders Active; the two reminder types on. Boston and Lakeside with the chapter release.
- **Safe to leave as it is: yes.**

**145 · The Association: courses read from the release again**
- **System:** the Association's application, System Settings override `courses_from_central` (*Training courses — from the central system*).
- **What changed:** On to Off by Tester Admin, 12-22-26 12:33 (17:33 UTC), under the standing approval (rule 7). While it was On (since 12-20-26) the Mentor Administration course did not show; after it, 5 courses show for Mentor Admin and Joe Mentor's ticks are unchanged. *Central services — courses* stays On.
- **Undo:** set it back to On; not before the central store holds the current course texts (`QUEUE.md`, 145).
- **What could silently undo it:** nothing known; the nightly reset keeps the settings.
- **Safe to leave as it is: yes.**

The handover holds state only; every rule is in `coordination/coordinator.md`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 10.3 | 12-22-26 13:39 | Claude (Claude Code, coordinator) | State and In flight rewritten after 0.511.1 and topics 152 to 158. |
| 10.2 | 12-22-26 12:28 | Claude (Claude Code, coordinator) | After releases 0.510.1 and 0.511.0. |
| 10.1 | 12-22-26 10:24 | Claude (Claude Code, coordinator) | After release 0.510.0: the State section and what is in flight. |
| 10.0 | 12-22-26 05:20 | Claude (Claude Code, coordinator) | Rewritten for a fresh coordinator after releases 0.506.0 to 0.509.2, Doug's walk-through of 12-20-26 (13 topics closed), topics 146 and 149, and the second clean night. Topic-by-topic lines below the open list are older; QUEUE.md is current. |
| 9.2 | 12-20-26 02:05 | Claude (Claude Code, coordinator) | State rewritten after release 0.506.0: open questions, branches, the sitting of 12-20-26, 130's trial run. Topic-by-topic lines below the state are as of 12-19-26 except 130 and 141 (in QUEUE.md). |
| 9.1 | 12-19-26 11:20 | Claude (Claude Code, coordinator) | Live changes, 141: the route (141.6) added, with copies and undo. |
| 9.0 | 12-19-26 10:17 | Claude (Claude Code, helper 000-handover) | Rewritten for a fresh coordinator after releases 0.503.9 and 0.504.0 and the sitting of 12-19-26: Your list at revision 7.30 or later with its open IDs; Live changes gain 115 and 140 on Cleveland's production and the release-name setting removed; 142's first nightly reset passed; 141's cause found and the cloud firewall id recorded; topic-by-topic lines and the next sitting's owed checks. |
| 8.0 | 12-18-26 23:14 | Claude (Claude Code, helper for the coordinator) | Rewritten after releases 0.503.4 to 0.503.7 and rulings PI6 to PI9: Your list at revision 7.7; waiting branches and Doug's items listed; Live changes gain 142 tasks 6a and 6b and 115's grant; 141 updated (all six settings, password saved); 142 proof passed. |
| 7.0 | 12-18-26 01:18 | Claude (Claude Code, helper for the coordinator) | Rewritten for a fresh coordinator after the planned restart: release 0.503.3 live; unpushed commits and the five waiting branches listed; the 09:00 tester sitting; everything waiting on Doug. Live changes kept, both safe to leave; 141's entry gains Doug's own checks of 12-18-26. |
| 6.2 | 12-18-26 01:12 | Claude (Claude Code, helper 000-process-fixes) | New section "Live changes" (fix A, approved by Doug 12-18-26): entries for 142's clean night and 141's connection changes, both safe to leave; the State line no longer says no live change is unfinished. Doug, 12-18-26: "Every time I look at this process I find a problem." |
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
