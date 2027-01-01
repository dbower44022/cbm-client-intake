# users/ — User Administration

Last Updated: 01-01-27 13:06 · Revision 2.4

Detail for User Administration (`/users/`): CRM user accounts edited and
examined from the application (never created: see below). Plan and rulings:
`prds/user-administration-plan.md` (U1 to U7 are binding).

- **CRM administrators only, with their own sign-in** (U1). Every endpoint
  calls `router._require_admin`, never a team gate, and builds its client
  with `client_for(settings, user)` — never the provisioning service
  account. A non-administrator is refused in words.
- **Behind `USER_ADMIN`**, read per request; off answers 404 as an
  unmounted page would.
- **The CRM is the record of truth.** Nothing about a user account is stored
  here; the Overview comes from `User/layout/detail`. **The list's columns
  are fixed** (Doug, 12-03-26): Name, User name, Email, Status (Active or
  Inactive), Type, Teams, in `service.LIST_COLUMNS`, teams at the far right.
- **Every grid here is on the grid standard** (UI-31,
  `prds/grid-standard-plan.md`; converted 12-14-26): the pages declare
  their filters to `frontend/shared/gridbar.js` and write no control of
  their own. **The accounts list** has two filters, Status (one choice;
  the list opens on *Active*, `service.START_STATUS`) and Type (tick
  boxes), sent as `status=` and a repeated `type=`; it loads 100 accounts
  and further batches on scroll (`offset`, `limit`, never above
  `service.MAX_PAGE`, 200) and shows "x of y accounts" from `allTotal`. The
  older `filter=` and `page=` are still read. Its Other Actions ▾ (Account
  health; Logins and their Contacts) is declared as the toolbar's `menu`.
  **Logins and their Contacts** has one browser filter, Show, opening on
  the logins that differ. The Permissions tables and Account health's
  tables have the toolbar with no filter.
- **Never send a secret to the browser, with one exception.** No password
  exists to send; an API user's `apiKey` and `secretKey` reach the page only
  as "Set" or "Not set". The search never matches `apiKey`
  (`service.SEARCH_FIELDS`). **The exception** (Doug's ruling 12-03-26,
  option A): a key just made by *Generate a new API key* is returned once,
  `no-store`, and never stored, logged or put in an action-log row.
- **Effective access is the CRM's own answer**, `GET User/{id}/acl`, put
  into words. Never recompute permissions from roles; roles are read only to
  name the source of each grant.
- **Fields for kinds no chapter uses** (portals, working time calendars,
  layout sets, dashboard templates) appear only where the account or the
  CRM has one (`service.OPTIONAL_KINDS`); a failed count shows them.
- **No "Log in as"** (U4). **Deactivate, not delete** (U2, phase 3).
  **A mentor's login is created in Mentor Administration** (U3).
- **No account is ever created by hand, not in an application screen and
  not in the CRM** (Doug, 12-14-26). A person's sign-in is made by Mentor
  Administration's provisioning when they are approved after registering
  through the registration form. An account that is not a person (an API
  user, a system account) is created only by a deployment script or an update
  script kept in this repository, run with a dry run first; the script is the
  record of why the account exists (Doug: "It should NEVER be done by hand in
  the CRM"). The pattern to follow: `scripts/rehearsal/apply_api_half.py`
  (when a chapter's CRM is built: the chapter's API user, type *api*, with
  its role, and the provisioning administrator account; dry run unless
  `--apply`) and `scripts/migrate_training_help_user.py` (the read-only API
  user `traininghelp` and its role; dry run unless `--apply`, proved with
  `--verify`). *New Account* was removed from this application 12-14-26
  (Doug: "The New Account button on user administration should be removed,
  not simply refuse to create a user"; every person joins through the
  registration form, so that they accept the terms and are reviewed in a
  standard way). There is no create route, form or service function:
  `tests/test_users.py` fails on one, and on any `.create(` in this package.
  The edit form (`edit.js`, `PUT /users/{id}`) stays.
- **Every change is recorded** through `core/action_log.log_action` with
  old and new values (ruling Q5.4, `service.changes`), the account named in
  `details.userId`, never as the row's record: `CActionLog.record` does not
  list User, and a row naming an unlisted type is refused whole. No stream
  note — a user's stream is what that person reads.
- **`service.WRITABLE` is the whitelist** of edit
  (`clean_payload`); the form is drawn from `form_options`. Save sends only
  what changed (`edit.js`'s `diff`, key order ignored).
- **A login on a mentor profile keeps its user name**, and an administrator
  cannot deactivate their own account or drop its Admin type here
  (`service._guard_self`).
- **No password passes through.** For an existing account the CRM has no
  sign-in email, so *Email a new password* (`UserSecurity/password/generate`) and
  *Email a password-change link* (`…/password/recovery`) stand in.
  **With `APP_PASSWORD_MAIL` on, *Send password link* is the application's
  own** (`passwords/`, v0.404.0, `prds/crm-email-elimination-plan.md`): the
  link is emailed through Gmail and the person chooses the password on the
  application's page; the CRM sends nothing. **So is *Generate password***,
  shown as *Stop the password and email a link* (the actions read carries
  `appPasswordMail`): an unusable password is set first, then the link
  goes; no password is emailed. The welcome email follows in phase 3.
- **The account actions sit in the Other actions menu beside Edit**, each in
  a pop-up that explains it and offers it or Cancel (Doug, 12-04-26;
  `actions.js`). **They are the CRM's own endpoints** (phase 3), called
  through `EspoClient.action` as the administrator. Two-factor reset sends
  a placeholder password the CRM never compares for another user's
  account; one's own is refused here. **Delete fails closed** (ruling U2):
  signed in before, a record assigned in any type, or a type that cannot
  be checked, and it refuses and offers Deactivate.
- **Preferences are drawn from the CRM's own layout**
  (`Preferences/layout/detail`); the form is the whitelist, re-read on save.
  Options the CRM computes in the browser come from
  `service._pref_option_sources`. The signature is sanitized as the mentor
  profile's is, and takes no uploaded image. **A choice shows the value the
  CRM uses** — the account's own, else the CRM's system setting — never
  "Default" (Doug, 12-03-26). **Not shown:** the User Interface and
  Notifications tabs and the auto-follow panel (`PREF_HIDDEN_TABS`,
  `PREF_HIDDEN_FIELDS`); members use none of them.
- **A login's link to its Contact** (U6, U7; `contact_link.py`, behind
  `USER_CONTACT_LINK`). The link is **derived from the chain, never
  guessed**: login → the one mentor profile it is on → `contactRecord`,
  written to `User.cLinkedContact`; a disagreeing chain is reported, never
  written, and a set link is never replaced. **The Contact owns four
  fields** — salutation, first name, last name, primary phone; never email
  (the login's is the mailbox) and never title (not stored on a Contact).
  Compare with `differences` (as a reader would), never a bare `!=`.
  **Writing someone else's login needs a CRM administrator**: the page as
  the administrator's own sign-in (U1), the worker as the provisioning
  administrator (U7). **Copying is part 2, behind `USER_CONTACT_COPY`**
  (needs the link switch): nightly, Run the check now, and at once from
  My Mentor Profile and Mentor Administration (`copy_on_save`, never fails
  their save). While it is on, the edit form shows the four as the
  Contact's and `update_user` refuses them (409, `contact_owns`).
- **Delete asks a record type with several assigned users by those users
  only** (`service._assigned_anywhere`): the CRM switches the single
  assigned user off on such a type and refuses a filter on it, which made
  every delete fail closed until v0.389.2. **The search also matches the
  Type column's words** ("API" finds the API users, whose names rarely say
  so).
- **Every health report row has a Kind** (`health.kind_of`, v0.392.2):
  Person; the application's provisioning sign-in (named from
  `ESPO_PROVISION_USERNAME`); the CRM's first administrator (`admin`); or
  not a person (no email address and no linked Contact, such as
  `crm.config`).
