"""The central Committee's work on Resources, and the administrator's
(prds/158-resources-design-plan.md, task 6): the rules behind the Resources
tab. ``editor_router.py`` asks who the person is and writes the history; what
may be done is decided here.

- **The Committee** (RS16) decides submissions, publishes revisions of the
  network's resources, retires them, answers their flags and owns the category
  list. **Nobody decides a submission of their own chapter** (:func:`_decider`);
  they may read it, and are told who decides.
- **A chapter's resource is open to the Committee through its submission
  alone, while it waits** (:func:`_reviewed`). Returned or declined, it is the
  chapter's own again, and only the decision is shown. Approved, it is the
  network's.
- **The network's resources** are managed by the same rules as a chapter's own
  (``service.py``), by a :class:`service.Person` whose own they are
  (:func:`reviewer`).
- **A central administrator** sets each chapter's monthly limit (RD7) and
  removes a person's history (RD5). Neither role does the other's work.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping, Optional

from ..service import Refused
from . import files, service, spending
from .service import Person, _conflict, _iso, _ref, _words
from .store import CENTRAL, NOT_READY, now_utc, ready

COMMITTEE_ONLY = ("This is for the Committee. Ask a central services administrator if you need "
                  "that role.")
ADMIN_ONLY = "This is for central services administrators. Ask one of them if you need it."
NO_SUBMISSION = "There is no such submission."
NO_CATEGORY = "There is no such category."
NO_CHAPTER = "That chapter is not listed."
OWN_CHAPTER = ("Your own chapter submitted this resource, so a Committee member of another chapter "
               "decides it.")
CLOSED = "This submission has already been decided."
NO_SUMMARY = ("Write the summary first: members, clients and the assistant find the resource by it.")
SUMMARY_CHANGED = ("Someone else changed the summary after you opened this page. Reload the page to "
                   "read it, then decide.")
ONE_DRAFT = ("A draft of the next version is already on this page. Change that one, or publish it, "
             "before you start another.")
NOTHING_RECORDED = ("Nothing is recorded for this person. Check the chapter, whether they are a "
                    "member or a client, and the id.")
DECISIONS = {"approve": "approved", "return": "returned", "decline": "declined"}
MOST_LIMIT = 10_000


def reviews(who: Mapping[str, Any]) -> bool:
    return "committee" in who["roles"] and bool(who.get("chapterId"))


def administers(who: Mapping[str, Any]) -> bool:
    return "administrator" in who["roles"]


def reviewer(who: Mapping[str, Any]) -> Person:
    """The Committee member, as the person whose own the network's resources are.
    What they open is recorded as any member's is, under their own chapter."""
    if not reviews(who):
        raise Refused(403, COMMITTEE_ONLY)
    return Person("member", who["chapterId"], id=who["userId"],
                  name=who.get("name") or who.get("userName") or "", committee=True, central=True)


def administrator(who: Mapping[str, Any]) -> None:
    if not administers(who):
        raise Refused(403, ADMIN_ONLY)


# --- what a version is, for the page ---------------------------------------------------------


def _version_view(v: Mapping[str, Any], stored: list[dict[str, Any]]) -> dict[str, Any]:
    mine = [f for f in stored if f["version_id"] == v["id"] and f["state"] != "replaced"]
    main = next((f for f in mine if f["role"] == "main"), None)
    video = bool(v["video_url"]) or main is not None and main["content_type"] == files.VIDEO
    return {"id": v["id"], "number": v["number"], "changeNote": v["change_note"],
            "videoUrl": v["video_url"], "summary": v["summary"], "summarySource": v["summary_source"],
            "createdBy": v["created_by_name"], "createdAt": _iso(v["created_at"]),
            "approvedBy": v["approved_by_name"], "publishedAt": _iso(v["approved_at"]),
            "type": "video" if video else service._type(main["content_type"]) if main else "",
            "files": [service._file_view(f) for f in mine],
            # RS11: said on the page, because the summary then rests on the description alone.
            "noTranscript": video and not any(f["role"] == "transcript" for f in mine)}


# --- submissions (RS4) -----------------------------------------------------------------------


