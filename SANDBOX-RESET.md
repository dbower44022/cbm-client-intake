# The training sandbox — nightly reset runbook

Last Updated: 12-18-26 18:30 · Revision 1.8 — change log at the end.

crm-test does three jobs now: it is the **pre-production review gate**, the
**training sandbox**, and the **release-test environment**. This document is
how the nightly restore keeps those three from ruining each other.

Audience: whoever operates the platform. Needs droplet SSH and `doctl`.

## Why there is a reset at all

Not cleanup — training is demo-led and creates almost nothing. The reset earns
its keep two other ways:

1. **Release testing leaves wreckage.** Exercising every function means half-
   finished engagements, test submissions in the queue, orphaned documents.
   Somebody has to undo that, and doing it by hand is how sandboxes rot.
2. **Repeatability.** A demo that starts from an identical screen every single
   time is teachable. The trainer's script always matches what's in front of
   them, and nobody has to explain why last week's mess is still there.

## What it does NOT throw away

This is the part that makes it safe to run against an instance other people
rely on.

**The CRM team's schema work survives.** EspoCRM keeps Entity Manager output
in *files* — `data/espocrm/custom/Espo/Custom/Resources/` — not the database.
The reset restores the record tables and then runs `rebuild`, so the schema
re-derives from whatever metadata is live at that moment. A field added at 3pm
still exists at 00:05 with its data cleared.

**The review gate survives.** `app_setting` is never cleared, so a feature flag
turned on at `/setup` to review a change before it reaches production is still
on in the morning.

**Credentials and definitions survive.** Roles, teams, portals, email
templates, scheduled jobs, reports, workflow definitions, and the Google and
mailbox wiring (`integration`, `external_account`, `o_auth_*`, `app_secret`,
`inbound_email`).

**Runtime noise is emptied, not restored.** `job`, `auth_log_record`,
`scheduled_job_log_record`, `action_history_record`, the native `email` tables
and their siblings are excluded from the baseline and truncated on every reset.
This matters for more than size: the first baseline was 62 MB compressed and
660 MB raw, almost all of it those three tables — and restoring `job` nightly
would re-insert old queued jobs for the EspoCRM daemon to run. A reset that
makes the CRM *do* things is not a reset. Excluding them took the baseline to
**286 KB**.

**Everything else resets** — including users. Trainee password and signature
changes revert, and logins created by a provisioning demo disappear, which is
the point. The cost: a user the CRM team adds mid-day reverts at midnight.
Re-baseline (below) to keep one.

The classification is **keep-by-exception**: a new custom entity the CRM team
adds later is not on the keep list, so it resets as records without anyone
having to remember anything.

## The two halves

| Half | Where | When | What |
|---|---|---|---|
| CRM | droplet cron | 00:00 local | `scripts/sandbox/reset_crm_sandbox.py reset --apply` |
| App database | `delivery-worker` | 01:00 local | `core/sandbox_reset.py`, gated by `SANDBOX_NIGHTLY_RESET` |

They run an hour apart, in that order, deliberately. The app's Postgres holds
the Submission Admin queue, the partner/funder discussion comments and the
Drive document index; a CRM restored to fifty engagements while `/ops` still
lists last night's submissions is not a pristine sandbox, it is a confusing
one. The hour of slack means a slow `rebuild` never overlaps the second half.

Both halves **refuse to run against a CRM that is not crm-test**, whatever
their flag says. The droplet script checks the deployment's own site URL; the
worker checks `ESPO_BASE_URL` directly rather than `Settings.environment`,
because that honours an `ENV_LABEL` override and the guard on a destructive job
must not be overridable by a label.

## First-time setup

**1. Install the script on the droplet.**

```bash
scp scripts/sandbox/reset_crm_sandbox.py root@104.131.45.208:/usr/local/sbin/
ssh root@104.131.45.208 'chmod 750 /usr/local/sbin/reset_crm_sandbox.py'
```

**2. Clear the soft-deleted rows.** EspoCRM soft-deletes, and its own Cleanup
job only removes rows past a three-month retention window — so a baseline
captured after a purge carries every purged record's data forward for ever:

