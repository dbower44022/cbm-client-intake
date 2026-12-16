# Adding contact fields to a marketing list — plan (#141)

Last Updated: 12-16-26 02:47 · Revision 0.6 — change log at the end.

## Where we stopped

- **The topic widened at 12-16-26 02:44.** Doug's third statement (below) asks for a list defined by any subset of the fields known to the system, with complex queries. The question on sorting and filtering an added field (A, see only; B, up to 2,000 members; C, any size from a stored copy) was not answered and is withdrawn; this session's recommendation of A was the narrow answer he objected to.
- **Question last asked (12-16-26 02:47):** whether this is the requirement, to confirm or correct: (1) any field of the record, and of the records it links to, can be a condition, picked by its label with no administrator step; (2) conditions combine with "and", "or" and brackets, to any depth; (3) any field can be a column of the list, and the list can be sorted and filtered by any column at any size.
- **Decided:** LF1, per list. LF2, every field the signed-in user may read. LF3, a lead and a Contact; to be put to Doug again once the requirement is confirmed, since "any subset of the fields known to the system" may reach further.
- **Open:** the requirement itself; then how the application answers a complex query over thousands of records (the CRM's list read, 200 rows a request, or a copy of the records the application can query), which is the decision the design turns on.
- **Next question:** the one above.

## The problem, in Doug's words

Doug, 12-16-26 02:08: "Adding contact fields to a marketing list."

Doug, 12-16-26 02:14, asked which screen and which reading: "I want to be able to add fields to the list that make it more useful to the user."

Doug, 12-16-26 02:44, when asked whether an added field should be sortable and filterable and offered "see it only" as the recommendation: "I am frustrated. This is the 2000's. Every marketing system I know allows the user to define a list that can be defined by any subset of the fields known to the system, and then can have complex queries defined to give them exactly what they want. We seem to be working with a 1990's database mentality here. This is supposed to be a leading edge capable system."

A marketing list is a list of people in Marketing Management (the application at `/campaigns`) that a campaign is sent to. A contact field is one detail held about a person.

## Facts

Every fact below was reported by a read-only helper on 12-16-26 from the worktree at `origin/main` v0.494.0, with the file and line given. None has yet been re-read by this session; a fact the design is built on is re-read first and marked "verified".

1. **The members page (View)** shows Name, Company, Type, Status, Email address, Phone, City, three reach columns (Email, Text, Post), Brought in by (dynamic lists only) and Last changed (`campaigns/frontend/list-members.js:20-33`). The detail columns are declared in `audience.DETAIL_FIELDS` (`campaigns/audience.py:1069-1074`), for a lead and for a Contact only; a client, partner or funder row shows its name only.
2. **Where the members page reads.** Membership and the reach letters come from the application's database (`audience_list_member`). Names are read from the CRM at every page load under the organisation-wide key; the detail columns are read from the CRM as the signed-in user, so the CRM's field rules apply (`audience.py:1022`, `:1077-1096`; `campaigns/lists_router.py:622`). 100 rows at first, more as the page scrolls; the server caps a page at 200 (`lists_router.py:572`).
3. **Search and sort on the members page** cover the name only, refused above 2,000 members (`MEMBER_SEARCH_CAP`); sort is by name, type, brought in by and reach (`lists_router.py:506`, `:598-602`).
4. **The conditions a list is built from** are one constant, `audience.DEFAULT_FIELDS` (`audience.py:117-131`), replaced by the setting `CAMPAIGN_LIST_FIELDS` when set, and filtered by the CRM's metadata. Contact defaults: `cContactType`, `cFunnelStage`, `cMarketingOptIn`, `cSmsOptIn`, `cHowDidYouHear`, `addressPostalCode`, `createdAt`. There is no email, name or city condition on a Contact.
5. **A member's stored record** (`audience_list_member`, `campaigns/audience_store.py:101-115`) holds the list, the member's key, source, state, group, who added it and when, and the reach letters. It stores no detail about the person.
6. **The mailing service copy** sends email, first name, last name and the lead code as one custom field (`core/mailing_sync.py:91-109`, `campaigns/list_sync.py:66`). No other custom field. Consent, the invalid mark, the chapter-address rule for members and the unsubscribe pull are applied at `audience.py:1170`, `:1395`, `:1402` and `mailing_sync.py:138-153`, `:459-473`.
7. **The export** (`GET /lists/{id}/export`, `lists_router.py:643-678`) gives Type, Name, Brought in by, the fields the recipe used and the CRM id. It does not carry the members page's email, phone, city or status.
8. **Rulings that bear on it** (`prds/prospect-marketing/rulings.md`): 59, 60, 62 (consent and the chapter address at send time), 63 (a list step's fields come from a curated list per record type, edited at `/setup`), 64 (no CRM change for lists), 71 (the lead code is the one vendor custom field), 129 and 139 (the members page's columns; every column always shown). `UI-STANDARDS.md` UI-37: no column is ever hidden. `prds/136-contact-details-plan.md` fact 8 and CD1: campaign email and the mailing push stay on the primary current value.
10. **Verified by this session, 12-16-26 02:20, by reading the code:** facts 1 (the detail columns' declaration, `campaigns/audience.py:1069-1074`), 2 (the detail columns are read as the signed-in user, `describe_details`) and 4 (`DEFAULT_FIELDS`, `configured_fields`, and the setting's help text in `core/settings_registry.py:482`, which calls it "the fields a list step may filter on"). The curated list is per record type: lead, contact, client, partner, funder. A list may hold members of all five, so an added field belongs to one record type and is blank on a row of another type.
11. **Verified 12-16-26 02:25, by reading the code: how the curated list is edited.** The setting "Campaign list fields" is one text box at System Settings (`/setup`), area Features (`core/settings_registry.py:482`, `core/settings_areas.py:60`). System Settings refuses anyone whose CRM user account lacks the CRM's administrator mark (`setup/router.py:50-65`). The value is typed as internal field names per record type; on Save every name is checked read-only against the CRM and refused if it is not a field or is of a type a list cannot filter on (`setup/verify.py:226-265`; the accepted types are `audience.FAMILY_OF_TYPE`, `campaigns/audience.py:171-177`). Not read: which people hold the administrator mark at each chapter.
12. **Verified 12-16-26 02:36, by reading the code and the rulings.** `directory.service.STAFF_ONLY_FIELDS` names one field, `CMentorProfile.clientPreferences` (`directory/service.py:76-78`); none is on a lead or a Contact. Ruling 77 (`prds/prospect-marketing/rulings.md:908`) gives the Marketing Admin Role read, not edit, on the lead code fields and keeps them off every CRM layout to prevent hand editing; the members page edits nothing. `campaigns/CLAUDE.md:314-319` states that group fields come only from the curated list and that the member grid's fields are "the Marketing Admin Role's read boundary (ruling 63)"; LF2 widens what a list shows beyond that sentence, and the build must correct it.
13. **Verified 12-16-26 02:45, by reading `campaigns/audience.py:1-100`: what a list's query can express today.** A dynamic list's recipe is Include groups and Leave out groups; its members are the union of the Include groups minus the union of the Leave out groups. A group of the kind "match" is every record of one type that meets all of its conditions. So: "and" inside a group, "or" between groups, "not" by Leave out; no brackets beyond that. A condition's field comes only from the curated list; a dotted name follows links. A group that returns more than 20,000 records is refused (`STEP_CAP`); a condition through a link that resolves to more than 2,000 linked records is refused (`VIA_CAP`). Every run is under the organisation-wide key.
9. **Switches:** `CAMPAIGN_LISTS`, `CAMPAIGN_LIST_SCREENS` (the newer screens), `CAMPAIGN_LIST_SYNC` (the mailing service copy), `FILTER_SEVERAL`.

## Options

Not yet written: the request's meaning is open.

## Rulings

Prefix: LF.

- **LF1 (12-16-26 02:20). Fields are added per list.** Asked who adds a field and to what (A, per list, by the person who builds or edits the list, from a set the chapter allows; B, for every list, by an administrator at System Settings; C, a fixed set added by the build), Doug: "a". The question was put with this session's reading of his second statement (the user is the staff member reading a list; the fields are columns on the list's members page; "be able to add" means without a new release), and he was asked to correct the reading in place of answering; he answered, so the reading stands unless he says otherwise.
- **LF2 (12-16-26 02:27). The picker offers every field the signed-in user may read.** Asked which fields a person is offered when adding a field to a list (A, the existing curated list, the setting "Campaign list fields"; B, a second curated list for added fields only; C, every field of the record that the signed-in user may read in the CRM), and after asking how the curated list is edited and by whom, Doug: "c". He chose it against this session's recommendation of A, after being told A means a CRM administrator typing an internal field name into a text box at System Settings, and that C's cost is a long picker and no chapter control beyond the CRM's own field rules.
- **LF3 (12-16-26 02:35). Fields can be added for a lead and a Contact.** Asked for which kinds of member fields can be added (A, a Contact only; B, a lead and a Contact; C, all five: lead, Contact, client, partner, funder), Doug: "b". Cost stated to him: a list of clients, partners or funders gains no fields from this work and would need a later topic.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 02:12 | Claude (Claude Code) | First version: the problem in Doug's words, the helper's facts (not yet re-read), and where we stopped. |
| 0.2 | 12-16-26 02:15 | Claude (Claude Code) | Doug's second statement recorded; the question on who adds a field and at what scope. |
| 0.3 | 12-16-26 02:22 | Claude (Claude Code) | Ruling LF1 (per list). Facts 1, 2 and 4 verified by reading the code. The question on which fields may be offered. |
| 0.4 | 12-16-26 02:28 | Claude (Claude Code) | Ruling LF2 (every field the signed-in user may read). Fact 11, how the curated list is edited. The question on the kinds of member. |
| 0.5 | 12-16-26 02:38 | Claude (Claude Code) | Ruling LF3 (a lead and a Contact). Fact 12. The question on sorting and filtering by an added field. |
| 0.6 | 12-16-26 02:47 | Claude (Claude Code) | Doug's third statement: any field, complex queries. The sort and filter question withdrawn. Fact 13, what a list's query expresses today. The requirement restated for his confirmation. |
