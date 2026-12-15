# 138 — A trainer's guide for the Association's system: plan

Last Updated: 12-15-26 12:55 · Revision 1.0 — change log at the end.

Status: **finished, for Doug's approval.** Eleven rulings, TG1 to TG11. One point stays open, P2, and belongs to the reset work; the guide is written around it.

## 1. The problem, in Doug's words

Doug, 12-14-26: "Is there a users guide on how to use the new association system for demonstrations and or training?"

Doug, 12-14-26: "Let's migrate the document to be specific to the new association system as we plan on shutting down the CBM-Test instance shortly. Lets discuss how to improve the guides usability and coverage."

## 2. The facts

Each fact is marked verified (and how) or inferred.

1. **No trainer's guide exists for the Association's system.** Verified 12-14-26: `training/training-guide.md` never mentions the Association (text search).
2. **The current guide is written for crm-test.** Verified by reading it, 12-14-26. It is published on Cleveland's documentation site, book *Training Sandbox*, page *Running a training session on the sandbox* (the `PUBLISHED` list in `scripts/publish_docs.py`).
3. **The current guide's first check fails on the Association's system.** The guide says to stop if the footer reads `(Production)`. The Association's footer reads `(Production)`, because its CRM address does not contain `crm-test`. Verified from the root `CLAUDE.md`, section Deployment.
4. **The Association's training sign-ins end in `@bma.test`.** Verified from `training/demo-records.md`, lines 44 to 49. The current guide tells the room that every address ends `@sandbox.cbmentors.org`.
5. **The Association's restore runs on demand today, and resets the CRM only.** Verified from `SANDBOX-RESET.md`, section *A second training system*. It does not clear the applications' own database, as crm-test's nightly reset does.
6. **The current guide has six walkthroughs:** mentors, Client Administration, Mentor Administration, Partner Management, Funder Management, Submission Admin. Verified by reading it.
7. **The current guide has nothing on** the home page, Marketing Management, Events, Analytics, the Directories, My Email, the Ambassador Program, Business Evaluation and feedback surveys, Chapter News, My Settings, User Administration, Server Administration, the Training courses or the public forms. Verified by reading it.
8. **Nine courses exist under `training/`:** ambassador, analytics-building, analytics-viewing, chapter-news, client-administration, email-templates, evaluation-staff, server-administration, user-administration. Verified by listing the folder, 12-14-26. Client Administration therefore has a course and a walkthrough in the current guide.
9. **`training/demo-records.md` describes training data for Events and Marketing Management**, which have no walkthrough and no course. Verified from its headings.
10. **One documentation site exists in the project, Cleveland's.** Verified: `scripts/publish_docs.py` knows one site, and the setting `DOCS_SITE_URL` defaults to it. No Association documentation site was found.
11. **The journey's records exist on the Association's system; the counts differ a little from the crm-test guide, and review work has left test records.** Verified 12-15-26 by a read-only script run under the applications' own CRM key (ruling TG8). It shows what the CRM holds, not what each sign-in sees.
    - 20 engagements and 85 sessions. By state: 6 Submitted, 1 Assigned, 1 Pending Acceptance, 8 Active, 1 On-Hold, 1 Dormant, 2 Completed.
    - Joe Mentor holds seven: `Brightline Bakehouse` (Active, 8 sessions), `Copperkettle Brewing`, `Fernwood Landscaping`, `Halstead Print Works` (Active, 2 sessions), `Nightjar Studios` (On-Hold), `Marlow Pet Supply` (Completed, 12 sessions; the crm-test guide says eleven) and `Verdigris Ceramics` (Completed, 10 sessions).
    - Waiting at Submitted: `Ember Lane Florists`, `Kestrel Fabrication`, `Pinehurst Tutoring`, `Quarry Street Coffee`, and two test records, `Lori Test 2 — Intake 2026-12-11` and `Pat HagarBaker DB — Intake 2026-12-13`.
    - 27 mentor profiles (the crm-test guide says 26): 20 Active, 2 Approved, 1 Provisional, 2 Candidate, 1 Paused, 1 Inactive; 2 are typed Member.
    - 8 partner profiles, `Cuyahoga Small Business Alliance` among them. 6 funder profiles, `Harrowgate Family Trust` among them. 5 contributions.
    - 11 events, one of them a test record, `DB cancellation test 12-10`.
    - 1 Chapter News item, a test record. No information requests, no survey responses, no Ambassador activity records.
    - Campaigns and leads: not read; the applications' CRM key is refused read on both.
    - **Consequence:** the test records must be removed before the baseline is captured, or the guide's counts are wrong from the first night. Business Evaluation and feedback surveys, the Ambassador Program and Chapter News have no training records, so a course or a side stop for them opens on empty screens.
