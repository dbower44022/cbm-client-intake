# Kickoff prompt — Boston's Google Workspace integration (guide stage 10)

Last Updated: 12-02-26 15:04 · Revision 1.0 — see change log at the end.

Paste everything below the line into a fresh Claude Code session rooted in
`~/Dropbox/Projects/cbm-client-intake`. Approved by Doug 12-02-26.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). Open every reply with
the local time from `date`. The first reply states the operating mode and the
`CLAUDE.md` files loaded.

The work today: connect Boston Business Mentors' applications to Boston's
Google Workspace, through the Integrations tab's Google Workspace setup dialog,
then switch Boston's integrations on and prove them. Boston is a chapter's
**live production system**.

## Read before any work

- `OPEN-ITEMS.md` item 82: its paragraph **Boston, 12-02-26** (what was done
  the day before) and item (1) (how production's tab was switched on).
- The memory file `boston-chapter-build-state.md` (addresses, the doctl
  context `boston-central`, the secrets file `~/.config/cbm-boston/boston.env`,
  what is owed).
- `setup/CLAUDE.md` and `SYSTEM-SETTINGS-SETUP.md` § 8 (the Integrations tab).
- The deployment guide's stage 10 step files:
  `prds/chapter-network/deployment-guide/steps/stage-10.yaml` (steps 10.1 to
  10.6), and the Google Workspace setup screens they carry (`wizard:` keys).
- The live review runbook https://claude.ai/artifact/11KuG6XaP1nN6dvP6Gon5c,
  sections 6b and 10: the shape every step page today follows (a private
  window, the address, the named sign-in, the navigation, one action per step,
  the exact words to expect).

## Where Boston stands (checked 12-02-26 14:39)

- Applications: `https://apps.bbmentors.org/`, release **v0.368.0** (the newest
  code), App Platform app `4fab6656-0309-47d0-b339-b07a074bd37b`, doctl context
  `boston-central`. Overrides: the public events page on, acronym BBM, the
  colour file address.
- CRM: `https://crm.bbmentors.org`. Its EspoCRM integration test passes every
  check (System Management Team and the eight event email templates added
  12-02-26). The CRM administrator sign-in is `admin`.
- **The Integrations tab is off at Boston**, and every Google switch is off.
- Google: the chapter's Workspace administrator is `admin@bbmentors.org`
  (memory). Whether the shared mailboxes (info@, alerts@), the groups and a
  Google Cloud project exist is **not known**: read it, do not assume it.

## The work, in order, with its stopping points

1. **Read Boston's state yourself first** (memory `verify-before-runbook`):
   `/healthz`, the integration settings set or not set (in Boston's web
   container, printing on/off and set/not-set only, never a value), and the
   EspoCRM test read-only. Ask Doug only what cannot be read: chiefly what
   exists in Boston's Google Workspace and Google Cloud today.
2. **Switch Boston's Integrations tab on first.** The Google setup dialog lives
   on that tab, so it has to be on before stage 10 can be walked there. With
   every Google switch off, the nightly test covers only EspoCRM, which passes.
   Write the steps as a runbook page in the shape of section 10 (Boston's
   address, `admin`, the Features group row *Integrations tab*, Value On, a
   reason, Save, then the EspoCRM Test Integration). **Stopping point 1:**
   Doug runs it and reports.
3. **Write the Google setup walk** as a runbook page: one step per screen of
   the Google Workspace setup dialog (`Other Actions ▾ → Review the setup`,
   step 1 of 44), with the answers Doug chooses for Boston, as section 6b did
   for the Association. Before writing it, put to Doug **one at a time** the
   answers that are his to choose: which features Boston turns on now
   (documents in Drive, reading incoming mail, the shared mailbox, Calendar,
   Meet transcripts, mentors' mailboxes and mailbox creation, the All Members
   group) and the addresses (shared mailbox, alert addresses, the delegated
   admin). Steps done outside the application — in Google Workspace's admin
   console or Google Cloud — each name the console, the page and the exact
   control. **Stopping point 2:** Doug approves the answers and the page.
4. **Doug walks the setup.** Each failed step's red box comes back to you;
   put each finding to Doug as a fix or an open item, one at a time.
   **Stopping point 3** after each finding.
5. **Prove it:** Boston's Google Workspace Test Integration (the whole
   delegation grant is checked only by the button), then the worker restarted
   if a mail switch was turned on (the worker reads mail switches at boot),
   then the worker log read for the Gmail sync and Drive lines. **Stopping
   point 4:** report.
6. **The next morning:** read Boston's nightly integration test result
   (06:00 New York time) in its container.

## Rules that bit this work before

- Every step names the window, the address, the sign-in (display name and
  username), and the tab; one action per step; the exact words to expect;
  every form value written out. Close in the setup dialog is at its **top
  right**.
- The setup dialog writes nothing when a value is unchanged (v0.366.5), and
  the shared drive button keeps a drive already saved (v0.366.4).
- Never read `boston.env` with a shell: parse it in Python. Never print a
  secret's value. Run anything that needs Boston's administrator credentials
  inside its web container (`doctl --context boston-central apps console
  <app-id> web`, the pty pipe in memory `do-app-console-scripting`).
- Commit with an explicit path list (other sessions share the checkout);
  Doug pushes. Any code fix is its own version; Boston gets code only through
  a cut release.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-02-26 15:04 | Claude (Claude Code) | Approved by Doug. |
| 0.1 | 12-02-26 14:40 | Claude (Claude Code) | Drafted after release v0.368.0 reached Boston, for Doug's approval. |
