# Resume prompt — Server Administration

Last Updated: 12-04-26 19:03 · Revision 1.5 — change log at the end.

Operating mode: DETAIL.

You are resuming the Server Administration module in
`~/Dropbox/Projects/cbm-client-intake`. Read, in this order: the plan
`prds/server-admin-plan.md` (rulings SA1 to SA13, phases 0 to 6, its status
lines), `servers/CLAUDE.md` (the rules a change must keep), the staff guide
`server-administration.md`, and `OPEN-ITEMS.md` #96, which lists what is
owed. Confirm what is pushed with `git log origin/main..main`, never from a
document.

Where it stands: all code is pushed and live (12-04-26). Phase 6 replaced
the cards with a grid of servers and a page per server (Details,
Performance, Actions, Logs and security), every action in a pop-up window,
buttons on the right, the reason column last and named *Why this status*;
agent 1.3.0 reads network traffic. The Association's server runs 1.3.0
(stop 6.2 passed). Cleveland's production server was handed its runbook
(https://claude.ai/artifact/Kbi7FmP4CH1qrEM5ZeJBRm) but has not reported
back. Boston's server stays on 1.2.0 until a release carries 1.3.0 to
Boston's application.

Start by asking Doug, one question at a time, in this order:
1. Stop 6.3: whether he ran the production runbook, and its report-back
   lines. Before asking, read production's Server Administration page if a
   read-only way is available, so the question names what it shows.
2. The course, stop 6.4 (it is also stop 5, section 3): whether to run it
   now. It is revision 0.3, rewritten for the new page. Doug Bower
   (`doug.bower@mentorsassociation.org`) can take it: a regular user in the
   System Management Team, so step 5.3's refusal shows as written.
3. Boston: whether a release should carry agent 1.3.0 there now, or wait
   for the Sunday train; then Boston's reinstall.
4. #96 items 6 and 7: the old `server-admin-readonly` token on the
   Association's Owner sign-in, and the Association server's findings in
   #94 (read Cleveland production's and Boston's security tabs too before
   proposing any probe).
5. His comments on `chapter-website-integration-guide.md` (draft 0.1); the
   Squarespace check and publishing wait for Boston's values (#96 item 8).

Other sessions work in this folder and commit and push there too. Stage and
commit only this session's files, by path, and before a push list what
`git log origin/main..main` would carry.

Never write a runbook before reading the live state yourself (the worker log,
`/healthz`, the application's own page read-only); every runbook names the
computer and opens with its `cd` step, each section that uses a terminal
opening its own. SSH from this session to a CRM server is refused by the
permission rules: server steps go in a runbook for Doug.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.5 | 12-04-26 19:03 | Claude (Claude Code) | Session closed after phase 6: the new layout live, stop 6.2 passed, stop 6.3 handed over; the questions to ask now. |
| 1.4 | 12-03-26 23:10 | Claude (Claude Code) | Corrected: Doug Bower is a regular user in the System Management Team (read from the Association's CRM), so he can take the course; the training sign-in no longer blocks it. Step 12.6 ruled (A). |
| 1.3 | 12-03-26 23:06 | Claude (Claude Code) | Reviewed (Doug's choice A): the training sign-in moved ahead of the course, which halts at 5.3 for an administrator; 12.6's "not yet done on a real chapter" line flagged; #96 items 6–7 and #94 on the two newly enrolled servers added as question 3; the website guide's limit stated; the parallel-session warning. |
| 1.2 | 12-03-26 22:57 | Claude (Claude Code) | Boston enrolled. |
| 1.1 | 12-03-26 22:54 | Claude (Claude Code) | Everything pushed; Boston moved to its own session; the questions to ask now. |
| 1.0 | 12-02-26 23:37 | Claude (Claude Code) | First version, at the close of the 12-02-26 session. |
