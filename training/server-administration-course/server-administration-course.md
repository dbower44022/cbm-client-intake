# Server Administration — reading and looking after the CRM server

Last Updated: 12-02-26 18:50 · Revision 0.1 — see change log at the end.

A tour of the Server Administration page for the System Management Team: what a server's card says, what the trends, the DigitalOcean part and the security tab show, what each maintenance action does and when it is the fix, and the safeguards around them. It runs on the Business Mentors Association's training system and takes about 30 minutes. Every screen is explained in the staff guide, *Server Administration — staff guide*.

**You run no action in this course.** The training sign-in is a member of the System Management Team but not a CRM administrator, so the page refuses every change in words — which section 5 shows you on purpose. Running actions is for a CRM administrator, on their own chapter's server.

**Status.** Draft (plan phase 5c, 12-02-26), not yet run by a test user.

Every value to type is in its own box. Copy it and paste it rather than typing.

## Before you start

**Once, by an administrator** (in **System Settings** on the training system, the Settings tab), check that **Server Administration** and **Training courses** read On, and that **Training sign-ins** holds an entry for the role *System Management*: a training login that is a member of the System Management Team and is not a CRM administrator.

**Each test user needs:**

- Chrome, with private windows allowed.
- **Keep this course page in a normal window, and do every exercise in a private window.** A browser holds one sign-in per site in its normal windows and another in its private windows. The training system is the same site as this course, so signing in to an exercise in the window that holds the course would sign the course out of your name.
- The **System Management** training sign-in. The course page in the application fills it in here; a page made from this file names it only, because it is public, so ask the trainer: {{signin:System Management}}
- About 30 minutes. Nothing you do changes the training system.

## 1. Open the page

### 1.1 Open Server Administration on the training system

- **Where:** Chrome, a new private window (Ctrl+Shift+N), the address bar.
- **Action:** paste the address below and press Enter.

```
{{training_url}}/servers/
```

- **You should see:** the sign-in page of the training system.
- **If not:** stop and tell the trainer what the page shows.
- **What it does:** opens the page in a window whose sign-in is kept apart from this course's.

### 1.2 Sign in as the System Management training login

- **Where:** the private window, the sign-in page.
- **Action:** type the username and password of the System Management training sign-in (Before you start) and click **Sign in**.
- **You should see:** the page *Server Administration*, with *Signed in as* and the training login's name at the top right, and the tabs **Health**, **Actions** and **Logs and security**.
- **If not:** if the page says the account is not authorized, stop and tell the trainer: the login is not in the System Management Team.
- **What it does:** the page is for the System Management Team; administrators always see it too.

**Checkpoint:** type the name of the server card the page shows.

## 2. Read a server's card

### 2.1 Read the card's marking

- **Where:** the private window, Server Administration, **Health** tab, the server's card.
- **Action:** look at the word beside the server's name.
- **You should see:** **Normal** (green edge), **Needs attention** (amber) or **Problem** (red). Problem means something is down now; Needs attention means something will go wrong if nobody acts.
- **If not:** if the card says *Not connected*, the server's agent has not reported yet: tell the trainer.
- **What it does:** the marking is the worst of the reasons listed under it.

### 2.2 Read the reasons

- **Where:** the same card, the bullet list under the name.
- **Action:** read each reason.
- **You should see:** each reason in words, worst first, such as *2 security updates are waiting.*, or *All readings are normal.* The staff guide's table (§ 3) gives what to do for each one.
- **If not:** nothing to do; any reason is a good one to look up in the guide.
- **What it does:** every reason the page shows is also an email to the chapter's alert address when it starts, and another when it is resolved.

### 2.3 Read the figures

