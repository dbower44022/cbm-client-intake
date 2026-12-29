# Chapter News — the training demo

Last Updated: 12-24-26 11:11 · Revision 0.6 — see change log at the end.

A step-by-step demo of every key Chapter News feature. You play two parts in turn: a **publisher**, who writes the news, and a **member**, who reads it. It runs on the Business Mentors Association's training system and takes about 40 minutes. Every screen is explained in *Chapter News — user guide*.

**Status.** Draft, not yet run end to end by a test user.

Every value to type is in its own box. Copy it and paste it rather than typing.

## For the trainer

**Once, by an administrator** (in **System Settings** on the training system, the Settings tab), check that these read On: **New home page**, **Chapter News**, **Chapter News weekly digest** and **Training courses**. Check also that **Chapter News — publishers**, under Team gates, reads exactly `Marketing Admin Team`, and that **Training sign-ins** holds entries for the roles *Marketing Admin* and *Mentor*.

## Before you start

**Each test user needs:**

- Chrome, with private windows allowed.
- **Keep this course page in a normal window, and do every exercise in a private window.** A browser holds one sign-in per site in its normal windows and another in its private windows. The training system is the same site as this course, so signing in to an exercise in the window that holds the course would sign the course out of your name.
- **The two parts take turns in that one private window.** Every private window of a browser shares one sign-in, so the publisher signs out before the member signs in, and the other way round. The steps say when.
- **Your initials**, two letters such as DB, written in place of `XX` in every title below, so that two test users' news never mixes.
- Two training sign-ins. The course page in the application fills them in below; a page made from this file names them only, because it is public, so ask the trainer.
  - **Marketing Admin** login (Mark Marketing, the publisher): {{signin:Marketing Admin}}
  - **Mentor** login (Joe Mentor, the member): {{signin:Mentor}}
- About 40 minutes. Section 9 withdraws your news, which then stays on the training system, out of sight, until it is next restored.

## 1. The publisher opens Chapter News

### 1.1 Open the training system

- **Where:** Chrome, a new private window (Ctrl+Shift+N), the address bar.
- **Action:** paste the address below and press Enter.

```
{{training_url}}/
```

- **You should see:** the page *Sign in*, with the boxes Username and Password.
- **If not:** stop and tell the trainer what the page shows.
- **What it does:** this is the one sign-in for every staff and member application.

### 1.2 Sign in as the publisher

- **Where:** the private window, the *Sign in* page.
- **Action:** type the **Marketing Admin** login's username and password from *Before you start*, then press **Sign in**.
- **You should see:** the home page, with a white bar across the top listing applications, among them **Chapter News**. The name at the top is Mark Marketing.
- **If not:** if there is no Chapter News in the bar, stop: either the publishers' team setting is wrong or Chapter News is switched off. Tell the trainer.
- **What it does:** the Chapter News link shows only to publishers and administrators.

### 1.3 Open the Chapter News page

- **Where:** the private window, the home page, the white bar at the top.
- **Action:** click **Chapter News**.
- **You should see:** a new tab, *Chapter News*, with a grid under a toolbar: **Filter** on the left, the box *Search titles and summaries…* in the middle, and **Create**, **Edit** and **Actions ▾** on the right. The chip *Withdrawn hidden* sits beside Filter.
- **If not:** if the page says the CRM does not have the Chapter News record types, stop and tell the trainer.
- **What it does:** this is where publishers write, schedule and withdraw news.

**Checkpoint:** type how many items the grid lists.

## 2. Publish a normal item to every member

### 2.1 Start a new item

- **Where:** the private window, the Chapter News tab, the toolbar, on the right.
- **Action:** click **Create**.
- **You should see:** a pop-up titled *New news item*, marked Draft. The form is on the left, in three sections (*What it says*, *Who and when*, *Button*), and *Preview — as a member sees it* is on the right.
- **If not:** stop and tell the trainer what you see.
- **What it does:** one pop-up serves for creating and editing.

