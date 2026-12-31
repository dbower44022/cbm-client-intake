# analytics/ — the Analytics application

Last Updated: 12-31-26 13:44 · Revision 1.14 — see the change log at the end.

Loaded only when a session works in this folder. The root `CLAUDE.md` keeps the rules other packages rely on; this file holds the package's own detail. User guide `analytics-guide.md`, runbook `ANALYTICS-SETUP.md`, design records `prds/analytics-app-plan.md`, `prds/ranking-metrics-plan.md` and `prds/analytics-upgrade-plan.md`.

## Who opens the application

- **Only the teams named in `ANALYTICS_VIEW_ALLOWED_TEAMS` and `ANALYTICS_ADMIN_ALLOWED_TEAMS`, and CRM administrators** (Doug's ruling 12-13-26, option C). `router._require_user` is the one gate; the portal's entry (`portal/router._apps_for`) follows the view setting. Access is given by putting a person on the team.
- **No other team opens it for one page.** The two ways in added later were removed (`feedback_viewer`, `ambassador_viewer`): a new built-in page never brings its own audience into the application. A page's `team_gate` only narrows; the Feedback and Ambassador Program pages have none.
- **Untouched by that gate:** a record's Analytics tab (`/record/{entity}/{id}`, gated by the record's own access), the home page's panel (`/portal`, which answers `available: false`), and a drill-down opened from a record tab. `tests/test_analytics_access.py` pins all of it.
- **Hosted pages** (rulings AA1, AA2 and AA4, 12-19-26, topic 124; `HOSTED_FIGURES`, off by default, read per request): a system page drawn inside a team's own application, under that application's team gate. `hosts.py` is the ONE list: `mentoradmin` shows `feedback` (`MENTOR_ADMIN_ALLOWED_TEAMS`), `ops` shows `feedback` (`OPS_ALLOWED_TEAMS`), `ambassador-review` shows `ambassador` (`AMBASSADOR_REVIEW_TEAMS`). Endpoints `GET /hosted/{host}/{page}` and `POST /hosted/{host}/{page}/refresh` (`range`, `from`, `to`, `compare`, `f.<key>`, as `/pages/{key}`); `/drill`, `/export/panel` and `/export/drill` take `host` in their body, gated by `router._hosted_page` exactly as the page. Off, an unknown host, a page the host does not show, or the page's own switch off: 404 in the words of an unknown page; outside the host's team: 403 naming the team (UI-29). The Analytics view team is never consulted, and `_require_user` is untouched, so the host's team still cannot open `/analytics`. Visible to and `named.py` apply as everywhere: Submission Admin's copy has no *By mentor*, Mentor Administration's no *By event*. A page's own `team_gate`, where an author set one, still narrows. A fourth host is a new topic. The shared drawing is `frontend/shared/hosted-page.js` + `hosted-page.css` (`CBMHostedPage.mount(el, {host, page})`): the date range, a custom range, the comparison and filters where sent, Refresh, and with the upgrade on the drill-down and both downloads through `analytics-drill.js`; the host page owns its header and Back. Tests: `tests/test_hosted_pages.py`.

## The modules

- `registry.py` — the result shapes (`scalar`, `series`, `breakdown`, `rows`, and `matrix` from the upgrade), the chart types each may use, `TimeRange`, `MetricContext`, `MetricSpec`, `PageSpec`.
- `service.py` — `build_time_range`, `resolve_metric` (the cache), `render_page` (comparison, baselines and filters are applied here).
- `builder.py` — runs a stored definition. `base_filters` is the ONE assembly of a builder metric's where clauses; the figure and the drill-down both use it.
- `store.py` — the cache, the metric library, the pages, baselines, the agent's drafts and spend; `MemoryAnalyticsStore` mirrors it for tests.
- `router.py` — every endpoint, the gates, the page editor's checks.
- `hosts.py` — the applications that show a system page under their own team gate (topic 124).
- `dashboard.py`, `records.py`, `home.py`, `computed.py`, `campaigns.py`, `feedback.py`, `ambassador.py` — the built-in metrics and pages.

