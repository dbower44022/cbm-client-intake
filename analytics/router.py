"""FastAPI routes for the Analytics app (``/analytics/api``).

Uses the shared staff session (sign in once at the portal ``/``), gated per
request to ANALYTICS_VIEW_ALLOWED_TEAMS for viewing (authoring endpoints, Phase
B, will gate on the admin team). System pages are computed under the org-wide
API key (analytics are aggregates, not per-row data), so the team gate — plus
per-panel visibility — is the access boundary. The metric cache is read from
``request.app.state.analytics_store`` (set by ``create_app``); without it the
app runs live-only (recompute each view).
"""

from __future__ import annotations

from core.branding import render_text

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from assignments import auth
from assignments.auth import clear_session, current_user, is_member
from assignments.espo_user import client_for
from core import action_log
from core.config import Settings, get_settings
from core.espo import EspoClient, EspoError, forbidden_hint, is_forbidden

from . import computed  # noqa: F401 — registers operational/computed metrics
from . import dashboard  # noqa: F401 — importing registers the metrics + seeded page
from .builder import (
    AGG_KINDS,
    UPGRADE_KINDS,
    builder_spec,
    shape_for,
    default_viz_for_kind,
    is_time_aware,
    ranks_engagement_mentor,
    shape_for_kind,
)
from .registry import (
    COMPATIBLE_VIZ,
    HOME_RECORD_ENTITY,
    HOME_SCOPE,
    HOME_SCOPE_LABEL,
    METRIC_REGISTRY,
    SHAPE_ROWS,
    metric_fits_scope,
    page_switched_off,
    switched_off,
    PAGE_REGISTRY,
    MetricSpec,
    PageSpec,
    RecordRef,
    get_metric,
    get_page,
)
from .service import (
    build_time_range,
    fiscal_month,
    invalidate_page_cache,
    page_spec_from_row,
    render_page,
)

log = logging.getLogger("cbm_intake.analytics")

router = APIRouter(prefix="/analytics/api", tags=["analytics"])

# CRM entities offered in the builder (entity, display label). Curated so the
# picker shows the domain records, not every EspoCRM scope.
BUILDER_ENTITIES = [
    ("CEngagement", "Client Engagements"),
    ("CMentorProfile", "Mentors"),
    ("Account", "Companies"),
    ("Contact", "Contacts"),
    ("CClientProfile", "Clients"),
    ("CPartnerProfile", "Partners"),
    ("CSponsorProfile", "Funders"),
    ("CSession", "Sessions"),
    ("CContribution", "Contributions"),
    ("CInformationRequest", "Information Requests"),
    ("CSurveyResponse", "Survey Responses"),
    ("COutreachCampaign", "Campaigns"),
]
_BUILDER_ENTITY_SET = {e for e, _ in BUILDER_ENTITIES}


def _builder_entities() -> list[tuple[str, str]]:
    """The builder's record types; Survey Responses only while feedback
    surveys are on (FEEDBACK_SURVEYS), so the switch off changes nothing."""
    on = get_settings().feedback_surveys
    return [(e, lbl) for e, lbl in BUILDER_ENTITIES if on or e != "CSurveyResponse"]

# Field types the builder surfaces, tagged by role.
_NUMERIC_TYPES = {"int", "float", "currency", "currencyConverted"}
_DATE_TYPES = {"date", "datetime", "datetimeOptional"}
_ENUM_TYPES = {"enum", "multiEnum"}
_FIELD_TYPES = _NUMERIC_TYPES | _DATE_TYPES | _ENUM_TYPES | {
    "varchar", "text", "bool", "url", "phone", "email",
}


def _require_user(request: Request, *, admin: bool = False) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    teams = (
        settings.analytics_admin_allowed_teams_list
        if admin
        else settings.analytics_view_allowed_teams_list
    )
    # Doug's ruling 12-13-26 (option C): the application is opened only by the
    # teams these two settings name, and by CRM administrators. No other team
    # opens it for one page; a page's own gate narrows, never widens.
    if not is_member(user, teams):
        raise HTTPException(
            status_code=403,
            detail=(
                "Your account is not authorized to use Analytics "
                f"(requires {auth.team_requirement(teams)})."
            ),
        )
    return user


def _can_view_page(user: dict, page: PageSpec, settings: Settings) -> bool:
    from .registry import page_switched_off

    if page_switched_off(page, settings):
        return False
    gate = list(page.team_gate) if page.team_gate else settings.analytics_view_allowed_teams_list
    return is_member(user, gate)


def _system_client(settings: Settings) -> Optional[EspoClient]:
    """The org-wide API-key CRM client (None in dry-run / keyless deploys)."""
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    return EspoClient(
        settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
    )


def _store(request: Request):
    return getattr(request.app.state, "analytics_store", None)


def _sub_store(request: Request):
    """The durable submission store — feeds store/computed metrics (Phase D)."""
    return getattr(request.app.state, "submission_store", None)


SUPPRESSED = "suppressed"  # a DB metric row with source=SUPPRESSED hides a built-in


async def _metric_lookup(store):
    """A ``key -> MetricSpec`` resolver spanning authored (DB) + built-in (code)
    metrics. A DB metric OVERRIDES a built-in of the same key (edit); a DB row
    with ``source='suppressed'`` HIDES a built-in (delete). Falls back to the
    code registry. Built without a store => code registry only."""
    db_specs: dict[str, MetricSpec] = {}
    suppressed: set = set()
    if store is not None:
        try:
            rows = await store.list_metrics()
        except Exception as exc:  # noqa: BLE001 — a store hiccup falls back to code metrics
            log.warning("analytics: list_metrics failed: %s", exc)
            rows = []
        for r in rows:
            if r.get("source") == SUPPRESSED:
                suppressed.add(r["key"])
            else:
                db_specs[r["key"]] = builder_spec(r)

    def lookup(key: str) -> Optional[MetricSpec]:
        if key in suppressed:
            return None
        return db_specs.get(key) or get_metric(key)

    return lookup


async def _all_page_specs(store) -> list[PageSpec]:
    """Authored DB pages + code-seeded pages. A DB page OVERRIDES a built-in of
    the same key (a "customized" built-in), so the seeded pages are editable."""
    out: list[PageSpec] = []
    seen: set = set()
    if store is not None:
        try:
            rows = await store.list_pages()
        except Exception as exc:  # noqa: BLE001
            log.warning("analytics: list_pages failed: %s", exc)
            rows = []
        for r in rows:
            out.append(page_spec_from_row(r))
            seen.add(r.get("key"))
    for p in PAGE_REGISTRY.values():
        if p.key not in seen:
            out.append(p)
    return out


async def _resolve_page(key: str, store) -> Optional[PageSpec]:
    # DB override wins over the built-in of the same key.
    if store is not None:
        row = await store.get_page_by_key(key)
        if row is not None:
            return page_spec_from_row(row)
    return get_page(key)


async def _page_summaries(user: dict, settings: Settings, store) -> list[dict]:
    return [
        {"key": p.key, "title": p.title, "scope": p.scope, "subtitle": render_text(p.subtitle)}
        for p in await _all_page_specs(store)
        if p.scope == "system" and _can_view_page(user, p, settings)
    ]


@router.post("/logout")
async def logout(request: Request) -> dict:
    clear_session(request)
    return {"status": "ok"}


def _can_author(user: dict, settings: Settings) -> bool:
    return is_member(user, settings.analytics_admin_allowed_teams_list)


@router.get("/session")
async def session(request: Request) -> dict:
    user = _require_user(request)
    settings = get_settings()
    store = _store(request)
    return {
        "userName": user["userName"],
        "name": user["name"],
        "isAdmin": user["isAdmin"],
        "crmUrl": settings.espo_base_url,
        "pages": await _page_summaries(user, settings, store),
        # Whether to show the authoring UI (member of the admin team / admin).
        "canAuthor": _can_author(user, settings),
        # Authoring needs the durable store (definitions live there).
        "authoringAvailable": store is not None,
        # The analytics upgrade (AU1): its controls show only while it is on.
        "upgrade": bool(settings.analytics_upgrade),
        # The Analytics agent (AU9): its pane shows only while it is on.
        "agent": bool(settings.analytics_agent) and store is not None,
    }


@router.get("/pages")
async def pages(request: Request) -> dict:
    user = _require_user(request)
    return {"pages": await _page_summaries(user, get_settings(), _store(request))}


@router.get("/pages/{key}")
async def page_view(
    key: str,
    request: Request,
    range_key: Optional[str] = Query(None, alias="range"),
    frm: Optional[str] = Query(None, alias="from"),
    to: Optional[str] = Query(None),
    compare: Optional[str] = Query(None),
) -> dict:
    return await _render(key, request, range_key, frm, to, force=False, compare=compare)


@router.post("/pages/{key}/refresh")
async def page_refresh(
    key: str,
    request: Request,
    range_key: Optional[str] = Query(None, alias="range"),
    frm: Optional[str] = Query(None, alias="from"),
    to: Optional[str] = Query(None),
    compare: Optional[str] = Query(None),
) -> dict:
    """Recompute the page now: drop its cached metrics for this range, re-render."""
    return await _render(key, request, range_key, frm, to, force=True, compare=compare)


def _compare_mode(settings: Settings, page: PageSpec, asked: Optional[str]) -> Optional[str]:
    """The comparison to compute (AU3): the viewer's choice, else the page's
    default. None while the upgrade is off."""
    if not settings.analytics_upgrade:
        return None
    if asked:
        return asked
    return (page.options or {}).get("compare") or "none"


async def _page_baselines(settings: Settings, store, page: PageSpec) -> Optional[dict]:
    """The baselines of a page's metrics (AU4), while the upgrade is on. A
    database fault shows the page without them."""
    if not settings.analytics_upgrade or store is None or not hasattr(store, "baselines"):
        return None
    try:
        return await store.baselines([p.metric_key for p in page.panels])
    except Exception as exc:  # noqa: BLE001 — a baseline never stops a page
        log.warning("analytics: baselines unreadable: %s", exc)
        return None


def _asked_filters(request: Request) -> dict[str, str]:
    """The filter values the address carries: ``?f.<key>=<value>`` (AU7)."""
    from .filters import URL_PREFIX

    return {k[len(URL_PREFIX):]: v for k, v in request.query_params.items()
            if k.startswith(URL_PREFIX)}


async def _filter_state(settings: Settings, page: PageSpec, asked: dict[str, str]):
    """The page's filters in force, as (Filter, value) pairs, and the filter
    bar the page shows. Nothing while the upgrade is off or the page has none."""
    from . import filters as flt

    fl = flt.parse((page.options or {}).get("filters"))
    if not settings.analytics_upgrade or not fl:
        return [], None
    org = _system_client(settings)
    values = flt.chosen(fl, asked, use_defaults=True)
    active, bar = [], []
    for f in fl:
        opts = await flt.options_for(f, org)
        v = values.get(f.key, "")
        if v and not flt.valid_value(f, v, opts):
            v = ""
        if v:
            active.append((f, v))
        bar.append({"key": f.key, "label": f.label, "options": opts, "value": v,
                    "param": flt.URL_PREFIX + f.key})
    return active, bar


async def _render(
    key: str, request: Request, range_key, frm, to, *, force: bool,
    compare: Optional[str] = None,
) -> dict:
    user = _require_user(request)
    settings = get_settings()
    store = _store(request)
    page = await _resolve_page(key, store)
    if page is None or page.scope != "system":
        raise HTTPException(status_code=404, detail="Analytics page not found.")
    if not _can_view_page(user, page, settings):
        raise HTTPException(status_code=403, detail="You don't have access to this analytics page.")
    return await _compute_page(page, user, settings, request, range_key, frm, to,
                               force=force, compare=compare)


