# Cancelling an event in Event Administration — plan

Last Updated: 12-13-26 17:30 · Revision 1.3 — see change log at the end.

**Status: live 12-13-26.** Phase 1 built (v0.422.0); stops 1 and 2 passed on the Association 12-09-26; the ledger option, the `EventCancelled` template and `EVENT_CANCEL` on at Cleveland's production and Boston 12-13-26 (Doug). Open item `OPEN-ITEMS.md` #110 (6). Doug's rule, 12-08-26: users never sign in to the CRM (scope option A: staff and mentors).

## 1. Purpose

Staff cannot cancel an event in the application. Event Administration's form has no Status field, and its Cancel buttons cancel one registration. Today an event is cancelled by setting `CEvent.status` to `Cancelled` in the CRM, and the application reacts at the event's next save in Event Administration: its Zoom event is deleted (`events/zoom_sync.py` `_cancel`, with Zoom's own email to registrants), the public pages and the portal stop showing it (`events/visibility.py`), and registration closes (`events/service.py`).

What that leaves undone: nothing happens until someone saves the event again; an in-person registrant is told nothing; and a Zoom registrant's only notice is Zoom's own email, although our confirmation is meant to be the only email a registrant gets (ruling D3-2).

## 2. Terms

- **Cancel an event**: set the event's status to `Cancelled` from Event Administration, with everything that follows from it in one action.
- **Registrant**: a person with a `CEventRegistration` on the event, Registered or Waitlisted.
- **Cancellation email**: the email telling a registrant the event will not take place.

## 3. Decisions for Doug

**C1 — How registrants are told. Ruled A by Doug, 12-08-26 11:36: our own cancellation email to every registrant; Zoom's switched off.** The options were:

- **A. Our own cancellation email**, from a new named template `EventCancelled`, sent as the shared info@ identity to every Registered and Waitlisted registrant, whatever the format. Zoom's own cancellation email is switched off (`notify_registrants=False`), so a registrant receives one email, ours (as ruling D3-2 does for the confirmation).
- **B. Zoom's email for online events, nothing else.** In-person and hybrid registrants are told by staff by hand.

Recommended and chosen: **A**. Every registrant is told, in the chapter's own words, once. Its cost: a ninth event template to seed on every chapter's CRM, and one more email the chapter must keep current.

**C2 — Can a cancellation be undone? Ruled A by Doug, 12-08-26 11:37: no; a cancelled event stays cancelled.** The options were:

- **A. No.** A cancelled event stays cancelled. To hold it after all, staff copy it to a new event and registrants sign up again.
- **B. Yes, a *Reinstate* action**: status back to Planned, a new Zoom event with new links, and each registrant asked to register again.

Recommended and chosen: **A**. Reinstating sends a second round of emails and new links to people just told the event is off, which confuses more than it helps. Its cost: a cancellation by mistake means a new event and new registrations.

## 4. Decisions taken in the plan (announced, not asked)

1. **One action, *Cancel event*, in the event's Other actions ▾**, opening a pop-up that names the date, the number Registered and Waitlisted, and what will happen. A box for an optional reason, which the email carries as `[[cancelReason]]` (empty when none is typed).
2. **Everything happens in the one action**, in this order: status set to `Cancelled`; the Zoom event deleted (without Zoom's email, C1); the cancellation emails sent; the action recorded. A failed Zoom delete or a failed email is reported in the result and never undoes the cancellation (best-effort side effects).
3. **A past event cannot be cancelled.** An event whose start has passed is refused with a message; it is marked Held or Not Held instead (existing statuses).
4. **Registrations keep their status.** The event's `Cancelled` status already closes registration, hides the event and stops the reminder sweep (`events/notify.py`, checked 12-08-26); marking every registration *Cancelled* would make them read as the person's own choice. Each email sent is recorded on the registration's `followUpsSent` ledger as `Event Cancelled`, so a retry never sends twice. Phase 1 checks that every follow-up planner skips a cancelled event.
5. **The status still cannot be typed in the event form.** Cancelling is the only way the application sets it.
6. **`EventCancelled` joins the named templates** that the template editor protects (template plan decision 3), and Feature readiness's event template check.
7. **Recorded** with `core/action_log.record_action`, `status` `{"from", "to"}`, the reason and the counts.
8. **A switch, `EVENT_CANCEL`, off by default**, with its row in the System Settings test fixture. Rollback is the switch.

## 5. Phases and stopping points

Built after the template editor's phase 1 has left Event Administration.

1. **Phase 1 — the action and the email.** **Stop 1**: Doug cancels a test event with two registrants on the Business Mentors Association's system, by a runbook.
2. **Phase 2 — the guide**: `event-administration.md` drops "set to Cancelled in the CRM itself" for the new action. **Stop 2**: Doug reads it.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.3 | 12-13-26 17:30 | Claude (Claude Code) | Live at Cleveland's production and Boston 12-13-26: the ledger option, the template and the switch (Doug). |
| 1.2 | 12-09-26 12:29 | Claude (Claude Code) | Stop 1 passed (Doug, 12-09-26); phase 2 written. |
| 1.1 | 12-09-26 00:35 | Claude (Claude Code) | Phase 1 built as v0.422.0. |
| 1.0 | 12-08-26 11:57 | Claude (Claude Code) | Approved by Doug as written. |
| 0.3 | 12-08-26 11:37 | Claude (Claude Code) | C2 ruled A by Doug: no undo. |
| 0.2 | 12-08-26 11:36 | Claude (Claude Code) | C1 ruled A by Doug: our own `EventCancelled` email to every registrant, Zoom's email off. |
| 0.1 | 12-08-26 11:35 | Claude (Claude Code) | First draft, after #110 (6): cancelling an event could only be done in the CRM. C1 and C2 open. |
