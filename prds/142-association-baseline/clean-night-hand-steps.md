# 142 clean night — the hand steps

Last Updated: 12-17-26 23:24 · Revision 0.3 — change log at the end.

This page holds only the steps of the clean night that are done by hand in a browser: e6, (h), the screen parts of i1, i6 and i7, k1 to k4, m3, m4, m7 and m15, in the evening's order. Every command typed in a terminal or in the application's console is on the run sheet, `~/Dropbox/Projects/cbm-client-intake/prds/142-association-baseline/clean-night-run-sheet.md`, revision 0.4, under the same step letters. Topic 142-association-baseline.

**Checked on screen, 12-17-26 22:11 to 22:15.** A tester read the application's pages read-only at the Association, signed in as `tester.admin@bma.test` (an administrator with no team and no mentor profile, like `crm.config`), before the restore of step (c). Nothing was saved, sent or run. Steps on DigitalOcean's pages (sections 3 and 5) were not checked live: the tester's browser reaches only the Association's applications; only the component names `web` and `delivery-worker` were read, from the app's specification. Reports of Dry run and Apply, the set-password email and page, and the public form's thank-you were not checked live, because each needs a press that acts. Where a step says "not checked live", that is why.

Every step that changes something needs Doug's go in words before it is done. A step that changes something says so under **Changes:**, with how to undo it.

No password is written on this page. A step that needs one says where to read it.

## Before you start

- Chrome on your desktop computer (host name doug-System-Product-Name), with this page open in its own tab.
- Nobody else is using the Business Mentors Association's applications this evening.
- The administrator sign-in on this page is `crm.config`, the run sheet's administrator sign-in. Its password is in the file `~/.config/cbm-bma/bma.env`, on the line that begins `ESPO_ADMIN_PASS=` or `ADMIN_PASS=`. The scripts accept either name; which one the file uses was not read. Whether you use another administrator sign-in at the Association is not established (run sheet, section 7, item 6).
- The Business Mentors Association's DigitalOcean account, for sections 3 and 5. Where its password is kept is not recorded in this repository, so it is not named here.
- A text file or a sheet of paper, for the values sections 7 and 8 ask you to write down.

## 1. Step e6 — your own sign-in keeps Marketing Admin Team

**When:** after run sheet step e5, before step (f). **Signed in as:** `crm.config`, in an ordinary (not private) Chrome window. You hold Marketing Admin Team today; the restore of step (c) removed it, and the new baseline is to keep it.

### 1.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 1.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which User Administration needs.

### 1.3 Open User Administration

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/users/
```

- **You should see:** the page User Administration, with a grid of accounts and the columns Name, User name, Email, Status, Type and Teams.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the list of the CRM's sign-ins.

### 1.4 Search for your own account

- **Where:** User Administration, the search box in the grid's toolbar, which reads "Search name, user name, email, title or type".
- **Action:** paste the text below into the search box.

```
Bower
```

- **You should see:** the row Doug Bower, with the User name `doug.bower@mentorsassociation.org` (seen on screen 12-17-26). Write down its User name.
- **If not:** if no row matches, click the **Clear** button just right of the search box and look down the column Name for your own name. If you cannot find it, stop and tell me what the grid shows.
- **What it does:** finds your sign-in in the list. It changes nothing.

### 1.5 Open your own account

- **Where:** User Administration, the row Doug Bower.
- **Action:** click the name **Doug Bower** in the column Name.

- **You should see:** your account's page, headed Doug Bower, Regular, Active, with the line "User name: doug.bower@mentorsassociation.org", the buttons **Edit** and **Other actions ▾**, and the tabs Details, Permissions, The person and Preferences.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens your sign-in's page.

### 1.6 Open the edit form

- **Where:** your account's page in User Administration.
- **Action:** click **Edit**.

- **You should see:** a pop-up headed "Edit Doug Bower", with a section "Teams and Access Control" holding a table "Teams" with the columns Member, Team, Position in the team and Default team.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the edit form for your sign-in.

### 1.7 Tick Marketing Admin Team

- **Where:** the Edit pop-up, section "Teams and Access Control", the table "Teams".
- **Action:** tick the box in the column Member on the row whose Team reads as below. Change nothing else, the Default team included.

```
Marketing Admin Team
```

- **You should see:** two rows ticked in the column Member: Mentor Team and Marketing Admin Team. Checked up to the screen: before the restore the table already showed both ticked, so the state after the restore was not seen.
- **If not:** if other rows are ticked, do not untick them; stop and tell me which rows are ticked.
- **What it does:** marks the team to add. Nothing is saved yet.

### 1.8 Save

- **Where:** the foot of the Edit pop-up, where the buttons are **Save** and **Cancel**.
- **Action:** click **Save**.

- **You should see:** the pop-up closes, and a line beginning "Saved:" (not checked live) names the teams. The column Teams of your sign-in reads Mentor Team and Marketing Admin Team.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** puts your sign-in back in Marketing Admin Team.

**Changes:** the CRM, your sign-in's teams. **Undo:** open the Edit pop-up again, untick Marketing Admin Team in the column Member, and click **Save**.

**Checkpoint:** send me the column Teams of your sign-in after the save, and its User name.

## 2. Step (h) — choose your own sign-in's password

**When:** after run sheet step (g), before step (i). **Signed in as:** `crm.config`, in an ordinary Chrome window. After the restore of step (c) your sign-in has the password it had on 12-08-26 at 02:46 UTC. Here you choose the password it keeps every morning from now on, by the application's own set-password link. You need the mailbox of your sign-in's email address.

### 2.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 2.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which User Administration needs.

### 2.3 Open User Administration

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/users/
```

