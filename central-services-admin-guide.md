# Central services: guide for administrators, the support team and the committee

Last Updated: 12-24-26 00:55 · Revision 0.3 — draft for Doug's review; see change log at the end.

## What this guide covers

Central services is the Association's own system for every chapter. Its first service takes the problems and ideas that members report from Help in their chapter's application, and gives the support team and the committee one place to sort, schedule and close them. Members' own side is in the member guide, *Central services: reporting problems and ideas*.

This guide is for three groups: the central services administrators, who manage chapters and people; the support team, who triage reports and talk to reporters; and the committee, who decide what is built and when. A last, short section is for whoever holds the Association's DigitalOcean account.

## Open Central services

Every officer of central services is a member of a chapter, and signs in through that chapter's application. There is no separate sign-in.

1. Sign in to your own chapter's application.
2. On the home page, click **Central services**. It is a tile, or a link in the row of applications at the top. If you see several administration applications, it is under **System Admin ▾**.

Central services opens in its own browser tab. The line under the header says which chapter you came from and which role you hold, such as "Your central services role: Support team."

The tile appears only when your chapter is enrolled with central services (see "How a chapter enrolls"). Your visit lasts two hours. After that, click it again. If your chapter sign-in has ended, or your chapter account was deleted, the tile opens nothing, and your central role goes with it until an administrator grants it again.

## The roles

Every person who opens Central services is listed on the **People** tab the first time they arrive. A person holds one or more of these roles.

**Member** is everyone's starting role. A member sees a short page that points to Help and to **My reports** in their own chapter's application. A member sees no tabs.

**Administrator** manages the chapters and the people list. An administrator sees all five tabs: **Reports**, **Review**, **Chapters**, **People** and **History**. The Administrator role on its own shows no reports. The **Reports** and **Review** tabs say so, and an administrator who also works reports grants themselves **Support team** or **Committee** on the **People** tab.

**Support team** sees every report in full on the **Reports** and **Review** tabs. The support team triages new reports, writes the one-line summary members read, sets the priority, asks the reporter questions, closes reports that need no work, and marks reports **Fixed** or **Built** when the release ships.

**Committee** sees every report in full on the same tabs. The committee approves and declines ideas, schedules problems and plans ideas for a release, and moves a target release that slips.

A person may hold several roles. A person on both the support team and the committee can make every move on a report. A person without the Administrator role who clicks **Chapters**, **People** or **History** is told those tabs are for administrators.

Who sees a report's full details matters. A report's own words, its screenshot, its page address and its error lines can show client details. Only the reporter, the support team and the committee see them. Every other member sees a triaged report by its one-line summary only.

## The Chapters tab

The **Chapters** tab lists every chapter central services knows. Each row shows **Chapter**, **Abbreviation**, **Status**, **Version**, **Release**, **Last heard from**, **Application address** and **Enrollment**. Click a row to choose it. Click the chapter's name, or choose the row and click **View chapter**, to open the chapter's page.

A chapter's page shows four panels: **Chapter**, **What the chapter last sent**, **Enrollment** and **Support contacts**. **What the chapter last sent** shows when central services last heard from the chapter and which version it runs. That version is how a report says whether a fix is live at each chapter.

### Add a chapter

1. Click **Add a chapter**.
2. Fill in **Name**, which is required, such as Cleveland Business Mentors.
3. Fill in **Abbreviation**, such as CBM, and **Short name**, such as Cleveland.
4. Fill in **Application address** and **CRM address**.
5. To add a support contact, click **Add a contact** and fill in **Name**, **Role**, **Email** and **Phone**. Click **Remove** to take a contact out.
6. Click **Add chapter**.

The chapter's page opens. The new chapter's status is **Enrolling**. To change the details later, click **Edit** on the chapter's page, change what you need, and click **Save**.

### Issue an enrollment code

A chapter's application proves which chapter it is with a code you issue once.

1. Open the chapter's page, or choose its row on the **Chapters** tab.
2. Click **Other Actions ▾** and choose **Issue an enrollment code**.
3. Click **Issue code**.

