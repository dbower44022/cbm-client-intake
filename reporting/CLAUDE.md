# Central services, the chapter's side — `reporting/`

Plan and rulings: `prds/central-services-plan.md`. The central role is
`central/` (`central/CLAUDE.md`, which also holds the API versioning rule).

- **Behind `CENTRAL_REPORTING`**, read per worker pass and per request. Two
  more settings: `CENTRAL_SERVICES_URL` (the central system's web address)
  and `CENTRAL_ENROLLMENT_CODE` (a secret: editable, never readable).
- **`service.run_once` is the one path**, called by the worker every minute
  and by System Settings' *Check now* (`POST /setup/api/central/check`). It
  sends a waiting code, then checks in right after enrolling and every
  `HANDSHAKE_SECONDS` (300).
- **The token is kept encrypted** with `APP_ENCRYPTION_KEY` in `central_link`
  (one row), never plain, and re-locked by `scripts/rotate_encryption_key.py`.
  No encryption key, no enrollment.
- **A token is only sent to the address it came from.** A changed
  `CENTRAL_SERVICES_URL` sends nothing until a new code is entered.
- **A code is sent once**: `spent_code_hash` is the last code sent, accepted
  or refused. A used code is cleared from System Settings
  (`settings_store.clear`); one set in the deployment's configuration cannot
  be, and the status says to remove it there.
- **Every request carries the handshake** (`service.headers`): this
  application's version, release tag and API version.
- **What System Settings shows** is `service.status`: words, never the token.
  It is the Feature readiness card *Central services — this chapter's
  connection* (`setup/readiness.central_block`, drawn by `renderCentral` in
  `setup/frontend/app.js`).
- Tests: `tests/test_central.py` drives this side against the central app
  through `httpx.ASGITransport`; `tests/central_fakes.MemoryLinkStore`.
