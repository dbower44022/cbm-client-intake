"""The files of Resources, in object storage (#158, rulings RD1 and RD2).

One private bucket per central system. Nothing in it can be read without a link
this module has signed, and a link does one thing only: it reads one file, or
it uploads one file, for a short time.

* **The signer** (:func:`signature`, :func:`presign`, :func:`signed_headers`) is
  the published standard, AWS Signature Version 4, which the provider supports
  (https://docs.digitalocean.com/products/spaces/reference/s3-compatibility/).
  ``tests/test_resources_files.py`` holds it to the standard's own worked
  examples.
* **A storage key never holds a name a person typed**: :func:`incoming_key` and
  :func:`file_key` build keys from record numbers and a random part, and every
  other key is refused (:func:`check_key`). The name a person sees is added to
  the reading link, cleaned by :func:`disposition`.
* **A public bucket is refused** (:meth:`Storage.ensure_private`): before the
  first link or file, and again every quarter of an hour, the bucket is asked
  without a signature, and anything but a refusal stops the work.

What an upload link cannot do, so the upload checks (task 4) must: prove that
the contents are what the type says, and stop the same link being used again
before it expires. The second is why :meth:`Storage.move` takes the ``etag`` of
the file that was checked, and refuses to move anything else.

A link, a key and a secret are never logged and never part of an error's words.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import re
import secrets
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Callable, Mapping, Optional, Union
from urllib.parse import quote
from xml.etree import ElementTree

import httpx

#: The types a file may have, by extension (RD4, and a transcript). A link is
#: signed for no other type, so the store never serves a web page.
TYPES: dict[str, str] = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "mp4": "video/mp4",
    "txt": "text/plain",
    "vtt": "text/vtt",
    "srt": "application/x-subrip",
}
VIDEO = "video/mp4"

#: No link lasts longer than this, whatever a setting says.
MAX_LINK_SECONDS = 12 * 3600
#: The provider's limit for one upload request (its limits page).
MAX_UPLOAD_BYTES = 5 * 1000 ** 3
#: How long a proof that the bucket is private is trusted, in seconds.
PRIVATE_SECONDS = 900
#: The file the proof is made with. It holds nothing.
PROBE_KEY = "check/private"

_ALGORITHM = "AWS4-HMAC-SHA256"
_UNSIGNED = "UNSIGNED-PAYLOAD"
_RECORD = r"(?:[0-9]{1,18}|[0-9a-f]{32})"
_KEY = re.compile(rf"(?:incoming/[0-9a-f]{{32}}|resources/{_RECORD}/{_RECORD}/[0-9a-f]{{32}}"
                  rf"|{PROBE_KEY})")
_BUCKET = re.compile(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]")
_REGION = re.compile(r"[a-z]{3}[0-9]")

RecordId = Union[int, str, uuid.UUID]


class StorageError(Exception):
    """The store refused or could not be reached. The words name no link and no key."""


class StorageNotFound(StorageError):
    """There is no such file."""


class StorageForbidden(StorageError):
    """The store answered 403."""


class StorageChanged(StorageError):
    """The file is not the one that was checked."""


class StoragePublic(StorageError):
    """The bucket can be read without a link, so it is not used."""


# --- the signing standard -------------------------------------------------

def _hmac(key: bytes, text: str) -> bytes:
    return hmac.new(key, text.encode(), hashlib.sha256).digest()


def _encode(text: str, safe: str = "") -> str:
    """The standard's UriEncode: everything but A-Z a-z 0-9 - . _ ~."""
    return quote(text, safe=safe + "-._~")


def _query(params: Mapping[str, str]) -> str:
    return "&".join(f"{k}={v}" for k, v in sorted((_encode(k), _encode(v)) for k, v in params.items()))


def _scope(region: str, stamp: str) -> str:
    return f"{stamp[:8]}/{region}/s3/aws4_request"