- **You should see:** the page User Administration, with a grid of accounts.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the list of the CRM's sign-ins.

### 2.4 Search for your own account

- **Where:** User Administration, the search box in the grid's toolbar, which reads "Search name, user name, email, title or type".
- **Action:** paste the text below into the search box.

```
Bower
```

- **You should see:** the row of your own sign-in.
- **If not:** if no row matches, click the **Clear** button just right of the search box and look down the column Name for your own name. If you cannot find it, stop and tell me what the grid shows.
- **What it does:** finds your sign-in in the list. It changes nothing.

### 2.5 Open your own account

- **Where:** User Administration, the row Doug Bower.
- **Action:** click the name **Doug Bower** in the column Name.

- **You should see:** your account's page, with **Edit** and **Other actions ▾** at the right.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens your sign-in's page.

### 2.6 Open the menu Other actions

- **Where:** your account's page in User Administration.
- **Action:** click **Other actions ▾**.

- **You should see:** the list **Email a password-change link**, **Stop the password and email a link**, **Reset two-factor authentication**, **Deactivate** and **Delete**. Choose only the first; **Stop the password and email a link** ends the current password at once.
- **If not:** stop and tell me what the list holds.
- **What it does:** shows the actions for this account.

### 2.7 Choose Email a password-change link

- **Where:** the list under **Other actions ▾**.
- **Action:** click **Email a password-change link**.

- **You should see:** a pop-up headed "Email a password-change link to Doug Bower", with the line "The link goes to: doug.bower@mentorsassociation.org", the line "The account is active." and the buttons **Email the link** and **Cancel**. Check that the address is one whose mailbox you can open.
- **If not:** if the address is not yours, or the pop-up says the account has no email address, click **Cancel** and stop; tell me the address shown.
- **What it does:** shows where the link will go. Nothing is sent yet.

### 2.8 Send the link

- **Where:** the same pop-up.
- **Action:** click **Email the link**.

- **You should see:** the message "A password-change link was emailed to" and the address, then a sentence about the current password. Not checked live: it needs the press.
- **If not:** stop and tell me the exact words of the message.
- **What it does:** makes a single-use link and emails it from the shared mailbox. Your current password keeps working until you use the link.

**Changes:** the applications' own database, one set-password link. **Undo:** none needed; an unused link expires.

### 2.9 Open the email

- **Where:** the mailbox of the address the pop-up named.
- **Action:** open the newest email whose subject begins with the words below.

```
Choose a new
```

- **You should see:** an email whose subject, read from the code, is "Choose a new Business Mentors Association password", with the button **Choose your password**. Not checked live: no email was sent.
- **If not:** if no email arrives within ten minutes, stop and tell me.
- **What it does:** finds the set-password email.

### 2.10 Open the link

- **Where:** the set-password email.
- **Action:** click the link in the email.

- **You should see:** a page headed "Choose your password", with the boxes "New password" and "The same password again" and the button **Set my password** (read from the code; the page with a valid link was not checked live). The page "This link is no longer valid" was seen live with a made-up link.
- **If not:** if the page reads "This link is no longer valid", stop and tell me.
- **What it does:** opens the application's set-password page for your sign-in.

### 2.11 Set your password

- **Where:** the page "Choose your password".
- **Action:** type the password you want into "New password" and again into "The same password again", then click **Set my password**. It needs at least 10 characters.

- **You should see:** "Your password is set. You can sign in with it now."
- **If not:** stop and tell me the exact words of the message. Do not send me the password.
- **What it does:** sets your sign-in's password in the CRM, and ends every open sign-in of your account.

**Changes:** the CRM, your sign-in's password. **Undo:** choose another password the same way, before run sheet step (l). After step (l) the baseline holds it, and every restore puts it back.

**Checkpoint:** send me the message the page "Choose your password" showed, and tell me whether the email arrived.

## 3. Step (i) — the console, and the demo campaign links

**When:** after section 2. **Signed in as:** DigitalOcean with the Business Mentors Association's account for the console; `crm.config` in the applications for System Settings. Once the console is open, you type in it the commands of run sheet steps i2 to i5, which are in `~/Dropbox/Projects/cbm-client-intake/prds/142-association-baseline/clean-night-run-sheet.md`, step (i), and are not repeated here. Then come back to the step after the console.

### 3.1 Open DigitalOcean's list of apps

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://cloud.digitalocean.com/apps
```

- **You should see:** DigitalOcean's sign-in page, or the list of apps with **bma-intake** among them.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens DigitalOcean's control panel.

### 3.2 Sign in to DigitalOcean

- **Where:** DigitalOcean's sign-in page. If the list of apps already shows **bma-intake**, tick this step and go on.
- **Action:** sign in with the Business Mentors Association's DigitalOcean account.

- **You should see:** the list of apps, with **bma-intake** among them.
- **If not:** if the list does not show **bma-intake**, you are signed in to another account: stop and tell me which apps it lists.
- **What it does:** signs in to the account that holds the Association's application.

### 3.3 Open the app bma-intake

- **Where:** DigitalOcean, the list of apps.
- **Action:** click **bma-intake**.

- **You should see:** the app's page, with its tabs, among them **Runtime Logs** and **Console**. The tab names are taken from `SYSTEM-ADMIN-TROUBLESHOOTING.md` § 1.6; not checked live, because the tester's browser does not reach DigitalOcean.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the Association's application in DigitalOcean.

### 3.4 Open the tab Console

- **Where:** the app **bma-intake** in DigitalOcean.
- **Action:** click the tab **Console**.

- **You should see:** the Console page of the app, with a picker for the component. The picker was not checked live, because the tester's browser does not reach DigitalOcean.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the page from which a command line inside the application is started.

### 3.5 Choose the component web

- **Where:** the tab **Console** of the app **bma-intake** in DigitalOcean.
- **Action:** in the component picker, choose **web**. Do not choose **delivery-worker**.

- **You should see:** a command line inside the application, with a prompt. The component `web` exists (read from the app's specification, 12-17-26); the picker itself was not checked live, because the tester's browser does not reach DigitalOcean.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens a command line inside the Association's application. Type run sheet steps i2 to i5 there now, then go on to the next step.

### 3.6 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 3.7 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which System Settings needs.

### 3.8 Open System Settings

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/setup/
```

