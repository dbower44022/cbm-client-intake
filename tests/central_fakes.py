"""In-memory twins of ``central.store.ChapterStore`` and
``reporting.store.LinkStore`` for tests."""

from __future__ import annotations

import copy
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

_HASHES = ("token_hash", "enroll_code_hash", "used_code_hash", "revoked_token_hash")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _blank() -> dict[str, Any]:
    return {"abbreviation": "", "short_name": "", "status": "enrolling", "app_url": "", "crm_url": "",
            "support_contacts": [], "updated_at": None, "enroll_code_hash": None,
            "enroll_expires_at": None, "enroll_issued_at": None, "enroll_issued_by": "",
            "used_code_hash": None, "token_hash": None, "enrolled_at": None,
            "revoked_token_hash": None, "revoked_at": None, "revoked_by": "", "last_version": "",
            "last_release_tag": "", "last_api_version": "", "last_heard_at": None}


class MemoryChapterStore:
    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}

    async def create(self, values, created_by="", now=None):
        cid = str(uuid.uuid4())
        self.rows[cid] = {**_blank(), "id": cid, "created_at": now or _now(),
                          "created_by": created_by, **copy.deepcopy(values)}
        return copy.deepcopy(self.rows[cid])

    async def get(self, chapter_id):
        r = self.rows.get(chapter_id)
        return copy.deepcopy(r) if r else None

    async def list(self):
        return [copy.deepcopy(r) for r in sorted(self.rows.values(), key=lambda r: r["name"])]

    async def find(self, column, value):
        assert column in _HASHES
        for r in self.rows.values():
            if value and r[column] == value:
                return copy.deepcopy(r)
        return None

    async def update(self, chapter_id, values):
        self.rows[chapter_id].update(copy.deepcopy(values))

    async def enroll(self, chapter_id, code_hash, token_hash, now=None):
        r = self.rows[chapter_id]
        if r["enroll_code_hash"] != code_hash:
            return False
        r.update(token_hash=token_hash, enrolled_at=now or _now(), status="active",
                 used_code_hash=code_hash, enroll_code_hash=None, enroll_expires_at=None,
                 revoked_token_hash=None, updated_at=now or _now())
        return True

    async def heard(self, chapter_id, version, release_tag, api_version, now=None):
        self.rows[chapter_id].update(last_version=version[:32], last_release_tag=release_tag[:64],
                                     last_api_version=api_version[:16], last_heard_at=now or _now())

    async def name_taken(self, name, abbreviation, but=""):
        for r in self.rows.values():
            if r["id"] == but:
                continue
            if r["name"].lower() == name.lower():
                return "name"
            if abbreviation and r["abbreviation"].lower() == abbreviation.lower():
                return "abbreviation"
        return None


class MemoryLinkStore:
    def __init__(self) -> None:
        self.row: Optional[dict[str, Any]] = None

    async def get(self):
        return copy.deepcopy(self.row) if self.row else None

    async def save(self, **values):
        from reporting.store import COLUMNS

        assert set(values) <= set(COLUMNS), set(values) - set(COLUMNS)
        if self.row is None:
            self.row = {c: None for c in COLUMNS}
            self.row.update(central_url="", token="", chapter_name="", chapter_status="",
                            central_api_version="", result="", message="")
        self.row.update(copy.deepcopy(values))


class MemorySettingsStore:
    """Enough of core.settings_store.SettingsStore for the code to be cleared."""

    def __init__(self, values: Optional[dict[str, str]] = None) -> None:
        self.values = dict(values or {})
        self.cleared: list[tuple[str, str]] = []

    async def clear(self, key, *, actor="", reason=""):
        if key not in self.values:
            return False
        del self.values[key]
        self.cleared.append((key, actor))
        return True

    async def load(self):
        return {}


