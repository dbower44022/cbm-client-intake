# 130 — Member registration: a way in for members who do not mentor

Last Updated: 12-19-26 10:33 · Revision 0.5 — change log at the end.

## Where we stopped

- **Question last asked (12-19-26 10:33):** MR-Q5, whether a member who does not mentor gets a chapter Google mailbox, and so which review statuses they pass through.
- **Decided:** MR1 separate form; MR2 public page; MR3 what the form asks; MR4 the Mentor Administration Team reviews members in Mentor Administration.
- **Open:** mailbox and statuses; the team a member's sign-in starts on; a change of type later; a new chapter's first people; cost; the rewrite of the deployment guide's stage 14.
- **Next question:** MR-Q5, awaiting Doug's answer.

## The problem, in Doug's words

On 12-14-26 Doug ruled that no account is ever made by hand. Every member of any kind "must come through the register to be a mentor process so that we get them to accept terms and conditions, and are reviewed in a standard matter". He added: "There may be different processes for each type of member."

On 12-17-26: "staff and managers come through the registration form, after a design session gives it a path for members who do not mentor."

## Facts

The ten facts of the kickoff prompt (`coordination/kickoff/130-member-registration.md`) are carried here as read from the files on 12-18-26. Facts added by this session:

- F11. Verified by reading `mentoradmin/service.py` lines 74 to 81 on 12-19-26: the review statuses the code acts on are `Accepted-Provisional` and `Provisional` (mailbox stage) and `Approved` and `Active` (sign-in stage).
- F13. Verified by reading `mentoradmin/service.py` (`get_mentor_teams`, `set_mentor_teams`, around lines 1735 to 1790) and `mentoradmin/router.py` (lines 76 and 797 to 852) on 12-19-26: Mentor Administration already lets a member of the Mentor Administration Team set any permission team on a profile's sign-in, written by the provisioning administrator, once the sign-in exists. The only gate is the Mentor Administration Team.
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

## Rulings

- **MR1 (12-19-26).** Every member who does not mentor registers on one separate form, not the volunteer form, and the form is the same for every kind. Doug's words: "d - A separate form for all non-mentors." The volunteer form stays for mentors only.
- **MR2 (12-19-26).** The member form is a public page that anyone can open, like the volunteer form; there is no invitation link. Doug's words: "a". Consequence: the review is the only thing that keeps a stranger from a staff team, and the reviewer gives every team.
- **MR3 (12-19-26).** The member form asks: first name, middle initial, last name, preferred name, email typed twice, street, ZIP code, phone, phone type, contact preference; a required choice "How would you like to help?" (office and administration; partner or funder relations; ambassador; other); a required box "Tell us about yourself and who at the chapter you have spoken to"; an optional "How did you hear about us?"; and one required consent box for the terms of use, the privacy policy and the code of conduct, writing `cTermsOfUseAccepted`, `cPrivacyPolicyAccepted` and `cCodeOfConductAccepted`. It does not ask for the mentor code or the ethics agreement. The "How would you like to help?" answer informs the reviewer and gives no team by itself. Doug's words: "a".
- **MR4 (12-19-26).** The Mentor Administration Team reviews a member who does not mentor in Mentor Administration, on the same roster, screen, provisioning and teams control as a mentor. The Mentor Administration Team keeps its present power to give any team (fact F13); no CRM administrator step is added. Doug's words: "a".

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
| 0.5 | 12-19-26 10:33 | Claude (Claude Code) | Ruling MR4; question MR-Q5 asked. |
