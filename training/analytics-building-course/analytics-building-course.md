# Analytics — building metrics and pages

Last Updated: 12-10-26 03:55 · Revision 0.2 — see change log at the end.

A hands-on course for analytics authors, the Analytics Admin Team: building metrics with the richer builder (a trend's interval, a running total, a share of records, a funnel), giving a metric a baseline, composing a dashboard page with a default comparison, a full-list team and filters, and taking a chart from the Analytics agent onto a page. It runs on the Business Mentors Association's training system and takes about an hour. Every screen is explained in *Analytics — User Guide*, sections 5 and 9.

**Status.** Draft, not yet run end to end by a test user.

Every value to type is in its own box. Copy it and paste it rather than typing.

## For the trainer

**Once, by an administrator** (in **System Settings** on the training system, the Settings tab), check that **Analytics upgrade**, **Analytics agent** and **Training courses** read On, that **Fiscal year first month** reads July, and that **Training sign-ins** holds an entry for the role *Analytics author*, naming a member of the Analytics Admin Team (Mark Marketing on the training system).

## Before you start

**Each test user needs:**

- Chrome, with private windows allowed.
- **Keep this course page in a normal window, and do every exercise in a private window.** A browser holds one sign-in per site in its normal windows and another in its private windows. The training system is the same site as this course, so signing in to an exercise in the window that holds the course would sign the course out of your name.
- **Your initials**, two letters such as DB. You add them, after a space, to the end of every name you make, so two test users' metrics and pages never mix. **The trainer uses TC**: the page *Chapter activity TC* is the one the course *Analytics — reading the dashboards* reads.
- The **Analytics author** training sign-in: {{signin:Analytics author}}
- About an hour. Your metrics and page stay on the training system.

**What to expect from the figures.** The training system's records were all made in November 2026, so every period before October 2026 shows nothing. The Analytics author's own CRM access reads no engagements: the figures count the whole chapter, but the lists of records behind them, and the agent's charts, show what that access reads. Section 8 shows this.

## 1. Open Analytics as an author

### 1.1 Open the training system

- **Where:** Chrome, a new private window (Ctrl+Shift+N), the address bar.
- **Action:** paste the address below and press Enter.

```
{{training_url}}/
```

- **You should see:** the sign-in box.
- **If not:** if a home page opens without asking, stop and tell the trainer whose name its header bar shows.
- **What it does:** starts a fresh sign-in, apart from this course's window.

### 1.2 Sign in as the author

- **Where:** the private window, the sign-in box.
- **Action:** type the **Analytics author** login's username and password from *Before you start*, then click **Sign in**.
- **You should see:** the home page, its header bar naming the author.
- **If not:** stop and tell the trainer the message under the password box.
- **What it does:** authors are the Analytics Admin Team.

### 1.3 Open Analytics

- **Where:** the private window, the address bar.
- **Action:** paste the address below and press Enter.

```
{{training_url}}/analytics/
```

- **You should see:** the page *Analytics* with **Refresh**, **Manage** and **Ask the Analytics agent** at the top.
- **If not:** if **Manage** is missing, the sign-in is not on the Analytics Admin Team: stop and tell the trainer.
- **What it does:** Manage is where metrics and pages are built.

### 1.4 Open Manage

- **Where:** Analytics, the top row.
- **Action:** click **Manage**.
- **You should see:** the *Metric library*, with **+ New metric**, and the tabs *Metrics*, *Pages* and *Suggestions*.
- **If not:** stop and tell the trainer.
- **What it does:** the library lists every metric, built-in and authored.

**Checkpoint:** type the number of metrics the line beside *Clear* counts.

## 2. A trend with an interval

### 2.1 Start a new metric

- **Where:** Analytics, Manage, the *Metrics* tab.
- **Action:** click **+ New metric**.
- **You should see:** a pop-up titled *New metric*.
- **If not:** stop and tell the trainer.
- **What it does:** opens the metric builder.

### 2.2 Name it

- **Where:** the pop-up *New metric*, the *Name* box.
- **Action:** paste the name below, then type a space and your initials.

```
Sessions per month
```

- **You should see:** the *Name* box reads, for example, *Sessions per month DB*.
- **If not:** retype it.
- **What it does:** your initials keep your metric apart from other test users'.

### 2.3 Choose the record type

- **Where:** the pop-up, the *Record type* list.
- **Action:** choose **Sessions**.
- **You should see:** *Record type* reads Sessions.
- **If not:** stop and tell the trainer.
- **What it does:** the metric counts session records.

### 2.4 Choose Over time

- **Where:** the pop-up, the *Measure* list.
- **Action:** choose **Over time**.
- **You should see:** a *Date field* list, an *Interval* list reading *Follow the date range*, and a *Running total* box.
- **If not:** if the list reads *Over time (monthly)* with no *Interval*, the analytics upgrade is off: stop and tell the trainer.
- **What it does:** a trend: one point per day, week, month, fiscal quarter or fiscal year.

### 2.5 Choose the date

- **Where:** the pop-up, the *Date field* list.
- **Action:** choose **Created At (datetime)**.
- **You should see:** *Date field* reads Created At (datetime).
- **If not:** stop and tell the trainer.
- **What it does:** each session counts in the period it was recorded.

### 2.6 Choose the month

- **Where:** the pop-up, the *Interval* list.
- **Action:** choose **Month**, and leave *Running total* unticked.
- **You should see:** *Interval* reads Month.
- **If not:** stop and tell the trainer.
- **What it does:** one point per month, whatever date range the page shows.

### 2.7 Preview it

- **Where:** the pop-up, the buttons at the bottom.
- **Action:** click **Preview**.
- **You should see:** under *Preview*, a line chart over the last twelve months, rising to the number of sessions in Nov 2026.
- **If not:** stop and tell the trainer the message under *Preview*.
- **What it does:** computes the metric without saving it.

### 2.8 Save it

- **Where:** the pop-up.
- **Action:** click **Save metric**.
- **You should see:** the pop-up closes, and the library lists *Sessions per month* with your initials.
- **If not:** stop and tell the trainer the red message's words.
- **What it does:** saves the metric to the library.

**Checkpoint:** type the number of sessions the preview showed for Nov 2026.

## 3. A running total by fiscal quarter

### 3.1 Start a new metric

- **Where:** Analytics, Manage, the *Metrics* tab.
- **Action:** click **+ New metric**.
- **You should see:** a pop-up titled *New metric*.
- **If not:** stop and tell the trainer.
- **What it does:** opens the metric builder.

### 3.2 Name it

- **Where:** the pop-up, the *Name* box.
- **Action:** paste the name below, then type a space and your initials.

```
Sessions running total
```

- **You should see:** the *Name* box reads, for example, *Sessions running total DB*.
- **If not:** retype it.
- **What it does:** names the metric.

### 3.3 Choose Sessions and Over time

- **Where:** the pop-up, the *Record type* list, then the *Measure* list.
- **Action:** choose **Sessions** in *Record type*, then **Over time** in *Measure*.
- **You should see:** *Date field*, *Interval* and *Running total* appear.
- **If not:** stop and tell the trainer.
- **What it does:** another trend over sessions.

### 3.4 Choose the date and the fiscal quarter

- **Where:** the pop-up, the *Date field* list, then the *Interval* list.
- **Action:** choose **Created At (datetime)** in *Date field*, then **Fiscal quarter** in *Interval*.
- **You should see:** *Interval* reads Fiscal quarter.
- **If not:** stop and tell the trainer.
- **What it does:** one point per fiscal quarter, named Q1 FY2027 and so on.

### 3.5 Tick Running total and save

- **Where:** the pop-up.
- **Action:** tick **Running total**, then click **Save metric**.
- **You should see:** the library lists *Sessions running total* with your initials.
- **If not:** stop and tell the trainer the red message's words.
- **What it does:** each quarter adds to the ones before it.

**Checkpoint:** type the interval you chose in step 3.4.

## 4. A share of records

### 4.1 Start a ratio

- **Where:** Analytics, Manage, the *Metrics* tab.
- **Action:** click **+ New metric**, then choose **Ratio of two metrics** in the *Measure* list.
- **You should see:** the lists *Divide*, *By* and *The result is*, and a button **Share of these records…**; *Record type* and *Filters* are hidden.
- **If not:** stop and tell the trainer.
- **What it does:** a ratio divides one saved metric by another.

### 4.2 Open the shortcut

- **Where:** the pop-up.
- **Action:** click **Share of these records…**.
- **You should see:** a pop-up titled *Share of these records*, with *Name*, *Record type*, two filter areas and **Save the share**.
- **If not:** stop and tell the trainer.
- **What it does:** builds both counts and the share in one step.

### 4.3 Name the share

- **Where:** the pop-up *Share of these records*, the *Name* box.
- **Action:** select everything in the box (Ctrl+A), paste the name below, then type a space and your initials.

```
Share active
```

- **You should see:** the *Name* box reads, for example, *Share active DB*.
- **If not:** retype it.
- **What it does:** names the share and its two counts.

### 4.4 Choose Client Engagements

- **Where:** the pop-up, the *Record type* list.
- **Action:** choose **Client Engagements**.
- **You should see:** *Record type* reads Client Engagements. If the filter row under *The share is the records where* disappears, click the **+ Add filter** under that heading.
- **If not:** stop and tell the trainer.
- **What it does:** the share counts engagements.

### 4.5 Say which records are the share

- **Where:** the filter row under *The share is the records where*.
- **Action:** choose **Engagement Status** in its first list and **=** in its second, then paste the value below in its text box.

```
Active
```

- **You should see:** the row reads Engagement Status, =, Active.
- **If not:** stop and tell the trainer.
- **What it does:** the share is the active engagements; *all the records* are every engagement, since the first filter area is left empty.

### 4.6 Save the share

- **Where:** the pop-up.
- **Action:** click **Save the share**.
- **You should see:** the pop-up closes; a notice reads *The share and its two counts are saved in the library.* The library lists *Share active* with your initials, and the two counts: *— all records* and *— the share*.
- **If not:** stop and tell the trainer the red message's words.
- **What it does:** three metrics in one step.

**Checkpoint:** type the names of the three metrics step 4.6 saved.

## 5. A funnel

### 5.1 Start the funnel

- **Where:** Analytics, Manage, the *Metrics* tab.
- **Action:** click **+ New metric**, then choose **Funnel of metrics** in the *Measure* list.
- **You should see:** *Steps, first to last*, with two step lists.
- **If not:** stop and tell the trainer.
- **What it does:** a funnel draws saved metrics as narrowing bars.

### 5.2 Name it

- **Where:** the pop-up, the *Name* box.
- **Action:** paste the name below, then type a space and your initials.

```
Engagement funnel
```

- **You should see:** the *Name* box reads, for example, *Engagement funnel DB*.
- **If not:** retype it.
- **What it does:** names the funnel.

### 5.3 Choose the two steps

- **Where:** the pop-up, *Steps, first to last*.
- **Action:** in the first list choose your **Share active … — all records**; in the second, your **Share active … — the share**.
- **You should see:** both steps chosen, each with your initials.
- **If not:** stop and tell the trainer.
- **What it does:** every engagement, then the active ones.

### 5.4 Preview and save

- **Where:** the pop-up.
- **Action:** click **Preview**, read it, then click **Save metric**.
- **You should see:** the preview: two bars, 18 and 7, and between them *↓ 38.9% continue*. After saving, the library lists *Engagement funnel* with your initials.
- **If not:** stop and tell the trainer the preview's figures.
- **What it does:** the share that continues from each step to the next.

**Checkpoint:** type the percentage between the funnel's two bars.

## 6. A baseline

### 6.1 Open your trend's menu

- **Where:** Analytics, Manage, the *Metrics* tab, the row of your *Sessions per month*.
- **Action:** click **Other actions ▾** on that row, then **Baseline**.
- **You should see:** a pop-up titled *Baseline of “Sessions per month …”*, *Higher is better* chosen, and one row for FY 2027.
- **If not:** stop and tell the trainer.
- **What it does:** a baseline is the figure the metric is measured against.

### 6.2 Type the year's figure

- **Where:** the pop-up, the FY 2027 row, the *Year* box.
- **Action:** paste the value below.

```
400
```

- **You should see:** *Year* shows 400.
- **If not:** retype it.
- **What it does:** the figure for the whole fiscal year.

### 6.3 Type the second quarter's figure

- **Where:** the pop-up, the FY 2027 row, the *Q2* box.
- **Action:** paste the value below.

```
120
```

- **You should see:** *Q2* shows 120.
- **If not:** retype it.
- **What it does:** a quarter figure wins for its quarter; the rest of the year spreads the yearly figure by days.

### 6.4 Save the baseline

- **Where:** the pop-up.
- **Action:** click **Save baseline**.
- **You should see:** the pop-up closes; a notice reads *The baseline of “Sessions per month …” is saved.*
- **If not:** stop and tell the trainer the red message's words.
- **What it does:** every baseline saved is recorded in the action history.

**Checkpoint:** type the two figures you gave the baseline.

## 7. Compose a page

### 7.1 Start a page

- **Where:** Analytics, Manage, the *Pages* tab.
- **Action:** click **+ New page**.
- **You should see:** a pop-up titled *New page*, with *Title*, *Default time range*, *Default comparison*, *Teams that see full lists*, *Filters* and *Panels*.
- **If not:** if *Default comparison* is missing, the analytics upgrade is off: stop and tell the trainer.
- **What it does:** a page holds panels, each a metric drawn one way.

### 7.2 Title it

- **Where:** the pop-up *New page*, the *Title* box.
- **Action:** paste the title below, then type a space and your initials.

```
Chapter activity
```

- **You should see:** the *Title* box reads, for example, *Chapter activity DB*.
- **If not:** retype it.
- **What it does:** the page's tab on Analytics.

### 7.3 Choose its defaults

- **Where:** the pop-up, the *Default time range* list, then the *Default comparison* list.
- **Action:** choose **This fiscal quarter**, then **Previous period**.
- **You should see:** both lists read as chosen.
- **If not:** stop and tell the trainer.
- **What it does:** the page opens on this quarter, compared with the same days of the last one; viewers may change either.

### 7.4 Name the full-list team

- **Where:** the pop-up, the *Teams that see full lists* box.
- **Action:** paste the value below.

```
Mentor Administration Team
```

- **You should see:** the box shows it.
- **If not:** retype it.
- **What it does:** members of that team see every record behind a figure; everyone else sees what their own access reads.

### 7.5 Add the Mentor filter

- **Where:** the pop-up, under *Filters*.
- **Action:** click **+ Add filter**. In the new row choose **Client Engagements** in *Record type* and **Mentor Profile (CMentorProfile)** in *Field*; select everything in *Label* (Ctrl+A) and paste the value below. Leave *Values offered* unselected and *Default* at All (no default).

```
Mentor
```

- **You should see:** the row reads Client Engagements, Mentor Profile (CMentorProfile), Mentor.
- **If not:** stop and tell the trainer.
- **What it does:** a drop-down list at the top of the page that narrows every panel it can reach.

### 7.6 Add the Industry filter

- **Where:** the pop-up, under *Filters*.
- **Action:** click **+ Add filter**. In the new row choose **Companies** in *Record type* and **Industry** in *Field*; select everything in *Label* (Ctrl+A) and paste the value below.

```
Industry
```

- **You should see:** the second row reads Companies, Industry, Industry.
- **If not:** stop and tell the trainer.
- **What it does:** engagements are reached through their company.

### 7.7 Add the first panel

- **Where:** the pop-up, under *Panels*.
- **Action:** click **+ Add panel**. In the new panel choose your **Sessions per month** in *Metric*, paste the title below in *Title*, choose **Line** in *Show as*, and set *Width* to 6.

```
Sessions per month
```

- **You should see:** the panel box reads as set.
- **If not:** stop and tell the trainer.
- **What it does:** the trend, half the page wide.

### 7.8 Add the second panel

- **Where:** the pop-up, under *Panels*.
- **Action:** click **+ Add panel**. Choose your **Sessions running total** in *Metric*, paste the title below in *Title*, choose **Line** in *Show as*, and set *Width* to 6.

```
Sessions running total
```

- **You should see:** a second panel box, as set.
- **If not:** stop and tell the trainer.
- **What it does:** the running total beside the trend.

### 7.9 Add the third panel

- **Where:** the pop-up, under *Panels*.
- **Action:** click **+ Add panel**. Choose your **Share active** in *Metric*, paste the title below in *Title*, choose **Number** in *Show as*, and set *Width* to 4.

```
Share active
```

- **You should see:** a third panel box, as set.
- **If not:** stop and tell the trainer.
- **What it does:** the share as a percentage.

### 7.10 Add the fourth panel

- **Where:** the pop-up, under *Panels*.
- **Action:** click **+ Add panel**. Choose your **Engagement funnel** in *Metric*, paste the title below in *Title*, choose **Funnel** in *Show as*, and set *Width* to 4.

```
Engagement funnel
```

- **You should see:** a fourth panel box, as set.
- **If not:** stop and tell the trainer.
- **What it does:** the funnel.

### 7.11 Add the fifth panel

- **Where:** the pop-up, under *Panels*.
- **Action:** click **+ Add panel**. Choose **Engagements by status** in *Metric*, paste the title below in *Title*, choose **Bars** in *Show as*, and set *Width* to 4.

```
Engagements by status
```

- **You should see:** a fifth panel box, as set.
- **If not:** stop and tell the trainer.
- **What it does:** a built-in metric, placed beside your own.

### 7.12 Save the page

- **Where:** the pop-up.
- **Action:** click **Save page**.
- **You should see:** the *Pages* list shows *Chapter activity* with your initials, and 5 panels.
- **If not:** stop and tell the trainer the red message's words.
- **What it does:** the page appears as a tab on Analytics for everyone who may view it.

**Checkpoint:** type the title of the page you saved.

## 8. Read your page as its viewers will

### 8.1 Open your page

- **Where:** Analytics, Manage.
- **Action:** click **← Back to dashboards**, then click the tab of your *Chapter activity* page.
- **You should see:** *Time range* reads This quarter (Q2 FY2027), *Compare with* reads Previous period (page default), the filter bar holds *Mentor* and *Industry*, and five panels. *Sessions per month* carries a red or green baseline pill and a *Previous period:* line.
- **If not:** stop and tell the trainer what is missing.
- **What it does:** what a viewer meets when they open the page.

### 8.2 Open the records behind a bar

- **Where:** your page, the panel *Engagements by status*, the bar **Active**.
- **Action:** click the bar.
- **You should see:** a pop-up titled *Engagements by status — Active*, reading *7 records; none are within your access*.
- **If not:** stop and tell the trainer the heading.
- **What it does:** the figure counts the whole chapter, but the list is read with your own CRM access, and the Analytics author's reads no engagements. A member of the full-list team you named in step 7.4 sees all seven.

### 8.3 Close the pop-up

- **Where:** the pop-up.
- **Action:** click **Close**.
- **You should see:** your page again.
- **If not:** press Escape.
- **What it does:** returns to the page.

**Checkpoint:** type the heading under the pop-up's title in step 8.2.

## 9. A chart from the Analytics agent, onto your page

### 9.1 Ask the agent

- **Where:** Analytics, the top row.
- **Action:** click **Ask the Analytics agent**, paste the text below in *Describe the chart you want*, then click **Send**.

```
Engagements by status as a pie
```

- **You should see:** the agent's answer. Where the chart would be: *Your own CRM access does not read Client Engagements records, so this chart cannot be computed for you here. Saved to a dashboard page, it is computed with the organisation-wide figures.* Under it, **Save to library** and **Add to a page**.
- **If not:** stop and tell the trainer the agent's words.
- **What it does:** the agent's charts use your own access; a page uses the organisation's.

### 9.2 Add it to your page

- **Where:** the agent pane.
- **Action:** click **Add to a page**, choose your *Chapter activity* page in *Dashboard page*, then click **Add to the page**.
- **You should see:** a notice: *Added to the page. Open the page to see it.*
- **If not:** stop and tell the trainer the message.
- **What it does:** saves the chart to the library and places it at the end of your page.

### 9.3 See it on your page

- **Where:** the agent pane, then Analytics.
- **Action:** click **Close** on the pane, then **Refresh**.
- **You should see:** a sixth panel at the bottom of your page, a pie of the engagements by status, with the whole chapter's figures.
- **If not:** stop and tell the trainer.
- **What it does:** the same chart, computed with the organisation's figures.

### 9.4 Look at the suggestions

- **Where:** Analytics, the top row.
- **Action:** click **Manage**, then the **Suggestions** tab.
- **You should see:** the charts viewers have asked an author to add, or *No suggestions*.
- **If not:** stop and tell the trainer.
- **What it does:** a viewer cannot save to a shared page; they send the chart here, and an author opens it in the metric builder or dismisses it.

### 9.5 Close the private window

- **Where:** the private window.
- **Action:** press Ctrl+Shift+W.
- **You should see:** the private window is gone.
- **If not:** close it from its corner.
- **What it does:** ends the author's sign-in. Your metrics and page stay on the training system.

**Checkpoint:** type the number of panels your page shows after step 9.3.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-10-26 03:55 | Claude (Claude Code) | The setup for the trainer and the administrator moved out of Before you start into a folded For the trainer section (UI-STANDARDS.md UI-27). No step changed. |
| 0.1 | 12-09-26 05:05 | Claude (Claude Code) | First draft (Doug's choice B, 12-09-26: one course for viewers, one for authors). Not yet run by a test user. |
