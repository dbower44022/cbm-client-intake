"""An in-memory twin of ``courses/store.CourseStore`` for the course tests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MemoryCourseStore:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.done: list[dict[str, Any]] = []
        self.dismissed: list[dict[str, Any]] = []
        self.writes: list[dict[str, Any]] = []
        self.help: list[dict[str, Any]] = []

    async def progress(self, user_id: str, course_id: str) -> list[dict[str, Any]]:
        return [dict(r) for r in self.rows if r["user_id"] == user_id and r["course_id"] == course_id]

    async def progress_counts(self, user_id: str) -> dict[str, list[dict[str, Any]]]:
        out: dict[str, list[dict[str, Any]]] = {}
        for r in self.rows:
            if r["user_id"] == user_id:
                out.setdefault(r["course_id"], []).append(dict(r))
        return out

    async def save_item(self, user_id: str, course_id: str, revision: str, item_key: str,
                        answer: Optional[str] = None, now: Optional[datetime] = None) -> dict:
        now = now or _now()
        for r in self.rows:
            if (r["user_id"], r["course_id"], r["item_key"]) == (user_id, course_id, item_key):
                r.update(revision=revision, done_at=now, answer=answer)
                return dict(r)
        row = {"id": str(uuid.uuid4()), "user_id": user_id, "course_id": course_id,
               "revision": revision, "item_key": item_key, "done_at": now, "answer": answer}
        self.rows.append(row)
        return dict(row)

    async def clear_item(self, user_id: str, course_id: str, item_key: str) -> None:
        await self.clear_items(user_id, course_id, [item_key])

    async def clear_items(self, user_id: str, course_id: str, item_keys: list[str]) -> None:
        self.rows = [r for r in self.rows if not (
            r["user_id"] == user_id and r["course_id"] == course_id and r["item_key"] in item_keys)]

    async def complete(self, user_id: str, user_name: str, course_id: str, revision: str,
                       answers: dict, now: Optional[datetime] = None) -> tuple[dict, bool]:
        # The store's attempt rule: the newest attempt not restarted is
        # returned; a restarted one is followed by the next attempt.
        mine = [r for r in self.done
                if (r["user_id"], r["course_id"], r["revision"]) == (user_id, course_id, revision)]
        newest = max(mine, key=lambda r: r.get("attempt", 1)) if mine else None
        if newest is not None and not newest.get("restarted_at"):
            return dict(newest), False
        row = {"id": str(uuid.uuid4()), "user_id": user_id, "user_name": user_name,
               "course_id": course_id, "revision": revision, "completed_at": now or _now(),
               "answers": answers, "restarted_at": None,
               "attempt": newest.get("attempt", 1) + 1 if newest is not None else 1}
        self.done.append(row)
        return dict(row), True

    async def restart(self, user_id: str, course_id: str, completion_id: str,
                      now: Optional[datetime] = None) -> int:
        for r in self.done:
            if (r["id"], r["user_id"], r["course_id"]) == (completion_id, user_id, course_id) \
                    and not r.get("restarted_at"):
                r["restarted_at"] = now or _now()
                self.rows = [x for x in self.rows
                             if not (x["user_id"] == user_id and x["course_id"] == course_id)]
                return 1
        return 0

    async def completions(self, user_id: str) -> list[dict[str, Any]]:
        return sorted((dict(r) for r in self.done if r["user_id"] == user_id),
                      key=lambda r: r["completed_at"], reverse=True)

    async def dismissals(self, user_id: str) -> list[dict[str, Any]]:
        return [dict(r) for r in self.dismissed if r["user_id"] == user_id]

    async def dismiss(self, user_id: str, course_id: str, major: int,
                      now: Optional[datetime] = None) -> dict:
        for r in self.dismissed:
            if (r["user_id"], r["course_id"], r["major"]) == (user_id, course_id, major):
                return dict(r)
        row = {"id": str(uuid.uuid4()), "user_id": user_id, "course_id": course_id,
               "major": major, "dismissed_at": now or _now()}
        self.dismissed.append(row)
        return dict(row)

    async def undismiss(self, user_id: str, course_id: str, major: int) -> int:
        before = len(self.dismissed)
        self.dismissed = [r for r in self.dismissed
                          if (r["user_id"], r["course_id"], r["major"]) != (user_id, course_id, major)]
        return before - len(self.dismissed)

    async def course_records(self, course_id: str) -> dict[str, list[dict[str, Any]]]:
        return {"progress": [dict(r) for r in self.rows if r["course_id"] == course_id],
                "completions": sorted((dict(r) for r in self.done if r["course_id"] == course_id),
                                      key=lambda r: r["completed_at"], reverse=True),
                "dismissals": [dict(r) for r in self.dismissed if r["course_id"] == course_id]}

    async def onboarding_writes(self, user_id: str) -> list[dict[str, Any]]:
        return sorted((dict(r) for r in self.writes if r["user_id"] == user_id),
                      key=lambda r: r["written_at"], reverse=True)

    async def record_onboarding_write(self, user_id: str, mentor_profile_id: str, outcome: str,
                                      now: Optional[datetime] = None) -> dict:
        row = {"id": str(uuid.uuid4()), "user_id": user_id,
               "mentor_profile_id": mentor_profile_id or "", "written_at": now or _now(),
               "outcome": outcome}
        self.writes.append(row)
        return dict(row)

    async def record_help(self, course_id: str, revision: str, step: str, question: str,
                          answer: str, status: str, cost: float,
                          now: Optional[datetime] = None) -> dict:
        row = {"id": str(uuid.uuid4()), "course_id": course_id, "revision": revision,
               "step": step, "question": question, "answer": answer or "", "status": status,
               "cost": float(cost or 0), "asked_at": now or _now()}
        self.help.append(row)
        return dict(row)

    async def help_spent_this_month(self, now: Optional[datetime] = None) -> float:
        now = now or _now()
        first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return float(sum(r["cost"] for r in self.help if r["asked_at"] >= first))

    async def help_for_course(self, course_id: str) -> list[dict[str, Any]]:
        return sorted((dict(r) for r in self.help if r["course_id"] == course_id),
                      key=lambda r: r["asked_at"], reverse=True)


class MemoryCopyStore:
    """In-memory twin of ``courses/store.CourseCopyStore`` (task 4)."""

    def __init__(self) -> None:
        self.state_row: Optional[dict[str, Any]] = None
        self.rows: list[dict[str, Any]] = []
        self.pics: dict[str, dict[str, Any]] = {}

    async def state(self) -> Optional[dict[str, Any]]:
        return dict(self.state_row) if self.state_row else None

    async def save_state(self, **values: Any) -> None:
        base = self.state_row or {"id": "central", "version": "", "count": 0, "offered": False,
                                  "fetched_at": None, "checked_at": None, "result": "",
                                  "message": ""}
        self.state_row = {**base, **values}

    async def copies(self) -> list[dict[str, Any]]:
        return [dict(r, pictures=dict(r["pictures"])) for r in
                sorted(self.rows, key=lambda r: r["folder"])]

    async def picture_digests(self) -> set[str]:
        return set(self.pics)

    async def put_picture(self, digest, content_type, data, now=None) -> None:
        self.pics.setdefault(digest, {"digest": digest, "content_type": content_type,
                                      "size": len(data), "data": bytes(data),
                                      "fetched_at": now or _now()})

    async def pictures(self, digests) -> dict[str, dict[str, Any]]:
        return {d: dict(self.pics[d]) for d in digests if d in self.pics}

    async def replace(self, version, courses, now=None) -> None:
        when = now or _now()
        self.rows = [{"course_id": c["id"], "folder": c["folder"], "revision": c["revision"],
                      "revision_id": c.get("revisionId") or "", "course_yaml": c["courseYaml"],
                      "markdown_name": c["markdownName"], "markdown": c["markdown"],
                      "pictures": dict(c.get("pictures") or {}), "fetched_at": when}
                     for c in courses]
        keep = {d for c in courses for d in (c.get("pictures") or {}).values()}
        self.pics = {d: p for d, p in self.pics.items() if d in keep}
        await self.save_state(version=version, count=len(courses), offered=True, fetched_at=when,
                              checked_at=when, result="ok", message="")