## Dashboard locations (moved from the root `CLAUDE.md`, 12-18-26)

- **A dashboard's `scope` IS its location**, one dashboard per record type,
  enforced at save. **All seven record views host one** — Mentor / Engagement /
  Partner / Funder / Contact / Company / Client, each with a starter dashboard.
  Company got a real record page of its own
  (`/directory/companies/record/{id}`, sharing `record.html` with View Contact
  but without Communications); Client has no screen by ruling — its dashboard
  renders as a second section on the **engagement** Analytics tab, keyed off
  `clientProfileId` in the session-detail payload. **An eighth location, *My
  home page*** (`analytics/home.py`), is the home page's My Analytics: its
  record is the member's own mentor profile, resolved on the server. The
  engine's own home page is the home page's Chapter Analytics.

## The home page's two panels (Doug's rulings R1 to R10, 12-13-26)

- **My Analytics is a location of its own**, `registry.HOME_SCOPE` ("My home page"), with one dashboard, enforced at save like a record type. It is not the mentor record tab's dashboard. Its record is the signed-in member's own `CMentorProfile`, taken from Client Management's own list (`sessions.service.list_records`, shared with the home page's other reads for 20 seconds). Never take a profile id from the browser for it.
- **The page's panels** (`portal/frontend/home.js`, the `FRAMES` list; the server's `_home_sections` says which a member has): `mine` (My Analytics, only for the mentor team while Analytics is on; the frame leaves the page when the read says the member has none), `analytics` (Chapter Analytics; its Options menu offers Open Analytics only when the read says `canOpen`), and `chapter` (At the chapter, only while Analytics is off). The home page offers no drill-down, download or refresh.
- **Its endpoint is `GET /api/portal/home/mine`** (in `portal/router.py`, so it answers while Analytics is off), which calls `router.home_mine`. It answers `available: false` with a reason (`off`, `no-profile`, `member`, `no-dashboard`, `error`), never an error page. A profile typed Member has no panel (`core/member_kinds`).
- **`home.py` holds its metrics** (`my_*`) and starter page. They count with `portal.chapter.figures`, `ACTIVE_CLIENT_STATUSES` and `core/session_kinds`; never write a second rule. They run live as the member and are never cached. A metric that applies to a mentor record may also be placed there (`registry.metric_fits_scope`).
- **`MetricContext.shared` is one dict per page render.** Metrics that need the same rows read them once through it (the member's sessions; the chapter's sessions for the range). It is not a cache: it ends with the render.
- **Chapter Analytics is the system page flagged `portal_dashboard`.** On the new home page (`HOME_V2`) `GET /analytics/api/portal` answers every signed-in member; with `HOME_V2` off the old rule stands. This opens nothing else: every other endpoint keeps `_require_user`. A member who cannot open the application gets no `rows` panel unless its Visible to names their team (`router._home_panels`), because a list is read with the organisation-wide key. The page's own team gate still narrows it.
- **The chapter's three figures** (`chapter_clients_served`, `chapter_sessions_held`, `chapter_hours_mentored`, in `dashboard.py`) use `portal.chapter`'s rules. `portal/chapter.py` and `GET /api/portal/home/chapter` remain as the fallback where Analytics is off.
- **A ranking names people: only the Analytics team (`ANALYTICS_VIEW_ALLOWED_TEAMS` or `ANALYTICS_ADMIN_ALLOWED_TEAMS`) and CRM administrators receive one**, wherever it is drawn: Chapter Analytics, My Analytics, a record's Analytics tab, a download, a drill-down (Doug's ruling 12-18-26, #133). The one rule is `named.py`, applied in `service.render_page` and `router._drill_context`; for anyone else the panel is left out of the answer, never hidden in the browser, and its Visible to cannot widen it. A ranking is any metric whose builder definition is the `rank` measure. **A breakdown by a field that names follows the same rule** (Doug, 12-18-26: "breakdowns by a name field follow the same rule"): a `group_by` (one field or two) is withheld when either field's type, read from the CRM's metadata (`entityDefs.<Entity>.fields.<field>`, the dict), is anything but an option list (`enum`, `multiEnum`), a yes-or-no (`bool`), a date (`date`, `datetime`, `datetimeOptional`) or a number (`int`, `float`, `currency`, `currencyConverted`) — `named.NOT_NAMING_TYPES`. So a name or text field, an email, a phone, a web address, a link, a foreign field and a record number all count. It fails closed: a field the metadata does not describe, a failed read or no CRM (the dry-run deployment) withholds the breakdown from a member outside the team. The Analytics team and administrators are decided first, with no metadata read. `named.withheld` is async and takes the CRM client that reads the type; never test a breakdown's field anywhere else.
- **A figure written in code declares what its lines name** (rulings AA3 and AA7, 12-19-26, topic 124): `MetricSpec.names`, one of `registry.NAMES_KINDS`. A declaration is the whole answer for its figure, decided in `named.withheld` like the rest: `mentors` reaches the Analytics team, CRM administrators and *Mentor Administration teams* (`MENTOR_ADMIN_ALLOWED_TEAMS`); `events` the same with *Event Administration teams* (`EVENTS_ALLOWED_TEAMS`) — "a ranking is shown to the team that administers what it ranks"; `work-list` (records waiting for work, not a ranking) whoever may see the page; `people`, or an unknown value, nobody else (fail closed). With no declaration a code figure names nothing, and a builder metric is judged by its definition as above. A new code table that names a person or a record declares it. Declared today: the Feedback page's *By mentor* (`mentors`), *By event* (`events`) and *Open follow-ups* (`work-list`) in `feedback.py`.
- **No panel on the starter home page names a record to everyone**: a `rows` panel there carries a Visible to team (a test fails otherwise). Panel visibility holds team names, not settings, so the starter uses the default name of `ASSIGN_ALLOWED_TEAMS`.
- **An API answer fills the organisation token itself** (`core.branding.render_text`): a form's title may hold `{{org}}`, which only a served page fills.

