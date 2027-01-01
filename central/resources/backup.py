"""The second copy of every resource file, at another provider (#158, task 5,
ruling RD3).

Every night the worker compares the records with the list of the copies and
sends what is not there (:func:`run`). The store that holds the copies is
:class:`Copies`: it can add a file, read one and list them, and has no way to
delete or to replace one. Its key cannot delete either.

* **Only a file whose state is** ``passed`` **is copied**, under the name it has
  in the main storage, so its record says where its copy is.
* **A copy counts only when it was read back whole** and its fingerprint is the
  record's (:func:`prove`). What a store answers to an upload proves nothing.
  ``backed_up_at`` on the record is the time of that proof.
* **A wrong file is never sent**: the last piece is held back until the
  fingerprint of the whole is right (:func:`_sound`), so the store never keeps
  one under a name that cannot be used again.
* Each file is looked at before anything is sent, so a pass cut off anywhere
  goes on the next night. ``scripts/resources_restore.py`` brings the files
  back with the same functions.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from contextlib import aclosing
from datetime import timedelta
from typing import Any, AsyncIterator, Awaitable, Callable, Mapping, Optional

import httpx

from . import service
from .files import (_BUCKET, Storage, StorageChanged, StorageError, StorageForbidden, StorageNotFound,
                    StoredFile, storage)
from .store import now_utc, resource_store

log = logging.getLogger("cbm_intake.resources")

#: The provider's address, as its console shows it, with or without https://.
_ADDRESS = re.compile(r"(?:https://)?(s3\.([a-z0-9-]+)(?:\.[a-z0-9-]+)+)/?")
#: One file, sent and read back. Then the next has its turn.
FILE_TIME = timedelta(hours=2)
#: The waits before a second and a third try, in seconds.
WAITS = (5, 30)
#: So many files in a row that could not be sent: the provider is down.
GIVE_UP = 5
#: How many files an alert names.
NAMED = 5


class Wrong(StorageError):
    """The file at that place is not the one on the record."""


class Unsound(StorageError):
    """The file to copy is not the one on the record, or is not there."""


class Copies(Storage):
    """The bucket at the second provider. It is written to and never cleaned."""

    def __init__(self, *, endpoint: str, bucket: str, key_id: str, secret: str,
                 http: Optional[httpx.AsyncClient] = None,
                 clock: Callable[[], float] = time.time) -> None:
        address = _ADDRESS.fullmatch(endpoint or "")
        if not address:
            raise StorageError("The backup copy's address is not one such as "
                               "https://s3.us-east-005.backblazeb2.com.")
        if not _BUCKET.fullmatch(bucket or ""):
            raise StorageError("The backup copy's bucket is not a bucket name.")
        if not (key_id and secret):
            raise StorageError("The backup copy's key is not set.")
        self.region, self.bucket = address[2], bucket
        self.host = f"{bucket}.{address[1]}"
        self._sign = {"key_id": key_id, "secret": secret, "region": self.region, "host": self.host}
        self._http = http
        self._clock = clock

    async def _never(self, *args: Any, **kw: Any) -> Any:
        raise NotImplementedError("the backup copy is only added to and read")

    delete = move = write = upload_link = reading_link = _never

    async def _stat_or_none(self, key: str) -> Optional[StoredFile]:
        """This provider answers 403, not 404, for a file that is not there
        (seen 01-01-27 with a key that may list, read and write). So after a
        403 the list is asked for that one key. Only a list that was given and
        does not hold the key means "not there"; otherwise the refusal stands."""
        try:
            return await super()._stat_or_none(key)
        except StorageForbidden as refused:
            try:
                listed = await self.listing(key)
            except StorageError:
                raise refused from None
            if key in listed:
                raise
            return None


def copies(settings: Any, **kw: Any) -> Optional[Copies]:
    """The second provider's bucket, or None while any of its settings is empty."""
    values = {"endpoint": settings.resources_backup_endpoint.strip(),
              "bucket": settings.resources_backup_bucket.strip(),
              "key_id": settings.resources_backup_key_id.strip(),
              "secret": settings.resources_backup_secret.strip()}
    return Copies(**values, **kw) if all(values.values()) else None


def switched_on(settings: Any) -> bool:
    return bool(settings.central_services and settings.central_resources and all(
        getattr(settings, f"resources_backup_{k}").strip() for k in ("endpoint", "bucket", "key_id", "secret")))


# --- one file ---------------------------------------------------------------------------------


async def _sound(source: Storage, f: Mapping[str, Any]) -> AsyncIterator[bytes]:
    """The file's pieces, the last one only once the whole is known to be right."""
    sha, seen, held = hashlib.sha256(), 0, b""
    try:
        async with aclosing(source.stream(f["storage_key"])) as pieces:
            async for piece in pieces:
                await asyncio.to_thread(sha.update, piece)
                seen += len(piece)
                if seen > f["size"]:
                    break
                if held:
                    yield held
                held = piece
    except StorageNotFound:
        raise Unsound("The file to copy is not there.") from None
    if seen != f["size"] or sha.hexdigest() != f["sha256"]:
        raise Unsound("The file to copy is not the one that was checked.")
    yield held


async def prove(store: Storage, f: Mapping[str, Any]) -> None:
    """Read the file at its place, whole, and hold it to its record."""
    try:
        sha = await service._through(store, f["storage_key"], f["size"], lambda piece: None)
    except StorageChanged:
        sha = ""
    if sha != f["sha256"]:
        raise Wrong("The file there is not the one on the record.")


