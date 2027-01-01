# 177 — Accept the terms at first sign-in

Last Updated: 01-01-27 13:22 · Revision 1.2 — change log at the end.

## The problem, in Doug's words

12-29-26: "ask them to accept the terms at first sign-in; open it as a topic." His answer to 130.12.

Members who join through a registration form accept the terms there. A new chapter's technical person, whose administrator account a script makes, and the mentors loaded with a chapter's existing records never see a form.

## Facts

- F1. Verified on Cleveland's production, 01-01-27, by a read-only count under the application's own key (totals only): 41 active sign-ins, 36 regular and 5 administrators. 39 have a member profile; the 2 without one are administrators. Whether those 2 are people or service accounts was not checked.
- F2. Same count: all 39 profiles have `termsAccepted` and `ethicsAgreementAccepted` ticked; one has no `mentorCodeAccepted`.
- F3. Same count: 35 of the 39 have all three Contact consents (`cTermsOfUseAccepted`, `cPrivacyPolicyAccepted`, `cCodeOfConductAccepted`). Three have none of them, one has only the code of conduct; one profile of the 39 has no readable Contact.
- F4. Not known: whether those ticks were made by the members or set when the records were loaded. The fields are yes or no and hold no date.
- F5. Verified in the code: `portal/router.py` lets any active internal user sign in; each application checks its own team on each request, so a page on the home page alone does not stop a direct link to an application.
- F6. Verified in the code: the volunteer form writes the three Contact consents and the profile's `termsAccepted`, `mentorCodeAccepted` and `ethicsAgreementAccepted`; the member form writes the three Contact consents and `termsAccepted` only (ruling MR3 of topic 130).
- F7. Verified in the code: the addresses of the terms, privacy policy, client code of conduct and mentor code of ethics are settings a chapter can change (`core/config.py`, `policy_*_url`).
- F8. Verified in the code (`frontend/shared/legal-links.js`): "Code of Conduct" opens the mentor code of ethics on the volunteer form and the client code of conduct on every other form, the member form included.
- F9. Verified by reading Cleveland's two public pages on 01-01-27 (both effective June 8, 2026): the client code is about preparing for sessions and honest information from the business owner; the mentor code covers client confidentiality, conflicts of interest, no soliciting, and use of the chapter's tools, the CRM included. Other chapters' documents were not read.
- F10. Verified in the code (`core/app.py`, `core/signin_guard.py`): one central check already refuses a staff request before any work is done, and `frontend/shared/busy.js` covers the page in answer; the sign-in and sign-out requests always pass.
- F11. Read on Cleveland's production and on the Association's CRM, 01-01-27 (field definitions only): the record types User and Contact can both take new fields; neither has a field for a date of acceptance; no sign-in is linked to a Contact by the CRM's own link.
- F12. Verified in the code: staff sign in at two places, the portal (`portal/router.py`, `/api/portal/login`) and the shared sign-in box, which posts there; `assignments/auth.set_session` writes every session. The central check sees every path holding `/api/`, the public forms' included.
- F13. Verified by a search of the repository: only the public forms and the training scripts write the three Contact consents. No import of a chapter's existing records found in the repository writes them.
- F14. Verified by reading the training scripts: most training people have the profile's `termsAccepted`, and only the showcase script writes a Contact consent. The live training records were not read.

## Rulings

