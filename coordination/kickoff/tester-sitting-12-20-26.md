# The tester sitting of 12-20-26

Last Updated: 12-20-26 01:56 · Revision 0.1 — change log at the end.

One tester sitting, on Sunday 12-20-26, under `coordination/coordinator.md`, "Staying responsive" rules 7, 9 and 10. It covers the morning half of the hold test (topic 142), the History line of the course import and the first chapter switch of the course rollout (topic 145), and the checks still owed from the sitting of 12-19-26 (topics 122, 125, 129, 133), plus the read-only first half of topic 124's task 1. Every tester check runs on the Business Mentors Association's system, https://apps.businessmentorsassociation.org/, in the tester's own browser (`coordination/tester.md`). Sources: `coordination/sittings/2026-12-19-report.md`, `coordination/HANDOVER.md` revision 9.1 (Live changes, 142 hold test and 145), `coordination/QUEUE.md` (answers 122.4 to 122.7, 142.10, 145.6), `prds/145-course-editor-central-rollout.md` revision 0.3, step 3, `prds/124-analytics-access-plan.md` task 1, `training/association-training-guide.md` revision 0.4, section 4, and `training/demo-records.md` revision 1.8.

## The line the coordinator types

Role: tester. Topic: the sitting of 12-20-26. Model: Opus. Read `coordination/helper.md`, `coordination/tester.md`, then this file, `coordination/kickoff/tester-sitting-12-20-26.md`, and begin.

## When

- **Not before 10:15 UTC on 12-20-26 (05:15 Cleveland time).** The hold is in force through 12-20-26, so neither half of the nightly reset should have run this morning: the CRM half at 09:00 UTC and the applications' half at 10:00 UTC. Every record changed on 12-19-26 is therefore still as the sitting and the hold test left it.
- **Only after step 0 below**, the coordinator's reads of the two logs.
- **Expected length:** about 2 hours 10 minutes: 10 minutes for the coordinator's step 0, then about 2 hours for the tester, with seven sign-ins (six changes).

## Which checks are "go and report" and which are "ask"

The rule is `coordination/coordinator.md`, "Staying responsive" rule 7: "Doug approves in advance, in these words, every step that can be undone or changes nothing: restarts, dry runs, read-only checks, repeat checks, and work on unmerged branches." and "Saves on the Association's training records that the nightly reset undoes are 'go and report' steps, never questions" and "A save that sends mail, reaches a real person or lands outside the Association's system is still asked."

**Go and report** (no question to Doug; reported afterward in one line each):

- Every read below.
- Clearing the hold at System Settings (T-12-20-4): it ends a change Doug already approved (142.10), and the hold would lapse by itself after 12-20-26.
- Switching *Training courses — from the central system* on at the Association (T-12-20-6): a System Settings switch on the test system, undone by switching it off. `QUEUE.md`, topic 145, already marks it go and report.
- Switching *Campaign list screens* off and back on (T-12-20-10 and T-12-20-12): a System Settings switch on the test system, undone by switching it back.
- Setting Sally Sponsor's mentor profile Type to Member (T-12-20-17): a save on a training record. The nightly reset of 12-21-26 at 09:00 UTC puts it back, because this sitting clears the hold.

**Ask** (the coordinator asks Doug before the sitting; without the go, the step is skipped and marked "could not run: no go"):

- **Go A, one test defect report (T-12-20-14).** Sending puts one report into a central system's report queue, which people read. Doug's 122.4 does not cover it: its words were "Sitting 12-19: go for one test defect report.", it named the sitting of 12-19-26 and one report, and that report was sent (395F4433). The words to ask for: "Sitting 12-20: go to send one test defect report." Which queue it reaches is read at T-12-20-5 and named in the report.
- **Go B, a tick on Joe Mentor's course record, only if he has none (T-12-20-2).** The nightly reset keeps every training record of who took which course and their ticks (`core/sandbox_reset.py`, `KEEP_TABLES`, `training_progress`), so a tick made today is not undone by the reset. Asked only if T-12-20-2 finds no tick anywhere on Joe Mentor's record. The words: "Sitting 12-20: go for one tick on Joe Mentor's course record."

