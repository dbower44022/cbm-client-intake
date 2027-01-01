# sessions/ — Client, Partner and Funder Management

Last Updated: 01-01-27 12:26 · Revision 1.50

Detail for the session engine behind Client Management (`/mentorsessions`), Partner Management (`/partnersessions`) and Funder Management (`/sponsorsessions`): the grids, every record tab, quick add, managers and co-mentors, and the traps of this package.

Claude Code loads this file only when a session reads or edits files in this
folder. The rules other packages depend on stay in the root `CLAUDE.md`, which
also points here. Moved word for word from the root file on 10-20-26, when it
outgrew Claude Code's size limit; edit it here from now on.

## Session Management — `/mentorsessions`, `/partnersessions`, `/sponsorsessions`

User-facing titles: **Client Management**, **Partner Management**, **Funder
Management**. Packages, routes, slugs and team gates are unchanged. "Funder" is
display wording only — the CRM entities stay `CSponsorProfile` etc.

**One configurable engine, three team-gated routes.** Managers review the
records they own and record meetings as **`CSession`** records — one entity with
the parent link swapped. The domains differ only by a per-domain
`sessions/config.py:DomainConfig`; the whole feature is one engine
(`sessions/service.py`), one router factory (`sessions/router.make_router`), and
one shared frontend that derives its domain from the first segment of its URL.

| slug | parent | owned-records link on the user's `CMentorProfile` | co-mentors |
|---|---|---|---|
| 1.14 | 11-20-26 02:20 | Claude (Claude Code) | The Feedback tab (feedback surveys, phases 8 and 9). |
| `mentorsessions` | `CEngagement` | `engagements1` (+ `engagements` for co-mentored) | yes |
| `partnersessions` | `CPartnerProfile` | `managedPartners` | no |
| `sponsorsessions` | `CSponsorProfile` | `managedSponsors` | no |

