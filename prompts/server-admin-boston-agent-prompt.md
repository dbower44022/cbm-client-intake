# Kickoff prompt — Boston's Server Administration agent to 1.4.1, and the snapshots

Last Updated: 12-07-26 01:57 · Revision 1.0 — change log at the end.

Operating mode: DETAIL. Run on or after Sunday 12-13-26, once the release train has carried v0.401.1 or later to Boston's application.

## Before anything else

1. Run `~/Dropbox/Projects/dev-environment/scripts/project-doctor.sh ~/Dropbox/Projects/cbm-client-intake`, then `git fetch` and `git log --oneline origin/main..main`.
2. Read `prds/server-admin-plan.md` phase 8 (stops 8.3 and 8.4) and `OPEN-ITEMS.md` #103 items (a), (c), (d).

## The work, each step with Doug's go for that server

1. **Boston's application serves agent 1.4.1:** `https://apps.bbmentors.org/healthz` reads v0.401.1 or later, and `https://apps.bbmentors.org/servers/api/agent/agent.py` carries `AGENT_VERSION = "1.4.1"` or later. If not, stop: the release has not reached Boston.
2. **Reinstall the agent on Boston's CRM server** (`root@209.97.157.6`, key `~/.ssh/crm-boston`): `curl -fsSL https://apps.bbmentors.org/servers/api/agent/install.sh | bash`, no code. It replaces the program only. Check the agent is active and reads 1.4.1; no CRM container restarts.
3. **Close `OPEN-ITEMS.md` #103 (a)** and change the `CLAUDE.md` line under Deployment so every server patches through *Apply a CRM patch*.
4. **The pre-upgrade snapshots**, after their clean week, each with Doug's go: `pre-espocrm-10.1.5-20261207` in the Association's team (doctl context `bma`) and in Boston's (`boston-central`); `sa-cleveland-production-crm-20261207-0103-take-snapshot` (id 258244647, Cleveland's 9.3 way back). Read first that each CRM has run cleanly since 12-06.

## Rules

Doug reviews and pushes; never push unless asked, and then only the commits named. Never probe a server's SSH port in a loop: Boston, the Association and Cleveland's production all run fail2ban now (Doug's desktop computer is on each ignore list). Claude Code's automatic permission check refuses a server change without an explicit go from Doug for that change: ask for it in words, per server.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-07-26 01:57 | Claude (Claude Code) | Written at the close of the phase 8 session. |