12. **The integrations are live at the Association** (its mailbox, Drive and members group), and containment rests on the `@bma.test` addresses and the setting `SANDBOX_ADDRESS_DOMAIN`. From memory of the 11-12-26 work, not re-read. What a trainee can send to a real address there is not verified. Checked in task 1 (ruling TG11).

## 3. The options considered

Each decision was put to Doug with three options; the full wording is in section 4 under each ruling. In brief:

- **Audiences:** training only; training plus one demonstration script; training plus two demonstration scripts.
- **The demonstration's story:** one client's journey; a tour application by application; three people's days.
- **The form of a walkthrough:** prose; fixed-shape steps; fixed-shape steps plus a tick-off page for each session.
- **Training coverage:** the six current walkthroughs; core roles in the guide and courses for the rest; every application in the guide.
- **Publication:** replace the page in place; a second page with the first retired at shutdown; hold until the Association has a documentation site.

## 4. The rulings

**TG1. The guide is rewritten for the Association's system; crm-test is to be shut down.** Doug, 12-14-26: "Let's migrate the document to be specific to the new association system as we plan on shutting down the CBM-Test instance shortly."

**TG2. The guide is written against a fixed baseline, and the guide and the baseline change together.** Doug, 12-14-26: "The guide's promise 'every session starts from the same screens' will hold in the near future, as we will be turning on the nightly resets for the association system in the near future. Even though it is a test system, if data changes are made we will update the baseline and this guide to utilize the new feature/data."
- The guide names exact records and counts.
- The guide carries a line naming the baseline date it was checked against.
- Until the nightly reset is on, the guide carries a status note telling the trainer to ask for a restore before a session. The note is removed the day the reset is armed.

**TG3. Two parts: training by role, and one demonstration script for decision-makers** (option B; Doug, 12-14-26: "b"). The one script serves a prospective chapter's leaders and the Association's board, with a short version marked inside it.
- Benefit: a decider sees breadth and a reason to care; a learner keeps depth.
- Weakness: more to write and to keep in step with the baseline; the demonstration crosses several sign-ins and must be rehearsed live.
- Not chosen: training only (a demonstration is improvised); two demonstration scripts (double the upkeep).

**TG4. The demonstration follows one client's journey, with a tour appendix** (option A; Doug, 12-14-26: "one client's journey, with the tour appendix").
- The journey: the public intake form, the request arriving, Client Administration assigning a mentor, the mentor's sessions and email, a completed engagement, and the Analytics figures the work produced.
- Partners, funders, events and marketing are short side stops where the journey touches them.
- The appendix: one paragraph for each application off the path, naming the sign-in and the record to open if someone asks.
- Weakness: the journey breaks if any one of its records is out of state.

**TG5. Every walkthrough is written as fixed-shape steps, in one document** (option B; Doug, 12-14-26: "b").
- Each step has the same parts in the same order: the sign-in, the application and the record, what to click, what the room should see, and one line on what to say.
- Each walkthrough opens with its duration and its starting check.
- Weakness: longer and stiffer than prose; a data change breaks more lines.
- Not chosen: a tick-off page for each session. It can be added later for a session that proves to need it.

**TG6. Core roles in the guide; courses for the rest** (option B; Doug, 12-15-26: "b").
- The guide keeps the six current walkthroughs.
- It adds an opening walkthrough for what every member sees: the home page, My Profile, My Settings, the Directories and the Training button.
- It adds walkthroughs for Events and Marketing Management.
- For an application that has a course, the guide gives one paragraph: the sign-in, the audience and a pointer to the course.
- Weakness: a trainer preparing a session on an application with a course works from two documents.

**TG7. The new guide is published as a second page; the crm-test page is retired at shutdown** (option B; Doug, 12-15-26: "b").
- The new guide goes on Cleveland's documentation site beside the current page.
- The current page gets a notice at its top pointing to the new one.
- The current page is removed when crm-test is shut down.
- Weakness: two trainer guides on the site for a while; the guide sits under a Cleveland address until the Association has a documentation site.

**TG8. The design session reads the Association's CRM with a read-only script** (option B; Doug, 12-15-26: "b"). The script is kept out of the repository and loads the Association's environment file itself. What each sign-in sees is checked in task 1, against the finished text.

**TG9. The demonstration shows the intake form and does not submit it** (option B; Doug, 12-15-26: "show the form, do not submit"). The presenter walks through the form's steps, then opens `Ember Lane Florists` as a request like it, already received.
- Benefit: nothing can fail and no record is made.
- Weakness: the audience does not see a request arrive.
- Not chosen: a live submission. It depends on the delivery worker's speed, needs an address off `bma.test`, and a repeat within 24 hours is held as a near-duplicate.

