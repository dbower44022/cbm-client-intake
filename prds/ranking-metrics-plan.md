# Ranking metrics — plan

Last Updated: 12-04-26 23:20 · Revision 0.7 — see the change log at the end.

Status: approved by Doug 12-04-26. Stop 1 approved 12-04-26. Stop 2 approved 12-04-26. Stop 3 approved 12-04-26. Stop 4 passed 12-04-26 (Doug, on the Association's system). The arc is closed.

## 1. What is wanted

Doug, 12-04-26: "We would like to be able to display stack rankings for mentors with different analytics for recognition programs. For example show a list of mentors showing their number of sessions created in a declining number. Same with total new clients, etc." And: "These should be just like standard metrics. The user should be able to define the field, the time period, etc."

A ranking is a numbered list of people or records, highest first: 1. Ana 42 sessions, 2. Ben 37, and so on. It is built by an Analytics Admin Team member in the metric builder and placed on pages like any other metric.

## 2. Rulings

- **RK1 — A ranking is a builder metric** (Doug, 12-04-26). It is a new measure in the metric builder, beside Count and Group by. It is placed on pages and seen under the same page and panel visibility rules as every other metric.
- **RK2 — A ranking follows the dashboard's date range** (Doug, 12-04-26, option A). The author picks which date counts (for example a session's start date). The viewer picks the period with the date range selector at the top of the page. Cost accepted: every panel on one page shows the same period.
- **RK3 — Rank by a link, or one step further** (Doug, 12-04-26, option A). "Rank by" offers the record's own links (Engagement, Created by, Assigned user, and so on) and each of those followed one step (Engagement → Mentor). One step only, never longer chains. A two-step ranking should run Cached.
- **RK4 — An optional "Credit co-mentors too" box** (Doug, 12-04-26, option B), off by default. It appears only when the ranking is by an engagement's mentor. Ticked, the engagement's records count in full for the lead mentor and in full for each co-mentor, so the totals can exceed the number of records.

## 3. Decided without a ruling (DETAIL mode: listed here for review)

- **What is measured:** Count of records, or Sum of a numeric field (for example contribution amount per partner).
- **How many places:** the builder asks "Show the top", default 10, blank for everyone. No "Other" line in a ranking.
- **Ties share a place:** 1, 2, 2, 4 (standard competition ranking).
- **Who appears:** only people with at least one counted record. A mentor with zero sessions in the period is not listed. Listing every mentor at zero would need a second read of all mentors and is left out of this plan.
- **Records with no one to credit** (a session whose engagement has no mentor) are left out of the ranking, not shown as "(none)".
- **Ambassador Contact sessions are never counted** in a ranking of sessions (`core/session_kinds.py`).
- **Display:** a new "Ranked list" display (place, name, value), and the existing Bars display as a second choice.
- **No feature switch.** Nothing appears to anyone until an author builds a ranking and places it on a page. Cost: it cannot be switched off at `/setup`; undoing it means reverting the code.

## 4. How it is built

- `analytics/builder.py`: a new aggregation kind `rank` with the breakdown result shape (label and value, sorted highest first), so the existing panel machinery, caching and visibility rules apply unchanged. Its definition holds the link path (one or two links), the measure (count or a numeric field), the period date field, top N and the co-mentor box.
- The period: the page's time range becomes a filter on the chosen date field, so `rank` metrics are time-aware, like "Over time (monthly)".
- Names: a direct link reads the link's name with the records. A two-step link reads the records' first link ids, then reads those records in batches of 200 or fewer for the second link's id and name (the CRM refuses larger pages).
- Co-mentors: read from each mentor's side, one relationship read per mentor, never per engagement.
- `analytics/router.py`: the builder's link list gains the one-step-further links, and validation of the new kind.
- `frontend/shared/charts.js`: the Ranked list display for a breakdown.
- `analytics/frontend/app.js`: the builder's new measure and its fields; the library's Shape filter and column show "Ranking".

## 5. Stopping points

- **Stop 1 — rankings by a direct link.** The new measure with count or sum, the date range, top N, ties and the Ranked list display, with tests. Checked locally against a stub. Doug reviews.
- **Stop 2 — one step further.** Engagement → Mentor and the other two-step links, with Ambassador sessions excluded. Doug reviews.
- **Stop 3 — co-mentor credit.** The box and its reads. Doug reviews.
- **Stop 4 — the guide and the live check.** `analytics-guide.md` and `CHANGELOG.md`; Doug pushes, then builds "Sessions per mentor" and "New clients per mentor" on the Association's system.

## 6. Found while planning, not in scope

The builder's other measures (Count, Group by and the rest) over Sessions do not leave out Ambassador Contact sessions today. Whether they should is a separate question. **Answered 12-04-26 (Doug: yes): every builder measure over Sessions leaves them out, v0.393.0.**

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.7 | 12-04-26 23:20 | Claude (Claude Code) | § 6 answered: every builder measure over Sessions leaves out Ambassador Contacts (v0.393.0). |
| 0.6 | 12-04-26 19:10 | Claude (Claude Code) | Stop 4 passed (Doug, 12-04-26); arc closed. |
| 0.5 | 12-04-26 14:56 | Claude (Claude Code) | Stop 3 approved; stop 4's guide section written (`analytics-guide.md` 1.2). |
| 0.4 | 12-04-26 11:30 | Claude (Claude Code) | Stop 2 approved; stop 3 built as v0.389.0. |
| 0.3 | 12-04-26 11:11 | Claude (Claude Code) | Stop 1 approved; stop 2 built as v0.387.0. |
| 0.2 | 12-04-26 10:39 | Claude (Claude Code) | Approved by Doug; stop 1 built as v0.386.0. |
| 0.1 | 12-04-26 09:58 | Claude (Claude Code) | First draft: rulings RK1 to RK4 from Doug's answers of 12-04-26, the defaults, the build and four stopping points. |
