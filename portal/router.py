"""FastAPI routes for the portal (``/api/portal``).

The portal is the single sign-in for everything: login accepts any **active
internal CRM user** (no team gate — ``authenticate(..., gate=False)``), stores
the user + their team names in the shared staff session, and returns the links
that user is entitled to. The staff apps stay individually protected — each
enforces its own team per request — so the portal listing is a convenience,
never the security boundary.

Entitlements (team names come from settings, so they match the app gates):
- any signed-in user: the public intake-form links
- any signed-in user: ``/mentorprofile/`` (My Profile, every member's own;
  ruling MP7 of prds/my-profile-plan.md). It is opened from the menu under
  the member's name, never listed among the applications. No link to the CRM
  itself for anyone: users never sign in to the CRM (Doug, 12-08-26, option A of #110 (8)).
- Client Administration Team: ``/assignments/``
- Mentor Administration Team: ``/mentoradmin/``
- Marketing Admin Team: ``/ops/`` (Submission Admin) + ``/events/`` (Event Administration)
- CRM admins: everything.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, Field

from assignments.auth import (
    AuthError,
    authenticate,
    clear_session,
    current_user,
    is_member,
    refresh_membership,
    request_password_reset,
    set_session,
)
from assignments.espo_user import client_for
from core import attention as attn
from core import terms
from core.session_kinds import mentoring_only, where_mentoring
from core.config import Settings, get_settings
from practicemail import rules as practice_rules

from . import birthday as birthday_check

log = logging.getLogger("cbm_intake.portal")

router = APIRouter(prefix="/api/portal", tags=["portal"])


class LoginIn(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class ForgotPasswordIn(BaseModel):
    username: str = Field(min_length=1)
    emailAddress: str = Field(min_length=3)


def _public_pages(request: Request, settings: Settings) -> list[dict[str, str]]:
    """The pages a member of the public can open, which staff need to hand out.

    The intake forms come from the registered specs, so a new form appears here
    without anyone remembering to add it. The workshops-and-webinars programme
    is not a form - it is a page this app serves at ``/webinars/``, and the
    marketing site redirects to it - but it belongs in the same list for the
    same reason: it is a public address staff are asked for.
    """
    specs = getattr(request.app.state, "form_specs", []) or []
    pages = [
        {"title": s.title, "url": f"/{s.slug}/"}
        for s in specs
        if s.frontend_dir is not None
    ]
    if settings.events_public_active:
        pages.insert(0, {"title": "Workshops and Webinars", "url": "/webinars/"})
    return pages


def _directories_for(user: dict[str, Any], settings: Settings) -> list[dict[str, str]]:
    """The Workspace directory links, derived from the directory registry so a
    new kind appears here automatically. Gated to the workspace team; the real
    data scope is each user's CRM ACL. ``target`` is the stable browser-tab name
    the launcher opens each in (so re-clicking reuses the tab, not a duplicate)."""
    if not is_member(user, settings.workspace_allowed_teams_list):
        return []
    from directory import DIRECTORIES

    return [
        {"title": cfg.title, "url": f"/directory/{cfg.slug}/", "target": f"cbm-{cfg.slug}"}
        for cfg in DIRECTORIES.values()
    ]


#: The team gate of each application, by route: the settings whose team lists
#: :func:`_apps_for` checks, in order. The course governance test checks each
#: course's ``teams:`` against it (prds/training-center-grid-plan.md, TCG6), so
#: a new application in ``_apps_for`` gets its row here too; a test fails
#: otherwise. An empty tuple is an application for CRM administrators only.
ROUTE_TEAM_SETTINGS: dict[str, tuple[str, ...]] = {
    "assignments": ("assign_allowed_teams_list",),
    "mentoradmin": ("mentor_admin_allowed_teams_list",),
    "ops": ("ops_allowed_teams_list",),
    "events": ("events_allowed_teams_list",),
    "campaigns": ("campaigns_allowed_teams_list",),
    "mentorsessions": ("session_mentor_allowed_teams_list",),
    "partnersessions": ("session_partner_allowed_teams_list",),
    "sponsorsessions": ("session_sponsor_allowed_teams_list",),
    "myemail": ("session_mentor_allowed_teams_list", "session_partner_allowed_teams_list",
                "session_sponsor_allowed_teams_list"),
    "analytics": ("analytics_view_allowed_teams_list",),
    "activity": ("system_management_allowed_teams_list",),
    "servers": ("system_management_allowed_teams_list",),
    "central": (),
    "ambassador": ("ambassador_allowed_teams_list", "ambassador_review_teams_list"),
    "news": ("news_publish_allowed_teams_list",),
    "setup": (),
    "users": (),
}

#: The user-facing name of each application, by route: the titles
#: :func:`_apps_for` gives. The Training center's Applications column and
#: filter show these (prds/training-center-grid-plan.md § 5.4); a test fails
#: on a route missing here or named differently there. *Ambassador Review*
#: shares its route with *Ambassador Activity* and is not a second entry.
ROUTE_TITLES: dict[str, str] = {
    "assignments": "Client Administration",
    "mentoradmin": "Mentor Administration",
    "ops": "Submission Admin",
    "events": "Event Administration",
    "campaigns": "Marketing Management",
    "mentorsessions": "Client Management",
    "partnersessions": "Partner Management",
    "sponsorsessions": "Funder Management",
    "myemail": "My Email",
    "analytics": "Analytics",
    "activity": "Activity",
    "servers": "Server Administration",
    "central": "Central services",
    "ambassador": "Ambassador Activity",
    "news": "Chapter News",
    "setup": "System Settings",
    "users": "User Administration",
}


def route_teams(route: str, settings: Settings) -> list[str]:
    """The teams that open the application at ``route``, in setting order."""
    out: list[str] = []
    for attr in ROUTE_TEAM_SETTINGS.get(route, ()):
        for team in getattr(settings, attr):
            if team not in out:
                out.append(team)
    return out


#: My Profile (prds/my-profile-plan.md, MP1 and MP7): every signed-in
#: member's own page, opened from the menu under their name, above My
#: Settings. Never in :func:`_apps_for`, so never in the home page's row of
#: applications or any of its drop-downs. The address and the named browser
#: tab are the ones the page had as My Mentor Profile.
MY_PROFILE: dict[str, str] = {"title": "My Profile", "url": "/mentorprofile/",
                              "target": "cbm-mentorprofile"}


def _apps_for(user: dict[str, Any], settings: Settings) -> list[dict[str, str]]:
    """The staff-app links this user's teams entitle them to (admins: all). Each
    carries a stable ``target`` tab name so the launcher de-duplicates windows."""
    apps = []
    if is_member(user, settings.assign_allowed_teams_list, settings.assign_allowed_roles_list):
        apps.append({"title": "Client Administration", "url": "/assignments/", "target": "cbm-assignments"})
    if is_member(user, settings.mentor_admin_allowed_teams_list):
        apps.append({"title": "Mentor Administration", "url": "/mentoradmin/", "target": "cbm-mentoradmin"})
    if is_member(user, settings.ops_allowed_teams_list):
        apps.append({"title": "Submission Admin", "url": "/ops/", "target": "cbm-ops"})
    # Event Administration — the public workshop/webinar programme.
    if settings.events_active and is_member(user, settings.events_allowed_teams_list):
        apps.append({"title": "Event Administration", "url": "/events/", "target": "cbm-events"})
    # Campaign Management — prospect marketing (CM-10, CM-11). Read per request:
    # the switch needs no restart, and the tile appears the moment it is on.
    if settings.campaigns_active and is_member(user, settings.campaigns_allowed_teams_list):
        apps.append({"title": "Marketing Management", "url": "/campaigns/", "target": "cbm-campaigns"})
    # My Profile is not an application in this list (ruling MP7): every
    # signed-in member has it, in the menu under their name (MY_PROFILE).
    # Session Management tools — each gated to its own team. Display names
    # renamed 2026-07-19 (Doug): Client / Partner / Funder Management — the
    # routes and team gates are unchanged.
    if is_member(user, settings.session_mentor_allowed_teams_list):
        apps.append({"title": "Client Management", "url": "/mentorsessions/", "target": "cbm-mentorsessions"})
    if is_member(user, settings.session_partner_allowed_teams_list):
        apps.append({"title": "Partner Management", "url": "/partnersessions/", "target": "cbm-partnersessions"})
    if is_member(user, settings.session_sponsor_allowed_teams_list):
        apps.append({"title": "Funder Management", "url": "/sponsorsessions/", "target": "cbm-sponsorsessions"})
    # My Email — the unified inbox across the records those tools manage.
    # Shown only where the Gmail integration is on (the page 503s otherwise).
    if settings.gmail_sync and any(
        is_member(user, getattr(settings, attr))
        for attr in (
            "session_mentor_allowed_teams_list",
            "session_partner_allowed_teams_list",
            "session_sponsor_allowed_teams_list",
        )
    ):
        apps.append({"title": "My Email", "url": "/myemail/", "target": "cbm-myemail"})
    # Analytics — dashboards over the CRM + operational data. Shown only where
    # the app is enabled and the user may view it (per-panel visibility is
    # applied inside the app on top of this).
    if settings.analytics_active and is_member(user, settings.analytics_view_allowed_teams_list):
        apps.append({"title": "Analytics", "url": "/analytics/", "target": "cbm-analytics"})
    # The activity page — every change by a person or in a date range
    # (mentor login integrity step 6). Read per request.
    if settings.activity_page and is_member(user, settings.system_management_allowed_teams_list):
        apps.append({"title": "Activity", "url": "/activity/", "target": "cbm-activity"})
    # Server Administration (prds/server-admin-plan.md, SA5): the same team sees it.
    if settings.server_admin and is_member(user, settings.system_management_allowed_teams_list):
        apps.append({"title": "Server Administration", "url": "/servers/", "target": "cbm-servers"})
    # Central services (prds/central-services-plan.md): CRM administrators'
    # own way in, used to name the first central administrator (phase 2,
    # central/access.py). Every member's tile, the hand-off, is added by
    # _central_tile, which replaces this one. Read per request.
    if settings.central_services and user.get("isAdmin"):
        apps.append({"title": "Central services", "url": "/central/", "target": "cbm-central"})
    # The Ambassador Program (prds/Ambassador Program/ambassador-program-prd.md):
    # members log activities; the program team reviews. Read per request.
    if settings.ambassador_program and is_member(user, settings.ambassador_allowed_teams_list):
        apps.append({"title": "Ambassador Activity", "url": "/ambassador/", "target": "cbm-ambassador"})
    if settings.ambassador_program and is_member(user, settings.ambassador_review_teams_list):
        apps.append({"title": "Ambassador Review", "url": "/ambassador/review/",
                     "target": "cbm-ambassador-review"})
    # Chapter News (prds/home-page-plan.md § 6.2): its own page, shown only
    # to publishers. Read per request.
    if settings.chapter_news and is_member(user, settings.news_publish_allowed_teams_list):
        apps.append({"title": "Chapter News", "url": "/news/", "target": "cbm-news"})
    # System Settings — EspoCRM administrators only (ruling 1). Not team-gated:
    # this page can reconfigure the platform, so the smallest audience wins.
    if settings.setup_active and user.get("isAdmin"):
        apps.append({"title": "System Settings", "url": "/setup/", "target": "cbm-setup"})
    # User Administration — CRM administrators only (ruling U1). Read per request.
    if settings.user_admin and user.get("isAdmin"):
        apps.append({"title": "User Administration", "url": "/users/", "target": "cbm-users"})
    return apps


async def _campaign_calls_tile(user: dict[str, Any], settings: Settings) -> dict[str, str] | None:
    """*Campaign calls* for a caller outside the Marketing Admin Team (ruling
    114): shown when a Running call campaign names a team the user is in, which
    is the same split the Calls tab applies (``calls.may_call``). Read under the
    org-wide key — the campaigns are the chapter's data, not the caller's — and
    best-effort: no key, or a failing read, means no tile."""
    if not (settings.campaigns_active and settings.campaigns_calls):
        return None
    if is_member(user, settings.campaigns_allowed_teams_list):
        return None  # the Marketing Management tile already opens every tab
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    from campaigns import calls
    from core.espo import EspoClient

    client = EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)
    try:
        if await calls.may_call_any(client, user, settings):
            return {"title": "Campaign calls", "url": "/campaigns/#calls", "target": "cbm-campaigns"}
    except Exception as exc:  # noqa: BLE001 — a tile is never worth a failed sign-in
        log.warning("campaign calls tile skipped for %s: %s", user.get("userName"), exc)
    return None


async def _extra_tiles(payload: dict, user: dict[str, Any], settings: Settings) -> dict:
    """The tiles that need a CRM read; appended after the entitlement tiles."""
    tile = await _campaign_calls_tile(user, settings)
    if tile:
        payload["apps"].append(tile)
    two = await _central_tiles(settings)
    tile = await _central_tile(settings) if two is None else None
    if two is not None:
        # A CRM administrator's own way in opens the test copy as well.
        testing = any(t["target"] == "cbm-central" for t in two)
        payload["apps"] = [{**a, "title": _CENTRAL_TITLES["central"]} if a.get("url") == "/central/" else a
                           for a in payload["apps"] if not (testing and a.get("url") == "/central/")] + two
    if tile:
        # One Central services tile: the hand-off replaces the CRM
        # administrators' own way in where both would show.
        payload["apps"] = [a for a in payload["apps"] if a.get("url") != "/central/"]
        payload["apps"].append(tile)
    tile = await _resources_tile(settings)
    if tile:
        payload["apps"].append(tile)
    if practice_rules.active(settings):
        # A training system's practice mailbox (#156): every signed-in member's.
        payload["apps"].append({"title": "Practice Mailbox", "url": "/practicemail/",
                                "target": "cbm-practicemail"})
    mine = await _my_reports_tile(settings)
    if mine:
        payload["apps"].append(mine)
    return payload


async def _central_tile(settings: Settings) -> dict[str, str] | None:
    """Central services opened from this chapter's application (prds/central-services-plan.md
    CS7, phase 2): every signed-in member, while the connection is on, the
    chapter is enrolled and the central system offers the hand-off."""
    if not settings.central_reporting:
        return None
    try:
        from reporting import service as reporting
        from reporting.store import link_store

        store = link_store(settings)
        link = await store.get() if store is not None else None
        if reporting.can_open(settings, link):
            return {"title": "Central services", "url": "/reporting/open", "target": "cbm-central"}
    except Exception as exc:  # noqa: BLE001 — a tile never breaks the portal
        log.warning("central services tile: the link could not be read: %s", exc)
    return None


#: The two entries of the System Admin menu, by connection (#169, CM7).
_CENTRAL_TITLES = {"production": "Central services (Production)", "central": "Central services (Testing)"}


async def _central_tiles(settings: Settings) -> list[dict[str, str]] | None:
    """One way in to each central system while there are two
    (prds/169-central-modes-plan.md); None where there is one, as in every
    chapter. Each opens in a tab of its own."""
    try:
        from reporting import members
        from reporting import service as reporting
        from reporting.store import FIRST, PRODUCTION, link_store

        if not await members.in_effect(settings):
            return None
        out = []
        for connection, url, target in ((PRODUCTION, "/reporting/open?system=production", "cbm-central-production"),
                                        (FIRST, "/reporting/open", "cbm-central")):
            if reporting.can_open(settings, await link_store(settings, connection).get(), connection):
                out.append({"title": _CENTRAL_TITLES[connection], "url": url, "target": target})
        return out
    except Exception as exc:  # noqa: BLE001 — a tile never breaks the portal
        log.warning("central services tiles: the links could not be read: %s", exc)
        return None


async def _resources_tile(settings: Settings) -> dict[str, str] | None:
    """*Resources* (#158, RS8): every signed-in member's, while ``RESOURCES``
    is on and the central system offers them (API 1.7). It asks this chapter's
    own database only, so a central system that is down never slows the portal."""
    if not settings.resources:
        return None
    from resources.service import offered

    if await offered(settings):
        return {"title": "Resources", "url": "/resources/", "target": "cbm-resources"}
    return None


async def _my_reports_tile(settings: Settings) -> dict[str, str] | None:
    """*My reports* (central services, phase 5, CS18): every signed-in
    member's, while the connection is on and the central system offers a
    person's own reports (API 1.3)."""
    if not settings.central_reporting:
        return None
    try:
        from reporting import members

        if await members.any_connection(settings, members.connected):
            return {"title": "My reports", "url": "/reporting/reports/", "target": "cbm-reporting"}
    except Exception as exc:  # noqa: BLE001 — a tile never breaks the portal
        log.warning("my reports tile: the link could not be read: %s", exc)
    return None


def _home_sections(user: dict[str, Any], settings: Settings) -> list[str]:
    """The new home page's section frames this member is entitled to, in the
    plan's order (prds/home-page-plan.md § 4.1, ruling 2: one page that adapts
    by role). Chapter News is everyone's (phase 5, behind CHAPTER_NEWS); My
    Events (key ``today``) is everyone's, since any member may be registered
    for a chapter event; My clients is a mentor's; Reminders is a mentor's or
    a staff queue's.

    The figures (Doug's rulings of 12-13-26): where Analytics is on, the
    engine draws them, My Analytics (``mine``) for a member of the mentor
    team and Chapter Analytics (``analytics``) for everyone; each leaves the
    page when its read says the member has none. Where Analytics is off, the
    hand-written At the chapter (``chapter``) stays, for everyone."""
    mentoring = is_member(user, settings.session_mentor_allowed_teams_list)
    queues = any(
        is_member(user, teams)
        for teams in (
            settings.assign_allowed_teams_list,
            settings.mentor_admin_allowed_teams_list,
            settings.ops_allowed_teams_list,
            settings.session_partner_allowed_teams_list,
            settings.session_sponsor_allowed_teams_list,
        )
    )
    sections = []
    # Chapter News, first on the page (§ 4.1; decision 9 of the phases 5 to 7
    # prompt). Every member; the section hides itself where the CRM has no
    # Chapter News yet.
    if settings.chapter_news:
        sections.append("news")
    sections.append("today")
    # Reminders also holds the call campaigns that name a member's team
    # (ruling R6, 12-13-26: "Where you're needed" is a to-do), so every
    # member has the panel where campaign calls are on.
    calls = settings.campaigns_active and settings.campaigns_calls
    if mentoring or queues or calls:
        sections.append("needs")
    if mentoring:
        sections.append("clients")
    if not settings.analytics_active:
        sections.append("chapter")
    elif mentoring:
        # Only a mentor can have figures of their own (ruling R7), so the
        # panel is never drawn, even empty, for anyone else.
        sections.append("mine")
    # The events rail has its own frame (Doug, 11-18-26), shown where the
    # portal calendar is on.
    if settings.portal_calendar_active:
        sections.append("events")
    sections.append("pages")
    # The Analytics dashboard has its own panel at the end (phase 4,
    # answer 5); it self-gates, and the page hides the frame when it does
    # not come up for this member.
    if settings.analytics_active:
        sections.append("analytics")
    return sections


def _home_payload(user: dict[str, Any], request: Request, settings: Settings) -> dict:
    payload = _home_payload_v1(user, request, settings)
    # The new home page (HOME_V2, phase 1). Read per request; off, the page
    # renders exactly as before and only this flag is added.
    payload["homeV2"] = bool(settings.home_v2)
    if settings.home_v2:
        name = (user.get("name") or user["userName"]).strip()
        payload["home"] = {
            "firstName": name.split()[0] if name else user["userName"],
            "sections": _home_sections(user, settings),
            # The News section offers the digest opt-out only while the
            # weekly digest is on (phase 7).
            "newsDigest": bool(settings.chapter_news and settings.news_digest),
            # My settings in the menu under the member's name
            # (prds/member-settings-plan.md). Read per request.
            "memberSettings": bool(settings.member_settings),
            # The Training center in the same menu, above My settings
            # (prds/training-center-plan.md, decision 9). Read per request.
            "trainingCenter": bool(settings.training_courses and settings.training_center),
        }
        # The Calendar Reminders have a read of their own (#178); the page
        # asks for it only where there is something to read.
        from portal import calendar_meetings

        if calendar_meetings.applies(user, settings):
            payload["home"]["calendarReminders"] = True
    return payload


def _home_payload_v1(
    user: dict[str, Any], request: Request, settings: Settings
) -> dict:
    return {
        "user": {
            "userName": user["userName"],
            "name": user.get("name") or user["userName"],
            "isAdmin": bool(user.get("isAdmin")),
        },
        "directories": _directories_for(user, settings),
        "apps": _apps_for(user, settings),
        # My Profile: every signed-in member's own page (ruling MP7). The new
        # home page lists it in the menu under the member's name; the first
        # portal, which has no such menu, shows it as a tile.
        "myProfile": dict(MY_PROFILE),
        # The documentation site — every signed-in user gets it (the app user
        # guides live there). Empty setting => no link.
        "docsUrl": settings.docs_site_url or None,
        # True => the home page tries to render the analytics portal dashboard
        # (GET /analytics/api/portal; it self-gates, so non-analytics users just
        # get available:false and no dashboard shows). Phase D.
        "analyticsEnabled": settings.analytics_active,
        # True => the home page renders the events rail (F5) from
        # GET /api/portal/events and offers the member page. Per-request, so
        # /setup switches it without a restart.
        "eventsCalendar": settings.portal_calendar_active,
        "forms": _public_pages(request, settings),
    }


async def _birthdays(user: dict[str, Any], settings: Settings) -> Any:
    """What this sign-in should celebrate: the viewer's OWN birthday and/or
    today's other CBM members, for the "wish them a happy birthday" notice.
    Nothing for a person who still owes the terms: it names other members.

    Every signed-in member is in scope (CBM member = their ``CMentorProfile``,
    whatever team they're on) — a user with no member record simply has no own
    greeting, but still sees the announcement. The roster read is cached
    process-wide for the day, so this costs no CRM call per request; it never
    raises."""
    if terms.owes(settings, user):
        return None
    return await birthday_check.greetings_for(settings, user)


@router.post("/login")
async def login(body: LoginIn, request: Request) -> dict:
    settings = get_settings()
    try:
        # gate=False: any active internal user may sign in to the portal; what
        # they can DO is decided per app, per request (is_member).
        user = await authenticate(settings, body.username, body.password, gate=False)
    except AuthError as exc:
        # Audit: failed sign-ins were previously invisible (the staff front
        # door had no log at all). Username only — never the password.
        log.warning("portal login FAILED for %s: %s", body.username, exc)
        raise HTTPException(status_code=401, detail=str(exc))
    user = await terms.at_sign_in(settings, user)
    set_session(request, user)
    log.info("portal login ok: %s (admin=%s)", user["userName"], user.get("isAdmin"))
    payload = await _extra_tiles(_home_payload(user, request, settings), user, settings)
    payload["birthdays"] = await _birthdays(user, settings)
    return payload


@router.post("/forgot-password")
async def forgot_password(body: ForgotPasswordIn, request: Request,
                          background: BackgroundTasks) -> dict:
    """Email the user a CRM password-reset link (EspoCRM's own recovery flow).

    Unauthenticated by nature; the CRM does the matching, throttling, and the
    email itself. Failures come back as a readable ``detail`` string (exact
    messages per the project error policy — the CRM's own login page reports
    not-found the same way).
    """
    settings = get_settings()
    from passwords import service as app_passwords

    if app_passwords.enabled(settings):
        # The application's own link (prds/crm-email-elimination-plan.md):
        # the same answer whether or not the sign-in exists, and the work done
        # after the answer has gone.
        background.add_task(app_passwords.forgot_in_background,
                            getattr(request.app.state, "password_store", None), settings,
                            body.username.strip(), body.emailAddress.strip())
        return {"status": "ok", "message": app_passwords.FORGOT_SENT}
    try:
        await request_password_reset(
            settings, body.username.strip(), body.emailAddress.strip()
        )
    except AuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "status": "ok",
        "message": (
            "A password reset email is on its way. Follow the link in it to "
            "choose a new password, then come back here to sign in."
        ),
    }


