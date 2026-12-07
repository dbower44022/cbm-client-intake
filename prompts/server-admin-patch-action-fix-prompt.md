# Kickoff prompt — fix Server Administration's *Apply a CRM patch*

Last Updated: 12-06-26 21:21 · Revision 1.0 — change log at the end.

Operating mode: DETAIL.

You are fixing one action of the Server Administration module in `~/Dropbox/Projects/cbm-client-intake`: **Apply a CRM patch**, which moves a chapter's CRM server to a later EspoCRM release of the same version. On 12-06-26 three EspoCRM upgrades (Cleveland's production 9.3.10 → 9.3.11 → 10.1.5, the Business Mentors Association's 10.0.12 → 10.1.5, Boston's 10.0.10 → 10.1.5) showed that the action, as built, reports a working patch as failed, restarts the database it should not touch, and leaves the CRM answering errors afterwards. Until it is fixed, patches go through `scripts/upgrade_espocrm10.sh`, which already handles all of it.

## Before anything else

1. Run `~/Dropbox/Projects/dev-environment/scripts/project-doctor.sh ~/Dropbox/Projects/cbm-client-intake`, then `git fetch` and `git log --oneline origin/main..main`. Confirm what is pushed from git, never from a document.
2. Read, in this order:
   - `servers/CLAUDE.md` — the rules every change to this module keeps (standard library only, outward-only agent, the action life cycle, SA8, SA10, "record a step before the outside call").
   - `prds/server-admin-plan.md` — rulings SA1 to SA14 (binding), § 7's phases and their stops, § 7 item 7b (what counts as a patch, a minor and a major version).
   - `server-administration.md` § 5 — the staff guide's words for the action, which must stay true.
   - `prds/espocrm-10-upgrade-plan.md` §§ 9 to 12 — EspoCRM 10's Docker layout and everything the 12-06-26 upgrades learned.
   - `scripts/upgrade_espocrm10.sh` — the working reference: what a correct patch does, step by step.
   - `server_agent/cbm_server_agent.py`, `act_crm_patch` and `run`; `servers/actions.py`; `tests/test_servers.py` and `tests/servers_fakes.py`.
   - `OPEN-ITEMS.md` #103 item (a) and #96.

## The faults, with their evidence

1. **A working patch is reported as failed.** `act_crm_patch` waits up to 15 minutes for the `espocrm` container's health to read `healthy`. Cleveland production's compose file defines no health check for that container, so the health is never `healthy` and the action ends *Failed* — "espocrm did not report healthy within 15 minutes" — although the patch worked (action of 12-06-26 11:32, EspoCRM 9.3.10 → 9.3.11, verified on the Details tab). Boston's and the Association's compose files do define one. Readiness must not depend on a health check a server may not have.
2. **The database is restarted.** The action runs `docker compose up -d espocrm espocrm-daemon espocrm-websocket` without `--no-deps`. Since 12-06-26 Cleveland production's compose file pins the database by digest (`mariadb@sha256:b1c7bf836e64…`) while the running container was created as `mariadb:latest`, so Docker Compose sees the database's configuration as changed and recreates it with the CRM. Inferred from Docker Compose's behaviour, not yet observed: confirm before relying on it.
3. **The CRM answers 502 afterwards.** When the CRM container is recreated it gets a new address on Docker's network; nginx keeps the old one and answers 502 until nginx itself is restarted. Observed on the Association's server 12-06-26 20:55, for about ten seconds until a manual `docker restart espocrm-nginx`. The action never touches nginx, so every patch through the page would leave the CRM in errors, on every server.
4. **EspoCRM 10's start-up must be read, not assumed.** On EspoCRM 10 the image's entrypoint runs EspoCRM's `migrate` on start: success ends with "Completed." and php-fpm's "ready to handle connections"; failure prints "Migration failed: customizations may be incompatible with the new version" and the container restarts in a loop. A stale cache once made the 10.x image run its **install** action on a live CRM (the 9.3 → 10 move, § 10 finding 4); `upgrade_espocrm10.sh` empties `data/espocrm/persistent/data/cache` and proves `config:get isInstalled` is `true` with a one-off container before starting. Decide with Doug whether the agent does the same for a same-version patch.
5. **Standard input.** On 12-06-26 a `docker compose run` inside a script streamed over SSH read the rest of the script and the run ended silently with the CRM stopped. The agent's `run()` passes `input=None`, which inherits the agent's own standard input: confirm whether any Docker command the agent runs can wait on or read it, and close it (`stdin=subprocess.DEVNULL`) if so.

