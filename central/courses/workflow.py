"""The life of a course on the central system: drafts, publishing, approval
and retirement (prds/145-course-editor-plan.md CE4, CE5, D2, D3, D7, D10;
task 5). The router decides nothing; every rule is here.

- **Who (D2).** A *Trainer* creates a course, saves its draft, publishes a
  minor revision, asks for approval, withdraws a request and asks for a
  retirement. A *Course approver* approves or returns a request, and never
  one on a draft they saved since the last publish, or a retirement they
  asked for. Either role may read every course; holding Administrator alone
  does neither.
- **One draft per course (D3).** A save names the version it was based on;
  a save over a newer one is refused with who saved it and when
  (``store.Conflict``). A draft waiting for approval is not edited: the
  trainer withdraws the request first.
- **Publishing (CE4).** A minor revision publishes at once, after a warning
  when steps were added or removed. A significant revision, a first 1.0, or
  a change of the onboarding choice waits for a Course approver. The trainer
  chooses minor or significant and writes the change for the trainee; the
  number and the change log row are written here (D4).
- **The checks at save (D7)** never stop a save; *Publish* and *Ask for
  approval* refuse, in words, while one that blocks stands.
- **Retirement (D10).** A trainer asks, a Course approver approves; a
  retired course leaves the published set, and nothing is deleted.

``central_course.draft_state`` is ``""`` (no request), ``open`` (a draft,
no request), ``waiting`` (a revision waiting for a Course approver) or
``retiring`` (a retirement waiting). While ``retiring``,
``central_course.retired_by`` holds the asker as ``<chapter id>/<user id>``,
so the approver can be told apart from them; once approved it holds the
approver's name, and ``retired_at`` is set.
"""

from __future__ import annotations

import base64
import re
from datetime import datetime, timezone
from typing import Any, Optional

from courses import render

from ..service import Refused
from . import editor, review
from . import service as courses
from .store import Conflict

NOT_FOUND = "The central system holds no course with that id."
NOT_A_ROLE = ("The Courses tab is for trainers and course approvers. Ask a central services "
              "administrator for the Trainer or Course approver role.")
STATUS_WORDS = {"published": "Published", "draft": "Draft open", "waiting": "Waiting for approval",
                "retiring": "Retirement asked", "retired": "Retired"}


class Warned(Refused):
    """A minor publish that adds or removes steps, not yet confirmed (CE4)."""

    def __init__(self, detail: str, warning: dict[str, Any]) -> None:
        super().__init__(409, detail)
        self.extra = {"warning": warning}


class Checked(Refused):
    """A publish or a request refused by the checks at save (D7)."""

    def __init__(self, detail: str, problems: list[dict[str, Any]]) -> None:
        super().__init__(400, detail)
        self.extra = {"checks": problems}


class Stale(Refused):
    """A save, publish or approval over a version that is no longer the latest (D3)."""

    def __init__(self, detail: str, latest: dict[str, Any]) -> None:
        super().__init__(409, detail)
        self.extra = {"conflict": latest}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _when(value: Any) -> Optional[str]:
    return value.isoformat() if isinstance(value, datetime) else (value or None)


def actor(who: dict[str, Any]) -> str:
    name = who.get("name") or who.get("userName") or ""
    return f"{name} ({who['chapterName']})" if who.get("chapterName") else name


def person(who: dict[str, Any]) -> dict[str, Any]:
    """The person as a draft save names them: chapter, user id and name."""
    return {"chapterId": who.get("chapterId") or "", "userId": who.get("userId") or "",
            "name": actor(who)}


def _ident(who: dict[str, Any]) -> str:
    return f"{who.get('chapterId') or ''}/{who.get('userId') or ''}"


def may_read(who: dict[str, Any]) -> bool:
    roles = who.get("roles") or []
    return courses.TRAINER in roles or courses.APPROVER in roles


def require_reader(who: dict[str, Any]) -> None:
    if not may_read(who):
        raise Refused(403, NOT_A_ROLE)


def require_trainer(who: dict[str, Any], doing: str) -> None:
    if not courses.is_trainer(who):
        raise Refused(403, f"Only a Trainer may {doing}. Ask a central services administrator "
                           "for the Trainer role if you need it.")


async def _course(store: Any, course_id: str) -> dict[str, Any]:
    course = await store.get_course(course_id)
    if not course:
        raise Refused(404, NOT_FOUND)
    return course


