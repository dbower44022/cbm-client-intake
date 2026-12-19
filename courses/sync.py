"""Courses from the central system (prds/145-course-editor-plan.md D9, D12, CE6;
task 4), behind ``COURSES_FROM_CENTRAL``, read per request and per worker pass.

Two halves, one rule each:

- **Fetching** (:func:`check_in`), called by the chapter's check-in
  (``reporting.service.run_once``) in the worker. It asks the central system
  for the published set's version (``courses_version``, API 1.5) at most
  every :data:`CHECK_SECONDS`, and fetches the courses (``courses``) and each
  picture it does not hold (``course_picture``) only when the version
  changed. The set is written to this chapter's database in one transaction
  (``courses.store.CourseCopyStore.replace``), so a chapter never serves half
  of one set and half of another. A picture is kept only when its bytes match
  its digest and it is a PNG or JPEG.
- **Serving** (:func:`served`), called by ``courses.catalog.catalog``. The
  fetched copy is served while the switch is on, this chapter is connected
  (on, enrolled at the address now set, the central system last heard at
  API 1.5 or later), the central system offered courses when last asked,
  and the set holds a course. Otherwise the repository copy is served, as
  with the switch off (CE6, D12). Each process reads the copy from the
  database into a folder of its own (the same ``course.yaml``, Markdown and
  ``pictures/`` layout as ``training/``), so the reader, the course page,
  the pictures and the help agent work on it exactly as on the repository.

What happens when the central system cannot answer: unreachable, the copy
fetched last stays served (D9); a 404 (courses switched off there) or an
older API, the repository copy is served until it offers courses again.

The two test courses are never fetched (D9): a fetched set never carries
them, and the repository's two stay served beside it, so the training
system lists the same courses with the switch on as off.

A trainee's ticks are kept under a step's key, which an imported course
keeps as its number (D1), so they survive the switch either way.

The process reads the database again at most every :data:`RELOAD_SECONDS`,
in the background on the running event loop; until its first read, a newly
started process serves the repository copy.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import logging
import os
import re
import shutil
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from central import contract

log = logging.getLogger("cbm_intake.courses")

#: How often the worker asks the central system for the set's version: the
#: check-in's own interval (``reporting.service.HANDSHAKE_SECONDS``).
CHECK_SECONDS = 300
#: How often a process re-reads the copy's version from its database.
RELOAD_SECONDS = 30
#: Where each process writes the copy it serves.
COPY_DIR = Path(tempfile.gettempdir()) / "cbm-course-copies"
#: A folder, Markdown or picture name the copy may write: one plain segment.
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")

MSG_OFF = ("The central system does not offer courses (they are switched off there), so the "
           "courses this release carries are shown.")
MSG_OLDER = ("The central system runs an older version that offers no courses, so the courses "
             "this release carries are shown.")
MSG_KEPT = " The courses fetched last are still shown."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def test_course_ids() -> tuple[str, ...]:
    """The two test courses, never fetched (D9). One list, the central system's."""
    from central.courses.service import TEST_COURSES

    return TEST_COURSES


def _url(settings: Any) -> str:
    return (getattr(settings, "central_services_url", "") or "").strip().rstrip("/")


def linked(settings: Any, link: Optional[dict[str, Any]]) -> bool:
    """On, and enrolled at the address now set."""
    link = link or {}
    url = _url(settings)
    return bool(getattr(settings, "central_reporting", False) and url and link.get("token")
                and link.get("central_url") == url)


def connected(settings: Any, link: Optional[dict[str, Any]]) -> bool:
    """Linked, and the central system, as last heard, offers courses (API 1.5)."""
    return linked(settings, link) and contract.offers(
        (link or {}).get("central_api_version") or "", "courses_version")


# --- fetching -------------------------------------------------------------------------------


