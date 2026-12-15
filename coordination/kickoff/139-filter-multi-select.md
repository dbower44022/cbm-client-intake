# Kickoff prompt — one-value filters that should take several values (design session)

Last Updated: 12-15-26 12:57 · Revision 0.1 — change log at the end.

Doug starts this design session by opening a new Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and typing: `Role: design session. Topic: 139-filter-multi-select. Read coordination/design-session.md, then coordination/kickoff/139-filter-multi-select.md, and begin.` The session reads everything below the line.

---

Role: design session. Topic: 139-filter-multi-select. Read coordination/design-session.md.

Operating mode: DETAIL.

## What this session is for

Doug wants some of the grid filters that let a member choose only one value changed so that a member can choose several. This session gathers which filters and why, analyses what each change costs, and produces a plan. **It writes no application code and changes no live system.** Its one deliverable is a plan document, `prds/139-filter-multi-select-plan.md`, with Doug's rulings recorded word for word and, as its last section, "Tasks for the coordinator".

Work the way Doug works: one question per reply, each option with its benefit and its weakness, one recommendation with its cost, then stop. Use full terms, define any named thing before asking about it, and read the time from `date` for every reply. Never use a popup question widget.

The session that wrote this prompt is the coordinator. It assigns every version number and every `OPEN-ITEMS.md` number and merges to `main`. This session does not push, does not edit the root `CLAUDE.md`, `CHANGELOG.md`, `pyproject.toml`, `uv.lock`, `OPEN-ITEMS.md` or anything under `coordination/`, and works in the worktree `~/work/139-filter-multi-select-design` on the branch `design/139-filter-multi-select`, created from `origin/main` (never inside Dropbox). **The Dropbox checkout was behind `origin/main` when this was written** (at v0.482.0; `origin/main` was v0.484.2), so read the plans named below from the worktree made from `origin/main`, not from the Dropbox folder.

## The problem, in Doug's words

Doug, 12-15-26 12:57: "I need to start a new design session around filters. Some of the filters that only select one option need to be changed to multi-select". **He has not yet said which filters, or what he was doing when he wanted several values.** The coordinator did not ask, because design discussion belongs here. The first job of this session is to gather that: which grids, which filters, and the question he was trying to answer with each.

## Facts established — verify any you build on

Read by the coordinator on 12-15-26 from the released code and plans at `origin/main` (v0.484.2) and from the helpers' reports of that day.

- **Topic 137, filter consistency, is the work this follows.** Its plan is `prds/137-filter-consistency-plan.md` (rulings FC1 to FC5). Its tasks 1 and 2 are released behind the setting `FILTER_FORMS`, which is on at the Association's system since 12-15-26 12:11 and off at Cleveland's production. Its task 3 (the rule written into `UI-STANDARDS.md` UI-31, the setting removed, each page script's old declarations dropped) has NOT started: it waits for Doug's review of tasks 1 and 2 on the Association. **Task 3 edits the filter declarations in about twenty page scripts, the same lines a change from one value to several would edit.** The plan of this session must say how the two are ordered.
- **The plan of topic 137 holds an inventory of every filter** (section "Inventory of filters"), with each filter's kind. It is the starting list of the one-value filters.
- **How a filter's kind is declared today** (`frontend/shared/gridbar.js`): `several` and `long` are drawn as tick boxes; `one`, `steps`, and `long` with `many: false` are drawn as round buttons with "Any" first (ruling FC3, "round buttons for a one-value filter"); `typed` is a typed box. So changing a filter from one value to several is, in the browser, a change of its declared kind, and FC3 then draws it as tick boxes with no "Any".
- **Where a filter is applied decides the cost.** A filter the browser applies (declared with `field` or its own `test`) needs only its declaration changed. A filter the server applies sends its value as a query parameter, and the server must accept several values: the Workspace Directories (`directory/service.py`, which already takes lists), Marketing Management's Leads and Review (`campaigns/leads.py`), Recipients and a list's members, the activity page, Settings history, User Administration's accounts, the email templates (`comms/template_editor.py`), Central services' Reports. Each is to be read before it is promised.
- **A member's remembered filters** are kept per member per grid in the application's own database. A one-value filter remembers one text; a several-value filter remembers a list. What a remembered single value does after the change is a question for the plan.
- **Some one-value filters cannot sensibly take several values:** a Yes or No question; a date or number step such as *Last 30 days*; Event Administration's Show, which is one view with a starting value; Assigned to on Leads (Mine, Nobody yet); the Mail filter on the record lists. UI-31 says "a single-choice list, where only one value makes sense".
- **The count rule of FC2** (open form at 30 choices or fewer with none over 15) counts choices, not kinds, so a change of kind does not move a panel between forms; but "Any" is not counted and is not drawn for a several-value filter.
- **"Not set" (FC4)** is offered on several-value and one-value lists alike.
- **Seen live on the Association, 12-15-26, with `FILTER_FORMS` on:** Mentor Administration's roster has Status as tick boxes and Record and Type as round buttons; Leads has eleven boxes, every list taking one value; the activity page has Person (one value, 22 choices), Period (steps) and Kind of change (tick boxes); the Mentors directory has Mentor Status and Mentor Type as one value and Industry Experience and Area Of Expertise as several.

## What to analyse, once Doug has said which filters

- For each filter he names: where it is applied, what the server accepts today, what its remembered value looks like, and whether any saved view, link or address carries its value.
- Whether the change is made filter by filter or by a rule (for example: every list filter over a field that holds one of a set of values takes several, unless listed).
- How it is ordered with topic 137's task 3, and whether it needs the same setting or none.
- What the member sees: tick boxes, the label "Filtered by", the closed form's box ("3 chosen").

## The deliverable

`prds/139-filter-multi-select-plan.md`: the problem in Doug's words, the facts with how each was verified, the filters in question, the options considered, his rulings word for word, the chosen design, what is deliberately left out, and "Tasks for the coordinator" (each task: name, what it delivers, files touched, what it depends on, its switch if any, checks, and where it stops for Doug).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 12:57 | Claude (Claude Code) | First version, written by the coordinator when Doug opened the topic. |
