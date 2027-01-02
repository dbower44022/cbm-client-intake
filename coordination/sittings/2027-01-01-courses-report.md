# Test sitting, 01-01-27, the four new courses

Last Updated: 01-01-27 21:40 · Revision 0.1 — change log at the end.

Topics 156 and 157, section 5 of `prds/156-157-course-rollout.md`. System: the Business Mentors Association's, https://apps.businessmentorsassociation.org/, release 0.530.2, 9:06 to 9:39 PM Cleveland time. In the tester's own browser, as Mark Marketing and Partner Manager, never as an administrator; ended with `stop`: `signedInStateLeft: False`. Initials QT. Screenshots are outside the repository, under `/home/doug/.cache/cbm-tester/shots/`.

**All four courses were walked to the end, 137 steps. No step is blocked. 43 steps were corrected in the course files, now revision 0.2. One thing needs Doug before trainees come: the last step of the Submission Admin course shows them a real person's email.**

| Course | Steps | Passed as written | Corrected | Failed |
|---|---|---|---|---|
| Marketing — finding and qualifying leads | 34 | 22 | 12 | 0 |
| Marketing — running an email campaign | 37 | 23 | 14 | 0 |
| Marketing — filling the seats at an event | 33 | 22 | 11 | 0 |
| Submission Admin — answering the chapter's front door | 33 | 27 | 6 | 0 |

A corrected step was walked in its corrected form, except where the change is only an added hint. The corrected files were not read on the course page, because they are not released.

## Faults in the application

**High**

1. **A real person's email is shown to trainees.** Submission Admin, **Other correspondence**, lists one real thread from the shared mailbox, with a person's contact details. Expected: nothing real, because every trainee shares this sign-in and step 7.1 tells them to read the list. Shot: `/home/doug/.cache/cbm-tester/shots/20270101-213630-qt-s-other.png`.

**Medium**

2. **Escape in the time box throws the new event away.** Event Administration, **+ New event**, a title typed, the time box opened, Escape pressed. Expected: only the time box closes (UI-34). Seen, twice: the whole pop-up closed without a question, and everything typed was lost. Shot: `/home/doug/.cache/cbm-tester/shots/20270101-212520-qt-esc-after.png`.
3. **A new event without an event type is refused in machine words.** The form does not mark **Event type** as required. Seen after **Create event**: "The CRM rejected the value for “eventType”. Choose a valid option and save again." Shot: `/home/doug/.cache/cbm-tester/shots/20270101-212538-qt-event-created.png`.
4. **After an answer is sent, the page still says that there is no conversation.** Submission Admin, a request, **Communications**, **Send**. Seen five seconds later: "No conversation for this submission yet — use “Email the submitter” to start one". The email had gone. It invites a second send. The code of the page has no refresh after a send. Shot: `/home/doug/.cache/cbm-tester/shots/20270101-213211-qt-s-answered.png`.

**Low**

5. Nothing on a *Held-Duplicate* request says why it is held or which request it repeats. A *Held-Company* one says so, on **Details**. Shot: `/home/doug/.cache/cbm-tester/shots/20270101-213552-qt-s-dup-details.png`.
6. A request's **Overview** shows *Request status: New* while the queue shows *Waiting on them*, *Reply owed* or *Awaiting review*.
7. The calendar and the time box of **New event** can be open together, and the calendar covers 6:00 PM. Shot: `/home/doug/.cache/cbm-tester/shots/20270101-212246-qt-timegrid.png`.
8. **Pick the email** does not close with Escape. Shot: `/home/doug/.cache/cbm-tester/shots/20270101-211930-qt-pick-esc.png`.
9. The pop-up **New campaign** says that the campaign's page "opens in its own tab". It opens in the same tab.
10. From a campaign, **← Back to Event Administration** returns to the list of events, not to the event.
11. Machine words: "event-registration", "processing" and "completed" on a campaign's **Responses** and **Links**; "referredByName", "firstName" on a lead's **Activity**. Shot: `/home/doug/.cache/cbm-tester/shots/20270101-212053-qt-responses.png`.
12. Dates in universal time: a lead's **Notes** say "on 2027-01-02" for a decision made on January 1 at 9:12 PM. An email's **Email date** reads "2027-01-02 02:29:47". Shot: `/home/doug/.cache/cbm-tester/shots/20270101-211310-qt-dq.png`.
13. A converted lead says "an email … once the lead is Contactable or Referred". A lead without an address says *Address status: Usable*. Shots: `/home/doug/.cache/cbm-tester/shots/20270101-211424-qt-converted.png`, `/home/doug/.cache/cbm-tester/shots/20270101-211127-qt-cafe.png`.
14. A green message stays when another tab of Marketing Management is opened, such as "Undone: 5 leads deleted" on **Leads**. The total beside **Filter** read "5 of 18 leads" when there were 23.
15. An in-person event shows *Hosting method: Zoom Meetings*. The confirmation email for an event without a place has an empty "Where:".
16. The list builder finds 3,372 fields for "Contact type", with the right one first. One link in their paths is named "Companie0". Shot: `/home/doug/.cache/cbm-tester/shots/20270101-211607-qt-pick-ct.png`.

