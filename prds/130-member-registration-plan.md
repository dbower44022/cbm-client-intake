# 130 — Member registration: a way in for members who do not mentor

Last Updated: 12-19-26 10:14 · Revision 0.1 — change log at the end.

## Where we stopped

- **Question last asked (12-19-26 10:14):** who the path is for, and whether every kind of member who does not mentor shares one path or each kind has its own (question MR-Q1).
- **Decided:** nothing yet.
- **Open:** who the path is for; the form; who may register as staff; review; provisioning and teams; a change of type later; a new chapter's first people; cost; the rewrite of the deployment guide's stage 14.
- **Next question:** MR-Q1, awaiting Doug's answer.

## The problem, in Doug's words

On 12-14-26 Doug ruled that no account is ever made by hand. Every member of any kind "must come through the register to be a mentor process so that we get them to accept terms and conditions, and are reviewed in a standard matter". He added: "There may be different processes for each type of member."

On 12-17-26: "staff and managers come through the registration form, after a design session gives it a path for members who do not mentor."

## Facts

The ten facts of the kickoff prompt (`coordination/kickoff/130-member-registration.md`) are carried here as read from the files on 12-18-26. Facts added by this session:

- F11. Verified by reading `mentoradmin/service.py` lines 74 to 81 on 12-19-26: the review statuses the code acts on are `Accepted-Provisional` and `Provisional` (mailbox stage) and `Approved` and `Active` (sign-in stage).
- F12. Verified by reading `ambassador/lookup.py` line 54 on 12-19-26: the Ambassador Program treats a Contact typed Mentor, Member or Administrator as a member.

## Options

To be written as questions are settled.

## Rulings

None yet. Rulings are numbered MR1, MR2, ….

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
