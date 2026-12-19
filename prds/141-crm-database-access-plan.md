# Read-only access to a chapter CRM's database — the live changes (#141, task 1)

Last Updated: 12-19-26 11:21 · Revision 0.6 — change log at the end.

This file is the record of every change made to a chapter's systems so that the application can read the chapter CRM's own database. It belongs to task 1, `connection`, of `prds/141-list-contact-fields-plan.md` (rulings LF4, LF5 and LF6). The Association is first. Cleveland's production and Boston follow in task 6, by this same file.

**Change (b) is applied on the Association (12-16-26 23:58 to 12-17-26 00:33, Doug's go "go" of 12-16-26 23:57 for the steps as rewritten in revision 0.4).**

- **b1, 12-16-26 23:58:** exactly two rules in `DOCKER-USER`: admit `10.116.0.0/20` to `10.108.0.2:3306`, drop everyone else for that address and port. The service `cbm-crm-db-firewall.service` keeps them.
- **b2, 12-17-26 00:33:** the CRM's file was saved as `/var/www/espocrm/docker-compose.yml.pre-cbm-db-port-20261217-053315`, the four marked lines were added, and the database container was made again. The script printed "Published now: 10.108.0.2:3306." and "Done. The database answers, and its port is on the private address only, from the CRM's own file, so every start of the CRM keeps it." Read straight after: the container up with `10.108.0.2:3306->3306/tcp`; the server listening on `10.108.0.2:3306` only.
- **b3, 12-17-26 00:33:** the cloud firewall `crm-crm.businessmentorsassociation.org` gained `protocol:tcp,ports:3306,address:10.116.0.0/20`.
- **Checked from Doug's desktop computer:** port 3306 does not answer on the public address `104.131.180.52`, before and after b3. The CRM's sign-in page answers 200. The application's worker made 447 CRM calls answered 200 and 21 answered 404 across the change, none 5xx.
- **Not checked:** that a connection from `10.116.0.0/20` is admitted; nothing is in that private network until change (d).

**How b2 was run, and a caution for every later run.** Twice on 12-16-26 and 12-17-26, after several ssh connections from Doug's desktop computer to this server inside about a minute, port 22 stopped answering that computer for roughly ten minutes, while ports 80 and 443 answered. The server's fail2ban log holds no ban of that address and ufw allows 22 plainly; the cause is not known. Connect at most once every few minutes, do everything in one connection, and use `-o IdentitiesOnly=yes`. So that a dropped connection could not leave b2 half done, the script was copied to a temporary file on the server and run there under `nohup` with its output in `/root/cbm-port-apply.log`; the temporary file was removed. A first attempt at 00:14 ran an empty file and did nothing (a backgrounded shell list reads no standard input).

**Revision 0.4 changes how step b2 publishes the port.** An override file would have been lost at the CRM's next start through its own command script. The port now goes in the CRM's own `docker-compose.yml`, between the script's marker lines. The finding, the options and the reason are in "The port: the finding" and "The port: the options" below. Step b2 is rewritten to match. Changes (a) to (d) are otherwise unchanged.

**Change (a) is applied on the Association (12-16-26 23:34, Doug's go "go" of 23:33):** the dry run showed 198 tables described, 169 read whole, 6 read with secret columns left out, 21 never read; the apply ran 175 statements and read back "kinds of privilege held: SELECT, USAGE"; `status` afterwards shows the user, "must connect encrypted: yes", the password file present, no override file and no firewall rule; the CRM answered straight after. Changes (b), (c) and (d) are not applied. The sentence that follows was true until then.

**Nothing in this file has been applied.** Facts 1 to 6 were read on the Association's CRM server on 12-16-26 at 23:31 by the script's `status` part, with Doug's go ("yes", 23:30); it reported the user `cbm_reader`, its password file, the override file and any firewall rule as absent, and "Nothing was changed." Task 1's helper wrote the code and this plan and read no live system. Every "to be read" below is a fact nobody has read yet.

## The terms used here

- **The CRM server**: the DigitalOcean server on which a chapter's CRM runs. The CRM (the container `espocrm`) and its MariaDB database (the container `espocrm-db`) run on it under Docker.
- **The database user**: the account `cbm_reader`, made in the CRM's database for the application. It can read, table by table, and nothing else.
- **The private network**: DigitalOcean's network that joins the servers of one account in one datacenter without crossing the public internet (DigitalOcean's name: VPC). **A link between two private networks** is DigitalOcean's VPC peering.
- **The cloud firewall**: DigitalOcean's firewall that sits outside a server. **The server's own rule** is a rule held on the server itself.
- **Encrypted connection**: a connection protected by Transport Layer Security (TLS).
- **The script**: `scripts/crm_db_reader.py`. It runs on the CRM server as root. Each part is a dry run until `--apply` is given, and each can be run again safely.
- **The probe**: the check System Settings runs when a CRM database setting is saved (`setup/verify.py`, `core/crm_db.probe`).

## What exists after task 1's code is released

- `core/crm_db.py`: one read-only connection pool per process. Nothing connects while a connection setting is empty. Nothing calls it yet except the probe.
- Seven settings at System Settings. Under Platform, heading "CRM database" (and on the EspoCRM sub-tab where the Integrations tab is on): CRM database address (`CRM_DB_HOST`), CRM database port (`CRM_DB_PORT`, 3306), CRM database name (`CRM_DB_NAME`), CRM database user (`CRM_DB_USER`), CRM database password (`CRM_DB_PASSWORD`, a secret), CRM database query time limit (`CRM_DB_QUERY_SECONDS`, 10). Under Marketing Management, heading "Campaign lists": Campaign list query (`CAMPAIGN_LIST_QUERY`, off, used by nothing yet).
- The script, and its tests.

## Facts to be read before change (a)

Each is read by the script's `status` part, which changes nothing. It is still a read of a live server, so it waits for the coordinator. The line, run from Doug's desktop computer (host name `doug-System-Product-Name`) in the folder `~/Dropbox/Projects/cbm-client-intake`:

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - status < scripts/crm_db_reader.py
```

| # | Fact | The Association | Cleveland's production | Boston |
|---|---|---|---|---|
| 1 | Is the database's port published anywhere today? (`status`, "Fact 1") | Nowhere: Docker publishes it nowhere and the server listens for it nowhere (read 12-16-26 23:31) | to be read | to be read |
| 2 | Does the database already accept encrypted connections? (`status`, "Fact 2": `have_ssl` reads YES) | Yes: `have_ssl` YES, TLS 1.2 and 1.3, `require_secure_transport` OFF (read 12-16-26 23:31) | to be read | to be read |
| 3 | The database's version. MariaDB makes its own certificate from version 11.4; an older one needs a certificate made first, which this plan does not cover. | MariaDB 13.0.2, so it makes its own certificate and has `JSON_TABLE` (read 12-16-26 23:31) | 12.3.2 on 12-06-26 (`prds/espocrm-10-upgrade-plan.md`), to be read again | to be read |
| 4 | The CRM server's private address (`status`, the addresses list) | `10.108.0.2` on `eth1`; `eth0` also carries `10.17.0.5`, which is DigitalOcean's own anchor address and not the private network (inferred from its being on the public interface) (read 12-16-26 23:31) | to be read | to be read |
| 5 | Does anything on the server start the CRM while naming `docker-compose.yml` alone? (`status`, last section; such a command ignores an override file) | One file names it: `/root/install.sh`. Inferred from its name, not read: the one-time installer, which nothing runs again (read 12-16-26 23:31). **Missed by that search:** `/var/www/espocrm/command.sh`, the CRM's own command script, names it alone in every start (read 12-16-26 from a copy). The search now looks in the CRM's folder too. Since revision 0.4 the port is in `docker-compose.yml` itself, so such a command keeps it. | to be read | to be read |
| 6 | Does a `docker-compose.override.yml` already exist beside the CRM's `docker-compose.yml`? (`status`) | Absent (read 12-16-26 23:31) | to be read | to be read |
| 7 | The address range of the private network the application will join (`doctl vpcs list`, in the account's doctl context) | The account has two private networks: `default-nyc1`, `10.116.0.0/20`, and `default-nyc3`, `10.108.0.0/20`. The CRM server is in the `nyc3` one at `10.108.0.2`. The application is in neither yet. The range to admit is `10.116.0.0/20` (read 12-16-26 23:35) | to be read | to be read |
| 8 | Does the cloud firewall filter traffic that arrives over the private network? Inferred from DigitalOcean's documentation, not checked: yes. If yes, change (b) needs step b3. | Still inferred, not checked. The cloud firewall `crm-crm.businessmentorsassociation.org` admits only ports 22, 80 and 443 and ICMP today (read 12-16-26 23:35), so step b3 is planned | to be read | to be read |

Facts 1 and 2 are the two the design plan names. Facts 3 to 8 were found necessary while the script was written.

## The tables the database user may read

Worked out by the script on each run, never kept as a list. The script asks the CRM's own code for every record type and every joining table, and the CRM's own code turns each name into its table name. A table the CRM does not describe is not granted. Never granted, whatever the CRM describes:

- the tables named in the script's `NEVER_TABLES`: `auth_token`, `auth_log_record`, `password_change_request`, `two_factor_code`, `user_data`, `email_account`, `inbound_email`, `integration`, `external_account`, `o_auth_account`, `o_auth_provider`, `authentication_provider`, `app_secret`, `webhook`, `unique_id`, `portal_user`;
- any table whose name starts with `o_auth_` or holds the word secret, token or password;
- in every other table, any column whose name holds password, secret, token, `api_key`, `private_key`, salt or hash. On the user table that leaves out `password`, `password_version` and `api_key`.

**Verified on a throwaway local copy (EspoCRM 10.1.5 and MariaDB 11.4, freshly installed, no chapter data), 12-16-26:** the CRM described 150 tables; 122 were granted whole, 5 with columns left out (`action_history_record`, `lead_capture`, `portal`, `system_data`, `user`), 21 never, 2 had no table; no table in the database was left undescribed. **To be read on each chapter:** the same counts and the list, from the dry run of change (a) with `--list`. A chapter's own record types (those whose names start with `C`) add to the count.

Stricter than the design plan in two ways, for the coordinator to confirm: the user table's `api_key` and `password_version` are left out as well as `password`; and the sign-in trace (`auth_log_record`) and the tables behind signing in through an outside service are never read.

## How "read-only" is proven, and the limits of the proof

The probe never writes to the database it is judging. It connects, checks that the connection is encrypted, then reads the user's own privileges (`SHOW GRANTS`) and the privileges granted to every user (`SHOW GRANTS FOR PUBLIC`). The user is read-only when every privilege is `USAGE` or `SELECT`. Anything else is "can write" and the setting is refused: another privilege, a role, permission to grant, or a line the probe cannot read.

Its limits:

1. It trusts the database's own account of the privileges. It does not attempt a write. The attempt is made once, by hand, in the live check after change (a).
2. Where the database does not answer `SHOW GRANTS FOR PUBLIC`, the probe says so in its answer and cannot see a privilege granted to every user.
3. It runs when a setting is saved, not on every query. A privilege added to the user later is not noticed until a setting is saved again. Two further guards hold at every query: each connection opens read-only (`SET SESSION TRANSACTION READ ONLY`), and `core.crm_db.query` refuses a statement that does not start with SELECT or WITH.
4. The connection is encrypted, and the database's certificate is not checked against an authority, because MariaDB makes its own. The path is the private network, and the database user is made with REQUIRE SSL, so the database refuses an unencrypted sign-in.

**What Save answers.** Connected, encrypted and read-only: saved, with the count of tables. The user can do more than read, or the connection is not encrypted: refused, not saved. Cannot connect, or the database refused the sign-in: saved, with the reason in plain words. That last case does not block because the five settings are saved one at a time, and refusing each while another is wrong would leave no order in which two wrong values could be corrected. A setting still empty: saved, with the names of those still empty.

## The port: the finding (revision 0.4)

**The fault.** Revision 0.3's step b2 published the port through a file `docker-compose.override.yml` beside the CRM's `docker-compose.yml`. Docker Compose reads an override file only when it is given no file name. The CRM's own command script, `/var/www/espocrm/command.sh`, gives one in every command: `docker compose -f "$homeDirectory/docker-compose.yml" …`. Its next start would have made the database container again from `docker-compose.yml` alone, without the port. The application's connection would have stopped with no warning. **Proven 12-16-26 on throwaway containers on Doug's desktop computer:** with the override file in force, the CRM's own command script's `start` took the port away.

**The terms in this section.**

- **Made again** (Docker's word: re-created): the container is removed and a new one is made from the compose file. Only then does a change to a published port take effect, or get lost.
- **Restarted**: the same container is stopped and started. It keeps the port it was made with.
- **Honours an override file**: the command reads `docker-compose.override.yml` as well as `docker-compose.yml`. A command honours it only when it names no compose file.

**Where each answer comes from.** "Read" means read from the copy of the server's file made 12-16-26 (`command.sh`, `docker-compose.yml`). "Repository" means read from this repository's code. "Inferred" means not read and not proven. "Proven" means run on the throwaway containers (MariaDB 11.4, EspoCRM 10.1.5, a copy of the CRM's command script with only its root check removed).

**The CRM's command script, `/var/www/espocrm/command.sh`, command by command.** Every command that runs `docker compose` names `docker-compose.yml` alone, so none honours an override file (read).

- `start` and `start <service>`: `up -d`. Makes the database container again whenever the container differs from the file, and makes it when it is missing. Does not honour an override file. Read; proven.
- `build`: `up -d --build`. The same as `start`. Read; proven.
- `stop`: `down`. Removes every container; the next `start` makes them from the file. Read; proven.
- `restart` and `restart <service>`: `restart`. Restarts; never makes the database again. Read; proven.
- `upgrade`: a backup, then `pull`, then `up -d`. Makes the database container again when its image or its settings changed. Does not honour an override file. Read; the `pull` was not run, so the database image did not change in the proof.
- `apply-domain`: `stop`, then `build`. Makes every container again. Read.
- `restore <backup>`: `stop`, replaces the whole CRM folder with the backup's, then `start`. Makes every container again from the **restored** `docker-compose.yml`. Read. A backup made before step b2 gives back a file without the port.
- `import-sql`: restarts the database. Read.
- `cert-renew` (the server's nightly job) and `cert-generate`: run the certificate container and reload the web server. The certificate container depends on nothing, so the database is not touched. Read; that `run` leaves the database alone is inferred.
- `rebuild`, `clean`, `logs`, `backup`, `export-sql`, `export-table-sql`, `status`, the cron commands: `docker exec`, `docker ps` or files only. Read.

**Server Administration's agent** (`server_agent/cbm_server_agent.py`). It runs its `docker compose` commands in the CRM's folder without naming a file, so it would honour an override file (repository).

- *Restart one container*: `docker restart`. Restarts; keeps the port. Repository.
- *Apply a CRM patch*: saves `docker-compose.yml`, changes its EspoCRM image lines only, and starts the PHP containers with `--no-deps`. Never makes the database again; the marked lines are not touched. Repository; the image-line change is in the tests.
- *Restart the server*: the containers come back by their `restart: always` setting as the same containers, with their ports. Inferred from Docker's documented behaviour; `docker restart` was proven.
- *Operating system updates*: may restart Docker itself; the same as a restart of the server. Inferred.
- *Renew the certificate*: runs `command.sh cert-renew`. As above.
- *Clear cache and rebuild*, *Clean the disk*, *Fix the upload folder's owner*: no container is made again. Repository.

**This repository's scripts run by hand on a CRM server** (`scripts/harden_crm_server.sh`, `upgrade_espocrm10.sh`, `migrate_espocrm10_layout.sh`, `patch_nginx2root.sh`, `patch_php2shell.sh`, `rehearsal/isolate_copy.sh`). Each names no compose file, so each would honour an override file. Each edits only image, mount, address or port 8080 lines, and none matches the marked lines. Each undo puts back a copy of `docker-compose.yml` saved before it ran (`docker-compose.yml.pre-…`). A copy saved before step b2 has no port. Repository.

**The sandbox reset script** (`scripts/sandbox/reset_crm_sandbox.py`). It runs `docker exec` and stops and starts the daemon container only. It never makes the database again. It reads `docker-compose.yml` for `KEY: value` lines and `- ./` mounts; the marked lines are neither. Repository; a test holds the second point. **Not read:** the Association's on-demand restore, `~/.config/cbm-bma/sandbox.sh restore`, which is in a folder of credentials this helper may not open.

**EspoCRM's own upgrade.** On these servers EspoCRM is upgraded by a new image: the command script's `upgrade`, or the agent's *Apply a CRM patch*. Neither rewrites `docker-compose.yml` beyond the image lines. EspoCRM's installer (`/root/install.sh` on the Association, not read) writes a new `docker-compose.yml`; running it again would drop the port. Inferred.

**What follows.** Six paths make the database container again while ignoring an override file: the command script's `start`, `build`, `stop` then `start`, `upgrade`, `apply-domain` and `restore`. Every one of them reads `docker-compose.yml`. So the port must be in `docker-compose.yml`. Three paths could then still lose it: a `restore` of a backup older than step b2, the undo of an earlier script that copies back an older `docker-compose.yml`, and a new run of the installer. Each loses the port; none publishes it anywhere wider. `status` says when that has happened.

## The port: the options (revision 0.4)

**A. The port in the CRM's own `docker-compose.yml`, between marked lines. Recommended, and built.**

- **What it is:** four lines under the database's service: a begin marker, `ports:`, `- "<private address>:3306:3306"`, an end marker. The file is saved first as `docker-compose.yml.pre-cbm-db-port-<date and time>`. Docker Compose must read the changed file exactly as the old one, except the database's port, before the file is replaced.
- **Benefit:** every path above reads that file, so every start, restart, rebuild and upgrade keeps the port. Proven for `start`, `restart`, `build`, `stop` then `start`, a forced remake naming the file, the agent's way of starting the CRM, and `docker restart`. The database container was not even made again by `start`, `build` or `restart` once the port was in the file. `status` compares the file with what Docker publishes and says plainly whether they agree.
- **Weakness:** it edits the CRM's own file. An older copy of the file put back (a `restore`, another script's undo) or a new run of the installer drops the port. That fails closed: the port is unpublished, never wider, and the application's lists stop until `port --apply` is run again. EspoCRM's upgrade does not rewrite the file (read for the command script, repository for the agent). A file not as expected is refused: no single `services:` line, the database's service missing or twice, a `ports:` or `network_mode:` the script did not write, half a block.
- **Undo:** `undo-port --apply`. It saves the file, takes the four lines out and makes the database container again (the same few seconds). Proven to give back the file byte for byte. By hand: copy the saved file back and run `/var/www/espocrm/command.sh start`.

**B. Keep the override file, and make the server keep it in force.**

- **What it is:** either a guard (a timer that finds the port unpublished and makes the database again with the override), or a change to the command script so that it also names the override file.
- **Benefit:** the CRM's `docker-compose.yml` is never edited.
- **Weakness:** a guard leaves a gap after every start through the command script, and itself makes the database container again, a second outage after each one, on a timer nobody watches. The command script is EspoCRM's installer's file (its header says "EspoCRM installer v2.8.1"); a new installer version or a reinstall replaces it, and the edit is lost silently. Both add a moving part on every server.
- **Undo:** remove the guard's timer, or put back the command script; then the override file's own undo.

**C. A separate forwarder, outside the CRM's compose project.**

- **What it is:** a small program on the private address that passes each connection to the database. Either a small container joined to the CRM's network (`docker run --restart always --network <project>_espocrm-network -p <private address>:3306:3306 <a forwarder image> …`), or a service on the server itself (systemd's `systemd-socket-proxyd`, or `socat`).
- **Benefit:** no compose command of the CRM's ever touches it. The database is not made again, so publishing needs **no outage at all**. This is true for the container form and for the server-service form alike.
- **Weakness:** the container form needs a forwarder image on every CRM server, pulled and kept patched; none of the images on these servers holds one (inferred: MariaDB's and EspoCRM's images were not searched for `socat`). It holds the CRM's network open, so the command script's `stop` (`down`) can no longer remove that network (inferred, not tried). The server-service form must follow the database container's address on the CRM's network, which changes each time the container is made again, and it listens through the server's own firewall (ufw), not Docker's chain, so step b1's rule would not cover it and would have to be redone. Neither form was proven here: both need root or a new image.
- **Undo:** remove the container, or stop and remove the service.

**D. Considered and set aside.**

- Setting `COMPOSE_FILE` for the server: ignored when a command names its file, as the command script's does.
- A fixed address for the database on the CRM's network, with a forwarder on the server: needs both A's edit and C's moving part.

**Why A.** Weighed by the brief's tests. **No exposure on a public address:** A, B and C are equal; the script refuses a public, unspecified or link-local address, and docker compose must read the address back as given. **Survival:** A survives every path that reads the file, which is every path found; C survives them too; B has gaps. **EspoCRM's upgrade:** neither A nor C is reverted by it; B's command-script edit is. **How plainly `status` shows the truth:** A best: one file, compared with what Docker publishes. **Undo:** A and C are each one command. A's cost against C: some seconds without the database, once at apply and once at undo, and the edit of the CRM's own file. C's cost against A: a new image or a new firewall design on every server, and nothing provable here.

## The four changes, the Association first

Each is made alone, each with Doug's go for that change. The dry run is read before the go is asked for. Lines beginning `ssh` are run from Doug's desktop computer (host name `doug-System-Product-Name`) in the folder `~/Dropbox/Projects/cbm-client-intake`; lines beginning `doctl` are run there in the doctl context `bma`. `<private address>` is fact 4 and `<range>` is fact 7.

### (a) The database user and its grants

- **What changes:** on the Association's CRM server, the database gains the user `cbm_reader`, which must connect encrypted and may read the tables listed by the dry run. A file `/root/.cbm-crm-db-reader`, readable by root only, holds its password. No CRM record, field or setting changes. The CRM keeps running.
- **Dry run:**

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - user --list < scripts/crm_db_reader.py
```

- **Doug's go covers:** creating that user with the grants the dry run printed, on the Association's CRM server.
- **Apply:**

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - user --apply < scripts/crm_db_reader.py
```

- **Expected:** "Read back: … kinds of privilege held: SELECT, USAGE." and "The user can read and nothing else." The password is never printed.
- **Undo:** the same line with `undo-user --apply` in place of `user --apply`. It drops the user and deletes the password file. Nothing else was changed.
- **A later run** adds grants for records the CRM has gained and takes away any no longer wanted. It needs no new go when its dry run shows only added record types.

### (b) The port on the private address, and the firewall

Three steps, in this order, so that the port is never open to more than the application.

**b1. The server's own rule.**

- **What changes:** Docker's rule chain on the server (`DOCKER-USER`) gains two rules: connections first addressed to `<private address>` port 3306 are admitted from `<range>` and dropped from everywhere else. A small service (`cbm-crm-db-firewall.service`, running `/usr/local/sbin/cbm-crm-db-firewall`) puts them back after a restart. The rules match nothing else: the CRM's own connection to its database is addressed inside Docker and is not touched.
- **Dry run:**

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - firewall --private-address <private address> --admit <range> < scripts/crm_db_reader.py
```

- **Apply:** the same line with `--apply` added before the `<`.
- **Expected:** "Rules in force now:" with exactly two rules, then "Done."
- **Undo:** `undo-firewall --apply`.

**b2. The port** (rewritten in revision 0.4).

- **What changes:** the CRM's own file `/var/www/espocrm/docker-compose.yml` gains four lines under the service `espocrm-db`, between the script's marker lines `# >>> cbm-crm-db-port` and `# <<< cbm-crm-db-port`, publishing the database's port on `<private address>` only. Nothing else in the file changes. The file is saved first as `/var/www/espocrm/docker-compose.yml.pre-cbm-db-port-<date and time>`. No override file is written. The database container is made again once, naming `docker-compose.yml` alone, the way the CRM's command script starts it. **The CRM is without its database for some seconds**: about five on the throwaway copy, for the whole apply; inferred longer on a chapter's database, by the time MariaDB takes to start. A member mid-save may see an error. The CRM container itself is not restarted. The script refuses a public, unspecified or link-local address, refuses to run before b1, refuses a file not as expected, and refuses when an override file it did not write is there.
- **Dry run** (prints the four lines it would add, then "DRY RUN: nothing was changed."):

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - port --private-address <private address> < scripts/crm_db_reader.py
```

- **Doug's go covers:** those four lines in the Association's `docker-compose.yml`, the saved copy beside it, and making the database container again once.
- **Apply:**

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - port --private-address <private address> --apply < scripts/crm_db_reader.py
```

- **Expected:** "docker compose reads the changed file exactly as the CRM's own, except the database's port.", "Saved the CRM's file as …", "Published now: `<private address>`:3306." and "Done. The database answers, and its port is on the private address only, from the CRM's own file, so every start of the CRM keeps it."
- **Check after:** `status` reads, under "The port", "The port is published from the CRM's own file. Every start, restart, rebuild and upgrade through command.sh keeps it."

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - status < scripts/crm_db_reader.py
```

- **Undo:** takes the four lines out and makes the database container again (the same few seconds). Its dry run is the same line without `--apply`.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - undo-port --apply < scripts/crm_db_reader.py
```

- **Undo by hand, if the script cannot run:** copy the saved file back over `/var/www/espocrm/docker-compose.yml`, then run `/var/www/espocrm/command.sh start`.
- **Afterwards, on any server with the port:** restoring an older backup with the command script's `restore`, or another script's undo that copies back a `docker-compose.yml.pre-…` saved before b2, takes the port away (never wider). Run b2's apply line again after either.

**b3. The cloud firewall** (only if fact 8 reads yes).

- **What changes:** the Association's cloud firewall gains one inbound rule: port 3306 from `<range>`.
- **Dry run (reads only):** `doctl compute firewall list --format ID,Name,InboundRules`
- **Apply:** `doctl compute firewall add-rules <firewall id> --inbound-rules "protocol:tcp,ports:3306,address:<range>"`
- **Undo:** `doctl compute firewall remove-rules <firewall id> --inbound-rules "protocol:tcp,ports:3306,address:<range>"`

- **Doug's go for (b) covers:** the two rules and their service (b1), the four marked lines in the CRM's `docker-compose.yml` with its saved copy and the remaking of the database container once (b2), and the one cloud firewall rule (b3), on the Association's CRM server and account.
- **Check after (b):** from Doug's desktop computer, the port does not answer on the server's public address: `nc -vz -w 5 104.131.180.52 3306` must fail.

**For the coordinator to decide before (b):** `<range>` admits the whole private network the application joins, not the application alone. Inferred, not checked: the application's own private address is not fixed. If it proves fixed after (d), b1 and b3 are run again with that one address.

### (c) The two private networks linked

Needed at the Association and Boston, whose CRM servers are in the datacenter `nyc3` while an application joins a private network in `nyc1` only. Not needed at Cleveland's production.

- **What changes:** the account's private network in `nyc1` and its private network in `nyc3` are linked. No server restarts. Traffic between the two costs $0.01 a gibibyte (design plan, fact 15).
- **Dry run (reads only):** `doctl vpcs list` and `doctl vpcs peerings list`. To be read: whether the account has a private network in `nyc1` yet; if not, creating one is part of this change.
- **Doug's go covers:** linking those two named private networks.
- **Apply:** `doctl vpcs peerings create bma-nyc1-nyc3 --vpc-ids <nyc1 network id>,<nyc3 network id> --wait`
- **Undo:** `doctl vpcs peerings delete <peering id>`

### (d) The application joined to the private network

- **What changes:** the Association's application (`bma-intake`) is joined to the private network in `nyc1`. **This redeploys the application.** A private network and a fixed outbound address cannot both be on for one application; the Association has no fixed outbound address today (design plan, fact 15).
- **How:** the application's specification gains its private network. The specification is built from the live one, never from a local overlay. The exact key is to be confirmed on DigitalOcean's page "How to Enable App Platform VPC" before the go. `doctl apps spec get` and `doctl apps update` are run only with Doug's go for this exact change.
- **Dry run:** `doctl apps spec validate <the new specification file>`
- **Doug's go covers:** that one change to the specification and the redeploy it causes.
- **Undo:** the specification without the private network, applied the same way (a second redeploy).

### Then: the settings and the live check

1. Doug reads the password on the CRM server (`/root/.cbm-crm-db-reader`) and enters the five connection settings at the Association's System Settings. The password is typed by Doug alone. A runbook page for this is owed by the coordinator.
2. **Checks (design plan, task 1):** the probe reads "Connected, encrypted and read-only"; a write attempted as the database user is refused by the database; the port does not answer on the server's public address.
3. `CAMPAIGN_LIST_QUERY` stays off. Nothing uses it until tasks 2 to 5.

## What was verified, and what was not

**Verified 12-16-26 on a throwaway local MariaDB 11.4 and EspoCRM 10.1.5 (no chapter system):** the script's `status`, `user` (dry run, apply, second apply with nothing to do) and `undo-user`; the database refused the user's unencrypted sign-in; through `core/crm_db.py` the user read a granted table, was refused the user table's password column, `auth_token` and `email_account`, and was refused UPDATE, DELETE, INSERT and CREATE TABLE; a long query was stopped by the database at its one-second limit; the probe answered read-only for the user, "can write" for the database's root, sign-in refused for a wrong password and cannot connect for a closed port; no message held a password. The override file was accepted by `docker compose config`.

**Verified 12-16-26 23:44 to 23:50 on throwaway containers on Doug's desktop computer (revision 0.4):** a copy of the Association's compose file's shape (MariaDB 11.4 in place of the pinned image, EspoCRM 10.1.5, a named volume) with a copy of the CRM's command script, its root check alone removed. The fault: an override file publishing the port, then `command.sh start`, left the port unpublished. The new `port` part: the dry run changed nothing; the apply saved the file, added the four lines and published the port on the address given, in about five seconds; a second apply did nothing. With the port in the file, it stayed published through `command.sh start`, `restart`, `restart espocrm-db`, `build`, `stop` then `start`, `docker compose -f docker-compose.yml up -d --force-recreate espocrm-db`, the agent's `docker compose up -d --no-deps espocrm`, and `docker restart`. `start`, `restart` and `build` did not even make the database container again. An override file an earlier version wrote was removed by the apply. An override file the script did not write stopped both `port` and `undo-port`. `undo-port` gave back the file byte for byte and unpublished the port, and a later `command.sh start` left it unpublished. `status` named the files the container was made from and warned when the port was published by the override file alone. The address given was the computer's Docker bridge address, `172.17.0.1`, reported to the script as the server's private address, because the computer has no private network card. The containers, network and volume were removed afterwards by id.

**Not verified, because it needs a live server or root:** the `firewall` part when applied (only its refusals and the rule script's shell syntax were checked); the `port` part with the firewall rule in force (the proof used `--without-firewall`, since the rule needs root); the command script's `upgrade` with a real image change (its `pull` was not run), `apply-domain` and `restore`; a real server restart; the Association's on-demand restore (`~/.config/cbm-bma/sandbox.sh`, not read); that the rule leaves the CRM's own database connection alone on a real server; (c) and (d) entirely; every fact marked "to be read"; that EspoCRM 9.3 describes its records to the script as EspoCRM 10 does (crm-test is not changed, by ruling).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 17:42 | Claude (Claude Code) | First version, written with task 1's code. Nothing applied; every live fact marked "to be read". |
| 0.2 | 12-16-26 23:32 | Claude (Claude Code) | Facts 1 to 6 read on the Association's CRM server by the `status` part (Doug's go, 12-16-26 23:30). |
| 0.3 | 12-16-26 23:35 | Claude (Claude Code) | Change (a) applied on the Association and read back. Facts 7 and 8 read from the account. |
| 0.4 | 12-16-26 23:51 | Claude (Claude Code) | The port: the finding (an override file is ignored by the CRM's own command script, so its next start would take the port away; every path that makes the database container again, one by one) and the options (A, the port in the CRM's own file between marked lines, recommended and built; B, the override kept in force; C, a separate forwarder). Fact 5 corrected. Step b2 rewritten. Proven on throwaway containers. |
| 0.5 | 12-17-26 00:35 | Claude (Claude Code) | Change (b) applied on the Association and checked; the caution about ssh connections to that server. |
| 0.6 | 12-19-26 11:21 | Claude (Claude Code, helper 141-generator-route) | The `firewall` part gains `--route-via` and `--route-dev` (both or neither): the generated script then ends with `ip route replace <admit> via <gateway> dev <device>`, last so the rules stand even if the route fails. Why: the Association's CRM server had no route back to the application's private network, and a line added by hand (Doug's go 141.6) would be lost when the script is regenerated. Without the arguments the script is unchanged. Reproduces the Association's script: `ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - firewall --private-address 10.108.0.2 --admit 10.116.0.0/20 --route-via 10.108.0.1 --route-dev eth1 --apply < scripts/crm_db_reader.py`. Nothing was run on any server. |
