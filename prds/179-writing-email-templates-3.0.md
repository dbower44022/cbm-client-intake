# Writing email templates

Last Updated: 01-01-27 12:59 · Revision 3.0

An email template is a ready-written email kept in the CRM. The {{org}} applications use templates in two ways. Some screens let you **pick a template from a list** when you write an email: the email windows of Client, Partner and Funder Management, the quick email of Client and Mentor Administration, Submission Admin, the directory and a lead's outreach. Other features **look a template up by its exact name** and send it themselves: the nine event emails, the mentor assignment notice and the reply to an information request.

You write, change and delete templates in the applications, on the **Email templates** page. Event Administration, Marketing Management and Submission Admin each have an *Email templates* button that opens it, and the staff email windows have a *Manage templates* button.

A template can hold **placeholders**: words in brackets that are replaced by real values when the email is made. There are two kinds, and they are not interchangeable:

- **The CRM's placeholders**, written in one pair of curly brackets, such as `{Person.firstName}` or `{User.name}`. The CRM fills them, in every template, from the records the screen hands it.
- **The application's placeholders**, written in two pairs of square brackets, such as `[[eventName]]` or `[[joinBlock]]`. The application fills them. Two work in every template: `[[orgName]]`, the chapter's name, and `[[orgAbbr]]`, its short form. The others work **only in the nine event templates**.

**Never write a placeholder in double curly brackets**, such as `{{eventName}}`. The CRM treats double curly brackets as its own instructions and deletes any name it does not know, so the email would go out with a gap where the value should be. The Email templates page refuses to save one.

**A template is reviewed before it is used.** What you save is a draft. A second person approves it, and only then can it be released. Until the release no email window and no automatic email can find it, and a template that is already in use keeps its wording.

In this course you will read a real template, write a draft of your own, see it filled in, send it for review, comment on it, see that no email window offers it, and discard it. Everything happens in the applications.

## Before you start

- **You are signed in as the Marketing Admin training sign-in, Mark Marketing, in a private window.** This course page and every exercise use that one sign-in, so everything stays in this one private window, each screen in its own tab. If the name at the top of the applications is not Mark Marketing, stop and ask for help with I need help.
- If a page asks you to sign in again, use the Marketing Admin training sign-in: {{signin:Marketing Admin}}
- **Email templates are never removed when the training system is reset.** Everything you create stays until somebody removes it, so section 7 discards your practice draft. Put the initials of your own name in its name, not Mark Marketing's, so it is plainly yours.
- **Do not change the nine templates whose names start with Event.** They are the real event emails of the training system. Section 2 only reads one.

## 1. Open the Email templates page

### 1.1 Open Event Administration in a new tab

- **Where:** the private window showing this course.
- **Action:** Press Ctrl+T, paste the address below into the new tab's address bar and press Enter.

```
{{training_url}}/events/
```

- **You should see:** Event Administration, signed in as Mark Marketing, with the buttons Website preview and Email templates at the top right.
- **If not:** if there is no Email templates button, stop and ask for help with I need help.
- **What it does:** Event Administration is one of the three applications with a door to the Email templates page.

### 1.2 Open the Email templates page

- **Where:** Event Administration, at the top right.
- **Action:** Click Email templates.
- **You should see:** the Email templates page, in the same tab, with a button ← Back to Event Administration at the top left, a toolbar above the grid that begins Filter, Clear and *Filtered by: Template set*, and a grid of nine templates from EventCancelled to EventWaitlisted. Each carries the mark Found by name.
- **If not:** if a note says some are *Not in the CRM yet*, or the grid is empty, stop and ask for help with I need help.
- **What it does:** opened from Event Administration, the page shows the nine event emails first, because they are the templates that application sends.

### 1.3 Read the grid

- **Where:** the Email templates tab, the grid.
- **Action:** Read the names: EventCancelled, EventConfirmation, EventMentorCTA, EventNoShow, EventRecordingAvailable, EventReminder, EventSeatOffered, EventSurvey and EventWaitlisted.
- **You should see:** the nine names, and in the toolbar above the grid a count that begins *Filtered by: Template set · 9 of*.
- **If not:** stop and ask for help with I need help.
- **What it does:** these nine are looked up by their exact names. Renaming one would mean that email is never sent, so the page marks them Found by name and will not rename or delete them. The column Draft shows a template that someone is changing; the column Shared shows one whose wording comes from the network. The same is true of MentorAssignmentNotice and the reply to an information request.