def _clean(raw: Any) -> list[dict[str, Any]]:
    """The courses of a ``courses`` answer this chapter may write, each with
    ``pictures`` as name -> digest. Anything else is logged and left out."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            continue
        cid, folder = str(c.get("id") or ""), str(c.get("folder") or "")
        md_name = str(c.get("markdownName") or "")
        texts = (c.get("courseYaml"), c.get("markdown"), c.get("revision"))
        if (not NAME_RE.match(folder) or not NAME_RE.match(md_name) or ".." in folder
                or ".." in md_name or not all(isinstance(t, str) and t for t in texts)
                or not cid):
            log.warning("courses: a fetched course was left out: unusable fields (%r)", cid)
            continue
        if cid in test_course_ids():
            log.warning("courses: the central system sent the test course %r; left out", cid)
            continue
        if folder in seen or cid in {o["id"] for o in out}:
            log.warning("courses: a fetched course repeats %r; left out", cid or folder)
            continue
        pictures: dict[str, str] = {}
        for p in c.get("pictures") or []:
            name = str((p or {}).get("name") or "")
            dig = str((p or {}).get("digest") or "").lower()
            if NAME_RE.match(name) and ".." not in name and DIGEST_RE.match(dig):
                pictures[name] = dig
        seen.add(folder)
        out.append({"id": cid, "folder": folder, "revision": c["revision"],
                    "revisionId": str(c.get("revisionId") or ""), "courseYaml": c["courseYaml"],
                    "markdownName": md_name, "markdown": c["markdown"], "pictures": pictures})
    return out


def _picture_bytes(answer: dict[str, Any], digest: str) -> tuple[str, bytes]:
    """A ``course_picture`` answer as its content type and bytes. Raises
    ValueError unless the bytes match the digest and are a PNG or JPEG."""
    from central.courses.service import digest_of, picture_type

    pic = answer.get("picture") if isinstance(answer, dict) else None
    data_url = str((pic or {}).get("data") or "")
    head, _, b64 = data_url.partition(",")
    if not head.startswith("data:") or ";base64" not in head:
        raise ValueError(f"the picture {digest[:12]} came without its data")
    try:
        data = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError(f"the picture {digest[:12]} could not be read") from None
    if digest_of(data) != digest:
        raise ValueError(f"the picture {digest[:12]} does not match its digest")
    return picture_type(data), data


async def check_in(settings: Any, link_store: Any, *, transport: Any = None, force: bool = False,
                   now: Optional[datetime] = None) -> Optional[dict[str, Any]]:
    """Ask for the published set's version and fetch it when it changed.
    Returns the copy's state row, or None when the switch is off or this
    application has no database. Never raises: every outcome is recorded
    on the state row in words."""
    from reporting.service import Unavailable, ask_central

    from .store import copy_store

    if not getattr(settings, "courses_from_central", False) or link_store is None:
        return None
    store = copy_store(settings)
    if store is None:
        return None
    when = now or _now()
    link = await link_store.get() or {}
    state = await store.state() or {}
    if not linked(settings, link):
        return state or None
    if not connected(settings, link):
        if state.get("result") != "older" or state.get("offered"):
            await store.save_state(offered=False, checked_at=when, result="older", message=MSG_OLDER)
        return await store.state()
    last = state.get("checked_at")
    if not force and last is not None and when - last < timedelta(seconds=CHECK_SECONDS):
        return state

    try:
        answer = await ask_central(settings, link_store, "courses_version", {}, transport=transport)
    except Unavailable as exc:
        if getattr(exc, "status", None) == 404:
            await store.save_state(offered=False, checked_at=when, result="off", message=MSG_OFF)
        else:
            await store.save_state(checked_at=when, result="unreachable", message=str(exc) + MSG_KEPT)
        return await store.state()
    version = str(answer.get("version") or "")
    if (version and version == state.get("version")
            and int(answer.get("count") or 0) == int(state.get("count") or 0)):
        # Unchanged: nothing is fetched (D9).
        await store.save_state(offered=True, checked_at=when, result="ok", message="")
        await reload(settings, link_store)
        return await store.state()

    try:
        body = await ask_central(settings, link_store, "courses", {}, transport=transport)
        courses = _clean(body.get("courses"))
        have = await store.picture_digests()
        for c in courses:
            for dig in c["pictures"].values():
                if dig in have:
                    continue
                pic = await ask_central(settings, link_store, "course_picture", {},
                                        transport=transport, digest=dig)
                content_type, data = _picture_bytes(pic, dig)
                await store.put_picture(dig, content_type, data, now=when)
                have.add(dig)
    except Unavailable as exc:
        await store.save_state(checked_at=when, result="unreachable", message=str(exc) + MSG_KEPT)
        return await store.state()
    except ValueError as exc:
        await store.save_state(checked_at=when, result="error",
                               message=f"The courses could not be fetched: {exc}." + MSG_KEPT)
        return await store.state()
    await store.replace(str(body.get("version") or version), courses, now=when)
    log.info("courses: fetched %d published courses from the central system (set %s)",
             len(courses), body.get("version") or version)
    await reload(settings, link_store)
    return await store.state()


# --- serving --------------------------------------------------------------------------------

_served: dict[str, Any] = {"key": None, "courses": None, "root": None, "at": None}
_task: Optional[asyncio.Task] = None


def reset() -> None:
    """Tests: forget what this process serves."""
    global _task
    _served.update(key=None, courses=None, root=None, at=None)
    _task = None


def served(settings: Any) -> Optional[dict[str, Any]]:
    """The fetched courses this process serves now, by id, or None for the
    repository copy. Starts a background re-read when the last is old."""
    if not getattr(settings, "courses_from_central", False):
        return None
    _schedule(settings)
    return _served["courses"]


def _schedule(settings: Any) -> None:
    global _task
    at = _served["at"]
    if at is not None and time.monotonic() - at < RELOAD_SECONDS:
        return
    if _task is not None and not _task.done():
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    _served["at"] = time.monotonic()
    _task = loop.create_task(_reload_quietly(settings))


async def _reload_quietly(settings: Any) -> None:
    try:
        await reload(settings)
    except Exception:  # noqa: BLE001 — keep serving what this process has
        log.exception("courses: the fetched courses could not be read; keeping the last read")


async def reload(settings: Any, links: Any = None) -> Optional[dict[str, Any]]:
    """Read the copy from the database into this process when its version
    changed; None when the repository copy is to be served. ``links`` is the
    chapter's link store (``reporting.store.link_store`` when not given)."""
    from reporting.store import link_store

    from .store import copy_store

    _served["at"] = time.monotonic()
    store = copy_store(settings)
    links = links if links is not None else link_store(settings)
    if store is None or links is None or not getattr(settings, "courses_from_central", False):
        _served.update(key=None, courses=None)
        return None
    link = await links.get() or {}
    state = await store.state() or {}
    if not (connected(settings, link) and state.get("offered")
            and int(state.get("count") or 0) > 0 and state.get("version")):
        _served.update(key=None, courses=None)
        return None
    key = str(state["version"])
    if key == _served["key"] and _served["courses"] is not None:
        return _served["courses"]
    rows = await store.copies()
    pictures = await store.pictures({d for r in rows for d in (r.get("pictures") or {}).values()})
    root = _write(key, rows, pictures)
    courses = _with_test_courses(_discover(root))
    if not courses:
        _served.update(key=None, courses=None)
        return None
    _served.update(key=key, courses=courses, root=root)
    log.info("courses: serving %d courses from the central system (set %s)", len(courses), key)
    return courses


