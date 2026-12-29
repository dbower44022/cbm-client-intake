# Kickoff · 155 — Enter one lead by hand in Marketing Management

Last Updated: 12-22-26 12:57 · Revision 0.1 — change log at the end.

## The request, in Doug's words (12-22-26)

"Let a marketer enter a single lead by hand in Marketing Management. Today a lead arrives only by a file import, a public form or a postcard scan; there is no way to add one business someone mentions in conversation. Doug asked for this on 12-20-26. Behaviour: a "+ New lead" button on the Leads tab's toolbar opens a form with Business name (required), Website, Email, Phone, the address with postal code, the person's first and last name, and Lead Source with a new choice "Entered by hand". Saving applies exactly the rules a one-row import applies, through the same code, not a copy: the already-known check (company by name and postal code, company by website, contact by email), which marks the lead Already known rather than refusing it; entering at Qualified only with a website or an email, otherwise Unqualified; the qualification level computed after the write; the lead's code minted as for any new lead. The lead is written as the signed-in user and opens on its own page after saving. A business name the chapter already holds as a lead asks before making a second. Add tests for: a lead with a website enters Qualified; one with only a name enters Unqualified; one matching a known company is marked Already known; a duplicate lead name asks first. Update the Marketing Management user guide, and note in the release notes that the training course "Marketing — finding and qualifying leads" will gain a step for it. Propose the plan first and wait for Doug's approval before building."

## What is known

- The prospect marketing arc is bound by `prds/prospect-marketing/rulings.md`, append-only; one session on that arc at a time.
- `Lead Source` is a CRM list: a new choice, "Entered by hand", is a change on every chapter's CRM, dry run first, each with Doug's go.

## To settle

1. The plan itself, for Doug's approval before any building (his words).
2. Whether this touches ruling 48, which says the staff screens that create records are not an outside source and create no lead. This request makes a lead from a staff screen, so the ruling needs a new line; Doug's request decides the behaviour, the plan writes the ruling.
3. Whether a lead may be entered before the CRM has the new Lead Source choice: detect it and say so, or wait.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 12:57 | Claude (Claude Code, coordinator) | First version, from Doug's message. |