async def _published(store: Any, course: dict[str, Any]) -> Optional[dict[str, Any]]:
    rid = course.get("published_revision_id")
    return await store.get_revision(rid) if rid else None


def _draft_open(course: dict[str, Any], published: Optional[dict[str, Any]]) -> bool:
    """A draft saved since the last publish."""
    since = int((published or {}).get("draft_version") or 0) if published else 0
    return int(course.get("draft_version") or 0) > since


def status(course: dict[str, Any], published: Optional[dict[str, Any]]) -> str:
    if course.get("retired_at"):
        return "retired"
    state = course.get("draft_state") or ""
    if state in ("waiting", "retiring"):
        return state
    if _draft_open(course, published) or not published:
        return "draft"
    return "published"


async def _authors(store: Any, course: dict[str, Any], published: Optional[dict[str, Any]]
                   ) -> list[dict[str, Any]]:
    """Everyone who saved the draft since the last publish (D2's "author")."""
    since = int((published or {}).get("draft_version") or 0) if published else 0
    out = []
    for d in await store.list_drafts(course["id"]):
        if int(d["version"]) > since:
            out.append({"chapterId": d.get("saved_by_chapter_id") or "",
                        "userId": d.get("saved_by_user_id") or "", "name": d.get("saved_by_name") or ""})
    return out


async def _source(store: Any, course: dict[str, Any], published: Optional[dict[str, Any]]
                  ) -> dict[str, Any]:
    """The text the editor opens: the latest draft while one is open or
    waiting, else the published revision."""
    if _draft_open(course, published) or not published:
        draft = await store.get_draft(course["id"], int(course["draft_version"]))
        if draft:
            return draft
    return published or {}


async def known_roles(store: Any) -> list[str]:
    """The training sign-ins the courses on the central system use (D5)."""
    roles: list[str] = []
    for _, rev in await store.published():
        roles += editor.roles_in(rev["markdown"])
    return list(dict.fromkeys([*editor.STANDARD_ROLES, *roles]))


# --- the list --------------------------------------------------------------------------------


async def list_courses(store: Any, who: dict[str, Any]) -> dict[str, Any]:
    require_reader(who)
    rows = []
    for course in await store.list_courses():
        published = await _published(store, course)
        source = await _source(store, course, published)
        details = editor.read_details(source.get("course_yaml") or "")
        state = status(course, published)
        latest = (await store.get_draft(course["id"], int(course["draft_version"]))
                  if int(course.get("draft_version") or 0) else None)
        edited_at = latest["saved_at"] if latest else course.get("published_at")
        rows.append({
            "id": course["id"], "title": details["title"] or render.parse(source.get("markdown") or "")["title"],
            "revision": (published or {}).get("revision") or "", "status": state,
            "statusWords": STATUS_WORDS[state], "publishedAt": _when(course.get("published_at")),
            "editedBy": (latest or {}).get("saved_by_name") or course.get("published_by") or "",
            "editedAt": _when(edited_at),
            "ownChapter": editor.own_chapter(source.get("markdown") or "")})
    return {"courses": rows, "mayEdit": courses.is_trainer(who),
            "mayApprove": courses.APPROVER in (who.get("roles") or [])}


# --- one course ------------------------------------------------------------------------------


