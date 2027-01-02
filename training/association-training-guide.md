# Training sessions and demonstrations on the Association's system

Last Updated: 01-01-27 20:48 · Revision 0.15 — change log at the end.

**Approved by Doug, 12-15-26 and 12-19-26; not yet published.** The screens were read on the training system on 12-22-26, signed in as each training person, and most of them again on 12-23-26 and 12-31-26; the lines that did not match are corrected. A line marked *To be confirmed at the live check* or *To be confirmed at the rehearsal* is still open. A line marked *To change when decision 150.3 is settled* says what the screen shows today.

**The counts here are those of the clean copy saved in the evening of 01-01-27.** The counts of clients, sessions, mentors, partners, funders, gifts, events, campaigns and leads were checked against the records saved with that copy; the screens have not been read since. A line marked *To be read on screen on the clean copy of 01-02-27* rests on a figure only the screen shows.

## 1. About this guide

This guide lets a trainer give a training session on any core application, and lets a presenter give a demonstration to decision-makers, on the Business Mentors Association's training system. It assumes a trainer who has not used the applications before.

**The training system** is the Business Mentors Association's own applications and CRM (customer relationship management system, the database the applications read and write), used for training and demonstrations by every chapter. Every person and business in it is invented. It replaces crm-test, the Cleveland training system, which is to be shut down.

The guide has two parts:

- Part one, training by role: one walkthrough for each audience, plus one paragraph for each application that has its own course.
- Part two, the demonstration: one client's journey through the applications, for a prospective chapter's leaders or the Association's board, with a short version marked inside it.

**The baseline** is the saved copy of the training data that the training system is put back to. This guide names exact records and exact counts from the baseline. The guide and the baseline change together: when the training data changes, this guide changes the same day.

**Checked against the baseline captured 01-02-27 01:41 UTC** (`2027-01-02_014140`), the evening of 01-01-27 in Cleveland. The records, names and statuses were counted in the copy of the training data saved that evening. The screens were last read on the baseline before it, on 12-22-26, 12-23-26 and 12-31-26, signed in as the training person named; a line marked *To be confirmed* is still to be read.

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

- **You should see:** the sign-in page of the Business Mentors Association's applications, which names Business Mentors Association and has two boxes, **Username** and **Password**.
- **If not:** stop and note exactly what the window shows.
- **What it does:** opens the training system.

### 2.3 Sign in as Joe Mentor

- **Where:** the private window, the sign-in page, the **Username** box and the **Password** box.
- **Action:** type Joe Mentor's sign-in address, below, in the **Username** box; type his password, as an administrator gave it to you, in the **Password** box; press **Sign in**.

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
- **You should see:** Client Management opens in a new tab of the private window and lists ten clients, with `10 engagements` above the list: `Ashgrove Cabinetry`, `Brightline Bakehouse`, `Carter's Coffee Cart`, `Copperkettle Brewing`, `Fernwood Landscaping`, `Halstead Print Works`, `Lopez Landscaping`, `Marlow Pet Supply`, `Nightjar Studios` and `Verdigris Ceramics`. `Ashgrove Cabinetry` is Jim Beem's client; it is in Joe Mentor's list because Joe Mentor is its co-mentor, a second mentor who helps the assigned one.
- **If not:** if the list is empty, short or longer, stop. Do not work around it; ask for a restore (section 8).
- **What it does:** proves the training data is in its baseline state.

### 2.7 Sign out

- **Where:** the private window, Client Management's tab, the menu under Joe Mentor's name at the top right.
- **Action:** click **Sign Out**.
- **You should see:** the sign-in page.
- **If not:** close every private window; that ends the sign-in too.
- **What it does:** leaves the private window ready for the sign-in of your first walkthrough.

**If a list opens with fewer rows than this guide says,** or with a different `Filtered by:` line, a filter from an earlier session is still on, because each sign-in's filters are remembered and the reset does not clear them. Click **Clear** in that list's toolbar first, then count again.

**If a count is off** at any step of any walkthrough: stop, say to the room that the training data is not in its usual state, and carry on only with steps whose records are as this guide states. Afterwards, tell the administrator who runs the training system which record and which count were off.

## 3. What to tell the room

Say this at the start of every session, in these words:

> "This is a training system. Every person and business here is invented, and nothing you do reaches them. One rule: never type a real email address into this system."

Why the rule matters, for the trainer only. The training system is also a real chapter's system, so its shared mailbox, its document storage and its members' group are switched on. Every invented address ends `@bma.test`, a name reserved for testing that can never receive mail. The setting *Sandbox address domain* (System Settings, the **Platform** area, under *Training sandbox*; key `SANDBOX_ADDRESS_DOMAIN`) names that domain, and reads `bma.test`. The applications refuse to send to, share with, add to a group or put on a mailing list any address on it. A send to an invented address is refused with this message:

```
Not sent: <address> is an invented training address (on bma.test), and this system never sends to, shares with or lists one. System Settings → Platform → Training sandbox → Sandbox address domain.
```

A real address typed into the training system is not refused.

**Which training sign-ins can send from the shared mailbox.** The shared mailbox is the Association's real mailbox. Email written in these applications goes out from it:

- Client Administration, signed in as Kitty Cat.
- Mentor Administration, signed in as Mentor Admin.
- Submission Admin, signed in as Mark Marketing.

Email written in Client Management, Partner Management or Funder Management goes out as the training person's own invented address, which has no mailbox, so it cannot reach anyone. *To be confirmed at the live check: whether Marketing Management's email and text campaigns, signed in as Mark Marketing, can reach a real address.* (Read from `comms/quicksend.py` and `core/sandbox_addresses.py`.)

## 4. The sign-ins

Each audience has one training person. Nobody trains on their own sign-in: your own sign-in puts your real mailbox behind every Send button. Passwords are given by an administrator, are never written in this guide, and stay the same from session to session.

Each address below is what you type in the **Username** box to sign in. Every one of these sign-in user names ends `@bma.test`. The sign-in address is not always the address on the person's contact: Joe Mentor's contact shows `j.mentor@bma.test`, and his mentor profile shows `joe.mentor@bma.test`. Kitty Cat, Partner Manager and Sally Sponsor each show their sign-in address as both their chapter email and their personal email in Mentor Administration. Mentor Admin and Mark Marketing have no mentor profile.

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

