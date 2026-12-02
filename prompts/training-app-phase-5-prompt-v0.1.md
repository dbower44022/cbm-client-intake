# Kickoff prompt — the training application, phase 5: the help agent

Last Updated: 12-02-26 01:07 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-02-26.** Start a fresh Claude Code
session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read
this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds
phase 5 of `prds/training-app-plan.md`: rulings TR11 and TR12, decisions 13
to 15. Its stopping points are **stop 5a**, after the read-only sign-in for
the agent is specified and before any CRM change is made, and **stop 5**,
at the end. Between them, work proceeds without asking, except for a
decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded.
Open every reply with the local time from `date`. Raise `OPEN-ITEMS.md` #87
(the Association's baseline re-capture) at the start, as every session
touching the Association does.

**Other sessions work in this checkout.** Commit only this session's files,
staged and committed in one step, then audit with `git show --stat`. Do not
push unless Doug asks.

## Read first

- `prds/training-app-plan.md`: TR7, TR11, TR12, decisions 13 to 15, design
  § 5.6 and § 5.7, the `training_help` table in § 6, phase 5 in § 7, and
  the two phase 5 questions in § 9 (which model; whether `guides:` may name
  documentation-site pages).
- The `courses/` package as phases 1 to 4 built it (v0.362.0 to v0.365.0):
  `catalog.py`, `render.py` (`parse_signins`, the course's items and step
  numbers), `store.py`, `service.py` (`report`), `router.py`, and the
  course and report pages in `courses/frontend/`.
- The Integrations tab's Ask Claude, which TR11 follows: `integrations/diagnosis.py`
  (the call, the tools, the cost per answer, `scrub` of every secret),
  `integrations/wizard.py` and `setup/router.py` (the monthly budget
  check, `spent_this_month`), and `enrichment/research.usage_cost`.
  Read the `claude-api` skill before writing the call.
- `prds/chapter-network/crm-update-runbook.md` (how a CRM change is
  written, applied and verified) and `scripts/apply_crm_plan.py`. The
  `espo-crm-changes` skill the plan names is not installed on this
  computer; the runbook and the applier are its procedure.
- `training/ambassador-course/course.yaml`, which already lists `guides:`.
- The memory note on the System Settings fixture: every new setting needs its
  row in `tests/fixtures/setup_payload_before_integrations.json`.

## Known before this prompt

- **`training_help` does not exist yet.** Migration `0054_training_courses`
  made four tables, not five. Phase 5 adds `training_help` in a new
  migration, revision id under 32 characters.
- **The agent needs the training system's CRM address, which no setting
  holds.** `TRAINING_SYSTEM_URL` is the training system's *application*
  address (`{{training_url}}` in courses). Decision 15's
  `TRAINING_SYSTEM_API_KEY` needs a CRM address beside it. Propose the
  setting at stop 5a.
- **On the Association, the live application and the training system share
  one CRM.** The agent still reads through its own read-only key, never the
  application's org-wide key, so that what it can read does not depend on
  where it runs.
- Phase 4 left the History tab switched on at the Association and
  `onboarding-test` completed by Doug Bower; neither matters here.

## What phase 5 builds

1. **The read-only sign-in on the Association's CRM** (decision 15): a role
   that reads the training records the courses use and writes nothing, and
   an API user holding only that role. Written as a CRM handoff in Entity
   Manager vocabulary, applied after stop 5a, then verified twice: a read
   that must succeed and a write that must be refused.
2. **The settings** (§ 5.7): `TRAINING_HELP` (off), `TRAINING_HELP_MONTHLY_BUDGET`
   (25.0), `TRAINING_SYSTEM_API_KEY` (secret), and the CRM address from
   above, each with its fixture row.
3. **The side panel** (decision 13): *I need help* on every step of the
   course page. The chat opens beside the step and never covers it, and
   keeps that step as its subject until the trainee moves on. The panel
   says, before the first question, that questions are kept and read by the
   report team (TR12). The button is never hidden and never disabled: with
   the switch off, or the month's budget spent, it says help is unavailable
   and to ask the trainer.
4. **The agent** (§ 5.6): `POST /api/courses/{course}/help` with the step
   number. Its material is the step, the whole course and the guides its
   `course.yaml` lists; its tools search and read the training system's
   records and nothing else. It is told the trainee's initials and looks for
   their records first. No secret's value reaches it, the training sign-ins
   included, and every answer is scrubbed on the way out. Each call's cost
   is recorded, and the budget is checked before the next call.
5. **TR12 on the report**: each question and answer stored with course,
   revision and step, never the person; shown on the training report under
   the step, newest first.
6. Tests (the gate, the budget, no secret in the material or the answer, no
   person in the stored row, a tool that cannot write, the switch off), the
   full suite passing, a changelog entry and a version bump.

## Stop 5a

Before any CRM change, hand Doug: the handoff for the read-only role and API
user, named in Entity Manager terms; the proposed name of the CRM address
setting; and the session's answers to the two § 9 questions (the model,
defaulting to the other agents' `claude-opus-5-5` unless there is a reason
not to; and whether `guides:` may name documentation-site pages). Wait for
his approval of the handoff before applying it.

## Stop 5

Commit, then hand Doug a step-by-step page (the `instruction-discipline`
skill, built with `scripts/build_runbook.py`) for the check on the
Association. It names every sign-in by display name and username, never
"yourself", and starts each window's section by checking who *Signed in
as* reads. As Kitty Cat (`kitty.cat@bma.test`) in a private window: at
step 4.1 of the evaluation course, ask one "why" question and one "what
went wrong" question, and read both answers. Then, as Doug Bower
(`doug.bower@mentorsassociation.org`) in a normal window: the training
report, the evaluation course, both questions under step 4.1, with no name
beside them. Read the stored rows and the month's spend yourself, and do
not ask Doug to read what you can. Wait for his result before closing the
phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-02-26 01:07 | Doug | Approved as written. |
| 0.1 | 12-02-26 01:05 | Claude (Claude Code) | Drafted after stop 4 passed (12-02-26). Records two gaps found while drafting: `training_help` was not made by migration 0054, and no setting holds the training system's CRM address. |