def _discover(root: Path) -> dict[str, Any]:
    from . import catalog

    found = catalog.discover(root)
    return {cid: c for cid, c in found.items() if cid not in test_course_ids()}


def _with_test_courses(fetched: dict[str, Any]) -> dict[str, Any]:
    """The fetched courses, then the repository's two test courses (D9)."""
    from . import catalog

    if not fetched:
        return {}
    out = dict(fetched)
    for cid, course in catalog.repository().items():
        if cid in test_course_ids() and cid not in out:
            out[cid] = course
    return out


def _write(key: str, rows: list[dict[str, Any]], pictures: dict[str, dict[str, Any]]) -> Path:
    """The copy as course folders under a folder of this process's own,
    written whole and then renamed into place. A missing picture is left
    out; the course page then shows its description in its place."""
    safe = re.sub(r"[^A-Za-z0-9]", "", key)[:64] or "set"
    base = COPY_DIR / str(os.getpid())
    root = base / safe
    if (root / ".complete").is_file():
        return root
    base.mkdir(parents=True, exist_ok=True)
    work = base / f".{safe}-{uuid.uuid4().hex[:8]}"
    work.mkdir()
    for row in rows:
        folder, md_name = row["folder"], row["markdown_name"]
        if not NAME_RE.match(folder) or not NAME_RE.match(md_name):
            continue
        out = work / folder
        out.mkdir(exist_ok=True)
        (out / "course.yaml").write_text(row["course_yaml"], encoding="utf-8")
        (out / md_name).write_text(row["markdown"], encoding="utf-8")
        for name, dig in (row.get("pictures") or {}).items():
            pic = pictures.get(dig)
            if pic is None or not NAME_RE.match(name):
                continue
            (out / "pictures").mkdir(exist_ok=True)
            (out / "pictures" / name).write_bytes(bytes(pic["data"]))
    (work / ".complete").write_text(key, encoding="utf-8")
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    work.rename(root)
    # Keep the folder served before this one (a page may still be reading
    # it); drop the older ones.
    keep = {root.name, Path(_served["root"]).name if _served["root"] else ""}
    for old in base.iterdir():
        if old.name not in keep and not old.name.startswith("."):
            shutil.rmtree(old, ignore_errors=True)
    return root
