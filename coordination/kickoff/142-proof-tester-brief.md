# 142 — the proof of the clean copy: the tester's brief

Last Updated: 12-18-26 00:22 · Revision 0.1 — change log at the end.

The brief the coordinator gives a tester helper on the morning of 12-18-26, for the proof of the clean copy (run sheet step (m)). Written under `coordination/coordinator.md`, "Staying responsive" rule 9: every hand step the tester can do goes to the tester. Doug chose the morning ("142: run the proof tomorrow", 12-18-26).

## The line the coordinator types

Role: tester. Topic: 142-association-baseline. Task: the proof of the clean copy (run sheet step m). Model: Opus. Read `coordination/helper.md`, `coordination/tester.md`, then this file, `coordination/kickoff/142-proof-tester-brief.md`, and begin.

## How the steps were split (rule 9)

Sources: the run sheet `prds/142-association-baseline/clean-night-run-sheet.md`, revision 0.5, section 6, step (m); the hand steps `prds/142-association-baseline/clean-night-hand-steps.md`, revision 0.3, sections 7 to 11, which are the runbook page "142 — the clean night: hand steps", https://claude.ai/artifact/E2k4oyvRpwgCajEX6hwwvB.

- **The tester, in its own browser, as `tester.admin@bma.test`:** sections 7 (m3, change Tony Tiger's Status notes), 8 (write down the event's and the meeting's dates), 9 (m4, submit the Request Information form, then find it in Submission Admin), 10 (m7, read the shifted dates), 11 (m15, everything back as captured), and run sheet step m13 (the Operations job *Sandbox demo campaign links*, apply). The runbook names `crm.config`; Tester Admin is a CRM administrator with no team and no mentor profile, like `crm.config`, and the runbook's screens were checked as Tester Admin on 12-17-26. Tester Admin is in the new baseline (20 users, counted on the night), so the restores keep it.
- **The tester, in a terminal (the server and console commands):** m5, m6, m8 (the reset on the CRM server), m11, m12 (the applications' record tables, through `doctl apps console`, which replaces the DigitalOcean screens of m9 and m10), m14 (the receipts' dry run). Steps m1 and m2 (open a terminal, change folder) are the tester's own shell.
- **Doug:** no hand step. None of sections 7 to 11 needs his own mailbox or account, a password the sign-in script does not hold, or a person's judgement: every check is an exact match of text or a date. **Doug gives one go in words** before the first change of the proof (below).

## Doug's go — the one stop

The proof changes the Association's system, and the resets cannot be undone for whatever changed there since the clean copy of 12-18-26 04:54 UTC. Do not make any change (step m3 onward) until the coordinator confirms Doug's go in words is on record: "142: go for the proof's reset." The go covers, in this order and nothing else: the save of m3, the form sent in m4, the resets of m6 and m8, the emptying of m12, and the apply of m13. If the go is not on record, do the read-only part (steps 1 to 5 below), report, and stop.

The automatic permission check may still refuse a server change without Doug's words for that change (memory `server-changes-need-explicit-go`). Run each server change on its own. If it is refused, report the refusal in one line; never look for another way round it.

## What to do, in order

Work in a worktree of your own for the scripts: `git worktree add --detach ~/work/142-proof origin/main`, and run every command from `~/work/142-proof`. Run server commands a few seconds apart, each in this form:

```
ssh -o BatchMode=yes -i ~/.ssh/crm-bma root@104.131.180.52 '…' </dev/null
```

Console commands in the Association's application (app `1944c6a4-ac65-4982-bad1-d3f637d91fb5`, doctl context `bma`, component `web`) go through a pty pipe, as memory `do-app-console-scripting` gives:

```
(printf 'cd /app && <command>; exit\n'; sleep 60) | script -qec "doctl --context bma apps console 1944c6a4-ac65-4982-bad1-d3f637d91fb5 web" /dev/null | tr -d '\r'
```

**Read-only first (no go needed):**

1. Read `https://apps.businessmentorsassociation.org/healthz`: the version, `durableStore`, and the worker's liveness.
2. `uv run python scripts/tester/browser.py start --as tester.admin@bma.test`. Open `/setup` and read that "Hold the nightly reset through" is empty. A hold makes the resets do nothing.
3. Hand steps section 8: in Event Administration, the When of `Hiring Your First Employee`; in Partner Management, the record of Cuyahoga Small Business Alliance (column Partner; it opens a new tab), tab Sessions, the When of `2026-09-28 - Cuyahoga Small Business Alliance`. Write both down with their times. Screenshot each.
4. Hand steps section 7, steps 7.3 to 7.6 only: Tony Tiger's Edit pop-up, group "Mentoring now", the box Status notes. Write down what it holds ("empty" if empty). Close with Escape; save nothing.
5. Run sheet m5, the reset's dry run: `python3 /usr/local/sbin/reset_crm_sandbox.py reset` on the server. Expected as the run sheet gives it: the baseline of 12-18-26, "no hold in force", "DRY RUN — nothing changed", and no line about tables newer than the baseline. A line about newer tables, or the hold line: stop and report.

**Stop here until Doug's go is on record.**

6. Section 7, steps 7.6 to 7.8: Status notes set to `142 proof: changed by hand before the reset`, then **Save changes** (never **Save teams**). Reopen Edit and read the new value.
7. Section 9: the form `https://apps.businessmentorsassociation.org/info-request/`, First Name `Proof`, Last Name `Clean Night`, Email `clean-night-proof-142@example.com`, "What would you like to know?" `A test of the clean night's proof. Please ignore.`, the other boxes empty; **Send Request**; read the thank-you words. The runbook sends it from a private window signed in as nobody; the tester's browser is signed in as Tester Admin. Inferred, not checked: a public form does not read the sign-in, so this makes no difference; if the form's page or its reply differs from the runbook, report it. Then Submission Admin (`/ops/`), search `clean-night-proof-142@example.com`: one row, form `info-request`.
8. Run sheet m6, on the server, allow several minutes: `python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates --shift-weeks 1`. Expected: `reset: date shift: FORCED to 1 week(s), 7 day(s)`, one `reset: date shift:` line per table, `reset: complete`, no `ERROR`. "HELD", "SKIPPED" or "dates were NOT shifted": stop and report the last lines.
9. Section 10 (m7): sign in again (`as tester.admin@bma.test`; the restore may end the sign-in). Both dates of step 3 are exactly seven days later, at the same time.
10. Run sheet m8, on the server: `python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates`. Expected: `0 whole week(s) since the capture of`, `0 weeks: no date changed`, `reset: complete`. Go on to step 11 at once: the hourly receipt sweep remakes a receipt from an application row (handover 6.0), so a gap between m8 and m12 can bring the submission's receipt back.
11. Run sheet m11, in the console: `SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset`. Expected: 33 table lines, `submission` at 1 or more, a `total` line, then the DRY RUN line. `REFUSED` or `FAILED`: stop and report.
12. Run sheet m12, in the console: `SANDBOX_NIGHTLY_RESET=true .venv/bin/python -m core.sandbox_reset --apply`. Expected: a line beginning `CLEARED: the tables above are empty.` Cannot be undone.
13. Run sheet m13, in the browser as Tester Admin: `/setup`, tab Operations, the job **Sandbox demo campaign links**, its apply control. Read the report. Report the controls' names as seen: they were not checked on screen.
14. Run sheet m14, from `~/work/142-proof`: `uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission`. Expected: `0 record(s) found, 0 deleted.` A count: report it, and whether it came after a gap between steps 10 and 12.
15. Section 11 (m15), sign in again: Tony Tiger's Status notes hold the value of step 4; Submission Admin lists no row for `clean-night-proof-142@example.com`, also after **Clear**; both dates are as written down in step 3.
16. `uv run python scripts/tester/browser.py stop`. Remove the worktree: `git worktree remove ~/work/142-proof`.

## What you may touch

No file in the repository. Screenshots go under `~/.cache/cbm-tester/shots/`. On the live system, only the changes listed under "Doug's go", and only once it is on record. Never open, print or list a credential file; the scripts read them.

## What to report

Short, in this order: each step's result (passed, failed, could not run, and why); the last lines of m5, m6, m8, m12 and m14, word for word; the dates of steps 3, 9 and 15; Tony Tiger's Status notes at steps 4, 6 and 15; the full path of every screenshot; any refusal by the permission check, in one line; anything for Doug, in the form of `coordination/coordinator.md`, section "Asking Doug". Confirm the sitting ended with `stop`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-18-26 00:22 | Claude (Claude Code, helper) | First version: run sheet step (m) and hand steps sections 7 to 11 split by rule 9. Every hand step goes to the tester as Tester Admin; the DigitalOcean screens of m9 and m10 are replaced by `doctl apps console`; Doug gives one go in words before the first change and has no hand step. |
