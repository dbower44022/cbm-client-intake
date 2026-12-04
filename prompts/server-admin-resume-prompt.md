# Resume prompt — Server Administration

Last Updated: 12-03-26 23:10 · Revision 1.4 — change log at the end.

Operating mode: DETAIL.

You are resuming the Server Administration module in
`~/Dropbox/Projects/cbm-client-intake`. Read, in this order: the plan
`prds/server-admin-plan.md` (rulings SA1 to SA13, phases 0 to 5, its status
lines), `servers/CLAUDE.md` (the rules a change must keep), the staff guide
`server-administration.md`, and `OPEN-ITEMS.md` #96, which lists what is
owed. Confirm what is pushed with `git log origin/main..main`, never from a
document.

Where it stands: every code release through v0.373.1 is pushed and live
(later commits may be documents only; check). The agent
runs on the Business Mentors Association's CRM server and on Cleveland's
production CRM server (`cbm-espocrm-prod`); both deployments have Server
Administration on and both DigitalOcean tokens set. Stops 1 to 4 passed;
stop 5 passed except the course (its section 3). Boston is enrolled too
(12-03-26, Doug: "Boston is done. It went well!").

Start by asking Doug, one question at a time, in this order:
1. ~~His ruling on deployment-guide step 12.6~~ ruled 12-03-26 (A): it stays
   the last step of stage 12, marked done for real on Boston.
2. The course (stop 5, section 3): whether to run it now. Doug Bower
   (`doug.bower@mentorsassociation.org`) can take it: read 12-03-26, he is
   a regular user (not a CRM administrator) and a member of the System
   Management Team, so section 5.3's refusal shows as written. The
   *System Management* entry in Training sign-ins (#96 item 4) is for real
   trainees and does not block this run.
3. #96 items 6 and 7: deleting the old `server-admin-readonly` token from the
   Association's Owner sign-in, and the Association server's findings in
   #94. #94 also says the same checks are owed on Cleveland production and
   Boston: both servers are now enrolled, so read their Server
   Administration cards and security tabs before proposing any probe.
4. His comments on `chapter-website-integration-guide.md` (draft 0.1). Only
   the comments can be finished now: the Squarespace check and publishing
   wait for Boston's values (#96 item 8).

Another session may be working in this folder (on 12-03-26 User
Administration had uncommitted changes in `core/espo.py` and `users/`).
Stage and commit only this session's files, by path.

Never write a runbook before reading the live state yourself (the worker log,
`/healthz`, the CRM read-only); every runbook names the computer and opens
with its `cd` step, each section that uses a terminal opening its own.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.4 | 12-03-26 23:10 | Claude (Claude Code) | Corrected: Doug Bower is a regular user in the System Management Team (read from the Association's CRM), so he can take the course; the training sign-in no longer blocks it. Step 12.6 ruled (A). |
| 1.3 | 12-03-26 23:06 | Claude (Claude Code) | Reviewed (Doug's choice A): the training sign-in moved ahead of the course, which halts at 5.3 for an administrator; 12.6's "not yet done on a real chapter" line flagged; #96 items 6–7 and #94 on the two newly enrolled servers added as question 3; the website guide's limit stated; the parallel-session warning. |
| 1.2 | 12-03-26 22:57 | Claude (Claude Code) | Boston enrolled. |
| 1.1 | 12-03-26 22:54 | Claude (Claude Code) | Everything pushed; Boston moved to its own session; the questions to ask now. |
| 1.0 | 12-02-26 23:37 | Claude (Claude Code) | First version, at the close of the 12-02-26 session. |
