# Cleveland's CRM to EspoCRM 10.1 — plan

Last Updated: 12-06-26 21:23 · Revision 1.0 — change log at the end.

**Status: approved by Doug 12-06-26, with D1 ruled C (§ 3). Phase 1 read done (§ 6); D2 ruled: Google Integration is removed (§ 7); Advanced Pack stays (§ 8). Stop 1 reached. **Cleveland's production CRM runs EspoCRM 10.1.5 since 12-06-26 20:18 (§ 12).** Doug's look passed 12-06-26; the Association and Boston moved to 10.1.5 the same night (`scripts/upgrade_espocrm10.sh`); crm-test is not upgraded (Doug: it is shut down once the Association is fully tested); the rehearsal copy was deleted 12-06-26 20:36. **The plan is closed.** Owed: the pre-upgrade snapshots about 12-13 and the old 9.3 folder on production (`OPEN-ITEMS.md` #103).** Doug chose on 12-06-26 to move Cleveland's production CRM to the newest EspoCRM release (choice C, after maintenance A, which is done: `OPEN-ITEMS.md` #103). This plan carries out task C1 of `prds/chapter-network/TASKS.md`, "Upgrade Cleveland's two CRMs to EspoCRM 10", and replaces its five steps.

## 1. What changes

Cleveland's production CRM runs EspoCRM 9.3.11; crm-test runs 9.3.10. The target is **10.1.5**, the newest release (11-30-26). Boston and Lakeside run 10.0.10 and the Business Mentors Association 10.0.12, so our applications have run on 10.0 for months. Nothing runs them on 10.1 yet.

The EspoCRM Docker image upgrades EspoCRM in place when it starts on a newer tag, so the upgrade itself is a change of one tag in the compose file and a restart. A major upgrade cannot be undone in place: the way back is the snapshot taken before it.

## 2. The risks, from EspoCRM's own release notes and this project's records

1. **The two paid add-ons.** Cleveland's CRMs carry **Advanced Pack** (3.12.1 on crm-test in August) and **Google Integration** (1.8.4). Each needs a release that supports EspoCRM 10.1, downloaded from Doug's EspoCRM customer account. An incompatible add-on can stop the upgrade or break the CRM's pages. Verified only for crm-test in August; production's versions are unread.
2. **Our own CRM code.** Cleveland's CRM carries custom code in two trees: `custom/Espo/Custom/` (entities, layouts, formulas) and `client/custom/src/` (the CBM navigation bar; without it the CRM's own pages render blank). EspoCRM 10.0 removed deprecated code: `Espo.ui` and `Espo.utils` in the browser, `SelectManager`, jobs named by `serviceName` and old link access on the server. Any use of them in our trees breaks on 10. Not yet read.
3. **Roles.** EspoCRM 10 refuses to save a role that names a missing scope or a deleted field. `Standard User` carries a stale field entry, `Account.cCompanyPartnerProfile` (TASKS R9). Existing roles are expected to keep working; the first edit of that role would fail. Inferred from the rehearsal of 08-31, not tested on an upgrade.
4. **10.1's own changes** that touch an API client like ours: form-encoded requests to the API are no longer authenticated (#3796; our applications send JSON, so expected harmless), routes may limit content types (#3797), access to disabled links is restricted (10.0, #3585). The database: 10.1 drops MariaDB 10.3 to 10.5; production runs 12.3.2, and the documentation names 10.6 and later.
5. **crm-test's nightly reset** restores a 9.3 copy every night, so an upgraded crm-test either reverts or breaks by morning unless its baseline is captured again after the upgrade (`SANDBOX-RESET.md`).
6. **Whether the image upgrades 9.3 straight to 10.1** in one start, or needs 10.0 first. Not known; the rehearsal answers it.

## 3. Decision D1: where to rehearse

**The question.** Before production is touched, where do we try the upgrade and walk through every application?

