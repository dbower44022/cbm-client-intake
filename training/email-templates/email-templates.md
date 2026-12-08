# Writing email templates

Last Updated: 12-07-26 22:47 · Revision 0.1

An email template is a ready-written email kept in the CRM. The {{org}} applications use templates in two ways. Some screens let you **pick a template from a list** when you write an email: the email windows of Client, Partner and Funder Management, the quick email of Client and Mentor Administration, Submission Admin, the directory and a lead's outreach. Other features **look a template up by its exact name** and send it themselves: the eight event emails, the mentor assignment notice and the reply to an information request.

A template can hold **placeholders**: words in brackets that are replaced by real values when the email is made. There are two kinds, and they are not interchangeable:

- **The CRM's placeholders**, written in one pair of curly brackets, such as `{Person.firstName}` or `{User.name}`. The CRM fills them, in every template, from the records the screen hands it.
- **The application's placeholders**, written in two pairs of square brackets, such as `[[eventName]]` or `[[joinBlock]]`. The application fills them, and **only in the eight event templates**.

**Never write a placeholder in double curly brackets**, such as `{{eventName}}`. The CRM treats double curly brackets as its own instructions and deletes any name it does not know, so the email goes out with a gap where the value should be.

In this course you will read a real template, write one of your own from scratch, see it filled in, and delete it again.

## Before you start

- **Keep this course page in a normal browser window, and do every exercise in a private window** (in Chrome, Ctrl+Shift+N). The training system and this page are the same site, and a browser holds one sign-in per site for its normal windows.
- You work as the Marketing Admin training sign-in: {{signin:Marketing Admin}}. It is the same username and password for the CRM and for the applications.
- **Email templates are never removed when the training system is reset.** Everything you create stays until somebody deletes it, so section 5 deletes your practice template. Put your initials in its name so it is plainly yours.
- **Do not change the eight templates whose names start with Event.** They are the real event emails of the training system. Section 2 only reads one.

## 1. Find the templates in the CRM

### 1.1 Open a private window

- **Where:** your browser, the normal window showing this course.
- **Action:** Press Ctrl+Shift+N.
- **You should see:** a new private window (dark in Chrome).
- **If not:** stop and ask for help with I need help.
- **What it does:** keeps the exercise sign-in apart from this course page.

### 1.2 Open the CRM's email templates

- **Where:** the private window, its address bar.
- **Action:** Paste the address below and press Enter.

```
{{training_crm_url}}/#EmailTemplate
```

- **You should see:** the CRM's sign-in page, with boxes Username and Password and a button Log in.
- **If not:** stop and ask for help with I need help.
- **What it does:** goes straight to the list of email templates once you sign in.

### 1.3 Sign in to the CRM

- **Where:** the CRM's sign-in page.
- **Action:** Type the Marketing Admin username and password shown under *Before you start*, then click Log in.
- **You should see:** a list headed Email Templates.
- **If not:** stop and ask for help with I need help.
- **What it does:** signs you in as a member of the Marketing Admin Team, who may create and edit templates.

### 1.4 Read the list

- **Where:** the Email Templates list.
- **Action:** Read the names in the list.
- **You should see:** among others, eight names starting with Event: EventConfirmation, EventMentorCTA, EventNoShow, EventRecordingAvailable, EventReminder, EventSeatOffered, EventSurvey and EventWaitlisted.
- **If not:** stop and ask for help with I need help.
- **What it does:** these eight are looked up by their exact names. Renaming one, or misspelling the name of a new one, means that email is never sent: the application refuses rather than invent the words. The same is true of MentorAssignmentNotice and InfoRequestReply.

**Checkpoint:** type how many templates in the list have names starting with Event.

## 2. Read a real template

### 2.1 Open EventConfirmation

- **Where:** the Email Templates list.
- **Action:** Click EventConfirmation.
- **You should see:** the template's page, with Name, Status, Category, Subject, Placeholders, Body and, on the right, a panel Info listing *Available placeholders*.
- **If not:** stop and ask for help with I need help.
- **What it does:** opens the confirmation every registrant receives. Read it only: do not click Edit.

### 2.2 Read the subject

