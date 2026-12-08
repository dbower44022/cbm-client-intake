# Central services — requirements and plan

Last Updated: 12-08-26 18:05 · Revision 0.15 — draft, requirements being gathered one decision at a time.

## Purpose

The Business Mentors Association runs a central system that provides services to every chapter's application. The central system has its own database, its own application programming interface (API) and its own user interface. Each chapter's application writes to the central system and reads from it.

The first service is the reporting and management of problems and enhancements. A **report** is one thing a person submits from a chapter's application: either a problem (something broken) or an enhancement (something they want added or changed). Later services, such as sharing a list of mentors between chapters, are written to the same central system.

## Decisions

**CS1 — Reports live in a central Association system (Doug, 12-08-26, option D).** Each chapter's application sends its reports to a central system the Association runs, and reports are managed there. Rejected: a ClickUp task created from the application (A), a system inside each chapter's application (B), and both synchronised (C). The central system is a real service with its own database, API and user interface, built to host further central services; sharing mentors between chapters is the named example. It is a production service: it cannot be the Association's application as it runs today, because that is the test system and its CRM is restored on demand.

**CS2 — The central system is this repository, deployed in a central role (Doug, 12-08-26, option B).** A new package is switched on only in a production deployment the Association runs; chapter deployments carry it dark. Rejected: a new repository (A) and an EspoCRM instance with an application user interface (C). Consequence: the central API must accept requests from chapters running older releases, so a written versioning rule is owed.

**CS3 — The central system keeps its data in its own PostgreSQL database, migrated by Alembic (decided by Claude, announced 12-08-26).** It follows from CS2 and from Doug's 12-08-26 ruling that users never sign in to the CRM: the central system has no CRM. Doug may reopen it.