**TG10. A short Client Administration walkthrough in the guide; the course for new staff** (option A; Doug, 12-15-26: "a"). About ten minutes for a mixed audience: the queue, one assignment, Review Mentors. The trainer shows and nobody types. It says what the room sees, not how to do each action. New Client Administration staff are sent to the course.
- Weakness: the Notes column and the right-click menu leave the guide; a small overlap with the course remains.

**TG11. The trainer says what is true, with one rule for the room** (option B; Doug, 12-15-26: "b"). "Every person and business here is invented, and nothing you do reaches them. One rule: never type a real email address into this system." The guide tells the trainer which sign-ins can send from the shared mailbox.
- Benefit: accurate today, with no change to the application.
- Weakness: it relies on people keeping a rule; a real message can still leave if someone ignores it.
- Not chosen: "Nothing can escape", which is false at the Association; and closing the gap in the application first, which needs its own topic. Doug did not ask for that topic.

## 5. The chosen design

**The titles.** Book *Training Sandbox*, the existing book; page *Training sessions and demonstrations on the Association's system*. Decided by the design session, not ruled; Doug sees the title at task 1's stop.

**One new file,** `training/association-training-guide.md`. `training/training-guide.md` is left as it is until crm-test is shut down, apart from the notice of TG7.

**The published copy names people, never addresses or passwords,** as now: the documentation site is readable without signing in. A trainer gets the sign-in addresses from an administrator.

**The guide assumes a trainer other than Doug.** Every step names the sign-in, the application and the record. Put to Doug on 12-14-26 as an assumption and not objected to; not a ruling.

**The outline:**

1. *About this guide:* who it is for, the baseline date it was checked against, the status note of TG2.
2. *Before any session:* the starting check written for the Association's system (the footer reads `(Production)` there and that is correct), one private browser window for each sign-in, and what to do if a count is off.
3. *What to tell the room:* the system is for training, every person and business in it is invented, and and the one rule of ruling TG11.
4. *The sign-ins:* one named person for each audience.
5. *Part one, training by role:*
   - Every member: the home page, My Profile, My Settings, the Directories, the Training button.
   - Mentors.
   - Client Administration (short; points to its course, ruling TG10).
   - Mentor Administration.
   - Partner Management.
   - Funder Management.
   - Submission Admin.
   - Events.
   - Marketing Management.
   - Applications taught by a course: one paragraph each.
6. *Part two, the demonstration:* one client's journey, with its duration, its set-up, its short version, and its side stops.
7. *Appendix, the tour:* one paragraph for each application off the journey's path.
8. *How the reset works, and what to do when the training data needs changing:* the rule that the guide and the baseline change together.
9. *If something looks wrong.*
10. *Change log.*

## 6. Open points

- **P1. Closed 12-15-26.** See fact 11.
- **P2. Open, and outside this topic: whether the Association's nightly reset also clears the applications' own database.** The guide's reset section is written to match the reset work's decision. Until then the section says what a restore does today (the CRM only, fact 5) and is marked as owed.
- **P3. Closed 12-15-26** by ruling TG9.
- **P4. Closed 12-15-26** by ruling TG10.
- **P5. Closed 12-15-26** by ruling TG11. Two facts behind its wording are checked in task 1: that the setting *Sandbox address domain* at the Association holds `bma.test`, and that a send to an invented address is refused in the guard's words.
- **P6. Closed 12-15-26:** the titles and the reader are in section 5, decided by the design session.

## 7. Deliberately left out

- Arming the Association's nightly reset. The guide depends on it; this topic does not build it.
- New training data. Where a walkthrough needs a record the baseline lacks, the plan names the record and the walkthrough waits.
- A documentation site for the Association.
- A tick-off page for each session (TG5).
- A change to the application that stops a training sign-in sending to a real address (TG11).
- Training records for Business Evaluation and feedback surveys, the Ambassador Program and Chapter News (fact 11). The guide's paragraph for each says the screens open empty.
- Rewriting the nine courses.
- Shutting down crm-test.

- Removing the test records from the Association's system and capturing a new baseline. Fact 11 shows it is needed before the guide's counts can hold; it is a change to a live system and belongs to the reset work.

## 8. Tasks for the coordinator

No task changes application code, so none is built behind a feature switch. The tasks run one after another; none can run beside another, because all four touch the guide or the publishing list.

