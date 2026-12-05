"""Rename the mentor profile type *Volunteer* to *Member*, once per CRM.

Doug's ruling 12-05-26 (option A): a person who is a chapter member but not a
mentor is a mentor profile typed *Member*; the unused *Volunteer* value takes
that meaning, by changing its stored value rather than its label. The two
production profiles typed *Volunteer* (Milt Sierra, Chengshu Zhi) become
*Member* (Doug, 12-05-26, option A). Handoff:
``cmentorprofile-mentortype-member-crm-handoff.md``.

What it does, in order:

1. **The option.** ``CMentorProfile.mentorType`` offers *Member* in the place
   *Volunteer* held; *Volunteer* is removed. Its style and any translated
   label move with it. The field manager needs the COMPLETE definition (an
   options-only body is an HTTP 500, 2026-09-29), so the definition is read
   and written back whole with only those three keys changed.
2. **A rebuild**, so the new option is valid before any record takes it.
3. **The records.** Every profile still holding *Volunteer* is set to
   *Member*. EspoCRM never rewrites stored values when an option goes, so
   without this step they would hold a value the field no longer offers.
4. **A read-back** of the option list and the counts.

**Idempotent, dry-run by default.** A CRM that already offers *Member* and
has no *Volunteer* records reports nothing to do. Needs an Admin-type account
(the field manager is admin-only).

Inside a deployed web container (the administrator there is the provisioning
service account)::

    ESPO_ADMIN_BASE="$ESPO_BASE_URL" ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME" \\
    ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD" PYTHONPATH=/app \\
    .venv/bin/python scripts/migrate_mentor_type_member.py            # dry run
    ... .venv/bin/python scripts/migrate_mentor_type_member.py --apply

From the build computer against another chapter's CRM, ``--env-file`` names
its credential file (read by a parser, never sourced)::

    uv run python scripts/migrate_mentor_type_member.py --env-file ~/.config/cbm-bma/bma.env

Exit codes: 0 done (or nothing to do), 1 a write or the read-back failed,
2 no credential or not an administrator, 3 the CRM could not be reached.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any, Optional

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "scripts")]

ENTITY = "CMentorProfile"
FIELD = "mentorType"
OLD = "Volunteer"
NEW = "Member"


def renamed_definition(field: dict[str, Any], old: str = OLD, new: str = NEW,
                       labels: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    """The field definition to write back, or None when nothing is to change.

    ``old`` is replaced by ``new`` in its own place in the list; if ``new`` is
    already offered, ``old`` is only dropped. ``style`` and
    ``translatedOptions`` keys follow the rename. Everything else is sent back
    exactly as read.

    ``labels`` are the option labels the CRM's translations hold (``I18n``).
    The field manager's read does not carry them, so without this a renamed
    option leaves the old label behind and the new one without a label (seen
    on the Association's CRM, 12-05-26); a CRM whose options are already right
    but has no label for ``new`` still gets a write. **The old label cannot be
    removed**: EspoCRM merges a field's translations rather than replacing
    them, so it stays in the label table (read back on the Association's CRM,
    12-05-26). Nothing shows it, since no option uses it, and it is not a
    reason to write again."""
    options = list(field.get("options") or [])
    labels = labels or {}
    stale = bool(new in options and labels and new not in labels)
    if old not in options and not stale:
        return None
    if new in options:
        options = [o for o in options if o != old]
    else:
        options = [new if o == old else o for o in options]
    body = {k: v for k, v in field.items() if k not in ("name", "isCustom")}
    body["options"] = options
    for key in ("style", "translatedOptions"):
        mapping = field.get(key)
        if isinstance(mapping, dict) and old in mapping:
            moved = {k: v for k, v in mapping.items() if k != old}
            if key == "style":
                moved.setdefault(new, mapping[old])
            else:
                moved[new] = new
            body[key] = moved
    if labels:
        translated = {k: v for k, v in labels.items() if k != old}
        translated.update({k: v for k, v in (body.get("translatedOptions") or {}).items()
                           if k != old})
        translated[new] = new
        body["translatedOptions"] = translated
    if body.get("default") == old:
        body["default"] = new
    return body


async def _labels(client: Any) -> dict[str, Any]:
    """The field's option labels from ``GET I18n``, keyed by scope name (the
    ``scope`` parameter does not narrow the answer). Unreadable reads as none."""
    resp = await client._request("GET", f"{client._base}/I18n", op=f"i18n {ENTITY}",
                                 params={"scope": ENTITY})
    try:
        data = resp.json() if resp.status_code < 400 and resp.content else {}
    except ValueError:
        return {}
    if isinstance(data, dict) and isinstance(data.get(ENTITY), dict):
        data = data[ENTITY]
    found = ((data or {}).get("options") or {}).get(FIELD) if isinstance(data, dict) else None
    return found if isinstance(found, dict) else {}


async def _count(client: Any, value: str) -> int:
    data = await client.list(ENTITY, select="id", max_size=1,
                             where=[{"type": "equals", "attribute": FIELD, "value": value}])
    return int(data.get("total") or 0)


async def run(client: Any, base: str, apply: bool) -> int:
    print(f"CRM:  {base}")
    print(f"Mode: {'APPLY' if apply else 'DRY RUN - nothing will change'}\n")
    resp = await client._request("GET", f"{client._base}/Admin/fieldManager/{ENTITY}/{FIELD}",
                                 op=f"read field {ENTITY}.{FIELD}")
    if resp.status_code != 200:
        print(f"! could not read {ENTITY}.{FIELD}: HTTP {resp.status_code}")
        return 1
    field = resp.json()
    if field.get("type") != "enum":
        print(f"! {ENTITY}.{FIELD} is type {field.get('type')!r}, not enum - stop and look.")
        return 1
    print(f"Options now: {field.get('options')}")
    labels = await _labels(client)
    print(f"Labels now:  {labels}")
    body = renamed_definition(field, labels=labels)
    if body is None:
        print(f"- the option list already offers {NEW!r}, with its label; nothing to change there.")
    else:
        print(f"+ options become: {body['options']}")
        if "translatedOptions" in body:
            print(f"+ labels become:  {body['translatedOptions']}")

    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        page = await client.list(ENTITY, select="id,name,mentorStatus", max_size=200, offset=offset,
                                 where=[{"type": "equals", "attribute": FIELD, "value": OLD}])
        rows += page.get("list") or []
        offset += 200
        if offset >= int(page.get("total") or 0):
            break
    for r in rows:
        print(f"+ {r.get('name')} ({r.get('mentorStatus') or 'no status'}): {OLD} -> {NEW}")
    if not rows:
        print(f"- no profile holds {OLD!r}.")
    if not apply:
        print("\nDry run only. Re-run with --apply to make these changes.")
        return 0

    failed = False
    if body is not None:
        put = await client._request("PUT", f"{client._base}/Admin/fieldManager/{ENTITY}/{FIELD}",
                                    op=f"update field {ENTITY}.{FIELD}", json_body=body)
        if put.status_code >= 300:
            print(f"! the option change was refused: HTTP {put.status_code} {put.text[:200]}")
            return 1
        reb = await client._request("POST", f"{client._base}/Admin/rebuild", op="rebuild",
                                    json_body={})
        if reb.status_code >= 300:
            print(f"! rebuild: HTTP {reb.status_code}")
            failed = True
    for r in rows:
        try:
            await client.update(ENTITY, r["id"], {FIELD: NEW})
        except Exception as exc:  # report every record, then fail the run
            print(f"! {r.get('name')}: {exc}")
            failed = True

    print("\nRead back:")
    defs = await client.metadata(f"entityDefs.{ENTITY}.fields") or {}
    options = ((defs.get(FIELD) or {}) if isinstance(defs, dict) else {}).get("options") or []
    print(f"  options: {options}")
    left, now = await _count(client, OLD), await _count(client, NEW)
    print(f"  profiles typed {OLD}: {left}; typed {NEW}: {now}")
    after = await _labels(client)
    print(f"  labels: {after}")
    if NEW not in options or OLD in options or left or (after and NEW not in after):
        print("! the read-back does not match the intended end state.")
        failed = True
    return 1 if failed else 0


async def main() -> int:
    from espo_admin import connect, credentials, load_env

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    ap.add_argument("--env-file", help="another chapter's credential file, read by a parser")
    args = ap.parse_args()
    path = Path(args.env_file).expanduser() if args.env_file else None
    env = load_env(path, prefer_file=bool(path))
    client, profile = await connect(env)
    if profile.get("type") != "admin":
        print(f"{profile.get('userName')} is type={profile.get('type')} - "
              "this needs an Admin-type account.", file=sys.stderr)
        return 2
    return await run(client, credentials(env)[0], args.apply)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
