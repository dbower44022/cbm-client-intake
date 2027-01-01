"""The routes of a draft and its review, written once for the two places that
have them (prds/179-review-email-templates-plan.md): a chapter's own template
editor (``comms/template_editor_router.py``) and the central system's *Email
templates* tab (``central/templates/editor_router.py``, task 4).

They hold no rule: ``comms/template_review.py`` decides everything. What
differs between the two places is the :class:`Desk` each of them gives: who is
signed in, where the templates and the drafts are kept, how a refusal by the
system of record is worded, and where an action is recorded. Every route
settles first, through :meth:`Desk.seat`, whether the person may be there, so
the address of a picture or a file is worth nothing to anyone else.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator, Optional
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from core.espo import EspoError

from . import template_review as review
from .template_editor import EditorError

log = logging.getLogger("cbm_intake.comms.template_review")


@dataclass
class Seat:
    """One request: the signed-in person and what they work with."""
    user: dict[str, Any]
    client: Any                  # the templates in use (a CRM client, or what answers like one)
    store: Any                   # the drafts
    talk: Any                    # the Discussion
    who: review.Person
    rules: Any                   # what the rules read from the settings


class Desk:
    """What a place that reviews templates supplies."""

    async def seat(self, request: Request) -> Seat:
        raise NotImplementedError

    def refused_by_record(self, request: Request, exc: EspoError, message: str) -> HTTPException:
        """A refusal by the system of record, in words."""
        raise NotImplementedError

    async def record(self, seat: Seat, done: review.Done) -> None:
        raise NotImplementedError

    async def page(self, seat: Seat, *, template_id: str = "", draft: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        """One template's page, with its Discussion."""
        out = await review.page(seat.client, seat.store, seat.who, seat.rules, template_id=template_id, draft=draft)
        out["discussion"] = await review.discussion(seat.talk, draft_id=(out["draft"] or {}).get("id") or "",
                                                    template_id=out["id"])
        return out

    async def group(self, seat: Seat) -> list[dict[str, str]]:
        """Everyone who may be asked to review, as ``{"id", "name"}``."""
        raise NotImplementedError

    async def tell(self, seat: Seat, draft: dict[str, Any]) -> list[str]:
        """Email the people the author named (``draft["notify"]``), and what
        to tell the author about it. Never raises."""
        raise NotImplementedError

    async def check_start(self, seat: Seat, body: "DraftIn") -> None:
        """Whether a draft may be started of this template; raises
        ``EditorError`` in words."""

    async def release(self, seat: Seat, draft_id: str, version: int) -> review.Done:
        return await review.release(seat.client, seat.store, seat.who, seat.rules, draft_id, version=version)

    @contextmanager
    def in_words(self, request: Request, message: str) -> Iterator[None]:
        """Every failure of a review route as an answer in words."""
        try:
            yield
        except review.WordingChanged as exc:
            raise HTTPException(status_code=exc.status, detail={
                "message": str(exc), "changed": exc.changed, "draft": exc.draft, "crm": exc.crm})
        except EditorError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc))
        except EspoError as exc:
            raise self.refused_by_record(request, exc, message)
        except (SQLAlchemyError, OSError) as exc:
            log.warning("%s: the drafts' database failed: %s", message, exc)
            raise HTTPException(status_code=503, detail=(
                f"{message}: the application's database did not answer. Try again."))

    async def answer(self, seat: Seat, done: review.Done) -> dict[str, Any]:
        """Record what was done, then the page as it stands now."""
        if done.action:
            await self.record(seat, done)
        draft = done.draft if done.draft["closed_at"] is None else None
        out: dict[str, Any] = {"closed": True}
        if draft or done.draft["template_id"]:
            try:
                out = await self.page(seat, draft=draft, template_id=done.draft["template_id"] or "")
            except (EspoError, SQLAlchemyError, OSError) as exc:
                log.warning("the page could not be read after '%s': %s", done.action, exc)
                raise HTTPException(status_code=502, detail=(
                    "That was done, but the page could not be read again. Reload the page to see it."))
        return {**out, "changed": bool(done.action)}


# --- payloads -----------------------------------------------------------------


class AttachmentIn(BaseModel):
    filename: str = ""
    contentType: str = ""
    dataBase64: str = ""


