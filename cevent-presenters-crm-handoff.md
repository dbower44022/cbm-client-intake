# CRM handoff — presenters on events (Track F, F4)

Last Updated: 12-06-26 21:03 · Revision 1.5 — see change log at the end.

One new record type, `CEventPresenter`, joining one event to one presenter and
carrying that presenter's biography, title, company, photo and display order
for that event; one new switch on the event, `showPresenterBios`; and the role
grants that let Event Administration staff search for, copy from and create
the people involved. Design and rulings:
`prds/events/CBM_Events_Presenters_Design.md`. Application: v0.241.0, dark
behind `EVENT_PRESENTERS` until this change has landed.

## 0. Current state — read this first

| CRM | State | Evidence |
|---|---|---|
| crm-test | **Done 10-08-26** (role script re-run 11:03 and 11:11 for the assignment permission, `team` then `all`) — plan applied by the shipping applier as the configuration administrator (fingerprint `5a78484e6b9c`), every entity, field and link read back from metadata; the role script applied and each grant read back; `GET /CEventPresenter?maxSize=1` as the org-wide key answers 200. | This document's § 2 and § 3 output, 10-08-26 01:12–01:25 local. |
| Production | **Done 10-18-26 23:3x** — Doug ran section 2 of the Events Production Test runbook (https://claude.ai/artifact/Dkbb1t7MKFb9vnjabpcyMc, which superseded the Track F Production Apply page) from inside the production web container on v0.264.3: the plan applied as `mentoradmin@cbmentors.org` (dry-run fingerprint `5a78484e6b9c`, nine creates, nine verified), the role script applied (Contact create/read, CMentorProfile read, CEventPresenter all on the Marketing Admin Role; CEventPresenter read on CustomAppAPIRole; assignment permission was already `all`), `GET /CEventPresenter?maxSize=1` as the org-wide key 200. Read back again from here 10-18-26 23:42. The `EVENT_PRESENTERS` switch and the non-admin pass are the runbook's sections 3 and 4. | Doug's pasted console output, 10-18-26; the org-key read-back from the container. |
| Business Mentors Association | **Done 12-06-26 21:01** — the record type was already there (built from the chapter standard); the role script applied by Claude as `crm.config` (Marketing Admin Role: Contact create/read, CMentorProfile read, CEventPresenter create/read/edit/delete; CustomAppAPIRole and the assignment permission were already correct) and read back by a second dry run reporting nothing to do. The `EVENT_PRESENTERS` switch and the non-admin pass belong to the events check of 12-06-26. | Session output 12-06-26 21:01 local. |
| Boston | **Owed** — with the release that carries v0.241.0. | *Inferred:* built from crm-test's files before this change. |

## 1. The naming rules

Every name below is given **unprefixed**; EspoCRM prefixes it. The entity is
typed `EventPresenter` and stored `CEventPresenter` (typing `CEventPresenter`
would store `CCEventPresenter`). Fields on a custom entity are stored as
typed. The link on Contact is typed `presenterAppearances` and stored
`cPresenterAppearances`, because Contact is not custom. The applier computes
all of this; verify with `GET /Metadata`, never by reading a label.

## 2. The automated path — the whole change

From the repository root, as the configuration administrator (credentials in
`.env` as `ESPO_ADMIN_BASE` / `ESPO_ADMIN_USER` / `ESPO_ADMIN_PASS`; in a
deployed container they are the web component's provisioning admin). **The
applier is `scripts/apply_crm_plan.py` since v0.241.2** — it used to live only
in the CRM-changes skill directory under `.claude/`, which is not tracked and
so was in no deployed container; the skill's copy is now a shim that runs the
committed file.

```bash
cd /home/doug/Dropbox/Projects/cbm-client-intake
```

Dry run, which changes nothing and prints the plan and its fingerprint:

```bash
PYTHONPATH=. uv run python scripts/apply_crm_plan.py scripts/plans/cevent-presenters.json
```

Read the plan it prints. Then apply exactly that plan:

```bash
PYTHONPATH=. uv run python scripts/apply_crm_plan.py scripts/plans/cevent-presenters.json --apply --expect <fingerprint>
```

The fingerprint is a hash of the work, not of the file: on a CRM that has none
of this change it is **`5a78484e6b9c`** (crm-test 10-08-26 before its apply;
pinned by `tests/test_apply_crm_plan.py`), so production's dry run should
print the same value. A target that is not crm-test also needs
`--production`.

The applier rebuilds and reads every name back. On crm-test the whole run,
including the `image` field (the applier's first), took under a minute and
reported nine changes and nine verifications.

## 3. The role grants — scripted, merge-only

Decision D1 (Doug, 10-08-26): presenter reads and writes run as the signed-in
user. The Marketing Admin Role held nothing on `Contact` or `CMentorProfile`.

```bash
PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_presenter_roles.py
```

(Inside a container the three `ESPO_ADMIN_*` variables are exported from the
provisioning account instead, and the script runs directly.)

Dry run first (above), then `--apply`. It grants: Marketing Admin Role —
`Contact` create yes, read all (edit stays **no**); `CMentorProfile` read all;
`CEventPresenter` create yes, read/edit/delete all; **and Assignment Permission
`all`** (found in the live pass 10-08-26: `POST Contact` as a Marketing Admin
answered `403 Assignment failure: assigned user or team not allowed` with
Contact create granted. Read from EspoCRM's own source on crm-test,
`application/Espo/Core/Acl/AssignmentChecker/Helper.php`: at level *not set*
or *team* the checker inspects the new record's teams and assigned users, and
at *team* a record with **neither** a team nor an assigned user is refused
outright — which a presenter's Contact is, since the application stamps
neither. Only *all* skips the check. The Partner Manager, Client Assignment
and API roles already carry *all*, the #16 lesson). `CustomAppAPIRole` —
`CEventPresenter` read all. Nothing is ever lowered. It refuses to run before
§ 2 has created the entity. A CRM whose org-wide API user holds a role with a
different name needs that name in the script's table first — check with
`GET /User?where[0][type]=equals&where[0][attribute]=type&where[0][value]=api`.

## 4. Verification — read the data back

1. `GET /Metadata?key=entityDefs.CEventPresenter.links` shows `event` →
   `CEvent` and `contact` → `Contact`; `entityDefs.CEvent.links.eventPresenters`
   → `CEventPresenter`; `entityDefs.CEvent.fields.showPresenterBios` is `bool`.
2. As the **org-wide API key**: `GET /CEventPresenter?maxSize=1` is HTTP 200
   (a 403 means § 3 was missed and the public pages will show no presenters).
3. As a **real Marketing Admin Team member, not an administrator**, in Event
   Administration with `EVENT_PRESENTERS` switched on at `/setup`: open a saved
   event, add a mentor presenter and see the copied biography, title and
   photo; add a guest by a new email and confirm a `Presenter`-typed Contact
   appeared in the CRM; add the same email to a second event and confirm no
   second Contact. Administrators bypass ACL, so an admin pass proves nothing.

## 5. Then production

At the Sunday 17:00 UTC slot, by a human, from inside the deployed **web**
container (`[[do-app-console-scripting]]`): § 2 dry run, § 2 apply, § 3 dry
run, § 3 apply, § 4 steps 1 and 2. Then `EVENT_PRESENTERS` on at `/setup`, and
§ 4 step 3 as a real non-admin. Record the result in § 0.

**The step page for all of it, written 10-08-26 and extended 10-09-26 (rev 2.0, now *Track F Production Apply*: the F1 topics change rides the same console session, `cevent-topics-crm-handoff.md` § 5):** https://claude.ai/artifact/1KzCM3LbjyvGWp4k2BXP23
(Doug's private page) — six sections: the version check and the console,
the twelve console commands with their expected output (the dry run's nine
lines and fingerprint `5a78484e6b9c`, the apply with `--production`, the role
dry run's six lines from the 08-31-26 capture of production's roles, the
read-back as the org-wide key), the switch, the non-admin pass on two
unticked check events, the CRM reads, and the removal of every check record.
**It needs the container on v0.241.2 or later**, the build that ships the
applier; section 1, step 1 checks `/healthz` for it.

Inside the container, the commands are:

```bash
export ESPO_ADMIN_BASE="$ESPO_BASE_URL"
export ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME"
export ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD"
cd /app
PYTHONPATH=/app .venv/bin/python scripts/apply_crm_plan.py scripts/plans/cevent-presenters.json
PYTHONPATH=/app .venv/bin/python scripts/apply_crm_plan.py scripts/plans/cevent-presenters.json --apply --production --expect 5a78484e6b9c
PYTHONPATH=/app .venv/bin/python scripts/migrate_presenter_roles.py
PYTHONPATH=/app .venv/bin/python scripts/migrate_presenter_roles.py --apply
```

## 6. Then Boston

With the release that carries v0.241.0: the same four runs against
`crm.bbmentors.org` with Boston's configuration administrator, from the build
computer using Boston's settings file. Switch stays off until Boston's staff ask.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.5 | 12-06-26 21:03 | Claude (Claude Code) | The Business Mentors Association's role grants applied and read back. |
| 1.4 | 10-09-26 00:25 | Claude (Claude Code) | The Sunday step page now carries the topics change too (rev 2.0, renamed Track F Production Apply); the prerequisite is v0.242.0, live since 23:47 on 10-08. |
| 1.3 | 10-08-26 23:45 | Claude (Claude Code) | § 2 and § 3 name the committed applier (`scripts/apply_crm_plan.py`, v0.241.2 — the skill copy was never in a container); the expected fingerprint `5a78484e6b9c` recorded; § 5 carries the container commands and the production step page https://claude.ai/artifact/1KzCM3LbjyvGWp4k2BXP23; § 0 names the v0.241.2 prerequisite. |
| 1.2 | 10-08-26 11:11 | Claude (Claude Code) | Assignment Permission raised to `all`: `team` still refused (a record with neither team nor assigned user fails the team-level check, read from EspoCRM's source). Applied on crm-test 11:11. |
| 1.1 | 10-08-26 11:04 | Claude (Claude Code) | Live pass step 3.10 refused Contact create with an assignment failure; the role script now also sets the Marketing Admin Role's Assignment Permission to `team`, applied on crm-test 11:03. |
| 1.0 | 10-08-26 01:26 | Claude (Claude Code) | Written after the crm-test run: plan applied and verified, role grants applied and read back, org-key read proven. Production and Boston owed. |