## First, for all four

| Check | Result |
|---|---|
| The release is live | Pass: 0.530.2 |
| Practice Mailbox, out | Pass: an email from Riley to the shared mailbox was in Submission Admin within four minutes |
| Practice Mailbox, in | Pass: the chapter's answer reached Riley within a minute; registration confirmations reached Morgan and Walk |
| An email to Tess Tester herself does not show | Pass: it is in Tess Tester's own inbox and not in the Practice Mailbox |
| Mark Marketing signs in without the page of terms | Pass |
| The switches | Seen only through their screens: every one the courses need is on, and so is *Personal outreach to leads*. **Text is off.** System Settings was not opened |
| The sign-ins in the courses | "the Marketing sign-in, not yet set in System Settings: ask the trainer", as expected |
| Tess Tester is on no list | Not checked |

## The tester's questions, answered

**Leads.** 1.2: the browser saves the file. 1.3: a replacement that ignores capitals changes the web addresses too, and the import takes them. 1.6: the preview took less than 45 seconds; Brightline is the one duplicate. 1.8: 5 deleted, 0 left. 4.4: *Duplicate* goes. 6.3: *Mark Marketing (me)* is in the list. 6.4: the window opens and says that there is no chapter mailbox. 6.5: the call is logged.

**Campaign.** 1.4: a sign-up was a contact within two minutes. 2.3 to 2.6: *Contact Type*, *Last name*, *Marketing Opt In*; the count is 3. 2.10: 2 left. 4.1: sign-off reached Constant Contact: "The copy of “QT practice list” holds 2 people." No message about a trial or a payment came. 4.2: "No email has gone to “QT practice list” from Constant Contact in the last 30 days." 5.5: at once. 5.7 to 5.9: as written. 5.10 and 5.11: *Responded* 1, *Visits* 1, one registration. 6.1 and 6.2: both show the campaign.

**Event.** 1.4: 6:00 PM is a button. 1.5: **Sponsorship** shows before the first save. 1.7: *Email* and *Postcard* are ticked at first; the lists are *Opted-in prospects (Engaged and later)* and *Leads and prospects with a phone*. 2.2: Mark Marketing may name a partner. 3.8: the event's own page opens. 4.2: the event was on the public page within two minutes. 5.1: no second press; attendance counts. 5.3: 1 and 1. 6.3: the campaign is on the partner's record.

**Submission Admin.** 2.6: the sender reads *Riley Asker QT*, riley.qt@training.mentorsassociation.org, and not Tess Tester. The email took up to five minutes. 3.2: the button itself changes to "Create CRM records?". 4.2: the ready-made answer came, "Hello Riley,". 4.6 and 4.7: *Reply owed*, then *Waiting on them*. 5.4: it opened again within a minute. 6.3: see fault 5. 6.8: held, because Brightline Bakehouse has another website on file. 1.3, the queue in the morning: not checked, because the sitting was in the evening.

## A correction to look at

Campaign, 2.5. The list kept a trainee's own people with *Last Name contains XX*. Initials that are part of *Asker* or *Baker* also match every other trainee's people: KE, tried on screen, matched Asker and Baker. The step now names the three people: *is one of* "Asker XX, Baker XX, Up XX". Its title is now "Name your own people". It still teaches a second condition.

## What could not be walked

- **Google's filter** (the label and the Forums tab) is not made, so nothing of it was checked.
- **The password in the course,** because the three training sign-ins are not set.
- **Two trainees at once.** The applications remember each list's filters for the sign-in, which all trainees share. Submission Admin opened on everything, closed requests too, on the first visit of this sitting. A note in each course now says to click **Clear**.

## What the sitting left

In the CRM and the applications: what the courses make, which the reset removes. One more email waits in Submission Admin, "QT mailbox proof, to the chapter". **In Constant Contact: the list "QT practice list" with two invented contacts.** The reset does not reach it, so each trainee will leave one list and two contacts there.

The tester's browser cannot choose a file or move between tabs. These steps were added in a temporary copy outside the repository that loads `scripts/tester/browser.py` and keeps all its guards.

## For Doug

1. **Fault 1.** What should happen to the real email in the shared mailbox before trainees use the Submission Admin course? *Archive or delete that thread:* quick, but another may come. *Leave step 7.1 out of the course until the list can be cleared for training:* safe in the course, but the page stays open to every trainee. Recommended: remove the thread, and release the course after that.
2. **Constant Contact.** May each trainee leave a list and two invented contacts there? *Yes:* nothing to build, but somebody must clear them from time to time. *No:* the course stops before sign-off, and no longer shows it.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 01-01-27 21:40 | Claude (Claude Code, tester) | First version. |