- **Where:** the same card, the two columns under the reasons.
- **Action:** find the lines **Last report**, **Disk /**, **Scheduled jobs**, **Certificate** and **Database copy**.
- **You should see:** *Last report* within the last two minutes; the disk's fullness; when the CRM's scheduled jobs last ran; the certificate's days left; when the last database copy was written.
- **If not:** a *Last report* older than five minutes means the server or its agent is silent; the card would also say *Silent*.
- **What it does:** the agent on the server sends these once a minute; the database copy is written every night at 02:00 server time.

### 2.4 Open the trends

- **Where:** the same card, the line **Trends:**.
- **Action:** click **Last 24 hours**.
- **You should see:** three small charts: *Processor % busy*, *Memory % used* and *Fullest disk % full*, in UTC.
- **If not:** *No data in this range* means the server joined less than an hour ago.
- **What it does:** a disk line climbing steadily is the warning to clean up before the alert fires.

**Checkpoint:** type the card's marking and its first reason, word for word.

## 3. What DigitalOcean says

### 3.1 Read the DigitalOcean part of the card

- **Where:** the same card, the part headed **DigitalOcean**.
- **Action:** read the lines **Droplet**, **Server backups**, **Newest backup** and **Snapshots**.
- **You should see:** the droplet's name, size and region; whether DigitalOcean's own server backups are on; the newest backup; the snapshots.
- **If not:** *Not linked to a droplet yet* means the DigitalOcean token is missing or the server has not been matched; an administrator links it.
- **What it does:** DigitalOcean is read every five minutes with a token that can only read.

### 3.2 Read the strip above the tabs

- **Where:** the private window, Server Administration, the line above the tabs.
- **Action:** read it.
- **You should see:** *This application* with its deployment's state and commit, and *Spend this month* with an amount.
- **If not:** a red line names what DigitalOcean refused.
- **What it does:** the application's own hosting is shown only: it is never changed from this page.

**Checkpoint:** type whether the server's DigitalOcean server backups are on or off.

## 4. The security tab

### 4.1 Read the ports open to the internet

- **Where:** the private window, Server Administration, the **Logs and security** tab.
- **Action:** read the list **Ports open to the internet**.
- **You should see:** port numbers with the program behind each, such as *443 — docker-proxy*.
- **If not:** *Not read yet* means the server's agent is older than 1.1.0.
- **What it does:** a port served by *docker-proxy* is reachable from the internet even when the server's own firewall does not allow it, because Docker sets its own rules. A port there that should not be public is a finding to report.

### 4.2 Read the rest of the tab

- **Where:** the same tab.
- **Action:** read **Failed SSH sign-ins**, **DigitalOcean firewall** and **CRM administrator accounts**.
- **You should see:** a count for the last hour, the firewall's rules or a line saying none covers the droplet, and the CRM's administrator logins.
- **If not:** nothing to do.
- **What it does:** an administrator login nobody recognises is a finding to report at once.

**Checkpoint:** type the port numbers listed under Ports open to the internet.

## 5. The actions, and who may run them

### 5.1 Read the action menu

- **Where:** the private window, Server Administration, the **Actions** tab.
- **Action:** read the nine buttons, and hold the mouse over one to read what it does.
- **You should see:** *Take a snapshot*, *Restart one container*, *Clear cache and rebuild*, *Apply a CRM patch*, *Apply operating system updates*, *Reboot*, *Clean up disk space*, *Renew the certificate*, *Fix upload folder ownership*. A button ending *(off on this server)* is switched off on the server itself.
- **If not:** if the tab shows no buttons, the server is not connected.
- **What it does:** every action is named; nobody types a command.

### 5.2 Read the history

- **Where:** the same tab, the table below the buttons.
- **Action:** find a row whose **Snapshot** column holds a name starting *sa-*, and click its **Result**.
- **You should see:** who asked, when, the snapshot taken first, and what the action printed.
- **If not:** *No action has been run on this server yet* — read the next step anyway.
- **What it does:** before any action that can change data, the agent writes a database copy and DigitalOcean takes a snapshot of the whole server; only if both succeed does the action run. The copy is the way back for the CRM's data, the snapshot for the whole server.

### 5.3 Try an action as someone who is not an administrator

- **Where:** the same tab, the button **Reboot**.
- **Action:** click **Reboot**.
- **You should see:** a red message at the top: *Only a CRM administrator can run an action on a server.* Nothing else happens.
- **If not:** if a form opens asking for the server's name, stop: the training login is an administrator, and the course must not continue with it. Tell the trainer.
- **What it does:** the System Management Team sees everything; only a CRM administrator changes anything, after typing the server's name to confirm.

**Checkpoint:** type the red message, word for word.

## When each action is the fix

- **A container is down or unhealthy:** Restart one container. *espocrm* takes the CRM down for about a minute.
- **The CRM's scheduled jobs stopped:** restart the container *espocrm-daemon*.
- **A disk is filling:** Clean up disk space.
- **The certificate is running out, or its renewal failed:** Renew the certificate.
- **Security updates are waiting:** Apply operating system updates, security only; then, at a quiet time, Reboot if the card asks for one.
- **Uploads fail after a restore:** Fix upload folder ownership.
- **Before anything risky done by hand:** Take a snapshot.
- **A new patch of the CRM is out** (same version, a later last number): Apply a CRM patch. A new version is never a patch, and the page refuses it.

Each action that can change data takes a snapshot first, and **each snapshot costs a little every month** until someone deletes it in DigitalOcean.

**Switching an action off on one server.** The file `/etc/cbm-agent/actions.conf` on the server lists the actions it allows. A `#` before a line switches that action off there, whatever the page asks. Only someone with root on the server can change it.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-02-26 18:50 | Claude (Claude Code) | Created (prds/server-admin-plan.md phase 5c): reading a card, its trends, DigitalOcean's part and the security tab, the action menu and its history, and an action refused for someone who is not an administrator. Draft. |
