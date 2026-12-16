# 142 — the clean night: run sheet for task 5

Last Updated: 12-16-26 17:50 · Revision 0.1 — change log at the end.

Topic 142-association-baseline, task 4 (`run-sheet`). Plan: `prds/142-association-baseline-plan.md`, section 8, tasks 4 and 5.

**This run sheet cannot be followed yet.** Eight repairs are needed first (section 5). Four lettered steps have no command today: (d), (i), (j) and the manager teams of (k). Two more, (b) and (m), wait for the code of tasks 2 and 3.

**Nothing was changed to write it.** Every command in section 3 was run without `--apply`, after its source was read to confirm that every write sits behind `--apply`. No command was run on the customer relationship management system (CRM) server, and none in the applications' container.

Words used here. "The Association" is the Business Mentors Association, whose system is the test system. "The capture" is the current baseline, captured 12-08-26 02:46:17 UTC. "The administrator sign-in" is the CRM administrator account `crm.config`, whose password is in the credential file `~/.config/cbm-bma/bma.env`. "The applications' key" is the application programming interface (API) key of the API user `customapps`, which the applications use for the CRM, in the same file. "Read" means read from the Association's CRM on 12-16-26 between 22:40 and 22:50 UTC. "Inferred" means reasoned from what was read and not checked.

## 1. Before you start

1. Tasks 1, 2 and 3 are released, and the Association's applications run that release.
2. The repairs of section 5 are done, and this run sheet is revised with their commands.
3. Doug has reviewed the leave-alone list `prds/142-association-baseline/date-shift-columns.md`.
4. The setting "Hold the nightly reset through" is empty on the Association's System Settings page. After task 2 the reset script asks the application for a hold before it restores, and a hold makes step (c) do nothing.
5. Nobody else is using the Association's applications that evening. Chapter demonstrations read the same CRM.
6. The folder `~/Dropbox/Projects/cbm-client-intake` on Doug's desktop computer (host name doug-System-Product-Name) holds the released code. The line below, typed in that folder, shows the release's commit.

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

1. **Mark Marketing leaves Analytics Admin Team.** Added 12-09-26 09:02 UTC in User Administration. `training/CLAUDE.md` names him as the Association's member of that team, so the membership is wanted (inferred). **No script remakes it**: `scripts/sandbox/training_logins.py` lists Mark Marketing with Marketing Admin Team only and never changes a sign-in that exists. Repair R6, or by hand in User Administration in step (e).
2. **Doug's own sign-in leaves Marketing Admin Team.** Added 12-13-26 07:05 UTC in User Administration. No script remakes it. Whether the baseline should hold it is Doug's decision (section 7).
3. **Joe Mentor leaves Partner Manager Team.** Joined 12-14-26 01:08 UTC, when he was named a manager. Topic 111's team.
4. **Partner Manager leaves Partner Manager Team.** Joined 12-14-26 01:08 UTC. Topic 111's team.
5. **Mia Membertest's sign-in and `pwtest.stop2` are removed whole**, with Mia Membertest's place in the Mentor Team. Wanted: both are test sign-ins (plan, fact 24).
6. Matt Mentor joined Partner Manager Team and left it twice on 12-14-26. Net nothing; the restore changes nothing for him.

Every other membership in 2.1 predates the capture and is put back unchanged (inferred from the dates: the twelve training sign-ins and their teams were last changed 12-06-26).

**Topic 111's manager teams, and why this is a repair.** Who belongs in the two teams follows from who manages a partner or funder. Read today: Partner Manager manages seven partners, Joe Mentor one (Maple Ridge Enterprise Center) and is an additional manager on one more; Sally Sponsor manages five funders, Joe Mentor one (Cedarcrest Charitable Fund) and is an additional manager on one more. By topic 111's rule Sally Sponsor and Joe Mentor belong in Sponsor Manager Team. **The team is empty.** The only joins in the action log were made by a person naming a manager on a screen, never by the nightly clean-up. So the nightly clean-up does not put a manager in the team on this system (the empty team and the log rows are read; the cause is inferred: the team change needs the provisioning administrator sign-in, and the root `CLAUDE.md` says that sign-in is on the web component only, while the clean-up runs in the worker). Nothing that exists today remakes memberships 3 and 4 after a restore, and nothing has ever made Sally Sponsor's. Repair R3.

