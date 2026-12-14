# Asking a client for feedback — the send flow rebuilt

Last Updated: 12-14-26 02:45 · Revision 1.0 — see change log at the end.

How a mentor, or a staff member, asks a client for feedback by hand, and what the Feedback tab shows afterwards. It replaces the flow of Business Evaluation phases 8 and 9 (`prds/business-evaluation-plan.md`, rulings BE29 to BE33), which a review on 12-14-26 found made a working link and a "sent" record before any email was sent, showed the mentor neither the address nor the questions, and left no trace on the tab. Ruled by Doug on 12-14-26, between 01:39 and 01:53, and built the same day. Rulings BE29 to BE33 stand; where a ruling here changes how one of them is applied, it says so. Operating mode: DETAIL.

## 1. Rulings (Doug, 12-14-26)

- **FS1 — One pop-up shows everything before anything is created.** **Send feedback survey** opens one pop-up that shows, on one screen: who it goes to, with the name and the email address; what the client will be asked, read from the live survey definition; the email exactly as it will be sent; and what is already out for that client. Where the engagement has several client contacts the mentor chooses one, the primary first and preselected. A contact who cannot be asked is listed with the reason in words and cannot be chosen. Opening the pop-up creates nothing: no link, no send record, no action-log entry.
- **FS2 — The email is fixed, with one optional personal note** (option A). The mentor cannot change the recipient, the subject, the link or the standard text. They may add a short note in plain text, which goes above the standard text; the preview follows as they type. It is sent from the mentor's own mailbox, with their signature, through the application's one send path for mentor-to-client mail, never through the editable composer. Where email cannot be sent, the pop-up says so before anything is typed, and nothing is created.
- **FS3 — Send creates and sends together.** The link, the send record and the action-log entry are made only on **Send**, and the record reads "sent" only when the email has gone. One press is one survey, under a double click and a retry. A failed email never leaves a working link the client was not given, and never counts towards the quiet period.
- **FS4 — One open survey per client at a time** (option B). "Open" is a feedback link to that contact for that engagement that is not answered, not cancelled and not expired, an automatic one included. While one is open, a second is not sent: the pop-up says so and offers **Send a reminder**, which emails the same link again.
- **FS5 — The tab lists every survey sent.** When, to whom, which survey, why it went in plain words, and its state as a coloured word: Waiting, Answered, Cancelled or Expired. A waiting row has **Send a reminder** and **Cancel the survey**, each asking first.
- **FS6 — The mentor's tab shows no figures.** No average and no net promoter score on the mentor's own Feedback tab. Staff keep both. One shared piece; the host says whether figures show.
- **FS7 — The mentor is told when a client answers** (option A): a row in the home page's Reminders, "New feedback from <contact>, <company>", which opens that answer. It goes once the answer is opened, and can be dismissed. No email to the mentor. No score and none of the client's words on the home page.
- **FS8 — The four faults are fixed.** The mentor's path applies the opted-out and training-address checks. A survey is never recorded as sent, and never counts towards the quiet period, unless it was sent. The client's thanks page reads correctly for every survey title. An expired or cancelled feedback link's page is titled for feedback.

Ruled with them: Mentor Administration's send goes through the same pop-up and the same rules, under the same button name; the wording stays in `feedback/email.py`; the automatic moments respect FS4.

## 2. How it was built

Routine choices, each the smallest that fits the rulings and `UI-STANDARDS.md`. Doug corrects any of them.

