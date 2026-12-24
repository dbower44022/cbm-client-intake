"""A stand-in for the object storage, for tests only (#158, task 2).

It keeps files in memory and checks every request as the real store is
documented to: the signature, worked out here again from the request received
(not with the module under test), the expiry, the signed headers, conditional
copies, parts of a file and the CORS rule. ``faults`` makes it misbehave in one
way, to prove that the trial and the code notice.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import parse_qsl, quote, unquote
from xml.sax.saxutils import escape

import httpx

KEY_ID = "DO00STANDINKEYID0000"
SECRET = "standin/secret+that-must-never-be-shown"
REGION = "nyc3"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_790_000_000.0

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds


class StandIn:
    def __init__(self, bucket: str = "bma-resources-test",
                 origin: str = "https://apps.example.org", faults: tuple[str, ...] = ()) -> None:
        self.region, self.host = REGION, f"{bucket}.{REGION}.digitaloceanspaces.com"
        self.page = 1000   # how many files one answer to a list holds
        self.bucket, self.origin, self.faults = bucket, origin, set(faults)
        self.files: dict[str, tuple[bytes, str, str]] = {}   # key -> body, type, acl
        self.clock = FakeClock()
        self.requests: list[httpx.Request] = []

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.answer))

    # -- signatures

    def _signed_by(self, r: httpx.Request, query: dict[str, str], names: str, stamp: str,
                   payload: str) -> str:
        def enc(s: str) -> str:
            return quote(s, safe="-._~")

        head = "".join(f"{n}:{' '.join(r.headers.get(n, '').split())}\n" for n in names.split(";"))
        pairs = "&".join(sorted(f"{enc(k)}={enc(v)}" for k, v in query.items()))
        path = quote(unquote(r.url.raw_path.decode().split("?")[0]), safe="/-._~")
        request = f"{r.method}\n{path}\n{pairs}\n{head}\n{names}\n{payload}"
        text = (f"AWS4-HMAC-SHA256\n{stamp}\n{stamp[:8]}/{self.region}/s3/aws4_request\n"
                + hashlib.sha256(request.encode()).hexdigest())
        k = ("AWS4" + SECRET).encode()
        for part in (stamp[:8], self.region, "s3", "aws4_request", text):
            k = hmac.new(k, part.encode(), hashlib.sha256).digest()
        return k.hex()

    def _trusted(self, digest: str) -> tuple[str, ...]:
        """A store that takes the fingerprint it is told, without looking."""
        return (digest,) if "trusting" in self.faults else ()

    def _who(self, r: httpx.Request, query: dict[str, str], body: bytes) -> Optional[str]:
        """'' for a stranger, 'key' for a good signature, None for a bad one."""
        auth = r.headers.get("authorization")
        if auth:
            m = re.fullmatch(r"AWS4-HMAC-SHA256 Credential=([^/]+)/\S+,SignedHeaders=([^,]+),"
                             r"Signature=([0-9a-f]{64})", auth)
            digest = r.headers.get("x-amz-content-sha256", "")
            good = (m and m[1] == KEY_ID and digest in (hashlib.sha256(body).hexdigest(), *self._trusted(digest))
                    and hmac.compare_digest(m[3], self._signed_by(
                        r, query, m[2], r.headers.get("x-amz-date", ""), digest)))
            return "key" if good else None
        if "X-Amz-Signature" not in query:
            return ""
        query = dict(query)
        given, names = query.pop("X-Amz-Signature"), query["X-Amz-SignedHeaders"]
        if "ignore-altered" not in self.faults and not hmac.compare_digest(
                given, self._signed_by(r, query, names, query["X-Amz-Date"], "UNSIGNED-PAYLOAD")):
            if not ({"ignore-size"} & self.faults and r.method == "PUT"):
                return None
        loose = {h for h in r.headers if h.startswith("x-amz-")} - set(names.split(";"))
        if loose and "loose-headers" not in self.faults:
            return None
        start = datetime.strptime(query["X-Amz-Date"], "%Y%m%dT%H%M%SZ").replace(
            tzinfo=timezone.utc).timestamp()
        end = start + int(query["X-Amz-Expires"]) + (30 if "late-expiry" in self.faults else 0)
        if self.clock() > end and "no-expiry" not in self.faults:
            return None
        return "key"

    # -- answers

    @staticmethod
    def _error(status: int, code: str) -> httpx.Response:
        return httpx.Response(status, text=f"<Error><Code>{code}</Code></Error>")

    def _cors(self, r: httpx.Request) -> dict[str, str]:
        origin = r.headers.get("origin", "")
        if "wide-cors" in self.faults and origin:
            return {"access-control-allow-origin": "*"}
        if origin != self.origin or "no-cors" in self.faults:
            return {}
        return {"access-control-allow-origin": origin,
                "access-control-allow-headers": "content-type, x-amz-acl"}

    def answer(self, r: httpx.Request) -> httpx.Response:
        self.requests.append(r)
        if "down" in self.faults:
            raise httpx.ConnectError(f"cannot reach {r.url}", request=r)
        if "busy" in self.faults:
            self.faults.discard("busy")
            return self._error(503, "SlowDown")
        assert r.url.host == self.host
        response = self._answer(r)
        if r.method == "HEAD" and response.status_code >= 300:
            response = httpx.Response(response.status_code)   # a HEAD answer has no body
        response.headers.update(self._cors(r))
        return response

    def _answer(self, r: httpx.Request) -> httpx.Response:
        body = r.content
        query = dict(parse_qsl(r.url.query.decode(), keep_blank_values=True))
        key = unquote(r.url.path).lstrip("/")
        if r.method == "OPTIONS":
            return httpx.Response(200) if self._cors(r) else self._error(403, "AccessForbidden")
        who = self._who(r, query, body)
        if who is None:
            return self._error(403, "SignatureDoesNotMatch")
        found = self.files.get(key)
        if not who:
            if not key:
                return (httpx.Response(200, text="<ListBucketResult/>")
                        if "public-list" in self.faults else self._error(403, "AccessDenied"))
            if "public-files" not in self.faults and not (found and found[2] == "public-read"):
                return self._error(403, "AccessDenied")
        if r.method == "PUT":
            source = r.headers.get("x-amz-copy-source")
            if not source:
                self.files[key] = (body, r.headers.get("content-type", ""),
                                   r.headers.get("x-amz-acl", "private"))
                return httpx.Response(200, headers={"etag": self.etag(key)})
            old = self.files.get(source.removeprefix(f"/{self.bucket}/"))
            if old is None:
                return self._error(404, "NoSuchKey")
            wanted = r.headers.get("x-amz-copy-source-if-match")
            if wanted and wanted != f'"{hashlib.md5(old[0]).hexdigest()}"' \
                    and "loose-copy" not in self.faults:
                return self._error(412, "PreconditionFailed")
            if "failed-copy" in self.faults:
                return self._error(200, "InternalError")
            if "swap-during-copy" in self.faults:
                old = (b"swapped", old[1], old[2])
            self.files[key] = old
            return httpx.Response(200, text="<CopyObjectResult></CopyObjectResult>")
        if r.method == "GET" and not key:
            return self._list(query)
        if r.method == "DELETE":
            self.files.pop(key, None)
            return httpx.Response(204, headers={"x-amz-delete-marker": "true"}
                                  if "versions" in self.faults else {})
        if found is None:
            return self._error(404, "NoSuchKey") if r.method == "GET" else httpx.Response(404)
        data, kind, _ = found
        headers = {"content-type": query.get("response-content-type", kind), "etag": self.etag(key)}
        if "response-content-disposition" in query and "no-name" not in self.faults:
            headers["content-disposition"] = query["response-content-disposition"]
        if r.method == "HEAD":
            return httpx.Response(200, headers={**headers, "content-length": str(len(data))})
        part = re.fullmatch(r"bytes=(\d+)-(\d*)", r.headers.get("range", ""))
        if part and "no-parts" not in self.faults:
            start, end = int(part[1]), min(int(part[2] or len(data)), len(data) - 1)
            headers["content-range"] = f"bytes {start}-{end}/{len(data)}"
            return httpx.Response(206, content=data[start:end + 1], headers=headers)
        return httpx.Response(200, content=data, headers=headers)

    def _list(self, query: dict[str, str]) -> httpx.Response:
        assert query["list-type"] == "2"
        # A token a careless caller breaks: it must come back as it was given.
        after = query.get("continuation-token", "").removeprefix("t+/= &").removesuffix("%")
        keys = [k for k in sorted(self.files) if k > after]
        more = len(keys) > self.page and "short-list" not in self.faults
        found = "".join(f"<Contents><Key>{escape(k)}</Key><Size>{len(self.files[k][0])}</Size>"
                        f"<ETag>{escape(self.etag(k), {chr(34): '&quot;'})}</ETag></Contents>"
                        for k in keys[:self.page])
        token = escape(f"t+/= &{keys[self.page - 1]}%") if more and "no-token" not in self.faults else ""
        return httpx.Response(200, text=(
            '<?xml version="1.0" encoding="UTF-8"?><ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
            f"{found}<IsTruncated>{str(more).lower()}</IsTruncated>"
            f"<NextContinuationToken>{token}</NextContinuationToken></ListBucketResult>"))

    def etag(self, key: str) -> str:
        return f'"{hashlib.md5(self.files[key][0]).hexdigest()}"'


class SecondStandIn(StandIn):
    """The second provider (task 5), with a key that can add, read and list. It
    fails the test on a request that would delete or replace a file."""

    def __init__(self, bucket: str = "bma-resources-copy-test", faults: tuple[str, ...] = ()) -> None:
        super().__init__(bucket, faults=faults)
        self.region = "us-east-005"
        self.address = f"s3.{self.region}.backblazeb2.com"
        self.host = f"{bucket}.{self.address}"

    def _answer(self, r: httpx.Request) -> httpx.Response:
        key = unquote(r.url.path).lstrip("/")
        assert r.method in ("GET", "HEAD", "PUT"), f"{r.method} at the second provider"
        assert r.method != "PUT" or key not in self.files, f"{key} would be replaced"
        out = super()._answer(r)
        if r.method == "PUT" and out.status_code == 200 and "corrupt" in self.faults and "check/" not in key:
            body, kind, acl = self.files[key]
            self.files[key] = (body[:-1] + bytes([body[-1] ^ 1]), kind, acl)
        return out
