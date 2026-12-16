# Session invitation fields on `CSession` — CRM handoff

Last Updated: 12-16-26 01:00 · Revision 0.1 — see change log at the end.

What topic #140 (session invitations) needs in each chapter's CRM: seven new fields on the session record type, `CSession` (plan `prds/140-session-invitations-plan.md`, task 2 "fields"; rulings SI5 and SI7; "The chosen design", How it works). They hold the state of a session's calendar invitation: whose Google Calendar holds the event, what happened to the invitation, the member's message and the transcript choice. Everything is applied through the API from one plan file; nothing here is done by hand in Entity Manager.

**Additive.** Nothing is removed, renamed or narrowed. No link, no role, no layout. Nothing in the application reads these fields until task 3 (engine), which feature-detects them and has its own switch, `SESSION_INVITATIONS`. Applying the plan ahead of the code changes nothing a member sees.

## 0. Current state

| CRM | State |
|---|---|
| The Business Mentors Association (the test system) | **Not applied.** First, on Doug's go in words. |
| Production (Cleveland) | **Not applied.** Later, on its own go, before the switch goes on there. |
| Boston | **Not applied.** Later, on its own go. |
| Lakeside | **Not applied.** Later, on its own go. |
| crm-test | **Not changed**, by the plan (crm-test is to be shut down). The feature detection keeps it working as today. |

Decided here, and said so:

- **No field is Read-only** (ruling 40). The application writes every one, and a Read-only field drops every API write, administrators and the org-wide API key included.
- **No field is required, and none has a default.** A session made before the fields exist, or saved by the application while the switch is off, reads empty, and empty means "today's behaviour" for every field.
- **`meetingTranscribed` is a choice field (enum), not a checkbox (bool).** The plan asks for "true or false; blank means today's rule". An EspoCRM bool is stored not-null and reads `false` when never set (recorded in `prds/events/CBM_Events_Audience_and_Display_Design.md`, item 5), so it cannot tell "not set" from "No". The enum's three states through the API:
  - **not set:** `null` (every existing session, and any session the application never wrote it on), or `""` if the application ever writes an empty value. The application reads both as not set: today's rule applies, and a generated Google Meet is transcribed.
  - **`"Yes"`:** the member chose *Transcribe this meeting*.
  - **`"No"`:** the member chose *Do not transcribe this meeting*.
  Any other value is refused by the CRM (HTTP 400), like every enum.
- **`invitationStatus` has an empty first option**, the precedent of `CProspect.sideExit` and `COutreachCampaign.platform`. Empty (or `null`) means no invitation state was recorded: the session behaves as at v0.484.2.
- **`calendarOrganizerId` is a text field (varchar 24), not a link to User**, as the plan names it. It holds a User's id. A link would add a relationship and a `calendarOrganizer` field, which the plan does not ask for and the applier would need a link entry for. The name ending in `Id` has a precedent on this same record type: `googleCalendarEventId` (`csession-calendar-field.md`). Because the name is `calendarOrganizerId`, no link named `calendarOrganizer` may ever be added to `CSession`: its id attribute would carry the same name.
- **No layout is carried.** Members never sign in to the CRM; the application's own screens show the state from task 5.

## 1. The fields — `scripts/plans/session-invitations.json`

In Entity Manager vocabulary: **Entity Manager → CSession → Fields → Add Field**, once per row. `CSession` is a custom record type, so each Name is **stored exactly as typed**, with no `c` prefix. The plan applier decides this from the CRM itself: `Applier.stored_field()` returns the name unchanged when `scopes.CSession` reads `isCustom: true`, and adds `c` only on a system record type such as Contact (`scripts/apply_crm_plan.py`, `stored_field` and `_is_custom`).

| Name typed = stored | Type | Label | Length / options |
|---|---|---|---|
| `calendarOrganizerId` | Varchar | Calendar organizer | Max Length 24 |
| `invitationStatus` | Enum | Invitation status | (empty) · Sent · Not invited · Not sent · Not notified |
| `invitationSentAt` | Date-Time | Invitation sent at | — |
| `invitationSentBy` | Varchar | Invitation sent by | Max Length 150 |
| `invitationNote` | Varchar | Invitation note | Max Length 255 |
| `invitationMessage` | Text | Message to invitees | — |
| `meetingTranscribed` | Enum | Meeting transcribed | (empty) · Yes · No |

Every field: Required off, Read-only off, no Default, Audited off. Each carries a tooltip, written in the plan file.

What each holds (the plan, "How it works"):

