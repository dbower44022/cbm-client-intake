"""The rules of Resources on the central system (#158,
prds/158-resources-design-plan.md, task 3).

**One rule says who sees what,** :func:`visible`. Every list, search, page,
link and assistant question goes through it, by :func:`listing` or
:func:`shown`; what it hides answers :data:`NOT_FOUND`, in the same words as a
resource that does not exist. The chapter committee's own work on its drafts
is the other door, :func:`managed`: its own chapter's resources, never
another's.

**Who is asking** is :class:`Person`, made only by :func:`person_of`. The
chapter's server says whether it is a member, a client or the public, because
only it can check a sign-in (CS5). A client is named by the hash of their
link and by nothing else: the engagement and the Contact come from the link's
own record here, so a switched-off link is refused on the next request, and a
client's name has no field to arrive in.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Iterable, Mapping, Optional
from urllib.parse import urlsplit

from ..service import Refused
from . import files
from .files import StorageError, StorageNotFound
from .store import CENTRAL, RETIRED, WAITING, Conflict, by, now_utc

log = logging.getLogger("cbm_intake.central.resources")

CATEGORY = "Resources"
AUDIENCES = ("members", "clients", "public")
KINDS = ("member", "client", "public")
TRANSCRIPTS = (files.TYPES["txt"], files.TYPES["vtt"], files.TYPES["srt"])
#: Of the month's limit: from here the chapter is warned (RD7).
WARN_AT = 0.8

NOT_FOUND = "There is no such resource."
NO_VERSION = "There is no such version."
NO_FLAG = "There is no such flag."
NO_LINK = "There is no such link."
COMMITTEE_ONLY = "Only the chapter's resources committee can do this."
CENTRAL_OWNED = ("This resource belongs to the whole network. Only the central Committee can "
                 "change it.")
MEMBERS_ONLY = "Only a member of the chapter can do this."
LINK_UNKNOWN = "This link is not known. Ask your mentor for a new one."
LINK_OFF = "This link was switched off. Ask your mentor for a new one."
LINK_EXPIRED = "This link has expired. Ask your mentor for a new one."
NO_STORAGE = "The central system has no file storage set up, so no file can be opened or sent."
STORAGE_DOWN = "The file storage could not be reached. Try again in a few minutes."
ASSISTANT_LATER = "The assistant is not available yet. Search by words or choose a category."
SUMMARY_LATER = "A draft summary is not available yet. Write the summary by hand."
PUBLIC_VIDEO = ("A video on a public website can be seen by anyone, so its audience must be Public. "
                "Upload the video instead to keep it for members or clients.")

_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_HASH = re.compile(r"[0-9a-f]{64}")


# --- the one rule ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Person:
    """Who is asking. Never a client's name: ``name`` is a member's."""

    kind: str
    chapter_id: str
    id: str = ""
    engagement_id: str = ""
    link_id: str = ""
    name: str = ""
    committee: bool = False

    @property
    def columns(self) -> dict[str, str]:
        """As ``store._person`` keeps it."""
        return {"chapter_id": self.chapter_id, "person_kind": self.kind, "person_id": self.id,
                "engagement_id": self.engagement_id}

    @property
    def who(self) -> dict[str, str]:
        """As ``store.by`` keeps a member who did something."""
        return {"chapter_id": self.chapter_id, "user_id": self.id, "name": self.name}


def visible(person: Person, resource: Mapping[str, Any]) -> bool:
    """Whether ``person`` may see ``resource``, a row of ``store.catalogue`` for
    their own chapter.

    - Only what is published, and only the network's own or their chapter's.
    - A member sees all of that.
    - A client sees it less every resource marked Members, with no exception (RD8).
    - The public sees only what the chapter lists, and only what is marked Public.

    Anything unexpected is not seen."""
    if resource["status"] != "published" or not person.chapter_id:
        return False
    if resource["owner"] not in (CENTRAL, person.chapter_id):
        return False
    if person.kind == "member":
        return True
    if person.kind == "client":
        return resource["audience"] in ("clients", "public")
    if person.kind == "public":
        return resource["audience"] == "public" and resource["listed"] is True
    return False


async def listing(store: Any, person: Person, words: str = "") -> list[dict[str, Any]]:
    """Every resource the person may see, or those that fit ``words``, best first."""
    return [r for r in await store.catalogue(person.chapter_id, words=words) if visible(person, r)]


async def shown(store: Any, person: Person, resource_id: str) -> dict[str, Any]:
    """One resource the person may see; anything else is :data:`NOT_FOUND`."""
    for r in await store.catalogue(person.chapter_id, resource_id=resource_id):
        if visible(person, r):
            return r
    raise Refused(404, NOT_FOUND)


# --- what a request carries -----------------------------------------------------------------


def _id(value: Any, what: str) -> str:
    """A record id of the chapter's CRM. A name or an address is refused."""
    if not isinstance(value, str) or not _ID.fullmatch(value.strip()):
        raise Refused(400, f"The request carries no valid {what}.")
    return value.strip()


