# Analytics — User Guide

Last Updated: 12-08-26 16:51 · Revision 1.6 — see the change log at the end.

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

---

## 1. The big picture — three building blocks

Analytics is made of three reusable pieces:

| Piece | What it is |
|---|---|
| **Metric** | A reusable, named piece of data — e.g. "Total Active Mentors", "Engagements by status", "Contributions received per month". A metric produces one of four shapes: a **single number**, a **trend over time**, a **breakdown by category**, or a **list of records**. |
| **Panel** | A metric shown a particular way (a big number, a line chart, bars, a pie, or a table). |
| **Page** | An ordered collection of panels. A page is either a **system dashboard** (org-wide) or a **record tab** (shown on an individual record, e.g. a mentor). |

You build a metric once and reuse it on any number of panels and pages.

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

**What ships by default (the System Analytics page):**

- **Total Active Mentors** — a count.
- **Active Client Engagements** — a count.
- **New client engagements per month** — a trend line.
- **Engagements by status** — a bar breakdown.
- **Oldest unassigned engagements** — a table; click an engagement to open it in
  the CRM.

### The portal home dashboard

If a dashboard has been marked **"Show on portal home"**, its panels also appear on
the portal landing page (above your app tiles), so the key numbers greet you when
you sign in. On the new home page (when it is switched on) the dashboard is the
**Analytics** panel at the end of the page; the chapter's own numbers for the year
are in **At the chapter**, which every member sees. Only people who can view that dashboard see it there; everyone else's
home page is unchanged. There's an **"Open Analytics →"** link to jump to the full
app.

---

## 3. Record analytics — the Analytics tab on a record

Analytics also live **where you do the work**. Open a record, click its
**Analytics** tab, and you see that record's own numbers — filtered to it
automatically, with no set-up on your part.

Five record types have one, and each ships with a dashboard already built:

| Record | Where you'll find it | What it shows out of the box |
|---|---|---|
| **Mentor** | Mentor Administration | Active clients, engagements by status, sessions per month, their client list |
| **Client engagement** | Client Management | Sessions completed, days since last contact, sessions per month, recent sessions |
| **Partner** | Partner Management | Clients referred, meetings held, referrals per month, recent meetings |
| **Funder** | Funder Management | Total received, pledged & committed, received per month, recent contributions |
| **Contact** | the Contacts directory, View Contact | Meetings attended, email conversations, meetings per month, recent meetings |

Three things to know:

- **It respects permissions.** You see a record's analytics only if you can
  already open that record, and the numbers are calculated as *you* — so nothing
  appears that your CRM access wouldn't already show you. They're worked out
  fresh each time you open the tab, never cached.
- **The starter dashboards are yours to change.** They behave like every other
  built-in: an analytics author can edit one, add their own metrics to it, or
  delete it entirely (§5.3).
- **One dashboard per record type.** A record's tab shows one dashboard, so if
  you want something different, edit the one that's there rather than creating a
  second — the app will point you back to it if you try.

Companies and client business profiles don't have a tab yet: neither has a full
record screen in the app to hang one on.

---

## 4. Who sees what

- **A whole page** can be limited to specific **teams** (the "Who can view" field
  when composing a page). Left blank, it uses the deployment's default analytics
  view team.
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

**Built-in metrics** ship with the app (marked with a small **built-in** tag) but behave like any other metric. **Edit** makes an editable copy under the hood, so **Reset to default** then appears under **Other actions ▾** to restore the shipped version. **Delete** hides a built-in from the library and every dashboard; deleted built-ins are listed under **Deleted built-ins** below the library, each with a **Restore** button, so nothing is lost. A few built-ins read the app's own operational data (submissions per month, the submission queue, contributions per month): their **Edit** opens a pop-up explaining that the builder cannot redefine them; they can still be deleted and restored.

**Finding a metric:** the library has a search box and five filters above the list.

- **Search** matches the metric's name, its key and its record type. Type several words and a metric must match every one.
- **Record type** shows the metrics that measure one kind of record. A built-in that is calculated in code, not in the builder, is listed as **Built-in calculation**.
- **Applies to** shows the metrics you can place in one location: the system dashboards, or one record type's Analytics tab.
- **Source** separates **Yours** (built in the builder), **Built-in**, and **Built-in (changed)** (a built-in you edited).
- **On a page** shows the metrics that are on a page, or the ones on no page at all. The **Used by** column names the pages, built-in pages included.
- **Shape** picks Number, Trend over time, Breakdown or List.

The count beside the filters says how many metrics are shown, for example "12 of 52 metrics". **Clear** empties the search and every filter. Your choices stay in place while you edit or delete a metric, and the column sort still applies.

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
2. **Where it appears** — **System (org-wide dashboard)** or **Record tab: <type>**
   (e.g. Record tab: Mentors). This decides where the page shows up and which
   metrics you can add (a mentor page only offers mentor-scoped metrics).
3. **Default time range** — the range the page opens with.
4. **Who can view** — teams allowed to see the page (blank = the default view team).
5. **Show this dashboard on the portal home** — (system pages only) surfaces the
   page on everyone's portal landing page.
6. **Panels** — click **+ Add panel** for each: pick a **metric**, give the panel a
   **title**, choose **Show as**, set a **width** (3–12 columns out of 12), and
   optionally limit it to certain teams (**Visible to**). Reorder with the **Up** / **Down**
   buttons.

Click **Save page**. System pages appear as tabs in the viewer; a record-tab page
shows up on that record type's Analytics tab.

**Finding and changing a page:** above the Pages list are a search box (title, key or where it appears), a **Where it appears** filter, a **Source** filter (**Yours**, **Built-in**, **Built-in (changed)**), a count and **Clear**. Each row has an **Edit** button; your own pages also have **Other actions ▾** with **Delete**, and a changed built-in has **Reset to default** there. Each opens a pop-up first.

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
- **Not yet available:** clicking a chart to "drill down" into the underlying rows,
  exporting to CSV/Excel, and personal (per-user) dashboards. Tables already link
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

**Who can see the dashboard on the portal home?** Only people allowed to view that
dashboard. It's marked "Show on portal home" by whoever built the page.

---

*Related: the deployment/activation runbook is `ANALYTICS-SETUP.md`. The design and
build record is `prds/analytics-app-plan.md`.*

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.6 | 12-08-26 16:51 | Claude (Claude Code) | Table rows open pages in the applications, never the CRM (v0.410.1; Doug's option A of `OPEN-ITEMS.md` #110 (9), 12-08-26). |
| 1.5 | 12-05-26 00:52 | Claude (Claude Code) | §5.2 and §5.3: the panel buttons are named Up and Down (v0.395.2). |
| 1.4 | 12-04-26 23:12 | Claude (Claude Code) | §5.1 and §5.2: Edit buttons, Other actions ▾ and pop-ups replace the links; the Pages list's search and filters (v0.394.0). |
| 1.3 | 12-04-26 18:53 | Claude (Claude Code) | §5: the Manage button sits beside Refresh, no longer in the top bar (v0.391.0). |
| 1.2 | 12-04-26 14:56 | Claude (Claude Code) | §5.1: the Ranking measure and *Building a ranking* (v0.386.0 to v0.389.0, `prds/ranking-metrics-plan.md`). |
| 1.1 | 12-04-26 01:54 | Claude (Claude Code) | §5.1: finding a metric — the library's search box and five filters (v0.385.0). Revision header and this change log added. |
| 1.0 | — | — | The guide before revision control. |