- **Managers are `CMentorProfile` records** — the one whose `assignedUser` is
  their login. `resolve_manager_profile` matches `assignedUser` **in Python,
  never a `where` on `assignedUserId`** (prod's field ACL forbids it). A record
  assigned to a *duplicate unlinked* profile is invisible here — a recurring
  data trap ([[crm-test-duplicate-mentor-profiles]],
  [[sessions-manager-profile-must-be-assigned]]). **The opposite fault — one
  login on SEVERAL profiles — resolves to the Active profile** (v0.280.0,
  `choose_manager_profile`; a mass Assigned Users edit on Lakeside put Jordan
  Mentor's login on three, and the grid read the first, an empty one). The
  grid's response then carries `profileChoice` and the page names every
  profile and the repair; the other callers get the same choice silently. **Under
  `MANAGER_PROFILE_STRICT`** (v0.305.0, off by default) several profiles
  resolve only to the one Active profile whose CBM email matches the
  login; otherwise None everywhere, and the grid's `profileChoice` carries
  `blocked: true` (`resolve_manager_profile_detail`).
- **Partner and Funder grids list ALL records** (`DomainConfig.list_all`), not
  just owned ones — the user's CRM ACL is the gate. This also means those
  domains never read `CMentorProfile` for the list, which is what fixed the
  sponsor-team 403.
- **Detail tabs**: Overview · Details · Sessions · Communications · Documents,
  plus Contributions (funder only), Referred Clients (partner only), and
  Analytics (when enabled). Each optional tab is gated by a `DomainConfig` field
  that controls **both the tab and the endpoint registration** — a router that
  doesn't own the feature never registers its routes.
- **The Overview notes editor follows the field's LIVE CRM type** (v0.252.0,
  `service.live_notes_type`): wysiwyg ⇒ the rich editor, text ⇒ the plain
  box. Funder Notes (`CSponsorProfile.description`) is wysiwyg on crm-test
  and production since 10-11-26 (one command per instance,
  `scripts/convert_notes_wysiwyg.sh`; Boston owed) —
  `csponsorprofile-description-wysiwyg-crm-handoff.md` (Doug 2026-10-11:
  "the funder notes should be wysiwyg").
- **Overview** is a facts rail + notes feed with drag splitters, an aggregated
  Company peek, a Next-session callout with a Start/Open button, and (partner +
  funder) a **Discussion pane** — an app-only, append-only, attributed comment
  stream in the `record_comment` Postgres table, **never written to the CRM or
  shown to the partner/funder**. Record notes edit in place from the Overview.
  Every scalar rail fact renders "—" when empty rather than vanishing (an empty
  slot that disappears reads as a missing feature).
- **Details** renders from live CRM metadata (editable scalars, humanized
  labels) in curated, packed, full-width group panels. Curated lists control
  what appears: `DETAILS_LAYOUTS`, `DETAILS_REMOVED_FIELDS`, and
  `_ENTITY_LINK_FIELDS` (belongsTo links render **only** if curated there — the
  metadata sweep covers scalars only). Permission-aware down to per-record
  ownership. The PUT is entity-allowlisted (`cfg.details_entities` + Contact,
  else 404).
- **A field's own help and rule come with the field** (12-13-26):
  `details._FIELD_HELP` puts one line under a field (UI-28), and
  `details._NOT_AFTER_TODAY` names the date fields that may not be after
  today — refused on the page at the click and by `save_details` before any
  write (a 400 in the message's own words). **Go To Market Date**
  (`CClientProfile.goToMarketDate`, Doug's ruling 12-13-26) is the first:
  placed beside Formation Date on the Client Business Profile form, shown on
  the card when filled, absent until the CRM has the field. It is not on the
  public intake form.
- **A contact's Birthday** (`Contact.cBirthday`, the field My Profile edits;
  Doug's ruling 12-13-26, no new field): a column of month and day in a
  record's own contacts list and a date box in the contact's form, in all
  three domains, because the Contact spec and form are one. **Never on the
  CBM contacts card**: `details._MEMBER_CONTACT_HIDDEN` takes it out of a
  member's section, whose birthday has one edit place, My Profile.
- **A Details save names a field the CRM dropped** (12-13-26): a role's field
  rule answers HTTP 200 and stores nothing, so `save_details` reads the
  written date, yes/no and list fields before and after its write
  (`_READ_BACK_TYPES`; text is tidied by the CRM and is not compared). A
  field still holding what it held before, when something else was sent, is
  left out of `saved`, listed in `dropped` and named in `warning`, which
  the page shows in place of "saved". Best-effort: a failed read never
  fails the save.
- **Re-assigning a record's manager happens on the Details tab**, through those
  curated link pickers — `CPartnerProfile.partnerManager` on the Partnership
  panel and `CSponsorProfile.cBMSponsorManager` on the Funding panel (v0.197.x).
  Each is the belongsTo behind the `manager_owned_link` reverse
  (`managedPartners` / `managedSponsors`), so it decides **whose** record this
  is — which is why it went unnoticed for so long that the grid displayed it and
  nothing could change it. Options are the mentor profiles the signed-in user
  can read; a forbidden list degrades the picker to read-only rather than
  breaking the tab, and a stored manager outside the list stays selected so a
  save can never silently drop them. **Mentor has no equivalent** — an
  engagement's mentor is re-assigned in Client Administration, deliberately
  (`DETAILS_LAYOUTS` keeps `mentorProfileName` read-only there).
- **The record's COMPANY is set on the Details tab too** (v0.198.0), the same
  way: `partnerCompany` / `sponsorCompany` as curated link pickers leading the
  Partnership and Funding panels, gated per domain by
  `DomainConfig.company_link_editable` (mentor has none — an engagement's
  company resolves through the client profile via `company_fallback`). These
  pickers also **create** the company, because a partner/funder the CRM holds no
  Account for cannot be repaired by picking: "+ New company" find-or-creates it
  (`details.create_company` → `service._find_or_create_company`, so a same-named
  company is reused and `cCompanyType` merged in), and the panel's **Save**
  writes the link — creating and linking stay separate so there is exactly one
  write path to the link. `POST /records/{id}/company` is **not** gated by
  `RECORD_QUICK_ADD`: it repairs records that already exist.
- **A company can carry MANY partner profiles.**
  `Account.cCompanyPartnerProfile` was `hasOne` until 2026-08-14, so linking a
  company to a second partner profile silently *moved* it off the first — that
  is how a live partner record lost its company to a duplicate entered nine
  hours later. Doug's ruling: a partnership is with a programme inside an
  organisation as often as with the organisation itself, so one company, many
  partner records. Recreated as many-to-one on prod 2026-08-14 and crm-test
  2026-08-15, verified in both; no application code was involved.
  **Funders followed on 2026-08-16** — `sponsorCompany` ↔
  `Account.cSponsorProfiles`, both environments, all links intact, proven by a
  two-funders-one-company test on crm-test.
- **Clients are the exception, and it is deliberate.** Doug's ruling
  (2026-08-16): **a client never has two client business profiles**, so
  `CClientProfile.linkedCompany` staying `hasOne` is *correct* — do not "fix" it
  to match partners and funders. The guard that makes the model safe lives in
  the app: `forms/client_intake/orchestrator._find_or_create_client_profile`
  find-or-creates the profile **matched on `linkedCompanyId`**, because an
  unconditional create silently moved the Account and contact off the existing
  hub (twice in production, 2026-07-17 and 2026-07-27). Verified clean
  2026-08-16: all 73 prod client profiles have a company and none share one.
- **Events (partner and funder, `sponsored_events_link`)** — the Events tab
  just before Communications (v0.239.0): every event linked to the record,
  with registered / attended / became-a-client counts and totals, all from
  `events/reporting.sponsor_rollup` so every screen agrees. "Became a
  client" is the programme's conversion rule scoped to one event, and never
  a separate "requested a mentor" count (Doug's ruling 2026-10-07). The
  endpoint feature-detects the reverse link and answers `available: false`
  with a reason on a CRM without it; an unreadable count renders "—", never 0.
  **The counts compute under the org-wide API key** after the user's own read
  of the parent record gates the tab — the Partner Manager and Sponsor Manager
  roles hold no event, registration or engagement access, and the numbers are
  aggregates (the directory-availability precedent).
- **Referred Clients shows every client the partner referred** (#150, Doug's
  ruling 150.2, 12-29-26; `service.list_referred_clients`). The person's own
  read of the partner is the gate, on every request; the list is then read
  under the org-wide key, as the Events tab is, so a manager sees clients
  they do not mentor. **Only the tab's own columns may leave the server**
  (`_referred_row`; a test holds the exact list): a field added there is shown
  to people who may not read the client. Seeing a client opens nothing: each
  row's `canOpen` is the person's own read of the engagement and their right
  to use Client Management, and a name that will not open says so when
  pressed. Sessions are those held (Completed, no Ambassador Contact),
  counted from `CSession`; one that cannot be counted reads "—". Both links
  are read a page at a time. Partner only: no engagement names a funder as its
  referrer. The partner's two figures in Analytics (*Clients referred*,
  *Referrals per month*) find the clients with the same function,
  `service.referred_engagements`, so they agree with the list (ruling 150.4;
  `analytics/CLAUDE.md`). That function has no gate of its own.
- **Who attended, by company** (v0.301.0,
  `prds/partner-attendance-report-plan.md`): the Events tab's *Who attended*
  panel, `events.reporting.sponsor_attendance` behind
  `/records/{id}/sponsoredevents/attendance` — attended only, the company at
  registration else now, names only when *Show names* is on; Copy and the CSV
  are built in the browser.
- **Grants (funder only, `grants_link`)** — the Grants tab: awards, their
  deliverables, and later their funder reports. The **grant is the hub**:
  `CContribution` rows become its payments and deliverables its obligations, and
  the two are **siblings under it, never a chain**. Client attribution lives on
  the grant (`fundedEngagements`), so a renewal starts clean. Deliverable
  progress math lives in ONE place (`service.deliverable_progress`) — a stored
  status always beats the arithmetic, and a Narrative deliverable has no
  percentage at all. Gated by `GRANTS_ENABLED` **and** CRM feature detection,
  which fails closed. Plan + rulings: `prds/grant-management-plan.md`.
- **Partner and Funder can be CREATED here** (`RECORD_QUICK_ADD`, off by
  default): the grid's "+ Add partner" / "+ Add funder" runs the same
  Account → Contact → profile sequence the public intake forms do, as the
  signed-in user. `DomainConfig.create_spec` gates both the button and the
  routes (mentor has none — engagements arrive through intake), and the spec is
  BOTH the form layout and the write whitelist. Same dedupe policy as intake:
  a same-named company / same-email contact is reused and null-filled, never
  duplicated; a reused company gains the type value merge-only. **A website,
  when entered, must agree with the match** (v0.237.0, Doug's ruling
  2026-10-07): a same-named company at a *different* web address is a
  different company, and the save is **refused with the existing company
  named** — never a second same-named Account, which would make every
  name-based match in the CRM ambiguous. Same rule on the Details tab's
  "+ New company" picker (shared function). **Since v0.254.0 the quick-add's
  Company is a picker** (every company under the org-wide key, website
  beside the name, "+ New company…" for the typed path): a chosen company's
  id rides as `companyId` and skips the match and the website rule — the
  way to make a company that is both a partner and a funder. **A name
  typed in the picker but never picked asks first** (v0.301.1, Doug's
  ruling 10-30-26, option C — the picker hid "+ New company…" once the
  typed text matched nothing): at Create, one exact match is used as if
  picked; otherwise the form gives way to "… isn't a company we know.
  Create it as a new company?" with the name editable and the near
  matches offered; two same-named companies are never guessed between. A
  record name still reading exactly as the misspelled company follows the
  correction (v0.301.2). **The email composer's new-contact row follows
  the same rule** (v0.302.0), asking in the row and checking the server
  for the typed name; **the company chosen there is the new contact's
  company** (v0.302.1 — `create_contact(company_id=…)`; it used to ride in
  the changes as `accountId`, where the field whitelist dropped it, so
  every such company was lost). The row's list holds every company the
  user can read up to 1,000 (v0.302.2), and both search lists open upward
  when there is no room below (v0.302.4). **A picked
  company with an empty contact block inherits the primary contact of its
  record in the other application** (Partner Management ↔ Funder
  Management; v0.257.0, Doug 2026-10-14): the newest such record naming
  one wins, read under the org key, contact stamped merge-only. Compared through
  `core/crm_upsert.website_key` (scheme, `www.`, case, trailing slash
  ignored; the path counts). No stored website ⇒ match and null-fill it.
  **The new contact is owned by its creator and the domain team** (v0.249.0,
  Doug's ruling 2026-10-09): `_create_quick_contact` stamps a NEW contact with
  `assignedUserId` + `assignedUsersIds` and `teamsIds`, exactly as the
  profile is. Without it EspoCRM refuses the create for a role whose
  Assignment Permission is *not-set* ("Assignment failure: assigned user or
  team not allowed" — the Sponsor Manager Role on both CRMs), and a
  team-read role could never see the contact it just made. The Partner
  Manager Role only passed because it is *all*/*all*; Partner Management and
  Funder Management share the function and must stay identical. **The company too** (v0.249.1):
  the match, the null-fill, the type merge, the team lookup and the create
  all run under the intake API client (a team-read user matching as
  themself created a duplicate per attempt; the Sponsor Manager Role has no
  Team read), a NEW company carries the creator and the team, and a REUSED
  company or contact GAINS them when missing (`_merge_owner_stamps`,
  merge-only, best-effort) — the contact's company link needs the user to
  read the company. Null-fills and creates still run as the user.
- **A new contact on the Contacts tab reuses a known email** (v0.264.2, the
  staff screens are bound like the public forms): matched under the intake API client, linked,
  null-filled as the user; a CBM member is refused. **Attaching an existing
  contact refuses a CBM member too** (v0.318.1, `_refuse_cbm_member`): the
  attach copies the record's company onto a contact that has none, and
  unlinking leaves it, so a mentor attached to a client engagement kept that
  client's company (production, 11-06-26, OPEN-ITEMS #77). Members go on the
  CBM contacts card.
- **A contact's form shows its details as four lists** (#136, task 4,
  `CONTACT_DETAILS`; `prds/136-contact-details-plan.md`, rulings CD1, CD3,
  CD5, CD7). Where the switch is on and the CRM has the Contact Detail
  record type, `build_details` marks each of the record's own contacts
  `contactDetails: true`, and the contact's form drops Email, Phone, the
  address block and Job title (`contactLayoutWithLists`) and shows Emails,
  Phones, Postal addresses and Companies under its boxes, drawn by the
  shared piece `frontend/shared/contact-details.js` (loaded by `app.js` only
  when a form needs it). Each row has its label, the word Primary, its start
  date and Other Actions ▾ (Correct, Replace, End, Make primary, Remove);
  each list has Add; ended entries sit apart under *No longer used*, with
  both dates. Off, or on a CRM without the record type, the form is
  today's, with task 1's *Other email addresses* where its switch is on.
  - **Every action goes through the engine, `core/contact_details.py`**,
    by `details.contact_list_action`; nothing in this package writes a
    Contact Detail record or a contact's built-in lists itself. The routes
    are `GET /contacts/{id}/details`, `POST` (Add), `PUT …/{entry}`
    (Correct), `POST …/{entry}/replace`, `/end`, `/primary`, `DELETE
    …/{entry}` (Remove) and `GET /contactcompanies` (the company picker).
    **One code path for the three applications: none of it reads the
    domain**, and `tests/test_contact_details_form.py` fails if Partner,
    Funder and Client Management ever answer differently.
  - **Each action is recorded at the router** with `action_log.log_action`
    on the Contact, old and new values as `{"from", "to"}` in
    `details["fields"]` (the engine's own), in all three applications, with
    no stream note; the one line names the action and the kind, never the
    value. The action words are `details.DETAIL_ACTIONS`.
  - **Remove is for staff administrators** (a CRM administrator's sign-in):
    the menu item is there for everyone (UI-8), and anyone else is told
    "Only a staff administrator can remove an entry…" by the page, and by
    the server with a 403 before anything is read.
  - **The labels offered are `details.DETAIL_LABELS`** (Doug's to change);
    a phone's are the CRM's own kinds of number. *Other* takes a typed
    label of up to 50 characters. A company has no label; its title serves.
  - **One pop-up at a time (UI-18)**: an action pressed inside the
    contact's Edit pop-up closes that pop-up first, keeping what was typed
    in it (`detailsDraftApply`), opens the action's own pop-up, and opens
    the Edit pop-up again when the action is over, at the list it came
    from. With `UI_SESSIONS` off the form is on the page and stays there.
    Without the shared pop-up (`UI_POPUPS` off) the lists use a pop-up of
    their own that keeps the same rules.
  - **The member sets the dates** (ruling CD12): each action's pop-up
    shows its date, set to today, in the shared date box (a date input,
    which `/shared/datefield.js` enhances): Started on Add and Replace,
    Ended on Replace and End; Correct can change either date of an entry,
    and an empty start date reads "Not known". An end date before its start
    date is refused under the field and by the engine in the same words
    (`contact_details.END_BEFORE_START`). **A start date after today, and
    either date of a Replace after today, is refused, drafted and not yet
    ruled**: the rule is one function in the engine (`_not_after_today`,
    one call, in `_check_dates`) and one on the page (`afterToday`). A
    date the member set is recorded as `{"from", "to"}` under *Start date*
    or *End date*. The routes take `startDate` and `endDate`; not sent, the
    date is today (or, on Correct, stays).
  - **A planned end** (ruling CD13): **End accepts an end date after
    today.** The entry stays current, and the primary if it is, until that
    day, and is ended from that day on; among the current entries it reads
    "Ends" with the date. "Current" has one definition,
    `contact_details.is_current` (no end date, or one after the engine's
    own date, `today_iso`, which is UTC); never test an end date for
    emptiness to decide it. End's date is checked by `_check_end_date`,
    which does not ask whether it is after today. The pop-up's box is *End
    date*; with a date after today the question "which becomes the
    primary?" is not asked. **End on an entry that already has a planned
    end** opens *Change the planned end*: another day changes it, the box
    emptied removes it (`endDate` sent as `""`, the engine's
    `cancel_planned`). Correct leaves a planned end as it is and says to
    use End. On the day, the nightly check takes the value out of the
    built-in fields and, where it was the primary, makes the longest-held
    remaining current entry the primary (`contact_details.successor`,
    drafted and not ruled; `core/contact_details_check.settle_planned`).
    The engine knows such an entry by a line it keeps in the entry's note,
    `PLANNED_NOTE`, which no page shows (`plain_note`). The action log's
    line is "Set … to end on …" or "Removed the planned end date of …",
    under the same action word, *Contact Detail Ended*.
  - **A company** is chosen by typing; a name never picked follows the
    rulings of 10-30-26 (`companyIntent` in the shared piece, kept
    identical to `qaddCompanyIntent` by a test): one exact match is used,
    two same-named companies are both offered, and a new name is created
    only on a second press, through `comms.service.resolve_company`.
  - **Not changed by task 4**: the new-contact form and the CBM contacts
    card keep their single fields (the nightly check adopts what they
    write).
  - Local copy: `scripts/dev/contact_details_form_preview.py`.
- **A record's contacts have a history** (#136, task 5, `CONTACT_DETAILS`;
  rulings CD10, CD11, CD12). Where the switch is on and the CRM has the
  Contact Detail record type, a contact's place on a partner, funder or
  client engagement is never removed: the record's own link stays, and
  Contact Detail says who is active and who is former.
  - **Every reader of a record's contacts calls `service.record_contacts`**
    (the engine's `record_contacts`, active unless former ones are asked
    for), never the record's own link: `get_detail` (the Overview, the
    composer's To list and a session's attendee choices, active only), the
    follow-up session's attendees, `set_primary_contact` (a former contact
    is refused) and `details.build_details` (with former contacts).
    `tests/test_record_contacts.py` fails on a new read of
    `cfg.parent_contacts_link` in `service.py`. Left on the link on
    purpose: the Events tab's read in `router.py` (the events a former
    contact attended are part of the record's history, and the link holds
    active and former alike) and `manager_access.py` (who may read a
    contact is not who is written to). Off, or where the entries cannot be
    read (logged), every linked contact is active, as before.
  - **The table.** `build_details` sends `recordContacts: true`, `today`,
    each active contact's `recordStartDate`, and `formerContacts` (each with
    `recordStartDate` and `recordEndDate`, latest ended first). The page
    draws the former contacts in a card of their own under the contacts
    card, *Former Client / Partner / Funder Contacts*, a grid on the grid
    standard (`gridFresh`, key `contacts.former`), with **Make active
    again** on each row. A former contact's address is plain text there,
    never a compose link: nothing is sent to a former contact.
  - **Remove is End on this record** (`POST
    /records/{id}/contacts/{contact}/end`, `details.end_record_contact`):
    the engine's `end_on_record`, which writes Contact Detail only. **No
    route unrelates a contact while the engine is active**: the old `DELETE
    /records/{id}/contacts/{contact}` ends the contact, dated today. **Make
    active again** is `POST …/start` (`start_record_contact`), a new entry;
    the earlier one stays with its two dates. Adding a contact (`+ Add`,
    existing or new) starts an entry too (`_start_entry`, best-effort), so
    a former contact added again is active again.
  - **The gate is the member's right to edit the record**
    (`details._may_edit_record`): Contact Detail is written under the
    organisation-wide key, so the CRM checks nothing of the member here. The
    member's own read of the record comes first, then their edit level from
    their own access table (*no* never; *own* an assigned user; *team* an
    assigned user or a shared team; a sign-in whose rights cannot be read is
    refused). Refused, the answer is 403 in words. Remove used to be an
    unrelate as the member, which needed the same right.
  - **The member sets the date** (CD12): one pop-up of the shared piece
    (`CBMContactDetails.recordContact`, used with `UI_SESSIONS` on or off)
    shows End date or Started, set to today. An end date before the start
    date, a start date before the day the person last ended on the record,
    and a start date after today are refused under the field and by the
    engine in the same words (`contact_details.END_BEFORE_START`,
    `START_BEFORE_LAST_END`, `START_AFTER_TODAY`).
  - **A planned end on a record** (ruling CD13): End on this record
    accepts an end date after today, and so does ending a company with its
    records. The person stays an active contact until that day: listed
    among the contacts with "Ends" and the date (`recordPlannedEnd`),
    offered by the composer, invited to sessions, sent surveys, and their
    mail filed with no date test. From that day they are a former contact,
    with nothing to write: the link stays and only the entry says who is
    former. With a date after today the record's primary contact is not
    asked about and not changed (`primaryKept`). End on this record on a
    contact who already has a planned end changes the day, or removes it
    when the box is emptied.
  - **The record's primary contact.** Ending the primary contact of a
    partner or funder asks who takes over when another active contact
    exists; that is written first, as the member
    (`service.set_primary_contact`), so a refusal there ends nobody. On a
    client engagement, whose primary contact the application cannot change,
    the record keeps naming them (`primaryKept`), and the pop-up says so.
    The primary link is never cleared.
  - **Ending a company on a contact asks about that company's records**
    (`GET /contacts/{id}/details/{entry}/records`,
    `details.company_records`): the records of that company on which the
    person is an active contact, from the contact's own record-contact
    entries, each record's company read under the organisation-wide key.
    Each has a tick, on by default; a record the member may not change is
    named with the reason and left; one the member cannot read is counted,
    never named. The ticked keys ride with the End as `endRecords`, and the
    server works the list out again before it ends anyone
    (`end_company_records`).
  - **Recorded at the router** with `action_log.log_action` on the record
    (*Record Contact Ended*, *Record Contact Made Active*), old and new
    values as `{"from", "to"}` under *Contact on this record*, plus *End
    date* or *Start date* when the member set it and *Primary contact* when
    it changed; in all three applications, with no stream note.
  - **Who a former contact is not.** Not offered by the composer or as an
    attendee (`get_detail`); not invited (`gcal._attendee_emails` leaves out
    the record's former contacts even where a session still lists one); not
    sent a feedback survey (`feedback/sending.py`, `feedback/flow.py`) or an
    evaluation link (`evaluation/sending.py` refuses in words when the
    primary contact is former). Mail filing by active contacts is task 7.
  - **Switch off**: Remove unlinks as before and there is no former card.
    A contact ended while the switch was on is still linked, so they show
    as a contact again until it is switched back on.
  - Local copy: `scripts/dev/record_contacts_preview.py`.
- **Client Management's add buttons say what they add** (v0.318.2–v0.318.3,
  Doug 11-11-26): *Add Client Contacts* (select existing or create new) and
  *Add Co-Mentors*, which opens the co-mentor picker directly. Partner and
  Funder Management keep "+ Add" (`addMenuEl`, keyed on `SLUG`).
- **Contacts tables are per-domain**: mentor shows Role chips and an Agreements
  badge; partner/funder show neither (every contact has the same relationship to
  CBM, and the consent bools are a client-intake concept) but offer **Make
  primary**.
- **First completed session activates the engagement** — a session saved
  Completed on an `Assigned`/`Assignment Dormant` engagement moves it to
  `Active`. The status guard *is* the "first session" rule. Best-effort.
- **Decline, Accept's sibling — Client Management only** (Doug's rulings D1
  to D9, 12-13-26; `core/assignment_declines.py`). `POST
  /records/{id}/decline` is registered wherever Accept is
  (`list_status_accept` on an engagement domain) and **offered only when the
  CRM has `CAssignmentDecline`** (`statusDecline` on `/session`; feature
  detected, no setting): then the grid's status cell shows the status as a
  word with **Accept** and **Decline** as two buttons, else today's single
  status button. Only the engagement's own mentor (the caller's manager
  profile is `mentorProfileId`) at Pending Acceptance; a co-mentor's press is
  refused in words. The reason is free text, required, at most 2,000
  characters, checked on the page and refused by the server in the same
  words. **Order: the decline record under the org-wide key, then the status
  as the mentor, then the value-free stream note and the action log** (old
  and new status and the reason, `{"from", "to"}`). **One record per press**:
  a press that finds this mentor's decline of the current assignment
  (declined at or after `engagementAssignedDate`) resumes it, and a lock per
  engagement covers two requests at once; a failed status write answers 502
  and the next press finishes it. **The mentor and the assigned users are
  never touched.** A declined engagement leaves its mentor's list and home
  page (`hide_declined` in `list_records`) until staff reassign it; the
  record page still opens by a direct link. **Reassign from Assignment
  Declined returns the engagement to Pending Acceptance** (ruling D10,
  12-14-26, `assignments/CLAUDE.md`), so the new mentor's list shows it
  with Accept and Decline, and a decline by the new mentor is a new record
  (the assignment stamp moved). With the record type present the
  Overview status picker refuses *Assignment Declined* and points to Decline,
  because a decline always carries its reason.
- **Session invitations, the engine** (#140, `prds/140-session-invitations-plan.md`, task 3; rulings SI5, SI6, SI8). Behind `SESSION_INVITATIONS` (off by default, read per request) **and** the seven invitation fields on `CSession` (`csession-invitation-fields-crm-handoff.md`): `service.get_session` decides it once, per read, and marks the session `invitationsEnabled` with its `invitation` state. **Switch off, or fewer than seven fields: `sessions/gcal.py` runs the code above its "Session invitations" banner, unchanged**, and `tests/test_session_invitations.py::test_switch_off_or_fields_absent_is_exactly_as_before` holds it answer for answer, request for request and read for read. **The session form's pop-ups** (task 5, v0.501.0 to v0.502.0, `sessions/frontend/app.js`): the page knows the switch from a saved session's `invitationsEnabled`, or for a new session from `POST …/sessions/invitation/preview` (404 = off); off, the "Create a calendar invite?" dialog runs unchanged. The pop-ups promise only what task 3's live tests saw (plan § *Results of the live tests*). **What a member sees and what an administrator switches on is written for people in `GCAL-GOOGLE-SETUP.md` § *Session invitations*, and the three settings in `SYSTEM-SETTINGS-SETUP.md` § 4 (task 7)**: a change to a button's or pop-up's words, to who is invited, or to the transcript choice changes that section in the same commit. **The guides promise two things the code must keep:** every change after the first goes out from the organizer's calendar, whoever saves; and "Do not transcribe this meeting" stops only Google's automatic transcription (`autoTranscriptionGeneration` OFF), so a participant may still start a transcript by hand and the retrieval job files it as any other.
  - **The organizer.** A new event belongs to the member saving, stored as `calendarOrganizerId`. Every later change, cancel and read of replies is made as **that member's mailbox**, whoever is signed in (`gcal._organizer`); a calendar client is built new for each save, because the retry's eight seconds are counted per client. A session with no stored organizer tries `assignedUserId`, then the member saving, asks each calendar for the event where both have a mailbox, and stores the one that holds it. An organizer with no chapter mailbox is named in words and the event is never moved. Another member's mailbox is read as the member first, then under the organization-wide key (a manager's role may not read that profile). **The action history records the member who made the change, never the organizer.**
  - **The state** is `invitationStatus` (Sent, Not invited, Not sent, Not notified), `invitationSentAt` and `invitationSentBy` (when and by whom it last became Sent or Not notified, or when a cancel sent the cancellation (v0.502.0)), `invitationNote` (the failure in words, cut to 255 characters with "…"), `invitationMessage` (the description as sent). Null and "" both read as no state. Written as the member, best-effort: a refused write is `calendar.stateError`, never a failed save. `meetingTranscribed` ("Yes", "No", blank = transcribed as before) is the transcript choice of ruling SI7 (task 6): the preview's `transcript.warn` names each invited chapter member who is not on the record when the meeting would be transcribed; the save's `meetingTranscribed` is stored, skips the switch-on for a Google Meet made then, and switches an existing one with `autoTranscriptionGeneration` OFF or ON (`core.gmeet.MeetClient.set_auto_transcription`); a switch Google refuses leaves the stored choice as it was.
  - **The three ways to save** ride with the save as `invitation`: `send`, `withoutNotifying` (the event is changed with Google's `sendUpdates=none`; Not notified), `withoutInviting` (no event; Not invited). With no event `withoutNotifying` means `withoutInviting`, and with an event `withoutInviting` means `withoutNotifying`. **With no choice sent the behaviour is the old one** (a relevant save creates or changes the event and Google emails everyone; `skipCalendar` reads as `withoutInviting`), with three differences: a session that is Not invited gets no event until `send` or the Send endpoint; a save that changed neither title, start, end, status, invitees nor message makes no calendar request; a session that is Not sent is tried again at every save. A cancel always tells the invitees.
  - **What counts as a change** is compared, not assumed: `update_session` reads the session before the save, drops a field sent with the value it had, and compares the attendee ids after the save with those before. The before-read happens only where the CRM has the fields.
  - **The message** is the event's description, plain text with line breaks: the save's `invitationMessage`, else for a new event the standard message, `gcal.standard_message` (the setting `SESSION_INVITATION_MESSAGE`; empty gives `gcal.BUILT_IN_MESSAGE`, ruling SI8's words). Placeholders `{{member}}`, `{{chapter}}` (`{{org}}` works too), `{{member_email}}`; in the setting the two characters `\n` start a line, because System Settings takes one line. The description no longer names the record. A change to an event sends a description only when the save carried a message, so an event made before the feature keeps its own. A hand-typed meeting link keeps its "Join:" line.
  - **Who is invited** is `gcal._classify`, which must give the addresses `gcal._attendee_emails` gives (a test holds them together): a chapter member at the chapter address only, a former contact never, the organizer never. It also says why each other person is not invited.
  - **Endpoints**, each 404 while the switch is off: `POST /sessions/invitation/preview` (what a save would send; asks Google nothing), `GET /sessions/{id}/invitation` (the state and each invitee's answer, read as the organizer: Accepted, Declined, Maybe, No answer yet; a calendar that cannot be read gives `repliesRead: false` and no error), `POST /sessions/{id}/invitation/send` (Send invitation, Send again, Send update; answers as a save does). The two reads record nothing.
  - **Recorded at the router** by `_log_invitation` with `action_log.record_action`, once per `calendar.action` (`gcal.ACTION_WORDS`): sent, update sent, saved without notifying, saved without inviting, cancelled, not sent (outcome Failure, once per failure, not once per save that meets it again), old and new values under `details["fields"]` as `{"from", "to"}`.
  - **Every failure is in words** (`core.gcalendar.failure_in_words`) in the answer and in the stored state: `calendar.reason`, `calendar.passing` (waiting may cure it), `calendar.failed` (`create`, `invite`, `update`, `cancel`, `organizer`, `other`), and for the old page `calendar.error` or `calendar.inviteError`. A follow-up session's state is `followUp.invitation`.
- **A session tied to an entry already in the member's Google Calendar** (#178, `prds/178-calendar-meetings-without-a-session-plan.md`, task 1; ruling CW3). Behind `CALENDAR_REMINDERS`, which does nothing unless every setting in `service.CALENDAR_TIE_NEEDS` is on (`service.calendar_tie_on`, read per request).
  - **The describe endpoint** is `GET /records/{id}/calendarentry/{entry}` (`gcal.describe_entry`): the title, times, link and guests of one entry, and the Contacts to tick. It reads only the signed-in member's own calendar; nothing in the request names a mailbox. 404 while off.
  - **The save** carries `calendarEntryId` on a create. The entry is read again before anything is written, and the session is created with `googleCalendarEventId` and `calendarOrganizerId` in place and `invitationStatus` blank. Google is asked to change and send nothing, whatever `invitation` says. A refusal is a 409 whose `detail` is `{"calendarEntry": code, "message"}`: `gone`, `tied`, `allDay`, `repeating`, `unreadable`.
  - **A tied entry the member organizes** is from then on an ordinary event: a change patches it and a cancel deletes it.
  - **An entry another person organizes is never patched or deleted** (`gcal._others_entry`). It is marked in `calendarOrganizerId` as `other:` and the user id of the member who tied it, so the rule holds with `CALENDAR_REMINDERS` off and when Google does not answer. Read that field through `service.calendar_owner` and `service.is_others_entry`, never raw. The save's `calendar.notice` says whom to ask; a cancelled session keeps the entry's id. With `SESSION_INVITATIONS` off the older path (`gcal._sync`) keeps the same rule by one read of `calendarOrganizerId` (`gcal._others_entry_unmarked`), made only for a session that already holds an event id whose event is about to be changed; a session with no event id reads nothing more.
  - **The form** opens from `/<application>/record/<id>?tab=sessions&fromCalendar=<entry id>` (`openFromCalendar` in `app.js`), once: the parameter leaves the address as it is used. Off (404): the Sessions tab as before. While the form is tied (`calendarEntry`), no invitation is offered, one line of help under the title says so and names what the entry keeps when the member changes the title, date, time or length, and the draft has a key of its own. A refusal at the save asks **Save an ordinary session** or **Cancel** in the form's foot; the ordinary save then goes through the Send invitation pop-up. `api()` keeps an object `detail` on the error as `err.detail`; the message is unchanged.
  - **Send update says what it replaces** in a tied entry never updated from here (`gcal._say_replaced`, preview key `tied`: event id, stored organizer, blank `invitationStatus`): its title, its time and length where they are not the session's, and each guest who will not be on it. `kind` follows the form alone, so a save of the notes opens nothing. The session's Invitation section offers **Send update** for such a session, and names no organizer for another person's entry (`othersEntry`).
  - Local copy: `scripts/dev/calendar_entry_preview.py`; browser tests `tests/test_calendar_entry_form.py`.
  - **Never log an entry's title or a guest's address**; `core.gcalendar.list_meetings` and `get_meeting` return both. `list_events`, the time picker's read, asks for neither.
- **Outside invitees** (#140, task 4; rulings SI2, SI3, SI4). A person invited to ONE session who is not a contact of the record. Behind `SESSION_INVITATIONS`, one code path for the three applications.
  - **An outside invitee is a Contact linked to the session by the attendee relationship and to nothing else.** "Outside" is worked out on each read, never stored: an attendee who is neither a contact of the record (active or former) nor one of its members (`service.record_people`, `service.attendee_kind`). Never link one to the record, and never stamp, team or sign-in anything for an invitee: an invitation gives no access, to a chapter member either (SI3). Tests hold it.
  - **Find or make is `sessions/outside_invitees.py`**, reached by `POST /records/{id}/outside-invitees` (404 with the switch off). First name, last name and email address are all required (`REQUIRED`). `mode` is `find` (reads only), `add` (uses the Contact found; makes nothing) or `create` (uses the Contact found, else makes one). The lookup runs under the organization-wide key through `core.contact_details.find_person`, after the member's own read of the record, and asks the mentor profiles first for an address on the chapter's own mail domain (a member's chapter address is on the profile, not the Contact). A match is reused and never changed: no overwrite and no fill.
  - **A new Contact** is created as the member with the short form's values, stamped with its creator and, for a partner or funder, the domain's team (`service._owner_stamps`, `service._quick_add_team_ids`). It gets no lead, no Lead Source and no contact type. A refused create is not retried under another account.
  - **The record's managers are merged onto the Contact** so a role that reads Contacts at *own* can read it back: `manager_access.grant_outside_invitees`, under the organization-wide key, assigned users only, merge-only, not behind `MANAGER_OWN_ACCESS`. It runs when the endpoint adds a person, and from `service.reveal_attendees` on every read and save of a partner or funder session, which merges the managers onto any attendee the member cannot see (one extra read; a write only when someone is hidden). Without it a co-manager's save would take a person they could not read off the Google event. A manager who leaves the record keeps the stamp on an outside invitee's Contact: the revoke does not visit it.
  - **The session's read marks each attendee** (`service.mark_attendees`, called at the router; only where invitations are present): `kind` (`contact`, `member`, `outside`), `former`, `chapterMember`, `chapterEmail`, and the session's `outsideInvitees`. With the switch off a row is exactly as before; with it on, a Contact typed as one of the chapter's own people also carries `memberContact: true`.
  - **Later saves:** `_sync_attendees` makes the attendees exactly what the save lists, so a save that lists an outside invitee keeps them and one that omits them unlinks them from that session only. A follow-up session takes the record's contacts and members, never an outside invitee.
  - **A chapter member is invited at the chapter email address, on the record or not** (`service.cbm_member_email_map(attendees=…)`, `service.chapter_member_emails`): a Contact typed Mentor, Member or Administrator, at the `cbmEmail` of the mentor profile that names it; one with no chapter address is reported and not invited, never invited at a personal address. The mentor profiles are read only when an attendee needs them. **This rule is held behind `SESSION_INVITATIONS` pending Doug's ruling (12-16-26):** with the switch off a member who is not on the record is invited exactly as at v0.493.0, at the address on the Contact, and no mentor profile is read for it. The one condition is `service.chapter_address_for_every_member`, which returns `invitations_switch_on()`; returning `True` applies the rule on every system. The record's own members, the member saving and the organizer are invited at the chapter address on every system, as before.
- **Closing a session with a future "Next session" date books the follow-up**
  automatically (Scheduled, 1h, contacts invited). The grid's Next Session
  column derives **only from real sessions** — the stored
  `CEngagement.nextSessionDateTime` is deliberately discarded because staff can
  hand-edit it in the CRM and a stale value showed as a ghost session.
- **`touch_last_contact`** advances `CEngagement.lastContactDate` /
  `lastContacted` (advance-only, never backward or future) on a recorded session
  and an outbound email from the record.
- **What counts as contact (`CONTACT_DATE_RULES`, off by default; #164, ruling
  DR18).** On: a session created moves the date to today, whatever day it is
  for; a session saved as Completed moves it to the day it was held; any other
  status moves nothing, on a create too, and an Ambassador Contact never does.
  `service.session_contact_date` is the one place that decides. A partner's or
  funder's date is then the chapter's day, not the UTC day. Email sent from
  Gmail counts too: `comms/CLAUDE.md`, *Email and the last contact date*. Off:
  any save of a session dated in the past moves the date, whatever its status.
- **A Scheduled session whose start has passed is asked about before it is
  saved** (#167, `pastStartToAsk` and `askPastStart` in `app.js`): "This date
  is in the past: Jan 4, 2026. Is that right?", with **Save with this date**
  and **Change the date**, in all three applications. A question, never a
  refusal. Asked when the session is new, or when its start or status changed
  in this edit; an old Scheduled session saved for its notes is not. It is the
  first question of `saveSession`, before the calendar, invitation and
  follow-up ones; the start agreed to is kept in `pastStartAgreed` until the
  editor opens again, so nobody is asked twice about one date. A new question
  in `saveSession` goes after it.
- **Editor**: `SESSION_FIELDS` is layout + whitelist. `duration` is EspoCRM's
  *virtual* type — the frontend translates the Duration select into a recomputed
  `dateEnd`. The time picker **shades slots that conflict** with the user's own
  Google calendar (advisory only — a shaded slot stays selectable).
- **The partner's Details tab carries its client intake link** (v0.255.0):
  a card under the summary strip with the `?partner=<id>` address and a
  Copy button, gated by `DomainConfig.intake_link_form` (partner only) and
  derived in the router from `APP_BASE_URL`, else the request's origin.
  What the link produces shows on the Referred Clients tab. Rule in the
  five-forms section above.
- **Additional managers on partner and funder records** (v0.251.0, Doug's
  requirement 2026-10-11, Partner Management and Funder Management alike): the co-mentor model —
  `CPartnerProfile.additionalManagers` / `CSponsorProfile.additionalManagers`
  (many-to-many to `CMentorProfile`, reverses `comanagedPartners` /
  `comanagedSponsors`), **feature-detected** per request
  (`service.comanager_link_available`) so a CRM without the build shows
  nothing. Same routes, same CBM-contacts card, same picker; off the
  engagement the add is the link plus a history note — no stamps, no
  session backfill. The email scope reads every domain's second reverse
  link (a 404 is skipped at debug); Drive grants entitle them; My Email
  already did. Plan `scripts/plans/additional-managers.json`; handoff
  `cpartner-csponsor-additional-managers-crm-handoff.md`. The links exist
  on crm-test and production (10-11/12-26, both passed as non-admins);
  Boston owed with its next release. **"Make primary" on a CBM row**
  (v0.253.0, Doug's ruling 2026-10-12): `service.promote_comanager` writes
  the manager link first as the user, moves the new manager out of
  `additionalManagers`, and **keeps the former manager as an additional
  manager** (non-destructive, one click undoes it); partner and funder
  only — the engagement's mentor is Client Administration's.
- **The Overview status picker is on every domain** (v0.272.0, Doug
  10-21-26: "in exactly the same manner as the client engagement page"):
  `status_edit_attr` is `engagementStatus` / `partnershipStatus` /
  `funderStatus`; the badge's ▾ menu lists the CRM's live options and the
  pick is written as the user with a stream note (`service.set_status`).
  The funder status (ruling 67) is a field a CRM may not have yet:
  `detail_optional_select` and `list_optional_select` ask for it only when
  live metadata has it, and its Overview fact is left out until then.
- **A closing engagement gains its close date** (ruling 70, v0.273.0):
  `core/engagement_close.stamp_close_date` writes today into an EMPTY
  `CEngagement.closeDate` when the status moves into Completed, Inactive or
  Abandoned — from `service.set_status`, `details.save_details` and
  Client Administration's `update_engagement`; a date typed in the same save
  wins. It reads the field's Read-only flag first: the field WAS Read-only on
  crm-test and production (every write dropped), cleared on crm-test 10-22-26,
  production and Boston owed (`cengagement-close-date-crm-handoff.md`).
- **Co-mentor visibility** requires two things, both in the app: reading the
  `engagements` reverse link *and* stamping the co-mentor's User into the
  engagement's `assignedUsers` (Mentor Role reads CEngagement at "own", which
  with `assignedUser` disabled means `assignedUsers` membership). `add_comentor`
  also stamps the client records and backfills existing sessions;
  `remove_comentor` un-stamps symmetrically unless the user is shared.
  A session the acting mentor may not edit cannot be stamped by the add: the
  answer's `warning` says how many were missed, the history note gives the
  same count, and the nightly repair shares them (`assignments/CLAUDE.md`,
  #176).
- **New sessions are owner-stamped** so a read-own role can see its own create —
  without this the create itself 403s, because EspoCRM ACL-checks the read-back.

Watch for these when touching this package:

- **`sessionAttendees` and `additionalMentors` are RELATIONSHIPS, not fields** —
  read via `list_related`, write via relate/unrelate. Reading `<field>Ids` always
  returns empty and setting it on an update is silently ignored
  ([[espo-custom-linkmultiple-is-a-relationship]]). `unrelate` sends the id in
  the DELETE **body**; the path-suffix form 404s.
- **Relate/unrelate checks BOTH sides** — adding a co-mentor needs edit on the
  *other* mentor's profile. `_link_or_escalate` runs as the user first and only
  escalates a `noAccessToForeignRecord` denial to the admin account
  ([[espo-link-checks-both-sides]]). **Attendee linking goes through the same
  helper** (v0.258.6): `_sync_attendees` and the create-path relate loop
  escalate a foreign-contact 403 exactly as co-mentor linking does — a mentor
  recording an attendee assigned to someone else used to hit the warning
  "N attendee change(s) could not be applied" (Greg Malkin, prod 2026-10-15).
  The warning now fires only when no admin is configured or the admin fallback
  also fails.
- **Enum drift is handled in two layers**: the frontend sends only changed
  fields, and `_sanitize_enum_payload` drops values outside the live options
  before the CRM call (fails open).
- Required fields come from CRM metadata, not hard-coding.
- The `CSession` **name formula must be keep-if-present**
  (`ifThen(name == null || name == '', …)`) or it clobbers the supplied title.
- **One record, one tab** — records open in a stable per-record window and a
  `BroadcastChannel` elects one owner tab ([[single-tab-record-guard]]).
- **Every grid is the shared grid under the one shared toolbar** (the grid
  standard, `UI-STANDARDS.md` UI-31, rulings GS1 to GS11; `tests/test_grid_sessions.py`).
  One block in `app.js`, "the grids' toolbars and filters", declares every
  grid with `declareGrid(id, {key, repaint, sort, bar})`: its memory key
  (kept per application, by `SLUG`), its noun, its filters, its own buttons
  and its own choices. A grid is enhanced the first time it is used
  (`fitGrid(id)`), so a page never asks for the memory of a grid it does not
  show. A painter orders its rows with `gridOrder(id, rows, sortVal)` (a
  blank sorts last), keeps the rows `gridTest(id, row)` passes, draws them
  and ends with `gridDrawn(id, total)`, which writes the count, runs the
  search over the rows as drawn and shows the grid or its one line.
  `gridWait(id)` is for a load in progress or failed (the toolbar and its
  buttons stay); `gridOff(id)` is for a feature the CRM or the chapter does
  not have (nothing shows); `gridEmpty(id, text)` changes the one line.
  **Never write a filter control, a search box, a count, a Clear, a
  drop-down or an empty line for a grid here; declare it.** The page has one
  version of every grid, whatever `UI_SESSIONS` and `UI_GRIDS` say.
  - **The record list** declares Status (several values, its choices the
    statuses the list holds) and Mail (All or Unread only, offered only
    while a record has unread mail), with a search. Refresh and the add
    button ride in the toolbar.
  - **Manager: My partners / My funders** (#154, Doug 12-22-26) is the
    record list's third filter, in Partner and Funder Management only
    (`DomainConfig.list_mine_label`; Client Management has none and reads
    nothing for it). It keeps the rows the server marks `mine`: the record's
    manager, compared on the row, or one of its additional managers, from
    ONE read of the profile's `comanaged…` link. `service.managed_by_me`
    resolves the person by `resolve_manager_profile_detail`, under the
    organisation-wide key because a funder role may not read
    `CMentorProfile`; it runs beside `list_records` in the route, never
    inside it (the home page calls `list_records` too), never raises and
    waits at most `MINE_WAIT_SECONDS`. `mineState` says how it was answered,
    and the page's `mineNone` says why the list is empty: manages none, no
    member profile, several profiles, or the CRM did not answer. Never let
    a failed read look like "manages none".
  - **Referred clients** declares Status and a search; **a client's Events**
    a search. Every other grid has no filter: the count and Options ▾.
  - **Documents: Include archived** and **Who attended: Show names** are
    items of Options ▾ (GS7), ticked while on (`docArchived`, `attNames`).
  - A table built afresh at each paint (a record's contacts, a session's
    attendees) takes the toolbar through `gridFresh`. The Contacts tables
    never sort (their edit row follows the contact). The record list's
    heading is rebuilt only when the domain's columns change.
  - The Feedback tab's answers are a grid of `frontend/shared/feedback.js`,
    with the count and Options ▾ on every host.
- **The History tab — Partner and Funder Management only** (v0.312.0,
  mentor login integrity step 5b, `RECORD_HISTORY_TAB`):
  `DomainConfig.history_tab` adds it last in the tab bar, and
  `GET /records/{id}/history` **answers 404 for the mentor domain on the
  server** — this factory serves Client Management too, and mentors never
  get a History tab (Q5.3). Partner and Funder Management record every
  Details save (profile, company, contact — each on the record saved), the
  status picker and the primary contact with old and new values in
  `CActionLog` (ruling Q5.4) — the Details save in `CActionLog` only, with
  no stream note (it posted none before, v0.313.2); the status picker does
  so in all three domains. **Client Management's Details save is not recorded** (open item
  66 asks Doug). **A contribution, grant or deliverable save is recorded on
  the funder's record** with old and new values (#153; `_log_money` in
  `router.py`), never on the contribution itself, so the funder's History tab
  shows it.
- **The Evaluations tab — Client Management only** (v0.328.0, Business
  Evaluation phase 2, `BUSINESS_EVALUATION`): `DomainConfig.evaluations_tab`
  puts it right after Sessions and registers `/records/{id}/evaluations…`;
  every route answers 404 while the switch is off. The logic is in
  `evaluation/sending.py`; detail in `evaluation/CLAUDE.md`. The tab
  refetches on every visit. Since v0.332.0 (phase 3) the row's dialog shows the draft
  report above the answers, fills 90% of the window, and carries **Retry
  draft report** (`POST …/evaluations/{record}/retry`, action-logged). **A
  record page opens on the tab `?tab=<key>` names** when the record has it
  (the draft-ready email links `?tab=evaluations`). **Since v0.336.0
  (phase 4)** a row with a draft opens the review screen (the editor, then
  the draft, answers and business profile on side tabs; Save report and
  Approve), and each round's line carries **Schedule review session**; a
  new session made from it is linked after `saveSession` creates it.
  **Since v0.338.0 (phase 5)** the review screen carries **Release to
  client** (the Release dialog, `evlRelease`), a released report shows
  read-only, and the tab lists the engagement's **Action items** under the
  rounds, status changed in the row (shared grid `evlItemsTable`). The
  release email opens in the composer with the PDF attached
  (`pre.documents`).
- **The Feedback tab — Client Management only** (feedback surveys, phases 8
  and 9, `FEEDBACK_SURVEYS`): `DomainConfig.feedback_tab` puts it right after
  Evaluations and registers `/records/{id}/feedback…`; 404 while the switch
  is off. Reads run as the mentor (the CRM shows only responses stamped with
  them), and the tab shows no figures. **Send feedback survey** opens one
  pop-up that shows the recipient, the questions and the email before
  anything is created, and sends from the mentor's own mailbox through
  `comms.service.send_message`; it never opens the composer (rulings FS1 to
  FS7, 12-14-26, `prds/feedback-send-plan.md`). The tab lists every survey
  sent, with **Send a reminder** and **Cancel the survey**; `?response=<id>`
  on a record link opens that answer (the home page's Reminders row). Drawn
  by `frontend/shared/feedback.js`; detail in `feedback/CLAUDE.md`.

- **The Resources tab — Client Management only** (#158, task 8):
  `DomainConfig.resources_tab` puts it after Feedback and registers
  `/records/{id}/resourcelinks…`; 404 unless `resources.client.offered`
  (`RESOURCES` and `RESOURCES_CLIENT_LINKS` on, and the central system
  offering Resources). *Send resources link* emails the client's own link
  from the mentor's mailbox, *Switch off link* stops it, and a grid lists
  what the client opened. Every route reads the engagement as the mentor
  first, and a link is switched off only through its own engagement. Both
  actions are recorded with old and new values. The logic is
  `resources/client_link.py`, the page `/resources/links.js`; detail in
  `resources/CLAUDE.md`.
- **The UI standards conversion** (`UI_SESSIONS`, v0.435.0, off by default):
  every converted path in `app.js` is guarded by `uiOn()`, so the switch off
  keeps today's page. `notice()` routes failures to `CBMDialog.message` and
  successes to the pressed button. **A message about a window that is open
  goes in that window's own foot** (#168): its line (`sx__footnote`) sits in
  the row of the window's buttons, and `notice()` shows it there. A
  `CBMDialog.message` raised while an `.sx__modal` is open is drawn behind
  it, so a new window gets its own line in its foot, one for the whole
  window; the two-click confirmations take
  `uiConfirm`; `buildDetailTabs` orders tabs by `UI_TAB_ORDER`: Overview
  first, its own tab, and the record opens on it; Details second, the page
  for editing (Doug, 12-11-26, UI-36). The Overview's facts keep their
  compact label-beside-value rows, a recorded exception to UI-24 (Doug,
  12-11-26), in `styles.css` under `[data-dpanel="overview"]`; `uiSectionEdit` moves a Details
  section's edit form into the shared pop-up (`onCloseRequest` routes Cancel
  through the form's own discard). The page's own `.sx__modal` pop-ups are
  made to keep UI-18 by `ui-sessions.js`, loaded after `app.js`. Contact rows
  act in pop-ups (v0.437.0): Edit opens `uiRowEdit`, Make primary and Remove
  sit in `uiOtherActions` and ask first, + Add's panels open through
  `uiAddSync`; no row button is greyed out (`uiRowBusy` says "Still saving…").
  `uiTabsMore` and `uiTabsFit` put only the tabs that would wrap
  under More ▾ (v0.438.1, by width). The record list's filters are no longer
  part of this switch: every grid is on the shared toolbar (above).

- **The contact cadence** (#164): `meetingCadence` on a client, `partnerContactCadence` on a partner, `funderContactCadence` on a funder, the last read and shown only where the CRM has it (Details, the Overview, the funder pop-up). `DomainConfig.contact_cadence_attr` names it for partners and funders. The home page's contact Reminders are worked out from it (`portal/CLAUDE.md`, *Reminders by rules*); the days each word stands for are in `portal/reminder_rules.py`.

## Calendar and transcripts (moved from the root `CLAUDE.md`, 12-18-26)

The invitation rules under `SESSION_INVITATIONS` are above; these two bullets are the base behaviour.

- **Google Calendar** (`GCAL_EVENTS`, web component; live on both envs): saving
  a **Scheduled** session reconciles an event on the manager's own calendar.
  Scheduled + no event → create (with a Meet conference only when
  `videoMeetingLink` is blank); a change → patch; Cancelled → cancel;
  Completed/No Show → skipped. **Past-dated starts never create a NEW event**
  (>5 min in the past), though an existing event still patches. Best-effort
  throughout — the save response carries `calendar:{ok,…}`.
- **Transcripts** ride an **ordered source list** in `sessions/transcripts.py` —
  Fathom first, Meet-native fallback. Fathom correlates on normalized
  `meeting_url` within a ±36h window, preferring invitee overlap for reused
  personal rooms. Action items route to `nextSteps` when empty, else into
  `sessionAiSummary`; human content is never overwritten. Fathom API contract
  quirks: [[fathom-api-contract]].

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.50 | 01-01-27 12:26 | Claude (Claude Code, helper 176-first-week-findings) | Adding a co-mentor says which sessions could not be shared; the nightly repair shares them (#176). Written 12-29-26, numbered here at release 0.529.0. |
| 1.49 | 12-31-26 13:50 | Claude (Claude Code, helper 178) | The session form opened from a calendar entry, and what Send update replaces (#178, task 2). |
| 1.48 | 12-31-26 13:36 | Claude (Claude Code, helper 178) | A session tied to an entry already in Google Calendar (#178, task 1). |
| 1.47 | 12-31-26 13:44 | Claude (Claude Code, helper 150-sitting-faults) | `referred_engagements`: one way of finding a partner's clients, shared with the two Analytics figures (#150, ruling 150.4). |
| 1.46 | 12-29-26 15:16 | Claude (Claude Code, helper 150-sitting-faults) | Referred Clients shows every client the partner referred, gated by the person's own read of the partner (#150, ruling 150.2). |
| 1.45 | 12-24-26 01:02 | Claude (Claude Code, helper 158-client-link) | The Resources tab (#158, task 8). |
| 1.44 | 12-23-26 06:42 | Claude (Claude Code, helper 168-window-messages) | A window's message is in its own foot (#168). |
| 1.43 | 12-23-26 01:55 | Claude (Claude Code, helper 167-past-session-dates) | The question before a Scheduled session is saved with a past start (#167). |
| 1.42 | 12-23-26 00:25 | Claude (Claude Code, helper 164-home) | The contact cadence, and the funder's (#164, task 5). |
| 1.41 | 12-23-26 00:08 | Claude (Claude Code, helper 164-contact-date) | What counts as contact, behind `CONTACT_DATE_RULES` (#164, ruling DR18). |
| 1.40 | 12-22-26 13:33 | Claude (Claude Code, helper 153-faults) | Contribution, grant and deliverable saves are in the funder's action history (#153). |
| 1.39 | 12-22-26 13:09 | Claude (Claude Code, helper 154-my-partners) | The record list's Manager filter, My partners and My funders (#154). |
| 1.38 | 12-18-26 01:15 | Claude (Claude Code, helper 133) | Section *Calendar and transcripts* moved word for word from the root `CLAUDE.md` (Google Calendar and transcripts bullets); the root keeps a pointer and the `cbmEmail` and Zoom rules. Doug's brief for topic 133 (12-18-26): the root file was 81,496 characters, over its 80,000 limit. |
| 1.37 | 12-17-26 17:48 | Claude (Claude Code) | Session invitations, final (#140, task 7): the pop-ups' entry no longer reads as work to come; it points to the guides (`GCAL-GOOGLE-SETUP.md`, `SYSTEM-SETTINGS-SETUP.md`), which change with any change to the words, and names the two promises the guides make. |
| 1.36 | 12-17-26 17:39 | Claude (Claude Code) | The transcript choice for an outside chapter member (#140, task 6, v0.503.0). |
| 1.35 | 12-17-26 16:40 | Claude (Claude Code) | A cancel records when and by whom (#140, v0.502.0). |
| 1.34 | 12-17-26 15:30 | Claude (Claude Code) | Session invitations: the pop-ups are task 5 (#140, v0.501.0). |
| 1.33 | 12-16-26 01:56 | Claude (Claude Code) | The chapter-address rule for a member who is not on the record is held behind `SESSION_INVITATIONS` pending Doug's ruling (#140, task 4). |
| 1.32 | 12-16-26 01:51 | Claude (Claude Code) | Outside invitees (#140, task 4): the find or make and its endpoint, what the Contact is linked to, the merge of the record's managers, the attendee marks, and the chapter-address rule for a member who is not on the record. |
| 1.31 | 12-16-26 01:29 | Claude (Claude Code) | Session invitations, the engine (#140, task 3): the organizer, the stored state, the three ways to save, the message, the three endpoints, the action history, and what switch off does. |
| 1.30 | 12-15-26 15:26 | Claude (Claude Code) | A planned end: End, and End on this record, accept an end date after today; what "current" means; changing and removing a planned end (ruling CD13, #136). Written on its branch; renumber at the merge if 1.30 is taken. |
| 1.29 | 12-15-26 03:12 | Claude (Claude Code) | A record's contacts have a history: End on this record, former contacts apart, Make active again, and ending a company asks about that company's records (#136, task 5). Written on its branch; renumber at the merge if 1.29 is taken. |
| 1.28 | 12-15-26 02:42 | Claude (Claude Code) | The member sets an entry's start and end dates (ruling CD12, #136). |
| 1.27 | 12-15-26 02:06 | Claude (Claude Code) | A contact's form shows its emails, phones, postal addresses and companies as four lists with their actions (#136, task 4). Written on its branch; renumber at the merge if 1.27 is taken. |
| 1.26 | 12-14-26 21:25 | Claude (Claude Code) | Every grid on the shared toolbar and filter panel (the grid standard, rulings GS1 to GS11, #129). Written on its branch; renumber at the merge if 1.26 is taken. |
| 1.25 | 12-14-26 02:45 | Claude (Claude Code) | The Feedback tab's send rebuilt: one pop-up, no composer, the list of surveys sent, no figures (rulings FS1 to FS7). |
| 1.24 | 12-14-26 00:29 | Claude (Claude Code) | Reassign from Assignment Declined restarts the acceptance flow (ruling D10). |
| 1.23 | 12-14-26 00:24 | Claude (Claude Code) | Decline an assignment, with a reason (rulings D1 to D9). |
| 1.22 | 12-14-26 00:05 | Claude (Claude Code) | Go To Market Date, a contact's Birthday, and a Details save that names a field the CRM dropped (Doug's rulings 12-13-26). |
| 1.21 | 12-13-26 01:19 | Claude (Claude Code) | The record list's filters without chips (v0.453.0, UI-31 revision 0.34). |
| 1.20 | 12-11-26 23:46 | Claude (Claude Code) | The record list follows UI-31 under UI_SESSIONS (v0.441.0). |
| 1.19 | 12-11-26 20:21 | Claude (Claude Code) | More ▾ past eight tabs under UI_SESSIONS (v0.438.0). |
| 1.18 | 12-11-26 18:52 | Claude (Claude Code) | Contact rows act in pop-ups under UI_SESSIONS (v0.437.0). |
| 1.17 | 12-11-26 15:49 | Claude (Claude Code) | The Overview's compact facts kept, an exception to UI-24 (Doug, 12-11-26, v0.436.2). |
| 1.16 | 12-11-26 15:16 | Claude (Claude Code) | UI_SESSIONS: Overview is its own first tab again and the record opens on it; Details is second, for editing (Doug, 12-11-26, v0.436.1). |
| 1.15 | 12-11-26 01:10 | Claude (Claude Code) | The UI standards conversion behind UI_SESSIONS (v0.435.0). |
| 1.13 | 11-15-26 23:20 | Claude (Claude Code) | Release to client and the action items on the Evaluations tab (v0.338.0). |
| 1.12 | 11-15-26 12:20 | Claude (Claude Code) | The Evaluations tab's review screen and review session (v0.336.0). |
| 1.11 | 11-14-26 13:35 | Claude (Claude Code) | The Evaluations tab's draft, Retry and `?tab=` (v0.332.0). |
| 1.10 | 11-13-26 13:55 | Claude (Claude Code) | The Evaluations tab (v0.328.0). |
| 1.9 | 11-11-26 23:25 | Claude (Claude Code) | Attaching a CBM member refused; Client Management's named add buttons (v0.318.1–v0.318.3). |
| 1.8 | 11-06-26 02:16 | Claude (Claude Code) | The History tab, partner and funder only, and old-and-new values (v0.312.0). |
| 1.7 | 11-05-26 17:41 | Claude (Claude Code) | The strict profile choice (v0.305.0). |
| 1.6 | 11-01-26 18:55 | Claude (Claude Code) | A company typed but never picked asks first, in the add dialog and the composer row; the composer's chosen company reaches the contact (v0.301.1–v0.302.4). |
| 1.5 | 10-30-26 01:03 | Claude (Claude Code) | Who attended, by company (v0.301.0). |
| 1.4 | 10-28-26 21:28 | Claude (Claude Code) | Every grid on the shared grid (v0.298.0). |
| 1.3 | 10-24-26 11:05 | Claude (Claude Code) | One login on several profiles: the Active-profile choice and the grid's report (v0.280.0). |
| 1.2 | 10-22-26 12:10 | Claude (Claude Code) | The close-date stamp (ruling 70). |
| 1.1 | 10-21-26 21:56 | Claude (Claude Code) | The status picker on every domain (v0.272.0). |
| 1.0 | 10-20-26 17:30 | Claude (Claude Code) | Created from the root `CLAUDE.md` section, word for word (Doug's approval 10-20-26). |