### 2.2 Write what it says

- **Where:** the pop-up, the section *What it says*.
- **Action:** fill in each field with the value below. Put your initials in place of `XX`.

Title:

```
Demo XX: Welcome to Chapter News
```

Summary:

```
News from the chapter now appears here, on your home page, every time you sign in.
```

Body (click inside the editor, then paste):

```
Chapter News replaces the old email round-ups. Each item stays on your home page until you dismiss it, and you can always find it again under Past news.
```

- **You should see:** the preview on the right fills in as you type.
- **If not:** stop and tell the trainer.
- **What it does:** the title and summary are what members see before they open an item.

### 2.3 Choose who and when

- **Where:** the pop-up, the section *Who and when*.
- **Action:** under Audience, click the chip **Every member**. Under Importance, click **Normal**. Leave **Publish at** and **Expires at** empty.
- **You should see:** Every member highlighted, and Normal chosen.
- **If not:** stop and tell the trainer.
- **What it does:** no team means everyone; an empty Publish at means the moment you publish.

### 2.4 Look at the preview

- **Where:** the pop-up, *Preview — as a member sees it*, on the right.
- **Action:** click the tab **Opened**, then the tab **Closed**.
- **You should see:** Opened shows the body under the title and summary; Closed shows only the title and summary, with a **Dismiss** button. On the home page that button is a small **×**.
- **If not:** stop and tell the trainer.
- **What it does:** the preview shows the item's words and pictures as a member will see them.

### 2.5 Publish it

- **Where:** the pop-up, the footer at the bottom.
- **Action:** click **Publish**.
- **You should see:** the pop-up closes, the grid shows the item selected, Status *Published*, and a message above the grid: "“Demo XX: Welcome to Chapter News” is published. Members see it on their home page."
- **If not:** if a message starts "Not saved yet. It needs …", fill in what it names and press Publish again. Anything else: stop and tell the trainer.
- **What it does:** the item is live for every member.

## 3. Publish an item members must acknowledge

### 3.1 Start a second item

- **Where:** the private window, the Chapter News tab, the toolbar, on the right.
- **Action:** click **Create**.
- **You should see:** the pop-up *New news item*, empty.
- **If not:** stop and tell the trainer.
- **What it does:** starts the item mentors must confirm.

### 3.2 Write what it says

- **Where:** the pop-up, the section *What it says*.
- **Action:** fill in each field with the value below, with your initials in place of `XX`.

Title:

```
Demo XX: Please read the updated mentor code of conduct
```

Summary:

```
The code of conduct has changed. Please read it and confirm below.
```

Body:

```
The updated code covers how we handle client information and how quickly we reply to a client. Please read it before your next session.
```

- **You should see:** the preview fills in.
- **If not:** stop and tell the trainer.
- **What it does:** this item will ask each mentor to confirm.

### 3.3 Choose the mentors only, and Must acknowledge

- **Where:** the pop-up, the section *Who and when*.
- **Action:** under Audience, click the chip **Mentor Team**. Under Importance, click **Must acknowledge**. Leave both dates empty.
- **You should see:** Mentor Team highlighted, Every member not, and Must acknowledge chosen. The preview now shows a *Read & confirm* chip and an **I have read this** button.
- **If not:** stop and tell the trainer.
- **What it does:** only Mentor Team members see the item, and it stays at the top of their news until they confirm.

### 3.4 Add a button

- **Where:** the pop-up, the section *Button*.
- **Action:** fill in each field with the value below.

Button text:

```
Open my profile
```

Button address:

```
/mentorprofile/
```

- **You should see:** the button appears in the preview's Opened tab.
- **If not:** stop and tell the trainer.
- **What it does:** a call to action under the item. An address starting with `/` is a page of this application.

### 3.5 Check the address