- **You should see:** the page System Settings, with its tabs, among them **Operations**.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens System Settings.

### 3.9 Open the tab Operations

- **Where:** System Settings.
- **Action:** click the tab **Operations**.

- **You should see:** a list of jobs, each with its name, a label "changes data" or "read-only", a description, a box that reads "Reason (required to apply)" and, at its right, the buttons **Dry run** and **Apply the plan**. Below them, "Recent runs". Checked live 12-17-26.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the jobs an administrator can run by hand.

### 3.10 Dry run of the demo campaign links (run sheet i6)

- **Where:** System Settings, the tab **Operations**, the job **Sandbox demo campaign links**.
- **Action:** click that job's **Dry run**.

- **You should see:** a report under the job naming the demo links, lead codes, ready-made lists and the import tool's demo template it would make. The job's name and buttons were checked live; the report's words were not, because Dry run was not pressed.
- **If not:** if the report says it is refused, stop and tell me exactly what it says.
- **What it does:** says what the job would put back. It changes nothing.

### 3.11 Apply the demo campaign links (run sheet i7)

- **Where:** the same job, **Sandbox demo campaign links**, on the tab **Operations**.
- **Action:** paste the reason below into the job's box "Reason (required to apply)", then click **Apply the plan**.

Reason:

```
142 clean night: put back the demo links after emptying the tables
```

- **You should see:** a report naming the demo links, lead codes, ready-made lists and the import template, as made, and a row for the job in "Recent runs".
- **If not:** if a message says the plan has changed, click **Dry run** again, read the new report, and tell me before applying. Any other message: stop and tell me its exact words.
- **What it does:** puts back the demo campaign links, the lead codes, the ready-made lists and the import template.

**Changes:** the applications' own database, and lead codes in the CRM. **Undo:** none needed; the nightly reset makes the same every night.

**Checkpoint:** send me the last lines of the dry run's report and of the apply's report.

## 4. Step k1, phases A and B — the stamp audit on Operations

**When:** after run sheet step (j), before step (l). **Signed in as:** `crm.config`, in an ordinary Chrome window. The job here settles phases A and B of the nightly stamp clean-up: each mentor's sign-in on the mentor's own contact, and each engagement's mentors on the engagement, its contacts, its client profile and its company. Phase C is the next section.

### 4.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 4.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which System Settings needs.

### 4.3 Open System Settings

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/setup/
```

- **You should see:** the page System Settings, with its tabs, among them **Operations**.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens System Settings.

### 4.4 Open the tab Operations

- **Where:** System Settings.
- **Action:** click the tab **Operations**.

- **You should see:** a list of jobs, each with its name, a label "changes data" or "read-only", a description, a box that reads "Reason (required to apply)" and, at its right, the buttons **Dry run** and **Apply the plan**. Below them, "Recent runs". Checked live 12-17-26.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the jobs an administrator can run by hand.

### 4.5 Dry run of the stamp audit (k1a)

- **Where:** System Settings, the tab **Operations**, the job **Assignment-stamp audit and heal**.
- **Action:** click that job's **Dry run**.

- **You should see:** (the job's name and buttons checked live; the report not checked live) a report whose last line begins `Summary:` and counts the engagements audited, those with missing stamps, and the mentor own-Contacts missing their User. A line beginning ✗ names each record missing a stamp.
- **If not:** if a line begins ⚠ or the report ends in an error, stop and paste the report.
- **What it does:** reads every assigned engagement and every mentor profile and lists the stamps the nightly clean-up would add. It changes nothing.

### 4.6 Apply the stamp audit (k1b)

- **Where:** the same job, **Assignment-stamp audit and heal**, on the tab **Operations**.
- **Action:** paste the reason below into the job's box "Reason (required to apply)", then click **Apply the plan**. If the dry run's `Summary:` line read 0 with missing stamps and 0 mentor own-Contacts missing their User, tick this step and the next without pressing anything: there is nothing to apply.

Reason:

```
142 clean night: settle the stamps before the capture
```

- **You should see:** the same lines, with "✚ healed:" under each record, and a line beginning `Healed` that counts the engagement records and mentor contacts healed.
- **If not:** if a message says the plan has changed, click **Dry run** again, read the new report, and tell me before applying. Any other message: stop and paste it.
- **What it does:** adds each missing sign-in to its record. It removes no one.

**Changes:** the CRM, the assigned users of the records the report names, merge-only. **Undo:** none by this job; an added sign-in would be removed by hand on its record.

### 4.7 Dry run again (k1c)

- **Where:** the same job, **Assignment-stamp audit and heal**.
- **Action:** click **Dry run**.

- **You should see:** the last line reads `Summary:` with `0 with missing stamps` and `0 mentor own-Contact(s) missing their User.`
- **If not:** stop and paste the report.
- **What it does:** proves a second run changes nothing. It changes nothing.

**Checkpoint:** send me the `Summary:` lines of the first and the last dry run, and the `Healed` line of the apply.

## 5. Step k1, phase C — restart the worker and read its log

**When:** straight after section 4. **Signed in as:** DigitalOcean with the Business Mentors Association's account. Phase C, the domain team on each partner and funder and on its company and contacts, has no button. It runs only in the application's worker, in the first pass after the worker starts (read from the code: `worker.py` lines 401 and 987 to 994). So a restart of the worker runs it now. The same pass runs phases A and B again, and phase D while the switch "Managers reach their own partners and funders" is on, as it is at the Association.

### 5.1 Open DigitalOcean's list of apps

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://cloud.digitalocean.com/apps
```

