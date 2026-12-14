# Assignment Decline — CRM handoff

Last Updated: 12-14-26 00:29 · Revision 0.2 — see change log at the end.

What "decline an assignment, with a reason" needs in each CRM (Doug's rulings D1 to D9, 12-13-26). One new record type, two fields, three links and two role grants. Everything is applied through the API, from the plan and the roles script; nothing here is done by hand in Entity Manager.

**Additive.** Nothing is removed, renamed or narrowed. Safe ahead of the code and behind it: the application feature-detects the record type (`core/assignment_declines.available`), and on a CRM without it the Decline action is not offered and every screen behaves as before. There is no setting to switch on.

## 0. Current state

| CRM | State |
|---|---|
| The Business Mentors Association (the test system) | **Not applied.** First. |
| crm-test | **Not applied.** Second. |
| Production (Cleveland) | **Not applied.** At a Sunday 17:00 UTC slot, with Doug's go. |
| Boston | **Not applied.** At a Sunday 17:00 UTC slot, with Doug's go. |
| Lakeside | **Not applied.** At a Sunday 17:00 UTC slot, with Doug's go. |

Decided here, and said so:

- **One record per decline, never edited, never deleted.** An engagement can be declined more than once, by different mentors, and every decline is kept.
- **No field is Read-only** (ruling 40): the application writes every one, and a Read-only field drops every API write.
- **The reason and the two record links are required by the application, not the CRM.** The application refuses an empty reason and one longer than 2,000 characters before anything is written.
- **Multiple Assigned Users is off, and a decline carries no assigned user and no team.** Every decline is written under the org-wide API key, after the application has proved that the signed-in mentor is the engagement's assigned mentor and that the engagement is at Pending Acceptance. The Mentor Role therefore needs no create grant, and the CRM has no unassigned-record refusal to make (the `CPartnerAssociation` precedent).
- **The engagement is not changed by the decline beyond its status.** Its mentor and its assigned users stay: an engagement's mentor changes only through Assign and Reassign in Client Administration.
- **Reassign from Assignment Declined returns the engagement to Pending Acceptance** (Doug's ruling D10, 12-14-26), so the new mentor is asked to accept. This needs nothing in the CRM and does not depend on the new record type: it keys on the engagement's status alone, so it also applies to a status set by hand on a CRM without the record type. A reassign from any other status leaves the status as it was.
- **The stream is off** on the new record type. The reason is read in Client Administration, never in a stream.
- **No layout is carried by the plan.** The CRM's default list and detail layouts stand; members never sign in to the CRM.

## 1. The structure — `crm-plans/assignment-decline.json`

**The entity.** In Entity Manager vocabulary: the Name typed is `AssignmentDecline`; the CRM always adds a leading `C`, so the stored name is **`CAssignmentDecline`**. Typing `CAssignmentDecline` would store `CCAssignmentDecline`; the applier refuses a name that looks already prefixed. Type Base. Label singular *Assignment Decline*, plural *Assignment Declines*.

**The fields**, stored exactly as typed, because the entity is custom:

| Field | Type | Label | Holds |
|---|---|---|---|
| `name` | varchar (the entity's own) | Name | "<client> — declined by <mentor> — <date>", for example "Riverside Bakery — declined by Joe Mentor — Dec 13, 2026" |
| `reason` | text | Reason | The mentor's own words, up to 2,000 characters |
| `declinedAt` | datetime | Declined at | When the mentor pressed **Decline the assignment** (UTC) |

**The links.** The applier creates each through `EntityManager/action/createLink`, where `link` is stored on `entity` and `linkForeign` on `entityForeign`; the Create Link dialog's inverted Name boxes are never used.

| Link on `CAssignmentDecline` | Type | Points at | Reverse link, and where it is stored |
|---|---|---|---|
| `engagement` | many-to-one | `CEngagement` | `CEngagement.assignmentDeclines` (custom entity: stored as typed) |
| `mentorProfile` | many-to-one | `CMentorProfile` | `CMentorProfile.assignmentDeclines` (custom entity: stored as typed) |
| `declinedBy` | many-to-one | `User` | `User.cAssignmentDeclines` (`User` is not custom: the CRM adds a `c`; the plan gives it unprefixed) |

`engagement` is the engagement declined. `mentorProfile` is the mentor profile that declined. `declinedBy` is the sign-in that pressed the button.

## 2. The roles — `scripts/migrate_assignment_decline_roles.py`

| Role | Assignment Decline | Why |
|---|---|---|
| **CustomAppAPIRole** | create, read all | Writes every decline; makes every read the application needs. No edit, no delete. |
| **Client Assignment Role** | read all | The people who assign mentors see an engagement's declines in the CRM itself. |
| **Mentor Role** | nothing | The application writes the decline for the mentor; a mentor is not shown a list of their own declines. |
| **Mentor Administration Role** | nothing | A mentor's record does not show declines. |

The script is merge-only: a level already at or above the wanted one is left alone, and nothing is lowered.

## 3. Apply

Each command is run from the build computer (Doug's desktop computer, host name doug-System-Product-Name), in `~/Dropbox/Projects/cbm-client-intake`. Every command without a fingerprint or `--apply` is a dry run and changes nothing.

**The Business Mentors Association's CRM** (first). Dry run, read it, then apply with the fingerprint the dry run prints:

```
scripts/apply_plan.sh bma crm-plans/assignment-decline.json
```

```
scripts/apply_plan.sh bma crm-plans/assignment-decline.json <fingerprint>
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_assignment_decline_roles.py
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_assignment_decline_roles.py --apply
```

**crm-test** (second):

```
scripts/apply_plan.sh test crm-plans/assignment-decline.json
```

```
scripts/apply_plan.sh test crm-plans/assignment-decline.json <fingerprint>
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_assignment_decline_roles.py
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_assignment_decline_roles.py --apply
```

**Production, Boston and Lakeside**: at a Sunday 17:00 UTC slot, with Doug's go for each, after the Association's check has passed. Boston and Lakeside use `scripts/apply_plan.sh boston …` and `scripts/apply_plan.sh lakeside …` with the roles script's `--env ~/.config/cbm-boston/boston.env` and `--env ~/.config/cbm-lakeside/lakeside.env`. Production runs both from inside its deployed web container, as the header of `scripts/apply_crm_plan.py` describes. The order to follow is `prds/chapter-network/crm-update-runbook.md`.

## 4. Check

1. `GET /Metadata`, key `scopes.CAssignmentDecline`: the entity is there. Key `scopes.CCAssignmentDecline`: an empty answer (no double prefix).
2. `GET /Metadata`, key `entityDefs.CAssignmentDecline.fields`: `reason` and `declinedAt` are listed, and neither carries `readOnly`.
3. `GET /Metadata`, key `entityDefs.CAssignmentDecline.links`: `engagement` (entity `CEngagement`), `mentorProfile` (entity `CMentorProfile`) and `declinedBy` (entity `User`), each `belongsTo`.
4. `GET /Metadata`, keys `entityDefs.CEngagement.links`, `entityDefs.CMentorProfile.links` and `entityDefs.User.links`: `assignmentDeclines`, `assignmentDeclines` and `cAssignmentDeclines`, each `hasMany` pointing at `CAssignmentDecline`. The applier's own read-back checks the same and fails on a link built the wrong way round.
5. As the org-wide API key: `GET /CAssignmentDecline?maxSize=1` answers HTTP 200.
6. As a real non-admin mentor (Joe Mentor on the Association), in Client Management: a client at Pending Acceptance shows **Accept** and **Decline**; Decline with a reason removes the client from the list.
7. As a real non-admin member of the Client Administration Team: the engagement's pop-up lists the decline with its reason, and Available Mentors opened from that engagement marks the mentor "Declined" with the date.
8. As the same member: reassign that engagement to another mentor. Its status reads Pending Acceptance, the earlier decline is still listed, and the new mentor's Client Management list shows the client with **Accept** and **Decline**.

## 5. The sandbox

`CAssignmentDecline` is a new table. crm-test's nightly restore truncates any table newer than its baseline, and the same restore returns every engagement to its baseline status, so a test decline and its engagement go back together: nothing is left pointing at nothing. **No seeder is needed for the feature to work.** A seeder is needed only if training wants a client that is already declined each morning; that would be one stage in `scripts/sandbox/` and a re-captured baseline (`SANDBOX-RESET.md`). The Association's CRM restores on demand, with the same effect.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-14-26 00:29 | Claude (Claude Code) | Ruling D10: Reassign from Assignment Declined returns the engagement to Pending Acceptance; check step 8. Not applied anywhere. |
| 0.1 | 12-13-26 23:55 | Claude (Claude Code) | Created with the decline build. Not applied anywhere. |
