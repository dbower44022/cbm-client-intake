# Writing email templates

Last Updated: 01-01-27 12:58 · Revision 2.2

An email template is a ready-written email kept in the CRM. The {{org}} applications use templates in two ways. Some screens let you **pick a template from a list** when you write an email: the email windows of Client, Partner and Funder Management, the quick email of Client and Mentor Administration, Submission Admin, the directory and a lead's outreach. Other features **look a template up by its exact name** and send it themselves: the nine event emails, the mentor assignment notice and the reply to an information request.

You write, change and delete templates in the applications, on the **Email templates** page. Event Administration, Marketing Management and Submission Admin each have an *Email templates* button that opens it, and the staff email windows have a *Manage templates* button.

A template can hold **placeholders**: words in brackets that are replaced by real values when the email is made. There are two kinds, and they are not interchangeable:

- **The CRM's placeholders**, written in one pair of curly brackets, such as `{Person.firstName}` or `{User.name}`. The CRM fills them, in every template, from the records the screen hands it.
- **The application's placeholders**, written in two pairs of square brackets, such as `[[eventName]]` or `[[joinBlock]]`. The application fills them. Two work in every template: `[[orgName]]`, the chapter's name, and `[[orgAbbr]]`, its short form. The others work **only in the nine event templates**.

**Never write a placeholder in double curly brackets**, such as `{{eventName}}`. The CRM treats double curly brackets as its own instructions and deletes any name it does not know, so the email would go out with a gap where the value should be. The Email templates page refuses to save one.

In this course you will read a real template, write one of your own from scratch, see it filled in, use it in an email window, and delete it again. Everything happens in the applications.

## Before you start

- **You are signed in as the Marketing Admin training sign-in, Mark Marketing, in a private window.** This course page and every exercise use that one sign-in, so everything stays in this one private window, each screen in its own tab. If the name at the top of the applications is not Mark Marketing, stop and ask for help with I need help.
- If a page asks you to sign in again, use the Marketing Admin training sign-in: {{signin:Marketing Admin}}
- **Email templates are never removed when the training system is reset.** Everything you create stays until somebody deletes it, so section 6 deletes your practice template. Put the initials of your own name in its name, not Mark Marketing's, so it is plainly yours.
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
- **What it does:** these nine are looked up by their exact names. Renaming one would mean that email is never sent, so the page marks them Found by name and will not rename or delete them. The same is true of MentorAssignmentNotice and the reply to an information request.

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
- **You should see:** the template's page, headed EventConfirmation with the mark Found by name, the buttons Save, Preview and Other actions ▾ on the right, the fields Name, Subject, Category and Attachments on the left, and Body on the right.
- **If not:** stop and ask for help with I need help.
- **What it does:** opens the confirmation every registrant receives. Read it only: change nothing and do not click Save.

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
- **What it does:** a name is how people find a template in the lists. Your initials mark it as yours, so section 6 deletes the right one. Two templates may not share a name: if the page says the name is taken when you save, add a number after your initials.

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
- **Action:** Click Save.
- **You should see:** a pop-up titled Message, with a Close button: *This template cannot be saved yet:* and *{{eventName}} — the CRM erases double curly brackets when it fills a template. Write it [[eventName]].* Nothing is saved.
- **If not:** if the Save button reads *Created ✓*, stop and ask for help with I need help.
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

### 3.11 Save

- **Where:** the New template page, at the top right.
- **Action:** Click Save.
- **You should see:** the Save button reads *Created ✓* for two seconds, and the heading changes to your template's name.
- **If not:** if the Message pop-up appears again, copy its words into I need help, then click Close.
- **What it does:** stores the template in the CRM, where every email window can now list it. The template is assigned to you, which is what lets you delete it in section 6.

**Checkpoint:** type the name of the template you saved.

## 4. Preview it

### 4.1 Open Preview

- **Where:** your template's page, at the top right.
- **Action:** Click Preview.
- **You should see:** a pop-up titled Preview with your template's name, the words *Choose a contact*, and a box reading *Type two letters of a contact's name*.
- **If not:** if a pop-up says *Save the template first*, go back to step 3.11.
- **What it does:** Preview fills the template as it is saved, exactly as an email window would.

