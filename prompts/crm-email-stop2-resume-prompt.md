# Resume prompt — the CRM sends no email, stop 2

Last Updated: 12-09-26 00:56 · Revision 1.1

**Replaced 12-09-26 by `prompts/crm-email-stop2-prompt-v0.1.md`**, which carries Doug's ruling on the second account (option 1). Do not run this one.

Operating mode: DETAIL.

Resume the plan `prds/crm-email-elimination-plan.md` (read it first, then `OPEN-ITEMS.md` #107). Phases 1 and 2 are built and live on the Business Mentors Association's system (v0.404.0 and v0.407.0); `APP_PASSWORD_MAIL` is on there only. Stop 1 passed 12-07-26.

1. Ask Doug the one open ruling, #107 (1): who makes the second account for the *Stop the password and email a link* check — Claude creates `pwtest.stop2` (email `doug.bower+pwstop2@mentorsassociation.org`, a random password Claude keeps, deleted when stop 2 closes) with Doug's go in words; Doug creates it in the runbook; or that action is skipped live. The auto-mode check refuses the create without his go in words.
2. Write stop 2's runbook page (the stop 1 page, https://claude.ai/artifact/Stg7FWRaTybzZbVMQiM5pn, is the model): System Settings → Email → Sign-in emails → *Minimum password length* 7 (refused) then 12; portal *Forgot your password?* with user name `doug.bower@mentorsassociation.org` and a wrong address, then the right one (same words both times, one email); set a password with that link, an 11-character one refused first; My settings → Password → *Email me a reset link instead*; *Stop the password and email a link* on the second account. Before you start: the admin sign-in in an Incognito window, Doug's Gmail open.
3. After stop 2: phase 3, the two welcome emails (User Administration's new account with *Email the sign-in*, Mentor Administration's provisioning; `sendAccessInfo` today).

Mind the shared git index: other sessions commit in this folder. Stage only your own files, and check `git log --stat` after each commit.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-09-26 00:56 | Claude (Claude Code) | Marked replaced by the approved stop 2 kickoff prompt. |
| 1.0 | 12-08-26 00:15 | Claude (Claude Code) | Written at the end of the 12-07-26 session, before a reboot. |
