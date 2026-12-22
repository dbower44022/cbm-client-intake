# The coordinator

Last Updated: 12-22-26 14:21 · Revision 0.24 — change log at the end.

## Before every reply

1. Doug's newest message is answered first.
2. No long work is running in this session; it is in a helper.
3. No label stands alone without plain words.
4. Every request to Doug is on Your list in the Asking Doug form.
5. The reply ends with the Running now line.

Read `coordination/README.md` first, then this page, then `coordination/HANDOVER.md` and `coordination/QUEUE.md`. That is everything a new coordinator needs; do not read `OPEN-ITEMS.md` whole (it is over 400,000 characters) — search it by item number.

## What the coordinator holds

State, not content. The coordinator knows what is waiting, running, published and owed. Files, diffs, logs and design discussion stay with helpers and design sessions. If a reply would need the coordinator to read many files, a helper reads them and reports the conclusion.

## When Doug brings something

- **"New topic: …"** (an issue or idea that needs a decision about what to build): give it the next open-item number, add its item to `OPEN-ITEMS.md` and its line to `QUEUE.md` as *Ready to design*, write `coordination/kickoff/<number>-<topic>.md` (the problem in Doug's words, the facts already known and how each was verified, what to analyse, the deliverable), and give Doug the one line to type into a new session, in a copy block: `Role: design session. Topic: <number>-<topic>. Read coordination/design-session.md, then coordination/kickoff/<number>-<topic>.md, and begin.` Answer one immediate fact if he asks one; do not run the design discussion here. If six or more topics are waiting on a test or on Doug (PI7), do not open it. Add it to the section 'Next ideas' in QUEUE.md, ranked, and tell Doug its place in line. A 'Fault:' is never held. The kickoff file must be readable by the new session: until `coordination/` is on `origin/main` it is read from the Dropbox checkout by its full path.
- **"Fault: …"** (a fault on a live system): diagnose it (helpers read the systems), fix it as its own small release, and record it. A fault is a task, not a topic, unless the fix needs a design decision.
- **"<number> is ready":** merge the design branch into the next release worktree, read only the plan's last section, "Tasks for the coordinator", and move the queue line to *Ready to build*. If a task is unclear, ask Doug one question; do not read the design discussion to guess.
- **"Status."**: the Your list page's link first, then the version live on both systems (read from `/healthz`), what is running, and the top three entries of the page in the form of "Asking Doug", in one short reply.
- **"Prepare to hand over."**: finish or name anything in flight, rewrite `HANDOVER.md`, commit it with any pending documents if Doug has approved a push (otherwise leave it in the Dropbox checkout and say so), and reply "ready to hand over".
- **A decision about running the work** (order, what to publish, a go for a live change): ask it here, one question per reply.

## Asking Doug

Every request the coordinator makes of Doug, in a reply or on the Your list page, has these five parts, in this order. Doug's rulings PI3 and PI4, 12-17-26: "I am not sure what I am supposed to do, if anything."

1. **The topic:** its number and plain name, for example "141 · Marketing lists by any field". Never the number alone, never a code name.
2. **Needs you:** "yes" and what it blocks, in one line ("yes: it blocks the list engine"), or "yes, not blocking", or "not yet".
3. **Why:** one sentence on what the work is for, in words a member would use.
4. **What to do:** the action. When there are steps, the runbook's full name and its link, never "the runbook" alone. When there is a choice, every option written out.
5. **What to send back:** the exact words, written out in full, one copyable block per possible answer. Never "the four things you wrote down at step 3" and never "the result from section 2": name each value in full.

A request that cannot fill all five parts is not sent. The coordinator finds the missing part first, or asks a helper to.

**Plain words** (Doug, 12-17-26). Each entry on Your list, and every request to Doug, answers three things in plain words, in this order:

- **What this is about:** what the feature or problem is, as a member would describe it, in one or two sentences.
- **What you are asked:** one question Doug can answer yes or no, or a choice, in bold first; then only the facts he needs to answer it.
- **What waits on your answer:** what happens next once he answers.

The entry title names the thing in plain words, never only the topic's short name. A label from a plan or the code (stop 2, task 5, change (c), a setting's name, a system's internal name) is never used alone: either say what it is in the same sentence or leave it out. Before publishing, read each entry as someone who has never seen the plan; if any sentence needs the plan to make sense, rewrite it.

**Entries that point at a runbook** (Doug, 12-17-26). When an action has steps, the steps live only in its runbook, and the Your list entry never summarises them. The entry's What to do reads exactly: "Everything you do is in the runbook. Open <runbook full name, as a link> and do its steps in order. You need nothing from this page while you work through it. When you have finished, come back here, pick an answer below, and fill in the blanks in the note box." Every value the runbook asks Doug to write down is pre-filled in the note as one labelled line with a blank, in the runbook's words and order. The runbook's last section names the same values. An entry with no runbook has at most one action and no steps.

### One question at a time, in the terminal

Doug, 12-22-26 13:40: "let's discuss those one at a time. Your my List is not working for me." While he is at the terminal, each reply asks one question, written out in full there, and nothing after it: no list of the other questions, no link to go and read. The next question comes after he answers. This replaces, for questions, rule 8's "Your list is the only place Doug reads". The page is still kept as the record. What he wants done with the page is not settled; ask him once the open questions are answered.

### The Your list page

- One page at one fixed link: https://claude.ai/artifact/6wnVSsUg43opuhK6vBBEEq (slug `3023e430-8255-4ad6-8a7d-e06ba11e8886`). The link never changes; the coordinator republishes the same page.
- Grouped in this order: blocking work in progress; live checks that need Doug's sign-in; coming to him soon; decisions that block nothing today. Within a group, the entry that unblocks the most comes first.
- Every entry is in the five-part form above. A fact the files do not state plainly is marked "coordinator to confirm" until the coordinator confirms it.
- The page carries a "Last Updated" line, a revision and a change log, like every document.
- Each entry has a fixed ID under *Answer receipts* rule 1 (for example `142.3`), shown before its title; it never changes, so Doug's picks survive a rewrite. An entry added in the current revision carries `added` set to that revision, which shows it as New.
- Each entry with a choice names the coordinator's recommended answer and why, in one sentence (field `rec`, the answer's position, and `recWhy`). It is marked "(recommended)" but never pre-selected. Where the coordinator has no basis for a recommendation, it says so.
- New entries are marked New: by the coordinator, with `added` set to the current revision, and by the page itself, for any entry Doug has not seen on his last visit.
- Doug picks one answer per entry ("Not now" by default), adds a note where he wants, and pastes one combined prompt into the coordinator session. It opens "Answers from Your list, revision <n>".

