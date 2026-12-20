"""The chapter's side of central services (prds/central-services-plan.md CS5,
phase 1): enroll once, then check in.

:func:`run_once` is called by the worker every minute while
``CENTRAL_REPORTING`` is on, and by System Settings' *Check now*. It

1. trades a waiting enrollment code for the chapter's token (``POST
   /central/api/v1/enroll``), keeps the token encrypted, and clears the code
   from System Settings;
2. checks in (``POST /central/api/v1/handshake``) right after enrolling and
   then every :data:`HANDSHAKE_SECONDS`, carrying this application's version,
   release tag and API version as every request to the central system does
   (:func:`headers`);
3. records the outcome in words for System Settings' Feature readiness card;
4. with ``COURSES_FROM_CENTRAL`` on, asks for the published courses' version
   on the same check-in and fetches them when it changed
   (``courses/sync.check_in``; prds/145-course-editor-plan.md D9, task 4).

A token is only ever sent to the address it came from. Answers are read
tolerantly: a field the central system does not send is treated as absent,
and fields this chapter does not know are ignored (central/CLAUDE.md, "How the
API is versioned").
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from central import contract
from core.enrollment import clean_code, digest
from core.version import __version__

log = logging.getLogger("cbm_intake.reporting")

HANDSHAKE_SECONDS = 300
TIMEOUT_SECONDS = 15
CODE_KEY = "central_enrollment_code"
ACTOR = "Central services connection"
STATUS_WORDS = {"enrolling": "Enrolling", "active": "Active", "suspended": "Suspended",
                "left": "Left the network"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _cipher(settings: Any):
    key = (getattr(settings, "app_encryption_key", "") or "").strip()
    if not key:
        return None
    try:
        from core.crypto import SecretCipher

        return SecretCipher(key)
    except Exception as exc:  # noqa: BLE001 — no cipher is a reported state, not a crash
        log.warning("central services: the encryption key is unusable: %s", exc)
        return None


def headers(settings: Any, token: str = "") -> dict[str, str]:
    """The handshake every request to the central system carries."""
    out = {contract.HEADER_VERSION: __version__,
           contract.HEADER_RELEASE: getattr(settings, "release_tag", "") or "",
           contract.HEADER_API: contract.API_VERSION,
           "Content-Type": "application/json"}
    if token:
        out["Authorization"] = f"Bearer {token}"
    return out


def _url(settings: Any) -> str:
    return (getattr(settings, "central_services_url", "") or "").strip().rstrip("/")


def _detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        body = None
    if isinstance(body, dict) and isinstance(body.get("detail"), str):
        return body["detail"]
    if resp.status_code == 404:
        return ("The central system answered Not found: central services may not be switched "
                "on there, or the address is not a central system.")
    return f"The central system answered with an error (HTTP {resp.status_code})."


async def _post(url: str, settings: Any, token: str = "", body: Optional[dict] = None,
                transport: Any = None) -> httpx.Response:
    async with httpx.AsyncClient(transport=transport, timeout=TIMEOUT_SECONDS) as client:
        return await client.post(url, json=body or {}, headers=headers(settings, token))


def _seen(answer: dict, when: datetime) -> dict[str, Any]:
    chapter = answer.get("chapter") if isinstance(answer.get("chapter"), dict) else {}
    heard = when
    try:
        if answer.get("heardAt"):
            heard = datetime.fromisoformat(str(answer["heardAt"]))
    except ValueError:
        pass
    return {"chapter_name": str(chapter.get("name") or "")[:120],
            "chapter_status": str(chapter.get("status") or "")[:16],
            "central_api_version": str(answer.get("apiVersion") or "")[:16],
            "heard_at": heard}


async def _clear_code(settings: Any, settings_store: Any) -> bool:
    """Remove the used code from System Settings. False when it cannot be
    removed here (set in the deployment's configuration, or no database)."""
    if settings_store is None:
        return False
    try:
        cleared = await settings_store.clear(CODE_KEY, actor=ACTOR,
                                             reason="Used: traded for this chapter's token.")
        if cleared:
            from core.settings_store import refresh_into_config

            await refresh_into_config(settings_store, settings)
        return bool(cleared)
    except Exception as exc:  # noqa: BLE001 — the token is kept either way
        log.warning("central services: the used enrollment code could not be cleared: %s", exc)
        return False


async def _enroll(settings: Any, store: Any, settings_store: Any, code: str, url: str,
                  cipher: Any, transport: Any, when: datetime) -> bool:
    """True when the code was traded for a token."""
    try:
        resp = await _post(url + contract.ENDPOINTS["enroll"]["path"], settings,
                           body={"code": code}, transport=transport)
    except httpx.HTTPError as exc:
        await store.save(attempt_at=when, result="unreachable",
                         message=f"The central system at {url} could not be reached ({exc.__class__.__name__}). "
                                 "The worker tries again within a minute.")
        return False
    if resp.status_code >= 500:
        await store.save(attempt_at=when, result="unreachable", message=_detail(resp)
                         + " The worker tries again within a minute.")
        return False
    if resp.status_code != 200:
        fresh = await store.get() or {}
        if fresh.get("token") and fresh.get("enrolled_at") and fresh["enrolled_at"] >= when:
            return True  # another process traded the same code a moment earlier
        await store.save(attempt_at=when, result="refused", spent_code_hash=digest(code),
                         message="The central system refused the enrollment code: " + _detail(resp)
                                 + " Enter a new code to try again.")
        await _clear_code(settings, settings_store)
        return False
    answer = resp.json() if resp.content else {}
    token = str(answer.get("token") or "") if isinstance(answer, dict) else ""
    if not token:
        await store.save(attempt_at=when, result="error", spent_code_hash=digest(code),
                         message="The central system accepted the code but sent no token.")
        return False
    cleared = await _clear_code(settings, settings_store)
    await store.save(central_url=url, token=cipher.encrypt(token), enrolled_at=when,
                     attempt_at=when, result="ok", spent_code_hash=digest(code),
                     message="" if cleared else (
                         "Enrolled. The enrollment code is set in the deployment's configuration, "
                         "not on this page, so remove it there."),
                     **_seen(answer, when))
    log.info("central services: enrolled at %s as %s", url, answer.get("chapter"))
    return True


async def _handshake(settings: Any, store: Any, link: dict[str, Any], url: str, cipher: Any,
                     transport: Any, when: datetime) -> None:
    try:
        token = cipher.decrypt(link["token"])
    except Exception:  # noqa: BLE001 — a token locked with a retired key
        await store.save(attempt_at=when, result="error",
                         message="The stored token cannot be unlocked with this application's "
                                 "encryption key. Enter a new enrollment code.")
        return
    try:
        resp = await _post(url + contract.ENDPOINTS["handshake"]["path"], settings, token=token,
                           transport=transport)
    except httpx.HTTPError as exc:
        await store.save(attempt_at=when, result="unreachable",
                         message=f"The central system at {url} could not be reached "
                                 f"({exc.__class__.__name__}). The worker tries again in a few minutes.")
        return
    if resp.status_code == 200:
        answer = resp.json() if resp.content else {}
        await store.save(attempt_at=when, result="ok", message="",
                         **_seen(answer if isinstance(answer, dict) else {}, when))
        return
    if resp.status_code in (401, 403):
        await store.save(attempt_at=when, result="refused",
                         message="The central system refused this chapter's request: " + _detail(resp))
        return
    await store.save(attempt_at=when, result="unreachable",
                     message=_detail(resp) + " The worker tries again in a few minutes.")


async def run_once(settings: Any, store: Any, settings_store: Any = None, *, force: bool = False,
                   transport: Any = None, now: Optional[datetime] = None) -> dict[str, Any]:
    """One pass: enroll if a code waits, check in when due. Returns the status."""
    when = now or _now()
    if not settings.central_reporting or store is None:
        return status(settings, await store.get() if store is not None else None)
    url = _url(settings)
    cipher = _cipher(settings)
    link = await store.get() or {}
    if url and cipher is not None:
        code = clean_code(getattr(settings, CODE_KEY, "") or "")
        if code and digest(code) != link.get("spent_code_hash"):
            if await _enroll(settings, store, settings_store, code, url, cipher, transport, when):
                force = True
            link = await store.get() or {}
        if link.get("token") and link.get("central_url") == url:
            last = link.get("attempt_at")
            if force or last is None or when - last >= timedelta(seconds=HANDSHAKE_SECONDS):
                await _handshake(settings, store, link, url, cipher, transport, when)
                link = await store.get() or {}
        if getattr(settings, "courses_from_central", False) and link.get("token"):
            try:
                from courses import sync as course_sync

                await course_sync.check_in(settings, store, transport=transport, force=force,
                                           now=when)
            except Exception:  # noqa: BLE001 — the courses never stop the check-in
                log.exception("central services: the courses could not be checked")
    return status(settings, link or None)


def code_waiting(settings: Any, link: Optional[dict[str, Any]]) -> bool:
    code = clean_code(getattr(settings, CODE_KEY, "") or "")
    return bool(code) and digest(code) != (link or {}).get("spent_code_hash")


def status(settings: Any, link: Optional[dict[str, Any]]) -> dict[str, Any]:
    """What System Settings shows, in words. Never the token."""
    link = link or {}
    url = _url(settings)
    enrolled = bool(link.get("token"))
    name = link.get("chapter_name") or "this chapter"
    out: dict[str, Any] = {
        "on": bool(settings.central_reporting), "url": url, "enrolled": enrolled,
        "enrolledAt": link.get("enrolled_at"), "chapterName": link.get("chapter_name") or "",
        "chapterStatus": link.get("chapter_status") or "",
        "chapterStatusWords": STATUS_WORDS.get(link.get("chapter_status") or "", ""),
        "heardAt": link.get("heard_at"), "attemptAt": link.get("attempt_at"),
        "result": link.get("result") or "", "message": link.get("message") or "",
        "codeWaiting": code_waiting(settings, link), "ok": None,
    }

    def say(summary: str, ok: Optional[bool]) -> dict[str, Any]:
        out["summary"], out["ok"] = summary, ok
        return out

    if not settings.central_reporting:
        return say("This chapter's connection to central services is switched off.", None)
    if not url:
        return say("Set the central system's web address first.", False)
    if _cipher(settings) is None or not getattr(settings, "store_enabled", True):
        return say("This application cannot keep a token: it needs its database and an "
                   "encryption key.", False)
    if out["codeWaiting"]:
        return say("An enrollment code is waiting to be sent. The worker sends it within a "
                   "minute, or click Check now.", None)
    if enrolled and link.get("central_url") != url:
        return say(f"This chapter enrolled at {link.get('central_url')}, not at the address now "
                   "set. Enter a new enrollment code from the central system at the new address.",
                   False)
    if enrolled and out["result"] == "ok":
        words = out["chapterStatusWords"] or "enrolled"
        return say(f"Enrolled as {name}. The central system lists this chapter as {words}.", True)
    if enrolled and out["result"] == "refused":
        return say(f"Enrolled as {name}, but the central system refused the last request.", False)
    if enrolled and out["result"] in ("unreachable", "error"):
        return say(f"Enrolled as {name}, but the last attempt to reach the central system failed.",
                   False)
    if enrolled:
        return say(f"Enrolled as {name}. Waiting for the first check-in.", None)
    if out["result"] in ("refused", "unreachable", "error"):
        return say("Not enrolled.", False)
    return say("Not enrolled. Enter the enrollment code the central system's administrator "
               "gave you.", False)


# --- phase 2: opening the central screens (CS7) ----------------------------------------------


def can_open(settings: Any, link: Optional[dict[str, Any]]) -> bool:
    """Whether the home page shows the *Central services* tile: the connection
    is on, this chapter is enrolled at the address now set, and the central
    system, as last heard, offers the sign-in hand-off (API 1.1). An older
    central system leaves the tile dark until it catches up (central/CLAUDE.md,
    "How the API is versioned", rule 4)."""
    link = link or {}
    url = _url(settings)
    return bool(settings.central_reporting and url and link.get("token")
                and link.get("central_url") == url
                and contract.offers(link.get("central_api_version") or "", "handoff"))


class NotOpened(Exception):
    """Central services could not be opened; the words to show."""


async def open_central(settings: Any, store: Any, user: dict[str, Any], *, transport: Any = None,
                       now: Optional[datetime] = None) -> str:
    """The address that signs ``user`` in to the central screens: the central
    system's one-time ticket, asked for with this chapter's token. Raises
    :class:`NotOpened` with words. ``user`` carries the person's internal user
    id, which the central system keys them by, never their user name."""
    when = now or _now()
    if not settings.central_reporting or store is None:
        raise NotOpened("This chapter's connection to central services is switched off. Ask "
                        "your chapter's administrator.")
    link = await store.get() or {}
    url = _url(settings)
    if not (url and link.get("token") and link.get("central_url") == url):
        raise NotOpened("This chapter is not enrolled at the central system, so central services "
                        "cannot be opened yet. Ask your chapter's administrator.")
    cipher = _cipher(settings)
    try:
        token = cipher.decrypt(link["token"]) if cipher is not None else ""
    except Exception:  # noqa: BLE001 — a token locked with a retired key
        token = ""
    if not token:
        raise NotOpened("This chapter's link to the central system cannot be read with this "
                        "application's encryption key. Ask your chapter's administrator to enter "
                        "a new enrollment code.")
    body = {"userId": str(user.get("userId") or ""), "userName": str(user.get("userName") or ""),
            "name": str(user.get("name") or ""), "email": str(user.get("email") or "")}
    try:
        resp = await _post(url + contract.ENDPOINTS["handoff"]["path"], settings, token=token,
                           body=body, transport=transport)
    except httpx.HTTPError as exc:
        raise NotOpened(f"The central system at {url} could not be reached "
                        f"({exc.__class__.__name__}). Try again in a few minutes.")
    if resp.status_code == 404:
        raise NotOpened("The central system does not offer this sign-in yet: it runs an older "
                        "version. Try again after its next release.")
    if resp.status_code in (401, 403):
        await store.save(attempt_at=when, result="refused",
                         message="The central system refused this chapter's request: " + _detail(resp))
        raise NotOpened("The central system refused this chapter's request: " + _detail(resp))
    if resp.status_code != 200:
        raise NotOpened(_detail(resp) + " Try again in a few minutes.")
    try:
        answer = resp.json()
    except ValueError:
        answer = {}
    path = str(answer.get("url") or "") if isinstance(answer, dict) else ""
    # Only ever send the browser to the central system's own sign-in page.
    if not path.startswith("/central/handoff?"):
        raise NotOpened("The central system's answer did not carry a sign-in link. Try again in "
                        "a few minutes.")
    return url + path


class Unavailable(Exception):
    """The central system could not answer; the words to show (CS20: "central
    services are unavailable")."""


async def ask_central(settings: Any, store: Any, endpoint: str, body: dict, *,
                      transport: Any = None, **path: str) -> dict[str, Any]:
    """One call to the central system's chapter API, for phase 5's screens:
    ``endpoint`` names an entry of ``central.contract.ENDPOINTS`` added after
    1.0, asked only when the central system offers it (rule 4); ``path`` fills
    its address, such as ``report_id``. Returns the answer, or raises
    :class:`Unavailable` in words. A 404 from a visibility check comes back
    as its words, never as a different answer."""
    link = (await store.get() or {}) if store is not None else {}
    url = _url(settings)
    if not (settings.central_reporting and url and link.get("token")
            and link.get("central_url") == url):
        raise Unavailable("Central services are unavailable: this chapter is not connected.")
    if not contract.offers(link.get("central_api_version") or "", endpoint):
        raise Unavailable("Central services are unavailable: the central system runs an older "
                          "version. Try again after its next release.")
    cipher = _cipher(settings)
    try:
        token = cipher.decrypt(link["token"]) if cipher is not None else ""
    except Exception:  # noqa: BLE001 — a token locked with a retired key
        token = ""
    if not token:
        raise Unavailable("Central services are unavailable: this chapter's link cannot be read.")
    address = url + contract.ENDPOINTS[endpoint]["path"].format(**path)
    try:
        resp = await _post(address, settings, token=token, body=body, transport=transport)
    except httpx.HTTPError as exc:
        raise Unavailable(f"Central services are unavailable ({exc.__class__.__name__}). Try again "
                          "in a few minutes.")
    if resp.status_code != 200:
        err = Unavailable(_detail(resp))
        err.status = resp.status_code  # type: ignore[attr-defined]
        raise err
    try:
        return resp.json()
    except ValueError:
        raise Unavailable("The central system's answer could not be read. Try again in a few minutes.")