### 1.4 Show every template

- **Where:** the Email templates tab, the Filter button at the left of the toolbar above the grid.
- **Action:** Click Filter, then, at the foot of the panel that opens, click Show everything, then Close.
- **You should see:** the words *Filtered by* disappear, and the grid lists every template you may see, among them MentorAssignmentNotice and Appointment Reminder. The count rises above 9. Further templates appear as you scroll down.
- **If not:** stop and ask for help with I need help.
- **What it does:** shows the templates every email window offers, not only the event emails.

**Checkpoint:** type how many templates the grid counted while it showed the event emails only.

## 2. Read a real template

### 2.1 Open EventConfirmation

- **Where:** the Email templates tab, the grid.
- **Action:** Click EventConfirmation.
- **You should see:** the template's page, headed EventConfirmation with the mark Found by name, the buttons Save draft, Preview, Send for review, Approve, Return with comments, Release and Other actions ▾ on the right, under the name a line that says *In use* or names a draft, the fields Name, Subject, Category and Attachments on the left, and Body on the right.
- **If not:** stop and ask for help with I need help.
- **What it does:** opens the confirmation every registrant receives. Read it only: change nothing and do not click Save draft.

### 2.2 Read why the name is greyed

- **Where:** the EventConfirmation page, under the field Name.
- **Action:** Read the line under the name.
- **You should see:** the name greyed, and under it: *This name cannot be changed. Event emails find this template by its name.*
- **If not:** stop and ask for help with I need help.
- **What it does:** the event emails find this template by the name EventConfirmation. You may change its subject and body; its name stays as it is.

### 2.3 Read the subject

- **Where:** the EventConfirmation page, the field Subject.
- **Action:** Read the subject.
- **You should see:** You're registered: [[eventName]]
- **If not:** stop and ask for help with I need help.
- **What it does:** shows an application placeholder. The application replaces [[eventName]] with the event's title after the CRM has made the email.

### 2.4 Read the body

- **Where:** the EventConfirmation page, the box Body.
- **Action:** Scroll through the body from top to bottom.
- **You should see:** Hello [[firstName]], the event's name, When: [[when]], Where: [[where]], a line [[joinBlock]], a link to [[eventUrl]], a Cancel your registration link and a sign-off with [[orgName]].
- **If not:** stop and ask for help with I need help.
- **What it does:** shows the application placeholders the event emails can use: [[firstName]], [[lastName]], [[eventName]], [[when]], [[where]], [[joinUrl]], [[joinBlock]] (a ready Join online line, empty when there is no link), [[cancelUrl]], [[eventUrl]], [[recordingUrl]], [[orgName]] and [[orgAbbr]]. [[orgName]] and [[orgAbbr]], the chapter's name and its short form, work in every template; the others work in these nine and nowhere else.

### 2.5 Read the placeholder rule

- **Where:** the EventConfirmation page, the left-hand panel, the paragraph starting *Placeholders.*
- **Action:** Read the paragraph.
- **You should see:** *One pair of curly brackets is filled by the CRM, for example {Person.firstName}. Two pairs of square brackets are filled by the application: [[orgName]] and [[orgAbbr]], the chapter's name and its short form, in every email, and names such as [[eventName]] in the event emails. Never use two pairs of curly brackets: the CRM erases them.*
- **If not:** stop and ask for help with I need help.
- **What it does:** the rule is on the page every time you write. Among the CRM's placeholders, {Person.…} is whoever the email is addressed to, {User.…} is the person sending it, and {Parent.…} is the record the email is written from. Which records are handed over depends on the screen. A placeholder the CRM cannot fill is left blank, and the email window names it in a notice, so read every email made from a template before sending it.

### 2.6 Go back to the list