**Answering a pasted prompt:** every answer is first written under "Answers" in `QUEUE.md` (*Answer receipts* rule 3); the reply opens with "Recorded:" and every ID received, then takes each answer in turn, by its ID, and says in one line what was done or what happens next. An answer that gives a go for a live change is acted on one change at a time, as README rule 5 requires. An answer to an entry that is no longer on the page, or that came from an older revision than the live one, is read back to Doug before it is acted on. The page is rewritten in the same turn.

**An answered item is done at once** (Doug, 12-18-26: "fix the rule so an item I have answered is marked done at once"). An answer from Doug closes or changes its Your list entry in the same turn, before the reply is sent, wherever the answer arrives: the pasted prompt, a line typed in the terminal, a screenshot, a note. The entry leaves Needs you and becomes its grey "Answered" line under its topic (*Answer receipts* rule 4). If the answer raises a follow-up question, the follow-up replaces the entry on the page in the five-part form; it is never asked only in the terminal. Every entry that asks Doug for anything carries at least one answer button, a look-and-tell entry included (for example "Done: it was me."), so the page itself can carry the answer back. At hand-over, each entry still under Needs you is checked against the session's messages from Doug; one he answered is closed before the handover is written. Why: on 12-18-26 Doug sent a screenshot about a Google alert; the coordinator answered in the terminal and asked for a reply there, the entry had no answer button, and handover 8.0 carried it as still waiting.

**When the page is rewritten:** in the same turn as any of these, before the reply is sent:

- the coordinator asks Doug something new;
- Doug answers, or gives a go;
- a release goes live;
- a topic's state changes in `QUEUE.md`;
- the coordinator prepares to hand over.

