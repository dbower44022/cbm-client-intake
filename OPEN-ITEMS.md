# Open items to address

Running list of known issues and pending decisions that don't belong to any
single feature doc. Add new items at the top of their section with the date
found; move resolved items to the bottom with the resolution date.

## Needs a fix / decision

175. **Two small improvements to Resources** (12-27-26 01:45; found in the members' check at the Association, 158.17). (1) Publishing a new version starts with an empty *What is inside* while the assistant is off; it should start with the previous version's summary, for the committee to correct. (2) *Put on our list* says the resource "will show under Our chapter"; a resource the chapter made is there already. The words should say what changes (`resources/frontend/committee.js`).

174. **The members' guides do not say where a client's phone number is shown** (12-26-26 23:30; found while testing help, 158.15b). Neither model could answer *What is the phone number of my client?*; there is no guide of Client Management's record pages among the help assistant's (`helpdesk/agent.py`, `GUIDES`). To write: a short guide of the client record, and its row in that list.

173. **Report 89AC4FDB from Cleveland: a mentor's preferences, and F1** (12-25-26 12:38). (1) The reporter, choosing a mentor in Client Administration, did not find the client stages the mentor prefers. They are there: *Business stages they prefer*, in *Mentoring now* of the mentor's window (looked at on production; the CRM holds the field for all 39 mentors), and easy to miss. The client's stages (`Account.cBusinessStage`) and the mentor's (`mentorBusinessStagePref`) are two lists that share only Pre-Startup, so the two cannot be compared for every client. The free-text Client Preferences is not in Cleveland's CRM (`crm-plans/field-additions.json`, #127). **For Doug:** 173.1, what Client Administration shows. (2) **A fault, seen on production:** F1 over an application's own window opens Help behind it. `adoptOverlays` in `frontend/shared/dialog.js` takes every window on the page into the shared pop-up, also one that was open before it. Every page with such windows has it. **Closed 12-26-26:** both in 0.524.0, live and seen at Cleveland; the report answered and fixed; Client Preferences and Go To Market Date in Cleveland's CRM (also closes that part of #127); the news item to the mentors is scheduled for 01-04-27 8:00 AM.

172. **Four reports from Cleveland on the production central system** (12-24-26 10:18): 1E89EB6C, Chapter News still says 1 unread after the item is read; C5A54BCE, Home on Server Administration closes the tab; DF4D2A91, the activity form does not change for an event or a success story (confirmed, "It stops my work"); 6B99CAD4, a client's days without contact are too many (likely cured by #164). A helper works on `fix/172-cleveland-reports`; answers to the reporters go out only with Doug's yes.

171. **Two older faults in the report form and its lists** (12-23-26 23:35; found while building #169). (1) After *This is my problem too*, the form says the report can still be sent, but Send answers "This report is saved" and sends nothing; every chapter. (2) At 400 pixels the grids of *My reports* and Central services break words every few letters; the shared grid. (3) The public page `/webinars/` scrolls sideways by 48 pixels and its heading sits off centre (`.pub__hero`, `events/public_frontend/public.css`). All three are repaired in 0.521.1 (12-24-26 01:27). **Left:** (4) grids with no scrolling box still break words at 400 pixels (the Client, Partner and Funder lists and a record's Sessions, the activity page and History, Login faults, System Settings, Analytics' Manage lists, Account health); (5) the Workspace Directories' box is 6 pixels wide at 400 on a local copy, older; (6) an event's picture shares the class of the banner, so it has a navy frame. Told to Doug with #158: a mentor who forwards a client's resources email sends a link that does not work, and a screenshot can still show one.

170. **Automatic verification and resolution of reported defects, in central services** (12-23-26 15:50; Doug, 12-23-26 15:47, as the session "Automatic defect verification and resolution system" reports: "I would like to design an automatic defect verification and resolution system into the new central services for reports."). Name `170-defect-resolution`; the plan comes on `design/170-defect-resolution`. Overlaps #169.

169. **The Association reports to production central services, with a Production / Testing mode per person** (12-23-26 13:18; the session "Cleveland defects in Central Services", which reports Doug's "yes" to writing the plan). Name `169-central-modes`; the plan comes on `design/169-central-modes`. **12-23-26 22:31:** handed over by Doug, plan 1.0 (`prds/169-central-modes-plan.md`): no mode; each report asks for its destination, Production or Testing.

168. **Faults from the tester sitting of 12-23-26** (12-23-26 06:33; `coordination/sittings/2026-12-23-report.md`; 35 of 40 checks passed, 3 failed on one fault, 1 partly run, 1 not run). Being repaired: (1) on the three figures pages, a panel with a stored stamp pushes Other actions ▾ out of the panel at 700 pixels, and at 420 in Ambassador Review (#124; before its switch goes on); (2) the New contribution window's "Please complete" message opens behind the window; (3) a false "needs at least one Include group" message after each new dynamic list; (4) a link name shown as `People&#039;s company entries`; (5) an export from a figures page is not recorded in the action history (HTTP 400, field `record`). Not being repaired yet: (6) Sally Sponsor's Reminders and History messages are #153.2, waiting on Doug; (7) CRM defaults read as answers nobody gave ("CBM Email", "Accommodation and Food Services", "Felony conviction: No"; cause inferred; see #130.10); (8) the Association's public forms offer "CBM Email" and "CBM Client or Volunteer"; (9) saved filters outlive the nightly reset, so a guide's counts can read low; (10) the training guide's step 5.2.5 names an email reminder that no longer exists (#138, #164). (5) and (1) are repaired on `feat/168-figures-pages` (`7b51d3f4`); the same cause had refused every Analytics history row, on every system. (11) Submission Admin's "Request status set to …" is refused the same way: `CInformationRequest` is not among the record types the CRM's action log accepts (read 12-23-26 06:41 at the Association and Cleveland); the repair is one more record type on each CRM, by `scripts/migrate_actionlog_record_entities.py`, with Doug's go. (12) Found 12-23-26 by a test: in Funder Management, *New contribution* pressed before the tab has loaded opens a window with no fields, and *New grant* pressed that early says that grants are not built in this CRM; older than this work, for the next release (`openContribEditor`, `openGrantEditor`). During the sitting Marketing Management was off at the Association for about 70 seconds by the tester's mistake, put back at 11:31 UTC; the web log shows no error in that time.

167. **A session saved with a past date by mistake** (12-23-26 01:48; through the session "Date picker month selection in engagement"). Ask before saving a past Scheduled session; the year on Overdue reminders over 90 days old; the read-only check at Cleveland is done, five to look at. `coordination/kickoff/167-past-session-dates.md`. Released in v0.517.1, live at the Association and Cleveland 12-23-26 10:07. Owed: the question seen on the Association; five sessions at Cleveland corrected by those who know them (Doug has the list).

166. **The look of the home page's Reminders** (12-23-26 01:32; Doug's approved drawing). `prds/166-reminders-look/README.md`. Live in v0.516.0 at the Association and Cleveland (12-23-26 01:46). Owed: a look on a real phone. A session's day in a reminder is the UTC day, so a session at 8 PM in Cleveland shows the next day's date; the fix needs the chapter's time zone.

165. **Fault: no date box let a member choose another month** (12-23-26 00:16; Doug, through the session "Date picker month selection in engagement"). Since v0.436.0 a month arrow redrew the calendar with itself inside it, so its own click read as a click outside and closed the calendar. Repaired in v0.514.0. Owed: the arrows pressed on a live system; the chapters get it with the release of 01-04-27. **12-23-26 00:30:** seen live on the Association: the arrows work in both date boxes.

164. **Dismissing reminders and alerts on the home page** (12-22-26 22:52; Doug). Kickoff `coordination/kickoff/164-dismiss-reminders.md`. **12-22-26 23:58:** plan `prds/164-dismiss-reminders-plan.md` handed over (DR1 to DR22, seven tasks); building. **12-23-26 00:30:** tasks 1 to 3 live (0.513.0, 0.514.0); the Association's check passed, both switches left on there. Not seen live: the 300% row after a dismissed 200% row; a shared staff queue; an email from Gmail moving the date. Small points: "Show 1 more clients to contact" should read "client"; after *Save without inviting* the pop-up stayed about 2.5 seconds with no message; at 420 pixels, and in Next session, a calendar opens partly below its pop-up. **12-23-26 01:16:** tasks 1 to 5 live (0.515.0); the client reminders on at Cleveland by 01:09. **Partner and funder reminders would show nothing at Cleveland:** the rule counts status Active only, and there the partner status has no Active (45 partners: 21 Meetings Held, 11 Candidate, 1 Proposal Sent, 12 empty; choices Meetings Held, Proposal Sent, MOU/Contract Sent, MOU/Contract Signed, Inactive, Candidate) and all 5 funders have an empty status. Asked as 164.4. Left: 6 (guides), 7 (retire).

163. **Fault, to prove: a refused conversation summary is marked done for good** (12-22-26 18:13; from the session "Cleveland feature flags", by reading `comms/summarize.py`). When Anthropic refuses a request, the conversation is marked Uncertain with `summarizedAt` set and is never tried again. Summaries went on at Cleveland's production on 12-22-26 about 18:10 with a backlog of 5,204 conversations, 20 a pass. **12-22-26 18:18:** proved by test (16 kinds of failure) and repaired in v0.512.4: only a real answer marks a conversation; a failure for everyone stops the pass and waits. Owed: on Cleveland's production a count of the conversations marked by a failure (`scripts/reset_failed_summaries.py`, a dry run), then Doug's go for `--apply`. **12-22-26 22:56:** counted on Cleveland's production: 0 marked by a failure; `--apply` is not needed. For Doug: a setting to leave out old mail, and a monthly budget (none today; the backlog costs about $40 to $120); a check of a model's name on save (`analytics_agent_model` "opus" makes every question fail); a readiness line for summaries.

162. **Fault: awaiting-reply marks can fail on a long list** (12-22-26 16:13; Cleveland's web log, 12-22-26 21:08:25 UTC, from the session "Cleveland feature flags"). "awaiting-reply enrichment failed: list CCommunication failed: HTTP 414". Inferred: `comms/service.py` puts every conversation id in the address, too long for a list with many conversations, so no row gets its awaiting-reply or bounced mark. A helper started, with #161. **12-22-26 16:23:** proved in code against a stand-in server and repaired on `fix/162-long-lists` (`24af6018`, on 0.512.2; 2,401 related tests pass), with every other unbounded list of ids, through `core/long_lists.py`. It hits a Client, Partner or Funder Management list, or one record's Communications tab, with more than about 158 conversations; My Email and Reminders never. In the code since v0.157.0 for the lists. The Directories' search has the same risk with several words; repaired there too (`906b6d38`), in v0.512.3.

161. **Two small points from Cleveland's web log** (12-22-26 16:06; the session "Cleveland feature flags"). (1) The browser notice "ResizeObserver loop completed with undelivered notifications." is recorded as a script failure by `client-error`; to filter in `busy.js` or the endpoint. (2) One mentor profile on Cleveland's CRM is linked to a Contact that no longer exists (404); not from today's changes. To diagnose, read only: which records still point at it, and what that member sees; the member's name is kept out of this public file (search the web log for the 404). **12-22-26 16:23:** (1) repaired on `fix/162-long-lists`; the notice is harmless. (2) still to diagnose.

160. **Fault: the public recordings library is empty** (12-22-26 15:01; found by the session "Cleveland feature flags"). Cleveland's `/api/events/recordings` answers none, although 12 held events are ticked to show and carry a recording link. Inferred: `visibility.needs_join_link` (ruling D3-1, v0.277.0) hides a public online event with no join link, and is applied to past recorded events too. The Association answers none as well. **12-22-26 15:06:** the cause proved in code and by test, repaired in v0.512.2. Owed: read `/api/events/recordings` at Cleveland (12 expected); Doug's look at the words "Awaiting recording". **12-22-26 22:56:** live in 0.512.4; Cleveland's address answers all 12.

159. **The role scripts are refused by EspoCRM 10** (12-22-26 14:38; met on Cleveland's production, first in #115). "Bad field-level data. Should be object.": a role saved with its empty field rules as lists is refused whole. `scripts/grant_sponsor_session_access.py` has the repair (`object_field_data`); `migrate_evaluation_roles.py`, `migrate_feedback_roles.py`, `migrate_ambassador_roles.py`, `migrate_contact_detail_roles.py` and, by reading, `migrate_assignment_decline_roles.py` do not. To repair before the chapter release of 01-04-27. **12-22-26 14:45:** repaired on `fix/159-role-scripts` (`d77ad497`, on top of #89's branch): 14 Python scripts had the fault; every role save goes through `save_role` in `scripts/espo_admin.py`, and a test holds it. `remove_google_integration.sh` could cause the fault (it turned empty objects into lists) and is repaired; dry-run it before its next use. Three credential guards added; all in v0.512.1. Left: a named credential file may still have its user name, password or key completed from the environment. Owed: the first real run against an EspoCRM 10. **12-22-26 14:59:** proved: `save_role` saved CustomAppAPIRole on Cleveland's EspoCRM 10 through the Chapter News script (inferred from its clean apply and dry run).

158. **The Resources feature: its technical design** (12-22-26 13:02; Doug). Requirements RS1 to RS23 at https://claude.ai/artifact/18Th6GoyYNknzFfyjx8RvU; kickoff `coordination/kickoff/158-resources-design.md`. On *Next ideas* (PI7). **12-22-26 23:53:** the plan handed over; task 1 done: `prds/158-resources-requirements.md` 0.4, word for word but for RD7 and RD8. Older wording left in it for Doug: "Where we stopped" names RS1 to RS7 only; the starting limits are settled by RD6; RS5 and the retiring line speak of a chapter's copy, which RS20 replaced; the central review screen does not name the administrator's monthly limit (RD7). **12-23-26 19:02:** *Resources backup copy — secret key* and *Resources file storage — secret key* are easily mixed up; it happened during the set-up, in spite of the runbook's warning: give the backup rows a heading of their own, or a name that starts differently (task 5).

157. **Set up the Association for the Submission Admin course** (12-22-26 12:58; Doug). After #156; kickoff `coordination/kickoff/157-submission-admin-course.md`. **Read 12-22-26 13:18:** shared mailbox info@mentorsassociation.org; near-duplicate hold 86,400 seconds; the template InfoRequestReply does not exist on the Association; `prds/156-training-mail-plan.md` section E is wrong that MentorAssignmentNotice does not.

156. **Set up the Association for the three Marketing courses** (12-22-26 12:58; Doug). A training Constant Contact account, a training mail domain and inbox, a narrow sending exception, seeded records; kickoff `coordination/kickoff/156-marketing-courses.md`. **Read on the Association 12-22-26 13:18** (tester, read only). Constant Contact: connected as "Doug" since 12-05-26, *Mailing list sync* and *Campaign list copies* on, a push every 24 hours and at each worker start; the last, 12-22-26 17:56 UTC, had an audience of 0, and the list "Event notices" holds 0. Whose account it is: asked as 156.2. All features of point 5 are on except *Personal outreach to leads*. *Campaign list fields* is empty, so email domain is not a condition. Mark Marketing is on the Analytics Admin and Marketing Admin Teams; Partner Management and the Contacts directory refuse him. "Opted-in prospects (Engaged and later)" is empty and is what Promote this event starts with. *Hiring Your First Employee* is past (12-17-26), registration closed. He sees a lead's link code, never a contact's.

155. **Enter one lead by hand in Marketing Management** (12-22-26 12:57; Doug). On *Next ideas* (PI7); kickoff `coordination/kickoff/155-new-lead-by-hand.md`.

154. **"My partners" and "My funders" filters on the Partner and Funder Management lists** (12-22-26 12:57; Doug). On *Next ideas* (PI7); kickoff `coordination/kickoff/154-my-partners-filter.md`.

153. **Set up the Association for the Partner and Funder Management courses** (12-22-26 12:57; Doug). Configuration and reporting only; a tester started. **Read on the Association 12-22-26 13:09** (tester; no switch changed). The four features are on. **Grants cannot be used:** the CRM has no CGrant, CGrantDeliverable or CGrantReport (`scripts/migrate_grant_schema.py` would make them; it sets no role permission); asked as 153.1. Sally Sponsor (ordinary member) adds, edits and cancels a contribution; Partner Manager adds and ends a contact. A Cancelled contribution is left out of *Total received* on the Contributions tab; the Overview's *Total contribution* is a stored field nothing recalculates ($63,700 at Harrowgate, pledges included): a course should use *Total received*. Funder status exists (Prospective, Active, Lapsed, Ended), empty on all six funders. Sessions: Cuyahoga 5 and Harrowgate 4, all Completed. Primary contacts: Terrence Boyd; Eleanor Harrowgate. Threads: *Spring referral cohort* is Sandbox Contact, Joe Mentor, Sandbox Contact, Joe Mentor; *Renewal of the 2027 grant* is Joe Mentor, Sandbox Contact, Joe Mentor. *Training sign-ins*: `scripts/add_training_signin.py` adds one role and keeps the others, asking for that password at a prompt; `Analytics author` and `System Management` are missing too. **Faults seen:** the contribution form's labels are not tied to their boxes; the second contact's Other Actions menu opens past the window's bottom and hides End on this record; Harrowgate's History, read as Sally, cannot read the CRM's own changes and lists no contribution save; Sally's home page Reminders cannot read some items. **Update 12-22-26 13:36:** the labels, the menus and the unrecorded contribution, grant and deliverable saves repaired (`64774393`, in 0.512.0). The other two are role rights: the Sponsor Manager Role lacks `CSponsorProfile` stream `all` and `CMentorProfile` read `all`, which the Partner Manager Role's equals have (the Association read today; Cleveland in the role copy of 12-19-26; Boston and Lakeside not read); asked as 153.2. Inferred: she cannot send email from a funder record without the second.

152. **Prepared training records for three training courses, then a new clean copy** (12-22-26 12:57; Doug). On *Next ideas* (PI7); kickoff `coordination/kickoff/152-training-records.md`.

151. **Spreadsheet exports write text as text** (12-22-26 12:44). Every CSV export goes through one shared function; released in v0.511.1 (12-22-26). Owed: one look at an exported file in a spreadsheet program. `scripts/export_client_contacts.py` (untracked, on Doug's computer) writes its own file and is not covered.

150. **Faults seen in the tester sitting of 12-22-26** (12-22-26 10:20; `coordination/sittings/2026-12-22-day-report.md`). (1) Client Administration, Review Mentors: a mentor over their limit (6 active clients of 5) shows Available "Unlimited", because the page reads -1 as no limit (`assignments/frontend/app.js` about line 1598). (2) Mentor Administration's Update Mentor Status names the "@cbmentors.org mailbox" on every chapter's system (`mentoradmin/frontend/app.js` about line 792). (3) The list drop-down on a campaign's page has no label. (4) The message that refuses a training address names an Email tab for *Sandbox address domain*; the setting is in the Platform area. (5) To diagnose: the assignment email opens empty at the Association (inferred: the template `MentorAssignmentNotice` is missing there). (6) To diagnose: Partner Manager's Referred Clients tab shows 1 of the 4 clients Cuyahoga referred (inferred: it reads with the person's own access). (7) After an assignment, Last Assigned changes only on a reload. (8) Training data (12-22-26 10:27): the finished clients Marlow Pet Supply and Verdigris Ceramics each have a session scheduled ahead, because `scripts/sandbox/seed_training_data.py` (`seed_sessions`, `refresh_upcoming_sessions`) does not skip a Completed client; to fix with the next clean-copy night, never a night of its own; the trainer's guide then changes at 5.2.9, 5.2.9a and Stop 5. **Update 12-22-26 10:29:** (1) to (4) and (7) repaired on `fix/150-sitting-faults`. (5) The template is there; Kitty Cat's roles may not read it (the Client Assignment Role has no template access, the Mentor Role only its teams' templates, and none has a team); Cleveland's captured roles of 08-31-26 read the same. A new chapter's template is made with an empty body (`scripts/rehearsal/apply_api_half.py`): to fix whichever way 150.3 goes. Doug's choice: 150.3. (6) The tab reads engagements as the person; Doug's choice: 150.2; the *Clients referred* figure on a partner's Analytics tab probably has the same fault (inferred). Left alone: `training-courses.md` line 195 ("Email group"); My Profile's website preview and Client Management's sample emails name Cleveland; a mentor with no limit shows Max Clients "-1". **v0.510.1 (12-22-26):** (1) to (4) and (7) released on Doug's 150.1; seen live: owed.

149. **Email a new mentor's temporary password to them: to be designed** (12-20-26 23:32; opened 23:33 at Doug's word over PI7). When Mentor Administration creates a new mentor's Google Workspace mailbox, email the temporary password straight to the mentor's personal email address (the mailbox's recovery email), sent from the shared mailbox, instead of showing it in the status window for staff to copy and pass on; the window says it was emailed and to which address; an email to a sandbox-domain address is stopped by the existing guard. Changes the standing rule that a human relays the password. Topic 146's Mentor Administration course (section 3.4) assumes it. Kickoff: `coordination/kickoff/149-temp-password-email.md`. Plan to come: `prds/149-temp-password-email-plan.md`. **Update 12-21-26 (v0.508.4):** design handed over 11:29 (TP1 to TP6, five tasks); task 1 (`scripts/count_missing_recovery_email.py`, read only) released; task 2 (the lock everywhere) built, its release asked (149.3); task 3 being built. Counts owed per system, each with Doug's go. **Update 12-21-26 (v0.509.0):** tasks 2 to 4 released on Doug's 149.3: the chapter email lock everywhere (`CBM_EMAIL_LOCK` removed); behind `TEMP_PASSWORD_EMAIL` (off) the emailed temporary password and Send a new temporary password, with My Profile keeping Google's recovery email in step. Open: 149.4, 149.5; task 5 (the live check with a real mailbox, the guides, the root CLAUDE.md rule). **Update 12-21-26 (v0.509.2):** Doug's 149.4 and 149.5 released (switched off). Owed: the live check (address asked as 149.8).

148. **Values the Association's system still lacks** (12-20-26 22:59; from item 131, closed on Doug's answer 000.10). Blank at the Association's System Settings: who receives the login-fault emails; who else is on the Analytics Admin Team; the keys for meeting transcripts, text messages, postcards and the video library. Filled in when a feature that needs one is next worked on. Until then those features, and topic 140's transcript choice, are untried on the test system.

147. **Leftovers of item 133, moved when 133 closed** (12-20-26 22:51; Doug's answer 000.6 closed 133). Three things carried over, each still to be decided or looked into: (1) for Doug, whether the delivery worker writes its heartbeat during its first long pass after a deploy, since a four-minute silence after every deploy can hide a worker that has stopped (item 133, part (8)); (2) for Doug, the nine buttons disabled while their request runs (Documents Upload, Archive/Restore, Upload, team Save, Save, Email Setup Save and Test connection), against his rule that a busy press answers with a message and a button is never greyed out; (3) the draft autosave gap named in item 133's update of 12-18-26, whose description must be recovered from the 12-18-26 sitting before it can be worked. (4) Seen 12-21-26 04:01 UTC on the Association: Client Management → a client contact → Emails → Correct → Save correction closed the pop-up with no message, and the grid kept the old address until the page was reloaded (the save had stored). (5) Cleveland's nightly Google Workspace test reads Calendar "Not checked — switched off" and lists no calendar scope, because it runs in the delivery-worker, where the web-only `GCAL_EVENTS` is not set (`integrations/checks/google.py` `_calendar`, `scope_needs`); calendar events do work. Fix: an override both processes read, or the nightly test treats web-only switches as on. (6) 17 of Cleveland's Scheduled sessions created 12-07 to 12-19 have no calendar event; cause unknown. (7) Client Administration's `.modal-card` (`assignments/frontend/styles.css`) has no height limit, the flaw repaired in Mentor Administration in 0.508.3. (8) Mentor Administration's pop-ups break UI-18: a click outside closes them; the unsaved-changes pop-up opens over the Edit pop-up instead of in its foot; `doSave` disables Save. (9) For #136, Doug to decide: a Contact made by a public form after the contact lists went live has its email and phone only in the CRM's own fields, so the Edit pop-up reads "No email address yet."; fall back to those fields, or have the forms create the entries. (10) For Doug: a mentor's Feedback tab shows each response's own score (for example 8) and its Needs follow-up flag, though no averages or totals; `feedback/CLAUDE.md` says mentors see no figures (seen 12-22-26, T-12-22-2). Intended, or hide the score from mentors?

146. **Training mentors get no Google mailbox and no welcome email: to be designed** (12-20-26 22:43; opened 22:45 at Doug's word, "Open the training-mentor topic now", over PI7). On a system whose Sandbox address domain is set, Mentor Administration never creates a Google Workspace mailbox for a mentor whose personal email is on that domain; Accepted-Provisional skips the Google lookup and create, says so in the status window, and still moves the mentor to Provisional; a CRM login made at Approved or Active sends no welcome email; Update Mentor Status reports a training mentor, not a missing mailbox; a future temporary-password email to a training address is stopped by the existing sandbox guard (`core/sandbox_addresses.py`). Doug chose this in chat on 12-20-26 so the Mentor Administration onboarding course can have each trainee save their own applicant at every stage. Kickoff: `coordination/kickoff/146-training-mentors.md`. Plan to come: `prds/146-training-mentors-plan.md`. **Update 12-20-26 (v0.507.0):** tasks 1 and 2 released behind `TRAINING_MENTORS` (off). Next: the switch on at the Association (go and report), the live check with Doug's look, then task 3 (the course). #107 note (plan, design item 8): training mentors' logins send no welcome email. **Update 12-21-26 (v0.508.2):** the set-up window, its banner and its still-working line name a training mentor ("Setting up a training mentor", "… a training mentor's login"), Doug's answer 146.3. Next: seen live on the Association, then task 3 (the course). **Update 12-21-26 (v0.508.3):** Mentor Administration repairs from the course walk released (the saved values shown at once; no false unsaved-changes pop-up; pop-ups scroll). Next: seen live; the course corrected (2.3, 2.5) and read by Doug. **Closed 12-21-26 (v0.509.1):** the Mentor Administration course 1.0 released on Doug's 146.4. Step 3.4 changes when #149's emailed password is switched on (tracked in #149).

145. **A tool for creating and editing training courses: to be designed** (12-18-26 19:10; Doug: "I need to start a new topic: designing a tool that can be used for creating and editing training classes"). Today a course is a folder of files under `training/`, changed only by a developer session and a release. Kickoff: `coordination/kickoff/145-course-editor.md`. Plan to come: `prds/145-course-editor-plan.md`. **12-19-26 02:29:** tasks 1 to 5 and 7 released in v0.504.0, dark (`CENTRAL_COURSES`, `COURSES_FROM_CENTRAL`): stable step keys (`{#key}`), one picture per step, courses held on the central system with Trainer and Course approver roles (migration 0071), chapters serving the central set with a fallback (0072), the editor and approval, the write-back script. The course page now stacks at narrow widths (a live fault, repaired). Task 6 being built; task 8 after. Found: the Business Evaluation demo course has 30 steps missing a line (cannot be published from the editor until filled). Live steps in `prds/145-course-editor-central-rollout.md` 0.2. **12-19-26 02:46:** tasks 6 (Review this draft; off until `COURSE_REVIEW_MONTHLY_BUDGET` is set) and 8 (`course-editor-guide.md` 0.2, draft for Doug; `training-courses.md` 4.0) added to v0.504.0; all eight tasks built. The Publish pop-up warns that a change of onboarding choice, or an onboarding course's first publish, waits for approval. Owed: Doug's look at a picture step (145.4), at the editor and at the guide; the live steps in the rollout plan; a tester walking the guide on the Association's test central system. **Update 12-19-26 18:26 (v0.505.0):** step 1 at the Association (145.6): the courses switched on 11:22, the dry run matched (9 courses, 2 test courses left out); the import refused because the script did not read System Settings, nothing written; fixed in 0.505.0 (`scripts/import_courses_to_central.py` loads the overrides). Next: the import under the same go.

144. **Testing gets its own role and standard** (12-17-26 14:52; Doug's ruling, 12-17-26: a tester checks every runbook's links and names before Doug sees it, runs live checks itself with Doug answering only yes or no, batches owed checks into one test sitting a day, and signs in from a credential file outside git through a sign-in script, so no session reads the file and Doug is not asked to sign in). **Done:** `coordination/tester.md` revision 0.1 (draft for Doug's review), its account table taken only from `training/association-training-guide.md` 0.3 section 4; a line in `coordination/README.md`. **Owed:** Doug's review of `tester.md`; the design of the credential file and the sign-in script (how a browser is signed in without the session seeing the password; where the file lives; who writes it), kickoff `coordination/kickoff/144-tester-role.md`; then its build; the guide to name the administrator and real-mailbox test accounts. **Update 12-17-26 16:05:** the design is finished (`prds/144-tester-role-plan.md` 1.0, rulings TR1 to TR5, four tasks) and handed over by Doug ("144 is ready."). Task 1, browser, with a helper. Stops: Doug stores the six passwords with `set_credentials.py` in his own terminal; his go for task 2's `--apply`; three gos for task 3 (registration, his own approval, the password script); his review of `tester.md` (task 4). **Update 12-17-26 16:27:** task 1 live check passed (the tester signed in as all six training people on its own; Doug stored the passwords 16:15). Task 2 applied with Doug's go 16:26: `tester.admin@bma.test` (Tester Admin, Admin, no team or role) created on the Association's CRM, password in the credential file, a CRM sign-in with it succeeded. Task 3: Tess Tester's registration being submitted with Doug's go; next his own approval, then the password script. **Update 12-17-26 (v0.502.0):** tasks 1 to 3's tools released (`scripts/tester/`; Playwright in the dev group, not in the deployed image). Task 3: Tess Tester's registration arrived (Candidate); Doug's own approval next (runbook https://claude.ai/artifact/WmLabqvG9ffi5et18mLA5Q), then `set_member_password.py`, then `read_mailbox.py --check` (the read-only calendar scope probably needs adding in Google Admin). Then task 4, `tester.md`. **Update 12-17-26 (v0.502.1):** the tester's browser gains `press`, `scroll`, `attrs` and follows a new tab. XX Practice deleted by Tester Admin 16:37 (#122 (c)). The tester's sitting of 0.502.0 found the Login faults list hidden at the Association (the daily login-fault check is off; Doug asked). **Update 12-17-26 (v0.503.1):** Doug approved Tess Tester (all steps passed); her password replaced by `set_member_password.py --apply` with his go, a CRM sign-in with it accepted; he added the read-only calendar scope; `read_mailbox.py --check` reports both scopes granted and a read listed her mail. The CRM's own welcome email to her had not arrived (inferred: the Association's outgoing CRM mail is blocked, #131). Task 4: `tester.md` 1.0, approved by Doug ("release it and drop the word draft"); `helper.md` 0.2 rule 3 lets a brief name a coordination file. All four tasks done. **12-18-26 23:43:** the tester's browser gains `width` and `drag` commands (v0.503.8), for 123's narrow widths and 135's saved column widths.

142. **The Association's system: test records removed, a new baseline, the nightly reset armed: to be designed** (12-16-26 02:10; Doug: "remove the test records from the Association's system, capture a new baseline, and arm its nightly reset, including whether the reset clears the applications' own database."). The design session decides what is test data, what the baseline holds, and whether the reset returns the applications' own database too. Kickoff: `coordination/kickoff/142-association-baseline.md`. Plan to come: `prds/142-association-baseline-plan.md`. It meets #87 (test records), #131 (the Association's readiness), #138 (the trainer's guide's counts and its demonstration rely on a baseline and a restore) and #136 and #140 (record types and fields added to the Association's CRM since the last baseline). **Update 12-16-26 17:29:** the design is finished and Doug handed it over 12-16-26 17:27. Plan `prds/142-association-baseline-plan.md`, rulings AB1 to AB8, drafts D1 to D4, seven tasks: reset-guard, reset-hold, date-shift (one after another, code, released dark), run-sheet (beside them; needs Doug's leave in words for the administrator sign-in, dry runs only), clean-night (the live evening, a go before each lettered step), arm (09:00 and 10:00 UTC), baseline-docs (the trainer's guide of #138 revised to the new baseline). Task 1, reset-guard, is with a helper (branch `feat/142-association-baseline-reset-guard`). For the coordinator, from the plan: the Association's CRM server runs its database from an image with no fixed version (read live 12-16-26, not yet an item of its own); the root `CLAUDE.md` says the Association's CRM does not reset nightly, which task 6 makes untrue; the CRM database's root password was printed into a helper's transcript on Doug's desktop computer and is not replaced (AB8, his ruling). **Update 12-16-26 17:55:** tasks 1 (reset-guard) and 2 (reset-hold) are built and released dark in v0.496.0; task 3 (date-shift) and task 4 (run-sheet; Doug's leave for dry runs with the administrator sign-in given 12-16-26 17:36, "yes") are with helpers. The plan's fact 4 is wrong: the arming switch `SANDBOX_NIGHTLY_RESET` is on the System Settings page ("Nightly sandbox wipe"); it cannot arm the worker (only the worker's environment does; the page can only disarm), its help text overstates its check, and the page can show on while the worker is unarmed. The Association worker's log of 12-16-26 shows the reset unarmed. Owed: after release, the worker's start-up line reads "NOT armed" and a dry run of `reset_app_tables` in the web container; Doug sets and clears the hold once and confirms its wording, the YYYY-MM-DD form and the UTC date. Known and accepted for now: the two halves can disagree on one night in three cases (the web service unreachable at 09:00 UTC, the hold changed between the halves, the settings unreadable at 10:00). **Update 12-16-26 18:00:** task 3 (date-shift) is released dark in v0.497.0; Doug approved the leave-alone list 12-16-26 17:58 ("approved"): never shifted are a contact's birthday, a client business's formation date, the network standard record and any column named for a birth; everything else shifts, created and modified dates included. Accepted: each date swings through one week; no summer-time correction (a 10:00 AM session reads 11:00 AM in summer); task 7's guide names no clock time and no count by calendar month or fiscal year. Task 4's run sheet (revision 0.1) is in the release; it found eight repairs needed before task 5 (R1 the "XX Practice" template has no deleting script; R2 the receipt purge refuses the Association; R3 the manager teams are not remade and Sponsor Manager Team is empty; R4 `reset_app_tables` has no command; R5 the census script is in a temporary folder; R6 Mark Marketing's place in Analytics Admin Team; R7 the applications' role may not create a presenter; R8 two dry runs never report nothing left). A helper builds R1, R2, R4, R5 and R8 and proposes R3, R6 and R7 for Doug. For Doug: whether the new baseline holds his own sign-in in Marketing Admin Team. Not verified live: the column names of the leave-alone list on the Association (the dry run with `--shift-dates` on its server, at task 5 step b). **Update 12-16-26 18:08:** v0.497.0 is live on both systems. The hold was set and cleared on the Association by a helper in Doug's Chrome (his go, "option a", 18:05), signed in as Admin: set to 2026-12-17, the health address showed it in force on the first read within seconds; `12-20-26` was refused and the stored value kept; cleared, the health address showed no hold. The setting is empty at the end but remains as an override of nothing (130 overrides, "Override both"); "Reset to deployment value" was not pressed. Found, to repair as small faults: the refusal shows the validator's wrapper ("1 validation error for Settings … errors.pydantic.dev") around the plain sentence; a successful save shows no message; in a search result a click on the highlighted words of a setting's name does not open its editor (seen three times, may affect every setting); the pop-up says "read by the both process"; the setting sits under Platform, Training sandbox, not Access & security; its neighbour is named "Nightly sandbox wipe" while this one says "nightly reset". Owed: Doug confirms the label and help text. **Update 12-16-26 18:36:** Doug chose ("b", 18:12) a shorter help text for the hold that leads with "Type the date of the last morning the reset should skip, as YYYY-MM-DD."; a helper builds it with the page faults. The run sheet's repairs R1, R2, R4, R5 and R8 are built on branch `feat/142-association-baseline-repairs` (run sheet revision 0.2), not yet released. Doug ruled ("a", 18:36) that on the clean-up evening the arming value `SANDBOX_NIGHTLY_RESET=true` is typed in front of the one command that empties the applications' record tables, for that run only, dry run first; the guard is not loosened and the worker stays unarmed until task 6. Still to be put to him: R3 (the manager teams after the restore), R6 (Mark Marketing in Analytics Admin Team), R7 (the four presenters), and whether the baseline holds his own sign-in in Marketing Admin Team. **Update 12-16-26 23:27:** v0.498.0 is live on both systems (the System Settings page repairs, the five run-sheet repairs, run sheet revision 0.2). Doug ruled 12-16-26 23:26 ("yes") that the manager teams are taken out of the clean-up evening: the Sponsor Manager Team and Partner Manager Team are item 111's unfinished feature, not the staff teams, and the fault found (the nightly pass cannot join a manager to a manager team, because that needs the administrator sign-in, which the worker is inferred not to hold) is recorded under #111; the new baseline holds those teams as the restore leaves them, and a new baseline is captured when #111 is finished. The coordinator decided, following ruling AB6, with no question to Doug: R6, `training_logins.py` gains Mark Marketing's Analytics Admin Team and a top-up that adds a listed team an existing training sign-in lacks and never removes one; R7, `enrich_training_data.py` makes the presenters and biography ticks as the administrator, with no change to any role; Doug's own sign-in keeps the Marketing Admin Team it has today, by one step in the run sheet. A helper builds R6 and R7. **Update 12-17-26:** run sheet 0.5 (released in v0.503.1): the worker is restarted alone (`doctl apps restart … --components delivery-worker`, from its help text); no push to `main` from step (e) to the end of (k). Doug read the run sheet and named 12-17-26 at 11:00 (which 11:00 being asked). Before the evening: the hand steps checked against the pages. **Update 12-18-26 00:02:** the clean night ran 12-17-26 from 22:12 (Doug's go at every step): steps (a) to (l) done; the new baseline captured 2026-12-18_045435 UTC; the old one kept at /var/lib/cbm-sandbox/golden-12-08-26 on the CRM server. Differences from the run sheet: Holly Check's four test records (deleted 12-08 after the old capture) came back with the restore and were deleted; XX Practice was already gone after the restore; Tester Admin and Tess Tester were made again (so the census counts 20 users, not 18); two receipts remade by the hourly sweep were deleted again just before the capture; the worker's phase D gave managers access 12 times and fails 12 manager-team joins every run (no provisioning sign-in on the worker, #111). Owed: step (m), the proof; task 6, arming; task 7, documents; the run sheet's corrections. **12-18-26 tester sitting: step (m), the proof, passed** (steps 1 to 13 and 15; Doug's go "142: go for the proof's reset."). Dry run named baseline `2026-12-18_045435`. The one-week shift moved 265 columns in 60 tables. The zero-week reset changed no date. 33 tables were emptied (117 rows). Demo links were put back (6 created, 5 lead codes, 1 import template). Step 15 compared equal. Step 14 found 1 receipt where 0 was expected. Inferred, not checked: the info@ poller's capture at 18:30 (row `f7773152`, info-email), after the emptying. Run sheet corrections: m14 expects 0 only if no mail reaches info@ between m12 and m14; hand steps section 7 says Status notes is hidden, but it shows once it holds a value. **New fault:** System Settings → Operations empties a job's Reason box after Dry run (`loadJobs()` redraws the cards), so the first Apply is refused, against UI-28. Next: task 6, arming; task 7, the documents. **12-18-26:** Operations' Reason box repaired in v0.503.7 (kept after a dry run; labelled; missing reason explained in a pop-up). **12-19-26 05:49:** the first nightly reset ran cleanly (CRM 09:00 UTC complete, date shift 0; worker 10:00 UTC cleared 88 rows); the tester found every 12-18 record back as saved. Small finding: each line of the CRM reset log is written twice. Next: Doug's stop (142.10), then the hold test. **Update 12-19-26 18:26 (v0.505.0):** task 7 released: the trainer's guide (approved, 142.11), `SANDBOX-RESET.md` and `demo-records.md` rewritten for the nightly reset; root CLAUDE.md corrected. The hold test's evening half done (hold through 2026-12-20; marker on Wally Walrus); the morning half owed 12-20-26. Found: no client session dated ahead in the baseline, and Halstead Print Works at Assigned; a seeder change and a new capture, asked after the hold test. **Update 12-21-26 (v0.508.4):** the seeder fix and the second clean night's run sheet released; the night runs 12-21-26 evening. **Update 12-21-26 (v0.509.2):** the second clean night done under Doug's 142.12, 142.14 and 142.15: new copy `2026-12-22_044404` (sessions ahead, Halstead Print Works Active, the support administrator kept); report `prds/142-association-baseline/second-clean-night-report-2026-12-21.md`. Owed: the morning's proof 12-22-26; `SANDBOX-RESET.md` and `training/demo-records.md` for the new capture; the run sheet's expected readings at g2, g4 and g11.

141. **Adding contact fields to a marketing list: to be designed** (12-16-26 02:08; Doug: "Adding contact fields to a marketing list."). He has not yet said which fields or where: columns on a list's members page, details carried to the mailing service, conditions for building a list, or details kept on the list's own record of a member. The design session gathers that first. Kickoff: `coordination/kickoff/141-list-contact-fields.md`. Plan to come: `prds/141-list-contact-fields-plan.md`. It belongs to the prospect marketing arc (`prds/prospect-marketing/rulings.md`, one session on that arc at a time) and meets #136, which gives a contact several emails and phones. **Update 12-16-26 17:29:** the design is finished and Doug handed it over 12-16-26 17:27 ("141 and 142 are ready"). The topic widened to marketing lists defined by any field with complex queries: plan `prds/141-list-contact-fields-plan.md`, rulings LF1 to LF11, six tasks one after another (connection, compiler, engine, builder, columns, rollout), all behind `CAMPAIGN_LIST_QUERY`, off by default. The application reads the CRM's own database directly, read-only, over the private network (LF4 to LF6). Task 1, connection, is with a helper (branch `feat/141-list-contact-fields-connection`); it adds an asynchronous MariaDB driver. Live changes owed on the Association, each alone with Doug's go: the read-only database user and grants; the port on the private address and the firewall rule; the two private networks linked; the application joined to the private network (a redeploy). Stops: his go before each; the probe's answer at System Settings; the comparison report (task 2); the builder on a local copy (task 4); the UI-37 sentence and the columns (task 5); each chapter in task 6. Lakeside is left out. **Update 12-16-26 17:55:** task 1, connection, is built and released dark in v0.496.0 (`core/crm_db.py`, seven settings, `scripts/crm_db_reader.py`, driver `aiomysql`). Checked by its helper against a throwaway local MariaDB and EspoCRM 10.1.5, never a chapter's. Not verified live: everything in `prds/141-crm-database-access-plan.md`. For Doug before change (a): the grants are stricter than the design plan (more tables and columns left out); the firewall admits the whole private network the application joins, not the application alone; a cloud firewall rule is probably also needed (inferred); change (b) takes the CRM's database away for some seconds; a database older than MariaDB 11.4 makes no certificate of its own; he carries the password from the server into System Settings himself (runbook owed). **Update 12-16-26 19:03:** task 2, compiler, is built (`campaigns/list_fields.py`, `campaigns/audience_sql.py`, the setting `CAMPAIGN_LIST_WITHHELD_FIELDS`, `scripts/compare_list_engines.py`), not yet released. Proven on a throwaway local EspoCRM 10.1.5 and MariaDB 11.4 with invented records: every worked-out table and column exists and is readable (615 fields, 392 links); 1,864 comparisons of the CRM's answer with the database's, the same after two corrections (a custom email or phone field; multiple-choice values holding `/` or an accent, now read with `JSON_TABLE`, which needs MariaDB 10.6 or later). Two deliberate differences from today: multiple-choice fields are read from the record's own column; "is empty" on a number no longer counts 0. Not verified: EspoCRM 9.3, any chapter's real records and saved lists. Found: `campaigns/audience.py` `_labels` reads the CRM's labels by the wrong key, so today's catalogue never shows the CRM's own labels outside its fixed list (repair in task 3). For Doug before task 4: "is not one of" leaves out blank values, and an email or phone condition matches any of a record's addresses, both as today. Next: his go for the four live changes on the Association, then the comparison report. **Update 12-16-26 23:35:** live on the Association, each with Doug's go: the server's `status` read (23:31: port published nowhere, MariaDB 13.0.2, encrypted connections accepted, private address `10.108.0.2`); change (a) applied 23:34, the read-only database user `cbm_reader` (169 tables read whole, 6 with secret columns left out, 21 never read; privileges read back as SELECT and USAGE; must connect encrypted). Record: `prds/141-crm-database-access-plan.md` revision 0.3. Owed: changes (b) the firewall rules and the port (the database is away for seconds), (c) the two private networks linked, (d) the application joined to the private network (a redeploy); then Doug enters the connection settings; then the comparison report. To read before b2: `/root/install.sh` on the server, which starts the CRM naming `docker-compose.yml` alone. **Update 12-16-26 23:44:** v0.499.0 is live on both systems (task 2, the compiler, dark). Change (b) was stopped by the coordinator before anything changed, although Doug had given his go (23:37): the CRM server's own command script, `/var/www/espocrm/command.sh`, runs every start, rebuild and upgrade as `docker compose -f docker-compose.yml`, which ignores the override file `scripts/crm_db_reader.py port` writes, so the port would close at the next `up -d` with no warning; the script's `status` check did not look in `/var/www`. Doug chose ("a", 23:43) to have the script repaired first; a helper builds it. Change (b) returns to him for a new go. **Update 12-17-26 00:35:** v0.499.1 is live on both systems: the port step of `scripts/crm_db_reader.py` now writes four marked lines into the CRM's own `docker-compose.yml`. **Change (b) is applied on the Association** (Doug's go, 12-16-26 23:57): the two server rules (23:58), the port on `10.108.0.2` with the database made again (00:33; the CRM's worker saw no failed call), the cloud firewall rule (00:33); port 3306 does not answer on the public address. Record: `prds/141-crm-database-access-plan.md` revision 0.5. Caution found: several ssh connections to that server inside a minute are followed by about ten minutes of time-outs on port 22 from Doug's desktop computer, cause not known (no ban in fail2ban, ufw allows 22); connect at most once every few minutes. Owed, each with his go: (c) the two private networks linked, (d) the application joined to the private network (a redeploy by `doctl apps update`, which he must ask for by name), then he enters the connection settings from a runbook page, then the comparison report. Not checked: whether the on-demand restore `~/.config/cbm-bma/sandbox.sh` puts back an older `docker-compose.yml`, which would drop the port. **12-19-26 05:49:** sitting of 12-19-26: the re-save of CRM database user was refused by the tester's permission check; asked of Doug (141.5). **12-19-26 10:18:** Doug's re-save (141.5) showed no message (the result goes to the blue band above the tabs; not seen). Each save took ~5.5 s: the probe timed out. Cause verified 12-19-26 on the CRM server 104.131.180.52: connections reach the database (DOCKER-USER admit rule counted 15 packets) but the server has no route back to 10.116.0.0/20 (`ip route get 10.116.0.4 from 10.108.0.2` goes via the public gateway 104.131.176.1), so replies are lost. The cloud firewall `crm-crm.businessmentorsassociation.org` is b56133f8-9acd-4d3d-af6e-3c0a15e5cdd7 and admits 10.116.0.0/20 correctly. Fix proposed (141.6, needs Doug's go): `ip route replace 10.116.0.0/20 via 10.108.0.1 dev eth1` and the same line in `/usr/local/sbin/cbm-crm-db-firewall`; undo `ip route del 10.116.0.0/20 via 10.108.0.1 dev eth1`. Boston's CRM server has the same gap. The probe now logs its verdict (v0.504.0). Open: whether the page shows an UNKNOWN result at all. **Update 12-19-26 18:26 (v0.505.0):** the route back to the application's private network added on the Association's CRM server (141.6) and written by `scripts/crm_db_reader.py` (`--route-via`, `--route-dev`); the probe answered read_only (175 tables); the comparison report (`prds/141-comparison-report-2026-12-19.md`): 5 of 5 lists and 352 checks the same both ways; read by Doug (141.8). Next: task 3, the list engine. **Update 12-20-26 (v0.506.0):** task 3, the list engine, released dark behind `CAMPAIGN_LIST_QUERY` (off). Next: the live check at the Association with Doug's go (three lists' counts unchanged, a campaign build unchanged, one list of each link kind by preview, then off). **Update 12-22-26 12:25 (v0.511.0):** the live check of the engine passed on the Association 12-22-26 (`coordination/sittings/2026-12-22-day-report.md`), switched off again. Task 4, the builder, released dark; Doug reviewed it on a local copy (141.9). The slow requests repaired (descriptions read together, kept ten minutes). Owed: the builder's live check and its timings on the Association; Doug's 141.10 (moving a condition into a set); task 5, the columns, being built.

140. **Improved session invitation management and creation: to be designed** (12-15-26 13:18; Doug: "I need a new design session - Improved session invitation management and creation"). He has not yet said what is wrong with invitations today; the design session gathers that first. Kickoff: `coordination/kickoff/140-session-invitations.md`. Plan to come: `prds/140-session-invitations-plan.md`. Its design worktree exists since 12-15-26 (`~/work/140-session-invitations-design`). **Update 12-16-26 00:57:** the design is finished (`prds/140-session-invitations-plan.md`, rulings SI1 to SI9, seven tasks) and Doug handed it over 12-16-26 00:55. Tasks 1 (retry: the calendar call is tried again when Google answers "Rate Limit Exceeded", the cause of Doug's first issue; setting `GCAL_RETRY_ATTEMPTS`) and 2 (fields: seven new fields on the session in each system of record; authoring only) are with helpers. Tasks 3 to 7 change the same files and run one after another. Stops: Doug's go before task 2's change is applied to the Association; after task 3's live tests (he reads what a recipient's email holds); after task 5 (the pop-ups, on a local copy and on the Association); after task 7 (the guides; when the switch `SESSION_INVITATIONS` goes on at Cleveland's production). To tell Doug after task 1 is released: session `eceb8ba4f8799a703` on Cleveland's production still has an event with nobody invited; opening it and pressing Save sends the invitations. **Update 12-16-26 01:07 (v0.491.0):** task 1, retry, released on every system: `core/gcalendar._request` repeats a request Google refuses for rate (429, or 403 `rateLimitExceeded` / `userRateLimitExceeded`) up to `GCAL_RETRY_ATTEMPTS` times (default 4), waiting at most 8 seconds per save; a 5xx is repeated on a change, never on a create (the helper's departure from the plan, so a retry cannot make two events); `inviteError` says the reason in words. Task 2, fields, applied to the Association's CRM 12-16-26 01:04 with Doug's go and read back from metadata (seven fields on `CSession`; `meetingTranscribed` is a list of blank, Yes, No). **Not proven:** that tries within seconds clear Google's limit (the log shows success 13 minutes later). **Owed:** the live check of task 1 at the Association; the write-and-read-back of the seven fields as the application's key, a real mentor and a real partner manager (in task 3's live check); `data-model.md`'s published twin; when a change to an existing event or the follow-up session's invitation fails, the page shows technical text (`calendar.error`), and a follow-up session's `inviteError` is never shown; `sessions/gcal.py` still says "save again to retry" for a failed write-back; task 3 builds a new calendar client per save, since the 8-second budget lives on the client. Session `eceb8ba4f8799a703` on Cleveland's production has an event with nobody invited: opening it and pressing Save session sends the invitations (told to Doug 12-16-26 01:07). **Update 12-16-26 01:34 (v0.493.0):** task 3, engine, released behind `SESSION_INVITATIONS` (off everywhere): the organizer, the stored state, the three ways to save, the message, `POST …/sessions/invitation/preview`, `GET …/sessions/{id}/invitation`, `POST …/sessions/{id}/invitation/send`. **The plan's stop is reached: the live tests on the Association, whose results Doug reads before task 5's pop-ups are built.** They need the switch on at the Association (his go), two real non-administrator sign-ins on one engagement and two on one partner, one invitee on Google Calendar and one on another mail system; the helper's script (sequences A to D, the seven fields per role, the five points "to be settled by live test") is kept at `/tmp/claude-1000/s/917758733025/scratchpad/briefs/140-task3-live-check.md` until the runbook is written. **Differences from the plan, for Doug:** a save with no choice from the page still notifies (today's behaviour kept as the default); the chapter placeholder is `{{chapter}}`, not `{{org}}`; the standard message is a one-line box in System Settings, where the two characters backslash-n start a new line; a session whose state is Not sent is tried again at every save; once the switch is on, an older event with nobody invited is repaired by Send, not by pressing Save. **Owed:** with the switch off the texts "save again to retry" and the raw error remain; nothing was run against Google (a second member acting as the organizer's mailbox; `sendUpdates=none`; replies kept across a change). Task 4, outside-invitees, is next and has no stop. **Update 12-16-26 01:59 (v0.494.0):** task 4, outside-invitees, released behind `SESSION_INVITATIONS`: `sessions/outside_invitees.find_or_make`; `POST …/records/{id}/outside-invitees` with modes find, add and create; the managers merged onto an outside invitee's Contact (`manager_access.grant_outside_invitees`, and `service.reveal_attendees` on every read and save of a partner or funder session); the member map widened to every attendee who is a chapter member. **Asked of Doug 12-16-26 01:55, not yet answered:** whether the chapter-address rule for members off the record applies on every system now (it would stop invitations silently for a Contact typed Mentor with no chapter address who is a contact of a client record) or stays behind the switch; built behind the switch (`service.chapter_address_for_every_member()` returns `invitations_switch_on()`; `True` applies it everywhere). **For Doug:** a new outside invitee's Contact has no contact type (the plan asks to confirm it with him); the record's managers gain read, and edit at *own*, of an outside invitee's Contact, a fellow chapter member's included; a manager who leaves a record keeps that stamp; where the manager roles read at *team*, every manager of that team can read a new outside invitee. **Before the live check, read-only on the Association's CRM:** the Partner Manager and Funder Manager roles have Contact create `yes` and an Assignment Permission of `all` or `team`; no field rule on Contact forbids `assignedUsers`, `teams`, `emailAddress`, `phoneNumber`, `account` or `cContactType`; the API user's role has Contact read and edit `all`, Mentor Profile read `all`, Account create. Task 5, the pop-ups, waits for task 3's live tests and Doug's reading of them. **Update 12-17-26 14:37:** task 3's live tests run at the Association (switch on 12-17-26 00:47 with Doug's go; Mia Membertest made a mentor, co-mentor on Brightline Bakehouse and co-manager on Cuyahoga Small Business Alliance, Doug's go): sequences A to D passed as Mia, Joe Mentor and Partner Manager; results in the plan, revision 1.1 (a change of time resets replies; a removed invitee gets a cancellation; both test addresses are Google). **Owed:** Doug's reading of the results, then task 5; the chapter-address ruling; Sponsor Manager Role's Assignment Permission `no` (a funder manager's outside invitee would be refused); transcript access (task 6). **Update 12-17-26 16:05 (v0.501.0, task 5's check at the Association as Mia Membertest, Joe Mentor and Partner Manager, client and partner):** passed: Send invitation and Send update pop-ups, from-the-organizer's-calendar wording, the reset-answers line, the Invitation section (sent by whom, from whose calendar), no pop-up on a notes-only save. **Repair round owed:** (1) after a send the button shows only "Done ✓" (UI-18 cuts the outcome sentence; Doug's choice asked: keep, short words on the button, or a pop-up); (2) a cancel shows no message and the Invitation section disappears instead of saying a cancellation was sent and by whom; the Attendees grid still reads Invited and an empty Meeting link panel shows; (3) Others invited, Invite someone else and Message to invitees appear about a second after the Edit form opens, so a quick save may unlink outside invitees (check the code); (4) the session view's "‹" is disabled on the first session (UI-8, predates task 5); (5) Escape on the Status list closes the whole Edit window without asking; (6) Brightline's Overview names a cancelled session as Next session (predates task 5); (7) Invite someone else sends two POSTs per add. Doug still to see in Gmail: the update to 2:00 PM and the cancellation, from Mia's calendar. **Update 12-17-26 16:15 (Doug's answers from Your list):** after a send, the button names the outcome in short words ("Invitation sent ✓", "Update sent ✓", "Saved, not sent ✓", "Cancellation sent ✓"); repairs (1), (2), (3), (5), (7) with a helper on `fix/140-pop-ups-repairs`; (4) and (6) predate task 5 and are flagged, not swept. **Update 12-17-26 16:27:** Doug's ruling: the chapter-address rule stays only where the new invitations are switched on (as built). **Update 12-17-26 (v0.502.0):** task 5's repair round released: the button names the outcome ("Invitation sent ✓", "Update sent ✓", "Saved, not sent ✓", "Cancellation sent ✓"), shown on + Add session or Edit when the pressed button is gone; a cancelled session's Invitation section says when and by whom it was cancelled (the cancel now writes `invitationSentAt`/`invitationSentBy`, a departure from the plan's results § 5 for Doug's review); Attendees read Cancelled; Others invited drawn at once and a quick save waits for the preview (it could drop outside invitees); Escape on an open drop-down closes only the list. Fault (7), two POSTs, is the design's Look up then Add, unchanged. Still flagged, older: the greyed ‹ (`renderSessionView`), and Next session counting a cancelled session (`service._next_session`). **Owed:** the tester's check at the Association; tasks 6 and 7. **Update 12-17-26 (v0.502.1):** fault (6) fixed: the Overview's Next session counts only Scheduled sessions (`service._is_scheduled_status`, the Session notes' rule). Tester's check of 0.502.0 (16:44): the cancelled section and Cancelled guests passed; Escape not yet checked. **Update 12-17-26 (v0.503.0):** task 6, the transcript choice, released behind `SESSION_INVITATIONS`: the pop-up names an invited chapter member who is not on the record and asks Transcribe or Do not transcribe; "Do not" sets Meet's `autoTranscriptionGeneration` OFF as the organizer (from Google's Meet REST reference; not yet proven live, especially on a meeting that already exists). It stops automatic transcription only. Live check owed at the Association, which needs meeting transcripts working there (#131). Next: task 7, the guides. **Update 12-17-26:** task 7, the guides, written on `feat/140-session-invitations-guides` (`GCAL-GOOGLE-SETUP.md` 1.1, `SYSTEM-SETTINGS-SETUP.md` 1.13); not released; Doug's reading owed (the plan's stop after task 7). Found: session invitations need Google Calendar events (`GCAL_EVENTS`) on as well. **Update 12-18-26:** task 7, the guides, approved by Doug and released in 0.503.2. **12-19-26 01:51:** the seven CSession fields added on Cleveland's production 12-19-26 01:51 with Doug's go (140.16), fingerprint 7b280139f555; read back against the CRM's metadata; the dry run after reports nothing to do (new fingerprint 4f53cda18c2b). Output `~/.config/cbm-cleveland/140-apply.txt`. Undo: removing the fields by hand in Entity Manager. Next: the switch at Cleveland, its own question to Doug (members see it, PI6).

139. **One-value filters that should take several values: to be designed** (12-15-26 12:57; Doug: "Some of the filters that only select one option need to be changed to multi-select"). He has not yet said which filters. Kickoff: `coordination/kickoff/139-filter-multi-select.md`. Plan to come: `prds/139-filter-multi-select-plan.md`. It edits the same page-script lines as #137's task 3, which runs first; that task's helper reports the one-value filters by page. Its design worktree exists since 12-15-26 (`~/work/139-filter-multi-select-design`). **Update 12-15-26 14:29:** the design is finished (`prds/139-filter-multi-select-plan.md`, rulings FM1 to FM4, seven tasks, setting `FILTER_SEVERAL`) and Doug handed it over 12-15-26 14:29. Task 1, toolbar, is with a helper. Then tasks 2, 3, 4 and 6 side by side (they share no file), task 5 after 4, task 7 alone. Stops: Doug's go to switch the setting on at the Association after tasks 2, 3 and 4, and his review there; the same for tasks 5 and 6; his go for Cleveland's production after his pass; he reads the new UI-31 text before task 7 is merged. **Update 12-15-26 14:39 (v0.486.0):** task 1, toolbar, released: the setting `FILTER_SEVERAL` (off everywhere), the mark `was: "one"` on a filter declared `kind: "several"`, and the helpers `CBMGridBar.listOf`, `CBMGridBar.query` and `bar.query`. **For task 7, not in the plan:** one text in a page's address is not split at commas only while a filter carries the mark; when task 7 removes the marks it must keep that rule another way, or a link to a batch whose name holds a comma breaks. **To know:** switching the setting on and then off cuts a member's remembered ticks to the first value at their next change on that grid; the setting's label, "Grids: filters that take several values", is the helper's wording. **Update 12-15-26 14:53 (v0.486.1):** a live fault found by task 4's helper and repaired alone: on Leads, Export and "select all matching" read Assigned to: Mine as Nobody yet (`campaigns/router.py` `export_prospects` and `bulk_resolve` did not pass the member's id to `LeadQuery.from_params`), so a bulk Disqualify, Do Not Contact or Assign through "select all matching" acted on the unassigned leads. **Owed:** a live check; whether any bulk action was taken with Mine chosen on Cleveland's production (the action history of the leads would show it), not looked into; since when the fault existed. Tasks 2, 3, 4 and 6 are with four helpers; each may edit `tests/test_grid_toolbar.py` only in its own pages' pinned declarations. **Update 12-15-26 15:00 (v0.487.0):** task 6, activity-person, released behind `FILTER_SEVERAL`: Person on the activity page is marked; `GET /activity/api/changes` takes `person` once or several times. The page builds its own request (it keeps `%20` where `CBMGridBar.query` writes `+`). **Not verified on a live CRM:** an `or` of `startsWith` and `in` on `CActionLog.actorName` (only when System is ticked with a person); `in` on `Note.createdById`; the time with many people. For task 7: remove the mark on Person; the setting-off tests in `tests/test_filter_several_activity.py` go with the setting. **Update 12-15-26 15:12 (v0.488.0):** tasks 2 (browser) and 3 (server-small) released behind `FILTER_SEVERAL`. **For Doug before his review:** every box ticked is no filter (UI-31), so on My Email's Show, Logins and their Contacts' Show and Following all boxes ticked shows every row, read mail included; the alternative is to declare those lists so their test always runs, an exception to the rule. **To know:** in the Workspace Directories every field holding one value is marked, not only the six the plan names; Reachable by with all four ticked shows members not yet counted too; a remembered Needs review beside another tick is left as set. **Not seen on screen (node tests only):** Calls, the list of lists, Mentor Administration, Analytics, Available Mentors, the History panel, My Email, Logins and their Contacts, the Workspace Directories. **Not verified live:** `in` on the templates' `categoryId`; Settings history with a list against Postgres. **For task 7:** the marks in the fifteen page scripts of task 2 and in `list-members.js`, `setup/frontend/app.js` and `template-editor.js`; `tests/filter_several_pages.py` reads `was` and `why`; the guard for `why` must accept the Directories' run-time declaration; the setting-off tests go with the setting. Folder `CLAUDE.md` lines proposed by both helpers are owed (central, reporting, events, assignments, mentoradmin, analytics, directory, users, campaigns, sessions, setup). **Update 12-15-26 15:22 (v0.489.0):** task 4, leads, released behind `FILTER_SEVERAL`: eleven filters marked on Leads, Review and Recipients; `leads.LeadQuery` holds each as a list (`leads.SEVERAL`); the routes read a repeated name through `router._lead_params`; at most 50 values of one filter are read (`leads.VALUES_MAX`, the helper's cap). Tasks 2, 3, 4 and 6 are all released; the plan's stop is Doug's go to switch the setting on at the Association and his review there. **For his review:** every box ticked is no filter on Level, Service area, Lead status, Stopped because, Lead Source, Batch and Recipients' Status (all three levels ticked shows leads with no level too), but not on Assigned to, nor on Review's Lead Source and Batch; a closed filter's box joins chosen names with commas, so two batches, one named "Chamber, Spring 2026", read as three (the shared toolbar's wording, not changed). **Not verified live:** `in` on `leadStatus`, `leadSource`, `sideExit`, `fitGate`, `qualificationLevel` and `assignedUserId`. **For task 5:** add `("in_campaign", "inCampaign")` to `leads.SEVERAL`, use `values_of` in `from_params`, add `inCampaign: 1` to `severalParam` in `app.js`, mark the two `camp` declarations; `_is_campaign`, `_campaign_rows`, `search`, `_all` and `counts` still assume one campaign id. The helper's text for `campaigns/CLAUDE.md` is owed. **Update 12-15-26 15:46 (v0.490.0):** task 5, in-a-campaign, released behind `FILTER_SEVERAL`: `leads._campaign_kind`, `_mixed_rows` and `merge_sorted`; the 5,000-lead cap is on the ticked campaigns together. Tasks 1 to 6 are all released; only task 7, rule, is left, after Doug's pass at both stops and the setting on at Cleveland's production. **Acts with the setting off too:** Leads' In a campaign keeps a remembered campaign (a `keep` on the declaration); remove that line for strict sameness. **For Doug's review:** No campaign yet beside a campaign is merged from two reads, so a deep scroll costs more reads; two campaigns each under the cap can be refused together. **Not verified live:** `in` on `COutreachTouch.outreachCampaignId`; that every lead with a live touch answers `isLinked` on `touches`; that the CRM orders empty values last; timing. For task 7: the two `camp` marks, and the tests that pin them in `tests/test_grid_marketing.py` and `tests/test_campaign_in_a_campaign.py`. **Update 12-16-26 02:10 (v0.495.0):** Doug's ruling FM5 (12-16-26 01:57, "Use your recommendation", option B of three): on My Email's Show, Logins and their Contacts' Show and Following on Across the network, every box ticked still filters. Released behind `FILTER_SEVERAL`; UI-31 carries the exception (revision 0.47), the plan is at revision 1.1. Each of the three gives its fixed list by a function and carries `views: true`; each page drops an unknown value itself (`knownAddress`, `dropUnknown`). **Next: Doug's go to switch `FILTER_SEVERAL` on at the Association, and his review there.** **For task 7:** keep the FM5 sentences in UI-31 word for word; a real toolbar flag could replace the function-given lists and the two helper functions in the three pages; UI-31's Test line does not yet name `tests/test_filter_several_views.py`; the header of `gridbar.js` does not mention the exception. **To know:** Leads' Assigned to also filters with every box ticked (task 4) and is not named in UI-31's sentence; the plan's older wording has Following on My reports, the code has it on Across the network; a remembered "Not set" on these three is now dropped. Lines owed for `users/CLAUDE.md` and `reporting/CLAUDE.md`. **Update 12-17-26 15:20:** `FILTER_SEVERAL` switched on at the Association with Doug's go (override, reason recorded); read back On; Mentor Administration's Status, Record and Type filters show tick boxes. Not seen: My Email's Show (Admin has no mentor profile). **Owed:** Doug's review there; then his go for Cleveland's production; then task 7. **Update 12-17-26 16:15 (Doug's answers from Your list):** reviewed at the Association; switch on at Cleveland's production, with a helper. **Update 12-17-26 16:10:** `FILTER_SEVERAL` on at Cleveland's production with Doug's go (override, reason recorded, read back On; the roster's Filter shows tick boxes). **Next:** task 7, the rule in UI-31, alone, with Doug's reading of the new text. **Seen:** production's `/healthz` reports `releaseTag` v0.217.0 on a 0.501.0 build (a `RELEASE_TAG` left in its environment overrides the file?) and `crmConfig` unstamped; not looked into. **12-18-26:** the UI-31 rule text (task 7) approved by Doug ("139: the rule wording is right; release it.") and released in v0.503.4. **Closed 12-20-26 22:51** on Doug's answer 000.6 ("Decision 1: A, close all six.").

138. **A trainer's guide for the Association's system, replacing the crm-test guide: in design** (12-15-26 01:49; Doug, 12-15-26). A session already holds five rulings from Doug; the coordinator gave the number only and wrote no kickoff prompt, at Doug's word. Names: topic `138-trainers-guide`, plan `prds/138-trainers-guide-plan.md`, design branch `design/138-trainers-guide`, worktree `~/work/138-trainers-guide-design`. The guide it replaces is `training/training-guide.md`, which has a published twin on the docs site. **Update 12-15-26 13:40:** the design is finished (`prds/138-trainers-guide-plan.md`, rulings TG1 to TG11, four tasks, no application code) and Doug handed it over 12-15-26 13:39. Task 1, guide-text, is with a helper: the draft of `training/association-training-guide.md`. Stops: Doug reads the draft, its title included, before task 2; a live check of every "the room should see" line through his Chrome, signed in as each training person, each password typed by him; he reads the rehearsal's report before task 3; he reads the published page. Task 2's rehearsal assigns a mentor to Ember Lane Florists on the Association's CRM (undone by a restore, with his go). Task 4 waits for the shutdown of crm-test. **Update 12-15-26 14:59:** Doug approved the draft guide at revision 0.3 ("The draft is approved", 12-15-26 14:57), with the training sign-ins' addresses in section 4 at his word of 14:31 (marked so the published copy leaves them out unless he rules otherwise). The draft is merged for the next release. Next: the live check of its 41 marked lines on the Association in Doug's Chrome, signed in as each training person in turn (the Association allows one sign-in per browser, so Doug signs in as each and says so); then task 2, the rehearsal.

137. **Filter consistency changes: to be designed** (12-15-26 01:15; Doug, 12-15-26: "I need you to create a new design session for 'Filter Consistency changes'"). He has not yet said what is inconsistent; the design session gathers that first. Kickoff: `coordination/kickoff/137-filter-consistency.md`. Plan to come: `prds/137-filter-consistency-plan.md`. Related, not yet ruled: #129's two open filter questions (a filter with nothing to choose; a "(none)" choice for a blank status). **Update 12-15-26 03:19:** the design is finished (`prds/137-filter-consistency-plan.md`, rulings FC1 to FC5, three tasks, switch `FILTER_FORMS`); Doug handed it over 12-15-26 03:18 and task 1, forms, is with a helper. Stops: Doug reviews task 1 on a local copy before it is merged, then tasks 1 and 2 on the Association; he reads the new UI-31 text before task 3 is merged. **Update 12-15-26 11:41 (v0.483.0):** task 1, forms, released behind `FILTER_FORMS` (off everywhere) after Doug's review on a local copy ("merge it", 12-15-26 11:40). The numbers are in one place, `FORM` in `frontend/shared/gridbar.js` (30, 15, 8, 12). Merged as built, shown to Doug at the review: a several-value filter with every box ticked says its values or "N chosen", not "Any"; an opened list is as wide as its box and long choices wrap; an opened list in the closed form is one column; a value a filter holds outside its list counts toward 30 and 15. **Owed:** the setting switched on at the Association and Doug's review there (with task 2); the Large and Larger text sizes, a screen reader, other browsers; task 2, not-set; task 3, rule, after Doug's pass and his reading of the new UI-31 text. **Update 12-15-26 12:03 (v0.484.0):** task 2, not-set, released behind `FILTER_FORMS`: the reserved value `__cbm_not_set__` (`core/grid_filters.py`, `CBMGridBar.NOT_SET`); a page asks its own list endpoint once per filter per page open whether any record is blank. **For Doug's review:** the wording "Not set (blank)" where a real choice is named "Not set" (the helper's, not ruled). **Found:** Client Administration's engagements list only engagements whose status is in a named list, so one with a blank status is invisible on that grid (predates this task). **Owed:** `FILTER_FORMS` switched on at the Association with Doug's go, and his review there of tasks 1 and 2 (Funder Management's Status with "Not set"; the Mentors directory finding mentors with no type); how the live CRM stores an empty enum, an empty several-value field and an empty link (the conditions are copied from `campaigns/audience.py`, never tried on EspoCRM 10); the 27 browser-filtered pages not audited for a `bar.drawn` after a one-row test; a line in `directory/CLAUDE.md` and `campaigns/CLAUDE.md`; task 3, rule. **Update 12-15-26 12:24 (v0.484.1):** `FILTER_FORMS` switched ON at the Association's system 12-15-26 12:11 (Doug's go 12:07) and left on. The first live look, as Admin: open form on Mentor Administration's roster, My reports and the email templates; closed form on Leads, the activity page and the Mentors directory; no panel mixed; "Not set" worked against the real CRM on the Mentors directory (Industry Experience and Area Of Expertise, 15 of 27) and the email templates' Category (10 of 13), every request 200. **One fault, repaired in v0.484.1:** Funder Management's list had no Filter button with every status blank; cause, the record list's Status was declared with its own `test` and no `field`, so the toolbar never watched it for blanks (`sessions/frontend/app.js`; the same declaration serves Client and Partner Management). **For Doug's review on the Association:** the activity page's Person list is as narrow as its box and names wrap; an opened list covers the box below it. **Owed:** Funder Management's list on the Association after this release; other filters with their own `test` and no `notSet` (`assignments/frontend/app.js` Type and Has capacity, `reporting/frontend/app.js` Status, `campaigns/frontend/app.js` Event, Partner, Funder), not audited; `scripts/dev/grid_sessions_preview.py` still describes `?list=blank` as no Filter; task 3, rule, after Doug's pass. **Update 12-15-26 12:44 (v0.484.2):** v0.484.1's repair did not work live (re-check 12-15-26 12:37: still no Filter on Funder Management). The live cause, read on the Association's page: `sessions/config.py`'s `SPONSOR` domain set no `list_status_key`, so `/sponsorsessions/api/session` answered `statusKey: null` and the page never offered Status. v0.484.2 sets it. **New behaviour on every system, announced to Doug:** Funder Management's Filter offers Status wherever a funder has a status, with or without `FILTER_FORMS` (Partner and Funder Management never differ). **Lesson:** a fault seen live is repaired against a model of the live page; the local copy had borrowed the client domain's value. **Owed:** the list on the Association after this release (`statusKey: "status"`, Filter with Status: "Not set"); Client and Partner Management's lists on screen; a chapter whose CRM lacks the funder status field offers Status with "Not set" alone when the switch is on; `sessions/CLAUDE.md` does not mention `list_status_key`. **Update 12-15-26 13:40:** Doug's review on the Association passed ("137 passes", 12-15-26 13:19; the plan's ruling FC6, revision 1.1: the closed form's details, the numbers 30 and 15 and "Any" are confirmed). Task 3, rule, is with a helper since 13:38; it removes `FILTER_FORMS`, so every system gets the two forms; Doug reads the new UI-31 text before it is merged. **Update 12-15-26 14:20 (v0.485.0):** task 3, rule, released after Doug approved the new UI-31 text (12-15-26 14:19): UI-31 holds FC1 to FC5 (revision 0.46); `FILTER_FORMS` is removed, so every system has the two forms and "Not set"; eighteen page scripts declare no look, with a guard test; Available Mentors' Type and Campaigns' Event, Partner and Funder offer "Not set". All three tasks are released. **Owed:** the live check on the Association and on Cleveland's production (its first sight of the two forms); the Association's saved override `filter_forms = true` is inert and still in its database (whether it can be cleared from the page was not checked); keyboard, text sizes, a screen reader; `directory/CLAUDE.md`'s sentence on how a field is drawn; the Workspace Directories' server still sends `allLabel`, which no page reads; My reports' Status and Has capacity keep their own tests (never blank, as read). The one-value filters by page, for #139: 62 one-value, 9 steps, 27 several-value, 2 typed (the helper's list is in the coordinator's reply of 12-15-26 13:57). **12-18-26 tester sitting: the live check on the Association passed** (Sally Sponsor, Mark Marketing, Tester Admin). Funder Management's Status offers Not set. The Mentors directory's Type offers Not set. Mentor Administration's roster opens in the open form. Leads opens in the closed form. Keyboard and the Larger text size were checked. `filter_forms` is listed at `/setup`. On Leads, Not set is offered only for Lead status and Lead Source while a lead has none; Assigned to's Mine and Nobody yet are views (UI-31). Still owed, Doug's only: the screen reader pass (D137), and naming Cleveland's production for a look. **Closed 12-21-26 20:50** on Doug's 137.1 (the screen reader pass reads fine).

136. **Several emails, phones, companies and postal addresses per contact: to be designed** (12-14-26 18:11; Doug, 12-14-26, after mail with his partner think[box] on Cleveland's production was not filed: the correspondent, Claire Dorsett, signs `claire.dorsett@case.edu` and her mail arrives from `ced109@case.edu`, and the application's forms hold one email per contact; "How do we support contacts with multiple emails and phone numbers? Might as well add addresses and companies while we are at it"). The mail sync was healthy; it already matches every address a contact holds. Read on the Association's CRM 12-14-26: Email Address and Phone Number are not customizable, an email has no label, a contact has one postal address and may belong to several companies. **Owed:** the design session, started by Doug from `coordination/kickoff/136-contact-details.md`, ending in `prds/136-contact-details-plan.md`. Meanwhile, on production, the thread is added to the partner by hand (**+ Add emails…**). Also seen there: a second partner record "Think Box" (David Weissman) beside Doug's think[box] partner, probably a duplicate; Doug's ruling owed. **Update 12-15-26 01:01 (v0.475.0):** the design is finished (`prds/136-contact-details-plan.md`, revision 1.0, nine tasks) and tasks 1 and 2 are built. Task 1, all-addresses, is behind `CONTACT_ALL_ADDRESSES`, off everywhere: a contact's other email addresses with Add in Client, Partner and Funder Management, mail filed by every address, and a changed email or phone keeps the old value. Task 2, record-type, is authored and not applied: the dry run on the Association's CRM plans one record type, nine fields and five links (fingerprint `9b8a3e37d7f5`). **Owed:** Doug's go for the Association's CRM change; the live check of task 1 at the Association as a real non-administrator, with live facts 2 and 3 and a phone list written by a non-administrator; an action log entry for an added address; `sessions/CLAUDE.md` and the guides; tasks 3 to 9. **Update 12-15-26 01:31 (v0.477.0):** the Contact Detail record type is on the Association's CRM (plan applied 12-15-26 01:08, role grant 01:12, both read back, both with Doug's go). Task 3, the engine, is released dark behind `CONTACT_DETAILS`: the six actions, the shared lookup, the nightly check, *Check contact details now*, and `scripts/convert_contact_details.py`. **Owed:** the conversion's dry run on the Association and Doug's go before `--apply`; live checks of the helper's fourteen unverified assumptions (among them: a Contact read returns `accountsIds` and `accountsColumns` with role and inactive mark; a Contact update accepts them; `emailAddressData` omitting a value removes it and keeps the other rows' marks; an address edit in the CRM changes the contact's `modifiedAt`; the application's key can create and filter `CContactDetail` and read every contact's fields; a restore of the Association's CRM empties `CContactDetail`); the nightly pass in a real worker; `core/worker_switches.py` does not know the switch; the page scrolls sideways at 420 pixels on System Settings (cause not looked for); the helper's judgement calls for Doug's review (actions refuse while the engine is off; a contact removed and re-added depends on the note text "No longer linked to the record"; ending the last current company empties the contact's built-in company; today is the UTC date). Tasks 4 to 9 follow. **Update 12-15-26 02:03 (v0.478.0):** task 6, lookups, released behind `CONTACT_DETAILS`: every find of a person by address or number goes through `core.contact_details.find_person`, `find_people` or `holders`, falling back to the old lookup on any failure. **The Association, 12-15-26 01:49 to 01:54 (Doug's go):** `CONTACT_ALL_ADDRESSES` and `CONTACT_DETAILS` switched on in System Settings; the live check as Admin passed on the contact Bev Ahmadi of the partner Northgate Chamber of Commerce (a second address added; a changed primary keeps the old address; *Check contact details now* found nothing before, adopted the change, and found nothing after; 68 email values and 68 entries read at 01:55). Test data left: her primary is `bev.ahmadi.new@bma.test`, with `bev.ahmadi@bma.test` and `bev.ahmadi.second@bma.test`. **Owed:** the check as a real non-administrator; mail filed from a second address; an email changed in the CRM directly and adopted; the worker's nightly pass; the information request form with an ended address; whether the worker's `get_settings()` sees a System Settings override of `CONTACT_DETAILS` in the STOP reply, the import, the send report, the pasted list, enrichment and `find_create_or_fill`; Doug's ruling on whether a STOP reply opts out every ended holder of a number; quick add's own lookup in `sessions/service.py` (task 5 removes its entry from the guard test's `_NOT_YET`); a rule line for the root `CLAUDE.md` (find a person with `core.contact_details.find_person`). **Update 12-15-26 02:49 (v0.479.0):** the plan is at revision 1.1 (ruling CD12, 12-15-26 02:32: the member sets the start and end dates). Task 4, contact-form, with CD12, released behind `CONTACT_DETAILS` after Doug's review on a local copy ("merge it", 12-15-26): four lists on a contact in Client, Partner and Funder Management, with Add, Correct, Replace, End, Make primary and Remove. Shown to Doug at that review and merged as built: a date after today is refused (drafted in the plan); Remove is in every row's menu and refuses a non-administrator in words; a staff administrator is a CRM administrator's sign-in; the label lists; the Edit pop-up closes and reopens around each action. **Owed:** the live check at the Association as a real non-administrator in each team; the dated pop-ups with the UI switches off; that `startDate` and `endDate` store and return dates on a live CRM, and a cleared start date stores empty; "1 field needs attention." stays after a corrected press; a read-only view of the lists for a contact the member may not edit; the server's Details save still accepts the single fields; tasks 5, 8, 7 and 9. **Update 12-15-26 03:19 (v0.480.0):** task 5, record-contacts, released behind `CONTACT_DETAILS`: End on this record in place of Remove (never unrelates), a Former contacts card with Make active again, ending a company asks about its records, each with its date (CD12); every reader of a record's contacts goes through `sessions.service.record_contacts` or `contact_details.former_on_record`; quick add uses `find_person`. **The helper's judgement calls, for Doug's review on the Association:** former contacts are a separate card with its own grid; the gate for End and Make active again is the application's own reading of the member's edit level on the record (`_may_edit_record`), not the CRM's check, because the entry is written under the organisation-wide key; a record's primary contact is never cleared (a partner or funder asks for a successor; a client's stays named; a person ended through End a company stays primary); an evaluation is refused when the primary contact is a former contact; a former contact's email is plain text; a start date before the person's last end on the record is refused; readers fail open (if entries cannot be read every linked contact counts as active); the End pop-up is the large size. **Left on the record's own link:** the Events tab read, `sessions/manager_access.py`, `sessions/transcripts.py`, `evaluation/release.py` owner choices. **Not verified live:** `App/user` returns `acl.table[...].edit` and `teamsIds`; a record's company is readable under the organisation-wide key; a link the nightly check has not yet adopted is not offered when a company is ended. Tasks 8, 7 and 9 follow. **Update 12-15-26 03:31 (v0.481.0):** task 8, other-screens, released behind `CONTACT_DETAILS`: the lists on the Workspace Directories' Contact and Company pages, Mentor Administration and My Profile; the lists' code moved to `core/contact_detail_lists.py`; `users/contact_link.py` and `analytics/records.py` read through the engine. **For Doug's review on the Association:** on the Directories' Contact page the lists open from Other actions ▾, Change contact details, not from Edit, and Edit shows no phone or email box and no pointer to them (an option on the shared Edit pop-up would put them inside Edit); a Company page lists current and former people in one table; My Profile shows no Companies list; the lists' pop-up reopens after each action. **Owed:** the live check (the same training contact in all four places; a member's Replace of their own phone in My Profile); `scripts/check_view_fields.py` run against a CRM; Mentor Administration's summary card with `UI_PILOT` off shows only primary values; dates in the older drawings ignore the member's date format; a line in `sessions/CLAUDE.md` about the move; ending a company's records from these screens is tested through a stand-in only. Tasks 7 and 9 follow. **Update 12-15-26 03:53 (v0.482.0):** task 7, mail, released behind `CONTACT_DETAILS`: a record's mail scope is its active contacts' email entries, current and ended; a former contact's mail files only when the message's UTC date is on or before the day they ended on the record; the composer offers a contact's current addresses with labels and refuses an ended address in words; one more one-row CRM read per sync pass while the switch is on. Tasks 1 to 8 are now released; only task 9, the chapters, is left, each chapter with Doug's go. **For Doug's review:** a reply from a former contact on a conversation already on the record still joins it; the date compared is the message's UTC date, so mail sent on the end day in the evening, United States time, is not filed; a former contact's current address is an unknown recipient the member confirms, not refused; on the Directories' contact page each other address is its own row, unticked. **Owed:** the live check at the Association (send to a second address; receive from an ended address); `sessions/router.py`'s `POST /contacts/{id}/addresses` records no old and new values for an added address (one line); the contact page's compose list not looked at on screen; the proposed text for `comms/CLAUDE.md`, `email-management.md` and `communications-tab.md` (held in the coordinator's checkout); whether a list read of a missing record type answers 404 or 403 live (a 403 would rebuild the scopes every pass); `comms/scopes.py` rebuilds every pass on a CRM with no `CProspect` (found, not changed). **Update 12-15-26 14:59:** the plan's revision 1.2 (ruling CD13, 12-15-26 11:42: End accepts a planned end date after today; an entry is current while it has no end date or one after today; the nightly check first takes out a value whose planned end has arrived) was handed over by Doug at 14:57 ("136 ready") and is with a helper on the branch `feat/136-contact-details-planned-end`. Three points are drafted in the plan, not ruled, and built as drafted for his review: a start date is never after today; Replace's dates are never after today; when a primary entry's planned end arrives the longest-held remaining current entry becomes primary. Stop: Doug reviews it on a local copy before it is merged. **Update 12-16-26 01:17 (v0.492.0):** ruling CD13, a planned future end date, released behind `CONTACT_DETAILS` after Doug's review on a local copy ("merge it", 12-16-26 01:16): `core.contact_details.is_current` is the one definition of current; End and End on this record accept a later date; the nightly check's first step (`contact_details_check.settle_planned`) takes the value out on the day and moves the primary to the longest-held entry. Merged as built, shown to Doug: the plan's three drafted points (a start date never after today; Replace's dates never after today; the longest-held entry becomes primary); a hidden "Planned end" line in the entry's note marks a planned end (deleting it in the CRM keeps the value in use past its day); End again changes or removes the day; a record's primary contact is not changed by a planned end; between the day and the nightly pass the application treats the value as ended while the CRM's own fields still hold it; a day begins at 00:00 UTC. **Owed:** Doug's review on the Association; no "Ends" on a primary value in a View screen, nor on a company's people list (`directory/frontend/app.js`); `users.contact_link.copy_on_save` is not called when the check takes a phone out; the helper's lines for `directory/CLAUDE.md` and `analytics/CLAUDE.md` and for the guides (task 9); on a live CRM: that the application's key may write a Contact's email, phone, address and company fields with no field rule dropping them, and that `note` keeps line breaks. **Update 12-17-26 12:05:** Doug approved, on the Association, tasks 5, 7 and 8 and the planned end (ruling CD13). **Next:** task 9, the chapters (Boston, Finger Lakes, Cleveland's production), each step with his go, and the guides. **Still owed:** the live checks listed above. **12-18-26 tester sitting:** passed: the four lists as Partner Manager and Joe Mentor; Remove refused for a non-administrator; an email added and ended with a planned end of 12-19-26 (Terrence Boyd, `tester.sitting.136@bma.test`). **Fault, being diagnosed:** Sally Sponsor cannot open a funder record ("your CRM role is missing read access to CSponsorProfile records"), and `/sponsorsessions/api/fields` answers 500. **New small fault:** a contact's Edit pop-up draws an empty, unlabelled Contact type chip. Inferred from the code, not checked live: a stored blank value is put back as an option (`sessions/frontend/app.js`, the multiEnum chip selector). The check of Replace in My Profile used the number already primary ("Nothing was changed."), as built. Still owed: Replace with a new number; Sally Sponsor's check once repaired; mail to a second address and from an ended address (real mailboxes). **12-19-26 05:49:** sitting of 12-19-26: Replace with a new number and Correct then Cancel passed; the empty Contact type chip repaired in v0.504.0. **Closed 12-20-26 22:51** on Doug's answer 000.6 ("Decision 1: A, close all six.").

135. **Small faults from the live check of v0.473.0 on the Association's system** (12-14-26 03:19; as Admin, read-only). Fixed in v0.473.1: User Administration and the Contacts directory were blank for a member with saved column widths. **Owed:** (1) the check of that fix in Doug's browser, which holds the saved widths; (2) Marketing Management's list of lists opens on Active lists but shows no "Filtered by" label; (3) Imports' Templates and History grids have no Filter button, by the build's choice (search only), to confirm; (4) My Email and the checks as a mentor and as Mark Marketing need those sign-ins; (5) loading further rows on scroll could not be shown, every grid there being short. System Settings' first load measured 3.7 seconds (was 17 to 32). **Update 12-14-26 (v0.474.0):** (2) closed, not a fault: by GS4 the label shows only while rows are hidden, and the list of lists hides none where no list is retired; a test pins it. Inferred, not checked: that the Association's system has no retired list. **12-18-26 tester sitting:** (3) settled: search and no Filter, as UI-31 rules for a grid with no filter. (4) passed (My Email's toolbar as Joe Mentor; the Mark Marketing checks). Still owed: (1) the saved-widths fix, which needs a drag command in `scripts/tester/browser.py` or Doug's own browser; (5) loading on scroll, to be run on System Settings' Settings history, which loads 100 rows at a time. **Closed 12-20-26 22:51** on Doug's answer 000.6 ("Decision 1: A, close all six.").

134. **The Send feedback survey flow is released for the users' feedback (v0.473.0)** (12-14-26 03:02; Doug, 12-14-26: "Lets release those changes for feedback, and then see what else the users need"; rulings FS1 to FS9, `prds/feedback-send-plan.md`). **Owed:** (1) the live check on the Association's system as Joe Mentor: the pop-up, one open survey per client, the list of surveys sent, the Reminder for a new answer, and a closing survey replacing an open one; (2) the training system has no mentor sign-in whose mailbox can really send (a licensed mailbox on the mail domain, not a training address), so the feedback course's step 7.1 Send cannot deliver the email the trainee needs for step 7.2; (3) the Answers grid on the Feedback tab (`frontend/shared/feedback.js`) is not yet on the grid standard (#129); (4) what the users ask for next. **Also in v0.473.0 (#129):** Marketing Management's grids are on the grid standard; owed there, the live check as Mark Marketing, and Doug's decision to retire the three old Lists screens with `CAMPAIGN_LIST_SCREENS`. **Update 12-17-26 16:15 (Doug's answers from Your list):** no licensed mailbox; reword course step 7.1 so the trainee sees the send recorded but expects no email. **Found on reading the course (`training/evaluation-staff-course/evaluation-demo.md` 0.9):** step 7.2 takes the survey link from that email, and step 7.1's own failure line says a send refused for want of a mailbox creates nothing; so the reword needs a way to reach the survey without the email. To be read in the code, then put to Doug. **12-18-26 tester sitting:** the pop-up, and Send refused for a training address, passed as Joe Mentor. Still owed, (1)'s rest: one open survey per client, the list of surveys sent, the Reminder for a new answer, and a closing survey replacing an open one. It needs Tess Tester (the one sign-in with a real mailbox) assigned a training client whose contact holds an address that receives mail and that the tester can read. That arrangement needs Doug's choice and two saves on training data with his go. The course's step 7.1 reword is with a helper, 12-19-26. **12-18-26 23:43:** read in the code: a mentor's send is recorded only once its email has gone (FS3), and no screen shows a survey link, so Doug's reword (send recorded, no email) cannot be written without a code change. Drafted instead: step 7.1 sent from Mentor Administration's Send feedback survey, through the shared mailbox (branch `docs/134-step-7-1`, commit 00a8f08c, course revision 0.10). Doug's choice on Your list. **12-19-26 02:29:** step 7.1 reworded (Mentor Administration's Send feedback survey) released in v0.504.0 (Doug, 134.2). **Closed 12-22-26 00:51:** the full send passed live on the Association (sent, answered by Doug, read by Mentor Admin and by the mentor).

133. **Small faults recorded on 12-14-26, not yet fixed** (12-14-26 02:48). (1) `tests/test_central_members.py::test_every_new_answer_keeps_the_reporters_words_from_others` fails at random: it asserts that the characters "502" are absent from an answer that holds dates and ids (failed once in a full run of v0.471.0, passed alone and on the second full run); (2) the check as Joe Mentor that an invented training address gets a plain calendar note on a Completed session with a next date (v0.356.5) was never done and had no item; (3) a ranking on Chapter Analytics names people to every member unless its panel names teams (#123); (4) the root `CLAUDE.md` is 98,951 characters against its own limit of 80,000, its Deployment section says four applications where the table has five, and two sections say "live on both environments". **Update 12-14-26 (v0.474.0):** (1) repaired; a second test that failed by the date, `tests/test_feedback_send.py::test_opening_an_answer_takes_the_reminder_off_the_home_page`, repaired too. **New, not fixed:** (5) `https://…/users` without its final slash answers 404 `{"detail":"Not Found"}` where `/users/` answers the page (Doug met it 12-14-26 21:47; other applications to be checked the same way); (6) Clear sort on a dashboard table with no starting sort does not restore the metric's own order. (2) to (4) still open. **Update 12-15-26 (v0.474.1):** (5) repaired for every application: `/users`, `/activity`, `/ambassador`, `/central`, `/courses`, `/mysettings`, `/news`, `/portal` and `/servers` answered 404 without the final slash and now redirect, with a test that walks every application's address; every such redirect now keeps what follows the question mark (a partner's intake link without the slash used to lose the partner's credit). Inferred, not checked: that the hosting edge passes the new redirects through. (6) repaired in the shared grid for every grid sorted in the browser. (2) to (4) still open. **Update 12-15-26 01:01 (v0.475.0):** (4) the root `CLAUDE.md` is cut to 79,984 characters in the Dropbox checkout, not committed, awaiting Doug's review of the diff. **New, not fixed:** (7) `tests/test_grants.py::test_grants_tab_needs_the_flag_and_sits_after_contributions` failed once in the full parallel run of v0.475.0, passed alone and in the second full run; its message was not kept. **Update 12-15-26 02:03 (v0.478.0):** (7) repaired. Cause: `tests.test_campaigns.build` sets `CAMPAIGNS_ENABLED` and reads the settings, and about 19 test files that import it never cleared the cached settings, so the next test in the same parallel worker saw Marketing Management on and a funder record gained the tab `sponsoredCampaigns` (it also failed `tests/test_contributions.py::test_contributions_tab_sponsor_only_after_sessions` once). `tests/conftest.py` now clears the cached settings around every test. **Update 12-15-26 11:41:** **New, not fixed:** (8) after the deploy of v0.482.0, Cleveland production's worker heartbeat aged to 236 seconds (03:58 to 04:01, 12-15-26) and then recovered; its log shows a mail sync pass of 39 mailboxes ending 04:02:57 with no failure. Inferred, not proven: the worker's restart and its first mail pass, which rebuilds the scopes. To do: measure the heartbeat gap across a deploy that changes no mail code, and decide whether the heartbeat should be written during a long pass. **Update 12-15-26 12:03 (v0.484.0):** (8) measured on the deploy of v0.483.0, which changes no mail code: Cleveland production's worker heartbeat aged to 224 seconds and recovered at 11:51; the Association's to 45 seconds. The gap after a deploy is ordinary and was not caused by v0.482.0. Still open, for Doug: whether the worker writes its heartbeat during its first long pass, since a four-minute silence after every deploy can hide a worker that has stopped. **Update 12-17-26 (v0.500.0):** the root `CLAUDE.md` cut approved by Doug and committed (about 81,000 characters, still over the 80,000 limit); the provisioning window's Close repaired (#118 (e)). **Seen, for Doug's approval:** nine more buttons in `mentoradmin/frontend/app.js` are disabled while their request runs (Documents Upload, Archive/Restore, Upload, team Save, Save, Email Setup Save and Test connection); his rule asks a busy press to answer with a message. **Update 12-17-26 (v0.503.1):** the session view's arrows never grey out; at either end they say "This is the first session." / "This is the last session." (Doug's ruling 12-17-26). Owed: seen on screen at the Association. **Update 12-18-26 (v0.503.3):** the Marketing Management readiness card counted only fields, so the link `CEngagement.referringPartners` read as missing; it now counts links (`setup/readiness.py`). Owed: the tester's read at /setup. Rankings that name people on Chapter Analytics: a question to Doug (on Your list). **12-18-26:** the root CLAUDE.md cut approved by Doug and released in v0.503.4 (78,111 characters). Doug ruled on named rankings: "133: only the Analytics team and administrators see named rankings." Being built on `fix/133-named-rankings`. **12-18-26:** named rankings limited to the Analytics team and administrators, released in v0.503.5 (`analytics/named.py`); owed: the live check, and whether a breakdown grouped by a name field falls under the rule. **12-18-26 tester sitting:** the session arrows passed on the Association as Joe Mentor (v0.503.1's ruling). The calendar-note check (2) could not run. Joe Mentor saved the Copperkettle Nov 21 session Completed with a next-session date of Dec 25, 2026 and no time, and it showed "Session saved ✓" while the date was dropped. **New fault (9):** the shared date-and-time control (`frontend/shared/datetime.js`, `CBMDateTime.read`) returns nothing while the time is empty. So every date-and-time field drops a date typed without a time, with no message, against UI-28. Its time box opens only on a mouse click and has no label, against UI-34. Still owed: (2) with a time chosen; the named rankings live check; the readiness card read at `/setup`; (8) and the nine disabled buttons, for Doug. **12-18-26:** S3b repaired in v0.503.7 (a date without a time is refused with a message, never dropped); owed: the live check; the draft autosave gap stays open. **12-18-26 23:43:** named breakdowns released in v0.503.8: a chart grouped by a person, a record, or a typed text, email or phone field is shown only to the Analytics team and administrators (Doug's yes, 23:30). Live check in the tester sitting of 12-19-26. **12-19-26 05:49:** sitting of 12-19-26: date without a time refused, readiness card passed; named rankings could not run (none on the training data); session form labels tied and a Please check pop-up for no calendar event on a training address, in v0.504.0. **Update 12-19-26 18:26:** four faults seen in the 12-19-26 hold test diagnosed and fixed on `fix/133-small-faults-1219` (not in 0.505.0; members would see them): the login offer for a mentor whose login is a collaborator; "this month" only within the calendar month; readiness reports the nightly reset's web/worker mismatch; every panel grid packs with no hole (`charts.css`, `home.css`). For the next release, with Doug's go. **Update 12-20-26 (v0.506.1):** the four repairs of 12-19-26 released on Doug's 133.9 (no login offer for a mentor whose login is a collaborator; "this month" only within the calendar month; readiness names the nightly-reset web/worker mismatch; panel grids pack with no hole). Owed: seen live. **Closed 12-20-26 22:51** on Doug's answer 000.6 ("Decision 1: A, close all six."). Leftovers moved to item 147. **12-20-26 22:57, after closing:** the live check of 0.506.1 passed three of the four repairs; the readiness page does not show the nightly-reset web/worker mismatch the API reports; a repair is on `fix/133-readiness-mismatch`. **Update 12-20-26 (v0.506.2):** the readiness repair released: Feature readiness lists every worker switch that differs, an expected one (only the worker reads it) with a ✓. Owed: seen live.

132. **Release notes for chapter leaders and for technical staff, two weeks drafted** (12-14-26 02:48; Doug, 12-14-26: an executive and a technical note for each week, "from Monday through Sunday nights deployment"; the executive notes are for chapter leaders). In `release-notes/`, revision 0.2 each: 11-30-26 to 12-06-26 (v0.364.2 to v0.402.1; the chapters ended on release v0.395.0) and 12-07-26 to 12-13-26 (v0.403.0 to v0.471.0; the chapters ended on v0.461.0). A Sunday night session that runs past midnight belongs to the week it ends. **Owed:** Doug's review; how they reach the chapter leaders; the items marked *not recorded* (which switches are on at Boston and Finger Lakes; whether the hosting service answered Boston's request) read on the live systems; a note for the week of 12-14-26 when it ends. **Update 12-17-26 16:27:** Doug: "let's discuss how release notes reach chapter leaders"; kickoff `coordination/kickoff/132-release-notes.md` for a design session. **12-18-26 23:39:** Doug: "132 is ready". Plan 1.0 merged (release-0.504.0); task 4, the notes routine, started; tasks 1 to 3 held by PI7. **12-18-26 23:43:** task 4 done (b90f22b9): the two weeks rewritten for every member (RN2) and the technical notes for the System Management Team and CRM administrators (RN3); the week of 12-14 drafted (to be finished 12-21-26); the Monday routine in `coordinator.md` 0.17. Still not recorded: the switches and CRM changes at Boston and Finger Lakes (needs each chapter's CRM administrator), the hosting service's answer on Boston's mail ports (#97). Found: Cleveland production's `/healthz` reports `releaseTag` v0.217.0 while running 0.503.x, inferred to be a stale `RELEASE_TAG` in its environment; clearing it is a live change with Doug's go. **12-19-26 10:18:** RELEASE_TAG v0.217.0 removed from Cleveland production's web component 12-19-26 02:00 (go 132.5; deployment 690c910d); `/healthz` releaseTag now null; undo `doctl apps update aa1ddf69-f359-4b53-91ba-035cbed7bd53 --spec /home/doug/.config/cbm-cleveland/prod-spec.before-tag-2026-12-19-0158.yaml`. **Update 12-20-26 (v0.507.0):** task 1 (the central store, API 1.6, migration 0073) released behind `CENTRAL_RELEASE_NOTES` (off); task 2 (the publish script) built on a branch; task 3 (Help) being built. **Update 12-20-26 (v0.508.0):** task 2 (`scripts/publish_release_notes.py`; keys in `~/.config/cbm-central/publish.env`, one line per central system) and task 3 (Help → Release notes behind `RELEASE_NOTES`; UI-STANDARDS.md 0.52) released, switched off. Next: Doug's stop (Help on the Association as a non-administrator and as a System Management Team member), then task 5 (go-live), each live step with his go. **Update 12-21-26 (v0.508.1):** every `central.bootstrap` console command reads the System Settings overrides (the fault that refused 132.6's key). Next: 132.6 steps 2 to 4 resume.

131. **The Association's system made ready for full functional testing** (12-14-26 02:48; Doug, 12-14-26: "fully functional with all features switched on and all CRM changes made so that we can conduct full functional testing"; his option B: every switch that can run today, the ones that send or spend included). **Done 12-14-26 (read on the live system or by a trial run):** all 38 prepared CRM plans show nothing left to apply; applied that night — three fields on the Ambassador activity record, Go To Market Date and Client Preferences, the `CAssignmentDecline` record type with its links and two role grants, read and edit on `CEnrichmentFinding` for the Marketing Admin and Client Assignment roles, read on `CPartnerAssociation` for four roles, and two team choices in Chapter News' audience list; fifteen settings switched on at 02:18 to 02:26 with the reason "Switched on for full functional testing (Doug, 12-14-26)" (override count 110 to 125): `activity_page`, `ui_sessions`, `calls_panel`, `event_promote`, `campaigns_landing_public`, `login_integrity_check`, `integrity_crm_use_report`, `integrity_signin_alert`, `grants_enabled`, `events_reminders`, `comms_digest`, `comms_ai_summary`, `evaluation_analyze_unassigned`, `campaign_list_sync`, `enrichment_ai`; *Analytics — view* returned to the Analytics Admin Team alone at 00:06. Left off on purpose: `manager_profile_strict` (a behaviour choice) and every switch that lacks a key or an outside step. **Only Doug can do, in the order they unblock the most:** (1) give the Google Workspace service account the user-create permission and tick *Create missing mailboxes* (#118) — without it a person cannot be registered and given a sign-in end to end; (2) choose the service area's counties (`chapter_counties`, which the Lead fit scores card is blocked on), the chapter's postal address, the login fault recipients and who is on the Analytics Admin Team; (3) enter the keys for the transcript service, the text message service, the postcard service and the video library; (4) the Google admin steps for Meet transcripts; (5) chase the hosting service's ticket on the CRM's outgoing mail (#76 (6)). **Needed for the test itself:** (6) training sign-ins for the System Management, Analytics Admin, Partner Manager and Sponsor Manager teams — by script, since no account is created by hand (#130); (7) remove the test records of the last two weeks and re-capture the baseline (#87); a seeded training submission with a `bma.test` address (#110); (8) checks as real, non-administrator sign-ins of everything switched on since 12-13-26 — none done yet. **Faults and questions found by the reading:** the Marketing Management readiness card reads blocked on `CEngagement.referringPartners`, a link the plan's trial run says exists (`setup/readiness.py` tests a link as a field; inferred); `scripts/migrate_event_schema.py` would create the old `CEvent.partnerHost` link that the sponsorship change replaced — do not apply it; the Association is enrolled as a chapter of itself for Central services (`central_services_url` points at itself) — confirm with Doug; the nightly Google test reads Calendar and the directory as switched off because those switches are web-only (inferred), so the calendar grant has no nightly proof; `zoom_host_email` holds a Cleveland address; `docs_site_url` is overridden to empty; a setting's pop-up says "read by the both process". Not covered by a plan: the *My Profile* value for the action log's app list (#125 (4)), the two field defaults on the mentor profile (#122), #115's grant for Sally Sponsor, #120's roles alignment, the grant record types (#24), `CRating` (#25). **Update 12-18-26:** Doug supplied the counties (Cuyahoga, Lake, Portage, Medina) and the chapter postal address (345 N. Main St, Chagrin Falls, Ohio 44022); being set at System Settings. Still open: login-fault recipients, Analytics team members, keys. **Closed 12-20-26 22:59** on Doug's answer 000.10; the blank values are item 148.

130. **No account is ever created by hand: Add a member and New account removed (v0.471.0); the deployment guide still creates accounts by hand** (12-14-26 01:41; Doug's rulings 12-14-26). Removed: Mentor Administration's Add a member with its switch `MEMBER_ADD`, and User Administration's New account. The rule, in his words: every member of any kind "must come through the register to be a mentor process so that we get them to accept terms and conditions, and are reviewed in a standard matter"; system accounts "should be part of a deployment script, or update process. It should NEVER be done by hand in the CRM." This overtakes #102's Add a member (its stop 2 runbook is marked not to be run; its phase 4, the backfill of existing members' Contact type, stays owed) and #101's account-create change. **Owed, needing Doug's design first, because it decides how a new chapter gets its first people:** (1) the chapter deployment guide still makes accounts by hand — stage 14 (staff accounts in the CRM's Users screen; a mentor profile for a partner or funder manager, which Mentor Administration can no longer create; the chapter's own administrator), stage 17.1 (six per-team test users and a test mentor), and `STAFF-DEPLOYMENT-GUIDE.md` / `DEPLOYMENT.md` ("create that admin account first"); (2) no script creates the CRM's first administrator, each chapter's administrator accounts, staff accounts, the per-team test users or the configuration sign-in `crm.config` that `scripts/apply_plan.sh` uses; scripted today: a chapter's API user and provisioning administrator (`scripts/rehearsal/apply_api_half.py`) and `traininghelp` (`scripts/migrate_training_help_user.py`); (3) **the registration form treats everyone as a mentor**: it is titled "Become a Mentor", makes every person a Mentor candidate, requires Areas of Expertise and the reason for volunteering, and records acceptance of the mentor code of ethics for a member who will not mentor — a staff member who is not a mentor now has no other way in; Doug: "There may be different processes for each type of member"; (4) the User Administration course no longer practises Edit, Deactivate or Delete, which need a scripted test account; (5) `prds/crm-email-elimination-plan.md` place 5 and its phase 3 name New account's welcome, which no longer exists (#107); (6) remove the test member Mia Membertest from the Association's CRM (#87); (7) DONE in v0.472.0's documentation pass — the root `CLAUDE.md` still described Add a member, New account and `MEMBER_ADD` — one documentation pass with #125's. **Update 12-17-26 16:15 (Doug's answers from Your list):** script the system and test accounts (crm.config, administrators, the per-team test users) now; staff and managers come through the registration form, after a design session gives it a path for members who do not mentor. **Owed:** the scripts (a build, through the coordinator); a design session for the non-mentor registration path (kickoff to write). **12-18-26:** Doug chose the key names for task 2: "130: keep crm.config under the administrator names; the installer's admin moves to ESPO_INSTALL_ADMIN_USER / ESPO_INSTALL_ADMIN_PASS." **Update 12-19-26 18:26 (v0.505.0):** registration plan (MR1 to MR9, D1 to D8) handed over (130.6); task 1, the member form at `/member/`, released dark behind `MEMBER_REGISTRATION`. Owed: the CRM plan `scripts/plans/member-application-options.json` on each system with Doug's go; Doug reads the form and a held repeat on the Association; tasks 2 to 4. Account scripts: task 3 still waits on the administrators' names (130.5). **Update 12-20-26 (v0.506.0):** scripts tasks 1 to 4 released: the shared module, `crm.config` by script, the per-team test users, and the administrators script (`scripts/accounts/make_admins.py`). Ruling 130.8 (Doug, 12-20-26): the list of administrators is kept in a private file on Doug's computer (`~/.config/cbm-admins/`), never in the repository. Owed: the administrators script's dry run on the Association (read-only), then its apply with Doug's go; task 5. **Update 12-22-26 (v0.510.0):** registration task 2 released dark behind `MEMBER_REGISTRATION`: a Member's teams chosen before approval (migration `0074_member_registration`), refused at approval with none chosen; an existing sign-in found at approval only gains teams. The support administrator was made by script and is in the Association's clean copy. Owed: the live check on the Association with `@bma.test` addresses (no Google account is made); Doug watches one approval; the new member's own home page needs one approval with a real mailbox; where `MENTOR_PROVISION_USERS` is off no Member can be approved while the switch is on, so turn it on first in such a chapter; registration task 4; scripts task 5. Task 3 (add mentoring to an existing profile) is in v0.510.0 too; Doug's 130.10 decides whether a Yes to the felony question is written over the CRM's default No. Seen, not changed: Submission Admin's older confirm box has Cancel left of the main button (UI-18).

129. **One standard for every grid: the toolbar and the Filter panel** (12-14-26 00:34; Doug's rulings GS1 to GS9, 12-14-26, after a review of all 99 grids: the Chapter News filter is the model for every grid with a filter, replacing UI-31's drop-down lists of 12-12-26; a Clear button always beside Filter; the label names what is filtered and never the values; Clear sort and Reset columns move into a grid's Options ▾ and nothing sits below a grid; the count chips are removed; conversion by a pilot of three grids first, his option A). **In build:** the pilot — the shared piece, UI-31 rewritten, and Chapter News, Leads and Client Administration's engagements converted, with a local copy for Doug (`prds/grid-standard-plan.md` on branch `feat/grid-pilot`). **Then:** Doug's look, his changes, and the other grids application by application, worst offenders first (Review, the activity page and the History panel, Submission Admin's queue, System Settings, the Directories, Available Mentors, User Administration, the email templates grid). The review's findings: 93 of 99 grids use the shared grid; about 50 have neither search nor filter; about 15 kinds of filter control; three ways of remembering a filter; 12 grids still page; the 12-12 rebuild sits behind `UI_GRIDS`, off by default. **The pilot is built, accepted by Doug ("the pilot is good") and released in v0.471.0 (12-14-26 01:41).** Added by his later rulings: GS10, a grid's own choices live in its Other Actions ▾ under a ruled line, or in Options ▾ where it has no such menu; GS11, Clear and the other resets act silently. **Owed:** (1) the other grids, application by application, by the recipe in `prds/grid-standard-plan.md` §§ 5 and 6; (2) Submission Admin's and the Training report's count strips still to remove (GS8); (3) seen, not fixed: Chapter News keeps Edit as a separate button beside Create (UI-9, Doug's call); Review in Marketing Management still has the old filter row and pager; `GET /prospects/counts` is now uncalled; a sort made before the grid's memory has loaded can overwrite stored filters (older, `grid.js`); staff guides and courses that describe the old controls on the three converted pages were not checked; (4) the live check of the three grids on the Association. **First wave converted and released in v0.472.0 (12-14-26 02:48):** Submission Admin (queue, Other correspondence; its count strip removed, so (2) above is done for it), System Settings (the Settings tab as one table with an All areas sub-tab, Show all settings, the environment difference, recent runs, Settings history), the four Workspace Directories and their record tables, User Administration (accounts, Logins and their Contacts, Permissions, Account health), the email templates grid, My Email's inbox, the shared History panel on all its hosts, the activity page, Mentor Administration (roster, Update Mentor Status results, Login faults, Documents, Ambassador) and Client Administration's Available Mentors. **In build:** Marketing Management's other tabs. **Second wave, not started:** Client, Partner and Funder Management's lists and tabs, Event Administration, Analytics' Manage view and tables, the Training center and report (its count strip, GS8), Central services and reporting, Server Administration, the Ambassador pages, the Feedback tab's answers. **Decisions waiting for Doug:** (a) User Administration's and the email templates' pages scroll as whole pages, so on a long list the toolbar scrolls out of sight (UI-22 says it stays): give every page of that shape the Directories' full-height layout, once; (b) the activity page's Period stops at Last year: add each earlier calendar year as a step if audits of past periods are real work; (c) the Integrations tab's small tables are left unconverted; (d) Login faults opens on every fault, not on unacknowledged ones. **Seen, not fixed:** the queue's Form column and filter show internal form names such as client-intake (UI-27); Submission Admin's purpose line under its title (UI-7); pop-ups that close on a click outside in Submission Admin, the Directories and Mentor Administration (UI-18); the Directories' preview pane leaves about 200 px for the grid at 600 px; `mentoradmin/frontend/styles.css` caps the page width (UI-4); Mentor Administration's Documents rows confirm by a second click and Acknowledge is drawn in the grid cell (UI-10); the roster and two other tables are wider than a 600 px window (UI-37's fit is not applied); Chrome's own small × shows in the shared search box beside the toolbar's Clear; `GET /ops/api/submissions` still computes counts nobody reads; `assignments/CLAUDE.md` 1.11 and `mentoradmin/CLAUDE.md` 1.12 carry a stale "until the coordinator's release" sentence. **Update 12-14-26 (v0.474.0, the second wave):** converted: Client, Partner and Funder Management (every grid, the partner and funder tabs included) and the shared Feedback tab; Event Administration (events list, Registrants, conversion, Campaigns); the Training center, the Training report and My training record; Analytics (metric library, pages list, Suggestions, dashboard rows tables, the drill-down); Central services (Reports, Chapters, People, History), My reports and Across the network; Server Administration (servers, a server's actions); the Ambassador pages; My clients on the home page (hosted by its panel's Options, UI-38). The shared toolbar keeps its drop-down at the right end when it wraps (it opened off the screen below about 720 pixels on the live systems) and gains `bar.visit`. **Still not converted:** the ranked list and the two-field table in `frontend/shared/charts.js`; Marketing Management's three older Lists screens. **Owed:** the live check as real non-administrators on the Association's system; Doug's review of the helpers' judgement calls (the release review of 12-14-26); republishing `training-courses.md` and `training/training-guide.md`; the final clean-up of `grid.js` (partly possible now); words breaking mid-word at 600 pixels on Central services' Reports and the events list, which predate this release (UI-37's fit is not on there). **Live check 12-14-26 22:26, as Admin, read-only, on the Association's system:** passed on Partner and Funder Management, Event Administration, Training, Analytics (dashboard tables, the Manage view, a drill-down), Central services and My reports, Server Administration, and every drop-down at a narrow width; not judged as Admin: Client Management, My clients, the Ambassador Program's My activity, loading on scroll. **Found, not fixed:** Funder Management's Filter opens an empty panel where every status is blank; Mentor Administration's roster makes the page scroll sideways at 600 pixels; a fixed help line sits under the Ambassador Program's My activity grid; the home page's dashboard tables keep their line under the table (left unchanged on purpose, to be ruled). **Update 12-15-26 (v0.474.1):** repaired: Funder Management's empty Filter panel (the shared toolbar offers a filter only while it has something to choose, for every grid); Mentor Administration's roster and a mentor's Documents grid fit the window with the UI switches on; the line under the Ambassador Program's My activity grid moved into the Correct your report pop-up. **Still open:** the roster scrolls the page sideways at 600 pixels with the UI switches off (Cleveland's production; the shared grid fits only with `UI_GRIDS` on); `mentoradmin/frontend/styles.css` still caps the page width with the switches off (UI-4, Doug's ruling); a first line under the title on My activity and on Login faults (UI-7); whether UI-31 gains the sentence "a filter with nothing to choose is not offered" (Doug); no "(none)" choice for records with a blank status (not built; Doug's call); the home page's dashboard tables keep their line under the table (to be ruled). **Live check 12-15-26 00:22, as Admin, read-only, on the Association's system (v0.474.1):** passed: Funder Management shows no Filter where every status is blank, and Partner Management's Filter opens with a choice; Filter still opens with choices on Mentor Administration, User Administration and the events list; the roster fits a 600-pixel frame with the Mentor column pinned; nothing sits below My activity's grid; eight addresses without the final slash land on their pages; Clear sort restores the drawn order on an Analytics ranked list and on a home page table; no console error. **Owed:** a mentor's Documents grid at 600 pixels (no training mentor has documents); the Correct your report pop-up opened on a real report (needs a sign-in linked to a mentor profile). **Seen:** Clear sort on Analytics' ranked list and on the home page's tables is a button under the grid, the ranked list being not yet converted and the home page's line still to be ruled. **Update 12-15-26 01:17 (v0.476.0):** Doug's ruling GS12 (12-15-26, option B of three: "make home page tables plain lists"): the home page's dashboard tables do not sort or resize and have nothing below; the ranked list and the two-field table are converted wherever the toolbar's script is loaded, each with its own memory. **Owed:** the live check on the Association's system; a record's Analytics tab, Marketing Management's campaign tab and the older home page on screen; Doug's ruling on the count's noun ("8 records" for a ranked list of 8 mentors); the text for `analytics/CLAUDE.md`. **Left to convert:** Marketing Management's three older Lists screens, then the clean-up of `grid.js`. **Update 12-15-26 14:20 (v0.485.0):** two of this item's open questions are settled by #137: UI-31 now says a filter with nothing to choose is not offered (FC5), and a blank status is found with "Not set" (FC4), so no "(none)" choice is needed. Still open here: the roster's width with the UI switches off; the first line under the title on My activity and Login faults; the count's noun on a ranked list; Marketing Management's three older Lists screens and the clean-up of `grid.js`. **Update 12-17-26 (v0.500.0):** Marketing Management's three older Lists screens converted (Doug's ruling 12-17-26: convert, not retire; reviewed on a local copy). Every grid is now converted but the Integrations tables (by decision). **Owed:** the live look with `CAMPAIGN_LIST_SCREENS` off as a real non-administrator; the clean-up of `grid.js` (`filterChips`, `countText`, `multiFilter` have no caller outside it; `setup/frontend/app.js` and `servers/frontend/app.js` still need the status line checked). **Update 12-17-26 16:15 (Doug's answers from Your list):** (a) User Administration and the email templates get the Directories' full-height layout; (b) Period stays at Last year; (c) Login faults opens on unacknowledged faults; (d) a ranked list's count names what it counts ("8 mentors"). (a), (c), (d) with a helper on `feat/129-rulings-acd`. **Update 12-17-26 (v0.502.0):** rulings (a) (User Administration's accounts list and Logins and their Contacts, and the email templates, keep the toolbar in sight), (c) (Login faults opens on unacknowledged) and (d) (a ranked list counts what it ranks, `analytics.builder.ranked_noun`) released. **Owed:** the tester's check; UI-31's Built paragraph; the Metric editor preview still says records. **Update 12-17-26:** Doug's go: "Tell staff about login faults" (`INTEGRITY_DIGEST`) switched on at the Association by Tester Admin; Mentor Administration shows Login faults (11). It may send a daily email to the alert address (recipients empty). Owed: the check that Login faults opens on the unacknowledged faults. **Update 12-18-26 (v0.503.3):** grid.js clean-up: filterChips, countText, multiFilter and the dead search box removed (about 150 lines); the status line and the UI_GRIDS test kept, because grids without a toolbar still use them. Left: UI-31's Built paragraph; unused CSS in grid.css. **12-18-26:** unused `grid.css` rules removed, released in v0.503.4; the grid pages owe one look by the tester. **12-18-26 tester sitting:** passed on the Association as Mentor Administration, Kitty Cat, Joe Mentor and Tester Admin. Login faults opens on unacknowledged faults (ruling (c)). Clear keeps that starting filter and Show everything removes it, as UI-31 rules. The toolbar stays in sight on User Administration and the email templates (a). A ranked list counts "8 mentors" (d). The home page tables are plain lists (GS12). The engagements grid's Options ▾ is checked. The `grid.css` clean-up is looked at. Still owed: Marketing Management's three older Lists screens, which show only with `CAMPAIGN_LIST_SCREENS` off (the sitting saw the newer ones); Doug's review of the helpers' judgement calls (D129); UI-31's Built paragraph; the Metric editor preview's "records". **Closed 12-21-26 20:50** on Doug's 129.8 (the 17 decisions stand).

128. **Decline an assignment, with a reason — built v0.470.0, dark until the CRM has the record type** (12-14-26 00:34; Doug's rulings D1 to D10, 12-13-26 and 12-14-26: one `CAssignmentDecline` record per decline, his option B; a free-text reason, option B; Reassign from Assignment Declined returns the engagement to Pending Acceptance, option A). **Owed:** (1) the CRM change on the Association's CRM and crm-test with Doug's go (`cassignmentdecline-entity-crm-handoff.md`: `scripts/apply_plan.sh bma crm-plans/assignment-decline.json`, then `scripts/migrate_assignment_decline_roles.py`, each a dry run first), then production, Boston and Lakeside at a Sunday slot; the roles script has never been run against a CRM; (2) the live check as a mentor and as Client Administration; (3) Analytics: `CAssignmentDecline` must be added to the builder's `BUILDER_ENTITIES` before declines can be counted by mentor or month; (4) settled as built: the declining mentor keeps access until reassigned; a co-mentor may not decline; Accept is a button beside the status word; Mentor Administration does not show a mentor's declines; (5) seen, not fixed: Accept does not check that the caller is the assigned mentor, so a co-mentor can accept; Client Administration's confirm pop-up puts Cancel left of the action and closes on an outside click (UI-18). **12-18-26 tester sitting: owed check (2) passed** on the Association as Kitty Cat, Joe Mentor and Tester Admin. Quarry Street Coffee was assigned to Joe Mentor, then declined with a reason, then reassigned to Matt Mentor, ending in Pending Acceptance (D10). Reassign leaves out the current mentor, as built. The assignment-notice composer opens after Assign and Reassign, as designed. **Closed.** Carried: (1) production, Boston and Lakeside through the chapter release (PI8); (3) Analytics' `BUILDER_ENTITIES`; (5) seen, not fixed.

127. **Three field additions — built v0.470.0, dark until the CRM has two fields** (12-14-26 00:34; Doug's rulings 12-13-26: Go To Market Date on the client business profile; the client's birthday from the Contact's existing Birthday field, his option A; Client Preferences on the mentor profile). **Owed:** (1) the CRM change on the Association's CRM and crm-test with Doug's go (`field-additions-crm-handoff.md`: `scripts/apply_plan.sh bma crm-plans/field-additions.json`, a dry run first; expected fingerprint on a CRM with neither field `4bf690a851d3`), then production, Boston and Lakeside at a Sunday 17:00 UTC slot; (2) the live check; (3) decisions waiting: Client Administration shows no client business profile field anywhere, so Go To Market Date is in Client Management only; Mentor Administration's record shows Client Preferences only with `UI_PILOT` on; whether the mentor match should weigh Client Preferences; none of the three saves is in the action history (Client Management records no Details save by ruling; My Profile records no mentor's own profile save); (4) seen, not fixed: the Details tab's date boxes are native inputs (UI-11); `sessions/frontend/styles.css` caps a full-width form row at 72rem (UI-4); `mentor-administration.md` has no revision header and names the organisation directly. **12-18-26 tester sitting: owed check (2) passed** on the Association as Joe Mentor. Go To Market Date was saved and kept (Mar 1, 2026). A future date is refused by design ("cannot be after today"; the check's text had typed 03-01-27). The client's birthday is shown, and Client Preferences was saved and kept and is not in the website preview. **Closed.** Carried: (1) production, Boston and Lakeside through the chapter release (PI8); (3) the decisions waiting; (4) seen, not fixed.

126. **Ambassador activity: social media platforms and a Zipcode — built v0.470.0, dark until the CRM has three fields** (12-14-26 00:34; Doug's rulings AP1 to AP8, 12-13-26: a new CRM field for the platforms, option A; the box labelled "Zipcode" on the title and phone row; the ZIP code is the person's or business's, or the event's). **Owed:** (1) the CRM change on the Association's CRM and crm-test with Doug's go for each (`ambassador-activity-crm-handoff.md` § 5: `scripts/apply_plan.sh bma crm-plans/ambassador.json`, a dry run first; expected three `create field` lines), then production and Boston when the program reaches them; (2) the live check on the Association; (3) **Analytics cannot yet count by platform or by ZIP code**: `CAmbassadorActivity` is not in the builder's `BUILDER_ENTITIES`, the breakdown counts a multiEnum as one combined value, and a nine-digit ZIP code groups apart from its five-digit form — one small engine item; (4) Mentor Administration's read-only ambassador tab receives the new values and does not draw them; (5) at 600 px the My activity grid's Correct button wraps a few letters per line (older). **12-18-26 tester sitting: owed check (2) passed** on the Association as Joe Mentor and Mentor Administration (T126-1, T126-2). The check expected a platform and a Zipcode on one report; by AP1 and AP8 they belong to different activities, as built. Seen, not diagnosed: the new report showed in My activity only after a reload, although `loadMine()` runs after the save. **Closed.** Carried: (1) Cleveland's production and Boston reach the fields through the chapter release (PI8); (3) Analytics by platform and ZIP code; (4) the Ambassador tab does not draw the new values; (5) the Correct button's wrap at 600 pixels; the My activity reload, to look at.

125. **My Profile: one profile page for every member, designed and closed, not built** (12-13-26 22:20; Doug's rulings 12-13-26). One page for every signed-in member, named *My Profile*, opened from the menu under the member's name above My Settings, and removed from the header's row of applications. Every member sees Contact information, Personal details (birthday, spouse name), Personal interests and photo; a member whose type is Mentor (a blank type counts as Mentor) also sees the mentoring sections and the website preview; a member typed Member sees none of them. *Personal interests* keeps its name and its place on the member record (option A; no CRM change). My Settings links to My Profile and no longer edits name, phone or photo, which replaces ruling MS2's split; a sign-in with no member record gets the sections stored on the Contact record. The page says which fields fellow members see. Its address stays `/mentorprofile/`. Built as its own release after v0.469.0. **Built v0.470.0 (12-14-26 00:34).** Owed: (1) the live check on the Association as a mentor, a member typed Member and a sign-in with no member record; (2) not every sign-in has a Contact (`users/contact_link.py` links one only through a mentor profile), so a staff account with neither has nowhere to store a birthday or spouse name — the member plan's cure is a member record typed Member for every person (#102); (3) Mentor Administration's completeness check ignores the type, so a Member reads Incomplete until three mentor requirements are ticked (`mentoradmin.service.check_completeness`), not changed; (4) History still names the place of a change "My Mentor Profile", a value of the CRM's `app` list on `CActionLog` — add "My Profile" to that list on each CRM, then change `core/action_log.APP_MENTOR_PROFILE`; (5) DONE in v0.472.0's documentation pass — the root `CLAUDE.md` still said My Mentor Profile, the Mentor Team gate, `MENTOR_PROFILE_ALLOWED_TEAMS` and MS2's wording — to be corrected in one documentation pass; (6) LinkedIn stays in the mentor-only Public profile section though the directory shows a Member's — Doug's call; (7) `training/training-guide.md` has a published twin that now differs by one line. **12-18-26 tester sitting:** owed check (1) passed as a mentor (Joe Mentor) and as a sign-in with no member record (Tester Admin). The check as a member typed Member could not run, because no sign-in on the Association is typed Member. It needs one save on training data, with Doug's go: Mentor Administration sets Type = Member on a training sign-in that does not mentor. Items (2), (3), (4), (6) and (7) are unchanged. **Update 12-20-26 (v0.506.1):** fault found in the sitting of 12-20-26: a member whose teams cannot read `CMentorProfile` (Sally Sponsor, Sponsor Management Team only) could not open My Profile. Repaired on Doug's 125.1: the member's own profile is read and saved under the org-wide key only when the CRM refuses the member (`mentorprofile/service.OwnProfileClient`); the CRM history then names the application as modifier. Owed: the live check as Sally Sponsor. **Closed 12-20-26 22:57:** the repair passed live on the Association (Sally Sponsor opens and saves My Profile).

124. **Analytics is opened only by the Analytics team; the figures two teams lost are to be drawn where they work** (12-13-26 22:20; Doug's ruling 12-13-26, option C; built v0.469.0). **Owed:** (1) **the build that closes the gap**: the Feedback page inside Mentor Administration and Submission Admin, and the Ambassador Program page inside the Ambassador review page, drawn by the same engine — missing today are an endpoint that renders a named system page for a host application under the host's own team gate, a declared rule for which host may show which page, refresh, date range, drill-down and export for a hosted page, and the container and chart scripts on those three screens; (2) on each system set *Analytics — view* and *Analytics — author* to the Analytics team only, with Doug's go for each: the Association's *view* reads "Analytics Admin Team, Mentor Team" (read 12-13-26 21:53, widened for the analytics upgrade's stop 3); Cleveland's production, Boston, Lakeside and crm-test not yet read; and read who is on the Analytics Admin Team in each CRM, since membership is now the only way in; (3) the evaluation demo's step 8.3 and the ambassador demo's steps 4.5 and 4.6 send a training sign-in into Analytics: put Mentor Admin and Mark Marketing on the Analytics Admin Team at the Association, or rewrite the steps once (1) exists; (4) `ambassador-program.md` and `ambassador-program-overview.md` were published to the docs site and now differ from the repository copies. **12-18-26:** Doug: "124: yes, let's discuss where the lost figures are shown." Kickoff `coordination/kickoff/124-analytics-access.md`; the design session waits on Doug opening it. **Update 12-19-26 18:26 (v0.505.0):** plan 1.0 (AA1 to AA7) handed over (124.3); tasks 2 to 6 built and released dark behind `HOSTED_FIGURES`: the named-code-tables rule, the hosted engine, Feedback figures in Mentor Administration and Submission Admin, Program figures in Ambassador Review; a narrow-screen packing fault fixed. Owed: task 1 (the four systems' Analytics readings, then Doug's go per system), the switch at the Association with Doug's go, his review of the pages, task 7 (courses and guides). Found: no Ambassador figure is built in the metric builder, so its drill-down lists no records. **Update 12-22-26 12:25:** task 1 done, nothing to change: every system already names only the Analytics Admin Team (`prds/124-analytics-settings-record.md`); Boston's team has no members. Task 7 being written. Next: `HOSTED_FIGURES` on at the Association, the three pages checked, then Doug's look.

123. **The home page design is closed and built (v0.469.0); its live check and its guides are owed** (12-13-26 22:20; Doug's design discussion of 12-13-26 with the coordinator session, every ruling one question at a time; `CHANGELOG.md` 0.469.0; `prds/home-page-plan.md` 1.27; `UI-STANDARDS.md` 0.38, UI-30 and UI-38). The rulings: no Applications button (one *Applications ▾* below 720 px, his option B); *System Admin ▾*; Analytics under *Marketing ▾*; *Log an activity* in the member's menu and no Ambassador Activity link in the bar; *Public pages ▾* beside Directories (option A) and no Public pages panel; one *Options ▾* per panel; a hidden panel is shown again in My Settings; an empty panel takes one line; *My Events* (sessions plus registered chapter events, seven days, option B); *Chapter Events*; *My Analytics* as its own dashboard location (option A); *Chapter Analytics* for every member (option A); *Items awaiting processing* in Reminders only (option A). Not taken: members choosing the order of panels; switching `HOME_V2` on in Cleveland's production (#109). **Owed:** (1) the live check on the Business Mentors Association's system as an administrator, a mentor and a marketing member at three widths, run by a helper in Doug's Chrome; (2) on each system, read Analytics → Manage → Pages for a stored copy of the home page (`system-overview`, tagged *customized*) that still holds *Items awaiting processing* or a list with no *Visible to*; (3) `my-settings.md`, `analytics-guide.md` and the home page's guide published after Doug's review; (4) decisions waiting, nothing changed: Chapter Events keeps its two filter tick boxes on the panel (UI-31) — move them into Options ▾ or not; a member with a mentor profile who is not on the mentor team gets no My Analytics; a ranking on Chapter Analytics names people to every member unless its panel names teams; "this year" is cut at UTC midnight; registered events are matched by the member's chapter email address; (5) seen, not fixed: with `UI_HEADER` off the member menu shows the literal text `{abbr} Documentation`, and the menu reads "My settings" on the older path and "My Settings" on the shared one; the events read runs twice per home page load (My Events and the rail). **12-18-26 tester sitting:** passed on the Association as Tester Admin, Joe Mentor and Mark Marketing at 1440 pixels (T123-2 to T123-4). `system-overview` is not customized. System Admin sits under More ▾ for Tester Admin, as UI-30 rules for a full row; the check's text expected it in the row. Still owed: (a) the 900- and 600-pixel widths, which need a width command in `scripts/tester/browser.py`; (b) item (2) on Cleveland's production, read-only, when Doug names it for the tester; (c) Doug reads the three guides (D123). Item (4)'s named rankings question is settled by #133 (v0.503.5). **Closed 12-21-26 20:50** on Doug's 123.1 and 123.2; owed when HOME_V2 is switched on at Cleveland's production: look for an old customised `system-overview` page there (Analytics → Manage → Pages). **12-22-26 15:31:** the new home page is on at Cleveland's production. 123.2 read there: an old customised `system-overview` ("System Analytics", 6 panels) and `full_analytics` ("FrontPage Analytics") are both flagged for the home page, which draws `full_analytics`, four totals. For Doug: which page it should draw, and whether to reset the old one. To repair: at 1,132 pixels the My Events panel's "Nothing scheduled in the next 7 days." wraps against its title.

122. **Faults seen across applications in the 12-13-26 test sitting, and how that sitting was run** (12-13-26 20:12; found by Claude's helper sessions running the owed live checks in Doug's Chrome on the Business Mentors Association's system at v0.468.0; the page that lists the checks is https://claude.ai/artifact/Bbnas7JJDbmuBvrycLh9m3, `prompts/test-sitting-2026-12-13.html`). The faults that belong to one feature are on its own item (#87, #102, #110, #111, #121); these belong to none. **Each seen, not investigated:** (1) **System Settings loads in about 20 seconds**: at page load `GET /api/portal/preferences/grid.setup.settings` ran at least 14 times, each answered 200 in 4,691 to 5,537 ms (log ids f61d7fd93726 to a9af120c2964, in report 3B0C504F at the Association's Central services), then three more times after a save in 77 to 149 ms; (2) **the footer runs "All rights reserved." into the version with no separator** on Central services, and on a page read while signed in as Joe Mentor ("All rights reserved.v0.468.0 (Production)", as read from the page text; a visual gap may exist), while System Settings shows "All rights reserved. · v0.468.0 (Production)"; (3) **a completed course cannot be read again**: a ticked step does not open when its title is clicked, so someone returning to a course sees only the step titles; (4) **Mentor Administration's list shows the Created date in UTC** (2026-12-14 for a profile made Dec 13, 2026, 7:42 PM local). **How work is coordinated since 12-13-26 (Doug's decisions that day, after thirteen sessions had run at once: one version number claimed by two worktrees, one item number taken twice, seven pushes in 26 minutes each cancelling the build before it):** one coordinator session assigns every version number and every number in this file; merges to `main` go one at a time through it; a live check is run by Claude's helper sessions in Doug's Chrome, with Doug making each sign-in, and Doug is asked only for a sign-in, a change to production or a judgement. **Doug's choices of 12-13-26:** `scripts/export_client_contacts.py` stays where it is in the Dropbox working folder, untracked (his option C); the branch `docs/shrink-claude-md` is to be deleted, on this computer and on GitHub (his option A); the sitting's faults are recorded here and fixed through the work queue, not at once (his option A). **The fix round of 12-13-26, v0.468.1 (12-13-26 20:41; three helper sessions in their own worktrees, merged and released once by the coordinator):** fixed, see `CHANGELOG.md` 0.468.1: (1) the 14 repeated requests on System Settings, though the 5 seconds each took is unexplained — read the Association's web log timing lines for ids f61d7fd93726 and a9af120c2964: tens of milliseconds means the wait was in the browser, about 5,000 means the server was slow and needs its own item; (2) the footer separator, on about thirty pages; #121's observations C and D, and a leak found while fixing C (a setting's new value sent unhidden in a report); #110's three Email templates faults and the course at revision 2.0; #102's wording and Created date; #111's "Co-mentor removed."; #118's two misleading messages. **Not faults:** (3) a completed course re-opens since v0.432.5 behind `UI_COURSES` — read that switch on the Association before treating it as open; (4) the two values nobody entered on a new mentor profile (`industrySector`, `howDidYouHearAboutCBM`) are not written by the application: read each CRM's field default in Entity Manager and clear it (a CRM change; inferred from the code, not read on a CRM). **#118 corrected:** the Association has a Google Workspace connection, from System Settings; what it lacks is permission to create mailboxes. Doug's ruling 12-13-26, option A: the guard stays, and the Association's connection is given the create-user permission and the *Create missing mailboxes* tick, his Google setup work; #102's stop 2 waits for it. **Decisions waiting for Doug, nothing changed:** (a) the sign-in setup runs again on every save of an Approved or Active profile with no sign-in, by design (`update_mentor`), writing one more "did not complete" History row each time — leave it, run it only on a status change with a *Set up the sign-in* button, or skip the History row when the failure repeats word for word; (b) a report's *What the reporter did* holds clicks and list choices, never typing or F1 (never in the build; CS10 does not rule on it) — leave it, add a line per box typed in by label only, or add the typed text too. **Seen near the fixes, not touched:** the Workspace Directories and User Administration grids have the same remembered-sort fault the Email templates grid had (`serverSort: true` fixes each); the Email templates grid still pages by Previous / Next against UI-22 and the editor uses the browser's own leave warning against UI-28; `setup/frontend/app.js` and the template editor write errors on the page against UI-18; User Administration has a green saved line of the kind removed from the editor; `email-management.md` lines 256 and 269 still say eight event emails; a failed provisioning run's History row reads "CRM login created — did not complete"; a sign-in made for a person with no last name is given the last name "Mentor", wrong for a member; *Add a member*'s help text promises a mailbox where none can be made; other fixed texts in Mentor Administration still say mentor for a member; form-encoded request bodies are not masked in a report (none is posted today) and the secret-name list has no `credential` or `private`; a request's time in a report is measured when the page handles the answer, so it includes time the page was busy; no training submission with a `bma.test` address is seeded, so the course's step 5.2 can only warn; the practice template "XX Practice" of 12-09-26 is still on the Association and needs Doug's yes to delete; `CLAUDE.md` § Environment indicator describes the footer without its separator. **Update 12-17-26 16:15 (Doug's answers from Your list):** (a) keep retrying, but skip the History row when the failure repeats word for word; (b) a defect report's trail adds one line per box typed in, by its label only; both with a helper on `fix/122-rulings`. (c) delete XX Practice: needs an administrator sign-in at the Association; done with the next administrator sign-in there (topic 144's tester administrator, or the clean night's step (d)). **Update 12-17-26 (v0.502.0):** (a) a repeated sign-in failure adds no History row (one CRM read per failing save); (b) the defect report's trail adds "Typed in <label>", never a value or a password box (`frontend/shared/busy.js`). (c) XX Practice: to be deleted by Tester Admin. **Owed:** the tester's check; Jodit's editor may show as "a box with no label". **Update 12-17-26 16:37:** (c) done: XX Practice deleted by Tester Admin with Doug's go. (b) not yet read live: the report form shows only the count of steps. **12-19-26 05:49:** sitting of 12-19-26: (b) passed with a finding, repaired in v0.504.0 (a search counts as filled in); one test report sent (395F4433); (a) could not run (no profile fits). Doug to choose whether the button shows the reference (122.5). **Update 12-19-26 18:26 (v0.505.0):** after sending, the defect report's Send button shows the central reference ("Sent, reference XXXXXXXX ✓", up to 6 seconds; otherwise "Saved, waiting to send ✓") and the form stays open until Close (122.5, 122.6; UI-18 exception). Released on Doug's 122.7. Owed: the tester's check on the Association; (a) still needs a profile whose provisioning did not complete. **Closed 12-20-26 22:51** on Doug's answer 000.6 ("Decision 1: A, close all six.").

121. **More in a defect report: built, owes its live check** (12-13-26 18:00; Doug, 12-13-26: "We want to know which application and which form is open. We also want the last commands issued, and the data returned."). Ruled 12-13-26, option B of three (`prds/central-services-plan.md` CS10, revision 1.8): a report also carries what the last 10 requests sent and received (8,000 characters a side, secrets hidden), the server's message on a refusal, a request id the server writes at the end of its timing line (`id=`), the last 30 things the member did, the form open and its messages, the last 20 console messages and the page's age. **Built v0.466.0 (12-13-26)** behind `REPORT_DETAIL` (off by default, System Settings → Features, *Central services — more detail in a report*): `frontend/shared/busy.js` keeps them (the bodies in memory only), `reportform.js` sends them with a *Leave out* button for the bodies, `reporting/delivery.py` keeps them only with the switch on, `central/reports.py` cleans them and masks secrets again, the central report page shows them. Checked locally in Chrome (bodies, masking, ids matching the log line). Numbered 0.466.0 because two sessions already hold 0.464.0. **Owed:** stop 2, the switch on at the Association and Doug filing a defect after a save, then reading it on the central system (runbook https://claude.ai/artifact/1TX1V7Rg176SMeZTvYqhuD, `prompts/report-detail-stop2-runbook.html`); then the switch at the other chapters, which also need `UI_HEADER` and `UI_HELP` (#114). **Stop 2 run 12-13-26 19:27 to 19:31, signed in as Admin (run by Claude's helper sessions in Doug's Chrome on the Business Mentors Association's system at v0.468.0): all 26 steps passed; Doug's declaration owed.** The setting *Central services — more detail in a report* went from Off to On and is left On at the Association (undo: Off, or *Reset to deployment value*). Two test reports are left at the Association's Central services, references 3B0C504F ("Stop 2 test: the detail switch save") and 11173B47 ("Stop 2 test: left out"), both New; the second reads "The reporter left out what the page sent and received." with no request lines. **Seen, not investigated:** (a) System Settings sat on "Loading…" about 20 seconds (#122); (b) in *What the page sent and received*, the Received side shows the setting's name as `"key":"(hidden)"`: the hiding of passwords and keys appears to catch the word "key" used as a field name; (c) *What the reporter did* leaves out typing in the *Filter settings* box and the Reason box and pressing F1, and on the second report leaves out the first report's form entries and its *Send report* click; (d) *The form* reads "Form or pop-up: Not set", "Field last used: Your question", which is the Help pop-up's own question box, while the form's row in the pop-up said "No form open"; (e) Central services' footer runs "All rights reserved.v0.468.0 (Production)" (#122). **The runbook's wording against the screen, owed:** step 1.5's pop-up is headed with the setting's name, not "Change setting"; step 3.2's "Central services tile" is a link in the Applications bar; step 4.1 reads as if Help were closed, and it is still open; step 4.7 needs "← Back to Reports" after the reload; step 4.5's line also says "The report is sent without it."; step 2.1 omits *My reports*, and "Saved" shows as "Saved ✓". **Update 12-17-26 15:35:** Doug declared stop 2 passed ("121: stop 2 passed."). **Next:** switching *Central services — more detail in a report* on at the other chapters, each with his go; they also need `UI_HEADER` and `UI_HELP` (#114). **Closed 12-20-26 22:51** on Doug's answer 000.6 ("Decision 1: A, close all six.").

120. **The three chapter CRMs' roles are crm-test's of 08-31-26, not the standard** (12-13-26 17:49; found tracing the Mentor Role's partner edit for #111). Read-only, as each administrator, on the Association, Boston and Lakeside, every role against `prds/chapter-network/roles-standard/prod-capture-2026-08-31.json`, normalised. The chapters were built by `scripts/rehearsal/apply_api_half.py` from `prds/chapter-network/rehearsal-2026-08-31/crmtest-capture/`, which holds crm-test's side of the 08-31 ruling table (`differences-2026-08-31.md`) from before crm-test was aligned; the ruling (production is the standard) never reached them. What carried over, on all three: **the org-wide API key's `delete: all`** on 18 record types (group A, sanctioned on crm-test only: "production, and every chapter, must never grant the API delete"); the Mentor Role's partner edit at *own* (standard *no*); the Mentor Role reading `CCommunication` and `CConversation` only (standard: create and edit own); the Client Assignment Role's and ClientMentorIntakeRole's `User` grants the other way round; Assignment Permission *all* on the API role (standard *not-set*, though production needs *all* with Team read, see the roles memory); the Report and Report Category entries absent (removed at build for the missing add-on). Many other differences are later, intended additions (record types built after 08-31). **Doug's choice A (12-13-26):** bring the chapters to the standard group by group, the API key's delete first. Kickoff prompt `prompts/chapter-roles-alignment-prompt-v0.1.md`, approved by Doug 12-13-26, not started. **Owed:** the session; each group applied on each CRM only with Doug's go.

119. **A course the member may not take says only "That course was not found."** (12-12-26 00:59; found by Doug 12-12-26 opening the Chapter News demo on the Business Mentors Association's system while the normal window was signed in as the training sign-in Joe Mentor). The refusal was correct: the course's application is the Chapter News page, which only a CRM administrator or a member of the publishers' team (Marketing Admin Team) may open, and the web log showed `GET /api/courses/chapter-news-demo 404` twice at 05:50 UTC. But the message hides the reason, so the member cannot tell a missing course from a sign-in that cannot open it, or from a switch that is off. **The 404 is deliberate today**: `courses/router.py` answers a course the member may not take "in the same words as an unknown id, like every other gated record in this application" (TR2, TR3; the same rule as events). **Decided 12-13-26 17:55 (Doug, option A, as recommended): a known course the member may not take names the application it needs, the team that opens it (from the default settings) and the person signed in; an unknown id keeps "That course was not found."** This is an exception to TR2 and TR3's same-words rule, for training courses only (they hold nothing private: the repository is public). **Built v0.467.0 (12-13-26), committed, not pushed; owed: Doug's check on the Association as Joe Mentor.** The two choices were: (A) keep the 404 for an unknown id, and for a known course the member may not take say which application it needs and which team opens it (this reveals that the course exists, which is harmless for training material); (B) keep one message for both, but word it to name the likely causes ("not found, or your sign-in cannot open the application this course is for"). The Training center arc (#113) closed 12-12-26 without it, so this is a small build of its own (`courses/router.py`, the course page's message, a test; the router's docstring and `prds/training-app-plan.md` record the exception); the course page's "Return to your courses" link should be checked against UI-9 at the same time. **Published 12-13-26 as v0.467.0** (commit 941744cc on `main`, in the coordinator's batch). **Check run 12-13-26 19:35 to 19:37, signed in as Joe Mentor (run by Claude's helper sessions in Doug's Chrome on the Business Mentors Association's system at v0.468.0): both messages word for word as ruled; Doug's declaration owed.** `/courses/chapter-news-demo` reads "This course is for people who can open Chapter News (Marketing Admin Team). You are signed in as Joe Mentor." with "Return to your courses" below; `/courses/no-such-course` reads "That course was not found." Runbook https://claude.ai/artifact/XKBvC3QKdbWzmi2UnM63oL (`prompts/course-refusal-119-check-runbook.html`). Still owed: the link against UI-9; Doug's run of the Chapter News demo (#89).

118. **The Business Mentors Association's system cannot create mailboxes: Email Setup has no Google Workspace connection** (12-13-26 12:28; found by Doug at step 1.11 of the #102 stop 2 runbook, where Mentor Administration's Email Setup *Test connection* said it is not ready). With no connection, provisioning skips the mailbox step and still makes the CRM sign-in (`mentoradmin/service.py`), so every mentor and member made there has a sign-in whose `@mentorsassociation.org` address has no mailbox behind it. Doug's choice A (12-13-26): stop 2 runs without a mailbox, and the setup is done separately. **Doug's choice A (12-14-26 03:03): switch mailbox creation on fully at the Association for the functional test; every test mailbox is a licensed account to delete afterwards. Correction: the connection exists (it comes from System Settings and passes the lookup test); what is missing is the create and group permissions in Google and the *Create missing mailboxes* switch.** **Done 12-14-26 03:22:** Test Integration at System Settings showed all 7 scopes granted, the delegated administrator a super administrator and the All Members group `allmembers@mentorsassociation.org` entered, so nothing was missing in Google; *Create missing mailboxes* switched On there (override, reason recorded). **Owed now:** Doug's proof with Mia Membertest and the deletion of her test mailbox (runbook https://claude.ai/artifact/JeRDnd7Lr346XxBAjwNGSe, revision 0.2, 13 steps); then every test mailbox made during functional testing is deleted in Google. **Owed:** a Google Workspace service account with domain-wide delegation including the user-create scope, a delegated administrator with User Management rights, and the members group address, entered at Mentor Administration's Email Setup; its own runbook; then a mailbox test. **Update 12-14-26 21:41 (Doug's proof run failed at the login step; repaired in v0.474.0):** the mailbox and its group membership were made, then creating the CRM login timed out after 20 seconds while the CRM spent about 60 seconds failing to send its welcome email (mail ports blocked, #76 (6)); the same pattern is in the CRM's logs on 11-16-26, 11-17-26 and 11-29-26. v0.474.0 follows a timeout with a lookup and links the login, shows the temporary password at every ending, and never creates a login under a second name after a failed read. **Owed:** (a) Doug's reading of User Administration for `membertest` and of Mia Membertest's chapter email line; (b) after the release, save her record again (expected: the existing login is linked), then the proof again with a new test member, since Mia's temporary password was never shown; (c) reset or delete Mia's mailbox in Google Workspace; (d) whether the three earlier runs left unlinked logins; (e) the provisioning pop-up's Close button is greyed out while a run works, which predates the never-grey-out rule: Doug's approval to change it. **Update 12-14-26 22:26:** v0.474.0 live; the live check read User Administration: one account, `mia.membertest@mentorsassociation.org`, Active, Mentor Team, so the CRM had made the login. Doug saved Mia Membertest again on the Association's system and the pop-up showed all three steps successful (his report; the login is linked). (a) and the first half of (b) are done. **Still owed:** the proof with a new test member, to see the temporary password shown; (c), (d), (e). **Update 12-17-26 (v0.500.0):** (e) done: Close is never greyed out; a press during a run says why and keeps the window open. **Update 12-17-26:** proved. Doug's approval of Tess Tester created her chapter mailbox and showed its temporary password (runbook "144 — approve Tess Tester", every step passed). Owed only: Mia Membertest's mailbox reset or deleted in Google Workspace, once topic 140 no longer sends from it.

116. ~~**Central services — phases 1 to 5 done, phase 6 owed**~~ **CLOSED 12-13-26 (stop 6 passed at Finger Lakes, Doug)** (12-12-26 23:10; plan `prds/central-services-plan.md`, CS1 to CS20). **Phase 1 built v0.449.0 (12-12-26), pushed 20:49, live everywhere `main` deploys; stop 1 passed on the Association 12-12-26** (Doug, every section of the runbook https://claude.ai/artifact/DfgRj5whk2huVphoD3gTzA): `CENTRAL_SERVICES` and `CENTRAL_REPORTING` on at the Association only, which is both the central system and the enrolled chapter *Business Mentors Association*. Announced at stop 1: an enrollment code works for 72 hours; one token per chapter serves every central service. **What the central deployment needs to run with no CRM (CS3; phase 6 depends on it)**, found by booting the application that way 12-12-26: (1) live mode refuses to start without a CRM key, so it runs in dry run, which names it *Dev* in `/healthz` and the footer — it needs its own environment label; (2) every sign-in goes through the CRM, and with no CRM address the portal login crashes (500, not words) — the central screens and System Settings are reachable only through phase 2's hand-off, and its settings change only in the deployment configuration until then; (3) the five public intake forms and the newsletter form are served on every deployment and in dry run accept submissions that go nowhere — the central role needs them off; (4) `log_action` writes the CActionLog row through the CRM, so the central system's administrator history is lost — it needs a history table of its own; (5) the worker is quiet in dry run, but with dry run off would run the receipt sweep, the schema check and the nightly tests against no CRM; (6) the database, Alembic and `/healthz` work unchanged. Plan revision 1.1 (Doug's review of 12-12-26: CS7 keyed by the chapter's internal user id, CS9 replaced, CS11, CS13, CS19 and CS20 amended) committed 12-12-26. Phase 2 prompt `prompts/central-services-phase-2-prompt-v0.1.md` approved by Doug 12-12-26. **Phase 2 built v0.452.0 (12-12-26), pushed 22:51, live everywhere `main` deploys; stop 2 passed on the Association 12-12-26** (Doug, every section of the runbook https://claude.ai/artifact/PgZY4iw2gFuVehfvsgNb4k, revision 1.1: the shared header replaces the central page's own *Signed in as* line, so the page no longer names the person's central role; only the People grid's Roles column does). Doug Bower is the Association's central administrator. It solves item (2) for everyone but the first administrator: people sign in through their chapter's tile (a one-time ticket over the chapter API, API 1.1). Announced at stop 2: the hand-off is a server-to-server ticket rather than a signature, because the central system holds only token hashes; a central session lasts two hours; while no central administrator is listed, the deployment's own CRM administrators act as one, and the last administrator's role cannot be removed. **Owed for phase 6 from this:** a central deployment with no CRM has no own sign-in, so it needs another way to name its first administrator, and a way back in if the only administrator's chapter account is deleted. CS8 amended 12-12-26 (Doug, option A; plan revision 1.2): reports start from Help's *Report a defect* and *Request an enhancement*, no page button. Phase 3 prompt `prompts/central-services-phase-3-prompt-v0.1.md` approved by Doug 12-12-26. **Phase 3 built v0.454.0 (12-12-26), pushed 12-13-26 00:05 (main at 8c23e308); stop 3 passed on the Association 12-13-26** (Doug, every section of the runbook https://claude.ai/artifact/Esds4zhewF7SC37GwQ4j2u). Doug Bower holds Administrator and Support team at the central system. Stop 3a ruled 12-12-26 (Doug, option C, "the more information the better"): the automatic screenshot stays, drawn by the page (modern-screenshot), and a report also carries the reporter's access, the screen's state, every value on the page (passwords never) and the last 20 requests; plan revision 1.3. To announce at stop 3: 10 failures and 20 requests attached, screenshot at most 1.5 MB, deleted at the chapter once accepted and kept with the report at the central system (how long after closing is phase 4), the stuck alert at 24 hours, a waiting report not editable. Phase 4 prompt `prompts/central-services-phase-4-prompt-v0.1.md` approved by Doug 12-13-26. **Stop 4a ruled 12-13-26** (Doug; plan revision 1.4): no *In progress* (A); *Live at your chapter* worked out from each chapter's reported version (B); any one committee member may schedule a *Critical* problem for an out-of-turn release (B). **Phase 4 built v0.455.0 (12-13-26), pushed 12-13-26 01:37 (main at d3714071), live on the Association 01:39** (migration `0067_central_triage`, central API 1.3): triage rules in `central/triage.py`, the report grid with filters, a report's page, the Review tab, the hand-over, the 30-day sweep in the worker, and API 1.3 for phase 5. Decided by Claude, to announce at stop 4: only problems carry a priority; the reporter never sees the owner's name; an administrator hands over one person's open reports and sees a count; a closed report's screenshot is deleted 90 days after it closes; the committee may change a priority; the support team may reopen. Owner alerts (comments, missed targets) arrive with phase 5's Reminders; until then the review view and the Owner filter carry them. Phase 6 also owes: the grid's filter memory goes through the chapter's portal preferences, so a central deployment with no CRM keeps none. **Stop 4 passed on the Association 12-13-26** (Doug, every section of the runbook https://claude.ai/artifact/V3zc6quLFyjiJ8vWhe6c9M); the decisions above are announced. The built-in administrator holds the Committee role there. Phase 5 prompt `prompts/central-services-phase-5-prompt-v0.1.md` approved by Doug 12-13-26. **Stop 5a ruled 12-13-26** (Doug; plan revision 1.5): a member sees only their own support, the count is the committee's (B); a follower's Reminder only for the changes that answer "when do I get it?" (B). **Phase 5 built v0.460.0 (12-13-26) on branch `central-phase5`, pushed 12-13-26** (numbered 0.460.0: the UI session took 0.458.0 and 0.459.0) (migration `0068_central_followers`, central API 1.4): My reports, the network's reports by summary, following and support, the report form's suggestions, the report Reminders with Dismiss, the support count and the owner's alerts on the central screens. Decided by Claude, to announce at stop 5: support implies following; the reporter counts as one supporter and cannot follow their own report; a closed report cannot be newly followed; a follower hears only of changes after they began to follow; following a report closed as a duplicate does not move to the original (the Reminder names it); the form suggests at most three open reports sharing the title's words; owner alerts clear themselves (no dismissal); a question Reminder is amber and ranks after Email, the others navy after New; My reports is a home page tile and a button in Help. **Stop 5 passed on the Association 12-13-26** (Doug, every section of the runbook https://claude.ai/artifact/TvUcqeMpBW9jipuUUr3LuC); the decisions above are announced. One defect found at step 2.17 and fixed in v0.460.1: the report form suggested a report matched only on generic words (*test*, *problem*). Mark Marketing follows and supports Doug Bower's idea there. Phase 6 prompt `prompts/central-services-phase-6-prompt-v0.1.md` approved by Doug 12-13-26 (revision 1.0). **Phase 6 started 12-13-26.** Found on the way: phase 4's sweep had rebound the worker's submission store, stopping every delivery and heartbeat on the Association from the v0.455.0 deploy; fixed in v0.460.2, pushed 12-13-26, checked live (heartbeat fresh, backlog 0). **Stop 6a ruled 12-13-26** (plan revision 1.6): the first administrator by a one-time code from the console command `python -m central.bootstrap` (Doug, option A); the way back in by the same command, the central system's own history (`central_history`, a History tab) and the label *Central* decided by Claude, to announce at stop 6b. **v0.461.0 built 12-13-26** on branch `central-phase6` (migration `0069_central_history`, `CENTRAL_ONLY`): all six items of the no-CRM list above are answered. **Stop 6b and 6c done 12-13-26:** v0.461.0 pushed; release v0.461.0 cut out of the Sunday train's place and pushed (Doug's option A), live on Boston and Finger Lakes; the production central system `bma-central` created in the Association's account on Doug's yes, at https://central.businessmentorsassociation.org (option A), with a managed database; Finger Lakes' invalid encryption key replaced on Doug's yes; Cleveland, Boston and Finger Lakes enrolled and Cleveland's `admin@cbmentors.org` claimed the administrator role (runbook https://claude.ai/artifact/6bsUb4WqLrGWXsDPdQsbba, completed by Doug). The CS12 records are written: `prds/chapter-network/DECISIONS.md` (proposals 3 and 8, the 2026-12-13 entry), deployment guide stage 18 version 0.6, work list item 8 closed. **Stop 6 passed 12-13-26 at Finger Lakes** (Doug's ruling: not at Cleveland, where switching on the shared header would change the whole interface; runbook https://claude.ai/artifact/3X73iVLW8voFC313KkC7r3, every step completed). The release stamp 7f9e288f is merged onto `main` with the close-out. **Carried, not owed by this item:** (1) members of Cleveland and Boston file reports only once `UI_HEADER` and `UI_HELP` are on at their chapter, which is #114's decision; (2) the member's and administrator's guides `central-services-member-guide.md` and `central-services-admin-guide.md` are drafts 0.1 awaiting Doug's review, then the docs site; (3) the member's page at the central system still reads *Coming to central services* (a phase 2 leftover), to retitle with the guides.

115. **Sally Sponsor cannot use Funder Management on the Association's training system** (12-10-26 19:18; seen on screen during the UI standards page audit, on the local copy at port 8010 against the Association's training CRM). The Funder Management list opens with "Could not load the session field definitions, so editing is unavailable. Refresh to retry. (Request failed (500))". Every funder record is refused: "Could not load record: your CRM role is missing read access to CSponsorProfile records — ask BMA staff to grant it." Partner Manager opens partner records normally, so the page code is probably sound and the Sponsor Management role on the Association's CRM is missing a read grant (inferred, not checked). Training for Funder Management cannot run until it is fixed. The fix goes through the CRM process: a build handoff, applied and checked as a real non-admin. Doug ruled 12-10-26 (audit question 40, option B): log it here; the funder record's Contributions and Grants tabs are audited when phase 6 converts Funder Management. **12-18-26:** seen again in the tester sitting (Sally Sponsor; Sponsor Manager Role has no CSession rights; never set up on the Association). Code repairs released in v0.503.6 (no 500 on the fields endpoint; the message names CSession). The grant waits on Doug's choice on Your list. **12-18-26 23:43:** Doug, 23:30: "115: yes, write the script; bring me Cleveland's dry run." `scripts/grant_sponsor_session_access.py` (copies the Partner Manager Role's CSession entry on the same CRM; refuses to overwrite; prints an undo copy; `--production` and `--expect` for an apply) released in v0.503.8. Next: its dry run in Cleveland's production web console; then the apply with Doug's go; the chapters at the chapter release (PI8). **12-19-26 01:51:** Doug's go 12-19-26 01:41 (115.3). The apply at 01:44 on Cleveland's production was refused (HTTP 400, "Bad field-level data. Should be object."; nothing written; dry run at 01:45 unchanged). Cause inferred: the role stores empty field rules as lists, which EspoCRM 10 refuses on any role save. Script repaired in v0.503.9 (field rules sent as objects; fingerprint unchanged). Next: dry run and apply under the same go. Also found: about fifteen older role scripts (`scripts/migrate_*_roles.py` and others) send role data without field rules and would be refused the same way on an EspoCRM 10 CRM; not changed, to fix together (possibly one helper in `scripts/espo_admin.py`). **12-19-26 10:18:** Cleveland production: applied with the repaired script 12-19-26 01:57 (go 115.3), read back, second dry run "Nothing to do"; output `~/.config/cbm-cleveland/undo-115/115-cleveland-apply-2.txt`; undo `--undo absent`. Doug's Cleveland sign-in (regular, Sponsor Management Team) opened every funder with no refusal (115.4); no sessions shown because none of Cleveland's 530 sessions is linked to any of its 5 funders (read 12-19-26). Doug to close (115.5). **Update 12-19-26 18:26:** closed on Doug's 115.5 ("done; close it at Cleveland"): the Sponsor Manager Role's session access stays on at the Association and Cleveland's production.

114. **The UI standards — written, not yet built** (12-10-26 00:47; `UI-STANDARDS.md` revision 0.23, rules UI-1 to UI-36, defined with Doug 12-09-26 and 12-10-26; plan `prds/ui-standards-build-plan.md` 0.2, approved 12-10-26; pilot D1: the Workspace Directories' Companies record). Doug 12-10-26: all nine phases are built before one final review on the Association; choices for it in `prds/ui-standards-build-choices.md`. Phase 1, the look, built as v0.426.0 to v0.426.2 behind `UI_LOOK`, on at the Association. Phase 2, pop-ups, built as v0.427.0 behind `UI_POPUPS`. Phase 3, the header, menu and Help, built as v0.428.0 behind `UI_HEADER`. Phase 4, grids, copying and formats, built as v0.429.0 behind `UI_GRIDS`. Phase 5, the pilot Company record, built as v0.430.0 behind `UI_PILOT`. Phase 7, course pages and screen text, built as v0.431.0 (`UI_COURSES`); each course's plain-language rewrite is owed. Phase 8, Help completed, built as v0.432.0 (`UI_HELP`). Navigation standard and Home closing the tab, v0.433.0 to v0.433.2 (12-10-26). Phase 6 not built: Doug ruled 12-10-26 that phase 6 is finished and every rendered screen checked by Claude before his one detailed review. Per-application findings in `prds/ui-standards-phase6-findings.md`; a local copy against the Association's training CRM runs from `scripts/local_association.sh` (port 8010, Doug signs in); the page audit's prompt is `prompts/ui-standards-page-audit-prompt.md`. Also owed: the Dropbox folder's catch-up, deleting its copied `UI-STANDARDS.md`, `.claude/settings.json` and `.claude/hooks/ui_standards_gate.py` before the rebase. **Phase 6 and track B, 12-10-26 to 12-13-26 (all pushed, live on the Association, switches off in Cleveland's production):** the page audit (`prds/ui-standards-page-audit.md`, revision 0.34) and Doug's rulings on its 42 questions; the shared pieces (v0.434); Client, Partner and Funder Management converted (`UI_SESSIONS`, v0.435 to v0.438: pop-ups, Overview first and compact, contact rows in pop-ups, More ▾ by width); the date control (v0.436.0); designed View screens for Contacts and Companies (v0.439, v0.440); UI-31 search and filters on the record lists, the Workspace Directories, Client and Mentor Administration, Submission Admin and Event Administration (v0.441 to v0.453); track B of `prds/ui-grid-fit-and-buttons-plan.md` (v0.448.0 tokens, v0.450.0 buttons, v0.451.0 markers, v0.453.0 filters without chips; `UI-STANDARDS.md` 0.35). **UI-31 finished, 12-13-26 (v0.456.0 to v0.459.0, pushed):** Analytics' Manage view, My Email's inbox and Marketing Management's main lists (Leads with Doug's option A: typed filters become lists where a list can exist, ZIP or city stays typed; `UI-STANDARDS.md` 0.36); stop 1 passed, stop 2 taken as passed on the Association, stop 3's look on the Association owed. Left for a ruling: Marketing Management's tables inside pop-ups (Used by, the find-people results, a list's Edit members) keep their own search; the Review tab shares the Leads filters but was not in scope; a list's members page still has a Columns choice (UI-35, flagged, not swept). **Mentor profile View screen, 12-13-26 (v0.462.0 pushed, v0.463.0 the pop-up):** Mentor Administration's Details tab and Edit pop-up, and Client Administration's mentor pop-up; stop 1 passed (Doug, 12-13-26, after his redraw of the header); stop 2 owed. The test that failed about one full run in six is very likely `tests/test_event_sponsorship.py::test_events_tab_is_on_partner_and_funder_before_communications` (failed once under `-n auto` 12-13-26, passes alone). **Still owed:** designed View screens for Partner and Funder profiles, events and submissions; whole-list loading in the directories (UI-22); the client's own survey page checked under UI-15; whether the shared navy follows a chapter's colour file (Doug); phase A2 of the grid-fit plan (the Training center session); the switched-off applications not yet checked (My Email, Server Administration); a test that fails about one full-suite run in six under `-n auto`, name not yet caught. Resume prompt: `prompts/ui-standards-resume-prompt.md`.

113. **The Training center as one grid, and rules for declaring a course** (12-09-26 13:38; found by Doug 12-09-26: Event Administration's Training button did not show *Writing email templates*, which its reminder bar named — with `TRAINING_CENTER` on, the button's `?app=events` is ignored and the course sits in a team panel nobody chose). Plan `prds/training-center-grid-plan.md` 1.0 (approved by Doug 12-09-26), rulings TCG1 to TCG7 (Doug, 12-09-26): the button filters to its application; one grid replacing the team panels; eleven columns with About; a preview pane; from the home page every course sorted by Team; `teams:` and `summary:` required in `course.yaml`, with a mismatch test (amends TC1). Phase 1 prompt `prompts/training-center-grid-phase-1-prompt-v0.1.md` approved 12-09-26. **Phase 1 built v0.425.0 (12-09-26), pushed; stop 1 passed 12-09-26** (review page https://claude.ai/artifact/P9VSihQtYBRCn2KXjLEf6q, every item approved): applications widened (Submission Admin on *Writing email templates*, Analytics on the evaluation and Ambassador demos), Chapter News's demo served, the events marketing manager course moved to `prds/events-marketing-manager-course/`. The two Analytics courses' `summary:` and `teams:` lines approved by Doug 12-12-26 01:12 (both Analytics Admin Team; the viewing course's summary ends "For the Analytics Admin Team.", v0.445.0). **12-12-26: Doug confirmed TCG2 (the grid)** against UI-31, which had named the Training center a short list on 12-10-26; UI-31 amended (`UI-STANDARDS.md` 0.32) and plan 1.1 follows UI-31's remembered filters. **Owed:** Doug's look at the two Analytics courses' `summary:` and `teams:` lines; the phase 2 prompt; phases 2 to 4 with stops 3 and 4. **Phase 2 built v0.444.0 and phase 3 v0.445.0 (12-12-26), on branch `feat/training-center-grid-phase2`, not pushed; push the two together** (phase 2 alone would empty the old page): one flat list with application names, teams and the Reminder words, `app` echoed, `GET /api/courses/{id}/outline`, the grouping retired; the grid page, toolbar, preview pane, the filters remembered per member with `?app=` overriding them for one visit (UI-31 0.32), checked in Chrome on a local copy. **Owed for phases 3 and 4:** the push, stop 3 (Doug on the Association as a real non-admin in two teams, Mark Marketing, `mark.marketing@bma.test`, from the home page and from Event Administration's Training button, by the runbook page https://claude.ai/artifact/2JrCw68zHCcsnUbt42Rbrt, `prompts/training-center-grid-stop3-runbook.html`), phase 4 and stop 4. **Pushed 12-12-26 02:10** (`d04c56ee`); the Association read v0.445.0 at 02:12. **12-12-26: stop 3 passed with stop A1 of `prds/ui-grid-fit-and-buttons-plan.md`** (v0.447.0 to v0.447.2: grids fit the window, Doug's five fixes, the search box in line and searching every column). **Phase 4 written 12-12-26** (`training-courses.md` 3.0, a draft not yet published; `training/CLAUDE.md` 2.7; `prds/training-center-plan.md` 1.9). **Stop 4 passed 12-12-26** (Doug approved; `training-courses.md` republished). **Closed 12-12-26.**

112. **The analytics upgrade — built, stop 3 passed (Doug, 12-09-26), stop 4 owed** (12-09-26 01:20; plan `prds/analytics-upgrade-plan.md` 1.0, rulings AU1 to AU9; v0.413.0 to v0.421.0, pushed 12-09-26; stop 3's fixes v0.423.1 and v0.423.2, pushed 12-09-26). Fiscal periods, comparison, baselines, the records behind a figure, Excel downloads, dashboard filters, the richer builder (`ANALYTICS_UPGRADE`, off) and the Analytics agent (`ANALYTICS_AGENT`, off); migrations 0061 to 0063. **Owed:** (1) Doug's push, which deploys everywhere `main` deploys, dark; (2) **stop 3**, the comprehensive test on the Business Mentors Association's system, both switches on and the fiscal first month set, as an Analytics Admin Team member, a real non-admin viewer and a member of a full-list team (runbook `prompts/analytics-upgrade-stop3-runbook.html`, https://claude.ai/artifact/J5EfpsSZbzYXVA2iPXGEM4, draft 0.1); fixes found there built and re-checked; (3) **Cleveland's fiscal year first month: January** (Doug, 12-09-26) — the default, so the setting stays as it is; (4) **stop 4**, switching on in Cleveland's production: runbook `prompts/analytics-upgrade-production-runbook.html` 1.0, https://claude.ai/artifact/5rHdGXubbWXy1zDQgaNEtM (12-09-26; full-figure teams Analytics Admin Team, budget $25; its section 5 checks the agent reaches the Anthropic key from the web process), and `analytics-guide.md` § 9 published to the docs site; (5) whether the home page's *At the chapter* figures should follow the fiscal year once it is set (plan § 7, a separate question after this build). (6) **The two Analytics courses** (Doug's choice B, 12-09-26; drafts 0.1, `training/analytics-viewing-course/` and `training/analytics-building-course/`, behind Analytics' Training button): Doug's review of the text; then on the Association an entry `Analytics author` in *Training sign-ins* naming Mark Marketing; the trainer takes the author course with the initials TC, which makes the page *Chapter activity TC* the viewer course reads; then a rehearsal of each before 1.0. (7) **After stop 3** (Doug, 12-09-26): on the Analytics page, an engagement's name in a records list (and in a table panel) links to Client Administration (`analytics/links.py`, `CEngagement` → `/assignments/`), which mentors cannot open; point it at a page the viewer can open, as the record tabs in Client Management already do (`/mentorsessions/record/{id}`). **Stop 4 postponed by Doug 12-13-26** (his option B: nothing changes in Cleveland's production while the project is taken stock of). Before it is used, check the 12-09-26 production runbook (`prompts/analytics-upgrade-production-runbook.html`, https://claude.ai/artifact/5rHdGXubbWXy1zDQgaNEtM) against today's screens: every other runbook run on 12-13-26 was out of date in several places.

111. **A partner or funder manager outside the staff team cannot reach their own partner** (12-09-26 00:20; found 12-08-26 when Paul Klemme, named Partner Manager of OBCDC, was refused recording a session there; Sharon added him to the Partner Management Team, which gives him every partner). Naming a manager writes only the manager link: no team, no `assignedUsers` stamp. **Rulings PM1 to PM4 (Doug, 12-08-26)** and the build: `prds/partner-manager-access-plan.md` 1.0, approved 12-09-26. Phase 1 prompt `prompts/partner-manager-access-phase-1-prompt-v0.1.md` approved 12-09-26. **Phase 1 built 12-09-26**: the CRM reads (Multiple Assigned Users off on partners and funders on the Association, Boston and Lakeside; Doug chose option A, turn it on), the handoff `partner-manager-own-access-crm-handoff.md` and `scripts/create_manager_own_access.py`, **applied and read back on the Association's CRM 12-09-26 00:51** (stop 1, Doug's go). Phase 2 prompt `prompts/partner-manager-access-phase-2-prompt-v0.1.md` approved by Doug 12-09-26. **Phase 2 built 12-13-26 (v0.468.0)**, `MANAGER_OWN_ACCESS` off: the access engine `sessions/manager_access.py`, its calls, the nightly phase D (plan § 5). Owed: phases 3 to 5 (phase 3's prompt drafted for Doug); production, Boston and Lakeside's CRM change at phase 5 (read production's single assignees on partners and funders first). Doug handles the replies to Sharon and Paul himself (12-09-26). After switch-on, Sharon may take Paul off the Partner Management Team (PM4). **Phase 2 published 12-13-26 as v0.468.0** (commit 1a5c0d23 on `main`; switch `MANAGER_OWN_ACCESS`, setting *Managers reach their own partners and funders*). **Short check, Admin only, 12-13-26 20:06 to 20:10 (run by Claude's helper sessions in Doug's Chrome on the Business Mentors Association's system at v0.468.0; Doug's choice of the short version): passed.** The switch went from Off to On (reason "Partner manager access phase 2 check") and is left On at the Association; the team-name settings read Partner Manager Team and Sponsor Manager Team. On Cuyahoga Small Business Alliance, Matt Mentor was added as Additional manager ("BMA contact added.") and removed ("BMA contact removed."), no red or amber message at either. History after the add: "Manager access: access given to Partner Manager (7 records); access given to Joe Mentor (7 records); access given to Matt Mentor (7 records).", "Assigned to Joe Mentor, Matt Mentor, Partner Manager.", "Additional manager added."; after the remove: "Manager access: access ended for Matt Mentor (7 records).", "Matt Mentor removed.", "Co-mentor removed." In Mentor Administration, Matt Mentor's History reads "Put in Partner Manager Team: named a manager." then "Taken out of Partner Manager Team: manages none any longer."; Joe Mentor's reads "Put in Partner Manager Team: named a manager." and he stays in the team. The record's managers end as they began. **Not proven by an Admin-only run:** that a non-administrator's add or remove works (Admin bypasses the CRM's access rules); that Matt Mentor could open the record, its company, contacts and sessions while added, or was shut out after; that the CRM's Assigned Users and team membership hold what History says (the CRM's own screens were not opened); the funder half (Harrowgate Family Trust, Tom Gold, Sponsor Manager Team); the nightly pass, which now runs there with the switch On; whether Partner Manager, the person, was put in the team. These stay with the stop after phase 3. **The full 54-step runbook** (https://claude.ai/artifact/Hpsur4u2jdc5FJCY3mFCzj, `prompts/partner-manager-access-phase2-check-runbook.html`) is kept for that stop and is already out of date: there is no Contacts tab and no More ▾ (the cards *Partner Contacts* and *BMA Contacts* are on Details); the add is an in-card row "Add a BMA contact", not a pop-up; the row has Edit, Make primary and Remove, and Remove becomes "Really remove?", with no Other Actions ▾, no pop-up and no "Remove contact" button; the remove's message is "BMA contact removed."; the setting's pop-up is headed with the setting's name; filtering "manager team" shows three rows. **Seen, not investigated:** the remove's History row says "Co-mentor removed." on a partner record where the add's says "Additional manager added."; the BMA Contacts row's three buttons and two-click confirm against the action rules (#114). **The phase 3 prompt draft** `prompts/partner-manager-access-phase-3-prompt-v0.1.md` awaits Doug's approval. **Update 12-16-26 23:27 (from #142's run sheet):** read on the Association 12-16-26: the Sponsor Manager Team has no members although Sally Sponsor manages five funders and Joe Mentor one; nothing puts Joe Mentor and Partner Manager back in the Partner Manager Team after a restore. Read from the code: the nightly phase D stamps managers on their records under the applications' key, but joins a person to a manager team only as the provisioning administrator (`Reach.set_team`, `core/admin_client.py`), a sign-in the root `CLAUDE.md` says is on the web component only, while the nightly pass runs in the worker; without it the pass records an error per manager each night (inferred; the worker's log and environment were not read). The clean-up has no dry run and cannot be run on demand for phases C and D. To settle in the remaining phases: where the team memberships are written from, and an on-demand run with a true dry run. Doug ruled 12-16-26 that this is not part of #142's clean-up evening.

110. **Users never sign in to the CRM — every action they need moves into the application** (12-08-26 01:16; Doug's rule 12-08-26, scope option A: staff and mentors; CRM administrators keep doing configuration in the CRM — Entity Manager, roles, layouts, build handoffs). Found by the *Writing email templates* course, whose exercises happen in the CRM. The course was on hold (draft 0.1) until phase 3 below; **the hold is lifted by revision 1.0** (v0.411.1). Audit of 12-08-26, every place that sends a staff member or mentor into the CRM: (1) **email templates have no editor in the application** — `training/email-templates/` (the whole course) and `event-administration.md` § *Follow-up emails* ("edit them in the CRM"); the application only lists, fills and seeds them (`comms/templates.py`, `events/confirm.py`, `events/readiness.py`). **First feature: plan `prds/email-template-editor-plan.md` 1.0 approved 12-08-26 (E1 B, E2 A); phase 1 prompt `prompts/email-template-editor-phase-1-prompt-v0.1.md` approved. Phase 1 built 12-08-26 (v0.410.0, `EMAIL_TEMPLATE_EDITOR`, off). Phase 2 built 12-08-26: `event-administration.md` and `email-management.md` point to the editor; stop 2 passed 12-09-26.** Stop 1 is Doug's check on the Association as Mark Marketing, by the stop 1 runbook page https://claude.ai/artifact/DXtSGt97Fr3yZs59J3XU3Y. Found while building: the Marketing Admin Role has no `EmailTemplateCategory` grant, so its members cannot choose a category in the editor (it says so) — a CRM handoff granting read is owed: `emailtemplatecategory-read-crm-handoff.md` (script `scripts/migrate_template_category_role.py`), applied on the Association 12-08-26 16:29 on Doug's go (read back `read: all`); owed on production, Boston and Lakeside before the switch goes on there. **Phases 1 and 2 pushed 12-08-26 (v0.410.0).** Stop 1 step 8.2 failed 12-08-26: the editor made templates unassigned and the role deletes at *own* — fixed in v0.410.2 (a new template is assigned to its maker); the leftover DB Practice deleted as `crm.config` on Doug's option A; **stop 1 passed 12-09-26** (Doug re-ran sections 3, 4, 7 and 8 on v0.411.0; the web log shows the double-bracket refusal 400, the create, the preview and the delete 200, 05:07–05:10 UTC). **Stop 2 passed 12-09-26** (Doug approved the two guide sections). **Phase 3 built 12-09-26 (v0.411.1, pushed 12-09-26; and v0.422.2, pushed 12-09-26: the email windows warn about a placeholder the CRM left blank, Doug's option A)**: the course rewritten to stay in the application and raised to 1.0 (`training/email-templates/`, `tests/test_course_email_templates.py`); prompt `prompts/email-template-editor-phase-3-prompt-v0.1.md`. Owed: the push, then stop 3, Doug's rehearsal on the Association as Mark Marketing; the course reminds Event Administration's members once pushed. (2) **Done in v0.409.1 (12-08-26), with Doug's yes to removing it:** **My settings' *More settings in the CRM* panel** (`mysettings/frontend/index.html`, *Open my CRM preferences*), and its password message "here and in the CRM" (`mysettings/router.py`, `my-settings.md`). (3) **Done in v0.409.1, in part:** the own-password refusal now names My settings and the two-factor reset no longer points to the CRM; the CRM-only hint stays, because User Administration is for CRM administrators (ruling U1), whom option A leaves in the CRM. **User Administration's *Changed only in the CRM's own Preferences screen*** hint (`users/frontend/actions.js`) and the refusal "Change your own password in the CRM's own Preferences" (`users/service.py`) — the latter is now wrong anyway: My settings changes one's own password. (4) **Done in v0.411.2 (12-09-26):** they open the records' pages in the applications (`analytics/links.PAGES`). Was: **Submission Admin's *Open … in the CRM ↗* links** on a delivered submission (`ops/frontend/app.js`) — to be pointed at the application's own record pages. (5) **Event Administration's Topics help**, "To add a subject to the list, change the field in the CRM" (`events/config.py`) — **ruled 12-08-26, option A: administrator configuration, stays in the CRM; the help now says "ask a CRM administrator" (v0.409.3).** (6) **Cancelling an event can only be done in the CRM** (checked 12-08-26 02:10): Event Administration's form has no Status field and no Cancel action (its Cancel buttons cancel a registration), so `event-administration.md`'s "set to Cancelled in the CRM itself" is the only way today. A feature to build: plan `prds/events/event-cancellation-plan.md` 1.0 approved 12-08-26 (C1 A: our own `EventCancelled` email; C2 A: no undo); phase 1 prompt `prompts/event-cancellation-phase-1-prompt-v0.1.md` approved; **phase 1 built 12-09-26 (v0.422.0, `EVENT_CANCEL` off)**; stop 1 runbook https://claude.ai/artifact/E4GcoBjWDNFntxdm3j4Dmd; the ledger option (`cevent-cancelled-ledger-crm-handoff.md`, fingerprint `93b2c0ad7f10`) applied on the Association 12-09-26 00:48; production and Boston owed. **Stop 1 passed on the Association 12-09-26** (Doug, every step). Phase 2 written 12-09-26 12:29: `event-administration.md` 1.6, *Cancelling an event*; stop 2, Doug's reading, owed. Stop 2 passed 12-09-26 (Doug: "it reads right"). **Production and Boston at the Sunday 12-13 17:00 UTC slot** (Doug, 12-09-26 13:13): production's ledger option (from its web console), the `EventCancelled` template (Feature readiness) and the `EVENT_CANCEL` switch; Boston's the same after its release. Resume prompt `prompts/event-cancellation-rollout-resume.md`. **12-13-26: the ledger option is applied and verified on production (17:02) and Boston (17:03)**, each on Doug's go; Boston's release v0.461.0 was live first. **Done 12-13-26:** the `EventCancelled` template created and **Cancel an event** switched on at Cleveland's production and at Boston, Cancel event confirmed in Event Administration's menu at both (Doug, every step of https://claude.ai/artifact/DQYk682jy2jxkzKRqyEyi5). **(6) is closed.** (7) **Done in v0.409.1:** `communications-tab.md` on CRM users seeing conversations in the CRM — wording only. Messages that send a user to *staff* to have something changed in the CRM (`mentoradmin/router.py`, `myemail/frontend/app.js`) are within option A and stay. Found 12-08-26 while doing (2): (8) **Done in v0.409.2 (12-08-26), Doug's option A: removed for everyone, administrators included** — the home page's *CRM* link (`portal/router.py` `crmUrl`, drawn by `portal/frontend/home.js` and `app.js`); (9) **Done in v0.410.1 (12-08-26), Doug's option A:** Analytics table rows open their page in the applications, or their parent's (a session its engagement, partner or funder; a contribution its funder; a survey response its event or engagement), else plain text; `analytics/links.py`. Was: record links in Analytics tables opened the CRM (`frontend/shared/charts.js` `recordHref`). **(1) Stop 3, the rehearsal, run 12-13-26 19:47 to 19:53, signed in as Mark Marketing (run by Claude's helper sessions in Doug's Chrome on the Business Mentors Association's system at v0.468.0): the editor works end to end and no step sends the trainee to the CRM's own screens; the course text is out of date. Doug's own judgement of tone and teaching is still owed.** All 36 steps were taken; the practice template "MM Practice" was made, previewed for Dana Whitcomb, filled into Submission Admin's email window and deleted; nothing was sent. The page shows revision 1.1. **The course against the screen, owed:** there are nine event templates and the count reads "9 templates", not eight (EventCancelled, 12-09-26, is named nowhere: the introduction, *Before you start*, steps 1.2, 1.3 and 2.4 and checkpoint 1), and step 1.3's own instruction on a mismatch is to stop and ask for help; Email templates opens in the same tab with "← Back to Event Administration", not a new tab; step 3.8's refusal is a pop-up titled "Message" with a Close button, not a red box under the heading, and the course never says to close it; Event Administration has no Training button, the course is reached by "Training for this application" in the menu under the member's name; *Manage templates* is under the Template box; the discard message reads "Discard this email? It stays saved as a draft unless you discard it."; step 3.3 names categories the Association does not have (its list is No category, Client Communication, Client Services); steps 3.2 to 3.4 run Name, Category, Subject while the screen runs Name, Subject, Category; *Before you start* has a stray full stop after the sign-in block; step 3.2's "your own initials" does not say whose when the trainee is signed in as Mark Marketing. **Possible faults in the application, seen, not investigated:** the Email templates grid says "Sorted by Last changed ▲" and lists rows in name order; after the delete in step 6.3 no "Deleted" wording was on the screen three seconds later; the green "Template created." line disappears and the Save, Preview and Other actions row jumps up, so a click on Preview at that moment misses; a completed course cannot be read again (#122). **For Doug's judgement:** step 5.2's "Click any submission" opens rows whose addresses are real outside ones (yahoo.com, case.edu, google.com), one click on Send from mailing a real person, with Approve and Discard ▾ beside each row; the course could name one training submission. **Left on the Association:** an earlier run's template "XX Practice" (Mark Marketing, 12-09-26 01:27), which every later trainee sees; it needs Doug's yes to delete. **Untested:** the course as a first-time trainee sees it (steps opening one at a time, *Done — next step*, *I need help*), because Mark Marketing had completed it on 12-09-26 and nothing was unticked.

109. **The Overdue reminder — stop 3 passed, production's switch owed** (12-07-26 23:20; v0.402.0, pushed; `HOME_OVERDUE_SESSIONS`; Doug's four answers 12-07-26, all B). A session still Scheduled after its end time is listed under Reminders. **On at the Association** since 12-07-26 (Doug, as Admin); stop 3 passed there as Joe Mentor (runbook https://claude.ai/artifact/76fumwFZ1qHNfzweu8MhNk). **Production's switch is held** (Doug, 12-08-26): the reminder shows only on the new home page, and `HOME_V2` stays off in production until the new home page is fully tested; the switch follows that, page `prompts/production-overdue-switch-runbook.html` (https://claude.ai/artifact/Qsa19vtou27xLuCXfxZA95), not run. **Owed:** (1) the switch in Cleveland's production, after the new home page goes on there, with Doug's go — 97 overdue sessions there 12-08-26, the longest list 27 rows (`scripts/count_overdue_sessions.py`); Boston has none, and gets the code with the next release; (2) the Association's baseline re-captured, or a restore removes Joe Mentor from the Ashgrove Cabinetry session and Matt Mentor from the Brightline Bakehouse session (added 12-07-26 23:08, so each co-mentor can read the session); (3) whether to restore the Last Contact date of Nightjar Studios — Mentoring on the Association to 10-13-26 (the check moved it to 11-21-26); (4) a decision: should the nightly stamp repair (`assignments/stamps.py`) also add co-mentors to their engagements' sessions? Production has one client session a co-mentor (David Weissman) is not assigned to. (5) **Before production's switch: a row limit on the Reminders panel** (Doug, 12-07-26, option C: 3 rows per kind, a *Show N more* button per kind); plan approved 12-08-26, built as v0.408.0, pushed 12-08-26 and live on the Association (v0.408.1); **the check passed 12-08-26 01:20** (Doug, as Joe Mentor: v0.408.1, 3 rows plus *Show 5 more overdue sessions*, open, close and reload as written; runbook `prompts/reminders-row-limit-check-runbook.html`, https://claude.ai/artifact/MZCu3Eg6wJVUJ5SYqeZ7RP) (eight Overdue rows become 3 plus *Show 5 more overdue sessions*), then production's switch.

107. **The CRM sends no email — phase 2 live on the Association, stop 2 owed** (12-07-26; updated 12-08-26 00:11; plan `prds/crm-email-elimination-plan.md`, E1 = A by Doug 12-07-26). The application's own set-password links behind `APP_PASSWORD_MAIL` (off everywhere but **on at the Association** since stop 1). v0.404.0 (phase 1: the engine, User Administration's *Send password link*) — **stop 1 passed 12-07-26 22:52** (Doug). v0.407.0 (phase 2: portal *Forgot your password?*, My settings' reset link, *Generate password* shown as *Stop the password and email a link*, and `PASSWORD_MIN_LENGTH`, default 10, refused below 8) — pushed and read live on the Association 12-08-26 00:06. Phase 2's code sits in commit `3467cd8a`, swept into another session's commit by the shared git index; v0.407.0's changelog entry records it. **Owed:** (1) **ruled 12-09-26 00:27, option 1** (Doug): a new session creates `pwtest.stop2` (email `doug.bower+pwstop2@mentorsassociation.org`) on the Association with Doug's go in words typed in that session, and deletes it when stop 2 closes; kickoff prompt `prompts/crm-email-stop2-prompt-v0.1.md` (approved 12-09-26), replacing the 12-08-26 resume prompt; **`pwtest.stop2` made 12-09-26 00:56** (id `3f31610d98821e020`), to be deleted when stop 2 closes; **the floor lowered from 8 to 6** (Doug, 12-09-26 01:10, v0.422.1, default still 10) before testing goes on; (2) stop 2 on the Association (page https://claude.ai/artifact/QmWXsgTgxboZPy2ApVcGt2, `prompts/crm-email-stop2-runbook.html`) — the minimum (5 refused, 12 applied, back to 10), *Forgot your password?* with a wrong then the right address (same words; email only for the right one), My settings' reset link, *Stop the password*. Doug's user name there is `doug.bower@mentorsassociation.org`; (3) phases 3 to 5 — the two welcome emails, the documents (`user-administration.md`'s *Email a new password* line, `my-settings.md`), production, then each CRM's info@ sending switched off with Doug's go; (4) Boston's and Lakeside's CRMs not yet read for other mail; (5) the CRMs' own password rules are empty (Administration → Authentication, place inferred) — Doug may set real rules. Resume: `prompts/crm-email-stop2-resume-prompt.md`. **Stop 2 postponed by Doug 12-13-26** (his option C of three; the part a helper session could do is small, since sections B and C change Doug's own password and section D sets one). The test account `pwtest.stop2` (shown as *Password Test*) stays on the Association's CRM until stop 2 is done, and must not be removed with the other test records (#87).

106. **Events check on the Business Mentors Association — passed, cleaned up and re-baselined; the other chapters owed** (12-07-26; Doug: "verify that event management is fully functional on the association server"; scope B plus presenters, Doug 12-06-26). Runbook https://claude.ai/artifact/Rtst8GRDkPdhSJ44zTzGY2 (sections 1 to 8), run by Doug 12-07-26, every section passed and read back by Claude on the CRM and the public pages. **Defects found and fixed, all live:** (a) the emailed cancel link answered 405 — it opens a page that asks first (v0.401.2); (b) a full public event closed registration instead of offering the waiting list, against EV-15 (v0.403.1); (c) EspoCRM 10 erases `{{…}}` placeholders at render, so every event email lost its date, join link and cancel link — the application's placeholders are `[[eventName]]` now, the old spelling still filled, and the Event hosting card flags and rewrites old templates (v0.403.2); (d) the worker had no `SESSION_SECRET`, so no worker-sent email had a cancel link — links are signed with a key derived from `APP_ENCRYPTION_KEY` (v0.403.3); (e) `CEventRegistration.confirmationSentAt` was Read-only, so the "sent" stamp never stored (`ceventregistration-ledger-writable-crm-handoff.md`). Also done: presenter role grants on the Association's CRM (`cevent-presenters-crm-handoff.md`), `EVENT_PRESENTERS` on there, the four QuickBooks workshops moved to Zoom Meetings (now public), *Hiring Your First Employee* given its web address (the training data had none), the Association's and Cleveland production's eight event templates rewritten to `[[…]]` (Cleveland's by Doug from the card, 12-07-26 21:29). **Clean-up done 12-07-26** (runbook https://claude.ai/artifact/VcpvEM7PivRDxkfkfDKVeM): the two test Zoom meetings cancelled by Mark Marketing (Zoom 204 each); 33 test records deleted by Claude after Doug's yes — the five *Events check* events, their registrations and presenters, Ev One to Ev Five, Pat Presenter, their prospects and receipts, and Lori Test 1's intake set (`lkarbel@yahoo.com`, Doug's option B); erased, and the Association's baseline re-captured 2026-12-08 02:46:17 UTC with the QuickBooks moves and the Hiring address in it. **Holly Check's records (the #104 check) are in that baseline by Doug's option B**; remove them when #104 closes. **Owed:** (2) Boston (v0.395.0, EspoCRM 10, no events or registrations yet): the release carrying v0.401.2 to v0.403.3, then *Rewrite the placeholders* on its Event hosting card and the ledger field change; (3) Cleveland production: the ledger field not read, the *Hosted by* field still missing (#80, #84), confirmations off for the worker — before confirmations are switched on there, both CRM changes; (4) Lakeside: not read; (5) minor: the walk-in Ev Five was recorded Attended with no attendance source (Ev Four, checked in, reads *Check-in*), not investigated; (6) Zoom's automatic attendance not exercised (needs a meeting held); (7) the *Writing email templates* course (Doug, 12-07-26: Marketing Admin Team and CRM administrators; write a template from scratch; every template; behind Event Administration's Training button) — **built as draft 0.1, v0.405.0**, live on the Association with the Marketing Admin Role's delete-own grant (`emailtemplate-delete-own-crm-handoff.md`) and the `Marketing Admin` entry in *Training sign-ins* (added by Doug with `scripts/add_training_signin.py`, v0.405.1, 12-07-26); **owed: Doug's rehearsal**, which settles two unseen labels (the Remove menu, step 5.2; whether Assigned User starts filled, step 3.7), then revision 1.0.

105. **One sign-in per page — built, checked and documented; only Boston's switch owed, after its release** (resume: `prompts/signin-guard-boston-prompt.md`; documented in `SYSTEM-ADMIN-TROUBLESHOOTING.md` D6 and `training/CLAUDE.md`). On at the Association and in Cleveland's production (12-07-26; v0.403.0, `SIGNIN_GUARD`). Found 12-07-26: a user signed in as Joe Mentor on the Association saw "Your CRM role can't view this (no read access to CClientProfile records)" on Fernwood Landscaping's Details tab. Not the Admin user: an administrator is never refused. The web log from 06:49 UTC shows no refusal and a later Joe Mentor read of the same Details tab succeeding, so the cause is taken to be a sign-in switched in another tab of the same browser (not proved: the log did not reach back far enough). Built (Doug, option A): the server refuses a request from a page opened for someone else, and the page covers itself with a pop-up, at once when another tab signs in or out. **Owed:** the live check, runbook https://claude.ai/artifact/V8bVtmcdeMC71pbtwDvELd (`prompts/signin-guard-live-check-runbook.html`): switch `SIGNIN_GUARD` on at the Association's System Settings and reproduce the report (Joe Mentor in one tab, another login signed in from a second tab, the Details tab, the pop-up); then Doug decides on Cleveland's production and Boston. **Passed 12-07-26** (Doug, every checkpoint): the switch on at the Association, the Details tab correct as Joe Mentor, the sign-out pop-up, the sign-in warning, the pop-up redrawn as Mentor Admin, and the sign-out reaching the second tab. **Decided 12-07-26 (Doug, option A): on in Cleveland's production and at Boston.** **Production switched on 12-07-26** (Doug, as admin@cbmentors.org, v0.403.3, runbook https://claude.ai/artifact/PfnRPUimscXTMT3vJgkfey). Owed: Boston's after a release brings it 0.403.0 or later (it runs 0.395.0; next train Sunday 12-13), the same steps at https://apps.bbmentors.org/setup/ with a Boston CRM administrator.

104. **Repeat volunteer applications held — on in production; the chapters' switch owed after the 12-13 release** (as of 12-08-26 01:10; v0.401.0 and v0.402.1, `VOLUNTEER_PROFILE_HOLD`). Found 12-05-26: Sharon Rose had three mentor profiles on the Association's CRM, two sharing the BMA email sharon.rose@cbmentors.org (the records went with the 12-06-26 restore). **Done:** `CBM_EMAIL_LOCK` and `LOGIN_REPAIR_GUARDS` on at the Association 12-05-26 (stop 1, passed); the hold built (stop 2, v0.401.0); stop 3 passed 12-07-26 01:33 (runbook https://claude.ai/artifact/3GHjoD927UDZctV4JnT9rT, applications sent by Claude as Holly Check, hold.check@example.com). **The hold is on at the Association** (Doug), off in production, crm-test and the chapters. Stop 3 found that *Make a second profile anyway* on a contact match took the Contact's link from the first profile; **fixed in v0.402.1** (Doug, option B: a second profile only for a BMA-email match;**Section 4 passed 12-08-26** (Doug, every step): application 2f25b55a, approved, came back held as a contact match on `CMentorProfile/7a44500aa1a74fad5`; *Make a second profile anyway* was refused; it was discarded. Holly Check still had exactly two profiles (CRM read 12-08-26 01:04). **The test records were deleted 12-08-26 01:08** on the Association's CRM through its API, after Doug's yes, each read back as gone (404): Contact `2c713e1d6da4cf6a3`, mentor profiles `43e7c07e2111cf945` and `7a44500aa1a74fad5`, lead `CProspect/671dd6fd819c6ea3e`, receipts `9418a425752cfb7d4`, `94cea28c6b19eb8b9`, `ca1eb968904002f81` and `c9f4679a3b828c936`; the four application rows stay in Submission Admin. **Decided 12-08-26 (Doug, option A):** production now, the chapters after the 12-13 release (they run v0.395.0, the hold is v0.401.0). **On in Cleveland's production since 12-08-26** (Doug, as Admin, at its System Settings; runbook `prompts/production-volunteer-hold-runbook.html`, https://claude.ai/artifact/Rgoibpa1JcSDrVkCc2P9A9). **Owed:** Boston and Lakeside, at their System Settings, after the 12-13 release.and the chapters get the hold. If #102's decision C makes New Account create mentor profiles, it should ask the same question first. **Testing note:** a repeat from the same address inside 24 hours is caught by the near-duplicate hold first; set *Near-duplicate hold* to 0 for a test, or Approve the held row so the new hold sees it. **Not ours, seen in the full suite 12-07-26:** `tests/test_shared_footer.py` fails on `events/public_frontend/cancel.html` (v0.401.2), a page without the standard footer. Resume prompt `prompts/mentor-duplicates-resume-prompt.md`.

103. **The CRM servers, 12-06-26: Cleveland production maintained and hardened; Cleveland production, the Association and Boston on EspoCRM 10.1.5** (Doug's choice 12-06-26: A, the patch and maintenance, then C, the newest EspoCRM). **Done 12-06-26, every step checked:** (1) EspoCRM 9.3.10 → **9.3.11** by Server Administration's *Apply a CRM patch* (containers recreated 11:42 local; the action reads *Failed* only because of agent fault (a) below). (2) All operating-system updates (Docker 29.5.3 → 29.10.1, which restarted every container once at 12:17) and a reboot at 12:29 (CRM down about 30 seconds), from 176 days up. (3) The 7 updates `apt-get upgrade` held back, kernel 6.8.0-155 and nftables, by `scripts/install_held_back_updates.sh` (Doug's yes), then a second reboot at 14:32 (about 30 seconds); fwupd left out on purpose. (4) `scripts/harden_crm_server.sh --apply`: the database pinned to the image running, `mariadb@sha256:b1c7bf836e64…` (MariaDB 12.3.2 — the `12.3.2` tag had been rebuilt, so a tag pin would have restarted it on another build); the websocket's public port 8080 removed (browsers reach it through nginx at `wss://…:443/wss` — read from the CRM's own `client/lib/espo-main.js`, since `webSocketUrl` is unset); fail2ban for SSH (5 failures in 10 minutes, banned 10 minutes; matched on `_COMM=sshd` because Ubuntu 24.04's unit is `ssh.service`; 34 failures seen in its first 5 minutes). SSH was already key-only. Compose saved first as `/var/www/espocrm/docker-compose.yml.pre-hardening`. (5) A DigitalOcean cloud firewall, `crm-cbm-espocrm-prod` (`e3c9e72c-c681-4181-bc59-e2a25d13ba08`), by `scripts/crm_cloud_firewall.sh`: inbound 22, 80, 443 and ping, outbound all; 8080 verified closed from outside. Read first with `scripts/read_crm_hardening_state.sh`. **Owed:** (a) **~~Agent fault: *Apply a CRM patch*~~ — FIXED by agent 1.4.0/1.4.1** (v0.400.0, v0.401.1; plan `prds/server-admin-plan.md` phase 8, rulings SA15 to SA17): no health-check wait, `--no-deps`, nginx restarted, the cache guard, EspoCRM's start-up and `app-check` read, minor versions accepted. Proven by the button on a throwaway copy of the Association's server 12-06/07-26 (10.0.12 → 10.1.4 → 10.1.5; stop 8.3). **Agent 1.4.1 on Cleveland's production and the Association's servers 12-07-26 00:07.** **Boston's server reinstalled 12-13-26 17:41 local (Doug's go): 1.2.0 → 1.4.1**, from Boston's application at v0.461.0; the agent active and reporting, every CRM container untouched (up 6 days, the database 2 months). **(a) is closed: every server patches through *Apply a CRM patch*.** (b) **Agent fault: "the CRM's data folder was not found"** on this server — its compose mounts the whole of `data/espocrm` at `/var/www/html`, and the agent looks only for a mount at `/var/www/html/data` (`mount_source` in `Collector`). So *Recent error lines* has never read this CRM's log, and *Fix upload folder ownership* refuses. (c) **~~The major upgrade (C)~~ — DONE 12-06-26 20:18: production runs EspoCRM 10.1.5** (`prds/espocrm-10-upgrade-plan.md` §§ 10–12; down about 14 minutes). **The Business Mentors Association's CRM is on 10.1.5 too** (12-06-26 20:55, Doug's go; `scripts/upgrade_espocrm10.sh`, a minor step on EspoCRM 10's layout; snapshot `pre-espocrm-10.1.5-20261207` in the Association's DigitalOcean team, delete after a clean week; nginx needed a restart, now in the script). **Doug's look at both CRMs passed 12-06-26** ("system looks good"). **Boston's CRM on 10.1.5 too** (12-06-26 21:00, Doug's go; `scripts/upgrade_espocrm10.sh`, about a minute down; snapshot `pre-espocrm-10.1.5-20261207` in Boston's DigitalOcean team). **crm-test is NOT upgraded** (Doug, 12-06-26 21:10: it stays on 9.3.10 and is shut down once the Business Mentors Association's server is fully tested). **The three pre-upgrade snapshots deleted 12-13-26 17:55 (Doug's go)** after a clean week, read on each server first: EspoCRM 10.1.5, every container up 6 days with no restart, only 404/405 routing noise in the logs (Cleveland's production also logged 6 failed jobs on 12-07 only, still calling the removed Google Integration; none since). Deleted: the Association's `pre-espocrm-10.1.5-20261207` (258245396), Boston's (258245405), and Cleveland's `sa-cleveland-production-crm-20261207-0103-take-snapshot` (258244647). The rehearsal copy (droplet `crm-rehearsal`, its firewall and tag) was deleted 12-06-26 20:36; `scripts/rehearsal/` keeps the scripts that built it. Original note: 10.1.5 was the newest on 12-05-26. Nothing in the network runs our application on 10.1 yet, so its own plan first: rehearsal on crm-test (pause or re-baseline the nightly 9.3 restore), every application exercised, whether EspoCRM 10.1 supports MariaDB 12.3, then production. (d) **Snapshots:** six deleted 12-06-26 20:34 (Doug's choice); **`sa-cleveland-production-crm-20261207-0103-take-snapshot` (id 258244647), the only way back to 9.3, was kept until 12-13-26** — **deleted 12-13-26 17:55** (Doug's go), production having run cleanly; see (c). (e) The same hardening for crm-test, Boston, Lakeside and the Association's server (their findings: #94 for the Association) — each its own yes. **Boston, 12-07-26 00:55 (Doug's go):** `scripts/harden_crm_server.sh --apply` done — the database pinned to the running image `mariadb@sha256:d4fdec0510ad…` (MariaDB 13.0.2, not restarted), port 8080 removed (closed from outside, checked; only the websocket recreated), fail2ban active for SSH; compose saved as `docker-compose.yml.pre-hardening`; the CRM answered 401 throughout. The script first fixed (`9ba61dc4`): it read EspoCRM 9.3's config path, blind on EspoCRM 10's layout, and four commands could read the streamed script. **Finished 12-07-26 01:45 (Doug's option A, after Claude Code's automatic check first refused both):** Doug's desktop computer in fail2ban's ignore list (`/etc/fail2ban/jail.d/cbm-ignore.local`), and the DigitalOcean firewall `crm-crm.bbmentors.org` (`df348370-3530-43f7-94f5-73076b4c166f`; in 22, 80, 443 and ping, out everything). **Boston's hardening is complete.** **The Business Mentors Association's server, 12-07-26 01:53 (Doug's go for all three):** the same — the database pinned to `mariadb@sha256:f4054da26e3a…` (MariaDB 13.0.2, not restarted: up since 12-02), port 8080 removed (closed from outside, checked), fail2ban with Doug's desktop computer ignored, and the DigitalOcean firewall `crm-crm.businessmentorsassociation.org` (`b56133f8-9acd-4d3d-af6e-3c0a15e5cdd7`); the CRM answered 401 and the agent stayed active. **Hardened now: Cleveland's production, Boston, the Association.** crm-test is to be shut down (#103 note); Lakeside is a rehearsal server due for teardown. Found the same night: SSH from Doug's desktop computer to Boston dropped for about 25 minutes (05:25–05:50 UTC) with no trace in Boston's SSH log; cause unknown.

102. **Members who do not mentor — what is still owed** (as of 12-06-26 00:15). **Done and closed by Doug 12-06-26:** the mentor profile type *Volunteer* became *Member* on all four CRMs 12-05-26 (handoff `cmentorprofile-mentortype-member-crm-handoff.md`, script `scripts/migrate_mentor_type_member.py`, v0.395.1; production's Milt Sierra and Chengshu Zhi now Member); decision A, choice 1: a member is never offered or counted as a mentor (`core/member_kinds.py`, v0.396.0), refined v0.397.1 (Doug, option B: Available Mentors opened from Review Mentors shows members). Refined again in v0.398.0 (Doug, 12-06-26, option A): every directory grid filters with drop-down lists, and the Mentors grid lists members under All types and Member; the runbook's step 6 changed to match (revision 0.3). The live check on the Association ran from `prompts/member-type-live-check-runbook.html` (revision 0.2); step 5 led to v0.397.1; the other checkpoint answers were not reported to the session that built it. **Left as they are:** Angela Fournier is typed *Member* on the Association (set 12-05-26 01:10 for the check; she was Mentor), and the baseline re-captured 12-06-26 15:51 UTC holds her that way (#87), so the training system keeps one member to show the rule. Analytics cannot count members until they have a record type of their own. **Decision C ruled 12-09-26 (Doug, option A):** Mentor Administration gets *Add a member* (finds or creates the Contact, creates a mentor profile typed Member at Accepted-Provisional, after the #104 repeat-profile check); the existing provisioning makes the mailbox and the login; User Administration's New Account stops for a person and sends the administrator there, and keeps making accounts that are not people (API users, `crm.config`). U3 to be reworded; the plan, the guide and the course follow (#101). Not built yet. **Decision B ruled 12-09-26 (Doug, option A):** a member's Contact is typed *Member*, and the four Mentor-only member checks (sessions, comms, ambassador, feedback) use one rule accepting Mentor, Member and Administrator. Build plan `prds/member-onboarding-plan.md` approved as written 12-09-26 (Doug); **Stop 0 reached 12-09-26 00:44**: all four CRMs allow Contact type Member and let the Mentor Administration Role create Contacts and mentor profiles, so no CRM change is needed. **Stop 1 reached 12-09-26 01:03**: phase 1, one rule for a member's Contact (v0.412.0), pushed 12-09-26 01:47. **Phase 2 built 12-09-26** (v0.423.0, *Add a member* behind `MEMBER_ADD`, off; ruling 137) pushed 12-09-26; Stop 2 is its live check on the Association, runbook https://claude.ai/artifact/LCWj2pbJvSacNyjVjmKijy (1.3: no Google mailbox there, #118, Doug's choice A 12-13-26). **Still owed:** stop 2; phase 3 (User Administration's New Account sends a person to *Add a member*), after #114 reworks User Administration; phase 4 (the backfill of existing members' Contact type); phase 5 (documents, with #101). Resume prompt `prompts/member-onboarding-resume-prompt.md`. **Stop 2 run 12-13-26 19:41 to 19:44, signed in as Mentor Admin (run by Claude's helper sessions in Doug's Chrome on the Business Mentors Association's system at v0.468.0; runbook 1.4): the member is created, the sign-in is not. Needs Doug's ruling.** *Add a member* made Mia Membertest (a new Contact and a mentor profile, Status Active, Type Member; notice "Member added, with a new contact. Setting up their login…"), then step 2.12 failed: the status window's one line reads "✗ the Google Workspace mailbox mia.membertest@mentorsassociation.org does not exist — create it before approving this mentor (the login's welcome email would otherwise bounce and they could never sign in)." The cause is #118, no Google Workspace connection at the Association; the runbook expected the sign-in to be made anyway. **To rule:** skip the mailbox check on a system with no connection, or settle #118 first. Section 3 passed ("Mia Membertest already has a mentor profile, matched by the contact with the email mia.membertest@example.com. Open that profile instead of adding a second one.", then *Open that profile*); section 4 passed on the application's screens (Type saved as Mentor about 00:43:40 UTC and back to Member about 00:44:15 UTC on 12-14; the Contact's type was not read on the CRM, step 4.4). **Seen, not investigated:** (a) every save of this Active profile runs the login setup again and shows the same failure window, three "Did not complete" Provisioning rows so far; (b) the new profile carries Industry sector "Accommodation and Food Services" and How they heard about us "CBM Email", which nobody entered; (c) the list's Created column shows 2026-12-14, the UTC date, while the profile shows Dec 13, 2026, 7:42 PM (#122); (d) the History tab's "Saved Type." rows showed no old and new value in the row text (no row was expanded); (e) the status window and notices say "Setting up the mentor's login" and "approving this mentor" for a member. **The runbook's wording against the screen, owed:** step 2.10's choice is "Active" (the list offers Accepted-Provisional and Active; "Sets up the chapter mailbox and the sign-in now." is its help text); the name is at the top right; *Add a member* is at the top left of the list; the refusal lines are amber, not red; the green notice does not stay after Close; there is no Status tab, Type is changed in the pop-up *Edit Mia Membertest* under *Mentoring now*, with *Save changes* at its foot and a "This record is still incomplete" pop-up to pass with *Save anyway*; the notice reads "Saved. Setting up the mentor's login…"; the duplicate refusal's buttons are *Open that profile* and *Back*. **Left on the Association:** Mia Membertest's Contact and mentor profile (no CRM sign-in, per the profile's "no User assigned"; confirm on the CRM before the deletes) and six History rows, to remove with Doug's yes before the next baseline capture (#87).

101. **User Administration — closed, with two things owed** (12-04-26 23:45; plan `prds/user-administration-plan.md` revision 0.24). Doug closed stop 5 on 12-04-26 without running the training course, because he is changing how an account is created. Owed, after that change: (1) the course `training/user-administration-course/` (draft 0.2) brought in line with the new create, then run once on the Business Mentors Association's system as Admin, and raised from draft; (2) the guide `user-administration.md` (draft 0.2) brought in line, then published to the documentation site (`scripts/publish_docs.py`, Doug runs `--publish`). **Switched on in Cleveland's production 12-04-26 23:52** (Doug: `USER_ADMIN=true` on the web component of the live spec, deployment ACTIVE; `/users/api/session` answers 401 rather than 404); still owed there, a first look as a CRM administrator, since production's CRM was never read for the page (plan § 5.1). **Boston: release v0.395.0 cut out of turn 12-04-26 23:54 (Doug's option B), Boston (and Lakeside) on it at 23:56; `USER_ADMIN=true` added to Boston's web component, deployment ACTIVE 23:58, `/users/api/session` answers 401, worker heartbeat fresh.** Still owed at Boston, as at Cleveland: a first look as a CRM administrator, since Boston's CRM (EspoCRM 10.0.10) was never read for the page. The next regular train is Sunday 12-06. **Cleveland's production, phase 3a link switched on 12-05-26 00:11 local** (Doug's option A: link only, copy off): `USER_CONTACT_LINK=true` on web and worker, and the worker given the provisioning administrator sign-in (copied encrypted from web, ruling U7). The worker's first pass, 05:20 UTC: *41 logins, 38 linked, 0 copied, 0 errors, 38 differed*. Doug read the differences list and confirmed the Contact right in every case; **copying switched on there 12-05-26 00:28 local** (`USER_CONTACT_COPY=true`, web and worker, Doug's yes). The worker's pass at 05:44 UTC: *41 logins, 0 linked, 38 copied from their Contact, 0 errors*; each old value is in the action history. **Boston: linking and copying switched on 12-05-26 00:48 local** (Doug: "boston looks good. enable linking and copying"; `USER_CONTACT_LINK` and `USER_CONTACT_COPY` on web and worker, the worker given the provisioning sign-in from web, ruling U7). The worker's pass at 05:58 UTC: *4 logins, 2 linked, 2 copied from their Contact, 0 errors*. The Association's CRM still cannot send mail (#76 (6)): a successful *Email a password-change link* and *Email a new password* is owed once its ports open.

100. **User Administration phase 3a — what is still owed** (as of 12-04-26 15:21; plan `prds/user-administration-plan.md` § 3 U6 and U7, § 7 phase 3a; built v0.384.0 and v0.388.0; stops 3a-1 and 3a-2 closed by Doug 12-04-26; both switches on at the Business Mentors Association's system only). (1) ~~The worker's administrator sign-in is not confirmed~~ **confirmed in Cleveland's production and at Boston 12-05-26**: each worker given `ESPO_PROVISION_*` in its live spec, and each nightly pass linked and copied with 0 errors (#101). Still unconfirmed on the Association's worker: Without `ESPO_PROVISION_USERNAME` / `_PASSWORD` reaching the worker (entered at `/setup`, or in the worker's own environment), the nightly pass links and copies nothing and logs *no administrator sign-in*; *Run the check now* and the copies on save still work. Check the Feature readiness card *Logins linked to their Contacts* on each deployment before relying on the nightly pass. (2) ~~Production and Boston~~ **done 12-05-26**: both switches on in each (production after Doug read the differences list; Boston at once, Doug's choice), first passes in #101. (3) **Not checked live**: that writing `phoneNumber` alone replaces only the login's primary number (the runbook changed a name, not a phone). (4) **Known, not fixed** (review, 12-04-26): a Contact phone the CRM refuses on a login (an old number not in international form) fails every night and counts as an error each time; nothing breaks. (5) **History rows recorded before v0.391.1** carry `old`/`new` where the History tab reads `from`/`to`, so those rows show without values; left as they are. (6) **Stop 4's two questions, unanswered**: is `crm.config` meant to be an administrator account on the Association; should training sign-ins (the Sandbox address domain) be left off the account health report.

99. **My settings — what is still owed** (as of 12-04-26 01:23; plan `prds/member-settings-plan.md`, rulings MS1 to MS7; built v0.378.0 to v0.381.0, stops 1 to 3 passed on the Business Mentors Association's system, switch on there only). (1) **Stop 4**: Doug's review of the member guide `my-settings.md` (draft 0.1), then publishing it to the docs site with his OK (an entry in `scripts/publish_docs.py`). (2) **Production**: switch `MEMBER_SETTINGS` on at Cleveland's System Settings when Doug chooses; text size then leaves the name menu there too. (3) **Not checked**: that the action log rows (*Own password changed*, *Own details changed*, *Own picture changed* / *removed*, app *My settings*) are stored — the write is best-effort, and `CActionLog.app` may refuse an unlisted value; look on the Activity page under Doug Bower or Mentor Admin. (4) Later, by ruling: themes (MS3, after the colour-token conversion), two-step verification (#98), the CRM's own email notifications (MS7).

98. **Our sign-in cannot complete EspoCRM's two-step verification** (found 12-03-26 while defining the member settings screen). The shared sign-in sends only a user name and password to the CRM (`POST /api/portal/login` → `App/user`); nothing in the code handles the CRM's second step, the six-digit code. User Administration already shows an account's *Two-factor authentication* as On or Off. **Expected, not tested on a live CRM:** a member whose account has two-step verification turned on in the CRM cannot sign in to any of our applications. Until this is built, do not turn two-step verification on for any account that uses the applications. **Doug chose C (12-03-26):** two-step verification is left out of the member settings screen arc; this item keeps the risk visible. A fix needs the sign-in box to ask for the code when the CRM wants one, a live test on the Business Mentors Association's system with a real phone app, and then, if wanted, a switch on the settings screen.

97. **Boston's install session, 12-03-26: what it found** (kickoff `prompts/boston-install-kickoff.md`). (1) **Boston's CRM sends no email** (read 12-03-26 12:41): EspoCRM's `smtpServer` is empty (from address `connect@bbmentors.org`), its log reads "Could not send user access info … SMTP is not configured" at 17:34:45 UTC, and the server cannot reach `smtp.gmail.com` on 465 or 587 (DigitalOcean's block on new accounts, as on the Association, #76 (6)). Welcome emails and "Forgot your password?" both fail. **Doug chose A** (12-03-26): a DigitalOcean ticket to open 465 and 587 on droplet `crm.bbmentors.org` (ID 603193973, team BBM CRM), then Cleveland's method — `smtp.gmail.com` 465 SSL with a Google app password for a real Boston mailbox (not yet chosen; `connect@` appears to be an alias, item 3). Runbook https://claude.ai/artifact/T44X3sL63rJGretUpS9mzs (`prompts/boston-crm-mail-runbook.html`), section 2 to be added when the ports open. Elena Chernokalskaya's mentor login (made 12-03-26 12:34) has no password she knows: an administrator sets one by hand or re-sends access info after the fix. (2) **Mentor Administration reports "sent a welcome email" when EspoCRM refused to send** (`[login/done]` line, 12:34:45, the same second as EspoCRM's error): the CRM's refusal of `sendAccessInfo` does not reach the screen. A fix to the provisioning login stage. (3) **`connect@bbmentors.org` is likely an alias of Teresa Lang's mailbox**: the Google test reading `OPS_MAILBOX=connect@` got back the profile `teresa.lang@bbmentors.org`, 24,253 messages (inferred from `integrations/checks/google.py`, not seen in Google's console). Settle before mail reading starts at Boston, or the shared-mailbox poller files Teresa's incoming mail into Submission Admin. (4) **Mail reading is not running at Boston**: *Gmail conversation sync* is on only as a `/setup` override, so the worker never starts it (#34, confirmed: no "gmail sync enabled" line after the 12:08 restart). (5) Done the same day: Google Workspace set up through the dialog (test passed 12:06; the organization's key block lifted on project `bbm-apps-516616` only; delegation for client ID 107431131205852510097, delegated admin `elena@bbmentors.org`); the worker restarted 12:08 (Doug's option A); *Verify BBM mailbox exists* and *Create missing mailboxes* switched on by Doug 12:31–12:32. (6) Runbook gaps met: the deployment guide's `PROJECT-ID` links lead to a Request access page when followed literally; the setup dialog's delegation step says "the number kept in the Operations vault" instead of showing the client ID it lists under Integration facts; its restart step offers a full rebuild where restarting the worker alone does.

96. **Server Administration — what is still owed** (as of 12-02-26 23:37; plan `prds/server-admin-plan.md`, resume prompt `prompts/server-admin-resume-prompt.md`). (1) ~~Push v0.372.2 and v0.373.1~~ **pushed and released 12-02-26** (v0.373.1 on Boston and Lakeside too; session closed 12-03-26 22:54). (8) **The website integration guide**, `chapter-website-integration-guide.md` draft 0.1: Doug's comments, then the Squarespace check on Boston's site once Boston sends its values (Doug emailed them 12-03-26), then publish to the documentation site with Doug's OK. (9) **Phase 6, the server list and a page per server** (plan § 7 phase 6, Doug 12-03-26): built and live, v0.382.0 (the grid, the server page with Details, Performance, Actions and Logs and security, every action in a pop-up, agent 1.3.0 with network traffic) and v0.386.1 (the reason column last, named *Why this status*). Stop 6.1 passed 12-04-26; **stop 6.2 passed 12-04-26** (the Association's server on 1.3.0, read 18:54). Owed: **stop 6.3**, the reinstall on Cleveland's production server, runbook https://claude.ai/artifact/Kbi7FmP4CH1qrEM5ZeJBRm (never reported, but the server's agent read 1.3.0 on 12-06-26, so the reinstall happened; Doug to close); **Boston's server** after a release carries agent 1.3.0 to Boston's application; **stop 6.4**, the course, now revision 0.3 for the new page (it is item 3's run). (2) ~~Doug's ruling on guide step 12.6~~ **ruled 12-03-26** (option A): it stays the last step of stage 12; Boston followed it with nothing different, so it is marked done for real. (3) **The course** — stop 5, section 3: take `training/server-administration-course/` once, then raise it from draft 0.1. Doug Bower in a private window will do (read 12-03-26: a regular user in the System Management Team, so section 5.3's refusal shows). (4) **A *System Management* training sign-in** on the Association for real trainees. (5) ~~**Boston**: its release brought to v0.373.1 or later, its owner's two DigitalOcean tokens (as the team's Owner, so billing is offered), the agent on `crm.bbmentors.org`.~~ **Done 12-03-26** (Doug: "Boston is done. It went well!"; Boston's `/healthz` read v0.373.1). (6) Delete the old `server-admin-readonly` token from the Association's Owner sign-in. (7) The Association server's other findings remain in #94 (the database image not pinned, port 8080 open, SSH sign-in attempts).

95. **~~Doug's role in the Association's DigitalOcean team changed, and his token vanished~~ — a false alarm, resolved 12-02-26 23:22.** Doug has two DigitalOcean users in that team: doug@dougbower.com (Member, no billing) and the Admin email (Doug Bower, **Owner**). The stop 2 and stop 3 tokens were made as the Owner, so the Member's Tokens page did not list them and offered no billing. The real fault: the Association's stored read-only token was replaced at about 21:20 with a value DigitalOcean did not recognise (the token's *Last used* stopped then; inferred, the settings History not read), giving 401 to every read. Fixed by a new read-only token, `server-admin-readonly-2`, made as the Owner and pasted through Fix DigitalOcean: all eight checks pass. Owed: delete the old `server-admin-readonly` from the Owner's Tokens page.

94. **~~The Association's CRM server: four findings from Server Administration phase 0~~ — ALL FIXED 12-07-26** ((1) pinned, (2) 8080 closed, (4) fail2ban and a cloud firewall: see #103 (e); Cleveland's production and Boston likewise) — (found 12-02-26, read-only probe; `prds/server-admin-plan.md` § 9). (1) The database image is `mariadb:latest`, not pinned — a pull and restart could upgrade it; pin it to the version now running, as the CRM image is. (2) Port 8080, the CRM's websocket, is published by Docker, which bypasses ufw, so it is reachable from the internet; bind it to the web server only or close it. (3) 9 security updates waiting and a reboot required (up 22 days) — **done 12-02-26 at stop 3 of Server Administration** (security updates applied and the server rebooted through the application; 0 waiting, no reboot needed, read 18:24). (4) 965 failed SSH sign-ins in 24 hours with no fail2ban. Also: SSH to crm-test (104.131.45.208) times out from Doug's desktop computer, cause unknown. The same checks are owed on Cleveland production and Boston. Server Administration will show all of these once built; each fix is Doug's to approve.

93. **Dropbox and git — the third incident, and the arrangement that replaces the old setup** (found 11-29-26). Dropbox created `.git/index (doug-laptop's conflicted copy 2026-07-28)` in this repository on 07-28-26; the reflog ends 07-30-26 while Dropbox kept delivering working files until 11-19-26, so the folder looked current while its database described a July state on an abandoned research branch — **unnoticed for four months**. Nothing authored was lost (all 82 differing tracked files proved to be previously-committed states, and the two local-only commits held content byte-identical to `origin/main`), but seven gitignored files were unique to that folder, the DigitalOcean production specs among them. Worse, `CWRU-memory-poisoning-testbed` had a conflicted copy of a *ref* file and could not `fetch` at all while being worked in. Machine-wide: 16 of 18 repositories were syncing `.git` through Dropbox, 6 held conflict files, ~91 authored commits and 3 stashes existed on no remote, and `chapter-website-prototype` had no remote at all. **Done 11-29-26**: everything pushed (19 branches, 3 stashes preserved as branches, a private repo created for `chapter-website-prototype`); the testbed repaired and 14 conflict files quarantined with refs verified identical and `fsck` clean; all 18 repositories converted so that git's database lives in `~/.gitstore/<project>.git` **outside Dropbox**, linked by a one-line `.git` pointer file; ~6.4 GB of virtual environments, caches and databases excluded from Dropbox; `~/Dropbox/Projects/dev-environment` created (pushed, private) holding `REPO-SETUP.md`, `INCIDENTS.md` and four scripts; a systemd user timer runs `repo-sweep.sh` daily at 09:00 and notifies only on findings. The derelict folder is `_derelict-cbm-client-intake-20261129` (renamed, not deleted), and this repository's folder is now a fresh clone of `main`. Owed: (1) **the desktop** — one `sync-setup.sh --attach` per project and `uv sync` where needed, and a check of its own ignored `.git` for anything unique before the derelict folder is deleted — **done for this repository 12-01-26**: attached by Doug, the project doctor reads "All clear", `uv sync` current; the desktop's old database (`_derelict-cbm-client-intake-20261129/.git`) holds no unpushed commit and no stash (its `HEAD` `4bfc5255` is on GitHub), so the derelict folder may be deleted at Doug's word — **but not before the project's `.env` is copied out of it**: the fresh clone has none, so local scripts cannot reach crm-test (found 12-02-26; the copy is Doug's step, `cp -n` from the derelict folder). **Update 12-02-26 17:14: the derelict folder has been deleted** (present at 00:03, gone by 17:10; who deleted it is not recorded), so the `.env` now exists only in Dropbox's deleted files (dropbox.com/deleted_files, `Projects/_derelict-cbm-client-intake-20261129`), restorable for about 30 days, until roughly 01-01-27. **Doug, 12-02-26: leave it for later** — nothing urgent needs it (only scripts run from this computer against crm-test; the Association's scripts use `~/.config/cbm-bma/bma.env`). After the window, rebuild it from `.env.example` with crm-test's address and key; (2) `~/src/cbm-client-intake`, now redundant, to be removed; (3) three worktrees still inside Dropbox (`crmbuilder-wt-pi406`, `crmbuilder-wt-pi514`, `CWRU-memory-poisoning-testbed-upgrade`) to move to `~/work`; (4) `OLD_DELETE_espoCRM_Integration`, the last repository with no remote, to be kept or discarded. **Note for future cleanups:** the entry recording incidents 1 and 2 (added 07-28-26, `e63ae9a0`) is no longer in this file, which is why the permanent record now lives in `dev-environment/INCIDENTS.md` rather than here.

92. **The training application** (11-21-26; plan `prds/training-app-plan.md`, rulings TR1 to TR12). **Built 11-21-26 to 12-02-26 in six phases, every stop passed on the Business Mentors Association's system** (phase 1 v0.362.0 to v0.362.2, phase 2 v0.363.0 and v0.363.1, phase 3 v0.364.0 and v0.364.2, phase 4 v0.365.0, phase 5 v0.366.0 to v0.366.9, all pushed; phase 6, the documentation, v0.366.11). History in `CHANGELOG.md`; the course format in `training/CLAUDE.md`; the staff guide `training-courses.md`. `TRAINING_COURSES` and `TRAINING_HELP` are on at the Association only. **Still owed:** (1) **Stop 6 passed 12-02-26** (Doug approved `training-courses.md`, now revision 1.0, and `training/CLAUDE.md` revision 2.0); `training-courses.md` published to the documentation site 12-02-26 with Doug's OK (book *Training Courses*, page *Training courses — user guide*, readable without signing in; in `scripts/publish_docs.py`, whose check read it back as matching). (2) **`TRAINING_HIDDEN_COURSES=reminder-test,onboarding-test` on every deployment but the Association** before Training courses is switched on anywhere else; **Boston: set 12-03-26 00:09** (Doug's yes; Training courses had been switched on there without it — both test courses were listed as due on its home page; gone after the change, read back); `onboarding-test` would otherwise tick a real mentor's box. (3) **Left on the Association for #87's deletion list**: `RECORD_HISTORY_TAB` switched on (Doug, option A at stop 4), the *Training completed* tick on *Test Mentor BMA DELETE-ME*, Doug Bower's completion of `onboarding-test`, five help questions in `training_help`, and Training help switched on. A restore before #87's re-capture removes the read-only API user `traininghelp` (`training-help-api-user-crm-handoff.md` § 6). (4) **The evaluation demo** (`/courses/evaluation-demo`, draft 0.6): Doug's first run-through end to end, **started 12-02-26 as Doug Bower** (who had no earlier ticks; stop 1's were recorded under Admin, Kitty Cat, Joe Mentor and Mentor Admin). Section 2.1's email never came: the business name was sent without initials, so it reused the 11-21-26 *Riverside Candle Co.* and its answered business profile, and the survey was skipped by design; course 0.6 fixes the wording (pushed 12-02-26). Doug chose option A: redo section 1 with initials and a `+demo` address, then carry on. Resume with `prompts/evaluation-demo-runthrough-resume.md`; and `business-evaluation-guide.md` awaits his review before publishing. Its Claude page was deleted 12-02-26 at stop 6a (Doug: as recommended). (5) **Later, by decision** (plan § 9): which real course is mentor onboarding, and whether the events marketing manager course is rewritten as steps.
91. **The Ambassador Program, built v0.360.0 (11-21-26), committed, not pushed**, dark behind `AMBASSADOR_PROGRAM` (decisions AM1 to AM7, `prds/Ambassador Program/`; Doug: build in one session, check when done). Owed, in order: (1) Doug's review and push; (2) the Association's baseline re-capture (#87); (3) **DONE 11-21-26 on the Association's CRM, before #87 by Doug's choice ("now")**: `crm-plans/ambassador.json` applied and verified (fingerprint `0752a621376f`), `scripts/migrate_ambassador_roles.py --apply` read back OK with a rebuild; the org-wide key lists `CAmbassadorActivity` (200, none yet) and the Mentor Role holds the 26 field rules — a restore before #87's re-capture loses the table's rows, and #87's re-capture must include it; no other CRM has it; (4) **pushed 11-21-26; the Association serves v0.360.0 (`/healthz` and the served `/ambassador/app.js` read 10:49)**; switch on at the Association's System Settings and run the check runbook https://claude.ai/artifact/HswsNraBbbnLeEPpwZX2y8 (the PRD's § 12 checks, as Joe Mentor and as `doug.bower@mentorsassociation.org`); the referral's applied half (a client intake form submitted as Sam Baker) is not in it yet; **runbook completed by Doug 11-21-26**, one fault: the Analytics page read zero active ambassadors and zero activities, because its range filter left out reports dated today — fixed in v0.360.1, pushed 11-21-26 (the Association's `/healthz` read 0.360.1); Doug's recheck after the page's Refresh passed 11-21-26. **Second fault, found by Claude reading the CRM after the runbook: Mark done (C5) and Lee's review outcome (C8) were not stored** — Doug's account is in the Mentor Team, and the Mentor Role's field rules dropped those fields with an HTTP 200; fixed in v0.360.2 (the review list writes under the key, read back), pushed 11-21-26 (the Association's `/healthz` read 0.360.2); Doug redid C4 and C5 for Dana Whitfield 11-21-26 and the CRM stored the done flag, note and his name (read back by Claude). **The referral's applied half passed 11-21-26** (Doug's choice 1): a client intake submitted by script as Sam Baker created engagement `Sam Baker — Intake 2026-11-21` with Referred by Joe Mentor, Joe's report reads Applied, Sam's contact moved from Prospect to Client with no duplicate, and the "Your referral applied" email was skipped as designed (Joe's address is a training one). **Found on the way:** the public forms refuse a `bma.test` address (the email check rejects the reserved `.test` name), so Sam's contact was moved to `sam.baker@harborbakery.example.com` first; a training referral can only reach the applied half with an `example.com`-style address. More records for #87: Sam's engagement and client profile, Harbor Bakery, Harborlight Bank's funder profile, and the seven activities; (5) **crm-test: CRM build applied 11-21-26** (plan fingerprint `0752a621376f` verified; roles read back with a rebuild; the org-wide key lists `CAmbassadorActivity`, 200) and the enricher gained `add_ambassador_activity` (Joe Mentor: a shared post, a partner contact with its Ambassador Contact session on Cuyahoga Small Business Alliance, an open follow-up for the review list, and Rita Referral as a referred potential client; dry run reads four reports). **Owed on crm-test, in the re-baseline sitting (`SANDBOX-RESET.md`)**: `enrich_training_data.py --apply` the morning after a reset, then Doug's droplet `purge-deleted --apply` and `baseline --apply`; until then the nightly restore empties the new table and the Referred by columns (structure survives). Then production at a Sunday 17:00 UTC slot, Boston and Lakeside. **The portal's sign-in moved onto the shared box in v0.361.0** (Doug, 11-21-26: build it now, he tests later the same day; committed, not behind a switch — its push changes every deployment's sign-in screen at once); checked locally with stubbed answers (signed out, a wrong password, the reset screen, sign-in to the home view, Sign out, the `?next=` return); **live everywhere 11-21-26** (pushed with the training session's v0.362.0; the Association's and production's `/healthz` read 0.362.0 and both portals load `/shared/signin.js`, 12:27); **Doug's check passed 11-21-26** ("everything looks good": sign-in, Sign out, the reset screen, and Chrome's saved password offered). **Documentation and demo (AM8 to AM10, 11-21-26, v0.364.1, pushed; the Association's `/healthz` read 0.364.1 at 23:25)**: `ambassador-program-overview.md`, the user guide `ambassador-program.md`, and the course `training/ambassador-course/` (`/courses/ambassador-demo`, draft 0.1). Setup page https://claude.ai/artifact/2d9dcVirER5puhCJTgUwLt (part A, the push, done by another session's push). Owed: Doug adds the training sign-in for the role *Ambassador program team* (Mark Marketing) at the Association's System Settings; a first run by a test user; publishing both documents to the docs site (a new book, then entries in `scripts/publish_docs.py`; Doug's OK). Later phases named in the PRD § 11: the personal referral link and QR code, paste a signature, recent people, picking the event.

90. **NGINX2Root (CVE-2026-123007, CVE-2026-123633; disclosed 11-18-26), the two loose ends** (11-20-26). All five CRM servers were patched to `nginx:1.31.9` the same day (`scripts/patch_nginx2root.sh`, v0.356.4). **(1) DONE 11-20-26: the docs server's BookStack updated to v26.09.3 with NGINX 1.30.7** (`scripts/update_bookstack_nginx2root.sh`; dump `/root/pre-nginx2root-bookstack-20261121-0449.sql.gz`, old image saved as `bookstack-pre-nginx2root:saved`; the public site answered 200). Before that: the docs server's BookStack container carried NGINX 1.30.4 (fixed: 1.30.7), with `http2 on`. It is not reachable from outside, verified 11-20-26: its ports are not published, and Caddy (not NGINX) answers the public and forwards to `bookstack:80` as plain HTTP. Judged routine by Claude 11-20-26 (not a ruling of Doug's): take the fix with the next BookStack image update, then confirm with `docker exec bookstack nginx -v`. (2) **A new CRM server still gets the bare `nginx` image**: EspoCRM's own `install.sh`, run by CRMBuilder, writes it, so a new chapter's CRM gets whatever is latest on its build day. The fix belongs to the `crmbuilder` repository's own process: kickoff prompt `prompts/crmbuilder-pin-nginx-prompt-v0.1.md` (approved rev 0.2, 11-21-26), started by Doug in a CRMBuilder session 11-21-26: SES-464 (its opening answer missed the catalogue, recorded there as PI-608; Doug answered the follow-up). The result is that session's to record; mark (2) done here when it lands. (1a) The BookStack update is `scripts/update_bookstack_nginx2root.sh` (Doug asked for it now, 11-20-26); it stops with nothing changed if the newest image still carries an unfixed NGINX. (3) The `listen ... http2` lines are deprecated in favour of the `http2` directive; a warning only, fix with (2).

89. **The home page and Chapter News** (11-17-26; plan `prds/home-page-plan.md`, rulings 1 to 9 from Doug's design session of 11-16-26 to 11-17-26; mockups https://claude.ai/artifact/D6Gm6i9qYgBsYmMtUSfAmY, the Mix artboard chosen). **Phase 0 built v0.340.3 (11-17-26), committed, not pushed**: the contrast fix to the base design tokens (`--cbm-gold` `#8F6420`, `--cbm-btn-bg-hover` `#7A5518`, `--cbm-text` `#5B6676`, new `--cbm-gold-light`). Owed: (1) Doug's review and push; (2) stop 0, an intake form, a staff application and the portal looked at on the test system; (3) **Boston's colour file fails the same check**: white text on its `--cbm-gold` `#f59b4c` measures 2.2 to 1 (`prds/chapter-network/chapters/boston-chapter-tokens.css`); the chapter decides its own colours, so tell Boston and offer a darker orange; (4) **phase 1 built v0.343.0 and pushed (11-18-26); stop 1 passed 11-18-26**: Doug ran the runbook https://claude.ai/artifact/7uHzqvewB6HhxqN8FMJMKB on the test system as Joe Mentor, Kitty Cat, Mark Marketing and an administrator, every step as described, and switched `HOME_V2` back off there; phase 2's prompt is `prompts/home-page-phase2-prompt-v0.1.md`; (5) **phase 2 built v0.346.0 and pushed (11-18-26); stop 2 passed 11-18-26** (runbook https://claude.ai/artifact/EamPwU7n23HVucX4bbs9uC; the session made for today stays in the Association's CRM, one more record for #87); **Doug's three changes after it built v0.348.0 and pushed (11-18-26), checked by Doug on the test system the same day** (runbook https://claude.ai/artifact/GuNqRxRsYXNQ7Snt8vThcu, every section as described, the evaluation dialog and the time slots at Larger included): a Directories menu, Upcoming events in its own panel, and a text size on every staff page (`frontend/shared/textsize.js`, preference `ui.textSize`, option A); **phase 2 closed**; phase 3's prompt is `prompts/home-page-phase3-prompt-v0.1.md`; (6) **phase 3 built v0.349.0 (11-18-26) and pushed** (the Association's `/healthz` read 0.349.0 on 11-19-26); **v0.349.1 (11-19-26, committed, not pushed)** changes it at Doug's stop 3 comment: an Email row, and My Email's "reply there" button, open the conversation on the record's Communications tab with Reply one click away (option C); **v0.350.1 (11-20-26, committed, not pushed)**: a click anywhere on a Needs you row, or on a My Email row, opens it: Needs you, Doug's eight answers at its first stop all as recommended (Closing left out until an engagement has a planned end date). **Pushed; stop 3 passed 11-20-26** (Doug: "All points done"), one example of each kind on the test system (runbook https://claude.ai/artifact/B5LwGJK72qAHv7RwtGBqhA; the Summary and Email examples come from `scripts/sandbox/home_needs_examples.py`) (the records made for it stay in the Association's CRM, more for #87: the session Home page check — no notes on Copperkettle Brewing, the session Home page check — meeting summary on Fernwood Landscaping, and the client's reply on Brightline Bakehouse's cash-flow thread); **phase 3 closed**; (7) **phase 4 built v0.351.0 (11-20-26), pushed, stop 4 passed 11-20-26 ("Runbook completed successfully"); phase 4 closed**: At the chapter, Doug's eight answers at its first stop all as recommended (the calendar year's clients served, sessions held and hours mentored for every member, "yours" for mentors, Running call campaigns as asks, the Analytics dashboard in its own last panel, workshops left to Upcoming events). Checked with the runbook https://claude.ai/artifact/2XPCT1B76fBASnXWBU1NCs); **Marketing Management and Campaign calls are switched on at the Association and stay on**, Doug's choice B 11-20-26, so the asks can be seen there — Campaign calls was off); phases 5 to 7 (plan § 8) are not started; Doug asked (11-20-26) for phases 5 to 7 and part (8), the fixed header bar, in one session with no user prompts and one big test at the end: prompt `prompts/home-page-phases5-7-autonomous-prompt-v0.1.md` (draft for Doug's approval; it replaces `prompts/home-page-phase5-prompt-v0.1.md`). (8) **The new home page's header bar must never scroll away** (Doug, 11-19-26: "If there is a scroll bar, the menu at the top (sign out row) should never disappear"): when the page is taller than the window, the white bar with the applications, the text size and Sign out stays fixed at the top while the sections scroll under it. **Built v0.352.0 (11-20-26), committed, not pushed**: the bar is sticky and sits directly in the page body, so the footer cannot push it off; an open narrow-screen Applications menu scrolls inside the bar. Checked locally at three text sizes, wide and narrow; Doug's check is in the big test. (9) **Phase 5, Chapter News core, built v0.353.0 (11-20-26), committed, not pushed**, dark behind `CHAPTER_NEWS`. **Which CRMs hold `CChapterNews` and `CChapterNewsReceipt`: the Business Mentors Association's only** (applied 11-20-26 by `scripts/migrate_chapter_news_schema.py`, read back, the API role granted; crm-test, Cleveland's production and the chapters not built, and the script refuses them). (10) **Phase 6, read reports, built v0.355.0 (11-20-26), committed, not pushed**: the Read column and the Read report on the Chapter News page. (11) **Phase 7, the weekly digest, built v0.356.0 (11-20-26), committed, not pushed**, dark behind `NEWS_DIGEST`: Monday 08:00 chapter time, from `OPS_MAILBOX`, the member's opt-out on the home page, **Send me a test digest** on the Chapter News page. **v0.356.1**: the test digest reaches an administrator in no team. **One big test closes the fixed header and phases 5 to 7** (the plan's stops 5 to 7 in one): runbook https://claude.ai/artifact/32PbB24NvK3wd5sN4TUuwN (and https://claude.ai/artifact/8YKEeGJfw9XAJvEK3yKF4T for items 3 and 4 after the fixes). **Run by Doug 11-20-26 on v0.356.3: the fixed header bar and phases 5 and 6 passed; stops 5 and 6 closed.** Found during it and fixed: v0.356.2 (a large picture shrunk before upload; a click anywhere on a news row opens it) and v0.356.3 (a button address starting with / stored in full; a CRM refusal named in words; action-log entries written without a record link, because `CActionLog.record` cannot point at `CChapterNews` — adding it to that link's entity list is a CRM change not made). **Still open: stop 7, the digest's delivery.** Send me a test digest was refused (HTTP 400, 23:45 UTC): Doug published as the CRM login `admin`, which has no email address (inferred from the user record, not from the page's words). Doug chose option C (11-20-26): the digest stays untested; to close it, send the test from `doug.bower@mentorsassociation.org` (in the publishers' team, has an address) with Chapter News on. Records the test left in the Association's CRM, more for #87: four items Published (items 3 and 4 twice, one entry from each runbook), two Big test: the member handbook is online items (one Withdrawn), Joe Mentor's three receipts and one by `admin`. Phase 5 still owes the read as a real non-administrator, which needs a password typed by Doug: `PYTHONPATH=. uv run python scripts/check_chapter_news_build.py --env-file ~/.config/cbm-bma/bma.env --as-user joe.mentor@bma.test`; Doug's check in the big test. (12) **Publishers are the Marketing Admin Team** (Doug, 11-21-26): v0.359.4 changed the default of `NEWS_PUBLISH_ALLOWED_TEAMS` from System Management Team; pushed 11-21-26. Owed: check that the Association's System Settings stores no old value for *Chapter News — publishers*. (13) **User guide and training demo** (11-21-26, pushed): `chapter-news.md` revision 2.0 for members, publishers and administrators, and `training/chapter-news-course/chapter-news-demo.md` revision 0.1 (Mark Marketing as the publisher, Joe Mentor as the member), written in the manner of the Business Evaluation course. Owed: (a) Doug runs the demo once on the Association; (b) ~~bring the demo to the served-course format~~ done 12-09-26 (v0.425.0, revision 0.2, `chapter-news-demo`, #113 stop 1); (c) publish both to the documentation site with Doug's yes (`scripts/publish_docs.py` entries, a book and pages). The demo's test digest is refused by design (Mark Marketing has a training address), so stop 7 still needs a publisher with a real address. **Boston's CRM built 12-03-26 00:16** (Doug, 12-03-26: "Go ahead with data for events, chapter news"): `scripts/migrate_chapter_news_schema.py` now allows `crm.bbmentors.org` by host (`ALLOWED_HOSTS`), applied with fingerprint 1713fd55b492 — both record types, their fields and links, the API role's grants, all read back; `check_chapter_news_build.py` as the application's key passes (no items yet). **Switched on at Boston 12-03-26 00:20** (Doug's yes; with the events rail, `PORTAL_CALENDAR`): the home page shows the Chapter News panel (no unread news) and the Upcoming events rail (none upcoming); publishers are Boston's Marketing Admin Team (the default); the weekly digest stays off. **12-22-26 14:38:** Cleveland's CRM build is allowed (branch `feat/89-chapter-news-cleveland`, on Doug's "yes" of 12-22-26 in the session "Cleveland feature flags"). Owed: its release, the dry run there, Doug's go for the apply, and the switch. **12-22-26 14:59:** the CRM build applied on Cleveland's production (Doug: "Yes make the changes now."); owed: the switch. **12-22-26 16:06:** Chapter News is on at Cleveland's production (Doug: "lets turn on chapter announcements"); the weekly digest is off.

88. **A mentor's photo is served with its hidden metadata, including a phone's GPS location** (found 11-17-26). `GET /api/website/mentors/{slug}/photo` returns the stored attachment's bytes unchanged. Matt Mentor's former photo on the Business Mentors Association's system was a phone picture carrying the camera model and GPS coordinates, readable by anyone through the public website. A real mentor who uploads a phone photo in My Mentor Profile would publish where it was taken. Fix: strip metadata (EXIF, GPS) when a photo is uploaded (`mentorprofile/service.py` photo upload, Mentor Administration's photo upload) and, for photos already stored, when one is served by the website and the mentor-profile proxy. Matt's old attachment is no longer linked or served; it stays in the CRM until the next restore. Not started; needs Doug's go-ahead.

87. **The Business Mentors Association's training baseline — re-captured 12-06-26 15:51 UTC; one thing still owed.** Doug, 12-05-26: reset to the last snapshot because of the garbage records. Done 12-06-26: everything made since 11-12-26 16:15 UTC saved read-only to `~/.config/cbm-bma/saved-events-12-06-26/` (events, sign-ins without secrets, three event graphics); the CRM restored to the 11-12-26 baseline (00:33 local time), which removed every test record listed in the 12-01-26 survey; remade before the capture: `crm.config` (same password as `bma.env`, made with the provisioning administrator), `traininghelp` (new key in `bma.env`, three proofs passed; old file kept as `bma.env.pre-traininghelp-12-06-26`), Angela Fournier's sign-in (her profile typed Member, for #102) and Beatrice Nolan's (profile Active), the move to `bma.test` and the twelve website mentors, and four of Kitty Cat's events (Doug, option A: QuickBooks for Beginners, the Intermediate User, the Expert User and NonProfits, with their graphics and two partner links; Supply Chain Risk, test event, the two Hosting test events and Test With Sharon not kept). Doug ruled 12-06-26 to delete the baseline's own 11-10-26 deploy-test chain (*Test Mentor BMA DELETE-ME* mentor profile and Contact, *Test Applicant DELETE-ME*, *Test Bakery DELETE-ME* with its client profile, engagement and session); the session also deleted the sign-in `doug.bower@mentorsassociation.org` by mistake (it is Doug's own) and restored it, renamed *Doug Bower* (option A: no mentor profile). The marked rows were purged and the baseline taken by Doug 15:51 UTC. Containment: 0 blocking issues. **Review passed 12-06-26** (Doug, review page https://claude.ai/artifact/EA5YtUDwAstsjDdnQrmy6S sections 1 and 2; checked by Claude 10:55 from the web log and inside the web container: the key the application holds reads engagements on the training CRM and is refused CActionLog, *Sandbox address domain* reads `bma.test`, Joe Mentor signed in with his 7 engagements and I need help answered). **Owed:** (3) Angela's and Beatrice's sign-ins have no password. Also left by the restore, outside the CRM: the application's Documents entry for `attachment-test.pdf` (`77c37cec-492a-4ff4-986e-15f48190a79d`) and its file in the Drive folder, and other application rows that point at removed CRM records. **(4) Re-capture owed after two fixes on 12-09-26** (`~/.config/cbm-bma/sandbox.sh baseline`, Doug's go first; remove his own test records first): Joe Mentor was added to the Assigned Users of the company, contact and client profile of Verdigris Ceramics and Marlow Pet Supply (`scripts/audit_assignment_stamps.py --all-statuses --heal`; both are Completed, which the nightly stamp check skips, so his Details tab showed "Your CRM role can't view this"), and Halstead Print Works — Mentoring was set from Assigned to Active (it has a Completed session; Doug's choice B). The seeder makes both right on a fresh seed; a restore before the re-capture brings both faults back. **The Joe Mentor check of the two fixes passed 12-13-26 19:35 to 19:37** (run by Claude's helper sessions in Doug's Chrome on the Business Mentors Association's system at v0.468.0): Verdigris Ceramics — Mentoring's Details tab shows the card *Client Business Profile* with its fields (Client Contact Email, Industry Sector) and no "Your CRM role can't view this"; Halstead Print Works — Mentoring reads Active. Both were also read in the fixed state on the CRM by the session that fixed them (12-13-26 23:35 UTC). **Before the re-capture, records made on the Association's CRM since the capture of 12-06-26 15:51 UTC** (read 12-13-26 23:35 UTC, CRM records only; submissions, Documents and Drive files were not read): remove the event "DB cancellation test 12-10", its two registrations and the Contacts Doug Bower and Test Trainee (12-09-26, Mark Marketing); remove the email template "XX Practice" (12-09-26, with Doug's yes, #110); remove the intake "Lori Test 2" (12-11-26: company, contact, client profile, engagement); confirm with Doug before removing the intake "Maple Street Bakery XX" / "Pat HagarBaker DB" (12-13-26 22:58 UTC: company, contact, client profile, engagement); **keep** the email template "EventCancelled" (the application finds it by name); **keep until #107's stop 2** the user "Password Test" (`pwtest.stop2`), then remove. Added by the 12-13-26 sitting: Mia Membertest's Contact and mentor profile and six History rows (#102), and at the Association's Central services the two test reports 3B0C504F and 11173B47 (#121). The settings switched On that day stay On: *Central services — more detail in a report* and *Managers reach their own partners and funders*.

85. **The Business Mentors Association's system is the test system** (11-14-26, Doug's decision, option A). Its application `bma-intake` (`1944c6a4-ac65-4982-bad1-d3f637d91fb5`, doctl context `bma`) was moved from the `release` branch to `main` by `~/.config/cbm-bma/track-main.sh`, run by Doug: three components switched, deployment `58f014f4-aad2-4a0c-b0ef-27374bb0f981` ACTIVE 13/13, `/healthz` read v0.332.0 (it ran v0.319.0). The live configuration from before is kept at `~/.config/cbm-bma/bma-app.pre-main.yaml`; the undo is in the script's header. Every push to `main` now deploys there. `CLAUDE.md` § Deployment and `DEPLOYMENT.md` § *Reviewing a change before it reaches production* now say to switch features on and check them on the Association, not on crm-test. Owed: (1) **the switches that are on at crm-test's `/setup` are not on at the Association's** — at least `BUSINESS_EVALUATION` and the Integrations tab (#82, #83). Each one is switched on there when it is next tested, along with the CRM changes they need (the Business Evaluation's CRM plan and Mentor Role grant are applied on crm-test only). (2) **The Association's `/healthz` reports `environment: production`**, so its footer reads *(Production)*: the environment is derived from the CRM address (`Settings.environment`). Decide whether to set `ENV_LABEL` to `Test` there; the chapter itself is not yet formed, so nothing real is on it. (3) **The Association no longer rehearses the release train**: a release now changes Boston and Lakeside only. (4) `~/.config/cbm-bma/bma-app.yaml` (stage 11) still names `release`; it was already owed for deletion (step 11.3) and must never be re-applied. (5) Work done on the Association's CRM is lost by the next `~/.config/cbm-bma/sandbox.sh restore` (#81 (5)); test records stay until then, since the restore is not nightly.

84. **Event hosting methods: Zoom Meetings, Zoom Webinars, other platforms** (11-14-26; plan `prds/events/event-hosting-plan.md`, rulings EH1–EH10 from Doug's design discussion of 11-14-26; build prompt `prompts/event-hosting-build-prompt-v0.1.md`, a separate session). Zoom Meetings with registration becomes a hosting method beside Zoom Webinars, a typed link to another platform, and the outside host (#80); the event form offers each with a default per audience and guards; each chapter keeps its own Zoom account and one event host user. **Step 1 done 11-15-26** (v0.332.1, `scripts/probe_zoom.py --meetings`, run by Doug on the Business Mentors Association's Zoom Pro account): ten meeting scopes added to its app; personal join links, a registrant joining without the host, and the participant report matched to the registration by `user_email` (no `registrant_id` in the report) all proved; capacity 100; the test meeting deleted. Plan § 3 holds the findings and the scope list. Owed: (1) ~~Doug's review of the plan and the prompt~~ approved 11-14-26 by running it; (2) ~~the Zoom split on System Settings~~ **built v0.333.0 11-15-26** (Integrations tab phase 9 part one, #82; pushed 11-15-26), so step 4 can run; (3) ~~the probe~~ done; plan § 6 point 4 ruled EH11 11-15-26 (webinar-like meeting settings), point 5 decided in the build session (the overlap warning counts webinars and meetings under one host user); the co-host setting on the Association's account is unread (the probe reports it from v0.332.2); guide step 5.5 needs the ten meeting scopes; **step 3 done 11-15-26 on the Business Mentors Association's CRM** (v0.332.3, `cevent-hosting-method-crm-handoff.md`; the Hosted by field applied there first, then the hosting method, both read back; its configuration administrator `crm.config` made by Doug the same night — **a training-data restore there removes `crm.config` until a new baseline is taken**); not on crm-test, production or Boston; **plan § 6 fully settled 11-15-26** (rulings EH11 to EH14); step 4 waits only for Integrations phase 9 (#82), whose prompt gained the split as its first part 11-15-26 (`prompts/integrations-tab-phase9-prompt-v0.2.md`, draft for Doug's approval); (4) the CRM change for `CEvent.hostedBy` (#80) on crm-test; (5) ~~Zoom Meetings in Events, Other platform's registrations~~ **step 4 built v0.341.0 11-17-26, not pushed, dark** (`ZOOM_MEETINGS_EVENTS`, new `EVENTS_OTHER_PLATFORM`; `events/hosting.py` is the one rule). Doug, 11-17-26, option B: Zoom Meetings also hosts members-only events. Owed from step 4: (5a) unseen against real Zoom. These calls are proved only for the probe's own settings, not for EH11's: the meeting's create settings, the registration on/off PATCH (`settings.approval_type`), and re-registering an email Zoom has already cancelled. (5b) In EH11, who may share the screen is not a per-meeting setting in Zoom's API: the event host user must be set to Host-only sharing in Zoom, and guide step 5.5 should say so. (5c) ~~the Join URL box on a members-only Zoom Meetings event~~ hidden in v0.342.0. (5d) A public webinar's general join link still rides the public event payload, as before; Other platform's and Zoom Meetings' no longer do. Ruling owed on whether webinars should match. (6) ~~the event form~~ **step 5 built v0.342.0 11-17-26, not pushed** (the method on every online event, its line and readiness, defaults per audience, the check before a save naming the platform, the capacity refusal, the overlap warning). Seen only in a browser against stubbed data, never against a CRM. The overlap rule rests on Zoom's documentation, not a trial. (7) the live check on the Business Mentors Association's system: **runbook page written 11-17-26**, https://claude.ai/artifact/Fh8pdPmKZHvBsZUazqCPfy (75 steps; push, Zoom user settings, System Settings, two meetings, a public and a member registration, the meeting joined, attendance, Other platform, clean-up), not yet run; its test events, registrations and Doug's contact join #87's clean-up list; **found in the run, 11-18-26:** (7a) the Association's worker runs with `EVENTS_ENABLED` off (the spec sets it on the web component only; the worker never logged *events attendance pull enabled*), so every confirmation there was skipped as *confirmation email is not switched on* and attendance would never be pulled. Fixed for the run by a System Settings override (runbook § 6 steps 12–13); the lasting fix is `EVENTS_ENABLED` on the worker component in the Association's spec, and the same check is owed for production, Boston and Lakeside; (7c) **the run, 11-18-26 to 01:30**: sections 1–5 passed (meetings created with EH11's settings, the capacity refusal, the overlap warning, the platform named before publishing, registration switched off and on in Zoom); the public registration reached Zoom with a personal `tk=` link every time; the confirmation never arrived, for three causes found in turn — the worker lacked Events (override set), the eight event templates were missing (seeded by `scripts/seed_templates.sh bma --apply`), and **no worker confirmation had ever rendered** (`ResumableClient` lacked `email_template_prepare`, fixed v0.342.2, deployed); Zoom then refused a fourth registrant call for one address in a day (HTTP 429, fixed v0.342.2: a repeat sign-up keeps its link). **Open: an attendee joining with the personal link could share their screen** (section 8 step 5), so EH11's Host Only is not in effect: not yet known whether the event host user's *Who can share?* reads Host Only (section 3 step 3) or the host in the meeting was not the event host user (no Security button was found in the Zoom app). Still to run: section 8 steps 6–10, sections 7 (Joe), 9 (Other platform, the confirmation retest) and the clean-up; (7d) **step 5a (plan § 8): items 1 and 2 built v0.344.0, not pushed**: the worker reports its switches and the Event hosting card on Feature readiness; its CRM lines read ready on the Association before deploying; **seen deployed on the Association 11-18-26 01:43** (Doug's screenshot): every line ready except **Screen sharing — all participants** for the event host user `admin@mentorsassociation.org`, which answers (7c): the Host Only change in runbook section 3 did not reach that Zoom user; item 3 (fix buttons, ruling R2) **built v0.347.0, pushed, live on the Association 11-18-26 02:05; the Zoom fix button has never been clicked** (Doug stopped to reboot before trying it) — the Zoom button needs the scope `user:update:settings:admin` on the Association's Zoom app (name from a mirror of Zoom's reference; the button names it if Zoom refuses); items 4 (tests through the real delivery wrapper) and 5 (the shorter live check) owed; **left on the Association from the 11-17/18-26 run**: the two test Zoom meetings, the three test events still shown, Doug's contact and registrations, and the overrides (Zoom meeting provisioning, Events on another platform, both defaults set to Zoom Meetings, Registration confirmation emails, and Events & Webinars as the worker's stopgap until its spec carries `EVENTS_ENABLED`); the shorter live check cleans them up; resume prompt `prompts/event-hosting-step5a-resume.md`; (7b) that skip reason names no cause: `confirm.skip_reason` should say which of the five conditions failed (the switch, Events in this process, Gmail sync, the shared mailbox, dry run), and the Zoom Meetings integration test should warn when confirmations cannot be sent; then production and the chapters on a separate page at a Sunday slot. Open points: plan § 6.

83. **The Business Evaluation build** (11-13-26; plan `prds/business-evaluation-plan.md`, rulings BE1–BE23; orchestrator `prompts/business-evaluation-build-orchestrator-v0.1.md`). Eight phases, one session each, built dark behind `BUSINESS_EVALUATION`. **Phase 1 built v0.324.0 (11-13-26); live on crm-test and production with the switch off** (both read 0.326.0 at 11:51 local, `/evaluation/…` answers 404): the switch and two settings (`evaluation_link_days`, `evaluation_retry_seconds`); the CRM plan `crm-plans/business-evaluation.json` (the `CBusinessEvaluation` entity, 18 fields, 4 links, Multiple Assigned Users and Collaborators, the two client profile fields; the applier learned `entityParams` for the entity settings) and the role script `scripts/migrate_evaluation_roles.py`, **both applied and read back on crm-test 11-13-26** (fingerprint `89d89d28b53b`; the org-wide key reads the entity, HTTP 200); the survey format and loader (`evaluation/surveys.py`) and the business profile, Finance and Marketing drafts Doug approved 11-13-26; the link store (migration 0044, `evaluation/store.py`); `scripts/evaluation_make_link.py`; the public survey page `/evaluation/{token}` with consent, save as you go, submit to the CRM under the org-wide key and the worker's retry; Business Evaluation records in the nightly assignment reconciliation. Two departures from plan § 5, approved by Doug 11-13-26: `draftReport` is not Read-only (ruling 40), and `engagement` and `clientProfile` are required by the application, not the CRM. **Live-checked 11-13-26** by Doug on a local run against crm-test: Halstead Print Works' business profile (14 answers on the client profile), Finance (17) and Marketing (15) submitted and read back; his finding that a refused submit left no easy way back to Submit was fixed the same session (choice B). **Checked on the deployed crm-test application 11-13-26** by Doug: `BUSINESS_EVALUATION` switched on at crm-test's `/setup` (an override, still on), a link made with `scripts/evaluation_make_link.py` in the web console, Copperkettle Brewing's Finance survey submitted and read back from the CRM (Submitted, consent and submit times, 17 answers, Joe Mentor assigned). DigitalOcean's console cannot copy text, so the printed link was read from a screenshot; phase 2's Send Evaluation button removes that step. **Phase 2 built v0.328.0 (11-13-26); live on crm-test and production** (`/healthz` read 14:07; production with the switch off, its Evaluations routes answer 404): the Mentor Role's grant (create, read own, edit own, stream own; **applied and read back on crm-test 11-13-26**), the Evaluations tab in Client Management, Send Evaluation (`evaluation/sending.py`, which the script now calls), the email in the shared composer from the mentor's own mailbox (`evaluation/email.py`; Doug approved the wording and chose the repository over a CRM template), Resend (answers and consent carried over, Doug's choice), Expire and Record a decline, each in the action log with old and new values. **Checked 11-13-26** by Doug on a local run against crm-test as Joe Mentor (a real non-admin) on Brightline Bakehouse: every runbook step matched, the business profile read included. **Phase 2b built v0.330.0 (11-13-26); live on crm-test and production** (pushed 11-13-26, `/healthz` read 23:13; migration 0047 ran on both; on crm-test `/evaluation/…` answers 301 to `/survey/…` and the assets serve, on production every survey address answers 404 with the switch off; **a link made before the push, Copperkettle Brewing's from phase 1, opened through the redirect on crm-test 11-13-26 23:35**, checked by Doug: its three surveys listed, Finance Submitted, the migrated rows intact): the survey engine `surveys/` (ruling BE23) — the loader, link store, saved answers, retry and public page moved out of `evaluation/` behind a purpose registry, Business Evaluation the first purpose (`evaluation/purpose.py`); the page at `/survey/{token}`, `/evaluation/{token}` answering 301 to it; migration 0047 renames the two tables and fills the new columns on every row (production's tables hold rows: tested up and down). Nothing a client, mentor or staff member sees changed. **Live-checked 11-13-26** by Doug on a local run against crm-test (Brightline Bakehouse, Finance, round 2: redirect, new address, save, close and reopen, submit; record read back Submitted). **Phase 3 built v0.332.0 (11-14-26); live on crm-test and production** (pushed 11-14-26, `/healthz` and the served `app.js` read 14:05; the analysis off on both, interval 0): the analysis — the Finance and Marketing analysis prompts and rubrics (`evaluation/prompts/`, `evaluation/rubrics/`), the report schema and template (`evaluation/report.py`), the worker pass (`evaluation/analysis.py`, behind `EVALUATION_ANALYSIS_SECONDS`, default 0, and `ANTHROPIC_API_KEY`), contact details removed before every call, Analysis Failed and Retry, the draft-ready email to the mentor from the shared mailbox (Doug's choice A), the draft on the Evaluations tab in a 90%-of-the-window dialog. **Reviewed by Doug 11-14-26** on a local run against crm-test as Joe Mentor: two rounds of sample reports on Brightline Bakehouse (`scripts/evaluation_sample_reports.py`); round 1 read as too authoritative for questionnaire answers, so the prompts were revised (areas worth looking at, questions to explore) and round 2 accepted. Doug's decision 11-14-26: ruling BE9 stands for the pilot, but prompts and rubrics are to become editable in System Settings later (plan § 7 question 6, planned at the phase 7 review). The settings help for `BUSINESS_EVALUATION` still names `/evaluation/…`, kept because a snapshot test pins what staff see; the address still works. Owed: (1) **production's and Boston's CRM change** at a Sunday slot (`business-evaluation-crm-handoff.md`, now with the Mentor Role grant); (2) **the real send, proved on production at the rollout** (Doug's choice A, 11-13-26): crm-test cannot prove it, since every mentor profile and client contact there is on `sandbox.cbmentors.org` by design. After the Sunday CRM change, switch `BUSINESS_EVALUATION` on at production's `/setup` for a short window, send one evaluation from Doug's own mentor login to a test engagement whose contact is an address Doug owns, open the link from the received email, Expire it, switch the switch off, and mark or remove the test engagement and its records. The switch stays on at crm-test meanwhile, so the training sandbox shows the Evaluations tab; (3) phases 5 to 8 (phase 5's prompt approved by Doug 11-15-26, revision 0.2; not started). **Phase 4 built v0.336.0 (11-15-26); committed, not pushed**: review and approval (`evaluation/review.py`) — every reviewer edits the reviewed report on the Evaluations tab in the shared editor, the draft beside it, read-only and never written (BE17); a save over someone else's newer one is refused, naming them; a saved change to an approved report withdraws the approval (Doug's choice, 11-14-26); no images (Doug's choice); Approve by the engagement's mentor only, a co-mentor told why with the mentor named (BE17, BE18); **Schedule review session** on each round, offered once every report with a draft is approved, an upcoming session picked or a new one made in the session editor, linked to every record of the round (`reviewSession`); every save, approval and link in the action log. **Checked 11-15-26** by Doug on a local run against crm-test, Brightline Bakehouse round 1: Joe Mentor edited, Matt Mentor (co-mentor) edited and was refused Approve, Joe approved both areas, the round refused its review session before approval, a new review session made and linked, Matt's later edit withdrew the approval; the reviewers-only marker on Points to check survived the editor and the CRM. Doug rewrote one message on review ("You changed an approved report, so it must be approved again"). Owed from phase 4: (4a) **the live check on a deployed system** with the switch on (the Association's system is now the test system, #85; its CRM lacks the Business Evaluation plan and the Mentor Role grant); (4b) a local run has no provisioning administrator, so the new session's attendee link to Matt Mentor's own Contact was refused there (the deployed applications escalate it; not phase 4's code); (3a) **switching the analysis on**: on crm-test, set `EVALUATION_ANALYSIS_SECONDS` (300) at `/setup` and confirm crm-test holds an Anthropic key scoped to a workspace (a key without one is refused, found 11-14-26); on production at the rollout with item (2), the key's spend then landing on CBM's Claude Console organisation; the draft-ready email needs `OPS_MAILBOX`, and its live send is owed with (2); (3b) **the local `.env` carries the Anthropic key Doug made on 11-14-26 for the sample runs**: delete it in the Claude Console when no longer wanted;  (4) switching `BUSINESS_EVALUATION` back off on crm-test, if it should not stay on there. **Phase 5 built v0.338.0 (11-15-26); pushed 11-15-26; checked by Doug on the Business Mentors Association's system 11-16-26**: release of the client version and action items as records (`evaluation/release.py`). Doug's choices 11-15-26, all as recommended: action items are a new `CActionItem` record type, not the CRM's Task (`crm-plans/action-item.json`, `action-item-crm-handoff.md`); the client version is a PDF made by Google Docs and filed on the engagement's Documents tab (type *Evaluation report*), with a header, the agreed action items and a closing note; one Release dialog per area picks the agreed items, each with an owner and a due date; a released report is final; the release email (`release.v1`) as shown. **Testing is on the Business Mentors Association's system, not crm-test** (Doug, 11-15-26). Owed from phase 5: (5a) ~~Doug's check~~ **done 11-16-26** (runbook https://claude.ai/artifact/B3YME4XP5uUqJHuti4tAWz rev 1.3, every step as described): the Association's CRM now holds both record types and the four grants (applied 11-15-26 by Doug with `./scripts/evaluation_bma.sh apply`, the org-wide key reads both, HTTP 200); `BUSINESS_EVALUATION` is on at the Association's `/setup`; Brightline Bakehouse round 1 made with the sample script ($0.25), Finance and Marketing approved by Joe Mentor, a review session made (Save without invite), Marketing released with three action items, the PDF on the Documents tab, the send refused as expected, an item marked Done, the released report read-only; Matt Mentor refused Release with Joe Mentor named. The runbook as written: push; `./scripts/evaluation_bma.sh apply` on the Association's CRM (the phase 1 plan, the action item plan, the role grants: none is there yet; dry run 11-15-26 fingerprints `89d89d28b53b` and, once the first is applied, `1dd0c354c974`); `BUSINESS_EVALUATION` on at the Association's `/setup`; sample drafts on Brightline Bakehouse (`6af55ab60e1274a4d`, Joe Mentor, Matt Mentor co-mentor) with `./scripts/evaluation_bma.sh samples`; approve, review session, release one area as Joe Mentor, the PDF on the Documents tab, the email opened with it attached, the action items; Release refused as Matt Mentor. Close the phase only after it. (5b) **The release email cannot be delivered on the Association** either: Joe Mentor's mailbox is on `sandbox.mentorsassociation.org`, which Google does not know, so the send is refused; the real send stays owed at the production rollout with item (2). (5c) The PDF's look is Google Docs' rendering of the HTML: unseen until (5a). (5d) The Association's CRM keeps the records until its next `sandbox.sh restore` (#81, #85). (5e) Production's and Boston's CRM: the action item plan joins the phase 1 handoff at the Sunday slot. **Phase 6's prompt approved 11-16-26 (revision 0.2) and on hold**: Doug wants a planning session on wider uses of the evaluation first (`prompts/business-evaluation-expansion-planning-prompt-v0.1.md`, written and pushed 11-16-26, not started); phase 6 waits for its plan revision. **Plan revision 0.13 (11-16-26), the wider uses**: the intake survey, the mentor match and feedback surveys added as phases 6 to 9 (rulings BE24 to BE36, approved by Doug 11-16-26, revision 0.14); the partner offering moved to phase 10 and on hold, its approved prompt superseded. **Phase 6 built v0.339.0 (11-16-26); committed, not pushed**: the intake survey (BE24 to BE27, `evaluation/intake.py`), dark behind the new switch `INTAKE_SURVEY` (needs `BUSINESS_EVALUATION`). Doug's choices at stopping point (a) 11-16-26, all as recommended: the email as drafted (`intake.v1`); the intake link's own page words and "Do you have time to provide more details?" with the area picker, a no changeable later (A); a third popup tab, *Business profile*, in Client Administration, no grid column (A); the areas read under the org-wide key after the staff member's own read of the engagement, **no CRM change** (A). Also: Assign and Reassign merge the engagement's assigned users onto its evaluation records, a first assignment emails the mentor of a draft already written; `EVALUATION_ANALYZE_UNASSIGNED` (default off) holds the analysis until a mentor is assigned. Phase 6 checked: (6a) ~~Doug's check~~ **done 11-19-26 on the Business Mentors Association's system** (runbook https://claude.ai/artifact/1TmbX63KFns7q2ywT7pKcy rev 1.1): `INTAKE_SURVEY` switched on at its `/setup`; a client intake (Dana Testbaker, 11-17-26) submitted with Doug's own address; the email received; the business profile answered, yes, Marketing picked, answered and submitted; Kitty Cat (a real non-admin) read the answers and the pick on the Business profile tab and assigned Joe Mentor; Joe Mentor saw Marketing, Submitted, on the Evaluations tab. A duplicate runbook written by a second session (https://claude.ai/artifact/KU7n9Xv3HkTjrZn4qn3qCC) was not run. Doug's finding on the tab (answers hard to tell from questions) fixed in v0.340.1, his choice B: labels, answer boxes, chips. Owed from phase 6: (6b) **the v0.340.1 look not yet seen on the Association** (checked on a local preview only). (6c) ~~the Client Assignment Role's read of the client profile~~ worked on the Association (Kitty Cat read it). (6d) The email's delivery from `info@mentorsassociation.org` still depends on #76 (7) (SPF and DKIM not confirmed). (6f) **The test engagement and its records carry Doug's own address**: remove them before the training baseline is re-captured (#87). (6g) ~~Whether `INTAKE_SURVEY` stays on at the Association~~ **stays on** (Doug, 11-19-26). (6e) Phase 7's prompt approved by Doug 11-19-26 (`prompts/business-evaluation-phase7-mentor-match-prompt-v0.1.md`, revision 0.2); built. **Phase 7 built v0.350.0 (11-19-26); committed, not pushed**: the mentor match (BE28, `evaluation/match.py`), dark behind the new switch `MENTOR_MATCH` (needs only the Anthropic key). Doug's choices at stopping point (a) 11-19-26, all as recommended: the profile lists, the three website texts and the last-assigned date sent, never an email address (A); the prompt `evaluation/match_prompts/mentor-match.v1.yaml` as drafted, a mentor at capacity suggested only when clearly best (A); a fourth popup tab, *Mentor match* (A); every run kept, table `mentor_match`, migration 0051 (A); samples on the Association plus a made-up roster of 50 (A). Owed from phase 7: (7a) ~~Doug's review of the sample matches~~ **approved as is 11-20-26** (https://claude.ai/artifact/8ya8dzpE6L1y9RmArfTCko: seven runs, $0.52; at his request each suggestion now also shows when the mentor last got a new client); (7b) ~~Doug's check on the Association as Kitty Cat~~ **done 11-20-26, "worked great"** (runbook https://claude.ai/artifact/MaDq7tQX4upQzkZjSDrkoP rev 1.2, on Lori Karbtest1's waiting engagement, assigned from the mentor popup; at Doug's request during the check, *Assign this mentor* in the popup now assigns, `770f3185`): `MENTOR_MATCH` on at its `/setup`; the Association's web component needs the Anthropic key (`ANTHROPIC_API_KEY`, a key scoped to a workspace). The samples also showed the Association's data: a mentor record "Test Mentor BMA DELETE-ME" passes the Assign list's rule, seven mentors have empty profiles, Joe Mentor carries 11 active clients; (7c) whether the prompt picks well among many similar mentors is seen only at the production rollout (the Association has 12 eligible mentors); (7d) the client's requested mentor (`CEngagement.requestedMentor`) is not sent: a candidate for version 2 of the prompt if Doug wants it. (7e) `MENTOR_MATCH` stays on at the Association unless Doug says otherwise; Lori Karbtest1's engagement is now assigned there, so the next waiting engagement is Ember Lane Florists'. **Phases 8 and 9 run as one session** (Doug's choice B, 11-20-26: all decisions first, one combined check on the Association): `prompts/business-evaluation-phase8-9-feedback-prompt-v0.1.md`, revision 0.2, approved by Doug 11-20-26, not started; the phase 8 prompt (revision 0.2, approved 11-20-26) is superseded. **Phases 8 and 9 built v0.354.0 (11-20-26); committed, not pushed**: feedback surveys (BE29 to BE33, `feedback/`, `feedback/CLAUDE.md`), dark behind the new switch `FEEDBACK_SURVEYS` plus one switch per moment (`FEEDBACK_ON_CLOSE`, `FEEDBACK_ON_SESSIONS`, `FEEDBACK_ON_EVENT`, `FEEDBACK_ON_EVALUATION`). Doug's eight decisions at stopping point (a) 11-20-26, all as recommended, plus the session count as a setting (`FEEDBACK_SESSION_COUNT`). Owed from phases 8 and 9: (8a) ~~the combined check on the Business Mentors Association's system~~ **done 11-21-26** (runbook https://claude.ai/artifact/3RsLLq4KxuMm8dcQcJ4nhw rev 1.0, every section; phases 8 and 9 closed): the CRM plan and grants applied there by Doug (`feedback-apply`, read back); the event survey sent and answered 9; the session milestone skipped for the quiet period; the closing survey sent despite it; Joe Mentor's on-demand survey answered 3 with contact me; Mentor Admin (a real non-admin) marked both flagged responses done; the evaluation moment fired; the Feedback page in Analytics. Three faults found and fixed: **v0.358.1** a shorter sweep interval waited out the hour already booked (pushed); **v0.359.1** the alert was refused whole because the team holds invented `bma.test` addresses, and retried every minute (pushed); **v0.359.2** every *Feedback Follow-up Done* action-log entry was refused (the action log cannot name a Survey Response) and an automatic survey to a training address failed instead of skipping (pushed 11-21-26). Owed from the check: (8a-1) ~~the alert email reaching doug.bower@mentorsassociation.org~~ **arrived 11-21-26** (Doug), after v0.359.1's deploy: the training addresses left out, the real member reached; (8a-2) the Association's CRM holds the check's records: two engagement sessions and the closing of Dana Testbaker's engagement, a registration on Business Association Welcome (`6b012025d6f464161`), three Survey Responses (one more record set for #87); (8a-3) whether `FEEDBACK_SURVEYS` stays on at the Association, Doug's call: `./scripts/evaluation_bma.sh feedback-apply` (the CRM plan, dry-run fingerprint `b3aff8f4964e` there 11-20-26, and the grants; nothing applied yet), the switches at `/setup`, an on-demand survey as Joe Mentor answered with a low score, a real non-admin in the Mentor Administration Team seeing the alert and marking the follow-up done, each moment once on a test record, the quiet period skipping a second automatic send, the Feedback page in Analytics; close both phases only after it. (8b) ~~Possessive wording~~ **done v0.359.3 (Doug, 11-21-26: "mentoring with {{org}}"; version 2 of each survey)**: the approved questions and emails say "{{org}}'s", which reads "Cleveland Business Mentors's" (checked on a local run 11-20-26); version 1 is unanswered, so it can still be reworded, Doug's call. (8c) Production's and Boston's CRM: `survey-response-crm-handoff.md` at the Sunday slot after the check. (8d) A mentor's composer send counts towards the quiet period when the email is made, even if never sent. (8e) The engagement-closing survey depends on `closeDate` or the record's last change; production's `closeDate` is still Read-only there (`cengagement-close-date-crm-handoff.md`), so the last change is what counts there until it is cleared. Phase 10 (the partner offering) stays on hold; its prompt is rewritten when Doug lifts the hold. **The user guide and the staff course (11-21-26)**: `business-evaluation-guide.md` and `training/evaluation-staff-course/evaluation-demo.md` (Doug's decisions: the whole journey for staff, A; documentation site, A; each trainee starts a new client, A), drafts. Owed: (9a) Doug's first run-through of the course on the Association, started 11-21-26 (the evaluation analysis interval set to 300 there for it); steps that do not match the screen get fixed in the Markdown; (9b) Doug's review of the guide, then publishing it to the documentation site (a new book and a `scripts/publish_docs.py` entry; his yes first); (9c) the course moves into the training application (#92). Found in the run-through so far and fixed: Cancel in the email window after Assign (v0.362.1).

82. **The Integrations tab of System Settings: the build is done; what is still owed** (11-13-26 to 12-02-26; plan `prds/integrations-tab-plan.md`, rulings I1–I13 and W1–W6; orchestrator `prompts/integrations-tab-build-orchestrator-v0.1.md`, all eleven phases done; what each phase built is in `CHANGELOG.md` v0.321.0 to v0.335.0, v0.336.1 to v0.339.2 and v0.365.1 to v0.366.7). **Phase 11 closed 12-02-26**: the documentation (`SYSTEM-SETTINGS-SETUP.md` § 8, `setup/CLAUDE.md`), and the live review on the Business Mentors Association's system walked to the end (runbook https://claude.ai/artifact/11KuG6XaP1nN6dvP6Gon5c, revision 3.4): every integration's setup dialog up to the limit of its keys; EspoCRM, Google Workspace (the whole delegation grant, 7 scopes), Zoom Meetings and Anthropic pass; one real Ask Claude answer on Lob's failed step ($0.08); the nightly alert's link; the nightly test of 12-02-26 06:00 New York time passed for EspoCRM, Google Workspace and Zoom Meetings. The Association's Zoom Webinars is marked not used and its webinar provisioning is off (no Webinars add-on). **Owed:** (1) ~~Switching the tab on in production~~ **done 12-02-26 by Doug** (option A, runbook section 10; read back On in production's web container 12:54; EspoCRM's first stored test there passed). Still owed from it: read the worker log or the stored runs after the first nightly (12-03-26 06:00 New York time), and expect one "could not be completed" alert for Google on 12-05-26 (Calendar, unknown by design). **Boston, 12-02-26** (Doug: Boston's Google is integrated on 12-03-26): release **v0.368.0 cut out of turn** (Doug's approval and option A, 12-02-26, including the Server Administration session's dark phase 2) and pushed 14:25; Boston and Lakeside read v0.368.0, release tag v0.368.0, at 14:32; Boston's migrations at 0057, worker alive, its three overrides unchanged, no errors in its worker log; the System Management Team created on Boston's CRM 14:34. Boston's eight event email templates seeded 14:36 (`scripts/seed_templates.sh boston --apply`, Doug's option 1; a second dry run: 8 already there), and **Boston's EspoCRM test then passed every check**; its tab stays off until after the Google setup. **Switched on 12-03-26 01:43 instead** (Doug: the Google setup is easier with the dialog; Boston told the 06:00 alert can be ignored): read first in Boston's web container — the shared mailbox and mentor provisioning are on and the service account key is not set, so the 06:00 New York nightly test of 12-03-26 fails Google once (one email to Boston's alert recipients) and recovers after the Google setup; EspoCRM's stored test passed at switch-on. What was found before switching on: Read in production's web container 12-02-26 12:25 (v0.366.10; on/off and set/not-set only, and the EspoCRM and Google tests run read-only as the nightly would, nothing stored): the nightly would test only EspoCRM (always) and Google Workspace (its features are on), and **both would fail every night**: (a) ~~EspoCRM: "Missing from the CRM: Team (System Management Team)"~~ **cleared 12-02-26 12:30**: the team was created on production (Doug's option A, #66) and production's EspoCRM test then passed; (b) Google Workspace: no delegated admin is set (neither the setting nor the stored Email Setup), and mentor provisioning is on, so the admin.directory.user and admin.directory.group lines fail; Calendar and the directory read unknown. **Cleared 12-02-26 12:41 by v0.366.12** (Doug's option A: provisioning with no delegated admin skips Google, so the test no longer asks for those scopes): production's Google test then read unknown, not failed — only Calendar, which by design is never read as a mentor; the nightly sends one alert on its third night (12-05-26) and none after. EspoCRM passed. Switch-on steps: runbook section 10, https://claude.ai/artifact/11KuG6XaP1nN6dvP6Gon5c. Everything else passes (the key, Gmail as info@, Drive "CBM Documents"). Not tested at night because no feature is on: Zoom Meetings, Zoom Webinars, Fathom, Constant Contact, Lob, Twilio and Anthropic (none has its keys in production; Ask Claude cannot run there) and YouTube (keys set). The CRM changes #80 and #84 matter to Events' Zoom Meetings only, not to the tab. The chapters (Boston, Lakeside) run the `release` branch, so the tab reaches them only with a cut release, switch off. (2) **Never run against their vendor**: the shared drive button's create path (its keep path was proved on the Association 12-02-26, v0.366.4); the Twilio sender-number and Zoom host buttons; Constant Contact's Connect return; Lob's webhook and live-key steps; Fathom, YouTube and Twilio beyond their key steps (no keys at the Association). (3) **Vendor shapes not confirmed in a reference** (each reads unknown or "not reported" when wrong, never a false ok): Zoom Webinars' `feature.webinar` and `type=past` (no system with a Webinars licence), Constant Contact's `organization_name`, Twilio's code 20008, Lob's `total_count`. (4) The chapter information form (deployment guide stage 8) still asks only the Zoom Webinars values; Zoom Meetings' are entered in the setup dialog. (5) Mentor provisioning's errors do not reach the recent-errors table. (6) ~~Cleanups~~ done v0.366.10 (12-02-26): the unused checklist constants removed; the Postgres settings test passes on a reused database. (7) The nine guide steps written from vendors' public pages (5.13–5.17, 10.6, 11.19–11.21) are still marked `not-yet-tried`.

81. **The Association's system holds the training data; what is owed** (11-12-26, Association ruling 77; plan `prds/chapter-network/deployment-guide/association-training-data-plan.md`). **Update 11-17-26 02:20:** the invented addresses and sign-ins moved to `bma.test` (Association ruling 79; see #87), and the baseline re-capture with the clean-up before it is tracked in #87, so parts (5), (8) and (10) below are carried there. Parts (4)'s crm-test half is moot since crm-test stopped being the test system (#85), unless it is still used for training. Loaded 11-12-26 between 01:03 and 01:25 with v0.319.0's guard on (Sandbox address domain `sandbox.mentorsassociation.org` at `/setup`) — **moved to `bma.test` on 11-17-26** (Association ruling 79; the re-capture owed is #87): every scripted record type now matches crm-test exactly (26 mentor profiles, 34 companies, 61 contacts, 18 client profiles and engagements, 85 sessions, 8 partners, 6 funders, 3 threads with 12 messages, 5 contributions, 5 events, 3 registrations, 17 leads, 6 campaigns, 10 touches), plus the stage 11 test records; the six demo links, five lead codes and the import template made through Operations. Owed: (1) ~~The twelve training passwords~~ — set by Doug 11-12-26. (2) **The sign-in checks** on https://apps.businessmentorsassociation.org as Joe Mentor (six clients with sessions; Brightline Bakehouse's thread), Kitty Cat, Mentor Admin, Partner Manager, Sally Sponsor and Mark Marketing — they need (1). (3) **Marketing Management is off on the Association** (`CAMPAIGNS_ENABLED`), so its screens cannot be shown in training until it is switched on; the leads and campaigns are in the CRM. (4) **Neither system has event presenters:** the applications' role reads presenters but may not create them, so the enrichment script's presenter step is refused; until v0.319.0's fix (`a6461452`) that refusal also stopped the rest of the run, which is why **crm-test's baseline lacks its event sponsor and partner links and topics** (corrected 11-12-26 10:53: the five engagement notes and three referral credits are written on every run, so a dry run always lists them; they were not missing). Rerun 11-12-26 10:52 on crm-test: links and topics written, presenters refused again; **tonight's reset removes them until the baseline is recaptured** in the same sitting as a rerun (`SANDBOX-RESET.md`). Not recaptured 11-12-26: crm-test then held the events session's test event *AI for Small Business* (item 80), which a recapture would make permanent. Also decide whether presenters are added in Event Administration or the seeder makes them as the administrator. (5) **The Association's nightly restore is not armed** (ruling 15). **Since 11-12-26 11:15 its CRM half runs on demand**: the script accepts the Association, is installed on its server, and a baseline holds the training data and the twelve passwords (Doug, for a day of testing; `~/.config/cbm-bma/sandbox.sh restore` returns to it). Still owed: the cron entry, the application half's guard and switch, and a recapture once stage 17 is done — a restore meanwhile wipes any real stage 14–17 work done after 11-12-26 11:15; `SANDBOX-RESET.md` § *A second training system*. (6) Guide step 14.2's four unchecked labels stay unchecked: the sign-ins were made through the API (`scripts/sandbox/training_logins.py`). (7) Boston: run `scripts/migrate_api_role_newer_entities.py` dry, with Boston's credential file (item 76, part 5). (8) `purge_crm_records.py` still refuses the Association, so there is no scripted undo of the load. (9) The containment check fails until stage 17 removes the stage 11 test mentor, whose address is `doug.bower@mentorsassociation.org`. (10) **Doug tested on the Association's system 11-12-26 ("it all seems to work"); not yet restored** — `~/.config/cbm-bma/sandbox.sh restore` returns the CRM to the 11-12-26 16:15 UTC baseline; System Settings, CRM settings, roles and templates are not restored by it. (11) **Zoom and Constant Contact settings on the Association's System Settings**, started by Doug 11-12-26 evening, not confirmed: Zoom webinar provisioning stays off until the Webinars add-on (no webinar scopes); Constant Contact's client secret, the connect on Feature readiness → Mailing list sync, and the Operations dry run before Mailing list sync is switched on (`MAILING-SETUP.md` §§ 2–4; a runbook page with the Association's values was offered, not made). Note: Doug chose 11-10-26 not to keep the Zoom answers outside `bma-values.yaml`; entering them at `/setup` makes that second copy.

80. **An event hosted by someone else cannot be shown** (found 11-12-26 on crm-test: "AI for Small Business", Public, Hybrid, no Join URL, hidden by ruling D3-1). A partner may host an event CBM promotes, on a platform we cannot create in our Zoom. **Ruled 11-12-26 (Doug, D3-3, `prds/events/CBM_Events_Finalization_Plan.md` D3):** an explicit "Hosted on" choice on the event (our Zoom / someone else's link), backed by a new `CEvent` field; chosen "someone else's link", staff type the Join URL on a Public event, Zoom provisioning stands down, and the event shows once the link is filled. Accepted cost: attendance may not be captured. **Ruled 11-12-26 (D3-4, for now):** Register goes straight to the host's link; no registration is taken. Details approved 11-12-26: field `CEvent.hostedBy` (CBM Zoom / Outside host, empty reads as CBM Zoom), shown on Public Virtual or Hybrid events; the Join URL box opens as "Host's link", `https://` required; Zoom provisioning never touches an Outside host event; switching to Outside host is refused while people are registered, else our webinar is cancelled and the host's link kept; Register reads "Register with the host" and opens the link. **CRM field built on crm-test 11-12-26 01:05** (`cevent-hostedby-crm-handoff.md`, plan fingerprint `6eb4fc2d5940`, org key reads it). **Built v0.320.0** (11-12-26, 3,610 tests pass), pushed 11-12-26, deploys started 15:52 UTC. Owed: the live check, now on the Association's system as part of #84's live check (11-17-26; the test system moved, #85, and the field is on the Association's CRM); production and Boston CRM at a Sunday slot.

79. **Production's deploy of v0.318.2 failed once: the database had no free connection slots** (11-12-26 02:56 UTC, deployment `02c4d18f`). The build passed; the new web container's `/healthz` answered 503 for 90 seconds with *remaining connection slots are reserved for roles with the SUPERUSER attribute*, and DigitalOcean rolled back to v0.318.0. The running app stayed healthy. A manual redeploy (`86d32a92`, 22:38 local) succeeded. The only failure in the last 40 production deploys. Unknown: whether the limit was hit only by the deploy overlap (old web + old worker + new web), or because connection use has grown. **Read 11-11-26:** production's database is its own cluster (`c75b80f4`, Postgres 17, `db-s-1vcpu-1gb`, one node, used only by `cbm-db-prod`). DigitalOcean's published limit for that size is 25 connections with 3 reserved, so 22 for the application (from DigitalOcean's table, not read from the server). The application builds **12 separate connection pools per process** (one engine per store: submissions, settings, comms, campaigns, docs, analytics, enrichment, integrity, website, mailing, app config, setup jobs), each with SQLAlchemy's default of 5 kept plus 10 overflow, and the web and the worker each hold their own. A pool keeps a connection open once it has used one, so the two running processes can sit near the limit at rest, leaving a starting container nothing. Inferred, not measured: `pg_stat_activity` was not read. The count grows with every new store. **Ruled 11-11-26 (Doug): one shared pool per process. Built v0.318.4**, live on crm-test and production 11-11-26 23:17 local. Production's deploy went through first time; both `/healthz` read database ok, the boot settings read loaded its 21 overrides, and neither web nor worker log shows a database error. The worker's first pass after the restart ran about six minutes (email sync, receipt sweep, Drive and assignment reconciliation), so its heartbeat read stale until 23:22 and then 10 seconds; a web-side stale-worker alert in that window is expected: every store borrows one engine per database and event loop (`core/store.shared_engine`), 5 kept plus 5 overflow, so a process holds at most 10 and usually far fewer; closed by the lifespan, the worker's exit and the end of the boot settings read. Measured locally on Postgres 17 (web plus worker, 20 page loads, 3 submissions, a minute of worker passes): 4 connections with v0.318.3, 2 with v0.318.4; the 71 real-database tests pass. Owed: on crm-test soak a day and read the web and worker logs for database errors; then production's deploy; then read production's connection count in the DigitalOcean control panel (Databases, the cluster, Insights, Connections) at rest and during a deploy.

76. **What the Business Mentors Association's CRM build found** (11-09-26 22:27, guide stage 9, deploy run DEP-005). (1) **The applier does not create the System Management Team** (Doug's ruling Q5.5, 11-06-26, #66), because `scripts/rehearsal/apply_api_half.py` builds teams from the 31 August capture of crm-test; the checking tool now requires the team. Created by hand on the Association's CRM (Doug, option A). Owed, under this repository's process: the applier creates it, so the next chapter does not hit the gap. (2) **The Association's CRM runs the unpinned `espocrm/espocrm:fpm` tag** (EspoCRM 10.0.12), which upgrades EspoCRM whenever the container restarts; Cleveland, Boston and Lakeside are pinned. **Pinned 11-09-26 22:42** to `espocrm/espocrm:10.0.12-fpm` (the same image digest, so no upgrade) by Doug with `~/.config/cbm-bma/pin-crm-version.sh`; the old file is `/var/www/espocrm/docker-compose.yml.pre-pin` on the server. (3) **CRMBuilder's first create_droplet failed** with HTTP 422 for the key it had just uploaded; Try again succeeded. For a CRMBuilder session, under its own process. (4) `scripts/rehearsal/api-half-result.json`, the applier's result file, is not ignored by git; never commit it. (5) **The applications' CRM key cannot read lead records** (11-09-26 23:59): the worker logs `list CProspect failed: HTTP 403` every pass, because the API role captured on 31 August predates `CProspect`. Owed: the standard's API role reads `CProspect`, applied to the Association's CRM and checked on Boston's. **Done for the Association 11-12-26** with `scripts/migrate_api_role_newer_entities.py` (six record types from crm-test's role, read back); Boston owed (#81). (6) **The Association's CRM has no outgoing mail server**, so every password-reset email fails ("could not be sent — please contact a BMA administrator"); the CRM's own notifications fail the same way. **Set up 11-10-26 01:10 the way Cleveland's production CRM is** (read from it that night, no passwords): no global SMTP; a Group Email Account "Business Mentors Association", `info@mentorsassociation.org`, which the CRM marks as the system account, sending through `smtp.gmail.com`, port 465, SSL, LOGIN as `info@` with a Google app password (vault item *CRM outgoing mail app password (info@)*; `info@` was given a password and 2-Step Verification for it); and the setting letting users send through it switched on, as Cleveland's is. **Still not sending: the Association's new DigitalOcean account blocks outgoing ports 465 and 587** (tested from the server). DigitalOcean ticket #12995782 asks to lift it. When lifted: check the ports, run the CRM's test send, and retry a password reset. **Still blocked 12-03-26 23:39**: the CRM's log reads *Connection could not be established with host ssl://smtp.gmail.com:465 … (Connection timed out)* on User Administration's *Email a password-change link* (stop 3, step 1.9). Doug chose A: stop 3 carries on without mail; when the ports open, press *Email a password-change link* and *Email a new password* once each on the stop 2 test account and confirm the CRM sends them. A guide step is owed at stage 9 for every chapter: the CRM's group email account, and the SMTP unblock request on a new DigitalOcean account. (7) **Step 11.15 not confirmed**: a reply sent from Submission Admin as `info@mentorsassociation.org` to `dwb80@case.edu` (Gmail message `1a1c3cb26562dbc8`) had not arrived ten minutes later, spam included. Check it arrived; if not, check the domain's SPF and DKIM.

75. **A chapter cannot say "no documentation site yet"** (found 11-09-26, guide step 6.7, for the Business Mentors Association). The step tells a chapter to write `none yet` under `web.docs_site_url`, but the chapter information form has no question for it, and `scripts/rehearsal/render_spec.py` leaves `DOCS_SITE_URL` out of the deployment when the value is empty. The application's default is then `https://docs.clevelandbusinessmentors.org`, so the portal's Documentation link sends the chapter's staff to Cleveland's site, the very thing the step warns against. Owed, as a code change through this repository's own process: a form question, and an explicit empty `DOCS_SITE_URL` for "none yet" (the portal already hides the link when the setting is empty). Until then, set `DOCS_SITE_URL` to empty at `/setup` on the chapter's deployment. Done for the Business Mentors Association 11-09-26 23:46 (the key at `/setup` is `docs_site_url`).

74. **The chapter information form still asks four colour questions that nothing needs** (found 11-09-26). Since Association ruling 34 and the website plan's answer of 11-07-26, a chapter's colours are entered in the Website group of System Settings at stage 13, and `CHAPTER_TOKENS_URL` is only an override. Guide step 8.3 (stage 8, version 0.18) now tells chapters to leave `web.colour_primary`, `web.colour_button`, `web.colour_button_hover`, `web.colour_text` and `web.chapter_tokens_url` empty. Still owed, as a code change through this repository's own process: remove the four questions from `stage-08.yaml`, the colour-file writer (`COLOUR_TOKENS` and `tokens_css` in `scripts/chapter_form/to_values.py`) and the test that checks Boston's colour file; or keep them as the override path, deliberately. Until then the questions are harmless: left empty, no colour file is written.

73. **The Business Mentors Association set up as a chapter: what is owed after stages 3 to 5** *Deferred by Doug 11-08-26: not a priority while these are test systems.*
    (11-08-26, `prds/chapter-network/deployment-guide/association-setup-plan.md` § 7). Stages 3 to 5
    are done for the Association; stages 1 and 2 wait on its legal formation. Owed: (1) a second
    owner (ruling 18), then a second Google Super Admin and membership of admin@, Cloudflare,
    Proton Pass and the other accounts; (2) two-step sign-in on doug.bower@, info@, DigitalOcean,
    Zoom, Stripe and Cloudways, then compulsory two-step sign-in for the Workspace; (3) GoDaddy
    auto-renew on both domains (they expire 11-07-27) and GoDaddy two-step sign-in; (4) Constant
    Contact Lite before its trial ends; (5) Stripe's email moved to admin@; (6) DMARC from p=none
    to p=quarantine on or after 12-06-26; (7) the admin@ group's spam handling; (8) the Zoom
    Webinars add-on and its scopes, when webinars are tested (credentials checked read-only
    11-10-26, token and host fine; when the add-on is bought, add the webinar scopes of guide step
    5.5, answer Zoom webinars yes on the form and give the three Zoom answers there); (9) guide step 2.7: where Proton's
    organization members are managed was not found. Next: stage 6, the website, after its plan.
    **Update 11-08-26 14:19:** stage 8 done (`chapters/bma-values.yaml`). Stage 9 blocked: CRMBuilder's
    deploy wizard would save the Association's tokens on application ENG-002, replacing
    Cleveland's credential; Doug chose to fix CRMBuilder first —
    `prompts/crmbuilder-deployment-credentials-kickoff.md`. The website (stage 6) waits on
    Cloudways' activation check. Guide owed: stage 8's colour questions, step 5.8's
    CRMBuilder screens.
    **Update 11-09-26 17:44:** the CRMBuilder gap that blocked the Association's first deploy
    run is closed by PI-600 (accepted 11-09-26): a chapter is a client holding a deployment
    grant on ENG-002, and its tokens belong to its own deployment, entered inside the wizard.
    PI-602 (no fallback to the application's tokens) is in review, not rolled out, so guide
    step 9.3 has the operator check the DigitalOcean line by hand. Guide steps 5.8, 9.3 and
    stage 9's Before you start were rewritten for the new wizard (stage 5 and stage 9 version
    0.17; methods file 9 version 0.5). Still owed for the Association: the SSH key
    crm-SHORT-LABEL in its DigitalOcean account (step 9.2; it had none on 11-09-26), then the
    first deploy run (step 9.3). **Both done 11-09-26 22:27**: key crm-bma added, deploy run
    DEP-005 finished; stage 9's findings are item 76.

72. **The chapter website: what is owed outside this repository, and before
    production** (2026-11-07, `prds/chapter-website-plan.md`). (1) **Before
    `FORM_FRAMING` is switched on in production**, Cleveland's website must
    be in `WEBSITE_ORIGINS`: it frames three production forms today
    (`/contact/` the information request form, `/request-mentor/` and
    `/qr-code-marketing/` the client intake form, all at
    `cbm-client-intake-prod-a9li7.ondigitalocean.app`). Without it those pages
    go blank. (2) ~~The chapter connector needs `link=` and `embed=1`~~ — done in the
    prototype's connector 0.2.1, 11-07-26.
    (3) **Event registration is not framed yet**: the events key page sends a
    visitor to the applications' own `/webinars/` page (ruling 42 asks for a
    frame). (4) **crm-test's settings carry the review switches**
    (`WEBSITE_API`, `FORM_FRAMING`, three `WEBSITE_PAGE_*`,
    `WEBSITE_ORIGINS=https://chapter-demo.mentorsassociation.org,http://localhost:8080`
    since 11-09-26, plus `NEWSLETTER_FORM`); remove the local address once
    the test website is live, and switch the local prototype back to its
    stand-in (it still reads crm-test, through a settings file outside its
    repository).
    (5) **Found 11-08-26 by a clean install of connector 0.2.2 against crm-test and a WCAG
    2.2 AA scan (axe-core)** — the applications' side, for the website session:
    a mentor with no photo gets a large empty grey box on the directory card and the
    profile (the `cmw-` mentor markup needs a fallback, such as initials); the forms'
    later step labels are #D1D5DB on white, 1.47:1 (needs 4.5:1); muted text in the
    forms, the mentor cards and the events empty state uses #7A7A7A, 4.29:1 on white and
    3.67:1 on the card background. The grey is crm-test's accent-4 Website colour, so
    the Website group should also warn when a chosen colour fails contrast (ruling 64).
    (5) **The CRM change `crm-plans/chapter-website.json`**
    (`chapter-website-crm-handoff.md`) is applied on crm-test only;
    production and Boston are owed.
    (6) **Found 11-09-26 by Stop 6 on `chapter-demo.mentorsassociation.org`**
    — the website's side: the site has no newsletter signup anywhere, though
    Association ruling 47 puts one on every page. The newsletter form itself
    works (Stop 5, crm-test). Adding it to the template is the website
    add-on's work, in the Association's hands.
    (7) ~~The client intake form's Review & Submit step does not list the
    chosen mentor~~ — fixed in v0.317.2, 11-09-26.
    (8) **11-10-26 01:57: the test website now reads the Association's own CRM.** Release v0.317.2
    was cut out of turn (Doug's choice, 11-10-26) so the Association's application had the
    website features; Boston's production application took it too and came up healthy.
    On the Association's application, System Settings now holds `website_origins` and
    `organization_website_url` = `https://chapter-demo.mentorsassociation.org`, with
    `website_api`, the three key pages, `form_framing` and `newsletter_form` on. The
    connector points at `https://apps.businessmentorsassociation.org` (connected), and the
    Cloudways cache was purged. Find a Mentor shows its empty state until a mentor is
    published. The logo and header graphic are not uploaded yet (step 6.6). crm-test's
    `WEBSITE_ORIGINS` still names the test website; remove it when crm-test no longer
    needs to serve it.

71. **Training on the CRM's own screens, and the block revisited**
    (2026-11-05, Doug's ruling Q6.1). Ten-odd staff work in the CRM's own
    screens (`scripts/crm_direct_use_report.sh`, production, 11-04-26).
    No block for now: train them to use the applications; the integrity
    digest's direct-use report (plan § 4.2) shows whether it worked.
    Revisit a block only if direct edits continue.

70. **No path to change a mentor's CBM email once they have a login**
    (2026-11-05, Doug's ruling Q4). The field locks with a login. A
    surname change needs an administrator to change the login, the Google
    mailbox and the field together, outside the application. Not designed.

69. **Two jobs only the CRM's own screens can do** (2026-11-05, found by
    the direct-use report). (1) **Reports**: Sharon Rose builds reports in
    the CRM's report builder; Analytics does not replace it. (2) **Email
    templates**: Andrew Ciszczon writes them in the CRM; the applications
    use templates but cannot edit them. Ordinary requests, not designed.

68. **Staff notes on mentors, and the page-space work** (2026-11-03,
    Doug's rulings 8b and 8c). Mentor Assignment Preferences, Mentor
    Status-Admin and Mentor Discussion in a preview panel on Mentor
    Administration's roster and Client Administration's Available Mentors
    chooser; Mentor Administration's 1,480-pixel page cap removed with a
    guard test; a page-by-page space review. Kickoff:
    `prompts/mentor-staff-notes-prompt-v0.1.md`. Not started.

66. **One login on two mentor profiles — David Weissman's record, and
    hardening** (2026-11-02, production). On 10-16-26 15:18 (CRM time) a
    staff member replaced David Weissman's login with Doug Bower's under
    Assigned Users on David's mentor profile (`6a62ca9f5188b9656`),
    almost certainly in the CRM's own interface; its CBM email reads
    `Doug.Bower@cbmentors.org`. The nightly repair then copied Doug's
    login onto David's Contact (10-17-26 04:05). David's own login is
    linked to no profile, so he sees no clients. Owed: (1) ~~the data
    repair~~ — **done 11-12-26 22:52 UTC** at Doug's request (plan § 6,
    through the CRM's own session as admin@cbmentors.org, never Mentor
    Administration): the profile's Assigned Users is David's login only,
    and Doug's login is off David's Contact; read back in the database.
    sharon.rose had already set the CBM email field to
    `david.weissman@cbmentors.org` at 19:08 UTC the same day. David has no
    engagements, so nothing else carried Doug's login. **Closed 11-12-26
    by Doug**; (2) ~~the design session~~
    — **done 11-05-26**: plan `prds/mentor-login-integrity-plan.md`, build
    kickoff `prompts/mentor-login-integrity-build-prompt-v0.2.md` (steps 0–3), CRM
    handoffs `crm-history-settings-crm-handoff.md`,
    `mentor-tracked-fields-crm-handoff.md`,
    `system-management-team-crm-handoff.md`,
    `personal-admin-logins-crm-handoff.md`; (3) the build, six steps
    (plan § 5), and the read-only checks C1–C8 (plan § 7) — **checks done
    11-05-26**, results in plan § 7; (4) **before step 6**: the "System
    Management Team" name beside production's existing System
    Administration Team — **ruled 11-06-26 (Q5.5, option 1): a new team**;
    created on crm-test 11-06-26 and **on production 12-02-26** (Boston
    owed; `system-management-team-crm-handoff.md`); (5) **step 0 done 11-05-26** —
    the three CRM scripts built; history settings and the nine tracked
    fields **applied on crm-test**; production and Boston owed after the
    next-day sign-in log check and a non-administrator stream check;
    (6) **step 1 built 11-05-26 (v0.304.0)**, pushed and live — no
    flag; check on crm-test as a real non-administrator on
    the Mentor Administration Team that a save, a teams change and a
    document upload each leave a `CActionLog` row and a value-free note.
    (7) **step 2 built 11-05-26 (v0.305.0)**, pushed and live — two
    switches, both off: `LOGIN_REPAIR_GUARDS` (safe for production at
    once) and `MANAGER_PROFILE_STRICT` (its message says "staff have been
    told", true only once `INTEGRITY_DIGEST` is on — enable after it).
    (8) **step 3 built 11-05-26 (v0.306.0)**, **pushed 11-05-26, live on
    crm-test and production** — `CBM_EMAIL_LOCK`, off. (9) **step 4
    built 11-05-26, pushed, live on both deployments**, each release reviewed:
    v0.307.0 (4a, `LOGIN_INTEGRITY_CHECK`, migration 0041), v0.308.0
    (4b, `INTEGRITY_DIGEST` and `INTEGRITY_DIGEST_TO`), v0.309.0 (4c's
    condition 7, `INTEGRITY_SIGNIN_ALERT`); all off. Owed after the
    push, per instance: run `.venv/bin/python scripts/integrity_report.py --live`
    in the container and read the backlog (condition 6 may report stamps
    the application puts on a mentor's Contact on purpose — judge that
    before calling them faults); switch on `LOGIN_INTEGRITY_CHECK`; read
    the next morning's log line and `scripts/integrity_report.py`; only
    then `INTEGRITY_DIGEST`, reviewed on crm-test as a real
    non-administrator on the Mentor Administration Team (the list, the
    badge, Acknowledge, a digest link); then `MANAGER_PROFILE_STRICT`
    and `INTEGRITY_SIGNIN_ALERT`. (10) **C2 ruled 11-05-26 by Doug: the
    direct-use and shared-account reports run on the web component** —
    built as v0.310.0 (`INTEGRITY_CRM_USE_REPORT`, off) — **live since 11-06-26 01:05**. **Measured 11-06-26 01:11
    on production** (`scripts/c2_reads.sh`): every sign-in log read
    timed out at 20 seconds, even a one-day count, and one page of
    Action History took 19 seconds, the next timing out. **Do not switch
    `INTEGRITY_CRM_USE_REPORT` on in production** until step 0's
    production half stops the key-based account's sign-in rows and the
    old rows are gone; it would fail safely (one retry, nothing
    recorded) but uselessly. **Production's backlog, the same run:** 39
    mentor profiles, 4 faults, all David Weissman's known case (conditions
    1, 3, 5 and 6) — nothing else; condition 6 showed no stamp noise. **`LOGIN_INTEGRITY_CHECK` switched ON on crm-test and
    production 11-06-26 ~01:20 Eastern** (System Settings); both workers
    logged it, first run 12:00 UTC 11-06-26. ~~Read
    `scripts/integrity_report.py` on production~~ — **done and closed
    11-12-26 20:18**, after the repair: `--live` finds no login faults
    (39 profiles, 41 logins, 39 mentor contacts); the 4 stored faults
    (conditions 1, 3, 5, 6, all David Weissman's case) close at the next
    daily run, 11-13-26 12:00 UTC. Owed: `INTEGRITY_DIGEST` on crm-test
    for the non-administrator review. (11) **Ruling Q5.4, 11-06-26 (option A):** step 5 records old and new values in every History-tab application. (12) **Steps 5 and 6 built 11-06-26, pushed and live on crm-test and production 11-06-26 16:15** — v0.311.0 (5a, Mentor Administration's History tab, `RECORD_HISTORY_TAB`), v0.312.0 (5b, the other four applications and Q5.4's values), v0.313.0 (6, the activity page, `ACTIVITY_PAGE`, gate `SYSTEM_MANAGEMENT_ALLOWED_TEAMS`), each reviewed and fixed (v0.312.1, v0.313.1, v0.313.2); all switches off. Owed, in order: **item 4 ruled 11-06-26 (Q5.5, option 1: a new System Management Team)** — **created on crm-test 11-06-26 16:10** (no roles; Douglas Bower added 11-07-26, Doug's choice); **`ACTIVITY_PAGE` switched on for crm-test 11-07-26** (System Settings, as crm.config) — review runbook https://claude.ai/artifact/Vpwq63VQHtLK9EaxtNkXcU, result owed; production and Boston owed after the crm-test review, members as Doug names them; `RECORD_HISTORY_TAB` on crm-test, reviewed as a real non-administrator in each team (Mentor Administration, Client Administration, Partner Management, Sponsor Management, Marketing Admin) — the stream read as a non-administrator is unchecked; `ACTIVITY_PAGE` on crm-test, reviewed as a team member; `scripts/note_reads.sh` on production — **done 11-07-26: fast** (7 days 0.13 s / 15 notes; 30 days 0.27 s / 138; the page allows 12 s), so the activity page can show the CRM's own changes in production. All 138 notes of those 30 days are the application's own account: production tracks none of the nine fields yet (C3), so people's edits in the CRM's screens show only after `mentor-tracked-fields-crm-handoff.md` reaches production. Questions for Doug: should Client Management's Details save (a mentor's own edits) be recorded too; Company and Contact edits made from a partner's Details tab are recorded on the company or contact, which have no History tab; Q5.4's values are not yet recorded by presenter edits, contributions, grants and deliverables, co-manager changes and the close-date stamp.

65. **The email composer's new-contact row — three smaller faults**
    (2026-10-31, found on the #63 live pass). (1) ~~The row's Company
    search list holds only the first 50 companies alphabetically~~ —
    **fixed in v0.302.2** (every company the user can read, paged at 200
    up to 1,000, as the Add a partner dialog does) — **verified on
    production 11-01-26** (Doug's check completed; the log shows the list
    loaded at 19:34 UTC in one read). (2) ~~A list
    that opens near the bottom of the New email dialog is cut off by the
    dialog's edge until the dialog is scrolled
    (`~/Pictures/Capture_2026-10-31_10-55-48.png`)~~ — **fixed in
    v0.302.4**: it opens upward when there is no room below (Doug's ruling
    11-01-26, option A), in the composer and the Add a partner dialog;
    checked in the preview only. (3) On crm-test a
    training account's send fails as *Request failed (504)*: its
    `@sandbox.cbmentors.org` mailbox cannot send (Gmail `invalid_grant`),
    which is the sandbox's design, but the message says nothing useful.
    None blocks work; each wants a small change of its own.

61. **Partner and funder associations — production, Boston, the report**
    (2026-10-28). Built as v0.295.0 (`prds/partner-association-plan.md`).
    (1) ~~the live pass on crm-test~~ **passed 10-28-26** (backfill applied
    there; two faults fixed in v0.295.1, pushed 10-28-26). Owed: (2) the CRM change on production —
    **done 10-30-26 with its backfill (step page part B)** — and on Boston,
    **done 10-30-26 on Boston too, after its outreach CRM change
    (Doug's option A: Boston to production's level, step page
    https://claude.ai/artifact/V9aNhNDzDM8e6FqkHU6BKv); Boston's backfill
    after its next release** — **that release is done: Boston runs v0.302.4
    since 11-01-26 22:40**, so the backfill job is now on Boston. Boston
    held no partner or funder records on 10-30-26 (not re-checked), so the
    job runs at Boston's System Settings page once it has some
    (`partner-association-crm-handoff.md` § 0); (3) the Operations job's
    backfill run on Boston after its change (production done 10-30-26); (4) **the partner's
    attendance report** — **built as v0.301.0
    (`prds/partner-attendance-report-plan.md`) and live-passed on crm-test
    10-30-26 — done**; — Doug's decision 3: companies that had someone
    attend, the attendees optional, never someone who did not attend — not
    yet designed or built.

59. **The postcard landing page misreads a printed address whose first line
    is not the street, and saves the misreading** (found in the D1 live
    pass, 10-25-26). `campaigns/service.parse_address_text` takes line 1 as
    the street and line 2 as the city. The sandbox's demo touches print
    the business name first, so Tremont Coffee Roasters' page showed street
    "Tremont Coffee Roasters" and city "2368 W 11th St", and the response —
    though nothing was edited — wrote those boxes onto the lead as a
    correction (state and ZIP emptied). Cards the application prints
    (`postcard.address_text`) start with the street, but a street with a
    second line (a suite) shifts the same way. Fix owed: find the
    "City, ST ZIP" line instead of counting lines, and write a correction
    only for a box the person changed. crm-test's nightly reset restores
    the lead. Not fixed on 10-25-26 because another session had uncommitted
    edits in `campaigns/service.py`.

58. **Lead enrichment — production, Boston and the real-model test owed**
    (2026-10-25, moved here from the root `CLAUDE.md` status window).
    Phase 1, the fit score (v0.269.0, `ENRICHMENT_FREE_PASS` /
    `ENRICHMENT_WEB_CHECKS`, live-passed on crm-test 10-21-26) and phase 2,
    the AI research pass (v0.274.0, `ENRICHMENT_AI`, findings as
    `CEnrichmentFinding`, crm-test applied 10-22-26) are pushed and dark.
    Owed: phase 2's staff test on crm-test finished and recorded — the real
    model DID run on 10-22-26 (Doug on crm-test: the Great Lakes Brewing
    Company lead, which found the `www.` duplicate fixed in v0.277.1 — still
    owed: press Accept on that lead's website finding on crm-test; it should
    turn Accepted and leave the website unchanged), but
    which sections of the step page
    https://claude.ai/artifact/JePeP4H6XSGY4PnXsUVKgV were completed is not
    recorded (corrected 10-26-26 11:56); both phases' CRM fields on production at a Sunday slot and on
    Boston with its release; the list button when lists go on. Campaign
    lists L2 (v0.271.0, live-passed 10-21-26) likewise owes production and
    Boston with the arc's slot and the close-date Read-only finding (#51).

57. **Marketing Management redesign — nine Drafts owed, then the build**
    (2026-10-23). **PRODUCTION LIVE 11-03-26** (Doug lifted the 10-20-26
    deferral 11-01-26 and chose option A: only what passed on crm-test).
    Runbook https://claude.ai/artifact/3U6qsmKJ7RjtPFBafNgmNy rev 1.3, all
    parts done 11-03-26 and part F passed as a non-administrator Marketing
    Admin Team member. Applied on production's CRM: the lead model, touch
    positions, lead labels and layouts, the value move (0 leads, nothing to
    move), funders, industry, funder status, the writable close date, lead
    code, the redesign, touch opens, the fit score, the role script (rulings
    54, 69, 77, 78, 127 and the redesign's two reads), the action-history
    types (campaigns, leads, touches, events, registrations) and ruling 34's
    relabel (11 companies; Cleveland Business Mentors retyped Other and
    Cleveland Public Library Partner by hand first, Doug option 2).
    Switched ON at /setup: Marketing Management, calls, lists, list screens,
    lists only, the ladder, import templates, lead fit scores and web checks,
    service area `OH:Cuyahoga|OH:Lake`. **Personal outreach to leads ON
    since 11-04-26** (M5 live-passed, ruling 133; read back 12:39: the
    override `true` and the chapter postal address "Cleveland Business
    Mentors 1 Public Square Cleveland, OH 44113"). Still OFF on production: Campaign
    texts, the postcard landing page
    (#59), the AI research, everything Constant Contact. Still owed: the
    roles standard updated for these grants; the § 6 removals of the old
    options (**ruled 12-04-26, ruling 135: remove, after a zero count per
    CRM; the handoff is owed**); the close-date backfill (**ruled 12-04-26, ruling 136: from the CRM's
    status-change notes; `scripts/backfill_close_dates.py` built
    12-04-26, v0.389.1; **applied on production 12-04-26 18:31**: 15
    engagements dated 08-20-26 to 11-03-26, all read back, a second dry
    run reads 0; crm-test had nothing to write (2 seeded, no note);
    Boston with its release**); Boston. Doug ruled the whole redesign 10-22/23-26 (rulings
    79–116, `prds/prospect-marketing/rulings.md` v1.47). The build is
    `prds/prospect-marketing/build-plan.md` § 7e: ten steps (M1 one page
    with six tabs; M2 the qualification ladder and Leads tab; M3 Review as
    a research queue; M4 the import tool; M5 personal outreach; M6 lists;
    M7 Constant Contact per list; M8 lists-only campaigns and the campaign
    page; M9 the send report and Recipients; M10 Promote this event and
    Calls). The nine Drafts in § 7e.12 ruled 10-23-26 (rulings 117–125).
    M1 built (v0.279.0/.1) and live-passed on crm-test 10-24-26 14:46. The
    one CRM handoff (`marketing-redesign-crm-handoff.md`, plan fingerprint
    `6bb03652454a`) written 10-24-26 and **applied on crm-test 10-25-26**
    by Doug; its § 5 proof passed 02:12 (shape, org-wide key write-and-
    clear, role read-back, conformance unchanged). **M2 built as v0.284.0
    (10-25-26)**: the ladder (`campaigns/ladder.py`), the Leads tab's
    counts, columns and *Assign to*, the lead's page at
    `/campaigns/lead/{id}`, *New code* on the lead's and the Contact's
    pages (ruling 126); dark behind `LEAD_LADDER`. **Live-passed on
    crm-test 10-25-26 12:00** by Doug (23 steps, step page
    https://claude.ai/artifact/EE5rBgsV4LxeiNTWqx4BVN); the double save on
    Enter found at step 14 is fixed in v0.284.1. `LEAD_LADDER` is on at
    crm-test's /setup; step 21's Convert re-run and read back 12:08 (all
    23 steps hold). **M3 built as v0.285.0 (10-25-26)**: Review as the
    research queue — *Judge Unqualified leads* and *Find contacts for
    Identified leads*, the contacts row's write with `seenLevel`, AI
    research on every row filling the boxes from the lead's findings,
    ruling 121 in `enrichment.runs.decide`; rides `LEAD_LADDER`. Checked
    against the stub harness and by tests; pushed 10-25-26 13:14.
    **Live-passed on crm-test 10-25-26 18:35** by Doug as Mark Marketing
    (step pages https://claude.ai/artifact/CoUeWPYhsjV8pgf7GpA391 and
    https://claude.ai/artifact/FAL7ijgrPFYaxGHuLVcXej; four *Lead Contact
    Found* rows read back, counts 3 · 4 · 4 · 1). Found and fixed on the
    way: the row's link opened the old pop-up (v0.285.1, pushed 13:30).
    Not exercised live: the row's 409 refusal of a lead moved since
    (unit-tested). **M4 plan approved 10-25-26 18:44** (four stops in one
    session; ruling 127: Undo deletes under the org-wide key, the API role
    gains delete on `CProspect` — handoff § 4's third cell). **M4 built as
    v0.286.0 (10-25-26)**: templates, Excel, recognition and the four
    fixes, the preview as a worker job, fills, the level per row, Undo;
    dark behind `IMPORT_TEMPLATES`; migration 0035; `openpyxl`. Checked
    against the stub harness and by 31 tests. **Live pass started
    10-25-26 ~19:50 Eastern** (sections 1–7 passed: the role cell, the
    push of v0.286.0, the switch, the demo template, both rehearsal
    imports, the fills read back); section 8 found Undo deleting the two
    filled leads (the fills were inside the five-minute window) and the
    *Import Undone* row refused by the CRM (hung on a deleted lead) —
    both fixed in **v0.286.1**. **Round two run by Claude 10-25-26
    20:12–20:49** in a tab Doug signed in as Mark Marketing (results page
    https://claude.ai/artifact/XpyHhSrvfQBuat1R7J4UKK): two more defects
    found and fixed on the way — a deleted lead's stale ledger rows made a
    re-import read it as a repeat row (v0.286.2) and then skip it at the
    apply (v0.286.3) — then **sections 10–14 passed on v0.286.3** exactly as
    the step page expects (Undo: "2 deleted, 2 left — filled by a later
    import"; the history row on a surviving lead). v0.286.1–v0.286.3 pushed
    and live on both deployments (the tool is off on production).
    **v0.286.4** (an ignored column no longer reads as a new column) is
    committed, not pushed. **Found and fixed**: the apply had no lock — two
    presses of Confirm for one batch within a second created every row
    twice; v0.287.0 adds the batch write lease (migration 0036), the second
    press answers 409 naming who holds it. Also owed: the sandbox
    carries two rehearsal leads (Parkside Dental Lab, Westown Upholstery)
    and a second template until tonight's reset. **Owed, in order**:
    (1) ~~the role cell~~ done 10-25-26 by Doug; (2) ~~the push~~ done;
    (3) ~~the live pass~~ done (step page
    https://claude.ai/artifact/5bnDamVEDRKpHYFVaZkvbG rev 1.1, 74 steps;
    the demo template restored through the Operations job in section 3);
    (4) ~~Doug pushes v0.286.4~~ done 22:47; (5) ~~the apply lease~~ built
    as v0.287.0 (migration 0036), pushed 23:14. **M5 plan approved
    10-25-26 23:17** (four stops in one session; ruling 128: the full
    composer, shared); run it from `prompts/m5-personal-outreach-kickoff.md`
    in a fresh session. **M5 built as v0.288.0 (10-26-26)**, all four
    stops in one session: the shared composer (`frontend/shared/compose.js`,
    the session tools switched to it), Email and Log a call on the lead's
    page, the sync's lead source and the Replied flag, Conversations and
    the Mine chip; dark behind `LEAD_OUTREACH`; new setting
    `CHAPTER_POSTAL_ADDRESS`; no migration. Checked against the stub
    harness and by 3,030 tests. **Owed, in order**: (1) ~~Doug pushes
    v0.288.0~~ pushed 10-26-26 00:16, live on crm-test; (2) at crm-test's /setup, switch on *Personal outreach to
    leads* and fill in *Chapter postal address*; (3) the live pass (step
    page https://claude.ai/artifact/X7zFhDzMThqXBUWaGJX9GZ rev 1.0, 28 steps) — Mark Marketing has no mentor
    profile and his user address is `mark.marketing@cbmentors.org`, so
    ruling 120 resolves him; the pass stands or falls on whether the Gmail
    delegation can read that mailbox (a sandbox login may be no real
    Workspace mailbox — if not, run the pass as a user who has one, or give
    Mark a mentor profile with a real `cbmEmail`); the only lead assigned
    to him, Marigold Pet Grooming, has no email yet, so the tester adds one
    they control first; (4) the reply test: answer from the lead's address
    and watch the sync attach it within one pass. **Email half passed on
    crm-test 11-04-26 10:43**, run by Claude in Doug's tab as Douglas Bower
    (who has a mentor profile, so ruling 120's user-address case is still
    untested): Marigold's Email set to `doug+marigold@dougbower.com`,
    Replied cleared by hand in the CRM, one personal email sent 10:20 from
    `doug.bower@cbmentors.org`; a reply from `doug@dougbower.com` joined
    the thread and correctly left Replied off; a reply from the
    plus-address at 10:41 joined the same thread (3 messages) and set
    Replied. **Finding:** a test lead must never carry the tester's own
    everyday address — Marigold first held `doug@dougbower.com`, and the
    new-address backfill linked every thread in the assignee's mailbox
    that mentions it (and set Replied); working as designed, use a
    plus-address. **Log a call and Mine passed 10:47–10:48**: the dialog
    refuses no outcome ("Choose what came of the call.") and *Not
    interested* with no note; *No reply yet* logged a "Personal call done
    · No answer" touch and a "Lead Called" action, lead unchanged; Mine
    counts 1 and filters to Marigold. Mark Marketing has no real mailbox
    (Doug, 11-04-26), so the ruling-120 fallback could not be tried; ruling
    133 (Doug's "1") switches on without it. **Three small faults found, none blocking:** (a) the Leads
    grid's *Last activity* shows the creation date — `cfg.PROSPECT_SELECT`
    has no `modifiedAt`, so `app.js` falls back to `createdAt` (M2);
    (b) the call dialog keeps a refusal message on screen after the choice
    that caused it is changed; (c) the grid footer reads "Sorted by
    createdAt", a machine word. All three fixed in v0.303.4 (11-04-26,
    unpushed). The opt-out ending confirmed by Doug 11-04-26: the opt-out
    sentence and "Cleveland Business Mentors 1 Public Square Cleveland, OH
    44113". **M6 built as v0.289.0
    (10-26-26)**, all four stops in one session: lists described by
    Include and Leave out (rulings 90–94, 98) — a dynamic list is a search,
    a static list is people added by hand, Exclude onto a static exclusion
    list, the kind fixed, Copy, the per-channel counts, *Brought in by*,
    *Used by*; rides `CAMPAIGN_LISTS`; **migration 0037** (converts the
    crm-test test lists, drops `audience_list_entry`). Checked against the
    real app over the test fakes, the migration against a local Postgres,
    and by 3,040+ tests. Pushed 10-26-26 09:19, live on both deployments
    09:22. **Live-passed on crm-test 10-26-26 ~11:45** by Doug (step page
    https://claude.ai/artifact/CyUnHZcBtjB79d3VkJozv1, 28 steps as Mark
    Marketing); read back: the November postcard sends to *Leads with a
    phone*, one Planned card (Gordon Square Florist). **Owed:** (1) **list
    actions write no action-log row** — found on the read-back: a list has
    no CRM record, `core/action_log.log_action` sends an empty
    `recordType`/`recordId`, and the CRM refuses the row (HTTP 400, `field:
    record, type: pattern`; eight refusals in crm-test's web log during
    the pass). Since v0.270.0. Fix: leave the record reference out when
    there is none — **fixed in v0.289.1 (10-26-26 11:56, not pushed)**, a record-less
    row proven to store on crm-test; (2)
    decide whether `qualificationLevel` and `phone` join
    `audience.DEFAULT_FIELDS` (M7's prompt treats it as routine: yes) —
    **done in v0.290.0**. **M7 built as v0.290.0 (10-26-26)**, all four
    stops in one session: a list's copy in Constant Contact (*Keep a copy*,
    the status, *Sync now*, rename carried, one worker pass for every list)
    and the email campaign that sends to it (a list required, no touches at
    build, sign-off syncs the copy, *Pick the email*), the lead code written
    to the vendor field `cbm_lead_code` by every push, the paste address on
    the Links tab. Dark behind **`CAMPAIGN_LIST_SYNC`**; **migration 0038**.
    Pushed 10-26-26. **Live-passed on crm-test 10-27-26 12:22**, run by
    Claude in a tab Doug signed in as Mark Marketing (step page
    https://claude.ai/artifact/3YmoAaiHHAi2XFcJYAfK47): one real email
    from Constant Contact to doug@dougbower.com, the delivered link opened
    `…/info-request/?campaign=…&link=s65n7qrq&lead=b862ryw9ur5q`, the pick
    moved the campaign to Running. Four inferred vendor shapes confirmed,
    the list rename not exercised (build plan § 7e.12 Draft 8). **Found and
    fixed as v0.290.1** (pushed 10-27-26 ~12:00): every web request to
    Constant Contact built a new connection store and database pool, never
    closed — the pick answered 500 (`TooManyConnectionsError`). Smaller
    findings from the pass: (a) the form opened with the name and email
    empty, which is by design until D2 (§ 7d.6) — the step page wrongly
    promised it filled; (b) the build notice says "1 members"; (c) crm-test's
    `Contact.cSuffix` enum offers only "Jr" with no blank, so every Contact
    made on the CRM screen is stamped "Jr" and the CRM refuses to clear it
    (a CRM fix, not ours); (d) Constant Contact names a pasted-HTML email
    itself ("Live Send Test Email <date>"), and that name is what *Pick the
    email* shows.
    **M8 built as v0.291.0 (10-27-26)**, all four stops in one session
    (plan approved by Doug 10-27-26 13:30: Decision 2 a built-in recipe for
    *Dormant clients*, Decision 3 the layout question below): every
    campaign sends to a list, five ready-made lists (migration 0039), the
    stage strip, the *Audience and content* tab, ruling 101's grid and the
    short + New campaign. Dark behind **`CAMPAIGN_LISTS_ONLY`**. Committed,
    pushed 10-27-26 17:56. **Live-passed on crm-test 10-27-26 18:15**, run by Claude in a tab Doug signed in as Mark Marketing (Doug ran sections A to D and step 12; step page https://claude.ai/artifact/N1S4U7qvjYUZk2v3Y56uqQ). Each campaign built by a rule box before the switch was given its kind's ready-made list after it and rebuilt to the same people, nothing added or dropped: postcard 3 = 3 (13 members; 4 already carded, 4 exits, 2 no address), text 0 = 0, calls 8 = 8 (17 members; 5 no phone, 4 exits). A ready-made list refused delete, retire and rename in words; Copy made a static list. The postcard signed off (dry run) and completed; the call list opened at once (Sent); the text refused sign-off (no wording, nobody to text). The short form made an email campaign in Draft; its build refused without a list. *Opted-in prospects* reached 0, and so does the old rule for Engaged and Opportunity on crm-test (the one opted-in prospect is at Prospect), so the email sign-off refused as it should and the copy was not exercised; M7 proved it. *Dormant clients* holds 0: no crm-test engagement closed over a year ago. The grid's columns and its Stage, Channel, Event and Partner filters checked live. Found and fixed as v0.291.1: the strip doubled a bracket on a text campaign without wording. Found, not fixed: a signed-off call campaign shows Reached — on the grid and *People on the list* — on its page, because the call sign-off stores no piece count (it predates M8). v0.291.1 committed, not pushed. Production's count of
    rule-built campaigns in flight was not read (its credentials live only
    in the container); the build gives any such campaign its kind's
    ready-made list either way.
    **M9 built as v0.292.0 (10-27-26)**: the Constant Contact send report
    (one touch per recipient, opens and clicks, 30 days, then Complete) and
    the Recipients tab; the call sign-off stores the list's size. Dark
    behind **`CAMPAIGN_SEND_REPORT`**. CRM fields `COutreachTouch.openCount`
    and `firstOpenedAt` applied on crm-test 10-27-26
    (`coutreach-touch-opens-crm-handoff.md`); **owed on production and
    Boston**. Pushed 10-27-26 18:42. **Live-passed on crm-test 10-27-26 18:50** by Claude in a tab signed in as Mark Marketing, reading the M7 live send's report (no new send): *Read the report now* wrote one touch — Doug M7 Send Test, doug@dougbower.com, Delivered, sent 15:34 UTC, 1 open and 1 click (both 16:26 UTC), outcome Clicked, opens recorded; a second read answered *1 recipient in the report, 0 new, 0 updated, 1 unchanged*. **Confirmed:** the primary activity lookup, the four `/reports/email_reports/{activity}/tracking/…` endpoints, the `tracking_activities` key, `email_address` and `created_time`. **Not exercised:** a bounce (`bounce_code`), and the 30-day completion.
    **M10 built as v0.303.0 (11-03-26)**: Promote this event and the
    event's Campaigns tab (dark behind **`EVENT_PROMOTE`**), the Calls tab's
    side panel and the caller's link (dark behind **`CALLS_PANEL`**). No
    migration, no CRM change. Pushed 11-03-26 (on origin at 23:58). **Live-passed on crm-test 11-04-26 01:35**, run by Claude in a tab Doug signed in as Mark Marketing, then Joe Mentor (step page https://claude.ai/artifact/LPT8MgA4iUPv49tiT4AUzX). On a test event made for the pass (in person, next week): Promote made the email, text and postcard Drafts, each owned by Mark Marketing, linked to the event, with one link to the event's page and its ready-made list; a missing name was refused in the same words on the page and at the server. A registration through the email campaign's link was credited to it: Registered 1, No campaign 0, and the number opened the registrant. A calls-only promotion built 8 people (the M8 pass's 8) with 8 codes minted and none failed; signed off, every row's link ended in that person's code. Call again at 10:00 AM two days on dropped the row to the bottom, opened the next row and counted under Done today. As Joe Mentor: the Calls tab alone, the side panel on the Mentor Team's campaign only, the no-link note in words; Promote and the event's Campaigns tab refused with a 403 naming the team. Found and fixed as v0.303.3: the Promote form kept an earlier refusal on screen while the next try ran, and the list of people behind a number wrapped in a narrow column. Not exercised: Attended (nobody has attended the test event) and the not-linked label (crm-test has no registration credited to a campaign outside its event). v0.303.3 pushed 11-04-26 01:38. **Switched ON on production 11-04-26 01:44** by Doug at /setup (`EVENT_PROMOTE`, `CALLS_PANEL`; step page https://claude.ai/artifact/2H4wbWNjP2J3giPgw6x8wz); he saw the Promote button, the Campaigns tab and the Calls tab's count line there. Still owed: the handoff on production at the arc's slot and on
    Boston with its release (now with the third role cell). **The layout
    question in the handoff's § 7 is ruled** (Doug, 10-27-26, as
    recommended): *Level*, *Referred by* and *Assigned User* stay off the
    CRM's own lead layout; the application's lead page is the only place
    they show.
    **M11 built as v0.293.0 (10-27-26)**: the Lists tab redesigned
    (rulings 129–132, § 7e.14) — the list view with Preview, Edit, and
    View in its own browser tab; counts stored and refreshed daily. Dark
    behind **`CAMPAIGN_LIST_SCREENS`**; migration 0040. (1) ~~Doug
    pushes~~ done; (2) ~~the switch on crm-test~~ done; (3) ~~the live
    pass~~ **passed 10-27-26 21:25** (results page
    https://claude.ai/artifact/7s79Cw5ybA4dnjinomPYsu). Two display faults fixed in
    **v0.293.1, pushed 10-27-26 21:28**, live on both. Production: Doug's call.
    **D2, the forms fill in from the lead code** (build plan § 7d.6): built
    as v0.392.0 and v0.395.0 (12-04-26), dark behind **`LEAD_PREFILL`**;
    **live-passed on the Association's system 12-05-26** (results
    https://claude.ai/artifact/4CnRcDBrX3YojF6FHjcTEW). To get there,
    12-05-26 at the Association: Marketing Management's switches turned on
    as on production, and `migrate_outreach_roles.py --apply` (Doug's "a").
    Event registration passed there too at 00:37, after *Hiring Your
    First Employee* got its slug by an unchanged save in Event
    Administration (it had none, so nothing could register for it).
    **Switched on in production 12-05-26 00:49** (Doug's "do all three"),
    at /setup as admin, confirmed. **Test records deleted 12-05-26 00:52**
    on the Association (Doug's yes; the lead, its company and contact, the
    information request, the campaign; each read back deleted) and the
    submission closed in Submission Admin, *No response needed*. D2 closed.

53. **Attendee linking escalation — live pass owed** (v0.258.6, 2026-10-15).
    A mentor whose Mentor Role reads/edits `CSession` at "own" could not
    attach an attendee assigned to someone else: EspoCRM checks edit on
    BOTH sides of a relate, the `sessionAttendees` link 403'd with
    `noAccessToForeignRecord`, and the save reported "1 attendee change(s)
    could not be applied" (Greg Malkin, production 2026-10-15, the Betsy
    Nero intake session). `_sync_attendees` and the create-path relate loop
    now route through `_link_or_escalate`, the same foreign-record
    escalation co-mentor linking uses. **Verified by tests only.** The live
    check is a real non-admin mentor (not an admin — admins bypass ACL and
    prove nothing) attaching an attendee assigned to someone else and
    confirming the save is clean with no attendee warning. No test and no
    stub harness exercises the admin fallback against a live CRM.

54. **Prospect marketing — the lead model (rulings 41–50), CRM half on
    crm-test DONE 10-19-26; code rework owed** (found 10-18-26). Handoff
    `coutreach-lead-model-crm-handoff.md`: the additive plan
    (`scripts/plans/coutreach-lead-model.json`, fingerprint `6e228dbb7d33`)
    and the Outreach Lead labels applied by Doug 10-19-26, read back as the
    admin and the org-wide key, opened as Mark Marketing (non-admin). Owed, in
    order: the code rework (build plan § 7a.5 step 2, kickoff
    `prompts/kickoff-lead-model-code-rework.md`) with the value move and the
    layouts; the stage steps of the Phase 1–4 passes re-run on crm-test;
    production and Boston at their slots (plan, labels, value move — count
    production's leads by the move's dry run first, ruling 45); then Doug's
    ruling on the proposed removals (handoff § 6).

51. **Prospect marketing — the lead model BUILT, LIVE (dark) and
    **Campaign lists L1 (v0.270.0, build plan § 7c, rulings 58–68):
    LIVE-PASSED on crm-test 10-21-26 15:36** by Doug as Mark Marketing from
    https://claude.ai/artifact/2jDCeJN96LR2cHvA2Mddro (rev 1.1): static list
    14 → 9 → 8, a hand take-out kept through Run again, the postcard build
    reaching Gordon Square Florist and Detroit Shoreway Signs (4 carded, 1
    exit skipped); the dynamic list 29, Pavel Novak always excluded → 28,
    the email build reaching Dana Okoro and Walter Kemp — Walter at his
    chapter address, read back by Claude. Lead `industry` applied on
    crm-test. One finding, fixed locally and unpushed: the saved recipe's
    problems box stayed up while a new list was edited. `CAMPAIGN_LISTS` is
    ON on crm-test (override). **L2 built as v0.271.0 (10-21-26 16:01), not pushed**
    (clients, partners, funders, links, lists of lists, imports, Include
    every contact, funder status in Funder Management). **L2 LIVE-PASSED on
    crm-test 10-21-26 22:30** by Doug (Sally Sponsor, then Mark Marketing) from
    https://claude.ai/artifact/BcETZsL5hFi3h9Bpm3wNUd (rev 1.3): funder
    status set on the Details tab and shown in the grid; "Do not market"
    removed from "Partners and funders" (1 → 3 → 2); a list including
    itself refused; Completed clients started over a year ago plus a file
    (1 matched, 1 counted unmatched); the email build reaching 2, then 3 with
    Include every contact, then 1 from the clients list (Rosa Medina skipped,
    no consent), read back from the CRM. `funderStatus` applied on crm-test.
    **Finding: `CEngagement.closeDate` is Read-only in crm-test's CRM**, so
    every API write to it is dropped and no engagement there has a close
    date — "closed more than N days ago" can never match, nor can the email
    kind's ruling-25 dormant-client rule. Production not yet checked; the
    fix — **ruling 70 (option A), built as v0.273.0 (10-21-26 22:48)**: clear
    Read-only (`cengagement-close-date-crm-handoff.md`, crm-test by
    `scripts/prospect_crm_test.sh closedate`, Doug runs it; production at the
    slot; Boston) and stamp the date on Completed / Inactive / Abandoned.
    Production read 10-21-26: Read-only too, no formula, 0 of 7 Completed
    dated. Pushed (live on both 00:29); **crm-test's Read-only cleared 10-22-26 00:30**
    by Doug (verified). **Live-checked 10-22-26 00:37** by Doug as Joe Mentor
    (Nightjar Studios → Completed from the Overview badge; Close date stamped,
    read back). Owed: production and Boston at their slots; the backfill
    question. v0.272.0 (the status picker on the partner and
    funder Overview) pushed and checked live on crm-test 10-21-26 22:36 by Doug as
    Sally Sponsor (Harrowgate Family Trust → Lapsed, read back). Owed also: production and Boston with the arc's eventual slot.
    LIVE-PASSED on crm-test (v0.265.0–3, 10-19-26; rulings 41–54).**
    **Production DEFERRED by Doug 10-20-26 15:06: "defer production until
    we finish testing new campaign functionality"** — no Sunday slot is
    planned until he says the testing is finished. The
    pass ran 23:44 from https://claude.ai/artifact/DPSsyZMYPhvHQRUnL696Rk
    (rev 1.5), every section matched, and the three defects it found are
    fixed. **Production waits until lead and campaign development is
    finished** (Doug, 10-20-26 14:36, "B" — one slot for everything). Known cost
    meanwhile, by design: production's CRM still holds the old options, so
    an information request or registration there writes no stage, and no
    new public-form record gets a lead behind it (no backfill is built).
    Owed: production at a Sunday slot (the lead-model plan, the
    touch-positions plan, labels, layouts, the value move from the
    container — handoff § 1) and Boston with its release; the § 6 removals
    after that, on Doug's approval. **Ruling 54 (10-19-26):** the Marketing
    Admin Role gains Account read all — `scripts/prospect_crm_test.sh roles`
    on crm-test (dry run: exactly that one change), production and Boston
    with the role script at their slots, and the roles standard
    (`prds/chapter-network/roles-standard/`) updated to match.
    **The lead code (build plan § 7d.5, rulings 71–75): CRM handoff
    written 10-22-26 01:42** (`lead-code-crm-handoff.md`, plan fingerprint
    `bec909277859`, two field rules in the role script). **Applied on
    crm-test 10-22-26 12:45–12:48 by Doug and read back by Claude 12:50.**
    **D1 built 10-22-26 13:00 (v0.276.0, committed, not pushed)**; its code
    paths tried against crm-test as the org-wide key (mint, copy to the
    contact, resolve, per-form prefill, cleared after). Pushed and live on
    crm-test 10-22-26. The live pass found, before it ran, that the company
    box on the information request, partner and funder forms was never
    filled (v0.278.3, pushed). **D1 LIVE-PASSED on crm-test 10-25-26 11:10**
    by Doug from https://claude.ai/artifact/1GY9zFFjfP16SiBXQJyHKz (rev 1.1),
    read back by Claude as the org-wide key: Tremont's card opened the landing
    page, which converted the lead and handed `lead=sbxscan23459` to the
    information request; the contact Pat Roaster took the lead's code at
    conversion (one code, two holders); the request's receipt carried
    `lead_code` and no `prospect_id`; a form link filled the company for a
    known code and nothing for an unknown one; Ohio City Bike Works' call
    record counted the click with its outcome kept at *No answer*. The count
    read 2 for one intended visit (a second open, or the browser fetching
    the address while it was typed — not diagnosed); D3 must expect mail
    scanners to inflate email clicks the same way. Ruling 126's D3 pieces:
    *New code* built with M2 (v0.284.0), the vendor field `cbm_lead_code`
    with M7 (v0.290.0, live send owed under #57); the caller's link built
    with M10 (v0.303.0, live-passed 11-04-26). **Owed: D2** (each form's prefill, the *Not you?* line,
    the registration's one press, the text's `{link}`) **and #59**, in the
    next window when no other session is on the arc (Doug, 10-25-26: wait
    for the redesign step in progress to finish first); production and
    Boston with the arc's slot.
    **At the production slot, also do these two (added 10-22-26; both
    live-passed on crm-test 10-22-26 as Mark Marketing). Without them, no
    campaign action records any history on production:**
    (1) **Ruling 69, the stream grant.** The Marketing Admin Role gains
    stream *all* on `COutreachCampaign` and `CProspect`, so history notes
    post for non-admins. It rides the existing `roles` step: in the
    production web console, `bash scripts/prospect_crm_prod.sh roles`
    (dry run), then `… roles apply`.
    (2) **The action-history record types.** `CActionLog.record` gains
    `COutreachCampaign`, `CProspect` and `COutreachTouch`, so action-history
    rows stop being refused. `bash scripts/prospect_crm_prod.sh actionlog`
    (dry run: expect "WOULD add" with those three, and also `CEvent` and
    `CEventRegistration` if production still lacks the 10-07-26 events fix),
    then `… actionlog apply`.
    Check afterwards: one campaign save by a non-admin Marketing Admin Team
    member, then no `stream note … failed` or `action-log write failed` line
    for it in the production web log. Boston needs the same two at its
    release, and the roles standard needs updating for ruling 69.
    **The Leads and Review grids at volume (v0.267.0–v0.267.2, build plan
    § 7b): LIVE-PASSED on crm-test 10-20-26 14:28** by Doug as Mark
    Marketing with 3,017 leads, from
    https://claude.ai/artifact/4FLXfPqnXLJ4Hhytded3uS (rev 1.4). Every count
    matched (searches 90–180 ms); the bulk Do Not Contact wrote 400; the
    second-reviewer guard refused and wrote nothing. The pass found two
    defects, both fixed and live: a typed filter ignored Enter and Tab
    (v0.267.1), and an 800-row import plan made 1,001 sequential CRM calls
    (61.6 s), timed the page out and showed "signal is aborted without
    reason" (v0.267.2: 30 reads, 2.3 s; the apply in parts of 100, about
    80 s for 800; a timeout now says so in words). The import ran as
    *Purchased list* because the page buried Lead Source in a half-sentence
    (fixed in rev 1.4); ruling 53's Qualified path was not re-run at volume —
    its code is unchanged and passed on 10-19-26.
    **Funders on a campaign (v0.268.0, ruling 57): LIVE on crm-test and
    CHECKED 10-20-26 15:04** — the link applied by Doug (verified on both
    sides), the seeder named Harrowgate, Mark Marketing added Blue Heron
    through the picker (read back: both funders), Sally Sponsor saw the
    Campaigns tab on Harrowgate and the empty message on Sterling Mutual
    Bank (both 200 in the web log). From
    https://claude.ai/artifact/6BTc4r1XqKpWq8Zjnf1qNd. Owed: production with
    the lead-model slot, Boston with its release, and a sandbox recapture
    (the new table empties nightly until then; re-run the seeder before a
    demo).
    The earlier passes' record follows.
    **Phase 1 BUILT and LIVE-PASSED on crm-test
    (v0.258.0–v0.258.5, 10-15/17-26, dark behind `CAMPAIGNS_ENABLED`);
    Phase 2 BUILT (v0.259.0, 10-17-26) and LIVE-PASSED (A–E 10-17-26,
    F–I 10-18-26 01:50 from the standalone page
    https://claude.ai/artifact/JwrDqWeg7zwWDoSTMzf6Vj, read back by Claude:
    Sam carries the campaign and Tess none, both Prospect at Warm Lead; Lakeview
    Bakery Prospect → Partner, the partner profile carries the campaign and
    its notes line; the forged id dropped with the worker's warning; the
    relabel script's dry run on crm-test: nothing carries the old shape);
    Phase 3 BUILT and LIVE-PASSED on crm-test (v0.261.0–v0.261.1,
    10-18-26, dark behind `CAMPAIGNS_CALLS`); Phase 4 BUILT and
    LIVE-PASSED on crm-test (v0.262.0–v0.264.1, 10-18-26, dark behind
    `CAMPAIGNS_SMS` / `CAMPAIGNS_EMAIL`); **production's CRM carries every
    change (Phase 1 slot 10-18-26 morning; rulings 36/39/40 slot 10-18-26
    ~16:40, read back by Claude), every switch off there** — Boston owed**
    (**Phase 4 pass, 10-18-26 10:40–15:05, Doug as Mark Marketing; read
    back by Claude:** the email list pushed as *Campaign — Phase 4 pass —
    email* with Ann, Ben, Sam and Tess and marked sent; the text sent to Ann
    only, delivered, her STOP turning her text opt-in off and a second list
    reading 0; Ben attended → Opportunity; the funnel 0/1/1/3/1/7/8
    matched a hand count; the campaign tab's Registered 2, Attended 1. The
    pass found ruling 40 — fixed in v0.264.1 and proven on the text
    campaign's stored sign-off — and a stale Responses tab (fixed, not
    pushed)) (10-14-26, updated 10-18-26 02:24). **Phase 4:** rulings 38
    (the application sends texts — Twilio behind a dry run; the account, a
    sender number and A2P 10DLC registration are Doug's before any real
    text) and 39 (`COutreachCampaign.smsMessage`, plan
    `coutreach-sms-message.json` fingerprint `7a68865149b4`, owed on
    crm-test — `scripts/prospect_crm_test.sh smstext` — production and
    Boston). Step page https://claude.ai/artifact/96dzUAsNAfkbJCx2eDu91g.
    **Ruling 40 (10-18-26, found on the Phase 4 pass, v0.264.1):** the eight
    app-written campaign fields were Read-only, which EspoCRM enforces on
    every writer, so no campaign ever stored its rule, sign-off or run
    times. Owed on every CRM: `prospect_crm_test.sh appfields` (plan
    `coutreach-campaign-app-fields.json`, `965d932407f3`) and `… roles` (the
    Marketing Admin Role's read-not-edit field rule); the same two words in
    `prospect_crm_prod.sh`. **Also suspect, not yet checked:**
    `CNetworkStandard.appliedAt/appliedBy/appliedByTool` are Read-only too
    (crmConfig reads "unstamped" on crm-test), and
    `CEventRegistration.confirmationSentAt/postEventFollowUpSentAt`. **Phase 3 pass, 10-18-26
    00:50–01:32 (Doug):** every step matched on crm-test after one fix —
    **v0.261.1**: the Mentor Role's Assignment Permission is *team*, so
    EspoCRM refused Joe Mentor's save of a call record carrying no team and
    no assigned user; call records now carry the campaign's teams. The
    decisive check (section H) read back as a call **modified by Joe
    Mentor** and the campaign Complete. The staff steps ran as Admin, not
    Mark Marketing (the review stamps read "Admin"), so the Marketing Admin
    Role's own path for review and the call kind is proven by Phase 1's
    grants, not by this pass. **Found, owed:** every Campaign Management
    action's `CActionLog` row is refused (HTTP 400, `record` not valid) —
    `CActionLog.record` does not list `COutreachCampaign`, `CProspect` or
    `COutreachTouch` (the event gap of item 669 again) — fix 10-22-26:
    `scripts/migrate_actionlog_record_entities.py` now adds all three (dry
    run on crm-test: exactly those three); APPLIED on crm-test 10-22-26
    00:56 and live-passed 01:04 (Mark Marketing's edit of "Fall follow-up
    calls" wrote its `CActionLog` row, HTTP 200). Owed: production from inside its web
    container, Boston with its release. **Corrected
    10-20-26:** the stream notes were written only because the pass ran as
    Admin; for every non-admin they were refused (HTTP 403, no stream access).
    **Ruling 69** grants the Marketing Admin Role stream all on
    `COutreachCampaign` and `CProspect` — APPLIED on crm-test 10-22-26 00:40
    (both read back OK, rebuild 200); live-passed 10-22-26 00:51 — Mark
    Marketing's edit of "Fall follow-up calls" posted its note, created by
    him. Owed: production and Boston with the role script at their slots, and the roles
    standard updated to match. A CRM entity-list change on all three CRMs. **Phase 3 (10-18-26):**
    rulings 36 (callers are the campaign's teams, each acting as themself)
    and 37 (no rung on a record holding a relationship type — v0.260.2)
    recorded first; the Review tab, the call kind and the Calls page, the
    Stale sweep, the Campaigns Analytics page. **Owed before the pass:**
    push; `scripts/prospect_crm_test.sh roles` (the Mentor Role's two
    grants — the dry run reads exactly two); *Campaign calls* on at `/setup`
    on crm-test. Step page
    https://claude.ai/artifact/D8atEqEdRaRBKh4mmxiPsj (the list file is
    `prds/prospect-marketing/live-pass/phase-3-list.csv`). **Production's
    role script now plans the Mentor Role's two grants as well** — the
    production slot's step page (written 10-18-26 by another session) says
    "seven grants"; expect nine. Three sessions worked the arc on 10-14-26 and left three
    documents that disagreed; Doug ruled a directory on the chapter-network
    pattern. Start at its `README.md`. `rulings.md` is the binding record
    (rulings 1–27, CM-1 to CM-11, append only); `build-plan.md` v0.2 is the
    one plan (v0.2 against CM-1 to CM-11 at 22:09; **v0.3 at 22:43 with
    Doug's answers to the four shape-changing questions, rulings 28–31** —
    custom entities, `Unverified`, **multiple referring partners on an
    engagement** via a new many-to-many `CEngagement.referringPartners`,
    links in the application database); the process plan and the three
    spent kickoff prompts are under `history/`. **Owed, in order:** (a)
    ~~the four answers~~ done 10-14-26 22:41; (b) ~~the two CRM
    handoffs, plan files and role script~~ **done 10-14-26 23:15** —
    `contact-sms-opt-in-crm-handoff.md` + `scripts/plans/contact-sms-opt-in.json`
    (one change, fingerprint `0bc7219ab932`), `coutreach-entities-crm-handoff.md`
    + `scripts/plans/coutreach-entities.json` (three entities, 57 fields, 17
    links, one enum option: 78 changes, fingerprint `6b29c8928dcf`),
    `scripts/migrate_outreach_roles.py` (merge-only; six grants on crm-test,
    every re-check already held; no role carries a `fieldData` rule on
    Contact or Account), both fingerprints pinned in
    `tests/test_apply_crm_plan.py`; the spent prompt is in
    `prds/prospect-marketing/history/prompts/`; (b′) ~~the one name the plan
    could not store as written~~ **ruled 10-15-26 00:01, ruling 32**:
    `attributedPartnerProfiles` (the drafted name; build plan v0.4; the
    fingerprints stand);
    (c) ~~Doug applies on crm-test~~ **done 10-15-26 01:06–01:19**: both
    plans, the notes conversion and the role script by Doug through
    `scripts/prospect_crm_test.sh` (one word per step; the mutating runs
    are refused to Claude by the session classifier), the tab list and —
    found on the apply — the three entities' detail and list layouts
    (default `name` only) by Claude through the admin API; `mailingAddress`
    accepted as the `address` type; three org-key 200s, sync dry run
    clean, conformance diff empty; (c′) ~~the real non-admin pass~~ **matched 10-15-26 01:49** (Doug as
    Mark Marketing and Sally Sponsor, step page
    https://claude.ai/artifact/ShmRGZgDWWfspETWuU86hQ; the partner relate
    as a Marketing Admin answered *operation requires edit access to
    foreign record*, the expected both-sides check the build handles with
    the admin fallback); soaking to the Sunday slot; (d) ~~Phase 1~~ **built 10-15-26 03:05, v0.258.0** (ruling 33: the
    import's Company and Contact writes run under the intake API client);
    (d′) ~~Doug's Phase 1 live pass on crm-test~~ **run 10-15-26 and
    10-17-26** from the step page
    https://claude.ai/artifact/XSEA7eWTx3yhXkH6Kw9oLD (both switches on at
    `/setup` on crm-test, the receipt option applied 10-15-26 10:23); Doug
    reported the pass complete 10-17-26 01:2x with no failure outstanding
    after the fixes it found — v0.258.1/.2 (`[hidden]` lost to
    `display:grid`, every panel rendered at once), v0.258.3 (a prospect
    create carrying a Company link 403s as a Marketing Admin; a partial
    import now resumes; the Imports route was shadowed), v0.258.4 (the API
    role needs **edit** on `COutreachCampaign` for the worker's run — re-run
    `scripts/migrate_outreach_roles.py` on every CRM) and v0.258.5 (a
    promoted company was selected beside its own prospect record). Two
    notes from the pass, not defects: the portal's CRM link is Mentor Team
    only by the v0.30.0 rule (Doug: leave it); Submission Admin's hardcoded
    form filter list (`ops/frontend/app.js` `FORMS`) lacks
    `prospect-response` and `event-registration` — a delivered response is
    found under the **Closed** chip (cosmetic; owed);
    (d″) ~~Phase 2~~ **built 10-17-26, v0.259.0** (the five doors honour the
    campaign id and the prospect id through `campaigns/attribution.py`; the
    engagement's `referringPartners` and the three union readers; the relabel
    at conversion in `core/crm_upsert.py`; **ruling 34**, the information
    request door's company typed Prospect, with
    `scripts/relabel_info_request_companies.py` for the companies created
    under the old shape — dry-run first, Doug runs it on each CRM once the
    Prospect option is there; the programme page's carry-through; the
    Responses tab's *Responded* / *Converted* and record links; the Submission
    Admin filter note above closed). **Verified by tests only** (2,557 green,
    38 new). (d‴) **Doug's Phase 2 live pass on crm-test** — the six steps of
    build plan § 7 Phase 2, step page https://claude.ai/artifact/JLZyupBD4i6scAogws6sWD, as Mark Marketing for the
    reads and signed out for the forms; and the relabel script's dry run on
    crm-test (`uv run python scripts/relabel_info_request_companies.py`), then
    `--apply`; the pass's B8 found two fields labelled *Campaign* on Contact
    and Company — **ruling 35**, ours labelled *Outreach Campaign* in the CRM,
    crm-test done 10-17-26 22:49 by `scripts/relabel_outreach_campaign.py`,
    production and Boston owed (handoff § 3.4); **pass state 10-18-26 00:05**:
    sections A–E matched (after v0.259.1, the worker dropped every campaign),
    F's carry-through seen in the log, F's registrations and G–I owed on
    10-18-26 (crm-test's 04:00 UTC reset removed the pass's records); Doug
    opened the Phase 3 gate to build in parallel; (e)
    questions 2, 4 and 5 before the first real card; (f) ~~production at the
    Sunday slot~~ **done 10-18-26** (Doug, from
    https://claude.ai/artifact/DPDwikp24BWMsg2UZs3naF; read back from inside
    the container: every check ok, nothing left but Phase 3's two Mentor
    Role grants, which ride Phase 3's own production step; the feature is
    still switched off there), Boston with its release, a seeder and a sandbox re-baseline (the
    outreach handoff adds six tables; the SMS one adds a column, which
    survives the reset); the application's four new tables reset nightly
    too, so a demo campaign's links need the seeder. No CRM change, no vendor account, no
    code. **One session on this arc at a time.**

50. **A partner's own client intake link (v0.255.0) — live on crm-test
    and production 10-12-26 17:42, live pass owed.** Doug's requirement 10-12-26, link form ruled the CRM id;
    no CRM change. **Owed, on crm-test:** as partner.manager open a
    partner's Details tab, copy the *Client intake link* (it should read
    `https://cbm-client-intake-svxs3.ondigitalocean.app/client-intake/?partner=<id>`);
    open it signed out — the banner "You were referred by <partner>"
    shows and "How did you hear" reads *Partner Referral*; submit a test
    request; after delivery the engagement in Client Administration shows
    that Referring partner — the **"Referred by <partner>" band under the
    popup's title, in view AND after pressing Edit** (v0.256.0) — its notes
    carry "Referred through …'s client intake link.", and the partner's
    Referred Clients tab lists it. Then
    the same link with the id altered: no banner, the form works, no
    partner on the engagement. Then production as a real non-admin.

    **Redesign step M1 — one page, six tabs — BUILT as v0.279.0 (10-23-26
    01:33), pushed 04:04 and live on crm-test; v0.279.1 (leaving an unsaved
    list discards the edit) committed 7d116f5, push owed** (build plan
    § 7e.2; rulings 89, 112, 114). Runbook for the live pass, 36 steps:
    https://claude.ai/artifact/PMdnPnnpKG4tVsUvj9W8SU (written 10-23-26
    04:09 against crm-test's running call campaign "Fall follow-up calls",
    which names the Mentor Team, and its two planned touches). **LIVE-PASSED
    on crm-test 10-24-26 14:46** by Doug ("the m1 live pass is completed"):
    all 36 steps, as Mark Marketing and as Joe Mentor. Read back by Claude:
    the Gordon Square Florist touch is Done / No answer, modified by Joe
    Mentor at 18:45:06 UTC, and a new Planned call-again touch was created
    by the API user the same second; Doug confirmed both in the CRM's own
    Touches list 10-24-26 18:14 (runbook
    https://claude.ai/artifact/5kWmwK5CHcnaeM9hH1H7rb). One runbook correction during the
    pass: Enter in the New-list dialog's Name box creates the list, and
    "the index" was renamed "the table of lists" (page version 2). The nine
    Drafts in build plan
    § 7e.12 are ruled (117–125, 10-23-26 03:53); M2 (the ladder and the
    Leads tab, behind `LEAD_LADDER`) waits only on the handoff's lead
    fields on crm-test.
52. **A quick-add from the other door's company inherits its primary
    contact (v0.257.0) — live on crm-test and production by 10-14-26
    22:06, live pass owed** (another session had taken #50 and #51). Doug's
    request the same day; no CRM change. **Owed:** on crm-test as
    partner.manager, "+ Add partner": pick a company that has a funder
    record with a primary contact, leave the contact block empty, save —
    the notice says the primary contact was copied from the funder record,
    and the new partner's Details tab lists that contact, marked Primary;
    then the reverse as sally.sponsor. Then production as a real non-admin.
    ClickUp: https://app.clickup.com/t/86bcm41wq (awaiting qa) — move it to
    released when the pass matches.

49. **The quick-add's Company picker (v0.254.0) — live on crm-test and
    production 10-12-26 14:49; the pass matched (Doug, 10-12-26: "all
    steps passed") — RESOLVED except Boston, which takes it with its
    release.** Doug's question the same day; no CRM change. **Owed:**
    on crm-test as sally.sponsor, "+ Add funder": the Company box offers
    every company with its website beside the name; pick one that already
    has a partner profile (Key Bank, if the sandbox has it), leave the name
    to mirror, save — the funder is linked to that company (the notice says
    "Linked to the existing company"), and the company's type reads
    `Partner, Sponsor` in the CRM; then "+ New company…" still creates a
    typed one. Then production as a real non-admin.

48. **"Make primary" on a partner's or funder's CBM contacts (v0.253.0) —
    live on crm-test and production 10-12-26 14:28; the pass matched
    (Doug, 10-12-26 afternoon: "all steps passed") — RESOLVED except
    Boston, which takes it with its release** (Doug's request and ruling
    2026-10-12: the former manager is kept as an additional manager).
    Needs no CRM change — it rides the additional-managers links, so it
    works wherever those exist (crm-test, production; Boston with its
    release). **Owed:** the pass on crm-test as sally.sponsor on a funder
    that has an additional manager: the Make primary button on that row,
    the swap (the row becomes Funder Manager, the former manager becomes an
    additional manager, the Overview's manager fact follows), one click on
    the former manager's row swapping back, and the former manager's My
    Email still listing the record. Then production as a real non-admin.

47. **Funder Notes as rich text (v0.252.0) — crm-test and production
    converted and passed 10-11-26; Boston's CRM converted 10-11-26, its
    release owed** (Doug's request 2026-10-11). The app follows the field's live type. Step page for the
    whole crm-test rollout: https://claude.ai/artifact/59ZYyJM492BZFG8bMbbLtX
    (private, *Funder Notes Rollout*, written 10-11-26). **Done:** (a)
    crm-test — Doug ran § 1 of `csponsorprofile-description-wysiwyg-crm-handoff.md`
    on 10-11-26 (the field reads `wysiwyg` as the org key, 18:40); the plain
    box it still showed was v0.252.1, live 14:30; (b) v0.252.2 pushed
    10-11-26 19:02 and live on crm-test and production 19:04 — the review
    of the handoff found the session tools did NOT up-convert a legacy
    plain note's line breaks (Client Administration did; the handoff had
    copied its sentence), so step 2.2 of the pass would have failed and
    the first save would have stored the note collapsed; (c) **the pass as
    sally.sponsor done 10-11-26 evening** (Doug: "testing completed on
    test"). (d) **production done 10-11-26** — Doug's first look that
    evening showed the plain box (the unconverted `text` field, not a
    defect); Doug ruled to run it that day rather than at the Sunday slot,
    and ran the step page https://claude.ai/artifact/Gm48QrmUkKyLpMYj1ss8pk
    (private, *Production Notes Conversion*): `scripts/convert_notes_wysiwyg.sh`
    over SSH converted both notes fields at 20:32 (backups stamped
    `20261012-003237` beside the files, both read back `wysiwyg` at 20:37),
    and all three passes — funder manager, client administrator, CRM
    administrator — matched ("all tests passed"). **Owed:** (e) Boston — Doug asked for it the same night (20:43); step
    page https://claude.ai/artifact/NbHtjXjEUHskC5ExWTK7Tg (private, *Boston
    Notes Conversion*, 10-11-26 20:50), command
    `scripts/on_crm.sh boston scripts/convert_notes_wysiwyg.sh` (the wrapper
    exists because Boston's key pushes the bare ssh line past 70
    characters). Read-only probe 20:43: Boston's `CSponsorProfile.description`
    is `text`; its `CEngagement.description` is ALREADY `wysiwyg` (a
    `.bak-desc-wysiwyg` from the chapter build sits beside it), so the run
    converts the funder field only. **(e) ran on the CRM 10-11-26 21:06** —
    found 10-14-26 22:00 by a read-only probe for the Boston release page:
    `CSponsorProfile.description` reads `wysiwyg` under the org key and the
    droplet holds `CSponsorProfile.json.bak-desc-wysiwyg-20261012-010651`
    beside the file; this item had not recorded the run. What remains of
    (e) is the release and the Overview half of the pass (sections 3 and
    5 of https://claude.ai/artifact/Covmt3vPbZnvWpr8WdQBY6, private, *Boston Release
    Changes*, rev 2.0 10-18-26 — one page for both of this arc's Boston
    changes, with #46; not yet run as of 10-18-26 22:50, Boston still at
    v0.232.0). **Version update 11-01-26:** Boston's applications run
    **v0.302.4** since 11-01-26 22:40 (release tag v0.302.4, read from its
    `/healthz`), so the release half of (e) is done; the Overview half of
    the pass is still owed. The text below is the state before that
    release. ~~Boston's applications run v0.232.0~~
    (the last release-lane cut), which predates the Overview following the
    live type (v0.252.0) and the line-break fix (v0.252.2). Doug's ruling
    10-11-26 20:5x: **convert the CRM tonight, release next Sunday** — the
    Details tab's Funder notes panel goes rich at once; the Overview stays
    a plain box and shows a rich note's tags until the release (page rev
    1.1 checks the Details tab and tells Boston staff to edit there
    meanwhile). **Next Sunday:** cut v0.252.2 to the release lane
    (`scripts/cut_release.sh`, then its push line; Boston and Lakeside take
    it by themselves) and set Boston's chapter key to `boston` at its
    System Settings page before any event is saved there (v0.233.0).

46. **Additional managers on partner and funder records (v0.251.0) —
    crm-test and production done and passed; Boston owed** (built 2026-10-11 on
    Doug's requirement; changelog has the design). Step page for the whole
    crm-test rollout — apply, push, live pass as the two managers, My Email
    as the added person: https://claude.ai/artifact/9aW3mVrfdcHa3gnKMACHTp
    (private, *Additional Managers Rollout*, written 10-11-26, rev 1.1).
    **crm-test done 2026-10-11:** (a) Doug applied the plan (both links
    created and read back, 13:46); (b) the live pass ran — the partner add
    as partner.manager (POST 200 at 17:49 UTC) and the funder add and remove
    as sally.sponsor (POST 200 at 17:51:41, DELETE 200 at 17:51:56 after the
    expected escalation to the administrator on the mentor-profile side) are
    in the web log, and the CRM read back as administrator afterwards shows
    Acme Bank and Loan on Joe Mentor's `comanagedPartners`. Section 4's
    first wording expected My Email to list records; it lists mail threads,
    so the sandbox's empty inbox was the right result (page rev 1.1).
    **Two follow-ups, neither a build defect:** the Mentor Role holds no
    read on `CSponsorProfile` on crm-test or production, so a mentor named
    additional manager on a FUNDER sees it in neither Funder Management nor
    My Email (the mail sync is unaffected — its scope runs under the org
    key); a role ruling is owed before that case is used. And a Sponsor
    Manager cannot unrelate the mentor profile herself (no edit on
    `CMentorProfile`): the app's escalation covers it, as for co-mentors. The code is live-dark
    until a CRM has the two links. **Owed, in order:** (a) crm-test — Doug
    runs, from the repository root:
    ~~`PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/apply_crm_plan.py scripts/plans/additional-managers.json --apply --expect f2d6a41ea16c`~~
    — done, see above; ~~(b) the live pass on crm-test as~~ done; the rest of (b) as
    partner.manager and sally.sponsor — the Details tab's CBM Contacts card
    offers *Select existing CBM contact…*, the add records a history note,
    the person then appears in the Overview's CBM Contacts, their My Email
    lists the record, Remove works; (c) **production** — Doug found the
    card inactive on production 10-12-26 (both links absent, read from the
    droplet's customization files 13:57) and asked for the steps; step page
    https://claude.ai/artifact/Lq7rbijp2bJVqizQR9TmGT (private, *Production
    Additional Managers*, 10-12-26 14:05): the applier from inside the
    production web console, dry run then `--apply --production --expect
    f2d6a41ea16c`. **Applied by Doug 10-12-26 ~14:00** (as mentoradmin;
    both links created and verified by the applier; both files and the
    mentor-profile reverses read back from the droplet 14:04); **the
    pass as a non-admin Sponsor Management Team member and the Entity
    Manager check both matched the same afternoon** (Doug: "all steps
    passed"). **Owed:** Boston with its next release from the same plan
    (`cpartner-csponsor-additional-managers-crm-handoff.md`) — **prepared
    10-14-26 22:00, awaiting Doug's go**: the read-only probe found both
    links and both mentor-profile reverses absent on Boston, the applier's
    dry run against Boston signed in as its administrator and printed the
    same fingerprint `f2d6a41ea16c`, and Boston holds one mentor profile,
    no partner and no funder records (the add itself cannot be exercised
    there until a second profile exists). **Update 11-01-26: Boston's
    image is v0.302.4 since 22:40, which ships the applier, so the apply
    can now run from Boston's own web console.** As written 10-14-26:
    Boston's image is v0.232.0, which
    predates the applier shipping in the image, so the apply runs from this
    computer through the new `scripts/apply_plan.sh boston …` wrapper
    (parses `~/.config/cbm-boston/boston.env`, never sources it). Step page
    https://claude.ai/artifact/Covmt3vPbZnvWpr8WdQBY6 (private, *Boston Release
    Changes*, 10-14-26 22:10): sections 1–2 today (apply, Entity Manager),
    3–6 on Sunday (the release cut and push, Boston's chapter label at
    `/setup`, the pass on a test funder, its removal). **State 10-18-26
    22:50 (session closed without the go):** nothing on the page has run —
    Boston still reports v0.232.0, the release lane still points at
    v0.232.0 (main is at v0.264.2; **superseded 11-01-26 22:40: Boston
    reports v0.302.4 and the release lane points at v0.302.4** — the two
    links themselves were not re-probed), and the re-probe found both links
    still absent with the dry run still printing `f2d6a41ea16c`. The page
    was rebuilt to the 10-17-26 step standard (rev 2.0: done boxes with
    progress and reset, a Before-you-start block, every changing step
    warned with its undo, checkpoints) and its versions refreshed to
    0.264.2. Kickoff for the next session:
    `prompts/boston-release-session-2026-10-18.md`;
    (d) the Gmail sync scope now also covers co-mentored engagements, which
    it never did — watch production's first "scopes rebuilt" line after
    the deploy for a larger record count, not an error.

42. **Events: the production end-to-end test, and the redirect deferred.**
    **PRODUCTION GO-LIVE 11-04-26 01:31** (runbook
    https://claude.ai/artifact/GnDQ9NMbqabYjhPyNFqFpP rev 1.2, every part
    done; part H passed as a non-administrator Marketing Admin Team member:
    both sponsorship pickers list names, the Follow-up tab names no missing
    template). On production's CRM: Phase A sponsorship (0 hosts to carry,
    `partnerHost` removed by hand, `check_partner_host_removed` OK), the
    Seat Offered option, the eight event templates, the action-history
    types (marketing page C21) and the Marketing Admin Role's funder read.
    **Event reminder emails ON** (Doug, option A, 11-03-26): it needed
    v0.303.2 — the worker read the switch only at start-up, and its event
    emails required the web-only `SESSION_SECRET` — plus *Events & Webinars*
    set On in System Settings so the worker has the switch; the worker
    logged `event reminders enabled` at 06:31 UTC. Production held no event
    registrations, so the two 10-19-26 test ones are gone (step 8-1 closed).
    Still owed: confirmations and the redirect, with Zoom (D3-1, D3-2);
    Boston.
    **Closing state 10-26-26 11:58 (session ended for a reboot; everything pushed,
    production v0.289.0):** the test is complete; D3 confirmation built dark
    (v0.277.0, live pass owed); D2 Follow-up tab, consent-over-false and
    search-by-name built and live; durations on both CRMs. Owed, in order:
    the confirmation's in-person live pass on crm-test, Track C with real
    Zoom (then the online half), production's confirmation plan + seed +
    switch, Boston, then the redirect once Doug lifts the hold. Doug's open
    decisions: the five-week series as one event or five; the Holiday Social
    Internal or Public; the presenter title / photo / topic data points.
    Kickoff for the next session: `prompts/events-session-2026-10-26.md`.
    **Track C started 11-12-26 (Doug configuring Zoom):** step page
    https://claude.ai/artifact/Rq3SffAdijgpbWvAijspWB (crm-test, sections A to G:
    the Server-to-Server OAuth app, `scripts/probe_zoom.py`, the `/setup`
    values, a test webinar created, registered for, moved and cancelled).
    `EVENTS-SETUP.md` § 5 rewritten to match (revision 1.1). No result
    reported yet; the six scope names are unconfirmed until the probe passes.
    **THE TEST IS COMPLETE — 10-19-26 00:51.** Every section of the runbook
    (https://claude.ai/artifact/Dkbb1t7MKFb9vnjabpcyMc, rev 2.2) ran on
    production 10-18/19-26 and matched after the corrections below; the
    three test registrations are removed (Doug also removed his 09-15-26
    training-webinar one), the receipts stay by design, the contact is
    intact, and production's programme page carries the website's seven
    sessions, twelve recordings and six presenter cards. **What the test
    settled:** Track F F1 and F4 are on production (CRM, grants, switch, a
    real non-admin pass); the duration list has its three new lengths; the
    library matches the playlists; capture, delivery, the near-duplicate
    hold, discard with its receipt write-through, the portal rail and member
    page, the Registrants tab and counts all work on production data.
    **Fixed on the way:** v0.264.3 (the applier takes integer options; the
    editor reads Duration from the CRM) and v0.264.4 (a registered sign-up
    form locks). **Owed before the redirect, in order:** (1) ~~**Track D D3,
    the confirmation email**~~ **BUILT 10-22-26 13:32 as v0.277.0, dark behind
    `EVENTS_CONFIRMATIONS`** (rulings D3-1/D3-2; design
    `prds/events/CBM_Events_Confirmation_Email_Design.md`; the eight templates
    seeded on crm-test, `Seat Offered` applied on crm-test; owed: the live
    pass of design § 10 on crm-test, production's plan + seed + switch, and
    the online half with Track C); (2) ~~a **ruling on consent**~~ **RULED and BUILT 10-22-26 22:46 (v0.278.4):**
    a ticked consent or opt-in box sets `true` over a stored `false`, never
    the reverse, on every public door (`find_create_or_fill(true_wins=…)`); (3) ~~the
    **Zoom question for webinars**~~ **RULED 10-22-26 12:55 (D3-1):** an online Public
    event is not shown or open for registration until its Join URL exists,
    which Zoom fills once Track C is on; no hand-pasted link on Public events.
    Until Track C, our page offers in-person events only and the website keeps
    the webinars; the two webinars shown on production today fall under the
    rule when it ships; (4) ~~**Submission Admin search by
    name**~~ **BUILT 10-25-26 11:24 (v0.283.1):** the search box matches the submitter's
    name and company; (5) Doug's
    decisions on the **five-week series** (one event or five — check-in is
    per event) and whether the **Holiday Social** should be Internal;
    (6) data: three mentors' `mentorTitle` is a tagline, Cindie Pacheco's
    profile has no photo or biography, Board Fundraising lacks the
    Industry-Specific topic and the 10-22 AI webinar has none; (7) Boston
    takes F1/F4/durations with its release; (8) the redirect itself
    (Track A, A8), in a few weeks by the 10-09-26 ruling.
    **Section 2 DONE on production 10-18-26 23:30–23:40 (Doug, from the web
    container; verified from here 10-18-26 23:43 as the org key):** `CEventPresenter`
    created with its five fields and two links and readable by the API key
    (200), the four role grants read back, `CEvent.topics` created and
    eleven events' single topic copied into it, `CEvent.duration` now offers
    4500/5400/12600, the two recordings imported unshown (13 events in all).
    The conformance check's `exit=1` is the five event email templates Track
    D still owes (`EventReminder` …), pre-existing; nothing else moved (the
    "before" run, step 2, was skipped, so this is read from the findings,
    not a diff). **Sections 3 and 4 DONE 10-18/19-26 (Doug as his regular login; read
    back from here 10-19-26 00:16 as the org key):** the seven sessions saved with
    the right Cleveland times (stored UTC: 23:00 for 7:00 PM, 16:00 for
    12:00 PM), the three new lengths used (1h 15m ×2, 1h 30m, 3h 30m), all
    Public / This chapter with slugs; the public calendar answers seven
    cards and the library twelve, both imports shown with their topics; six
    presenter entries over four events, one Contact per person (Andrew
    Ciszczon on two events, no duplicate), photo routes 200 as a visitor,
    the series page 200 with three cards. Two entry misses, not defects:
    *Get Your Board Fundraising* carries only Finance & Accounting
    (Industry-Specific not ticked) and the 10-22 *AI for Small Business*
    webinar carries no topic. One data point for Doug: the card's title
    line copies `CMentorProfile.mentorTitle`, which three mentors use as a
    tagline (Sue Marrone's reads like a workshop blurb, CiCi Caver's is an
    industry list) and Cindie Pacheco's profile has no photo and no
    biography — edit the card, or the profile. **Section 5 DONE 10-19-26 00:19–00:23 (verified from the database and
    the CRM 10-19-26 00:34):** four event-registration rows captured (two Completed
    and auto-closed, two Held-Duplicate — the deliberate repeat on the
    series and a second submission on the marketing webinar), four receipts
    written, two `CEventRegistration` rows source Online. **The registrant is
    Douglas Bower, not "Test Registrant"**: the email Doug typed is on his own
    contact, and a known email never makes a second contact (by design) — so
    the clean-up removes the two registrations and the four receipts and
    never the contact (runbook rev 2.1). **Finding for a fix:** Submission
    Admin's search box matches the form, email, statuses, reference and
    activity but **not the submitter's name** (`ops/frontend/app.js`
    `matchesSearch`), which is why step 6-6's "Registrant" found nothing;
    the step now searches `event-registration`. **Sections 6 and 7 DONE 10-19-26 00:39** (read back from the database and
    the CRM): the two held rows discarded by `doug.bower@cbmentors.org` with
    the reason, and **the discard reached their receipts** (two
    `CIntakeSubmission` rows now read Discarded, two Completed); the two
    registrations stand on Douglas Bower, source Online; no new contact.
    **Finding (b) for a ruling:** the consent ticked on a public registration
    is written through the null-fill, so an EXISTING contact whose opt-in and
    consent booleans are already `false` keeps `false` — Doug's own contact
    reads opt-in false after a ticked registration. A ticked consent is
    time-stamped evidence and arguably should set `true` over `false`
    (never the reverse); `forms/event_registration/orchestrator._contact_payload`
    plus `core/crm_upsert.find_create_or_fill`. v0.264.4 (the form lock) live
    on production 10-19-26 00:37. **Section 8, 10-19-26 00:45:** the four receipts Doug removed in the CRM were
    **recreated by the receipt sweep at 04:40 UTC** (two Completed, two
    Discarded) — by design, a receipt follows the application's row, which
    is never deleted — so step 8-2 is withdrawn (runbook rev 2.2) and the
    receipts stay as the test's record. **The two registrations dated
    10-19-26 on Douglas Bower were still present (deleted=false, read as the
    administrator 10-19-26 00:45)**: step 8-1 is owed again. The contact is intact,
    no test contact exists, 20 events, 6 presenter entries, the public page
    7 cards and 12 recordings.
    **State 10-18-26 23:22: the step page was rebuilt to the 10-17-26 step standard
    (rev 2.0, done boxes, every value pre-filled from reads) and now carries
    the whole job**: the Track F production apply (#39, #41 — their Sunday
    page is superseded by section 2 here), the new duration choices
    (`scripts/plans/cevent-duration-options.json`, fingerprint `47e42699f2d3`,
    applied on crm-test 10-18-26 23:25; the editor reads the list from the
    CRM since v0.264.3), the two recordings the playlists hold and the CRM
    does not (import dry run from the production container 10-18-26 23:05:
    15 items, 13 in the CRM, 2 to import), the website's **seven** sessions
    (its feed 10-18-26 23:01 — four more than on 10-09-26: Take the Guesswork
    Out of Marketing 10-20, AI for Small Business 10-22 virtual and 11-18 in
    person, the 2026 Holiday Social 12-09) with their presenters (all five
    named on the website are production Mentor contacts with profiles), the
    side-by-side, three registrations, the staff views, Claude's CRM
    read-back and the clean-up. Read from the container the same night:
    **the Track F apply has NOT run on production** (`topics` absent,
    `CEventPresenter` 404), the public calendar holds 0 upcoming events, the
    non-admin account is Doug's own regular login. **Prerequisite: v0.264.3
    pushed** (committed `61075cb`, the applier's integer-option fix). Nothing
    on the page has run.
    Original entry (Doug's ruling 10-09-26: *"We are not planning on modifying the production
    web site for a few weeks. We want to test the events functionality to be
    sure it works and has all current data before we proceed."*). The redirect
    (Track A, A8) waits; the test runs on **production**, approved 10-09-26,
    because that is where the data and the roles are and crm-test wipes itself
    nightly. **Step page written 10-09-26 17:05:**
    https://claude.ai/artifact/Dkbb1t7MKFb9vnjabpcyMc (private, *Events
    Production Test*, rev 1.0): a console check that the Sunday CRM change
    landed and the YouTube import dry run (the library is complete when it
    prints `0 to import`); the three sessions the website lists today created
    in Event Administration as a real non-admin (Business LaunchPad 5-Part
    Weekly Series 10-19 7:00 PM in person at Westlake Porter Public Library;
    Get Your Board Fundraising 10-21 12:00 PM; Is Starting a Nonprofit Right
    for You? 11-18 12:00 PM — read from the live site's Apps Script feed
    10-09-26); the public page side by side with the website; one registration
    through the Sign Up dialog, a second for another session, a repeat of the
    first that the near-duplicate hold should catch; the Registrants tab,
    Submission Admin and the portal rail; the CRM records; the test registrant
    removed, the three sessions kept. **Runs after the Sunday page**
    (#39/#41). Verified from here 10-09-26 16:52: production's public calendar
    holds **0** upcoming events and the library 10 recordings; the website's
    feed holds the three above.
    **Two findings while writing the page, both to settle before the redirect:**
    (a) **both public sign-up doors tell the visitor "Check your email for the
    confirmation" and nothing is sent** — the only email a registration
    triggers is Zoom's (off everywhere) and the confirmation email is Track D
    D3, not built. Either D3 lands first or the wording changes; recommend D3.
    (b) **the Duration list has no 75- or 90-minute choice** (5, 10, 15, 30,
    45 min, 1, 2, 3 h — `CEvent.duration.options` on crm-test 10-09-26, the
    same list the shared control defaults to), and both live webinars run
    75 minutes; the test enters them as 1 hour. Fix is a one-line CRM plan
    adding 4500 and 5400 to the field's options, at a Sunday slot.
    **Decision for Doug:** the five-week in-person series is one entry on the
    website and one event on the page; check-in and attendance are per
    event, so five sessions in one record means one check-in list for the
    series. One event per session (five, each with its presenter) is the
    alternative; recommend it once the test has run, not before.
    Also open from the plan: during the parallel weeks a visitor who registers
    on our page for a **webinar** gets no Zoom join link (Zoom is off), so
    the website keeps taking registrations until the redirect.

34. **The worker reads its mail switches only at start-up, from the
    environment** (found 2026-09-23, reviewing the deployment guide before the
    first real chapter). `worker.py` decides `inbound_on` (the info@ poller) and
    `comms_store` (Gmail sync) around lines 300–318, before the `/setup`
    override layer is loaded at ~399, and never re-evaluates them. So
    `GMAIL_SYNC` / `OPS_MAILBOX` set at `/setup` never start either loop on the
    worker, restart or not — while `/setup` shows them as in force. Cleveland
    never saw it because both overlays set both as environment variables.
    **Worked around for chapters, not fixed:** `scripts/rehearsal/render_spec.py`
    now puts every Google and mail setting in the spec, and guide steps
    11.14–11.18 confirm at `/setup` rather than set there. The real fix is to load
    the boot overrides before those decisions (as `core/boot_overrides.load_at_boot`
    does for the web process) or to re-evaluate them on each settings refresh —
    a runtime change, so it ships dark and is reviewed on crm-test first. Until
    then, `/setup` should not offer these two as live-editable on the worker.
    **Related, owed:** Lakeside's `APP_ENCRYPTION_KEY` was minted by the old
    `render_spec.py` as `secrets.token_urlsafe(32)`, which is not a Fernet key
    (inferred from the script, not checked on the deployment). If so, Lakeside's
    `/setup` refuses every secret. Nothing is stored encrypted there, so it can
    be replaced with a valid key without loss.

31. **A settings-store test reads the developer's own `.env`** (found
    2026-09-13). `tests/test_settings_store_pg.py::test_override_round_trip_and_
    history` asserts the override history is exactly `["30", "25"]`; with a real
    `.env` present it sees the entries the surrounding tests wrote and fails.
    **Reproduced on v0.228.1**, so it predates the v0.229.0 store change and is
    not caused by it. Invisible in normal runs — the whole file is skipped
    without `TEST_DATABASE_URL` — which is exactly why it rotted unnoticed.
    Same class as the playlist test repaired in v0.225.1. Fix is to scope the
    assertion to the key under test rather than the whole history table.


29. **Cleveland's two live apps misreport which promotion they are running**
    (2026-09-13). Production and crm-test both carry `RELEASE_TAG=v0.217.0` in
    their overlays while running 0.226.0, so `/healthz` names a promotion six
    releases old — the exact "previous promotion as if it were the new one"
    failure the two stamps exist to prevent. **v0.228.0 changes what fixing it
    means**: the tag now travels in `release-tag.txt` and an environment
    variable overrides it, so the overlay line is no longer a thing to refresh
    but a thing to remove. **The decision is what Cleveland should then
    report.** Both apps track `main` with `deploy_on_push` on, so once the
    variable is gone they report `releaseTag: null` except at a cut commit —
    which is honest (continuous deployment is not a named promotion) but is a
    change from what the fleet console was told to expect. The alternative is
    to move Cleveland onto the `release` branch, which is the "take
    `deploy_on_push` off Cleveland's three apps once the train is trusted" step
    Phase 2 already owes and is a larger change than a stamp fix. Doug's call;
    nothing is broken while it waits, beyond the misreport itself.
    `scripts/set_updates_policy.py <app-id> --status` shows the current state
    of any of the three.

28. **Three Cleveland defects the Lakeside dress rehearsal found** (2026-08-31).
    All three surfaced while standing a throwaway chapter instance up from
    crm-test's configuration
    (`prds/chapter-network/rehearsal-2026-08-31/coverage-record.md`); none is
    chapter work.

    - **Two visible "CBM" strings on the public client-intake form** — the
      served page for a non-Cleveland deployment still reads *"How did you hear
      about CBM?"* and *"I consent to receive marketing communication from
      CBM."* Phase 0 treated `CBM` as an identifier; these two are content an
      applicant reads. Sweep them into `{{org}}` (or a neutral phrasing) and
      extend `tests/test_shared_branding.py` to catch a bare `CBM` inside
      visible text. Ten CRM field *labels* carry it too (*CBM Email*, *CBM
      Client*, …) — a CRM-side question, noted in the chapter record, not here.
    - **`Analytics Admin Team` has no role attached on crm-test** (nor does
      System Administration Team). A user whose only team is Analytics Admin
      holds no CRM read grant at all; Cleveland's analytics users happen to sit
      in other teams too. Decide what the role should be and attach it on both
      CRMs.
    - **The `crm.config` structural-admin account on crm-test does not survive
      the nightly reset.** Created 2026-08-27 for the `espo-crm-changes` skill;
      users reset unless re-baselined (`SANDBOX-RESET.md`), and its login is
      refused today. ~~Recreate it and re-baseline~~ — **recreated 2026-09-07**
      without an admin login, from inside the container: a PHP script run by
      `docker exec -u www-data espocrm php` bootstraps EspoCRM's `Application`,
      creates the `admin`-type user and hashes a password minted on the droplet
      (the skill's `SETUP.md` has the recipe). Login verified (`whoami`: all
      five probes 200). **Re-baselined the same evening** (seeder re-run →
      `purge-deleted --apply` → `baseline --apply`, golden captured
      2026-09-07 23:31 UTC), so the account now survives the 04:00 UTC reset.
      Closed.
    - **The roles standard's crm-test capture is stale** (2026-09-07). A
      database re-read of `role` / `team` / `role_team` — saved as
      `prds/chapter-network/roles-standard/crmtest-capture-2026-09-07/`, the
      2026-08-31 rehearsal record left untouched — differs from the 08-31
      capture in ~60 cells across eight roles, only one of which is the User
      grant above. Several are the differences doc's "production wins" rulings
      having been applied (`ClientMentorIntakeRole.User`, `OpenApi`,
      `Partner Manager Role.Team`); others are not obviously ruled
      (`Mentor Role.CConversation` read all → own, `CCommunication` create
      no → yes, `Mentor Administration Role.auditPermission` yes → not-set,
      `Standard User` field locks dropped). Teams and attachments are
      identical. **Owed: Doug rules which side is right, cell by cell**, before
      the standard is re-captured or applied anywhere.
    - **The Client Assignment Role cannot assign a mentor on its own**
      (found 2026-09-07 on Lakeside; fixed there the same day). Assigning writes
      the mentor's login User into `CEngagement.assignedUsers` (and the same
      list on the Contact, CClientProfile and Account), and EspoCRM's link check
      — identical in 9.3.4 and 10.0.6 — refuses that unless the acting user can
      **read** every User being linked. The role, the only one attached to the
      Client Administration Team, grants nothing on `User`, so a member of that
      team and no other gets `403 No foreign record access for link operation
      (CEngagement:assignedUsers)`. Cleveland never saw it because every Client
      Administration Team member on crm-test is an admin or also on the Mentor
      Team / Mentor Administration Team, whose roles carry User read — Kitty
      Cat passes only through her Mentor Team seat. **Doug's ruling: the role
      becomes self-sufficient — `User: read all, edit own`** (the shape prod's
      `ClientMentorIntakeRole` already has), applied by
      `scripts/migrate_client_assignment_role.py` (idempotent, merge-only,
      dry-run by default). **Lakeside: applied and proven 2026-09-07** — a
      throwaway single-team user read the mentor's User as 403 before and 200
      after, then was deleted. **crm-test: applied and proven the same day**
      (same throwaway-user test, 403 → 200), after `crm.config` was recreated
      from inside the container — `role` is a KEEP table, so the grant itself
      survives the nightly reset. **Owed:** (a) production at the Sunday
      17:00 UTC slot — the step-by-step is
      `client-assignment-role-user-grant-crm-handoff.md` (standing page with
      copy buttons: https://claude.ai/code/artifact/2bc5ad86-efa4-4618-ab0c-43adce3ae882); the
      outside-in proof is `scripts/probe_user_read_grant.py`;
      (b) a ruling on the roles-standard drift the re-read exposed — see
      `prds/chapter-network/roles-standard/crmtest-capture-2026-09-07/`; (c)
      the app-side 403 wording — the user saw a generic "security error", and
      the role name it needs is knowable.

27. **The Email Guide's published copy has drifted from the repo**
    (2026-08-26, found by the first live run of `scripts/publish_docs.py`).
    `email-executive-summary.md` is 6963 characters in the repo against 6682 on
    the site. The manifest already marks it `check_only` — the published copy
    was written for that site's audience — so the checker reports the gap and
    refuses to publish over it. **The decision owed is whether those ~280
    characters are deliberate.** If they are, the entry keeps its note and the
    drift is permanent noise on every run; if they are not, reconcile the two
    and make the entry publishable. `data-model.md` needs no decision: it is
    HTML-authored on the site with PNGs replacing the mermaid blocks, so it
    cannot be compared at all and is synced by hand
    ([[data-model-erd-published]]).

26. **Two live CRM defects the chapter conformance check found** (2026-08-21).
    Both surfaced by the first run of `scripts/preflight_crm.py` against the two
    live instances, and both are Cleveland defects rather than chapter work —
    recorded here so they are not stranded in a planning document. Context:
    `prds/chapter-network/phase-1-crm-config.md` § *Measured, 2026-08-21*.

    - **Production holds `MentorAssignmentNotice` TWICE.** The app looks email
      templates up **by name**, so which of the two a member of staff actually
      sends after an Assign or Reassign is arbitrary, and the two may differ.
      Delete or rename one in the prod CRM, then re-run the check. crm-test holds
      2 templates and prod holds 5, so the two CRMs diverge on templates as well
      as roles — templates are the one surface nothing was watching.
    - **Prod drifts on one managed option list, in ORDER only.**
      `sync_form_options.py` inside the prod container exits 1 on
      `CMentorProfile.howDidYouHearAboutCBM`: the same nine values in a different
      sequence. No value would fail to store; the only effect is the order of a
      dropdown on the volunteer form. Worth noting *why* it has no obvious fix
      today — one static `options.js` serves both deploys, so "which order is
      correct" has no answer until the code is the truth, which is what ruling 4
      in the chapter plan reverses.

    The five `Event*` templates the same run found missing on **both** instances
    are already tracked under item 19 as an events blocker, not duplicated here.

23. **The training sandbox — done, with four residuals** (2026-08-22). crm-test
    now doubles as CBM's training sandbox and release-test environment on top of
    its existing job as the pre-production review gate, and the nightly reset
    that keeps those three from ruining each other is **live in both halves**:
    the CRM at 04:00 UTC (droplet cron) and the app database at 01:00
    America/New_York (the worker, `SANDBOX_NIGHTLY_RESET`). Purged, seeded,
    deepened to 194/194 fields and 62/63 relationships on the showcase records,
    contained (`check_containment.py` reports 0 blocking issues), baseline
    captured and the restore proved end to end. Docs: `SANDBOX-RESET.md`
    (engineers), `training/training-guide.md` (trainers, also published to the docs
    site), `training/demo-records.md` (the data reference).

    What is still owed:

    - **A separate Google Workspace for the test environment** — Doug's
      direction 2026-08-22, deliberately not urgent. Containment today works by
      *preventing* sends; a test tenant would let them happen inside an isolated
      boundary, which is what release-testing calendar, email and mentor
      provisioning actually needs. The six config changes it implies are
      tabulated in `SANDBOX-RESET.md` § *The eventual fix*.
    - **The Submission Admin queue is empty**, so `/ops` demos the screen and
      not the workflow. Filling it means POSTing the public intake forms so the
      whole capture pipeline runs, then re-baselining.
    - **`CActionLog` (94 rows) and the native `Email`/`Document`/`Meeting`/
      `Call`/`Task` entities** are still outside the API key's grants — no
      delete on the first, no read on the rest, so their contents were never
      inspected. The native email tables are truncated on every reset, so
      nothing accumulates, but nobody has looked at what was in them.
    - **Documents have no demo data** and must not get any until the sandbox
      Drive is exercised — that part is now safe (its own shared drive since
      2026-08-22), so this is just work not yet done.

## Smaller follow-ups from the 2026-07-24 partner migration

**Not defects — Doug's ruling 2026-08-16.** The audit that came out of the
company-link work flagged three prod records as incomplete. They are
*accurately* incomplete, and are to be left alone:
- **The Villages- Sheffield** (partner) has no company because **CBM has no
  company for them yet** — not because the link was lost.
- **key Bank** (funder) has no company and no manager assigned because **the
  manager isn't known yet**.
- **Fatherhood Initiative - Cuyahoga County** has no partner manager (item 2
  below), which stays open for a different reason: its crm-test manager has no
  prod mentor profile to point at.

Do not re-raise the first two as data errors, and do not "repair" them — an
empty company on a partner/funder now renders as "—" and is fixable in the app
(v0.198.0) whenever the real information arrives.


2. **Fatherhood Initiative – Cuyahoga County has no partner manager on prod**
   — its crm-test manager (Tom Mendelsohn) has no prod CMentorProfile. Assign
   an owner in Partner Management / the CRM. **Since v0.197.0 this is doable in
   the app**: Partner Management → the record → Details → Partnership panel →
   Edit → *Partner manager*. It still needs a prod `CMentorProfile` to point at,
   so the choice is a different manager or building Tom's prod profile first.
3. **The 3 new prod partner records carry no Team** — the intake API user
   can't read Teams on prod, so the Partner Management Team stamp was skipped
   (Fatherhood Initiative, Global Cleveland, Sea Change + their Accounts). If
   partner-manager visibility relies on team-scope reads, set the team in the
   CRM UI.
4. **Prod "SBA - Cleveland" partner lists Korin Green (ECDI's director, with
   her @ecdi.org email) as its primary contact** — looks misfiled; verify and
   correct in the CRM.
5. **Fatherhood Initiative account's website field holds an email address**
   (`cuyahoga-fatherhood-initiative@jfs.ohio.gov`, copied as-is from
   crm-test) — fix in the CRM UI if wanted.

## Data cleanup

- **Lakeside: two engagements on a mentor profile with no login**
  (2026-10-24). Repairing Jordan Mentor's three-profile fault removed the
  login from `LMentor Mentor1`, whose engagements *Lori Client1* and *Iva
  Brito* now have a mentor nobody can sign in as; the worker's stamp
  reconciliation warns on them every pass (`profilesWithoutUser: 2`).
  Rehearsal data, harmless. Fix when Lakeside is next used: reassign both
  in Client Administration, or give that profile a login. Also noted
  there: the 50 profiles and bbmentors.org users are the Boston HubSpot
  rehearsal load.

- **Nine production partner records have no company linked** (found
  2026-10-11 by the ownership count for #40: 22 of 31 `CPartnerProfile`
  rows carry a `partnerCompanyId`). Not looked into: which nine, whether
  the company exists unlinked, or whether the record is a programme with
  no organisation (Doug's 2026-08-14 ruling allows that). A read-only
  listing first; the Details tab's "+ New company" picker is the repair
  path for any that should have one.

10. **Two prod CBM members have no linked Contact — and one has no mentor
    status** (found 2026-07-28, probing the birthday roster; both CRMs read
    read-only). On **production**:
    - **Sharon Rose** (Active, has a login; profile `6a47dc983b1894ec6`)
    - **Anita Khayat** (**mentorStatus empty**, has a login; profile
      `6a637b874fcd0e913`)

    The Contact is where a member's personal details live, so an unlinked
    profile means no email/phone/address on the member record, `/mentorprofile`
    refuses every Contact-side save (readable 400 before any write), and they
    can never be greeted on their birthday. Both should already read
    **Incomplete** on Mentor Administration's completeness badge. Fix in
    `/mentoradmin`: link their Contact (create one if none exists) — a staff
    save then runs `reconcile_user_links` and stamps the User on both sides.
    Anita's empty `mentorStatus` is a second gap: with no status she is greeted
    on her own birthday but never **announced** to CBM (the announcement is
    limited to current-member statuses) — set her to Active if that's what she
    is. Context: `birthday-greetings.md`.

9. **Intake-receipt redesign — CRM-side finish** (2026-07-27; app arc
   COMPLETE and converged — see the CLAUDE.md Current-status block). Three
   Doug-side items, both CRMs unless noted:
   - **Delete the old `reason` and `status` fields** on Intake Submission in
     Entity Manager (`cintake-submission-redesign.md` §6) — the migration is
     verified on both environments, nothing writes or reads them anymore.
   - The **§7 live pass** when convenient: a test form submission (watch it go
     Received → Completed in Submission Admin AND on the CRM receipt), an
     outside email to info@ (a Held-Email receipt exists in the CRM before
     anyone touches it), and a Discard-with-reason (who/when/why on the
     receipt).
   - Delete the live-probe receipt **ZZTEST `6a66f5b4bbe3805ee`** (crm-test).

7. **Partner Accounts carry a bogus industry sector** (found 2026-07-25).
   `Account.cIndustrySector` used to default to "Agriculture, Forestry, Fishing
   and Hunting", and it stuck on 7 of 8 crm-test partner Accounts — including
   Key Bank and Global Cleveland. The **default is now cleared on both CRMs**
   (verified `default=None` 2026-07-25), so new records are fine, but the
   already-stored values are wrong and now **visible**: v0.153.0 shows the
   company's industry on the partner/funder Overview rail. Doug is correcting
   these by hand in the CRM.

## Other follow-ups

52. **PHP2Shell aftermath (CVE-2026-109618/9, patched 10-22-26).** All five
   PHP servers on DigitalOcean patched by Doug with
   `scripts/patch_php2shell.sh` (runbook
   https://claude.ai/artifact/Jo5zAXQF7HrEHfv3a2RMX4): crm-test and
   production to PHP 8.4.27 / EspoCRM 9.3.10; Boston and Lakeside to PHP
   8.4.27 / EspoCRM 10.0.10; cbm-docs to PHP 8.5.12 / BookStack v26.09.2
   (verified from the site's own header, 12:36). Production's CRM was
   unreachable 39 seconds (16:01:08–16:01:47 UTC); every app recovered
   with no errors in its logs. Follow-ups:
   - **The CRM compose files are now pinned** to `espocrm/espocrm:9.3.10-fpm`
     (Cleveland) and `10.0.10-fpm` (Boston, Lakeside). The bare `fpm` tag is
     EspoCRM 10 — never re-pin Cleveland to it without an EspoCRM 10 ruling.
     A later EspoCRM security release means re-running the script with the
     new tag.
   - **Database dumps left on each CRM server** at
     `/root/pre-php2shell-20261022-*.sql.gz` (production 226 MB, Lakeside
     49 MB, Boston 34 MB, crm-test 1.9 MB), plus
     `docker-compose.yml.pre-php2shell` in `/var/www/espocrm`. They hold
     personal data: delete them once the patched CRMs have run a week.
   - **EspoCRM versions after the upgrade are inferred, not read** on
     production, Boston and Lakeside (the script's version read failed; the
     containers serve normally, which the image allows only after its
     upgrade step). Confirm at Administration → About on each.
   - **Lakeside decision:** it is kept but costs patching like this; tear
     it down if the rehearsal (TASKS R11) is not coming.

6. **Re-save the session whose notes were lost to the pasted-image failure**
   (found 2026-07-24, fixed in v0.148.0). Prod CSession `6a604b7b26efd8e3f`:
   the 04:37 UTC save 500'd in the CRM ("Data too long for column
   'session_notes'" — a pasted image as base64), so those notes never stored.
   After the v0.150.0 deploy, re-enter/re-save the notes — pasting the image
   inline now works (v0.150.0 stores it as a CRM attachment). Live check while
   there: the pasted image dims briefly, then the save succeeds and the image
   renders on the Overview feed, the session view, and in the EspoCRM UI.

## CRM prerequisites outstanding

**Marketing Admin Role: `User` read all, edit own — crm-test DONE 10-22-26,
production DONE 11-03-26 (marketing go-live, step C19), Boston owed** (ruling 78). Without it a marketer can make
only themself a campaign's owner; handing it to a colleague is refused
("read access to the User record this COutreachCampaign links to").
`scripts/migrate_outreach_roles.py` carries the grant (`scripts/outreach_roles.sh`
wraps it). On crm-test the grant was already held when Doug's dry run read
it at 12:50 — inferred, not checked: a parallel session's `--apply` picked up
the uncommitted line from the shared working tree. Live-passed there 12:51
as Mark Marketing (handed to Sharon Rose, unchanged save writes nothing).
Production done 11-03-26 from inside the web container (marketing go-live,
step C19); Boston owed. Marketing Management is dark on Boston, so nothing
breaks there meanwhile.

**`CActionLog.record` cannot point at an event — crm-test DONE 2026-10-07,
production DONE 11-03-26 (marketing go-live, step C21), Boston owed** (found 2026-10-07 in the crm-test web log during
the Phase B pass). Applied on crm-test by `scripts/migrate_actionlog_record_entities.py`
(dry-run by default, idempotent, ships in the image for the production
container), read back, and proven by a probe `CActionLog` row with
`recordType: CEvent` that the CRM accepted and that was then deleted. On
production and Boston: the same script with `--apply` from inside the web
container, at the Sunday slot or any time — it is additive and the app
feature-detects nothing here. The parent link's entity list is
Account, Contact, CEngagement, CMentorProfile, CClientProfile,
CPartnerProfile, CSponsorProfile, CSession — no `CEvent`, no
`CEventRegistration`. So the `CActionLog` half of EVERY Event Administration
action (Event Created / Updated / Sponsors Updated, attendance, check-in) is
refused with *400 Field validation failure, field: record* and logged as a
warning; the stream note half still posts, so the history is on the record
but not in the reporting table. Best-effort by design, so nothing fails for
the user. Fix: add `CEvent` and `CEventRegistration` to the entity list of
`CActionLog.record` on crm-test, production and Boston (Entity Manager →
Action Log → Fields → record → Entities), then confirm one event save stops
logging the warning. Production's entity list is inferred to match.

**Partner sponsorship of events becomes many-to-many, and two campaign
fields** (ruled 2026-10-07; plan: `prds/mailing-list-and-event-sponsorship-plan.md`;
the hand removal of `partnerHost` has its own step page and a data check,
`scripts/check_partner_host_removed.py`, which prints `OK` once the old link is
gone and the new one points both ways
§ 5 Phase A, § 6). `CEvent.partnerProfiles` ↔ `CPartnerProfile.events`
replaces the single `partnerHost` / `hostedEvents` link (removed — metadata
only, the column stays; production's events carry no host today).
`CEvent.noticeCampaignId` and `CEventRegistration.noticeCampaignId`, varchar.
**Handoff: `cevent-partner-sponsorship-crm-handoff.md`. crm-test COMPLETE
2026-10-07** (fields, link, the one demo host carried, verified as the org-wide
key; the hand removal of `partnerHost` done by Doug at 12:05 and confirmed by
`scripts/check_partner_host_removed.py`). Then
production at a Sunday 17:00 UTC slot, then Boston with the release that
carries the code. The application reads neither link until Phase B ships.
**Ruled 2026-10-07:** the Marketing Admin Role gets `read: all` on
`CPartnerProfile` and `CSponsorProfile` — applied on crm-test; production and
Boston owed with their Phase A apply (**production DONE 11-04-26**: Phase A
applied, `partnerHost` removed, check OK, funder read set by
`scripts/migrate_outreach_roles.py`; Boston owed), and the roles standard capture
(`prds/chapter-network/roles-standard/prod-capture-2026-08-31.json`) must gain
the two cells when production does, or the conformance check reports crm-test
as drifted.
**Phase C designed 2026-10-07** (plan § 11, `MAILING-SETUP.md`): one
developer application per Constant Contact account per deployment, redirect
address `{APP_BASE_URL}/api/setup/mailing/callback`. **Ruled 2026-10-07:**
crm-test connects to a separate Constant Contact account of its own
(plan § 11.11, option A; runbook § 0a creates it). Nothing of Phase C is
built; Doug's section 0a + 1 of the runbook and the Phase C build can run
in parallel. **2026-10-08: Doug has no access to the organisation's Constant
Contact account yet.** Decided not to defer: crm-test's trial account
(runbook § 0a) and the build need no such access. **Prerequisite for
production's half only:** access to the real account as the
organisation-owned Constant Contact user — production's developer
application, its connection, and the one-time migration all wait on it.
The Phase C build was handed to a separate session on 2026-10-08. **crm-test's
separate Constant Contact account was created by Doug on 2026-10-08**
(runbook § 0a, after its sign-in address was corrected — the vendor's old
developer sign-in page is a 404). **Runbook § 1 done the same evening:**
the TEST developer application exists with the crm-test redirect address,
Authorization Code/Implicit flow and Rotating Refresh Tokens (read back from
its details screen); API key and client secret in Doug's password manager.
**Phase C built 2026-10-09 in the setup session** (§ 11.9 steps 1–3:
v0.243.0 deployed dark to crm-test and production 02:10; v0.244.0, the push
and pull, committed). Next for crm-test: Doug runs runbook §§ 2–4 from the
standing page (the first browser pass, and the first secret ever stored from
/setup on a live deployment). **Live pass 2026-10-09 (Doug, crm-test):** §§ 2–3 passed — the client
secret stored from /setup (the first live secret through that path), Connect
round-tripped, connected as the trial account; § 4 dry run read 0 (correct:
no sandbox Contact was opted in), `scripts/sandbox_mailing_optin.py` ticked
three, the plan listed them, apply created *Event notices* and imported the
three, verified at the vendor. Four of the five inferred shapes answered
correctly (list lookup/create, list members, status read, JSON import);
the fifth (`remove_list_memberships`) runs the first night the reset clears
the ticks. **Still owed:** the pull's unsubscribe path has never run live —
a staff user cannot unsubscribe a contact at the vendor (only Subscribed /
Temporary Hold); proving it needs a real recipient (Doug's own address as a
contact, a test campaign from the trial account, the unsubscribe link
clicked, then the pull dry run). § 11.9 step 4, the one-time migration
script (production only).

**Production's `CEngagement.description` → wysiwyg conversion** (added
2026-08-31) — **DONE 10-11-26 20:32** with the funder-notes conversion (#47
(d)): `scripts/convert_notes_wysiwyg.sh` converted both fields in one run,
and the Client Administration pass as a non-administrator matched. Boston is
owed with #47 (e). It is the switch that turns Client Administration's
Notes column rich on production (the app feature-detects the field's type per
load, so nothing else is needed); crm-test's conversion is done and verified.
The handoff's crm-test commands were verified against that droplet only —
confirm production's paths before running, and repeat the non-admin
Attachment-create check there afterwards, because roles drift between the two
instances.

**The prod CRM's Outbound Emails "From Name" may still say "Cleveland Business
Mentoring"** (with `-ing`). Flagged as a Doug-side item in the v0.131.0
changelog on 2026-07-21 — *"fix to 'Cleveland Business Mentors' in
Administration → Outbound Emails so CRM-native sends match (crm-test is already
correct)"* — but never tracked, so it is unknown whether it was done. Surfaced
again on 2026-08-20 when the same wording turned up in seven places in the app's
own public forms and was ruled a copy bug.

Worth closing for two reasons: it is the name on every **CRM-native** send
(password resets, `sendAccessInfo` welcome emails, workflow notifications),
which the app's `{{org}}` token does not reach; and under the chapter
architecture it is one of the database-half rows the config applier will have to
own (plan § *CRM configuration as a build artifact*). **Check first** — this may
already be fixed.

*(Moved here from CLAUDE.md 2026-07-28 during the CLAUDE.md slim-down. Each is a
CRM-side build/grant the app already feature-detects or degrades around — none
block a deploy.)*

24. **The grant entities — `CGrant`, `CGrantDeliverable`, `CGrantReport`**
    (2026-08-23, IN PROGRESS, and **the first attempt needs redoing**). The
    three entities on crm-test are named **`CCGrant` / `CCGrantDeliverable` /
    `CCGrantReport`** — EspoCRM prepends the `C` itself, and the handoff told
    Doug to type `CGrant`. All three are bare BasePlus shells (stock fields
    only, no custom fields, no links, no records), so **delete and recreate is
    clean** — handoff §0/§2. Type `Grant`, not `CGrant`.

    **`GRANT-CRM-FIX-RUNBOOK.md` is the ordered sequence to follow** — delete,
    rebuild, verify, grant roles, check in the app. State re-read live
    2026-08-24 04:23 UTC: still the three bare `CCGrant*` shells, zero records
    (the 04:00 reset truncated their tables), nothing else built.

    Worth knowing for planning: the reset log shows it truncates records and
    then **rebuilds the schema from live custom metadata**, so entity/field/link
    definitions SURVIVE the nightly reset — only records inside them go. The
    schema can be built any evening; test records cannot outlive the night.

    Either build path works: the rewritten handoff has per-field steps and a
    box-by-box table per link, or `scripts/migrate_grant_schema.py --apply` does
    §3–§5 through the API with no dialog involved (dry-run by default, and it
    verifies each link's direction afterwards). Role grants stay a UI step
    either way. Full build spec, in Entity Manager vocabulary and with each Create
    Link dialog step in its correctly-inverted box:
    **`cgrant-entities-crm-handoff.md`**. Six links —
    `CGrant.sponsorProfile`, `deliverables`, `reports`, `CContribution.grant`,
    `CGrant.fundedEngagements` ↔ `CEngagement`, `grantManager` — plus Sponsor
    Management Team create/read(All)/edit and **no delete** on all three.
    crm-test first, then prod, with an enum-option parity check between them.

    Two fields were added to the handoff *after* Doug began, because building
    the app side surfaced the need: **`CGrantDeliverable.currentValue` and
    `.currentNote`** — manual measurement has nowhere to record progress before
    the reporting engine exists, so without them a deliverable can state a
    target and never show how it is doing. Also changed there:
    `deliverableStatus` and `nextReportDue` should stay **editable**, not
    read-only.

    The app degrades cleanly against any subset of this: `grants_available()`
    fails closed, and every field is filtered against live metadata before it is
    served, so a missing or differently-named field simply drops out of both the
    form and the whitelist. Nothing is blocked; the tab just says the entities
    aren't built yet.

25. **`CRating` — the rating engine's one entity** (2026-08-23, not started).
    Spec: **`crating-entity-crm-handoff.md`**. One entity plus three links, and
    the role grants carry a rule rather than a preference: **Mentor Team reads
    its own with NO edit and NO delete** — the person being rated can never
    alter or remove a response about themselves. Mentor Administration reads all
    and edits (that is how an abusive comment gets redacted); the org-wide API
    key creates (the respondent is a client or attendee with no CRM identity).

    §2.3 (the `parent` link letting a rating point at a session *or* an event)
    is the one step written without being able to read the dialog — it names the
    metadata that must result and gives a two-ordinary-links fallback. Take the
    fallback rather than fighting the dialog, and say which way it went.

11. **`Held-Duplicate` AND `Held-Company` options on
    `CIntakeSubmission.intakeStatus`** — **crm-test DONE 2026-10-07** through
    the applier (`crm-plans/intake-status-held-options.json`, fingerprint
    a2e87df8d798, read back from metadata and seen by the org API key).
    **Production owed** at a Sunday 17:00 UTC slot: the same plan file, run
    from inside the prod web container per the runbook. Handoffs for the
    manual route: `cintake-submission-duplicate-status.md`,
    `cintake-submission-company-status.md`. Two notes: (a) since v0.238.1 the
    receipt engine re-reads the option list within a minute of a miss, so a
    running web/worker picks a new option up with no restart (before that it
    read the list once per process); (b) the live enum carries a stray
    empty-string option `""` from before, left alone.
12. **prod Mentor Role: `CMentorProfile` edit = `all`** — crm-test has it, prod
    has `own`, which 403s "+ Add CBM contact" (co-mentor linking) for every
    non-admin mentor. v0.174.0 added an app-side admin escalation as the second
    layer, but Doug ruled fix both sides.
13. **prod sponsor-team role: `CContribution` create / read(All) / edit, NO
    delete** — done on crm-test 2026-07-21, still TO DO on prod before the
    Contributions tab is used there. Eyeball enum parity while in the CRM.
14. **`documentsFolderUrl`** (CEngagement + Contact) — handoff
    `documentsfolderurl-crm-field.md`. DOC-08 write-back is feature-detected and
    inert until it exists.
15. **prod field parity with crm-test** — confirm these exist on production
    (each is feature-detected, so the feature simply stays dark until then):
    `CSession.sessionAiSummary` (`csession-ai-summary-field.md`),
    `CMentorProfile.preferredMeetingProvider` + `zoomPersonalLink`
    (`cmentorprofile-meeting-fields.md`), `CEngagement.lastContactDate`
    (`clastcontactdate-field.md`).
16. **Partner / Funder domains on prod** — the `Partner Management Team` and
    `Sponsor Management Team` roles need the profile entity readable at **team**
    scope, existing records backfilled with the team, and the intake API role
    granted **Team read** AND **Assignment Permission = all** (until then the
    intake team-stamp is skipped with a WARNING — and with Team read but no
    assignment permission it is *refused*, 403 "Assignment failure", failing
    the whole partner/sponsor create: exactly what crm-test did on 2026-10-07
    after the roles standard gave it Team read. Grant both together). Same list for the session-tool CRM prereqs generally: `CSession`
    create + read-own/edit-own, `assignedUsers` enabled on `CSession`, and the
    `CSession` name formula must be **keep-if-present**.
19. **Meet transcripts — three Google-side changes, none done** (re-probed
    2026-07-27: a delegated token minted fine for `calendar.events` but was
    rejected `unauthorized_client` for `meetings.space.created`, so the DWD scope
    is definitely still missing): (a) Admin console → Meet video settings →
    Transcription ON for the OU; (b) add `meetings.space.created` to the service
    account's DWD row (the field REPLACES — keep the existing scopes; client id
    109317126943210877831); (c) enable the **Meet REST API** in GCP project
    `espcrm-498315`. **Do NOT set `MEET_TRANSCRIPTS=true` before (b) exists** —
    every Scheduled-session save would show mentors a "transcription failed"
    notice. Re-probe recipe + the local SA key path are in
    `csession-transcript-fields.md`.

22. **One prod Gmail message can never be ingested** (gmail id
    `19f298a147e3ba38`). Its subject trips `CConversation.name`'s
    `$noBadCharacters` validation pattern, which exists on both CRMs. The
    field-length half of this class was fixed CRM-side (widened 255→500) and a
    resync recovered the other 7 messages; this one remains. The fix would be
    app-side subject sanitizing on conversation create — deliberately not built,
    since it is a single message. It now surfaces as a dead-letter alert rather
    than silent loss ([[prod-ccommunication-field-length-drift]]).

## Live verification owed

55. **Company website rules — live cases owed** (v0.236.0, v0.237.0,
    2026-10-07; moved here from `CLAUDE.md` "Current status" 10-20-26).
    Both verified by tests only. (a) v0.237.0: "+ Add partner" on crm-test
    for a company whose name exists with another website — expect the
    refusal message naming the existing company. (b) v0.236.0: a funder's
    company submits the partner form on crm-test — expect `cCompanyType`
    to read `Sponsor, Partner` afterwards.

56. **Performance review fixes — live checks owed** (v0.245.0–v0.248.0,
    2026-10-09; moved here from `CLAUDE.md` "Current status" 10-20-26).
    Verified by tests and local timings only. (a) v0.248.0 receipt sweep:
    the first production sweep's summary line after deploy — `updated`
    near 0, and `differing keys:` names whatever still differs (the fix is
    inferred until then). (b) v0.247.0 Gmail scopes: the production worker
    log shows "scopes reused" at debug, one "scopes rebuilt (…)" an hour,
    and the CRM calls per pass falling from about 400 to single figures.
    (c) v0.246.0 metadata cache: a record page's CRM-call count drops on a
    second open within a minute. (d) v0.245.0 connection pool: the same
    pages on crm-test feel faster and the worker log still reaches its
    Gmail passes.

41. **Topics on events (v0.242.0, Track F F1) — live pass DONE on crm-test 10-09-26; production and Boston owed.**
    *10-18-26 23:22: production's apply is section 2 of the Events Production Test page (#42); read from the container 10-18-26 23:05, `CEvent.topics` is still absent.* **PRODUCTION CRM DONE 10-18-26 23:3x** (plan `1a404fc9c337` applied and verified; the copy wrote eleven events, read back as the org key). The non-admin pass done 10-18/19-26 (seven events saved with topics as Doug's regular login). **Production complete.** Boston still owed.
    Doug's ruling 10-08-26: no user-entered topic; an event carries several
    curated topics (`CEvent.topics`, multiEnum). Feature-detected, no switch.
    **crm-test's CRM side is done 10-09-26 03:34 UTC**: `scripts/plans/
    cevent-topics.json` applied by the shipped applier (fingerprint
    `1a404fc9c337`) and read back as the org key; `scripts/migrate_event_topics.py`
    run (dry run, then apply). **The nightly reset empties crm-test's
    `topics` values** (column rebuilt from files, rows restored from the
    snapshot), so the copy is re-run from the repository before a pass.
    **Live pass done 10-09-26 03:50–03:59 UTC by Doug as Mark Marketing** from the
    step page below — every step matched (verified in the web log: the three saves answered 200 at 03:51, 03:52 and 03:53 UTC (AI Tools for Small Business, Reading Your Own Financials, Pricing for Profit), the library read with each of the two topic filters 200, the event page 200 at 03:58, no 4xx or 5xx in the window; the CRM read-back was lost to the 04:00 UTC reset, which ran one minute before it). One step of the page was
    wrong, not the feature: a library card's title plays the recording by
    design, so the eyebrow check opens the event page by address (rev 1.1).
    ~~Owed: (a)~~ Done: (a) the **live pass as Mark Marketing** from the step page
    https://claude.ai/artifact/Me5JXig7rzCzy9c6RwvMNi (private, written 10-08-26;
    crm-test reported v0.242.0 at 23:47 on 10-08-26, so it can run): Topics as a tick list where Topic
    stood, no way to type one, two topics saved and shown on the Overview
    and as two grid chips, a recording with two topics offered under both in
    the public library and found by either, its page's eyebrow naming both,
    an event with no topic still saving. (b) **Production** at a Sunday slot
    from inside the web container: the plan, then the copy (ten published
    recordings expected) — folded into the Sunday step page
    https://claude.ai/artifact/1KzCM3LbjyvGWp4k2BXP23 (rev 2.0, *Track F Production
    Apply*: section 2 steps 11–15, section 5, section 6 step 4). (c) **Boston** with its next release. Design:
    `prds/events/CBM_Events_Topics_Design.md`; handoff
    `cevent-topics-crm-handoff.md`.

39. **Presenters on events (v0.241.0 / v0.241.1, Track F F4) — live pass DONE
    on crm-test; production and Boston CRM owed.** *10-18-26 23:22: production's
    apply is now section 2 of the Events Production Test page (#42), which
    supersedes the Track F Production Apply page; read from the container
    10-18-26 23:05, `CEventPresenter` still answers 404.* **PRODUCTION CRM DONE 10-18-26 23:3x** (plan `5a78484e6b9c` applied and verified, role script applied and read back, API key lists `CEventPresenter` 200); the switch and the non-admin pass DONE 10-18/19-26 (six presenter entries on four production events as Doug's regular login). **Production complete.** Boston still owed. The code ships off
    (`EVENT_PRESENTERS`) and feature-detected. **crm-test's CRM side is
    complete 2026-10-08** (`scripts/plans/cevent-presenters.json` applied and
    read back; `scripts/migrate_presenter_roles.py` applied — Contact create +
    read, mentor-profile read, the new entity, **Assignment Permission `all`**;
    org key reads `CEventPresenter`). **Live pass done 2026-10-08 21:10–22:27
    by Doug as Mark Marketing (Marketing Admin Team, non-admin) and Joe Mentor**,
    from the step pages https://claude.ai/artifact/RrS6SvEtMFNx2dTPckPkaZ and
    https://claude.ai/artifact/Pb5RFr7k5Rn2nzWCn7UpQK (private); every step
    confirmed by Doug and by the server log and a CRM read: mentor copy of
    biography, title and photo; photo replaced on the event only (profile
    untouched); guest created once, typed Presenter, created by Mark; duplicate
    refused; reorder; remove; the same guest reused on a second event with no
    second Contact; both event pages with the cards and the photo routes; the
    cross-event photo 404; the switch on and off. **Two defects found and
    fixed by the pass:** the role needed Assignment Permission `all` (applied,
    script updated — a role that creates a record the app leaves unassigned
    needs it), and a new guest's typed title was lost because `Contact.title`
    is a read-only mirror of the account-contact role (v0.241.1, title copied
    onto the entry — pushed 2026-10-08 22:34, all three apps report 0.241.1). Owed: (b) **Production**: plan
    + role script at a Sunday slot (`cevent-presenters-crm-handoff.md` § 5),
    then the switch at `/setup` — **step page written 10-08-26 (rev 2.0 on 10-09 also carries #41's topics steps; titled *Track F Production Apply*):**
    https://claude.ai/artifact/1KzCM3LbjyvGWp4k2BXP23 (private; console commands with
    expected output, the switch, a non-admin pass on two unticked check
    events, the CRM reads, the clean-up). **Prerequisite: production on
    v0.241.2**, the build that ships the applier (`scripts/apply_crm_plan.py`;
    the skill's copy under `.claude/` was never in a container) — **pushed
    10-08-26 23:05; production and crm-test reported 0.241.2 at 23:07.** The
    page can run at the Sunday slot. (c) **Boston** with its next release. (d) The
    bare `CEvent.presenters` link is unused and still present on every CRM;
    removing it is a separate human decision. (e) **Design follow-up for
    Doug:** a guest's title and company live on each event's entry and do not
    carry to a second event (the Contact holds neither) — decide whether a
    second add should copy from the person's latest entry. (f) Still owed
    from the pass: the wording of the red message when the event save was
    refused twice at step 3.18 (01:13) before succeeding; the server logged
    only the two 400s. Design: `prds/events/CBM_Events_Presenters_Design.md`
    (§ 11 as-built). Next-session kickoff: `prompts/track-f-session-2026-10-08.md`.

38. ~~**An Internal event's join link cannot be set in Event Administration**~~
    **Built 2026-10-07 as v0.240.0** — `virtualMeetingUrl` carries
    `editable_when=("audience", ("Internal",))`: the editor shows a Join URL
    box under Place & capacity for an Internal event, and `_writable` accepts
    the value only when the record as saved is Internal (a Public event's
    posted-back value is dropped, never written over Zoom's). Verified by
    tests only; the live case is an Internal event on crm-test, Join URL typed,
    Join online shown on the member page. Original finding, kept for the
    record: (found 2026-09-30 while writing the F5 live pass). `virtualMeetingUrl`
    ("Join URL") is app-managed in `events/config.EVENT_FIELDS` — Zoom sync
    fills it, and Zoom is for Public events only (D2 of the F2/F3 design). So
    the F5 join-link rule (design § 5, decision D2) can only ever fire for a
    link someone typed into the CRM record by hand; the staff guide today says
    "paste your own meeting link into its description", which the member page
    renders as prose, not as a **Join online** fact. Decision for Doug: make
    the Join URL editable in the editor for Internal events (Zoom keeps owning
    it for Public ones), or drop D2's fact and rely on the description.
    **Ruled by Doug 2026-10-07 (on Claude's recommendation): the Join URL
    becomes editable in Event Administration for Internal events only;** it
    stays read-only for Public events, where Zoom owns it and would overwrite a
    typed value the day it is switched on. Build owed: one conditional field in
    `events/config.EVENT_FIELDS` (app-managed unless audience is Internal), the
    write whitelist to match, a guide line in `event-administration.md`, and
    the staff guide's "paste your own meeting link into its description" line
    replaced. ~~Not yet built.~~ Built.

37. ~~**The portal events rail and member page (v0.235.0, F5) — built dark,
    never seen.**~~ **Live pass done 2026-10-07** by Doug on crm-test as Joe
    Mentor (Mentor Team only) and Mark Marketing (Marketing Admin Team), from
    the step page https://claude.ai/artifact/47kkLsCn5xTSDK56akg9W1 (private):
    the rail beside the tiles with no width cap, the 30-day fold, both switches
    surviving a sign-out and a second browser, Register from a row and from the
    page with the one-line confirmation, Cancel, the member page's graphic and
    its registered/unregistered states, a signed-out deep link signing in and
    landing on the event, a made-up id and a team-limited event both answering
    "That event could not be found", the Team mark for the inside account, and
    `CEventRegistration` source `Portal` — every step matched. **One defect
    found and fixed (v0.239.1, committed, not pushed):** the member page blamed
    the public-pages switch for a Public event that merely had no slug
    (crm-test's seeded webinar; saving it in Event Administration gave it one).
    **The phone strip was NOT exercised on crm-test** — the first version of
    that step sent Doug into Chrome's developer tools and he stopped; it was
    verified instead in a stub harness at 390px (strip shown reading "Next: …
    · 2 more", panel hidden, no horizontal scroll, tap opens the rows and the
    fold line, tap closes) and at 1400px (no strip, two columns, `max-width:
    none`). **Switched on in production by Doug 2026-10-07 22:50** after
    0.239.1 deployed; he confirmed the rail displayed, and from here the member
    page route answers 200 (it 404s while the switch is off). Still owed:
    Boston with its next release. **Resolved for Cleveland.**

36. **CoMentors column and On-Hold as active (v0.234.0 / v0.234.1) — live on
    both environments, never seen as a non-admin** (2026-09-29). Verified by
    tests and one org-wide-key read against crm-test (26 mentors, Joe Mentor
    and Matt Mentor at 1 each). Owed: open Client Administration → Available
    Mentors on crm-test **as a Client Administration user who is not an
    admin**, sort by CoMentors, confirm those two show 1 and no row shows "—"
    (a "—" means that role cannot read `CMentorProfile.engagements`); click a
    name and confirm the popup's stats line carries CoMentors. Then production:
    a mentor with an On-Hold client shows one more Active and one less Available
    than before.

35. **Event audience and display time (v0.233.0, F2 + F3) — reviewed live on
    crm-test 2026-09-30; production done 2026-10-07; Boston owed.** Doug ran the review as
    two real non-admin accounts (Mark Marketing, Joe Mentor): the editor's
    conditional controls, the Shown column, an Internal event limited to a team
    seen by a member and hidden from an outsider, the public page refusing the
    Internal event (404), and a Public event held back until its display time
    and appearing once it passed — all confirmed, and cross-checked from here
    against the live CRM and public API. Not reviewed: portal registration (no
    button until F5). Still owed, in order:
    1. **Ask the CRM team what `CEvent.eventReleaseDate` was made for** (the
       07-25 handoff's unanswered question). Ruling D1 reuses it as the display
       time; if someone claims it, stop and bring it back to Doug.
    2. ~~Live review on crm-test as real non-admins~~ — **done 2026-09-30**
       (above). Only the portal registration
       (`POST /api/portal/events/{id}/register`) remains unexercised live; it is
       F5's Register button that will drive it.
    3. ~~**Production CRM**~~ — **done 2026-10-07**: Doug applied it from the
       production console (step page https://claude.ai/artifact/EoSQ9EuKC4oWPFYWvpxQRe,
       private); verified 21:54 from inside the container as the org-wide key
       — all five fields present, `eventReleaseDate` already existed,
       `registrationSource` offers `Portal`. Doug reported the conformance
       check unchanged and the editor check matched (10-07-26 evening): the
       Publishing panel shows Audience and Reach, and Internal reveals Limit to
       teams and Takes registrations. **Production is complete.** The
       read-back step as first written used `curl`, which the container lacks,
       and then shell-eaten quotes; corrected twice (page revision 1.2).
       Originally: at a Sunday 17:00 UTC slot, from inside the web
       container: `scripts/migrate_event_audience_schema.py`, runbook
       `cevent-audience-display-crm-handoff.md`. Confirms on the way whether
       production has `eventReleaseDate` (inferred, not checked).
    4. **Boston**, when it takes v0.233.0: the same script, and set
       `CHAPTER_KEY=boston` at `/setup` — the default is `cleveland`, and a wrong
       key puts Cleveland into Boston's reach. (Boston's spec predates the
       setting; `scripts/rehearsal/render_spec.py` now writes it for every
       chapter built from here on.)
    Nothing is visible to members until F5 builds the portal list; the public
    pages are unchanged until someone sets an event Internal or gives it a
    display time.


**De-Clevelanding (v0.205.0–v0.206.0): partly verified live, the rest still owed.**

Confirmed on **production** by fetching the served pages on 2026-08-20, after
the push: `/volunteer/`, `/info-request/`, `/assignments/`, `/mentorsessions/`,
`/directory/mentors/` and the **portal root `/`** all render
"Cleveland Business Mentors" in the title, the footer, the public-form prose and
the `cbm-org` meta, with **zero unsubstituted `{{` tokens**, and `/healthz`
reports `organization`. The portal root matters most of those: it is one of
three pages served by a **direct read** rather than the static mount, so it
would have shipped a raw `{{org}}` had the rewrite been missed there.

Reading the live headers in the same pass turned up a real gap in the branded
path (it honoured `If-None-Match` but not `If-Modified-Since`, where the
`FileResponse` it replaced honoured both), fixed in v0.205.1. It was first
written up as a shipped regression; a control test against an untouched asset
disproved that — **HTML has never answered `304` through the DO edge**, before
or after, because the edge strips HTML `ETag`s and ignores `If-Modified-Since`.
Two lessons worth keeping: a matching version number is not the same as a
correct response, and a header that looks wrong in production needs a control
on a file the change did not touch before it is called a regression.

v0.206.0 was verified the same way: prod serves `legal-links.js` with the four
production policy URLs, no tokens and no staging host, all four resolving `200`,
and the other shared assets (including the 619KB vendored Jodit) unchanged by
the rewrite being extended to `.js`.

**Still owed**, none of it reachable with an unauthenticated fetch:

- The two remaining **direct-read** pages, which need a signed-in session:
  a sessions record page (`/mentorsessions/record/{id}`) and a directory record
  page (`/directory/contacts/record/{id}`).
- **No flicker**, which only a browser shows — the whole reason the name is
  substituted server-side instead of filled by JS. Watch the browser tab and the
  public forms' prose on a hard refresh.
- The two scripts that read `<meta name="cbm-org">` rather than fetching: the
  **portal birthday card's eyebrow** and the **directory mentor page's tab
  title**.
- Changing `ORGANIZATION_NAME` at **`/setup`** and confirming the pages follow
  **without a redeploy**, then changing it back — the revert path is the one
  with the subtle failure mode (see v0.205.1).

There is **no feature flag** — the safety property is that an unconfigured
deployment renders what it always did — so the rollback is a revert, not a
toggle.

22. **Two-stage mentor provisioning has never run against real Google**
    (v0.204.0, 2026-08-17). The `Accepted-Provisional` → account + group →
    `Provisional` flow is covered by tests and fakes only. Three things gate the
    live pass, in this order:
    - **The All Members group address.** Doug does not have it yet. Until it is
      set (Email Setup, or `GOOGLE_MEMBERS_GROUP`) the group step is skipped
      silently and everything else works — that is deliberate, so the rest can be
      verified first.
    - **The `admin.directory.group` scope** must be added to the service account's
      domain-wide-delegation grant in the Workspace admin console, and the
      delegated admin needs group-admin privilege. Without it the add 403s
      `unauthorized_client` — the same failure shape as
      [[gmail-delegation-needs-licensed-mailbox]].
    - **"Create missing mailboxes"** must actually be on for the environment
      (check `/setup` or Email Setup — the overlays are gitignored). With it off,
      an `Accepted-Provisional` save correctly reports the mailbox missing and
      stops, which is not the intended outcome.

    Then, on crm-test **as a real non-admin Mentor Administration user**, with a
    throwaway mentor name (there is no test Workspace tenant — delete the mailbox
    and the group membership afterwards): save at `Accepted-Provisional` → the
    account is created, joins the group, the temp password is shown, **no** EspoCRM
    User exists, and the record now reads `Provisional`. Then save at `Approved` →
    the login is created against **that same address**, with no second mailbox, no
    suffixed duplicate, and no demotion back to `Provisional`. Also confirm prod's
    `mentorStatus` enum carries both `Accepted-Provisional` and `Provisional`
    (verified on crm-test 2026-08-17; the two CRMs drift). Plan and rulings:
    `prds/mentor-provisional-provisioning-plan.md`.

19h. **The Company record page and the client dashboard section have never been
    opened by a human** (2026-08-16; renumbered from a second "19f" on
    2026-09-11 — the duplicate numbering made a bare reference ambiguous, and
    19f is the event-registration duplicate-hold item everywhere else that
    cites it). Both shipped 2026-07-28 and are covered by
    tests, and the Company route serves on crm-test — but no one has looked at
    either rendering real data. Worth ten minutes as a real non-admin in the
    Mentor Team:
    - `/directory/companies/` → click a company name → the page opens in its own
      tab, Overview shows the CRM-arranged detail, and the **Analytics** tab
      renders the `record-company` starter (people and activity for that
      company) rather than the "no analytics set up" message.
    - Client Management → any engagement → **Analytics**: two sections, the
      engagement dashboard and the client one beneath it. An engagement with an
      empty `engagementClientId` should show only the first, not an error.
    - Both need `ANALYTICS_ENABLED`; record-scoped metrics always run live as
      the user, so an empty panel means the metric found nothing, not a cache.

19i. ~~**The recorded library would go from full to empty at the redirect**~~ —
    **DONE 2026-09-14.** The import ran against production from inside its own
    container: 13 playlist items across the five playlists, 3 of them in more
    than one playlist, 10 created. All ten were reviewed and published with
    topics the same day, so the production library is populated and its topic
    filter offers Business Fundamentals, Finance & Accounting and
    Industry-Specific. `YOUTUBE_API_KEY` and `YOUTUBE_PLAYLIST_ID` now live in
    production's overlay, so a re-run needs no new setup. Original text below.

    **The recorded library would go from full to empty at the redirect — and
    the fix has never been run** (found 2026-09-12 by the first side-by-side
    against the live page). The marketing page's recorded library is drawn
    straight from the **YouTube playlist** by the Apps Script. Our page draws it
    from `CEvent` rows carrying a `recordingUrl`, and crm-test holds **six
    events and zero recordings**, so `/webinars/` currently renders
    "No recordings matched" where the live page shows a populated library.
    Redirecting in that state replaces a whole section of the page with nothing.

    `scripts/import_youtube_events.py` is written for exactly this: it imports
    each playlist video as a past event carrying the recording link, **dry-run
    by default**, **unpublished** on purpose (a video's upload date is not the
    event date, so a human checks each before it can reach the public page), and
    idempotent. It has never been run against the real playlist.

    **Blocked on two values only Doug can supply**, neither of which is in
    `.env` or in either overlay, and the playlist identifier is not recoverable
    from the live page's source (the Apps Script holds it):
    - a **YouTube Data API v3 key** — used ONLY by this script; rendering the
      library derives thumbnails from the video id with no key and no API call,
      which is what keeps a key out of the browser (EV-05, and the reason the
      current page's exposed key gets rotated at retirement);
    - the **playlist identifiers** — there are **five**, not one (Doug,
      2026-09-13): Startup, New Product Development, AI and Tech, Business
      Planning and Strategy, Nonprofit. `YOUTUBE_PLAYLIST_ID` takes them comma
      separated and they are planned as one list, so a video in two of them is
      imported once (v0.225.0).

    Run the dry run on crm-test first and read the plan: the intake API user
    cannot delete, so a bad import is cleaned up by hand.

19f. ~~**Event registration holds a person's SECOND webinar of the day for staff
    review**~~ — **FIXED 2026-09-13 (v0.229.0).** `FormSpec.duplicate_scope_key`
    adds one payload key to the match; event registration sets it to
    `event_slug`, so two different sessions both deliver and a repeat for the
    same one still holds. No value for the key means no hold, never a fallback
    to the broad match. Covered against real Postgres, not a fake. Original text
    below.

    **Event registration holds a person's SECOND webinar of the day for staff
    review** (found 2026-08-17). `_recent_duplicate_id` matches on form slug +
    email inside `duplicate_hold_seconds` (24h), and event registration rides
    the shared pipeline, so registering for two different events on one day
    captures the second as `held_duplicate` — never delivered, no Zoom
    registration, and the visitor sees a normal thank-you. The guard is right
    for client-intake (a re-filled form used to strip links off the first client
    profile) and wrong here. Fix and rationale:
    `prds/events/CBM_Events_Registration_Recognition_Plan.md`. Not urgent while
    `EVENTS_PUBLIC_API` is crm-test-only, but it must land **before** the
    website cutover.

19d. ~~**The events sign-up consent line under-covers what `consent: true`
    writes**~~ — **SETTLED 2026-09-13 (v0.227.0).** Doug chose option (a): an
    active tick on BOTH public doors, naming the three documents and linking
    each, refusing to register until it is ticked. The links ride
    `CBMEvents.config.policies` from the four `POLICY_*_URL` settings, because
    the renderer is served without template substitution. Original text kept
    below for the reasoning.

    **The events sign-up consent line under-covers what `consent: true`
    writes — and this now BLOCKS the redirect** (2026-08-16; re-scoped
    2026-09-11, v0.222.0). The line copied from the live page — *"By
    registering, you are agreeing to receive emails about our webinars"* — is a
    marketing-email statement, while `consent: true` also stamps terms-of-use,
    privacy-policy and code-of-conduct acceptance on the Contact
    (`forms/event_registration/orchestrator.py`). **Both public doors send
    `false`** — the calendar's modal and the per-event page's own form — which
    claims nothing the visitor was not shown but records **no opt-in at all**.
    That was tolerable while nothing public pointed here. Once
    `clevelandbusinessmentors.org/webinars/` redirects to this app it is real
    traffic, so the wording has to be settled first.

    Two options, both small. (a) **A consent checkbox naming the three
    policies**, as every other public form on the site does — unambiguous
    evidence, at the cost of one more click and a visible change to a page
    visitors know. (b) **Consent text under the button** naming the three
    policies with links, no checkbox — keeps one-click sign-up, weaker evidence.
    Claude's recommendation is (a). Note the constraint: the modal's markup is
    emitted by `wp-plugin/cbm-events/assets/cbm-events.js` against the site's
    verbatim stylesheet, and a guard test requires every emitted class to have a
    rule in that stylesheet — so a checkbox in the **modal** means touching both
    contract files, while the per-event page's own form is ours and can carry
    one today. Whichever is chosen, the two doors must agree.

19e. ~~**The public `/webinars/` pages have been driven only against fabricated
    events**~~ — **largely DISCHARGED 2026-09-14.** Doug drove the production
    pages for real: the programme page, Event Administration, publishing ten
    recordings, and the topic filter. Three defects came out of it and are
    fixed (v0.229.1 the empty-enum save, v0.230.0 the topic filter, v0.230.1 its
    ordering and the clear-to-reload). **Still owed: a registration end to end**
    — no `CEventRegistration` exists on production, so the public sign-up path
    has never run there. Original text below.

    **The public `/webinars/` pages have been driven only against fabricated
    events** (2026-08-16; superseded 2026-09-11, v0.222.0). The preview page is
    no longer the thing to check — the real public pages now exist at
    `/webinars/` and `/webinars/{slug}`, and they are what the marketing site
    will redirect to. A browser pass against **fabricated** events found and
    fixed three defects (wrapper scoping, a broken logo image, a backwards date
    line), so the layout is proven; what is not is any of it against **real**
    crm-test data, as a real visitor.

    The pass, once v0.222.0 is deployed to crm-test:
    - Open `/webinars/` there and compare both panels with
      `clevelandbusinessmentors.org/webinars/` side by side, at a desktop width
      and on a phone. crm-test's seeded events carry **no slug** (they were
      written straight into the CRM rather than saved through the app), so
      **create one event through `/events` first** — that is what generates a
      slug, and without one a title renders as plain text and has no page.
    - Click that title through to `/webinars/<slug>` and check the graphic, the
      overview and syllabus, and the facts rail.
    - Register once from the calendar modal and once from the event page's own
      form, with obvious test data. Both create a genuine Contact +
      CEventRegistration — delete them afterwards.
    - Confirm an **unpublished** event's page 404s rather than rendering empty.

19c. **Events Phase 6 is built but three of its four parts have never met their
    external service** (2026-08-16). All are off everywhere; nothing is at risk
    until each is switched on, but none of it is proven:

    - **6a attendance** — `events/attendance.py` needs a real Zoom webinar with
      real participants. `ZOOM_EVENTS` has never been on in any environment, so
      **Phase 2 is unverified too** and the two have to be tested together: a
      real webinar, real registrants, then confirm the pull marks attended /
      no-show correctly and leaves hand-set attendance alone.
    - **6b follow-up email** — blocked on **five EspoCRM templates**
      (`EventReminder`, `EventRecordingAvailable`, `EventNoShow`,
      `EventMentorCTA`, `EventSurvey`); each send refuses by name until its
      template exists. Also **has no frontend** — the endpoints work but the
      Follow-up tab doesn't call them, so it is API-only today. Never sent a
      real message.
    - **6d YouTube backfill** — never run against the real playlist; needs a
      YouTube Data API v3 key and the playlist id. Run the dry-run on crm-test
      first: the intake API user cannot delete, so a bad import is cleaned up by
      hand.

    **6c reporting is the exception** — built and wired end to end, but every
    surface currently reads empty because no crm-test registration has been
    marked Attended. Setting one attended is the cheapest way to see the
    engagement rollup, the contact history and the programme reports carry real
    numbers.

19g. ~~**Events is still off on production**~~ — **SWITCHED ON 2026-09-14.**
    The schema was probed inside the production container and diffed against
    crm-test: two differences, both harmless (an extra EspoCRM-generated
    `emails hasChildren` link, and a missing default on `attendanceSource`,
    which the app reads as "empty if unset" either way). `EVENTS_ENABLED` and
    `EVENTS_PUBLIC_API` went into the **overlay** rather than `/setup`, because
    both are read at boot and applying the overlay is what restarts the app —
    one operation instead of a settings change plus a restart. Note the first
    attempt silently did nothing: the live app showed no events keys and its
    deployments were all push-triggered, so the apply had never run. Confirm an
    apply by the **Spec Name** in its output — production says
    `cbm-client-intake-prod`. Original text below.

    **Events is still off on production, and switching it on is now most of
    the remaining work** (2026-08-16; re-scoped 2026-09-11, v0.222.0). crm-test
    has `EVENTS_ENABLED` + `EVENTS_PUBLIC_API`; prod has neither, though its CRM
    schema and the `Event Registration` receipt enum have been ready since
    2026-08-09. It stayed off because there was no public site pointing at it.

    That reason is gone: the public programme is a page this app serves at
    `/webinars/`, and the marketing site redirects to it, so there is no plugin
    left to build. What production now needs, in order:

    1. Run `scripts/probe_events_schema.py` inside the prod web container and
       diff it against crm-test (the two CRMs have drifted before).
    2. Set `EVENTS_ENABLED` and `EVENTS_PUBLIC_API` — at `/setup`, which is live
       on prod, so this no longer needs `doctl`.
    3. Confirm `APP_BASE_URL` is set (it is), because that is what
       `EVENTS_PUBLIC_BASE_URL` derives every shared event link from.
    4. Confirm the Marketing Admin Team is who should administer events.
    5. Settle 19d (consent) and land 19f (the per-event duplicate hold) BEFORE
       the redirect is switched on. Both touch what a real visitor gets.
    6. Create the upcoming events in prod `/events` so the page is not empty at
       the swap, then add the redirect on the website.

    Prod's `CEvent` legitimately holds **0 records**, so the first published
    event there will be a real one.


19b. **The v0.198.0 Company picker's CREATE path has never run as a non-admin**
    (2026-08-16). "+ New company" creates the Account through the **intake API
    client** on purpose, because the partner/funder gate roles don't hold
    `Account` create — so an admin test proves nothing (admins bypass ACL). It
    was going to be discharged by repairing the two company-less records, but
    Doug ruled those stay as they are (see the partner-migration follow-ups
    below), so nothing is scheduled to exercise it. **It will be verified the
    first time a real manager adds a company from the Details tab** — if that
    403s, the fallback to the API client is not working and the button fails for
    exactly the users it was built for. Everything else about the picker is
    verified (server payload, save-diff, end-to-end in the preview harness).

20. **Everything through v0.187.0 is DEPLOYED to both environments** (verified
    2026-07-28; only docs commits are unpushed). What is owed is the *live
    eyeball*, not a deploy. Never driven against the live CRM/Gmail/Drive:
    - **The verified-settings path (v0.216.0)** — tests and a stub harness only.
      On **crm-test**, as an EspoCRM admin at `/setup`: (1) set **CRM API key**
      to a wrong value and confirm it is *refused* with the CRM's own 401/403
      message, never stored; (2) set **CRM address** to some unrelated but
      reachable host and confirm it is refused as "not a CRM this application
      can use"; (3) set a real secret (e.g. **YouTube API key**) and confirm the
      row reads *set*, the value never appears in the page payload, and the
      `app_setting` row has `encrypted=true`; (4) toggle **This Settings page**
      off, watch the confirm banner count down, and **let it expire** — the page
      must come back on its own within ~11 minutes with a `revert` row in
      History; (5) repeat and press *It works — keep it* instead. Nobody has
      watched (4) happen for real, and it is the mechanism the whole ruling
      rests on. **First attempt 2026-08-29 (v0.216.1, crm-test): (4) failed at
      the save with HTTP 500 — `Unconsumed column names: encrypted`, the
      history Table missing a column migration 0027 added. Fixed in v0.216.2;
      nothing was stored, so no cleanup. Re-run on v0.216.2 the same
      afternoon: (4) OBSERVED. Set at 15:47:47Z with `revertAt` 15:57:47Z;
      `/healthz` read `settings.page: false`, `settingsVersion 2` within the
      45 s refresh; the sweep reverted it at 15:57:53Z (6 s past the deadline,
      History row `revert` / actor `system` / "nobody confirmed the system was
      still working before the deadline"), version 3, override gone, page
      back to the deployment value. (1), (2), (3) and (5) still owed.**
      **Found on the way — `setup_enabled` is read at boot only** (`core/app.py`
      mounts the router and frontend behind `settings.setup_active` once, and
      nothing checks it per request), so switching *This Settings page* off
      does NOT lock anyone out until a restart; the countdown currently guards
      an outcome that cannot occur without one. Decision owed: a per-request
      gate in `setup/router.py` (404 when `setup_active` is false, taking
      effect within a refresh cycle) so the countdown protects something real
      — or class the key as restart-read. **Ruled and built the same day
      (Doug: per-request gate), v0.216.3:** API and static page both 404 while
      the setting is off, within a refresh cycle. **(4) repeated on v0.216.3
      at 17:57:04Z: page and API 404 within 7 s, held through the deadline,
      back at 18:07:23Z.** Same session, v0.216.3: **(1) PASSED** — wrong key
      refused, "The CRM answered but rejected this key: … HTTP 401", nothing
      stored. **(2) FAILED — example.com was ACCEPTED** (it answered HTTP 404
      and the probe called that "could not reach"; cleared by hand after 11 s;
      the post-apply check missed it the same way). Fixed in v0.216.4; repeat
      (2) there. **(3) blocked on crm-test: the deployment has no
      `APP_ENCRYPTION_KEY`**, so every secret is refused with "cannot be
      stored without an encryption key" — correct behaviour, but it means
      (3) cannot run there until the overlay carries a key (Doug; it is a
      secret, so overlay + `doctl`, never `/setup`). Check prod's overlay
      too before assuming it differs. **(5) PASSED** on v0.216.3 with
      `allowed_origins` (a lockout key whose value is inert here): saved with
      a deadline, `confirm` cleared it — `confirmed: true`, `revertAt` null,
      nothing awaiting — then cleared. **(2) PASSED on v0.216.4** (22:26Z):
      HTTP 400 "That address answered, but it is not a CRM this application
      can use: … HTTP 404", nothing stored. Cosmetic: the detail carries the
      foreign host's HTML body after the status — trim `http_error_detail`
      for non-JSON bodies some day. **(3) is UNBLOCKED as of 2026-09-12**:
      both overlays now carry an `APP_ENCRYPTION_KEY` (a distinct Fernet key
      per deployment, the same key on the web service and the delivery-worker
      within each, applied with `doctl`), so a secret can be stored from the
      page for the first time. The check itself has still not been run — set a
      real secret (`YOUTUBE_API_KEY` is the natural one, since the events
      backfill needs it anyway), confirm the row reads *set*, that the value
      never appears in the page payload, and that the `app_setting` row has
      `encrypted=true`. **Nothing outside the page reports whether the cipher
      loaded**, so this check is the only proof the keys took effect.
    - **The two version stamps (v0.214.0)** — after the R6 `doctl` applies:
      `releaseTag` reads `v0.216.1` on crm-test, `crmConfig.state` reads
      `unstamped` there and `absent` on prod until Sunday's build, then
      `unstamped`.
    - **Editing an engagement from the Client Administration popup (v0.210.0)** —
      the Edit button, its live-metadata enums and its two link pickers were
      verified in a stub harness only, and the pickers are the half that cannot
      be rehearsed there: neither the unit tests (fakes) nor the harness (canned
      JSON) issue a real list request, and this is the same call shape that
      silently emptied every picker in production at `maxSize=500`
      ([[espo-list-maxsize-403]]). As a **non-admin** Client Administration
      team member, on a real intake-created engagement: press **Edit**, confirm
      the **Referring partner** picker actually lists partner profiles and
      **Requested mentor** lists mentor profiles (an empty one is now a genuine
      read-grant finding on that team's role, not the page-size bug), change one
      scalar and one link, Save, and confirm the CRM stored both and the grid's
      Status / Company / Notes columns follow. Then check the two guards that
      only a live CRM exercises: a **required** field left blank comes back as a
      readable message rather than a 502, and the save appears in the
      engagement's stream as an app action. Also confirm the popup opens at 90%
      of the window and the corner grip still resizes it.
    - **The curated link pickers, now that they have options (v0.202.2)** —
      until this release the option list was fetched with `maxSize=500`, which
      EspoCRM 403s, so **every** picker offered only "(none)" for everyone
      including admins. That invalidates the earlier manager-picker sign-off,
      which could only have exercised the stored value. On a real partner and a
      real funder, as a **non-admin** team member: open Details → **Edit** on
      the first panel and confirm the **Company** picker lists the companies
      (~97 prod / 93 crm-test) and the **manager** picker lists mentor
      profiles; change each, Save, and confirm the CRM stored it and the grid
      column follows. If a picker is still empty for a non-admin it is now a
      genuine read-grant finding (Account / `CMentorProfile` on that team's
      role) rather than this bug — the sponsor team's role in particular may
      not read `CMentorProfile` at all.
    - **The events Add/Edit editor (v0.202.0)** — a resizable workspace modal
      with pinned Save/Cancel and the two Content fields on CBMRichText.
      Verified only in a stub harness, but **`/events` is live on crm-test**
      (`/events/api/session` 401s there and 404s on prod), so this can be done
      now. Fold it into the Events Phase 5 pass below: create and edit one
      event, confirm the rich text round-trips to `eventOverview` /
      `eventSyllabus` and renders on the website preview, the Duration select
      still translates into `dateEnd` (a wrong `dateEnd` is the four-hours-early
      class of bug), and the graphic uploads through the new "Choose image…"
      button. Also worth a glance: the page's buttons changed from a white
      outline to the standard navy secondary, since it no longer defines its
      own.
    - **Address paste-parsing (v0.196.0)** — **deployed** on the 2026-08-13
      push and live on both environments; there is no flag, so a revert is the
      only rollback. Verified against a faithful replica of each form shape in
      a browser, NOT against the real pages. What is owed is one live pass on the
      **session tools' Details tab** — the only surface where a State
      `<select>`, disabled shipping inputs and the "Same as billing" mirror are
      all in play at once. Paste a full address into Company **billing** line 1
      with *Same as billing* ticked and confirm shipping mirrors; paste a
      spelled-out state (`Ohio`) and confirm the `<select>` takes `OH`; click
      **Undo** and confirm every box returns, then Save and confirm the CRM
      stored what the boxes showed. Glance at the other five surfaces
      (`/mentoradmin`, `/mentorprofile`, `/directory` edit, volunteer,
      client intake) while you are there. Guide: `address-paste.md`;
      plan: `prds/address-paste-parsing-plan.md`.
    - **Quick add — first non-admin run 2026-10-09 (funder door): refused by the CRM's assignment check; fixed in v0.249.0, re-check owed — see #43.**
    - **Quick add — "+ Add partner" / "+ Add funder" (v0.195.0)** — deployed to
      both environments; `RECORD_QUICK_ADD` gates it and `/setup` can now toggle
      it on either. **The UI is reviewed and signed off** (2026-08-12); what is
      owed is the CRM half. **As a real non-admin partner/funder-team member**
      (admins bypass every ACL this feature depends on), create one of each and
      confirm: the
      Account create lands (it runs through the intake API client), the profile
      is visible in the grid afterwards (team stamp), the contact appears on the
      Details tab, and the manager picker offered a usable list — the sponsor
      team's role may not read `CMentorProfile` at all, in which case the picker
      is legitimately empty and the manager is set later on Details. Then
      re-enter the SAME company and email to prove the reuse path (no duplicate
      Account/Contact, `cCompanyType` gains the type). Only then add the var to
      the prod overlay.
    - **Prod alert-email deep links** — `APP_BASE_URL` was applied to prod on
      2026-08-12 (it had sat unapplied in the overlay), so the next alert email
      and daily digest should carry absolute record links instead of bare
      names. Nobody has seen one yet; glance at the first that arrives.
    - **Analytics record dashboards (v0.187.0)** — open a real Mentor,
      Engagement, Partner, Funder and Contact on crm-test.
    - **Duplicate hold + preferred-mentor dropdown (v0.185.0)** — crm-test's
      roster has only 2 public mentors, neither Active+accepting, so the dropdown
      correctly stays hidden; flip `publicProfile` on a couple of
      Active+accepting crm-test mentors to exercise it.
    - **Co-mentor add as a real non-admin mentor** (`sharon.test`) — v0.174.0.
    - **Mentor permission-teams round-trip** to `User.teamsIds` — v0.155.0.
    - **Partner & Funder review pass** — the Overview rail manager + industry,
      the notes/Discussion splitter, Make primary, the Last Contacted column,
      contact name → peek (v0.153.0 / v0.154.0).
    - **Referred Clients tab** on a real partner (v0.156.0).
    - **Email round two** — forward with a real PDF attachment, grid unread
      chips, the daily digest (v0.157.0); **Other correspondence** reply
      (v0.159.0).
    - **Last Contact auto-advance** on a session save and an outbound email
      (v0.158.0).
    - **Zoom PMI preference** — the first real Scheduled save with the
      preference on (event carries the Zoom link, mints no Meet) (v0.151.0).
    - **Email templates + signatures (the whole ET arc)** — harness-verified
      only, never driven against the live CRM/Gmail.
    - **Google Calendar**: edit→patch, Cancel→cancel-event, and actual
      attendee-invitation delivery (only the create path is live-proven).
    - **Documents Phase 3** — the hand-driven checklist in
      `GDRIVE-DOCS-SETUP.md` Task 6 (assign/unassign grant flow as a mentor,
      `Mentors/` no-grant check, archive/restore against the real drive,
      hand-grant-removal alert).
    - **Reassign Mentor** (v0.81.0) — needs the staff role to carry CSession
      read+edit for the session re-stamp and Note create for the history stamp.
    - **Events Phase 5** signed in as a **real non-admin** Marketing Admin user
      (the browser pass stubbed the session, so the team gate and a non-admin's
      CRM ACL are untested).
    - **Birthday greetings** — nobody has yet watched it fire on a real member's
      birthday. Only 5 of 19 prod members have one recorded, so expect ~5 days a
      year; use `scripts/preview_birthday.py --date MM-DD` to see it on demand.

21. **Test-record sweep in the CRM UI** — the intake API user is create-only, so
    these have to be deleted by hand. Known outstanding on **crm-test**: 3
    `ZZTEST-COMPANYTYPE` Accounts (`6a682c8b3b6038e12`, `6a682c8b788683d2e`,
    `6a682c8bb25b0f76d`); the Fathom probe CSession `6a5f011bce8e19a19`; the
    receipt `6a66f5b4bbe3805ee` (also item 9). On **prod**: 4 `ZZTEST-GMAILPROD*`
    probe records. Older `ZZTEST … GrantCheck` / Stage A/B / provisioning test
    Users may already be gone — the reliable method is a `contains ZZTEST` sweep
    across the entities rather than chasing individual ids. Also on crm-test: the
    duplicate unlinked mentor profile "Doug Bower" (`6a4425f4c82d3f2ec`, alongside
    the real linked "Douglas Bower") and two "Acme Inc" CPartnerProfiles — records
    assigned to an unlinked profile are invisible in the session tools.

24. **Nothing in the grant book has ever run against a real CRM** (v0.212.0,
    2026-08-23) — and it *cannot* until item 24 above is built, which is the
    honest state of it rather than a backlog entry. 36 unit tests and a green
    suite cover the math, the whitelists, the scope gates and the feature
    detection; what no test can cover is the same thing that has bitten this
    repo before — **no test issues a real list request**, and a `maxSize` over
    200 is a 403 that reads as an empty list. The grant paths page at
    `_PAGE` (200), so they are inside the limit by construction; confirm it
    anyway on the first live pass.

    When the entities exist, on crm-test first, signed in as a **real non-admin**
    Sponsor Management Team member (an admin bypasses ACL, so an admin pass
    proves nothing):
    - Switch `GRANTS_ENABLED` on at `/setup` **before** the entities exist and
      confirm the tab shows the "not built yet" panel rather than an error —
      that is the fail-closed path, and it is easiest to test while it is true.
    - Create a grant, then add deliverables of each type. A `Narrative` one must
      show no progress bar at all; a `Numeric` one over its target must clamp at
      100% and read Met.
    - Set a deliverable's status by hand against the arithmetic and confirm the
      typed status wins in the grid.
    - Save an `awardAmount` on a grant whose stored currency is null — the
      backfill is guarding the live defect that 400'd the ledger in v0.123.2, and
      only a real CRM exercises `validCurrency`.
    - Confirm the deliverable rollup is genuinely ONE list request (the grid's
      "N of M met" column), and that a role without `CGrantDeliverable` read
      shows zeroes rather than breaking the grid.
    - Set `firstReportDue` and confirm `nextReportDue` is seeded from it once,
      and that a hand-typed `nextReportDue` is never overwritten.

23. **The Client Administration Company column has never been seen against a
    live CRM** (v0.209.0, 2026-08-23). Status and Company became their own
    sortable grid columns; both were verified in a stub harness, which cannot
    exercise the part that matters. The engagement's own
    `CEngagement.clientOrganization` link is **null on every intake-created
    row** — the Account hangs off `CClientProfile.linkedCompany` — so almost
    every row in the action-needed filter resolves its company through
    `service._fill_company_names`, one read per distinct client profile. What to
    confirm, on crm-test first and then prod, signed in as a **real non-admin**
    Client Administration user (an admin bypasses ACL, so an admin pass proves
    nothing about the read):
    - Intake-created rows show a company, not "—". A whole column of "—" means
      the fallback read is being denied, not that the data is missing.
    - The grid still loads at full size (200 rows) without a visible stall — the
      profile reads are gathered, but there is one per distinct profile.
    - A client with genuinely no company renders "—" and nothing else breaks.

    Blank is also the correct render when the profile read 403s, so the failure
    mode here is silent by design; the app logs a warning per denied profile.

27. **Nobody has watched a *new* calendar invite arrive and be skipped at
    filing time** (v0.208.0, carried forward from the CLAUDE.md status window
    when that block was retired 2026-08-26). The cleanup half is settled — see
    § *Resolved*, "The calendar invites filed as documents are gone" — and the
    matcher itself is proven by it, since the matcher is what selected those 45
    files. What has never been observed is the *live* path: an `.ics` arriving
    on an inbound message and being dropped at the filing step while staying
    visible in **View original**. It is an excluded part, not a non-attachment,
    and that distinction lives only in where the list is applied. Confirm on
    production by sending a meeting invite to info@, then checking the record's
    Documents tab holds nothing new and the message still shows the attachment
    in View original.

40. **The chapter colour file has never been applied to a live deployment**
    (`chapter-colours.md`, 2026-10-07). `CHAPTER_TOKENS_URL` is empty on
    Cleveland, Boston and Lakeside, so the injection in
    `core/branding.render_page` is covered by `tests/test_shared_branding.py`
    and nothing else. Owed: one run of `chapter-colours.md` sections 1–4 on
    crm-test with a throwaway colour file, then Reset (section 6). While it is
    on, look at `/webinars/` and at a second-rank button under the mouse:
    the calendar and library panels keep the marketing site's fixed colours,
    and the second-rank hover colour is hard-coded to Cleveland's dark navy
    (`frontend/shared/tokens.css`, `.cbm-button--secondary:hover`). The hover
    colour is a one-line fix plus a new design token; Doug chose the guide
    over the fix on 2026-10-07, so the fix is still owed.

## Resolved

117. **RESOLVED 12-13-26 — The Client Administration course is at 1.0** (stop 3 passed 12-13-26: Doug took it on the Association as Kitty Cat and every step matched; 0.2 put the sign-in in step 2.2). Was: **draft 0.1, stop 3 owed** (12-13-26 12:30; `training/client-administration-course/`, Doug's choices 12-13-26: the daily job plus Review Mentors, A; each trainee submits their own client first). Stops 1 and 2 passed 12-13-26 (outline, then the text). Owed: (1) Doug pushes; (2) stop 3, Doug takes the course on the Association as Kitty Cat, a real non-admin in the Client Administration Team; steps that do not match the screen are fixed in the Markdown, then the course goes to 1.0 (a significant revision). Labels read from the code, not yet seen: the Assign confirmation, the email window's *Discard draft*, the form's industry list. No Client Administration guide exists, so help reads `intake-processing-overview.md`. Each run leaves a made-up client (*Pat Baker* plus initials) on the Association until its next restore (#87).

143. **WITHDRAWN 12-16-26 13:29 — An enhanced user interface for training** (opened 12-16-26 12:49; Doug, 12-16-26 13:29: "terminate design topic 143.  We changed our mind"). No design session left a branch, a worktree or a plan; the kickoff file was removed. The number is not given again.

108. **RESOLVED 12-09-26 — The Training center: phase 1 built (v0.406.0, 12-07-26); stop 1 passed 12-08-26; phase 2 built and pushed 12-08-26 (v0.409.0); stop 2 passed 12-08-26; phase 3's prompt approved 12-08-26; phase 3 built and pushed 12-08-26 (v0.411.0); stop 3 passed 12-08-26; phase 4 (documentation) written 12-09-26; stop 4 passed 12-09-26 (Doug approved `training-courses.md` 2.0, review page https://claude.ai/artifact/RCCjsxsM7WbZXFPFaUdtj6) and the guide published to the documentation site the same day. The arc is closed.** (`prompts/training-center-phase-3-prompt-v0.1.md`) (12-07-26 22:44; plan `prds/training-center-plan.md`, rulings TC1 and TC2, approved by Doug as written). One page listing every course a member may take, grouped by team, opened from the menu under the member's name; behind `TRAINING_CENTER`, off. Phase 1's prompt `prompts/training-center-phase-1-prompt-v0.1.md` approved 12-07-26. Phase 1 built 12-07-26 (v0.406.0, pushed 12-07-26): after Doug pushes, stop 1 on the Association as Kitty Cat (`kitty.cat@bma.test`, Client Administration Team and Mentor Team), runbook `prompts/training-center-stop1-runbook.html` (https://claude.ai/artifact/PDBGRQnGWiiE3Yti1f3xA3). **Stop 1 passed on the Association 12-08-26 00:58** (Doug, as Kitty Cat, every step). Step 3.2 first looked failed: a reload had put Show back to Available, which hides completed courses, so Client Administration Team (one course, completed) disappeared — not a defect. Found on the way: the signed-in line was hard to see; fixed in v0.408.1 (top right, Sign out). Phase 2's prompt `prompts/training-center-phase-2-prompt-v0.1.md` approved 12-08-26 01:19 (stop 2 retakes Training reminder test, not the 90-minute Business Evaluation demo). **Phase 2 built 12-08-26 (v0.409.0, migration `0060_training_attempt`), not pushed**: the restart endpoint, the attempt rule, Restart and History in Other actions ▾. After Doug pushes, stop 2 on the Association as Kitty Cat, runbook `prompts/training-center-stop2-runbook.html` (https://claude.ai/artifact/9ERJVNQ1dZp2cEafiZBdKM). **Stop 2 passed 12-08-26** (Doug, every step). Read after it from the Association's database: two completions of Training reminder test at 2.0, attempts 1 and 2; the report's rule with the training-domain exclusion off gives Kitty Cat one row, completed (the report itself leaves out bma.test sign-ins by design, v0.364.2). **Phase 3 built 12-08-26 (v0.411.0), not pushed**: my training record (`/courses/record`, its CSV), the Training center's *My training record* button, the Reminders panel's *Training center* link. After Doug pushes, stop 3 on the Association as Kitty Cat, runbook `prompts/training-center-stop3-runbook.html` (https://claude.ai/artifact/VHeTRZaet2Hjm43Ppgw2vu); her three completions read from the database 12-08-26 17:00. **Pushed 12-08-26 23:22; stop 3 passed 12-08-26** (Doug, as Kitty Cat, every step).

86. **RESOLVED 11-17-26 — The mentor directory and the shared mentor profile** (v0.340.0, 11-16-26, Doug's request; decision 4.5 of `prds/chapter-website-plan.md` answered again: B, one shared template). Pushed 11-16-26; the Association read v0.340.1 at 23:51. **Stop 2 done 11-16-26** (Doug, step page https://claude.ai/artifact/5bpfsjXoDB3Qxz5tXpnd4C, every section passed): `MENTOR_PREVIEW_SHARED` on at the Association's `/setup`, the directory checked, My Mentor Profile's preview checked, chapter connector 0.2.7 installed on chapter-demo.mentorsassociation.org and a profile seen full width with the name once. Items (1) to (3) below are all done. Cleveland's switch is off the list (Doug, 11-16-26: Cleveland's production stays as it is for a while). Was: (1) **Stop 2**: after the push, switch on `MENTOR_PREVIEW_SHARED` at the Association's `/setup`, then check chapter-demo.mentorsassociation.org/mentors/ (See Profile, a different order on each visit, a search on a word only in an About text, a profile in the new layout) and My Mentor Profile's preview as a mentor. (2) **The name shows twice on a website profile page**: WordPress prints the page title above the profile, whose top band also shows the name. **Built 11-16-26 as chapter connector 0.2.7** (`chapter-website-prototype`, commit on its `master`), with Doug's approval: the profile leaves out the theme's title and, since Doug found the profile squeezed into about 650 pixels, uses the wide width like the directory. Installed on chapter-demo.mentorsassociation.org and checked by Doug 11-16-26. (3) **The website's server cache kept Find a Mentor for about a week** (found 11-16-26: the page served "Our mentor profiles are being updated" from a copy 572,883 seconds old). Fixed on the Association's site by a Varnish exclusion `/mentors/*` (Cloudways, bma-site, Application Settings, Varnish tab; Doug, 11-16-26) and Key page refresh set to 30 seconds at the Association's `/setup` (Doug's decision, option A: an edit reaches the website within about 90 seconds). **Written up 11-16-26**: guide step 6.9 (stage 6 version 0.12, step list 0.30; one Varnish exclusion per key page, six paths) and `CHAPTER-WEBSITE-SETUP.md` 1.1 (section 5 steps 13 to 15, Key page refresh 30, and a pointer to step 6.9). **The events and recordings pages do need it**: read 11-16-26 23:55, `/events/` and `/recordings/` came from the cache (`x-cache: HIT`, ages 572,044 and 569,899 seconds). The other five rules added on the Association's site by Doug 11-17-26 (same runbook, Section D); read 11-17-26 00:07: `/mentors/`, `/events/` and `/recordings/` answer 200 with no `x-cache` or `age` line. Nothing owed. Runbook used: https://claude.ai/artifact/RfuVePGbx6eg11uG7EH6UC.

78. **RESOLVED 11-12-26 — Client Management's two "+ Add" buttons on the Details tab say what they add** (Doug's request 11-11-26). The Client Contacts card's button reads **Add Client Contacts** and keeps its two choices (select an existing contact, create a new one). The CBM Contacts card's button reads **Add Co-Mentors** and opens the mentor picker at once, with no one-item menu between. Client Management only; Partner and Funder Management keep "+ Add". **Built v0.318.2**, live on crm-test and production 11-11-26. Checked on crm-test 11-11-26 (Quarry Street Coffee, as Doug): both labels, the client menu's two choices, the picker titled "Add a co-mentor" with 27 mentors, and a second click closing it. The check found the old one-item menu drawn under the open picker: **fixed in v0.318.3**, live on both deployments 11-11-26. Checked on crm-test 11-12-26 by Doug: Add Co-Mentors opens the picker with no menu under the button. Nothing owed.

77. **RESOLVED 11-11-26 — A CBM member's Contact could be attached to a client engagement, and took the client's company** (found 11-11-26 on production, Doug's report). On 11-06-26 16:10:49 UTC a mentor attached Doug's own Contact to Maribeth Challenger's engagement with the Contacts tab's "add existing contact" picker, then removed it and added Doug as co-mentor instead. The attach (`sessions/details.link_contact`) copied the engagement's company onto the Contact, because it had none, and the removal leaves the company by design, so Doug's Contact read "Maribeth Challenger (Pre-Startup)" on every CBM contacts card. The create path already refused a member; the attach path did not. **Data repaired 11-11-26** (Doug's approval): the company cleared on Contact `6a3b4047b06a10543`; Doug's was the only Mentor-typed Contact on production with a company. **Built v0.318.1**: the attach now refuses a CBM member with the create path's message. Live on crm-test and production 11-11-26 (production `/healthz` read 22:43, v0.318.2). Checked on crm-test 11-11-26: attaching Joe Mentor to Quarry Street Coffee answered 400 "Joe Mentor is a CBM member. Add them on the CBM contacts card instead." and linked nothing. Anita Khayat removed from Doug's Contact's assigned users 11-11-26 (Doug's approval). Nothing owed.

67. **One test fails when the whole suite runs: `test_disabled_returns_503`** —
    **RESOLVED 11-04-26 in v0.303.5**: an earlier test left the shared
    connection pool bound to its own, since closed, event loop, and the next
    app shutdown's `close_shared_http` tried to close it there. The pool from
    a dead loop is now dropped; the full suite runs clean (3,283 passed).
    Found 2026-11-04 while testing v0.303.4: `tests/test_comms_endpoints.py::
    test_disabled_returns_503` raised `RuntimeError: Event loop is closed`
    in a full run and passed alone; it failed the same way on v0.303.3.

33. **Production's `APP_ENCRYPTION_KEY` was published in plain text** —
    **RESOLVED 11-04-26**: production runs a new key alone (fingerprint
    `4afed768`, checked in its web console 11-04-26); the published key
    (`f3b17d64`) opens nothing — production had stored no encrypted secret
    under it (0 rows in `app_setting`, `app_config`, `mailing_connection`),
    so the hand-over (part B) was skipped. Found
    2026-09-23, preparing the v0.231.1 cut). `11e1fed` (09-14, v0.229.1)
    committed `.do/app.prod-crm.yaml.bak-20260914-0100`, a backup of the
    production overlay carrying the key in plain text on web and worker, and
    the repository is public. `.gitignore` covered only the two live overlays.
    The key alone does not open anything: it decrypts the secrets `/setup`
    stores in production's database, so it matters together with a copy of that
    database. **Ruled 2026-09-23 (Doug, option A): replace the key and re-enter
    every `/setup`-stored secret.** **Changed 11-04-26 to option B** (Doug):
    rotate with a two-key hand-over instead — v0.303.1 lets
    `APP_ENCRYPTION_KEY` hold `NEW,OLD`, `scripts/rotate_encryption_key.sh`
    re-locks every stored secret in the container, and
    `scripts/encryption_key_spec.py` builds the settings from the LIVE spec
    (the overlay below is stale and half-edited). Step page:
    https://claude.ai/artifact/GZu3xFpZ9mV77HLtZKEA27 — **owed: Doug runs it**.
    Done in the repository: the three `.bak`
    files untracked (kept locally) and `.do/*.bak*` ignored. **Owed, Doug's
    hands:** generate a new key, set it on production's web and worker and in
    the local `.do/app.prod-crm.yaml` (or the next `doctl apps update` puts the
    old one back), redeploy, then re-enter each secret listed at `/setup`. The
    old key stays in public history by choice (history was not rewritten); once
    replaced it is worthless. The other two backups held only DigitalOcean
    `EV[…]` values.

63. **The email composer's company question** (v0.302.0 and v0.302.1,
    2026-10-30) — **RESOLVED 10-31-26**. Live pass on crm-test as Partner
    Manager on Cuyahoga Small Business Alliance's Communications tab: a
    misspelled new company asked the question in the row, the corrected
    name was created once and became Dana Test's only company; an existing
    company typed in lower case and never picked was used without a
    question and became Lee Test's only company, no duplicate. Both
    contacts are on the record's contact list. The first pass (10-31-26
    03:55 UTC) found the chosen company had never reached a contact; fixed
    in v0.302.1. The send itself fails for training accounts — follow-up
    in #65.

64. **Add a partner / Add a funder — the new-company confirmation**
    (v0.301.1, 2026-10-30) — **RESOLVED 10-30-26**. Live pass on crm-test
    as Partner Manager and Sally Sponsor: the confirmation, Back, the
    corrected name, an existing company typed but not picked, and the
    funder side all passed (records read back from the CRM). One finding:
    the partner kept the misspelled name while the company took the
    corrected one; the record name now follows the correction when it
    still reads exactly as the typo (v0.301.2, Doug's ruling 10-30-26). A
    one-off 521 from DigitalOcean's edge at 19:34:30 UTC never reached the
    application and wrote nothing.

60. **The shared grid rollout — one application per release** (2026-10-27)
    — **RESOLVED 10-30-26**.
    Doug's ruling 10-27-26: every grid has resizable columns, alternating
    rows and multi-column sorting, a preview pane has a divider, and a
    spinner shows while anything loads; option B — built once, Lists first
    (v0.294.0, live-passed on crm-test 10-28-26 00:23), then each
    application. Plan: `prds/shared-grid-plan.md`.
    The spinners in `busy.js` already reach every page. **Owed, one release
    each:** — **all built by v0.300.0 (plan § 12) and live-passed on
    crm-test 10-29-26** — the rollout is complete — **closed 10-30-26: SortedList is installed on crm-test, production,
    Lakeside and Boston**; Boston's application uses it from its next release. Client Administration (**built as v0.299.0, plan § 11;
    live-passed on crm-test 10-28-26**); Mentor Administration (**built as
    v0.297.0, plan § 9; live-passed on crm-test 10-28-26**); Client, Partner and
    Funder Management (one shared frontend; **built as v0.298.0, plan § 10;
    live-passed on crm-test 10-28-26**); Submission Admin; the
    Workspace Directories; My Email; Event Administration; System Settings;
    and the rest of Marketing Management — **built as v0.296.0 (rollout 1,
    plan § 8), live-passed on crm-test 10-28-26, as an administrator and as Mark Marketing; its `SortedList` CRM endpoint is
    owed on production and Boston** (`sorted-list-crm-handoff.md`). A server-paged grid also needs its route to take a `sort`
    list; each release names the columns its server can sort and marks the
    rest `data-sortable="false"`.

62. **A company's record page: the Events tab errors** (found in the grid
    live pass, 2026-10-29) — **RESOLVED 10-29-26: fixed in v0.300.2–v0.300.3,
    live-checked on crm-test (Brightline Bakehouse lists Dana Whitcomb's two
    events with her name)**. `directory/frontend/record.js` asks
    `/records/{id}/events`, and the directory router's `record_events` reads
    the id as a **Contact** — on a company page it is an Account id, so the
    tab shows "Request failed (504)". Older than v0.300.0. Fix: on a
    company, read the history of its contacts (or hide the tab there).

**RESOLVED 2026-10-24 — #58, the several-profiles guard live pass.** Doug
ran the step page (https://claude.ai/artifact/MjdGx2s9392e5TkzrDvS2p,
revision 1.0) on crm-test 10-24-26 as a non-admin (Joe Mentor): with the
login on Simone Achebe (Paused, no clients, listed first) and on Joe
Mentor (Active, seven clients), Client Management showed Joe's seven rows
and the yellow notice naming both profiles; after the extra link was
removed and the grid refreshed, the notice was gone and the seven rows
stayed. v0.280.0 is live on production and crm-test; Lakeside picks it up
at its next promotion.

**RESOLVED 2026-10-20 — #45, the sandbox re-baseline.** Doug ran the
step page (https://claude.ai/artifact/VSrvvKB49MkmzA2dgHRsfS, revision
2.0) on 10-20-26: v0.266.0 pushed, the four seeders applied, the six demo
links restored from `/setup` → Operations, the baseline recaptured and a
reset proved by hand, the result seen as Mark Marketing. Checked
afterwards (01:00 Eastern): crm-test reports 0.266.0; the outreach
seeder's dry run finds 0 changes after the restore; all six demo link
codes answer 302 to their destinations and the September postcard's first
card opens its landing page (200). The worker's own restore ran at 05:00
UTC the same night after the app-table reset (`sandbox demo links: 6
created, 0 present, 0 skipped` in the worker log), and the codes answered
302 again afterwards. The original item follows.

45. **The training sandbox loses every presenter and partner-event link at
    04:00 UTC, and the demo events had none to lose** (10-11-26, Doug's
    request: demo events with presenters that are also related to a partner
    and a funder). The golden baseline dates from 09-07-26; `c_event_presenter`
    and `c_partner_profile_event` were built after it, and the reset's own log
    names them as the two tables it truncates nightly. **Built (v0.250.0):**
    `enrich_training_data.py` gained `add_event_showcase` — presenters through
    the application's own `add_presenter` (a mentor's biography, title and
    photo copied; a guest `Presenter`-typed Contact created), the partner and
    funder links, `showPresenterBios`, and `topics` (also emptied nightly);
    `seed_training_data.py` gained `stamp_management_teams` (#40a);
    `deepen_showcase_records.py`'s partner relate named the host link removed
    on 10-07 and now names `sponsoredEvents`. All feature-detected, idempotent,
    merge-only; dry runs clean against crm-test 10-11-26 (27 enrichment
    changes, 8 partners + 6 funders missing their team). **Owed — Doug's
    morning after a reset, with no release test running:** the three
    `--apply` runs, the audit and containment checks, then on the droplet
    `purge-deleted --apply` and `baseline --apply`, then `reset --apply` by
    hand and the event, partner and funder opened as Mark Marketing, Partner
    Manager and Sally Sponsor (`SANDBOX-RESET.md` § *Re-baseline*).
    **Step page, every command with a copy button:**
    https://claude.ai/artifact/VSrvvKB49MkmzA2dgHRsfS (Doug's private page,
    written 10-11-26). **When:** the morning after a nightly reset — the CRM
    half runs at 04:00 UTC, which is midnight Eastern on daylight time (23:00
    the evening before once clocks go back on 11-01-26) and the app half an
    hour later, so any time after 01:05 Eastern — on a day with no release
    test running, because the capture freezes whatever is on crm-test. Two
    things the dry run could not prove: (a) whether the intake API key's role
    may CREATE `CEventPresenter` — the org key reads it (handoff § 2); a 403
    on the enrichment apply is the stop-and-report case (the
    `run_with_admin.py` launcher supplies only the `ESPO_ADMIN_*` variables,
    which this script does not read); (b) a tester's half-made record left
    on crm-test at capture time becomes pristine. **Still owed 10-18-26**,
    and the gap has grown: the droplet's baseline is still 09-07-26 and the
    reset of 10-18 truncated **ten** tables newer than it —
    `c_engagement_partner_profile`, `c_event_presenter`,
    `c_outreach_campaign`, `c_outreach_campaign_event`,
    `c_outreach_campaign_partner_profile`, `c_outreach_touch`,
    `c_partner_profile_event`, `c_partner_profile_mentor_profile`,
    `c_prospect`, `c_sponsor_profile_mentor_profile` — so the prospect and
    outreach arc's seeder stage (#51) should land before the same recapture,
    or the recapture is done twice. **That stage is built (v0.266.0,
    10-20-26):** `scripts/sandbox/seed_outreach_data.py` (seventeen leads,
    six campaigns, ten touches, two converted companies and three contacts,
    an engagement's two referring partners, the two additional managers —
    which covers four more of the ten tables), run as the CRM administrator;
    and the demo campaign links, which live in the application's database,
    are put back by the worker after every reset with fixed codes
    (`campaigns/sandbox_demo.py`, Doug's ruling 10-20-26, option 1) or on
    demand at `/setup` → Operations → *Sandbox demo campaign links*. **Applied
    on crm-test 10-20-26 04:17 UTC** (52 changes, a second dry run 0, read
    back under the org key; the November postcard's list selects exactly the
    three leads `training/demo-records.md` names), so it survives only until 04:00 UTC
    on 10-21-26 unless the recapture runs today. **The step page is rewritten
    for it** (revision 2.0, 10-20-26 00:25, same address): push, the four
    seeders with today's dry-run counts, the Operations job, the recapture,
    the check as Mark Marketing.


**RESOLVED 2026-10-12 — an info@ submission "that created a partner" never
did, and nothing was lost.** Doug asked why the partner from reference
`020223a3` could not be seen. The row is an inbound info@ email (a funder's
sponsorship-payment notice, 10-02-26), not a partner form; its delivery
created the sender's Contact and an Information Request, exactly its scope.
The "partner" was a staff comment on the row, "Added PNC Bank to Partners.",
written six seconds before Approve. Read as administrator on production:
no Company, partner, funder or Contact named PNC exists; nothing
partner-shaped was created or edited on 10-02/03; the Action Log holds no
partner action; and the commenter is in no Partner Management team and
holds no role that creates a partner profile, so the comment describes
something outside the CRM. No defect. Two lessons kept in
`submission-admin.md`: an email never creates a company, and a comment is
a note, not a record. Follow-up is Doug's: ask the commenter where PNC was
added, or enter PNC Bank as a **funder** (the payment makes it one).
**How it was read:** a submission reference is the first eight characters
of the row id; the production row came from `/ops/api/submissions` under
Doug's portal session, and the CRM-side checks ran as Doug's administrator
session in the browser — crm-test's receipts are emptied by the nightly
reset, so a reference that matches nothing there is a production one.**

**RESOLVED 2026-10-11 — #40: verified live by Doug on crm-test as
sally.sponsor after the v0.250.0 deploy: Funder Management listed all the
sandbox funders (grid read 200 at 16:19 UTC in the web log). The nightly
reconciliation re-heals the sandbox after every reset, so no re-baseline
is needed; the morning-after look is the reconciliation's own log line.
Left behind as a separate data gap: nine production partner records with
no company linked — see the Data cleanup section.**

40. **The training sandbox's funders were invisible to the Funder Management
    demo login** (found 2026-10-07 during the Phase B live pass, section 5).
    Sally Sponsor's role (Sponsor Manager Role, the roles standard) reads
    `CSponsorProfile` at **team**, and none of the six sandbox funders carried
    a team or an assigned user, so her grid was empty while an administrator
    saw all six (administrators bypass ACL). The demo in `training/demo-records.md`
    ("Open: Harrowgate Family Trust") predates crm-test being brought to the
    roles standard on 2026-09-13, which is the likely moment it broke.
    **Worked around 2026-10-07:** all six funders were put in the Sponsor
    Management Team on crm-test by the configuration administrator (data only,
    no role change). **Owed:** (a) ~~the nightly reset restores the data
    snapshot, so this is gone by morning unless the sandbox is re-baselined~~
    — **the seeder stamps it now** (10-11-26, `stamp_management_teams` in
    `seed_training_data.py`, merge-only, both management teams on every
    partner and funder profile); it holds once the re-baseline in #45 is
    captured; (b) check whether production's funder records carry
    the Sponsor Management Team or assigned users — if they do not, every
    non-admin Funder Management user on production sees an empty grid too, and
    the fix is data (teams on the records) rather than the role; (c) the same
    question for partners, whose role reads at **all** today and so hides
    nothing, but would if the standard ever tightened it.
    **2026-10-11 — counted and built (Doug's ruling, option B):** production
    has 4 funders with 1 in the team and 31 partners with 17 (and 9 partners
    with no company at all, a separate data gap not yet looked at); crm-test
    8 funders with 2, 9 partners with 1 — (a) confirmed, the reset un-teamed
    them. **v0.250.0** (pushed 10-11-26 12:13) adds a phase to the worker's
    nightly stamp reconciliation that merges the domain team onto every
    partner / funder record, its company and its contacts, on every
    deployment, every night — no re-baseline, no console run. **First pass
    ran on deploy, 10-11-26 16:15–16:17 UTC, no errors:** production
    `teamRecords 35, teamHealed 27`; crm-test `teamRecords 17, teamHealed
    14` (the six sandbox funders, their companies and contacts joined the
    Sponsor Management Team, named one by one in the worker log). **Owed:**
    sally.sponsor seeing all eight sandbox funders in Funder Management
    (and again the morning after a reset); the production partner records
    with no company (9) remain a separate data gap; then resolve.


**RESOLVED 2026-10-11 — #43 and #44 verified live by Doug on crm-test from the
step page https://claude.ai/artifact/MrVb46cEZE5cdngyzo4NKZ, every step
matched, confirmed in the web log: "+ Add funder" as sally.sponsor answered
200 at 15:54:30 UTC (10 CRM calls), Wendy Kay's Events tab as partner.manager
200 at 15:55:46, an engagement's Events tab as joe.mentor 200 at 15:56:51.
Still open from #43 (c): whether a team-read funder manager can see the
company on an existing, unowned funder record — that is #40.**

44. **A contact's Events tab in the directory 403'd for every
    non-administrator** (found 2026-10-11 by Doug as Pat Partner, opening the
    contact he had just created through "+ Add partner"): *your CRM role is
    missing read access to CEventRegistration records*. The Mentor Role, the
    Partner Manager Role and the Sponsor Manager Role hold no access to the
    registration record type on crm-test or production, and the tab read the
    registrations as the user — as did the engagement record's Events tab in
    Client Management, which no mentor can have seen work either. **Fixed in
    v0.249.2** (pushed 10-11-26 11:42) by Doug's ruling, option B: the user's
    own read of the contact / the engagement's contacts gates the tab, and
    the history reads under the org-wide key (the partner / funder Events
    tab rule). Step page for #43 and #44 together:
    https://claude.ai/artifact/MrVb46cEZE5cdngyzo4NKZ (private, *Quick-Add
    Live Check*, written 10-11-26). **Owed:** (a) the live check after the
    push — the same contact's Events tab as partner.manager shows the history (empty is fine for
    a contact with no registrations: "no events", not a red message); (b)
    an engagement's Events tab as a real mentor on crm-test, never seen
    working by a non-administrator.

43. **"+ Add funder" as a real non-admin was refused by the CRM's assignment
    check, misreported as a missing Contact grant** (found 2026-10-09 by Doug
    on crm-test as Sally Sponsor; the first run of the quick-add create path
    as a non-administrator, which #20 said had never been proven). The Sponsor
    Manager Role holds Contact create; its Assignment Permission is *not-set*
    on both CRMs, and the contact was created with no assigned user and no
    team, so EspoCRM answered `Assignment failure: assigned user or team not
    allowed` and the app's 403 wording blamed the create grant. **Fixed in
    v0.249.0** (pushed 10-09-26 22:29): the new contact is owner-stamped like
    the profile on both doors, and the hint names an assignment refusal.
    **The v0.249.0 live check (10-09-26 22:36 UTC+4) got one step further
    and found two more defects, fixed in v0.249.1 (pushed 10-09-26 22:52):**
    the contact's company link was refused because the company was unowned
    (`cannotRelateForbidden`, Account read), and the company match ran as
    the user, so each attempt created another same-named Account (three
    "Acme Bank" rows on crm-test, gone with the reset). The match, the team
    lookup and the ownership now ride the API client; see the changelog.
    **Owed:** (a) the live check after the next push — "+ Add funder" on
    crm-test as Sally Sponsor saves, and the funder's Contacts table shows
    the contact;
    ~~(b) "+ Add partner" as Pat Partner the same way~~ — **done 2026-10-11
    by Doug** (a partner for "Acme Bank and Loan" with Wendy Kay as the
    contact saved on v0.249.1 and the contact opened from the directory); (c) the company is
    still created unowned under the org-wide key — whether Sally can see it
    on her new funder record is #40's question, not this one; (d) the orphan
    `Account` "Acme Bank and Loan" the failed run left on crm-test — gone
    with the nightly reset, nothing to do.


39. **RESOLVED 2026-10-07 — Phase B of the mailing-list and event-sponsorship
    plan, the partner / funder pickers and the Events tab (v0.239.0).** The
    client-count fix was pushed the same day (crm-test and production both
    built from 951db7e) and re-checked as Sally Sponsor: Harrowgate → Events
    reads *Became clients 1* on the Pricing for Profit row. Every half of the
    pass has now run as a real non-admin. Still open, tracked elsewhere: the
    `CActionLog.record` entity list (CRM prerequisites) and the hand removal of
    `partnerHost` on crm-test (handoff § 5). Original record: **Live pass run
    by Doug on 2026-10-07 as an administrator: every step matched** — the
    pickers, the save, the CRM record's Partners and Sponsor Profiles panels,
    the Events tab on both records, and production showing Funders only. What
    an administrator CANNOT prove is the role half, because administrators
    bypass ACL: that the Marketing Admin Role's read-all grant fills the
    pickers, that the foreign-record denial is retried as the admin account,
    and that the Events tab counts reach a team-scoped Funder Management user.
    **The non-admin halves were then run by Claude on 2026-10-07 in the
    browser, with temporary passwords on the three sandbox logins (restored by
    the nightly reset):** as Mark Marketing the pickers listed ten partners and
    six funders, a relate and an unrelate both saved with the web log showing
    *retrying as the provisioning admin*, and the CRM record held the links;
    as Partner Manager the Northgate Events tab showed the one event with its
    counts; as Sally Sponsor the Harrowgate Events tab showed TWO events (she
    already sponsored *Pricing for Profit* in the demo data) with registered
    and attended counts — and **"Became clients" read "—" on both**, which was
    a real defect: `CEngagement` has no `contactId`, the lookup 400'd, and the
    programme conversion report had the same latent fault. Fixed in the
    working tree (`primaryEngagementContactId`), **not yet pushed**. **One
    re-check owed after the next push:** Harrowgate → Events as Sally reads
    *Became clients 1* on the Pricing for Profit row (the attendee's
    Brightline engagement postdates it). The original checklist, for the
    record:
    - As a **Marketing Admin** (not an admin — admins bypass the read-all
      grant this exercises): open any event in Event Administration → Edit.
      The *Sponsorship* group shows a Partners and a Funders picker listing
      the profiles. Tick a partner and a funder, Save. Expected: the Overview
      facts show both names; the CRM's own Event record shows them under
      Partners / Sponsors; the stream carries "Event Sponsors Updated". The
      relate ran as the admin account only for the foreign half — check the
      log for "retrying as the provisioning admin". Untick one, Save: it is
      removed, the other stays.
    - As a **Partner Management** user: open that partner in Partner
      Management → Events. Expected: the event row with registered / attended
      / became-clients counts and the totals tiles; "—" only where a read
      failed. Same on Funder Management for the funder.
    - On production (no partner link yet): the editor shows **Funders only**,
      and Partner Management's Events tab shows the "does not link events to
      partners yet" explanation rather than an error.
    Also owed: the hand removal of `partnerHost` on crm-test
    (`cevent-partner-sponsorship-crm-handoff.md` § 5) — the app does not
    read it, so this pass does not depend on it.

- **The company-website hold (v0.238.0) passed live on crm-test** (was item
  39; raised and closed 2026-10-07). Doug ran the partner-form script
  (`Company Hold Test Script`, the standing page): the hold, the *Same
  company* decision (company reused, website unchanged, type gained
  Partner), and the *Different company* decision (a new Account and partner
  record under the qualified name) all behaved as specified. Two things the
  pass found that are NOT the feature: (1) **the crm-test intake API role
  refused the Partner Management Team stamp** — `CustomAppAPIRole` had
  Assignment Permission not-set and the user no teams, so *every* partner and
  sponsor submission on crm-test failed at the profile create once the roles
  standard gave the role Team read (production skips the stamp because its
  API user cannot read Teams — item 16); fixed on crm-test during the pass,
  and production's #16 now owes Assignment Permission = all alongside Team
  read. (2) crm-test's Intake Submission layouts predate the receipt
  redesign (`cintake-submission-redesign.md` §2): the page shows the dead
  `status` field, not `intakeStatus`/`intakeMessage`; Doug is not concerned,
  so it stays as a note. Still unrun: the client-intake variant (the hold
  code path is shared; what differs is only which form field names the
  company). The `Held-Company` CRM option is item 11.

- **crm-test writes attachments again, and the event Overview tab is verified
  live** (was item 32 and the first sub-bullet of item 20; raised 2026-09-16,
  closed 2026-09-20). Two things had to hold together, and both do:
  - **The droplet.** Doug copied `scripts/sandbox/reset_crm_sandbox.py` over
    `/usr/local/sbin/reset_crm_sandbox.py` and ran
    `chown -R 33:33 /var/www/espocrm/data/espocrm/data/upload` once. The repair
    was confirmed **after** the following 04:00 UTC reset (2026-09-18): the
    upload folder was owned by `33:33`, no entry belonged to any other user,
    and the installed script matched the repository copy by checksum. That is
    the half that matters — the fix had to survive a reset, not just precede
    one.
  - **The application.** Doug ran the crm-test browser pass and reported every
    check passing: a graphic uploads through `/events` and the editor shows
    **Graphic saved.**, and the event Overview tab renders the record —
    facts left, graphic and rich text right, a dash in each empty slot.
  Production has no nightly reset and was never affected. The diagnosis is kept
  in memory as `sandbox-reset-upload-ownership`, because "uploads fail on
  crm-test only" reads as an application defect and is not one. One caveat kept
  for the record: the Overview tab's ACL half is only as verified as the account
  the pass used, so a later "fields missing" report starts at field-level ACL,
  not the renderer.

- **The mentor detail popup (v0.220.0) is verified live** (was item 31, raised
  and closed 2026-09-01 — the day it shipped). Doug tested the new UI on the
  live system and reported it working well: the popup renders its panels and
  the assign-from-popup flow behaves. Closed on his report. One caveat kept for
  the record: the item's ACL half (which fields a *non-admin* Client
  Administration user's field ACL hides in the popup) is only as verified as
  the account the pass used — if a staff user later reports "fields missing"
  there, start at field-level ACL, not the renderer.

- **Rich-text images and the signature logo are live and verified** (was item
  29, raised and closed 2026-08-31). v0.218.0 (formatting buttons, Insert
  image, the shared inline-attachment pipeline across the session tools,
  Client Administration and My Mentor Profile) and v0.219.0
  (`ORGANIZATION_LOGO_URL` + the signature editor's Insert-logo button) are
  live on all three apps; crm-test's `CEngagement.description` is converted to
  wysiwyg, so its Notes column is rich; Doug ran the non-admin pass and the
  logo deployment on crm-test the same day and reported everything working,
  including the logo arriving in an external mailbox. The one piece that is
  not done is production's field conversion, which waits for a Sunday slot and
  is tracked under *CRM prerequisites outstanding*.

- **The v0.213.1 `/ops` changes are verified** (was item 28, raised and closed
  2026-08-26). Doug exercised **both halves on crm-test** the day after they
  shipped, and both behaved:
  - Closing an info-request submission whose `CInformationRequest` no longer
    exists gives the ordinary **green** confirmation with the "nothing to update
    there" note, and the row closes. crm-test manufactures this condition on its
    own every night — the CRM is restored at 04:00 UTC, the app's tables not
    until 05:00 — so it is the one environment where the case is easy to reach
    deliberately.
  - The page opens on **Open (not closed)** with the dropdown showing it, and
    the `total` chip clears every filter and brings closed rows back. The
    boot-time `syncFilterSelects()` was the half most likely to be wrong; it
    is not.

  **Not separately re-checked on production, and deliberately not tracked as
  owed.** Neither half has an environment-specific dependency: the write-through
  runs under the org-wide API key on both, and the filter default is identical
  static JS. Worth knowing rather than verifying — prod is the real info@ queue,
  so staff there will notice the front page now opens on open work instead of
  the whole archive.



- **`Analytics Admin Team` exists in both CRMs** (was item 17, closed
  2026-08-21). Nobody had checked; the first run of the rewritten conformance
  check (`scripts/preflight_crm.py`, `ac6f1b4`) reported all **7** teams named in
  `core/config.py` present on **both** instances, which hold 9 teams each and
  **identical lists**. This item was one of three failures that run was predicted
  to find, and two of the three predictions were wrong — the check is what proved
  it. Evidence and the rest of that sweep:
  `prds/chapter-network/phase-1-crm-config.md` § *Measured, 2026-08-21*.

- **The calendar invites filed as documents are gone** (was item 24, raised and
  closed 2026-08-23). Doug ran the cleanup on **production** through `/setup` →
  Operations the same day it shipped, and the app's own job record is the
  evidence: two dry runs (16:48, 16:55 UTC) both planned **45 documents across
  30 records**, and the apply at 16:57 — reason *"Remove existing ics files from
  production system"* — reported **"Archived 45 of 45 document(s)"** with no
  failures. `app_document` now reads 45 `Email attachment` rows archived against
  95 still active, which matches the plan exactly. Every one of those files sits
  in its record folder's `_Archived` subfolder and can be restored; nothing was
  deleted.

  Two things this settles beyond the cleanup itself. The **archive path has now
  run for real, at scale** — it had been exercised only by tests, and crm-test
  could not rehearse it ([[crm-test-app-data-empties-nightly]]). And the
  **v0.208.1 Operations-tab fix is verified live by that same sequence**: the
  16:48 dry run is the one that showed "done" and nothing else, which is what
  surfaced the defect; the 16:55 re-run showed the plan, and only then was it
  applied. crm-test remains unrehearsable and unnecessary here.

- **`CMentorProfile.lastClientAssignedDate`** (was item 24, raised and closed
  2026-08-23). The Date-Time field recording when a mentor was last given a new
  client, shipped feature-detected in v0.207.0 and inert until the CRM caught
  up. **Built on both CRMs**, and the ACL both halves depend on is confirmed:
  - **crm-test** — a live Assign stamped the mentor as
    `doug.bower@cbmentors.org`, a `type = regular` user, so the grant was
    exercised rather than bypassed.
  - **production** — read from the role definitions as admin (a write test
    would have proved nothing, since an admin bypasses ACL): the **Client
    Assignment Role**, the only role attached to the Client Administration
    Team, grants `CMentorProfile` `read: all` **and `edit: all`**, and the role
    carries **no field-level locks at all**, so the new field is not blocked.
    Five of the team's eight members are `regular`, so real staffers exercise
    it. Roles merge by the most permissive level, so nothing attached elsewhere
    can revoke this.

  Prod carries no historical values and needs no backfill — the date appears on
  each mentor the next time they are given a client. The **training sandbox was
  backfilled** (`stamp_last_assigned` in `seed_training_data.py`, from the
  latest `engagementAssignedDate` on the engagements each mentor holds), gained
  two clients assigned inside the last month so **Assigned (30d)** is not zero
  across the roster, and was re-baselined so the nightly restore keeps both.
  Handoff: `cmentorprofile-last-client-assigned-field.md`.

- **Analytics on the record views — the last two surfaces** (was item 0,
  decided 2026-07-28, `prds/analytics-app-plan.md` §17). **Both were built the
  same day the ruling was recorded and the item was simply never closed** —
  found 2026-08-16 while picking it up as new work.
  - **Company** — `44d7562` built the full record page at
    `/directory/companies/record/{id}`: the View Contact shell (Overview +
    Analytics, header/footer, single-tab lock) minus Communications, since
    companies talk through their people. `DirectoryConfig.company_page` gates
    the route mount and the `/session` flag; the grid's row-name click opens it
    in a stable named window while the View pop-up and preview strip stay for
    browsing, exactly as ruling 1 asked.
  - **Client** — no screen of its own, per ruling 2. `sessions/service.py` puts
    `clientProfileId` in the engagement detail payload and the Analytics tab
    fetches the `CClientProfile` dashboard as a second section beside the
    engagement one.
  - Starter dashboards `record-company` and `record-client` seeded in `cf23bf0`,
    so all seven record types now have one.
  - Verified 2026-08-16: 51 directory tests + 21 analytics record tests pass,
    and `GET /directory/companies/record/{id}` serves on the deployed crm-test
    app. What is owed is the eyeball, logged under *Live verification owed*.

- **`test_a_full_event_is_NOT_refused` failed on a date roll** (was item 7,
  found 2026-08-13). The shared `make_event()` fixture hard-codes
  `dateStart: 2026-07-28`, and registration closes at `dateStart`, so from that
  date on the event was refused as closed and the EV-15 "full means waitlisted"
  assertion never ran — the suite's only red line, and a permanent one.
  **Resolved 2026-08-16:** that test now builds its own event 30 days out
  rather than inheriting the fixed date, so it tests capacity again and cannot
  rot. The shared fixture keeps its fixed date, which the date-formatting tests
  depend on.

- **Company links were one-to-one, so a second record silently stole the
  company** (was item 00) — `Account.cCompanyPartnerProfile` and
  `Account.cSponsorProfile` were both `hasOne`, so linking a company to a second
  partner/funder profile *moved* it off the first, emptying that record with no
  error. Found 2026-08-13 from a live partner whose company had been taken by a
  duplicate entered nine hours later. **Resolved 2026-08-14 → 2026-08-16:** Doug
  ruled a company can hold **many** partner and funder records (a partnership is
  often with a programme inside an organisation), and recreated both
  relationships as Many-to-One in Entity Manager — partners on prod 2026-08-14
  and crm-test 2026-08-15, funders on both 2026-08-16. Verified via the API each
  time: no link lost anywhere (removing a relationship never drops the column),
  the link names match across environments (`partnerCompany` /
  `cCompanyPartnerProfiles`, `sponsorCompany` / `cSponsorProfiles`), and a
  functional test on crm-test confirmed two records now share one company with
  neither losing it. `CClientProfile.linkedCompany` stays `hasOne`
  **deliberately** — see the ruling in CLAUDE.md.

- **Events: prod schema migration not applied** (was item 18) — the Events
  change list had been applied to crm-test only, leaving prod short 16 fields,
  3 enum additions, 4 `readOnly` flags still set and the `partnerHost` link.
  **Resolved 2026-08-08:** Doug applied the whole list by hand in Entity
  Manager. Verified by running `scripts/probe_events_schema.py` inside the prod
  **web** container and diffing the output against a crm-test run: all 26 items
  present, and the probe reports "No blocking schema problems found" where it
  previously reported four fields whose values EspoCRM would silently strip.
  Only four differences remain and none are on the change list —
  `CEvent.duration` default 300 (prod) vs 3600, an extra `emails hasChildren →
  Email` link on prod, and empty-vs-unset defaults on `attendanceSource` /
  `followUpsSent`.

  **Two traps this exposed, both now recorded in
  `cevent-entities-crm-handoff.md` §2.4:**

  1. **The probe does not check link naming.** The `partnerHost` relationship
     was created **reversed** — prod had `CEvent.hostedEvents` → CPartnerProfile
     with the foreign link named `partnerHost` — and the probe still reported no
     problems, because it only verifies that the two entities exist and that the
     must-write fields aren't `readOnly`. Only a field-by-field diff against
     crm-test caught it. Diff the two instances; don't trust the clean exit.
  2. **The Create Link dialog inverts what you type.** A panel's Name/Label
     define the link that *points to* that panel's entity, so the link is stored
     on the **other** entity. Building from Event with Partner Profile on the
     right, the LEFT panel Name creates the link on **CPartnerProfile** and the
     RIGHT panel Name creates the one on **CEvent**. Specifying it the intuitive
     way round produced the reversed link twice before the labels
     (`GET /I18n?scope=<Entity>`) settled the mapping.

  **Also settled:** prod's `CEvent` legitimately holds **0 records** — the
  entity was never connected to Google, so CBM's org calendar exists only on
  crm-test (94 rows). This is not an ACL blind spot in the intake API key. It
  also means `publishToWebsite` has nothing to protect on prod yet, and the
  first published event there will be a real one rather than one hidden among
  internal meetings.

- **Account type stamp wrote a field that no longer exists** — found
  2026-07-24 on prod, where `Account.cAccountType` had been removed; all four
  intake orchestrators wrote it, and EspoCRM silently ignores unknown
  attributes, so the type stamp stored nothing. **Resolved 2026-07-28:** the
  Account entity is presented as **Company** and its type field is
  **`cCompanyType`** (Doug). A live probe found `cAccountType` gone from
  **both** CRMs and `cCompanyType` identical on both — multiEnum
  `['', 'Client', 'Sponsor', 'Partner', 'Other']` — so the fix is a straight
  retarget, no feature detection. All four orchestrators now write
  `cCompanyType`, and the sponsor form's value changed from `"Donor/Sponsor"`
  (rejected by the CRM — it is not an option) to **`"Sponsor"`**. The drift
  monitor (`core/schema_contract.py`) was retargeted with it. Verified live on
  crm-test: Client/Partner/Sponsor each stored, `"Donor/Sponsor"` refused.

- **Account-level partner fields duplicated (and contradicted) the partnership
  record** — found 2026-07-24 during Doug's partner review; `cPartnerStatus`,
  `cPartnerContactCadence`, `cPartnerType`, `cPartnershipStartDate` and
  `cPartnershipAgreementDate` were editable on the Company card while the grid
  and Overview read the `CPartnerProfile` twins, and live data had already
  drifted apart (Glide: Account "Monthly" vs partnership "As-Needed"; every
  Account "Prospect" regardless of real status). **Resolved 2026-07-25:** Doug
  deleted all five CRM-side, verified MISSING on crm-test AND prod, and
  v0.153.0 removed the app's references (the Company group is now organization
  type + announcements). The `cIndustrySector` stamped default was cleared in
  the same pass — see item 7 for the stored values it left behind.

30. **Production's `Data Integrity Team Role` is attached to NO team** (found
    2026-08-31 by the § R4 roles capture; crm-test attaches it to Data
    Integrity Team). Members of production's Data Integrity Team currently
    hold no CRM grants from this role — same class as the twice-before
    attachment losses ([[espo-403-diagnosis-merged-team-roles]]). Fix is one
    admin action in production EspoCRM: Roles → Data Integrity Team Role →
    Teams → add *Data Integrity Team*. Verify as a member of that team, not
    as an admin.