async def copy(source: Storage, target: Storage, f: Mapping[str, Any]) -> bool:
    """Put one file at its place in ``target``, unless it is there, and prove
    it. True when it was sent now. A wrong file there is left as it is."""
    if not (f["storage_key"] and f["sha256"] and f["size"]):
        raise Unsound("Its record has no fingerprint or no place.")
    there = await target._stat_or_none(f["storage_key"])
    if there is None:
        async with aclosing(_sound(source, f)) as pieces:
            await target.fill(f["storage_key"], pieces, size=f["size"], sha256=f["sha256"],
                              content_type=f["content_type"])
    elif there.size != f["size"]:
        raise Wrong("The file there has another size than the one on the record.")
    await prove(target, f)
    return there is None


async def settle(source: Storage, target: Storage, f: Mapping[str, Any]) -> bool:
    """:func:`copy`, tried again while a store is busy or unreachable."""
    for wait in (*WAITS, None):
        try:
            async with asyncio.timeout(FILE_TIME.total_seconds()):
                return await copy(source, target, f)
        except (Wrong, Unsound):
            raise
        except TimeoutError:
            raise StorageError("The file took too long to copy.") from None
        except StorageError:
            if wait is None:
                raise
        await asyncio.sleep(wait)
    raise AssertionError("unreachable")  # pragma: no cover


def same(found: Optional[StoredFile], f: Mapping[str, Any]) -> bool:
    """Whether the list alone shows the copy that was proved: its size and its
    mark (*etag*), which both providers make from the contents. A copy whose
    mark differs is read again instead, so a mark is never the proof."""
    return found is not None and (found.size, found.etag) == (f["size"], f["etag"])


# --- the nightly pass -------------------------------------------------------------------------


async def run(records: Any, main: Storage, second: Copies, *, tell: Callable[[str], Awaitable[None]],
              on: Callable[[], bool] = lambda: True) -> dict[str, int]:
    """One night's pass. Whatever is wrong is told once, in one message, at the
    end. ``on`` is asked before each file."""
    done = {"copied": 0, "proved": 0, "missing": 0, "wrong": 0, "failed": 0}
    lines: list[str] = []
    stopped: list[str] = []
    try:
        listed = await second.listing()
    except StorageError as exc:
        await tell(f"Resources: tonight's backup copy did not run. {exc}\nIt is tried again tomorrow night. "
                   "If this comes again, check the four settings under Resources backup copy.")
        return {**done, "failed": 1}

    async def note(kind: str, f: Mapping[str, Any], words: str) -> None:
        done[kind] += 1
        resource = await records.get("resource", f["resource_id"])
        lines.append(f"- {(resource or {}).get('title') or 'Untitled'} (file {f['id']}): {words}")

    down = 0
    for f in await records.find("file", state="passed"):
        if not on():
            break
        found = listed.get(f["storage_key"])
        if f["backed_up_at"] is not None and same(found, f):
            continue
        # A file replaced since the list was read has nothing to copy any more.
        held = {"state": "passed", "storage_key": f["storage_key"]}
        if not await records.find("file", id=f["id"], **held):
            continue
        lost = f["backed_up_at"] is not None and found is None
        try:
            sent = await settle(main, second, f)
        except StorageError as exc:
            if not await records.find("file", id=f["id"], **held):
                continue
            if lost or isinstance(exc, Wrong):   # the record no longer claims a copy
                await records.change("file", f["id"], {"backed_up_at": None}, **held)
            if isinstance(exc, Wrong):
                await note("wrong", f, "its copy is wrong. It is left as it is.")
            else:
                await note("missing" if lost else "failed", f,
                           f"{'its copy was gone, and it' if lost else 'it'} could not be copied. {exc}")
            down = 0 if isinstance(exc, (Wrong, Unsound)) else down + 1
            if down == GIVE_UP:
                stopped = ["The pass stopped there; the rest is tried tomorrow night."]
                break
            continue
        down = 0
        done["copied" if sent else "proved"] += 1
        await records.change("file", f["id"], {"backed_up_at": now_utc()}, **held)
        if lost:
            await note("missing", f, "its copy was gone. A new one was made and proved.")
    if lines:
        more = len(lines) - NAMED
        await tell("\n".join([
            "Resources: the backup copy of the files needs attention.", *lines[:NAMED],
            *([f"…and {more} more."] if more > 0 else []), *stopped,
            "What to do: DEPLOYMENT.md, \"Resources: the backup copy and the restore\"."]))
    return done


async def nightly(settings: Any, *, on: Callable[[], bool]) -> None:
    """The worker's pass. It never raises, and no words it logs or sends hold a
    key or a link."""
    from core.monitoring import send_alert

    async def tell(text: str) -> None:
        await send_alert(settings, f"{text}\nSystem: {settings.app_base_url or settings.environment}")

    try:
        records, main, second = resource_store(settings), storage(settings), copies(settings)
        if records is None or main is None or second is None:
            log.warning("resources backup: not run, the main storage or the database is not set")
            return
        log.info("resources backup: %s", await run(records, main, second, tell=tell, on=on))
    except Exception as exc:  # noqa: BLE001 — never crashes the worker
        words = str(exc) if isinstance(exc, StorageError) else f"({type(exc).__name__})"
        await tell(f"Resources: tonight's backup copy did not finish. {words}")
