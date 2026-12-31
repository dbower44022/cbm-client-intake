# Analytics — User Guide

Last Updated: 12-31-26 14:29 · Revision 1.15 — see the change log at the end.

A plain-language guide to the **Analytics** app for Cleveland Business Mentors
staff. It covers viewing dashboards, building your own metrics, composing pages,
and the record-level analytics that appear on a mentor's record.

> **Where it lives:** the **Analytics** tile on the portal home (or go straight to
> `/analytics`). You must be signed in through the portal first.
>
> **Who can use it:** anyone on the **Analytics Admin Team** (or a CRM admin) can
> both *view* and *build* analytics. Viewing can be opened to more teams per
> deployment; building is always limited to the Analytics Admin Team. Individual
> panels can also be restricted to specific teams.
>
> **No other team opens Analytics.** Since 12-13-26 the Mentor Administration,
> Marketing Admin and Ambassador program teams no longer open it for the
> **Feedback** and **Ambassador Program** pages. Where the chapter has switched
> on *Figures in team applications*, those teams read the same pages in their
> own application: **Feedback figures** in Mentor Administration and Submission
> Admin, **Program figures** in Ambassador Review. To give someone Analytics, an
> administrator adds them to the Analytics team. The Analytics tab on a record
> and the dashboard on the home page are unchanged.

---

## 1. The big picture — metrics, panels and pages

Analytics has three layers: **metrics**, **panels** and **pages**. A metric says which data to count and how. A panel says how one metric is drawn. A page places panels where people will look at them. A metric is built once and can be reused on any number of panels and pages.

**Metrics.** An analytics author, a member of the Analytics Admin Team, builds a metric in the metric builder (§5.1). A metric is a reusable, named source of data. The author chooses a record type, such as client engagements, sessions, mentors or contributions; filters that narrow the records, including relative dates such as "in the last 30 days"; a measure; and whether it is calculated live or cached. The measures are a count, a sum or average of a numeric field, a grouping by one field (or two, with the upgrade), a trend over time, a list of records, and a ranking. With the analytics upgrade, saved metrics can also be combined into a ratio or a funnel (§9.7). The measure decides the metric's result shape: a single number, a trend over time, a breakdown by category, a two-field grouping, or a list of records.

**Panels.** A panel shows one metric on one page. It sets the title, the display type, the width on the page (3 to 12 columns of 12) and, optionally, the teams allowed to see it. The display types allowed depend on the result shape:

- a single number is drawn as a number;
- a trend over time is drawn as a line, area or bar chart;
- a breakdown is drawn as a bar chart, pie chart, ranked list or funnel;
- a two-field grouping is drawn as stacked bars, side-by-side bars or a table;
- a list of records is drawn as a table.

A panel adds no filter of its own: the records are chosen by the metric's filters and, where the page offers them, by the page's filters (§9.6).

**Pages.** A page is an ordered set of panels shown in one place in the application (§5.2). A **system dashboard** shows figures for the whole organisation, and can also be shown on the portal home page. A **record tab** is the Analytics tab on one type of record (§3), filtered to the record being viewed and calculated with the viewer's own CRM access; each record type has exactly one. A page sets its default time range and the teams allowed to view it.

**What a metric cannot do.** A metric is not a structured query language (SQL) query. The application never runs SQL against the CRM: it reads records through the CRM's own interface, under the CRM's access rules, and summarises them with the measures above. An author therefore cannot join record types freely, write a subquery or compute an arbitrary expression. A ranking may follow one link one step further, such as a session's engagement to its mentor, and a ratio or a funnel may combine saved metrics. A few built-in metrics are written in code because the builder cannot express them, such as the ones that read the application's own submission records.

---

## 2. Viewing a dashboard

Open **Analytics**. You'll see the **System Analytics** dashboard (and any other
pages you've been given access to, shown as tabs across the top).

Each dashboard has:

- **A time-range selector** (top left) — Last 7 / 30 / 90 days, This quarter,
  Year to date, Last 12 months, All time. Time-aware panels (trends) update to the
  range you pick; panels that show a current total or breakdown ignore it.
