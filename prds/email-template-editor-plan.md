# Email templates in the application — plan

Last Updated: 12-09-26 00:27 · Revision 1.5 — see change log at the end.

**Status: approved by Doug 12-08-26 01:27. Phase 1 built 12-08-26 (v0.410.0, not pushed); stop 1 owed. Phase 2 built 12-08-26 (the two guides); stop 2 owed.** Open item `OPEN-ITEMS.md` #110 (1). Doug's rule, 12-08-26: users never sign in to the CRM; every action they need is done in the application (scope option A: staff and mentors; CRM administrators keep doing configuration in the CRM).

## 1. Purpose

An **email template** is a ready-written email kept in the CRM (`EmailTemplate`). The application already uses templates in three ways. The email windows list them and fill one in (`comms/templates.py`). The event emails and two other features look a template up by its exact name and send it (`events/confirm.py`, `events/notify.py`). Feature readiness creates the eight event templates when they are missing (`events/readiness.py`).

No screen in the application lets a person **write, change or delete** a template. Today that is done in the CRM, which `event-administration.md` tells staff to do and which the *Writing email templates* course teaches. This plan builds that screen, so the course can be rewritten to stay inside the application.

## 2. Terms

- **Email template**: one `EmailTemplate` record in the CRM: a name, a subject, a body, and optionally a category, attachments, an assigned user and teams.
- **Named template**: a template a feature finds by its exact name: the eight event templates (`EventConfirmation` and the others), the mentor assignment notice and the reply to an information request. Renaming one breaks that feature.
- **Template editor**: the screen this plan builds.
- **CRM placeholder**: one pair of curly brackets, such as `{Person.firstName}`, filled by the CRM.
- **Application placeholder**: two pairs of square brackets, such as `[[eventName]]`, filled by the application, in the event templates only.

## 3. Decisions for Doug

**E1 — Where the editor lives and who may open it. Ruled B by Doug, 12-08-26 01:21: one shared editor, opened from the applications that use templates.** The options were:

- **A. One new application, *Email Templates*, with its own tile and team gate** (`EMAIL_TEMPLATES_ALLOWED_TEAMS`, default Marketing Admin Team). Every template the member's CRM role can see, in one grid.
- **B. One shared editor, opened from the applications that use templates**: Event Administration (its eight named templates), Marketing Management and Submission Admin (all templates), and a *Manage templates* button in the email window's template picker. No new tile.
- **C. Both**: the application of A, plus the buttons of B that open it.

Recommended and chosen: **B**. Staff meet templates where they use them, and there is no new tile to learn. Its cost: no single place lists every template, and each door needs its own filter.

**E2 — May mentors write their own templates? Ruled A by Doug, 12-08-26 01:24: no, staff only in this plan; mentors' own templates are a later phase if mentors ask.** As it stood: The Mentor Role reads templates at *team* today and writes none. Options: **A.** no, staff only in this plan; **B.** yes, each mentor's own templates, visible to them alone (a CRM grant per role, create and edit at *own*). Recommendation: **A** now, B as a later phase if mentors ask. Its cost: a mentor who wants a reusable email still asks staff.

## 4. Decisions taken in the plan (announced, not asked)

1. **The CRM stays the store.** The editor reads and writes `EmailTemplate` as the signed-in member, so the CRM's role grants decide who may see, change and delete what. No copy of a template is kept in the application database.
2. **The body is edited with the shared CBMRichText editor** (`frontend/shared/richtext.js`). Fonts, sizes and colours are dropped on save, as the email windows already drop them on use (`comms/templates.py`, `_neutralize_fonts`).
3. **A named template cannot be renamed or deleted in the editor.** Its name is shown read-only with the reason ("Event emails find this template by its name"). The list of names comes from the code that uses them (`events/email_templates.py` and the two others), never retyped.
4. **Double curly brackets are refused on save** with a message naming each one and its square-bracket form, because EspoCRM 10 erases them at render (proved 12-07-26).
5. **Preview** fills the template through the CRM's own `prepare` action against a record the member picks, exactly as an email window does, and lists any placeholder left unfilled (`leftover_tokens`).
6. **Attachments**: added and removed in the editor (Attachment upload, related to the template). Inline images are refused, as in the email signature, because recipients cannot reach the application's image proxy.
7. **Category** is a drop-down of the CRM's `EmailTemplateCategory` records. Creating a category stays administrator configuration (option A of the rule).
8. **Delete opens a pop-up** saying what it removes, never the browser's confirm; buttons are never disabled; a refusal names the missing grant (`forbidden_hint`).
9. **Every save and delete is recorded** with `core/action_log.record_action`, with old and new values (`{"from", "to"}`) for name, subject and category; the body's change is noted, not stored.
10. **A switch, `EMAIL_TEMPLATE_EDITOR`, off by default**, with its row in the System Settings test fixture. Rollback is the switch.
11. **CRM grants**: no change for the Marketing Admin Role (it creates and edits all templates, and deletes its own since 12-07-26). Any other team given the editor by E1 needs a grant: a handoff per role, written after E1.
12. **The *Manage templates* button sits only in the staff applications' email windows** (Submission Admin, the quick email of Client and Mentor Administration, Event Administration, Marketing Management), never in Client Management, Partner Management or Funder Management, which mentors and managers use (follows from E2 A).

