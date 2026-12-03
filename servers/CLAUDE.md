# Server Administration — `servers/` and `server_agent/`

Plan and rulings: `prds/server-admin-plan.md` (SA1 to SA11 are binding).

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
  set-up wizard in the deployment guide's step 12.6 (`wizard:` key, proposed
  and awaiting Doug's ruling). The snapshot-token check asks for a snapshot
  of droplet 1, which no chapter owns: refused for permission means the
  token cannot take snapshots; 404 means it can and nothing was made.
- **The Set up panel's steps are `service.setup_steps`**, worked out on the
  server; the page only draws them.
- The CRM's data folder differs between servers (the Association's is
  `data/espocrm/persistent/data`); the agent finds it from the `espocrm`
  container's mount for `/var/www/html/data`, never a fixed path.