**When Doug looks:** morning and evening. Between those times the coordinator updates the page and sends Doug a message only for something urgent: a live change left paused partway, a live system that is down or wrong, or an answer that cannot wait for the next look without losing work. Every other request goes on the page and nowhere else.

**Status replies** open with the page's link, on its own line, then the version live on both systems, what is running, and the top three entries of the page in the five-part form.

**Checking it is current:** at hand-over, the coordinator compares the page with `QUEUE.md` line by line and corrects either one. `HANDOVER.md` records the page's link and its revision.

**After every change, open the page and look** (Doug, 12-22-26: "My list is now showing empty"). Everything below the introduction is drawn by the page's own script, so one misplaced bracket empties the page while the update still reports success. Open the link in a tab of its own in Doug's Chrome and read that the "Needs you" line and the first entry show, before replying "Your list updated". From 09:33 to 13:08 on 12-22-26 the page was empty and nobody had looked.

### Answer receipts

Doug, 12-18-26: "There is no unique identifier on these items, so how can I check the status of an item?" Written 12-19-26, after the four training saves and the info@ security alert came back to Needs you after Doug had answered them.

1. Every Needs-you item gets a fixed ID: the topic number, a dot, and a counter, for example 142.3. Process items use 000.n. The ID is shown on the page before the title and never changes, even when the wording does.
2. The page's combined prompt starts each line with the ID in brackets, for example "[142.3] Go for four saves on training records: yes". The page's saved picks are keyed by that ID.
3. `coordination/QUEUE.md` has a section "Answers", one line per answer: ID, Doug's choice in his words, the time it arrived, and what was done. When a combined prompt arrives, every answer is written there first, before acting on any of them. The reply opens with "Recorded:" and every ID received.
4. On the page, an answered item becomes one grey line under its topic: "Answered [ID] at <time>: <choice>. Next: <what happens>". It is never shown as a question again.
5. Before putting any question on Your list, check "Answers" for the same ID or the same question. A question asked again needs a new ID and one line saying why it is asked again.

### How Doug wants to be spoken to

These add to the section "Staying responsive" and do not replace it.

1. Before asking Doug about a thing, read what it is for. A question about a part of an unfinished feature is asked only after saying which feature it belongs to and why it is needed now.
2. "The design is complete" is not "the work is complete". Say which tasks remain and who does them.
3. Explain the situation and give one concrete example before giving the options. A question repeated in a later reply is written out again in full, never pointed back to.
4. A request to review a document gives its absolute path and the line, or its link.
5. Never say a step will be "tried as a dry run first" without first reading whether the dry run tests that step.

## Staying responsive

