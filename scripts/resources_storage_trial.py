"""The trial ruling RD1 asks for: does a file open only through a link that
expires? (#158, task 2; prds/158-resources-design-plan.md)

Run in the central deployment's console (the web component), dry run first:

    python scripts/resources_storage_trial.py --bucket <test bucket>
    python scripts/resources_storage_trial.py --bucket <test bucket> --apply

The dry run contacts nothing: it says what is set and lists the checks. With
``--apply`` the script writes a few small files of its own to the test bucket,
runs every check, prints *pass* or *fail* for each, and deletes its files. The
bucket's name must contain "test", so the trial cannot run on another bucket.

The region and the key come from System Settings (*Resources file storage*), or
from ``RESOURCES_STORAGE_REGION``, ``RESOURCES_STORAGE_KEY_ID`` and
``RESOURCES_STORAGE_SECRET``. The script never prints a key or a link.

Before it: the bucket is made, private, and its CORS rule allows PUT from this
chapter's address with the headers content-type and x-amz-acl. Steps, and
Doug's go for each: ``prds/158-resources-rollout.md``.

Exit code: 0 every check passed, 1 a check failed, 2 the trial could not run.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import logging
import os
import sys
import time
import uuid
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from central.resources import files  # noqa: E402
from central.resources.files import PROBE_KEY, TYPES, VIDEO, Storage, StorageError  # noqa: E402

#: An address no chapter has.
STRANGER = "https://not-a-chapter.example.com"
LINK_SECONDS = 10
#: How much later than its end a link is tried, and how much longer it is
#: watched when it still opens.
GRACE_SECONDS = 5
LATE_SECONDS = 60
VIDEO_BYTES = 1024 * 1024
PDF = TYPES["pdf"]
NAME = 'Año "plan" 2026.pdf'

CHECKS = (
    ("private", "The bucket cannot be read or listed without a link"),
    ("upload", "A file is uploaded by its upload link"),
    ("size", "The upload link refuses a file of another size"),
    ("type", "The upload link refuses a file of another type"),
    ("public", "The upload link refuses an upload that would make the file public"),
    ("copy", "The upload link cannot be used to copy another file in the bucket"),
    ("plain", "The file's plain address is refused"),
    ("opens", "The reading link opens the file, whole and under its title"),
    ("one", "The reading link cannot upload, and the upload link cannot read"),
    ("altered", "A link changed to last longer is refused"),
    ("expires", "The reading link is refused after it expires"),
    ("upload-expires", "The upload link is refused after it expires"),
    ("seek", "A video can be moved forward and back (parts are served in any order)"),
    ("move", "A checked file is moved, and is gone from its old place"),
    ("replaced", "A file replaced after its check is not moved"),
    ("origin", "A browser may upload from the chapter's address"),
    ("stranger", "A browser may not upload from another address"),
)

BACK_TO_DOUG = (
    "STOP: a link does not expire as described. Rulings RD1 and RD2 go back to Doug, and nothing "
    "more of Resources is built on this storage until he has ruled.")


class Failed(Exception):
    """A check failed; the words say how."""


def need(true: Any, words: str) -> None:
    if not true:
        raise Failed(words)


def refused(r: httpx.Response) -> bool:
    return r.status_code in (400, 401, 403)


class Trial:
    def __init__(self, store: Storage, http: httpx.AsyncClient, origin: str, *,
                 out: Any = sys.stdout,
                 sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep) -> None:
        self.store, self.http, self.origin, self.out, self.sleep = store, http, origin, out, sleep
        self.mine: list[str] = [PROBE_KEY]
        self.expired_ok: dict[str, bool] = {}
        self.body = b"%PDF-1.7\n" + os.urandom(2000)
        self.pdf = ""

    def say(self, text: str = "") -> None:
        print(text, file=self.out)

    def key(self) -> str:
        """A new place for a trial file, remembered before anything is sent."""
        self.mine.append(files.incoming_key())
        return self.mine[-1]

    async def call(self, method: str, url: str, headers: Optional[dict[str, str]] = None,
                   body: Optional[bytes] = None) -> httpx.Response:
        """A request as a browser makes it: a link, and no key."""
        try:
            return await self.http.request(method, url, headers=headers, content=body, timeout=60.0)
        except httpx.HTTPError as exc:
            # Never the message: it can carry the link.
            raise Failed(f"the storage could not be reached ({type(exc).__name__})") from None

    async def link(self, key: str, size: int, content_type: str = PDF, seconds: int = 300):
        return await self.store.upload_link(key, size=size, content_type=content_type,
                                            limit=50 * 1024 * 1024, seconds=seconds)

    async def refuses(self, what: str, change: dict[str, str], body: bytes) -> None:
        """An upload that differs from what its link was signed for is refused."""
        key = self.key()
        link = await self.link(key, len(self.body))
        r = await self.call("PUT", link.url, {**link.headers, **change}, body)
        need(refused(r), f"{what} was not refused (answer {r.status_code})")

    # -- the checks, in CHECKS' order

    async def check_private(self) -> None:
        await self.store.ensure_private(again=True)

    async def check_upload(self) -> None:
        key = self.key()
        link = await self.link(key, len(self.body))
        r = await self.call("PUT", link.url, dict(link.headers), self.body)
        need(r.status_code == 200, f"the upload was answered {r.status_code}")
        there = await self.store.stat(key)
        need(there.size == len(self.body), "the stored file has another size")
        need(there.content_type == PDF, "the stored file has another type")
        self.pdf = key

    async def check_size(self) -> None:
        await self.refuses("a larger file", {}, self.body + b"more")

    async def check_type(self) -> None:
        await self.refuses("a web page", {"content-type": "text/html"}, self.body)

    async def check_public(self) -> None:
        await self.refuses("a public file", {"x-amz-acl": "public-read"}, self.body)

    async def check_copy(self) -> None:
        source = f"/{self.store.bucket}/{self.need_pdf()}"
        await self.refuses("a copy", {"x-amz-copy-source": source}, self.body)

    def need_pdf(self) -> str:
        need(self.pdf, "not tried: no file was uploaded")
        return self.pdf

    async def check_plain(self) -> None:
        r = await self.call("GET", f"https://{self.store.host}/{self.need_pdf()}")
        need(refused(r), f"the plain address was answered {r.status_code}")

    async def reading(self, seconds: int = 300, key: str = "", **kw: Any):
        return await self.store.reading_link(key or self.need_pdf(), seconds=seconds,
                                             **{"name": NAME, "content_type": PDF, **kw})

    async def check_opens(self) -> None:
        link = await self.reading()
        r = await self.call("GET", link.url)
        need(r.status_code == 200, f"the link was answered {r.status_code}")
        need(r.content == self.body, "the file that opened is not the one uploaded")
        need(r.headers.get("content-disposition") == files.disposition(NAME),
             "the storage did not pass on the title to save the file under")
        need(r.headers.get("content-type") == PDF, "the storage did not pass on the file's type")

    async def check_one(self) -> None:
        r = await self.call("PUT", (await self.reading()).url, None, b"replaced")
        need(refused(r), f"an upload by the reading link was answered {r.status_code}")
        r = await self.call("GET", (await self.link(self.need_pdf(), len(self.body))).url)
        need(refused(r), f"reading by the upload link was answered {r.status_code}")

    async def check_altered(self) -> None:
        url = (await self.reading(LINK_SECONDS)).url
        longer = url.replace(f"X-Amz-Expires={LINK_SECONDS}&", "X-Amz-Expires=3600&")
        need(longer != url, "the link could not be changed")
        r = await self.call("GET", longer)
        need(refused(r), f"the changed link was answered {r.status_code}")

    async def closes(self, attempt: Callable[[], Awaitable[httpx.Response]], what: str,
                     name: str) -> None:
        await self.sleep(LINK_SECONDS + GRACE_SECONDS)
        r = await attempt()
        if refused(r):
            return
        need(r.status_code < 300, f"could not tell: the expired link was answered {r.status_code}")
        self.expired_ok[name] = False
        await self.sleep(LATE_SECONDS)
        late = await attempt()
        when = (f"it was refused within {LATE_SECONDS} seconds more" if refused(late)
                else f"and still {LATE_SECONDS} seconds later")
        raise Failed(f"the link still {what} {GRACE_SECONDS} seconds after its end; {when}")

    async def check_expires(self) -> None:
        link = await self.reading(LINK_SECONDS)
        r = await self.call("GET", link.url)
        need(r.status_code == 200, f"the link did not open before its end (answer {r.status_code})")
        await self.closes(lambda: self.call("GET", link.url), "opened the file", "reading")

    async def check_upload_expires(self) -> None:
        link = await self.link(self.key(), len(self.body), seconds=LINK_SECONDS)

        def put() -> Awaitable[httpx.Response]:
            return self.call("PUT", link.url, dict(link.headers), self.body)

        r = await put()
        need(r.status_code == 200, f"the link did not work before its end (answer {r.status_code})")
        await self.closes(put, "took a file", "upload")

    async def check_seek(self) -> None:
        video, key = os.urandom(VIDEO_BYTES), self.key()
        await self.store.write(key, video, VIDEO)
        url = (await self.reading(key=key, name="Trial.mp4", content_type=VIDEO, play=True)).url
        for start in (VIDEO_BYTES - 5000, 1000, VIDEO_BYTES // 2, 0):   # forward, and back
            end = start + 999
            r = await self.call("GET", url, {"range": f"bytes={start}-{end}"})
            need(r.status_code == 206, f"a part of the video was answered {r.status_code}, not 206")
            need(r.content == video[start:end + 1], "the storage served the wrong part")
            need(r.headers.get("content-range") == f"bytes {start}-{end}/{VIDEO_BYTES}",
                 "the storage did not say which part it served")

    async def check_move(self) -> None:
        source = self.key()
        there = await self.store.write(source, self.body, PDF)
        target = files.file_key(uuid.uuid4(), uuid.uuid4())
        self.mine.append(target)
        moved = await self.store.move(source, target, etag=there.etag)
        need(moved.content_type == PDF, "the moved file lost its type")
        need(await self.store.read(target) == self.body, "the moved file is not the same")
        r = await self.call("GET", f"https://{self.store.host}/{target}")
        need(refused(r), f"the moved file's plain address was answered {r.status_code}")
        try:
            await self.store.stat(source)
        except files.StorageNotFound:
            return
        raise Failed("the file is still at its old place")

    async def check_replaced(self) -> None:
        """``Storage.move`` itself, with the file replaced after its first look
        and before the copy. The store was found to ignore the copy's condition
        (12-23-26), so the move's own comparison is what must catch it."""
        source = self.key()
        there = await self.store.write(source, self.body, PDF)
        target = files.file_key(uuid.uuid4(), uuid.uuid4())
        self.mine.append(target)
        racing, other = copy.copy(self.store), self.body[::-1]

        async def request(method: str, key: str, **kw: Any) -> httpx.Response:
            if "x-amz-copy-source" in (kw.get("headers") or {}):
                await self.store.write(source, other, PDF)
            return await self.store._request(method, key, **kw)

        racing._request = request  # type: ignore[method-assign]
        try:
            await racing.move(source, target, etag=there.etag)
        except files.StorageChanged:
            pass
        except StorageError as exc:
            raise Failed(f"the move was refused, but not because the file was replaced: {exc}") from None
        else:
            raise Failed("the application moved a file that had been replaced")
        need(await self.store.read(source) == other, "the file was not replaced, so nothing was proved")
        try:
            await self.store.stat(target)
        except files.StorageNotFound:
            return
        raise Failed("the replaced file was left at the new place")

    async def ask(self, url: str, origin: str) -> httpx.Response:
        """The question a browser asks before it uploads."""
        return await self.call("OPTIONS", url, {
            "origin": origin, "access-control-request-method": "PUT",
            "access-control-request-headers": "content-type,x-amz-acl"})

    async def check_origin(self) -> None:
        link = await self.link(self.key(), len(self.body))
        r = await self.ask(link.url, self.origin)
        need(r.status_code in (200, 204), f"{self.origin} was refused (answer {r.status_code}); "
                                          "look at the bucket's CORS rule")
        need(r.headers.get("access-control-allow-origin") == self.origin,
             "the storage did not name the chapter's address as allowed")
        allowed = r.headers.get("access-control-allow-headers", "").lower()
        need("*" in allowed or all(h in allowed for h in link.headers),
             "the CORS rule does not allow the headers content-type and x-amz-acl")
        r = await self.call("PUT", link.url, {**link.headers, "origin": self.origin}, self.body)
        need(r.status_code == 200, f"the upload was answered {r.status_code}")
        need(r.headers.get("access-control-allow-origin") == self.origin,
             "the storage did not let the page read the upload's answer")

    async def check_stranger(self) -> None:
        r = await self.ask((await self.link(self.key(), len(self.body))).url, STRANGER)
        named = r.headers.get("access-control-allow-origin", "")
        need(named not in ("*", STRANGER), "another address is allowed; the CORS rule is too wide")

    # -- the run

    async def clock_note(self) -> None:
        r = await self.call("GET", f"https://{self.store.host}/")
        try:
            gap = abs(parsedate_to_datetime(r.headers["date"]).timestamp() - time.time())
        except (KeyError, ValueError, TypeError):
            return
        if gap > GRACE_SECONDS:
            self.say(f"Note: this computer's clock and the storage's differ by {gap:.0f} seconds, "
                     "which moves the end of every link by as much.")

    async def run(self) -> int:
        failed = 0
        try:
            for name, words in CHECKS:
                try:
                    await getattr(self, f"check_{name.replace('-', '_')}")()
                except (Failed, StorageError) as exc:
                    failed += 1
                    self.say(f"FAIL  {words}: {exc}")
                    if name == "private":
                        self.say("Nothing else was tried: the bucket must be private and its key "
                                 "must work first.")
                        break
                except Exception as exc:  # noqa: BLE001 - the kind only: a message can carry a link
                    failed += 1
                    self.say(f"FAIL  {words}: the trial itself stopped here ({type(exc).__name__})")
                else:
                    self.say(f"pass  {words}")
            else:
                try:
                    await self.clock_note()
                except Failed:
                    pass
        finally:
            clean = await self.clean()
        self.say()
        if False in self.expired_ok.values():
            self.say(BACK_TO_DOUG)
        if failed:
            self.say(f"The trial FAILED: {failed} check(s) failed.")
        else:
            self.say(f"The trial passed: all {len(CHECKS)} checks.")
        return 1 if failed or not clean else 0

    async def clean(self) -> bool:
        left, kept = [], False
        for key in self.mine:
            try:
                kept = await self.store.delete(key) or kept
            except StorageError:
                left.append(key)
        if left:
            self.say("CLEAN-UP INCOMPLETE: these trial files may still be in the bucket; delete "
                     "them there: " + ", ".join(left))
        else:
            self.say("The trial's own files are deleted.")
        if kept:
            self.say("Note: this bucket keeps versions, so older copies of the trial's files stay "
                     "in it until they are removed for good.")
        return not left


