# CRM handoff — the date a person accepted the terms

Last Updated: 01-01-27 12:40 · Revision 0.1 — see the change log at the end.

**What this changes.** The Contact and the User each gain one date, *Terms accepted on*. Topic #177, task 1 (`prds/177-terms-at-first-sign-in-plan.md`, ruling TS4, decision D1). The registration forms fill the Contact's date; the terms page fills both. Until the application's task 2 is deployed nothing reads or writes either.

**Additive.** Two fields. Nothing is removed, renamed or re-typed, and no record, role, layout or link changes.

## 0. Current state

| System | State |
|---|---|
| The Association (the test system) | **Not applied.** First, on Doug's go. |
| Production (Cleveland) | **Not applied.** On its own go. |
| Each other chapter | **Not applied.** With its chapter release, on its own go. |
| crm-test | Not planned: it is to be shut down. |

## 1. What is added

The plan is `crm-plans/terms-accepted.json`. Contact and User belong to the CRM itself, so the CRM puts a `c` in front of the name typed.

**Entity Manager → Contact → Fields → Add Field**, and the same under **Entity Manager → User**:

- Type: Date
- Name: `termsAcceptedOn`, stored as **`cTermsAcceptedOn`**
- Label: Terms accepted on
- Default: none. Every present person starts empty.
- Required: **no**. A required date would refuse every save of a person who has none.
- Read-only: **no**. The application writes both, and a Read-only field drops every write through the API with HTTP 200 (ruling 40). The application checks this and leaves the terms page off where either field is Read-only.

Why two: every sign-in is a User, but an administrator may have no member profile and so no Contact. The Contact's date is the person's own record, and is the one the registration forms can fill.

## 2. Apply it

The fingerprint of the two additions, on a CRM that has neither, is **`00c29ef66489`**. Any other fingerprint means that CRM is not in the state above: stop and apply nothing.

Each system is its own step, with its own dry run and its own go from Doug. The plan must be merged to `main` first. Open a terminal on Doug's desktop computer (host name doug-System-Product-Name).

```
cd ~/Dropbox/Projects/cbm-client-intake
```

**The Association.** Dry run, then apply:

```
scripts/apply_plan.sh bma crm-plans/terms-accepted.json
```

```
scripts/apply_plan.sh bma crm-plans/terms-accepted.json 00c29ef66489
```

**Boston.** Dry run, then apply:

```
scripts/apply_plan.sh boston crm-plans/terms-accepted.json
```

```
scripts/apply_plan.sh boston crm-plans/terms-accepted.json 00c29ef66489
```

**Lakeside.** Dry run, then apply:

```
scripts/apply_plan.sh lakeside crm-plans/terms-accepted.json
```

```
scripts/apply_plan.sh lakeside crm-plans/terms-accepted.json 00c29ef66489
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
.venv/bin/python scripts/apply_crm_plan.py crm-plans/terms-accepted.json
```

Apply, after Doug's go:

```
.venv/bin/python scripts/apply_crm_plan.py crm-plans/terms-accepted.json \
  --apply --production --expect 00c29ef66489
```

**To undo.** Leave both fields and turn the terms page off in System Settings. Deleting either would hide the dates stored in it.

## 3. Roles

No grant changes. A new field follows its record type's grants unless a role has a field rule that names it; do not add one for either date. The User's date is written by the provisioning administrator, because a member may not edit their own sign-in record. The Contact's date is written under the application's own key.

## 4. Check

1. The applier prints `verified field` for both and nothing under FAILED, and a second dry run plans nothing.
2. `GET /Metadata`, key `entityDefs.Contact.fields` and then `entityDefs.User.fields`, each read as the whole list: `cTermsAcceptedOn` has `"type": "date"` and no `readOnly` or `required`.
3. The application's key reads `cTermsAcceptedOn` on one Contact and on one User.
4. The provisioning administrator writes the User's date on a test sign-in, reads it back, then writes `null`.
5. A real member of the Mentor Administration Team who is not an administrator reads the Contact's date. An administrator bypasses every rule, so a check made as one proves nothing.

## 5. The Association's nightly reset

The fields survive the night, because they live in the CRM's files. The dates in them do not, until a new baseline holds them: a column newer than the baseline is empty every morning. That is task 5 of the plan.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 01-01-27 12:40 | Claude (Claude Code, helper 177-terms-at-first-sign-in) | Created with task 1 of #177. Applied nowhere. |