The pop-up **Enrollment code for** the chapter shows the code once. Click **Copy** beside it, and give it to the chapter's administrator. The same pop-up shows the central system's web address and the three System Settings rows the chapter sets, with a **Copy** button for the address. For the Association's second connection the setting names are different: see "The Association: Production and Testing".

The code works once, for 3 days. Issuing a new code stops an earlier unused one. A code can be issued only to a chapter that is not enrolled, not suspended and not marked as left. To give an enrolled chapter a new code, revoke its token first.

### Revoke, suspend, restore and mark as left

Each of these is under **Other Actions ▾**, on the chapter's page or on the chosen row. Each asks you to confirm.

**Revoke the token** cuts off one chapter's application at once. The chapter must enroll again with a new code. An enrolled chapter returns to **Enrolling**. Use it when a chapter's token may be in the wrong hands.

**Suspend** refuses every request from the chapter's application until you restore it. The chapter keeps its token, so it needs no new code. Its members cannot open Central services, and their reports wait at the chapter.

**Restore** serves a suspended chapter again at once. A chapter that had left returns as **Enrolling** and needs a new enrollment code.

**Mark as left** records that a chapter has left the network. Its token is revoked and any waiting code stops working. You can restore it later.

### What each status means

**Enrolling**: the chapter is listed but holds no working token. Either it has not used its code yet, or its token was revoked. The **Enrollment** column says which, such as "An enrollment code is waiting to be used." or "The enrollment code expired. Issue a new one."

**Active**: the chapter is enrolled. Its application checks in every few minutes, and its members can open Central services and send reports.

**Suspended**: the chapter keeps its token, but every request is refused until you restore it.

**Left the network**: the chapter has left. Its token is revoked.

Every request from a chapter is refused or served according to its status at that moment. A person from a suspended chapter, or from one that has left, is refused on their next click.

## How a chapter enrolls

The chapter's own CRM administrator does this, in the chapter's application.

1. Open **System Settings** and stay on the **Settings** tab.
2. Type central into the search box, **Search settings** (**Filter settings…** in version 0.461.0). You need only the three rows named in steps 3 to 5. Leave every other **Central services** row as it is. **Central services** and **Central services — the central system alone** are for the central system, never for a chapter. The rows with the word **production** or **Production** are for the Association only.
3. Click **Central services — central system's web address**. In the pop-up, enter https://central.businessmentorsassociation.org in **Value**, give a reason in **Reason**, and click **Save**.
4. Click **Central services — enrollment code**, enter the code the central administrator issued in **Value**, give a reason, and click **Save**.
5. Click **Central services — this chapter's connection**, choose **On** in **Value**, give a reason, and click **Save**.
6. Wait one minute. Open the **Feature readiness** tab and find the card **Central services — this chapter's connection**.
7. Click **Check now**. The card reads **Enrolled as** the chapter's name.

The chapter's application sends the code within a minute, or at once with **Check now**. Once the code is used, it is cleared from System Settings. The card then says the chapter is enrolled and when central services last heard from it. On the central side, the chapter's status becomes **Active**.

From then on, the chapter's members see the **Central services** tile and the **My reports** tile on their home page, and Help's **Report a defect** and **Request an enhancement** send reports to central services. The card also says how many reports are waiting to be sent. **Check now** sends them all at once.

A token is only ever sent to the address it came from. If the chapter changes the central system's web address, it needs a new enrollment code.

## The Association: Production and Testing

This part is about one application only, the Association's test system. No other chapter ever shows any of it.

There are two central systems. **Production** is the one this guide describes, with the real reports of every chapter. **Testing** is a practice copy inside the Association's own application.

**Today, with version 0.521.0,** the Association sends every report to Testing. Its members see one **Central services** and no question on the report form. Production does not list the Association.

**Once the Association is connected to production,** the following is true. The connection is made in the steps of `prds/169-central-modes-plan.md`, "Task 3: the live steps".

- Production's **Chapters** tab lists **Business Mentors Association**, abbreviation **BMA**. Its **Version** is usually newer than the others', and **Release** reads "Not a release". Both are normal.
- Every report made on the Association's system asks "Where should this report go?". A report sent to **Production** arrives on production's **Reports** tab with **Business Mentors Association** under **Chapter**. Treat it like any other report. A report sent to **Testing** never reaches production.
- If a practice report was sent to production by mistake, the support team closes it. A report cannot be moved from one system to the other.
- On the Association's home page, **System Admin ▾** holds **Central services (Production)** and **Central services (Testing)**. The Testing page always carries a striped band: "TESTING: this is practice. No one will act on it."

