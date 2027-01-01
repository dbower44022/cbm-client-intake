"""The shared email templates as the template editor's rules read and write
them (prds/179-review-email-templates-plan.md, task 4).

``comms/template_review.py`` and ``comms/template_editor.py`` work through a
client of the system of record: they list ``EmailTemplate``, read one, create
it, update it. The central system has no CRM, so :class:`Library` answers those
same calls from ``store.LibraryStore``. That is what lets the one set of rules
serve both places, with nothing copied.

It answers only what those two modules ask. A failure reads as the CRM's own
words do (``core.espo.is_not_found``).
"""

from __future__ import annotations

import base64
import hashlib
from datetime import timezone
from typing import Any, Optional

from campaigns.outreach import TEMPLATE_CATEGORY as MARKETING
from comms.template_drafts import now
from comms.template_editor import CATEGORY_ENTITY, ENTITY
from comms.templates import CONTEXT_BY_PARENT
from core.espo import EspoError

#: The categories a shared template may have: the ones an email window narrows
#: its list by. A chapter keeps others of its own in its CRM.
CATEGORIES = tuple(sorted({*CONTEXT_BY_PARENT.values(), MARKETING}))


def _fits(rec: dict[str, Any], w: dict[str, Any]) -> bool:
    kind, have = w["type"], str(rec.get(w.get("attribute", "")) or "")
    if kind == "or":
        return any(_fits(rec, x) for x in w["value"])
    if kind == "equals":
        return have == w["value"]
    if kind == "contains":
        return str(w["value"]).casefold() in have.casefold()
    if kind == "in":
        return have in w["value"]
    if kind == "isNull":
        return not have
    raise ValueError(f"The shared templates know no condition of the type {kind}.")


class Library:
    """The released shared templates, acting for ``who`` (their name)."""

    def __init__(self, store: Any, who: str) -> None:
        self.store, self.who = store, who

    @staticmethod
    def _record(row: dict[str, Any]) -> dict[str, Any]:
        files = row["attachments"] or []
        return {"id": row["id"], "name": row["name"], "subject": row["subject"], "body": row["body"], "isHtml": True,
                "categoryId": row["category"], "categoryName": row["category"],
                "attachmentsIds": [f["id"] for f in files], "attachmentsNames": {f["id"]: f["name"] for f in files},
                "modifiedAt": row["released_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "modifiedByName": row["released_by_name"], "createdByName": row["created_by_name"]}

    async def metadata(self, key: str) -> dict[str, Any]:
        return {"category": {}, "attachments": {}}

    async def list(self, entity: str, *, where: Any = None, select: Any = None, max_size: int = 50, offset: int = 0,
                   order_by: Any = None, order: Any = None) -> dict[str, Any]:
        if entity == CATEGORY_ENTITY:
            return {"total": len(CATEGORIES), "list": [{"id": c, "name": c} for c in CATEGORIES]}
        if entity != ENTITY:
            return {"total": 0, "list": []}
        rows = [self._record(r) for r in await self.store.every() if not r["retired_at"]]
        rows = [r for r in rows if all(_fits(r, w) for w in where or [])]
        rows.sort(key=lambda r: str(r.get(order_by or "name") or "").casefold(), reverse=order == "desc")
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def get(self, entity: str, template_id: str, select: Any = None) -> dict[str, Any]:
        row = await self.store.get(template_id) if entity == ENTITY else None
        if row is None or row["retired_at"]:
            raise EspoError(f"get {entity}/{template_id} failed: HTTP 404 Not Found")
        return self._record(row)

    async def _values(self, payload: dict[str, Any]) -> dict[str, Any]:
        out = {k: payload[k] for k in ("name", "subject", "body") if k in payload}
        if "categoryId" in payload:
            out["category"] = payload["categoryId"] or ""
        if "attachmentsIds" in payload:
            about = await self.store.about_files(payload["attachmentsIds"])
            out["attachments"] = [{"id": i, "name": f["name"], "contentType": f["content_type"], "size": f["size"],
                                   "digest": f["digest"]} for i in payload["attachmentsIds"] if (f := about.get(i))]
        return {**out, "released_at": now(), "released_by_name": self.who}

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        values = {"subject": "", "body": "", "category": "", "attachments": [], **await self._values(payload)}
        return {"id": await self.store.insert({**values, "created_at": now(), "created_by_name": self.who})}

    async def update(self, entity: str, template_id: str, payload: dict[str, Any]) -> None:
        if not await self.store.update(template_id, await self._values(payload)):
            raise EspoError(f"update {entity}/{template_id} failed: HTTP 404 Not Found")

    async def delete(self, entity: str, template_id: str) -> None:
        """Retired: the row stays, and no chapter loses the template."""
        if not await self.store.retire(template_id, self.who):
            raise EspoError(f"delete {entity}/{template_id} failed: HTTP 404 Not Found")

    async def upload_attachment(self, *, filename: str, content_type: str, data_base64: str,
                                related_type: Optional[str] = None, field: Optional[str] = None) -> str:
        data = base64.b64decode(data_base64)
        return await self.store.add_file(name=filename, content_type=content_type,
                                         digest=hashlib.sha256(data).hexdigest(), data=data)

    async def download_attachment(self, attachment_id: str) -> tuple[bytes, str]:
        f = await self.store.file(attachment_id)
        if f is None:
            raise EspoError(f"get Attachment/{attachment_id} failed: HTTP 404 Not Found")
        return bytes(f["data"]), f["content_type"]