- **Where:** the pop-up, the section *Button*.
- **Action:** click **Open this address**, look at the tab it opens, then close that tab and return to the Chapter News tab.
- **You should see:** a new tab opens on *My Profile*. That proves the address goes to the right page.
- **If not:** if the pop-up says "The address must start with https://, http:// or /.", paste the address again. Anything else: stop and tell the trainer.
- **What it does:** a check before members click it.

### 3.6 Publish it

- **Where:** the pop-up, the footer.
- **Action:** click **Publish**.
- **You should see:** the message "“Demo XX: Please read the updated mentor code of conduct” is published. Members see it on their home page." In the grid, its Read column reads *0 of* a number: the Mentor Team's active logins.
- **If not:** stop and tell the trainer.
- **What it does:** the item is live for mentors only.

## 4. Schedule a pinned item for tomorrow

### 4.1 Start a third item

- **Where:** the private window, the Chapter News tab, the toolbar, on the right.
- **Action:** click **Create**.
- **You should see:** the pop-up *New news item*, empty.
- **If not:** stop and tell the trainer.
- **What it does:** starts an item that goes live later on its own.

### 4.2 Write what it says

- **Where:** the pop-up, the section *What it says*.
- **Action:** fill in each field with the value below, with your initials in place of `XX`.

Title:

```
Demo XX: Volunteer social next month
```

Summary:

```
Join us for the volunteer social. Details and sign-up to follow.
```

- **You should see:** the preview fills in. The Body may stay empty.
- **If not:** stop and tell the trainer.
- **What it does:** a short pinned notice.

### 4.3 Pin it and set tomorrow's date

- **Where:** the pop-up, the section *Who and when*.
- **Action:** under Audience, click **Every member**. Under Importance, click **Pinned**. Under **Publish at**, choose **tomorrow's date** in the date box, then click the time **9:00 AM** under Morning.
- **You should see:** Publish at reads tomorrow at 9:00 AM.
- **If not:** stop and tell the trainer.
- **What it does:** the item waits until then.

### 4.4 Publish it

- **Where:** the pop-up, the footer.
- **Action:** click **Publish**.
- **You should see:** the message "“Demo XX: Volunteer social next month” is published, and goes live on …", naming tomorrow at 9:00 AM. The grid shows its Status as *Scheduled*.
- **If not:** stop and tell the trainer.
- **What it does:** no member sees it until tomorrow morning.

**Checkpoint:** type the Status the grid shows for your volunteer social item.

## 5. The member reads the news

### 5.1 Sign the publisher out

- **Where:** the private window. Close the Chapter News tab first; then, on the home page tab, the white bar at the top, on the right.
- **Action:** click **Sign out**.
- **You should see:** the *Sign in* page.
- **If not:** stop and tell the trainer.
- **What it does:** the private window holds one sign-in at a time, so the publisher leaves before the member arrives.

### 5.2 Sign in as the member

- **Where:** the private window, the *Sign in* page.
- **Action:** type the **Mentor** login's username and password from *Before you start*, then press **Sign in**.
- **You should see:** the home page, signed in as Joe Mentor, with **Chapter News** as the first section. Your code-of-conduct item is at the top, with a *Read & confirm* chip and an **I have read this** button. Your welcome item is below it, with a small **×** at the right end of its row. The volunteer social is not there.
- **If not:** stop and tell the trainer which items you see.
- **What it does:** items to acknowledge come first; the scheduled item is not live yet.

### 5.3 Try to hide Chapter News

- **Where:** the private window, the home page, the Chapter News section's heading.
- **Action:** click **Hide**.
- **You should see:** the message "Chapter News can't be hidden while an item asks you to confirm you have read it." The section stays.
- **If not:** stop and tell the trainer.
- **What it does:** an item to acknowledge cannot be avoided.

### 5.4 Open and confirm the code of conduct

- **Where:** the private window, the Chapter News section.
- **Action:** click the code-of-conduct item's title to open it, read it, then click **I have read this**.
- **You should see:** the body and the button **Open my profile** while it is open; after the click, the item leaves the list.
- **If not:** stop and tell the trainer.
- **What it does:** the CRM records that this member confirmed, and when. Opening the item is not enough: it counts as unread until the member confirms it.

