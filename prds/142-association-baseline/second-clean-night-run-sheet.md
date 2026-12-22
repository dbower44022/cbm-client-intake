# 142 — the second clean night: run sheet

Last Updated: 12-22-26 05:20 · Revision 0.2 — change log at the end.

Topic 142-association-baseline. Doug's go 142.12, 12-20-26 22:40: "go for fixing the two gaps and saving a new clean copy on a quiet night." Modelled on the first night's run sheet, `prds/142-association-baseline/clean-night-run-sheet.md` (the night of 12-17-26), whose screen steps are in `prds/142-association-baseline/clean-night-hand-steps.md`.

**What this night does.** The Association's training system is restored to its clean copy of 12-18-26, the support administrator account is made again by script, the training scripts are applied with the two fixes, and a new clean copy is saved. The fixes are in `scripts/sandbox/seed_training_data.py` on the branch `fix/142-baseline-gaps`:

1. **A session ahead.** Every client with sessions gets its one Scheduled session moved to nine days after the evening, at 15:00 UTC, and renamed to that date. The nightly date shift keeps it more than a day ahead at every hour (proven in `tests/test_sandbox_seed_scripts.py`). Brightline Bakehouse's Overview then shows the Next session callout, and no client shows on its mentor's home page as a session "still marked Scheduled".
2. **Halstead Print Works is Active**, as Doug chose on 12-09-26. The seeder now writes the status its list names wherever the CRM differs; the dry run names each one.
3. **The support administrator account survives.** It was made 12-20-26 22:41 by `scripts/accounts/make_admins.py` (Doug's go 130.9). The nightly restore puts back the `user` table from the clean copy, so it is gone at the next 09:00 UTC restore unless this night's copy holds it.

Words used here. "The Association" is the Business Mentors Association, whose system is the training system. "The clean copy" is the baseline the nightly reset restores; today's was captured 12-18-26 04:54:35 UTC (`2026-12-18_045435`). "The restore" is what the reset script does at 09:00 UTC every morning. "The administrator sign-in" is `crm.config`, whose password is in `~/.config/cbm-bma/bma.env`. "Ask" means the step waits for Doug's go in words. "Go and report" means the coordinator runs it and reports it afterwards in one line (`coordination/coordinator.md`, *Staying responsive*, rule 7).

**Nothing here was run against the Association.** The helper that wrote this sheet changed no live system, read no credential file and ran no dry run there. Every expected line is read from the scripts' source, from the first night's run sheet, or from the tests; each one that could not be read so is marked "not verified".

## 1. What Doug's go 142.12 covers, and what still needs a go

**Covered by 142.12, go and report:** keeping today's clean copy aside (step b3); the restore (step c4), which is what the reset does every morning; the training scripts' applies (steps f4 and g3 to g11); emptying the applications' record tables and putting back the demo links (steps h3 to h6), which the reset's second half does every morning; deleting the intake receipts (step i4); the stamp heal, if its dry run finds anything (step j2); erasing the deleted rows and saving the new clean copy (steps k3 and k5).

**Covered by 130.9 and 142.12 together, go and report:** making the support administrator account again (step d4). 130.9 approved the account; 142.12 approved a copy that holds it.

**Read only, no go needed:** every dry run, the copies of step (a) and step (l), `status`, the audits, and the next morning's check (section 4).

**Still needs a separate go (ask):**

- A dry run that reads differently from this sheet in a way the sheet says to stop for: a status change other than Halstead Print Works' (step f3), a sign-in other than the support administrator made since the clean copy that someone may want kept (step a3), a script that wants to create records (steps f3, g1, g5).
- Remaking `crm.config` with a new password (`scripts/accounts/make_config_admin.py`), only if the administrator sign-in fails after the restore (step e1). It writes a new password into the credential file.
- The support administrator's own password. The account is made with none; the person sets it through "Forgot your password?", which sends mail to a real person. A password set after the capture returns to none every morning, so if one is wanted it is set between step d5 and step k5. Optional; not in the steps below.
- The undo (section 5): putting the copy of 12-18-26 back overwrites the new clean copy.

**The release.** The branch must be released before the night: the scripts run from `~/Dropbox/Projects/cbm-client-intake`, which must hold the released code. The release changes no page (the seeder, its tests, the trainer's guide and `training/demo-records.md`), so members of Cleveland's production see nothing; that is the coordinator's standing go (PI6). The guide and `demo-records.md` describe the new copy, so they are released with this night, not before it.

## 2. Time

Each section names its time. In all, about **2 hours 15 minutes** of work, written as **3 hours** with stops for reading output. The first night, with more steps, took 1 hour 50 minutes from start to the capture (12-17-26 22:12 to 12-18-26 00:02 Eastern).

**Latest safe start: 06:00 UTC** (01:00 AM Eastern in winter, 02:00 AM in summer), so that the capture is finished with an hour to spare before the restore at 09:00 UTC. A night not finished by 08:30 UTC stops before step (k) and starts again on another night: the 09:00 UTC restore puts back the copy of 12-18-26, which step (k) has not yet replaced, and nothing is lost.

## 3. The night

### Before you start (5 minutes)

1. The branch `fix/142-baseline-gaps` is merged and released, and `~/Dropbox/Projects/cbm-client-intake` on Doug's desktop computer (host name doug-System-Product-Name) holds it. Every script below runs from that folder.
2. **No push to `main` from step (c) to the end of step (k).** A push redeploys the Association's worker, which runs the stamp and team clean-up on start, at a point this sheet does not plan. Any other release waits for the end of the night.
3. Nobody else is using the Association's applications or its CRM: no tester sitting, no demonstration, no live check.
4. The setting "Hold the nightly reset through" is empty on the Association's System Settings page. A hold makes step c4 do nothing. Step b4 reads it.
5. The previous evening's 09:00 and 10:00 UTC halves of the nightly reset ran (the restore's log in step b4 shows the last run).

Every terminal step is on Doug's desktop computer (host name doug-System-Product-Name), in a terminal whose prompt ends in `cbm-client-intake$`. Each lettered section opens with the same two steps, so it can be started cold.

### (a) Save a read-only copy of what was made since 12-18-26 (12 minutes)

Read only. No go needed.

**a1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**a2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder every later command runs in.

**a3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow about ten minutes.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/142-census-private/second-evening-before --since "2026-12-18 04:54:35"
```

Expected: `Business Mentors Association: https://crm.businessmentorsassociation.org`; a line beginning `READ ONLY:`; a line naming the folder; one line per record type with the columns `total`, `made since` and `changed since`; the last line `N record type(s) read; M refused or failed (named above).` In the column `made since`, the line for `User` reads **1**: the support administrator made at 22:41 on 12-20-26 (inferred: the restores of 12-19 and 12-21 remove every other sign-in made since the clean copy; the night of 12-20 was held, so a sign-in made between 12-19-26 16:36 UTC and the start of this night is counted too). If `User` reads more than 1, stop and tell me: a sign-in someone made since the clean copy is removed by step (c), as by every morning's restore, and whether it is wanted is asked. If a line begins `REFUSING`, stop and tell me exactly what you see. What it does: saves a copy of every record the applications' key may read in `~/work/142-census-private/second-evening-before`, outside the repository, because it names real people. It changes nothing.

### (b) Keep today's clean copy aside, and read the server's state (5 minutes)

Step b3 is go and report (142.12). It adds one folder on the server and is undone by deleting it.

**b1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**b2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**b3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cp -a /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-12-18-26 && ls -l /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-12-18-26'
```

Expected: two listings of four files each, `config-reference.sql.gz`, `manifest.json`, `records.sql.gz` and `upload.tar.gz`, the same sizes in both. If the folder `golden-12-18-26` already exists, `cp` copies into it as a subfolder: stop and tell me. If the sizes differ, stop and paste the listing. What it does: keeps the clean copy of 12-18-26 on the Association's CRM server (104.131.180.52), so the whole night can be undone (section 5). **This step changes the server:** it adds one folder of about 3 megabytes. Undo: delete that folder. The copy of 12-08-26 stays at `/var/lib/cbm-sandbox/golden-12-08-26`.

**b4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py status && tail -n 12 /var/log/cbm-sandbox-reset.log'
```

Expected: `status: golden baseline captured 2026-12-18_045435`; `status: hold sentinel absent`; `status: the application's hold: no hold in force`; then the log's last lines, ending with the last morning's run and `reset: complete`. If the hold line ends `— resets are paused`, stop and tell me. What it does: reads the clean copy's date, the hold, and the last restore. It changes nothing but the server's log.

### (c) Restore the CRM to the clean copy of 12-18-26 (10 minutes)

Step c4 is go and report (142.12): it is the restore the reset runs at 09:00 UTC every morning, with the same line. It removes everything made since 12-18-26 04:54 UTC, the support administrator account included (remade in step d), and everything a tester did during the held night of 12-20-26, the hold test's marker on Wally Walrus included. Step (a) is the copy of what it removes.

**c1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**c2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**c3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --shift-dates'
```

Expected: `reset: baseline of 2026-12-18_045435`, with its count of record tables; `reset: the application's hold: no hold in force`; a line beginning `reset: date shift:` naming the whole weeks since the capture (0 until 12-25-26 04:54 UTC, then 1); and `reset: DRY RUN — nothing changed. Re-run with --apply.` If a line names tables newer than the baseline, tell me their names before going on: each is emptied by the restore and captured empty in step (k), which is right for a test table and wrong for a table that holds training data (D4 of the plan); a table with training data in it is an "ask". If the line `reset: with --apply this run would do NOTHING, because of the hold line above.` appears, stop and tell me. What it does: the dry run. It changes nothing.

**c4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow several minutes.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates'
```

Expected: lines beginning `reset:`, among them `pausing the EspoCRM daemon` and `importing the golden record tables`; the `reset: date shift:` lines; `reset: complete`; and no `ERROR`. If `reset: HELD by the application. Nothing done.` or a line beginning `reset: SKIPPED` appears, nothing was restored: stop and paste the last lines. If `ERROR` appears, stop and paste the last lines. What it does: restores the CRM to the clean copy of 12-18-26 with the morning's date shift. **Changes the CRM.** Undo: none needed; it is the morning's own restore.

### (d) Make the support administrator account again (5 minutes)

Step d4 is go and report (130.9 and 142.12). The command is the one the coordinator ran on 12-20-26 at 22:41; **the coordinator checks this line against that run before the night**, because the helper that wrote this sheet was given the command only in part (`make_admins.py … --section association --apply`) and filled in `--values`, `--admins` and `--env-file` from the script's own help and the files on disk (not verified).

**d1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**d2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**d3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/accounts/make_admins.py --values prds/chapter-network/chapters/bma-values.yaml --admins ~/.config/cbm-admins/administrators-130.yaml --section association --env-file ~/.config/cbm-bma/bma.env
```

Expected: `CRM: https://crm.businessmentorsassociation.org (Business Mentors Association) — dry run`; `Agreed administrators: …` with the number listed; one line beginning `would    create Admin` naming the support administrator; a `differs` line for the technical person's account (a regular account, not an administrator, left as it is) and a `differs` line for `tester.admin@bma.test` (an administrator not on the list, left as it is); then `Dry run: nothing changed. 1 change(s) to make; run again with --apply to make them.` These lines follow the coordinator's trial run of 12-20-26 02:02 (`coordination/HANDOVER.md`). If a `would    create` line names anyone else, or a line begins `FAILED`, stop and paste the output. If the script stops saying it cannot sign in, go to step e1's failure path. What it does: the dry run. It changes nothing.

**d4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/accounts/make_admins.py --values prds/chapter-network/chapters/bma-values.yaml --admins ~/.config/cbm-admins/administrators-130.yaml --section association --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: one line beginning `apply    create Admin` naming the support administrator; the same two `differs` lines; `Done: 1 change(s), 2 differing, 0 failed.` If a line begins `FAILED`, stop and paste the output. What it does: makes the support administrator account: Admin, active, no team, no role, no password. **Changes the CRM.** Undo: deactivate the account in User Administration; the next morning's restore then brings it back from the new copy, so a lasting undo needs another capture.

**d5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/accounts/make_admins.py --values prds/chapter-network/chapters/bma-values.yaml --admins ~/.config/cbm-admins/administrators-130.yaml --section association --env-file ~/.config/cbm-bma/bma.env
```

Expected: one line beginning `ok       Admin` naming the support administrator and ending `nothing made`; the same two `differs` lines; `Dry run: nothing to make; differences above are left as they are.` If a `would    create` line remains, stop and paste the output. What it does: reads the account back. It changes nothing.

### (e) Prove the administrator sign-in and the training sign-ins (2 minutes)

Read only.

**e1.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `Business Mentors Association: https://crm.businessmentorsassociation.org`; twelve lines ending `exists (regular)`; no line beginning `would`; `Nothing left: every listed sign-in exists and holds every listed team.` If a line reads `login rejected`, the administrator sign-in's password in the credential file no longer matches the clean copy: stop. Its repair is `scripts/accounts/make_config_admin.py` (`SANDBOX-RESET.md`, *Checking on it, restoring by hand, switching it off*), which writes a new password into the credential file and is an "ask". If a `would` line appears, stop and paste the output. What it does: proves the administrator sign-in works after the restore and every training sign-in holds its teams. It changes nothing.

### (f) The seeder, with the two fixes (10 minutes)

Step f4 is go and report (142.12).

**f1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**f2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**f3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected, in this order (read from the source; not verified on the Association):

- `DRY RUN — nothing will be created`;
- the lines that print on every dry run: `would complete Joe Mentor …`, `would complete Matt Mentor …`, `would top up … mentor profile(s)`;
- **exactly one** `would set` line: `would set Halstead Print Works — Mentoring to Active (it reads Assigned)`, then `engagement status: 17 of 18 as listed`;
- **twelve** `would move` lines, one for each client with sessions (Brightline Bakehouse, Copperkettle Brewing, Fernwood Landscaping, Halstead Print Works, Marlow Pet Supply, Nightjar Studios, Ashgrove Cabinetry, Riverbend Cycles, Salt & Sable Catering, Tidewater Bookkeeping, Verdigris Ceramics, Whitmore Automotive), each `would move <company>'s next session from <a date in November> to <nine days after tonight> 15:00:00 (9 days ahead)`;
- two `would re-date` lines (Bellweather Signage to 24 days ago, Larkspur Provisions to 9 days ago), because both have aged since 12-18-26;
- `would stamp … mentor profile(s) with their last assignment date`, `0 missing Partner Management Team`, `0 missing Sponsor Management Team`;
- `created: nothing`.

Stop and tell me (ask) if: a second `would set` line appears (another engagement differs from the seeder's list; the apply would change its status too); a line begins `! … no Scheduled client session to move ahead`; a line says `other Scheduled session(s) left as they are`; `created:` lists any record type; or a line begins `!` or `STOPPED:`. What it does: the seeder's dry run. It changes nothing.

**f4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: `APPLY — records will be created`; `Halstead Print Works — Mentoring: set to Active (it read Assigned)`; twelve lines `<company>: next session moved from … to … (9 days ahead)`; two `re-dated to` lines; a `last assigned:` line; `created: nothing`. If a line reads `STOPPED:`, stop and paste the output. What it does: sets Halstead Print Works' engagement to Active, moves each client's Scheduled session nine days ahead and renames it to its new date, re-dates the two recent assignments and writes each mentor's last assignment date. **Changes the CRM.** Undo: the next restore, or section 5.

**f5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: no `would set`, `would move` or `would re-date` line; `engagement status: 18 of 18 as listed`; twelve lines `<company>: next session <date> 15:00:00 — current`; two lines `assigned …d ago (…) — current`; `created: nothing`. If a `would set`, `would move` or `would re-date` line remains, stop and paste the output. What it does: proves both fixes are in the CRM. It changes nothing.

Checkpoint for (f): send back the `would set` line of f3, the count of `would move` lines of f3, and the `engagement status:` line of f5.

### (g) The other training scripts (35 minutes)

Steps g4, g7 and g9 are go and report (142.12). The rest are read only. The clean copy of 12-18-26 already holds what these scripts make; the scripts that set dates relative to the day they run are applied again so the new copy carries them at the same distance from its capture as the first did. **The deepen script's "last contacted" dates matter**: left at 12-18-26's values, the showcase client contacted "20 days ago" would read more than 21 days and show a No contact Reminder that the first copy did not show (inferred from `portal/needs.py`, threshold `HOME_NO_CONTACT_DAYS`, default 21).

**g1.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: no line beginning `would`, and `0 change(s).`, as on 12-18-26 (first run sheet, step g7). If a `would` line appears, stop and paste the output (ask): something the clean copy held is missing. What it does: the enrichment's dry run. It changes nothing.

**g2.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: a few `would fill` lines naming date fields (the dates the script sets relative to the day it runs, such as last contacted) and, on Joe Mentor, five fields that are not dates and are expected: his Contact `title` and his profile's `mentorTitle`, `mentorSummary`, `aboutMentor` and `industryExperience` (the directory seeder, step g8, puts its own text there after the deepen script; read on the night of 12-21-26), then a count. If a `would fill` line names any other field that is not a date, or a `would relate` line appears, stop and paste the output (ask). What it does: the dry run. It changes nothing.

**g3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: about 30 lines beginning `fill` or `relate`, `profile photo already set`, and a count; no line beginning `!`. If one does, stop and paste the output. What it does: writes every field of the eight showcase records again, with the dates relative to tonight. **Changes the CRM.**

**g4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: no line beginning `would`, and `0 change(s).`, except two lines on Joe Mentor, which are expected: `would fill Contact/Joe Mentor (1 of 22 fields differ: title)` (the directory seeder's title) and `would fill CMentorProfile/Joe Mentor (1 of 18 fields differ: ethicsAgreementAcceptanceDateTime)`. The script sets that time to 700 days before the second it runs, so a dry run made at a later second never matches it; the stored value was read back and is right (night of 12-21-26). If any other `would fill` line remains, stop and paste the output. What it does: proves the showcase records hold what the script writes. It changes nothing.

**g5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_outreach_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `0 change(s).` If any other number, stop and paste the output (ask). What it does: the outreach seeder's dry run. It changes nothing.

**g6.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `summary example already on Fernwood Landscaping — Mentoring` and `thread 'Cash-flow forecast for the new oven' already ends with the client's message`. If a line begins `would add`, stop and paste the output (ask). What it does: proves the two home page examples are there. It changes nothing. They keep the dates of 12-17-26; both still show on Joe Mentor's home page (inferred: the summary example's window is 14 days and the email example's is one working day or more, `portal/needs.py`).

**g7.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: twelve lines, each `0 field(s) to set` or naming fields that steps f4 and g3 changed on Joe Mentor and Matt Mentor. If a line reads `profiles with that name — skipped`, stop and paste the output. What it does: the mentor directory's dry run. It changes nothing.

**g8.** Only if step g7 named a field to set. Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: the twelve lines and no line beginning `! refused`. If one does, stop and paste the output. What it does: puts the website's mentor profiles back as the directory wants them. **Changes the CRM.**

**g9.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/move_sandbox_domain.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `total: 0 record(s)`. If not, stop and paste the output. What it does: proves no invented address is on the old domain. It changes nothing.

**g10.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/audit_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: a `TOTAL` line no lower than `fields 197/211, relationships 84/125`, the reading on the copy of 12-18-26 (`training/demo-records.md`). Tell me the line. If either first number is lower, stop and paste the output. What it does: measures the showcase records. It changes nothing.

**g11.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/check_containment.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `1 blocking issue(s).`, and it is expected: `[ FAIL ] … (Tess Tester) is NOT on @bma.test` (her address is not written here), the testers' own approved account, which has a real mailbox and is part of the clean copy (the first night's sheet wrote `0` before that account was added; Doug's answer 142.15, 12-21-26). One `WARN` line always prints. If a second blocking issue appears, or the one names another address, stop and paste the output. What it does: proves no training profile can send real mail. It changes nothing.

**g12.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

Expected: the column `to create` reads 0 in every row and `Errors: 0.` If it plans to create entries, tell me the table (ask before its `--apply`). What it does: proves the contact details agree with the contacts. It changes nothing.

Checkpoint for (g): send back the last line of steps g1, g4 and g5, the `TOTAL` line of step g10 and the last line of step g11.

### (h) Empty the applications' record tables, then put back the demo links (15 minutes)

Steps h3, h4 and h6 are go and report (142.12): this is the second half of the nightly reset, run before the capture so that no submission row remakes an intake receipt in the CRM (plan, fact 23). It cannot be undone, and needs no undo: the worker does the same at 10:00 UTC every morning. The screen steps are written out in `prds/142-association-baseline/clean-night-hand-steps.md`, section 3.

**h1.** Where: your ordinary browser window. Action: open the address below; sign in to DigitalOcean with the Business Mentors Association's account if asked; click **bma-intake**; click the **Console** tab; choose the component **web**.

```
https://cloud.digitalocean.com/apps
```

Expected: a console with a prompt. If not, stop and tell me exactly what you see. What it does: opens a command line inside the Association's application.

**h2.** Where: that console. Action: type the line below and press Enter.

```
cd /app
```

Expected: the prompt shows `/app`. If not, stop and tell me exactly what you see. What it does: moves to the folder the application runs from.

**h3.** Where: the console of the Association's application, prompt ending in `/app$` or `/app#`. Action: type the line below and press Enter.

```
SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset
```

Expected: one line per table with its row count; a line beginning `total`; then `DRY RUN: nothing changed. Re-run with --apply to empty these tables.` If a line begins `REFUSED` or `FAILED`, stop and tell me exactly what you see. What it does: counts the rows the emptying would remove. It changes nothing. The typed value holds for this one command only (Doug's ruling of 12-16-26, first run sheet section 7, item 10); the web part's own setting stays off.

**h4.** Where: the same console. Action: type the line below and press Enter.

```
SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset --apply
```

Expected: the same table lines and `total` line, then a line beginning `CLEARED: the tables above are empty.` If `REFUSED` or `FAILED` appears, stop and tell me exactly what you see. What it does: empties the applications' record tables. **Changes the applications' own database; cannot be undone.** It keeps System Settings, members' preferences, course progress and the other kept tables.

**h5.** Where: the same console. Action: type the line below and press Enter.

```
.venv/bin/python -m core.sandbox_reset
```

Expected: every table's count is 0, or a small number for work the application did in the last minute, and `DRY RUN: nothing changed.` If `submission` is not 0, stop and tell me the line. What it does: proves the tables are empty. It changes nothing.

**h6.** Where: `https://apps.businessmentorsassociation.org/setup`, your ordinary browser window, signed in with a CRM administrator sign-in; the **Operations** tab; the job **Sandbox demo campaign links**. Action: its dry run, then its apply (`prds/142-association-baseline/clean-night-hand-steps.md`, steps 3.10 and 3.11). Expected: the apply's report names the demo links, lead codes, ready-made lists and the import template, as done. If it reports a refusal, stop and tell me exactly what you see. What it does: puts back what the emptying removed. **Changes the applications' own database and writes lead codes to the CRM.** Undo: none needed.

### (i) Delete every intake receipt in the CRM (5 minutes)

Step i4 is go and report (142.12). It cannot be undone and is meant not to be (draft D1): the clean copy holds no intake receipt.

**i1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**i2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**i3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission
```

Expected: `DRY RUN — nothing will be deleted`; a line `CIntakeSubmission` with a count, 0 or more (receipts of forms sent since the restore of step (c)); `N record(s) found, 0 deleted.` If a line begins `REFUSING`, or any other record type is named, stop and paste the output. What it does: counts the receipts. It changes nothing.

**i4.** Only if step i3 found 1 or more. Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission --apply
```

Expected: `APPLY — records will be deleted`; the count of step i3 `-> deleted`; `N record(s) found, N deleted.` If a line holds `not deleted` or `stopping`, stop and paste the output. What it does: deletes every intake receipt and no other record. **Changes the CRM; cannot be undone.**

**i5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission
```

Expected: `0 record(s) found, 0 deleted.` If a count is shown, stop and tell me the count. What it does: proves no receipt is left. It changes nothing.

### (j) Check the nightly clean-up's stamps (10 minutes)

The clean copy of 12-18-26 was settled on the first night (the clean-up run twice, the second run changing nothing), and this night's scripts change no stamp. So this section only reads; no worker restart. The screen steps are in `prds/142-association-baseline/clean-night-hand-steps.md`, sections 4 and 6.

**j1.** Where: `https://apps.businessmentorsassociation.org/setup`, signed in with a CRM administrator sign-in; the **Operations** tab; the job **Assignment-stamp audit and heal**. Action: its **Dry run**. Expected: `0 with missing stamps` and `0 mentor own-Contact(s) missing their User`. If either is not 0, go to step j2. What it does: reads the stamps. It changes nothing.

**j2.** Only if step j1 found a missing stamp. Go and report (142.12): merge-only, it adds sign-ins to records and removes none. Action: the same job's **Apply the plan**, with the reason below typed, then its **Dry run** again.

```
142.12: second clean copy, stamps settled before the capture
```

Expected: a line beginning `Healed`, then the dry run reads `0 with missing stamps`. If not, stop and tell me exactly what you see. What it does: settles the stamps so the first night after the capture changes nothing. **Changes the CRM.**

**j3.** Where: the same **Operations** tab. Action: the dry runs of **Check contact details now**, **Partner and funder associations**, **Prospect Stale sweep**, **Lead levels** and **Lead fit scores**, one at a time. Expected: nothing to change in each. Tell me each result. If one lists a change, its apply is an "ask". What it does: finds what the nightly jobs would write on the first night. It changes nothing.

### (k) Erase the deleted rows and save the new clean copy (10 minutes)

Steps k3 and k5 are go and report (142.12). The copy of 12-18-26 kept in step b3 is the undo (section 5).

**k1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**k2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**k3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Then type the second line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted --apply'
```

Expected: the first prints one line per table with a count, among them `c_intake_submission` if step i4 deleted any, then `purge-deleted: N soft-deleted row(s) across M table(s)` and `purge-deleted: DRY RUN — nothing removed. Re-run with --apply.`; the second ends `purge-deleted: removed N row(s)` with the same N, and no `ERROR`. If a table of training data shows a count you cannot account for, stop after the first line and paste the output (ask). What it does: erases every deleted row, so the copy carries none. **Cannot be undone.**

**k4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline'
```

Expected: `baseline: N record tables, M config tables, … runtime tables excluded`, where N is the count of record tables step c3 named plus the tables it named as newer, if any; a line naming the attachments folder; `baseline: DRY RUN — nothing written. Re-run with --apply.` If N differs from that, tell me the numbers before going on. What it does: the capture's dry run. It changes nothing.

**k5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline --apply'
```

Expected: a line beginning `baseline: wrote` and no `ERROR`. If not, stop and paste the last lines. What it does: saves the new clean copy over the copy of 12-18-26. **Changes the server.** Undo: section 5.

**k6.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py status && python3 /usr/local/sbin/reset_crm_sandbox.py reset --shift-dates'
```

Expected: `status: golden baseline captured` with tonight's date and time in UTC; then `reset: baseline of` the same stamp, **no** line about tables newer than the baseline, `reset: date shift: 0 whole week(s) since the capture of …`, and `reset: DRY RUN — nothing changed.` If a newer table is named, stop and paste the line. What it does: proves the new copy is the one the morning restore will use. It changes nothing.

Checkpoint for (k): send back the `status: golden baseline captured` line of step k6. The push of `main` that waited since step (c) may go now.

### (l) Read the new copy (12 minutes)

Read only.

**l1.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow about ten minutes.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/142-census-private/second-evening-after
```

Expected: the line for `CIntakeSubmission` reads a total of 0; the line for `User` reads the same total as on the morning of 12-19-26 plus one, the support administrator (not verified: the total of 12-19-26 is not recorded in the repository; tell me the line). If `CIntakeSubmission` is not 0, stop and tell me. What it does: a second copy, outside the repository. It changes nothing.

**l2.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
grep -l "Hold test 12-19-26" ~/work/142-census-private/second-evening-after/*.json
```

Expected: no output. If a file name prints, the hold test's marker on Wally Walrus is in the new copy: stop and tell me. What it does: proves the restore of step (c) came before the capture. It changes nothing.

## 4. The next morning: the proof (15 minutes, after 10:05 UTC)

Read only, go and report. The first restore from the new copy is the proof; the first night's forced one-week restore already proved the restore and the shift themselves.

1. On the server: `tail -n 40 /var/log/cbm-sandbox-reset.log` shows the 09:00 UTC run with `reset: baseline of` tonight's stamp, `reset: date shift: 0 whole week(s)` and `reset: complete`.
2. As Joe Mentor (`joe.mentor@bma.test`), in a private window: Client Management lists eight engagements (seven are his own, one is co-mentored: Ashgrove Cabinetry), of his seven four Active (Brightline Bakehouse, Copperkettle Brewing, Fernwood Landscaping, Halstead Print Works), one On-Hold and two Completed; `Brightline Bakehouse — Mentoring` shows the Next session callout, and its Sessions tab shows seven Completed and one Scheduled nine days ahead; the home page's Reminders hold no "still marked Scheduled" row.
3. Step d5's dry run again: the support administrator reads `ok`.
4. On 12-28-26 or later, the morning after the first whole week: the log reads `1 whole week(s)` and Brightline's next session is still ahead.

After the proof, the coordinator updates `SANDBOX-RESET.md` (*The baseline, and when a new one is captured*: the new capture's stamp, the copy of 12-18-26 at `/var/lib/cbm-sandbox/golden-12-18-26`, and the paragraph on the session dated 11-21-26 removed) and the capture date in `training/demo-records.md`, section *What differs on the Association's system*.

## 5. Undo (ask)

To put back the clean copy of 12-18-26, from Doug's desktop computer (host name doug-System-Product-Name), in `~/Dropbox/Projects/cbm-client-intake`:

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cp -a /var/lib/cbm-sandbox/golden-12-18-26/. /var/lib/cbm-sandbox/golden/ && python3 /usr/local/sbin/reset_crm_sandbox.py status'
```

Expected: `status: golden baseline captured 2026-12-18_045435`. The next 09:00 UTC restore then returns the system to 12-18-26, without the support administrator account (step d makes it again) and with both gaps back. A restore by hand at once is the line of step c4. **Overwrites the new clean copy; cannot be undone** unless the new copy was first copied aside the same way.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-22-26 05:20 | Claude (Claude Code, helper 142-proof) | Expected readings corrected for a future night from the night of 12-21-26 and its proof: g2 (Joe Mentor's five directory text fields) and g4 (his Contact title and `ethicsAgreementAcceptanceDateTime`, set to the second the script runs), g11 (Tess Tester's address, one expected blocking issue), the proof's "about eight days" to "nine days", and "seven clients" to "eight engagements, one co-mentored". |
| 0.1 | 12-20-26 23:05 | Claude (Claude Code, helper 142-baseline-gaps) | First version, for Doug's go 142.12: the restore to the copy of 12-18-26, the support administrator remade by script (130.9), the seeder's two fixes, the training scripts, the applications' tables, the receipts, the stamp check, the capture, the reads, the next morning's proof and the undo. Each live step marked "go and report" or "ask". Nothing run against the Association. |