- **You should see:** DigitalOcean's sign-in page, or the list of apps with **bma-intake** among them.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens DigitalOcean's control panel.

### 5.2 Sign in to DigitalOcean

- **Where:** DigitalOcean's sign-in page. If the list of apps already shows **bma-intake**, tick this step and go on.
- **Action:** sign in with the Business Mentors Association's DigitalOcean account.

- **You should see:** the list of apps, with **bma-intake** among them.
- **If not:** if the list does not show **bma-intake**, you are signed in to another account: stop and tell me which apps it lists.
- **What it does:** signs in to the account that holds the Association's application.

### 5.3 Open the app bma-intake

- **Where:** DigitalOcean, the list of apps.
- **Action:** click **bma-intake**.

- **You should see:** the app's page, with its tabs, among them **Runtime Logs** and **Console**. The tab names are taken from `SYSTEM-ADMIN-TROUBLESHOOTING.md` § 1.6; not checked live, because the tester's browser does not reach DigitalOcean.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the Association's application in DigitalOcean.

### 5.4 Restart the worker (k1d)

- **Where:** the app **bma-intake** in DigitalOcean.
- **Action:** open the component **delivery-worker**, then choose its restart under **Actions**.

- **You should see:** the component restarting, then running again within a few minutes. **Not checked live** (the tester's browser does not reach DigitalOcean; the component `delivery-worker` exists, read from the app's specification): the way in is taken from `SYSTEM-ADMIN-TROUBLESHOOTING.md` § 5.5, which names it loosely ("the component, Actions, restart/redeploy that component"); the control's exact name, and whether DigitalOcean restarts one component alone, were not read.
- **If not:** if the only choice offered redeploys or rebuilds the whole application, do not press it: that is a deployment, and a different decision. Stop and tell me what the menu offers.
- **What it does:** stops the worker cleanly and starts it again. The worker finishes what it is doing first, and anything unfinished is picked up again. Its first pass runs the stamp clean-up.

**Changes:** the CRM, through the clean-up the restart starts: the domain team added to partner and funder records, their companies and contacts; any missing mentor stamps; and, by phase D, each partner's and funder's managers stamped on its records. All merge-only. **Undo:** none by a button; an addition would be removed by hand on its record.

### 5.5 Open the worker's runtime log

- **Where:** the app **bma-intake** in DigitalOcean.
- **Action:** click the tab **Runtime Logs**, and choose the component **delivery-worker** in its component picker.

- **You should see:** the worker's log, newest lines last. Not checked live: the picker's place on the tab.
- **If not:** stop and tell me exactly what you see.
- **What it does:** shows what the worker writes. It changes nothing.

### 5.6 Find the worker's start (k1e)

- **Where:** the runtime log of **delivery-worker**.
- **Action:** press Ctrl+F and paste the words below into the browser's find box.

```
worker started
```

- **You should see:** a line holding `worker started (async_delivery=`, stamped a minute or two after the restart.
- **If not:** wait two minutes and search again. If it is still missing, stop and tell me what the last lines show.
- **What it does:** proves the worker started again. It changes nothing.

### 5.7 Find the clean-up's summary line (k1e)

- **Where:** the runtime log of **delivery-worker**.
- **Action:** press Ctrl+F and paste the words below into the browser's find box.

```
assignment stamp reconciliation done
```

- **You should see:** a line after the `worker started` line, beginning `assignment stamp reconciliation done:` and followed by counts in braces. Copy the whole line. The counts to read are `teamRecords`, `teamHealed`, `engagementsHealed`, `mentorContactsHealed` and `errors`. That it comes in the worker's first pass is read from the code; how long after the start is not timed.
- **If not:** wait five minutes and search again. If it is still missing, stop and tell me: the setting `ASSIGNMENT_RECONCILE_SECONDS` may be 0 at the Association, which was not read.
- **What it does:** shows what phases A to C changed. It changes nothing.

### 5.8 Find the manager line (k1f)

- **Where:** the runtime log of **delivery-worker**.
- **Action:** press Ctrl+F and paste the words below into the browser's find box.

```
manager access reconciliation
```

- **You should see:** a line beginning `manager access reconciliation:` with the number of records, then `access given:`, `joined:`, `left:` and `errors:`. Copy the whole line. The list after `joined:` should be empty. That the worker lacks the provisioning administrator sign-in, so that nobody is joined, is inferred, not read.
- **If not:** if `joined:` names anyone, stop and tell me the line: a manager was put in a manager team, which Doug's ruling of 12-16-26 leaves out of this evening. If there is no such line at all, tell me; the switch may be off.
- **What it does:** shows what phase D did. It changes nothing.

### 5.9 Restart the worker again (k1g)

- **Where:** the app **bma-intake** in DigitalOcean.
- **Action:** open the component **delivery-worker**, then choose its restart under **Actions**.

- **You should see:** the component restarting, then running again within a few minutes. **Not checked live** (the tester's browser does not reach DigitalOcean; the component `delivery-worker` exists, read from the app's specification): the way in is taken from `SYSTEM-ADMIN-TROUBLESHOOTING.md` § 5.5, which names it loosely ("the component, Actions, restart/redeploy that component"); the control's exact name, and whether DigitalOcean restarts one component alone, were not read.
- **If not:** if the only choice offered redeploys or rebuilds the whole application, do not press it: that is a deployment, and a different decision. Stop and tell me what the menu offers.
- **What it does:** stops the worker cleanly and starts it again. The worker finishes what it is doing first, and anything unfinished is picked up again. Its first pass runs the stamp clean-up.

