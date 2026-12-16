"""Read-only census of a training system's CRM: every record type, counted and copied.

Topic 142 (``prds/142-association-baseline-plan.md``, ruling AB1; repair R5 of
``prds/142-association-baseline/clean-night-run-sheet.md``). This is the
census script of 12-16-26, brought into the repository from the temporary
folder it was written in. Steps (a) and (l) of the clean night run it.

**It only reads.** Every request is an HTTP GET, issued in one place
(:func:`_get`); nothing in this file creates, changes or deletes a record. It
runs under the applications' own CRM key, never the administrator sign-in, so
it reads what the applications may read: attachments, documents, roles, the
API users and deleted rows are not in it.

What it does:

* Reads the CRM's list of record types, and adds a fixed list of built-in
  types that list may leave out.
* For each type, reads every record, 200 at a time, oldest first.
* Prints one line per type: how many records, how many were made since
  ``--since``, how many older ones were changed since ``--since``, and the
  CRM's refusal where it refused the type. **No record's content is printed.**
* Writes each type's records to ``--out`` as one JSON file, and the counts as
  ``summary.json``, for a person to read afterwards.

**The copy holds real people's names and addresses.** ``--out`` is therefore
required, must be outside this repository (the repository is public), and is
refused when it is inside it. Keep it outside Dropbox too.

Where it may run: only against the two training systems of ``targets.py``, by
exact host name. A chapter's production CRM is refused before any request.

    uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env \\
      --out ~/work/142-census-private/census-evening --since "2026-12-08 02:46:17"

No credential is in this file and none is printed: the key is read from the
credential file by ``targets.api_connection`` and sent as a request header.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets  # noqa: E402  (puts the repository and scripts/ on the path)

ROOT = Path(__file__).resolve().parent.parent.parent

#: EspoCRM's ``recordListMaxSizeLimit``: a larger page is refused, not cut.
PAGE = 200
#: Above this many records only the fields below are read, to keep the copy small.
BIG = 3000
BIG_SELECT = "id,name,createdAt,modifiedAt,createdById,createdByName,modifiedById,modifiedByName"
#: A stop for a type that never ends, so a run cannot go on for ever.
MAX_OFFSET = 80000

#: Built-in record types read as well as those the CRM's own list names.
EXTRA_TYPES: tuple[str, ...] = (
    "Document", "Email", "Role", "Lead", "Campaign", "Opportunity", "Case", "Task", "Meeting",
    "Call", "CGrant", "CGrantApplication", "CRating", "AuthLogRecord", "AuthToken", "ApiUser",
    "Portal", "Import", "ScheduledJob", "Webhook", "Template", "TargetList",
    "KnowledgeBaseArticle", "DocumentFolder", "EmailAddress", "PhoneNumber",
)
#: Never read: one row per request the applications make, so it is very large
#: and tells the census nothing about the records.
SKIPPED_TYPES: frozenset[str] = frozenset({"ActionHistoryRecord"})

SINCE_FORMAT = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


def out_refusal(out: Path) -> Optional[str]:
    """Why ``out`` may not hold the copy, or None when it may."""
    resolved = out.expanduser().resolve()
    if resolved == ROOT or ROOT in resolved.parents:
        return (f"REFUSING: {resolved} is inside this repository, which is public. The copy "
                "names real people. Give --out a folder outside it.")
    return None


def _get(http: Any, url: str, params: dict[str, Any]) -> Any:
    """The ONE request this script issues: an HTTP GET."""
    return http.get(url, params=params)


def _refusal_words(response: Any) -> str:
    reason = (response.headers.get("x-status-reason") or "").strip()
    return f"{response.status_code} {reason}".strip()


def record_types(http: Any, api: str) -> list[str]:
    """Every record type to read: the CRM's own list, then the fixed extras."""
    response = _get(http, f"{api}/Metadata", {"key": "scopes"})
    scopes = response.json() if response.status_code == 200 and response.content else {}
    named = sorted(k for k, v in scopes.items() if isinstance(v, dict) and v.get("entity"))
    types = [t for t in named if t not in SKIPPED_TYPES]
    return types + [t for t in EXTRA_TYPES if t not in types]