**Which sign-in makes the System Settings saves.** Tester Admin, `tester.admin@bma.test`, the one account whose use is the administrator screens (`coordination/tester.md`). On 12-19-26 at 05:21 the tester's automatic permission check refused Tester Admin's first save on System Settings (T141-2), and T129-6 was not tried for that reason. Later the same day Tester Admin made three saves there that went through: *Central services — courses* on at 11:22:59 (HANDOVER, Live changes, 145), the hold set at 11:36 (16:36 UTC; HANDOVER, Live changes, 142 hold test), and the re-save of *CRM database user* at 11:38 (QUEUE 141.7). No change to the permission rules is recorded in `HANDOVER.md` or `QUEUE.md`; the inference, not checked, is that the later briefs named each press exactly. So this brief names each press exactly. If the permission check still refuses a go-and-report save, the tester reports the refusal in one line (rule 7), saves nothing more on that page, and goes on; the coordinator then puts that save to Doug with the reason (rule 9).

## The accounts

Copied from `training/association-training-guide.md` revision 0.4, section 4, and `coordination/tester.md` revision 1.2 (which cites the guide's revision 0.3; the six names are unchanged in 0.4). Training sign-ins used: `joe.mentor@bma.test` (Joe Mentor), `mark.marketing@bma.test` (Mark Marketing), `mentor.admin@bma.test` (Mentor Admin), `sally.sponsor@bma.test` (Sally Sponsor). Not used: `kitty.cat@bma.test` (Kitty Cat), `partner.manager@bma.test` (Partner Manager). The tester's own: `tester.admin@bma.test` (Tester Admin, administrator screens only). `tess.tester@mentorsassociation.org` (Tess Tester) is not needed.

**No training sign-in has a profile typed Member.** Read from `training/demo-records.md`, line 60, and the guide's section 5.2 (line 457): the one profile typed Member is Angela Fournier, who has no training sign-in. The sitting of 12-19-26 found that Mark Marketing and Mentor Admin have no profile. Kitty Cat, Partner Manager and Sally Sponsor each have one: `training/demo-records.md` line 61 lists all three among the ten mentors who qualify for Assign, so each is typed Mentor. The sign-in named for topic 125 is therefore **Sally Sponsor**, whose profile is set to Member for the check (T-12-20-17) and put back by the next reset. Chosen over Kitty Cat and Partner Manager because no other check in this sitting uses her.

**A refused sign-in** is reported with the sign-in and the exact message; that account's checks stop, and the sitting goes on with the next account.

## Why this order

`coordination/tester.md`, "What a tester does", item 3: one sitting, in an order that changes sign-in as few times as possible. The brief's order (142, 145, 122, 129, 125, 133, 124) is kept for the check list at the end, and the sitting runs in this order instead:

1. Joe Mentor first, to read his Training center and his course ticks **before** the course switch, and his home page's Chapter Analytics.
2. Tester Admin next: clear the hold, then the course import's History line, the central connection settings, the course switch, topic 124's read, the Analytics read, and *Campaign list screens* off.
3. Mark Marketing straight after, for the older Lists screens, so the training system runs on the older screens for minutes.
4. Tester Admin again, *Campaign list screens* back on.
5. Joe Mentor again, at least 6 minutes after the course switch (the worker asks the central system every 300 seconds, `courses/sync.py` `CHECK_SECONDS`, and each process reads the copy every 30 seconds, `RELOAD_SECONDS`): the Training center after the switch, and the defect report.
6. Mentor Admin: the hold test's marker on Wally Walrus, the provisioning check, and Sally Sponsor's Type.
7. Sally Sponsor last, because her profile is changed in step 6.

Wally Walrus's marker is read after the hold is cleared. That is still a valid read of the hold test: clearing the hold restores nothing; the next restore is the CRM reset at 09:00 UTC on 12-21-26.

## Step 0 — before the sitting: the coordinator's reads (not the tester's)

The tester's browser reaches only the Association's applications, and it has no shell on the servers. The coordinator does these two reads in its own terminal, after 10:05 UTC.

**T-12-20-1 · 142, the hold test's morning half, the two logs.** Go and report (read only). About 10 minutes.

- **The CRM server's log.** One ssh read with Doug's key, at most one connection: `ssh -i ~/.ssh/crm-bma root@104.131.180.52 'tail -n 40 /var/log/cbm-sandbox-reset.log'`. Never port-check this server with `/dev/tcp`: fail2ban banned a helper's address for it (HANDOVER, Live changes, 141). Expected, for the run at about 09:00 UTC on 12-20-26, the two lines written by `scripts/sandbox/reset_crm_sandbox.py`: `reset: the application's hold: hold in force through 2026-12-20` and `reset: HELD by the application. Nothing done.` Expected absent from that run: `reset: importing the golden record tables`, `reset: daemon resumed` and `reset: complete`. A line `reset: SKIPPED — the application's hold could not be read` is a finding (the hold held, but for the wrong reason).
- **The worker's log.** `doctl --context bma apps logs 1944c6a4-ac65-4982-bad1-d3f637d91fb5 delivery-worker --type run --tail 3000`, read for the line near 10:00 UTC. Expected, from `worker.py`: `training-sandbox reset HELD tonight: 'Hold the nightly reset through' is 2026-12-20; nothing cleared`. Expected absent: `training-sandbox reset cleared N rows`. A line `training-sandbox reset SKIPPED tonight` is a finding.

If either log shows a restore, the coordinator still starts the sitting, tells the tester, and T-12-20-15 reports what Wally Walrus's text now reads.

## As `joe.mentor@bma.test` (Joe Mentor) — first visit

`uv run python scripts/tester/browser.py start --as joe.mentor@bma.test`

**T-12-20-2 · 145, the Training center before the switch.** Go and report (read only); go B only if Joe Mentor has no tick anywhere. About 8 minutes.

`open /courses/`. Write down every course listed, by title, and the count. Screenshot. Then Joe Mentor's own record of his courses (the Training center's record of his progress; `open /courses/record` if no button names it): write down, for each course he has started, how many steps are ticked. Screenshot. These are the "before" values for T-12-20-13.

