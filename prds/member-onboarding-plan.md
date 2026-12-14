# Members through onboarding — build plan

Last Updated: 12-14-26 01:30 · Revision 0.6 — see change log at the end.

**Status, 12-14-26: *Add a member* is removed, and phases 2 and 3 are withdrawn** (Doug, 12-14-26 00:40: "We have made a decision that all members, mentors, SME, etc must come through the register to be a mentor process so that we get them to accept terms and conditions, and are reviewed in a standard matter. There may be different processes for each type of member, but there is no use case where we just enter them into the system from the backend."). Every person who becomes a member of any kind enters through the public registration form (the volunteer form), where they accept the terms and are reviewed; no staff screen creates a member. Removed from the code: Mentor Administration's *Add a member* button, pop-up, endpoint (`POST /mentoradmin/api/mentors`) and service function, and the switch `MEMBER_ADD`, which is retired with no replacement (a deployment that still sets it, or holds a stored override for it, is unaffected). Phase 3 was never built as written; in its place, User Administration's *New Account* now makes a Regular or Administrator account only with the tick *Not a person: no mailbox and no member record*, and otherwise stops and names the registration form with its address. Stop 2 is cancelled and its runbook is not to be run. **What still stands:** members who do not mentor exist, typed *Member* on the mentor profile, and are never offered or counted as mentors (`core/member_kinds.py`); decision B and phase 1, one rule for a member's Contact (v0.412.0); from phase 2, the parts that are not *Add a member*: a profile's type change between Mentor and Member swaps the Contact's type, ruling 137, *Member* in the schema contract, and the repeat-profile check in `core/crm_upsert` (now used by the volunteer form alone). **Phase 4** (the backfill of existing members' Contact type) was never built: `scripts/backfill_member_contact_type.py` does not exist. It does not depend on *Add a member* and stays owed, for Doug to keep or drop. **Phase 5** (documents) was never done as written: no guide or course ever told staff to use *Add a member*; ruling U3 of `prds/user-administration-plan.md` carries a dated note in place of the rewording. How a person who will not mentor registers (the form asks nothing about the kind of member and makes every profile a mentor's) is not designed; it needs its own ruling. The sections below are kept as written, as the record of what was planned and built.

**Added 12-14-26 01:25 (Doug):** *New Account* is removed from User Administration altogether, "not simply refuse to create a user"; the tick described above was replaced before release. No account is ever created by hand, not in an application screen and not in the CRM: a person's sign-in is made by Mentor Administration's provisioning when they are approved after registering through the registration form, and an account that is not a person is created only by a deployment script or an update script kept in the repository (Doug, 12-14-26 01:27). Phase 4 stays owed (Doug, the same ruling).

Operating mode: DETAIL. Open item: `OPEN-ITEMS.md` #102. Related: #101 (User Administration's guide and course), #104 (the repeat volunteer hold).

## 1. What is settled

Every user of the applications has three things: a Google Workspace mailbox, an EspoCRM account and a member record, which is a mentor profile (`CMentorProfile`). A member who does not mentor is typed *Member* on the profile and is never offered or counted as a mentor (`core/member_kinds.py`).

**Decision C, ruled 12-09-26 (Doug, option A).** Mentor Administration gets *Add a member*. It finds or creates the person's Contact and creates a mentor profile typed Member. The existing two-stage provisioning then makes the mailbox (at Accepted-Provisional) and the EspoCRM login (at Approved or Active). User Administration's *New Account* stops for a person and sends the administrator to Mentor Administration. It still makes accounts that are not people, such as API users and `crm.config`. Ruling U3 of `prds/user-administration-plan.md` is reworded to match.

**Decision B, ruled 12-09-26 (Doug, option A).** A member's Contact is typed *Member*. The four places that decide "this Contact is one of our members" use one shared rule that accepts Mentor, Member and Administrator, the set Marketing Management's audience already uses (`campaigns/audience.MEMBER_TYPES`).

Follow-on detail, as presented with the two decisions and not objected to:

- *Add a member* runs the #104 repeat-profile check first: an email that already has a profile is stopped and that profile is named.
- A member may be set straight to Active, which runs both provisioning stages at once.
- The Contact is found by email or created, and blank fields are filled, never overwritten (`core/crm_upsert.find_create_or_fill`).
- The Contact's type is added, never replaced; a Contact that is also a Client keeps Client.
- When Mentor Administration changes a profile's type between Mentor and Member, the Contact's type swaps to match; only that one value changes.
- Existing members are brought in line by a script, dry run first, run on each CRM only with Doug's go.
- Accounts that are not people are outside the three-things rule.

## 2. Phases and stopping points

Work pauses for Doug's go-ahead at each **Stop**. Between two stops, work proceeds without asking.

### Phase 0 — read the four CRMs (read only)

On the Association's, Cleveland production's, Boston's and Lakeside's CRMs, read:

1. Whether *Member* is an allowed value of `Contact.cContactType`.
2. Whether the roles of the Mentor Administration Team may create `Contact` and `CMentorProfile` records, and with which assignment permission. *Add a member* runs as the staff member, so a missing create grant is a 403.

If any CRM lacks either, write one build handoff (`contact-ctype-member-crm-handoff.md`) in Entity Manager terms.

**Stop 0.** Report what each CRM holds and, if needed, the handoff.

**Result, 12-09-26 00:44 (read only).** All four CRMs are ready; no handoff is needed. On the Association's, Cleveland production's, Boston's and Lakeside's CRMs, `Contact.cContactType` allows Member (with Client, Mentor, Partner, Administrator, Presenter, Donor, Prospect and Sponsor), and the one role on the Mentor Administration Team, *Mentor Administration Role*, has create `yes` on Contact and CMentorProfile with assignment permission `all`. Production was read through Doug's administrator sign-in in Chrome; the other three with the administrator credentials in `~/.config/cbm-*/`. crm-test was not read (it is to be shut down).

### Phase 1 — one rule for "is one of our members" (no switch)

- `core/member_kinds.py` gains `MEMBER_CONTACT_TYPES` (Mentor, Member, Administrator) and `is_member_contact(types)`.
- The four checks use it: `sessions/details.py` (no member as a record contact), `comms/service.py` (a member's mail stays off records), `ambassador/lookup.py`, `feedback/sending.py` (no survey to a member). `campaigns/audience.MEMBER_TYPES` becomes the same set.
- A test fails on a module that tests a Contact for "Mentor" by hand.
- `core/schema_contract.py` lists Member for `cContactType` in Phase 2, not here: the contract lists the values the application writes, and Phase 2 is the first writer. crm-test was not read in Phase 0.

This only widens who is recognised as a member, so it needs no switch.

**Stop 1.** Full test suite; Doug reviews the change before it is pushed.

**Result, 12-09-26 01:03.** Built as v0.412.0, committed locally, not pushed. Full suite: 4999 passed, 60 skipped.

### Phase 2 — *Add a member* in Mentor Administration (switch `MEMBER_ADD`, off)

- The repeat-profile check moves from `forms/volunteer/orchestrator._existing_mentor_profile` to `core/crm_upsert` so both use one copy.
- `POST /mentoradmin/api/mentors`: first name, last name, personal email, phone and starting status (Accepted-Provisional by default, or Active). Order: the repeat-profile check; find or create the Contact; add *Member* to its type; create the profile typed Member, linked to the Contact. (Built without a team stamp: the volunteer form adds none either, and the Mentor Administration Role's assignment permission is `all`, so the create is not refused.) Recorded through `core/action_log.py` with every field's `{"from", "to"}`.
- The roster gets an *Add a member* button, never disabled, that opens a pop-up. On success the new profile opens, where the existing provisioning runs.
- `update_mentor`: a change of `mentorType` between Mentor and Member swaps the Contact's type; best-effort, reported in the save response.
- The setting goes in the settings registry and its fixture, with its row on System Settings.

**Built 12-09-26 as v0.423.0** in the worktree `~/work/member-add`, branch `feat/member-add`, not pushed. Also in it: ruling 137 (Member counts like Mentor in rulings 21 and 37, Doug's "a" 12-09-26), `core/schema_contract.py` lists Member, and the switch sits in System Settings' *Mentor logins* area.

**Stop 2.** Runbook `prompts/member-onboarding-stop2-runbook.html`, https://claude.ai/artifact/LCWj2pbJvSacNyjVjmKijy (Doug's choice A, 12-09-26: a full run with the test person Mia Membertest, real mailbox and sign-in, then cleaned up). Live check on the Association's system with the switch on there, signed in as a real non-administrator in the Mentor Administration Team. A runbook page is provided. The test records are deleted afterwards, after Doug's yes.

### Phase 3 — User Administration's *New Account* (same switch)

- With `MEMBER_ADD` on, *New Account* for a Regular or Admin account asks whether the account is for a person. For a person, the page stops and links to Mentor Administration's *Add a member*. For a system account, the administrator ticks *Not a person: no mailbox and no member record*, and that answer goes into the action-log row. API accounts pass as today.
- The check is made on the server, not only in the page.

**Stop 3.** Live check on the Association as Admin, with a runbook page.

### Phase 4 — existing members brought in line

- `scripts/backfill_member_contact_type.py`, dry run by default: for every profile typed Member, add *Member* to its Contact's type. It never removes Mentor; it reports a Contact typed Mentor whose profile is Member, for Doug to rule on case by case.

**Stop 4.** Doug reads each CRM's dry run and gives a go per CRM.

### Phase 5 — documents

- `prds/user-administration-plan.md` U3 reworded; `user-administration.md` and `training/user-administration-course/` brought in line (#101 (1) and (2)).
- `mentor-administration.md` gains *Add a member*; `users/CLAUDE.md`, `mentoradmin/CLAUDE.md` and the root `CLAUDE.md` "Members who do not mentor" section updated.
- `CHANGELOG.md` and `OPEN-ITEMS.md` #102 and #101.

**Stop 5.** Doug reviews the documents; publishing to the documentation site is Doug's `--publish`.

## 3. Not in this plan

- Switching `MEMBER_ADD` on in Cleveland's production and at the chapters: a separate ruling after Stop 5.
- Doug's own Association sign-in without a profile: left as it is.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.6 | 12-14-26 01:30 | Claude (Claude Code) | Doug's ruling of 12-14-26 01:25: New Account removed from User Administration; phase 4 stays owed. A dated paragraph under the status line. |
| 0.5 | 12-14-26 00:50 | Claude (Claude Code) | *Add a member* (phases 2 and 3) removed by Doug's decision of 12-14-26: every member, of any kind, joins through the registration form, where they accept the terms and are reviewed in the standard way; there is no use case for entering a person from the back office. `MEMBER_ADD` retired; stop 2 cancelled. The status line at the top says what still stands and what was found about phases 4 and 5. No earlier section was rewritten. |
| 0.4 | 12-09-26 02:10 | Claude (Claude Code) | Phase 2 built (v0.423.0); ruling 137; no team stamp, with the reason. |
| 0.3 | 12-09-26 01:04 | Claude (Claude Code) | Phase 1 built (v0.412.0); the schema contract's Member moved to Phase 2. |
| 0.2 | 12-09-26 00:45 | Claude (Claude Code) | Phase 0 result: all four CRMs ready, no handoff. Plan approved as written by Doug 12-09-26. |
| 0.1 | 12-09-26 00:40 | Claude (Claude Code) | Written after Doug ruled decisions C and B of #102 (both option A, 12-09-26). |
