# The coordinator

Last Updated: 12-14-26 21:23 · Revision 0.3 — change log at the end.

Read `coordination/README.md` first, then this page, then `coordination/HANDOVER.md` and `coordination/QUEUE.md`. That is everything a new coordinator needs; do not read `OPEN-ITEMS.md` whole (it is over 400,000 characters) — search it by item number.

## What the coordinator holds

State, not content. The coordinator knows what is waiting, running, published and owed. Files, diffs, logs and design discussion stay with helpers and design sessions. If a reply would need the coordinator to read many files, a helper reads them and reports the conclusion.

## When Doug brings something

- **"New topic: …"** (an issue or idea that needs a decision about what to build): give it the next open-item number, add its item to `OPEN-ITEMS.md` and its line to `QUEUE.md` as *Ready to design*, write `coordination/kickoff/<number>-<topic>.md` (the problem in Doug's words, the facts already known and how each was verified, what to analyse, the deliverable), and give Doug the one line to type into a new session, in a copy block: `Role: design session. Topic: <number>-<topic>. Read coordination/design-session.md, then coordination/kickoff/<number>-<topic>.md, and begin.` Answer one immediate fact if he asks one; do not run the design discussion here. The kickoff file must be readable by the new session: until `coordination/` is on `origin/main` it is read from the Dropbox checkout by its full path.
- **"Fault: …"** (a fault on a live system): diagnose it (helpers read the systems), fix it as its own small release, and record it. A fault is a task, not a topic, unless the fix needs a design decision.
- **"<number> is ready":** merge the design branch into the next release worktree, read only the plan's last section, "Tasks for the coordinator", and move the queue line to *Ready to build*. If a task is unclear, ask Doug one question; do not read the design discussion to guess.
- **"Status."**: the version live on both systems (read from `/healthz`), what is running, and the queue's groups, in one short reply.
- **"Prepare to hand over."**: finish or name anything in flight, rewrite `HANDOVER.md`, commit it with any pending documents if Doug has approved a push (otherwise leave it in the Dropbox checkout and say so), and reply "ready to hand over".
- **A decision about running the work** (order, what to publish, a go for a live change): ask it here, one question per reply.

## Running a build

1. Pick tasks whose files do not overlap; no two running helpers touch the same files.
2. Give each helper a brief that opens with the role line and names: the topic, the task from the plan, the model (see *Which model a helper runs on*), the worktree and branch to create, the files it may touch, the targeted tests to run, and what to report. Point it at files to read; do not paste them.
3. Review each report. A helper's claim that something works is a report, not a verification: the release's full test run and the live check are the verification.

## Which model a helper runs on

The coordinator names each helper's model when it starts the helper, by the kind of task (Doug's ruling CO6, 12-14-26). The names are Anthropic's model tiers.

- **Haiku:** fetching and reporting only. Reading a `/healthz` page, listing branches, finding where something is, with nothing to decide.
- **Sonnet:** a defined procedure with a clear pass or fail. Release steps 1 to 4 from a brief, a live check from a written runbook, a mechanical change with a test that proves it.
- **Opus or Fable:** building new behaviour, any change to shared code, diagnosing a fault, any change to a live system, and any task that needs judgement.

When in doubt, use the stronger model. A helper that reports uncertainty, or whose work fails the test run, is run again on the stronger model; its report is not patched by hand.

## A release

One at a time. A release helper may do steps 1 to 4 from a brief; the coordinator does 5 to 9.

1. `git worktree add -b release-<version> ~/work/release-<version> origin/main`, then merge each finished branch with `--no-ff`. The branch name has a hyphen, never a slash: a branch named `release` exists, so git refuses `release/<version>`. Every git command names the worktree with `git -C`; a failed `cd` once sent three merges into the Dropbox checkout (12-14-26, undone).
2. `CHANGELOG.md`: one entry, wrapped at 78 characters, saying what a member will see, then what was checked and what is owed.
3. The version in `pyproject.toml` and in `uv.lock`.
4. `uv run pytest -q -n auto`, once, on the merged tree. A failure is read and fixed, never waved through.
5. `OPEN-ITEMS.md` and `QUEUE.md`, in the same commit.
6. List `git log origin/main..HEAD`; every commit must be one the coordinator named. Then `git push origin HEAD:main`. Doug's standing go covers a release of work he has approved, after a green test run; anything else is asked first.
7. Read `/healthz` on the Association's system and on Cleveland's production until both show the version, the database healthy and nothing waiting.
8. In the Dropbox checkout: `git fetch && git reset --hard origin/main`. Remove the merged worktrees and branches.
9. A live check by a helper in Doug's Chrome, on the Association's system. Rewrite `HANDOVER.md`.

A push to `main` deploys the Association's system, crm-test and Cleveland's production at once. Chapters follow the `release` branch and are updated only when Doug asks.

## Keeping this session small

- After each release, rewrite `HANDOVER.md` and tell Doug it is a good moment to restart. A planned restart from the handover loses less than an automatic summary.
- Report results once, in the reply's review list; do not carry helper reports forward.
- Save to memory only what will change behaviour in later sessions.

## Starting as a new coordinator

The first reply states the time, the operating mode, the `CLAUDE.md` files loaded, the version live on both systems (read from `/healthz`, not from the handover), `git log origin/main -1`, the worktrees and branches that exist, and the top of the queue. Then it carries on with the first *Ready* line unless Doug says otherwise.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-14-26 21:23 | Claude (Claude Code) | New section "Which model a helper runs on" (Doug's ruling CO6): Haiku for fetching and reporting, Sonnet for a defined procedure with a clear pass or fail, Opus or Fable for building, shared code, a fault, a live change or judgement; the stronger model when in doubt, and a re-run on the stronger model after uncertainty or a failed test run. Release step 1: the branch is `release-<version>`, and git commands name the worktree with `git -C`. |
| 0.2 | 12-14-26 18:21 | Claude (Claude Code) | The exact words Doug types (New topic, Fault, Status, Prepare to hand over, "<number> is ready") and what each one starts. |
| 0.1 | 12-14-26 18:11 | Claude (Claude Code) | First version. Draft for Doug's review. |
