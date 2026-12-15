# Contact Detail — CRM handoff

Last Updated: 12-15-26 00:47 · Revision 0.1 — see change log at the end.

What topic #136 (several emails, phones, companies and postal addresses per contact) needs in each chapter's CRM: one new record type, nine fields, five links and one role grant (ruling CD6; plan `prds/136-contact-details-plan.md`, task 2). Everything is applied through the API, from the plan and the roles script; nothing here is done by hand in Entity Manager.

**Additive.** Nothing is removed, renamed or narrowed. Nothing in the application reads the record type until task 3 (the engine), which feature-detects it and has its own switch, so the change is safe ahead of the code.

## 0. Current state

| CRM | State |
|---|---|
| The Business Mentors Association (the test system) | **Not applied.** First, with Doug's go. |
| Production (Cleveland) | **Not applied.** Task 9, with Doug's go. |
| Boston, Lakeside, Finger Lakes | **Not applied.** Task 9, with Doug's go for each. |
| crm-test | **Not given the record type** (the plan, "Deliberately left out": crm-test is to be shut down). The engine's feature detection keeps it working as today. |

Decided here, and said so:

- **One record per dated fact about a contact**: one email, one phone, one postal address, one company, or one place on a partner, funder or client engagement. An entry that stops being used is ended (End date set), never deleted (ruling CD3).
- **No field is Read-only** (ruling 40): the application writes every one, and a Read-only field drops every API write.
- **The record an entry belongs to is three links, not one.** The plan names one "Record" field pointing at a partner, a funder or a client engagement. The plan applier creates no parent (several-record-type) link, and its read-back needs one foreign entity per link, so the record is three many-to-one links: `partnerProfile`, `sponsorProfile`, `engagement`. At most one of them is set, on an entry of kind *Record contact*. This is the `CPartnerAssociation` precedent, and it lets the application filter by each with a plain `equals`.
- **No field is required by the CRM except Kind.** Which fields an entry fills depends on its kind; the application checks that, not the CRM.
- **The record type's own Name and Description stay unused** by the plan. The engine may write a readable Name, such as "Email — claire.dorsett@case.edu"; that is task 3's decision.
- **Multiple Assigned Users is off, and an entry carries no assigned user and no team.** Every entry is read and written under the org-wide API key, after the member's own read or write of the Contact has passed (the plan, "Access").
- **The stream is off.** History is shown by the application's History tab.
- **No layout is carried by the plan.** The CRM's default list and detail layouts stand; members never sign in to the CRM.

## 1. The structure — `scripts/plans/contact-detail.json`

**The entity.** In Entity Manager vocabulary: the Name typed is `ContactDetail`; the CRM always adds a leading `C`, so the stored name is **`CContactDetail`**. Typing `CContactDetail` would store `CCContactDetail`; the applier refuses a name that looks already prefixed, and its read-back fails if `CCContactDetail` exists. Type Base. Label singular *Contact Detail*, plural *Contact Details*.

**The fields**, stored exactly as typed, because the entity is custom:

| Field | Type | Label | Holds |
|---|---|---|---|
| `kind` | enum, required | Kind | Email, Phone, Postal address, Company, Record contact. Default Email |
| `value` | varchar 255 | Value | An email in lower case, or a phone number in international form. A field of type email or phone cannot be created on a custom record type (live fact 7) |
| `postalAddress` | address | Postal address | A postal address. Stored as `postalAddressStreet`, `postalAddressCity`, `postalAddressState`, `postalAddressPostalCode`, `postalAddressCountry` |
| `title` | varchar 100 | Title | For kind Company: the person's job title there (100, as the CRM's own contact-and-company `role` column) |
| `label` | varchar 50 | Label | A reminder for people, such as Work or Boston chapter (ruling CD1) |
| `isPrimary` | bool, default false | Primary | The one current entry of its kind the application writes to |
| `startDate` | date | Start date | Empty means not known |
| `endDate` | date | End date | Empty means current |
| `note` | text | Note | Free text |

`primary` is not used as a name because it is a word the database reserves; `isPrimary` is used instead. Every name was checked against the CRM's forbidden field names (`Tools/EntityManager/NameUtil.php`, tag 10.1.5).

**The links.** The applier creates each through `EntityManager/action/createLink`, where `link` is stored on `entity` and `linkForeign` on `entityForeign`; the Create Link dialog's inverted Name boxes are never used.

