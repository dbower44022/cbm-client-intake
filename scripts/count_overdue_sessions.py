"""Count the sessions the Overdue reminder would list on one CRM (read-only).

The Overdue reminder (v0.402.0, ``HOME_OVERDUE_SESSIONS``; Doug's answers
12-07-26) lists every session still marked Scheduled after its end time, or
an hour after its start when it has none, with no look-back limit, to the
managers and co-managers of its client, partner or funder record. Before the
switch goes on, this script says how long each manager's first list will be.

It reads every Scheduled session that started before now, keeps the ones the
reminder's own rule (``portal.needs.session_due_end``) calls overdue, and
reports:

- the total, per application, and by age (up to 30 days, 31 to 90, 91 to
  365, over a year);
- per manager: how many rows each person's Reminders would show (a session
  counts once for its manager and once for each co-manager). A client
  session counts only for the people assigned to it, because the Mentor
  Role reads sessions at "own": a co-mentor missing from a session's
  assigned users cannot see it, so no reminder lists it to them (found
  12-07-26 at the Association's live check). Those are reported apart;
- sessions no manager would see (a record with no manager).

It writes nothing. Credentials, in order:

- ``--env-file PATH``: a chapter's secrets file, parsed in Python (never by
  a shell); ``ESPO_ADMIN_BASE`` or ``ESPO_BASE_URL`` is the CRM address and
  ``ESPO_API_KEY`` the key;
- otherwise ``ESPO_BASE_URL`` / ``ESPO_API_KEY`` from the environment, which
  is how it runs inside a deployed container.

Usage::

    uv run python scripts/count_overdue_sessions.py --env-file ~/.config/cbm-boston/boston.env
    PYTHONPATH=/app .venv/bin/python scripts/count_overdue_sessions.py   # in a container
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.espo import EspoClient, EspoError  # noqa: E402
from core.session_kinds import is_ambassador  # noqa: E402
from portal.needs import session_due_end  # noqa: E402
from sessions.config import MENTOR, PARTNER, SPONSOR  # noqa: E402

PAGE = 200
DOMAINS = (MENTOR, PARTNER, SPONSOR)
TITLES = {MENTOR.slug: "Client", PARTNER.slug: "Partner", SPONSOR.slug: "Funder"}
BUCKETS = ((30, "up to 30 days"), (90, "31 to 90 days"), (365, "91 to 365 days"),
           (None, "over a year"))


def read_env_file(path: Path) -> dict[str, str]:
    """``KEY=VALUE`` lines, quotes stripped; comments and blanks skipped."""
    out: dict[str, str] = {}
    for line in path.expanduser().read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.removeprefix("export ").strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        out[k] = v
    return out


def credentials(env_file: str | None) -> tuple[str, str]:
    src = read_env_file(Path(env_file)) if env_file else dict(os.environ)
    base = src.get("ESPO_ADMIN_BASE") or src.get("ESPO_BASE_URL") or ""
    return base.rstrip("/"), src.get("ESPO_API_KEY") or ""


def bucket(days: float) -> str:
    for limit, label in BUCKETS:
        if limit is None or days <= limit:
            return label
    return BUCKETS[-1][1]


async def scheduled_before(client: EspoClient, now: datetime) -> list[dict[str, Any]]:
    fks = ",".join(d.session_parent_fk for d in DOMAINS)
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(
            "CSession",
            select=f"name,status,sessionType,dateStart,dateEnd,assignedUsersIds,{fks}",
            where=[{"type": "equals", "attribute": "status", "value": "Scheduled"},
                   {"type": "before", "attribute": "dateStart", "value": stamp}],
            order_by="dateStart", order="asc", max_size=PAGE, offset=offset,
        )
        page = data.get("list") or []
        rows.extend(page)
        if len(page) < PAGE:
            return rows
        offset += PAGE


async def managers(client: EspoClient, cfg: Any, record_id: str,
                   users: dict[str, set[str]]) -> list[tuple[str, set[str]]]:
    """The record's manager and co-managers, each as (profile name, the ids of
    the sign-ins linked to that profile). Sign-ins are compared by id, never
    by name: a profile and its sign-in may be named differently (Robert and
    Bob, found 12-07-26). ``users`` caches profile id → sign-in ids."""
    rec = await client.get(cfg.parent_entity, record_id)
    found: dict[str, str] = {}
    pid = rec.get(f"{cfg.parent_manager_link}Id")
    if pid:
        found[pid] = rec.get(f"{cfg.parent_manager_link}Name") or "(unnamed profile)"
    if cfg.comanager_link:
        try:
            more = await client.list_related(cfg.parent_entity, record_id, cfg.comanager_link,
                                             select="name", max_size=PAGE)
            for r in more.get("list") or []:
                found.setdefault(r["id"], r.get("name") or "(unnamed profile)")
        except EspoError:
            pass   # a CRM without the co-manager link: the manager alone
    out = []
    for pid, name in found.items():
        if pid not in users:
            prof = await client.get("CMentorProfile", pid)
            ids = set(prof.get("assignedUsersIds") or [])
            if prof.get("assignedUserId"):
                ids.add(prof["assignedUserId"])
            users[pid] = ids
        out.append((name, users[pid]))
    return out


async def run(env_file: str | None) -> int:
    base, key = credentials(env_file)
    if not base or not key:
        print("No CRM address or API key found (see the module docstring).")
        return 2
    client = EspoClient(base, key)
    now = datetime.now(timezone.utc)
    print(f"CRM: {base}")
    print(f"Read at: {now:%Y-%m-%d %H:%M} UTC")

    overdue = []
    for s in await scheduled_before(client, now):
        end = session_due_end(s)
        if is_ambassador(s) or end is None or end >= now:
            continue
        cfg = next((d for d in DOMAINS if s.get(d.session_parent_fk)), None)
        if cfg is None:
            continue
        overdue.append((s, cfg, (now - end).total_seconds() / 86400))

    print(f"\nOverdue sessions: {len(overdue)}")
    by_domain = Counter(TITLES[cfg.slug] for _, cfg, _ in overdue)
    for title in TITLES.values():
        print(f"  {title}: {by_domain.get(title, 0)}")
    ages = Counter(bucket(days) for _, _, days in overdue)
    print("By age:")
    for _, label in BUCKETS:
        print(f"  {label}: {ages.get(label, 0)}")

    per_manager: dict[str, Counter] = defaultdict(Counter)
    unmanaged = 0
    unseen: Counter = Counter()   # a co-mentor not assigned to the session
    cache: dict[tuple[str, str], list[tuple[str, set[str]]]] = {}
    users: dict[str, set[str]] = {}
    for s, cfg, _ in overdue:
        rid = s[cfg.session_parent_fk]
        if (cfg.slug, rid) not in cache:
            try:
                cache[(cfg.slug, rid)] = await managers(client, cfg, rid, users)
            except EspoError as exc:
                print(f"  ! could not read {cfg.parent_entity} {rid}: {exc}")
                cache[(cfg.slug, rid)] = []
        team = cache[(cfg.slug, rid)]
        if cfg is MENTOR:
            readers = set(s.get("assignedUsersIds") or [])
            for n, ids in team:
                if not ids & readers:
                    unseen[n] += 1
            team = [(n, ids) for n, ids in team if ids & readers]
        names = [n for n, _ in team]
        if not names:
            unmanaged += 1
        for n in names:
            per_manager[n][TITLES[cfg.slug]] += 1

    print("\nRows each manager's Reminders would show (client / partner / funder):")
    if not per_manager:
        print("  none")
    for name, c in sorted(per_manager.items(), key=lambda kv: -sum(kv[1].values())):
        print(f"  {sum(c.values()):4d}  {name}  "
              f"({c.get('Client', 0)} / {c.get('Partner', 0)} / {c.get('Funder', 0)})")
    print(f"\nOverdue sessions shown to nobody (no manager, or none assigned to it): {unmanaged}")
    print("\nClient sessions a manager or co-mentor cannot see (not assigned to the session):")
    if not unseen:
        print("  none")
    for name, n in unseen.most_common():
        print(f"  {n:4d}  {name}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--env-file", help="a chapter secrets file with ESPO_API_KEY")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args.env_file)))


if __name__ == "__main__":
    main()
