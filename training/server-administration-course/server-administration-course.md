# Server Administration — reading and looking after the CRM server

Last Updated: 12-10-26 03:55 · Revision 0.6 — see change log at the end.

A tour of the Server Administration page for the System Management Team: what the list of servers and a server's Details tab say, what the Performance charts, the DigitalOcean panel and the security tab show, what each maintenance action does and when it is the fix, and the safeguards around them. It runs on the Business Mentors Association's training system and takes about 30 minutes. Every screen is explained in the staff guide, *Server Administration — staff guide*.

**You run no action in this course.** The training sign-in is a member of the System Management Team but not a CRM administrator, so the page refuses every change in words — which section 5 shows you on purpose. Running actions is for a CRM administrator, on their own chapter's server.

**Status.** Draft (plan phase 5c, 12-02-26; rewritten for the new layout, phase 6, 12-04-26), not yet run by a test user.

Every value to type is in its own box. Copy it and paste it rather than typing.

## For the trainer

**Once, by an administrator** (in **System Settings** on the training system, the Settings tab), check that **Server Administration** and **Training courses** read On, and that **Training sign-ins** holds an entry for the role *System Management*: a training login that is a member of the System Management Team and is not a CRM administrator.

## Before you start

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
- **You should see:** the page *Server Administration*, with *Signed in as* and the training login's name at the top right, and a grid listing the servers, with the buttons **Add Server**, **View Server** and **Other Actions ▾** on the right above it.
- **If not:** if the page says the account is not authorized, stop and tell the trainer: the login is not in the System Management Team.
- **What it does:** the page is for the System Management Team; administrators always see it too.

**Checkpoint:** type the name of the server the grid lists.

## 2. Read a server

### 2.1 Read the server's status on the list

- **Where:** the private window, Server Administration, the grid of servers, the server's row.
- **Action:** read the **Status** column and the **Why this status** column, the last one on the right.
- **You should see:** **Normal**, **Needs attention**, **Problem** or **Not connected**, and, under Why this status, the most serious thing found, in words. Problem means something is down now; Needs attention means something will go wrong if nobody acts.
- **If not:** if the row says *Not connected*, the server's agent has not reported yet: tell the trainer.
- **What it does:** the status is the worst of the server's reasons; the grid shows the most serious of them.

### 2.2 Open the server and read its reasons

- **Where:** the same row, the server's name in the **Server** column.
- **Action:** click the server's name.
- **You should see:** the server's own page: its name and status at the top, **Back to the list** on the left, **Other Actions ▾** on the right, and the tabs **Details**, **Performance**, **Actions** and **Logs and security**. On the **Details** tab, the **Status** panel lists every reason in words, worst first, such as *2 security updates are waiting.*, or *All readings are normal.* The staff guide's table (§ 3) gives what to do for each one.
- **If not:** if nothing opens, double-click the row instead.
- **What it does:** every reason the page shows is also an email to the chapter's alert address when it starts, and another when it is resolved.

### 2.3 Read the figures

