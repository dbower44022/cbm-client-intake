# 156 — The practice mailbox page

Last Updated: 01-01-27 12:56 · Revision 0.1 — change log at the end.

Doug's ruling 156.7 (01-01-27): trainees read and answer the practice mail on a page inside the application, with the training sign-in they already have. Nobody shares a Google password. The page is `/practicemail/`, title **Practice Mailbox**.

## What a trainee does in each course

**Finding and qualifying leads.** Nothing. Its practice addresses are on `bma.test`, which receives no mail.

**Running an email campaign, section 4.** Trainees do not sign in to Constant Contact (156.5), so their own campaign's email is never sent. They stand in for it:

1. Open **Practice Mailbox** and choose their initials, once.
2. Press **Write**. From: their Riley. To: one of the ten contacts' addresses. Subject and message from the course, with their campaign's tracked link pasted in. Send.
3. In **Show mail of**, choose that contact. Open the email, as the contact would.
4. Click the link. The workshops page opens in a new tab, and the click counts for the campaign.
5. Register the contact. The confirmation email shows under the same contact.

**Filling the seats at an event, section 3.** The same five steps with the event's link.

**Submission Admin.**

1. Step 2.1: submit the form as Riley, at the address the page shows for their initials.
2. Step 2.2: **Write**, from Riley, to the chapter's shared mailbox, which is already filled in.
3. Steps 4.3 and 5.3: choose Riley in **Show mail of**, open the chapter's reply, press **Reply**, type, send.

## So the page must

- Know the trainee's practice people: a fixed list (Riley Asker, Morgan Baker, Walk Up) and two initials, each chosen from a list and never typed. Initials J and S make `riley.js@` the training domain. They are remembered in that browser.
- List the mail of one practice person, by the address it was sent to, with a search. Mail to the ten contacts is found the same way.
- Show each email as its reader sees it, cleaned, with every link opening in a new tab.
- Send a new message, and reply on the same conversation.

## And need not

Attachments, copies, folders, read marks, formatting, drafts, templates, a grid, a setting for the list of people, or a database table. Nothing is stored: the mailbox is the record.

## The rules it holds to

| Rule | How |
|---|---|
| Only on a training system | `PRACTICE_MAIL` (off), `PRACTICE_MAILBOX` (empty), and the existing *Sandbox address domain*, which only a training system has. One missing: 404, and no menu names the page. |
| One mailbox | Every read and send uses the address in the setting. It is refused, in words, when it is the shared mailbox, on the chapter's own mail domain, or a mentor profile's chapter email; and when Google says the mailbox opened is another one. When the check cannot be made, nothing is read. |
| The training domain | It is the domain of that address, so it cannot be set wrongly by itself. |
| Who | Any signed-in member. |
| Who mail may go to | One address: the shared mailbox, an address at exactly the training domain, or the writer of the email being answered. The server decides; a typed outside address is refused in words. |
| Who may be written as | The fixed people with two initials; on a reply, also the practice address that email was sent to. |
| The mailbox's own mail | Mail to the mailbox's own address, such as Google's security notices, is never shown. |
| Seven days | Older mail is not listed and not opened. |

## Two things Google decides

**The From address.** Google replaces a From address that is not a registered "Send mail as" address of the mailbox with the mailbox's own ([forum reports](https://community.latenode.com/t/how-to-set-a-custom-sender-address-using-the-gmail-api-with-a-delegated-service-account-in-python/22083); Google's pages do not state it). Registering one for each person and pair of initials is not possible. So a message goes out as "Riley Asker JS", from the practice mailbox, with **Reply-To** `riley.js@`. Submission Admin reads the Reply-To as the sender **only** when the message comes from the practice mailbox. Without that, every trainee's email would become one and the same contact. Cost: one rule in `ops/`, and Gmail itself still shows the mailbox's address.

**The bin.** Moving mail to the bin needs the permission `gmail.modify`, which would reach every mailbox of the Association. It is not granted, and is not assumed. The page hides mail after 7 days instead, which is all a trainee can see. The messages stay in Google, a few kilobytes each. To empty the mailbox for real, either grant the permission or delete by hand once a year.

## Limits to know

- Two trainees with the same initials share a person. The course must tell a class to choose different ones.
- The email course's stand-in carries the campaign's link, not the contact's own code, so the form does not fill in the name.
- The newest 500 messages of the 7 days are read. The page says so when there are more.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 01-01-27 12:56 | Claude (Claude Code, helper 156-practice-mailbox) | First version, and what was built. |