### 5.5 Dismiss the welcome item

- **Where:** the private window, the Chapter News section.
- **Action:** click the small **×** at the right end of the welcome item's row. Its tooltip reads *Dismiss*.
- **You should see:** the item leaves the list. With nothing else unread, the section reads "No unread news."
- **If not:** stop and tell the trainer.
- **What it does:** dismissing takes the item off the home page. Opening a normal or pinned item already counts as reading it, and it stays on the page until it is dismissed.

### 5.6 Look at past news

- **Where:** the private window, the Chapter News section.
- **Action:** click **Past news**.
- **You should see:** a list headed *Past news* with your welcome item marked **Dismissed** and your code-of-conduct item marked **Acknowledged**.
- **If not:** stop and tell the trainer.
- **What it does:** members can always find an item again.

### 5.7 See the digest choice

- **Where:** the private window, the Chapter News section, under the list.
- **Action:** look for the box **Email me a weekly digest of unread news**. Leave it as it is.
- **You should see:** the box, ticked.
- **If not:** if there is no box, the weekly digest is switched off; tell the trainer and go on.
- **What it does:** each member chooses whether to get the Monday email.

**Checkpoint:** type the word Past news shows beside your code-of-conduct item.

## 6. The publisher sees who has read it

### 6.1 Sign the member out and the publisher in

- **Where:** the private window, the home page, the white bar at the top, on the right.
- **Action:** click **Sign out**, then on the *Sign in* page type the **Marketing Admin** login's username and password and press **Sign in**.
- **You should see:** the home page, signed in as Mark Marketing. In Chapter News, your welcome item, but **not** the code-of-conduct item.
- **If not:** stop and tell the trainer.
- **What it does:** proves the audience: the publisher is not in the Mentor Team, so the mentors' item is not shown to them.

### 6.2 Open Chapter News again

- **Where:** the private window, the home page, the white bar at the top.
- **Action:** click **Chapter News**.
- **You should see:** the grid, where the code-of-conduct item's Read column now reads *1 of* the same number as before, with a short bar.
- **If not:** stop and tell the trainer.
- **What it does:** the read counts come from the CRM.

### 6.3 Open the read report

- **Where:** the Chapter News tab, the grid.
- **Action:** double-click the code-of-conduct item's row.
- **You should see:** the View screen: the title with *Published*, a strip of facts, *As members see it, opened*, and *Who has read it*, which names Joe Mentor as having acknowledged it, with the time.
- **If not:** stop and tell the trainer.
- **What it does:** shows exactly who has confirmed a policy.

### 6.4 Return to the grid

- **Where:** the View screen, top left.
- **Action:** click **← Back to news**.
- **You should see:** the grid.
- **If not:** press Escape.
- **What it does:** View is for reading; the grid is for choosing.

**Checkpoint:** type the name *Who has read it* showed.

## 7. Change, duplicate and withdraw

### 7.1 Edit the welcome item

- **Where:** the private window, the Chapter News tab, the grid.
- **Action:** click the welcome item's row once, then click **Edit** in the toolbar. Replace the Summary with the value below.

```
News from the chapter now appears on your home page every time you sign in. Past items stay under Past news.
```

- **You should see:** the pop-up titled *Edit news item*, with the footer button **Save changes**.
- **If not:** stop and tell the trainer.
- **What it does:** a published item can be corrected in place.

### 7.2 Save the change

- **Where:** the pop-up, the footer.
- **Action:** click **Save changes**.
- **You should see:** "“Demo XX: Welcome to Chapter News” is saved. Members see the change at once."
- **If not:** stop and tell the trainer.
- **What it does:** the change is live, but no one's read status is reset. Step 7.8 checks that as the member.

### 7.3 Duplicate the scheduled item