- **Where:** the same page, the **Details** tab, the panels **Status**, **The server** and **The CRM**.
- **Action:** find the lines **Last report**, **Disk /**, **CRM version**, **Newer release**, **Scheduled jobs**, **Certificate** and **Database copy**.
- **You should see:** *Last report* within the last two minutes; the disk's fullness; the CRM's version and either a newer release or *Up to date*; when the CRM's scheduled jobs last ran; the certificate's days left; when the last database copy was written.
- **If not:** a *Last report* older than five minutes means the server or its agent is silent; the reasons would also say *Silent*.
- **What it does:** the agent on the server sends these once a minute; the database copy is written every night at 02:00 server time.

### 2.4 Read the performance charts

- **Where:** the same page, the tab **Performance**.
- **Action:** click **Performance**, read the charts, then click **Last 30 days** above them.
- **You should see:** four wide charts: *Processor % busy*, *Memory % used*, *Disk % full* (one line per disk) and *Network, megabits per second* (in and out), in UTC. Last 30 days changes all four.
- **If not:** *No data in this range* means the server joined less than an hour ago. A Network chart saying *Not collected by this agent* means the server's agent is older than 1.3.0.
- **What it does:** a disk line climbing steadily is the warning to clean up before the alert fires.

**Checkpoint:** type the server's status and its Why this status, word for word.

## 3. What DigitalOcean says

### 3.1 Read the DigitalOcean panel

- **Where:** the same page, the tab **Details**, the panel **DigitalOcean**.
- **Action:** click **Details**, then read the lines **Droplet**, **Server backups**, **Newest backup** and **Snapshots**.
- **You should see:** the droplet's name, size and region; whether DigitalOcean's own server backups are on; the newest backup; the snapshots.
- **If not:** *Not linked to a droplet yet* means the DigitalOcean token is missing or the server has not been matched; an administrator links it.
- **What it does:** DigitalOcean is read every five minutes with a token that can only read.

### 3.2 Read the strip above the list

- **Where:** the same page, the button **Back to the list** at the top left; then the line above the grid.
- **Action:** click **Back to the list**, then read the line above the grid.
- **You should see:** *This application* with its deployment's state and commit, and *Spend this month* with an amount.
- **If not:** a red line names what DigitalOcean refused.
- **What it does:** the application's own hosting is shown only: it is never changed from this page.

**Checkpoint:** type whether the server's DigitalOcean server backups are on or off.

## 4. The security tab

### 4.1 Read the ports open to the internet

- **Where:** the private window, Server Administration, the server's name in the grid.
- **Action:** click the server's name, then the tab **Logs and security**, and read the panel **Ports open to the internet**.
- **You should see:** port numbers with the program behind each, such as *443 — docker-proxy*.
- **If not:** *Not read yet* means the server's agent is older than 1.1.0.
- **What it does:** a port served by *docker-proxy* is reachable from the internet even when the server's own firewall does not allow it, because Docker sets its own rules. A port there that should not be public is a finding to report.

### 4.2 Read the rest of the tab

- **Where:** the same tab, its other panels.
- **Action:** read **Failed SSH sign-ins**, **DigitalOcean firewall** and **CRM administrator accounts**.
- **You should see:** a count for the last hour, the firewall's rules or a line saying none covers the droplet, and the CRM's administrator logins.
- **If not:** nothing to do.
- **What it does:** an administrator login nobody recognises is a finding to report at once.

**Checkpoint:** type the port numbers listed under Ports open to the internet.

## 5. The actions, and who may run them

### 5.1 Read the action menu

- **Where:** the private window, the server's page, the **Actions** tab, the button **Run an action ▾** on the right.
- **Action:** click **Actions**, then click **Run an action ▾** and read the list.
- **You should see:** *Take a snapshot*, *Restart one container*, *Clear cache and rebuild*, *Apply a CRM patch*, *Apply operating system updates*, *Reboot*, *Clean up disk space*, *Renew the certificate*, *Fix upload folder ownership*. An action ending *(off on this server)* is switched off on the server itself.
- **If not:** if the tab says *Not connected yet*, the server is not connected.
- **What it does:** every action is named; nobody types a command. For an administrator, each one opens a window that says what it does before anything runs.

### 5.2 Read the history

- **Where:** the same tab, the grid below the button (press Escape first if the list is still open).
- **Action:** find a row whose **Snapshot** column holds a name starting *sa-*, and click its **Result**.
- **You should see:** who asked, when, the snapshot taken first, and what the action printed.
- **If not:** *No action has been run on this server yet* — read the next step anyway.
- **What it does:** before any action that can change data, the agent writes a database copy and DigitalOcean takes a snapshot of the whole server; only if both succeed does the action run. The copy is the way back for the CRM's data, the snapshot for the whole server.

### 5.3 Try an action as someone who is not an administrator

- **Where:** the same tab, the button **Run an action ▾**, the item **Reboot**.
- **Action:** click **Run an action ▾**, then click **Reboot**.
- **You should see:** a red message at the top: *Only a CRM administrator can run an action on a server.* Nothing else happens.
- **If not:** if a window opens asking for the server's name, click **Cancel** and stop: the training login is an administrator, and the course must not continue with it. Tell the trainer.
- **What it does:** the System Management Team sees everything; only a CRM administrator changes anything, after typing the server's name to confirm.

**Checkpoint:** type the red message, word for word.

## When each action is the fix

- **A container is down or unhealthy:** Restart one container. *espocrm* takes the CRM down for about a minute.
- **The CRM's scheduled jobs stopped:** restart the container *espocrm-daemon*.
- **A disk is filling:** Clean up disk space.
- **The certificate is running out, or its renewal failed:** Renew the certificate.
- **Security updates are waiting:** Apply operating system updates, security only; then, at a quiet time, Reboot if its reasons ask for one.
- **Uploads fail after a restore:** Fix upload folder ownership.
- **Before anything risky done by hand:** Take a snapshot.
- **A newer patch or minor version of the CRM is out** (10.1.5 to 10.1.6, or 10.1 to 10.2): Apply a CRM patch. A new major version (10 to 11) is upgraded by hand, and the page refuses it.

Each action that can change data takes a snapshot first, and **each snapshot costs a little every month** until someone deletes it in DigitalOcean.

**Switching an action off on one server.** The file `/etc/cbm-agent/actions.conf` on the server lists the actions it allows. A `#` before a line switches that action off there, whatever the page asks. Only someone with root on the server can change it.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.6 | 12-10-26 03:55 | Claude (Claude Code) | The setup for the trainer and the administrator moved out of Before you start into a folded For the trainer section (UI-STANDARDS.md UI-27). No step changed. |
| 0.5 | 12-07-26 00:21 | Claude (Claude Code) | When each action is the fix: Apply a CRM patch takes a minor version too; only a major version is by hand (plan phase 8, SA15). |
| 0.4 | 12-05-26 01:07 | Claude (Claude Code) | Step 2.2 (Details): the CRM version and Newer release lines (plan phase 7). |
| 0.3 | 12-04-26 11:02 | Claude (Claude Code) | Step 2.1: the column Why this status, last on the right (was First reason). |
| 0.2 | 12-04-26 00:59 | Claude (Claude Code) | Rewritten for the new layout (plan phase 6): the list of servers, a server's own page and its four tabs, the Performance charts, Run an action ▾. Step numbers unchanged. Still a draft. |
| 0.1 | 12-02-26 18:50 | Claude (Claude Code) | Created (prds/server-admin-plan.md phase 5c): reading a card, its trends, DigitalOcean's part and the security tab, the action menu and its history, and an action refused for someone who is not an administrator. Draft. |
