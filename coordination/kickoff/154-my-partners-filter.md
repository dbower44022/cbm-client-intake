# Kickoff · 154 — "My partners" and "My funders" on the two lists

Last Updated: 12-22-26 12:57 · Revision 0.1 — change log at the end.

## The request, in Doug's words (12-22-26)

"Add a "mine" filter to the Partner Management and Funder Management lists. Today each list shows every partner or funder the person may read, with a Partner Manager or Funder Manager column but no way to narrow it to their own. Doug decided on 12-20-26 to add one. Behaviour: on the list at /partnersessions add a filter choice "My partners", and on the list at /sponsorsessions a choice "My funders". The choice shows only the records where the signed-in person is the record's manager or one of its additional managers. The list still opens showing all records, as it does today; the choice is off until the person picks it, and it sits with the existing Status filter and search. One shared change in the shared partner and funder engine, not two copies. Add tests for: a manager sees their own records with the choice on; an additional manager sees the records they help manage; a person who manages none sees an empty list with a plain message, not an error; the choice off shows every record as before. Update the user guides for Partner Management and Funder Management, and note in the release notes that the training courses "Partner Management — looking after your partners" and "Funder Management — looking after your funders" will gain a step for it in section 1. Ship through the normal release path; report the release number when it reaches Central."

## What is known

- Both lists are one engine (`sessions/`, `DomainConfig`); Partner and Funder Management never differ (Doug, 10-11-26).
- Every grid declares its filters to the shared toolbar (`UI-STANDARDS.md` UI-31): the choice is one more declared filter, not a control of its own.
- Managers are `CMentorProfile` records, matched in Python to the signed-in person (`sessions/CLAUDE.md`), never by a query on the assigned user.
- The production central system follows the `release` branch: a release reaches it with the chapter release, first on 01-04-27.

## To settle

Nothing for Doug. One task for one helper, no switch asked for; members see it, and this request is Doug's yes to the behaviour. The release is reported to him before it goes out (PI6).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 12:57 | Claude (Claude Code, coordinator) | First version, from Doug's message. |
