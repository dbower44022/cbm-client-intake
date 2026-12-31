# Stage 17 — Check everything works before going live

**Version:** 0.8  
**Last Updated:** 12-22-26 10:00  
**Generated from** `steps/stage-17.yaml` — do not edit this page; edit the YAML and re-render.

---

## Why this stage

This stage proves the chapter's system works end to end before any real client uses it: each team reaches its own pages and nobody else's, and a public application travels from the website through assignment to a mentor. Every check is done as an ordinary user. An administrator skips every permission check, so a check done as an administrator proves nothing, and several of Cleveland's permission faults stayed hidden for weeks for exactly that reason.

**Who:** The Association, signed in as test users; the chapter for the website check.  
**Time:** About two hours. Most of the checks can be run by a script.  
**When this stage is done:** The handover to normal support (stage 18). The chapter can take real clients.

**Before you start:**

- The staff accounts exist (stage 14)
- The mentor accounts exist (steps 15.8 to 15.10)
- The chapter's pages are on its website (stage 13). Only step 17.8 and the website half of step 17.3 need it; everything else can run without it

**Steps in this stage:**

- 17.1 Create one ordinary test user per team
- 17.2 Confirm each test user sees only what their team allows
- 17.3 Submit the public application form
- 17.4 Assign the submission
- 17.5 Confirm the mentor sees it
- 17.6 Confirm the submission closes
- 17.7 Confirm the CRM's own screen works for an ordinary user
- 17.8 Confirm the website pages work for a member of the public
- 17.9 Remove the test records

---

## 17.1 Create one ordinary test user per team

**Why:** Each team's permissions can only be proven by someone who holds that team and nothing else.

**Who:** The Association

**Finish first:**

- step 9.7 Apply the standard with one script
- step 14.2 Each member of staff registers, and the Association approves them

> This step has not yet been done on a real chapter. Follow it, and tell the Association anything that differs.

**Do this:**

1. In these steps, CRM-ADDRESS is the chapter's CRM address, APP-ADDRESS is the chapter's application address, and SHORT-LABEL is the chapter's short label, all from the chapter information form.
2. At the build computer, go to the client intake software's folder. Type the line below and press Enter:
   - cd ~/Dropbox/Projects/cbm-client-intake
3. See which accounts the script would make, without changing anything. Never make a test user in the CRM or in the applications. Type the line below and press Enter:
   - uv run python scripts/accounts/make_test_users.py --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml

   *You should see:*

   - SHORT-LABEL.test.clientadmin, on the Client Administration Team
   - SHORT-LABEL.test.mentoradmin, on the Mentor Administration Team
   - SHORT-LABEL.test.partner, on the Partner Management Team
   - SHORT-LABEL.test.funder, on the Sponsor Management Team
   - SHORT-LABEL.test.marketing, on the Marketing Admin Team
   - SHORT-LABEL.test.analytics, on the Analytics Admin Team
   - SHORT-LABEL.test.mentor, on the Mentor Team, with a contact and the mentor record Test Mentor SHORT-LABEL
4. Make them. Type the line below and press Enter:
   - uv run python scripts/accounts/make_test_users.py --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml --apply

   *You should see:* A last line beginning Done, with 0 failed. The mentor record is Active and accepting new clients, which step 17.4 needs. It has no chapter email address, so no Google mailbox is made and no licence is taken.
5. Copy the seven passwords from CHAPTER-ENV-FILE into the chapter's Operations vault, each under its user name. The script writes them to that file and never shows them. Their names in the file are:
   - TEST_CLIENTADMIN_PASS
   - TEST_MENTORADMIN_PASS
   - TEST_PARTNER_PASS
   - TEST_FUNDER_PASS
   - TEST_MARKETING_PASS
   - TEST_ANALYTICS_PASS
   - TEST_MENTOR_PASS

**Done when:** There is one non-administrator test account for each team.

**How to check:** Each test user signs in at APP-ADDRESS/, and the portal shows tiles for exactly one team.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** Giving test users a second team "to make testing easier". The check then proves nothing about the single-team case real staff are in.

---

## 17.2 Confirm each test user sees only what their team allows

**Why:** A permission gap either locks staff out of their work or shows them records they must not see, and only a per-team test finds it.

**Who:** The Association

**Finish first:**

- step 17.1 Create one ordinary test user per team

**Do this:**