async def _compute_page(
    page: PageSpec, user: dict, settings: Settings, request: Request, range_key, frm, to, *,
    force: bool, compare: Optional[str] = None,
) -> dict:
    """A system page as this member sees it, once its gate has passed: the
    Analytics application's own and a hosted page's (topic 124) alike."""
    store = _store(request)
    key = page.key
    time_range = build_time_range(
        range_key or page.default_range, custom_from=frm, custom_to=to,
        fiscal_first_month=fiscal_month(settings),
    )
    espo = _system_client(settings)
    lookup = await _metric_lookup(store)
    active, bar = await _filter_state(settings, page, _asked_filters(request))
    try:
        if force and store is not None:
            await invalidate_page_cache(
                page, store=store, time_range=time_range, metric_lookup=lookup
            )
        return await render_page(
            page,
            user=user,
            settings=settings,
            espo=espo,
            store=store,
            time_range=time_range,
            force=force,
            metric_lookup=lookup,
            submission_store=_sub_store(request),
            compare_mode=_compare_mode(settings, page, compare),
            baselines=await _page_baselines(settings, store, page),
            active_filters=active,
        ) | ({"filters": bar} if bar is not None else {})
    except Exception as exc:  # noqa: BLE001 — per-metric errors are already handled inside
        log.warning("analytics render failed for %s: %s", key, exc)
        raise HTTPException(status_code=502, detail="Could not load analytics — try again.")


# =============================================================================
# Hosted pages (Doug's rulings AA1, AA2 and AA4, 12-19-26, topic 124): a
# system page drawn inside a team's own application, under that
# application's team gate (analytics/hosts.py). The Analytics view team is
# never consulted, so opening /analytics is unchanged.
# =============================================================================
_PAGE_NOT_FOUND = "Analytics page not found."


def _hosted_gate(request: Request, host_key: str, page_key: str):
    """The member and the host, once the host's own gate has passed. Off
    (``HOSTED_FIGURES``), an unknown host, or a page that host does not show
    all answer 404 in the words of an unknown page; a member outside the
    host's team gets 403 naming the team (UI-29)."""
    from . import hosts

    settings = get_settings()
    if not settings.hosted_figures:
        raise HTTPException(status_code=404, detail=_PAGE_NOT_FOUND)
    host = hosts.host_for(host_key, page_key)
    if host is None:
        raise HTTPException(status_code=404, detail=_PAGE_NOT_FOUND)
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    teams = host.teams(settings)
    if not is_member(user, teams):
        raise HTTPException(
            status_code=403,
            detail=(f"{host.title} in {host.app} are for {auth.team_requirement(teams)}. "
                    "Ask a staff administrator if you need it."),
        )
    return user, settings, host


async def _hosted_page(request: Request, host_key: str, page_key: str):
    """(user, settings, host, page) for a hosted page. The page is resolved
    as in the application (a customised built-in included); its own switch
    off answers 404, and its own team gate, where an author set one, still
    narrows."""
    user, settings, host = _hosted_gate(request, host_key, page_key)
    page = await _resolve_page(page_key, _store(request))
    if page is None or page.scope != "system" or page_switched_off(page, settings):
        raise HTTPException(status_code=404, detail=_PAGE_NOT_FOUND)
    if page.team_gate and not is_member(user, list(page.team_gate)):
        raise HTTPException(status_code=403, detail="You don't have access to this analytics page.")
    return user, settings, host, page


async def _hosted_render(host_key: str, page_key: str, request: Request, range_key, frm, to,
                         *, force: bool, compare: Optional[str]) -> dict:
    user, settings, host, page = await _hosted_page(request, host_key, page_key)
    body = await _compute_page(page, user, settings, request, range_key, frm, to,
                               force=force, compare=compare)
    body["host"] = {"key": host.key, "app": host.app, "title": host.title}
    body["crmUrl"] = settings.espo_base_url
    # Drill-down and the downloads are the analytics upgrade's (AU5, AU6),
    # offered here exactly as the application offers them.
    body["upgrade"] = bool(settings.analytics_upgrade)
    return body


@router.get("/hosted/{host}/{page}")
async def hosted_view(
    host: str,
    page: str,
    request: Request,
    range_key: Optional[str] = Query(None, alias="range"),
    frm: Optional[str] = Query(None, alias="from"),
    to: Optional[str] = Query(None),
    compare: Optional[str] = Query(None),
) -> dict:
    """A system page inside a team's own application (topic 124)."""
    return await _hosted_render(host, page, request, range_key, frm, to,
                                force=False, compare=compare)


@router.post("/hosted/{host}/{page}/refresh")
async def hosted_refresh(
    host: str,
    page: str,
    request: Request,
    range_key: Optional[str] = Query(None, alias="range"),
    frm: Optional[str] = Query(None, alias="from"),
    to: Optional[str] = Query(None),
    compare: Optional[str] = Query(None),
) -> dict:
    """Recompute a hosted page now, as Refresh does in the application."""
    return await _hosted_render(host, page, request, range_key, frm, to,
                                force=True, compare=compare)


def _opens_analytics(user: dict, settings: Settings) -> bool:
    """Whether this member may open the Analytics application at all."""
    return is_member(user, settings.analytics_view_allowed_teams_list)


def _home_panels(user: dict, page: PageSpec, settings: Settings, lookup) -> PageSpec:
    """The home page's Chapter Analytics as one member sees it.

    A member who can open the application sees the page as it is. Any other
    member sees its figures and charts, which are totals, and never a LIST
    of records: a list is read with the organisation-wide key and would name
    records the member may not read. A list shows to them only when its own
    Visible to box names one of their teams, which is the author saying so.
    A ranking, or a breakdown by a field that names, is left out for them
    whatever its Visible to says: that rule is ``named.py``, applied in
    ``render_page`` (#133).
    """
    if _opens_analytics(user, settings):
        return page
    from dataclasses import replace

    def shown(panel) -> bool:
        spec = lookup(panel.metric_key)
        if spec is None or spec.shape != SHAPE_ROWS:
            return True
        return bool(panel.visibility) and is_member(user, list(panel.visibility))

    return replace(page, panels=[p for p in page.panels if shown(p)])