### Roles are separate

Each central system has its own **People** tab and its own roles. A role at Testing gives nothing at Production.

A person's Association account and their Cleveland account are two different people at production, each with its own roles. To give an Association sign-in a role at production:

1. That person signs in to the Association's system and clicks **System Admin ▾**, then **Central services (Production)**. They now appear on production's **People** tab, as a member of **Business Mentors Association**.
2. An administrator of production opens Central services from their own chapter, and grants the role as in "Grant a role".

One browser holds one visit to production at a time. Opening it from the Association replaces the visit you opened from Cleveland, and the other way round. The line under the header always says which chapter you came from.

Give a role only to an account that is in the Association's saved starting data. The Association's system resets every night, so a newer account is gone the next morning, and its role is lost with it.

### Connect or reconnect the Association to production

The Association keeps its present connection, to Testing. The connection to production is a second one, with its own settings, all in the Association's **System Settings**:

- **Central services — production central system's web address**: https://central.businessmentorsassociation.org
- **Central services — production enrollment code**: the code issued on production's **Chapters** tab for **Business Mentors Association**
- **Central services — reports to Production or Testing**: **On**

Do not follow the three rows that the pop-up with the code lists. They are the ordinary chapter's settings, and here they belong to the connection to Testing. If the code was put there by mistake, Testing refuses it and its own connection goes on working; enter the code again in the **production** row.

The code is sent only while **Central services — reports to Production or Testing** is on, within about two minutes. If it is entered first, it waits, and its 3 days go on running. If the two web addresses are the same, nothing is sent, and the card says so.

On the **Feature readiness** tab, the card **Central services — this chapter's connection** then has two parts, **Testing: this chapter's own connection** and **Production: the second connection**. The second reads "Enrolled as Business Mentors Association." **Check now** checks both. While the switch is off, the card shows only the first connection, and nothing about production unless a report is waiting for it.

Switched off again, the form asks nothing and every new report goes to Testing. A report already waiting for production keeps waiting, and goes when the switch is on again.

## The People tab

The **People** tab lists everyone who has opened Central services. A person appears the first time they click the **Central services** tile. Each row shows **Name**, **Chapter**, **Roles**, **Email**, **User name**, **Last opened central services** and **Roles last changed**.

A person is listed by their chapter and their chapter's own account, not by user name. If a chapter deletes a person's account and makes a new one, the new account starts as a member.

### Grant a role

1. Click the person's row.
2. Click **Grant a role**.
3. Choose the **Role**.
4. Click **Grant role**.

The role takes effect on the person's next click in Central services.

### Remove a role

1. Click the person's row.
2. Click **Other Actions ▾** and choose **Remove a role**.
3. Choose the **Role**.
4. Click **Remove role**.

The person's next click that needs that role is refused. If the person no longer holds **Support team** or **Committee**, every open report they owned loses its owner and returns to the support team's queue.

The last administrator cannot be removed. Grant the Administrator role to someone else first. The pop-up says so if you try.

### Hand over a person's reports

Use this when someone leaves the support team or the committee, or is away.

1. Click the person's row.
2. Click **Other Actions ▾** and choose **Hand over their reports**.
3. Choose the person under **Hand them to**. Only people on the support team or the committee are offered.
4. Click **Hand over reports**.

Every open report the person owns moves to the person you chose. Closed reports keep their owner. The pop-up says how many reports moved. You see the count, never the reports themselves.

## The History tab

The **History** tab lists every administrator action on the **Chapters** and **People** tabs, newest first, and every use of the deployment's console. Each row shows **When**, **Who**, **Area**, **Action**, **Changes** and **What happened**. Console actions show **The deployment's console** under **Who**. Only administrators see this tab.

A report's own history is on the report's page, not here.

## The Reports tab

