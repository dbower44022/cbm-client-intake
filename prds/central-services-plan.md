# Central services — requirements and plan

Last Updated: 12-08-26 14:25 · Revision 0.3 — draft, requirements being gathered one decision at a time.

## Purpose

The Business Mentors Association runs a central system that provides services to every chapter's application. The central system has its own database, its own application programming interface (API) and its own user interface. Each chapter's application writes to the central system and reads from it.

The first service is the reporting and management of problems and enhancements. A **report** is one thing a person submits from a chapter's application: either a problem (something broken) or an enhancement (something they want added or changed). Later services, such as sharing a list of mentors between chapters, are written to the same central system.

## Decisions

**CS1 — Reports live in a central Association system (Doug, 12-08-26, option D).** Each chapter's application sends its reports to a central system the Association runs, and reports are managed there. Rejected: a ClickUp task created from the application (A), a system inside each chapter's application (B), and both synchronised (C). The central system is a real service with its own database, API and user interface, built to host further central services; sharing mentors between chapters is the named example. It is a production service: it cannot be the Association's application as it runs today, because that is the test system and its CRM is restored on demand.

**CS2 — The central system is this repository, deployed in a central role (Doug, 12-08-26, option B).** A new package is switched on only in a production deployment the Association runs; chapter deployments carry it dark. Rejected: a new repository (A) and an EspoCRM instance with an application user interface (C). Consequence: the central API must accept requests from chapters running older releases, so a written versioning rule is owed.

**CS3 — The central system keeps its data in its own PostgreSQL database, migrated by Alembic (decided by Claude, announced 12-08-26).** It follows from CS2 and from Doug's 12-08-26 ruling that users never sign in to the CRM: the central system has no CRM. Doug may reopen it.

**CS4 — The central deployment runs in the Association's DigitalOcean account and tracks the `release` branch (Doug, 12-08-26, option A).** It updates on the Sunday 17:00 UTC train with the chapters. The Association's test application, which tracks `main`, also switches on the central role and is the test copy of the central system. Rejected: tracking `main` (B) and a pinned tag promoted by hand (C). Consequence: the central API must accept requests from chapters both behind it (older releases) and ahead of it (Cleveland's production, which tracks `main`). The account was decided by Claude, announced the same day.

## Open questions, in the order they will be discussed

1. How a chapter's application proves who it is to the central system (CS5).
2. How people sign in to the central system's user interface, and who may.
3. Who may report, and from where.
4. What a report captures.
5. The life of a report: triage, statuses, assignment, replies to the reporter.
6. What the reporter sees afterwards.
7. What happens to ClickUp and the committee's two-weekly review.
8. What happens when the central system is unreachable.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-08-26 14:25 | Claude (Claude Code) | CS4 recorded: the Association's account, the `release` branch, the test application as the test copy. |
| 0.2 | 12-08-26 14:12 | Claude (Claude Code) | CS2 (this repository, central role) and CS3 (own PostgreSQL database) recorded; open questions renumbered. |
| 0.1 | 12-08-26 14:05 | Claude (Claude Code) | Created. CS1 recorded; open questions listed. |
