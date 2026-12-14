# Plan — several emails, phones, companies and postal addresses per contact (#136)

Last Updated: 12-14-26 18:46 · Revision 0.2 — change log at the end. **Unfinished: a design in progress.**

## Where we stopped

- **Question last asked (question 3):** is more than one postal address per contact needed, and what is each used for? Options put: A, one address as today, with the company's address shown beside it; B, two fixed addresses (Home and Other); C, an open-ended list of labelled addresses in a record type of our own.
- **Decided:** CD1 (a label is a reminder for people; nothing acts on it). CD2 (contact details are kept separately in each chapter's system; sharing is left out).
- **Still open:** postal addresses; where the label is kept (the built-in lists with a label store, our own record type, or the application's database); how several companies are shown; the bulk tool for a company's change of mail domain; the roll-out order.
- **Facts not yet in this plan:** the table of every place the code reads or writes a contact's email, phone, address or company (two read-only helpers were running on 12-14-26); the live read-only check of what field types a custom record type may hold, and of the Company's own address fields.
- **Next question after question 3:** where the label on an email address is kept.

## The problem, in Doug's words (12-14-26)

- "How do we support contacts with multiple emails and phone numbers? Might as well add addresses and companies while we are at it...."
- "What happens if a company changes domains and all employees get new email addresses? Or a contact changes company?"
- "What about someone like me who has a large number of emails? I will eventually have one email from each association chapter. How would we store that and label which were which?"

The case that raised it: mail from Claire Dorsett of the think[box] partner is sent from `ced109@case.edu` while she signs as `claire.dorsett@case.edu`. The mail sync files a message on a record only when an address on the message matches an address on one of the record's contacts, and the application's forms hold one address per contact.

## Facts

From the kickoff prompt, `coordination/kickoff/136-contact-details.md` (read by the coordinator on 12-14-26; **not yet verified again by this session**): the Email Address and Phone Number record types take no custom field; a phone has a kind and an email has no label; one Email Address record is shared by every record using the address; a Contact links to several companies with a title and an inactive mark per company; a Contact has one postal address field; the mail sync already matches every address a contact holds; the record contact forms show one email, one phone, one address and one company.

## Rulings

- **CD1 (12-14-26 18:42).** What a label on an email address must do. Doug: "a". Option A: the label is a reminder for people, shown beside the address wherever a contact's addresses are listed. Nothing behaves differently because of it. The built-in primary mark stays the only thing the application acts on (the address written to); every other address is used only to match incoming mail. Accepted cost: the application never picks an address by its label, and no report or mailing list selects by label.
- **CD2 (12-14-26 18:46).** Contact details across chapters. Doug: "a". Option A: each chapter's system holds the emails, phones, companies and addresses its own people enter for a contact. Nothing is shared or copied between chapters by this topic. Accepted cost: a person known to several chapters is maintained separately in each. Sharing is deliberately left out and is a noted question for the chapter network work (`prds/chapter-network/`).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-14-26 18:42 | Claude (Claude Code) | Started. Ruling CD1. |
| 0.2 | 12-14-26 18:46 | Claude (Claude Code) | Ruling CD2. |
