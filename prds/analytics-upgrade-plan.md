# Analytics upgrade — plan

Last Updated: 12-09-26 00:15 · Revision 0.8 — see the change log at the end.

Status: draft. Scope ruled by Doug 12-08-26 (AU1). Fiscal year naming (AU2), partial-period comparison (AU3), baselines (AU4), drill-down access (AU5), export (AU6), dashboard filters (AU7) and ratios and funnels (AU8) ruled. The decisions in § 4 are being taken one at a time; nothing is built.

## 1. What is wanted

Doug, 12-08-26: some members think the chapter should use an outside Business Intelligence system instead of the built-in analytics. "I would like to improve the overall usability, and sophistication of our analytics to provide just about any analytics page/item that they could want." Two needs named: "allow a sys admin to define the fiscal calendar start, and then provide analytics by the current quarter, or any of the prior quarters in comparison", and "define a baseline for any analytic in order to compare the results vs the baseline value, or a prior period the year before."

The members asking for an outside system named one feature, drill-down; Doug: "honestly I don't think they know what they want." The scope is therefore the gaps between the built-in analytics and a typical Business Intelligence system, chosen by Doug from a strawman list.

Doug also proposed an Analytics agent: "allow them to describe a graph or chart in a discussion and have you generate it automatically."

## 2. What exists today (read from the code 12-08-26)

- A metric reads one record type, applies simple filters and returns one of: a count, a sum or average, a breakdown by one field, a monthly trend, a list, or a ranking (`analytics/builder.py`).
- A page has one date range. The presets are Last 7, 30 and 90 days, This quarter, Year to date, Last 12 months and All time (`analytics/service.py`, `RANGE_PRESETS`). "This quarter" and "Year to date" are calendar-based.
- Nothing compares one period with another, and no metric carries a baseline or target.
- Not available (user guide § 7): drill-down, export, personal dashboards.

## 3. Rulings

- **AU1 — Scope** (Doug, 12-08-26). One build of seven features plus the Analytics agent, then one comprehensive test:
  1. Fiscal calendar: an administrator sets when the fiscal year starts; the period picker offers this fiscal quarter, any earlier quarter, this fiscal year and earlier fiscal years.
  2. Period comparison: each figure against the prior period or the same period a year earlier, as a difference and a percentage; trend charts draw the earlier period as a second line.
  3. Baselines: any metric may carry a baseline; results show above or below it.
  4. Drill-down: a number, bar or slice opens the records behind it, each linked to its page in the application.
  5. Export: any panel and any drill-down list downloads as a spreadsheet.
  6. Dashboard filters: a filter bar on a page narrows every panel at once.
  7. A richer builder: ratios and percentages, grouping by two fields, trends by week, quarter or fiscal year, running totals, funnels.
  8. The Analytics agent: a user describes a chart in words; the agent drafts a metric in the builder's own form with a preview; the user saves or adjusts it.
  Out of scope: personal dashboards, scheduled emailed reports, print and PDF (strawman items 8 to 10).
- **AU2 — A fiscal year is named by the calendar year in which it ends** (Doug, 12-08-26, option A). With a July start, July 2026 to June 2027 is FY2027, and December 8, 2026 is Q2 FY2027. This matches the federal convention and the Form 990. Cost accepted: early in a fiscal year the label reads a year ahead. No setting changes the naming.
  Decided with it, without a ruling: the fiscal year is set by its first month and always starts on the 1st; one setting per deployment, in System Settings; default January, so nothing changes until it is set; quarters Q1 to Q4 count from the first month; the picker offers this quarter, last quarter, each earlier quarter back two fiscal years, fiscal year to date, last fiscal year and any earlier fiscal year; calendar periods remain reachable through the custom range. Cleveland's first month: asked 12-08-26, not yet answered.
- **AU3 — A period not yet over is compared with the same days of the earlier period** (Doug, 12-08-26, option A). On December 8, Q2 FY2027 so far (October 1 to December 8) is compared with October 1 to December 8, 2025, never with the whole of Q2 FY2026. "Previous period" follows the same rule (day 69 of Q2 against day 69 of Q1). The label names both date spans, and hovering shows the earlier period's full total. Cost accepted: the earlier figure differs from last year's quarterly report until the period ends.
  Decided with it, without a ruling: a "Compare with" choice beside the date range offers nothing, the previous period, or the same period last year; the page's author sets the default and any viewer may change it; a completed period compares whole to whole; a trend chart draws the earlier period as a second, lighter line; a custom range compares with the equal span before it, or the same dates a year earlier; no projection in this build.
- **AU4 — A baseline is one figure per fiscal year, with optional quarter figures** (Doug, 12-08-26, as recommended). For a count that builds up over time, the author enters a yearly figure; the baseline for any period is that figure spread evenly by days (300 a year gives about 57 for October 1 to December 8). For a seasonal metric the author may also enter quarter figures, which win where given; the days-so-far rule of AU3 applies inside a quarter. An unset year carries the last figure forward. Cost accepted: without quarter figures, a seasonal metric drifts below its baseline in one quarter and above in another.
  Decided with it, without a ruling: the Analytics Admin Team sets baselines; the author ticks whether higher or lower is better; a figure shows its baseline beside it ("60 · baseline 57 · 5% above"), green on the good side, red on the other; a current-state metric or a percentage takes its baseline as written, never spread; a trend chart draws the baseline as a dashed line, spread by month; a baseline change is recorded in the action history.
