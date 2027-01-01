# 156 and 157 — Putting the four courses in service

Last Updated: 01-01-27 17:10 · Revision 0.2 — change log at the end.

The three Marketing courses and the Submission Admin course are drafts (0.1) in `training/marketing-leads-course/`, `training/marketing-email-campaign-course/`, `training/marketing-event-seats-course/` and `training/submission-admin-course/`. This page holds what must be true before they are walked, what Doug types, and the tester's list.

## 1. After Monday's chapter release, not in it

Recommended: **after**. Monday imports ten courses into the production central system, and a course held there can then be changed only in its editor. These four have not been walked once, so their first corrections are still to come. Kept out, they are corrected here as files, and a later run of the same import takes only them. They also teach a page that no chapter has: the Practice Mailbox exists only on the Association's system. The cost: no chapter sees them on the central system until that later import. Nobody can use them sooner anyway.

If they were released first, Monday's run sheet would read 14 courses and not 10.

## 2. The order

1. Release this branch to `main`, after Monday. The setting *Training mail domain* may go first: it is alone on the branch `feat/156-existing-mailbox`. The Association serves courses from the release, because *Training courses — from the central system* is off there since 12-22-26.
2. The runbook `prds/156-practice-mailbox-runbook.html`, from its step 5.8. It buys nothing: the mail goes to Tess Tester's mailbox.
3. The runbook `prds/157-training-mail-filter-runbook.html`.
4. The reply template, section 4 below.
5. *Training sign-ins*, section 3 below.
6. The tester's list, section 5 below. Corrections go into the files here.
7. Doug reads the four courses. At 1.0 they come due for the Marketing Admin Team.
8. The import into the central systems.

**No clean night is needed for them.** The ten contacts and *Spring Pricing Workshop* of 156 point 2 are not used any more: each trainee signs three invented people up for the newsletter, and so has a list and recipients of their own. What the courses take from the clean copy is there after the night of 01-01-27: Brightline Bakehouse, Cuyahoga Small Business Alliance, and *Hiring Your First Employee* four weeks ahead.

## 3. What Doug types: three training sign-ins

The setting *Training sign-ins* holds every role's password, so a session never sees or types it. Each line below adds one role and keeps the others. It asks for the password and does not show it.

1. On your desktop computer (host name doug-System-Product-Name), press Ctrl+Alt+T to open a terminal. Paste this line and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

2. Paste this line and press Enter. You should see a prompt inside the Association's application, within a minute.

```
doctl --context bma apps console 1944c6a4-ac65-4982-bad1-d3f637d91fb5 web
```

3. At that prompt, paste this line and press Enter.

```
cd /app
```

4. Paste this line and press Enter. Type Mark Marketing's training password. You should see *Written and read back*, with *Marketing* among the roles.

```
PYTHONPATH=/app .venv/bin/python scripts/add_training_signin.py --role "Marketing" --username mark.marketing@bma.test --apply
```

5. Paste this line and press Enter. Type Mark Marketing's training password again. You should see *Submission Admin* among the roles.

```
PYTHONPATH=/app .venv/bin/python scripts/add_training_signin.py --role "Submission Admin" --username mark.marketing@bma.test --apply
```

6. Paste this line and press Enter. Type Partner Manager's training password. You should see *Partner Management* among the roles.

```
PYTHONPATH=/app .venv/bin/python scripts/add_training_signin.py --role "Partner Management" --username partner.manager@bma.test --apply
```

7. Paste this line and press Enter to leave.

```
exit
```

If a step shows something else, stop and send Claude what you see. It never holds a password. This changes one setting. To undo a role, tell Claude which one.

## 4. The reply template InfoRequestReply

It does not exist on the Association's CRM (read 12-22-26), so *Email the submitter* opens an empty message there. `scripts/seed_info_request_reply.py` creates it, once, and never changes one that exists. It has been run nowhere. Its words are a draft for Doug:

> **Subject:** Thank you for your question
>
> Hello Riley,
>
> Thank you for getting in touch with us.
>
> We offer free, confidential mentoring to small business owners and nonprofit leaders. Our mentors are experienced business people who give their time. To ask for one, fill in the form Request a Mentor on our website, and we will look for a good match.
>
> We also run free workshops and webinars. They are listed on our website, where you can save a seat.
>
> If you asked about something else, or want to tell us more, reply to this email. One of us reads every answer.

There is no sign-off, because the message goes out in the chapter's name. The first line takes the person's first name from the CRM.

