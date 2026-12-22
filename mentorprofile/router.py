"""FastAPI routes for My Profile (``/mentorprofile/api``; the package and
the address keep the page's first name, My Mentor Profile).

Uses the shared staff session (sign in once at the portal ``/``). **Every
signed-in member may open it** (ruling MP7 of prds/my-profile-plan.md): there
is no team gate, because everything on the page is the member's own. Every
endpoint operates on the caller's OWN record — no record id is ever taken from
the request; the record is resolved server-side from the session's user id,
and what it may show and save follows the member's own type
(``service.fields_for``). All reads/writes run as the logged-in user (their
token), so EspoCRM enforces their ACL, except that the member's own
``CMentorProfile`` is found, read and saved under the organization-wide key
when their role refuses it (#125, ``service.OwnProfileClient``).
"""

from __future__ import annotations
from core.branding import abbr

import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from pydantic import BaseModel, Field

from assignments.auth import clear_session, current_user, session_expired
from assignments.espo_user import client_for
from core import action_log, contact_detail_lists as detail_lists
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
    """The shared staff session, per request (401 = not signed in — the
    frontend sends the user to the portal). No team gate: every signed-in
    member has a profile page of their own (MP7)."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def _own_client(user: dict) -> service.OwnProfileClient:
    """The member's own client; a ``CMentorProfile`` call their role refuses
    is made again under the organization-wide key (#125,
    ``service.OwnProfileClient``). Contact and User calls stay the member's."""
    settings = get_settings()
    return service.own_client(client_for(settings, user), settings)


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
    # create for the photo — found live 2026-07-14): tell the member plainly,
    # naming the grant, instead of a raw 502 (which the DO edge even turns
    # into a blank 504). Nothing is escalated: a member's or a staff
    # sign-in's role that cannot edit its own Contact is a CRM grant to make.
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
    """The caller's own editable-field spec + live enum options + required
    flags. The spec follows the member's own type, resolved here."""
    user = _require_user(request)
    client = _own_client(user)
    try:
        spec = await service.own_fields(client, user["userId"])
        return {
            "fields": spec,
            "options": await service.field_options(client, spec),
            "required": await service.field_required(client, spec),
        }
    except service.MentorProfileError:
        # A sign-in on several profiles: /profile says so in the page's words.
        return {"fields": [], "options": {}, "required": []}
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load field options")


@router.get("/profile")
async def profile(request: Request, background: BackgroundTasks) -> dict:
    user = _require_user(request)
    client = _own_client(user)
    try:
        result = await service.get_own_profile(client, user["userId"], get_settings())
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not load your profile")
    if result.get("profileFound") is False and not result.get("ambiguous"):
        # Condition 7 (mentor login integrity § 4.2): after the response. It
        # reports only a sign-in on a mentor team; any other sign-in with no
        # member record opens the page freely (MP5).
        from integrity.signin import APP_MY_MENTOR_PROFILE, report_no_profile

        background.add_task(report_no_profile, dict(user), APP_MY_MENTOR_PROFILE)
    return result


async def _log_own(user: dict, action: str, did: str, details: dict) -> None:
    """A change to the sign-in's own User record, in the action log (the row
    My Settings wrote until ruling MP4; old and new values as from and to,
    ruling Q5.4). Best-effort inside ``log_action``. The app is the CRM's
    own list value for this page, which still reads My Mentor Profile until
    the CRM's list is changed."""
    uid = user.get("userId") or ""
    who = user.get("name") or user.get("userName") or ""
    await action_log.log_action(
        app=action_log.APP_MENTOR_PROFILE, category="Users", action=action,
        parent_type="", parent_id="",
        summary=f"{who} {did} in My Profile",
        actor_id=uid, actor_name=who, details={"userId": uid, **details})


@router.put("/profile")
async def profile_update(body: UpdateIn, request: Request) -> dict:
    user = _require_user(request)
    client = _own_client(user)
    try:
        result = await service.update_own_profile(
            client, user["userId"], body.changes, get_settings(), user=user
        )
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save your profile")
    # Audit: which fields changed (never the values — they may be PII).
    # The CRM names the organization key as modifier when the member's role
    # refused the profile write (#125); this line keeps who it was.
    log.info(
        "own profile saved by %s (fields: %s)%s",
        user["userName"], ", ".join(sorted(body.changes)) or "-",
        " under the organization key" if getattr(client, "used_key", False) else "",
    )
    changed = result.pop("userChanges", None)
    if changed:
        await _log_own(user, "Own details changed", "changed their own details", {"fields": changed})
    words = await _sync_recovery_email(user, result.pop("recoveryEmailChange", None))
    if words:
        result.setdefault("warnings", []).append(words)
    return result


