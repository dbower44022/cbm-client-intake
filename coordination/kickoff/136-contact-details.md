# Kickoff prompt — several emails, phones, companies and postal addresses per contact (design session)

Last Updated: 12-14-26 18:21 · Revision 0.3 — change log at the end.

Doug starts this design session by opening a new Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and typing: `Role: design session. Topic: 136-contact-details. Read coordination/design-session.md, then coordination/kickoff/136-contact-details.md, and begin.` The session reads everything below the line.

---

Role: design session. Topic: 136-contact-details. Read coordination/design-session.md.

Operating mode: DETAIL.

## What this session is for

Doug wants contacts to hold several emails, several phone numbers, several companies and several postal addresses, with a way to say which is which. This session analyses the problem and produces a plan. **It writes no application code and changes no live system.** Its one deliverable is a plan document, `prds/136-contact-details-plan.md`, with Doug's rulings recorded word for word, the phases, and the stopping points, ready for a separate build session.

Work the way Doug works: one question per reply, each option with its benefit and its weakness, one recommendation with its cost, then stop. When he says "discuss" or "define", gather his requirements before proposing. Use full terms, define any named thing before asking about it, and read the time from `date` for every reply. Never use a popup question widget.

The session that wrote this prompt is the coordinator ("Project cleanup and subagent coordination"). It assigns every version number and every `OPEN-ITEMS.md` number and merges to `main`. This session does not push, does not edit the root `CLAUDE.md`, `CHANGELOG.md`, `pyproject.toml`, `uv.lock` or `OPEN-ITEMS.md`, and works in the worktree `~/work/136-contact-details-design` (never inside Dropbox) on the branch `design/136-contact-details`. If `coordination/` is not yet on `origin/main`, read its files from `~/Dropbox/Projects/cbm-client-intake/coordination/`. When the plan is ready it reports to Doug, who tells the coordinator "136 is ready".

## How the question arose (12-14-26)

Doug reported that mail with his partner "Case Western Reserve University's Think[box] Center for Innovation and Entrepreneurship" was missing from the partner's Communications tab on Cleveland's production system. The mail sync was healthy. The cause: the correspondent, Claire Dorsett, signs her mail `claire.dorsett@case.edu`, but her university sends it from `ced109@case.edu`, and the sync files a message on a record only when an address on the message exactly matches an address on one of the record's contacts. Doug added her to the partner with `claire.dorsett@case.edu` ("That is what most people will recognize and want to use"), which still does not match her mail. The contact needs both addresses, and the application's forms offer one.

Doug then widened the question, in his words:

- "How do we support contacts with multiple emails and phone numbers? Might as well add addresses and companies while we are at it...."
- "What happens if a company changes domains and all employees get new email addresses? Or a contact changes company?"
- "What about someone like me who has a large number of emails? I will eventually have one email from each association chapter. How would we store that and label which were which?"
- On the first three options offered (plain list, a companion label field, a fixed hint): "None of those sound good."
- On option D below: "I don't hate D, but will need more details."
- On the customer relationship management system's limits: "I find this to be a crazy lack of functionality for espocrm."

## Facts established — verify any you build on

Read from the Association's live customer relationship management system (EspoCRM 10.1.5) on 12-14-26, read-only, by a scratch script that only reads `Metadata`:

- `scopes.EmailAddress` and `scopes.PhoneNumber` are both `customizable: false`. No custom field can be added to either through the administration screens. Doug asked why a label is not simply added to Email Address; this is the reason.
- `EmailAddress` fields: `name`, `lower`, `invalid`, `optOut`, `primary`. `PhoneNumber` adds `type` (an enum: Mobile, Office, Home, Fax, Other) and `numeric`. So a phone has a kind and an email has no label.
- One Email Address record is shared by every record that uses the address (a sign-in and its Contact, a Contact and its Company, two people on one mailbox, a lead and the Contact it becomes).
- `Contact.links.accounts` is `hasMany` to Account with link columns `role` (a job title per company, 100 characters) and `isInactive`. A contact can belong to several companies with one primary.
- A Contact has exactly one address-type field, `address`.

