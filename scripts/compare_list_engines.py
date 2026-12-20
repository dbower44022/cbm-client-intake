"""Run every saved marketing list both ways and report the members that differ
(#141, task 2). READ-ONLY.

Plan: ``prds/141-list-contact-fields-plan.md``, "Tasks for the coordinator",
task 2. The two ways:

* **through the CRM**, as today: ``campaigns.audience`` asks the CRM's
  application programming interface (API), under the organisation-wide key;
* **through the CRM's database**: ``campaigns.audience_sql`` writes one query
  for each group and ``core.crm_db`` runs it.

For every list on this system it compares, group by group, the records each
"Records matching conditions" group selects, and then the list as a whole (the
groups of that kind read from the database, every other kind of group run as
today, the members combined as today). A static list is people added by hand
and is never run, so it is named and skipped.

It changes nothing: it reads the lists from the application's database, reads
the CRM through GET requests, and sends the CRM's database SELECT statements
only (``core.crm_db`` refuses anything else, and the database user can only
read). It does not read the switch "Campaign list query": it runs both ways
whatever the switch says, so that the comparison can be made before the switch
is ever turned on.

Where to run it: inside a deployed web container of the system being checked
(the settings for the CRM database connection are held at System Settings, and
this script loads them as the worker does), or anywhere the environment gives
``DATABASE_URL``, the CRM's address and key, and the application's encryption
key.

    python scripts/compare_list_engines.py                # every list
    python scripts/compare_list_engines.py --list <id>    # one list
    python scripts/compare_list_engines.py --show 50      # more record ids per difference

Exit code: 0 when no list differs; 1 when any does, or could not be compared;
2 when the script could not start (a setting is missing).

Reading a difference. ``only through the CRM`` and ``only through the
database`` list CRM record ids, as ``kind:id``. Known, intended causes are in
the module text of ``campaigns/audience_sql.py``: a multiple-choice field the
CRM was not told to index matches nothing through the CRM and is read
truthfully from the database; and "is empty" on a number counts a 0 as empty
through the CRM and not through the database.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from campaigns import audience, audience_sql, list_fields  # noqa: E402
from campaigns.audience_store import KIND_STATIC  # noqa: E402


def _say(text: str = "") -> None:
    print(text, flush=True)


class _FromDatabase(list):
    """Stands where today's engine carries a group's filter: the group itself,
    so that the patched reader below can run it through the database."""

    def __init__(self, group: dict[str, Any]):
        super().__init__()
        self.group = group


@contextmanager
def match_groups_from_database(cat: list_fields.Catalogue, settings: Any, now: datetime):
    """While open, ``audience.run_recipe`` reads every "Records matching
    conditions" group from the CRM's database and everything else as today.
    Only this script does this; task 3 gives the engine its own switch."""
    kept = (audience.match_keys, audience.group_where, audience._ids_matching_within)

    async def match_keys(_client, group, _cat, *, now=now):
        ids = await audience_sql.group_ids(cat, group, settings=settings, now=now)
        return [f"{group['type']}:{rid}" for rid in ids]

    async def group_where(_client, group, _cat, *, now=now):
        return _FromDatabase(group)

    async def ids_within(client, entity, where, ids):
        if isinstance(where, _FromDatabase):
            return set(await audience_sql.group_ids(cat, where.group, settings=settings, now=now, within=ids))
        return await kept[2](client, entity, where, ids)

    audience.match_keys, audience.group_where, audience._ids_matching_within = match_keys, group_where, ids_within
    try:
        yield
    finally:
        audience.match_keys, audience.group_where, audience._ids_matching_within = kept


def _sample(keys: set[str], show: int) -> str:
    listed = sorted(keys)[:show]
    more = len(keys) - len(listed)
    return ", ".join(listed) + (f" … and {more:,} more" if more > 0 else "")


async def compare_list(client: Any, store: Any, settings: Any, row: dict[str, Any], old_cat: dict[str, Any],
                       new_cat: list_fields.Catalogue, *, now: datetime, show: int) -> dict[str, Any]:
    """One list, both ways. Returns ``{"differs": bool, "lines": [str]}``."""
    lines: list[str] = []
    differs = False
    recipe = audience.normalise_recipe(row["recipe"])
    for side, i, group in audience.groups(recipe):
        if group.get("kind") != audience.GROUP_MATCH:
            continue
        at = audience.group_label(side, i)
        try:
            through_crm = set(await audience.match_keys(client, group, old_cat, now=now))
        except Exception as exc:  # noqa: BLE001 — one group failing is a line of the report
            lines.append(f"  {at}: could not be run through the CRM: {exc}")
            differs = True
            continue
        try:
            ids = await audience_sql.group_ids(new_cat, group, settings=settings, now=now)
            through_db = {f"{group['type']}:{rid}" for rid in ids}
        except Exception as exc:  # noqa: BLE001
            lines.append(f"  {at}: could not be run through the database: {exc}")
            differs = True
            continue
        if through_crm == through_db:
            lines.append(f"  {at}: the same {len(through_db):,} records both ways.")
            continue
        differs = True
        lines.append(f"  {at}: DIFFERS — {len(through_crm):,} through the CRM, {len(through_db):,} through the database.")
        lines.append(f"      {audience.describe_group(group, old_cat)}")
        if through_crm - through_db:
            lines.append(f"      only through the CRM ({len(through_crm - through_db):,}): "
                         f"{_sample(through_crm - through_db, show)}")
        if through_db - through_crm:
            lines.append(f"      only through the database ({len(through_db - through_crm):,}): "
                         f"{_sample(through_db - through_crm, show)}")
    # The list as a whole.
    try:
        today = set((await audience.run_recipe(client, recipe, old_cat, store=store, now=now))["keys"])
        with match_groups_from_database(new_cat, settings, now):
            direct = set((await audience.run_recipe(client, recipe, old_cat, store=store, now=now))["keys"])
    except Exception as exc:  # noqa: BLE001
        lines.append(f"  The list as a whole could not be compared: {exc}")
        return {"differs": True, "lines": lines}
    if today == direct:
        lines.append(f"  The list as a whole: the same {len(today):,} members both ways.")
    else:
        differs = True
        lines.append(f"  The list as a whole: DIFFERS — {len(today):,} members through the CRM, "
                     f"{len(direct):,} through the database.")
        if today - direct:
            lines.append(f"      only through the CRM ({len(today - direct):,}): {_sample(today - direct, show)}")
        if direct - today:
            lines.append(f"      only through the database ({len(direct - today):,}): {_sample(direct - today, show)}")
    return {"differs": differs, "lines": lines}


async def compare_all(client: Any, store: Any, settings: Any, *, only: Optional[str] = None, show: int = 20,
                      now: Optional[datetime] = None, say=_say) -> int:
    """Every list of ``store``, both ways. Returns the exit code (0 or 1)."""
    now = now or datetime.now(timezone.utc)
    old_cat = await audience.catalogue(client, settings, direct=False)
    new_cat = list_fields.Catalogue(client, settings)
    rows = [r for r in await store.all_lists() if not only or r["id"] == only]
    if only and not rows:
        say(f"No list has the id {only}.")
        return 1
    same = different = skipped = 0
    for row in rows:
        say(f"\"{row['name']}\" ({row['id']}, {row['kind']}, {row.get('status')}, version {row.get('version')})")
        if row["kind"] == KIND_STATIC:
            say("  A static list: people added by hand, never run. Skipped.")
            skipped += 1
            continue
        result = await compare_list(client, store, settings, row, old_cat, new_cat, now=now, show=show)
        for line in result["lines"]:
            say(line)
        if result["differs"]:
            different += 1
        else:
            same += 1
    say()
    say(f"{len(rows)} lists: {same} the same both ways, {different} differ or could not be compared, "
        f"{skipped} static and skipped.")
    return 1 if different else 0


async def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Compare every saved marketing list through the CRM and through "
                                                 "the CRM's database. Read-only.")
    parser.add_argument("--list", dest="only", help="compare one list, by its id")
    parser.add_argument("--show", type=int, default=20, help="record ids listed for each difference (default 20)")
    args = parser.parse_args(argv)

    from core import crm_db
    from core.config import get_settings
    from core.settings_store import make_settings_store, refresh_into_config

    settings = get_settings()
    # The CRM database connection is entered at System Settings, so the saved
    # settings are loaded over the environment's, as the worker loads them.
    settings_store = make_settings_store(settings)
    if settings_store is not None and settings.settings_overrides:
        await refresh_into_config(settings_store, settings)
        settings = get_settings()
    if not settings.database_url:
        _say("DATABASE_URL is not set: the saved lists are in the application's database.")
        return 2
    if settings.espo_dry_run or not settings.espo_api_key or not settings.espo_base_url:
        _say("This system has no CRM (dry run, or the CRM's address or key is missing).")
        return 2
    missing = crm_db.missing(settings)
    if missing:
        _say("The CRM database connection is not set up at System Settings. Still empty: " + ", ".join(missing) + ".")
        return 2

    from campaigns.store import CampaignStore
    from core.espo import EspoClient
    from core.store import dispose_shared_engines

    client = EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)
    store = CampaignStore(settings.database_url)
    _say(f"Comparing the marketing lists of {settings.espo_base_url}, "
         f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC. Nothing is changed.")
    _say()
    try:
        return await compare_all(client, store, settings, only=args.only, show=max(1, args.show))
    finally:
        await crm_db.dispose()
        await dispose_shared_engines()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
