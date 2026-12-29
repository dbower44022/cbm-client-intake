"""Put back the conversations an AI-summary FAILURE marked "Uncertain" (#163).

Before the repair, a failed call to Anthropic (no credit, a rate limit, an
outage, a wrong key) wrote two fields, ``conversationStatus`` = Uncertain and
``summarizedAt``, and nothing else. A real answer has always written the
summary, the action items and the key topics in the same save. So:

* Uncertain, ``summarizedAt`` set, and all three texts empty: a failure.
* Uncertain with a summary: NOT touched. Almost all are real answers. A
  conversation summarised once, then re-opened by a new message and failed,
  looks the same and cannot be told apart; it puts itself right at the next
  message.

The rule rests on the CRM storing the texts. If any Open or Closed
conversation has ``summarizedAt`` set and no summary, the CRM is dropping them
and the rule proves nothing, so the script stops.

Putting one back empties ``summarizedAt`` and sets the status to Open, the
value every conversation starts with. The worker then summarises it, at the
cost of one call each. Run it only where the repaired worker is deployed.

Default is a READ-ONLY count; ``--apply`` writes. The CRM is
``ESPO_BASE_URL`` / ``ESPO_API_KEY`` from the environment, as in the
application's own containers.

    uv run python scripts/reset_failed_summaries.py            # count only
    uv run python scripts/reset_failed_summaries.py --apply    # put them back
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from comms.crm import CONVERSATION  # noqa: E402
from core.espo import EspoClient, EspoError  # noqa: E402

PAGE = 200
FIELDS = "name,conversationStatus,summarizedAt,summary,actionItems,keyTopics"
TEXTS = ("summary", "actionItems", "keyTopics")


def is_failure(row: dict[str, Any]) -> bool:
    return (row.get("conversationStatus") == "Uncertain" and bool(row.get("summarizedAt"))
            and not any((row.get(f) or "").strip() for f in TEXTS))


async def summarised(client: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    while True:
        data = await client.list(
            CONVERSATION, select=FIELDS,
            where=[{"type": "isNotNull", "attribute": "summarizedAt"}],
            order_by="createdAt", order="asc", max_size=PAGE, offset=len(rows))
        page = data.get("list") or []
        rows += page
        if len(page) < PAGE:
            return rows


async def run(client: Any, *, apply: bool, out: Any = print) -> int:
    """Returns the exit code."""
    rows = await summarised(client)
    failed = [r for r in rows if is_failure(r)]
    uncertain = [r for r in rows if r.get("conversationStatus") == "Uncertain"]
    dropped = [r for r in rows if r.get("conversationStatus") != "Uncertain"
               and not (r.get("summary") or "").strip()]
    out(f"Conversations marked summarised:        {len(rows)}")
    out(f"  Uncertain, with a summary (left):     {len(uncertain) - len(failed)}")
    out(f"  Uncertain, marked by a failure:       {len(failed)}")
    if dropped:
        out(f"STOPPED: {len(dropped)} Open or Closed conversations have no summary either, so an "
            "empty summary does not prove a failure on this CRM. Nothing was changed.")
        return 2
    if not apply:
        out("Read only: nothing was changed. --apply puts the failures back.")
        return 0
    done = errors = 0
    for r in failed:
        try:
            # Read again: the worker or a new message may have changed it.
            if not is_failure(await client.get(CONVERSATION, r["id"], select=FIELDS)):
                continue
            await client.update(CONVERSATION, r["id"],
                                {"summarizedAt": None, "conversationStatus": "Open"})
            done += 1
        except EspoError as exc:
            errors += 1
            out(f"  {r['id']}: {exc}")
    out(f"Put back: {done}. Errors: {errors}.")
    return 1 if errors else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="write; without it, count only")
    args = ap.parse_args()
    base, key = os.environ.get("ESPO_BASE_URL", ""), os.environ.get("ESPO_API_KEY", "")
    if not (base and key):
        print("ESPO_BASE_URL and ESPO_API_KEY are not set in this environment.")
        return 2
    print(f"CRM: {base}")
    return asyncio.run(run(EspoClient(base, key, 30), apply=args.apply))


if __name__ == "__main__":
    raise SystemExit(main())
