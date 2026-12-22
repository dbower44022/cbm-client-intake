# 142 — the second clean night: report of 12-21-26

Last Updated: 12-21-26 23:33 · Revision 0.2 — change log at the end.

Topic 142-association-baseline. The run of `prds/142-association-baseline/second-clean-night-run-sheet.md` (revision 0.1) on the Business Mentors Association's training system, under Doug's go 142.12 (12-20-26 22:40). Times are UTC unless marked Eastern.

**Outcome: stopped at step g2, before any capture.** The deepen script's dry run named fields that are not dates, which the sheet makes an "ask". No new clean copy was saved. The clean copy of 12-18-26 (`2026-12-18_045435`) is still the one the 09:00 UTC restore uses, so tomorrow morning puts the CRM back as it was before tonight, and nothing needs undoing.

## Where the night stands

- Done: steps a3, b3, b4, c3, c4, d3, d4, d5, e1, f3, f4, f5, g1, g2.
- Not run: g3 to g12, all of (h), (i), (j), (k), (l).
- The CRM now holds: the restore of 12-18-26 (step c4), the support administrator account (step d4), and the seeder's two fixes (step f4). All of it returns to the 12-18-26 copy at the 09:00 UTC restore unless a capture is made first.
- The server holds one new folder, `/var/lib/cbm-sandbox/golden-12-18-26` (step b3), a copy of today's clean copy. It is the undo for a later night's capture; keep it.
- The applications' record tables were not emptied, so the release notes and publish key of the central system were not touched. Their counts were not read (see step h, below).

## Why it stopped: step g2

The sheet: "If a `would fill` line names a field that is not a date, or a `would relate` line appears, stop and paste the output (ask)."

```
  would fill Contact/Joe Mentor (1 of 22 fields differ: title)
  would fill CMentorProfile/Joe Mentor (9 of 18 fields differ: mentorTitle, mentorSummary, aboutMentor, industryExperience, duesPaymentDate, duesRenewalDate, trainingCompletionDate, backgroundCheckDate, ethicsAgreementAcceptanceDateTime)
  would fill CPartnerProfile/Cuyahoga Small Business Alliance (3 of 11 fields differ: partnershipStartDate, partnershipAgreementDate, lastContacted)
  would fill CSponsorProfile/Harrowgate Family Trust (2 of 5 fields differ: lastContacted, lastContribution)
  profile photo already set

4 change(s).
```

Five fields are not dates: Joe Mentor's Contact `title`, and his profile's `mentorTitle`, `mentorSummary`, `aboutMentor` and `industryExperience`. No `would relate` line.

What explains them (read from the source, not proven on the CRM):

- The four profile fields: `scripts/sandbox/deepen_showcase_records.py` (`fill_mentor`) and `scripts/sandbox/seed_mentor_directory.py` both write Joe Mentor's `mentorTitle`, `mentorSummary`, `aboutMentor` and `industryExperience`, with different text. The directory script runs after the deepen script and "converges" (its docstring), so the clean copy of 12-18-26 holds the directory's text, and the deepen script's dry run will always name these four. The seeder of step f4 does not write them (`COMPLETE_MENTORS` in `scripts/sandbox/seed_training_data.py`).
- Contact `title`: the root `CLAUDE.md` says `Contact.title` is not stored on a contact with no company. If Joe Mentor's Contact has none, the dry run names it every time.
- If the night goes on, step g3 writes the deepen script's text, step g7 then names those four fields, and step g8 puts the directory's text back. Step g7's own expected line already allows this ("naming fields that steps f4 and g3 changed on Joe Mentor"); only step g2's stop rule does not.

**The question for Doug (ask):** go on past step g2, as the first night did, with these five fields counted as expected? If yes, the night resumes at step g3 and needs about 1 hour 15 minutes, so it must start by 07:00 UTC (02:00 Eastern) to finish the capture by 08:30 UTC. Steps a to f need not be run again on the same night. After the 09:00 UTC restore, the night starts again at step (a); steps b3's copy then already exists, so b3 is skipped (`cp` would copy into it as a subfolder).

## Each step's result

**a3.** Census before the restore, saved to `~/work/142-census-private/second-evening-before` (outside the repository). 72 record types read, 30 refused or failed (the usual 403 and 404 lines). `User`: total 20, **made since 0**. The sheet expected 1. Not a stop: the sheet stops only on more than 1. Reason, inferred: the support administrator was made 12-20-26 22:41 Eastern, which is 12-21-26 03:41 UTC, before the 12-21 09:00 UTC restore, which removed it. The training applicants the brief named (made 12-20 and 12-21) show no sign-in made since the capture either: the same restore removed them. Other rows made since the capture: `CIntakeSubmission` 6, `Note` 6. `CProspect` 9 changed since (the nightly lead jobs).