- **A. A copy of production, made from today's snapshot (recommended).** A temporary server built from the snapshot `sa-cleveland-production-crm-20261206-1726-reboot`, cut off before it starts: no outgoing mail, no mailbox fetching, no scheduled jobs, its own address, the firewall allowing only Doug's computer. It has production's exact data, add-ons, roles and custom code, so it tests exactly what production will go through. Our applications are run against it on Doug's desktop computer (`local-run-against-crm-test` pattern). Cost: about $1 a day while it exists, and building it carefully — a copy of production that sends one email to a real client is the worst outcome of this plan. Deleted after production is done.
- **B. crm-test.** It already exists and is Cleveland's test CRM. But its data is training data, its add-ons and roles have drifted from production (#94, R9), its SSH port was unreachable from Doug's desktop on 12-02-26, and its nightly reset fights an upgrade (risk 5). A pass there proves less about production.
- **C. Both:** A for the rehearsal, then crm-test upgraded and re-baselined after production, so the two Cleveland CRMs stay level. This is A plus phase 5 below.

**Why it matters.** Ruling 4 of the chapter network says the network must not run two major CRM versions for long, and production is the CRM members use every day: the rehearsal is the only test of a change that cannot be undone except by a restore.

**Ruled C by Doug, 12-06-26** (A to rehearse; crm-test brought level afterwards). **Cost:** a temporary server with real client data on it for a few days, which must be isolated before it first starts, and a second upgrade plus a baseline capture for crm-test.

## 4. Phases and stops

Work pauses for Doug's go-ahead at each stop.

**Phase 1 — read, change nothing.** A read-only script run on production (`scripts/on_crm.sh production …`): the installed extensions and their versions; a scan of both custom trees for the code EspoCRM 10 removed; the roles' field entries against the entity definitions. Doug checks his EspoCRM customer account for the add-on releases that support 10.1. **Stop 1:** the findings, and anything that must be fixed in 9.3 before the upgrade.

**Phase 2 — the rehearsal (option A).** Build the copy from the snapshot, isolate it before its first start, upgrade it (add-ons first or after, as their release notes say), and read its logs. Then a runbook for Doug: the CRM's own pages as an administrator and as a real non-administrator, and every application of ours run locally against the copy — the five intake forms (dry of real mail), Client Administration, Mentor Administration, Client, Partner and Funder Management, Submission Admin, Events, Analytics, User Administration, Server Administration's reading of the new version. **Stop 2:** go or no-go for production, with every fault found and fixed.

