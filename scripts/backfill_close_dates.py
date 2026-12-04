"""Give each engagement closed before the stamp its close date (ruling 136,
prds/prospect-marketing/rulings.md, 12-04-26).

Since ruling 70 the application writes today's date into
``CEngagement.closeDate`` when an engagement moves into Completed, Inactive
or Abandoned (``core/engagement_close.py``). Engagements closed before that
have no date, and ruling 25's rule falls back to the date they were created.
This script finds each closed engagement with no Close date and writes the
date of the CRM status-change note that moved it into its closed status.

**The date** is the move into the closed statuses that was never undone:
Completed then Inactive gives the Completed date; closed, reopened and closed
again gives the last closing. Taken in UTC, as the stamp takes it. An
engagement with no such note keeps an empty date (ruling 25's fallback
stays) and is listed.

**Never overwrites a date**: the date is read again just before each write.
Refuses to write while Close date is Read-only (the CRM would drop it).
Dry-run by default. Writes no action-log row (a migration, not a staff
action). Ships in the image, so production's copy runs inside the deployed
web container::

    cd /app && PYTHONPATH=/app .venv/bin/python scripts/backfill_close_dates.py           # dry run
    cd /app && PYTHONPATH=/app .venv/bin/python scripts/backfill_close_dates.py --apply   # apply

``--url`` / ``--key`` override the application's settings.

Exit codes: 0 done (or nothing to do), 1 a write or read-back failed,
2 no credential or the CRM lacks a writable Close date, 3 the CRM could
not be reached.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Any, Iterable, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core import history  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.engagement_close import (  # noqa: E402
    CLOSE_FIELD, CLOSED_STATUSES, ENGAGEMENT, close_date_writable,
)
from core.espo import EspoClient, EspoError  # noqa: E402

PAGE = 200
DEFAULT_STATUS_FIELD = "engagementStatus"


def closed_on(notes: Iterable[dict[str, Any]], status_field: str) -> Optional[str]:
    """The UTC date of the move into the closed statuses that was never
    undone, from an engagement's stream notes; None when the notes do not
    show the engagement ending closed."""
    entered: Optional[str] = None
    last: Optional[str] = None
    for note in sorted(notes, key=lambda n: str(n.get("createdAt") or "")):
        _names, _was, became = history._note_fields(note, status_field)  # noqa: SLF001
        if status_field not in became:
            continue
        status = became.get(status_field)
        if status in CLOSED_STATUSES:
            if last not in CLOSED_STATUSES:
                entered = str(note.get("createdAt") or "")[:10] or None
        else:
            entered = None
        last = status
    return entered if last in CLOSED_STATUSES else None


async def read_closed_without_date(client: Any, status_field: str) -> list[dict[str, Any]]:
    """Every closed engagement with an empty Close date, read before any
    write so paging cannot skip rows."""
    where = [
        {"type": "in", "attribute": status_field, "value": sorted(CLOSED_STATUSES)},
        {"type": "isNull", "attribute": CLOSE_FIELD},
    ]
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(ENGAGEMENT, select=f"id,name,{status_field},{CLOSE_FIELD},createdAt",
                                 max_size=PAGE, offset=offset, where=where,
                                 order_by="createdAt", order="asc")
        page = data.get("list", [])
        rows.extend(page)
        offset += len(page)
        if len(page) < PAGE or offset >= int(data.get("total") or 0):
            return rows


async def run(client: Any, *, apply: bool) -> int:
    scope = await client.metadata(f"scopes.{ENGAGEMENT}") or {}
    status_field = str(scope.get("statusField") or DEFAULT_STATUS_FIELD)
    defs = await client.metadata(f"entityDefs.{ENGAGEMENT}.fields") or {}
    sdef = defs.get(status_field) if isinstance(defs, dict) else None
    print(f"Status field: {status_field} (named on the record type: "
          f"{'yes' if scope.get('statusField') else 'no'}; tracked: "
          f"{'yes' if isinstance(sdef, dict) and sdef.get('audited') else 'no'}; "
          f"stream on: {'yes' if scope.get('stream') else 'no'})")
    writable = await close_date_writable(client)
    print(f"Close date writable: {'yes' if writable else 'NO'}\n")
    if apply and not writable:
        print("Close date is missing or Read-only on this CRM; nothing written.", file=sys.stderr)
        return 2

    rows = await read_closed_without_date(client, status_field)
    found: list[tuple[dict[str, Any], str]] = []
    missing: list[dict[str, Any]] = []
    unread: list[str] = []
    oldest: Optional[str] = None
    for row in rows:
        try:
            notes, truncated = await history._stream_notes(client, ENGAGEMENT, row["id"])  # noqa: SLF001
        except EspoError as exc:
            unread.append(f"{_label(row)}: {exc}")
            continue
        for n in notes:
            stamp = str(n.get("createdAt") or "")
            if stamp and (oldest is None or stamp < oldest):
                oldest = stamp
        day = closed_on(notes, status_field)
        if day:
            found.append((row, day))
        else:
            missing.append(row)
        if truncated:
            unread.append(f"{_label(row)}: more than {history.MAX_ROWS} notes; only the newest read")

    done: list[str] = []
    failed: list[str] = []
    for row, day in found:
        await write(client, row, day, apply, done, failed)

    print(f"Closed engagements with no Close date: {len(rows)}")
    print(f"  with a status-change note:            {len(found)}")
    print(f"  with none (keep the created-date fallback): {len(missing)}")
    print(f"  stream unreadable:                    {len(unread)}")
    print(f"Oldest note read: {oldest or 'none'}\n")
    for line in done:
        print("  " + line)
    if missing:
        print("\nNo status-change note (left empty):")
        for row in missing:
            print(f"  {_label(row)} - created {str(row.get('createdAt') or '')[:10]}")
    for title, lines in (("\nStream unreadable:", unread), ("\nFAILED:", failed)):
        if lines:
            print(title)
            for line in lines:
                print("  " + line)
    return 1 if failed else 0


def _label(row: dict[str, Any]) -> str:
    return f"{row.get('name') or '(no name)'} [{row.get('id')}] {row.get(DEFAULT_STATUS_FIELD) or ''}".rstrip()


async def write(client: Any, row: dict[str, Any], day: str, apply: bool,
                done: list[str], failed: list[str]) -> None:
    label = _label(row)
    if not apply:
        done.append(f"WOULD set {label}: closeDate <- {day}")
        return
    try:
        now = await client.get(ENGAGEMENT, row["id"], select=f"id,{CLOSE_FIELD}")
        if (now or {}).get(CLOSE_FIELD):
            done.append(f"skipped {label}: a close date was set meanwhile ({now[CLOSE_FIELD]})")
            return
        await client.update(ENGAGEMENT, row["id"], {CLOSE_FIELD: day})
        back = await client.get(ENGAGEMENT, row["id"], select=f"id,{CLOSE_FIELD}")
        if (back or {}).get(CLOSE_FIELD) != day:
            failed.append(f"{label}: read-back is {(back or {}).get(CLOSE_FIELD)!r}, wanted {day}")
        else:
            done.append(f"set {label}: closeDate <- {day} - read back OK")
    except EspoError as exc:
        failed.append(f"{label}: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Backfill closed engagements' close dates from the CRM's history.")
    ap.add_argument("--apply", action="store_true", help="write (default is a dry run)")
    ap.add_argument("--url", default=os.environ.get("ESPO_BASE_URL"))
    ap.add_argument("--key", default=os.environ.get("ESPO_API_KEY"))
    args = ap.parse_args()
    url, key = args.url, args.key
    if not (url and key):
        s = get_settings()
        url, key = url or s.espo_base_url, key or s.espo_api_key
    if not (url and key):
        print("No CRM address or key (ESPO_BASE_URL / ESPO_API_KEY).", file=sys.stderr)
        return 2
    print(f"CRM:  {url}")
    print(f"Mode: {'APPLY' if args.apply else 'DRY RUN - nothing will change'}\n")
    client = EspoClient(url, key, 30)
    try:
        return asyncio.run(run(client, apply=args.apply))
    except EspoError as exc:
        print(f"Could not complete: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
