# CRM handoff — partner and funder managers reach their own records

Last Updated: 12-09-26 00:51 · Revision 1.1 — see change log at the end.

Phase 1 of `prds/partner-manager-access-plan.md`: the CRM change that lets a person named Partner Manager or additional manager of a partner edit that partner, its company, its contacts and its sessions, and nothing else. The same for a funder and its managers. Rulings PM1 to PM4 (Doug, 12-08-26). Multiple Assigned Users on partners and funders: Doug's option A, 12-09-26.

This change alone gives nobody any access. The teams start empty, and no record carries a manager's login yet. Phase 2 adds members and stamps records, behind the switch `MANAGER_OWN_ACCESS`.

## 0. Current state — read this first

| CRM | State | Evidence |
|---|---|---|
| The Business Mentors Association | **Done 12-09-26 00:51** (Doug's go, 12-09-26): Multiple Assigned Users on for partners and funders (0 single assignees to copy), both roles and both teams, no members. | `scripts/create_manager_own_access.py --apply`: "Applied and read back"; a second run: nothing to do; the org-wide key still reads partners (8) and funders (6), HTTP 200. |
| Production | Not read. Waits for phase 5. Read its partners' and funders' single assigned user before applying: the quick-add has stamped the creator there since v0.195.0. | — |
| Boston | Read 12-09-26: the same starting point as the Association, no partners or funders. Waits for phase 5. | Plan § 3. |
| Lakeside | Read 12-09-26: the same starting point, one partner, no funders. Waits for phase 5. | Plan § 3. |

## 1. What the change makes

### 1.1 Multiple Assigned Users on Partner Profile and Sponsor Profile

In Entity Manager, on `CPartnerProfile` and on `CSponsorProfile`: Edit, tick **Multiple Assigned Users**, Save.

**What it is for.** A partner has one Partner Manager and any number of additional managers. A role at *own* reaches only records that carry the person in Assigned Users. With the single Assigned User, only one of them could be given the partner.

**What it changes.** Once the setting is on, the CRM no longer reads the single Assigned User field on those two record types: a value stored there stops showing, and a write to it is ignored. The script therefore reads every partner and funder whose single Assigned User is filled before it switches, and puts the same person into Assigned Users after. On the Association, Boston and Lakeside no record has it filled (12-09-26). The application already writes both fields on every record it creates (`sessions/service._owner_stamps`), and the directories read both (`directory/service._OWNER_FIELDS`).

Sessions, companies and contacts already carry Multiple Assigned Users on every CRM read.

### 1.2 Two roles

Administration → Roles → Create Role. Two roles, identical except for the record type in the first row.

| Setting | Partner Manager Own Role | Sponsor Manager Own Role |
|---|---|---|
| Assignment Permission | all | all |
| User Permission | no | no |
| Export Permission | no | no |
| Mass Update Permission | no | no |
| Portal Permission | no | no |
| Partner Profile (`CPartnerProfile`) | create no, read own, edit own, delete no, stream own | not set |
| Sponsor Profile (`CSponsorProfile`) | not set | create no, read own, edit own, delete no, stream own |
| Account (shown as Company) | create yes, read own, edit own, delete no, stream own | the same |
| Contact | create yes, read own, edit own, delete no, stream own | the same |
| Session (`CSession`) | create yes, read own, edit own, delete no, stream own | the same |

Every other scope is left not set, and no field rules are set.

**What each grant is for.**

- **The partner or funder at *own*, no create.** A manager reads and edits the Details of a partner they manage and follows its stream (PM1). Adding a new partner stays with staff (PM3), so there is no create.
- **Company and Contact: create yes, the rest at *own*.** A manager edits the partner's company and contacts, and adds a contact or company from the partner's screens, as staff do today. The application stamps the manager on each; a new record carries its creator.
- **Session: create yes, the rest at *own*.** A manager records meetings on their partner (the request that started this: Paul Klemme refused recording a session on OBCDC, 12-08-26). The application stamps every manager of the partner on each session.
- **Delete no everywhere.** Nothing in Partner or Funder Management deletes these records.
- **Assignment Permission all.** The application puts every manager of a partner on its sessions, contacts and company. A manager's own save therefore carries other people's logins. At *team* or *not set*, EspoCRM refuses such a save ("Assignment failure: assigned user or team not allowed"), because the other managers share no team with the record.

Anything more the application needs is added in phase 2, with its reason, in this handoff's next revision.

### 1.3 Two teams

Administration → Teams → Create Team.

- **Partner Manager Team**, Roles: Partner Manager Own Role. No members.
- **Sponsor Manager Team**, Roles: Sponsor Manager Own Role. No members.

The application adds and removes members with its provisioning administrator sign-in (phase 2). Staff never edit these teams by hand.

**Trap.** The application finds each team by its exact name (settings `PARTNER_MANAGER_TEAM_NAME`, `SPONSOR_MANAGER_TEAM_NAME`, phase 2). Copy the names.

## 2. What the change does not touch (PM4)

- The **Partner Management Team** and the **Sponsor Management Team**, their members and their roles (Partner Manager Role, Sponsor Manager Role). Nobody is moved off them.
- The **Mentor Role**. It reads every partner, company and contact at *all* and keeps doing so: engagements show their referring partner by it. Limiting what a manager *reads* is the application's job (plan § 2, phase 3). The Mentor Role already edits partners at *own* on all three CRMs read (the 08-31-26 standard says *no*; origin not yet found); with Multiple Assigned Users on, that grant reaches the same records as the new role.
- Every other team, role and record type.

## 3. Automated path (preferred)

`scripts/create_manager_own_access.py` does sections 1.1 to 1.3 in that order and reads every piece back. Dry run by default. A team or role of the same name that differs from this handoff is never changed: the script reports the difference and applies nothing. A second run reports everything already in place.

On the Association's CRM, from your desktop computer, in `~/Dropbox/Projects/cbm-client-intake`:

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/create_manager_own_access.py
    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/create_manager_own_access.py --apply

Production: the same script in the web container (phase 5).

## 4. Hand path

Sections 1.1 to 1.3, as written, as an Administrator-type login. Then the check below.

## 5. Check

1. `GET /Metadata` → `scopes.CPartnerProfile.assignedUsers` and `scopes.CSponsorProfile.assignedUsers` are `true`, and `entityDefs.<Entity>.fields.assignedUsers` exists on both.
2. Each role reads back as the table in 1.2 (the script prints it).
3. Each team holds exactly its role and no members.
4. The script run a second time: nothing to do.
5. Once phase 2 is on: a training mentor outside both staff teams, named manager of one partner, edits that partner and records a session on it; the same mentor is refused another partner (stop 2's runbook).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-09-26 00:51 | Claude (Claude Code) | Applied on the Association (Doug's go, 12-09-26). |
| 1.0 | 12-09-26 00:36 | Claude (Claude Code) | First issue, phase 1. Multiple Assigned Users included (Doug's option A, 12-09-26). Dry run on the Association. |
