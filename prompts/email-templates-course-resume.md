# Resume prompt — the Writing email templates course, rehearsal and 1.0

Last Updated: 12-08-26 00:08 · Revision 1.0 — see change log at the end.

**Superseded 12-09-26** by `prompts/email-template-editor-phase-3-prompt-v0.1.md`: the course no longer uses the CRM, so steps 1 and 2 below no longer apply.

Operating mode: DETAIL.

The *Writing email templates* course (`training/email-templates/`, draft 0.1, v0.405.0) is live on the Business Mentors Association's system behind Event Administration's **Training** button. Doug is rehearsing it. State and history: `OPEN-ITEMS.md` #106 item (7); `CHANGELOG.md` 0.405.0 and 0.405.1.

Already in place on the training system: the Marketing Admin Role may delete its own email templates (`emailtemplate-delete-own-crm-handoff.md`); *Training sign-ins* holds a `Marketing Admin` entry (added with `scripts/add_training_signin.py`); the course page fills `{{training_crm_url}}` and the sign-in (checked 12-07-26 23:25).

What to do:

1. Ask Doug for his rehearsal report: what step 3.7 showed in *Assigned User* before he touched it, what the menu beside *Edit* offered at step 5.2, and any step whose screen differed from its *You should see*.
2. Correct the course from the report (labels only from what Doug saw, or read from the CRM's layout and language files through `scripts/espo_admin.py` — never invented).
3. Raise it to revision 1.0 (a significant revision; the change log's 1.0 row is what a returning reminder shows), on a branch in a worktree under `~/work`, full test suite after the final rebase, then ask Doug before pushing.
4. Check whether any practice template was left on the training system (`EmailTemplate` names starting `Practice`); report, do not delete without Doug's yes.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-08-26 00:08 | Claude (Claude Code) | Written at the close of the 12-06/07-26 events check session. |