### 4.2 Find the contact

- **Where:** the Preview pop-up, the contact box.
- **Action:** Type the name below.

```
Whitcomb
```

- **You should see:** Dana Whitcomb — Brightline Bakehouse, with the contact's email address, listed under the box.
- **If not:** stop and ask for help with I need help.
- **What it does:** Dana Whitcomb is a contact of the training system, so the CRM knows the contact's first name.

### 4.3 Fill the template

- **Where:** the Preview pop-up, the list under the contact box.
- **Action:** Click Dana Whitcomb — Brightline Bakehouse.
- **You should see:** *For Dana Whitcomb*, *Subject: Welcome, Dana*, and a box reading *Dear Dana, thank you for your interest in our workshops. I am Mark Marketing, and I will be your contact for the next steps.* with workshops in bold.
- **If not:** if a line says *Not filled for this contact:*, copy its words into I need help.
- **What it does:** shows the CRM filling both placeholders: {Person.firstName} from the contact, {User.name} from you, the sender.

### 4.4 Close the preview

- **Where:** the Preview pop-up.
- **Action:** Click Close.
- **You should see:** your template's page again.
- **If not:** stop and ask for help with I need help.
- **What it does:** a preview sends nothing.

**Checkpoint:** type what the subject read in the preview.

## 5. Use it in an email window

### 5.1 Open Submission Admin

- **Where:** the private window.
- **Action:** Press Ctrl+T, paste the address below into the new tab's address bar and press Enter.

```
{{training_url}}/ops/
```

- **You should see:** Submission Admin, signed in as Mark Marketing, with a list of submissions.
- **If not:** stop and ask for help with I need help.
- **What it does:** Submission Admin's quick email lists every template, so it shows yours.

### 5.2 Open a submission

- **Where:** Submission Admin, the list of submissions.
- **Action:** Click the name of one submission in the list. Do not click Approve or Discard ▾ beside it.
- **You should see:** the submission's details, including a line Email with an address.
- **If not:** stop and ask for help with I need help.
- **What it does:** gives you an address to write to. **The address may belong to a real person outside the training system, so never click Send in this section.** Nothing is sent: you look at the email window, then discard the draft.

### 5.3 Start an email

- **Where:** the submission's details, the line Email.
- **Action:** Click the email address.
- **You should see:** a window New email, with To filled in, a box Template reading *Search templates…*, and a button Manage templates under it.
- **If not:** if your computer's own mail program opens instead, close it and stop and ask for help with I need help.
- **What it does:** opens the quick email the staff use. Manage templates opens the Email templates page from here too. Do not click Send.

### 5.4 Choose your template

- **Where:** the New email window, the box Template.
- **Action:** Type your initials, then click your Practice template in the list.
- **You should see:** the subject and message filled in from your template, with I am Mark Marketing in the message. If the address belongs to someone the CRM knows, their first name replaces {Person.firstName}. If not, the CRM leaves a blank in its place: the subject reads *Welcome,*, the message starts *Dear ,*, and a notice under the Template box says *Some placeholders couldn't be filled: {Person.firstName} — review the draft before sending.*
- **If not:** stop and ask for help with I need help.
- **What it does:** shows your template in use. Do not click Send. It also shows why you read a draft before sending: a first name the CRM could not find is a gap you fill in by hand.

### 5.5 Cancel

- **Where:** the New email window, at the bottom right.
- **Action:** Click Cancel.
- **You should see:** the message *Discard this email? It stays saved as a draft unless you discard it.* with the buttons Discard draft and Keep writing.
- **If not:** if the window simply closes, go on to section 6: nothing was sent.
- **What it does:** asks before throwing the email away.

### 5.6 Discard the draft

- **Where:** the New email window, the message *Discard this email? It stays saved as a draft unless you discard it.*
- **Action:** Click Discard draft.
- **You should see:** the window closes, and nothing was sent.
- **If not:** stop and ask for help with I need help.
- **What it does:** this was a look only.

