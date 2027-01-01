# Mentor Administration

A staff-only tool in the CBM Intake app for reviewing and maintaining **mentor
records**, ensuring each one is complete and correct, and managing mentor
logins. It is **not** a public form.

- **URL:** `/mentoradmin/` (page title **"Mentor Administration"**).
- **Who can use it:** staff who sign in with their own EspoCRM username/password
  and belong to the **Mentor Administration Team** (admins always allowed).
- **What it edits:** the `CMentorProfile` record (the "CBM member" record) and,
  where noted, its linked `Contact` and login `User`.
- **What it never does:** add a person. Every member, mentoring or not, joins
  through the public registration form, where they accept the terms and are
  reviewed; their record then appears here (Doug's decision, 12-14-26).
- All reads and writes run as the **logged-in staff user** (EspoCRM enforces
  their permissions) — except login creation, which runs as a dedicated admin
  service account (see [Logins](#logins-on-save) below).

---

## The mentor roster (grid)

The landing screen lists every mentor. You can:

- **Search** every column of the roster, and each mentor's expertise and focus areas.
- **Filter**: the **Filter** button opens one panel with **Status** (tick as many as you want), **Record** (completeness) and **Type**. While members accept the terms at sign-in, it also has **Terms accepted**, *Yes* or *No*; a member's record shows the day, or says that they have not accepted, or not since the terms changed. The toolbar then names what is filtered and counts the mentors shown, such as *Filtered by: Status, Record · 12 of 92 mentors*; **Clear** returns to the whole roster.
- **Sort** by any column; **shift-click** another heading to sort by it next
  (the headings show 1, 2, …), and *Clear sort* goes back to Mentor A–Z.
  Drag a heading's right edge to widen a column; *Reset columns* undoes it.
  *Clear sort* and *Reset columns* are in **Options ▾** at the right end of
  the toolbar. Your filters, sort and widths are remembered for you, on any
  computer.

Columns: **Mentor · Mentor Email · Record · Status · Type · Created · Active
Clients · Max Clients · Available · Assigned (30d) · Lifetime**.
(Mentor Email is the CBM `@cbmentors.org` login address, set once a mentor is provisioned.)

The five client-count columns are computed live from the mentor's engagements:

- **Active Clients** — engagements whose status is *Active*, *Assigned*,
  *Pending Acceptance* or *On-Hold*.
- **Max Clients** — the mentor's stored maximum client capacity (blank if not set).
- **Available** — Max Clients minus Active Clients (blank when no max is set;
  "Unlimited" when the max is unlimited).
- **Assigned (30d)** — active-set engagements assigned within the last 30 days
  (from the engagement's *assigned date*, which the Client Administration
  Assign action stamps).
- **Lifetime** — every engagement ever linked to the mentor, in any status.

If your EspoCRM account can't read engagements, these columns show "—" and the
count line under the toolbar says so — ask an administrator to grant your role
read access to Engagements.

The **Record** column shows each mentor's stored completeness status
(**Complete / Incomplete / Duplicate**, or "—" if not yet calculated). Use the
**Record** filter (press **Filter**) set to *Incomplete* to quickly see **which mentors need work**.
The Record value is refreshed whenever a mentor is **saved** (see
[Record Status](#record-status)).

Click a mentor's name to open their detail screen.

### "Update Mentor Status" (bulk verification)

The **Update Mentor Status** button on the roster toolbar sweeps **every**
mentor and opens a results table showing, per mentor:

- **Login user** — whether the linked EspoCRM login **User actually exists**
  and is active. It distinguishes ✓ exists (with the username), ✗ *no login
  User linked*, ✗ *linked User no longer exists* (deleted), and *exists but
  deactivated*. The User lookups run as the provisioning admin service account
  when configured (regular staff can't read Users); without it the result is
  "could not verify" rather than an error.
- **Mailbox** — whether the mentor's `@cbmentors.org` mailbox exists in
  **Google Workspace** (via the same Directory integration as approval-time
  checks). Shows *"n/a — check not configured"* until Google is connected in
  **Email Setup**; a mentor with no CBM email is flagged.
- **Members group** — whether that mailbox is in the members group. Shows
  *"n/a — check not configured"* until a group address is set in **Email Setup**.
- Above the table, any mentor left at **`Accepted-Provisional` without an email
  account** is called out by name: they were accepted but nobody can reach them
  yet. Open each one and save to set the account up.

The sweep **only reports** — it never creates an account and never adds anyone to
the group. An account is made only from the mentor's own record, in the status
window, where a person sees whether its temporary password reached the mentor.
- **Record** — while sweeping, each mentor's **User links are first
  reconciled** (the mentor's User is re-assigned to both the member record and
  its Contact, same as a save — so a roster whose Contact assignments drifted,
  e.g. after a CRM field-model change, is repaired in one click), then
  completeness is recomputed and the stored **Record status is re-synced**
  (same rules as a save: written only when it changed, never over a manual
  *Duplicate*). The roster reloads afterward, so the whole grid self-heals in
  one click. (Reconciling writes to Contacts, so run the sweep as a user whose
  CRM role can edit Contacts — an admin always can.)

A mentor whose record fails to load shows an error row; the rest of the sweep
still completes.

---

## The mentor detail screen

**Summary card (read-only, top of the page).** At-a-glance facts that aren't
edited here: the **Data completeness** badge (see below), mentoring status,
accepting-new-clients, the mentor's email / phone / address, the **same five
client counts as the roster grid** (Active clients · Max clients · Available ·
Assigned (30d) · Lifetime clients — always shown, "—" when unknown), and the
session metrics.

- The **Data completeness** badge reads **Complete** (green) or **Incomplete**
  (red). **Click it** for a popup listing exactly what is missing or incorrect.

- **Client Preferences** is a section of the mentor's record, under **Mentor
  Status**. **Preferred stages** are the client stages the mentor ticked.
  **Client preference notes** shows where the CRM has the field, and is what the
  mentor wrote in **My Profile** about the kinds of clients they prefer, for
  the Client Administration team, as plain text with its line breaks. It is
  read-only here: the mentor changes it in My Profile. It is never shown on
  the website, in the Workspace Directories or to other members.

**Tabbed editor (below the card).** The editable fields, grouped into tabs:
**Profile · Contact · Status · Capacity · Expertise · Compliance · Departure ·
Bio**. Inputs match the field type (dropdowns, checkboxes, dates, multi-select
checkbox grids, and a rich-text editor for the biography fields).

- The **Contact** tab edits the mentor's contact information — first/last
  name, email, phone, and street / city / state / ZIP. These fields live on
  the mentor's linked **Contact** record (not the mentor profile), and saving
  them updates that Contact. Phone numbers are normalized automatically (e.g.
  "(216) 555-1234" is stored as +12165551234). If the mentor has **no linked
  Contact record**, these fields can't be saved — the save is rejected with a
  message saying so, and nothing else is written; link a Contact in the CRM
  first (this is also a Data-completeness issue).

- The **Status** tab also has a **Permission teams** control at the bottom: a
  checkbox grid of every EspoCRM Permission Team, with the mentor's current
  teams checked. Tick/untick teams and click **Save teams** to update which
  teams the mentor's login belongs to (this is what grants their access in the
  CRM). It has its own Save button, separate from **Save changes**. Because
  Permission Teams belong to a mentor's **login account**, a mentor who does not
  yet have a login (i.e. isn't Active/approved with a provisioned user) can't be
  assigned teams — clicking a team then shows *"The Mentor is not Active yet,
  and so cannot be assigned teams."* Assign teams once the mentor has a login.

- **Choosing teams before approval.** Where member registration is switched on
  (`MEMBER_REGISTRATION`), the **Permission teams** control also works for a
  person who has no login yet, and says *"These teams are given when this person
  is approved."* Tick the teams and press **Save teams**; approval then creates
  the login on exactly those teams. If the person already has a login that was
  never linked, the chosen teams are added to the ones it has, and none is
  taken away.
  - A **member** (Type *Member*) must have teams chosen first. Saving them as
    *Approved* or *Active* without any is refused, and nothing is saved.
  - A **mentor** starts with the **Mentor Team** ticked. Tick another team beside
    it to give both.
  - Press **Save teams** before you approve. Approving with ticked teams that are
    not saved is refused with a message.
- **A member's record**, where member registration is switched on, opens with
  **About this applicant**: how they would like to help, and what they wrote
  about themselves. A member who later fills in the volunteer form shows
  *"Applied to mentor on …"* with the submission's reference under their name.

**Saving.** Only fields you actually changed are sent. Before saving, the app
runs the completeness check and — if the record will still be incomplete —
shows a confirmation popup (see [Saving](#saving-a-record)). (The **Permission
teams** control has its own **Save teams** button and is saved separately.)

---

## Complete-record requirements

A mentor record is **Complete** only when **all** of the applicable conditions
below are met; otherwise it is **Incomplete** and the badge popup lists the
specific reasons.

### Always required

| Requirement | Field |
|---|---|
| A linked **Contact** record | `contactRecord` |
| **Ethics agreement** accepted | `ethicsAgreementAccepted` = true |
| **Training** completed | `trainingCompleted` = true |
| **Terms** accepted | `termsAccepted` = true |

Where member registration is switched on, a **member** (Type *Member*) is not
asked for the ethics agreement, because the member form never asks for it. The
**Agreements** line on a member's record then speaks of the terms alone.

(**Background check** is optional — it is *not* required for completeness. **Public
profile** does not affect completeness either.)

### Additionally, if the mentor's status is **Active**

| Requirement | Field |
|---|---|
| A **CBM email address** is set | `cbmEmail` |
| A login **User** is assigned to the mentor (the CBM member record) | `assignedUser` |
| The **same User** is assigned to the mentor's **Contact** | `Contact.assignedUsers` |

(The Contact check accepts the User in **either** assignment shape — the single
Assigned User or membership in the multi-user **Assigned Users** (collaborators)
list, which Contact uses since the 2026-07-16 CRM change that lets co-mentors be
assigned to client contacts. Other users on the contact — e.g. co-mentors — don't
make the record incomplete.)

---

## Saving a record

When you press **Save**:

1. **Pre-save check.** If the record will still be incomplete, a popup lists what
   needs attention and asks **"Save anyway?"**
   - **Cancel** → nothing is saved; you stay in edit mode.
   - **Save anyway** → the save proceeds.
   - (The popup does *not* warn about missing logins/User assignments — the save
     creates and assigns those automatically; see below.)
2. **The edited fields are written** to the mentor record.
3. <a id="logins-on-save"></a>**Provisioning (with a live status window).**
   A mentor is set up in **two stages**, and the status you save decides which one
   runs. Either way a **status window** opens and narrates each step.

   **Stage 1 — the email account, at `Accepted-Provisional`.** Saving a mentor at
   this status creates their Google Workspace account so CBM can talk to them
   during their provisional period, and then **moves them to `Provisional`**. No
   CRM login is created yet. In detail:
   - The CBM address `firstname.lastname@cbmentors.org` is worked out
     automatically (reusing `cbmEmail` if it is already filled in, and skipping an
     address that belongs to another mentor).
   - **Mailbox check.** If the account already exists — someone made it by hand —
     that counts, and the mentor still moves to `Provisional`.
   - **Mailbox creation (when enabled).** Otherwise the app **creates** it (a
     temporary password the mentor changes at first sign-in; their personal email
     is set as the Google **recovery email**) and waits for it to become active.
   - **The temporary password** reaches the mentor in one of two ways, set by
     **Email a new mailbox's temporary password** in System Settings
     (`TEMP_PASSWORD_EMAIL`, off unless your chapter switched it on). It is never
     written to the CRM either way.
     - *Switched on:* the app emails it from the shared mailbox to the mentor's
       personal email, and never shows it to you. The window says *"The temporary
       password was emailed to …"*. If it could not be emailed, the window says
       why in amber, and the account is still made. Fix the cause, then use
       [Send a new temporary password](#send-a-new-temporary-password).
     - *Switched off:* the window shows the password once, **for you to give to
       the mentor**. It is shown there and nowhere else.
   - **Members group.** The new address is added to the **members group** (if one
     is configured in Email Setup), so CBM mail reaches them straight away. If
     that fails, the window says so and the rest still succeeds — add them to the
     group by hand, or just save again.
   - **The status only moves when the account is confirmed.** If Google can't be
     reached, or the new mailbox hasn't gone live yet, the mentor stays at
     `Accepted-Provisional` and the next save finishes the job. So a mentor left
     at that status is a mentor whose account still needs making — the **Update
     Mentor Status** sweep calls those out.

   **Stage 2 — the CRM login, at `Approved` or `Active`.** When the mentor has
   **no login yet**, saving at either status creates their access:
   - The mailbox is checked (and created / added to the group) exactly as above,
     so a mentor who skips straight from `Accepted-Provisional` to `Approved`
     still gets everything. *If creation is off*, a missing mailbox **blocks**
     with *"the Google Workspace mailbox … does not exist — create it before
     approving"*. If the check can't run, provisioning proceeds.
   - **EspoCRM login.** The app creates an EspoCRM **User**, places it in the
     **Mentor Team** (or on the teams chosen before approval), assigns it to the mentor record **and to the mentor's
     linked Contact record** (v0.121.0 — without the Contact assignment, the
     mentor's own "My Profile" contact-field saves would be rejected by
     their role's permissions), and emails the welcome / set-password link to
     the new CBM mailbox.
   - This stage **never changes the status** — approving a mentor does not move
     them back to `Provisional`.

   The Google connection is configured in the admin-only **Email Setup** screen
   (top of the list view) — service-account key, delegated admin, the members
   group address, and the check / create toggles, with a **Test connection**
   button.
4. **User reconciliation.** The mentor's User is assigned to **both** the member
   record and its **Contact** (filling any one-sided assignment).
5. <a id="record-status"></a>**Record Status persisted.** The freshly computed
   completeness result is written to the **`recordStatus`** field
   (`Complete` / `Incomplete`), so the roster grid shows it.

Steps 3–5 are best-effort: if one can't complete (e.g. a missing permission), the
save still succeeds and the reason is shown.

---

## Send a new temporary password

For a mentor who lost the first email, or forgot their chapter email password.
It is on the mentor's record, in **Other Actions ▾** beside **Save changes**, and
is there only while `TEMP_PASSWORD_EMAIL` is on. With it off, a password is reset
in Google Workspace.

1. Open the mentor's record, then **Other Actions ▾** and **Send a new temporary
   password**. Nothing has changed yet: the pop-up names the chapter email account
   and the address the password will go to.
2. Press **Send new password**. The mentor's current password stops working at
   once, and the new one is emailed from the shared mailbox. You never see it.
   Google asks the mentor to choose their own at the next sign-in.

**The password goes only to the recovery email held by Google**, never to the
Email on the record. When the two differ, the pop-up says so. Changing the
record's Email here does not change Google's address. The mentor changes it by
updating their own email in My Profile, which updates Google too, or an
administrator changes the recovery email in Google.

The pop-up says why, and changes nothing, when the mentor has no chapter email
account, Google holds no recovery email for it, no shared mailbox is set up, or
the account is a Google administrator's (that password is changed in Google only).
If the password was set but the email failed, press **Send new password** again
once the cause is fixed. Every press is on the record's **History** tab, never with
the password.

---

## History and login safeguards

Added 11-05-26 (v0.304.0 to v0.306.0), from the mentor login integrity plan
(`prds/mentor-login-integrity-plan.md`).

- **Every change is recorded.** A save records each field that changed, with
  its old and new value. So do a teams change, a document upload, archive or
  restore, and every mentor that Update Mentor Status changes. The values go
  to the action history (`CActionLog`). The note on the mentor profile names
  only what changed, because a mentor can read their own profile's notes.
- **Login repairs stop when the data disagrees** (switch
  `LOGIN_REPAIR_GUARDS`, off until reviewed). A save, Update Mentor Status,
  provisioning and the nightly clean-up copy a mentor's login only when the
  login is on that one profile and matches its CBM email. Otherwise they
  leave it and log a fault, and provisioning says so in the status window.
- **The CBM email locks once a login exists** (on every system, with no
  switch, since topic 149). The field then shows the login's user name and can't be
  edited. An administrator changes the login, the Google mailbox and the
  field together. Before a login exists, a typed address must be on the
  chapter's mail domain and not already a login or another mentor's
  address. It is saved in lower case.
- **A daily check finds login faults** (v0.307.0, switch
  `LOGIN_INTEGRITY_CHECK`, off until reviewed). Once a day it compares
  every mentor profile with its login and its Contact, and records six
  kinds of fault: one login on several profiles; a CBM email that differs
  from the login; one CBM email on several profiles; an Approved or Active
  mentor with no login; a mentor-team login with no profile; and a mentor's
  Contact carrying someone else's login. A fault the check no longer finds
  closes itself the next morning.
- **Login faults list and email** (v0.308.0, switch `INTEGRITY_DIGEST`, off
  until an instance's first report has been read). The **Login faults**
  button on the roster opens the open faults, each naming its mentor with a
  link to the record. **Acknowledge** marks one "known, being handled",
  with a note saying how: it stays in the list with who, when and the note,
  leaves the daily email, and is recorded in the action history. The list's
  **Filter** has one choice, **Acknowledged** (Yes or No). The
  integrity digest emails the open, unacknowledged faults each morning,
  new ones marked, to the addresses in *Login fault recipients* at System
  Settings (empty uses the alert recipients). A red badge on the portal's
  Mentor Administration tile counts them.

## Record Status

`CMentorProfile.recordStatus` is an enum with values **Incomplete**, **Complete**,
and **Duplicate**:

- **Complete / Incomplete** are written automatically on save from the
  completeness check.
- **Duplicate** is a **manual** designation (set in EspoCRM) and is **never
  overwritten** by the app.

The grid's **Record** column and filter read this stored value, so it is current
for any mentor that has been saved since the field was introduced.

---

## Access & configuration

- The tool (and the other staff tools) is mounted only when `SESSION_SECRET` is
  set. Access is gated by **`MENTOR_ADMIN_ALLOWED_TEAMS`** (default
  *Mentor Administration Team*).
- **Login provisioning** is off unless `MENTOR_PROVISION_USERS=true` and a
  dedicated **admin** EspoCRM service account is configured
  (`ESPO_PROVISION_USERNAME` / `ESPO_PROVISION_PASSWORD`); the team new logins
  join is `MENTOR_TEAM_NAME` (default *Mentor Team*). Creating EspoCRM Users is
  admin-only, which is why a dedicated admin account is required — staff stay
  non-admin. See `DEPLOYMENT.md` → *Staff tools + mentor-login provisioning*.
- **Google Workspace mailbox check / creation** is off unless configured — via
  the admin **Email Setup** screen (stored encrypted; needs `APP_ENCRYPTION_KEY` +
  `DATABASE_URL`) or the `GOOGLE_DIRECTORY_CHECK` / `GOOGLE_CREATE_MAILBOX` +
  `GOOGLE_SERVICE_ACCOUNT_JSON` / `GOOGLE_DELEGATED_ADMIN` env vars. When the
  check is on but creation is off, a confirmed-missing CBM mailbox blocks
  provisioning; with creation on, it's created instead; an inconclusive check
  fails open. Creating mailboxes needs the service account's read-write Directory
  scope. See `DEPLOYMENT.md` → *Google Workspace mailbox check + creation*.
- **Emailing the temporary password** is off unless `TEMP_PASSWORD_EMAIL` is on
  (System Settings, read at once, no restart). It also needs the shared mailbox
  (`OPS_MAILBOX`). It adds **Send a new temporary password**, and keeps Google's
  recovery email in step when a member changes their own email in My Profile.
- **The members group** is whatever address is set in Email Setup (or
  `GOOGLE_MEMBERS_GROUP`). **Blank means the group step is skipped** — there is no
  separate switch, the address is the switch. Adding a member needs the service
  account's Directory **group** scope authorized for domain-wide delegation, and
  a delegated admin who can manage groups.

Implementation lives in the `mentoradmin/` package (`service.py` is the
source-of-truth for the editable-field set + completeness rules); the grid reuses
`assignments.service.list_all_mentors`.
