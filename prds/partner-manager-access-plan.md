# Partner manager access — a manager reaches their own partners

Last Updated: 12-13-26 18:31 · Revision 1.5

A mentor named as a partner's Partner Manager, or as one of its additional managers, gets full access to that partner and to no other. Funders work the same way. Requested by Doug 12-08-26, after Paul Klemme was refused when recording a session on Old Brooklyn Community Development Corporation (OBCDC), the partner he is named to manage. Operating mode: DETAIL. **Approved by Doug 12-09-26**, with the stopping points in § 5. Phase 1's prompt: `prompts/partner-manager-access-phase-1-prompt-v0.1.md`.

## 1. Rulings (Doug, 12-08-26)

- **PM1 — A manager has full access to their own partners and none to any other.** The named Partner Manager and every additional manager can see and edit everything on that partner: Details, sessions, contacts, email, documents. They have no access to a partner they do not manage. The same applies to funders and their managers (the standing rule that Partner and Funder Management never differ).
- **PM2 — Access ends completely and at once (option A).** When a person stops managing a partner, their login comes off the partner, its sessions (their own included), its contacts and its company. A contact or company they still reach through another partner they manage stays open to them. This is the same rule as removing a co-mentor in Client Management.
- **PM3 — What a manager may do, and what stays with staff (the recommendation).** On a partner they manage, a manager may add an additional manager, remove one, and make someone else the Partner Manager (the former one stays on as an additional manager, ruling 10-12-26). Adding a brand-new partner with *+ Add partner* stays with staff. The cost, accepted: a manager can give access to anyone without staff seeing it; the History tab records each change.
- **PM4 — The staff teams stay as they are at switch-on (option A).** Nobody is moved off the Partner Management Team or the Sponsor Management Team. Paul keeps access to every partner until Sharon takes him off the Partner Management Team by hand, after which he reaches OBCDC through the new manager team.

## 2. Routine choices, announced

- **Membership of the new team is automatic.** Naming someone Partner Manager or additional manager adds their login to the new team. The application does this with its provisioning administrator sign-in, so staff never edit teams by hand. When a person manages no partner any longer, the application takes them out of the team, so Partner Management drops off their home page rather than opening an empty grid.
- **Names.** New teams: *Partner Manager Team* and *Sponsor Manager Team* (the CRM keeps "sponsor"; the screens say "Funder"). New roles: *Partner Manager Own Role* and *Sponsor Manager Own Role*. The existing *Partner Manager Role* already belongs to the staff team, which is why the new roles carry "Own". The staff teams and their roles are unchanged.
- **Existing managers are stamped, at switch-on and nightly.** PM4 leaves the staff teams alone; it does not leave existing managers stranded. Every current Partner Manager and additional manager is stamped on their partners, and anyone not on a staff team is put in the new manager team. This runs in the nightly reconciliation (`assignments/stamps.py`, beside the domain-team pass), which also catches a manager changed in the CRM directly.
- **One function grants and revokes.** Every place that changes who manages a partner calls one function, which brings the stamps and the team membership into line with the record's current managers: the Details picker, *Make primary* (`promote_comanager`), adding and removing an additional manager (`add_comentor`, `remove_comentor`), and the quick-add. A failure is reported in the response and repaired by the nightly pass; it never fails the user's save.
- **What is stamped.** The manager's login goes into `assignedUsers` on the partner, its company, its contacts and its sessions. Removal takes it off each, except a company or contact the person still reaches through another partner or funder they manage, or through an engagement they mentor. A new partner session is stamped with every manager of the partner, as a client session is with every mentor of the engagement.
- **Reading is limited by the application, editing by the CRM.** The Mentor Role reads every partner, company and contact at *all* (roles standard of 08-31-26), and roles add up, so a role at *own* cannot stop a mentor reading another partner in the CRM. Doug's rule of 12-08-26 is that users never sign in to the CRM. The application therefore limits a manager-team member who is not on a staff team to their own partners: the grid lists only the partners they manage (the `managedPartners` and `comanagedPartners` links), and every record endpoint refuses any other partner with the same 404 an unknown id gets. Editing is limited in the CRM by the new role at *own*. Lowering the Mentor Role's partner read is not proposed: engagements show their referring partner by it.
- **Staff keep today's view.** A member of a staff team sees every partner, as now, whether or not they are also in a manager team.
- **A switch, off by default:** `MANAGER_OWN_ACCESS`, read per request, with the two team names as settings (`PARTNER_MANAGER_TEAM_NAME`, `SPONSOR_MANAGER_TEAM_NAME`). Each new setting gets its row in the System Settings fixture. With the switch off, nothing changes. Turning it off again is the rollback; stamps already written stay, and are harmless.
- **Funders in the same build.** Every step below is built once, keyed by `DomainConfig`, for both domains.
- **History.** Every grant and revoke is recorded through `core/action_log.py`, with old and new values, so the History tab shows who gave or ended whose access.