The **Reports** tab lists every report from every chapter. Each row shows **Title**, **Kind**, **Status**, **Support**, **Priority**, **Chapter**, **Owner**, **Target release**, **Reporter's urgency**, **Received**, **Reference** and **Summary**. The **Support** column counts the members who said **This is my problem too**, the reporter included.

Narrow the list with **Filter**, in the toolbar above it. It opens a panel under the toolbar with six filters, and the list follows each choice at once:

- **Kind**: Problem or Idea;
- **Status**: Open, Closed, or one status;
- **Chapter**;
- **Priority**, including **No priority**;
- **Owner**: **Me**, **No owner**, or a person;
- **Target release**: **Missed its target**, **Out of turn**, **No target**, or a release date.

While a filter is on, the toolbar names it before the count, such as "Filtered by: Status, Owner · 4 of 37 reports". **Clear** removes every filter and empties the search. Use the search box to search every column. **Options ▾**, at the right end, has **Clear sort** and **Reset columns**. Your filters are kept for your next visit; the search starts empty. To open a report, click its title, or choose its row and click **View report**.

When you own reports that need you, a panel **For you as owner** appears above the list. **Comment** marks a report with a message or note after your own last word. **Missed** marks a report whose target release has passed. Each line clears itself when you write on the report or the report moves on.

## A report's page

The top of the page shows the kind, the title and the status. The line below shows the reference, the chapter, the priority, the owner, the target release, and, for the support team and the committee, how many members support it and how many follow it. Click **Change status** for the next move, or **Other Actions ▾** for everything else.

The page has five tabs.

**Overview** shows the **Triage** panel (status, summary, priority, owner, target release, the version it shipped in, and any duplicates), **Where it is live** once it has shipped, **The reporter** (name, email, chapter, how urgent for them, when filed and when received), **What they wrote**, and the **Screenshot**.

**Details** shows **Where it happened**, **Their access**, **The screen**, **What was filled in on the page**, **The last requests the page made**, and **Recent problems in the reporter's browser**.

**Conversation** holds the messages between the support team and the reporter.

**Internal notes** holds notes the reporter never sees.

**History** lists every change to the report: when, who, and what changed from what to what.

If someone else changes the report while you have it open, your change is refused with "Someone changed this report while you were looking at it." Close the pop-up and look again.

### Statuses and who moves them

Problems and ideas have their own status sets. Click **Change status** to see every move from the current status. Moves your role cannot make are still listed, marked with the role that can. Choosing one tells you who to ask.

For a problem:

| From | Move | Who | What the move asks for |
|---|---|---|---|
| **New** | Confirm the problem | Support team | The summary and the priority |
| **New** | Close: can't reproduce | Support team | The summary |
| **New** | Close: as designed | Support team | The summary |
| **New**, **Confirmed** or **Needs information** | Close as a duplicate | Support team | The report it repeats |
| **New**, **Confirmed** or **Scheduled** | Ask the reporter a question | Support team | The question |
| **Confirmed** or **Needs information** | Close: can't reproduce, or Close: as designed | Support team | |
| **Confirmed** | Schedule it for a release | Committee | The release, and who will build it |
| **Scheduled** | Mark it fixed | Support team | The version it shipped in |
| **Scheduled** | Back to **Confirmed** | Committee | |
| **Needs information** | Stop waiting: back to the earlier status | Support team | |
| Any closed status | Reopen it: back to **Confirmed** | Support team | |

For an idea:

| From | Move | Who | What the move asks for |
|---|---|---|---|
| **New** | Put it under review | Support team | The summary |
| **New**, **Under review** or **Needs information** | Close as a duplicate | Support team | The report it repeats |
| **New**, **Under review** or **Approved** | Ask the reporter a question | Support team | The question |
| **Under review** | Approve it | Committee | |
| **Under review**, **Approved** or **Needs information** | Decline it | Committee | |
| **Approved** | Plan it for a release | Committee | The release, and who will build it |
| **Planned** | Mark it built | Support team | The version it shipped in |
| **Planned** | Back to **Approved** | Committee | |
| **Needs information** | Stop waiting: back to the earlier status | Support team | |
| Any closed status | Reopen it: back to **Under review** | Support team | |

