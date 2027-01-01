# CLAUDE.md — email (`comms/`)

Last Updated: 01-01-27 16:31 · Revision 0.8 — change log at the end.

Loaded when a session works in this folder. The root `CLAUDE.md` keeps the rules other packages rely on; `UI-STANDARDS.md` keeps every user interface rule. This page is the email subsystem's detail.

## Email

Umbrella reference: **`email-management.md`**. Deep dives:
`communications-tab.md`, `submission-email-flow.md`.

- **Sync** (`comms/`, worker, `GMAIL_SYNC`): per-mailbox Gmail clients under the
  service-account + domain-wide-delegation stack, historyId cursors with
  expired-cursor and new-address backfills, RFC Message-ID dedup across
  co-mentor mailboxes, and upsert into `CConversation`/`CCommunication` with
  parent/contact links. **The scopes (who handles which records) are cached
  across passes** (`comms/scopes.py`, v0.247.0): each pass asks the CRM only
  whether any of the five watched entities changed since the last build, and
  rebuilds every `COMMS_SCOPE_REBUILD_SECONDS` (3600) regardless. Doug's
  ruling (option A, 10-09-26): linking an already-known contact to an existing
  record is not seen until the hourly rebuild, and a message skipped meanwhile
  is not captured for that record — set the interval to 0 if that ever bites. A failed message ingest **holds the cursor** (the replay
  is cheap thanks to dedup) and dead-letters after 5 consecutive failing passes.
- **`core/email_clean.py`** produces two zones: quoted reply demoted into
  `blockquote.quoted-reply`, signatures and boilerplate deleted. **Outbound
  messages are cleaned with `outbound=True`** — the inbound signature-stripping
  heuristics used to delete everything after an early "Thanks," in a message our
  own user wrote.
- **Two sending identities, deliberately**: mentor↔client mail sends as the
  manager's own `@cbmentors.org`; staff-tool outbound (Submission Admin,
  quick-compose) sends as the shared **info@ / "Cleveland Business Mentors"**
  identity. Alerts keep their own address. **A personal email to a lead
  is the first kind** (v0.288.0, ruling 120): the assignee's own mailbox —
  their mentor profile's address, else their user's own on the mail domain
  (`comms.crm.user_mailbox`, one rule for the compose, the send and the
  sync scopes); the shared composer is `frontend/shared/compose.js`.
- **Internal CBM↔CBM mail links to the members' Contacts, never to records** —
  it was polluting engagement Communications tabs.