1. **Name:** guide-text.
   - **What it delivers:** `training/association-training-guide.md`, written to the outline of section 5 and rulings TG2 to TG11. A trainer can prepare and give a training session for any core role, and a presenter can give the demonstration, from this one file.
   - **Touches:** `training/association-training-guide.md` (new), `training/CLAUDE.md` (the list of training documents), `training/demo-records.md` (a pointer to the new guide). Nothing else.
   - **Depends on:** nothing to be written. Its counts are final only after the test records of fact 11 are removed and a baseline is captured, which is outside this topic; until then the guide's baseline line reads "checked against the system as read on" with the date.
   - **Switch:** none; a document. Undone by deleting the file.
   - **Changes to a chapter's system:** none. Every check is a read.
   - **Checks:** a helper reads the Association's system through Doug's Chrome, signed in as each training person (Doug types each password), and confirms every "the room should see" line. It also confirms: the footer's wording; that *Sandbox address domain* in System Settings holds `bma.test`; that a send to an invented address is refused in the guard's words; what Marketing Management holds, which the design session could not read. No real address is typed during the check.
   - **Stop for Doug:** he reads the draft guide, its title included, before task 2 starts.
2. **Name:** rehearsal.
   - **What it delivers:** the demonstration of part two run once, start to finish, on the Association's system, with the time of each stop and of the short version written into the guide.
   - **Touches:** `training/association-training-guide.md`.
   - **Depends on:** task 1.
   - **Switch:** none.
   - **Changes to a chapter's system:** the journey assigns a mentor to `Ember Lane Florists`, which changes that engagement and its mentor's records. With the nightly reset armed, the next reset undoes it. Before then it is undone by a restore of the Association's CRM, which Doug runs and which needs his go.
   - **Checks:** every stop of the journey opens the record the guide names, in the state the guide states; the intake form is shown and not submitted (TG9); each change of sign-in works in its own private window.
   - **Stop for Doug:** he reads the rehearsal's report and approves the script before task 3 starts.
3. **Name:** publish.
   - **What it delivers:** the new guide on the documentation site, in the book *Training Sandbox*, as *Training sessions and demonstrations on the Association's system*; a notice at the top of the crm-test page pointing to it (TG7).
   - **Touches:** `scripts/publish_docs.py` (one entry in the `PUBLISHED` list), `training/training-guide.md` (the notice). The coordinator adds the guide's row to the documentation table in the root `CLAUDE.md` and opens an open item for task 4.
   - **Depends on:** tasks 1 and 2.
   - **Switch:** none. Undone by removing the page, the list entry and the notice.
   - **Changes to a chapter's system:** none. The documentation site is not a chapter's system; publishing to it is the coordinator's act.
   - **Checks:** `uv run python scripts/publish_docs.py` reports no drift for either guide; the published copy holds no sign-in address and no password.
   - **Stop for Doug:** he reads the published page.
4. **Name:** retire-old-page.
   - **What it delivers:** on the day crm-test is shut down, the crm-test page removed from the documentation site and `training/training-guide.md` removed from the repository.
   - **Touches:** `scripts/publish_docs.py`, `training/training-guide.md`, `training/CLAUDE.md`, `training/demo-records.md`. The coordinator removes the row from the root `CLAUDE.md`.
   - **Depends on:** task 3, and the shutdown of crm-test.
   - **Switch:** none. Undone by restoring the file from git and publishing it again.
   - **Changes to a chapter's system:** none.
   - **Checks:** the old page's address no longer answers; no document in the repository links to it.
   - **Stop for Doug:** no stop.

**Where each ruling is carried:** TG1, TG2, TG3, TG4, TG5, TG6, TG9, TG10 and TG11 by task 1; TG4 and TG9 again by task 2; TG7 by tasks 3 and 4; TG8 was the design session's own read.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 11:47 | Claude (Claude Code) | First version: the facts, rulings TG1 to TG7, the outline, six open points, draft tasks. |
| 0.2 | 12-15-26 11:59 | Claude (Claude Code) | Ruling TG8; fact 11 verified by a read of the Association's CRM; P1 closed; the test records and the baseline named in section 7. |
| 0.3 | 12-15-26 12:07 | Claude (Claude Code) | Ruling TG9: the demonstration shows the intake form and does not submit it; P3 closed. |
| 0.4 | 12-15-26 12:09 | Claude (Claude Code) | Ruling TG10: a short Client Administration walkthrough, the course for new staff; P4 closed. |
| 0.5 | 12-15-26 12:55 | Claude (Claude Code) | Ruling TG11: the trainer says what is true, with one rule for the room; P5 closed. |
| 1.0 | 12-15-26 12:55 | Claude (Claude Code) | Finished: P6 closed by the design session; the tasks for the coordinator in final form; "Where we stopped" removed. P2 stays open with the reset work. |
