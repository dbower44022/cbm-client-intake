# The Association's system: test records removed, a new baseline, the nightly reset armed — plan

Last Updated: 12-16-26 16:27 · Revision 1.0 — change log at the end.

Topic 142-association-baseline. Design branch `design/142-association-baseline`, worktree `~/work/142-association-baseline-design`.

## 1. The problem, in Doug's words

Doug, 12-16-26 02:10: "remove the test records from the Association's system, capture a new baseline, and arm its nightly reset, including whether the reset clears the applications' own database."

A baseline is the saved state a reset returns the system to. The last clause is a question to decide here, not an instruction.

## 2. Facts

Each fact says how it was established. "Read" means read in the repository at commit `fcfec2be` on 12-16-26. Nothing below was read from the live system.

1. **The CRM half of the reset already accepts the Association's CRM.** Read: `scripts/sandbox/reset_crm_sandbox.py`, `ALLOWED_SITE_HOSTS` holds `crm.businessmentorsassociation.org`. `SANDBOX-RESET.md` § *A second training system* says the script is installed on the Association's CRM server and that no scheduled job runs it. The installed copy and the absence of a scheduled job are stated by that document, not checked.
2. **The application half refuses every CRM but crm-test, in code.** Read: `core/sandbox_reset.py`, `guard` requires `crm-test` in the CRM's address; `campaigns/sandbox_demo.py` refuses by the same check. Arming the application half at the Association therefore needs a code change and a release, not a setting.
3. **The application half already keeps most of what the kickoff prompt feared losing.** Read: `core/sandbox_reset.py`, `KEEP_TABLES` keeps the System Settings overrides, each member's preferences, course progress, the mail sync's cursors, the central report queue's link and reports, server readings, analytics definitions. `RESET_TABLES` empties the Submission Admin queue, discussion comments, the Drive document index, conversation read state and thread anchors, campaign links and audiences, import templates, survey links and answers, feedback sends, Ambassador reports, set-password links, login integrity faults, integration test runs. A test fails when a migration adds a table that is in neither list.
4. **The arming setting is an environment variable on the worker, kept off the System Settings page on purpose.** Read: `SANDBOX-RESET.md` step 7; `core/settings_registry.py` line 158.
5. **The Association's baseline was last captured 12-06-26 15:51 UTC.** Read: `SANDBOX-RESET.md` revision 1.7 and `OPEN-ITEMS.md` item 87. Not checked on the server.
6. **A restore removes every sign-in made after the capture.** Read: `SANDBOX-RESET.md`; it happened on 12-06-26 to `crm.config` and `traininghelp`.
7. **A CRM table newer than the baseline is emptied by every restore; the fields and record types themselves survive.** Read: `SANDBOX-RESET.md` (*Re-baseline*; the schema lives in files and is rebuilt). The Contact Detail record type (12-15-26) and the seven session fields (12-16-26) are newer than the 12-06-26 baseline. Inferred from the dates, not checked: a restore today would empty Contact Detail's 149 entries and blank the seven session fields' values.
8. **The reset's dry run names the tables newer than the baseline and changes nothing.** Read: `reset_crm_sandbox.py`, `cmd_reset` without `--apply`.
9. **A night is paused, for the CRM half only, by a file on the CRM server.** Read: `SANDBOX-RESET.md` (*Day-to-day*). The application half does not read it.
10. **crm-test's CRM half runs at 04:00 UTC and its application half at 01:00 Eastern.** Read: `SANDBOX-RESET.md` steps 6 and 7; `core/config.py` (`sandbox_reset_hour`, `sandbox_reset_tz`).
11. **The trainer's guide is tied to the baseline** (ruling TG2 of topic 138): the guide and the baseline change together. Read: `prds/138-trainers-guide-plan.md`.

**Read from the live system on 12-16-26 by a read-only helper (ruling AB1).** The full report is `prds/142-association-baseline/server-and-database-read-12-16-26.md`. "Read live" means read on the server or in the deployed container that night.

