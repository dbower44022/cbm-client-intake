# Coordinator handover

Last Updated: 12-17-26 00:35 · Revision 4.0 — change log at the end.

What is in flight this hour, for a new coordinator. The queue is `coordination/QUEUE.md`; the rules are `coordination/coordinator.md`. To start a new coordinator, open a Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and type: `Role: coordinator. Read coordination/coordinator.md and carry on.` (`coordination/README.md`, "For Doug: what to type", case 1).

## State at 12-17-26 00:35

**Live**

- **Version 0.499.1 on the Association's system and on Cleveland's production** (read from `/healthz` 12-17-26 00:01: three reads, database ok, backlog 0). Chapters on the `release` branch: v0.461.0.
- **No helper is running. No local copy is running. No live change is half done.**
- **Next version to give:** 0.499.2 for a repair, 0.500.0 for a feature. **Next open-item number:** 144 (143 was opened and withdrawn by Doug 12-16-26; the number is spent).

**Released since revision 3.2** (each: full suite green, pushed, read live): 0.496.0 (141 task 1; 142 tasks 1 and 2), 0.497.0 (142 task 3), 0.498.0 (System Settings page repairs; the clean-up evening's commands), 0.499.0 (141 task 2; 142 repairs R6 and R7), 0.499.1 (the port step of `scripts/crm_db_reader.py`).

**Topic 141, marketing lists by any field** (plan `prds/141-list-contact-fields-plan.md`, LF1 to LF11; live record `prds/141-crm-database-access-plan.md`, revision 0.5)

- Tasks 1 (`core/crm_db.py`, seven settings) and 2 (`campaigns/list_fields.py`, `campaigns/audience_sql.py`, `scripts/compare_list_engines.py`) are released, dark; `CAMPAIGN_LIST_QUERY` is read by nothing.
- **On the Association's CRM server (`104.131.180.52`, private `10.108.0.2`), with Doug's go for each:** (a) the read-only database user `cbm_reader`, 12-16-26 23:34; (b) the two `DOCKER-USER` rules admitting `10.116.0.0/20`, the port `10.108.0.2:3306` written into the CRM's own `docker-compose.yml` (saved copy `docker-compose.yml.pre-cbm-db-port-20261217-053315`), and the cloud firewall rule, 12-16-26 23:58 to 12-17-26 00:33. Port 3306 does not answer on the public address. Nothing can use the connection yet.
- **(c) done 12-17-26 11:58 with Doug's go:** peering `bma-nyc1-nyc3` (`bf6e1567-a225-4794-9e25-077cd5683ab0`) between `default-nyc1` and `default-nyc3`, ACTIVE (`doctl --context bma vpcs peerings list`). DigitalOcean's documentation (read 12-17-26): an app in region `nyc` can join only an `nyc1` network, so (d) joins `default-nyc1` (`c85120dd-60bb-475b-ba18-fe12a5d5f1ae`) with the spec key `vpc: id:`; it redeploys.
- **(d) done 12-17-26 12:00 with Doug's go:** `bma-intake`'s spec gained `vpc: id: c85120dd-60bb-475b-ba18-fe12a5d5f1ae` (default-nyc1); deployment `b4edb355` ACTIVE; `/healthz` 0.499.1 ok, backlog 0. **Next for 141:** the runbook page for Doug's five connection settings, then the probe.
- **Was next, each needing Doug's go, asked one at a time:** (c) link the account's private networks `default-nyc1` (`10.116.0.0/20`) and `default-nyc3` (`10.108.0.0/20`); (d) join the application `bma-intake` to the private network. (d) needs `doctl apps spec get` and `doctl apps update`, which the tool refuses unless Doug asks for that action by name; confirm the specification key on DigitalOcean's page first; it redeploys the application. Not verified: whether the application can join the `nyc3` network directly, which would make (c) unnecessary (its region reads `nyc` with data centers `nyc1` and `nyc3`).
- **Then:** Doug reads the password from `/root/.cbm-crm-db-reader` on the server and enters the five connection settings at System Settings, from a runbook page the coordinator owes him (he alone types the password). Then the probe must read connected, encrypted and read-only; then `scripts/compare_list_engines.py` on the Association and its report to Doug (task 2's stop); then task 3.
- **For Doug before task 4:** "is empty" on a number no longer counts 0 (deliberate); "is not one of" leaves out blanks and an email condition matches any of a record's addresses (as today). **For task 3:** `campaigns/audience.py` `_labels` reads the CRM's labels by the wrong key.
- **CAUTION, that server:** several ssh connections from Doug's desktop computer inside about a minute were twice followed by about ten minutes of time-outs on port 22 only. Cause not known (no ban in fail2ban's log; ufw allows 22). Connect at most once every few minutes, do everything in one command, use `-o IdentitiesOnly=yes`, and run anything that changes the server under `nohup` from a file, never from a backgrounded shell list (that reads no standard input and ran an empty script once).
- **Not checked:** whether the on-demand restore `~/.config/cbm-bma/sandbox.sh` puts back an older `docker-compose.yml`; if it does, the port closes and step b2 is applied again.

**Topic 142, the Association's baseline and nightly reset** (plan `prds/142-association-baseline-plan.md`, AB1 to AB8; run sheet `prds/142-association-baseline/clean-night-run-sheet.md`, revision 0.3)

- All its code is released, dark: `core.sandbox_reset.is_sandbox` and the guard; the hold `SANDBOX_RESET_HOLD_THROUGH` (set and cleared live 12-16-26 18:07; it remains as an override of nothing on the Association's page); `reset --shift-dates` (Doug approved the leave-alone list); the evening's commands (R1, R2, R4, R5, R8); the training scripts (R6, R7).
- **The reset is armed nowhere.** The Association worker's start-up line reads "NOT armed". The System Settings switch "Nightly sandbox wipe" cannot arm the worker; a saved "on" there would override the value typed on the evening, so confirm it is not saved before the evening.
- **Doug's rulings on the evening:** the arming value is typed in front of the one command that empties the applications' record tables ("a"); the manager teams are not part of the evening and belong to #111 ("yes"). Decided by the coordinator under AB6 and told to him: Mark Marketing's Analytics Admin Team by script, the presenters by script as the administrator, his own sign-in keeps Marketing Admin Team.
- **Next for the coordinator:** write out the run sheet's hand steps ((h), e6, m3, m4, m7, m15 and the screen checks of i1, i6, i7) to Doug's Step-by-Step Instructions standard as a runbook page; settle its section 7 item 12 (whether phases A to C of the stamp clean-up need a run before the capture); have a helper look at the repaired System Settings page on the Association. **Then Doug** reads the run sheet (give the link) and names the evening. Then task 5 (a go before each lettered step), task 6 (arm; needs the blocked `doctl apps update`, asked for by name), task 7 (documents, including the trainer's guide of #138).
- **Until task 5, do not restore the Association's CRM without thinking:** a restore to the 12-08-26 baseline removes or empties the Contact Detail record type and the seven session fields, and may drop the database port (above).

**Waiting on Doug, older**

- **139:** his go to switch `FILTER_SEVERAL` on at the Association, then his review, then production, then task 7.
- **140:** his go to switch `SESSION_INVITATIONS` on at the Association for the live tests (four non-administrator sign-ins, two invitee addresses); his ruling on the chapter-address rule (every system now, or behind the switch as released). Task 5 must not start before the live tests are read by him.
- **136:** his review on the Association of tasks 5, 7, 8 and the planned end; then task 9, the chapters.
- **133 (4):** the root `CLAUDE.md` cut, uncommitted in the checkout with `analytics/`, `directory/`, `servers/`, `comms/`, `portal/`, `mentorprofile/` `CLAUDE.md` files and `DOCUMENTATION-INDEX.md`; he has not reviewed the diff. With the cut applied the file is about 81,000 characters, over its limit again.
- **The process guide** `coordination/PROCESS-GUIDE.md` (revision 0.1, released as a draft in 0.498.0): he has not yet read it.
- **138:** held until 142's task 7. **137:** a live look on Cleveland's production is owed by the coordinator.

**Uncommitted in the Dropbox checkout, to go with the next release:** `OPEN-ITEMS.md`, `coordination/QUEUE.md`, this page, `prds/141-crm-database-access-plan.md` (revision 0.5). Untracked on purpose: `scripts/export_client_contacts.py`. Three old git stashes ("pre-0.474.1", "pre-0.475.0", "pre-0.476.0 pending documents") hold nothing new; drop them when Doug says.

**How Doug wants to be spoken to (learned again 12-16-26)**

- Before asking him about a thing, read what it is for. The coordinator asked him to choose how to repair the manager teams before knowing they belonged to an unfinished feature; he could not see why it was needed, and he was right.
- "The design is complete" is not "the work is complete": say which tasks remain and who does them.
- Explain the situation and give an example before the options. One question per reply; write it out again in full each time it is repeated; a review request carries the absolute path with the line.
- Never say something will be "tried as a dry run first" without reading whether the dry run tests it.
- Usage: the account's Fable allowance ran out once on 12-16-26 and Doug added to it. Use Opus for helpers where judgement allows, and keep replies short.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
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