**b3.** Copied as the sheet says. Both folders hold `config-reference.sql.gz` 13776, `manifest.json` 4864, `records.sql.gz` 118372, `upload.tar.gz` 2735355 bytes. The folder `golden-12-18-26` did not exist before. The copy of 12-08-26 is still at `/var/lib/cbm-sandbox/golden-12-08-26`.

**b4.** `status: golden baseline captured 2026-12-18_045435`; `status: hold sentinel absent`; `status: the application's hold: no hold in force`; the log's last run 2026-12-21T09:00:22 `reset: complete`. The 10:00 UTC half (the applications' tables) was not read from the worker's log.

**c3.** `reset: baseline of 2026-12-18_045435, 127 record tables`; `reset: the application's hold: no hold in force`; `reset: date shift: 0 whole week(s) since the capture of 2026-12-18_045435, 0 day(s)`; `reset: DRY RUN — nothing changed. Re-run with --apply.` No table newer than the baseline. No hold line.

**c4.** First attempt, 02:01:54: the SSH connection was reset (`Connection reset by 104.131.180.52 port 22`, exit 255) after about six minutes. The server's log showed the command never began (its last line was step c3's dry run). Second attempt, 02:08:27: **the same command, started with `nohup` on the server** so that a dropped connection could not cut a half-done restore, its output written to `/root/142-second-night-c4.out` on the server. Result: `reset: baseline of 2026-12-18_045435, 127 record tables`; `pausing the EspoCRM daemon`; `truncated 0 post-baseline and 22 runtime table(s)`; `importing the golden record tables`; `restoring attachment files`; `rebuilding`; `date shift: 0 weeks: no date changed`; `daemon resumed`; `reset: complete` at 02:08:45. No `ERROR`.

