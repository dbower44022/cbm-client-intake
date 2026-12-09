# Kickoff prompt — partner manager access, phase 2: the access engine

Last Updated: 12-09-26 01:41 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-09-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 2 of `prds/partner-manager-access-plan.md` (revision 1.3; plan 1.0 approved by Doug 12-09-26; stop 1 passed 12-09-26). Phase 2 has no stopping point of its own: the next is **stop 2**, after phase 3. Work proceeds without asking, except for a decision that passes the two-part test. At the end, the session reports to Doug and drafts phase 3's prompt.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Commit only this session's files. Run the whole suite after the final rebase. Do not push; Doug pushes.

**Phase 2 changes no CRM structure and switches nothing on.** Everything is behind `MANAGER_OWN_ACCESS`, off by default. Record writes happen only in unit tests and, if Doug asks, on the Association with the switch on there.

## Read first

- `prds/partner-manager-access-plan.md` in full, above all § 2: membership is automatic; who is stamped and where; removal keeps a company or contact the person still reaches another way; a new partner session carries every manager; a failure never fails the save; one function grants and revokes; every grant and revoke in the action log with old and new values.
- `partner-manager-own-access-crm-handoff.md` 1.1: what the Association's CRM now holds (Multiple Assigned Users on partners and funders since 12-09-26; the two Own roles; the two empty manager teams).
- `OPEN-ITEMS.md` #111.
- `sessions/CLAUDE.md` and the root `CLAUDE.md` § *Assignment stamps and CRM access* and § *Session Management* (Partner and Funder Management never differ; managers are `CMentorProfile` records matched in Python; custom linkMultiple fields are relationships; links check both sides).
- The places that change who manages a partner, each of which must call the new function: `sessions/service.add_comentor`, `remove_comentor`, `promote_comanager` (and their routes in `sessions/router.py`, which already call `docs.grants.sync_record_grants_safe`); the Details save, `PUT /details/{entity}/{record_id}` in `sessions/router.py` (`details_svc.save_details`), when the manager link changes; the quick-add (`create_record`, `sessions/service._owner_stamps`). **The Details save does not sync Drive grants today**: check whether that is a gap to close in the same call, and say so in the report.
- The patterns to follow: `docs/grants.py` (`entitled_emails`, `sync_record_grants_safe`: who is entitled, computed from the record's current managers, best-effort); `assignments/stamps.py` (`TEAM_DOMAINS`, `run_team_reconciliation`, `ensure_team_on_record`: merge-only stamps; the nightly pass the new one sits beside); the co-mentor removal in Client Management (PM2 names it as the same rule); `core/admin_client.py` (the provisioning administrator sign-in that edits team membership).
- `core/settings_registry.py` and the memory on the System Settings fixture (every new setting needs its row in `tests/fixtures/setup_payload_before_integrations.json`, by text edit).

## What phase 2 builds

1. **The settings**: `MANAGER_OWN_ACCESS` (off), `PARTNER_MANAGER_TEAM_NAME` (`Partner Manager Team`), `SPONSOR_MANAGER_TEAM_NAME` (`Sponsor Manager Team`), read per request, each with its System Settings row and fixture row.
2. **The one function** (a new module, for example `sessions/manager_access.py`), keyed by `DomainConfig` for both domains: given a partner or funder, read its current managers (the manager link and `additionalManagers`), resolve each to a login, and bring into line:
   - `assignedUsers` on the record, its company, its contacts and its sessions: merge in every current manager; take off a login that no longer manages it, except on a company or contact the person still reaches through another partner or funder they manage, or an engagement they mentor;
   - membership of the domain's manager team: add a manager; remove a person who manages no partner (or funder) any longer. Staff-team members are stamped like anyone else but never need the manager team; leave a staff member's manager-team membership to the same rule.
   - Returns what it did, for the response and the action log. Never raises into the user's save. With the switch off it does nothing.
3. **The calls** from every place in the reading list, with the previous managers passed in where the caller knows them, so a removal is seen at once (PM2).
4. **A new partner or funder session carries every manager** of its parent at create.
5. **The nightly pass** in `assignments/stamps.py`, beside `run_team_reconciliation`: every partner and funder through the same function, so a manager changed in the CRM directly is caught. Its summary line names what it changed.
6. **History**: every grant and revoke through `core/action_log.py`, `details["fields"]` as `{"from", "to"}`.
7. **Tests** for every path: grant, revoke, promote (the former manager stays as additional), the shared company or contact kept (PM2), the engagement-mentor exception, team join and leave, the switch off, a CRM refusal reported and not raised, the nightly pass, both domains.
8. **The plan's change log** and `OPEN-ITEMS.md` #111 updated.

Not in phase 2: what the grid lists and which records the endpoints refuse (phase 3), the documents (phase 4), any CRM other than the Association.

## At the end

Commit, then give Doug in the chat: the review list (what changed, where, what to look at), anything found that the plan did not foresee, and phase 3's prompt as a draft for his approval. Phase 3 ends at stop 2, Doug's live check on the Association.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 01:41 | Doug | Approved as written. |
| 0.1 | 12-09-26 00:55 | Claude (Claude Code) | Drafted after stop 1 passed (Doug's option 1, 12-09-26). |