The closed statuses are **Fixed**, **Can't reproduce**, **As designed** and **Duplicate** for a problem, and **Built**, **Declined** and **Duplicate** for an idea. There is no *In progress*: a report goes from **Scheduled** to **Fixed**, or from **Planned** to **Built**.

Reopening a report clears its shipped version, its target release and its duplicate link.

### The summary written at triage

The first move out of **New** is triage, and triage needs a one-line summary. Asking a question and closing as a duplicate are the two exceptions. The summary is what every member of every chapter reads about the report, so leave out names and anything sensitive. It is at most 300 characters.

Only the support team writes the summary. To change it later, click **Other Actions ▾**, choose **Write the summary**, and click **Save summary**. A triaged report always keeps a summary.

### Priority

Only problems carry a priority. An idea's urgency is the release the committee plans it for. The scale is:

- **Critical**: work has stopped, or data is lost or exposed;
- **High**: a main task is impaired with no workaround;
- **Normal**: a workaround exists;
- **Low**: cosmetic.

The support team sets the priority when it confirms a problem. The support team or the committee can change it later: click **Other Actions ▾**, choose **Set the priority**, and click **Save priority**. The reporter's own urgency stays beside it, under **How urgent for them**.

### Owner

Each report has one owner. The support team member who triages a report becomes its owner. When the committee schedules or plans a report, **Who will build it** passes ownership to that person; **Keep the current owner** leaves it as it is.

To change the owner by hand, click **Other Actions ▾**, choose **Change the owner**, choose a person or **No owner**, and click **Save owner**. With no owner, the report waits in the support team's queue. The reporter never sees the owner's name.

### Target release

Scheduling a problem or planning an idea sets a target release. Choose a **Sunday release** from the list. The first is marked **The next release**. The reporter and every follower see the date.

For a **Critical** problem only, any one committee member may tick **An out-of-turn release (Critical problems only)** and choose a date under **Expected on**, within the next two weeks. The target then reads "An out-of-turn release, expected" with its date. The developer cuts the release, and the report shows on the **Review** tab under **Out-of-turn releases**. An idea can never go out of turn.

When a target slips, the committee moves it: click **Other Actions ▾**, choose **Move the target release**, choose the new release, and click **Move target**. A target that has passed shows **Missed**.

When the release ships, the support team marks the report **Fixed** or **Built** with **Shipped in version**. The page then shows, for each chapter, whether it runs that version: **Live**, **With its next update**, or **Not known yet**. Each chapter's members see the same answer for their own chapter.

### Duplicates

To close a report that repeats another, choose **Close as a duplicate** under **Change status**, or **Mark as a duplicate** under **Other Actions ▾**. Choose **The report it repeats**. If you choose a report that is itself a duplicate, the link goes to the original. The original's **Triage** panel lists its duplicates under **Repeated by**. The reporter's Reminder names the original.

### Problem or idea

A report filed under the wrong kind can change kind. Only the support team does this: click **Other Actions ▾** and choose **Change to an idea** or **Change to a problem**. A problem that becomes an idea goes to **Under review**, and its priority and target release are cleared. Use this when a problem is **As designed** and the reporter wants the behaviour changed. An idea that becomes a problem goes to **Confirmed**; set its priority next. A report that has already shipped cannot change kind.

### The conversation and internal notes

The reporter reads the **Conversation** tab in **My reports** in their own chapter's application, and their home page shows a Reminder for each new message. No email is sent.

To write to the reporter, click **Write to the reporter** on the **Conversation** tab, or under **Other Actions ▾**, type **Your message**, and click **Send message**. To ask a question that the report waits on, use **Ask the reporter a question** instead.

To add a note only the support team and the committee see, click **Add an internal note** on the **Internal notes** tab, or under **Other Actions ▾**, type the **Note**, and click **Add note**.

### The 30-day Needs information clock

**Ask the reporter a question** sets the report to **Needs information** and puts the question in the conversation, marked **Question**. The reporter sees it in **My reports** and as a Reminder on their home page.

The 30 days start the first time the reporter opens the report and sees the question, never when it was asked. The **Triage** panel shows which: either the date the reporter saw it and the date the report closes, or that the reporter has not seen it yet, so the 30 days have not started.

