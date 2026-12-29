# Plan · 164 — Dismissing reminders on the home page

Last Updated: 12-22-26 23:57 · Revision 1.0 — change log before the tasks.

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

- **DR22 (12-22-26), partners and funders get contact reminders too, in this work.** Doug: "a": partner and funder managers get the same two reminders, with their own percentages and days on the settings screen. Doing it later was recommended and not chosen. Costs told to him: a new field on the funder record in every chapter's CRM, and a possible long list of quiet partners on the first day.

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

## The options considered

Each choice was put to Doug with its benefit and its cost, and the ruling above records what he chose. The ones not chosen:

- **A model that reads each email and decides whether a reply is expected** (DR3). Benefit: far better than the present rule. Weakness: it still misses some and flags others wrongly, and it cannot see a reply by telephone.
- **Typing the cadence as a number of weeks or months** (DR17). Benefit: fits any agreement. Weakness: a new field, slower, open to typing mistakes.
- **Every email counts as contact, received ones included** (DR18). Benefit: matches what the record shows. Weakness: a client who writes and is never answered counts as contacted.
- **A *Record contact* button** (DR19). Benefit: the date is right in seconds. Weakness: one more button, resting on the member's word.
- **A list of dismissed reminders with a way to bring one back** (DR20). Benefit: a wrong click can be put right. Weakness: one more pop-up that few would open.
- **Settings for client contact only** (DR21). Benefit: quicker to build. Weakness: a chapter could not switch off any other type.
- **Partners and funders later** (DR22). Benefit: a smaller first release. Weakness: quiet partners and funders stay unnoticed until then.

## The design

Points marked *(decided here)* follow from the rulings and were chosen by the design session; Doug sees them at the stop named in the task that builds them.

### The types

| Type | After this work | What a dismissal covers |
|---|---|---|
| Client contact (was No contact) | Stays, by rules | That rule, for that client, for that gap |
| Partner contact, Funder contact | New, by rules | The same, for that partner or funder |
| Overdue | Stays | That session at that end time; a session moved to a new time that passes is a new reminder |
| Notes | Stays, 30 days | That session |
| New | Stays, both forms, 7 days | That assignment, in both its forms |
| Feedback | Stays, 30 days | That answer |
| Question, Report | Stay | That change, as today |
| Calls | Stays | That campaign |
| Declined | Stays | That decline; a second decline is a new reminder |
| Staff | Stays | The items in that queue at the time; it returns when another joins |
| Course | Stays | That major version, shared with the training bar |
| Email, Summary | Removed | |

### The contact rules

- A rule has a percentage of the cadence and a number of days for a record with no cadence. A chapter starts with two for each kind of record: 200% or 31 days, and 300% or 60 days. DR22 gives partners and funders the same two *(the starting values for them are decided here)*.
- **The gap** starts at the record's last contact date. A record never contacted starts at the assigned date (client) or the partnership start date, else the date the record was made (partner, funder) *(decided here)*.
- **The cadence in days** *(decided here)*: Weekly 7, Every 2 weeks 14 (also a stored value of Bi-Weekly), Monthly 30, Every 2 months 61, Every 3 months 91 (also Quarterly), Every 6 months 182, Yearly 365. As needed, an empty value and any value the application does not know have no interval and use the days.
- **One row per record.** The highest rule reached is the one that counts. If it was dismissed, the record has no row; a lower rule that was never dismissed does not come back in its place.
- **Which records.** Clients: Active, Assigned and Pending Acceptance, never On-Hold, as today. Partners and funders: status Active only, and only for their manager and additional managers *(decided here)*. A funder with no status raises nothing.
- **The words** say who has not acted: "You haven't contacted this client in 62 days. Agreed cadence: Monthly." With no cadence, the second sentence is left out.

### The date of last contact (DR18)

- An email sent by the record's mentor, co-mentor or manager to one of the record's contacts moves the date, whether it was sent in the application or from Gmail.
- The email sync does this when it reads the **sender's own** mailbox. It must not rely on the stored direction: a message is stored once, from whichever mailbox is read first, so an email copied to a co-mentor can be stored as received.
- Creating a session moves the date to today, whatever day the session is for. Completing one moves it to the day it was held. A save with any other status moves nothing.
- The date only ever moves forward, as today, so it is safe to run twice.
- Ambassador Contact sessions are left out, as everywhere else (`core/session_kinds.py`).
- The same rules serve clients, partners and funders.

