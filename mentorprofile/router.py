"""FastAPI routes for My Mentor Profile (``/mentorprofile/api``).

Uses the shared staff session (sign in once at the portal ``/``), gated per
request to the **Mentor Team** (admins always pass). Every endpoint operates on
the caller's OWN profile — no record id is ever taken from the request; the
profile is resolved server-side from the session's user id. All reads/writes
run as the logged-in user (their token), so EspoCRM enforces their ACL.
"""

from __future__ import annotations
from core.branding import abbr

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from pydantic import BaseModel, Field

from assignments.auth import clear_session, current_user, is_member, session_expired, team_requirement
from assignments.espo_user import client_for
from core.config import get_settings
from core.espo import EspoError, forbidden_hint, validation_message

from . import service

router = APIRouter(prefix="/mentorprofile/api", tags=["mentorprofile"])
log = logging.getLogger("cbm_intake.mentorprofile")


class UpdateIn(BaseModel):
    changes: dict


class PhotoIn(BaseModel):
    filename: str = ""
    contentType: str = Field(min_length=1)
    dataBase64: str = Field(min_length=1, max_length=service.MAX_PHOTO_B64_CHARS)


class PreviewIn(BaseModel):
    # The form's unsaved values over the loaded record. 256 KB covers a long
    # About text many times over.
    values: dict = Field(default_factory=dict)


class SignatureIn(BaseModel):
    # 64 KB is far beyond any reasonable signature; guards against abuse.
    signature: str = Field(default="", max_length=65536)


def _require_user(request: Request) -> dict:
    """The shared staff session + THIS app's team gate, per request (401 = not
    signed in — the frontend sends the user to the portal; 403 = signed in but
    not on the Mentor Team; admins always pass)."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    if not is_member(user, settings.mentor_profile_allowed_teams_list):
        raise HTTPException(
            status_code=403,
            detail=(
                "Your account is not authorized to use My Mentor Profile "
                f"(requires {team_requirement(settings.mentor_profile_allowed_teams_list)})."
            ),
        )
    return user


def _crm_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
    if session_expired(exc):
        clear_session(request)
        return HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
    # Log the full CRM error (includes the response body) so failures like a
    # value rejected by EspoCRM are diagnosable from the run logs.
    actor = (current_user(request) or {}).get("userName", "?")
    log.warning("%s (user=%s): %s", message, actor, exc)
    # A CRM validation rejection is the caller's data, not a server fault —
    # answer with a readable 400 naming the field, never a raw 502/504.
    friendly = validation_message(exc)
    if friendly:
        return HTTPException(status_code=400, detail=friendly)
    # A CRM 403 is a permission gap (e.g. the mentor role lacking Attachment
    # create for the photo — found live 2026-07-14): tell the mentor plainly
    # instead of a raw 502 (which the DO edge even turns into a blank 504).
    if "HTTP 403" in str(exc):
        hint = forbidden_hint(exc)
        return HTTPException(
            status_code=403,
            detail=(
                f"{message}: your CRM role is missing {hint} — "
                f"please contact {abbr()} staff to grant it."
                if hint else
                f"{message}: your account doesn't have permission for this "
                f"in the CRM yet. Please contact {abbr()} staff."
            ),
        )
    return HTTPException(status_code=502, detail=f"{message}: {exc}")


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_user(request)
    return {"userName": user["userName"], "name": user["name"], "isAdmin": user["isAdmin"],
            "sharedPreview": bool(get_settings().mentor_preview_shared)}


@router.post("/logout")
async def logout(request: Request) -> dict:
    clear_session(request)
    return {"status": "ok"}


@router.get("/fields")
async def fields(request: Request) -> dict:
    """The editable-field spec + live enum options + required flags."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        return {
            "fields": await service.field_spec_live(client),
            "options": await service.field_options(client),
            "required": await service.field_required(client),
        }
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load field options")


@router.get("/profile")
async def profile(request: Request, background: BackgroundTasks) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        result = await service.get_own_profile(client, user["userId"], get_settings())
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load your profile")
    if result.get("profileFound") is False and not result.get("ambiguous"):
        # Condition 7 (mentor login integrity § 4.2): after the response.
        from integrity.signin import APP_MY_MENTOR_PROFILE, report_no_profile

        background.add_task(report_no_profile, dict(user), APP_MY_MENTOR_PROFILE)
    return result


@router.put("/profile")
async def profile_update(body: UpdateIn, request: Request) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        result = await service.update_own_profile(
            client, user["userId"], body.changes, get_settings()
        )
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save your profile")
    # Audit: which fields changed (never the values — they may be PII).
    log.info(
        "own profile saved by %s (fields: %s)",
        user["userName"], ", ".join(sorted(body.changes)) or "-",
    )
    return result


@router.get("/signature")
async def signature(request: Request) -> dict:
    """The caller's own email signature (EspoCRM ``Preferences.signature`` —
    what every compose dialog seeds into the body). Own record only: the id
    always comes from the session, never the request.

    Also carries the org-logo config for the editor's Insert-logo button —
    the one image kind a signature can safely hold is a publicly-hosted URL
    (see ``organization_logo_url`` in core/config.py). Served even when empty
    so the button can explain itself instead of vanishing."""
    user = _require_user(request)
    settings = get_settings()
    client = client_for(settings, user)
    from comms.service import user_signature

    return {
        "signature": await user_signature(client, user["userId"]),
        "logoUrl": settings.organization_logo_url or "",
        "logoAlt": f"{settings.organization_name} logo",
    }