def dry_run(settings: Any, bucket: str, origin: str, out: Any) -> None:
    def state(value: str) -> str:
        return "set" if value.strip() else "NOT SET"

    print(f"Dry run: nothing was contacted.\n\nTest bucket: {bucket}\n"
          f"Region: {settings.resources_storage_region.strip() or 'NOT SET'}\n"
          f"Access key: {state(settings.resources_storage_key_id)}\n"
          f"Secret key: {state(settings.resources_storage_secret)}\n"
          f"Chapter's address: {origin or 'NOT SET'}\n\nWith --apply it would check:", file=out)
    for _, words in CHECKS:
        print(f"- {words}", file=out)
    print("\nIt writes about a dozen small files of its own, 1 MB at most each, and deletes them. It "
          "takes under two minutes.", file=out)


async def run(settings: Any, *, bucket: str, origin: str, apply: bool, out: Any = sys.stdout,
              http: Optional[httpx.AsyncClient] = None, **kw: Any) -> int:
    origin = origin.strip().rstrip("/")
    if "test" not in bucket:
        print("The trial runs only on a bucket whose name contains \"test\". Nothing was done.",
              file=out)
        return 2
    if not apply:
        dry_run(settings, bucket, origin, out)
        return 0
    if not origin.startswith("https://"):
        print("The chapter's address is not known: give it with --origin https://… . Nothing was "
              "done.", file=out)
        return 2
    client = http or httpx.AsyncClient()
    try:
        store = Storage(region=settings.resources_storage_region.strip(), bucket=bucket,
                        key_id=settings.resources_storage_key_id.strip(),
                        secret=settings.resources_storage_secret.strip(), http=client,
                        clock=kw.pop("clock", time.time))
        return await Trial(store, client, origin, out=out, **kw).run()
    except StorageError as exc:
        print(f"The trial could not run: {exc} Nothing was done.", file=out)
        return 2
    finally:
        if http is None:
            await client.aclose()


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Prove that a stored file opens only through a link "
                                            "that expires.")
    p.add_argument("--bucket", required=True, help="The test bucket; its name must contain 'test'.")
    p.add_argument("--origin", default="", help="The chapter's address. Default: APP_BASE_URL.")
    p.add_argument("--apply", action="store_true", help="Run the checks. Without it, a dry run.")
    args = p.parse_args(argv)
    # httpx logs every address it asks for, signed links included.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.CRITICAL)
    from central.bootstrap import load_stored_settings
    from core.config import get_settings

    load_stored_settings()
    settings = get_settings()
    return asyncio.run(run(settings, bucket=args.bucket.strip(),
                           origin=args.origin or settings.app_base_url, apply=args.apply))


if __name__ == "__main__":
    raise SystemExit(main())
