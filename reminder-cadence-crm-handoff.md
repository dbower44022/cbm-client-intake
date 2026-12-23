# CRM handoff — cadence choices for clients, partners and funders

Last Updated: 12-23-26 00:02 · Revision 0.1 — see the change log at the end.

**What this changes.** The Meeting Cadence list on an engagement and the Partner Contact Cadence list on a partner gain choices, and the funder record gains a cadence field, Funder Contact Cadence, for the first time. Topic #164, task 2 (`prds/164-dismiss-reminders-plan.md`, rulings DR2, DR17 and DR22). Later tasks work out the contact reminders from these values.

**Additive.** Nothing is removed, renamed or re-typed. Every present choice stays, spelled as it is stored, so no record changes. No link, no role and no layout changes. No screen needs a deployment: the client and partner screens read their choices live, so the new choices appear there within about a minute of the apply. The funder field is shown nowhere until task 5 places it.

---

## 0. Current state — read this first

| System | State | Evidence |
|---|---|---|
| The Association (the test system) | **Not applied.** Dry run clean 12-23-26: three changes, fingerprint `7d90965d21f3`. First, on Doug's go. | Read live 12-22-26 as an administrator (section 1). |
| Production (Cleveland) | **Not applied. Not read live.** On its own go. | The repository records only that a partner there once held "As-Needed" (`OPEN-ITEMS.md`). |
| Boston | **Not applied. Not read.** On its own go. | |
| Lakeside | **Not applied. Not read.** On its own go. | |
| crm-test | Not planned (it is to be shut down). Its two lists were the same as the Association's on 06-26-26. | `ClevelandBusinessMentors/programs/audit-20260626-032050`, taken from crm-test. |

Cleveland's lists are expected to be the same as the Association's. That is inferred from crm-test, not read.

## 1. What is added

The plan is `crm-plans/reminder-cadence.json`. All three record types are custom, so each field name is stored exactly as typed, with no `c` prefix.

A new choice is left out where a present choice already means the same. The present words stay.

**Entity Manager → CEngagement → Fields → meetingCadence → Options**

| Choice, in list order | |
|---|---|
| Weekly | present |
| Bi-Weekly | present; stands for Every 2 weeks |
| Monthly | present |
| Every 2 months | **added** |
| Every 3 months | **added** |
| Every 6 months | **added** |
| Yearly | **added** |
| As Needed | present; stands for As needed |

Stored on the Association, 18 engagements: 1 Monthly, 17 empty.

**Entity Manager → CPartnerProfile → Fields → partnerContactCadence → Options**

| Choice, in list order | |
|---|---|
| Weekly | **added** |
| Every 2 weeks | **added** |
| Monthly | present |
| Every 2 months | **added** |
| Quarterly | present; stands for Every 3 months |
| Semi-Annually | present; stands for Every 6 months |
| Annually | present; stands for Yearly |
| As-Needed | present; stands for As needed |

Stored on the Association, 8 partners: 1 Quarterly, 7 empty.

**Entity Manager → CSponsorProfile → Fields → Add Field**

- Type: Enum
- Name: `funderContactCadence`
- Label: Funder Contact Cadence
- Options: (empty) · Weekly · Every 2 weeks · Monthly · Every 2 months · Every 3 months · Every 6 months · Yearly · As needed
- Default: none. Every present funder starts empty.
- Required: no
- Read-only: **no**. The application writes this field, and a Read-only field drops every write through the API with HTTP 200 (ruling 40).
- Audited: no
- Tooltip: How often the funder manager and the funder have agreed to be in contact. Empty means nothing is agreed. As needed means there is no fixed interval.

**The words differ between the lists.** A mentor picks Bi-Weekly where a funder manager picks Every 2 weeks. Changing the CRM's translated option labels would not help: the application shows the stored value. Code that reads a cadence must know every spelling:

| Interval | Stored values |
|---|---|
| 7 days | Weekly |
| 14 days | Every 2 weeks, Bi-Weekly |
| 30 days | Monthly |
| 61 days | Every 2 months |
| 91 days | Every 3 months, Quarterly |
| 182 days | Every 6 months, Semi-Annually |
| 365 days | Yearly, Annually |
| none | As needed, As Needed, As-Needed, empty |

## 2. Apply it

**The trap.** The plan writes the two present lists whole, because the applier's other way of adding a choice can only put it at the end, after As Needed. So a choice that a CRM holds and the plan does not name **would be removed there**. The dry run prints the old list and the new list, and the fingerprint covers both. **The fingerprint must be `7d90965d21f3` on every system.** Any other fingerprint means that CRM is not in the state section 1 describes: stop, apply nothing, and extend the plan.

Each system is its own step, with its own dry run and its own go from Doug. Open a terminal on Doug's desktop computer (host name doug-System-Product-Name). The plan must be merged to `main` first.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

**The Association.** Dry run, then apply:

```
scripts/apply_plan.sh bma crm-plans/reminder-cadence.json
```