If no course shows a tick: with go B, open the first course listed and tick its first step; report the course and the step. Without go B, report "ticks: none to compare", and T-12-20-13 checks the list only.

**T-12-20-3 · 133, named rankings as a member.** Go and report (read only). About 3 minutes.

`open /`, the home page's Chapter Analytics panel. Write down every panel title. Expected: no panel whose rows name people (no list counted in people, such as "8 mentors"), and no empty box where a panel was left out. Screenshot. On 12-19-26 the same read listed: Clients served, Sessions held, Hours mentored, Total Active Mentors, Active Client Engagements, New client engagements per month, Engagements by status. T-12-20-9 then says whether any ranking exists for this read to have withheld.

## As `tester.admin@bma.test` (Tester Admin) — first visit

`uv run python scripts/tester/browser.py as tester.admin@bma.test`

**T-12-20-4 · 142, clear the hold.** Go and report (ends a change Doug approved at 142.10). About 6 minutes.

`open /setup`. Find **Hold the nightly reset through**. Expected before: `2026-12-20`, a stored value. Clear the value, type the Reason `142.10: hold test done`, and press Save. If the page refuses an empty value, use **Reset to deployment value** with the same Reason instead, and report which was used. Report the message shown after Save, word for word, and the value it now reads. Then `open /healthz` and read `resetHold`. Expected: `"resetHold": {"inForce": false, "through": null}`. Report it word for word. Consequence, by design: the nightly reset runs again on 12-21-26 (CRM at 09:00 UTC, applications at 10:00 UTC), and puts back Wally Walrus's text and Sally Sponsor's Type.

**T-12-20-5 · 145, the import's History line, and which central system this chapter uses.** Go and report (read only). About 6 minutes.

`open /central/`, the **History** tab. Expected: one row **Import courses** by **The deployment's console**, dated Dec 19, 2026, between 6:31 and 6:34 PM Cleveland time (23:31 to 23:34 UTC; QUEUE 145.6: "Done 18:31 to 18:34"). Report the row word for word, and any second *Import courses* row (the second run on 12-19-26 was a dry run, which writes nothing, so none is expected). Screenshot. If the History tab refuses Tester Admin, report its words.