- **One flow, two hosts** (`feedback/flow.py`). `preview`, `send_now`, `remind`, `cancel` and `sent_list` serve Client Management and Mentor Administration alike. A host hands in a channel (`feedback/channels.py`): the mentor's own mailbox, or the shared mailbox. Nothing else differs, so the two cannot drift apart again.
- **One check for three paths.** The pop-up's reasons are `feedback.sending.skip_reason`'s, the check the automatic and staff sends already used: no email address; a member of the organization; opted out of email; a training address. The screen's words for each are one list beside that function (`REASON_ON_SCREEN`).
- **The note** holds at most 600 characters. The box takes no more, and the line under it reads "600 of 600 characters. The note is full." The server refuses a longer one. It is escaped, its line breaks are kept, and nothing in it is made a link. It follows the greeting: "Hello Dana," then the note, then the standard text.
- **The signature.** The mentor's email ends with the signature from their settings. A mentor with none gets "Thank you," and their name, so the email does not stop at the line about who reads the answers.
- **A failed email cancels the link** rather than keeping it for a retry. The link is closed at once and marked unsent, so it opens the "no longer valid" page and never appears on the list; the send record reads failed, which the quiet period does not count. Pressing **Send** again makes a new link. The automatic sends now do the same.
- **One press, one survey.** The pop-up makes a token when it opens. The send is recorded under it, so a second press or a retry is answered from the first and sends nothing. Two windows sending at once are caught by FS4: the earlier link stands and the later one is closed before its email goes.
- **A reminder** is a send record of its own (`feedback_send`, moment `Reminder`) that names the survey's link and makes none. It does not extend the quiet period, which counts surveys only. There is no limit on reminders; the tab shows how many went and when.
- **Who may do what.** A mentor's route first reads the engagement as the signed-in mentor. Whoever may open the engagement, its mentor or a co-mentor, may send, remind and cancel on it, an automatic survey included. This is the rule the old send already followed.
- **The list is drawn from the links themselves.** A row written by the old flow shows its true state: waiting, answered or expired. An old waiting row is open under FS4, and a reminder repeats its link. Whether its email ever went is not known, so the list does not claim to know.
- **Why a survey went**, in the list's words: *Sent by you*, *Sent by <mentor's name>*, *Sent by staff*, *Sent by hand* (an old row), *After the third session* (the count follows the setting), *When the engagement closed*, *After the evaluation*.
- **Staff get no note box.** The staff message is the organization's, from the shared mailbox.
- **The Reminders row** covers every engagement the member has, closed ones included, because the closing survey is answered after the engagement leaves My clients. A row not opened stops being listed after 30 days. It reads the same for an answer flagged for follow-up: staff's alert is unchanged and goes at once, and nothing in rulings BE29 to BE33 gives staff the first word.
- **The page's title** follows the link's purpose only for a real link that has expired or been closed. An unknown link has no purpose and keeps the shared title, as ruled on 11-13-26 (option A).
- **Data.** One migration, `0070_feedback_seen`: one table, one row per member per answer they have opened or dismissed. No other column was added. No CRM change.

## 3. Open questions for Doug

1. **The closing survey against one open survey at a time.** Ruling BE33 says the closing survey always goes; FS4 says one open survey per client. They conflict when an engagement closes while the client still has an unanswered survey. As built, the closing survey still goes and the earlier one stays open, so that client has two open surveys until one is answered or expires. The code holds the choice in one word (`feedback.flow.CLOSING_WHEN_OPEN`), and all three behaviours are tested.
   - **A. The closing survey goes as well** (as built). Keeps BE33 to the letter. Costs: two open surveys for one client, which FS4 set out to end, and two emails close together.
   - **B. The closing survey replaces the open one.** The earlier link is cancelled and the closing survey is sent. Keeps both rulings: the closing survey always goes, and only one is open. Cost: a client part-way through the earlier survey finds its link no longer valid and starts again from the new email.
   - **C. The closing survey is skipped while one is open.** Simplest, and FS4 to the letter. Cost: the closing survey, which BE33 calls the one that matters most, is lost for that client, because a skipped moment is not tried again.
   - Recommendation: B. Its cost falls on few clients, and each gets a working link in the same hour.
2. **A skipped milestone or evaluation survey is not sent later.** A client with an open survey when the moment comes is skipped for good, as with the quiet period. Sending it once the open survey is answered would need the sweep to look again, and would ask the same client twice within days. Left as built unless Doug wants it.

3. **The staff course's step 7.1 now sends a real email.** `training/evaluation-staff-course/evaluation-demo.md` had the trainee open the composer, copy the survey's link and close without sending, because the training mentor's mailbox cannot send. No link is shown to copy any more, so the step now presses **Send** and the trainee takes the link from the email in their own inbox. That works only where the training mentor's mailbox can send; it has not been run on the training system.
   - **A. Give the training mentor a mailbox that can send.** The course then teaches the real flow. Cost: one licensed mailbox on the training system.
   - **B. Move step 7.1 to Mentor Administration**, where the shared mailbox sends. The course works wherever the intake survey's email already arrives. Cost: the trainee does not practise the mentor's own send, and the step changes sign-in.
   - **C. A link shown to training sign-ins only.** Cost: the rule that a survey's link leaves the server only inside its email gains an exception, on the one system where habits are formed.
   - Recommendation: A, with B as the fallback if a mailbox is not wanted.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-14-26 02:45 | Claude (Claude Code) | Created from Doug's rulings FS1 to FS8 of 12-14-26 and built the same day. |
