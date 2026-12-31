# Last Contact Date — CRM field + auto-update behavior

Last Updated: 12-29-26 13:26 · Revision 1.1 — change log at the end.

Doug's request (2026-07-25): a real, auto-maintained "Last Contact Date" on
records, shown in the grids/detail, and advanced whenever CBM contacts the
record — **an outbound email is sent from the record, or a session is recorded
on it.**

## The CRM fields (already built — verified on crm-test 2026-07-25)

| Entity | Field | Type | Notes |
|--------|-------|------|-------|
| `CEngagement` | **`lastContactDate`** | **datetime** | NEW field for this feature. |
| `CPartnerProfile` | `lastContacted` | date | EXISTING field — reused (no new field). |
| `CSponsorProfile` | `lastContacted` | date | EXISTING field — reused. |

Only `CEngagement.lastContactDate` is new. Partners & funders reuse the
`lastContacted` field they already had (and already show on their grids +
Overview since v0.154.0).

**Prod parity — the one thing to confirm:** `CEngagement.lastContactDate`
(datetime) must exist on the **production** CRM as well as crm-test (the app
selects it in the mentor grid + Referred Clients tab, so a missing field would
break those reads). Doug reported the fields are already created; this note is
the checklist item to re-confirm on prod before/after deploy.

## How the app maintains it (`sessions/`)

- Config: `DomainConfig.last_contact_attr` / `last_contact_type`
  (`sessions/config.py`) — the field name + whether to store a date or a
  datetime per domain (mentor = `lastContactDate`/datetime; partner + funder =
  `lastContacted`/date).
- Engine: `service.touch_last_contact(cfg, client, parent_id, when)` — writes
  the field **advance-only**: it never moves the date backward, and it skips a
  date in the **future** (a scheduled-but-not-yet-held session is not a contact
  yet). Runs as the signed-in user (their ACL applies) and is **best-effort** —
  any failure is logged and swallowed, so it never fails the email/session it
  rode in on.
- Triggers while **Contact date rules** is on (`CONTACT_DATE_RULES`, off by
  default; #164, ruling DR18):
  - **Session created** — the field moves to now, whatever day the session is
    for, when its status is Scheduled or Completed.
  - **Session saved as Completed** — it moves to the day the session was held.
    Any other status moves nothing, and an Ambassador Contact never does
    (`service.session_contact_date`).
  - **Outbound email from the record** — it moves to now after a successful
    send (the Communications tab, a feedback survey, a client's Resources link).
  - **Outbound email read by the mail sync** — an email from the mailbox of the
    record's own mentor, co-mentor or manager, with a contact of the record in
    To or Cc, moves it to the time it was sent (`comms/contact_dates.py`). This
    covers Gmail and the quick-compose windows that send as the member. Mail
    from the shared info@ mailbox does not count.
  - A partner's or funder's date is then the chapter's own day, not the UTC day.
- Triggers while it is off:
  - **Session recorded** — `create_session` and `update_session` call
    `touch_last_contact` with the session's `dateStart` (the meeting date).
    Recording a past/today session advances the date; a future scheduled session
    is skipped; marking a scheduled session Completed later advances it then.
  - **Outbound email** — the record's Communications-tab send
    (`POST /{slug}/api/records/{id}/messages`) advances the field to **now**
    after a successful send. Quick-compose / My Email / info@ replies are not
    tied to one of these records, so they don't touch it.

## Where it shows (all config-driven — no per-field UI code)

- **Referred Clients** tab (partner) — the "Last Contact" column.
- Mentor **Client Management** grid — a "Last Contact" column.
- Engagement **Overview** rail — a "Last contact" fact (renders "—" when empty).
- Partner & funder grids + Overview already show "Last Contacted" (v0.154.0).

The field is **read-only in the app** (excluded from the engagement Details edit
form — `sessions/details._ENTITY_EXCLUDED`) because it is auto-maintained; staff
who need to correct it can do so in the EspoCRM UI.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-29-26 13:26 | Claude (Claude Code, helper 164-reminder-guides) | What counts as contact while *Contact date rules* is on (`CONTACT_DATE_RULES`; #164, ruling DR18). Revision line and change log added. |
| 1.0 | — | — | The page as it stood before this change log. |
