# 142 — the date shift: which dates move and which are left alone

Last Updated: 12-16-26 17:54 · Revision 0.1 — change log at the end.

Topic 142-association-baseline, task 3 (`date-shift`), ruling AB7. **This is a proposal for Doug's review.** The shift is never applied to the Association's system until Doug has reviewed the leave-alone list in section 2 (the plan's stop for task 3).

Nothing here was read from a live system. Every field below comes from the repository: the customer relationship management (CRM) plan files under `scripts/plans/` and `crm-plans/`, the CRM handoff documents at the repository root, `data-model.md`, the applications' own code, and the training scripts under `scripts/sandbox/`. Section 7 lists what a read of the live field list must confirm before task 5.

## 1. The rule the script follows

The reset script is `scripts/sandbox/reset_crm_sandbox.py`. With the option `--shift-dates`, after the restore, the script moves dates forward by the whole weeks passed since the baseline was captured.

1. **Which dates move.** Every date column and every date-and-time column of every table the run has just restored from the baseline. The script asks the database for its own description of the tables (`information_schema.columns`, the types `date`, `datetime` and `timestamp`). The script holds no list of columns to shift.
2. **Which dates never move.** The columns on the leave-alone list in section 2. Every table the reset does not restore: roles, teams, email templates, credentials and the other kept tables; the runtime tables; the tables newer than the baseline, which are empty after a restore.
3. **A date written as text never moves.** A date inside a record's name, inside a note, inside an email's body or inside a stored block of structured text is not a date column.
4. **A date field added to the CRM later is shifted, unless it is added to the list** (ruling AB7's accepted cost). This is the safe default for three reasons. A column newer than the baseline is empty after every restore, so shifting it changes nothing. It holds a value only after a new baseline is captured, which is a deliberate step (the plan's choice D4). The dry run names every column it would shift, so the list is checked at each capture. The opposite default would let every new scenario date age silently.
5. **System dates move too.** The created-at and modified-at columns of every restored table are shifted. Reason: when every date moves by the same amount, every order between two dates is kept. A note is never dated before its record. The History tab still matches an action to its note by the minute. Leaving the system dates behind would break those orders a little more each week.
6. **Whole weeks of elapsed time.** Zero for the first seven days after the capture, then seven days, and so on. A weekday never changes. A date that was in the past at the capture is never in the future after the shift.
7. **All or nothing.** The shift is one database transaction. If any statement fails, no date is moved, the log says so, and the run ends with exit status 1. The restore itself is complete in that case, with the capture's dates.
8. **Never twice.** The shift runs once in a run, after the import. Every run restores first, so a second run starts again from the capture's dates. A table named in the baseline's manifest but missing from the baseline's file is not shifted, because nothing would return it to the capture's dates.
9. **A held night shifts nothing.** The shift runs only after a restore that was allowed to run.

## 2. The proposed leave-alone list — for Doug's review

These are the dates the script never shifts. Each is a fact about the world, not a part of the training scenario.

1. **A contact's birthday** (`Contact.cBirthday`, column `contact.c_birthday`). Left alone. A date of birth is a fact. Consequence: the home page's birthday greeting shows only on the real calendar days the training data holds (April 17 and September 2).
2. **A client business's formation date** (`CClientProfile.formationDate`, column `c_client_profile.formation_date`). Left alone. The day a business was formed is a fact. The training data sets a fixed date (March 11, 2019).
3. **Every date of the network standard record** (`CNetworkStandard`, table `c_network_standard`: `appliedAt`, created-at, modified-at). Left alone. The record says which configuration this CRM holds and when it was applied. That is a fact about the server, and the application's health address reports it.
4. **Any column whose name holds "birth"**, in any table. Left alone. This protects a date of birth added to another record type later, with no edit to the script.

**The four entries most worth Doug's eye:**

1. **System dates are shifted** (rule 5 above). The alternative is to leave created-at and modified-at alone on every record. Cost of the proposal: a sign-in's created-at date, and every record's, moves forward each week, so no record ever shows its true creation day. Cost of the alternative: after some weeks a session dated last week shows a note written months before the session took place.
2. **A mentor's compliance dates are shifted** (`backgroundCheckDate`, `trainingCompletionDate`, `ethicsAgreementAcceptanceDateTime`, `mentorStartDate`, `duesPaymentDate`, `duesRenewalDate`). They read like facts about a person. The training script sets each one relative to the day it runs (for example, dues renewal 245 days ahead), so each is part of the scenario. Left alone, the dues renewal date would pass and the mentor would read as lapsed.
3. **A funder's and a partner's history dates are shifted** (`partnershipStartDate`, `partnershipAgreementDate`, contribution dates, grant periods and deadlines). Same reason. Cost: totals by fiscal year change as the dates cross the year's first day (section 5).
4. **The network standard record is left alone** (entry 3 above). If Doug would rather it moved with everything else, remove the entry; nothing in the applications compares its date with a record's date.

## 3. Every date field, by record type

"Shifted" means the script moves the field. Each line gives the reason in a few words. Fields marked **(inferred)** were not found as a declared date field in a plan file or a handoff document; they are named in code or in the training scripts, and their existence on the Association's CRM is not confirmed.

**Every record type, every restored table**

- Created at (`createdAt`): shifted. Keeps the order between a record and its notes.
- Modified at (`modifiedAt`): shifted. Same reason.
- Stream updated at (`streamUpdatedAt`): shifted. Same reason. **(inferred)**

**Sign-in (`User`)**

- Created at, modified at: shifted, by the general rule. A sign-in's password, teams and roles are not dates and are not touched.

**Contact**

- Birthday (`cBirthday`): **left alone**. A date of birth.

**Company (`Account`)**

- Sponsorship start date (`cSponsorshipStartDate`): shifted. Part of the funder scenario. **(inferred)**
- Sponsorship renewal date (`cSponsorshipRenewalDate`): shifted. A renewal ahead must stay ahead. **(inferred)**

**Client profile (`CClientProfile`)**

- Formation date (`formationDate`): **left alone**. The day the business was formed.
- Go To Market Date (`goToMarketDate`): shifted. A plan ahead must stay ahead.
- Business profile answered (`evaluationProfileAt`): shifted. When the client answered.

**Engagement (`CEngagement`)**

- Assigned date (`engagementAssignedDate`): shifted. The training data sets "assigned 9 and 24 days ago".
- Start date (`engagementStartDate`): shifted. Set with the assigned date.
- Last contact date (`lastContactDate`): shifted. Drives the home page's "no contact" reminder.
- Last session date (`lastSessionDate`): shifted. Must agree with the sessions. **(inferred)**
- Next session (`nextSessionDateTime`): shifted. Must stay ahead. **(inferred)**
- Close date (`closeDate`): shifted. When the engagement ended.
- Hold end date (`holdEndDate`): shifted. A hold's end ahead must stay ahead. **(inferred)**

**Session (`CSession`)**

- Start and end (`dateStart`, `dateEnd`): shifted. The upcoming session must stay upcoming.
- Invitation sent at (`invitationSentAt`): shifted. Must stay before the session.

**Mentor profile (`CMentorProfile`)**

- Last client assigned (`lastClientAssignedDate`): shifted. Orders the Assign list.
- Mentor start date (`mentorStartDate`): shifted. Shown as "mentoring since".
- Departure date (`departureDate`): shifted. Read by the sign-in checks.
- Pause start and pause end (`mentorPauseStartDate`, `mentorPauseEndDate`): shifted. A pause that is running must stay running.
- Dues payment date and dues renewal date (`duesPaymentDate`, `duesRenewalDate`): shifted. The renewal must stay ahead.
- Training completion date (`trainingCompletionDate`): shifted. Set relative to the day the training script ran.
- Background check date (`backgroundCheckDate`): shifted. Same reason.
- Ethics agreement accepted (`ethicsAgreementAcceptanceDateTime`): shifted. Same reason.

**Partner profile (`CPartnerProfile`) and funder profile (`CSponsorProfile`)**

- Partnership start date and agreement date (`partnershipStartDate`, `partnershipAgreementDate`): shifted. Set relative to the day the training script ran.
- Last contacted (`lastContacted`), on both: shifted. Set "11 and 20 days ago".
- Last contribution (`lastContribution`), funder: shifted. Must agree with the contributions.

**Partner association (`CPartnerAssociation`)**

- Associated on (`associatedAt`): shifted. When the tie was made.

**Contribution (`CContribution`)**

- Application date, commitment date, expected payment date, received date (`applicationDate`, `commitmentDate`, `expectedPaymentDate`, `receivedDate`): shifted. The funder's history.
- Acknowledgment date (`acknowledgmentDate`): shifted. Same. **(inferred)**
- Next grant deadline (`nextGrantDeadline`): shifted. An unused field. **(inferred)**

**Grant, grant requirement and grant report (`CGrant` and its two companions)**

- Period start and period end (`periodStart`, `periodEnd`): shifted. A running grant must stay running.
- First report due, next report due, renewal deadline, due by, due date (`firstReportDue`, `nextReportDue`, `renewalDeadline`, `dueBy`, `dueDate`): shifted. A deadline ahead must stay ahead.
- Submitted (`submittedDate`): shifted. When the report went in.
- Whether the Association's CRM holds the grant record types at all is **not confirmed**.

**Event (`CEvent`)**

- Start and end (`dateStart`, `dateEnd`): shifted. Upcoming events must stay upcoming.
- Display From (`eventReleaseDate`): shifted. Decides when an event shows.
- Registration closes (`registrationCloses`): shifted. Must stay before the event.
- Any date the cancellation or confirmation fields hold: shifted. **(inferred)**

**Event registration (`CEventRegistration`)**

- Registration date, cancellation date (`registrationDate`, `cancellationDate`): shifted. Must stay before the event.
- Confirmation sent at (`confirmationSentAt`): shifted. Same.
- Join time and leave time (`joinTime`, `leaveTime`): shifted. Must stay inside the event.

**Conversation and message (`CConversation`, `CCommunication`)**

- First message at, last message at, summarized at (`firstMessageAt`, `lastMessageAt`, `summarizedAt`): shifted. The training threads are dated relative to the day the script ran.
- Sent at (`sentAt`): shifted. Same.

**Lead (`CProspect`)**

- Lead status changed, stage changed at, qualified at, side exit at, address marked dead at, fit scored, level set by hand at (`leadStatusChangedAt`, `stageChangedAt`, `qualifiedAt`, `sideExitAt`, `addressDeadAt`, `fitScoredAt`, `levelSetAt`): shifted. The lead's history.

**Campaign (`COutreachCampaign`)**

- Start date and end date (`startDate`, `endDate`): shifted. A running campaign must stay running; a planned one must stay ahead.
- Signed off at, run started at, run completed at (`signedOffAt`, `runStartedAt`, `runCompletedAt`): shifted. The campaign's history.

**Campaign touch (`COutreachTouch`)**

- Planned at, sent at, delivered at, returned at, done at (`plannedAt`, `sentAt`, `deliveredAt`, `returnedAt`, `doneAt`): shifted. The touch's history.
- First scanned at, first opened, first clicked at (`firstScannedAt`, `firstOpenedAt`, `firstClickedAt`): shifted. Same.

**Enrichment finding (`CEnrichmentFinding`)**

- Decided at (`decidedAt`): shifted. When staff decided.

**Ambassador activity (`CAmbassadorActivity`)**

- Activity date, received, reviewed at, follow-up done at (`activityDate`, `receivedAt`, `reviewedAt`, `followUpDoneAt`): shifted. The training data sets "2, 5, 12 and 20 days ago".

**Contact detail (`CContactDetail`)**

- Start date and end date (`startDate`, `endDate`): shifted. An end date ahead (a planned end) must stay ahead. This table is not in today's baseline; it will be in the new one.

**Assignment decline (`CAssignmentDecline`)**

- Declined at (`declinedAt`): shifted. When the mentor declined.

**Action item (`CActionItem`)**

- Due date (`dueDate`): shifted. A due date ahead must stay ahead.

**Business evaluation and survey response (`CBusinessEvaluation`, `CSurveyResponse`)**

- Sent, consent given, submitted, analyzed, approved, released to client, follow-up done at (`sentAt`, `consentAt`, `submittedAt`, `analyzedAt`, `approvedAt`, `releasedAt`, `followUpDoneAt`): shifted. The evaluation's history.

**Chapter News (`CChapterNews`, `CChapterNewsReceipt`)**

- Publish at, expires at (`publishAt`, `expiresAt`): shifted. A published item must stay published.
- Acted at (`actedAt`): shifted. When a member acted.

**Action history (`CActionLog`)**

- Created at: shifted. Must match the notes it is folded with.

**Intake receipt (`CIntakeSubmission`) and information request (`CInformationRequest`)**

- Dispositioned at (`dispositionedAt`) and the system dates: shifted. The new baseline holds no intake receipt (the plan's choice D1), so this changes nothing in practice.

**Network standard (`CNetworkStandard`)**

- Applied at (`appliedAt`), created at, modified at: **left alone**. A fact about the server.

**The CRM's built-in tables that the reset restores**

- Notes (the stream), attachments, reminders, and the CRM's own meetings, calls, tasks, documents, campaigns and target lists: every date column shifted, by the general rule. **(inferred: which of these tables hold rows is not confirmed.)**

## 4. What the shift does not move

1. A date written in a record's name. A session named with its date keeps the old date in its name (ruling AB7's accepted cost).
2. A date inside a note, an email's body, a transcript or a summary.
3. A date inside the "before and after" values of an action history row.
4. Anything outside the CRM's database: a Google Calendar event, a Zoom meeting, a file in Google Drive, a message in a mailbox. A record that points at one of these keeps pointing at it, at its original date.
5. The applications' own database. Its record tables are emptied an hour later, by the other half of the reset.

## 5. What a trainer sees

1. **Each date swings through one week.** On the weekday of the capture, every date is exactly as far from today as it was at the capture. Over the next six days it reads one day older each day. Then it returns. So "three days ago" reads from three to nine days ago. A date fewer than seven days ahead at the capture is in the past for part of every week. The training script's upcoming session is nine days ahead, so it reads from two to nine days ahead and is always upcoming.
2. **The clock time moves by one hour across a daylight-saving change.** The CRM stores a date-and-time in Coordinated Universal Time (UTC), and the script adds whole days in UTC. A session captured in winter at 10:00 AM Eastern reads 11:00 AM Eastern while the clocks are on summer time, and 10:00 AM again in winter. The script does not correct this. Reason: a correction needs one time zone, and the CRM's users have several; and a correction would change the order of two timestamps on the night of the change. The weekday does not change, except for a time within one hour of midnight Eastern.
3. **Counts by calendar period change through the year.** A count such as "sessions this month" or "contributions this fiscal year" changes as the dates cross a month's or a year's first day. The trainer's guide cannot name such a count.
4. **The trainer's guide may not name a calendar date or a clock time** for a session or an event (ruling AB7's accepted cost, widened here to clock times).

