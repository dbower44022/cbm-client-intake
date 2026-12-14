# CLAUDE.md — the Workspace Directories (`directory/`)

Last Updated: 12-14-26 02:30 · Revision 0.5 — change log at the end.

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

**The four grids are on the grid standard (UI-31, `prds/grid-standard-plan.md`; converted 12-14-26), in one version whatever the UI switches say.** `app.js` declares the toolbar to the shared piece (`frontend/shared/gridbar.js`) and writes no filter control, count, Clear, drop-down or "nothing found" of its own; a guard test fails if it does.

- **The filters are declared at run time** (`dirFilters`) from the fields the session names: `config.py`'s `filters`, resolved against the CRM by `service.filters`. A field holding several values on one record (`multi`) is tick boxes, or a narrowing list above 24 choices; a field holding one value (`enum`) is a single-choice list whose "no filter" choice is the config's `filter_all_labels` words; a Yes or No field (`bool`) is a single-choice list. Each has the CRM's own label, visible.
- **The CRM searches, filters, sorts and counts.** `GET …/records?q=&words=1&filters=<JSON>&sort=&page=&pageSize=100`: `filters` is the declared filters that are on, each a list of values, or true or false; `words=1` is always sent and matches every word in some stored text column the grid shows (`service._shown_search_fields`, `_word_where`); `allTotal` is the whole list's size, for "12 of 184 companies".
- **The list scrolls and never pages (UI-22).** The first 100 rows, then the next page of 100 as the member nears the end (`loadMore`, `CBMGridBar.scrollLoad`); a page size is never above the CRM's 200. The list scrolls inside its own box, so the toolbar, the headings and the preview stay in place (`#mainView` is a column that fills the window). After an edit only that row is read again (`reloadRow`), so the member keeps their place.
- **A staff-only field stays out of all of it.** `service.STAFF_ONLY_FIELDS` is left out of the columns, of the search fields and, since the conversion, of `service.filters`; and `service._where` applies only a filter the grid declares, so a name sent by hand never reaches the CRM.
- **The record pages' tables and a company's contacts in the View pop-up** (Events, Contacts, Communications; `record.js`'s `fitGrid` and `gridDrawn`) have the same toolbar with no filter: the count and Options ▾. An empty table says so through the toolbar, in the table's place.
- The preview splitter is the page's own, untouched.

**Check:** `uv run python scripts/check_view_fields.py`, where the CRM settings are set, lists any Account field that is neither shown nor left out.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.5 | 12-14-26 02:30 | Claude (Claude Code) | The four grids, the record pages' tables and a company's contacts converted to the grid standard: declared filters, scroll-loading, one version; a staff-only field kept out of the filters. |
| 0.4 | 12-13-26 01:19 | Claude (Claude Code) | The grids' search and filters (v0.442.0, v0.453.0); the field check's address and currency parts. |
| 0.3 | 12-11-26 23:07 | Claude (Claude Code) | The Company screen's remaining Account fields placed, approved by Doug 12-11-26 (v0.440.0). |
| 0.2 | 12-11-26 20:53 | Claude (Claude Code) | The Contact record's designed View screen, approved by Doug 12-11-26 (v0.439.0). |
| 0.1 | 12-10-26 03:50 | Claude (Claude Code) | Created with the Company record's designed View screen (UI_PILOT, phase 5). |
