# CLAUDE.md — the Workspace Directories (`directory/`)

Last Updated: 12-13-26 01:19 · Revision 0.4 — change log at the end.

Loaded when a session works in this folder. The root `CLAUDE.md` keeps the rules other packages rely on; `UI-STANDARDS.md` keeps every user interface rule.

## Designed View screens (UI-25)

A record type's View screen is declared in `directory/views.py`, never generated from the CRM's layout, and served by `directory/viewservice.py` at `GET /directory/<kind>/api/records/{id}/view` while `UI_PILOT` is on. Its Edit pop-up saves through `PUT …/view`, which writes only the editable fields the View screen shows and the address parts.

**The Company record (Account)**, the pilot of `prds/ui-standards-build-plan.md` phase 5. Header: the name, Client status as the chip, and Company type, Industry sector and Business stage as the key facts. Groups, in reading order:

- **How to reach them:** Phone (*Always shown*, "Missing: phone number" when empty), Email (*Shown when filled*), Website (*Always*), Address (*Always*, one block), Primary contact (a link) and LinkedIn page (*Shown when filled*).
- **Online:** Facebook, Instagram, X (Twitter), TikTok, YouTube (*Shown when filled*).
- **The company:** Company type (*Always*, "Missing: company type"), Client status, Industry sector (*Always*), Business stage, Industry, Organization type, Parent company (a link), Target population, Managed by (all others *Shown when filled*).
- **As a client:** Client profile, Applicant since, Client notes (*Shown when filled*).
- **As a partner:** Partner organization type, Liaison (a link), Partner notes (*Shown when filled*); Public announcements allowed (*Always*, Yes or No).
- **As a funder:** Sponsorship level, Sponsorship start date, Renewal date, Annual pledge (money), Funder notes (*Shown when filled*).
- **Marketing:** Funnel stage, Entry stage, Outreach campaign, Campaign (*Shown when filled*).
- **About the company:** Notes (*Shown when filled*), full width.
- **People:** the contacts, summed up, with a button to the Contacts tab.
- **Record:** Created, Created by, Last changed, Changed by (*Always*), last and muted.

A group shows only when one of its fields has a value; As a client, As a partner and As a funder show only on a company of that type (Company type Client, Partner or Sponsor), on the screen and in the Edit pop-up. Rich text notes show as plain text and are edited in Client, Partner and Funder Management, never in this Edit pop-up; the pledge and the links are shown only.

Left out on purpose, with the reason in `views.py`: name (the header's title), shippingAddress, type, sicCode, teams, assignedUsers, cIndustrySubsector (its only choice is a placeholder), isLocked, originalLead, target lists, contactRole and contactIsInactive (computed). Doug approved the whole arrangement 12-11-26.

**The Contact record (Contact)**, approved by Doug 12-11-26. Header: the whole name in one line (salutation, first, middle and last name, suffix), with "goes by" for a preferred name; Funnel stage as the chip; Contact type, Company and Role at the company as the key facts. Groups, in reading order:

- **How to reach them:** Email (*Always*, "Missing: email"), Phone (*Always*), Preferred contact method, Address (one block), LinkedIn, Meeting preference, Notification preference, Do not call (shown only when set); the rest *Shown when filled*.
- **At the chapter:** Contact type (*Always*, "Missing: contact type"), Company (*Always*, a link to its page), Role at the company, Looked after by, Mentor profile, Partner profile, Funder profile (the last two open in their own tab), Client, Referred by, How they heard of us, Employment status; the rest *Shown when filled*.
- **Marketing:** Funnel stage, Entry stage, Lead code, Outreach campaign, Campaign (*Shown when filled*); Marketing opt-in and SMS opt-in (*Always*, Yes or No).
- **Agreements:** one line, *Always*: "All accepted" or the ones pending; edited as the three boxes.
- **Personal:** Birthday (month and day), Spouse, Personal profile (*Shown when filled*).
- **Notes:** Notes (*Shown when filled*), full width.
- **Record:** as on the Company.

Left out on purpose, with the reason in `views.py`: the name and address parts (combined), the CRM's own Account fields, the CRM's computed fields, target lists, the original lead, teams and assigned users.

**The grids' search (UI-31, `UI_GRIDS`, v0.442.0 and v0.453.0).** The grids are paged on the server, so the search runs there: `GET …/records?words=1` (sent only with the switch on) matches every word in some stored text column the grid shows (`service._shown_search_fields`, `_word_where`) and returns `allTotal` for "12 of 184 companies, filtered". Filters are drop-down lists marked in place, with one Clear filters button; the member's filters are remembered by the shared grid.

**Check:** `uv run python scripts/check_view_fields.py`, where the CRM settings are set, lists any Account field that is neither shown nor left out.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.4 | 12-13-26 01:19 | Claude (Claude Code) | The grids' search and filters (v0.442.0, v0.453.0); the field check's address and currency parts. |
| 0.3 | 12-11-26 23:07 | Claude (Claude Code) | The Company screen's remaining Account fields placed, approved by Doug 12-11-26 (v0.440.0). |
| 0.2 | 12-11-26 20:53 | Claude (Claude Code) | The Contact record's designed View screen, approved by Doug 12-11-26 (v0.439.0). |
| 0.1 | 12-10-26 03:50 | Claude (Claude Code) | Created with the Company record's designed View screen (UI_PILOT, phase 5). |
