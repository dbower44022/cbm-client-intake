# 130 — Member registration: a way in for members who do not mentor

Last Updated: 01-01-27 12:42 · Revision 1.2 — change log at the end.

## The problem, in Doug's words

On 12-14-26 Doug ruled that no account is ever made by hand. Every member of any kind "must come through the register to be a mentor process so that we get them to accept terms and conditions, and are reviewed in a standard matter". He added: "There may be different processes for each type of member."

On 12-17-26: "staff and managers come through the registration form, after a design session gives it a path for members who do not mentor."

## Facts

The ten facts of the kickoff prompt (`coordination/kickoff/130-member-registration.md`) are carried here as read from the files on 12-18-26. Facts added by this session:

- F11. Verified by reading `mentoradmin/service.py` lines 74 to 81 on 12-19-26: the review statuses the code acts on are `Accepted-Provisional` and `Provisional` (mailbox stage) and `Approved` and `Active` (sign-in stage).
- F13. Verified by reading `mentoradmin/service.py` (`get_mentor_teams`, `set_mentor_teams`, around lines 1735 to 1790) and `mentoradmin/router.py` (lines 76 and 797 to 852) on 12-19-26: Mentor Administration already lets a member of the Mentor Administration Team set any permission team on a profile's sign-in, written by the provisioning administrator, once the sign-in exists. The only gate is the Mentor Administration Team.
- F14. Verified by reading `mentoradmin/service.py` (around lines 1345 to 1356) on 12-19-26: provisioning creates the sign-in with `teamsIds` set to the one team `team_name` (the Mentor Team) and makes it the default team.
- F15. From the project memory `staff-carry-mentor-role-field-rules` (11-21-26, on the Association): a staff member who is also on the Mentor Team carries the Mentor Role's field rules, and a staff write to a field mentors may not edit returns HTTP 200 and stores nothing. Not re-checked on 12-19-26.
- F16. Verified by reading `forms/volunteer/orchestrator.py` (lines 229 to 236) and `ops/router.py` (lines 1031 to 1053) on 12-19-26: a held repeat volunteer is resolved by *Make a second profile anyway* (refused for a Contact match, allowed only for a chapter-email match) or *Discard*; a member who fills in the volunteer form with the address on their Contact can only be discarded today.
- F17. Verified by reading `forms/volunteer/orchestrator.py` (lines 53, 78, 83, 175, 247) and `campaigns/config.py` (line 152) on 12-19-26: the volunteer's "why volunteer" answer is stored in `CMentorProfile.mentoringWhyInterested` (rich text); "How did you hear" in `Contact.cHowDidYouHear` and `CMentorProfile.howDidYouHearAboutCBM` (both sanitized enums); the delivery records a lead with the lead source `Volunteer application`.
- F12. Verified by reading `ambassador/lookup.py` line 54 on 12-19-26: the Ambassador Program treats a Contact typed Mentor, Member or Administrator as a member. So an ambassador who does not mentor needs nothing beyond a `Member` profile (the kickoff's fact 9 answered).
- F18. Verified by reading `mentoradmin/service.py` (lines 85 to 89 and 267 to 300) on 12-19-26: completeness requires a linked Contact and three ticks, `ethicsAgreementAccepted`, `trainingCompleted` and `termsAccepted`, for every profile whatever its type. `OPEN-ITEMS.md` #125 item 3 records that a `Member` therefore reads Incomplete.
- F19. Verified by reading `core/forms.py` (lines 81 to 85) and `forms/newsletter/__init__.py` (line 23) on 12-19-26: a form spec takes `enabled_flag`, a setting that must be true for the form to be public. The newsletter form's switch `newsletter_form` is declared in `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `setup/readiness.py` and the fixture `tests/fixtures/setup_payload_before_integrations.json`.
- F20. Verified by reading `scripts/plans/coutreach-lead-model.json` (lines 10 to 14) and `scripts/plans/cintake-submission-prospect-response.json` on 12-19-26: `CProspect.leadSource` and `CIntakeSubmission.form` are CRM choice lists, so a new public form needs a value in each, added by a plan file through `scripts/apply_plan.sh`. Without the receipt value the receipt is written without its form and a warning is logged (that plan file's own description). What `campaigns/attribution.record_lead` does with an unknown lead source was not read; task 1 checks it.
- F21. Verified by reading `core/crm_upsert.py` line 106 on 12-19-26: `Member` is already a relationship type, so appending it to a Contact already removes `Prospect`. No change is needed there.
- F22. Verified by reading `OPEN-ITEMS.md` #102 and the change log of `cmentorprofile-mentortype-member-crm-handoff.md` on 12-19-26: the `Member` value of `mentorType` is on all four CRMs (the Association, crm-test, Cleveland's production, Boston) since 12-05-26. No CRM change is needed for the profile type.
- F23. Verified by reading `prds/chapter-network/deployment-guide/steps/stage-14.yaml` (version 0.4) and `stage-04.yaml` (step 4.11) on 12-19-26: stage 14 assumes every member of staff already has a chapter mailbox from step 4.11, "Create the staff mailboxes", made by the chapter's Google administrator by hand.
- F24. Verified by reading `UI-STANDARDS.md` (revision 0.50) on 12-19-26: a public form follows only the Public pages section (a centred column of about 750 pixels, a one-sentence introduction, problems shown on the page, "Required" in words, UI-3, UI-13, UI-27, UI-29, UI-34, UI-35). Mentor Administration follows UI-1 to UI-38; a refused approval is a message pop-up saying what happened, why and what to do (UI-18), and the button stays live (UI-8).

## Options

### MR-Q1: one way in for every member who does not mentor, or one per kind?

Offered on 12-19-26: A, one way in through the volunteer form with a "Will you mentor?" question; B, a separate way in for each kind (staff, managers, ambassadors); C, one form on which the applicant names their kind. Recommended A. Doug chose a fourth option, D (ruling MR1).

### MR-Q2: a public page, or open only through an invitation link?

Offered on 12-19-26: A, a public page like the volunteer form; B, open only through a one-time invitation link that an administrator sends with the intended teams; C, a public page plus an optional invitation link. Recommended B. Doug chose A (ruling MR2).

### MR-Q3: what does the member form ask?

Offered on 12-19-26, each with the shared part (name, email twice, ZIP code, phone, phone type, contact preference, and one consent box for the terms of use, privacy policy and code of conduct, no mentor code or ethics): A, also "How would you like to help?" and "Tell us about yourself and who at the chapter you have spoken to", plus an optional "How did you hear about us?"; B, the shared part only; C, the volunteer form less its mentoring questions. Recommended A. Doug chose A (ruling MR3).

### MR-Q4: who reviews a member who does not mentor, and where?

Offered on 12-19-26: A, the Mentor Administration Team in Mentor Administration, exactly as for mentors; B, the same, but only a CRM administrator may give any team other than the Mentor Team; C, CRM administrators in User Administration. Recommended B. Doug chose A (ruling MR4).

### MR-Q5: does a member who does not mentor get a chapter Google mailbox?

Offered on 12-19-26: A, yes, through the same two stages as a mentor; B, no mailbox, one stage, sign-in at the person's own address; C, the reviewer decides for each member. Recommended A. Doug chose A (ruling MR5).

### MR-Q6: which team is a member's sign-in created on?

Offered on 12-19-26: A, the Mentor Team as today, moved by hand afterwards; B, no team for a `Member` profile, teams given afterwards; C, the reviewer chooses the teams before approval and the sign-in is created on exactly those. Recommended C. Doug chose C (ruling MR6).

### MR-Q7: how does a member who does not mentor later become a mentor?

Offered on 12-19-26: A, a type change in Mentor Administration only; B, the member fills in the volunteer form and the repeat hold offers "Add mentoring to the existing profile"; C, Mentor Administration sends a "Become a mentor" link tied to the profile. Recommended B. Doug chose B (ruling MR7).

### MR-Q8: who reviews a new chapter's first registrations?

Offered on 12-19-26: A, the chapter's technical person with the scripted administrator account; B, the Association's support administrator (the second scripted account); C, either, named in the deployment guide at setup. Recommended B. Doug chose B (ruling MR8).

### MR-Q9: where is the answer to "How would you like to help?" stored?

Offered on 12-19-26: A, a new choice field on the mentor profile, added to every chapter's CRM by script; B, the first line of the "Tell us about yourself" text in `mentoringWhyInterested`. Recommended B. Doug chose B (ruling MR9).

## Rulings

- **MR1 (12-19-26).** Every member who does not mentor registers on one separate form, not the volunteer form, and the form is the same for every kind. Doug's words: "d - A separate form for all non-mentors." The volunteer form stays for mentors only.
- **MR2 (12-19-26).** The member form is a public page that anyone can open, like the volunteer form; there is no invitation link. Doug's words: "a". Consequence: the review is the only thing that keeps a stranger from a staff team, and the reviewer gives every team.
- **MR3 (12-19-26).** The member form asks: first name, middle initial, last name, preferred name, email typed twice, street, ZIP code, phone, phone type, contact preference; a required choice "How would you like to help?" (office and administration; partner or funder relations; ambassador; other); a required box "Tell us about yourself and who at the chapter you have spoken to"; an optional "How did you hear about us?"; and one required consent box for the terms of use, the privacy policy and the code of conduct, writing `cTermsOfUseAccepted`, `cPrivacyPolicyAccepted` and `cCodeOfConductAccepted`. It does not ask for the mentor code or the ethics agreement. The "How would you like to help?" answer informs the reviewer and gives no team by itself. Doug's words: "a". **Changed 01-01-27 by ruling TS3 of topic 177** (`prds/177-terms-at-first-sign-in-plan.md`): every member accepts the mentor code of ethics as their code of conduct. The consent box opens that document, and the profile's `mentorCodeAccepted` and `ethicsAgreementAccepted` are ticked. D3's completeness check is unchanged.
- **MR4 (12-19-26).** The Mentor Administration Team reviews a member who does not mentor in Mentor Administration, on the same roster, screen, provisioning and teams control as a mentor. The Mentor Administration Team keeps its present power to give any team (fact F13); no CRM administrator step is added. Doug's words: "a".
- **MR5 (12-19-26).** A member who does not mentor gets a chapter Google mailbox and passes through the same two provisioning stages as a mentor: `Accepted-Provisional` creates the mailbox and moves the record to `Provisional`; `Approved` or `Active` creates the sign-in. Provisioning's stages are unchanged. Doug's words: "a".
- **MR6 (12-19-26).** The reviewer chooses a member's teams in Mentor Administration's teams control before approval, and provisioning creates the sign-in on exactly those teams, the first being the default team. The control works before a sign-in exists and keeps the choice until provisioning. Approval of a `Member` profile to `Approved` or `Active` with no team chosen is refused with a message naming the teams control (the button stays live, per the interface rule). A mentor with no choice still gets the Mentor Team; a mentor may be given extra teams the same way. Doug's words: "c".
- **D1 (decided by the session, 12-19-26, announced to Doug).** The chosen teams are kept in the application's own database, keyed by the mentor profile id, not in a new CRM field. Reason: no change to any chapter's CRM, and the choice is only needed until provisioning reads it. After the sign-in exists, the CRM user's own teams are the record and the stored choice is deleted.
- **MR7 (12-19-26).** A member who does not mentor becomes a mentor by filling in the public volunteer form. The repeat hold catches the submission, and Submission Admin gains a third action, "Add mentoring to the existing profile": it writes the mentoring answers (why they volunteer, expertise, industry, work experience, languages, LinkedIn, employment, résumé) and the acceptance of the mentor code and the ethics agreement onto the existing profile, null-fill only, and creates no second profile and no second Contact. The sign-in, mailbox and teams are untouched. Doug's words: "b".
- **D2 (decided by the session, 12-19-26, announced to Doug).** The action leaves `mentorType` as `Member` and `mentorStatus` unchanged, and records in the application database that the member has applied to mentor (date and submission reference). Mentor Administration shows that on the profile. The reviewer makes the member a mentor by changing the type to `Mentor`, which already keeps the Contact's type in step (fact 3). Reason: a member is never offered or counted as a mentor until a reviewer has passed them, and a status change could not take away the sign-in by accident.
- **MR8 (12-19-26).** A new chapter's first member registrations are reviewed and approved by the Association's support administrator, signed in with the administrator account that `prds/130-no-hand-made-accounts-scripts.md` task 3 makes on every chapter's CRM. The chapter's leader sends the Association the names of the first staff to expect. Once the chapter's Mentor Administration Team has members, that team reviews everyone. Doug's words: "b".
- **MR9 (12-19-26).** The answer to "How would you like to help?" is stored as the first line of the "Tell us about yourself" text, in `CMentorProfile.mentoringWhyInterested`: "Would like to help with: <answer>", a blank line, then the person's own words. No CRM field is added. Doug's words: "b".

Decisions D3 to D8 were made by the session on 12-19-26 as follow-on detail of the rulings above. Doug approved D1 to D8 together on 12-19-26 10:45: "yes".

- **D3.** Mentor Administration's completeness check asks a `Member` profile for a linked Contact, `termsAccepted` and `trainingCompleted`, and not for `ethicsAgreementAccepted`, which the member form never asks for (MR3). A mentor's check is unchanged. Closes `OPEN-ITEMS.md` #125 item 3.
- **D4.** A member-form submission whose email already has a mentor profile is held, by the same check and under the same switch as the volunteer form (`VOLUNTEER_PROFILE_HOLD`). Submission Admin offers only *Discard*, with the words "This person already has a member record. Give them a team in Mentor Administration instead." A mentor who takes on a staff job is given the team there (MR6); nobody registers twice.
- **D5.** The member form's records. A new Contact is typed `Member`; a known email reuses its Contact (null-fill, the consent fields true-wins, as on every public form) and appends `Member` through `merge_contact_type`, which removes `Prospect` (fact F21). The profile: `mentorType` `Member`, `mentorStatus` `Candidate`, `termsAccepted` true, `mentoringWhyInterested` as MR9, and the optional "How did you hear" to `howDidYouHearAboutCBM` and `Contact.cHowDidYouHear` through the enum sanitizer. A lead is recorded Converted with the lead source `Member application` (ruling 48); the receipt's form is `Member Application`.
- **D6.** One switch, `MEMBER_REGISTRATION`, off by default, read per request, governs the whole arc: the member form is public only while it is on (the form's `enabled_flag`); the teams control before approval and the approval refusal (MR6) act only while it is on; Submission Admin's "Add mentoring to the existing profile" (MR7) is offered only while it is on. Switched off, every screen behaves exactly as today, and a stored team choice is ignored.
- **D7.** The form's address is `/member/`; its page title "Join {{org}} as a Member"; its heading "Become a Member"; its one-sentence introduction "Join the chapter as a member who helps without mentoring clients. It takes about five minutes."; its submit button *Submit Application*; its name in Submission Admin and on the receipt "Member". The volunteer form gains one line under its heading, "Not planning to mentor? Join as a member instead.", linking to `/member/`, shown only while the switch is on. Both follow the Public pages section of `UI-STANDARDS.md` (fact F24).
- **D8.** Step 4.11 of the deployment guide, "Create the staff mailboxes", is narrowed to the chapter officers who administer Google Workspace, who are needed before the application exists. Every other member's mailbox is created by provisioning (MR5). Fact F23.

## The chosen design

**The way in.** A person who will not mentor opens the public page `/member/` (MR2, D7) and answers the questions of MR3. The delivery makes or reuses the Contact and makes one mentor profile typed `Member`, status `Candidate` (D5). A person whose email already has a profile is held (D4). The page exists only while `MEMBER_REGISTRATION` is on (D6).

**The review.** The registration appears on Mentor Administration's roster beside the mentor candidates, typed Member (MR4). On a Member's record the `mentoringWhyInterested` text shows under the label "About this applicant", so the reviewer reads the help answer and the named chapter contact (MR9). The Mentor Administration Team decides whether to accept the person.

**The teams.** Before approval, the reviewer ticks the person's teams in the existing teams control. While the switch is on, the control also works before a sign-in exists and keeps the choice in the application's database (MR6, D1). Until the sign-in exists, the control says "These teams are given when this person is approved."

**Provisioning.** The stages are unchanged (MR5). `Accepted-Provisional` creates the chapter mailbox and moves the profile to `Provisional`. `Approved` or `Active` creates the sign-in on the chosen teams, the first being the default team, and deletes the stored choice. A mentor with no choice gets the Mentor Team, as today. Approving a Member with no team chosen is refused before anything is written, in a message pop-up (UI-18): "This member was not approved. No teams are chosen for them, and a member is never given the Mentor Team by default. Choose their teams under Teams on this record, then approve again." Completeness follows D3.

**A member who later mentors.** They fill in the public volunteer form, and the repeat hold catches it. Submission Admin's new action "Add mentoring to the existing profile" null-fills the mentoring answers, sets `mentorCodeAccepted` and `ethicsAgreementAccepted` true on the existing profile, and records "applied to mentor" in the application's database (MR7, D2). Mentor Administration shows "Applied to mentor on <date>, submission <reference>" on the record. The reviewer changes the type to `Mentor` when satisfied, and the Contact's type follows. Sign-in, mailbox and teams are untouched.

**A mentor who takes on a staff job.** The reviewer gives the extra team in the teams control. No second registration (D4).

**A new chapter's first people.** The chapter's leader sends the Association the names of the first staff. Each registers on `/member/`. The Association's support administrator reviews them in the chapter's Mentor Administration, chooses their teams and approves them (MR8). After that, the chapter's own Mentor Administration Team reviews everyone. Stage 14, rewritten:

### Stage 14 rewritten — `prds/chapter-network/deployment-guide/steps/stage-14.yaml`

The stage header and steps 14.1, 14.2 and 14.4 are replaced by the text below; fields not shown (`time`, `unlocks`, `status`, `source`, `later`, `probe` and the like) are kept or adjusted by task 4. Step 14.3 is left to `prds/130-no-hand-made-accounts-scripts.md` task 4. The new version is 0.5, with a change-log entry citing this plan.

```yaml
stage: 14
name: Bring in the staff
version: "0.5"
why: >-
  Each member of the chapter's staff needs their own sign-in, on the team that
  opens the pages their job needs. Nobody is ever given an account by hand:
  every member registers on the chapter's member form, accepts the terms and is
  reviewed. During setup the Association's support administrator reviews the
  first registrations; afterwards the chapter's Mentor Administration Team does.
  Mentors register on the volunteer form instead and are brought in at the end
  of the records stage (step 15.9).
who: >-
  The chapter's staff register; the Association reviews and approves.
before_you_start:
  - The CRM is built, with its teams and roles (stage 9)
  - The applications are deployed (stage 11), with the setting MEMBER_REGISTRATION on
  - The applications can create chapter mailboxes (stage 4, and the Google Workspace connection in System Settings)
  - The Association's support administrator account exists on the chapter's CRM (step 14.3's script)
steps:
  - id: "14.1"
    name: Agree who the first staff are and which team each is on
    why: A person's team decides which pages they can open, and the reviewer needs to know whom to expect from a public form.
    who: both — the chapter writes the list; the Association checks it
    first: ["9.7"]
    needs: []
    produces: [staff_list]
    mode: guided
    actions:
      - do: "Make a list with one line per member of staff, giving:"
        items:
          - Their full name.
          - The personal email address they will register with.
          - Their team or teams, spelled exactly as below.
      - do: "Choose each person's teams from these seven, spelled exactly as written:"
        items:
          - Client Administration Team
          - Mentor Administration Team
          - Mentor Team
          - Partner Management Team
          - Sponsor Management Team
          - Marketing Admin Team
          - Analytics Admin Team
      - do: Give each person the fewest teams that cover their work. A person with two jobs gets two teams.
      - do: Put at least one person on the Mentor Administration Team. That person reviews every registration after setup.
      - do: Leave mentors off the list. They register on the volunteer form.
      - do: Have the chapter approve the list in writing and send it to the Association.
        see: A list of names, email addresses and teams, with the chapter's approval.
    done_when:
      - "A list names every first member of staff, with their email address and their teams."
      - "At least one person on the list is on the Mentor Administration Team."
    goes_wrong: >-
      Nobody on the Mentor Administration Team. The Association would then have to
      review every registration the chapter ever receives.

  - id: "14.2"
    name: Each member of staff registers, and the Association approves them
    why: Registering is how a person accepts the terms; approval is how they get their mailbox and their sign-in on the right teams.
    who: both — each person registers; the Association's support administrator reviews
    first: ["14.1"]
    needs: [staff_list]
    produces: []
    mode: guided
    actions:
      - do: "Send each person on the list the address https://APP-ADDRESS/member/ and ask them to register, choosing what fits under How would you like to help? and naming who at the chapter they have spoken to."
        see: Each registration arrives in Mentor Administration as a Member candidate.
      - do: "Sign in at https://APP-ADDRESS/ with the Association's support administrator account and open Mentor Administration."
      - do: "For each registration, check the name and email address against the list. Leave a registration that is not on the list as a candidate, and raise it with the chapter."
      - do: "Open the person's record, open Teams, tick exactly the teams on the list, and save."
        see: Teams says the ticked teams are given when this person is approved.
      - do: "Set the status to Accepted-Provisional and save."
        see: The chapter mailbox is created and the status moves to Provisional.
      - do: "Set the status to Approved and save."
        see: The sign-in is created on exactly the ticked teams, and the person receives the sign-in email at their chapter address.
      - do: "For a partner or funder manager there is nothing more to do: the approved record is the manager record that Partner Management and Funder Management list."
    done_when: >-
      Every person on the list is Approved, with a chapter mailbox and a sign-in on their teams.
    check:
      how: Each person signs in to the applications and sees a tile for each of their teams, and no others.
      probe: The app reads each sign-in's teams from the CRM and compares them with the list.
    goes_wrong: >-
      Approval refused with "No teams are chosen for them": open Teams and tick them.
      A team with no role attached gives its members no access at all; check step 9.7
      before blaming the sign-in. The mailbox not created: the Google Workspace
      connection lacks permission to create users (stage 4).

  - id: "14.4"
    name: Confirm every member of staff has signed in
    why: A sign-in nobody has used leaves a welcome email waiting in a mailbox nobody reads.
    who: both — the chapter chases; the Association checks
    first: ["14.2"]
    needs: []
    produces: []
    mode: guided
    actions:
      - do: "Sign in at https://APP-ADDRESS/ with the Association's support administrator account, open User Administration, and read each person's last sign-in."
      - do: Tick off every person on the staff list who has signed in.
        see: Every person on the list ticked.
      - do: "Chase anyone not ticked. Ask them to check their spam folder first. A person who lost their welcome email opens https://APP-ADDRESS/ and chooses Forgot your password?"
    done_when: >-
      Each member of staff has signed in at least once and set their own password.
    goes_wrong: >-
      The welcome email going to spam, because the chapter's sending address is new.
      Ask each person to check spam before sending it again.
```

The screen words above (Teams and its line, the status names, User Administration's last sign-in) are checked against the built screens by task 4 before the guide is published.

## Deliberately left out

- The scripts for system and test accounts, step 14.3 and step 17.1: `prds/130-no-hand-made-accounts-scripts.md`.
- An invitation link (MR2 chose a public page) and a CRM administrator's second approval for staff teams (MR4 chose the Mentor Administration Team alone).
- A CRM field for the help answer (MR9).
- Moving existing staff, whose accounts were made by hand before 12-14-26, onto member records. Their accounts stay; `OPEN-ITEMS.md` #102 phase 4 owns the backfill of members' Contact type.
- Any change to the volunteer form's mentor questions, other than D7's one line.
- `STAFF-DEPLOYMENT-GUIDE.md` and `DEPLOYMENT.md` ("create that admin account first"): `OPEN-ITEMS.md` #130 point 1, outside this plan.
- Different processes for each kind of member, which Doug allowed for on 12-14-26: MR1 chose one form for every kind, and the reviewer's teams tell the kinds apart.

## Tasks for the coordinator

Order: task 1, then task 2, then tasks 3 and 4 side by side (no shared file). When task 1 is released, the coordinator updates the root `CLAUDE.md`: the public forms table gains *member*, and the convention "No account is ever created by hand" names the member form as the way in for a member who does not mentor. When task 2 passes, it closes `OPEN-ITEMS.md` #130 point 3 and #125 item 3.

Every ruling is carried: MR1, MR2, MR3, MR9, D4, D5, D6, D7 by task 1; MR4, MR5, MR6, D1, D3 and D2's notice by task 2; MR7 and D2's record by task 3; MR8 and D8 by task 4.

1. **Name:** the member form. Branch `feat/130-member-registration-form`.
   - **What it delivers:** a person who will not mentor can register at `/member/`, accept the terms of use, the privacy policy and the code of conduct, and arrive in Mentor Administration as a `Member` candidate. A person who already has a profile is held. Rulings MR1, MR2, MR3, MR9; decisions D4, D5, D6, D7.
   - **Touches:** new `forms/member/` (`__init__.py`, `schemas.py`, `orchestrator.py`, `frontend/index.html`, `frontend/app.js`, `frontend/options.js`); `forms/__init__.py`; `forms/volunteer/frontend/index.html` and `forms/volunteer/frontend/app.js` (D7's line only); the switch `member_registration` in `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py`, `setup/readiness.py` and `tests/fixtures/setup_payload_before_integrations.json`; `campaigns/config.py` (`SOURCE_MEMBER = "Member application"`); `core/receipts.py` (`_FORM_VALUES` gains `"member": "Member Application"`); `ops/router.py` and `ops/frontend/app.js` only for D4's words on a held member submission; new `scripts/plans/member-application-options.json`; new `tests/test_member_form.py`. Reuses unchanged `core/crm_upsert.py` (`find_create_or_fill`, `merge_contact_type`, `MentorProfileConflict`). If `campaigns/attribution.record_lead` fails on a lead source the CRM does not know (fact F20, not read), the build makes it drop the source with a logged note instead; that change to `campaigns/attribution.py` is named in the release.
   - **Depends on:** nothing.
   - **Switch:** `MEMBER_REGISTRATION`, off by default, read per request. Off: `/member/` answers as an unknown form, and the volunteer page shows no new line. Switched off again at System Settings.
   - **Changes to a chapter's system:** one plan file, `scripts/plans/member-application-options.json`, adding `Member application` to `CProspect.leadSource` and `Member Application` to `CIntakeSubmission.form`, applied with `scripts/apply_plan.sh`, dry run first: the Association, then Cleveland's production at the Sunday slot, then Boston; crm-test only if it is still running. Each needs Doug's go.
   - **Checks:** tests: the schema (the required fields and consent box, no mentor fields); the records (Contact typed `Member`, profile `Member` and `Candidate`, `termsAccepted`, the MR9 text, the three Contact consent fields true-wins, `Prospect` removed from a known Contact); the hold on a known profile with D4's words and only *Discard*; the lead source and receipt values; the switch off answering 404; the setup fixture. Live, on the Association with the switch on: submit as a test person at an `example.com` address; Mentor Administration lists a Member candidate with the MR9 text; the Contact is typed Member; the lead is Converted with source Member application; the receipt reads Member Application; a second submission from the same address is held with D4's words.
   - **Stop for Doug:** he reads the form at `/member/` and one held repeat in Submission Admin, on the Association.

2. **Name:** teams chosen before approval. Branch `feat/130-member-registration-teams`.
   - **What it delivers:** the Mentor Administration Team chooses a member's teams before approval, and approval creates the sign-in on exactly those teams; a Member is never approved without them; a Member's completeness no longer asks for the ethics agreement; a Member's record shows "About this applicant" and, once task 3 writes it, "Applied to mentor". Rulings MR4, MR5, MR6; decisions D1, D3, and D2's notice.
   - **Touches:** new `alembic/versions/<next free number>_member_registration.py` (two tables: the chosen teams, keyed by mentor profile id; and the applied-to-mentor record, with date and submission id; revision id 32 characters or fewer); new `mentoradmin/registration_store.py` (on `core/store.shared_engine`); `mentoradmin/service.py` (`get_mentor_teams`, `set_mentor_teams`, provisioning's `teamsIds` and default team, the approval refusal, `check_completeness`); `mentoradmin/router.py`; `mentoradmin/views.py` (the "About this applicant" group for a Member, UI-25); `mentoradmin/frontend/app.js`, `mentoradmin/frontend/index.html`, `mentoradmin/frontend/styles.css`; `mentoradmin/CLAUDE.md`; `mentor-administration.md`; new `tests/test_mentoradmin_member_teams.py`.
   - **Depends on:** task 1 (the switch, and Member candidates to review).
   - **Switch:** `MEMBER_REGISTRATION`. Off: the teams control saves only once a sign-in exists, as today, and provisioning uses the Mentor Team. Switched off again at System Settings.
   - **Changes to a chapter's system:** none in the CRM. One database migration in every deployment, run by the PRE_DEPLOY job.
   - **Checks:** tests: a choice saved and read before a sign-in; provisioning sends the chosen `teamsIds` and default team and deletes the choice; a mentor with no choice gets the Mentor Team; a Member with no choice is refused before any CRM write, with the design's message in a pop-up and the button live; D3 for a Member, unchanged for a Mentor; the switch off gives today's behaviour. Live, on the Association: task 1's Member candidate, teams ticked; Accepted-Provisional creates the mailbox (needs the Google create-user permission, `OPEN-ITEMS.md` #118); Approved creates the sign-in on exactly the ticked teams and not the Mentor Team; signed in as that member, the home page shows only those teams' applications; a second Member approved with no teams is refused with the message.
   - **Stop for Doug:** he watches one approval end to end on the Association.

3. **Name:** add mentoring to an existing profile. Branch `feat/130-member-registration-add-mentoring`.
   - **What it delivers:** a member who fills in the volunteer form is held, and Submission Admin's "Add mentoring to the existing profile" adds their mentoring answers and the two mentor terms to their own profile, with no second profile; Mentor Administration shows that they applied, and the reviewer makes them a mentor by changing the type. Ruling MR7; decision D2.
   - **Touches:** `ops/router.py`, `ops/frontend/app.js`, `ops/CLAUDE.md`; `forms/volunteer/schemas.py` (a staff-only override `add_mentoring_to_profile`, added to the class's `STAFF_ONLY_FIELDS` so `core/app.py` resets it on every public POST); `forms/volunteer/orchestrator.py` (the merge path: null-fill the mentoring fields, set `mentorCodeAccepted` and `ethicsAgreementAccepted`, leave `mentorType` and `mentorStatus`, write the applied-to-mentor row); `mentoradmin/registration_store.py` (writing that row only; the table is task 2's); new `tests/test_volunteer_add_mentoring.py`.
   - **Depends on:** task 2 (the table and the notice). Task 1 also touches `ops/router.py` and `ops/frontend/app.js`, and is released before task 2 starts, so they never run side by side.
   - **Switch:** `MEMBER_REGISTRATION`. Off: the action is not offered, and the hold offers what it offers today. Switched off again at System Settings.
   - **Changes to a chapter's system:** none.
   - **Checks:** tests: the action offered only on a held volunteer submission whose matched profile is `Member`; null-fill only; type and status unchanged; no second profile or Contact; the row written; the override reset on a public POST; a retry resumes, never duplicates. Live, on the Association: the member approved in task 2 fills in the volunteer form from the same address; Submission Admin holds it and offers the action; afterwards the profile carries the answers and both mentor terms, is still Member and shows "Applied to mentor"; the reviewer changes the type to Mentor and the Contact follows; the sign-in's teams are unchanged.
   - **Stop for Doug:** no stop; the tester's check is enough.

4. **Name:** deployment guide stage 14. Branch `docs/130-member-registration-guide`.
   - **What it delivers:** a new chapter's guide brings its staff in through the member form, reviewed by the Association, with no account made by hand. Ruling MR8; decision D8.
   - **Touches:** `prds/chapter-network/deployment-guide/steps/stage-14.yaml` (the header, 14.1, 14.2 and 14.4, as written in this plan, with the screen words checked against the built screens; 14.3 untouched); `prds/chapter-network/deployment-guide/steps/stage-04.yaml` (step 4.11 narrowed, D8); the rendered guide under `guide/`, by `uv run python scripts/render_deployment_guide.py`.
   - **Depends on:** task 2 (its screen words). Runs beside task 3. Step 14.3 belongs to `prds/130-no-hand-made-accounts-scripts.md` task 4; if both run at once, they touch the same file, `stage-14.yaml`, and the coordinator runs them one after the other.
   - **Switch:** none; documentation.
   - **Changes to a chapter's system:** none.
   - **Checks:** `uv run python scripts/render_deployment_guide.py --check` passes; the rendered page is read, not the source; the tester walks step 14.2 once on the Association with one test person.
   - **Stop for Doug:** he reads the rendered stage 14 page.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-19-26 10:14 | Claude (Claude Code) | Skeleton, with the first question. |
| 0.2 | 12-19-26 10:17 | Claude (Claude Code) | Ruling MR1; question MR-Q2 asked. |
| 0.3 | 12-19-26 10:27 | Claude (Claude Code) | Ruling MR2; question MR-Q3 asked. |
| 0.4 | 12-19-26 10:29 | Claude (Claude Code) | Ruling MR3, fact F13; question MR-Q4 asked. |
| 0.5 | 12-19-26 10:29 | Claude (Claude Code) | Ruling MR4; question MR-Q5 asked. |
| 0.6 | 12-19-26 10:30 | Claude (Claude Code) | Ruling MR5, facts F14 and F15; question MR-Q6 asked. |
| 0.7 | 12-19-26 10:33 | Claude (Claude Code) | Ruling MR6 and decision D1; question MR-Q7 asked. |
| 0.8 | 12-19-26 10:35 | Claude (Claude Code) | Ruling MR7, decision D2, fact F16; question MR-Q8 asked. |
| 0.9 | 12-19-26 10:36 | Claude (Claude Code) | Ruling MR8, fact F17; question MR-Q9 asked. |
| 1.0 | 12-19-26 10:43 | Claude (Claude Code) | Ruling MR9; decisions D3 to D8; facts F18 to F24; the chosen design, stage 14 rewritten, what is left out, and the tasks for the coordinator. "Where we stopped" removed: the plan is finished. |
| 1.1 | 12-19-26 10:45 | Claude (Claude Code) | Doug approved decisions D1 to D8 ("yes"). |
| 1.2 | 01-01-27 12:42 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | MR3 carries a note that ruling TS3 of topic 177 changes it. |