- **Switched on by the live app spec, on web and worker** (production and
  Boston, 12-04/05-26). The worker needs `ESPO_PROVISION_*` for the
  nightly link (U7); neither worker had them, so check before switching a
  new chapter on.
- **The account health report** (§ 6.4, `health.py`) reads only; every fix
  is done on the account's own page (bulk changes are § 6.6, held). **A
  last sign-in is `lastAccess`, else the newest successful `AuthLogRecord`**
  — the CRM purges its tokens, so an empty `lastAccess` is not "never" —
  and a sign-in the CRM could not report is never listed as never signed
  in. Administrators are not a no-team problem: they pass every check.
- **Who has accepted the terms at sign-in** (#177, TS6; while `TERMS_AT_SIGN_IN` is on): the accounts' filter *Terms accepted* and the day in *Sign-in and record*. The CRM cannot answer the filter, so the whole list is read and the batch cut here (`chosen` of `list_users`). Decided by `core/terms.py` alone (`everyone`, `of_user`), never here; off, nothing on the screen changes. An answer that cannot be read is said in words, never shown as *No*.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 2.4 | 01-01-27 13:06 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | Who has accepted the terms (#177, task 4). |
| 2.3 | 12-14-26 02:30 | Claude (Claude Code) | The grids converted to the grid standard: Status and Type in place of the one Show list, scroll-loading in place of Previous and Next, the list's Other Actions declared to the toolbar; Logins and their Contacts, the Permissions tables and Account health. |
| 2.2 | 12-14-26 01:30 | Claude (Claude Code) | New Account removed altogether (Doug's ruling 12-14-26 01:25); no account is ever created by hand, in an application or in the CRM; system accounts come from scripts. Replaces 2.1's tick. |
| 2.1 | 12-14-26 00:50 | Claude (Claude Code) | New Account never makes a person; the Not a person tick (Doug's decision 12-14-26). |
| 2.0 | 12-07-26 23:17 | Claude (Claude Code) | Generate password is the application's link with `APP_PASSWORD_MAIL` on. |
| 1.9 | 12-07-26 22:14 | Claude (Claude Code) | v0.404.0: Send password link is the application's own with `APP_PASSWORD_MAIL` on. |
| 1.8 | 12-05-26 01:10 | Claude (Claude Code) | The delete-check rule, the search by type, the health report's Kind, and how the switches were set at production and Boston. |
| 1.7 | 12-04-26 15:35 | Claude (Claude Code) | v0.390.0: phase 4, the account health report. |
| 1.6 | 12-04-26 11:23 | Claude (Claude Code) | v0.388.0: phase 3a part 2, copying behind USER_CONTACT_COPY. |
| 1.5 | 12-04-26 01:36 | Claude (Claude Code) | v0.384.0: phase 3a part 1, a login's link to its Contact. |
| 1.4 | 12-04-26 01:25 | Claude (Claude Code) | v0.383.0: the Other actions menu and its pop-ups. |
| 1.3 | 12-04-26 00:02 | Claude (Claude Code) | v0.379.0: fixed list columns; Preferences show the CRM's values, three panels hidden. |
| 1.2 | 12-03-26 23:18 | Claude (Claude Code) | Phase 3 (v0.377.0): account actions, the API-key exception, Preferences. |
| 1.1 | 12-03-26 11:28 | Claude (Claude Code) | Phase 2 (v0.376.0): create, edit, the action log, the whitelist. |
| 1.0 | 12-03-26 10:55 | Claude (Claude Code) | Created with phase 1 (v0.375.0). |