1. The test uses twelve addresses. Each returns the page's own session check: an allowed user gets an answer, a refused user gets a refusal naming the team needed. They are:
   - APP-ADDRESS/assignments/api/session
   - APP-ADDRESS/mentoradmin/api/session
   - APP-ADDRESS/mentorprofile/api/session
   - APP-ADDRESS/mentorsessions/api/session
   - APP-ADDRESS/partnersessions/api/session
   - APP-ADDRESS/sponsorsessions/api/session
   - APP-ADDRESS/ops/api/session
   - APP-ADDRESS/directory/mentors/api/session
   - APP-ADDRESS/myemail/api/session
   - APP-ADDRESS/analytics/api/session
   - APP-ADDRESS/events/api/session
   - APP-ADDRESS/setup/api/settings
2. For the first test user, open a private browser window, sign in at APP-ADDRESS/, then open each of the twelve addresses in the same window. Write down for each whether it answered with information or refused. Close the window, and repeat for each of the other six test users.
3. Compare what you wrote with what each test user must be allowed. Every address not listed must be refused:
   - All seven: mentorprofile. My Profile opens for everyone who can sign in
   - SHORT-LABEL.test.clientadmin: also assignments
   - SHORT-LABEL.test.mentoradmin: also mentoradmin
   - SHORT-LABEL.test.mentor: also mentorsessions, directory and myemail
   - SHORT-LABEL.test.partner: also partnersessions and myemail
   - SHORT-LABEL.test.funder: also sponsorsessions and myemail
   - SHORT-LABEL.test.marketing: also ops and events
   - SHORT-LABEL.test.analytics: also analytics
   - setup: refused for all seven

   *You should see:* The same pattern as the trial chapter's record, prds/chapter-network/rehearsal-2026-08-31/nonadmin-gate-matrix.json, for the first eleven addresses but one: that record is older, and shows mentorprofile refused for everyone except the mentor. It also shows Not Found for the setup address, which is not the right answer; the next action says what is.
4. For the setup address, read the refusal. The right answer, when the settings page is switched on, is a refusal saying System Settings is restricted to administrators.
   *You should see:* That refusal, not "Not Found".

**Done when:** Every test user can open My Profile and their own team's pages, and is refused on every other team's pages. Administrator accounts skip all permission checks, so this must be done as ordinary users.

**How to check:** The pattern written down matches the list above for every test user.

**If it didn't work:** A "Not Found" answer is not a refusal. It means the page is switched off or the address is wrong. Find out which before calling it a pass. Any other difference from the table: stop, and ask the Association.

**What usually goes wrong:** Reading "not found" as "refused". In August the settings page answered "not found" to every test user, and the record cannot say why.

---

## 17.3 Submit the public application form

**Why:** The public form is how clients arrive, so it is tested from the chapter's own website the way a client would use it.

**Who:** The chapter and the Association — the Association, or anyone at the chapter

**Finish first:**

- step 17.2 Confirm each test user sees only what their team allows

**Do this:**

1. Open the chapter's website address in a private browser window and follow its link to the client application form. If stage 13 has not put the link on the website yet, open APP-ADDRESS/client-intake/ directly, carry on, and follow the website's link once stage 13 is done.
   *You should see:* The form at APP-ADDRESS/client-intake/.
2. Open each of the four policy links beside the consent box.
   *You should see:* Each of the chapter's own four policy documents, not Cleveland's.
3. Fill in the form with these made-up values, and write them down; step 17.9 removes them:
   - Business name: Test Bakery DELETE-ME
   - First name: Test
   - Last name: Applicant DELETE-ME
   - Email: an address on a mailbox the chapter controls
   - Every other required field: any plausible made-up value
4. Tick the consent box and submit.
   *You should see:* A thank-you message with a reference number. Write the reference number down.

**Done when:** A submission made from the public website arrives in the system.

**How to check:** The submission appears in Submission Admin at APP-ADDRESS/ops/, under its reference number.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** A broken policy link on the consent box.

---

## 17.4 Assign the submission

**Why:** Assigning a new client to a mentor is the client administrator's main task, and it depends on several permissions at once.

**Who:** The Association signed in as the Client Administration Team test user

**Finish first:**

- step 17.3 Submit the public application form

**Do this:**