**Changes:** the CRM, only if the first pass left something; it is expected to change nothing. **Undo:** none needed.

### 5.10 Find the second summary line (k1g)

- **Where:** the runtime log of **delivery-worker**, the tab **Runtime Logs**.
- **Action:** press Ctrl+F, paste the words below into the browser's find box, and go to the newest match, after the second `worker started` line.

```
assignment stamp reconciliation done
```

- **You should see:** `'teamHealed': 0`, `'engagementsHealed': 0` and `'mentorContactsHealed': 0` in the line; and on the newest `manager access reconciliation:` line, nothing after `access given:` and nothing after `joined:`.
- **If not:** stop and send me both lines.
- **What it does:** proves the second run changes nothing. It changes nothing.

**Checkpoint:** send me the two `assignment stamp reconciliation done:` lines and the two `manager access reconciliation:` lines, whole.

## 6. Steps k2 to k4 — the other nightly jobs on Operations

**When:** after section 5, before run sheet step (l). **Signed in as:** `crm.config`, in an ordinary Chrome window. What each of these jobs prints when it has nothing to do was not read (run sheet, section 7, item 5). A change any of them lists is applied only with Doug's go, as one more step, and its dry run repeated.

### 6.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 6.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which System Settings needs.

### 6.3 Open System Settings

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/setup/
```

- **You should see:** the page System Settings, with its tabs, among them **Operations**.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens System Settings.

### 6.4 Open the tab Operations

- **Where:** System Settings.
- **Action:** click the tab **Operations**.

- **You should see:** a list of jobs, each with its name, a label "changes data" or "read-only", a description, a box that reads "Reason (required to apply)" and, at its right, the buttons **Dry run** and **Apply the plan**. Below them, "Recent runs". Checked live 12-17-26.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the jobs an administrator can run by hand.

### 6.5 Dry run of the contact details check (k2)

- **Where:** System Settings, the tab **Operations**, the job **Check contact details now**.
- **Action:** click that job's **Dry run**.

- **You should see:** a report that lists nothing to start, end or re-mark.
- **If not:** if it lists a change or an error, copy the report and tell me.
- **What it does:** proves the contact details agree with the contacts. It changes nothing.

### 6.6 Dry run of the partner and funder associations (k3)

- **Where:** System Settings, the tab **Operations**, the job **Partner and funder associations**.
- **Action:** click that job's **Dry run**.

- **You should see:** a report that lists nothing to write or move.
- **If not:** if it lists a change or an error, copy the report and tell me.
- **What it does:** proves the partner and funder ties are settled. It changes nothing.

### 6.7 Dry run of the Prospect Stale sweep (k4)

- **Where:** System Settings, the tab **Operations**, the job **Prospect Stale sweep**.
- **Action:** click that job's **Dry run**.

- **You should see:** a report that lists no prospect to move, or a short list.
- **If not:** if it lists a change or an error, copy the report and tell me.
- **What it does:** finds what the nightly sweep would write on the first night. It changes nothing.

### 6.8 Dry run of the lead levels (k4)

- **Where:** System Settings, the tab **Operations**, the job **Lead levels**.
- **Action:** click that job's **Dry run**.

- **You should see:** a report that lists no lead whose level would change, or a short list.
- **If not:** if it lists a change or an error, copy the report and tell me.
- **What it does:** finds what the sweep would write to the leads' levels. It changes nothing.

### 6.9 Dry run of the lead fit scores (k4)

- **Where:** System Settings, the tab **Operations**, the job **Lead fit scores**.
- **Action:** click that job's **Dry run**.

- **You should see:** a count of open leads with no fit score: 0, or a short list.
- **If not:** if it lists a change or an error, copy the report and tell me.
- **What it does:** finds the leads the worker would score. It changes nothing.

**Checkpoint:** send me the report of each of the five dry runs, or its last lines where it is long.

## 7. Step m3 — change one record by hand

**When:** after run sheet step l10, before step m5. **Signed in as:** `crm.config`, in an ordinary Chrome window. The record is the training mentor Tony Tiger's profile, the field Status notes; the run sheet left the choice open, and this page made it. Mentor Administration's roster, the profile and its Edit pop-up were checked on screen on 12-17-26; the save was not.

### 7.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 7.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which opens every application.

### 7.3 Open Mentor Administration

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/mentoradmin/
```

- **You should see:** the mentor roster, a grid of mentors with a search box that reads "Search every column" in its toolbar.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the list of mentor profiles.

### 7.4 Search for Tony Tiger

- **Where:** Mentor Administration, the search box in the roster's toolbar.
- **Action:** paste the text below into the search box.

```
Tony Tiger
```

- **You should see:** one row, Tony Tiger.
- **If not:** stop and tell me what the roster shows.
- **What it does:** finds the record to change. It changes nothing.

### 7.5 Open Tony Tiger's profile

- **Where:** the roster, the row Tony Tiger.
- **Action:** click the name **Tony Tiger** once.

- **You should see:** Tony Tiger's profile, with the tabs Details, Documents, Analytics, History, Feedback and Ambassador, and an **Edit** button. The profile does not show Status notes; the next step reads it.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the record to change, and records its old value.

### 7.6 Open the Edit pop-up

- **Where:** Tony Tiger's profile in Mentor Administration.
- **Action:** click **Edit**.

