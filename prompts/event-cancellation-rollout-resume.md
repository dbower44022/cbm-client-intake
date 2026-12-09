# Resume prompt — cancelling an event, production and Boston

Last Updated: 12-09-26 13:13 · Revision 1.0 — see change log at the end.

Operating mode: DETAIL. For the Sunday 12-13-26 17:00 UTC slot (Doug's choice, 12-09-26).

Cancelling an event (`prds/events/event-cancellation-plan.md`, rulings C1 and C2; `OPEN-ITEMS.md` #110 (6)) is built (v0.422.0), checked on the Business Mentors Association's system (stop 1 passed 12-09-26) and documented (`event-administration.md` 1.6, stop 2 passed). Production runs the code with `EVENT_CANCEL` off; Boston gets it with the 12-13 release.

What to do, each CRM change only with Doug's go in words for that change:

1. **Production**, before any switch: the ledger option, from inside the production web container (`cevent-cancelled-ledger-crm-handoff.md` § Order, step 2; the memory on DigitalOcean console scripting). Dry run first; the fingerprint must be `93b2c0ad7f10`. Read it back.
2. Production's System Settings → Feature readiness → Event hosting card: **Create the missing templates** (creates `EventCancelled`).
3. Production's System Settings: **Cancel an event** On, with Doug's go.
4. **Boston**, after the release is live there (`scripts/promote.py <app-id> --status`): `scripts/apply_plan.sh boston scripts/plans/cevent-cancelled-ledger.json 93b2c0ad7f10` (dry run first), then the template and the switch at Boston's System Settings.
5. Hand Doug one step-by-step runbook page for the parts he clicks (run its script against a stub and count the steps before publishing), and record each step done in the handoff, the plan and #110 (6).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 13:13 | Claude (Claude Code) | Written when Doug chose the Sunday slot for production and Boston. |
