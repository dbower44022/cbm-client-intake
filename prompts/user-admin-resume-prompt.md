# User Administration — resume prompt

Last Updated: 12-04-26 23:52 · Revision 1.0 — change log at the end.

Operating mode: DETAIL.

Continue the User Administration arc in `~/Dropbox/Projects/cbm-client-intake`. Read `prds/user-administration-plan.md` (revision 0.22; rulings U1 to U7 bind) and `users/CLAUDE.md` first.

**Where it stands (12-04-26 23:52).** Phases 0 to 4 and 3a are built, live everywhere `main` deploys, and their stops passed or were closed by Doug; `USER_ADMIN`, `USER_CONTACT_LINK` and `USER_CONTACT_COPY` are on at the Business Mentors Association's system only. Phase 5 is written (v0.391.1, pushed, live at the Association as v0.392.1): the administrator guide `user-administration.md` (draft 0.1) and the course `training/user-administration-course/` (draft 0.1, taken on the trainee's own chapter with their own administrator sign-in, Doug's choice B; it uses the new `{{app_url}}` course token).

**Next: stop 5, which closes the arc.** Doug (1) reviews `user-administration.md`, and (2) runs the course on the Association's system as Admin, from User Administration's Training button. Then: apply his changes, take the guide and the course to 1.0 if he approves, and publish the guide to the documentation site with `scripts/publish_docs.py` (a new `PUBLISHED` entry plus a book and page on the site; ask Doug which book).

**Also open, to raise with Doug, not to decide:**

- Stop 4's two questions: is `crm.config` meant to be an administrator account on the Association; should training sign-ins (the Sandbox address domain) be left off the health report as the training report leaves them off.
- `OPEN-ITEMS.md` #100: phase 3a's rollout to Cleveland's production and Boston, and whether the worker on each deployment has the administrator sign-in (the readiness card *Logins linked to their Contacts* says).
- Rows recorded by phase 3a before v0.391.1 carry `old`/`new` keys, which the History tab does not show; left as they are.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-04-26 23:52 | Claude (Claude Code) | Written at the close of the session that built phases 3a, 4 and 5 (Doug: "update docs and close this session"). |
