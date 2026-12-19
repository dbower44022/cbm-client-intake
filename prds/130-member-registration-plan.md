# 130 — Member registration: a way in for members who do not mentor

Last Updated: 12-19-26 10:21 · Revision 0.3 — change log at the end.

## Where we stopped

- **Question last asked (12-19-26 10:21):** MR-Q3, what the member form asks.
- **Decided:** MR1, a separate form for every member who does not mentor; MR2, the form is a public page.
- **Open:** what the form asks and which terms; review; provisioning and teams; a change of type later; a new chapter's first people; cost; the rewrite of the deployment guide's stage 14.
- **Next question:** MR-Q3, awaiting Doug's answer.

## The problem, in Doug's words

On 12-14-26 Doug ruled that no account is ever made by hand. Every member of any kind "must come through the register to be a mentor process so that we get them to accept terms and conditions, and are reviewed in a standard matter". He added: "There may be different processes for each type of member."

On 12-17-26: "staff and managers come through the registration form, after a design session gives it a path for members who do not mentor."

## Facts

The ten facts of the kickoff prompt (`coordination/kickoff/130-member-registration.md`) are carried here as read from the files on 12-18-26. Facts added by this session:

- F11. Verified by reading `mentoradmin/service.py` lines 74 to 81 on 12-19-26: the review statuses the code acts on are `Accepted-Provisional` and `Provisional` (mailbox stage) and `Approved` and `Active` (sign-in stage).
- F12. Verified by reading `ambassador/lookup.py` line 54 on 12-19-26: the Ambassador Program treats a Contact typed Mentor, Member or Administrator as a member.

## Options

### MR-Q1: one way in for every member who does not mentor, or one per kind?

Offered on 12-19-26: A, one way in through the volunteer form with a "Will you mentor?" question; B, a separate way in for each kind (staff, managers, ambassadors); C, one form on which the applicant names their kind. Recommended A. Doug chose a fourth option, D (ruling MR1).

### MR-Q2: a public page, or open only through an invitation link?

Offered on 12-19-26: A, a public page like the volunteer form; B, open only through a one-time invitation link that an administrator sends with the intended teams; C, a public page plus an optional invitation link. Recommended B. Doug chose A (ruling MR2).

## Rulings

- **MR1 (12-19-26).** Every member who does not mentor registers on one separate form, not the volunteer form, and the form is the same for every kind. Doug's words: "d - A separate form for all non-mentors." The volunteer form stays for mentors only.
- **MR2 (12-19-26).** The member form is a public page that anyone can open, like the volunteer form; there is no invitation link. Doug's words: "a". Consequence: the review is the only thing that keeps a stranger from a staff team, and the reviewer gives every team.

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
| 0.3 | 12-19-26 10:21 | Claude (Claude Code) | Ruling MR2; question MR-Q3 asked. |
