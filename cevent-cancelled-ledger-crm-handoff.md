# CRM handoff — the Event Cancelled ledger value (cancelling an event)

Last Updated: 12-09-26 00:26 · Revision 1.0 — change log at the end.

**What changes:** one more option on an existing multiple-choice field. Cancelling an event in Event Administration (`prds/events/event-cancellation-plan.md`, ruling C1, Doug 12-08-26) emails every Registered and Waitlisted registrant, and records each email on the registration's `followUpsSent` ledger after it is sent, so a retry never sends twice. Tracked as `OPEN-ITEMS.md` #110 (6).

**Applied by the plan file, never by hand:** `scripts/plans/cevent-cancelled-ledger.json`, plan fingerprint `93b2c0ad7f10`.

| Entity | Stored field name | Type | Option added |
|---|---|---|---|
| `CEventRegistration` | `followUpsSent` | multiEnum | `Event Cancelled` |

Existing options are untouched. No back-fill: no event has been cancelled through the application yet.

## Roles — nothing to change

The field already carries the ledger's other values, and the roles that write it (the shared sends run under the org-wide API key) need no new grant. Not Read-only (ruling 40): the application writes it.

## Layout — nothing to change

Event Administration shows the ledger in the Registrants tab's Emails column.

## Order

1. **The Business Mentors Association** — **done 12-09-26 00:48** with Doug's go ("both"), verified against the CRM's metadata:
   `scripts/apply_plan.sh bma scripts/plans/cevent-cancelled-ledger.json 93b2c0ad7f10`.
2. **Production** — **done 12-13-26 17:02** with Doug's go ("approved"), dry run first (fingerprint `93b2c0ad7f10`), applied and verified from the web container:
   `scripts/apply_crm_plan.py scripts/plans/cevent-cancelled-ledger.json --apply --production --expect 93b2c0ad7f10`.
3. **Boston** — **done 12-13-26 17:03** with Doug's go, after release v0.461.0 went live there; a second dry run found nothing to do:
   `scripts/apply_plan.sh boston scripts/plans/cevent-cancelled-ledger.json 93b2c0ad7f10`.

crm-test is not upgraded or extended (Doug, 12-06-26: it is to be shut down).

The application feature-detects the option: until a CRM has it, the cancellation emails are still sent and the missing ledger entry is reported in the action's result, never fatal.

## Proof it landed

- The applier reads the options back (it prints `verified`).
- `GET Metadata?key=entityDefs.CEventRegistration.fields.followUpsSent` lists `Event Cancelled`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 00:26 | Claude (Claude Code) | Written for phase 1 of the event cancellation build; dry run on the Association 12-09-26, fingerprint `93b2c0ad7f10`. |