## 3. What is verified

- The Partner Management application admits only members of `SESSION_PARTNER_ALLOWED_TEAMS` (default Partner Management Team), and its grid lists every partner the user's CRM role can read (`list_all`, ruling 07-18-26). Read in `sessions/config.py` and `sessions/router.py`, 12-08-26.
- Naming a Partner Manager writes only `partnerManagerId`; no team or `assignedUsers` stamp follows (`promote_comanager`, `sessions/service.py`). Read 12-08-26.
- In the roles standard of 08-31-26, the Partner Manager Role (staff) reads partners at *all* and edits them at *all*; the Mentor Role reads partners, companies and contacts at *all* and creates sessions, editing them at *own*.
- **The CRM reads of phase 1** (12-09-26, read-only, as each CRM's administrator, on the Business Mentors Association's CRM, Boston's and Lakeside's; production not yet read):
  - **Multiple Assigned Users is OFF on `CPartnerProfile` and `CSponsorProfile` on all three CRMs** (no `assignedUsers` field; the single `assignedUser` only). It is on for `CSession`, `Account` and `Contact` on all three. No partner or funder on the three CRMs has the single `assignedUser` filled: the Association 0 of 8 partners and 0 of 6 funders, Boston 0 of 0 and 0 of 0, Lakeside 0 of 1 and 0 of 0.
  - **The Partner Manager Role and the Sponsor Manager Role match the 08-31-26 standard** on the five record types on all three CRMs, Assignment Permission included (*all* and *not-set*).
  - **The Mentor Role differs from the standard in one cell on all three CRMs**: partner edit is *own*, where the standard says *no*. Partner read stays *all*. Assignment Permission is *team*, as in the standard. **Origin traced 12-13-26 17:49:** the chapters' roles were replayed from crm-test's capture of 08-31-26 (`scripts/rehearsal/apply_api_half.py`), which had partner edit at *own*; production, ruled the standard that day, had *no*, and crm-test was aligned later (its 09-07 capture says *no*). The ruling never reached the chapters, and the same build carried other crm-test cells with it: `OPEN-ITEMS.md` #120.
  - **None of the four new names exists** on any of the three CRMs (the two teams, the two roles).
  - **Staff team members.** The Association: Partner Management Team 1 (the training sign-in Partner Manager), Sponsor Management Team 1 (Sally Sponsor). Boston: both teams empty. Lakeside: 1 each (Riley PartnerMgr, Avery FunderMgr). Each staff team carries its staff role.
  - **Managers outside both staff teams: none on any of the three.** The Association: 8 partners, every one managed, none by a person outside the teams, because 9 of their manager profiles have no login; 6 funders, 4 with no manager, the other 2 the same. Boston has no partners or funders. Lakeside: 1 partner, no manager.
- Drive grants already follow the Partner Manager and additional managers (`docs/grants.py`), so documents need no change.

## 4. What is not yet verified (checked at the start of the phase that needs it)

- Whether `CPartnerProfile` and `CSponsorProfile` carry Multiple Assigned Users on production. **On the Association, Boston and Lakeside they do not** (§ 3, 12-09-26), so the plan returned to Doug before the handoff was written.
- Production's roles against the 08-31-26 standard, for partners, funders, sessions, companies and contacts (the other three are in § 3).
- Who is on the two staff teams in production, and how many partners and funders have a manager outside them (the other three are in § 3). Read-only, before switch-on.
- What Paul actually saw on 12-08-26. The log of that hour was lost to a deploy; it does not change the plan.

## 5. Phases and stopping points