- **Compose** is one shared surface: templates, signature, attachments (local +
  from the record's Documents + forwarded originals), drafts, Cc/Bcc,
  reply/reply-all/forward, and an Email-record write-back with a retry screen.
  Every address shown anywhere in the staff UIs is a **compose link, never a
  bare `mailto:`** — record pages use the record-scoped compose, everywhere else
  uses the shared `quickmail.js` widget.
- **Templates**: EspoCRM renders (`POST EmailTemplate/{id}/prepare`), the app
  sends. **EspoCRM 10 blanks an unresolved `{Person.*}`** (an address it
  matches to nobody; seen 12-09-26), where 9.3 left it literal:
  `templates.blank_tokens` matches the raw template against the render, so
  the notice names blanked and literal ones alike (v0.422.2). The domain
  filter rides the **native template category** — `EmailTemplate` is
  `customizable:false`, so a custom field is impossible
  ([[espo-system-entities-not-customizable]]). `{CMentorProfile.*}` resolves
  because the parse passes the record's manager profile as `relatedType/Id`.
- **The template editor** (`EMAIL_TEMPLATE_EDITOR`, off; plan
  `prds/email-template-editor-plan.md`; `comms/template_editor.py`, page
  `frontend/shared/template-editor.html`): staff write templates in the
  application. **A template the code finds by its name goes in
  `named_templates()`**, the one list the editor protects from rename and
  delete — a test fails on a name used but missing there.
  **A new template is assigned to its maker** (v0.410.2): the Marketing
  Admin Role deletes templates at *own*, so an unassigned template cannot
  be deleted by the person who made it. Before the switch goes on at a
  chapter, its Marketing Admin Role needs read on `EmailTemplateCategory`
  (`emailtemplatecategory-read-crm-handoff.md`).
- **Signatures** come from the user's EspoCRM `Preferences.signature` and are
  re-appended below a rendered template — so templates must not carry sign-offs.
- **Email attachments auto-file** to the record's Documents tab, received
  and sent alike (sent since v0.392.1, Doug's ruling 12-04-26) (real
  attachments only, never inline images), with per-record SHA-256 dedup and a
  `comm_attachment` retry ledger. A managed **never-file list**
  (`COMMS_ATTACHMENT_EXCLUDED_TYPES`, editable at `/setup`) drops mail plumbing
  before filing — calendar invites, S/MIME blobs, `winmail.dat`. The dedup
  cannot handle invites on its own: a reschedule, a cancellation and every
  acceptance are all different bytes. It is applied at the FILING step, never
  in `is_attachment` — an excluded part is still a real attachment and stays in
  View original. Emptying the setting is the rollback. Documents filed before
  the list existed are archived by `/setup` → Operations → *Clean up excluded
  email attachments* (`scripts/cleanup_excluded_attachments.py`). **View original** renders the sanitized
  original in a sandboxed iframe. Bounces are classified and rendered as a red
  "Delivery failed" card rather than masquerading as a reply.
- **A client's own resources link is never kept or shown whole** (#158):
  `email_clean.hide_client_links` puts `(hidden)` for the secret of
  `/resources/c/…` in everything `gmail.parse_message` reads, in the cleaned
  text, in *View original* and in the CRM's Email record; only the message
  sent has it. So a client's email forwarded from the application carries a
  dead link: send a new one. `hideLinks` in `frontend/shared/busy.js` is the
  same rule for defect reports, and a test compares the two.
- All four thread windows render through the shared
  **`frontend/shared/conversation.js`** ([[shared-conversation-renderer]]).
- **The impersonation subject must be a real licensed mailbox** — a group or
  alias 403s `unauthorized_client`
  ([[gmail-delegation-needs-licensed-mailbox]]).

## Mail and a contact's details (#136, task 7)

Where `CONTACT_DETAILS` is on and the CRM has the Contact Detail record type. Text proposed by the task's helper, v0.482.0.

- **A record's scope is its ACTIVE contacts' email entries, current and ended** (`comms/crm.py` `_apply_contact_details`, `contact_mail`). A former contact's addresses sit in `RecordRef.former` with the day they ended on the record; `MailboxScope.records_for(addresses, sent_at)` files their mail only when the message's UTC date is on or before that day. Nothing already filed is ever removed. Where two contacts hold one address, the one for whom it is current wins (`ended_winners`, the engine's `lookup_many`); two current holders both match. The mailbox is searched for `query_addresses`, active and former. Never read a record's contacts for mail another way.
- **Failure never stalls the sync.** Entries that cannot be read leave the scope of `CONTACT_ALL_ADDRESSES`, or the scope before it, with a warning that says "contact details unreadable".
- **The change check** (`comms/scopes.py`) asks about Contact Detail with one more one-row read a pass while the switch is on (`DETAIL_ENTITY`, apart from `WATCHED_ENTITIES`); a 404 there means the CRM has no record type, not "rebuild".
- **Sending.** `_record_ref` and `contact_ref` set `sendable` (current addresses of active contacts). The guard refuses an ended address in words (`ended_address_words`), whatever was confirmed, and checks the whole CRM (`ended_recipients`); an address current for anyone is not ended. A former contact is an unknown recipient the member confirms. The composer's choices come from `offer_addresses` (called in `sessions.service.get_detail`): a contact row gains `emails` only when it has more than one current address.

## Email and the last contact date (#164, ruling DR18)

`comms/contact_dates.py`, behind `CONTACT_DATE_RULES` (off by default; the worker reads it per pass).

- **The rule is `written_to`:** the mailbox being read belongs to the sender, and a contact of the record is among the To and Cc addresses. Never use the stored `direction`: a message is stored once, from whichever mailbox is read first, so an email copied to a co-mentor can be stored as Inbound. The sync therefore asks on both paths of `ingest_message`, new and already stored.
- **One read and at most one write per record per mailbox pass**, after the messages and before the cursor is saved. A date that cannot be written is a warning, never a failed message. A conversation removed from the record does not count.
- **Cost:** a date written changes the record's modified time, so the next pass rebuilds the scopes (`comms/scopes.py`).
- **An explicit include (Add emails) moves no date:** it matches the thread by force, so its recipients need not be contacts.
- **Bring last contact dates up to date** (System Settings, Operations) does the same for email already stored, through the sync's own matching (`crm.build_scopes`, several managers at once). It moves only records whose newest email is on a later day, forward only, and its report lists each record's old and new date. It refuses to show a plan when a manager's records could not be read.

## Review of email templates before release (#179)

Behind `TEMPLATE_REVIEW` (off by default; plan `prds/179-review-email-templates-plan.md`). Off, the editor saves to the CRM as before.

- **Every rule is in `comms/template_review.py`**, on the server; the page draws what it answers (`draft.why` holds each refusal in words). The stores hold no rule: `template_drafts.py` (drafts and their files) and `template_comments.py` (the Discussion).
- **A draft is never in the CRM**, so no email window and no automatic email can find it. A test lists the only modules that may read the drafts.
- **The Discussion (task 2).** Anyone who may open the editor may comment, mark a comment dealt with and open it again; commenting makes nobody an author. A comment is never edited and carries the version it was made on. **An approval sends the ids of the open comments it showed, and the server refuses it when another is open.** Comments stay after a release, under *Earlier reviews*, and are deleted with a discarded draft.
- **Files from members.** What a picture or a file is comes from its own first bytes, never from a name or a type that was sent; anything but PNG, JPEG, GIF and PDF is served only as a download. Every route stands behind the editor's own check of the teams. A file the CRM holds is read as the member, and only when it is one of that draft's.
- **Telling people (task 3, RT7): `template_reminders.py`.** Everyone who may approve has a *Review* Reminder, worked out from the drafts themselves; the authors have a *Template* one once it is approved or returned. Only the people the author names as the draft is sent (`notify`) get an email, at the address `sender_mailbox` gives them; a training address is never written to, and an email that fails never stops the review. The email carries no word of the draft.
- **`[[orgName]]` and `[[orgAbbr]]` are filled in `templates.parse_template`**, the one way any email takes a template (`fill_org`). Never ask the CRM to fill a template another way, and never send a template's stored text: `tests/test_template_org_name.py` lists every way, one test each, and fails on a new one.
- **Shared templates in a chapter (task 5): `template_sync.py`** with the store `shared_templates.py`, behind `TEMPLATES_FROM_CENTRAL`. The worker's check-in with the central system writes each released template into the CRM under the applications' own key (the role needs the grants of `shared-templates-api-role-crm-handoff.md`).
  - **A chapter's own wording is never overwritten.** Every write reads the CRM again first and compares it with the mark of what was written last; anything else is a *local version* from then on. Only a template with no text is filled in. Keep both halves: the mark leaves the category out, because each chapter sorts its own.
  - **A member changes a shared template only as a local version** (`check_change`, the request's `local`), through the chapter's own review; `changed_here` records it at the release or the save. It is not deleted here: it would arrive again.
  - New shared wording of a template with a local version is a *Wording* Reminder; the Marketing Admin Team keeps its own or uses the shared one.
  - A failed check changes nothing in use. System Settings' central card says how the last one went.
  - **Where there is a second connection (#169), production's reviews are told here too** (ruling 179.5): `check_production_reviews` asks that one question, keeps the answer in the state row `production`, and each Reminder and email then says *Production* or *Testing* and opens its own system.
  - **`released_templates.json`** is the approved wording this release carries for a chapter with no connection; only `scripts/export_templates_from_central.py` writes it, at a release.
- **The central system's shared templates go through the same code** (task 4, `central/templates/`): the rules here, the routes of `template_review_routes.py` (each place gives a `Desk`), the stores (`draft_tables`, `comment_table` make a second set of tables) and the page (`template-editor.js`, whose `HOST` holds what differs). A change to any of them changes both; run `tests/test_central_templates.py` too. What a rule reads from the settings comes from the object it is given, so a new one must be on `SharedRules` as well.
- **The shared scripts** belong to no page, so the central system's tab uses the same ones: `frontend/shared/discussion.js`, and `frontend/shared/picture.js`, which holds the drawing tool and `CBMPicture.capture`, the report form's method of picturing the page. The picture of a draft is made with the invented person, in a frame that may run nothing, and everything that could act is taken out of it first (`disarm`): the library copies what it draws into the page itself.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.8 | 01-01-27 16:31 | Claude (Claude Code, helper 179-review-email-templates) | Reviews at the production central system, asked by the second connection (ruling 179.5). |
| 0.7 | 01-01-27 12:45 | Claude (Claude Code, helper 179-review-email-templates) | The chapter's name in every email, and shared templates in a chapter (#179, task 5). |
| 0.6 | 01-01-27 12:34 | Claude (Claude Code, helper 179-review-email-templates) | The Reminders and the email of a review (#179, task 3). |
| 0.5 | 01-01-27 12:15 | Claude (Claude Code, helper 179-review-email-templates) | *Review of email templates before release*: the central system's shared templates use the same code (#179, task 4). |
| 0.4 | 12-31-26 14:09 | Claude (Claude Code, helper 179-review-email-templates) | New section *Review of email templates before release* (#179, tasks 1 and 2). |
| 0.3 | 12-23-26 00:08 | Claude (Claude Code, helper 164-contact-date) | New section *Email and the last contact date* (#164). |
| 0.2 | 12-15-26 03:55 | Claude (Claude Code) | New section *Mail and a contact's details* (open item 136, task 7, v0.482.0). |
| 0.1 | 12-15-26 00:37 | Claude (Claude Code) | Moved verbatim from the root `CLAUDE.md` (open item 133, Doug's choice of option A, 12-15-26), which had passed its limit of 80,000 characters. |