@router.get("/portal")
async def portal_dashboard(request: Request) -> dict:
    """The home page's Chapter Analytics: the system page flagged
    ``portal_dashboard``.

    On the new home page (``HOME_V2``) EVERY signed-in member sees it,
    whether or not they may open the application (Doug's ruling R4,
    12-13-26): a rule of its own, which opens nothing else. The page's own
    team gate, where its author set one, still narrows it, and each panel's
    Visible to still applies. ``canOpen`` tells the page whether to offer the
    way into the application; drill-down, download and refresh stay behind
    the application's own gate and are not offered from here to anyone else.

    While ``HOME_V2`` is off the old rule stands unchanged: only a member who
    may view the page in the application gets it."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    settings = get_settings()
    store = _store(request)
    everyone = bool(settings.home_v2)

    def may_see(p: PageSpec) -> bool:
        if not everyone:
            return _can_view_page(user, p, settings)
        if page_switched_off(p, settings):
            return False
        return is_member(user, list(p.team_gate)) if p.team_gate else True

    candidates = [
        p for p in await _all_page_specs(store)
        if p.scope == "system" and p.portal_dashboard and may_see(p)
    ]
    if not candidates:
        return {"available": False}
    page = candidates[0]
    time_range = build_time_range(page.default_range, fiscal_first_month=fiscal_month(settings))
    lookup = await _metric_lookup(store)
    if everyone:
        page = _home_panels(user, page, settings, lookup)
    body = await render_page(
        page, user=user, settings=settings, espo=_system_client(settings),
        store=store, time_range=time_range, metric_lookup=lookup,
        submission_store=_sub_store(request),
    )
    body["available"] = True
    body["crmUrl"] = settings.espo_base_url
    body["heading"] = dashboard.PORTAL_HEADING
    body["canOpen"] = _opens_analytics(user, settings)
    return body


# =============================================================================
# The home page's My Analytics (rulings R1 to R3 and R7, 12-13-26). Called by
# GET /api/portal/home/mine, which exists whether or not Analytics is on.
# =============================================================================
async def home_mine(request: Request, user: dict, records: Optional[dict]) -> dict:
    """The "My home page" dashboard for the signed-in member's own mentor
    profile. Sign-in is the only gate: the figures are the member's own, read
    as the member.

    ``records`` is Client Management's own list for this member
    (``sessions.service.list_records``), which the home page has already read
    for Today and Reminders: it names the member's profile (by the project's
    one rule, several profiles on one login included) and their engagements,
    so this adds no second way to find either. No profile id is ever taken
    from the browser.

    ``available: false`` with a ``reason`` and never an error: ``no-profile``
    (no mentor profile, or several and none chosen), ``member`` (the profile
    is typed Member, ruling R7), ``no-dashboard`` (the Analytics team deleted
    the dashboard, or its team gate leaves this member out), ``error`` (the
    CRM could not be read just now)."""
    from core import member_kinds

    from . import home

    settings = get_settings()
    seed = home.seed_from_records(records or {})
    if seed is None:
        return {"available": False, "reason": "no-profile"}
    profile_id, engagements = seed
    client = client_for(settings, user)
    try:
        profile = await client.get(HOME_RECORD_ENTITY, profile_id,
                                   select=f"id,name,{member_kinds.FIELD}")
    except EspoError as exc:
        if auth.session_expired(exc):
            clear_session(request)
            raise HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
        log.warning("my analytics: profile %s unreadable for %s: %s",
                    profile_id, user.get("userName"), exc)
        return {"available": False, "reason": "error"}
    if member_kinds.is_member(profile):
        return {"available": False, "reason": "member"}
    store = _store(request)
    pages = [p for p in await _all_page_specs(store)
             if p.scope == HOME_SCOPE and _can_view_record_page(user, p, settings)]
    if not pages:
        return {"available": False, "reason": "no-dashboard"}
    page = pages[0]
    time_range = build_time_range(page.default_range, fiscal_first_month=fiscal_month(settings))
    body = await render_page(
        page, user=user, settings=settings, espo=client, store=store,
        time_range=time_range,
        record=RecordRef(entity=HOME_RECORD_ENTITY, record_id=profile_id, value=profile_id),
        metric_lookup=await _metric_lookup(store),
        submission_store=_sub_store(request),
        compare_mode=_compare_mode(settings, page, None),
        baselines=await _page_baselines(settings, store, page),
        shared={home.SEED: {profile_id: engagements}},
    )
    body["available"] = True
    body["heading"] = home.HEADING
    return body


# =============================================================================
# Record-scoped analytics (Phase C) — embedded on a record's detail tab.
# =============================================================================
def _signed_in(request: Request) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def _can_view_record_page(user: dict, page: PageSpec, settings: Settings) -> bool:
    # For a record page the RECORD's ACL is the gate (checked by the parent read);
    # an author may still add an explicit team gate on top.
    return is_member(user, list(page.team_gate)) if page.team_gate else True


def _record_crm_failure(request: Request, exc: EspoError) -> HTTPException:
    if auth.session_expired(exc):
        clear_session(request)
        return HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
    if is_forbidden(exc):
        return HTTPException(status_code=403, detail="You don't have permission to view this record.")
    log.warning("analytics record read failed: %s", exc)
    return HTTPException(status_code=502, detail="Could not load this record's analytics — try again.")


@router.get("/record/{entity}/{record_id}")
async def record_view(
    entity: str,
    record_id: str,
    request: Request,
    page_key: Optional[str] = Query(None, alias="page"),
    range_key: Optional[str] = Query(None, alias="range"),
    compare: Optional[str] = Query(None),
) -> dict:
    """Record-scoped analytics for one CRM record — embedded on that record's
    detail (e.g. the Mentor Administration Analytics tab). Runs AS THE USER: the
    parent record is read as them first (the ACL gate), and every metric query is
    ACL-bounded. The gate is the record ACL + per-panel visibility — NOT the
    analytics view team, so any staffer who can open the record sees its
    analytics."""
    user = _signed_in(request)
    settings = get_settings()
    if entity not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=404, detail="Unknown record type.")
    client = client_for(settings, user)
    try:
        rec = await client.get(entity, record_id, select="id,name")
    except EspoError as exc:
        raise _record_crm_failure(request, exc)
    store = _store(request)
    pages = [
        p for p in await _all_page_specs(store)
        if p.scope == entity and _can_view_record_page(user, p, settings)
    ]
    record = {"entity": entity, "id": record_id, "name": rec.get("name")}
    if not pages:
        return {"available": False, "record": record, "pages": []}
    selected = next((p for p in pages if p.key == page_key), pages[0])
    time_range = build_time_range(range_key or selected.default_range,
                                  fiscal_first_month=fiscal_month(settings))
    lookup = await _metric_lookup(store)
    ref = RecordRef(entity=entity, record_id=record_id, value=record_id)
    active, bar = await _filter_state(settings, selected, _asked_filters(request))
    body = await render_page(
        selected, user=user, settings=settings, espo=client, store=store,
        time_range=time_range, record=ref, metric_lookup=lookup,
        submission_store=_sub_store(request),
        compare_mode=_compare_mode(settings, selected, compare),
        baselines=await _page_baselines(settings, store, selected),
        active_filters=active,
    )
    if bar is not None:
        body["filters"] = bar
    body["available"] = True
    body["record"] = record
    body["crmUrl"] = settings.espo_base_url
    # The analytics upgrade: the record tab's panels open their records (AU5).
    body["upgrade"] = bool(settings.analytics_upgrade)
    body["pages"] = [{"key": p.key, "title": p.title} for p in pages]
    return body


# =============================================================================
# Authoring (Phase B) — gated on ANALYTICS_ADMIN_ALLOWED_TEAMS; needs the store.
# =============================================================================
def _admin(request: Request) -> dict:
    return _require_user(request, admin=True)


def _admin_store(request: Request):
    store = _store(request)
    if store is None:
        raise HTTPException(
            status_code=503,
            detail="Authoring needs the analytics database (DATABASE_URL) — not configured.",
        )
    return store


def _slug(text: str) -> str:
    import re

    return re.sub(r"[^a-z0-9]+", "_", (text or "").strip().lower()).strip("_")


def _humanize(name: str) -> str:
    import re

    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    s = s.replace("_", " ").strip()
    return s[:1].upper() + s[1:] if s else name


async def _log_authoring(user: dict, action: str, key: str, summary: str,
                         details: Optional[dict] = None) -> None:
    """One action-history row. A page, a metric and an agent's draft are the
    application's own, not CRM records, so the row names no record and carries
    the key in its details: the CRM refuses a whole row whose record is not
    one of its record types (HTTP 400, ``record``, "valid"; #168)."""
    try:
        await action_log.log_action(
            app=action_log.APP_ANALYTICS,
            category=action_log.CAT_CONFIG,
            action=action,
            parent_type="",
            parent_id="",
            summary=summary,
            actor_name=user.get("name") or user["userName"],
            details={"key": key, **(details or {})},
        )
    except Exception as exc:  # noqa: BLE001 — reporting side channel
        log.warning("analytics action-log failed (%s %s): %s", action, key, exc)


@router.get("/admin/entities")
async def admin_entities(request: Request) -> dict:
    _admin(request)
    return {"entities": [{"entity": e, "label": lbl} for e, lbl in _builder_entities()]}


@router.get("/admin/fields")
async def admin_fields(request: Request, entity: str = Query(...)) -> dict:
    """Metadata-driven field list for the builder (types, labels, enum options)."""
    _admin(request)
    if entity not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=400, detail=f"Unsupported entity {entity!r}.")
    settings = get_settings()
    espo = _system_client(settings)
    if espo is None:
        return {"fields": [], "reason": "CRM metadata isn't available on this deployment."}
    try:
        defs = await espo.metadata(f"entityDefs.{entity}.fields")
    except EspoError as exc:
        log.warning("analytics fields metadata failed for %s: %s", entity, exc)
        raise HTTPException(status_code=502, detail="Could not read CRM field metadata.")
    fields = []
    for name, spec in (defs or {}).items():
        ftype = (spec or {}).get("type")
        if ftype not in _FIELD_TYPES:
            continue
        fields.append({
            "name": name,
            "type": ftype,
            "label": _humanize(name),
            "numeric": ftype in _NUMERIC_TYPES,
            "date": ftype in _DATE_TYPES,
            "enum": ftype in _ENUM_TYPES,
            "options": (spec or {}).get("options") if ftype in _ENUM_TYPES else None,
        })
    fields.sort(key=lambda f: f["label"])
    # belongsTo links → candidate context params ({link}Id) for record-scoped
    # metrics (the field that equals a parent record's id). Best-effort.
    links = []
    try:
        link_defs = await espo.metadata(f"entityDefs.{entity}.links")
        for name, spec in (link_defs or {}).items():
            if (spec or {}).get("type") == "belongsTo":
                links.append({"param": name + "Id", "name": name, "label": _humanize(name),
                              "foreign": (spec or {}).get("entity")})
    except EspoError:
        pass
    links.sort(key=lambda ln: ln["label"])
    return {"entity": entity, "fields": fields, "links": links,
            "rankPaths": await _rank_paths(espo, links)}


async def _rank_paths(espo, links: list[dict]) -> list[dict]:
    """Who a ranking can rank by (RK3): each link on the record, then each
    link one step further on a record type the builder knows. Best-effort:
    a record type whose links cannot be read offers its direct link only."""
    paths = [{"by": [ln["name"]], "label": f"{ln['label']} ({ln['foreign']})",
              "foreign": ln["foreign"]} for ln in links]
    for ln in links:
        via = ln.get("foreign")
        if via not in _BUILDER_ENTITY_SET:
            continue
        try:
            far = await espo.metadata(f"entityDefs.{via}.links")
        except EspoError:
            continue
        hops = sorted(
            (name, (spec or {}).get("entity")) for name, spec in (far or {}).items()
            if (spec or {}).get("type") == "belongsTo")
        for name, foreign in hops:
            paths.append({"by": [ln["name"], name], "via_entity": via, "foreign": foreign,
                          "label": f"{ln['label']} → {_humanize(name)} ({foreign})"})
    return paths


class MetricIn(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    entity: str
    definition: dict = Field(default_factory=dict)  # {filters, aggregation, time_field}
    default_viz: Optional[str] = None
    cache_mode: str = "cached"
    applies_to: list[str] = Field(default_factory=lambda: ["system"])
    context_param: Optional[str] = None


def _metric_values_from(body: MetricIn) -> dict:
    """Validate + normalize a MetricIn into a stored metric row's values.
    Server derives result_shape + time_aware from the aggregation kind."""
    agg = (body.definition or {}).get("aggregation") or {}
    kind = agg.get("kind")
    upgrade = bool(get_settings().analytics_upgrade)
    kinds = AGG_KINDS + (UPGRADE_KINDS if upgrade else ())
    if kind not in kinds:
        raise HTTPException(
            status_code=422,
            detail=f"Aggregation kind must be one of: {', '.join(kinds)}.",
        )
    if kind not in UPGRADE_KINDS and body.entity not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=422, detail=f"Unsupported entity {body.entity!r}.")
    if kind in ("sum", "avg", "group_by") and not agg.get("field"):
        raise HTTPException(status_code=422, detail=f"A {kind} metric needs a field.")
    if kind == "rank":
        _validate_rank(agg, body.entity)
    _validate_upgrade_options(agg, upgrade)
    shape = shape_for(agg)
    viz = body.default_viz or default_viz_for_kind(kind, agg)
    if viz not in COMPATIBLE_VIZ.get(shape, ()):
        viz = default_viz_for_kind(kind, agg)
    if body.cache_mode not in ("live", "cached"):
        raise HTTPException(status_code=422, detail="cache_mode must be 'live' or 'cached'.")
    applies = [a for a in (body.applies_to or ["system"]) if a] or ["system"]
    for a in applies:
        if a != "system" and a not in _BUILDER_ENTITY_SET:
            raise HTTPException(status_code=422, detail=f"Unknown record type {a!r} in applies-to.")
    record_scoped = any(a != "system" for a in applies)
    ctx_param = (body.context_param or "").strip()
    if record_scoped and not ctx_param:
        raise HTTPException(
            status_code=422,
            detail="A record-scoped metric needs a record link field "
                   "(e.g. mentorProfileId — the field that equals the record's id).",
        )
    return {
        "name": body.name.strip(),
        "description": body.description or "",
        "source": "crm",
        "result_shape": shape,
        "default_viz": viz,
        "entity": body.entity,
        "definition": body.definition or {},
        "applies_to": applies,
        "context_param": ctx_param or None,
        "cache_mode": body.cache_mode,
        "refresh_seconds": 0,
        "time_aware": is_time_aware(agg),
    }


def _validate_upgrade_options(agg: dict, upgrade: bool) -> None:
    """The richer builder's options (AU8), only while the upgrade is on."""
    from .builder import _INTERVALS

    used = [k for k in ("field2", "interval", "cumulative") if agg.get(k)]
    if used and not upgrade:
        raise HTTPException(status_code=422, detail="Those builder options need the analytics upgrade.")
    if agg.get("interval") not in (None, "", "auto") + _INTERVALS:
        raise HTTPException(status_code=422, detail="A trend's interval is day, week, month, "
                            "quarter, fiscal year, or follow the date range.")
    if agg.get("field2") and agg.get("kind") != "group_by":
        raise HTTPException(status_code=422, detail="Only a grouping takes a second field.")
    if agg.get("field2") and agg.get("field2") == agg.get("field"):
        raise HTTPException(status_code=422, detail="Group by two different fields.")
    if agg.get("kind") == "ratio":
        if not agg.get("numerator") or not agg.get("denominator"):
            raise HTTPException(status_code=422, detail="A ratio needs a metric to divide and one to divide by.")
        if agg.get("as") not in (None, "", "number", "percent"):
            raise HTTPException(status_code=422, detail="A ratio shows as a number or a percentage.")
    if agg.get("kind") == "funnel":
        steps = [s for s in agg.get("steps") or [] if s]
        if len(steps) < 2:
            raise HTTPException(status_code=422, detail="A funnel needs at least two steps.")