class MemoryPeopleStore:
    """In-memory twin of ``central.store.PeopleStore``."""

    def __init__(self) -> None:
        self.people: dict[tuple[str, str], dict[str, Any]] = {}
        self.tickets: dict[str, dict[str, Any]] = {}
        self.history: list[dict[str, Any]] = []
        self.codes: dict[str, dict[str, Any]] = {}

    async def seen(self, chapter_id, user_id, user_name, name, email, now=None):
        when = now or _now()
        key = (chapter_id, user_id)
        row = self.people.get(key)
        if row is None:
            row = self.people[key] = {"chapter_id": chapter_id, "user_id": user_id, "roles": [],
                                      "first_seen_at": when, "roles_changed_at": None,
                                      "roles_changed_by": ""}
        row.update(user_name=user_name, name=name, email=email, last_seen_at=when)
        return copy.deepcopy(row)

    async def get(self, chapter_id, user_id):
        row = self.people.get((chapter_id, user_id))
        return copy.deepcopy(row) if row else None

    async def list(self):
        return [copy.deepcopy(r) for r in sorted(self.people.values(), key=lambda r: r["name"])]

    async def set_roles(self, chapter_id, user_id, roles, by, now=None):
        self.people[(chapter_id, user_id)].update(roles=list(roles), roles_changed_by=by,
                                                  roles_changed_at=now or _now())

    async def add_ticket(self, values):
        self.tickets[values["ticket_hash"]] = {"used_at": None, **copy.deepcopy(values)}

    async def take_ticket(self, ticket_hash, now=None):
        row = self.tickets.get(ticket_hash)
        if not row:
            return None, False
        if row["used_at"] is not None:
            return copy.deepcopy(row), False
        row["used_at"] = now or _now()
        return copy.deepcopy(row), True

    # phase 6

    async def add_history(self, values):
        row = {"id": str(len(self.history) + 1), "at": _now(), **copy.deepcopy(values)}
        self.history.append(row)

    async def list_history(self, limit=1000):
        rows = sorted(self.history, key=lambda r: r["at"], reverse=True)
        return [copy.deepcopy(r) for r in rows[:limit]]

    async def add_admin_code(self, values):
        for k in [k for k, v in self.codes.items() if v["used_at"] is None]:
            del self.codes[k]
        self.codes[values["code_hash"]] = {"used_at": None, "used_by": "", **copy.deepcopy(values)}

    async def live_admin_code(self, now=None):
        when = now or _now()
        return any(v["used_at"] is None and v["expires_at"] > when
                   for v in self.codes.values())

    async def take_admin_code(self, code_hash, by, now=None):
        row = self.codes.get(code_hash)
        if not row:
            return None, False
        if row["used_at"] is not None:
            return copy.deepcopy(row), False
        row.update(used_at=now or _now(), used_by=by)
        return copy.deepcopy(row), True


