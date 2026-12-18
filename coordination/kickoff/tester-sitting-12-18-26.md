# The tester sitting of 12-18-26 (morning)

Last Updated: 12-18-26 00:56 · Revision 0.2 — change log at the end.

One tester sitting, the morning of 12-18-26, under `coordination/coordinator.md`, "Staying responsive" rules 9 and 10: every live check that waits on the tester, in one sitting. It covers topic 142's proof of the clean copy, every topic whose status is Testing (123, 125, 126, 127, 128, 129, 134, 135, 136, 137), and topic 133's checks. Every check runs on the Business Mentors Association's system, https://apps.businessmentorsassociation.org/, in the tester's own browser (`coordination/tester.md`).

## The line the coordinator types

Role: tester. Topic: the sitting of 12-18-26. Model: Opus. Read `coordination/helper.md`, `coordination/tester.md`, then this file, `coordination/kickoff/tester-sitting-12-18-26.md`, and `coordination/kickoff/142-proof-tester-brief.md`, and begin.

## When, and the two goes in words

- **Start:** 12-18-26, 09:00 local time, once Doug's go for the proof's reset is on record. **Expected length:** about 3 hours 45 minutes: the proof about 75 minutes, the rest about 2 hours 30 minutes, with eight changes of sign-in.
- **Go 1, the proof (topic 142):** "142: go for the proof's reset." It covers only what `coordination/kickoff/142-proof-tester-brief.md` lists under "Doug's go". If it is not on record by 10:00, do parts 1 and 2 below, skip part 3 (the proof's changes), and go on to parts 4 and 5.
- **Go 2, the training saves:** README rule 5 makes every save on the live system a change that needs Doug's go in words. The checks marked **(save)** below save on training records only: a session saved Completed, an ambassador report, two field values, an assignment, a decline and a reassignment, a second email address and its planned end, a phone replaced in Joe Mentor's own profile, and one Send press that is expected to be refused. The coordinator asks for one go covering exactly that list: "Sitting: go for the training saves." Without it, do the read-only part of each check, mark the save "could not run: no go", and go on.

## The accounts

Training sign-ins (`training/association-training-guide.md`, section 4): `joe.mentor@bma.test`, `kitty.cat@bma.test`, `mentor.admin@bma.test`, `partner.manager@bma.test`, `sally.sponsor@bma.test`, `mark.marketing@bma.test`. The tester's own: `tester.admin@bma.test` (administrator screens only) and `tess.tester@mentorsassociation.org`. A refused sign-in: stop that account's checks, report the sign-in and the exact message, and go on with the next account.

## Why this order

The proof's step 12 empties the application's own tables (`core/sandbox_reset.py`, `RESET_TABLES`), among them `login_integrity_fault`, `analytics_page`, `audience_list`, `import_template` and `feedback_send`. Every check that reads those tables runs in part 2, before the proof's changes. Every check that saves runs in parts 4 and 5, after the proof, so the proof's final comparison (its step 15) is not disturbed and nothing saved is reset away. The CRM-only reads also run after the proof, on the clean copy.

## Part 1 — the proof, read-only half (Tester Admin)

1. **P1 · 142:** the proof's steps 1 to 5 from `coordination/kickoff/142-proof-tester-brief.md`, exactly as written there.
2. **T123-2 · 123 · as `tester.admin@bma.test`:** open `/analytics`, Manage, the Pages list. Find the page `system-overview`. Report whether it is tagged *customized*, and whether it holds a panel named "Items awaiting processing" or a list panel whose *Visible to* is empty. Pass: not customized, or customized with neither. Read only.

## Part 2 — application data the proof will empty (before go 1 is used)

3. **S4 · 129 · as `mentor.admin@bma.test`:** `open /mentoradmin`, the **Login faults** tab. Pass: the grid opens filtered to the faults nobody has acknowledged; the toolbar label reads "Filtered by" with Acknowledged: No (word for word as seen), and pressing **Clear** shows more rows or the same count. Report both counts. Screenshot. Read only.
4. **T129-2 · 129 · as `mark.marketing@bma.test`:** `open /campaigns`, the three Lists screens (the list of lists, a list's members, a list's versions). Pass: each has the shared toolbar with Filter and Clear, nothing below the grid, no count chips, and no pager (the list scrolls). Read only.
5. **T135-3 · 135 · as `mark.marketing@bma.test`:** Marketing Management, Imports, the Templates and History grids. Report whether each has a search box and whether it has a Filter button. Expected as built: search, no Filter. Read only; the outcome is reported, not judged.
6. Sign in again as `tester.admin@bma.test` for part 3.

## Part 3 — the proof's changes (only with go 1 on record)

7. **P1 · 142:** the proof's steps 6 to 16 from `coordination/kickoff/142-proof-tester-brief.md`. Step 16's `stop` is replaced by `as kitty.cat@bma.test`; the worktree is removed at the end of the sitting.

## Part 4 — every Testing topic, by account

### As `kitty.cat@bma.test` (Client Administration)

8. **T128-1 · 128:** `open /assignments`. Find an engagement assigned to Joe Mentor in status *Pending Acceptance*; write down its name. If there is none: **(save)** Assign one unassigned engagement to Joe Mentor; write down its name; its status reads *Pending Acceptance*.
9. **T129-3 · 129:** the engagements grid: the shared toolbar (Filter, Clear); **Options ▾** holds Clear sort and Reset columns; nothing below the grid. Read only.

### As `joe.mentor@bma.test` (a mentor)

10. **S3a · 133, the session arrows:** `open /mentorsessions`, an engagement, a session, the session view. Run `attrs ‹` and `attrs ›` on the first session: neither is disabled or greyed (opacity 1, cursor pointer). On the first session press **‹**: the page says "This is the first session." On the last session press **›**: "This is the last session." Screenshot each. Read only.
11. **S3b · 133, the calendar note (save):** Client Management, an engagement, a session: set Status *Completed* with a next session date one week ahead, and save. Pass: it saves and the message says "no calendar event: … is an invented training address (on bma.test) …". Fail: `invalid_grant`, or "re-save to retry". Write down the message word for word.
12. **T128-2 · 128 (save):** the engagement written down at check 8. Pass: **Accept** beside the status word and a **Decline** button. Press **Decline**; the box "Reason" is Required; type `Tester sitting 12-18-26: a decline to check the decline.`; confirm. Pass: the status reads *Assignment Declined*.
13. **T127-1 · 127 (save):** Client Management, an engagement, the Details tab. Pass: a **Go To Market Date** field on the client's business profile and the client's birthday shown. Set Go To Market Date to `03-01-27`, save, reopen: the value is kept.
14. **T134-1 · 134:** the same engagement: open the Send feedback survey pop-up and screenshot it. **(save)** Press Send. Expected: refused in words, because Joe Mentor's training address has no mailbox; write the words down. The rest of 134's check (one open survey per client, the list of surveys sent, the Reminder for a new answer, a closing survey replacing an open one) needs a mentor with a real mailbox and a client: report "could not run", and whether Tess Tester has a client (check 31).
15. **T126-1 · 126 (save):** `open /ambassador`, Log an activity. Pass: a **Social media platforms** field with several choices, and a box labelled **Zipcode** on the title and phone row. Log one report: one platform ticked, Zipcode `44022`, the other required boxes as the form asks (write each value down). Pass: the report shows in My activity with its platform and Zipcode.
16. **T125-1 · 125:** the menu under Joe Mentor's name: **My Profile** above **My Settings**, and no My Profile in the header's row of applications. `open /mentorprofile/`. Pass: Contact information, Personal details (birthday, spouse name), Personal interests, the photo, the mentoring sections and the website preview; a line saying which fields fellow members see.
17. **T127-2 · 127 (save):** on My Profile, **Client Preferences**: type `Tester sitting 12-18-26: prefers early-stage clients.`, save, reload: the value is kept; the website preview does not show it.
18. **T136-4 · 136 (save):** on My Profile, the phone list: **Replace** the primary phone with `216-555-0142`. Pass: the new number is primary and the old one is kept as ended.
19. **T123-3 · 123:** `open /`. Pass: panels My Events, Chapter Events, My Analytics, Chapter Analytics and Reminders; one **Options ▾** per panel; an empty panel takes one line; the header has **Public pages ▾** beside Directories and no Applications button; the menu under the name has **Log an activity**; no Ambassador Activity link in the bar. Screenshot.
20. **T129-4 · 129:** on the home page, the two analytics panels' tables do not sort, cannot be resized and have nothing below them (ruling GS12). Then an engagement's **Analytics** tab: a dashboard is drawn.
21. **T135-4 · 135:** `open /myemail`: the inbox grid has the shared toolbar and opens without an error.
22. **T136-3 · 136:** Client Management, an engagement, a client contact's Edit pop-up: four lists (emails, phones, companies, postal addresses), each with Add and a row menu. Read only; close with Escape.

### As `mentor.admin@bma.test` (Mentor Administration)

23. **T126-2 · 126:** Mentor Administration, Joe Mentor's record, the Ambassador tab: the report of check 15 is listed. Item 126 (4) says its new values are not drawn there: report what is shown.
24. **T125-3 · 125:** the roster: read the Type of the six training people and of Tess Tester. Report any typed **Member**. A member typed Member is needed for 125's check of a member who does not mentor (check 31).

### As `mark.marketing@bma.test` (Marketing)

25. **T123-4 · 123:** `open /`. Pass: **Marketing ▾** in the header holds Analytics; the panels as at check 19, without My clients. Screenshot.
26. **T137-2 · 137:** Marketing Management, Leads: the Filter panel opens in the closed form (one list per filter); a filter whose value is blank on some records offers **Not set**.

### As `partner.manager@bma.test` (Partner Management)

27. **T136-1 · 136 (save):** `open /partnersessions`, a partner, a contact's Edit pop-up. Pass: the four lists with Add, Correct, Replace, End, Make primary, Remove. Press Remove on a row: refused in words for a non-administrator (write the words down; nothing removed). **Add** an email `tester.sitting.136@bma.test`, then **End** it with a planned end date of `12-19-26`. Pass: it is listed as current, with its planned end shown.

### As `sally.sponsor@bma.test` (Funder Management)

28. **T137-1 · 137:** `open /sponsorsessions`, the record list: **Filter** offers Status, with **Not set** among its choices.
29. **T136-2 · 136:** a funder contact's Edit pop-up shows the same four lists. Read only; close with Escape.

### As `tester.admin@bma.test` (administrator screens)

30. **T128-3 · 128 (save):** `open /assignments`, the engagement of check 8: status *Assignment Declined* with the reason of check 12. **Reassign** to Joe Mentor. Pass: status *Pending Acceptance* (ruling D10).
31. **T125-2 · 125:** `open /mentorprofile/` as Tester Admin, a sign-in with no member record. Pass: the page opens without an error and shows the sections stored on the Contact record, or says plainly that there is none; write down what it shows. If check 24 found Tess Tester or a training person typed Member, sign in as that account next and check: My Profile shows no mentoring sections and no website preview. Also report whether Tess Tester has a client in Client Management (for 134).
32. **T129-5 · 129:** `/users`, the accounts list, scrolled to the bottom: the toolbar stays in sight (ruling a); the email templates grid the same. `/analytics`, a ranked list: its count names what it counts ("8 mentors", ruling d).
33. **T135-1 · 135:** `/users` and the Contacts directory (`/directory`): drag a column wider, reload: the grid still shows its rows.
34. **T135-5 · 135:** the Contacts directory: scroll to the bottom; further rows load. If the list is too short to load more, report "could not run: too few rows".
35. **T137-3 · 137:** on the Mentors directory, Filter by Type: **Not set**; Mentor Administration's roster Filter opens in the open form. The keyboard: open Filter with Tab and Enter, close it with Escape. My Settings, text size **Larger**: the Filter panel still fits and reads. Set the text size back as found.
36. **T137-4 · 137:** `/setup`: find the saved setting `filter_forms`. Report whether it is listed and whether the page offers a way to clear it. Press nothing.
37. **T123-1 · 123:** the home page as Tester Admin: **System Admin ▾** in the header; Analytics under **Marketing ▾**. The three widths (1440, 900 and 600 pixels) need a window width that `scripts/tester/browser.py` has no command for: report "could not run: no width command" unless the tool offers one.

38. **T141-1 · 141, the tester's first part of the runbook page "141 — the CRM database connection settings"** (https://claude.ai/artifact/Vj3AUbeGeg9cmiH5PDxcFy), from `coordination/kickoff/141-connection-tester-brief.md`, "Before Doug: runbook section 1" (steps 1.1 to 1.14): first check every name on the runbook against `/setup` as seen; then, as Tester Admin at `/setup`, set **CRM database address** `10.108.0.2`, **CRM database name** `espocrm` and **CRM database user** `cbm_reader`, each with the runbook's reason; read **CRM database port**: it must read 3306. These three saves can be undone (Reset to deployment value) and nothing connects until Doug sets the password, so they run under the coordinator's standing approval (`coordination/coordinator.md`, "Staying responsive" rule 7), not under go 2. If any of the three already holds a value, or the password reads "set", change nothing and report every row. Report the three messages shown after Save, word for word, and the port. Never open the password pop-up.

## Part 5 — end

39. `uv run python scripts/tester/browser.py stop`; `git worktree remove ~/work/142-proof`.

## Not in this sitting

- **133, the Marketing Management readiness card reads ready at `/setup`:** after the next release, which carries the fix on branch `fix/133-readiness-link` (commit d97b8114).
- **136, mail to a second address and mail from an ended address:** needs addresses that receive mail; every training address ends `@bma.test` and is refused.
- **141, the runbook's step 3.11** (it signs in to the CRM server as root and reads the password file): held for the coordinator, not in the sitting; the tester never touches a credential file. Section 3's other steps follow Doug's section 2.
- **137 on Cleveland's production:** the tester works only on the Association unless Doug names another system for the check (`coordination/tester.md`).

## Doug's, with the reason (rule 9)

- **D123 · 123:** reading the home page's guide, `my-settings.md` and `analytics-guide.md` before they are published. Reason: a person's judgement of how the guides read.
- **D129 · 129:** the review of the helpers' judgement calls from the release review of 12-14-26. Reason: a person's judgement; they are choices, not exact matches.
- **D137 · 137:** a pass with a screen reader. Reason: the tester's browser has no screen reader; it needs a person listening to how the panel reads.

None of the 36 tester checks (the proof and 35 others) needs Doug's own mailbox, his account or a password the sign-in script lacks.

## What the tester reports

Short, in this order: the proof's report as `coordination/kickoff/142-proof-tester-brief.md` asks; then each check by its id (P1, T123-2, S4, …): passed, failed, or could not run and why; for each failure the expected and the seen text, word for word; the values written down at checks 8, 11, 12, 14, 15, 27 and 31; the full path of every screenshot; each refusal by the permission check, in one line; anything for Doug in the form of `coordination/coordinator.md`, "Asking Doug". It confirms the sitting ended with `stop`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-18-26 00:56 | Claude (Claude Code, helper) | Check 38 added: topic 141's runbook section 1 (three connection settings set and the port read as Tester Admin) under the standing approval; step 3.11 held for the coordinator. The end is step 39. |
| 0.1 | 12-18-26 00:54 | Claude (Claude Code, helper) | First version: one sitting for 12-18-26 morning, 38 numbered steps (the proof, 34 checks of the Testing topics, 133 and 129's Login faults, the end), ordered so that what the proof empties is read before it and what saves comes after it; three checks marked Doug's with the reason; a second go in words for the training saves. |