## The grids (the grid standard, UI-31; `prds/grid-standard-plan.md`)

- **The metric library and the pages list declare their filters** to the shared toolbar (`METRIC_FILTERS`, `PAGE_FILTERS` in `frontend/app.js`): five and two single-choice lists, tested in the browser, their choices worked out from the rows. Each table is in the page and enhanced once; a reload after a save redraws its rows. A row is an object carrying its `tr`, the text the search reads and the values the filters read.
- **Nothing sits below those grids.** Deleted built-ins open as a pop-up from the toolbar's **Deleted built-ins** button, always shown; with none deleted the pop-up says so.
- **The Manage view's row actions are unchanged**: Edit and Other actions ▾ on each row, every action a pop-up. The toolbar's drop-down is Options ▾, because the page has no Other Actions menu for the whole grid.
- **Suggestions** (`frontend/agent.js`) has no filter and no search: the count and Options ▾. Its load error goes through `CBMAnalytics.notice`.
- **A dashboard's table** (the `rows` shape, `frontend/shared/charts.js` `renderTable`). **In a panel with its own Other actions ▾** (`CBMDrill.panelMenu`: the Analytics application's dashboards and the record tabs) the table is a hosted grid (ruling GS10, one drop-down, never two): no toolbar row, no drop-down and nothing below; the panel's menu ends with a ruled line, Clear sort and Reset columns, and the count ("6 records") follows the panel's title. `panelMenu` leaves `panel._hostMenu` for the table, so every host draws the menu before the chart. **A panel with no menu** (Marketing Management's campaign tab, the metric editor's preview, Suggestions, the Analytics application with the upgrade off) keeps the toolbar with no filter and no search: the count and Options ▾ above the table. Both only where `gridbar.js` is loaded; the home page, which does not load it, keeps its tables as they were (the shared grid with its line below). Loading `gridbar.js` on the home page would change its panels: decide that before doing it. The ranked list and the two-field table are not converted.
- **The drill-down pop-up** (`frontend/shared/analytics-drill.js`) has the toolbar with no filter and no search: the count of the whole list, and Other Actions ▾ holding Export to Excel and the grid's choices. Further rows load as the member scrolls (`CBMGridBar.scrollLoad`), 100 at a time. Where `gridbar.js` is not loaded it is as it was: Other actions ▾ in the header and Show more. A sort orders the rows loaded so far, as before.
- Tests: `tests/test_grid_analytics.py`. Local copy: `uv run python scripts/dev/grid_analytics_preview.py`.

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