### 5.1 Every member: the home page, My Profile, My Settings, the Directories, the training courses

**Duration:** *To be confirmed at the live check* (about 15 minutes expected). **Sign-in:** Joe Mentor. **Starting check:** section 2, steps 2.1 to 2.6.

**5.1.1 The home page**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page.
- **Action:** scroll slowly from the top of the home page to the bottom.
- **The room should see:** a row of applications at the top, with drop-down menus that include **Directories ▾**; then seven panels. On the left, from top to bottom: Chapter News, Reminders, My clients, My Analytics and Chapter Analytics. On the right: My Events and Chapter Events.
- **If not:** stop and note which panels show.
- **What it does:** shows the one page every member starts from.
- **Say:** "Everything you need today is on this page: your clients, your meetings, what needs you, and the chapter's news and events."

**5.1.2 My clients**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page, the **My clients** panel.
- **Action:** point to each row of the panel; click nothing.
- **The room should see:** `8 clients` beside the panel's title, and eight rows, each with its status: `Ashgrove Cabinetry` (marked *co-mentor*), `Brightline Bakehouse`, `Carter's Coffee Cart`, `Copperkettle Brewing`, `Fernwood Landscaping` and `Halstead Print Works`, all Active; `Lopez Landscaping`, Pending Acceptance; and `Nightjar Studios`, On-Hold. The two Completed clients are not shown here, which is why Client Management lists ten.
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
- **The room should see:** Joe Mentor's own settings, in seven panels: Text size, Date format, Password, My details, Notifications, Home page and My access. Notifications also lists the training reminders he turned off.
- **If not:** stop and note what opens.
- **What it does:** shows where a member sets their own preferences, including showing again a home page panel they hid.
- **Say:** "Your name, phone and photo are changed in My Profile; everything else about how the applications behave for you is here."

**5.1.5 The Directories**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page, the row of applications, **Directories ▾**.
- **Action:** click **Directories ▾**.
- **The room should see:** a menu with Companies, Contacts, Mentors and Partners.
- **If not:** stop and note the menu's entries.
- **What it does:** opens the menu of directories.
- **Say:** "Four directories: companies, contacts, mentors and partners."

**5.1.5a The Mentors directory**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the home page, the open **Directories ▾** menu.
- **Action:** click **Mentors**.
- **The room should see:** a grid of the chapter's 33 mentors and members.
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

**5.1.7 Training for this application**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management's tab, the menu under Joe Mentor's name at the top right.
- **Action:** click **Training for this application**.
- **The room should see:** the Training center, showing the three courses for Client Management: *Business Evaluation — the training demo*, *Mentor onboarding test* and *Training reminder test*. The last two are test courses.
- **If not:** stop and note what opens.
- **What it does:** shows where every member finds the courses for the application they are in.
- **Say:** "The menu under your name opens the courses for the application you are in."

### 5.2 Mentors

**Duration:** 30 to 40 minutes. **Sign-in:** Joe Mentor. **Starting check:** section 2, steps 2.1 to 2.6.

**5.2.1 The client list**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management, the list of clients.
- **Action:** click **Filter** in the toolbar above the list.
- **The room should see:** the filters open under the toolbar, with a Status filter; the list shows ten clients: six Active (`Ashgrove Cabinetry`, where Joe Mentor is co-mentor, `Brightline Bakehouse`, `Carter's Coffee Cart`, `Copperkettle Brewing`, `Fernwood Landscaping`, `Halstead Print Works`), one Pending Acceptance (`Lopez Landscaping`), one On-Hold (`Nightjar Studios`) and two Completed (`Marlow Pet Supply`, `Verdigris Ceramics`).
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
- **The room should see:** an email thread, "Cash-flow forecast for the new oven", with six messages between Joe Mentor and the client; the last is the client's, waiting for an answer.
- **If not:** stop and note what shows.
- **What it does:** shows that the email history lives on the record, not in one person's inbox.
- **Say:** "Email with your client is kept here, so nothing is lost if you are away."

**5.2.6 Details**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Details**.
- **The room should see:** every field filled in: the engagement across the top, then Company and Client Business Profile.
- **If not:** stop and note which fields are empty.
- **What it does:** shows what a complete client record looks like.
- **Say:** "This is a complete record; aim for this."

**5.2.7 The client's contacts**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the **Details** tab, **Client Contacts**.
- **Action:** scroll down to **Client Contacts**.
- **The room should see:** Dana Whitcomb, with a phone number, an email address and a city, and **Complete** under Agreements, which means all three agreements are accepted.
- **If not:** stop and note what shows.
- **What it does:** shows the client's people.
- **Say:** "The client's people and their agreements are here."

**5.2.8 Analytics**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Brightline Bakehouse — Mentoring`, the tab bar.
- **Action:** click **Analytics**.
- **The room should see:** the engagement's figures, worked out from its sessions: Sessions completed, 7; Days since last contact, 74 on 01-02-27 and up to six more later in a week (*To be read on screen on the clean copy of 01-02-27*); a chart of Sessions per month; and Recent sessions, with 8 records.
- **If not:** stop and note what shows.
- **What it does:** shows the record's own figures.
- **Say:** "These figures come from the sessions you record."

**5.2.9 A completed engagement (optional)**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** Client Management, the list of clients.
- **Action:** click the row `Marlow Pet Supply — Mentoring`.
- **The room should see:** a Completed engagement. Its Overview shows no **Next session** callout, because a finished client has no session ahead.
- **If not:** stop and note what opens.
- **What it does:** opens a finished relationship.
- **Say:** "This client has finished."

**5.2.9a Its sessions (optional)**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Marlow Pet Supply — Mentoring`, the tab bar.
- **Action:** click **Sessions**.
- **The room should see:** eleven sessions, all Completed.
- **If not:** stop and count what shows.
- **What it does:** shows what a finished relationship looks like.
- **Say:** "This is what a finished client looks like."

### 5.3 Client Administration (short)

**Duration:** about ten minutes, for a mixed audience. The trainer shows; nobody in the room types. New Client Administration staff take the course *Client Administration — assigning mentors to new clients* (40 minutes), opened in Client Administration from **Training for this application** in the menu under their name; it covers the Notes column, the right-click menu, reassigning and updating a request. **Sign-in:** Kitty Cat. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Kitty Cat, then step 5.3.1.