def _stamp(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def signature(*, secret: str, region: str, method: str, path: str, params: Mapping[str, str],
              headers: Mapping[str, str], payload: str, stamp: str) -> tuple[str, str]:
    """``(signed header names, signature)`` for one request, by the standard."""
    clean = {k.lower().strip(): " ".join(str(v).split()) for k, v in headers.items()}
    names = ";".join(sorted(clean))
    canonical = "\n".join([
        method, _encode(path, safe="/"), _query(params),
        "".join(f"{k}:{clean[k]}\n" for k in sorted(clean)), names, payload])
    to_sign = "\n".join([_ALGORITHM, stamp, _scope(region, stamp),
                         hashlib.sha256(canonical.encode()).hexdigest()])
    key = f"AWS4{secret}".encode()
    for part in (stamp[:8], region, "s3", "aws4_request"):
        key = _hmac(key, part)
    return names, hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()


def presign(*, key_id: str, secret: str, region: str, host: str, method: str, path: str,
            seconds: int, now: float, params: Optional[Mapping[str, str]] = None,
            headers: Optional[Mapping[str, str]] = None) -> str:
    """A link that makes one request, until ``seconds`` after ``now``."""
    stamp = _stamp(now)
    sent = {**(headers or {}), "host": host}
    query = {**(params or {}), "X-Amz-Algorithm": _ALGORITHM,
             "X-Amz-Credential": f"{key_id}/{_scope(region, stamp)}", "X-Amz-Date": stamp,
             "X-Amz-Expires": str(int(seconds)),
             "X-Amz-SignedHeaders": ";".join(sorted(k.lower() for k in sent))}
    _, sig = signature(secret=secret, region=region, method=method, path=path, params=query,
                       headers=sent, payload=_UNSIGNED, stamp=stamp)
    return f"https://{host}{_encode(path, safe='/')}?{_query(query)}&X-Amz-Signature={sig}"


def signed_headers(*, key_id: str, secret: str, region: str, host: str, method: str, path: str,
                   now: float, params: Optional[Mapping[str, str]] = None,
                   headers: Optional[Mapping[str, str]] = None, body: bytes = b"",
                   digest: str = "") -> dict[str, str]:
    """The headers of a request the central system makes itself. ``digest``:
    the SHA-256 of a body sent piece by piece, known beforehand."""
    stamp = _stamp(now)
    digest = digest or hashlib.sha256(body).hexdigest()
    sent = {**(headers or {}), "x-amz-content-sha256": digest, "x-amz-date": stamp}
    names, sig = signature(secret=secret, region=region, method=method, path=path,
                           params=params or {}, headers={**sent, "host": host}, payload=digest,
                           stamp=stamp)
    return {**sent, "Authorization": f"{_ALGORITHM} Credential={key_id}/{_scope(region, stamp)},"
                                     f"SignedHeaders={names},Signature={sig}"}


# --- names ----------------------------------------------------------------

def _record(value: RecordId) -> str:
    if isinstance(value, uuid.UUID):
        return value.hex
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 10 ** 18:
        return str(value)
    if isinstance(value, str):
        try:
            return uuid.UUID(value).hex
        except ValueError:
            pass
    raise ValueError("a storage key is made from record numbers only")


def incoming_key() -> str:
    """Where a new upload lands, before it is checked."""
    return f"incoming/{secrets.token_hex(16)}"


def file_key(resource_id: RecordId, version_id: RecordId) -> str:
    """A version's permanent place. Asked twice, it answers two places: a file
    is never overwritten."""
    return f"resources/{_record(resource_id)}/{_record(version_id)}/{secrets.token_hex(16)}"


def check_key(key: str) -> str:
    if not isinstance(key, str) or not _KEY.fullmatch(key):
        raise ValueError("not a storage key made by this module")
    return key


def disposition(name: str, *, play: bool = False) -> str:
    """The header that names a saved file. ``name`` is a person's text: control
    and direction characters go, and what a path or a header could misread
    becomes a dash."""
    text = unicodedata.normalize("NFC", str(name or ""))
    text = "".join(" " if c.isspace() else c for c in text
                   if c.isspace() or not unicodedata.category(c).startswith("C"))
    text = " ".join(re.sub(r'[/\\:*?"<>|]', "-", text).split()).strip(". ")
    stem, dot, ext = text.rpartition(".")
    if dot and stem and re.fullmatch(r"[A-Za-z0-9]{1,5}", ext):
        text = f"{stem[:140].rstrip('. ')}.{ext}"
    else:
        text = text[:145].rstrip(". ")
    text = text or "resource"
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    plain = re.sub(r"[%;]", "_", plain).strip() or "resource"
    if plain.startswith("."):
        plain = f"resource{plain}"
    return (f"{'inline' if play else 'attachment'}; filename=\"{plain}\"; "
            f"filename*=UTF-8''{_encode(text)}")


# --- the store ------------------------------------------------------------

@dataclass(frozen=True)
class Link:
    """A signed link. Its address is a secret until it expires, so it is left
    out of ``repr``."""

    url: str = field(repr=False)
    seconds: int
    #: What the browser must send with an upload, exactly. It adds the length itself.
    headers: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class StoredFile:
    key: str
    size: int
    content_type: str
    etag: str


#: (region, bucket) -> when the bucket was last proved private.
_proved: dict[tuple[str, str], float] = {}


def forget_proofs() -> None:
    _proved.clear()


class Storage:
    def __init__(self, *, region: str, bucket: str, key_id: str, secret: str,
                 http: Optional[httpx.AsyncClient] = None,
                 clock: Callable[[], float] = time.time) -> None:
        if not _REGION.fullmatch(region or ""):
            raise StorageError("The storage region is not one of the provider's, such as nyc3.")
        if not _BUCKET.fullmatch(bucket or ""):
            raise StorageError("The storage bucket's name is not a bucket name.")
        if not (key_id and secret):
            raise StorageError("The storage key is not set.")
        self.region, self.bucket = region, bucket
        self.host = f"{bucket}.{region}.digitaloceanspaces.com"
        self._sign = {"key_id": key_id, "secret": secret, "region": region, "host": self.host}
        self._http = http
        self._clock = clock

    def __repr__(self) -> str:
        return f"Storage({self.region}/{self.bucket})"

    @property
    def http(self) -> httpx.AsyncClient:
        if self._http is not None:
            return self._http
        from core.espo import shared_http

        return shared_http()

    # -- links

    async def upload_link(self, key: str, *, size: int, content_type: str, limit: int,
                          seconds: int) -> Link:
        """A link that uploads one file of exactly ``size`` bytes and this type.

        The browser says the size first; it is refused here above ``limit``, and
        the length, the type and *private* are part of the signature, so the
        store refuses an upload that differs in any of them."""
        check_key(key)
        _check_type(content_type)
        if not 0 < int(size) <= min(int(limit), MAX_UPLOAD_BYTES):
            raise ValueError("the file is empty or larger than the limit")
        _check_seconds(seconds)
        await self.ensure_private()
        headers = {"content-type": content_type, "x-amz-acl": "private"}
        url = presign(**self._sign, method="PUT", path=f"/{key}", seconds=seconds,
                      now=self._clock(), headers={**headers, "content-length": str(int(size))})
        return Link(url=url, seconds=seconds, headers=headers)

    async def reading_link(self, key: str, *, name: str, content_type: str, seconds: int,
                           play: bool = False) -> Link:
        """A link that reads one file, saved under ``name``, or played in the
        page (``play``, a video only)."""
        check_key(key)
        _check_type(content_type)
        if play and content_type != VIDEO:
            raise ValueError("only a video is played in the page")
        _check_seconds(seconds)
        await self.ensure_private()
        url = presign(**self._sign, method="GET", path=f"/{key}", seconds=seconds,
                      now=self._clock(), params={
                          "response-content-disposition": disposition(name, play=play),
                          "response-content-type": content_type})
        return Link(url=url, seconds=seconds)

    # -- files

    async def stat(self, key: str) -> StoredFile:
        r = await self._request("HEAD", key)
        return StoredFile(key=key, size=int(r.headers.get("content-length") or 0),
                          content_type=r.headers.get("content-type", ""),
                          etag=r.headers.get("etag", "").strip('"'))

    async def read(self, key: str, start: int = 0, length: Optional[int] = None) -> bytes:
        """Part of a file, or all of a small one. Use :meth:`stream` for a large one."""
        await self.ensure_private()
        headers = {}
        if start or length is not None:
            end = "" if length is None else str(start + length - 1)
            headers["range"] = f"bytes={start}-{end}"
        return (await self._request("GET", key, headers=headers)).content

    async def stream(self, key: str, chunk: int = 1 << 20) -> AsyncIterator[bytes]:
        """A file piece by piece, so a video is never held in memory."""
        await self.ensure_private()
        check_key(key)
        headers = signed_headers(**self._sign, method="GET", path=f"/{key}", now=self._clock())
        try:
            async with self.http.stream("GET", f"https://{self.host}/{key}", headers=headers,
                                        timeout=httpx.Timeout(60.0)) as r:
                if r.status_code != 200:
                    await r.aread()
                    raise _refusal("GET", r)
                async for piece in r.aiter_bytes(chunk):
                    yield piece
        except httpx.HTTPError as exc:
            raise _unreachable(exc) from None

    async def write(self, key: str, body: bytes, content_type: str) -> StoredFile:
        """Store a small file the central system made itself."""
        _check_type(content_type)
        await self.ensure_private()
        await self._put(key, body, content_type)
        return await self.stat(key)

    async def fill(self, key: str, pieces: AsyncIterator[bytes], *, size: int, sha256: str,
                   content_type: str) -> None:
        """Store a file piece by piece, so a video is never held in memory. A
        name already in use is refused. The length and the fingerprint are said
        first, so a store never keeps a file that ends early. Tried once: after
        a failure, look at what is there before sending it again."""
        check_key(key)
        _check_type(content_type)
        if not 0 < size <= MAX_UPLOAD_BYTES or not re.fullmatch(r"[0-9a-f]{64}", sha256 or ""):
            raise ValueError("the file's size or fingerprint is not known")
        await self.ensure_private()
        if await self._stat_or_none(key) is not None:
            raise StorageChanged("There is already a file at that place.")
        path = f"/{key}"
        headers = signed_headers(**self._sign, method="PUT", path=path, now=self._clock(), digest=sha256,
                                 headers={"content-type": content_type, "x-amz-acl": "private",
                                          "content-length": str(size)})
        r = await self._send("PUT", f"https://{self.host}{path}", headers, pieces, 900.0, tries=1)
        if r.status_code >= 300:
            raise _refusal("PUT", r)

    async def listing(self, prefix: str = "") -> dict[str, StoredFile]:
        """Every file in the bucket by its key, without its type, or only those
        whose key starts with ``prefix``. It reads and changes nothing. A key
        this module did not make is listed too."""
        out: dict[str, StoredFile] = {}
        token = ""
        while True:
            params = {"list-type": "2", **({"prefix": prefix} if prefix else {}),
                      **({"continuation-token": token} if token else {})}
            r = await self._send("GET", f"https://{self.host}/?{_query(params)}", lambda: signed_headers(
                **self._sign, method="GET", path="/", params=params, now=self._clock()))
            if r.status_code != 200:
                raise _refusal("GET", r)
            try:
                page = ElementTree.fromstring(r.content)
                if not page.tag.endswith("ListBucketResult"):
                    raise ValueError(page.tag)
                for f in page.iterfind("{*}Contents"):
                    key = f.findtext("{*}Key", "")
                    out[key] = StoredFile(key=key, size=int(f.findtext("{*}Size", "")), content_type="",
                                          etag=f.findtext("{*}ETag", "").strip('"'))
                more, last = page.findtext("{*}IsTruncated") == "true", token
                token = page.findtext("{*}NextContinuationToken", "") if more else ""
            except (ElementTree.ParseError, ValueError):
                raise StorageError("The store's list of files could not be read.") from None
            if not more:
                return out
            if token in ("", last):   # never take part of a list for the whole
                raise StorageError("The store's list of files ended early.")

    async def move(self, source: str, target: str, *, etag: str) -> StoredFile:
        """Move the file that was checked, named by its ``etag``.

        Safe to run again after an interruption. A file replaced since the
        check raises :class:`StorageChanged`, and a different file already at
        ``target`` is never overwritten."""
        check_key(source)
        check_key(target)
        if not etag or source == target:
            raise ValueError("a move needs the checked file's etag and a new place")
        await self.ensure_private()
        there = await self._stat_or_none(target)
        here = await self._stat_or_none(source)
        if here is None:
            if there is not None and there.etag == etag:
                return there
            raise StorageNotFound("The file to move is not there.")
        if here.etag != etag:
            raise StorageChanged("The file was replaced after it was checked.")
        if there is None:
            r = await self._request("PUT", target, timeout=900.0, headers={
                "x-amz-copy-source": f"/{self.bucket}/{source}",
                "x-amz-copy-source-if-match": f'"{etag}"', "x-amz-acl": "private"})
            # The store may answer 200 and put a failure in the body.
            if b"<CopyObjectResult" not in r.content:
                raise StorageError("The store did not finish copying the file.")
            there = await self.stat(target)
            if there.etag != etag:   # replaced while it was copied: ours to remove
                await self.delete(target)
        if there.size != here.size or there.etag != etag:
            raise StorageChanged("The file at the new place is not the one that was checked.")
        await self.delete(source)
        return there

    async def delete(self, key: str) -> bool:
        """Delete a file; one already gone is no error. True when the bucket
        keeps versions, so an older copy stays in it."""
        try:
            r = await self._request("DELETE", key)
        except StorageNotFound:
            return False
        return r.headers.get("x-amz-delete-marker", "").lower() == "true"

    # -- the bucket

    async def ensure_private(self, *, again: bool = False) -> None:
        """Refuse a bucket that anyone can read or list.

        The bucket's own settings cannot be read with a key limited to one
        bucket (the provider's API reference), so the bucket is asked as a
        stranger would ask: its list, and a file known to be there."""
        place = (self.region, self.bucket)
        now = time.monotonic()
        if not again and place in _proved and now - _proved[place] < PRIVATE_SECONDS:
            return
        _proved.pop(place, None)
        if await self._stat_or_none(PROBE_KEY) is None:
            await self._put(PROBE_KEY, b"private\n", TYPES["txt"])
        for what, path in (("list its files", "/?list-type=2&max-keys=1"),
                           ("open its files", f"/{PROBE_KEY}")):
            r = await self._send("GET", f"https://{self.host}{path}", {})
            if r.status_code in (401, 403):
                continue
            # A store says "no such file" only to someone it lets list the bucket.
            if r.status_code < 300 or r.status_code == 404:
                raise StoragePublic(f"The storage bucket {self.bucket} is public: anyone can "
                                    f"{what}. It is not used until it is private.")
            raise StorageError(f"The storage bucket {self.bucket} could not be proved private "
                               f"(the store answered {r.status_code}), so it is not used.")
        _proved[place] = now

    # -- requests

    async def _put(self, key: str, body: bytes, content_type: str) -> None:
        await self._request("PUT", key, body=body,
                            headers={"content-type": content_type, "x-amz-acl": "private"})

    async def _stat_or_none(self, key: str) -> Optional[StoredFile]:
        try:
            return await self.stat(key)
        except StorageNotFound:
            return None

    async def _request(self, method: str, key: str, *, headers: Optional[dict[str, str]] = None,
                       body: bytes = b"", timeout: float = 60.0) -> httpx.Response:
        check_key(key)
        path = f"/{key}"

        def fresh() -> dict[str, str]:
            return signed_headers(**self._sign, method=method, path=path, now=self._clock(),
                                  headers=headers, body=body)

        r = await self._send(method, f"https://{self.host}{path}", fresh, body, timeout)
        if r.status_code >= 300:
            raise _refusal(method, r)
        return r

    async def _send(self, method: str, url: str, headers: Any, body: Any = b"",
                    timeout: float = 60.0, tries: int = 3) -> httpx.Response:
        """One request, tried three times while the store is busy or unreachable
        (its limits page asks for this on 503). Every request here is safe to
        repeat, but for a file sent piece by piece (``tries`` 1)."""
        for attempt in range(tries):
            last = attempt == tries - 1
            try:
                r = await self.http.request(
                    method, url, headers=headers() if callable(headers) else headers,
                    content=body or None, timeout=timeout)
            except httpx.HTTPError as exc:
                if last:
                    raise _unreachable(exc) from None
            else:
                if last or r.status_code not in (500, 502, 503, 504):
                    return r
            await asyncio.sleep(0.5 * 2 ** attempt)
        raise AssertionError("unreachable")  # pragma: no cover


def _check_type(content_type: str) -> None:
    if content_type not in TYPES.values():
        raise ValueError("not an accepted file type")


def _check_seconds(seconds: int) -> None:
    if not 1 <= int(seconds) <= MAX_LINK_SECONDS:
        raise ValueError("a link lasts between one second and twelve hours")


def _unreachable(exc: Exception) -> StorageError:
    # The kind of failure only: an httpx message can carry the address.
    return StorageError(f"The file storage could not be reached ({type(exc).__name__}).")


def _refusal(method: str, r: httpx.Response) -> StorageError:
    found = re.search(rb"<Code>([A-Za-z]{1,60})</Code>", r.content or b"")
    code = found.group(1).decode() if found else ""
    if r.status_code == 404 and code != "NoSuchBucket":
        return StorageNotFound("There is no such file in the store.")
    if r.status_code == 412:
        return StorageChanged("The file was replaced after it was checked.")
    words = f"{r.status_code} {code}".strip()
    kind = StorageForbidden if r.status_code == 403 else StorageError
    return kind(f"The file storage refused a {method} request ({words}).")


# --- from the settings ----------------------------------------------------

def storage(settings: Any, **kw: Any) -> Optional[Storage]:
    """The central system's store, or None while any of its settings is empty."""
    values = {"region": settings.resources_storage_region.strip(),
              "bucket": settings.resources_storage_bucket.strip(),
              "key_id": settings.resources_storage_key_id.strip(),
              "secret": settings.resources_storage_secret.strip()}
    return Storage(**values, **kw) if all(values.values()) else None


def _within(seconds: float) -> int:
    return int(max(1, min(seconds, MAX_LINK_SECONDS)))


def reading_seconds(settings: Any, content_type: str) -> int:
    """How long a reading link lasts (RD2): minutes for a file, hours for a video."""
    if content_type == VIDEO:
        return _within(settings.resources_video_link_hours * 3600)
    return _within(settings.resources_file_link_minutes * 60)


def upload_seconds(settings: Any) -> int:
    return _within(settings.resources_upload_link_minutes * 60)


def upload_limit(settings: Any, content_type: str) -> int:
    """The largest upload of this type, in bytes (RD4)."""
    mb = settings.resources_video_max_mb if content_type == VIDEO else settings.resources_file_max_mb
    return min(max(0, int(mb)) * 1024 * 1024, MAX_UPLOAD_BYTES)
