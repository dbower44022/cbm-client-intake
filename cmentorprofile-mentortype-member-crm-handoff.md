# CRM handoff — mentor profile type: Volunteer becomes Member

Last Updated: 12-05-26 00:38 · Revision 0.3 — see change log at the end.

**What this changes:** on the Mentor Profile entity (`CMentorProfile`), the Type field (`mentorType`) stops offering *Volunteer* and offers *Member* in its place, and every profile typed *Volunteer* becomes *Member*. A chapter member who is not a mentor is a mentor profile typed *Member* (Doug's ruling 12-05-26, option A: the stored value changes, not only its label). The two production profiles typed *Volunteer*, Milt Sierra and Chengshu Zhi, become *Member* (Doug, 12-05-26, option A).

**The application is safe either side of it.** No code reads the value *Volunteer*. Client Administration and Mentor Administration read the field's options from the CRM at run time, so their Type filters offer *Member* as soon as the CRM does, with no deploy.

**What this does not do.** Every mentor screen still treats a profile typed *Member* as a mentor: Client Administration's mentor picker, the mentor directory, the counts in Analytics, the website feed, and the mentor match when the profile is Active and accepting new clients. Which screens leave *Member* out, and whether onboarding writes *Member* on the Contact's type, are separate decisions, held for after this change.

---

## 0. Current state — read this first

| System | State | Evidence |
|---|---|---|
| The Association | **Done 12-05-26 00:19** (Doug's approval of stop 2) | `--apply` from the build computer (`--env-file ~/.config/cbm-bma/bma.env`): options read back as Mentor, Co-Mentor Only, Subject Matter Expert, Presenter, Member, Other; no profile held *Volunteer* (30 are Mentor). Read again as the application's key: the same six. The *Member* label was added on a second run; a rerun reports nothing to do. Doug checked Mentor Administration's Type filter and detail list 12-05-26 (stop 3 passed). |
| crm-test | **Done 12-05-26 00:31** | `--apply` inside crm-test's web container (v0.395.1): options read back with Member, the Member label written; no profile held *Volunteer* (26 are Mentor). |
| Production | **Done 12-05-26 00:35** (Doug: now, not the Sunday slot) | `--apply` inside production's web container (v0.395.1): options read back with Member; Milt Sierra and Chengshu Zhi moved Volunteer → Member. Read again as the application's key: Volunteer 0, Member 2, Mentor 33. Production's label table (EspoCRM 9.3) reads empty, so no label was written; the screen shows the stored word *Member*. |
| Boston | **Done 12-05-26 00:36** | `--apply` from the build computer (`--env-file ~/.config/cbm-boston/boston.env`): options and the Member label read back; no profile held *Volunteer*. |

crm-test's change survives the nightly reset: it is Entity Manager work, which lives in files the reset rebuilds from. **Its two record edits do not apply there** — crm-test has no *Volunteer* records.

## 1. The automated path — use this

`scripts/migrate_mentor_type_member.py`. It reads the field's whole definition, writes it back with *Member* in *Volunteer*'s place (the field manager refuses a partial body), rebuilds, sets every *Volunteer* profile to *Member*, then reads back the option list and the counts. Idempotent and dry-run by default; it needs an Admin-type account.

The Association and Boston, from the build computer:

```bash
cd ~/Dropbox/Projects/cbm-client-intake
uv run python scripts/migrate_mentor_type_member.py --env-file ~/.config/cbm-bma/bma.env           # dry run
uv run python scripts/migrate_mentor_type_member.py --env-file ~/.config/cbm-bma/bma.env --apply   # apply
```

Boston uses `~/.config/cbm-boston/boston.env` in the same two commands.

crm-test and production, inside the deployed **web** container (the only place each one's administrator credential exists; see `do-app-console-scripting`). The script must be pushed first: the image is built from GitHub.

```bash
cd /app
export ESPO_ADMIN_BASE="$ESPO_BASE_URL" ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME" ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD"
PYTHONPATH=/app .venv/bin/python scripts/migrate_mentor_type_member.py           # dry run
PYTHONPATH=/app .venv/bin/python scripts/migrate_mentor_type_member.py --apply   # apply
```

The expected end of an applied run is a read-back with `Member` in the options and in the labels, no `Volunteer` in the options, and `profiles typed Volunteer: 0`. Exit 0.

**The old label stays in the CRM's label table.** EspoCRM merges a field's translations rather than replacing them, so `Volunteer: Volunteer` remains there after the change. Nothing shows it, because no option uses it; the script does not count it as a fault.

## 2. The manual path, for reference only

In the CRM: Administration → Entity Manager → Mentor Profile → Fields → Type. In the Options list, change the item *Volunteer* to *Member*, keeping its place between Presenter and Other. Save, then Administration → Rebuild. Then open each profile still typed *Volunteer* and set its Type to *Member*: EspoCRM does not rewrite stored values when an option changes. Verify through `GET /api/v1/Metadata?key=entityDefs.CMentorProfile.fields` and read `mentorType.options`, never from the label on the screen.

## 3. Order

The Association first (the test system), then crm-test, production and Boston. Production's change goes in the Sunday 17:00 UTC slot unless Doug rules otherwise. Each system is read back before the next.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-05-26 00:38 | Claude (Claude Code) | Applied on crm-test, production (Doug: now) and Boston; all four CRMs complete. |
| 0.2 | 12-05-26 00:24 | Claude (Claude Code) | Applied on the Association's CRM. The script now writes the *Member* label too (the field manager's read carries no labels), and a leftover *Volunteer* label is not a fault. |
| 0.1 | 12-05-26 00:12 | Claude (Claude Code) | Created: Doug's rulings 12-05-26 (the value changes; the two production profiles become Member); counts on three CRMs; the script. |
