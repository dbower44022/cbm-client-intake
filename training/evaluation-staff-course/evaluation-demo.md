# Business Evaluation — the training demo

Last Updated: 12-22-26 12:33 · Revision 0.12 — see change log at the end.

A step-by-step demo for training new staff on the evaluation journey. The trainee plays every part in turn: the client, the Client Administration staff member who assigns a mentor, the mentor, and the Mentor Administration staff member who closes a follow-up. It runs on the Business Mentors Association's training system and takes about 90 minutes. The background is in `business-evaluation-guide.md` at the repository root.

**Status.** Draft for Doug's review, not yet run end to end. Trainees take it in the application, at `/courses/evaluation-demo` on the training system, where their ticks and answers are saved and their completion recorded. The step-by-step Claude page once made from this file is retired (Doug, 12-02-26).

Every value to type is in its own box with a copy button: copy it and paste it rather than typing.

## For the trainer

**Once, by an administrator** (in **System Settings** on the training system, the Settings tab), check that these read On or a number above 0: Business Evaluation, Intake survey, Evaluation analysis interval, Mentor match, Feedback surveys, Figures in team applications. Check also that **Analyze evaluations before a mentor is assigned** reads Off, so the trainee sees the draft written after Assign. Step 8.3 and the section 8 checkpoint need **Figures in team applications**: while it reads Off, Mentor Administration has no **Feedback figures** button.

## Before you start

**Each trainee needs:**

- Chrome, with private windows allowed.
- **Keep this course page in a normal window, and do every exercise in a private window.** A browser holds one sign-in per site in its normal windows and another in its private windows. Where the training system is the same site as this course, signing in to an exercise in the window that holds the course would sign the course out of your name.
- **Their own real email address.** The client's emails go there, because the training system's own addresses cannot receive mail. **Taking the course again within a day, or with an address used on the training system before?** Add `+demo` before the `@` (for example `name+demo@example.com`); most mail services, Gmail and Google Workspace included, deliver it to the same inbox. A second request from the same address within a day is held for staff review and never arrives.
- Three training sign-ins. The course page in the application fills them in below; a page made from this file names them only, because it is public, so ask the trainer.
  - **Client Administration** login (Kitty Cat): {{signin:Client Administration}}
  - **Mentor** login (Joe Mentor): {{signin:Mentor}}
  - **Mentor Administration** login (Mentor Admin): {{signin:Mentor Administration}}
- About 90 minutes. Each run costs about $0.30 in AI analysis, and leaves a made-up client on the training system until it is next restored.

**The business everyone uses** is *Riverside Candle Co.*, a one-person candle maker. Add your initials to its name, so that two trainees' clients never mix.

## 1. The client asks for a mentor

### 1.1 Open the request form

- **Where:** Chrome, a new private window (not signed in to anything).
- **Action:** paste the address below into the address bar and press Enter.

```
{{training_url}}/client-intake/
```

- **You should see:** the page *Request a Mentor*, on its first step, *About You*.
- **If not:** stop and tell the trainer what the page shows.
- **What it does:** this is the public form a new client fills in.

### 1.2 About You

- **Where:** the *Request a Mentor* form, step *About You*.
- **Action:** fill in each field with the value below. For *How did you hear about* the organization, choose **Online Search**. Then press **Next**.

First Name:

```
Morgan
```

Last Name:

```
Reyes
```

Email Address, and again in Confirm Email: **your own real email address**.

Phone Number:

```
(216) 555-0143
```

Zip Code:

```
44113
```

- **You should see:** the step *Your Mentoring Request*.
- **If not:** a red message names the field to fix. Fix it and press Next.
- **What it does:** creates the client's contact details.

### 1.3 Your Mentoring Request

- **Where:** the *Request a Mentor* form, step *Your Mentoring Request*.
- **Action:** under *Area(s) of Mentoring*, tick **Finance & Cash Flow Management** and **Marketing & Branding**. Paste the text below into *Describe Your Mentoring Needs*. Leave the mentor as **No preference**. Meeting Preference: **Video**. Notification Preference: **Email**. Press **Next**.

Describe Your Mentoring Needs:

```
I make hand-poured soy candles and sell them online, at weekend markets and through three local gift shops. Sales grew last year but I never seem to have cash when the wax order is due. I want help understanding my numbers and pricing, and getting more wholesale customers.
```

- **You should see:** the step *Your Business*.
- **If not:** a red message names the field to fix.
- **What it does:** tells the organization what help the client wants.

### 1.4 Your Business

- **Where:** the *Request a Mentor* form, step *Your Business*.
- **Action:** Business Stage: **Early Stage**. Paste each value below into its field, adding your initials at the end of the business name. Industry Sector: **Manufacturing**. Industry Subsector: **Other**. Press **Next**.

Business Name: paste the text below, then **replace XX with your initials**, for example *Riverside Candle Co. DB*. Without your initials the form reuses a business an earlier trainee made, and section 2's email never comes:

```
Riverside Candle Co. XX
```

Business Website:

```
riversidecandle.example
```

Year Formed:

```
2023
```

Number of Employees:

```
1
```

- **You should see:** the step *Review & Submit*, listing everything entered.
- **If not:** a red message names the field to fix.
- **What it does:** describes the business.

### 1.5 Submit

- **Where:** the *Request a Mentor* form, step *Review & Submit*.
- **Action:** tick **I have read and agree to the Client Code of Conduct, Terms of Use, and Privacy Policy.** Leave the other two boxes unticked. Press **Submit Request**.
- **You should see:** *Thank you!* and a reference number.
- **If not:** stop and tell the trainer the message shown.
- **What it does:** creates the client, the business and an engagement waiting for a mentor.

**Checkpoint:** type the reference number shown on the *Thank you!* page.

## 2. The client answers the intake survey

### 2.1 Open the intake survey email

- **Where:** your own email inbox.
- **Action:** wait up to five minutes, then open the email *While you wait: tell us about your business*. Click **Tell us about your business**.
- **You should see:** in a new tab, the page *Tell us about your business*, on *Before you start*.
- **If not:** check the spam folder. If it is not there after ten minutes, tell the trainer. The usual cause is a business name without your initials in step 1.4, or an email address used on the training system before: the form then reuses an earlier client whose business profile is already answered, and no survey is sent.
- **What it does:** this email goes automatically to every new client.

### 2.2 Give consent

- **Where:** the survey page, *Before you start*.
- **Action:** tick the consent box and press **Continue**. On *Your surveys*, press **Start** beside *About your business*.
- **You should see:** the first section, *What you do*.
- **If not:** if *Please tick the box to give your consent before you start.* shows, tick the consent box and press **Continue** again. For anything else, stop and tell the trainer what the page shows.
- **What it does:** nothing is saved before the client agrees that an AI service may process their answers.

### 2.3 What you do

- **Where:** the survey *About your business*, section *What you do*.
- **Action:** paste the text below into the first question. Then choose: **Manufacturing or making products**; **A mix of these**; tick **Online**, **At markets, events or pop-ups** and **Through other stores or distributors**. Press **Next**.

In a sentence or two, what does your business sell, and to whom?

```
Hand-poured soy candles and wax melts, sold to shoppers online and at markets, and wholesale to local gift shops.
```

- **You should see:** the next section, *Where the business is today*. The line under the buttons reads *Saved.*
- **If not:** if a line under the buttons says *Not saved yet: no connection. We will try again.*, check your internet connection: the page saves again by itself. For anything else, stop and tell the trainer what the page shows.
- **What it does:** the plain-language picture every report starts from.

### 2.4 Where the business is today

- **Where:** the same survey, section *Where the business is today*.
- **Action:** for the stage, choose **Open 1 to 3 years**. Paste the number below into *How many people work in the business*. Then choose **Yes, full time**; **$25,000 to $100,000**; **About even**. Press **Next**.

How many people work in the business, including you?

```
1
```

- **You should see:** the next section, *Where you want to go*. The line under the buttons reads *Saved.*
- **If not:** if a line under the buttons says *Not saved yet: no connection. We will try again.*, check your internet connection: the page saves again by itself. For anything else, stop and tell the trainer what the page shows.
- **What it does:** gives the report the stage, size and income of the business. An owner still starting out is judged differently from one ten years in.

