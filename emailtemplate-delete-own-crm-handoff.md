# CRM handoff — the Marketing Admin Role deletes its own email templates

Last Updated: 12-07-26 22:55 · Revision 1.0 — see change log at the end.

**One grant changes: the Marketing Admin Role's Email Templates Delete goes from no to own.**
The *Writing email templates* course (`training/email-templates/`) has each trainee write a practice template and delete it at the end. Email templates are configuration, so a training-system restore never removes them, and without this grant every practice template would stay for good (Doug, 12-07-26, option A).
"Own" means a template whose Assigned User is the person deleting it; the course has the trainee check that field before saving.

## 1. The change, in the CRM's terms

Administration → Roles → **Marketing Admin Role** → the row **Email Templates** → **Delete**: `own` → Save.
Nothing else changes: the role already creates templates and edits all of them.

The scripted way, dry run first: `scripts/migrate_template_delete_role.py` through `scripts/run_with_admin.py --env <credential file>`, then `--apply`. Merge-only; it never lowers a level, and reads the grant back.

## 2. Where it stands

| CRM | State | Evidence |
|---|---|---|
| Business Mentors Association (the training system) | **Done 12-07-26 22:45** by Claude as `crm.config`; read back `delete: own`; rebuild 200. | Session output 12-07-26. |
| Cleveland production, Boston, Lakeside | **Not needed** unless the chapter's own staff take the course on their own CRM; the course is delivered on the training system. | — |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-07-26 22:55 | Claude (Claude Code) | Written after the training system's change. |
