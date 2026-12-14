# User Administration — plan

Last Updated: 12-14-26 01:30 · Revision 0.27 — change log at the end.

**Status: decisions U1 to U5 (§ 3) ruled by Doug 12-03-26, each as
recommended; U6 and U7 ruled 12-04-26. Plan approved by Doug 12-03-26 ("go").
Phase 0 done 12-03-26 (§ 5); stop 0 passed 12-03-26 (Doug:
"approved"). Phase 1 built as v0.375.0, dark behind `USER_ADMIN`; **stop 1
passed 12-03-26** on the Association's system (Doug: "all functions worked
in the runbook"; switch on there, off elsewhere). Phase 2 built as
v0.376.0; **stop 2 passed 12-03-26** (Doug: the runbook completed
successfully), with one change: the access tab is renamed Permissions
(v0.376.1). Phase 3 built as v0.377.0. Phase 3a (U6, U7: each login
linked to its Contact, and the Contact's name and phone copied to it) built
as v0.384.0 and v0.388.0; **stops 3a-1 and 3a-2 closed by Doug 12-04-26**; stop 3 closed by Doug
12-04-26; phase 4 built as v0.390.0, stop 4 passed 12-04-26; phase 5 written; **stop 5 closed by Doug 12-04-26** without the course run (he is changing how an account is created); the arc is closed, with the course run and the guide's publishing owed in `OPEN-ITEMS.md` #101. **All three
switches (`USER_ADMIN`, `USER_CONTACT_LINK`, `USER_CONTACT_COPY`) are on at
the Association, in Cleveland's production and at Boston** (12-04/05-26);
what is owed is `OPEN-ITEMS.md` #101.**

## 1. Purpose

A CRM administrator can create, edit, deactivate and examine EspoCRM user
accounts from this application, with every capability of the CRM's own
Users screen. The application then adds what the CRM's screen cannot do,
because it does not know this chapter's mentor profiles, Google Workspace
mailboxes, Drive folders or login rules.

The second half is where the value is. A copy of the CRM's screen saves an
administrator one browser tab. The additions in § 6 close the faults this
project has actually had: a login moved onto the wrong mentor profile
(10-16-26), mentors refused by the CRM because a team or role was missing,
and departed members whose access stayed open.

## 2. Terms

**User account** — an EspoCRM `User` record: the sign-in a person uses for
the CRM and for every application here.

**CRM administrator** — a user account whose type is Admin. EspoCRM checks
no access rules for it.

**Provisioning service account** — the dedicated administrator account the
application signs in as for user creation today (`ESPO_PROVISION_*`,
`core/admin_client.py`).

**Effective access** — what a user account may do, record type by record
type: the union of the roles attached to its teams and the roles attached
to the account itself.

**Parity inventory** — the list of everything the CRM's own Users screen
offers, read from the live CRM in phase 0 (§ 5).

## 3. Decisions

### U1. Who may use it, and whose sign-in does each change

**Ruled by Doug 12-03-26: as recommended** — CRM administrators only, each
change made with the administrator's own sign-in.

Recommendation: **CRM administrators only, and every change made with the
administrator's own sign-in** — the gate `/setup` and `/servers` already
use (`user.get("isAdmin")`).

The alternative is a team gate (for example the System Management Team)
with the provisioning service account doing the writes. That would let a
non-administrator create an Admin user account, which is a way to give
oneself every permission in the CRM.

What the recommendation does well: EspoCRM's own checks apply unchanged,
the CRM's Action History names the real person, and no new privilege path
is opened. What it costs: Mentor Administration staff who are not CRM
administrators cannot use the page; they keep the provisioning they have
today.

### U2. Delete, or deactivate

**Ruled by Doug 12-03-26: as recommended** — Deactivate is the normal
action; Delete only for an account never signed in and assigned to no
record.

EspoCRM lets an administrator delete a user account. The records it was
assigned to keep a dangling assignment, its stream history loses its
author's name, and the login-integrity check (`integrity/`) loses the
account it would report on.

Recommendation: **Deactivate is the normal action. Delete is offered only
for a user account that has never signed in and is assigned to no
record**; otherwise the page refuses in words and offers Deactivate. Cost:
an administrator who really wants a used account gone must do it in the
CRM.

### U3. Creating a mentor's login here

**Ruled by Doug 12-03-26: as recommended** — the page creates any user
account, but stops on an email address that belongs to a mentor profile
and sends the administrator to Mentor Administration's provisioning.

Mentor Administration already creates a mentor's login in two stages,
with the Google Workspace mailbox, the mentor profile link and the team
(ruling 2026-08-17). A second way to create that login would skip those
steps and produce exactly the fault the integrity check reports.

Recommendation: **this page creates any user account, but when the email
address belongs to a mentor profile it stops and sends the administrator
to Mentor Administration's provisioning, with the profile named.** Cost:
two places create user accounts, and the page must explain why it sends
one kind elsewhere.

**Narrowed 12-14-26 (Doug):** the page no longer creates an account for a
person at all. Every member joins through the registration form, where
they accept the terms and are reviewed, and Mentor Administration makes
their sign-in. *New Account* makes a Regular or Administrator account only
with the tick *Not a person: no mailbox and no member record*; an API
account as before. The stop on a mentor profile's address stays.

**Removed 12-14-26 01:25 (Doug): New Account is removed from User
Administration altogether** — "The New Account button on user administration
should be removed, not simply refuse to create a user." His reason: every
person joins through the registration form, so that they accept the terms
and are reviewed in a standard way. No account is ever created by hand, not
in an application screen and not in the CRM (Doug, 01:27: "If we need to
create system accounts, they should be part of a deployment script, or
update process. It should NEVER be done by hand in the CRM."). A person's
sign-in is made by Mentor Administration's provisioning when they are
approved after registering through the registration form. An account that
is not a person (an API user, a system account) is created only by a
deployment script or an update script kept in the repository, run with a
dry run first; the script is the record of why the account exists
(`scripts/rehearsal/apply_api_half.py`,
`scripts/migrate_training_help_user.py`). The button, the create form, the create route and
`service.create_user` are gone; the *Not a person* tick of the note above
lasted under an hour and was never released. Editing an account stays.

### U4. "Log in as" another user

**Ruled by Doug 12-03-26: as recommended** — left out of this
application; the effective-access view (§ 6.2) stands in, and the page
names the gap.

EspoCRM 9 and 10 let an administrator sign in as another user (to be
confirmed in phase 0). It is the fastest way to see what a mentor sees,
and the most dangerous capability on the page.

Recommendation: **leave it out of this application**; offer the
read-only effective-access view (§ 6.2) instead, and keep the real thing
in the CRM. Cost: one parity gap, named on the page.

### U5. Which additions to build (§ 6)

**Ruled by Doug 12-03-26: as recommended** — § 6.1 to § 6.4 with the main
build; § 6.5 to § 6.8 held.

Recommendation: build § 6.1 to § 6.4 with the main build; hold § 6.5 to
§ 6.8 until Doug has used the page. Doug may add, drop or reorder.

### U6. A login's link to its Contact, and keeping the two in step

**Ruled by Doug 12-04-26: option A** ("A is approved"), after he found the
user page's Contact field reading "-" for every account. The field is
`User.cLinkedContact`; nothing in this application wrote it.

- **The link is filled** nightly from the chain that already exists: the
  login, the mentor profile it is assigned to, that profile's
  `contactRecord`. Not a person's login (API users, `admin`, shared
  accounts): the page says so. A person's login with no mentor profile:
  left empty, the page says why. A chain that disagrees: a login-integrity
  fault, nothing written.
- **The Contact owns four fields**: first name, last name, salutation and
  the primary phone only (a login is readable by every CRM user; the
  Contact's other numbers are not). The login carries copies. **Email is
  never copied** either way: the login's is the member's mailbox and user
  name, the Contact's is personal. **Title is not copied**: a Contact's
  title is not stored (it is read from the Company role).
- **Application saves copy at once**: My Mentor Profile and Mentor
  Administration write the login in the same request when one of the four
  changes. Best-effort: a refused login write never fails the Contact
  save; the response says so and the nightly pass repairs it.
- **A nightly pass catches the rest** (edits in the CRM's own screens,
  failed copies): compares as a reader would, copies Contact to login,
  names every person and field changed, and records old and new values
  (ruling Q5.4).
- **A login edited in the CRM's own screens is overwritten** by the next
  pass and reported. In this application's edit form the four fields show
  the value with an "Edit on the Contact" link.
- **The first run on each CRM reports only**: it fills the links and lists
  every difference it would change, for Doug to read and correct on the
  Contacts first. Copying starts after that.
- **Built dark behind its own switch**; the Association, then Cleveland's
  production, then Boston. Off stops the copying; copied values stay.

**U7, ruled by Doug 12-04-26: option A** — the worker holds the
administrator sign-in, and the nightly pass reads and fixes in one place.
Only an administrator may change another person's login. The worker
already reads the settings System Settings stores, so credentials entered
at `/setup` reach it with no spec change; credentials only in the web
component's environment do not, and the readiness card says so (inferred
from the code 12-04-26, not checked on the live specs). The immediate
copies run on the web component, as the administrator account, never as
the member.

### Decided and announced (no ruling needed)

- Name **User Administration**, at `/users`, a tile on the portal shown to
  CRM administrators.
- Built dark behind `USER_ADMIN` (default off), read per request.
- Tested on the Business Mentors Association's system first, then Boston,
  then Cleveland's production.
- Every change is recorded through `core/action_log.py` with old and new
  values (ruling Q5.4), so the History tab and the activity page show it.
- Follows the house standards: the shared grid, `busy.js` then
  `textsize.js`, buttons never disabled, the `{{org}}` token, no width cap,
  the shared sign-in box.
- Passwords are never shown or stored. Setting one sends EspoCRM's own
  access-information or password-change email.

## 4. Architecture

A new package `users/` in the usual shape:

- `users/service.py` — the CRM logic and the field whitelist. One declared
  field specification is both the form layout and the update whitelist,
  with enum options and required flags read live from CRM metadata.
- `users/router.py` — the endpoints, the administrator gate (U1) and the
  `_crm_failure` mapping.
- `users/frontend/` — the list page and the user page, vanilla JavaScript,
  no build step.

The page reads the CRM's own `User` layouts (`User/layout/list`,
`User/layout/detail`), as the Workspace Directories do, so a field the CRM
adds appears without a release. The CRM is the record of truth; the
application stores nothing about a user account except its action-log
rows.

