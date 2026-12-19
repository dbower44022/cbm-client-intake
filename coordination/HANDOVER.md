# Coordinator handover

Last Updated: 12-18-26 23:14 · Revision 8.0 — change log at the end.

What is in flight, for a new coordinator. State only: the queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a terminal on Doug's desktop computer (host name doug-System-Product-Name), type `cd ~/Dropbox/Projects/cbm-client-intake`, then `claude`, and paste: `Role: coordinator. Read coordination/coordinator.md and carry on.`

## State at 12-18-26 23:14

**Live:** 0.503.7 on the Association's system and on Cleveland's production (read from `/healthz`). Chapters on `release`: v0.461.0. **Running now: nothing.** No local copy. Every entry under "Live changes" is safe to leave. Next version: 0.503.8 (repair) / 0.504.0 (feature). Next open-item number: 146.

**Releases of 12-18-26:** 0.503.4 (the root `CLAUDE.md` cut, the UI-31 rule text, `grid.css`), 0.503.5 (named rankings), 0.503.6 (#115: sessions tolerate missing metadata and give a hint; the email sync's cache keyed weakly), 0.503.7 (#133: a date without a time is refused; #142: the Operations Reason box).

**Rulings of 12-18-26:** PI6 to PI9 are in `coordination/README.md` 0.9 and `coordinator.md` 0.15. PI7's count: 15 topics wait on a test or on Doug (before the closures below); 126, 127 and 128 closed 12-18-26.

**Doug's Your list page:** https://claude.ai/artifact/6wnVSsUg43opuhK6vBBEEq (slug `3023e430-8255-4ad6-8a7d-e06ba11e8886`), revision 7.7. It carries a "Restart the coordinator now" item.

**Dropbox checkout:** `main` = `origin/main` (`3906917a`); nothing unpushed except this handover. Untracked: `scripts/export_client_contacts.py` (on purpose).

**Branches waiting** (each built and tested, not merged; worktrees under `~/work`):
- `fix/133-named-breakdowns` (`ba63e953`, `~/work/133-named-breakdowns`): release 0.503.8. Waits on Doug's yes (Your list `rel8`): members may lose staff-built charts grouped by a name or text field.
- `feat/130-account-scripts-common` (`fc9795e2`), `feat/130-account-scripts-test-users` (`211f0df5`) and `feat/130-account-scripts-config-admin` (`3210d551`, `~/work/130-account-scripts-config-admin`): topic 130's tasks 1, 4 and 2. Task 2's dry run at the Association: nothing to do. Release with task 5, or on their own.

**Waiting on Doug (all on Your list):**
- `rel8`: release 0.503.8.
- `140apply`: seven CSession fields on Cleveland's production. Dry run 12-18-26 23:11, plan fingerprint `7b280139f555`. Apply, in the production web console: `cd /app && ESPO_ADMIN_BASE="$ESPO_BASE_URL" ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME" ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD" PYTHONPATH=/app .venv/bin/python scripts/apply_crm_plan.py scripts/plans/session-invitations.json --apply --production --expect 7b280139f555`
- `115prod`: the same session grant for Cleveland's production (not blocking).
- `130admins`: the administrator names. `131`: the remaining values.
- `132`, `124`, `130talk`: the three design sessions, for Doug to open.
- `142alert`: the info@ Google security alert.
- 145 (plan approved, ready to build) waits until fewer than six topics wait on a test or on Doug (Doug's answer, 12-18-26).

**The tester sittings:** the sitting of 12-18-26 is reported in `coordination/sittings/2026-12-18-report.md` and its verdicts in `coordination/sittings/2026-12-18-verdicts.md`. Checks still owed, listed there: 123, 125, 129, 134, 135, 137; 133's calendar note with a time and the named rankings; 136's T136-4 with a new number; 141's connection message by re-saving the user. **Next sitting, 12-19-26:** those, plus 0.503.7's two live checks and 142's first-morning checks.

**Topic by topic (detail in `OPEN-ITEMS.md` by number, state in `QUEUE.md`)**
- **142 clean baseline:** the proof (step m) passed 12-18-26. The nightly reset is armed (Live changes, two entries); first run 12-19-26 09:00 UTC. Next: Doug reads the first morning's result, the hold test (task 6 checks), then task 7: the root `CLAUDE.md` line "does not reset nightly" and `SANDBOX-RESET.md` are now untrue.
- **141:** all six settings present; Doug saved the password ("password saved"). Next: the connection message check, the probe, the comparison report, task 3.
- **140:** waits on `140apply`, then the switch, each with Doug's go.
- **133:** 0.503.7 carried the date repair; named breakdowns wait on `rel8`; the draft autosave gap stays open.
- **115:** code repairs in 0.503.6; the Association's grant is made (Live changes); Cleveland's waits on Doug.
- **130:** tasks 1, 2, 4 built on branches; task 3 waits on the administrator names; task 5 after.
- **145:** ready to build, held by the limit of six.
- **126, 127, 128, 144, 118:** closed.

**Test accounts:** Tester Admin and Tess Tester; passwords in `~/.config/cbm-bma/tester-credentials.json` (never read by a session).

**Other worktrees:** the design worktrees `design/132` and `design/136` to `design/142` under `~/work`.

## Live changes

One entry per change to a live system that is not finished or not safe to leave. A new coordinator's first reply lists every entry marked "no" before anything else (`coordinator.md`, "Starting as a new coordinator").

**142 · The Association's clean test data: the clean night**
- **System:** the Association's CRM server, 104.131.180.52.
- **What changed:** the CRM was put back to its saved copy of 12-08-26, the test records were removed, the deleted rows were erased for good, and a new clean copy was saved over the old one. The script that resets the CRM was replaced by the released one.
- **When:** 12-17-26 22:12 to 12-18-26 00:02; the new copy is `2026-12-18_045435` (UTC).
- **Doug's go:** "142: yes, delete the two receipts and save the clean copy now."
- **Saved copies and undo:** the old clean copy is kept at `/var/lib/cbm-sandbox/golden-12-08-26`; the old reset script at `/usr/local/sbin/reset_crm_sandbox.py.before-142`. No undo command written yet: the run sheet (`prds/142-association-baseline/clean-night-run-sheet.md`, steps b4 and l7) says it in words only: "copy the four files of `/var/lib/cbm-sandbox/golden-12-08-26` back into `/var/lib/cbm-sandbox/golden`" and "copy `/usr/local/sbin/reset_crm_sandbox.py.before-142` back over it". Neither brings back the records removed; the restore and the erasing cannot be undone.
- **What could silently undo it:** a restore of the server from a backup taken before 12-18-26 (whether one exists is not checked). A reset with `--apply` goes to the new copy, which is intended. A redeploy of the application does not touch the CRM.
- **Next:** the nightly reset now runs (next entry); the first morning's result is read 12-19-26.
- **Safe to leave as it is: yes.** The proof of the new copy (step m) passed 12-18-26 18:20 to 18:35; the old copy is kept.

**142 · Task 6a: the Association's nightly CRM reset, the server's scheduled job**
- **System:** the Association's CRM server, 104.131.180.52 (root's scheduled jobs).
- **What changed:** one line added to root's crontab: `0 9 * * * /usr/bin/python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates >> /var/log/cbm-sandbox-reset.log 2>&1`.
- **When:** 12-19-26 04:05 UTC (12-18-26 23:05 Cleveland time). First run: 12-19-26 09:00 UTC.
- **Doug's go:** "142: go for both: the server's scheduled job and the worker settings."
- **Saved copy and undo:** the old crontab is `/root/crontab.before-142-arm-2026-12-19-0405`. Undo: `ssh -i ~/.ssh/crm-bma root@104.131.180.52 'crontab /root/crontab.before-142-arm-2026-12-19-0405 && crontab -l'`.
- **What could silently undo it:** the crontab replaced from an older copy; a restore of the server from before 12-19-26; the old script copied back over the released one (it fails on `--shift-dates`). A hold (`.sandbox-hold`) skips a night and only writes to the log, with no alert.
- **Next:** Doug reads the first morning's result, then the hold test (task 6's checks).
- **Safe to leave as it is: yes.** It resets only to the clean copy the proof passed.

