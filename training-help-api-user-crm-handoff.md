# Training help — the read-only role and API user, on the Business Mentors Association's CRM

Last Updated: 12-02-26 01:34 · Revision 1.0 — change log at the end.

**Approved by Doug at stop 5a, 12-02-26, and applied on the Association's CRM
the same day.** `--verify` read: engagements listed (27), Action Log refused
(403 *No read access*), creating a Company refused (403 *No create access*). Decision 15 of
`prds/training-app-plan.md`; rulings TR11 and TR12.

## 1. What it is for

The training help agent (*I need help* on a course step) reads the training
system's records so it can answer "what went wrong" with facts. It reads
through a sign-in of its own that can read and can never write, so what it
can do does not depend on which application it runs in. On the Association
the live application and the training system share one CRM; the agent still
never uses the application's org-wide key (`customapps`).

## 2. What is created

Both on `crm.businessmentorsassociation.org` only. Nothing on crm-test,
Cleveland's production or Boston: they have no training system of their own.

**A role.** Administration → Roles → Create Role.

- **Name:** `Training Help Read Role`
- **Scope Level** for each record type below: **Create** no, **Read** all,
  **Edit** no, **Delete** no, **Stream** no.
  - Account (shown as Company)
  - Contact
  - Client Profile (`CClientProfile`)
  - Engagement (`CEngagement`)
  - Mentor Profile (`CMentorProfile`)
  - Session (`CSession`)
  - Business Evaluation (`CBusinessEvaluation`)
  - Action Item (`CActionItem`)
  - Survey Response (`CSurveyResponse`)
  - Intake Submission (`CIntakeSubmission`)
  - Ambassador Activity (`CAmbassadorActivity`)
  - Partner Profile (`CPartnerProfile`)
  - Sponsor Profile (`CSponsorProfile`)
  - Event (`CEvent`)
  - Event Registration (`CEventRegistration`)
- Every other record type: not set, which a role reads as no access. That
  includes User, Team, Role, Email, Action Log, Conversation and
  Communication.
- **Permissions**, every one **No**: Assignment, User, Export, Mass Update,
  Portal, Data Privacy, Follower Management, Group Email Account, Message,
  Audit, Mention.
- **Field Level:** nothing. The application's tools return a fixed list of
  fields per record type and never an email address or a telephone number
  (section 4).
- **Teams:** none. The role is attached to the user directly.

**An API user.** Administration → API Users → Create API User.

- **User Name:** `traininghelp`
- **Name:** Training Help (read-only)
- **Authentication Method:** API Key
- **Roles:** Training Help Read Role. **Teams:** none. **Is Active:** yes.

The API key EspoCRM generates becomes the System Settings entry
`TRAINING_SYSTEM_API_KEY` on the Association's application. It is never
printed or written in the repository.

## 3. How it is applied and verified

By script, not by hand: `scripts/migrate_training_help_user.py`, dry run by
default, run through `scripts/run_with_admin.py --env
~/.config/cbm-bma/bma.env`. The dry run was read on 12-02-26 01:14: the
role and the user do not exist; the 15 record types are present and
access-controlled.

1. `--apply` creates the role and the user, reads the role back and fails
   if it differs, and appends the key to `~/.config/cbm-bma/bma.env` as
   `TRAINING_SYSTEM_API_KEY`, unprinted.
2. `--verify` signs in **with the new key**, never as the administrator:
   - a list of engagements must answer (the read that must succeed);
   - a list of Action Log records must be refused (outside the role);
   - creating a Company must be refused (the write that must fail). Should
     it ever succeed, the record is deleted at once with the administrator
     login and the run fails.
3. The key is entered at the Association's System Settings, and the setting
   reads back as *set*.

## 4. What the application adds on its side

- The tools search and read only the 15 record types above, and return a
  fixed list of fields for each: names, statuses, dates, links between the
  records. Never an email address or a telephone number: since 11-12-26 the
  Association's CRM holds test records with real people's addresses
  (`OPEN-ITEMS.md` #87), and trainees give their own real address in step
  1.2 of the evaluation course.
- Every tool result and every answer is scrubbed of every secret setting's
  value, the training sign-ins included.

## 5. Undo

Administration → API Users → `traininghelp` → Remove; Administration →
Roles → Training Help Read Role → Remove; clear `TRAINING_SYSTEM_API_KEY` at
System Settings. Nothing else depends on either.

## 6. A restore before the baseline re-capture

Roles survive a training restore (`SANDBOX-RESET.md`); users do not. A
restore before the re-capture owed in `OPEN-ITEMS.md` #87 removes
`traininghelp`, and help answers *unavailable* until the script is run
again, which mints a new key to enter at System Settings. Re-capturing after
this is applied keeps the user.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-02-26 01:34 | Claude (Claude Code) | Approved by Doug; applied and verified on the Association's CRM. |
| 0.1 | 12-02-26 01:15 | Claude (Claude Code) | Drafted for stop 5a of phase 5. Record types read live on the Association's CRM 12-02-26. |
