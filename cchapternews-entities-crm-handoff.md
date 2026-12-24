# Chapter News — CRM handoff: `CChapterNews` and `CChapterNewsReceipt`

Last Updated: 12-24-26 11:11 · Revision 1.4 — change log at the end.

**What this adds.** Two record types for Chapter News (plan
`prds/home-page-plan.md` § 6.4, rulings 4 to 6): a **Chapter News Item**,
which publishers write in the application, and a **Chapter News Receipt**,
one member's Opened, Dismissed or Acknowledged on one item. Additive only: nothing
existing changes.

**Where it is applied.** Only the Business Mentors Association's CRM, on
11-20-26, by the build script below (Doug's authorization for that session).
The script also accepts Boston's CRM (Doug's ruling, 12-03-26) and
Cleveland's production (Doug's go, 12-22-26). crm-test and the other chapters
need Doug's ruling first; the script refuses them until `ALLOWED_HOSTS` in it
is extended. Status per CRM lives in `OPEN-ITEMS.md` #89, never here.

**How to apply.** By the script, not by hand. It reads
`crm-plans/chapter-news.json`, fills the audience field's team names from the
CRM's own teams, applies the plan through `scripts/apply_crm_plan.py`'s
applier (which reads every change back), and grants the org-wide API key's
role:

```
PYTHONPATH=. uv run python scripts/migrate_chapter_news_schema.py --env-file ~/.config/cbm-bma/bma.env
```

The dry run prints the plan and a fingerprint; `--apply --expect
<fingerprint>` applies exactly that.

For Cleveland's production, run it inside the production application's **web**
console, the only place that administrator sign-in exists. There the
credentials come from the environment, so `--crm` is required, for the dry run
and the apply alike. It must name the same host as `ESPO_ADMIN_BASE`; the
script refuses otherwise, before it signs in:

```
cd /app
export ESPO_ADMIN_BASE="$ESPO_BASE_URL" ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME" ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD"
PYTHONPATH=/app .venv/bin/python scripts/migrate_chapter_news_schema.py --crm crm.clevelandbusinessmentors.org
PYTHONPATH=/app .venv/bin/python scripts/migrate_chapter_news_schema.py --crm crm.clevelandbusinessmentors.org --apply --expect <fingerprint>
```

Then check, read-only, as the
application's key and as a real non-administrator (the password is typed at
the prompt):

```
PYTHONPATH=. uv run python scripts/check_chapter_news_build.py --env-file ~/.config/cbm-bma/bma.env --as-user joe.mentor@bma.test
```

## 1. The record types, in Entity Manager terms

Administration → Entity Manager → Create Entity, twice. Type the **Name
without a C**: EspoCRM adds it (typing `CChapterNews` would build
`CCChapterNews`).

| Name typed | Stored as | Type | Label (singular / plural) | Stream |
|---|---|---|---|---|
| ChapterNews | `CChapterNews` | Base | Chapter News Item / Chapter News | off |
| ChapterNewsReceipt | `CChapterNewsReceipt` | Base | Chapter News Receipt / Chapter News Receipts | off |

## 2. Fields on Chapter News Item (`CChapterNews`)

Entity Manager → Chapter News Item → Fields → Add Field. The names are stored
exactly as typed (custom record type). **Never tick Read-only**: the
application writes every field, and a Read-only field drops every API write
with HTTP 200.

| Name | Type | Settings |
|---|---|---|
| summary | Text | Max length 500, rows 2 |
| body | Wysiwyg | — |
| status | Enum | Draft, Published, Withdrawn; default Draft; audited |
| publishAt | Date-Time | — |
| expiresAt | Date-Time | — |
| importance | Enum | Normal, Pinned, Must acknowledge; default Normal |
| audienceTeams | Multi-Enum | Options: every team's exact name (see below) |
| ctaLabel | Varchar | Max length 60 |
| ctaUrl | Url | — |

**Why audience is a multi-select of team names, not a link to Team.**
EspoCRM refuses any relationship to Team, because Team is not customizable
(`LinkManager` throws "Entity type 'Team' is not customizable"; read on the
Association's CRM 11-20-26). The build script keeps the options in step with
the CRM's teams: run it again after adding a team. A team renamed later
keeps its old name on the items that carry it.

## 3. Fields and relationships on Chapter News Receipt (`CChapterNewsReceipt`)

| Name | Type | Settings |
|---|---|---|
| action | Enum | Dismissed, Acknowledged, Opened; default Dismissed |
| actedAt | Date-Time | — |

Two relationships, each **Many-to-One from Chapter News Receipt**. In the API
there is no inversion: `link` is stored on the receipt. If this is ever done
in the Create Link dialog instead, read the root `CLAUDE.md` trap first — the
dialog's two Name boxes invert.

| Link on the receipt | Points at | Link on the other side (stored as) |
|---|---|---|
| `news` (Label "News item") | Chapter News Item | `receipts` |
| `member` (Label "Member") | User | `cChapterNewsReceipts` (User is not custom, so EspoCRM adds the c) |

The pair of item and member is kept unique by the application, which looks
for an existing receipt before it makes one.

**The choice Opened (12-24-26, #172).** A CRM built before that date has only
Dismissed and Acknowledged. `crm-plans/chapter-news-opened.json` adds Opened
and nothing else, through `scripts/apply_crm_plan.py`; a second run finds
nothing to do. No grant changes: the key's role already edits receipts, which
is how an Opened receipt becomes Dismissed. Until the choice is there the
application records no opening and works as before; it notices the choice
within about a minute, with no restart. **To undo**, remove Opened from the
Action choices in Entity Manager. Receipts that already say Opened keep the
word and still count as read.

## 4. Role grants

**CustomAppAPIRole** (the org-wide key): Chapter News Item and Chapter News
Receipt — create yes, read all, edit all, delete no. No other role changes:
members read news and write their receipts through the application under the
key, and publishers write items under the key, gated in the application by
`NEWS_PUBLISH_ALLOWED_TEAMS` (decision 3, 11-20-26; default Marketing Admin
Team since 11-21-26). The CRM's own history
therefore names the API user; the application's action log names the
publisher.

## 5. Check it landed

- `GET /Metadata` → `entityDefs.CChapterNews` and `entityDefs.CChapterNewsReceipt`
  carry every field above, and `entityDefs.CChapterNewsReceipt.links.member.entity`
  is `User`.
- As the org-wide key, `GET /CChapterNews?maxSize=1` and
  `GET /CChapterNewsReceipt?maxSize=1` answer 200 (a 403 means the grant is
  missing).
- `scripts/check_chapter_news_build.py` does both, and the metadata read as a
  non-administrator.

## Change log

| Revision | Last Updated | Change |
|---|---|---|
| 1.4 | 12-24-26 11:11 | The receipt's Action gains Opened (Doug, 12-24-26, #172), with its plan and its undo. |
| 1.3 | 12-22-26 14:47 | `--crm <host>` is required, dry run and apply alike, when the credentials come from the environment; the web console commands written out (#159). |
| 1.2 | 12-22-26 15:00 | Cleveland's production allowed (Doug, 12-22-26); credentials may come from the environment; a role whose empty field rules are lists is saved as EspoCRM 10 accepts it. |
| 1.1 | 11-21-26 01:45 | The publishers' default team is now Marketing Admin Team (v0.359.4); no CRM change. |
| 1.0 | 11-20-26 02:12 | Written with the build; applied on the Business Mentors Association's CRM the same day. |
