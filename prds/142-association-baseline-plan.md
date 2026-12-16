# The Association's system: test records removed, a new baseline, the nightly reset armed — plan

Last Updated: 12-16-26 16:25 · Revision 0.12 — change log at the end.

Topic 142-association-baseline. Design branch `design/142-association-baseline`, worktree `~/work/142-association-baseline-design`. This plan is unfinished.

## Where we stopped

- **Question last asked (12-16-26 16:25):** the root password of the CRM's database on the Association's CRM server was printed into a helper's transcript on Doug's desktop computer: (A) leave it; (B) replace it, as a task of this plan. Recommended: A.
- **Decided:** AB1, AB2, AB3, AB4, AB5, AB6, AB7. Drafted for Doug to correct: D1 to D4 in section 6.
- **Open:** the password question; then sections 6 to 8 are written in full.
- **Next question:** none planned. After the answer, the chosen design, what is left out and the tasks for the coordinator are written, and the plan is finished.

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

None yet.

## 5. Rulings

Prefix: AB.

**AB1. A read-only helper may read the Association's CRM, its server and the applications' own database for the census.** Doug, 12-16-26 02:29: "a" (option A of three: the CRM, its server and the applications' own database; the CRM and its server only; nothing). Nothing is changed by the read, and no credential is printed.

**AB2. The test records are removed by restoring the CRM to the 12-08-26 baseline, then remaking by script what is wanted, then capturing.** Doug, 12-16-26 13:29: "a" (option A of two: restore first, then remake; or delete and put back record by record). Accepted costs: the contact details are made again by the conversion script, so each entry's start is the new run and the two entries from the Bev Ahmadi check are gone; every sign-in made since the capture is removed, so the third, unidentified one is named before the restore; the email template "XX Practice" survives a restore and needs its own deletion.

**AB3. The nightly reset restores the CRM and then empties the applications' record tables, as on crm-test.** Doug, 12-16-26 16:20: "a" (option A of two: both halves every night; or the CRM only, with the applications' record tables emptied once). Accepted costs: a code change and a release before the reset can be armed; a live check lasting more than one day must pause the reset for its nights.

**AB4. A night's reset is paused by one hold, set in System Settings with an end date, obeyed by both halves.** Doug, 12-16-26 16:21: "a" (option A of two: one hold in System Settings; or two separate pauses as on crm-test). The worker reads the setting and skips its half. The reset script on the CRM server asks the application before it restores, and skips when a hold is set or when the application cannot be reached. Both skips are logged. The hold ends on its date. Accepted costs: new code in the application and in the server's script, which is installed on the CRM server again; on a night the application is down the CRM is not restored; the application's public health address says whether a hold is set.

**AB5. The CRM is restored at 09:00 UTC and the applications' record tables are emptied at 10:00 UTC.** Doug, 12-16-26 16:22: "b" (option B of two: crm-test's hours, 04:00 UTC and 1:00 AM Eastern; or later and both in UTC). That is 4:00 and 5:00 AM Eastern in winter, 5:00 and 6:00 AM in summer. Accepted costs: the login integrity check's quiet hours follow the reset's settings in place of fixed hours; in summer the gap between the halves runs from 5:00 to 6:00 AM Eastern.

**AB6. The new baseline holds everything the training scripts make.** Doug, 12-16-26 16:23: "a" (option A of two: everything the scripts make, the missing pieces of census group 5 loaded before the capture; or only what the 12-08-26 baseline held plus the contact details). Accepted costs: a longer capture night; the trainer's guide is checked against the new baseline, revised, and reviewed by Doug before it is final (ruling TG2 of topic 138).

**AB7. Every night, after the restore, the reset moves every date in the restored records forward by the whole weeks passed since the capture.** Doug, 12-16-26 16:25: "a" (option A of three: the nightly shift; a new baseline every month; nothing now). Dates of birth and similar fixed dates are on a list the shift leaves alone. Accepted costs: the largest build, tested on a copy before it runs on the Association's CRM server; the trainer's guide may not name a calendar date; a record whose name holds a date keeps the old date in its name; a date field added to the CRM later is shifted unless it is added to the list.

## 6. The chosen design

Unfinished. Three choices that follow from AB3, made by the session and shown to Doug as drafts on 12-16-26; he corrects any that is wrong.

- **D1. The new baseline holds no intake receipt.** Before the capture the applications' record tables are emptied by the reset's own function, dry run first, and every receipt in the CRM is deleted and erased. Follows from fact 23 and AB3.
- **D2. The integrations set-up wizard's progress and its Ask Claude calls move to the kept list** (`integration_wizard`, `integration_agent_call`). The Association is a real chapter with real integrations; the calls cost real money, as the kept enrichment runs do. This also changes crm-test, which is to be shut down.
- **D4. A new baseline is captured only when the training data changes, never after every CRM change.** A record type or field newer than the baseline loses its rows or values each night, which is right for test records. A CRM change whose task adds training data extends the training scripts and names a capture as one of its own steps, with Doug's go; the trainer's guide is revised with it (ruling TG2 of topic 138). Nothing captures on a schedule.
- **D3. The login integrity check's quiet hours between the two halves apply at the Association too** (fact 21), by the same widened test as the reset's guard.

## 7. Deliberately left out

Not yet.

## 8. Tasks for the coordinator

Not yet.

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
