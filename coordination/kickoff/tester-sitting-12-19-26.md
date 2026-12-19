# The tester sitting of 12-19-26

Last Updated: 12-18-26 23:28 · Revision 0.1 — change log at the end.

One tester sitting, on 12-19-26, under `coordination/coordinator.md`, "Staying responsive" rules 9 and 10: every live check owed to the tester, in one sitting. It covers the first morning of the Association's nightly reset (topic 142), the two live checks owed by release 0.503.7 (topics 133 and 142), and the checks still owed from the sitting of 12-18-26 (topics 115, 122, 123, 125, 129, 133, 135, 136, 141). Every check runs on the Business Mentors Association's system, https://apps.businessmentorsassociation.org/, in the tester's own browser (`coordination/tester.md`). Sources: `coordination/sittings/2026-12-18-report.md`, `coordination/sittings/2026-12-18-verdicts.md` (its section "Checks for the next sitting"), `coordination/QUEUE.md` 2.9, `coordination/HANDOVER.md` 8.0, `CHANGELOG.md` 0.503.6 and 0.503.7, and `OPEN-ITEMS.md` #115, #122, #133, #136, #141 and #142.

## The line the coordinator types

Role: tester. Topic: the sitting of 12-19-26. Model: Opus. Read `coordination/helper.md`, `coordination/tester.md`, then this file, `coordination/kickoff/tester-sitting-12-19-26.md`, and begin.

## When

- **Not before 10:15 UTC on 12-19-26 (05:15 Cleveland time).** For the first time, the Association's CRM is reset to its clean copy at 09:00 UTC and the applications' own database at 10:00 UTC (topic 142, task 6). Every test record made before then is gone, including everything the sitting of 12-18-26 changed. A check below never relies on a record made on an earlier day.
- **Only after step 0 below**, the coordinator's read of the two logs.
- **Expected length:** about 2 hours 30 minutes, with eight changes of sign-in.

## The goes in words

README rule 5: a change to a live system needs Doug's go in words for that change.

- **Go 1, the training saves.** The checks marked **(save, go 1)** save on training records only, and the next morning's reset puts every one of them back. The list, exactly: a session's Status set to Completed with a next session date and time, after one press of Save expected to be refused (check 15); Joe Mentor's primary phone replaced in My Profile (check 17); two saves of one mentor profile in Mentor Administration (check 22); a training sign-in's Type set to Member (check 23). The coordinator asks for one go covering exactly that list, and names check 23's sign-in in it: "Sitting 12-19: go for the training saves; Type Member on ‹sign-in name›." Without it, do the read-only part of each check, mark the save "could not run: no go", and go on.
- **Go 2, a defect report sent (check 18).** Sending a report puts it in the production central system's report queue, which people read. It needs its own go: "Sitting 12-19: go to send one test defect report." Without it, the report form is opened, read and closed unsent.
- **Covered by the standing approval, no go asked.** Two setting changes at System Settings, as Tester Admin: re-saving **CRM database user** with its value unchanged (check 1), and switching `CAMPAIGN_LIST_SCREENS` off and back on as found (checks 5 and 9). Each can be undone and changes nothing that lasts. The ruling: `coordination/coordinator.md`, "Staying responsive" rule 7: "Doug approves in advance, in these words, every step that can be undone or changes nothing: restarts, dry runs, read-only checks, repeat checks, and work on unmerged branches. For those, the coordinator follows its own recommendation and reports afterward in one line." The sitting of 12-18-26 ran topic 141's three setting saves under the same rule. If the coordinator judges that the switch at checks 5 and 9 needs Doug's go, because the Association is also the training system, it asks before the sitting.

## The accounts

Copied from `coordination/tester.md` revision 1.0. Training sign-ins (`training/association-training-guide.md`, section 4): `joe.mentor@bma.test` (Joe Mentor), `kitty.cat@bma.test` (Kitty Cat), `mentor.admin@bma.test` (Mentor Admin), `partner.manager@bma.test` (Partner Manager), `sally.sponsor@bma.test` (Sally Sponsor), `mark.marketing@bma.test` (Mark Marketing). The tester's own: `tester.admin@bma.test` (Tester Admin, administrator screens only); `tess.tester@mentorsassociation.org` (Tess Tester) is not needed in this sitting.

