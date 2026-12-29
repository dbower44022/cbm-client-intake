"""Minimal EspoCRM REST client.

Self-contained (the repository stays independent of the crmbuilder codebase,
whose ``espo_impl/core/api_client.py`` proves the same pattern). Authenticates
with the dedicated intake API user's key in the ``X-Api-Key`` header
(Technical Design §3.2).

``DryRunEspoClient`` implements the same interface without touching EspoCRM:
it returns synthetic ids and logs the would-be payloads, so the form runs
end-to-end locally without a live instance.
"""

from __future__ import annotations

import asyncio
import base64
import contextvars
import copy
import hashlib
import json
import logging
import re
import time
from typing import Any, Optional, Protocol

import httpx

log = logging.getLogger("cbm_intake.espo")


#: Whether each CRM has the SortedList endpoint: base URL -> (seen, when).
_SORTED_LIST_SEEN: dict[str, tuple[bool, float]] = {}


def _encode_where_clause(prefix: str, clause: dict[str, Any]) -> list[tuple[str, str]]:
    """Serialize one EspoCRM ``where`` clause into bracketed query params.

    Recursive, so it handles nested group clauses (``{"type": "or"|"and",
    "value": [<sub-clause>, ...]}``) as well as leaf clauses
    (``{"type": "contains", "attribute": ..., "value": ...}``). A group clause
    has no ``attribute`` and its ``value`` is a list of sub-clause dicts; a leaf
    filter's ``value`` is a scalar or a list of scalars (e.g. ``type=in``). The
    flat-clause output is byte-for-byte the same as before, so existing filters
    are unaffected.
    """
    out: list[tuple[str, str]] = [(f"{prefix}[type]", clause["type"])]
    if "attribute" in clause:
        out.append((f"{prefix}[attribute]", clause["attribute"]))
    if "value" in clause:
        value = clause["value"]
        if isinstance(value, (list, tuple)):
            for j, item in enumerate(value):
                if isinstance(item, dict):
                    out.extend(_encode_where_clause(f"{prefix}[value][{j}]", item))
                else:
                    out.append((f"{prefix}[value][{j}]", str(item)))
        else:
            out.append((f"{prefix}[value]", str(value)))
    return out


class EspoError(Exception):
    """A create/read against EspoCRM failed."""


class EspoTransportError(EspoError):
    """The CRM could not be reached at all (DNS, connect, TLS, timeout).

    A subclass of :class:`EspoError` so every ``except EspoError`` net —
    router ``_crm_failure`` mapping, best-effort fail-opens, per-target error
    accumulation — also covers transport failures instead of letting raw
    httpx exceptions surface as blank 500s. Always transient: retry
    classification (``worker._is_transient``) treats it as retryable.
    """


_HTTP_STATUS_RE = re.compile(r"HTTP (\d{3})")


def http_error_detail(resp: Any) -> str:
    """``HTTP <status> [<X-Status-Reason>] <body>`` for error messages.

    EspoCRM puts the human reason for many 4xx denials in the
    ``X-Status-Reason`` response HEADER with an EMPTY body (e.g. the Email
    from-address rejection: "Not allowed 'from' address."), so an error
    message built from the body alone reads as a bare "HTTP 403" — which
    cost a live diagnosis round-trip 2026-07-21. Every EspoError raise site
    uses this so the reason is never dropped.
    """
    parts = [f"HTTP {resp.status_code}"]
    reason = (resp.headers.get("x-status-reason") or "").strip()
    if reason:
        parts.append(f"[{reason[:200]}]")
    body = (resp.text or "").strip()
    if body:
        parts.append(body[:300])
    return " ".join(parts)


