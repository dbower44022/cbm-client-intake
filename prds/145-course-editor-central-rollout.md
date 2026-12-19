# 145 — Courses on the central system: the rollout

Last Updated: 12-19-26 11:27 · Revision 0.3 — change log at the end.

**Status:** draft. Nothing here has been run. Every step that changes a live system waits for Doug's go, given in words for that step.

This file is the plan file named by tasks 3 and 4 of `prds/145-course-editor-plan.md`. It holds the live steps of task 3 (`central-store`): the course store switched on and the repository courses copied in, first on the Association's test central system, then on the production central system. Task 4 (`chapter-fetch`) adds its own steps here when it is built.

## What the steps change, and how each is undone

- **Switching on *Central services — courses* (`CENTRAL_COURSES`).** The central system then answers chapters' course requests (API 1.5) and its People page offers the *Trainer* and *Course approver* roles. No chapter reads the courses until task 4's switch is on, so a trainee sees no change. Undone by switching it off: the course requests answer Not found again, the two roles are neither offered nor in force, and a role already granted stays held for when it is on again.
- **The import's dry run.** Reads `training/` and the central database; writes nothing.
- **The import.** Copies every course folder in `training/` into the central system as a published course at its repository revision, with its pictures, apart from the two test courses (`reminder-test`, `onboarding-test`), which are never copied (D9). It writes one line in the central system's History tab. A second run changes nothing: a course the central system already holds is left as it is. It cannot be undone from a screen; nothing in the course store is ever deleted (D10). While task 4's switch is off on every chapter, the imported courses reach no one.

## Before either system

- The release carrying task 3 must be live there. The Association's test application tracks `main`, so a push of the release reaches it. The production central system (`bma-central`) tracks `release`, so it gets the code only with the weekly release train (`scripts/cut_release.sh` and the push of the tag and `release`).
- `/healthz` on that system reports the release's version, and its migrate job has run `0071_central_courses`.

## Step 1 — the Association's test central system

The Association's test application (`bma-intake`, app id `1944c6a4-ac65-4982-bad1-d3f637d91fb5`, https://apps.businessmentorsassociation.org/) is its own test central system, with a CRM, so its System Settings page can be used.

1. **Switch on** (Doug's go needed). The Association's application, System Settings (`/setup`), Settings tab, *Central services* heading, *Central services — courses*: on. It is read per request; no restart.
2. **Import, dry run** (Doug's go needed, as it runs in the console). DigitalOcean, the Association's account, Apps, `bma-intake`, Console, component `web`:
   - `cd /app`
   - `.venv/bin/python scripts/import_courses_to_central.py`
   - The script reads the switches as the running application does: the environment with the System Settings overrides over it. Its first line says which (`Settings: the environment with N System Settings override(s) over it, …`); a line saying the overrides *could not be read* means the switch turned on in step 1 is not seen, and `--apply` will refuse.
   - Expected: one line per folder in `training/`; every real course *would import*; `onboarding-test` and `reminder-test` *left out (a test course, kept in the repository only)*; the last line `11 course folders in training/: 9 would import, 2 left out. Dry run: nothing was written; add --apply to import.` (counts as of 12-19-26; compare with `training/` at the release).
3. **Import** (Doug's go needed). Same console:
   - `.venv/bin/python scripts/import_courses_to_central.py --apply`
   - Expected: the same lines with *imported*; the last line `11 course folders in training/: 9 imported, 2 left out.` The History tab of Central services shows *Import courses* by *The deployment's console*.
4. **Check** (no change): the import's count matches `training/` (9 imported). The course endpoint (`POST /central/api/v1/courses/version`, answering `count` 9 and `apiVersion` 1.5) is first called by a real chapter when task 4's fetch is built and switched on at the Association; until then it is checked by the tests only, never with a token read from a system.

## Step 2 — the production central system (`bma-central`)

`bma-central` (app id `aee3a78c-c79f-41a0-85b8-76743931c5ca`, https://central.businessmentorsassociation.org) has no CRM, so no one can sign in to its System Settings: its settings change only in its spec.

1. **Switch on** (Doug's go needed). Add `CENTRAL_COURSES=true` to the `web` component's environment in `~/.config/cbm-central/central-app.yaml` on Doug's desktop computer, then apply the spec with `doctl --context bma apps update aee3a78c-c79f-41a0-85b8-76743931c5ca --spec ~/.config/cbm-central/central-app.yaml`. The update redeploys the commit already running (no code change).
2. **Import, dry run** (Doug's go needed). DigitalOcean, the Association's account, Apps, `bma-central`, Console, component `web`:
   - `cd /app`
   - `.venv/bin/python scripts/import_courses_to_central.py`
   - Expected: as in step 1.2.
3. **Import** (Doug's go needed). Same console:
   - `.venv/bin/python scripts/import_courses_to_central.py --apply`
   - Expected: as in step 1.3; the History tab shows *Import courses*.
4. **Check** (no change): the count matches `training/`, and an enrolled chapter (Cleveland) is answered at 1.5 once task 4 is built and its switch is on there.

Before either step 2 runs, the runbook page for Doug is written from these steps, with every value copied from its source and checked by opening it (`coordination/helper.md` rule 10); this file names the steps, it is not that page.

## Step 3 — the chapters fetch the courses (task 4)

Runs only after step 1 (the Association's test central system holds the imported courses). Each chapter, one at a time, each with Doug's go.

1. **Switch on at the Association** (Doug's go needed). The Association's application, System Settings (`/setup`), `COURSES_FROM_CENTRAL`: on. It is read per request; no restart.
2. **Check** (no change): the Training center lists the same courses with the switch on as with it off, and a trainee's ticks survive the switch.
3. **Later, each chapter the same way, one at a time** (Doug's go needed for each): switch `COURSES_FROM_CENTRAL` on in that chapter's System Settings, then make the same check.

## Prerequisite for the write-back script (task 7)

`scripts/export_courses_from_central.py` needs a chapter token for the central system. Recommended: enroll a separate chapter called "Repository" on the production central system, so the script's token belongs to no real chapter. This is a central change (Doug's go needed).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-19-26 02:00 | Claude (Claude Code, helper 145-course-editor task 3) | First version: task 3's live steps on the Association's test central system and on `bma-central` (switch on, import dry run, import), each with Doug's go. Built on Doug's "Build 145 now!!!" (12-19-26 01:43). |
| 0.2 | 12-19-26 02:11 | Claude (Claude Code, helper 145-course-editor integration) | Step 3: task 4's chapter switch-on (`COURSES_FROM_CENTRAL`, the Association first, then each chapter one at a time, each with Doug's go) and task 7's prerequisite, a "Repository" chapter token for the write-back script. Built on Doug's "Build 145 now!!!". |
| 0.3 | 12-19-26 11:27 | Claude (Claude Code, helper 145-import-overrides) | Step 1: the import script reads System Settings overrides over the environment, and its first line says which values it used. `--apply` had refused at the Association because the two switches were on only at System Settings and the script read the environment alone. |
