# Kickoff · 164 — Dismissing reminders and alerts on the home page

Last Updated: 12-22-26 22:52 · Revision 0.1 — change log at the end.

## The line Doug types into a new session

Role: design session. Topic: 164-dismiss-reminders. Read coordination/design-session.md, then /home/doug/Dropbox/Projects/cbm-client-intake/coordination/kickoff/164-dismiss-reminders.md, and begin.

## The request, in Doug's words (12-22-26 22:52)

"cxreate a new topic - dismissing reminders and alerts on the home page."

He has said no more yet: which reminders, what a dismissal means and why it came up are the session's first questions. The new home page went on at Cleveland's production that afternoon.

## What is known (read in the code, 12-22-26)

- The home page's Reminders are worked out each time from the records; their rules are `portal/needs.py`. A row goes away by itself when the work is done.
- Most cannot be dismissed: No contact, Overdue sessions, Notes, Email, Summary, New engagement, Calls, Declined, and the staff queues.
- Three can: a change on a defect report or a question about one, a client's new feedback, and the *Training to complete* bar. Each dismissal is stored on the server for that member, never only in the browser (`UI-STANDARDS.md` UI-19), in two different stores.
- Chapter News has its own rule: an ordinary item has Dismiss; one that must be acknowledged does not.
- The present reason, in the code: only a reminder that nothing else resolves is dismissible. The new topic questions that rule, so the design must say what replaces it.
- "Alerts" may mean more than Reminders. The home page also shows Chapter News, birthdays and a member's own panels; ask Doug which he means.

## What to analyse

1. Which kinds a member may dismiss, and which must stay because someone is waiting (a client with no contact, a declined client, an overdue session).
2. What a dismissal means: gone for good, gone until something changes, or put off for a time; and what brings a row back.
3. Dismissing one row, or a whole kind.
4. Staff queues are shared: whether one person's dismissal hides a row from the others.
5. Whether a member can see and undo what they dismissed, and whether staff may see it.
6. One store for every dismissal in place of two, and how long it is kept.
7. Partner and Funder managers' rows behave as mentors' do.

## The deliverable

`prds/164-dismiss-reminders-plan.md`, ending in "Tasks for the coordinator", written one question at a time with Doug.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 22:52 | Claude (Claude Code, coordinator) | First version, from Doug's message and the code. |