- **You should see:** a pop-up headed "Edit Tony Tiger", with a group "Mentoring now" that holds the box Status notes, below the pause dates. Write down what the box holds; write "empty" if it is empty (it was empty on 12-17-26).
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the edit form.

### 7.7 Type the new Status notes

- **Where:** the Edit pop-up, the group "Mentoring now", the box Status notes.
- **Action:** replace whatever the box holds with the text below.

```
142 proof: changed by hand before the reset
```

- **You should see:** the box holds exactly that text.
- **If not:** stop and tell me what the box holds.
- **What it does:** prepares the change. Nothing is saved yet.

### 7.8 Save

- **Where:** the foot of the Edit pop-up.
- **Action:** click **Save changes**. Do not click **Save teams**, which belongs to the teams list higher in the pop-up.

- **You should see:** the pop-up closes (not checked live). Status notes is not shown on the profile; opening **Edit** again shows "142 proof: changed by hand before the reset" in the box.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** writes the change to the CRM, so that the reset of run sheet step m6 can be seen to undo it.

**Changes:** the CRM, Tony Tiger's Status notes. **Undo:** the reset of run sheet step m6 puts back the value the new baseline holds.

**Checkpoint:** send me the old value of Status notes you wrote down.

## 8. Before step m5 — write down one event's date and one meeting's date

**When:** after section 7, before run sheet step m5. **Signed in as:** `crm.config`, in an ordinary Chrome window. These are the dates step m7 compares with, after the date shift. The columns that show each date were checked on screen on 12-17-26.

### 8.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 8.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which opens every application.

### 8.3 Open Event Administration

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/events/
```

- **You should see:** the list of events, with a search box that reads "Search every column" and the words "Filtered by: Show" in its toolbar.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the list of events.

### 8.4 Write down the event's date

- **Where:** Event Administration, the search box in the list's toolbar.
- **Action:** paste the text below into the search box.

```
Hiring Your First Employee
```

- **You should see:** one row, `Hiring Your First Employee`, with its date and time in the column When, written without a year, for example "Dec 17 · 12:00 PM - 1:00 PM | IN PERSON" (seen 12-17-26). Write them down.
- **If not:** if no row or two rows show, stop and tell me what the list shows.
- **What it does:** records the event's date before the shift. It changes nothing.

### 8.5 Open Partner Management

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/partnersessions/
```

- **You should see:** the list of partners, with a search box in its toolbar.
- **If not:** if the list is empty, stop and tell me. On 12-17-26 an administrator with no manager profile saw all 8 partners.
- **What it does:** opens the list of partners.

### 8.6 Search for the partner

- **Where:** Partner Management, the search box in the list's toolbar.
- **Action:** paste the text below into the search box.

```
Cuyahoga Small Business Alliance
```

- **You should see:** one row, Cuyahoga Small Business Alliance.
- **If not:** stop and tell me what the list shows.
- **What it does:** finds the partner. It changes nothing.

### 8.7 Open the partner

- **Where:** Partner Management, the row Cuyahoga Small Business Alliance.
- **Action:** click the name **Cuyahoga Small Business Alliance** in the column Partner (the first column). The same name in the column Company opens only a company pop-up; close it with **Close**.

- **You should see:** the partner's record, in a new tab, with its tabs Overview, Details, Sessions, Referred Clients, Events, Campaigns, Documents, Communications, Analytics and History. The tab Sessions carries its count, for example "Sessions 4".
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the partner's record.

### 8.8 Write down one meeting's date

- **Where:** the record of Cuyahoga Small Business Alliance.
- **Action:** click the tab **Sessions**.

- **You should see:** the meetings, with the columns Session, Status, Type and When. Write down the When of the meeting named `2026-09-28 - Cuyahoga Small Business Alliance` (it read Sep 28, 2026, 11:00 AM on 12-17-26). Checked up to the screen: on 12-17-26 the tab listed 7 meetings, the four seeded ones and three Cancelled test meetings of December 24 and 25 that are newer than the restored copy; after the restore four are expected, which is inferred.
- **If not:** stop and tell me what the tab shows.
- **What it does:** records the meeting's date before the shift. It changes nothing.

**Checkpoint:** send me the event's date and time, and the meeting's name and date, as you wrote them down.

## 9. Step m4 — submit one public form

**When:** after section 8, before run sheet step m5. **Signed in as:** nobody, in a private Chrome window, for the form; `crm.config`, in an ordinary window, for Submission Admin. The form is Request Information. The address ends in `@example.com`, which no one receives.

### 9.1 Open the form in a private window