- **TS1 (01-01-27).** Everyone with a sign-in and no recorded acceptance is asked, administrators included. Existing ticks are trusted. Doug: "a".
- **TS2 (01-01-27).** The page asks for the same acceptance as the person's registration form, with one tick: terms of use, privacy policy and code of conduct. A mentor's code is the mentor code of ethics; everyone else, an administrator with no member profile included, accepts the code the member form uses. Any missing tick brings the whole page. Doug: "a".
- **TS3 (01-01-27).** Every member, mentoring or not, accepts the mentor code of ethics as their code of conduct. The member form opens the same document. This changes ruling MR3 of topic 130, under which the member form does not ask for the mentor code. Doug: "a".
- **TS4 (01-01-27).** The date of acceptance is kept, in a new CRM date field at every chapter, filled by the volunteer form, the member form and this page. An administrator may set "Terms last changed on" in System Settings; anyone whose acceptance is earlier, or has no date, is asked once at their next sign-in. While the setting is empty, nobody is asked again. Doug: "a".
- **TS5 (01-01-27).** The page stands in front of every application. Until the person accepts, the server refuses their staff requests and whichever page they opened shows the terms; afterwards they carry on to the page they wanted. When the CRM cannot say whether a person accepted, they are let in and checked again later. A sign-in made directly to the CRM is outside this. Doug: "every application".
- **TS6 (01-01-27).** A person who does not accept goes no further and nothing is recorded. The page has two buttons, **Accept and continue** and **Sign Out**, and a line saying whom to ask. They see it again at their next sign-in. Staff can see who has not accepted. Doug: "a".
- **TS7 (01-01-27).** At the Association the training people are marked as accepted, with a date, before the next baseline is saved; one named sign-in is left unaccepted for tests. The code has no exception for training sign-ins. The administrators' own acceptances must be in that baseline too. The switch is turned on there only as part of the sitting that saves that baseline (D8). Doug: "a".

## Options considered

Question 1, who is asked. A, everyone with no recorded acceptance: one rule, catches anyone who slips through; stops 2 to 6 people at Cleveland once and trusts existing ticks. B, only the technical person and loaded mentors: stops nobody at Cleveland; depends on marking each one. C, everyone once: an acceptance known to be the member's own; stops all 41. Recommended A; Doug chose A.

Question 2, what is accepted. A, the same as the registration form: everyone has accepted the same things however they joined; a person with one tick missing sees all three again. B, terms of use and privacy policy only: shortest; a loaded mentor never accepts the mentor code. C, only the missing documents: nobody is asked twice; the page differs from person to person. Recommended A; Doug chose A.

Question 3, the code for a member who does not mentor. A, the mentor code for everyone: covers confidentiality and use of the chapter's systems, and exists; parts are about mentoring. B, a new member code with its own setting: every line applies; each chapter must write it. C, the client code as now: no change; written for the business owner being mentored. Recommended A; Doug chose A.

Question 4, the date and a change in the terms. A, keep the date and ask again after "Terms last changed on": a chapter can show who accepted the current terms; a CRM change at every chapter, and everyone without a date is asked the first time. B, keep the date and never ask again: no interruption; a change is handled by email or Chapter News. C, ticks only: no CRM change; no proof of when or of which text. Recommended A; Doug chose A.

Question 5, what the page guards. A, every application: nobody sees a client record before accepting; a fault could stop people everywhere, so more testing. B, the home page only: smaller; a link or a bookmark goes around it. Recommended A; Doug chose A.

Question 6, a person who does not accept. A, they go no further and nothing is recorded: least to build; a refusal is silent. B, a recorded refusal emailed to administrators: staff hear at once; more to build, and misses those who close the page. C, a limited number of Later presses: no urgent work stopped; client records seen before accepting. Recommended A; Doug chose A.

Question 7, the training sign-ins. A, the acceptance in the baseline and one sign-in without it: no special case, a tester always has an example; a new baseline first. B, training addresses never asked: no new baseline for trainees; an exception in the central check, and real administrators still asked daily. C, everyone asked daily: nothing to do; every exercise starts with the page. Recommended A; Doug chose A.

## The chosen design

Decisions made by the design session to carry out the rulings. Doug reviews them with the plan.

