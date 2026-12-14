# Plan — several emails, phones, companies and postal addresses per contact (#136)

Last Updated: 12-14-26 18:46 · Revision 0.3 — change log at the end. **Unfinished: a design in progress.**

## Where we stopped

- **Question last asked (question 3):** is more than one postal address per contact needed, and what is each used for? Options put: A, one address as today, with the company's address shown beside it; B, two fixed addresses (Home and Other); C, an open-ended list of labelled addresses in a record type of our own.
- **Decided:** CD1 (a label is a reminder for people; nothing acts on it). CD2 (contact details are kept separately in each chapter's system; sharing is left out).
- **Still open:** postal addresses; where the label is kept (the built-in lists with a label store, our own record type, or the application's database); how several companies are shown; the bulk tool for a company's change of mail domain; the roll-out order.
- **Facts still to verify live, read-only (none read yet):** the six questions listed under "Facts — to verify live". The full table of places is still to be laid out in this plan; its findings are under "Facts — from the code".
- **Next question after question 3:** where the label on an email address is kept.

## The problem, in Doug's words (12-14-26)

- "How do we support contacts with multiple emails and phone numbers? Might as well add addresses and companies while we are at it...."
- "What happens if a company changes domains and all employees get new email addresses? Or a contact changes company?"
- "What about someone like me who has a large number of emails? I will eventually have one email from each association chapter. How would we store that and label which were which?"

The case that raised it: mail from Claire Dorsett of the think[box] partner is sent from `ced109@case.edu` while she signs as `claire.dorsett@case.edu`. The mail sync files a message on a record only when an address on the message matches an address on one of the record's contacts, and the application's forms hold one address per contact.

## Facts

From the kickoff prompt, `coordination/kickoff/136-contact-details.md` (read by the coordinator on 12-14-26; **not yet verified again by this session**): the Email Address and Phone Number record types take no custom field; a phone has a kind and an email has no label; one Email Address record is shared by every record using the address; a Contact links to several companies with a title and an inactive mark per company; a Contact has one postal address field; the mail sync already matches every address a contact holds; the record contact forms show one email, one phone, one address and one company.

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

## Facts — to verify live (read-only, on the Association's system)

1. Does a list read of contacts return `emailAddressData` when the request did not ask for it? (Decides fact 1.)
2. Does an `equals` filter on `emailAddress` match an address that is not the contact's primary? The same for `contains`, and for `phoneNumber`.
3. What does a save of `emailAddress` alone do to a contact that holds several: is the old primary kept as a second address, or removed? The same for `phoneNumber`. (Needs a write, so on a training record only, with Doug's go.)
4. May a record type of our own hold a field of type phone, and what does it store?
5. The Company's own address fields, and whether a second field of type address can be added to the Contact.
6. What `cPrimaryCompany` is, and what keeps it in step with the built-in company.

## Rulings

- **CD1 (12-14-26 18:42).** What a label on an email address must do. Doug: "a". Option A: the label is a reminder for people, shown beside the address wherever a contact's addresses are listed. Nothing behaves differently because of it. The built-in primary mark stays the only thing the application acts on (the address written to); every other address is used only to match incoming mail. Accepted cost: the application never picks an address by its label, and no report or mailing list selects by label.
- **CD2 (12-14-26 18:46).** Contact details across chapters. Doug: "a". Option A: each chapter's system holds the emails, phones, companies and addresses its own people enter for a contact. Nothing is shared or copied between chapters by this topic. Accepted cost: a person known to several chapters is maintained separately in each. Sharing is deliberately left out and is a noted question for the chapter network work (`prds/chapter-network/`).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-14-26 18:42 | Claude (Claude Code) | Started. Ruling CD1. |
| 0.2 | 12-14-26 18:46 | Claude (Claude Code) | Ruling CD2. |
| 0.3 | 12-14-26 18:46 | Claude (Claude Code) | Facts from the code (two helpers' reports) and the list of facts to verify live. |