## A record's figures run as the viewer, with one exception

- **Every figure on a record's Analytics tab is read as the signed-in person and never cached.** That is the rule for every new record metric.
- **The one named exception is a partner's *Clients referred* and *Referrals per month*** (Doug's ruling 150.4, 12-29-26, #150; `records._referred_dates`). They count every client the partner referred, so they agree with Partner Management's Referred Clients tab. The person's own read of the partner is the gate, made inside the metric whatever the caller has checked; only then are the engagements read under the organisation-wide key, through the tab's own function (`sessions.service.referred_engagements`). Only creation dates leave `_referred_dates`, never a name or an id. The two figures share one read through `MetricContext.shared`, which ends with the render; nothing is cached. No other metric may use it: a test counts its callers.
- **A failed read says so** and never shows a lower number, as on the tab. *Referrals per month* covers the page's date range, so its months add up to the whole list only when the range does.
- Funders have no such figure: no engagement names a funder as its referrer.

## The action history

- **An action-history row names no record** (`router._log_authoring`, the one writer: a saved or deleted metric or page, a baseline, a download, an agent's answer). A page, a metric and an agent's draft are not CRM records, and the CRM refuses a whole row whose `record` is not on its list. The key is in the row's `details.key`.

## The Analytics agent (`ANALYTICS_AGENT`, ruling AU9)

- `agent.py` follows `courses/helpagent.py` (the Claude connection, the loop, the limits). Its own budget and model settings.
- **It never reads record rows.** Its tools read the CRM's structure (through the organisation-wide key: metadata only) and preview drafts through the builder's own checks. `agent.masked` replaces every label that may be a record's name with "item N" (rankings; a grouping by anything but an option list or a yes-or-no field) and sends a list's row count only. A new tool must keep that.
- Previews are computed as the viewer, except `ANALYTICS_AGENT_FULL_TEAMS` and CRM administrators. A preview's parts are computed with no cache, so a viewer's figure never comes from the organisation-wide cache.
- Drafts (`analytics_agent_draft`) are deleted 30 days after their last change unless suggested or saved (`agent_prune`, on each open of the pane); spend (`analytics_agent_spend`) holds no words.
- Viewers may suggest and export; authors also save to the library and add to a page.

## The engine

- Four result shapes — `scalar` / `series` / `breakdown` / `rows` — each tied to
  one panel renderer. Charts are **hand-rolled SVG/HTML** in
  `frontend/shared/charts.js` (Doug's decision: no charting library).
- **Hybrid caching**: cheap counts run live off the EspoCRM list `total`
  envelope; sweeps are cached in `analytics_cache`. A metric error degrades to
  an "unavailable" panel, never a 500.
- **Authoring is self-serve** — admins build metrics (entity + filters +
  aggregation, with live preview) and compose pages in-app, no deploy.
- **Built-ins are defaults**: a DB page or metric with the same key overrides
  the built-in, and deleting a built-in writes a `source='suppressed'` marker.
  The three operational metrics read the app's own data and so aren't
  builder-editable.
- **Rankings are a builder measure, `rank`** (`prds/ranking-metrics-plan.md`,
  rulings RK1 to RK4): a breakdown, highest first, ranked by a link or one
  step further (a session reaches its mentor only through its engagement),
  following the page's date range when a date is chosen, with optional
  co-mentor credit. **Every builder measure over Sessions leaves out
  Ambassador Contacts** (v0.393.0), not only rankings.
- **The Manage view keeps Doug's action rules** (v0.394.0, v0.395.2): each
  row has an Edit button and Other actions ▾, every action opens a pop-up
  (`confirmAction`), never the browser's confirm or alert, and no button is
  styled as a link — a test fails otherwise. Its messages go through
  `notice()`, which writes into the open pop-up or the Manage view; the
  dashboards' notice line is hidden there.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.14 | 12-31-26 13:44 | Claude (Claude Code, helper 150-sitting-faults) | New section *A record's figures run as the viewer, with one exception*: a partner's two referral figures count every referred client (#150, ruling 150.4). |
| 1.13 | 12-23-26 06:39 | Claude (Claude Code, helper 168-figures-pages) | New section *The action history*: a row names no record; before, the CRM refused every one of them (#168). |
| 1.12 | 12-19-26 10:48 | Claude (Claude Code, helper 124-hosted-engine) | Hosted pages: `hosts.py`, the `/hosted/` endpoints, `host` on the drill-down and downloads, `HOSTED_FIGURES`, `frontend/shared/hosted-page.js` (rulings AA1, AA2 and AA4, topic 124). |
| 1.11 | 12-19-26 10:40 | Claude (Claude Code, helper 124-named-code-tables) | A figure written in code declares what its lines name (`MetricSpec.names`); `named.py` lets a mentor-naming table reach Mentor Administration teams, an event-naming one Event Administration teams, and a work list anyone who sees the page (rulings AA3 and AA7, topic 124). |
| 1.10 | 12-18-26 22:57 | Claude (Claude Code, helper 133) | A breakdown by a field that names follows the ranking rule: withheld from anyone outside the Analytics team and CRM administrators; the field's type read from the CRM's metadata, failing closed (`named.py`, Doug's ruling 12-18-26, #133). |
| 1.9 | 12-18-26 18:27 | Claude (Claude Code) | A ranking names people: only the Analytics team and CRM administrators receive one, wherever drawn (`named.py`, Doug's ruling 12-18-26, #133). |
| 1.8 | 12-18-26 01:15 | Claude (Claude Code, helper 133) | Section *Dashboard locations* moved word for word from the root `CLAUDE.md`, which keeps a one-line pointer. Doug's brief for topic 133 (12-18-26): the root file was 81,496 characters, over its 80,000 limit. |
| 1.7 | 12-15-26 00:37 | Claude (Claude Code) | New section *The engine*: six paragraphs moved verbatim from the root `CLAUDE.md`, which had passed its limit of 80,000 characters (open item 133, Doug's choice of option A, 12-15-26). |
| 1.6 | 12-14-26 21:53 | Claude (Claude Code) | A dashboard's table in a panel with its own menu is a hosted grid: one drop-down (GS10, #129). |
| 1.5 | 12-14-26 18:52 | Claude (Claude Code) | The drill-down pop-up on the grid standard (#129). |
| 1.4 | 12-14-26 18:47 | Claude (Claude Code) | The grids: the metric library, the pages list, Suggestions and a dashboard's tables on the grid standard (#129); what is left. |
| 1.3 | 12-13-26 22:18 | Claude (Claude Code) | The page side: the `mine`, `analytics` and `chapter` panels and who has each. |
| 1.2 | 12-13-26 21:53 | Claude (Claude Code) | The home page's two panels: the My home page location, `home.py`, `MetricContext.shared`, Chapter Analytics for every member, the chapter's three figures, the organisation token in API answers (Doug's rulings of 12-13-26). |
| 1.1 | 12-13-26 21:14 | Claude (Claude Code) | Who opens the application: only the Analytics team and CRM administrators; the Feedback and Ambassador ways in removed (Doug's ruling of 12-13-26 (option C)). |
| 1.0 | 12-09-26 01:22 | Claude (Claude Code) | Written with the analytics upgrade (v0.413.0 to v0.421.0). |
