# Kickoff prompt — central services, phase 1: the central foundation and the chapter record

Last Updated: 12-08-26 17:43 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-08-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 1 of `prds/central-services-plan.md` (revision 1.0, approved by Doug 12-08-26). Its one stopping point is **stop 1**, at the end; until then, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/central-services-plan.md` in full. Binding for this phase: CS2 (this repository, a central role), CS3 (its own PostgreSQL database, no CRM), CS4 (the central deployment tracks `release`; the API must accept chapters both behind and ahead of it), CS5 (a chapter record; enrollment code traded for a token; only hashes stored) and CS6 (the chapter record's first contents).
- `servers/CLAUDE.md`, `servers/service.py` and `servers/store.py`: the enrollment pattern to follow — `new_code`, `digest`, `take_report`, the code's lifetime (`CODE_MINUTES`), and `public_server`, which never carries a hash. Reuse what can be shared; do not copy it twice.
- `setup/CLAUDE.md` and `core/settings_registry.py` (how a switch and a secret setting are declared), and the memory on the setup fixture: each new setting needs its row in `tests/fixtures/setup_payload_before_integrations.json`.
- `core/store.py` (`shared_engine`: a new store borrows the process's one pool, never `make_async_engine`), the latest Alembic revision (`alembic/versions/0060_training_attempt.py`) and the memory on revision ids of at most 32 characters.
- `portal/router.py` (`ROUTE_TEAM_SETTINGS`, the tiles) and the root `CLAUDE.md` conventions: `busy.js` then `textsize.js` first on every page, the shared grid, Other actions ▾, every action in a pop-up, buttons never disabled or hidden, `record_action` with `{"from", "to"}`, the `{{org}}` and `{{abbr}}` tokens, no bare `vh`/`vw`.

## What phase 1 builds

1. **Two switches, both off, read per request.** `CENTRAL_SERVICES` turns on the central role (the `central/` package). `CENTRAL_REPORTING` turns on the chapter side (the `reporting/` package). Two more chapter-side settings: the central system's web address, and the enrollment code (a secret, editable never readable). All on the System Settings page with their fixture rows.
2. **The central tables** (one migration): the chapter record with CS6's first contents (name, abbreviation, short name, status — enrolling, active, suspended, left — application and CRM web addresses, support contacts, enrollment and token state, the version and release tag last reported, last heard from); enrollment codes and tokens stored only as SHA-256 hashes.
3. **The central API for chapters**: the enrollment trade (code → token, once; an expired or used code refused in words) and a handshake every request carries, recording the chapter's version, release tag and the time. A revoked token is refused with 401 and the chapter's status shown.
4. **The written versioning rule** (CS2, CS4): how the API is versioned, how the central system treats a chapter behind it and a chapter ahead of it, and how a field is added or retired. Written in `central/CLAUDE.md`, with a test that holds the central system to it.
5. **The administrator's screens on the central system**: the chapter grid (shared grid) and a chapter's page; *Add a chapter*, *Issue an enrollment code* (shown once), *Revoke*, *Suspend* and *Edit*, each in a pop-up, each recorded in the action log. In phase 1 these screens are reached with the deployment's own sign-in and are open to CRM administrators only, as Server Administration's changes are; phase 2 brings the hand-off from a chapter's application (CS7).
6. **The chapter side**: when `CENTRAL_REPORTING` is on and a code is entered, the chapter's application (the worker) trades it for a token, stores the token encrypted, clears the code, and makes the handshake; System Settings shows whether the chapter is enrolled and when it was last heard by the central system, in words.
7. **Find out, do not build**: what this application needs to boot and run in the central role with no CRM at all (CS3), as the production central deployment will. Report it at stop 1 as a list; phase 6 depends on it.
8. Tests for each of the above, the full suite passing, a `CHANGELOG.md` entry and a version bump. `central/CLAUDE.md` and `reporting/CLAUDE.md` started; the root `CLAUDE.md` gains one pointer line for each.

Not in phase 1: the hand-off and the people list (phase 2), reports of any kind (phase 3).

**Decided in this phase, and announced at stop 1** (the plan's details 2): the enrollment code's lifetime (Server Administration uses 30 minutes; a chapter administrator may need longer) and whether one token serves every future central service.

## Stop 1

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's test application after he pushes. The Association's test application plays both parts: it is the central system and the chapter that enrolls in it.

1. Signed in as a CRM administrator, switch on `CENTRAL_SERVICES` and `CENTRAL_REPORTING` at System Settings, and set the central system's web address to the Association's own application address.
2. Open the central screens, add a chapter record for the Association's test application, and issue an enrollment code.
3. Enter the code in System Settings; see the chapter's status move to active, and its version, release tag and last-heard time appear on the chapter's page.
4. Revoke the token; see the chapter side report the refusal in words; issue a new code and enroll again.
5. Signed in as a real non-admin in a private window, see that the central screens refuse in words.

Wait for Doug's result before closing the phase. Report the boot-without-a-CRM list and the two announced decisions in the same reply.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-08-26 17:43 | Doug | Approved as written. |
| 0.1 | 12-08-26 17:41 | Claude (Claude Code) | Drafted from plan revision 1.0, approved by Doug 12-08-26. |
