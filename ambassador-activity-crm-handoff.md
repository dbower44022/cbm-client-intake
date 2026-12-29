# Ambassador Activity — CRM handoff

Last Updated: 12-24-26 11:07 · Revision 0.3

What the Ambassador Program needs in each CRM
(`prds/Ambassador Program/ambassador-program-prd.md` § 7). Everything is
applied through the API, from the plan and the roles script; nothing here is
done by hand in Entity Manager. Order: the Business Mentors Association's CRM
first (the test system), then crm-test, then production at the Sunday 17:00
UTC slot from inside the deployed web container, then Boston and Lakeside.
Until a CRM has the record type, the application keeps the program dark there
by itself, even with the switch on.

## Before you start

- The Association's baseline re-capture (`OPEN-ITEMS.md` #87) is done first.
- An Admin-type login for the CRM, in `.env` or the container's
  `ESPO_PROVISION_*` settings.

## 1. The structure — `crm-plans/ambassador.json`

Creates:

1. **Ambassador Activity** (`CAmbassadorActivity`), with Multiple Assigned
   Users and Collaborators on, and the 25 fields the plan lists. No field is
   Read-only: the application writes every one (ruling 40).
2. Its three links: **Ambassador** (to the mentor profile), **Contact** and
   **Company**.
3. **Referred by** on Contact (stored `cReferredBy`), CEngagement,
   CPartnerProfile and CSponsorProfile, each pointing at the mentor profile.
4. Two option values: `CSession.sessionType` **Ambassador Contact** and
   `CProspect.leadSource` **Ambassador referral**.

Dry run, read it, then apply with the fingerprint it prints:

```
PYTHONPATH=. uv run python scripts/apply_crm_plan.py crm-plans/ambassador.json
```

```
PYTHONPATH=. uv run python scripts/apply_crm_plan.py crm-plans/ambassador.json --apply --expect <fingerprint>
```

The script reads every link back and confirms which side it is stored on.

## 2. The roles — `scripts/migrate_ambassador_roles.py`

- **CustomAppAPIRole**: Ambassador Activity create, read all, edit all;
  CSession create, read all, edit all.
- **Mentor Role**: Ambassador Activity read own, edit own. Field rules: the
  mentor edits only the date, the activity and the note, and cannot read
  what the delivery found (`routedTo`, `matchStatus`, `corrections`, the
  review fields).
