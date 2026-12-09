# CLAUDE.md

Guidance for Claude Code working in the **cbm-client-intake** repository.
Read automatically at session start — the orientation anchor if a session is lost.

**Operating mode:** DETAIL is this repository's project default (Doug's decision, 10-20-26). The modes are defined in `~/.claude/CLAUDE.md`.

**Keeping this file useful.** It is loaded into *every* session, so it earns its
size or it costs every future session. The rule that keeps it small:

- **Release history belongs in `CHANGELOG.md`**, which already carries every
  version in equal or greater detail. Do not narrate releases here.
- **Unresolved work belongs in `OPEN-ITEMS.md`** — outstanding CRM
  prerequisites, live verification owed, cleanups, pending decisions.
- **This file holds only what stays true**: what each app is, the constraints
  and rulings that govern future work, the traps, the conventions.
- **Detail about one application belongs in that application's folder**, in
  its own `CLAUDE.md` (`assignments/`, `mentoradmin/`, `sessions/`, `setup/`,
  `campaigns/`, `events/`, `docs/`, `ops/`, `training/`, `users/`, `mysettings/`
  so far). Claude Code
  loads it only when a session works in that folder, so a rule another package
  depends on stays here, with a pointer. This file was moved under that rule on
  10-20-26, when it reached 182,447 characters against Claude Code's 150,000
  limit; keep it under 80,000.
- The "Current status" section at the bottom is a **rolling window of the last
  few releases**. When a release is deployed and verified, delete its block —
  the changelog owns it. Do not prepend a new block and keep the old ones.

## Where this repository lives

The working folder is in Dropbox; **git's database is not**. It lives at
`~/.gitstore/cbm-client-intake.git`, and the `.git` in this folder is a one-line pointer
file, not a directory. Documents and screenshots reach the other machine through
Dropbox with no commit; code is still committed and pushed as normal. Adopted
11-29-26, after a Dropbox sync corrupted the databases of several repositories —
one of them silently, for four months.

- Feature branches go in a worktree under `~/work`, **never inside Dropbox**.
- Before starting work here, run
  `~/Dropbox/Projects/dev-environment/scripts/project-doctor.sh ~/Dropbox/Projects/cbm-client-intake`
- Never move a `.git` directory back inside Dropbox, and never mark anything
  Dropbox-ignored that cannot be regenerated.
- The arrangement in full, and what the failures cost:
  `~/Dropbox/Projects/dev-environment/REPO-SETUP.md` and `INCIDENTS.md`.

## What this is

A custom web application for **Cleveland Business Mentors (CBM)**. It hosts
branded, multi-step wizard **intake forms** whose submissions create linked
records in EspoCRM (the system of record), plus a suite of **staff and mentor
tools** over that same CRM.

This repo owns the *application*, not the business definition of the process.
The Client Intake process is defined by **MN-INTAKE** in the
`dbower44022/ClevelandBusinessMentoring` repo; the Requirements Spec here is
kept aligned to it by carry-forward.

### The five public intake forms

The **orchestrator module is the source-of-truth mapping** for each form.

| Form | Creates |
|---|---|
| **client-intake** | Account → Contact → CClientProfile → CEngagement |
| **volunteer** | Contact (`cContactType=["Mentor"]`) → CMentorProfile, optional in-memory resume |
| **info-request** | Contact (`Prospect`) + Account when a company is given + a `CInformationRequest` |
| **partner** | Account (`cCompanyType=["Partner"]`) → Contact → CPartnerProfile (`Candidate`) |
| **sponsor** | Account (`cCompanyType=["Sponsor"]`) → Contact → CSponsorProfile |

Cross-form behaviour worth knowing before changing an orchestrator:

- **"Door" is retired (ruling 41).** Where a record came from is its
  **Lead Source** (the three imports, the five public forms, event
  registration, the info mailbox). The intake forms, the webinar page and
  the postcard landing page are **public forms**. A record from an outside
  source is a **lead**. The staff screens that create records are not an
  outside source and create no lead (ruling 48). Doug's 10-18-26 rule still
  binds them: a rule meant for every place a record enters is written as
  "every public form and every staff screen that creates records"
  (wording approved by Doug 10-19-26).

- **Company type is `cCompanyType`, never `cAccountType`.** The Account entity
  is presented as **Company**; `cAccountType` is gone from both CRMs. Valid
  options are `Client / Sponsor / Partner / Other` — the sponsor value is
  `"Sponsor"`, NOT `"Donor/Sponsor"`, and **EspoCRM rejects an invalid multiEnum
  outright** (the create 400s, nothing written). See
  [[prod-account-caccounttype-missing]].
