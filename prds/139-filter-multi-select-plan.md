# Filters that take several values — plan (#139)

Last Updated: 12-15-26 13:21 · Revision 0.4 — change log at the end.

## Where we stopped

- **Question last asked** (12-15-26 13:16): which reasons keep a filter at one value? Option A: two reasons only, a Yes or No question and a date or number step; every other list filter takes several values, the filters whose choices are views or groups included, and ticked choices mean "any of these". Option B: a third reason, a filter whose choices are views or groups and not values of one field (Event Administration's Show, My Email's Show, the logins' Show, Central services' Reports' Status with Open and Closed, My reports' Following). Recommendation: A.
- **Decided:** FM1, the rule. FM2, two reasons only (a Yes or No question; a date or number step); ticked choices mean "any of these".
- **Open:** the reasons; the order with topic 137's task 3; what a remembered single value does after the change; what each server route accepts (none read yet).
- **Next question:** the one above; then the order with topic 137's task 3.

## The problem, in Doug's words

Doug, 12-15-26 12:57: "I need to start a new design session around filters. Some of the filters that only select one option need to be changed to multi-select".

Doug, 12-15-26 13:03: "I want to know why some lists were set to single selection, and others are multi-select?  Isn't multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values?"

## Facts

- Verified, read from `prds/137-filter-consistency-plan.md` at `d13e5114` (v0.484.2): ruling FC3 draws a filter that takes one value as round buttons with "Any" first, and a filter that takes several values as tick boxes.
- Verified, read from `prds/grid-standard-plan.md` § 2 at `d13e5114`: ruling GS6 (12-14-26) says "Tick boxes where several values may be chosen. A single-choice list where only one makes sense, Yes or No questions included." It gives no test for "only one makes sense" and names no filter.
- Verified, by a search of the page scripts at `d13e5114`: about 56 filters are declared `kind: "one"`, 22 `kind: "several"`, 11 `kind: "long"` (8 of those with `many: false`, one value), 9 `kind: "steps"`. No declaration of a one-value filter carries a comment giving a reason, apart from the Yes or No filters and the starting views.
- Verified, `git log -S` on the page scripts: the one-value declarations entered on 12-14-26, in the commits that moved each grid to the shared toolbar.
- Inferred, from `prds/grid-standard-plan.md` line 73 (Leads "Before: … a filter row of single-choice lists" and "After: … (single-choice lists)"), not checked grid by grid: each conversion kept the filter as it was. A filter that was a drop-down list before the grid standard stayed a one-value filter; a filter that was tick boxes stayed several. No one decided, filter by filter, that one value was right.
- Verified, read from the page scripts at `d13e5114`: some one-value filters offer choices that are not values of one field. Event Administration's Show (Needs review, Shown or scheduled, Upcoming, Past; starts on Shown or scheduled) tests each choice by its own rule. Central services' Reports' Status offers Open and Closed, which are groups, beside the thirteen statuses. Its Owner offers Me and No owner beside the names; its Target release offers Missed its target, Out of turn and No target beside the dates. Leads' Assigned to offers Mine and Nobody yet. Leads' In a campaign offers Yes, any campaign and No campaign yet beside each campaign.
- Verified, same reading: a several-value filter may already hold a starting value (Marketing Management's list of lists, Status, `start: ["Active"]`), so a starting view does not by itself require one value.
- Verified, read from `UI-STANDARDS.md` revision 0.45, UI-31: "No box ticked means no filter. A tick-box filter with nothing ticked, or with every box ticked, hides nothing".
- Inferred, from the kickoff prompt, not yet read in the code: the facts under "Facts established" in `coordination/kickoff/139-filter-multi-select.md`.

## Rulings

Prefix: FM.

- **FM1** (Doug, 12-15-26 13:10): "a", in answer to "Which option, A or B?", where option A read "A rule. A filter that chooses from a list takes several values, unless a stated reason makes one value the only sensible answer. The reasons are written into `UI-STANDARDS.md` UI-31, and every one-value filter must fit one of them." His own words for the rule, 12-15-26 13:03: "multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values".
- **FM2** (Doug, 12-15-26 13:20): "a", in answer to "Which option, A or B?", where option A read "two reasons only. These filters take several values too. Ticked choices always mean 'any of these'." The two reasons that keep a filter at one value: a Yes or No question; a date or number step. A filter whose choices are views or groups (Event Administration's Show, My Email's Show, Central services' Reports' Status, Leads' Assigned to, My reports' Following) takes several values. Doug did not object to the two reasons, which were put to him as settled unless he objected.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:00 | Claude (Claude Code) | Skeleton, with the first question. |
| 0.2 | 12-15-26 13:08 | Claude (Claude Code) | Doug's second statement; why the one-value filters exist (GS6, the conversion of 12-14-26); the question of rule or list. |
| 0.3 | 12-15-26 13:16 | Claude (Claude Code) | Ruling FM1 (the rule). Facts on filters whose choices are views or groups. The question of the reasons. |
| 0.4 | 12-15-26 13:21 | Claude (Claude Code) | Ruling FM2 (two reasons only). |