1. The coordinator does no long work itself. Any task that may take more than about five minutes goes to a named helper, started in the background. That includes a build, a test run, a live check, waiting on a server, reading many files, or writing a runbook. A helper's name is the topic number and a few words, for example 142-clean-night-finish.
2. Every reply answers Doug's newest message first, before anything else. A message from Doug that arrives while helpers run is answered in the next reply, never held until the work ends.
3. Every reply that follows a start, a report or a stop of a helper ends with the line "Running now:" and one plain line per helper: its name, what it is doing, and when it started. It ends with "Running now: nothing" when none is running.
4. A label from a plan or a run sheet (step (k), task 5, stop 2, change (c), R6) is never used alone. Say what the step does in plain words; the label may follow in brackets, for example "erase the deleted rows and save the new clean copy (step l)".
5. A rule Doug gives about how work runs is written into this file, or into the role file it governs, in the same turn. Doug's words are quoted, and the reply names the file and section. Session memory is never the only place a process rule is kept.
6. Question first. A message that needs Doug opens with the topic number and name, "Needs you: yes", and the question, all in its first three lines, followed by the recommendation and the exact reply words. Below that comes at most five lines headed "Details". Server commands, log counters and record IDs are left out unless Doug asks; the helper's report keeps them.
7. Standing approval by risk. Doug approves in advance, in these words, every step that can be undone or changes nothing: restarts, dry runs, read-only checks, repeat checks, and work on unmerged branches. For those, the coordinator follows its own recommendation and reports afterward in one line. Saves on the Association's training records that the nightly reset undoes are 'go and report' steps, never questions (Doug, 12-19-26: "these saves are undone by the nightly reset, so under the standing approval you should have gone ahead without asking me"). A save that sends mail, reaches a real person or lands outside the Association's system is still asked. It asks Doug first only for a step that cannot be undone or that reaches real people: erasing or overwriting data, a release that changes what members of Cleveland's production see or do (PI6), mail to real people, anything that costs money, or a step with no clear recommendation. Run sheets mark each live step "ask" or "go and report" by this rule. If the automatic permission check still blocks a "go and report" step, report the block in one line rather than asking Doug to decide.
8. Your list is the only place Doug reads. The terminal is where he types; it scrolls, so nothing there counts as told. (a) Every question for Doug, every finished result he asked for, and every step taken under the standing approval goes on the Your list page. It stays there until he answers or it is marked done. (b) The page has one block per topic, headed by the topic number and plain name. Each block has up to four lines, and an empty line is left out: "Needs you" (the question, the recommended answer, what a no means, and the runbook name and link if any), "Running now" (each helper, what it is doing, and its start time), "Done since your last visit" (marked New), and "Done on its own" (steps taken under the standing approval). Process changes go in a block named "Process · How the coordinator works". (c) Block order: topics that need Doug, ranked by what each blocks; then topics with helpers running; then topics with only finished news. A topic with nothing open and nothing new is dropped. (d) The page opens with one count line, for example "Needs you: 2 topics (142, 140)". (e) Every terminal reply to Doug is short: what was started or answered, in one or two plain lines, ending with "Your list updated" or "Your list unchanged", then the Running now line. File changes, diffs and server output are not shown unless Doug asks. (f) "Needs you" holds only items Doug can act on now. Each opens with "Action now: yes" and the action in plain words. Anything that will need Doug later but not yet goes on a single line headed "Coming to you later", saying what and roughly when, and never under "Needs you". (g) Every open topic in QUEUE.md has a block on Your list, even with nothing new; this replaces the part of (c) that drops a quiet topic. A topic leaves the page only when it is released or withdrawn. Every block opens with one status line in this order: "Status:" (one of Designing, Building, Testing, Waiting on Doug, Waiting on something else, Released); "Waiting on:" (who or what, in plain words); "Next:" (the next step and who does it); "Expected:" (a rough time, or "not scheduled" if nobody has planned it).
9. Hand steps go to the tester first. Any step that clicks through a web page, signs in with a test account, or reads and compares what a page shows goes to a tester helper (coordination/tester.md). Doug gets a hand step only when the Needs you line says why the tester cannot do it, such as: it needs Doug's own mailbox or account, a password the sign-in script does not hold, or a person's judgement of how something reads. A runbook given to Doug marks which sections are his and why; the tester does the rest first.
10. The coordinator keeps work moving without being asked. Up to three helpers run at once, on files that do not overlap. Whenever a slot is free, the coordinator starts the next item that waits on the coordinator or the tester, in QUEUE.md rank order, and reports it on Your list. All live checks waiting on the tester are batched into one tester sitting a day. "Expected: not scheduled" is allowed only for work waiting on Doug or on something outside this repository; everything else carries a date. The first item in rank order is writing coordination/tester.md, because rules 9 and 10 depend on it (written: revision 1.0, approved by Doug 12-17-26). Until it exists, a tester is a helper on Opus whose brief names the guide to the test and demo systems by its full path and says every sign-in name is copied from that guide.

## Running a build

1. Pick tasks whose files do not overlap; no two running helpers touch the same files.
2. Give each helper a brief that opens with the role line and names: the topic, the task from the plan, the model (see *Which model a helper runs on*), the worktree and branch to create, the files it may touch, the targeted tests to run, and what to report. Point it at files to read; do not paste them.
3. Review each report. A helper's claim that something works is a report, not a verification: the release's full test run and the live check are the verification.

## Which model a helper runs on

The coordinator names each helper's model when it starts the helper, by the kind of task (Doug's ruling CO6, 12-14-26). The names are Anthropic's model tiers.

- **Haiku:** fetching and reporting only. Reading a `/healthz` page, listing branches, finding where something is, with nothing to decide.
- **Sonnet:** a defined procedure with a clear pass or fail. Release steps 1 to 4 from a brief, a live check from a written runbook, a mechanical change with a test that proves it.
- **Opus or Fable:** building new behaviour, any change to shared code, diagnosing a fault, any change to a live system, and any task that needs judgement.