@router.put("/signature")
async def signature_update(body: SignatureIn, request: Request) -> dict:
    """Save the caller's signature back to their own EspoCRM Preferences —
    users can write their own Preferences record, so no extra grant."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    from comms.templates import sanitize_template_html

    clean = sanitize_template_html(body.signature or "")
    try:
        await client.update("Preferences", user["userId"], {"signature": clean})
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save your signature")
    return {"status": "ok", "signature": clean}


@router.post("/photo")
async def photo_upload(body: PhotoIn, request: Request) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        return await service.set_own_photo(
            client,
            user["userId"],
            filename=body.filename,
            content_type=body.contentType,
            data_base64=body.dataBase64,
        )
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save your photo")


@router.get("/photo")
async def photo(request: Request) -> Response:
    """The caller's own photo bytes — the app proxies the CRM attachment (the
    browser can't reach EspoCRM directly). 404 when no photo is set, so the
    <img> falls back to its placeholder."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        result = await service.get_own_photo(client, user["userId"])
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load your photo")
    if result is None:
        raise HTTPException(status_code=404, detail="No profile photo.")
    data, content_type = result
    return Response(
        content=data,
        media_type=content_type,
        headers={"Cache-Control": "private, no-store"},
    )


class InlineImageIn(BaseModel):
    """An image pasted/picked into an internal bio editor, uploaded as an
    EspoCRM Inline Attachment (base64-JSON — the service caps the size)."""
    filename: str = "pasted-image"
    contentType: str
    dataBase64: str
    field: str


@router.post("/inlineimages")
async def upload_inline_image(body: InlineImageIn, request: Request) -> dict:
    """Store an image from one of the INTERNAL bio editors as an Inline
    Attachment on the caller's own profile. `aboutMentor` and the signature
    are deliberately refused — see service.INLINE_IMAGE_FIELDS."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        result = await service.upload_inline_image(
            client, user["userId"],
            filename=body.filename,
            content_type=body.contentType,
            data_base64=body.dataBase64,
            field=body.field,
        )
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not store the image")
    log.info(
        "inline image uploaded by %s (%s, CMentorProfile.%s, Attachment/%s)",
        user["userName"], body.contentType, body.field, result["id"],
    )
    return result


@router.get("/attachments/{attachment_id}")
async def inline_attachment(attachment_id: str, request: Request) -> Response:
    """Stream an inline-image attachment for display — read AS THE USER.
    Attachment content is immutable by id, so the browser may cache it."""
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        content, content_type = await service.fetch_inline_image(client, attachment_id)
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load the image")
    return Response(
        content=content,
        media_type=content_type,
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@router.delete("/photo")
async def photo_delete(request: Request) -> dict:
    user = _require_user(request)
    client = client_for(get_settings(), user)
    try:
        await service.clear_own_photo(client, user["userId"])
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not remove your photo")
    return {"status": "ok"}


# --- the website profile preview (MENTOR_PREVIEW_SHARED) -------------------------
# The preview is drawn by the website's own mentor profile renderer, so what a
# mentor sees here is what Find a Mentor shows (Doug, 11-16-26, chapter
# website plan § 4.5 option B). Nothing is read from or written to the CRM:
# the values are the mentor's own unsaved form, and the photo is their own.

_PREVIEW_MAX_CHARS = 262144


def _require_preview(request: Request) -> dict:
    user = _require_user(request)
    if not get_settings().mentor_preview_shared:
        raise HTTPException(status_code=404, detail="Not Found")
    return user


@router.post("/preview")
async def preview(body: PreviewIn, request: Request) -> dict:
    from website import content
    from website.service import COLOR_SLUGS, _clean

    _require_preview(request)
    values = body.values or {}
    if len(str(values)) > _PREVIEW_MAX_CHARS:
        raise HTTPException(status_code=413, detail="The profile is too long to preview.")
    contact = {k: values.get(k) for k in ("firstName", "lastName", "cLinkedInProfile")}
    mentor = content.mentor_record(values, contact, has_summary=True)
    if mentor is None:
        mentor = content.mentor_record(values, {"firstName": "Your", "lastName": "Name"}, has_summary=True)
    photo = values.get("profilePhotoId") or ""
    src = f"/mentorprofile/api/photo?v={photo}" if photo else ""
    settings = get_settings()
    colors = {slug: v for slug, key in COLOR_SLUGS.items() if (v := _clean(settings, key))}
    return {"html": content.profile_html(mentor, src), "colors": colors}


@router.get("/preview.css")
async def preview_css(request: Request) -> Response:
    """The website's own stylesheet, for the preview — the website's address
    for it answers only while the website connection is on."""
    from fastapi.responses import FileResponse
    from website.router import _STATIC

    _require_preview(request)
    return FileResponse(_STATIC / "website.css", media_type="text/css",
                        headers={"Cache-Control": "no-cache"})
