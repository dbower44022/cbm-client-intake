# Resume prompt — Server Administration

Last Updated: 12-03-26 23:05 · Revision 1.2 — change log at the end.

Operating mode: DETAIL.

You are resuming the Server Administration module in
`~/Dropbox/Projects/cbm-client-intake`. Read, in this order: the plan
`prds/server-admin-plan.md` (rulings SA1 to SA13, phases 0 to 5, its status
lines), `servers/CLAUDE.md` (the rules a change must keep), the staff guide
`server-administration.md`, and `OPEN-ITEMS.md` #96, which lists what is
owed. Confirm what is pushed with `git log origin/main..main`, never from a
document.

Where it stands: everything through v0.373.1 is pushed and live. The agent
runs on the Business Mentors Association's CRM server and on Cleveland's
production CRM server (`cbm-espocrm-prod`); both deployments have Server
Administration on and both DigitalOcean tokens set. Stops 1 to 4 passed;
stop 5 passed except the course (its section 3). Boston is enrolled too
(12-03-26, Doug: "Boston is done. It went well!").

Start by asking Doug, one question at a time, in this order:
1. His ruling on deployment-guide step 12.6 (keep it at the end of stage 12,
   or where it belongs).
2. Whether to run the course (stop 5, section 3) now.
3. His comments on `chapter-website-integration-guide.md` (draft 0.1).

Never write a runbook before reading the live state yourself (the worker log,
`/healthz`, the CRM read-only); every runbook names the computer and opens
with its `cd` step, each section that uses a terminal opening its own.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.2 | 12-03-26 23:05 | Claude (Claude Code) | Boston enrolled. |
| 1.1 | 12-03-26 22:54 | Claude (Claude Code) | Everything pushed; Boston moved to its own session; the questions to ask now. |
| 1.0 | 12-02-26 23:37 | Claude (Claude Code) | First version, at the close of the 12-02-26 session. |