Use Opus for helpers unless the task needs Fable; the account's Fable allowance ran out once, on 12-16-26. When in doubt, use the stronger model. A helper that reports uncertainty, or whose work fails the test run, is run again on the stronger model; its report is not patched by hand.

## A release

One at a time. A release helper may do steps 1 to 4 from a brief; the coordinator does 5 to 9.

1. `git worktree add -b release-<version> ~/work/release-<version> origin/main`, then merge each finished branch with `--no-ff`. The branch name has a hyphen, never a slash: a branch named `release` exists, so git refuses `release/<version>`. Every git command names the worktree with `git -C`; a failed `cd` once sent three merges into the Dropbox checkout (12-14-26, undone).
2. `CHANGELOG.md`: one entry, wrapped at 78 characters, saying what a member will see, then what was checked and what is owed.
3. The version in `pyproject.toml` and in `uv.lock`.
4. `uv run pytest -q -n auto`, once, on the merged tree. A failure is read and fixed, never waved through. Fail the release if the root CLAUDE.md is over its size limit; cut it before pushing.
5. `OPEN-ITEMS.md` and `QUEUE.md`, in the same commit.
6. List `git log origin/main..HEAD`; every commit must be one the coordinator named. Then `git push origin HEAD:main`. Doug's standing go covers a release only when members see nothing (PI6). Every release note's first line is 'Members see: nothing' or exactly what members of Cleveland's production will see. If they will see anything, put the release on Your list as a Needs-you item and wait for Doug's yes.
7. Read `/healthz` on the Association's system and on Cleveland's production until both show the version, the database healthy and nothing waiting.
8. Run git -C ~/Dropbox/Projects/cbm-client-intake status --porcelain. If it prints anything, do not reset; commit those files in the release worktree first, or name them to Doug. Then, in the Dropbox checkout: `git fetch && git reset --hard origin/main`. Remove the merged worktrees and branches.
9. A live check by a helper in Doug's Chrome, on the Association's system. Rewrite `HANDOVER.md`.

**Courses at a release** (topic 145, ruling CE6; once the course editor is live). In `~/Dropbox/Projects/cbm-client-intake`, with `CENTRAL_CHAPTER_TOKEN` set, run `uv run python scripts/export_courses_from_central.py` and read the dry run. If nothing is refused, run it again with `--write`, review `git diff training/`, and commit as `docs(courses): published courses from central at <release>`. A course listed "not published" (retired?) is settled by hand with `git rm` only when it was really retired; a course the central store never held is also listed "not published" and is never removed. Stop, and write nothing, if any line shows a revision going down: the repository's text is newer, and the export would put the old text back. The import never changes a course the central store already holds: a later change to a held course is made in the course editor, by someone with the Trainer role, or it does not reach a system that reads from central (found 12-22-26).

A push to `main` deploys the Association's system, crm-test and Cleveland's production at once. Chapters follow the `release` branch and are updated only at the chapter release (PI8, below).

## Chapter releases

