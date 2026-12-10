# Analytics — reading the dashboards

Last Updated: 12-10-26 03:55 · Revision 0.2 — see change log at the end.

A hands-on tour of the Analytics page for anyone who reads the chapter's figures: choosing a fiscal period, comparing with an earlier one, reading a baseline, opening and downloading the records behind a figure, narrowing a page with its filters, and asking the Analytics agent for a chart. It runs on the Business Mentors Association's training system, signed in as a mentor, and takes about 25 minutes. Every screen is explained in *Analytics — User Guide*, section 9.

**Status.** Draft, not yet run end to end by a test user.

Every value to type is in its own box. Copy it and paste it rather than typing.

## For the trainer

**Once, by an administrator** (in **System Settings** on the training system, the Settings tab), check that **Analytics upgrade**, **Analytics agent** and **Training courses** read On, that **Fiscal year first month** reads July, that **Analytics — view** includes Mentor Team, and that **Training sign-ins** holds an entry for the role *Mentor*.

**Once, by the trainer:** the dashboard page *Chapter activity TC* exists. The trainer makes it by taking the course *Analytics — building metrics and pages* with the initials TC. This course reads that page.

## Before you start

**Each test user needs:**

- Chrome, with private windows allowed.
- **Keep this course page in a normal window, and do every exercise in a private window.** A browser holds one sign-in per site in its normal windows and another in its private windows. The training system is the same site as this course, so signing in to an exercise in the window that holds the course would sign the course out of your name.
- The **Mentor** training sign-in (Joe Mentor): {{signin:Mentor}}
- About 25 minutes. Nothing you do here changes the chapter's figures.

**What to expect from the figures.** The training system's records were all made in November 2026, so every period before October 2026 shows nothing. A figure on a page counts the whole chapter; the records behind it are listed only as far as Joe Mentor's own access reaches.

## 1. Open the dashboard

### 1.1 Open the training system

- **Where:** Chrome, a new private window (Ctrl+Shift+N), the address bar.
- **Action:** paste the address below and press Enter.

```
{{training_url}}/
```

- **You should see:** the sign-in box.
- **If not:** if a home page opens without asking, stop and tell the trainer whose name its header bar shows.
- **What it does:** starts a fresh sign-in, apart from this course's window.

### 1.2 Sign in as the mentor

- **Where:** the private window, the sign-in box.
- **Action:** type the **Mentor** login's username and password from *Before you start*, then click **Sign in**.
- **You should see:** the home page, its header bar naming Joe Mentor.
- **If not:** stop and tell the trainer the message under the password box.
- **What it does:** you read Analytics as an ordinary mentor reads it.

### 1.3 Open the training page

- **Where:** the private window, the address bar.
- **Action:** paste the address below and press Enter.

```
{{training_url}}/analytics/?page=chapter_activity_tc
```

- **You should see:** the page *Analytics* with the tab **Chapter activity TC** chosen; across the top *Time range*, *Compare with*, **Refresh** and **Ask the Analytics agent**; under them a grey bar with the lists *Mentor* and *Industry*; then the panels *Sessions per month*, *Sessions running total*, *Share active*, *Engagement funnel* and *Engagements by status*.
- **If not:** if the tab is missing, the trainer has not made the page yet: stop and tell the trainer.
- **What it does:** opens the page the rest of the course reads.

**Checkpoint:** type the name the header bar shows next to *Signed in as*.

## 2. Choose a period

### 2.1 Read the fiscal periods

- **Where:** the private window, Analytics, the *Time range* list.
- **Action:** click the list and read it, then press Escape.
- **You should see:** three groups. *Fiscal quarters*: This quarter (Q2 FY2027), Last quarter (Q1 FY2027) and the quarters before it. *Fiscal years*: Fiscal year to date (FY2027), Last fiscal year (FY2026) and the years before it. *Rolling*: Last 7 days to All time, then Custom range….
- **If not:** if the list holds only Last 7 days, This quarter, Year to date and the like, the analytics upgrade is off: stop and tell the trainer.
- **What it does:** the chapter's fiscal year starts in July and is named by the year it ends in, so December 2026 falls in Q2 FY2027.

### 2.2 Look at last quarter