- **Where:** the Chapter News tab, the grid.
- **Action:** click the volunteer social's row once, then click **Actions ▾**, then **Duplicate as a new draft**.
- **You should see:** the pop-up titled *Duplicate news item*, marked New draft, with the title "Copy of Demo XX: Volunteer social next month", and the message "A copy, not saved yet. Change what needs changing, then save it."
- **If not:** stop and tell the trainer.
- **What it does:** a quick start for a similar item.

### 7.4 Save the copy as a draft

- **Where:** the pop-up, the footer.
- **Action:** click **Save draft**.
- **You should see:** "“Copy of Demo XX: Volunteer social next month” is saved as a draft. Members do not see it." The grid shows it as *Draft*.
- **If not:** stop and tell the trainer.
- **What it does:** a draft is seen by no one but publishers.

### 7.5 Withdraw the code-of-conduct item

- **Where:** the Chapter News tab, the grid.
- **Action:** click the code-of-conduct item's row once, then **Actions ▾**, then **Withdraw…**.
- **You should see:** a bar above the grid: "Withdraw “Demo XX: Please read the updated mentor code of conduct”? It disappears for every member at once, past news included." with **Withdraw** and **Keep it**.
- **If not:** stop and tell the trainer.
- **What it does:** asks before removing an item from everyone.

### 7.6 Confirm the withdrawal

- **Where:** the bar above the grid.
- **Action:** click **Withdraw**.
- **You should see:** "“Demo XX: Please read the updated mentor code of conduct” is withdrawn. It has gone from every member's home page and past news. The Status filter hides withdrawn items." The item leaves the grid.
- **If not:** stop and tell the trainer.
- **What it does:** withdrawn items stay in the CRM, out of sight.

### 7.7 Sign the publisher out and the member in

- **Where:** the private window. Close the Chapter News tab first; then, on the home page tab, the white bar at the top, on the right.
- **Action:** click **Sign out**, then on the *Sign in* page type the **Mentor** login's username and password and press **Sign in**.
- **You should see:** the home page, signed in as Joe Mentor.
- **If not:** stop and tell the trainer.
- **What it does:** the next step checks the changes as the member sees them.

### 7.8 Check the member's news

- **Where:** the private window, the home page, the Chapter News section.
- **Action:** read the section, then click **Past news**.
- **You should see:** "No unread news": the edited welcome item does not come back. Past news lists only the welcome item, marked Dismissed; the code-of-conduct item is gone.
- **If not:** stop and tell the trainer.
- **What it does:** proves an edit does not reset who has read it, and a withdrawal reaches every member at once. A material change is published as a new item.

**Checkpoint:** type how many items the member's Past news listed.

## 8. Find items, and the test digest

### 8.1 Sign the member out and the publisher in

- **Where:** the private window, the home page, the white bar at the top, on the right.
- **Action:** click **Sign out**, then on the *Sign in* page type the **Marketing Admin** login's username and password, press **Sign in**, and click **Chapter News** in the white bar.
- **You should see:** the Chapter News tab and its grid, signed in as Mark Marketing.
- **If not:** stop and tell the trainer.
- **What it does:** the rest of the demo is the publisher's.

### 8.2 Search

- **Where:** the private window, the Chapter News tab, the box *Search titles and summaries…*.
- **Action:** type your initials after the word Demo, for example:

```
Demo XX
```

- **You should see:** only your own items in the grid, and a count under it naming how many are shown.
- **If not:** stop and tell the trainer.
- **What it does:** search covers titles and summaries.

### 8.3 Show the withdrawn item

- **Where:** the Chapter News tab, the toolbar, on the left.
- **Action:** click **Filter**, then under Status tick **Withdrawn**, then click **Done**.
- **You should see:** the code-of-conduct item back in the grid, Status *Withdrawn*, and a chip *Status: Withdrawn* beside Filter.
- **If not:** stop and tell the trainer.
- **What it does:** withdrawn items can still be found and duplicated.

### 8.4 Reset the filters