- `calendarOrganizerId`: the id of the User whose Google Calendar holds the session's event. Every later change or cancel is made as that User's mailbox. Empty on older sessions, which fall back to `assignedUserId`.
- `invitationStatus`: Sent (the invitation or the last update was sent); Not invited ("Save without inviting", remembered, so no later save creates an event); Not sent (the send failed); Not notified (the last change was saved without telling the invitees).
- `invitationSentAt`, `invitationSentBy`: when, and by whom (the member's name), the invitation or last update was sent.
- `invitationNote`: the failure in words.
- `invitationMessage`: the message sent as the event's description.
- `meetingTranscribed`: the transcript choice of ruling SI7, with the three states above.

**Names checked.** None of the seven exists on `CSession` in the repository's own record of the model (searched 12-16-26: `data-model.md`, `core/schema_contract.py`, which lists no `CSession` field, and the sessions code: `SESSION_FIELDS` in `sessions/config.py`, `TRANSCRIPT_FIELD`, `TRANSCRIPT_DOC_URL_FIELD`, `AI_SUMMARY_FIELD`, `CAL_FIELD`). None is on EspoCRM's forbidden field name list or its reserved word list (`Tools/EntityManager/NameUtil.php`, tag 10.1.5, read 12-16-26), and none is a database reserved word. The dry run would show an existing field as "already correct".

**What the applier sends** for each field is one `POST Admin/fieldManager/CSession` whose body is the plan's entry without `entity`: `name`, `type`, `label`, `tooltipText`, plus `maxLength` for the three varchar fields and `options` for the two enum fields. No body carries `readOnly`, `required` or `default` (checked against a fake CRM, section 4). Then one `POST Admin/rebuild`.

## 2. Roles — nothing to change

A new field carries no field-level rule, so it follows the record type's grants: a member who may edit a session may write the seven fields, and the org-wide API key's role reads and writes them as it does every `CSession` field. Section 4, step 3, proves that no role's field rule strips them.

## 3. Apply

Each command is run on Doug's desktop computer (host name doug-System-Product-Name), in a checkout that holds `scripts/plans/session-invitations.json`: `~/Dropbox/Projects/cbm-client-intake` once the coordinator has merged it, or this branch's worktree `~/work/140-session-invitations-fields` before. A command with no fingerprint is a dry run and changes nothing. Each system is its own step, with its own dry run and its own go from Doug in words.

**Step 1 — The Business Mentors Association's CRM** (first). Dated: not yet applied.

Dry run (prints the plan and a fingerprint; on a CRM that has none of the seven fields it lists seven "create field" lines and, checked against a fake CRM, the fingerprint `7b280139f555`):

```
scripts/apply_plan.sh bma scripts/plans/session-invitations.json
```

Apply, after Doug's go, with the fingerprint the dry run printed:

```
scripts/apply_plan.sh bma scripts/plans/session-invitations.json 7b280139f555
```

If the dry run prints another fingerprint, or any line other than the seven "create field CSession.<name>" lines, stop: the CRM is not in the state this handoff describes.

**Step 2 — Production (Cleveland).** Dated: not yet applied. On its own go, after the Association's check (section 4) has passed and before `SESSION_INVITATIONS` goes on there. Production keeps its administrator credential only inside its web container, so the applier runs there, from a release that carries the plan file (the header of `scripts/apply_crm_plan.py`): the dry run `scripts/apply_crm_plan.py scripts/plans/session-invitations.json`, then `... --apply --production --expect <fingerprint>`.

**Step 3 — Boston.** Dated: not yet applied. On its own go: `scripts/apply_plan.sh boston scripts/plans/session-invitations.json`, then the same with the fingerprint.

**Step 4 — Lakeside.** Dated: not yet applied. On its own go: `scripts/apply_plan.sh lakeside scripts/plans/session-invitations.json`, then the same with the fingerprint.

crm-test: not applied. The order and the traps: `prds/chapter-network/crm-update-runbook.md`, § 7.

## 4. Check

Run on each system after its apply. Steps 1 and 2 are read as an administrator; step 3 writes on one test session and puts it back.

1. **The applier's own read-back** prints `verified field CSession.<name>` for all seven and nothing under FAILED. That read-back proves only that each field is present under the exact name. It does **not** compare type, length, options or Read-only, so step 2 is owed.
2. **Metadata.** `GET /Metadata`, key `entityDefs.CSession.fields` (the whole dictionary: a single field's scalar key comes back unquoted, so read the enclosing dictionary and index it). For each of the seven: the type in the table in section 1; `maxLength` 24, 150 and 255 on the three varchar fields; `options` exactly `["", "Sent", "Not invited", "Not sent", "Not notified"]` and `["", "Yes", "No"]`; no `readOnly: true`; no `required: true`. Also confirm no `cCalendarOrganizerId`, `cInvitationStatus` (or any `c`-prefixed twin) exists.
3. **Writes are not stripped.** On one test session, write all seven and read them back, three times: as the org-wide API key, as a real mentor who is not an administrator (Mentor Team; a session of an engagement that mentor owns), and as a real partner manager who is not an administrator (Partner Management Team; a session of a partner that manager manages). Values to write: `calendarOrganizerId` `fieldcheck000000001`; `invitationStatus` `Not sent`; `invitationSentAt` `2026-12-16 12:00:00`; `invitationSentBy` `Field check`; `invitationNote` `Field check`; `invitationMessage` two lines, `Line one` and `Line two`; `meetingTranscribed` `No`.
   - **Passed:** the write answers HTTP 200 and `GET CSession/<id>?select=<the seven>` returns each value as written (the message's line break may come back normalised).
   - **A role's field rule strips a write when** the write answers HTTP 200 but the read-back shows the field unchanged (still empty), or the read-back omits the field altogether (the role may not read it). That is the silent strip of the root `CLAUDE.md`, *Field-level ACL silently strips writes*. Confirm it by reading, as an administrator, that role's `fieldData.CSession` entry for the field.
   - **Not a field rule:** HTTP 403 on the write means the user may not edit that session at all: pick a session they own or manage. HTTP 400 on an enum means the value is not among the options: step 2 failed.
   - **Then put the session back:** write all seven as empty (`null`) and read back empty. A test session left at `Not invited` would refuse a calendar event under task 3.
   - Administrators bypass every rule, so a check made as an administrator proves nothing about members.
4. As the org-wide API key: `GET /CSession?select=id,invitationStatus,meetingTranscribed&maxSize=1` answers HTTP 200.

## 5. The sandbox

The Association's CRM restores on demand (`~/.config/cbm-bma/sandbox.sh restore`). Inferred, not checked: a restore keeps the fields (they live in the CRM's files, and the restore rebuilds from them) but empties their values, because the columns are newer than the training baseline. Empty is the safe value for every field: the session behaves as today. Finish a live check before a restore.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 01:00 | Claude (Claude Code) | Created with task 2 of #140 (fields). Not applied anywhere. |
