# 142 — the second clean night: the morning proof of 12-22-26

Last Updated: 12-22-26 05:16 · Revision 0.1 — change log at the end.

Topic 142-association-baseline. Section 4 of `prds/142-association-baseline/second-clean-night-run-sheet.md` (revision 0.1), run against the new clean copy `2026-12-22_044404` captured by the night of 12-21-26 (`prds/142-association-baseline/second-clean-night-report-2026-12-21.md`, revision 0.3). Run by a tester session, read only, 10:13 to 10:16 UTC (05:13 to 05:16 Eastern), on the Business Mentors Association's system. Accounts: Joe Mentor (`joe.mentor@bma.test`) and Tester Admin (`tester.admin@bma.test`), in the tester's own browser. Times are UTC unless marked Eastern.

**Outcome: the proof passes.** The 09:00 UTC restore used the new copy and completed with no error; the 10:00 UTC application reset ran; every record the night set up is there. Two readings differ in wording from the sheet, neither a fault (Client Management lists eight engagements, not seven; the next session is nine days ahead, not about eight). Step 4.4 is owed on 12-28-26 or later. The Login faults read was skipped: it was before 12:00 UTC.

## Each check

**4.1 — the 09:00 UTC CRM reset. Passed.** `tail -n 40 /var/log/cbm-sandbox-reset.log` on the CRM server:

- `2026-12-22T09:00:01  reset: baseline of 2026-12-22_044404, 127 record tables`
- `2026-12-22T09:00:01  reset: the application's hold: no hold in force`
- `2026-12-22T09:00:01  reset: date shift: 0 whole week(s) since the capture of 2026-12-22_044404, 0 day(s)`
- `reset: truncated 0 post-baseline and 22 runtime table(s)`; `importing the golden record tables`; `restoring attachment files`; `rebuilding`; `Rebuild has been done.`; `date shift: 0 weeks: no date changed`; `daemon resumed`
- `2026-12-22T09:00:22  reset: complete`

No line of the 09:00 run contains `ERROR` (22 lines counted, 0 matching). Each line appears twice in the file; the run of 12-21-26 09:00 does the same, so this is how the log is written, not a second run. `status` at 10:14:28: `golden baseline captured 2026-12-22_044404`; `hold sentinel absent`; `the application's hold: no hold in force`.

**10:00 UTC application reset. Passed.** Worker log (`delivery-worker`), 12-22-26:

- `10:00:01 sandbox reset: cleared 90 rows across 33 tables`
- `10:00:01 training-sandbox reset cleared 90 rows`
- `10:00:02 sandbox demo links: 6 created, 0 present, 0 skipped`
- `10:00:04 sandbox demo lead codes: 0 set, 5 present, 0 skipped`
- `10:00:04 sandbox ready-made lists: 5 created`
- `10:00:04 sandbox demo import template: 1 created, 0 present`

**4.2 — Client Management as Joe Mentor. Passed, one difference in wording.**

- The list reads `8 engagements`. Seven are Joe Mentor's: four Active (Brightline Bakehouse, Copperkettle Brewing, Fernwood Landscaping, Halstead Print Works), one On-Hold (Nightjar Studios), two Completed (Marlow Pet Supply, Verdigris Ceramics), as the sheet expects. The eighth is `Ashgrove Cabinetry — Mentoring`, Active, assigned mentor Jim Beem, which Joe Mentor sees as co-mentor (the home page's My clients marks it `co-mentor`). **Differs from the sheet's "seven clients" only in that the sheet does not count the co-mentored engagement.**
- `Halstead Print Works — Mentoring`: **Active**.
- Next Session reads `Thu, December 31 — 10:00 AM` on all seven of Joe Mentor's engagements, Completed and On-Hold included; Ashgrove Cabinetry reads `—` (its client is not one of the twelve).
- `Brightline Bakehouse — Mentoring`, Overview: the callout `NEXT SESSION` / `Thu, December 31 — 10:00 AM` / `Open Session`, and under Session notes `UPCOMING` / `Thursday, December 31 — 10:00 AM` / `1 hour` / `Client Session` / `Scheduled`.
- Its Sessions tab, `Sessions 8`: one Scheduled, `2026-12-31 - Brightline Bakehouse`, `Dec 31, 2026, 10:00 AM`, and seven Completed, from `2026-10-13` back to `2026-04-16`. **The Scheduled session is nine days ahead, not "about eight"** (the night moved it to 12-31 on 12-21-26 UTC; the sheet's wording, not a fault).
- Home page Reminders (`8 reminders`): three `No contact for 70 days` rows shown and `Show 2 more clients with no contact`; Email `Waiting for your reply: Cash-flow forecast for the new oven`; Summary `Home page check — meeting summary (Dec 15): meeting summary to review`; Calls `Fall follow-up calls` / `2 calls to make`. **No "still marked Scheduled" row.**

**The twelve training clients: one Scheduled session each.** Read on screen for Joe Mentor's seven only (each shows `Thu, December 31 — 10:00 AM`). The other five belong to other mentors and were not opened as those mentors; the night's census of the new copy (report, step l1) counted 12 Scheduled client sessions, all `2026-12-31 15:00`, one per client. The restore this morning was from that copy.

**4.3 — the support administrator. Passed.** Step d5's dry run, read only: `ok       Admin … (support administrator, Doug Bower): exists … ; nothing made`; the two `differs` lines as before; `Dry run: nothing to make; differences above are left as they are.` As Tester Admin, User Administration (`23 accounts`) lists **Doug Bower, Active, Administrator, no team** (the support administrator; its address is not written here), beside the regular account of the same name and Tester Admin.

**Help → Release notes. Passed.** As Joe Mentor, the name menu → Help → Release notes lists `Week of Dec 14 to Dec 20, 2026`, `Week of Dec 7 to Dec 13, 2026` and `Week of Nov 30 to Dec 6, 2026`, each with `Executive note`.

**Login faults. Not run.** The sitting ended at 10:16 UTC, before 12:00 UTC, when the daily check fills the page again; an empty list earlier proves nothing (`coordination/tester.md`).

**4.4 — the first whole week. Owed** on 12-28-26 or later: the log should read `1 whole week(s)` and Brightline's next session still be ahead.

## Screenshots

In `/home/doug/.cache/cbm-tester/shots/`:

- `20261222-051500-142-proof-client-management.png`
- `20261222-051509-142-proof-brightline-overview.png`
- `20261222-051518-142-proof-brightline-sessions.png`
- `20261222-051526-142-proof-home-reminders.png`
- `20261222-051544-142-proof-release-notes.png` (the release-note weeks sit below the fold of this shot; they were read from the page's text)
- `20261222-051602-142-proof-user-administration.png`

The sitting ended with `stop`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 05:16 | Claude (Claude Code, tester 142-association-baseline) | The morning proof of the second clean night, run sheet section 4, against the clean copy `2026-12-22_044404`. |