**5.3.1 The queue**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Client Administration**.
- **The room should see:** the list of engagements, with Status and Company columns. Four requests wait at **Submitted**: `Ember Lane Florists`, `Kestrel Fabrication`, `Pinehurst Tutoring` and `Quarry Street Coffee`.
- **If not:** stop and note the rows at Submitted.
- **What it does:** shows the requests waiting for a mentor.
- **Say:** "Every request for a mentor lands here."

**5.3.2 The mentors who may be offered**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`, the **Assign to mentor** column.
- **Action:** click the drop-down **Select a mentor…**.
- **The room should see:** thirteen mentors, those who are Active, accepting new clients and have a sign-in: Beatrice Nolan, Joe Mentor, Kitty Cat, Matt Mentor, Partner Manager, Sally Sponsor, Tara Bell, Tom Gold, Tommy Tranell, Tony Tiger, Victor Lane, Wally Walrus and Wendy Cho. Joe Mentor reads `Joe Mentor (capacity 0)`: he already has the seven clients he said he can take, and he can still be chosen.
- **If not:** stop and note what shows.
- **What it does:** opens the choice of mentor.
- **Say:** "A mentor is offered only if they are Active, accepting new clients and have a sign-in."

**5.3.2a Choose Joe Mentor**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`, the open drop-down.
- **Action:** click **Joe Mentor (capacity 0)**.
- **The room should see:** Joe Mentor's name in the drop-down. Nothing is assigned yet.
- **If not:** stop and note what shows.
- **What it does:** chooses the mentor.
- **Say:** "Choosing a name changes nothing until we press Assign."

