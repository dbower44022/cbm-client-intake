# CLAUDE.md — the Workspace Directories (`directory/`)

Last Updated: 12-10-26 03:50 · Revision 0.1 — change log at the end.

Loaded when a session works in this folder. The root `CLAUDE.md` keeps the rules other packages rely on; `UI-STANDARDS.md` keeps every user interface rule.

## Designed View screens (UI-25)

A record type's View screen is declared in `directory/views.py`, never generated from the CRM's layout, and served by `directory/viewservice.py` at `GET /directory/<kind>/api/records/{id}/view` while `UI_PILOT` is on. Its Edit pop-up saves through `PUT …/view`, which writes only the editable fields the View screen shows and the address parts.

**The Company record (Account)**, the pilot of `prds/ui-standards-build-plan.md` phase 5. Header: the name, Client status as the chip, and Company type, Industry sector and Business stage as the key facts. Groups, in reading order:

- **How to reach them:** Phone (*Always shown*, "Missing: phone number" when empty), Email (*Shown when filled*), Website (*Always*), Address (*Always*, one block).
- **The company:** Company type (*Always*, "Missing: company type"), Client status, Industry sector (*Always*), Business stage, Industry, Managed by (all others *Shown when filled*).
- **About the company:** Notes (*Shown when filled*), full width.
- **People:** the contacts, summed up, with a button to the Contacts tab.
- **Record:** Created, Created by, Last changed, Changed by (*Always*), last and muted.

Left out on purpose, with the reason in `views.py`: name (the header's title), shippingAddress, type, sicCode, teams, assignedUsers. These markings are Claude's draft for Doug's final review (`prds/ui-standards-build-choices.md`).

**Check:** `uv run python scripts/check_view_fields.py`, where the CRM settings are set, lists any Account field that is neither shown nor left out.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-10-26 03:50 | Claude (Claude Code) | Created with the Company record's designed View screen (UI_PILOT, phase 5). |
