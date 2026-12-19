# 124 · Figures two teams can no longer see — plan

Last Updated: 12-19-26 10:25 · Revision 0.1 — change log at the end.

## Where we stopped

- **Question last asked (Q1):** does each team need the page's overview figures at all, or are the per-record tabs, follow-up alerts and Reminders row enough for its daily work?
- **Decided:** nothing yet.
- **Open:** which figures, which screen; hosted page or smaller answer; demos and published guides.
- **Next question:** depends on the Q1 answer.

## The problem, in Doug's words

Doug's ruling of 12-13-26, option C, built in v0.469.0: Analytics is opened only by the Analytics team and CRM administrators. Two teams lost figures they used to read there. On 12-18-26: "124: yes, let's discuss where the lost figures are shown."

## The facts

1. The Feedback system page (`analytics/feedback.py`, `register_page key="feedback"`) holds eight panels: Responses received, Net promoter score, three average-by-month lines (mentoring, event, evaluation), By mentor (visible to Mentor Administration Team and Analytics team), By event (visible to Marketing Admin Team and Analytics team), Open follow-ups. **Verified:** read in the code, origin/main b60984e3, 12-19-26.
2. The Ambassador Program system page (`analytics/ambassador.py`, key `ambassador`) holds eight panels: Active ambassadors, Activities reported, Open follow-ups, Contacts awaiting review, Active ambassadors by month, Activities by type, Referrals made and applied, Contacts with known records. **Verified:** same read.
3. What the teams kept after the ruling: the Feedback tabs (Client Management, Mentor Administration, Event Administration), follow-up alert emails, the home page *Feedback to follow up* Reminders row, and two staff-only panels on Mentor Administration's Analytics tab for one mentor. The Ambassador program team kept the review list at `/ambassador/review/`, gated by `AMBASSADOR_REVIEW_TEAMS`. **Verified:** `feedback/CLAUDE.md` and `ambassador/CLAUDE.md`, 12-19-26.
4. "Submission Admin" in item 124 means the Marketing Admin Team, the team that reads event feedback. **Verified:** the By event panel's visibility and `feedback/CLAUDE.md` decision 4.
5. Topic 133, decided 12-18-26: named rankings outside Analytics are shown only to the Analytics team and administrators. The By mentor and By event tables name mentors and events. **Inferred, not checked:** whether ruling 133 counts those two tables as rankings.
6. The Association's *Analytics — view* reads "Analytics Admin Team, Mentor Team" (read 12-13-26 21:53). Other systems not read. **From OPEN-ITEMS #124, not re-checked.**

## Options

To be written.

## Rulings

None yet.

## Chosen design

To be written.

## Deliberately left out

To be written.

## Tasks for the coordinator

To be written.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-19-26 10:25 | Claude (design session) | Skeleton, facts, first question. |