**d3.** As the sheet expects: two administrators listed; one `would    create Admin` line naming the support administrator; the two `differs` lines (the technical person's regular account; `tester.admin@bma.test`); `Dry run: nothing changed. 1 change(s) to make`. The script exits with status 1 when a `differs` line prints; that is not a failure.

**d4.** `apply    create Admin` for the support administrator: type Admin, active, no team, no role, no password. The same two `differs` lines. `Done: 1 change(s), 2 differing, 0 failed.`

**d5.** `ok       Admin` for the support administrator, `exists … ; nothing made`; the same two `differs` lines; `Dry run: nothing to make; differences above are left as they are.`

**e1.** Twelve lines `exists (regular)`; no `would` line; `Nothing left: every listed sign-in exists and holds every listed team.` The administrator sign-in works after the restore.

**f3.** Exactly as the sheet expects: the three every-run lines; one `would set` line, `would set Halstead Print Works — Mentoring to Active (it reads Assigned)`; `engagement status: 17 of 18 as listed`; **twelve** `would move` lines, each from `2026-11-21 15:00:00` to `2026-12-31 15:00:00 (9 days ahead)`, for the twelve clients the sheet names; two `would re-date` lines (Bellweather Signage 24 days ago, Larkspur Provisions 9 days ago); `would stamp 8 mentor profile(s)`; 0 missing Partner and Sponsor Management Team; `created: nothing`.

**f4.** `APPLY`; `Halstead Print Works — Mentoring: set to Active (it read Assigned)`; twelve `next session moved from 2026-11-21 15:00:00 to 2026-12-31 15:00:00 (9 days ahead)` lines; the two `re-dated to` lines; `last assigned: 2 stamped, 6 already current`; `created: nothing`. No `STOPPED`.

**f5.** No `would set`, `would move` or `would re-date` line; `engagement status: 18 of 18 as listed`; twelve `next session 2026-12-31 15:00:00 — current`; two `assigned …d ago — current`; `created: nothing`.

Checkpoint (f): the `would set` line of f3 is Halstead Print Works' alone; f3 had 12 `would move` lines; f5 reads `engagement status: 18 of 18 as listed`.

**g1.** No `would` line; `0 change(s).`

**g2.** Four `would fill` lines, five of their fields not dates (above). **Stopped here.**

**Step h, release notes (not part of the sheet).** A read-only count of `central_release_note` and `central_publish_key` in the applications' database was tried through the deployed web part's console, to have the numbers before the emptying. The console printed nothing in about two minutes and was stopped. Nothing was read and nothing changed. Both tables are on the reset's kept list (`core/sandbox_reset.py`, `KEEP_TABLES`); the emptying of step h4 was never run.

## Census counts against the sheet

- Before the restore (a3): `User` made since the capture 0, against the sheet's 1 (explained above). `CIntakeSubmission` 6 made since.
- After the capture (l1): not run.

## Judgement calls

1. Step c4 was run a second time after a dropped SSH connection, with the server's log read first to prove the first attempt had not started. The second run was started with `nohup` on the server and its output read from a file, rather than held on the SSH connection. Same command, same flags.
2. Step a3's `User` made-since reading of 0 was taken as no stop, because the sheet stops only on more than 1 and the reason is clear from the restore log.
3. Step g2 was taken as a stop, by the sheet's own rule, although the cause is understood and step g7 allows for it.

## Resumed at step g3 (Doug's answer 142.14), stopped again at step g11

Doug, 12-21-26 21:19, answer 142.14, "a": go on past step g2, with the five non-date fields on Joe Mentor counted as expected. Resumed 04:31 UTC.

**Outcome: stopped at step g11, before step (h) and before any capture.** The containment check reads `1 blocking issue(s).`, and the sheet says to stop on 1 or more. The CRM holds everything through step g8; the 09:00 UTC restore still puts back the copy of 12-18-26.

**g11, the output:**

```
[ WARN ] Business Mentors Association: confirm at https://apps.businessmentorsassociation.org/setup → Email that Sandbox address domain reads bma.test. …
[  ok  ] 27 mentor profiles, 27 carrying a cbmEmail
[ FAIL ] tess.tester@mentorsassociation.org (Tess Tester) is NOT on @bma.test — it can send mail and raise calendar invites if somebody saves
1 blocking issue(s).
```

What it is: Tess Tester, the testers' own account, with a real mailbox. `SANDBOX-RESET.md` (*The baseline*) and `training/demo-records.md` both record Tess Tester's profile as part of the clean copy of 12-18-26, and the `CHANGELOG.md` records Doug's approval of it. So the copy just restored already held this finding, and tonight changed nothing about it. The sheet expected 0 because the first night's sheet (section 3.10) wrote its expectation before Tess Tester was added. **The question (ask):** go on past step g11, counting Tess Tester's address as expected in the new copy? If yes, the night resumes at step (h), about 50 minutes of work; start by 07:30 UTC.

**g3.** `APPLY`: 30 lines `fill` or `relate`, `profile photo already set`, `30 change(s).` No line beginning `!`.

**g4.** Two lines left, not 0:

```
  would fill Contact/Joe Mentor (1 of 22 fields differ: title)
  would fill CMentorProfile/Joe Mentor (1 of 18 fields differ: ethicsAgreementAcceptanceDateTime)
2 change(s).
```

The Contact `title` is one of the five fields in 142.14. **`ethicsAgreementAcceptanceDateTime` is a judgement call: I went on.** The script sets it to 700 days before the moment it runs, to the second (`deepen_showcase_records.py` line 407, `CRM_FMT`), so a dry run made at a later second can never match. The stored value was read back: `2025-01-21 04:31:39`, which is 700 days before the apply of step g3 (04:31:38 to 04:31:39). The field stored correctly.

**g5.** `0 change(s).`

**g6.** `summary example already on Fernwood Landscaping — Mentoring`; `thread 'Cash-flow forecast for the new oven' already ends with the client's message`.

**g7.** Joe Mentor: `6 field(s) to set (mentorTitle, mentorSummary, aboutMentor, areaOfExpertise, industryExperience, yearsOfExperience)`; Matt Mentor: `1 field(s) to set (areaOfExpertise)`; the other ten 0. All are fields that steps f4 and g3 wrote, as the sheet allows.

**g8.** Applied, the same twelve lines, no `! refused`. The dry run again: every one of the twelve reads `0 field(s) to set`. Joe Mentor's five fields, read back afterwards under the applications' key:

- `mentorTitle`: `Retired Operations Director, regional food manufacturer`
- `mentorSummary`: `Thirty years running plants and warehouses. I help small manufacturers and food businesses get control of cash, inventory and the daily schedule.`
- `aboutMentor`: begins `<p>I spent thirty years in operations, the last twelve as operations director for a regional food manufacturer with three plants and about 400 people. …`
- `industryExperience`: `Manufacturing & Industrial`, `Hospitality, Restaurants & Food Service`, `Transportation and Logistics`
- Contact `title`: empty (null). The Contact has no company (`accountId` null), so the CRM does not store a title.

The four profile fields are the directory seeder's text (`scripts/sandbox/seed_mentor_directory.py`, lines 69 to 87).

**g9.** `total: 0 record(s)`.

**g10.** `TOTAL fields 197/211, relationships 84/125`, the same as on the copy of 12-18-26.

**g11.** `1 blocking issue(s).` **Stopped here.**

**g12** (read only, run with the others): `to create` 0 in every row; 139 entries; `Errors: 0.`

Judgement calls in this part: going on past step g4 for the ethics acceptance time, after reading the stored value back; stopping at step g11 although the finding was already in the copy of 12-18-26.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-21-26 23:33 | Claude (Claude Code, helper 142-association-baseline) | Resumed at step g3 under 142.14; steps g3 to g12 recorded; stopped at step g11 (Tess Tester's real mailbox, already in the copy of 12-18-26); the g4 judgement call on the ethics acceptance time. |
| 0.1 | 12-21-26 21:16 | Claude (Claude Code, helper 142-association-baseline) | The night's report: steps a3 to g2 run, stopped at g2 (non-date fields in the deepen dry run, an "ask"); no capture; the restore of step c4 retried after a dropped SSH connection. |