class PreviewIn(BaseModel):
    contactId: str = ""


class DraftIn(BaseModel):
    """The first save of a draft. ``mark`` is the mark of the wording shown."""
    templateId: str = ""
    mark: str = ""
    fields: dict[str, Any] = {}
    #: The member chose Make a local version of a shared template (RT6).
    local: bool = False


class AtVersion(BaseModel):
    """What every action on a draft names: the version the page showed."""
    version: int


class SendIn(AtVersion):
    """``notify``: the ids of the people to email as well."""
    notify: list[str] = []


class DraftChangesIn(AtVersion):
    changes: dict[str, Any] = {}


class DraftFileIn(AtVersion, AttachmentIn):
    pass


class ApproveIn(AtVersion):
    """``shown``: the open comments the approval pop-up listed."""
    shown: list[str] = []


class CommentIn(AtVersion):
    text: str = ""
    pictureBase64: str = ""
    pictureText: str = ""


class DealtIn(BaseModel):
    dealt: bool


class ReturnIn(AtVersion):
    comment: str = ""


class AcceptIn(AtVersion):
    mark: str = ""


def _bytes(data: bytes, kind: str, name: str = "") -> Response:
    """A member's file, served as what its own bytes say it is (``kind``), or
    as a download no browser interprets."""
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    if name:
        headers["Content-Disposition"] = f"{'inline' if kind else 'attachment'}; filename*=UTF-8''{quote(name, safe='')}"
    return Response(data, media_type=kind or "application/octet-stream", headers=headers)


# --- the routes ---------------------------------------------------------------


