# CRM handoff — the applications' own account writes email templates

Last Updated: 01-01-27 12:37 · Revision 0.1 — see change log at the end.

**One role changes: CustomAppAPIRole, the role of the applications' own CRM account, gains create, read and edit on Email Templates, and read on Email Template Categories.**
The network's shared email templates (#179, `prds/179-review-email-templates-plan.md`, task 5) are put into a chapter's CRM by the application's worker, under that account.
Without the grants nothing is written, nothing in use changes, and the template's page says that shared templates wait for the grant.
The cost: a program that holds the applications' key could change any email template. It can already read and write the client records.

**Not read on any CRM yet.** The dry run below reads what the role holds and says what it would change.

## 1. The change, in the CRM's terms

Administration → Roles → **CustomAppAPIRole** → the row **Email Templates** → **Create**: `yes`, **Read**: `all`, **Edit**: `all`; the row **Email Template Categories** → **Read**: `all` → Save.
Leave **Delete** as it is: the application never deletes a template this way. Nothing else changes.

The role's **Assignment Permission** must be `all`, because the templates it makes are assigned to nobody. The roles standard already asks for that; check it, and do not lower it.

The scripted way, dry run first: `scripts/migrate_shared_templates_role.py` through `scripts/run_with_admin.py --env <credential file>`, then `--apply`. Merge-only; it never lowers a level, reads the grants back and rebuilds.

## 2. Check

1. As an administrator, read the role CustomAppAPIRole: `data.EmailTemplate` holds create `yes`, read `all`, edit `all`; `data.EmailTemplateCategory.read` is `all`.
2. With `TEMPLATES_FROM_CENTRAL` on and a shared template released at the central system, it is in the CRM within about five minutes.

## 3. Where it stands

| CRM | State | Evidence |
|---|---|---|
| Business Mentors Association (the test system) | **Owed**, on Doug's go, before `TEMPLATES_FROM_CENTRAL` is switched on there. | — |
| Cleveland production | **Owed** before the switch is on there. | — |
| Boston, Lakeside | **Owed** before the switch is on at each chapter. | — |

To undo: set the same rows back to what the dry run printed before the change.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 01-01-27 12:37 | Claude (Claude Code, helper 179-review-email-templates) | First issue, with the script. Run nowhere. |