- **D1. Where the acceptance is kept.** A new CRM date field, `cTermsAcceptedOn`, on the Contact and on the User. The User is the sign-in, and every person the page can meet has one, so an administrator with no member profile is covered and the acceptance is never kept only in the application's database, which the Association's nightly reset empties. The Contact's copy is the person's own record and is what the registration forms fill.
- **D2. Who counts as accepted.** The later of the two dates is the person's date. With a date, they have accepted, unless "Terms last changed on" is later than it; the same day counts as accepted. With no date, they have accepted when all three Contact consents are ticked and "Terms last changed on" is empty. The profile's ticks are not read: three Cleveland profiles are ticked whose Contact is not (F2, F3). A person with no Contact and no date is asked. The Contact is the one of the person's own mentor profile: the profile whose chapter address is the sign-in's user name. Staff may sit in the Assigned Users of somebody else's profile, and one person's acceptance is never another's. Somebody whose two addresses differ is asked once, and only the date on their sign-in is written.
- **D3. When it is checked.** At sign-in, and the answer is kept in the signed session. An open session is never interrupted, because TS4 says "at their next sign-in". A session from before the switch was turned on is left alone until its next sign-in.
- **D4. When the CRM cannot answer.** The person is let in, a warning is logged, and the check is made again when their membership is next re-read (`MEMBERSHIP_REFRESH_SECONDS`), never sooner than that after a failed check. A provisioning account that is not an administrator, or either field missing or Read-only, counts as no answer.
- **D5. What is refused.** While the session says the terms are owed, every staff request is refused before any work is done, with its own reason, `terms_required`, beside the existing `signed_in_elsewhere`. Always let through: sign-in, sign-out, the session read, the page's own two requests, the browser's failure reports, the forgotten-password requests, and every public form, survey, event and webinar request. Worked example of the danger: a signed-in person fills in a public form in the same browser; that submission must never be refused. The list is held in one place and tested against every route the application has, so a new public route cannot be refused unnoticed.
- **D6. The page.** A full cover drawn by one shared script on whichever staff page was opened, in the public forms' wording: "I have read and agree to the Code of Conduct, Terms of Use, and Privacy Policy", each name opening the chapter's document in a new tab, the code of conduct being the mentor code of ethics (TS3). One tick, then **Accept and continue** and **Sign Out**, and one line saying whom to ask. **Accept and continue** is never disabled: pressed without the tick, it says to tick first (UI-8). Someone asked again because the terms changed is told so, with the date. After accepting, the page they opened loads. It is a notice that blocks work, outside UI-19.
- **D7. What accepting writes.** The User's date, under the provisioning administrator, because a member may not edit their own sign-in record. The Contact's date and three consents. The profile's `termsAccepted`, `mentorCodeAccepted` and `ethicsAgreementAccepted`. One action-log row with old and new values. If the User's date is not stored, the person is told and stays on the page. If the Contact or profile write fails, it is logged and the person goes on, because the User's date is enough. An administrator whose User's date is not stored may open System Settings, and nothing else, so that the switch can always be reached (the coordinator, 01-01-27).
- **D8. The Association.** Real administrators accept for themselves; a script never accepts for a real person. So the switch is turned on during the sitting that saves the baseline, with the nightly reset held: the scripts mark the training people, the switch goes on, each administrator signs in and accepts, and the baseline is saved.
- **D9. Each chapter's own documents.** The four document addresses default to Cleveland's (F7). The switch may not be turned on at another chapter until its own addresses are set; System Settings refuses with a message that says so.

## Deliberately left out

- A separate code of conduct for members who do not mentor (question 3, option B).
- A recorded refusal, and an email about one (question 6, option B).
- A date on the client, partner, sponsor and event registration forms. Those people have no sign-in.
- The text of the terms inside the application. The page links to the chapter's documents.
- A history of every acceptance. The CRM holds the latest date; the action log holds each acceptance made on the page.
- A sign-in made directly to the CRM.
- The central system, which has no CRM and no members of a chapter. Its screens are not guarded either at the Association, the one system that is both: a sign-in there that owes the terms can open them by their own address, while everyone else reaches them through their chapter's hand-over, which is guarded (accepted by the coordinator, 01-01-27).

## Tasks for the coordinator