- **A Refresh button** (top right) — recomputes every panel on the page right now.
- **Panels** — each shows a small freshness note: **"live"** (computed on the spot)
  or **"as of …"** (served from a recent cached calculation).

**What ships by default (the Chapter Analytics page, called System Analytics before 12-13-26):**

- **Clients served, Sessions held and Hours mentored this year** — three counts, for the page's date range.
- **Total Active Mentors** — a count.
- **Active Client Engagements** — a count.
- **New client engagements per month** — a trend line.
- **Engagements by status** — a bar breakdown.
- **Oldest unassigned engagements** — a table, shown to the Client Administration Team; click an engagement to open it.

### The portal home dashboard

The new home page has two panels drawn by Analytics (Doug's rulings of 12-13-26). The Analytics team arranges both in the Manage view, and a change shows on the next page load.

**Chapter Analytics.** The system dashboard marked **Show this dashboard on the home page, as Chapter Analytics**. Every signed-in member sees it on their home page, including members who cannot open Analytics. Who sees what on it:

- A figure or a chart shows to every member. These are totals for the whole chapter and name no one.
- A panel with teams in its **Visible to** box shows only to those teams.
- A list of records shows only to the Analytics team, unless its **Visible to** box names other teams. The starter page's *Oldest unassigned engagements* list names the Client Administration Team.
- Teams named in the page's **Who can view** box limit the whole panel to those teams.
- The **Open Analytics** link, the records behind a figure, downloads and Refresh are for people who can open Analytics. The home page does not offer them to anyone else.

The starter page holds the chapter's three figures for the year (clients served, sessions held, hours mentored), Total Active Mentors, Active Client Engagements, New client engagements per month, Engagements by status and Oldest unassigned engagements. *Items awaiting processing* is no longer on it: the home page's **Reminders** panel shows waiting work to the staff who process it. The metric is still in the library.

**My Analytics.** Each member's own figures, from the one dashboard whose **Where it appears** is **Home page: My Analytics**. It is separate from the dashboard on a mentor's record tab, so staff reviewing a mentor can be shown different figures there. The starter page holds:

- Current clients
- Clients this year
- Sessions held this year
- Hours mentored this year
- Total clients served
- Hours mentored, all time
- Clients with no session in the last 30 days. A client assigned to the mentor in the last 30 days is left out, so a new client is not shown as neglected. Where an engagement has no assignment date, the day it was created is used.

The three *this year* figures also show the same period last year while the analytics upgrade is on (§9.2). The figures count the member's own and co-mentored engagements, Completed sessions only, and never an Ambassador Contact. They are computed for the member as the member, live, on each page load. A member whose mentor profile has the type Member, or who has no mentor profile, has no My Analytics panel.

*This year* is the page's **Default time range**, set to the year to date: the fiscal year while the analytics upgrade is on (§9.1), the calendar year otherwise.

**Where Analytics is switched off**, the home page keeps its earlier *At the chapter* panel: the chapter's three figures for the calendar year and the member's own beside them.

**The earlier home page** (the new home page switched off) is unchanged: the dashboard marked for the home page shows above the app tiles, only to people who can view it in Analytics.

---

## 3. Record analytics — the Analytics tab on a record

Analytics also live **where you do the work**. Open a record, click its
**Analytics** tab, and you see that record's own numbers — filtered to it
automatically, with no set-up on your part.

Six record types have one, and each ships with a dashboard already built:

| Record | Where you'll find it | What it shows out of the box |
|---|---|---|
| **Mentor** | Mentor Administration | Active clients, engagements by status, sessions per month, their client list |
| **Client engagement** | Client Management | Sessions completed, days since last contact, sessions per month, recent sessions |
| **Partner** | Partner Management | Clients referred, meetings held, referrals per month, recent meetings |
| **Funder** | Funder Management | Total received, pledged & committed, received per month, recent contributions |
| **Contact** | the Contacts directory, View Contact | Meetings attended, email conversations, meetings per month, recent meetings |
| **Company** | the Companies directory: click the company's name | Contacts at the company, engagements as a client, activity over time, its contacts |

Three things to know:

- **It respects permissions.** You see a record's analytics only if you can
  already open that record, and the numbers are calculated as *you* — so nothing
  appears that your CRM access wouldn't already show you. They're worked out
  fresh each time you open the tab, never cached.
  One exception: a partner's *Clients referred* and *Referrals per month* count
  every client the partner sent, though you may not be able to open them all.
- **The starter dashboards are yours to change.** They behave like every other
  built-in: an analytics author can edit one, add their own metrics to it, or
  delete it entirely (§5.3).
- **One dashboard per record type.** A record's tab shows one dashboard, so if
  you want something different, edit the one that's there rather than creating a
  second — the app will point you back to it if you try.

A client business profile has no screen of its own, so its dashboard (*Client Analytics*: total engagements, currently active, sessions per month, its engagements) appears as a second section on the engagement's Analytics tab in Client Management.

---

## 4. Who sees what

- **A whole page** can be limited to specific **teams** (the "Who can view" field
  when composing a page). Left blank, it uses the deployment's default analytics
  view team. A team named there must also be able to open Analytics: the field
  narrows who sees a page, it never lets another team in.
- **A single panel** can be limited to specific teams too ("Visible to" on the
  panel). Someone who lacks a panel's team simply doesn't see that panel — the rest
  of the page renders normally.
- **System dashboards** show org-wide totals, computed with a service account, so
  everyone entitled sees the same numbers.
- **Record tabs** are computed as the signed-in user, so they're naturally limited
  to what that person's CRM access allows.

---

## 5. Building your own analytics (the Manage view)

If you're on the Analytics Admin Team, you'll see a **Manage** button at the right end of the row above the panels, beside **Refresh**. It has two sections: **Metrics** and **Pages**.

### 5.1 Building a metric

Click **Metrics → + New metric**. Fill in:

1. **Name** — e.g. "Active partners". (The system makes a stable internal key from
   the name.)
2. **Record type** — which CRM records to measure (Client Engagements, Mentors,
   Companies, Contacts, Partners, Funders, Sessions, Contributions, Information
   Requests).
3. **Measure** — how to summarize them:
   - **Count of records** → a single number.
   - **Sum of a field** / **Average of a field** → a single number over a numeric
     field.
   - **Group by a field** → a breakdown (bars or pie).
   - **Over time (monthly)** → a trend line, bucketed by month.
   - **List of records** → a table.
   - **Ranking (highest first)** → a numbered list of people, for recognition programs. See *Building a ranking* below.
4. **Filters** (optional) — narrow the records: pick a field, an operator, and a
   value. Operators: `=`, `≠`, `in` (comma-separated list), `>`, `<`, is empty,
   is not empty, and two **relative-date** operators — **"in the last…"** and
   **"older than…"**. Pick one of those on a date field (e.g. *Created At*) and
   the value becomes a number plus a **days / weeks / months** unit — so "Count
   of sessions created **in the last 30 days**" is: record type *Sessions*,
   measure *Count of records*, filter *Created At · in the last · 30 · days*. The
   window is relative to when the metric runs (a cached metric rolls it forward
   on each refresh), so you never have to edit dates.
5. **Show as** — the visualization (offered options match the measure you chose).
6. **Data freshness** — **Cached** (recalculated in the background about hourly —
   best for anything that scans a lot of records) or **Live** (recalculated every
   view — best for a quick count).
7. **Applies to** — where the metric can be used: **System (org-wide)** and/or one
   or more **record types**. If you tick a record type, a **Record link field**
   appears — enter the field that ties the data to that record (for example,
   `mentorProfileId` to count a mentor's engagements). Start typing to pick from the
   record's link fields.
8. **Preview** — click it to see the metric computed against real data before you
   save.

Click **Save metric**. It now appears in the metric library and can be placed on
pages.

**Editing / deleting:** each row of the metric list has an **Edit** button and, where there is more to do, an **Other actions ▾** button with the rest (**Delete**, and **Reset to default** for a changed built-in). Every action opens a pop-up window that says what it will do; nothing happens until you click its button. A metric that's used by a page can't be deleted until you remove it from that page: the pop-up names the page.

**Built-in metrics** ship with the app (marked with a small **built-in** tag) but behave like any other metric. **Edit** makes an editable copy under the hood, so **Reset to default** then appears under **Other actions ▾** to restore the shipped version. **Delete** hides a built-in from the library and every dashboard; the **Deleted built-ins** button in the toolbar above the library opens a pop-up listing them, each with a **Restore** button, so nothing is lost. A few built-ins read the app's own operational data (submissions per month, the submission queue, contributions per month): their **Edit** opens a pop-up explaining that the builder cannot redefine them; they can still be deleted and restored.

**Finding a metric:** the toolbar above the library has **Filter**, **Clear**, the count and a search box. **Filter** opens a panel under the toolbar with five filters; the list follows each choice at once.

- **Search** matches the metric's name, its key and its record type. Type several words and a metric must match every one.
- **Record type** shows the metrics that measure one kind of record. A built-in that is calculated in code, not in the builder, is listed as **Built-in calculation**.
- **Applies to** shows the metrics you can place in one location: the system dashboards, or one record type's Analytics tab.
- **Source** separates **Yours** (built in the builder), **Built-in**, and **Built-in (changed)** (a built-in you edited).
- **On a page** shows the metrics that are on a page, or the ones on no page at all. The **Used by** column names the pages, built-in pages included.
- **Shape** picks Number, Trend over time, Breakdown or List.

While a filter is on, the toolbar names it and counts what is shown, for example "Filtered by: Source · 12 of 52 metrics". **Clear** empties the search and every filter. **Options ▾**, at the right end of the toolbar, has **Clear sort** and **Reset columns**. Your filters, sort and column widths stay in place while you edit or delete a metric, and they are kept for your next visit; the search starts empty.

**Building a ranking:** a ranking lists people highest first, such as the mentors with the most sessions this year. Choose **Ranking (highest first)** as the measure, and these fields appear:

- **Rank by** is who gets the credit. It lists each link on the record, such as *Created By (User)*, and each link followed one step, such as *Engagement → Mentor Profile (CMentorProfile)*. A session reaches its mentor only through its engagement, so sessions per mentor is *Sessions*, ranked by *Engagement → Mentor Profile*.
- **Credit co-mentors too** appears only when the ranking credits an engagement's mentor. Ticked, each engagement's records count in full for its lead mentor and in full for each co-mentor, so the totals can add up to more than the records counted. It is off unless you tick it.
- **Ranked on** is *Number of records*, or *Total of a numeric field* with the field to total.
- **Date that sets the period** makes the ranking follow the date range chosen at the top of the dashboard, measured on that date. With *No date: all time* it counts everything.
- **Show the top** is how many places to show, 10 unless you change it. People tied at the last place are all shown. Leave it empty to show everyone.

Choose **Ranked list** under **Show as** for the numbered list (place, name, total, the top three in bold), or **Bars**. Ties share a place and show as "=2". People with nothing counted in the period are not listed, nor are records with no one to credit, and Ambassador Contact sessions never count. A ranking reads many records, so keep **Data freshness** at **Cached**.

Two rankings to start from:

- **Sessions per mentor:** record type *Sessions*, rank by *Engagement → Mentor Profile*, ranked on *Number of records*, date *Date Start*.
- **New clients per mentor:** record type *Client Engagements*, rank by *Mentor Profile*, ranked on *Number of records*, date *Created At*.

### 5.2 Composing a page

Click **Pages → + New page**. Fill in:

1. **Title** and optional **Subtitle**.
2. **Where it appears** — **System (org-wide dashboard)**, **Record tab: <type>**
   (e.g. Record tab: Mentors) or **Home page: My Analytics**. This decides where the page shows up and which
   metrics you can add (a mentor page only offers mentor-scoped metrics; My Analytics offers its own metrics and the mentor ones). A record type has one dashboard, and so does My Analytics: Analytics refuses a second and names the one to edit.
3. **Default time range** — the range the page opens with.
4. **Who can view** — teams allowed to see the page (blank = the default view team).
5. **Show this dashboard on the home page, as Chapter Analytics** — (system pages only). Every signed-in member sees the page on their home page, including members who cannot open Analytics (§2, *The portal home dashboard*). The line under the box says so.
6. **Panels** — click **+ Add panel** for each: pick a **metric**, give the panel a
   **title**, choose **Show as**, set a **width** (3–12 columns out of 12), and
   optionally limit it to certain teams (**Visible to**). Reorder with the **Up** / **Down**
   buttons.

Click **Save page**. System pages appear as tabs in the viewer; a record-tab page
shows up on that record type's Analytics tab.

**Finding and changing a page:** the toolbar above the Pages list has **Filter**, **Clear**, the count and a search box (title, key or where it appears). **Filter** opens a panel with two filters, **Where it appears** and **Source** (**Yours**, **Built-in**, **Built-in (changed)**). Each row has an **Edit** button; your own pages also have **Other actions ▾** with **Delete**, and a changed built-in has **Reset to default** there. Each opens a pop-up first.

### 5.3 Editing the main dashboard (and putting a metric on it)

The **System Analytics** dashboard (the one you see first) ships built-in, but you
can edit it — add, remove, or reorder its panels, including your own metrics:

1. Go to **Manage → Pages**. You'll see **System Analytics** with a **built-in**
   tag and an **Edit** button.
2. Click **Edit**. The page opens in the editor with all of its current
   panels already loaded (it makes an editable copy the first time).
3. To **add your metric to the main page**: click **+ Add panel**, pick your metric,
   set its title / chart type / width, and (optionally) which teams can see it.
4. To **remove** a built-in panel, click its **Remove**; to **reorder**, use **Up** / **Down**.
5. Leave **"Show this dashboard on the portal home page"** ticked if you want it on
   everyone's landing page. Click **Save page**.

Your edits take over from the built-in version immediately. Changed your mind? The
page now shows a **Reset to default** link that restores the original built-in
dashboard. (Built-in **metrics** work the same way — **Customize** to edit,
**Reset to default** to revert.)

> **So the short answer to "how do I show a new metric on the main page":** build
> the metric (§5.1), then **Edit** the System Analytics page and **+ Add
> panel** with it.

---

## 6. What data can metrics use?

- **The CRM** — accounts, contacts, mentors, engagements, partners, funders,
  sessions, contributions, information requests.
- **The app's own operational data** — e.g. **Submissions received per month** and
  the **submission queue by status** come from the intake pipeline's own database,
  not the CRM. (These need the app's database to be configured; if it isn't, those
  panels show a short "not configured" note.)
- **Currency rollups** — e.g. **Contributions received per month** sums dollar
  amounts and displays them as `$…`.

---

## 7. Good to know / current limits

- **Caching vs live.** Heavy metrics (anything that scans many records) should be
  **Cached** — they refresh in the background and load instantly. **Live** metrics
  recompute every view; use them for cheap counts. Record-tab metrics always run
  live (and only over that one record's data), so they're fast and always current.
- **A metric that can't be computed** (CRM hiccup, a data source that isn't
  configured) shows a short message in its panel — it never breaks the rest of the
  page.
- **Not available:** personal (per-user) dashboards. Opening the records
  behind a figure and Excel downloads come with the analytics upgrade (§9). Tables already link
  each row to its page in the applications: an engagement, partner, funder,
  company, contact, mentor or event opens its own page; a session, contribution
  or survey response opens the engagement, funder or event it belongs to; a
  client, information request or campaign has no page and is plain text. No
  row opens the CRM.

---

## 8. FAQ

**I don't see the Manage button.** You're not on the Analytics Admin Team (or the
app's database isn't configured, which authoring needs). Ask a CBM administrator.

**A panel says "not configured on this deployment."** That metric reads the app's
operational database, which isn't attached in this environment. It'll work where the
database is configured (production/test).

**A record's Analytics tab says no analytics are set up.** Its dashboard was
deleted (built-ins can be), or that record type never had one. Build a metric with
**Applies to →** that record type and a record link field, then a page scoped to it
— see §5. If the dashboard was deleted, an author can restore it from the deleted
list in Manage → Metrics/Pages.

**I tried to add a second dashboard for a record type and got a message.** That's
deliberate: a record's tab shows one dashboard, so the app points you at the
existing one to edit instead (§3).

**Numbers look stale.** Cached panels show "as of …". Click **Refresh** to
recompute the page now.

**Who can see the dashboard on the portal home?** On the new home page, every signed-in member sees Chapter Analytics, and each mentor sees My Analytics with their own figures (§2). On the earlier home page, only people allowed to view the dashboard in Analytics.

---

## 9. The analytics upgrade

Everything in this section appears only where a CRM administrator has switched on **Analytics upgrade** at System Settings, and the Analytics agent (§9.8) only where **Analytics agent** is switched on too. With them off, Analytics is exactly as the sections above describe.

### 9.1 Fiscal quarters and years

**For viewers.** The *Time range* list starts with fiscal periods: this quarter, last quarter, each earlier quarter back two fiscal years, fiscal year to date, last fiscal year and the fiscal years before it. The rolling ranges (Last 7, 30 and 90 days, Last 12 months, All time) follow.

A fiscal year is named by the calendar year in which it ends. With a July start, July 2026 to June 2027 is FY2027, and December 8, 2026 falls in Q2 FY2027. Early in a fiscal year the name therefore reads a year ahead.

*Custom range…* asks for a From day and a To day, both included, then Apply. Use it for any calendar period, such as the calendar year 2025.

**For authors.** In the page editor, *Default time range* offers the fiscal periods relative to the day the page is viewed. A page saved earlier with *This quarter* or *Year to date* now opens on this fiscal quarter or fiscal year to date; with a January start they are the same days.

**For administrators.** The fiscal year's first month is *Fiscal year first month* at System Settings. It is January until set, which makes the fiscal year the calendar year.

### 9.2 Comparing with an earlier period

**For viewers.** *Compare with*, beside the time range, offers Nothing, Previous period, or Same period last year. The page opens on its author's choice, marked *(page default)*; change it for your own view.

Each figure that follows the date range then shows the earlier figure, the difference and the percentage, for example *Same period last year: 52 ▲ 8 (+15.4%)*, with the two date spans beneath it.

A period not yet over is compared with the same days of the earlier period. On December 8, Q2 FY2027 so far (October 1 to December 8) is compared with October 1 to December 8, 2025, never with the whole of last year's Q2. Hover over the comparison to see the earlier period's full total.

A completed period is compared whole to whole. A custom or rolling range is compared with the equal span just before it, or the same dates a year earlier.

A trend draws the earlier period as a second, lighter line. A bar chart shows each bar's change beside its value.

A figure that does not follow the date range (a count of how things stand now, a breakdown of all records) shows *No comparison*; hover over it for the reason. A list has no figure to compare.

**For authors.** Set the page's *Default comparison* in the page editor.

### 9.3 Baselines

**For viewers.** A figure with a baseline shows it beside the figure, for example *60 · baseline 57 · 5% above*, green on the good side and red on the other. Hover over it to see whether higher or lower is better and how the baseline was worked out. A trend draws the baseline as a dashed gold line.

The baseline is hidden while a filter is set (§9.6), because it was set for the whole.

**For authors.** In Manage, Metrics, open a metric's *Other actions ▾* and choose *Baseline*. Choose whether higher or lower is better, then give each fiscal year its figure. For a seasonal metric, also give quarter figures; a quarter figure wins for its quarter. *+ Add a fiscal year* adds a row; a year left out carries the last earlier year's figures forward.

For a count that builds up over time (one that follows the date range), the yearly figure is spread evenly over the days: 300 a year gives about 57 for October 1 to December 8. For a count of how things stand now, or a percentage, the figure is taken as written for the quarter or fiscal year the range ends in.

Every baseline saved is recorded in the action history, with the figures before and after.

### 9.4 Opening the records behind a figure

**For viewers.** Click a number, a bar, a pie slice, a point on a trend or a name in a ranking. A pop-up lists the records behind it, with the same columns as the CRM's own list for that record type. Each name opens the record's page in the applications.

The list is read with your own CRM access. When some records lie outside it, the heading says so, for example *14 records; none are within your access*. A page's author may name teams that see full lists; CRM administrators always do.

In Analytics and on a record's Analytics tab, a toolbar above the list gives the number of records in the whole list, and the next hundred load as you scroll down. On the home page, *Show more* reads the next hundred. A figure calculated in code from several sources cannot list its records; clicking it says so.

On a record's Analytics tab, the list is always read with your own access.

**For authors.** In the page editor, *Teams that see full lists* names the teams whose members see every record behind a figure on that page.

### 9.5 Excel downloads

**For viewers.** Every panel has *Other actions ▾*, *Export to Excel*. The workbook's *Figures* sheet holds the figures as shown, with the comparison and the baseline; its *Records* sheet holds the records behind them that you could see; its *About* sheet says what it holds and when it was made.

Every records list (§9.4) has *Export to Excel* too, which downloads its records: in Analytics and on a record's Analytics tab it is under *Other Actions ▾* at the right end of the toolbar above the list, and on the home page under *Other actions ▾* at the top of the pop-up.

Dates are real dates, ZIP codes and telephone numbers stay text, and the header row is bold and frozen. Times are in UTC, as the column heading says. Every download is recorded in the action history.

### 9.6 Dashboard filters

**For viewers.** A page whose author added filters shows them as drop-down lists at the top. Each narrows every panel at once; *Clear filters* resets them.

A panel the filter cannot reach says *Not filtered by …* under it. A filter reaches a panel whose records are its record type, or link to it: a Mentor filter on engagements also narrows sessions, through their engagement.

The page's address carries the date range, the comparison and the filters, so a filtered view can be bookmarked or sent. A filtered figure is computed when viewed, so it may take a moment longer.

On a record's Analytics tab, the filters work the same way; they last while the page is open.

**For authors.** In the page editor, under *Filters*, *+ Add filter* asks for a record type, a field (an option list, a yes-or-no field, or a link such as Mentor), a label, the values it offers (choose none to offer every value) and an optional default. Viewers cannot add filters of their own.

### 9.7 The richer builder

**For authors.** The metric builder gains these, each saved like any other metric:

*Ratio of two metrics* divides one saved metric by another, shown as a percentage or a number, across record types, such as sessions per active client. A zero divisor shows "—". Clicking a ratio opens its first metric's records.

*Share of these records…*, a button on a ratio, builds the common case in one step: it saves a count of all the records, a count of the share of them, and the share as a percentage.

*Funnel of metrics* draws an ordered list of saved metrics as narrowing bars, with the share that continues from each step. Clicking a step opens its own records.

*Then by*, on *Group by a field*, groups by a second field; show it as stacked bars, side-by-side bars or a table.

*Over time* has an *Interval*: Follow the date range (the default), day, week, month, fiscal quarter or fiscal year. *Running total* adds each period to the ones before it. A trend saved before the upgrade keeps its month.

Comparisons, baselines and filters apply to ratios and funnels too. A ratio or a funnel is built from metrics that are not themselves ratios or funnels.

### 9.8 The Analytics agent

**For viewers.** *Ask the Analytics agent* opens a pane on the right. Describe the chart you want in plain words, for example *new client engagements each month this fiscal year, by industry*, and Send. The agent drafts the chart in the metric builder's form and shows it. Refine it in later messages: *by quarter instead*, *only active clients*.

The agent sees the CRM's record types, fields and option lists, and the totals of its own charts. It never sees your records: names of people and companies reach it as *item 1*, *item 2*.

The chart is computed with your own CRM access and says so, so it may count fewer records than the pages beside it. Members of the teams named at System Settings get the organisation-wide figures.

Under the chart: *Ask an author to add this* sends it to the analytics authors; *Other actions ▾*, *Export to Excel* downloads it. The *Conversation* list reopens earlier conversations. A conversation you neither send nor save is deleted 30 days after its last message.

**For authors.** You also get *Save to library* and *Add to a page*, which saves it and places it at the end of a dashboard page, and, under *Other actions ▾*, *Open in the metric builder*.

Manage gains a *Suggestions* tab: the charts viewers asked you to add. *Open in the metric builder* opens one unsaved, to adjust and save; *Other actions ▾* reads the conversation or dismisses the suggestion.

The agent has its own monthly budget. Once spent, the pane says the agent is unavailable until the first of the month. Every question and every saved chart is recorded in the action history.

---

*Related: the deployment/activation runbook is `ANALYTICS-SETUP.md`. The design and
build record is `prds/analytics-app-plan.md`.*

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.15 | 12-31-26 14:29 | Claude (Claude Code, helper 124-courses-guides) | Written 12-22-26, merged with the later revisions at release 0.526.1. Who can use it: the Mentor Administration, Marketing Admin and Ambassador program teams read the Feedback and Ambassador Program pages in their own applications, where switched on (#124, Doug's rulings AA2 and AA4 of 12-19-26). |
| 1.14 | 12-31-26 13:45 | Claude (Claude Code, coordinator) | A partner's two referral figures count every referred client (#150). |
| 1.13 | 12-14-26 21:39 | Claude (Claude Code) | §5.1, §5.2, §9.4 and §9.5 follow the grid standard (v0.474.0): the libraries' toolbar and Filter panel, Deleted built-ins as a pop-up from the toolbar, the records list loading as you scroll with Export to Excel in the toolbar's Other Actions ▾; Show more stays on the home page. |
| 1.12 | 12-13-26 22:18 | Claude (Claude Code) | §2: *Clients with no session in the last 30 days* leaves out a client assigned in the last 30 days. |
| 1.11 | 12-13-26 21:53 | Claude (Claude Code) | §2, §5.2 and §8: the home page's two panels, Chapter Analytics (every member) and My Analytics (each member's own figures, a location of its own), who sees what on each, and the starter pages (Doug's rulings of 12-13-26). |
| 1.10 | 12-13-26 21:14 | Claude (Claude Code) | Who can use it and §4: only the Analytics team and CRM administrators open Analytics; the Feedback and Ambassador Program pages no longer bring other teams in (Doug's ruling of 12-13-26 (option C)). |
| 1.9 | 12-09-26 14:08 | Claude (Claude Code) | §3: the Company dashboard (opened from the Companies directory) and the Client dashboard (a second section on the engagement's tab) added; the sentence saying neither had a tab removed. |
| 1.8 | 12-09-26 14:05 | Claude (Claude Code) | §1 rewritten from Doug's description of the three layers, corrected against the application: the result shapes and display types each allows, filters belonging to the metric and the page, a panel belonging to one page, and what a metric cannot do (it is not an SQL query). |
| 1.7 | 12-09-26 01:18 | Claude (Claude Code) | §9, the analytics upgrade, for viewers and authors: fiscal periods, comparison, baselines, the records behind a figure, Excel downloads, dashboard filters, the richer builder and the Analytics agent (v0.413.0 to v0.421.0, `prds/analytics-upgrade-plan.md`). §7's limits updated. |
| 1.6 | 12-08-26 16:51 | Claude (Claude Code) | Table rows open pages in the applications, never the CRM (v0.410.1; Doug's option A of `OPEN-ITEMS.md` #110 (9), 12-08-26). |
| 1.5 | 12-05-26 00:52 | Claude (Claude Code) | §5.2 and §5.3: the panel buttons are named Up and Down (v0.395.2). |
| 1.4 | 12-04-26 23:12 | Claude (Claude Code) | §5.1 and §5.2: Edit buttons, Other actions ▾ and pop-ups replace the links; the Pages list's search and filters (v0.394.0). |
| 1.3 | 12-04-26 18:53 | Claude (Claude Code) | §5: the Manage button sits beside Refresh, no longer in the top bar (v0.391.0). |
| 1.2 | 12-04-26 14:56 | Claude (Claude Code) | §5.1: the Ranking measure and *Building a ranking* (v0.386.0 to v0.389.0, `prds/ranking-metrics-plan.md`). |
| 1.1 | 12-04-26 01:54 | Claude (Claude Code) | §5.1: finding a metric — the library's search box and five filters (v0.385.0). Revision header and this change log added. |
| 1.0 | — | — | The guide before revision control. |