Then `open /setup` and read, without changing anything: **Central services — this chapter's connection** (`CENTRAL_REPORTING`), **Central services — central system's web address** (`CENTRAL_SERVICES_URL`), **Central services — courses** (`CENTRAL_COURSES`), and **Training courses — from the central system** (`COURSES_FROM_CENTRAL`). Report each value and whether it is a stored value or the deployment value. Expected: courses On (switched on 12-19-26 11:22:59); courses from the central system Off. The web address decides two things: whether T-12-20-13 can see the fetched courses, and which queue T-12-20-14's report reaches. If it is `https://apps.businessmentorsassociation.org` (the Association enrolled with itself, as at central services stop 1, `OPEN-ITEMS.md` #116), the course switch fetches the nine imported courses and the report stays in the Association's own queue. If it is `https://central.businessmentorsassociation.org` (the production central system, where *Central services — courses* is still off), the switch serves the repository's courses, as when off, and the report reaches the production central system.

**T-12-20-6 · 145, step 3.1: courses from the central system, on.** Go and report (a switch on the test system, undone by switching off; `QUEUE.md` topic 145). About 4 minutes. Write down the time of the Save in UTC.

On `/setup`, **Training courses — from the central system**: set it On, with the Reason `145 step 3.1: courses from the central system at the Association; go and report`. Report the message shown after Save, word for word, and the value it now reads. The setting is read per request and per worker pass; no restart (`core/settings_registry.py`). It stays on after the sitting unless T-12-20-13 fails.

**T-12-20-7 · 124 task 1, who can open Analytics on the Association.** Go and report (read only). About 10 minutes.

On `/setup`, read **Analytics — view** (`ANALYTICS_VIEW_ALLOWED_TEAMS`) and **Analytics — author** (`ANALYTICS_ADMIN_ALLOWED_TEAMS`): each value, and whether it is stored or the deployment value. Then `open /users`. Read the Teams column (at the far right) and the Type column: list every account whose Teams include a team named in either setting, and every account of the administrator type (CRM administrators always open Analytics, `analytics/CLAUDE.md`). Report each as name, sign-in name, teams, and type. Screenshot. Nothing is changed: task 1's change waits for Doug's go per system, after he has seen the read of all four systems (`prds/124-analytics-access-plan.md`, task 1, "Stop for Doug").

