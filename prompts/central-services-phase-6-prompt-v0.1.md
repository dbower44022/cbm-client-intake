# Kickoff prompt — central services, phase 6: production and documentation

Last Updated: 12-13-26 11:56 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-13-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 6 of `prds/central-services-plan.md` (revision 1.5), the last phase of the arc. It has four stopping points:

- **Stop 6a, decisions, before any code:** each open question below that passes the two-part test, brought to Doug with the consequential decision template, one at a time. A question that does not pass is decided and announced at stop 6b.
- **Stop 6b, before any paid infrastructure:** the code that lets the central role run with no CRM is built, tested and committed; Doug pushes it. The session then shows Doug exactly what it will create in the Association's DigitalOcean account (the application, its database, its size and monthly cost) and **creates nothing until Doug says yes in words**. Every `doctl apps create`, `doctl apps update` and `doctl apps create-deployment` is a separate yes.
- **Stop 6c, the central deployment live:** the production central system answers, its first administrator is named, and Cleveland's production, Boston and Lakeside are enrolled, each enrollment code entered by Doug or the chapter's administrator.
- **Stop 6, at the end:** the check below.

Between two stops, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Before choosing a version number or a migration number, read every local branch and worktree as well as `origin/main`, and read them again just before committing: a parallel session took two version numbers during phase 5. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/central-services-plan.md` in full. Binding for this phase: CS1 to CS5 (a production service in the Association's account, tracking `release`, its own PostgreSQL database), CS7 and CS9 (everyone signs in through their own chapter; no central-only users), CS12 (ClickUp retired for requests).
- `OPEN-ITEMS.md` #116, above all **the six things a central deployment needs to run with no CRM**, found 12-12-26, and the items owed for phase 6 recorded since: naming the first administrator without a CRM sign-in, a way back in if the only administrator's chapter account is deleted, an administrator history that does not go through the CRM, and the grid's filter memory without the chapter's portal preferences.
- `central/CLAUDE.md` and `reporting/CLAUDE.md`: what phases 1 to 5 built, and the API versioning rule.
- `DEPLOYMENT.md`, `prds/chapter-network/deployment-guide/` and `prds/chapter-network/DECISIONS.md` (the 09-18-26 ruling on requests through ClickUp, and proposal 8 on the fleet console).
- `UI-STANDARDS.md` before any page work.

## Open questions for stop 6a

1. **How the production central system's first administrator is named**, with no CRM sign-in of its own (OPEN-ITEMS #116). For example: a one-time code shown in the deployment's log, a setting in the deployment's configuration naming a chapter and internal user id, or the first person to arrive from an enrolled chapter.
2. **The way back in** if the only administrator's chapter account is deleted.
3. **What the central system's own administrator history looks like**, now that `log_action` cannot write through a CRM: a table and a History view, or the existing report event table widened.
4. **The environment label** the central deployment shows (`/healthz` and the footer), since it runs in dry run and would otherwise say *Dev*.

## What phase 6 builds

1. **The central role with no CRM.** Each of #116's six items: the label; no portal sign-in or CRM call on the central deployment's pages; the public intake forms and the newsletter form off; the administrator history of its own; the worker's CRM jobs quiet; the grid's filter memory kept in the central database. Each behind the central role, so a chapter deployment is unchanged. Tests for each.
2. **The production central deployment** (after stop 6b's yes): a new App Platform application in the Association's DigitalOcean account, tracking `release`, with its own managed PostgreSQL database, `CENTRAL_SERVICES` on, and the migrations run. Its spec kept as a gitignored overlay like the others.
3. **Enrollment** of Cleveland's production, Boston and Lakeside: a code issued for each at the production central system, entered at each chapter's System Settings, `CENTRAL_REPORTING` switched on there. The Association's test application keeps enrolling against the Association's test central system.
4. **The guides:** a member's guide (Help's report buttons, My reports, following, Reminders) and an administrator's guide (enrollment, people and roles, triage, the review), written to UI-27; both drafts for Doug's review before publishing to the docs site.
5. **The records CS12 names:** the 09-18-26 ruling in `prds/chapter-network/DECISIONS.md`, deployment guide step 18, and proposal 8's move to central services.
6. `central/CLAUDE.md`, `reporting/CLAUDE.md`, `DEPLOYMENT.md`, `CHANGELOG.md`, a version bump, and `OPEN-ITEMS.md` #116 closed.

## Stop 6

Hand Doug a step-by-step page (the `instruction-discipline` skill): as a real non-admin member of Cleveland's production, file a problem from Help; as Doug Bower, see it arrive at the production central system, triage it, ask a question; as the member, answer it from My reports. Check every expected result against what the page actually shows. Wait for Doug's result; he closes the arc.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-13-26 11:56 | Doug | Approved as written. |
| 0.1 | 12-13-26 11:50 | Claude (Claude Code) | Drafted from plan revision 1.5 after stop 5 passed. |
