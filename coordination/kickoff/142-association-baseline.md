# Kickoff prompt — the Association's system: test records removed, a new baseline, the nightly reset armed (design session)

Last Updated: 12-16-26 02:10 · Revision 0.1 — change log at the end.

Doug starts this design session by opening a new Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and typing: `Role: design session. Topic: 142-association-baseline. Read coordination/design-session.md, then coordination/kickoff/142-association-baseline.md, and begin.` The session reads everything below the line.

---

Role: design session. Topic: 142-association-baseline. Read coordination/design-session.md.

Operating mode: DETAIL.

## What this session is for

Doug wants three things done to the Business Mentors Association's system, which is the test system and the training system: the test records removed, a new baseline captured, and its nightly reset armed, with a decision on whether the reset also clears the applications' own database. A baseline is the saved state a reset returns the system to. This session analyses the three, gathers Doug's rulings and produces a plan. **It writes no application code and changes no live system: it deletes nothing, captures nothing and arms nothing.** Its one deliverable is a plan document, `prds/142-association-baseline-plan.md`, with Doug's rulings recorded word for word and, as its last section, "Tasks for the coordinator".

Work the way Doug works: one question per reply, each option with its benefit and its weakness, one recommendation with its cost, then stop. Use full terms, define any named thing before asking about it, and read the time from `date` for every reply. Never use a popup question widget. Whenever Doug is asked to read a document or a part of one, give its absolute path with the line, as a link he can open (his rule of 12-15-26).

The session that wrote this prompt is the coordinator. It assigns every version number and every `OPEN-ITEMS.md` number and merges to `main`. This session does not push, does not edit the root `CLAUDE.md`, `CHANGELOG.md`, `pyproject.toml`, `uv.lock`, `OPEN-ITEMS.md` or anything under `coordination/`, and works in the worktree `~/work/142-association-baseline-design` on the branch `design/142-association-baseline`, created from `origin/main` (never inside Dropbox). It never reads or prints a credential file (`.env`, anything under `~/.config/cbm-*`, anything under `.do/`); a read of the live system is done by a read-only helper, and only where Doug has said it may.

## The problem, in Doug's words

Doug, 12-16-26 02:10: "remove the test records from the Association's system, capture a new baseline, and arm its nightly reset, including whether the reset clears the applications' own database."

The last clause is a question he wants decided here, not an instruction: whether the nightly reset returns only the customer relationship management system (CRM) to the baseline, or the applications' own database as well.

## Facts established — verify any you build on

From the root `CLAUDE.md` (Deployment), `SANDBOX-RESET.md` (its section *A second training system*), the coordinator's handovers of 12-14-26 to 12-16-26 and this week's helper reports. The coordinator did not re-read the reset scripts for this prompt; read `SANDBOX-RESET.md` whole, the scripts under `scripts/sandbox/`, the worker's reset code (`SANDBOX_NIGHTLY_RESET`) and `training/demo-records.md` before relying on any.

**How the Association's system resets today**

