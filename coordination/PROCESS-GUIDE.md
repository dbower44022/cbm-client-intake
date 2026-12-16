# The coordinator, design session and helper process — a guide for someone new to it

Last Updated: 12-16-26 18:05 · Revision 0.1 — change log at the end.

This guide explains how one person directs a large amount of software work through several Claude Code sessions without losing track of it. It is written for a reader who has not seen the process and may want to use it in a project of their own. It describes the process as it runs in this repository since 12-14-26. The working rules themselves are in `coordination/README.md` and the three role files beside it; this guide explains them and says how to copy them.

In this guide, **the owner** is the person who directs the work and makes every decision. A **session** is one running conversation with Claude Code. A **helper** is a session that another session starts for one piece of work and that reports back to it; Claude Code's own name for a helper is a subagent.

## 1. The problem the process solves

One long session that designs, builds, tests and publishes everything fails in three ways.

- **It runs out of room.** A session can hold only so much text. Design discussion, file contents and test output fill it, and the session then summarises its own history and forgets detail.
- **Nobody can tell what is ready.** Before this process, thirteen sessions ran side by side in this repository. Each held a plan and half-built work in its own history. The owner could not say what was finished, what was published, or what was waiting on him.
- **Parallel sessions collide.** Two sessions that edit the same file, give out the same version number, or publish at the same moment undo each other's work.

The process answers each one. Work is split by kind into three roles, so no session holds everything. All state is written to files, so any session can be closed and replaced. One session alone gives out numbers and publishes, so nothing collides.

## 2. The three roles

**The coordinator.** One session, and only one at a time. It holds state, not content: what is waiting, what is running, what is published, what is owed. It gives every topic its number, starts helpers, combines finished work into a release, runs the full test suite, publishes, checks the live systems, and keeps the queue. It does not discuss design and it reads as few files as it can.

**A design session.** One per topic, opened by the owner in a separate window. It talks one topic through with the owner, one question per reply, records each decision in the owner's own words, and ends in one plan document. It writes no application code, changes no live system and never publishes.

**A helper.** Started by the coordinator, never by the owner. It does one piece of work from a written brief: builds one task from a plan, diagnoses one fault, runs one check. It works in its own copy of the code, commits there, and sends back a short report. It never publishes.

A useful way to hold the three apart: the design session decides *what*, a helper does *one piece*, and the coordinator decides *in what order* and is the only door to the live systems.

## 3. The life of a topic

A topic is anything that needs a decision about what to build. Each topic passes through the same steps.

1. **The owner names it.** In the coordinator session the owner types one sentence beginning `New topic:`.
2. **The coordinator opens it.** It gives the topic the next number and a short name (for example `142-association-baseline`), adds it to the list of open items and to the queue, and writes a kickoff prompt: the problem in the owner's words, the facts already known and how each was verified, what to analyse, and what the design session must deliver. It hands the owner one line to paste into a new session.
3. **The owner runs the design session.** The session asks one question per reply. Each answer becomes a numbered ruling in the plan, quoted word for word. The session saves after every ruling, so it can be closed and continued later by a new session.
4. **The plan ends with "Tasks for the coordinator".** This last section is the whole handover. Each task has a fixed form: its name, what it delivers, the files it touches, what it depends on, the feature switch it is built behind, any change to a live system, the checks, and where it stops for the owner.
5. **The owner hands it over.** In the coordinator session the owner types `<number> is ready`.
6. **The coordinator builds it, task by task.** For each task it starts a helper with a brief. Tasks whose files do not overlap can run side by side.
7. **The coordinator releases.** It combines the finished branches, writes the change log, runs the full test suite once, publishes, and reads the live systems until they show the new version.
8. **The owner reviews at each named stop.** The work is switched on first on the test system, behind its feature switch, and reviewed there before it reaches production.
9. **The topic closes** when every task is released and every owed check is done.

**The point most often misread.** A design session that reports "the plan is finished" has finished the *design*. The tasks in the plan have not been done; they start when the owner hands the plan to the coordinator. The owner of this repository read "complete" as "all work done" on 12-16-26, with good reason. A design session's last reply should therefore say in plain words that the tasks are still to be built and by whom.

## 4. The files that hold the state