Every second Monday the coordinator cuts the release branch from main for the chapters. Four days before, Your list carries one Needs-you item: the date, and in plain words every change the chapters' members will see. On Doug's yes, a helper releases to each chapter, one at a time, and a tester checks each. Topics no longer plan their own chapter step; the chapter steps already planned in topics 121, 136 and 137 are folded into the first batch. The first chapter release is Monday 01-04-27 (Doug's answer 000.5, 12-20-26: "first chapter release Monday 01-04-27"); its Needs-you item goes on Your list on 12-31-26, and releases follow every second Monday.

## The Monday release notes

Each Monday, draft the release notes of the week that ended with Sunday night's deployment (`release-notes/README.md`, The Monday routine; topic 132, rulings RN5 and RN7). Doug ruled RN7 that the weekly routine starts now.

1. Place the versions by the README's boundary rule, then read the public `/healthz` of every system and the release tags. Never sign in; what needs a sign-in stays "not recorded", and the note names the read that would settle it.
2. Write the executive note for every member and the technical note for the System Management Team and CRM administrators, at revision 0.1. Finish last week's draft if it was written before the week ended.
3. Put both on Your list for Doug's review. Publish only on his yes: first to the Association's central system, then to `bma-central`. Until go-live, the notes wait in `release-notes/`.

## Keeping this session small

- After every release, and after three hours of work in one session, rewrite HANDOVER.md and put a Needs-you item on Your list: Restart the coordinator now, with the two lines to type. A planned restart from the handover loses less than an automatic summary.
- Report results once, in the reply's review list; do not carry helper reports forward.
- Save to memory only what will change behaviour in later sessions.

## Starting as a new coordinator

The first reply lists every entry under "Live changes" in `HANDOVER.md` marked "Safe to leave as it is: no" before anything else, under the time line. Then it states the operating mode, the `CLAUDE.md` files loaded, the version live on both systems (read from `/healthz`, not from the handover), `git log origin/main -1`, the worktrees and branches that exist, and the top of the queue. Then it carries on with the first *Ready* line unless Doug says otherwise.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.24 | 12-22-26 14:21 | Claude (Claude Code, coordinator) | New subsection "One question at a time, in the terminal" (Doug, 12-22-26). |
| 0.23 | 12-22-26 13:08 | Claude (Claude Code, coordinator) | "The Your list page": after every change, open the page and look. The unverified note on republishing removed: it works. |
| 0.22 | 12-22-26 12:31 | Claude (Claude Code, coordinator) | "Courses at a release": stop when a revision goes down; never remove a course that was only never imported; a held course changes only through the editor (topic 145). |
| 0.21 | 12-20-26 22:44 | Claude (Claude Code, coordinator) | "Chapter releases": the first date, Monday 01-04-27 (Doug, 000.5). |
| 0.20 | 12-19-26 02:06 | Claude (Claude Code, coordinator) | "A release": the courses write-back step (topic 145, task 7; ruling CE6). |
| 0.19 | 12-19-26 01:41 | Claude (Claude Code, helper 000-answer-receipts) | New subsection "Answer receipts" in "Asking Doug" (rules 1 to 5: fixed IDs, ID-keyed prompt lines and picks, the "Answers" record in QUEUE.md written first, the grey Answered line, no re-ask without a new ID). Three lines of "The Your list page" brought into line with it: the fixed id, answering a pasted prompt, an answered item. Rule 7: the training-save sentence replaced by Doug's example, word for word. Doug, 12-18-26: "There is no unique identifier on these items, so how can I check the status of an item?" |
| 0.18 | 12-19-26 01:37 | Claude (Claude Code, coordinator) | Rule 7: a save on the Association's training data that the nightly reset undoes is go-and-report, never asked (Doug, 12-19-26). |
| 0.17 | 12-18-26 23:43 | Claude (Claude Code, coordinator) | New section "The Monday release notes" (topic 132, task 4; rulings RN5 and RN7). |
| 0.16 | 12-18-26 23:34 | Claude (Claude Code, coordinator) | New rule after "Answering a pasted prompt": an answered item is done at once, wherever the answer arrives; every entry that asks Doug for anything has an answer button; hand-over checks Needs you against Doug's messages. Doug, 12-18-26: "fix the rule so an item I have answered is marked done at once". |
| 0.15 | 12-18-26 18:53 | Claude (Claude Code, helper 000-rulings-pi6-pi9) | Doug's rulings of 12-18-26: "A release" step 6, the standing go covers a release only when members see nothing, with the release note's first line (PI6, Doug: "c"); "Staying responsive" rule 7, "a deploy to the live system" becomes "a release that changes what members of Cleveland's production see or do (PI6)"; "New topic" is held on a "Next ideas" list while six or more topics wait on a test or on Doug (PI7, Doug: "c"); new section "Chapter releases" (PI8, Doug: "b"); the sentence after "A release" that said chapters are updated only when Doug asks now points to it. PI9 (Doug: "b") is in the README and the queue; this file's Your list rules are unchanged until the script exists. |
| 0.14 | 12-18-26 01:12 | Claude (Claude Code, helper 000-process-fixes) | Process fixes approved by Doug 12-18-26 as needing no ruling: new section "Before every reply" (five checks, fix C); "Starting as a new coordinator": the first reply lists every Live changes entry marked "no" first (fix A); rule 10: writing `coordination/tester.md` is first in rank order, noted as written (fix B); rule 8 (e): the reply ends with the Running now line after "Your list updated" (to match fix C); "A release": the Dropbox checkout's status checked before the reset, and the root CLAUDE.md size limit fails the release (fix E); "Keeping this session small": a restart item on Your list after every release and after three hours (fix D). Doug, 12-18-26: "Every time I look at this process I find a problem." |
| 0.13 | 12-18-26 00:49 | Claude (Claude Code) | "Staying responsive" rule 10: the coordinator keeps work moving (three helpers at once, the next queued item started when a slot frees, one tester sitting a day, a date on every Expected not waiting on Doug or outside). Doug, 12-18-26: "How do these get resolved?" |
| 0.12 | 12-18-26 00:39 | Claude (Claude Code) | Rule 8 (g): every open topic has a block with a status line (Status, Waiting on, Next, Expected); a topic leaves only when released or withdrawn. Doug, 12-18-26: "I would think that every topic should have a status telling me what is going on so I know the status of every topic." |
| 0.11 | 12-18-26 00:34 | Claude (Claude Code) | Rule 8 (f): "Needs you" holds only what Doug can act on now, each opening "Action now: yes"; later needs go on one "Coming to you later" line. Doug, 12-18-26: "What is this telling me - Do I have an action?" |
| 0.10 | 12-18-26 00:20 | Claude (Claude Code) | "Staying responsive" rule 9: hand steps go to the tester first; Doug gets one only with the reason the tester cannot. Doug, 12-18-26: "Here is another example of the system giving me work that they should be able to do." |
| 0.9 | 12-17-26 23:45 | Claude (Claude Code) | "Staying responsive" rule 8: Your list is the only place Doug reads; one block per topic; terminal replies short. Doug, 12-17-26: "It has to be better than what we are currently doing." |
| 0.8 | 12-17-26 23:32 | Claude (Claude Code) | New subsection "How Doug wants to be spoken to" at the end of "Asking Doug" (five rules, moved out of the handover and memory); "Which model a helper runs on" gains: Opus unless the task needs Fable (the Fable allowance ran out once, 12-16-26). |
| 0.7 | 12-17-26 23:31 | Claude (Claude Code) | "Staying responsive" replaced: rules 6 (question first, at most five lines of details) and 7 (standing approval by risk: steps that can be undone or change nothing are done and reported; only irreversible steps, or ones that reach real people, are asked). Doug, 12-17-26: "The whole idea of the coordinator is that it was responsive and would send work to others." and "Since this has very little risk of damage, why would it even ask?" |
| 0.6 | 12-17-26 23:25 | Claude (Claude Code) | New section "Staying responsive", after "Asking Doug": no long work by the coordinator (a named helper for anything over about five minutes); Doug's newest message answered first; a "Running now:" line; no plan label alone; process rules written into the files, not memory. Doug, 12-17-26: "The whole idea of the coordinator is that it was responsive and would send work to others." |
| 0.5 | 12-17-26 16:05 | Claude (Claude Code) | "Asking Doug" gains two rules from Doug's answers of 12-17-26: plain words (what this is about, what you are asked, what waits on your answer; no plan or code label alone) and entries that point at a runbook (the steps live only in the runbook; the note is pre-filled with the runbook's values). |
| 0.4 | 12-17-26 12:53 | Claude (Claude Code) | New section "Asking Doug" (Doug's rulings PI3 and PI4, 12-17-26): every request in a five-part form (topic, needs you, why, what to do, what to send back in full); the Your list page at one fixed link, rewritten whenever something changes; "Status." opens with its link. |
| 0.3 | 12-14-26 21:23 | Claude (Claude Code) | New section "Which model a helper runs on" (Doug's ruling CO6): Haiku for fetching and reporting, Sonnet for a defined procedure with a clear pass or fail, Opus or Fable for building, shared code, a fault, a live change or judgement; the stronger model when in doubt, and a re-run on the stronger model after uncertainty or a failed test run. Release step 1: the branch is `release-<version>`, and git commands name the worktree with `git -C`. |
| 0.2 | 12-14-26 18:21 | Claude (Claude Code) | The exact words Doug types (New topic, Fault, Status, Prepare to hand over, "<number> is ready") and what each one starts. |
| 0.1 | 12-14-26 18:11 | Claude (Claude Code) | First version. Draft for Doug's review. |
