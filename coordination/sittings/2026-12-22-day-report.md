# Test sitting, 12-22-26 (day)

Last Updated: 12-22-26 10:20 · Revision 0.1 — change log at the end.

System: the Association's test system, v0.509.2 (Production), clean copy `2026-12-22_044404`. Tester's own browser, 09:31 to 10:19 local (14:31 to 15:19 UTC). Ended with `stop` ("signedInStateLeft: False"). Screenshots are named without their folder: `/home/doug/.cache/cbm-tester/shots/`.

## T-12-22-D1 · 141, the marketing list engine — passed for everything the screens can reach

Accounts: Mark Marketing for the lists, Tester Admin for the switch. Setting: System Settings, Marketing Management, Campaign lists, "Campaign list query" (`campaign_list_query`).

| Read | Switch off | Switch on |
|---|---|---|
| All leads for postcards | 13 members, postcard 3 | 13, postcard 3 |
| Leads and prospects with a phone | 16, postcard 5 | 16 (message not kept; the same 16 names in the preview) |
| Prospects with text consent | 1 | 1 |
| Build of "November 2026 filings — Postcard" from "All leads for postcards" | 13 members, 3 reached; skipped 4 already sent, 4 exit set, 2 no usable address; "3 planned (3 new, 0 dropped)" | the same members, reached and skips; "3 planned (0 new, 0 dropped)" |

**Previews, unsaved, by link kind. Off and on gave the same count and the same names in all 14:**

- Own field: leads with Lead Source State filing, 14 (matches the Leads tab); contacts of type Client, 18.
- Own link: clients with Referring partner Cuyahoga, 3 (Ashgrove, Brightline, Riverbend); partners with a manager, 8 (matches the partner list); funders with a manager, 2 (matches the funder list).
- One link away: clients with an industry sector, 18 (the same 18 as Client Administration); clients with at least 5 employees, 1 (Brightline, whose Details read 6).
- Two links away: clients whose company postal code starts with 441, 1 (Brightline, whose Details read 44113).
- One link away, empty both ways: partner company postal code, partner industry sector, funder sponsorship level, funder company postal code. They ran; 0 results do not prove selection.
- Another list, 16; associated with Cuyahoga, 4.
- Event group: registered for Marketing on a Shoestring, Pricing for Profit and Reading Your Own Financials, 1 each, off and on. Hiring Your First Employee, 0 off and on.

**That the other engine ran** is supported by the web log: the two-link preview made 8 CRM calls with the switch off and 5 with it on.

**Could not run:** a field three links away, and a field through a link to many records. The list screen offers only today's short field list, so neither can be chosen until task 4 (the builder) exists. Plan task 3 asked for both before the switch goes on for good.

**Switch:** On saved 14:46:49 UTC ("Campaign list query is saved as On. This setting has no check, so nothing was checked."). "Reset to deployment value" pressed 14:57 UTC. After a reload it read "Off", source Default; History shows "reset (was true)".

Observed: with the switch on, some requests took 4 to 6 seconds (51 to 62 CRM calls); with it off the slowest list request took 2.1 seconds. Inferred: the field descriptions being read again when their 60-second cache lapses.

Shots: `20261222-094644-setup-clq-off.png`, `20261222-094655-setup-clq-on.png`, `20261222-095745-setup-clq-off-end.png`, `20261222-095757-setup-history.png`, `20261222-093355-m-nov-built-off.png`, `20261222-094850-m-nov-built-on.png`; previews `*-pv-off-*`, `*-pv-on-*`, `*-pv2-*`.

## T-12-22-D2 · 138, the trainer's guide — failed: not ready to publish

Checked: `training/association-training-guide.md` revision 0.5. It still says "Draft", and "Checked against the baseline captured 12-18-26" (`2026-12-18_045435`); the live clean copy is `2026-12-22_044404`.

### Failures: the guide's words against the screen

1. **2.6, 5.2.1, section 9: "seven clients", "four Active".** Client Management lists **8**: `Ashgrove Cabinetry` (Active, Joe is co-mentor, assigned mentor Jim Beem) is the extra, so five are Active. The guide tells the trainer to stop here. `20261222-101009-joe-clients.png`
2. **5.1.2: My clients shows "seven clients".** It shows **6**: Ashgrove is included; the two Completed clients are not. `20261222-100952-joe-home.png`
3. **5.5.4 and 6.6: Referred Clients, four engagements.** Partner Manager sees **1**, `Salt & Sable Catering`. Three others name Cuyahoga as referring partner (D1). Inferred: the tab reads with Partner Manager's own access. `20261222-100627-p-Referred-Clients.png`
4. **5.3.2 and Stop 3: click Assign, then pick from a list.** The row has a "Select a mentor…" drop-down first, then **Assign**, then a confirmation with **Cancel** and **Assign**. The ten names are right; Joe reads "(capacity 0)". The assignment took over 12 seconds.
5. **5.3.2a: the email is "filled in from the assignment template".** It opened addressed to Joe Mentor with an **empty subject and message**; searching templates for "assign" gave "No template". Inferred: `MentorAssignmentNotice` is missing from this CRM. `20261222-101704-as6.png`
6. **5.3.4a: mentors never given a client come first.** They come **last**, whichever way the column is sorted. Joe's Last Assigned read Dec 6 straight after the assignment and "Dec 22, 2026" only after the page was reloaded. `20261222-101557-review-sorted.png`, `20261222-101726-review-after.png`, `20261222-101855-review-after2.png`
7. **5.1.7, 5.3, 5.10: the Training button in the header.** There is none. It is "Training for this application" in the menu under the person's name.
8. **5.2.6: the Contacts tab.** There is none. Dana Whitcomb is on **Details**, under Client Contacts, with phone, city and Agreements "Complete".
9. **5.7.1, 5.8.1, 5.9.1, 6.9: applications in the row.** For Mark Marketing, Submission Admin, Event Administration and Marketing Management are under **Marketing ▾**.
10. **5.8.1: 10 events.** The list opens on "Filtered by: Show · 9 of 10 events"; `Business Association Welcome` (Hidden) appears after Filter, Show everything.
11. **5.9.2: clicking the campaign shows five cards, one converted.** It opens on Overview; the cards are on **Recipients**. Four of the five states show. No card reads converted (`Lakeshore Tile & Stone` reads Delivered, Scanned, 2 scans), and Results reads Converted 0. `20261222-100233-sept-recipients.png`, `20261222-100335-sept-results.png`
12. **Section 3: "System Settings, Email tab".** The setting is in the **Platform** area, under Training sandbox. Its value is right, `bma.test`. The refusal message in `core/sandbox_addresses.py` gives the same wrong place.