**5.3.2b Press Assign**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`, under the drop-down.
- **Action:** click **Assign**.
- **The room should see:** a window that asks whether to assign `Ember Lane Florists — Mentoring` to Joe Mentor, with **Cancel** and **Assign**.
- **If not:** stop and note what shows.
- **What it does:** asks before anything changes.
- **Say:** "The application asks once more, because this changes who can see the client."

**5.3.2c Confirm the assignment**

**Warning: this step changes the training data.** It assigns a mentor to `Ember Lane Florists`, which changes that engagement and the mentor's records. It is undone by the next morning's reset (section 8). If another session uses the training system before then, ask the administrator who runs the training system for a restore after this one.

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the window that asks for confirmation.
- **Action:** click **Assign**.
- **The room should see:** after a wait of up to about 20 seconds, the row's status changes to **Pending Acceptance** and Joe Mentor's name shows on the row; an email window opens addressed to Joe Mentor, with an empty subject and an empty message to type into. *To change when decision 150.3 is settled: the email is meant to open filled in from the assignment template, which Kitty Cat's sign-in may not read today.*
- **If not:** stop and note what shows.
- **What it does:** gives the client a mentor.
- **Say:** "The mentor now sees this client in their own list."

**5.3.3 Close the email without sending**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the email window that opened.
- **Action:** click **Cancel**; never press **Send**.
- **The room should see:** the email window closes; nothing is sent.
- **If not:** stop. Never press Send here: Client Administration sends from the shared mailbox.
- **What it does:** shows the email without sending it.
- **Say:** "In real life you send this; it is what tells the mentor they have a new client."

**5.3.4 Review Mentors**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the toolbar.
- **Action:** click **Review Mentors**.
- **The room should see:** a window titled **Available Mentors**: the 22 Active mentors of 33, with their client counts.
- **If not:** if the line above the list is not `Filtered by: Status · 22 of 33 mentors`, click **Clear** in the window's toolbar; if it still differs, stop and note what opens.
- **What it does:** opens the list the mentor choice draws from.
- **Say:** "This is the list behind the choice of mentor."

**5.3.4a Sort by Last Assigned**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, Review Mentors, the column headings.
- **Action:** click the **Last Assigned** heading; click it again if the oldest date is not first.
- **The room should see:** each mentor with Active Clients, Available, Assigned (30d), Last Assigned and Lifetime; Tommy Tranell first, with the oldest date, then Partner Manager and Sally Sponsor; Joe Mentor's Last Assigned reads today, and his Available reads 0. Mentors never given a client come last, whichever way the column is sorted.
- **If not:** stop and note the columns.
- **What it does:** answers "who is due for a client?": the mentors at the top have waited longest, and those at the very bottom have never had one.
- **Say:** "The application writes this date every time a mentor is assigned here."

### 5.4 Mentor Administration

**Duration:** *To be confirmed at the live check* (about 15 minutes expected). **Sign-in:** Mentor Admin. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Mentor Admin, then step 5.4.1.

**5.4.1 The roster**

- **Sign-in:** Mentor Admin, in the private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Mentor Administration**.
- **The room should see:** 33 profiles: 22 Active, 3 Approved, 1 Provisional, 3 Candidate, 2 Paused, 1 Inactive and 1 Resigned. One, Angela Fournier, is typed Member, which means a member who does not mentor. One of the three Approved is Tess Tester, the account the testers sign in with; leave it alone.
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
- **The room should see:** a window titled **Mentor status check**, with one row for each of the 33 profiles: Status, Record (Complete or Incomplete), Login user, Mailbox and Members group. The training people read *training mentor, no email account* under Mailbox, which is correct here.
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
- **The room should see:** five sessions: four quarterly meetings, and one Ambassador Contact, a member's report of having introduced the partner to someone.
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
- **The room should see:** `4 referred clients` above the list, and four rows: `Ashgrove Cabinetry — Mentoring`, `Brightline Bakehouse — Mentoring`, `Riverbend Cycles — Mentoring` and `Salt & Sable Catering — Mentoring`. The list shows every client the partner sent, whoever mentors them; pressing a client that Partner Manager may not open shows a message that says so.
- **If not:** stop and note what shows.
- **What it does:** shows the clients the partner sent.
- **Say:** "This is how we show a partner what their referrals became."

**5.5.5 The Discussion pane**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** `Cuyahoga Small Business Alliance`, the **Overview** tab, the **Discussion** pane.
- **Action:** point to the pane; type nothing.
- **The room should see:** the Discussion pane, empty.
- **If not:** stop and note what shows.
- **What it does:** shows the staff's internal notes on the partner.
- **Say:** "Discussion is for staff only; the partner never sees it."

**5.5.6 The Filter panel**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** Partner Management, the list of partners, in its own browser tab.
- **Action:** click **Filter**.
- **The room should see:** a panel under the toolbar, with **Status** and **Manager** side by side.
- **If not:** stop and note what shows.
- **What it does:** opens every filter of the list.
- **Say:** "The list opens with every partner. This narrows it."

**5.5.7 My partners**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** Partner Management, the list of partners, in its own browser tab, the **Filter** panel, under **Manager**.
- **Action:** click **My partners**.
- **The room should see:** `Filtered by: Manager · 7 of 8 partners`. `Maple Ridge Enterprise Center` leaves the list, because Joe Mentor manages it.
- **If not:** stop and note the count and the partners shown.
- **What it does:** shows only the partners that name the signed-in person as Partner Manager or as an additional manager. The choice is off until it is picked, and it is remembered for the next visit, as every filter is.
- **Say:** "One click, and these are the partners I look after."

**5.5.8 Every partner again**

- **Sign-in:** Partner Manager, in the private window.
- **Where:** Partner Management, the list of partners, in its own browser tab, the toolbar.
- **Action:** click **Clear**, beside **Filter**.
- **The room should see:** every partner again, and no "Filtered by" in the toolbar.
- **If not:** stop and note what shows.
- **What it does:** turns every filter off, so the next person at this sign-in starts from the whole list.
- **Say:** "Clear brings the whole list back."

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

**5.6.4 The Filter panel**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** Funder Management, the list of funders, in its own browser tab.
- **Action:** click **Filter**.
- **The room should see:** a panel under the toolbar, with **Status** and **Manager** side by side.
- **If not:** stop and note what shows.
- **What it does:** opens every filter of the list.
- **Say:** "The list opens with every funder. This narrows it."

**5.6.5 My funders**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** Funder Management, the list of funders, in its own browser tab, the **Filter** panel, under **Manager**.
- **Action:** click **My funders**.
- **The room should see:** `Filtered by: Manager · 1 of 6 funders`, and `Harrowgate Family Trust` alone.
- **If not:** stop and note the count and the funders shown.
- **What it does:** shows only the funders that name the signed-in person as Funder Manager or as an additional manager. The choice is off until it is picked, and it is remembered for the next visit, as every filter is.
- **Say:** "One click, and these are the funders I look after."

**5.6.6 Every funder again**

- **Sign-in:** Sally Sponsor, in the private window.
- **Where:** Funder Management, the list of funders, in its own browser tab, the toolbar.
- **Action:** click **Clear**, beside **Filter**.
- **The room should see:** every funder again, and no "Filtered by" in the toolbar.
- **If not:** stop and note what shows.
- **What it does:** turns every filter off, so the next person at this sign-in starts from the whole list.
- **Say:** "Clear brings the whole list back."

### 5.7 Submission Admin

**Duration:** *To be confirmed at the live check* (about 10 minutes expected). **Sign-in:** Mark Marketing. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Mark Marketing, then step 5.7.1.

Submission Admin is the queue of everything that arrives through the public forms and the shared mailbox. Its records are kept in the applications' own database, which the nightly reset empties an hour after the CRM is put back (section 8).

**5.7.1 The queue**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** the home page, the row of applications, the **Marketing ▾** menu.
- **Action:** click **Submission Admin**.
- **The room should see:** the queue. It is emptied every morning, so it holds only what has arrived since: mail to the shared mailbox and anything sent through a public form that day. On the morning of 12-22-26 it was empty.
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
- **Where:** the home page, the row of applications, the **Marketing ▾** menu.
- **Action:** click **Event Administration**.
- **The room should see:** `Filtered by: Show · 9 of 10 events` above the list, and nine events: the five training workshops (`Pricing for Profit`, `Reading Your Own Financials`, `Marketing on a Shoestring`, `Hiring Your First Employee`, `AI Tools for Small Business`) and four QuickBooks classes. The tenth, `Business Association Welcome`, is Hidden, so the list leaves it out until you click **Filter**, then **Show everything**.
- **If not:** click **Clear** in the toolbar, because a filter from an earlier session may still be on; if the count still differs, stop and count what shows.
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

- **The room should see:** the public workshops and webinars page, listing the public events still to come. On the clean copy of 01-02-27 these are two: `QuickBooks for NonProfits` and `Hiring Your First Employee`, whose date is ahead again. *To be read on screen on the clean copy of 01-02-27.*
- **If not:** stop and note what shows.
- **What it does:** shows what the public sees.
- **Say:** "A ticked event appears here for the public, on the date the chapter chooses."

### 5.9 Marketing Management

**Duration:** *To be confirmed at the live check.* **Sign-in:** Mark Marketing. **Starting check:** section 2, steps 2.1 to 2.5, signed in as Mark Marketing, then step 5.9.1.

The baseline holds six campaigns and 18 leads: the seventeen of the demo records reference, and Tess Tester's, made by the testers' account.

**5.9.1 The Leads tab**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** the home page, the row of applications, the **Marketing ▾** menu.
- **Action:** click **Marketing Management**.
- **The room should see:** the **Leads** tab, with `18 leads` above the list. By the filter **Lead status** they are 9 Qualified, 4 Unqualified, 1 Disqualified and 4 Converted; the list itself shows a Level for each lead, not this status.
- **If not:** click **Clear** in the toolbar, because a filter from an earlier session may still be on; if the count still differs, stop and note what shows.
- **What it does:** opens the list of businesses the chapter is reaching out to. When a gold **+ New lead** button shows above the list, it adds one business by hand. The button shows only once the CRM's Lead Source list has the choice "Entered by hand"; without it, the list is the same and no button shows.
- **Say:** "A lead is a business we have not yet spoken to."

**5.9.2 The campaigns**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** Marketing Management, the tab bar.
- **Action:** click **Campaigns**.
- **The room should see:** the list of six campaigns.
- **If not:** stop and note what shows.
- **What it does:** opens the chapter's campaigns.
- **Say:** "A campaign is one mailing, one round of calls or one set of messages."

**5.9.2a A finished postcard campaign**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** Marketing Management, the **Campaigns** tab.
- **Action:** click the campaign `September 2026 filings — Postcard`.
- **The room should see:** the campaign's **Overview** tab, marked Complete.
- **If not:** stop and note what shows.
- **What it does:** opens a postcard campaign that has finished.
- **Say:** "This mailing is finished, so we can see what it did."

**5.9.2b Its cards**

- **Sign-in:** Mark Marketing, in the private window.
- **Where:** `September 2026 filings — Postcard`, the tab bar.
- **Action:** click **Recipients**.
- **The room should see:** five cards. By Status, Outcome and Scans they read: `Lakeshore Tile & Stone`, Delivered, Scanned, 2; `Marigold Pet Grooming`, Delivered, never scanned; `Northcoast Drone Services`, Returned; `Tremont Coffee Roasters`, Delivered, Scanned, 1; and `Ohio City Bike Works`, Sent, with no delivery report yet.
- **If not:** stop and note what shows.
- **What it does:** shows what happened to each card.
- **Say:** "Each card tells us whether it arrived and whether it was scanned."

**Never press a Send, Sign off or Build the list button in this walkthrough.** Build the list mails nothing, but it plans cards, which changes the training data until the next morning's reset.

### 5.10 Applications taught by a course

Each application below has a course served inside the applications. A course is opened in that application, from **Training for this application** in the menu under the person's name. Give the course as written; this guide adds only the sign-in and the audience.

- **Client Administration.** Course *Client Administration — assigning mentors to new clients*, 40 minutes, for Client Administration staff. Sign-in: Kitty Cat. Section 5.3 is the short version for a mixed audience.
- **Mentor Administration.** Course *Mentor Administration — from applicant to active mentor*, 60 minutes, for Mentor Administration staff. Sign-in: Mentor Admin. Section 5.4 is the short version.
- **Analytics, reading.** Course *Analytics — reading the dashboards*, 25 minutes, for the Analytics Admin Team. Sign-in: Mark Marketing (the training system's Analytics author).
- **Analytics, building.** Course *Analytics — building metrics and pages*, 60 minutes, for analytics authors. Sign-in: Mark Marketing.
- **The Ambassador Program.** Course *The Ambassador Program — demo*, 25 minutes, for members and the Ambassador program team. Sign-ins: Joe Mentor as the member, and Mark Marketing for the program team, who has **Ambassador Review** under **Marketing ▾**. Mark Marketing cannot log an activity. The training data holds four Ambassador reports, all Joe Mentor's: a post liked or shared, a community introduction, an event attended on the chapter's behalf, and a referral.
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

The form does not go to its next step until the required boxes, marked with a red star, are filled, so the presenter fills them with the invented values below. Nothing is saved until **Submit Request** is pressed, and it is never pressed.

**Stop 1, step 2: fill in About You**

- **Sign-in:** none; the private window, signed out.
- **Where:** the client intake form, the **About You** step.
- **Action:** type or paste each value below in the box it names.

First Name:

```
Training
```

Last Name:

```
Example
```

Email Address:

```
training.example@bma.test
```

Confirm Email:

```
training.example@bma.test
```

Phone Number:

```
2165550100
```

Zip Code:

```
44113
```

- **The room should see:** the six required boxes filled.
- **If not:** check that each box with a red star has its value.
- **What it does:** gives the form what its first step requires.
- **Say:** "The first page asks only who you are and how to reach you."

**Stop 1, step 3: go to Your Mentoring Request**

- **Sign-in:** none; the private window, signed out.
- **Where:** the client intake form, the **About You** step, the bottom of the form.
- **Action:** click **Next**.
- **The room should see:** the **Your Mentoring Request** step.
- **If not:** the form names what is missing, in the words "Please complete the highlighted fields before continuing."; fill the boxes outlined in red and click **Next** again.
- **What it does:** opens the second step.
- **Say:** "Then we ask what they need help with."

**Stop 1, step 4: choose an area**

- **Sign-in:** none; the private window, signed out.
- **Where:** the client intake form, the **Your Mentoring Request** step, **Area(s) of Mentoring**.
- **Action:** tick **Accounting**.
- **The room should see:** the box beside Accounting ticked.
- **If not:** type the word in the *Filter areas…* box, then tick it.
- **What it does:** fills the first of this step's two required answers.
- **Say:** "They tick every area they want help with."

**Stop 1, step 5: describe the need**

- **Sign-in:** none; the private window, signed out.
- **Where:** the client intake form, the **Your Mentoring Request** step, the box **Describe Your Mentoring Needs**.
- **Action:** paste the text below in the box.

Describe Your Mentoring Needs:

```
Training walk-through; not submitted.
```

- **The room should see:** the text in the box.
- **If not:** click in the box and paste again.
- **What it does:** fills the second required answer.
- **Say:** "And they tell us in their own words."

**Stop 1, step 6: go to Your Business**

- **Sign-in:** none; the private window, signed out.
- **Where:** the client intake form, the **Your Mentoring Request** step, the bottom of the form.
- **Action:** click **Next**.
- **The room should see:** the **Your Business** step.
- **If not:** read the message in red above the buttons, and fill what it names.
- **What it does:** opens the third step.
- **Say:** "Next, a little about the business."

**Stop 1, step 7: choose the business stage**

- **Sign-in:** none; the private window, signed out.
- **Where:** the client intake form, the **Your Business** step, the drop-down **Business Stage**.
- **Action:** choose **Pre-Startup**.
- **The room should see:** Pre-Startup in the drop-down.
- **If not:** open the drop-down again and choose it.
- **What it does:** fills the only required answer of this step.
- **Say:** "Someone with only an idea can ask for a mentor too."

**Stop 1, step 8: go to Review & Submit**

- **Sign-in:** none; the private window, signed out.
- **Where:** the client intake form, the **Your Business** step, the bottom of the form.
- **Action:** click **Next**. Never press **Submit Request**.
- **The room should see:** the **Review & Submit** step, listing the answers given; below them two consent boxes, for marketing communication and for text messages, and one required box, marked with a red star, agreeing to the Client Code of Conduct, Terms of Use and Privacy Policy; and the button **Submit Request** at the bottom. Tick none of the boxes.
- **If not:** stop moving forward; show the steps already open.
- **What it does:** shows the whole form without making a record.
- **Say:** "When the business presses Submit Request, the request reaches our staff in minutes. Here is one that already has."

### 6.3 Stop 2: the request arrives (*Short version*)

- **Sign-in:** Kitty Cat, in a new private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Client Administration**.
- **The room should see:** the request from `Ember Lane Florists` waiting at **Submitted**, with three others.
- **If not:** stop and note the rows at Submitted.
- **What it does:** shows the request as staff see it.
- **Say:** "This request came through the same form. Our staff now choose a mentor."

### 6.4 Stop 3: a mentor is assigned (*Short version*)

**Warning: step 6 of this stop changes the training data.** It assigns a mentor to `Ember Lane Florists`, which is undone by the next morning's reset (section 8).

**Stop 3, step 1: Review Mentors**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the toolbar.
- **Action:** click **Review Mentors**.
- **The room should see:** a window titled **Available Mentors**, listing each mentor with Active Clients, Assigned (30d), Last Assigned and Lifetime.
- **If not:** stop and note what opens.
- **What it does:** shows who is free and who has waited longest.
- **Say:** "Before choosing, the staff see who is free and who is due for a client."

**Stop 3, step 2: close Review Mentors**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the **Available Mentors** window.
- **Action:** click **Close**.
- **The room should see:** the list of engagements again.
- **If not:** stop and note what shows.
- **What it does:** returns to the request.
- **Say:** "Now we give Ember Lane Florists its mentor."

**Stop 3, step 3: the mentors who may be offered**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`, the **Assign to mentor** column.
- **Action:** click the drop-down **Select a mentor…**.
- **The room should see:** thirteen mentors who may be offered, Joe Mentor among them. Joe Mentor reads `Joe Mentor (capacity 0)`: he already has the seven clients he said he can take, and he can still be chosen.
- **If not:** stop and note what shows.
- **What it does:** opens the choice of mentor.
- **Say:** "Only mentors who are active and taking clients are offered."