Already fixed by the new layout, nothing to do: the agent's "the CRM's data folder was not found" (Cleveland production now mounts `persistent/data` at `/var/www/html/data`). crm-test is the only server left on EspoCRM 9.3's legacy layout and is to be shut down (Doug, 12-06-26): do not build for the legacy layout.

## The first stop: a plan, not code

Write a **phase 8** in `prds/server-admin-plan.md` (revision, change log, the standards in `~/.claude/CLAUDE.md`): the faults above as you have confirmed them, the fix for each, the agent's new version (1.4.0), the tests, and its stopping points. Put to Doug, one at a time, with the consequential decision template, only what passes the two-part test. Questions that likely do:

- **Readiness:** what makes a patch "done" — EspoCRM's own `bin/command app-check` (and which of its lines count: "Cron is enabled" fails on purpose on a server with cron off), the entrypoint's log lines, or both.
- **Minor versions** (10.0 → 10.1): today the agent refuses them by design (§ 7 item 7b, SA14). The Association's and Boston's minor upgrades on 12-06-26 needed nothing a patch does not; whether the page may now offer a minor version is Doug's ruling, not yours.
- **The cache step** of fault 4, for a same-version patch.

Also, in this same first stop, change the one line of the project `CLAUDE.md` that sends future sessions to *Apply a CRM patch* (under Deployment, "The CRM droplets pin their EspoCRM image…"): until the fix is live, a patch goes through `scripts/upgrade_espocrm10.sh`.

**Stop 1:** the plan and the `CLAUDE.md` line, committed locally; Doug approves the plan.

## After approval

- **Stop 2 — the build:** agent 1.4.0 (`AGENT_VERSION`), the application side if the plan needs one, tests for each fault (the fakes in `tests/servers_fakes.py`; a server with and without a health check; the database never in the `compose up`; nginx restarted after the CRM is ready; a migration failure reported in words), `CHANGELOG.md`, the version bump, `server-administration.md` § 5 kept true. Local commit; Doug reviews and pushes.
- **Stop 3 — the live check, on the Association's server first** (it is the test system): reinstall the agent there (the install script is served by the application; see `servers/CLAUDE.md`). A real patch needs a later EspoCRM release than the 10.1.5 every server runs since 12-06-26: if none exists yet, say so, and propose how to prove the action without one (for example a throwaway server built from the Association's snapshot `pre-espocrm-10.1.5-20261207`, set back to 10.1.4) — Doug chooses.
- **Stop 4:** the agent reinstalled on Cleveland's production and Boston's servers; `OPEN-ITEMS.md` #103 (a) closed; the `CLAUDE.md` line restored to "through *Apply a CRM patch*".

## Rules that bind this work

- Code is committed in this local clone; **Doug reviews and pushes**. Never push unless he asks, and then push only the commits he named: list `git log origin/main..main` in its own command, read it, then push in a separate command; an unnamed commit means stop and ask.
- Never run anything on a CRM server without Doug's go for that server. The Association's server is the test system; Cleveland's production and Boston's are live.
- Never probe a server's SSH port with a bare connection in a loop: fail2ban counts it as failed sign-ins. Cleveland production's fail2ban ignores Doug's desktop computer's address (`/etc/fail2ban/jail.d/cbm-ignore.local`); the other servers have no fail2ban yet.
- Every reply follows the Reply Format and Step-by-Step Instructions standards in `~/.claude/CLAUDE.md`; every instruction to Doug names the computer and starts with a `cd`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-06-26 21:21 | Claude (Claude Code) | Approved by Doug as written. |
| 0.1 | 12-06-26 21:20 | Claude (Claude Code) | First version, from the 12-06-26 EspoCRM upgrades of Cleveland's production, the Association's and Boston's CRMs (`prds/espocrm-10-upgrade-plan.md` §§ 9–12, `OPEN-ITEMS.md` #103). |