```
scripts/apply_plan.sh bma crm-plans/reminder-cadence.json 7d90965d21f3
```

**Boston.** Dry run, then apply:

```
scripts/apply_plan.sh boston crm-plans/reminder-cadence.json
```

```
scripts/apply_plan.sh boston crm-plans/reminder-cadence.json 7d90965d21f3
```

**Lakeside.** Dry run, then apply:

```
scripts/apply_plan.sh lakeside crm-plans/reminder-cadence.json
```

```
scripts/apply_plan.sh lakeside crm-plans/reminder-cadence.json 7d90965d21f3
```

**Production (Cleveland).** Its administrator sign-in exists only inside its web container, so the plan must be pushed and deployed first. Open the container's console:

```
doctl apps console aa1ddf69-f359-4b53-91ba-035cbed7bd53 web
```

In that console, one line at a time:

```
cd /app
```

```
export PYTHONPATH=/app ESPO_ADMIN_BASE="$ESPO_BASE_URL"
```

```
export ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME"
```

```
export ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD"
```

Dry run, which changes nothing:

```
.venv/bin/python scripts/apply_crm_plan.py crm-plans/reminder-cadence.json
```

Apply, after Doug's go. The backslash keeps each line short:

```
.venv/bin/python scripts/apply_crm_plan.py crm-plans/reminder-cadence.json \
  --apply --production --expect 7d90965d21f3
```

**To undo.** Nothing needs undoing for the application's sake. To withdraw a choice, first check that no record holds it, then remove it in Entity Manager. Deleting the funder field would hide any value stored in it, so leave the field and take it off the screens instead.

## 3. Roles — nothing to change

A new field follows its record type's grants unless a role has a field rule that names it. No role has one on these three record types: read live on the Association 12-22-26, and the same in Cleveland's captured roles of 08-31-26 (`prds/chapter-network/roles-standard/prod-capture-2026-08-31.json`).

Who can save each field, by the grants read on the Association:

- **Meeting Cadence** — Mentor Role, on the mentor's own engagements (edit own); Client Assignment Role (edit all).
- **Partner Contact Cadence** — Partner Manager Role (edit all); Partner Manager Own Role (edit own).
- **Funder Contact Cadence** — Sponsor Manager Role (edit **team**); Sponsor Manager Own Role (edit own).

**Edit at team** means the funder must carry the Sponsor Management Team. The nightly reconciliation puts it there. A funder without it answers HTTP 403, which is a refused save, not a dropped field.

Do not add a field rule for any of the three. A field rule on one role drops the write of everyone who also holds that role, with HTTP 200 and nothing stored.

## 4. Check

1. The applier prints `verified field` for all three and nothing under FAILED.
2. A second dry run plans nothing: all three stand under ALREADY CORRECT.
3. `GET /Metadata`, key `entityDefs.CSponsorProfile.fields`, read as the whole list and indexed: `funderContactCadence` has `"type": "enum"`, the nine options above, and no `readOnly`. The applier reads back only that this field is present, so this check is owed.
4. As a real mentor who is not an administrator, in Client Management, on a client's Details tab: Meeting cadence offers the eight choices in the order above. Save **Every 6 months**, reload, and it is still there. Then choose **(none)**, save and reload: it is empty.
5. As a real partner manager who is not an administrator, in Partner Management, on a partner's Details tab: the same with Contact cadence and **Every 2 months**.
6. The funder field has no screen until task 5. Until then, prove it through the API as a real funder manager who is not an administrator: write **Every 3 months** to `funderContactCadence` on a funder they manage, read it back, then write `null`. HTTP 200 with the value still empty is a field rule at work.

Administrators bypass every rule, so a check made as one proves nothing about members.

## 5. The Association's nightly reset

**The change itself survives the night.** Fields and their choices live in the CRM's files, which the reset does not touch, and the reset rebuilds from them. No new clean copy is needed to keep them.

**The funder values do not survive.** The reset makes each record table again from the clean copy, so a column newer than the copy is empty every morning (`scripts/sandbox/reset_crm_sandbox.py`, "A column the CRM gains later"). Cadences set on clients and partners during the day return to the copy's values: Monthly on one engagement, Quarterly on one partner. Finish a live check the same day, or hold the reset.

**What the next clean copy must take in**, if the training data is to show a funder's cadence and its reminder (task 5):

- `scripts/sandbox/deepen_showcase_records.py`, `fill_partner_and_funder`: `funderContactCadence` on the showcase funder, through `d.pick`, which writes nothing on a CRM without the field.
- If wanted for training, one client with a long cadence such as Every 6 months.
- `training/demo-records.md` and `training/association-training-guide.md` the same day.

That is a capture of its own, on Doug's go. It is not part of this change.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-23-26 00:02 | Claude (Claude Code, helper 164-cadence-fields) | Created with task 2 of #164. Dry run on the Association only; not applied anywhere. |
