# Build orchestrator — the Integrations tab of System Settings

Last Updated: 12-02-26 11:50 · Revision 0.20 — see change log at the end.

This file runs the whole build of the Integrations tab. It names the phases,
the prompt for each one, the rules that every phase session follows, and the
stopping points where the work pauses for Doug. The design is
`prds/integrations-tab-plan.md`; this file never restates or changes it.

## How the build runs

- **One phase per Claude Code session**, rooted in
  `~/Dropbox/Projects/cbm-client-intake`. Each session is started with that
  phase's prompt, pasted in full.
- **Each phase prompt is written after the phase before it has been reviewed**,
  so it starts from what was actually built. The session that closes a phase
  writes the next phase's prompt as a draft. Doug approves the draft before the
  next session starts.
- **One session on this build at a time.** Parallel sessions share one git index
  ([[parallel-sessions-share-one-git-index]]).
- **Doug moves the pointer.** No session starts the next phase on its own.

## The phases

| Phase | What it builds | Prompt | State |
|---|---|---|---|
| 0.18 | 11-15-26 13:10 | Claude (Claude Code) | State column: phase 9 pushed 11-15-26. |
| 1 | The framework: the integration registry, the sub-tab shell, the status line, the "in use" settings and their guard, the `INTEGRATIONS_TAB` switch, and moving the settings | `prompts/integrations-tab-phase1-prompt-v0.1.md` | Built v0.321.0, 11-13-26; reviewed by Doug 11-15-26 |
| 2 | The integration test for EspoCRM, Google Workspace and Zoom | `prompts/integrations-tab-phase2-prompt-v0.1.md` | Built v0.322.0, 11-13-26; reviewed by Doug 11-15-26 |
| 3 | The integration test for Fathom, Constant Contact, Lob, Twilio, Anthropic and YouTube | `prompts/integrations-tab-phase3-prompt-v0.1.md` | Built v0.323.0, 11-13-26; awaiting Doug's review |
| 4 | The setup checklist: the step-file keys, the automatic checks, the hand ticks, the missing steps | `prompts/integrations-tab-phase4-prompt-v0.1.md` | Built v0.325.0, 11-13-26; awaiting Doug's review |
| 5 | The nightly integration test and its alert | `prompts/integrations-tab-phase5-prompt-v0.1.md` | Built v0.326.0, 11-13-26; awaiting Doug's review |
| 6 | The diagnosis agent and fix plans | `prompts/integrations-tab-phase6-prompt-v0.1.md` | Built v0.327.0, 11-13-26; awaiting Doug's review |
| 7 | The setup assistant and setup plans | `prompts/integrations-tab-phase7-prompt-v0.1.md` | Built v0.329.0, 11-13-26; awaiting Doug's review |
| 8 | The wizard, piloted on Zoom (plan § 10, rulings W1 to W6) | `prompts/integrations-tab-phase8-prompt-v0.2.md` | Built v0.331.0, 11-14-26; awaiting the live pilot on crm-test (stopping point 3). (v0.1 is superseded: it becomes phase 11.) |
| 9 | The Zoom split into Zoom Webinars and Zoom Meetings (plan `prds/events/event-hosting-plan.md`, EH1, EH5, EH7, EH8), then the other integrations' wizard screens | `prompts/integrations-tab-phase9-prompt-v0.2.md` | Built v0.333.0 (the split) and v0.334.0 (every integration's screens), 11-15-26 (pushed 11-15-26); awaiting Doug's review |
| 10 | The removal of the checklist display, setup plans and fix plans (ruling W4) | `prompts/integrations-tab-phase10-prompt-v0.1.md` | Built v0.335.0, 11-15-26 (pushed 11-15-26); awaiting Doug's review |
| 11 | Documentation, and the live review on the Business Mentors Association's system (the test system since 11-14-26) | `prompts/integrations-tab-phase11-prompt-v0.1.md` | Done 12-02-26: documentation 11-15-26; live review walked to the end 11-15-26 to 12-02-26, its findings fixed in v0.336.1 to v0.339.2 and v0.365.1 to v0.366.7 (all pushed except v0.366.7). **The build's eleven phases are done.** What is still owed, and the production decision, are in `OPEN-ITEMS.md` #82 |

The session closing each phase updates the **State** column.

## Rules for every phase session

**Reading, before any code.**

- `prds/integrations-tab-plan.md` in full. **Its rulings, I1 to I13, are
  settled.** A session does not re-open them. A session that finds a ruling
  cannot be built as written stops and puts that to Doug.
- The root `CLAUDE.md` and `setup/CLAUDE.md`. Any other folder's `CLAUDE.md`
  named by the phase prompt.
- `OPEN-ITEMS.md` item 82, which phase 1 creates, for what is owed.

**Operating mode.** DETAIL, this repository's default. The phase prompt names
its stopping points. Between two stopping points the work proceeds without
asking. Follow-on detail is announced as "decided unless you object" and does
not stop the work, except a choice that changes what a user sees or receives,
which goes to Doug as a decision.