**Stop 3, step 4: choose Joe Mentor**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`, the open drop-down.
- **Action:** click **Joe Mentor (capacity 0)**.
- **The room should see:** Joe Mentor's name in the drop-down.
- **If not:** stop and note what shows.
- **What it does:** chooses the mentor.
- **Say:** "We choose Joe Mentor."

**Stop 3, step 5: press Assign**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the row for `Ember Lane Florists`, under the drop-down.
- **Action:** click **Assign**.
- **The room should see:** a window that asks for confirmation, with **Cancel** and **Assign**.
- **If not:** stop and note what shows.
- **What it does:** asks before anything changes.
- **Say:** "The application asks before it hands a client over."

**Stop 3, step 6: confirm**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the window that asks for confirmation.
- **Action:** click **Assign**.
- **The room should see:** after a wait of up to about 20 seconds, the status **Pending Acceptance** and Joe Mentor's name on the row, and an email window addressed to Joe Mentor, its subject and message empty. *To change when decision 150.3 is settled.*
- **If not:** stop and note what shows.
- **What it does:** gives the client a mentor.
- **Say:** "The mentor is told by email."

**Stop 3, step 7: close the email without sending**

- **Sign-in:** Kitty Cat, in the private window.
- **Where:** Client Administration, the email window.
- **Action:** click **Cancel**; never press **Send**.
- **The room should see:** the email window closes; nothing is sent.
- **If not:** stop. Never press Send here: Client Administration sends from the shared mailbox.
- **What it does:** keeps the demonstration from sending email.
- **Say:** "In real life the staff press Send."

### 6.5 Stop 4: the mentor's work (*Short version*)

**Stop 4, step 1: the mentor's list**

- **Sign-in:** Joe Mentor, in a new private window.
- **Where:** the home page, the row of applications.
- **Action:** click **Client Management**.
- **The room should see:** Joe Mentor's list, now with eleven clients; `Ember Lane Florists` is in it at **Pending Acceptance**, as `Lopez Landscaping` is too, with the buttons **Accept** and **Decline**. Press neither.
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
- **The room should see:** the four clients this partner sent, `Brightline Bakehouse — Mentoring` among them; the others are `Ashgrove Cabinetry — Mentoring`, `Riverbend Cycles — Mentoring` and `Salt & Sable Catering — Mentoring`.
- **If not:** stop and note what shows.
- **What it does:** shows the partner what its referrals became.
- **Say:** "The partner sees what its referrals became."

### 6.7 Stop 5: a finished engagement

**Stop 5, step 1: Marlow Pet Supply**

- **Sign-in:** Joe Mentor, in a new private window.
- **Where:** Client Management, the list of clients.
- **Action:** click `Marlow Pet Supply — Mentoring`.
- **The room should see:** a Completed engagement. Its Overview shows no **Next session** callout, because a finished client has no session ahead.
- **If not:** stop and note what opens.
- **What it does:** shows the end of a client's journey.
- **Say:** "This client has finished."

**Stop 5, step 2: the sessions**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** `Marlow Pet Supply — Mentoring`, the tab bar.
- **Action:** click **Sessions**.
- **The room should see:** eleven sessions, all Completed.
- **If not:** stop and count what shows.
- **What it does:** shows the whole relationship.
- **Say:** "Eleven meetings held, and the client is on their own feet."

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
- **Where:** the home page, the row of applications, the **Marketing ▾** menu.
- **Action:** click **Event Administration**.
- **The room should see:** nine of the chapter's ten events; the tenth is Hidden.
- **If not:** click **Clear** in the toolbar; if the count still differs, stop and note what shows.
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

Marketing Management's finished postcard campaign may be shown here too: section 5.9, steps 5.9.1 to 5.9.2b.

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
- **The room should see:** the engagement's figures, worked out from its sessions: Sessions completed, 7; Days since last contact, 74 on 01-02-27 and up to six more later in a week (*To be read on screen on the clean copy of 01-02-27*); a chart of Sessions per month; and Recent sessions, with 8 records.
- **If not:** stop and note what shows.
- **What it does:** shows that the figures come from the work recorded.
- **Say:** "Nobody fills in a report: the figures come from the meetings the mentors record."

**Stop 6, step 3: the chapter's figures**

- **Sign-in:** Joe Mentor, in the private window.
- **Where:** the private window, the tab that holds the home page, the **Chapter Analytics** panel.
- **Action:** scroll down the home page to the **Chapter Analytics** panel.
- **The room should see:** the chapter's figures: clients served, sessions held and hours mentored this year, active mentors, and active client engagements. *To be read on screen on the clean copy of 01-02-27.* The figures of 12-22-26 no longer hold, because this copy has more clients, sessions and mentors. They can differ a little on another day, because the training data's dates move.
- **If not:** stop and note what shows.
- **What it does:** shows the whole chapter's work in one place.
- **Say:** "And this is the whole chapter, the same figures the board reads."

## 7. Appendix: the tour

If someone asks about an application off the journey's path, open it with the sign-in named.

- **The home page, My Profile, My Settings and the Directories.** Sign in as Joe Mentor; section 5.1 covers them.
- **Mentor Administration.** Sign in as Mentor Admin; open `Joe Mentor` for a complete profile and `Claudia Reinhart` for an incomplete one (section 5.4).
- **Submission Admin.** Sign in as Mark Marketing; show the queue and send nothing (section 5.7).
- **My Email.** One inbox across every record a member handles. Sign in as Joe Mentor; click **My Email**. It shows two conversations: "Cash-flow forecast for the new oven", with `Brightline Bakehouse`, and "Prices for the larger drinks", with `Carter's Coffee Cart`.
- **The Directories' other grids.** Sign in as Joe Mentor; **Directories ▾**, then Companies, Contacts or Partners.
- **Analytics, the application.** Sign in as Mark Marketing; click **Analytics** (under **Marketing ▾**). The Analytics courses are the guided version.
- **The Ambassador Program.** Members log how they spread the word. Sign in as Joe Mentor, whose four reports are in the training data; the course is the guided version.
- **Chapter News.** Sign in as Mark Marketing to publish; every member reads it on the home page. The training data holds no item.
- **Business Evaluation and feedback surveys.** A free evaluation a mentor offers a new client, and the surveys clients answer. The training data holds no survey responses, so the screens open empty; the course is the guided version.
- **Server Administration and User Administration.** For the System Management Team and CRM administrators; no training person opens them. Describe them; do not open them.
- **The Training center.** Every member opens it from **Training for this application**, in the menu under their name; section 5.1.7.

