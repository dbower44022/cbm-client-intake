# Marketing lists through the CRM and through its database — comparison report (#141, task 2)

Last Updated: 12-19-26 11:50 · Revision 0.1 — change log at the end.

## What was found

Every saved marketing list on the Association's system gives exactly the same members whether it is run as today, through the CRM, or through the CRM's own database. The Association has 5 saved lists; all 5 matched, and none differed. Verified: `scripts/compare_list_engines.py` ran in the Association's web container on 12-19-26 at 16:39 UTC (11:39 local time) and reported "5 lists: 5 the same both ways, 0 differ or could not be compared, 0 static and skipped", exit code 0.

Those 5 lists are thin evidence on their own. They are the five ready-made lists the application creates, and between them they use only four kinds of field: a single choice, a multiple choice, a tick box and the Contact type. They hold 0, 0, 1, 13 and 16 members.

So a second, wider check was run, also read-only, on the same system at 16:42 UTC. It took every field of today's field list for all five kinds of member (lead, Contact, client, partner, funder), plus twelve more fields of a lead and a Contact (thirteen were asked for; the lead has no email address field), among them the email address, the phone number and the two "opted out" marks. It ran each field with every comparison a list offers, as a one-condition group, both ways. Verified: 352 single-condition groups, 352 the same both ways, 0 different, 0 failed. Fourteen nested groups ("any of" and "all of", one inside the other) also gave, through the database, exactly the union and the intersection of the CRM's answers.

No field type was found for which EspoCRM's naming rule does not hold. Every type that could be tried on the Association's data gave the same records both ways: single choice, multiple choice, the Contact type with "No type", tick box, short text, long text, email address, phone number, the "opted out" marks of an email address and a phone number, date, date and time, whole number, money, a link to one record, a field one link away, and a field two links away.

Neither of the two known, intended differences appeared. A multiple-choice field that the CRM was not told to index would match nothing through the CRM and its true value through the database (inferred from the code: the two multiple-choice fields tried, the Contact type and the client's mentoring focus areas, are indexed by the CRM). "Is empty" on a number counts a 0 as empty through the CRM and not through the database (inferred: no number tried holds a 0 on the Association's records).

## What this check does not prove

The Association's CRM is small: 64 Contacts, 18 leads, 18 clients, 8 partners, 6 funders and 35 companies (verified, by counting rows). The largest group tried returned 64 records, and 148 of the 352 groups returned no record either way. A group that returns nothing both ways proves that the query ran, not that it selects the right records.

No record on the Association's CRM is marked deleted (verified: the deleted count is 0 in every table of the five kinds of member, the companies, the email addresses and the phone numbers). The rule that a deleted record is never returned was therefore not tried on live data. It is held by the tests of task 2 only.

These field types exist on the five kinds of member and were not tried live, because today's engine cannot run them or no list field uses them: a decimal number (three on a client), a web address (one each on a lead, a Contact and a client), formatted text (on a Contact, a client, a partner and a funder), and the multiple-choice fields of a partner. Their naming follows the same rule as the types that were tried (verified by reading `campaigns/list_fields.py`: one column named from the field's name), so a failure is unlikely; it is not proven.

These ways of reaching a field were not tried live: a field three links away, and a field through a link to many records (a link of the kinds EspoCRM calls hasMany, manyMany and hasChildren, and the teams and assigned users joins). Today's engine cannot follow a link to many records, so there is nothing to compare against. Their table and column names are worked out by EspoCRM's own link rule in `campaigns/list_fields.py` and are held by the tests only. Task 3 should run one list of each kind of link on the Association by hand and read the members before the switch is turned on.

## Fields a list cannot use, and why

None of these is a failure of the naming rule; each is left out on purpose by `campaigns/list_fields.py`. Verified by reading the Association's CRM metadata through the new field catalogue on 12-19-26.

A composite field: a Contact's full name and its address, a lead's mailing address. Their parts (first name, last name, street, city, postal code) are offered one by one.

A link to many records shown as a field (teams, assigned users, a Contact's companies, a partner's contacts and similar): the records behind it are reached through the link instead.