1. **CRM change.** A handoff, `partner-manager-own-access-crm-handoff.md`, with a script in `scripts/` that is idempotent and runs as a dry run by default: the two teams, the two roles (partner or funder, company, contact and session at *own* for read, edit and stream; create for session, contact and company; delete at *no*), and Multiple Assigned Users where § 4 finds it missing. **Stop 1:** Doug reads the handoff and says go, in words, before it is applied on the Association's CRM.

   **Phase 1 built 12-09-26** (Multiple Assigned Users included, Doug's option A, 12-09-26): the handoff `partner-manager-own-access-crm-handoff.md`, the script `scripts/create_manager_own_access.py` and its tests `tests/test_create_manager_own_access.py`. The dry run on the Association's CRM, 12-09-26 00:35:

   ```
   CRM:  https://crm.businessmentorsassociation.org as crm.config
   Mode: DRY RUN - nothing will change

   WOULD:
     - CPartnerProfile: turn on Multiple Assigned Users; copy the single assigned user of 0 records into assigned users
     - CSponsorProfile: turn on Multiple Assigned Users; copy the single assigned user of 0 records into assigned users
     - create role 'Partner Manager Own Role': Assignment Permission all, export no, mass update no, portal no, user no; CPartnerProfile {'create': 'no', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}; Account {'create': 'yes', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}; Contact {'create': 'yes', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}; CSession {'create': 'yes', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}
     - create team 'Partner Manager Team' holding 'Partner Manager Own Role', no members
     - create role 'Sponsor Manager Own Role': Assignment Permission all, export no, mass update no, portal no, user no; CSponsorProfile {'create': 'no', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}; Account {'create': 'yes', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}; Contact {'create': 'yes', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}; CSession {'create': 'yes', 'read': 'own', 'edit': 'own', 'delete': 'no', 'stream': 'own'}
     - create team 'Sponsor Manager Team' holding 'Sponsor Manager Own Role', no members

   Dry run only. Re-run with --apply to make these changes.
   ```

   **Stop 1 passed 12-09-26; applied on the Association's CRM 12-09-26 00:51** (Doug's go, in words): `--apply` made all six changes and read each back ("Applied and read back"); a second run found nothing to do; the org-wide key still reads partners (8) and funders (6), HTTP 200. Production, Boston and Lakeside wait for phase 5.

2. **The access engine.** The one grant-and-revoke function, its calls from every manager change, the nightly pass, the settings and the switch. Unit tests for every path, including the shared company or contact of PM2.

   **Phase 2 built 12-13-26 (v0.468.0)**, switch off: `sessions/manager_access.py` (`sync_record`, `stamp_new_session`, `run_reconciliation`), called from adding and removing an additional manager, *Make primary*, the Details tab's manager picker and the quick-add; a new session carries every manager; phase D of the nightly stamp reconciliation; tests `tests/test_manager_access.py`. Three choices made in the build, announced:
   - **The nightly pass never removes a stamp.** It grants, joins, and takes out of the manager team anyone who manages nothing. It cannot tell a manager's stamp from a creator's or an Ambassador report's (those stamp partner sessions with the member), so only the action that ended the management takes a stamp off. A manager removed in the CRM directly keeps their stamps; phase 3's limits make them unreachable through the application, and users do not sign in to the CRM.
   - **Staff follow the same rule:** a staff member named manager is stamped and put in the manager team, and leaves it when managing none.
   - **The Details tab's manager change now syncs the Drive grants** in the same call. It did not before; the nightly Drive reconciliation caught it.
3. **The application's limits.** The grid and every record endpoint limited to own partners for a manager-team member, the switch off. *+ Add partner* refused for a non-staff member with a message saying staff add partners. **Stop 2:** Doug's live check on the Association, signed in as a training mentor who is not on a staff team, by a runbook page: full access to one partner, none to another, an additional manager added and removed, access ended at once on removal; then the same for a funder.
4. **Documents.** The Partner and Funder Management guide, the staff guide to naming managers, and `sessions/CLAUDE.md`. **Stop 3:** Doug's reading.
5. **Rollout.** Production's CRM change and switch, with Doug's go in words for each; the first nightly pass read back; Sharon told she may take Paul off the Partner Management Team (PM4). Boston and Lakeside by the next release. **Stop 4:** Doug confirms with Paul.

## 6. Later, by ruling

- Nothing yet.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.5 | 12-13-26 18:31 | Claude (Claude Code) | Phase 2 built (v0.468.0), switch off; three build choices recorded in § 5. Stop 2 follows phase 3. |
| 1.4 | 12-13-26 17:49 | Claude (Claude Code) | The Mentor Role's partner edit at *own* traced to the chapters' build from crm-test's 08-31 capture; the wider role drift is #120. |
| 1.3 | 12-09-26 00:51 | Claude (Claude Code) | Stop 1 passed: applied and read back on the Association's CRM (Doug's go). Phase 2 next. |
| 1.2 | 12-09-26 00:36 | Claude (Claude Code) | Doug's option A (12-09-26): Multiple Assigned Users on partners and funders, the single assignee copied first. Phase 1 built: handoff, script, tests; the dry run on the Association in § 5. Stop 1 waits. |
| 1.1 | 12-09-26 00:33 | Claude (Claude Code) | Phase 1's CRM reads on the Association, Boston and Lakeside, in § 3 and § 4: Multiple Assigned Users is off on partners and funders on all three, so the plan returns to Doug before the handoff (the phase 1 prompt's stop rule). Production not yet read. |
| 1.0 | 12-09-26 00:25 | Claude (Claude Code) | Approved by Doug as written; phase 1 prompt drafted. |
| 0.1 | 12-09-26 00:20 | Claude (Claude Code) | First draft: rulings PM1 to PM4 (Doug, 12-08-26), the routine choices, the phases and four stopping points. |
