# Kickoff prompt — cancelling an event, phase 1: the action and the email

Last Updated: 12-08-26 12:07 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-08-26.** Once the template editor's phase 1 has left Event Administration (its stop 1 passed), start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 1 of `prds/events/event-cancellation-plan.md` (revision 1.0, approved by Doug 12-08-26). Its stopping points are **stop 0**, before any CRM change, and **stop 1**, at the end; between them, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Run the full test suite after the final rebase. Commit only this session's files. Do not push; Doug pushes.

## Read first

- `prds/events/event-cancellation-plan.md` in full: rulings C1 (A: our own `EventCancelled` email to every Registered and Waitlisted registrant, Zoom's own email off) and C2 (A: no undo), and the eight decisions in § 4.
- `events/CLAUDE.md` in full, above all the confirmation (D3-1, D3-2), hosting methods (`events/hosting.py` is the one rule) and the follow-up ledger.
- `events/zoom_sync.py` (`plan_action`, `_cancel`: today it deletes with `notify_registrants=True`), `events/confirm.py` (the three single-recipient kinds, `TOKEN_NAMES`, the `followUpsSent` ledger written after a successful send), `events/notify.py` (the sends as the shared identity), `events/email_templates.py` (the eight templates and their default wording), `scripts/seed_event_templates.py`, `events/readiness.py` (the template check and its fix button), `events/visibility.py` and `events/service.py` (`registration_open`).
- `prds/email-template-editor-plan.md` decision 3, and whatever the template editor's phase 1 built for the protected names: `EventCancelled` must join that one function.
- The root `CLAUDE.md` conventions: Other actions ▾, every action in a pop-up and never the browser's confirm, buttons never disabled or hidden, `record_action` with `{"from", "to"}`, best-effort side effects never fail the action, `[[name]]` placeholders (EspoCRM 10 erases `{{…}}`), and the CRM build rules (Entity Manager vocabulary, verify by `GET /Metadata`).
- `setup/CLAUDE.md`, and the memory on the setup fixture: the new switch needs its row in `tests/fixtures/setup_payload_before_integrations.json`.

## Stop 0 — the one CRM change

The ledger `CEventRegistration.followUpsSent` needs one more option, `Event Cancelled`. Write it as a CRM handoff at the repository root (`cevent-cancelled-ledger-crm-handoff.md`) and as a plan file beside `scripts/plans/cevent-confirmation.json`, dry run first. Then stop and ask Doug's go before applying it on the Business Mentors Association's CRM (the memory on server changes: an explicit go in words, each change alone). Read it back from `GET /Metadata`. The code feature-detects the option: without it, the email is still sent and the missing ledger entry is reported, never fatal.

## What phase 1 builds

1. **The switch `EVENT_CANCEL`** (off), read per request, on the System Settings page with its fixture row.
2. **`EventCancelled`**: its default wording in `events/email_templates.py` (with `[[firstName]]`, `[[eventName]]`, `[[when]]`, `[[cancelReason]]`, `[[orgName]]`), seeded by `scripts/seed_event_templates.py`, checked by Feature readiness, protected by the template editor, and `cancelReason` added to `TOKEN_NAMES`.
3. **`POST /events/api/events/{id}/cancel`** with an optional reason, as the signed-in member: refused for a past event (decision 3) and for one already cancelled; sets the status to `Cancelled`; deletes the Zoom event through `zoom_sync` with `notify_registrants=False`; sends the cancellation email to every Registered and Waitlisted registrant from the shared identity, each recorded on the ledger after its send and skipped if already there; records the action. The response lists what happened to each part (status, Zoom, emails sent and skipped with reasons).
4. **The pop-up**: *Cancel event* in the event's Other actions ▾, naming the date, the counts Registered and Waitlisted, what will happen, the reason box, and the result afterwards.
5. **Verify decision 4's premise**: every follow-up planner and the waitlist promotion skip a cancelled event; fix any that does not.
6. Tests for each of the above, the full suite passing, a `CHANGELOG.md` entry and a version bump.

Not in phase 1: the guide (phase 2).

## Stop 1

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for the check on the Business Mentors Association's system after he pushes: switch on `EVENT_CANCEL` at System Settings; seed `EventCancelled` with Feature readiness's fix button; signed in as the Marketing Admin training sign-in in a private window, make a future test event with two registrants (name them in the page; read the memories on `.test` addresses first — public forms refuse `bma.test`, and the Sandbox address domain guard refuses a send to it, so no ledger entry is written for such a registrant), cancel it with a reason, and read the result; then check the event is gone from the public page and the portal, and that a second click on Cancel event is refused. Ask Doug at the stop whether one registrant should be an inbox he can read, so one real email and its ledger entry are seen. Wait for his result before closing the phase.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-08-26 12:07 | Doug | Approved as written. |
| 0.1 | 12-08-26 11:57 | Claude (Claude Code) | Drafted from plan revision 1.0, approved by Doug 12-08-26. |
