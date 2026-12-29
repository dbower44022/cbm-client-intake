# CRM handoff — Go To Market Date and Client Preferences

Last Updated: 12-26-26 22:59 · Revision 0.2 — see the change log at the end.

**What this changes.** Two fields are added, one on each of two record types. Nothing is renamed, removed or re-typed. Doug ruled both on 12-13-26.

**The application is safe either side of it.** Each screen offers a field only where the CRM's metadata holds it. On a CRM without the fields the applications behave exactly as before: the field is not shown, never named in a read and never written. There is no setting to switch.

**The client's birthday needs no CRM change.** It uses the Birthday field the Contact already has (`cBirthday`, a date, the field My Profile edits). Section 4 says what to check for it.

Section 0 records each system as it is done.

---

## 0. Current state — read this first

| System | State | Evidence |
|---|---|---|
| The Association (the test system) | Applied; live check passed 12-18-26 (#127) | Client Preferences read there 12-25-26 |
| crm-test | Not applied | |
| Production (Cleveland) | Applied 12-26-26 22:59, Doug's go (173.5) | Fingerprint `4bf690a851d3`, read back; no role has a field rule on either field |
| Boston | Not applied. Sunday 17:00 UTC slot, with Doug's go | |
| Lakeside | Not applied. Sunday 17:00 UTC slot, with Doug's go | |

## 1. What is added

The plan is `crm-plans/field-additions.json`. Both record types are custom, so EspoCRM stores each field name exactly as typed, with no `c` prefix.

**On Client Profile (`CClientProfile`):**

- Name: `goToMarketDate`
- Label: Go To Market Date
- Type: Date
- Required: no
- Read-only: **no**
- Audited: no
- Tooltip: The first day the business offered its products in the market. Empty for a business that has not launched.

**On Mentor Profile (`CMentorProfile`):**

- Name: `clientPreferences`
- Label: Client Preferences
- Type: Text (plain multi-line text, not Wysiwyg)
- Required: no
- Read-only: **no**
- Audited: no
- Tooltip: What kinds of clients the mentor prefers, written by the mentor for the Client Administration team. Never shown on the website or to other members.

**Neither field may be Read-only.** A Read-only field drops every write through the API, with HTTP 200 and nothing stored, for every user and for the application's key (root `CLAUDE.md`, Gotchas; ruling 40). The application writes both.

**Neither field goes on a layout.** The plan adds the fields and touches no layout. Leave Client Preferences off the Mentor Profile's List and Detail layouts. The application keeps it out of the Workspace Directories even if a layout places it, so this is tidiness in the CRM, not the safeguard.

## 2. Apply it

Dry run first. Read what it prints. Then run the same command with the fingerprint the dry run printed. A dry run changes nothing.

The Association's CRM, from the build computer:

```
scripts/apply_plan.sh bma crm-plans/field-additions.json
```

```
scripts/apply_plan.sh bma crm-plans/field-additions.json <fingerprint>
```

crm-test, from the build computer:

```
scripts/apply_plan.sh test crm-plans/field-additions.json
```

```
scripts/apply_plan.sh test crm-plans/field-additions.json <fingerprint>
```

The dry run on a CRM without the fields prints two lines under WOULD CHANGE:

```
create field CClientProfile.goToMarketDate (date)
create field CMentorProfile.clientPreferences (text)
```

A second run after the apply prints both under ALREADY CORRECT and changes nothing.

**Production (Cleveland), Boston and Lakeside** get the same plan at a Sunday 17:00 UTC slot, with Doug's go for each. Boston and Lakeside use `scripts/apply_plan.sh boston …` and `scripts/apply_plan.sh lakeside …` in the same two steps. Production keeps its administrator sign-in only inside its web container: run `scripts/apply_crm_plan.py crm-plans/field-additions.json` there, as the top of that script describes. The plan must be pushed first, because the container is built from the repository.

## 3. Who reads and writes each field

No role needs a new grant for these fields, provided no role carries a field rule that names them. Both fields are new, so no existing field rule names them. The grants below are the record-level grants each role already holds (`prds/chapter-network/roles-standard/`, captures of 08-31-26 and 09-07-26). Check them after the apply as section 4 says.

**Go To Market Date (`CClientProfile.goToMarketDate`)**

- **Mentor Role** — reads and writes it. The mentor edits it on the Client Business Profile card in Client Management, signed in as themselves. Needs Client Profile read and edit at *own* or wider. Held today: read own, edit own.
- **Client Assignment Role** — reads it. Needs Client Profile read. Held today: read all, edit all.
- **Mentor Administration Role** — reads it. Held today: read all, edit all.
- **The API role (CustomAppAPIRole)** — reads it, for Analytics. The application's key never writes it: the public intake form does not ask for it. Held today: read all, edit all.

**Client Preferences (`CMentorProfile.clientPreferences`)**

- **Mentor Role** — reads and writes the mentor's own. The mentor edits it in My Profile, signed in as themselves. Needs Mentor Profile read and edit. Held today: read all, edit all.
- **Client Assignment Role** — reads it, in Client Administration's mentor pop-up. Needs Mentor Profile read. Held today: read all, edit all.
- **Mentor Administration Role** — reads it, on the mentor's record in Mentor Administration. Held today: read all, edit all.
- **The API role (CustomAppAPIRole)** — needs nothing new. The application's key neither reads nor writes this field: the website and its feed never select it.

**Do not add a field rule to hide Client Preferences from other roles.** Most staff are also on the Mentor Team, and a field rule on one role has dropped a staff member's write on another before (11-21-26, the Ambassador follow-up fields). The Mentor Role reads every mentor profile, so the CRM itself would let one mentor read another's Client Preferences through the API. The applications are the boundary: members do not sign in to the CRM, and no member-facing page reads the field. If Doug wants the CRM to enforce it too, that is a separate decision with its own test.

**The client's birthday (`Contact.cBirthday`, existing)**

- **Mentor Role** — reads and writes it on a client contact, in Client Management. Needs Contact edit at *own* (held today), and the mentor's sign-in among the contact's assigned users, which Assign and the nightly reconciliation already keep. The captures show no field rule on Contact for the Mentor Role. If a chapter's Mentor Role does carry one that forbids `cBirthday`, the save says so by name ("The CRM did not keep Birthday…"), and the role's field rule is then the thing to change.
- **Partner Manager Role, Sponsor Manager Role** — read and write it on a partner's or funder's contact. Contact edit is held today at all and at team.

## 4. Check

1. `GET /Metadata`, as the administrator: `entityDefs.CClientProfile.fields.goToMarketDate` has `"type": "date"` and no `readOnly`; `entityDefs.CMentorProfile.fields.clientPreferences` has `"type": "text"` and no `readOnly`. Read each through its enclosing `fields` list, never as a single key: a single key comes back as bare text.
2. The same two reads as the application's key, to prove the API role sees the fields.
3. As a real mentor who is not an administrator (administrators bypass the access rules):
   1. In Client Management, open a client, then the **Details** tab. Edit the **Client Business Profile** card. **Go To Market Date** is in the Business structure group. Save a past date; it shows on the card. A date after today is refused with a message.
   2. On the same tab, edit a client contact and set **Birthday**. The contacts list shows its month and day. If the message "The CRM did not keep Birthday" appears, the Mentor Role carries a field rule on Contact.
   3. In **My Profile**, the **Mentoring preferences** section holds **Client Preferences**. Save two lines of text.
4. As a Client Administration Team member: open **Available Mentors**, click that mentor's name. The pop-up shows the text with its line break.
5. As a Mentor Team member: the Mentors directory and that mentor's profile page show nothing of the text, and a search for a word from it finds nothing.

## 5. The sandbox

Both changes are columns on existing tables. crm-test's nightly restore rebuilds Entity Manager work from files, so the fields stay; the values typed during a day are gone by morning with every other record edit. The Association's CRM keeps them until its next restore.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-26-26 22:59 | Claude (Claude Code, coordinator) | Applied to Cleveland's production; section 0 brought up to date. |
| 0.1 | 12-13-26 23:55 | Claude (Claude Code) | Created with the three field additions (Doug's rulings 12-13-26). Not applied anywhere. |
