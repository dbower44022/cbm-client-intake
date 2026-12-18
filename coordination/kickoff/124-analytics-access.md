# Kickoff · 124 — Figures two teams can no longer see

Last Updated: 12-18-26 18:27 · Revision 0.1 — change log at the end.

## The line Doug types into a new session

Role: design session. Topic: 124-analytics-access. Read coordination/design-session.md, then /home/doug/Dropbox/Projects/cbm-client-intake/coordination/kickoff/124-analytics-access.md, and begin.

## The problem, in Doug's words

Doug's ruling of 12-13-26, option C, built in v0.469.0: Analytics is opened only by the Analytics team and CRM administrators. Two teams lost figures they used to read there. On 12-18-26 Doug answered "124: yes, let's discuss where the lost figures are shown."

## What is known, and how each fact was verified

From `OPEN-ITEMS.md` item 124, written 12-13-26 and not checked again since:

- The figures lost are the **Feedback** page, which Mentor Administration and Submission Admin read, and the **Ambassador Program** page, which the Ambassador review page's users read.
- The item's proposed build draws those pages inside the host applications with the same engine. Five pieces are missing: an endpoint that renders a named system page under the host's own team gate; a declared rule for which host may show which page; refresh, date range, drill-down and export for a hosted page; and the container and chart scripts on those three screens.
- The Association's *Analytics — view* setting reads "Analytics Admin Team, Mentor Team" (read 12-13-26 21:53). The other systems' settings are not yet read.
- The evaluation demo's step 8.3 and the ambassador demo's steps 4.5 and 4.6 send a training sign-in into Analytics. They break under the ruling.
- `ambassador-program.md` and `ambassador-program-overview.md` differ from their published copies on the docs site.
- Related, decided 12-18-26 under topic 133: named rankings outside Analytics are shown only to the Analytics team and administrators.

## What to analyse with Doug

1. Which figures each of the two teams actually needs, and in which screen they work.
2. Whether the hosted-page build in item 124 (1) is right, or whether a smaller answer serves them, such as a fixed panel per screen or membership of the Analytics team.
3. The demos and the published guides: rewrite them, or move the training sign-ins onto the Analytics team at the Association.

## The deliverable

A plan in `prds/124-analytics-access-plan.md` ending in "Tasks for the coordinator", per `coordination/design-session.md`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-18-26 18:27 | Claude (coordinator) | First version, after Doug's answer of 12-18-26. |
