# analytics/ — the Analytics application

Last Updated: 12-13-26 21:14 · Revision 1.1 — see the change log at the end.

Loaded only when a session works in this folder. The root `CLAUDE.md` keeps the rules other packages rely on; this file holds the package's own detail. User guide `analytics-guide.md`, runbook `ANALYTICS-SETUP.md`, design records `prds/analytics-app-plan.md`, `prds/ranking-metrics-plan.md` and `prds/analytics-upgrade-plan.md`.

## Who opens the application

- **Only the teams named in `ANALYTICS_VIEW_ALLOWED_TEAMS` and `ANALYTICS_ADMIN_ALLOWED_TEAMS`, and CRM administrators** (Doug's ruling 12-13-26, option C). `router._require_user` is the one gate; the portal's entry (`portal/router._apps_for`) follows the view setting. Access is given by putting a person on the team.
- **No other team opens it for one page.** The two ways in added later were removed (`feedback_viewer`, `ambassador_viewer`): a new built-in page never brings its own audience into the application. A page's `team_gate` only narrows; the Feedback and Ambassador Program pages have none.
- **Untouched by that gate:** a record's Analytics tab (`/record/{entity}/{id}`, gated by the record's own access), the home page's panel (`/portal`, which answers `available: false`), and a drill-down opened from a record tab. `tests/test_analytics_access.py` pins all of it.
- **Owed, not built:** the Feedback figures inside Mentor Administration and Submission Admin, and the Ambassador Program figures inside the Ambassador review page.

## The modules

- `registry.py` — the result shapes (`scalar`, `series`, `breakdown`, `rows`, and `matrix` from the upgrade), the chart types each may use, `TimeRange`, `MetricContext`, `MetricSpec`, `PageSpec`.
- `service.py` — `build_time_range`, `resolve_metric` (the cache), `render_page` (comparison, baselines and filters are applied here).
- `builder.py` — runs a stored definition. `base_filters` is the ONE assembly of a builder metric's where clauses; the figure and the drill-down both use it.
- `store.py` — the cache, the metric library, the pages, baselines, the agent's drafts and spend; `MemoryAnalyticsStore` mirrors it for tests.
- `router.py` — every endpoint, the gates, the page editor's checks.
- `dashboard.py`, `records.py`, `computed.py`, `campaigns.py`, `feedback.py`, `ambassador.py` — the built-in metrics and pages.

## The analytics upgrade (`ANALYTICS_UPGRADE`, rulings AU2 to AU8)

- **`fiscal.py` holds every fiscal date** (AU2): years named by the year they end in, quarters, the picker, the same-days rule of AU3, the baseline spread of AU4, a trend's fiscal buckets. Never compute a fiscal date anywhere else.
- **`compare.py`** (AU3): the earlier span, cached under `cmp@<start>:<end>`; a metric that does not follow the date range says why it has no comparison. `compare.total` is the one "figure" of a result (a running total's last point, a funnel's last step, a matrix's sum).
- **`baselines.py`** (AU4): spread by days for a metric that follows the range, as written for a current-state metric or a percentage; hidden while a filter is set. Keyed by metric key, so a built-in carries one unchanged.
- **`drill.py`** (AU5): read as the viewer; full lists for the page's `full_list_teams` and CRM administrators; record tabs always as the viewer. A figure with no builder row cannot list records and says so in words (`CANNOT_NAME`). A ratio opens its numerator, a funnel step its own metric.
- **`export.py`** (AU6): `.xlsx` with openpyxl. Every text cell is written as text (never a formula); dates are dates; codes and telephone numbers text.
- **`filters.py`** (AU7): a filter reaches a panel directly or through ONE link; a long id list is applied while reading (`NarrowedEspo`). A filtered figure is never cached.
- **`composite.py`** (AU8): ratios and funnels, built from saved metrics that are never themselves composite (checked on saving, `router._check_parts`). Each part is narrowed by the filters on its own.
- **A page's options** (`analytics_page.options`, JSON): `compare`, `full_list_teams`, `filters`. `PageIn.options` of `None` keeps what is stored, so the editor with the upgrade off never clears them.
- **Every existing metric computes exactly as before**: `tests/test_analytics_builder_unchanged.py` compares the builder with the v0.411.0 copy in `tests/fixtures/analytics_builder_v0411.py`. A builder change that breaks it changed an existing metric.
- **Trends saved before the upgrade keep the month**: an `interval` absent or `month` without `cumulative` runs the old `crm.bucket_by_month`.

## The Analytics agent (`ANALYTICS_AGENT`, ruling AU9)

- `agent.py` follows `courses/helpagent.py` (the Claude connection, the loop, the limits). Its own budget and model settings.
- **It never reads record rows.** Its tools read the CRM's structure (through the organisation-wide key: metadata only) and preview drafts through the builder's own checks. `agent.masked` replaces every label that may be a record's name with "item N" (rankings; a grouping by anything but an option list or a yes-or-no field) and sends a list's row count only. A new tool must keep that.
- Previews are computed as the viewer, except `ANALYTICS_AGENT_FULL_TEAMS` and CRM administrators. A preview's parts are computed with no cache, so a viewer's figure never comes from the organisation-wide cache.
- Drafts (`analytics_agent_draft`) are deleted 30 days after their last change unless suggested or saved (`agent_prune`, on each open of the pane); spend (`analytics_agent_spend`) holds no words.
- Viewers may suggest and export; authors also save to the library and add to a page.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-13-26 21:14 | Claude (Claude Code) | Who opens the application: only the Analytics team and CRM administrators; the Feedback and Ambassador ways in removed (Doug's ruling of 12-13-26 (option C)). |
| 1.0 | 12-09-26 01:22 | Claude (Claude Code) | Written with the analytics upgrade (v0.413.0 to v0.421.0). |
