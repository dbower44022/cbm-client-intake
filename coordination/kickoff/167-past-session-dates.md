# Kickoff · 167 — A session saved with a past date by mistake

Last Updated: 12-23-26 01:48 · Revision 0.1 — change log at the end.

Opened from the session "Date picker month selection in engagement", which reports Doug's "yes" there on 12-23-26 about 01:43 to two small changes and one read-only check. Confirmed with Doug at the release (PI6).

## The work, one helper, one branch

1. **Ask before saving a Scheduled session whose start is in the past:** "This date is in the past: Jan 4, 2026. Is that right?" A question, never a refusal. Client, partner and funder sessions alike, one code path. It takes the open pop-up's foot, with named buttons (UI-18). It asks when the session is new, or when its start or its status changed in this edit; an old Scheduled session saved for its notes is not asked about. It comes before the calendar, unsaved-details and follow-up questions, and each of those still works after it. The day is judged by the member's own clock: a session that started earlier today counts as past only once its start time has passed.
2. **An Overdue reminder shows the year once the session is more than 90 days old**, also in the current year: "Session of Jan 4, 2026: still marked Scheduled". The number 90 is the coordinator's. Notes rows keep today's rule.

**Left out on purpose:** the Next session date (an old meeting recorded late rightly has a past one; today it is kept and schedules nothing); a Completed session with an odd date.

## The check (done, 12-23-26 01:48)

Read only on Cleveland's production, 540 sessions: two with a plainly wrong year, two likely wrong, one uncertain. Fifteen others are old meetings recorded late and left Scheduled. The list, with record ids, is private: `~/.config/cbm-cleveland/check-167/findings.md`. Doug corrects them himself.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-23-26 01:48 | Claude (Claude Code, coordinator) | First version. |
