# The tester sitting of 12-23-26

Last Updated: 12-22-26 12:47 · Revision 0.1 — change log at the end.

One tester sitting, on Wednesday 12-23-26, under `coordination/coordinator.md`, "Staying responsive" rules 7 and 9. It covers topics 107, 124, 130, 138, 141 and 150, and one refused send. Every check runs on the Business Mentors Association's system, https://apps.businessmentorsassociation.org/, in the tester's own browser (`coordination/tester.md`). The expected words were read in the code of release 0.511.0 and in `training/association-training-guide.md` revision 0.7. No live system was opened to write this plan, so a label that comes from the CRM is marked "read it on screen".

## The line the coordinator types

Role: tester. Topic: the sitting of 12-23-26. Model: Opus. Read `coordination/helper.md`, `coordination/tester.md`, then this file, `coordination/kickoff/tester-sitting-12-23-26.md`, and begin.

## When

- **Not before 10:15 UTC on 12-23-26 (05:15 Cleveland time).** The CRM resets at 09:00 UTC and the applications at 10:00 UTC.
- **Expected length:** at most about 2 hours 25 minutes, with 10 sign-ins (9 changes) and a signed-out end; started at 10:15 UTC, it ends by about 12:40 UTC (07:40 Cleveland time). This is the sum of the visits' estimates below, and is likely high: the sitting of 12-22-26 took 48 minutes for two topics.
- **No release is pushed while it runs.** A push restarts the Association's system. The coordinator holds pushes until the report is in.
- **It finishes the same day.** The records made here are gone at 09:00 UTC on 12-24-26, so a half-finished topic 130 starts again from T-12-23-15.

## Needs Doug's go before the sitting

- **Go A · 107, one password link email to Tess Tester (T-12-23-28).** It sends one real email, from the shared mailbox to the test member's own mailbox. Rule 7 says "A save that sends mail … is still asked", and no recorded answer covers it. The words to ask for: "Sitting 12-23: go to send one password link email to Tess Tester." Without the go, skip T-12-23-28 and T-12-23-29 and mark them "could not run: no go".

Everything else is **go and report**: a read, a switch on the test system undone by switching it back, or a save on training records that the reset of 12-24-26 undoes (rule 7). Each check names its saves.

**Doug's stop in topic 130** ("he watches one approval end to end", `prds/130-member-registration-plan.md`, task 2) is separate. This sitting does not wait for it: T-12-23-17 takes a screenshot of every step. If he wants to watch it live, the coordinator says so before the start, and the tester starts with `--headed`.

## Three facts settled while writing this plan

1. **The CRM choices in `scripts/plans/member-application-options.json` need not be applied first.** Without them two things are missing and nothing fails: the lead behind the registration is not recorded (a warning is logged, `campaigns/attribution.py`, `record_lead`), and the CRM receipt has no form value (`core/receipts.py` drops a value the CRM does not list). The person's Contact and profile are made as usual. Applying the file is a separate change with Doug's go, and not the tester's. Whether it is already applied on the Association is not recorded; `QUEUE.md` lists it as owed.
2. **Asking for a password link does not break Tess Tester's stored password, and neither does opening the link.** Asking only makes a link and emails it (`passwords/service.py`, `forgot` and `send_link`; the email says "Your password has not changed."). Opening the page only reads the link (`open_link`). Only the button **Set my password** changes the password (`set_password`). The tester stops at the email's arrival and opens no link: nothing more is asked of this check, and `read_mailbox.py` withholds the first lines of any message about a password.
3. **Only Mentor Administration's figures page can be read with a sign-in outside the Analytics team.** Mentor Admin is not on that team. The other two pages belong to the Marketing Admin Team, whose one training sign-in, Mark Marketing, is also on the Analytics Admin Team (read 12-20-26, T-12-20-7). So as Mark Marketing, Submission Admin's page shows **eight** panels, not the seven the plan names: *By mentor* is visible to the Analytics team (`analytics/feedback.py`). T-12-23-14 adds what can be proved with Mentor Admin: both pages refuse a person outside their team. That a Marketing Admin Team member outside the Analytics team sees seven panels rests on `tests/test_hosted_ops.py`.

## The accounts

