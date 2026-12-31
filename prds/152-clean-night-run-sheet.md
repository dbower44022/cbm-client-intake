# 152 — one clean night: run sheet

Last Updated: 12-31-26 15:54 · Revision 0.2 — change log at the end.

Topic 152-training-records, with 153.1 (the grant record types), `OPEN-ITEMS.md` #150 (8) and the training half of #176. Doug's answers of 12-29-26: 152.2 "accept all three"; 153.1 "yes, add them with the night of topic 152". The plan is `prds/152-training-records-plan.md`. The pattern is the second clean night (`prds/142-association-baseline/second-clean-night-run-sheet.md`), corrected from what that night really read.

**What this night does.** The Association's training system is put back to its clean copy of 12-22-26. Five sign-ins, the three grant record types with one role's access, and the prepared records of three courses are added. Then a new clean copy is saved, which every later morning restores.

**Nothing here has been run.** The helper that wrote this sheet touched no live system. Each expected line comes from the second night's report, from the scripts' source, or from their tests. Lines marked *(worked out)* have never been seen on the Association.

Words used here. "The Association" is the Business Mentors Association, whose system is the training system. "The clean copy" is the baseline the nightly reset restores; today's is `2026-12-22_044404`. "The restore" is what the reset script does at 09:00 UTC every morning. "Go and report" means the coordinator runs the step and reports it afterwards; "ask" means it waits for Doug's go in words (`coordination/coordinator.md`, *Staying responsive*, rule 7).

## 1. When

**First possible night: Wednesday 12-30-26, evening**, after that day's tester sitting has ended and its report is written. The restore removes every record the sitting made.

| Night | |
|---|---|
| 12-30-26 | **Recommended**, if section 2 is met. |
| 12-31-26, 01-01-27, 01-02-27 | Possible. The new dates written in steps f1, g1 and g6 are one day later for each day. |
| 01-03-27 and 01-04-27 | **Not used.** The chapter release is on Monday 01-04-27. It does not reach the Association's system, which follows `main`, but cutting it pushes to `main`, and a push restarts the Association's worker in the middle of the night. The proof of a 01-03-27 night would also fall on release morning. |
| 01-05-27 to 01-14-27 | Possible. From 11:44 PM Eastern on 01-04-27 the restore moves dates by **two** weeks, not one: every "from" date in this sheet is then seven days later. |
| 01-15-27 to 01-18-27 | Avoid: too little time to repair anything before the training of 01-20-27. |
| 01-19-27 and 01-20-27 | **Never.** |

**Last safe start: 06:00 UTC, 1:00 AM Eastern.** The work is about one hour (section 5). That leaves an hour and a half for a stop, and an hour before the 09:00 UTC restore. **At 08:30 UTC, if step l5 has not run, stop.** The restore then puts back the copy of 12-22-26 and nothing is lost but the evening. The best start is 01:00 UTC, 8:00 PM Eastern, while Doug is awake to answer a stop. Do not start before 00:00 UTC, 7:00 PM Eastern: the dates in this sheet count from the UTC day.

## 2. What must be true first