**A refused sign-in is a finding for topic 142.** The reset puts every sign-in back as it was at the capture of `2026-12-18_045435` (UTC). A refused sign-in may mean its password at the capture differs from the one in the credential file. Stop that account's checks, report the sign-in and the exact message, and go on with the next account.

## Why this order

Tester Admin goes first, because check 5 switches a setting that Mark Marketing's check 6 needs, and Tester Admin switches it back straight after (check 9), so the training system runs with the older screens for minutes, not hours. The rest goes one account at a time. Mentor Admin comes last but one, because check 23 changes a training sign-in's Type, and that sign-in is then signed in to last.

## Step 0 — before the sitting: the coordinator's reads (not the tester's)

The tester cannot read either log: its browser reaches only the Association's applications, and it has no shell on the servers. The coordinator reads both, in its own terminal, before the sitting starts:

- **The CRM server's log,** `/var/log/cbm-sandbox-reset.log` on 104.131.180.52, by one ssh read with Doug's key (`~/.ssh/crm-bma`; at most one connection every few minutes, `prds/141-crm-database-access-plan.md`). Expected, from `scripts/sandbox/reset_crm_sandbox.py`, at about 09:00 UTC on 12-19-26: `reset: baseline of 2026-12-18_045435, … record tables`; `reset: date shift: 0 whole week(s) since the capture of …, 0 day(s)` (less than seven days have passed, so no date moves); `reset: importing the golden record tables`; `reset: daemon resumed`; `reset: complete`. Any line with `HELD`, `SKIPPED`, `NOT POSSIBLE` or `NOT shifted` is a finding.
- **The worker's log,** the component `delivery-worker` of the application `bma-intake` (`1944c6a4-ac65-4982-bad1-d3f637d91fb5`, doctl context `bma`), read with `doctl apps logs`. Expected at about 10:00 UTC: `training-sandbox reset cleared N rows`. A line `training-sandbox reset HELD tonight`, `SKIPPED tonight` or `failed` is a finding.

If either log shows the reset did not run, the coordinator still starts the sitting: the reads at checks 7, 12, 13, 14 and 19 then report what is there, and the rest is unaffected.

## As `tester.admin@bma.test` (Tester Admin) — first visit

`uv run python scripts/tester/browser.py start --as tester.admin@bma.test`

1. **T141-2 · 141, the connection message.** `open /setup`. Read the six rows of the CRM database connection settings and report each value. Expected: **CRM database address** 10.108.0.2, **CRM database port** 3306, **CRM database name** espocrm, **CRM database user** cbm_reader, the password reads "set", **CRM database query time limit** 10 s. Then re-save **CRM database user** with its value unchanged (`cbm_reader`) and the reason `#141: check the connection again after the password`. Expected message: "Connected, encrypted and read-only. This user can read N tables." Report the message word for word, and N. Then the History tab: the password's row reads "(secret set)" and nothing more. Never open the password pop-up. Standing approval (rule 7): the value is unchanged. If any row differs from the expected value, change nothing and report every row.
2. **S5 · 133, the readiness card.** On `/setup`, the Marketing Management readiness card. Expected: it reads ready, and no line names `CEngagement.referringPartners` as missing. Read only.
3. **T135-5b · 135 (5), loading on scroll.** On `/setup`, Settings history: `scroll` to the end. Expected: the count of rows loaded rises past 100 (the page loads 100 at a time, `setup/frontend/app.js`, `HISTORY_BATCH`). If the whole history is 100 rows or fewer, report "could not run: too few rows" with the count. Read only. The nightly reset keeps Settings history (`core/sandbox_reset.py`, `KEEP_TABLES`).
4. **S3c-1 · 133, named rankings, as an administrator.** `open /`, the home page's Chapter Analytics panel. Write down each ranking whose rows name people (for example a list counted "8 mentors"). An administrator sees named rankings (Doug's ruling, 12-18-26: "133: only the Analytics team and administrators see named rankings."). Screenshot. Read only.
5. **T129-6a · 129, the switch off (setting, rule 7).** On `/setup`, find `CAMPAIGN_LIST_SCREENS`. Write down its value and where it comes from (a stored value or the deployment value). Set it off, with the reason `#129: the older Lists screens, for one check; set back at once`. Report the message shown after Save, word for word.

