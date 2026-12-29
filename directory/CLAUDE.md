# CLAUDE.md — the Workspace Directories (`directory/`)

Last Updated: 12-22-26 16:26 · Revision 0.9 — change log at the end.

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
- **A search too long for one web address is read in parts** (#162): every word against every searched column is about 165 characters a pair, and a web server refuses an address over about 8,000. `list_records` then reads the words in groups (`core.long_lists.and_groups`), keeps the ids in all of them, and walks the list in the CRM's own order, so the rows, the order and the total are those of one read. A search needing more than `SEARCH_READS_MAX` reads comes back empty with `message`, shown in the grid's place. Never search fewer columns to make it fit.
- **The list scrolls and never pages (UI-22).** The first 100 rows, then the next page of 100 as the member nears the end (`loadMore`, `CBMGridBar.scrollLoad`); a page size is never above the CRM's 200. The list scrolls inside its own box, so the toolbar, the headings and the preview stay in place (`#mainView` is a column that fills the window). After an edit only that row is read again (`reloadRow`), so the member keeps their place.
- **A staff-only field stays out of all of it.** `service.STAFF_ONLY_FIELDS` is left out of the columns, of the search fields and, since the conversion, of `service.filters`; and `service._where` applies only a filter the grid declares, so a name sent by hand never reaches the CRM.
- **The record pages' tables and a company's contacts in the View pop-up** (Events, Contacts, Communications; `record.js`'s `fitGrid` and `gridDrawn`) have the same toolbar with no filter: the count and Options ▾. An empty table says so through the toolbar, in the table's place.
- The preview splitter is the page's own, untouched.

**Check:** `uv run python scripts/check_view_fields.py`, where the CRM settings are set, lists any Account field that is neither shown nor left out.

## A contact's emails, phones, postal addresses and companies (#136, task 8)

Behind `CONTACT_DETAILS`, and only where the CRM has the Contact Detail record type (`core.contact_detail_lists.lists_on`). Off, every screen here is as it was. The lists, their labels, the six actions, the words and the endpoints are `core/contact_detail_lists.py`'s; the page script is the one shared piece, `frontend/shared/contact-details.js`. Never write a second list, label list or action here.

- **The Contact View screen** (`viewservice._contact_details`, marked `details=True` on `CONTACT_VIEW`): Email, Phone and Address show the primary value as before, each followed by the contact's other current ones under their own label ("Work email", "Home phone", "Seasonal address"; "Other email" with no label). Company and Role at the company come from the primary current company entry, followed by the other current companies ("Other company", with the title); `cPrimaryCompany` and `title` are not shown then. A **History** group, before Record, holds every ended entry as text with its two dates, never a compose link: nothing is sent to an ended address.
- **Its Edit pop-up** has no Email, Phone, Address or Role box: `REPLACED_FIELDS`. They are changed in the lists' own pop-up, opened by **Change contact details** in Other actions ▾ (`record.js` `openContactLists`, the piece's `CBMContactDetails.open`). An action's pop-up never opens over the lists' pop-up: it closes and comes back.
- **A save that still sends one email, phone or address** (a page opened before the switch, the older pop-up) goes through the engine: `detail_lists.save_single_values` in `service.save` and `viewservice.save_view_edit`. A changed value is a Replace, so the old one is kept as ended. The router records its old and new values.
- **The Company page's people** come from the engine (`service.company_people`): the contacts with a current company entry naming the company, each with their title there, then the former ones with their dates, in one table (columns Title and At the company, added by `record.js`). The selected person's preview has **Change contact details**. Analytics counts a company's contacts the same way (`analytics/records.py` `_company_people`).
- **The older pop-up and preview** (`service.detail`, `_with_contact_lists`): the same for reading as two panels, "Other emails, phones, addresses and companies" and "History", each field marked `detail`; the Edit form loses the same boxes; the grid's View pop-up has **Change contact details**. `record.js` `collectContactEmails` skips `detail` fields: the composer's addresses stay the record's own until task 7.
- **Endpoints**, on the Contacts and Companies directories only (never Mentors or Partners): `GET|POST /contacts/{contact_id}/details`, `PUT|DELETE …/{entry_id}`, `POST …/{entry_id}/replace|end|primary`, `GET …/details/companies`, `GET …/{entry_id}/records`. The member's own read of the Contact is the gate; Remove is for a staff administrator and says so; every action is in the action history (`Directories`, on the Contact) with old and new values.
- **Ending a company asks about that company's records** (task 5's rule), here as in Client, Partner and Funder Management: the pages pass `companyRecords`.
- **A staff-only field stays out**: the lists send an entry's own fields and nothing of a record, and the Mentors directory has no lists.
- **The field check** covers the record type too: `views.CONTACT_DETAIL_VIEW` marks every Contact Detail field as shown in the lists or left out.

## The Contact and Mentor record pages

- **Contacts get a full record page** (`/directory/contacts/record/{id}`) with
  Overview + Communications, the latter scoped to **only the signed-in user's own
  conversations** (filtered server-side).
- **Mentors get a rich read-only profile page**
  (`/directory/mentors/record/{id}`) — a warm internal "get to know your
  colleague" view, deliberately not the CRM pop-up and not the public website
  look: hero, professional lane, "Get to know them" (interests, birthday
  month+day, spouse, city), mentoring availability with a slot bar, and
  reach-out links. Editing lives in My Profile. Guide:
  `mentor-directory.md`.

## Mentor availability (moved from the root `CLAUDE.md`, 12-18-26)

- Availability is computed under the **org-wide API key** (a peer mentor can't
  read another's engagements as themselves; it's a non-sensitive aggregate).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.9 | 12-22-26 16:26 | Claude (Claude Code, helper 162-long-lists) | A search too long for one web address is read in parts (#162). |
| 0.8 | 12-18-26 01:15 | Claude (Claude Code, helper 133) | Section *Mentor availability* moved word for word from the root `CLAUDE.md`. Doug's brief for topic 133 (12-18-26): the root file was 81,496 characters, over its 80,000 limit. |
| 0.7 | 12-15-26 03:34 | Claude (Claude Code) | New section *The Contact and Mentor record pages*: two paragraphs moved verbatim from the root `CLAUDE.md`, which had passed its limit of 80,000 characters (open item 133, Doug's choice of option A, 12-15-26). Uncommitted until Doug has reviewed the cut. |
| 0.6 | 12-15-26 03:25 | Claude (Claude Code) | A contact's emails, phones, postal addresses and companies on the Contact and Company pages, from the engine (#136, task 8). |
| 0.5 | 12-14-26 02:30 | Claude (Claude Code) | The four grids, the record pages' tables and a company's contacts converted to the grid standard: declared filters, scroll-loading, one version; a staff-only field kept out of the filters. |
| 0.4 | 12-13-26 01:19 | Claude (Claude Code) | The grids' search and filters (v0.442.0, v0.453.0); the field check's address and currency parts. |
| 0.3 | 12-11-26 23:07 | Claude (Claude Code) | The Company screen's remaining Account fields placed, approved by Doug 12-11-26 (v0.440.0). |
| 0.2 | 12-11-26 20:53 | Claude (Claude Code) | The Contact record's designed View screen, approved by Doug 12-11-26 (v0.439.0). |
| 0.1 | 12-10-26 03:50 | Claude (Claude Code) | Created with the Company record's designed View screen (UI_PILOT, phase 5). |