**Checkpoint:** type what the subject read after you chose your template.

## 6. Delete your practice template

### 6.1 Go back to the Email templates tab

- **Where:** the private window, its row of tabs.
- **Action:** Click the tab Email templates, the tab you opened in step 1.1.
- **You should see:** your Practice template's page.
- **If not:** click Back to the list, then click your template in the grid.
- **What it does:** a template is deleted on its own page.

### 6.2 Open Delete

- **Where:** your template's page, at the top right.
- **Action:** Click Other actions ▾, then click Delete.
- **You should see:** a pop-up asking *Delete* with your template's name, saying it removes the template from the CRM for everyone and cannot be undone, with the buttons Delete the template and Cancel.
- **If not:** stop and ask for help with I need help.
- **What it does:** templates are never removed when the training system is reset, so a practice template left behind stays for every later trainee.

### 6.3 Confirm

- **Where:** the Delete pop-up.
- **Action:** Click Delete the template.
- **You should see:** the button reads *Deleted ✓* for two seconds, then the pop-up closes. The grid is shown again, and your template is no longer listed.
- **If not:** if a red message appears in the pop-up, copy its words into I need help.
- **What it does:** deletes your practice template.

### 6.4 Open EventReminder

- **Where:** the Email templates tab, the grid.
- **Action:** Click EventReminder.
- **You should see:** the EventReminder page, its name greyed, with the mark Found by name.
- **If not:** stop and ask for help with I need help.
- **What it does:** EventReminder is the reminder every registrant receives before an event.

### 6.5 Try to delete it

- **Where:** the EventReminder page, at the top right.
- **Action:** Click Other actions ▾, then click Delete.
- **You should see:** a pop-up titled *“EventReminder” cannot be deleted*, saying event emails find this template by its name, that deleting it would stop those emails, and that you may change its subject and body instead. It has only a Close button.
- **If not:** if the pop-up offers Delete the template, click Cancel and stop and ask for help with I need help.
- **What it does:** a template found by its name is protected from deletion, because the emails that use it would stop.

### 6.6 Close the pop-up

- **Where:** the pop-up.
- **Action:** Click Close.
- **You should see:** the EventReminder page again, unchanged.
- **If not:** stop and ask for help with I need help.
- **What it does:** leaves EventReminder as it was. You may close the private window: the course is done.

**Checkpoint:** type the one kind of template in which [[eventName]]-style placeholders work.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 2.2 | 01-01-27 12:58 | Claude (Claude Code, helper 179-review-email-templates) | Wording only: two placeholders, [[orgName]] and [[orgAbbr]], now work in every template, and the rule on the page (step 2.5) says so. |
| 2.1 | 12-14-26 02:20 | Claude (Claude Code) | The grid follows the grid standard: the line *Showing the event emails only* and its button are a filter, Template set, so steps 1.2 to 1.4 name the toolbar, Filter and Show everything. No step was added, removed or renumbered. |
| 2.0 | 12-13-26 20:30 | Claude (Claude Code) | The course follows the screens again: there are nine event emails, with EventCancelled first; the Email templates page opens in the same tab; a refused save is a pop-up you close (new step 3.9); a success shows on the button you pressed; the subject now comes before the category, as on the screen. Section 5 warns never to click Send. A significant revision, because steps 3.3 to 3.11 were renumbered. |
| 1.1 | 12-09-26 01:36 | Claude (Claude Code) | Wording only: a placeholder the CRM cannot fill is left blank, and the email window's notice names it (v0.422.2). |
| 1.0 | 12-09-26 00:24 | Claude (Claude Code) | The course now stays inside the application: you open, write, preview and delete templates on the new Email templates page, opened from Event Administration, and never sign in to the CRM. New steps show the double-curly-bracket refusal, Preview, and why an event template cannot be deleted. |
| 0.1 | 12-07-26 22:47 | Claude (Claude Code) | First draft, for the trainer's rehearsal: finding templates, reading a real one, writing, filling in and deleting a practice template. |