### 2.5 Where you want to go

- **Where:** the same survey, section *Where you want to go*.
- **Action:** tick **Get more customers**, **Raise my prices or improve my margins** and **Get my finances organized**. Paste the three texts below into their questions. Choose **3 to 6 hours** for the weekly time. Press **Submit survey**.

What is the biggest challenge in your business right now?

```
Cash. I buy wax and fragrance in bulk twice a year and it empties the account, then the shops pay me 30 to 60 days later.
```

Is there anything you have already tried to fix that challenge?

```
I asked the shops to pay faster and started a small savings pot, but I still run short in the spring.
```

Is there anything else you would like your mentor to know about your business?

```
The holiday season is about half of my yearly sales.
```

- **You should see:** *Thank you*, and under it *Your answers to “About your business” have been submitted. Thank you.*
- **If not:** a message names the questions still needing an answer.
- **What it does:** the business profile is written to the client's record.

### 2.6 Choose an area

- **Where:** the survey page, *Thank you*.
- **Action:** press **Back to your surveys**. Under the question *Thank you. Do you have time to provide more details?*, press **Yes, choose areas**. Tick **Finance** only. Press **Continue**. Then press **Start** beside *Finance*.
- **You should see:** the Finance survey, section *Keeping track*.
- **If not:** if *Tick at least one area, or choose No, that's all for now.* shows, tick **Finance** and press **Continue** again. For anything else, stop and tell the trainer what the page shows.
- **What it does:** each area picked becomes a Business Evaluation record.

### 2.7 Finance: Keeping track

- **Where:** the survey *Finance*, section *Keeping track*.
- **Action:** choose **A spreadsheet**; **Yes**; **Every few months**; **Yes, only for taxes**; **2** on the confidence scale. Press **Next**.
- **You should see:** the next section, *Money coming in*. The line under the buttons reads *Saved.*
- **If not:** if a line under the buttons says *Not saved yet: no connection. We will try again.*, check your internet connection: the page saves again by itself. For anything else, stop and tell the trainer what the page shows.
- **What it does:** shows how the owner keeps records, and how sure they are of the numbers.

### 2.8 Finance: Money coming in

- **Where:** the survey *Finance*, section *Money coming in*.
- **Action:** choose **A tenth to a quarter**; **Yes, a lot**; **It varies a lot**; **I matched what competitors charge**; **Never**. Press **Next**.
- **You should see:** the last section, *Money going out and cash on hand*, with the button **Submit survey**.
- **If not:** if a line under the buttons says *Not saved yet: no connection. We will try again.*, check your internet connection: the page saves again by itself. For anything else, stop and tell the trainer what the page shows.
- **What it does:** shows how much rests on one customer, how fast sales turn into cash, and whether prices were set with costs in mind.

### 2.9 Finance: Money going out and cash on hand

- **Where:** the survey *Finance*, section *Money going out and cash on hand*.
- **Action:** tick **Materials, stock or ingredients** and **Marketing and advertising**. Then choose **1 to 3 months**; **Once or twice**; tick **A credit card balance carried month to month**; **Yes, when there is money left over**; **Only in my head**. Paste the text below into the last question. Press **Submit survey**.

What worries you most about the money side of your business?

```
I do not know which candles actually make money once the wholesale discount and the market fees come off.
```

- **You should see:** *Your Finance answers have been submitted. Thank you.*
- **If not:** if a red message says questions *still need an answer*, answer each marked question and press **Submit survey** again. If the page says *Your answers are submitted and safe with us*, carry on: the record is written within a few minutes. For anything else, stop and tell the trainer what the page shows.
- **What it does:** the Finance record waits, Submitted, for a mentor. Close this tab.

**Checkpoint:** type the names of the two surveys you submitted.

## 3. Client Administration chooses the mentor

### 3.1 Open the engagement

- **Where:** Chrome, a new private window, signed in to the training system with the **Client Administration** login. Open **Client Administration** from the home page.
- **Action:** type the text below into the box *Search every column*, above the list. Click the engagement's name in the *Engagement* column.