async def _check_parts(values: dict, store) -> dict:
    """A ratio's or a funnel's parts (AU8): saved metrics that give one
    figure, never themselves a ratio or a funnel. Sets the record type (the
    numerator's, or the first step's) and whether it follows the date range."""
    agg = (values.get("definition") or {}).get("aggregation") or {}
    if agg.get("kind") not in UPGRADE_KINDS:
        return values
    keys = ([agg.get("numerator"), agg.get("denominator")] if agg["kind"] == "ratio"
            else [s for s in agg.get("steps") or [] if s])
    lookup = await _metric_lookup(store)
    timed = False
    entity = None
    for k in keys:
        spec = lookup(k)
        if spec is None:
            raise HTTPException(status_code=422, detail=f"There is no metric {k!r} in the library.")
        row = spec.drill_row() or {}
        if ((row.get("definition") or {}).get("aggregation") or {}).get("kind") in UPGRADE_KINDS:
            raise HTTPException(status_code=422, detail=f"“{spec.name}” is itself a ratio or a funnel; "
                                "use the metrics it is built from.")
        if spec.shape not in ("scalar", "series", "breakdown"):
            raise HTTPException(status_code=422, detail=f"“{spec.name}” is a list or a table; a ratio "
                                "or a funnel needs metrics that give one figure.")
        timed = timed or spec.time_aware
        entity = entity or row.get("entity")
    values["time_aware"] = timed
    values["entity"] = entity if entity in _BUILDER_ENTITY_SET else None
    return values


def _validate_rank(agg: dict, entity: str) -> None:
    """A ranking names who it ranks by (RK3), and its place count and date
    are well formed. Read-only checks: the CRM is not asked."""
    by = agg.get("by")
    if isinstance(by, str):
        by = [by]
    if not by or not all(isinstance(b, str) and b for b in by):
        raise HTTPException(status_code=422, detail="A ranking needs someone to rank by.")
    if len(by) > 2:
        raise HTTPException(status_code=422, detail="A ranking follows a link and at most one more (RK3).")
    if len(by) == 2 and agg.get("via_entity") not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=422, detail="A ranking through two links must name a record type the first one reaches.")
    top = agg.get("topN")
    if top is not None and (not isinstance(top, int) or isinstance(top, bool) or top < 0):
        raise HTTPException(status_code=422, detail="Show the top must be a whole number, or blank for everyone.")
    if agg.get("time_field_type") not in (None, "", "date", "datetime", "datetimeOptional"):
        raise HTTPException(status_code=422, detail="The ranking's date must be a date field.")
    if agg.get("credit_comentors") and not ranks_engagement_mentor(entity, by, agg.get("via_entity")):
        raise HTTPException(status_code=422, detail="Co-mentor credit applies only to a ranking "
                            "by an engagement's mentor (RK4).")


async def _metric_usage(store) -> dict[str, list[str]]:
    """Metric key -> the keys of the pages that place it: the stored pages,
    plus each built-in page no stored copy replaces and whose switch is on.
    One read of the pages for the whole library, not one per metric."""
    out: dict[str, list[str]] = {}
    pages = await store.list_pages()
    db_keys = {p["key"] for p in pages}
    settings = get_settings()
    placed = [(p["key"], [pan.get("metric_key") for pan in (p.get("panels") or [])])
              for p in pages]
    placed += [(p.key, [pan.metric_key for pan in p.panels])
               for p in PAGE_REGISTRY.values()
               if p.key not in db_keys
               and not page_switched_off(p, settings)]
    for page_key, keys in placed:
        for k in dict.fromkeys(k for k in keys if k):
            out.setdefault(k, []).append(page_key)
    return out


@router.get("/admin/metrics")
async def admin_list_metrics(request: Request) -> dict:
    _admin(request)
    store = _admin_store(request)
    rows = await store.list_metrics()
    suppressed = {r["key"] for r in rows if r.get("source") == SUPPRESSED}
    metrics = [r for r in rows if r.get("source") != SUPPRESSED]
    db_keys = {m["key"] for m in metrics}
    used_by = await _metric_usage(store)
    # Annotate each with the pages that use it, and whether it overrides a
    # built-in (so the UI can offer a "Reset to default" alongside Edit/Delete).
    for m in metrics:
        m["usedBy"] = used_by.get(m["key"], [])
        m["overridesBuiltin"] = m["key"] in METRIC_REGISTRY
    # Built-in metrics behave like user metrics: `editable` (fits the builder)
    # and always deletable. A `customized`/suppressed built-in is represented by
    # its DB row / hidden here.
    code = [
        {"key": s.key, "name": s.name, "result_shape": s.shape,
         "default_viz": s.default_viz, "applies_to": list(s.applies_to),
         "source": "code", "builtin": True,
         "editable": s.builder_definition is not None,
         "customized": s.key in db_keys,
         # The record type a built-in measures, where its definition says so
         # (a calculation in code names none), and the pages it is on — so
         # the library's search and filters treat built-ins like the rest.
         "entity": (s.builder_definition or {}).get("entity"),
         "cache_mode": s.cache_mode,
         "usedBy": used_by.get(s.key, [])}
        for s in METRIC_REGISTRY.values()
        if s.key not in db_keys and s.key not in suppressed
        and not switched_off(s.key, get_settings())
    ]
    # Deleted (hidden) built-ins, so an admin can restore one.
    hidden = [
        {"key": k, "name": (get_metric(k).name if get_metric(k) else k)}
        for k in sorted(suppressed) if get_metric(k) is not None
    ]
    return {"metrics": metrics, "builtins": code, "hiddenBuiltins": hidden,
            "recordTypes": [{"entity": e, "label": lbl} for e, lbl in _builder_entities()]}


@router.post("/admin/metrics")
async def admin_create_metric(body: MetricIn, request: Request) -> dict:
    user = _admin(request)
    store = _admin_store(request)
    values = await _check_parts(_metric_values_from(body), store)
    key = _slug(values["name"])
    if not key:
        raise HTTPException(status_code=422, detail="A metric needs a name.")
    if key in METRIC_REGISTRY or await store.get_metric_by_key(key):
        raise HTTPException(status_code=409, detail=f"A metric with key {key!r} already exists.")
    values["key"] = key
    values["created_by"] = user["userName"]
    values["updated_by"] = user["userName"]
    row = await store.create_metric(values)
    await _log_authoring(user, action_log.ACT_ANALYTICS_METRIC_SAVED, key, f"Created metric “{values['name']}”")
    return {"metric": row}


@router.put("/admin/metrics/{metric_id}")
async def admin_update_metric(metric_id: str, body: MetricIn, request: Request) -> dict:
    user = _admin(request)
    store = _admin_store(request)
    existing = await store.get_metric(metric_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Metric not found.")
    values = await _check_parts(_metric_values_from(body), store)  # key is immutable
    values["updated_by"] = user["userName"]
    row = await store.update_metric(metric_id, values)
    await _log_authoring(user, action_log.ACT_ANALYTICS_METRIC_SAVED, existing["key"], f"Updated metric “{values['name']}”")
    return {"metric": row}


@router.delete("/admin/metrics/{metric_id}")
async def admin_delete_metric(metric_id: str, request: Request) -> dict:
    user = _admin(request)
    store = _admin_store(request)
    existing = await store.get_metric(metric_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Metric not found.")
    used = await store.metric_key_in_use(existing["key"])
    # A customized built-in can always be reset (the built-in takes over); a
    # purely custom metric that's in use must be removed from its page(s) first.
    if used and existing["key"] not in METRIC_REGISTRY:
        raise HTTPException(
            status_code=409,
            detail=f"This metric is used by page(s): {', '.join(used)}. Remove it there first.",
        )
    await store.delete_metric(metric_id)
    await _log_authoring(user, action_log.ACT_ANALYTICS_METRIC_DELETED, existing["key"], f"Deleted metric “{existing.get('name')}”")
    return {"status": "deleted"}


class PreviewIn(BaseModel):
    entity: str
    definition: dict = Field(default_factory=dict)
    context_param: Optional[str] = None
    range_key: Optional[str] = Field(None, alias="range")

    model_config = {"populate_by_name": True}


@router.post("/admin/preview")
async def admin_preview(body: PreviewIn, request: Request) -> dict:
    """Compute a draft metric live (no save) so the builder can show a preview."""
    _admin(request)
    settings = get_settings()
    agg = (body.definition or {}).get("aggregation") or {}
    kind = agg.get("kind")
    kinds = AGG_KINDS + (UPGRADE_KINDS if settings.analytics_upgrade else ())
    if kind not in UPGRADE_KINDS and body.entity not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=422, detail=f"Unsupported entity {body.entity!r}.")
    if kind not in kinds:
        raise HTTPException(status_code=422, detail=f"Aggregation kind must be one of: {', '.join(kinds)}.")
    if kind == "rank":
        _validate_rank(agg, body.entity)
    _validate_upgrade_options(agg, bool(settings.analytics_upgrade))
    shape = shape_for(agg)
    row = {
        "key": "__preview__", "name": "Preview", "entity": body.entity,
        "definition": body.definition or {}, "result_shape": shape,
        "default_viz": default_viz_for_kind(kind, agg), "source": "crm",
        "applies_to": ["system"], "context_param": body.context_param,
        "cache_mode": "live", "refresh_seconds": 0, "time_aware": is_time_aware(agg),
    }
    spec = builder_spec(row)
    espo = _system_client(settings)
    if espo is None:
        raise HTTPException(status_code=503, detail="No CRM data source on this deployment.")
    from .registry import MetricContext

    tr = build_time_range(body.range_key or "last12mo", fiscal_first_month=fiscal_month(settings))
    ctx = MetricContext(settings=settings, espo=espo, store=None, time_range=tr,
                        lookup=await _metric_lookup(_store(request)))
    result = await spec.compute(ctx)
    from datetime import datetime, timezone

    return {
        "shape": result.shape, "viz": row["default_viz"],
        "result": result.as_payload(computed_at=datetime.now(timezone.utc), cached=False),
    }


class PanelIn(BaseModel):
    title: str = ""
    metric_key: str
    viz: Optional[str] = None
    width: int = 4
    visibility: list[str] = Field(default_factory=list)
    config: dict = Field(default_factory=dict)


class PageIn(BaseModel):
    title: str = Field(min_length=1)
    subtitle: str = ""
    scope: str = "system"                 # 'system' or a record entity type (Phase C)
    default_range: str = "last12mo"
    team_gate: list[str] = Field(default_factory=list)
    portal_dashboard: bool = False
    panels: list[PanelIn] = Field(default_factory=list)
    # The analytics upgrade: what is stored with the page. None keeps what the
    # page holds, so the editor with the upgrade off never clears it.
    options: Optional[dict] = None


async def _page_values_from(body: PageIn, store) -> dict:
    scope = body.scope or "system"
    if scope not in ("system", HOME_SCOPE) and scope not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=422, detail=f"Unknown page scope {scope!r}.")
    lookup = await _metric_lookup(store)
    panels = []
    for p in body.panels:
        spec = lookup(p.metric_key)
        if spec is None:
            raise HTTPException(status_code=422, detail=f"Unknown metric {p.metric_key!r}.")
        if scope != "system" and not metric_fits_scope(spec.applies_to, scope):
            where = HOME_SCOPE_LABEL if scope == HOME_SCOPE else scope
            raise HTTPException(
                status_code=422,
                detail=f"Metric {p.metric_key!r} isn't available on a {where} page.",
            )
        viz = p.viz if p.viz in COMPATIBLE_VIZ.get(spec.shape, ()) else spec.default_viz
        panels.append({
            "key": _slug(p.title) or p.metric_key,
            "title": p.title or spec.name,
            "metric_key": p.metric_key,
            "viz": viz,
            "width": max(3, min(12, int(p.width or 4))),
            "visibility": p.visibility or None,
            "config": p.config or {},
        })
    values = {
        "scope": scope,
        "title": body.title.strip(),
        "subtitle": body.subtitle or "",
        "default_range": body.default_range or "last12mo",
        "team_gate": body.team_gate or [],
        # Only a system page can be the home page's Chapter Analytics.
        "portal_dashboard": bool(body.portal_dashboard) and scope == "system",
        "panels": panels,
    }
    if body.options is not None:
        values["options"] = page_options(body.options)
    return values


