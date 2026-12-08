# Kickoff prompt — email templates in the application, phase 1: the editor

Last Updated: 12-08-26 01:52 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-08-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 1 of `prds/email-template-editor-plan.md` (revision 1.0, approved by Doug 12-08-26). Its one stopping point is **stop 1**, at the end; between the start and stop 1, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/email-template-editor-plan.md` in full: Doug's rule (users never sign in to the CRM), rulings E1 (B: one shared editor, opened from the applications that use templates) and E2 (A: staff only), and the twelve decisions in § 4.
- `OPEN-ITEMS.md` #110: the audit this plan came from.
- `comms/templates.py` in full: how templates are listed, filled (`parse_template`, the CRM's `prepare`), cleaned (`sanitize_template_html`, `_neutralize_fonts`) and checked for unfilled placeholders (`leftover_tokens`). The editor reuses these; it does not copy them.
- `comms/quicksend.py` (`register_quicksend`, the `/emailtemplates` endpoints) and `frontend/shared/quickmail.js` and `compose.js`: the email windows whose template picker gains *Manage templates*.
- The templates the code finds by name, which the editor protects (plan decision 3): `events/email_templates.NAMES` (the eight event templates), `MentorAssignmentNotice` (`assignments/frontend/app.js`, listed in `scripts/preflight_crm.py` `REQUIRED_EMAIL_TEMPLATES`) and the setting `OPS_REPLY_TEMPLATE` (default `InfoRequestReply`, `core/config.py`). Gather them in **one function** that reads the setting per call; a test fails if a name used by code is missing from it.
- `frontend/shared/richtext.js` and how the email signature refuses images (the CBMRichText convention in the root `CLAUDE.md`).
- The four applications that get a door: `events/frontend/` (Event Administration), `campaigns/frontend/` (Marketing Management), `ops/frontend/` (Submission Admin), and the quick email of Client Administration and Mentor Administration.
- The root `CLAUDE.md` conventions: `busy.js` then `textsize.js` first, `panel.css`, the shared grid (`grid.js`), `{{org}}` and `{{abbr}}`, buttons never disabled or hidden, no bare `vh`, no links styled as buttons, Other actions ▾, every action in a pop-up and never the browser's confirm, `record_action` with `{"from", "to"}`, `forbidden_hint` on a 403, `is_not_found` on a 404.
- The EspoCRM gotchas in the root `CLAUDE.md`, above all: `{{…}}` erased at render (EspoCRM 10); a list `maxSize` above 200 is a 403; a metadata read must go through `EspoClient.metadata`.
- `setup/CLAUDE.md`, and the memory on the setup fixture: the new switch needs its row in `tests/fixtures/setup_payload_before_integrations.json`.

## Before writing code: read the CRM

On the Business Mentors Association's CRM, through `scripts/espo_admin.py`, read `entityDefs.EmailTemplate` (fields, links) and the Marketing Admin Role's `EmailTemplate` and `EmailTemplateCategory` grants. Write down what you find in the plan's § 5 under phase 1. The editor offers only fields the CRM has (feature-detect, as the convention says). Do not change the CRM.

## What phase 1 builds

1. **The switch `EMAIL_TEMPLATE_EDITOR`** (off), read per request, on the System Settings page with its fixture row.
2. **The server**, one module beside `comms/templates.py` and one router, every call as the signed-in member: list (search, category filter, the protected flag, paged at 200 or below), read one, create, update (only changed fields sent), delete, preview against a record the member picks, attachments add and remove, the category list. Each refusal says why in words: the missing grant, the protected name, each `{{name}}` with its `[[name]]` form.
3. **The editor**, one shared frontend in `frontend/shared/` (a grid of templates with Search and Category, then a template's page: name, subject, category, body in CBMRichText with images refused, attachments, Preview, Save, and Other actions ▾ with Delete). A protected template's name is read-only with the reason beside it, and Delete explains on click why it cannot.
4. **The doors (E1 B, decision 12)**: Event Administration opens it filtered to its eight templates; Marketing Management and Submission Admin open it unfiltered; the template picker in the staff applications' email windows gains *Manage templates*. Client Management, Partner Management and Funder Management get no door. While the switch is off, no door shows.
5. **The action log** (decision 9) on create, save and delete.
6. Tests for each of the above, the full suite passing, a `CHANGELOG.md` entry and a version bump.

Not in phase 1: the guides (phase 2) and the course (phase 3).

## Stop 1

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's system after he pushes: switch on `EMAIL_TEMPLATE_EDITOR` at System Settings; then, in a private window signed in as the Marketing Admin training sign-in (name it in the page, from *Training sign-ins*), open the editor from Event Administration and from Submission Admin; create a template named with Doug's initials and `Practice`; try `{{eventName}}` in its body and read the refusal; preview it against a named contact from `training/demo-records.md`; try renaming `EventReminder` and deleting it, and read both refusals; delete the practice template. Wait for his result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-08-26 01:52 | Doug | Approved as written. |
| 0.1 | 12-08-26 01:28 | Claude (Claude Code) | Drafted from plan revision 1.0, approved by Doug 12-08-26. |