- **AU5 — Drill-down lists are read as the viewer, unless the page names them a full-list team** (Doug, 12-08-26, option C). An organisation-wide figure stays computed with the organisation-wide key; the records behind it are read with the viewer's own CRM access, and the list says how many records lie outside it ("14 records; none are within your access"). A page's author may name teams that see full lists on that page, read with the organisation-wide key. CRM administrators always see full lists. Export follows the same rule. Cost accepted: two ways of reading records to build and test, and a mentor clicking an organisation-wide figure will often see a partial or empty list.
  Decided with it, without a ruling: the list's columns are the CRM's own list layout for the record type, read live; each row opens the record's page in the application where one exists, never the CRM (Doug, 12-08-26: users never sign in to the CRM); a record tab's drill-down is read as the viewer, as its figures already are.
- **AU6 — An export is an Excel workbook (.xlsx)** (Doug, 12-09-26, option B). Dates are dates, ZIP codes and phone numbers stay text, the header row is bold and frozen; a panel's export carries its figures on one sheet and its records on a second. No CSV choice. Cost accepted: it differs from the existing training report and Marketing Management downloads, which stay CSV.
  Decided with it, without a ruling: an export holds only the rows the viewer could see under AU5; every panel and every drill-down list has Export under Other actions ▾; a panel's export holds the figures as shown, with the comparison and the baseline; each export is recorded in the action history.
- **AU7 — A page's author chooses which filters it offers** (Doug, 12-09-26, option A). The author picks the fields (for example Industry, Mentor, Referring partner); each appears as a drop-down list at the top of the page and narrows every panel at once. Viewers cannot add filters of their own. Cost accepted: a slice the author did not offer needs an author, or the Analytics agent.
  Decided with it, without a ruling: a filter reaches a panel's records directly or through one link, as rankings do (RK3); a panel it cannot reach says "Not filtered by …"; a filtered figure is computed when viewed, not cached; comparisons still apply, a baseline shows only when no filter is set; the filter values ride the page's web address, so a filtered view can be bookmarked or sent; a filter may offer every value or an author-narrowed list, with an optional default; record Analytics tabs take filters the same way.
- **AU8 — Ratios and funnels are built from saved metrics, with a shortcut** (Doug, 12-09-26, option A; the shortcut taken as recommended — to be confirmed). A ratio is one metric divided by another, shown as a number or a percentage; a funnel is an ordered list of metrics drawn as narrowing bars with the conversion between steps. Both work across record types ("sessions per active client"). On a ratio, "Share of these records" builds and saves both parts in one step. Cost accepted: without the shortcut, an author saves the parts before combining them.
  Decided with it, without a ruling: grouping by two fields (stacked bars, side-by-side bars, or a table); a trend's interval is day, week, month, quarter, fiscal year, or "follow the date range" (the default); a running total is a tick box on any trend; existing monthly trends keep the month interval; comparisons, baselines and filters apply to ratios and funnels; a zero denominator shows "—"; a ratio's drill-down opens its numerator's records.

## 4. Decisions to take (in this order)

- D1 — The fiscal year: how it is set and how it is named.
- D2 — Comparing a period that is not over yet (this quarter so far against a whole earlier quarter, or against the same days of it).
- D3 — Baselines: what kinds (one figure, a figure per period), who sets them, and whether "higher is better" is set per metric.
- D4 — Drill-down: whose access decides which records a viewer sees behind an org-wide figure.
- D5 — Export: format, and the same access question as D4.
- D6 — Dashboard filters: chosen by the page's author, or by any viewer from any field.
- D7 — The richer builder: which of the listed measures, and in what form.
- D8 — The Analytics agent: who may use it, whether it reads data or only the structure, whether it saves or only drafts, and a spending limit.
- D9 — Switches, where it is tested (the Association's system), and the stopping points.

## 5. Stopping points

To be set at D9. Doug, 12-08-26: one build, then a comprehensive test.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.8 | 12-09-26 00:15 | Claude (Claude Code) | AU8: ratios and funnels built from saved metrics, with the Share shortcut (D7, option A). |
| 0.7 | 12-09-26 00:13 | Claude (Claude Code) | AU7: a page's author chooses its filters (D6, option A). |
| 0.6 | 12-09-26 00:12 | Claude (Claude Code) | AU6: exports are Excel workbooks (D5, option B). |
| 0.5 | 12-09-26 00:03 | Claude (Claude Code) | AU5: drill-down lists read as the viewer, with full lists for teams a page names (D4, option C). |
| 0.4 | 12-08-26 23:43 | Claude (Claude Code) | AU4: baselines are one yearly figure spread by days, with optional quarter figures (D3, as recommended). |
| 0.3 | 12-08-26 23:34 | Claude (Claude Code) | AU3: a period not yet over is compared with the same days of the earlier period (D2, option A). |
| 0.2 | 12-08-26 23:31 | Claude (Claude Code) | AU2: a fiscal year is named by the year in which it ends (D1, option A). |
| 0.1 | 12-08-26 23:26 | Claude (Claude Code) | First draft: what is wanted, what exists, ruling AU1 (scope: features 1 to 7 and the Analytics agent, one build), the decisions to take. |