def _humanize_field(name: str) -> str:
    """``howDidYouHearAboutCBM`` → ``How Did You Hear About CBM``."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    return spaced[:1].upper() + spaced[1:]


def validation_field(exc: Exception) -> Optional[tuple[Optional[str], Optional[str]]]:
    """``(field, rule)`` when ``exc`` is an EspoCRM 400 validation rejection.

    :class:`EspoError` messages embed ``HTTP <status> <body>``; a
    ``validationFailure`` body names the field and the failed rule
    (``{"messageTranslation": {"label": "validationFailure", "data":
    {"field": ..., "type": ...}}}``). Returns ``None`` for anything that isn't
    provably a validation failure. :func:`validation_message` renders this for
    humans; ``core.crm_upsert`` uses the raw pair to decide whether a single
    offending value can be dropped and the write retried.
    """
    text = str(exc)
    m = _HTTP_STATUS_RE.search(text)
    if not m or m.group(1) != "400":
        return None
    start = text.find("{", m.end())
    if start < 0:
        return None
    try:
        body = json.loads(text[start:])
    except ValueError:  # body truncated or not JSON — can't classify it
        return None
    info = body.get("messageTranslation") or {}
    if info.get("label") != "validationFailure":
        return None
    data = info.get("data") or {}
    return data.get("field"), data.get("type")


def validation_message(exc: Exception) -> Optional[str]:
    """A plain-language message when ``exc`` is an EspoCRM 400 validation
    rejection, else ``None``.

    Routers use this to answer with a readable 400 ("the CRM did not accept
    field X") instead of surfacing the raw error as a 502/504 — a bad value is
    the caller's data, not a server fault.
    """
    parsed = validation_field(exc)
    if parsed is None:
        return None
    field, rule = parsed
    label = f"“{_humanize_field(field)}”" if field else "one of the fields"
    reasons = {
        "valid": "has a value the CRM does not accept",
        "required": "is required and is missing",
        "maxLength": "is too long",
    }
    reason = reasons.get(rule) or (
        f"failed the CRM's “{rule}” check" if rule else "failed the CRM's validation"
    )
    return f"The CRM did not accept the save: {label} {reason}. Correct that field and try again."


# The operation prefix every EspoError message starts with ("get Entity/id
# failed: …", "relate Entity/id/link failed: …") — parsed by forbidden_hint.
_FORBIDDEN_OP_RE = re.compile(
    r"^(get|list_related|list|find|create|update|delete|relate|unrelate)\s+([A-Za-z0-9_]+)"
)

# The EspoCRM permission each operation needs: link changes (relate/unrelate)
# require EDIT on the records being linked, not a separate grant.
_OP_PERMISSION = {
    "get": "read", "list": "read", "list_related": "read", "find": "read",
    "create": "create", "update": "edit", "delete": "delete", "relate": "edit", "unrelate": "edit",
}


# For the links users act on by name, say WHAT they picked rather than quoting
# the CRM's link identifier at them (Doug's readable-permission-errors rule).
_LINK_SUBJECT = {
    "additionalMentors": "the {{abbr}} member you selected (their mentor profile)",
    "sessionAttendees": "the contact you selected",
    "engagementContacts": "the contact you selected",
    "contacts": "the contact you selected",
    "sponsorContacts": "the contact you selected",
}

# The record type at the far end of a relationship list the application reads
# (``list_related Entity/id/link``), keyed by (entity, link). A refused list
# is usually a missing read on THOSE records, not on the parent the path
# names: the parent was read moments before (#115, 12-18-26: a funder manager
# whose role cannot read CSession was told to ask for CSponsorProfile read).
# A link missing here is described by its name, never by the parent's type.
_RELATED_ENTITY = {
    ("CEngagement", "engagementSessions"): "CSession",
    ("CPartnerProfile", "sessions"): "CSession",
    ("CSponsorProfile", "sponsorSessions"): "CSession",
    ("CEngagement", "engagementContacts"): "Contact",
    ("CPartnerProfile", "contacts"): "Contact",
    ("CSponsorProfile", "sponsorContacts"): "Contact",
    ("CSponsorProfile", "sponsorContributions"): "CContribution",
}


def is_forbidden(exc: Exception) -> bool:
    """True when a CRM call failed with 403 — a missing ACL grant, not a
    server fault. Matches the FIRST ``HTTP <code>`` in the message (the real
    status precedes the echoed body, so a 403 quoted inside a body can't
    fool it)."""
    m = _HTTP_STATUS_RE.search(str(exc))
    return bool(m) and m.group(1) == "403"


def is_not_found(exc: Exception) -> bool:
    """True when a CRM call failed with 404 — the record is GONE.

    Distinct from :func:`is_forbidden` in the only way that matters to a
    caller: a 403 is a missing grant that an admin can restore and a retry can
    then succeed, while a 404 means the record was deleted (or soft-deleted, so
    an ordinary user no longer sees it at all) and no retry will ever work.
    Best-effort mirrors of app state onto a CRM record use this to tell
    "nothing left to update" apart from "the update failed" — the first is a
    fact to state, the second a warning that something has drifted. Matches the
    FIRST ``HTTP <code>`` in the message, like :func:`is_forbidden`.
    """
    m = _HTTP_STATUS_RE.search(str(exc))
    return bool(m) and m.group(1) == "404"


def validation_failure(exc: Exception) -> Optional[str]:
    """When a CRM call failed with 400 because a FIELD was rejected, say which
    field in words. ``None`` for any other failure.

    EspoCRM answers a bad field value with
    ``HTTP 400 [Field validation failure; entityType: CEvent, field: topic,
    type: valid.]``. That is the user's problem to fix, not an outage, but a
    router that maps every non-403 to 502 tells them the CRM is unavailable —
    which is both wrong and unactionable. Seen live on 2026-09-14: publishing an
    imported recording sent an empty ``topic``, the CRM refused it, and the
    screen said the request failed with no hint that choosing a topic would fix
    it.
    """
    text = str(exc)
    m = _HTTP_STATUS_RE.search(text)
    if not m or m.group(1) != "400":
        return None
    field = re.search(r"field:\s*([A-Za-z0-9_]+)", text)
    if not field:
        return "The CRM rejected one of the values on this form."
    return (
        f"The CRM rejected the value for \u201c{field.group(1)}\u201d. "
        "Choose a valid option and save again."
    )


def forbidden_hint(exc: Exception) -> Optional[str]:
    """When a CRM call was denied, name the missing permission — e.g.
    ``"read access to CClientProfile records"`` — parsed from the
    :class:`EspoError` operation prefix. Routers append this to their
    permission-denied 403s so the user (and the CRM admin they ask) can see
    exactly which grant is missing instead of a generic "no permission".
    Returns ``None`` when the operation can't be determined.

    A relate/unrelate rejected with ``noAccessToForeignRecord`` names the
    LINKED record instead: EspoCRM requires edit on BOTH sides, and that body
    means the denial is on the foreign side (found live 2026-07-20 — a mentor
    attaching a session attendee was told his role lacked edit on CSession
    when the real gap was edit on the client Contact).
    """
    text = str(exc)
    m = _FORBIDDEN_OP_RE.match(text)
    if not m:
        return None
    op, entity = m.group(1), m.group(2)
    if "Assignment failure" in text:
        # EspoCRM's AssignmentChecker, not the scope table: the role's
        # Assignment Permission (not-set reads as "no") refuses a record that
        # is assigned to nobody, or to someone outside what the level allows.
        # Reporting it as a missing create/edit grant sent a user to ask for a
        # grant they already held (found live 2026-10-09, "+ Add funder").
        return (
            f"the Assignment Permission its {entity} write needs — the CRM "
            f"refused the record's assigned user or team, not the {entity} "
            "grant itself"
        )
    if "cannotRelateForbidden" in text or "No foreign record access" in text:
        # A create/update that sets a link (``accountId`` on a Contact, say)
        # needs READ on the record being linked; EspoCRM refuses with this
        # body when the user cannot. Found live 2026-10-09: a funder manager
        # at Contact create was told she lacked Contact create, when the gap
        # was reading the unowned company the contact pointed at.
        fe = re.search(r'"foreignEntityType"\s*:\s*"([A-Za-z0-9_]+)"', text)
        action = re.search(r'"action"\s*:\s*"([a-z]+)"', text)
        what = fe.group(1) if fe else "linked"
        return (
            f"{action.group(1) if action else 'read'} access to the {what} record "
            f"this {entity} links to — the linked record, not the {entity} itself"
        )
    if op in ("relate", "unrelate") and "noAccessToForeignRecord" in text:
        # The link name rides in the op prefix: "relate Entity/id/link failed".
        link = re.match(rf"^{op}\s+\S+/\S+/(\S+)", text)
        link_name = link.group(1) if link else ""
        # Name the thing the user actually picked where we know the link —
        # "the “additionalMentors” link" is developer-speak in a mentor's face.
        known = _LINK_SUBJECT.get(link_name)
        if known:
            from .branding import render_text  # lazy: branding reads settings

            return f"edit access to {render_text(known)} — not to the {entity}"
        via = f" (the “{link_name}” link)" if link_name else ""
        return (
            f"edit access to the record being linked{via} — the linked record "
            f"itself, not the {entity}"
        )
    if op == "list_related":
        # "list_related Entity/id/link failed": the refusal is on the related
        # records, which the path does not name (#115).
        link = re.match(r"^list_related\s+[^/\s]+/[^/\s]+/([A-Za-z0-9_]+)", text)
        if link:
            related = _RELATED_ENTITY.get((entity, link.group(1)))
            if related:
                return (
                    f"read access to {related} records — the records this "
                    f"{entity} lists, not the {entity} itself"
                )
            return (
                f"read access to the records in this {entity}'s "
                f"\u201c{link.group(1)}\u201d list"
            )
    return f"{_OP_PERMISSION[op]} access to {entity} records"


class EspoApi(Protocol):
    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def update(
        self, entity: str, record_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]: ...
    async def find_one(
        self, entity: str, attribute: str, value: str, select: str = "id"
    ) -> Optional[dict[str, Any]]: ...
    async def relate(
        self, entity: str, record_id: str, link: str, related_id: str
    ) -> None: ...
    async def upload_attachment(
        self,
        *,
        filename: str,
        content_type: str,
        data_base64: str,
        related_type: str,
        field: str,
        role: str = "Attachment",
    ) -> str: ...

    async def metadata_enum_options(
        self, entity: str, field: str
    ) -> Optional[list[str]]: ...


def _json_or_none(resp: Any) -> Any:
    """A metadata response's body, or None when there is nothing to parse.

    **EspoCRM answers a metadata key it does not have with HTTP 200 and an
    EMPTY body** (verified on crm-test 2026-10-01:
    ``Metadata?key=entityDefs.CEvent.fields.nonexistentField.options`` → 200,
    ``''``). ``resp.json()`` on that raises ``JSONDecodeError``, which is not an
    ``EspoError``, so no best-effort ``except EspoError`` caught it — and the
    Event Administration editor 500'd on production for every F2/F3 field the
    production CRM did not have yet. "Not there" is a normal answer for a
    feature-detected field; it must read as None, never as a crash.
    """
    body = getattr(resp, "content", b"") or b""
    if not body.strip():
        return None
    # A SCALAR key (``…fields.x.type``) comes back as a bare unquoted string
    # (``wysiwyg``), which is not JSON and reads as None here — so callers
    # read the enclosing dict and index it (sessions.service.live_notes_type,
    # found live 2026-10-11).
    try:
        return resp.json()
    except ValueError:
        return None


# --- per-request CRM call accounting ------------------------------------------
# The web process's timing log (core/app._request_timing) reports, for every API
# request, how many CRM calls it made and how long they took in total — the
# number that explains a slow page. A contextvar is per request under asyncio.
crm_calls: contextvars.ContextVar[Optional[list[float]]] = contextvars.ContextVar(
    "crm_calls", default=None
)


def begin_crm_accounting() -> list[float]:
    """Start counting CRM calls for the current request; returns the ledger
    (one entry per call: its duration in seconds)."""
    ledger: list[float] = []
    crm_calls.set(ledger)
    return ledger


# --- the shared connection pool ---------------------------------------------
# Every EspoClient sends through ONE process-wide httpx.AsyncClient, so a TCP +
# TLS handshake is paid once per pooled connection and reused across calls
# (HTTP keep-alive) rather than once per CRM call. Before v0.245.0 ``_request``
# opened a fresh AsyncClient per call: measured 10-09-26, a fresh-connection
# call to the production CRM cost ~100-125 ms against ~37 ms on a reused
# connection, and a record page makes nine such calls in a row. Credentials
# are NOT pooled — they ride per request in the headers, so the per-user
# token clients and the API-key client share the same sockets safely.
#
# The pool is bound to the running event loop (a client built on one loop
# cannot be used from another — pytest gives every test its own) and rebuilt
# when the loop changes or the pool was closed. ``close_shared_http`` is the
# lifespan hook; a process that never calls it just lets the sockets die.
_pool: Optional[httpx.AsyncClient] = None
_pool_loop: Any = None

# Keep idle connections a little SHORTER than the CRM's nginx keepalive_timeout
# (65 s by default), so we rarely pick a socket the server has already closed.
_POOL_LIMITS = httpx.Limits(
    max_connections=20, max_keepalive_connections=10, keepalive_expiry=55.0
)


def shared_http() -> httpx.AsyncClient:
    """The process-wide HTTP connection pool, built on first use per loop."""
    global _pool, _pool_loop
    loop = asyncio.get_running_loop()
    if _pool is None or _pool.is_closed or _pool_loop is not loop:
        _pool = httpx.AsyncClient(limits=_POOL_LIMITS)
        _pool_loop = loop
    return _pool


async def close_shared_http() -> None:
    """Close the pool (lifespan shutdown). Safe to call when there is none.

    A pool built on an earlier event loop is dropped, not closed: closing it
    would touch that dead loop and raise "Event loop is closed", and its
    sockets died with the loop. Only tests run more than one loop.
    """
    global _pool, _pool_loop
    pool, loop, _pool, _pool_loop = _pool, _pool_loop, None, None
    if pool is None or pool.is_closed:
        return
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    if loop is running:
        await pool.aclose()

# --- the metadata cache -------------------------------------------------------
# Field definitions, layouts, labels and enum options are read from the CRM on
# every request — a session-tool record page made six such reads in a row, and
# nothing above the client remembered them across requests (the per-request
# caches in directory/ and sessions/ end with the request). They now live here
# for ``CRM_METADATA_CACHE_SECONDS`` (default 60; 0 disables), keyed by the CRM
# address AND the caller's identity — a user with a team layout set, or an
# admin (who gets more of the metadata tree), never sees another's copy.
#
# ARMED, not merely configured: only the web process and the worker switch it
# on (``arm_metadata_cache`` from ``create_app`` / ``worker.main``). A script
# that builds an EspoClient — the CRM-plan applier above all, which creates a
# field and then reads the metadata back to prove it landed — gets exact reads,
# because a cached "absent" there would read as "the build failed".
#
# Values are deep-copied on the way out so a caller that edits what it got
# (dropping a field, say) cannot corrupt the next reader's copy. Errors are
# never cached; an empty body (``None``, "the CRM has no such key") is — an
# absence is as stable as a presence inside the window, and a feature-detected
# field therefore appears within a minute of its build, never a deploy.
_meta_cache: dict[tuple, tuple[float, Any]] = {}
_meta_armed = False
_META_CACHE_MAX = 4000


def arm_metadata_cache(on: bool = True) -> None:
    """Switch the cache on for this process (the web app and the worker do)."""
    global _meta_armed
    _meta_armed = on
    if not on:
        _meta_cache.clear()


def clear_metadata_cache() -> None:
    _meta_cache.clear()


def _metadata_ttl() -> float:
    if not _meta_armed:
        return 0.0
    try:
        from .config import get_settings  # lazy — config is the import root

        return float(get_settings().crm_metadata_cache_seconds or 0)
    except Exception:  # noqa: BLE001 — a settings fault never breaks a read
        return 0.0


class EspoClient:
    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        timeout: int = 20,
        *,
        auth_headers: Optional[dict[str, str]] = None,
    ) -> None:
        self._base = base_url.rstrip("/") + "/api/v1"
        # Either the shared service API key (X-Api-Key) or, for the assignment
        # tool, a per-user ``Espo-Authorization`` token header so EspoCRM runs
        # the request as that logged-in user and enforces their ACL.
        self._headers = auth_headers if auth_headers is not None else {"X-Api-Key": api_key}
        self._timeout = timeout
        # The metadata cache's identity key: a digest of the credential, so the
        # cache never holds a token in a key and two clients for the same user
        # share an entry.
        self._identity = hashlib.sha256(
            "\n".join(f"{k}={v}" for k, v in sorted(self._headers.items())).encode()
        ).hexdigest()[:16]

    async def _cached(self, kind: str, key: str, fetch):
        """Serve ``fetch()`` from the metadata cache when it is armed."""
        ttl = _metadata_ttl()
        if ttl <= 0:
            return await fetch()
        ck = (self._base, self._identity, kind, key)
        now = time.monotonic()
        hit = _meta_cache.get(ck)
        if hit is not None and hit[0] > now:
            return copy.deepcopy(hit[1])
        value = await fetch()
        if len(_meta_cache) >= _META_CACHE_MAX:
            for stale in [k for k, (exp, _) in _meta_cache.items() if exp <= now]:
                _meta_cache.pop(stale, None)
            if len(_meta_cache) >= _META_CACHE_MAX:
                _meta_cache.clear()
        _meta_cache[ck] = (now + ttl, copy.deepcopy(value))
        return value

    @classmethod
    def for_user_token(
        cls, base_url: str, user_name: str, token: str, timeout: int = 20
    ) -> "EspoClient":
        """Build a client that authenticates as ``user_name`` via their auth token.

        EspoCRM accepts the login auth token in place of the password in the
        ``Espo-Authorization`` header (base64 of ``userName:token``), flagged by
        ``Espo-Authorization-By-Token``. Requests then run as that user.
        """
        cred = base64.b64encode(f"{user_name}:{token}".encode()).decode()
        return cls(
            base_url,
            timeout=timeout,
            auth_headers={
                "Espo-Authorization": cred,
                "Espo-Authorization-By-Token": "true",
            },
        )

    async def _request(
        self,
        method: str,
        url: str,
        *,
        op: str,
        params: Any = None,
        json_body: Any = None,
    ) -> httpx.Response:
        """Every HTTP call funnels through here so transport-level failures
        (DNS, connect, TLS, timeout) raise :class:`EspoTransportError` instead
        of raw httpx exceptions that would bypass every ``except EspoError``
        net (P0-3, reliability review 2026-07-17). The message names the
        operation and the CRM host — never credentials (those live only in
        headers, which httpx error text does not include)."""
        ledger = crm_calls.get()
        started = time.perf_counter() if ledger is not None else 0.0
        try:
            return await self._send(method, url, op=op, params=params, json_body=json_body)
        finally:
            if ledger is not None:
                ledger.append(time.perf_counter() - started)

    async def _send(
        self, method: str, url: str, *, op: str, params: Any, json_body: Any
    ) -> httpx.Response:
        try:
            try:
                return await shared_http().request(
                    method, url, params=params, json=json_body,
                    headers=self._headers, timeout=self._timeout,
                )
            except httpx.RemoteProtocolError:
                # A pooled connection the server closed while idle fails on
                # first use with "server disconnected" rather than a clean
                # refusal. The pool drops that socket; one retry on a fresh
                # one is safe for a READ, and only a read — a write must
                # never be replayed on a guess.
                if method.upper() != "GET":
                    raise
                return await shared_http().request(
                    method, url, params=params, json=json_body,
                    headers=self._headers, timeout=self._timeout,
                )
        except httpx.HTTPError as exc:
            host = httpx.URL(url).host
            raise EspoTransportError(
                f"{op} failed: could not reach the CRM ({host}): "
                f"{type(exc).__name__}: {exc}"
            ) from exc

    async def get(
        self, entity: str, record_id: str, select: Optional[str] = None
    ) -> dict[str, Any]:
        params = {"select": select} if select else None
        resp = await self._request(
            "GET", f"{self._base}/{entity}/{record_id}",
            op=f"get {entity}/{record_id}", params=params,
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"get {entity}/{record_id} failed: {http_error_detail(resp)}"
            )
        return resp.json()

    async def list(
        self,
        entity: str,
        *,
        where: Optional[list[dict[str, Any]]] = None,
        select: Optional[str] = None,
        max_size: int = 50,
        offset: int = 0,
        order_by: Optional[str] = None,
        order: Optional[str] = None,
    ) -> dict[str, Any]:
        """List records. Returns the raw EspoCRM ``{"total", "list"}`` envelope."""
        params: list[tuple[str, str]] = [("maxSize", str(max_size))]
        if offset:
            params.append(("offset", str(offset)))
        if select:
            params.append(("select", select))
        if order_by:
            params.append(("orderBy", order_by))
        if order:
            params.append(("order", order))
        for i, clause in enumerate(where or []):
            params.extend(_encode_where_clause(f"where[{i}]", clause))
        resp = await self._request(
            "GET", f"{self._base}/{entity}", op=f"list {entity}", params=params
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"list {entity} failed: {http_error_detail(resp)}"
            )
        return resp.json()

    async def sorted_list(
        self,
        entity: str,
        order: list[tuple[str, str]],
        *,
        where: Optional[list[dict[str, Any]]] = None,
        select: Optional[str] = None,
        max_size: int = 50,
        offset: int = 0,
    ) -> Optional[dict[str, Any]]:
        """A page sorted on several columns, through the CRM's own
        ``SortedList`` endpoint (sorted-list-crm-handoff.md). Returns
        ``{"list": [...]}`` — no total — or None when this CRM does not have
        the endpoint (remembered per CRM for ten minutes). Raises EspoError on
        any other refusal."""
        import time as _time

        known = _SORTED_LIST_SEEN.get(self._base)
        if known is not None and known[0] is False and _time.monotonic() - known[1] < 600:
            return None
        params: list[tuple[str, str]] = [
            ("maxSize", str(max_size)),
            ("orderList", ",".join(f"{c}:{'desc' if d == 'desc' else 'asc'}" for c, d in order)),
        ]
        if offset:
            params.append(("offset", str(offset)))
        if select:
            params.append(("select", select))
        for i, clause in enumerate(where or []):
            params.extend(_encode_where_clause(f"where[{i}]", clause))
        resp = await self._request(
            "GET", f"{self._base}/SortedList/{entity}", op=f"sorted list {entity}", params=params
        )
        if resp.status_code == 404:
            _SORTED_LIST_SEEN[self._base] = (False, _time.monotonic())
            return None
        if resp.status_code >= 400:
            raise EspoError(f"sorted list {entity} failed: {http_error_detail(resp)}")
        _SORTED_LIST_SEEN[self._base] = (True, _time.monotonic())
        return resp.json()

    async def list_related(
        self,
        entity: str,
        record_id: str,
        link: str,
        *,
        select: Optional[str] = None,
        max_size: int = 200,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List the records on a hasMany/manyMany link of ``entity/record_id``."""
        params: list[tuple[str, str]] = [("maxSize", str(max_size))]
        if offset:
            params.append(("offset", str(offset)))
        if select:
            params.append(("select", select))
        resp = await self._request(
            "GET", f"{self._base}/{entity}/{record_id}/{link}",
            op=f"list_related {entity}/{record_id}/{link}", params=params,
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"list_related {entity}/{record_id}/{link} failed: "
                f"{http_error_detail(resp)}"
            )
        return resp.json()

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        resp = await self._request(
            "POST", f"{self._base}/{entity}", op=f"create {entity}", json_body=payload
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"create {entity} failed: {http_error_detail(resp)}"
            )
        return resp.json()

    async def update(
        self, entity: str, record_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        resp = await self._request(
            "PUT", f"{self._base}/{entity}/{record_id}",
            op=f"update {entity}/{record_id}", json_body=payload,
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"update {entity}/{record_id} failed: "
                f"{http_error_detail(resp)}"
            )
        return resp.json()

    async def delete(self, entity: str, record_id: str) -> None:
        """Delete one record. The intake API user's role has NO delete grant
        (by design) — this exists for ADMIN-credentialed clients only (e.g.
        the internal-conversation cleanup running as the provisioning
        service account)."""
        resp = await self._request(
            "DELETE", f"{self._base}/{entity}/{record_id}",
            op=f"delete {entity}/{record_id}",
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"delete {entity}/{record_id} failed: {http_error_detail(resp)}"
            )

    async def find_one(
        self, entity: str, attribute: str, value: str, select: str = "id"
    ) -> Optional[dict[str, Any]]:
        params = [
            ("select", select),
            ("maxSize", "1"),
            ("where[0][type]", "equals"),
            ("where[0][attribute]", attribute),
            ("where[0][value]", value),
        ]
        resp = await self._request(
            "GET", f"{self._base}/{entity}", op=f"find {entity}", params=params
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"find {entity} failed: {http_error_detail(resp)}"
            )
        rows = resp.json().get("list") or []
        return rows[0] if rows else None

    async def relate(
        self, entity: str, record_id: str, link: str, related_id: str
    ) -> None:
        """Add a record to a hasMany/manyMany link (EspoCRM relationship POST)."""
        resp = await self._request(
            "POST", f"{self._base}/{entity}/{record_id}/{link}",
            op=f"relate {entity}/{record_id}/{link}", json_body={"id": related_id},
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"relate {entity}/{record_id}/{link} failed: "
                f"{http_error_detail(resp)}"
            )

    async def unrelate(
        self, entity: str, record_id: str, link: str, related_id: str
    ) -> None:
        """Remove a record from a hasMany/manyMany link (relationship DELETE).

        The id goes in the request BODY — EspoCRM's documented form. The
        path-suffix variant (…/{link}/{related_id}) 404s on crm-test
        (found live 2026-07-12 unlinking an engagement contact).
        """
        resp = await self._request(
            "DELETE", f"{self._base}/{entity}/{record_id}/{link}",
            op=f"unrelate {entity}/{record_id}/{link} ({related_id})",
            json_body={"id": related_id},
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"unrelate {entity}/{record_id}/{link} ({related_id}) failed: "
                f"{http_error_detail(resp)}"
            )

    async def metadata(self, key: str) -> Any:
        """Fetch an arbitrary EspoCRM metadata key (e.g. an entity's field defs).
        Cached when the metadata cache is armed (see the module note)."""
        return await self._cached("metadata", key, lambda: self._metadata_live(key))

    async def _metadata_live(self, key: str) -> Any:
        resp = await self._request(
            "GET", f"{self._base}/Metadata", op=f"metadata {key}", params={"key": key}
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"metadata {key} failed: {http_error_detail(resp)}"
            )
        return _json_or_none(resp)

    async def app_user(self) -> dict[str, Any]:
        """The ``App/user`` payload for the current auth — includes the user's
        ACL table (per-entity create/read/edit/delete levels)."""
        resp = await self._request("GET", f"{self._base}/App/user", op="get App/user")
        if resp.status_code >= 400:
            raise EspoError(f"App/user failed: {http_error_detail(resp)}")
        return resp.json()

    async def layout(self, entity: str, name: str = "list") -> Any:
        """An EspoCRM UI layout for ``entity`` (``GET {entity}/layout/{name}``).

        ``list`` returns the grid columns as ``[{name, link?, width?,
        notSortable?}, ...]`` — exactly the CRM's list view — and ``detail``
        returns the detail panels (``[{rows:[[{name}...]], customLabel/tabLabel,
        ...}]``). Used so directory grids/detail views MATCH the CRM's own
        layout and stay in sync automatically. Readable by any authenticated
        user (the CRM front-end fetches these too). Cached when armed."""
        return await self._cached(
            "layout", f"{entity}/{name}", lambda: self._layout_live(entity, name)
        )

    async def _layout_live(self, entity: str, name: str) -> Any:
        resp = await self._request(
            "GET", f"{self._base}/{entity}/layout/{name}",
            op=f"layout {entity}/{name}",
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"layout {entity}/{name} failed: {http_error_detail(resp)}"
            )
        return resp.json()

    async def i18n(self, scope: str) -> dict[str, Any]:
        """The CRM's translated labels for ``scope`` (``GET I18n?scope=…``).

        ``{"<scope>": {"fields": {field: label, ...}, "labels": {...}, ...}}`` —
        so a grid header reads exactly like the CRM ("CBM Email", not a
        humanized guess). Address sub-fields can be absent; callers fall back to
        a humanizer for those. Cached when armed."""
        return await self._cached("i18n", scope, lambda: self._i18n_live(scope))

    async def _i18n_live(self, scope: str) -> dict[str, Any]:
        resp = await self._request(
            "GET", f"{self._base}/I18n", op=f"i18n {scope}", params={"scope": scope}
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"i18n {scope} failed: {http_error_detail(resp)}"
            )
        data = resp.json()
        return data if isinstance(data, dict) else {}

    async def metadata_enum_options(
        self, entity: str, field: str
    ) -> Optional[list[str]]:
        """The live option set of an enum/multiEnum field, for schema-drift checks.

        Returns None if the field/options aren't found (so callers can skip it).
        Cached when armed, under the same key as the equivalent ``metadata``.
        """
        key = f"entityDefs.{entity}.fields.{field}.options"
        options = await self._cached(
            "metadata", key, lambda: self._enum_options_live(entity, field, key)
        )
        return options if isinstance(options, list) else None

    async def _enum_options_live(self, entity: str, field: str, key: str) -> Any:
        resp = await self._request(
            "GET", f"{self._base}/Metadata",
            op=f"metadata {entity}.{field}", params={"key": key},
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"metadata {entity}.{field} failed: {http_error_detail(resp)}"
            )
        return _json_or_none(resp)

    async def upload_attachment(
        self,
        *,
        filename: str,
        content_type: str,
        data_base64: str,
        related_type: str,
        field: str,
        role: str = "Attachment",
    ) -> str:
        # EspoCRM expects the file as a data URL; the attachment is bound to the
        # target entity/field so it links when the record is created. Role
        # "Inline Attachment" = an image referenced from inside a wysiwyg
        # field's HTML (?entryPoint=attachment&id=…) — EspoCRM's Wysiwyg saver
        # relates it to the record on the record save.
        body = {
            "name": filename,
            "type": content_type,
            "role": role,
            "relatedType": related_type,
            "field": field,
            "file": f"data:{content_type};base64,{data_base64}",
        }
        resp = await self._request(
            "POST", f"{self._base}/Attachment", op="create Attachment", json_body=body
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"upload attachment failed: {http_error_detail(resp)}"
            )
        return resp.json()["id"]

    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]:
        """The attachment's raw bytes + content type. Runs under this client's
        credentials, so EspoCRM ACL-checks access against the related record —
        the browser can't reach the CRM directly, callers proxy through this."""
        resp = await self._request(
            "GET", f"{self._base}/Attachment/file/{attachment_id}",
            op=f"get Attachment/file/{attachment_id}",
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"download attachment {attachment_id} failed: {http_error_detail(resp)}"
            )
        content_type = resp.headers.get("content-type", "application/octet-stream")
        return resp.content, content_type

    async def email_template_prepare(
        self,
        template_id: str,
        *,
        parent_type: Optional[str] = None,
        parent_id: Optional[str] = None,
        email_address: Optional[str] = None,
        related_type: Optional[str] = None,
        related_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """EspoCRM's server-side template render (``POST EmailTemplate/{id}/prepare``).

        The CRM resolves every placeholder itself — this app never substitutes
        (Decision ET-D1). ``parent_type``/``parent_id`` feed ``{Parent.*}`` and
        ``{<ParentType>.*}``; ``email_address`` independently resolves
        ``{Person.*}`` from a Contact/Lead/Account/User carrying that address;
        ``related_type``/``related_id`` add ONE more record to the render
        context under its own type — how ``{CMentorProfile.*}`` resolves (the
        processor only substitutes entities present in its context hash). ACL
        is enforced server-side against this client's user (403 = no template
        read access; an unreadable parent/related is silently dropped from the
        context). Returns ``{subject, body, isHtml, attachmentsIds,
        attachmentsNames}``; the attachment ids are fresh CLONES owned by the
        acting user. (Verified against crm-test EspoCRM 9.3.6, 2026-07-16/17.)
        """
        payload: dict[str, Any] = {}
        if parent_type and parent_id:
            payload["parentType"] = parent_type
            payload["parentId"] = parent_id
        if email_address:
            payload["emailAddress"] = email_address
        if related_type and related_id:
            payload["relatedType"] = related_type
            payload["relatedId"] = related_id
        resp = await self._request(
            "POST", f"{self._base}/EmailTemplate/{template_id}/prepare",
            op=f"prepare EmailTemplate/{template_id}", json_body=payload,
        )
        if resp.status_code >= 400:
            raise EspoError(
                f"prepare EmailTemplate/{template_id} failed: "
                f"{http_error_detail(resp)}"
            )
        return resp.json()

    async def action(self, method: str, path: str, payload: Any = None) -> Any:
        """One call to a CRM endpoint that is not a record, such as
        ``POST UserSecurity/password/recovery`` (User Administration). The
        answer is parsed JSON, or None for an empty body. A write is never
        retried (``_send``)."""
        resp = await self._request(
            method.upper(), f"{self._base}/{path.lstrip('/')}",
            op=f"{method.lower()} {path}", json_body=payload,
        )
        if resp.status_code >= 400:
            raise EspoError(f"{method.lower()} {path} failed: {http_error_detail(resp)}")
        if not (resp.text or "").strip():
            return None
        try:
            return resp.json()
        except ValueError:
            return None


class DryRunEspoClient:
    """No-op client for local development; never contacts EspoCRM."""

    def __init__(self) -> None:
        self._counter = 0

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._counter += 1
        fake_id = f"dryrun-{entity.lower()}-{self._counter:04d}"
        log.info("DRY_RUN create %s -> %s  payload=%s", entity, fake_id, payload)
        return {"id": fake_id, **payload}

    async def update(
        self, entity: str, record_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        log.info("DRY_RUN update %s/%s  payload=%s", entity, record_id, payload)
        return {"id": record_id, **payload}

    async def find_one(
        self, entity: str, attribute: str, value: str, select: str = "id"
    ) -> Optional[dict[str, Any]]:
        log.info("DRY_RUN find_one %s %s=%s -> None", entity, attribute, value)
        return None

    async def relate(
        self, entity: str, record_id: str, link: str, related_id: str
    ) -> None:
        log.info("DRY_RUN relate %s/%s/%s -> %s", entity, record_id, link, related_id)

    async def upload_attachment(
        self,
        *,
        filename: str,
        content_type: str,
        data_base64: str,
        related_type: str,
        field: str,
        role: str = "Attachment",
    ) -> str:
        self._counter += 1
        fake_id = f"dryrun-attachment-{self._counter:04d}"
        log.info(
            "DRY_RUN upload_attachment %s (%s, %d b64 chars) -> %s for %s.%s",
            filename, content_type, len(data_base64), fake_id, related_type, field,
        )
        return fake_id

    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]:
        # A 1x1 transparent PNG, so a dry-run photo fetch renders something.
        log.info("DRY_RUN download_attachment %s -> 1x1 png", attachment_id)
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
            "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
        )
        return png, "image/png"

    async def metadata_enum_options(self, entity: str, field: str):
        # No live CRM to validate against; None => callers skip enum sanitization.
        log.info("DRY_RUN metadata_enum_options %s.%s -> None", entity, field)
        return None

    async def email_template_prepare(
        self,
        template_id: str,
        *,
        parent_type: Optional[str] = None,
        parent_id: Optional[str] = None,
        email_address: Optional[str] = None,
        related_type: Optional[str] = None,
        related_id: Optional[str] = None,
    ) -> dict[str, Any]:
        log.info(
            "DRY_RUN email_template_prepare %s parent=%s/%s email=%s related=%s/%s",
            template_id, parent_type, parent_id, email_address, related_type, related_id,
        )
        return {
            "subject": "Dry-run template subject",
            "body": "<p>Dry-run rendered template body.</p>",
            "isHtml": True,
            "attachmentsIds": [],
            "attachmentsNames": {},
        }