**The restore also reverts the sign-ins themselves.** Doug's own sign-in, Joe Mentor's, Matt Mentor's, Partner Manager's and Mark Marketing's were changed after the capture (read: their change dates). Each returns to its state at the capture, password included. After step (c) Doug signs in with the password he had on 12-08-26 at 02:46 UTC. The administrator sign-in `crm.config` and both API users are unchanged since 12-06-26 (read), so the scripts and the applications keep working.

## 3. The dry runs of 12-16-26: every command, and what it printed

Each was run from the worktree `~/work/142-association-baseline-run-sheet`, one at a time, in this order. Every one named `https://crm.businessmentorsassociation.org` as the CRM it addressed. Lines are trimmed to what matters.

**The state after step (c) will differ from today's.** Where it will, the difference is named under "On the evening".

### 3.1 `training_logins.py` — the twelve training sign-ins

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

Printed: twelve lines ending `exists (regular)`, one for each of `joe.mentor`, `matt.mentor`, `tony.tiger`, `wally.walrus`, `tom.gold`, `jim.beem`, `tommy.tranell`, `kitty.cat`, `partner.manager`, `sally.sponsor`, `mentor.admin`, `mark.marketing`, all at `bma.test`. Then `Dry run. Re-run with --apply to create.`

What it would add: nothing. On the evening: the same (all twelve predate the capture). It runs as the administrator, so it is also the proof that the administrator sign-in still works after the restore.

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

**It cannot add the presenters.** It runs under the applications' key, and that key's role may not create a presenter (read: CustomAppAPIRole, `CEventPresenter`, create `no`). The script is written to report the refusal and go on. After the refusal it also skips the biographies tick. Repair R7.

**Its count never reaches zero.** The five "note on" lines and the three "credit" lines print on every run, and each "already" line is counted as a change (read from the source). With everything loaded the dry run reads `17 change(s)`. The test for "nothing left" is: **no line begins `would add`, `would set` or `would relate`.**

### 3.4 `deepen_showcase_records.py` — every field of the showcase records

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Printed: 17 "would fill" lines and 13 "would relate" lines, then `profile photo already set` and `30 change(s).`

What it would add: nothing that can be read from this output. Every line prints whether or not the record already holds the value (read from the source), so `30 change(s)` is the answer on a complete system too. `--apply` writes every field again, and sets the showcase records' "last contacted" dates relative to the day it runs. The measure of this script's work is the audit in 3.9. It runs under the applications' key.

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
3. **Which script deletes the email template "XX Practice":** none fits. `scripts/sandbox/purge_crm_records.py` was read first. It refuses every CRM whose address does not hold `crm-test`; it takes no credential file; it does not know email templates; it deletes every record of a type, never one by name; and it runs under the applications' key, which may not delete an email template here. Repair R1.
4. **Which script deletes every intake receipt:** `scripts/sandbox/purge_crm_records.py --only CIntakeSubmission` is the right logic, and the applications' key may delete a receipt here. The script still refuses the Association and takes no credential file. Repair R2.
5. **How the nightly clean-up's stamps are settled before the capture (surprise 4 of the census):** by running the clean-up before the capture, then running it again and seeing it change nothing. A baseline captured that way is one the first night's clean-up leaves alone. Today only part of the clean-up can be run on demand. Step (k) and repair R3.
6. **Scripts that cannot do their part:** section 5.

## 5. Repairs needed before task 5