def _submission(s: Mapping[str, Any], r: Mapping[str, Any], names: Mapping[str, str],
                person: Person) -> dict[str, Any]:
    own = s["chapter_id"] == person.chapter_id
    return {"id": s["id"], "resourceId": s["resource_id"], "title": r["title"], "status": s["status"],
            "chapterId": s["chapter_id"], "chapter": names.get(s["chapter_id"], ""),
            "submittedBy": s["submitted_by_name"], "submittedAt": _iso(s["submitted_at"]),
            "note": s["note"], "ownChapter": own, "mayDecide": s["status"] == "waiting" and not own,
            "decidedBy": s["decided_by_name"], "decidedByChapter": names.get(s["decided_by_chapter_id"], ""),
            "decidedAt": _iso(s["decided_at"]), "decisionNote": s["decision_note"]}


async def submissions(store: Any, person: Person, names: Mapping[str, str]) -> list[dict[str, Any]]:
    rows = await store.find("submission")
    resources = {r["id"]: r for r in await store.catalogue(person.chapter_id)}
    versions = {v["id"]: v for v in await store.find("version", id=[s["version_id"] for s in rows])}
    stored = await store.find("file", version_id=list(versions))
    out = []
    for s in reversed(rows):
        r = resources.get(s["resource_id"])
        if r is None:
            continue
        view = _submission(s, r, names, person)
        if s["status"] in ("waiting", "approved"):
            view.update(type=_version_view(versions[s["version_id"]], stored)["type"],
                        audience=r["audience"], category=r["category_name"] or "")
        else:   # the chapter's own again
            view.update(type="", audience="", category="")
        out.append(view)
    return out


async def _found(store: Any, submission_id: str) -> dict[str, Any]:
    s = await store.get("submission", _ref(submission_id))
    if s is None:
        raise Refused(404, NO_SUBMISSION)
    return s


async def _reviewed(store: Any, submission_id: str) -> tuple[dict, dict, dict]:
    """The submission, its resource and the version it sent, while it waits."""
    s = await _found(store, submission_id)
    if s["status"] != "waiting":
        raise Refused(409, CLOSED)
    (r,) = await store.catalogue("", resource_id=s["resource_id"])
    return s, r, await store.get("version", s["version_id"])


async def _decider(store: Any, person: Person, submission_id: str) -> tuple[dict, dict, dict]:
    """:func:`_reviewed`, for someone who may decide it (RS16)."""
    s, r, v = await _reviewed(store, submission_id)
    if s["chapter_id"] == person.chapter_id:
        raise Refused(403, OWN_CHAPTER)
    return s, r, v


async def submission(store: Any, person: Person, submission_id: str, names: Mapping[str, str]
                     ) -> dict[str, Any]:
    """The review page. Once returned or declined, the decision alone."""
    s = await _found(store, submission_id)
    (r,) = await store.catalogue(person.chapter_id, resource_id=s["resource_id"])
    out = {**_submission(s, r, names, person), "version": None, "earlier": [], "decisions": [
        _submission(x, r, names, person) for x in reversed(await store.find(
            "submission", resource_id=r["id"])) if x["id"] != s["id"] and x["status"] != "waiting"]}
    if s["status"] in ("waiting", "approved"):
        versions = await store.find("version", resource_id=r["id"])
        sent = next(v for v in versions if v["id"] == s["version_id"])
        out.update(
            description=r["description"], category=r["category_name"] or "", audience=r["audience"],
            version=_version_view(sent, await store.find("file", version_id=sent["id"])),
            inUse=r["status"] == "published" and s["status"] == "waiting", rating=service._rating(r),
            earlier=[{"number": v["number"], "changeNote": v["change_note"],
                      "publishedAt": _iso(v["approved_at"])}
                     for v in sorted((v for v in versions if v["number"] is not None
                                      and v["id"] != sent["id"]), key=lambda v: -v["number"])])
    return out


async def open_submitted(store: Any, storage: Any, settings: Any, person: Person, submission_id: str,
                         role: Any) -> dict[str, Any]:
    """The file under review, by a link that expires, recorded first (RD2, RS21)."""
    _, r, v = await _reviewed(store, submission_id)
    return await service.hand_out(store, storage, settings, person, r, v,
                                  "transcript" if role == "transcript" else "main")


async def keep_summary(store: Any, version: Mapping[str, Any], body: Mapping[str, Any]) -> bool:
    """Keep the summary as the reviewer has it (RS11). ``basedOn`` is the one
    their page showed: one changed meanwhile is never written over or approved
    unread. True when it changed."""
    text = _words(body.get("summary"), "the summary", 10_000, lines=True)
    if text == version["summary"]:
        return False
    if body.get("basedOn") != version["summary"] or not await store.change("version", version["id"], {
            "summary": text, "summary_source": "person" if text else ""}, summary=version["summary"]):
        raise Refused(409, SUMMARY_CHANGED)
    return True