When the reporter replies, the report returns to the status it had before the question. If the reporter does not answer within 30 days of seeing the question, central services closes it: a problem as **Can't reproduce**, an idea as **Declined**. The report's history shows "Closed: the reporter did not answer within 30 days of seeing the question", by **The central system**. Central services checks every ten minutes.

To stop waiting without an answer, choose **Stop waiting: back to** the earlier status under **Change status**.

A closed report keeps its screenshot for 90 days after it closes. Central services then deletes the screenshot and keeps the report. Reopening within the 90 days keeps it.

## The Review tab

The **Review** tab is the committee's two-weekly view, and the support team's view of what to follow up. It shows five panels, each with a count:

- **New**: reports not yet triaged, with when each was received;
- **Under review**: ideas waiting for the committee, with their summaries;
- **Waiting on the reporter**: reports in **Needs information**, with the date each closes, or "Question not seen yet";
- **Missed its target**: scheduled and planned reports whose release date has passed;
- **Out-of-turn releases**: Critical problems scheduled out of turn. **No longer Critical** marks one whose priority was lowered.

Each line shows the kind, the chapter and the owner. Click a title to open the report. **Back to Review** returns here.

## For whoever holds the Association's DigitalOcean account

Central services runs on its own deployment in the Association's DigitalOcean account. It has no sign-in of its own, so two things can only start from that deployment's console: naming the first administrator, and getting back in when the only administrator's chapter account is gone.

In DigitalOcean, open **Apps**, then **bma-central**, then its **Console** tab, choose the **web** component, and type `cd /app`. Then run one of these.

To list a chapter and print its enrollment code:

```
.venv/bin/python -m central.bootstrap add-chapter --name "Cleveland Business Mentors" --abbreviation CBM
```

Add `--app-url` with the chapter's application address if you know it.

To print a new enrollment code for a chapter already listed:

```
.venv/bin/python -m central.bootstrap issue-code --abbreviation CBM
```

To print a one-time administrator code:

```
.venv/bin/python -m central.bootstrap admin-code
```

Each enrollment code works once, until the time printed beside it. Give it to the chapter's administrator with the central system's address, as in "How a chapter enrolls".

### Claim the administrator role

The administrator code works once, for 72 hours. Running `admin-code` again stops an earlier unused code.

1. Give the code to the person who will run central services. Their chapter must be enrolled first.
2. That person opens **Central services** from their chapter's home page.
3. Their page shows **Claim the administrator role** while no administrator is listed, or while a code is waiting.
4. They click **Claim the administrator role**, type the code in **Administrator code**, and click **Claim the role**.

They are an administrator at once. Every code issued and every claim appears on the **History** tab.

The same steps are the way back in. If the only administrator's chapter account is deleted, run `admin-code` and have the next administrator claim the role. While a code is waiting, the claim is offered to whoever opens Central services, even with an administrator listed, so hand the code over directly and have it used soon. Holding the console already means holding the Association's DigitalOcean account, which can read the central database, so the command gives no one a power they did not have.

## Open questions for Doug

1. The member's page in Central services is titled **Coming to central services**. That title reads as if the member's screens are still to come, but members now work from **My reports** in their own chapter. Confirm the title, or rename it.
2. The code's own help text calls Central services, on a deployment with a CRM, "a page for CRM administrators", and while no administrator is listed a CRM administrator of that deployment acts as one. The guide leaves that route out, since the central deployment has no CRM. Confirm it should stay out.
3. This guide calls the **Review** tab the committee's two-weekly view, after the plan (CS12); the tab itself has no schedule. Confirm the cadence.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-24-26 00:55 | Claude (Claude Code, helper 169-central-modes) | New part, *The Association: Production and Testing* (#169): what is true today and once the Association is connected to production. How a chapter enrolls: the search box's two names, and which rows to leave alone. Open Central services: the link's place on the newer home page. |
| 0.2 | 12-14-26 21:39 | Claude (Claude Code) | The Reports tab on the grid standard (v0.474.0): Filter and its panel, the label and count, Clear, Options ▾. |
| 0.1 | 12-13-26 16:19 | Claude (Claude Code) | First draft, central services phase 6. |
