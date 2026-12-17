# Server Administration — `servers/` and `server_agent/`

Plan and rulings: `prds/server-admin-plan.md` (SA1 to SA14 are binding).

- **The agent is standard library only** and runs on the CRM server's own
  Python (3.8 or newer). A test fails on any other import, on `shell=True`
  and on `os.system`. Every command it runs is an argument list.
- **The agent only connects outward** (SA2): it posts to
  `/servers/api/agent/report` once a minute and takes waiting actions from
  the answer. Never add a listening port to it.
- **Only hashes are stored** of the agent token and the enrollment code
  (`service.digest`). The page payload is built by `service.public_server`,
  which never carries a hash.
- **The install script is served, not copied**: `install.sh` is rendered by
  `service.install_script` with `APP_BASE_URL` and the agent's SHA-256, and
  refuses a program that does not match. Changing the agent changes the
  checksum automatically; bump `AGENT_VERSION` so the page shows old agents
  in amber.
- **Changes need a CRM administrator** (SA5): `router._require_admin`; the
  buttons stay visible and the refusal is in words.
- **The database password never leaves its container**: the agent's
  queries and dumps run `sh -c` inside `espocrm-db`, reading
  `MARIADB_ROOT_PASSWORD` there.
- **One list of conditions** (`service.conditions`) feeds both the page's
  reasons and the email alerts (`service.alert_check`). Add a new check
  there, once, with its `alert` flag and `after` delay.
- **DigitalOcean is read by the worker only** (`servers/cloud.poll`, every
  5 minutes) into `server_cloud`; the page never calls DigitalOcean except
  the administrator's droplet picker. Each part keeps its own error, so a
  token missing one scope still shows the rest.
- **An action's life is `servers/actions.py`**: waiting → the agent's
  database copy → dumped → the worker's snapshot (`DO_SNAPSHOT_TOKEN`,
  SA12) → ready → the agent's run → finished / failed / refused. Never let
  an action that can change data skip the copy or the snapshot (SA10), and
  keep the agent's own checks (`act_*` in the agent) even where the
  application already checked: `actions.conf` on the server is the last
  word (SA8).
- **Record a step before the outside call that it starts, never after.**
  v0.369.0 wrote the snapshot's name after DigitalOcean accepted it; the
  write failed (73 characters into 64) and the worker asked again every
  minute — 23 snapshots on the Association's droplet at stop 3 (v0.369.1).
  Any new step that calls DigitalOcean or the agent claims its state first.
- **DigitalOcean is an integration** (phase 5a): `integrations/registry.py`
  entry `digitalocean`, its test `integrations/checks/digitalocean.py`, its
  set-up wizard in the deployment guide's step 12.6 (`wizard:` key; ruled
  12-03-26: it stays the last step of stage 12). The snapshot-token check asks for a snapshot
  of droplet 1, which no chapter owns: refused for permission means the
  token cannot take snapshots; 404 means it can and nothing was made.
- **The page is a list and a page per server** (plan phase 6, Doug 12-03-26
  and 12-04-26): the servers in the shared grid (a click chooses a row, the
  name or a double-click opens it, `?server=<id>`), and a server's page with
  Details, Performance, Actions, Logs and security. **Every action opens a
  pop-up window** (`modal()` in `app.js`), never a form drawn on the page;
  buttons sit on the right; drop-down lists carry no descriptions (the
  window says what an action does). The Performance charts are
  `CBMCharts.renderLines`; the trend's points carry `i`, their place on
  `labels`, because a 24-hour range repeats its end label.
- **Both grids are on the grid standard** (`UI-STANDARDS.md` UI-31, plan
  `prds/grid-standard-plan.md`; neither has a filter): the list of servers
  (the count, Add Server and View Server, no search because the list is
  short) and a server's actions (the count and the search). **Each
  toolbar's one drop-down is declared, never drawn by the page** (GS10):
  the list's Other Actions ▾ and the Actions tab's Run an action ▾ are
  `toolbar.menu`, and the shared piece puts Clear sort and Reset columns at
  their foot. A server's own page keeps its own Other Actions ▾ in its
  header, which is not a grid's. Tests: `tests/test_grid_nofilter.py`;
  local copy: `scripts/dev/grid_nofilter_preview.py`.
- **Agent 1.3.0 reads network traffic** from the default route's card only
  (`/proc/net/route`, then `/proc/net/dev`): Docker's bridges would count
  every request twice. The hourly roll-up keeps each disk and the network
  in its JSON, so no migration.