def add_routes(router: APIRouter, desk: Desk) -> None:
    """Put ``/drafts`` and ``/comments`` on ``router``, answered by ``desk``."""

    # --- drafts and their review (task 1) ---

    @router.get("/drafts/{draft_id}")
    async def read_draft(draft_id: str, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be opened"):
            return await desk.page(s, draft=await review.load(s.store, draft_id))

    @router.post("/drafts")
    async def start_draft(body: DraftIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be saved"):
            await desk.check_start(s, body)
            done = await review.start(s.client, s.store, s.who, s.rules, template_id=body.templateId,
                                      shown_mark=body.mark, fields=body.fields)
        return await desk.answer(s, done)

    @router.put("/drafts/{draft_id}")
    async def save_draft(draft_id: str, body: DraftChangesIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be saved"):
            done = await review.save(s.client, s.store, s.who, s.rules, draft_id, version=body.version,
                                     changes=body.changes)
        return await desk.answer(s, done)

    @router.post("/drafts/{draft_id}/attachments")
    async def add_draft_file(draft_id: str, body: DraftFileIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The file could not be attached"):
            done = await review.add_file(s.client, s.store, s.who, draft_id, version=body.version,
                                         filename=body.filename, content_type=body.contentType,
                                         data_base64=body.dataBase64)
        return await desk.answer(s, done)

    @router.delete("/drafts/{draft_id}/attachments/{attachment_id}")
    async def remove_draft_file(draft_id: str, attachment_id: str, request: Request, version: int = Query()) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The attachment could not be removed"):
            done = await review.remove_file(s.store, s.who, draft_id, attachment_id, version=version)
        return await desk.answer(s, done)

    @router.get("/drafts/{draft_id}/people")
    async def people_to_name(draft_id: str, request: Request) -> dict:
        """Whom the author may name to be emailed as well (RT7)."""
        s = await desk.seat(request)
        with desk.in_words(request, "The people who can review could not be listed"):
            return {"people": review.may_be_named(await review.load(s.store, draft_id), await desk.group(s))}

    @router.post("/drafts/{draft_id}/send")
    async def send_draft(draft_id: str, body: SendIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be sent for review"):
            done = await review.send(s.store, s.who, s.rules, draft_id, version=body.version, notify=body.notify,
                                     group=await desk.group(s) if body.notify else ())
        told = await desk.tell(s, done.draft) if done.draft["notify"] else []
        return {**await desk.answer(s, done), "told": told}

    @router.post("/drafts/{draft_id}/take-back")
    async def take_back_draft(draft_id: str, body: AtVersion, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be taken back"):
            done = await review.take_back(s.store, s.who, s.rules, draft_id, version=body.version)
        return await desk.answer(s, done)

    @router.post("/drafts/{draft_id}/approve")
    async def approve_draft(draft_id: str, body: ApproveIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be approved"):
            done = await review.approve(s.store, s.talk, s.who, s.rules, draft_id, version=body.version,
                                        shown=body.shown)
        return await desk.answer(s, done)

    @router.post("/drafts/{draft_id}/return")
    async def return_draft(draft_id: str, body: ReturnIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be returned"):
            done = await review.give_back(s.store, s.who, s.rules, draft_id, version=body.version, comment=body.comment)
        return await desk.answer(s, done)

    @router.post("/drafts/{draft_id}/release")
    async def release_draft(draft_id: str, body: AtVersion, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The template could not be released"):
            done = await desk.release(s, draft_id, body.version)
        return await desk.answer(s, done)

    @router.post("/drafts/{draft_id}/accept-crm")
    async def accept_crm_wording(draft_id: str, body: AcceptIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be carried on"):
            done = await review.accept_crm(s.client, s.store, s.who, s.rules, draft_id, version=body.version,
                                           shown_mark=body.mark)
        return await desk.answer(s, done)

    @router.delete("/drafts/{draft_id}")
    async def discard_draft(draft_id: str, request: Request, version: int = Query()) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The draft could not be discarded"):
            done = await review.discard(s.store, s.talk, s.who, s.rules, draft_id, version=version)
        return await desk.answer(s, done)

    @router.post("/drafts/{draft_id}/preview")
    async def preview_draft(draft_id: str, body: PreviewIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The preview could not be made"):
            return await review.preview(s.client, s.store, s.who, draft_id, contact_id=body.contactId)

    # --- the Discussion beside a draft (task 2) ---

    @router.get("/drafts/{draft_id}/comments")
    async def list_comments(draft_id: str, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The Discussion could not be read"):
            draft = await review.load(s.store, draft_id)
            return await review.discussion(s.talk, draft_id=draft_id, template_id=draft["template_id"] or "")

    @router.post("/drafts/{draft_id}/comments")
    async def add_comment(draft_id: str, body: CommentIn, request: Request) -> dict:
        s = await desk.seat(request)
        with desk.in_words(request, "The comment could not be posted"):
            done = await review.comment(s.store, s.talk, s.who, draft_id, version=body.version, text=body.text,
                                        picture_base64=body.pictureBase64, picture_text=body.pictureText)
        await desk.record(s, done)
        with desk.in_words(request, "The comment was posted, but the Discussion could not be read again"):
            return await review.discussion(s.talk, draft_id=draft_id, template_id=done.draft["template_id"] or "")

    @router.post("/comments/{comment_id}/dealt")
    async def deal_with_comment(comment_id: str, body: DealtIn, request: Request) -> dict:
        """The Discussion as it stands on the draft the page has open: a comment
        of an earlier review answers with the present draft's own."""
        s = await desk.seat(request)
        with desk.in_words(request, "The comment could not be marked"):
            done = await review.deal(s.store, s.talk, s.who, comment_id, dealt=body.dealt)
        if done.action:
            await desk.record(s, done)
        with desk.in_words(request, "The comment was marked, but the Discussion could not be read again"):
            template_id = done.draft["template_id"] or ""
            draft = await s.store.open_for(template_id) if done.draft["closed_at"] is not None and template_id else done.draft
            return await review.discussion(s.talk, draft_id=(draft or {}).get("id") or "", template_id=template_id)

    @router.get("/comments/{comment_id}/picture")
    async def comment_picture(comment_id: str, request: Request) -> Response:
        s = await desk.seat(request)
        with desk.in_words(request, "The picture could not be opened"):
            kind, data = await review.picture(s.talk, comment_id)
        return _bytes(data, kind)

    @router.get("/drafts/{draft_id}/attachments/{attachment_id}")
    async def open_draft_file(draft_id: str, attachment_id: str, request: Request) -> Response:
        s = await desk.seat(request)
        with desk.in_words(request, "The file could not be opened"):
            name, kind, data = await review.open_file(s.client, s.store, draft_id, attachment_id)
        return _bytes(data, kind, name)