async def open_course(store: Any, course_id: str, who: dict[str, Any],
                      events: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Everything the editor and the approval screen show for one course."""
    require_reader(who)
    course = await _course(store, course_id)
    published = await _published(store, course)
    source = await _source(store, course, published)
    held = set((source.get("pictures") or {}).keys())
    model = editor.to_model(source.get("course_yaml") or "", source.get("markdown") or "",
                            source.get("pictures") or {})
    state = status(course, published)
    authors = await _authors(store, course, published)
    request = None
    if state == "waiting":
        rev = model["revision"]
        row = editor.change_of(source.get("markdown") or "", rev)
        asked = await store.get_draft(course_id, int(course["draft_version"]))
        request = {"kind": "revision", "revision": rev,
                   "significant": editor.major(rev) > editor.major((published or {}).get("revision") or ""),
                   "change": row["change"], "askedBy": (asked or {}).get("saved_by_name") or row["author"],
                   "askedAt": _when((asked or {}).get("saved_at")), "version": int(course["draft_version"]),
                   "reviewed": False, "review": None}
        done = next((r for r in review.reviews_in(events or [])
                     if review.covers(r["version"], int(course["draft_version"]))), None)
        if done:
            request.update(reviewed=True, review=done)
    elif state == "retiring":
        request = {"kind": "retire", "askedBy": "", "askedAt": None}
    for e in events or []:
        if request and request["kind"] == "retire" and e.get("action") == "Ask to retire" and not request["askedBy"]:
            request.update(askedBy=e.get("who") or "", askedAt=e.get("at"),
                           reason=(e.get("details") or {}).get("reason") or "")
    mine = {_ident(who)}
    revisions = sorted(await store.list_revisions(course_id), key=lambda r: r["created_at"], reverse=True)
    return {
        "id": course_id, "folder": course["folder"], "status": state, "statusWords": STATUS_WORDS[state],
        "published": ({"revision": published["revision"], "at": _when(course.get("published_at")),
                       "by": course.get("published_by") or ""} if published else None),
        "version": int(course.get("draft_version") or 0), "model": model,
        "checks": editor.checks(model, await known_roles(store), held),
        "ownChapter": editor.own_chapter(source.get("markdown") or ""),
        "request": request,
        "mayEdit": courses.is_trainer(who),
        "mayApprove": courses.APPROVER in (who.get("roles") or []),
        "isAuthor": any(_ident(a) in mine for a in authors),
        "isRetireAsker": state == "retiring" and (course.get("retired_by") or "") == _ident(who),
        "revisions": [{"revision": r["revision"], "kind": r["kind"], "change": r.get("change") or "",
                       "at": _when(r["created_at"]), "by": r.get("created_by") or "",
                       "approvedBy": r.get("approved_by") or ""} for r in revisions],
        "choices": editor.choices(await known_roles(store)),
        "events": [{k: e.get(k) for k in ("at", "who", "action", "summary")} for e in (events or [])],
        "review": next(iter(review.reviews_in(events or [])), None),
    }


# --- creating and saving ---------------------------------------------------------------------


async def create(store: Any, body: dict[str, Any], who: dict[str, Any],
                 now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """A new course at revision 0.1, as a draft only trainers see (CE4, D4)."""
    require_trainer(who, "create a course")
    try:
        cid = courses.check_new_id(str(body.get("id") or ""))
    except ValueError as exc:
        raise Refused(400, str(exc))
    title = " ".join(str(body.get("title") or "").split())
    if not title:
        raise Refused(400, "Write the course's title.")
    if await store.get_course(cid):
        raise Refused(409, f"The central system already holds a course with the id {cid}. "
                           "Choose another id.")
    when = now or _now()
    course_yaml, markdown = editor.skeleton(cid, title, when)
    await store.create_course(cid, cid, created_by=actor(who), now=when)
    await store.save_draft(cid, 0, {"course_yaml": course_yaml, "markdown_name": f"{cid}.md",
                                    "markdown": markdown, "pictures": {}}, person(who), now=when)
    return {"id": cid}, {"action": "Create course", "summary": f"Created the course {title} ({cid})",
                         "fields": {"course": {"from": None, "to": cid}}}


def _conflict(latest: dict[str, Any]) -> Stale:
    who = latest.get("saved_by_name") or "someone else"
    when = latest.get("saved_at")
    stamp = when.astimezone(editor.TZ).strftime("%m/%d/%Y %I:%M %p") if isinstance(when, datetime) else ""
    return Stale(f"{who} saved this draft{' at ' + stamp if stamp else ''}, after the version you "
                 "opened. Nothing was overwritten. Reload the course to see their changes, then make "
                 "yours again.", {"version": latest.get("version"), "by": who, "at": _when(when)})


async def save(store: Any, course_id: str, body: dict[str, Any], who: dict[str, Any],
               now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Save a new version of the draft (D3). The checks are returned, never
    a refusal (D7)."""
    require_trainer(who, "edit a course")
    course = await _course(store, course_id)
    if course.get("retired_at"):
        raise Refused(409, "This course is retired, so it is no longer edited.")
    if (course.get("draft_state") or "") == "waiting":
        raise Refused(409, "This draft is waiting for a Course approver, so it is not edited now. "
                           "Withdraw the request first (Other Actions ▾, Withdraw the request), then "
                           "edit it.")
    try:
        based_on = int(body.get("basedOn"))
    except (TypeError, ValueError):
        raise Refused(400, "The save does not say which version it was based on. Reload the course.")
    try:
        model = editor.normalise(body.get("model") or {})
    except ValueError as exc:
        raise Refused(400, str(exc))
    published = await _published(store, course)
    base = await _source(store, course, published)
    model["details"]["id"] = course_id
    name = base.get("markdown_name") or f"{course_id}.md"
    # The revision line and the change log are never typed (D4): the base's own.
    base_model = editor.to_model(base.get("course_yaml") or "", base.get("markdown") or "")
    model["updated"], model["changeLog"] = base_model["updated"], base_model["changeLog"]
    used = {st["picture"]["name"] for sec in model["sections"] for st in sec.get("steps") or []
            if st.get("picture")}
    pictures = {}
    for pic in used:
        dig = model["pictures"].get(pic) or (base.get("pictures") or {}).get(pic)
        if dig and await store.get_picture(dig):
            pictures[pic] = dig
    model["pictures"] = pictures
    course_yaml, markdown = editor.to_texts(model, base.get("course_yaml") or "", name)
    if len(markdown) > editor.MAX_MARKDOWN:
        raise Refused(413, "The course is too long to save in one piece. Split it into two courses.")
    try:
        saved = await store.save_draft(course_id, based_on, {
            "course_yaml": course_yaml, "markdown_name": name, "markdown": markdown,
            "pictures": pictures}, person(who), now=now)
    except Conflict as exc:
        raise _conflict(exc.latest)
    fresh = editor.to_model(course_yaml, markdown, pictures)
    found = editor.checks(fresh, await known_roles(store), set(pictures))
    return ({"version": saved["version"], "model": fresh, "checks": found,
             "ownChapter": editor.own_chapter(markdown)},
            {"action": "Save draft", "summary": f"Saved version {saved['version']} of the draft of {course_id}",
             "fields": {"draftVersion": {"from": based_on, "to": saved["version"]}}})


async def picture(store: Any, course_id: str, body: dict[str, Any], who: dict[str, Any],
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """Keep an uploaded picture (CE8, D8) and give its file name in the course
    folder's ``pictures/`` and its digest. The draft names it at its next save."""
    require_trainer(who, "add a picture")
    await _course(store, course_id)
    raw = str(body.get("data") or "")
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw, validate=True)
    except (ValueError, TypeError):
        raise Refused(400, "The picture could not be read. Choose the file again.")
    try:
        content_type = courses.picture_type(data)
    except ValueError as exc:
        raise Refused(400, str(exc))
    digest = courses.digest_of(data)
    await store.put_picture(digest, content_type, data, now=now)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", str(body.get("name") or "picture").rsplit(".", 1)[0]).strip("-.")
    ext = "png" if content_type == "image/png" else "jpg"
    name = f"{(stem or 'picture')[:60]}-{digest[:8]}.{ext}"
    if not render.PICTURE_NAME_RE.match(name):
        name = f"picture-{digest[:8]}.{ext}"
    return {"name": name, "digest": digest, "contentType": content_type, "size": len(data)}


# --- publishing (CE4) ------------------------------------------------------------------------


async def _latest_draft(store: Any, course: dict[str, Any], version: Any) -> dict[str, Any]:
    try:
        version = int(version)
    except (TypeError, ValueError):
        raise Refused(400, "The request does not say which version of the draft it is for. Reload the course.")
    if version != int(course.get("draft_version") or 0):
        latest = await store.get_draft(course["id"], int(course["draft_version"])) or {}
        raise _conflict(latest)
    draft = await store.get_draft(course["id"], version)
    if not draft:
        raise Refused(409, "There is no saved draft to publish. Save the course first.")
    return draft


def _onboarding(text: str) -> str:
    return editor.read_details(text)["onboarding"]


async def publish(store: Any, course_id: str, body: dict[str, Any], who: dict[str, Any],
                  now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """*Publish*: a minor revision goes live at once (after the warning on
    added or removed steps); a significant one, a first 1.0 or a change of the
    onboarding choice goes to *Waiting for approval* (CE4)."""
    require_trainer(who, "publish a course")
    course = await _course(store, course_id)
    if course.get("retired_at"):
        raise Refused(409, "This course is retired, so it is no longer published.")
    state = course.get("draft_state") or ""
    if state == "waiting":
        raise Refused(409, "This draft is already waiting for a Course approver.")
    if state == "retiring":
        raise Refused(409, "A retirement of this course is waiting for a Course approver. Ask them to "
                           "decide it first.")
    published = await _published(store, course)
    if not _draft_open(course, published) and published:
        raise Refused(409, "There is nothing new to publish: the draft is the published revision. "
                           "Make a change and save it first.")
    draft = await _latest_draft(store, course, body.get("version"))
    kind = str(body.get("kind") or "")
    if kind not in ("minor", "significant"):
        raise Refused(400, "Choose minor or significant.")
    change = " ".join(str(body.get("change") or "").split())
    if not change:
        raise Refused(400, "Write the change for the trainee: a returning reminder shows it.")
    model = editor.to_model(draft["course_yaml"], draft["markdown"], draft.get("pictures") or {})
    problems = editor.blocking(editor.checks(model, await known_roles(store),
                                             set((draft.get("pictures") or {}).keys())))
    if problems:
        raise Checked(f"The draft is not ready to publish: {len(problems)} "
                      f"{'thing needs' if len(problems) == 1 else 'things need'} attention. Each is "
                      "shown beside its box.", problems)
    before = (published or {}).get("revision") or ""
    revision = editor.next_revision(before, kind)
    onboarding_changed = _onboarding(draft["course_yaml"]) != _onboarding((published or {}).get("course_yaml") or "")
    needs_approval = editor.major(revision) > editor.major(before) or onboarding_changed
    when = now or _now()
    markdown = editor.stamp(draft["markdown"], revision, when, actor(who), change, before)
    title = model["details"]["title"]
    if needs_approval:
        saved = await store.save_draft(course_id, int(draft["version"]), {
            "course_yaml": draft["course_yaml"], "markdown_name": draft["markdown_name"],
            "markdown": markdown, "pictures": draft.get("pictures") or {}}, person(who), now=when)
        await store.update_course(course_id, {"draft_state": "waiting"})
        why = ("a significant revision" if editor.major(revision) > editor.major(before) and before
               else "its first revision 1.0" if editor.major(revision) > editor.major(before)
               else "a change of the onboarding choice")
        return ({"result": "waiting", "revision": revision, "version": saved["version"],
                 "words": f"Revision {revision} is waiting for a Course approver, because it is {why}. "
                          "It goes live when one approves it."},
                {"action": "Ask for approval",
                 "summary": f"Asked for approval of revision {revision} of {title} ({course_id}): {change}",
                 "fields": {"status": {"from": STATUS_WORDS["draft"], "to": STATUS_WORDS["waiting"]}}})
    if published:
        moved = editor.added_removed(published["markdown"], draft["markdown"])
        if (moved["added"] or moved["removed"]) and not body.get("confirmed"):
            raise Warned("This minor revision adds or removes steps. A trainee who completed the "
                         "course is not asked to take it again, so they never see the new steps. "
                         "Publish it as a significant revision if they should.", moved)
    rev = await store.add_revision({
        "course_id": course_id, "revision": revision, "kind": "minor", "course_yaml": draft["course_yaml"],
        "markdown_name": draft["markdown_name"], "markdown": markdown,
        "pictures": draft.get("pictures") or {}, "change": change, "created_by": actor(who),
        "draft_version": int(draft["version"])}, now=when)
    await store.publish(course_id, rev["id"], by=actor(who), now=when)
    await store.update_course(course_id, {"draft_state": ""})
    return ({"result": "published", "revision": revision,
             "words": f"Revision {revision} is published. Each chapter shows it after its next check-in."},
            {"action": "Publish minor revision",
             "summary": f"Published revision {revision} of {title} ({course_id}): {change}",
             "fields": {"revision": {"from": before or None, "to": revision}}})


async def withdraw(store: Any, course_id: str, who: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """A trainer takes back a request for approval, to edit the draft again."""
    require_trainer(who, "withdraw a request for approval")
    course = await _course(store, course_id)
    if (course.get("draft_state") or "") != "waiting":
        raise Refused(409, "Nothing of this course is waiting for approval.")
    await store.update_course(course_id, {"draft_state": "open"})
    return ({"status": "draft"}, {"action": "Withdraw request",
                                  "summary": f"Withdrew the request for approval of {course_id}",
                                  "fields": {"status": {"from": STATUS_WORDS["waiting"],
                                                        "to": STATUS_WORDS["draft"]}}})


# --- approval (D2) ---------------------------------------------------------------------------


async def _check_approver(store: Any, course: dict[str, Any], who: dict[str, Any], doing: str) -> None:
    if courses.APPROVER not in (who.get("roles") or []):
        raise Refused(403, f"Only a Course approver may {doing}. Ask a central services "
                           "administrator for the Course approver role if you need it.")
    state = course.get("draft_state") or ""
    if state == "retiring":
        asker = (course.get("retired_by") or "").partition("/")
        if not courses.may_approve(who, {"chapterId": asker[0], "userId": asker[2]}):
            raise Refused(403, "You asked for this retirement, so another Course approver decides it.")
        return
    if state != "waiting":
        raise Refused(409, "Nothing of this course is waiting for approval.")
    published = await _published(store, course)
    for author in await _authors(store, course, published):
        if not courses.may_approve(who, author):
            raise Refused(403, "You saved this draft since it was last published, so another Course "
                               "approver must decide it.")


async def changes(store: Any, course_id: str, who: dict[str, Any]) -> dict[str, Any]:
    """The approval screen: what changed since the published revision,
    section by section."""
    require_reader(who)
    course = await _course(store, course_id)
    published = await _published(store, course)
    source = await _source(store, course, published)
    new = editor.to_model(source.get("course_yaml") or "", source.get("markdown") or "")
    old = editor.to_model(published["course_yaml"], published["markdown"]) if published else None
    moved = editor.added_removed(published["markdown"], source.get("markdown") or "") if published \
        else {"added": [], "removed": []}
    return {"changes": editor.changes(old, new), "added": moved["added"], "removed": moved["removed"],
            "from": (published or {}).get("revision") or "", "to": new["revision"]}


async def approve(store: Any, course_id: str, body: dict[str, Any], who: dict[str, Any],
                  now: Optional[datetime] = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """*Approve and publish* a waiting revision, or approve a retirement."""
    course = await _course(store, course_id)
    await _check_approver(store, course, who, "approve a course")
    when = now or _now()
    if (course.get("draft_state") or "") == "retiring":
        published = await _published(store, course)
        await store.update_course(course_id, {"retired_at": when, "retired_by": actor(who)[:255],
                                              "draft_state": "open" if _draft_open(course, published) else ""})
        return ({"result": "retired", "words": "The course is retired. Each chapter's Training center "
                                               "drops it after its next check-in."},
                {"action": "Approve retirement", "summary": f"Approved the retirement of {course_id}",
                 "fields": {"status": {"from": STATUS_WORDS["retiring"], "to": STATUS_WORDS["retired"]}}})
    draft = await _latest_draft(store, course, body.get("version"))
    published = await _published(store, course)
    before = (published or {}).get("revision") or ""
    model = editor.to_model(draft["course_yaml"], draft["markdown"])
    revision = model["revision"]
    row = editor.change_of(draft["markdown"], revision)
    markdown = editor.stamp(draft["markdown"], revision, when, row["author"], row["change"], before)
    kind = "significant" if editor.major(revision) > editor.major(before) else "minor"
    rev = await store.add_revision({
        "course_id": course_id, "revision": revision, "kind": kind, "course_yaml": draft["course_yaml"],
        "markdown_name": draft["markdown_name"], "markdown": markdown,
        "pictures": draft.get("pictures") or {}, "change": row["change"],
        "created_by": draft.get("saved_by_name") or row["author"], "approved_by": actor(who),
        "draft_version": int(draft["version"])}, now=when)
    await store.publish(course_id, rev["id"], by=actor(who), now=when)
    await store.update_course(course_id, {"draft_state": ""})
    return ({"result": "published", "revision": revision,
             "words": f"Revision {revision} is published. Each chapter shows it after its next check-in."},
            {"action": "Approve and publish",
             "summary": f"Approved and published revision {revision} of {model['details']['title']} "
                        f"({course_id})",
             "fields": {"revision": {"from": before or None, "to": revision}}})


async def return_(store: Any, course_id: str, body: dict[str, Any], who: dict[str, Any]
                  ) -> tuple[dict[str, Any], dict[str, Any]]:
    """*Return to the trainer*, with a reason: the revision goes back to an
    open draft, a retirement is not made."""
    course = await _course(store, course_id)
    await _check_approver(store, course, who, "return a course")
    reason = " ".join(str(body.get("reason") or "").split())
    if not reason:
        raise Refused(400, "Write the reason, so the trainer knows what to change.")
    if (course.get("draft_state") or "") == "retiring":
        published = await _published(store, course)
        await store.update_course(course_id, {"retired_by": "",
                                              "draft_state": "open" if _draft_open(course, published) else ""})
        return ({"status": "returned"},
                {"action": "Return retirement", "summary": f"Did not retire {course_id}: {reason}",
                 "fields": {"status": {"from": STATUS_WORDS["retiring"], "to": STATUS_WORDS["published"]}},
                 "reason": reason})
    await store.update_course(course_id, {"draft_state": "open"})
    return ({"status": "returned"},
            {"action": "Return to the trainer", "summary": f"Returned the draft of {course_id}: {reason}",
             "fields": {"status": {"from": STATUS_WORDS["waiting"], "to": STATUS_WORDS["draft"]}},
             "reason": reason})


async def ask_retire(store: Any, course_id: str, body: dict[str, Any], who: dict[str, Any]
                     ) -> tuple[dict[str, Any], dict[str, Any]]:
    """A trainer asks for a course to be retired (D10)."""
    require_trainer(who, "ask for a retirement")
    course = await _course(store, course_id)
    if course.get("retired_at"):
        raise Refused(409, "This course is already retired.")
    state = course.get("draft_state") or ""
    if state == "waiting":
        raise Refused(409, "A revision of this course is waiting for a Course approver. Withdraw it, "
                           "or have it decided, first.")
    if state == "retiring":
        raise Refused(409, "A retirement of this course has already been asked for.")
    reason = " ".join(str(body.get("reason") or "").split())
    if not reason:
        raise Refused(400, "Write why the course should be retired.")
    await store.update_course(course_id, {"draft_state": "retiring", "retired_by": _ident(who)})
    return ({"status": "retiring"},
            {"action": "Ask to retire", "summary": f"Asked to retire {course_id}: {reason}",
             "fields": {"status": {"from": None, "to": STATUS_WORDS["retiring"]}}, "reason": reason})


# --- Review this draft (CE7, D11) -----------------------------------------------------------


async def to_review(store: Any, course_id: str, body: dict[str, Any], who: dict[str, Any]
                    ) -> dict[str, Any]:
    """What *Review this draft* reads: the course as the editor opens it, the
    saved draft or, with none, the published revision. The press names the
    version the trainer is looking at; a newer save is refused as a save is
    (D3), so the notes never land on text the trainer has not seen."""
    require_trainer(who, "ask for a review")
    course = await _course(store, course_id)
    try:
        version = int(body.get("version"))
    except (TypeError, ValueError):
        raise Refused(400, "The request does not say which version of the draft it is for. Reload the course.")
    if version != int(course.get("draft_version") or 0):
        latest = await store.get_draft(course_id, int(course["draft_version"])) or {}
        raise _conflict(latest)
    published = await _published(store, course)
    source = await _source(store, course, published)
    model = editor.to_model(source.get("course_yaml") or "", source.get("markdown") or "",
                            source.get("pictures") or {})
    return {"model": model, "version": version, "title": model["details"]["title"] or course_id}


# --- the preview (D6) ------------------------------------------------------------------------


async def preview(store: Any, course_id: str, who: dict[str, Any], version: Optional[int] = None,
                  revision: str = "") -> str:
    """A draft version, a published revision, or the course as it stands."""
    require_reader(who)
    course = await _course(store, course_id)
    if revision:
        rev = next((r for r in await store.list_revisions(course_id) if r["revision"] == revision), None)
        if not rev:
            raise Refused(404, "The course has no revision by that number.")
        source, label = rev, f"Preview of the published revision {revision}."
    elif version:
        source = await store.get_draft(course_id, int(version))
        if not source:
            raise Refused(404, "The course has no draft version by that number.")
        label = f"Preview of the draft, version {version}."
    else:
        published = await _published(store, course)
        source = await _source(store, course, published)
        label = "Preview."
    pictures = source.get("pictures") or {}

    def url(name: str) -> Optional[str]:
        dig = pictures.get(name)
        return f"/central/api/courses/pictures/{dig}" if dig else None

    return editor.preview_html(source.get("markdown") or "", url, label)


async def picture_bytes(store: Any, digest: str, who: dict[str, Any]) -> dict[str, Any]:
    require_reader(who)
    pic = await store.get_picture((digest or "").strip().lower())
    if not pic:
        raise Refused(404, "The central system holds no picture by that name.")
    return pic
