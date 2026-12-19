"""The rules of courses held on the central system (prds/145-course-editor-plan.md
CE2, CE4, CE6, CE8, D2, D8, D9, D12; task 3).

The router decides nothing; every rule is here:

- **Who may do what (D2).** A *Trainer* creates courses, edits drafts and
  publishes minor revisions; a *Course approver* approves a significant one,
  and never their own draft. Holding Administrator alone does neither.
- **The published set (D9).** What chapters fetch: each course with a live
  revision and not retired, as its ``course.yaml`` and Markdown texts and
  the pictures it shows. Its ``version`` changes whenever any course's live
  revision does, so a chapter fetches only when it changed.
- **Pictures (CE8, D8).** PNG or JPEG, at most 2 MB, kept once by digest; a
  chapter is served only a picture a live revision shows.
- **The one-time import (CE2).** Today's repository courses, copied in as
  the starting set; the two test courses never (D9). A course is read by
  ``courses.catalog.load_course``, the reader every chapter uses, so a course
  the chapters would leave out is left out here too, with the reason.
"""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from courses import catalog, render

#: Used by the test suite and the training system only: never copied into the
#: central system, never overwritten by the write-back (D9).
TEST_COURSES = ("reminder-test", "onboarding-test")
#: The two course roles (D2), as ``central/access.py`` holds them.
TRAINER = "trainer"
APPROVER = "course_approver"
#: D8: a picture is at most 2 MB.
MAX_PICTURE_BYTES = 2 * 1024 * 1024
#: The name a course carries in the history.
CATEGORY = "Courses"
#: Every answer about a course a chapter may not have, in the same words.
NOT_FOUND = "The central system holds no published picture by that name."


# --- who may do what (D2) -------------------------------------------------------------------


def is_trainer(who: dict[str, Any]) -> bool:
    return TRAINER in (who.get("roles") or [])


def may_approve(who: dict[str, Any], author: dict[str, Any]) -> bool:
    """A Course approver, other than the draft's author (D2). ``author`` names
    the person by ``chapterId`` and ``userId``."""
    if APPROVER not in (who.get("roles") or []):
        return False
    same = ((who.get("chapterId") or "", who.get("userId") or "")
            == (author.get("chapterId") or "", author.get("userId") or ""))
    return not same


def check_new_id(course_id: str) -> str:
    """A new course's id (D4): lower case, digits and hyphens, not reserved,
    not a test course. Raises ValueError with the words to show."""
    cid = (course_id or "").strip()
    if not catalog.ID_RE.match(cid):
        raise ValueError("A course's id is lower case letters, digits and hyphens, starting with a "
                         "letter or digit, at most 63 characters: for example mentor-basics.")
    if cid in catalog.RESERVED_IDS:
        raise ValueError(f"{cid} is a word the course pages use for themselves. Choose another id.")
    if cid in TEST_COURSES:
        raise ValueError(f"{cid} is a test course, kept in the repository only. Choose another id.")
    return cid


# --- pictures (CE8, D8) ---------------------------------------------------------------------


def digest_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def picture_type(data: bytes) -> str:
    """The picture's content type, from its first bytes. Raises ValueError
    with the words to show for anything but a PNG or JPEG of 2 MB or less."""
    if len(data) > MAX_PICTURE_BYTES:
        raise ValueError(f"The picture is {len(data) / 1024 / 1024:.1f} MB; a picture is at most 2 MB.")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    raise ValueError("The picture is not a PNG or a JPEG.")


# --- the published set (D9) -----------------------------------------------------------------


