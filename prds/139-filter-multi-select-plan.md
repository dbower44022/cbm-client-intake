# Filters that take several values — plan (#139)

Last Updated: 12-15-26 13:40 · Revision 0.6 — change log at the end.

## Where we stopped

- **Question last asked** (12-15-26 13:40): are the two hard filters (the activity page's Person; Leads' and Review's In a campaign) built in this topic, as its last tasks (option A), or left at one value as recorded exceptions with their own open item (option B)? Recommendation: A.
- **Decided:** FM1, the rule. FM2, two reasons only; ticked choices mean "any of these". FM3, this topic starts after topic 137's task 3 is released.
- **Drafts told to Doug 12-15-26 13:40, no answer yet:** a filter with one choice, and a filter that asks a Yes or No question in other words, stay at one value; the work is built behind a setting, off by default; several values reach a server as a repeated parameter.
- **Open:** the two hard filters; then the plan's tasks.
- **Next question:** the one above. After it, write the chosen design and "Tasks for the coordinator".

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
- Verified, `frontend/shared/gridbar.js` line 425: a page's own test is called once for each row with the whole list of ticked values, never once for each value.
- Verified, `frontend/shared/gridbar.js` line 479, and by the helper for each page: the shared toolbar does not turn a list into query text. Each page builds its own request. Only User Administration's Type sends a repeated parameter; the Workspace Directories send a list inside one parameter; every other page would send the values joined by commas by accident. A value that holds a comma, such as a batch name, cannot survive that.
- Reported by the helper, `frontend/shared/gridbar.js` lines 284 to 291 and 376, not re-read: a remembered single text for a filter now declared several becomes a list of that one text, and a starting value written as one text does the same. No conversion of remembered filters is needed.
- Reported by the helper: every grid reads filter values from its page's address unless it declares otherwise. Links that carry a one-value filter today: the Training buttons (`/courses/?app=`, Application), Marketing Management's Imports (`#prospects?batch=`), Event Administration's door to the email templates (`?set=events`).
- Inferred, from the kickoff prompt, not yet read in the code: the facts under "Facts established" in `coordination/kickoff/139-filter-multi-select.md`.

## The filters in question

Read on 12-15-26 by a read-only helper from the page scripts and the server code at `d13e5114`, each with file and line. Four of its findings were re-read by this session (`gridbar.js` lines 425 and 479, `campaigns/leads.py` line 143, `activity/router.py` line 77); the rest is the helper's report, not re-read. A builder re-reads each before changing it.

**Left at one value by FM2 (a Yes or No question):** Leads' Replied, not yet converted; the list of lists' In Constant Contact; System Settings' Overridden, Needs a restart and Read-only; the Workspace Directories' Yes or No fields; Available Mentors' Has capacity; Login faults' Acknowledged.

**Applied in the browser by `field` — the declaration alone changes:** Marketing Management's Calls (Campaign) and list of lists (Type); Central services' Reports (Kind, Chapter); My reports (Kind); the Training center (Application, Team); System Settings (Read by); Mentor Administration's roster (Record, Type); Analytics' metric library (Record type, Applies to, Source, Shape) and pages list (Where it appears, Source).

**Applied in the browser by the page's own test — the test must be rewritten.** The shared toolbar calls a page's test once for each row with the whole list of ticked values, so a test written for one value fails silently:
- Hides every row: Central services' Reports (Status, Priority, Owner, Target release); My reports (Status); the Training center (Status, Reminder); Available Mentors (Type); the History panel on a record (Person).
- Shows every row, so the filter does nothing: Event Administration (Show); My Email (Show); Logins and their Contacts (Show).
- Gives a wrong answer: My reports (Following).
- Event Administration's page also compares the filter's value with one text when it turns Show to Needs review for a visit (`events/frontend/app.js`, about line 177).

**Applied on the server — the server must accept several values:**
- The Workspace Directories (Company type, Contact type, Mentor Status, Mentor Type, Partnership status, Partnership type): the server already takes a list. Declaration only.
- A campaign's Recipients (Status); a list's members (Reachable by, Brought in by); User Administration's accounts (Status: Active, Inactive); Settings history (Setting); the email templates (Category): easy, "equals" becomes "one of".
- Leads and Review (Level, Lead status, Lead Source, Service area: easy. Stopped because, Batch, Assigned to: moderate, each mixes "has none" with values, and Batch matches by "contains"). All pass through one reader, `LeadQuery.from_params`, which keeps one text per filter; the same reader serves the export, "select all matching" and the address after `#`. All of it changes together.
- Hard: Leads' and Review's In a campaign (Yes, No and a campaign each run a different query); the activity page's Person (one person is resolved to a set of names, and the system sign-in runs a different query).

**Neither plainly a list nor plainly Yes or No — settled as drafts, see Rulings:** the email templates' Template set (one choice, Event emails); Client, Partner and Funder Management's Mail (one choice, Unread only); Analytics' On a page (Used on a page, Not on any page); User Administration's Status (Active, Inactive).

## Rulings

Prefix: FM.

- **FM1** (Doug, 12-15-26 13:10): "a", in answer to "Which option, A or B?", where option A read "A rule. A filter that chooses from a list takes several values, unless a stated reason makes one value the only sensible answer. The reasons are written into `UI-STANDARDS.md` UI-31, and every one-value filter must fit one of them." His own words for the rule, 12-15-26 13:03: "multi-select more useful and should be the default unless there is a reason why a user would not want to see a list containing two values".
- **FM2** (Doug, 12-15-26 13:20): "a", in answer to "Which option, A or B?", where option A read "two reasons only. These filters take several values too. Ticked choices always mean 'any of these'." The two reasons that keep a filter at one value: a Yes or No question; a date or number step. A filter whose choices are views or groups (Event Administration's Show, My Email's Show, Central services' Reports' Status, Leads' Assigned to, My reports' Following) takes several values. Doug did not object to the two reasons, which were put to him as settled unless he objected.
- **FM3** (Doug, 12-15-26 13:38): "a", in answer to "Which option, A, B or C?", where option A read "after task 3. This topic starts once task 3 is released." This topic is built after topic 137's task 3 is released, against the one drawing of the panel, with the setting `FILTER_FORMS` gone.

Decided by the session as drafts, told to Doug 12-15-26 13:40, no objection yet:

- **A filter with one choice stays at one value** (the email templates' Template set; Client, Partner and Funder Management's Mail; Leads' Replied, not yet converted). Forced by the shared toolbar: verified, `frontend/shared/gridbar.js` lines 299 to 304, a several-value filter with every box ticked counts as no filter, so a single tick box could never filter.
- **A Yes or No question asked in other words stays at one value** (User Administration's Status: Active, Inactive, which the server reads as one true-or-false field; Analytics' On a page: Used on a page, Not on any page). It falls under FM2's first reason. A filter over a field's values takes several values however few they are today (Kind: Problem, Idea; Type: Dynamic, Static), because the count of values can grow and the rule must not change with the data.
- **Built behind a setting, off by default,** as this repository requires of every change, switched on at the Association's system for Doug's review, then at Cleveland's production.
- **Several values reach a server as a repeated parameter,** the form User Administration's Type already uses, never joined by commas, so a value that holds a comma survives.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 13:00 | Claude (Claude Code) | Skeleton, with the first question. |
| 0.2 | 12-15-26 13:08 | Claude (Claude Code) | Doug's second statement; why the one-value filters exist (GS6, the conversion of 12-14-26); the question of rule or list. |
| 0.3 | 12-15-26 13:16 | Claude (Claude Code) | Ruling FM1 (the rule). Facts on filters whose choices are views or groups. The question of the reasons. |
| 0.4 | 12-15-26 13:21 | Claude (Claude Code) | Ruling FM2 (two reasons only). |
| 0.5 | 12-15-26 13:25 | Claude (Claude Code) | The helper's inventory: "The filters in question", and the facts on the shared toolbar. |
| 0.6 | 12-15-26 13:40 | Claude (Claude Code) | Ruling FM3 (after topic 137's task 3). Four drafts by the session. The question of the two hard filters. |
