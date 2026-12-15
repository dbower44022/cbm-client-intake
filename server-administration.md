# Server Administration — staff guide

Last Updated: 12-14-26 21:39 · Revision 2.4 — change log at the end.

**For:** the System Management Team, who watch the chapter's CRM server, and
the CRM administrators, who also look after it. Design record and rulings:
`prds/server-admin-plan.md`.

Server Administration is a page in the staff applications, at `/servers/`. It
shows the chapter's CRM server — the DigitalOcean droplet that runs EspoCRM —
and this application's own hosting, warns by email when something goes wrong,
and runs a fixed menu of maintenance actions. An agent installed on the server
reads it once a minute and sends what it reads to the application. Nobody
needs SSH or a terminal to look after the server day to day.

**Who sees what.** Every member of the System Management Team sees the whole
page. Only a CRM administrator can add or remove a server, link it to its
droplet, or run an action. The buttons are visible to everyone; pressed by
someone who is not an administrator, they answer *Only a CRM administrator
can …* in words.

---

## 1. Switching it on

**The quick way.** Open the page: while anything is missing, a **Set up**
panel at the top names each step, strikes through the ones done, and links
the next one — the DigitalOcean set-up, or the Add a server box. With the
Integrations tab on, the DigitalOcean sub-tab of System Settings has a
set-up wizard that asks for each token in turn and checks each permission
with DigitalOcean (its **Test Integration** names any permission missing,
and checks the snapshot token can take snapshots without making one). The
**Training** button on the page opens the course *Server Administration —
reading and looking after the CRM server*.

The settings themselves are in System Settings: the switch and the alerts
under Platform → **Server Administration**, the three tokens under
Connected services → **DigitalOcean** (or on the Integrations tab's
DigitalOcean sub-tab).

