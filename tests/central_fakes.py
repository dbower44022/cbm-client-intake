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
    def __init__(self, connection: str = "central") -> None:
        self.connection = connection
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
                                "destination": "central", **copy.deepcopy(row)}

    async def get(self, report_id):
        r = self.rows.get(report_id)
        return copy.deepcopy(r) if r else None

    async def claim_due(self, now, lease_until, limit=20, report_id="", every=False, destination="central"):
        out = []
        for r in sorted(self.rows.values(), key=lambda r: r["created_at"]):
            if r["status"] != "waiting" or r["destination"] != destination or (report_id and r["id"] != report_id):
                continue
            if not every and r["next_attempt_at"] > now:
                continue
            r["next_attempt_at"] = lease_until
            out.append(copy.deepcopy(r))
        return out[:limit]

    async def update(self, report_id, **values):
        assert "destination" not in values
        self.rows[report_id].update(copy.deepcopy(values))

    async def waiting_for(self, user_id):
        return [copy.deepcopy(r) for r in sorted(self.rows.values(), key=lambda r: r["created_at"])
                if r["user_id"] == user_id and r["status"] in ("waiting", "refused")]

    async def stuck(self, before):
        return [copy.deepcopy(r) for r in sorted(self.rows.values(), key=lambda r: r["created_at"])
                if r["status"] in ("waiting", "refused") and r["created_at"] < before
                and r["alerted_at"] is None]

    async def waiting(self, destination=""):
        return sum(1 for r in self.rows.values()
                   if r["status"] == "waiting" and destination in ("", r["destination"]))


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