Dry run, then the same line with `--apply`, after Doug's yes to the words and to the change:

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/seed_info_request_reply.py
```

To undo it: delete the template in the application's email template editor, or in the CRM. The nightly reset keeps it.

## 5. The tester's list

Walk the courses in this order, on one day, with initials no trainee uses, such as QT. Walk as the training person, never as an administrator. The labels in every step were read in the code; no step has been walked on a screen. The steps named here hold something the code cannot show.

### First, for all four

- The release is live and sections 2 to 5 of the order above are done.
- **Practice Mailbox** opens, and a test email has arrived in it.
- An email to Tess Tester herself does not show there. Give it a subject no course uses: one in a practice conversation hides all of that conversation.
- Tess Tester is not signed up for the newsletter and is on no campaign's list.
- Mark Marketing signs in without the page of terms (the acceptances of topic 177).
- System Settings, read only. On: *Marketing Management*, *Lead qualification ladder*, *Import templates*, *Campaign lists*, *Campaign list screens*, *Campaigns send to lists only*, *Campaign list copies*, *Campaign list query*, *Campaign emails*, *Campaign calls*, *Promote this event*, and the newsletter form (`newsletter_form`).
- *Personal outreach to leads* was off on 12-22-26. Doug asked for it on 12-22-26 (156, point 5). It sends from a person's own chapter mailbox, and a training person has none. Without it, steps 6.4 and 6.5 of the leads course show only a message.

### 1. Marketing — finding and qualifying leads

Needs: the lead source *Entered by hand* (there since 01-01-27), and Brightline Bakehouse with the ZIP code 44113.

- 1.2: whether the browser saves the file or shows it.
- 1.3: whether the spreadsheet program changes xx in the web addresses too.
- 1.6: how long the preview takes, and whether Brightline is the one duplicate.
- 1.8: 5 leads deleted, 0 left.
- 4.4: that Brightline comes free of *Duplicate*.
- 6.3: that the list of people holds *Mark Marketing (me)*.
- 6.4 and 6.5: what shows, with the switch as it is that day.

### 2. Marketing — running an email campaign

Needs: the newsletter form, the Practice Mailbox, a connected Constant Contact account, *Hiring Your First Employee* open for registration.

- 1.4: how long a sign-up takes to become a contact.
- 2.3 to 2.6: the names of the three fields, and the count of 3. **Most likely to need a correction:** the field about marketing email has the name the CRM gives it.
- 2.10: that 2 people are left.
- 4.1: whether sign-off reaches Constant Contact. It adds two invented people and one list to the connected account. Whether that account still works past its trial is not known.
- 4.2: the words of the pop-up.
- 5.5: how long the email takes.
- 5.7 to 5.9: that the click lands on the workshops page, that its title opens the workshop, and that the form registers Morgan.
- 5.10 and 5.11: *Responded* 1, and the counts on the link.
- 6.1 and 6.2: the tab *Results* and the Analytics page *Campaigns*.

### 3. Marketing — filling the seats at an event

Needs: what course 2 needs, and the sign-in *Partner Management*. Use the same initials, on the same day or a later one.

- 1.4: whether 6:00 PM can be picked as written.
- 1.5: whether **Sponsorship** shows before the first save.
- 1.7: which channels are ticked at first, and the names of the two lists.
- 2.2: that Mark Marketing may name a partner. That role cannot edit partners, so the application makes the tie.
- 3.8: that the link opens the event's own page at once.
- 4.2: how long a new event takes to show on the public page.
- 5.1: whether a second press is asked for, and that the event counts as past.
- 5.3: 1 attended in each of the two rows.
- 6.1 to 6.3: the partner's tab *Campaigns*.

### 4. Submission Admin — answering the chapter's front door

Needs: the filter of topic 157, the reply template, and the shared mailbox read every five minutes.

- 1.3: what the queue holds in the morning. Emails of the last two days may be taken in again after the reset. If so, tell the coordinator.
- 2.6: **the one that matters most.** The email's sender must read *Riley Asker* with the initials, at Riley's own address, and not *Tess Tester* or her address.
- 3.2: the words of the question after **Approve**.
- 4.2: the ready-made answer, with *Riley* in its first line.
- 4.6 and 4.7: *Reply owed*, then *Waiting on them*.
- 5.4: that the closed request opens again.
- 6.3: *Held-Duplicate* and its reason.
- 6.8: *Held-Company*. It needs Brightline Bakehouse to have a website on file.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 01-01-27 17:10 | Claude (Claude Code, helper 156-marketing-courses) | The practice mail goes to Tess Tester's mailbox, so nothing is bought (Doug, 01-01-27). Two checks for the tester. |
| 0.1 | 01-01-27 13:30 | Claude (Claude Code, helper 156-practice-mailbox) | First version. |