def page_options(raw: dict) -> dict:
    """A page's stored options, checked: the default comparison (AU3). Keys
    this build does not know are dropped."""
    from .compare import mode_of

    out: dict = {}
    cmp = (raw or {}).get("compare")
    if cmp not in (None, "", "none"):
        if mode_of(cmp) != cmp:
            raise HTTPException(status_code=422, detail="The default comparison must be "
                                "nothing, the previous period or the same period last year.")
        out["compare"] = cmp
    # AU5: teams that see full drill-down lists on this page, read with the
    # organisation-wide key. CRM administrators always do.
    teams = (raw or {}).get("full_list_teams") or []
    if isinstance(teams, str):
        teams = teams.split(",")
    teams = [str(x).strip() for x in teams if str(x).strip()]
    if teams:
        out["full_list_teams"] = teams
    # AU7: the filters the page offers, chosen by its author.
    from . import filters as flt

    try:
        fl = flt.check((raw or {}).get("filters"), _BUILDER_ENTITY_SET)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if fl:
        out["filters"] = fl
    return out


@router.get("/admin/pages")
async def admin_list_pages(request: Request) -> dict:
    _admin(request)
    store = _admin_store(request)
    db_pages = await store.list_pages()
    db_keys = {p["key"] for p in db_pages}
    for p in db_pages:
        p["overridesBuiltin"] = p["key"] in PAGE_REGISTRY
    return {
        "pages": db_pages,
        # Built-in pages are always customizable (materialized to a DB copy on
        # first Edit); `customized` means an override already exists.
        "builtins": [
            {"key": p.key, "title": p.title, "scope": p.scope, "builtin": True,
             "customizable": True, "customized": p.key in db_keys,
             "portal_dashboard": bool(p.portal_dashboard),
             "panelCount": len(p.panels)}
            for p in PAGE_REGISTRY.values()
        ],
    }


async def _assert_one_page_per_record_type(
    scope: str, store, *, exclude_key: Optional[str] = None
) -> None:
    """One dashboard per record type (Doug 2026-07-27 — plan §17).

    A record's Analytics tab renders the page whose scope matches, so a second
    page for the same record type would be silently ignored. Refuse at save
    time and name the page to edit instead. System pages are unlimited (that is
    how the portal dashboard is separated from the analytics viewer)."""
    if scope == "system":
        return
    for page in await _all_page_specs(store):
        if page.scope == scope and page.key != exclude_key:
            if scope == HOME_SCOPE:
                # The member's own home page is one location (ruling R2).
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"{HOME_SCOPE_LABEL} already has a dashboard (“{page.title}”), and it "
                        f"can only have one. Edit that dashboard instead."
                    ),
                )
            label = dict(BUILDER_ENTITIES).get(scope, scope)
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{label} already has a dashboard (“{page.title}”), and a record "
                    f"type can only have one. Edit that dashboard instead."
                ),
            )


@router.post("/admin/pages")
async def admin_create_page(body: PageIn, request: Request) -> dict:
    user = _admin(request)
    store = _admin_store(request)
    values = await _page_values_from(body, store)
    await _assert_one_page_per_record_type(values["scope"], store)
    key = _slug(values["title"])
    if not key:
        raise HTTPException(status_code=422, detail="A page needs a title.")
    if key in PAGE_REGISTRY or await store.get_page_by_key(key):
        raise HTTPException(status_code=409, detail=f"A page with key {key!r} already exists.")
    values["key"] = key
    values["created_by"] = user["userName"]
    values["updated_by"] = user["userName"]
    row = await store.create_page(values)
    await _log_authoring(user, action_log.ACT_ANALYTICS_PAGE_SAVED, key, f"Created page “{values['title']}”")
    return {"page": row}