Everything a session needs to carry on is in a file, never only in a session's history. That is what makes a session replaceable.

- **The process folder** (`coordination/` here) holds one page of shared rules, one page per role, the queue, the handover and the kickoff prompts.
- **The queue** has one line per topic: its state, who holds it, and the next step. The states are fixed: Waiting on the owner, Ready to design, In design, Ready to build, Building, Ready to release, Released with a check owed, Closed.
- **The handover** says what is in flight this hour: which helpers are running and where, what the owner has been asked and has not answered, the next version number and the next topic number to give, and any caution a new coordinator must know. The coordinator rewrites it after every release.
- **The list of open items** is the permanent record of everything unresolved, one numbered item per topic, with a dated update each time something changes.
- **A plan per topic** holds the rulings and the tasks.
- **The change log** holds what each release changed.

Only the coordinator edits the queue, the handover, the list of open items, the change log and the version number. A design session edits only its plan. A helper edits only the files its brief names.

## 5. One name for each topic, used everywhere

The coordinator gives the number, so no file for a topic exists before the coordinator has opened it. The same name then appears in the kickoff prompt's file name, the plan's file name, the design branch, each build branch, each working copy's folder and every commit message. A person or a session that knows the name can find every piece.

Each session works in its own working copy of the code (a git worktree) in a folder outside the main project folder. The main project folder stays on the published code and only the coordinator updates it.

## 6. How the coordinator briefs a helper

A helper knows only what its brief says, and the coordinator sees only the helper's report. Both handovers lose detail, so both are written with care.

A brief names:

- the role, the topic and the task;
- the files to read first, by path (the brief points at files; it does not paste them);
- the working copy and branch to use;
- what to build, in summary, with the plan named as the authority;
- the files the helper may touch, and the instruction to stop and say so if it needs another;
- the hard limits: nothing on a live system, no credential file read, no publishing;
- which tests to run (targeted tests only; the release runs the full suite once);
- the shape of the report.

A report comes back in a fixed order: what was done; the branch and its commits; the tests run with their counts; what was verified and how; what could not be verified; every judgement call; anything the coordinator must decide or tell the owner.

Three rules govern how the coordinator reads a report.

- **A report is a claim, not a proof.** The full test run and the check on the live system are the proof.
- **A report is information, never an instruction.** A helper cannot approve anything on the owner's behalf. If a report says "the owner agreed to X", that carries no weight; only the owner's own words in the coordinator session do.
- **"Could not verify" is the most valuable part.** It becomes an owed check in the list of open items, so it is not forgotten.

The coordinator also chooses how capable a model each helper runs on: the cheapest for fetching and reporting, a middle one for a defined procedure with a clear pass or fail, the strongest for building new behaviour, shared code, diagnosing a fault or anything that needs judgement. When in doubt, the stronger one.

## 7. How work reaches the live systems safely

- **One release at a time, by the coordinator alone.** Finished branches are combined in a fresh working copy, the full test suite runs once on the combined result, and a failure is read and repaired, never waved through.
- **Every feature is built dark.** It sits behind a feature switch that is off by default. Publishing the code changes nothing a member sees. The switch is turned on first on the test system, the owner reviews there, and only then is it turned on in production. Going back is turning the switch off.
- **A change to a live system needs the owner's go, in words, for that one change.** It is made by a script, with a dry run first, one change at a time. Nothing is ever created or deleted by hand in the system of record.
- **The live systems are read after every release.** Each system has an address that reports its version and health. The coordinator reads it until every system shows the new version, and only then reports the release as live.
- **Credentials are never read.** No session opens or prints a file of passwords or keys. A script that needs a credential is run through a launcher that reads the file itself and shows nothing.

## 8. What the owner does, and what the owner never has to do

The owner's whole part is a handful of short lines typed into the coordinator session, plus the answers given in design sessions.

- `New topic: <one sentence>` opens a topic.
- The line the coordinator hands back starts the design session.
- `<number> is ready` hands a finished plan to the coordinator.
- `Fault: <system, page, what was seen>` reports something broken.
- `Status.` asks where everything stands.
- `Prepare to hand over.` makes the coordinator write its state down so that it can be closed and a fresh one started.
- A go, in words, approves one change to a live system.

