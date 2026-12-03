# Resume prompt — Server Administration

Last Updated: 12-02-26 23:37 · Revision 1.0 — change log at the end.

Operating mode: DETAIL.

You are resuming the Server Administration module in
`~/Dropbox/Projects/cbm-client-intake`. Read, in this order: the plan
`prds/server-admin-plan.md` (rulings SA1 to SA13, phases 0 to 5, its status
lines), `servers/CLAUDE.md` (the rules a change must keep), the staff guide
`server-administration.md`, and `OPEN-ITEMS.md` #96, which lists what is
owed. Confirm what is pushed with `git log origin/main..main`, never from a
document.

Where it stands: the agent runs on the Business Mentors Association's CRM
server and on Cleveland's production CRM server (`cbm-espocrm-prod`); both
deployments have Server Administration on and both DigitalOcean tokens set.
Stops 1 to 4 passed; stop 5 passed except the course (its section 3).

Start by asking Doug, one question at a time, in this order:
1. Whether to push what is committed and not pushed (OPEN-ITEMS #96 item 1).
2. His ruling on deployment-guide step 12.6 (keep it at the end of stage 12,
   or where it belongs).
3. Whether to finish stop 5 (the course) or start Boston first.

Never write a runbook before reading the live state yourself (the worker log,
`/healthz`, the CRM read-only); every runbook names the computer and opens
with its `cd` step, each section that uses a terminal opening its own.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-02-26 23:37 | Claude (Claude Code) | First version, at the close of the 12-02-26 session. |