**142 · Task 6b: the Association's nightly reset, the application's worker settings**
- **System:** DigitalOcean application `bma-intake` (`1944c6a4-ac65-4982-bad1-d3f637d91fb5`, context `bma`), component `delivery-worker`.
- **What changed:** four environment values: `SANDBOX_NIGHTLY_RESET=true`, `SANDBOX_RESET_HOUR=10`, `SANDBOX_RESET_TZ=UTC`, `SANDBOX_CRM_RESET_HOUR_UTC=9`. Deployment `ae46d3b0` ACTIVE 12-19-26 04:07 UTC; the worker logged "training-sandbox reset enabled (10:00 UTC; next 2026-12-19 10:00:00+00:00 UTC)".
- **When:** 12-19-26 04:07 UTC. First run: 12-19-26 10:00 UTC, an hour after the CRM's.
- **Doug's go:** "142: go for both: the server's scheduled job and the worker settings."
- **Saved copy and undo:** `doctl --context bma apps update 1944c6a4-ac65-4982-bad1-d3f637d91fb5 --spec ~/.config/cbm-bma/bma-intake-spec.before-142-arm-2026-12-19.yaml`.
- **What could silently undo it:** any older specification applied; a `/setup` override of the hour or the time zone.
- **Next:** as 6a, then task 7, the documents.
- **Safe to leave as it is: yes.**