```
Riverside Candle
```

- **You should see:** the engagement's window, on its *Details* tab, with the tabs *Business profile* and *Mentor match*.
- **If not:** if no row appears, tell the trainer.
- **What it does:** finds the new client's engagement, which is waiting for a mentor. Its window holds what staff read before they choose one.

### 3.2 Read the business profile

- **Where:** the engagement's window, the **Business profile** tab.
- **Action:** read it.
- **You should see:** each question as a small grey label with the answer in a box, and *Finance* listed as an area picked. No report is shown here, ever.
- **If not:** if the tab says *The client has not answered the business profile yet.*, or *The client has not picked any areas.*, close the window, wait five minutes and open the engagement again. If the tab still says it, stop and tell the trainer.
- **What it does:** helps choose the right mentor.

### 3.3 Run the mentor match

- **Where:** the engagement's window, the **Mentor match** tab.
- **Action:** press **Run AI analysis** and wait about half a minute.
- **You should see:** *What this client needs*, *The kind of mentor who would suit* and *Suggested mentors*, each mentor with a reason, their room ("N of M clients, K available") and when they last got a new client.
- **If not:** if a message says the analysis failed, press **Run again** once, then tell the trainer.
- **What it does:** advice only. You still choose.

### 3.4 Assign Joe Mentor

- **Where:** Client Administration, the engagement's row in the grid (close the window first).
- **Action:** in the row's dropdown *Select a mentor…*, choose **Joe Mentor**. Press **Assign**. In the box *Assign "…" to Joe Mentor?*, press **Assign**. When the email composer opens, press **Cancel**, and if asked, **Discard draft** (training mentors' mailboxes cannot receive).
- **You should see:** a green line starting *Assigned "…" to Joe Mentor — status now Pending Acceptance*.
- **If not:** if *Select a mentor for “…” from its dropdown before clicking Assign.* shows, choose **Joe Mentor** in this row's dropdown and press **Assign** again. If no email composer opens, carry on. If **Joe Mentor** is not in the dropdown, or the line above the grid is red, stop and tell the trainer what it says.
- **What it does:** the engagement and its records move to Joe Mentor, and the Finance analysis can now start.

**Checkpoint:** type the names of the mentors the match suggested, separated by commas.

## 4. The mentor reviews the draft report

### 4.1 Open the engagement as the mentor

- **Where:** Chrome, a new private window, signed in with the **mentor** login (Joe Mentor). Open **Client Management** from the home page.
- **Action:** find *Riverside Candle Co.* in the list (type its name in the search box above the list) and open it. Click the **Evaluations** tab.
- **You should see:** the Evaluations table with one row: Round 1, Finance. Its Status reads **Draft Ready**.
- **If not:** if it reads Submitted, the draft is still being written. Wait five minutes and click the Evaluations tab again. After 15 minutes, tell the trainer.
- **What it does:** shows where each evaluation stands, one row for each area. *Draft Ready* means the AI service has written the draft and it waits for the mentor.

### 4.2 Read and correct the draft

- **Where:** Client Management, *Riverside Candle Co.*, the Evaluations tab, the Finance row.
- **Action:** click the row. On the review screen, read the side tabs **Draft report**, **Finance answers** and **Business profile**. In the **Reviewed report** on the left, add the sentence below at the end of the summary. Press **Save report**.

```
We agreed in our first session to start with a simple monthly cash plan before looking at prices.
```

- **You should see:** *Report saved.*
- **If not:** if *Nothing has changed since the report was last saved.* shows, the sentence is not in the **Reviewed report** yet: paste it there and press **Save report** again. For any other message, stop and tell the trainer what it says.
- **What it does:** the mentor's corrections go into the reviewed report. The draft stays as the AI wrote it.

### 4.3 Approve

- **Where:** the review screen.
- **Action:** press **Approve**. Then press **Close**.
- **You should see:** *Approved. When every report in round 1 is approved, schedule the review session from the round's line on the Evaluations tab.*
- **If not:** if *Save your changes first: Approve approves the report as it was last saved.* shows, press **Save report**, then **Approve** again. If the message says only the engagement's mentor can approve a report, this window is not signed in as Joe Mentor: stop and tell the trainer.
- **What it does:** only the engagement's mentor can approve.