- **R1. A script that deletes the email template "XX Practice".** It must run as the administrator through `scripts/run_with_admin.py`, accept the Association only, find the template by its exact name, default to a dry run, and delete only with `--apply`. Until it exists step (d) has no command.
- **R2. `scripts/sandbox/purge_crm_records.py` must accept the Association.** It needs the two training systems of `scripts/sandbox/targets.py` in place of the `crm-test` test, and `--env-file`. On the Association it must refuse to run without `--only`: without it the script deletes every business record, the training data included. Until then step (j) has no command.
- **R3. The whole nightly stamp clean-up must be runnable on demand, where the provisioning administrator sign-in is available.** `assignments.stamps.run_stamp_reconciliation` has four phases. System Settings, Operations, *Assignment-stamp audit and heal* runs the first two only (read: it calls `scripts/audit_assignment_stamps.py`). The third (the domain team on partner and funder records, their companies and contacts) and the fourth (topic 111: managers stamped on their records and put in the manager team) run only in the worker, at its start and every 24 hours after. On this system the fourth has never put anyone in a manager team (section 2.2). An Operations job runs in the web component, which holds the provisioning administrator sign-in. Needed: a job or script that runs all four phases, reports what it changed, and can be run twice. Until then the manager teams of step (k) have no command, and Sponsor Manager Team stays empty in the new baseline.
- **R4. A command that runs `core.sandbox_reset.reset_app_tables` at the Association, dry run by default.** The function has no command of its own on any branch of topic 142 (read: `main` and the three task branches). Until it exists step (i) has no command.
- **R5. The census script must be in the repository.** Step (a) and the check after step (l) both run "the census script of 12-16-26". It is `/tmp/claude-1000/s/651888269667/scratchpad/142/census_fetch.py`, a temporary folder that a restart of the computer may clear. It exists today (read: the folder's listing; its source was not read).
- **R6. Mark Marketing's place in Analytics Admin Team has no script.** Either `training_logins.py` gains the team and a merge-only top-up of a sign-in that exists, or step (e) is done by hand in User Administration, as written below.
- **R7. `enrich_training_data.py` cannot add the four event presenters or the three biographies ticks at the Association** (section 3.3). Either that part runs as the administrator, as `seed_outreach_data.py` does, or a person adds the presenters in Event Administration during step (g). Ruling AB6 says the baseline holds everything the scripts make; without this repair it holds no presenter.
- **R8. Two dry runs cannot report "nothing left".** `enrich_training_data.py` and `deepen_showcase_records.py` print lines for work already done (sections 3.3 and 3.4). Task 5's rule, "until every dry run reports nothing left", cannot be met as written. Either the two scripts are made to compare before they print, or the reading rules of this run sheet are accepted: for the first, no line beginning `would add`, `would set` or `would relate`; for the second, the audit's totals.

Waiting on tasks 2 and 3, not repairs: the name of the option that forces the date shift to a number of weeks, and the reset script's new `status` line for the hold. Steps (b) and (m) are written with what exists and are completed when those tasks are built.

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

**a3.** The census read. **No command yet: repair R5.** When the census script is in the repository, its command goes here, writing its report to `~/work/142-census-private/`, outside the repository, because the report names real people's addresses. Expected, from the census of 12-16-26: 13 intake receipts, 5 contacts, 2 companies, 2 engagements, 2 client profiles, 2 leads, 1 event, 2 event registrations, 1 mentor profile and 2 visible sign-ins made since the capture.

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

Expected: a line holding `golden baseline captured 2026-12-08` and, after task 2, a line saying no hold is set. If not, stop and paste the last lines shown. What it does: reads the baseline's date; it changes nothing but the server's log.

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

Expected, as read by the server helper on 12-16-26: `reset: baseline of 2026-12-08…, 125 record tables` and `2 table(s) newer than the baseline will be truncated: c_assignment_decline, c_contact_detail`. Then `reset: DRY RUN — nothing changed. Re-run with --apply.` No line about tables "no longer live". If a third table is named, or a hold is reported, stop and paste the lines. What it does: the dry run; it says what the restore would do and changes nothing.

**c4.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter. Allow several minutes.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply'
```

Expected: lines beginning `reset:`, among them `pausing the EspoCRM daemon`, `truncated 2 post-baseline and 22 runtime table(s)` and `importing the golden record tables`, and no `ERROR`. The lines are read from the script's source as it is today; tasks 2 and 3 add lines for the hold and the date shift. If the word `ERROR` appears, stop and paste the last lines shown. What it does: restores the record tables and the uploaded files, empties the two newer tables, and rebuilds the CRM. **Cannot be undone.**

**c5.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `Business Mentors Association: https://crm.businessmentorsassociation.org`, twelve lines ending `exists (regular)`, and `Dry run. Re-run with --apply to create.` If a line reads `login rejected`, stop and tell me exactly what you see. What it does: proves the administrator sign-in works after the restore and the twelve training sign-ins are there. It changes nothing.

What step (c) leaves, all inferred from the lists and counts read: no contact detail; 40 intake receipts, and within the hour up to 13 more, which the applications make again from their own rows (plan, fact 23) until step (i); no sign-in for Mia Membertest or `pwtest.stop2`; the memberships of section 2.2 gone; the email templates "XX Practice" and "EventCancelled" still there.

### (d) Delete the email template "XX Practice"

Needs Doug's go: yes. **No command yet: repair R1.** The command goes here, a dry run first, as the administrator. Expected in the dry run: one template found, named "XX Practice", made 12-09-26 06:27 UTC. Expected after: 12 email templates. Undo: none by script; the template was a practice copy. The deleted row is erased in step (l).

### (e) Remake the team memberships

Needs Doug's go: yes.

Two memberships, by hand, unless repair R6 gives a script. The manager teams of topic 111 are not remade here: who belongs in them follows from who manages which partner and funder, and step (g) writes that. They are remade in step (k).

**e1.** Where: the Association's applications, `https://apps.businessmentorsassociation.org/`, in your ordinary browser window, signed in with a CRM administrator sign-in. Which administrator sign-in Doug uses is not known to this run sheet (section 7, item 6). Action: click **User Administration**. Expected: the list of sign-ins. If not, stop and tell me exactly what you see. What it does: opens the screen that changes a sign-in's teams.

**e2.** Where: User Administration, the list of sign-ins. Action: click the row **Mark Marketing**. Expected: Mark Marketing's details, with Teams reading Marketing Admin Team only. If Analytics Admin Team is already there, skip step e3 and tell me. What it does: opens the sign-in.

**e3.** Where: Mark Marketing's details, the Teams control. Action: add the team below and save.

```
Analytics Admin Team
```

Expected: Teams reads Marketing Admin Team and Analytics Admin Team. If not, stop and tell me exactly what you see. What it does: gives Mark Marketing the Analytics application again. **This step changes the CRM.** Undo: remove the team in the same place.

**e4.** Doug's own sign-in and Marketing Admin Team: only if Doug decides the baseline should hold it (section 7, item 1). The same three actions, on the row for his own sign-in, with the team below.

```
Marketing Admin Team
```

The names of the controls in User Administration were not checked on screen for this run sheet (no browser was used). The coordinator checks steps e1 to e4 against the page before the evening.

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

Expected: the 24 lines of section 3.3. If a line begins `would !`, stop and paste the output. What it does: the enrichment's dry run.

**g6.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected until repair R7: a line beginning `! presenters refused by this CRM key`, then the three `credit` lines and the four Ambassador lines without `would`. With repair R7: four `add presenter` lines and three `set showPresenterBios` lines as well. If a line reads `STOPPED:`, stop and paste the output. What it does: adds the referral credits, the Ambassador reports, the contact Rita Referral and the company Lakeview Florist. **Changes the CRM.**

**g7.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/enrich_training_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: no line beginning `would add`, `would set` or `would relate`; four lines ending `already there`; `17 change(s).` Until repair R7 the four `would add presenter` lines and the three `would set showPresenterBios` lines remain, and the count reads `24 change(s).` If any other `would add` line remains, stop and paste the output. What it does: proves the enrichment is complete.

**g8.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/deepen_showcase_records.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: 17 `fill` lines and 13 `relate` lines without `would`, `profile photo already set`, `30 change(s).` A line `dropped … rejected field(s)` is a field the CRM refused; tell me which. If a line begins `!`, stop and paste the output. What it does: writes every field of the eight showcase records again. **Changes the CRM.** Its dry run is not run on the evening: it prints the same 30 lines before and after (section 3.4).

**g9.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_outreach_data.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `0 change(s).` If it reads any other number, stop and paste the output; the `--apply` run is then a decision, not a routine step. What it does: the outreach seeder's dry run.

**g10.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: `APPLY`, then two lines: `add a Completed session 'Home page check — meeting summary' …` and `add the client's reply to 'Cash-flow forecast for the new oven' …`. If a line begins `!`, stop and paste the output. What it does: adds the two home page examples, dated three days before the evening. **Changes the CRM.**

**g11.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/home_needs_examples.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `summary example already on Fernwood Landscaping — Mentoring` and `thread 'Cash-flow forecast for the new oven' already ends with the client's message`. If a line begins `would add`, stop and paste the output. What it does: proves both examples are there.

**g12.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: twelve lines. Each reads `0 field(s) to set`, or names the fields that steps g4 and g8 changed on Joe Mentor and Matt Mentor. If a line reads `profiles with that name — skipped`, stop and paste the output. What it does: the mentor directory's dry run.

**g13.** Only if step g12 named a field to set. Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_mentor_directory.py --env-file ~/.config/cbm-bma/bma.env --apply
```

Expected: the same twelve lines and no line beginning `! refused`. If one does, stop and paste the output. What it does: puts the website's mentor profiles back as the directory wants them. **Changes the CRM.**

**g14.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/move_sandbox_domain.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `total: 0 record(s)`. If not, stop and paste the output. What it does: proves no invented address is on the old domain. It changes nothing.

**g15.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/audit_showcase_records.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: a `TOTAL` line no lower than `fields 197/211, relationships 76/125`. Tell me the line. If either first number is lower, stop and paste the output. What it does: measures how full the showcase records are. It changes nothing.

**g16.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/check_containment.py --env-file ~/.config/cbm-bma/bma.env
```

Expected: `26 mentor profiles, 26 carrying a cbmEmail`, `every cbmEmail is on @bma.test`, `0 blocking issue(s).` One `WARN` line always prints. If it reads 1 or more blocking issues, stop and paste the output. What it does: proves no training profile can send real mail. It changes nothing.

**g17.** Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py
```

Expected: a small total `to create`, for the contact and company that step g6 made (Rita Referral, Lakeview Florist) and any guest presenter. Tell me the table. What it does: finds the contact details that step (g) made necessary after step (f). It changes nothing.

**g18.** Only if step g17 planned to create an entry. Where: the same terminal, prompt ending in `cbm-client-intake$`. Action: type the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py --apply
```

Expected: `Errors: 0.` and `Applied. Run the dry run again: it should plan to create nothing.` If errors are listed, stop and paste them. What it does: creates those entries. **Changes the CRM.**

Checkpoint for (g): send back the `TOTAL` line of step g15, the last line of step g16, and the table of step g17.

### (h) Doug sets his own sign-in's password

Needs Doug's go: it is Doug's own act. After step (c) his sign-in holds the password it had on 12-08-26. He sets the one he wants every morning from then on, by the application's set-password link. The screen's steps were not checked for this run sheet (no browser was used); the coordinator writes them out before the evening. **This step changes the CRM.** Undo: set another password the same way, before step (l).

### (i) Empty the applications' record tables, then put back the demo links

Needs Doug's go: yes. **The emptying cannot be undone.**

**i1.** Empty the tables. **No command yet: repair R4.** Expected in the dry run, from the read of 12-16-26: about 620 rows in 35 tables, less the two wizard tables that task 1 keeps (14 rows). The largest: integration test runs 187, the analytics cache 151, submissions 53. The numbers will have moved by the evening.

**i2.** Where: the Association's applications, `https://apps.businessmentorsassociation.org/setup`, in your ordinary browser window, signed in with a CRM administrator sign-in; the **Operations** tab; the job **Sandbox demo campaign links**. Action: click the job's dry run control. Expected: a report naming the demo links, lead codes, ready-made lists and the import template it would make. If it reports a refusal, stop and tell me exactly what you see. What it does: says what the job would put back. It changes nothing.

**i3.** Where: the same job, **Sandbox demo campaign links**, on the Operations tab of `https://apps.businessmentorsassociation.org/setup`. Action: click the job's apply control. Expected: the same report, as done. If not, stop and tell me exactly what you see. What it does: puts back the demo campaign links, the lead codes, the ready-made lists and the import template. **This step changes the applications' own database and writes lead codes to the CRM.** Undo: none needed; the nightly reset does the same every night.

The names of the two controls were not checked on screen. The coordinator checks steps i2 and i3 against the page.

### (j) Delete every intake receipt in the CRM

Needs Doug's go: yes. **Cannot be undone**, and is meant not to be (draft D1). **No command yet: repair R2.** The command goes here, a dry run first, of this form once the script accepts the Association: `scripts/sandbox/purge_crm_records.py --only CIntakeSubmission`, never without `--only`.

Expected in the dry run: `CIntakeSubmission` with a count between 40 and 53. Read 12-16-26: 53 today; 40 of them predate the capture. Expected after: 0. Step (j) comes after step (i) because, while a submission row remains, the applications make its receipt again within the hour (plan, fact 23). Run the dry run once more just before step (l): it must read 0.

### (k) Settle the nightly clean-up's stamps

Needs Doug's go: yes.

The rule: each clean-up below is run, then run again, and the second run must change nothing. Then the baseline holds what the first night's clean-up would have made, and the morning after a reset is the same as the evening before it.

**k1.** The whole stamp clean-up, the manager teams included. **No command yet: repair R3.** Expected on the first run, inferred from sections 2.2 and 3: managers stamped on partner and funder records, Joe Mentor and Partner Manager put in Partner Manager Team, Sally Sponsor and Joe Mentor put in Sponsor Manager Team. Expected on the second run: nothing changed.

Partly available today, and not enough: System Settings, Operations, **Assignment-stamp audit and heal** settles the mentors' stamps on engagements, contacts, client profiles and companies, dry run then apply. It does not stamp the domain team on companies and contacts and does nothing for the manager teams.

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

Checkpoint for (l): send back the `baseline: captured at` line of step l7 and the output of step l8. Then the check of task 5: the census script run again (repair R5) shows no record of census groups 1 and 3, no receipt, and 20 sign-ins visible to the applications' key less the two test ones; and every dry run of step (g) reads as its "nothing left" line says.

### (m) The proof

Needs Doug's go: yes, before each restore. Each restore here is undone by nothing and needs nothing undone: it returns the system to the baseline just captured.

In outline, from the plan; the commands that exist are those of steps c3 and c4:

1. One record is changed and one public form submitted.
2. The reset's dry run names no table newer than the baseline: the command of step l8.
3. The reset is applied once with the date shift forced to one week, and the dates are read. **The option's name comes from task 3, which is not built.**
4. The reset is applied again without the force.
5. The applications' record tables are emptied: the command of repair R4.
6. The changed record, the submission and its receipt are gone, and the dates are the capture's.

This step is written out in full when tasks 2 and 3 are built and repair R4 is done.

## 7. Not established, and decisions

1. **Doug decides:** does the new baseline hold his own sign-in in Marketing Admin Team (added 12-13-26, removed by the restore)?
2. **Not established: why the nightly clean-up puts nobody in a manager team at the Association.** The result is read (Sponsor Manager Team is empty; six funders have managers). The cause is inferred. The worker's log would say; it was not read.
3. **Not established: what the restore does to the partner and funder records' assigned people.** Topic 111 switched both record types to Multiple Assigned Users on 12-09-26, after the capture, and at that moment copied each record's single assigned person into the new list. The restore puts back the rows of 12-08-26. `scripts/create_manager_own_access.py` copies only while the switch is off, and the switch stays on (read from its source). So a person who was a record's single assigned person at the capture may be on no list after the restore. Whether any such record exists was not read. The script was not run: it is outside the leave given for this task. Its dry run after step (c), and a read of the fourteen records' assigned people, would settle it.
4. **Not established: whether the copy of step (a) should be more than the census.** The census, under the applications' key, cannot read attachments or documents.
5. **Not established: what the Operations jobs of step (k) print.** None could be run. The lines expected from the reset script in steps (c) and (l) are read from its source, not from a run; the dry runs of `reset` and `deleted` were run on the server by the helper of 12-16-26 (`prds/142-association-baseline/server-and-database-read-12-16-26.md`).
6. **Not known: which CRM administrator sign-in Doug uses** for System Settings and User Administration at the Association.
7. **Not established: when the worker's daily clean-up runs.** It runs at the worker's start and every 24 hours after. If it runs between step (g) and step (l) it does part of step (k) by itself, which is harmless.
8. **The Chapter News draft "CONTACT 1.0 RC!"** was not read; the applications' record type for Chapter News was not found under the name tried. Inferred: the restore removes it, because the reset's dry run names only two tables as newer than the baseline.
9. **`SANDBOX-RESET.md`'s list of the Association's run** omits `home_needs_examples.py` and `convert_contact_details.py`. Task 7 rewrites that section.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 17:50 | Claude (Claude Code, helper) | First version: the team memberships, the twelve dry runs of 12-16-26 with their output, eight repairs, and steps (a) to (m) as far as commands exist. |