- **Where:** Chrome, a new private window (Ctrl+Shift+N).
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/info-request/
```

- **You should see:** the page "Request Information", with the boxes First Name, Last Name, Email, Phone (optional), the text-message tick box, Company / Business Name, "What would you like to know?" and "How did you hear about Business Mentors Association?", and the button **Send Request** (checked live 12-17-26).
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the public form, signed in as nobody.

### 9.2 Fill in First Name

- **Where:** the form "Request Information", in the private window.
- **Action:** paste the value below into the box First Name.

First Name:

```
Proof
```

- **You should see:** the box First Name shows the value.
- **If not:** stop and tell me exactly what the box shows.
- **What it does:** fills one box of the form. Nothing is sent yet.

### 9.3 Fill in Last Name

- **Where:** the form "Request Information", in the private window.
- **Action:** paste the value below into the box Last Name.

Last Name:

```
Clean Night
```

- **You should see:** the box Last Name shows the value.
- **If not:** stop and tell me exactly what the box shows.
- **What it does:** fills one box of the form. Nothing is sent yet.

### 9.4 Fill in Email

- **Where:** the form "Request Information", in the private window.
- **Action:** paste the value below into the box Email.

Email:

```
clean-night-proof-142@example.com
```

- **You should see:** the box Email shows the value.
- **If not:** stop and tell me exactly what the box shows.
- **What it does:** fills one box of the form. Nothing is sent yet.

### 9.5 Fill in What would you like to know?

- **Where:** the form "Request Information", in the private window.
- **Action:** paste the value below into the box "What would you like to know?".

What would you like to know?:

```
A test of the clean night's proof. Please ignore.
```

- **You should see:** the box "What would you like to know?" shows the value.
- **If not:** stop and tell me exactly what the box shows.
- **What it does:** fills one box of the form. Nothing is sent yet.

### 9.6 Send the form

- **Where:** the form "Request Information", in the private window. The boxes Phone, the text-message box, Company / Business Name and "How did you hear" stay empty.
- **Action:** click **Send Request**.

- **You should see:** "Thank you." and "Your request has been received." (not checked live: it needs the press).
- **If not:** stop and tell me the exact words of any message on the page.
- **What it does:** submits one information request, which the applications record and deliver to the CRM.

**Changes:** the applications' own database and the CRM: a contact, a lead and an information request for "Proof Clean Night". **Undo:** the resets of run sheet steps m6, m8 and m12 remove them.

### 9.7 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 9.8 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which opens Submission Admin.

### 9.9 Open Submission Admin

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/ops/
```

- **You should see:** the queue of submissions, with a search box that reads "Search every column" and the words "Filtered by: Response status" in its toolbar.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens Submission Admin.

### 9.10 Search for the submission

- **Where:** Submission Admin, the search box in the queue's toolbar.
- **Action:** paste the text below into the search box.

```
clean-night-proof-142@example.com
```

- **You should see:** one row, Form `info-request`, with `clean-night-proof-142@example.com` in the column Submitter. The queue shows the submitter's email, not the name.
- **If not:** click the **Clear** beside "Filtered by: Response status" and look again. If it is still missing after two minutes, stop and tell me what the queue shows.
- **What it does:** proves the submission was recorded. It changes nothing.

**Checkpoint:** send me the words the form's page showed after sending, and the row Submission Admin shows.

## 10. Step m7 — read the shifted dates

**When:** after run sheet step m6, before step m8. **Signed in as:** `crm.config`, in an ordinary Chrome window. The restore of step m6 may have ended the sign-in, so sign in again. Each date should be exactly seven days later than the one you wrote down before step m5.

### 10.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 10.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which opens every application.

### 10.3 Open Event Administration

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/events/
```

- **You should see:** the list of events, with a search box that reads "Search every column" and the words "Filtered by: Show" in its toolbar.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the list of events.

### 10.4 Read the event's date

- **Where:** Event Administration, the search box in the list's toolbar.
- **Action:** paste the text below into the search box.

```
Hiring Your First Employee
```

- **You should see:** one row, `Hiring Your First Employee`, dated seven days after the date you wrote down before step m5, at the same time.
- **If not:** stop and tell me both dates.
- **What it does:** proves the event's date moved one week. It changes nothing.

### 10.5 Open Partner Management

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/partnersessions/
```

- **You should see:** the list of partners, with a search box in its toolbar.
- **If not:** if the list is empty, stop and tell me. On 12-17-26 an administrator with no manager profile saw all 8 partners.
- **What it does:** opens the list of partners.

### 10.6 Search for the partner

- **Where:** Partner Management, the search box in the list's toolbar.
- **Action:** paste the text below into the search box.

```
Cuyahoga Small Business Alliance
```

- **You should see:** one row, Cuyahoga Small Business Alliance.
- **If not:** stop and tell me what the list shows.
- **What it does:** finds the partner. It changes nothing.

### 10.7 Open the partner

- **Where:** Partner Management, the row Cuyahoga Small Business Alliance.
- **Action:** click the name **Cuyahoga Small Business Alliance** in the column Partner (the first column). The same name in the column Company opens only a company pop-up; close it with **Close**.

- **You should see:** the partner's record, in a new tab, with its tabs Overview, Details, Sessions, Referred Clients, Events, Campaigns, Documents, Communications, Analytics and History. The tab Sessions carries its count, for example "Sessions 4".
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the partner's record.

### 10.8 Read the meeting's date

- **Where:** the record of Cuyahoga Small Business Alliance.
- **Action:** click the tab **Sessions**.

- **You should see:** the meeting `2026-09-28 - Cuyahoga Small Business Alliance` (the name keeps its old date; only When moves), dated seven days after the date you wrote down.
- **If not:** stop and tell me both dates.
- **What it does:** proves the meeting's date moved one week. It changes nothing.

**Checkpoint:** send me the event's date and the meeting's date as they show now.

## 11. Step m15 — everything is back as captured

**When:** after run sheet step m14. **Signed in as:** `crm.config`, in an ordinary Chrome window. The restore of step m8 may have ended the sign-in, so sign in again.

### 11.1 Open the applications

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the sign-in box, with the boxes Username and Password, or the home page with the administrator's name at the top right.
- **If not:** if the home page shows another name, open the menu under that name, choose **Sign Out** (checked live), and do this step again. Anything else: stop and tell me exactly what the page shows.
- **What it does:** opens the Business Mentors Association's applications.

### 11.2 Sign in as the administrator

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`. If the home page already shows the administrator's name, tick this step and go on.
- **Action:** paste the user name below into Username. Type the password from the line beginning `ESPO_ADMIN_PASS=` or `ADMIN_PASS=` in `~/.config/cbm-bma/bma.env` into Password. Press the sign-in button.

Username:

```
crm.config
```

- **You should see:** the home page, with the administrator's name at the top right.
- **If not:** stop and tell me the exact words of any message.
- **What it does:** signs in with an administrator sign-in, which opens every application.

### 11.3 Open Mentor Administration

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/mentoradmin/
```

