# Kickoff prompt — partner manager access, phase 1: the CRM change

Last Updated: 12-09-26 00:27 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-09-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 1 of `prds/partner-manager-access-plan.md` (revision 1.0, approved by Doug 12-09-26). Its one stopping point is **stop 1**, at the end; between the start and stop 1, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Commit only this session's files. Do not push; Doug pushes.

**Phase 1 changes no CRM.** Every CRM read is read-only. Applying the change on the Association's CRM waits for Doug's go, in words, at stop 1.

## Read first

- `prds/partner-manager-access-plan.md` in full: rulings PM1 to PM4, the routine choices in § 2 (above all the team and role names, and "reading is limited by the application, editing by the CRM"), and § 4, what is not yet verified.
- `OPEN-ITEMS.md` #111.
- The worked examples for this kind of change: `system-management-team-crm-handoff.md` with `scripts/create_system_management_team.py` (a new team, dry run by default, idempotent, read back), and the role scripts `scripts/migrate_partner_association_roles.py` and `scripts/migrate_ambassador_roles.py` (a role's scope data written and read back). `scripts/espo_admin.py` and `scripts/run_with_admin.py` for the administrator sign-in (`.env` parsed, never sourced).
- The roles standard, `prds/chapter-network/roles-standard/prod-capture-2026-08-31.json`, and the memory on comparing against it (normalise first; never against an older snapshot).
- The root `CLAUDE.md` EspoCRM gotchas: a Read-only field drops every API write; Multiple Assigned Users disables the single `assignedUser`; a role that creates records the application leaves unassigned needs Assignment Permission `all` or a stamp on the create; a 403 names the denied entity and operation.
- `assignments/stamps.py` (`TEAM_DOMAINS`, `run_team_reconciliation`): the nightly pass phase 2 extends. Read it now so the CRM change matches what phase 2 will stamp.

## Before writing the handoff: read the CRMs (plan § 4)

Read-only, as the administrator, on the Business Mentors Association's CRM first, then production, Boston and Lakeside if their sign-ins are at hand (`~/.config/cbm-bma/bma.env`, `~/.config/cbm-boston/boston.env`, `~/.config/cbm-lakeside/lakeside.env`; production through the console method in the memory on DigitalOcean console scripting, or ask Doug if it is refused):

1. Whether `CPartnerProfile`, `CSponsorProfile`, `CSession`, `Account` and `Contact` carry Multiple Assigned Users (`entityDefs.<Entity>.fields.assignedUsers`, and the scope's `collaborators` setting).
2. The Partner Manager Role, the Sponsor Manager Role and the Mentor Role as they stand, against the 08-31-26 standard, for those five record types.
3. Whether a team or role with any of the four new names already exists.
4. The members of the Partner Management Team and the Sponsor Management Team, and how many partners and funders have a manager outside both teams. Counts and names only, written into the plan's § 4; nothing changed.

Write what you find into the plan's § 3 and § 4, with the date and the CRM. If item 1 finds Multiple Assigned Users missing on any record type on any CRM, stop and bring it to Doug before writing the handoff: turning it on changes how existing records read (the single `assignedUser` goes dark), and the plan returns to him for that.

## What phase 1 builds

1. **The handoff**, `partner-manager-own-access-crm-handoff.md` at the repository root, in Entity Manager vocabulary: the Partner Manager Team and the Sponsor Manager Team; the Partner Manager Own Role and the Sponsor Manager Own Role, each attached to its team. Each role grants, for its own record type (partner or funder) and for `Account`, `Contact` and `CSession`: read, edit and stream at *own*, create where the application creates (session, contact, company), delete at *no*. Assignment Permission as the gotcha above requires. Nothing else on either role; anything more the application needs is added in phase 2 with its reason. The handoff says what each grant is for, and what the change does not touch: the staff teams, their roles and the Mentor Role (PM4).
2. **The script**, `scripts/create_manager_own_access.py`, idempotent, dry run by default, `--apply` to make the change: it creates the two teams and the two roles, attaches each role to its team, then reads every one back and prints the read-back. It refuses to change a team or role of the same name that differs from the handoff; it reports the difference instead.
3. **The dry run** on the Association's CRM, its output saved under the plan's § 5, phase 1.
4. **Tests** for the script's plan of changes (the shape it would write, the idempotent second run, the refusal on a differing role), the full suite passing.
5. **The plan's change log** updated with what phase 1 found and built.

Not in phase 1: the grant-and-revoke function, the switch, the nightly pass, the application's limits (phases 2 and 3).

## Stop 1

Commit, then give Doug in the chat: what the CRM reads found (a short list), the dry run's output, and the one question "Apply the change on the Business Mentors Association's CRM?". Apply nothing until he says go in words. After his go, apply with `--apply`, read it back, and record the result in the plan and in `OPEN-ITEMS.md` #111. Production, Boston and Lakeside wait for phase 5.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 00:27 | Doug | Approved as written. |
| 0.1 | 12-09-26 00:25 | Claude (Claude Code) | Drafted from plan revision 1.0, approved by Doug 12-09-26. |