- **Where:** the *Time range* list.
- **Action:** choose **Last quarter (Q1 FY2027)**.
- **You should see:** *Sessions per month* shows Jul 2026, Aug 2026 and Sep 2026, all at 0.
- **If not:** stop and tell the trainer what the panel shows.
- **What it does:** a completed quarter, July to September; the training records were all made later.

### 2.3 Choose a calendar month

- **Where:** the *Time range* list.
- **Action:** choose **Custom range…**. In *From* type 11/01/2026, in *To* type 11/30/2026, then click **Apply**.
- **You should see:** *Sessions per month* shows one point, Nov 2026, with the number of sessions held that month.
- **If not:** stop and tell the trainer.
- **What it does:** any calendar period is reachable through a custom range; both days are included.

### 2.4 Back to this quarter

- **Where:** the *Time range* list.
- **Action:** choose **This quarter (Q2 FY2027)**.
- **You should see:** *Sessions per month* shows Oct 2026, Nov 2026 and Dec 2026.
- **If not:** stop and tell the trainer.
- **What it does:** returns to the page's own default.

**Checkpoint:** type the number *Sessions per month* shows for Nov 2026.

## 3. Compare with an earlier period

### 3.1 Read the comparison

- **Where:** Analytics, the panel *Sessions per month*, the lines under the chart.
- **Action:** read them.
- **You should see:** a line starting *Previous period:* with the earlier figure and the change, such as *Previous period: 0 ▲ 85*, and under it two date spans: this quarter so far against the same number of days of the quarter before.
- **If not:** if *Compare with* reads Nothing, choose **Previous period** in it.
- **What it does:** a period not yet over is compared day for day, never with the whole of a finished one.

### 3.2 See the earlier period's whole total

- **Where:** the line starting *Previous period:*.
- **Action:** rest the mouse on it for two seconds.
- **You should see:** a tip naming both spans and *The whole earlier period (Jul 1, 2026 to Sep 30, 2026): 0*.
- **If not:** stop and tell the trainer.
- **What it does:** shows what the earlier period came to in full.

### 3.3 Compare with last year

- **Where:** Analytics, the *Compare with* list.
- **Action:** choose **Same period last year**.
- **You should see:** the line now starts *Same period last year:*, against October to December 2025.
- **If not:** stop and tell the trainer.
- **What it does:** the same days a year earlier; the page's own choice returns when you reopen it.

### 3.4 A figure with no comparison

- **Where:** the panel *Share active*, the words *No comparison*.
- **Action:** rest the mouse on them for two seconds.
- **You should see:** *This figure does not follow the date range, so it has no earlier period to compare with.*
- **If not:** stop and tell the trainer.
- **What it does:** a figure counting how things stand now has no earlier period.

**Checkpoint:** type the words the line under *Sessions per month* starts with.

## 4. Read a baseline

### 4.1 Read the baseline pill

- **Where:** the panel *Sessions per month*, the coloured pill under the chart.
- **Action:** read it.
- **You should see:** a pill such as *85 · baseline 91 · 7% below*, red because higher is better and the figure is below; on the chart, a dashed gold line.
- **If not:** if there is no pill, stop and tell the trainer.
- **What it does:** the author set a yearly figure and a quarter figure; for the days so far, the quarter figure is spread over them.

### 4.2 See how it was worked out

- **Where:** the pill.
- **Action:** rest the mouse on it for two seconds.
- **You should see:** *Higher is better. The baseline is the yearly figure spread over the days of the range.*
- **If not:** stop and tell the trainer.
- **What it does:** says which side is good and how the figure was set.

**Checkpoint:** type the words on the pill.

## 5. The records behind a figure

### 5.1 Open the records behind a bar

- **Where:** the panel *Engagements by status*, the bar **Active**.
- **Action:** click the bar.
- **You should see:** a pop-up titled *Engagements by status — Active*. Under the title, *7 records;* followed by how many are within your access; under it the engagements Joe Mentor's access reads, with the CRM's own columns.
- **If not:** stop and tell the trainer the heading.
- **What it does:** the figure counts the whole chapter; the list shows only what your own access reads, and says how many lie outside it.

