# Training sessions and demonstrations on the Association's system

Last Updated: 12-20-26 22:47 · Revision 0.5 — change log at the end.

**Draft, for Doug's review (topic 138, task 1; counts revised against the new baseline by topic 142, task 7).** Every line marked *To be confirmed at the live check* is read on the training system, signed in as the training person named, before this guide is used or published. Every "You should see" line is checked at the same time.

## 1. About this guide

This guide lets a trainer give a training session on any core application, and lets a presenter give a demonstration to decision-makers, on the Business Mentors Association's training system. It assumes a trainer who has not used the applications before.

**The training system** is the Business Mentors Association's own applications and CRM (customer relationship management system, the database the applications read and write), used for training and demonstrations by every chapter. Every person and business in it is invented. It replaces crm-test, the Cleveland training system, which is to be shut down.

The guide has two parts:

- Part one, training by role: one walkthrough for each audience, plus one paragraph for each application that has its own course.
- Part two, the demonstration: one client's journey through the applications, for a prospective chapter's leaders or the Association's board, with a short version marked inside it.

**The baseline** is the saved copy of the training data that the training system is put back to. This guide names exact records and exact counts from the baseline. The guide and the baseline change together: when the training data changes, this guide changes the same day.

**Checked against the baseline captured 12-18-26 04:54 UTC** (`2026-12-18_045435`). Every count in this guide was read from the training system's CRM, read only, on the morning after a nightly reset; a count marked *To be confirmed* is still to be read on screen as the training person named.

**The training system is put back to the baseline every morning**, before the working day in the United States (section 8). Whatever a session changes is gone the next morning. Two sessions on the same day share the changes of the first; if the second needs the baseline, ask the administrator who runs the training system for a restore between them.

**The demo records reference** (`training/demo-records.md`, kept with the application source and not published) lists what is on each showcase record, tab by tab. Ask an administrator for a copy if you want the detail behind a step.

## 2. Before any session

Allow ten minutes. Do this once before every session, on the computer you will present from.

**Private windows.** A private window is a browser window that keeps no sign-in after it is closed. Every training sign-in is used in a private window, never in your normal window, so your own sign-in is never in the room. A browser holds one sign-in for all of its private windows at once: two private windows of the same browser are the same sign-in. To change the training sign-in, sign out in the private window, close every private window, and open a new one. To show two training sign-ins side by side, use a second browser (for example Firefox beside Chrome), each with its own private window. *To be confirmed at the live check: that a sign-in made in one private window of Chrome shows in a second private window of Chrome, and that closing every private window ends it.*

### 2.1 Open a private window

- **Where:** your presenting computer, the web browser you will present from.
- **Action:** press Ctrl+Shift+N (Chrome) or Ctrl+Shift+P (Firefox).
- **You should see:** a new, dark browser window that says it is private (Chrome calls it *Incognito*).
- **If not:** stop and use the browser's own menu: the menu at the top right, then *New Incognito window* (Chrome) or *New private window* (Firefox).
- **What it does:** opens a window that holds the training sign-in and nothing of yours.

### 2.2 Go to the training system

- **Where:** the private window, the address bar at the top.
- **Action:** paste the address below and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in page of the Business Mentors Association's applications. *To be confirmed at the live check: the organisation name the sign-in page shows.*
- **If not:** stop and note exactly what the window shows.
- **What it does:** opens the training system.

### 2.3 Sign in as Joe Mentor

- **Where:** the private window, the sign-in page, the user name box and the password box.
- **Action:** type Joe Mentor's sign-in address, below, in the user name box; type his password, as an administrator gave it to you, in the password box; press **Sign in**. *To be confirmed at the live check: the button's label.*

<!-- sign-in addresses: begin (left out of the published copy unless Doug rules otherwise) -->
```
joe.mentor@bma.test
```
<!-- sign-in addresses: end -->

- **You should see:** the home page, with Joe Mentor's name at the top right.
- **If not:** stop. A refused sign-in means the password was changed since this morning's reset; ask the administrator who runs the training system.
- **What it does:** signs in as the training mentor, whose clients are the check.

### 2.4 Read the footer

- **Where:** the private window, the home page, the line at the very bottom of the page.
- **Action:** scroll to the bottom and read the footer.
- **You should see:** a version number followed by `(Production)`. That is correct on this system: the footer reads `(Production)` because the Association's CRM is a real chapter's CRM as well as the training system.
- **If not:** if the footer reads `(Test)` or `(Dev)`, you are on another system; stop and check the address in the address bar.
- **What it does:** confirms the applications answer. Because Cleveland's real system also reads `(Production)`, the footer alone does not prove you are on the training system; step 2.5 does.

### 2.5 Read the address bar

- **Where:** the private window, the address bar.
- **Action:** read the address.
- **You should see:** an address that begins `https://apps.businessmentorsassociation.org/`.
- **If not:** stop. Any other address is a real chapter's system, and nothing in this guide may be done there.
- **What it does:** proves you are on the training system.

### 2.6 Count Joe Mentor's clients

- **Where:** the private window, the home page, the row of applications at the top.
- **Action:** click **Client Management**.
- **You should see:** Client Management opens in a new tab of the private window and lists seven clients: `Brightline Bakehouse`, `Copperkettle Brewing`, `Fernwood Landscaping`, `Halstead Print Works`, `Nightjar Studios`, `Marlow Pet Supply` and `Verdigris Ceramics`.
- **If not:** if the list is empty, short or longer, stop. Do not work around it; ask for a restore (section 8).
- **What it does:** proves the training data is in its baseline state.

### 2.7 Sign out

