# Server Administration — staff guide

Last Updated: 12-02-26 18:52 · Revision 1.1 — change log at the end.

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

**Adding a server** (CRM administrator):

1. On the page, type the server's name, such as *Cleveland production CRM*,
   and press **Add a server**.
2. Copy the one-line command the green box shows. It holds a one-time code
   that lasts **30 minutes**.
3. Run it as root on the server — over SSH, or in DigitalOcean's web console
   for the droplet. It installs the agent as the system service `cbm-agent`
   and prints *The agent is installed and running.*

The card turns from *Not connected* to its first reading within two minutes.
With the DigitalOcean token set, the server links itself to its droplet within
five minutes, by the public address the agent reports. If it cannot (two
droplets share an address, or the token is missing), an administrator links
it with **Link to a droplet** on its card.

If the 30 minutes pass first, press **Make a new code** on the card.

**Updating the agent.** When the card says *The agent is version … ; … is
available*, run the same command without a code, as root on the server:

```
curl -fsSL https://<this application's address>/servers/api/agent/install.sh | bash
```

The enrollment is kept. The install script refuses a program that does not
match its checksum.

**Removing a server.** Press **Remove this server** on its card, then press it
again to confirm. Its agent is refused from then on and stops itself. To take
the agent off the server too, as root:

```
systemctl disable --now cbm-agent
rm -rf /opt/cbm-agent /etc/cbm-agent /var/lib/cbm-agent /etc/systemd/system/cbm-agent.service
```

The database copies in `/var/backups/cbm-crm` are left for you to keep or
delete.

## 3. The Health tab

Above the tabs: this application's own deployment (its state and commit) and
the DigitalOcean account's spend this month.

Each server has a card marked **Normal**, **Needs attention** or **Problem**,
with every reason in words, worst first. Below the reasons: the server's
figures, trend lines (last 24 hours or 30 days: processor, memory, fullest
disk) and what DigitalOcean says about the droplet.

| Reason on the card | What it means | What to do |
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

## 4. The Logs and security tab

For each server: failed SSH sign-ins in the last hour, the ports open to the
internet, the DigitalOcean firewall's rules, the CRM's administrator accounts
and the newest error lines from the CRM, PHP and the web server.

**A port served by `docker-proxy` is reachable from the internet even if the
server's own firewall does not allow it**: Docker sets its own rules. A port
on that list that should not be public is a finding to escalate.

## 5. The Actions tab

Every action is named; none is a command anyone types. Only a CRM
administrator runs one, after typing the server's name to confirm. One action
runs at a time per server. Every action, its snapshot and its output are in
the history below the menu, and in the CRM's action log.

| Action | Snapshot first | What it does |
|---|---|---|
| **Take a snapshot** | — | A database copy, then a DigitalOcean snapshot of the running server. Nothing else. |
| **Restart one container** | no | Restarts the chosen CRM container. `espocrm` takes the CRM down for about a minute. |
| **Clear cache and rebuild** | yes | The CRM's clear-cache and rebuild. |
| **Apply a CRM patch** | yes | Moves the CRM to a **later patch of the same version** only (10.0.12 → 10.0.13), and recreates its three PHP containers. A new minor or major version is refused. |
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
per line. Put `#` before a line to switch that action off: its button then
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

- **The card stays *Not connected* after the install.** Run, as root on the
  server, `journalctl -u cbm-agent -n 30`: an expired code says so (make a
  new one); an address the server cannot reach shows as a connection error.
- **Nothing from DigitalOcean shows.** The read-only token is missing, expired
  or lacks a permission; the card names the refused part. DigitalOcean is read
  every 5 minutes.
- **An action is refused with *switched off on … itself*.** Its line in
  `actions.conf` starts with `#` (§5).
- **An action is refused with *too old to run actions*.** Update the agent (§2).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-02-26 18:52 | Claude (Claude Code) | § 1: the Set up panel, the DigitalOcean set-up wizard and the training course (plan phase 5). |
| 1.0 | 12-02-26 18:26 | Claude (Claude Code) | First version, after stops 1 to 3 on the Business Mentors Association's server. |