@router.put("/admin/pages/{page_id}")
async def admin_update_page(page_id: str, body: PageIn, request: Request) -> dict:
    user = _admin(request)
    store = _admin_store(request)
    existing = await store.get_page(page_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Page not found.")
    values = await _page_values_from(body, store)  # key immutable
    await _assert_one_page_per_record_type(
        values["scope"], store, exclude_key=existing["key"]
    )
    values["updated_by"] = user["userName"]
    row = await store.update_page(page_id, values)
    await _log_authoring(user, action_log.ACT_ANALYTICS_PAGE_SAVED, existing["key"], f"Updated page “{values['title']}”")
    return {"page": row}


@router.delete("/admin/pages/{page_id}")
async def admin_delete_page(page_id: str, request: Request) -> dict:
    user = _admin(request)
    store = _admin_store(request)
    existing = await store.get_page(page_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Page not found.")
    await store.delete_page(page_id)
    await _log_authoring(user, action_log.ACT_ANALYTICS_PAGE_DELETED, existing["key"], f"Deleted page “{existing.get('title')}”")
    return {"status": "deleted"}


# --- customize a built-in (materialize an editable DB copy that overrides it) ---
@router.post("/admin/pages/customize/{key}")
async def customize_page(key: str, request: Request) -> dict:
    """Copy a built-in page into an editable DB row (same key, which overrides
    the built-in). Idempotent: if already customized, returns the existing row.
    This is how a seeded dashboard (e.g. the System page) becomes editable —
    add/remove/reorder panels, place your own metrics."""
    user = _admin(request)
    store = _admin_store(request)
    existing = await store.get_page_by_key(key)
    if existing is not None:
        return {"page": existing, "alreadyCustomized": True}
    code = get_page(key)
    if code is None:
        raise HTTPException(status_code=404, detail="Built-in page not found.")
    values = {
        "key": code.key, "scope": code.scope, "title": code.title,
        "subtitle": render_text(code.subtitle), "team_gate": list(code.team_gate),
        "portal_dashboard": bool(code.portal_dashboard), "default_range": code.default_range,
        "options": dict(code.options or {}),
        "panels": [
            {"key": p.key, "title": p.title, "metric_key": p.metric_key, "viz": p.viz,
             "width": p.width, "visibility": list(p.visibility) if p.visibility else None,
             "config": p.config}
            for p in code.panels
        ],
        "created_by": user["userName"], "updated_by": user["userName"],
    }
    row = await store.create_page(values)
    await _log_authoring(user, action_log.ACT_ANALYTICS_PAGE_SAVED, key, f"Customized built-in page “{code.title}”")
    return {"page": row}


@router.post("/admin/metrics/customize/{key}")
async def customize_metric(key: str, request: Request) -> dict:
    """Copy a built-in metric into an editable builder DB metric (same key,
    which overrides the built-in). Only built-ins with a builder definition can
    be customized (store/computed built-ins can't be expressed by the builder)."""
    user = _admin(request)
    store = _admin_store(request)
    existing = await store.get_metric_by_key(key)
    if existing is not None:
        return {"metric": existing, "alreadyCustomized": True}
    spec = get_metric(key)
    if spec is None:
        raise HTTPException(status_code=404, detail="Built-in metric not found.")
    defn = spec.builder_definition
    if not defn:
        raise HTTPException(
            status_code=400,
            detail="This built-in metric can't be edited — its data isn't a simple "
                   "entity + filter + aggregation. You can still place it on a page.",
        )
    values = {
        "key": spec.key, "name": spec.name, "description": spec.description,
        "source": "crm", "result_shape": spec.shape, "default_viz": spec.default_viz,
        "entity": defn.get("entity"),
        "definition": {"filters": defn.get("filters", []),
                       "aggregation": defn.get("aggregation", {}),
                       "time_field": defn.get("time_field")},
        "applies_to": list(spec.applies_to), "context_param": None,
        "cache_mode": spec.cache_mode, "refresh_seconds": spec.refresh_seconds,
        "time_aware": spec.time_aware,
        "created_by": user["userName"], "updated_by": user["userName"],
    }
    row = await store.create_metric(values)
    await _log_authoring(user, action_log.ACT_ANALYTICS_METRIC_SAVED, key, f"Customized built-in metric “{spec.name}”")
    return {"metric": row}


@router.post("/admin/metrics/{key}/suppress")
async def suppress_metric(key: str, request: Request) -> dict:
    """Delete (hide) a built-in metric. It can't be removed from code, so a
    ``source='suppressed'`` marker row hides it everywhere (library, pickers,
    dashboards) and drops any customized override. Restorable."""
    user = _admin(request)
    store = _admin_store(request)
    spec = get_metric(key)
    if spec is None:
        raise HTTPException(status_code=404, detail="Built-in metric not found.")
    existing = await store.get_metric_by_key(key)
    if existing is not None:
        if existing.get("source") == SUPPRESSED:
            return {"status": "deleted"}
        await store.delete_metric(existing["id"])  # drop the override first
    await store.create_metric({
        "key": key, "name": (existing or {}).get("name") or spec.name,
        "source": SUPPRESSED, "result_shape": "scalar", "default_viz": "stat",
        "entity": None, "definition": {}, "applies_to": ["system"],
        "context_param": None, "cache_mode": "cached", "refresh_seconds": 0,
        "time_aware": False,
        "created_by": user["userName"], "updated_by": user["userName"],
    })
    await _log_authoring(user, action_log.ACT_ANALYTICS_METRIC_DELETED, key, f"Deleted built-in metric “{spec.name}”")
    return {"status": "deleted"}


@router.post("/admin/metrics/{key}/restore")
async def restore_metric(key: str, request: Request) -> dict:
    """Un-hide a deleted built-in metric (removes the suppression marker)."""
    user = _admin(request)
    store = _admin_store(request)
    row = await store.get_metric_by_key(key)
    if row is None or row.get("source") != SUPPRESSED:
        raise HTTPException(status_code=404, detail="No hidden built-in with that key.")
    await store.delete_metric(row["id"])
    await _log_authoring(user, action_log.ACT_ANALYTICS_METRIC_SAVED, key, f"Restored built-in metric “{key}”")
    return {"status": "restored"}


# =============================================================================
# Baselines (the analytics upgrade, AU4) — the Analytics Admin Team sets them.
# =============================================================================
def _upgrade_on() -> None:
    if not get_settings().analytics_upgrade:
        raise HTTPException(status_code=404, detail="The analytics upgrade is switched off.")


def _baseline_text(bset: Optional[dict]) -> dict:
    """A metric's baseline as words per year, for the action history."""
    out: dict[str, str] = {}
    if not bset:
        return out
    years = sorted(set(bset["yearly"]) | {y for (y, _) in bset["quarterly"]})
    for fy in years:
        parts = []
        if fy in bset["yearly"]:
            parts.append(f"year {bset['yearly'][fy]:g}")
        parts += [f"Q{q} {bset['quarterly'][(fy, q)]:g}" for q in (1, 2, 3, 4)
                  if (fy, q) in bset["quarterly"]]
        out[f"FY{fy}"] = ", ".join(parts)
    out["better"] = "higher" if bset.get("higher", True) else "lower"
    return out


async def _metric_for_baseline(store, key: str) -> MetricSpec:
    spec = (await _metric_lookup(store))(key)
    if spec is None:
        raise HTTPException(status_code=404, detail="Metric not found.")
    return spec


@router.get("/admin/baselines/{key}")
async def admin_get_baseline(key: str, request: Request) -> dict:
    _admin(request)
    _upgrade_on()
    store = _admin_store(request)
    spec = await _metric_for_baseline(store, key)
    bset = (await store.baselines([key])).get(key) or {"higher": True, "yearly": {}, "quarterly": {}}
    from . import fiscal
    from datetime import datetime, timezone

    fm = fiscal.valid_month(get_settings().analytics_fiscal_year_start_month)
    figures = [{"fiscal_year": fy, "quarter": 0, "value": v} for fy, v in bset["yearly"].items()]
    figures += [{"fiscal_year": fy, "quarter": q, "value": v}
                for (fy, q), v in bset["quarterly"].items()]
    return {"key": key, "name": spec.name, "shape": spec.shape, "timeAware": spec.time_aware,
            "higherIsBetter": bset.get("higher", True),
            "figures": sorted(figures, key=lambda f: (f["fiscal_year"], f["quarter"])),
            "currentFiscalYear": fiscal.fiscal_year(datetime.now(timezone.utc).date(), fm)}


class BaselineIn(BaseModel):
    higher_is_better: bool = True
    figures: list[dict] = Field(default_factory=list)


@router.put("/admin/baselines/{key}")
async def admin_put_baseline(key: str, body: BaselineIn, request: Request) -> dict:
    """Replace a metric's baselines (AU4), recorded with the figures before
    and after."""
    from . import baselines as bl
    from .registry import SHAPE_ROWS

    user = _admin(request)
    _upgrade_on()
    store = _admin_store(request)
    spec = await _metric_for_baseline(store, key)
    if spec.shape == SHAPE_ROWS:
        raise HTTPException(status_code=422, detail="A list has no figure to set a baseline for.")
    try:
        figures = bl.check_figures(body.figures)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    before = (await store.baselines([key])).get(key)
    await store.set_baselines(key, figures, higher_is_better=body.higher_is_better,
                              user=user["userName"])
    after = (await store.baselines([key])).get(key)
    old_t, new_t = _baseline_text(before), _baseline_text(after)
    changed = {k: {"from": old_t.get(k, ""), "to": new_t.get(k, "")}
               for k in sorted(set(old_t) | set(new_t)) if old_t.get(k) != new_t.get(k)}
    await _log_authoring(user, action_log.ACT_ANALYTICS_BASELINE_SAVED, key,
                         f"Saved the baseline of “{spec.name}”", details={"fields": changed})
    return {"status": "saved", "figures": figures, "higherIsBetter": body.higher_is_better}


# =============================================================================
# Drill-down (the analytics upgrade, AU5): the records behind a figure.
# =============================================================================
class DrillIn(BaseModel):
    page: str
    panel: str
    item: dict = Field(default_factory=dict)
    range_key: Optional[str] = Field(None, alias="range")
    frm: Optional[str] = Field(None, alias="from")
    to: Optional[str] = None
    record: Optional[dict] = None          # {"entity", "id"} on a record tab
    host: Optional[str] = None             # a hosted page's host (topic 124, analytics/hosts.py)
    offset: int = 0
    filters: Optional[dict] = None         # {filter key: value}, the page's filter bar (AU7)

    model_config = {"populate_by_name": True}


def _full_list(user: dict, page: PageSpec) -> bool:
    """CRM administrators and the page's full-list teams see full lists (AU5)."""
    if user.get("isAdmin"):
        return True
    teams = (page.options or {}).get("full_list_teams") or []
    return bool(teams) and is_member(user, list(teams))


async def _drill_context(body: DrillIn, request: Request):
    """Gate the click exactly as the page it came from, and return what the
    drill-down needs: (user, settings, page, panel, spec, time range, record)."""
    from .registry import switched_off as _off

    settings = get_settings()
    _upgrade_on()
    store = _store(request)
    record = None
    if body.host:
        # A hosted page (topic 124): gated exactly as the page itself, by the
        # host's team; the Analytics view team is never consulted.
        user, settings, _host, page = await _hosted_page(request, body.host, body.page)
    elif body.record:
        user = _signed_in(request)
        entity, rid = str(body.record.get("entity") or ""), str(body.record.get("id") or "")
        if entity not in _BUILDER_ENTITY_SET or not rid:
            raise HTTPException(status_code=404, detail="Unknown record type.")
        try:
            await client_for(settings, user).get(entity, rid, select="id")
        except EspoError as exc:
            raise _record_crm_failure(request, exc)
        page = await _resolve_page(body.page, store)
        if page is None or page.scope != entity or not _can_view_record_page(user, page, settings):
            raise HTTPException(status_code=404, detail="Analytics page not found.")
        record = RecordRef(entity=entity, record_id=rid, value=rid)
    else:
        user = _require_user(request)
        page = await _resolve_page(body.page, store)
        if page is None or page.scope != "system":
            raise HTTPException(status_code=404, detail="Analytics page not found.")
        if not _can_view_page(user, page, settings):
            raise HTTPException(status_code=403, detail="You don't have access to this analytics page.")
    panel = next((p for p in page.panels if p.key == body.panel), None)
    if panel is None or (panel.visibility and not is_member(user, list(panel.visibility))) \
            or _off(panel.metric_key, settings):
        raise HTTPException(status_code=404, detail="That panel is not on this page.")
    lookup = await _metric_lookup(store)
    spec = lookup(panel.metric_key)
    if spec is None:
        raise HTTPException(status_code=404, detail="That panel's metric no longer exists.")
    from . import named

    # The grouping field's type is read with the organisation-wide key
    # (metadata only), or the member's own on a record page without one.
    meta = _system_client(settings) or (client_for(settings, user) if record is not None else None)
    if await named.withheld(user, settings, spec, meta):
        # A ranking, or a breakdown by a field that names, names people
        # (#133): its records and its download are refused as a panel this
        # member does not have.
        raise HTTPException(status_code=404, detail="That panel is not on this page.")
    tr = build_time_range(body.range_key or page.default_range, custom_from=body.frm,
                          custom_to=body.to, fiscal_first_month=fiscal_month(settings))
    return user, settings, page, panel, spec, tr, record, lookup


async def _drill_query(spec, item, ctx, lookup):
    """The records behind a click; a ratio opens its numerator's (AU8)."""
    from . import drill

    for _ in range(3):
        try:
            return spec, await drill.query_for(spec, item, ctx)
        except drill.CannotDrill as exc:
            if str(exc) not in ("ratio", "funnel"):
                raise
            agg = ((spec.drill_row() or {}).get("definition") or {}).get("aggregation") or {}
            part = agg.get("numerator") if str(exc) == "ratio" else (item or {}).get("key")
            nxt = lookup(part) if part else None
            if nxt is None:
                raise drill.CannotDrill(drill.CANNOT_NAME if str(exc) == "ratio" else
                                        "Click one step of the funnel to open its records.")
            spec, item = nxt, {}
    raise drill.CannotDrill(drill.CANNOT_NAME)


async def drill_listing(body: DrillIn, request: Request, *, all_rows: bool = False):
    """The drill-down list for one click (shared with the export, part 5)."""
    from . import drill
    from .registry import MetricContext

    user, settings, page, panel, spec, tr, record, lookup = await _drill_context(body, request)
    org = _system_client(settings)
    if settings.espo_dry_run or org is None:
        return panel, spec, {"available": False, "reason": drill.NO_CRM}
    full = record is None and _full_list(user, page)
    reader = org if full else client_for(settings, user)
    ctx = MetricContext(settings=settings, espo=org, time_range=tr, record=record)
    try:
        spec, q = await _drill_query(spec, body.item, ctx, lookup)
    except drill.CannotDrill as exc:
        return panel, spec, {"available": False, "reason": str(exc)}
    # The page's filters narrow the list as they narrow the figure (AU7).
    active, _ = await _filter_state(settings, page, {k: str(v) for k, v in (body.filters or {}).items()})
    if active:
        from . import filters as flt

        n = await flt.narrowing(q.entity, active, org)
        q.where += n.clauses
        q.id_sets += n.id_sets
        if n.missed:
            q.note = (q.note + " " if q.note else "") + "Not filtered by " + ", ".join(n.missed) + "."
    try:
        listing = await drill.read(q, reader=reader, org_espo=org, full=full,
                                   offset=max(0, int(body.offset or 0)), all_rows=all_rows)
    except EspoError as exc:
        if auth.session_expired(exc):
            clear_session(request)
            raise HTTPException(status_code=401, detail="Your session has expired — please sign in again.")
        log.warning("analytics drill failed: %s", exc)
        raise HTTPException(status_code=502, detail="Could not read the records just now — try again.")
    out = listing.payload()
    out["available"] = True
    out["title"] = panel.title
    # Only a figure that follows the date range is limited to it.
    out["range"] = tr.label if spec.time_aware else ""
    return panel, spec, out


@router.post("/drill")
async def drill_down(body: DrillIn, request: Request) -> dict:
    """The records behind a figure, a bar or a slice (AU5), a page at a time."""
    _, _, out = await drill_listing(body, request)
    return out


# =============================================================================
# Excel downloads (the analytics upgrade, AU6).
# =============================================================================
class ExportIn(DrillIn):
    compare: Optional[str] = None


async def _opts(f):
    from . import filters as flt

    return await flt.options_for(f, _system_client(get_settings()))


def _xlsx(data: bytes, name: str):
    from fastapi import Response

    from .export import XLSX

    return Response(data, media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "Cache-Control": "no-store"})


async def _log_export(user: dict, page: str, what: str, rows: int) -> None:
    """Each download is recorded in the action history (AU6)."""
    await _log_authoring(user, action_log.ACT_ANALYTICS_EXPORTED, page,
                         f"Downloaded {what}", details={"rows": rows})


@router.post("/export/panel")
async def export_panel(body: ExportIn, request: Request):
    """A panel's figures as shown (comparison and baseline included) and the
    records behind them that the viewer could see (AU5, AU6)."""
    from dataclasses import replace

    from . import export

    user, settings, page, panel, spec, tr, record, lookup = await _drill_context(body, request)
    store = _store(request)
    one = replace(page, panels=[panel])
    espo = client_for(settings, user) if record is not None else _system_client(settings)
    active, _ = await _filter_state(settings, page, {k: str(v) for k, v in (body.filters or {}).items()})
    rendered = await render_page(
        one, user=user, settings=settings, espo=espo, store=store, time_range=tr,
        record=record, metric_lookup=lookup, submission_store=_sub_store(request),
        compare_mode=_compare_mode(settings, page, body.compare),
        baselines=await _page_baselines(settings, store, one), active_filters=active)
    shown = (rendered.get("panels") or [None])[0]
    if shown is None:
        raise HTTPException(status_code=404, detail="That panel is not on this page.")
    _, _, records = await drill_listing(body.model_copy(update={"item": {}, "offset": 0}),
                                        request, all_rows=True)
    who = user.get("name") or user.get("userName") or ""
    parts = []
    for f, v in active:
        shown_as = next((o["label"] for o in await _opts(f) if o["value"] == v), v)
        parts.append(f"{f.label}: {shown_as}")
    words = "; ".join(parts)
    data = export.panel_workbook(shown, records, page_title=page.title, range_label=tr.label,
                                 who=who, filters=words)
    await _log_export(user, page.key, f"the panel “{panel.title}”",
                      len(records.get("rows") or []) if records.get("available") else 0)
    return _xlsx(data, export.file_name(panel.title))


@router.post("/export/drill")
async def export_drill(body: ExportIn, request: Request):
    """A drill-down list, every row the viewer could see (AU5, AU6)."""
    from . import export

    panel, _, listing = await drill_listing(body.model_copy(update={"offset": 0}), request, all_rows=True)
    user = current_user(request) or {}
    if not listing.get("available"):
        raise HTTPException(status_code=422, detail=listing.get("reason") or "Nothing to download.")
    title = panel.title + (f" — {listing['subtitle']}" if listing.get("subtitle") else "")
    data = export.list_workbook(listing, title=title, range_label=listing.get("range") or "",
                                who=user.get("name") or user.get("userName") or "")
    await _log_export(user, body.page, f"the records behind “{title}”", len(listing.get("rows") or []))
    return _xlsx(data, export.file_name(title))


@router.get("/admin/filter-fields")
async def admin_filter_fields(request: Request, entity: str = Query(...)) -> dict:
    """The fields a page filter may use on one record type (AU7): option
    lists, yes-or-no fields and links."""
    _admin(request)
    _upgrade_on()
    if entity not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=400, detail=f"Unsupported entity {entity!r}.")
    espo = _system_client(get_settings())
    if espo is None:
        return {"fields": [], "reason": "CRM metadata isn't available on this deployment."}
    try:
        defs = await espo.metadata(f"entityDefs.{entity}.fields") or {}
        links = await espo.metadata(f"entityDefs.{entity}.links") or {}
    except EspoError as exc:
        log.warning("analytics filter fields failed for %s: %s", entity, exc)
        raise HTTPException(status_code=502, detail="Could not read CRM field metadata.")
    out = []
    for name, spec in defs.items():
        ftype = (spec or {}).get("type") if isinstance(spec, dict) else None
        if ftype in ("enum", "multiEnum", "bool"):
            out.append({"field": name, "kind": ftype, "label": _humanize(name)})
    for name, spec in links.items():
        if isinstance(spec, dict) and spec.get("type") == "belongsTo" and spec.get("entity"):
            out.append({"field": name, "kind": "link", "label": f"{_humanize(name)} ({spec['entity']})"})
    out.sort(key=lambda f: f["label"])
    return {"entity": entity, "fields": out}