async def _publishable(store: Any, version: Mapping[str, Any], body: Mapping[str, Any]) -> None:
    """Said before the summary is kept, so a refusal has changed nothing."""
    if not _words(body.get("summary"), "the summary", 10_000, lines=True):
        raise Refused(409, NO_SUMMARY)
    if not ready(version, [(f["role"], f["state"]) for f in await store.find(
            "file", version_id=version["id"]) if f["state"] != "replaced"]):
        raise Refused(409, NOT_READY)


async def summarise(store: Any, storage: Any, settings: Any, claude: Any, person: Person,
                    resource: Mapping[str, Any], version: Mapping[str, Any], body: Mapping[str, Any]
                    ) -> dict[str, Any]:
    """Save the summary, or with ``draft`` ask Claude for one, counted against
    the reviewer's own chapter as a chapter's committee's is."""
    if body.get("draft") is True:
        got = await service.draft_summary(store, storage, settings, claude, resource, version, person)
        return {**got, "changed": got["drafted"]}
    changed = await keep_summary(store, version, body)
    return {"summary": (await store.get("version", version["id"]))["summary"], "drafted": False,
            "message": "", "changed": changed}


async def summarise_submitted(store: Any, storage: Any, settings: Any, claude: Any, person: Person,
                              submission_id: str, body: Mapping[str, Any]) -> tuple[dict, dict, dict]:
    s, r, v = await _decider(store, person, submission_id)
    return s, r, await summarise(store, storage, settings, claude, person, r, v, body)