1. Sign in at APP-ADDRESS/ as SHORT-LABEL.test.clientadmin and open Client Administration at APP-ADDRESS/assignments/.
2. Find the row for Test Bakery DELETE-ME. Its status is Submitted.
3. Use the row's Assign action and choose Test Mentor SHORT-LABEL.
   *You should see:*

   - The row showing Test Mentor SHORT-LABEL
   - The status Pending Acceptance
   - The email to the mentor opening, ready to send
4. Close the email without sending it.

**Done when:** A client administrator test user assigns it to a mentor.

**How to check:** The engagement shows Test Mentor SHORT-LABEL and the status Pending Acceptance.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** Two known failures. An empty mentor list: a mentor appears only when Active, accepting new clients and linked to an account. And a refusal about users: the client administration role needs permission to read users; Cleveland's role lacked it, and production still needs the fix.

---

## 17.5 Confirm the mentor sees it

**Why:** The assignment only matters if the mentor can find the client and work with them.

**Who:** The Association signed in as the Mentor Team test user

**Finish first:**

- step 17.4 Assign the submission

**Do this:**

1. In a new private browser window, sign in at APP-ADDRESS/ as SHORT-LABEL.test.mentor and open Client Management at APP-ADDRESS/mentorsessions/.
   *You should see:* Test Bakery DELETE-ME in the list, and it opens.
2. Open My Profile at APP-ADDRESS/mentorprofile/.
   *You should see:* Test Mentor SHORT-LABEL's own details.

**Done when:** The mentor test user finds the assignment and can open their own profile.

**How to check:** The engagement opens, and the profile page shows the mentor's own details.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** Client Management is empty. Nearly always the mentor record is not linked to the account, or the engagement was assigned to a duplicate mentor record with the same name. Check the link first.

---

## 17.6 Confirm the submission closes

**Why:** A submission that never reaches Completed means the background worker is not delivering to the CRM.

**Who:** The Association signed in as the Marketing Admin Team test user

**Finish first:**

- step 17.3 Submit the public application form

**Do this:**

1. In a new private browser window, sign in at APP-ADDRESS/ as SHORT-LABEL.test.marketing and open Submission Admin at APP-ADDRESS/ops/.
2. Find the submission by the reference number from step 17.3.
   *You should see:*

   - Intake status: Completed
   - Response status: Closed
   - Close reason: Process completed

**Done when:** The submission shows as completed and closed to the user who handles submissions.

**How to check:** The submission reads Completed and Closed.

**If it didn't work:** A submission stuck at Received means the background worker is not running or cannot reach the CRM. Open APP-ADDRESS/healthz and read the worker section: a heartbeat older than 180 seconds means the worker is not running.

---

## 17.7 Confirm the CRM's own screen works for an ordinary user

**Why:** Staff also use the CRM directly, and a missing screen file shows an ordinary user a blank page.

**Who:** The Association

**Finish first:**

- step 17.1 Create one ordinary test user per team

**Do this:**

1. In a new private browser window, open CRM-ADDRESS and sign in as SHORT-LABEL.test.clientadmin.
   *You should see:* The CRM's home screen, with the navigation bar across the top.

**Done when:** A non-administrator signs in to the CRM itself and sees a working screen.

**How to check:** The home screen and navigation bar appear.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** A blank page. The CRM's screen code folder was not copied (step 9.6). The trial chapter hit exactly this.

---

## 17.8 Confirm the website pages work for a member of the public

**Why:** The public pages are what clients and volunteers see first, on computers and on phones.

**Who:** The chapter

**Finish first:**

- step 13.2 Send the events address to the events programme page

> This step has not yet been done on a real chapter. Follow it, and tell the Association anything that differs.

**Do this:**

1. On a computer, open a private browser window, go to the chapter's website address, and follow its link to the events programme.
   *You should see:* The page at APP-ADDRESS/webinars/, with the chapter's name, menu and events.
2. Open one event from the calendar.
   *You should see:* The event's own page, with its title, date and a sign-up form.
3. The mentor directory: skip it. The public mentor directory page is not built yet (step 13.1). Write "not built" beside it.
4. Repeat the two events checks on a phone.
   *You should see:* One column, no sideways scrolling, no text cut off.

**Done when:** Someone not signed in to anything opens the mentor directory and events pages on the chapter's website and they work.

**How to check:** Each page shows the chapter's own content and name, on a computer and a phone.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** A page with no styling at all, when the page and its stylesheet disagree. Cleveland shipped exactly this for an hour. Also, the public mentor directory page is not built yet (step 13.1).

---

## 17.9 Remove the test records

**Why:** Test records left behind turn up in the chapter's reports and lists.