## As `mark.marketing@bma.test` (Mark Marketing)

`uv run python scripts/tester/browser.py as mark.marketing@bma.test`

6. **T129-6 · 129, the three older Lists screens.** `open /campaigns`, the Lists screens: the list of lists, a list's members, and a list's versions. Expected on each: the shared toolbar with **Filter** and **Clear**, nothing below the grid, no count chips, no pager (the list scrolls). Screenshot each. Read only.
7. **T142-1 · 142, the applications' half of the reset.** Submission Admin (`open /ops`). Expected: no row `f7773152` (the info@ mail captured at 18:30 on 12-18-26), because the reset empties the submission tables. Any row listed must have arrived after 10:00 UTC on 12-19-26: report each row's reference, form and arrival time. Read only. This replaces the verdicts' check T142-14, which the reset makes impossible.
8. **S3c-3 · 133, named rankings, as a member of the Analytics Admin Team.** `open /`, Chapter Analytics. Expected: the rankings written down at check 4 are present. Read only.

## As `tester.admin@bma.test` (Tester Admin) — second visit

`uv run python scripts/tester/browser.py as tester.admin@bma.test`

9. **T129-6b · 129, the switch back (setting, rule 7).** On `/setup`, set `CAMPAIGN_LIST_SCREENS` back exactly as found at check 5 (its value; or "Reset to deployment value" if check 5 found the deployment value), with the reason `#129: set back after the check`. Report the message and the value it now reads.
10. **T123-1b · 123, the narrower widths (only if the browser can change its width).** `scripts/tester/browser.py` opens a fixed window 1440 pixels wide and has no command to change it (checked 12-18-26: its commands are start, as, open, click, press, scroll, attrs, fill, choose, wait, text, shot, status and stop). The tester needs a command such as `uv run python scripts/tester/browser.py width 900`, which sets the window's width in pixels (Playwright's `set_viewport_size`). It does not exist yet; building it is the coordinator's to arrange. If it exists: the home page at 900 pixels shows one row of applications, with the overflow under **More ▾**; at 600 pixels one **Applications ▾** stands in place of the row (below 720 pixels). Never two rows. Do the same as Joe Mentor (check 16) and Mark Marketing (check 8). Screenshot each. Read only. If not: "could not run: no width command".
11. **T135-1b · 135 (1), saved column widths (only if the browser can drag).** The same tool has no drag command; the tester needs one such as `drag ‹column heading› ‹pixels›`. If it exists: `/users` and the Contacts directory (`/directory`): drag a column's edge wider, then reload. Expected: the rows still show, at the new width. If not: "could not run: no drag command".

## As `kitty.cat@bma.test` (Kitty Cat)

`uv run python scripts/tester/browser.py as kitty.cat@bma.test`

12. **T142-2 · 142, a record changed the evening before is back.** `open /assignments`, the engagement **Quarry Street Coffee**. On 12-18-26 the sitting assigned it to Joe Mentor, declined it, and reassigned it to Matt Mentor (Pending Acceptance). Expected: it is not assigned to Matt Mentor and does not read Pending Acceptance from that reassignment. Report its status and mentor as seen. Its History tab: no row dated 12-18-26. Read only.

## As `joe.mentor@bma.test` (Joe Mentor)

`uv run python scripts/tester/browser.py as joe.mentor@bma.test`

