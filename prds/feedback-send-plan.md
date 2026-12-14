# Asking a client for feedback — the send flow rebuilt

Last Updated: 12-14-26 02:55 · Revision 1.1 — see change log at the end.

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

- **FS9 — The closing survey replaces an open survey** (Doug, 12-14-26 02:52, option B of this plan's first question). When an engagement closes and the client already has an open feedback survey, the earlier survey's link is closed and the closing survey is sent in its place. The client then has one open survey, and it is the closing one. Ruling BE33 (the closing survey always goes) and FS4 (one open at a time) both hold. The cost Doug accepted: a client part-way through the earlier survey starts again from the new email, and their unfinished answers are not carried over.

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
- **The closing survey, as built for FS9.** The closing email is sent first, and only then is the earlier link closed, so an email that fails leaves the earlier survey open and working; the next pass tries again. The earlier link then opens the "no longer valid" page. On the Feedback tab its row reads **Cancelled**, "replaced by the closing survey on <date>": the state a mentor already knows, with the reason beside it, because for the client and for the mentor a replaced link behaves exactly as a cancelled one. The action log records it for the engagement under the automatic send (actor "System: feedback surveys", action *Feedback Survey Replaced*), with the old and the new survey as values. Answers typed into the earlier survey and never submitted are not passed on. The mentor's Reminders are about answers, so they do not change. Only the closing survey replaces; the code has two behaviours for an automatic moment, skip and replace, and no third.
- **Staff get no note box.** The staff message is the organization's, from the shared mailbox.
- **The Reminders row** covers every engagement the member has, closed ones included, because the closing survey is answered after the engagement leaves My clients. A row not opened stops being listed after 30 days. It reads the same for an answer flagged for follow-up: staff's alert is unchanged and goes at once, and nothing in rulings BE29 to BE33 gives staff the first word.
- **The page's title** follows the link's purpose only for a real link that has expired or been closed. An unknown link has no purpose and keeps the shared title, as ruled on 11-13-26 (option A).
- **Data.** One migration, `0070_feedback_seen`: one table, one row per member per answer they have opened or dismissed. No other column was added. No CRM change.

## 3. Questions settled (Doug, 12-14-26 02:52)

1. **The closing survey against one open survey at a time.** Settled as ruling FS9: the closing survey replaces the open one. The other two choices offered were that it goes as well, leaving two open surveys, or that it is skipped.
2. **A skipped milestone or evaluation survey is not sent later.** Settled as built. A client with an open survey when the moment comes is skipped, with the reason recorded, and that survey is not sent afterwards.
3. **The staff course's steps 7.1 and 7.2 stay as corrected.** Step 7.1 presses **Send**, and the trainee takes the link from the email in their own inbox. This needs a training mentor whose mailbox can really send, which the training system does not have yet; that is carried in the open items.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-14-26 02:45 | Claude (Claude Code) | Created from Doug's rulings FS1 to FS8 of 12-14-26 and built the same day. |
| 1.1 | 12-14-26 02:55 | Claude (Claude Code) | Ruling FS9 added (Doug, 12-14-26 02:52): the closing survey replaces an open survey. How it was built. The three open questions settled: 1 as FS9, 2 and 3 as built. |