### Dismissing

- Every row has a quiet **Dismiss** button (UI-20). It acts at once with no pop-up, in every open tab and on every computer, and cannot be undone (DR6, DR20). A dismissal that fails says so and the row stays, as today.
- One address on the server takes every dismissal and passes it to the store that owns it.
- **Stores** *(decided here)*: one new table, one row per member per reminder key, for the types with no store today. The three existing stores stay: feedback's also records that an answer was opened, the courses' also serves the training bar, and moving the reports' would change nothing a member sees. The cost is four stores behind one address.
- **Kept for good**, because Overdue has no time limit. The rows are small.
- **Staff queues**: the server keeps the identity of the items waiting when the row was dismissed. A count is not enough, because one item leaving as another joins leaves it the same. If the queue has grown since the page was drawn, the dismissal is not recorded and the row is redrawn with the new count, so nobody dismisses an item they never saw.
- **A colleague's row is never touched** (DR14).

### The settings screen (DR8, DR21)

- A **Reminders** part of System Settings, for CRM administrators, as the rest of that page is.
- One line per type: on or off, and its number of days where it has one (Notes, New, Feedback).
- For clients, partners and funders: the list of rules, each with its percentage and its days, with Add, Change and Remove.
- A rule keeps its identity when its figures change, so an administrator adjusting 200% to 180% does not bring back what members dismissed.
- Stored as one setting in the application's database, so it has the page's history and takes effect with no restart. The shape leaves room for a member's own rules later (DR8).
- It replaces two settings of today, the No-contact threshold and the Overdue sessions reminder.

## Deliberately left out

- A member's own reminder rules: later, by DR8.
- A *Record contact* button (DR19), an undo and a list of dismissed reminders (DR20).
- Any change to Chapter News, birthdays or the *Awaiting reply* marks in My Email and on a record.
- The unsaved-changes reminder (UI-28), whose Dismiss discards typing and asks first. It is not one of these types.

## Facts still to be read before building

- The live choices of `CEngagement.meetingCadence` and `CPartnerProfile.partnerContactCadence` on each system, and how many records have one set. Stored values are kept; choices are only added.
- Whether the organisation-wide key may edit `lastContactDate` on engagements and `lastContacted` on partner and funder records. The email sync runs as that key.
- How many partners and funders would raise a reminder on the first day at Cleveland. The home page shows three rows of a type and then "Show N more", so a long list does not fill the page.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-22-26 23:57 | Claude (Claude Code, design session) | Ruling DR22; the options, the design, what is left out and the tasks for the coordinator. The section "Where we stopped" removed: the plan is finished. |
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

## Tasks for the coordinator

Switch names are proposals. "The Association" is the test system. A change to a chapter's system is by script, dry run first, with Doug's go in words for each. Cleveland's training session is on 01-20-27, so what its members see should not change close to it without Doug's word.

### 1. contact-date

- **Name** — contact-date (`feat/164-dismiss-reminders-contact-date`).
- **What it delivers** — The last contact date of a client, partner or funder follows DR18: an email its mentor or manager sent from Gmail moves it, creating a session moves it, completing one moves it, and a canceled or missed session does not. An administrator can run *Bring last contact dates up to date* once, for email already stored.
- **Touches** — `sessions/service.py` (`touch_last_contact` and its two callers on the session create and update paths); `comms/sync.py` (`ingest_message`, both the path for a new message and the path for one already stored, when the sender is the mailbox being read and a contact of the record is a recipient); a new operation in `setup/jobs.py`, dry run first; `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` and the setup fixture; `sessions/CLAUDE.md`, `comms/CLAUDE.md`; tests.
- **Depends on** — nothing.
- **Switch** — `CONTACT_DATE_RULES`, off by default, read per request by the web process and per pass by the worker. Off: today's behaviour. Dates already moved stay, which is harmless.
- **Changes to a chapter's system** — no change of structure. The catch-up operation writes last contact dates on existing records, forward only: it needs Doug's go on each system after its dry run. If the organisation-wide key lacks the edit grant, a role script is needed first, `scripts/migrate_contact_date_role.py`, with his go.
- **Checks** — Tests: an email from the mentor's own mailbox moves the date; one the client sent does not; an email first stored from a copied co-mentor's mailbox still moves it when the sender's mailbox is read; a session created for next month moves the date to today; a session saved as canceled moves nothing; Completed moves it to the day held; an older date never replaces a newer one; Ambassador Contacts move nothing; partners and funders behave alike; switch off is today's behaviour. Live at the Association: email addresses there are training addresses, so the Gmail half is proved by tests and by the dry run at Cleveland, not by a real email.
- **Stop for Doug** — He reviews the dry run's numbers before the catch-up is applied anywhere.