- **Where:** the EventConfirmation page, at the top left.
- **Action:** Click Back to the list.
- **You should see:** the grid of every template.
- **If not:** if a pop-up asks *Leave without saving?*, click Leave without saving: something was changed by accident, and leaving drops it.
- **What it does:** leaves EventConfirmation as it was.

**Checkpoint:** type the placeholder you read in the subject of EventConfirmation.

## 3. Write a template from scratch

### 3.1 Start a new template

- **Where:** the Email templates tab, the bar above the grid.
- **Action:** Click New template.
- **You should see:** a page headed New template, with empty fields Name, Subject and Category on the left and an empty Body on the right.
- **If not:** stop and ask for help with I need help.
- **What it does:** starts your practice template.

### 3.2 Name it

- **Where:** the New template page, the field Name.
- **Action:** Type the name below, with the initials of your own name in place of XX. You are signed in as Mark Marketing, but do not type MM: type your own initials, such as JS for Jane Smith.

```
XX Practice
```

- **You should see:** the name in the field, with your own initials.
- **If not:** stop and ask for help with I need help.
- **What it does:** a name is how people find a template in the lists. Your initials mark it as yours, so section 7 discards the right one. Two templates may not share a name: if the page says the name is taken when you save, add a number after your initials.

### 3.3 Write the subject

- **Where:** the New template page, the field Subject.
- **Action:** Paste the text below.

```
Welcome, {Person.firstName}
```

- **You should see:** the subject in the field, with the placeholder in one pair of curly brackets.
- **If not:** stop and ask for help with I need help.
- **What it does:** {Person.firstName} is the first name of whoever the email is addressed to, filled in by the CRM.

### 3.4 Choose a category

- **Where:** the New template page, the field Category.
- **Action:** Choose Client Services.
- **You should see:** Category reads Client Services.
- **If not:** if the list holds only No category, or a note under it says your CRM role may not read the categories, stop and ask for help with I need help.
- **What it does:** a category can decide which email windows list the template: a chapter may keep a category for the email windows of one application only. Client Services lists the template everywhere, which is what this practice needs.

### 3.5 Write the body

- **Where:** the New template page, the box Body.
- **Action:** Click into the box and paste the text below.

```
Dear {Person.firstName}, thank you for your interest in our workshops. I am {User.name}, and I will be your contact for the next steps.
```

- **You should see:** the text in the box.
- **If not:** stop and ask for help with I need help.
- **What it does:** {User.name} is the name of the person sending the email. There is no sign-off on purpose: each sender's own signature is added below the template when the email is written, so a sign-off in the template would appear twice.

### 3.6 Make one word bold

- **Where:** the box Body.
- **Action:** Double-click the word workshops, then press Ctrl+B.
- **You should see:** workshops in bold.
- **If not:** stop and ask for help with I need help.
- **What it does:** bold, italic, lists, headings and links are kept when the email is made. Fonts, sizes and colours are removed when you save, so every email reads in the same type whatever was pasted in. A picture cannot go in the body, because recipients cannot see it: attach the file instead.

### 3.7 Add a placeholder the wrong way

- **Where:** the box Body, at the very end of the text.
- **Action:** Click after the last word, press Enter for a new line, and paste the text below.

```
Our next event is {{eventName}}.
```

- **You should see:** the new line in the body.
- **If not:** stop and ask for help with I need help.
- **What it does:** this is a deliberate mistake, so you can see the page refuse it.

### 3.8 Try to save

- **Where:** the New template page, at the top right.
- **Action:** Click Save draft.
- **You should see:** a pop-up titled Message, with a Close button: *This template cannot be saved yet:* and *{{eventName}} — the CRM erases double curly brackets when it fills a template. Write it [[eventName]].* Nothing is saved.
- **If not:** if the Save draft button reads *Saved ✓*, stop and ask for help with I need help.
- **What it does:** double curly brackets would arrive as a gap, so the page will not save them. It suggests the square-bracket form because that is right in an event template. Your template is not an event template, so [[eventName]] would not be filled here either: the right correction is to remove the line.

### 3.9 Close the message

- **Where:** the pop-up titled Message.
- **Action:** Click Close.
- **You should see:** the New template page again, with everything you typed still in place.
- **If not:** stop and ask for help with I need help.
- **What it does:** closes the message. The page cannot be used while the pop-up is open.