| Link on `CContactDetail` | Type | Points at | Reverse link, and where it is stored |
|---|---|---|---|
| `contact` | many-to-one | `Contact` | `Contact.cContactDetails` (`Contact` is not custom: the CRM adds a `c`; the plan gives it unprefixed as `contactDetails`) |
| `company` | many-to-one | `Account` (Company) | `Account.cContactDetails` (not custom: the CRM adds a `c`) |
| `partnerProfile` | many-to-one | `CPartnerProfile` | `CPartnerProfile.contactDetails` (custom: stored as typed) |
| `sponsorProfile` | many-to-one | `CSponsorProfile` | `CSponsorProfile.contactDetails` (custom: stored as typed) |
| `engagement` | many-to-one | `CEngagement` | `CEngagement.contactDetails` (custom: stored as typed) |

`contact` is the person the entry belongs to, on every entry. `company` is set on an entry of kind Company. One of `partnerProfile`, `sponsorProfile` and `engagement` is set on an entry of kind Record contact.

## 2. The roles — `scripts/migrate_contact_detail_roles.py`

| Role | Contact Detail | Why |
|---|---|---|
| **CustomAppAPIRole** | create, read all, edit all, delete all | The application reads and writes every entry under the org-wide key, after the member's own access to the Contact has passed. Delete is for *Remove*, offered to staff administrators only, for an entry made by mistake (ruling CD7). |
| **Every other role** | nothing | Members never sign in to the CRM. |

The script is merge-only: a level already at or above the wanted one is left alone, and nothing is lowered. It is a dry run unless given `--apply`.

## 3. Apply

Each command is run on Doug's desktop computer (host name doug-System-Product-Name), in `~/Dropbox/Projects/cbm-client-intake`. Every command without a fingerprint or `--apply` is a dry run and changes nothing.

**The Business Mentors Association's CRM** (first, with Doug's go). Dry run, read it, then apply with the fingerprint the dry run prints, then the roles, dry run first:

```
scripts/apply_plan.sh bma scripts/plans/contact-detail.json
```

```
scripts/apply_plan.sh bma scripts/plans/contact-detail.json <fingerprint>
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_contact_detail_roles.py
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/migrate_contact_detail_roles.py --apply
```

**Production, Boston, Lakeside and Finger Lakes**: task 9, with Doug's go for each, after the Association's check has passed. Boston and Lakeside use `scripts/apply_plan.sh boston …` and `scripts/apply_plan.sh lakeside …` with the roles script's `--env ~/.config/cbm-boston/boston.env` and `--env ~/.config/cbm-lakeside/lakeside.env`. Production runs both from inside its deployed web container, as the header of `scripts/apply_crm_plan.py` describes. The order to follow is `prds/chapter-network/crm-update-runbook.md`.

## 4. Check

1. `GET /Metadata`, key `scopes.CContactDetail`: the entity is there. Key `scopes.CCContactDetail`: an empty answer (no double prefix).
2. `GET /Metadata`, key `entityDefs.CContactDetail.fields`: the nine fields are listed with the types above, `postalAddress` of type `address`, and none carries `readOnly`.
3. `GET /Metadata`, key `entityDefs.CContactDetail.links`: `contact` (entity `Contact`), `company` (entity `Account`), `partnerProfile` (entity `CPartnerProfile`), `sponsorProfile` (entity `CSponsorProfile`) and `engagement` (entity `CEngagement`), each `belongsTo`.
4. `GET /Metadata`, keys `entityDefs.Contact.links`, `entityDefs.Account.links`, `entityDefs.CPartnerProfile.links`, `entityDefs.CSponsorProfile.links` and `entityDefs.CEngagement.links`: `cContactDetails`, `cContactDetails`, `contactDetails`, `contactDetails` and `contactDetails`, each `hasMany` pointing at `CContactDetail`. The applier's own read-back checks the same and fails on a link built the wrong way round.
5. As the org-wide API key: `GET /CContactDetail?maxSize=1` answers HTTP 200.

## 5. The sandbox

The Association's CRM restores on demand (`~/.config/cbm-bma/sandbox.sh restore`). `CContactDetail` is a new table, newer than the training baseline. Inferred, not checked: a restore empties it, as crm-test's restore does a table newer than its baseline, and the engine's nightly check (task 3) then recreates every current entry from the built-in fields. Ended entries made in training would be lost on a restore. Task 3 confirms this on the Association.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-15-26 00:47 | Claude (Claude Code) | Created with task 2 of #136 (record-type). Not applied anywhere. |
