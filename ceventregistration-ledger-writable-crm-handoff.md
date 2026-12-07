# CRM handoff — make the confirmation ledger writable

Last Updated: 12-07-26 15:06 · Revision 1.0 — see change log at the end.

**One field changes: `CEventRegistration.confirmationSentAt` loses its Read-only tick.**
The application stamps this field when it sends a registrant's confirmation or waiting-list email, so a retried delivery never sends the same email twice.
Built Read-only, it never stored: EspoCRM turns the Read-only tick into a global restriction that silently drops every API write, administrators and the org-wide key included (HTTP 200, nothing stored; ruling 40).
Found 12-07-26 in the Business Mentors Association's events check: Ev One's confirmation was sent, and the registration still read no confirmation sent.

## 1. The change, in Entity Manager terms

Administration → Entity Manager → **Event Registration** (`CEventRegistration`) → Fields → **Confirmation Sent At** (`confirmationSentAt`) → untick **Read-only** → Save.
Nothing else changes. If staff must be kept off the field, use a field rule on their role (Read: yes, Edit: no), never the Read-only tick.

The scripted way, dry run first: `scripts/migrate_registration_ledger_field.py` through `scripts/run_with_admin.py --env <credential file>`, then `--apply`. It reads the field's complete definition, clears Read-only, writes it back whole, rebuilds and reads it back.

## 2. Where it stands

| CRM | State | Evidence |
|---|---|---|
| Business Mentors Association | **Done 12-07-26 15:03** by Claude as `crm.config`; read back writable; a stamp on Ev One's registration then stored. | Session output 12-07-26. |
| Boston | **Owed.** Read 12-07-26: the field is Read-only. Boston is a real chapter: apply at a release slot. | Read-only metadata read, 12-07-26. |
| Cleveland production | **Not read** (no credential on the build computer). Check before the next release. | — |
| crm-test | **Not read**, same reason. | — |
| Lakeside | **Not read.** | — |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-07-26 15:06 | Claude (Claude Code) | Written after the Association's change; Boston read, the others owed. |