async def decide(store: Any, person: Person, submission_id: str, decision: str, body: Mapping[str, Any]
                 ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Approve, return or decline. Approved, the resource is the network's, and
    the version reviewed is what every chapter shows from its next request."""
    s, r, v = await _decider(store, person, submission_id)
    note = _words(body.get("note"), "the note to the chapter", 2000, needed=decision != "approve", lines=True)
    if decision == "approve":
        await _publishable(store, v, body)
        await keep_summary(store, v, body)
    return await _conflict(store.decide(s["id"], DECISIONS[decision], person.who, note)), r


# --- the network's resources (RS5) -----------------------------------------------------------


async def library(store: Any, person: Person, names: Mapping[str, str]) -> list[dict[str, Any]]:
    rows = [r for r in await store.catalogue(person.chapter_id) if r["owner"] == CENTRAL]
    ids = [r["id"] for r in rows]
    flags = [f["resource_id"] for f in await store.find("flag", resource_id=ids, status="open")]
    drafts = {v["resource_id"] for v in await store.find("version", resource_id=ids, number=None)}
    return [{**service.card(r), "status": r["status"], "chapter": names.get(r["from_chapter_id"], ""),
             "openFlags": flags.count(r["id"]), "draft": r["id"] in drafts} for r in rows]


async def one(store: Any, person: Person, resource_id: str, names: Mapping[str, str]) -> dict[str, Any]:
    r = await service.managed(store, person, _ref(resource_id), change=False)
    stored = await store.find("file", resource_id=r["id"])
    versions = [_version_view(v, stored) for v in await store.find("version", resource_id=r["id"])]
    flagged = await store.find("flag", resource_id=r["id"])
    numbers = {v["id"]: v["number"] for v in versions}
    return {**service.card(r), "status": r["status"], "chapter": names.get(r["from_chapter_id"], ""),
            "summary": r["summary"], "currentVersionId": r["current_version_id"],
            "retiredBy": r["retired_by_name"], "retiredAt": _iso(r["retired_at"]),
            "versions": sorted((v for v in versions if v["number"] is not None), key=lambda v: -v["number"]),
            # Newest first: the page works on the first.
            "drafts": [v for v in reversed(versions) if v["number"] is None],
            "flags": [_flag(f, r, numbers.get(f["version_id"]), names) for f in reversed(flagged)]}


async def start(store: Any, person: Person, resource_id: str, body: Mapping[str, Any]
                ) -> tuple[dict[str, Any], dict[str, Any]]:
    r = await service.managed(store, person, _ref(resource_id))
    if await store.find("version", resource_id=r["id"], number=None):
        raise Refused(409, ONE_DRAFT)
    return r, await service.add_version(store, person, r, body)


async def edit_draft(store: Any, person: Person, resource_id: str, version_id: str,
                     body: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Change what a draft says it changes, and a public video's address."""
    r, v = await service.draft(store, person, _ref(resource_id), _ref(version_id))
    values = {"change_note": _words(body.get("changeNote"), "what changed in this version", 2000,
                                    needed=True, lines=True)}
    if v["video_url"]:
        values["video_url"] = service._video_url(body.get("videoUrl"))
        if not values["video_url"]:
            raise Refused(400, "Enter the video's address.")
    changes = {k: {"from": v[k], "to": x} for k, x in values.items() if v[k] != x}
    if changes and not await store.change("version", v["id"], values, number=None):
        raise Refused(409, "This version is already published. Add a new version instead.")
    return r, changes


async def publish(store: Any, person: Person, resource_id: str, version_id: str, body: Mapping[str, Any]
                  ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Approve a revision: every chapter shows it from its next request. Answers
    the resource before and after."""
    r, v = await service.draft(store, person, _ref(resource_id), _ref(version_id))
    await _publishable(store, v, body)
    await keep_summary(store, v, body)
    return r, await service.publish(store, person, r["id"], v["id"])


# --- flags on the network's resources (RS17) -------------------------------------------------


def _flag(f: Mapping[str, Any], r: Mapping[str, Any], number: Optional[int], names: Mapping[str, str]
          ) -> dict[str, Any]:
    return {"id": f["id"], "resourceId": r["id"], "title": r["title"], "version": number,
            "currentVersion": r["version_number"], "note": f["note"], "at": _iso(f["created_at"]),
            "chapter": names.get(f["chapter_id"], ""), "personKind": f["person_kind"],
            "status": f["status"], "reply": f["reply"], "decidedBy": f["decided_by_name"],
            "decidedAt": _iso(f["decided_at"])}


async def flags(store: Any, person: Person, names: Mapping[str, str]) -> list[dict[str, Any]]:
    rows = {r["id"]: r for r in await store.catalogue(person.chapter_id) if r["owner"] == CENTRAL}
    found = await store.find("flag", resource_id=list(rows))
    numbers = {v["id"]: v["number"] for v in await store.find("version", id=[f["version_id"] for f in found])}
    return [_flag(f, rows[f["resource_id"]], numbers.get(f["version_id"]), names) for f in reversed(found)]


# --- the category list (RS10) ----------------------------------------------------------------


async def categories(store: Any) -> list[dict[str, Any]]:
    """Every category, in the order chapters offer them, the retired ones last,
    with how many resources across the network use each."""
    used = [r["category_id"] for r in await store.find("resource") if r["status"] != "retired"]
    return [{"id": c["id"], "name": c["name"], "description": c["description"],
             "retired": c["retired_at"] is not None, "used": used.count(c["id"])}
            for c in await _ordered(store)]


async def _ordered(store: Any) -> list[dict[str, Any]]:
    return sorted(await store.find("category"), key=lambda c: (
        c["retired_at"] is not None, c["position"], c["name"].lower()))


async def _category(store: Any, category_id: str) -> dict[str, Any]:
    c = await store.get("category", _ref(category_id))
    if c is None:
        raise Refused(404, NO_CATEGORY)
    return c


async def _category_values(store: Any, body: Mapping[str, Any], own_id: str = "") -> dict[str, str]:
    values = {"name": _words(body.get("name"), "the category's name", 120, needed=True),
              "description": _words(body.get("description"), "the description", 255)}
    for c in await store.find("category"):
        if c["id"] != own_id and c["name"].lower() == values["name"].lower():
            raise Refused(409, f"There is already a category named {c['name']}"
                               + (", retired. Bring it back instead." if c["retired_at"] else "."))
    return values


async def add_category(store: Any, body: Mapping[str, Any], now: Optional[datetime] = None) -> dict[str, Any]:
    values = await _category_values(store, body)
    last = max((c["position"] for c in await store.find("category")), default=0)
    return await store.add("category", {**values, "position": last + 1, "created_at": now or now_utc()})


async def edit_category(store: Any, category_id: str, body: Mapping[str, Any]
                        ) -> tuple[dict[str, Any], dict[str, Any]]:
    c = await _category(store, category_id)
    values = await _category_values(store, body, c["id"])
    changes = {k: {"from": c[k], "to": v} for k, v in values.items() if c[k] != v}
    if changes:
        await store.change("category", c["id"], values)
    return {**c, **values}, changes


async def move_category(store: Any, category_id: str, by_: Any) -> dict[str, Any]:
    c = await _category(store, category_id)
    rows = [x for x in await _ordered(store) if x["retired_at"] is None]
    at = next((i for i, x in enumerate(rows) if x["id"] == c["id"]), None)
    if at is None:
        raise Refused(409, "A retired category has no place in the list. Bring it back first.")
    if by_ not in (-1, 1) or isinstance(by_, bool):
        raise Refused(400, "Say whether the category moves up or down.")
    if not 0 <= at + by_ < len(rows):
        raise Refused(409, "This category is already the " + ("first." if by_ < 0 else "last."))
    rows.insert(at + by_, rows.pop(at))
    for i, x in enumerate(rows, 1):
        if x["position"] != i:
            await store.change("category", x["id"], {"position": i})
    return c


async def retire_category(store: Any, category_id: str, retired: bool,
                          now: Optional[datetime] = None) -> dict[str, Any]:
    """Take a category off the list people choose from, or bring it back. The
    resources that have it keep it."""
    c = await _category(store, category_id)
    if (c["retired_at"] is not None) is retired:
        raise Refused(409, "This category is already retired." if retired else "This category is not retired.")
    await store.change("category", c["id"], {"retired_at": (now or now_utc()) if retired else None})
    return c


# --- each chapter's monthly limit (RD7) ------------------------------------------------------


async def limits(store: Any, settings: Any, chapters: list[dict[str, Any]]) -> dict[str, Any]:
    out = []
    for c in chapters:
        own = await store.get("chapter", c["id"])
        out.append({**await spending.usage(store, settings, c["id"]), "id": c["id"], "name": c["name"],
                    "own": bool(own and own["monthly_limit"] is not None),
                    "changedBy": (own or {}).get("updated_by") or "",
                    "changedAt": _iso((own or {}).get("updated_at"))})
    return {"chapters": out, "starting": float(settings.resources_assistant_default_budget)}


async def set_limit(store: Any, settings: Any, chapter: Optional[Mapping[str, Any]], limit: Any,
                    actor: str, now: Optional[datetime] = None) -> dict[str, Any]:
    """Dollars a month, or None for the starting limit every chapter has."""
    if chapter is None:
        raise Refused(404, NO_CHAPTER)
    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, (int, float)) \
                or not 0 <= limit <= MOST_LIMIT:
            raise Refused(400, f"The limit is an amount in dollars, from 0 to {MOST_LIMIT:,}.")
        limit = round(float(limit), 2)
    before = (await spending.usage(store, settings, chapter["id"]))["limit"]
    await store.set_chapter(chapter["id"], {"monthly_limit": limit, "updated_at": now or now_utc(),
                                            "updated_by": actor[:255]})
    after = (await spending.usage(store, settings, chapter["id"]))["limit"]
    return {"from": before, "to": after}


# --- a person's history (RD5) ----------------------------------------------------------------


def _whose(body: Mapping[str, Any], chapters: Mapping[str, str]) -> tuple[str, str, str]:
    if body.get("chapterId") not in chapters:
        raise Refused(400, "Choose the person's chapter.")
    if body.get("kind") not in ("member", "client"):
        raise Refused(400, "Say whether the person is a member or a client.")
    if not str(body.get("personId") or "").strip():
        raise Refused(400, "Enter the person's id.")
    return body["chapterId"], body["kind"], service._id(body["personId"], "id")


async def history_of(store: Any, people: Any, body: Mapping[str, Any], chapters: Mapping[str, str]
                     ) -> dict[str, Any]:
    """How much is recorded of one person: counts, never what they opened."""
    chapter_id, kind, person_id = _whose(body, chapters)
    whose = {"chapter_id": chapter_id, "person_kind": kind, "person_id": person_id}
    n = {table: len(await store.find(table, **whose)) for table in ("access", "rating", "flag")}
    if not any(n.values()):
        raise Refused(404, NOTHING_RECORDED)
    listed = await people.get(chapter_id, person_id) if kind == "member" else None
    today = now_utc().date()
    live = [x for x in await store.find("link", chapter_id=chapter_id, contact_id=person_id)
            if service._link_state(x, today) == "active"] if kind == "client" else []
    return {"chapterId": chapter_id, "chapter": chapters[chapter_id], "kind": kind, "personId": person_id,
            "name": (listed or {}).get("name") or "", "opened": n["access"], "rated": n["rating"],
            "flagged": n["flag"], "liveLink": bool(live)}


async def forget(store: Any, people: Any, body: Mapping[str, Any], chapters: Mapping[str, str]
                 ) -> dict[str, Any]:
    """Take the person out of every opening, rating and flag. The rows stay, so
    every count does."""
    found = await history_of(store, people, body, chapters)
    await store.forget_person(found["chapterId"], found["kind"], found["personId"])
    return found
