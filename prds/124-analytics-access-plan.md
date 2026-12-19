# 124 · Figures two teams can no longer see — plan

Last Updated: 12-19-26 10:37 · Revision 1.0 — change log at the end.

## The problem, in Doug's words

Doug's ruling of 12-13-26, option C, built in v0.469.0: Analytics is opened only by the Analytics team and CRM administrators. Two teams lost figures they used to read there. On 12-18-26: "124: yes, let's discuss where the lost figures are shown."

## The facts

1. The Feedback system page (`analytics/feedback.py`, `register_page key="feedback"`) holds eight panels: Responses received, Net promoter score, three average-by-month lines (mentoring, event, evaluation), By mentor (visible to Mentor Administration Team and Analytics team), By event (visible to Marketing Admin Team and Analytics team), Open follow-ups. **Verified:** read in the code, origin/main b60984e3, 12-19-26.
2. The Ambassador Program system page (`analytics/ambassador.py`, key `ambassador`) holds eight panels: Active ambassadors, Activities reported, Open follow-ups, Contacts awaiting review, Active ambassadors by month, Activities by type, Referrals made and applied, Contacts with known records. **Verified:** same read.
3. What the teams kept after the ruling: the Feedback tabs (Client Management, Mentor Administration, Event Administration), follow-up alert emails, the home page *Feedback to follow up* Reminders row, and two staff-only panels on Mentor Administration's Analytics tab for one mentor. The Ambassador program team kept the review list at `/ambassador/review/`, gated by `AMBASSADOR_REVIEW_TEAMS`. **Verified:** `feedback/CLAUDE.md` and `ambassador/CLAUDE.md`, 12-19-26.
4. "Submission Admin" in item 124 means the Marketing Admin Team, the team that reads event feedback. **Verified:** the By event panel's visibility and `feedback/CLAUDE.md` decision 4.
5. Topic 133, decided 12-18-26: named rankings outside Analytics are shown only to the Analytics team and administrators. The By mentor and By event tables name mentors and events. **Inferred, not checked:** whether ruling 133 counts those two tables as rankings.
7. Analytics panels are already drawn outside the application under rules of their own, not the Analytics view team: `GET /api/analytics/portal` (the home page's Chapter Analytics, every signed-in member, ruling R4) and `GET /api/analytics/record/{entity}/{id}` (record tabs, gated by the record's own ACL plus each panel's visibility). Hosts that already load the chart scripts: the portal, Mentor Administration, Client Management, the directory record page, Marketing Management, Server Administration. Drill-down and export are `POST /drill`, `/export/panel`, `/export/drill`. **Verified:** `analytics/router.py` and a search for `charts.js`, 12-19-26. Not hosts today: Submission Admin (`/ops`) and the ambassador review page.
9. Ruling 133 as built (`analytics/named.py`, v0.503.5 and v0.503.8) withholds only **builder** metrics: a `rank` measure, or a `group_by` on a field that can name. The Feedback and Ambassador pages' tables are code metrics (`@metric` in `analytics/feedback.py` and `analytics/ambassador.py`), so `named.withheld` returns false for them: today their names would reach anyone the page is shown to. **Verified:** `named.names_people` read 12-19-26. Tables that name: Feedback *By mentor* (mentors ranked with score), *By event* (events), *Open follow-ups* (the person who answered); The Ambassador page's two tables name no one: *Referrals made and applied* groups by kind of referral, *Contacts with known records* by Partners, Funders, Clients. **Verified:** `analytics/ambassador.py` read 12-19-26.
10. None of the three host screens has top-level tabs: Mentor Administration, Submission Admin and Ambassador Review are each a list with a record detail. UI-18 allows one pop-up at a time, and an Analytics drill-down opens a pop-up. **Verified:** each `index.html` and `UI-STANDARDS.md` 0.50 read 12-19-26.
11. Two training courses list Analytics among their applications and send a sign-in there: `training/evaluation-staff-course/course.yaml` (`applications: [assignments, mentorsessions, mentoradmin, analytics]`, step 8.3, the Feedback page) and `training/ambassador-course/course.yaml` (`applications: [ambassador, analytics]`, steps 4.5 and 4.6, the Ambassador Program page; teams Mentor Team and Marketing Admin Team). **Verified:** both files read 12-19-26.
12. The Association's *Analytics — view* was widened to "Analytics Admin Team, Mentor Team" for the analytics upgrade's stop 3 (OPEN-ITEMS #124). Stop 3 passed 12-09-26 (OPEN-ITEMS #112). **Verified:** both items read 12-19-26. While the setting stays, every Mentor Team member at the Association can open Analytics, so a live check of the hosted pages there as a Mentor Team member proves nothing about the 12-13-26 gate. **Inferred** from the setting's meaning, not tried.
13. `analytics/named.py` counts a record's name as naming, not only a person's: a ranking always names records, and a breakdown by a link names. **Verified:** read 12-19-26. So under AA3's second half, Feedback *By event* (events) and *Open follow-ups* (responses, with the person who answered) would be withheld from the Marketing Admin Team and the Mentor Administration Team unless a rule lets them through.
8. The repository's `CLAUDE.md` records with ruling C: "never add another way in for one page". **Verified:** read 12-19-26.
6. The Association's *Analytics — view* reads "Analytics Admin Team, Mentor Team" (read 12-13-26 21:53). Other systems not read. **From OPEN-ITEMS #124, not re-checked.**

## Options

Each question's options, with benefit and weakness, are recorded with its ruling below; the options not taken are named in each ruling.

## Rulings

- **AA1 (12-19-26).** The teams need the overview figures back. Doug: "They need the figures back." Chosen over "the per-record tools are enough" and "it differs by team".
- **AA2 (12-19-26).** The whole system page is drawn inside each team's own screen by the same engine: Feedback in Mentor Administration and in Submission Admin, Ambassador Program in the ambassador review page. Doug: "a". Chosen over a fixed set of figures per screen (a second definition that drifts, no trends) and membership of the Analytics team (undoes the 12-13-26 ruling for those people).
- **AA3 (12-19-26).** On the Feedback page hosted in Mentor Administration, the Mentor Administration Team sees the *By mentor* table, an exception to ruling 133 stated as one rule: "a ranking of mentors is shown to the team that administers mentors." Doug: "a". Chosen over withholding it (ruling 133 unchanged) and an unnamed spread of scores. With it, the tables written in code obey ruling 133 the way builder metrics do, so the exception is the only way a code table's names reach a team outside Analytics.
- **AA4 (12-19-26).** Each hosted page is a page of its own inside the host application: a **Feedback figures** button on Mentor Administration's and Submission Admin's list toolbars, **Program figures** on Ambassador Review's, each opening in the same tab with "← Back to …" (UI-30). Doug: "a". Chosen over a large pop-up (a drill-down would be a second pop-up, against UI-18) and panels above the list (against UI-22 and UI-37, and slower).
- **AA5 (12-19-26).** The evaluation course's step 8.3 and the ambassador course's steps 4.5 and 4.6 are rewritten to open **Feedback figures** in Mentor Administration and **Program figures** in Ambassador Review, in the task that builds those pages; Analytics comes off both courses' `applications`. Until release the tester skips the three steps. Doug: "a". Chosen over putting the training sign-ins on the Analytics team at the Association (teaches a removed path, a live change) and doing both in turn (two live changes). Decided with it, announced: `ambassador-program.md` and `ambassador-program-overview.md` are rewritten for **Program figures** and republished after Doug reads them.
- **AA6 (12-19-26).** This plan sets *Analytics — view* and *Analytics — author* to the Analytics team only on every system: a helper first reads each system's two settings and its Analytics Admin Team's members, read-only; each change then needs Doug's go, one system at a time, the Association first and before the live check of the hosted pages. Doug: "a". Chosen over the Association only and leaving every setting as it is.
- **AA7 (12-19-26).** AA3 widened into one rule: **a ranking is shown to the team that administers what it ranks, and a list of records waiting for work is not a ranking.** So the Mentor Administration Team sees *By mentor*, the Marketing Admin Team (the team that administers events) sees *By event*, and both see *Open follow-ups*. Every other viewer outside the Analytics team and administrators still has them withheld, as ruling 133 says. Doug: "a". Chosen over keeping the exception to mentors only (*By event* withheld) and withholding both.

## Chosen design

**1. The rule for named tables (AA3, AA7).** A figure written in code declares what its lines name, on its `MetricSpec`: nothing, people or records of a kind (`mentors`, `events`), or a work list. `analytics/named.py` stays the one place that decides who receives it:
- the Analytics team and CRM administrators always;
- a ranking or breakdown that names mentors: also the teams in *Mentor Administration teams* (`MENTOR_ADMIN_ALLOWED_TEAMS`);
- one that names events: also the teams in *Event Administration teams* (`EVENTS_ALLOWED_TEAMS`);
- a work list (Open follow-ups): whoever may see the page it is on, as today;
- anything else that names: nobody else, as ruling 133 has it.
The same declaration is open to builder metrics later; this plan declares only the Feedback page's three tables. The rule applies wherever the figure is drawn: the Analytics application, the home page, a record tab, a hosted page, a drill-down, a download.

**2. The hosted page (AA2).** A declared list of hosts, `analytics/hosts.py`, says which application may show which system page and under which team setting:
- `mentoradmin`: the Feedback page, gated by *Mentor Administration teams*;
- `ops`: the Feedback page, gated by *Submission Admin teams* (`OPS_ALLOWED_TEAMS`);
- `ambassador-review`: the Ambassador Program page, gated by *Ambassador review teams* (`AMBASSADOR_REVIEW_TEAMS`).

New endpoints in `analytics/router.py`: `GET /api/analytics/hosted/{host}/{page}` (with `range` and `compare`, as `/pages/{key}`), `POST /api/analytics/hosted/{host}/{page}/refresh`; and the existing `/drill`, `/export/panel` and `/export/drill` accept a `host` in their body, gated exactly as the hosted page is (`_drill_context`). The page's own switch (`feedback_surveys`, `ambassador_program`), each panel's *Visible to* and rule 1 all still apply, so Submission Admin's copy has no *By mentor* and Mentor Administration's has no *By event*. A host or page not on the list answers 404, in the words of an unknown page. The Analytics view team is never consulted, and nothing about opening `/analytics` changes. Built-in figures compute under the org-wide key as on the Analytics page; the host's team gate is the boundary, as the Analytics team gate is there.

One shared script, `frontend/shared/hosted-page.js` with `hosted-page.css`, draws a hosted page with `charts.js` and `analytics-drill.js`: the date range, Refresh, drill-down in a pop-up, and the panel and drill-down downloads, as the Analytics page offers them.

**3. Where it sits (AA4).** Each host gets a page of its own in the same tab: a **Feedback figures** button on Mentor Administration's roster toolbar and on Submission Admin's queue toolbar, **Program figures** on Ambassador Review's list toolbar, each among the page's own actions (UI-31). The page carries "← Back to Mentors" / "← Back to Submissions" / "← Back to Ambassador Review" and Back returns to the list as it was (UI-30). The header names the application, as on its list.

**4. The switch.** One setting, `HOSTED_FIGURES`, off by default, read per request, in System Settings under Analytics. Off: the endpoints answer 404 and the buttons are left out by design (UI-8's switched-off exception). Off again is the rollback.

**5. The courses and guides (AA5).** The evaluation course's step 8.3 opens **Feedback figures** as the Mentor Administration training sign-in; the ambassador course's steps 4.5 and 4.6 open **Program figures** as Mark Marketing; `analytics` leaves both courses' `applications`. `ambassador-program.md` and `ambassador-program-overview.md` describe **Program figures** and are republished to the docs site after Doug reads them.

**6. The settings on each system (AA6).** *Analytics — view* and *Analytics — author* read "Analytics Admin Team" on every system, set at System Settings, one system at a time with Doug's go, the Association first.

## Deliberately left out

- **Opening Analytics for one page or one team.** Ruled out with ruling C of 12-13-26.
- **Mentors.** They see no figures, as `feedback/CLAUDE.md` decision 8 says; Client Management gains nothing.
- **Event Administration as a host.** Each event's Feedback tab already lists its responses; the Marketing Admin Team reads the cross-event view in Submission Admin. Not asked for.
- **The home page.** Chapter Analytics is unchanged; a Feedback or Ambassador figure an author puts there now follows rule 1.
- **Any other system page as a hosted page.** The host list holds three entries; a fourth is a new topic.
- **Builder metrics declaring what they name.** Rule 1's declaration is open to them; none is declared here.
- **A fixed figures strip and panels above a list.** Ruled out at AA2 and AA4.

## Tasks for the coordinator

1. **Name:** analytics-settings → branch `feat/124-analytics-access-analytics-settings`.
   **What it delivers:** on every system, only the Analytics team and CRM administrators can open Analytics, as ruled on 12-13-26; Doug knows who is on each system's Analytics Admin Team.
   **Touches:** no application code; writes `prds/124-analytics-settings-record.md` only.
   **Depends on:** nothing.
   **Switch:** none; it changes two existing settings. Undo: set each back to the value the record holds.
   **Changes to a chapter's system:** on the Association, Cleveland's production, Boston and Lakeside, each alone: (a) read, read-only, *Analytics — view* and *Analytics — author* at System Settings and the members of the Analytics Admin Team at User Administration; (b) with Doug's go for that system, set both settings to `Analytics Admin Team` at System Settings, as the tester in Doug's Chrome. No script exists for a System Settings value; the page's own verified path is the change. Record file: `prds/124-analytics-settings-record.md` (before and after, time, go).
   **Checks:** after each change, a non-admin Mentor Team sign-in opening `/analytics` is refused with the team named (UI-29); an Analytics Admin Team member still opens it.
   **Stop for Doug:** the read of all four systems before any change, with the names of anyone who loses Analytics; then his go for each system, the Association first. The Association's change must be done before task 4, 5 or 6's live check.

2. **Name:** named-code-tables → `feat/124-analytics-access-named-code-tables`.
   **What it delivers:** the Feedback page's *By mentor*, *By event* and *Open follow-ups* follow ruling 133 as widened by AA3 and AA7, wherever they are drawn.
   **Touches:** `analytics/registry.py` (`MetricSpec` gains the declaration of what its lines name), `analytics/named.py` (the rule of design § 1), `analytics/feedback.py` (the three declarations), `analytics/CLAUDE.md`, `feedback/CLAUDE.md` decision 8, new `tests/test_named_code_tables.py`.
   **Depends on:** nothing.
   **Switch:** none needed: it only withholds, inside a rule already in force (133); the Analytics team and administrators, the only people who open the Feedback page today, see what they saw. Undo: revert the release.
   **Changes to a chapter's system:** none.
   **Checks:** tests: a mentor-naming table reaches the Analytics team, an administrator and *Mentor Administration teams*, and is withheld from the Marketing Admin Team and the Mentor Team; an event-naming table reaches *Event Administration teams* and not the Mentor Administration Team; a work list reaches anyone the page reaches; a code table with no declaration names nothing; a drill-down and a download refuse a withheld panel in the words used for a panel not on the page. Live: as Tester Admin at the Association, the Feedback page in Analytics shows all eight panels.
   **Stop for Doug:** no stop.

3. **Name:** hosted-engine → `feat/124-analytics-access-hosted-engine`.
   **What it delivers:** the server and the shared script that draw a named system page inside a host application under the host's team gate, with date range, Refresh, drill-down and downloads; nothing on screen yet.
   **Touches:** new `analytics/hosts.py`; `analytics/router.py` (the hosted endpoints; `_drill_context` and the two export routes accept `host`); `analytics/service.py` only if `render_page` needs a host argument; `core/config.py` and `core/settings_registry.py` (`HOSTED_FIGURES`); `tests/fixtures/setup_payload_before_integrations.json` (its row, inserted by text edit in registry order); new `frontend/shared/hosted-page.js` and `hosted-page.css`; new `tests/test_hosted_pages.py`; `tests/test_grid_analytics.py` and `tests/test_grid_toolbar.py` if a hosted page's tables need listing there (this task owns any shared list, so tasks 4 to 6 touch none); `analytics/CLAUDE.md`; `SYSTEM-SETTINGS-SETUP.md` for the setting's line.
   **Depends on:** 2.
   **Switch:** `HOSTED_FIGURES`, off. Off again: the endpoints answer 404.
   **Changes to a chapter's system:** none; the switch is turned on in task 4's stop.
   **Checks:** tests: each host serves only its declared page; a member outside the host's team gets 403 naming the team; a member of the host's team who is not in the Analytics team gets the page, and `/analytics` still refuses them; a page whose own switch is off answers 404; an unknown host or page answers 404; *Visible to* and task 2's rule apply (Submission Admin's copy has no *By mentor*, Mentor Administration's no *By event*); drill-down and both exports gated by the host; the switch off gives 404 everywhere; the setup fixture test passes on the full suite.
   **Stop for Doug:** no stop.

4. **Name:** mentoradmin-figures → `feat/124-analytics-access-mentoradmin-figures`.
   **What it delivers:** the Mentor Administration Team opens **Feedback figures** from the roster and reads the Feedback page there, *By mentor* included, *By event* left out.
   **Touches:** `mentoradmin/frontend/index.html`, `mentoradmin/frontend/app.js`, new `mentoradmin/frontend/figures.html`, `mentoradmin/CLAUDE.md`, new `tests/test_hosted_mentoradmin.py`.
   **Depends on:** 3; task 1's Association change before the live check.
   **Switch:** `HOSTED_FIGURES`; with it off the button is not on the toolbar.
   **Changes to a chapter's system:** turn `HOSTED_FIGURES` on at the Association's System Settings, with Doug's go.
   **Checks:** tests: the button is declared among the toolbar's page actions; the page loads `busy.js`, `textsize.js`, the shared header, `charts.js`, `analytics-drill.js` and `hosted-page.js`; Back names the roster. Live at the Association as the Mentor Administration training sign-in (non-admin): the button, the page with seven panels, a drill-down pop-up, a download, the date range, Back to the roster as it was; `/analytics` refused.
   **Stop for Doug:** he reviews the page at the Association as that sign-in before task 5 and 6's pages are reviewed; one look, then the other two follow it.

5. **Name:** ops-figures → `feat/124-analytics-access-ops-figures`.
   **What it delivers:** the Marketing Admin Team opens **Feedback figures** from Submission Admin's queue, *By event* included, *By mentor* left out.
   **Touches:** `ops/frontend/index.html`, `ops/frontend/app.js`, new `ops/frontend/figures.html`, `ops/CLAUDE.md`, new `tests/test_hosted_ops.py`.
   **Depends on:** 3. May be built side by side with 4 and 6.
   **Switch:** `HOSTED_FIGURES`.
   **Changes to a chapter's system:** none beyond task 4's.
   **Checks:** tests as task 4, for the queue. Live at the Association as Mark Marketing: the button on the queue's toolbar, seven panels with *By event*, a drill-down, a download, Back to the queue as filtered.
   **Stop for Doug:** with task 6, one review at the Association after task 4's is passed.

6. **Name:** ambassador-figures → `feat/124-analytics-access-ambassador-figures`.
   **What it delivers:** the program's review team opens **Program figures** from Ambassador Review and reads the Ambassador Program page's eight panels there.
   **Touches:** `ambassador/frontend/review/index.html`, `ambassador/frontend/review/review.js`, new `ambassador/frontend/review/figures.html`, `ambassador/CLAUDE.md`, new `tests/test_hosted_ambassador.py`.
   **Depends on:** 3. May be built side by side with 4 and 5.
   **Switch:** `HOSTED_FIGURES`.
   **Changes to a chapter's system:** none beyond task 4's.
   **Checks:** tests as task 4, for the review list. Live at the Association as Mark Marketing: the button, eight panels, a drill-down, a download, Back to the review list.
   **Stop for Doug:** with task 5.

7. **Name:** courses-and-guides → `docs/124-analytics-access-courses-and-guides`.
   **What it delivers:** the evaluation and ambassador courses teach the new pages and run end to end; the two ambassador guides match the docs site again.
   **Touches:** `training/evaluation-staff-course/course.yaml`, `training/evaluation-staff-course/evaluation-demo.md`, `training/ambassador-course/course.yaml`, `training/ambassador-course/ambassador-demo.md`, `ambassador-program.md`, `ambassador-program-overview.md`, and any other guide a search finds sending these teams to Analytics' Feedback or Ambassador Program page (the helper lists them first).
   **Depends on:** 4 and 6 released.
   **Switch:** none; the courses describe pages behind `HOSTED_FIGURES`, which is on at the Association by then.
   **Changes to a chapter's system:** none; publishing the two guides to the docs site (`scripts/publish_docs.py --publish`) is an outward publish, done only after Doug reads them.
   **Checks:** the course tests for both courses; `scripts/publish_docs.py` reports no drift after publishing; the tester runs step 8.3 and steps 4.5 and 4.6 at the Association with the course's own sign-ins.
   **Stop for Doug:** he reads the two guides before they are published.

Turning `HOSTED_FIGURES` on at Cleveland's production and the chapters is not a task here: it follows the release train and Doug's go for each system, as every switch does.

**Check against the list.** Every ruling is carried: AA1 and AA2 by tasks 3 to 6; AA3 and AA7 by task 2; AA4 by tasks 4 to 6; AA5 by task 7; AA6 by task 1. Tasks 4, 5 and 6, which may run side by side, touch separate folders and separate new test files; any shared test list belongs to task 3. Every change to a chapter's system is named in tasks 1 and 4, and task 7's publish. Each task says how it is switched off. Task 1 can be done from its entry alone.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-19-26 10:37 | Claude (design session) | Change-log times corrected to each revision's commit time (they had been estimated). Ruling AA7; chosen design, what is left out, tasks for the coordinator; the "Where we stopped" section removed. Finished. |
| 0.7 | 12-19-26 10:35 | Claude (design session) | Ruling AA6; fact 13; question 7. |
| 0.6 | 12-19-26 10:33 | Claude (design session) | Ruling AA5; fact 12; question 6. |
| 0.5 | 12-19-26 10:30 | Claude (design session) | Ruling AA4; fact 11; question 5. |
| 0.4 | 12-19-26 10:28 | Claude (design session) | Ruling AA3; fact 9 corrected for the Ambassador tables; fact 10; question 4. |
| 0.3 | 12-19-26 10:27 | Claude (design session) | Ruling AA2; fact 9 (ruling 133 does not reach code metrics); question 3. |
| 0.2 | 12-19-26 10:19 | Claude (design session) | Ruling AA1; facts 7 and 8; question 2. |
| 0.1 | 12-19-26 10:15 | Claude (design session) | Skeleton, facts, first question. |