**Checkpoint:** type the Status the Finance row shows on the Evaluations tab after you approved it.

## 5. The review session

### 5.1 Schedule it

- **Where:** Client Management, *Riverside Candle Co.*, the Evaluations tab, the line *Round 1 · link: …*.
- **Action:** press **Schedule review session**, then **Schedule a new session**. In the session editor set Status to **Completed**, the Start date to **today** and the time to the last half hour, and Duration to **1 hour**. Leave the title as it is. Press **Save session**.
- **You should see:** the session saved, and on the Evaluations tab the round's line ends *review session: … Business Evaluation review*.
- **If not:** if a message says *Approve every report in this round before scheduling its review session*, the Finance report is not approved yet: open its row, press **Approve** and **Close**, then press **Schedule review session** again. If the message after saving says the session *could not be linked*, stop and tell the trainer.
- **What it does:** the session where the mentor goes through the results with the client. For the demo, we record it as held.

**Checkpoint:** type the review session's title, as the round's line shows it.

## 6. Release the client's copy

### 6.1 Choose the action items

- **Where:** the Evaluations tab, the Finance row, the review screen.
- **Action:** press **Release to client**. In *Release Finance to the client*, tick the first two action items. For each, choose **Morgan Reyes** in *Who…* and leave the due date. Press **Release**.
- **You should see:** the client's copy filed, and the email composer opening with the PDF attached.
- **If not:** if a message names something missing, fix it and press Release again.
- **What it does:** saves the agreed action items, files the client's copy as a PDF without the reviewers-only sections, and makes the report final.

### 6.2 Do not send the email

- **Where:** the email composer.
- **Action:** read the email, then press **Cancel**, and if asked, **Discard draft**. (In real use the mentor presses Send.)
- **You should see:** the email composer closes. Above the evaluations, a green line begins *Finance was released: the client's copy is on the Documents tab*.
- **If not:** if a box asks *Discard this draft?*, press **Discard draft**. For anything else, stop and tell the trainer what the page shows.
- **What it does:** keeps the demo from emailing.

### 6.3 See the results

- **Where:** Client Management, *Riverside Candle Co.*
- **Action:** open the **Documents** tab, then the **Evaluations** tab.
- **You should see:** on Documents, an *Evaluation report* PDF. On Evaluations, the Finance row reads **Reviewed with Client**, and under *Action items* the two items, each with its owner and due date. Change one item's Status to **Done**.
- **If not:** if the Finance row still reads **Approved**, the release did not finish: stop and tell the trainer. If *Action items* lists nothing, no item was ticked before the release, and a released report cannot be changed: tell the trainer and carry on.
- **What it does:** a released report is final. The action items are followed up in later sessions.

**Checkpoint:** type the two action items, each with its owner.

## 7. The client gives feedback

### 7.1 Make the feedback survey

- **Where:** Chrome, a new private window, signed in with the **Mentor Administration** login (Mentor Admin). Open **Mentor Administration** from the home page, find **Joe Mentor** in the roster and open him, then click the **Feedback** tab.
- **Action:** press **Send feedback survey**. In the pop-up, under **Which survey**, choose **Morgan Reyes** in *Engagement* and leave *Survey* on **Mentoring feedback**. Read the pop-up before you press anything else: **To** shows Morgan Reyes with your own email address, **What the client will be asked** lists the survey's questions, and the email is shown exactly as it will be sent. Then press **Send**.
- **You should see:** the pop-up closes. Under **Surveys sent**, a row for Morgan Reyes reads **Waiting**, with the date the survey stays open until. Within a few minutes the email *How is your mentoring going?* arrives at your own address, from the organization's shared mailbox.
- **If not:** if the pop-up says the email was not sent, or that this system has no shared mailbox, stop and tell the trainer exactly what it says. Nothing was created, so there is nothing to undo. If *Engagement* has no **Morgan Reyes**, the engagement is not Joe Mentor's: check step 3.4.
- **What it does:** in real use the mentor sends this survey from Client Management's Feedback tab, from their own mailbox. The training mentor has no mailbox that can send, so here Mentor Administration sends the same survey from the shared mailbox, as staff can for any mentor. The survey's link, the email and the record of it are made together when you press Send; opening the pop-up creates nothing. The mentor sees the same row under **Surveys sent** on their own Feedback tab.