| Setting | What it does |
|---|---|
| **Server Administration** | The switch. Off, the page, the agent's reports and the worker's checks are all off. |
| **Silence alarm** | Minutes without a report before the alert says the server may be down. Default 5. |
| **DigitalOcean token** | A **read-only** token for the account holding the CRM server: `droplet:read`, `image:read`, `snapshot:read`, `firewall:read`, `app:read`, and `billing:read` where DigitalOcean offers it (only the spend needs it; it was not offered to the Association's team member). Without it, backups, snapshots, the firewall, spend and this application's hosting are not shown. |
| **Application's DigitalOcean token** | Only when this application is in a different DigitalOcean account from the CRM server: `app:read` there. Usually empty. |
| **DigitalOcean snapshot token** | A **second** token, `droplet:update` and `image:create`, used only to take the snapshot before an action. It can also power off, resize and rebuild the droplet, so it is kept apart. Without it, every action that needs a snapshot is refused. |
| **Disk, certificate, backup and updates alerts** | The thresholds for the alert emails (85 %, 14 days, 2 days, 7 days). |

A DigitalOcean custom token's permissions cannot be changed after it is made.
To change one, delete it in DigitalOcean and make a new one.

Alerts go to the same place as every other alert from this application:
**Alert recipients** in System Settings.

## 2. Adding, updating and removing a server

**The page in two parts.** The first screen lists every server in a grid: its status, the last report, the fullest disk, the certificate's days left, the newest database copy, the agent's version, its droplet and, last, **Why this status**: the most serious thing found on the server. Click a row to choose it; click a server's name, or double-click its row, to open the server's own page. The toolbar above the grid gives the number of servers, then the buttons: **Add Server**, **View Server** (opens the chosen row) and, at the right end, **Other Actions ▾** (Make a new code, Link to a droplet, Remove this server, for the chosen row, then, under a line, **Clear sort** and **Reset columns** for the grid). A server's own page has **Back to the list**, the same **Other Actions ▾**, and four tabs: Details, Performance, Actions, Logs and security. Every action opens a pop-up window; a refusal is shown in red in that window.

**Adding a server** (CRM administrator):

1. On the list, click **Add Server**, type the server's name, such as *Cleveland production CRM*, and click **Add this server**.
2. The same window shows a one-line command. Click **Copy the command**. It holds a one-time code that lasts **30 minutes**.
3. Run it as root on the server — over SSH, or in DigitalOcean's web console for the droplet. It installs the agent as the system service `cbm-agent` and prints *The agent is installed and running.*

The server's Status turns from *Not connected* to its first reading within two minutes. With the DigitalOcean token set, the server links itself to its droplet within five minutes, by the public address the agent reports. If it cannot (two droplets share an address, or the token is missing), an administrator links it with **Other Actions ▾ → Link to a droplet**.

If the 30 minutes pass first, choose **Other Actions ▾ → Make a new code**.

**Updating the agent.** When the server's reasons say *The agent is version … ; … is available* (its version is also amber in the grid), run the same command without a code, as root on the server. Agent 1.3.0 is the first to read network traffic; until a server runs it, its Network chart says so.

```
curl -fsSL https://<this application's address>/servers/api/agent/install.sh | bash
```

The enrollment is kept. The install script refuses a program that does not
match its checksum.

**Removing a server.** Choose **Other Actions ▾ → Remove this server**, then click **Remove** in the window. Its agent is refused from then on and stops itself. To take
the agent off the server too, as root:

```
systemctl disable --now cbm-agent
rm -rf /opt/cbm-agent /etc/cbm-agent /var/lib/cbm-agent /etc/systemd/system/cbm-agent.service
```

The database copies in `/var/backups/cbm-crm` are left for you to keep or
delete.

## 3. The list and the Details tab

Above the grid: this application's own deployment (its state and commit) and the DigitalOcean account's spend this month.

Each server is marked **Normal**, **Needs attention**, **Problem** or **Not connected**. The grid's last column, **Why this status**, shows the most serious reason; the server's **Details** tab shows every reason in words, worst first, then its panels: *The server* (name, system, processor, memory, each disk, network), *The CRM* (its version and any newer release, scheduled jobs, certificate, database copy, updates), *Containers* (each with its image and version), and *DigitalOcean* (the droplet, its backups and snapshots).

**The CRM's version and newer releases.** *CRM version* is the EspoCRM release the server runs, such as 10.0.12. *Newer release* compares it with the releases EspoCRM publishes, checked at most every six hours, and names each kind: a **patch** of the same version or a **new minor version** (10.0 to 10.1), which **Apply a CRM patch** installs; a **new major version** (9 to 10), which is an upgrade done by hand, never by the button. *Up to date* says when it was checked. *Could not check for newer releases* means the list could not be read; it is tried again after ten minutes. A newer release never changes the server's status and never sends an email: look here when you want to know.

| Reason | What it means | What to do |
|---|---|---|
| *Silent: no report since …* | The agent has not reported for the silence alarm's minutes. The server, its agent or its connection may be down. | Open the CRM. If the CRM is down too, the server is: see DigitalOcean's droplet page. If the CRM is up, the agent stopped: on the server, `systemctl restart cbm-agent`. |
| *Rebooting: reports are expected again by …* | A Reboot action is under way. The silence alarm waits 10 minutes. | Nothing. |
| *Container … is exited / unhealthy* | One of the CRM's containers is down. | Actions → **Restart one container**. If it falls over again, escalate. |
| *Disk … is N % full* | Past the disk alert. | Actions → **Clean up disk space**. If that frees little, escalate. |
| *The CRM's scheduled jobs last ran …* | EspoCRM's own job runner stopped: notifications and workflows stall. | Restart the container `espocrm-daemon`. |
| *N CRM jobs are overdue* | Jobs are queuing. Usually clears itself. | Watch it; escalate if it grows for an hour. |
| *The certificate expires in N days* | Automatic renewal is not working. | Actions → **Renew the certificate**. |
| *The certificate's last renewal run did not end with Done* | The nightly renewal reported trouble. | Actions → **Renew the certificate**, then read its result. |
| *No database copy … / The newest database copy is from …* / *The last database copy failed* | The agent's nightly copy (02:00 server time, newest seven kept in `/var/backups/cbm-crm`) did not happen. | Escalate: the server has no fresh copy. |
| *DigitalOcean's server backups are switched off* | DigitalOcean's own weekly backups are off for this droplet; the agent's copies, on the same disk, are the only backup. | A decision for the chapter: switching them on costs about 20 % of the droplet's price. |
| *The newest DigitalOcean backup is from …* | Backups are on but stale. | Escalate. |
| *N security updates are waiting* | Updates not yet installed. | Actions → **Apply operating system updates**, security only. |
| *The server needs a reboot to finish its updates* | Installed updates wait for a restart. | Actions → **Reboot**, at a quiet time. |
| *The CRM's upload folder belongs to user …* | Uploads will fail (this follows a restore). | Actions → **Fix upload folder ownership**. |
| *The agent is version …; … is available* | A newer agent exists. | Run the install command again without a code (§2). |

## 3a. The Performance tab

Four wide charts for the server open: **Processor % busy**, **Memory % used**, **Disk % full** (one line per disk) and **Network, megabits per second** (in and out). One choice above them, **Last 24 hours** or **Last 30 days**, sets every chart; the 24-hour charts show 15-minute averages, the 30-day ones 6-hour averages, in UTC. Hold the mouse over a point to read its value. A disk line climbing steadily is the warning to clean up before the alert fires. The network is read from the server's main network card only (Docker's internal traffic is not counted); an agent older than 1.3.0 does not read it, and the chart says so.