## 8. How the reset works, and when the training data needs changing

**Every morning the training system is put back to the baseline.** At 4:00 AM Eastern (5:00 AM in summer) the CRM is restored: every record made, changed or deleted since the baseline is put back as it was. An hour later the applications' own record tables are emptied: the Submission Admin queue, the Discussion comments, the index of filed documents, survey links and answers, and the rest. The demonstration links of Marketing Management are put back at the same time. Nobody has to ask for it.

**The dates move with the calendar.** After each restore the training data's dates move forward by whole weeks, so a session that was "last week" at the baseline is still about a week ago, and no weekday changes. Names that contain a date, such as the campaign `September 2026 filings — Postcard`, keep their names.

**What every reset puts back.** Every training sign-in with its password: a password a trainee changes returns the next morning. Every team membership. Every record the room changed.

**What a reset never touches.** The applications' own training records (who took which course, their ticks and answers), which belong to real people. Each member's own preferences. Anything filed in document storage, and any email or calendar invitation that was sent: nothing can unsend them, which is why section 3's rule matters.

**Keeping a day's work overnight.** A session that runs over two days, or a review whose state must survive the night, needs the reset held. Ask the administrator who runs the training system; a CRM administrator sets the hold on the System Settings page, and it ends by itself on the date given.

**When the training data needs changing, do not fix it by hand.** A record corrected in the CRM is gone the next morning. Say what you need; it is added to the scripts that build the training data, and a new baseline is captured. **This guide and the baseline change together:** whoever captures a new baseline updates this guide's records, counts and baseline date the same day. The administrator's runbook is `SANDBOX-RESET.md`, section *A second training system*.