def _ref(value: Any) -> str:
    """An id of a record here, as a request gave it; "" when it cannot be one."""
    return value if isinstance(value, str) and _ID.fullmatch(value) else ""


def _words(value: Any, what: str, limit: int, *, needed: bool = False, lines: bool = False) -> str:
    """A person's text, without control characters. Too long is refused, never cut."""
    out = "".join(c for c in str(value if value is not None else "").replace("\r\n", "\n")
                  if c == "\n" or c.isprintable() or c.isspace() and c not in "\x0b\x0c\x1c\x1d\x1e\x1f")
    out = out.strip() if lines else " ".join(out.split())
    if needed and not out:
        raise Refused(400, f"Enter {what}.")
    if len(out) > limit:
        raise Refused(400, f"{what[0].upper()}{what[1:]} is longer than {limit:,} characters.")
    return out


def _hash(value: Any) -> str:
    if not isinstance(value, str) or not _HASH.fullmatch(value):
        raise Refused(400, "The request carries no valid link hash.")
    return value


def _link_state(link: Mapping[str, Any], today: date) -> str:
    if link["status"] != "active":
        return "off"
    return "expired" if link["expires_on"] and link["expires_on"] < today else "active"


async def _find_link(store: Any, chapter_id: str, token_hash: str) -> dict[str, Any]:
    for link in await store.find("link", token_hash=token_hash, chapter_id=chapter_id):
        return link
    raise Refused(403, LINK_UNKNOWN)


async def person_of(store: Any, chapter: Mapping[str, Any], body: Mapping[str, Any],
                    now: Optional[datetime] = None) -> Person:
    """The person a chapter's request names. Fields that are not used are
    ignored and never kept."""
    raw = body.get("person")
    kind = raw.get("kind") if isinstance(raw, dict) else None
    if kind not in KINDS:
        raise Refused(400, "The request does not say who is asking: a member, a client or the public.")
    if kind == "public":
        return Person("public", chapter["id"])
    if kind == "member":
        return Person("member", chapter["id"], id=_id(raw.get("userId"), "user id"),
                      name=_words(raw.get("name"), "the name", 255),
                      committee=raw.get("committee") is True)
    link = await _find_link(store, chapter["id"], _hash(raw.get("linkHash")))
    state = _link_state(link, (now or now_utc()).date())
    if state != "active":
        raise Refused(403, LINK_OFF if state == "off" else LINK_EXPIRED)
    return Person("client", chapter["id"], id=link["contact_id"],
                  engagement_id=link["engagement_id"], link_id=link["id"])


def member(person: Person) -> Person:
    if person.kind != "member":
        raise Refused(403, MEMBERS_ONLY)
    return person


def committee(person: Person) -> Person:
    if person.kind != "member" or not person.committee:
        raise Refused(403, COMMITTEE_ONLY)
    return person


# --- what is answered -----------------------------------------------------------------------


def _iso(value: Any) -> Optional[str]:
    return value.isoformat() if value is not None else None


def _type(content_type: str) -> str:
    return next((k for k, v in files.TYPES.items() if v == content_type), "")


def _rating(r: Mapping[str, Any]) -> dict[str, Any]:
    return {"average": round(float(r["rating_average"]), 1), "count": int(r["rating_count"])}


def card(r: Mapping[str, Any]) -> dict[str, Any]:
    """A resource in a list."""
    return {"id": r["id"], "title": r["title"], "description": r["description"],
            "categoryId": r["category_id"], "category": r["category_name"] or "",
            "audience": r["audience"], "owner": "central" if r["owner"] == CENTRAL else "chapter",
            "listed": bool(r["listed"]), "rating": _rating(r),
            "type": "video" if r["video_url"] or r["content_type"] == files.VIDEO
            else _type(r["content_type"] or ""),
            "size": r["size"], "version": r["version_number"], "publishedAt": _iso(r["version_at"])}


