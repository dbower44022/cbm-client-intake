# users/ — User Administration

Last Updated: 12-03-26 11:28 · Revision 1.1

Detail for User Administration (`/users/`): CRM user accounts created,
edited and examined from the application. Plan and rulings:
`prds/user-administration-plan.md` (U1 to U5 are binding).

- **CRM administrators only, with their own sign-in** (U1). Every endpoint
  calls `router._require_admin`, never a team gate, and builds its client
  with `client_for(settings, user)` — never the provisioning service
  account. A non-administrator is refused in words.
- **Behind `USER_ADMIN`**, read per request; off answers 404 as an
  unmounted page would.
- **The CRM is the record of truth.** Nothing about a user account is stored
  here; columns come from `User/layout/list`, the Overview from
  `User/layout/detail`.
- **Never send a secret to the browser.** No password exists to send; an API
  user's `apiKey` and `secretKey` reach the page only as "Set" or "Not set".
  The search never matches `apiKey` (`service.SEARCH_FIELDS`).
- **Effective access is the CRM's own answer**, `GET User/{id}/acl`, put
  into words. Never recompute permissions from roles; roles are read only to
  name the source of each grant.
- **Fields for kinds no chapter uses** (portals, working time calendars,
  layout sets, dashboard templates) appear only where the account or the
  CRM has one (`service.OPTIONAL_KINDS`); a failed count shows them.
- **No "Log in as"** (U4). **Deactivate, not delete** (U2, phase 3).
  **A mentor's login is created in Mentor Administration** (U3, phase 2):
  the create here stops on an address that belongs to a mentor profile.
- **Every change is recorded** through `core/action_log.log_action` with
  old and new values (ruling Q5.4, `service.changes`), the account named in
  `details.userId`, never as the row's record: `CActionLog.record` does not
  list User, and a row naming an unlisted type is refused whole. No stream
  note — a user's stream is what that person reads.
- **`service.WRITABLE` is the whitelist** of create and edit
  (`clean_payload`); the form is drawn from `form_options`. Save sends only
  what changed (`edit.js`'s `diff`, key order ignored).
- **A login on a mentor profile keeps its user name**, and an administrator
  cannot deactivate their own account or drop its Admin type here
  (`service._guard_self`).
- **No password passes through.** A new account's sign-in is the CRM's own
  `sendAccessInfo` email.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-03-26 11:28 | Claude (Claude Code) | Phase 2 (v0.376.0): create, edit, the action log, the whitelist. |
| 1.0 | 12-03-26 10:55 | Claude (Claude Code) | Created with phase 1 (v0.375.0). |