## 9. If something looks wrong

- Check the address bar begins `https://apps.businessmentorsassociation.org/` (section 2.5).
- Check that Joe Mentor's Client Management still lists ten clients (section 2.6). After `Ember Lane Florists` has been assigned that day, it lists eleven.
- If either is off, stop and ask for a restore rather than working around it.
- If a sign-in is refused, ask the administrator who runs the training system; do not use your own sign-in instead.
- If a page stops with a message that the sign-in changed, another window of the same browser has signed in as someone else. Close every private window and sign in again in a new one.

## 10. Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.15 | 01-01-27 20:48 | Claude (Claude Code, helper 138-counts) | Topics 138 and 152, after the clean night of 01-01-27 (`coordination/sittings/2027-01-01-clean-night-report.md`): the baseline is `2027-01-02_014140`. The counts of 0.13 (clients, sessions, mentors, partners, funders, gifts, events, campaigns, leads) checked against the records saved with that copy; none was wrong. Changed: Brightline's days since last contact, 74 on 01-02-27, worked out from the record (5.2.8; Stop 6, step 2); the public page lists two events, worked out from the records (5.8.3); the chapter's figures of 12-22-26 (12, 47, 47, 18 and 11) removed until they are read on screen (Stop 6, step 3). |
| 0.14 | 01-01-27 01:15 | Claude (Claude Code, helper release-0.528.0) | Topic 155: step 5.9.1 names the **+ New lead** button and says when it shows. Read from the code, not from the screen. The figure of 18 leads does not change. |
| 0.13 | 12-31-26 15:53 | Claude (Claude Code, helper release-0.527.1) | Topic 152 (Doug's answer 152.2) and `OPEN-ITEMS.md` #150 (8), written 12-29-26 as another 0.9 and joined here to the corrections of 0.9 to 0.12. Joe Mentor gains `Lopez Landscaping` and `Carter's Coffee Cart`, so his lists read ten, My clients eight, and his limit is seven (he still reads capacity 0). Six more mentors: the rosters read 33, 22 of them Active (also in 5.3.4's `Filtered by:` line), and thirteen may be offered a client. The finished client `Marlow Pet Supply` has no session ahead: no callout, eleven sessions (5.2.9, 5.2.9a, Stop 5). My Email shows two conversations. The line under the approval says from which copy the counts hold. |
| 0.12 | 12-31-26 14:23 | Claude (Claude Code, tester sitting-12-31) | Topics 138 and 150: the four referred clients (5.5.4; 6.6 step 3) read on the training system at release 0.526.0, as Partner Manager. The words were right; only the *To be confirmed* marks are removed. |
| 0.11 | 12-31-26 14:17 | Claude (Claude Code, tester sitting-12-31) | Topic 138, corrected from the readings of 12-23-26 and 12-31-26 (`coordination/sittings/2026-12-23-report.md`, `coordination/sittings/2026-12-31-report.md`). The refusal message begins "Not sent: " (section 3). Section 4 gives the addresses three more training people show. What to do when a remembered filter changes a list's count (section 2; 5.3.4, 5.8.1, 5.9.1, 6.9 step 1). Review & Submit's three boxes (6.2 step 8). Lines now confirmed lose their *To be confirmed* mark: the refusal (section 3), *My partners* (5.5.7), *My funders* (5.6.5) and the Mentor Administration course (5.10). |
| 0.10 | 12-31-26 13:46 | Claude (Claude Code, helper 150-sitting-faults) | Topic 150: Partner Manager's Referred Clients shows all four clients Cuyahoga sent (5.5.4; 6.6 step 3). True on the training system once the release that carries it is live; read from the training data, not from the screen, and marked for the live check. |
| 0.9 | 12-29-26 13:24 | Claude (Claude Code, helper 164-reminder-guides) | Step 5.2.5: the thread no longer shows in the home page's Reminders, which stopped listing emails (#164, ruling DR3). Read from the code, not from the screen. |
| 0.8 | 12-22-26 13:09 | Claude (Claude Code, helper 154-my-partners) | Topic 154: the Manager filter of the two lists, *My partners* (steps 5.5.6 to 5.5.8) and *My funders* (steps 5.6.4 to 5.6.6). True on the training system once the release that carries it is live. The two counts are read from the training scripts, not from the screen, and are marked for the live check. |
| 0.7 | 12-22-26 10:29 | Claude (Claude Code, helper 138-guide-corrections) | Fitted to the repairs of topic 150 (commit `00cb4440`); true on the training system once their release is live. The refusal message names Platform, Training sandbox. Step 5.3.3a, the reload, is removed: Review Mentors is read again after an assignment, and Joe Mentor's Available reads 0 (5.3.4a). What the room sees today, marked to change with Doug's decisions: the assignment email opens empty (5.3.2c, Stop 3 step 6; 150.3), and Partner Manager sees one referred client (5.5.4, 6.6 step 3; 150.2). |
| 0.6 | 12-22-26 10:26 | Claude (Claude Code, helper 138-guide-corrections) | Topic 138, corrected against the live check of 12-22-26 (`coordination/sittings/2026-12-22-day-report.md`, T-12-22-D2). The status line no longer says Draft; the baseline is `2026-12-22_044404`. Joe Mentor's Client Management lists eight clients, five Active, `Ashgrove Cabinetry` as co-mentor, and My clients shows six. The assignment is a drop-down, then Assign, then a confirmation (steps 5.3.2 to 5.3.2c; Stop 3 steps 3 to 7). New step 5.3.3a reloads the page; mentors never given a client sort last. Details comes before the client's contacts, which are on it (5.2.6, 5.2.7). The training courses open from the menu under the person's name. Mark Marketing's applications are under Marketing ▾. Nine of ten events show. The postcard campaign is three steps, its cards on Recipients (5.9.2 to 5.9.2b). Stop 1 gives the values the form needs before Next works (steps 2 to 8). `Marlow Pet Supply` reads eleven sessions Completed and one Scheduled. Sandbox address domain is in the Platform area. The Mentor Administration course is added to section 5.10. Confirmed lines lose their *To be confirmed* mark. Left as they were, still being diagnosed: Referred Clients (5.5.4, 6.6) and the assignment email's template wording (now 5.3.2c). |
| 0.5 | 12-20-26 22:47 | Claude (Claude Code, helper 142-baseline-gaps) | Topic 142, the two gaps of the baseline of 12-18-26 fixed in the training scripts (Doug's go 142.12): `Halstead Print Works` is Active, so Joe Mentor's seven read four Active, one On-Hold and two Completed (step 5.2.1); every client with sessions has one Scheduled a few days ahead, so Brightline's Overview shows the Next session callout and its eight sessions are seven Completed and one ahead (steps 5.2.2, 5.2.3, Stop 4 step 2). True from the new baseline captured by `prds/142-association-baseline/second-clean-night-run-sheet.md`; until that capture the baseline still holds the old state. |
| 0.4 | 12-19-26 11:20 | Claude (Claude Code, helper 142-baseline-docs) | Topic 142, task 7: every count read from the baseline captured 12-18-26 04:54 UTC, on the morning after the first nightly reset. The status note is removed and section 8 rewritten for the nightly reset (ruling TG2). Changed: Joe Mentor's seven clients by status; Brightline's sessions (no session ahead) and its thread (six messages, not five); ten mentors offered at Assign; the roster's statuses (19 Active, 3 Approved, one typed Member) and the testers' account; Cuyahoga's five sessions and four referred clients; 10 events; 18 leads; four Ambassador reports; no Chapter News item; the Submission Admin queue emptied nightly. The test records named as "to be removed" are gone. Every warning now names the next morning's reset. |
| 0.3 | 12-15-26 14:33 | Claude (Claude Code) | Section 4 no longer says a sign-in user name is also the person's email address: the coordinator's read of the Association's CRM on 12-15-26 found Joe Mentor's contact at `j.mentor@bma.test`. Section 4 now states only that each address is typed in the user name box to sign in; the contact's and mentor profile's email addresses are marked for the live check. |
| 0.2 | 12-15-26 14:32 | Claude (Claude Code) | Section 4 gives each training person's sign-in address beside their name, at Doug's word, 12-15-26 14:31: "In section 4, provide the email addresses for each of the signins in addition to their names. It is redundant, but this assuress they will remember each user/email." This reverses, for section 4 only, the plan's rule of no sign-in address. The addresses sit between two marker comments so the publishing step can leave them out; whether the public documentation site carries them is put to Doug at task 3. Step 2.3 gives Joe Mentor's address too, between the same two marker comments. Still no password. |
| 0.1 | 12-15-26 13:46 | Claude (Claude Code) | First draft, topic 138 task 1: written to the plan's outline and rulings TG2 to TG11, against the system as read on 12-15-26. Lines marked *To be confirmed* await the live check and the rehearsal. For Doug's review, title included. |