async def _sync_recovery_email(user: dict, change: Optional[dict]) -> Optional[str]:
    """Topic 149, TP4: a changed personal email becomes the chapter mailbox's
    recovery email in Google, behind ``TEMP_PASSWORD_EMAIL``. The one place
    both the Email box's save and the contact-details email list (149.5) go
    through. Best-effort: returns the warning words to show when Google could
    not be updated, else None, and never fails the change. Works for a member
    whose role cannot read mentor profiles too (#125): the change was found
    through :class:`service.OwnProfileClient`."""
    settings = get_settings()
    if not change or not settings.temp_password_email:
        return None
    from core.google_directory import resolve_google_stored

    try:
        resolved = await resolve_google_stored(settings)
        outcome, words = await service.sync_recovery_email(
            settings, change, directory=resolved.directory)
    except Exception as exc:  # noqa: BLE001 — never fails the save
        log.warning("recovery email sync for %s failed: %s", user.get("userName"), exc)
        outcome, words = "failed", service.RECOVERY_EMAIL_WARNING
    if outcome == "failed":
        return words
    if outcome == "updated":
        who = user.get("name") or user.get("userName") or ""
        await action_log.log_action(
            app=action_log.APP_MENTOR_PROFILE, category=action_log.CAT_PROVISIONING,
            action="Recovery Email Updated",
            parent_type=service.MENTOR_PROFILE, parent_id=change.get("profileId") or "",
            summary=f"{words}.", actor_id=user.get("userId") or "", actor_name=who,
            details={"email": change.get("cbmEmail"), "recoveryEmail": {"to": change.get("to")}})
    return None


# --- The member's own emails, phones and postal addresses (#136, task 8) -------
# The same lists and actions as on every screen that edits a contact, kept to
# three kinds (a company is staff's to record). The contact is ALWAYS the
# member's own, resolved here from the sign-in: no path, query or body names a
# contact, so there is nothing for a page to change. A member who is not a
# staff administrator cannot Remove; the refusal is in words. The member's
# chapter address (cbmEmail) is a field of the mentor profile, not a contact
# detail, and is never reachable from these endpoints.

async def _own_contact(request: Request, user: dict, client) -> str:
    try:
        return await service.own_contact_id(client, user["userId"], get_settings(),
                                            writing=request.method != "GET")
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


async def _record_detail(request: Request, user: dict, client, contact_id: str,
                         action: str, result: dict) -> None:
    word, summary, details = detail_lists.log_details(action, result)
    who = user.get("name") or user.get("userName") or ""
    await action_log.log_action(
        app=action_log.APP_MENTOR_PROFILE, category=action_log.CAT_CONTACT, action=word,
        parent_type="Contact", parent_id=contact_id, summary=summary,
        actor_id=user.get("userId") or "", actor_name=who, details=details)


async def _after_detail(request: Request, user: dict, client, contact_id: str,
                        action: str, result: dict) -> None:
    """After one action of the member's own lists: the history, then (149.5)
    a change of the primary email keeps Google's recovery email in step, by
    the Email box's own rule, :func:`_sync_recovery_email`. A Google failure
    joins the action's warning; the change stands."""
    try:
        await _record_detail(request, user, client, contact_id, action, result)
    finally:
        if get_settings().temp_password_email:
            try:
                change = await service.recovery_change_after_detail(
                    client, user["userId"], result)
            except Exception as exc:  # noqa: BLE001 — the action already succeeded
                log.warning("recovery email change after a contact detail %s not read: %s",
                            action, exc)
                change = None
            words = await _sync_recovery_email(user, change)
            if words:
                result["warning"] = "\n\n".join(filter(None, [result.get("warning"), words]))


detail_lists.register_routes(
    router, "/contactdetails",
    require_user=_require_user,
    client_of=lambda request, user: _own_client(user),
    crm_failure=_crm_failure, contact_of=_own_contact, record=_after_detail,
    kinds=detail_lists.OWN_KINDS, companies=False)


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
    client = _own_client(user)
    try:
        result = await service.set_own_photo(
            client,
            user["userId"],
            filename=body.filename,
            content_type=body.contentType,
            data_base64=body.dataBase64,
            user=user,
        )
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not save your photo")
    if result.pop("signin", False):
        await _log_own(user, "Own picture changed", "changed their own picture", {})
    return result


@router.get("/photo")
async def photo(request: Request) -> Response:
    """The caller's own photo bytes — the app proxies the CRM attachment (the
    browser can't reach EspoCRM directly). 404 when no photo is set, so the
    <img> falls back to its placeholder."""
    user = _require_user(request)
    client = _own_client(user)
    try:
        result = await service.get_own_photo(client, user["userId"])
    except service.MentorProfileError:
        result = None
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
    client = _own_client(user)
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
    client = _own_client(user)
    try:
        signin = await service.clear_own_photo(client, user["userId"], user=user)
    except service.MentorProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except EspoError as exc:
        raise _crm_failure(request, exc, "Could not remove your photo")
    if signin:
        await _log_own(user, "Own picture removed", "removed their own picture", {})
    return {"status": "ok"}


# --- the website profile preview (MENTOR_PREVIEW_SHARED) -------------------------
# The preview is drawn by the website's own mentor profile renderer, so what a
# mentor sees here is what Find a Mentor shows (Doug, 11-16-26, chapter
# website plan § 4.5 option B). Nothing is read from or written to the CRM:
# the values are the mentor's own unsaved form, and the photo is their own.
# The page draws it only for a mentor (MP2); the endpoint itself reads no
# record, so it needs no check of its own.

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
