# Kickoff prompt — filter consistency changes (design session)

Last Updated: 12-15-26 01:15 · Revision 0.1 — change log at the end.

Doug starts this design session by opening a new Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and typing: `Role: design session. Topic: 137-filter-consistency. Read coordination/design-session.md, then coordination/kickoff/137-filter-consistency.md, and begin.` The session reads everything below the line.

---

Role: design session. Topic: 137-filter-consistency. Read coordination/design-session.md.

Operating mode: DETAIL.

## What this session is for

Doug wants changes to how filters behave across the applications' grids, so that they are consistent. This session gathers what he wants, analyses it and produces a plan. **It writes no application code and changes no live system.** Its one deliverable is a plan document, `prds/137-filter-consistency-plan.md`, with Doug's rulings recorded word for word and, as its last section, "Tasks for the coordinator".

Work the way Doug works: one question per reply, each option with its benefit and its weakness, one recommendation with its cost, then stop. Use full terms, define any named thing before asking about it, and read the time from `date` for every reply. Never use a popup question widget.

The session that wrote this prompt is the coordinator. It assigns every version number and every `OPEN-ITEMS.md` number and merges to `main`. This session does not push, does not edit the root `CLAUDE.md`, `CHANGELOG.md`, `pyproject.toml`, `uv.lock`, `OPEN-ITEMS.md` or anything under `coordination/`, and works in the worktree `~/work/137-filter-consistency-design` on the branch `design/137-filter-consistency` (never inside Dropbox).

## The problem, in Doug's words

Doug opened this topic on 12-15-26 01:15 with one sentence: "I need you to create a new design session for \"Filter Consistency changes\"". **He has not yet said what is inconsistent or what he wants changed.** The coordinator did not ask, because design discussion belongs here. The first job of this session is therefore to gather his requirements: ask him what he has seen, on which screens, and what he expects instead, before proposing anything. When Doug says "discuss" or "define", he means gather his requirements first.

## Facts established — verify any you build on

Read by the coordinator on 12-15-26 from `UI-STANDARDS.md` revision 0.44 and `prds/grid-standard-plan.md` in the repository at `4f73ff26` (v0.475.0); none was checked on screen.

- **The standing rule is UI-31, "Search and filters"**, rewritten 12-14-26 from Doug's rulings GS1 to GS11 (`prds/grid-standard-plan.md` § 2): one toolbar above every grid, one **Filter** button opening one panel in the page, **Clear** to the starting view, the label "Filtered by: …" that names filters and never values, one kind of control per kind of question, a grid may open already narrowed with **Show everything**, and a page declares its filters to the shared piece `frontend/shared/gridbar.js` and never writes its own.
- **Which grids are converted** is UI-31's "Built" paragraph and `prds/grid-standard-plan.md` § 6. Not converted at v0.475.0: the ranked list and the two-field table drawn by `frontend/shared/charts.js` (a helper is converting them for release 0.476.0, with Doug's ruling of 12-15-26 that the home page's dashboard tables become plain lists), and Marketing Management's three older Lists screens. The System Settings Integrations tables are left as they are, by decision.
- **A home page panel is not a grid and has no filter panel**: a filter of a panel's whole list is a tick item of its **Options ▾** (UI-38, UI-31).
- **Release 0.474.1 changed the shared toolbar** so that a filter is offered only while it has something to choose, after **Filter** opened an empty panel in Funder Management where every funder's status was blank. A filter that still holds a remembered choice stays offered.
- **Open questions about filters already recorded in open item 129, not yet ruled by Doug:** whether UI-31 gains the sentence "a filter with nothing to choose is not offered"; whether a status filter offers a "(none)" choice for records whose status is blank (not built).
- **Each application's own filter decisions** made while converting are in that application's `CLAUDE.md` and in § 6 of the plan, for example: Client Administration's engagements open on three statuses; Submission Admin's queue opens on every response status but Closed; the activity page opens on the last 7 days; Event Administration's Show filter turns to *Needs review* for one visit; the Workspace Directories declare their filters at run time from the CRM's fields.

## What to analyse, once Doug has said what he wants

- Which grids the inconsistency touches, read from the pages' own filter declarations, not from memory. A read-only helper may list every declaration (key, label, kind, starting value, where its choices come from) across the converted grids.
- Whether each change is a change to the rule (UI-31), to the shared piece (`gridbar.js`), or to individual pages' declarations.
- What a member's remembered filters do when a filter's definition changes.

## The deliverable

`prds/137-filter-consistency-plan.md`: the problem in Doug's words, the facts with how each was verified, the options considered, his rulings word for word, the chosen design, what is deliberately left out, and "Tasks for the coordinator" (each task: name, what it delivers, files touched, what it depends on, its switch if any, checks, and where it stops for Doug). Any change to `UI-STANDARDS.md` is written into the plan as the exact new text and made by the build, not by this session.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 01:15 | Claude (Claude Code) | First version, written by the coordinator when Doug opened the topic. |
