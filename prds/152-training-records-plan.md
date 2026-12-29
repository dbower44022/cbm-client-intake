# 152 — The prepared records of three training courses

Last Updated: 12-29-26 15:22 · Revision 0.2 — change log at the end.

Topic 152-training-records, with `OPEN-ITEMS.md` #150 point (8). Doug's request of 12-22-26 12:56 is in `coordination/kickoff/152-training-records.md`. Nothing here has been applied. Every "read" below is a read of the Association's training CRM on 12-22-26.

Words used here. "The Association" is the Business Mentors Association, whose system is the training system. "The clean copy" is the baseline the nightly reset restores. "The capture" is the moment a new clean copy is saved. The three courses are Doug's drafts, all three opened and read:

- **Course 1**, *Mentor Administration — onboarding a new mentor* (https://claude.ai/artifact/GPEbJhFQJyf7RjnbyNWPBz). Confirmed: the draft titled "Mentor Administration course — draft" is the onboarding course.
- **Course 2**, *Mentor Administration — looking after active mentors* (https://claude.ai/artifact/Ku7KUMtzxBHn3XgscKyvX6).
- **Course 3**, *Client Management — working with your clients* (https://claude.ai/artifact/WNzX5WnBFXQE9X9C8La386).

## Decisions for Doug

**Settled 12-29-26.** 152.2, "accept all three": decision 1 is (a), a limit of 7; decision 2 is (a), no password; decision 3 is (a), the two steps reworded, in section 9. 153.1, "yes, add them with the night of topic 152": the grant record types are in the night.

1. **How many clients does Joe Mentor say he can take?** He holds five today and his limit is 5. Maria Lopez and Ben Carter make seven.
   - (a) **7.** He still reads full, so every guide line that says "capacity 0" or "Available reads 0" stays right. Only "the five clients he said he can take" changes, to seven.
   - (b) **5, as now.** No record changes, but the main training mentor shows 7 clients of 5, and course 2 teaches that a mentor at 0 gets nobody new.
   - (c) **10.** He reads "capacity 3" and assigning to him looks natural, but the guide's point that a full mentor can still be chosen is lost, and those lines are rewritten.
   - **Recommended: (a).** Cost: two lines of the guide. The code on this branch carries 7; another answer is one number in `COMPLETE_MENTORS`.
2. **Do the five new sign-ins get a password?** Tara Bell, Victor Lane, Wendy Cho, Yusuf Adams and Zoe Grant.
   - (a) **None.** The sign-ins exist, are active and are linked, which is all the courses read. Nobody can sign in as them.
   - (b) **Doug sets them on the night**, at the keyboard, before the capture. A trainer could then show Ben Carter in Tara Bell's own list after course 3, step 7.3. Five more passwords to keep, one of them for a mentor who has left.
   - **Recommended: (a).** No course signs in as them. Cost: adding a password later needs another capture, or it is gone the next morning.
3. **Course 2 asks for a last session date that Mentor Administration does not show** (steps 1.4 and 3.1). The card has no such field, and its Sessions line is not drawn on this CRM, because the CRM's own session totals read empty for Joe Mentor too.
   - (a) **Reword the two steps** to the mentor's **Analytics** tab, whose **Clients** table shows each client's *Last contact*. The seeder sets it to the last session, so Victor Lane reads about five months. No code.
   - (b) **Add "Last session" to the card**, worked out from the sessions. Better for staff on the real systems, who have no other sign on the card that a mentor went quiet. One build and release.
   - **Recommended: (a) for the course now, and (b) as its own topic if Doug wants it.** Cost of (a): one more click for the trainee. To check on screen first: that the Analytics tab shows to the Mentor Administration training sign-in.

The grant record types (153.1) are asked separately; section 5 has their place in the night.

## 1. What is in the CRM today

- **The statuses Inactive, Paused and Resigned all exist**, spelled so. So do Retired and Terminated.
- **No mentor lists Franchising**, in areas of expertise or in focus areas. The choice exists. The seeder checks again before its first write and stops if another mentor lists it.
- **None of the eight people or two businesses exists** as a contact, company, mentor profile, client profile, engagement, sign-in or lead.
- Marlow Pet Supply and Verdigris Ceramics each have one session Scheduled on 12-31-26.
- The CRM's own assignment email notifications are off, so creating records sends nothing.
- Not found: any mentor or client on a real address that this work would touch.

## 2. The code

| Where | What |
|---|---|
| `scripts/sandbox/seed_course_records.py` (new) | The six mentors, the two clients and eleven supporting clients. A dry run unless `--apply`. |
| `scripts/sandbox/training_logins.py` | Five more sign-ins, made as the existing ones are: Regular, Mentor Team, no password. |
| `scripts/sandbox/seed_training_data.py` | #150 (8), and Joe Mentor's limit (decision 1). |
| `scripts/sandbox/enrich_training_data.py` | *Hiring Your First Employee* moved ahead at each capture. |
| `tests/test_seed_course_records.py` (new) | The proofs, the date shift included. |

**Why a script of its own**, not `enrich_training_data.py`. The general seeder never rewrites a record it finds and spreads clients over mentors by their place in a list, so adding names there would move existing clients' mentors on a fresh load. The enrichment fills records others made. These records must be brought back to an exact state at every capture, dates included. Cost: one more script to run on a clean night.

**What it refuses.** Every CRM but the Association's, crm-test included. An apply stops before its first write when a sign-in is missing, a choice is not in the CRM's live list, another mentor lists Franchising, or the general training data is absent. It stops rather than write over a contact of the same name on a real address.

**The sign-ins and their passwords.** `training_logins.py --apply` makes a sign-in with no password. If decision 2 is (b), Doug runs the same script with `--set-passwords` in his own terminal: it asks for each password, shows nothing, and a blank skips. No session sees one.

**Zoe Grant's sign-in is active, on purpose.** Mentor Administration never closes a sign-in when a mentor resigns. User Administration lists it under "Active accounts of members who have left" (`users/health.py`, `LEFT_STATUSES`), and course 2, step 6.2, says exactly that. A closed sign-in would make the step false.

**The emails** are four `CCommunication` records under one `CConversation`. The script calls the CRM and nothing else. The conversation carries its own summary, so the worker does not send the text out to be summarised.

## 3. The records

All addresses are on `bma.test`. Each person's contact carries a personal address and a telephone number in the reserved 555-01 range. Mentors' contacts are typed Mentor, clients' Client.

### The mentors

| | Status | Record | Limit | Accepting | Course step |
|---|---|---|---|---|---|
| **Nora Quinn** | Candidate | Incomplete | none | no | 1: 2.1 to 2.3 |
| **Tara Bell** | Active | Complete | 4 | yes | 2: 1.2 to 1.4, 2.1 to 2.4, 7.2; 3: 7.1 to 7.3 |
| **Victor Lane** | Active | Complete | 4 | yes | 2: 3.1, 3.2 |
| **Wendy Cho** | Active | Complete | 3 | yes | 2: 2.1, 2.3, 4.1, 4.2 |
| **Yusuf Adams** | Paused | Complete | 3 | no | 2: 5.1, 5.2 |
| **Zoe Grant** | Resigned | Complete | 3 | no | 2: 6.1, 6.2 |

- **Nora Quinn:** personal email `n.quinn@bma.test`; terms and mentor code ticked, ethics agreement and training not; no chapter address and no sign-in, as for any Candidate. The badge lists exactly two things.
- **Tara Bell:** personal `t.bell@bma.test`, chapter `tara.bell@bma.test`, sign-in the same. Expertise Franchising, Operations & Process Improvement, Marketing & Branding. Client preferences filled in. The card reads Active 2, Max 4, Available 2, Assigned (30d) 1, Lifetime 6.
- **Victor Lane:** `v.lane@`, `victor.lane@`. Expertise Strategic Planning, Transportation and Logistics. Status notes empty. Active 2, Max 4, Available 2, Assigned (30d) 0, Lifetime 2.
- **Wendy Cho:** `w.cho@`, `wendy.cho@`. Expertise Franchising, Finance & Cash Flow Management. Active 3, Max 3, Available 0, Assigned (30d) 0, Lifetime 3. *Accepting new clients* is ticked: nothing in the application unticks it when a mentor is full, and the course teaches the count alone.
- **Yusuf Adams:** `y.adams@`, `yusuf.adams@`. Expertise Technology & Digital Transformation, Websites. Both pause dates.
- **Zoe Grant:** `z.grant@`, `zoe.grant@`. Expertise Human Resources & Talent Management. Departure date, and the reason *Relocated*.

The five with sign-ins also carry start, training and background check dates, industries, languages and years of experience. None is on the public website. The sign-in is on the profile and on the contact, which completeness asks of an Active mentor.

### The two clients, both Joe Mentor's

| Field | Maria Lopez | Ben Carter | Course 3 step |
|---|---|---|---|
| Company | Lopez Landscaping | Carter's Coffee Cart | 1.1, 1.3 |
| Contact email | `maria.lopez@bma.test` | `ben.carter@bma.test` | 8.2 |
| Status | Pending Acceptance | Active | 1.4, 1.5, 3.1 |
| Request | pricing, and hiring a first employee; in its second year | whether his prices cover his costs before a second cart | 2.2 |
| Industry sector | Administrative and Support and Waste Management, which is where landscaping sits in the CRM's list | Accommodation and Food Services | 2.2, 3.3 |
| Business stage, formation, staff, revenue, legal form | Early Stage, 380 days before the capture, 0, $50,000 to $100,000, LLC | Early Stage, 1,000 days before, 1, $100,000 to $250,000, Sole Proprietorship | 2.2, 3.3 |
| Sessions | none | three Completed with notes and next steps, one Scheduled | 3.2, 3.3 |
| Overview notes | none | filled in | 3.2 |
| Referring partner | none | **Steelyard Workforce Partners** | 3.4 |
| Emails | none | four, in *Prices for the larger drinks*; the last is Joe Mentor's | 8.1 |

*Northside Business Alliance* is a placeholder in the draft and not in the training data. Steelyard Workforce Partners is, and no guide or course quotes its counts; Cuyahoga's referred clients are quoted. The tie also goes through `core/partner_links.py`, or the nightly job would write it again after every reset. *Partners and funders* on Ben Carter's Overview therefore shows Steelyard, not "None associated yet".

### Eleven supporting clients, which the request does not mention

The application works out a mentor's client counts from real engagements. "2 active, 6 lifetime", "2 active" and "3 active" are therefore eleven engagements, each with an invented business and owner. Using existing clients instead would change mentors that the guide names.

- **Tara Bell:** Cobblestone Cookies (Active, the recent session), Bluebird Party Rentals (Assigned, the recent assignment), and four Completed: Old Mill Picture Framing, Sunrise Dog Walking, Elmwood Bicycle Tours, Redbrick Yoga.
- **Victor Lane:** Anchor Bay Marine Repair and Tremont Tailoring, both Active.
- **Wendy Cho:** Juniper Street Daycare, Canal Road Catering and Two Rivers Printing, all Active.

## 4. The dates

The nightly reset moves every date by the whole weeks since the capture. A date therefore ages by up to about eight days, then steps back a week. No single distance is right every day, so each is chosen to stay true through the whole swing. `tests/test_seed_course_records.py` checks every hour of twelve weeks, for five capture hours. No date is written in a name or a text, because the reset never moves those.

| Record | At the capture | On any later morning | Doug's words |
|---|---|---|---|
| Tara Bell, last session | 3 days before | 3 to 11 days ago | within the last two weeks |
| Tara Bell, newest client assigned | 10 days before | 10 to 18 days ago | 1 in the last 30 days |
| Tara Bell's and Wendy Cho's other clients assigned | 120 days before or more | always over 30 | |
| Victor Lane, last session | 150 days before | 150 to 158 days ago | about five months |
| Yusuf Adams, pause starts | 28 days before | 28 to 36 days ago | one month before |
| Yusuf Adams, pause ends | 64 days after | 56 to 64 days ahead | two months after |
| Zoe Grant, departure | 28 days before | 28 to 36 days ago | one month before |
| Maria Lopez, assigned | 3 days before | 3 to 11 days ago | |
| Ben Carter, completed sessions | 62, 34 and 6 days before | up to 8 days older | two or three |
| Ben Carter, next session | **11 days after** | 3 to 11 days ahead | about a week after |
| Ben Carter, emails | 30, 28, 12 and 5 days before | up to 8 days older | |
| *Hiring Your First Employee* | 28 days after | 20 to 28 days ahead | |
| Maria Lopez, business formed | 380 days before | **never moves** | in its second year |

- **Ben Carter's next session is set 11 days ahead, not 7.** Seven would fall into the past for part of every week and read as a session "still marked Scheduled". Eleven averages a week and always comes before the follow-up a trainee books two weeks out, so his Overview keeps naming the prepared one.
- **Maria Lopez's formation date is a fact the reset leaves alone.** "Second year" is true for about eleven months after a capture. Any capture sets it again.
- **"Last month" on the calendar cannot be promised.** Course 2, steps 5.1 and 6.1, says "a date last month". A date 28 to 36 days ago is sometimes this month and sometimes two months back. The course should say "about a month ago".
- **No unwanted Reminder on Joe Mentor's home page.** Both clients were in touch well inside 21 days, every completed session has notes, and the last email is his own. Maria Lopez gives the New row that step 1.1 describes.
- **The event.** *Hiring Your First Employee* reads 12-17-26, past, so registration is closed (it closes at the start). `refresh_upcoming_event` sets it 28 days ahead at each capture, as `refresh_upcoming_sessions` does for sessions, and keeps its length. *AI Tools for Small Business* and every other event are left alone.

## 5. The night

**Replaced on 12-29-26 by `prds/152-clean-night-run-sheet.md`**, which corrects this section: about 45 minutes of work, not 2 hours 40; dates moved by one week before the scripts run; the finished clients' two sessions; about 53 contact detail entries, not 64; the access script, `scripts/migrate_grant_roles.py`, now written; and the co-mentors' fifteen missing sessions (#176), stamped by the showcase script. The rest of this section is kept as the record of 12-22-26.

This joins 152, #150 (8), the event and, if Doug says yes to 153.1, the grant record types. The base is `prds/142-association-baseline/second-clean-night-run-sheet.md`; a run sheet of its own is written from this order once the decisions are in. That sheet's lines name the copy of 12-18-26 and must be fitted to `2026-12-22_044404`. "New" marks what this plan adds. Every command runs from `~/Dropbox/Projects/cbm-client-intake` with `PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env <script> --env-file ~/.config/cbm-bma/bma.env`, dry run first.

1. **Before.** The branch is merged and released; no push to `main` until the capture; nobody is on the system; no hold is set.
2. **(a), (b)** The read-only copy; today's clean copy kept aside as `golden-12-22-26`.
3. **(c)** Restore to `2026-12-22_044404`. This also removes today's test marks, such as *T153 Testcontact* and Ember Lane Florists' assignment.
4. **(d)** The support administrator: read only. The copy of 12-22-26 should already hold the account.
5. **New, only with 153.1: the grant record types.** `scripts/migrate_grant_schema.py`, before the capture, or the new tables are emptied every night. Then **the access**: Sponsor Manager Role (on the Sponsor Management Team) gets create yes, read all, edit all, delete no on CGrant, CGrantDeliverable and CGrantReport. No script gives it; one in the pattern of `scripts/migrate_contact_detail_roles.py` must be written first. The switch *Grants on funder records* must be on.
6. **New: the sign-ins.** `training_logins.py`. With decision 2 (b), `--set-passwords` follows.
7. **(f), changed:** `seed_training_data.py`, now with `--remove-finished-sessions` added to the dry run and the apply. This is the clean-up of the two existing sessions.
8. **(g), changed:** `enrich_training_data.py` now has an apply. Then the deepen script, the outreach seeder, the home page examples, the mentor directory and the domain check, as before.
9. **New: the course records.** `seed_course_records.py`, after all of (g), so nothing rewrites it. Dry run, apply, dry run.
10. **(g), last checks:** the audit; containment; then the contact details, which **now need their apply**, for the new people.
11. **(h), (i), (j), (k), (l)** as before: empty the applications' tables and put back the demo links, delete the receipts, check the stamps and the nightly jobs' dry runs, erase deleted rows, capture, read back.

**Expected length: about 2 hours 40 minutes** of work, or 2 hours 25 minutes without the grant record types. That is the last sheet's 2 hours 15 minutes, plus about 10 for the new steps and 15 for the grant types (estimated, not timed). Latest safe start 05:30 UTC, half past midnight Eastern.

### What each dry run should say

Read on 12-22-26 by running each one, except where marked.

| Step | Expected |
|---|---|
| Grant record types | `WOULD create entity CGrant`, `CGrantDeliverable`, `CGrantReport`, then their fields and links |
| Sign-ins | twelve `exists (regular)`, then five `would create`: tara.bell, victor.lane, wendy.cho, yusuf.adams, zoe.grant, each `Regular, teams Mentor Team` |
| General seeder | no `would set` line after the restore (today it names Ember Lane Florists, a tester's assignment); **ten** next sessions, not twelve; `would delete Marlow Pet Supply's session ahead` and `would delete Verdigris Ceramics's session ahead`; `created: nothing` |
| Enrichment | one line, `would move Hiring Your First Employee from … (28 days ahead)`, and `1 change(s).` |
| Course records, before | 97 `would create` lines: 13 companies, 19 contacts, 13 client profiles, 13 engagements, 6 mentor profiles, 28 sessions, 1 conversation, 4 messages. In all `171 change(s).`, and no line beginning `!` once the sign-ins exist |
| Course records, after the apply | `0 change(s).` and four count lines: Tara Bell 2, 4, 2, 1, 6; Victor Lane 2, 4, 2, 0, 2; Wendy Cho 3, 3, 0, 0, 3; Joe Mentor 7, 7, 0, 1, 9 (not run; proven against the test CRM) |
| Contact details | entries for the 19 new contacts and 13 new engagements, about 64 (worked out, not run), and `Errors: 0.` After the apply, 0 to create |
| Containment | `1 blocking issue(s).`, Tess Tester's own address, as before |

**Undo.** Before the capture: nothing to do, the 09:00 UTC restore removes everything, the five sign-ins included. After it: put `golden-12-22-26` back, as section 5 of the last run sheet does. Two things a restore does not undo: the grant record types and the role's access, which are configuration. They are harmless while empty and are removed in the CRM's Entity Manager.

## 6. The email template InfoRequestReply

**No script makes it.** Read: the Association has twelve templates and this is not one. `scripts/seed_event_templates.py` makes the eight event emails, and `scripts/rehearsal/apply_api_half.py` makes a new chapter's required templates, with an empty body; neither names it, and `scripts/preflight_crm.py` does not ask for it. The guides only say it must exist with that exact name.

**It is not a clean-night step.** The reset keeps email templates (`SANDBOX-RESET.md`), so one made on any day stays. Two ways: a person makes it on the application's email templates page, named exactly `InfoRequestReply`; or a small script in the pattern of `seed_event_templates.py`, which would serve every chapter. Its wording is Doug's either way. It belongs to topic 157 and is not built here.

## 7. What changes elsewhere

**Done on the branch 12-29-26**, for the trainer's guide (revision 0.9), `training/demo-records.md` (2.1) and the script list of `SANDBOX-RESET.md`. Left for the morning after: the capture's stamp, and the chapter's figures, which are read from the screen. The line numbers below are of 12-22-26.

To edit on the day of the new copy, not before. Line numbers are of 12-22-26.

**`training/association-training-guide.md`**

| Line | Now | Becomes |
|---|---|---|
| 88 | eight clients, `8 engagements` | ten, `10 engagements`; add `Carter's Coffee Cart` and `Lopez Landscaping` |
| 196 | `6 clients`, six rows; Client Management lists eight | `8 clients`, eight rows, `Lopez Landscaping` at Pending Acceptance; lists ten |
| 236 | 27 mentors and members | 33 |
| 285 | eight: five Active, one On-Hold, two Completed | ten: six Active, one Pending Acceptance, one On-Hold, two Completed |
| 367, 377 (5.2.9, 5.2.9a) | a Next session callout; twelve sessions, one Scheduled | no callout; eleven sessions, all Completed |
| 401 | ten mentors; "the five clients" | thirteen, with Tara Bell, Victor Lane and Wendy Cho; "the seven clients" (decision 1) |
| 453 | 19 Active of 27 | 22 Active of 33 |
| 477 | 27: 19 Active, 3 Approved, 1 Provisional, 2 Candidate, 1 Paused, 1 Inactive | 33: 22 Active, 3 Approved, 1 Provisional, 3 Candidate, 2 Paused, 1 Inactive, 1 Resigned |
| 509 | 27 profiles | 33 |
| 938 | ten mentors; "the five clients" | thirteen; "the seven clients" |
| 990 | nine clients; `Ember Lane Florists` at Pending Acceptance | eleven; two rows are at Pending Acceptance |
| 1064, 1074 (Stop 5) | a callout; twelve sessions | as 367 and 377 |
| 1162 | the chapter's figures | read again after the capture |
| 1174 | My Email shows one conversation | two |
| 1200 | eight, then nine | ten, then eleven |

Lines 410, 463 and 947 ("capacity 0", "Available reads 0") stay right with decision 1 (a). Line 463's order also holds: Tommy Tranell still has the oldest date.

**`training/demo-records.md`:** lines 59 and 75 (Joe Mentor's counts), 60 (profiles), 61 and 112 (who qualifies for Assign), 63 (*Hiring Your First Employee* is ahead again), 67 (48 companies and 83 contacts, from 35 and 64), 120 to 125 (eleven mentors hold clients; Joe Mentor and Tara Bell also read above 0 under Assigned (30d)), 145 and 152 (Nora Quinn, Yusuf Adams, Zoe Grant), and a new section for these records.

**`SANDBOX-RESET.md`:** the capture's stamp, and the new script in its list. **Courses in the repository:** none quotes a count that changes. **`training/training-guide.md`** describes crm-test, which this does not touch.

**The three drafts, for Doug or a course session:**

- **All of course 3** calls the clients by person. The home page lists them by business, and the client list shows `Lopez Landscaping — Mentoring` with the person under *Primary contact*.
- **Course 1, step 4.1** says a new applicant lacks the ethics agreement and training. The volunteer form ticks the ethics agreement itself (`forms/volunteer/orchestrator.py`), so the trainee's own applicant should lack training only (read in the code, not seen on screen). Nora Quinn, seeded, lacks both as asked.
- **Course 2, steps 1.4 and 3.1:** decision 3. **Steps 5.1 and 6.1:** "about a month ago".
- **Course 3, step 3.4:** Steelyard Workforce Partners, in both places.
- **Course 3, step 4.2:** the session type is *Client Session* and the meeting type *Virtual Video*. **Step 4.3:** *Topics covered* has no choices on this CRM, so "tick Pricing" cannot be done.
- **Course 2** says the training system is restored on demand. It has been restored every night since 12-19-26.

## 8. Not verified

- No apply has run anywhere. The records are proven against a test CRM that behaves as the seeders' tests do.
- Whether the CRM stores each field as sent. The dry run after the apply is the check: it must read `0 change(s).`
- Nothing was looked at on screen.

## 9. Course 2, the two reworded steps (decision 3)

The draft is Doug's Claude doc, *Mentor Administration — looking after active mentors* (https://claude.ai/artifact/Ku7KUMtzxBHn3XgscKyvX6, read 12-29-26 at its revision 0.1). It was not changed; this is the text to put in it. The tab's and the table's names are read from the code (`mentoradmin/frontend/app.js`, `analytics/records.py`), not seen on screen as Mentor Admin. The proof of the clean night looks.

**1.4 Read the client preferences and the last contact**

- **Where:** Tara Bell's record.
- **Action:** find the **Client preferences** text under **Mentoring now** on the summary card. Then click the **Analytics** tab and find the **Clients** table.
- **You should see:** a short note of the clients she prefers. In the table, six clients; the first is *Cobblestone Cookies — Mentoring*, with a **Last contact** date within the last two weeks.
- **If not:** tell the trainer what the card or the tab shows and carry on.
- **What it does:** shows the two things that tell you a mentor is active and engaged. The table lists the client contacted most recently first, so its first date is what you check when you suspect a mentor has gone quiet (section 3). Client preferences are written by the mentor in My Profile and cannot be changed here.

**3.1 Recognise it on Victor Lane's record**

- **Where:** the private window, Mentor Administration, the roster.
- **Action:** press **Filter**, then **Clear**, and clear the search box. Paste the name below into the search box, then click **Victor Lane**. Read the summary card. Then click the **Analytics** tab and read the **Clients** table.

```
Victor Lane
```

- **You should see:** Status **Active** and Active clients **2**. In the table, two clients, the most recent **Last contact** about five months ago.
- **If not:** tell the trainer what the card or the tab shows.
- **What it does:** shows the pattern to look for: clients assigned, but no contact for months.

**Three other lines of the draft say the same and change with them.** The process of section 1: "The summary card at the top of the mentor's record, and the Analytics tab, show how that is going". *What you will learn* in section 1: "the five client counts, the client preferences, and the last contact with each client". The open question "Where the summary card shows the last session date" is answered: it does not.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-29-26 15:22 | Claude (Claude Code, helper 152-clean-night) | The answers 152.2 and 153.1; section 5 replaced by the run sheet; section 7 done on the branch; new section 9, the two reworded steps of course 2. |
| 0.1 | 12-22-26 13:26 | Claude (Claude Code, helper 152-training-records) | First version: decisions, records, dates, the night's order, what changes elsewhere; the event date and the InfoRequestReply template added at the coordinator's word the same day. |