## 4. The Logs and security tab

For the server open: failed SSH sign-ins in the last hour, the ports open to the internet, the DigitalOcean firewall's rules, the CRM's administrator accounts and the newest error lines from the CRM, PHP and the web server.

**A port served by `docker-proxy` is reachable from the internet even if the
server's own firewall does not allow it**: Docker sets its own rules. A port
on that list that should not be public is a finding to escalate.

## 5. The Actions tab

Every action is named; none is a command anyone types. Choose one from **Run an action ▾** at the right end of the toolbar above the history, which also counts the actions and has a search box: a window opens with what the action does, anything it needs (a container, a release, which updates), and a box for the server's name. Only a CRM administrator runs one, after typing the server's name to confirm; anyone else is told so when they choose it. One action runs at a time per server. Every action, its snapshot and its output are in the history below, in the shared grid, and in the CRM's action log.

| Action | Snapshot first | What it does |
|---|---|---|
| **Take a snapshot** | — | A database copy, then a DigitalOcean snapshot of the running server. Nothing else. |
| **Restart one container** | no | Restarts the chosen CRM container. `espocrm` takes the CRM down for about a minute. |
| **Clear cache and rebuild** | yes | The CRM's clear-cache and rebuild. |
| **Apply a CRM patch** | yes | Moves the CRM to a **later patch** (10.1.5 → 10.1.6) or a **later minor version** (10.1 → 10.2); a new major version is refused. It stops the CRM, empties its cache, checks that EspoCRM still knows the CRM is installed, starts the new release, reads EspoCRM's own start-up and its check (*app-check*: every line must pass except *Cron is enabled*, which is shown only), restarts the web server, and reads the version back; the CRM is down a minute or two. A failed database move or a failed check ends *Failed* in words, and the way back is the snapshot taken first. When the Details tab lists a newer patch, or else a newer minor version, the window opens with it filled in. **Needs agent 1.4.0 or later on the server** (the Details tab shows the agent's version): with an older agent, do not use it; update the agent (§2), or ask an engineer to patch with `scripts/upgrade_espocrm10.sh`. |
| **Apply operating system updates** | yes | Security updates only, or all. Containers may restart if Docker is updated. |
| **Reboot** | yes | Restarts the server: the CRM is down for a few minutes. |
| **Clean up disk space** | yes | Container images unused for 7 days, system logs older than 14 days, the package cache. Never the database copies. |
| **Renew the certificate** | no | The server's own renewal, then a web server reload. |
| **Fix upload folder ownership** | no | Gives the upload folder back to the web user. |

