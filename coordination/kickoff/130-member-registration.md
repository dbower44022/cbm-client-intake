# Kickoff — 130-member-registration: a way in for members who do not mentor

Last Updated: 12-18-26 01:05 · Revision 0.1 — change log at the end.

## The problem, in Doug's words

On 12-14-26 Doug ruled that no account is ever made by hand. Every member of any kind "must come through the register to be a mentor process so that we get them to accept terms and conditions, and are reviewed in a standard matter". System accounts "should be part of a deployment script, or update process. It should NEVER be done by hand in the CRM."

He added: "There may be different processes for each type of member."

On 12-17-26 he ruled, from Your list: "script the system and test accounts (crm.config, administrators, the per-team test users) now; staff and managers come through the registration form, after a design session gives it a path for members who do not mentor."

This session designs that path. The scripts for system and test accounts are a separate build (`prds/130-no-hand-made-accounts-scripts.md`) and are not discussed here.

## Facts already known

Each fact names how it was verified. "Read" means read from the file on 12-18-26, not tried on a live system.

1. **The registration form is the volunteer form, and it is built for mentors only.** Read in `forms/volunteer/frontend/index.html`: the page title is "Volunteer / Become a Mentor" and its heading "Become a Mentor". Read in `forms/volunteer/schemas.py`: `why_volunteer` and `areas_of_expertise` (one to six) are required. Read in `forms/volunteer/orchestrator.py`: every submission makes a Contact typed `Mentor` and a mentor profile with `mentorStatus` = `Candidate` and `mentorType` = `Mentor`, and records acceptance of the mentor code and the ethics agreement. A staff member who will not mentor has no other way in (`OPEN-ITEMS.md` item 130, point 3).
2. **A member who does not mentor already has a record shape.** Read in `core/member_kinds.py`: every member, mentor or not, has a mentor profile; a member who does not mentor is typed `Member` in `mentorType`, and their Contact is typed `Member` (Doug's ruling B, 12-09-26). `MEMBER_CONTACT_TYPES` holds `Mentor`, `Member` and `Administrator`. A member is never offered or counted as a mentor; every mentoring screen goes through this module, and `tests/test_member_kinds.py` lists them. A blank type counts as Mentor.
3. **Changing a profile's type keeps the Contact in step.** Read in `mentoradmin/service.py` (around line 476): when Mentor Administration moves a profile between `Member` and a mentoring type, the Contact's type follows, and nothing else changes.
4. **Review and sign-in are made by Mentor Administration's provisioning, in two stages keyed on `mentorStatus`** (Doug's ruling 08-17-26). Read in `mentoradmin/service.py` (lines 62 to 77 and the provisioning functions): `Accepted-Provisional` creates the Google Workspace mailbox, adds it to the All Members group and advances the record to `Provisional`; `Approved` or `Active` creates the CRM sign-in, as the provisioning administrator, and never writes the status.
5. **Provisioning puts every new sign-in on the Mentor Team only.** Read in `mentoradmin/service.py` (around line 1353): the new user's `teamsIds` is the one team named `Mentor Team` (`DEFAULT_MENTOR_TEAM`). A second function there (around line 1765) sets a provisioned user's teams afterwards from Mentor Administration. So a staff member today would be provisioned onto the Mentor Team and then moved by hand to their real team.
6. **Add a member and New account were removed in v0.471.0** (root `CLAUDE.md`, Conventions, "No account is ever created by hand"; `OPEN-ITEMS.md` item 130). No screen creates a person or an account.
7. **The chapter deployment guide still makes staff by hand.** Read in `prds/chapter-network/deployment-guide/steps/stage-14.yaml` (version 0.4): step 14.1 lists staff with their teams (seven teams, mentors left off); step 14.2 creates each one in the CRM's Users screen with a password, and for a partner or funder manager also creates a mentor profile in Mentor Administration, which can no longer be done; step 14.3 creates the chapter's technical person's administrator account by hand; step 14.4 checks everyone has signed in. Steps 14.3 and the test users of 17.1 are being scripted (the other file); 14.1, 14.2 and 14.4 are this session's.
8. **Partner and funder managers must be mentor profiles.** Read in the root `CLAUDE.md`, "Session Management": managers are `CMentorProfile` records whose `assignedUser` is their sign-in; step 14.2's own failure note says a manager with no mentor profile cannot be chosen.
9. **The Ambassador Program counts members, not only mentors.** Read in `core/member_kinds.py`: the Ambassador Program's lookup uses `is_member_contact`. Whether an ambassador who does not mentor is a `Member` profile is not stated in the files; to confirm in the session.
10. **Repeat registrations are held.** Read in the root `CLAUDE.md`: a volunteer whose email already has a mentor profile is held for Submission Admin (`VOLUNTEER_PROFILE_HOLD`, on at the Association and in Cleveland's production). A member who later wants to mentor would meet that hold.

## What to analyse

1. **Who the path is for.** Staff (each of the seven teams), partner and funder managers, ambassadors, and anyone else Doug names. Whether they share one path or each kind has its own ("There may be different processes for each type of member").
2. **The form.** One registration form that asks "will you mentor?" and drops the mentor-only questions, a second form for members, or a link with a marker that opens the same form in a member mode. What each one asks, which terms are accepted (the terms of use, privacy and code of conduct; the mentor code and ethics only for mentors), and what record each makes (profile type, Contact type, status).
3. **Who may register as staff.** A public form anyone can fill in, or a link the chapter sends to a named person. How a stranger is kept from asking for a staff team.
4. **Review.** Who reviews a member who does not mentor, on which screen, and with which statuses; whether the mentor review statuses fit or a member needs its own.
5. **Provisioning and teams.** How the reviewer gives the member their team or teams at approval, in place of the Mentor Team default; whether a member gets a Google mailbox; what the provisioning administrator writes.
6. **A member who later mentors, and a mentor who becomes staff.** How the type changes without a second registration, given the repeat hold.
7. **A new chapter's first people.** Who reviews the first registrations when the chapter has no staff yet (the Association, during setup), and how stage 14 of the deployment guide is rewritten around the form.
8. **What it costs.** Which screens and tests change (the volunteer form, its orchestrator, Mentor Administration's review and provisioning, `core/member_kinds.py`'s list), what is switched dark, and what the CRM needs (a new status or field, if any).

## The deliverable

`prds/130-member-registration-plan.md`: the rulings, with Doug's words for each; the chosen design; what is deliberately left out; and a last section **"Tasks for the coordinator"**, one task per build in the shape of `prds/144-tester-role-plan.md`'s (name and branch, what it delivers, touches, depends on, switch, changes to a chapter's system, checks, stop for Doug). It includes the rewrite of the deployment guide's stage 14 (steps 14.1, 14.2 and 14.4) in its YAML, `prds/chapter-network/deployment-guide/steps/stage-14.yaml`.

## The line Doug types to start it

Open a new session in `~/Dropbox/Projects/cbm-client-intake` and type:

```
Role: design session. Topic: 130-member-registration. Read coordination/design-session.md, then /home/doug/Dropbox/Projects/cbm-client-intake/coordination/kickoff/130-member-registration.md, and begin.
```

The kickoff's full path is given because this file is not yet on `origin/main`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-18-26 01:05 | Claude (Claude Code) | First version, from Doug's ruling of 12-17-26 on topic 130. |