@router.get("/admin/filter-options")
async def admin_filter_options(request: Request, entity: str = Query(...), field: str = Query(...),
                               kind: str = Query(...)) -> dict:
    """What one filter could offer, for narrowing and its default (AU7)."""
    from . import filters as flt

    _admin(request)
    _upgrade_on()
    if entity not in _BUILDER_ENTITY_SET or kind not in flt.KINDS:
        raise HTTPException(status_code=400, detail="Unsupported filter.")
    f = flt.Filter("x", field, entity, field, kind)
    return {"options": await flt.options_for(f, _system_client(get_settings()))}


# =============================================================================
# The ratio shortcut (the analytics upgrade, AU8): "Share of these records".
# =============================================================================
class ShareIn(BaseModel):
    name: str = Field(min_length=1)
    entity: str
    filters: list[dict] = Field(default_factory=list)        # the whole: every record counted
    part_filters: list[dict] = Field(default_factory=list)   # the part: added to the whole's
    cache_mode: str = "cached"


@router.post("/admin/metrics/share")
async def admin_share_metric(body: ShareIn, request: Request) -> dict:
    """Build and save both parts and the ratio in one step: a count of the
    records, a count of the share of them, and the share as a percentage."""
    user = _admin(request)
    _upgrade_on()
    store = _admin_store(request)
    if body.entity not in _BUILDER_ENTITY_SET:
        raise HTTPException(status_code=422, detail=f"Unsupported entity {body.entity!r}.")
    if not body.part_filters:
        raise HTTPException(status_code=422, detail="Say which records make the share: add at least "
                            "one filter under “The share is the records where”.")
    name = body.name.strip()
    names = {"all": f"{name} — all records", "part": f"{name} — the share", "ratio": name}
    keys = {k: _slug(v) for k, v in names.items()}
    for k in keys.values():
        if not k or k in METRIC_REGISTRY or await store.get_metric_by_key(k):
            raise HTTPException(status_code=409, detail=f"A metric with key {k!r} already exists. "
                                "Choose another name.")
    base = {"source": "crm", "result_shape": "scalar", "default_viz": "stat", "entity": body.entity,
            "applies_to": ["system"], "context_param": None,
            "cache_mode": body.cache_mode if body.cache_mode in ("live", "cached") else "cached",
            "refresh_seconds": 0, "time_aware": False,
            "created_by": user["userName"], "updated_by": user["userName"]}
    whole = list(body.filters)
    rows = []
    for k, filters in (("all", whole), ("part", whole + list(body.part_filters))):
        rows.append(await store.create_metric(dict(base, key=keys[k], name=names[k],
            description="Made by “Share of these records”.",
            definition={"filters": filters, "aggregation": {"kind": "count"}})))
    ratio = await store.create_metric(dict(base, key=keys["ratio"], name=names["ratio"],
        description=f"The share: “{names['part']}” of “{names['all']}”.",
        definition={"filters": [], "aggregation": {"kind": "ratio", "numerator": keys["part"],
                                                    "denominator": keys["all"], "as": "percent"}}))
    for r in rows + [ratio]:
        await _log_authoring(user, action_log.ACT_ANALYTICS_METRIC_SAVED, r["key"],
                             f"Created metric “{r['name']}” (Share of these records)")
    return {"metric": ratio, "parts": rows}


# =============================================================================
# The Analytics agent (the analytics upgrade, AU9).
# =============================================================================
def _anthropic(request: Request, settings: Settings):
    factory = getattr(request.app.state, "anthropic_client", None)
    if factory is not None:
        return factory()
    import anthropic

    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key, timeout=120.0, max_retries=1)


def _uid(user: dict) -> str:
    return str(user.get("userId") or user.get("userName") or "")


def _agent_gate(request: Request):
    """Every analytics viewer may use the agent (AU9), while its switch is on
    and the analytics database is there to keep the drafts."""
    settings = get_settings()
    if not settings.analytics_agent:
        raise HTTPException(status_code=404, detail="The Analytics agent is switched off.")
    user = _require_user(request)
    store = _store(request)
    if store is None or not hasattr(store, "agent_save"):
        raise HTTPException(status_code=503, detail="The Analytics agent needs the analytics database.")
    return user, settings, store


def _agent_full(user: dict, settings: Settings) -> bool:
    """CRM administrators and ANALYTICS_AGENT_FULL_TEAMS compute agent charts
    with the organisation-wide key; everyone else with their own access."""
    return bool(user.get("isAdmin")) or is_member(user, settings.analytics_agent_full_teams_list)


def _access_words(full: bool) -> str:
    return "the organisation-wide figures" if full else "your own CRM access"


async def _agent_state(request: Request, settings: Settings, store) -> tuple[bool, str]:
    from . import agent

    words = agent.unavailable_reason(
        settings, has_client=getattr(request.app.state, "anthropic_client", None) is not None)
    if not words:
        try:
            spent = await store.agent_spent_this_month()
        except Exception:  # noqa: BLE001 — a database fault never opens the budget
            log.exception("analytics agent: the month's spend could not be read")
            return False, agent.UNAVAILABLE
        if spent >= float(settings.analytics_agent_monthly_budget or 0):
            words = agent.SPENT
    return not words, words


def _draft_view(row: dict, user: dict, settings: Settings) -> dict:
    d = row.get("draft") or {}
    return {"id": row["id"], "title": row.get("title") or "", "turns": row.get("turns") or [],
            "metric": d.get("metric"), "preview": d.get("preview"), "status": row.get("status"),
            "metricKey": row.get("metric_key"), "userName": row.get("user_name"),
            "updatedAt": str(row.get("updated_at") or ""),
            "computedWith": d.get("computedWith") or _access_words(_agent_full(user, settings))}


async def _own_draft(store, draft_id: str, user: dict) -> dict:
    row = await store.agent_get(draft_id)
    if row is None or row.get("user_id") != _uid(user):
        raise HTTPException(status_code=404, detail="That conversation is not yours, or it was deleted.")
    return row


@router.get("/agent")
async def agent_home(request: Request) -> dict:
    """Whether the agent can answer, and the viewer's own conversations."""
    user, settings, store = _agent_gate(request)
    try:
        await store.agent_prune()
    except Exception as exc:  # noqa: BLE001 — the pane still opens
        log.warning("analytics agent: prune failed: %s", exc)
    ok, words = await _agent_state(request, settings, store)
    rows = await store.agent_list(_uid(user))
    return {"available": ok, "words": words, "canAuthor": _can_author(user, settings),
            "computedWith": _access_words(_agent_full(user, settings)),
            "drafts": [{"id": r["id"], "title": r.get("title") or "", "status": r.get("status"),
                        "updatedAt": str(r.get("updated_at") or "")} for r in rows]}


@router.get("/agent/drafts/{draft_id}")
async def agent_draft(draft_id: str, request: Request) -> dict:
    user, settings, store = _agent_gate(request)
    return _draft_view(await _own_draft(store, draft_id, user), user, settings)


@router.delete("/agent/drafts/{draft_id}")
async def agent_delete(draft_id: str, request: Request) -> dict:
    user, _, store = _agent_gate(request)
    await _own_draft(store, draft_id, user)
    await store.agent_delete(draft_id)
    return {"status": "deleted"}


class AskIn(BaseModel):
    message: str = Field(max_length=2000)
    draft_id: Optional[str] = None
    range_key: Optional[str] = Field(None, alias="range")
    frm: Optional[str] = Field(None, alias="from")
    to: Optional[str] = None

    model_config = {"populate_by_name": True}