- **Marketing Admin Role**: Ambassador Activity read all, edit all.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_ambassador_roles.py
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_ambassador_roles.py --apply
```

## 3. Check

1. `GET /Metadata`: `entityDefs.CAmbassadorActivity.fields` lists the 25
   fields; `entityDefs.Contact.links.cReferredBy` exists.
2. As a real non-admin mentor, log an activity on `/ambassador/`: it appears
   in My activity, and the CRM shows it to that mentor and to no other.
3. As a Marketing Admin Team member, open `/ambassador/review/`.

## 4. The sandbox

`CAmbassadorActivity` is a new table: crm-test's nightly restore truncates it
until the baseline is re-captured with it present (see `SANDBOX-RESET.md`).
The application's own `ambassador_report` table is reset with the sandbox's
other training data.

## 5. Added 12-13-26 — social media platforms and the ZIP code

Doug's rulings AP1 to AP8 of 12-13-26. Three fields are added to
**Ambassador Activity** (`CAmbassadorActivity`). Nothing else changes: no
link, no layout, no option on another field. On a CRM without them the
activity page is exactly as before; each appears on the page by itself once
the CRM has it. **Authored, not applied on any CRM yet.**

Doug's reason for the ZIP code: "A lot of our analytics and funding are
driven by geography."

### What is added, in Entity Manager's words

Entity Manager → **Ambassador Activity** → Fields. The entity is custom, so
each Name is stored exactly as typed, with no prefix.

1. **Name** `socialPlatforms` · **Type** Multi-Enum · **Label** Social media
   platforms · **Read-only** unticked · **Required** unticked. **Options**, in
   this order and these spellings:
   1. Facebook
   2. LinkedIn
   3. Instagram
   4. TikTok
   5. YouTube
   6. Other
2. **Name** `socialPlatformOther` · **Type** Varchar · **Label** Other
   platform · **Max Length** 100 · **Read-only** unticked · **Required**
   unticked.
3. **Name** `zipCode` · **Type** Varchar · **Label** ZIP code · **Max
   Length** 10 · **Read-only** unticked · **Required** unticked.

**Never tick Read-only on any of the three**: a Read-only field drops every
API write for every user and the application's key, with an HTTP 200
(ruling 40). The application writes all three.

The page shows the CRM's own options for `socialPlatforms`. An option added
or renamed in Entity Manager appears on the page within a minute, with no
release. The option **Other** is the one that opens the *Which one?* box:
keep that spelling.

### The role grants

No role needs a new grant. What must stay true:

- **Mentor Role**: Ambassador Activity read own, edit own (already granted),
  and **no field-level rule** on `socialPlatforms`, `socialPlatformOther` or
  `zipCode`. A member corrects their own report as themselves; a field rule
  of *edit no* on one of these would drop the correction with an HTTP 200.
  The application reads these fields back after a correction and tells the
  member when the CRM did not keep one.
- **CustomAppAPIRole** (the application's key): Ambassador Activity create,
  read all, edit all (already granted) and no field-level rule on the three
  fields. It also needs **Contact** edit and **Company** (Account) edit to
  put a ZIP code in an empty postal code, grants the public forms already
  rely on. Inferred from the forms' behaviour, not read from a CRM for this
  change. A refused write is logged and noted on the activity's *Recorded
  on* field; it never fails the report.
- **Marketing Admin Role**: nothing new; the review page reads under the key.

`scripts/migrate_ambassador_roles.py` names the three fields in
`MENTOR_EDITABLE`. It writes no rule for them, reports a field rule that
forbids one as a failure, and notes a field the CRM does not have yet.

### Applying it

The plan is idempotent: on a CRM that holds the first build, the dry run
lists exactly three `create field` lines and skips everything else. Dry run
first, read it, then apply with the fingerprint it prints.

The Business Mentors Association's CRM (the test system), from the
repository's folder on this computer:

```
scripts/apply_plan.sh bma crm-plans/ambassador.json
```

```
scripts/apply_plan.sh bma crm-plans/ambassador.json <fingerprint>
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_ambassador_roles.py
```

crm-test:

```
scripts/apply_plan.sh test crm-plans/ambassador.json
```

```
scripts/apply_plan.sh test crm-plans/ambassador.json <fingerprint>
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_ambassador_roles.py
```

The roles script is run as a dry run only: it has nothing to add for these
fields, and a `FAILED` line naming one of them means a field rule must be
lifted by hand in the role.

### Check

1. `GET /Metadata?key=entityDefs.CAmbassadorActivity.fields` (read the whole
   `fields` object; a single scalar key does not come back as JSON):
   - `socialPlatforms` has `"type": "multiEnum"`, `options` holding the six
     values in the order above, and no `"readOnly": true`.
   - `socialPlatformOther` has `"type": "varchar"`, `"maxLength": 100`.
   - `zipCode` has `"type": "varchar"`, `"maxLength": 10`.
2. As a real non-admin mentor on `/ambassador/`: choosing the post activity
   shows the six tick boxes; any other activity shows the **Zipcode** box
   beside **Phone** (the page's own name for it; the CRM field keeps the
   label *ZIP code*).
   Save one of each, then **Correct** each in *My activity* and confirm the
   changed platforms and ZIP code are still there after a reload.
3. As a Marketing Admin Team member on `/ambassador/review/`: a report with
   a follow-up shows its platforms or its ZIP code in the list and the detail.

### The sandbox

A restore of a training system puts back data captured before these
columns existed; reports made after the capture are lost as usual, and the
fields themselves remain (Entity Manager's work is kept in files).

## 6. Added 12-24-26 — an event and a success story

Topic 172 item 3; Doug chose option B on 12-24-26. Five fields are added to
**Ambassador Activity** (`CAmbassadorActivity`). Nothing else changes: no
link, no layout, no role, no option of another field. On a CRM without a
field its question is not asked, and the note asks for the event or the
story; each question appears by itself, within about a minute, once the CRM
has its field. **Authored, not applied on any CRM yet.**

### What is added, in Entity Manager's words

Entity Manager → **Ambassador Activity** → Fields. The entity is custom, so
each Name is stored exactly as typed. For every one: **Read-only** unticked,
**Required** unticked. A Read-only field drops every API write with an HTTP
200 (ruling 40), and the application writes all five.

1. **Name** `eventName` · **Type** Varchar · **Label** Event name · **Max
   Length** 255.
2. **Name** `eventHost` · **Type** Varchar · **Label** Event held by · **Max
   Length** 255.
3. **Name** `peopleReached` · **Type** Integer · **Label** People spoken to ·
   **Min** 0 · **Max** 100000.
4. **Name** `storyText` · **Type** Text · **Label** Success story · **Max
   Length** 4000.
5. **Name** `storyConsent` · **Type** Enum · **Label** Agreed to share ·
   **Options**, in this order: (empty), Yes, No, Not asked · **Default**
   empty. Keep the spelling **Yes**: only that value is read as an agreement.

### The role grants

No role needs a new grant. The **Mentor Role** and **CustomAppAPIRole** must
carry no field-level rule on the five fields, for the reason section 5 gives.
`scripts/migrate_ambassador_roles.py` names them in `MENTOR_EDITABLE`; run it
as a dry run after the apply, and a `FAILED` line naming one of them means a
field rule must be lifted by hand in the role.

### Applying it

The plan needs section 1's record type. On a CRM without the fields the dry
run lists exactly five `create field` lines; after an apply a second run lists
none.

The Business Mentors Association's CRM, from the repository's folder:

```
scripts/apply_plan.sh bma crm-plans/ambassador-forms.json
```

```
scripts/apply_plan.sh bma crm-plans/ambassador-forms.json <fingerprint>
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_ambassador_roles.py
```

Boston and Lakeside use `scripts/apply_plan.sh boston …` and
`scripts/apply_plan.sh lakeside …` in the same two steps. Production keeps its
administrator sign-in only inside its web container: run
`scripts/apply_crm_plan.py crm-plans/ambassador-forms.json` there, as the top
of that script describes, after the plan is deployed.

### Undoing it

`scripts/remove_ambassador_form_fields.py` removes exactly these five fields.
It is a dry run unless `--apply`, and it refuses while any report holds an
answer in one of them (`--with-answers` removes them anyway). The application
needs no change: it goes back to asking in the note.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/remove_ambassador_form_fields.py
```

### Check

1. `GET /Metadata?key=entityDefs.CAmbassadorActivity.fields` lists the five
   with the types above and no `"readOnly": true`.
2. As a real non-admin mentor on `/ambassador/`: *I represented … at an event*
   asks for the event, and for a person only after **Yes**; *I identified a
   success story* asks what happened and whether they agreed. Save one of
   each, **Correct** each in *My activity*, reload, and the changes are there.
3. As a Marketing Admin Team member on `/ambassador/review/`: the story is
   there as *Success story* and says whether it may be shared; **Mark as
   seen** takes it off the list.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-24-26 11:07 | Claude (Claude Code, helper 172-ambassador-forms) | New section 6: five fields for an event report and a success story (topic 172 item 3, Doug's option B, 12-24-26), with an undo. Authored, not applied. |
| 0.2 | 12-13-26 23:05 | Claude (Claude Code) | New section 5: three fields on Ambassador Activity for the social media platforms of a post report and the ZIP code of every other report (Doug's rulings AP1 to AP8, 12-13-26). Authored, not applied. |
| 0.1 | 11-21-26 03:01 | Claude (Claude Code) | Created with the Ambassador Program build (v0.360.0). |
