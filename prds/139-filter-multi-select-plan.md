# Filters that take several values — plan (#139)

Last Updated: 12-15-26 13:08 · Revision 0.2 — change log at the end.

## Where we stopped

- **Question last asked** (12-15-26 13:08): is the rule "a list filter takes several values unless a stated reason makes one value the only sensible answer" (option A), or are filters changed one by one as Doug names them (option B)? Recommendation: A.
- **Decided:** nothing yet.
- **Open:** the rule or the list; the reasons that keep a filter at one value; the order with topic 137's task 3; what a remembered single value does after the change.
- **Next question:** if A, the list of reasons that keep a filter at one value.

## The problem, in Doug's words

Doug, 12-15-26 12:57: "I need to start a new design session around filters. Some of the filters that only select one option need to be changed to multi-select".

Doug, 12-15-26 13:03: "I want to know why some lists were set to single selection, and others are multi-select?  Isn't multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values?"

## Facts

- Verified, read from `prds/137-filter-consistency-plan.md` at `d13e5114` (v0.484.2): ruling FC3 draws a filter that takes one value as round buttons with "Any" first, and a filter that takes several values as tick boxes.
- Verified, read from `prds/grid-standard-plan.md` § 2 at `d13e5114`: ruling GS6 (12-14-26) says "Tick boxes where several values may be chosen. A single-choice list where only one makes sense, Yes or No questions included." It gives no test for "only one makes sense" and names no filter.
- Verified, by a search of the page scripts at `d13e5114`: about 56 filters are declared `kind: "one"`, 22 `kind: "several"`, 11 `kind: "long"` (8 of those with `many: false`, one value), 9 `kind: "steps"`. No declaration of a one-value filter carries a comment giving a reason, apart from the Yes or No filters and the starting views.
- Verified, `git log -S` on the page scripts: the one-value declarations entered on 12-14-26, in the commits that moved each grid to the shared toolbar.
- Inferred, from `prds/grid-standard-plan.md` line 73 (Leads "Before: … a filter row of single-choice lists" and "After: … (single-choice lists)"), not checked grid by grid: each conversion kept the filter as it was. A filter that was a drop-down list before the grid standard stayed a one-value filter; a filter that was tick boxes stayed several. No one decided, filter by filter, that one value was right.
- Inferred, from the kickoff prompt, not yet read in the code: the facts under "Facts established" in `coordination/kickoff/139-filter-multi-select.md`.

## Rulings

None yet. Prefix: FM.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:00 | Claude (Claude Code) | Skeleton, with the first question. |
| 0.2 | 12-15-26 13:08 | Claude (Claude Code) | Doug's second statement; why the one-value filters exist (GS6, the conversion of 12-14-26); the question of rule or list. |
