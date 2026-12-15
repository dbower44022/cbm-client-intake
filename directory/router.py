"""FastAPI routes for one Workspace Directory (``/directory/{kind}/api``).

:func:`make_router` builds one router per kind from a
:class:`directory.config.DirectoryConfig`. All three share this code. Uses the
shared staff session (sign in once at the portal), gated per request to the
workspace team (admins always pass). Every read/write runs as the logged-in
user, so EspoCRM enforces their ACL — the team gate is only "who sees the
workspace at all".
"""

from __future__ import annotations
from core.branding import abbr

import json
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from assignments.auth import clear_session, current_user, is_member, session_expired, team_requirement
from assignments.espo_user import client_for
from core import action_log, contact_detail_lists as detail_lists, inline_images, member_kinds
from core.config import Settings, get_settings
from core.espo import EspoClient, EspoError, forbidden_hint, is_forbidden, validation_message

from . import service
from .config import DirectoryConfig

log = logging.getLogger("cbm_intake.directory")


def _system_client(settings: Settings) -> Optional[EspoClient]:
    """The org-wide API-key CRM client (None in dry-run / keyless deploys).

    Used for the mentor-availability aggregate, which must not vary with the
    viewing mentor's ACL (they can't read peers' engagements), and since
    v0.249.2 for a contact's event history, after the user's own read of the
    contact has gated the tab (no team role reads CEventRegistration)."""
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    return EspoClient(
        settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
    )


class SaveIn(BaseModel):
    changes: dict = {}


#: The directories whose pages show a contact's lists (#136, task 8).
_DETAIL_KINDS = ("contacts", "companies")