- **Where:** the Chapter News tab, the toolbar.
- **Action:** click **Filter**, then **Reset filters**, then **Done**.
- **You should see:** the chip *Withdrawn hidden* again, and the withdrawn item gone from the grid.
- **If not:** stop and tell the trainer.
- **What it does:** the browser remembers filters, so a test user leaves them as they found them.

### 8.5 Send a test digest

- **Where:** the Chapter News tab, the toolbar, on the right.
- **Action:** click **Actions ▾**, then **Send me a test digest**.
- **You should see:** "Not sent: Your address … is a training address, which is never mailed." The training sign-ins have made-up addresses.
- **If not:** if it says "Sent to …", the publisher's login has a real address: tell the trainer to check that inbox.
- **What it does:** on a real login this emails the publisher's own digest at once. The training system never mails a training address.

## 9. Tidy up

### 9.1 Withdraw the remaining items

- **Where:** the private window, the Chapter News tab, the grid, with the search still reading `Demo XX`.
- **Action:** for each of your three remaining items (the welcome item, the volunteer social and its copy), click its row once, then **Actions ▾**, then **Withdraw…**, then **Withdraw**.
- **You should see:** after each, the "is withdrawn" message, and the item leaves the grid.
- **If not:** stop and tell the trainer.
- **What it does:** no demo news reaches real members of the training system.

### 9.2 Sign out and close the private window

- **Where:** the private window. Close the Chapter News tab first; then, on the home page tab, the white bar at the top, on the right.
- **Action:** click **Sign out**, then close the private window.
- **You should see:** the *Sign in* page, then the window closes. This course page, in its normal window, is still signed in as you.
- **If not:** close the private window.
- **What it does:** ends the exercise sign-in.

**Checkpoint:** type the number of any step whose screen did not match, or the word none.

## What to tell the trainee at the end

- Who sees an item is decided by its audience, its status and its two dates, all together.
- *Must acknowledge* is for anything you may be asked about later: the read report names who confirmed and when.
- Editing never resets read status. A material change is a new item.
- Withdrawing is immediate and complete, past news included.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.6 | 12-24-26 11:11 | Claude (Claude Code, helper 172-news-read) | Steps 5.4 and 5.5, *What it does*: opening a normal or pinned item counts as reading it; an item to confirm is read only when confirmed (Doug, 12-24-26, #172). A minor revision: no step added, removed or renumbered. |
| 0.5 | 12-23-26 01:38 | Claude (Claude Code, helper 166-reminders-look) | Steps 2.4, 5.2 and 5.5: on the home page, Dismiss is now a small × at the right end of the row (#166). A minor revision: no step added, removed or renumbered. |
| 0.4 | 12-13-26 22:53 | Claude (Claude Code) | Step 3.5's *You should see* names the page My Profile, which now opens for every member, so the words about a login that may not open it are gone (Doug, 12-13-26; `prds/my-profile-plan.md`). A minor revision: no step added, removed or renumbered. |
| 0.3 | 12-10-26 03:55 | Claude (Claude Code) | The setup for the trainer and the administrator moved out of Before you start into a folded For the trainer section (UI-STANDARDS.md UI-27). No step changed. |
| 0.2 | 12-09-26 15:50 | Claude (Claude Code) | Brought to the served-course format (stop 1 of the Training center grid plan, Doug's approval 12-09-26; `OPEN-ITEMS.md` #89 (13)(b)): a `course.yaml`; the training system's address and both sign-ins as tokens; the course page in a normal window and both parts taking turns in one private window, so sign-ins added at 5.1, 6.1, 7.7 and 8.1; the member's two checks after an edit and a withdrawal joined as 7.8; every checkpoint typed; one line per paragraph. |
| 0.1 | 11-21-26 02:55 | Claude (Claude Code) | Drafted in the manner of the Business Evaluation course (Doug, 11-21-26): written in the repository first, then run once on the Association, then published to the documentation site with Doug's yes. Mark Marketing as the publisher (Marketing Admin Team, v0.359.4), Joe Mentor as the member. |