- **The Set up panel's steps are `service.setup_steps`**, worked out on the
  server; the page only draws them.
- **Never show an old DigitalOcean read as current** (Doug, 12-02-26). A page
  view reads DigitalOcean itself when the stored read is over a minute old
  (`cloud.refresh_if_stale`, once a minute per process at most), and a read
  over two minutes old reaches the page only as "not current" with its time
  (`cloud.mark_stale`) — the card adds a reason, the figures are withheld.
- **The CRM's version and newer releases are `servers/releases.py`** (phase
  7): the version is the `espocrm` container's image tag; the release list
  is read from Docker Hub by the web process, at most every 6 hours, kept
  in memory. **SA14: shown on the page only** — never a condition, never
  an alert; a test fails if `service.py` mentions releases. Tests stub
  `releases.fetch_tags`, so none reaches Docker Hub.
- **Apply a CRM patch is agent 1.4.0's `act_crm_patch`** (plan phase 8,
  SA15 to SA17): a later patch or minor version, never a major. Its order
  is fixed — pull, compose file saved and checked, the PHP containers
  stopped, the cache emptied, a one-off container must say `isInstalled`
  `true`, `up --no-deps espocrm`, the start-up log read (*ready to handle
  connections* / *Migration failed* / the install action), websocket and
  daemon, `docker restart espocrm-nginx` (it keeps the old address and
  answers 502), `app-check` (every line but cron decides), the version read
  back. **Never a `compose up` without `--no-deps`**: it would recreate the
  database. Never wait on a health check: Cleveland's has none. The
  application refuses a minor version to an agent older than 1.4.0
  (`actions.MINOR_AGENT`). Tests drive it through `servers_fakes.FakeDocker`.
- **Every command the agent runs has its standard input closed** (`run()`
  and the database copy's `Popen`); a test fails otherwise.
- The CRM's data folder differs between servers (the Association's is
  `data/espocrm/persistent/data`); the agent finds it from the `espocrm`
  container's mount for `/var/www/html/data`, never a fixed path.

## Releasing to the chapters when this tool is finished (Doug, 12-02-26)

Doug wants Boston on the latest build once Server Administration is finished
(an out-of-turn release, as v0.368.0 was on 12-02-26 14:25). The session that
closes the tool cuts it, in this order, and stops where marked:

1. **Preflight.** `main` clean (`git status --porcelain --untracked-files=no`
   empty: another session's uncommitted work blocks the cut). The full suite
   passes on the commit to be cut, run in the separate worktree
   `~/work/release-check` (`git -C ~/work/release-check checkout --detach
   <commit>`, `uv sync`, `uv run pytest -q`), never in the shared checkout,
   where other sessions' half-done edits mix in. One Alembic head
   (`uv run alembic heads`). `./scripts/cut_release.sh --dry-run`.
2. **Cut**: `./scripts/cut_release.sh` (stamp commit plus tag, local only).
3. **Stop: Doug pushes** `git push origin main <tag> release`. That one push
   deploys Boston's production and Lakeside.
4. **Verify Boston** (`https://apps.bbmentors.org/healthz`: version and
   releaseTag both the new tag; worker heartbeat; `database: ok`;
   `overrideCount` 3). In Boston's web container (`doctl --context
   boston-central apps console 4fab6656-0309-47d0-b339-b07a074bd37b web`, the
   pty pipe in memory `do-app-console-scripting`): `alembic_version` at the
   new head, its three overrides unchanged (public events page on, acronym
   BBM, the colour file address). The worker log free of errors
   (`doctl --context boston-central apps logs <app-id> delivery-worker
   --tail 300`). Boston's EspoCRM integration test passes (run read-only from
   the build computer with `~/.config/cbm-boston/boston.env`, parsed in
   Python, never sourced). Lakeside: `scripts/promote.py
   362feb29-5dcd-47cb-97d5-b44530ebc2dc --status`.
5. **Report**, then put to Doug whether `SERVER_ADMIN` is switched on at
   Boston: it ships off, and switching it on is a separate decision.

## The CRM servers' images

Moved verbatim from the root `CLAUDE.md` on 12-15-26 00:38 (open item 133, Doug's choice of option A), which had passed its limit of 80,000 characters.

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
  server running agent 1.4.0 or later — every server does: Cleveland's
  production and the Association since 12-07-26, Boston since 12-13-26
  (plan phase 8, `OPEN-ITEMS.md` #103 (a)). Cleveland
  production's database is pinned by digest and sits behind a DigitalOcean
  firewall.
