# 124 · Figures two teams can no longer see — plan

Last Updated: 12-19-26 11:00 · Revision 0.7 — change log at the end.

## Where we stopped

- **Question last asked (Q7):** how ruling 133 treats the two other code tables that put records' names on their lines, Feedback *By event* (events ranked by score, for the Marketing Admin Team) and *Open follow-ups* (one line per response, with who answered): widen AA3 to "a ranking is shown to the team that administers what it ranks; a list of records to work is not a ranking", or withhold them.
- **Decided:** AA1 to AA6.
- **Open:** Q7.
- **Next step:** write the chosen design and the tasks.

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

To be written.

## Rulings

- **AA1 (12-19-26).** The teams need the overview figures back. Doug: "They need the figures back." Chosen over "the per-record tools are enough" and "it differs by team".
- **AA2 (12-19-26).** The whole system page is drawn inside each team's own screen by the same engine: Feedback in Mentor Administration and in Submission Admin, Ambassador Program in the ambassador review page. Doug: "a". Chosen over a fixed set of figures per screen (a second definition that drifts, no trends) and membership of the Analytics team (undoes the 12-13-26 ruling for those people).
- **AA3 (12-19-26).** On the Feedback page hosted in Mentor Administration, the Mentor Administration Team sees the *By mentor* table, an exception to ruling 133 stated as one rule: "a ranking of mentors is shown to the team that administers mentors." Doug: "a". Chosen over withholding it (ruling 133 unchanged) and an unnamed spread of scores. With it, the tables written in code obey ruling 133 the way builder metrics do, so the exception is the only way a code table's names reach a team outside Analytics.
- **AA4 (12-19-26).** Each hosted page is a page of its own inside the host application: a **Feedback figures** button on Mentor Administration's and Submission Admin's list toolbars, **Program figures** on Ambassador Review's, each opening in the same tab with "← Back to …" (UI-30). Doug: "a". Chosen over a large pop-up (a drill-down would be a second pop-up, against UI-18) and panels above the list (against UI-22 and UI-37, and slower).
- **AA5 (12-19-26).** The evaluation course's step 8.3 and the ambassador course's steps 4.5 and 4.6 are rewritten to open **Feedback figures** in Mentor Administration and **Program figures** in Ambassador Review, in the task that builds those pages; Analytics comes off both courses' `applications`. Until release the tester skips the three steps. Doug: "a". Chosen over putting the training sign-ins on the Analytics team at the Association (teaches a removed path, a live change) and doing both in turn (two live changes). Decided with it, announced: `ambassador-program.md` and `ambassador-program-overview.md` are rewritten for **Program figures** and republished after Doug reads them.
- **AA6 (12-19-26).** This plan sets *Analytics — view* and *Analytics — author* to the Analytics team only on every system: a helper first reads each system's two settings and its Analytics Admin Team's members, read-only; each change then needs Doug's go, one system at a time, the Association first and before the live check of the hosted pages. Doug: "a". Chosen over the Association only and leaving every setting as it is.

## Chosen design

To be written.

## Deliberately left out

To be written.

## Tasks for the coordinator

To be written.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.7 | 12-19-26 11:00 | Claude (design session) | Ruling AA6; fact 13; question 7. |
| 0.6 | 12-19-26 10:55 | Claude (design session) | Ruling AA5; fact 12; question 6. |
| 0.5 | 12-19-26 10:50 | Claude (design session) | Ruling AA4; fact 11; question 5. |
| 0.4 | 12-19-26 10:45 | Claude (design session) | Ruling AA3; fact 9 corrected for the Ambassador tables; fact 10; question 4. |
| 0.3 | 12-19-26 10:35 | Claude (design session) | Ruling AA2; fact 9 (ruling 133 does not reach code metrics); question 3. |
| 0.2 | 12-19-26 10:30 | Claude (design session) | Ruling AA1; facts 7 and 8; question 2. |
| 0.1 | 12-19-26 10:25 | Claude (design session) | Skeleton, facts, first question. |
