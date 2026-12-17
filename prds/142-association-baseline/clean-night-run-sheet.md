# 142 — the clean night: run sheet for task 5

Last Updated: 12-17-26 17:33 · Revision 0.5 — change log at the end.

Topic 142-association-baseline, task 4 (`run-sheet`). Plan: `prds/142-association-baseline-plan.md`, section 8, tasks 4 and 5.

**This run sheet cannot be followed yet.** Revision 0.2 gave a command to the steps that had none: (a), (d), (i) and (j); those commands were released in version 0.498.0. Revision 0.3 adds repairs R6 and R7 and writes in Doug's rulings of 12-16-26. Repairs R6 and R7 are on the branch `feat/142-association-baseline-training-scripts`; they are not released, and nothing in revision 0.3 has been run against the Association. Still open, each named where it bites:

- Repairs R6 and R7 are released in version 0.499.0 (read from `CHANGELOG.md`). Whether the Association runs that release on the evening is read from its health address before step (c); it was not read for revision 0.4.
- The hand steps (e6, (h), the screen parts of i1, i6 and i7, k1 to k4, m3, m4, m7 and m15) are written out in full in `prds/142-association-baseline/clean-night-hand-steps.md`, the source of their runbook page. They were written from the code, not checked on screen; each control that could not be read from the code is marked "not verified" there. The coordinator checks them against the pages before the evening.
- Section 7, item 12 is decided (revision 0.4): phases A to C of the stamp clean-up are run before the capture, with no new code (step k1). Established 12-17-26 from the code: the clean-up runs at once when the worker starts, and only `delivery-worker` can be restarted (step k1d). Still not established: whether the Association's worker holds the provisioning administrator sign-in, without which phase D joins no one to a manager team; step k1f reads its `joined:` list on the evening.

**Nothing was changed to write it.** Every command in section 3 was run without `--apply`, after its source was read to confirm that every write sits behind `--apply`. No command was run on the customer relationship management system (CRM) server, and none in the applications' container.

Words used here. "The Association" is the Business Mentors Association, whose system is the test system. "The capture" is the current baseline, captured 12-08-26 02:46:17 UTC. "The administrator sign-in" is the CRM administrator account `crm.config`, whose password is in the credential file `~/.config/cbm-bma/bma.env`. "The applications' key" is the application programming interface (API) key of the API user `customapps`, which the applications use for the CRM, in the same file. "Read" means read from the Association's CRM on 12-16-26 between 22:40 and 22:50 UTC. "Inferred" means reasoned from what was read and not checked.

## 1. Before you start

1. Tasks 1, 2 and 3 are released, and the Association's applications run that release.
2. The repairs of section 5 are released, and this run sheet is revised to match anything still open in section 7.
3. Doug has reviewed the leave-alone list `prds/142-association-baseline/date-shift-columns.md`.
4. The setting "Hold the nightly reset through" is empty on the Association's System Settings page. After task 2 the reset script asks the application for a hold before it restores, and a hold makes step (c) do nothing.
5. Nobody else is using the Association's applications that evening. Chapter demonstrations read the same CRM.
6. **No push to `main` from step (e) to the end of step (k).** A push redeploys the Association's worker, and every new worker runs the stamp and team clean-up at once on start (`worker.py` lines 401 and 987), which would run it at a point this sheet does not plan. The coordinator holds every release for the evening.
7. The folder `~/Dropbox/Projects/cbm-client-intake` on Doug's desktop computer (host name doug-System-Product-Name) holds the released code. The line below, typed in that folder, shows the release's commit.

```
git log -1 --oneline
```

## 2. What the restore of step (c) does to the sign-ins and their teams

### 2.1 Team memberships held today by every sign-in (read, as the administrator)

Twenty-two sign-ins answered, all active. The system user and one deleted row are not in the list.

- `admin`, administrator: no team.
- `bma.provision`, administrator: no team.
- `crm.config`, administrator: no team.
- `customapps`, API user: no team; role CustomAppAPIRole.
- `traininghelp`, API user: no team; role Training Help Read Role.
- Doug's own sign-in: Mentor Team, Marketing Admin Team.
- Joe Mentor: Mentor Team, Partner Manager Team.
- Matt Mentor: Mentor Team.
- Tony Tiger: Mentor Team.
- Wally Walrus: Mentor Team.
- Tom Gold: Mentor Team.
- Jim Beem: Mentor Team.
- Tommy Tranell: Mentor Team.
- Kitty Cat: Client Administration Team, Mentor Team.
- Partner Manager: Partner Management Team, Mentor Team, Partner Manager Team.
- Sally Sponsor: Sponsor Management Team.
- Mentor Admin: Mentor Administration Team, Mentor Team.
- Mark Marketing: Marketing Admin Team, Analytics Admin Team.
- Angela Fournier: Mentor Team.
- Beatrice Nolan: Mentor Team.
- `pwtest.stop2` (Password Test): no team. Made after the capture.
- Mia Membertest's sign-in: Mentor Team. Made after the capture.

No sign-in holds a role directly, except the two API users.

Twelve teams exist. Four have no member: Data Integrity Team, System Administration Team, System Management Team and **Sponsor Manager Team**. Partner Manager Team and Sponsor Manager Team were made 12-09-26, after the capture. Each still holds its role (Partner Manager Own Role, Sponsor Manager Own Role). Teams and their roles are kept by a restore.

### 2.2 Which memberships the restore removes, and what remakes each

The restore puts back the membership table as it was at the capture. The source of each line is the CRM's action log (read) and the creation dates (read).

1. **Mark Marketing leaves Analytics Admin Team.** Added 12-09-26 09:02 UTC in User Administration. `training/CLAUDE.md` names him as the Association's member of that team, so the membership is wanted (inferred). **Since repair R6** `scripts/sandbox/training_logins.py` lists Mark Marketing with Marketing Admin Team and Analytics Admin Team, and adds a listed team that an existing training sign-in lacks. Step (e).
2. **Doug's own sign-in leaves Marketing Admin Team.** Added 12-13-26 07:05 UTC in User Administration. No script remakes it: Doug's sign-in is not a training sign-in. The baseline keeps it, by a screen step in step (e).
3. **Joe Mentor leaves Partner Manager Team.** Joined 12-14-26 01:08 UTC, when he was named a manager. Topic 111's team.
4. **Partner Manager leaves Partner Manager Team.** Joined 12-14-26 01:08 UTC. Topic 111's team.
5. **Mia Membertest's sign-in and `pwtest.stop2` are removed whole**, with Mia Membertest's place in the Mentor Team. Wanted: both are test sign-ins (plan, fact 24).
6. Matt Mentor joined Partner Manager Team and left it twice on 12-14-26. Net nothing; the restore changes nothing for him.

Every other membership in 2.1 predates the capture and is put back unchanged (inferred from the dates: the twelve training sign-ins and their teams were last changed 12-06-26).

**Topic 111's manager teams, and why this is a repair.** Who belongs in the two teams follows from who manages a partner or funder. Read today: Partner Manager manages seven partners, Joe Mentor one (Maple Ridge Enterprise Center) and is an additional manager on one more; Sally Sponsor manages five funders, Joe Mentor one (Cedarcrest Charitable Fund) and is an additional manager on one more. By topic 111's rule Sally Sponsor and Joe Mentor belong in Sponsor Manager Team. **The team is empty.** The only joins in the action log were made by a person naming a manager on a screen, never by the nightly clean-up. So the nightly clean-up does not put a manager in the team on this system (the empty team and the log rows are read). The cause, read from the code for revision 0.2: a team membership is written only by the provisioning administrator sign-in (`sessions/manager_access.py`, `Reach.set_team`), which a process holds only when its environment has `ESPO_PROVISION_USERNAME` and `ESPO_PROVISION_PASSWORD` (`core/admin_client.py`). Without them the clean-up still stamps each manager on the records, under the applications' key, and records "team membership needs the provisioning administrator sign-in" as an error for each manager. The root `CLAUDE.md` says that sign-in is on the web component only; the clean-up runs in the worker. Whether the Association's worker holds those two values was not read. Nothing that exists today remakes memberships 3 and 4 after a restore, and nothing has ever made Sally Sponsor's. **Doug ruled 12-16-26 that the Sponsor Manager Team and the Partner Manager Team belong to open item 111's unfinished feature and are not part of this evening; the new baseline holds them as the restore leaves them.**

**The restore also reverts the sign-ins themselves.** Doug's own sign-in, Joe Mentor's, Matt Mentor's, Partner Manager's and Mark Marketing's were changed after the capture (read: their change dates). Each returns to its state at the capture, password included. After step (c) Doug signs in with the password he had on 12-08-26 at 02:46 UTC. The administrator sign-in `crm.config` and both API users are unchanged since 12-06-26 (read), so the scripts and the applications keep working.

## 3. The dry runs of 12-16-26: every command, and what it printed

Each was run from the worktree `~/work/142-association-baseline-run-sheet`, one at a time, in this order. Every one named `https://crm.businessmentorsassociation.org` as the CRM it addressed. Lines are trimmed to what matters.

**The state after step (c) will differ from today's.** Where it will, the difference is named under "On the evening".

### 3.1 `training_logins.py` — the twelve training sign-ins

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

Printed: twelve lines ending `exists (regular)`, one for each of `joe.mentor`, `matt.mentor`, `tony.tiger`, `wally.walrus`, `tom.gold`, `jim.beem`, `tommy.tranell`, `kitty.cat`, `partner.manager`, `sally.sponsor`, `mentor.admin`, `mark.marketing`, all at `bma.test`. Then `Dry run. Re-run with --apply to create.`

What it would add: nothing. On the evening: no sign-in to create (all twelve predate the capture). It runs as the administrator, so it is also the proof that the administrator sign-in still works after the restore.

