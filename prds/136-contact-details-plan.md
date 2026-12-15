# Plan — several emails, phones, companies and postal addresses per contact (#136)

Last Updated: 12-15-26 11:42 · Revision 1.2 — change log at the end.

## The problem, in Doug's words (12-14-26)

- "How do we support contacts with multiple emails and phone numbers? Might as well add addresses and companies while we are at it...."
- "What happens if a company changes domains and all employees get new email addresses? Or a contact changes company?"
- "What about someone like me who has a large number of emails? I will eventually have one email from each association chapter. How would we store that and label which were which?"

The case that raised it: mail from Claire Dorsett of the think[box] partner is sent from `ced109@case.edu` while she signs as `claire.dorsett@case.edu`. The mail sync files a message on a record only when an address on the message matches an address on one of the record's contacts, and the application's forms hold one address per contact.

## Facts

From the kickoff prompt, `coordination/kickoff/136-contact-details.md` (read by the coordinator on 12-14-26; those read again are under the two Facts sections below): the Email Address and Phone Number record types take no custom field; a phone has a kind and an email has no label; one Email Address record is shared by every record using the address; a Contact links to several companies with a title and an inactive mark per company; a Contact has one postal address field; the mail sync already matches every address a contact holds (**found untrue for a record's contacts: see fact 1 from the code and live fact 1**); the record contact forms show one email, one phone, one address and one company.

## Facts — from the code (two read-only helpers, 12-14-26, repository at `cb401beb`)

Verified by reading the code; file and line given so each can be read again.

1. **The mail sync's record scopes ask the CRM for a contact's primary address only.** `comms/crm.py:223` reads a record's contacts with `select="name,emailAddress"`; `comms/service.py:727` (`_record_ref`, the send guard and the ingest reference) does the same. `_contact_addresses` (`comms/crm.py:152`) would use `emailAddressData` if it were returned. Seen by this session in the code. **This contradicts the kickoff prompt's fact** that the sync already matches every address a contact holds. Whether the CRM returns `emailAddressData` on a list read that did not ask for it is not verified; if it does not, a second address on Claire Dorsett's contact would not file her mail until these two reads ask for it.
2. **Only two Contact writes send the list of addresses:** `comms/service.py:1453` (`add_contact_address`, reached from the Workspace Directories' contact page through `POST /contacts/{id}/addresses`; no Client, Partner or Funder Management screen calls it) and `core/mailing_sync.py:471` (the per-address opt-out). No Contact write sends the list of phones. `add_contact_address` rebuilds the primary entry without its opt-out and invalid marks when the list comes back empty.
3. **Every other read and write uses one email, one phone, one address and one company.** The Details save (`sessions/details.py:917`, also used by the Workspace Directories), Mentor Administration (`mentoradmin/service.py:575`) and My Profile (`mentorprofile/service.py:552`, `:591`) send `emailAddress` or `phoneNumber` alone.
4. **No code reads or writes a contact's list of companies** (`accounts`, with its title and inactive mark per company). Everything uses `accountId`. The Workspace Directories' Contact View shows a custom link, `cPrimaryCompany`, in place of the built-in company; nothing in the application writes it. Analytics counts a company's contacts by `accountId`, the Directories list them through the company's own contacts link, so the two can disagree.
5. **A contact removed from a partner, funder or engagement stays on the company** (`sessions/details.py:721`, by design). Adding a contact to a record writes the record's company onto the contact only when the contact has none (`_backfill_company`), so a contact who already has a company is never given a second.
6. **Every find-by-email is an `equals` filter on `emailAddress`** (`core/espo.py:727` `find_one`, `maxSize=1`, no order): the five public forms through `core/crm_upsert.find_create_or_fill`, event registration, the newsletter form, lead conversion, the mailing list's unsubscribe pull, the composer's address lookup, the Ambassador lookups. A matched contact is null-filled: a second phone or address given later is dropped, and a matched contact who names a different company is never linked to it.
7. **Places that fetch by an address and then compare with the primary only** (wrong for a person using a second address or number, whatever design is chosen): `campaigns/imports.py` `KnownIndex`; `campaigns/send_report.py` `contacts_for`; `campaigns/sms.py` `contacts_with_phone` (a STOP reply from a second number opts nobody out); `directory/frontend/record.js:1617` (may call a contact's own second address "already in the CRM").
8. **Everything that sends to a contact uses the primary address:** the composer's To list (`sessions/service.py:748`, `compose.js:416`, `directory/frontend/record.js:599`), calendar invitations (`sessions/gcal.py:310`), Business Evaluation and feedback survey links, the mailing list push (`core/mailing_sync.py`, which drops a person whose primary is invalid even when another address works), campaign email, text messages and calls (primary phone). A chapter member is addressed at `cbmEmail` only, in every one of these.
9. **"Internal" mail is decided three ways:** the server by `COMMS_INTERNAL_DOMAINS` (`comms/service.py:47`); two page scripts by a hard-coded `@cbmentors.org` (`sessions/frontend/app.js:3285`, `directory/frontend/record.js:1568`); the Ambassador code by `MENTOR_EMAIL_DOMAIN`.
10. **Opt-out from email is per address in the CRM** (`optOut` in the list of addresses); the flag the application reads on a contact, `emailAddressIsOptedOut`, is the primary's. `events/notify.py` checks the marketing opt-in only.
11. **User Administration is the worked example of the form:** one row per email or phone with a Primary choice, a phone kind, Opted out, Invalid and Remove; the whole list is sent when anything in it changed, and the server forces exactly one primary and sets the single value to it (`users/service.py:650-700`, `users/frontend/edit.js:76-121`).
12. **Changes to a chapter's system:** a plan file under `scripts/plans/` or `crm-plans/` applied by `scripts/apply_plan.sh` (dry run, then the fingerprint), additive only; it can create a record type, fields of any type and links. Role grants are a separate script per change (`scripts/migrate_*_roles.py`, merge-only, dry run first). A field of type address on a record type of our own already exists (`CProspect.mailingAddress`, `scripts/plans/coutreach-entities.json`). The repository records that a field of type email on a record type of our own stores nothing of its own (`cevent-entities-crm-handoff.md:207`), so such values are built as plain text. A field of type phone on our own record type is untested.
13. **Precedents for a label kept in the application's own database:** `feedback_send` (an address with a contact id), `record_comment`, `conversation_override`, `audience_list_member`. No script in the repository installs a formula, a hook or a workflow in a chapter's CRM; the Association's CRM has no Advanced Pack.
14. **The central chapter record holds no mail domain** (`central/store.py:45`). A chapter's mail domain is known only as that chapter's own settings.
15. **`Contact.title` is not stored** (root `CLAUDE.md`): it mirrors the title on the contact's primary company link. The record contact form offers it as editable, and the save's read-back would not notice it dropped.

## Facts — read live and from the CRM's source (a read-only helper, 12-14-26 18:58)

The Association's CRM (EspoCRM 10.1.5), GET requests only, through the repository's own loader; the CRM's source at GitHub tag `10.1.5`.

1. **A list read never returns a contact's full list of addresses or numbers, whatever it asks for.** Verified live: list reads and related-list reads with and without `emailAddressData` and `phoneNumberData` in the select returned neither; a single-record read returned both on all 66 Contacts, 36 Companies and 21 Users. The source agrees (`fieldProcessing.json` lists the loaders for a single read only). So the mail sync's record scopes (fact 1 from the code) see primary addresses only, and a second address on a record's contact is not matched today. Reading every address takes one read per contact, or a source of our own.
2. **A filter on `emailAddress` or `phoneNumber` matches any of a record's values, primary or not.** From source, not live (no record on the Association's CRM holds two addresses or two numbers, and none was created): `FieldConverters/Email.php` lines 154-205 and `Phone.php` lines 166-216 join every address or number with no primary condition. Email compares in lower case; phone `equals` compares the stored text exactly. Inferred, not checked: that the API's `equals` and `contains` use these definitions. A match returns the record with its primary in `emailAddress`, which can differ from the value searched for (the cause of fact 7 from the code).
3. **A save of `emailAddress` alone removes the old primary from the record; it is not kept as a second address.** From source: `FieldProcessing/EmailAddress/Saver.php` `storePrimaryNotEmpty`, lines 426-521 (unrelate at 484-494); `PhoneNumber/Saver.php` lines 471-540 the same. Other addresses are untouched. **Every edit of a contact's email or phone in the application today therefore discards the old value** (the Details save, Mentor Administration, My Profile, the Workspace Directories). To keep it, the write must send the full list.
4. **Verified live:** `scopes.EmailAddress.customizable` and `scopes.PhoneNumber.customizable` are false. Email Address fields: `name`, `lower`, `invalid`, `optOut`, `primary`. Phone Number adds `type` and `numeric`. No label, note or date on either.
5. **Verified live:** `Contact.links.accounts` is `hasMany` to Account with the columns `role` (100 characters) and `isInactive`, read on a contact as `accountRole` and `accountIsInactive` (both not stored on the contact, not directly writable). `Contact.title` is not stored and not directly writable; it is read from the primary company link's `role`.
6. **Verified live: `Contact.cPrimaryCompany` is a custom one-to-one link** (`belongsTo` Account, whose side `cPrimaryContact` is `hasOne`). A company can be the primary company of one contact only, the same trap as the client profile's company link. The built-in `Contact.account` also exists. The Workspace Directories' Contact View shows the custom one.
7. **Verified live:** the Company has two address fields, `billingAddress` and `shippingAddress`; the Contact has one, `address`. A custom field of type address can be created (`fields.address.notCreatable` false; `CProspect.mailingAddress` is one). A custom field of type email or phone cannot (`notCreatable` true); our own record types hold such values as plain text.
8. **A date cannot be added to the contact-and-company link without custom files on the server.** From source: `LinkManager.php` `create` (lines 85-103) accepts no link columns; the existing two come from the CRM's shipped files. Inferred, not tested: that a date column would work if such a file were installed.
9. **Verified live:** no record type of our own holds contact details today, and the Contact has no second email, phone or address field.

Still not verified live: fact 2 (needs a record with two addresses), fact 3 (needs a write; a training record only, with Doug's go).

## The affected places

Every place that reads or writes a contact's email, phone, postal address, company or place on a record, from the two helpers' search of the repository at `cb401beb`, with what changes and in which task. "Unchanged" means it keeps reading the built-in fields, which hold the current values.

| Place | Today | Change | Task |
|---|---|---|---|
| Mail sync scopes (`comms/crm.py`, `comms/scopes.py`) | Primary address of each record contact | Every address of each active contact, ended included | 1, then 7 |
| Send guard, address lookup, add an address (`comms/service.py`) | Primary only; add an address can clear an opt-out | Any current address of an active contact; through the engine | 1, then 7 |
| The composer (`frontend/shared/compose.js`) | One address per contact | Pick among a contact's current addresses, with labels | 7 |
| Quick mail (`frontend/shared/quickmail.js`) | The address clicked | Unchanged | — |
| Contact form and Details save, Client, Partner and Funder Management (`sessions/details.py`, `sessions/frontend/app.js`) | One of each; a changed value discards the old | Keeps the old value (1); the four lists and their actions (4) | 1, 4 |
| A record's Contacts tab, add and remove a contact (`sessions/details.py`, `sessions/service.py`) | Remove unlinks | Active and former; End on this record | 5 |
| Quick add of a partner or funder, the composer's new-contact row (`sessions/service.py`) | Finds a contact by primary email | Shared lookup; the new contact's values written through the engine | 5 |
| Session attendees and calendar invitations (`sessions/service.py`, `sessions/gcal.py`) | Every record contact, primary address | Active contacts, primary address | 5 |
| Meeting transcripts' expected attendees (`sessions/transcripts.py`) | Primary address | Every current address of active contacts | 5 |
| Business Evaluation and feedback survey recipients (`evaluation/sending.py`, `feedback/sending.py`) | Primary address | Active contacts, primary address | 5 |
| Workspace Directories: Contact and Company View, Edit, grids (`directory/`) | One of each; the custom `cPrimaryCompany` | The lists on View and Edit; the company from the engine. Grid columns unchanged | 8 |
| Mentor Administration's contact details (`mentoradmin/`) | One of each; a changed value discards the old | Keeps the old value (1); the lists (8) | 1, 8 |
| Mentor Administration's provisioning: the recovery address | The contact's primary email | Unchanged | — |
| My Profile (`mentorprofile/`) | One of each; a changed value discards the old | Keeps the old value (1); the lists, the member's own (8) | 1, 8 |
| A sign-in's copy of its Contact's phone (`users/contact_link.py`) | The contact's primary phone | The primary current phone, through the engine | 8 |
| User Administration's own emails and phones (`users/`) | Several, on the User record | Unchanged | — |
| The five public forms (`core/crm_upsert.find_create_or_fill`, `forms/`) | Find by `equals` on email; null-fill | Shared lookup; null-fills through the engine | 6 |
| The mentor profile hold on the volunteer form (`existing_mentor_profile`) | Contact by email | Shared lookup | 6 |
| Information request, newsletter, event registration, the info mailbox (`forms/`) | Their own find by email | Shared lookup | 6 |
| The near-duplicate hold (`core/app.py`, `core/store.py`) | The address typed, in the application's database | Unchanged | — |
| Event Administration: add a registrant, presenters; a member's registrations (`events/`) | Find by email | Shared lookup | 6 |
| Event registrations, confirmations, reminders, attendance matching (`events/`) | The address stored on the registration | Unchanged | — |
| Lead conversion and imports (`campaigns/conversion.py`, `imports.py`) | Find by email; compare with the primary | Shared lookup | 6 |
| Campaign send report, text message STOP replies (`campaigns/send_report.py`, `sms.py`) | Compare with the primary only | Shared lookup, any value | 6 |
| Campaign email, text messages, calls, postcards, the mailing list push (`campaigns/`, `core/mailing_sync.py`) | Primary current value | Unchanged (left out) | — |
| The mailing list's unsubscribe pull (`core/mailing_sync.py`) | Find by email | Shared lookup | 6 |
| The Ambassador lookups and referrals (`ambassador/`) | Find by email; primary company | Shared lookup; null-fills through the engine | 6 |
| Lead enrichment's new person (`enrichment/runs.py`) | Refuses an address any contact holds | Shared lookup | 6 |
| Analytics: a company's contacts (`analytics/records.py`) | Counted by the primary company | Counted through the engine | 8 |
| Partner links: the company of a contact (`core/partner_links.py`), attendance by company (`events/reporting.py`) | The primary company | Unchanged: the primary current company | — |
| Documents grants, digests, alerts, the birthday panel | The chapter mailbox or the sign-in's address; no contact details | Unchanged | — |
| Leads (`CProspect`) | One email, phone and address | Unchanged (left out) | — |
| Sandbox and import scripts (`scripts/sandbox*`, `scripts/hubspot/`) | Write the built-in fields | Unchanged; the nightly check adopts what they write | — |

## Options considered

The seven options of the kickoff prompt (A to F, and A with worked-out chapter labels) were weighed against Doug's rulings as they were made.

- **A. The built-in lists, shown in the forms.** Benefit: no change to any chapter's system. Weakness: no label, no dates, one postal address. Ruled out by CD3: the built-in lists hold no dates and take no added field.
- **A with chapter labels worked out from the mail domain.** Benefit: a label with nothing stored. Weakness: only chapter addresses get one, and it needs the mail domain on the central chapter record. Ruled out by CD3, and by CD2 (nothing is shared between chapters).
- **B. A companion field on the Contact holding the labels.** Doug did not like it. It cannot hold ended values cleanly.
- **C. Our own record type for a contact's emails only.** Benefit: smaller than D. Weakness: phones, addresses and companies would need the same again. Overtaken by CD3 and CD5.
- **D. One record type for every way to reach a contact.** Chosen (CD6), widened by CD5 to companies and by CD10 to a record's contacts.
- **E. The same rows in the application's own database.** Benefit: no change to any chapter's system, quickest. Weakness: a history of where a person lived and worked would sit outside the system of record. Put to Doug as question 6, option B; not chosen.
- **F. Fixed named fields on the Contact.** Ruled out by Doug's own case, one address per chapter.
- **A lighter design: the built-in lists as the authority, our own record holding only label, dates and note.** Tested as the kickoff prompt asked. It fails on two facts read live: a list read never returns a contact's full lists (live fact 1), so every screen and the mail sync would still need one read per contact; and an ended value cannot stay in a built-in list without being treated as current by the CRM's own screens and by the mailing list. With ended values held only in our record, our record must hold the value anyway, which is D.

## Rulings

- **CD1 (12-14-26 18:42).** What a label on an email address must do. Doug: "a". Option A: the label is a reminder for people, shown beside the address wherever a contact's addresses are listed. Nothing behaves differently because of it. The built-in primary mark stays the only thing the application acts on (the address written to); every other address is used only to match incoming mail. Accepted cost: the application never picks an address by its label, and no report or mailing list selects by label.
- **CD2 (12-14-26 18:46).** Contact details across chapters. Doug: "a". Option A: each chapter's system holds the emails, phones, companies and addresses its own people enter for a contact. Nothing is shared or copied between chapters by this topic. Accepted cost: a person known to several chapters is maintained separately in each. Sharing is deliberately left out and is a noted question for the chapter network work (`prds/chapter-network/`).
- **CD3 (12-14-26 18:52).** A history of contact details. Doug: "We will want to maintain a history of a contacts email, phone and postal addresses. If they move or change email/phone, what would happen if we simply delted the old information and added the new data? There would no longer be a link between the records previously stored for that email address. Wouldnt it be better if we listed the start and end date for each communication address and make sure that the apps always check all email etc associated with a user?" Taken as: an email, phone or postal address that stops being used is ended, never deleted; each carries a start date and an end date; every place that finds a contact by an address or a number checks all of the contact's values, ended ones included (how an ended value is treated is question 4).
- **CD4 (12-14-26 18:56).** What happens with an ended address or number. Doug, asked to choose among A, B and C: "Does this use case really happen? Would any good IT organization reassign an email address?" then "continue". Taken as option A, the recommendation, and confirmed by Doug on 12-14-26 22:21 ("confirm"): an ended value still identifies its contact everywhere (mail from it is filed, a form submitted with it finds the person); nothing is ever sent to it; where two contacts hold the same value, the contact for whom it is current wins. Every place that finds a contact by an address or a number goes through one shared lookup. Matching by date (option C) is not built: a personal address passing to another person is rare, and two contacts on one address (a shared or role mailbox, a reassigned phone number) is handled by the current-beats-ended rule.
- **CD5 (12-14-26 21:29).** A contact's place at a company. Doug: "dates for companies too, same as the others". Option B: a contact's link to a company carries a start date and an end date and is never deleted, as emails, phones and postal addresses do. The dates are kept in storage of our own, because a date cannot be added to the CRM's own link without custom files on the server (live fact 8).
- **CD6 (12-14-26 21:34).** Where the history is kept. Doug: "a". Option A: a record type of our own in each chapter's CRM, "Contact Detail", one record per email, phone, postal address or company of a contact: kind, value, label, primary, start date, end date, note. The CRM's built-in fields stay and hold the current values only; the application writes both in the same save. Ended entries live only in Contact Detail, and the shared lookup of CD4 reads Contact Detail. A nightly check compares the two and names each contact where they differ. A one-time conversion per chapter creates one record for every value a contact holds today. Accepted cost: the record type, the role grants and the conversion on every chapter's system, and a nightly check to watch. The plan's first task needs no CRM change: the mail sync reads every address a contact holds and the edit screens stop discarding the old value.
- **CD7 (12-14-26 21:35).** A correction or a change. Doug: "a". Option A: each email, phone, postal address and company in a contact's form has its own actions. **Correct** fixes a mistake in place and keeps no history. **Replace** ends the old entry with today's date and starts a new one. **End** marks an entry as no longer used, with nothing taking its place. Accepted cost: a busier contact form and a short training note. An entry made by mistake is removed by staff administrators only, recorded in the History tab (proposed with the option; part of what Doug accepted).
- **CD8 (12-14-26 21:36).** A value changed in the CRM directly. Doug: "b". Option B: the nightly check treats the CRM's edit as a Replace: the old entry is ended, a new entry starts, and the report says what was done. Accepted cost: a typing mistake fixed in the CRM directly leaves the mistyped value as an ended entry until a staff administrator removes it; the start date is the night of the check.
- **CD9 (12-14-26 21:37).** A company changes its mail domain. Doug: "a". Option A: no bulk tool in this plan. Each contact is changed with Replace; the old address is ended and still matched, the new one starts. Deliberately left out: a tool on the company's page that applies Replace to every contact at once, to be built on its own if a large company ever makes the manual route painful.
- **CD10 (12-14-26 22:07).** The contacts of a partner or funder. Doug, in answer to question 10: "We need to add a enhancement, that we can record the history of contacts on a partner of funder. We do not want to remove history, but we do want to know who is an active contact." Taken as: a contact's place on a partner or funder record carries a start date and an end date and is never removed; the record shows its active contacts, and its former contacts apart from them. Drafted by this session as what "active" means, for Doug's final review: only active contacts are offered by the composer, invited to sessions and used to file new mail on the record; a former contact's past conversations stay on the record.
- **CD11 (12-14-26 22:13).** Whether a record's contact history covers client engagements. Doug: "A". Option A: partners, funders and client engagements alike, one rule in the one engine. Accepted cost: mentors see a "Former contacts" list on a client's Contacts tab, and their training course gains a line.
- **CD12 (12-15-26 02:32).** Who sets the dates. Raised by Doug after seeing the released work: "I also do not see anywhere to define if the emails are active, or a start/end date for when they were active?" Asked whether a member can set the dates or they are always the day of the action, Doug: "b". Option B: each action's pop-up shows its date, set to today, and the member may change it. Add and Replace show **Started**; Replace and End show **Ended**. Correct can change either date of an existing entry, including a start date that reads "Not known". The form and the server refuse an end date before its start date. Drafted by this session, not ruled: a date after today is refused, as for the application's other dates of record. Until this ruling the design and the built task 4 set every date to the day of the action.
- **CD13 (12-15-26 11:42).** A planned end. Doug, on the draft that refused a date after today: "allow a planned future end date". End accepts an end date after today. The entry stays current until that date and is ended from that date on. Replaces the draft in CD12 for End only. Drafted by this session, not ruled: a start date is never after today, and Replace's dates are never after today (a planned change is recorded as End with the future date, and the new value is added when it starts); when the planned end of a primary entry arrives, the nightly check makes the longest-held remaining current entry of that kind primary and reports it.

## The chosen design

### The record type

One record type of our own in each chapter's CRM, **Contact Detail** (built from the name `ContactDetail`, stored as `CContactDetail`; the build task verifies the stored names in metadata). One record is one dated fact about a contact. Its fields:

- **Contact** — the contact the entry belongs to.
- **Kind** — Email, Phone, Postal address, Company, or Record contact.
- **Value** — the address in lower case for an email; the number in international form for a phone. Plain text, because a field of type email or phone cannot be created (live fact 7).
- **Address** — a field of type address, for a postal address.
- **Company** and **Title** — the company and the person's job title there, for kind Company.
- **Record** — the partner, funder or client engagement, for kind Record contact.
- **Label** — a short text. See "Labels" below.
- **Primary** — one current entry per contact for each of Email, Phone, Postal address and Company.
- **Start date** and **End date** — an entry is current when it has no end date or its end date is after today (CD13). An entry with no start date reads "Not known".
- **Note** — free text.

**Access.** The application reads and writes Contact Detail under the organisation-wide key, after the member's own read or write of the Contact has passed. The member's access to the Contact is the gate. Only the organisation-wide key's role is granted the record type, by script. This follows `core/partner_links.py` and `core/assignment_declines.py`, and avoids a grant on every role. Members never sign in to the CRM, so no role needs to see the record type there.

### The built-in fields

The CRM's built-in fields stay and hold the current values only: the list of emails with its primary, the list of phones with its primary and kinds, the one postal address (the primary current one), the companies link with its title and inactive mark, and each record's own contacts link. The mailing list, opt-outs, postcards, text messages, the CRM's own screens and every part of the application not yet converted keep working from them.

- **Emails and phones:** the application sends the full list of current values on every write, so nothing is discarded (live fact 3).
- **Companies:** a current entry is a link to the company with its title; an ended entry stays linked and is marked inactive, so the person still appears in the company's own list. The primary current company is the contact's built-in company.
- **Record contacts:** the link between a record and a contact is never removed. A former contact stays linked; only Contact Detail says they are former. Every reader of a record's contacts therefore goes through the engine (below), which returns active contacts unless former ones are asked for.

### The engine

One module, `core/contact_details.py`, is the only code that reads or writes a contact's emails, phones, postal addresses, companies and place on a record. It offers:

- **Read** — every entry for one contact or for many (one list read of Contact Detail for up to 200 contacts at a time).
- **The actions** — Add, Correct, Replace, End, Make primary, and Remove (staff administrators only). Add, Replace and End take the date the member gives, today when none is given; Correct may change an entry's start and end dates (CD12). Each writes Contact Detail and the built-in fields in one operation, and records old and new values for the History tab as `{"from", "to"}`.
- **The shared lookup** — find a contact by an email or a phone. It reads Contact Detail. A contact for whom the value is current wins over one for whom it is ended; among ended holders, the most recently ended wins (CD4). Every find-by-address in the application goes through it.
- **A record's contacts** — active, or active and former.

Everything is feature-detected: where a chapter's CRM has no Contact Detail record type, or the switch is off, the engine works from the built-in fields alone, as today.

### The nightly check, and the conversion

One piece of code does both. For each contact it reads the built-in fields and the current entries and compares them as a reader would (`core/receipts._same` is the pattern; never a bare `!=`).

- **First, a planned end that has arrived** (CD13): an entry whose end date is today or earlier and whose value is still in the built-in fields has that value taken out of them (a company link is marked inactive; a record contact becomes former). This runs before the comparison, so the value is not adopted again as new. Where the entry was primary, the longest-held remaining current entry of that kind becomes primary, and the summary line says so.
- **A built-in value with no current entry** gets a new entry.
- **A current entry with no built-in value** is ended.
- **The primary marks** follow the built-in fields.

Run nightly in the worker, over the contacts changed since the last pass and over every contact once a week, this is CD8: an edit made in the CRM directly is adopted as a change, with today as its date. Its summary line names how many entries it started and ended and which contacts, so a contact that differs night after night names itself; such a contact raises an alert through the worker's monitoring. A System Settings operation, *Check contact details now*, runs it on demand and lists what it did.

Run once per chapter by script with "start date not known", it is the conversion: one entry for every email, phone, address, company and record contact that exists today. A company link already marked inactive becomes an ended entry whose end date is the day of the conversion, with the note "End date not known". The script is a dry run unless told to apply, and a second run creates nothing.

Two things follow. A part of the application not yet converted, or a restore of the Association's training data, is healed by the next check, so the screens can be converted in stages. And the check is the safety net for any writer the search missed.

### Labels (CD1) — drafted by this session, for Doug's review

A label is a reminder for people; nothing acts on it. The form offers a short list per kind and a typed label of up to 50 characters, so "Boston chapter" can be written.

- **Email:** Work, Personal, Sends from, Other (typed).
- **Phone:** the CRM's own kinds, Mobile, Office, Home, Fax, Other; the label is copied to the built-in kind.
- **Postal address:** Home, Work, Mailing, Seasonal, Other (typed).
- **Company:** no label; the title serves.

### The form (CD7) — the arrangement is settled at the build's stop for Doug

One shared piece, `frontend/shared/contact-details.js`, draws a contact's details in every form that edits a contact, so the screens cannot differ.

- **Four lists:** Emails, Phones, Postal addresses, Companies. Each row shows the value, its label, "Primary" as a word where it applies, and the start date.
- **Every action that starts or ends an entry shows its date, set to today, and the member may change it** (CD12): Started on Add and Replace, Ended on Replace and End. Correct can change an entry's dates. An end date before its start date is refused in words under the field (UI-28). End accepts a planned end date after today (CD13), and the entry then reads "Ends" with that date among the current entries; every other date after today is refused.
- **Each list has an Add button; each row has Other Actions ▾** with Correct, Replace, End and Make primary (`UI-STANDARDS.md` UI-9). Every action opens a pop-up that says what it will do (UI-10). No button is ever greyed out: an action that cannot run says why (UI-8).
- **Ended entries are listed apart,** under the current ones, with both dates. A staff administrator's row there also offers Remove, which asks first and says what is lost.
- **A postal address** takes a pasted address (UI-13). **A company** is chosen with the existing company picker and its rule for a name that is not known (rulings of 10-30-26).
- **Ending the primary** asks which remaining entry becomes primary.
- **Read-only views** (UI-25) show the primary values as today, the other current values beneath them with their labels, and the ended ones under a History heading.

### A record's contacts (CD10, CD11)

On Client, Partner and Funder Management alike:

- **The Contacts tab lists active contacts, then former contacts apart,** each former contact with the dates they started and ended.
- **Remove becomes End on this record.** It asks first. Nobody is unlinked.
- **A former contact can be made active again,** which starts a new entry.
- **Ending a company on a contact** lists that company's records on which the person is an active contact, each with a tick, on by default, and ends them there on confirmation. A record the member may not change is listed with the reason and left as it is.
- **What "active" means** (drafted by this session, for Doug's review): only active contacts are offered by the composer, invited to sessions, sent a survey or an evaluation link, and used to file new mail on the record. A former contact's past conversations stay on the record.

### Mail

- **Matching.** The mail sync builds each record's addresses from the record's active contacts and every email entry they hold, current and ended (CD4). A new entry triggers the existing backfill of past mail for that address.
- **Writing to a contact.** The composer lists each active contact at their primary address, and lets the member pick another current address of that contact, shown with its label (CD1: a person picks; the application never picks by label). An ended address is never offered and never sent to. The send guard accepts any current address of an active contact.
- **Opt-out** stays where it is, per address in the CRM's built-in list, and applies to current values. Inferred, not tested: the CRM keeps an address's opt-out mark when the address leaves a contact, so an ended address made current again is still opted out. The build verifies this on a training record.
- **Members of the chapter** are still addressed only at their chapter mailbox (`cbmEmail`). A member's Contact Detail emails are their personal ones.
- **"Internal"** is unchanged: this chapter's own mail domain. Under CD2 another chapter's address on a member's contact is an outside address to this chapter.

### Doug's three cases, walked through

- **Claire Dorsett.** After task 1: a member opens her contact on the think[box] partner, adds `ced109@case.edu` as a second address; the sync reads it and backfills her past mail onto the partner's Communications tab. After the full build: her contact shows `claire.dorsett@case.edu` as primary and `ced109@case.edu` labelled "Sends from".
- **A company changes its mail domain.** A member uses Replace on each contact's address. The old address is ended and still matched; the new one starts. No bulk tool (CD9).
- **A contact changes company.** A member ends the old company on the contact and adds the new one. The form asks about the old company's records; on confirmation she becomes a former contact of the partner, her past conversations stay there, and her new mail is no longer filed there. Her old addresses, once ended, still identify her.

### Drafted by this session, not ruled

Doug was shown these on 12-14-26 with the complete draft and raised no objection; none is a ruling. Each is his to change at the stop named.

- The labels offered per kind (task 4's stop).
- What "active" means for a record's contacts, and that ending a company asks about that company's records (task 5's stop).
- A start date that is not known reads "Not known"; an inactive company link converts to an ended entry dated the day of the conversion (task 3's stop).
- Contact Detail is read and written under the organisation-wide key, with the member's access to the Contact as the gate (task 2's stop).

## Deliberately left out

- **Sharing a person's details between chapters** (CD2). A noted question for the chapter network work, `prds/chapter-network/`.
- **A bulk tool for a company's change of mail domain** (CD9).
- **Matching by date** (question 4, option C).
- **Any behaviour driven by a label, and any report or mailing list selected by label** (CD1).
- **Marketing sends to more than the primary address.** The mailing list, campaign email, text messages, calls and postcards keep using the primary current value.
- **Leads** (`CProspect`) keep one email, one phone and one address.
- **User Administration** is unchanged: a sign-in's own emails and phones are the User record's.
- **crm-test.** It is to be shut down (Doug, 12-06-26) and is not given the record type; the engine's feature detection keeps it working as today.

## Found on the way — for the coordinator, not part of this plan's tasks unless a task names it

1. `sessions/frontend/app.js:3285` and `directory/frontend/record.js:1568` decide "internal" by a hard-coded `@cbmentors.org`, not by `COMMS_INTERNAL_DOMAINS`. Wrong at every chapter but Cleveland.
2. `Contact.cPrimaryCompany` is a custom one-to-one link: a company can be the primary company of one contact only. The Workspace Directories' Contact View shows it and nothing in the application writes it. Task 6 moves that view to the engine; whether the link is retired is a separate decision.
3. The record contact form offers Title as editable, and the CRM drops it for a contact with no company (`Contact.title` is not stored). Task 4a replaces it with the title on the company entry.
4. `scripts/sandbox_adopt_email.py` replaces a contact's whole list of addresses with one entry.
5. `comms/service.add_contact_address` can clear the primary address's opt-out mark. Fixed in task 1.
6. `events/notify.py` checks the marketing opt-in but not the per-address opt-out.

## Tasks for the coordinator

Switch names are proposals; the coordinator may rename them. "The Association" is the test system. A change to a chapter's system is by script, dry run first, with Doug's go in words for each.

### 1. all-addresses

- **Name** — all-addresses (`feat/136-contact-details-all-addresses`).
- **What it delivers** — A member can add a second email address to a contact from the contact's form in Client, Partner and Funder Management, and mail from that address is filed on the contact's records, past mail included. Editing a contact's email or phone no longer discards the old value: it is kept as a further value of the contact. This repairs the Claire Dorsett case with no change to any chapter's system.
- **Touches** — new `core/contact_details.py` (only: read one contact's full lists by a single read; write a full list that keeps existing values); `comms/crm.py` (`build_scopes` reads every address of each record contact, one read per contact, re-read only when the contact's modified time has changed); `comms/service.py` (`_record_ref`, and `add_contact_address` keeps the opt-out and invalid marks); `sessions/details.py` (`save_details` sends the full lists); `mentoradmin/service.py`, `mentorprofile/service.py` (their Contact saves send the full lists); `sessions/frontend/app.js` and `sessions/frontend/ui-sessions.js` (an "Other email addresses" list with Add in the contact's Edit pop-up, calling the existing `POST /contacts/{id}/addresses`); `core/config.py`, `core/settings_registry.py` and the setup fixture; tests.
- **Depends on** — nothing.
- **Switch** — `CONTACT_ALL_ADDRESSES`, off by default, read per request by the web process and per pass by the worker. Off: today's behaviour exactly.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: the scope build includes a second address; a save of a changed primary sends the full list with the old value kept; `add_contact_address` keeps an opt-out mark; switch off sends what is sent today. First live step, on a training contact at the Association, verifies the two facts not yet verified live (live facts 2 and 3). Live check at the Association as a real non-administrator: add a second address to a training contact on a partner, send that partner mail from the second address, see it on the Communications tab after the next sync; change a contact's primary email and see the old one still listed.
- **Stop for Doug** — He reviews the Association check. On his go the switch goes on at Cleveland's production (web and worker), he adds `ced109@case.edu` to Claire Dorsett's contact, and confirms her mail appears on the think[box] partner.

### 2. record-type

- **Name** — record-type (`feat/136-contact-details-record-type`).
- **What it delivers** — The Association's CRM holds the Contact Detail record type, readable and writable by the application's organisation-wide key. Nothing uses it yet.
- **Touches** — new `scripts/plans/contact-detail.json`; new `scripts/migrate_contact_detail_roles.py` (the organisation-wide key's role only: create, read, edit and delete at *all*; merge-only; dry run unless told to apply); new `contact-detail-crm-handoff.md`. No application code.
- **Depends on** — nothing. May run beside task 1.
- **Switch** — none: nothing reads the record type until task 3, which is feature-detected and switched.
- **Changes to a chapter's system** — the Association's CRM: the plan `scripts/plans/contact-detail.json` by `scripts/apply_plan.sh bma`, dry run then the fingerprint; then `scripts/migrate_contact_detail_roles.py`. Additive.
- **Checks** — The applier's own read-back from metadata: the record type named `CContactDetail` with one `C`, every field as planned, each link on the intended side, no field built Read-only. As the organisation-wide key: a list read of Contact Detail answers 200. A custom field of type address and a link to three kinds of record (partner, funder, engagement) are read back as built.
- **Stop for Doug** — His go for the Association's CRM change before it is applied; no review after.

### 3. engine

- **Name** — engine (`feat/136-contact-details-engine`).
- **What it delivers** — An administrator can run *Check contact details now* in System Settings and see what it started and ended. Every contact at the Association has its entries after the conversion. An edit made in the CRM directly is adopted overnight and reported. No member screen changes yet.
- **Touches** — `core/contact_details.py` (grown into the engine: read, the actions, the copy to the built-in fields, the shared lookup, a record's contacts, the History values, feature detection); new `core/contact_details_check.py`; new `scripts/convert_contact_details.py`; `worker.py` (the nightly pass and its summary line; monitoring for a contact that never converges); `setup/` (the operation and its result list); `core/config.py`, `core/settings_registry.py`, the setup fixture; `core/action_log.py` vocabulary if a new action type is needed; tests.
- **Depends on** — 1 and 2.
- **Switch** — `CONTACT_DETAILS`, off by default; the worker reads it per pass. Off: the engine works from the built-in fields alone and the check does not run. Existing Contact Detail records stay and are harmless; when the switch goes on again the check adopts whatever changed meanwhile.
- **Changes to a chapter's system** — the Association's CRM: the conversion, `scripts/convert_contact_details.py`, dry run first; it creates Contact Detail records only and changes no Contact.
- **Checks** — Tests: each action writes the entry and the built-in fields; Replace keeps the old value as ended; the lookup prefers current over ended and the latest ended otherwise; the check adopts a built-in value with no entry and ends an entry with no built-in value, comparing as a reader would; a second conversion run creates nothing; page sizes never exceed 200. Live at the Association: the dry run's counts equal the contacts' values; after applying, a second dry run plans nothing; change a training contact's email in the CRM directly, run the check, see the old entry ended and a new one started in the report.
- **Stop for Doug** — He reviews the conversion's dry-run numbers for the Association and gives his go before it is applied.

### 4. contact-form

- **Name** — contact-form (`feat/136-contact-details-contact-form`).
- **What it delivers** — In Client, Partner and Funder Management a member sees a contact's emails, phones, postal addresses and companies as four lists with labels and dates, and uses Add, Correct, Replace, End and Make primary on each. The member sets the date an entry started or ended, which is today unless changed (CD12). Ended entries are listed apart. A staff administrator can remove an entry made by mistake.
- **Touches** — new `frontend/shared/contact-details.js` and `contact-details.css`; `sessions/details.py`, `sessions/router.py` (the endpoints for the actions, action-logged at the router with old and new values), `sessions/frontend/app.js`, `sessions/frontend/ui-sessions.js`, `sessions/frontend/styles.css`; `core/contact_details.py` (the actions accept a start date and an end date, and Correct may change them: CD12; current means no end date or one after today: CD13; both added after task 3 was released); `core/contact_details_check.py` (a planned end that has arrived, before the comparison: CD13); `sessions/CLAUDE.md`; tests, including the partner-and-funder-identical test and `ADDRESS_PAGES` in `tests/test_shared_address.py`.
- **Depends on** — 3.
- **Switch** — `CONTACT_DETAILS`. Off: the contact form is today's (with task 1's list where its switch is on).
- **Changes to a chapter's system** — none.
- **Checks** — Tests: each action stores the date the member gives and today when none is given; End accepts a date after today and the entry stays current until then; the check takes a value out of the built-in fields on the day its planned end arrives and does not adopt it again; a start date after today and a Replace date after today are refused; Correct changes a date and fills a start date that was not known; an end date before its start date is refused on the page and by the server in the same words; every action has an endpoint that records old and new values; Remove refuses a member who is not a staff administrator, in words; no button is disabled; the labels offered per kind. Live at the Association as a real non-administrator in each of the three teams: each action on a training contact, then the same contact read in the CRM shows the built-in fields holding the current values only.
- **Stop for Doug** — He reviews the form on a local copy before it is merged, then on the Association. The arrangement of the lists and the label lists are his to change here.

### 5. record-contacts

- **Name** — record-contacts (`feat/136-contact-details-record-contacts`).
- **What it delivers** — The Contacts tab of a partner, funder or client engagement lists active contacts and, apart, former contacts with their dates. Remove is replaced by End on this record. Ending a company on a contact asks about that company's records. A former contact can be made active again.
- **Touches** — `sessions/details.py`, `sessions/service.py` (every reader of a record's contacts goes through the engine: the contacts table, the composer's list, session attendees and invitations, the primary contact), `sessions/gcal.py`, `sessions/router.py`, `sessions/frontend/app.js`, `sessions/frontend/ui-sessions.js`; `evaluation/sending.py` and `feedback/sending.py` (recipients are active contacts); `sessions/CLAUDE.md`; tests.
- **Depends on** — 4 (the same files).
- **Switch** — `CONTACT_DETAILS`. Off: Remove unlinks as today. Stated plainly: a contact ended while the switch was on stays linked to the record, so with the switch off they show as a contact again until it is switched back on.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: End on a record never unrelates; a former contact is not offered by the composer, not invited and not sent a survey; ending a company lists only that company's records on which the person is active; a record the member may not change is named and left; the three applications behave alike. Live at the Association: end a training contact on a partner, see them under former contacts, see that new mail from them is not filed on the partner and past mail still is.
- **Stop for Doug** — He reviews the Contacts tab on the Association in all three applications.

### 6. lookups

- **Name** — lookups (`feat/136-contact-details-lookups`).
- **What it delivers** — A person who submits a public form, registers for an event, replies to a text message or is imported with an address or number the CRM knows only as ended, or only as a second value, is recognised as the contact they are. No second contact is created.
- **Touches** — `core/crm_upsert.py` (`find_create_or_fill` and `existing_mentor_profile` use the shared lookup; a null-fill of a phone or an address goes through the engine); `forms/info_request/orchestrator.py`, `forms/newsletter/orchestrator.py`, `forms/event_registration/orchestrator.py`; `campaigns/conversion.py`, `campaigns/imports.py`, `campaigns/send_report.py`, `campaigns/sms.py`, `campaigns/audience.py` (`_import_ids`); `events/service.py`, `events/member.py`; `ambassador/lookup.py`, `ambassador/delivery.py`, `ambassador/service.py`, `ambassador/referrals.py`; `core/mailing_sync.py` (the unsubscribe pull); `enrichment/runs.py`; tests, including one that fails on a new `find_one(` on `emailAddress` or `phoneNumber` outside the engine.
- **Depends on** — 3. Touches no file of tasks 4, 5 or 8, so it may run beside them.
- **Switch** — `CONTACT_DETAILS`. Off: each place looks up as it does today.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: each converted place finds a contact by an ended address and by a second address; current beats ended; an unknown address still creates a contact as today; the three places that compared with the primary only (`KnownIndex`, `contacts_for`, the STOP reply) now match any value. Live at the Association: submit the information request form with a training contact's ended address and see the request on that contact, with no new contact.
- **Stop for Doug** — no stop.

### 7. mail

- **Name** — mail (`feat/136-contact-details-mail`).
- **What it delivers** — Mail is filed on a record by every address, current and ended, of its active contacts. In the composer a member can pick another current address of a contact, shown with its label. An ended address is never offered or accepted.
- **Touches** — `comms/crm.py`, `comms/scopes.py`, `comms/service.py` (`_record_ref`, `contact_ref`, `lookup_address`, `add_contact_address` now through the engine), `comms/sync.py`; `frontend/shared/compose.js`; `directory/comms_router.py`; `directory/frontend/record.js` (`collectContactEmails` only); `sessions/service.py` (`_contact_row` only: the addresses offered); tests.
- **Depends on** — 5 (it changes `sessions/service.py` and relies on active contacts) and 8 (the Workspace Directories' contact page collects the composer's addresses in `directory/frontend/record.js`, which task 8 rewrites; task 7 then changes only that collection).
- **Switch** — `CONTACT_DETAILS`. Off: task 1's behaviour where its switch is on, else today's.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: the scope of a record holds every address of its active contacts and none of a former contact's; the send guard accepts a current second address and refuses an ended one in words; a new entry triggers the backfill. Live at the Association: with a training contact holding two current addresses, send to the second from the composer; receive mail from an ended address and see it filed.
- **Stop for Doug** — He reviews the composer's address choice on the Association.

### 8. other-screens

- **Name** — other-screens (`feat/136-contact-details-other-screens`).
- **What it delivers** — The Workspace Directories' Contact and Company pages, Mentor Administration's contact details and My Profile show and edit a contact's details with the same lists and actions. A member manages their own emails, phones and addresses in My Profile.
- **Touches** — `directory/views.py`, `directory/viewservice.py`, `directory/service.py`, `directory/frontend/record.js`, `directory/frontend/app.js`, `directory/CLAUDE.md`; `mentoradmin/service.py`, `mentoradmin/views.py`, `mentoradmin/frontend/app.js`, `mentoradmin/CLAUDE.md`; `mentorprofile/service.py`, `mentorprofile/frontend/`; `users/contact_link.py` (the phone it copies to a sign-in is the primary current phone, read through the engine); `analytics/records.py` (a company's contacts counted through the engine, so the count agrees with the Directories); tests, including `scripts/check_view_fields.py`'s markings.
- **Depends on** — 4 (the shared piece). Touches no file of tasks 5, 6 or 7.
- **Switch** — `CONTACT_DETAILS`. Off: each screen is today's.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: each screen's save goes through the engine and records old and new values where that application records history; My Profile always acts on the member's own contact; a staff-only field stays out of the Directories. Live at the Association: the same training contact shows the same entries in all four places; a member changes their own phone with Replace in My Profile and the old one is listed as ended.
- **Stop for Doug** — He reviews the four screens on the Association.

### 9. chapters

- **Name** — chapters (`feat/136-contact-details-chapters`).
- **What it delivers** — Boston, Finger Lakes and Cleveland's production have the record type, their contacts' entries, and the feature switched on. The guides say how it works.
- **Touches** — `email-management.md`, `communications-tab.md`, `data-model.md` (and its published twin, through `scripts/publish_docs.py`), `mentor-directory.md`, the affected training courses under `training/`; `DEPLOYMENT.md` (the switches); no application code.
- **Depends on** — 1 to 8, released and checked at the Association.
- **Switch** — `CONTACT_DETAILS` on per chapter, web and worker, after that chapter's conversion. Rollback is the switch off: the built-in fields have held the current values throughout, so nothing is lost.
- **Changes to a chapter's system** — for each of Boston (`scripts/apply_plan.sh boston`), Finger Lakes (inferred to be the target `scripts/apply_plan.sh` calls `lakeside`; the coordinator confirms) and Cleveland's production (the applier run inside the web container): the plan `scripts/plans/contact-detail.json`; `scripts/migrate_contact_detail_roles.py`; the conversion `scripts/convert_contact_details.py`. Each of the three steps on each system is a dry run first and needs Doug's go. Not crm-test.
- **Checks** — Per chapter: the read-back of task 2; the conversion's dry-run counts, then a second dry run that plans nothing; the worker's next nightly summary line; one real non-administrator opens a contact and sees its entries.
- **Stop for Doug** — His go per chapter, and his review of each conversion's dry-run numbers before it is applied. Cleveland's production last.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-14-26 18:42 | Claude (Claude Code) | Started. Ruling CD1. |
| 0.2 | 12-14-26 18:46 | Claude (Claude Code) | Ruling CD2. |
| 0.3 | 12-14-26 18:46 | Claude (Claude Code) | Facts from the code (two helpers' reports) and the list of facts to verify live. |
| 0.4 | 12-14-26 18:52 | Claude (Claude Code) | Ruling CD3, a history with start and end dates; question 3 overtaken. |
| 0.5 | 12-14-26 18:56 | Claude (Claude Code) | Ruling CD4 (taken from "continue", to be confirmed). |
| 0.6 | 12-14-26 18:59 | Claude (Claude Code) | Facts read live from the Association's CRM and from the CRM's source. |
| 0.7 | 12-14-26 21:29 | Claude (Claude Code) | Ruling CD5, companies get the same history. |
| 0.8 | 12-14-26 21:34 | Claude (Claude Code) | Ruling CD6, the Contact Detail record type in each chapter's CRM. |
| 0.9 | 12-14-26 21:35 | Claude (Claude Code) | Ruling CD7, Correct, Replace and End. |
| 0.10 | 12-14-26 21:36 | Claude (Claude Code) | Ruling CD8, a direct CRM edit is adopted as a change. |
| 0.11 | 12-14-26 21:37 | Claude (Claude Code) | Ruling CD9, no bulk tool for a change of mail domain. |
| 0.12 | 12-14-26 22:07 | Claude (Claude Code) | Ruling CD10, a record's contacts have a history; question 10 overtaken. |
| 0.13 | 12-14-26 22:13 | Claude (Claude Code) | Ruling CD11. The affected places, the options, the chosen design, what is left out, and the tasks for the coordinator. Complete draft. |
| 1.0 | 12-14-26 22:21 | Claude (Claude Code) | CD4 confirmed by Doug. "Where we stopped" removed; the drafted items listed with the stop at which each is reviewed. Finished. |
| 1.1 | 12-15-26 02:32 | Claude (Claude Code) | Ruling CD12, made after tasks 1, 2, 3 and 6 were released and task 4 was built: the member sets the start and end dates. The form, the engine's actions and task 4 changed to match. Task 5's End on this record and task 8's screens use the same pop-ups, so they follow. |
| 1.2 | 12-15-26 11:42 | Claude (Claude Code) | Ruling CD13: End accepts a planned end date after today. What "current" means, the nightly check's first step and task 4 changed to match. |