def set_version(published: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    """The published set's version: changes when any course's live revision
    changes, a course is retired, or a course is added."""
    key = json.dumps(sorted((c["id"], r["id"]) for c, r in published))
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _when(value: Any) -> Optional[str]:
    return value.isoformat() if isinstance(value, datetime) else (value or None)


def course_payload(course: dict[str, Any], revision: dict[str, Any],
                   pictures: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """One published course as a chapter receives it: the texts it writes to
    a course folder, and each picture by name and digest (fetched apart)."""
    return {
        "id": course["id"], "folder": course["folder"], "revision": revision["revision"],
        "revisionId": revision["id"], "publishedAt": _when(course.get("published_at")),
        "courseYaml": revision["course_yaml"], "markdownName": revision["markdown_name"],
        "markdown": revision["markdown"],
        "pictures": [{"name": name, "digest": dig,
                      "contentType": (pictures.get(dig) or {}).get("content_type") or "",
                      "size": int((pictures.get(dig) or {}).get("size") or 0)}
                     for name, dig in sorted((revision.get("pictures") or {}).items())],
    }


async def published_set(store: Any) -> dict[str, Any]:
    """``{"version", "courses"}``: what a chapter fetches (API 1.5)."""
    published = await store.published()
    pictures: dict[str, dict[str, Any]] = {}
    for _, rev in published:
        for dig in (rev.get("pictures") or {}).values():
            if dig not in pictures:
                pic = await store.get_picture(dig)
                if pic:
                    pictures[dig] = pic
    return {"version": set_version(published),
            "courses": [course_payload(c, r, pictures) for c, r in published]}


async def published_version(store: Any) -> dict[str, Any]:
    """``{"version", "count"}``: what a chapter's check-in asks for (D9)."""
    published = await store.published()
    return {"version": set_version(published), "count": len(published)}


async def published_picture(store: Any, digest: str) -> dict[str, Any]:
    """A picture a live revision shows, as a data address. Raises
    LookupError for any other: a draft's picture never leaves the central system."""
    wanted = (digest or "").strip().lower()
    for _, rev in await store.published():
        if wanted in (rev.get("pictures") or {}).values():
            pic = await store.get_picture(wanted)
            if pic:
                data = base64.b64encode(bytes(pic["data"])).decode("ascii")
                return {"digest": wanted, "contentType": pic["content_type"],
                        "size": int(pic["size"]), "data": f"data:{pic['content_type']};base64,{data}"}
    raise LookupError(NOT_FOUND)


# --- a course as files (the import, and the write-back's round trip) ------------------------


def files_of(revision: dict[str, Any], pictures: dict[str, bytes]) -> dict[str, bytes]:
    """A revision as the files of its course folder, by path inside the folder:
    ``course.yaml``, the Markdown, and ``pictures/<name>``. ``pictures`` maps
    a digest to its bytes."""
    out = {"course.yaml": revision["course_yaml"].encode("utf-8"),
           revision["markdown_name"]: revision["markdown"].encode("utf-8")}
    for name, dig in (revision.get("pictures") or {}).items():
        if dig in pictures:
            out["pictures/" + name] = pictures[dig]
    return out


def read_folder(folder: Path) -> dict[str, Any]:
    """One repository course folder as the central system stores it. Raises
    ValueError with the words saying why it is left out."""
    course = catalog.load_course(folder)
    if course is None:
        raise ValueError("the applications leave it out too: its course.yaml or Markdown is not "
                         "a valid course (the application log names the reason)")
    if course.id in TEST_COURSES:
        raise ValueError("a test course, kept in the repository only")
    markdown = course.markdown.read_text(encoding="utf-8")
    doc = render.parse(markdown)
    problems = render.picture_problems(doc)
    if problems:
        raise ValueError(" ".join(problems))
    pictures: dict[str, bytes] = {}
    for name in render.pictures(doc):
        path = folder / "pictures" / name
        if not path.is_file():
            raise ValueError(f"its picture pictures/{name} is not in the folder")
        data = path.read_bytes()
        try:
            picture_type(data)
        except ValueError as exc:
            raise ValueError(f"its picture pictures/{name}: {exc}") from None
        pictures[name] = data
    return {"id": course.id, "folder": folder.name, "revision": course.revision,
            "course_yaml": (folder / "course.yaml").read_text(encoding="utf-8"),
            "markdown_name": course.markdown.name, "markdown": markdown,
            "change": course.changes.get(course.revision, ""), "pictures": pictures}


async def import_courses(store: Any, root: Path = catalog.TRAINING_DIR, apply: bool = False,
                         actor: str = "", now: Optional[datetime] = None) -> list[dict[str, Any]]:
    """Copy the repository's courses in once (CE2): each becomes a course
    whose live revision is its repository text, kind ``import``. A course the
    central system already holds is left as it is, so a second run changes
    nothing. Without ``apply`` nothing is written. One line per folder:
    ``{"folder", "id", "revision", "pictures", "result", "reason"}``, where
    ``result`` is ``imported``, ``would import``, ``held`` or ``left out``."""
    out: list[dict[str, Any]] = []
    for meta in sorted(root.glob("*/course.yaml")):
        folder = meta.parent
        line: dict[str, Any] = {"folder": folder.name, "id": "", "revision": "", "pictures": 0,
                                "result": "left out", "reason": ""}
        out.append(line)
        try:
            course = read_folder(folder)
        except ValueError as exc:
            line["reason"] = str(exc)
            continue
        line.update(id=course["id"], revision=course["revision"], pictures=len(course["pictures"]))
        if await store.get_course(course["id"]):
            line.update(result="held", reason="the central system already holds this course")
            continue
        if not apply:
            line["result"] = "would import"
            continue
        names = {}
        for name, data in course["pictures"].items():
            dig = digest_of(data)
            await store.put_picture(dig, picture_type(data), data, now=now)
            names[name] = dig
        await store.create_course(course["id"], course["folder"], created_by=actor, now=now)
        rev = await store.add_revision({
            "course_id": course["id"], "revision": course["revision"], "kind": "import",
            "course_yaml": course["course_yaml"], "markdown_name": course["markdown_name"],
            "markdown": course["markdown"], "pictures": names, "change": course["change"],
            "created_by": actor}, now=now)
        await store.publish(course["id"], rev["id"], by=actor, now=now)
        line["result"] = "imported"
    return out