### 7.2 Answer it as the client

- **Where:** Chrome, a new private window (not signed in).
- **Action:** in your own inbox, open the email *How is your mentoring going?*, right-click **Answer the survey** and choose **Copy link address**. Paste the address into the private window and press Enter. Tick the consent box, press **Continue**, then **Start**. Choose **4** on the 0-to-10 row. For *Would you like someone from … to contact you about your experience?* choose **Yes**. Paste the text below into *What could we do better?* Press **Submit survey**.

```
The report was useful but I would have liked the session sooner.
```

- **You should see:** *Your mentoring answers have been submitted. Thank you.*
- **If not:** if the page says *This link is no longer valid*, copy the address from the email's **Answer the survey** again and paste the whole of it. If a red message says a question *still needs an answer*, choose **4** on the 0-to-10 row and press **Submit survey** again. For anything else, stop and tell the trainer what the page shows.
- **What it does:** a score of 4 is a low score. The response is flagged for follow-up, and the Mentor Administration Team is emailed at once.

**Checkpoint:** type the score you gave on the 0-to-10 row.

## 8. Mentor Administration closes the follow-up

### 8.1 Open Joe Mentor's feedback

- **Where:** Chrome, a new private window, signed in with the **Mentor Administration** login (Mentor Admin). Open **Mentor Administration** from the home page.
- **Action:** find **Joe Mentor** in the roster and open him. Click the **Feedback** tab.
- **You should see:** the responses about Joe's engagements. The row with score 4 reads **Needs follow-up** in red.
- **If not:** if the response is not listed, wait five minutes and click the **Feedback** tab again. If it is still not listed, or there is no **Feedback** tab, stop and tell the trainer.
- **What it does:** gathers every response about one mentor's clients, so staff can act on a low score.

### 8.2 Mark it done

- **Where:** Mentor Administration, Joe Mentor, the Feedback tab, the row with score 4.
- **Action:** click the row. Read the answers. Paste the note below into *What was done* and press **Mark follow-up done**.

```
Called Morgan to apologise for the wait and booked the next session for next week.
```

- **You should see:** *Follow-up marked done.* The row reads **Done**.
- **If not:** if *Say what was done in the note, then mark the follow-up done.* shows, the note is empty: paste it into *What was done* and press **Mark follow-up done** again. For any other message, stop and tell the trainer what it says.
- **What it does:** closes the follow-up, with a record of who did what.

### 8.3 Read the feedback figures

- **Where:** the same window, Mentor Administration, Joe Mentor's record.
- **Action:** click **← Back to list**. Above the list of mentors, click **Feedback figures**. When the figures show, click **Refresh**, to the right of **Time range**.
- **You should see:** a page headed *Feedback figures* with seven panels: *Responses received*; *Net promoter score*, with the average score; a chart by month for mentoring, event and evaluation feedback; *By mentor*, with a row for Joe Mentor; and *Open follow-ups*, which no longer lists the response you closed in step 8.2.
- **If not:** if there is no **Feedback figures** button above the list, *Figures in team applications* is switched off: stop and tell the trainer that. For anything else, stop and tell the trainer what the page says.
- **What it does:** shows the totals for every mentor, inside Mentor Administration. The figures are kept for an hour; **Refresh** works them out again, so your own response is counted. Mentors never see this page. **← Back to Mentors** returns to the list.

**Checkpoint:** type the net promoter score the *Feedback figures* page shows after you pressed Refresh.

## What to tell the trainee at the end