1. **crm-date-field**
   - **What it delivers:** the CRM can hold the date a person accepted the terms (TS4, D1). Nothing changes for a member.
   - **Touches:** new `crm-plans/terms-accepted.json`, new `terms-accepted-crm-handoff.md`, `data-model.md`.
   - **Depends on:** nothing.
   - **Switch:** none; nothing reads the field yet.
   - **Changes to a chapter's system:** two date fields, stored as `cTermsAcceptedOn` on Contact and on User, by `scripts/apply_crm_plan.py` with the plan file above, at the Association first, then Cleveland's production, then each chapter with its chapter release. Not Read-only (a Read-only field drops the application's writes), not required. Additive; undone by leaving the fields unused. Each system needs Doug's go.
   - **Checks:** the dry run names two new fields and nothing else; the definitions read back on both record types; the application's key reads both; the provisioning administrator writes and clears the User's date on a test sign-in; the Mentor Administration Team reads the Contact's date as a real person who is not an administrator.
   - **Stop for Doug:** his go for each system.

2. **forms-date**
   - **What it delivers:** a person who registers on the volunteer or the member form has the date recorded, so the page does not ask them later (TS4). The member form opens the mentor code of ethics as its code of conduct (TS3).
   - **Touches:** `forms/volunteer/orchestrator.py` (also its "add mentoring to the existing profile" path), `forms/member/orchestrator.py`, `core/crm_upsert.py` (a date replaced by a later one, beside `true_wins`), `frontend/shared/legal-links.js`, `tests/test_volunteer.py`, `tests/test_member_form.py`, `tests/test_volunteer_add_mentoring.py`, `prds/130-member-registration-plan.md` (a note that TS3 changes MR3).
   - **Depends on:** nothing to build; the date is written only where the CRM has the field, read from its metadata. Task 1 before its live check.
   - **Switch:** none for the date, which is invisible and dark until the field exists. The member form is behind `MEMBER_REGISTRATION`. Undone by reverting.
   - **Changes to a chapter's system:** none.
   - **Checks:** the Contact's date is the day of submission, not of a later delivery retry; a repeat submitter's older date is replaced, never a newer one; no field in the CRM means no write and no failure; a member's profile now carries `mentorCodeAccepted` and `ethicsAgreementAccepted`, and the completeness check for a Member is unchanged; the client, partner and sponsor forms still open the client code. Live, at the Association: one submission of each form shows the date on its Contact.
   - **Stop for Doug:** no stop.

3. **guard-and-page**
   - **What it delivers:** a person with a sign-in and no acceptance meets the terms page in every application and goes no further until they accept (TS1, TS2, TS4, TS5, TS6; D2 to D7, D9). An administrator can set "Terms last changed on".
   - **Touches:** new `core/terms.py`, `core/app.py`, `assignments/auth.py`, `portal/router.py`, new `frontend/shared/terms.js` and its style, `frontend/shared/busy.js`, `frontend/shared/signin.js`, `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `setup/` (the refusal of D9), `tests/fixtures/setup_payload_before_integrations.json`, `UI-STANDARDS.md` (the page, as a recorded case beside UI-19), new `tests/test_terms_at_sign_in.py` and a browser test.
   - **Depends on:** 1 for its live check; 2 released first, so that nobody who has just registered is asked.
   - **Switch:** `TERMS_AT_SIGN_IN`, off by default, read on each request: turning it off lets everyone through at once, those on the page included. `TERMS_CHANGED_ON`, a date, empty by default.
   - **Changes to a chapter's system:** none beyond task 1.
   - **Checks:** each line of D2 as a test, the same-day case and a person with no Contact included; an open session not interrupted; the CRM failing lets the person in and asks again later; a refused request does no work; every public route passes for a person who owes the terms; the switch off leaves every answer as it is now; the field missing from the CRM leaves the page off and says so in System Settings; each write of D7 and each of its failures; a link to a record returns to that record after accepting. Live, at the Association, as a real person who is not an administrator and as an administrator with no profile, with the nightly reset held.
   - **Stop for Doug:** he reviews the page on a local copy before the release, and the live check at the Association before any chapter has the switch.

4. **staff-view**
   - **What it delivers:** staff can see who has not accepted (TS6). Mentor Administration's roster gains a filter, Terms accepted, Yes or No, and a member's record shows the date. User Administration's accounts gain the same filter and the date, which covers administrators with no profile.
   - **Touches:** `mentoradmin/service.py`, `mentoradmin/views.py`, `mentoradmin/frontend/app.js`, `users/` (service, router, frontend), `mentor-administration.md`, `mentoradmin/CLAUDE.md`, `users/CLAUDE.md`.
   - **Depends on:** 3, whose `core/terms.py` holds the one rule for "accepted"; neither screen decides it again.
   - **Switch:** `TERMS_AT_SIGN_IN`; off, neither screen changes.
   - **Changes to a chapter's system:** none.
   - **Checks:** the filter agrees with the page for every case of D2; the filters are declared to the shared toolbar (UI-31), each with its reason `yes-no`; live, one training person without an acceptance is found on both screens.
   - **Stop for Doug:** no stop; he sees it in the live check.

5. **association-baseline**
   - **What it delivers:** the training people at the Association do not meet the page, and one named sign-in does, every day (TS7, D8).
   - **Touches:** `scripts/sandbox/seed_training_data.py`, `scripts/sandbox/seed_course_records.py`, `scripts/sandbox/seed_mentor_directory.py` (the Contact's date and consents, the User's date), a run sheet `prds/177-terms-baseline-run-sheet.md`, `SANDBOX-RESET.md`, `training/demo-records.md`.
   - **Depends on:** 1, 3.
   - **Switch:** `TERMS_AT_SIGN_IN`, turned on at the Association during the sitting. Undone by turning it off.
   - **Changes to a chapter's system:** the Association's training records, by the scripts above, dry run first; then a new baseline. Needs Doug's go. The previous baseline is kept, so the night can be undone.
   - **Checks:** a dry run that names every training sign-in and the one left out; the scripts refuse every system that is not a training system and never touch a real person's record; the morning after the sitting, a training sign-in goes straight in, the named one meets the page, and Doug goes straight in.
   - **Stop for Doug:** he chooses the sign-in left without an acceptance, from the helper's proposal; he signs in and accepts during the sitting.

6. **chapters**
   - **What it delivers:** the page at Cleveland and at each chapter.
   - **Touches:** the deployment guide's steps under `prds/chapter-network/deployment-guide/steps/` (the chapter's own document addresses, the CRM plan, the switch, and the rule that an import of existing records never ticks a consent), then `guide/` by `scripts/render_deployment_guide.py`; `SYSTEM-SETTINGS-SETUP.md`.
   - **Depends on:** 3, 4, 5.
   - **Switch:** `TERMS_AT_SIGN_IN`, one chapter at a time; off again at once from System Settings.
   - **Changes to a chapter's system:** task 1's plan file, where not yet applied.
   - **Checks:** before the switch, the count of 01-01-27 is run again, read only, with D2's rule, and Doug is told how many people will be asked (about 6 at Cleveland); afterwards, one of them accepts and the date is on their sign-in.
   - **Stop for Doug:** his go for Cleveland, because members will see it; each chapter follows with a chapter release.

**Doug's words (177.4, 01-01-27)** for a person asked again: the title "Our terms have been updated", and "(chapter name) have updated their terms on (date)."

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.2 | 01-01-27 13:22 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | After the independent review: whose profile counts (D2), and what counts as no answer and when it is asked again (D4). |
| 1.1 | 01-01-27 13:06 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | Two decisions of the coordinator while it was built: System Settings for an administrator who cannot be recorded (D7), and the Central services screens left out. |
| 1.0 | 01-01-27 12:31 | Claude (Claude Code, design session) | Facts F11 to F14, the chosen design (D1 to D9), what is left out, the tasks. "Where we stopped" removed: the design is finished. |
| 0.8 | 01-01-27 12:29 | Claude (Claude Code, design session) | Ruling TS7: the Association's training sign-ins. |
| 0.7 | 01-01-27 12:28 | Claude (Claude Code, design session) | Ruling TS6: a person who does not accept. |
| 0.6 | 01-01-27 12:27 | Claude (Claude Code, design session) | Ruling TS5: every application; fact F10. |
| 0.5 | 01-01-27 12:26 | Claude (Claude Code, design session) | Ruling TS4: the date, and a change in the terms. |
| 0.4 | 01-01-27 12:25 | Claude (Claude Code, design session) | Ruling TS3: the mentor code for every member; fact F9. |
| 0.3 | 01-01-27 12:24 | Claude (Claude Code, design session) | Ruling TS2: what is accepted; fact F8. |
| 0.2 | 01-01-27 12:21 | Claude (Claude Code, design session) | Ruling TS1: who is asked. |
| 0.1 | 01-01-27 12:18 | Claude (Claude Code, design session) | The problem and the facts, with the count at Cleveland. |
