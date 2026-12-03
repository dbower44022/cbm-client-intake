# Kickoff prompt — Boston's install session (12-03-26)

Last Updated: 12-03-26 09:23 · Revision 1.0 — change log at the end.

Operating mode: DETAIL.

You are working with Doug on **Boston Business Mentors'** applications
(`https://apps.bbmentors.org`, release v0.373.1, App Platform app
`4fab6656-0309-47d0-b339-b07a074bd37b`, doctl context `boston-central`;
CRM `crm.bbmentors.org`, 209.97.157.6, SSH key `~/.ssh/crm-boston`; local
credentials `~/.config/cbm-boston/boston.env`, read with a parser, never
sourced). Repository: `~/Dropbox/Projects/cbm-client-intake`. Read its
`CLAUDE.md` and these before anything else:

- `SYSTEM-SETTINGS-SETUP.md` § 8 (the Integrations tab) and **§ 8.9, Before
  you open the setup** — what Google and DigitalOcean each need in hand.
- `OPEN-ITEMS.md` #82 (Integrations tab; Boston), #89 (Chapter News), #92
  (training courses), #96 (Server Administration, what is owed).
- `server-administration.md`, `servers/CLAUDE.md`, and
  `prds/server-admin-plan.md` (rulings SA1 to SA13).
- `chapter-website-integration-guide.md` (draft 0.1, for Boston's
  Squarespace site).

## Where Boston stands (12-03-26 01:45)

- Running **v0.373.1**; migrations at 0058; EspoCRM integration test passes.
- **Switched on at Boston 12-02/03-26:** the activity page, the History tab,
  the new home page, the settings sub-tabs, Chapter News, the events rail,
  the **Integrations tab** (before the Google setup, on purpose); training
  courses (earlier). The two test courses are hidden. The colour-file
  placeholder was reset.
- **Built on Boston's CRM:** the events audience fields; Chapter News.
- **Not yet:** Google Workspace (the service account key is not set; the
  shared mailbox and mentor provisioning are on, so the 06:00 nightly test
  fails Google once — expected, Boston told). Server Administration (off).
  Website values (Doug emailed Boston for them). Business Evaluation and
  Ambassador CRM builds.

## This session's work, in order — one step at a time, Doug's go-ahead at each

1. **Google Workspace through the setup dialog**: System Settings →
   Integrations → Google Workspace → *Setup Google Workspace*. Check § 8.9's
   Google list with Doug first (the chapter's Google super administrator at
   the keyboard for the grant; the vault open). When the test passes, note
   it in #82.
2. **Server Administration**: switch `SERVER_ADMIN` on; the DigitalOcean
   setup dialog for the two tokens, made **as the Owner of the BBM CRM team**
   (check Doug's role at Settings → Team first — a Member is not offered
   billing and its tokens are invisible to the Owner); then Add a server and
   the agent's install as root on `crm.bbmentors.org` (tell Boston before);
   then one Take a snapshot. Never take an action on Boston's server without
   Doug's yes.
3. **The website**, if Boston's values have arrived: enter them at System
   Settings (website addresses first, policy pages, colours and fonts,
   public details), switch on *Forms in website frames* (and the newsletter
   form if wanted), then check the guide's Squarespace steps on Boston's site
   and raise the guide to 1.0.

## Rules this work has learned

- Read the live state yourself before writing any step (healthz, the worker
  log, the CRM read-only, a container console for on/off and set/not-set —
  never a secret's value).
- Every runbook section that uses a terminal opens its own terminal, names
  the computer (desktop, host name doug-System-Product-Name) and `cd`s.
- Name sign-ins exactly: Boston's applications administrator is **Admin**
  (username `admin`); never use the provisioning account.
- Doug's Chrome may be shared with another session: if a tab detaches, check
  the result from outside (curl, a container read) before retrying.
- Commit by explicit paths; another session may hold uncommitted changes.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-03-26 09:23 | Claude (Claude Code) | First version, at the close of the 12-02/03-26 session. |
