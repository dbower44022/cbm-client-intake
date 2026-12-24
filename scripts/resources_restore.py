"""Bring the files of Resources back from the backup copy, and prove every one
(#158, task 5, ruling RD3).

**Restore the database first.** The records say which files there are, where
each belongs and what its fingerprint is; this script reads them and changes
none. The whole order: ``DEPLOYMENT.md`` § *Resources: the backup copy and the
restore*.

Run in the central deployment's console (component ``delivery-worker``, which
holds the backup key), dry run first:

    python scripts/resources_restore.py --bucket <bucket to fill>
    python scripts/resources_restore.py --bucket <bucket to fill> --apply

The dry run reads the records and the two lists of files, and writes nothing.
With ``--apply`` each file that passed its check is copied into the bucket
under its own name, read back whole and held to its fingerprint; then one file
of each type is opened by a link, as a browser would.

It fills an empty bucket only. For a bucket that holds files, to go on after an
interruption for example, say so with ``--not-empty "this bucket already holds
files"``. Nothing in the bucket is overwritten or deleted either way: a file
already at its place is checked and left.

The key of the bucket to fill is the one in System Settings (*Resources file
storage*). ``--ask-key`` asks for another instead, for a bucket that key does
not open. No key and no link is ever printed.

Exit code: 0 every file is there and proved, 1 some are not, 2 it did not run.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import logging
import sys
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from central.resources import backup  # noqa: E402
from central.resources.files import PROBE_KEY, Storage, StorageError, reading_seconds  # noqa: E402

NOT_EMPTY = "this bucket already holds files"


def size(n: int) -> str:
    return f"{n / 1e9:.2f} GB" if n >= 1e8 else f"{n / 1e6:.2f} MB"


async def name_of(records: Any, f: dict[str, Any]) -> str:
    resource = await records.get("resource", f["resource_id"])
    return f"{(resource or {}).get('title') or 'Untitled'} ({f['role']}, file {f['id']}, at {f['storage_key']})"


async def opens(target: Storage, http: httpx.AsyncClient, settings: Any, f: dict[str, Any], name: str) -> bool:
    """Open one file as a browser does: by a link, with no key."""
    kind = f["content_type"]
    link = await target.reading_link(f["storage_key"], name=name, content_type=kind,
                                     seconds=reading_seconds(settings, kind))
    start = await target.read(f["storage_key"], 0, 1024)
    try:
        r = await http.get(link.url, headers={"range": "bytes=0-1023"}, timeout=60.0)
    except httpx.HTTPError:   # its words can carry the link
        return False
    return r.status_code == 206 and r.content == start and r.headers.get("content-type", "") == kind


async def restore(settings: Any, records: Any, second: Optional[Storage], target: Optional[Storage], *,
                  apply: bool, not_empty: str = "", http: Optional[httpx.AsyncClient] = None,
                  out: Any = sys.stdout) -> int:
    def say(text: str = "") -> None:
        print(text, file=out, flush=True)

    if records is None or second is None or target is None:
        what = ("the database" if records is None else "the backup copy (its four settings)" if second is None
                else "the storage of the bucket to fill (its region and key)")
        say(f"Not run: {what} is not set.")
        return 2
    wanted = await records.find("file", state="passed")
    try:
        copies, there = await second.listing(), await target.listing()
    except StorageError as exc:
        say(f"Not run: {exc}")
        return 2
    for listed in (copies, there):
        listed.pop(PROBE_KEY, None)
    places = {f["storage_key"] for f in wanted}
    say(f"Records: {len(wanted)} files that passed their check, {size(sum(f['size'] for f in wanted))}.")
    say(f"Backup copy ({second.bucket}): {len(places & set(copies))} of them, and "
        f"{len(set(copies) - places)} that no record names, which are left alone.")
    for f in wanted:
        if not backup.same(copies.get(f["storage_key"]), f):
            state = "has a copy that looks different" if f["storage_key"] in copies else "HAS NO COPY"
            say(f"- {await name_of(records, f)} {state}")
    say(f"Bucket to fill ({target.bucket}): "
        + (f"it already holds {len(there)} files." if there else "it is empty."))
    if not wanted:
        say("Nothing to restore: the records name no file. Restore the database first.")
        return 2
    if there and not_empty != NOT_EMPTY:
        say(f"This bucket is refused, because it is not empty. To fill it all the same, add: "
            f"--not-empty \"{NOT_EMPTY}\". Files in it are never overwritten.")
        return 2
    if not apply:
        say("Dry run: nothing was written. Add --apply to restore.")
        return 0

    good, sent, bad, shown = 0, 0, [], {}
    for f in wanted:
        try:
            sent += await backup.settle(second, target, f)
        except StorageError as exc:
            bad.append(f)
            say(f"FAIL  {await name_of(records, f)}: {exc}")
            continue
        good += 1
        shown.setdefault(f["content_type"], f)
        if good % 25 == 0:
            say(f"… {good} proved")
    say(f"{good} of {len(wanted)} files are in the bucket and every byte of them is proved; {sent} were "
        "copied now.")
    client = http or httpx.AsyncClient()
    try:
        for kind, f in sorted(shown.items()):
            try:
                ok = await opens(target, client, settings, f, "restored")
            except StorageError:
                ok = False
            say(f"{'pass' if ok else 'FAIL'}  a file of the type {kind} opens by a link")
            if not ok:
                bad.append(f)
    finally:
        if http is None:
            await client.aclose()
    say("The restore is NOT complete." if bad else "The restore is complete.")
    return 1 if bad else 0


async def run(settings: Any, args: argparse.Namespace, key_id: str, secret: str) -> int:
    from central.resources.store import resource_store
    from core.espo import close_shared_http
    from core.store import dispose_shared_engines

    try:
        region = args.region.strip() or settings.resources_storage_region.strip()
        try:
            second = backup.copies(settings)
            target = Storage(region=region, bucket=args.bucket.strip(), key_id=key_id, secret=secret)
        except StorageError as exc:
            print(f"Not run: {exc}")
            return 2
        return await restore(settings, resource_store(settings), second, target, apply=args.apply,
                             not_empty=args.not_empty)
    finally:
        await close_shared_http()
        await dispose_shared_engines()


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Restore the files of Resources from the backup copy and prove "
                                            "every one. A dry run unless --apply is given.")
    p.add_argument("--bucket", required=True, help="The bucket to fill, by name.")
    p.add_argument("--region", default="", help="Its region. Default: the one in System Settings.")
    p.add_argument("--ask-key", action="store_true", help="Ask for that bucket's key, instead of the one set.")
    p.add_argument("--not-empty", default="", metavar="WORDS",
                   help=f"To fill a bucket that holds files: \"{NOT_EMPTY}\".")
    p.add_argument("--apply", action="store_true", help="Restore. Without it, a dry run.")
    args = p.parse_args(argv)
    # httpx logs every address it asks for, signed links included.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.CRITICAL)
    from central.bootstrap import load_stored_settings
    from core.config import get_settings

    load_stored_settings()
    settings = get_settings()
    if args.ask_key:
        key_id, secret = getpass.getpass("Access key: ").strip(), getpass.getpass("Secret key: ").strip()
    else:
        key_id, secret = settings.resources_storage_key_id.strip(), settings.resources_storage_secret.strip()
    return asyncio.run(run(settings, args, key_id, secret))


if __name__ == "__main__":
    raise SystemExit(main())
