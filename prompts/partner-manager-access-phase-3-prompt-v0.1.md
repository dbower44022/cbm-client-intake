# Kickoff prompt — partner manager access, phase 3: the application's limits

Last Updated: 12-13-26 18:02 · Revision 0.1 — see change log at the end.

**Draft for Doug's approval.** Once approved: start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 3 of `prds/partner-manager-access-plan.md` (revision 1.5; phase 2 built 12-13-26, v0.468.0, switch off). Phase 3 ends at **stop 2**: Doug's live check on the Association, by a runbook page. Between the start and stop 2, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Commit only this session's files. Run the whole suite after the final rebase. Do not push until Doug says so; then stop 2 needs the build on the Association.

**Phase 3 changes no CRM structure.** Everything stays behind `MANAGER_OWN_ACCESS`. At stop 2 the switch goes on at the Association's System Settings only, with Doug's go in words.

## Read first

- `prds/partner-manager-access-plan.md` in full: § 2 *Reading is limited by the application, editing by the CRM* and *Staff keep today's view*; § 5 phase 2's three build choices.
- `sessions/manager_access.py` (phase 2): `sync_record`, `Reach`, and what the response's `managerAccess` carries.
- `sessions/CLAUDE.md` and the root `CLAUDE.md` § *Session Management* and § *Portal + authentication* (each application enforces its own team gate per request; gate by team, not role).
- `sessions/router.py`: `_require_user` and the team gate, `list_records` (`cfg.list_all`), every route taking a record id (`/records/{parent_id}/…`, `/details/{entity}/{record_id}`, `/sessions/{session_id}`, `/peek/…`, the Communications and Documents routes), and the quick-add routes (`create_record`, `/createfields`, `/companies`).
- `sessions/service.list_records` and `resolve_manager_profile` (managers matched in Python), and the links `managedPartners`, `comanagedPartners`, `managedSponsors`, `comanagedSponsors`.
- The portal tile list and its gate (`portal/`), so Partner Management shows on a manager's home page.
- `UI-STANDARDS.md` before any page change (the project hook enforces it).

## What phase 3 builds

1. **The gate admits the manager team.** With the switch on, a member of the domain's manager team (`PARTNER_MANAGER_TEAM_NAME`, `SPONSOR_MANAGER_TEAM_NAME`) passes the Partner or Funder Management gate and sees its tile, without being added to `SESSION_PARTNER_ALLOWED_TEAMS`. Switch off: today's gate exactly.
2. **Who is limited.** A member of the manager team who is on none of the domain's staff teams (`SESSION_PARTNER_ALLOWED_TEAMS` minus the manager team). Administrators and staff keep today's view.
3. **The grid** lists only the records the limited person manages (the two reverse links on their mentor profile), never `list_all`.
4. **Every record endpoint** refuses any other record with the same 404 an unknown id gets: the record's own routes, its sessions, contacts, documents, email, history, events, grants, contributions, and a session or contact reached by its own id (checked through the record it belongs to). One check, in one place, called by every route; a test lists the routes and fails on one that skips it.
5. **+ Add partner / + Add funder** refused for a limited person, with a message saying staff add partners (the button stays live, UI rule: never greyed out).
6. **What a manager may do on their own record** (PM3): add and remove an additional manager, *Make primary*. These already call the phase 2 engine.
7. **Tests** for both domains: the gate, the grid, a refused record by every route, staff and administrators unchanged, the switch off unchanged.
8. **Stop 2's runbook page**, published as an artifact, per the step-by-step standard: sign in as a training mentor who is not on a staff team, named manager of one Association partner; full access to it, none to another; an additional manager added and removed, access ended at once on removal; then the same for a funder. Before writing it, read the Association's training sign-ins and partners so every value is real.
9. **The plan's change log** and `OPEN-ITEMS.md` #111.

Not in phase 3: the guides (phase 4), production, Boston and Lakeside (phase 5).

## At the end

Commit, then give Doug in the chat: the review list, anything the plan did not foresee, and stop 2's runbook link. Stop 2 is Doug's.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-13-26 18:02 | Claude (Claude Code) | Drafted at the end of phase 2. |