1. **Release 0.527.1, which carries topic 152's commits, is live**, and `~/Dropbox/Projects/cbm-client-intake` holds it, because every script runs from that folder. It changes scripts, their tests and training documents; members of Cleveland's production see nothing. Release it on the day of the night: the trainer's guide in it describes the new copy.
2. **No other release is needed.** The Association runs 0.527.0 or later, which has the Grants tab and the switch.
3. **`fix/176-comentor-sessions` is not needed, and must not be pushed for this night.** Its push repairs Cleveland within minutes, and Cleveland has not been counted. Its seeder change alone (`b7de761a`) is in release 0.527.1; it uses only code already on `main`. Since 0.526.0 the full branch conflicts with `main` in `sessions/service.py` and `sessions/CLAUDE.md` (checked 12-31-26), to be settled when it is released.
4. **No push to `main` from step c2 to the end of step l6**, for the reason in section 1.
5. Nobody else is on the Association's applications or CRM.
6. The setting *Hold the nightly reset through* is empty. Step b2 reads it.
7. The switch *Grants on funder records* is on. It was on 12-22-26 (`OPEN-ITEMS.md` #153).
8. The other CRM changes Doug approved on 12-29-26 for the Association (150.3, 153.2, 168.1) are finished or not started. They are configuration, which a restore keeps, so either order works; two scripts must not save the same role at once.

Every terminal step is on Doug's desktop computer (host name doug-System-Product-Name), in this folder:

```
cd ~/Dropbox/Projects/cbm-client-intake
```

One folder for the night's outputs, outside the repository:

```
mkdir -p ~/work/152-night
```

## 3. What needs Doug's go

**One go, for the whole night, asked on the day.** It covers the two steps that cannot simply be repeated: erasing the deleted rows (l2) and saving over the clean copy (l5). Suggested words: *"go for the clean night of 12-30-26"*. With it he should see the one role change of step e4:

| Role | Record types | Create | Read | Edit | Delete | Stream |
|---|---|---|---|---|---|---|
| Sponsor Manager Role (held by the Sponsor Management Team) | Grant, Grant Deliverable, Grant Report | yes | all | all | **no** | no |
| Every other role, the applications' own key included | the same three | not set: no access | | | | |

These are the levels of his ruling of 08-23-26 and the ones the role already holds on contributions.

**Asked only if it happens:** a stop named in a step below; the undo of section 6; a new password for the administrator sign-in, if step d1 is refused.

**Already answered, so not asked:** the five sign-ins without a password and Joe Mentor's limit of 7 (152.2); the grant record types (153.1); Tess Tester's address in step i2 (142.15); the five text fields of step g3 (142.14); everything the morning's restore undoes (rule 7).

## 4. The night

### (a) Save a read-only copy of what is there (3 minutes)

**a1. Copy and count every record** — read only.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/152-night/before --since "2026-12-29 04:44:04"
```

- **Expected:** one line per record type; last line `72 record type(s) read; 30 refused or failed (named above).` `User` made since: 0, unless a sign-in was made that day. The date in the line is the capture's plus one week, on purpose: the restore moves created-at dates too, so the capture's own date would count old records as new. (From 01-05-27: `2027-01-05 04:44:04`.)
- **Stop if:** `User` made since is 1 or more (ask whether that sign-in is wanted; step c2 removes it), or a line begins `REFUSING`.
- **Undo:** Nothing changes, so nothing to undo.

### (b) Keep today's clean copy aside (1 minute)

**b1. Copy the clean copy** — go and report.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'test ! -e /var/lib/cbm-sandbox/golden-12-22-26 && cp -a /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-12-22-26 && ls -l /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-12-22-26'
```

- **Expected:** two listings of four files, the same sizes. This copy is the undo of the whole night.
- **Stop if:** nothing prints (the folder exists already: look at it first; on a second try of this night it is right and the step is skipped), or the sizes differ.
- **Undo:** delete the folder `golden-12-22-26`.

**b2. Read the clean copy's date, the hold and the last restore** — read only.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py status && tail -n 12 /var/log/cbm-sandbox-reset.log'
```

- **Expected:** `golden baseline captured 2026-12-22_044404`; `hold sentinel absent`; `the application's hold: no hold in force`; the last run ends `reset: complete`.
- **Stop if:** the hold line ends `— resets are paused`, or the date is another one.
- **Undo:** Nothing changes, so nothing to undo.

### (c) Restore the CRM to the clean copy of 12-22-26 (2 minutes; 6 more if the connection drops)

**c1. Dry run** — read only.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --shift-dates'
```

- **Expected:** `reset: baseline of 2026-12-22_044404, 127 record tables`; no hold; `date shift: 1 whole week(s)`; `DRY RUN — nothing changed.` A line naming tables newer than the baseline may appear if a record type was added since 12-22-26; write the names down for step l4.
- **Stop if:** a newer table holds training data (ask), or `with --apply this run would do NOTHING` appears.
- **Undo:** Nothing changes, so nothing to undo.

**c2. Restore** — go and report.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'nohup python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates > /root/152-night-restore.out 2>&1 < /dev/null & echo started'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cat /root/152-night-restore.out'
```

- **Expected:** `started`. About twenty seconds later the second line shows `importing the golden record tables`, `date shift:` with one week, and `reset: complete`. It is started this way because the connection dropped once on 12-21-26.
- **Stop if:** `ERROR`, `HELD` or `SKIPPED` appears. If the first line's connection drops, run the second line before trying again.
- **Undo:** none needed; it is the morning's own restore.

### (d) The administrator and the sign-ins (3 minutes)

**d1. Read the support administrator** — read only.

```
uv run python scripts/accounts/make_admins.py --values prds/chapter-network/chapters/bma-values.yaml --admins ~/.config/cbm-admins/administrators-130.yaml --section association --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** one `ok       Admin` line for the support administrator, two `differs` lines, `nothing to make`. The script ends with status 1 because of the `differs` lines; that is not a failure.
- **Stop if:** a `would    create` line (the copy of 12-22-26 should hold the account), or the sign-in is refused: its repair, `scripts/accounts/make_config_admin.py`, writes a new password and is an ask.
- **Undo:** Nothing changes, so nothing to undo.

**d2. Dry run of the sign-ins** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** twelve lines `exists (regular)`, then five `would create` lines: tara.bell, victor.lane, wendy.cho, yusuf.adams, zoe.grant, each Regular, Mentor Team.
- **Stop if:** any other `would` line.
- **Undo:** Nothing changes, so nothing to undo.

**d3. Make the five sign-ins** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** five made, with no password; the second line then lists seventeen that exist and nothing left. Never run `--set-passwords` (152.2).
- **Stop if:** a line begins `!`.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

### (e) The grant record types, and one role's access (5 minutes)

The record types come before the capture. Added after it, their tables would be emptied every morning.

**e1. Dry run of the record types** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_grant_schema.py
```

- **Expected:** 42 lines under CHANGES: 3 record types, 32 fields, 6 links, 1 rebuild. No SKIPPED, no FAILED.
- **Stop if:** anything under FAILED, or under SKIPPED on the first run (some of it exists already: ask).
- **Undo:** Nothing changes, so nothing to undo.

**e2. Make them** — go and report (153.1).

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_grant_schema.py --apply
```

- **Expected:** the same changes, two rebuilds, and six `verified` lines, one per link; no FAILED. *(Worked out: this script has never run whole on any CRM. It makes the same calls as `scripts/apply_crm_plan.py`, which built record types on this CRM; whether they answer the same for these three is not verified.)*
- **Stop if:** anything under FAILED. The script may be run again; what exists is left alone.
- **Undo:** Entity Manager, remove Grant Report, Grant Deliverable, Grant. **No restore removes them.** Left in place and empty, they harm nothing.

**e3. Dry run of the access** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_grant_roles.py
```

- **Expected:** three `WOULD set Sponsor Manager Role` lines, each `create: … -> yes, read: … -> all, edit: … -> all`, then `WOULD rebuild`.
- **Stop if:** `does not exist on this instance`, or a `Note:` that the role may delete.
- **Undo:** Nothing changes, so nothing to undo.

**e4. Give the access** — go and report (153.1; the table in section 3).

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_grant_roles.py --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_grant_roles.py
```

- **Expected:** three `reads back` lines with create yes, read all, edit all, delete no, stream no; the second line then lists three under SKIPPED and changes nothing.
- **Stop if:** anything under FAILED.
- **Undo:** Administration, Roles, Sponsor Manager Role: set the three to not-set. **No restore undoes a role.**

### (f) The general training records (2 minutes)

**f1. Dry run** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env --remove-finished-sessions
```

- **Expected:** `engagement status: 18 of 18 as listed` and no `would set` line; **ten** `would move` lines, each from `2027-01-07 15:00:00` to `2027-01-09 15:00:00 (9 days ahead)` on the night of 12-30-26; two `would delete` lines, Marlow Pet Supply's and Verdigris Ceramics's, whose names still say 2026-12-31; two `would re-date` lines, Bellweather Signage and Larkspur Provisions; `created: nothing`.
- **Stop if:** a `would set` line, a third `would delete`, a line `did not make … — left`, or `created:` names a record type.
- **Undo:** Nothing changes, so nothing to undo.

**f2. Apply** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env --remove-finished-sessions --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env --remove-finished-sessions
```

- **Expected:** the ten moved, the two deleted, the two re-dated, `created: nothing`. The second line then shows ten sessions `current` and no `would move`, `would delete`, `would set` or `would re-date`.
- **Stop if:** `STOPPED:`, or a delete is refused (HTTP 403: the applications' key has lost its right to delete, `OPEN-ITEMS.md` #120).
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

### (g) The other training scripts (6 minutes)

In this order: the directory script puts its own text on Joe Mentor after the showcase script.

**g1. Enrichment, dry run** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** one line, `would move Hiring Your First Employee from 2026-12-24 17:00:00 to 2027-01-28 17:00:00 (28 days ahead)`, and `1 change(s).`
- **Stop if:** any other `would` line (ask).
- **Undo:** Nothing changes, so nothing to undo.

**g2. Enrichment, apply** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `1 change(s).`, then `still ahead` and `0 change(s).`
- **Stop if:** a line begins `!`.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

**g3. Showcase records, dry run** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** about four `would fill` lines: dates, and on Joe Mentor the Contact `title` and the profile's `mentorTitle`, `mentorSummary`, `aboutMentor`, `industryExperience`. Then **fifteen** `would give` lines, the co-mentors' missing sessions counted on 12-29-26: Matt Mentor on Brightline Bakehouse's eight, Joe Mentor on Ashgrove Cabinetry's seven.
- **Stop if:** a `would relate` line, another field that is not a date, or a `would give` line for another client (ask). A count other than fifteen is not a stop; report it.
- **Undo:** Nothing changes, so nothing to undo.

**g4. Showcase records, apply** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** about 45 lines `fill`, `relate` or `give`. The second line then leaves exactly two, both expected: Joe Mentor's Contact `title` and his `ethicsAgreementAcceptanceDateTime`. No `would give` line.
- **Stop if:** a line begins `!`, or a `would give` line remains.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

**g5. Outreach records** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_outreach_data.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `0 change(s).`
- **Stop if:** any other number (ask).
- **Undo:** Nothing changes, so nothing to undo.

**g6. The two home page examples** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env --apply
```

- **Expected:** `would move the summary example from 2026-12-22 15:00:00 to 2026-12-28 15:00:00`, then the same without `would`; the email thread `already ends with the client's message`. New tonight: a summary is a Reminder for 14 days only, and without this it would vanish for part of every week.
- **Stop if:** a line begins `would add`.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

**g7. The mentor directory** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** the dry run names 6 fields on Joe Mentor and 1 on Matt Mentor, 0 on the other ten; after the apply all twelve read `0 field(s) to set`.
- **Stop if:** `! refused`, or `profiles with that name — skipped`.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

**g8. The old address domain** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/move_sandbox_domain.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `total: 0 record(s)`.
- **Stop if:** any other number.
- **Undo:** Nothing changes, so nothing to undo.

### (h) The courses' prepared records (5 minutes)

After all of (g), so that nothing rewrites them.

**h1. Dry run** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_course_records.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** 97 `would create` lines, `171 change(s).`, one count line for Joe Mentor, and no line beginning `!`. (Read 12-22-26, when the sign-ins did not exist yet.)
- **Stop if:** a line begins `!`: another mentor lists Franchising, a choice is missing, or a sign-in is.
- **Undo:** Nothing changes, so nothing to undo.

**h2. Apply** — go and report (152.2).

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_course_records.py --env-file ~/.config/cbm-bma/bma.env --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_course_records.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `171 change(s).`; the second line then reads `0 change(s).` and: Tara Bell 2, 4, 2, 1, 6; Victor Lane 2, 4, 2, 0, 2; Wendy Cho 3, 3, 0, 0, 3; Joe Mentor 7, 7, 0, 1, 9 (Active, Max, Available, Assigned in 30 days, Lifetime). *(Worked out: never applied anywhere but to the test CRM.)*
- **Stop if:** `STOPPED`, a line begins `!`, or the second run is not 0. A field named twice running is one the CRM does not store: report it, with its name.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

### (i) Contact details, and the checks (3 minutes)

**i1. Contact details** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

- **Expected:** about 53 entries to create: 19 emails, 8 telephones, 13 companies, 13 records *(worked out; the plan's 64 was too high)*; `Errors: 0.`; then 0 to create.
- **Stop if:** `Errors:` is not 0, or an entry is for a contact that step h2 did not make (ask).
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 6.

**i2. No training address can receive mail** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/check_containment.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `33 mentor profiles, 32 carrying a cbmEmail` (Nora Quinn is a Candidate and has none); `1 blocking issue(s).`, which is Tess Tester's own approved address; one `WARN` line.
- **Stop if:** a second blocking issue, or another address.
- **Undo:** Nothing changes, so nothing to undo.

**i3. The showcase audit** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/audit_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `TOTAL fields 197/211, relationships 84/125` or better. The totals may be higher: fields were added to this CRM since 12-22-26, and the audit counts the new grant links, which its key cannot read, as filled.
- **Stop if:** 197 or 84 reads lower.
- **Undo:** Nothing changes, so nothing to undo.

### (j) Empty the applications' record tables, put back the demo links (5 minutes)

The worker does the same at 10:00 UTC every morning. The commands run inside the application's `web` part, through the coordinator's console script.

**j1. Count** — read only.

```
~/.config/cbm-bma/coordinator-scripts/bmarun.sh 90 ~/work/152-night/j1.txt 'SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset'; cat ~/work/152-night/j1.txt
```

- **Expected:** one line per table, a `total`, `DRY RUN: nothing changed.`
- **Stop if:** `REFUSED` or `FAILED`, or no output (the console did not open: run it again).
- **Undo:** Nothing changes, so nothing to undo.

**j2. Empty, then count again** — go and report.

```
~/.config/cbm-bma/coordinator-scripts/bmarun.sh 90 ~/work/152-night/j2.txt 'SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset --apply'; cat ~/work/152-night/j2.txt
```

```
~/.config/cbm-bma/coordinator-scripts/bmarun.sh 90 ~/work/152-night/j2b.txt '.venv/bin/python -m core.sandbox_reset'; cat ~/work/152-night/j2b.txt
```

- **Expected:** `CLEARED: the tables above are empty.`; then `submission` 0. Release notes, settings and preferences are on the kept list.
- **Stop if:** `REFUSED`, `FAILED`, or `submission` is not 0.
- **Undo:** **cannot be undone**; it is what every morning does.

**j3. The demo links** — go and report, by the tester as `tester.admin@bma.test`.

- **Expected:** On `https://apps.businessmentorsassociation.org/setup/`, tab **Operations**, job **Sandbox demo campaign links**: **Dry run**, then the reason `152 clean night` and **Apply the plan**. It reports 6 links and 1 import template made. The five ready-made lists are not in this report; the worker makes them within five minutes.
- **Stop if:** the report names a refusal.
- **Undo:** none needed.

### (k) Receipts, and what the nightly jobs would still write (4 minutes)

**k1. Intake receipts** — go and report.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission
```

- **Expected:** `0 record(s) found, 0 deleted.` If it finds any, run the same line with ` --apply` at its end, then once more without.
- **Stop if:** any other record type is named, or `not deleted`.
- **Undo:** **a deleted receipt cannot be brought back**; none belongs in the clean copy.

**k2. The assignment stamps** — read only, by the tester as `tester.admin@bma.test`.

- **Expected:** Tab **Operations**, job **Assignment-stamp audit and heal**, **Dry run**: 21 engagements audited, 0 with missing stamps, 4 unassigned skipped, 6 terminal-status skipped, 0 mentor own-Contacts missing their User *(worked out)*. If a stamp is missing, **Apply the plan** with the reason `152 clean night` is go and report: it only adds.
- **Stop if:** a second dry run still finds one.
- **Undo:** Nothing changes, so nothing to undo.

**k3. The other nightly jobs** — read only, by the tester.

- **Expected:** The dry runs of **Check contact details now**, **Partner and funder associations**, **Prospect Stale sweep**, **Lead levels** and **Lead fit scores**. Leave **Bring last contact dates up to date** alone: it is not a nightly job, and its apply would move dates the Reminders of the training data rest on. Nothing to change, except two that only list: associations lists 9 (8 and Ben Carter's), and Lead fit scores shows how the open leads score.
- **Stop if:** one of the others lists a change (its apply is an ask).
- **Undo:** Nothing changes, so nothing to undo.

### (l) Erase the deleted rows, save the new clean copy (3 minutes)

**Covered by Doug's one go for the night (section 3).** If that go has not been given in words, stop here.

**l1. Count the deleted rows** — read only.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted'
```

- **Expected:** `c_session` 2, the two of step f2, perhaps with rows of their links; and receipts, if step k1 deleted any. `DRY RUN — nothing removed.`
- **Stop if:** a table of training data shows a count you cannot account for (ask).
- **Undo:** Nothing changes, so nothing to undo.

**l2. Erase them** — **ask** (the night's go).

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted --apply'
```

- **Expected:** `removed N row(s)`, the N of step l1.
- **Stop if:** `ERROR`.
- **Undo:** **cannot be undone.**

**l3. Read the clock** — read only.

```
date -u
```

- **Expected:** before 08:30 UTC.
- **Stop if:** it is 08:30 UTC or later: do not go on. The restore at 09:00 UTC would run during or just after the capture.
- **Undo:** Nothing changes, so nothing to undo.

**l4. Dry run of the capture** — read only.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline'
```

- **Expected:** 131 record tables: the 127 of step c1, three grant tables and one for the link between grants and clients, plus any that step c1 named *(worked out)*. `DRY RUN — nothing written.`
- **Stop if:** the number is below 130, which means a grant table is missing. Another number above it: name the new tables before going on.
- **Undo:** Nothing changes, so nothing to undo.

**l5. Save the new clean copy** — **ask** (the night's go).

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'nohup python3 /usr/local/sbin/reset_crm_sandbox.py baseline --apply > /root/152-night-capture.out 2>&1 < /dev/null & echo started'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cat /root/152-night-capture.out'
```

- **Expected:** `baseline: captured at` tonight's stamp; no `ERROR`.
- **Stop if:** `ERROR`, or no `captured at` line after a minute.
- **Undo:** section 6.

**l6. Prove it is the copy the morning will use** — read only.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py status && python3 /usr/local/sbin/reset_crm_sandbox.py reset --shift-dates'
```

- **Expected:** tonight's stamp twice; no newer tables; `0 whole week(s)`; `DRY RUN`. Pushes to `main` may start again.
- **Stop if:** a newer table is named, or the stamp is the old one.
- **Undo:** Nothing changes, so nothing to undo.

### (m) Read the new copy (3 minutes)

**m1. Count every record again** — read only.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/152-night/after
```

- **Expected:** the table below.
- **Stop if:** `CIntakeSubmission` is not 0, or a total differs from the table in a way the night does not explain.
- **Undo:** Nothing changes, so nothing to undo.

| Record type | 12-22-26 | After this night | Why |
|---|---|---|---|
| Account | 35 | 48 | 13 businesses |
| Contact | 64 | 83 | 6 mentors, 13 clients |
| CMentorProfile | 27 | 33 | |
| CClientProfile, CEngagement | 18 each | 31 each | |
| CSession | 87 | 113 | 28 made, 2 deleted |
| CConversation, CCommunication | 3, 13 | 4, 17 | Ben Carter's emails |
| CPartnerAssociation | 8 | 9 | |
| CContactDetail | 139 | about 192 | step i1 |
| User | 21 | 26 | the five sign-ins |
| CIntakeSubmission | 0 | 0 | |

**The grant record types do not appear as counts.** The census runs under the applications' own key, which gets no access to them. `CGrant`, refused today because it does not exist (404), is refused as 403, and `CGrantDeliverable` and `CGrantReport` join it. The last line therefore reads **74 record types read, 32 refused**, not 72 and 30. All three are empty in the clean copy, so nothing uncounted is hidden: the number that proves them is the table count of step l4.

## 5. How long

**About 45 minutes of work, one hour with reading and one dropped connection.** The second night's own times: steps a to g2 ran 21:00 to 21:16 Eastern, six of those minutes on a dropped connection; g3 to g12 ran 23:31 to 23:33; h to the capture 23:35 to 23:44; the last count ended 23:47. That is about 30 minutes, against the 2 hours 15 minutes its sheet allowed for hand work. The rest of that evening was spent waiting on two stops, both for readings the sheet had wrong. This night adds about 15 minutes, estimated and not timed: the sign-ins, the grant record types, the access, the course records and the contact details.

## 6. Undo after the capture (ask)

This puts the copy of 12-22-26 back over the new one.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cp -a /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-152 && cp -a /var/lib/cbm-sandbox/golden-12-22-26/. /var/lib/cbm-sandbox/golden/ && python3 /usr/local/sbin/reset_crm_sandbox.py status'
```

Expected: `golden baseline captured 2026-12-22_044404`. The next restore then removes every record and sign-in of this night. The grant record types and the role's access stay; their tables are emptied each morning as newer than the copy. The trainer's guide and `training/demo-records.md` must go back too.

## 7. The next morning: the proof (after 10:05 UTC, 5:05 AM Eastern)

Go and report. The tester does the screens, in a private window.

1. **The log.** The 09:00 UTC run used tonight's copy, `0 whole week(s)`, `reset: complete`, no `ERROR`:

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'tail -n 40 /var/log/cbm-sandbox-reset.log'
```

2. **The worker's log** at 10:00 UTC: `sandbox reset: cleared`, 6 demo links, 5 ready-made lists, 1 import template.
3. **As Joe Mentor** (`joe.mentor@bma.test`): Client Management lists **ten** engagements; Lopez Landscaping is at Pending Acceptance; Marlow Pet Supply has no Next session callout and eleven sessions; **Ashgrove Cabinetry shows seven sessions, one ahead** (#176); Carter's Coffee Cart shows four sessions, Steelyard Workforce Partners and four emails. Reminders show the summary and a New row for Lopez Landscaping, and no "still marked Scheduled" row.
4. **As Mentor Admin** (`mentor.admin@bma.test`): 33 profiles; Tara Bell reads 2, 4, 2, 1, 6; a search for Franchising finds Tara Bell and Wendy Cho alone; **Victor Lane's Analytics tab opens and its Clients table shows a last contact about five months ago**, which the reworded course steps rely on.
5. **As Kitty Cat** (`kitty.cat@bma.test`): thirteen mentors may be offered, Joe Mentor with capacity 0. Assign nothing.
6. **As Sally Sponsor** (`sally.sponsor@bma.test`), Funder Management, Harrowgate Family Trust, **Grants**: the tab shows an empty list, not "not built yet". Then add one grant and one deliverable, and change each once. This is the only proof that a person who is not an administrator has the access; the next restore removes both. Deliverables and grants have no delete, by design.
7. **As Mark Marketing** (`mark.marketing@bma.test`): Hiring Your First Employee is ahead, and its public page offers registration. Send nothing.

**The same day,** the coordinator updates `SANDBOX-RESET.md` (the stamp, the copy kept at `golden-12-22-26`), the stamp in `training/demo-records.md`, the chapter's figures in `training/association-training-guide.md` (Stop 6, step 3) from the screen, and `OPEN-ITEMS.md` #150 (8), #152, #153 and #176. **One week later,** the morning after the first whole week: one look that sessions are still ahead and the summary Reminder still shows.

## 8. Readings of the second night's sheet that were wrong, and are right here

| Its step | It said | What was read, or is true now |
|---|---|---|
| a3 | `User` made since: 1 | 0: the morning's restore had removed it. And its `--since` was the capture's date, which misleads once dates have moved |
| c3 | 0 whole weeks | 1 on this night. **This is the first night the scripts run on moved dates.** |
| c4, k5 | typed on the connection | started with `nohup`; the connection dropped once |
| d3, d5 | no word on the status | the script ends with status 1 when it prints `differs` |
| d4 | make the support administrator | the copy holds it; read only |
| f3 | twelve sessions, no deletes | ten, and two deletes |
| g1 | 0 changes | 1: the event |
| g2, g4 | dates only; 0 left | five text fields; two lines always left |
| g6 | nothing to do | the summary example has aged and is moved |
| g7 | "fields f4 and g3 changed" | 6 on Joe Mentor, 1 on Matt Mentor |
| g11 | 0 blocking issues, at first | 1, Tess Tester |
| g12 | nothing to create | about 53 |
| h6 | the job makes the ready-made lists | the worker makes them |
| k3 | receipts | two sessions |
| proof | Ashgrove "is not one of the twelve", Next Session `—` | it is one; Joe Mentor could not see its sessions (#176) |

**Two faults found while writing this, both repaired on the branch.** The step that deletes the finished clients' sessions compared the date in the name with the session's own date. The restore moves one and not the other, so on this night it would have deleted nothing. And the summary example would have dropped out of Reminders for part of every week.

## 9. Topic 156: do not wait for it

**What 156 still needs of a clean night:** ten contacts at ten businesses and an eleventh person, on `training.mentorsassociation.org`, with marketing email ticked and stage Engaged; the past event Spring Pricing Workshop with its email and call campaigns, both with recipients; four registrations; one engagement. *Hiring Your First Employee* ahead of the capture is already in this night.

**What stands in the way:** none of that seeder work is written (`prds/156-training-mail-plan.md` on `docs/156-runbook`, section F). `scripts/sandbox/targets.py` and the containment check do not know the domain, so step i2 would report eleven blocking issues. The mailbox does not exist, and how trainees reach it is still open with Doug (156.6). Until it does, a training campaign to those ten would bounce.

**Recommendation: run this night without 156.** The cost is a second clean night later: about an hour, one more go from Doug, and the guide's counts changed twice. Waiting costs more: three courses and the grants stay shut behind a mailbox decision with no date, and the free evenings before 01-20-27 run out. The second night can use this sheet; steps d3, e and h then read "nothing to do".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-31-26 15:54 | Claude (Claude Code, helper release-0.527.1) | Section 2, points 1 to 3 only: the releases 0.526.0 to 0.527.1. The dates still read for the night of 12-30-26, which was not used: section 1's table says how they move. Nothing run. |
| 0.1 | 12-29-26 15:22 | Claude (Claude Code, helper 152-clean-night) | First version, for Doug's answers 152.2 and 153.1. Nothing run against the Association. |