def read_type(http: Any, api: str, entity: str) -> tuple[Optional[int], list[dict], Optional[str]]:
    """(the CRM's total, every record read, the refusal or failure if any)."""
    rows: list[dict] = []
    try:
        first = _get(http, f"{api}/{entity}", {"maxSize": 1, "offset": 0})
        if first.status_code != 200:
            return None, rows, _refusal_words(first)
        total = first.json().get("total")
        big = total is not None and total > BIG
        offset = 0
        while True:
            params: dict[str, Any] = {"maxSize": PAGE, "offset": offset,
                                      "orderBy": "createdAt", "order": "asc"}
            if big:
                params["select"] = BIG_SELECT
            page = _get(http, f"{api}/{entity}", params)
            if page.status_code != 200:
                return total, rows, f"{_refusal_words(page)} at offset {offset}"
            got = page.json().get("list") or []
            rows += got
            offset += PAGE
            if len(got) < PAGE or offset > MAX_OFFSET:
                return total, rows, None
    except Exception as exc:  # noqa: BLE001 — one type's failure never ends the census
        # The kind of failure only: a message could repeat a request's address.
        return None, rows, type(exc).__name__


def counts_since(rows: list[dict], since: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    """(made since, older but changed since); (None, None) without ``since``.
    The CRM's dates are ``YYYY-MM-DD HH:MM:SS`` in UTC, which sort as text."""
    if not since:
        return None, None
    made = sum(1 for r in rows if (r.get("createdAt") or "") >= since)
    changed = sum(1 for r in rows if (r.get("createdAt") or "") < since
                  and (r.get("modifiedAt") or "") >= since)
    return made, changed


def census(http: Any, api: str, out: Path, since: Optional[str], say=print) -> dict[str, dict]:
    """Read every type, write the copy to ``out``, print one line per type."""
    out.mkdir(parents=True, exist_ok=True)
    summary: dict[str, dict] = {}
    say(f"{'record type':30} {'total':>7} {'made since':>11} {'changed since':>14}  note")
    for entity in record_types(http, api):
        started = time.time()
        total, rows, error = read_type(http, api, entity)
        made, changed = counts_since(rows, since)
        summary[entity] = {"total": total, "read": len(rows), "madeSince": made,
                           "changedSince": changed, "error": error,
                           "seconds": round(time.time() - started, 1)}
        (out / f"{entity}.json").write_text(json.dumps(rows), encoding="utf-8")
        (out / "summary.json").write_text(json.dumps(
            {"since": since, "types": summary}, indent=1), encoding="utf-8")

        def cell(value: Optional[int]) -> str:
            return "-" if value is None else str(value)

        say(f"{entity:30} {cell(total):>7} {cell(made):>11} {cell(changed):>14}  {error or ''}")
    return summary


def main(argv: Optional[list[str]] = None, *, http: Any = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    targets.add_env_file_argument(parser)
    parser.add_argument("--out", required=True,
                        help="folder for the copy; must be outside this repository")
    parser.add_argument("--since", default=None, metavar='"YYYY-MM-DD HH:MM:SS"',
                        help="count what was made, and what was changed, since this time (UTC)")
    args = parser.parse_args(argv)

    if args.since and not SINCE_FORMAT.match(args.since):
        print(f'REFUSING: --since must read "YYYY-MM-DD HH:MM:SS" (UTC); got {args.since!r}.')
        return 2
    out = Path(args.out)
    why = out_refusal(out)
    if why:
        print(why)
        return 2
    base, api_key, timeout = targets.api_connection(args.env_file)
    target = targets.resolve(base)
    if target is None:
        print(targets.refusal(base))
        return 2

    own = http is None
    if own:
        import httpx

        http = httpx.Client(headers={"X-Api-Key": api_key}, timeout=max(timeout, 60))
    try:
        print(f"{target.label}: {base}")
        print("READ ONLY: GET requests under the applications' own CRM key. Nothing is changed.")
        print(f"The copy goes to {out.expanduser().resolve()}. It names real people.\n")
        summary = census(http, base.rstrip("/") + "/api/v1", out.expanduser().resolve(), args.since)
    finally:
        if own:
            http.close()
    refused = sum(1 for v in summary.values() if v["error"])
    print(f"\n{len(summary)} record type(s) read; {refused} refused or failed (named above).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
