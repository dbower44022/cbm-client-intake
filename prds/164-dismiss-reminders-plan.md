# Plan · 164 — Dismissing reminders on the home page

Last Updated: 12-22-26 23:01 · Revision 0.2 — change log at the end.

## Where we stopped

- **Question last asked:** whether Doug's description of the design is complete, or there is more to hear before any question of detail.
- **Decided:** DR1. **Asked for by Doug, detail still open:** DR2.
- **Set aside, not answered:** which emails count as contact with a client (every email, only the mentor's, or as today).
- **Still open:** the choices a cadence offers; whether it uses the existing *Meeting cadence* field; what happens where no cadence is set; where the percentage is set; the other kinds of reminder; Partner and Funder managers' rows.
- **Next question:** the first of the open points, once Doug says his description is complete.

## The problem, in Doug's words

12-22-26: "cxreate a new topic - dismissing reminders and alerts on the home page."

Asked for the usual reason a member wants a reminder gone, Doug chose "The reminder is wrong" (DR1).

"Alerts" is taken to mean the other rows of the Reminders panel, not Chapter News or birthdays. Stated to Doug, who has not corrected it; an assumption, not a ruling.

## Rulings

- **DR1 (12-22-26).** The usual reason a member wants a reminder gone is that the reminder is wrong, so the answer to design is a quick way to make the record right. Doug: "c". The option as put to him: 'C. "The reminder is wrong." An example is "No contact" when the mentor telephoned the client yesterday and did not record it. The better answer is a quick way to correct the record, such as logging the call from the row.'

- **DR2 (12-22-26), a client's cadence.** Doug: "The "no contact" reminde for clients uses a static number of days to determine if an alert should be displayed.  But some clients have a "Cadence" much longer than others.  I have one client that we agree to meet every 6 months.  That is normal, and expected. Yet, I get alerts for almost 5 months.  So I want to introduce the concept of a client engagement "Cadence" that defines the normal / expected contact interval.  That allows the mentor to remember what timeframe they agreed with the client, and it also allows us to use a reminder decision that is a % of that interval.  For example the chapter might decide that 200% of the interval should trigger a reminder."

## The facts

All read in the code at v0.512.4 on 12-22-26. How often each happens on a live system has not been measured.

- A reminder is worked out from the records at each reading (`portal/needs.py`, `portal/router.py` `home_needs`).
- *No contact* reads the engagement's `lastContactDate`, else its assigned date, and shows after `HOME_NO_CONTACT_DAYS` (21 by default).
- `lastContactDate` moves in three places only (`sessions/service.py` `touch_last_contact`): an email sent from the record in the application, a session saved with a start time in the past, and a feedback survey sent through `feedback/channels.py`.
- **Email brought in from Gmail does not move it**, in either direction: nothing in `comms/` or the worker calls `touch_last_contact`. A mentor who writes from Gmail, or a client who writes in, can still be reported as no contact while the message is on the record's Communications tab.
- The member cannot correct it by hand: `lastContactDate` is not editable (`sessions/details.py`).
- A session save moves the date whatever the session's status, so a past session saved as canceled also counts as contact.
- **A cadence field already exists**: `CEngagement.meetingCadence`, an enum, labelled *Meeting cadence*. A mentor sees it in Client Management (grid column, Overview, and an editable field on Details: `sessions/config.py` and the page script), and staff in Client Administration (`assignments/service.py`). The *No contact* rule does not read it. Its live choices, and how many clients have one set, have not been read.
- *Email* shows while the conversation's newest message is inbound (`comms/service.py` `enrich_conversation_rows`). A reply by telephone, or a message that needs no reply, leaves the reminder in place.
- *Overdue* shows while a past session is still Scheduled; *Notes* while a Completed session of the last 30 days has no session notes, next steps or summary.
- Dismissals have three stores, not the two the kickoff prompt names: report reminders (`reporting/store.py`), feedback answers (`feedback/store.py`) and courses (`courses/store.py`). Chapter News keeps its own receipts in the system of record.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-22-26 23:01 | Claude (Claude Code, design session) | DR2, a client's cadence, in Doug's words; the existing *Meeting cadence* field. |
| 0.1 | 12-22-26 22:55 | Claude (Claude Code, design session) | First version: the problem, ruling DR1, the facts read in the code. |