13. **T142-3 · 142, the session and the dates.** `open /mentorsessions`, the **Copperkettle** engagement, the session of Nov 21. Expected: it is not Completed (the sitting of 12-18-26 saved it Completed), and it is still dated Nov 21: on the first morning the shift is zero weeks, so every date is the capture's. Report its status and date. Read only.
14. **T142-4 · 142, the other changes of 12-18-26 are gone.** Copperkettle's Details tab: **Go To Market Date** is not Mar 1, 2026 (report what it holds). `open /ambassador`, My activity: no report logged on 12-18-26. `open /mentorprofile/`, **Client Preferences**: not "Tester sitting 12-18-26: prefers early-stage clients." Report each value. Read only.
15. **S3b-2 · 133, the calendar note with a time chosen, and a date without a time refused (save, go 1).** Release 0.503.7. Client Management, Copperkettle, the Nov 21 session, Edit. Set Status Completed. Set the next session date one week ahead and leave the time empty; press Save. Expected: Save is refused, with a line under the field such as "Choose a time for Next session, or clear its date.", and not "Session saved ✓". Write the line down word for word. Then open the time box from the keyboard (Tab to it, then Enter); report whether it opens, and run `attrs` on it to report how it is named. Pick 10:00 AM and press Save. If a Send invitation pop-up appears, report its words and press its main action. Expected: it saves, and the message says the calendar event was not made because the address "is an invented training address (on bma.test)". Fail: `invalid_grant`, or "re-save to retry". Write the message down word for word. Screenshot.
16. **S3c-2 · 133, named rankings, as a member.** `open /`, Chapter Analytics. Expected: none of the rankings written down at check 4, and no empty box in their place. Screenshot. Read only.
17. **T136-4b · 136, Replace with a new number (save, go 1).** `open /mentorprofile/`, the phone list. Read the primary phone first. Replace it with `216-555-0143`; if the primary already reads (216) 555-0143, use `216-555-0144`. Expected: the new number is primary, and the old one is listed as ended. Report both as shown.
18. **T122-b · 122 (b), the defect report names each box typed in.** Release 0.502.0. On Client Management, type a word in any labelled box (for example a search box), then press Tab. Open Help, **Report a defect**. Read the report form: report the count of steps it says will be sent, and whether it names anything else. The form shows only the count (#122, 12-17-26), so the words "Typed in ‹label›" can be read only in a sent report, at the production central system, an address the tester's browser refuses. With go 2: fill the form's required boxes with `Tester sitting 12-19-26: a check of #122 (b); please ignore.` and send it; report the reference shown. Without go 2: close the form unsent. Either way, reading the sent report's trail is not the tester's (see "Doug's, with the reason").

## As `partner.manager@bma.test` (Partner Manager)

`uv run python scripts/tester/browser.py as partner.manager@bma.test`

19. **T142-5 · 142, a contact detail added the evening before is gone.** `open /partnersessions`, the partner contact **Terrence Boyd**, the Edit pop-up's email list. Expected: no `tester.sitting.136@bma.test` (added on 12-18-26 with a planned end of 12-19-26). Read only; close with Escape. The planned end itself can no longer be seen taking effect: the reset removed the address first.
20. **T136-1b · 136, the Edit pop-up after a list action, and the Contact type chip.** A partner contact's Edit pop-up: type a word in a box, open **Correct** on a phone row, then **Cancel**. Expected: the Edit pop-up opens again with the typed word still there. Also report whether the **Contact type** field shows an empty, unlabelled chip: the fault is recorded (#136, 12-18-26) and not repaired in any release, so it is expected still to show. Close with Escape; nothing is saved. Read only.

## As `sally.sponsor@bma.test` (Sally Sponsor)

`uv run python scripts/tester/browser.py as sally.sponsor@bma.test`

21. **T136-2b · 136 and 115, Funder Management after the grant.** The code repair is in 0.503.6, and the Sponsor Manager Role was given session access on the Association at 12-18-26 23:09 (Doug's go: "115: give the Sponsor Manager Role the Partner Manager Role's session access, the Association first."). The nightly reset keeps the role table. `open /sponsorsessions`. Expected: no "That did not work" on load, and no message about the session field definitions. Open a funder record: it opens, with no "missing read access" message. A funder contact's Edit pop-up shows the four lists (emails, phones, companies, postal addresses), each with Add and a row menu. Report whether the Contact type chip is empty here too. Close with Escape. Screenshot. Read only.

## As `mentor.admin@bma.test` (Mentor Admin)

`uv run python scripts/tester/browser.py as mentor.admin@bma.test`

22. **T122-a · 122 (a), a repeated sign-in failure adds no History row (save, go 1).** Release 0.502.0, Doug's ruling 12-17-26. In Mentor Administration, find a profile whose status is Approved or Active, that has no CRM sign-in, and whose History tab already shows a row ending "login provisioning did not complete". Only such a profile: on any other, a save may try the sign-in set-up for the first time and could make an account. If none exists, report "could not run: no such profile" and save nothing. On that profile: change one plain text field to `Tester sitting 12-19-26: #122 (a), first save`, save; change it to `Tester sitting 12-19-26: #122 (a), second save`, save. Expected: the History tab shows two new rows naming the field, and neither ends "login provisioning did not complete", because the failure repeats word for word. Report the profile's name and the two rows word for word.
23. **T125-4 · 125, a member typed Member (save, go 1).** The training sign-in named in go 1 (suggested: Mark Marketing, whose checks are all done by now; Tess Tester is never used, she is the standing test member). In Mentor Administration, that person's profile: set **Type** to Member and save. Report the message. Then `uv run python scripts/tester/browser.py as ‹that sign-in›`, `open /mentorprofile/`. Expected: Contact information, Personal details and Personal interests are shown; there are no mentoring sections and no website preview. Screenshot. The next morning's reset sets the Type back.

## End

24. `uv run python scripts/tester/browser.py stop`.

## Not in this sitting

- **134, the full feedback send:** needs Tess Tester with a client whose address receives mail; Doug's choice of how to arrange it, then two saves with his go (QUEUE 2.9).
- **136, mail to a second address and from an ended address:** needs addresses that receive mail; every training address ends `@bma.test` and is refused.
- **142, the hold test:** after Doug reads the first morning's result (the plan's stop for task 6, `prds/142-association-baseline-plan.md`).
- **123's `system-overview` read and 137's look at Cleveland's production:** the tester works only on the Association unless Doug names another system.
- **133 (8) and the nine disabled buttons in Mentor Administration:** decisions for Doug, not checks.
- **133's named breakdowns** (`fix/133-named-breakdowns`, release 0.503.8): not released; waits on Doug's yes.

## Doug's, with the reason (rule 9)

- **D142 · 142:** reading the first morning's result, from the coordinator's log reads (step 0) and checks 7, 12, 13, 14 and 19, before the hold test. Reason: the plan names it as his stop for task 6.
- **D122b · 122 (b):** reading the sent defect report's trail at the production central system, if go 2 was given: it should hold one line "Typed in ‹the box's label›" and never the word typed. Reason: the tester's browser refuses every address but the Association's applications. The coordinator may read it instead if it has another way in.
- **D123 · 123:** reading the home page's guide, `my-settings.md` and `analytics-guide.md` before they are published. Reason: a person's judgement of how the guides read.
- **D129 · 129:** the review of the helpers' judgement calls from the release review of 12-14-26. Reason: a person's judgement; they are choices, not exact matches.
- **D137 · 137:** a pass with a screen reader. Reason: the tester's browser has no screen reader; it needs a person listening to how the panel reads.

None of the 23 tester checks needs Doug's own mailbox, his account or a password the sign-in script lacks. Checks 10 and 11 need a browser command that does not exist yet.

## What the tester reports

Short, in this order: each check by its id (T141-2, S5, …): passed, failed, or could not run and why; for each failure the expected and the seen text, word for word; the values written down at checks 1, 4, 5, 9, 12, 13, 14, 15, 17, 18, 22 and 23; every refused sign-in with its exact message (a finding for 142); the full path of every screenshot; each refusal by the permission check, in one line; anything for Doug in the form of `coordination/coordinator.md`, "Asking Doug". It confirms the sitting ended with `stop`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-18-26 23:28 | Claude (Claude Code, helper 000-tester-sitting-12-19) | First version: one sitting for 12-19-26 after the first nightly reset, 23 tester checks and the end step, a step 0 of log reads for the coordinator, ordered for eight changes of sign-in; go 1 for four training saves, go 2 for one defect report; two setting changes under the standing approval (rule 7, quoted); five items marked Doug's with the reason. |