- **A company the CRM already knows GAINS the new role** (v0.236.0,
  Doug's ruling 2026-10-07): every public form and staff screen that
  find-or-creates a Company — the four public forms and the Partner/Funder
  quick-add — calls `core/crm_upsert.merge_company_type` on a match,
  appending its own
  `cCompanyType` value and never removing one. Best-effort: a refused merge
  is logged, never fatal. A funder's company applying as a partner used to
  stay typed `Sponsor` only. **The Contact's `cContactType` is deliberately
  NOT merged** — null-fill only, a person's type is curated data.
- **A company that exists at a DIFFERENT web address HOLDS the submission**
  (v0.238.0, Doug's ruling 2026-10-07): client intake, partner and sponsor
  raise `core/crm_upsert.CompanyConflict` on a matched company whose stored
  website disagrees with the submitted one (`website_key` comparison — the
  quick-add refuses with a message; a public form cannot, so it holds). The
  row goes to **`held_company`** before any record is written, and Submission
  Admin resolves it — *Same company* (website set aside) or *Different
  company* (a qualified name) — through **`delivery_overrides`**, merged
  over the captured payload at delivery; the payload itself is never
  rewritten. Plan: `prds/company-website-hold-plan.md`.
- **Repeat submitters null-fill, never overwrite** (one exception, v0.278.4,
  Doug's ruling 10-22-26: a **ticked consent or opt-in box sets `true` over a
  stored `false`**, never the reverse — `find_create_or_fill(true_wins=…)`,
  passed by every public door) —
  `core/crm_upsert.find_create_or_fill` reuses an existing Contact and backfills
  only empty fields. `CClientProfile` is find-or-create too (matched on
  `linkedCompanyId`): it used to be an unconditional create, and because
  `linkedCompany` is a **hasOne**, a second profile silently moved the company
  and contact off the first.
- **A volunteer who already has a mentor profile is held, not delivered**
  (v0.401.0, `VOLUNTEER_PROFILE_HOLD`, off by default; Doug 12-05-26; on at
  the Association and in Cleveland's production since 12-08-26): the
  volunteer form raises `core/crm_upsert.MentorProfileConflict` before any
  write when the Contact with that email links a mentor profile or a
  profile's CBM email is that address — a second profile would take the
  first one's Contact link. Submission Admin: *Make a second profile
  anyway* (a BMA-email match only — a Contact match would take the
  Contact's link, v0.402.1) or Discard. A staff-only field (`STAFF_ONLY_FIELDS`) is reset on
  every public POST.
- **Near-duplicate submissions are held, not delivered** — same form + same
  email inside `DUPLICATE_HOLD_SECONDS` (default 24h) is captured with status
  `held_duplicate` for review in Submission Admin. Fails open; `=0` disables.
- **info-request** appends to an existing contact's description on a repeat
  email (needs the Contact *edit* grant, which the API user has).
- Consent is one checkbox writing three Contact bools (`cTermsOfUseAccepted`,
  `cPrivacyPolicyAccepted`, `cCodeOfConductAccepted`) plus
  `CMentorProfile.mentorCodeAccepted` / `ethicsAgreementAccepted` on volunteer.
- Volunteer's `contact_preference`, `currently_employed` and `how_did_you_hear`
  are **required in the form only** (frontend `required` + `checkValidity()`),
  deliberately NOT in the Pydantic schema — a direct API call may omit them.
- **A partner's intake link credits them as the referring partner**
  (v0.255.0, Doug's requirement 2026-10-12, link form ruled **the CRM id**):
  `client-intake/?partner=<CPartnerProfile id>` rides a hidden field and the
  captured payload (`referring_partner_id`); delivery writes
  `CEngagement.referringPartnerId` after a validate-or-drop read (an unknown
  id drops the attribution, never the submission) and appends a notes line
  saying the LINK did it. The banner and the *Partner Referral* preset come
  from the public name-only lookup `GET /api/client-intake/partner/{id}`,
  which 404s on anything it cannot resolve. The link itself is on the
  partner's Details tab (`DomainConfig.intake_link_form`), derived from
  `APP_BASE_URL`, never stored.
- Every input collected across all five forms maps to a real CRM field; nothing
  is silently dropped. Record: `field-mapping-completion-plan.md`.

## Deployment

Four DigitalOcean App Platform apps build `main` from
`dbower44022/cbm-client-intake` — **a push deploys the Association's test
system, crm-test AND prod.** Full runbook: `DEPLOYMENT.md`; plain-language
console companion: `STAFF-DEPLOYMENT-GUIDE.md`.

**The test system is the Business Mentors Association's** (Doug's decision,
option A, 11-14-26): every feature is switched on and checked there first,
not on crm-test. Its application left the release train that day
(`~/.config/cbm-bma/track-main.sh`; undo in that script's header).

| Env | Root URL | CRM | App ID |
|---|---|---|---|
| **test — the Association** (`bma-intake`, doctl context `bma`) | https://apps.businessmentorsassociation.org/ | crm.businessmentorsassociation.org | `1944c6a4-ac65-4982-bad1-d3f637d91fb5` |
| **prod** | https://apps.clevelandbusinessmentors.org/ (custom domain, primary) | production | `aa1ddf69-f359-4b53-91ba-035cbed7bd53` |
| **crm-test** (no longer the test system) | https://cbm-client-intake-svxs3.ondigitalocean.app/ | crm-test | `509b4370-b9ca-42c7-b251-04d6820fe88e` |
| **dev** (`lobster-app`) | https://lobster-app-w6h5m.ondigitalocean.app/ | none — dry-run | `b3b28113-6113-4ba7-ae99-efd5ea633fcd` |

- **The Association's `/healthz` says `environment: production`** (its CRM
  address does not contain `crm-test`), so its footer reads *(Production)*.
  That is the derivation, not a mistake; `OPEN-ITEMS.md` #85.
- **The Association's CRM does not reset nightly** — its restore runs on
  demand (`~/.config/cbm-bma/sandbox.sh restore`), so test records stay
  until someone restores it. It also holds the training data and is reached
  by the chapter demo website.

- Config lives in **gitignored overlays**: `.do/app.prod.yaml` (crm-test) and
  `.do/app.prod-crm.yaml` (prod), applied with
  `doctl apps update <app-id> --spec <file>`. **Regenerating an overlay from
  `doctl apps spec get` encrypts plaintext secrets into `EV[…]` blobs** — save
  any creds you still need locally first ([[overlay-regen-encrypts-secrets]]).
  **Backups of an overlay are secrets too** — `.do/*.bak*` is ignored since one
  published production's `APP_ENCRYPTION_KEY` (2026-09-14, found 09-23,
  `OPEN-ITEMS.md` #33; the key was replaced 11-04-26). Never `git add`
  anything under `.do/` but `app.yaml`. **The local production overlay is
  stale** — build a `doctl apps update` from `doctl apps spec get`, not from it.
- **Rotating `APP_ENCRYPTION_KEY`**: the setting accepts `NEW,OLD` (encrypt
  with the first, decrypt with any); `scripts/rotate_encryption_key.sh` in the
  web container re-locks every stored secret, `scripts/encryption_key_spec.py`
  builds the spec from the live one; both print fingerprints, never a key.
  **Never rotate crm-test's key** — its nightly reset restores data locked
  with it.
- Each app runs a **web** component and a **`delivery-worker`** (`python -m
  worker`), plus a **PRE_DEPLOY `migrate` job** (`alembic upgrade head`).
  Alembic is the sole schema authority — there is no boot-time `create_all()`,
  so a fresh environment must migrate before first boot.
- `/healthz` reports version, environment, `dryRun`, `durableStore` and a
  worker-liveness block. It is the deploy marker. Since v0.214.0 it also
  answers the other two version questions the chapter network needs:
  **`releaseTag`** (which *promotion* this is — read from **`release-tag.txt`**,
  which `scripts/cut_release.sh` writes into the commit the tag names, since a
  container has no `.git`. Honoured **only when it matches this build's
  version**, so an untagged build and every commit after the cut report null
  rather than the last release that went by; `RELEASE_TAG` in the environment
  still overrides it, and no deployment should need to) and **`crmConfig`** (what configuration the CRM behind it
  holds, read from `CNetworkStandard`). The `crmConfig` probe is a cached
  background read — **`/healthz` still never pings the CRM** — ships dark
  (`CRM_CONFIG_REFRESH_SECONDS=0`), and reports `absent` / `forbidden` /
  `unreachable` as three distinct states, because collapsing them turns a
  lost API grant into "the CRM is missing an entity".
- **Which component gets which flag matters**: the worker runs the delivery
  loop, monitoring, Gmail sync, Drive reconciliation, transcripts and receipt
  sweeps; the web process runs everything user-facing plus worker-liveness
  watching. Getting this wrong is a common cause of "the feature is on but
  nothing happens."
- **The chapter apps (Boston, Lakeside) track the `release` branch with
  `deploy_on_push: true`** (read from their live specs 10-24-26; the
  Association's tracks `main` since 11-14-26). Updating
  a chapter is `./scripts/cut_release.sh` on a clean `main`, then
  `git push origin <tag> release` — and **that one push deploys every
  chapter at once**, Boston's production included. The train is Sunday
  17:00 UTC (ruled 2026-08-26); `scripts/promote.py <app-id> --status`
  shows what each app runs and tracks.
- **There is no branch-level review gate** — all four apps track `main` with
  `deploy_on_push: true`, so one push builds the Association, dev, crm-test
  AND prod. The gate is the **feature flag**: build it dark (default off),
  switch it on at the **Association's System Settings** (`/setup`), review
  live there as a **real non-admin** in the relevant team (admins bypass
  ACL), then add the var to the prod overlay. Rollback is flipping the
  flag back, not reverting code. Runbook: `DEPLOYMENT.md` § *Reviewing a change
  before it reaches production*.
- To run a script inside a deployed container (the only way to reach prod
  secrets), see [[do-app-console-scripting]]. Admin CRM creds are on **web**
  only.
- **The CRM droplets pin their EspoCRM image to an exact tag** (since
  10-22-26): **Cleveland production `espocrm/espocrm:10.1.5-fpm` since
  12-06-26** (Advanced Pack 3.14.6; Google Integration removed), **the Association and
  Boston `10.1.5-fpm` since 12-06-26**, Lakeside `10.0.10-fpm`, crm-test
  `9.3.10-fpm` (never upgraded: it is shut down once the Association is fully
  tested, Doug 12-06-26). **A 9.3 CRM mounts the
  whole `/var/www/html` ("legacy" layout), which EspoCRM 10's images will not
  upgrade:** moving one to 10 is `scripts/migrate_espocrm10_layout.sh`, to
  Boston's `persistent/`+`ephemeral/` layout, after Advanced Pack ≥ 3.13 and
  `scripts/fix_espocrm_file_owner.sh` — the whole order and its traps are
  `prds/espocrm-10-upgrade-plan.md` §§ 10–12. A patch or a minor
  version goes through Server Administration's *Apply a CRM patch* on a
  server running agent 1.4.0 or later (Cleveland's production and the
  Association since 12-07-26); Boston's server, until its agent is
  reinstalled after a release, through `scripts/upgrade_espocrm10.sh`
  (plan phase 8, `OPEN-ITEMS.md` #103 (a)). Cleveland
  production's database is pinned by digest and sits behind a DigitalOcean
  firewall.

**⚠️ crm-test reverts to a fixed snapshot every night.** It doubles as the
training sandbox, and since 2026-08-22 a nightly reset runs in two halves — the
CRM at **04:00 UTC** (droplet cron) and the app's own Postgres an hour later
(the `delivery-worker`, `SANDBOX_NIGHTLY_RESET`). **Anything you create or edit
on crm-test during the day is gone by morning**, so a live verification left
half-finished overnight has to start again. The two halves are an hour apart, so
**between 04:00 and 05:00 UTC app rows outlive the CRM records they point at** —
a submission whose `CInformationRequest` has already been restored away is the
normal case there, not a defect (see the 403-vs-404 gotcha). Pause a night with
`touch /var/www/espocrm/.sandbox-hold` on the droplet (CRM half only — clear the
worker flag too if the app-side data matters). **Attachment uploads failing on
crm-test only** (`POST /Attachment` 500, *Permission denied for data/upload*)
means the restored upload folder is owned by the wrong uid — the reset used to
hard-code `1000:1000`; it must be the container's `www-data` (33)
([[sandbox-reset-upload-ownership]]). What survives by design: the CRM
team's Entity Manager work (it lives in files, and the reset rebuilds from it),
the `/setup` overrides in `app_setting`, roles, teams, email templates and the
integration credentials. Runbook: `SANDBOX-RESET.md`; the training data and its
showcase records: `training/training-guide.md` and `training/demo-records.md`.

## Commands

```bash
uv sync                                  # install deps (uv-managed; package = false)
uv run uvicorn main:app --reload --port 8000   # run locally -> http://localhost:8000/
uv run pytest -q                         # tests
docker build -t cbm-intake . && docker run --rm -p 8099:8080 cbm-intake  # prod-like run
./scripts/deploy.sh                      # deploy to DO App Platform (see DEPLOYMENT.md)
uv run python scripts/sync_form_options.py          # dry-run: form dropdowns vs live CRM enums
uv run python scripts/sync_form_options.py --write  # apply the sync (review the git diff)
uv run python scripts/publish_docs.py               # check every docs-site twin for drift
uv run python scripts/publish_docs.py --publish training/training-guide.md   # publish one
uv run python scripts/render_deployment_guide.py    # chapter deployment guide: YAML steps -> guide/ (--check in CI)
```

## Architecture

A shared core hosts any number of per-form packages, plus one package per
staff/mentor tool.

- `main.py` — composition root: `create_app([...SPECS])`.
- `core/` — the only place that holds EspoCRM credentials.
  - `app.py` — FastAPI factory. Per form: `POST /api/{slug}/intake` + `/{slug}/`.
    Also `GET /` (portal, or the form index on dev), `GET /healthz`, `/shared/`.
    Honeypot (`company_url`) and submission-token idempotency live here.
  - `espo.py` — `EspoClient` (real) and `DryRunEspoClient`. All calls funnel
    through `_request`, which sends through **one process-wide connection
    pool** (`shared_http`, closed by the lifespan / worker exit — v0.245.0;
    a per-call client cost a TLS handshake on every CRM call), serves
    metadata / layout / i18n / enum-option reads from a **process-wide cache
    for `CRM_METADATA_CACHE_SECONDS`** (60; keyed by CRM + caller identity;
    v0.246.0 — ARMED only by `create_app` and `worker.main`, so a script's
    read-back after a CRM build stays exact) and wraps httpx transport failures as
    `EspoTransportError(EspoError)` so every `except EspoError` net covers CRM
    outages. `forbidden_hint` turns a 403 into a message naming the exact denied
    entity and operation.
  - `config.py` — `pydantic-settings`. **All settings default** and
    `espo_dry_run` defaults to `True`, so the app boots with zero env vars.
  - `store.py` — the durable submission store (V2). `receipts.py` — the
    CIntakeSubmission receipt engine. `resumable.py` — `ResumableClient`, which
    makes delivery replay-safe. `action_log.py` — staff-action history.
    `admin_client.py` — the shared provisioning-admin login + token cache.
  - `crm_upsert.py`, `enum_filter.py`, `phone.py`, `stream.py`, `monitoring.py`,
    `schema_contract.py` — the CRM-boundary helpers described under Gotchas.
  - Integration clients: `gmail.py`, `gcalendar.py`, `gdrive.py`, `gmeet.py`,
    `fathom.py`, `zoom.py`, `google_directory.py`.
- `forms/<name>/` — `schemas.py`, `orchestrator.py`, `frontend/`, and `SPEC`.
- `frontend/shared/` — `tokens.css` (CBM design tokens), `wizard.css/js`,
  `busy.js`, `richtext.js` + vendored Jodit, `quickmail.js`,
  `conversation.js/css`, `charts.js/css`, `phone-format.js`.

The frontend is plain HTML/CSS/vanilla JS — **no build step**. The wizard posts
to its own origin, so CORS is not in the request path; `ALLOWED_ORIGINS` only
matters if a separate frontend origin is ever introduced.

### Environment indicator

Every page names the deploy target in the footer after the version —
`v0.187.0 (Production)` / `(Test)` / `(Dev)`. **Derived server-side**, not
configured per deploy: `Settings.environment` returns `dev` when `espo_dry_run`
is on, `test` when `espo_base_url` contains `crm-test`, else `production`
(`ENV_LABEL` overrides the wording). Surfaced on `/healthz`. Forms read it via
`frontend/shared/footer.js`; the landing page renders it server-side.

Note the footer reads `/healthz` (the **server**), so a stale cached `app.js`
shows the new version with old behaviour — hard-refresh before diagnosing
([[footer-version-stale-js]]).

### Form dropdown lists — static, synced from the CRM on demand

Each form's `frontend/options.js` ships hand-curated static lists (forms stay
fast and stateless — no CRM call at page load). CRM-backed arrays are wrapped in
sentinel comments and refreshed by `scripts/sync_form_options.py`:

```js
// >>> crm-enum key=industryExperience field=CMentorProfile.industryExperience — generated; do not hand-edit between the markers.
industryExperience: [ ... ],
// <<< crm-enum
```

The marker is self-describing (no mapping duplicated in the script) and supports
`exclude="A|B"`. Default run is a **non-destructive dry-run** that exits
non-zero on drift, so it doubles as a CI check; `--write` applies, then review
the diff and commit. 16 lists across 4 `options.js` files, from 14 distinct
`Entity.field` sources, are managed today. The static file serves **both**
deploys, so synced values must be valid on crm-test *and* prod — the dry-run is
also how you catch the two CRMs diverging. To check prod, override
`ESPO_BASE_URL`/`ESPO_API_KEY` for one run (read-only metadata GETs).

A value outside the live enum would 400 the create, but the orchestrators'
`EnumSanitizer` drops it first — so the real symptom of drift is a field
silently storing nothing.

## The V2 reliability platform — `prds/v2/`

Never lose a submission, keep working when the CRM is down, deliver exactly once
with retries, alert on trouble. **Live in production.** Specs in `prds/v2/`.

- **Durable capture** — with `DATABASE_URL` set, every submission is written to
  Postgres BEFORE any CRM call and idempotency is enforced by the
  `uq_submission_form_token` unique key. Empty `DATABASE_URL` ⇒ exact V1
  behaviour.
- **Async delivery** (`ASYNC_DELIVERY`) — the endpoint returns
  `received`+`reference` on capture; the worker claims due rows
  (`FOR UPDATE SKIP LOCKED` with a **lease**, so a worker that dies mid-delivery
  is reclaimed rather than stranding the row), delivers via the orchestrators,
  and retries transient failures with backoff (1m/5m/30m/2h/6h → then
  `needs_attention`). **4xx is permanent.** Delivery is **resumable** —
  `ResumableClient` records each create/upload in the `progress` column and
  skips it on retry, so a half-finished chain converges to one complete set and
  a re-drive resumes rather than duplicating.
- **Monitoring** — the worker runs periodic alerting (backlog, oldest pending,
  stranded leases, open failures) and a **schema-drift check** against
  `core/schema_contract.py`. Alerts go to `ALERT_EMAIL_TO` via the Gmail
  delegation, or `ALERT_WEBHOOK_URL`, else a WARNING log. The web process
  watches the worker heartbeat.
- **Rollback is instant** via the overlay: `ASYNC_DELIVERY=false` → synchronous;
  drop `DATABASE_URL` → V1.
- **Gotcha:** DO's `DATABASE_URL` ends in `?sslmode=require`, which asyncpg
  rejects — `core/store.make_async_engine` strips `sslmode`/`channel_binding`
  and sets SSL via `connect_args`.

Alerts count only **open** failures (`needs_attention` AND not closed), so
closing a submission in Submission Admin actually clears the recurring email.

## Portal + authentication — `/`

The root of both staff-stack apps is an **authenticated portal** (`portal/`).
One CRM login (`POST /api/portal/login` → EspoCRM `App/user`) puts the user's
token in a shared signed session cookie (`assignments.auth.SESSION_KEY =
"staff_user"`), and **every app reads and writes as that user**, so EspoCRM
enforces their ACL and records them as modifier. The dev app (no
`SESSION_SECRET`) keeps the old public form index.

- **Each app enforces its own team gate per request** — the portal listing is
  convenience, not the security boundary. 401 → the frontend redirects to
  `/?next=<app>`; 403 names the required team; admins always pass.
- **Gate by Team, not Role.** A regular user's own token can read its
  `teamsNames` but NOT its `rolesNames` ([[crm-test-assignment-acl-fields]]).
- Membership is **re-read from the CRM on every session restore**, and staff API
  requests re-check when the session stamp is older than
  `MEMBERSHIP_REFRESH_SECONDS` (default 900) — so a team granted after sign-in
  works without a re-login, and a dead token clears the session.
- Portal tiles open apps in **stable named browser tabs**, so re-clicking reuses
  the tab. Also on the portal: a Documentation link (`DOCS_SITE_URL` →
  docs.clevelandbusinessmentors.org), attention badges, the analytics dashboard
  panel, and the birthday overlay.
- "Forgot your password?" proxies EspoCRM's own unauthenticated
  `User/passwordChangeRequest` — the CRM matches, throttles and emails its
  standard recovery link; the app never sees or sets a password.
- **A page acts only as the person it was opened for** (`SIGNIN_GUARD`,
  v0.403.0, `core/signin_guard.py`): the server names who it served, and
  `busy.js` sends that back and covers the page with a pop-up when the
  browser's sign-in changes in another tab. A new staff page gets it from
  `busy.js` and `textsize.js` with no work of its own; never send
  `X-CBM-As-User` by hand.
- **The new home page** (`HOME_V2`, off by default; plan
  `prds/home-page-plan.md`): a second view inside `portal/frontend/index.html`
  drawn by `home.js`, which moves the events rail and the analytics panel in
  by element id. Its look is `frontend/shared/panel.css`, the shared panel
  standard for every screen reworked after it. **Today and My clients read
  `GET /api/portal/home/mentoring`**, which calls Client Management's own
  `sessions.service.list_records` as the member — never a second way to
  find a mentor's engagements. **Reminders (was Needs you) reads `GET
  /api/portal/home/needs`** (phase 3): its rules are `portal/needs.py`, it
  shares that same engagement read for 20 seconds per sign-in, and its
  staff rows are the attention counts (`_attention_items`), so the bar's
  badges show only when its read fails. **At the chapter reads `GET
  /api/portal/home/chapter`** (phase 4): rules in `portal/chapter.py`; the
  year's figures and the running call campaigns are kept for the whole
  application for 15 minutes (`_shared`), read with the chapter-wide key;
  the Analytics dashboard sits in its own last panel. **The header bar is
  sticky and sits in `<body>` beside the view** (v0.352.0), so the footer
  cannot push it off. **Chapter News** (`CHAPTER_NEWS`, phase 5; package
  `news/`): who sees an item is `news/rules.py` alone — never re-filter
  news elsewhere; everything runs under the org-wide key (members' receipts
  and publishers' items alike, the publisher gate is
  `NEWS_PUBLISH_ALLOWED_TEAMS`); the member's renderer
  `frontend/shared/news.js` also draws the publisher's preview. The CRM
  record types exist on the Association's CRM only.
- **The events rail and the member page** (`PORTAL_CALENDAR`, off by
  default): what the rail selects is `events/service.portal_calendar` +
  `events/visibility.py` — never re-filter in the portal. Detail in
  `events/CLAUDE.md`.

**Team gates** (each an env var, listed with its default):
`ASSIGN_ALLOWED_TEAMS` = Client Administration Team · `MENTOR_ADMIN_ALLOWED_TEAMS`
= Mentor Administration Team · `MENTOR_PROFILE_ALLOWED_TEAMS` = Mentor Team ·
`SESSION_MENTOR_ALLOWED_TEAMS` = Mentor Team · `SESSION_PARTNER_ALLOWED_TEAMS` =
Partner Management Team · `SESSION_SPONSOR_ALLOWED_TEAMS` = Sponsor Management
Team · `OPS_ALLOWED_TEAMS` = Marketing Admin Team · `WORKSPACE_ALLOWED_TEAMS` =
Mentor Team · `ANALYTICS_VIEW_ALLOWED_TEAMS` / `ANALYTICS_ADMIN_ALLOWED_TEAMS` =
Analytics Admin Team · `SYSTEM_MANAGEMENT_ALLOWED_TEAMS` = System Management
Team (the activity page; the team's name awaits Doug's ruling, #66).

## The applications

Every staff/mentor tool follows the same shape: a package with `service.py`
(the CRM logic and the **field whitelist**), `router.py` (endpoints, gate, the
`_crm_failure` mapping), and `frontend/` (vanilla JS, no build). A recurring
pattern worth knowing before adding a field anywhere: **one declared field spec
serves as BOTH the form layout and the server-side update whitelist**, and
enum options + required flags are read **live from CRM metadata** so the CRM
stays the source of truth.

### Client Administration — `/assignments`

Staff-only (page title "Client Administration"; the package and route stay
`assignments`). Lists `CEngagement` records and assigns each to a mentor.
**Detail: `assignments/CLAUDE.md`.** Rules other packages rely on:

- **Client counts are app-computed from `CEngagement`, never the CRM's own
  `currentActiveClients`/`availableCapacity`.** `ACTIVE_CLIENT_STATUSES` =
  Active, Assigned, Pending Acceptance and On-Hold (Doug's ruling
  2026-09-29), the same set Analytics uses.
- **Assign merges `assignedUsers`, never overwrites** — an overwrite silently
  revokes co-mentor access. Assign needs `User: read` on the acting role.
- **An engagement's mentor changes only through Assign / Reassign**, which
  re-home contacts, client profile, company and sessions. Never a plain
  `mentorProfileId` write from another screen.

### Mentor Administration — `/mentoradmin`

Staff-only. The mentor roster plus a detail screen editing any whitelisted
`CMentorProfile` field. Staff reference: `mentor-administration.md`.
**Detail: `mentoradmin/CLAUDE.md`.** Rules other packages rely on:

- **`EDITABLE_FIELDS` is both the layout and the update whitelist**, and Save
  sends only changed fields.
- **Provisioning runs in two stages keyed on `mentorStatus`** (Doug's ruling
  2026-08-17): `Accepted-Provisional` creates the Google Workspace account and
  then advances the record to `Provisional`; `Approved` / `Active` creates the
  EspoCRM login and never writes the status.
- **EspoCRM makes User creation admin-only**, so the login half runs as the
  dedicated admin service account (`ESPO_PROVISION_*`, via
  `core/admin_client.py`); staff stay non-admin.
- **A mailbox create yields a temporary password a human must relay**, so no
  sweep or background job ever creates one — sweeps report only.

### My Mentor Profile — `/mentorprofile`

Mentor self-service (Mentor Team, not staff-only): a mentor edits their OWN
profile + linked Contact, with a live preview that is an **exact reproduction of
the public website mentor page** — the Elementor HTML and CSS were copied
verbatim from the live site into `mentorprofile/frontend/`. **Keep the marked
block in styles.css in sync if the website template changes.** Rendered at the
site's 1200px desktop width and scaled to fit; the mobile media block is
deliberately omitted.

- **The shared preview** (`MENTOR_PREVIEW_SHARED`, off by default; on at the
  Association since 11-16-26, never planned for Cleveland's production for
  now): the preview is drawn by the chapter website's own mentor profile,
  `website/content.profile_html`, from the mentor's unsaved values
  (`POST /mentorprofile/api/preview`). That function is the ONE drawing of a
  mentor profile — change the website profile there, never in a copy
  (decision 4.5 of `prds/chapter-website-plan.md`, answered B 11-16-26).
- **Always "me"** — no record id from the client. Every endpoint resolves the
  caller's own profile server-side via `resolve_manager_profile`.
- **`PROFILE_FIELDS`** is the layout + whitelist and is deliberately
  **non-administrative**: status/type, compliance, dues, cbmEmail and departure
  are NOT in it, and smuggled changes are dropped. The page has no width cap.
- Photo upload is base64 JSON → Attachment → `profilePhotoId`; display proxies
  through the app (`GET /photo`) because the browser can't reach the CRM.
- Also hosts the **email-signature editor** (EspoCRM `Preferences.signature`),
  whose toolbar carries the Insert-logo button (`ORGANIZATION_LOGO_URL` — see
  the CBMRichText convention); uploaded/pasted images stay refused because
  recipients can't reach them.
- The `description` field is surfaced here as **"Personal interests"** — it is
  what the directory's mentor profile page shows to fellow members, and this is
  the single edit surface for it.
- The page-slot ↔ CRM-field mapping for the WordPress feed is in
  `cmentorprofile-summary-field.md`.

### Session Management — `/mentorsessions`, `/partnersessions`, `/sponsorsessions`

User-facing titles: **Client Management**, **Partner Management**, **Funder
Management** ("Funder" is display wording only; the CRM entities stay
`CSponsorProfile` etc.). One engine (`sessions/service.py`), one router factory
(`sessions/router.make_router`) and one shared frontend; the three domains
differ only by `sessions/config.py:DomainConfig`. Managers record meetings as
`CSession` records. **Detail: `sessions/CLAUDE.md`.** Rules other packages
rely on:

- **Partner and Funder Management never differ** (Doug 2026-10-11): build
  every capability for both at once, one code path keyed by `DomainConfig`.
- **Managers are `CMentorProfile` records** whose `assignedUser` is their
  login, matched in Python — never a `where` on `assignedUserId` (prod's field
  ACL forbids it).
- **A company can carry many partner profiles and many funder profiles; a
  client never has two client profiles** (Doug's ruling 2026-08-16).
  `CClientProfile.linkedCompany` stays `hasOne` on purpose — do not "fix" it.
  The guard is `forms/client_intake/orchestrator._find_or_create_client_profile`.
- **Staff screens that create a company or contact follow the public forms'
  rules**: a same-named company is reused and gains its `cCompanyType` value
  merge-only; a same-named company at a different website is refused here
  (held on a public form); a known email is reused, never duplicated; a new
  contact or company is stamped with its creator and the domain team.
  **A company name typed but never picked is never created silently, never
  dropped** (Doug's rulings 10-30-26): one exact match is used; otherwise
  the screen asks "… isn't a company we know. Create it?" with the name
  editable — the Add a partner / funder dialog and the email composer's
  new-contact row alike, one rule (`qaddCompanyIntent` / `companyIntent`,
  kept identical by a test).
- **Co-mentor visibility needs both** the `engagements` reverse link and the
  co-mentor's User in the engagement's `assignedUsers`.
- **An engagement's mentor is changed only in Client Administration.**

### Submission Admin — `/ops`

Marketing Admin Team. A multi-admin review-and-respond workspace over the
durable store. **Detail: `ops/CLAUDE.md`.** Rules other packages rely on:
**only ONE info@ poller may run** — setting `OPS_MAILBOX` on both
environments double-captures; sends go as `OPS_MAILBOX`; machine words like
`pending`/`needs_attention` never render.

### History tab and activity page — `core/history.py`, `/activity`

Mentor login integrity steps 5–6 (`RECORD_HISTORY_TAB`, `ACTIVITY_PAGE`,
both off). One engine, `core/history.py`, and one panel,
`frontend/shared/history.js`, serve the History tab in Mentor
Administration, Client Administration, Partner and Funder Management and
Event Administration, and the cross-record activity page. **Never in
Client Management** — the sessions endpoint refuses the mentor domain on
the server. `CActionLog` is the authority for application actions; the
CRM's own Create/Update/Assign notes fold into a row with the same person,
minute and fields. **Every write in those applications records old and new
values in `CActionLog.details["fields"]`**, each as `{"from", "to"}` —
never `old`/`new`, which the panel does not show (v0.391.1) — (ruling
Q5.4, via `history.snapshot` / `field_details`); stream notes stay value-free. A new
write there must do the same, or its CRM note shows as "In the CRM
directly". Detail: `mentoradmin/CLAUDE.md`.

### Server Administration — `/servers`

A chapter's CRM server watched from the application by an agent installed on
it (`prds/server-admin-plan.md`), dark behind `SERVER_ADMIN`. System
Management Team sees; only CRM administrators change anything. **Detail:
`servers/CLAUDE.md`.** The agent only ever connects outward and runs only
named actions, never a command.

### User Administration — `/users`

CRM user accounts examined, created, edited, deactivated and checked from
the application (`prds/user-administration-plan.md`), behind `USER_ADMIN`
(on at the Association, Boston and Cleveland's production). **CRM administrators only, with their own
sign-in** (ruling U1). **Detail: `users/CLAUDE.md`.**

### My settings — `/mysettings`

Every signed-in member's own settings (`prds/member-settings-plan.md`,
rulings MS1 to MS7), dark behind `MEMBER_SETTINGS`; opened from the menu
under the member's name. **Detail: `mysettings/CLAUDE.md`.** Each setting
is saved by the endpoint that owns it; name, phone and photo have one edit
place (My Mentor Profile for a mentor); the CRM decides who may edit their
own sign-in; a password is never logged, stored or echoed.

### Workspace Directories — `/directory`

Browsable grids over Companies, Contacts, Mentors and Partners, gated by
`WORKSPACE_ALLOWED_TEAMS`. **Grid columns and the detail pop-up arrangement are
read LIVE from the CRM's own layouts** (`{entity}/layout/list` and
`/layout/detail`) so they match the CRM and auto-sync — nothing hardcoded
([[espo-layout-api-readable]]). Toolbar is the filters (one drop-down list each, as in Available Mentors;
Doug 12-06-26) · Search · View/Edit. The Mentors grid lists members too.

- **Contacts get a full record page** (`/directory/contacts/record/{id}`) with
  Overview + Communications, the latter scoped to **only the signed-in user's own
  conversations** (filtered server-side).
- **Mentors get a rich read-only profile page**
  (`/directory/mentors/record/{id}`) — a warm internal "get to know your
  colleague" view, deliberately not the CRM pop-up and not the public website
  look: hero, professional lane, "Get to know them" (interests, birthday
  month+day, spouse, city), mentoring availability with a slot bar, and
  reach-out links. Editing lives in My Mentor Profile. Guide:
  `mentor-directory.md`.
- Availability is computed under the **org-wide API key** (a peer mentor can't
  read another's engagements as themselves; it's a non-sensitive aggregate).
- Composite `address` fields must be composed from sub-fields — reading them as
  one attribute returns empty.

### My Email — `/myemail`

One inbox across every record the manager handles — scope is the
`CMentorProfile` reverse links (owned + co-mentored, all three domains),
deliberately NOT ACL-wide. Rows carry record chips, unread state, and
awaiting-reply / delivery-failed chips. The thread modal's reply path is "Open
in record — reply there"; full compose lives on the record page.

### Analytics — `/analytics`

**Detail: `analytics/CLAUDE.md`** (the upgrade's modules, `analytics/fiscal.py`, and the Analytics agent's rules).
A **metric library → panels → pages** engine, gated by `ANALYTICS_ENABLED`.
Live on both environments. User guide: `analytics-guide.md`; activation runbook:
`ANALYTICS-SETUP.md`; design record: `prds/analytics-app-plan.md`.

- Four result shapes — `scalar` / `series` / `breakdown` / `rows` — each tied to
  one panel renderer. Charts are **hand-rolled SVG/HTML** in
  `frontend/shared/charts.js` (Doug's decision: no charting library).
- **Hybrid caching**: cheap counts run live off the EspoCRM list `total`
  envelope; sweeps are cached in `analytics_cache`. A metric error degrades to
  an "unavailable" panel, never a 500.
- System metrics compute under the **org-wide API key** (the team gate and
  per-panel visibility are the boundary). **Record-scoped metrics always run
  live as the user, never cached** — a shared per-record cache would leak scope.
- **Authoring is self-serve** — admins build metrics (entity + filters +
  aggregation, with live preview) and compose pages in-app, no deploy.
- **Built-ins are defaults**: a DB page or metric with the same key overrides
  the built-in, and deleting a built-in writes a `source='suppressed'` marker.
  The three operational metrics read the app's own data and so aren't
  builder-editable.
- **Rankings are a builder measure, `rank`** (`prds/ranking-metrics-plan.md`,
  rulings RK1 to RK4): a breakdown, highest first, ranked by a link or one
  step further (a session reaches its mentor only through its engagement),
  following the page's date range when a date is chosen, with optional
  co-mentor credit. **Every builder measure over Sessions leaves out
  Ambassador Contacts** (v0.393.0), not only rankings.
- **The Manage view keeps Doug's action rules** (v0.394.0, v0.395.2): each
  row has an Edit button and Other actions ▾, every action opens a pop-up
  (`confirmAction`), never the browser's confirm or alert, and no button is
  styled as a link — a test fails otherwise. Its messages go through
  `notice()`, which writes into the open pop-up or the Manage view; the
  dashboards' notice line is hidden there.
- **A dashboard's `scope` IS its location**, one dashboard per record type,
  enforced at save. **All seven record views host one** — Mentor / Engagement /
  Partner / Funder / Contact / Company / Client, each with a starter dashboard.
  Company got a real record page of its own
  (`/directory/companies/record/{id}`, sharing `record.html` with View Contact
  but without Communications); Client has no screen by ruling — its dashboard
  renders as a second section on the **engagement** Analytics tab, keyed off
  `clientProfileId` in the session-detail payload.

### System Settings — `/setup`

**EspoCRM admins only** (not a team gate). Changes this deployment's runtime
settings from the browser; gated by `SETUP_ENABLED` + a database; live on both
environments. Runbook: `SYSTEM-SETTINGS-SETUP.md`; rulings:
`prds/system-settings-plan.md`. **Detail: `setup/CLAUDE.md`.** Rules other
packages rely on:

- **Env is the default, the DB row is the override**, merged by
  `core/settings_store.py` behind the same `get_settings()` every package
  calls. **Degrade to the overlay, never to the code default** — a database
  incident must not silently reconfigure the app.
- **Every setting is editable unless a change is genuinely impossible** (Doug's
  ruling 2026-08-28). The denylist is three keys — `DATABASE_URL`,
  `APP_ENCRYPTION_KEY`, `RELEASE_TAG` — visible and read-only. Everything else
  goes through the verified path (`setup/verify.py`). Secrets are editable but
  never readable, stored encrypted, and refused without a cipher.
- **Every setting is on the page, including restart-required ones** (Doug's
  ruling 2026-08-28). `core/boot_overrides.load_at_boot` runs at the very top
  of `create_app`, and `boot_overrides.state().snapshot` — not the live
  `Settings` object — is what is in force for those keys.
- A new setting read per request needs no restart; read it per request when
  you can. `SETTINGS_OVERRIDES=false` is the env-only break-glass.
- **The Integrations tab** (`INTEGRATIONS_TAB`, off by default; v0.321.0 to
  v0.335.0): its rules are in `setup/CLAUDE.md`, its guide is
  `SYSTEM-SETTINGS-SETUP.md` § 8.

### Marketing Management (was Campaign Management) — `/campaigns`

Marketing Admin Team (`CAMPAIGNS_ALLOWED_TEAMS`), behind `CAMPAIGNS_ENABLED`
(read per request). The arc is `prds/prospect-marketing/` — its `README.md`
first; `rulings.md` is binding and append-only. **One session on that arc at a
time.** **Detail: `campaigns/CLAUDE.md`.** **The redesign (rulings 79–133,
build plan § 7e) is built through M11** (v0.279.0–v0.303.4) **and live
on production since 11-03-26**; nothing is in build. Read the rulings and the plan
before changing any Marketing Management screen; `OPEN-ITEMS.md` #57. Rules other packages rely on,
chiefly the public form orchestrators in `forms/`:

- **Every public form carries `campaign_id`, `campaign_link`, `lead_code`**
  (`prospect_id` for one more release; declared on
  `core/forms.BaseSubmission` — an undeclared key is dropped by capture) and
  `sms_consent` → `Contact.cSmsOptIn`, true-only. A link names a person by
  **lead code, never a CRM id** (`campaigns/leadcode.py`).
- **`campaigns/attribution.py` is the one module the orchestrators call**:
  validate-or-drop — an unknown, stale or forged id drops the attribution with
  a logged note, never the submission — and every write feature-detects its
  link or field. The campaign goes on the relationship record every time, and
  on the Contact and Company only when that orchestrator created them
  (ruling 27).
- **The relabel at conversion is one rule**, `core/crm_upsert.merged_types`:
  appending Client, Partner, Sponsor or Mentor removes `Prospect`, and nothing
  else is ever removed. `merge_contact_type` is the one reason a public form
  touches a matched contact's type.
- **Ruling 37**: the information request and registration forms never write a
  stage on a record that already holds a relationship type.
- **Every new public-form record gets a lead Converted at once** (ruling 48,
  `attribution.record_lead`).
- **`GET /c/{token}` never calls the CRM**; links live in the application
  database (ruling 31).

### Events & Webinars — `/events` and the public pages `/webinars/`

Event Administration plus the public workshops-and-webinars programme this app
serves at `/webinars/`. Live on both deployments; **the marketing site still
runs its Apps Script until a redirect to `/webinars/` is added** (the WordPress
plugin was struck 2026-09-11; removing the redirect is the rollback). Staff
guide `event-administration.md`; activation `EVENTS-SETUP.md`. **Detail:
`events/CLAUDE.md`.** Rules other packages rely on:

- **`CEvent` doubles as CBM's org calendar.** Visibility is ONE rule in
  `events/visibility.py`: the tick (`publishToWebsite`) decides whether,
  `audience` where, `eventReleaseDate` when. Never hand-roll a public `CEvent`
  query; a failed metadata read fails closed.
- **An event the viewer may not see answers 404 in the same words as an
  unknown id**, on every surface.
- **Zoom: public webinars use the CBM account** (Server-to-Server OAuth) — the
  explicit exception to the mentor-sessions "user-supplied links only" ruling.
  Ask which world you are in before applying either.
- **Vocabulary trap**: in the public payload `topic` means the event TITLE; the
  category rides as `category`. Aligning the names would blank every title.
- **`wp-plugin/cbm-events/` holds the renderer and the site's own stylesheet,
  copied verbatim** — keep it in sync, never restyle it, and never style a
  contract class from our own sheets.
- **Event counts on record tabs read under the org-wide key after the user's
  own read gates the tab** — no team role reads `CEventRegistration`.

### Business Evaluation — `/evaluation/{token}`

The free evaluation a mentor offers a new client (`prds/business-evaluation-plan.md`,
rulings settled), dark behind `BUSINESS_EVALUATION`. **Detail: `evaluation/CLAUDE.md`.**
The mentor side is Client Management's Evaluations tab (`DomainConfig.evaluations_tab`).
The link is a random token, never a CRM id; the draft report never reaches the client.
**Its survey page, links and retry are the shared survey engine, `surveys/`**
(ruling BE23, `surveys/CLAUDE.md`): `/survey/{token}`, any survey purpose, no
purpose-specific code; `/evaluation/{token}` redirects there.

**Feedback surveys are the engine's second purpose, `feedback/`** (rulings
BE29 to BE33, v0.354.0, dark behind `FEEDBACK_SURVEYS`; **detail:
`feedback/CLAUDE.md`**): a 0-to-10 recommendation score, a
`CSurveyResponse` per answer, follow-up alerts to staff, a quiet period, four
automatic moments in the worker and a Feedback page in Analytics. Mentors
read their own responses and see no figures.

### Members who do not mentor — `core/member_kinds.py`

The mentor profile (`CMentorProfile`) is every member's record; a member who
does not mentor is typed **Member** (`mentorType`; Doug's rulings 12-05-26,
`OPEN-ITEMS.md` #102). **A member is never offered or counted as a mentor**:
every mentoring screen goes through `core/member_kinds.py` — Client
Administration's Assign list and Available Mentors opened from an engagement
(opened from Review Mentors it shows members, v0.397.1), Assign and
Reassign, the mentor match, Add
Co-Mentors, the public website, the intake form's requested mentor,
Analytics' mentor metrics and rankings, the Mentors grid.
`tests/test_member_kinds.py` lists them; a new mentoring screen joins the
list. **Member-facing places keep members** (Mentor Administration, My Mentor
Profile, a profile page, birthdays, events, courses, email, documents,
Partner and Funder managers). A blank type counts as Mentor.

### The Ambassador Program — `/ambassador`

Members log how they spread the word; each report is recorded on the right
partner, funder or client, and referrals are credited (decisions AM1 to AM7,
`prds/Ambassador Program/`). Dark behind `AMBASSADOR_PROGRAM`. **Detail:
`ambassador/CLAUDE.md`.** Rules other packages rely on:

- **"Ambassador Contact" sessions are never mentoring**: every count of
  sessions goes through `core/session_kinds.py`, and a test fails on a
  module that reads `CSession` without it.
- **Referred by** on Contact, CEngagement, CPartnerProfile and
  CSponsorProfile: the client intake delivery copies it onto the new
  engagement, and the partner and funder deliveries reuse a referred
  starting profile (`ambassador/referrals.py`; feature-detected,
  best-effort).
- **The shared sign-in box** is `frontend/shared/signin.js`; the portal
  signs in through it too (v0.361.0), keeping the field ids and names
  `username` and `password` so saved passwords match.

## Cross-cutting subsystems

### Email

Umbrella reference: **`email-management.md`**. Deep dives:
`communications-tab.md`, `submission-email-flow.md`.

- **Sync** (`comms/`, worker, `GMAIL_SYNC`): per-mailbox Gmail clients under the
  service-account + domain-wide-delegation stack, historyId cursors with
  expired-cursor and new-address backfills, RFC Message-ID dedup across
  co-mentor mailboxes, and upsert into `CConversation`/`CCommunication` with
  parent/contact links. **The scopes (who handles which records) are cached
  across passes** (`comms/scopes.py`, v0.247.0): each pass asks the CRM only
  whether any of the five watched entities changed since the last build, and
  rebuilds every `COMMS_SCOPE_REBUILD_SECONDS` (3600) regardless. Doug's
  ruling (option A, 10-09-26): linking an already-known contact to an existing
  record is not seen until the hourly rebuild, and a message skipped meanwhile
  is not captured for that record — set the interval to 0 if that ever bites. A failed message ingest **holds the cursor** (the replay
  is cheap thanks to dedup) and dead-letters after 5 consecutive failing passes.
- **`core/email_clean.py`** produces two zones: quoted reply demoted into
  `blockquote.quoted-reply`, signatures and boilerplate deleted. **Outbound
  messages are cleaned with `outbound=True`** — the inbound signature-stripping
  heuristics used to delete everything after an early "Thanks," in a message our
  own user wrote.
- **Two sending identities, deliberately**: mentor↔client mail sends as the
  manager's own `@cbmentors.org`; staff-tool outbound (Submission Admin,
  quick-compose) sends as the shared **info@ / "Cleveland Business Mentors"**
  identity. Alerts keep their own address. **A personal email to a lead
  is the first kind** (v0.288.0, ruling 120): the assignee's own mailbox —
  their mentor profile's address, else their user's own on the mail domain
  (`comms.crm.user_mailbox`, one rule for the compose, the send and the
  sync scopes); the shared composer is `frontend/shared/compose.js`.
- **Internal CBM↔CBM mail links to the members' Contacts, never to records** —
  it was polluting engagement Communications tabs.
- **Compose** is one shared surface: templates, signature, attachments (local +
  from the record's Documents + forwarded originals), drafts, Cc/Bcc,
  reply/reply-all/forward, and an Email-record write-back with a retry screen.
  Every address shown anywhere in the staff UIs is a **compose link, never a
  bare `mailto:`** — record pages use the record-scoped compose, everywhere else
  uses the shared `quickmail.js` widget.
- **Templates**: EspoCRM renders (`POST EmailTemplate/{id}/prepare`), the app
  sends. **EspoCRM 10 blanks an unresolved `{Person.*}`** (an address it
  matches to nobody; seen 12-09-26), where 9.3 left it literal:
  `templates.blank_tokens` matches the raw template against the render, so
  the notice names blanked and literal ones alike (v0.422.2). The domain
  filter rides the **native template category** — `EmailTemplate` is
  `customizable:false`, so a custom field is impossible
  ([[espo-system-entities-not-customizable]]). `{CMentorProfile.*}` resolves
  because the parse passes the record's manager profile as `relatedType/Id`.
- **The template editor** (`EMAIL_TEMPLATE_EDITOR`, off; plan
  `prds/email-template-editor-plan.md`; `comms/template_editor.py`, page
  `frontend/shared/template-editor.html`): staff write templates in the
  application. **A template the code finds by its name goes in
  `named_templates()`**, the one list the editor protects from rename and
  delete — a test fails on a name used but missing there.
  **A new template is assigned to its maker** (v0.410.2): the Marketing
  Admin Role deletes templates at *own*, so an unassigned template cannot
  be deleted by the person who made it. Before the switch goes on at a
  chapter, its Marketing Admin Role needs read on `EmailTemplateCategory`
  (`emailtemplatecategory-read-crm-handoff.md`).
- **Signatures** come from the user's EspoCRM `Preferences.signature` and are
  re-appended below a rendered template — so templates must not carry sign-offs.
- **Email attachments auto-file** to the record's Documents tab, received
  and sent alike (sent since v0.392.1, Doug's ruling 12-04-26) (real
  attachments only, never inline images), with per-record SHA-256 dedup and a
  `comm_attachment` retry ledger. A managed **never-file list**
  (`COMMS_ATTACHMENT_EXCLUDED_TYPES`, editable at `/setup`) drops mail plumbing
  before filing — calendar invites, S/MIME blobs, `winmail.dat`. The dedup
  cannot handle invites on its own: a reschedule, a cancellation and every
  acceptance are all different bytes. It is applied at the FILING step, never
  in `is_attachment` — an excluded part is still a real attachment and stays in
  View original. Emptying the setting is the rollback. Documents filed before
  the list existed are archived by `/setup` → Operations → *Clean up excluded
  email attachments* (`scripts/cleanup_excluded_attachments.py`). **View original** renders the sanitized
  original in a sandboxed iframe. Bounces are classified and rendered as a red
  "Delivery failed" card rather than masquerading as a reply.
- All four thread windows render through the shared
  **`frontend/shared/conversation.js`** ([[shared-conversation-renderer]]).
- **The impersonation subject must be a real licensed mailbox** — a group or
  alias 403s `unauthorized_client`
  ([[gmail-delegation-needs-licensed-mailbox]]).

### Documents — Google Drive

`docs/` package, gated by `GDRIVE_DOCS`. **Detail: `docs/CLAUDE.md`** (folder
scheme, the access model, grants, rollback and archive rules). Rules other
packages rely on: the service account is the drive's operational member and
all Drive operations run as it; a person's access is a folder-level
Commenter grant mirroring their CRM entitlement, revoked by the same app
action that ends it; a grant needs a real Google account.

### Calendar, meetings and transcripts

- **Google Calendar** (`GCAL_EVENTS`, web component; live on both envs): saving
  a **Scheduled** session reconciles an event on the manager's own calendar.
  Scheduled + no event → create (with a Meet conference only when
  `videoMeetingLink` is blank); a change → patch; Cancelled → cancel;
  Completed/No Show → skipped. **Past-dated starts never create a NEW event**
  (>5 min in the past), though an existing event still patches. Best-effort
  throughout — the save response carries `calendar:{ok,…}`.
- **CBM members are invited at their `cbmEmail` ONLY** — never their Contact's
  personal address. This eliminated a duplicate-event bug where a mentor was
  invited to their own meeting ([[cbm-members-cbm-email-only]]).
- **Mentor-supplied Zoom**: a profile preference uses the mentor's Zoom Personal
  Meeting room instead of a generated Meet. Session meetings never use a CBM
  Zoom account ([[zoom-user-supplied-only]]).
- **Transcripts** ride an **ordered source list** in `sessions/transcripts.py` —
  Fathom first, Meet-native fallback. Fathom correlates on normalized
  `meeting_url` within a ±36h window, preferring invitee overlap for reused
  personal rooms. Action items route to `nextSteps` when empty, else into
  `sessionAiSummary`; human content is never overwritten. Fathom API contract
  quirks: [[fathom-api-contract]].

### Assignment stamps and CRM access

A recurring failure class: a mentor 403s on a contact or session write because
the record lacks their `assignedUsers` stamp. Four layers handle it, all
**merge-only** with CRM links as the source of truth
([[assignedusers-stamp-drift]]):

1. `scripts/audit_assignment_stamps.py` — read-only report, `--heal` to fix.
2. The **Repair assignment** action in Client Administration.
3. A **nightly reconciliation** in the worker — which since v0.250.0 also
   puts every partner / funder record, its company and its contacts into
   the **domain team** (`run_team_reconciliation`, Doug's ruling 2026-10-11:
   the Sponsor Manager Role reads at *team*, so an un-teamed record is
   invisible to its own managers; merge-only, re-heals the sandbox after
   each reset, `teamRecords` / `teamHealed` on the summary line).
4. **Heal-on-access** in `/mentorprofile` for the mentor's own Contact.

Provisioning now stamps the Contact at source, which closed the largest inflow.

### Action history

Every mutating staff action is recorded via **`core/action_log.py`** — see
Conventions. Plan: `prds/action-history-plan.md`;
[[action-log-history-build]].

## Gotchas / things learned

**EspoCRM behaviour**

- **EspoCRM 10 erases `{{…}}` in an email template at render** (proved on
  the Association's CRM 12-07-26): `POST EmailTemplate/{id}/prepare` blanks
  every double-brace name it does not know, while `[[name]]` comes back as
  written and the CRM's own `{Entity.field}` is filled. The application's
  event placeholders are therefore `[[eventName]]` (v0.403.2); never put an
  application placeholder in double braces in a CRM template.
- **A metadata key the CRM does not have answers HTTP 200 with an EMPTY body**
  (verified on crm-test 2026-10-01). `resp.json()` on it raises a
  `JSONDecodeError`, which no `except EspoError` catches — that is how Event
  Administration 500'd on production for every F2/F3 field its CRM lacked
  (v0.235.1). `EspoClient.metadata` / `metadata_enum_options` now read an empty
  or non-JSON body as None; any new metadata read must go through them, and a
  feature-detected field's OPTIONS read must tolerate the field being absent.
- **A SCALAR metadata key comes back as a bare unquoted string** (verified on
  crm-test 2026-10-11: `Metadata?key=entityDefs.CSponsorProfile.fields.description.type`
  → 200, body `wysiwyg`, no quotes). That is not JSON, so `EspoClient.metadata`
  reads it as None, exactly like a missing key — which is how the converted
  Funder Notes field still opened the plain box (v0.252.1). Read the
  enclosing dict (`…fields.description`) and index it; never a `.type` /
  `.entity` / `.foreign` key on its own.
- **A Read-only field drops EVERY API write** — the Entity Manager Read-only
  checkbox becomes a global ACL restriction (`Acl/GlobalRestriction`) for
  every user, administrators and the org-wide API key included; HTTP 200,
  nothing stored. Never build a field the application writes as Read-only;
  keep staff off it with a field rule on their roles instead (ruling 40,
  v0.264.1 — eight campaign fields had never stored since Phase 1).
- **Field-level ACL silently strips writes** — a 200 OK where one field didn't
  store. Newer fields saving while older ones don't is the tell. Diagnose by
  reading each role's `fieldData` as admin
  ([[espo-field-acl-silently-strips-writes]]).
- **A 403 names the exact denied entity and operation** — read it precisely.
  Effective ACL is the union of **team-attached** roles; verify via Users →
  Access ([[espo-403-diagnosis-merged-team-roles]]). Admin accounts bypass ACL
  entirely, which is how several mentor-only bugs stayed invisible.
- **Custom linkMultiple fields are relationships** (`sessionAttendees`,
  `additionalMentors`, `additionalManagers`) — read via `list_related`, write
  via relate/unrelate. Reading `<field>Ids` always returns empty and setting it
  on an update is silently ignored. `unrelate` sends the id in the DELETE
  **body**; the path-suffix form 404s
  ([[espo-custom-linkmultiple-is-a-relationship]]).
- **Relate/unrelate checks BOTH sides** — linking needs edit on the foreign
  record too (`noAccessToForeignRecord`). The pattern is `_link_or_escalate`:
  run as the user, escalate only that denial to the admin account
  ([[espo-link-checks-both-sides]]).
- **A role that creates a record the app leaves unassigned needs Assignment
  Permission `all`.** At *not set* or *team* EspoCRM inspects the new record's
  teams and assigned users, and at *team* a record with neither is refused
  ("Assignment failure: assigned user or team not allowed";
  `isPermittedTeamsEmpty`). Either stamp a team or assigned user on the
  create, or grant `all`. Read from `Acl/AssignmentChecker/Helper.php` on
  crm-test 10-08-26.
- **EspoCRM renames what you type, by three DIFFERENT rules** (all read from
  source on crm-test 2026-08-23; `customPrefixDisabled` is `false`). An
  **entity** name is *always* given a leading `C` — type `Grant`, get `CGrant`;
  type `CGrant`, get **`CCGrant`**, which is exactly what a handoff saying
  "Name: `CGrant`" produced. A **field** name is prefixed only when its entity
  is NOT custom, so fields on `C*` entities are stored exactly as typed. A
  **link** name is prefixed per side — `link` when *this* entity isn't custom,
  `linkForeign` when the *foreign* entity isn't custom **or when there is no
  foreign entity at all** (which is the Children-to-Parent case). Verify names
  in `GET /Metadata` after building, never by reading the UI label — the label
  said "CGrant" while the entity was `CCGrant`
  ([[espo-custom-prefix-rules]]).
- **The API has no inversion — prefer it to the dialog.**
  `EntityManager/action/createLink` takes `entity`/`link` and
  `entityForeign`/`linkForeign` with `link` stored on `entity`, full stop.
  `scripts/migrate_grant_schema.py` and `scripts/migrate_event_schema.py` are
  the worked examples (idempotent, dry-run by default); the grant one also reads
  every link back to prove it landed on the intended side.
- **The Create Link dialog INVERTS the two Name boxes.** Read this before
  writing a single line of relationship build steps — it has now been got wrong
  four times (CConversation, CEvent, CPartnerProfile ×2). The dialog has two
  panels: **LHS** = the entity you opened it from (fixed, shown in the header),
  **RHS** = the Foreign Entity you pick. Each panel has its own **Name** and
  **Label** — the phrases "Link Name" and "Foreign Link Name" are NOT on the
  form, so never use them. A panel's Name defines the link that *points at that
  panel's entity*, which means it is **stored on the other side**:
  **LHS Name → the link created on the RHS entity. RHS Name → the link created
  on the LHS entity.** Work the two link names out first, then write each one
  under the panel of the entity it POINTS AT. EspoCRM also blindly prepends `c`
  to a name landing on a non-custom entity (Account, Contact, …), so type those
  UNPREFIXED — `companyPartnerProfile` is stored as `cCompanyPartnerProfile`,
  while typing `cCompanyPartnerProfile` yields `cCCompanyPartnerProfile`.
  **Always verify before moving on**: read `entityDefs.<Entity>.links` from
  `GET /Metadata` and confirm each link is on the side you intended
  ([[crm-specs-use-entity-manager-terms]]).
- **A list `maxSize` above `recordListMaxSizeLimit` (200) is a 403, not a
  truncation** — and in this app a 403 on a best-effort read is *swallowed*, so
  the symptom is an empty list, not an error. v0.198.0 raised the Details
  link-picker options to 500 and emptied **every** picker in production
  (v0.202.2 pages at 200). Page at 200 or below unless the CRM setting is raised
  on BOTH environments; no other call site in the repo exceeds it. Note that
  neither the unit tests (fakes) nor the preview harness (canned JSON) issue a
  real list request, so **a page-size change has to be tried against a live CRM**.
  The CRM's own words: *"Max size should not exceed 200. Use offset and
  limit."* Page with `offset` ([[espo-list-maxsize-limit]],
  [[espo-list-maxsize-403]]).
- **Removing a relationship is metadata-only — the column and its data stay.**
  Entity Manager cannot change a relationship's *type*, so a type change is
  delete-then-recreate; that is safe, because `LinkManager::delete()` only
  strips metadata. Verified on crm-test 2026-08-14: deleting
  `CPartnerProfile.partnerCompany` left all 14 values in `partner_company_id`
  through a rebuild, and a recreate under the SAME name re-adopts them with no
  restore step. A **mis-named** recreate is the trap — it strands the data in
  the old column and leaves an empty new one behind, which reads exactly like
  data loss ([[espo-removelink-is-metadata-only]]).
- **Foreign fields are read-only mirrors** of a linked record's field — "shows
  but can't be edited" is usually this, not a bug
  ([[espo-foreign-fields-are-readonly-mirrors]]).
- **`Contact.title` is one of those mirrors, and it is not stored at all**
  (`notStorable`, selected from `accountContactPrimary.role` — read on
  crm-test 2026-10-08): a Contact with no Company has no title, and a title
  sent on create or update is silently discarded, HTTP 200. Keep a person's
  job title on the record that needs it (the presenter entry does), never on
  a Company-less Contact.
- **Switching an entity to Multiple Assigned Users disables the single
  `assignedUser`**: reads return null (hiding previously-stored values) and
  writes are silently ignored. All five assigned entities are now collaborators;
  the service dual-writes ([[crm-test-assignment-acl-fields]]).
- **Soft deletes**: an admin's GET still returns a deleted row with
  `deleted: true` (ordinary users get 404). A cleanup script must treat that as
  gone or it re-plans the delete forever.
- **Currency fields validate against their `*Currency` companion** — any save
  setting an amount must backfill the currency or the CRM 400s.
- **Inline images** in wysiwyg fields: the filename must carry the content
  type's extension or EspoCRM 403s "Not allowed file type"; store
  `src="?entryPoint=attachment&amp;id=X"` so the Wysiwyg Saver binds it
  ([[espo-inline-attachment-contract]]).
- **System entities may not be customizable** — check `scopes.{Entity}
  .customizable` before speccing a field build
  ([[espo-system-entities-not-customizable]]).
- **App writes are indistinguishable from hand edits** by the same user in Espo
  history, and `mentorProfile` changes aren't audited — hence the stream notes
  ([[espo-history-app-writes-indistinguishable]]).
- **The CRM team changes crm-test under the live app** — check field/enum drift
  first when something that worked stops ([[crm-test-schema-drift]]). The two
  CRMs also drift from each other; role scopes especially.
- **Settled negative finding — do not re-open**: engagements stuck at `Assigned`
  despite a Completed session are NOT a field-ACL strip. Prod's Mentor Role has
  no field lock on `CEngagement` and 15 of 16 live cases are correctly Active;
  the one exception was collateral from the duplicate-save bug and self-heals on
  the next Completed save ([[engagement-activation-not-systemic]]).

**This application**

- **Enum drift is tolerated on creates.** `core/enum_filter.EnumSanitizer`
  validates user-supplied enum values against live CRM options and **drops**
  unrecognized ones rather than letting one value 400 the whole create. It never
  touches system discriminators. Fails open. This is why re-driving a
  drift-failed submission succeeds.
- **A 403 and a 404 from the CRM mean OPPOSITE things to the person reading the
  message** — and a best-effort mirror that lumps them together cries wolf. A
  403/5xx means the write was refused, so the app and the CRM may now disagree:
  worth alarming about, and worth retrying. A **404 means the record is gone**
  (deleted, or soft-deleted so an ordinary user cannot see it): there is nothing
  left to keep in step and no retry can ever help, so it is a fact to state on a
  successful action, not a warning. `core.espo.is_not_found` is the sibling of
  `is_forbidden`; `ops.router._writethrough_request_status` is the worked
  example, returning `(updated, warning, note)` so the two land in different
  colours. **Every other best-effort mirror onto a CRM record still has this
  case buried in its `except EspoError`** — check before adding another.
  A stale id is deliberately NOT rewritten when this happens: it is the audit
  trail of what the delivery created, so the note recurs by design.
- **A CRM text value does not read back byte-for-byte** — an empty string
  reads back as null; line endings and trailing whitespace are normalised. A
  "converge if different" comparison with a bare `!=` therefore never
  converges: the hourly receipt sweep rewrote 206 of 211 production receipts
  every hour until v0.248.0 (`core/receipts._same`). Compare text as a reader
  would, and make a reconciliation loop REPORT what it found differing
  (the sweep's summary line names the keys), so a loop that never converges
  names itself.
- **The browser's failures are in the web log too** (v0.260.0): search the
  DigitalOcean runtime log for **`client-error`**. `busy.js` reports a
  request that got no answer ("Failed to fetch"), a timeout, a 5xx and a
  script error to `POST /api/client-errors`; a report delayed by the broken
  connection carries `queued=Ns`. A 5xx timing line is WARNING and a crash
  ERROR. Start any "it didn't save" report there.
- **The worker has no `SESSION_SECRET`** (read on the Association 12-07-26):
  anything the worker signs must use a key both processes hold. Cancel links
  are signed with a key derived from `APP_ENCRYPTION_KEY`
  (`events/tokens.signing_secrets`, v0.403.3); a new signed link sent by the
  worker goes through the same rule.
- **Build a store once per process, never per request** (v0.290.1): each
  owned a connection pool, and v0.290.0 exhausted crm-test's database that
  way in four requests. **Since v0.318.4 every store borrows ONE pool per
  process** (`core/store.shared_engine`, per event loop; a store's `dispose`
  leaves it alone, `dispose_shared_engines` closes it). A new store calls
  `shared_engine`, never `make_async_engine` — a test fails otherwise.
  Production's database allows 22 application connections (OPEN-ITEMS #79).
- **Every API request logs what it cost** (v0.248.0):
  `timing GET /…/api/… 200 812ms crm=9/640ms` in the web log, plus a
  `Server-Timing` header. Start a slowness report there — the CRM-call count
  and their time is usually the whole story. `REQUEST_TIMING_LOG_MS` raises
  the bar.
- **Implausible phone numbers are dropped, not fatal** — `e164_or_none` returns
  None for <10 or >15 digits, and the Contact create omits the field rather than
  losing the lead. `create_dropping_invalid` handles a CRM-side `valid`/`pattern`
  rejection the same way. The raw value survives in the audit log.
- **Non-required fields must never block a save** over enum drift — schemas use
  free strings, the sanitizer is the gate, and validation errors return readable
  messages ([[non-required-enums-never-block]]).
- **HTML never answers `304` through the DO edge** — it strips the `ETag` from
  HTML responses (assets served from disk keep theirs) and does not act on
  `If-Modified-Since` for anything. Measured on prod 2026-08-20: an asset 304s
  by ETag and 200s by date; HTML 200s both ways, because it has no ETag left to
  send. **At the origin all four combinations 304 correctly**, so a local test
  proves nothing about this. The `_revalidate_frontend` middleware's docstring
  ("StaticFiles answers with a cheap 304") is true locally and not true in
  production. Do not read a missing HTML `ETag` as a regression — it is the
  edge, it predates the branding rewrite, and it cost a wrong diagnosis and a
  corrected changelog entry once already ([[do-edge-strips-html-etag]]).
- **`.dockerignore` must exclude `.venv`** — `COPY . .` otherwise overwrites the
  container's virtualenv with the host's (`sh: .venv/bin/uvicorn: not found`).
- **`app.js` in the session tools is one shared IIFE** — a later duplicate
  function declaration silently wins. Grep the name before adding a helper
  ([[sessions-appjs-single-scope-collisions]]).
- **Never cap page width.** Density comes from packing more into the full width;
  users are on 4K monitors. This outranks spec documents — flag a width cap in a
  spec before implementing it ([[no-page-width-caps-density-by-packing]]).
- **`display:flex` beats the `[hidden]` attribute** — a hidden overlay can still
  cover the page. Verify with a real mouse click and computed styles, not an
  attribute check ([[harness-js-clicks-bypass-overlays]]).
- Browser-harness quirks: `rAF` is throttled in the MCP tab and awaiting an rAF
  loop freezes the renderer ([[harness-raf-throttled-in-mcp-tab]]); a fetch stub
  must reject on `AbortSignal` or timeouts never fire; load stubs *before*
  `busy.js` or the instrumentation is bypassed. Harness recipe:
  [[sessions-frontend-stub-harness]].
- Parallel sessions share one git index — stage and commit atomically, then
  audit with `git show --stat` ([[parallel-sessions-share-one-git-index]]).
- Canonical SCORE field inventory lives here (`score-*-form*.md`,
  `score-mentor-request-form.yaml`); copies under the `crmbuilder` repo are not
  canonical.

## Documentation

**Start here for status:** `CHANGELOG.md` (per-version detail — the value
`/healthz` reports is the deploy marker) and `OPEN-ITEMS.md` (everything
unresolved: CRM prerequisites, live verification owed, cleanups, decisions).

**"Keep the two in sync" is checked now, rather than remembered.**
`scripts/publish_docs.py` compares every published twin against its repo
original and exits non-zero on drift, so it doubles as a CI check; `--publish`
pushes one. The `PUBLISHED` tuple in that script is the registry and credentials
come from `.env`, never an app env var — the application does not publish docs.
**That site is readable without signing in**, so a publish is refused if the
text still carries a live `@cbmentors.org` address or a credential, and the
repo-only `> Published to the docs site` header is stripped from the twin. Two
entries are `check_only` because their live copy differs on purpose
(`data-model.md`'s PNGs, the Email Guide's rewording): drift is reported,
publishing refused.

| Doc | What it covers |
|---|---|
| `README.md` | Repo overview; how to run locally / add a form |
| `DEPLOYMENT.md` | Engineer deploy runbook, env vars, reliability ops, backups |
| `STAFF-DEPLOYMENT-GUIDE.md` | Console-only companion for CBM staff |
| `SYSTEM-ADMIN-TROUBLESHOOTING.md` | **Verify + troubleshoot the whole platform without an engineer** — health check, weekly sweep, symptom index, the safe-remediation toolkit and its off-limits list. Audience: EspoCRM Admin + DO console, no CLI |
| `CHAPTER-WEBSITE-SETUP.md` | Runbook: connecting a chapter website — the Website group, the images, the switches, a campaign link to a website page, and switching it all off. Plan: `prds/chapter-website-plan.md` |
| `server-administration.md` | **Server Administration** (`/servers/`): switching it on, the tokens, adding a server, every reason on a card and what to do, the action menu and the safety copy, the alerts |
| `chapter-website-integration-guide.md` | **For chapters' web people**: what the applications offer a public website, what to send first, embedding a form on Squarespace, WordPress, Wix, Google Sites or plain HTML (the frame and its height script), checks, and the pages still to come. Draft |
| `SYSTEM-SETTINGS-SETUP.md` | `/setup` activation + use: the override model, the denylist, temporary and scoped changes, the environment diff, the ops jobs, break-glass |
| `intake-processing-overview.md` | Plain-language capture → worker → CRM pipeline, per-form records, where each intake kind gets worked |
| `data-model.md` | **ERD reference** — the CRM entity model, the 18 Postgres tables, the soft key that joins them, and the cardinality rulings. **Published to the docs site** as *Data Model → How the data is structured* — keep the two in sync |
| `mentor-administration.md` | `/mentoradmin` functionality + the completeness rules |
| `user-administration.md` | User Administration (`/users`) for CRM administrators: the list, an account's tabs, making and editing, other actions, logins and their Contacts, account health. Draft, to be published after Doug's review |
| `mentor-directory.md` | Mentors directory + the read-only mentor profile page |
| `training/training-guide.md` | **Delivering a training session**: who to sign in as, the per-audience walkthroughs, what to tell the room, and how the overnight reset behaves. **Published to the docs site** as *Training Sandbox → Running a training session* — keep the two in sync, and note the published copy omits the sign-in usernames because that site is public |
| `training/demo-records.md` | The data reference behind that guide — which record to open for each user type, and what is on each of its tabs |
| `SANDBOX-RESET.md` | The training sandbox: the nightly restore, containment, capturing and re-baselining |
| `address-paste.md` | Staff guide to pasting a whole address into one box |
| `chapter-colours.md` | **Changing a chapter's colours**: the colour file, entering its address at `/setup`, where each of the four colours appears and what stays fixed, the check, the undo. Companion to deployment guide step 6.5 |
| `birthday-greetings.md` | The portal birthday celebration, rules, and how to test it without touching data |
| `email-management.md` | **Umbrella** email reference; links to the deep-dives |
| `communications-tab.md` | The session tools' Communications tab |
| `submission-email-flow.md` | Inbound info@ → queue and outbound respond-to-a-form lifecycles |
| `submission-admin.md` | `/ops` work queue, resolution workflow, conversations |
| `analytics-guide.md` / `ANALYTICS-SETUP.md` | Analytics user guide / activation runbook |
| `event-administration.md` / `EVENTS-SETUP.md` | Events staff guide / activation + 20-min test script |
| `ambassador-program-overview.md` / `ambassador-program.md` / `ambassador-activity-crm-handoff.md` | Ambassador Program: how it works (leaders, board) / user guide (members, program team, administrators) / its CRM build. Demo course: `training/ambassador-course/` |
| `GDRIVE-DOCS-SETUP.md`, `GCAL-GOOGLE-SETUP.md`, `GMAIL-INTEGRATION-GUIDE.md` | Google integration activation runbooks |
| `prds/CBM_Client_Intake_Requirements_Specification.md` | What the client-intake process must do (the formal spec) |
| `prds/CBM_Client_Intake_Technical_Design.md` | How it is built — deployment §6, open issues §7, EspoCRM mapping §3 |
| `prds/v2/` | The V2 reliability platform specs (requirements, technical design, operations guide) |
| `email-executive-summary.md` | Published to the docs site as the Email Guide — **keep the two in sync** |
| `training-courses.md` | Training courses: members (the Training button, the reminder, a course page, I need help), the report team (the training report, its download, help questions by step) and administrators (the settings). **Published to the docs site** as *Training Courses → Training courses — user guide* — keep the two in sync. How a course is written: `training/CLAUDE.md` |
| `my-settings.md` | **My settings** member and administrator guide; draft, to be published to the docs site after Doug's review |
| `business-evaluation-guide.md` | The staff user guide to Business Evaluation and feedback surveys, the whole journey; draft, to be published to the docs site after Doug's review. Its course is `training/evaluation-staff-course/` |

The formal PRDs cover the **client-intake** form and process only; every other
form, tool and platform arc is documented in this file, the application folders'
`CLAUDE.md` files and its own guide. `prds/` also holds **one plan document per
feature arc** (analytics, events, funder contributions, Gmail communications,
email quality, the info@ mailbox rollout, the intake-receipt redesign, Meet and
Fathom transcripts, submission-admin collaboration, workspace directories,
transcription-vendor options, grant management, the rating engine, and the
mailing list and event sponsorship arc). Each records the decisions and Doug's
rulings behind that arc, so read the relevant one before reworking a feature.

Two arcs are directories of their own, each worked separately; start at its
`README.md`:

- **`prds/chapter-network/`** — the chapter network: settled rulings, a phase
  file for each of phases 0–6, a decision log and its own task list.
- **`prds/prospect-marketing/`** — prospect marketing and Marketing Management (was Campaign Management)
  (consolidated 10-14-26 after three sessions in one day left three documents
  that disagreed). `rulings.md` is the binding record, append only;
  `build-plan.md` is the one plan. **One session on that arc at a time.**

`prompts/` holds the kickoff prompts, design mockups and review documents those
arcs were built from (`reliability-review-2026-07-17.md` at the repository root
is the reliability review; all six of its hardening phases are implemented).

**How to apply any of them**, step by step — author the handoff, crm-test first,
rebuild, verify the shape AND the grants (twice: as the org-wide API key and as a
real non-admin), soak, then production at the Sunday 17:00 UTC slot:
`prds/chapter-network/crm-update-runbook.md`. Its § 7 is the twelve traps this
project has actually been bitten by.

**CRM build handoffs** are one file per CRM change at the repository root,
named `<entity>-…-crm-handoff.md` (older ones `-entity.md` / `-field.md`), and
written in Entity Manager vocabulary ([[crm-specs-use-entity-manager-terms]]).
`ls *handoff*.md` lists them. Whether each is applied on crm-test, production
and Boston is tracked in `OPEN-ITEMS.md`, never here — the list that used to
sit here carried statuses weeks out of date. `GRANT-CRM-FIX-RUNBOOK.md` is the
ordered do-this-next list for the grant build on crm-test.

## Conventions

- **Push convention:** Claude commits in this local clone; **Doug reviews and
  pushes**. Do not push without being asked.
- **Never commit `.env` or any secret.** Secrets are injected as App Platform
  encrypted env vars.
- **Commit messages follow Conventional Commits** (`feat:`, `fix:`, `docs:`, …).
- **Every app page loads `frontend/shared/busy.js`, FIRST.** The press-feedback
  spinner is self-wiring — one script tag — but it wraps `fetch` and
  `XMLHttpRequest`, so it must precede any script that can start a request. Any
  new page must include it. It is visual only and **never sets `disabled`**.
  Manual control: `var done = CBMBusy.start(btn); … done();`. It also shows a
  *Loading…* pill while a page opens and a spinner on a link that opens a
  page; **wrap every grid or panel that waits on the server in
  `CBMBusy.loading(el, promise)`**.
- **Every staff and mentor page loads `frontend/shared/textsize.js` right
  after `busy.js`** (v0.348.0, Doug's ruling 11-18-26): the member's text
  size, chosen on the home page, scales the page with CSS `zoom`. Because
  zoom enlarges window units too, **never write a bare `vh` or `vw` in a
  staff page's CSS or JS** — write `calc(90 * var(--cbm-vh, 1vh))`. A test
  fails on either omission. Public pages do not load it.
- **Every grid uses the shared grid** (Doug's ruling 10-27-26, option B):
  `frontend/shared/grid.js` + `grid.css` — `CBMGrid.enhance(table, {key,
  onSort})` gives resizable columns, alternating rows and multi-column
  sorting (in the browser, or via `onSort` for a server-paged grid, whose
  unsortable columns carry `data-sortable="false"` and say why). A grid
  with a preview pane puts `frontend/shared/splitpane.js` between them. Every
  served grid uses them since v0.300.0; a new grid uses them from the
  start. Plan:
  `prds/shared-grid-plan.md`.
- **Action buttons are never disabled and never hidden** — validate on click and
  show a message naming the missing input or the missing permission. A missing
  button reads as a bug and generates support calls. Transient in-flight
  disables are fine ([[buttons-never-disabled-validate-on-click]]).
- **Every mutating staff action is recorded via `core/action_log.py`** — call
  `record_action(...)` (stream note as the user + a `CActionLog` row via the API
  key), or `log_action(...)` when the service already posts the note. Do it at
  the **router** layer, which has the actor, app identity and result.
  `actionType` is free text from the module's vocabulary constants. Both writes
  are best-effort and the `CActionLog` half is feature-gated.
- **Every date/time field uses the shared `CBMDateTime` control**
  (`frontend/shared/datetime.js` + `datetime.css`) — a Date input plus a
  half-hour slot grid with an "Other time" escape hatch. **Never a raw
  `datetime-local`.** The control owns the local↔UTC conversion, and that is the
  point: EspoCRM stores datetimes as UTC with no offset, a `datetime-local`
  hands you local wall time, and the Events editor sent one straight to the CRM
  — every event it created was four hours early. `create({value})` takes a CRM
  stamp, `read(el)` returns one; no caller does date arithmetic. Optional
  `busyFetch` shades slots that clash with the user's own calendar (advisory —
  the slot stays clickable). A guard test fails on any new quoted
  `"datetime-local"`.
- **All wysiwyg fields use the shared CBMRichText editor**
  (`frontend/shared/richtext.js`, wrapping vendored Jodit). Never hand-roll a
  contenteditable. Load `jodit.min.css` + `jodit.min.js` + `richtext.js` before
  the app's own JS. It sanitizes on load and on read, and `getValue()` is
  snapshot-stable for untouched editors so save-diffing keeps working.
  **Images**: the Insert-image button appears only when the host passes an
  `uploadImage` hook (dataUri → attachment URL), and pasted/dropped/picked
  images all funnel through one pipeline (`core/inline_images.py` server-side:
  Inline Attachment + `?entryPoint=attachment&amp;id=X`, display via an app
  proxy, saves rewritten back to the stored form). **Only a live-wysiwyg CRM
  field may take one** — the Wysiwyg saver's binding is what keeps the
  attachment from cleanup. Two editors refuse images BY RULING: `aboutMentor`
  (public website) and the email signature (email recipients) — their
  audiences can't reach the proxy. The signature's sanctioned alternative is
  the **Insert-logo button** (`opts.logo`), which places the publicly-hosted
  `ORGANIZATION_LOGO_URL` image (per-chapter, `/setup` → Website); with
  the setting empty the button stays visible and explains itself.
- **Every postal-address form wires the shared paste-parser**
  (`frontend/shared/address-paste.js` + `.css`): paste a whole address into the
  first input and it splits across Street / line 2 / City / State / ZIP, with an
  inline Undo. Hosts pass the input **elements** (`attach`, or `attachByFields`
  for flat `data-field` forms) and nothing else. Local heuristic only — no
  network, no Places, no validation. Its writes dispatch **bubbling
  `input`/`change`** events because host dirty-tracking and the sessions
  "Same as billing" mirror listen for them. Add new address pages to
  `ADDRESS_PAGES` in `tests/test_shared_address.py`, which is what catches a
  form that forgot it. Plan: `prds/address-paste-parsing-plan.md`.
- **No page may hardcode the organisation's name.** Every `<title>`, footer and
  piece of body prose uses the `{{org}}` token, substituted server-side as the
  page is served (`core/branding.py`; setting `ORGANIZATION_NAME`, default
  Cleveland). A new page also needs `<meta name="cbm-org" content="{{org}}" />`
  in its head — that is how page scripts read the name synchronously, with no
  fetch and no race. `tests/test_shared_branding.py` fails on a hardcoded name
  AND on a page that omits it. **`CBM`/`cbm-`/`--cbm-*`/`data-cbm-*` are
  IDENTIFIERS, not content** — never renamed; two are live contracts with the
  website. Chapter theming is `CHAPTER_TOKENS_URL`, a stylesheet loaded after
  `/shared/tokens.css` that may redefine `--cbm-*` on `:root` and nothing else.
  Inventory and rulings: `prds/chapter-network/phase-0-decleveland.md`.
  The rewrite covers `.js` too (`vendor/` excluded, token-free files untouched),
  which is how `legal-links.js` gets the four `POLICY_*_URL` settings — the
  policy documents the public consent checkbox links to. **The acronym is a
  token too** (v0.232.0, Doug's ruling 2026-09-25): `{{abbr}}` in pages and
  scripts, `branding.abbr()` in server-side messages, `branding.render_text()`
  for labels built at import time; setting `ORGANIZATION_ABBREVIATION`, default
  `CBM`. Never type the word CBM in served text — the guard fails on it. CRM
  list values (`options.js`) and the CRM's own field labels are data, not UI
  strings, and stay until the CRM standard rules on them (TASKS G1 item 26).
- **A new CRM-facing feature should feature-detect its field from metadata**
  rather than requiring a coordinated deploy — the established pattern is that
  the feature stays dark until the CRM field exists, then activates with no
  deploy.
- **Every partner or funder tie goes through `core/partner_links.py`**
  (`prds/partner-association-plan.md`): one `CPartnerAssociation` per tie,
  held by the company, never deleted, written under the org-wide key. A new
  place where a partner or funder meets a business calls it — never a link
  of its own.
- **Best-effort side effects never fail the user's save** — calendar, stream
  notes, grants, provisioning, receipts and stamping all report through the
  response payload instead of raising.

## Current status

*Rolling window — the last few releases only. Delete a block once it is
deployed and verified; `CHANGELOG.md` is the permanent record, `OPEN-ITEMS.md`
holds anything still owed.*

**Confirm what is pushed against the remote, never against this section.**
`git log origin/main..main` is the answer. On 2026-08-20 this section claimed a
push that had not happened, and a session shipped a feature to production on
the strength of it.

- **v0.311.0–v0.313.2 (2026-11-06) are live on both deployments**
  (pushed 11-06-26, `/healthz` read 16:15): steps 5
  and 6 — the History tab in five applications (`RECORD_HISTORY_TAB`),
  old and new values recorded (ruling Q5.4) and the activity page
  (`ACTIVITY_PAGE`); all off. Owed: `OPEN-ITEMS.md` #66 item 12.
- **v0.314.0–v0.317.2 (2026-11-07 to 11-09) are live on both deployments**:
  the chapter website's pieces A to E (`WEBSITE_API`, `FORM_FRAMING`,
  `NEWSLETTER_FORM`, the Website group at `/setup`; all off in production)
  and the mentor request's review step naming the chosen mentor. **Release
  v0.317.2 was cut out of turn on 11-10-26** (Doug), so the chapters
  (Boston, Lakeside, the Business Mentors Association) run it too; the next
  regular train is Sunday 11-15. The Association's build state is
  `prds/chapter-network/deployment-guide/association-setup-plan.md` and
  `OPEN-ITEMS.md` items 72 and 76.
- **v0.318.1–v0.318.4 (2026-11-11) are live on both deployments**
  (pushed 11-11-26, `/healthz` read 23:17): a CBM member can no longer be
  attached as a record contact (#77, closed); Client Management's *Add
  Client Contacts* and *Add Co-Mentors* buttons (#78); one database pool
  per process (#79). #78 closed 11-12-26. Owed: #79's soak and connection
  count. **Chapters got them early with release v0.319.0 (11-12-26).**
- **v0.319.0 (2026-11-12) is live everywhere** (pushed and released
  out of turn 11-12-26 by Doug, `/healthz` read 00:53 on the Association,
  Boston, crm-test and production): the **Sandbox address domain** guard
  (`core/sandbox_addresses.py`, empty = no effect; set only on the
  Association's system) and the sandbox scripts' two training systems
  (`scripts/sandbox/targets.py`). The Association's system holds the
  training data since 11-12-26; owed in #81.
- **v0.320.0 (2026-11-12) pushed 11-12-26**, deploys started 15:52 UTC:
  an event run by an outside host (rulings D3-3, D3-4; `CEvent.hostedBy`,
  on crm-test's CRM only). Owed: the live check on crm-test the same day
  (`prompts/followup-2026-11-12-outside-host.md`), then production and
  Boston CRM (#80).
- **v0.324.0 (2026-11-13) is live on both deployments, switch off**
  (`/healthz` read 0.326.0 at 11:51): Business Evaluation phase 1. CRM change
  on crm-test only. Owed in #83.
- **v0.328.0 (2026-11-13) is live on both deployments** (pushed 11-13-26,
  `/healthz` read 14:07): Business Evaluation phase 2, the mentor side
  (`BUSINESS_EVALUATION`, off in production, on at crm-test's `/setup`).
  Checked locally by Doug as Joe Mentor; the real send on crm-test is owed
  in #83.
- **v0.332.0 (2026-11-14) is live on both deployments** (pushed 11-14-26,
  `/healthz` and the served `app.js` read 14:05): Business Evaluation
  phase 3, the analysis (`evaluation/analysis.py`), off behind
  `EVALUATION_ANALYSIS_SECONDS`; sample reports reviewed by Doug. Owed in #83.
- **11-14-26: the Association's application tracks `main`** and is the
  test system (option A). Deployment `58f014f4…` ACTIVE, `/healthz` read
  v0.332.0 by the switch script. Owed in #85.
- **v0.332.1–v0.332.3 (2026-11-15) are live everywhere main deploys**
  (pushed 11-15-26, `/healthz` read 02:33 on production, crm-test, dev and
  the Association): the event
  hosting build, steps 1 and 3 (#84) — `scripts/probe_zoom.py --meetings`
  proved Zoom Meetings on the Association's account; the hosting method on
  `CEvent.hostedBy`, applied on the Association's CRM only; plan § 6 settled
  (EH11 to EH14). Scripts and documents only. Step 4 waits for Integrations
  phase 9 (prompt v0.2 approved 11-15-26).
- **v0.333.0–v0.335.0 (2026-11-15) are pushed** (`/healthz` read v0.336.0
  on production and the Association 11-15-26 12:46): Integrations tab
  phases 9 and 10, switch off. Phase 10 removed the setup checklist, setup
  plans and fix plans (ruling W4); migration `0049_drop_checklist_fix_plans`
  ran on every deployment. **Alembic revision ids are at most 32
  characters** (`alembic_version.version_num`), and a test now checks it.
  Phase 11 closed 12-02-26 (v0.365.1 to v0.366.12, the live review's
  fixes). **The tab is on in production since 12-02-26** (Doug); what is
  owed is in #82.
- **Release v0.368.0 was cut out of turn on 12-02-26** (Doug, for Boston's
  Google setup on 12-03-26): Boston and Lakeside read v0.368.0 at 14:32,
  from v0.319.0. The next regular train is Sunday 12-06.
- **v0.338.0 (2026-11-15) is pushed**: Business Evaluation phase 5,
  release and action items (`BUSINESS_EVALUATION`, off in production),
  checked by Doug on the Business Mentors Association's system 11-16-26;
  both CRM plans applied there only. **The wider uses are planned** (plan
  revision 0.14, pushed 11-16-26): the intake survey, the mentor match and
  feedback surveys are phases 6 to 9 (rulings BE24 to BE36); the partner
  offering is phase 10, on hold. Owed in #83.
- **v0.339.0 and v0.340.1 are pushed; phase 6 checked on the Association
  11-19-26**: Business Evaluation's intake survey (`INTAKE_SURVEY`, off;
  needs `BUSINESS_EVALUATION`). Phase 7's prompt is approved, not started (#83).
- **v0.340.1 (2026-11-16) is pushed**: the Business profile tab's answers
  stand out from the questions (`INTAKE_SURVEY`); see `CHANGELOG.md`.
- **v0.340.2 (2026-11-17) is pushed** (11-17-26; scripts and documents):
  the Association's twelve website mentors and its training domain moved to
  `bma.test` (ruling 79), both applied there. **The Association's baseline
  was re-captured 12-06-26** after a restore (`OPEN-ITEMS.md` #87, three
  small things still owed); a restore removes every sign-in made after it.
- **v0.341.0–v0.347.0 (2026-11-17/18) are pushed and live** (the
  Association read 0.347.0 on 11-18-26 02:05): event hosting steps 4 and 5
  (Zoom Meetings and Other platform in Events, the event form), three fixes
  found on the step 6 live check (v0.342.1–2), and plan § 8 items 1–3: the
  worker reports its switches, the Event hosting card on Feature readiness,
  and its fix buttons. The live check stopped at section 8 (Doug, 11-18-26:
  build better tools first). Next: the Zoom fix button, never clicked yet.
  Owed in #84; resume prompt `prompts/event-hosting-step5a-resume.md`.
- **v0.350.0 (2026-11-19) and its two follow-ups are pushed; phase 7
  checked on the Association 11-20-26**: Business Evaluation's mentor match
  (`MENTOR_MATCH`, off; migration 0051). Phases 8 and 9 run as one session
  (Doug's choice B); their prompt is approved, not started (#83).
- **v0.352.0 to v0.356.3 (2026-11-20) are pushed and live on the
  Association**: the home page's fixed header bar, Chapter News core
  (phase 5, `CHAPTER_NEWS`, off), its read reports (phase 6) and the weekly
  digest (phase 7, `NEWS_DIGEST`, off; worker job `news/digest.py`). Doug's
  big test 11-20-26 passed the header bar and phases 5 and 6; the digest's
  delivery is untested (Doug, option C), so stop 7 stays open (#89).
- **v0.354.0 (2026-11-20) is live everywhere main deploys; phases 8 and 9
  checked on the Association 11-21-26**: Business Evaluation's feedback
  surveys (`FEEDBACK_SURVEYS`, off; one switch per moment; migration 0052).
  Fixes from the check: v0.358.1, v0.359.1 and v0.359.2, all pushed
  (11-21-26). What is still owed is in #83.
- **v0.356.5 (2026-11-20) is live everywhere** (pushed 11-20-26 23:23): an
  invented training address gets a plain calendar note. Owed: the check as
  Joe Mentor on the Association (a Completed session with a next date).
- **v0.360.0 to v0.364.1 (2026-11-21) are pushed; the Ambassador Program is
  live and checked on the Association** (switch on there, off in production):
  Doug's runbook passed after v0.360.1 and v0.360.2, the referral's applied
  half passed, the portal's shared sign-in (v0.361.0) passed; the overview,
  the user guide and the demo course (v0.364.1). CRM build on the
  Association's CRM and crm-test only. Owed in #91; resume prompt
  `prompts/ambassador-resume-prompt.md`.
- **v0.362.0 and v0.362.2 (2026-11-21) are pushed; stop 1 passed on the
  Association 11-21-26**: training courses phase 1, the course page
  (`TRAINING_COURSES`, off in production; migration `0054_training_courses`;
  package `courses/`, content in `training/`). v0.362.2 refuses a save when
  the browser's sign-in is not the person the course page was opened for
  (409).
- **v0.363.0 and v0.363.1 (2026-11-21) are pushed; stop 2 passed on the
  Association 11-21-26**: training courses phase 2, the Training button and
  the reminder (`frontend/shared/training.js`, after `textsize.js` in every
  application a course lists).
- **v0.364.0 (2026-11-21) is pushed**: training courses phase 3, Needs
  you's Course rows and the training report (`/courses/report`,
  `TRAINING_REPORT_ALLOWED_TEAMS`; training sign-ins never listed, Doug's
  option A). **Stop 3 passed 12-02-26**; v0.364.2 (pushed 12-02-26, live on the
  Association) also leaves out every sign-in on the Sandbox address domain (#92).
- **v0.365.0 (2026-12-02) is pushed; stop 4 passed on the Association
  12-02-26**: training courses
  phase 4, mentor onboarding (TR10, `courses/onboarding.py`): completing
  every `onboarding: mentor` course ticks *Training completed* on the
  member's mentor profile. Test course `onboarding-test`, to be hidden
  beside `reminder-test` outside the Association (#92).
- **v0.366.0 to v0.366.9 (2026-12-02) are pushed and live; stop 5 passed
  on the Association 12-02-26**: training courses phase 5, I need help (`TRAINING_HELP`, off in
  production, on at the Association; migration `0055_training_help`;
  `courses/helpagent.py`). Its CRM sign-in is the read-only API user
  `traininghelp` on the Association's CRM, never the application's key.
  **Phase 6, the documentation, written 12-02-26 (v0.366.11)**:
  `training-courses.md` and `training/CLAUDE.md` 2.0; the evaluation demo's
  Claude page deleted. Stop 6 passed 12-02-26; the arc is closed.
  The guide is published to the docs site (12-02-26).
- **Server Administration, v0.367.0 to v0.373.1 (2026-12-02/03), all pushed
  and live everywhere** (`SERVER_ADMIN`; `servers/`, `server_agent/`,
  migrations 0056 to 0058; plan `prds/server-admin-plan.md`, rulings SA1 to
  SA13). Stops 1 to 4 passed; stop 5 passed but for the course. **Enrolled:**
  the Association's CRM server and Cleveland's production
  (`cbm-espocrm-prod`), both with their two DigitalOcean tokens, and
  Boston's `crm.bbmentors.org` (12-03-26, Doug). **Phase 6, the new layout
  (v0.382.0 and v0.386.1, live 12-04-26):** a grid of servers and a page per
  server, every action in a pop-up, Performance charts, agent 1.3.0 with
  network traffic. Stop 6.2 passed (the Association's server on 1.3.0).
  Owed (#96): stop 6.3 (Cleveland production's reinstall), Boston's after a
  release, the course run (stop 6.4), a System Management training sign-in.
  Resume: `prompts/server-admin-resume-prompt.md`.
- **User Administration, v0.375.0 to v0.392.2 (2026-12-03/04), all pushed
  and live** (`USER_ADMIN`, `USER_CONTACT_LINK`, `USER_CONTACT_COPY`; plan
  `prds/user-administration-plan.md`, rulings U1 to U7). **The arc is
  closed** (stop 5 closed by Doug 12-04-26). **All three switches are on
  at the Association, in Cleveland's production and at Boston** (production
  and Boston 12-04/05-26, set in each live app spec on web and worker; each
  worker given the provisioning sign-in, ruling U7). Boston reached it by
  **release v0.395.0, cut out of turn 12-04-26 23:54** (Doug's option B;
  Lakeside too). First passes: production 38 linked, then 38 copied;
  Boston 2 linked, 2 copied; 0 errors. Owed: `OPEN-ITEMS.md` #101 (the
  course and the guide after Doug's account-create change; the Association
  cannot send mail, #76 (6)).
- **Release v0.373.1 (2026-12-02) reached Boston and Lakeside** (cut and
  pushed 12-02-26 23:50, Doug's yes; Boston verified 23:52: version, release
  tag, migrations at 0058, worker, EspoCRM test). **Boston's settings
  12-03-26 00:09** (Doug, in his Chrome as Admin): the activity page, the History tab,
  the new home page and the settings sub-tabs on; the two test courses
  hidden (#92). **12-03-26 00:20: the events audience fields and Chapter News built on
  Boston's CRM; Chapter News and the events rail switched on** (#89).
  Business Evaluation and Ambassador still wait for Boston's CRM builds.
  12-03-26 01:07: Boston's colour file setting reset — it held the literal
  placeholder `CHAPTER_TOKENS_URL`, so every page linked a stylesheet that
  404'd. Boston's website is Squarespace: forms by frame, not the WordPress
  connector (`chapter-website-integration-guide.md`); its values are asked
  of Boston.
- **v0.389.1 to v0.395.0 (2026-12-04/05) are pushed; Marketing
  Management's lead code step D2 is live and on in production**
  (`LEAD_PREFILL`, switched on 12-05-26 00:49): campaign links fill in the
  five intake forms and both event registration doors, live-passed on the
  Association's system 12-05-26 (results
  https://claude.ai/artifact/4CnRcDBrX3YojF6FHjcTEW). Rulings 135 and 136
  (12-04-26); 136's close-date backfill (`scripts/backfill_close_dates.py`)
  applied on production, 15 engagements. The Association now has
  Marketing Management on and its CRM roles granted, ready for later
  checks. Owed in #57.
- **v0.395.1 to v0.397.1 (2026-12-05) are pushed and live**: the mentor
  profile type *Volunteer* became *Member* on all four CRMs (production's
  two Volunteer profiles now Member), and a member is never offered or
  counted as a mentor (`core/member_kinds.py`). Closed by Doug 12-06-26.
  Angela Fournier is typed Member on the Association, in its 12-06-26
  baseline too. Still owed in #102:
  C, User Administration's New Account sends members through onboarding;
  then B, onboarding writes Member on the Contact's type. Resume prompt
  `prompts/member-onboarding-resume-prompt.md`.
- **12-06-26, the CRM servers (scripts and documents only, no release):**
  Cleveland's production server maintained and hardened (OS updates and
  kernel, database pinned, port 8080 closed, fail2ban, a DigitalOcean
  firewall), then **Cleveland's production, the Association's and Boston's
  CRMs moved to EspoCRM 10.1.5**; checked by Doug. Record:
  `prds/espocrm-10-upgrade-plan.md`, `OPEN-ITEMS.md` #103. Owed: the three
  pre-upgrade snapshots about 12-13; the patch-action fix (its prompt).
- **v0.400.0 to v0.401.1 (2026-12-06/07) are pushed and live**: Server
  Administration phase 8, *Apply a CRM patch* fixed (agent 1.4.1, rulings
  SA15 to SA17; minor versions too), proven on a throwaway copy; agent
  1.4.1 on Cleveland's production and the Association. The three live CRM
  servers hardened 12-07-26 (#103 (e), #94 closed). Owed: Boston's agent
  after the 12-13 train (`prompts/server-admin-boston-agent-prompt.md`).
- **v0.402.0 (2026-12-07) is pushed and live; stop 3 passed on the
  Association 12-07-26**: the Overdue reminder on the home page
  (`HOME_OVERDUE_SESSIONS`, on at the Association, off in production;
  `portal/needs.overdue_items`). The per-kind row limit (v0.408.0) passed
  on the Association 12-08-26. Production's switch is held until the new
  home page (`HOME_V2`) is fully tested and on there (Doug, 12-08-26);
  owed in #109.
- **v0.401.2, v0.403.1 to v0.403.3, v0.405.0 and v0.405.1 (2026-12-07) are
  pushed and live everywhere main deploys**: the Association's events check
  (#106) passed after five fixes — the emailed cancel link asks first, a full
  event offers the waiting list, event-email placeholders are `[[token]]`
  (EspoCRM 10 erased `{{…}}`), the worker signs cancel links, and the
  confirmation ledger field is writable on the Association. The Association
  re-baselined 12-08-26 02:46 UTC. The *Writing email templates* course is
  draft 0.1 behind Event Administration's Training button; Doug's rehearsal
  owed (resume prompt `prompts/email-templates-course-resume.md`). Boston's
  catch-up (placeholders, ledger field) rides the 12-13 release.
- **v0.404.0 and v0.407.0 (2026-12-07) are pushed; live on the
  Association with `APP_PASSWORD_MAIL` on there only**: the CRM sends no
  email, phases 1 and 2 (`passwords/`, plan
  `prds/crm-email-elimination-plan.md`). Stop 1 passed 12-07-26; stop 2
  waits on a ruling (#107). Resume `prompts/crm-email-stop2-resume-prompt.md`.
- **v0.410.0 to v0.410.2 (2026-12-08) are pushed and live; stops 1 and 2
  passed 12-09-26**: the email template editor, phases 1 and 2
  (`EMAIL_TEMPLATE_EDITOR`, on at the Association only; the category grant
  applied there 12-08-26). **v0.411.1 (12-09-26) is pushed**: phase 3,
  the *Writing email templates* course rewritten to stay in the
  application, revision 1.0. Stop 3, Doug's rehearsal on the Association,
  is owed (#110 (1)).
Everything else still owed is in `OPEN-ITEMS.md`.
