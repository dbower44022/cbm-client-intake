# The Association's system: test records removed, a new baseline, the nightly reset armed — plan

Last Updated: 12-16-26 02:29 · Revision 0.2 — change log at the end.

Topic 142-association-baseline. Design branch `design/142-association-baseline`, worktree `~/work/142-association-baseline-design`. This plan is unfinished.

## Where we stopped

- **Question last asked:** none open. Two read-only helpers were started 12-16-26 02:29 under ruling AB1 to make the census; their reports are not yet in.
- **Decided:** AB1.
- **Open:** the census; whether the nightly reset also clears the applications' own database (Doug's named question); which test records are kept; the order of the three jobs; the reset's hour; how a night is paused; how new CRM record types reach the baseline.
- **Next question:** after the census is written into section 3, the first group of records to rule on, starting with the sign-ins.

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

## 3. Census

Not yet made. Awaits Doug's leave for a read-only helper.

## 4. Options considered

None yet.

## 5. Rulings

Prefix: AB.

**AB1. A read-only helper may read the Association's CRM, its server and the applications' own database for the census.** Doug, 12-16-26 02:29: "a" (option A of three: the CRM, its server and the applications' own database; the CRM and its server only; nothing). Nothing is changed by the read, and no credential is printed.

## 6. The chosen design

Not yet.

## 7. Deliberately left out

Not yet.

## 8. Tasks for the coordinator

Not yet.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 02:15 | Claude (Claude Code) | First version: the problem, eleven facts read from the repository, and where we stopped. |
| 0.2 | 12-16-26 02:29 | Claude (Claude Code) | Ruling AB1: the read-only census may read the CRM, its server and the applications' own database. |