async def cards(store: Any, person: Person, body: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The list and the search (RS9, RS10): ``words``, ``categoryId``,
    ``audience``, and ``scope``: ``chapter`` for what this chapter lists or
    made, anything else for all of it."""
    rows = await listing(store, person, _words(body.get("words"), "the search", 200))
    if body.get("scope") == "chapter":
        rows = [r for r in rows if r["listed"] or r["owner"] == person.chapter_id]
    for field, column in (("categoryId", "category_id"), ("audience", "audience")):
        if body.get(field):
            rows = [r for r in rows if r[column] == body[field]]
    return [card(r) for r in rows]


async def _record(store: Any, person: Person, resource_id: str, version_id: str, action: str,
                  now: Optional[datetime]) -> None:
    """The access record (RS21). A public visitor is counted, not named."""
    await store.add("access", {"at": now or now_utc(), **person.columns, "link_id": person.link_id,
                               "resource_id": resource_id, "version_id": version_id or "",
                               "action": action})


async def page(store: Any, person: Person, resource_id: str,
               now: Optional[datetime] = None) -> dict[str, Any]:
    """A resource's page, recorded as a view. It carries no address of a file
    or a video: :func:`open_file` is the one door to those."""
    r = await shown(store, person, resource_id)
    versions = [v for v in await store.find("version", resource_id=r["id"]) if v["number"] is not None]
    out = {**card(r), "summary": r["summary"], "yourStars": None, "yourFlags": [],
           "versions": [{"number": v["number"], "changeNote": v["change_note"],
                         "publishedAt": _iso(v["approved_at"])}
                        for v in sorted(versions, key=lambda v: -v["number"])]}
    if person.kind != "public":
        mine = {"resource_id": r["id"], "chapter_id": person.chapter_id,
                "person_kind": person.kind, "person_id": person.id}
        for rating in await store.find("rating", **mine):
            out["yourStars"] = rating["stars"]
        out["yourFlags"] = [{"id": f["id"], "note": f["note"], "at": _iso(f["created_at"]),
                             "status": f["status"], "reply": f["reply"]}
                            for f in await store.find("flag", **mine)]
    await _record(store, person, r["id"], r["current_version_id"], "view", now)
    return out


# --- opening a file (RD2) -------------------------------------------------------------------


async def open_file(store: Any, storage: Optional[files.Storage], settings: Any, person: Person,
                    resource_id: str, body: Mapping[str, Any],
                    now: Optional[datetime] = None) -> dict[str, Any]:
    """A link to the file, or the address of a public video, **recorded before
    it is returned**: when the record cannot be written there is no link.

    The current version, for everyone. A member may name an earlier one by its
    ``version``; a client or a visitor may not, because an earlier version may
    have been made for members only. A person working on a draft names it by
    ``versionId`` (:func:`managed`, :func:`_editable`)."""
    if body.get("versionId"):
        r = await _editable(store, person, resource_id)
        version = await _version(store, r, _ref(body["versionId"]))
    else:
        r = await shown(store, person, resource_id)
        version = await store.get("version", r["current_version_id"] or "")
        number = body.get("version")
        if number is not None and version and number != version["number"]:
            found = (await store.find("version", resource_id=r["id"], number=number)
                     if person.kind == "member" and type(number) is int and 0 < number < 10 ** 6 else [])
            if not found:
                raise Refused(404, NO_VERSION)
            version = found[0]
    if version is None:
        raise Refused(404, NO_VERSION)
    role = "transcript" if body.get("role") == "transcript" else "main"
    if version["video_url"] and role == "main":
        await _record_or_refuse(store, person, r["id"], version["id"], "play", now)
        return {"url": version["video_url"], "seconds": 0, "play": True, "site": True,
                "type": "video", "version": version["number"]}
    stored = await store.find("file", version_id=version["id"], role=role, state="passed")
    if not stored or not stored[0]["storage_key"]:
        raise Refused(409, "The file is not ready to be opened: it has not passed its check.")
    f = stored[0]
    play = f["content_type"] == files.VIDEO
    which = f"v{version['number']}" if version["number"] is not None else "draft"
    link = await _stored(storage, lambda s: s.reading_link(
        f["storage_key"], name=f"{r['title']} {which}.{_type(f['content_type'])}",
        content_type=f["content_type"], seconds=files.reading_seconds(settings, f["content_type"]),
        play=play))
    await _record_or_refuse(store, person, r["id"], version["id"], "play" if play else "download", now)
    return {"url": link.url, "seconds": link.seconds, "play": play, "site": False,
            "type": "video" if play else _type(f["content_type"]), "version": version["number"]}


async def _record_or_refuse(store: Any, person: Person, resource_id: str, version_id: str, action: str,
                            now: Optional[datetime]) -> None:
    try:
        await _record(store, person, resource_id, version_id, action, now)
    except Exception as exc:  # noqa: BLE001 — whatever the cause, no record means no link
        log.error("resources: an access could not be recorded, so nothing was opened (%s)",
                  type(exc).__name__)
        raise Refused(503, "This could not be opened just now. Try again in a few minutes.") from None


async def _stored(storage: Optional[files.Storage], ask: Any) -> Any:
    """Ask the file storage; a failure is said in words a member can read."""
    if storage is None:
        raise Refused(503, NO_STORAGE)
    try:
        return await ask(storage)
    except StorageNotFound:
        raise
    except StorageError as exc:
        log.error("resources: %s", exc)
        raise Refused(503, STORAGE_DOWN) from None


# --- ratings and flags (RS17, RS18) ---------------------------------------------------------


def _named(person: Person) -> None:
    if person.kind == "public":
        raise Refused(403, "Only a member or a client can rate a resource or flag a problem.")


async def rate(store: Any, person: Person, resource_id: str, stars: Any,
               now: Optional[datetime] = None) -> dict[str, Any]:
    _named(person)
    r = await shown(store, person, resource_id)
    if type(stars) is not int or not 1 <= stars <= 5:
        raise Refused(400, "A rating is one to five stars.")
    await store.rate(r["id"], person.columns, stars, now=now)
    return {"yourStars": stars, "rating": _rating(await shown(store, person, resource_id))}


async def flag(store: Any, person: Person, resource_id: str, note: Any,
               now: Optional[datetime] = None) -> dict[str, Any]:
    _named(person)
    r = await shown(store, person, resource_id)
    row = await store.add("flag", {
        "resource_id": r["id"], "version_id": r["current_version_id"], **person.columns,
        "note": _words(note, "what the problem is", 2000, needed=True, lines=True),
        "created_at": now or now_utc(), "status": "open"})
    return {"id": row["id"], "status": "open"}


# --- the committee's work on its own resources (RS3, RS15) ----------------------------------


async def _own(store: Any, person: Person, resource_id: str) -> dict[str, Any]:
    """The row, if it is the person's own chapter's. Another chapter's answers
    :data:`NOT_FOUND`; one of the network's, that nobody here may change it."""
    for r in await store.catalogue(person.chapter_id, resource_id=resource_id):
        if r["owner"] == person.chapter_id:
            return r
        if visible(person, r):
            raise Refused(403, CENTRAL_OWNED)
    raise Refused(404, NOT_FOUND)


async def managed(store: Any, person: Person, resource_id: str, *, change: bool = True) -> dict[str, Any]:
    r = await _own(store, committee(person), resource_id)
    if change and r["status"] == "retired":
        raise Refused(409, RETIRED)
    return r


async def _editable(store: Any, person: Person, resource_id: str, *, change: bool = False
                    ) -> dict[str, Any]:
    """The committee's own, or the person's own suggestion while it waits."""
    member(person)
    if person.committee:
        return await managed(store, person, resource_id, change=change)
    r = await store.get("resource", resource_id)
    if (r and r["owner"] == person.chapter_id and r["suggestion"]
            and r["created_by_user_id"] == person.id
            and (not change or r["suggestion"] == "waiting")):
        return r
    raise Refused(404, NOT_FOUND)


async def _version(store: Any, resource: Mapping[str, Any], version_id: str) -> dict[str, Any]:
    v = await store.get("version", version_id)
    if v is None or v["resource_id"] != resource["id"]:
        raise Refused(404, NO_VERSION)
    return v


async def _not_waiting(store: Any, resource_id: str) -> None:
    if await store.find("submission", resource_id=resource_id, status="waiting"):
        raise Refused(409, WAITING)


async def _details(store: Any, body: Mapping[str, Any], *, all_of: bool) -> dict[str, str]:
    """The title, description, category and audience a request carries. With
    ``all_of``, a missing one is empty; otherwise it is left out."""
    out: dict[str, str] = {}
    if all_of or "title" in body:
        out["title"] = _words(body.get("title"), "the title", 200, needed=True)
    if all_of or "description" in body:
        out["description"] = _words(body.get("description"), "the description", 5000, lines=True)
    if all_of or "categoryId" in body:
        wanted = body.get("categoryId") or ""
        found = await store.get("category", _ref(wanted)) if _ref(wanted) else None
        if wanted and (found is None or found["retired_at"] is not None):
            raise Refused(400, "Choose a category from the list.")
        out["category_id"] = wanted
    if all_of or "audience" in body:
        audience = body.get("audience") or "members"
        if audience not in AUDIENCES:
            raise Refused(400, "The audience is Members, Clients or Public.")
        out["audience"] = audience
    return out


async def create(store: Any, person: Person, body: Mapping[str, Any],
                 now: Optional[datetime] = None) -> dict[str, Any]:
    """A resource of the committee's own, as a draft nobody else sees."""
    committee(person)
    return await _create(store, person, await _details(store, body, all_of=True), now)


async def _create(store: Any, person: Person, values: dict[str, Any],
                  now: Optional[datetime]) -> dict[str, Any]:
    return await store.add("resource", {
        "owner": person.chapter_id, "from_chapter_id": person.chapter_id, "status": "draft",
        "created_at": now or now_utc(), **by("created", person.who), **values})


async def suggest(store: Any, person: Person, body: Mapping[str, Any],
                  now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """A member's suggestion: a draft with its first version, to which the
    member sends the file, waiting in the committee's queue."""
    member(person)
    # The committee chooses whom it is for; until then, the narrowest.
    values = await _details(store, {**body, "audience": "members"}, all_of=True)
    note = _words(body.get("note"), "the note", 2000, lines=True)
    r = await _create(store, person, {**values, "suggestion": "waiting", "suggestion_note": note}, now)
    return r, await add_version(store, person, r, {"changeNote": "First version"}, now)


async def edit(store: Any, resource: Mapping[str, Any], body: Mapping[str, Any],
               now: Optional[datetime] = None) -> dict[str, Any]:
    """Change what a resource says of itself. Answers each change as
    ``{"from", "to"}``."""
    values = await _details(store, body, all_of=False)
    changes = {k: {"from": resource[k], "to": v} for k, v in values.items() if resource[k] != v}
    if not changes:
        return {}
    await _not_waiting(store, resource["id"])
    if resource["status"] == "published":
        _complete({**resource, **values})
    if values.get("audience", "public") != "public" and any(
            v["video_url"] for v in await store.find("version", id=resource["current_version_id"] or "")):
        raise Refused(409, PUBLIC_VIDEO)
    await store.change("resource", resource["id"], {**values, "updated_at": now or now_utc()})
    return changes


def _complete(resource: Mapping[str, Any]) -> None:
    if not resource["description"]:
        raise Refused(409, "Write a description first: people read it to choose.")
    if not resource["category_id"]:
        raise Refused(409, "Choose a category first.")


def _video_url(value: Any) -> str:
    url = _words(value, "the video's address", 1000)
    if not url:
        return ""
    try:
        parts = urlsplit(url)
        good = parts.scheme == "https" and parts.hostname and "." in parts.hostname \
            and not parts.username and not parts.password and not re.search(r'[\s"<>\\]', url)
    except ValueError:
        good = False
    if not good:
        raise Refused(400, "The video's address must be a full web address starting with https://.")
    return url


async def add_version(store: Any, person: Person, resource: Mapping[str, Any],
                      body: Mapping[str, Any], now: Optional[datetime] = None) -> dict[str, Any]:
    """A draft version: what changed, required, and for a public video its
    address. A file is sent to it afterwards."""
    note = _words(body.get("changeNote"), "what changed in this version", 2000, needed=True, lines=True)
    url = _video_url(body.get("videoUrl"))
    if url and resource["audience"] != "public":
        raise Refused(409, PUBLIC_VIDEO)
    await _not_waiting(store, resource["id"])
    return await store.add("version", {
        "resource_id": resource["id"], "change_note": note, "video_url": url,
        "created_at": now or now_utc(), **by("created", person.who, chapter=True)})


async def draft(store: Any, person: Person, resource_id: str, version_id: str
                ) -> tuple[dict[str, Any], dict[str, Any]]:
    """A version its makers may still change."""
    r = await _editable(store, person, resource_id, change=True)
    v = await _version(store, r, version_id)
    if v["number"] is not None:
        raise Refused(409, "This version is already published. Add a new version instead.")
    await _not_waiting(store, r["id"])
    return r, v


async def upload(store: Any, storage: Optional[files.Storage], settings: Any, person: Person,
                 resource_id: str, version_id: str, body: Mapping[str, Any],
                 now: Optional[datetime] = None) -> dict[str, Any]:
    """A link by which the browser sends one file straight to the storage's
    *incoming* area. Nobody can open it before it has passed its check (task 4)."""
    r, v = await draft(store, person, resource_id, version_id)
    role = "transcript" if body.get("role") == "transcript" else "main"
    kind, size = body.get("contentType"), body.get("size")
    if kind not in files.TYPES.values() or (role == "transcript") != (kind in TRANSCRIPTS):
        raise Refused(400, "A transcript is a text or caption file." if role == "transcript" else
                      "This type of file is not accepted. Use a Word, PowerPoint, Excel or PDF file, a "
                      "PNG or JPEG picture, or an MP4 video.")
    if role == "main" and v["video_url"]:
        raise Refused(409, "This version points to a video on a website, so it holds no file.")
    limit = files.upload_limit(settings, kind)
    if type(size) is not int or size < 1:
        raise Refused(400, "The file is empty.")
    if size > limit:
        raise Refused(400, f"The file is larger than {limit // (1024 * 1024):,} MB.")
    key = files.incoming_key()
    link = await _stored(storage, lambda s: s.upload_link(
        key, size=size, content_type=kind, limit=limit, seconds=files.upload_seconds(settings)))
    row = await store.add_file({
        "resource_id": r["id"], "version_id": v["id"], "role": role, "state": "uploading",
        "incoming_key": key, "content_type": kind, "size": size, "created_at": now or now_utc()})
    return {"fileId": row["id"], "url": link.url, "headers": dict(link.headers), "seconds": link.seconds}


async def uploaded(store: Any, storage: Optional[files.Storage], person: Person, resource_id: str,
                   version_id: str, body: Mapping[str, Any],
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """The browser says it has sent the file: it is looked for, and waits for
    its check. Saying so twice changes nothing."""
    await draft(store, person, resource_id, version_id)
    f = await store.get("file", _ref(body.get("fileId")))
    if f is None or f["version_id"] != version_id or f["state"] == "replaced":
        raise Refused(404, "There is no such upload.")
    if f["state"] == "uploading":
        try:
            there = await _stored(storage, lambda s: s.stat(f["incoming_key"]))
        except StorageNotFound:
            raise Refused(409, "The file has not arrived. Send it again.") from None
        if there.size != f["size"] or there.content_type != f["content_type"]:
            raise Refused(409, "The file that arrived is not the one announced. Send it again.")
        await store.change("file", f["id"], {"state": "waiting", "etag": there.etag,
                                             "uploaded_at": now or now_utc()}, state="uploading")
        f = await store.get("file", f["id"])
    return _file_view(f)


async def summarise(store: Any, person: Person, resource_id: str, version_id: str,
                    body: Mapping[str, Any]) -> dict[str, Any]:
    """Save the summary the committee wrote or corrected (RS11). Without one in
    the request, a draft is asked for, which task 4 builds."""
    committee(person)
    _, v = await draft(store, person, resource_id, version_id)
    if "summary" not in body:
        return {"summary": v["summary"], "drafted": False, "message": SUMMARY_LATER}
    text = _words(body.get("summary"), "the summary", 10_000, lines=True)
    await store.change("version", v["id"], {"summary": text, "summary_source": "person" if text else ""})
    return {"summary": text, "drafted": False, "message": ""}


async def _conflict(work: Any) -> Any:
    try:
        return await work
    except Conflict as exc:
        raise Refused(409, str(exc)) from None


async def publish(store: Any, person: Person, resource_id: str, version_id: str,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """The committee approves a version of its own resource (RS3, RD4)."""
    r = await managed(store, person, resource_id)
    v = await _version(store, r, version_id)
    _complete(r)
    if v["video_url"] and r["audience"] != "public":
        raise Refused(409, PUBLIC_VIDEO)
    await _conflict(store.publish(r["id"], v["id"], person.who, now=now))
    if r["suggestion"] == "waiting":
        await store.change("resource", r["id"], {"suggestion": "taken"})
    return await managed(store, person, resource_id)


async def retire(store: Any, person: Person, resource_id: str,
                 now: Optional[datetime] = None) -> dict[str, Any]:
    """Take the chapter's own resource out of every list. Nothing is deleted."""
    r = await managed(store, person, resource_id)
    await _not_waiting(store, r["id"])
    await store.change("resource", r["id"], {"status": "retired", "retired_at": now or now_utc(),
                                             **by("retired", person.who, chapter=True)})
    return await managed(store, person, resource_id, change=False)


async def set_listed(store: Any, person: Person, resource_id: str, listed: Any,
                     now: Optional[datetime] = None) -> tuple[dict[str, Any], bool]:
    """Put a resource, the network's or the chapter's own, on the chapter's
    published list, or take it off (RS9)."""
    committee(person)
    if type(listed) is not bool:
        raise Refused(400, "Say whether the resource is on the list.")
    try:
        r = await shown(store, person, resource_id)
    except Refused:
        await managed(store, person, resource_id)
        raise Refused(409, "Publish the resource first; then put it on the list.") from None
    changed = await store.set_listed(person.chapter_id, r["id"], listed, person.who, now=now)
    return r, changed


async def submit(store: Any, person: Person, resource_id: str, body: Mapping[str, Any],
                 now: Optional[datetime] = None) -> dict[str, Any]:
    """Ask the central Committee to make the chapter's resource the network's
    (RS4): the version named, or the current one."""
    r = await managed(store, person, resource_id)
    v = await _version(store, r, _ref(body.get("versionId") or r["current_version_id"]))
    if v["number"] is not None and v["id"] != r["current_version_id"]:
        raise Refused(409, "Submit the current version, or a new one.")
    _complete(r)
    if v["video_url"] and r["audience"] != "public":
        raise Refused(409, PUBLIC_VIDEO)
    return await _conflict(store.submit({
        "resource_id": r["id"], "version_id": v["id"], "chapter_id": person.chapter_id,
        "note": _words(body.get("note"), "the note", 2000, lines=True), "status": "waiting",
        "submitted_at": now or now_utc(), **by("submitted", person.who)}))


async def decide_suggestion(store: Any, person: Person, resource_id: str, body: Mapping[str, Any]
                            ) -> dict[str, Any]:
    """Take a member's suggestion up as a draft, or decline it with a reply."""
    r = await managed(store, person, resource_id)
    if r["suggestion"] != "waiting":
        raise Refused(409, "This suggestion has already been decided.")
    if body.get("decision") not in ("taken", "declined"):
        raise Refused(400, "Say whether the suggestion is taken or declined.")
    reply = _words(body.get("reply"), "the reply to the member", 2000,
                   needed=body["decision"] == "declined", lines=True)
    if not await store.change("resource", r["id"], {"suggestion": body["decision"],
                                                    "suggestion_reply": reply}, suggestion="waiting"):
        raise Refused(409, "This suggestion has already been decided.")
    return await managed(store, person, resource_id)


async def decide_flag(store: Any, person: Person, flag_id: str, body: Mapping[str, Any],
                      now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Answer a flag on the chapter's own resource: fixed, or not a problem."""
    committee(person)
    f = await store.get("flag", flag_id)
    r = await store.get("resource", f["resource_id"]) if f else None
    if r is None or r["owner"] != person.chapter_id:
        raise Refused(404, NO_FLAG)
    if body.get("status") not in ("fixed", "not_a_problem"):
        raise Refused(400, "Say whether the problem is fixed or is not a problem.")
    reply = _words(body.get("reply"), "the reply", 2000, needed=True, lines=True)
    if not await store.change("flag", f["id"], {
            "status": body["status"], "reply": reply, "decided_at": now or now_utc(),
            **by("decided", person.who, chapter=True)}, status="open"):
        raise Refused(409, "This flag has already been answered.")
    return r, await store.get("flag", f["id"])


# --- what the committee is shown ------------------------------------------------------------


def _file_view(f: Mapping[str, Any]) -> dict[str, Any]:
    return {"id": f["id"], "role": f["role"], "state": f["state"], "message": f["message"],
            "type": "video" if f["content_type"] == files.VIDEO else _type(f["content_type"]),
            "size": f["size"]}


def _submission_view(s: Mapping[str, Any], title: str) -> dict[str, Any]:
    return {"id": s["id"], "resourceId": s["resource_id"], "title": title,
            "versionId": s["version_id"], "status": s["status"], "note": s["note"],
            "submittedBy": s["submitted_by_name"], "submittedAt": _iso(s["submitted_at"]),
            "decidedAt": _iso(s["decided_at"]), "decisionNote": s["decision_note"]}


def own_card(r: Mapping[str, Any], waiting: Iterable[str]) -> dict[str, Any]:
    """The chapter's own resource, in any status. *Submitted* is a draft that
    waits for the central Committee; a published one stays published while it
    waits, because members go on using it, and ``submitted`` says it waits."""
    waits = r["id"] in set(waiting)
    status = "submitted" if waits and r["status"] == "draft" else r["status"]
    return {**card(r), "status": status, "submitted": waits, "suggestion": r["suggestion"],
            "suggestionNote": r["suggestion_note"], "suggestionReply": r["suggestion_reply"],
            "createdBy": r["created_by_name"], "createdByUserId": r["created_by_user_id"],
            "createdAt": _iso(r["created_at"])}


async def own_list(store: Any, person: Person) -> list[dict[str, Any]]:
    """Every resource of the chapter's own for its committee, drafts and retired
    ones too; for another member, their own suggestions."""
    member(person)
    waiting = [s["resource_id"] for s in await store.find(
        "submission", chapter_id=person.chapter_id, status="waiting")]
    return [own_card(r, waiting) for r in await store.catalogue(person.chapter_id)
            if r["owner"] == person.chapter_id
            and (person.committee or r["suggestion"] and r["created_by_user_id"] == person.id)]


async def own_page(store: Any, person: Person, resource_id: str) -> dict[str, Any]:
    """One of them with every version, each file's check and every submission."""
    await _editable(store, person, resource_id)
    (r,) = await store.catalogue(person.chapter_id, resource_id=resource_id)
    submissions = await store.find("submission", resource_id=r["id"])
    stored = [f for f in await store.find("file", resource_id=r["id"]) if f["state"] != "replaced"]
    versions = sorted(await store.find("version", resource_id=r["id"]), key=lambda v: v["created_at"],
                      reverse=True)
    return {**own_card(r, [s["resource_id"] for s in submissions if s["status"] == "waiting"]),
            "currentVersionId": r["current_version_id"],
            "versions": [{"id": v["id"], "number": v["number"], "changeNote": v["change_note"],
                          "videoUrl": v["video_url"], "summary": v["summary"],
                          "createdBy": v["created_by_name"], "createdAt": _iso(v["created_at"]),
                          "approvedBy": v["approved_by_name"], "publishedAt": _iso(v["approved_at"]),
                          "files": [_file_view(f) for f in stored if f["version_id"] == v["id"]]}
                         for v in versions],
            "submissions": [_submission_view(s, r["title"]) for s in reversed(submissions)]}


async def queues(store: Any, person: Person) -> dict[str, Any]:
    """The committee's three queues: suggestions that wait, open flags on the
    chapter's own resources, and submissions with the central decision."""
    committee(person)
    rows = {r["id"]: r for r in await store.catalogue(person.chapter_id)}
    own = [r for r in rows.values() if r["owner"] == person.chapter_id]
    submissions = await store.find("submission", chapter_id=person.chapter_id)
    waiting = [s["resource_id"] for s in submissions if s["status"] == "waiting"]
    flags = await store.find("flag", resource_id=[r["id"] for r in own], status="open")
    numbers = {v["id"]: v["number"] for v in await store.find(
        "version", id=[f["version_id"] for f in flags])}
    return {
        "suggestions": [own_card(r, waiting) for r in sorted(own, key=lambda r: r["created_at"])
                        if r["suggestion"] == "waiting" and r["status"] != "retired"],
        "flags": [{"id": f["id"], "resourceId": f["resource_id"], "title": rows[f["resource_id"]]["title"],
                   "version": numbers.get(f["version_id"]), "note": f["note"], "at": _iso(f["created_at"]),
                   "personKind": f["person_kind"], "personId": f["person_id"],
                   "engagementId": f["engagement_id"]} for f in flags],
        "submissions": [_submission_view(s, rows[s["resource_id"]]["title"] if s["resource_id"] in rows
                                         else "") for s in reversed(submissions)]}


async def categories(store: Any) -> list[dict[str, Any]]:
    return [{"id": c["id"], "name": c["name"], "description": c["description"]}
            for c in sorted(await store.find("category", retired_at=None),
                            key=lambda c: (c["position"], c["name"].lower()))]


# --- the client's link (RS2, RS13, RS14, RS19) ----------------------------------------------


def _day(value: Any) -> Optional[date]:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise Refused(400, "The link's last day must be a date written as YYYY-MM-DD.") from None


def link_view(link: Mapping[str, Any], today: Optional[date] = None) -> dict[str, Any]:
    return {"id": link["id"], "status": _link_state(link, today or now_utc().date()),
            "offReason": link["off_reason"], "engagementId": link["engagement_id"],
            "contactId": link["contact_id"], "sentByUserId": link["sent_by_user_id"],
            "sentAt": _iso(link["sent_at"]), "offByUserId": link["off_by_user_id"],
            "offAt": _iso(link["off_at"]), "expiresOn": _iso(link["expires_on"]),
            "lastOpenedAt": _iso(link["last_opened_at"])}


async def new_link(store: Any, person: Person, body: Mapping[str, Any],
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """Record a link a mentor sends. The chapter makes the token and sends only
    its hash. An earlier link to the same Contact stops."""
    member(person)
    values = {"chapter_id": person.chapter_id,
              "engagement_id": _id(body.get("engagementId"), "engagement id"),
              "contact_id": _id(body.get("contactId"), "Contact id"),
              "token_hash": _hash(body.get("tokenHash")), "expires_on": _day(body.get("expiresOn")),
              "status": "active", "sent_at": now or now_utc(), **by("sent", person.who)}
    if await store.find("link", token_hash=values["token_hash"]):
        raise Refused(409, "This link was already recorded. Make a new one.")
    return await store.add_link(values)


async def links(store: Any, person: Person, body: Mapping[str, Any]) -> list[dict[str, Any]]:
    member(person)
    rows = await store.find("link", chapter_id=person.chapter_id,
                            engagement_id=_id(body.get("engagementId"), "engagement id"))
    return [link_view(x) for x in reversed(rows)]


async def switch_off(store: Any, person: Person, link_id: str,
                     now: Optional[datetime] = None) -> tuple[dict[str, Any], bool]:
    """Stop a link at once and for good. True when it was still on."""
    member(person)
    link = await store.get("link", link_id)
    if link is None or link["chapter_id"] != person.chapter_id:
        raise Refused(404, NO_LINK)
    changed = await store.change("link", link_id, {
        "status": "off", "off_reason": "switched_off", "off_at": now or now_utc(),
        **by("off", person.who)}, status="active")
    return await store.get("link", link_id), changed


async def check_link(store: Any, chapter: Mapping[str, Any], body: Mapping[str, Any],
                     now: Optional[datetime] = None) -> dict[str, Any]:
    """What a link is, for the chapter's server: the engagement to read in its
    own CRM, and whether the link still works, so that the page can say why
    not. ``expiresOn``, when sent, is kept as the link's last day."""
    when = now or now_utc()
    link = await _find_link(store, chapter["id"], _hash(body.get("linkHash")))
    if link["status"] == "active":
        values: dict[str, Any] = {"last_opened_at": when}
        if "expiresOn" in body:
            values["expires_on"] = _day(body["expiresOn"])
        await store.change("link", link["id"], values)
        link = await store.get("link", link["id"])
    return link_view(link, when.date())


# --- who opened what (RS21) -----------------------------------------------------------------


async def accesses(store: Any, person: Person, *, engagement_id: Any = None,
                   user_id: Any = None) -> list[dict[str, Any]]:
    """What the clients of one engagement, or one member, opened, newest first.
    Which member may ask is the chapter's to check."""
    member(person)
    whose = ({"user_id": _id(user_id, "user id")} if engagement_id is None
             else {"engagement_id": _id(engagement_id, "engagement id")})
    return [{"at": _iso(a["at"]), "action": a["action"], "resourceId": a["resource_id"],
             "title": a["title"] or "", "version": a["version_number"], "personId": a["person_id"]}
            for a in await store.accesses(person.chapter_id, **whose)]


# --- the assistant (task 10) ----------------------------------------------------------------


async def ask(store: Any, person: Person, body: Mapping[str, Any]) -> dict[str, Any]:
    """*Describe what you need* (RS10). Task 10 answers it."""
    _words(body.get("question"), "what you need", 2000, needed=True, lines=True)
    if person.kind == "public":
        raise Refused(403, "Only a member or a client can ask the assistant.")
    return {"available": False, "message": ASSISTANT_LATER, "recommendations": []}


async def usage(store: Any, settings: Any, chapter_id: str,
                now: Optional[datetime] = None) -> dict[str, Any]:
    """What the assistant cost this chapter this month, against its limit (RD7)."""
    when = (now or now_utc()).astimezone(timezone.utc)
    month = when.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    own = await store.get("chapter", chapter_id)
    limit = own["monthly_limit"] if own and own["monthly_limit"] is not None \
        else settings.resources_assistant_default_budget
    spent = await store.spent(chapter_id, month)
    return {"month": f"{month:%Y-%m}", "limit": round(float(limit), 2), "spent": round(spent, 2),
            "warning": limit > 0 and spent >= WARN_AT * limit}