The chapters run two EspoCRM major versions: Cleveland 9.3.10; Boston and
Lakeside 10.0.10; the Association 10.0.12. Phase 0 found the same user
screen on both majors (§ 5). Every capability is still feature-detected
from metadata.

## 5. Parity inventory (confirmed in phase 0, 12-03-26)

Read 12-03-26 from the Business Mentors Association's CRM (EspoCRM
10.0.12, through its administrator sign-in: metadata, layouts, settings
and record counts) and from crm-test (EspoCRM 9.3.10, read over SSH from
the server's files), plus the user-screen code each CRM serves to the
browser. Confidence: **verified** on both, except where a line says
otherwise. **The two versions offer the same user screen**: the screen's
code is byte-for-byte the same size on both, and both carry the same
layouts and the same custom link.

| Area | What the CRM offers | API behind it |
|---|---|---|
| List | Columns: name, active, type, teams, username, email. Filters: active; only my team; and by teams, created, created by, email, title, type, active, position, portals, accounts, contact | `User` list, `User/layout/list`, `User/layout/filters` |
| Mass actions | Mass update of teams, roles, default team, active; mass delete | `User/layout/massUpdate`; the mass-action endpoints |
| Identity | Username (required), salutation, first, middle, last name (required), title, gender, avatar, avatar colour | `User` record |
| Contact details | Several email addresses and phone numbers, one primary | `User` record |
| Type and status | Type: Regular, Admin, Portal, API (System and Super-admin exist but cannot be set from the screen); Active | `User` record |
| Teams and access | Teams with a position in each, default team, roles | `User` record; `teamRole` on the team link |
| Portal users | Portals, portal roles, Contact, Accounts | `User` record |
| API users | Authentication method (API key or HMAC); Generate New API Key; the HMAC secret is shown once | `UserSecurity/apiKey/generate` |
| Password | Set on create or edit with confirm, generate, show; "Send access information" tick; Generate New Password (emails it); Send Password Change Link. The last two need an email address | `UserSecurity/password/generate`, `UserSecurity/password/recovery` |
| Two-factor authentication | The Security dialog: see and reset it. Only the authenticator-app method (TOTP) is enabled | `UserSecurity/…` |
| Access | The Access dialog: effective access per record type | `GET User/{id}/acl` |
| Settings | Working time calendar, layout set, dashboard template | `User` record |
| Header menu | Preferences (an administrator may edit another user's), Email Accounts, Calendar | `Preferences/{id}`, `EmailAccount` list |
| Other actions | Duplicate; delete; Log in as | Log in as is a browser-only entry point that asks for the administrator's own password |
| Administration screens about users | Sign-in log, active sign-ins (auth tokens), Action History | `AuthLogRecord`, `AuthToken`, `ActionHistoryRecord` |
| This project's custom link | `cLinkedContact`: the user's own Contact (the login-integrity link), on the detail layout of both CRMs | `User` record |

### 5.1 What phase 0 changes in the plan

- **Effective access comes from the CRM itself.** `GET User/{id}/acl`
  returns the same answer as the CRM's Access dialog, so § 6.2 translates
  that answer into words. It does not recompute permissions from roles
  and teams. This is simpler, and it cannot disagree with the CRM. It
  still has to name which team or role each permission comes from, and
  for that it reads the roles.
- **U4 stands on firmer ground.** "Log in as" works only in the browser,
  through a CRM entry point that asks for the administrator's own
  password. A server-side application could not offer it without handling
  that password.
- **Features no chapter uses are shown only where the CRM has them.**
  The Association's CRM holds no portals, portal roles, working time
  calendars, layout sets or dashboard templates. The page shows those
  fields only when the CRM has at least one record of that kind, so a
  chapter that starts using them gets them with no release. (Decided and
  announced; this follows from the feature-detection rule.)
- **The sign-in log is large.** The Association's CRM holds 217,390
  sign-in log records. § 6.7 and the health report's "last sign-in" must
  read them filtered to one user, page by page, never in bulk.
- **The two CRMs differ by one link.** The Association's User carries
  `cChapterNewsReceipts` (Chapter News); crm-test does not. The page does
  not use it.
- **Not checked:** Cleveland's production and Boston's CRMs. Production
  pins EspoCRM 9.3.10 and Boston 10.0.10, the same major versions as the
  two that were read. Phase 1 reads each before it is switched on there.

## 6. Suggested additions

### 6.1 The person, not just the account

The user page shows what the account is tied to in this chapter: its
mentor profile and Contact, its Google Workspace mailbox and whether that
mailbox exists, its Drive folder grants, and any open login-integrity
fault for it, with a link to the place that fixes each one.

Phase 1 shows all of this except the Drive folder grants. Drive access is
not recorded per person: a grant is reconciled from the CRM records a
person is entitled to (`docs/grants.py`), so listing one person's folders
means reading the permissions of every folder. It is left to phase 4,
where the health report can carry the cost, and the page says so.

### 6.2 Effective access in plain words

"What can this person do?" answered per record type in sentences ("reads
every engagement in the Mentor Team; edits only their own sessions"), with
the team or role each permission comes from. A second user may be chosen
alongside to compare two accounts — the usual answer to "why can Joe see
it and Sue cannot".

### 6.3 Copy access from another user

On create or edit: "give this account the same teams and roles as …".
The commonest way a new staff member is set up, and the commonest source
of a missed team.

### 6.4 Account health report

One page of standing problems, each with its fix:

- Active user accounts with no team.
- Every Admin account, with its last sign-in.
- Active user accounts that have not signed in for 90 days.
- Active user accounts whose mentor profile says departed.
- Accounts created but never signed in after 14 days.

### 6.5 Offboarding in one flow

One step at a time, each checked before the next: deactivate the account,
remove its teams, hand its engagements to another mentor through Client
Administration's Reassign (the only path that changes a mentor), revoke
its Drive grants, and suspend its Google Workspace mailbox.

### 6.6 Bulk changes

Add a team to, or remove a team from, many accounts at once; deactivate
many at once. Each change still recorded per account.

### 6.7 Sign-in history

The account's sign-ins, failed attempts and locked-out periods from the
CRM's sign-in log, readable without the CRM's administration screens.

### 6.8 Across the chapter network

The Association's administrator sees every chapter's administrators in one
list. Held: it needs each chapter's consent and a credential per chapter.

## 7. Phases and stopping points

Work pauses for Doug at each stop; between stops it proceeds.

**Phase 0 — read the live CRMs (read only).** Read the `User` metadata,
layouts and available actions on the Association's CRM (EspoCRM 10) and on
crm-test (EspoCRM 9.3.10). Replace § 5 with the confirmed inventory and
name any difference between the versions. **Stop 0:** Doug reviews the
inventory.

**Phase 1 — list and user page, read only.** The grid with the CRM's
columns and filters, the user page with every field, effective access
(§ 6.2) and the person panel (§ 6.1). **Stop 1:** checked on the
Association's system as an administrator and refused, in words, as a
non-administrator.

**Phase 2 — create and edit.** Every editable field, teams with default
team and position, roles, type, active, copy access (§ 6.3), the mentor
check (U3), action-log rows with old and new values. **Stop 2.**

*12-14-26: the create half of this phase was removed by Doug's ruling (see
the note under U3). The edit half stays as built.*

Built 12-03-26 with two choices announced, not ruled: a login on a mentor
profile keeps its user name (U3 applied to edits), and an administrator
cannot deactivate their own account or drop its Admin type here. Each
change is logged with the account named in the details, because the action
log's `record` link does not list User on any CRM (read on the
Association's 12-03-26); adding User there is a CRM change left for later.

**Phase 3 — account actions.** Send access information, password-change
link, reset two-factor authentication, API key generation, deactivate and
the guarded delete (U2), the user's Preferences. **Stop 3.**

**Stop 3 closed by Doug 12-04-26** ("stop 3 is closed"). The two email
actions' real send is still owed when the Association's mail ports open
(`OPEN-ITEMS.md` #76 (6)).

Built 12-03-26. Doug ruled one question (option A): a new API key is shown
once on the page, never stored or logged. Settled and announced: the CRM
has no "send access information" for an existing account, so its
equivalent is *Email a new password* (the CRM's own "Generate new
password"); two-factor reset is offered only where it is on; Delete fails
closed when a record type cannot be checked; Preferences follow the CRM's
own layout, and the fields this page cannot edit are named.

Stop 3, step 1.9 (12-03-26): the Association's CRM cannot send mail
(DigitalOcean blocks ports 465 and 587; `OPEN-ITEMS.md` #76 (6)), and the
page showed only "Request failed (504)". v0.378.1 says it in words. Doug
chose A: stop 3 carries on without mail; a successful send from both email
actions is owed when the ports open.

Doug's changes during stop 3 (12-03-26), built as v0.379.0: the list's
columns are fixed as Name, User name, Email, Status (Active or Inactive),
Type, Teams; Preferences show the value the CRM uses, never "Default", and
leave out the User Interface and Notifications tabs and the auto-follow
panel.

**Phase 3a — a login's link to its Contact (U6, U7).** Behind its own
switch, off by default. The nightly pass in the worker fills
`cLinkedContact` and, in report-only mode, lists every login whose four
fields differ from its Contact; the list shows in User Administration; the
user page's Contact field reads the linked Contact or says why there is
none. **Stop 3a-1:** Doug reads the Association's report and corrects
Contacts where the login holds the better value. Then copying: the
nightly pass copies Contact to login, My Mentor Profile and Mentor
Administration copy on save, the edit form shows the four fields with
"Edit on the Contact", every change logged with old and new values.
**Stop 3a-2:** checked on the Association's system, a name changed in My
Mentor Profile reaching the login at once and one changed in the CRM's
own screen reverting the next night.

Part 1 built 12-04-26 as v0.384.0, dark behind `USER_CONTACT_LINK`,
with three choices announced, not ruled: a link already set to a
different Contact is reported, never replaced; the list is a page of its
own, `/users/contact-links.html`, reached from a new Other actions ▾ on the
list; the nightly pass runs once a day, the first ten minutes after the
worker starts. Stop 3a-1 runbook: `prompts/user-admin-stop3a1-runbook.html`.

**Stop 3a-1 passed 12-04-26** (Doug: "3a is done"). Part 2 built
12-04-26 as v0.388.0, announced, not ruled: copying has **its own switch**,
`USER_CONTACT_COPY` (needs the link switch), so deploying it overwrites
nothing until it is switched on; *Run the check now* copies too, so stop
3a-2 needs no night; the edit form's *Edit on the Contact* opens the
Contact's record page in the directory. Stop 3a-2 runbook:
`prompts/user-admin-stop3a2-runbook.html`.

**Stop 3a-2 closed by Doug 12-04-26** ("update docs and close"); phase 3a
is closed. Before the push, a release review found two faults, fixed in
v0.388.0: the copy on save now checks the chain as the nightly pass does,
and a Contact field the read did not return, or a blank last name, is never
copied. What is owed — the worker's administrator sign-in, production and
Boston, a live phone check — is `OPEN-ITEMS.md` #100.

**Phase 4 — the health report (§ 6.4)** and any held addition Doug
releases. **Stop 4.**

Built 12-04-26 as v0.390.0, behind `USER_ADMIN` with no switch of its own
(it only reads). Announced, not ruled: the report is a page of its own,
`/users/health.html`, from the list's Other actions ▾; each fix is done on
the account's page, so the report has no buttons that change anything;
"has left" is a mentor profile status of Resigned, Retired, Terminated or
Declined, or a departure date on or before today; an administrator with no
team is not listed (administrators pass every check). No held addition was
released. Stop 4 runbook: `prompts/user-admin-stop4-runbook.html`.

**Stop 4 passed 12-04-26** (Doug: "stop 4 done"). On the Association: 20
person accounts, 7 problems, all seven *never signed in* rows training
sign-ins on `bma.test`; Admin's last sign-in read today, which proves the
last-access read. Two questions put to Doug and not yet answered, so the
build stands as it is: whether `crm.config` should be an administrator
account, and whether training sign-ins (the Sandbox address domain) should
be left off the report as the training report leaves them off.

**Phase 5 — documentation.** A user guide, a CLAUDE.md for `users/`, a
training course. **Stop 5:** the arc closes.

Written 12-04-26: the administrator guide `user-administration.md` (draft
0.1), `users/CLAUDE.md` kept current, and the course
`training/user-administration-course/` (draft 0.1, v0.391.1). Doug chose B
for the course: the trainee uses their own administrator sign-in on their
own chapter (no administrator training sign-in exists to hand round), so
the course has a new token, `{{app_url}}`. Writing it found phase 3a's
history rows keyed `old`/`new` where the History tab reads `from`/`to`;
fixed in v0.391.1. **Stop 5:** Doug reviews the guide and runs the course
on the Association's system as Admin (Training courses is on there, off
in Cleveland's production); then the guide is published.

## 8. Prerequisites

- **The Association's baseline re-capture is still owed** (`OPEN-ITEMS.md`
  #87). Testing creates user accounts there; Doug decides whether to
  re-capture first.
- A CRM administrator sign-in on the Association's system for the checks,
  and a non-administrator one for the refusal.

## 9. Risks

- **An administrator page is a target.** It changes who can do anything.
  Mitigation: the administrator gate on every endpoint, not only the page,
  and every change recorded.
- **Two CRM versions.** A field or action present on EspoCRM 10 and absent
  on 9.3.10 must hide, not fail. Mitigation: feature detection, and phase 0
  reads both.
- **Drift from the CRM's own screen.** EspoCRM upgrades add fields.
  Mitigation: layouts and metadata read live (§ 4).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.27 | 12-14-26 01:30 | Claude (Claude Code) | New Account removed from User Administration altogether (Doug's ruling 12-14-26 01:25): dated notes under U3 and phase 2. No earlier text rewritten. |
| 0.26 | 12-14-26 00:50 | Claude (Claude Code) | U3 narrowed by Doug's decision of 12-14-26: New Account never makes a person's account; the *Not a person* tick. |
| 0.25 | 12-05-26 01:10 | Claude (Claude Code) | Status: all three switches on in production and at Boston. |
| 0.24 | 12-04-26 23:45 | Claude (Claude Code) | Stop 5 closed by Doug without the course run; the arc closed; what is owed is #101. |
| 0.23 | 12-04-26 23:43 | Claude (Claude Code) | Stop 3's delete done and read back in the CRM (12-05-26 04:40 UTC) after v0.389.2 fixed the delete check, which had refused every account; the health report's Kind column (v0.392.2, Doug at stop 4 step 2.2). |
| 0.22 | 12-04-26 19:16 | Claude (Claude Code) | Phase 5 written: guide, course (Doug's choice B), the from/to fix; stop 5 next. |
| 0.21 | 12-04-26 19:11 | Claude (Claude Code) | Stop 4 passed; two questions recorded as open. |
| 0.20 | 12-04-26 15:35 | Claude (Claude Code) | Stop 3 closed by Doug; phase 4 built (v0.390.0) with its announced choices; stop 4 next. |
| 0.19 | 12-04-26 15:21 | Claude (Claude Code) | Stop 3a-2 closed by Doug; phase 3a closed; the review's two fixes; owed items moved to OPEN-ITEMS #100. |
| 0.18 | 12-04-26 11:23 | Claude (Claude Code) | Stop 3a-1 passed; part 2 built (v0.388.0) with its own switch; stop 3a-2 next. |
| 0.17 | 12-04-26 01:36 | Claude (Claude Code) | Phase 3a approved by Doug ("build 3a"); part 1 built (v0.384.0), its announced choices; stop 3a-1 next. |
| 0.16 | 12-04-26 01:24 | Claude (Claude Code) | U7 ruled by Doug (option A): the worker holds the administrator sign-in. Phase 3a and its two stops added to § 7, awaiting Doug's approval. |
| 0.15 | 12-04-26 01:16 | Claude (Claude Code) | U6 ruled by Doug (option A): the login's link to its Contact, and the Contact owning four fields copied to the login. |
| 0.14 | 12-04-26 00:05 | Claude (Claude Code) | Doug's list and Preferences changes (v0.379.0). |
| 0.13 | 12-03-26 23:45 | Claude (Claude Code) | Stop 3: the CRM cannot send mail; v0.378.1; Doug chose A. |
| 0.12 | 12-03-26 23:18 | Claude (Claude Code) | Phase 3 built (v0.377.0); the API-key ruling (option A) and the announced choices. |
| 0.11 | 12-03-26 22:36 | Claude (Claude Code) | Stop 2 passed; the access tab renamed Permissions (v0.376.1). |
| 0.10 | 12-03-26 11:28 | Claude (Claude Code) | Phase 2 built (v0.376.0), with its announced choices. |
| 0.9 | 12-03-26 11:25 | Claude (Claude Code) | Stop 1 passed. |
| 0.8 | 12-03-26 10:54 | Claude (Claude Code) | Stop 0 passed. Phase 1 built (v0.375.0); § 6.1's Drive grants moved to phase 4, with the reason. |
| 0.7 | 12-03-26 10:45 | Claude (Claude Code) | Plan approved by Doug ("go"). Phase 0 done: § 5 replaced by the inventory read from the Association's CRM (10.0.12) and crm-test (9.3.10); § 5.1 what it changes. |
| 0.6 | 12-03-26 10:41 | Claude (Claude Code) | U5 ruled by Doug: § 6.1–6.4 built, § 6.5–6.8 held. All decisions ruled. |
| 0.5 | 12-03-26 10:40 | Claude (Claude Code) | U4 ruled by Doug: no "Log in as" in this application. |
| 0.4 | 12-03-26 10:39 | Claude (Claude Code) | U3 ruled by Doug: mentor logins stay with Mentor Administration's provisioning. |
| 0.3 | 12-03-26 10:39 | Claude (Claude Code) | U2 ruled by Doug: deactivate by default, guarded delete. |
| 0.2 | 12-03-26 10:38 | Claude (Claude Code) | U1 ruled by Doug: CRM administrators only, their own sign-in. |
| 0.1 | 12-03-26 10:36 | Claude (Claude Code) | First draft from Doug's request of 12-03-26: parity with the CRM's Users screen, suggestions, a plan to review. |