**Since repair R6** (not run on the Association): after each `exists` line it reads that sign-in's own record and names, one per line, each listed team the sign-in lacks: `would add <sign-in> to <team>`. When every listed team is held it prints `Nothing left: every listed sign-in exists and holds every listed team.` Its last line now reads `Dry run. Re-run with --apply to create the sign-ins and add the teams.` On the evening, after the restore, the one addition is `would add mark.marketing@bma.test to Analytics Admin Team` (inferred from section 2.2). An apply writes only the sign-in's teams, as its current teams plus the missing ones: it never removes a team and never changes a password, a name or a role, and it never reads for change a sign-in that is not in its list (proven against a fake).

### 3.2 `seed_training_data.py` — mentors, clients, sessions, partners, funders

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Printed:

```
  would complete Joe Mentor (15 fields, Contact stamp)
  would complete Matt Mentor (15 fields, Contact stamp)
  would top up 21 more mentor profile(s)
  would re-date Bellweather Signage to 24 days ago (2026-11-22 22:41:08)
  would re-date Larkspur Provisions to 9 days ago (2026-12-07 22:41:08)
  would stamp 8 mentor profile(s) with their last assignment date
  CPartnerProfile: 8 records, 0 missing Partner Management Team
  CSponsorProfile: 6 records, 0 missing Sponsor Management Team
  created: nothing
  reused:  {'Account': 32, 'CClientProfile': 18, 'CEngagement': 18, 'CMentorProfile': 26, 'CPartnerProfile': 8, 'CSession': 77, 'CSponsorProfile': 6, 'Contact': 58}
```

What it would add: no record. It would move the two "assigned in the last 30 days" clients to 24 and 9 days before the day it runs, and write each of 8 mentors' last assignment date. The three "would complete" and "would top up" lines print on every dry run; they are not differences (read from the source). It runs under the applications' key.

On the evening: `created: nothing` is expected again (inferred: none of the test records carries a seeded name). After `--apply`, a second dry run on the same day reads `assigned 24d ago (…) — current` and `assigned 9d ago (…) — current` for the two clients.

### 3.3 `enrich_training_data.py` — threads, partner and funder meetings, gifts, events, presenters, referrals, Ambassador reports

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Printed, 24 lines:

```
  would thread on Brightline Bakehouse — Mentoring already complete (5 messages)
  would thread on Cuyahoga Small Business Alliance already complete (4 messages)
  would thread on Harrowgate Family Trust already complete (3 messages)
  would partner already has 4 sessions
  would funder already has 4 sessions
  would add presenter Joe Mentor to Hiring Your First Employee
  would add presenter Terrence Boyd to Hiring Your First Employee
  would set showPresenterBios on Hiring Your First Employee
  would add presenter Matt Mentor to Pricing for Profit
  would set showPresenterBios on Pricing for Profit
  would add presenter Lena Okafor (guest) to Marketing on a Shoestring
  would set showPresenterBios on Marketing on a Shoestring
  would note on Brightline Bakehouse — Mentoring
  (four more "would note on" lines: Copperkettle Brewing, Halstead Print Works, Nightjar Studios, Whitmore Automotive)
  would credit Ashgrove Cabinetry — Mentoring to Cuyahoga Small Business Alliance
  would credit Riverbend Cycles — Mentoring to Cuyahoga Small Business Alliance
  would credit Salt & Sable Catering — Mentoring to Northgate Chamber of Commerce
  would add ambassador report AMB-SEED0001: Liked or shared a post
  would add ambassador report AMB-SEED0002: Made a community introduction
  would add ambassador report AMB-SEED0003: Represented us at an event
  would add referred contact Rita Referral and report AMB-SEED0004
24 change(s).
```