### 3.10 Remove the wrong line

- **Where:** the box Body, the line *Our next event is {{eventName}}.*
- **Action:** Select the whole line with the mouse and press Delete, then press Backspace until the empty line is gone.
- **You should see:** the body ends with *the next steps.* again.
- **If not:** stop and ask for help with I need help.
- **What it does:** removes the placeholder no screen could fill.

### 3.11 Save the draft

- **Where:** the New template page, at the top right.
- **Action:** Click Save draft.
- **You should see:** the button reads *Saved ✓* for two seconds, the heading changes to your template's name, and the line under it begins *Draft · version 1*. Under it: *No email can use this template until it is released.*
- **If not:** if the Message pop-up appears again, copy its words into I need help, then click Close.
- **What it does:** keeps your draft in the application, not in the CRM, so no email can use it yet.

**Checkpoint:** type the first word of the line under your template's name.

## 4. Preview it

### 4.1 Open Preview

- **Where:** your draft's page, at the top right.
- **Action:** Click Preview.
- **You should see:** a pop-up titled *Preview the draft of* with your template's name, filled in *For Jordan Example*, with *Subject: Welcome, Jordan*.
- **If not:** if a pop-up says *Save the draft first*, go back to step 3.11.
- **What it does:** shows the draft filled in for an invented person. A reviewer sees this same preview, so no client's details are ever in a review.

### 4.2 Read what is not filled

- **Where:** the Preview pop-up, under the filled email.
- **Action:** Read the line that begins *Shown as written*.
- **You should see:** *Shown as written, because the CRM fills them when the template is used: {User.name}.*
- **If not:** stop and ask for help with I need help.
- **What it does:** the CRM fills {User.name} with the sender's name when someone uses the template. The preview of a draft names what it leaves for the CRM, and your draft is right as it is.

### 4.3 Fill it for a contact

- **Where:** the Preview pop-up, the box *Or fill it for a contact*.
- **Action:** Type the name below, then click Dana Whitcomb in the list under the box.

```
Whitcomb
```

- **You should see:** *For Dana Whitcomb* and *Subject: Welcome, Dana*.
- **If not:** stop and ask for help with I need help.
- **What it does:** only someone who wrote the draft may fill it for a real contact.

### 4.4 Close the preview

- **Where:** the Preview pop-up.
- **Action:** Click Close.
- **You should see:** your draft's page again.
- **If not:** stop and ask for help with I need help.
- **What it does:** a preview sends nothing.

**Checkpoint:** type what the subject read for Dana Whitcomb.

## 5. Send it for review

### 5.1 Open Send for review

- **Where:** your draft's page, at the top right.
- **Action:** Click Send for review.
- **You should see:** a pop-up asking *Send* with your template's name *for review?*, saying who reads it, and perhaps a list *Email these people as well (optional)*. Tick nobody.
- **If not:** stop and ask for help with I need help.
- **What it does:** everyone who may approve sees the draft under Reminders on their home page. Ticking a name sends that person an email as well, so in this practice leave every name unticked.

### 5.2 Send it

- **Where:** the Send pop-up.
- **Action:** Click Send for review.
- **You should see:** the button reads *Sent ✓* for two seconds, the pop-up closes, and the line under the name begins *In review · version 1*.
- **If not:** if a red message appears in the pop-up, copy its words into I need help.
- **What it does:** asks a second person to read version 1.

### 5.3 Try to approve your own draft

- **Where:** your draft's page, at the top right.
- **Action:** Click Approve.
- **You should see:** a pop-up titled *You cannot approve this draft*, saying that you wrote part of it and that someone else must approve it.
- **If not:** if the pop-up offers to approve, click Cancel and stop and ask for help with I need help.
- **What it does:** nobody approves wording they wrote. Whoever saves a change becomes one of its authors.

### 5.4 Close the message

- **Where:** the pop-up.
- **Action:** Click Close.
- **You should see:** your draft's page again, still *In review*.
- **If not:** stop and ask for help with I need help.
- **What it does:** leaves the draft as it was.

### 5.5 Write a comment