```bash
ssh root@104.131.45.208 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted'
ssh root@104.131.45.208 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted --apply'
```

**3. Get the instance into the state you want to return to every night** —
the seeded training data, the right users, the right teams. Everything present
at this moment becomes "pristine" until you re-baseline.

**4. Capture the baseline.**

```bash
ssh root@104.131.45.208 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline --apply'
```

Writes `/var/lib/cbm-sandbox/golden/`: `records.sql.gz`, `upload.tar.gz` (the
attachment *files* — restoring the table without them leaves every golden
record pointing at a missing document), `config-reference.sql.gz` (disaster
recovery only; a reset never restores it) and `manifest.json`.

**Ownership of the restored files follows the container, not the host.** After
extracting `upload.tar.gz` the reset `chown`s `data/upload` to whatever owns
the parent `data/` directory — `www-data` (uid 33) in the official image. It
used to hard-code `1000:1000`, the host user, and from 2026-08-22 to 2026-09-16
EspoCRM could read every attachment and write none (*"Permission denied for
data/upload/<id>"* on every `POST /Attachment`). If uploads fail on the
sandbox, check `ls -ln data/espocrm/data/upload` first.

**5. Prove the restore before trusting it.** Change something obvious in the
CRM, run the reset by hand, confirm it came back:

```bash
ssh root@104.131.45.208 'python3 /usr/local/sbin/reset_crm_sandbox.py reset'          # dry run first
ssh root@104.131.45.208 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply'
```

**6. Arm the CRM half.** ✅ **DONE 2026-08-22.**

```bash
ssh root@104.131.45.208 \
  '(crontab -l; echo "0 4 * * * /usr/bin/python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply >> /var/log/cbm-sandbox-reset.log 2>&1") | crontab -'
```

**04:00 UTC, not 00:00.** The droplet's clock is `Etc/UTC`, so a naive midnight
entry would fire at 8pm Eastern — during the working day, not overnight. 04:00
UTC is midnight Eastern in summer and 23:00 the evening before in winter, and
it is **always ahead of the app-database half**, which fires at 01:00
`America/New_York` (05:00 UTC in summer, 06:00 in winter). Do not move it to
05:00 UTC: that collides with the app half in summer and breaks the ordering.

Verify it will actually run before trusting it — cron has a bare environment
and the script shells out to `docker`:

```bash
ssh root@104.131.45.208 \
  'env -i PATH=/usr/bin:/bin HOME=/root /usr/bin/python3 /usr/local/sbin/reset_crm_sandbox.py reset'
```

**7. Arm the app half** ✅ **DONE 2026-08-22** — add to the crm-test overlay (`.do/app.prod.yaml`),
**worker component only**, then `doctl apps update 509b4370-… --spec <file>`:

```yaml
- key: SANDBOX_NIGHTLY_RESET
  value: "true"
```

`SANDBOX_RESET_HOUR` (default 1) and `SANDBOX_RESET_TZ` (default
`America/New_York`) are available if you need to move it. The arming flag is
**denylisted from `/setup` on purpose** — it empties the queue and the Drive
index, so it should cost a deliberate `doctl` apply, not a toggle anyone
holding that page can flip.

Confirm it armed by reading the worker's own words, not the spec — the spec
only proves the variable is set, not that the deployed code understood it:

```
training-sandbox reset enabled (01:00 America/New_York; next 2026-08-23 05:00:00+00:00 UTC)
```

or `training-sandbox reset NOT armed: <reason>` if a guard refused it. **The
code must be on `main` first** — the flag is inert against a build that predates
`core/sandbox_reset.py`, and there is no error to tell you so.

## Day-to-day

**Pause tonight's reset** — for a release test running late, or a review whose
state you want to keep:

```bash
ssh root@104.131.45.208 'touch /var/www/espocrm/.sandbox-hold'   # resume: rm
```

The CRM half logs `reset: HELD` and does nothing. **The app half does not read
this sentinel** — it is on the other side of an SSH boundary. Either clear the
worker flag too, or accept that the app tables clear while the CRM does not;
for a release test in progress the CRM state is usually the part that matters.

**Re-baseline** after deliberately improving the training data, adding a user
who should persist, or a CRM change you want in the pristine state — and
**always after a CRM change that adds a table**. A record table newer than the
baseline is not in the dump, so the reset truncates it every night (the log
names them: `N table(s) newer than the baseline will be truncated: …`). From
10-08-26 that was `c_event_presenter` and `c_partner_profile_event`: every
presenter and every partner-event link made on crm-test vanished at 04:00 UTC.
v0.250.0 (10-11-26) taught the seeders to make them; by 10-18-26 the list had
grown to ten tables (the prospect and outreach entities among them). v0.266.0
added the fourth seeder, and the baseline was recaptured on 10-20-26
(`OPEN-ITEMS.md` #45, resolved). **The step page for the whole
run, one command per copy button:**
https://claude.ai/artifact/VSrvvKB49MkmzA2dgHRsfS.

**When to run it: the morning after a reset.** The CRM half fires at 04:00
UTC — midnight Eastern on daylight time, 23:00 the evening before once clocks
go back (11-01-26) — and the app half at 01:00 Eastern, so anything after
01:05 Eastern is after both. Never on a day with a release test running.

```bash
ssh root@104.131.45.208 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline --apply'
```

Nothing re-baselines on a schedule. A day's training mess can never be
silently promoted into the pristine state — that only ever happens because
someone typed this.

**Re-run the seeder first, in the same sitting:**

```bash
uv run python scripts/sandbox/seed_training_data.py --apply
uv run python scripts/sandbox/enrich_training_data.py --apply
uv run python scripts/sandbox/deepen_showcase_records.py --apply
uv run python scripts/sandbox/seed_outreach_data.py --apply
uv run python scripts/sandbox/seed_import_templates.py --apply
uv run python scripts/sandbox/audit_showcase_records.py
uv run python scripts/sandbox/check_containment.py
```

**The fifth seeder is different**: the import tool's demo template lives in
the APPLICATION database, which the app half of the reset empties every night
whatever the CRM baseline holds, so `seed_import_templates.py` needs
`DATABASE_URL` (the deployed container's console, or a machine on the
database's trusted-source list) and a re-baseline never carries it. The worker
puts the template back after every reset, with the demo links, and `/setup` →
Operations → *Sandbox demo campaign links* does it on demand — from a laptop
with no `DATABASE_URL` the script says so and stops.

All five seeders are idempotent, so the full set is the habit: each one owns
data the others do not (the seed owns the records and their management teams,
the enrichment owns threads, gifts, events, presenters, sponsorship links and
topics, the deepening owns the showcase records' every field, and the
outreach seeder owns the leads, the six demo campaigns and their touches, an
engagement's referring partners and the additional managers). The outreach
seeder alone runs as the CRM administrator (`ESPO_ADMIN_*` in `.env`, read
with a parser): the org-wide API key may not create a campaign.

**The demo campaigns' links are not in the CRM.** They live in the
application's database, which the app half empties every night whatever the
baseline holds. So the worker puts a fixed list of demo links back straight
after it empties the table (`campaigns/sandbox_demo.py`, Doug's ruling
10-20-26), with fixed codes — the card addresses in `training/demo-records.md` never
change. After seeding, run `/setup` → Operations → **Sandbox demo campaign
links** (dry run, then apply) rather than wait for the night. A demo campaign
the CRM does not hold is skipped and reported, never an error. Pick a morning
straight after the 04:00 UTC reset with no release test running — whatever is
on crm-test at capture time is pristine from then on, including a tester's
half-finished partner.

The baseline freezes dates, so the training data ages against the calendar: two
clients seeded as "assigned 9 and 24 days ago" are two months old by October,
and Client Administration's **Assigned (30d)** column silently returns to zero
across the roster. The seeder's `refresh_recent_assignments` stage re-dates
them to *today* minus the same offsets and `stamp_last_assigned` follows, so
running it immediately before a recapture is what keeps the sandbox current.
It is idempotent — on the same day it reports "current" and writes nothing.

**Check on it:**

```bash
ssh root@104.131.45.208 'python3 /usr/local/sbin/reset_crm_sandbox.py status'
ssh root@104.131.45.208 'tail -40 /var/log/cbm-sandbox-reset.log'
```

## Rollback

Disarm the CRM half by removing the crontab line; disarm the app half by
setting `SANDBOX_NIGHTLY_RESET=false` in the overlay and re-applying. Neither
half destroys the golden baseline, so re-arming later needs no re-capture.

## The eventual fix: a separate test Google Workspace

Doug's direction (2026-08-22): a Workspace of its own for the test environment,
so the sandbox can exercise Google end to end instead of being contained by
making its addresses unreachable. Containment today works by *preventing*
sends; a test tenant would let them happen harmlessly, which is the difference
between "we could not break anything" and "we saw it work."

It is not urgent — training is demo-led and contained. It matters for **release
testing**, where a calendar write that silently no-ops looks exactly like one
that passed.

What changes when it lands, so this is a job rather than a rediscovery:

| Today | With a test Workspace |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT_JSON` is the production tenant's service account | A new service account in the test tenant, with its own domain-wide-delegation grants for the same scopes |
| `GDRIVE_SHARED_DRIVE_ID` = `0ALcjRDPAiHRLUk9PVA`, a drive inside the production tenant | A shared drive in the test tenant |
| Training `cbmEmail`s are on `@sandbox.cbmentors.org` **because it has no mailboxes** | They become **real** mailboxes in the test domain; the containment check flips from "must be unroutable" to "must be in the test tenant" |
| `OPS_MAILBOX` must stay unset — setting it would double-poll the real info@ | Can be set to the test tenant's info@, unlocking Submission Admin's inbound half |
| `GOOGLE_CREATE_MAILBOX` / `GOOGLE_DIRECTORY_CHECK` / `GOOGLE_MEMBERS_GROUP` all off — they would create real accounts | Can be turned on, which is the only way to release-test mentor provisioning |
| EspoCRM has no outbound email at all | Point its SMTP at the test tenant |

The one thing that does **not** change is the reset itself: none of the above
touches the golden baseline or either half of the nightly restore.

## A second training system: the Association's

Association rulings 15 and 77 make the Business Mentors Association's system
(crm.businessmentorsassociation.org) the shared training system for every
chapter. It was loaded on 11-12-26 with the same seeders, which accept exactly
two CRM systems, crm-test and this one (`scripts/sandbox/targets.py`), and
refuse every other. Its invented addresses and its training sign-ins sit on
`bma.test` (Association ruling 79, 11-17-26), a name reserved for testing that
can never have a mailbox; a trainee signs in as `joe.mentor@bma.test`. They
were loaded on `sandbox.mentorsassociation.org` and moved on 11-17-26 by
`scripts/sandbox/move_sandbox_domain.py`, which also renamed `tt` to
`tommy.tranell` and `mentoradmin` to `mentor.admin`.

**It is contained differently.** It is a real chapter too, so its shared
mailbox, Drive and members group stay on. The applications' setting **Sandbox
address domain** (System Settings → Email) is what keeps the invented
addresses in: nothing is sent to, shared with, added to a group as, or put on
a mailing list as an address on that domain. It must read
`bma.test` (set 11-17-26); the containment check reminds you.

**The same run, against it** — every script takes the Association's
credential file:

```bash
E=~/.config/cbm-bma/bma.env
uv run python scripts/sandbox/training_logins.py --env-file $E          # the 12 sign-ins (--apply; --set-passwords)
uv run python scripts/sandbox/seed_training_data.py --env-file $E --apply
uv run python scripts/sandbox/enrich_training_data.py --env-file $E --apply
uv run python scripts/sandbox/deepen_showcase_records.py --env-file $E --apply
uv run python scripts/sandbox/seed_outreach_data.py --env-file $E --apply
uv run python scripts/sandbox/audit_showcase_records.py --env-file $E
uv run python scripts/sandbox/seed_mentor_directory.py --env-file $E --apply   # the website's 12 mentor profiles
uv run python scripts/sandbox/check_containment.py --env-file $E
```

Then System Settings → Operations → *Sandbox demo campaign links*, dry run
then apply, for the demo links and the import template.

**Its restore is on demand, not nightly** (11-12-26). The CRM half accepts
it (`ALLOWED_SITE_HOSTS` in `reset_crm_sandbox.py`, installed at
`/usr/local/sbin/` on 104.131.180.52, key `~/.ssh/crm-bma`); it reads the
attachment folder from the compose file, because that server keeps it at
`data/espocrm/persistent/data`. A baseline was captured 11-12-26 16:15 UTC,
after the training load and the twelve passwords. Doug's helper
`~/.config/cbm-bma/sandbox.sh status|baseline|check|restore` runs each step
in one line. No cron entry, and the application half still refuses everything
but crm-test, so a restore leaves the applications' own database (the
Submission Admin queue, discussion comments, the Drive index) and anything
filed in Drive as it is. Arming it nightly is `OPEN-ITEMS.md` item 81.

**The baseline was re-captured 12-06-26 15:51 UTC** (`OPEN-ITEMS.md` item
87). The CRM was first restored to the 11-12-26 baseline, which removed every
test record made since; then the setup work was remade before the capture:
the move to `bma.test` and the twelve website mentors (the two commands
below), the configuration administrator `crm.config`, the help agent's API
user `traininghelp` (`scripts/migrate_training_help_user.py`, a new key),
Angela Fournier's and Beatrice Nolan's sign-ins, and four QuickBooks events.
The deleted test records were erased first (`reset_crm_sandbox.py
purge-deleted --apply` on the droplet), so the baseline holds none. Both
commands below are kept because they are safe to rerun and prove the domain
and the directory:

```bash
E=~/.config/cbm-bma/bma.env
uv run python scripts/sandbox/move_sandbox_domain.py --env-file $E --apply
uv run python scripts/sandbox/seed_mentor_directory.py --env-file $E --apply
```

Each is safe to rerun; a dry run of each afterwards must report nothing left.

**A restore removes every sign-in made after the baseline.** User accounts are
record data, not configuration: on 12-06-26 the restore removed `crm.config`
(whose password `bma.env` holds, so every admin script stopped signing in) and
`traininghelp` (whose key System Settings holds). Before a restore, list the
sign-ins made since the capture and plan to remake them.

**`crm.config` is remade by script, never by hand** (#130, task 2;
`scripts/accounts/make_config_admin.py`). After a restore, its sign-in fails;
the script then signs in as the CRM installer's administrator, which `bma.env`
must hold under `ESPO_INSTALL_ADMIN_USER` and `ESPO_INSTALL_ADMIN_PASS`, makes
`crm.config` again with a new password and writes that password over
`ESPO_ADMIN_PASS`. The password is never printed. Dry run first; `--apply`
needs Doug's go:

```bash
uv run python scripts/accounts/make_config_admin.py --values prds/chapter-network/chapters/bma-values.yaml
```

A dry run that reports `ok       User crm.config` and "nothing to do" means
nothing needs remaking. Without the two installer keys in `bma.env`, the
script stops and says so; nothing is changed.

## Containment — assume somebody saves

Doug's ruling 2026-08-21: nobody is supposed to save anything during training,
but the sandbox has to be safe on the assumption that somebody will. Run the
pre-flight before a session — a checklist nobody runs is how this fails
quietly:

```bash
uv run python scripts/sandbox/check_containment.py
```

The rules it checks, and why each one holds:

| Reach | What stops it |
|---|---|
| Outbound email, calendar invites | Both impersonate the signed-in user's `CMentorProfile.cbmEmail` (the staff quick-compose falls back to the same per-user identity when `OPS_MAILBOX` is unset). An address with no mailbox 403s `unauthorized_client` and the best-effort call gives up. |
| Drive uploads | **cbmEmail does not help** — Drive runs as the service account (`GDRIVE_IDENTITY=service`), so uploads go wherever the app points. Only a separate sandbox shared drive contains this. |
| Real Google account creation | `GOOGLE_CREATE_MAILBOX` / `GOOGLE_DIRECTORY_CHECK` / `GOOGLE_MEMBERS_GROUP` all off. |
| Sending as info@, and double-polling the shared inbox | `OPS_MAILBOX` unset on this deployment. |
| CRM and app-database changes | The nightly reset. |

So the one rule that carries the most weight: **every identity anyone trains
on — mentor and staff alike — must have a `cbmEmail` that is not a real
mailbox.** Nobody trains on their own login. A staff trainee signed in as
themselves sends real mail from their real mailbox the moment they click Send
on the quick-compose that Client Administration opens after an assignment.

## ⚠️ What the reset cannot undo

**Google side effects outlive it.** Rolling the database back does not unsend
an email or delete a calendar invite, so containment has to stop them being
created in the first place. As of 2026-08-22 it does, and
`check_containment.py` reports **0 blocking issues**:

- **Drive** — crm-test has its own shared drive (`0ALcjRDPAiHRLUk9PVA`,
  "CBM Sandbox Documents"), separate from production's. Set in the overlay AND
  overridable at `/setup`; the overlay matters because if the override lookup
  ever fails the app falls back to the env var, and that must not be
  production's drive. Verified from inside the container that the service
  account can read it.
- **Email and calendar** — still live, and contained by the addresses: every
  training `cbmEmail` is on `@sandbox.cbmentors.org`, which has no mailboxes,
  so the delegation call fails and nothing reaches a real person. The
  pre-flight checks this rather than asking a human to eyeball the list.
- **The CRM cannot send at all** — EspoCRM's Google integration was removed on
  2026-08-22 and its global SMTP is unconfigured. Provisioning welcome emails
  and CRM password resets therefore fail on this instance, which is correct for
  training and a limitation to know about for release testing.

For **training** this barely matters — training is demo-led and creates almost
nothing. For **release testing** it matters a great deal, and it cannot be
solved by turning the integrations off: a release test whose calendar write
silently no-ops looks exactly like one that passed. A **separate test Google
Workspace** is the real fix, and until it exists, release testing either leaves
real residue or leaves those surfaces uncovered. Decide which per test rather
than by default.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.8 | 12-18-26 18:30 | Claude (Claude Code, helper 130 task 2) | A restore that removes `crm.config`: remake it with `scripts/accounts/make_config_admin.py`, never by hand; the installer's administrator keys it needs (#130). |
| 1.7 | 12-06-26 10:55 | Claude (Claude Code) | The Association's baseline re-captured 12-06-26 after a restore and the remake of its setup work; a restore removes sign-ins made after the capture. |
| 1.6 | 11-17-26 02:05 | Claude (Claude Code) | The Association's addresses and sign-ins moved to `bma.test` (ruling 79); the mentor directory seeder; the re-capture owed, and the two scripts to rerun after any restore until then. |
| 1.5 | 11-12-26 11:16 | Claude (Claude Code) | The Association's baseline captured; its restore on demand. |
| 1.4 | 11-12-26 01:28 | Claude (Claude Code) | A second training system: the Association's, loaded 11-12-26 under Association ruling 77 — the commands, its sandbox address domain, and its restore not yet armed. |
| 1.3 | 10-25-26 19:30 | Claude (Claude Code) | The fifth seeder (`seed_import_templates.py`, the import tool's demo template) and why it runs where the application database is reachable; the worker and the Operations job restore the template too. |
| 1.2 | 10-20-26 01:05 | Claude (Claude Code) | The baseline recaptured on 10-20-26. |
| 1.1 | 10-20-26 00:21 | Claude (Claude Code) | The fourth seeder (`seed_outreach_data.py`) in the re-baseline sitting, and the demo campaign links the worker restores after every reset. Revision control added. |
| 1.0 | — | — | The runbook before revision control. |
