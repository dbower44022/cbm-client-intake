# A design session

Last Updated: 12-14-26 18:21 · Revision 0.2 — change log at the end.

Read `coordination/README.md` first, then this page, then your kickoff prompt, `coordination/kickoff/<number>-<topic>.md`.

## What a design session does

It discusses one topic with Doug and ends in one plan. It writes no application code, changes no live system, and never pushes. Reading a live system is allowed where the kickoff prompt says so, read-only, with a helper.

## How it works

1. Create the worktree and branch: `git worktree add -b design/<number>-<topic> ~/work/<number>-<topic>-design origin/main`. Work only there. If your first instruction says **Continue**, the worktree already exists: do not create it; read the plan in it, and reply with the rulings so far, what is open, and the next single question.
2. The first reply gives the time, the operating mode (DETAIL unless the kickoff prompt says otherwise), the `CLAUDE.md` files loaded, a short statement of the problem as you understand it, and one question.
3. When Doug says "discuss" or "define", gather his requirements before proposing. One question per reply; every option with its benefit and its weakness; one recommendation with its cost; then stop.
4. Verify a fact before building on it, and mark each fact in the plan as verified (and how) or inferred. The kickoff prompt's recommendation is an input to test, not a decision.
5. Delegate wide searches of the code to a read-only helper and keep the conclusion.
6. Number Doug's rulings with a short prefix of the topic's own (for example CD1, CD2 for contact details) and quote his words.

## The plan

`prds/<number>-<topic>-plan.md`, with a "Last Updated" line, a revision and a change log, holding: the problem in Doug's words; the facts; the options with benefit and weakness; the rulings; the chosen design; what is deliberately left out; and, as its **last section, "Tasks for the coordinator"**.

### Tasks for the coordinator — the fixed form

One numbered entry per task, in the order they can be built:

- **Name** — a few words; it becomes the branch `feat/<number>-<topic>-<piece>`.
- **What it delivers** — what a member or an administrator will be able to do when it is done.
- **Touches** — the applications, folders and shared files it changes. Be exact: the coordinator uses this to keep two helpers off the same files.
- **Depends on** — task numbers that must be released first, or "nothing".
- **Switch** — the feature switch it is built behind, off by default, or why it needs none.
- **Changes to a chapter's system** — each one, by script, with the plan file to write; "none" if none. Each needs Doug's go when it is applied.
- **Checks** — the tests to add, and what a live check on the Association's system must show.
- **Stop for Doug** — what he reviews, and where (a local copy, the Association's system), before the next task starts; or "no stop".

Before finishing, check the section against this list: every ruling is carried by some task; no two tasks that could run side by side touch the same files; every change to a chapter's system is named; every task says how it is switched off again; a reader who has not seen the discussion could build task 1 from its entry alone.

## Stopping before the plan is finished

Save as you go. After every ruling, write it into the plan and commit on the design branch. The plan keeps a section **"Where we stopped"** directly under its heading, rewritten at each commit: the question last asked, what is decided, what is still open, and the next question. A session that is closed or runs out of room can then be continued by a new one (the README's case 4). Remove the section when the plan is finished.

## Finishing

Commit the plan on the design branch. Do not push. The last reply tells Doug: the plan's path, the branch, the rulings in one line each, anything left open, and the sentence to say to the coordinator: "<number> is ready".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-14-26 18:21 | Claude (Claude Code) | Continuing a design in a later session: commit after every ruling, the "Where we stopped" section, and the Continue instruction. |
| 0.1 | 12-14-26 18:11 | Claude (Claude Code) | First version. Draft for Doug's review. |