class MemoryResourceStore:
    """In-memory twin of ``central.resources.store.ResourceStore``. Its search
    knows whole words only; the database's own is tested in
    ``tests/test_central_resources_store_pg.py``."""

    def __init__(self) -> None:
        from central.resources.store import TABLES

        self.rows: dict[str, dict[str, dict[str, Any]]] = {name: {} for name in TABLES}

    def _new(self, table, values):
        """A row with every column, as the database would fill it."""
        from central.resources.store import TABLES

        t, _ = TABLES[table]
        unknown = set(values) - set(t.c.keys())
        assert not unknown, unknown
        row = {c.name: None if c.server_default is None else c.type.python_type(c.server_default.arg)
               for c in t.c}
        row.update(copy.deepcopy(dict(values)))
        if table != "chapter":
            row["id"] = row["id"] or str(uuid.uuid4())
        for c in t.c:
            assert c.nullable or row[c.name] is not None, c.name
            size = getattr(c.type, "length", None)
            assert size is None or len(row[c.name] or "") <= size, c.name
        self.rows[table][row["chapter_id" if table == "chapter" else "id"]] = row
        return copy.deepcopy(row)

    def _find(self, table, **where):
        from central.resources.store import TABLES

        def fits(row):
            return all(row[k] in v if isinstance(v, (list, tuple, set)) else row[k] == v
                       for k, v in where.items())

        return sorted((r for r in self.rows[table].values() if fits(r)),
                      key=lambda r: r[TABLES[table][1]])

    async def add(self, table, values):
        return self._new(table, values)

    async def get(self, table, row_id):
        r = self.rows[table].get(row_id)
        return copy.deepcopy(r) if r else None

    async def find(self, table, **where):
        return copy.deepcopy(self._find(table, **where))

    async def change(self, table, row_id, values, **expect):
        for r in self._find(table, id=row_id, **expect):
            r.update(copy.deepcopy(values))
            return True
        return False

    async def catalogue(self, chapter_id, *, words="", resource_id=""):
        out = []
        for r in self.rows["resource"].values():
            if resource_id and r["id"] != resource_id:
                continue
            v = self.rows["version"].get(r["current_version_id"]) or {}
            f = next(iter(self._find("file", version_id=v.get("id"), role="main", state="passed")), {})
            stars = [x["stars"] for x in self._find("rating", resource_id=r["id"])]
            category = self.rows["category"].get(r["category_id"]) or {}
            row = {**copy.deepcopy(r), "category_name": category.get("name"),
                   "version_number": v.get("number"), "version_at": v.get("approved_at"),
                   "video_url": v.get("video_url"), "content_type": f.get("content_type"),
                   "size": f.get("size"),
                   "listed": bool(self._find("listing", resource_id=r["id"], chapter_id=chapter_id,
                                             ended_at=None)),
                   "rating_average": sum(stars) / len(stars) if stars else 0.0,
                   "rating_count": len(stars)}
            texts = [(row["title"], 8), (row["category_name"], 4), (row["description"], 2),
                     (row["summary"], 1)]
            found = [[weight for text, weight in texts if w in (text or "").lower().split()]
                     for w in words.lower().split()]
            if all(found):
                out.append((-sum(max(x) for x in found), -row["rating_average"] if words else 0,
                            row["title"].lower(), row["id"], row))
        return [x[-1] for x in sorted(out, key=lambda x: x[:-1])]

    def _ready(self, version_id):
        from central.resources.store import NOT_READY, Conflict, ready

        version = self.rows["version"][version_id]
        if not ready(version, [(f["role"], f["state"]) for f in self._find("file", version_id=version_id)
                               if f["state"] != "replaced"]):
            raise Conflict(NOT_READY)
        return version

    def _not_waiting(self, resource_id):
        from central.resources.store import WAITING, Conflict

        if self._find("submission", resource_id=resource_id, status="waiting"):
            raise Conflict(WAITING)

    async def add_file(self, values):
        from central.resources.store import APPROVED, Conflict

        self._not_waiting(values["resource_id"])
        if self.rows["version"][values["version_id"]]["number"] is not None:
            raise Conflict(APPROVED)
        for f in self._find("file", version_id=values["version_id"], role=values["role"]):
            f.update(state="replaced", lease_until=None)
        return self._new("file", values)

    async def remove_file(self, resource_id, version_id, file_id):
        from central.resources.store import APPROVED, Conflict

        self._not_waiting(resource_id)
        if self.rows["version"][version_id]["number"] is not None:
            raise Conflict(APPROVED)
        for f in self._find("file", id=file_id, version_id=version_id):
            if f["state"] != "replaced":
                f.update(state="replaced", lease_until=None)
                return True
        return False

    async def claim_files(self, now, lease_until, limit=5):
        due = [f for f in self._find("file", state="waiting")
               if f["lease_until"] is None or f["lease_until"] < now][:limit]
        for f in due:
            f["lease_until"] = lease_until
        return copy.deepcopy(due)

    async def leftover_files(self, before, limit=50):
        return copy.deepcopy([f for f in self._find("file") if (
            f["state"] != "waiting" and f["incoming_key"] and f["created_at"] < before
            or f["state"] in ("refused", "replaced") and (f["held_key"] or f["storage_key"]))][:limit])

    def _make_current(self, resource_id, version_id, who, when):
        from central.resources.store import by

        version = self._ready(version_id)
        if version["resource_id"] != resource_id:
            raise LookupError(version_id)
        if version["number"] is None:
            last = max((v["number"] or 0 for v in self._find("version", resource_id=resource_id)))
            version.update(number=last + 1, approved_at=when, **by("approved", who, chapter=True))
        self.rows["resource"][resource_id].update(current_version_id=version_id, status="published",
                                                  summary=version["summary"], updated_at=when)

    async def publish(self, resource_id, version_id, who, now=None):
        from central.resources.store import APPROVED, RETIRED, Conflict

        if self.rows["resource"][resource_id]["status"] == "retired":
            raise Conflict(RETIRED)
        self._not_waiting(resource_id)
        if self.rows["version"][version_id]["number"] is not None:
            raise Conflict(APPROVED)
        self._make_current(resource_id, version_id, who, now or _now())

    async def submit(self, values):
        from central.resources.store import RETIRED, Conflict

        if self.rows["resource"][values["resource_id"]]["status"] == "retired":
            raise Conflict(RETIRED)
        self._not_waiting(values["resource_id"])
        self._ready(values["version_id"])
        return self._new("submission", values)

    async def decide(self, submission_id, status, who, note="", now=None):
        from central.resources.store import CENTRAL, DECIDED, OWN_CHAPTER, Conflict, by

        when = now or _now()
        s = self.rows["submission"].get(submission_id)
        if s is None:
            raise LookupError(submission_id)
        if who.get("chapter_id") == s["chapter_id"]:
            raise Conflict(OWN_CHAPTER)
        if s["status"] != "waiting":
            raise Conflict(DECIDED)
        if status == "approved":
            self._make_current(s["resource_id"], s["version_id"], who, when)
            self.rows["resource"][s["resource_id"]]["owner"] = CENTRAL
        s.update(status=status, decided_at=when, decision_note=note, **by("decided", who, chapter=True))
        return copy.deepcopy(s)

    async def set_listed(self, chapter_id, resource_id, listed, who, now=None):
        from central.resources.store import by

        when = now or _now()
        current = self._find("listing", chapter_id=chapter_id, resource_id=resource_id, ended_at=None)
        if bool(current) is listed:
            return False
        if listed:
            self._new("listing", {"chapter_id": chapter_id, "resource_id": resource_id,
                                  "listed_at": when, **by("listed", who)})
        else:
            current[0].update(ended_at=when, **by("ended", who))
        return True

    async def rate(self, resource_id, person, stars, now=None):
        when = now or _now()
        whose = {k: person[k] for k in ("chapter_id", "person_kind", "person_id")}
        for r in self._find("rating", resource_id=resource_id, **whose):
            r.update(stars=stars, updated_at=when)
            return
        self._new("rating", {"resource_id": resource_id, "stars": stars, "created_at": when, **person})

    async def add_link(self, values):
        for old in self._find("link", chapter_id=values["chapter_id"], status="active",
                              engagement_id=values["engagement_id"], contact_id=values["contact_id"]):
            old.update(status="off", off_reason="replaced", off_at=values["sent_at"],
                       off_by_user_id=values.get("sent_by_user_id", ""),
                       off_by_name=values.get("sent_by_name", ""))
        return self._new("link", values)

    async def accesses(self, chapter_id, *, engagement_id="", user_id="", limit=1000):
        whose = ({"person_kind": "client", "engagement_id": engagement_id} if engagement_id
                 else {"person_kind": "member", "person_id": user_id})
        rows = self._find("access", chapter_id=chapter_id, **whose)[::-1][:limit]
        return [{**copy.deepcopy(a), "title": (self.rows["resource"].get(a["resource_id"]) or {}).get("title"),
                 "version_number": (self.rows["version"].get(a["version_id"]) or {}).get("number")}
                for a in rows]

    async def forget_person(self, chapter_id, person_kind, person_id):
        if not person_id:
            return 0
        whose = {"chapter_id": chapter_id, "person_kind": person_kind, "person_id": person_id}
        theirs = self._find("access", **whose)
        for table in ("rating", "flag"):
            for r in self._find(table, **whose):
                r.update(person_id=f"removed:{r['id']}" if table == "rating" else "", engagement_id="")
        for a in theirs:
            a.update(person_id="", engagement_id="", link_id="")
        return len(theirs)

    async def spent(self, chapter_id, since):
        return float(sum(u["cost"] for u in self._find("ai_use", chapter_id=chapter_id)
                         if u["at"] >= since))

    async def questions(self, chapter_id, engagement_id, since):
        return len([u for u in self._find("ai_use", chapter_id=chapter_id, engagement_id=engagement_id,
                                          person_kind="client", kind="question") if u["at"] >= since])

    async def set_chapter(self, chapter_id, values):
        if chapter_id in self.rows["chapter"]:
            self.rows["chapter"][chapter_id].update(values)
        else:
            self._new("chapter", {"chapter_id": chapter_id, **values})
