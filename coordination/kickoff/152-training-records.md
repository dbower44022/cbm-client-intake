# Kickoff · 152 — Prepared training records for three courses

Last Updated: 12-22-26 13:04 · Revision 0.2 — change log at the end.

## State

Started at Doug's word over PI7 (000.16, 12-22-26 13:04).

## The request, in Doug's words (12-22-26 12:56)

"seed the prepared training records for three training courses into the training system's baseline (the Business Mentors Association's system), through a seeder script (dry run first, never by hand; scripts/sandbox/enrich_training_data.py is the likely home), then re-capture the baseline. Every prepared person has a linked Contact with a personal email on the sandbox address domain, and every Active, Paused or Resigned mentor has a sign-in made by the seeder.

Mentors: Nora Quinn, Candidate, record Incomplete with ethics agreement and training unticked and terms ticked; Tara Bell, Active and Complete, maximum 4 clients with 2 active, 1 assigned in the last 30 days and 6 lifetime, a session within the last two weeks, Client preferences filled in, Franchising among her areas of expertise, accepting new clients; Victor Lane, Active and Complete, 2 active clients, last session about five months before the restore date, accepting new clients, Status notes empty; Wendy Cho, Active and Complete, maximum 3 clients with 3 active, Franchising among her areas of expertise; Yusuf Adams, status Paused, pause from one month before the restore date to two months after it; Zoe Grant, status Resigned, a departure date one month before the restore date and a departure reason.

Clients, both engagements of the training mentor Joe Mentor: Maria Lopez of Lopez Landscaping, Pending Acceptance, a request asking for help with pricing and hiring a first employee, a business in its second year; Ben Carter of Carter's Coffee Cart, Active, two or three completed sessions with notes, a scheduled session about a week after the restore date, overview notes, a contact email on the sandbox domain, at least three emails on Communications, and a referring partner from the training data.

Every date is relative to the restore date, no other mentor may list Franchising, and the statuses Inactive, Paused and Resigned must be confirmed against the training CRM's live list first. Doug decided this in chat on 12-20-26; the full specifications are in three course drafts: Mentor Administration onboarding a new mentor, Mentor Administration looking after active mentors, and Client Management working with your clients."

## What is known

- None of the eight people or two businesses is in the repository or its history under these names (checked for Nora Quinn, Tara Bell, Lopez Landscaping and Carter's Coffee, 12-22-26 12:56).
- The three course drafts are Claude docs, found by title among Doug's own, not opened yet: "Mentor Administration course — draft" (inferred to be *onboarding a new mentor*) https://claude.ai/artifact/GPEbJhFQJyf7RjnbyNWPBz ; "Mentor Administration course 2 — active mentors — draft" https://claude.ai/artifact/Ku7KUMtzxBHn3XgscKyvX6 ; "Client Management course — draft" https://claude.ai/artifact/WNzX5WnBFXQE9X9C8La386 .
- `scripts/sandbox/enrich_training_data.py` is idempotent by name, a dry run unless `--apply`, and enriches records that `seed_training_data.py` makes. Whether new mentors belong in it or in the seeder is for the plan.
- The nightly reset moves every date by whole weeks only (`--shift-dates`, topic 142), so "one month before the restore date" can drift by up to six days.
- A new clean copy needs a clean night (`prds/142-association-baseline/second-clean-night-run-sheet.md`), about 2 hours 15 minutes, with Doug's go.

## To settle in the plan

1. **Sign-ins made by a seeder.** Doug's rule of 12-14-26 (#130) allows an account that is not a person's to be made only by a script, dry run first; this follows it. The passwords, and whether anyone may sign in as these six, are open.
2. **Joe Mentor's counts change.** Two more engagements change his client counts, his limit of 5 (he already has five Active) and the lines of `training/association-training-guide.md` that quote them (topic 138).
3. **Franchising.** No scan has been made of which present training mentors list it.
4. **One night for everything.** `OPEN-ITEMS.md` #150 (8), finished clients with a session ahead, is fixed in the same scripts and should go into the same clean copy.
5. **The emails on Communications** must be made without sending any.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-22-26 13:04 | Claude (Claude Code, coordinator) | Started (000.16); the three drafts' links. |
| 0.1 | 12-22-26 12:58 | Claude (Claude Code, coordinator) | First version, from Doug's message. |