### 2. cadence-fields

- **Name** — cadence-fields (`feat/164-dismiss-reminders-cadence-fields`).
- **What it delivers** — Mentors and managers can choose any of the eight cadences on a client and a partner, and the funder record has a Contact cadence field for the first time in the CRM.
- **Touches** — new `crm-plans/reminder-cadence.json`; new `reminder-cadence-crm-handoff.md`. No application code: the client and partner fields are already on their screens and read their choices live.
- **Depends on** — nothing. May run beside task 1.
- **Switch** — none. The additions are inert until used, and choices are only added. To withdraw them, an administrator hides the new field; no value is deleted.
- **Changes to a chapter's system** — the plan `crm-plans/reminder-cadence.json`: choices added to `CEngagement.meetingCadence` and `CPartnerProfile.partnerContactCadence`, and a new enum `funderContactCadence` on `CSponsorProfile` with the same choices, not Read-only. The Association first. Its nightly baseline must take in the new field, or it is gone the next morning.
- **Checks** — The live choices are read first and written into the plan file's notes; a stored value that means the same as a new choice, such as Bi-Weekly, is kept and not duplicated. Read back from metadata after applying. A second dry run plans nothing. A real non-administrator mentor and a real partner manager can each save a new choice.
- **Stop for Doug** — His go before the plan is applied.

### 3. dismiss-and-rules

