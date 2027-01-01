# CLAUDE.md — the portal and the home page (`portal/`)

Last Updated: 01-01-27 12:58 · Revision 0.13 — change log at the end.

Loaded when a session works in this folder. The root `CLAUDE.md` keeps the rules other packages rely on; `UI-STANDARDS.md` keeps every user interface rule. This page is the new home page's detail; sign-in and the team gates stay in the root file.

## The new home page

- **The new home page** (`HOME_V2`, off by default; plan
  `prds/home-page-plan.md`): a second view inside `portal/frontend/index.html`
  drawn by `home.js`, which moves the events rail and the analytics panel in
  by element id. Its look is `frontend/shared/panel.css`, the shared panel
  standard for every screen reworked after it. **The header and the panels
  are ruled in `UI-STANDARDS.md` UI-30 and UI-38** (v0.469.0): one row of
  applications with text drop-downs (Marketing ▾ with Analytics, System
  Admin ▾, Public pages ▾, Directories ▾), no Applications button (one
  Applications ▾ below 720 px), *Log an activity* in the member's menu as
  the one way to the Ambassador activity page, and one Options ▾ per panel;
  a hidden panel is shown again in My Settings. **My clients reads
  `GET /api/portal/home/mentoring`**, which calls Client Management's own
  `sessions.service.list_records` as the member — never a second way to
  find a mentor's engagements; it is read again (`?fresh=1`, past the
  20-second shared read) each time the member comes back to the tab, and
  drawn again only when it differs (#169). **My Events (was Today) reads `GET
  /api/portal/home/myevents`** (`portal/myevents.py`): seven days of the
  member's sessions, from that same list, and the chapter events they are
  registered for, from the events rail's own read. **Reminders reads `GET
  /api/portal/home/needs`**: its rules are `portal/needs.py` (*Where
  you're needed* is its kind `calls`), it shares the engagement read for
  20 seconds per sign-in, and its staff rows are the attention counts
  (`_attention_items`). **My Analytics (was At the chapter) reads `GET
  /api/portal/home/mine`** (`analytics/home.py`): the Analytics dashboard
  location *My home page*, the member's own figures run live as the
  member; no panel for a member typed Member or with no mentor profile.
  **Chapter Analytics** is the Analytics engine's home page, shown to every
  signed-in member; a member who cannot open Analytics gets no list of
  records, no ranking (it names people; `analytics/named.py`, #133),
  drill-down, download or refresh. Where Analytics is off,
  `portal/chapter.py` (`GET /api/portal/home/chapter`) stays as the
  fallback. **The header bar is
  sticky and sits in `<body>` beside the view** (v0.352.0), so the footer
  cannot push it off. **Chapter News** (`CHAPTER_NEWS`, phase 5; package
  `news/`): opening a Normal or Pinned item counts as reading it and leaves it
  on the page until dismissed; an item to confirm is read only by *I have
  read this* (plan § 6.3, #172). An opening is recorded only where the CRM's
  receipt offers `Opened` (`news.service.records_opening`). An item still on
  the page has its button in Past news too; who sees an item is `news/rules.py` alone — never re-filter
  news elsewhere; everything runs under the org-wide key (members' receipts
  and publishers' items alike, the publisher gate is
  `NEWS_PUBLISH_ALLOWED_TEAMS`); the member's renderer
  `frontend/shared/news.js` also draws the publisher's preview. The panel is
  dark until a chapter's CRM has the record types.

## The look of a Reminders row (#166)

Ruled in `UI-STANDARDS.md` UI-19; drawing `prds/166-reminders-look/drawing-0.4.html`. It is the same with `HOME_REMINDER_RULES` on or off; off, most rows have no ×.

- **One list, one column,** every kind in it, in the server's order. Never a second list for a kind.
- **`home.js` `dismissButton(name)` is the one drawing of the ×.** Chapter News takes it through `CBMNews.item`'s `dismissButton` option; the publishers' preview passes none and keeps the word. Style: `.home2__dismiss` in `home.css`, never `home2__rowact`, whose forced values would undo it.
- **The area that answers a press is the ×'s `::after`,** 40 pixels in a row of at least 42 with a gap of 12. A lower row or a smaller gap makes it cover a neighbour.
- **A new limited kind needs its words in `NEED_MORE_WORDS`,** singular and plural.
- **An Overdue or Notes row names the session by its date** (`needs._held`), never by its title. The year shows when it is not this year; an Overdue row also shows it once the session is more than `OVERDUE_YEAR_DAYS` (90) days old (#167), so a wrong year is easy to see.

## Reminders by rules (`HOME_REMINDER_RULES`, #164)

Plan and rulings: `prds/164-dismiss-reminders-plan.md`. Off, Reminders are as before; on, the No-contact threshold and the Overdue sessions reminder are not read.

- **`portal/reminder_rules.py` is the one place** for which types show, their days, the contact rules and the cadence in days. Read it through `current(settings)`. Administrators change them on System Settings' Reminders tab (`setup/CLAUDE.md`).
- **A rule in `portal/needs.py` gives its row a `key`** that names exactly what a dismissal covers. Change a key's form and everything dismissed under it returns, so never do. A contact rule's `id` is in the key, never its figures.
- **`POST /api/portal/home/reminders/dismiss` takes every dismissal** and passes it to the store that owns it: `portal/reminder_store.py`, or the feedback, reporting or courses store. A new kind joins `_OWN_REMINDERS`.
- **A staff queue** keeps the ids that were waiting. A new queue in `_attention_items` needs its `queue` name and its read in `_queue_ids`, with the same conditions as its count.
- **Partner contact and Funder contact** are read by `portal/managed_contacts.py`, one path for both, off until an administrator switches them on. Whose a record is comes from `sessions.service.managed_by_me` (the *My partners* rule); the records are read as the member, so a row is only for one they may open. *Count partner and funder contact reminders* (System Settings, Operations) says beforehand how many rows each manager would get.
- **What cannot be read is shown**, never hidden.
- Local copy: `scripts/dev/home_page_preview.py`, `&rules=1`.

## The Reminders of an email template's review (#179)

Kinds `review` and `reviewed`, for the members who may approve and for a draft's authors, and `wording`, for new shared wording of a template the chapter has its own version of. Which they are is `comms/template_reminders.py` alone, the central system's among them (kept by its check-in, so the home page never asks the central system); `needs.template_items` words the rows. A key names the one sending or decision, so a draft sent again is a new Reminder. The types are on the Reminders tab only while `TEMPLATE_REVIEW` or `TEMPLATES_FROM_CENTRAL` is on (`reminder_rules._offered`).

## The Calendar Reminder (`CALENDAR_REMINDERS`, #178)

Plan and rulings CW1 to CW5: `prds/178-calendar-meetings-without-a-session-plan.md`. A coming meeting in the member's own Google Calendar with one of their clients, partners or funders, and no session.

- **`portal/calendar_meetings.py` holds the matching rules, the words (`BY_GUEST`, `BY_TITLE`) and the read.** Its address is `GET /api/portal/home/needs/calendar`, never part of `home_needs`, so Reminders never waits for Google. 404 unless `sessions.service.calendar_tie_on`.
- **Privacy.** The member's choice (`calendar.reminders`) is read first; off, unreadable or no database means the calendar is not opened. An entry that matches nobody is never stored, logged or named to the CRM: an address of a request reaches a log, so no guest's address, title or unmatched id goes into a CRM query. Log counts only, and of a failure only its type. A dismissal stores the series id and logs the word "calendar".
- **Kept at most ten minutes in this process, and only what matched.** Each read still asks the sessions again, so a row goes as soon as its session is saved. An answer with something unread is not kept.
- **A row opens the tied form** (`sessions/CLAUDE.md`, `fromCalendar`). Never offer a row that may already have a session: where the sessions cannot be read, there are no rows.
- **On the page** `placeCalendar` in `home.js` puts the rows after the kinds the answer names in `after`, and reads them again when the member comes back to the tab.
- Local copy of the whole path: `scripts/dev/calendar_reminders_preview.py`, page `/start`.

## The terms at sign-in (`TERMS_AT_SIGN_IN`, #177)

Plan and rulings: `prds/177-terms-at-first-sign-in-plan.md`. Off by default, read per request; off, everyone goes through at once.

- **`core/terms.py` is the one rule**: who has accepted (`standing`), when it is asked (`at_sign_in`, `at_refresh`), what accepting writes (`accept`). No screen decides it again.
- **A new public address joins `terms.LET_THROUGH`**, the one list of what is never refused to a person who owes the terms. `tests/test_terms_routes.py` asks every route the application has, and fails on an address nobody has placed.
- **A fault lets the person in** (the CRM failing or slow, no field, no provisioning account, the chapter's documents not set), and it is asked again when membership is next re-read. Never turn one into a refusal.
- **Only the person's own press accepts.** No script, job or screen does it for anyone.
- The page is `frontend/shared/terms.js`, loaded by `busy.js` when a staff answer carries `X-CBM-Terms: required`; its two requests are `portal/terms_router.py`. Local copy: `scripts/dev/terms_at_sign_in_preview.py`.

## Tabs, links and the older home page (moved from the root `CLAUDE.md`, 12-18-26)

- The home page opens each application in a **stable named browser tab**, so
  re-clicking reuses the tab. **Home** (`header.js` `goHome`) closes the
  application's tab only when another tab is showing the home page; a tab's
  name alone does not say so, because it stays when the tab moves on (#172).
  Also there: a Documentation link
  (`DOCS_SITE_URL` → docs.clevelandbusinessmentors.org) and the birthday
  overlay; the older home page (`HOME_V2` off) keeps its tiles, attention
  badges and one analytics panel.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.13 | 01-01-27 12:58 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | New section *The terms at sign-in* (#177, task 3). |
| 0.12 | 01-01-27 12:34 | Claude (Claude Code, helper 179-review-email-templates) | New section *The Reminders of an email template's review* (#179, task 3). |
| 0.11 | 01-01-27 12:10 | Claude (Claude Code, helper 178) | New section *The Calendar Reminder* (#178, task 3). |
| 0.10 | 12-27-26 15:05 | Claude (Claude Code, coordinator) | My clients is read again when the member comes back to the page (#169, report 17B69304). |
| 0.9 | 12-24-26 11:11 | Claude (Claude Code, helper 172-news-read) | Opening a Chapter News item counts as reading it (Doug, 12-24-26, #172). |
| 0.8 | 12-24-26 10:26 | Claude (Claude Code, helper 172-cleveland-reports) | Home never closes a tab with no home page to go to; an unread item is cleared from Past news too (#172). |
| 0.7 | 12-23-26 01:55 | Claude (Claude Code, helper 167-past-session-dates) | An Overdue row's year after 90 days (#167). |
| 0.6 | 12-23-26 01:38 | Claude (Claude Code, helper 166-reminders-look) | New section *The look of a Reminders row* (#166). |
| 0.5 | 12-23-26 00:25 | Claude (Claude Code, helper 164-home) | *Reminders by rules*: partners and funders (#164, task 5). |
| 0.4 | 12-23-26 00:12 | Claude (Claude Code, helper 164-home) | New section *Reminders by rules* (#164, task 3). |
| 0.3 | 12-18-26 18:27 | Claude (Claude Code) | Chapter Analytics: no ranking for a member outside the Analytics team (Doug's ruling 12-18-26, #133). |
| 0.2 | 12-18-26 01:15 | Claude (Claude Code, helper 133) | Section *Tabs, links and the older home page* moved word for word from the root `CLAUDE.md`. Doug's brief for topic 133 (12-18-26): the root file was 81,496 characters, over its 80,000 limit. |
| 0.1 | 12-15-26 00:37 | Claude (Claude Code) | Moved verbatim from the root `CLAUDE.md` (open item 133, Doug's choice of option A, 12-15-26), which had passed its limit of 80,000 characters. |