**Phase 3 — production**, at the Sunday 17:00 UTC slot (the project's change slot) or a time Doug names. Server Administration's *Take a snapshot*, then the same steps as the rehearsal, then the same checks, shorter. Members told beforehand of a short outage. **Stop 3:** production on 10.1.5, checked.

**Phase 4 — clean up.** Delete the rehearsal copy and, after a week of production running clean, the maintenance snapshots of 12-06-26. Update `CLAUDE.md`, `OPEN-ITEMS.md` #103, TASKS C1, the memories. **Stop 4.**

**Phase 5 — crm-test (option C only).** Upgrade it the same way, then capture its baseline again so the nightly reset restores 10.1. **Stop 5:** both Cleveland CRMs on 10.1.5; C1 closed.

## 5. What this plan does not change

No application code is planned: our applications already run on EspoCRM 10.0. If the rehearsal finds a fault in them, the fix goes through the usual build, behind a switch where it can, before phase 3.

## 6. Phase 1 findings (12-06-26, read only)

Read with `scripts/read_espocrm10_readiness.sh` on production at 16:00 local, and against EspoCRM's 10.1.5 source on GitHub.

- **Versions:** EspoCRM 9.3.11, PHP 8.4.27 (the image's own; the 10.1.5 image brings its own), MariaDB 12.3.2.
- **Add-ons: Advanced Pack 3.12.1 and Google Integration 1.8.4**, both installed 06-13-26. **The one open blocker:** a release of each that supports 10.1, from Doug's EspoCRM customer account. Advanced Pack is in use: its jobs run workflows every 10 minutes, scheduled reports hourly and process flows every minute, so the rehearsal copy must have them stopped before it starts.
- **Roles: no stale field or scope entry** on production (risk 3 does not apply here; R9's entry was crm-test's).
- **Our server code:** 21 controllers, the stubs Entity Manager writes (`Templates\Controllers\Base`, `BasePlus`, `Event` — all three still in 10.1.5), and `Api/SortedList.php`, which uses only classes present in 10.1.5 (`SelectBuilderFactory`, `SearchParamsFetcher`, `Acl::getScopeForbiddenAttributeList`, `RDBRepository::clone`). Nothing EspoCRM 10 removed.
- **Our browser code:** one file, `client/custom/src/views/site/navbar.js`, byte-for-byte the file Boston's CRM serves on EspoCRM 10.0.10. No removed call.
- **No formula scripts** in our metadata. Three `.bak-desc-wysiwyg-*` files sit beside the entity definitions; EspoCRM reads only `.json`, so they are harmless (a cleanup for later).

## 7. Decision D2: Google Integration — ruled remove (Doug, 12-06-26)

Read on production 12-06-26 (`scripts/read_google_integration_use.sh`, `scripts/read_google_addon_removal_impact.sh`): the integration is switched off, no user has connected a Google account, no Meeting or Call was ever synced, and there are no Google calendar or contacts records. Our calendar field `CSession.googleCalendarEventId` (147 sessions) is in our own custom metadata, not the add-on's. The shared mailbox "Cleveland Business Mentors" sends through `smtp.gmail.com` 465 with a password; its Google sign-in record is switched off and holds no token.

**Ruled: remove the add-on before the upgrade** — uninstalled in Administration → Extensions on the rehearsal copy first, then on production in 9.3, with a snapshot, as its own step. Every role entry naming its scopes (`GoogleCalendar`, `GoogleContacts`) is removed in the same step, by a script checked on the copy, because EspoCRM 10 refuses to save a role that names a missing scope. Its empty tables stay. Cost accepted: CRM-side Google sync would need a reinstall.

## 8. Advanced Pack stays, and how the rehearsal copy is cut off

**Advanced Pack is in use** (read 12-06-26, `scripts/read_advanced_pack_use.sh`): one active workflow, `EngagementTotalSessionCount` (on every new `CSession`, 222 runs in 90 days); eighteen reports, ten of them EspoCRM's samples from 06-13-26 and eight built by staff from 09-23-26 to 11-10-26 (*Contact by Lead Source*, *Engagement, contacts lead source*, *client intake by lead source*, *Contacts by Partners*, *Mentors on Pause*, *CBM Member Email Addresses and Phone*, *Client by Source*, *LinkedEmails*); one report panel; no process flowchart has run in 90 days. Removing it is not an option. **The release:** 3.14.0 (09-03-26) is the newest; its notes say "EspoCRM v9.0+" and nothing about 10. Whether it runs on 10.1 is settled on the rehearsal copy: install 3.14.0 there in 9.3 first, then upgrade EspoCRM. The rehearsal checks the workflow (a new session still raises its engagement's count) and opens each staff report.

**The copy is cut off before anything in it can run.** Containers restart by themselves when a server boots, so isolation cannot wait for a first sign-in. Four layers, each enough to stop mail on its own:

1. A DigitalOcean firewall bound to a tag, `crm-rehearsal`, created before the server and applied to it from birth: inbound SSH from Doug's desktop computer's address only, **no outbound at all**. No mail, no Google, no webhook and no report from the Server Administration agent to production's application can leave.
2. First-boot instructions (cloud-init `bootcmd`, which runs before Docker starts): mask Docker and the Server Administration agent, so nothing starts on the first boot.
3. Then, by a script over SSH, before Docker is unmasked: the CRM's cron switched off in its config (`cronDisabled`), every scheduled job set inactive, every email account and group email account set inactive, outbound email settings emptied, the site address changed to the copy's own, webhooks deleted from the copy, the agent's service removed.
4. Only then is outbound 443 opened, to pull the EspoCRM 10.1.5 image and the add-on, and closed again after.

The copy gets no public name; it is reached by its address from Doug's desktop computer. It is deleted at phase 4. Cost: about $1 a day.

## 9. The upgrade is a layout migration (found 12-06-26)

**Cleveland's CRMs use EspoCRM's legacy Docker layout:** every EspoCRM container and nginx mount the whole program folder (`./data/espocrm:/var/www/html`). EspoCRM 10's images (read from the 10.1.5 image's own `docker-entrypoint.sh`) skip their upgrade for such an installation and print "No further EspoCRM upgrades will be available"; the 9.3 images still copy the new program in and run EspoCRM's upgrade, so today's 9.3.11 patch was a real one (inferred from the 9.3.11 image's script). So the upgrade is a one-time move to the new layout, done exactly as Boston was built on 10.0 (read on Boston 12-06-26): `persistent/data`, `persistent/custom`, `persistent/custom-client` kept across upgrades; `ephemeral/client` and `ephemeral/public` refilled from the image on every start; nginx reads those and `custom-client` read-only. Nginx's main configuration is byte-for-byte Boston's (`beab508262a4`); Cleveland's `espocrm.conf` adds one block forbidding `data/` and `api/` paths, kept. `scripts/migrate_espocrm10_layout.sh` does the move, rewrites the compose file and starts EspoCRM, whose entrypoint runs EspoCRM's `migrate` (the database and the add-ons); the old program files stay as `data/espocrm-legacy-9.3`. **The copy never reaches the internet:** the 10.1.5 image is carried from Doug's desktop computer over SSH (`scripts/rehearsal/ship_image.sh`), which replaces § 8's layer 4. **Advanced Pack:** the copy keeps 3.12.1, whose manifest accepts EspoCRM ">=9.0" with no upper limit (`~/Dropbox/Projects/ClevelandBusinessMentors/ExtensionFiles/advanced-pack-3.12.1.zip`); 3.14.0 is needed only if 3.12.1 fails on 10.1.

## 10. The rehearsal upgrade, 12-06-26 — what it found

The copy reached **EspoCRM 10.1.5 with Advanced Pack 3.14.6** at 18:12, its data intact (113 MB), serving the sign-in page and the API. Four findings, each now handled in the scripts, each of which would have hit production:

1. **Advanced Pack 3.12.1 is refused by EspoCRM 10** ("not compatible with 'Advanced Pack' extension of versions lower than 3.13.0"), at a compatibility check before any change. Fix: install **3.14.6** (10-23-26, from https://portal.espocrm.com, saved in `~/Dropbox/Projects/ClevelandBusinessMentors/ExtensionFiles/`) on 9.3 first, with `scripts/install_espocrm_extension.sh`.
2. **20,598 EspoCRM program files belonged to root** (the 9.3 image's upgrade copies the program in as root; inferred to be true of production since today's 11:42 patch), so EspoCRM could not replace an add-on's files ("Permission denied to delete files"). Fix: `scripts/fix_espocrm_file_owner.sh` gives the EspoCRM folder to www-data, as EspoCRM's own images do. The CRM runs either way; only EspoCRM changing its own files is refused.
3. **The image's site address comes from the compose file** (`ESPOCRM_CONFIG_SITE_URL`, re-applied on every start): on the copy it is now the copy's own; on production it is right as it is.
4. **The first 10.x start ran EspoCRM's install action on the live CRM**, almost certainly because EspoCRM 9.3's cache broke the image's "is it installed?" test: it switched 11 scheduled jobs back on and set the admin password from the compose file (inferred from the image's code); on production, with cron on, it would have marked itself done and skipped the database migration until the next restart. The second start migrated cleanly (10.0 and 10.1 steps DONE). Fix in `scripts/migrate_espocrm10_layout.sh`: the cache is emptied before the first 10.x start, and a one-off container must report "installed" or the script stops; readiness is judged by the migration and database checks, not cron.

**The production order is therefore:** Server Administration snapshot; Google Integration removed (`scripts/remove_google_integration.sh … --production`); file ownership fixed; Advanced Pack 3.14.6 installed; the layout migration with the fixed script. Each is rehearsed on the copy before production, and the whole order is run once more end to end on a fresh copy before the production slot (stop 2).

## 11. The lighter way (Doug, 12-06-26 18:34)

Doug judged the walk-through and a second rehearsal not worth another day: our applications already run on EspoCRM 10.0 at Boston and the Association, and the snapshot is a complete way back. Accepted cost: a fault in one of our screens that only 10.1 shows is found by a member, not by us. The order:

1. **Preparation on production, still on 9.3 — done 12-06-26 18:34 to 18:58, CRM up throughout:** Server Administration snapshot `sa-cleveland-production-crm-20261206-2340-take-snapshot` (with its database copy); Google Integration removed and its seven `GoogleCalendar` role entries with it; 20,595 program files given to www-data; Advanced Pack 3.12.1 → 3.14.6, its workflow `EngagementTotalSessionCount` still active and all eighteen reports and the report panel present. The CRM answered 401 and `/healthz` read ok after each.
2. **The upgrade, at a quiet time:** a snapshot, `scripts/migrate_espocrm10_layout.sh 10.1.5-fpm --apply --production` (about five minutes down), then the CRM sign-in, one of our screens and a test form. A fault: restore the snapshot.
3. **Delete the rehearsal copy** and its firewall.

**fail2ban locked this computer out of production's SSH twice on 12-06-26** (18:42 and 18:47, ten minutes each; the CRM unaffected). The second was my own waiting loop, which opened a bare connection to port 22 every 20 seconds; the first is unexplained. Never probe port 22 with a bare connection; before step 2, add this computer's address to the jail's `ignoreip`, so a ban cannot cut the upgrade off halfway.

## 12. Production upgraded, 12-06-26 — what happened

Doug's go 19:5x. fail2ban's ignore list gained Doug's desktop computer (`/etc/fail2ban/jail.d/cbm-ignore.local`); snapshot `sa-cleveland-production-crm-20261207-0103-take-snapshot` with its database copy (20:02–20:03); the 10.1.5 image pulled ahead. The migration script **stopped after emptying the cache, at about 20:05, with EspoCRM stopped**: its one-off `docker compose run` read the rest of the script, which arrives over SSH as standard input. Finished by hand: EspoCRM 10 confirmed the CRM installed (`true`), the CRM container started and migrated in 35 seconds (10.0 and 10.1 DONE, no install action). Then **every inbound connection to the server timed out** (SSH, HTTP, HTTPS; ping and the agent's outbound reports still worked) while a `docker compose up` for the websocket, the daemon and nginx hung; the DigitalOcean firewall was as intended and fail2ban had banned no one, so the cause is unknown (a half-applied Docker network change is the likeliest, not proven). **A reboot through DigitalOcean's API (20:12) cleared it**; SSH returned 20:18; the three containers were recreated from the new compose file, and the CRM answered at **20:18:44. Down about 14 minutes.** Checks: EspoCRM's `app-check` all OK (cron enabled), version 10.1.5, site address right, Advanced Pack 3.14.6, the CRM's sign-in page, our Client Administration listing engagements, `/healthz` ok. The script now closes standard input on every Docker command and bounds the last start with a timeout.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-06-26 21:23 | Claude (Claude Code) | Closed: Doug's look passed, the Association and Boston upgraded, crm-test not upgraded. |
| 0.9 | 12-06-26 20:19 | Claude (Claude Code) | § 12: production on 10.1.5; the script stop, the inbound block, the reboot. |
| 0.8 | 12-06-26 18:59 | Claude (Claude Code) | § 11: the lighter way; step 1 done on production; the fail2ban lockouts. |
| 0.7 | 12-06-26 18:29 | Claude (Claude Code) | § 10: the copy on 10.1.5; four findings and their fixes; the production order. |
| 0.6 | 12-06-26 17:28 | Claude (Claude Code) | § 9: the legacy layout; the upgrade is Boston's layout plus EspoCRM's migrate; the image shipped over SSH. |
| 0.5 | 12-06-26 16:39 | Claude (Claude Code) | § 8: Advanced Pack in use and stays; how the rehearsal copy is cut off. |
| 0.4 | 12-06-26 16:35 | Claude (Claude Code) | § 7: D2, Google Integration removed (Doug). |
| 0.3 | 12-06-26 16:20 | Claude (Claude Code) | § 6 phase 1 findings. |
| 0.2 | 12-06-26 15:18 | Claude (Claude Code) | Approved by Doug with D1 ruled C. |
| 0.1 | 12-06-26 15:15 | Claude (Claude Code) | First draft, from Doug's choice C of 12-06-26, task C1, EspoCRM's 10.0.0 and 10.1.0 to 10.1.5 release notes (GitHub, read 12-06-26) and the rehearsal records of 08-31. |
