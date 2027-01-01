"""The email template editor (``prds/email-template-editor-plan.md``, phase 1).

Staff write, change and delete the CRM's email templates (``EmailTemplate``)
in the application, so no one has to sign in to the CRM for it (Doug's rule,
12-08-26). Every call runs as the signed-in member: the CRM's role grants
decide who may see, change and delete what (plan decision 1). Nothing is kept
in the application database, except while ``TEMPLATE_REVIEW`` is on: then
``comms/template_review.py`` keeps drafts there, and its release is the one
write of a wording (prds/179-review-email-templates-plan.md).

What the editor reuses rather than copies (``comms/templates.py``): the body is
cleaned on save by ``sanitize_template_html`` and ``_neutralize_fonts``, the
same pass the email windows apply on use (decision 2); Preview is
``parse_template``, the CRM's own ``prepare`` (decision 5), and reports
``leftoverTokens``.

Read on the Business Mentors Association's CRM, 12-08-26 (EspoCRM 10.1.5):
``EmailTemplate`` has name (required), subject, body (wysiwyg), isHtml,
category (link to ``EmailTemplateCategory``), attachments
(``attachmentMultiple``, link ``attachments``), status (Active / Inactive),
oneOff, description, assignedUser and teams. The Marketing Admin Role grants
``EmailTemplate`` create yes, read all, edit all, delete own, and NO grant on
``EmailTemplateCategory`` — so a member of that team alone cannot read the
category list; :func:`categories` reports that in words instead of failing.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional, Sequence, Union

from core import grid_filters
from core.config import Settings, get_settings

from .templates import _neutralize_fonts, parse_template, sanitize_template_html

log = logging.getLogger("cbm_intake.comms.template_editor")

ENTITY = "EmailTemplate"
CATEGORY_ENTITY = "EmailTemplateCategory"

#: The page size of the list. EspoCRM refuses (403) a list above 200.
PAGE_SIZE = 50
MAX_PAGE = 200

#: The fields the editor offers, when the CRM has them (feature-detected).
EDITABLE = ("name", "subject", "body", "categoryId")
#: The fields recorded old-and-new in the action log (decision 9). The body's
#: change is noted, never stored.
LOGGED = ("name", "subject", "categoryName")

#: The filtered views a door may open (E1 B, decision 12).
SET_EVENTS = "events"

_DOUBLE = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
_IMG = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_IMG_SRC = re.compile(r"""\ssrc\s*=\s*(["']?)([^"'\s>]*)\1""", re.IGNORECASE)


class EditorError(Exception):
    """A refusal to show the member as it stands: the words say why."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


# --- the named templates ------------------------------------------------------


def named_templates(settings: Optional[Settings] = None) -> dict[str, str]:
    """Every template a feature finds by its exact name, with the reason shown
    beside its name (plan decision 3). The ONE list: the names come from the
    code that uses them, never retyped, and the information-request reply's
    name is read from its setting on every call. ``tests/test_template_editor``
    fails if a name the code uses is missing here."""
    settings = settings or get_settings()
    from events.email_templates import NAMES as EVENT_NAMES
    from resources.client_link import TEMPLATE as RESOURCES_LINK

    out: dict[str, str] = {
        RESOURCES_LINK: "Client Management's Send resources link finds this template by its name."}
    for name in EVENT_NAMES:
        out[name] = "Event emails find this template by its name."
    out["MentorAssignmentNotice"] = (
        "Client Administration's mentor assignment email finds this template by its name.")
    reply = (getattr(settings, "ops_reply_template", "") or "").strip()
    if reply:
        out[reply] = ("Submission Admin's reply to an information request finds "
                      "this template by its name (the setting Canned reply template).")
    return out


def protected_reason(name: Any, settings: Optional[Settings] = None) -> str:
    """Why ``name`` may not be renamed or deleted, or ``""``."""
    return named_templates(settings).get(str(name or "").strip(), "")


def set_names(which: str) -> Optional[tuple[str, ...]]:
    """The names a filtered door shows, or ``None`` for every template."""
    if which == SET_EVENTS:
        from events.email_templates import NAMES as EVENT_NAMES

        return tuple(EVENT_NAMES)
    return None


# --- what a save may carry ----------------------------------------------------


def double_brace_problems(*texts: str) -> list[str]:
    """One message per ``{{name}}`` found, with its ``[[name]]`` form: EspoCRM
    10 erases a double-bracketed name at render (proved 12-07-26), so a
    template carrying one sends a blank (decision 4)."""
    seen: dict[str, None] = {}
    for text in texts:
        for m in _DOUBLE.finditer(text or ""):
            seen.setdefault(m.group(1))
    out = []
    for inner in seen:
        shown = "{{" + inner + "}}"
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", inner):
            out.append(f"{shown} — the CRM erases double curly brackets when it fills "
                       f"a template. Write it [[{inner}]].")
        else:
            out.append(f"{shown} — the CRM erases double curly brackets when it fills "
                       "a template. Use square brackets, [[ and ]], instead.")
    return out


def image_problems(body: str) -> list[str]:
    """Images the body may not carry (decision 6): a pasted image (a data:
    address) or one stored in the CRM or the application — recipients cannot
    reach either. A picture on a public https address may stay."""
    out = []
    for tag in _IMG.findall(body or ""):
        m = _IMG_SRC.search(tag)
        src = (m.group(2) if m else "").strip()
        if not src.lower().startswith("https://") or "entrypoint=attachment" in src.lower():
            out.append("An image is in the body. Recipients cannot see an image kept in "
                       "the CRM or pasted in — remove it and attach the file instead.")
            break
    return out


def clean_body(body: str) -> str:
    """The body as it is stored: unsafe markup dropped, then fonts, sizes and
    colours dropped, exactly as the email windows drop them on use."""
    return _neutralize_fonts(sanitize_template_html(body or ""))


# --- the CRM's shape ----------------------------------------------------------


async def shape(client: Any) -> dict[str, bool]:
    """Which optional fields this CRM's ``EmailTemplate`` has. A metadata read
    that fails offers the base fields only."""
    fields: dict[str, Any] = {}
    try:
        got = await client.metadata(f"entityDefs.{ENTITY}.fields")
        fields = got if isinstance(got, dict) else {}
    except Exception as exc:  # noqa: BLE001 — feature detection fails closed
        log.warning("template editor: metadata unreadable: %s", exc)
    return {
        "category": "category" in fields,
        "attachments": "attachments" in fields,
        "assignedUser": "assignedUser" in fields,
    }


# --- reads --------------------------------------------------------------------


def _row(rec: dict[str, Any], settings: Settings) -> dict[str, Any]:
    reason = protected_reason(rec.get("name"), settings)
    return {
        "id": rec.get("id"),
        "name": rec.get("name") or "",
        "subject": rec.get("subject") or "",
        "categoryId": rec.get("categoryId") or "",
        "categoryName": rec.get("categoryName") or "",
        "modifiedAt": rec.get("modifiedAt") or "",
        "modifiedByName": rec.get("modifiedByName") or "",
        "createdByName": rec.get("createdByName") or "",
        "protected": bool(reason),
        "protectedReason": reason,
    }


async def list_page(
    client: Any,
    *,
    q: str = "",
    category_id: Union[str, Sequence[str]] = "",
    which: str = "",
    offset: int = 0,
    limit: int = PAGE_SIZE,
    order_by: str = "name",
    order: str = "asc",
    settings: Optional[Settings] = None,
    ids: Optional[Sequence[str]] = None,
) -> dict[str, Any]:
    """One batch of the templates the member may see; ``offset`` and
    ``limit`` let the grid load further rows as the member scrolls (UI-22).
    ``category_id`` is one category or several (#139, ruling FM2): the
    templates in any of them, "Not set" among them. ``ids`` keeps the list to
    those templates (``comms/template_review.py``, a draft's state)."""
    settings = settings or get_settings()
    has = await shape(client)
    where: list[dict[str, Any]] = []
    if q.strip():
        # The search reads the two text columns the grid shows (UI-31).
        where.append({"type": "or", "value": [
            {"type": "contains", "attribute": "name", "value": q.strip()},
            {"type": "contains", "attribute": "subject", "value": q.strip()}]})
    # "Not set" (#137, ruling FC4) is the templates with no category; beside
    # other categories it joins them as "or".
    categories, blank = grid_filters.split([category_id] if isinstance(category_id, str) else category_id or ())
    categories = list(dict.fromkeys(str(c) for c in categories))
    narrowed = bool(categories or blank)
    if narrowed and has["category"]:
        chosen = None
        if len(categories) == 1:
            chosen = {"type": "equals", "attribute": "categoryId", "value": categories[0]}
        elif categories:
            chosen = {"type": "in", "attribute": "categoryId", "value": categories}
        where.append(grid_filters.either(chosen, grid_filters.empty_link("categoryId") if blank else None))
    names = set_names(which)
    if names is not None:
        where.append({"type": "in", "attribute": "name", "value": list(names)})
    if ids is not None:
        where.append({"type": "in", "attribute": "id", "value": list(ids) or ["-"]})   # "-" is no template's id
    select = "id,name,subject,modifiedAt,modifiedByName,createdByName"
    if has["category"]:
        select += ",categoryId,categoryName"
    if order_by not in ("name", "subject", "modifiedAt"):
        order_by = "name"
    data = await client.list(
        ENTITY, where=where or None, select=select,
        max_size=max(1, min(int(limit or PAGE_SIZE), MAX_PAGE)), offset=max(0, int(offset or 0)),
        order_by=order_by, order="desc" if order == "desc" else "asc",
    )
    rows = [_row(r, settings) for r in data.get("list", []) or []]
    total = data.get("total", len(rows))
    # The whole list's size, while a search or a filter narrows it, for
    # "9 of 42 templates" (UI-31). A count that fails is left unknown.
    all_total: Optional[int] = total
    if where:
        try:
            counted = await client.list(ENTITY, select="id", max_size=1)
            all_total = counted.get("total") if isinstance(counted.get("total"), int) else None
        except Exception as exc:  # noqa: BLE001 — the list itself was read
            log.info("template editor: the whole list could not be counted: %s", exc)
            all_total = None
    out: dict[str, Any] = {"templates": rows, "total": total, "allTotal": all_total,
                           "offset": offset, "has": has}
    if names is not None:
        present = {r["name"] for r in rows}
        out["missing"] = [n for n in names if n not in present] if not q and not narrowed and ids is None else []
    return out


async def read_one(client: Any, template_id: str, settings: Optional[Settings] = None) -> dict[str, Any]:
    settings = settings or get_settings()
    has = await shape(client)
    rec = await client.get(ENTITY, template_id)
    out = _row(rec, settings)
    out["body"] = rec.get("body") or ""
    out["isHtml"] = rec.get("isHtml", True)
    if has["attachments"]:
        names = rec.get("attachmentsNames") or {}
        out["attachments"] = [{"id": a, "name": names.get(a) or "attachment"}
                              for a in rec.get("attachmentsIds") or []]
    else:
        out["attachments"] = []
    out["has"] = has
    return out


async def categories(client: Any) -> dict[str, Any]:
    """The category drop-down (decision 7): the CRM's categories, or the words
    for why they cannot be offered. Never raises."""
    from core.espo import is_forbidden

    has = await shape(client)
    if not has["category"]:
        return {"categories": [], "available": False,
                "reason": "This CRM's email templates have no category field."}
    try:
        data = await client.list(CATEGORY_ENTITY, select="id,name", order_by="name",
                                 order="asc", max_size=MAX_PAGE)
    except Exception as exc:  # noqa: BLE001
        if is_forbidden(exc):
            return {"categories": [], "available": False,
                    "reason": ("Your CRM role may not read email template categories "
                               f"(read access to {CATEGORY_ENTITY} records), so a category "
                               "cannot be chosen here. Ask a CRM administrator for the grant.")}
        log.warning("template editor: categories unreadable: %s", exc)
        return {"categories": [], "available": False,
                "reason": "The categories could not be read from the CRM just now."}
    return {"categories": [{"id": c.get("id"), "name": c.get("name") or ""}
                           for c in data.get("list", []) or []],
            "available": True, "reason": ""}


async def _name_taken(client: Any, name: str, except_id: str = "") -> bool:
    data = await client.list(ENTITY, where=[{"type": "equals", "attribute": "name", "value": name}],
                             select="id,name", max_size=5)
    return any(r.get("id") != except_id for r in data.get("list", []) or [])


# --- writes -------------------------------------------------------------------


def _check_content(subject: str, body: str) -> None:
    problems = double_brace_problems(subject, body) + image_problems(body)
    if problems:
        raise EditorError("This template cannot be saved yet:\n" + "\n".join(problems))


async def create(
    client: Any, fields: dict[str, Any], settings: Optional[Settings] = None, *, owner_id: str = "",
) -> dict[str, Any]:
    """Create a template. ``owner_id`` (the signed-in member's CRM user id) is
    stamped as its assigned user, so a role that deletes templates at *own*
    can delete what its member made (stop 1, 12-08-26)."""
    settings = settings or get_settings()
    has = await shape(client)
    name = str(fields.get("name") or "").strip()
    if not name:
        raise EditorError("Give the template a name.")
    subject = str(fields.get("subject") or "")
    body = str(fields.get("body") or "")
    _check_content(subject, body)
    if await _name_taken(client, name):
        raise EditorError(f"A template named “{name}” already exists. Choose another name.")
    payload: dict[str, Any] = {"name": name, "subject": subject,
                               "body": clean_body(body), "isHtml": True}
    if has["category"] and fields.get("categoryId"):
        payload["categoryId"] = fields["categoryId"]
    if has["assignedUser"] and owner_id:
        payload["assignedUserId"] = owner_id
    rec = await client.create(ENTITY, payload)
    return await read_one(client, rec["id"], settings)


async def update(
    client: Any, template_id: str, changes: dict[str, Any], settings: Optional[Settings] = None,
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """Save only the fields that changed. Returns ``(before, after, sent)``,
    where ``sent`` names the fields written."""
    settings = settings or get_settings()
    has = await shape(client)
    before = await read_one(client, template_id, settings)
    payload: dict[str, Any] = {}
    if "name" in changes:
        name = str(changes.get("name") or "").strip()
        if not name:
            raise EditorError("Give the template a name.")
        if name != before["name"]:
            if before["protected"]:
                raise EditorError(f"“{before['name']}” cannot be renamed. {before['protectedReason']}")
            if await _name_taken(client, name, except_id=template_id):
                raise EditorError(f"A template named “{name}” already exists. Choose another name.")
            payload["name"] = name
    if "subject" in changes and str(changes.get("subject") or "") != before["subject"]:
        payload["subject"] = str(changes.get("subject") or "")
    if "body" in changes:
        body = clean_body(str(changes.get("body") or ""))
        if body != before["body"]:
            payload["body"] = body
    if has["category"] and "categoryId" in changes and (changes.get("categoryId") or "") != before["categoryId"]:
        payload["categoryId"] = changes.get("categoryId") or None
    # Both texts as they will stand: a template still carrying {{name}} from
    # before is refused here too, with the words that say how to fix it.
    _check_content(payload.get("subject", before["subject"]), payload.get("body", before["body"]))
    if not payload:
        return before, before, []
    await client.update(ENTITY, template_id, payload)
    after = await read_one(client, template_id, settings)
    return before, after, sorted(payload)


async def delete(client: Any, template_id: str, settings: Optional[Settings] = None) -> dict[str, Any]:
    settings = settings or get_settings()
    before = await read_one(client, template_id, settings)
    if before["protected"]:
        raise EditorError(f"“{before['name']}” cannot be deleted. {before['protectedReason']}")
    await client.delete(ENTITY, template_id)
    return before


async def add_attachment(
    client: Any, template_id: str, *, filename: str, content_type: str, data_base64: str,
) -> dict[str, Any]:
    has = await shape(client)
    if not has["attachments"]:
        raise EditorError("This CRM's email templates cannot carry attachments.")
    if not filename.strip() or not data_base64:
        raise EditorError("Choose a file to attach.")
    before = await client.get(ENTITY, template_id, select="id,attachmentsIds")
    att_id = await client.upload_attachment(
        filename=filename.strip(), content_type=content_type or "application/octet-stream",
        data_base64=data_base64, related_type=ENTITY, field="attachments",
    )
    ids = list(before.get("attachmentsIds") or []) + [att_id]
    await client.update(ENTITY, template_id, {"attachmentsIds": ids})
    return await read_one(client, template_id)


async def remove_attachment(client: Any, template_id: str, attachment_id: str) -> dict[str, Any]:
    before = await client.get(ENTITY, template_id, select="id,attachmentsIds")
    ids = [a for a in before.get("attachmentsIds") or [] if a != attachment_id]
    await client.update(ENTITY, template_id, {"attachmentsIds": ids})
    return await read_one(client, template_id)


# --- preview ------------------------------------------------------------------


async def search_contacts(client: Any, q: str) -> list[dict[str, Any]]:
    """Contacts the member may read, for Preview's record picker."""
    q = (q or "").strip()
    if len(q) < 2:
        return []
    data = await client.list(
        "Contact", where=[{"type": "contains", "attribute": "name", "value": q}],
        select="id,name,emailAddress,accountName", order_by="name", order="asc", max_size=20,
    )
    return [{"id": c.get("id"), "name": c.get("name") or "", "email": c.get("emailAddress") or "",
             "company": c.get("accountName") or ""} for c in data.get("list", []) or []]


async def preview(client: Any, template_id: str, *, contact_id: str, user_id: str) -> dict[str, Any]:
    """The template as last saved, filled by the CRM against the contact the
    member picked, exactly as an email window fills it."""
    from .templates import related_manager_profile

    if not contact_id:
        raise EditorError("Choose a contact to preview the template with.")
    contact = await client.get("Contact", contact_id, select="id,name,emailAddress")
    profile_id = await related_manager_profile(client, user_id=user_id)
    out = await parse_template(
        client, template_id, parent_type="Contact", parent_id=contact_id,
        email_address=contact.get("emailAddress") or None,
        related_type="CMentorProfile" if profile_id else None, related_id=profile_id,
    )
    out["contactName"] = contact.get("name") or ""
    # [[name]] is the application's own placeholder, filled when an event email
    # is sent; the CRM leaves it as written.
    out["appTokens"] = sorted(set(re.findall(r"\[\[[A-Za-z][A-Za-z0-9_]*\]\]",
                                             (out.get("subject") or "") + (out.get("bodyHtml") or ""))))
    # The preview's attachment chips are clones the CRM made for this fill; they
    # are listed by name only and never sent.
    return out