- **Where:** the private window, Client Management's tab, the menu under Joe Mentor's name at the top right.
- **Action:** click **Sign Out** (the home page's menu may read *Sign out*).
- **You should see:** the sign-in page.
- **If not:** close every private window; that ends the sign-in too.
- **What it does:** leaves the private window ready for the sign-in of your first walkthrough.

**If a count is off** at any step of any walkthrough: stop, say to the room that the training data is not in its usual state, and carry on only with steps whose records are as this guide states. Afterwards, tell the administrator who runs the training system which record and which count were off.

## 3. What to tell the room

Say this at the start of every session, in these words:

> "This is a training system. Every person and business here is invented, and nothing you do reaches them. One rule: never type a real email address into this system."

Why the rule matters, for the trainer only. The training system is also a real chapter's system, so its shared mailbox, its document storage and its members' group are switched on. Every invented address ends `@bma.test`, a name reserved for testing that can never receive mail. The setting *Sandbox address domain* (System Settings, Email tab; key `SANDBOX_ADDRESS_DOMAIN`) names that domain, and the applications refuse to send to, share with, add to a group or put on a mailing list any address on it. A send to an invented address is refused with this message:

```
<address> is an invented training address (on bma.test), and this system never sends to, shares with or lists one. System Settings → Email → Sandbox address domain.
```

A real address typed into the training system is not refused. *To be confirmed at the live check: that Sandbox address domain reads `bma.test`, and that a send to an invented address shows the message above, word for word.*

**Which training sign-ins can send from the shared mailbox.** The shared mailbox is the Association's real mailbox. Email written in these applications goes out from it:

- Client Administration, signed in as Kitty Cat.
- Mentor Administration, signed in as Mentor Admin.
- Submission Admin, signed in as Mark Marketing.

Email written in Client Management, Partner Management or Funder Management goes out as the training person's own invented address, which has no mailbox, so it cannot reach anyone. *To be confirmed at the live check: whether Marketing Management's email and text campaigns, signed in as Mark Marketing, can reach a real address.* (Read from `comms/quicksend.py` and `core/sandbox_addresses.py`.)

## 4. The sign-ins

Each audience has one training person. Nobody trains on their own sign-in: your own sign-in puts your real mailbox behind every Send button. Passwords are given by an administrator, are never written in this guide, and stay the same from session to session.

Each address below is what you type in the user name box to sign in. Every one of these sign-in user names ends `@bma.test`. *To be confirmed at the live check: the email address shown on each training person's contact and on their mentor profile; for Joe Mentor the contact's address in the baseline is `j.mentor@bma.test`.*

<!-- sign-in addresses: begin (left out of the published copy unless Doug rules otherwise) -->
**Joe Mentor** — every member, and mentors.

```
joe.mentor@bma.test
```

**Kitty Cat** — Client Administration.

```
kitty.cat@bma.test
```

**Mentor Admin** — Mentor Administration.

```
mentor.admin@bma.test
```

**Partner Manager** — Partner Management.

```
partner.manager@bma.test
```

**Sally Sponsor** — Funder Management.

```
sally.sponsor@bma.test
```

**Mark Marketing** — Submission Admin, Events (Event Administration) and Marketing Management.

```
mark.marketing@bma.test
```

<!-- sign-in addresses: end -->

The training people are ordinary members of their teams, not administrators. An administrator sees every record, so a session given on an administrator's sign-in shows the room screens they will never see.

---

## 5. Part one: training by role

Every walkthrough has the same shape. It opens with its duration and its starting check. Each step names the sign-in, the place (the application, the record, the tab), the action, what the room should see, what to do if they do not, what the step does, and one line to say. The trainer clicks; the room watches unless the walkthrough says otherwise.

### 5.1 Every member: the home page, My Profile, My Settings, the Directories, the Training button

**Duration:** *To be confirmed at the live check* (about 15 minutes expected). **Sign-in:** Joe Mentor. **Starting check:** section 2, steps 2.1 to 2.6.

**5.1.1 The home page**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page.
- **Action:** scroll slowly from the top of the home page to the bottom.
- **The room should see:** a row of applications at the top, with drop-down menus that include **Directories ▾**; then the panels Chapter News, My Events, Reminders, My clients, My Analytics, Chapter Events and Chapter Analytics. *To be confirmed at the live check: which panels show for Joe Mentor, and in what order.*
- **If not:** stop and note which panels show.
- **What it does:** shows the one page every member starts from.
- **Say:** "Everything you need today is on this page: your clients, your meetings, what needs you, and the chapter's news and events."

**5.1.2 My clients**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page, the **My clients** panel.
- **Action:** point to each row of the panel; click nothing.
- **The room should see:** Joe Mentor's seven clients. *To be confirmed at the live check: the rows and their wording.*
- **If not:** stop; section 2.6 is the check.
- **What it does:** shows the mentor's own clients without opening Client Management.
- **Say:** "A mentor sees only their own clients here."

**5.1.3 My Profile**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page, the menu under Joe Mentor's name at the top right.
- **Action:** click **My Profile**.
- **The room should see:** Joe Mentor's own profile: biography, expertise, availability and photo, with a preview of his public website page beside it.
- **If not:** stop and note what opens.
- **What it does:** opens the one page where a member edits their own details.
- **Say:** "This is the only place you change your own details, and the preview is what the public website shows."

**5.1.4 My Settings**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** My Profile's tab, the menu under Joe Mentor's name at the top right.
- **Action:** click **My Settings**.
- **The room should see:** Joe Mentor's own settings. *To be confirmed at the live check: the tabs or sections My Settings shows.*
- **If not:** stop and note what opens.
- **What it does:** shows where a member sets their own preferences, including showing again a home page panel they hid.
- **Say:** "Your name, phone and photo are changed in My Profile; everything else about how the applications behave for you is here."

**5.1.5 The Directories**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page, the row of applications, **Directories ▾**.
- **Action:** click **Directories ▾**.
- **The room should see:** a menu with Companies, Contacts, Mentors and Partners. *To be confirmed at the live check: the menu's entries.*
- **If not:** stop and note the menu's entries.
- **What it does:** opens the menu of directories.
- **Say:** "Four directories: companies, contacts, mentors and partners."

**5.1.5a The Mentors directory**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page, the open **Directories ▾** menu.
- **Action:** click **Mentors**.
- **The room should see:** a grid of the chapter's mentors and members.
- **If not:** stop and note what opens.
- **What it does:** opens the list of fellow members.
- **Say:** "Every member can find every other member here."

**5.1.6 A mentor's profile page**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the Mentors grid, the search box.
- **Action:** type the name below.

```
Joe Mentor
```

- **The room should see:** the grid narrows to Joe Mentor's row.
- **If not:** stop and note what the grid shows.
- **What it does:** finds one member.
- **Say:** "Type part of a name to find anyone."

**5.1.6a Open Joe Mentor's page**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the Mentors grid.
- **Action:** click the row for Joe Mentor.
- **The room should see:** a read-only profile page: a header with photo and title, his professional background, a "Get to know them" section and his mentoring availability.
- **If not:** stop and note what opens.
- **What it does:** shows how a member appears to colleagues.
- **Say:** "This is how your colleagues see you; you change it in My Profile."

**5.1.7 The Training button**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management's tab, the header at the top of the page.
- **Action:** click **Training**.
- **The room should see:** the Training center, listing the courses for Client Management. *To be confirmed at the live check: the courses listed for Joe Mentor.*
- **If not:** stop and note what opens.
- **What it does:** shows where every member finds the courses for the application they are in.
- **Say:** "Every application has this button; it lists the courses for that application."

### 5.2 Mentors

**Duration:** 30 to 40 minutes. **Sign-in:** Joe Mentor. **Starting check:** section 2, steps 2.1 to 2.6.

**5.2.1 The client list**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management, the list of clients.
- **Action:** click **Filter** in the toolbar above the list.
- **The room should see:** the filters open under the toolbar, with a Status filter; the list shows seven clients: four Active (`Brightline Bakehouse`, `Copperkettle Brewing`, `Fernwood Landscaping`, `Halstead Print Works`), one On-Hold (`Nightjar Studios`) and two Completed (`Marlow Pet Supply`, `Verdigris Ceramics`).
- **If not:** stop and note what the toolbar shows.
- **What it does:** shows the shape of a mentor's own list.
- **Say:** "This is your list. Each client is one engagement, from request to completion."

An **engagement** is one client's mentoring relationship with the chapter, from the request to its close.

**5.2.2 Open Brightline Bakehouse**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management, the list of clients.
- **Action:** click the row `Brightline Bakehouse — Mentoring`.
- **The room should see:** the record's **Overview** tab: the facts down one side, the notes, and the **Next session** callout naming the next meeting, a few days ahead.
- **If not:** stop and note what opens.
- **What it does:** opens the richest client record in the training data.
- **Say:** "Everything about one client hangs off this record."

**5.2.3 Sessions**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Sessions**.
- **The room should see:** eight sessions: seven Completed, and one Scheduled a few days ahead, the meeting the Overview's Next session callout names.
- **If not:** stop and count what shows.
- **What it does:** shows the screen mentors spend most time in.
- **Say:** "Each meeting is a session, with its notes and next steps."

**5.2.4 One held session**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the Sessions tab.
- **Action:** click the most recent session whose status is Completed.
- **The room should see:** the session's notes and next steps.
- **If not:** stop and note what opens.
- **What it does:** shows what a mentor records after a meeting.
- **Say:** "Write the notes the day you meet; the next mentor or the staff will read them."

**5.2.5 Communications**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Communications**.
- **The room should see:** an email thread, "Cash-flow forecast for the new oven", with six messages between Joe Mentor and the client; the last is the client's, waiting for an answer, which is also why it shows in Joe Mentor's home page Reminders.
- **If not:** stop and note what shows.
- **What it does:** shows that the email history lives on the record, not in one person's inbox.
- **Say:** "Email with your client is kept here, so nothing is lost if you are away."

**5.2.6 Contacts**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Contacts**.
- **The room should see:** Dana Whitcomb, with a phone number, an address, and a badge showing all three agreements accepted.
- **If not:** stop and note what shows.
- **What it does:** shows the client's people.
- **Say:** "The client's people and their agreements are here."

**5.2.7 Details**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Details**.
- **The room should see:** every field filled in: the company, the client profile and the engagement.
- **If not:** stop and note which fields are empty.
- **What it does:** shows what a complete client record looks like.
- **Say:** "This is a complete record; aim for this."

**5.2.8 Analytics**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Analytics**.
- **The room should see:** the engagement's figures, worked out from its sessions. *To be confirmed at the live check: the figures shown.*
- **If not:** stop and note what shows.
- **What it does:** shows the record's own figures.
- **Say:** "These figures come from the sessions you record."

**5.2.9 A completed engagement (optional)**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management, the list of clients.
- **Action:** click the row `Marlow Pet Supply — Mentoring`.
- **The room should see:** a Completed engagement.
- **If not:** stop and note what opens.
- **What it does:** opens a finished relationship.
- **Say:** "This client has finished."

**5.2.9a Its sessions (optional)**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Marlow Pet Supply — Mentoring`, the tab bar.
- **Action:** click **Sessions**.
- **The room should see:** twelve sessions.
- **If not:** stop and count what shows.
- **What it does:** shows what a finished relationship looks like.
- **Say:** "This is what a finished client looks like."

### 5.3 Client Administration (short)

**Duration:** about ten minutes, for a mixed audience. The trainer shows; nobody in the room types. New Client Administration staff take the course *Client Administration — assigning mentors to new clients* (40 minutes), opened from the Training button in Client Administration; it covers the Notes column, the right-click menu, reassigning and updating a request. **Sign-in:** Kitty Cat. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Kitty Cat, then step 5.3.1.

**5.3.1 The queue**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Client Administration**.
- **The room should see:** the list of engagements, with Status and Company columns. Four requests wait at **Submitted**: `Ember Lane Florists`, `Kestrel Fabrication`, `Pinehurst Tutoring` and `Quarry Street Coffee`.
- **If not:** stop and note the rows at Submitted.
- **What it does:** shows the requests waiting for a mentor.
- **Say:** "Every request for a mentor lands here."

**5.3.2 Assign a mentor to Ember Lane Florists**

**Warning: this step changes the training data.** It assigns a mentor to `Ember Lane Florists`, which changes that engagement and the mentor's records. It is undone by the next morning's reset (section 8). If another session uses the training system before then, ask the administrator who runs the training system for a restore after this one.

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`.
- **Action:** click **Assign** on that row. *To be confirmed at the live check: the button's label and where it sits.*
- **The room should see:** a list of the mentors who may be offered. The baseline holds ten mentors who are Active, accepting new clients and have a sign-in: Beatrice Nolan, Joe Mentor, Kitty Cat, Matt Mentor, Partner Manager, Sally Sponsor, Tom Gold, Tommy Tranell, Tony Tiger and Wally Walrus. *To be confirmed at the live check: that the list shows these ten.*
- **If not:** stop and note what shows.
- **What it does:** opens the choice of mentor.
- **Say:** "A mentor is offered only if they are Active, accepting new clients and have a sign-in."

**5.3.2a Choose Joe Mentor**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the list of mentors that opened for `Ember Lane Florists`.
- **Action:** click **Joe Mentor**, then the confirming button. *To be confirmed at the live check: the confirming button's label.*
- **The room should see:** the row's status changes and Joe Mentor's name shows on the row; an email window opens addressed to Joe Mentor, filled in from the assignment template. *To be confirmed at the live check: the new status's wording.*
- **If not:** stop and note what shows.
- **What it does:** gives the client a mentor.
- **Say:** "The mentor now sees this client in their own list."

**5.3.3 Close the email without sending**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the email window that opened.
- **Action:** close the email window without pressing Send. *To be confirmed at the live check: the label of the close control.*
- **The room should see:** the email window closes; nothing is sent.
- **If not:** stop. Never press Send here: Client Administration sends from the shared mailbox.
- **What it does:** shows the email without sending it.
- **Say:** "In real life you send this; it is what tells the mentor they have a new client."

**5.3.4 Review Mentors**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the toolbar.
- **Action:** click **Review Mentors**.
- **The room should see:** the list of mentors with their client counts.
- **If not:** stop and note what opens.
- **What it does:** opens the list the mentor choice draws from.
- **Say:** "This is the list behind the choice of mentor."

**5.3.4a Sort by Last Assigned**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, Review Mentors, the column headings.
- **Action:** click the **Last Assigned** heading; click it a second time if the oldest date is not first.
- **The room should see:** each mentor with Active Clients, Assigned (30d), Last Assigned and Lifetime; mentors never given a client first, reading "—"; Joe Mentor's Last Assigned reads today. *To be confirmed at the live check: which mentors lead the list.*
- **If not:** stop and note the columns.
- **What it does:** answers "who is due for a client?".
- **Say:** "The application writes this date every time a mentor is assigned here."

### 5.4 Mentor Administration

**Duration:** *To be confirmed at the live check* (about 15 minutes expected). **Sign-in:** Mentor Admin. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Mentor Admin, then step 5.4.1.

**5.4.1 The roster**

- **Sign-in:** Mentor Admin, in the private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Mentor Administration**.
- **The room should see:** 27 profiles: 19 Active, 3 Approved, 1 Provisional, 2 Candidate, 1 Paused and 1 Inactive. One, Angela Fournier, is typed Member, which means a member who does not mentor. One of the three Approved is Tess Tester, the account the testers sign in with; leave it alone.
- **If not:** stop and count what shows.
- **What it does:** opens every member's record.
- **Say:** "Every member of the chapter has a profile here, mentor or not."

**5.4.2 A complete profile**

- **Sign-in:** Mentor Admin, in the private window.
- **Where:** Mentor Administration, the roster.
- **Action:** click the row `Joe Mentor`.
- **The room should see:** the profile reads **Complete**: a linked contact, all three agreements, a chapter email and a sign-in.
- **If not:** stop and note what the profile reads.
- **What it does:** shows a properly set-up mentor.
- **Say:** "This is what a finished mentor looks like."

**5.4.3 An incomplete profile**

- **Sign-in:** Mentor Admin, in the private window.
- **Where:** Mentor Administration, the roster.
- **Action:** click the row `Claudia Reinhart`.
- **The room should see:** the profile reads **Incomplete** and names why: training and terms not confirmed. She is a Candidate, so that is correct.
- **If not:** stop and note what the profile reads.
- **What it does:** shows the badge telling where a person is in joining.
- **Say:** "Incomplete is not broken; it tells you the next step."

**5.4.4 Update Mentor Status**

**Warning: this step may change the training data.** The check re-reads every profile and may update the stored completeness of some; it is undone by the next morning's reset (section 8).

- **Sign-in:** Mentor Admin, in the private window.
- **Where:** Mentor Administration, the roster's toolbar.
- **Action:** click **Update Mentor Status**.
- **The room should see:** a window reporting what the check found. *To be confirmed at the live check: what it reports.*
- **If not:** stop and note what shows.
- **What it does:** finds every profile that is missing something.
- **Say:** "Run this weekly; it lists who needs attention."

### 5.5 Partner Management

**Duration:** *To be confirmed at the live check* (about 10 minutes expected). **Sign-in:** Partner Manager. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Partner Manager, then step 5.5.1.

**5.5.1 Open Cuyahoga Small Business Alliance**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Partner Management**.
- **The room should see:** the list of 8 partners.
- **If not:** stop and note what shows.
- **What it does:** opens the partners.
- **Say:** "Every partner organisation is listed here."

**5.5.1a The partner**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** Partner Management, the list of partners.
- **Action:** click the row `Cuyahoga Small Business Alliance`.
- **The room should see:** the partner's **Overview** tab, with a **Discussion** pane.
- **If not:** stop and note what shows.
- **What it does:** opens the partner showcase record.
- **Say:** "A partner is an organisation that sends us clients."

**5.5.2 Sessions**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** `Cuyahoga Small Business Alliance`, the tab bar.
- **Action:** click **Sessions**.
- **The room should see:** five sessions: four quarterly meetings, and one Ambassador Contact, a member's report of having introduced the partner to someone. *To be confirmed at the live check: that the Ambassador Contact shows in this list.*
- **If not:** stop and count what shows.
- **What it does:** shows the meetings with the partner.
- **Say:** "Meetings with partners are recorded the same way as with clients."

**5.5.3 Communications**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** `Cuyahoga Small Business Alliance`, the tab bar.
- **Action:** click **Communications**.
- **The room should see:** a four-message thread, "Spring referral cohort".
- **If not:** stop and note what shows.
- **What it does:** shows email with the partner on the record.
- **Say:** "The partner's email history is kept here."

**5.5.4 Referred Clients**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** `Cuyahoga Small Business Alliance`, the tab bar.
- **Action:** click **Referred Clients**.
- **The room should see:** the engagements credited to this partner. The baseline credits four: `Ashgrove Cabinetry`, `Brightline Bakehouse`, `Riverbend Cycles` and `Salt & Sable Catering` (the last shares the credit with Northgate Chamber of Commerce). *To be confirmed at the live check: that Partner Manager sees all four.*
- **If not:** stop and note what shows.
- **What it does:** shows the clients the partner sent.
- **Say:** "This is how we show a partner what their referrals became."

**5.5.5 The Discussion pane**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** `Cuyahoga Small Business Alliance`, the **Overview** tab, the **Discussion** pane.
- **Action:** point to the pane; type nothing.
- **The room should see:** the Discussion pane. *To be confirmed at the live check: whether it is empty.*
- **If not:** stop and note what shows.
- **What it does:** shows the staff's internal notes on the partner.
- **Say:** "Discussion is for staff only; the partner never sees it."

### 5.6 Funder Management

**Duration:** *To be confirmed at the live check* (about 10 minutes expected). **Sign-in:** Sally Sponsor. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Sally Sponsor, then step 5.6.1. A **funder** is an organisation that gives money or goods to the chapter.

**5.6.1 Open Harrowgate Family Trust**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Funder Management**.
- **The room should see:** the list of 6 funders.
- **If not:** stop and note what shows.
- **What it does:** opens the funders.
- **Say:** "Every funder is listed here."

**5.6.1a The funder**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** Funder Management, the list of funders.
- **Action:** click the row `Harrowgate Family Trust`.
- **The room should see:** the funder's **Overview** tab.
- **If not:** stop and note what shows.
- **What it does:** opens the funder showcase record.
- **Say:** "Every funder's history is on one record."

**5.6.2 Contributions**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** `Harrowgate Family Trust`, the tab bar.
- **Action:** click **Contributions**.
- **The room should see:** five gifts totalling $63,700, at Received, Committed and Pledged, across Grant, Sponsorship and Donation, one of them In-Kind.
- **If not:** stop and note the gifts shown.
- **What it does:** shows every state a gift can be in, on one screen.
- **Say:** "Pledged, committed and received gifts are all tracked here."

**5.6.3 Communications**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** `Harrowgate Family Trust`, the tab bar.
- **Action:** click **Communications**.
- **The room should see:** a three-message thread, "Renewal of the 2027 grant".
- **If not:** stop and note what shows.
- **What it does:** shows email with the funder on the record.
- **Say:** "The renewal conversation sits beside the gifts."

### 5.7 Submission Admin

**Duration:** *To be confirmed at the live check* (about 10 minutes expected). **Sign-in:** Mark Marketing. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Mark Marketing, then step 5.7.1.

Submission Admin is the queue of everything that arrives through the public forms and the shared mailbox. Its records are kept in the applications' own database, which the nightly reset empties an hour after the CRM is put back (section 8).

**5.7.1 The queue**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Submission Admin**.
- **The room should see:** the queue. It is emptied every morning, so it holds only what has arrived since: mail to the shared mailbox (on the morning this guide was checked, one message from Google) and anything sent through a public form that day.
- **If not:** stop and note what shows.
- **What it does:** shows where public submissions arrive.
- **Say:** "Every form a visitor sends us arrives here first."

**5.7.2 Do not reply**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** Submission Admin.
- **Action:** if a row is listed, click it and read it; press nothing that sends.
- **The room should see:** the submission and its conversation.
- **If not:** stop and note what shows.
- **What it does:** shows the screen without sending anything. Submission Admin sends from the shared mailbox.
- **Say:** "Replies go out from the chapter's shared mailbox."

### 5.8 Events

**Duration:** *To be confirmed at the live check* (about 15 minutes expected). **Sign-in:** Mark Marketing. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Mark Marketing, then step 5.8.1. The application's own name on screen is **Event Administration**.

**5.8.1 The list of events**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** the home page, the row of applications. *To be confirmed at the live check: whether Event Administration sits in the row or under the **Marketing ▾** menu.*
- **Action:** click **Event Administration**.
- **The room should see:** the chapter's 10 events: the five training workshops (`Pricing for Profit`, `Reading Your Own Financials`, `Marketing on a Shoestring`, `Hiring Your First Employee`, `AI Tools for Small Business`), four QuickBooks classes, and `Business Association Welcome`, which is not published.
- **If not:** stop and count what shows.
- **What it does:** opens the chapter's calendar of workshops and webinars.
- **Say:** "Every workshop and webinar the chapter runs is managed here."

**5.8.2 Open Hiring Your First Employee**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** Event Administration, the list of events.
- **Action:** click the row `Hiring Your First Employee`.
- **The room should see:** the event with its presenters, Joe Mentor and Terrence Boyd, and its sponsors, the partner Cuyahoga Small Business Alliance and the funder Harrowgate Family Trust.
- **If not:** stop and note what shows.
- **What it does:** opens the event that uses every kind of link an event can have.
- **Say:** "One event can link presenters, partners and funders, and each of them sees it on their own record."

**5.8.3 The public page**

- **Sign-in:** none needed; use the private window.
- **Where:** the private window, a new tab, the address bar.
- **Action:** paste the address below and press Enter.

```
https://apps.businessmentorsassociation.org/webinars/
```

- **The room should see:** the public workshops and webinars page. *To be confirmed at the live check: which events it lists.*
- **If not:** stop and note what shows.
- **What it does:** shows what the public sees.
- **Say:** "A ticked event appears here for the public, on the date the chapter chooses."

### 5.9 Marketing Management

**Duration:** *To be confirmed at the live check.* **Sign-in:** Mark Marketing. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Mark Marketing, then step 5.9.1.

The baseline holds six campaigns and 18 leads: the seventeen of the demo records reference, and Tess Tester's, made by the testers' account. The screens of this walkthrough are still to be confirmed at the live check.

**5.9.1 The Leads tab**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** the home page, the row of applications. *To be confirmed at the live check: whether Marketing Management sits in the row or under the **Marketing ▾** menu.*
- **Action:** click **Marketing Management**.
- **The room should see:** the **Leads** tab, with 18 leads: 9 Qualified, 4 Unqualified, 1 Disqualified and 4 Converted. *To be confirmed at the live check: that the tab shows all 18.*
- **If not:** stop and note what shows.
- **What it does:** opens the list of businesses the chapter is reaching out to.
- **Say:** "A lead is a business we have not yet spoken to."

**5.9.2 A finished postcard campaign**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** Marketing Management, the campaigns. *To be confirmed at the live check: the tab's name.*
- **Action:** click the campaign `September 2026 filings — Postcard`.
- **The room should see:** five cards in different states: converted, delivered and never scanned, returned, scanned once, and sent with no delivery report. *To be confirmed at the live check.*
- **If not:** stop and note what shows.
- **What it does:** shows every state a postcard reaches.
- **Say:** "Each card tells us whether it arrived, was scanned and became a client."

**Never press a Send, Sign off or Build the list button in this walkthrough** until the live check has confirmed what it does on the training system.

### 5.10 Applications taught by a course

Each application below has a course served inside the applications. A course is opened from the **Training** button in that application, or from the Training center. Give the course as written; this guide adds only the sign-in and the audience.

- **Client Administration.** Course *Client Administration — assigning mentors to new clients*, 40 minutes, for Client Administration staff. Sign-in: Kitty Cat. Section 5.3 is the short version for a mixed audience.
- **Analytics, reading.** Course *Analytics — reading the dashboards*, 25 minutes, for the Analytics Admin Team. Sign-in: Mark Marketing (the training system's Analytics author).
- **Analytics, building.** Course *Analytics — building metrics and pages*, 60 minutes, for analytics authors. Sign-in: Mark Marketing.
- **The Ambassador Program.** Course *The Ambassador Program — demo*, 25 minutes, for members and the Ambassador program team. Sign-in: *To be confirmed at the live check* (the course's member is a Mentor Team sign-in; the program team's sign-in is not named in this guide's sources). The training data holds four Ambassador reports, all Joe Mentor's: a post liked or shared, a community introduction, an event attended on the chapter's behalf, and a referral.
- **Chapter News.** Course *Chapter News — the training demo*, 40 minutes, for the people who publish the chapter's news. Sign-in: Mark Marketing. The training data holds no news item, so the screens open empty.
- **Business Evaluation and feedback surveys.** Course *Business Evaluation — the training demo*, 90 minutes, for Client Administration staff, mentors and Mentor Administration staff. Sign-ins: Kitty Cat, Joe Mentor and Mentor Admin. The training data holds no survey responses, so the screens open empty.
- **Email templates.** Course *Writing email templates*, 45 minutes, for staff who write the chapter's emails. Sign-in: Mark Marketing; the course is taken in one private window as that sign-in.
- **Server Administration.** Course *Server Administration — reading and looking after the CRM server*, 30 minutes, for the System Management Team; no action is run. Sign-in: *To be confirmed at the live check* (no training person in this guide is on the System Management Team).
- **User Administration.** Course *User Administration — the CRM's user accounts, for administrators*, 20 minutes, for CRM administrators. Taken on the trainee's own chapter with their own sign-in, not on the training system: no training person is an administrator.

---

## 6. Part two: the demonstration

**For:** a prospective chapter's leaders, or the Association's board. **The story:** one client's journey, from the public form to the figures the work produced. **Duration:** *to be timed at the rehearsal* (task 2 of the plan writes the time of each stop and of the short version here). **The short version** is stops 1, 2, 3, 4 and 6, marked *Short version* below.

The journey breaks if any one of its records is out of state, so rehearse it the day before on the training system; the next morning's reset puts back what the rehearsal changed.

### 6.1 Set-up

Allow fifteen minutes before the audience arrives.

- Run section 2, steps 2.1 to 2.7.
- Stop 3 assigns a mentor to `Ember Lane Florists`, which changes the training data until the next morning's reset. If another session or demonstration uses the training system the same day, ask for a restore after this one.
- The demonstration crosses four sign-ins: none (the public form), Kitty Cat, Joe Mentor, and for the side stops Partner Manager, Sally Sponsor and Mark Marketing. Each change of sign-in is: sign out, close every private window, open a new private window, sign in. *To be confirmed at the rehearsal: that this is quick enough in front of an audience, or whether a second browser is needed.*

### 6.2 Stop 1: the public intake form (*Short version*)

The form is shown and not submitted (ruling TG9): nothing can fail, and no record is made.

- **Sign-in:** none; the private window, signed out.
- **Where:** the private window, the address bar.
- **Action:** paste the address below and press Enter.

```
https://apps.businessmentorsassociation.org/client-intake/
```

- **The room should see:** the client intake form, a wizard of four steps: About You, Your Mentoring Request, Your Business, and Review & Submit.
- **If not:** stop and note what shows.
- **What it does:** shows how a business asks for a mentor.
- **Say:** "This is how a business asks us for a mentor, from the chapter's website."

**Stop 1, step 2: walk the steps without submitting**

- **Sign-in:** none.
- **Where:** the client intake form, the **About You** step.
- **Action:** click **Next** on each step to show the next, as far as **Review & Submit**; never press the submit button. *To be confirmed at the rehearsal: whether a step refuses Next until its required fields are filled, and the button labels.*
- **The room should see:** each step in turn.
- **If not:** stop moving forward; show the steps already open.
- **What it does:** shows the whole form without making a record.
- **Say:** "When the business presses Submit, the request reaches our staff in minutes. Here is one that already has."

### 6.3 Stop 2: the request arrives (*Short version*)

- **Sign-in:** Kitty Cat, in a new private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Client Administration**.
- **The room should see:** the request from `Ember Lane Florists` waiting at **Submitted**, with three others.
- **If not:** stop and note the rows at Submitted.
- **What it does:** shows the request as staff see it.
- **Say:** "This request came through the same form. Our staff now choose a mentor."

### 6.4 Stop 3: a mentor is assigned (*Short version*)

**Warning: steps 3 and 4 of this stop change the training data.** They assign a mentor to `Ember Lane Florists`, which is undone by the next morning's reset (section 8).

**Stop 3, step 1: Review Mentors**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the toolbar.
- **Action:** click **Review Mentors**.
- **The room should see:** the mentors, each with Active Clients, Assigned (30d), Last Assigned and Lifetime.
- **If not:** stop and note what opens.
- **What it does:** shows who is free and who has waited longest.
- **Say:** "Before choosing, the staff see who is free and who is due for a client."

**Stop 3, step 2: close Review Mentors**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, Review Mentors.
- **Action:** close Review Mentors. *To be confirmed at the rehearsal: the close control's label.*
- **The room should see:** the list of engagements again.
- **If not:** stop and note what shows.
- **What it does:** returns to the request.
- **Say:** "Now we give Ember Lane Florists its mentor."

**Stop 3, step 3: Assign**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`.
- **Action:** click **Assign** on that row. *To be confirmed at the rehearsal: the button's label and where it sits.*
- **The room should see:** the list of mentors who may be offered, Joe Mentor among them.
- **If not:** stop and note what shows.
- **What it does:** opens the choice of mentor.
- **Say:** "Only mentors who are active and taking clients are offered."

**Stop 3, step 4: choose Joe Mentor**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the list of mentors that opened for `Ember Lane Florists`.
- **Action:** click **Joe Mentor**, then the confirming button. *To be confirmed at the rehearsal: the confirming button's label.*
- **The room should see:** Joe Mentor's name on the row, and an email window addressed to Joe Mentor.
- **If not:** stop and note what shows.
- **What it does:** gives the client a mentor.
- **Say:** "The mentor is told by email."

**Stop 3, step 5: close the email without sending**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the email window.
- **Action:** close the email window without pressing Send.
- **The room should see:** the email window closes; nothing is sent.
- **If not:** stop. Never press Send here: Client Administration sends from the shared mailbox.
- **What it does:** keeps the demonstration from sending email.
- **Say:** "In real life the staff press Send."

### 6.5 Stop 4: the mentor's work (*Short version*)

**Stop 4, step 1: the mentor's list**

- **Sign-in:** Joe Mentor, in a new private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Client Management**.
- **The room should see:** Joe Mentor's list, now with `Ember Lane Florists` in it. *To be confirmed at the rehearsal: how Ember Lane Florists shows after stop 3.*
- **If not:** stop and note what shows.
- **What it does:** shows the new client reaching the mentor.
- **Say:** "The new client is already in the mentor's list."

**Stop 4, step 2: a client well into the work**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management, the list of clients.
- **Action:** click `Brightline Bakehouse — Mentoring`.
- **The room should see:** the record's Overview tab, with the **Next session** callout naming a meeting a few days ahead.
- **If not:** stop and note what opens.
- **What it does:** moves to a client a few months in.
- **Say:** "Here is a client a few months in."

**Stop 4, step 3: the sessions**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Sessions**.
- **The room should see:** eight sessions.
- **If not:** stop and count what shows.
- **What it does:** shows every meeting recorded.
- **Say:** "Every meeting is recorded, with notes and next steps."

**Stop 4, step 4: the email**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Communications**.
- **The room should see:** the six-message thread "Cash-flow forecast for the new oven".
- **If not:** stop and note what shows.
- **What it does:** shows the email kept with the client.
- **Say:** "The mentor's email with the client is on the record, not lost in a personal inbox."

### 6.6 Side stop: the partner who referred the client

**Side stop, step 1: Partner Management**

- **Sign-in:** Partner Manager, in a new private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Partner Management**.
- **The room should see:** the list of 8 partners.
- **If not:** stop and note what shows.
- **What it does:** opens the partners.
- **Say:** "Partners are the organisations that send us clients."

**Side stop, step 2: the partner**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** Partner Management, the list of partners.
- **Action:** click `Cuyahoga Small Business Alliance`.
- **The room should see:** the partner's Overview tab.
- **If not:** stop and note what opens.
- **What it does:** opens the partner that referred Brightline Bakehouse.
- **Say:** "Brightline Bakehouse was sent to us by this partner."

**Side stop, step 3: Referred Clients**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** `Cuyahoga Small Business Alliance`, the tab bar.
- **Action:** click **Referred Clients**.
- **The room should see:** the clients this partner sent: `Ashgrove Cabinetry`, `Brightline Bakehouse`, `Riverbend Cycles` and `Salt & Sable Catering`. *To be confirmed at the rehearsal.*
- **If not:** stop and note what shows.
- **What it does:** shows the partner what its referrals became.
- **Say:** "The partner sees what its referrals became."

### 6.7 Stop 5: a finished engagement

**Stop 5, step 1: Marlow Pet Supply**

- **Sign-in:** Joe Mentor, in a new private window.
- **Where:** Client Management, the list of clients.
- **Action:** click `Marlow Pet Supply — Mentoring`.
- **The room should see:** a Completed engagement.
- **If not:** stop and note what opens.
- **What it does:** shows the end of a client's journey.
- **Say:** "This client has finished."

**Stop 5, step 2: the sessions**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Marlow Pet Supply — Mentoring`, the tab bar.
- **Action:** click **Sessions**.
- **The room should see:** twelve sessions.
- **If not:** stop and count what shows.
- **What it does:** shows the whole relationship.
- **Say:** "Twelve meetings, and the client is on their own feet."

### 6.8 Side stop: the funder

**Funder side stop, step 1: Funder Management**

- **Sign-in:** Sally Sponsor, in a new private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Funder Management**.
- **The room should see:** the list of 6 funders.
- **If not:** stop and note what shows.
- **What it does:** opens the funders.
- **Say:** "Funders pay for the work."

**Funder side stop, step 2: the funder**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** Funder Management, the list of funders.
- **Action:** click `Harrowgate Family Trust`.
- **The room should see:** the funder's Overview tab.
- **If not:** stop and note what opens.
- **What it does:** opens the funder showcase record.
- **Say:** "One record holds everything about a funder."

**Funder side stop, step 3: Contributions**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** `Harrowgate Family Trust`, the tab bar.
- **Action:** click **Contributions**.
- **The room should see:** five gifts totalling $63,700.
- **If not:** stop and note the gifts shown.
- **What it does:** shows the money that pays for the work.
- **Say:** "Every gift and pledge is tracked beside the conversation with the funder."

### 6.9 Side stop: events and marketing

**Events side stop, step 1: Event Administration**

- **Sign-in:** Mark Marketing, in a new private window.
- **Where:** the home page, the row of applications. *To be confirmed at the rehearsal: whether Event Administration sits in the row or under the **Marketing ▾** menu.*
- **Action:** click **Event Administration**.
- **The room should see:** the chapter's events.
- **If not:** stop and note what shows.
- **What it does:** opens the chapter's workshops and webinars.
- **Say:** "Workshops bring in new clients."

**Events side stop, step 2: the event**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** Event Administration, the list of events.
- **Action:** click `Hiring Your First Employee`.
- **The room should see:** the event with Joe Mentor and Terrence Boyd presenting, and the partner Cuyahoga Small Business Alliance and the funder Harrowgate Family Trust as sponsors.
- **If not:** stop and note what shows.
- **What it does:** shows the mentor, the partner and the funder meeting at one event.
- **Say:** "Our partners and funders sponsor the workshops our mentors give."

Marketing Management's campaigns may be shown here once the live check has confirmed what it holds (section 5.9).

### 6.10 Stop 6: the figures the work produced (*Short version*)

**Stop 6, step 1: Brightline Bakehouse again**

- **Sign-in:** Joe Mentor, in a new private window.
- **Where:** Client Management, the list of clients.
- **Action:** click `Brightline Bakehouse — Mentoring`.
- **The room should see:** the record's Overview tab.
- **If not:** stop and note what opens.
- **What it does:** returns to the client met at stop 4.
- **Say:** "Back to Brightline Bakehouse."

**Stop 6, step 2: the record's figures**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Analytics**.
- **The room should see:** the engagement's figures, worked out from its sessions. *To be confirmed at the rehearsal: the figures shown.*
- **If not:** stop and note what shows.
- **What it does:** shows that the figures come from the work recorded.
- **Say:** "Nobody fills in a report: the figures come from the meetings the mentors record."

**Stop 6, step 3: the chapter's figures**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the private window, the tab that holds the home page, the **Chapter Analytics** panel.
- **Action:** scroll down the home page to the **Chapter Analytics** panel.
- **The room should see:** the chapter's figures. *To be confirmed at the rehearsal: the figures shown.*
- **If not:** stop and note what shows.
- **What it does:** shows the whole chapter's work in one place.
- **Say:** "And this is the whole chapter, the same figures the board reads."

## 7. Appendix: the tour

If someone asks about an application off the journey's path, open it with the sign-in named.

- **The home page, My Profile, My Settings and the Directories.** Sign in as Joe Mentor; section 5.1 covers them.
- **Mentor Administration.** Sign in as Mentor Admin; open `Joe Mentor` for a complete profile and `Claudia Reinhart` for an incomplete one (section 5.4).
- **Submission Admin.** Sign in as Mark Marketing; show the queue and send nothing (section 5.7).
- **My Email.** One inbox across every record a member handles. Sign in as Joe Mentor; click **My Email**. *To be confirmed at the live check: what it shows for Joe Mentor; on crm-test it was empty.*
- **The Directories' other grids.** Sign in as Joe Mentor; **Directories ▾**, then Companies, Contacts or Partners.
- **Analytics, the application.** Sign in as Mark Marketing; click **Analytics** (under **Marketing ▾**). The Analytics courses are the guided version.
- **The Ambassador Program.** Members log how they spread the word. Sign in as Joe Mentor, whose four reports are in the training data; the course is the guided version.
- **Chapter News.** Sign in as Mark Marketing to publish; every member reads it on the home page. The training data holds no item.
- **Business Evaluation and feedback surveys.** A free evaluation a mentor offers a new client, and the surveys clients answer. The training data holds no survey responses, so the screens open empty; the course is the guided version.
- **Server Administration and User Administration.** For the System Management Team and CRM administrators; no training person opens them. Describe them; do not open them.
- **The Training center.** Every member opens it from the **Training** button; section 5.1.7.

## 8. How the reset works, and when the training data needs changing

**Every morning the training system is put back to the baseline.** At 4:00 AM Eastern (5:00 AM in summer) the CRM is restored: every record made, changed or deleted since the baseline is put back as it was. An hour later the applications' own record tables are emptied: the Submission Admin queue, the Discussion comments, the index of filed documents, survey links and answers, and the rest. The demonstration links of Marketing Management are put back at the same time. Nobody has to ask for it.

**The dates move with the calendar.** After each restore the training data's dates move forward by whole weeks, so a session that was "last week" at the baseline is still about a week ago, and no weekday changes. Names that contain a date, such as the campaign `September 2026 filings — Postcard`, keep their names.

**What every reset puts back.** Every training sign-in with its password: a password a trainee changes returns the next morning. Every team membership. Every record the room changed.

**What a reset never touches.** The applications' own training records (who took which course, their ticks and answers), which belong to real people. Each member's own preferences. Anything filed in document storage, and any email or calendar invitation that was sent: nothing can unsend them, which is why section 3's rule matters.

**Keeping a day's work overnight.** A session that runs over two days, or a review whose state must survive the night, needs the reset held. Ask the administrator who runs the training system; a CRM administrator sets the hold on the System Settings page, and it ends by itself on the date given.

**When the training data needs changing, do not fix it by hand.** A record corrected in the CRM is gone the next morning. Say what you need; it is added to the scripts that build the training data, and a new baseline is captured. **This guide and the baseline change together:** whoever captures a new baseline updates this guide's records, counts and baseline date the same day. The administrator's runbook is `SANDBOX-RESET.md`, section *A second training system*.

## 9. If something looks wrong

- Check the address bar begins `https://apps.businessmentorsassociation.org/` (section 2.5).
- Check Joe Mentor still has seven clients (section 2.6).
- If either is off, stop and ask for a restore rather than working around it.
- If a sign-in is refused, ask the administrator who runs the training system; do not use your own sign-in instead.
- If a page stops with a message that the sign-in changed, another window of the same browser has signed in as someone else. Close every private window and sign in again in a new one.

## 10. Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.5 | 12-20-26 22:47 | Claude (Claude Code, helper 142-baseline-gaps) | Topic 142, the two gaps of the baseline of 12-18-26 fixed in the training scripts (Doug's go 142.12): `Halstead Print Works` is Active, so Joe Mentor's seven read four Active, one On-Hold and two Completed (step 5.2.1); every client with sessions has one Scheduled a few days ahead, so Brightline's Overview shows the Next session callout and its eight sessions are seven Completed and one ahead (steps 5.2.2, 5.2.3, Stop 4 step 2). True from the new baseline captured by `prds/142-association-baseline/second-clean-night-run-sheet.md`; until that capture the baseline still holds the old state. |
| 0.4 | 12-19-26 11:20 | Claude (Claude Code, helper 142-baseline-docs) | Topic 142, task 7: every count read from the baseline captured 12-18-26 04:54 UTC, on the morning after the first nightly reset. The status note is removed and section 8 rewritten for the nightly reset (ruling TG2). Changed: Joe Mentor's seven clients by status; Brightline's sessions (no session ahead) and its thread (six messages, not five); ten mentors offered at Assign; the roster's statuses (19 Active, 3 Approved, one typed Member) and the testers' account; Cuyahoga's five sessions and four referred clients; 10 events; 18 leads; four Ambassador reports; no Chapter News item; the Submission Admin queue emptied nightly. The test records named as "to be removed" are gone. Every warning now names the next morning's reset. |
| 0.3 | 12-15-26 14:33 | Claude (Claude Code) | Section 4 no longer says a sign-in user name is also the person's email address: the coordinator's read of the Association's CRM on 12-15-26 found Joe Mentor's contact at `j.mentor@bma.test`. Section 4 now states only that each address is typed in the user name box to sign in; the contact's and mentor profile's email addresses are marked for the live check. |
| 0.2 | 12-15-26 14:32 | Claude (Claude Code) | Section 4 gives each training person's sign-in address beside their name, at Doug's word, 12-15-26 14:31: "In section 4, provide the email addresses for each of the signins in addition to their names. It is redundant, but this assuress they will remember each user/email." This reverses, for section 4 only, the plan's rule of no sign-in address. The addresses sit between two marker comments so the publishing step can leave them out; whether the public documentation site carries them is put to Doug at task 3. Step 2.3 gives Joe Mentor's address too, between the same two marker comments. Still no password. |
| 0.1 | 12-15-26 13:46 | Claude (Claude Code) | First draft, topic 138 task 1: written to the plan's outline and rulings TG2 to TG11, against the system as read on 12-15-26. Lines marked *To be confirmed* await the live check and the rehearsal. For Doug's review, title included. |