def make_router(cfg: DirectoryConfig) -> APIRouter:
    router = APIRouter(prefix=f"/directory/{cfg.slug}/api", tags=[f"directory-{cfg.slug}"])

    def _allowed_teams() -> list[str]:
        return get_settings().workspace_allowed_teams_list

    def _require_user(request: Request) -> dict:
        user = current_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="Not authenticated.")
        teams = _allowed_teams()
        if not is_member(user, teams):
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Your account is not authorized to use the {cfg.title} directory "
                    f"(requires {team_requirement(teams)})."
                ),
            )
        return user

    def _crm_failure(request: Request, exc: EspoError, message: str) -> HTTPException:
        if session_expired(exc):
            clear_session(request)
            return HTTPException(
                status_code=401, detail="Your session has expired — please sign in again."
            )
        actor = (current_user(request) or {}).get("userName", "?")
        log.warning("%s (%s, user=%s): %s", message, cfg.slug, actor, exc)
        friendly = validation_message(exc)
        if friendly:
            return HTTPException(status_code=400, detail=friendly)
        if is_forbidden(exc):
            hint = forbidden_hint(exc)
            return HTTPException(
                status_code=403,
                detail=(
                    f"{message}: your CRM role is missing {hint} — ask {abbr()} staff to grant it."
                    if hint else
                    f"{message}: your account doesn't have permission to do this in "
                    f"the CRM — ask {abbr()} staff if you need it."
                ),
            )
        return HTTPException(status_code=502, detail=f"{message}: {exc}")

    @router.get("/session")
    async def session(request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            filter_defs = await service.filters(client, cfg)
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the directory")
        return {
            "userName": user["userName"],
            "name": user["name"],
            "isAdmin": user["isAdmin"],
            "kind": cfg.slug,
            "title": cfg.title,
            "entity": cfg.entity,
            "editable": cfg.editable,
            "editHandoff": cfg.edit_handoff,
            "filters": filter_defs,
            # The View Contact page: whether this kind's rows open it, and
            # whether its Communications tab has a live backend (GMAIL_SYNC).
            "contactPage": cfg.contact_page,
            # The Company record page: shares record.html with View Contact
            # but hides Communications (Companies talk through their people).
            "companyPage": cfg.company_page,
            # A designed View screen (directory/views.py) for this kind, shown
            # while UI_PILOT is on (UI-25).
            "viewScreen": _has_view(cfg.slug),
            "commsEnabled": get_settings().gmail_sync,
            # True => the record page shows an Analytics tab rendering this
            # record's dashboard from the analytics app (Phase E).
            "analyticsEnabled": get_settings().analytics_active,
            "eventsEnabled": get_settings().events_active,
            # New code on a Contact's record page (prospect marketing § 7d.1,
            # ruling 126): Marketing Admin Team members, on a CRM that carries
            # the lead code fields and a deployment with the org-wide key.
            "leadCodeAdmin": bool(cfg.contact_page and _lead_code_admin(user)
                                  and _system_client(get_settings()) is not None),
            # A contact's emails, phones, postal addresses and companies are
            # kept as lists with a history (#136; CONTACT_DETAILS on and the
            # CRM has Contact Detail): the Contact and Company pages offer
            # them in their own pop-up.
            "contactLists": bool(cfg.slug in _DETAIL_KINDS and await detail_lists.lists_on()),
        }

    def _lead_code_admin(user: dict) -> bool:
        return is_member(user, get_settings().campaigns_allowed_teams_list)

    if cfg.contact_page:
        @router.post("/records/{record_id}/leadcode")
        async def new_lead_code(record_id: str, request: Request) -> dict:
            """*New code* on the Contact (prospect marketing build plan § 7d.1;
            ruling 126): a fresh personal-link code written under the org-wide
            key — a marketer's own write is dropped by the field rule — and
            copied to the lead the Contact was converted from. The old code
            stops resolving at once. Action-logged with the old code's last
            four characters only."""
            user = _require_user(request)
            if not _lead_code_admin(user):
                raise HTTPException(status_code=403, detail="Only Marketing Management team members mint a new code.")
            settings = get_settings()
            client = client_for(settings, user)
            try:
                contact = await client.get(cfg.entity, record_id, select="id,name")
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read the contact")
            if not contact or not contact.get("id"):
                raise HTTPException(status_code=404, detail="Contact not found.")
            api_client = _system_client(settings)
            if api_client is None:
                raise HTTPException(status_code=503, detail="This deployment has no CRM credential for the code write.")
            from campaigns import leadcode
            try:
                old, new = await leadcode.replace_for_contact(api_client, record_id)
            except RuntimeError as exc:
                raise HTTPException(status_code=409, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not write the new code")
            from core.action_log import CAT_RECORD_EDIT, record_action
            await record_action(
                client, app="Marketing Management", category=CAT_RECORD_EDIT, action="Lead Code Replaced",
                parent_type=cfg.entity, parent_id=record_id,
                summary=f"New code for the contact \"{contact.get('name') or record_id}\" (was {leadcode.code_tail(old)})",
                actor_id=user.get("userId", ""), actor_name=user.get("name", ""),
                details={"was": leadcode.code_tail(old)},
            )
            return {"replaced": bool(old), "code": new}

    @router.post("/logout")
    async def logout(request: Request) -> dict:
        clear_session(request)
        return {"status": "ok"}

    @router.get("/records")
    async def records(
        request: Request,
        q: str = "",
        page: int = 1,
        pageSize: int = 50,
        orderBy: str = "",
        order: str = "asc",
        filters: str = "",
        sort: str = "",
        words: int = 0,
    ) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            applied = json.loads(filters) if filters else {}
            if not isinstance(applied, dict):
                applied = {}
        except ValueError:
            applied = {}
        try:
            return await service.list_records(
                client, cfg, q=q, applied_filters=applied,
                page=page, page_size=pageSize,
                order_by=orderBy or None, order=order, sort=sort, words=bool(words),
            )
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the directory")

    @router.get("/records/{record_id}")
    async def record_detail(record_id: str, request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return await service.detail(client, cfg, record_id, user.get("userId"))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the record")

    @router.get("/contactdetail/{contact_id}")
    async def contact_detail(contact_id: str, request: Request) -> dict:
        """Read-only Contact detail for the company pop-up's contacts list (the
        name link). Reuses the Contacts directory config, so it's the same
        CRM-arranged view; the ACL read runs as the user."""
        from .config import DIRECTORIES

        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            return await service.detail(client, DIRECTORIES["contacts"], contact_id, user.get("userId"))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the contact")

    @router.get("/records/{record_id}/events")
    async def record_events(record_id: str, request: Request) -> dict:
        """EV-71 — this person's CBM event history.

        Served by the DIRECTORY router, not the events app: /events/api is gated
        to the Marketing Admin Team, and the people who read a contact record are
        the Mentor Team. Same computation (events.reporting.contact_history), the
        gate that fits the page. Empty (never an error) when Events is off, so
        the panel simply stays hidden.
        """
        user = _require_user(request)
        settings = get_settings()
        if not settings.events_active:
            return {"events": [], "enabled": False}
        client = client_for(settings, user)
        from events.reporting import contact_history, people_history

        if cfg.entity == "Account":
            # A company's tab: every registration of its contacts, each naming
            # the person (OPEN-ITEMS #62 — the tab used to read the company id
            # as a contact and fail). Gated by the user's own read of the
            # company and its contacts; the history rides the org-wide key.
            try:
                if not await client.get("Account", record_id, select="id"):
                    raise HTTPException(status_code=404, detail="Record not found.")
                people = await client.list_related(
                    "Account", record_id, "contacts", select="id,name", max_size=200)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not read this company")
            reader = _system_client(settings) or client
            try:
                rows = await people_history(reader, people.get("list", []), named=True)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the event history")
            return {"events": rows, "enabled": True, "byPerson": True}

        # The user's own ACL gates the tab: a contact they may not read is the
        # same 403 / 404 the rest of the record answers with.
        try:
            if not await client.get("Contact", record_id, select="id"):
                raise HTTPException(status_code=404, detail="Record not found.")
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not read this contact")
        # The history itself reads under the org-wide key (Doug's ruling
        # 2026-10-11, option B — the partner / funder Events tab precedent):
        # no team role reads CEventRegistration, so as the user this tab
        # 403'd for every non-administrator since it shipped (found live by
        # Doug as a partner manager). A keyless deploy reads as the user.
        reader = _system_client(settings) or client
        try:
            return {"events": await contact_history(reader, record_id), "enabled": True}
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not load the event history")

    if cfg.mentor_page:
        # The rich read-only mentor profile page (its own browser tab). The
        # curated profile payload + a photo proxy (the browser can't reach the
        # CRM attachment directly). Both run as the signed-in user.
        @router.get("/profile/{record_id}")
        async def mentor_profile_detail(record_id: str, request: Request) -> dict:
            user = _require_user(request)
            settings = get_settings()
            client = client_for(settings, user)
            try:
                payload = await service.mentor_profile(client, record_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the mentor profile")
            # Availability (openings) under the org-wide API key so a peer
            # mentor sees it too — best-effort, never fatal. A member does not
            # mentor, so their page shows none (core/member_kinds, #102).
            payload["mentoring"] = member_kinds.is_mentoring_profile(payload)
            sys_client = _system_client(settings) if payload["mentoring"] else None
            if sys_client is not None:
                try:
                    payload["availability"] = await service.mentor_availability(
                        sys_client, record_id,
                        (payload.get("professional") or {}).get("maxCapacity"),
                    )
                except EspoError as exc:
                    log.debug("availability skipped for %s: %s", record_id, exc)
            return payload

        @router.get("/attachments/{attachment_id}")
        async def inline_attachment(attachment_id: str, request: Request) -> Response:
            """Stream an inline-image attachment for display (images embedded
            in a mentor's bio via My Profile) — read AS THE USER, so
            EspoCRM's ACL on the related profile gates who sees it. Content is
            immutable by id, so the browser may cache it forever."""
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                content, content_type = await inline_images.fetch_inline_image(
                    client, attachment_id
                )
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the image")
            return Response(
                content=content,
                media_type=content_type,
                headers={"Cache-Control": "private, max-age=31536000, immutable"},
            )

        @router.get("/photo/{record_id}")
        async def mentor_photo(record_id: str, request: Request) -> Response:
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await service.mentor_photo(client, record_id)
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the photo")
            if result is None:
                raise HTTPException(status_code=404, detail="No profile photo.")
            data, content_type = result
            return Response(
                content=data,
                media_type=content_type,
                headers={"Cache-Control": "private, no-store"},
            )

    @router.put("/records/{record_id}")
    async def save_record(record_id: str, body: SaveIn, request: Request) -> dict:
        user = _require_user(request)
        client = client_for(get_settings(), user)
        try:
            result = await service.save(client, cfg, record_id, body.changes)
        except (service.DirectoryError, detail_lists.contact_details.ContactDetailError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except EspoError as exc:
            raise _crm_failure(request, exc, "Could not save the record")
        # Audit: which fields changed (never the values — they may be PII).
        log.info(
            "directory %s save %s/%s by %s (fields: %s)",
            cfg.slug, cfg.entity, record_id, user["userName"],
            ", ".join(sorted(body.changes)) or "-",
        )
        await _log_single_values(user, record_id, result)
        return result

    async def _log_single_values(user: dict, contact_id: str, result: dict) -> None:
        """A save that changed a contact's email, phone or postal address
        through the engine: its old and new values, in the action history."""
        fields = result.pop("detailFields", None)
        if not fields:
            return
        await action_log.log_action(
            app=action_log.APP_DIRECTORIES, category=action_log.CAT_CONTACT,
            action=action_log.ACT_RECORD_EDITED, parent_type="Contact", parent_id=contact_id,
            summary="Changed a contact's email, phone or postal address.",
            actor_id=user["userId"], actor_name=user["name"], details={"fields": fields})

    # A contact's lists and their six actions (#136, task 8), on the Contact
    # page and, for a company's people, on the Company page. The contact is
    # the one the path names; the member's own read of it is the gate, made
    # first by the engine. Every action is recorded with old and new values.
    if cfg.slug in _DETAIL_KINDS:
        async def _contact_of(request: Request, user: dict, client) -> str:
            return str(request.path_params["contact_id"])

        async def _record_detail(request: Request, user: dict, client, contact_id: str,
                                 action: str, result: dict) -> None:
            word, summary, details = detail_lists.log_details(action, result)
            await action_log.log_action(
                app=action_log.APP_DIRECTORIES, category=action_log.CAT_CONTACT, action=word,
                parent_type="Contact", parent_id=contact_id, summary=summary,
                actor_id=user["userId"], actor_name=user["name"], details=details)

        detail_lists.register_routes(
            router, "/contacts/{contact_id}/details",
            require_user=_require_user,
            client_of=lambda request, user: client_for(get_settings(), user),
            crm_failure=_crm_failure, contact_of=_contact_of, record=_record_detail,
            company_records=True, app=action_log.APP_DIRECTORIES)

    # The designed View screen and its Edit pop-up (UI_PILOT; UI-STANDARDS.md
    # UI-25, UI-28). Only kinds with an arrangement in directory/views.py.
    from .views import VIEWS

    arrangement = VIEWS.get(cfg.slug)
    if arrangement is not None:
        from . import viewservice

        @router.get("/records/{record_id}/view")
        async def record_view(record_id: str, request: Request) -> dict:
            if not get_settings().ui_pilot:
                raise HTTPException(status_code=404, detail="Not found.")
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                return await viewservice.view_payload(client, cfg, arrangement, record_id, user.get("userId"))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not load the record")

        @router.put("/records/{record_id}/view")
        async def record_view_save(record_id: str, body: SaveIn, request: Request) -> dict:
            if not get_settings().ui_pilot:
                raise HTTPException(status_code=404, detail="Not found.")
            user = _require_user(request)
            client = client_for(get_settings(), user)
            try:
                result = await viewservice.save_view_edit(client, cfg, arrangement, record_id, body.changes)
            except (service.DirectoryError, detail_lists.contact_details.ContactDetailError) as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            except EspoError as exc:
                raise _crm_failure(request, exc, "Could not save the record")
            log.info("directory %s view save %s/%s by %s (fields: %s)", cfg.slug, cfg.entity,
                     record_id, user["userName"], ", ".join(sorted(body.changes)) or "-")
            await _log_single_values(user, record_id, result)
            return result

    # /mailbox + /sendmail + /emailwriteback — the shared quick-compose behind
    # every email address shown in the grid/preview/pop-up (product rule: an
    # address is a compose link, not a bare mailto). Falls back to mailto in the
    # frontend when sending is unavailable (GMAIL_SYNC off / no CBM mailbox).
    from comms.quicksend import register_quicksend

    register_quicksend(
        router, _require_user, client_for, _crm_failure, include_mailbox=True
    )

    # The View Contact page's contact-scoped Communications endpoints
    # (conversation list/thread/compose/include/exclude, scoped to ONE
    # contact). Only the kind that opens the page carries them.
    if cfg.contact_page:
        from .comms_router import register_contact_comms

        register_contact_comms(router, cfg, _require_user, _crm_failure)

    return router


def _has_view(slug: str) -> bool:
    from .views import VIEWS
    return slug in VIEWS