- **Where:** the EventConfirmation page, the field Subject.
- **Action:** Read the subject.
- **You should see:** You're registered: [[eventName]]
- **If not:** stop and ask for help with I need help.
- **What it does:** shows an application placeholder. The application replaces [[eventName]] with the event's title after the CRM has made the email. Written {{eventName}}, it would arrive blank.

### 2.3 Read the body

- **Where:** the EventConfirmation page, the field Body.
- **Action:** Read the body from top to bottom.
- **You should see:** Hello [[firstName]], the event's name, When: [[when]], Where: [[where]], a line [[joinBlock]], a link to [[eventUrl]], a Cancel your registration link and a sign-off with [[orgName]].
- **If not:** stop and ask for help with I need help.
- **What it does:** shows every application placeholder the event emails can use: [[firstName]], [[lastName]], [[eventName]], [[when]], [[where]], [[joinUrl]], [[joinBlock]] (a ready Join online line, empty when there is no link), [[cancelUrl]], [[eventUrl]], [[recordingUrl]], [[orgName]] and [[orgAbbr]]. They work in these eight templates and nowhere else.

### 2.4 Read the available placeholders

- **Where:** the EventConfirmation page, the panel Info on the right.
- **Action:** Read the list under *Available placeholders*.
- **You should see:** CRM placeholders in one pair of curly brackets, such as {Person.firstName} and {User.name}.
- **If not:** stop and ask for help with I need help.
- **What it does:** shows the CRM's own placeholders. {Person.…} is whoever the email is addressed to, {User.…} is the person sending it, and {Parent.…} is the record the email is written from. Which records are handed over depends on the screen; a placeholder the screen cannot fill stays in the email as it is written, and the email window warns you before sending.

**Checkpoint:** type the placeholder you read in the subject of EventConfirmation.

## 3. Write a template from scratch

### 3.1 Start a new template

- **Where:** the CRM, at the top of the Email Templates list (click Email Templates in the page's path, or press the browser's Back button until the list shows).
- **Action:** Click Create Email Template.
- **You should see:** an empty form with Name, Status, Category, One-off, Subject, Placeholders, Body, Attachments and HTML.
- **If not:** stop and ask for help with I need help.
- **What it does:** starts your practice template.

### 3.2 Name it

- **Where:** the new template's form, the box Name.
- **Action:** Type the name below, with your own initials in place of XX.

```
Practice XX welcome
```

- **You should see:** the name in the box, with your initials.
- **If not:** stop and ask for help with I need help.
- **What it does:** a name is how people find a template in the lists. Your initials mark it as yours, so section 5 deletes the right one.

### 3.3 Leave Category empty

- **Where:** the new template's form, the field Category.
- **Action:** Leave it empty.
- **You should see:** Category with nothing chosen.
- **If not:** clear it, or stop and ask for help with I need help.
- **What it does:** a category decides which email windows list the template. Engagement lists it only in Client Management, Partner only in Partner Management, Sponsor only in Funder Management, and Marketing first in a lead's outreach. Empty, or any other category, lists it everywhere, which is what this practice needs.

### 3.4 Write the subject

- **Where:** the new template's form, the box Subject.
- **Action:** Paste the text below.

```
Welcome, {Person.firstName}
```

- **You should see:** the subject in the box, with the placeholder in one pair of curly brackets.
- **If not:** stop and ask for help with I need help.
- **What it does:** {Person.firstName} is the first name of whoever the email is addressed to, filled in by the CRM.

### 3.5 Write the body

- **Where:** the new template's form, the box Body.
- **Action:** Click into the box and paste the text below.

```
Dear {Person.firstName}, thank you for your interest in our workshops. I am {User.name}, and I will be your contact for the next steps. Our next session is listed on our website.
```

- **You should see:** the text in the box.
- **If not:** stop and ask for help with I need help.
- **What it does:** {User.name} is the name of the person sending the email. There is no sign-off on purpose: each sender's own signature is added below the template when the email is written, so a sign-off in the template would appear twice.

### 3.6 Make one phrase bold