## 5. Phases and stopping points

1. **Phase 1 — the editor**: list, open, edit, create, delete, preview, the named-template guard and the double-bracket refusal, at the door or doors E1 chooses. **Stop 1**: Doug checks it on the Association's system as a Marketing Admin training sign-in, by a runbook. **Passed 12-09-26**, on the second run: the first failed at the delete (templates were made unassigned, and the Marketing Admin Role deletes at *own*), fixed in v0.410.2 by assigning a new template to its maker. The category read grant was applied on the Association 12-08-26 (`emailtemplatecategory-read-crm-handoff.md`).
   - **Read on the Association's CRM before building, 12-08-26** (EspoCRM 10.1.5, as `crm.config`, read only). `EmailTemplate` fields: name (required), subject, body (wysiwyg), isHtml, category (link to `EmailTemplateCategory`, a category tree), attachments (`attachmentMultiple`, link `attachments`, Attachment children), status (enum Active / Inactive), oneOff, description, assignedUser, teams. Scope: `customizable: false`, field-level ACL off, no stream. Grants: **Marketing Admin Role** — EmailTemplate create yes, read all, edit all, delete own; **no `EmailTemplateCategory` grant**. Mentor Role: templates create, read team, edit team, delete own; categories read all. Standard User, Partner and Sponsor Manager roles: templates read all, edit no. The Marketing Admin Team carries the Marketing Admin Role only, so **Mark Marketing cannot read the category list**: the editor shows the reason in words and saves without a category. A handoff granting that role read on `EmailTemplateCategory` is owed (open item #110). The CRM held 11 templates: the eight event templates, `MentorAssignmentNotice`, `Appointment Reminder` and `Case-to-Email auto-reply`; categories *Client Services* and *Client Communication*.
   - **What the editor offers**: name, subject, category, body, attachments. Status, one-off, description, assigned user and teams are not offered (not asked for; the CRM's defaults stand).
   - **Built (v0.410.0)**: the page `/shared/template-editor.html` (`?set=events` from Event Administration), the API `/email-templates/api`, the switch, the doors and the action log, as `CHANGELOG.md` 0.410.0 lists. Announced in the build: the editor opens for a member of any door application's team (no new setting); a name another template already has is refused; the action log has no stream note because `EmailTemplate` has no stream.
2. **Phase 2 — the guides**: `event-administration.md` § *Follow-up emails* and `email-management.md` point to the editor, not the CRM. **Stop 2**: Doug reads the changed sections. **Passed 12-09-26.** *Built 12-08-26*: `event-administration.md` 1.5 (§ *Follow-up emails*: the *Email templates* button, three steps, the named-template and picture rules, the double-bracket refusal) and `email-management.md` 1.1 (§ 5: *Writing and changing templates*, the doors, the editor's rules; a requirement row; a revision block, which it lacked).
3. **Phase 3 — the course rewritten**: `training/email-templates/` done entirely in the application, raised to 1.0. **Stop 3**: Doug's rehearsal on the Association's system, by a step-by-step page, reporting any screen that differed from the course. *Built 12-09-26 (v0.411.1)*: six sections in one private window as the Marketing Admin training sign-in (open the editor from Event Administration, read EventConfirmation, write a practice template with a category and the double-bracket refusal, Preview against Dana Whitcomb, use it in Submission Admin's email window, delete it and see EventReminder refuse); the *Assigned User* step dropped; revision 1.0; a test keeps CRM sign-ins and CRM screens out of the course. Stop 3 owed.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.5 | 12-09-26 00:27 | Claude (Claude Code) | Phase 3 built (v0.411.1): the course rewritten to stay in the application, revision 1.0. Stop 3 owed. |
| 1.4 | 12-09-26 00:16 | Claude (Claude Code) | Stop 2 passed: Doug approved the two guide sections. Phase 3 next. |
| 1.3 | 12-09-26 00:12 | Claude (Claude Code) | Stop 1 passed on the second run, after the v0.410.2 fix. Stop 2 owed. |
| 1.2 | 12-08-26 02:30 | Claude (Claude Code) | Phase 2 built: the two guides point to the editor. Stop 2 owed. |
| 1.1 | 12-08-26 02:17 | Claude (Claude Code) | Phase 1 built (v0.410.0): the CRM read of 12-08-26 and what was built, under § 5 phase 1. |
| 1.0 | 12-08-26 01:27 | Claude (Claude Code) | Approved by Doug as written. |
| 0.3 | 12-08-26 01:24 | Claude (Claude Code) | E2 ruled A by Doug: staff only; decision 12 added, the Manage templates button in the staff applications only. |
| 0.2 | 12-08-26 01:21 | Claude (Claude Code) | E1 ruled B by Doug: one shared editor, opened from Event Administration, Marketing Management, Submission Admin and the email window's template picker. |
| 0.1 | 12-08-26 01:17 | Claude (Claude Code) | First draft, after Doug's rule that users never sign in to the CRM (12-08-26, option A). E1 and E2 open. |