- The draft report never reaches the client. Everything the client reads has been checked by their mentor.
- The mentor match is advice. Staff choose the mentor.
- A low score or a "contact me" emails the Mentor Administration Team at once. Close it with a note when someone has acted.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.12 | 12-22-26 12:33 | Claude (Claude Code, helper 124-courses-guides) | Every step now has all five lines: 29 missing ones filled, each read from the page's own code, so that the course can be published from the course editor (#124, #145). Three lines corrected on the way: steps 2.5 and 2.6 name the *Thank you* page and **Back to your surveys**, which come before the question about more details; step 3.1 names the search box as it reads now, *Search every column*. Step 1.2 names the *Online Search* choice in its Action line, where the editor keeps it. No step added or renumbered, so ticks are kept. Minor revision: still a draft. **Not yet run on the training system.** |
| 0.11 | 12-22-26 12:26 | Claude (Claude Code, helper 124-courses-guides) | Step 8.3 opens **Feedback figures** in Mentor Administration, not Analytics, which that team cannot open (#124, Doug's ruling AA5 of 12-19-26). *For the trainer* checks the setting *Figures in team applications* in place of the Analytics team. Analytics leaves the course's applications. No step added or renumbered, so ticks are kept. Minor revision: still a draft. **Not yet run on the training system.** |
| 0.10 | 12-18-26 23:26 | Claude (Claude Code, helper 134-feedback-send) | Step 7.1 sends the survey as Mentor Administration from the shared mailbox, in place of the mentor's own mailbox, which the training system cannot send from (#134; Doug, 12-17-26: no licensed mailbox). A mentor's send that fails leaves no survey and no link, so step 7.2 needs a real email, and the shared mailbox is the one that sends on the training system (it sends step 2.1's email). Step 7.2 unchanged. No step added or renumbered. Minor revision: still a draft. **Not yet run on the training system.** |
| 0.9 | 12-14-26 02:45 | Claude (Claude Code) | Steps 7.1 and 7.2 corrected for the rebuilt send (Doug's rulings FS1 to FS8, `prds/feedback-send-plan.md`): **Send feedback survey** opens one pop-up and sends the email itself; the composer no longer opens, and no link is shown to copy. The trainee takes the link from the email in their own inbox. No step added or renumbered. **Not yet run on the training system:** step 7.1 now needs the training mentor's mailbox to send, which the earlier step avoided. Minor revision: still a draft. |
| 0.8 | 12-13-26 21:14 | Claude (Claude Code) | Step 8.3 needs a sign-in on the Analytics team: only that team opens Analytics now. No step added or renumbered. Minor revision: still a draft. |
| 0.7 | 12-10-26 03:55 | Claude (Claude Code) | The setup for the trainer and the administrator moved out of Before you start into a folded For the trainer section (UI-STANDARDS.md UI-27). No step changed. |
| 0.1 | 11-21-26 02:29 | Claude (Claude Code) | Drafted on Doug's decisions of 11-21-26: the whole journey for staff (A), on the documentation site (A), each trainee starting a new client from the intake form (A). |
| 0.2 | 11-21-26 10:51 | Claude (Claude Code) | One line per paragraph (Doug saw hard breaks); the step-by-step page built from this file by `scripts/build_runbook.py` (Doug's choice A). |
| 0.3 | 11-21-26 12:04 | Claude (Claude Code) | Served in the application (training app phase 1): `course.yaml` added; the training system's address written as `{{training_url}}` and the three sign-ins as `{{signin:…}}`; each checkpoint worded as something the trainee types. Minor revision: still a draft (decision 9). |
| 0.4 | 11-21-26 13:47 | Claude (Claude Code) | *Before you start*: keep the course page in a normal window and every exercise in a private window (found at stop 1: on the Association, signing in to an exercise in the course's window sent the course's saves in as the training login). Minor revision. |
| 0.5 | 12-02-26 12:26 | Claude (Claude Code) | Status: the course is taken in the application; the Claude page made from this file is retired (training application phase 6, Doug 12-02-26). Minor revision: still a draft. |
| 0.6 | 12-02-26 14:39 | Claude (Claude Code) | Found in Doug's run-through (12-02-26): without initials the business name matched an earlier trainee's, and the intake survey was skipped. Step 1.4's box now reads *Riverside Candle Co. XX* with the instruction to replace XX; step 2.1's *If not* names the cause; *Before you start* says to use a `+demo` address when repeating within a day or with an address used before. Minor revision: still a draft. |