- **Name** — dismiss-and-rules (`feat/164-dismiss-reminders-home`).
- **What it delivers** — On the home page, Email and Summary rows are gone, every other row has Dismiss, and a dismissed row stays away on every computer. Clients follow the two contact rules, using their cadence.
- **Touches** — new `portal/reminder_rules.py` (the types, their days, the contact rules, the cadence in days, the defaults); new `portal/reminder_store.py` and one Alembic migration (revision id of 32 characters or fewer); `portal/needs.py`, `portal/router.py` (`home_needs`, the one dismissal address, the old feedback address kept for open pages), `portal/chapter.py` (the campaign's id on a Calls row); `core/attention.py` (the ids in a queue, read in pages of 200, only for a queue the member has dismissed); `core/assignment_declines.py` (the decline's id); `sessions/service.py` and `sessions/config.py` (the client list carries the cadence); `courses/router.py` (the training bar and the row clear each other); `core/sandbox_reset.py` (the new table is training data); `portal/frontend/home.js` and its stylesheet; `UI-STANDARDS.md` (UI-19: the home page's rows, and that a dismissal is final); `portal/CLAUDE.md`; `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` and the setup fixture; tests.
- **Depends on** — 1 (the same settings files and `sessions/service.py`).
- **Switch** — `HOME_REMINDER_RULES`, off by default, read per request. Off: today's Reminders, with the No-contact threshold and the Overdue switch as they are. Dismissals already made are kept and apply again when it goes on.
- **Changes to a chapter's system** — none. One new table in the application's own database.
- **Checks** — Tests: no Email or Summary row, while the My Email unread count on the home page stays right; each type's key, and what makes a new one, as the design's table says; a client at 199%, 200% and 300% of each cadence, and at 31 and 60 days without one; dismissing the first rule leaves the second; dismissing the second does not bring back the first; new contact starts both again; a changed percentage keeps a dismissal; a queue where one item leaves and another joins returns; a queue that grew before the click is not dismissed; one member's dismissal never hides another's row; an application with no database says why; no button is disabled. Live at the Association, as a real non-administrator mentor and as staff: dismiss one of each type and see it stay away on a second computer.
- **Stop for Doug** — He reviews the panel on a local copy, then at the Association. The words of each row are his to change here.

### 4. settings-screen

- **Name** — settings-screen (`feat/164-dismiss-reminders-settings`).
- **What it delivers** — A chapter's administrator can switch each type on or off, change its days, and add, change or remove contact rules for clients, with effect at once.
- **Touches** — `setup/frontend/` (a Reminders part), `setup/router.py`, `setup/service.py`; `portal/reminder_rules.py` (reads the stored rules, checks them, falls back to the defaults when they cannot be read); `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` and the setup fixture; `setup/CLAUDE.md`; tests.
- **Depends on** — 3.
- **Switch** — `HOME_REMINDER_RULES`. Off: the screen says the rules are not in use on this system, and saves nothing.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: a percentage or a number of days that is not a whole number above 0 is refused in words; two rules with the same figures are refused; a rule keeps its identity when changed; rules that cannot be read give the defaults, never an empty list; a change is in the settings' history; only an administrator may save. Live at the Association: switch Calls off and see it go from a member's home page; add a third rule at 400%.
- **Stop for Doug** — He reviews the screen on a local copy.

### 5. partners-and-funders

- **Name** — partners-and-funders (`feat/164-dismiss-reminders-partners`).
- **What it delivers** — Partner and funder managers get the contact reminders, with their own rules on the settings screen. A funder's cadence is shown and edited in Funder Management as a partner's is in Partner Management.
- **Touches** — `portal/router.py`, `portal/needs.py`, `portal/reminder_rules.py`; `sessions/config.py` (the funder's cadence, feature-detected) and `sessions/frontend/app.js` (its place on Details, beside the partner's); `setup/frontend/` (the two lists of rules); `sessions/CLAUDE.md`; tests.
- **Depends on** — 2 and 4.
- **Switch** — `HOME_REMINDER_RULES`, and each of the two types has its own on or off on the settings screen, **off** to begin with, so a chapter chooses when managers start to see them.
- **Changes to a chapter's system** — none beyond task 2.
- **Checks** — Tests: one code path serves both, and a test holds them alike; status Active only; the manager and additional managers see the row and nobody else does; a CRM without the funder field raises funder reminders by days only and shows no empty field. Live at the Association as a real partner manager and a real funder manager.
- **Stop for Doug** — He reads the number of rows each Cleveland manager would get on the first day, from a read-only count, before the types go on there.

### 6. guides

- **Name** — guides (`feat/164-dismiss-reminders-guides`).
- **What it delivers** — The guides and courses describe Reminders as they now are, and administrators have written steps for the settings screen.
- **Touches** — `SYSTEM-SETTINGS-SETUP.md`, `email-management.md`, `business-evaluation-guide.md`, and any course under `training/` that names a Reminder, found by a search at the time; their published twins by `scripts/publish_docs.py`.
- **Depends on** — 5.
- **Switch** — none: documents. Published when the switch goes on for a chapter's members, not before; the earlier text is in git if the switch goes off again.
- **Changes to a chapter's system** — none.
- **Checks** — `scripts/publish_docs.py` reports no drift.
- **Stop for Doug** — no stop.

### 7. retire

- **Name** — retire (`feat/164-dismiss-reminders-retire`).
- **What it delivers** — The old rules and their settings are gone: the No-contact threshold, the Overdue sessions reminder, the code for Email and Summary rows, and the two switches of this work.
- **Touches** — `portal/needs.py`, `portal/router.py`, `sessions/service.py`, `comms/sync.py`, `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, the setup fixture; tests.
- **Depends on** — 6, and both switches on at every chapter.
- **Switch** — none: this task removes them. It is undone only by reverting the release.
- **Changes to a chapter's system** — none.
- **Checks** — The full suite; a deployment that still sets a removed setting starts normally.
- **Stop for Doug** — His word that the old behaviour is no longer needed.
