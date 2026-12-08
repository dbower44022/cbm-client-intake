# Central services — requirements and plan

Last Updated: 12-08-26 14:05 · Revision 0.1 — draft, requirements being gathered one decision at a time.

## Purpose

The Business Mentors Association runs a central system that provides services to every chapter's application. The central system has its own database, its own application programming interface (API) and its own user interface. Each chapter's application writes to the central system and reads from it.

The first service is the reporting and management of problems and enhancements. A **report** is one thing a person submits from a chapter's application: either a problem (something broken) or an enhancement (something they want added or changed). Later services, such as sharing a list of mentors between chapters, are written to the same central system.

## Decisions

**CS1 — Reports live in a central Association system (Doug, 12-08-26, option D).** Each chapter's application sends its reports to a central system the Association runs, and reports are managed there. Rejected: a ClickUp task created from the application (A), a system inside each chapter's application (B), and both synchronised (C). The central system is a real service with its own database, API and user interface, built to host further central services; sharing mentors between chapters is the named example. It is a production service: it cannot be the Association's application as it runs today, because that is the test system and its CRM is restored on demand.

## Open questions, in the order they will be discussed

1. What the central system is built as: its codebase and deployment (CS2).
2. Where the central system's data is kept.
3. How a chapter's application proves who it is to the central system.
4. How people sign in to the central system's user interface, and who may.
5. Who may report, and from where.
6. What a report captures.
7. The life of a report: triage, statuses, assignment, replies to the reporter.
8. What the reporter sees afterwards.
9. What happens to ClickUp and the committee's two-weekly review.
10. What happens when the central system is unreachable.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-08-26 14:05 | Claude (Claude Code) | Created. CS1 recorded; open questions listed. |