- **It does not reset nightly.** The root `CLAUDE.md` says its CRM's restore runs on demand, by a script on Doug's desktop computer (`~/.config/cbm-bma/sandbox.sh restore`), so test records stay until someone restores it. It also holds the training data and is reached by the chapter demo website.
- **The other test system, crm-test, is the model, and it is to be shut down** once the Association is fully tested (Doug, 12-06-26; never upgraded). Its nightly reset runs in two halves: the CRM at 04:00 UTC by a scheduled job on its server, and the application's own Postgres database an hour later by the worker (`SANDBOX_NIGHTLY_RESET`). Between the two, application rows outlive the CRM records they point at.
- **What crm-test's reset keeps by design:** the CRM team's Entity Manager work (it lives in files and the reset rebuilds from it), the System Settings overrides (`app_setting`), roles, teams, email templates and the integration credentials. Whether each holds for the Association is to be read, not assumed.
- **Traps already met on crm-test** (the root `CLAUDE.md` and the coordinator's memory): a table or column newer than the baseline is emptied nightly, so a CRM change that adds one needs a seeder or a new baseline; after a restore the upload folder's owner must be the container's `www-data`, or attachment uploads fail; the application's database empties too, so a live check left half-finished overnight starts again.

**What the Association's system holds that a baseline and a reset must reckon with (as of 12-16-26)**

- **Version 0.494.0** of the applications, with every feature that can run switched on for functional testing (open item 131). Its System Settings held about 129 overrides on 12-15-26.
- **Record types and fields added to its CRM since the last baseline:** the Contact Detail record type (`CContactDetail`, 12-15-26) with 147 entries made by a conversion and two more by a live check; seven fields on the session record (`CSession`, 12-16-26). A restore to an older baseline would remove or empty these. The helper that built Contact Detail inferred, without checking, that a restore empties that record type, after which the nightly check of contact details would start every entry again with that night as its start date and lose every ended entry.
- **Settings switched on there for work in progress:** `CONTACT_ALL_ADDRESSES` and `CONTACT_DETAILS` (topic 136, since 12-15-26 01:49); a saved value for the removed setting `FILTER_FORMS`, now inert; `SESSION_INVITATIONS` and `FILTER_SEVERAL` are to be switched on there for Doug's reviews (topics 140 and 139).
- **Test records the coordinator knows of:** the people Mia Membertest and Noah Membertest (the second if open item 118's proof was run) with their sign-ins; three test defect reports; the email template "XX Practice"; the sign-in `pwtest.stop2`; the contact Bev Ahmadi of the partner Northgate Chamber of Commerce, whose primary address was changed to `bev.ahmadi.new@bma.test` with two other addresses; a contact "Lori Test 2" with a real person's address and a client engagement "Lori Test 2 — Intake 2026-12-11"; Doug's own contact; the events list's test record named in topic 138's plan. Open item 87 is the standing item for removing test records. **This list is the coordinator's knowledge, not a census:** the session should have a read-only helper list what differs from the training data, with Doug's leave.
- **The trainer's guide depends on this topic.** `training/association-training-guide.md` (topic 138, approved by Doug at revision 0.3) says its counts are "checked against the system as read on" a date, and are final only after the test records are removed and a baseline is captured. Its part two, the demonstration, assigns a mentor to Ember Lane Florists and relies on a restore to undo that. Read `prds/138-trainers-guide-plan.md`, facts 11 and 12 and ruling TG2.
- **The application's own database there holds more than test data:** the central report queue's link (`CENTRAL_REPORTING`), the settings overrides, each member's remembered grid filters and widths, course progress, the mail sync's cursors and captured mail, drafts. What a reset of it would cost is the heart of Doug's question.

**Rules that bind any plan here**

- **No account and no record is created by hand** in a chapter's system of record, and none removed by hand either without a script: a change to a live system is by script, dry run first, one at a time, each with Doug's go in words (`coordination/README.md`, rule 5; the root `CLAUDE.md`, Conventions).
- **The training sign-ins and their data** are made by the scripts under `scripts/sandbox/`; a person joins only through the registration form.
- **The Association's `/healthz` reports the environment as production,** because its CRM's address does not contain `crm-test`; anything in the reset code that decides "this is a sandbox" from that derivation must be read carefully.
- **crm-test's own encryption key is never rotated** because its reset restores data locked with it; whether the same holds for the Association once it resets nightly is a fact to establish.

## What to analyse

- A census of what on the Association's system is test data, training data, configuration and work in progress, and for each: kept in the baseline, removed before it, or re-created after each reset.
- What a baseline is made of for this system (the CRM's database, its files, the application's database or parts of it) and how one is captured and restored today, step by step, from the scripts.
- The question Doug named: the nightly reset with and without the application's own database, with what each costs a trainer, a tester and a live check that spans midnight; and whether parts of that database (settings, the central link) are kept either way.
- The order of the three jobs, when the reset runs (crm-test's is 04:00 UTC, which is 11:00 PM Eastern), how a night is paused, and how new CRM record types and fields reach the baseline from then on.
- What is lost for good by removing each test record, and what cannot be removed cleanly (a sign-in, a mailbox, an action history line).

## The deliverable

`prds/142-association-baseline-plan.md`: the problem in Doug's words, the facts with how each was verified, the census, the options considered, his rulings word for word, the chosen design, what is deliberately left out, and "Tasks for the coordinator" (each task: name, what it delivers, files touched, what it depends on, its switch if any, changes to a chapter's system with the dry run and the go each needs, checks, and where it stops for Doug). Any instruction Doug carries out by hand is written to his Step-by-Step Instructions standard.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 02:10 | Claude (Claude Code) | First version, written by the coordinator when Doug opened the topic. |