@router.get("/session")
async def session(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    # Re-read team/role membership from the CRM on every session restore: the
    # cookie caches teams at login time, so without this a team granted (or
    # removed) in the CRM never showed until the user signed out and back in.
    # The refreshed session is re-saved, so the staff apps' per-request gates
    # see the same up-to-date membership.
    try:
        user = await refresh_membership(settings, user)
    except AuthError as exc:
        clear_session(request)
        raise HTTPException(status_code=401, detail=str(exc))
    set_session(request, user)
    payload = await _extra_tiles(_home_payload(user, request, settings), user, settings)
    payload["birthdays"] = await _birthdays(user, settings)
    return payload


@router.get("/attention")
async def attention(request: Request) -> dict:
    """Per-app counts of items awaiting processing — the portal tile badges
    (Doug's request 2026-07-26). Definitions live in :mod:`core.attention`;
    CRM counts run AS THE SIGNED-IN USER (their ACL = what each app will show
    them) and only for the apps their teams entitle them to, so the badge set
    mirrors the tile set. Best-effort throughout: a failing count is omitted
    (no badge), never an error the home page must handle."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    items = await _attention_items(request, user, get_settings())
    return {"items": [{k: v for k, v in i.items() if k != "queue"} for i in items]}


async def _attention_items(request: Request, user: dict[str, Any],
                           settings: Settings) -> list[dict[str, Any]]:
    """The staff queue counts this member's teams entitle them to: the bar's
    badges on today's page, the purple Staff rows of Needs you on the new
    one (HOME_V2, phase 3). Ruling 3 holds here: the waiting-clients count
    is Client Administration's alone."""
    wanted: list[attn.AttentionType] = []
    if is_member(user, settings.assign_allowed_teams_list, settings.assign_allowed_roles_list):
        wanted.append(attn.ENGAGEMENTS)
    if is_member(user, settings.mentor_admin_allowed_teams_list):
        wanted.append(attn.MENTORS)
    if is_member(user, settings.session_partner_allowed_teams_list):
        wanted.append(attn.PARTNERS)
    if is_member(user, settings.session_sponsor_allowed_teams_list):
        wanted.append(attn.FUNDERS)

    items: list[dict[str, Any]] = []
    if wanted:
        client = client_for(settings, user)

        async def one(t: attn.AttentionType) -> dict[str, Any] | None:
            try:
                return {"queue": t.key, "url": t.app_url, "count": await attn.crm_count(client, t),
                        "label": t.label}
            except Exception as exc:  # noqa: BLE001 — a badge never breaks the portal
                log.warning("attention count failed (%s) for %s: %s",
                            t.key, user.get("userName"), exc)
                return None

        items.extend(r for r in await asyncio.gather(*(one(t) for t in wanted)) if r)

    # Login faults (mentor login integrity plan § 4.2, step 4b): open faults
    # nobody has acknowledged, as a second badge on the Mentor Administration
    # tile beside its new-applications count.
    if settings.integrity_digest and is_member(user, settings.mentor_admin_allowed_teams_list):
        try:
            from integrity.store import get_store as integrity_store

            fstore = integrity_store(settings)
            if fstore is not None:
                items.append({"queue": "faults", "url": attn.MENTORS.app_url, "kind": "fault",
                              "count": await fstore.open_count(),
                              "label": "Login faults to look at"})
        except Exception as exc:  # noqa: BLE001 — a badge never breaks the portal
            log.warning("attention count failed (login faults) for %s: %s",
                        user.get("userName"), exc)

    # Feedback to follow up (feedback surveys, phases 8 and 9, decision 4):
    # the Mentor Administration Team's mentoring and evaluation responses,
    # the Marketing Admin Team's event responses. The row opens the oldest.
    if settings.feedback_surveys:
        items.extend(await _feedback_items(user, settings))

    # Ambassador follow-ups (prds/Ambassador Program/ambassador-program-prd.md
    # § 5.1): the program team's open requests; the row opens the oldest.
    if settings.ambassador_program and is_member(user, settings.ambassador_review_teams_list):
        items.extend(await _ambassador_items(settings, user))

    store = getattr(request.app.state, "submission_store", None)
    if store is not None and is_member(user, settings.ops_allowed_teams_list):
        try:
            items.append({"queue": "ops", "url": attn.OPS_APP_URL,
                          "count": await store.open_review_count(),
                          "label": attn.OPS_LABEL})
        except Exception as exc:  # noqa: BLE001
            log.warning("attention count failed (ops) for %s: %s",
                        user.get("userName"), exc)
    return items


async def _ambassador_items(settings: Settings, user: dict[str, Any]) -> list[dict[str, Any]]:
    """The "Ambassador follow-up" row and the "Success stories to read" row
    (topic 172 item 3), read under the org-wide key (the
    program team's role reads every activity; the key spares a 403 for a
    team whose role is not granted yet). Best-effort."""
    from ambassador import service as amb

    try:
        client = amb.key_client(settings)
        if client is None or not await amb.available(client):
            return []
        follow_up, story = await amb.oldest_follow_up(client), await amb.oldest_story(client)
    except Exception as exc:  # noqa: BLE001 — a row never breaks the portal
        log.warning("attention count failed (ambassador) for %s: %s", user.get("userName"), exc)
        return []
    out: list[dict[str, Any]] = []
    if follow_up:
        out.append({"queue": "ambassador", "url": f"/ambassador/review/?activity={follow_up['id']}",
                    "kind": "ambassador", "count": follow_up["total"], "label": "Ambassador follow-up"})
    if story:
        out.append({"queue": "ambassador-stories", "url": f"/ambassador/review/?activity={story['id']}",
                    "kind": "ambassador", "count": story["total"], "label": "Success stories to read"})
    return out


async def _feedback_items(user: dict[str, Any], settings: Settings) -> list[dict[str, Any]]:
    from feedback import config as fb_cfg
    from feedback import views as fb_views
    from feedback.alerts import response_path

    groups = []
    if is_member(user, settings.mentor_admin_allowed_teams_list):
        groups.append(("feedback", (fb_cfg.SURVEY_MENTORING, fb_cfg.SURVEY_EVALUATION)))
    if is_member(user, settings.ops_allowed_teams_list):
        groups.append(("feedback-events", (fb_cfg.SURVEY_EVENT,)))
    out: list[dict[str, Any]] = []
    if not groups:
        return out
    client = client_for(settings, user)
    for queue, keys in groups:
        try:
            count, oldest = await fb_views.oldest_open(client, keys)
        except Exception as exc:  # noqa: BLE001 — a row never breaks the portal
            log.warning("attention count failed (feedback) for %s: %s",
                        user.get("userName"), exc)
            continue
        if count and oldest:
            url = response_path(oldest)
            out.append({"queue": queue, "url": url, "kind": "feedback", "count": count,
                        "label": "Feedback to follow up"})
    return out


async def _queue_ids(request: Request, user: dict[str, Any], settings: Settings,
                     queue: str) -> Optional[set[str]]:
    """The id of everything waiting in one staff queue of
    :func:`_attention_items`, read as the count is; None when this member has
    no such queue."""
    mentor_admin = is_member(user, settings.mentor_admin_allowed_teams_list)
    crm = {
        attn.ENGAGEMENTS.key: is_member(user, settings.assign_allowed_teams_list,
                                        settings.assign_allowed_roles_list),
        attn.MENTORS.key: mentor_admin,
        attn.PARTNERS.key: is_member(user, settings.session_partner_allowed_teams_list),
        attn.FUNDERS.key: is_member(user, settings.session_sponsor_allowed_teams_list),
    }
    for t in attn.CRM_TYPES:
        if queue == t.key:
            return await attn.record_ids(client_for(settings, user), t.entity, t.where) if crm[queue] else None
    if queue == "faults" and settings.integrity_digest and mentor_admin:
        from integrity.store import get_store as integrity_store

        fstore = integrity_store(settings)
        if fstore is not None:
            return {str(f["id"]) for f in await fstore.open_faults() if not f.get("ack_at")}
    if queue in ("feedback", "feedback-events") and settings.feedback_surveys:
        from feedback import config as fb_cfg

        mine = mentor_admin if queue == "feedback" else is_member(user, settings.ops_allowed_teams_list)
        keys = ([fb_cfg.SURVEY_MENTORING, fb_cfg.SURVEY_EVALUATION] if queue == "feedback"
                else [fb_cfg.SURVEY_EVENT])
        if mine:
            # The conditions of feedback.views.oldest_open, which counts them.
            return await attn.record_ids(client_for(settings, user), fb_cfg.ENTITY, [
                {"type": "isTrue", "attribute": "needsFollowUp"},
                {"type": "isFalse", "attribute": "followUpDone"},
                {"type": "in", "attribute": "surveyKey", "value": keys}])
    if queue in ("ambassador", "ambassador-stories") and settings.ambassador_program and is_member(
            user, settings.ambassador_review_teams_list):
        from ambassador import config as amb_cfg
        from ambassador import service as amb

        client = amb.key_client(settings)
        if client is not None:
            # The conditions the counts are read with.
            return await attn.record_ids(client, amb_cfg.ACTIVITY, amb.OPEN_FOLLOW_UPS
                                         if queue == "ambassador" else amb.OPEN_STORIES)
    if queue == "ops" and is_member(user, settings.ops_allowed_teams_list):
        store = getattr(request.app.state, "submission_store", None)
        if store is not None:
            return {str(r["id"]) for r in await store.list_open_review(limit=100_000)}
    return None


# --- the new home page: Today and My clients (HOME_V2, phase 2) ---------------

#: How far ahead the Today section's "Coming up" line looks, plus a day's
#: margin for every UTC offset; the browser picks the member's own days.
HOME_SESSION_DAYS_AHEAD = 8


def _home_client_name(row: dict[str, Any]) -> str:
    """The name a mentor knows the client by: the company, else the client
    profile, else the engagement's own name."""
    return row.get("company") or row.get("client") or row.get("name") or "(unnamed)"


def _home_mentoring(result: dict[str, Any]) -> dict[str, Any]:
    """Client Management's own list (``sessions.service.list_records``, read
    as the member) cut down to what Today and My clients show.

    My clients: the engagements in an active status (``ACTIVE_CLIENT_STATUSES``,
    Doug's ruling 2026-09-29; phase 2 question 1, option A), each marked
    ``coMentor`` when its mentor is not the member's own profile. Today: every
    Scheduled session of any of the member's engagements, from 36 hours ago to
    ``HOME_SESSION_DAYS_AHEAD`` days ahead, as UTC stamps; the browser decides
    which fall on the member's today. The next session per client comes from
    those same sessions, never ``CEngagement.nextSessionDateTime``."""
    from datetime import datetime, timedelta, timezone

    from assignments.service import ACTIVE_CLIENT_STATUSES

    if result.get("profileChoice", {}).get("blocked"):
        return {"profile": "blocked", "clients": [], "sessions": []}
    if result.get("profileFound") is False:
        return {"profile": "none", "clients": [], "sessions": []}
    own = result.get("profileId")
    until = (datetime.now(timezone.utc) + timedelta(days=HOME_SESSION_DAYS_AHEAD)).strftime(
        "%Y-%m-%d %H:%M:%S")
    clients: list[dict[str, Any]] = []
    sessions: list[dict[str, Any]] = []
    for row in result.get("records") or []:
        name = _home_client_name(row)
        scheduled = [s for s in row.get("upcomingSessions") or [] if s.get("status") == "Scheduled"]
        for s in scheduled:
            if (s.get("dateStart") or "") <= until:
                sessions.append({**s, "recordId": row["id"], "client": name})
        if row.get("status") in ACTIVE_CLIENT_STATUSES:
            clients.append({
                "id": row["id"],
                "name": name,
                "status": row.get("status"),
                "lastContact": row.get("lastContact"),
                "assignedDate": row.get("engagementAssignedDate"),
                "cadence": row.get("meetingCadence"),
                "coMentor": bool(own and row.get("mentorId") and row["mentorId"] != own),
                "sessions": [s.get("dateStart") for s in scheduled if s.get("dateStart")],
            })
    sessions.sort(key=lambda s: s.get("dateStart") or "")
    return {"profile": "found", "clients": clients, "sessions": sessions}


@router.get("/home/mentoring")
async def home_mentoring(request: Request, fresh: bool = False) -> dict:
    """Today and My clients for the new home page (prds/home-page-plan.md
    § 4.1; phase 2 question 5, option A). One call of Client Management's own
    list, as the member: their token, their ACL, owned and co-mentored. Not
    there while ``HOME_V2`` is off; refused to a member outside the mentor
    team, whose page draws neither section. ``fresh`` is a member coming back
    to the open page: the read kept for a few seconds is not used."""
    settings = get_settings()
    if not settings.home_v2:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if not is_member(user, settings.session_mentor_allowed_teams_list):
        raise HTTPException(status_code=403, detail="Your clients show here for members of the mentor team.")
    from core.espo import EspoError

    try:
        result = await _member_records(request, settings, user, fresh=fresh)
    except EspoError as exc:
        log.warning("home mentoring read failed for %s: %s", user.get("userName"), exc)
        raise HTTPException(status_code=502, detail="Your clients could not be read from the CRM just now.")
    return _home_mentoring(result)


#: How long one member's Client Management list is shared between the home
#: page's two reads (Today and My clients, and Needs you), which the page
#: starts together. Short: a sign-in, not a cache.
HOME_SHARED_READ_SECONDS = 20


async def _member_records(request: Request, settings: Settings,
                          user: dict[str, Any], *, fresh: bool = False) -> dict[str, Any]:
    """Client Management's own list for this member, read once and shared
    by the home page's two reads (phase 3, answer 8: Needs you adds no
    second engagement read). Kept on the application per sign-in token for
    ``HOME_SHARED_READ_SECONDS``; a failed read is never kept."""
    import time

    from sessions import service as sessions_service
    from sessions.config import MENTOR

    memo = request.app.state.__dict__.setdefault("home_shared_reads", {})
    now = time.monotonic()
    for k in [k for k, (at, _) in memo.items() if now - at > HOME_SHARED_READ_SECONDS]:
        memo.pop(k, None)
    key = (user.get("userId"), user.get("token"))
    hit = None if fresh else memo.get(key)
    if hit is None:
        task = asyncio.ensure_future(
            sessions_service.list_records(MENTOR, client_for(settings, user), user))
        memo[key] = hit = (now, task)
    try:
        return await asyncio.shield(hit[1])
    except Exception:
        memo.pop(key, None)
        raise


# --- the new home page: Needs you (HOME_V2, phase 3) --------------------------

#: How far back the Completed-session read looks (the Notes kind's window,
#: the widest of the two session kinds).
HOME_SESSION_DAYS_BACK = 30


async def _needs_sessions(settings: Settings, user: dict[str, Any], names: dict[str, str], now,
                          *, notes_days: int = HOME_SESSION_DAYS_BACK,
                          summaries: bool = True, most: int = 200) -> list[dict[str, Any]]:
    """The Notes and Summary rows: one read of the member's Completed
    sessions of the last ``notes_days`` days, kept to their own
    engagements (an administrator's read would return everyone's)."""
    from datetime import timedelta

    from portal import needs
    from sessions.config import AI_SUMMARY_FIELD

    if not names:
        return []
    client = client_for(settings, user)
    try:
        fields = await client.metadata("entityDefs.CSession.fields") or {}
    except Exception:  # noqa: BLE001 — no summary field known: Notes only
        fields = {}
    summary = AI_SUMMARY_FIELD if isinstance(fields, dict) and AI_SUMMARY_FIELD in fields else None
    since = (now - timedelta(days=notes_days)).strftime("%Y-%m-%d %H:%M:%S")
    select = "name,status,sessionType,dateStart,engagementId,sessionNotes,nextSteps" + (f",{summary}" if summary else "")
    mine: list[dict[str, Any]] = []
    for offset in range(0, most, 200):
        data = await client.list(
            "CSession",
            select=select,
            where=[{"type": "equals", "attribute": "status", "value": "Completed"},
                   {"type": "after", "attribute": "dateStart", "value": since}],
            order_by="dateStart",
            order="desc",
            max_size=200,
            **({"offset": offset} if offset else {}),
        )
        page = data.get("list") or []
        mine.extend(s for s in page if s.get("engagementId") in names)
        if len(page) < 200:
            break
    return needs.session_items(mine, names, now, summary_field=summary, notes_days=notes_days,
                               summaries=summaries)


#: How many record ids one Overdue session read names (an ``in`` filter
#: travels in the query string), and the page size it reads at.
OVERDUE_IDS_PER_READ = 40
OVERDUE_PAGE = 200


async def _overdue_managed(client: Any, profile_id: str, cfg: Any) -> dict[str, dict[str, str]]:
    """The partner or funder records this profile manages or co-manages,
    as record id → ``{"name", "slug"}``. The co-managed link is
    feature-detected: a CRM without it answers with the managed ones."""
    from core.espo import EspoError

    out: dict[str, dict[str, str]] = {}
    for link in (cfg.manager_owned_link, cfg.manager_comentor_link):
        if not link:
            continue
        try:
            data = await client.list_related("CMentorProfile", profile_id, link,
                                             select="name", max_size=OVERDUE_PAGE)
        except EspoError as exc:
            if link == cfg.manager_owned_link:
                raise
            log.debug("overdue: %s not readable: %s", link, exc)
            continue
        for r in data.get("list") or []:
            if r.get("id"):
                out[r["id"]] = {"name": r.get("name") or "(unnamed)", "slug": cfg.slug}
    return out


async def _overdue_sessions(client: Any, cfg: Any, records: dict[str, dict[str, str]],
                            now) -> list[dict[str, Any]]:
    """Every Scheduled session that started before now on these records,
    each marked with its ``recordId``. No look-back limit (answer B), so it
    pages; the rule in :func:`portal.needs.overdue_items` decides the rest."""
    fk = cfg.session_parent_fk
    ids = sorted(records)
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    out: list[dict[str, Any]] = []
    for i in range(0, len(ids), OVERDUE_IDS_PER_READ):
        chunk = ids[i:i + OVERDUE_IDS_PER_READ]
        offset = 0
        while True:
            data = await client.list(
                "CSession",
                select=f"name,status,sessionType,dateStart,dateEnd,{fk}",
                where=[{"type": "equals", "attribute": "status", "value": "Scheduled"},
                       {"type": "before", "attribute": "dateStart", "value": stamp},
                       {"type": "in", "attribute": fk, "value": chunk}],
                order_by="dateStart", order="asc",
                max_size=OVERDUE_PAGE, offset=offset,
            )
            page = data.get("list") or []
            out.extend({**s, "recordId": s.get(fk)} for s in page if s.get(fk) in records)
            if len(page) < OVERDUE_PAGE:
                break
            offset += OVERDUE_PAGE
    return out


async def _needs_overdue(request: Request, settings: Settings, user: dict[str, Any],
                         now, failed) -> list[dict[str, Any]]:
    """The Overdue rows (``HOME_OVERDUE_SESSIONS``; Doug's answers 12-07-26):
    Scheduled sessions past their end on the client, partner and funder
    records the member manages or co-manages, each application read only
    for a member of its team. Clients come from Client Management's own
    list, shared with the other two reads; every engagement counts, not only
    the active ones My clients shows. Each application fails on its own and
    is named ``overdue-<slug>`` in ``unavailable``."""
    from portal import needs
    from sessions import service as sessions_service
    from sessions.config import MENTOR, PARTNER, SPONSOR

    client = client_for(settings, user)
    sessions: list[dict[str, Any]] = []
    records: dict[str, dict[str, str]] = {}

    if is_member(user, settings.session_mentor_allowed_teams_list):
        try:
            result = await _member_records(request, settings, user)
            mine = {r["id"]: {"name": _home_client_name(r), "slug": MENTOR.slug}
                    for r in result.get("records") or [] if r.get("id")}
            sessions += await _overdue_sessions(client, MENTOR, mine, now)
            records.update(mine)
        except Exception as exc:  # noqa: BLE001 — this application only
            failed(f"overdue-{MENTOR.slug}", exc)

    managed = [cfg for cfg, attr in ((PARTNER, "session_partner_allowed_teams_list"),
                                     (SPONSOR, "session_sponsor_allowed_teams_list"))
               if is_member(user, getattr(settings, attr))]
    if managed:
        try:
            profile_id, _ = await sessions_service.resolve_manager_profile_detail(
                client, user.get("userId") or "")
        except Exception as exc:  # noqa: BLE001
            for cfg in managed:
                failed(f"overdue-{cfg.slug}", exc)
            profile_id, managed = None, []
        for cfg in managed if profile_id else []:
            try:
                mine = await _overdue_managed(client, profile_id, cfg)
                sessions += await _overdue_sessions(client, cfg, mine, now)
                records.update(mine)
            except Exception as exc:  # noqa: BLE001
                failed(f"overdue-{cfg.slug}", exc)

    return needs.overdue_items(sessions, records, now)


async def _needs_email(settings: Settings, user: dict[str, Any]) -> tuple[list[dict[str, Any]], Optional[int]]:
    """The Email rows and the My Email badge's unread count, from ONE run
    of My Email's own inbox (answer 3). Nothing where My Email is not open
    to this member."""
    from datetime import datetime, timezone

    from comms import service as comms_service
    from myemail import service as myemail_service
    from portal import needs

    if not settings.gmail_sync or not any(
        is_member(user, getattr(settings, attr))
        for attr in ("session_mentor_allowed_teams_list",
                     "session_partner_allowed_teams_list",
                     "session_sponsor_allowed_teams_list")):
        return [], None
    store = comms_service.get_store(settings)
    if store is None:
        return [], None
    data = await myemail_service.build_inbox(settings, client_for(settings, user), store, user)
    convs = data.get("conversations") or []
    unread = sum(1 for c in convs if c.get("unread"))
    return needs.email_items(convs, datetime.now(timezone.utc)), unread


async def _needs_feedback(settings: Settings, user: dict[str, Any], names: dict[str, str],
                          now: Any, *, days: Optional[int] = None,
                          unread: Any = None) -> list[dict[str, Any]]:
    """The mentor's own unopened feedback answers (ruling FS7,
    prds/feedback-send-plan.md): the Survey Responses about the engagements
    the home page already lists for them, received in the last 30 days, that
    they have neither opened nor dismissed. Read as the member; only the
    engagements in ``names``, so a staff member who is also a mentor is told
    about their own clients' answers and nobody else's. Nothing while
    feedback surveys are off or the application has no database. ``days``
    replaces the 30. ``unread``, given, is told of a failed read of what they
    have opened, and every answer is listed."""
    from datetime import timedelta

    from feedback import config as fb_cfg
    from feedback import runtime as fb_runtime
    from portal import needs

    if not settings.feedback_surveys or not names:
        return []
    store = fb_runtime.feedback_store(settings)
    if store is None:
        return []
    since = (now - timedelta(days=days or fb_cfg.NEW_FEEDBACK_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    client = client_for(settings, user)
    rows: list[dict[str, Any]] = []
    ids = sorted(names)
    for start in range(0, len(ids), 100):
        page = await client.list(fb_cfg.ENTITY, where=[
            {"type": "in", "attribute": "engagementId", "value": ids[start:start + 100]},
            {"type": "after", "attribute": "submittedAt", "value": since},
        ], select="id,engagementId,contactName,surveyKey,submittedAt", max_size=200)
        rows += page.get("list", [])
    try:
        seen = await store.seen(user.get("userId") or "", [r["id"] for r in rows if r.get("id")])
    except Exception as exc:  # noqa: BLE001 — shown twice beats missed
        if unread is None:
            raise
        unread("feedback", exc)
        seen = set()
    return needs.feedback_items([r for r in rows if r.get("id") not in seen], names, now)


@router.post("/home/feedback/dismiss")
async def home_feedback_dismiss(request: Request) -> dict:
    """Dismiss one "New feedback from …" Reminder for this member, on every
    computer (UI-19, ruling FS7). The answer itself is untouched."""
    settings = get_settings()
    if not settings.home_v2 or not settings.feedback_surveys:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    try:
        body = await request.json()
    except ValueError:
        body = None
    key = str((body or {}).get("key") or "") if isinstance(body, dict) else ""
    if not key.startswith("feedback:") or len(key) > 60 or not key[9:].strip():
        raise HTTPException(status_code=400, detail="This reminder cannot be dismissed. Reload the page.")
    from feedback import runtime as fb_runtime

    store = fb_runtime.feedback_store(settings)
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Reminders cannot be dismissed on this application: it has no database. Tell a staff "
            "administrator."))
    await store.mark_seen(user.get("userId") or "", key[9:].strip(), "dismissed")
    return {"dismissed": key}


@router.get("/home/needs")
async def home_needs(request: Request) -> dict:
    """Needs you for the new home page (prds/home-page-plan.md § 4.2; phase 3,
    answer 8: its own read, so a failure here never takes Today down). Every
    kind is read as the member and fails on its own: a kind whose read fails
    is left out with a logged warning, and named in ``unavailable``.

    ``items``: the rows, most urgent first (``portal.needs.ordered``).
    ``unreadTotal``: My Email's unread count from the same inbox run, so the
    page badges My Email without a second run; null when not read.

    With ``HOME_REMINDER_RULES`` on (prds/164-dismiss-reminders-plan.md) the
    types, their days and the contact rules come from
    ``portal/reminder_rules.py``, every row carries its Dismiss, and what the
    member dismissed is left out. A read of the dismissals that fails shows
    every row and says so in ``dismissalsUnread``."""
    from datetime import datetime, timezone

    from portal import needs, reminder_rules

    settings = get_settings()
    if not settings.home_v2:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    now = datetime.now(timezone.utc)
    items: list[dict[str, Any]] = []
    unavailable: list[str] = []
    rules = reminder_rules.current(settings) if settings.home_reminder_rules else None
    unread_dismissals: list[str] = []

    def failed(kind: str, exc: BaseException) -> None:
        log.warning("needs you: %s failed for %s: %s", kind, user.get("userName"), exc)
        unavailable.append(kind)

    def not_read(store: str, exc: BaseException) -> None:
        log.warning("needs you: dismissed %s reminders not read for %s: %s", store, user.get("userName"), exc)
        unread_dismissals.append(store)

    def shows(*types: str) -> bool:
        return rules is None or any(rules.on(t) for t in types)

    async def mentoring() -> None:
        if not is_member(user, settings.session_mentor_allowed_teams_list):
            return
        try:
            records = await _member_records(request, settings, user)
            mine = _home_mentoring(records)
        except Exception as exc:  # noqa: BLE001 — this kind only
            failed("clients", exc)
            return
        clients = mine["clients"]
        if rules is None:
            items.extend(needs.no_contact_items(clients, now, settings.home_no_contact_days))
            items.extend(needs.new_items(clients, now))
        else:
            if rules.on("client"):
                items.extend(needs.contact_items(clients, now, rules.contact["client"]))
            if rules.on("new"):
                items.extend(needs.new_items(clients, now, rules.days["new"]))
        names = {c["id"]: c["name"] for c in clients}
        try:
            if rules is None:
                items.extend(await _needs_sessions(settings, user, names, now))
            elif rules.on("notes"):
                items.extend(await _needs_sessions(settings, user, names, now, summaries=False,
                                                   notes_days=rules.days["notes"], most=2000))
        except Exception as exc:  # noqa: BLE001
            failed("sessions", exc)
        try:
            # Every engagement the member has, closed ones too: the closing
            # survey is answered after the engagement leaves My clients.
            every = {r["id"]: _home_client_name(r) for r in records.get("records") or []
                     if r.get("id")} if mine.get("profile") not in ("blocked", "none") else {}
            if rules is None:
                items.extend(await _needs_feedback(settings, user, every, now))
            elif rules.on("feedback"):
                items.extend(await _needs_feedback(settings, user, every, now,
                                                   days=rules.days["feedback"], unread=not_read))
        except Exception as exc:  # noqa: BLE001 — this kind only
            failed("feedback", exc)

    async def email() -> Optional[int]:
        try:
            rows, unread = await _needs_email(settings, user)
        except Exception as exc:  # noqa: BLE001
            if rules is None:
                failed("email", exc)
            else:   # only My Email's count is missing, and no Reminder
                log.warning("needs you: unread count failed for %s: %s", user.get("userName"), exc)
            return None
        if rules is None:      # ruling DR3: the count stays, the rows go
            items.extend(rows)
        return unread

    async def staff() -> None:
        if not shows("staff"):
            return
        try:
            items.extend(needs.staff_items(await _attention_items(request, user, settings)))
        except Exception as exc:  # noqa: BLE001
            failed("staff", exc)

    async def training() -> None:
        # TR6: the courses due, by the reminder's own rule. Off with the
        # switch, and quiet where the application has no database.
        if not settings.training_courses or not shows("course"):
            return
        try:
            from courses import service as course_service
            from courses.store import course_store

            store = course_store(settings)
            if store is None:
                return
            uid = user.get("userId") or ""
            completions = await store.completions(uid)
            try:
                gone = await store.dismissals(uid)
            except Exception as exc:  # noqa: BLE001
                if rules is None:
                    raise
                not_read("course", exc)
                gone = []
            due = course_service.due_courses(user, settings, completions, gone)
            items.extend(needs.course_items(due))
        except Exception as exc:  # noqa: BLE001
            failed("courses", exc)

    async def overdue() -> None:
        if settings.home_overdue_sessions if rules is None else rules.on("overdue"):
            items.extend(await _needs_overdue(request, settings, user, now, failed))

    async def reports() -> None:
        # Central services (phase 5): the member's report Reminders. Off with
        # the connection; quiet where the chapter is not connected.
        if not settings.central_reporting or not shows("reportq", "report"):
            return
        try:
            from reporting import members
            from reporting.store import dismissal_store, link_store

            gone = dismissal_store(settings)
            if rules is not None and gone is not None:
                gone = _TolerantKeys(gone, not_read)
            if await members.in_effect(settings):   # Production and Testing (#169)
                rows, wrong = await members.reminders_in_both(settings, gone, user, now=now)
                for exc in wrong:
                    failed("reports", exc)
            else:
                rows = await members.reminders(settings, link_store(settings), gone, user, now=now)
            items.extend(needs.report_items(r for r in rows if shows(r["kind"])))
        except Exception as exc:  # noqa: BLE001 — this kind only
            failed("reports", exc)

    async def calls() -> None:
        # Ruling R6 (12-13-26): "Where you're needed" is a to-do, so its rows
        # are Reminders. The same rows, links and counting the At the chapter
        # panel had (:func:`_asks`, ``campaigns.calls``).
        if not (settings.campaigns_active and settings.campaigns_calls) or not shows("calls"):
            return
        org = _org_client(settings)
        if org is None:
            return
        try:
            items.extend(needs.call_items(await _asks(request, settings, user, org)))
        except Exception as exc:  # noqa: BLE001 — this kind only
            failed("calls", exc)

    async def declined() -> None:
        # Ruling D6 (12-13-26): the Client Administration team's clients whose
        # assignment a mentor declined, not yet reassigned. Nothing on a CRM
        # without the decline record type.
        if not shows("declined") or not is_member(user, settings.assign_allowed_teams_list,
                                                  settings.assign_allowed_roles_list):
            return
        try:
            from core import assignment_declines

            rows = await assignment_declines.waiting(client_for(settings, user), _org_client(settings))
            items.extend(needs.declined_items(rows, now))
        except Exception as exc:  # noqa: BLE001 — this kind only
            failed("declined", exc)

    async def templates() -> None:
        # RT7 (#179): drafts of email templates waiting for this member, and
        # their own once decided.
        if not shows("review", "reviewed", "wording"):
            return
        try:
            from comms import template_reminders

            rows = await template_reminders.rows(settings, user)
            items.extend(needs.template_items([r for r in rows if shows(r["kind"])], now))
        except Exception as exc:  # noqa: BLE001 — this kind only
            failed("templates", exc)

    async def managed(kind: str, teams: list[str]) -> None:
        # Ruling DR22: the partners and the funders this member manages.
        if rules is None or not rules.on(kind) or not is_member(user, teams):
            return
        try:
            from portal import managed_contacts

            items.extend(await managed_contacts.items_for(
                kind, client_for(settings, user), _org_client(settings), user, now, rules.contact[kind]))
        except Exception as exc:  # noqa: BLE001 — this kind only
            failed(f"contact-{kind}", exc)

    _, unread, *_ = await asyncio.gather(
        mentoring(), email(), staff(), training(), overdue(), reports(), calls(), declined(),
        templates(), managed("partner", settings.session_partner_allowed_teams_list),
        managed("funder", settings.session_sponsor_allowed_teams_list))
    if rules is None:
        return {"items": needs.ordered(needs.without_keys(items)), "unreadTotal": unread,
                "unavailable": sorted(unavailable)}
    items = await _not_dismissed(request, settings, user, items, not_read)
    return {"items": needs.ordered(needs.dismissible(items)), "unreadTotal": unread,
            "unavailable": sorted(unavailable), "dismissalsUnread": bool(unread_dismissals)}


@router.get("/home/needs/calendar")
async def home_needs_calendar(request: Request) -> dict:
    """The Calendar Reminders (#178; ``portal/calendar_meetings.py``): the
    member's own coming meetings in Google Calendar that have no session. A
    read of its own, so Reminders never waits for Google. 404 while
    CALENDAR_REMINDERS, or a setting it needs, is off.

    ``items`` and ``dismissalsUnread`` as in :func:`home_needs`; ``after``
    names the kinds these rows come after; ``unavailable`` is ``["calendar"]``
    when something could not be read. Nothing but the kind of a failure is
    logged."""
    from datetime import datetime, timezone

    from portal import calendar_meetings, needs
    from sessions.service import calendar_tie_on

    settings = get_settings()
    if not calendar_tie_on():
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    unread: list[str] = []
    answer: dict[str, Any] = {"items": [], "after": needs.ranked_before("calendar"), "unavailable": [],
                              "dismissalsUnread": False}
    if not calendar_meetings.applies(user, settings):
        return answer
    uid = user.get("userId") or ""
    if not await calendar_meetings.wanted(getattr(request.app.state, "submission_store", None), uid):
        calendar_meetings.forget(uid)
        return answer

    def not_read(store: str, exc: BaseException) -> None:
        log.warning("calendar meetings: dismissed reminders not read: %s", type(exc).__name__)
        unread.append(store)

    try:
        items, whole = await calendar_meetings.find(
            settings, user, client_for(settings, user), datetime.now(timezone.utc),
            lambda: _member_records(request, settings, user))
    except Exception as exc:  # noqa: BLE001 — these rows only; an entry may be in the words
        log.warning("calendar meetings: not read: %s %s", type(exc).__name__, getattr(exc, "kind", ""))
        return {**answer, "unavailable": ["calendar"]}
    items = await _not_dismissed(request, settings, user, items, not_read)
    return {**answer, "items": needs.ordered(needs.dismissible(items)),
            "unavailable": [] if whole else ["calendar"], "dismissalsUnread": bool(unread)}


# --- dismissing a Reminder (HOME_REMINDER_RULES; #164) ------------------------


class _TolerantKeys:
    """The report Reminders' dismissals, answering none when they cannot be
    read, so the Reminders are shown."""

    def __init__(self, store: Any, not_read: Any) -> None:
        self._store, self._not_read = store, not_read

    async def keys(self, user_id: str) -> set[str]:
        try:
            return await self._store.keys(user_id)
        except Exception as exc:  # noqa: BLE001
            self._not_read("report", exc)
            return set()


async def _not_dismissed(request: Request, settings: Settings, user: dict[str, Any],
                         items: list[dict[str, Any]], not_read: Any) -> list[dict[str, Any]]:
    """``items`` without what this member dismissed. A staff queue stays out
    only while everything in it was there at the dismissal (ruling DR15).
    Anything that cannot be read is shown."""
    from .reminder_store import reminder_store

    store = reminder_store(settings)
    if store is None or not items:
        return items
    try:
        gone = await store.dismissed(user.get("userId") or "")
    except Exception as exc:  # noqa: BLE001 — a Reminder too many beats none
        not_read("home", exc)
        return items

    async def stays(item: dict[str, Any]) -> bool:
        if item["key"] not in gone:
            return True
        if item["kind"] != "staff":
            return False
        try:
            waiting = await _queue_ids(request, user, settings, item["key"].split(":", 1)[1])
        except Exception as exc:  # noqa: BLE001
            log.warning("needs you: %s not read for %s: %s", item["key"], user.get("userName"), exc)
            return True
        return waiting is None or not waiting <= set((gone[item["key"]] or {}).get("ids") or [])

    keep = await asyncio.gather(*(stays(i) for i in items))
    return [i for i, k in zip(items, keep) if k]


#: The kinds of key ``portal/reminder_store.py`` keeps: a whitelist, so the
#: table holds only what the Reminders read back.
_OWN_REMINDERS = frozenset({"contact", "overdue", "notes", "new", "calls", "declined", "staff", "calendar",
                            "review", "reviewed", "wording"})
_REMINDER_KEY = re.compile(r"^([a-z]+):[\x21-\x7e][\x20-\x7e]{0,185}$")
_RELOAD = "This reminder cannot be dismissed. Reload the page."
_NO_DATABASE = ("Reminders cannot be dismissed on this application: it has no database. "
                "Tell a staff administrator.")


class DismissReminderIn(BaseModel):
    key: str = Field(max_length=220)
    #: A staff row: how many were waiting when the page was drawn.
    count: Optional[int] = None


@router.post("/home/reminders/dismiss")
async def home_reminder_dismiss(body: DismissReminderIn, request: Request) -> dict:
    """Dismiss one Reminder for this member, on every computer, for good
    (rulings DR6, DR14, DR20). The one address for every kind: it passes the
    dismissal to the store that owns it.

    ``{"dismissed": key}``; or, for a staff queue that has grown since the
    page was drawn, ``{"dismissed": null, "count", "reason"}`` with nothing
    recorded, so nobody dismisses an item they never saw."""
    from datetime import datetime, timezone

    from portal import needs

    settings = get_settings()
    if not settings.home_v2:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if not settings.home_reminder_rules:
        raise HTTPException(status_code=409, detail=(
            "Reminders have changed since this page was opened. Reload the page."))
    match = _REMINDER_KEY.match(body.key)
    if not match:
        raise HTTPException(status_code=400, detail=_RELOAD)
    kind, rest = match.group(1), body.key.split(":", 1)[1]
    uid = user.get("userId") or ""
    said = kind if kind == "calendar" else body.key     # never an entry's id in the log (#178)

    def owned(store: Any) -> Any:
        if store is None:
            raise HTTPException(status_code=503, detail=_NO_DATABASE)
        return store

    try:
        if kind == "feedback":
            from feedback import runtime as fb_runtime

            await owned(fb_runtime.feedback_store(settings)).mark_seen(uid, rest, "dismissed")
        elif kind == "report":
            from reporting.store import dismissal_store

            await owned(dismissal_store(settings)).add(uid, rest, datetime.now(timezone.utc))
        elif kind == "course":
            from courses import service as course_service
            from courses.store import course_store

            course_id, _, major = rest.rpartition(":")
            if course_id not in course_service.courses(settings) or not major.isdigit():
                raise HTTPException(status_code=400, detail=_RELOAD)
            await owned(course_store(settings)).dismiss(uid, course_id, int(major))
        elif kind in _OWN_REMINDERS:
            from .reminder_store import reminder_store

            store = owned(reminder_store(settings))
            detail = None
            if kind == "staff":
                waiting = await _queue_ids(request, user, settings, rest)
                if waiting is None or body.count is None:
                    raise HTTPException(status_code=400, detail=_RELOAD)
                if len(waiting) > body.count:
                    return {"dismissed": None, "count": len(waiting),
                            "reason": needs.waiting_words(len(waiting))}
                detail = {"ids": sorted(waiting)}
            await store.dismiss(uid, body.key, detail)
        else:
            raise HTTPException(status_code=400, detail=_RELOAD)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 — said on the page, the row stays
        log.warning("reminder %s not dismissed for %s: %s", said, user.get("userName"),
                    type(exc).__name__ if kind == "calendar" else exc)
        raise HTTPException(status_code=502, detail=(
            "The dismissal could not be saved just now. Try again in a minute."))
    log.info("reminder dismissed: %s by %s", said, user.get("userName"))
    return {"dismissed": body.key}


# --- per-user preferences (F3) ------------------------------------------------

#: The preferences a member may store. A whitelist, so the table holds only
#: what some screen reads back: the portal calendar's filter and the home
#: page's sections.
PREFERENCE_KEYS = frozenset({
    "events.calendar",
    # The new home page's collapsed and hidden sections (HOME_V2),
    # {"collapsed": [...], "hidden": [...]} of section keys.
    "home.sections",
    # Whether the weekly Chapter News digest is emailed to the member
    # (phase 7): {"weekly": false} is the opt-out; absent means yes.
    "news.digest",
    # The member's text size on every application page: "standard",
    # "large" or "larger" (/shared/textsize.js; Doug, 11-18-26, option A).
    "ui.textSize",
    # The member's date format on screen (UI-32): "short" (Dec 9, 2026, the
    # default), "numeric" (12/09/2026) or "iso" (2026-12-09).
    "ui.dateFormat",
    # Whether the home page may look in the member's own Google Calendar for
    # meetings with no session (#178): {"on": false} is the opt-out; absent
    # means yes.
    "calendar.reminders",
})
#: A preference is a few choices, never a document.
MAX_PREFERENCE_BYTES = 2048


class PreferenceIn(BaseModel):
    value: Any = None


#: A grid's remembered sort, widths and filters (UI-31): grid.<grid key>.
_GRID_PREFERENCE = re.compile(r"^grid\.[A-Za-z0-9_.-]{1,64}$")


def _preference_key(key: str) -> str:
    if key not in PREFERENCE_KEYS and not _GRID_PREFERENCE.match(key):
        raise HTTPException(status_code=404, detail="Unknown preference.")
    return key


def _central_member(request: Request) -> Optional[dict]:
    """On the central system alone, the person's central session while it
    lasts (phase 6); None anywhere else."""
    if not get_settings().central_only_active:
        return None
    from central.access import SESSION_KEY as CENTRAL_KEY
    import time

    central = request.session.get(CENTRAL_KEY) if "session" in request.scope else None
    if not central or float(central.get("endsAt") or 0) <= time.time():
        return None
    return central


def _preference_owner(request: Request) -> Optional[dict]:
    """Whose preferences these are. On the central system alone, which has no
    chapter sign-in, the central session's person, kept apart from any
    chapter user id as ``central:`` and a digest of chapter and user, which
    fits the table's 64 characters (phase 6, #116: the grid's filter memory
    without the chapter's portal preferences)."""
    user = current_user(request)
    if user or not get_settings().central_only_active:
        return user
    central = _central_member(request)
    if not central:
        return None
    import hashlib

    who = f"{central.get('chapterId')}:{central.get('userId')}".encode()
    return {"userId": "central:" + hashlib.sha256(who).hexdigest()[:48],
            "userName": central.get("userName") or ""}


@router.get("/preferences/{key}")
async def get_preference(key: str, request: Request) -> dict:
    """The member's saved value, or null. Without a database there is nowhere
    to keep one, so the answer is null and ``stored`` says why."""
    user = _preference_owner(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    key = _preference_key(key)
    store = getattr(request.app.state, "submission_store", None)
    if store is None:
        return {"key": key, "value": None, "stored": False}
    try:
        value = await store.get_user_preference(user.get("userId") or "", key)
    except Exception as exc:  # noqa: BLE001 — a preference never breaks the portal
        log.warning("preference read failed (%s) for %s: %s", key, user.get("userName"), exc)
        return {"key": key, "value": None, "stored": False}
    return {"key": key, "value": value, "stored": True}


@router.put("/preferences/{key}")
async def put_preference(key: str, body: PreferenceIn, request: Request) -> dict:
    user = _preference_owner(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    key = _preference_key(key)
    import json

    if len(json.dumps(body.value)) > MAX_PREFERENCE_BYTES:
        raise HTTPException(status_code=400, detail="That preference is too large to save.")
    store = getattr(request.app.state, "submission_store", None)
    if store is None:
        raise HTTPException(
            status_code=503,
            detail="Preferences cannot be saved on this deployment (it has no database).",
        )
    await store.set_user_preference(user.get("userId") or "", key, body.value)
    return {"key": key, "value": body.value, "stored": True}


# --- Drafts of the Edit pop-up (UI_PILOT; UI-STANDARDS.md UI-28) ------------
#
# What a member typed and did not save, kept by the application (never in the
# CRM) so a closed tab or a crash costs nothing. One per member per record, in
# the preferences table under draft.<kind>.<id>; gone when saved or discarded,
# or after 30 days.

DRAFT_PREFIX = "draft."
DRAFT_DAYS = 30
MAX_DRAFT_BYTES = 32 * 1024
_DRAFT_KIND = re.compile(r"^[a-z]{1,20}$")
_DRAFT_ID = re.compile(r"^[A-Za-z0-9]{1,24}$")


class DraftIn(BaseModel):
    fields: dict[str, Any] = Field(default_factory=dict)
    name: str = ""
    url: str = ""


def _draft_key(kind: str, record_id: str) -> str:
    if not _DRAFT_KIND.match(kind) or not _DRAFT_ID.match(record_id):
        raise HTTPException(status_code=404, detail="Unknown record.")
    return f"{DRAFT_PREFIX}{kind}.{record_id}"


def _draft_store(request: Request):
    settings = get_settings()
    if not settings.ui_pilot:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    store = getattr(request.app.state, "submission_store", None)
    return user, store


@router.get("/drafts")
async def list_drafts(request: Request) -> dict:
    """The member's unsaved changes, newest first, for the reminder."""
    import datetime as _dt

    user, store = _draft_store(request)
    if store is None:
        return {"drafts": []}
    out = []
    cutoff = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=DRAFT_DAYS)
    for key, value, updated in await store.list_user_preferences(user.get("userId") or "", DRAFT_PREFIX):
        if updated is not None and updated < cutoff:
            await store.delete_user_preference(user.get("userId") or "", key)
            continue
        _, kind, rid = key.split(".", 2)
        out.append({"kind": kind, "id": rid, "name": (value or {}).get("name") or "",
                    "url": (value or {}).get("url") or "",
                    "savedAt": updated.isoformat() if updated else None})
    return {"drafts": out}


@router.get("/drafts/{kind}/{record_id}")
async def get_draft(kind: str, record_id: str, request: Request) -> dict:
    user, store = _draft_store(request)
    key = _draft_key(kind, record_id)
    if store is None:
        return {"draft": None}
    rows = await store.list_user_preferences(user.get("userId") or "", key)
    for k, value, updated in rows:
        if k == key:
            return {"draft": {"fields": (value or {}).get("fields") or {},
                              "savedAt": updated.isoformat() if updated else None}}
    return {"draft": None}


@router.put("/drafts/{kind}/{record_id}")
@router.post("/drafts/{kind}/{record_id}")
async def put_draft(kind: str, record_id: str, body: DraftIn, request: Request) -> dict:
    """Keep a draft. POST too, because a closing tab sends it with
    navigator.sendBeacon, which can only POST."""
    import json

    user, store = _draft_store(request)
    key = _draft_key(kind, record_id)
    value = {"fields": body.fields, "name": body.name[:200], "url": body.url[:500]}
    if len(json.dumps(value)) > MAX_DRAFT_BYTES:
        raise HTTPException(status_code=400, detail="That draft is too large to keep.")
    if store is None:
        raise HTTPException(status_code=503, detail="Drafts cannot be kept on this deployment (it has no database).")
    await store.set_user_preference(user.get("userId") or "", key, value)
    return {"status": "ok"}


@router.delete("/drafts/{kind}/{record_id}")
async def delete_draft(kind: str, record_id: str, request: Request) -> dict:
    user, store = _draft_store(request)
    key = _draft_key(kind, record_id)
    if store is not None:
        await store.delete_user_preference(user.get("userId") or "", key)
    return {"status": "ok"}


@router.post("/logout")
async def logout(request: Request) -> dict:
    clear_session(request)
    return {"status": "ok"}


# --- The shared header (UI_HEADER; UI-STANDARDS.md UI-30, UI-33) -------------

@router.get("/me")
async def me(request: Request) -> dict:
    """Who is signed in, for the shared header's menu and Help's About, and the
    sign-in's renewal while a page is in use (UI-33): one CRM read as the
    member, which keeps the CRM's own sign-in alive. 401 when there is no
    sign-in or it has ended, which the header turns into its sign-in pop-up."""
    central = _central_member(request)
    if get_settings().central_only_active:
        # The central system alone has no CRM sign-in: the header names the
        # person from their central session (phase 6, #116 item 2).
        if not central:
            raise HTTPException(status_code=401, detail="Not authenticated.")
        return {
            "name": central.get("name") or central.get("userName") or "",
            "userName": central.get("userName") or "",
            "email": central.get("email") or "",
            "isAdmin": False, "teams": [], "training": False,
            "chapter": central.get("chapterName") or "",
            "centralOnly": True,
            "links": {"docs": get_settings().docs_site_url or None,
                      "trainingCenter": None, "myProfile": None, "mySettings": None},
        }
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    try:
        user = await refresh_membership(settings, user)
    except AuthError as exc:
        clear_session(request)
        raise HTTPException(status_code=401, detail=str(exc))
    set_session(request, user)
    from courses.service import signin_usernames

    training = (user.get("userName") or "").lower() in signin_usernames(settings)
    return {
        "name": user.get("name") or user["userName"],
        "userName": user["userName"],
        "email": user.get("email") or "",
        "isAdmin": bool(user.get("isAdmin")),
        "teams": list(user.get("teams") or []),
        "training": training,
        "chapter": settings.organization_name,
        "links": {
            "docs": settings.docs_site_url or None,
            "trainingCenter": "/courses/" if (settings.training_courses and settings.training_center) else None,
            "myProfile": MY_PROFILE["url"],
            "mySettings": "/mysettings/" if settings.member_settings else None,
        },
    }


# --- the new home page: At the chapter (HOME_V2, phase 4) ---------------------

#: How long the chapter's figures and its running call campaigns are kept for
#: every member (phase 4, answer 8): they are the same for everyone.
HOME_CHAPTER_SECONDS = 15 * 60


def _org_client(settings: Settings):
    """The chapter-wide CRM key's client (the Mentors directory's
    availability is the precedent): totals with no names. None where there
    is no key."""
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    from core.espo import EspoClient

    return EspoClient(settings.espo_base_url, settings.espo_api_key,
                      settings.request_timeout_seconds)


async def _shared(request: Request, key: str, load):
    """One value for the whole application, kept ``HOME_CHAPTER_SECONDS``;
    concurrent first reads share one load, and a failed load is never kept."""
    import time

    memo = request.app.state.__dict__.setdefault("home_chapter_shared", {})
    now = time.monotonic()
    hit = memo.get(key)
    if hit is None or now - hit[0] > HOME_CHAPTER_SECONDS:
        hit = (now, asyncio.ensure_future(load()))
        memo[key] = hit
    try:
        return await asyncio.shield(hit[1])
    except Exception:
        if memo.get(key) is hit:
            memo.pop(key, None)
        raise


async def _year_sessions(client, since: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(
            "CSession",
            select="dateStart,dateEnd,engagementId,sessionType",
            where=[{"type": "equals", "attribute": "status", "value": "Completed"},
                   {"type": "after", "attribute": "dateStart", "value": since},
                   # An Ambassador Contact is never mentoring (the engine's
                   # chapter metrics leave it out the same way).
                   where_mentoring()],
            order_by="dateStart", order="asc", max_size=200, offset=offset,
        )
        page = mentoring_only(data.get("list") or [])
        rows.extend(page)
        if len(data.get("list") or []) < 200 or len(rows) >= 20000:
            return rows
        offset += 200


@router.get("/home/chapter")
async def home_chapter(request: Request) -> dict:
    """At the chapter for the new home page (prds/home-page-plan.md § 4.1;
    phase 4). Two parts, each failing on its own and named in
    ``unavailable``: the chapter's figures for the calendar year (every
    member, the chapter-wide key, kept 15 minutes for everyone) and the
    member's own (mentors, from Client Management's list shared with Today).

    Since Doug's rulings of 12-13-26 this is the home page's FALLBACK: where
    Analytics is on, the engine draws both (My Analytics, ``/home/mine``, and
    Chapter Analytics, ``/analytics/api/portal``); where it is off, this
    hand-written read keeps the chapter's and the member's figures on the
    page. ``asks`` is always null now: the call campaigns naming the member's
    team are Reminders (``/home/needs``, kind ``calls``; ruling R6)."""
    from datetime import datetime, timezone

    from portal import chapter

    settings = get_settings()
    if not settings.home_v2:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    year, since = chapter.year_start(datetime.now(timezone.utc))
    out: dict[str, Any] = {"year": year, "chapter": None, "own": None, "asks": None,
                           "unavailable": []}

    def failed(part: str, exc: BaseException) -> None:
        log.warning("at the chapter: %s failed for %s: %s", part, user.get("userName"), exc)
        out["unavailable"].append(part)

    org = _org_client(settings)
    facts = None
    if org is not None:
        try:
            facts = await _shared(request, f"sessions:{since}", lambda: _facts(org, since))
            out["chapter"] = chapter.figures(facts)
        except Exception as exc:  # noqa: BLE001 — this part only
            failed("chapter", exc)

    if facts is not None and is_member(user, settings.session_mentor_allowed_teams_list):
        try:
            result = await _member_records(request, settings, user)
            if result.get("profileFound") and not result.get("profileChoice", {}).get("blocked"):
                mine = {r["id"] for r in result.get("records") or []}
                out["own"] = chapter.figures(facts, mine)
        except Exception as exc:  # noqa: BLE001
            failed("own", exc)

    return out


@router.get("/home/mine")
async def home_mine(request: Request) -> dict:
    """My Analytics for the new home page (Doug's rulings R1 to R3 and R7,
    12-13-26): the member's own figures, drawn by the Analytics engine from
    the "My home page" dashboard. Sign-in is the only gate.

    Always answers ``available`` and, when false, a ``reason``; never an
    error page for a member who simply has nothing to show: ``off``
    (Analytics is not on here: the page keeps the hand-written figures of
    ``/home/chapter``), ``no-profile``, ``member``, ``no-dashboard`` or
    ``error`` (see ``analytics.router.home_mine``). The member's profile and
    engagements come from Client Management's own list, shared with Today
    and Reminders for ``HOME_SHARED_READ_SECONDS``."""
    settings = get_settings()
    if not settings.home_v2:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if not settings.analytics_active:
        return {"available": False, "reason": "off"}
    try:
        records = await _member_records(request, settings, user)
        from analytics.router import home_mine as render

        return await render(request, user, records)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 — the panel is left out, the page stands
        log.warning("my analytics failed for %s: %s", user.get("userName"), exc)
        return {"available": False, "reason": "error"}


async def _facts(client, since: str) -> list[tuple[str, float]]:
    from portal import chapter

    return chapter.session_facts(await _year_sessions(client, since))


async def _asks(request: Request, settings: Settings, user: dict[str, Any], org) -> list[dict[str, Any]]:
    """The Running call campaigns naming one of the member's teams, each
    with the calls still to make, read as the member (as the Calls tab
    reads them)."""
    from campaigns import calls
    from campaigns import config as ccfg
    from portal import chapter

    campaigns = await _shared(request, "call-campaigns", lambda: calls.running_call_campaigns(org))
    default = settings.campaigns_allowed_teams_list
    mine = [c for c in campaigns if calls.may_call(user, calls.campaign_team_names(c, default))]
    if not mine:
        return []
    client = client_for(settings, user)
    rows = []
    for c in mine:
        touches: list[dict[str, Any]] = []
        offset = 0
        while True:
            data = await client.list(
                ccfg.TOUCH, select="touchStatus,assignedUserId", max_size=200, offset=offset,
                where=[{"type": "equals", "attribute": "outreachCampaignId", "value": c["id"]},
                       {"type": "equals", "attribute": "touchStatus", "value": ccfg.TOUCH_PLANNED}],
            )
            page = data.get("list") or []
            touches.extend(page)
            if len(page) < 200 or len(touches) >= 5000:
                break
            offset += 200
        n = chapter.calls_to_make(touches, user.get("userId") or "")
        if n:
            rows.append(chapter.ask_row(c, n))
    rows.sort(key=lambda r: (-r["calls"], r["name"]))
    return rows


# --- the new home page: My Events (Doug's ruling I, 12-13-26) ------------------
# The read lives in portal/myevents.py; only its route is registered here.
from . import myevents as _myevents  # noqa: E402

router.add_api_route("/home/myevents", _myevents.home_myevents, methods=["GET"])
