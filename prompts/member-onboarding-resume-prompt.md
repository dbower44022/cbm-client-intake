# Resume prompt — members through onboarding (C, then B)

Last Updated: 12-06-26 00:15 · Revision 0.1 — see change log at the end.

**Superseded 12-14-26: do not use this prompt.** *Add a member* was removed by Doug's decision of 12-14-26 (every member joins through the registration form; `prds/member-onboarding-plan.md`, revision 0.5). Kept as history.

Operating mode: DETAIL (the repository's default).

Paste everything below the line into a new Claude Code session opened in `~/Dropbox/Projects/cbm-client-intake`.

---

We are continuing `OPEN-ITEMS.md` #102, members who do not mentor. Read #102, the root `CLAUDE.md` section "Members who do not mentor — `core/member_kinds.py`", `users/CLAUDE.md` and `mentoradmin/CLAUDE.md` before proposing anything.

**What is settled (Doug, 12-04-26 to 12-06-26).** Every user of the applications needs three things: a Google Workspace mailbox, an EspoCRM account and a member record. The member record is a mentor profile (`CMentorProfile`); a member who does not mentor is typed *Member*. *Volunteer* became *Member* on all four CRMs (v0.395.1). A member is never offered or counted as a mentor (`core/member_kinds.py`, v0.396.0 and v0.397.1). Mentor Administration's onboarding already creates the mailbox first (at Accepted-Provisional) and the EspoCRM login second (at Approved or Active), keyed on `mentorStatus`.

**What is owed, in this order.**

C. User Administration's *New Account* (`users/service.create_user`) today creates an EspoCRM account only: no mailbox, no mentor profile. It stops only on an address that is already a mentor profile's CBM email (ruling U3). Decide how a new member is made so all three exist. One direction: New Account sends every person to Mentor Administration's onboarding, starting a mentor profile typed Member. Another: New Account itself creates the profile and the mailbox. Present this as a consequential decision (the eight-part template) before any code. Note what `prds/user-administration-plan.md` says (U3) and that the plan, the guide `user-administration.md` and the course `training/user-administration-course/` are owed changes after it (#101).

B. Then: whether onboarding writes *Member* on the Contact's `cContactType` for a member (the volunteer form writes Mentor; `campaigns/audience.py` already treats Member as one of the chapter's own people).

Start by stating the mode and the files loaded, then read, then bring decision C.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-06-26 00:15 | Claude (Claude Code) | Written when Doug closed decision A of #102. |