class MemoryReportStore:
    """In-memory twin of ``central.store.ReportStore``."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.shots: dict[str, tuple[str, bytes]] = {}
        self.events_by: dict[str, list[dict[str, Any]]] = {}
        self.followers: dict[tuple[str, str, str], dict[str, Any]] = {}

    async def add(self, values, screenshot=None):
        for r in self.rows.values():
            if (r["chapter_id"], r["chapter_report_id"]) == (values["chapter_id"], values["chapter_report_id"]):
                return copy.deepcopy(r), False
        row = copy.deepcopy(values)
        row["has_screenshot"] = screenshot is not None
        self.rows[row["id"]] = row
        if screenshot is not None:
            self.shots[row["id"]] = screenshot
        return copy.deepcopy(row), True

    async def get(self, report_id):
        r = self.rows.get(report_id)
        return copy.deepcopy(r) if r else None

    async def list(self, chapter_id="", user_id=""):
        rows = sorted(self.rows.values(), key=lambda r: r["received_at"], reverse=True)
        if chapter_id or user_id:
            rows = [r for r in rows if r["chapter_id"] == chapter_id and r["reporter_user_id"] == user_id]
        return [copy.deepcopy(r) for r in rows]

    async def screenshot(self, report_id):
        return self.shots.get(report_id)

    async def update(self, report_id, values, events, expect_status=None):
        r = self.rows.get(report_id)
        if r is None or (expect_status is not None and r.get("status", "new") != expect_status):
            return False
        r.update(copy.deepcopy(values))
        self.events_by.setdefault(report_id, []).extend(copy.deepcopy(events))
        return True

    async def events(self, report_id):
        return sorted(copy.deepcopy(self.events_by.get(report_id, [])), key=lambda e: e["at"])

    async def drop_screenshot(self, report_id, note):
        self.shots.pop(report_id, None)
        r = self.rows.get(report_id)
        if r is not None:
            r["has_screenshot"] = False
            r.setdefault("context", {})["screenshotNote"] = note

    async def follower(self, report_id, chapter_id, user_id):
        f = self.followers.get((report_id, chapter_id, user_id))
        return copy.deepcopy(f) if f else None

    async def set_follower(self, report_id, chapter_id, user_id, values):
        key = (report_id, chapter_id, user_id)
        if values is None:
            self.followers.pop(key, None)
            return
        row = self.followers.setdefault(key, {"report_id": report_id, "chapter_id": chapter_id,
                                              "user_id": user_id, "supports": False, "supported_at": None})
        row.update(copy.deepcopy(values))

    async def followed_by(self, chapter_id, user_id):
        return [copy.deepcopy(f) for (_, c, u), f in self.followers.items() if (c, u) == (chapter_id, user_id)]

    async def follow_counts(self):
        out: dict[str, dict[str, int]] = {}
        for (rid, _, _), f in self.followers.items():
            n = out.setdefault(rid, {"followers": 0, "supporters": 0})
            n["followers"] += 1
            n["supporters"] += 1 if f.get("supports") else 0
        return out


class MemoryQueue:
    """In-memory twin of ``reporting.store.QueueStore``."""

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}

    async def add(self, row):
        self.rows[row["id"]] = {"delivered_at": None, "central_reference": "", "alerted_at": None,
                                **copy.deepcopy(row)}

    async def get(self, report_id):
        r = self.rows.get(report_id)
        return copy.deepcopy(r) if r else None

    async def claim_due(self, now, lease_until, limit=20, report_id="", every=False):
        out = []
        for r in sorted(self.rows.values(), key=lambda r: r["created_at"]):
            if r["status"] != "waiting" or (report_id and r["id"] != report_id):
                continue
            if not every and r["next_attempt_at"] > now:
                continue
            r["next_attempt_at"] = lease_until
            out.append(copy.deepcopy(r))
        return out[:limit]

    async def update(self, report_id, **values):
        self.rows[report_id].update(copy.deepcopy(values))

    async def waiting_for(self, user_id):
        return [copy.deepcopy(r) for r in sorted(self.rows.values(), key=lambda r: r["created_at"])
                if r["user_id"] == user_id and r["status"] in ("waiting", "refused")]

    async def stuck(self, before):
        return [copy.deepcopy(r) for r in sorted(self.rows.values(), key=lambda r: r["created_at"])
                if r["status"] in ("waiting", "refused") and r["created_at"] < before
                and r["alerted_at"] is None]

    async def waiting(self):
        return sum(1 for r in self.rows.values() if r["status"] == "waiting")


class MemoryDismissals:
    """In-memory twin of ``reporting.store.DismissalStore``."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], Any] = {}
        self.fail = False

    async def keys(self, user_id):
        return {k for (u, k) in self.rows if u == user_id}

    async def add(self, user_id, key, at):
        if self.fail:
            raise RuntimeError("the database is down")
        self.rows.setdefault((user_id, key[:200]), at)