The other three systems (Cleveland's production, Boston and Lakeside) are not read in this sitting. The tester's browser refuses every address but the Association's applications and `http://localhost`; `tester.md` limits the tester to the Association unless Doug names another system for that one check; and Tester Admin exists only on the Association (`scripts/tester/make_tester_admin.py` refuses every other CRM). Reading them needs one of: (a) Doug reads both settings at System Settings and the teams at User Administration on each system with his own administrator sign-in (a hand step, reason: only he holds an administrator sign-in there; about 10 minutes a system); (b) Doug names each system for a read-only tester check, and the tester is given an administrator sign-in there and a browser allowed to reach it, which is new work on `scripts/tester/browser.py` and an account on each production CRM; or (c) the coordinator reads them in each system's web console with a read-only script, which is a session on production and needs Doug's go for each system. Recommended: (a), the cheapest, at the cost of 30 minutes of Doug's time.

**T-12-20-8 · 133, named rankings, as an administrator.** Go and report (read only). About 12 minutes.

`open /`, Chapter Analytics: write down every panel, as at T-12-20-3. Then `open /analytics`. On every page listed, write down each panel whose rows name people or records: a ranking (rows counted in people, such as "8 mentors") or a breakdown by a name or text field. For each, name the page and the panel. Then, wherever the application lists its metrics, report every metric that is a ranking. Screenshot each page with such a panel.

**T-12-20-9 · 133, whether the named-rankings check is possible.** Go and report (no screen; the tester's conclusion). About 2 minutes.

Say whether any ranking or name breakdown seen at T-12-20-8 is drawn on a surface a member outside the Analytics team reaches: the home page's Chapter Analytics, My Analytics, or a record's Analytics tab. If one is, name it; T-12-20-11 and T-12-20-13 then check it as Mark Marketing and Joe Mentor. If none is, report "could not run: no ranking on a member's surface". What would make the check possible: an analytics author at the Association places a ranking panel (an existing ranking metric, or a new one using the ranking measure) on the *My home page* dashboard, which draws Chapter Analytics; the check is then run as Mark Marketing, Joe Mentor and an administrator; then the panel is removed. The nightly reset keeps every metric and page (`KEEP_TABLES`: `analytics_metric`, `analytics_page`), so the panel stays until removed, and every trainee sees it on the home page while it is placed. It can be undone, so rule 7 makes it go and report; it is not in this sitting because no brief has named the panel, and the coordinator should name it for the next sitting.

**T-12-20-10 · 129, the switch off.** Go and report (a switch on the test system, undone by switching back). About 3 minutes.

On `/setup`, find **Campaign list screens** (`CAMPAIGN_LIST_SCREENS`). Expected before, as read on 12-19-26: On, a stored value ("Deployment says false · override says true"). Write down what it reads. Set it Off, with the Reason `#129: the older Lists screens, for one check; set back at once`. Report the message shown after Save, word for word.

## As `mark.marketing@bma.test` (Mark Marketing)

`uv run python scripts/tester/browser.py as mark.marketing@bma.test`

**T-12-20-11 · 129, the three older Lists screens; and 133 as the Analytics team.** Go and report (read only). About 12 minutes.

`open /campaigns`, the Lists screens: the list of lists, one list's members, and that list's versions. Expected on each: the shared toolbar with **Filter** and **Clear**, nothing below the grid, no count chips, no pager (the list scrolls). Screenshot each.

Then `open /`, Chapter Analytics. If T-12-20-9 named a ranking there, expected: it is shown, if T-12-20-7 found Mark Marketing on a team named in *Analytics — view* or *Analytics — author*; it is withheld, with no empty box, if he is not. Otherwise write down the panel titles only. Screenshot.

## As `tester.admin@bma.test` (Tester Admin) — second visit

`uv run python scripts/tester/browser.py as tester.admin@bma.test`

**T-12-20-12 · 129, the switch back.** Go and report. About 3 minutes.

On `/setup`, **Campaign list screens**: set it back exactly as found at T-12-20-10. If T-12-20-10 found On as a stored value, set it **On** with the Reason `#129: set back after the check`. Never use **Reset to deployment value** for it: the deployment value is false, which would leave the training system on the older screens. Report the message and the value it now reads. Expected: On, stored.

## The coordinator, between the two visits (not the tester's)

At least 6 minutes after the time written down at T-12-20-6, the coordinator reads `doctl --context bma apps logs 1944c6a4-ac65-4982-bad1-d3f637d91fb5 delivery-worker --type run --tail 500` and the same for the component `web`, and tells the tester what it found, before T-12-20-13. Expected if the Association is enrolled with itself (T-12-20-5): in the worker, `courses: fetched 9 published courses from the central system (set …)`; in the web log, `courses: serving 11 courses from the central system (set …)` (the 9 imported and the repository's two test courses, which are always served beside them; the 11 is inferred from `courses/sync.py`, not seen). If neither line appears within 10 minutes of the switch, the repository's courses are being served (the central system named in the web address offers no courses, or this chapter is not connected): T-12-20-13 then checks only that nothing changed, and the report says the fetch was not seen.

## As `joe.mentor@bma.test` (Joe Mentor) — second visit

`uv run python scripts/tester/browser.py as joe.mentor@bma.test`

**T-12-20-13 · 145, step 3.2: the same courses, and the ticks survive.** Go and report (read only). About 8 minutes.

`open /courses/`. Expected: exactly the course titles and the count written down at T-12-20-2, no course added, none missing. Then Joe Mentor's record of his courses: expected, every course shows the same number of ticked steps as at T-12-20-2 (rollout step 3.2: "the Training center lists the same courses with the switch on as with it off, and a trainee's ticks survive the switch"). Open one course he has ticked and report that its ticked steps still show ticked. Screenshot both. If T-12-20-9 named a ranking on Chapter Analytics: `open /` and report whether Joe Mentor sees it; expected withheld, with no empty box (Doug's ruling 133.5: "only the Analytics team and administrators see named rankings.").

If the list or the ticks differ, report every difference word for word, and the coordinator starts a short Tester Admin visit to set **Training courses — from the central system** Off again with the Reason `145 step 3.1: set back, the check failed`.

**T-12-20-14 · 122, the reference on the Send button (go A).** Ask. About 8 minutes.

`open /mentorsessions`. Open Help (F1), **Report a defect**. Without go A: read the form, close it unsent, and report "could not run: no go". With go A: fill the title and **What happened?** with `Tester sitting 12-20-26: a check of #122, the reference on the Send button; please ignore.` and urgency **It can wait** (on 12-19-26 the form refused a first press without an answer: "Answer at least one of the three questions."). Press Send. Expected, within 6 seconds, the Send button reads `Sent, reference XXXXXXXX ✓`, with an eight-character reference in place of the Xs; if sending takes longer, `Saved, waiting to send ✓` (`frontend/shared/reportform.js`; `CHANGELOG.md` 0.505.0). Expected: the form stays open (`UI-STANDARDS.md` UI-18, Doug's 122.6: "keep the form open until Close."). Wait 10 seconds and report that it is still open; then press **Close** and report that it closes. Report the button's words word for word and the reference. Then **My reports**: expected, the same reference listed, Problem, New, today's date. Screenshots of the button and of My reports. Name the queue it reached, from T-12-20-5.

## As `mentor.admin@bma.test` (Mentor Admin)

`uv run python scripts/tester/browser.py as mentor.admin@bma.test`

**T-12-20-15 · 142, the hold test's marker.** Go and report (read only). About 4 minutes.

`open /mentoradmin`, the profile **Wally Walrus**, the field **Personal interests**. Expected: `Hold test 12-19-26` (set 12-19-26 16:37 UTC; HANDOVER, Live changes, 142 hold test). Fail: `Fictional sandbox mentor — training data only.`, which would mean the CRM was restored despite the hold. Report the text word for word. Screenshot. Change nothing.

**T-12-20-16 · 122 (a), a profile whose sign-in setup did not complete.** Go and report (read only). About 5 minutes.

In Mentor Administration, read **Login faults**, then the History tab of every Approved or Active profile that has no CRM sign-in. Look for a row ending `login provisioning did not complete`. On 12-19-26 no such profile existed (checked: Marcus Ellery, Wally Walrus, Curtis Boyle, Dmitri Sokolov, Gordon Whitfield, Helena Vance, Marta Delgado, Nina Barsotti, Priya Raman, Ray Okonkwo), and Login faults read "No open login faults.". Expected the same today, because the CRM is the same data plus the changes of 12-19-26. If none exists: report "skipped: no profile whose login setup did not complete", and save nothing. Making such a profile would mean a save that may try the sign-in set-up for the first time and could create a CRM account, so it is not done here; it is a question for Doug, not a check. If one exists: report its name and stop; the two saves of the 12-19-26 brief (its check 22) need the coordinator's brief naming that profile.

**T-12-20-17 · 125, Sally Sponsor typed Member.** Go and report (a save on a training record, undone by the 12-21-26 reset). About 5 minutes.

In Mentor Administration, the profile **Sally Sponsor**. Write down its **Type** and status. Expected: Type Mentor (or blank, which counts as Mentor). Set **Type** to Member and Save. Report the message word for word. (On 12-19-26 a save of a mentor who already has a sign-in showed "Saved. Setting up the mentor's login…" though nothing was set up, a known fault held for the next release, `QUEUE.md` topic 133; report it if seen, as known.) If Sally Sponsor has no profile, report it and skip T-12-20-18.

## As `sally.sponsor@bma.test` (Sally Sponsor)

`uv run python scripts/tester/browser.py as sally.sponsor@bma.test`

**T-12-20-18 · 125, My Profile as a member typed Member.** Go and report (read only). About 5 minutes.

`open /mentorprofile/`. Expected: Contact information, Personal details and Personal interests are shown; there are no mentoring sections and no website preview (`prds/my-profile-plan.md`, sections follow the member's own record). Write down every section heading. Screenshot. The nightly reset of 12-21-26 at 09:00 UTC sets her Type back to Mentor; until then she is left out of every mentoring screen (Assign, Available Mentors), by design.

## End

**T-12-20-19.** `uv run python scripts/tester/browser.py stop`. About 1 minute.

## Check list, in the brief's order

1. 142 hold test, morning half: T-12-20-1 (coordinator), T-12-20-4, T-12-20-15.
2. 145: T-12-20-5 (History line), T-12-20-2, T-12-20-6, T-12-20-13 (step 3.1 and 3.2).
3. 122: T-12-20-14 (ask, go A); 122 (a): T-12-20-16 (skipped if no such profile).
4. 129: T-12-20-10, T-12-20-11, T-12-20-12.
5. 125: T-12-20-17, T-12-20-18 (Sally Sponsor).
6. 133 named rankings: T-12-20-3, T-12-20-8, T-12-20-9, and the ranking parts of T-12-20-11 and T-12-20-13.
7. 124 task 1: T-12-20-7 (the Association only).

## Times

Coordinator, step 0: 10 minutes. Tester: Joe Mentor 13 (with the start), Tester Admin 46, Mark Marketing 14, Tester Admin 5, Joe Mentor 18, Mentor Admin 16, Sally Sponsor 7, end 1: 120 minutes, of which about 5 are sign-ins. The 6-minute wait for the course fetch falls inside Mark Marketing's visit and the second Tester Admin visit. Total about 2 hours 10 minutes; the tester's part, started at 10:15 UTC, ends about 12:15 UTC (07:15 Cleveland time).

## Not in this sitting

- **142, the morning after the hold:** on 12-21-26 after 10:15 UTC, check the reset resumed (both logs show a restore; Wally Walrus's text reads "Fictional sandbox mentor — training data only."; Sally Sponsor's Type reads Mentor again).
- **124 task 1 on Cleveland's production, Boston and Lakeside:** see T-12-20-7; needs Doug.
- **133, a ranking placed on Chapter Analytics for the check:** see T-12-20-9; the coordinator names the panel for the next sitting.
- **122 (a) with a profile whose login setup did not complete:** none exists on the training data; making one needs Doug's ruling.
- **141, the list engine's live check** (`CAMPAIGN_LIST_QUERY`): on a branch, not released.
- **145 step 2 (`bma-central`) and the guide walk on the Association's test central system:** step 2 needs its runbook and Doug's go.
- **134, the full feedback send:** needs Tess Tester with a client whose address receives mail.

## Doug's, with the reason (rule 9)

- **D124 · 124 task 1:** reading *Analytics — view*, *Analytics — author* and the Analytics team's members on Cleveland's production, Boston and Lakeside. Reason: the tester's browser reaches only the Association, and only Doug holds an administrator sign-in on those systems.
- **D122a · 122 (a):** whether to make a profile whose login setup fails, so the repeat-failure rule can be seen. Reason: the save could create a CRM account, which needs his ruling.

## What the tester reports

Short, in this order: each check by its id (T-12-20-2, …): passed, failed, skipped or could not run and why; for each failure the expected and the seen text, word for word; the values written down at T-12-20-2, 4, 5, 6, 7, 8, 10, 12, 13, 14, 15 and 17; every refused sign-in with its exact message; each refusal by the permission check, in one line; the full path of every screenshot; anything for Doug in the form of `coordination/coordinator.md`, "Asking Doug". It confirms the sitting ended with `stop`, and lists the training records changed (Sally Sponsor's Type; a tick on Joe Mentor's record if go B was used; one defect report if go A was used) and the two settings changed (*Training courses — from the central system* On; the hold cleared).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-20-26 01:56 | Claude (Claude Code, helper 000-sitting-12-20-plan) | First version: one sitting for 12-20-26 at 10:15 UTC, a coordinator's step 0 (the hold test's two logs), 17 tester checks and the end step in seven sign-ins; each check marked go and report or ask by rule 7; go A (one defect report, not covered by 122.4) and go B (a lasting course tick, only if Joe Mentor has none) to ask; Sally Sponsor named for topic 125 because no training sign-in has a profile typed Member; 124's other three systems and 133's ranking placement named as Doug's or the next sitting's. |
