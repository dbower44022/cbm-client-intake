# Read-only access to a chapter CRM's database — the live changes (#141, task 1)

Last Updated: 12-16-26 23:35 · Revision 0.3 — change log at the end.

This file is the record of every change made to a chapter's systems so that the application can read the chapter CRM's own database. It belongs to task 1, `connection`, of `prds/141-list-contact-fields-plan.md` (rulings LF4, LF5 and LF6). The Association is first. Cleveland's production and Boston follow in task 6, by this same file.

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
| 5 | Does anything on the server start the CRM while naming `docker-compose.yml` alone? (`status`, last section; such a command would leave the port unpublished) | One file names it: `/root/install.sh`. Inferred from its name, not read: the one-time installer, which nothing runs again (read 12-16-26 23:31) | to be read | to be read |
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

**b2. The port.**

- **What changes:** a file `docker-compose.override.yml` is written beside the CRM's `docker-compose.yml`, publishing the database's port on `<private address>` only. The database container is made again, so **the CRM is without its database for some seconds** and a member mid-save may see an error. The script refuses a public address, refuses to run before b1, and refuses to touch an override file it did not write.
- **Dry run:**

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 python3 - port --private-address <private address> < scripts/crm_db_reader.py
```

- **Apply:** the same line with `--apply` added before the `<`.
- **Expected:** "Published now: `<private address>`:3306." and "Done. The database answers, and its port is on the private address only."
- **Undo:** `undo-port --apply`. It deletes the file and makes the database container again (the same few seconds).

**b3. The cloud firewall** (only if fact 8 reads yes).

- **What changes:** the Association's cloud firewall gains one inbound rule: port 3306 from `<range>`.
- **Dry run (reads only):** `doctl compute firewall list --format ID,Name,InboundRules`
- **Apply:** `doctl compute firewall add-rules <firewall id> --inbound-rules "protocol:tcp,ports:3306,address:<range>"`
- **Undo:** `doctl compute firewall remove-rules <firewall id> --inbound-rules "protocol:tcp,ports:3306,address:<range>"`

- **Doug's go for (b) covers:** the two rules and their service, the override file and the remaking of the database container, and the one cloud firewall rule, on the Association's CRM server and account.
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

**Not verified, because it needs a live server or root:** the `firewall` and `port` parts when applied (only their refusals, the rule script's shell syntax and the override file's form were checked); that the rule leaves the CRM's own database connection alone on a real server; (c) and (d) entirely; every fact marked "to be read"; that EspoCRM 9.3 describes its records to the script as EspoCRM 10 does (crm-test is not changed, by ruling).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 17:42 | Claude (Claude Code) | First version, written with task 1's code. Nothing applied; every live fact marked "to be read". |
| 0.2 | 12-16-26 23:32 | Claude (Claude Code) | Facts 1 to 6 read on the Association's CRM server by the `status` part (Doug's go, 12-16-26 23:30). |
| 0.3 | 12-16-26 23:35 | Claude (Claude Code) | Change (a) applied on the Association and read back. Facts 7 and 8 read from the account. |