### 5.2 Download the list

- **Where:** the pop-up, **Other actions ▾**.
- **Action:** click **Other actions ▾**, then **Export to Excel**, then open the file that downloads.
- **You should see:** a workbook whose *Records* sheet holds the rows the pop-up listed, its header row bold and frozen, and an *About* sheet saying what it holds.
- **If not:** stop and tell the trainer.
- **What it does:** a download holds only the records you could see.

### 5.3 Close the pop-up

- **Where:** the pop-up.
- **Action:** click **Close**.
- **You should see:** the page again.
- **If not:** press Escape.
- **What it does:** returns to the page.

**Checkpoint:** type the heading under the pop-up's title from step 5.1.

## 6. Narrow the page with its filters

### 6.1 Choose a mentor

- **Where:** the grey bar at the top, the list *Mentor*.
- **Action:** choose **Joe Mentor**.
- **You should see:** the panels redraw; *Sessions per month* now counts Joe Mentor's sessions only, and its baseline pill is replaced by *The baseline is hidden while a filter is set: it was set for the whole.*
- **If not:** stop and tell the trainer.
- **What it does:** the filter narrows every panel it can reach, sessions through their engagement.

### 6.2 Keep the filtered view

- **Where:** the private window, the address bar.
- **Action:** read the address.
- **You should see:** it ends with `f.mentor=` followed by an id: the filter rides the address, so the view can be bookmarked or sent.
- **If not:** stop and tell the trainer.
- **What it does:** someone opening that address sees the same filtered page.

### 6.3 Clear the filters

- **Where:** the grey bar.
- **Action:** click **Clear filters**.
- **You should see:** *Mentor* and *Industry* read All, and the baseline pill is back.
- **If not:** stop and tell the trainer.
- **What it does:** the whole chapter again.

**Checkpoint:** type the number *Sessions per month* showed for Nov 2026 while Joe Mentor was chosen.

## 7. Ask the Analytics agent

### 7.1 Open the agent

- **Where:** Analytics, the top row.
- **Action:** click **Ask the Analytics agent**.
- **You should see:** a pane on the right titled *Analytics agent*, with *Charts here are computed with your own CRM access.*
- **If not:** if the pane says the agent is unavailable, stop and tell the trainer its words.
- **What it does:** the agent drafts a chart from your words.

### 7.2 Ask for a chart

- **Where:** the agent pane, the box *Describe the chart you want*.
- **Action:** paste the text below, then click **Send**.

```
Sessions per month this fiscal year, as a line
```

- **You should see:** within about a minute, the agent's answer and a chart under it, *computed with your own CRM access*.
- **If not:** stop and tell the trainer the agent's words.
- **What it does:** the chart counts what your own access reads, so it may show fewer than the page beside it.

### 7.3 Refine it

- **Where:** the agent pane, the box *Describe the chart you want*.
- **Action:** paste the text below, then click **Send**.

```
Make it a running total
```

- **You should see:** a new answer, and the chart climbing from left to right.
- **If not:** stop and tell the trainer.
- **What it does:** a conversation refines the same chart.

### 7.4 Delete the conversation

- **Where:** the agent pane, **Other actions ▾** next to *Close* at the top.
- **Action:** click **Other actions ▾**, then **Delete this conversation**, then **Delete** in the pop-up.
- **You should see:** the pane starts a new conversation.
- **If not:** stop and tell the trainer.
- **What it does:** keeps the training system tidy. A conversation you keep is deleted 30 days after its last message anyway.

### 7.5 Close the private window

- **Where:** the private window.
- **Action:** press Ctrl+Shift+W.
- **You should see:** the private window is gone.
- **If not:** close it from its corner.
- **What it does:** ends Joe Mentor's sign-in.

**Checkpoint:** type, in a few words, what the agent's first answer said its chart shows.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-10-26 03:55 | Claude (Claude Code) | The setup for the trainer and the administrator moved out of Before you start into a folded For the trainer section (UI-STANDARDS.md UI-27). No step changed. |
| 0.1 | 12-09-26 05:05 | Claude (Claude Code) | First draft (Doug's choice B, 12-09-26: one course for viewers, one for authors). Not yet run by a test user. |