class MemoryCourseStore:
    """In-memory twin of ``central.courses.store.CourseStore``."""

    def __init__(self) -> None:
        self.courses: dict[str, dict[str, Any]] = {}
        self.revisions: dict[str, dict[str, Any]] = {}
        self.drafts: dict[tuple[str, int], dict[str, Any]] = {}
        self.pictures: dict[str, dict[str, Any]] = {}

    async def create_course(self, course_id, folder, created_by="", now=None):
        assert course_id not in self.courses, course_id
        self.courses[course_id] = {
            "id": course_id, "folder": folder, "published_revision_id": None,
            "published_at": None, "published_by": "", "draft_state": "", "draft_version": 0,
            "retired_at": None, "retired_by": "", "created_at": now or _now(),
            "created_by": created_by, "updated_at": None}
        return copy.deepcopy(self.courses[course_id])

    async def get_course(self, course_id):
        r = self.courses.get(course_id)
        return copy.deepcopy(r) if r else None

    async def list_courses(self):
        return [copy.deepcopy(self.courses[k]) for k in sorted(self.courses)]

    async def update_course(self, course_id, values):
        self.courses[course_id].update(copy.deepcopy(values), updated_at=_now())

    async def add_revision(self, values, now=None):
        rid = str(uuid.uuid4())
        assert not [r for r in self.revisions.values()
                    if (r["course_id"], r["revision"]) == (values["course_id"], values["revision"])]
        self.revisions[rid] = {"pictures": {}, "change": "", "created_by": "", "approved_by": "",
                               "draft_version": None, **copy.deepcopy(values), "id": rid,
                               "created_at": now or _now()}
        return copy.deepcopy(self.revisions[rid])

    async def get_revision(self, revision_id):
        r = self.revisions.get(revision_id)
        return copy.deepcopy(r) if r else None

    async def list_revisions(self, course_id):
        return [copy.deepcopy(r) for r in self.revisions.values() if r["course_id"] == course_id]

    async def publish(self, course_id, revision_id, by, now=None):
        self.courses[course_id].update(published_revision_id=revision_id,
                                       published_at=now or _now(), published_by=by)

    async def published(self):
        return [(copy.deepcopy(c), copy.deepcopy(self.revisions[c["published_revision_id"]]))
                for _, c in sorted(self.courses.items())
                if c["published_revision_id"] and c["retired_at"] is None]

    async def save_draft(self, course_id, based_on, values, who, now=None):
        from central.courses.store import TEXT_COLUMNS, Conflict

        course = self.courses.get(course_id)
        if course is None:
            raise LookupError(course_id)
        latest = course["draft_version"]
        if based_on != latest:
            raise Conflict(copy.deepcopy(self.drafts.get((course_id, latest)) or {"version": latest}))
        version = latest + 1
        self.drafts[(course_id, version)] = {
            "course_id": course_id, "version": version, "based_on": based_on,
            "saved_at": now or _now(), "saved_by_chapter_id": who.get("chapterId") or "",
            "saved_by_user_id": who.get("userId") or "", "saved_by_name": who.get("name") or "",
            "pictures": {}, **{k: copy.deepcopy(values[k]) for k in TEXT_COLUMNS if k in values}}
        course.update(draft_version=version, draft_state=course["draft_state"] or "open")
        return copy.deepcopy(self.drafts[(course_id, version)])

    async def get_draft(self, course_id, version):
        r = self.drafts.get((course_id, version))
        return copy.deepcopy(r) if r else None

    async def list_drafts(self, course_id):
        return [copy.deepcopy(self.drafts[k]) for k in sorted(self.drafts) if k[0] == course_id]

    async def put_picture(self, digest, content_type, data, now=None):
        self.pictures.setdefault(digest, {"digest": digest, "content_type": content_type,
                                          "size": len(data), "data": bytes(data),
                                          "created_at": now or _now()})

    async def get_picture(self, digest):
        r = self.pictures.get(digest)
        return copy.deepcopy(r) if r else None

    async def count(self):
        return len(self.courses)
