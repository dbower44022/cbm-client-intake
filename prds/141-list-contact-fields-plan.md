# Adding contact fields to a marketing list — plan (#141)

Last Updated: 12-16-26 02:22 · Revision 0.3 — change log at the end.

## Where we stopped

- **Question last asked (12-16-26 02:22):** which fields may be offered when a field is added to a list: A, the chapter's existing curated list of fields per record type (the setting `CAMPAIGN_LIST_FIELDS`, ruling 63), one set for conditions and for added fields; B, a second curated list of its own for added fields; C, every field of the record that the signed-in user may read in the CRM.
- **Decided:** LF1, fields are added per list.
- **Open:** the set of fields offered; which value where a person holds several (topic 136); whether the export carries the added fields; whether a staff-only field may be added; where the added fields sit among the fixed columns; whether the mailing service is in scope (read as out, not yet asked).
- **Next question:** the one above.

## The problem, in Doug's words

Doug, 12-16-26 02:08: "Adding contact fields to a marketing list."

Doug, 12-16-26 02:14, asked which screen and which reading: "I want to be able to add fields to the list that make it more useful to the user."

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
9. **Switches:** `CAMPAIGN_LISTS`, `CAMPAIGN_LIST_SCREENS` (the newer screens), `CAMPAIGN_LIST_SYNC` (the mailing service copy), `FILTER_SEVERAL`.

## Options

Not yet written: the request's meaning is open.

## Rulings

Prefix: LF.

- **LF1 (12-16-26 02:20). Fields are added per list.** Asked who adds a field and to what (A, per list, by the person who builds or edits the list, from a set the chapter allows; B, for every list, by an administrator at System Settings; C, a fixed set added by the build), Doug: "a". The question was put with this session's reading of his second statement (the user is the staff member reading a list; the fields are columns on the list's members page; "be able to add" means without a new release), and he was asked to correct the reading in place of answering; he answered, so the reading stands unless he says otherwise.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 02:12 | Claude (Claude Code) | First version: the problem in Doug's words, the helper's facts (not yet re-read), and where we stopped. |
| 0.2 | 12-16-26 02:15 | Claude (Claude Code) | Doug's second statement recorded; the question on who adds a field and at what scope. |
| 0.3 | 12-16-26 02:22 | Claude (Claude Code) | Ruling LF1 (per list). Facts 1, 2 and 4 verified by reading the code. The question on which fields may be offered. |