12. **The current baseline was captured 12-08-26 02:46:17 UTC, not 12-06-26.** Read live (the script's `status`). Fact 5 and `SANDBOX-RESET.md` revision 1.7 are out of date. No restore has run since.
13. **A restore today empties the Contact Detail table (149 rows), which is not in the baseline.** Read live (the reset's dry run names `c_contact_detail` and the empty `c_assignment_decline`). This confirms fact 7's inference for the table.
14. **Fourteen columns are newer than the baseline: seven on the session record, three on the ambassador activity record, one on the client profile, one on the mentor profile.** Read live. All hold no value today. Read from the code and not tested: a restore drops and re-makes the table, so values in a newer column are lost, and the rebuild adds the column back empty.
15. **A restore removes what was made after the capture:** 3 sign-ins, 5 contacts, 2 companies, 1 mentor profile, 2 engagements, 2 client profiles, 2 leads, 1 event, 2 event registrations, 13 intake receipts, 139 action log rows. Read live (counts by creation time).
16. **Sign-ins, role and team memberships and attachments are restored; roles, teams and email templates are kept.** Read from the script's lists and the dry run. An API key changed after the capture reverts. Files uploaded after the capture stay on disk with no record.
17. **No scheduled job runs the reset, no hold file exists, and the installed script is identical to the repository's.** Read live. The server's clock is UTC, so a scheduled hour there is a UTC hour.
18. **29 soft-deleted rows remain in the CRM's database.** Read live (`deleted`). A baseline captured without erasing them carries them.
19. **The applications' own database: a reset would clear 620 rows in 35 tables and keep 11,050 rows in 38 tables.** Read live (counts only, in a read-only transaction; version 0.495.0). The largest cleared: integration test runs 187, the analytics cache 151, submissions 53, survey answers 22 and links 19, Ambassador reports 15. Kept: course progress 171, settings overrides 129, member preferences 38, mail sync cursors 28, reports 10, server readings 10,016.
20. **The one cleared table that looks like a person's real work is the integrations set-up wizard's progress (11 rows, 3 Ask Claude calls).** Inferred from volume and dates; contents not read.
21. **Two more places treat only crm-test as the sandbox:** the reset's guard (fact 2), and the login integrity check's quiet hours between the two halves (`integrity/run.py`, `integrity/web_loop.py`). The demo links job already accepts the Association. Read from the code.
22. **Kept tables hold CRM user ids** (course progress, preferences, reports). Inferred, not tested: a sign-in removed by a restore and remade gets a new id, and its course progress and preferences are orphaned. A sign-in present at the capture keeps its id.
23. **Every hour the applications make again any intake receipt the CRM lacks, from their own submission rows.** Read: `core/receipts.py`, `run_receipt_sweep` and `sync_row` ("create if missing"), every `receipt_reconcile_seconds` (3600). So the census's group 4 inference holds: a receipt removed from the CRM, by a restore or a deletion, returns within the hour while its submission row remains. After the restore of ruling AB2 the 13 receipts made since the capture, the "Lori Test 2" answers among them, would return unless the submission rows go too.
24. **The three sign-ins made since the capture are all test sign-ins; a restore removes no set-up account.** Read live 12-16-26 18:30 UTC (SELECT statements on the CRM server's database). They are `pwprobe.claude` (made and deleted 12-08-26 02:49 UTC, a deleted row), `pwtest.stop2` (never signed in, nothing points at it) and Mia Membertest's (in the Mentor Team, tied to her mentor profile and contact, both also made since the capture). The CRM holds 24 sign-in rows: 3 administrators, 2 API users (`customapps`, `traininghelp`), the system user, and 18 people of whom one is the deleted row. All administrators and both API users predate the capture and are unchanged since it. Five sign-ins that predate the capture were changed after it and a restore reverts them: Mark Marketing, Doug's own, Joe Mentor, Partner Manager, Matt Mentor. What changed on each was not read.
25. **The training data's dates are set relative to the day the scripts run, and a restore returns them to the capture's dates.** Read: `scripts/sandbox/seed_training_data.py` (an upcoming session 9 days ahead, sessions at 30-day steps back, two clients assigned 9 and 24 days ago), `enrich_training_data.py` (upcoming events, threads, contributions), `seed_outreach_data.py` (future touch dates), `deepen_showcase_records.py` (last contacted 11 and 20 days ago), `home_needs_examples.py` (both examples three days ago). Only the two recent assignments have a stage that re-dates them on a later run; the rest are made once, by name. So nine days after a capture the upcoming session is in the past, and the census of 12-16-26 found one session reading Scheduled in the past.
26. **The applications' encryption key locks only rows of the applications' own database, in tables the reset keeps and never restores** (the settings overrides, the mailing connection, the central link, `app_config`). Read: every user of `core/crypto.py`. Inferred from that: at the Association, replacing the key stays safe once the reset is armed, because the reset restores nothing locked with it. crm-test's rule against replacing its key is not carried over.

## 3. Census

Read 12-16-26 07:27 to 07:37 UTC by a read-only helper under the applications' own CRM key (ruling AB1), GET requests only. The full report, with record identifiers, is kept outside the repository at `~/work/142-census-private/crm-census.md` because it names real people's addresses; this repository is public. **Limits of the read:** the administrator sign-in was not used, so attachments, documents, roles, the API users and soft-deleted rows were not read. The helper measured "after the baseline" from 12-06-26 15:51 UTC; the baseline is in fact from 12-08-26 02:46 UTC (fact 12), and every record in groups 1 and 2 below is dated 12-09-26 or later.

**Group 1. Test records made after the baseline, still present.** A restore removes all of them.

1. The client intake "Lori Test 2" (12-11-26): company, contact, client profile, engagement, lead, two receipts, five contact details. It holds a real person's address, phone number and postal code.
2. The client intake "Pat HagarBaker DB" with the company "Maple Street Bakery XX" (12-13-26): company, contact, client profile, engagement, lead, receipt, five contact details.
3. The event "DB cancellation test 12-10" (cancelled), two registrations, the contacts "Doug Bower" (Doug's own address) and "Test Trainee", two contact details.
4. "Mia Membertest" (12-14-26): mentor profile typed Member, contact, sign-in, two contact details. The containment check fails on it.
5. The sign-in `pwtest.stop2` "Password Test" (12-09-26).
6. The email template "XX Practice" (12-09-26). Email templates are a kept table (fact 16): a restore does not remove it.
7. The Chapter News draft "CONTACT 1.0 RC!" (12-14-26).

**Group 2. Made after the baseline, but set-up work to keep (inferred; Doug to confirm).**

- The email template "EventCancelled" and the teams "Partner Manager Team" and "Sponsor Manager Team" (12-09-26). All three are in kept tables; a restore leaves them, but removes the teams' memberships.
- The 149 contact details: 147 made by the conversion script of topic 136 on 12-15-26, 2 by a live check on Bev Ahmadi. 14 of the 147 belong to the test contacts of group 1. A restore empties them all; `scripts/convert_contact_details.py` makes them again (read: the script has a dry run and reports nothing to create when run twice).

**Group 3. Baseline records altered by a test.** A restore puts every one back.

- Contact Bev Ahmadi: primary address changed, a second address added, contact type saved as Partner.
- Contact Trish Callahan: a salutation saved. Contact Nora Ashworth and company Brightline Bakehouse: changed, cause not found.
- Partner Sable Point Economic Council: a start date saved and cleared. Partner Cuyahoga Small Business Alliance: an additional manager added and removed twice.
- Engagement Nightjar Studios and three sessions of 11-21-26 (Nightjar Studios, Brightline Bakehouse, Ashgrove Cabinetry): changed 12-08-26; one session reads Scheduled in the past.
- Copperkettle Brewing: two feedback surveys made 12-14-26, whose links are in the applications' own database.
- Five events edited 12-07-26 and 12-08-26 (the four QuickBooks events and "Hiring Your First Employee"); whether before or after the capture at 02:46 UTC is not established.
- Sign-ins: Mark Marketing's teams changed 12-09-26; Doug's own sign-in's teams, password and details changed 12-08-26 and 12-13-26. A restore reverts both.
- Changed by the applications' nightly clean-up, not by a person: team and assignment stamps on most companies, contacts and client profiles; manager access on 7 partners and 2 funders. These return by themselves the night after any restore.

**Group 4. Real people's addresses inside the baseline itself.** 40 of the 53 intake receipts predate the baseline and hold form answers from real addresses (five chapter members', and five personal addresses). Inferred, not tested: the receipt sweep rewrites receipts from the applications' own submission rows (53 rows, fact 19), so removing a receipt in the CRM alone does not keep it out.

**Group 5. Training data the scripts would make that this CRM does not hold** (read: each seeder's dry run): 5 event presenters and the presenter tick on 3 events; 3 partner referral credits; 4 Ambassador reports with the contact "Rita Referral"; both home page examples; the "assigned in the last 30 days" pair has aged out and would be re-dated. Not run, because they need the administrator sign-in: the training sign-ins script, the outreach seeder, the domain move, the import template seeder.

**Group 6. Sign-ins.** 20 returned, all active: 3 set-up accounts, Doug's own, the 12 training sign-ins, 2 remade before the 12-06-26 capture (Angela Fournier, Beatrice Nolan), 2 test (group 1). The server's count says 3 sign-ins were made after the capture; the census names 2. The third is `pwprobe.claude`, a deleted row (fact 24).

**Group 7. Already deleted, but still in the database as deleted rows** (29 rows, fact 18): earlier test intakes, registrations, events and practice templates. Erased only by the script's `purge-deleted` before a capture.

## 4. Options considered

Each question was put to Doug with every option's benefit and weakness; the choice and its accepted costs are in section 5.

1. **What a read-only helper may read.** The CRM, its server and the applications' own database (chosen); the CRM and its server only; nothing.
2. **How the test records are removed.** Restore to the 12-08-26 baseline, then remake (chosen); delete and put back record by record, which is only as good as the list and cannot reverse five alterations of unknown cause.
3. **Whether the nightly reset clears the applications' own database.** Both halves every night (chosen); the CRM only, which leaves the applications holding rows for records that are gone and lets the receipt sweep write yesterday's answers back into the restored CRM (fact 23).
4. **How a night is paused.** One hold in System Settings with an end date, obeyed by both halves (chosen); two separate pauses as on crm-test, one of them a redeploy.
5. **The hours.** 09:00 and 10:00 UTC (chosen); crm-test's hours, which land at 11:00 PM Eastern in winter, inside the hours Doug works.
6. **Which training data the baseline holds.** Everything the training scripts make (chosen); only what the 12-08-26 baseline held plus the contact details.
7. **What keeps the dates current.** A nightly shift by whole weeks (chosen); a new baseline every month; nothing.
8. **The printed database password.** Leave it (chosen); replace it by a live change to the CRM server.

## 5. Rulings

Prefix: AB.

**AB1. A read-only helper may read the Association's CRM, its server and the applications' own database for the census.** Doug, 12-16-26 02:29: "a" (option A of three: the CRM, its server and the applications' own database; the CRM and its server only; nothing). Nothing is changed by the read, and no credential is printed.

**AB2. The test records are removed by restoring the CRM to the 12-08-26 baseline, then remaking by script what is wanted, then capturing.** Doug, 12-16-26 13:29: "a" (option A of two: restore first, then remake; or delete and put back record by record). Accepted costs: the contact details are made again by the conversion script, so each entry's start is the new run and the two entries from the Bev Ahmadi check are gone; every sign-in made since the capture is removed, so the third, unidentified one is named before the restore; the email template "XX Practice" survives a restore and needs its own deletion.

**AB3. The nightly reset restores the CRM and then empties the applications' record tables, as on crm-test.** Doug, 12-16-26 16:20: "a" (option A of two: both halves every night; or the CRM only, with the applications' record tables emptied once). Accepted costs: a code change and a release before the reset can be armed; a live check lasting more than one day must pause the reset for its nights.

**AB4. A night's reset is paused by one hold, set in System Settings with an end date, obeyed by both halves.** Doug, 12-16-26 16:21: "a" (option A of two: one hold in System Settings; or two separate pauses as on crm-test). The worker reads the setting and skips its half. The reset script on the CRM server asks the application before it restores, and skips when a hold is set or when the application cannot be reached. Both skips are logged. The hold ends on its date. Accepted costs: new code in the application and in the server's script, which is installed on the CRM server again; on a night the application is down the CRM is not restored; the application's public health address says whether a hold is set.

**AB5. The CRM is restored at 09:00 UTC and the applications' record tables are emptied at 10:00 UTC.** Doug, 12-16-26 16:22: "b" (option B of two: crm-test's hours, 04:00 UTC and 1:00 AM Eastern; or later and both in UTC). That is 4:00 and 5:00 AM Eastern in winter, 5:00 and 6:00 AM in summer. Accepted costs: the login integrity check's quiet hours follow the reset's settings in place of fixed hours; in summer the gap between the halves runs from 5:00 to 6:00 AM Eastern.

**AB6. The new baseline holds everything the training scripts make.** Doug, 12-16-26 16:23: "a" (option A of two: everything the scripts make, the missing pieces of census group 5 loaded before the capture; or only what the 12-08-26 baseline held plus the contact details). Accepted costs: a longer capture night; the trainer's guide is checked against the new baseline, revised, and reviewed by Doug before it is final (ruling TG2 of topic 138).

**AB7. Every night, after the restore, the reset moves every date in the restored records forward by the whole weeks passed since the capture.** Doug, 12-16-26 16:25: "a" (option A of three: the nightly shift; a new baseline every month; nothing now). Dates of birth and similar fixed dates are on a list the shift leaves alone. Accepted costs: the largest build, tested on a copy before it runs on the Association's CRM server; the trainer's guide may not name a calendar date; a record whose name holds a date keeps the old date in its name; a date field added to the CRM later is shifted unless it is added to the list.

**AB8. The root password of the CRM's database is not replaced.** Doug, 12-16-26 16:27: "a" (option A of two: leave it; or replace it as a task of this plan). It was printed into a helper's transcript on Doug's desktop computer on 12-16-26 when a statement failed. Accepted cost: the password stays readable in that one file. From now on no script prints a command line when a statement fails.

**Choices made by the session and shown to Doug on 12-16-26, uncorrected by him:**

- **D1. The new baseline holds no intake receipt.** Before the capture the applications' record tables are emptied by the reset's own function, dry run first, and every receipt in the CRM is deleted and erased. Follows from fact 23 and AB3.
- **D2. The integrations set-up wizard's progress and its Ask Claude calls move to the kept list** (`integration_wizard`, `integration_agent_call`). The Association is a real chapter with real integrations; the calls cost real money, as the kept enrichment runs do. This also changes crm-test, which is to be shut down.
- **D4. A new baseline is captured only when the training data changes, never after every CRM change.** A record type or field newer than the baseline loses its rows or values each night, which is right for test records. A CRM change whose task adds training data extends the training scripts and names a capture as one of its own steps, with Doug's go; the trainer's guide is revised with it (ruling TG2 of topic 138). Nothing captures on a schedule.
- **D3. The login integrity check's quiet hours between the two halves apply at the Association too** (fact 21), by the same widened test as the reset's guard.

## 6. The chosen design

**The three jobs, in order.** First the code that the reset needs is built and released, dark (tasks 1 to 3). Then, on one evening, the test records are removed and the new baseline is captured (task 5). Then the reset is armed (task 6). The trainer's guide and the runbook follow the new baseline (task 7).

**What "the sandbox" means in code.** Today three places test for the text `crm-test` in the CRM's address. They become one function, `core/sandbox_reset.is_sandbox(settings)`, true for a CRM address that holds `crm-test` or whose host is on a fixed list in the code holding `crm.businessmentorsassociation.org`, the same list the server's script already has. No setting and no label can widen it. The reset's guard and the login integrity check's quiet hours both call it (D3).

**The night.** At 09:00 UTC a scheduled job on the Association's CRM server runs the reset script. The script first asks the application whether a hold is set; if one is, or the application does not answer, it logs that and does nothing. Otherwise it restores the record tables and the uploaded files from the baseline, empties the tables newer than the baseline and the runtime tables, moves every date forward by the whole weeks passed since the capture (AB7), and rebuilds. At 10:00 UTC the application's worker reads the same hold; if none is set it empties the applications' record tables and puts back the demo campaign links, lead codes, ready-made lists and import template (`campaigns/sandbox_demo.run_after_reset`, which already accepts the Association). The login integrity check does not run from 09:00 to 11:00 UTC.

**What every reset keeps** (facts 3, 16, 19): in the CRM, the record types and fields, roles, teams, email templates and the integration settings; in the applications' own database, the System Settings overrides, the central report queue's link and reports, each member's preferences, course progress, the mail sync's cursors, server readings, analytics definitions and, from task 1, the integrations set-up wizard's progress and its Ask Claude calls (D2).

**What every reset returns to the baseline:** every record, every sign-in with its password and team memberships, every attachment record. **A sign-in's password changed after the capture returns to the captured password each night.** That includes Doug's own sign-in: he sets the password he wants before the capture (task 5), and a later change needs a new capture.

**The hold** (AB4). One setting, "Hold the nightly reset through", a date, on the Association's System Settings page, changed by CRM administrators only. It is read on every pass, so it needs no restart. The application's public health address reports whether a hold is in force and through which date, and nothing else about it. The hold ends by itself after its date. The file on the CRM server (fact 9) still works as a second way to stop the CRM half alone.

**The date shift** (AB7). The shift is whole weeks, so weekdays never change: on the capture day and for six days after it is zero, then seven days, and so on. It applies to every date and date-and-time column of the restored record tables except a short list the script leaves alone (dates of birth and other dates that are facts, not parts of the scenario). The list is proposed by task 3 from the CRM's own field list and reviewed by Doug before the shift is ever applied. The shift runs only when the scheduled job's line asks for it, so the script on crm-test behaves as before.

**The new baseline** (AB2, AB6, D1) holds: the training data exactly as the training scripts make it, the missing pieces of census group 5 included; the contact details made again by the conversion script; the set-up accounts, the twelve training sign-ins, Angela Fournier's and Beatrice Nolan's, and Doug's own with the password he sets that evening; the team memberships of topic 111's manager teams, remade by script; no intake receipt; no deleted row; none of the test records of census groups 1 and 3. The email template "XX Practice" is deleted by script, because a restore keeps email templates.

**New record types and fields from then on** (D4). A baseline is captured only when the training data changes. The reset's dry run names the tables newer than the baseline, which is the check that nothing with training data in it has been forgotten.

**No script prints a command line when a statement fails.** The server script's database helper prints the database's own message only (the incident of 12-16-26, AB8).

## 7. Deliberately left out

- **crm-test is not changed.** Its installed script, its hours and its scheduled job stay as they are until it is shut down. Task 1's kept-list change (D2) does reach it, through the application.
- **Google's side of a test is not undone.** A file a test filed in Drive stays. Whether a chapter mailbox was made for Mia Membertest (`mia.membertest@mentorsassociation.org`) was not checked; if one exists, only a Google Workspace administrator can remove it.
- **Files uploaded after a capture stay on the CRM server's disk** with no record pointing at them (fact 16). Not cleaned.
- **Rows the reset keeps for a sign-in that is gone** (course progress, preferences of the three test sign-ins) are left as they are (fact 22).
- **No alert when the CRM half fails or is held.** It writes its log on the server, as on crm-test; the worker's half logs a warning. An alert is a later topic if the logs prove not enough.
- **The CRM database's root password is not replaced** (AB8).
- **A separate test Google Workspace** (`SANDBOX-RESET.md`) is unchanged by this plan.
- **Nothing captures a baseline on a schedule** (D4).
- **For the coordinator's attention, outside this plan:** the Association's CRM server runs its database from an image with no fixed version (read live 12-16-26); the root `CLAUDE.md` says the Association's CRM "does not reset nightly" and its restore "runs on demand", which task 6 makes untrue.

## 8. Tasks for the coordinator

Tasks 1, 2 and 3 share files and are built one after another, in that order. Task 4 changes no file of the application and can run beside them. Every instruction Doug carries out by hand is written to his Step-by-Step Instructions standard, on a runbook page, with its link beside the request.

1. **Name:** `reset-guard` (branch `feat/142-association-baseline-reset-guard`).
   - **What it delivers:** an operator can run the application half of the reset at the Association, dry run first; the integrations set-up wizard's progress survives a reset; the login integrity check stays quiet around the reset's own hours.
   - **Touches:** `core/sandbox_reset.py` (`is_sandbox` with the fixed host list; the guard; a dry run that needs the sandbox test but not the arming switch; `integration_wizard` and `integration_agent_call` moved to `KEEP_TABLES`), `integrity/run.py` and `integrity/web_loop.py` (the quiet hours run from the new setting `SANDBOX_CRM_RESET_HOUR_UTC`, default 4, to one hour after the application half, on any sandbox), `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, the System Settings test fixture, `worker.py` (the start-up line), `tests/test_sandbox_reset.py`, the integrity tests.
   - **Depends on:** nothing.
   - **Switch:** `SANDBOX_NIGHTLY_RESET`, which exists, is off by default and stays off the System Settings page. With it off nothing changes at any chapter.
   - **Changes to a chapter's system:** none.
   - **Checks:** tests: the guard accepts crm-test and the Association's CRM host and refuses Cleveland's and Boston's hosts and any `ENV_LABEL`; the dry run without the switch changes nothing; the two wizard tables are kept; the quiet hours follow the settings. Live, at the Association after release: the worker's log still reads "NOT armed"; a dry run of `reset_app_tables` in the web container reports its row counts and changes nothing.
   - **Stop for Doug:** no stop.

2. **Name:** `reset-hold` (branch `feat/142-association-baseline-reset-hold`).
   - **What it delivers:** a CRM administrator pauses the nightly reset from System Settings by setting "Hold the nightly reset through" to a date; both halves skip until that date has passed (AB4).
   - **Touches:** `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, the System Settings test fixture (the setting `SANDBOX_RESET_HOLD_THROUGH`, a date, empty by default, read on every pass), `core/app.py` (the health address reports the hold and its date, on a sandbox only), `worker.py` (skip and log when held), `scripts/sandbox/reset_crm_sandbox.py` (a fixed map from CRM host to the application's health address, holding the Association's only; ask before restoring; held or no answer means log and do nothing; `status` shows the hold; the database helper prints only the database's message on a failure), their tests.
   - **Depends on:** 1.
   - **Switch:** the setting itself, empty by default; with it empty and no map entry for a CRM (crm-test) the script behaves as before.
   - **Changes to a chapter's system:** none in this task; the script is installed on the Association's CRM server in task 5.
   - **Checks:** tests: a hold through today or later skips both halves; a date in the past does not; no answer from the application skips the CRM half; a failed statement prints no command line. Live, at the Association after release: setting the hold shows it at the health address and clearing it removes it.
   - **Stop for Doug:** he sets and clears the hold once on the Association's System Settings page and confirms the wording.

3. **Name:** `date-shift` (branch `feat/142-association-baseline-date-shift`).
   - **What it delivers:** after a restore the training data's dates are as far from today as they were from the capture day, to the week (AB7).
   - **Touches:** `scripts/sandbox/reset_crm_sandbox.py` (the option `--shift-dates` on `reset`; the weeks counted from the manifest's capture time; every date and date-and-time column of the restored record tables except a leave-alone list kept in the script; the dry run prints the weeks and each column it would shift; an option to force a number of weeks, for the proof in task 5), its tests, and `prds/142-association-baseline/date-shift-columns.md` (the proposed leave-alone list, from the CRM's field list read under ruling AB1).
   - **Depends on:** 2.
   - **Switch:** the option on the scheduled job's line; without it the script shifts nothing.
   - **Changes to a chapter's system:** none in this task.
   - **Checks:** tests on the statement the script builds: zero weeks changes nothing; one week adds seven days to a date and to a date-and-time; a listed column is untouched; a run of the whole reset against a throwaway database made from a dump of invented rows, on the helper's own computer, never on a chapter's server.
   - **Stop for Doug:** he reviews the leave-alone list in `prds/142-association-baseline/date-shift-columns.md` before task 5 uses the shift.

4. **Name:** `run-sheet` (no branch of code; a document on a branch `feat/142-association-baseline-run-sheet`).
   - **What it delivers:** the exact, ordered list of commands for the evening of task 5, each with its dry run's real output from the Association, so that nothing on that evening is met for the first time.
   - **Touches:** `prds/142-association-baseline/clean-night-run-sheet.md` only.
   - **Depends on:** nothing. It can run beside tasks 1 to 3.
   - **Switch:** none; it changes nothing.
   - **Changes to a chapter's system:** none. It reads, and it runs dry runs only: every training script without `--apply` under the administrator sign-in (`training_logins.py`, `seed_training_data.py`, `enrich_training_data.py`, `deepen_showcase_records.py`, `seed_outreach_data.py`, `home_needs_examples.py`, `seed_mentor_directory.py`, `move_sandbox_domain.py`, `audit_showcase_records.py`, `check_containment.py`), `convert_contact_details.py` and `migrate_contact_detail_roles.py` without `--apply`. **The administrator sign-in needs Doug's leave in words first**; the census helper was refused it.
   - **Checks:** the run sheet names: the team memberships held today by every sign-in, and which of them the restore removes and which script remakes each (topic 111's manager teams among them); what each training script would add; which script deletes the email template "XX Practice" and every intake receipt (`scripts/sandbox/purge_crm_records.py` if it fits, read first); how the nightly clean-up's stamps are settled before the capture (surprise 4 of the census); any script that cannot do its part, reported to the coordinator as a repair before task 5.
   - **Stop for Doug:** he reads the run sheet and says which evening.

5. **Name:** `clean-night` (the live work; any script it needs is in the run sheet).
   - **What it delivers:** the Association's system holds the training data whole, no test record and no intake receipt, and a new baseline of that state (AB2, AB6, D1).
   - **Touches:** no application code. `SANDBOX-RESET.md` is left to task 7.
   - **Depends on:** 1, 2, 3 released; 4 read by Doug; the leave-alone list reviewed.
   - **Switch:** none. It is undone, up to the capture, by restoring the 12-08-26 baseline again; the old baseline's files are copied aside before the capture so that it can be put back after.
   - **Changes to a chapter's system:** each of these is one step, dry run first, with Doug's go in words, in this order. (a) A read-only copy of everything made since 12-08-26 02:46 UTC is saved outside the repository. (b) The new reset script is installed on the Association's CRM server. (c) The CRM is restored to the 12-08-26 baseline. (d) The email template "XX Practice" is deleted. (e) The team memberships named in the run sheet are remade. (f) The contact details are made again by `convert_contact_details.py`. (g) The training scripts are applied in the run sheet's order, until every dry run reports nothing left and the containment check reports no blocking issue. (h) Doug sets his own sign-in's password, by the application's set-password link, to the one he wants every morning from then on. (i) The applications' record tables are emptied by `reset_app_tables`, and System Settings, Operations, *Sandbox demo campaign links* is applied. (j) Every intake receipt in the CRM is deleted. (k) The nightly clean-up's stamps are settled as the run sheet says. (l) The old baseline's files are copied aside; the deleted rows are erased (`purge-deleted`); the baseline is captured. (m) The proof: one record is changed and one form submitted; the reset's dry run names no table newer than the baseline; the reset is applied once with the shift forced to one week and the dates are read; it is applied again without force; the application half is applied; the changed record, the submission and its receipt are gone and the dates are the capture's.
   - **Checks:** after (l): the census script of 12-16-26 run again shows no record of groups 1 and 3, no receipt, 20 sign-ins less the two test ones, and the training scripts' dry runs report nothing left. After (m): as stated there.
   - **Stop for Doug:** a go before each lettered step; at the end he signs in to the Association's applications as himself and as Joe Mentor and looks at the home page, Client Management and Submission Admin.

6. **Name:** `arm` (the live work of arming).
   - **What it delivers:** the Association's system returns to the baseline every night at 09:00 and 10:00 UTC without anyone acting (AB3, AB5).
   - **Touches:** no application code.
   - **Depends on:** 5.
   - **Switch:** it is switched off again by removing the scheduled job's line on the CRM server and setting `SANDBOX_NIGHTLY_RESET` to false on the worker; for a few nights, by the hold.
   - **Changes to a chapter's system:** each with Doug's go in words. (a) The scheduled job on the Association's CRM server: the reset with `--apply --shift-dates` at 09:00 UTC, after a run of the same line in the scheduled job's bare environment as a dry run. (b) The worker's environment at the Association: `SANDBOX_NIGHTLY_RESET` true, `SANDBOX_RESET_HOUR` 10, `SANDBOX_RESET_TZ` UTC, `SANDBOX_CRM_RESET_HOUR_UTC` 9, by a specification built from the live one. That command redeploys the application and is one Doug must ask for by name.
   - **Checks:** the worker's log reads "training-sandbox reset enabled" with the next run at 10:00 UTC. The next morning: the server's log shows the restore and the weeks shifted; the worker's log shows the rows cleared; a record and a submission made the evening before are gone. One night with the hold set: both logs show the skip, and the evening's record is still there.
   - **Stop for Doug:** he reads the first morning's result before the hold test.

7. **Name:** `baseline-docs` (branch `feat/142-association-baseline-docs`).
   - **What it delivers:** a trainer's guide whose counts match the new baseline and which names no calendar date; a runbook that says how the Association resets, how to hold it, and when a baseline is captured (D4, ruling TG2 of topic 138).
   - **Touches:** `training/association-training-guide.md`, `training/demo-records.md` where a record or count changed, `SANDBOX-RESET.md` (the section *A second training system* rewritten: nightly, the hours, the hold, the date shift, the capture rule of D4, the baseline's true date, a sign-in's password returning each night).
   - **Depends on:** 5 for the counts, 6 for the runbook's statements.
   - **Switch:** none; documents.
   - **Changes to a chapter's system:** none; it reads the Association's CRM under the applications' own key to check each count.
   - **Checks:** every count in the guide read from the system on a morning after a reset; the documentation checks (`scripts/publish_docs.py`) pass.
   - **Stop for Doug:** he reviews the revised trainer's guide before it is called final.

**Where each ruling is carried:** AB1 was the session's own read and is used again by tasks 3 and 4. AB2 by task 5. AB3 by tasks 1 and 6. AB4 by task 2. AB5 by tasks 1 and 6. AB6 by tasks 4 and 5. AB7 by tasks 3, 5 and 6. AB8 by no task; its rule against printing a command line is in task 2. D1 by task 5. D2 and D3 by task 1. D4 by task 7.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 02:15 | Claude (Claude Code) | First version: the problem, eleven facts read from the repository, and where we stopped. |
| 0.2 | 12-16-26 02:29 | Claude (Claude Code) | Ruling AB1: the read-only census may read the CRM, its server and the applications' own database. |
| 0.3 | 12-16-26 02:35 | Claude (Claude Code) | Facts 12 to 22 from the read of the CRM server and the applications' own database; the helper's report filed beside the plan. |
| 0.4 | 12-16-26 02:40 | Claude (Claude Code) | The census, in seven groups, from the read of the CRM; the full report kept outside the repository because it names real people's addresses. |
| 0.5 | 12-16-26 13:29 | Claude (Claude Code) | Ruling AB2: restore first, then remake. |
| 0.6 | 12-16-26 13:30 | Claude (Claude Code) | Fact 23: the hourly receipt sweep makes a missing receipt again from the submission row. |
| 0.7 | 12-16-26 13:32 | Claude (Claude Code) | Fact 24: the three sign-ins made since the capture, and the five changed since it. |
| 0.8 | 12-16-26 16:20 | Claude (Claude Code) | Ruling AB3: both halves every night. Drafts D1 to D3. |
| 0.9 | 12-16-26 16:21 | Claude (Claude Code) | Ruling AB4: one hold in System Settings, obeyed by both halves. |
| 0.10 | 12-16-26 16:22 | Claude (Claude Code) | Ruling AB5: the reset's hours, 09:00 and 10:00 UTC. |
| 0.11 | 12-16-26 16:23 | Claude (Claude Code) | Ruling AB6: the baseline holds everything the training scripts make. |
| 0.12 | 12-16-26 16:25 | Claude (Claude Code) | Ruling AB7: the nightly date shift. Draft D4. Fact 26. |
| 1.0 | 12-16-26 16:27 | Claude (Claude Code) | Ruling AB8. The options, the chosen design, what is left out and the tasks for the coordinator written; "Where we stopped" removed. The plan is finished. |