- **You should see:** the mentor roster, with a search box that reads "Search every column" in its toolbar.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the list of mentor profiles.

### 11.4 Search for Tony Tiger

- **Where:** Mentor Administration, the search box in the roster's toolbar.
- **Action:** paste the text below into the search box.

```
Tony Tiger
```

- **You should see:** one row, Tony Tiger.
- **If not:** stop and tell me what the roster shows.
- **What it does:** finds the record changed in step m3. It changes nothing.

### 11.5 Read Tony Tiger's Status notes

- **Where:** the roster, the row Tony Tiger.
- **Action:** click the name **Tony Tiger**, then click **Edit**, read the box Status notes in the group "Mentoring now", and press Escape to close the pop-up without saving.

- **You should see:** Status notes holds the old value you wrote down before changing it, and not "142 proof: changed by hand before the reset".
- **If not:** stop and tell me what Status notes shows.
- **What it does:** proves the reset undid a change made after the capture. It changes nothing.

### 11.6 Open Submission Admin

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/ops/
```

- **You should see:** the queue of submissions, with a search box that reads "Search every column" and the words "Filtered by: Response status" in its toolbar.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens Submission Admin.

### 11.7 Search for the submission

- **Where:** Submission Admin, the search box in the queue's toolbar.
- **Action:** paste the text below into the search box.

```
clean-night-proof-142@example.com
```

- **You should see:** no row with that email in the column Submitter, also after clicking the **Clear** beside "Filtered by: Response status".
- **If not:** stop and tell me what the row shows.
- **What it does:** proves the emptying of run sheet step m12 removed the submission. It changes nothing.

### 11.8 Open Event Administration

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/events/
```

- **You should see:** the list of events, with a search box that reads "Search every column" and the words "Filtered by: Show" in its toolbar.
- **If not:** stop and tell me exactly what the page shows.
- **What it does:** opens the list of events.

### 11.9 Read the event's date

- **Where:** Event Administration, the search box in the list's toolbar.
- **Action:** paste the text below into the search box.

```
Hiring Your First Employee
```

- **You should see:** one row, `Hiring Your First Employee`, with the date and time you wrote down before step m5.
- **If not:** stop and tell me both dates.
- **What it does:** proves the reset without the force put the dates back as captured. It changes nothing.

### 11.10 Open Partner Management

- **Where:** the same tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/partnersessions/
```

- **You should see:** the list of partners, with a search box in its toolbar.
- **If not:** if the list is empty, stop and tell me. On 12-17-26 an administrator with no manager profile saw all 8 partners.
- **What it does:** opens the list of partners.

### 11.11 Search for the partner

- **Where:** Partner Management, the search box in the list's toolbar.
- **Action:** paste the text below into the search box.

```
Cuyahoga Small Business Alliance
```

- **You should see:** one row, Cuyahoga Small Business Alliance.
- **If not:** stop and tell me what the list shows.
- **What it does:** finds the partner. It changes nothing.

### 11.12 Open the partner

- **Where:** Partner Management, the row Cuyahoga Small Business Alliance.
- **Action:** click the name **Cuyahoga Small Business Alliance** in the column Partner (the first column). The same name in the column Company opens only a company pop-up; close it with **Close**.

- **You should see:** the partner's record, in a new tab, with its tabs Overview, Details, Sessions, Referred Clients, Events, Campaigns, Documents, Communications, Analytics and History. The tab Sessions carries its count, for example "Sessions 4".
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the partner's record.

### 11.13 Read the meeting's date

- **Where:** the record of Cuyahoga Small Business Alliance.
- **Action:** click the tab **Sessions**.

- **You should see:** the meeting `2026-09-28 - Cuyahoga Small Business Alliance` (the name keeps its old date; only When moves), with the date you wrote down before step m5.
- **If not:** stop and tell me both dates.
- **What it does:** proves the meeting's date is back as captured. It changes nothing.

**Checkpoint:** send me Tony Tiger's Status notes, whether Submission Admin listed Proof Clean Night, and the event's and the meeting's dates as they show now.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-17-26 23:24 | Claude (Claude Code, helper) | One action per step (rule 2): step 3.4 split into 3.4 (open the tab Console) and 3.5 (choose the component web); step 9.2 split into 9.2 to 9.5, one for each box of the form, and 9.6 (send the form). Later steps of sections 3 and 9 renumbered (3.6 to 3.11, 9.7 to 9.10); no other line named them. |
| 0.2 | 12-17-26 22:20 | Claude (Claude Code, tester) | Checked on screen at the Association, read-only, 12-17-26 22:11 to 22:15, as `tester.admin@bma.test`. Corrected: Doug's row and User name; the account page's heading; Edit pop-up "Edit Doug Bower"; the five actions under Other actions (warning against "Stop the password and email a link"); the password-link pop-up's text; the email's subject (from code); Tony Tiger's Status notes sit in the group "Mentoring now" of the Edit pop-up and are not shown on the profile, and the button is "Save changes", not "Save teams"; the events list's When column has no year and the list is filtered by Show; a partner opens in a new tab from the Partner column only, and its Sessions tab held 7 meetings today, so the step names the meeting to note; Submission Admin shows the submitter's email, so the search is by email. DigitalOcean screens and every report after a press remain not checked live. |
| 0.1 | 12-17-26 00:43 | Claude (Claude Code, helper) | First version, from the run sheet's revision 0.4: steps e6, (h), the screen parts of i1, i6 and i7, k1 to k4, m3, m4, m7 and m15, in eleven sections, each opening with its own sign-in. One action per step. Written from the code; each control that could not be read from it is marked "not verified". |