async def _agent_session(request: Request, user: dict, settings: Settings, store, body: AskIn):
    """The agent's tools for one question: the CRM's structure through the
    organisation-wide key (metadata only), previews as the viewer (AU9)."""
    from . import agent
    from .registry import MetricContext

    org = _system_client(settings)
    if org is None:
        raise HTTPException(status_code=503, detail="The Analytics agent needs a CRM connection.")
    full = _agent_full(user, settings)
    reader = org if full else client_for(settings, user)
    tr = build_time_range(body.range_key or "last12mo", custom_from=body.frm, custom_to=body.to,
                          fiscal_first_month=fiscal_month(settings))
    labels = dict(_builder_entities())
    field_cache: dict[str, dict] = {}

    async def record_types():
        return [{"recordType": e, "name": lbl} for e, lbl in _builder_entities()]

    async def fields(rt: str):
        if rt not in labels:
            raise ValueError(f"{rt} is not a record type a metric can count. Use list_record_types.")
        if rt not in field_cache:
            defs = await org.metadata(f"entityDefs.{rt}.fields") or {}
            links = await org.metadata(f"entityDefs.{rt}.links") or {}
            out = []
            for name, spec in defs.items():
                if not isinstance(spec, dict) or spec.get("disabled"):
                    continue
                ftype = spec.get("type")
                if ftype not in _FIELD_TYPES and ftype != "link":
                    continue
                f = {"name": name, "type": ftype}
                if ftype in _ENUM_TYPES:
                    f["options"] = [str(o) for o in (spec.get("options") or [])][:agent.OPTIONS_MAX]
                out.append(f)
            out.sort(key=lambda f: f["name"])
            field_cache[rt] = {"recordType": rt, "name": labels[rt], "fields": out,
                               "links": sorted([{"link": n, "to": d.get("entity")} for n, d in links.items()
                                                if isinstance(d, dict) and d.get("type") == "belongsTo"
                                                and d.get("entity")], key=lambda x: x["link"])}
        return field_cache[rt]

    async def metrics():
        rows = await store.list_metrics()
        out = [{"key": r["key"], "name": r["name"], "shape": r.get("result_shape"), "recordType": r.get("entity")}
               for r in rows if r.get("source") != SUPPRESSED]
        have = {m["key"] for m in out}
        out += [{"key": s.key, "name": s.name, "shape": s.shape,
                 "recordType": (s.builder_definition or {}).get("entity")}
                for s in METRIC_REGISTRY.values() if s.key not in have and not switched_off(s.key, settings)]
        return out

    lookup = await _metric_lookup(store)

    async def preview(draft: dict):
        try:
            mi = MetricIn(name=str(draft.get("name") or "Draft"), description=str(draft.get("description") or ""),
                          entity=str(draft.get("entity") or ""), definition=draft.get("definition") or {},
                          default_viz=draft.get("viz"))
            values = await _check_parts(_metric_values_from(mi), store)
        except HTTPException as exc:
            raise ValueError(f"The builder refused the draft: {exc.detail}")
        except Exception as exc:  # noqa: BLE001 — a malformed draft
            raise ValueError(f"The draft is not in the builder's form: {exc}")
        row = dict(values, key="__agent__", cache_mode="live")
        spec = builder_spec(row)
        ctx = MetricContext(settings=settings, espo=reader, store=None, time_range=tr, lookup=lookup)
        from datetime import datetime, timezone

        from .registry import unavailable as _unavailable

        try:
            computed = await spec.compute(ctx)
        except EspoError as exc:
            # The preview is computed with the viewer's own access (AU9): a
            # refusal is a fact to tell them, not a fault. The chart can
            # still be saved: a dashboard page computes it organisation-wide.
            what = labels.get(values.get("entity") or "", "these")
            if is_forbidden(exc):
                words = (f"Your own CRM access does not read {what} records, so this chart cannot "
                         "be computed for you here. Saved to a dashboard page, it is computed with "
                         "the organisation-wide figures.")
            else:
                log.warning("analytics agent preview failed: %s", exc)
                words = "The CRM could not be read just now. Try again in a minute."
            computed = _unavailable(values["result_shape"], words)
        result = computed.as_payload(computed_at=datetime.now(timezone.utc), cached=False)
        agg = (values.get("definition") or {}).get("aggregation") or {}
        types = {}
        if values.get("entity"):
            types = {f["name"]: f["type"] for f in (await fields(values["entity"]))["fields"]}
        shown = {"name": values["name"], "viz": values["default_viz"], "shape": values["result_shape"],
                 "result": result, "range": tr.label if values.get("time_aware") else "All time"}
        metric = {"name": values["name"], "description": values.get("description") or "",
                  "entity": values.get("entity"), "definition": values["definition"],
                  "viz": values["default_viz"]}
        return {"metric": metric, "shown": shown}, agent.masked(result, agent.label_kinds(
            values.get("entity") or "", agg, types))

    return agent.Session(record_types=record_types, fields=fields, metrics=metrics, preview=preview,
                         range_label=tr.label, access=_access_words(full),
                         upgrade=bool(settings.analytics_upgrade)), full


@router.post("/agent/ask")
async def agent_ask(body: AskIn, request: Request) -> dict:
    """One question to the agent: a draft and a preview, refined by
    conversation (AU9). Recorded in the action history."""
    from datetime import datetime, timezone

    from . import agent

    user, settings, store = _agent_gate(request)
    question = (body.message or "").strip()
    if not question:
        raise HTTPException(status_code=422, detail="Describe the chart you want first.")
    ok, words = await _agent_state(request, settings, store)
    if not ok:
        return {"answered": False, "words": words}
    row = await _own_draft(store, body.draft_id, user) if body.draft_id else {
        "user_id": _uid(user), "user_name": user.get("name") or user.get("userName"),
        "title": question[:120], "turns": [], "draft": {}, "status": "draft"}
    current = (row.get("draft") or {}).get("metric")
    session, full = await _agent_session(request, user, settings, store, body)
    outcome = await agent.answer(_anthropic(request, settings), session, question,
                                 model=agent.model_of(settings), draft=current,
                                 turns=row.get("turns") or [])
    try:
        await store.agent_spend(_uid(user), outcome.cost)
    except Exception:  # noqa: BLE001 — the viewer still gets the answer
        log.exception("analytics agent: the cost could not be kept")
    now = datetime.now(timezone.utc).isoformat()
    turns = list(row.get("turns") or [])
    turns.append({"role": "member", "text": question, "at": now})
    reply = outcome.answer or ("The agent could not answer just now. Try again in a minute. (" + outcome.error + ")")
    turns.append({"role": "agent", "text": reply, "at": now})
    draft = dict(row.get("draft") or {})
    if outcome.preview:
        draft.update(outcome.preview)       # {"metric", "shown"}
        draft["preview"] = draft.pop("shown")
        draft["computedWith"] = _access_words(full)
    saved = await store.agent_save({k: v for k, v in dict(row, turns=turns, draft=draft).items()
                                    if k not in ("updated_at",)})
    await _log_authoring(user, action_log.ACT_ANALYTICS_AGENT_ASKED, saved["id"],
                         "Asked the Analytics agent", details={"question": question[:500],
                                                              "cost": round(outcome.cost, 4)})
    log.info("analytics agent: %s, $%.4f", "answered" if outcome.answer else "failed", outcome.cost)
    return {"answered": bool(outcome.answer), "draft": _draft_view(saved, user, settings)}


@router.post("/agent/drafts/{draft_id}/suggest")
async def agent_suggest(draft_id: str, request: Request) -> dict:
    """"Ask an author to add this": the draft goes to the Manage view (AU9)."""
    user, settings, store = _agent_gate(request)
    row = await _own_draft(store, draft_id, user)
    if not (row.get("draft") or {}).get("metric"):
        raise HTTPException(status_code=422, detail="There is no chart in this conversation yet.")
    saved = await store.agent_save({"id": row["id"], "user_id": row["user_id"], "status": "suggested"})
    await _log_authoring(user, action_log.ACT_ANALYTICS_AGENT_SAVED, draft_id,
                         "Suggested an Analytics agent chart to the authors")
    return {"draft": _draft_view(saved, user, settings)}


class AgentSaveIn(BaseModel):
    name: Optional[str] = None
    page_key: Optional[str] = None


async def _save_agent_metric(row: dict, user: dict, store, name: Optional[str]) -> dict:
    """The draft saved to the library, through the builder's own checks."""
    m = (row.get("draft") or {}).get("metric")
    if not m:
        raise HTTPException(status_code=422, detail="There is no chart in this conversation yet.")
    if row.get("metric_key") and await store.get_metric_by_key(row["metric_key"]):
        return await store.get_metric_by_key(row["metric_key"])
    values = await _check_parts(_metric_values_from(MetricIn(
        name=(name or m.get("name") or "Agent chart").strip(), description=m.get("description") or "",
        entity=m.get("entity") or "", definition=m.get("definition") or {}, default_viz=m.get("viz"))), store)
    key = base = _slug(values["name"]) or "agent_chart"
    n = 2
    while key in METRIC_REGISTRY or await store.get_metric_by_key(key):
        key, n = f"{base}_{n}", n + 1
    values.update(key=key, created_by=user["userName"], updated_by=user["userName"])
    metric = await store.create_metric(values)
    await _log_authoring(user, action_log.ACT_ANALYTICS_AGENT_SAVED, key,
                         f"Saved the Analytics agent's chart “{values['name']}” to the library")
    return metric


@router.post("/agent/drafts/{draft_id}/save")
async def agent_save_to_library(draft_id: str, body: AgentSaveIn, request: Request) -> dict:
    """Authors: Save to library (AU9)."""
    user, settings, store = _agent_gate(request)
    if not _can_author(user, settings):
        raise HTTPException(status_code=403, detail="Saving to the library is for the analytics authors. "
                            "Use Ask an author to add this.")
    row = await _own_draft(store, draft_id, user)
    metric = await _save_agent_metric(row, user, store, body.name)
    saved = await store.agent_save({"id": row["id"], "user_id": row["user_id"], "status": "saved",
                                    "metric_key": metric["key"]})
    return {"metric": metric, "draft": _draft_view(saved, user, settings)}


@router.post("/agent/drafts/{draft_id}/add-to-page")
async def agent_add_to_page(draft_id: str, body: AgentSaveIn, request: Request) -> dict:
    """Authors: Add to a page (AU9): saved to the library, then placed as a
    panel at the end of the page (a built-in page becomes its editable copy)."""
    user, settings, store = _agent_gate(request)
    if not _can_author(user, settings):
        raise HTTPException(status_code=403, detail="Adding to a page is for the analytics authors. "
                            "Use Ask an author to add this.")
    row = await _own_draft(store, draft_id, user)
    page_row = await store.get_page_by_key(body.page_key or "")
    if page_row is None and get_page(body.page_key or "") is not None:
        page_row = (await customize_page(body.page_key, request))["page"]
    if page_row is None or (page_row.get("scope") or "system") != "system":
        raise HTTPException(status_code=404, detail="Choose a dashboard page.")
    metric = await _save_agent_metric(row, user, store, body.name)
    panels = list(page_row.get("panels") or [])
    panels.append({"key": _slug(metric["name"]) or metric["key"], "title": metric["name"],
                   "metric_key": metric["key"], "viz": metric["default_viz"], "width": 6,
                   "visibility": None, "config": {}})
    await store.update_page(page_row["id"], {"panels": panels, "updated_by": user["userName"]})
    await _log_authoring(user, action_log.ACT_ANALYTICS_PAGE_SAVED, page_row["key"],
                         f"Added the Analytics agent's chart “{metric['name']}” to “{page_row['title']}”")
    saved = await store.agent_save({"id": row["id"], "user_id": row["user_id"], "status": "saved",
                                    "metric_key": metric["key"]})
    return {"metric": metric, "page": page_row["key"], "draft": _draft_view(saved, user, settings)}


@router.post("/agent/drafts/{draft_id}/export")
async def agent_export(draft_id: str, request: Request):
    """The agent's chart as an Excel workbook (AU6, AU9)."""
    from . import export

    user, settings, store = _agent_gate(request)
    row = await _own_draft(store, draft_id, user)
    d = row.get("draft") or {}
    if not d.get("preview"):
        raise HTTPException(status_code=422, detail="There is no chart in this conversation yet.")
    shown = d["preview"]
    data = export.panel_workbook(
        {"title": shown.get("name"), "result": shown.get("result")},
        {"available": False, "reason": "An agent chart has no record list. Once an author adds it "
                                       "to a page, click its figure to open the records."},
        page_title="Analytics agent", range_label=shown.get("range") or "",
        who=user.get("name") or user.get("userName") or "")
    await _log_export(user, "agent", f"the Analytics agent's chart “{shown.get('name')}”", 0)
    return _xlsx(data, export.file_name(shown.get("name") or "agent-chart"))


@router.get("/admin/suggestions")
async def admin_suggestions(request: Request) -> dict:
    """The Manage view's suggestions: agent charts viewers asked an author to add."""
    user = _admin(request)
    settings = get_settings()
    store = _admin_store(request)
    if not settings.analytics_agent or not hasattr(store, "agent_list"):
        return {"suggestions": []}
    rows = await store.agent_list(status="suggested")
    return {"suggestions": [dict(_draft_view(r, user, settings), userName=r.get("user_name"))
                            for r in rows]}


@router.post("/admin/suggestions/{draft_id}/dismiss")
async def admin_dismiss_suggestion(draft_id: str, request: Request) -> dict:
    user = _admin(request)
    store = _admin_store(request)
    row = await store.agent_get(draft_id)
    if row is None or row.get("status") != "suggested":
        raise HTTPException(status_code=404, detail="That suggestion is gone.")
    await store.agent_save({"id": row["id"], "user_id": row["user_id"], "status": "dismissed"})
    await _log_authoring(user, action_log.ACT_ANALYTICS_AGENT_SAVED, draft_id,
                         f"Dismissed the suggestion “{row.get('title') or ''}”")
    return {"status": "dismissed"}
