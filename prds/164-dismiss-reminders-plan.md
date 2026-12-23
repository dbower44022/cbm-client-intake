# Plan · 164 — Dismissing reminders on the home page

Last Updated: 12-22-26 23:52 · Revision 0.23 — change log at the end.

## Where we stopped

- **Question last asked:** whether partners and funders get a contact reminder too, now or later.
- **Decided:** DR1, DR3, DR4, DR5, DR6, DR7, DR8, DR9, DR10, DR11, DR12, DR13, DR14, DR15, DR16, DR17, DR18, DR19, DR20, DR21. DR2 (a client's cadence) is carried by DR7, DR8 and DR17.
- **Still open:** a contact reminder for partners and funders; one store for every dismissal, and how long a dismissal is kept (a design matter, to be decided in the plan).
- **Next question:** none planned; write the design and the tasks.

## The problem, in Doug's words

12-22-26: "cxreate a new topic - dismissing reminders and alerts on the home page."

Asked for the usual reason a member wants a reminder gone, Doug chose "The reminder is wrong" (DR1).

"Alerts" is taken to mean the other rows of the Reminders panel, not Chapter News or birthdays. Stated to Doug, who has not corrected it; an assumption, not a ruling.

## Rulings

- **DR1 (12-22-26).** The usual reason a member wants a reminder gone is that the reminder is wrong, so the answer to design is a quick way to make the record right. Doug: "c". The option as put to him: 'C. "The reminder is wrong." An example is "No contact" when the mentor telephoned the client yesterday and did not record it. The better answer is a quick way to correct the record, such as logging the call from the row.'

- **DR2 (12-22-26), a client's cadence.** Doug: "The "no contact" reminde for clients uses a static number of days to determine if an alert should be displayed.  But some clients have a "Cadence" much longer than others.  I have one client that we agree to meet every 6 months.  That is normal, and expected. Yet, I get alerts for almost 5 months.  So I want to introduce the concept of a client engagement "Cadence" that defines the normal / expected contact interval.  That allows the mentor to remember what timeframe they agreed with the client, and it also allows us to use a reminder decision that is a % of that interval.  For example the chapter might decide that 200% of the interval should trigger a reminder."

- **DR3 (12-22-26), the Email reminder is removed from the home page.** Doug's test: "If we could locate emails where the sender expected a reply with a almost 100% certainty, that would be usefull.  However, if we miss any, or find too many it becomes an unreliable nag." Told that near certainty was judged out of reach (not tested), because the words are often unclear and a reply by telephone cannot be seen, and asked "Shall we remove the email reminder?", Doug: "yes". The *Awaiting reply* mark in My Email and on a record's Communications tab stays. Cost, as told to him: a mentor who relies on the home page to catch a forgotten email loses that prompt.

- **DR4 (12-22-26), the Summary reminder is removed from the home page.** Doug: "no, remove the summary reminder". Told first how it works: it shows for 14 days on a Completed session that has a Fathom summary and empty Session Notes, and reading the summary does not clear it. The summary itself stays on the session. Stated to Doug as following from it, not a separate ruling: a session with a summary and no notes gets no reminder at all, because Notes already leaves out a session that has a summary.

- **DR5 (12-22-26), the Notes reminder stays.** Doug: "yes, keep the notes reminder.  Notes are important enough, that we want to encourage them to be completed."
- **DR6 (12-22-26), any reminder can be dismissed for good.** Doug: "However, the final decision should be that any reminder can be dismissed and it will go away.  There may be secondary reminders that are displayed about the same topic at a later date, but a mentor should have the ability to decide that they want an individual reminder to be permenantly dismissed." This replaces the present rule in the code, that only a reminder nothing else resolves can be dismissed. When a later reminder on the same topic may appear is still to be settled for each type.

- **DR7 (12-22-26), client contact has several independent reminder rules.** Doug: "That is a decision we will make.  I suggest that we have multiple reminders for client contact.  200% of interval, or 31 days if not interval.  And a second at 300% or interval or 60 days if no interval is set.  So those would be independent reminder rules.  The fact that you dismiss the 200% does not affect the 300%.  And we can define reminder rules as necessary."
  - First rule: 200% of the client's cadence, or 31 days where no cadence is set (today: 21 days for everyone).
  - Second rule: 300% of the cadence, or 60 days where none is set.
  - Stated to Doug as understood, for him to correct: new contact with the client starts both rules again; once both are dismissed nothing more appears for that gap unless a further rule is defined; when the second rule is reached and the first was never dismissed, the client has one row, the second rule's, not two.

- **DR8 (12-22-26), who defines the reminder rules.** Doug: "each chapter's administrators, on a settings screen, and eventually users." The first build is the administrators' screen. A member's own rules come later, so the way rules are stored must leave room for them. Which other types get rules on that screen is open.

- **DR9 (12-22-26), the Overdue reminder stays.** Doug: "yes, keep the overdue reminder". Told first that it has no time limit, that DR6 lets a member dismiss it, and that a dismissal leaves the session marked Scheduled.

- **DR10 (12-22-26), the New reminder stays, in both its forms.** Doug: "keep both": a client waiting for the mentor to accept, and a client assigned in the last 7 days.

- **DR11 (12-22-26), the Feedback reminder stays.** Doug: "yes", to keeping it as it works today: it goes when the answer is opened or dismissed, or after 30 days.

- **DR12 (12-22-26), both reminders about reports stay.** Doug: "keep both": Question (the report waits on the member's answer) and Report (news on the member's own report or one they follow).

- **DR13 (12-22-26), the Calls reminder stays.** Doug: "yes, keep the calls reminder".

- **DR14 (12-22-26), the Declined reminder stays, and a dismissal is personal.** Asked "Do you want to keep Declined, with dismissal working that way?", where a dismissal hides the row only for the person who clicked and the rest of the team still sees it, Doug: "yes, keep the declined reminder".

- **DR15 (12-22-26), the Staff reminders stay; a dismissed queue comes back when something new joins it.** Asked "Do you want to keep the Staff reminders, with dismissal working that way?", where the row returns when something new joins the queue and not because the same items are still waiting, Doug: "yes, keep the staff reminders". Cost, as told to him: in a busy queue the row could be back the next day. The build must know which items were in the queue at the dismissal, not only how many: one item leaving as another joins keeps the count the same.

- **DR16 (12-22-26), the Course reminder stays.** Doug: "yes", asked with this behaviour: the home page row gains a Dismiss; dismissing there or on the *Training to complete* bar clears both; a dismissed course comes back, as today, when a major new version of it is published.

- **DR17 (12-22-26), a cadence is chosen from a fixed list, in the existing *Meeting cadence* field.** Doug: "a", to: a fixed list of Weekly, Every 2 weeks, Monthly, Every 2 months, Every 3 months, Every 6 months, Yearly and As needed. Costs told to him: an unusual agreement is rounded, and each chapter's CRM needs a small change to add the choices. Stated to him, and not objected to: the existing field is used, not a second one; "As needed" sets no interval, so those clients follow the 31 and 60 day rules.

- **DR18 (12-22-26), what counts as contact with a client.** Doug: "b, or any created or completed session." So contact is:
  - an email the mentor sent to the client, from the application or from Gmail; email the client sent does not count
  - a session created, on the day it was created, a session planned for a future date included (today a future session does not count)
  - a session completed, on the day it was held
  - Follows from it, and stated to Doug: a session that was only canceled or missed no longer moves the date to its own day, though creating it still counts; the reminder's words change to say the mentor has not contacted the client, so they stay true when the client has written.

- **DR19 (12-22-26), a telephone call or a visit gets no new control.** Doug: "B and C": the mentor records it as a session, as today, or dismisses the reminder. A *Record contact* button was recommended and not chosen. Cost told to him: after a dismissal the date is unchanged, so the second reminder still arrives at 300%. This narrows DR1: the record is made right through a session, not through a new quick action on the row.

- **DR20 (12-22-26), a dismissal is final.** Doug: "b", to: no list of dismissed reminders and no way to bring one back. Cost told to him: a wrong click cannot be undone, and for a client the only safety net is the second reminder at 300%.

- **DR21 (12-22-26), the settings screen covers every type of reminder.** Doug: "b": each type has an on or off choice and a number of days where it has one, alongside the client contact rules. Client contact only was recommended and not chosen. Cost told to him: more to build, test and explain, and chapters will differ more from one another.

## Scenarios put to Doug

Doug, 12-22-26: "That is one form of issue where the reminder is not useful.  I would like to discuss the other scenarios where a reminder dismissal would be necessary."

Candidates read from the rules in `portal/needs.py`, not yet confirmed by Doug:

- Nothing to do: an email that needs no reply; a session with nothing to write in its notes; a meeting summary read, with nothing to add.
- Already done elsewhere: an email answered by telephone; a telephone call or a visit the application cannot see; a new client already contacted (*New* stays 7 days from the assignment).
- Never happened: an old session still marked Scheduled (no look-back limit).
- Not this member's: a call campaign that names the member's team; a staff queue another person handles; a training course the member does not plan to take (the row on the home page has no Dismiss; the training bar has).

## What Doug has said about each type

- **Email (12-22-26):** "I am having a hard time with emai alerts.  I have 66 alerts for emails.  That is useless."

## The facts

All read in the code at v0.512.4 on 12-22-26. How often each happens on a live system has not been measured.

- A reminder is worked out from the records at each reading (`portal/needs.py`, `portal/router.py` `home_needs`).
- *No contact* reads the engagement's `lastContactDate`, else its assigned date, and shows after `HOME_NO_CONTACT_DAYS` (21 by default).
- `lastContactDate` moves in three places only (`sessions/service.py` `touch_last_contact`): an email sent from the record in the application, a session saved with a start time in the past, and a feedback survey sent through `feedback/channels.py`.
- **Email brought in from Gmail does not move it**, in either direction: nothing in `comms/` or the worker calls `touch_last_contact`. A mentor who writes from Gmail, or a client who writes in, can still be reported as no contact while the message is on the record's Communications tab.
- The member cannot correct it by hand: `lastContactDate` is not editable (`sessions/details.py`).
- A session save moves the date whatever the session's status, so a past session saved as canceled also counts as contact.
- **A cadence field already exists**: `CEngagement.meetingCadence`, an enum, labelled *Meeting cadence*. A mentor sees it in Client Management (grid column, Overview, and an editable field on Details: `sessions/config.py` and the page script), and staff in Client Administration (`assignments/service.py`). The *No contact* rule does not read it. The Mentoring requirements of the ClevelandBusinessMentors repository (`PRDs/CBM-Domain-PRD-Mentoring.md`, `PRDs/CBM-Consolidated-Design.md`) say the mentor sets it on accepting a client and that it "drives the cadence-aware inactivity monitoring thresholds", with the choices Weekly, Bi-Weekly, Monthly and As Needed. Its live choices on each system, and how many clients have one set, have not been read; the build must read them before adding any, and must keep the stored values already in use.
- The *Email* reminder has no age limit: any conversation on a record the member manages or co-manages counts, however old, if its newest message is inbound and at least one working day old (`portal/needs.py` `email_items`).
- The home page's My Email unread count comes from the same read as the Email rows (`portal/router.py` `_needs_email`), so the build must keep that count when it removes the rows.
- *Email* shows while the conversation's newest message is inbound (`comms/service.py` `enrich_conversation_rows`). A reply by telephone, or a message that needs no reply, leaves the reminder in place.
- *Overdue* shows while a past session is still Scheduled; *Notes* while a Completed session of the last 30 days has no session notes, next steps or summary.
- Dismissals have three stores, not the two the kickoff prompt names: report reminders (`reporting/store.py`), feedback answers (`feedback/store.py`) and courses (`courses/store.py`). Chapter News keeps its own receipts in the system of record.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.23 | 12-22-26 23:52 | Claude (Claude Code, design session) | Ruling DR21: the settings screen covers every type of reminder. |
| 0.22 | 12-22-26 23:52 | Claude (Claude Code, design session) | Ruling DR20: a dismissal is final, with no undo. |
| 0.21 | 12-22-26 23:51 | Claude (Claude Code, design session) | Ruling DR19: a call or a visit is recorded as a session, or the reminder is dismissed. |
| 0.20 | 12-22-26 23:48 | Claude (Claude Code, design session) | Ruling DR18: contact is an email the mentor sent, or a session created or completed. |
| 0.19 | 12-22-26 23:46 | Claude (Claude Code, design session) | Ruling DR17: a cadence is chosen from a fixed list in the existing field; what the original requirements said of it. |
| 0.18 | 12-22-26 23:40 | Claude (Claude Code, design session) | Ruling DR16: the Course reminder stays, with one dismissal for the row and the training bar. Every type is now decided. |
| 0.17 | 12-22-26 23:38 | Claude (Claude Code, design session) | Ruling DR15: the Staff reminders stay; a dismissed queue returns when something new joins it. |
| 0.16 | 12-22-26 23:37 | Claude (Claude Code, design session) | Ruling DR14: the Declined reminder stays; a dismissal hides it only for the person who dismissed it. |
| 0.15 | 12-22-26 23:37 | Claude (Claude Code, design session) | Ruling DR13: the Calls reminder stays. |
| 0.14 | 12-22-26 23:36 | Claude (Claude Code, design session) | Ruling DR12: Question and Report stay. |
| 0.13 | 12-22-26 23:34 | Claude (Claude Code, design session) | Ruling DR11: the Feedback reminder stays. |
| 0.12 | 12-22-26 23:33 | Claude (Claude Code, design session) | Ruling DR10: the New reminder stays, both forms. |
| 0.11 | 12-22-26 23:24 | Claude (Claude Code, design session) | Ruling DR9: the Overdue reminder stays. |
| 0.10 | 12-22-26 23:23 | Claude (Claude Code, design session) | Ruling DR8: administrators define the rules on a settings screen, members later. |
| 0.9 | 12-22-26 23:21 | Claude (Claude Code, design session) | Ruling DR7: independent reminder rules for client contact, at 200% and 300% of the cadence, or 31 and 60 days. |
| 0.8 | 12-22-26 23:18 | Claude (Claude Code, design session) | Rulings DR5 (Notes stays) and DR6 (any reminder can be dismissed for good). |
| 0.7 | 12-22-26 23:16 | Claude (Claude Code, design session) | Ruling DR4: the Summary reminder is removed. |
| 0.6 | 12-22-26 23:12 | Claude (Claude Code, design session) | Ruling DR3: the Email reminder is removed. |
| 0.5 | 12-22-26 23:10 | Claude (Claude Code, design session) | Doug on the email reminders: 66, useless. |
| 0.4 | 12-22-26 23:07 | Claude (Claude Code, design session) | Doug's order of work: first decide whether each type of reminder stays. |
| 0.3 | 12-22-26 23:04 | Claude (Claude Code, design session) | The other scenarios, as put to Doug. |
| 0.2 | 12-22-26 23:01 | Claude (Claude Code, design session) | DR2, a client's cadence, in Doug's words; the existing *Meeting cadence* field. |
| 0.1 | 12-22-26 22:55 | Claude (Claude Code, design session) | First version: the problem, ruling DR1, the facts read in the code. |