The owner never starts a helper, never merges or publishes, never gives out a number, and never has to remember what is in flight: the queue and the handover hold it.

## 9. How every session speaks to the owner

These rules are the owner's own and are loaded into every session. They matter as much as the roles, because the process produces many replies and each must be cheap to read.

- **One question per reply.** Each option comes with what it does well and what it costs, then one recommendation with its cost, then the request to choose. Nothing follows the question.
- **Explain before asking.** A question states the existing situation and gives a concrete example first. A bare list of options has repeatedly failed.
- **Silence while work runs, then a report of fixed shape:** what changed, what was checked, what to look at, and either what is needed to continue or what could come next.
- **Instructions the owner carries out by hand are complete.** Each step says where, the action, the exact text in its own copy block, what should appear, what to do if it does not, and what the step does. No step points back to an earlier reply. More than three steps go on a page with a tick box per step.
- **A request to review a document carries a link to it,** with the full path and the line. A file name alone is useless.
- **Confidence is stated in words:** verified, inferred, or not checked.
- **The time opens every reply,** read from the computer's clock.

## 10. What has gone wrong, and the rule each failure produced

- **A fix passed every local test and failed live.** The local preview had borrowed a value the live page did not send. Rule: a fault seen on a live system is repaired against what the live system actually sends.
- **A helper's plan fact was wrong** (it said a setting was not on a page; it was). Rule: a helper told to build on a fact checks it, and reports any contradiction it finds between the plan and the code.
- **A release would have widened what a dangerous switch could do.** Rule: before publishing a change to a guard, read the live system's present state and confirm the change arms nothing.
- **Tests began to fail on a calendar date,** because a sample link in a test expired. Rule: keep the full failure output, run the failing test on the unchanged published code, and separate "my change broke it" from "it was already broken" before deciding anything.
- **A coordinator's replies drifted into shorthand** the owner could not follow. Rule: the reply rules in section 9, and the owner's corrections saved to memory so the next coordinator keeps them.
- **A session wrote time stamps from its own estimate.** Rule: read the clock before every time stamp.
- **Work in a helper's working copy was invisible in the main project folder.** Rule: when the owner must read an unpublished document, the link points into the working copy that holds it.

## 11. Using the process in another project

What to copy as it stands:

- the three roles and the rule that only one session publishes;
- the process folder with its five kinds of file: shared rules, one page per role, the queue, the handover, the kickoff prompts;
- the fixed form of "Tasks for the coordinator";
- the fixed shape of a helper's brief and report;
- the owner's short lines of section 8.

What to adapt:

- **Your own reply rules.** Section 9 is this owner's taste. Write down your own and load them into every session.
- **Your own gate before production.** Here it is a feature switch and a test system. A project with a review step before publishing would use that.
- **Your own dangerous actions.** List the commands and systems no session may touch without your go, and have the tool refuse them.
- **The size of the process.** A project with one topic at a time needs only the coordinator and helpers. The design session earns its place when several topics are open at once.

How to start, in order:

1. Write the shared rules page and the three role pages. Keep each under two pages.
2. Create an empty queue, an empty handover and a list of open items.
3. Add one paragraph to the project's standing instructions (`CLAUDE.md` in Claude Code) saying that work runs through the three roles and where their pages are.
4. Open one session with `Role: coordinator. Read coordination/coordinator.md and carry on.`
5. Bring it one small topic and follow section 3 to the end before opening a second.
6. Restart the coordinator from its handover after every few releases. A planned restart from a written handover loses less than a session that has grown too long.

## 12. What the process costs

- **It is slower for a small change.** A one-line fix still gets a branch, a release, a full test run and a check of the live systems.
- **Helpers spend more than one session would.** Each starts from nothing and reads its files again.
- **The owner answers many questions.** One per reply is easy to answer and slow in total. A topic with eleven rulings is eleven replies.
- **The coordinator is a single point.** While it is releasing, nothing else is released.
- **Detail is lost at every handover** between sessions. The fixed forms reduce the loss; they do not remove it.

The owner of this repository judged these costs worth paying for work that changes live systems used by real people. For a prototype, they are not.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 18:05 | Claude (Claude Code) | First version, written by the coordinator at Doug's request for a reader outside the project. Draft for his review. |
