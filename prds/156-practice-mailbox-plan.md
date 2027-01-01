# 156 — The practice mailbox page

Last Updated: 01-01-27 17:05 · Revision 0.3 — change log at the end.

Doug's ruling 156.7 (01-01-27): trainees read and answer the practice mail on a page inside the application, with the training sign-in they already have. Nobody shares a Google password. Doug, 01-01-27, when asked to buy a mailbox: "proceed with 156 without creating the pracitce mailboxes." So the mail goes to a mailbox the Association already has, Tess Tester's. The page is `/practicemail/`, title **Practice Mailbox**.

## What a trainee does in each course

**Finding and qualifying leads.** Nothing. Its practice addresses are on `bma.test`, which receives no mail.

**Running an email campaign, section 5.** Trainees do not sign in to Constant Contact (156.5), so their own campaign's email is never sent. They stand in for it:

1. Open **Practice Mailbox**, choose their initials once, and copy the addresses of Riley, Morgan and Walk from it. They sign the three up for the newsletter, which gives each trainee a list of their own.
2. Press **Write**. From: Riley. To: Morgan. Subject from the course, and the campaign's tracked link as the message. Send.
3. In **Show mail of**, choose Morgan. Open the email, as Morgan would.
4. Click the link. The workshops page opens in a new tab, and the click counts for the campaign.
5. Register Morgan for a workshop.

**Filling the seats at an event, section 3.** Steps 2 to 5 again, with the event's link.

**Submission Admin.**

1. Step 2.1: submit the form as Riley, at the address the page shows for their initials.
2. Step 2.2: **Write**, from Riley, to the chapter's shared mailbox, which is already filled in.
3. Steps 4.3 and 5.3: choose Riley in **Show mail of**, open the chapter's reply, press **Reply**, type, send.

## So the page must

- Know the trainee's practice people: a fixed list (Riley Asker, Morgan Baker, Walk Up) and two initials, each chosen from a list and never typed. Initials J and S make `riley.js@` the training domain. They are remembered in that browser. One button copies the chosen person's address, for the forms of the courses.
- List the mail of one practice person, by the address it was sent to, with a search. Mail to any other address at the training domain is found the same way.
- Show each email as its reader sees it, cleaned, with every link opening in a new tab.
- Send a new message, and reply on the same conversation.

## And need not

Attachments, copies, folders, read marks, formatting, drafts, templates, a grid, a setting for the list of people, or a database table. Nothing is stored: the mailbox is the record.

## The rules it holds to

| Rule | How |
|---|---|
| Only on a training system | `PRACTICE_MAIL` (off), `PRACTICE_MAILBOX` (empty), and the existing *Sandbox address domain*, which only a training system has. One missing: 404, and no menu names the page. |
| One mailbox | Every read and send uses the address in the setting. It is refused, in words, when it is the shared mailbox, on the chapter's own mail domain, or a mentor profile's chapter email (one exception, below); and when Google says the mailbox opened is another one. When the check cannot be made, nothing is read. |
| The training domain | `PRACTICE_MAIL_DOMAIN`, or while that is empty the domain of the mailbox. It must lie beneath the chapter's own mail domain or the mailbox's, and never be the chapter's own. |
| Who | Any signed-in member. |
| Who mail may go to | One address: the shared mailbox, an address at exactly the training domain, or the writer of the email being answered. The server decides; a typed outside address is refused in words. |
| Who may be written as | The fixed people with two initials; on a reply, also the practice address that email was sent to. |
| The mailbox's own mail | Mail to the mailbox's own address, such as Google's security notices, is never shown. |
| Seven days | Older mail is not listed and not opened. |

## A mailbox that is not the page's own

The Association's three settings: *Training mail domain* `training.mentorsassociation.org`, *Practice mailbox* `tess.tester@mentorsassociation.org`, *Practice mailbox page* On.

**Whose mailbox.** One member's mailbox is allowed: the testers' standing test member, who is no real person (ruling TR5). Her address is a constant in the code, and a test holds it equal to the one the testers' own scripts accept. It counts only on a training system and only with a training domain that is not hers. It is not a setting, a CRM field or a type of member, because a mistyped value in any of those could open a real member's mail to every trainee. To name somebody else, a person must change the code. The cost: another training system that wants this needs a release.

**What shows.** A conversation shows only when every message in it is practice mail. Any other message, of any age, in Spam, the bin or the drafts, hides all of it: from the list and its search, by its id, and for an answer. Practice mail is one of two things:

1. Written on the page: sent from the mailbox, with a practice person in Reply-To, and not to the mailbox itself.
2. Sent to the training domain: Google's rule passed it on, which the header `X-Gm-Original-To` shows; a practice address is in To or Cc; and nobody else at `mentorsassociation.org` is, except the shared mailbox. Somebody else there could be Tess by another address, or a group she is in.

The header is what catches a blind copy to Tess: that copy came to her directly and has none. Without the header on Google's rule, no received mail shows at all.

**What this costs.**

- Google can put emails with one subject and one sender in one conversation. One such email to Tess hides the whole class's. So Tess is never signed up for a practice newsletter, and a tester gives mail to her a subject no course uses.
- An answer that cannot be delivered comes back to Tess, and hides that conversation.
- One case cannot be told apart: a message to a practice person with a blind copy to Tess, when Google keeps only the copy its rule passed on. Nothing in it shows that Tess was written to, and its text is what the practice person was sent.
- The testers' `read_mailbox.py` still works unchanged, and now lists the practice mail too. Its limit is 50 messages, so during a class a tester gives a short period.

## Two things Google decides

**The From address.** Google replaces a From address that is not a registered "Send mail as" address of the mailbox with the mailbox's own ([forum reports](https://community.latenode.com/t/how-to-set-a-custom-sender-address-using-the-gmail-api-with-a-delegated-service-account-in-python/22083); Google's pages do not state it). Registering one for each person and pair of initials is not possible. So a message goes out as "Riley Asker JS", from the practice mailbox, with **Reply-To** `riley.js@`. Submission Admin reads the Reply-To as the sender **only** when the message comes from the practice mailbox. Without that, every trainee's email would become one and the same contact. Cost: one rule in `ops/`, and Gmail itself still shows the mailbox's address.

**The bin.** Moving mail to the bin needs the permission `gmail.modify`, which would reach every mailbox of the Association. It is not granted, and is not assumed. The page hides mail after 7 days instead, which is all a trainee can see. The messages stay in Google, a few kilobytes each. The coordinator settled on 01-01-27 that it stays so, with no wider permission. Somebody deletes the old mail by hand about once a year.

## Limits to know

- Two trainees with the same initials share a person. The course must tell a class to choose different ones.
- The email course's stand-in carries the campaign's link, not the contact's own code, so the form does not fill in the name.
- The newest 500 messages of the 7 days are read. The page says so when there are more.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 01-01-27 17:05 | Claude (Claude Code, helper 156-marketing-courses) | No mailbox of its own (Doug, 01-01-27): the setting *Training mail domain*, the one member's mailbox allowed, and what shows from it. |
| 0.2 | 01-01-27 13:30 | Claude (Claude Code, helper 156-practice-mailbox) | The courses' steps as written: each trainee's own three people, in place of the ten contacts. The 7-day rule settled. The button that copies an address. |
| 0.1 | 01-01-27 12:56 | Claude (Claude Code, helper 156-practice-mailbox) | First version, and what was built. |