**Building.**

- **Everything is built dark** behind `INTEGRATIONS_TAB`, default off. While
  the switch is off, System Settings behaves exactly as before, and a test
  proves it.
- **Every change to a setting goes through the existing checked save path**
  (`core/settings_store.py`, `setup/verify.py`), including the changes a fix
  plan or a setup plan makes. No phase writes `app_setting` any other way.
- **A secret's value never leaves the server and never reaches the Claude
  API.** Only "set or not set" and the time it last changed.
- **The application carries out a plan; the agent only writes it** (ruling
  I10). No phase gives the diagnosis agent or the setup assistant a tool that
  changes anything.
- The repository's conventions hold: `busy.js` loaded first on the page, no
  page-width cap, action buttons never disabled or hidden, the `{{org}}` and
  `{{abbr}}` tokens, the shared grid for any grid, a CRM-facing feature that
  detects its field from metadata, best-effort side effects that never fail the
  user's save.
- A new database table comes with an Alembic migration. A new store borrows the
  shared engine (`core/store.shared_engine`).
- Any Claude API code follows the `claude-api` skill: load it before writing
  that code.

**Closing a phase.**

1. All tests pass: `uv run pytest -q`. State the count.
2. The version is bumped in `pyproject.toml` (a minor version for a phase that
   adds a capability). `CHANGELOG.md` gets the entry.
3. `OPEN-ITEMS.md` item 82 is updated: what is built, what is owed.
4. The plan's change log gets one line naming the phase and the version.
5. The **State** column above is updated.
6. Commit, Conventional Commits style, staged and committed in one step, then
   audited with `git show --stat`. **Do not push.** Doug reviews and pushes.
7. The next phase's prompt is written as a draft, revision 0.1, from this
   file's rules and what the phase actually built.
8. The reply is a review list, then **What next**, as the Reply Format standard
   requires.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.20 | 12-02-26 11:50 | Claude (Claude Code) | State column: phase 11 done, the build closed. |
| 0.19 | 11-21-26 23:58 | Claude (Claude Code) | State column: phase 11 in progress; its resume prompt. |
| 0.17 | 11-15-26 12:44 | Claude (Claude Code) | Phase 11 prompt approved by Doug. Revision 0.15's change-log row, written into the phase table by mistake, moved here. |
| 0.16 | 11-15-26 12:42 | Claude (Claude Code) | State column: phase 10 built (v0.335.0); phase 11 prompt drafted, for the Business Mentors Association's system rather than crm-test. |
| 0.15 | 11-15-26 11:47 | Claude (Claude Code) | Phase 10 prompt approved by Doug. |
| 0.14 | 11-15-26 11:23 | Claude (Claude Code) | State column: phase 9 built (v0.334.0); phase 10 prompt drafted. |
| 0.13 | 11-15-26 02:50 | Claude (Claude Code) | State column: phase 9 part one built (v0.333.0). |
| 0.12 | 11-15-26 02:25 | Claude (Claude Code) | State column: phases 1 and 2 reviewed (Doug, 11-15-26). |
| 0.11 | 11-14-26 14:10 | Claude (Claude Code) | Phase 9 gains the Zoom split (event-hosting plan, Doug 11-14-26); its prompt is to be rewritten. |
| 0.10 | 11-14-26 01:40 | Claude (Claude Code) | State column: phase 8 built (v0.331.0); phase 9 prompt drafted. |
| 0.9 | 11-14-26 00:11 | Claude (Claude Code) | The wizard (plan § 10, rulings W1 to W6, Doug 11-13/14-26): phase 8 becomes the wizard pilot on Zoom; phases 9 to 11 added. |
| 0.8 | 11-13-26 17:45 | Claude (Claude Code) | State column: phase 7 built (v0.329.0); phase 8 prompt drafted. |
| 0.7 | 11-13-26 12:12 | Claude (Claude Code) | State column: phase 6 built (v0.327.0); phase 7 prompt drafted. |
| 0.6 | 11-13-26 11:04 | Claude (Claude Code) | State column: phase 5 built (v0.326.0); phase 6 prompt drafted. |
| 0.5 | 11-13-26 10:30 | Claude (Claude Code) | State column: phase 4 built (v0.325.0); phase 5 prompt drafted. |
| 0.4 | 11-13-26 01:42 | Claude (Claude Code) | State column: phase 3 built (v0.323.0); phase 4 prompt drafted. |
| 0.3 | 11-13-26 01:21 | Claude (Claude Code) | State column: phase 2 built (v0.322.0); phase 3 prompt drafted. |
| 0.2 | 11-13-26 00:36 | Claude (Claude Code) | State column: phase 1 built (v0.321.0); phase 2 prompt drafted. |
| 0.1 | 11-12-26 23:59 | Claude (Claude Code) | Created from plan revision 0.3: eight phases, the rules for every phase session, the closing steps. |