From `coordination/tester.md` revision 1.3. Used: `mark.marketing@bma.test`, `tester.admin@bma.test`, `joe.mentor@bma.test`, `kitty.cat@bma.test`, `partner.manager@bma.test`, `mentor.admin@bma.test`. Not used: `sally.sponsor@bma.test` (none of the guide's changed lines are hers). `tess.tester@mentorsassociation.org` is not signed in; only her mailbox is read. A refused sign-in is reported with its exact message; that account's checks stop and the sitting goes on.

**The two people this sitting invents.** Personal addresses end `@bma.test`, so with *Training mentors have no email account* on, no Google account is made and no welcome email is sent.

- **Mona Testmember**, `mona.home@bma.test`: approved on one team, then sends the volunteer form.
- **Nora Testmember**, `nora.home@bma.test`: refused for having no teams.

## Why this order

- Mark Marketing comes first, while *Campaign list query* is off, for the "off" timings, and to count 18 leads before any registration can add one.
- Tester Admin comes next. The guard settings must be read before the refused send and before any approval, and one visit then turns on every switch.
- Joe Mentor is read before Kitty Cat assigns him a sixth client, because the guide's counts (8 clients, 6 on the home page) are the counts before an assignment.
- The roster's 27 profiles are read before the two registrations make them 29.
- Mark Marketing's second visit holds everything that needs the switches and the held application.
- Tester Admin comes last, to put the switches back. Then, signed out, the public form and the password link.

## How to time a count (T-12-23-1 and T-12-23-24)

Write down the clock (`date -u +%T`) at each press, then read the server's own time for that request from the web log, which is the figure to report: `doctl --context bma apps logs 1944c6a4-ac65-4982-bad1-d3f637d91fb5 web --type run --tail 400`, the lines `timing POST …/lists/…`, for example `timing POST /…/refresh 200 812ms crm=9/640ms` (`core/app.py`). Read only. If the permission check refuses the log read, report the seconds seen on screen and say so.

## Step 0 — the coordinator's, before the start

After 10:05 UTC: confirm that both halves of the nightly reset ran and that `/healthz` reads `resetHold` not in force. If either half did not run, tell the tester: the guide's counts and "no such person yet" may then be wrong. Record Doug's answer on go A.

---

## 1. As `mark.marketing@bma.test` (Mark Marketing) — first visit, about 14 minutes

`uv run python scripts/tester/browser.py start --as mark.marketing@bma.test`, then `width 1440`. Read the version in the footer; expected 0.511.0 or later. Report it.

**T-12-23-1 · 141, the count's speed with the switch off.** Go and report. Marketing Management, **Lists**.

1. On `All leads for postcards`, press **Refresh**. Expected on screen: `Counting "All leads for postcards" — a large list takes a minute.`, then `"All leads for postcards": 13 people — email …, text …, postcard 3.` (`campaigns/frontend/listview.js`, `refreshList`; 13 and 3 from 12-22-26). Time it: **off, first**.
2. Press **Refresh** again at once: **off, again**.
3. Wait 90 seconds, press it a third time: **off, after a pause**.

Save: the list's stored count, on an application row. Undo: the 10:00 UTC reset. Failure: another number of people, or an error. The seconds are reported, not judged, here.

**T-12-23-2 · 138, the guide's lines for Mark Marketing.** Go and report (read only). Compare each with the guide, word for word:

- 5.7.1: Submission Admin is under **Marketing ▾**; the queue, and what it holds this morning.
- 5.8.1 and 6.9 step 1: Event Administration under **Marketing ▾**; `Filtered by: Show · 9 of 10 events`; the tenth, `Business Association Welcome`, appears after **Filter**, **Show everything**.
- 5.8.3: `open /webinars/`; it lists `QuickBooks for NonProfits`.
- 5.9.1: Marketing Management under **Marketing ▾**; the **Leads** tab reads `18 leads`; by the filter **Lead status**: 9 Qualified, 4 Unqualified, 1 Disqualified, 4 Converted. **Write down the names of the four Unqualified leads, and with the filter for Lead Source the names of the leads whose source is List**: T-12-23-22 is counted against them.
- **The rewritten sequence 5.9.2, 5.9.2a, 5.9.2b, done as written:** click **Campaigns** (six campaigns); open `September 2026 filings — Postcard` (it opens on **Overview**, marked Complete); click **Recipients** (five cards: Lakeshore Tile & Stone, Delivered, Scanned, 2; Marigold Pet Grooming, Delivered, never scanned; Northcoast Drone Services, Returned; Tremont Coffee Roasters, Delivered, Scanned, 1; Ohio City Bike Works, Sent).
- 5.10: **Ambassador Review** is under **Marketing ▾**.

Failure: any line that a trainer would read out and the room would not see. Never press Send, Sign off or Build the list.

**T-12-23-3 · 150, the campaign page's List label.** Go and report (read only). Open `November 2026 filings — Postcard` and find the card **Who this campaign reaches**. Expected: the drop-down carries the label **List** (`campaigns/frontend/index.html`, `audList`). `attrs "List" --role field` finds it. Screenshot at 1440 and at 700. Press nothing on the card. Failure: no label, or the label not tied to the drop-down.

## 2. As `tester.admin@bma.test` (Tester Admin) — first visit, about 10 minutes

`uv run python scripts/tester/browser.py as tester.admin@bma.test`, then `open /setup`.

**T-12-23-4 · The guard settings.** Go and report (read only). Write down each value and whether it is Default or Override:

| Setting on screen | Where | Must read | If not |
|---|---|---|---|
| **Sandbox address domain** | Platform, Training sandbox | `bma.test` | Skip T-12-23-9 and T-12-23-15 to 19 and 25 |
| **Training mentors have no email account** | Platform, Training sandbox | On | Skip T-12-23-15 to 19 and 25: an approval would create a real Google account |
| **Hold repeat volunteer applications** | Staff and mentor tools, Mentor logins | On | Set it On in T-12-23-5 |
| **Sign-in emails from the application** | Email, Sign-in emails | On | Skip T-12-23-28 and 29 |
| **Feedback surveys** | Business Evaluation, Business Evaluation | On | T-12-23-13 and 20 cannot run |
| **Ambassador Program** | Staff and mentor tools | On | T-12-23-21 cannot run |
| **Analytics upgrade** | Staff and mentor tools, Analytics | On | No drill-down or Export to Excel on the figures pages, by design; report it |

This also reads the guide's section 3 line on where *Sandbox address domain* is. Where a name on screen differs from the table, find it by the key and report the name.

**T-12-23-5 · The switches on.** Go and report. For each: write down the value, set it **On**, give the Reason, **Save**, and report the message. Expected: `<name> is saved as On. This setting has no check, so nothing was checked.` (`setup/frontend/app.js`). None needs a restart.

| Setting on screen | Key | Where | Reason |
|---|---|---|---|
| **Figures in team applications** | `HOSTED_FIGURES` | Staff and mentor tools, Analytics | `124: figures pages, left on` |
| **Member registration form** | `MEMBER_REGISTRATION` | Staff and mentor tools, Mentor logins | `130: live check, set back the same day` |
| **Campaign list query** | `CAMPAIGN_LIST_QUERY` | Marketing Management, Campaign lists | `141: live check, set back the same day` |

Set each for the whole system, never for a team or a person. Undo: **Reset to deployment value**. The nightly reset does not undo a setting. While *Member registration form* is on, `/member/` is a public page. Failure: a save refused, or a value that does not read On after a reload.

## 3. As `joe.mentor@bma.test` (Joe Mentor) — first visit, about 14 minutes

**T-12-23-6 · 138, the guide's lines for Joe Mentor, before the assignment.** Go and report (read only). Compare word for word:

- 2.6: Client Management reads `8 engagements` and lists the eight named clients, Ashgrove Cabinetry among them.
- 5.1.1: seven panels; left: Chapter News, Reminders, My clients, My Analytics, Chapter Analytics; right: My Events, Chapter Events.
- 5.1.2: My clients reads `6 clients`, Ashgrove Cabinetry marked *co-mentor*, Nightjar Studios On-Hold.
- 5.1.4: My Settings' seven panels: Text size, Date format, Password, My details, Notifications, Home page, My access.
- 5.1.5 and 5.1.5a: the menu's four entries; the Mentors grid holds 27.
- 5.1.7: under his name in Client Management, **Training for this application**; the guide says three courses. **This line may now be wrong**: it was read on 12-22-26 while courses came from the central system, and since 17:33 UTC that day they come from the release (`HANDOVER.md`, 145). Write down every course shown.
- 5.2.1: five Active, one On-Hold, two Completed.
- **The rewritten sequence 5.2.6, 5.2.7, done as written:** open `Brightline Bakehouse — Mentoring`; click **Details** (the engagement across the top, then Company and Client Business Profile); scroll to **Client Contacts** (Dana Whitcomb with phone, email and city, and **Complete** under Agreements).
- 5.2.8 and Stop 6 step 2: Sessions completed, 7; Days since last contact, 71 expected today (70 on 12-22-26); a chart of Sessions per month; Recent sessions, 8 records.
- 5.2.9, 5.2.9a and Stop 5: `Marlow Pet Supply` is Completed with a **Next session** callout; twelve sessions, eleven Completed and one Scheduled.
- Stop 6 step 3, the home page's Chapter Analytics: 12 clients served, 47 sessions, 47 hours, 18 active mentors, 11 active engagements.
- Section 7: My Email shows one conversation, "Cash-flow forecast for the new oven".

Failure: any difference, except figures the guide says can move; report those with today's value.

## 4. As `kitty.cat@bma.test` (Kitty Cat) — about 16 minutes

**T-12-23-7 · 150 and 138, before the assignment.** Go and report (read only). Client Administration.

1. Click **Review Mentors**. Expected (guide 5.3.4): the window **Available Mentors**, 19 Active of 27. **Write down Joe Mentor's Active Clients, Available, Assigned (30d) and Last Assigned.** Expected Available: `0`. Screenshot. Click **Close**. Do not reload the page from here until T-12-23-8 is done.
2. Guide 5.3.1: Ember Lane Florists, Kestrel Fabrication, Pinehurst Tutoring and Quarry Street Coffee are Submitted.
3. **The rewritten sequence 5.3.2 to 5.3.2b, done as written** (Stop 3, steps 1 to 5, is the same path; compare its words too). In the row `Ember Lane Florists`, **Select a mentor…**: ten mentors, and Joe Mentor reads `Joe Mentor (capacity 0)` (`assignments/frontend/app.js`, line 394). Choose him: nothing is assigned yet. Press **Assign**: a window `Assign “Ember Lane Florists — Mentoring” to Joe Mentor…?` with the body `This sets the engagement to “Pending Acceptance” and reassigns its contact(s) and client records to the mentor's user.`, **Cancel** and **Assign**.

**T-12-23-8 · 150 and 138, the assignment, and Review Mentors without a reload.** Go and report.

1. In that window press **Assign**. Expected within about 20 seconds: the row reads **Pending Acceptance** and Joe Mentor; an email window opens addressed to Joe Mentor, subject and message empty (guide 5.3.2c; decision 150.3 is still open, so a filled-in email is a difference to report, not a fault).
2. Guide 5.3.3: press **Cancel**. Never press Send here.
3. **Without reloading**, click **Review Mentors**. Expected for Joe Mentor: Active Clients one more than in T-12-23-7 (6 of 5), Available `0`, Last Assigned today. Screenshot.
4. Guide 5.3.4a: sort by **Last Assigned**, oldest first: Tommy Tranell, Partner Manager, Sally Sponsor; mentors never given a client last, both ways.
5. In **Filter**, set **Has capacity** to Yes: Joe Mentor is not listed. **Clear**, then **Close**.
6. In the row `Kestrel Fabrication`, open the mentor drop-down without choosing: Joe Mentor reads `(capacity 0)`.

Save: the assignment, on Ember Lane Florists and Joe Mentor's records. Undo: the 09:00 UTC reset. Failure: Available reads `Unlimited` or `-1`; `(capacity -1)`; the old date or count before a reload; Joe Mentor passing Has capacity Yes.

**T-12-23-9 · One Send to an invented address, refused.** Go and report. Only if T-12-23-4 read `bma.test`.

1. Open any engagement in Client Administration and click a contact's email address. The **New email** window opens.
2. Read **From**: the Association's shared mailbox. Empty **To** and type `sitting.refused@bma.test`. Cc and Bcc stay closed. Subject: `Sitting 12-23: this must be refused`. Message: `This must be refused.`
3. Read To, Cc and Bcc once more. If any address does not end `@bma.test`, do not press Send.
4. Press **Send** once. Expected in the window's foot, word for word: `Not sent: sitting.refused@bma.test is an invented training address (on bma.test), and this system never sends to, shares with or lists one. System Settings → Platform → Training sandbox → Sandbox address domain.` (`core/gmail.py`, `send`; `core/sandbox_addresses.py`, `refusal`). Screenshot.
5. Press **Cancel**, then **Discard draft**.

Save: none. The refusal comes before any call to Google. The guide's section 3 quotes the sentence without `Not sent: ` at its start; report that as a guide point. Failure: `Sent.`, or any other message. If it says `Sent.`, press nothing more and report at once: the address can never receive mail, but the guard would be broken, so T-12-23-15 to 19 and 25 are skipped.

## 5. As `joe.mentor@bma.test` (Joe Mentor) — second visit, about 3 minutes

**T-12-23-10 · 138, Stop 4 step 1 and section 9.** Go and report (read only). Client Management: nine clients; `Ember Lane Florists` at **Pending Acceptance** with **Accept** and **Decline**. Press neither.

## 6. As `partner.manager@bma.test` (Partner Manager) — about 5 minutes

**T-12-23-11 · 138, the guide's lines for Partner Manager.** Go and report (read only). `Cuyahoga Small Business Alliance`: 5.5.2, five sessions, one an Ambassador Contact; 5.5.4 and 6.6 step 3, `1 referred client`, `Salt & Sable Catering — Mentoring` (decision 150.2 is open); 5.5.5, the Discussion pane is empty.

## 7. As `mentor.admin@bma.test` (Mentor Admin) — first visit, about 28 minutes

**T-12-23-12 · 150 and 138, Update Mentor Status, before the registrations.** Go and report. Mentor Administration.

1. Press **Update Mentor Status**. Expected: the window **Mentor status check**, opening `Checked 27 mentor(s): does the login user exist, does the mentor's mailbox exist, and is it in the members group. Record statuses were refreshed. Nothing was created — open a mentor to set up a missing account.` (`mentoradmin/frontend/app.js`, line 795). The training people read `training mentor, no email account` under Mailbox (guide 5.4.4). Close it.
2. On the roster, Joe Mentor's Available reads `0`.
3. Open Joe Mentor: personal email `j.mentor@bma.test`, chapter email `joe.mentor@bma.test` (guide section 4).
4. Under the name's menu, **Training for this application**: the course *Mentor Administration — from applicant to active mentor* shows (guide 5.10).

Save: record statuses only. Undo: the 09:00 UTC reset. Failure: `@cbmentors.org` anywhere; Available `Unlimited` or `-1`.

**T-12-23-13 · 124, Feedback figures in Mentor Administration: the page Doug looks at.** Go and report (read only). Mentor Admin is not on the Analytics team, so this is the check that proves the ruling.

1. On the roster, set the Status filter to Active and type `Joe` in the search. The toolbar has **Feedback figures**. Click it: the same tab opens a page headed **Feedback figures** with **← Back to Mentors**.
2. Expected, **seven** panels: Responses received; Net promoter score; Mentoring feedback: average by month; Event feedback: average by month; Evaluation feedback: average by month; **By mentor**; Open follow-ups. **By event is absent.** (`analytics/feedback.py`.)
3. The training data held no feedback on 12-20-26, so tables are likely to read `Nothing to show.` and charts `No data in this range.` (`frontend/shared/charts.js`). That is correct. Report what each panel reads.
4. Change **Time range** to another choice, then back. Choose the custom range, leave a day empty, press **Apply**: `Choose both a From day and a To day, then click Apply.` Press **Refresh**.
5. Click the Responses received figure: a pop-up opens, with records or a sentence saying why there are none. Report its words. Close it.
6. On a panel, **Other Actions ▾** holds **Export to Excel**. Press it once on By mentor; report what the page says. The tester's browser may not keep the file; that is not a failure.
7. **← Back to Mentors**: the roster still has the Active filter and the search `Joe`. Clear both.
8. `open /analytics/`: refused, `Your account is not authorized to use Analytics (requires the Analytics Admin Team).` (`analytics/router.py`).

**Screenshots for Doug:** `124-roster-button` (1440), `124-ma-wide` (`--full`, 1440), `124-ma-drill` (1440), `124-ma-700` (`--full`, 700), `124-ma-420` (`--full`, 420). Then `width 1440`. Because the panels are likely to be empty, also tell the coordinator that `scripts/dev/hosted_mentoradmin_preview.py` draws the same page with example figures on a local copy.

Failure: By event shown; By mentor missing; `/analytics/` opening; a panel cut off, or half the width empty, at 700; a greyed-out button.

**T-12-23-14 · 124, the other two pages refuse a person outside their team.** Go and report (read only).

- `open /ops/figures.html`: no figure, and `Feedback figures in Submission Admin are for the Marketing Admin Team. Ask a staff administrator if you need it.`
- `open /ambassador/review/figures.html`: `Program figures in Ambassador Review are for the Marketing Admin Team. Ask a staff administrator if you need it.` (`analytics/router.py`, `_hosted_gate`).

The team named is whatever the setting holds. Failure: any figure drawn.

**T-12-23-15 · 130, two people register at `/member/`.** Go and report. Only if T-12-23-4 allows it. The form is public, so staying signed in changes nothing.

1. `open /member/`. Expected: the heading **Become a Member**, `Join the chapter as a member who helps without mentoring clients. It takes about five minutes.`, two steps, About You and How You Would Help (`forms/member/frontend/index.html`). Screenshots `130-member-wide` and `130-member-420`.
2. Fill in, for Mona: First Name `Mona`; Last Name `Testmember`; Email and Confirm Email `mona.home@bma.test`; ZIP Code `44113`; Phone `2165550151`; How should we contact you? `Email`. **Next**.
3. How would you like to help? `Office and administration`. Tell us about yourself…: `Sitting test 12-23-26. I have spoken to Kitty Cat.` Leave *How did you hear* empty. Tick the terms box, not the text-message box. **Submit Application**. Expected: `Thank you.` and `Your member application has been received. A member of the Business Mentors Association team will review it and be in touch.`
4. The same for Nora: `Nora`, `Testmember`, `nora.home@bma.test` twice, `44113`, `2165550152`, `Email`; `Other`; `Sitting test 12-23-26. For the refusal.`; the terms box; **Submit Application**.
5. Back on the roster, press **Refresh** until both show (a minute or two). Expected for each: Type **Member**, Status **Candidate**.

Save: for each, a Contact, a profile, a receipt and an application row; perhaps a lead (fact 1). Undo: the resets. No email is sent. Failure: the address refused as invalid; no candidate after 5 minutes.

**T-12-23-16 · 130, a member with no teams is refused.** Go and report. Open **Nora Testmember**.

1. Details opens with **About this applicant**: `Would like to help with: Other`, then her words. **Agreements** reads `Terms accepted` (`mentoradmin/views.py`). No line about the ethics agreement.
2. **Edit**. Under **Permission teams**: `These teams are given when this person is approved.`, with nothing ticked.
3. Set **Status** to `Approved`; **Save changes**. The window **This record is still incomplete** lists `training completed not confirmed`; press **Save anyway**.
4. Expected in the Edit window, word for word: `This member was not approved. No teams are chosen for them, and a member is never given the Mentor Team by default. Choose their teams under Permission teams on this record, then approve again.` (`mentoradmin/service.py`, line 566). **Save changes** stays live. Screenshot.
5. Tick `Client Administration Team`, do **not** press Save teams, and press **Save changes** again: `This member was not approved. The teams you ticked are not saved yet. Press Save teams under Permission teams, then approve again.` (`mentoradmin/frontend/app.js`, line 2387).
6. **Cancel**, **Discard changes**. Reopen her: still **Candidate**, no login.

Save: none. Failure: the status saved; a login made; the Mentor Team ticked; a greyed-out button.

**T-12-23-17 · 130, one approval on exactly one team.** Go and report. Open **Mona Testmember**. A screenshot at every step.

1. Read her personal email: it must be `mona.home@bma.test`. If it ends in anything else, stop this check.
2. Agreements reads `Terms accepted`. **Edit**; under Permission teams tick only `Client Administration Team`; **Save teams**. Expected: `Teams saved. They are given when this person is approved.`
3. Status `Accepted-Provisional`; **Save changes**; **Save anyway**. Expected: `Saved. Setting up a training member…`, then a window **Setting up a training member** with `Mona Testmember is a training mentor, so no email account was made. Their mentor address is mona.testmember@bma.test.`, `Status set to Provisional` and `Mona Testmember is ready as a training mentor, with no email account.` **Close**. ("Training mentor" for a member is known wording, 146.)
4. **If the window's title says "the member's email account", or a line begins "Checking for the member email account", report it at once and save nothing more on any person:** the training rule is not acting, and a real Google account may be being made.
5. Reopen her: Status Provisional; Permission teams still has only Client Administration Team ticked.
6. Status `Approved`; **Save changes**; **Save anyway**. Expected: a window **Setting up a training member's login**, ending `Created the login mona.testmember@bma.test in Client Administration Team. No welcome email was sent, because Mona Testmember is a training mentor.` **Close**.
7. Reopen her: Status Approved; Permission teams has exactly one tick, **Client Administration Team**, and **not** the Mentor Team. History has a line for the teams chosen and one for the login.

Save: her profile, Contact and a CRM login. Undo: the 09:00 UTC reset, which restores the CRM's user accounts too. No Google account and no email. Failure: any second team; a temporary password shown; `sent a welcome email`.

**Cannot be checked:** signing in as Mona to see only her team's applications. Her login has no password, and setting one is not the tester's.

**T-12-23-18 · 130, the approved member sends the volunteer form.** Go and report.

1. `open /volunteer/`. Expected under the heading: `Not planning to mentor? Join as a member instead.`
2. About You: `Mona`, `Testmember`, `mona.home@bma.test` twice, `44113`, `2165550151`, `Email`. **Next**.
3. Why would you like to volunteer? `Sitting test: I would like to mentor too.` Describe your work experience: `Sitting test: twenty years in print.` No resume. Are you currently employed? the first choice offered; write it down. **Next**.
4. Industry Experience: tick one. Areas of Expertise: tick one. Write both down. **Next**.
5. How did you hear about Business Mentors Association? the first choice; write it down. Leave the felony question unanswered: a Yes is decision 130.10. Tick the terms box. **Submit Application**. Expected: `Thank you.`

Save: one application row and a receipt; the application is held before any other CRM record is written. Undo: the resets. Failure: the form refuses the address.

## 8. As `mark.marketing@bma.test` (Mark Marketing) — second visit, about 32 minutes

**T-12-23-19 · 130, Add mentoring to the existing profile.** Go and report. Submission Admin.

1. The volunteer row for `mona.home@bma.test`: Intake status **Held-Duplicate**. Open it. **Why it is held**: `This person already has a mentor profile: Mona Testmember (Approved), CMentorProfile/<id>. Matched by the contact with the email mona.home@bma.test. They are a member who does not mentor.` Screenshot.
2. **Profile ▾** reads `This person is already a member who does not mentor.`, then **Add mentoring to the existing profile**, **Make a second profile anyway**, and `A second profile would take the person's contact from the first profile, so it cannot be made.` (`ops/frontend/app.js`, `mentorProfileControl`). Do not press Make a second profile anyway.
3. Press **Add mentoring to the existing profile**. The pop-up: `Mona Testmember is already a member. Their mentoring answers and their acceptance of the mentor code and the ethics agreement go onto their own profile. No second profile is made.`; `They stay a member, with the same status, sign-in and teams. To make them a mentor, change their type to Mentor in Mentor Administration.`; then `These answers are not added, because an answer already on file is never replaced or the CRM has no place for the new one. They stay on this submission:` with **Why would you like to volunteer?** Expected to be the only one, because her registration filled that box. A choice the CRM does not have is named too, ending `(not one of the CRM's choices)`; report it.
4. Press **Add mentoring**. Expected: `Mentoring is being added to Mona Testmember's profile. This takes a minute or two.` Go on with T-12-23-20, then come back.
5. Then: Intake status **Completed**; Details shows **Answers not added to the profile** with the same line. Write down the reference (the first 8 characters).

Save: her profile and Contact, empty fields only. Undo: the resets. Failure: the action not offered; still held after 5 minutes; a second Mona Testmember on any screen.

**T-12-23-20 · 124, Feedback figures in Submission Admin.** Go and report (read only). In the queue set one filter, then **Feedback figures**. Expected: **← Back to Submissions**, and **eight** panels, By mentor and By event both there, because Mark Marketing is on the Analytics team (fact 3). Try the date range, one figure's pop-up and one **Export to Excel**. Back returns to the queue as filtered; clear the filter. Shots `124-ops-wide` (1440, `--full`), `124-ops-700`, `124-ops-420`. Failure: By event missing; the filter lost.

**T-12-23-21 · 124, Program figures in Ambassador Review.** Go and report (read only). Ambassador Review, **Program figures**. Expected: **← Back to the review list**, and eight panels: Active ambassadors; Activities reported; Open follow-ups; Contacts awaiting review; Active ambassadors by month; Activities by type; Referrals made and applied; Contacts with known records. With the range at its opening choice, compare Activities reported with the training data's four Ambassador reports, all Joe Mentor's, so Active ambassadors should read 1. Click a figure: `This figure is calculated in code from several sources, so it cannot list the records behind it. Ask an analytics author for a metric built in the metric builder if you need the records.` (`analytics/drill.py`; known, a point for Doug's review, not a failure). Shots `124-amb-wide`, `124-amb-700`, `124-amb-420`. Then `width 1440`.

**T-12-23-22 · 141, a list of leads with an "any of" set.** Go and report. Marketing Management, **Lists**, **+ New list**.

1. Name `T 12-23 any of`, Dynamic, **Create**. Expected: `List created. Build who it includes — the count updates as you go — then Save list.`
2. In the Include group choose **Leads**. The set reads **All of**, `these must be true`. **Choose a field**: the window **Choose a field**; type `lead status`; choose **Lead status**. Test `is one of`; tick **Unqualified** and **Qualified**.
3. **+ Set of conditions**: a set inside reads **Any of**, `these may be true: one is enough`. First condition: **Lead status** `is one of` **Unqualified**. **+ Condition**; second: **Lead Source** `is one of` **List**.
4. Expected count: **5 people**: the four Unqualified leads and Marcus Bell. Counted by hand from T-12-23-2: 4 Unqualified, 2 whose source is List, and Hannah Kowalski is in both, so 4 + 2 − 1 = 5. The names come from `scripts/sandbox/seed_outreach_data.py`: Detroit Shoreway Signs, Collinwood Records, Hannah Kowalski, Brightline Bakehouse, Marcus Bell. An answer of 1 would mean "any of" ran as "all of".
5. **Save list**. Go back to **← Lists**, reload the page, open the list again. Expected: the same tree, the same 5. Its sentence on Lists: `Leads where Lead status is one of Unqualified, Qualified and (Lead status is one of Unqualified or Lead Source is one of List).` (`campaigns/audience.py`; the order of ticked values may differ). **View members**: the five names. Shots of the builder at 1440 and 700.
6. Add an empty condition and press **Save list**: the pop-up **The list was not saved**, `One condition is not finished. Complete it or remove it, then save again.` Close it and **Discard**.

Save: one list, an application row. Undo: the 10:00 UTC reset. No send. Leave *Keep …* (Constant Contact) alone. Failure: another count; a tree that reopens changed; an internal field name on screen.

**T-12-23-23 · 141, a field through many records, and a field three links away.** Go and report. **+ New list**, `T 12-23 links`, Dynamic, group **Clients**. The names of links and fields come from the CRM: read them on screen and report them. The internal names below are for finding them, and are never shown.

1. **Many records:** open the client's linked contacts (marked `many records`; `engagementContacts`), choose the last name, test `is exactly`, value `Whitcomb`. Expected under it: `Met when at least one of the linked records matches (…).` Count: **1**, Brightline Bakehouse, whose contact is Dana Whitcomb (T-12-23-6). Compare by hand in Directories, Contacts: every Whitcomb, and that person's clients.
2. **Counted once:** add a second condition through the client's sessions (`engagementSessions`): the session's status `is one of` **Completed**. Count: still **1**. She has seven completed sessions; an answer of 7 would mean each session was counted.
3. **Three links away:** remove both conditions. Open the client profile (`engagementClient`), then its company (`linkedCompany`), then the company's contacts (`contacts`), and choose the last name; `is exactly` `Whitcomb`. The button shows the whole path, with an arrow between the records. Expected: **1**, Brightline Bakehouse. If it is 0, open Dana Whitcomb in Directories and read whether her company is Brightline Bakehouse; report both.
4. Leave this condition in place and press **Save list**.

Save, undo and send: as T-12-23-22. Failure: a count that differs from the hand count; a client counted twice; the third link not offered.

**T-12-23-24 · 141, the count's speed with the switch on.** Go and report. Wait until nothing in Lists has been touched for 11 minutes, because the field descriptions are now kept ten minutes (`campaigns/list_fields.py`, `KEEP_SECONDS`); use the wait for T-12-23-19 step 5 and T-12-23-21. Then, timed as in T-12-23-1:

1. `All leads for postcards`, **Refresh**: **on, first**; again at once: **on, again**; after 90 seconds: **on, after a pause**. Expected each time: 13 people, postcard 3, as with the switch off.
2. `T 12-23 links`, **Refresh**, the same three moments. It has no "off" figure, because three links and many records do not run with the switch off.

Report a table of off and on, in seconds, with the CRM calls the log gives. On 12-22-26, before the repair, requests with the switch on took 4 to 6 seconds, and the slowest with it off took 2.1. **What counts as a failure is this plan's judgement, because no ruling sets a limit:** "on, after a pause" at 4 seconds or more, or no faster than "on, first", because then the repair does not work here. Different people with the switch on and off is always a failure.

## 9. As `mentor.admin@bma.test` (Mentor Admin) — second visit, about 7 minutes

**T-12-23-25 · 130, the member becomes a mentor.** Go and report. Open **Mona Testmember**.

1. Expected under her name: `Applied to mentor on Dec 23, 2026, submission <the reference of T-12-23-19>` (`mentoradmin/views.py`). Type still **Member**, Status still **Approved**, Agreements still `Terms accepted`. The expertise, the industry and the work experience of T-12-23-18 are on the record; About this applicant still holds her registration's words. Screenshot.
2. **Edit**, **Type** to `Mentor`, **Save changes**, **Save anyway** (`training completed not confirmed` is right: no training was ticked). Expected: `Saved.` and **no** set-up window.
3. Reopen her. **Agreements reads `All accepted`**, with nothing pending: not the ethics agreement, the terms or the mentor code. Screenshot.
4. Permission teams: still only **Client Administration Team**.
5. In Directories, Contacts, her contact's type reads **Mentor**, not Member. If Mentor Admin cannot open Directories, report it and skip this line.

Save: her type and her Contact's type. Undo: the 09:00 UTC reset. Failure: any word `pending` in Agreements; the Mentor Team added; a second login.

## 10. As `tester.admin@bma.test` (Tester Admin) — second visit, about 6 minutes

**T-12-23-26 · The switches back.** Go and report.

1. User Administration: `mona.testmember@bma.test` is on one team, Client Administration Team. Read only.
2. `/setup`: **Campaign list query**, **Reset to deployment value**, Reason `141: live check done`. Reload: Off, Default.
3. **Member registration form**: **Reset to deployment value**, Reason `130: live check done`. Reload: Off, Default. If T-12-23-5 found it already on, leave it as it was found.
4. **Hold repeat volunteer applications**: as found; on.
5. **Figures in team applications**: On. **It stays on.**
6. `open /member/`: not found.

Then the menu under the name, **Sign Out**.

## 11. Signed out — about 10 minutes

**T-12-23-27 · 138, the sign-in page and Stop 1.** Go and report. Nothing is saved.

- Guide 2.2, 2.3 and 2.7: the page names Business Mentors Association; boxes **Username** and **Password**; the button **Sign in**; the menu entry was **Sign Out**.
- **Stop 1, steps 1 to 8, done as written, with the guide's own values** (section 6.2). `open /client-intake/`. At step 3, press **Next** once before filling Zip Code, to read `Please complete the highlighted fields before continuing.` At step 8 the button is **Submit Request**. **Never press it.** Leave the page.

Failure: a step a presenter could not follow; another label; a required box the guide does not fill.

**T-12-23-28 · 107, "Forgot your password?" for Tess Tester.** **Ask: go A.** Only with the go, and only if T-12-23-4 read *Sign-in emails from the application* On.

1. First `uv run python scripts/tester/read_mailbox.py --check`: both read-only scopes granted. If not, stop here.
2. `open /`, **Forgot your password?** Expected: **Reset your password**, `Enter your username and the email address on your account, and we'll email you a link to choose a new password.` (`frontend/shared/signin.js`).
3. **Username** `tess.tester@mentorsassociation.org`; **Email address** the same. Check both, then press **Email me a reset link** **once** and write down the time.
4. Expected, word for word: `If that user name and email address belong to a sign-in here, an email with a link to choose a new password is on its way. The link works once. If nothing arrives within a few minutes, check your spam folder, then ask an administrator.` (`passwords/service.py`, `FORGOT_SENT`). These words show whether or not a link was sent, so they prove nothing alone. Screenshot.

Save: one link, which can be used for 2 hours unless the setting says otherwise. Undo: none needed; it lapses, and the 10:00 UTC reset clears applications' rows. Failure: `A password reset email is on its way…`, which is the CRM's own mail and not the application's.

**T-12-23-29 · 107, the email arrived.** Go and report (read only). `uv run python scripts/tester/read_mailbox.py --since 15m --mail-only`, up to three times over 10 minutes. Expected: one message, from the shared mailbox, subject `Choose a new Business Mentors Association password` (`passwords/mail.py`), its first lines withheld by the script. Report from, subject and time. **Stop there:** do not look for the link, open it or set a password. Failure: nothing after 10 minutes; then read the web log for the line `passwords: forgot for tess.tester@mentorsassociation.org: <word>` (sent, nomatch, refused, disabled or failed) and report the word.

**T-12-23-30 · End.** `uv run python scripts/tester/browser.py stop`. Report `signedInStateLeft`.

---

## Every switch changed, and its final state

| Setting | Changed at | Final state |
|---|---|---|
| Figures in team applications (`HOSTED_FIGURES`) | On, T-12-23-5 | **On, left on** |
| Member registration form (`MEMBER_REGISTRATION`) | On, T-12-23-5; reset, T-12-23-26 | As found (Off expected) |
| Campaign list query (`CAMPAIGN_LIST_QUERY`) | On, T-12-23-5; reset, T-12-23-26 | Off, Default |
| Hold repeat volunteer applications (`VOLUNTEER_PROFILE_HOLD`) | Only if found Off | On, as since 12-08-26 |

*Member registration form* is put back because its page is public on a real chapter's address and Doug has not yet read it there. If the sitting stops early, the coordinator makes sure the two resets are done: the nightly reset does not undo a setting.

## Records left until the reset of 12-24-26

Ember Lane Florists assigned to Joe Mentor; Mona Testmember (profile, Contact, login) and Nora Testmember (profile, Contact); their submissions and receipts; the lists `T 12-23 any of` and `T 12-23 links`; list counts; record statuses.

## Not in this sitting

- **Real mail:** any Send but T-12-23-9's; the guide's 5.3.3 Send; a campaign's Sign off, Send or Build the list; a feedback survey send, which would fill the figures pages and needs Doug's go and a real address (134).
- **A Google account:** any approval of a person whose personal email does not end `@bma.test`.
- **A password:** opening the link, **Set my password**, `scripts/tester/set_member_password.py`, a password for Mona Testmember.
- **Another system:** Cleveland's production, `bma-central`, the chapters.
- **A CRM change:** applying `scripts/plans/member-application-options.json`.
- **130:** the member form sent twice from one address. The 24-hour near-duplicate hold catches it before the hold this topic built, so it needs that setting changed for the check.
- **138:** the rehearsal; the durations; Sally Sponsor's walkthrough, unchanged since revision 0.5.
- **124:** the course steps 8.3, 4.5 and 4.6 (task 7), held until the course texts are released.

## What the tester reports

As `coordination/tester.md`, "Its report", by check id: passed, failed, skipped or could not run, and why; for each failure the expected and the seen text, word for word; the timing table; the values of T-12-23-4; every link and field name read in T-12-23-23; the guide's lines that did not match, in the guide's order; the full path of every screenshot, Doug's five for topic 124 first; each switch's final state read after a reload; and that the sitting ended with `stop`. If the permission check refuses a step, report the refusal in one line and go on (rule 7).

## Added 12-22-26 14:40: release 0.512.0

Read-only but for the one contribution, which tonight's reset undoes (rule 7). Run each with that person's other checks.

- **154, as Partner Manager:** Partner Management opens on every partner. Filter, Manager, *My partners*: only the partners that name Partner Manager as manager or additional manager (expected 7 of 8, Maple Ridge Enterprise Center gone; compare with the Partner Manager column). Reload: the choice stays. Clear: all of them.
- **154, as Sally Sponsor (one more sign-in):** Funder Management the same with *My funders* (expected 1 of 6, Harrowgate Family Trust).
- **154, as Joe Mentor:** Client Management's Filter shows no Manager group.
- **153, as Sally Sponsor:** on Harrowgate Family Trust add a contribution "T154 test", edit its amount, then open History: both saves are listed with old and new values.
- **153, as Partner Manager, 1440 x 900:** on Cuyahoga Small Business Alliance, Details, Partner Contacts, the second contact's *Other Actions ▾* shows every item, *End on this record* included, without scrolling.

- **162, release 0.512.4, as Joe Mentor:** in the Directories, Mentors, search a mentor's first and last name, then three words: the mentor is found, with no error.

- **164, release 0.515.0:** *Reminders by rules* and *Contact date rules* stay on. As Tester Admin, System Settings, Reminders tab: it opens; run Operations, *Count partner and funder contact reminders*, and keep the numbers; switch Partner contact and Funder contact on. As Partner Manager and as Sally Sponsor: the rows are for Active records they manage; dismiss one; it stays gone. As Sally: a funder's Contact cadence saves and survives a reload. Then both types off again. Expect the home page words the guide of topic 138 quotes to differ from before.

000.15: Doug's go for the password email to Tess Tester is given (12-22-26 14:31).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 12:47 | Claude (Claude Code, helper 000-sitting-plan-12-23) | First version: 30 checks in ten sign-ins and a signed-out end, for topics 107, 124, 130, 138, 141 and 150 and one refused send. |