Read from this repository's code on 12-14-26:

- The mail sync already matches every address a contact holds: `comms/crm.py:_contact_addresses` reads `emailAddress` and every entry of `emailAddressData`. A new address on a contact triggers a targeted backfill of past mail for it (`comms/sync.py:sync_mailbox`, `new_addresses`); the scopes are rebuilt at least hourly (`comms/scopes.py`).
- The record contact forms deliberately skip the multi-value data: `sessions/details.py` excludes `emailAddressData`, `phoneNumberData` and the address maps. So members see and save one email, one phone, one address and one company. Members never sign in to the customer relationship management system (Doug's rule, 12-08-26), so nobody can enter a second value today.
- User Administration already reads and writes several emails and phones for a sign-in (`users/service.py`, `users/frontend/edit.js`); it is the nearest worked example of the form.
- The public forms and staff screens find a contact by email through `core/crm_upsert.find_create_or_fill`; mailing lists, opt-outs and duplicate checks read the built-in email list.
- The central system's chapter record (`central/store.py`) holds each chapter's name, abbreviation and web addresses, but not its mail domain.
- Each chapter runs its own separate system. A member's chapter mailbox is `CMentorProfile.cbmEmail` in that chapter's system. Nothing copies a contact from one chapter's system to another.
- `COMMS_INTERNAL_DOMAINS` is one chapter's own mail domain; an address at another chapter's domain is an outside address to it.

## The options discussed, and where the discussion stood

- **A. The built-in lists, shown in the forms.** Several emails and phones with one primary, several companies with a title each. No change to any chapter's system. No label on an email; one postal address.
- **A with worked-out chapter labels.** As A, and an address at a chapter's mail domain is shown with that chapter's name. Needs the mail domain on the central chapter record. Only chapter addresses get a label.
- **B. A companion field on the Contact holding the labels,** maintained by the application. Built on every chapter's system. Doug did not like it.
- **C. Our own record type for a contact's emails** ("Contact Email"): address, label, primary, note; copied into the built-in list. Emails only.
- **D. One record type for every way to reach a contact** ("Contact Detail"): kind (Email, Phone, Postal address), value, label from a short list per kind, primary per kind, note; the application copies emails and phones into the built-in lists and the primary address into the built-in address field, so the sync, opt-outs, mailing lists, duplicate checks and public forms keep working. A one-time conversion of existing contacts per chapter. Access follows the Contact, granted by script on every role. Companies stay on the built-in link.
- **E. Labels in the application's own database,** keyed by contact and address. No change to any chapter's system; the label is outside the system of record and in no report there.
- **F. Fixed named fields on the Contact** (Work email, Personal email, Sends-from email, Mobile, Office, Home address, Work address). Ruled out by Doug's own case: one address per chapter cannot be a fixed set of fields.

**The coordinator's recommendation when the discussion stopped: D, with a chapter address's label filled in automatically from its mail domain.** Reasons: Doug's case shows labels are needed in general, the number of addresses is open-ended, and D is the only option that also gives more than one postal address. **Its cost, stated honestly:** the largest build; a second copy of every email and phone that must be kept in step with the built-in lists; a conversion on every chapter's system; a grant on every role. The coordinator also told Doug that his two change cases (a company changes domains; a contact changes company) are already covered by what the customer relationship management system stores, once the forms show it, and that this weakens the case for D: only a label on an email and more than one postal address truly need new construction. Doug has not chosen. Treat the recommendation as an input, not a decision, and test it.

## What this session must analyse before it recommends

1. **Every place a contact's email, phone, address or company is read or written** in this repository: the record forms of Client, Partner and Funder Management, the Contacts and Companies directories and their record pages, My Profile, Mentor Administration, User Administration and its sign-in-to-Contact copy (`users/contact_link.py`), the five public forms and their orchestrators, event registration, the composer and quick mail, Marketing Management (leads, lists, imports, the mailing list copy in `core/mailing_sync.py`), Analytics, the calendar invitations, Documents grants, the birthday panel, and the scripts under `scripts/sandbox` and `scripts/hubspot`. A table of them, with what each would have to change under A and under D, is the core of the analysis. Delegate the search to a read-only helper and keep the conclusion.
2. **The copy between our record and the built-in fields under D:** which side is the authority, what happens when an administrator edits a contact in the customer relationship management system directly, how a difference is found and reported (a reconciliation that names what differs, per the repository's rule that a loop which never converges must name itself), and whether a formula or a hook in the customer relationship management system could do the copy instead of the application. Check live, read-only, whether a custom record type may hold a field of type `email`, `phone` or `address`, and what each stores.
3. **Whether a lighter design gets the same result:** for example the built-in lists as the authority, with our own record holding only the label and the note for an address (a label store inside the system of record, not a second copy of the value), and a separate small record type only for additional postal addresses. Compare it with D on build size, on what can go out of step, and on reports.
4. **The mail consequences:** matching, the composer's choice of address, an address marked invalid after a domain change, opt-outs per address, the rule that members of a chapter are addressed only at their chapter mailbox, and what "internal" means once a member's contact holds other chapters' addresses.
5. **Doug's three cases, each walked through screen by screen** under the leading designs: Claire Dorsett with a signature address and a sending address; a company that changes its mail domain for every employee (is a bulk tool wanted?); a contact who moves from one company, partner or funder to another (what happens to their place among the old record's contacts and to their past conversations).
6. **Several companies per contact:** how the forms show the built-in list, the title per company, the inactive mark, the primary, and how this meets the existing rules for creating and reusing a company (`core/crm_upsert`, the company-name rulings of 10-30-26).
7. **Members across chapters.** Doug will hold one address per chapter. Decide with him whether a member's contact details are kept separately in each chapter's system or shared, and say plainly that sharing is a far larger piece of work that belongs to the chapter network arc (`prds/chapter-network/`). The coordinator noted this question and did not ask it.
8. **The roll-out:** every chapter's system (Cleveland production, the Association, Boston, Finger Lakes, crm-test until it is shut down) by script only, never by hand; the conversion's dry run; a feature switch, off by default, switched on first at the Association; the order of phases so that the Claire Dorsett case is fixed early; what a rollback is.

## Rules that bind the plan

Read the root `CLAUDE.md`, `UI-STANDARDS.md` (with the Read tool, before proposing any screen), `sessions/CLAUDE.md`, `users/CLAUDE.md`, `mysettings/CLAUDE.md` and `prds/chapter-network/crm-update-runbook.md`. In particular: a change to a chapter's system is a plan applied by `scripts/apply_plan.sh`, dry run first, only with Doug's go in words; a field the application writes is never built Read-only; a new field is feature-detected from metadata; every write in the staff applications records old and new values for the History tab; Partner Management and Funder Management never differ; no button is ever greyed out; a list page size never exceeds 200; no account or record is ever created by hand in the customer relationship management system.

## The deliverable

`prds/136-contact-details-plan.md`, with a "Last Updated" line (MM-DD-YY HH:MM, read from `date`), a revision number and a change log, containing: the problem in Doug's words; the facts, each marked verified or inferred; the table of affected places; the options with benefit and weakness; Doug's rulings, numbered CD1 onward, each quoted; the chosen design; what is deliberately left out; and, as its last section, "Tasks for the coordinator" in the fixed form of `coordination/design-session.md`. Commit it on the branch and stop; do not push.

**Start** by reading the files named above, then give Doug a first reply with the time, the operating mode and the loaded `CLAUDE.md` files, a five-line statement of what you understand the problem to be, and your first single question.

---

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-14-26 18:21 | Claude (Claude Code) | Started by one typed line, not by pasting this file. |
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Renamed and moved to `coordination/kickoff/136-contact-details.md`; the role line, the topic's names and the plan's fixed last section follow `coordination/` (rulings CO1 to CO5). |
| 0.1 | 12-14-26 17:43 | Claude (Claude Code) | First version, written by the coordinator session at Doug's request so the design discussion and plan stay out of that session. |