**115 · The Association's Sponsor Manager Role gained session access**
- **System:** the Association's CRM (crm.businessmentorsassociation.org), role table.
- **What changed:** the Sponsor Manager Role gained `CSession`: create yes, read all, edit team, delete no, stream all (the Partner Manager Role's access). Checked as Sally Sponsor. Not in the repository.
- **When:** 12-18-26 23:09.
- **Doug's go:** "115: give the Sponsor Manager Role the Partner Manager Role's session access, the Association first."
- **Saved copy and undo:** files in `~/.config/cbm-bma/undo-115/`. Undo: run `grant_sponsor_sessions.py --restore sponsor-manager-role-before-20261218-230909.json` under `scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env`.
- **What could silently undo it:** a role import from an older copy. The nightly reset keeps the role table (`KEEP_TABLES`), so it does not undo it.
- **Next:** Cleveland's production gets the same grant on Doug's go (`115prod`, not blocking).
- **Safe to leave as it is: yes.**

**141 · Marketing lists by any field: the CRM database connection**
- **System:** the Association's CRM server (104.131.180.52), its DigitalOcean account (context `bma`) and its application `bma-intake`.
- **What changed:** (a) a database user, `cbm_reader`, that can only read; (b) the database's port opened on the server's private address only, with firewall rules admitting only the private network; (c) the account's two private networks linked; (d) the application joined to the private network `default-nyc1`. All six connection settings are now present; Doug saved the password (the message shown: "password saved").
- **When and Doug's go:** (a) 12-16-26 23:34, "go" (23:33); (b) 12-16-26 23:58 to 12-17-26 00:33, "go" (23:57); (c) 12-17-26 11:58 and (d) 12-17-26 12:00, recorded only as "with Doug's go", his words not written down.
- **Saved copies and undo** (`prds/141-crm-database-access-plan.md`, revision 0.5): (a) `undo-user --apply`; (b) `undo-firewall --apply`, `undo-port --apply` (the CRM's file was saved as `/var/www/espocrm/docker-compose.yml.pre-cbm-db-port-20261217-053315`) and `doctl compute firewall remove-rules <firewall id> --inbound-rules "protocol:tcp,ports:3306,address:10.116.0.0/20"`, the id being that of the cloud firewall `crm-crm.businessmentorsassociation.org`, not recorded; (c) `doctl vpcs peerings delete bf6e1567-a225-4794-9e25-077cd5683ab0`; (d) no undo command written yet (the plan says: the specification without the private network, a second redeploy; no copy of the old specification is recorded).
- **What could silently undo it:** for (b), the CRM command script's `restore` of an older backup, or copying back a `docker-compose.yml.pre-…` saved before 12-17-26 00:33, takes the port away (never wider). For (d), a `doctl apps update` from a specification without the `vpc` key, such as the stale local overlay. A push to `main` keeps the specification.
- **Next:** the tester checks the connection message by re-saving the user (12-19-26 sitting); then the probe, the comparison report and task 3.
- **Safe to leave as it is: yes.** Doug's checks, 12-18-26 about 01:10: the port does not answer on the public address (`nc` timed out); `cbm_reader` is refused a write ("CREATE command denied to user 'cbm_reader'"). The list feature's switch stays off.

The handover holds state only; every rule is in `coordination/coordinator.md`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 8.0 | 12-18-26 23:14 | Claude (Claude Code, helper for the coordinator) | Rewritten after releases 0.503.4 to 0.503.7 and rulings PI6 to PI9: Your list at revision 7.7; waiting branches and Doug's items listed; Live changes gain 142 tasks 6a and 6b and 115's grant; 141 updated (all six settings, password saved); 142 proof passed. |
| 7.0 | 12-18-26 01:18 | Claude (Claude Code, helper for the coordinator) | Rewritten for a fresh coordinator after the planned restart: release 0.503.3 live; unpushed commits and the five waiting branches listed; the 09:00 tester sitting; everything waiting on Doug. Live changes kept, both safe to leave; 141's entry gains Doug's own checks of 12-18-26. |
| 6.2 | 12-18-26 01:12 | Claude (Claude Code, helper 000-process-fixes) | New section "Live changes" (fix A, approved by Doug 12-18-26): entries for 142's clean night and 141's connection changes, both safe to leave; the State line no longer says no live change is unfinished. Doug, 12-18-26: "Every time I look at this process I find a problem." |
| 6.1 | 12-18-26 00:22 | Claude (Claude Code, helper) | 142's Next: the proof runs this morning from `coordination/kickoff/142-proof-tester-brief.md`; Doug's go asked before the reset; his own sections as listed on Your list (rule 9). |
| 6.0 | 12-18-26 00:09 | Claude (Claude Code, helper for the coordinator) | Rewritten after release 0.503.2 and topic 142's clean night: the proof (step m) is next, in the morning; 144 and 118 closed; Your list at revision 4.3. |
| 5.1 | 12-17-26 23:32 | Claude (Claude Code) | The paragraph on how Doug wants to be spoken to is replaced by a pointer to coordinator.md, section Asking Doug: the handover holds state only. |
| 5.0 | 12-17-26 16:59 | Claude (Claude Code) | Rewritten after releases 0.500.0 to 0.502.1: Your list page, the tester role (#144), the day's rulings. |
| 4.0 | 12-17-26 00:35 | Claude (Claude Code) | Rewritten from scratch before a planned restart, after releases 0.496.0 to 0.499.1 and topic 141's live changes (a) and (b) on the Association. Topics 141 and 142 handed over and largely built; 143 opened and withdrawn. |
| 3.2 | 12-16-26 02:13 | Claude (Claude Code) | Release 0.495.0: topic 139's ruling FM5; topics 141 and 142 opened. |
| 3.1 | 12-16-26 02:02 | Claude (Claude Code) | Release 0.494.0: topic 140's task 4. |
| 3.0 | 12-16-26 01:38 | Claude (Claude Code) | Release 0.493.0: topic 140's engine; task 4 started; the live tests wait on Doug. |
| 2.9 | 12-16-26 01:21 | Claude (Claude Code) | Release 0.492.0: topic 136's ruling CD13. |
| 2.8 | 12-16-26 01:11 | Claude (Claude Code) | Release 0.491.0: topic 140's tasks 1 and 2; task 3 started. |
| 2.7 | 12-16-26 00:57 | Claude (Claude Code) | Topic 140 handed over; its tasks 1 and 2 started. |
| 2.6 | 12-15-26 15:49 | Claude (Claude Code) | Release 0.490.0: topic 139's task 5; tasks 1 to 6 all released. |
| 2.5 | 12-15-26 15:25 | Claude (Claude Code) | Release 0.489.0: topic 139's task 4; task 5 started. |
| 2.4 | 12-15-26 15:16 | Claude (Claude Code) | Release 0.488.0: topic 139's tasks 2 and 3. |
| 2.3 | 12-15-26 15:05 | Claude (Claude Code) | Release 0.487.0 pushed; 0.486.1 confirmed live. |
| 2.2 | 12-15-26 14:59 | Claude (Claude Code) | Release 0.486.1; 136's CD13 started; 138's draft approved. |
| 2.1 | 12-15-26 14:46 | Claude (Claude Code) | Rewritten after release 0.486.0; four helpers started on topic 139. |
| 2.0 | 12-15-26 14:27 | Claude (Claude Code) | Rewritten after release 0.485.0: topic 137 released whole, the setting removed. |
| 1.9 | 12-15-26 13:40 | Claude (Claude Code) | The checkout caught up; 138 handed over; items 139 and 140 written. |
| 1.8 | 12-15-26 12:51 | Claude (Claude Code) | Rewritten after release 0.484.2. |
| 1.7 | 12-15-26 12:27 | Claude (Claude Code) | Rewritten after release 0.484.1 and the first live look at topic 137. |
| 1.6 | 12-15-26 12:06 | Claude (Claude Code) | Rewritten after release 0.484.0. |
| 1.5 | 12-15-26 11:44 | Claude (Claude Code) | Rewritten after release 0.483.0; the Dropbox checkout left behind while Doug's local copy runs from it. |
| 1.4 | 12-15-26 03:55 | Claude (Claude Code) | Rewritten after release 0.482.0: topic 136's tasks 1 to 8 are released. |
| 1.3 | 12-15-26 03:35 | Claude (Claude Code) | Rewritten after release 0.481.0; task 7 of topic 136 started. |
| 1.2 | 12-15-26 03:22 | Claude (Claude Code) | Rewritten after release 0.480.0; topic 137 handed over and its task 1 started. |
| 1.1 | 12-15-26 02:53 | Claude (Claude Code) | Rewritten after release 0.479.0; tasks 5 and 8 started. |
| 1.0 | 12-15-26 02:06 | Claude (Claude Code) | Rewritten after release 0.478.0 and the live check of tasks 1 and 3 of topic 136. |
| 0.9 | 12-15-26 01:40 | Claude (Claude Code) | Rewritten after release 0.477.0 and the conversion on the Association's CRM; tasks 4 and 6 started. |
| 0.8 | 12-15-26 01:21 | Claude (Claude Code) | Rewritten after release 0.476.0 was pushed; topic 137 opened. |
| 0.7 | 12-15-26 01:01 | Claude (Claude Code) | Rewritten after release 0.475.0 was pushed. |
| 0.6 | 12-15-26 00:22 | Claude (Claude Code) | Rewritten after release 0.474.1. |
| 0.5 | 12-14-26 22:26 | Claude (Claude Code) | Rewritten after release 0.474.0. |
| 0.2 | 12-14-26 18:11 | Claude (Claude Code) | Moved from `prompts/coordinator-handover.md`; the queue and the rules moved to `QUEUE.md` and `coordinator.md`. |
| 0.1 | 12-14-26 17:55 | Claude (Claude Code) | First version. |