- **Where:** your draft's page, the panel Discussion, the box *Add a comment*.
- **Action:** Paste the text below, then click Post comment.

```
Should we name the date of the next workshop?
```

- **You should see:** your comment in the Discussion, with Mark Marketing, *version 1* and *Open*.
- **If not:** stop and ask for help with I need help.
- **What it does:** a reviewer says here what should change. Commenting does not make anyone an author. Mark up this template, beside Post comment, lets you draw on a picture of the draft.

### 5.6 Mark it as dealt with

- **Where:** the Discussion, your comment.
- **Action:** Click Mark as dealt with.
- **You should see:** the comment says *Dealt with*, and who marked it.
- **If not:** stop and ask for help with I need help.
- **What it does:** the person who approves is shown every comment that is still open.

### 5.7 Take the draft back

- **Where:** your draft's page, at the top right.
- **Action:** Click Other actions ▾, then Take back from review, then, in the pop-up, Take back.
- **You should see:** the line under the name begins *Draft · version 1* again.
- **If not:** stop and ask for help with I need help.
- **What it does:** a draft taken back cannot be approved, so nobody spends time on your practice. In your own work you would leave it in review.

**Checkpoint:** type the state the draft had while it waited for a second person.

## 6. Look for it in an email window

### 6.1 Open Submission Admin

- **Where:** the private window.
- **Action:** Press Ctrl+T, paste the address below into the new tab's address bar and press Enter.

```
{{training_url}}/ops/
```

- **You should see:** Submission Admin, signed in as Mark Marketing, with a list of submissions.
- **If not:** stop and ask for help with I need help.
- **What it does:** Submission Admin's quick email lists every template in use, so it is the place to see that yours is not there.

### 6.2 Open a submission

- **Where:** Submission Admin, the list of submissions.
- **Action:** Click the name of one submission in the list. Do not click Approve or Discard ▾ beside it.
- **You should see:** the submission's details, including a line Email with an address.
- **If not:** stop and ask for help with I need help.
- **What it does:** gives you an address to write to. **The address may belong to a real person outside the training system, so never click Send in this section.** Nothing is sent: you look at the email window, then discard the draft.

### 6.3 Start an email

- **Where:** the submission's details, the line Email.
- **Action:** Click the email address.
- **You should see:** a window New email, with To filled in, a box Template reading *Search templates…*, and a button Manage templates under it.
- **If not:** if your computer's own mail program opens instead, close it and stop and ask for help with I need help.
- **What it does:** opens the quick email the staff use. Manage templates opens the Email templates page from here too. Do not click Send.

### 6.4 Look for your draft

- **Where:** the New email window, the box Template.
- **Action:** Type your initials.
- **You should see:** your Practice template is **not** in the list.
- **If not:** if it is listed, stop and ask for help with I need help.
- **What it does:** a draft is offered nowhere until it is released.

### 6.5 Choose a template in use

- **Where:** the New email window, the box Template.
- **Action:** Clear the box, type the name below, and click Appointment Reminder in the list.

```
Appointment Reminder
```

- **You should see:** the subject and message filled in from that template. If the CRM does not know whose address it is, a notice under the Template box names the placeholders it could not fill.
- **If not:** stop and ask for help with I need help.
- **What it does:** shows a released template in use. Do not click Send. The notice is why you read every email before you send it: a first name the CRM could not find is a gap you fill in by hand.

### 6.6 Cancel

- **Where:** the New email window, at the bottom right.
- **Action:** Click Cancel.
- **You should see:** the message *Discard this email? It stays saved as a draft unless you discard it.* with the buttons Discard draft and Keep writing.
- **If not:** if the window simply closes, go on to section 7: nothing was sent.
- **What it does:** asks before throwing the email away.

### 6.7 Discard the draft

- **Where:** the New email window, the message *Discard this email? It stays saved as a draft unless you discard it.*
- **Action:** Click Discard draft.
- **You should see:** the window closes, and nothing was sent.
- **If not:** stop and ask for help with I need help.
- **What it does:** this was a look only.

**Checkpoint:** type whether the list offered your Practice template.

## 7. Discard your practice draft

### 7.1 Go back to the Email templates tab