**The safety copy (ruling SA10).** Before an action that can change data,
the agent writes a database copy on the server, then the application asks
DigitalOcean for a snapshot of the running server. Only when both have
succeeded is the action run. If either fails, nothing is run and an alert
says so. The State column shows each step: *Writing the database copy*,
*Taking the snapshot*, *About to run*, *Running*, then *Done*, *Failed* or
*Refused by the server*. A snapshot takes several minutes.

**Restoring.** The database copy is the way back for the CRM's data; the
snapshot is the way back for the whole server (DigitalOcean → the droplet →
Backups & Snapshots → Restore). Restoring is an engineer's job.

**Snapshots cost money** — DigitalOcean charges for each by its size, every
month, until it is deleted. Delete old ones in DigitalOcean → Backups &
Snapshots → Snapshots. Their names start `sa-` and name the server, the time
and the action.

**Switching an action off on the server itself (ruling SA8).** The file
`/etc/cbm-agent/actions.conf` on the server lists the actions it allows, one
per line. Put `#` before a line to switch that action off: its line in the menu then
reads *(off on this server)*, and the application cannot override it. Take
the `#` off to switch it back on. Take a snapshot cannot be switched off
here: it changes nothing on the server.

## 6. The alert emails

All alerts go to **Alert recipients** (System Settings). Each problem sends
one email when it starts and one when it is resolved — never one a minute.

| Alert says | What to do |
|---|---|
| *… has sent no report since …* | As *Silent* in §3. |
| *… is reporting again* | Nothing. |
| *…: Disk / Container / Certificate / scheduled jobs / database copy / security updates / upload folder …* | As the same reason in §3. |
| *…: resolved. It was: …* | Nothing. |
| *…: The database copy failed, so nothing was changed* | Read the action's Result on the Actions tab; escalate. |
| *…: … — DigitalOcean refused the snapshot …* | The snapshot token is missing a permission or has expired (§1). |
| *…: … — No progress for N minutes at step …* | The action stalled and was given up. Read its Result; escalate before running it again. |

## 7. When something goes wrong

- **The server stays *Not connected* after the install.** Run, as root on the
  server, `journalctl -u cbm-agent -n 30`: an expired code says so (make a
  new one); an address the server cannot reach shows as a connection error.
- **Nothing from DigitalOcean shows.** The read-only token is missing, expired
  or lacks a permission; the Details tab names the refused part. DigitalOcean is read
  every 5 minutes.
- **An action is refused with *switched off on … itself*.** Its line in
  `actions.conf` starts with `#` (§5).
- **An action is refused with *too old to run actions*.** Update the agent (§2).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 2.4 | 12-14-26 21:39 | Claude (Claude Code) | §2 and §5: the list of servers and a server's actions on the grid standard (v0.474.0): the toolbar's count, its one drop-down at the right end, and Clear sort and Reset columns under its line. |
| 2.3 | 12-06-26 21:47 | Claude (Claude Code) | *Apply a CRM patch* rewritten for agent 1.4.0 (plan phase 8, SA15 to SA17): minor versions too, the cache guard, EspoCRM's start-up and app-check read, the web server restarted. |
| 2.2 | 12-05-26 01:07 | Claude (Claude Code) | The CRM's version and newer releases on the Details tab, the Image column, the patch filled in (plan phase 7). |
| 2.1 | 12-04-26 11:02 | Claude (Claude Code) | The grid's reason column: last, and named Why this status (Doug). |
| 2.0 | 12-04-26 00:58 | Claude (Claude Code) | The new layout (plan phase 6, Doug 12-03-26): the list of servers in the shared grid and a page per server with Details, Performance, Actions and Logs and security; every action in a pop-up window; the Performance tab and agent 1.3.0's network chart. |
| 1.1 | 12-02-26 18:52 | Claude (Claude Code) | § 1: the Set up panel, the DigitalOcean set-up wizard and the training course (plan phase 5). |
| 1.0 | 12-02-26 18:26 | Claude (Claude Code) | First version, after stops 1 to 3 on the Business Mentors Association's server. |