- **Where:** the box Body.
- **Action:** Double-click the word workshops, then press Ctrl+B.
- **You should see:** workshops in bold.
- **If not:** stop and ask for help with I need help.
- **What it does:** bold, italic, lists, headings and links are kept when the email is made. Fonts, sizes and colours are removed, so every email reads in the same type whatever was pasted in.

### 3.7 Check the assigned user

- **Where:** the new template's form, the panel on the right, the field Assigned User.
- **Action:** Read the field; if it is empty, choose Mark Marketing.
- **You should see:** Assigned User reads Mark Marketing.
- **If not:** stop and ask for help with I need help.
- **What it does:** a template assigned to you is one you may delete. Section 5 depends on it.

### 3.8 Save

- **Where:** the new template's form, at the top.
- **Action:** Click Save.
- **You should see:** the template's page, with your name, the subject and the body you wrote.
- **If not:** stop and ask for help with I need help.
- **What it does:** stores the template in the CRM, where every email window can now list it.

**Checkpoint:** type the name of the template you saved.

## 4. See it filled in

### 4.1 Open Submission Admin

- **Where:** the private window.
- **Action:** Press Ctrl+T, paste the address below into the new tab's address bar and press Enter.

```
{{training_url}}/ops/
```

- **You should see:** Submission Admin, signed in as Mark Marketing, with a list of submissions. If a sign-in page appears instead, sign in with the same Marketing Admin username and password.
- **If not:** stop and ask for help with I need help.
- **What it does:** Submission Admin's quick email lists every template, so it shows yours.

### 4.2 Open a submission

- **Where:** Submission Admin, the list of submissions.
- **Action:** Click any submission in the list.
- **You should see:** the submission's details, including a line Email with an address.
- **If not:** stop and ask for help with I need help.
- **What it does:** gives you an address to write to. Nothing is sent in this section.

### 4.3 Start an email

- **Where:** the submission's details, the line Email.
- **Action:** Click the email address.
- **You should see:** a window New email, with To filled in and a box Template reading Search templates….
- **If not:** stop and ask for help with I need help.
- **What it does:** opens the quick email the staff use.

### 4.4 Choose your template

- **Where:** the New email window, the box Template.
- **Action:** Type your initials, then click your Practice template in the list.
- **You should see:** the subject and message filled in from your template. If the address belongs to someone the CRM knows, their first name replaces {Person.firstName}; if not, the placeholder stays as written and a notice says some placeholders couldn't be filled.
- **If not:** stop and ask for help with I need help.
- **What it does:** shows the CRM filling your placeholders, and what a placeholder it cannot fill looks like.

### 4.5 Close without sending

- **Where:** the New email window.
- **Action:** Click Close, and if it asks about the draft, click Discard draft.
- **You should see:** the window closes and nothing was sent.
- **If not:** stop and ask for help with I need help.
- **What it does:** this was a look only.

**Checkpoint:** type what the subject read after you chose your template.

## 5. Delete your practice template

### 5.1 Go back to the CRM

- **Where:** the private window.
- **Action:** Click the tab holding the CRM, the one showing your Practice template.
- **You should see:** your Practice template's page.
- **If not:** stop and ask for help with I need help.
- **What it does:** the template is deleted where it was made.

### 5.2 Remove it

- **Where:** your Practice template's page, beside the button Edit.
- **Action:** Open the menu beside Edit and click Remove.
- **You should see:** a question asking whether to remove the record.
- **If not:** stop and ask for help with I need help.
- **What it does:** templates are never removed when the training system is reset, so a practice template left behind stays for every later trainee.

### 5.3 Confirm

- **Where:** the question.
- **Action:** Click Remove.
- **You should see:** the Email Templates list, without your Practice template.
- **If not:** stop and ask for help with I need help.
- **What it does:** deletes your practice template.

### 5.4 Close the private window

- **Where:** the private window.
- **Action:** Press Ctrl+Shift+W.
- **You should see:** the private window closes and this course page is still open.
- **If not:** close it with the window's own close button.
- **What it does:** ends the exercise sign-in.

**Checkpoint:** type the one kind of template in which [[eventName]]-style placeholders work.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-07-26 22:47 | Claude (Claude Code) | First draft, for the trainer's rehearsal: finding templates, reading a real one, writing, filling in and deleting a practice template. |