- **Where:** the private window, its row of tabs.
- **Action:** Click the tab Email templates, the tab you opened in step 1.1.
- **You should see:** your draft's page.
- **If not:** click Back to the list, then click your draft in the grid. Drafts of new templates come first.
- **What it does:** a draft is discarded on its own page.

### 7.2 Open Discard the draft

- **Where:** your draft's page, at the top right.
- **Action:** Click Other actions ▾, then click Discard the draft.
- **You should see:** a pop-up asking *Discard the draft of* your template's name, saying that everything written in it is lost and cannot be undone.
- **If not:** stop and ask for help with I need help.
- **What it does:** a template that was never released is only a draft, so discarding it leaves nothing behind. Delete, in the same menu, is for a template in use.

### 7.3 Confirm

- **Where:** the Discard pop-up.
- **Action:** Click Discard the draft.
- **You should see:** the button reads *Discarded ✓* for two seconds, then the pop-up closes. The grid is shown again, and your draft is no longer listed.
- **If not:** if a red message appears in the pop-up, copy its words into I need help.
- **What it does:** removes your draft and its comments.

### 7.4 Open EventReminder

- **Where:** the Email templates tab, the grid.
- **Action:** Click EventReminder.
- **You should see:** the EventReminder page, its name greyed, with the mark Found by name.
- **If not:** stop and ask for help with I need help.
- **What it does:** EventReminder is the reminder every registrant receives before an event.

### 7.5 Try to delete it

- **Where:** the EventReminder page, at the top right.
- **Action:** Click Other actions ▾, then click Delete.
- **You should see:** a pop-up titled *“EventReminder” cannot be deleted*, saying event emails find this template by its name, that deleting it would stop those emails, and that you may change its subject and body instead. It has only a Close button.
- **If not:** if the pop-up offers Delete the template, click Cancel and stop and ask for help with I need help.
- **What it does:** a template found by its name is protected from deletion, because the emails that use it would stop.

### 7.6 Close the pop-up

- **Where:** the pop-up.
- **Action:** Click Close.
- **You should see:** the EventReminder page again, unchanged.
- **If not:** stop and ask for help with I need help.
- **What it does:** leaves EventReminder as it was. You may close the private window: the course is done.

**Checkpoint:** type the one kind of template in which [[eventName]]-style placeholders work.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 3.0 | 01-01-27 12:59 | Claude (Claude Code, helper 179-review-email-templates) | Templates are now reviewed before they are used. You save a draft, preview it, send it for review, see why you cannot approve it yourself, comment on it and discard it. Sections 4 to 7 are new or changed, so please take the course again. |
| 2.2 | 01-01-27 12:58 | Claude (Claude Code, helper 179-review-email-templates) | Wording only: two placeholders, [[orgName]] and [[orgAbbr]], now work in every template, and the rule on the page (step 2.5) says so. |
| 2.1 | 12-14-26 02:20 | Claude (Claude Code) | The grid follows the grid standard: the line *Showing the event emails only* and its button are a filter, Template set, so steps 1.2 to 1.4 name the toolbar, Filter and Show everything. No step was added, removed or renumbered. |
| 2.0 | 12-13-26 20:30 | Claude (Claude Code) | The course follows the screens again: there are nine event emails, with EventCancelled first; the Email templates page opens in the same tab; a refused save is a pop-up you close (new step 3.9); a success shows on the button you pressed; the subject now comes before the category, as on the screen. Section 5 warns never to click Send. A significant revision, because steps 3.3 to 3.11 were renumbered. |
| 1.1 | 12-09-26 01:36 | Claude (Claude Code) | Wording only: a placeholder the CRM cannot fill is left blank, and the email window's notice names it (v0.422.2). |
| 1.0 | 12-09-26 00:24 | Claude (Claude Code) | The course now stays inside the application: you open, write, preview and delete templates on the new Email templates page, opened from Event Administration, and never sign in to the CRM. New steps show the double-curly-bracket refusal, Preview, and why an event template cannot be deleted. |
| 0.1 | 12-07-26 22:47 | Claude (Claude Code) | First draft, for the trainer's rehearsal: finding templates, reading a real one, writing, filling in and deleting a practice template. |
