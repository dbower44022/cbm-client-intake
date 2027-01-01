"""The one way from the local copy to the Association's CRM.

The local copy has no network. Its CRM address is this gate, a socket file,
which reads each request and passes on only what a verification may do:

- **Reading**, as the training member who is signed in.
- **Making a record** of the kinds in :data:`MAY_MAKE`, and changing or deleting
  **a record this run made**. Nothing else is changed: no other record, no
  user, no role, no setting, no message, no note to the stream (the CRM mails
  people about notes), no password request.
- **Never with an organisation-wide key**: the local copy has none, and a
  request that carries one is refused.

So the rule "save only on a record you made" holds whatever Claude, a report or
a repair does. Every record made is listed, and the findings carry the list.
"""

from __future__ import annotations

import json
import re
import socketserver
import threading
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Mapping, Optional

import httpx

from . import reach

#: The kinds of record a check may make. Not a member's profile, which is a person.
MAY_MAKE = frozenset("""Account Contact Attachment CActionItem CClientProfile CContribution CEngagement CEvent
CEventRegistration CGrant CGrantDeliverable CInformationRequest CPartnerAssociation CPartnerProfile CSession
CSponsorProfile""".split())
_ID = r"([A-Za-z0-9]{10,40})"
_CREATE = re.compile(r"^/api/v1/([A-Z][A-Za-z]+)$")
_ONE = re.compile(r"^/api/v1/([A-Z][A-Za-z]+)/" + _ID + r"(?:/([a-zA-Z]+))?(?:/[A-Za-z0-9]+)?$")
_PREPARE = re.compile(r"^/api/v1/EmailTemplate/" + _ID + r"/prepare$")
_SIGN_OUT = "/api/v1/App/action/destroyAuthToken"
_PASS_ON = ("espo-authorization", "authorization", "espo-authorization-by-token", "content-type", "accept", "x-skip-duplicate-check",
            "x-no-total")
MAX_BODY = 30 * 1024 * 1024


class Gate:
    """Judges and forwards requests, and remembers the records made."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client
        self.made: dict[str, str] = {}              # id: kind
        self.refused: list[str] = []
        self._lock = threading.Lock()

    def judge(self, method: str, path: str, headers: Mapping[str, str]) -> str:
        """Why the request is refused; empty when it may pass."""
        given = {k.lower() for k in headers}
        if "x-api-key" in given or "x-hmac-authorization" in given:
            return "the local copy has no organisation-wide key, so this part of the application does not work here"
        if not path.startswith("/api/v1/") or ".." in path or "%" in path or "//" in path:
            return "this is not an address of the CRM's API"
        if method in ("GET", "HEAD"):
            return ""
        if method == "POST" and (path == _SIGN_OUT or _PREPARE.match(path)):
            return ""
        make, one = _CREATE.match(path), _ONE.match(path)
        if method == "POST" and make:
            return "" if make.group(1) in MAY_MAKE else f"a check never makes a {make.group(1)}"
        if method in ("PUT", "PATCH", "DELETE", "POST") and one:
            return "" if one.group(2) in self.made and self.made[one.group(2)] == one.group(1) else \
                f"a check changes only records it made in this run, and this {one.group(1)} is not one"
        return "a check never does this in the CRM"

    def answer(self, method: str, target: str, headers: Mapping[str, str], body: bytes) -> tuple[int, str, bytes]:
        path, _, query = target.partition("?")
        why = self.judge(method, path, headers)
        if why:
            with self._lock:
                self.refused.append(f"{method} {path}: {why}")
            return 403, "application/json", json.dumps({"message": "Refused by the local copy: " + why}).encode()
        passed = {k: v for k, v in headers.items() if k.lower() in _PASS_ON}
        try:
            r = self._client.request(method, reach.CRM + path + ("?" + query if query else ""), headers=passed, content=body or None,
                                     timeout=60)
        except (httpx.HTTPError, reach.Refused) as exc:
            return 502, "application/json", json.dumps({"message": f"The CRM was not reached ({type(exc).__name__})."}).encode()
        make = _CREATE.match(path)
        if method == "POST" and make and r.status_code in (200, 201):
            new = _made(r)
            if new:
                with self._lock:
                    self.made[new] = make.group(1)
        return r.status_code, r.headers.get("content-type", "application/json"), r.content

    def records(self) -> list[str]:
        """The records made in this run, for the findings."""
        with self._lock:
            return [f"{kind} {id_}" for id_, kind in self.made.items()][:50]


def _made(r: httpx.Response) -> Optional[str]:
    try:
        found: Any = r.json()
    except ValueError:
        return None
    return found.get("id") if isinstance(found, dict) and isinstance(found.get("id"), str) else None


class _Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 128


def serve(gate: Gate, path: Path) -> _Server:
    """The gate on a socket file, until ``shutdown()``."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def address_string(self) -> str:
            return "local copy"

        def log_message(self, *args: Any) -> None:
            """Nothing: a request can carry a sign-in."""

        def _any(self) -> None:
            length = self.headers.get("content-length") or "0"
            if not length.isdigit() or int(length) > MAX_BODY or self.headers.get("transfer-encoding"):
                self.close_connection = True
                status, kind, out = 413, "application/json", b'{"message":"Too large"}'
            else:
                status, kind, out = gate.answer(self.command, self.path, dict(self.headers.items()), self.rfile.read(int(length)))
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(out)

        do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = _any

    server = _Server(str(path), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
