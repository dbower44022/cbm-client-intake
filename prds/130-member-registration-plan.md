# 130 — Member registration: a way in for members who do not mentor

Last Updated: 12-19-26 10:36 · Revision 0.9 — change log at the end.

## Where we stopped

- **Question last asked (12-19-26 10:36):** MR-Q9, where the answer to "How would you like to help?" is stored.
- **Decided:** MR1 separate form; MR2 public page; MR3 what the form asks; MR4 Mentor Administration reviews; MR5 mailbox through the same two stages; MR6 teams chosen before approval; D1 the choice kept in the application database; MR7 a member becomes a mentor through the volunteer form and a new Submission Admin action; D2 the type changes only at the reviewer's hand; MR8 the Association's support administrator reviews a new chapter's first registrations.
- **Open:** where the help answer is stored; then the session drafts the design, the stage 14 rewrite and the tasks for Doug's review.
- **Next question:** MR-Q9, awaiting Doug's answer.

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
- F12. Verified by reading `ambassador/lookup.py` line 54 on 12-19-26: the Ambassador Program treats a Contact typed Mentor, Member or Administrator as a member.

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

## Rulings

- **MR1 (12-19-26).** Every member who does not mentor registers on one separate form, not the volunteer form, and the form is the same for every kind. Doug's words: "d - A separate form for all non-mentors." The volunteer form stays for mentors only.
- **MR2 (12-19-26).** The member form is a public page that anyone can open, like the volunteer form; there is no invitation link. Doug's words: "a". Consequence: the review is the only thing that keeps a stranger from a staff team, and the reviewer gives every team.
- **MR3 (12-19-26).** The member form asks: first name, middle initial, last name, preferred name, email typed twice, street, ZIP code, phone, phone type, contact preference; a required choice "How would you like to help?" (office and administration; partner or funder relations; ambassador; other); a required box "Tell us about yourself and who at the chapter you have spoken to"; an optional "How did you hear about us?"; and one required consent box for the terms of use, the privacy policy and the code of conduct, writing `cTermsOfUseAccepted`, `cPrivacyPolicyAccepted` and `cCodeOfConductAccepted`. It does not ask for the mentor code or the ethics agreement. The "How would you like to help?" answer informs the reviewer and gives no team by itself. Doug's words: "a".
- **MR4 (12-19-26).** The Mentor Administration Team reviews a member who does not mentor in Mentor Administration, on the same roster, screen, provisioning and teams control as a mentor. The Mentor Administration Team keeps its present power to give any team (fact F13); no CRM administrator step is added. Doug's words: "a".
- **MR5 (12-19-26).** A member who does not mentor gets a chapter Google mailbox and passes through the same two provisioning stages as a mentor: `Accepted-Provisional` creates the mailbox and moves the record to `Provisional`; `Approved` or `Active` creates the sign-in. Provisioning's stages are unchanged. Doug's words: "a".
- **MR6 (12-19-26).** The reviewer chooses a member's teams in Mentor Administration's teams control before approval, and provisioning creates the sign-in on exactly those teams, the first being the default team. The control works before a sign-in exists and keeps the choice until provisioning. Approval of a `Member` profile to `Approved` or `Active` with no team chosen is refused with a message naming the teams control (the button stays live, per the interface rule). A mentor with no choice still gets the Mentor Team; a mentor may be given extra teams the same way. Doug's words: "c".
- **D1 (decided by the session, 12-19-26, announced to Doug).** The chosen teams are kept in the application's own database, keyed by the mentor profile id, not in a new CRM field. Reason: no change to any chapter's CRM, and the choice is only needed until provisioning reads it. After the sign-in exists, the CRM user's own teams are the record and the stored choice is deleted.
- **MR7 (12-19-26).** A member who does not mentor becomes a mentor by filling in the public volunteer form. The repeat hold catches the submission, and Submission Admin gains a third action, "Add mentoring to the existing profile": it writes the mentoring answers (why they volunteer, expertise, industry, work experience, languages, LinkedIn, employment, résumé) and the acceptance of the mentor code and the ethics agreement onto the existing profile, null-fill only, and creates no second profile and no second Contact. The sign-in, mailbox and teams are untouched. Doug's words: "b".
- **D2 (decided by the session, 12-19-26, announced to Doug).** The action leaves `mentorType` as `Member` and `mentorStatus` unchanged, and records in the application database that the member has applied to mentor (date and submission reference). Mentor Administration shows that on the profile. The reviewer makes the member a mentor by changing the type to `Mentor`, which already keeps the Contact's type in step (fact 3). Reason: a member is never offered or counted as a mentor until a reviewer has passed them, and a status change could not take away the sign-in by accident.
- **MR8 (12-19-26).** A new chapter's first member registrations are reviewed and approved by the Association's support administrator, signed in with the administrator account that `prds/130-no-hand-made-accounts-scripts.md` task 3 makes on every chapter's CRM. The chapter's leader sends the Association the names of the first staff to expect. Once the chapter's Mentor Administration Team has members, that team reviews everyone. Doug's words: "b".

## The chosen design

To be written.

## Deliberately left out

- The scripts for system and test accounts: `prds/130-no-hand-made-accounts-scripts.md`.

## Tasks for the coordinator

To be written.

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