True to the letter, but weakens the story: `Marlow Pet Supply` is Completed with 12 sessions, and one is Scheduled for Dec 31, with a Next session callout. Stop 5 says "This client has finished" and "Twelve meetings".

### Passed

- 2.2 to 2.5 and 2.7: the sign-in page names Business Mentors Association, boxes Username and Password, button "Sign in"; footer `v0.509.2 (Production)`; "Sign Out".
- 5.1.1 (all seven panels), 5.1.3, 5.1.4, 5.1.5, 5.1.5a (27 rows), 5.1.6, 5.1.6a.
- 5.2.2 to 5.2.5, 5.2.7, 5.2.8, 5.2.9, 5.2.9a. The next session is Dec 31, nine days ahead.
- 5.3.1 (four Submitted), 5.3.3 (closed with **Cancel**, nothing sent), 5.3.4 (its window is titled "Available Mentors").
- 5.4.1 (27: 19, 3, 1, 2, 1, 1; Angela Fournier typed Member), 5.4.2, 5.4.3, 5.4.4.
- 5.5.1, 5.5.1a, 5.5.2 (five, the Ambassador Contact among them), 5.5.3, 5.5.5 (empty).
- 5.6.1 to 5.6.3 (five gifts, $63,700, one In-Kind).
- 5.7.1 content (the queue is empty), 5.8.2, 5.8.3, 5.9.1 content (18 leads: 9, 4, 1, 4).
- Part two, read as single screens and not rehearsed: Stop 1 (four steps), 2, 4, 5 and 6, and the side stops except failure 3.

### Answers to "To be confirmed" lines

- 5.1.4 My Settings sections: Text size, Date format, Password, My details, Notifications, Training reminders you turned off, Home page, My access.
- 5.1.7 courses for Joe in Client Management: Business Evaluation — the training demo; Mentor onboarding test; Training reminder test.
- 5.2.8 and Stop 6 figures for Brightline: 7 sessions completed, 70 days since last contact, sessions per month, 8 recent sessions.
- 5.3.2a new status: "Pending Acceptance".
- 5.4.4 reports, per mentor: status, record, login user, mailbox, members group.
- 5.8.3 lists one event, QuickBooks for NonProfits, Jan 4.
- 5.10 the Ambassador program team's sign-in: Mark Marketing has "Ambassador Review"; as a member his account "is not set up to log ambassador activities".
- Section 4: Joe's contact is `j.mentor@bma.test`, his profile `joe.mentor@bma.test`.
- Section 7, My Email for Joe: one conversation, Cash-flow forecast for the new oven.
- Stop 1: Next refuses until required fields are filled ("Please complete the highlighted fields before continuing."); the last button is "Submit Request".
- Stop 4: after the assignment `Ember Lane Florists` is in Joe's list, "Pending Acceptance", and in his Reminders, "Assigned to you, waiting for you to accept".
- Stop 6, Chapter Analytics: 12 clients, 47 sessions and 47 hours this year; 18 active mentors; 11 active engagements.
- 5.9, **Build the list**: needs a list chosen first, plans the cards, mails nothing.

Section 5.10 does not name the course *Mentor Administration — from applicant to active mentor* (60 minutes), which is in the repository. Whether it shows on this system was not checked.

### Could not run

- The refusal of a send to an invented address: it needs Send pressed, which the brief did not name and the guide forbids at 5.3.3. The code's sentence matches the guide's word for word.
- Whether an email or text campaign can reach a real address: it needs a send.
- Section 2, two private windows sharing one sign-in: the tester's browser has no private windows.
- Contact and profile addresses of the training people other than Joe; the walkthroughs' durations; 5.7.2 (no row to open).

### Faults in the application, seen on the way

- **A mentor over the limit reads as having no limit.** After the assignment Joe has 6 active clients of 5, and Review Mentors shows Available "**Unlimited**". The page reads -1 as "no limit" (`assignments/frontend/app.js` 1598), and 5 less 6 is -1.
- Update Mentor Status says "the @cbmentors.org mailbox" on the Association's system (`mentoradmin/frontend/app.js` 792).
- The campaign page's list drop-down has no label (`audList`).

## Saves made, all on training records

No email, text or postcard was sent. Undo is tonight's reset unless stated.

- `campaign_list_query` on, then reset. Already undone.
- Campaign "November 2026 filings — Postcard": list chosen and built twice; 3 planned cards. Not signed off.
- New list "T141 link check", saved once and refreshed.
- Refresh pressed on the three ready-made lists, off and on.
- `Ember Lane Florists` assigned to Joe Mentor (guide 5.3.2a).
- Update Mentor Status run once (guide 5.4.4).

The public intake form was filled with invented values to its last step and left; nothing was submitted.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 10:20 | Claude (Claude Code, tester sitting-12-22-day) | First version: topics 141 and 138. |