## 6. How the script was checked

1. Tests on the statement the script builds, against stand-ins for the database (`tests/test_sandbox_date_shift.py`).
2. One run of the whole script — capture, restore, shift — against a real MariaDB database of invented rows, in a throwaway container on Doug's desktop computer, with no network. The same test file holds it; it runs only when asked (`CBM_SHIFT_DB_TEST=1`).
3. That run proved on a real database: one week adds seven days to a date and to a date-and-time; a listed column is untouched; an empty date stays empty; a second run does not add a second week; a failure half-way leaves every date as captured.
4. That run found one fault, since fixed: the database refuses outright to add days to a date so late that the result would pass the year 9999. The script now leaves such a date as it is.
5. Not checked anywhere: the script against a real copy of the CRM's own tables. The plan's task 5, step (m), is that proof.

## 7. What a read of the live field list must confirm before task 5

Every column name in this document is worked out from the CRM's naming rule (`goToMarketDate` becomes `go_to_market_date`). The rule is confirmed by the two columns the read of 12-16-26 named (`go_to_market_date`, `invitation_sent_at`). No other column name is confirmed.

The confirmation is one command: the new script's dry run with the option, on the Association's CRM server. It runs select statements only, and it prints every column it would shift and every column it would leave alone.

1. The dry run's "would leave alone" lines name `contact.c_birthday` and `c_client_profile.formation_date`. If either is missing, the column has another name and the list in the script must be corrected before the shift is used.
2. The dry run names `c_network_standard` columns as left alone, or the table does not exist there.
3. The dry run's "would shift" list is read once against section 3. Any date column that is a fact, and is not in section 3, is added to the list.
4. The dry run does not say "not InnoDB". If it does, the shift refuses to run and the table's storage must be looked at first.
5. The dry run names no table as "in the manifest but not in the dump".
6. Whether the Association's CRM holds the grant record types, and which of the CRM's built-in tables hold rows.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 17:54 | Claude (Claude Code, helper) | First version. Proposal for Doug's review: the rule, the leave-alone list, every date field found in the repository, what the shift does not move, what a trainer sees, and what a live read must confirm. |