**CS4 — The central deployment runs in the Association's DigitalOcean account and tracks the `release` branch (Doug, 12-08-26, option A).** It updates on the Sunday 17:00 UTC train with the chapters. The Association's test application, which tracks `main`, also switches on the central role and is the test copy of the central system. Rejected: tracking `main` (B) and a pinned tag promoted by hand (C). Consequence: the central API must accept requests from chapters both behind it (older releases) and ahead of it (Cleveland's production, which tracks `main`). The account was decided by Claude, announced the same day.

**CS5 — Each chapter is a record in the central database, and a chapter's application proves which chapter it is with a token obtained by enrollment (Doug, 12-08-26, option B with a chapter record).** The central administrator creates the chapter's record and is shown a short, single-use, expiring enrollment code. The chapter's administrator enters the code in the chapter's System Settings; on first contact the chapter's application trades it for a long token, which the central system stores only as a SHA-256 hash (the Server Administration pattern, `servers/service.py`). Revoking the token cuts off one chapter alone; a lost token means a new code and a new enrollment. Rejected: a key pasted by hand (A) and signed requests (C). Accepted consequence: the token proves which chapter is speaking, not which person; the central system takes the chapter's word for who reported.

**CS6 — The chapter record holds identity, contacts and what the chapter sends; the fleet console and the chapter information form follow, in that order (Doug, 12-08-26, "A, then B and C").** First build: name, abbreviation, short name, status, application and CRM web addresses, support contacts, enrollment and token state, and from each request the version and release tag last run and when the chapter was last heard from. Later, B: the central system polls each chapter's `/healthz` and becomes the phase 5 fleet console. This moves phase 5 from CRMBuilder (`prds/chapter-network/DECISIONS.md` proposal 8, 08-31-26), which must be updated when B is planned. Then C: the chapter information form (deployment guide step 8) is filled in on the central system and the values file is generated from the record. Until C, chapter details exist in both the values file and the record.

**CS7 — People sign in through their own chapter's application (Doug, 12-08-26, option B).** A *Central services* tile in the chapter's application opens the central screens; the chapter's application vouches for the person with a short-lived signed hand-off over its enrollment token (CS5). The central system keeps the list of who may use it and in what role, by chapter and user name. Access ends when a person's chapter sign-in ends. People with no chapter, such as Association officers, sign in as CS9 sets out. Rejected: the central system's own accounts (A) and Google sign-in (C).

**CS8 — Every signed-in person may report, from every staff and mentor page, straight to the central queue (Doug, 12-08-26, option A).** A *Report a problem or idea* button is added to every staff and mentor page through one shared script, as the Training button is. Public forms carry no button. Reports go directly to the central system; there is no chapter triage step. Rejected: designated reporters only (B) and chapter triage first (C). Accepted consequence: support questions, duplicates and complaints arrive mixed with real defects, and the central queue has to sort them.

**CS9 — Association-only people sign in through an existing chapter's application (Doug, 12-08-26, option C).** Such a person is given a sign-in on a chapter's application, Cleveland's being the obvious host, with a role that sees none of that chapter's records; the central system's list marks them as Association people. The move to a production CRM of the Association's own (A) comes when the Association needs one for another reason, such as mentor sharing or the chapter information form; those people then get new sign-ins. Rejected for now: a production CRM for the central deployment (A) and Google sign-in (B). Accepted consequence: the host chapter's administrators manage these accounts meanwhile.

**CS10 — A report captures structured answers, automatic context, the browser's recent errors and an automatic screenshot (Doug, 12-08-26, option C).** The reporter chooses *Problem* or *Idea*, gives a short title, and answers *What were you trying to do?*, *What happened?*, *What did you expect?* and *How urgent is it?* The application adds the chapter, application, page address, record id, version and release tag, the reporter, the browser, the time, and the last few failures this browser reported (the `client-error` lines). A screenshot of the page is captured automatically. Rejected: typed text and context only (A), and the same with an optional, reporter-supplied screenshot (B). Accepted consequences: a longer form, urgency chosen by the reporter, and a screenshot that will usually show client details; who may see it is CS11.

**CS11 — A report's words and context are visible network-wide; its screenshot and record id only to the reporter's chapter and the Association's support team (Doug, 12-08-26, option B).** Everyone with access to the central system sees the title, the answers and the automatic context, so duplicates are spotted and ideas gather support across chapters. The screenshot and the record id are shown only to people of the reporter's own chapter and to the Association's support team, a role in the central list (CS7). The rule applies to every screen and every API answer that shows a report. Rejected: everyone sees everything (A) and each chapter sees only its own reports (C). Still to settle as detail: the reporter sees the screenshot before sending and may remove it; the form warns against typing a client's name.

**CS12 — ClickUp is retired for requests; the committee works only in the central system (Doug, 12-08-26, option A).** Triage, scheduling, assignment, priorities and closing all happen in the central screens, and the committee's two-weekly review runs from them. ClickUp keeps only Doug's development lists (the Features lists). This amends the 09-18-26 ruling that requests go through ClickUp; `prds/chapter-network/DECISIONS.md` and deployment guide step 18 must be updated when the central system goes live. Rejected: the central system as the front door with accepted items sent to ClickUp (B), and both kept with no connection (C). Accepted consequences: the central system must provide scheduling, assignment and committee views before ClickUp is dropped, and a scheduled item's development work may still be tracked in a Features list.

**CS13 — Problems and enhancements have separate status sets (Doug, 12-08-26, option B plus Approved).** A problem moves through *New*, *Confirmed*, *Scheduled* and *Fixed*, or ends as *Can't reproduce* or *Duplicate*. An enhancement moves through *New*, *Under review*, *Approved*, *Planned* and *Built*, or ends as *Declined* or *Duplicate*. *Approved* was added by Doug; Claude placed it between *Under review* and *Planned* (the committee agrees the enhancement is wanted, then plans when). *Fixed* and *Built* record the version they shipped in. Rejected: one shared set (A) and open or closed with a resolution (C). Not adopted with B, and open to Doug: *Needs information* (waiting on the reporter), *In progress*, and the computed *Live at your chapter*. A report entered under the wrong kind changes kind and status set.

**CS14 — Two roles change statuses: the support team and the committee (Doug, 12-08-26, option A).** The support team moves a report from *New* to *Confirmed*, *Under review*, *Can't reproduce* or *Duplicate*, and marks *Fixed* or *Built* when the release ships. The committee approves, declines, schedules or plans. A person in both groups holds both roles. Rejected: one role recording the committee's decisions (B) and anyone may change any status (C). Still to settle as detail: an administrator role manages chapters and the people list; every status change is logged; reporters never change a status but may add information.

**CS15 — *Scheduled* and *Planned* point at a target release (Doug, 12-08-26, option A).** The committee schedules a problem, or plans an enhancement, for a Sunday release train, for example "the 12-20 release". The reporter sees that date. A missed target is moved by hand to a later release. Rejected: a two-week review cycle (B) and a ranked list with no dates (C). Accepted consequences: a weekly promise is visible to every reporter, and missed targets must be moved. Still to settle as detail: whether an urgent problem may go to an out-of-turn release.

**CS16 — The support team sets priority at triage on a defined four-level scale; the reporter's urgency is kept alongside (Doug, 12-08-26, option B).** *Critical*: work has stopped, or data is being lost or exposed; it may go to an out-of-turn release. *High*: a main task is impaired with no reasonable workaround. *Normal*: a workaround exists. *Low*: cosmetic or a minor annoyance. Rejected: the reporter's urgency as the priority (A) and the committee setting it at the review (C). Still to settle as detail: the committee may change a priority at the review; whether enhancements carry a priority (Claude's view: problems only).

## Open questions, in the order they will be discussed

1. Assignment (CS17).
2. Replies and conversation between the reporter and the support team.
3. What the reporter sees afterwards.
4. What happens when the central system is unreachable.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.15 | 12-08-26 18:05 | Claude (Claude Code) | CS16 recorded: priority set at triage on four levels. |
| 0.14 | 12-08-26 17:55 | Claude (Claude Code) | CS15 recorded: a target release. |
| 0.13 | 12-08-26 17:45 | Claude (Claude Code) | CS14 recorded: the support team and the committee. |
| 0.12 | 12-08-26 17:35 | Claude (Claude Code) | CS13 recorded: separate status sets, with Approved for enhancements. |
| 0.11 | 12-08-26 17:25 | Claude (Claude Code) | CS12 recorded: ClickUp retired for requests. The report's life split into three questions. |
| 0.10 | 12-08-26 17:15 | Claude (Claude Code) | CS11 recorded: screenshot and record id limited. ClickUp moved ahead of the report's life, which depends on it. |
| 0.9 | 12-08-26 17:05 | Claude (Claude Code) | CS10 recorded: structured questions and an automatic screenshot. Screenshot visibility added as CS11. |
| 0.8 | 12-08-26 16:55 | Claude (Claude Code) | CS9 recorded: Association-only people sign in through a chapter's application; CS7 points to it. |
| 0.7 | 12-08-26 16:45 | Claude (Claude Code) | CS8 recorded: every signed-in person reports, straight to the central queue. |
| 0.6 | 12-08-26 16:30 | Claude (Claude Code) | CS7 recorded: sign-in through the chapter's application. Open question added for Association-only people. |
| 0.5 | 12-08-26 15:40 | Claude (Claude Code) | CS6 recorded: the chapter record's first contents; fleet console and chapter information form to follow. |
| 0.4 | 12-08-26 15:30 | Claude (Claude Code) | CS5 recorded: the chapter record and enrollment. |
| 0.3 | 12-08-26 14:25 | Claude (Claude Code) | CS4 recorded: the Association's account, the `release` branch, the test application as the test copy. |
| 0.2 | 12-08-26 14:12 | Claude (Claude Code) | CS2 (this repository, central role) and CS3 (own PostgreSQL database) recorded; open questions renumbered. |
| 0.1 | 12-08-26 14:05 | Claude (Claude Code) | Created. CS1 recorded; open questions listed. |