What it would add: four event presenters (the plan's census says five; the dry run names four); the "show presenter biographies" tick on three events; three partner referral credits; four Ambassador reports, one Ambassador Contact session, the contact Rita Referral and the company Lakeview Florist. The CRM holds no presenter and no Ambassador report today (read: 0 and 0).

**It could not add the presenters.** It ran under the applications' key, and that key's role may not create a presenter (read: CustomAppAPIRole, `CEventPresenter`, create `no`). The script reported the refusal and went on, and after the refusal it also skipped the biographies tick.

**Since repair R7** (not run on the Association) the script makes the four presenters, the guest presenter's contact and the three biography ticks with the administrator sign-in that `scripts/run_with_admin.py` places in its environment. Every other write stays under the applications' key. No role changes. The administrator sign-in must be for the same CRM and an administrator, or the script refuses before it signs in. Without that sign-in in the environment, the dry run prints one line beginning `! the event presenters and their biography ticks need the CRM administrator sign-in` and ending `run this script through scripts/run_with_admin.py`, and still lists the presenters and ticks as `would` lines. An apply without it prints the same line, prints `skipped:` before each presenter and tick, writes everything else, and ends `NOT DONE: 7 piece(s) of presenter work were skipped.` with the same words and exit code 3. Every command in this run sheet goes through `scripts/run_with_admin.py`, so on the evening the administrator sign-in is there.

**Its count never reaches zero.** The five "note on" lines and the three "credit" lines print on every run, and each "already" line is counted as a change (read from the source). With everything loaded the dry run read `17 change(s)`.

**Since repair R8** the dry run compares before it reports. A line beginning `would` is a change an apply would make, and the count counts those lines only. What is already there is printed without `would` and is not counted. The five notes and three credits are compared with the record first. On a complete system it reads `0 change(s).` (proven against a fake; not run on the Association). An apply is unchanged: it writes every note and credit again.

### 3.4 `deepen_showcase_records.py` — every field of the showcase records

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Printed: 30 lines beginning "would fill" or "would relate", then `profile photo already set` and `30 change(s).` Revision 0.1 gave them as 17 and 13. The source has 14 fills and up to 16 relates, the same 30 (read from the source for revision 0.2; the output of 12-16-26 was not read again).

What it would add: nothing that could be read from that output. Every line printed whether or not the record already held the value, so `30 change(s)` was the answer on a complete system too.

**Since repair R8** the dry run reads each record and each relationship, and prints a line only where they differ from what an apply would write, naming the fields. On a complete system it reads `0 change(s).` (proven against a fake; not run on the Association). An apply is unchanged: it writes every field and relationship again. `--apply` writes every field again, and sets the showcase records' "last contacted" dates relative to the day it runs. The measure of this script's work is the audit in 3.9. It runs under the applications' key.

### 3.5 `seed_outreach_data.py` — leads, the six demo campaigns, touches, referring partners, additional managers

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_outreach_data.py --env-file ~/.config/cbm-bma/bma.env
```

Printed: `0 change(s).`

What it would add: nothing. It runs as the administrator. On the evening: `0 change(s).` is expected (inferred: the leads and campaigns are from 11-12-26 and untouched since).

### 3.6 `home_needs_examples.py` — the two home page Reminders examples

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env
```

Printed:

```
  would add a Completed session 'Home page check — meeting summary' with a meeting summary to Fernwood Landscaping — Mentoring
  would add the client's reply to 'Cash-flow forecast for the new oven' on Brightline Bakehouse — Mentoring
```

What it would add: one session and one inbound message, both dated three days before the day it runs. After `--apply` a dry run reads `summary example already on …` and `thread … already ends with the client's message`. It runs under the applications' key.

### 3.7 `seed_mentor_directory.py` — the website's twelve mentor profiles

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env
```

Printed: twelve lines, each `0 field(s) to set`, for Joe Mentor, Matt Mentor, Marta Delgado, Ray Okonkwo, Priya Raman, Gordon Whitfield, Nina Barsotti, Curtis Boyle, Helena Vance, Dmitri Sokolov, Angela Fournier and Beatrice Nolan.

What it would add: nothing. On the evening it runs **after** 3.2 and 3.4, because both write Joe Mentor's and Matt Mentor's profiles again; a field one of them changed shows here as a field to set.

### 3.8 `move_sandbox_domain.py` — the move to `bma.test`

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/move_sandbox_domain.py --env-file ~/.config/cbm-bma/bma.env
```

Printed: `total: 0 record(s)`. What it would add: nothing. It runs as the administrator. On the evening: 0 is expected (the move was made before the capture).

### 3.9 `audit_showcase_records.py` — read-only; it has no `--apply`

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/audit_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Printed, for the eight showcase records: `TOTAL fields 197/211, relationships 76/125`.

The 14 empty fields: Client Preferences on Joe Mentor's profile; entry stage, funnel stage and lead code on the two showcase contacts and the stages on the company; close date on the engagement; evaluation profile, its date and Go To Market Date on the client profile; funder status on Harrowgate Family Trust. The empty relationships are the newer features: presenters, leads and campaigns, partner associations, business evaluations, action items, survey responses, Ambassador activity, referrals, assignment declines. After step (g) the Ambassador and referral relationships should fill; the presenter ones only once repair R7 is done.

### 3.10 `check_containment.py` — read-only; it has no `--apply`

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/check_containment.py --env-file ~/.config/cbm-bma/bma.env
```

Printed:

```
[ WARN ] Business Mentors Association: confirm at https://apps.businessmentorsassociation.org/setup → Email that Sandbox address domain reads bma.test. …
[  ok  ] 27 mentor profiles, 27 carrying a cbmEmail
[ FAIL ] (Mia Membertest's chapter address) is NOT on @bma.test — it can send mail and raise calendar invites if somebody saves
1 blocking issue(s).
```

On the evening: `26 mentor profiles` and `0 blocking issue(s).` are expected, because the restore removes Mia Membertest's profile (inferred). The warning line prints every time; it is a reminder, not a finding.

### 3.11 `convert_contact_details.py` — the contact details

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

Printed:

```
User: crm.config (type=admin)
Mode: DRY RUN - nothing will change
                                                    in the CRM  entries now  to create
Email addresses                                             68           68          0
Phone numbers                                                7            7          0
Postal addresses                                             4            4          0
Companies (links, active and inactive)                      36           36          0
Record contacts (partners, funders, engagements)            34           34          0
Total                                                      149          149          0
Contacts read: 66. Partner, funder and engagement records read: 34.
Errors: 0.
```

What it would add today: nothing. On the evening, after step (c), the table is empty and the five test contacts are gone. Expected: `entries now` 0 in every row, `Contacts read: 61`, and a total to create near 133 (inferred: 149, less the 14 entries of the test contacts, less the 2 from the check on Bev Ahmadi). Doug reviews the number the dry run prints before `--apply`.

### 3.12 `migrate_contact_detail_roles.py` — the applications' right to the contact details

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_contact_detail_roles.py
```

Printed: four `SKIPPED (already correct)` lines: create `yes`, read `all`, edit `all`, delete `all`. What it would add: nothing. Roles are kept by a restore, so the evening does not need this script.

### 3.13 Read-only reads made for this run sheet

Three small scripts, kept outside the repository in `/tmp/claude-1000/s/917758733025/scratchpad/142rs/` (`team_read.py`, `team_read2.py`, `role_read.py`), were run through the same launcher. Each issues GET requests only and refuses any CRM but the Association's. They read: the teams, their roles and members; every sign-in's teams and roles; the action log rows after the capture that record a team change; each partner's and funder's managers; the email templates' names and dates; five record counts; and seven lines of the applications' role. Results used above and below:

- Email templates: 13. Two are newer than the capture: "XX Practice" (12-09-26 06:27 UTC) and "EventCancelled" (12-09-26 17:18 UTC).
- Intake receipts: 53. Contact details: 149. Event presenters: 0. Ambassador reports: 0. Assignment declines: 0.
- The applications' role on intake receipts: create, read, edit, **delete `all`**.
- The applications' role on email templates: create, read, edit; **delete `no`**.
- The applications' role on event presenters: **create `no`**.

## 4. Answers to the plan's checks for task 4

1. **Team memberships, what the restore removes, what remakes each:** section 2.
2. **What each training script would add:** sections 3.1 to 3.12.
3. **Which script deletes the email template "XX Practice":** none fits. `scripts/sandbox/purge_crm_records.py` was read first. It refuses every CRM whose address does not hold `crm-test`; it takes no credential file; it does not know email templates; it deletes every record of a type, never one by name; and it runs under the applications' key, which may not delete an email template here. Since repair R1: `scripts/sandbox/delete_practice_email_template.py`, step (d).
4. **Which script deletes every intake receipt:** `scripts/sandbox/purge_crm_records.py --only CIntakeSubmission` is the right logic, and the applications' key may delete a receipt here. The script refused the Association and took no credential file. Since repair R2 it accepts the Association for intake receipts only, with `--env-file`; step (j).
5. **How the nightly clean-up's stamps are settled before the capture (surprise 4 of the census):** by running the clean-up before the capture, then running it again and seeing it change nothing. A baseline captured that way is one the first night's clean-up leaves alone. Today only part of the clean-up can be run on demand. Step (k) and repair R3.
6. **Scripts that cannot do their part:** section 5.

## 5. Repairs: what is built, and what waits for a decision

**Built**, on the branch `feat/142-association-baseline-repairs`. Each is proven against fakes in tests. None was run against a live system. Each must be released before the evening.

- **R1. Built.** `scripts/sandbox/delete_practice_email_template.py` deletes the one email template named exactly "XX Practice". It runs as the administrator through `scripts/run_with_admin.py`, is a dry run without `--apply`, refuses every CRM that is not a training system before any sign-in, refuses when two templates carry the name, and finds nothing to do on a second run. Step (d).
- **R2. Built.** `scripts/sandbox/purge_crm_records.py` accepts a CRM that `core.sandbox_reset.is_sandbox` accepts, and takes `--env-file`. On any sandbox but crm-test it refuses to run without `--only`, and refuses every record type but `CIntakeSubmission`. On crm-test its requests, its output and its exit code are what they were, compared in a test with a recording made before the change. Step (j).
- **R4. Built.** `python -m core.sandbox_reset` runs `reset_app_tables` on demand. It is a dry run without `--apply`, prints each table's row count, and never prints the database's address. **The guard is unchanged**: an apply needs a sandbox CRM and the arming switch `SANDBOX_NIGHTLY_RESET`. The switch is armed only in task 6, so the apply of step (i) is refused as things stand. Section 7, item 10.
- **R5. Built.** `scripts/sandbox/census_read.py` is the census script of 12-16-26, in the repository. It issues GET requests only, under the applications' key. It writes its copy to a folder that must be outside the repository, and prints counts, never a record. The original held no credential and no person's address in its source; it wrote its copy beside itself, which the new script refuses. Steps (a) and (l).
- **R8. Built.** The dry runs of `enrich_training_data.py` and `deepen_showcase_records.py` compare before they report (sections 3.3 and 3.4). What an apply writes is unchanged, compared in tests with recordings made before the change.

**Built**, on the branch `feat/142-association-baseline-training-scripts`, after Doug's rulings of 12-16-26 (ruling AB6: the new baseline holds everything the training scripts make). Each is proven against fakes in tests. Neither was run against a live system. Each must be released before the evening.

- **R6. Built.** `scripts/sandbox/training_logins.py` lists Mark Marketing with Analytics Admin Team, and for a listed sign-in that exists it adds each listed team the sign-in lacks. It never removes a team, never changes anything else about an existing sign-in, and never reads for change a sign-in outside its list. The dry run names each addition, one per line. Section 3.1, step (e).
- **R7. Built.** `scripts/sandbox/enrich_training_data.py` makes the presenters and the biography ticks as the administrator, and everything else under the applications' key. Section 3.3, step (g).

**Settled without a build.** The manager teams of R3: Doug ruled 12-16-26 that the Sponsor Manager Team and the Partner Manager Team belong to open item 111's unfinished feature and are not part of this evening; the new baseline holds them as the restore leaves them.

**Still open.**

- **R3. The whole nightly stamp clean-up on demand. Settled 12-17-26 without a build** (section 7, item 12): phases A and B from Operations, phase C by restarting the worker, step k1. The rest of this item is kept as it was written. The manager teams are no longer part of it for this evening (above). `assignments.stamps.run_stamp_reconciliation` has four phases. Phase A puts each mentor's sign-in on the mentor's own contact. Phase B puts each engagement's mentors on the engagement, its contacts, its client profile and its company. Phase C puts the domain team on each partner and funder, its company and its contacts. Phase D (topic 111, `sessions.manager_access.run_reconciliation`) puts each partner's and funder's managers on its records and in the manager team. Phases A, B and C, and the stamps of phase D, need only the applications' key. The team memberships of phase D need the provisioning administrator sign-in (section 2.2). The Operations job *Assignment-stamp audit and heal* runs phases A and B. The clean-up has no dry run: it writes as it reads. Section 7, item 12.
**The date shift's options**, read from the released script `scripts/sandbox/reset_crm_sandbox.py`: `--shift-dates` turns the shift on for `reset`; `--shift-weeks N` forces N whole weeks and needs `--shift-dates`. Step (m).

## 6. The evening: steps (a) to (m)

Every lettered step needs Doug's go in words before its first command that changes anything. A dry run needs no go. A command may be typed by Doug or run by a session on his go; either way it is the command below, unchanged.

Every terminal step is on Doug's desktop computer (host name doug-System-Product-Name), in a terminal whose prompt ends in `cbm-client-intake$`. Each lettered step opens with the same two steps, so that any of them can be started cold.

### (a) Save a read-only copy of everything made since the capture

Needs Doug's go: no. It changes nothing on the Association's system.

**a1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**a2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder every later command runs in.

**a3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow about ten minutes.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/142-census-private/evening-before --since "2026-12-08 02:46:17"
```

Expected: `Business Mentors Association: https://crm.businessmentorsassociation.org`; a line beginning `READ ONLY:`; a line naming the folder the copy goes to. Then one line for each record type, with four columns: `record type`, `total`, `made since`, `changed since`, and a note where the CRM refused the type. The last line reads `N record type(s) read; M refused or failed (named above).` In the column `made since`, from the census of 12-16-26: `CIntakeSubmission` 13, `Contact` 5, `Account` 2, `CEngagement` 2, `CClientProfile` 2, the lead record type 2, `CEvent` 1, `CEventRegistration` 2, `CMentorProfile` 1, `User` 2. If a line begins `REFUSING`, stop and tell me exactly what you see. What it does: reads every record the applications' key may read and saves a copy in `~/work/142-census-private/evening-before`, outside the repository, because the copy names real people. It issues read requests only and changes nothing on the Association's system. It prints counts and no record.

Not established: whether a copy under the applications' key is enough. That key is refused attachments and documents (census, section 0), so a file attached to a test record is not in the copy. Section 7, item 4.

### (b) Install the new reset script on the Association's CRM server

Needs Doug's go: yes. It replaces one file on the CRM server.

**b1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**b2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder that holds the released script.

**b3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cp -p /usr/local/sbin/reset_crm_sandbox.py /usr/local/sbin/reset_crm_sandbox.py.before-142'
```

Expected: no output. If not, stop and paste the last lines shown. What it does: keeps the installed script beside the new one, on the Association's CRM server (104.131.180.52). **This step changes the server:** it adds one file. Undo: delete that file.

**b4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
scp -i ~/.ssh/crm-bma scripts/sandbox/reset_crm_sandbox.py root@104.131.180.52:/usr/local/sbin/reset_crm_sandbox.py
```

Expected: one line naming `reset_crm_sandbox.py` and `100%`. If not, stop and paste the last lines shown. What it does: installs the released script. **This step changes the server.** Undo: on the server, copy `/usr/local/sbin/reset_crm_sandbox.py.before-142` back over it.

**b5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
sha256sum scripts/sandbox/reset_crm_sandbox.py
```

Expected: one line of 64 characters and the file's name. If not, stop and tell me exactly what you see. What it does: prints the released script's fingerprint.

**b6.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'sha256sum /usr/local/sbin/reset_crm_sandbox.py'
```

Expected: the same 64 characters as the step before. If not, stop and tell me both lines. What it does: proves the installed script is the released one.

**b7.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py status'
```

Expected: a line holding `status: golden baseline captured 2026-12-08`; the line `status: hold sentinel absent`; and the line `status: the application's hold: no hold in force`. If the last line ends `— resets are paused`, a hold is set or the application did not answer: stop and paste the last lines shown. What it does: reads the baseline's date and asks the application for the hold, at the address in the script's fixed list `HEALTH_URLS` (`https://apps.businessmentorsassociation.org/healthz`). It changes nothing but the server's log.

The ssh form (the key `~/.ssh/crm-bma`, the user `root`) is taken from `SANDBOX-RESET.md` and was not run for this run sheet. Read 12-16-26 by the server helper: the script installed today has the fingerprint beginning `11ea44e62a30`.

### (c) Restore the CRM to the 12-08-26 baseline

Needs Doug's go: yes. **This step cannot be undone.** It removes every record and sign-in made since 12-08-26 02:46 UTC and puts every older record back as it was. The copy of step (a) is the only trace of what is removed.

**c1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**c2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**c3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset'
```

Expected, as read by the server helper on 12-16-26: `reset: baseline of 2026-12-08…, 125 record tables` and `2 table(s) newer than the baseline will be truncated: c_assignment_decline, c_contact_detail`. Then `reset: the application's hold: no hold in force` and `reset: DRY RUN — nothing changed. Re-run with --apply.` No line about tables "no longer live". If a third table is named, or the line `reset: with --apply this run would do NOTHING, because of the hold line above.` appears, stop and paste the lines. What it does: the dry run; it says what the restore would do and changes nothing.

**c4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow several minutes.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply'
```

Expected: lines beginning `reset:`, among them `pausing the EspoCRM daemon`, `truncated 2 post-baseline and 22 runtime table(s)` and `importing the golden record tables`, and no `ERROR`. The lines are read from the released script's source; task 3 adds lines for the date shift. If the line `reset: HELD by the application. Nothing done.` appears, the setting "Hold the nightly reset through" is set and nothing was restored: stop and tell me. If a line beginning `reset: SKIPPED` appears, the application did not answer and nothing was restored: stop and paste the last lines shown. If the word `ERROR` appears, stop and paste the last lines shown. What it does: restores the record tables and the uploaded files, empties the two newer tables, and rebuilds the CRM. **Cannot be undone.**

**c5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `Business Mentors Association: https://crm.businessmentorsassociation.org`, twelve lines ending `exists (regular)`, one line `would add mark.marketing@bma.test to Analytics Admin Team`, and `Dry run. Re-run with --apply to create the sign-ins and add the teams.` If a line reads `login rejected`, or a line begins `would create`, stop and tell me exactly what you see. What it does: proves the administrator sign-in works after the restore and the twelve training sign-ins are there. It changes nothing.

What step (c) leaves, all inferred from the lists and counts read: no contact detail; 40 intake receipts, and within the hour up to 13 more, which the applications make again from their own rows (plan, fact 23) until step (i); no sign-in for Mia Membertest or `pwtest.stop2`; the memberships of section 2.2 gone; the email templates "XX Practice" and "EventCancelled" still there.

### (d) Delete the email template "XX Practice"

Needs Doug's go: yes, before step d4. The deletion has no undo by script; the template was a practice copy. The deleted row is erased in step (l).

**d1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**d2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**d3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/delete_practice_email_template.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `Business Mentors Association: https://crm.businessmentorsassociation.org`; `DRY RUN: nothing will be deleted`; one line beginning `found: "XX Practice", id` and holding `made 2026-12-09 06:27`; then `DRY RUN: would delete the email template "XX Practice"` ending `Nothing changed. Re-run with --apply.` If two `found:` lines print, or a line begins `REFUSING`, stop and paste the output. What it does: the dry run; it names the one record it would delete and changes nothing.

**d4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/delete_practice_email_template.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: `APPLY: one record will be deleted`; the same `found:` line; then a line beginning `Deleted the email template "XX Practice"`. If a line begins `!` or `STOPPED:`, stop and paste the output. What it does: deletes that one email template. **This step changes the CRM and cannot be undone by script.**

**d5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/delete_practice_email_template.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `No email template named "XX Practice". Nothing to do.` If a `found:` line prints, stop and paste the output. What it does: proves the template is gone. It changes nothing. Twelve email templates remain.

### (e) Remake the team memberships

Needs Doug's go: yes, before step e4 and before step e6.

Two memberships. Mark Marketing's place in Analytics Admin Team is made by `training_logins.py` (repair R6). Doug's own sign-in's place in Marketing Admin Team, which he holds today, is a screen step. Doug ruled 12-16-26 that the Sponsor Manager Team and the Partner Manager Team belong to open item 111's unfinished feature and are not part of this evening; the new baseline holds them as the restore leaves them.

**e1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**e2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**e3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `Business Mentors Association: https://crm.businessmentorsassociation.org`; twelve lines ending `exists (regular)`; one line `would add mark.marketing@bma.test to Analytics Admin Team`; then `Dry run. Re-run with --apply to create the sign-ins and add the teams.` If a line begins `would create`, any other `would add` line appears, or a line begins `!`, stop and paste the output. What it does: the dry run; it names each team it would add and changes nothing.

**e4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: the twelve `exists (regular)` lines and one line `add mark.marketing@bma.test to Analytics Admin Team`, with no `Dry run` line. If a line begins `!` or `create`, stop and paste the output. What it does: adds Analytics Admin Team to Mark Marketing's sign-in. It writes only that sign-in's teams, as Marketing Admin Team and Analytics Admin Team; it removes no team and changes no password, name or role. **This step changes the CRM.** Undo: remove the team from Mark Marketing in User Administration.

**e5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: the twelve `exists (regular)` lines, no line beginning `would`, and `Nothing left: every listed sign-in exists and holds every listed team.` If a `would` line remains, stop and paste the output. What it does: proves every training sign-in holds its listed teams. It changes nothing.

**e6.** Doug's own sign-in keeps Marketing Admin Team, which he holds today and the restore removes. Where: the Association's applications, `https://apps.businessmentorsassociation.org/`, User Administration, the row for Doug's own sign-in, its teams. Action: add the team below and save.

```
Marketing Admin Team
```

Expected: the sign-in's teams read Mentor Team and Marketing Admin Team. **This step changes the CRM.** Undo: remove the team in the same place. The screen's exact steps, the administrator sign-in to use (section 7, item 6) and the names of the controls were not checked on screen for this run sheet; **the coordinator completes this step** against the page before the evening.

### (f) Make the contact details again

Needs Doug's go: yes, after he has read the dry run's numbers.

**f1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**f2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**f3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow about one minute.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

Expected: `Mode: DRY RUN - nothing will change`; the column `entries now` reads 0 in every row; `Contacts read: 61`; the total `to create` is near 133; `Errors: 0.` If `entries now` is not 0, or errors are listed, stop and paste the table. What it does: says what the conversion would create. It changes nothing.

**f4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py --apply
```

Expected: `Mode: APPLY`, the last column headed `created` with the total of step f3, `Errors: 0.`, and `Applied. Run the dry run again: it should plan to create nothing.` If errors are listed, stop and paste them. What it does: creates one contact detail entry for every email, phone, postal address and company a contact holds, and for every contact of a partner, funder or engagement. **This step changes the CRM.** It changes no contact. Undo: the restore of step (c) empties the table again; there is no other undo.

**f5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

Expected: the column `to create` reads 0 in every row. If not, stop and paste the table. What it does: proves the conversion is complete.

### (g) Apply the training scripts, in this order

Needs Doug's go: yes, once for the whole of (g).

The order is fixed. The seeder makes the records the others fill. The enrichment makes the thread the home page example adds to. The mentor directory runs last because two earlier scripts write Joe Mentor's and Matt Mentor's profiles. Each command with `--apply` **changes the CRM**; each is undone only by restoring the baseline of 12-08-26 again.

**g1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**g2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**g3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `DRY RUN — nothing will be created`; `created: nothing`; two `would re-date` lines (Bellweather Signage to 24 days ago, Larkspur Provisions to 9 days ago); `0 missing Partner Management Team`; `0 missing Sponsor Management Team`. If `created:` lists any record type, or a line begins `!`, stop and paste the output. What it does: the seeder's dry run.

**g4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: `APPLY — records will be created`; `completed Joe Mentor`; `completed Matt Mentor`; a `completeness:` line; two `re-dated to` lines; a `last assigned:` line; `created: nothing`. If a line reads `STOPPED:`, stop and paste the output. What it does: writes the two showcase mentors' fields, the roster's sign-off ticks, the two recent assignment dates and each mentor's last assignment date. **Changes the CRM.**

**g5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected, since repairs R7 and R8 (inferred from the output of section 3.3 and the changed source; not run on the Association): five lines without `would`, saying what is already there (three beginning `thread on`, then `partner already has 4 sessions` and `funder already has 4 sessions`); then lines beginning `would`: four `would add presenter`, three `would set showPresenterBios`, three `would credit`, three `would add ambassador report` and one `would add referred contact`; then `14 change(s).` A line beginning `would note on` is a note the restore put back to an older text; step g6 writes it, and it is not a reason to stop. If a line begins `would !`, or a line says the presenters need the CRM administrator sign-in, stop and paste the output. What it does: the enrichment's dry run. It changes nothing.

**g6.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected, since repair R7: four `add presenter` lines and three `set showPresenterBios` lines; five `note on` lines, three `credit` lines and four Ambassador lines; all without `would`; and no `NOT DONE` line. If a line reads `STOPPED:`, `NOT DONE:` or begins `skipped:`, or a line begins `! presenters refused`, stop and paste the output. What it does: adds the four event presenters (as the administrator) and ticks "show presenter biographies" on three events, adds the referral credits, the Ambassador reports, the contact Rita Referral and the company Lakeview Florist, and writes the five notes again. **Changes the CRM.**

**g7.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: no line beginning `would`, and `0 change(s).` If any line begins `would`, stop and paste the output. What it does: proves the enrichment is complete, the presenters included.

**g8.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: lines beginning `would fill`, each naming the fields that differ, and lines beginning `would relate`; then a count. Tell me the last line. It is not a reason to stop: the restore put the showcase records back to 12-08-26, and the dates this script sets move with the day it runs. If a line begins `!`, stop and paste the output. What it does: the dry run; since repair R8 it lists only what differs. It changes nothing.

**g9.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: 30 lines beginning `fill` or `relate`, without `would` (14 fills and up to 16 relates, read from the source), `profile photo already set`, `30 change(s).` A line `dropped … rejected field(s)` is a field the CRM refused; tell me which. If a line begins `!`, stop and paste the output. What it does: writes every field of the eight showcase records again. **Changes the CRM.**

**g10.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: no line beginning `would`, and `0 change(s).` If a `would fill` line remains, it names the fields that still differ: stop and paste the output. A field the CRM refuses, or does not store, is named on every run; which fields those are on the Association is not established (section 7, item 11). What it does: proves the showcase records hold what the script writes.

**g11.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_outreach_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `0 change(s).` If it reads any other number, stop and paste the output; the `--apply` run is then a decision, not a routine step. What it does: the outreach seeder's dry run.

**g12.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: `APPLY`, then two lines: `add a Completed session 'Home page check — meeting summary' …` and `add the client's reply to 'Cash-flow forecast for the new oven' …`. If a line begins `!`, stop and paste the output. What it does: adds the two home page examples, dated three days before the evening. **Changes the CRM.**

**g13.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `summary example already on Fernwood Landscaping — Mentoring` and `thread 'Cash-flow forecast for the new oven' already ends with the client's message`. If a line begins `would add`, stop and paste the output. What it does: proves both examples are there.

**g14.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: twelve lines. Each reads `0 field(s) to set`, or names the fields that steps g4 and g9 changed on Joe Mentor and Matt Mentor. If a line reads `profiles with that name — skipped`, stop and paste the output. What it does: the mentor directory's dry run.

**g15.** Only if step g14 named a field to set. Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: the same twelve lines and no line beginning `! refused`. If one does, stop and paste the output. What it does: puts the website's mentor profiles back as the directory wants them. **Changes the CRM.**

**g16.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/move_sandbox_domain.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `total: 0 record(s)`. If not, stop and paste the output. What it does: proves no invented address is on the old domain. It changes nothing.

**g17.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/audit_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: a `TOTAL` line no lower than `fields 197/211, relationships 76/125`; the presenter relationships fill now that repair R7 makes the presenters. Tell me the line. If either first number is lower, stop and paste the output. What it does: measures how full the showcase records are. It changes nothing.

**g18.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/check_containment.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `26 mentor profiles, 26 carrying a cbmEmail`, `every cbmEmail is on @bma.test`, `0 blocking issue(s).` One `WARN` line always prints. If it reads 1 or more blocking issues, stop and paste the output. What it does: proves no training profile can send real mail. It changes nothing.

**g19.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

Expected: a small total `to create`, for the contact and company that step g6 made (Rita Referral, Lakeview Florist) and any guest presenter. Tell me the table. What it does: finds the contact details that step (g) made necessary after step (f). It changes nothing.

**g20.** Only if step g19 planned to create an entry. Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py --apply
```

Expected: `Errors: 0.` and `Applied. Run the dry run again: it should plan to create nothing.` If errors are listed, stop and paste them. What it does: creates those entries. **Changes the CRM.**

Checkpoint for (g): send back the `TOTAL` line of step g17, the last line of step g18, the table of step g19, and the last line of steps g7 and g10.

### (h) Doug sets his own sign-in's password

Needs Doug's go: it is Doug's own act. After step (c) his sign-in holds the password it had on 12-08-26. He sets the one he wants every morning from then on, by the application's set-password link. The screen's steps were not checked for this run sheet (no browser was used); the coordinator writes them out before the evening. **This step changes the CRM.** Undo: set another password the same way, before step (l).

### (i) Empty the applications' record tables, then put back the demo links

Needs Doug's go: yes. **The emptying cannot be undone.**

The command of steps i3 to i5 runs inside the Association's deployed application, in its web part, because that is where the applications' own database can be reached. It is opened in DigitalOcean's web console. The console's steps are taken from `DEPLOYMENT.md` (the section on the production central system, which uses the same console) and were not checked on screen for this application.

**i1.** Where: your ordinary browser window. Action: open the address below; sign in to DigitalOcean with the Business Mentors Association's account if asked; click **bma-intake**; click the **Console** tab; choose the component **web**.

```
https://cloud.digitalocean.com/apps
```

Expected: a console with a prompt. If not, stop and tell me exactly what you see. What it does: opens a command line inside the Association's application.

**i2.** Where: that console. Action: type the line below and press Enter.

```
cd /app
```

Expected: the prompt shows `/app`. If not, stop and tell me exactly what you see. What it does: moves to the folder the application runs from.

**The arming switch for this one run** (Doug's ruling of 12-16-26, section 7, item 10, option A). The arming switch `SANDBOX_NIGHTLY_RESET` stays off for the deployment until task 6. In steps i3 and i4 the value `SANDBOX_NIGHTLY_RESET=true` is typed in front of the one command, so it holds for that run only and arms nothing else; the worker's nightly job stays off. That the typed value is honoured is **inferred from the code**: the setting is read from the process environment with no prefix (`core/config.py`). By the same reading, a value of "Nightly sandbox wipe" stored on the System Settings page would beat the typed value, because a stored setting overrides the environment. **The dry run does not prove the typed value**: a dry run needs no arming switch and does not print it (`core/sandbox_reset.py`). The proof is the apply's own output in step i4: `CLEARED` and not `REFUSED: sandbox_nightly_reset is off for this deployment`.

**i3.** Where: the console of the Association's application, prompt ending in `/app$` or `/app#`. Action: type the line below and press Enter.

```
SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset
```

Expected: 33 lines, one for each table, each a table's name and its row count; a line beginning `total` and ending `in 33 tables`; then `DRY RUN: nothing changed. Re-run with --apply to empty these tables.` From the read of 12-16-26 the total is about 600: the largest are `integration_test_run` 187, `analytics_cache` 151 and `submission` 53. The numbers will have moved by the evening. If a line begins `REFUSED` or `FAILED`, stop and tell me exactly what you see. What it does: the dry run; counts the rows the emptying would remove. It changes nothing, and never prints the database's address.

**i4.** Where: the console of the Association's application, prompt ending in `/app$` or `/app#`. Action: type the line below and press Enter.

```
SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset --apply
```

Expected: the same 33 table lines and `total` line, then a line beginning `CLEARED: the tables above are empty.` If the line `REFUSED: sandbox_nightly_reset is off for this deployment. Nothing changed.` appears, the typed value was not honoured, perhaps because "Nightly sandbox wipe" is stored on the System Settings page: nothing changed; stop and tell me. If any other line begins `REFUSED` or `FAILED`, stop and tell me exactly what you see. What it does: empties the applications' record tables: the Submission Admin queue, discussion comments, the Drive document index, survey links and answers, Ambassador reports and the rest of the 33. **This step changes the applications' own database and cannot be undone.** It keeps the System Settings, each member's preferences, course progress and the other kept tables.

**i5.** Where: the console of the Association's application, prompt ending in `/app$` or `/app#`. Action: type the line below and press Enter.

```
.venv/bin/python -m core.sandbox_reset
```

Expected: every table's count is 0, or a small number for work the application did in the last minute, and `DRY RUN: nothing changed.` If `submission` is not 0, stop and tell me the line. What it does: proves the tables are empty. It changes nothing. It needs no arming switch, so the value is not typed in front of it.

**i6.** Where: the Association's applications, `https://apps.businessmentorsassociation.org/setup`, in your ordinary browser window, signed in with a CRM administrator sign-in; the **Operations** tab; the job **Sandbox demo campaign links**. Action: click the job's dry run control. Expected: a report naming the demo links, lead codes, ready-made lists and the import template it would make. If it reports a refusal, stop and tell me exactly what you see. What it does: says what the job would put back. It changes nothing.

**i7.** Where: the same job, **Sandbox demo campaign links**, on the Operations tab of `https://apps.businessmentorsassociation.org/setup`. Action: click the job's apply control. Expected: the same report, as done. If not, stop and tell me exactly what you see. What it does: puts back the demo campaign links, the lead codes, the ready-made lists and the import template. **This step changes the applications' own database and writes lead codes to the CRM.** Undo: none needed; the nightly reset does the same every night.

The names of the two controls were not checked on screen. The coordinator checks steps i1, i6 and i7 against the pages.

### (j) Delete every intake receipt in the CRM

Needs Doug's go: yes, before step j4. **Cannot be undone**, and is meant not to be (draft D1).

Step (j) comes after step (i) because, while a submission row remains, the applications make its receipt again within the hour (plan, fact 23). The command runs under the applications' key, which may delete a receipt on this CRM (read 12-16-26). **It is never typed without `--only CIntakeSubmission`.** On the Association the script refuses to run without `--only`, and refuses every other record type.

**j1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**j2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**j3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission
```

Expected: `Purging business records from https://crm.businessmentorsassociation.org`; `DRY RUN — nothing will be deleted`; one line reading `CIntakeSubmission` and a count between 40 and 53; `N record(s) found, 0 deleted.` with the same count; `Re-run with --apply to delete.` Read 12-16-26: 53 receipts, 40 of them older than the capture. If a line begins `REFUSING`, or any record type but `CIntakeSubmission` is named, stop and paste the output. What it does: counts the intake receipts. It changes nothing.

**j4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission --apply
```

Expected: `APPLY — records will be deleted`; one line reading `CIntakeSubmission`, the count of step j3, and `-> deleted` with the same count; `N record(s) found, N deleted.`; then a line saying the deleted rows are erased on the CRM's own server. If a line holds `not deleted` or `stopping`, stop and paste the output. What it does: deletes every intake receipt in the CRM, and no other record. **This step changes the CRM and cannot be undone.** The deleted rows are erased in step (l).

**j5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission
```

Expected: `0 record(s) found, 0 deleted.` and no line naming `CIntakeSubmission`. If a count is shown, a receipt was made again: stop and tell me the count. What it does: proves no intake receipt is left. Type this line once more just before step l5: it must read 0 again.

### (k) Settle the nightly clean-up's stamps

Needs Doug's go: yes.

The rule: each clean-up below is run, then run again, and the second run must change nothing. Then the baseline holds what the first night's clean-up would have made, and the morning after a reset is the same as the evening before it.

**k1.** The stamp clean-up, phases A to C (section 7, item 12, decided 12-17-26 by the coordinator under ruling AB6: run before the capture, with no new code). Doug ruled 12-16-26 that the Sponsor Manager Team and the Partner Manager Team belong to open item 111's unfinished feature and are not part of this evening; the new baseline holds them as the restore leaves them.

Phases A and B run from System Settings, Operations, the job **Assignment-stamp audit and heal**: a dry run, then the apply with Doug's go, then the dry run again. Phase C has no on-demand run; it runs only in the worker. **Read from the code:** the worker runs the whole clean-up (phases A to D) in the first pass of its loop after it starts, because the first due time is set to the start time (`worker.py` line 401, `next_stamps = datetime.now(timezone.utc)`; the pass at lines 987 to 994, `run_stamp_reconciliation`), and every `ASSIGNMENT_RECONCILE_SECONDS` after (default 86400, `core/config.py` line 289). So a restart of the Association's `delivery-worker` component runs phase C on demand. The pass writes one log line when it ends, `assignment stamp reconciliation done:` followed by its counts, among them `teamRecords` and `teamHealed` (`assignments/stamps.py` line 577). The pass does nothing when the deployment is a dry run or has no CRM key (`assignments/stamps.py` line 454), or when `ASSIGNMENT_RECONCILE_SECONDS` is 0 (`worker.py` line 987).

The steps, each written out in full in `prds/142-association-baseline/clean-night-hand-steps.md`, sections 4 and 5:

- k1a. System Settings, Operations, **Assignment-stamp audit and heal**, **Dry run**. Expected: a line beginning `Summary:` with the counts of engagements audited and missing stamps, and of mentor own contacts missing their sign-in.
- k1b. With Doug's go, the same job's **Apply the plan**, with a reason typed. Expected: a line beginning `Healed`. **Changes the CRM**: merge-only; it adds sign-ins to records and removes none.
- k1c. The **Dry run** again. Expected: `0 with missing stamps` and `0 mentor own-Contact(s) missing their User`.
- k1d. With Doug's go, restart only the Association's `delivery-worker` component. This is a restart of one component, not a redeploy: the web component keeps running and no code is built. The command, from Doug's desktop computer (host name doug-System-Product-Name), in any folder:

```
doctl apps restart 1944c6a4-ac65-4982-bad1-d3f637d91fb5 --components delivery-worker --context bma
```

  `doctl apps restart --help` reads "Restarts the specified app or some of its components" and "--components strings: The components to restart. If not provided, all components are restarted" (read 12-17-26; the command itself not yet run). Never leave out `--components`: without it every component restarts. **Changes the CRM** through the clean-up it starts: merge-only stamps and domain teams. The clean-up runs at once on the worker's start, not after a day (`worker.py` lines 401 and 987; phase C is called inside the same pass, `assignments/stamps.py` line 562).
- k1e. In the same console, **Runtime Logs**, the component `delivery-worker`: the line `worker started`, then, within minutes (inferred from the loop's order, not timed), the line beginning `assignment stamp reconciliation done:`. Read `teamRecords`, `teamHealed`, `engagementsHealed`, `mentorContactsHealed` and `errors`.
- k1f. Because the switch "Managers reach their own partners and funders" (`MANAGER_OWN_ACCESS`) is on at the Association (`OPEN-ITEMS.md` #111, 12-13-26), the same pass runs phase D and writes a line beginning `manager access reconciliation:`. Read its `joined:` list. If it names anyone, stop: a manager was put in a manager team, which Doug's ruling of 12-16-26 leaves out of this evening. That the worker has no provisioning administrator sign-in, so that no one is joined, is inferred (section 2.2), not read.
- k1g. With Doug's go, restart the worker a second time and read the same line again. Expected: `teamHealed` 0, `engagementsHealed` 0, `mentorContactsHealed` 0 and, on the phase D line, nothing given and no one joined. This is the rule of step (k): the second run changes nothing.

Not established: the value of `ASSIGNMENT_RECONCILE_SECONDS` at the Association (if it is 0 the pass never runs and k1e shows no line: stop); whether the Runtime Logs tab keeps the line long enough to read it after the restart.

**k2.** Where: `https://apps.businessmentorsassociation.org/setup`, signed in with a CRM administrator sign-in; the **Operations** tab; the job **Check contact details now**. Action: click the job's dry run control. Expected: nothing to start, end or re-mark. If it lists a change, tell me the list; the apply is then one more step with Doug's go. What it does: proves the contact details agree with the contacts. It changes nothing.

**k3.** Where: `https://apps.businessmentorsassociation.org/setup`, the **Operations** tab; the job **Partner and funder associations**. Action: click the job's dry run control. Expected: nothing to change. If it lists a change, tell me the list. What it does: proves the partner and funder ties are settled. It changes nothing.

**k4.** Where: `https://apps.businessmentorsassociation.org/setup`, the **Operations** tab; the jobs **Prospect Stale sweep**, **Lead levels** and **Lead fit scores**, one at a time. Action: click each job's dry run control. Expected: nothing to change, or a short list. Tell me each result. What it does: finds what the nightly sweeps would write to the leads on the first night. A listed change is applied, with Doug's go, and the dry run repeated.

Not established: what each of these four jobs prints when it has nothing to do. None was run for this run sheet (no change to System Settings and no browser were allowed). Section 7, item 5.

### (l) Copy the old baseline aside, erase the deleted rows, capture

Needs Doug's go: yes, once before step l5 and once before step l7.

**l1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**l2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**l3.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cp -a /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-12-08-26 && ls -l /var/lib/cbm-sandbox/golden-12-08-26'
```

Expected: four files: `records.sql.gz` (111,574 bytes), `upload.tar.gz` (2,673,886 bytes), `config-reference.sql.gz` (13,169 bytes), `manifest.json` (4,812 bytes). If the sizes differ, stop and paste the listing. What it does: keeps the 12-08-26 baseline, so that it can be put back. **This step changes the server:** it adds one folder of about 3 megabytes. Undo: delete that folder.

**l4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted'
```

Expected: one line for each table, among them `email_template` (the template "XX Practice") and `c_intake_submission` (every receipt of step (j)); then `purge-deleted: N soft-deleted row(s) across M table(s)` and `purge-deleted: DRY RUN — nothing removed. Re-run with --apply.` Read 12-16-26, before any step: 29 rows in 11 tables. If a table of training data shows a large count you cannot account for, stop and paste the output. What it does: the dry run; it lists the deleted rows and changes nothing.

**l5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted --apply'
```

Expected: the same lines, then `purge-deleted: removed N row(s)` with the number of step l4, and no `ERROR`. If `ERROR` appears, stop and paste the last lines shown. What it does: erases every deleted row for good, so that the baseline carries none. **Cannot be undone.**

**l6.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline'
```

Expected: `baseline: 127 record tables, 47 config tables, 22 runtime tables excluded` (the 125 record tables of 12-08-26 and the two newer ones), a line naming the attachments folder, and `baseline: DRY RUN — nothing written. Re-run with --apply.` If the numbers differ, tell me them before going on. What it does: the capture's dry run. It changes nothing.

**l7.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline --apply'
```

Expected: a line beginning `baseline: captured at` with the evening's date and time in UTC. If not, stop and paste the last lines shown. What it does: captures the new baseline over the old one. **This step changes the server.** Undo: on the server, copy the four files of `/var/lib/cbm-sandbox/golden-12-08-26` back into `/var/lib/cbm-sandbox/golden`.

**l8.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset'
```

Expected: `reset: baseline of` with the evening's date, `127 record tables`, `reset: DRY RUN — nothing changed.`, and **no** line about tables newer than the baseline. If such a line appears, stop and paste it. What it does: the reset's dry run against the new baseline; it changes nothing.

Checkpoint for (l): send back the `baseline: captured at` line of step l7 and the output of step l8. Then the check of task 5, in two more steps.

**l9.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow about ten minutes.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/142-census-private/evening-after
```

Expected: the line for `CIntakeSubmission` reads a total of 0; the line for `User` reads a total of 18 (the 20 sign-ins the applications' key saw on 12-16-26, less the two test ones). Tell me both lines. If either number differs, stop and paste the two lines. What it does: reads the CRM again, after the capture, and saves a second copy outside the repository. It changes nothing.

**l10.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
grep -l -e "Lori Test" -e "Maple Street Bakery XX" -e "Membertest" -e "DB cancellation test" -e "XX Practice" -e "pwtest" ~/work/142-census-private/evening-after/*.json
```

Expected: no output at all. If a file name prints, a test record of census group 1 is still in the CRM: stop and tell me the file names. What it does: searches the second copy for the names of the test records. It changes nothing. The altered records of census group 3 cannot be found by name; the restore of step (c) is what put them back.

The dry runs of steps (e) and (g) are the rest of the check: step e5 reads `Nothing left`, and steps g7 and g10 read `0 change(s).`

### (m) The proof

Needs Doug's go: yes, before each restore. Each restore here is undone by nothing and needs nothing undone: it returns the system to the baseline just captured.

The date shift's options are read from the released script `scripts/sandbox/reset_crm_sandbox.py`: `--shift-dates` turns the shift on for `reset`; `--shift-weeks N` forces N whole weeks, from 0 to the script's limit, and needs `--shift-dates`.

**m1.** Where: your desktop computer (host name doug-System-Product-Name). Action: open a terminal (press Ctrl+Alt+T). Expected: a terminal window. If not, stop and tell me exactly what you see. What it does: gives you a place to type.

**m2.** Where: that terminal. Action: type the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

Expected: the prompt ends in `cbm-client-intake$`. If not, stop and tell me exactly what you see. What it does: moves to the folder the later commands run in.

**m3.** One record is changed by hand in the Association's applications, and its old and new value are written down. Which record, and the screen's steps, were not checked for this run sheet (no browser was used); the coordinator writes them out before the evening.

**m4.** One public form is submitted on the Association's applications, with an invented name and an address ending `@example.com`. The form's steps are written out by the coordinator before the evening. Expected afterwards: the submission is listed in Submission Admin, and within the hour its receipt is in the CRM.

**m5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset'
```

Expected: `reset: baseline of` with the evening's date; `reset: the application's hold: no hold in force`; `reset: DRY RUN — nothing changed. Re-run with --apply.`; and **no** line about tables newer than the baseline. If such a line appears, or the line `reset: with --apply this run would do NOTHING, because of the hold line above.`, stop and paste the output. What it does: the reset's dry run; it changes nothing.

**m6.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow several minutes. The reset, applied once with the date shift forced to one week.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates --shift-weeks 1'
```

Expected: lines beginning `reset:`, among them `pausing the EspoCRM daemon` and `importing the golden record tables`, no line about tables newer than the baseline, and no `ERROR`; a line beginning `reset: date shift: FORCED to 1 week(s), 7 day(s)`; one line beginning `reset: date shift:` for each table shifted, naming its columns; and `reset: complete`. If the line `reset: complete, but the dates were NOT shifted` appears, stop and paste the last lines shown. If `reset: HELD by the application. Nothing done.` or a line beginning `reset: SKIPPED` appears, nothing was restored: stop and paste the last lines shown. What it does: restores the CRM to the new baseline and moves every date forward one week. **Changes the CRM**; the next step returns it to the baseline.

**m7.** The dates are read: one session and one event of the training data, each seven days later than at the capture. Which session and event, and the screen's steps, are written out by the coordinator before the evening. The tables and columns step m6 names are the ones shifted.

**m8.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow several minutes. The reset, applied again without the force.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates'
```

Expected: lines beginning `reset:`, among them `pausing the EspoCRM daemon` and `importing the golden record tables`, no line about tables newer than the baseline, and no `ERROR`; a line beginning `reset: date shift: 0 whole week(s) since the capture of`, because the capture was made the same day; `reset: date shift: 0 weeks: no date changed`; and `reset: complete`. If `reset: HELD by the application. Nothing done.` or a line beginning `reset: SKIPPED` appears, stop and paste the last lines shown. What it does: restores the CRM to the new baseline with its dates as captured.

**m9.** Where: your ordinary browser window. Action: open the address below; sign in to DigitalOcean with the Business Mentors Association's account if asked; click **bma-intake**; click the **Console** tab; choose the component **web**.

```
https://cloud.digitalocean.com/apps
```

Expected: a console with a prompt. If not, stop and tell me exactly what you see. What it does: opens a command line inside the Association's application.

**m10.** Where: that console. Action: type the line below and press Enter.

```
cd /app
```

Expected: the prompt shows `/app`. If not, stop and tell me exactly what you see. What it does: moves to the folder the application runs from.

**m11.** Where: the console of the Association's application, prompt ending in `/app$` or `/app#`. Action: type the line below and press Enter. The value `SANDBOX_NIGHTLY_RESET=true` in front holds for this run only, as in step (i): inferred from the code to be honoured, and not proven by this dry run, which needs no arming switch; step m12's own output is the proof.

```
SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset
```

Expected: 33 lines, one for each table; the line for `submission` reads 1 or more, for the form of step m4; a line beginning `total` and ending `in 33 tables`; then `DRY RUN: nothing changed. Re-run with --apply to empty these tables.` If a line begins `REFUSED` or `FAILED`, stop and tell me exactly what you see. What it does: counts the rows the emptying would remove. It changes nothing.

**m12.** Where: the console of the Association's application, prompt ending in `/app$` or `/app#`. Action: type the line below and press Enter.

```
SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset --apply
```

Expected: the same 33 table lines and `total` line, then a line beginning `CLEARED: the tables above are empty.` If the line `REFUSED: sandbox_nightly_reset is off for this deployment. Nothing changed.` appears, the typed value was not honoured: nothing changed; stop and tell me. If any other line begins `REFUSED` or `FAILED`, stop and tell me exactly what you see. What it does: empties the applications' record tables, the submission of step m4 among them. **This step changes the applications' own database and cannot be undone.**

**m13.** Where: the Association's applications, `https://apps.businessmentorsassociation.org/setup`, in your ordinary browser window, signed in with a CRM administrator sign-in; the **Operations** tab; the job **Sandbox demo campaign links**. Action: click the job's apply control. Expected: a report naming the demo links, lead codes, ready-made lists and the import template, as done. If it reports a refusal, stop and tell me exactly what you see. What it does: puts back the demo campaign links, the lead codes, the ready-made lists and the import template. **This step changes the applications' own database and writes lead codes to the CRM.** Undo: none needed.

**m14.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission
```

Expected: `DRY RUN — nothing will be deleted` and `0 record(s) found, 0 deleted.` If a count is shown, the receipt of step m4 survived: stop and tell me the count. What it does: proves the submission's receipt is gone. It changes nothing.

**m15.** By eye, in the Association's applications: the record of step m3 shows its old value; Submission Admin does not list the submission of step m4; the session and event of step m7 show the capture's dates. The screens' steps are written out by the coordinator before the evening.

Checkpoint for (m): send back the last lines of steps m6 and m8, the last line of step m14, and what you saw in step m15.

## 7. Not established, and decisions

1. **Decided 12-16-26:** the new baseline holds Doug's own sign-in in Marketing Admin Team, which he holds today. Step e6.
2. **Not established: why the nightly clean-up puts nobody in a manager team at the Association.** The result is read (Sponsor Manager Team is empty; six funders have managers). The cause is inferred. The worker's log would say; it was not read.
3. **Not established: what the restore does to the partner and funder records' assigned people.** Topic 111 switched both record types to Multiple Assigned Users on 12-09-26, after the capture, and at that moment copied each record's single assigned person into the new list. The restore puts back the rows of 12-08-26. `scripts/create_manager_own_access.py` copies only while the switch is off, and the switch stays on (read from its source). So a person who was a record's single assigned person at the capture may be on no list after the restore. Whether any such record exists was not read. The script was not run: it is outside the leave given for this task. Its dry run after step (c), and a read of the fourteen records' assigned people, would settle it.
4. **Not established: whether the copy of step (a) should be more than the census.** The census, under the applications' key, cannot read attachments or documents.
5. **Not established: what the Operations jobs of step (k) print.** None could be run. The lines expected from the reset script in steps (c) and (l) are read from its source, not from a run; the dry runs of `reset` and `deleted` were run on the server by the helper of 12-16-26 (`prds/142-association-baseline/server-and-database-read-12-16-26.md`).
6. **Not known: which CRM administrator sign-in Doug uses** for System Settings and User Administration at the Association.
7. **Established 12-17-26 (revision 0.5): when the worker's daily clean-up runs.** It runs at the worker's start and every 24 hours after. If it runs between step (g) and step (l) it does part of step (k) by itself, which is harmless.
8. **The Chapter News draft "CONTACT 1.0 RC!"** was not read; the applications' record type for Chapter News was not found under the name tried. Inferred: the restore removes it, because the reset's dry run names only two tables as newer than the baseline.
9. **`SANDBOX-RESET.md`'s list of the Association's run** omits `home_needs_examples.py` and `convert_contact_details.py`. Task 7 rewrites that section.
10. **Decided by Doug 12-16-26: option A.** `SANDBOX_NIGHTLY_RESET=true` is typed in front of the one command, for that run only, dry run first (steps i3, i4, m11 and m12). The question as it was put: The plan's task 5 empties the applications' record tables on the evening, and its task 6 sets the arming switch `SANDBOX_NIGHTLY_RESET` afterwards. The guard refuses an apply without the switch, and repair R4 did not loosen it. The options:
    - **A. The switch is given to that one command, in the console.** The line of step i4 is typed with `SANDBOX_NIGHTLY_RESET=true` in front of it. Benefit: no deployment, nothing else is armed, the worker's nightly job stays off. Weakness: the rule in `SANDBOX-RESET.md` that arming "should cost a deliberate `doctl` apply" is met by a typed word instead; anyone with the console could do the same, though the console already reaches the database itself.
    - **B. Task 6's change to the worker is made before the evening, and the command is typed in the worker's console instead.** Benefit: the switch is armed the way the runbook says, by a specification change. Weakness: from that night the worker empties the tables at its hour every night, before the new baseline exists, unless the hold is set; and the hold also makes the reset script of step (c) and this command do nothing. It is also a deployment that Doug must ask for by name, earlier than planned.
    - **C. The switch is set on the web part by a specification change before the evening.** Benefit: the guard is met by the deployment's own setting. Weakness: one more deployment that Doug must ask for by name, and the web part stays able to empty the tables on command until the setting is removed.
    - **D. The guard gains a named exception for a one-time run.** Not offered: it loosens the guard.
    - Recommendation: A. Its cost: the arming switch is, for one command, a word typed by the operator and not a setting of the deployment.
11. **Not established: what the two revised dry runs print on the Association** (repair R8). They compare with the CRM, and a CRM does not always hand a value back as it was sent. A field the CRM refuses or does not store would be named on every dry run of `deepen_showcase_records.py`; `Contact.title` on a contact with no company is one the root `CLAUDE.md` says is not stored. Both dry runs change nothing, so they can be run on the Association once the branch is released, before the evening, to learn the true "nothing left" lines for steps g7 and g10.
12. **Decided 12-17-26 by the coordinator under ruling AB6: phases A to C are run before the capture, with no new code.** Phases A and B: System Settings, Operations, the job *Assignment-stamp audit and heal*, dry run, then apply with Doug's go. Phase C: the Association's `delivery-worker` component is restarted, because the clean-up runs when the worker starts (read from the code: `worker.py` lines 401 and 987 to 994); its runtime log's summary line (`teamRecords`, `teamHealed`) is read before step (l). Step k1. Earlier, 12-16-26, Doug ruled that the Sponsor Manager Team and the Partner Manager Team belong to open item 111's unfinished feature and are not part of this evening; the new baseline holds them as the restore leaves them. Phase D runs in the same pass while its switch is on (step k1f). The question as it stood before the decision: whether the rest of the clean-up (phases A to C) needs a run on demand before the capture. The question as it was put: repair R3. How is the whole stamp clean-up, the manager teams included, run on demand for step (k)? Today phases A and B run from Operations, phase C and the stamps of phase D run only in the worker once a day, and the team memberships of phase D are written by nothing but a person naming a manager on a screen (section 2.2, section 5). The clean-up has no dry run. The options:
    - **A. A new Operations job runs the worker's own function, `run_stamp_reconciliation`, in the web part.** The web part holds the provisioning administrator sign-in. Benefit: one press does all four phases exactly as the night does, at any chapter, and no credential moves. Weakness: a build and a release before the evening, in `assignments/stamps.py`, `sessions/manager_access.py` and `setup/jobs.py`; and a true dry run has to be built into the clean-up first, because today it writes as it reads and records each change in the action log.
    - **B. The worker at the Association is given the provisioning administrator sign-in.** Benefit: no new code; the nightly clean-up then makes the memberships itself, every night. Weakness: the administrator's password sits in a second part of the application, which the root `CLAUDE.md` says it does not today; it is a deployment Doug must ask for by name; and it is still not on demand: the clean-up runs when the worker starts and every 24 hours after.
    - **C. The four memberships are made by hand in User Administration on the evening.** Joe Mentor and Partner Manager into Partner Manager Team; Sally Sponsor and Joe Mentor into Sponsor Manager Team. Benefit: no code and no release. Weakness: the memberships are typed from a list, not derived from who manages what; phase C still cannot be run on demand, so the capture waits for the worker's daily pass or risks a first night that changes records; and the worker goes on recording an error for each manager every night.
    - Recommendation: A, with the dry run. Its cost: the largest of the three builds, and step (k) waits for its release.
    - Whichever is chosen: once the new baseline holds the memberships, every nightly restore puts them back, so the gap matters afterwards only for a manager the clean-up, not a person on a screen, would have added.
13. **Decided 12-16-26 under ruling AB6: option A, built** (section 5). The question as it was put: repair R6. Which script, if any, puts Mark Marketing in Analytics Admin Team? The restore removes it and `training/CLAUDE.md` relies on it. `training_logins.py` is the script that owns the training sign-ins' teams. It gives a team only when it creates a sign-in, and its header promises it never changes one that exists. The options:
    - **A. `training_logins.py` gains the team in Mark Marketing's line, and a top-up: a team in the list that an existing sign-in lacks is added, never one removed, with the dry run naming each addition.** Benefit: the training scripts can rebuild the sign-ins' teams from nothing, which ruling AB6 asks of the baseline; steps e1 to e3 become one command. Weakness: a script that today never touches an existing sign-in would add rights to one; a team taken off a training sign-in on purpose would come back on the next apply.
    - **B. By hand in User Administration, steps e1 to e3 as written.** Benefit: no code; it is needed once, because the new baseline then holds the membership and every restore puts it back. Weakness: a later rebuild from the scripts lacks it unless someone remembers this step.
    - Recommendation: A. Its cost: a small build, a test and a release before the evening, and a script that from then on adds a listed team to an existing training sign-in.
14. **Decided 12-16-26 under ruling AB6: option A, built** (section 5). The question as it was put: repair R7. How are the four event presenters and three biography ticks made? The applications' role may not create a presenter on this CRM (read 12-16-26), and `enrich_training_data.py` runs under the applications' key. The options:
    - **A. The script makes the presenters, and sets the ticks, as the administrator.** The launcher already hands the script the administrator's sign-in; the script would use it for that one part and the applications' key for the rest. Without the administrator's sign-in it reports the refusal and goes on, as today. Benefit: the script makes everything it describes, on any training system, with no change to any role. Weakness: four presenter records are made by the administrator account and not by the applications' key; the script holds an administrator session it did not hold before.
    - **B. The applications' role gains the right to create a presenter.** Benefit: the script works unchanged. Weakness: a live change to a role, at every chapter if it goes into the roles standard, to serve training data; the script's own comment says the standard has Event Administration add presenters as the signed-in person.
    - **C. A person adds the four presenters and ticks the three boxes in Event Administration on the evening.** Benefit: no code; it is needed once, because the new baseline then holds them. Weakness: about seven hand steps on a long evening; a later rebuild from the scripts lacks them; the script's dry run reads `7 change(s).` for ever.
    - Recommendation: A. Its cost: a small build, a test and a release before the evening.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 17:50 | Claude (Claude Code, helper) | First version: the team memberships, the twelve dry runs of 12-16-26 with their output, eight repairs, and steps (a) to (m) as far as commands exist. |
| 0.2 | 12-16-26 18:09 | Claude (Claude Code, helper) | Repairs R1, R2, R4, R5 and R8 built on the branch `feat/142-association-baseline-repairs`; steps (a), (d), (i) and (j) given their commands and what each prints; step (g) gains the two dry runs that now can read "nothing left", and its later steps are renumbered; step (l) gains the census check; steps (b), (c) and (m) use the released reset script's own lines for the hold (`HEALTH_URLS`, "HELD", "SKIPPED"), and step (m) is written out with the date shift's option names marked "to be confirmed from task 3". Section 5 says what is built and what waits. Section 7 gains items 10 to 14: the arming switch on the evening, the revised dry runs on the live system, and repairs R3, R6 and R7 as decisions. Section 2.2 gives the cause of the empty manager team as read from the code. Section 3.4's count of lines corrected. |
| 0.3 | 12-16-26 23:40 | Claude (Claude Code, helper) | Repairs R6 and R7 built on the branch `feat/142-association-baseline-training-scripts` (sections 3.1, 3.3 and 5). Step (e) becomes the one `training_logins.py` command, dry run, apply and dry run again, and a screen step, for the coordinator to complete, keeping Doug's own sign-in in Marketing Admin Team. The manager teams are removed from the evening (Doug's ruling of 12-16-26), in sections 2.2 and 5 and steps (e) and (k). Steps g5 to g7 name the presenters as made by the script. Steps i3, i4, m11 and m12 carry `SANDBOX_NIGHTLY_RESET=true` typed in front of the one command (Doug's ruling of 12-16-26, option A), with the dry run first and the apply's own output as the proof. Step (m) uses the released date-shift options `--shift-dates` and `--shift-weeks 1` and their own lines. Step c5's expected output follows repair R6. Section 7, items 1, 10, 12, 13 and 14 record the rulings. |
| 0.4 | 12-17-26 00:43 | Claude (Claude Code, helper) | Section 7, item 12 decided by the coordinator under ruling AB6: phases A to C of the stamp clean-up are run before the capture with no new code. Step k1 written from it (k1a to k1g): the Operations job for phases A and B, a restart of the Association's `delivery-worker` for phase C, with the code lines that show the clean-up runs at the worker's start, the log lines to read, a stop if phase D joins anyone to a manager team, and a second restart that must change nothing. Section 5's R3 marked settled. The "still open" list at the top: R6 and R7 released in 0.499.0; the hand steps written in `prds/142-association-baseline/clean-night-hand-steps.md`; item 12 decided. |
| 0.5 | 12-17-26 17:33 | Claude (Claude Code, coordinator) | From a read-only helper's check: step k1d restarts the `delivery-worker` component alone with `doctl apps restart … --components delivery-worker` (from its help text; not yet run), and the caveat that only a redeploy might be offered is removed. Before you start, new item 6; the top list and section 7, item 7, say what is now established: no push to `main` from step (e) to the end of step (k), because a new worker runs the clean-up on start. Phase D's managers: a join needs the provisioning sign-in on the worker, which is still unread; step k1f's check stands. |