**Who:** The Association

**Finish first:**

- step 17.2 Confirm each test user sees only what their team allows
- step 17.3 Submit the public application form
- step 17.4 Assign the submission
- step 17.5 Confirm the mentor sees it
- step 17.6 Confirm the submission closes
- step 17.7 Confirm the CRM's own screen works for an ordinary user
- step 17.8 Confirm the website pages work for a member of the public

> This step has not yet been done on a real chapter. Follow it, and tell the Association anything that differs.

**Do this:**

1. Sign in to CRM-ADDRESS as the Association's administrator and delete these records, in this order:
   - The engagement for Test Bakery DELETE-ME
   - The client profile for Test Bakery DELETE-ME
   - The contact Test Applicant DELETE-ME
   - The company Test Bakery DELETE-ME
2. Leave the submission in Submission Admin, closed. It is the record that the path worked.
3. At the build computer, go to the client intake software's folder. Type the line below and press Enter:
   - cd ~/Dropbox/Projects/cbm-client-intake
4. See what switching off the seven test users would change. They are switched off, not deleted, so the check can be repeated after a later release. Type the line below and press Enter:
   - uv run python scripts/accounts/make_test_users.py --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml --deactivate

   *You should see:* A line for each of the seven users, to be set inactive, and one for the mentor record Test Mentor SHORT-LABEL, to be set to Inactive.
5. Switch them off. Type the line below and press Enter:
   - uv run python scripts/accounts/make_test_users.py --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml --deactivate --apply

   *You should see:* A last line reading Done: 8 change(s), 0 differing, 0 failed. To use them again after a later release, run the same line with --reactivate in place of --deactivate.
6. Write in the chapter's handover notes: the date, the four records deleted, and the seven users set inactive.

**Done when all of these are true:**

- The test submissions created for this stage are gone or disabled.
- The test assignments created for this stage are gone or disabled.
- The test users created for this stage are gone or disabled.
- It is written down what was removed.

**How to check:** A CRM search for DELETE-ME finds nothing, and each of the seven test users is refused at sign-in.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** A test record left behind turns up in the chapter's reports. The analytics pages count every engagement.

---

## Change log

| Version | Date | Change |
|---|---|---|
| 0.8 | 12-22-26 10:00 | Step 17.2's list corrected: My Profile has no team requirement, so it opens for all seven test users. The other eleven addresses were checked against the applications' present team requirements and stand. |
| 0.7 | 12-22-26 09:57 | No test user is made by hand (topic 130). Step 17.1 makes the seven with scripts/accounts/make_test_users.py, dry run first, and the test mentor takes no Google mailbox. Step 17.9 switches them off with the same script, and its action that deleted a mailbox is gone. The Mentor Team test user is now named SHORT-LABEL.test.mentor throughout. |
| 0.6 | 11-07-26 15:21 | Corrected while the Business Mentors Association is set up as a chapter (plan association-setup-plan.md, approved by Doug 11-07-26): "the central support organization" is now "the Association", and "the central committee" is "the central technical committee". |
| 0.5 | 09-23-26 20:40 | References to stage 9 follow its renumbering from twenty steps to nine (stage 9 version 0.11). |
| 0.4 | 09-23-26 14:27 | The placeholder CHAPTER-SLUG (and SLUG) is now SHORT-LABEL, the form's own name for it (Doug, 09-23-26: slug is a terrible name for a user). The guide's index lists every shared placeholder. |
| 0.3 | 09-23-26 00:55 | Three corrections from the review before the first real chapter. Step 17.1 sets the test mentor to accepting new clients, without which the Assign list in step 17.4 is empty, and step 17.9 deletes any Google mailbox that created. Step 17.2 no longer points at a record whose settings-page answer the next action calls wrong. Step 17.3 no longer waits on stage 13: the website link is checked once it exists, and the rest of the form check runs without it. |
| 0.2 | 09-19-26 00:04 | Actions made precise (Doug, 09-19-26): exact test user names and teams, the twelve session-check addresses and the expected result per test user from the August table, exact made-up values for the test application, the pages and statuses to look for at each step, and the records and users to remove. The exact labels of the CRM's user screens are not verified, and the steps say so. |
| 0.1 | 09-18-26 17:20 | First version as data, converted from the methods for checking everything works before going live (5-Methods-Form-Accounts-Checks.md, version 0.4) with the step list's finishing tests. |
