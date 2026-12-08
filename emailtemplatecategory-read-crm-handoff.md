# CRM handoff — the Marketing Admin Role reads email template categories

Last Updated: 12-08-26 10:05 · Revision 0.1 — see change log at the end.

**One grant changes: the Marketing Admin Role's Email Template Categories Read goes from no to all.**
The email template editor (v0.410.0, `EMAIL_TEMPLATE_EDITOR`; `prds/email-template-editor-plan.md`) offers a Category drop-down, read from the CRM as the signed-in member.
The Marketing Admin Role has no grant on Email Template Categories, so Mark Marketing and every other member of the Marketing Admin Team cannot choose a category: the editor says so in words and saves the template without one (read on the Business Mentors Association's CRM 12-08-26, plan § 5).
Creating, changing and deleting a category stay administrator configuration (plan decision 7), so only Read is granted.

## 1. The change, in the CRM's terms

Administration → Roles → **Marketing Admin Role** → the row **Email Template Categories** → **Read**: `all` → Save.
Leave Create, Edit and Delete at `no`. Nothing else changes.

The scripted way, dry run first: `scripts/migrate_template_category_role.py` through `scripts/run_with_admin.py --env <credential file>`, then `--apply`. Merge-only; it never lowers a level, reads the grant back and rebuilds.

## 2. Check

1. As an administrator, read the Marketing Admin Role: `data.EmailTemplateCategory.read` is `all`.
2. Signed in to the application as Mark Marketing, with `EMAIL_TEMPLATE_EDITOR` on: open a template in the editor. The Category drop-down lists *Client Services* and *Client Communication*, and the "cannot read categories" message is gone.

## 3. Where it stands

| CRM | State | Evidence |
|---|---|---|
| Business Mentors Association (the test system) | **Owed**, before stop 1 (Doug's option A, 12-08-26). Needs Doug's go for the change. | — |
| Cleveland production | **Owed** before `EMAIL_TEMPLATE_EDITOR` is switched on there. | — |
| Boston, Lakeside | **Owed** before the switch is on at each chapter. | — |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-08-26 10:05 | Claude (Claude Code) | First issue, after the phase 1 build found the missing grant. |