A field that only mirrors a field of another record (EspoCRM's "foreign" type, for example the partner's email, which is the email of the partner's primary contact): the field is reached through its link instead.

The money field's converted copy on a funder, a field the CRM works out when asked (15 on a Contact), and internal identifiers.

The lead has no email address field on the Association's CRM: the lead record (`CProspect`) carries no field named `emailAddress`, so the wider check could not try it there. Contacts' email addresses were tried and matched.

## What is done about it

Nothing in the code needs to change for task 3. The two open points are a live check of links to many records (named above for task 3) and a deleted record, which the Association does not have today. A deleted record can be tried at Lakeside's rehearsal system or after the next test record is deleted on the Association; that choice is the coordinator's.

## Technical detail

System: the Association's application `bma-intake` (app 1944c6a4-ac65-4982-bad1-d3f637d91fb5), component `web`, version 0.504.0, active deployment 19706e96 of 12-19-26 15:19 UTC; CRM `crm.businessmentorsassociation.org`, reached over the private network with the read-only database user set up in task 1.

Run 1, the script as written: `PYTHONPATH=/app .venv/bin/python scripts/compare_list_engines.py --show 50`, through `doctl apps console`. Its output, list by list (list names are the ready-made lists' own labels; no record ids were printed because nothing differed):

- "All leads for postcards" (`ready-made-postcard-leads`): Include group 1, 13 records both ways; the list, 13 members both ways.
- "Dormant clients (a year)" (`ready-made-dormant-clients`): a built-in selection, no condition group; the list, 0 members both ways.
- "Leads and prospects with a phone" (`ready-made-leads-with-phone`): Include group 1, 13; Include group 2, 3; Leave out group 1, 45; the list, 16 members both ways.
- "Opted-in prospects (Engaged and later)" (`ready-made-opted-in-prospects`): Include group 1, 0; Leave out group 1, 45; the list, 0 members both ways.
- "Prospects with text consent" (`ready-made-text-consent`): Include group 1, 1; Leave out group 1, 45; the list, 1 member both ways.

Fields used by those lists: `CProspect.leadStatus` (enum, "is one of"), `Contact.cContactType` (multiEnum, "includes any of"), `Contact.cFunnelStage` (enum, "is one of"), `Contact.cMarketingOptIn` and `Contact.cSmsOptIn` (bool, "is ticked").

Run 2, the wider check: a one-off script uploaded to `/tmp` in the container (not in the repository), using the same two engines the comparison script uses: `audience.match_keys` through the CRM, `audience_sql.group_ids` through the database. Today's engine was given a wider field list through an in-memory copy of the settings only; no setting was saved. Values compared were generic (the first one or two options of a choice field, the first one or two records offered for a link, the letters "a", "e" and "C" for text, fixed dates, 0 and 1 for numbers), and only counts and record ids were printed. Result line: `TOTAL same=352 differ=0 errors=0`.

Fields in run 2, each with every comparison of its family. Lead: leadStatus, leadSource, industry, qualificationLevel, sideExit (enum); mailingAddressPostalCode, mailingAddressCity, importBatch, phone, name, businessName (varchar); mailingAddressStreet (text); createdAt, qualifiedAt (datetime). Contact: cContactType (multiEnum, with "No type"); cFunnelStage, cHowDidYouHear (enum); cMarketingOptIn, cSmsOptIn (bool); emailAddress (email, the address tables); phoneNumber (phone, the address tables); emailAddressIsOptedOut, phoneNumberIsOptedOut (the address tables' flag, on the primary address); addressPostalCode, addressCity, firstName (varchar); description (text); createdAt, modifiedAt (datetime); account (link). Client: engagementStatus, closeReason (enum); closeDate, engagementStartDate (date); mentoringFocusAreas (multiEnum); referringPartner, outreachCampaign (link); engagementClient.industrySector, .annualRevenueRange (enum, one belongsTo link); .isHomeBased (bool, one link); .numberOfEmployees (int, one link); engagementClient.linkedCompany.billingAddressPostalCode (varchar, a belongsTo and a hasOne link). Partner: partnershipStatus, partnershipType (enum); partnershipStartDate, lastContacted (date); partnerManager (link); partnerCompany.cIndustrySector (enum, one link); partnerCompany.billingAddressPostalCode (varchar, one link). Funder: funderStatus (enum); lastContribution, lastContacted (date); totalContribution (currency); cBMSponsorManager (link); sponsorCompany.cSponsorshipLevel (enum, one link); sponsorCompany.cSponsorshipRenewalDate (date, one link); sponsorCompany.billingAddressPostalCode (varchar, one link).

Comparisons tried, by count of groups: is one of 58, is not one of 42, includes any of 5, includes none of 5, is empty 52, is not empty 52, contains 32, starts with 32, is exactly 16, after 11, before 11, within the last N days 11, more than N days ago 11, at least 2, at most 2, is ticked 5, is not ticked 5.

The nested groups: for leads and Contacts, pairs of the conditions above as `{"any": [c1, {"all": [c2]}]}` and `{"all": [c1, {"any": [c2]}]}`, compared with the union and the intersection of the CRM's answers to c1 and c2. Fourteen groups, all equal.

Run 3, the database read for this report: row counts and deleted counts of `contact`, `c_prospect`, `c_engagement`, `c_partner_profile`, `c_sponsor_profile`, `account`, `c_client_profile`, `email_address`, `entity_email_address`, `phone_number` and `entity_phone_number`, through `core.crm_db.query`. The `lead` table (EspoCRM's own lead record, not used by lists) is empty.

Run 4, the field catalogue: `list_fields.Catalogue.record` for each of the five member records, counting offered fields by type and store, hidden fields by reason, and links by kind. Offered fields: lead 57, Contact 50, client 38, partner 23, funder 18. Links a list can follow: lead 13, Contact 36, client 23, partner 21, funder 19.

The multiple-choice comparisons use `JSON_TABLE`, which needs MariaDB 10.6 or later. They ran without error on the Association's CRM database, so its version is 10.6 or later (inferred from the run; the version string was not read).

Nothing was changed: the four runs sent GET requests to the CRM's interface and SELECT statements to its database, and wrote only files under `/tmp` in the container, which go with the container.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-19-26 11:50 | Claude (Claude Code, helper 141-comparison) | First version, from the runs of 12-19-26 16:39 to 16:50 UTC on the Association's system. |
