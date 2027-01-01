"""Feature readiness — is this feature actually able to work? (plan §5, phase 2)

A flag being on is not the same as a feature running. Two failure classes have
cost real time here and both are invisible from the settings row alone:

* the flag is set on **web** when the **worker** is what does the work — the
  classic "the feature is on but nothing happens"; and
* the feature is on but its **CRM field does not exist yet**, so it stays dark
  by design (the standard feature-detected pattern) with nothing saying so.

So each feature declares what it needs, and this module reports it: the flag,
the settings that must be non-empty, the CRM fields that must exist, which
process reads it, and — for worker features — how long ago the worker last beat.

Read-only and best-effort throughout: a CRM probe that fails reports "unknown",
never an error page.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from core.config import Settings
from core.espo import EspoClient

log = logging.getLogger("cbm_intake.setup.readiness")


@dataclass(frozen=True)
class Feature:
    key: str
    name: str
    flag: str
    component: str  # web | worker | both
    requires: tuple[str, ...] = ()          # settings that must be non-empty
    crm_fields: tuple[tuple[str, str], ...] = ()   # (entity, field)
    crm_entities: tuple[str, ...] = ()
    needs_database: bool = False
    note: str = ""
    blockers: tuple[str, ...] = field(default=())


FEATURES: tuple[Feature, ...] = (
    Feature(
        key="newsletter_form", name="Newsletter signup form", flag="newsletter_form", component="web",
        crm_fields=(("Contact", "cMarketingOptIn"),),
        note="A subscriber is a Contact with marketing consent; the mailing-list sync "
             "passes them on. The lead source Newsletter signup and the receipt form "
             "value Newsletter come from crm-plans/chapter-website.json.",
    ),
    Feature(
        key="member_registration", name="Member registration form", flag="member_registration",
        component="both",
        crm_fields=(("CMentorProfile", "mentorType"),),
        note="A member who does not mentor registers at /member/ and becomes a Member "
             "candidate in Mentor Administration. The lead source Member application and "
             "the receipt form value Member Application come from "
             "scripts/plans/member-application-options.json.",
    ),
    Feature(
        key="terms_at_sign_in", name="Accept the terms at sign-in", flag="terms_at_sign_in",
        component="web", requires=("espo_provision_username", "espo_provision_password"),
        crm_fields=(("User", "cTermsAcceptedOn"), ("Contact", "cTermsAcceptedOn")),
        note="Until every check here passes, nobody is shown the page and everyone goes "
             "straight in. The same holds while either CRM field is Read-only, or the "
             "provisioning account is not an administrator. The fields come from "
             "crm-plans/terms-accepted.json; the account records each acceptance on the "
             "person's sign-in.",
    ),
    Feature(
        key="form_framing", name="Forms in website frames", flag="form_framing", component="web",
        requires=("website_origins",),
        note="Every website that frames a form must be in Chapter website addresses "
             "first, or its forms go blank. Cleveland's website frames three forms.",
    ),
    Feature(
        key="website", name="Chapter website connection", flag="website_api", component="web",
        requires=("website_origins",),
        note="Public by design: serves the Website group, its images and the key pages at "
             "/api/website/…. Chapter website addresses decides which website may run the "
             "mentor search from a visitor's browser. Images need a database.",
    ),
    Feature(
        key="analytics", name="Analytics", flag="analytics_enabled", component="both",
        note="Mount-time — a change needs a redeploy. Cached results need a database.",
    ),
    Feature(
        key="events", name="Events & Webinars", flag="events_enabled", component="both",
        crm_entities=("CEvent", "CEventRegistration"),
        crm_fields=(("CEvent", "publishToWebsite"), ("CEvent", "slug")),
        note="publishToWebsite is the entire boundary to the public website.",
    ),
    Feature(
        key="events_public", name="Public programme pages", flag="events_public_api",
        component="web",
        note="Unauthenticated, and it serves the visitor-facing pages at /webinars/ "
             "as well as the read API — this is the switch the marketing site's "
             "redirect lands on. Also requires a live CRM: there is nothing to "
             "serve in dry-run.",
    ),
    Feature(
        key="events_library", name="Recorded webinar library", flag="",
        component="web",
        requires=("youtube_api_key", "youtube_playlist_id"),
        note="The library on the public page is built from events carrying a "
             "recording link. Until scripts/import_youtube_events.py has been run "
             "against the playlist there are none, and the panel renders empty "
             "where the old website page showed a full library. The two settings "
             "below are needed ONLY by that import — the page derives thumbnails "
             "from the video id with no key and no API call.",
    ),
    Feature(
        key="events_reminders", name="Event reminder emails", flag="events_reminders",
        component="worker",
        note="The only time-driven follow-up. Needs the EventReminder template in "
             "the CRM — every send refuses by name until it exists — and the "
             "shared mailbox the other four kinds send as.",
    ),
    Feature(
        key="zoom", name="Zoom webinars", flag="zoom_events", component="both",
        # Read through core/zoom.webinars_account (_requirement_rows): on Zoom
        # Meetings' account these are Zoom Meetings' credentials (EH7).
        requires=("zoom_account_id", "zoom_client_id", "zoom_client_secret",
                  "zoom_host_email"),
        note="Public webinars only — never mentor 1:1 sessions. On the same account "
             "as Zoom Meetings, Zoom Meetings' app and event host user are used.",
    ),
    Feature(
        key="zoom_meetings", name="Zoom meetings", flag="zoom_meetings_events",
        component="both",
        requires=("zoom_meetings_account_id", "zoom_meetings_client_id",
                  "zoom_meetings_client_secret", "zoom_event_host_email"),
        note="Events hosted on Zoom Meetings — never mentor 1:1 sessions.",
    ),
    Feature(
        key="gmail", name="Gmail sync", flag="gmail_sync", component="both",
        requires=("google_service_account_json", "google_delegated_admin"),
        crm_entities=("CConversation", "CCommunication"),
        note="The delegated subject must be a real licensed mailbox — a group 403s.",
    ),
    Feature(
        key="digest", name="Daily email digest", flag="comms_digest", component="worker",
        requires=("ops_mailbox",), needs_database=True,
    ),
    Feature(
        key="inbound", name="Inbound info@ capture", flag="ops_mailbox",
        component="worker", requires=("ops_mailbox",), needs_database=True,
        note="Only ONE environment may poll the shared mailbox — setting it on both "
             "double-captures every thread.",
    ),
    Feature(
        key="gcal", name="Google Calendar events", flag="gcal_events", component="web",
        requires=("google_service_account_json",),
        crm_fields=(("CSession", "googleCalendarEventId"),),
    ),
    Feature(
        key="calendar_reminders", name="Calendar meetings without a session",
        flag="calendar_reminders", component="web",
        requires=("gcal_events", "session_invitations", "home_v2", "home_reminder_rules",
                  "member_settings"),
        crm_fields=tuple(("CSession", f) for f in (
            "googleCalendarEventId", "calendarOrganizerId", "invitationStatus",
            "invitationSentAt", "invitationSentBy", "invitationNote", "invitationMessage",
            "meetingTranscribed")),
        needs_database=True,
        note="Members see a Calendar reminder for a coming meeting with no session, and "
             "switch it off for themselves in My settings. Does nothing until every setting "
             "above is on and every field exists.",
    ),
    Feature(
        key="meet", name="Meet transcripts", flag="meet_transcripts", component="both",
        requires=("google_service_account_json",),
        crm_fields=(("CSession", "sessionTranscription"), ("CSession", "transcriptDocUrl")),
        note="Needs the meetings.space.created DWD scope. Switching this on without "
             "it shows mentors a transcription failure on every Scheduled save.",
    ),
    Feature(
        key="campaigns", name="Marketing Management", flag="campaigns_enabled",
        component="both", needs_database=True,
        crm_entities=("CProspect", "COutreachCampaign", "COutreachTouch"),
        crm_fields=(("Contact", "cSmsOptIn"), ("Contact", "cFunnelStage"),
                    ("Account", "cFunnelStage"), ("CEngagement", "referringPartners")),
        note="Prospect marketing Phase 1. The links and the import ledger live in "
             "the application database; the mail vendor defaults to the dry run.",
    ),
    Feature(
        key="ai_research", name="AI research", flag="enrichment_ai", component="both",
        requires=("anthropic_api_key",), needs_database=True,
        crm_entities=("CEnrichmentFinding",),
        note="Lead enrichment phase 2. Staff start every run; the worker researches the "
             "queue. Spending stops at the monthly budget.",
    ),
    Feature(
        key="lead_fit", name="Lead fit scores", flag="enrichment_free_pass",
        component="worker", requires=("chapter_counties",),
        crm_entities=("CProspect",),
        crm_fields=tuple(("CProspect", f) for f in (
            "fitScore", "fitGate", "fitCounty", "fitOperating", "fitSegment",
            "fitFindability", "fitReasons", "fitScoredAt", "fitRuleVersion")),
        note="Lead enrichment phase 1 (prds/lead-enrichment/). Without the service "
             "area counties every lead passes the gate. The web check has its own "
             "switch, Lead web checks.",
    ),
    Feature(
        key="mailing", name="Mailing list sync", flag="mailing_sync",
        component="worker",
        requires=("mailing_client_id", "mailing_client_secret"), needs_database=True,
        note="The CRM's opted-in contacts mirrored to the mailing service's list. "
             "The credential here is a GRANT, not a key: after the client ID and "
             "secret are set, an administrator connects the account below.",
    ),
    Feature(
        key="fathom", name="Fathom transcripts", flag="fathom_transcripts",
        component="worker", requires=("fathom_api_key",),
        crm_fields=(("CSession", "sessionTranscription"),),
    ),
    Feature(
        key="gdrive", name="Google Drive documents", flag="gdrive_docs", component="both",
        requires=("google_service_account_json", "gdrive_shared_drive_id"),
        needs_database=True,
    ),
    Feature(
        key="provisioning", name="Mentor provisioning", flag="mentor_provision_users",
        component="web", requires=("espo_provision_username", "espo_provision_password"),
        note="Two events: the Google account at Accepted-Provisional (which then moves "
             "the mentor to Provisional), the CRM login at Approved/Active. EspoCRM "
             "makes User creation admin-only, so this runs as the dedicated admin "
             "service account. Creating the account also needs the Google Workspace "
             "connection; the members group is skipped unless an address is set.",
    ),
    Feature(
        key="contact_link", name="Logins linked to their Contacts", flag="user_contact_link",
        component="worker", requires=("espo_provision_username", "espo_provision_password"),
        crm_fields=(("User", "cLinkedContact"),),
        note="User Administration phase 3a. The worker links each person's login to "
             "the Contact of the mentor profile it is on. Only a CRM administrator may "
             "change another person's login, so the worker needs the administrator "
             "sign-in: enter it on this page so both components have it.",
    ),
    Feature(
        key="central_reporting", name="Central services — this chapter's connection",
        flag="central_reporting", component="both", requires=("central_services_url",),
        needs_database=True,
        note="The worker sends the enrollment code once, keeps the token encrypted, and "
             "checks in with the central system every five minutes. Check now does both at once.",
    ),
    Feature(
        key="central_resources", name="Central resources", flag="central_resources",
        component="both", needs_database=True,
        requires=("resources_storage_region", "resources_storage_bucket",
                  "resources_storage_key_id", "resources_storage_secret"),
        note="The network's resources, held on this central system. The storage bucket must be "
             "private; a public one is refused.",
    ),
    Feature(
        key="resources", name="Resources", flag="resources", component="web",
        requires=("central_services_url",),
        note="Every member's Resources application. The files and records are the central "
             "system's, asked for each time.",
    ),
    Feature(
        key="async", name="Asynchronous delivery", flag="async_delivery",
        component="both", needs_database=True,
    ),
    Feature(
        key="actionlog", name="Action history", flag="", component="both",
        crm_entities=("CActionLog",),
        note="Feature-detected: the stream note always posts; the reporting row waits "
             "for the CRM entity.",
    ),
)


async def _crm_snapshot(settings: Settings) -> Optional[dict[str, Any]]:
    """Entity + field existence in one pass. None when we cannot ask the CRM."""
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    client = EspoClient(
        settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
    )
    wanted_entities: set[str] = set()
    for feature in FEATURES:
        wanted_entities.update(feature.crm_entities)
        wanted_entities.update(entity for entity, _ in feature.crm_fields)
    try:
        scopes = await client.metadata("scopes")
    except Exception as exc:  # noqa: BLE001 — probe: unknown, never an error page
        log.debug("readiness: scopes probe failed: %s", exc)
        return None
    present = {e for e in wanted_entities if isinstance(scopes, dict) and e in scopes}

    async def _fields(entity: str) -> tuple[str, set[str]]:
        # A many-to-many link (``CEngagement.referringPartners``) may have no
        # field of the same name, so a declared name is found among the links
        # as well as the fields (#133: Marketing Management read as blocked).
        try:
            defs = await client.metadata(f"entityDefs.{entity}") or {}
            names = set(defs.get("fields") or {}) | set(defs.get("links") or {})
            return entity, names
        except Exception as exc:  # noqa: BLE001
            log.debug("readiness: %s fields probe failed: %s", entity, exc)
            return entity, set()

    results = await asyncio.gather(*(_fields(e) for e in sorted(present)))
    return {"entities": present, "fields": dict(results)}


#: Zoom Webinars' four settings, and where core/zoom.webinars_account finds
#: each one's value.
_WEBINAR_FIELDS = {"zoom_account_id": "account_id", "zoom_client_id": "client_id",
                   "zoom_client_secret": "client_secret", "zoom_host_email": "host"}


def _requirement_rows(feature: Feature, settings: Settings) -> list[dict[str, Any]]:
    rows = []
    account = None
    if feature.key == "zoom":
        from core.zoom import webinars_account

        account = webinars_account(settings)
    for key in feature.requires:
        value = getattr(settings, key, None)
        if account is not None and key in _WEBINAR_FIELDS:
            value = getattr(account, _WEBINAR_FIELDS[key])
        if isinstance(value, bool):     # a switch this one needs: named as the Settings tab names it
            from core.settings_registry import BY_KEY

            rows.append({"kind": "setting", "label": f"{BY_KEY[key].label} ({key})", "ok": value,
                         "detail": "on" if value else "off: switch it on first"})
            continue
        rows.append({
            "kind": "setting",
            "label": key,
            # Never the value — several of these are secrets.
            "ok": bool(value),
            "detail": "set" if value else "not set",
        })
    if feature.needs_database:
        rows.append({
            "kind": "database",
            "label": "DATABASE_URL",
            "ok": bool(settings.database_url),
            "detail": "attached" if settings.database_url else "not attached",
        })
    return rows


def _crm_rows(feature: Feature, crm: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for entity in feature.crm_entities:
        if crm is None:
            rows.append({"kind": "entity", "label": entity, "ok": None, "detail": "unknown"})
        else:
            ok = entity in crm["entities"]
            rows.append({
                "kind": "entity", "label": entity, "ok": ok,
                "detail": "present" if ok else "missing",
            })
    for entity, fname in feature.crm_fields:
        if crm is None:
            rows.append({
                "kind": "field", "label": f"{entity}.{fname}", "ok": None,
                "detail": "unknown",
            })
            continue
        fields = crm["fields"].get(entity)
        if fields is None:
            rows.append({
                "kind": "field", "label": f"{entity}.{fname}", "ok": False,
                "detail": f"{entity} missing",
            })
        else:
            ok = fname in fields
            rows.append({
                "kind": "field", "label": f"{entity}.{fname}", "ok": ok,
                "detail": "present" if ok else "missing — feature stays dark",
            })
    return rows


def _code_field_check(summary: dict[str, Any]) -> dict[str, Any]:
    """The lead-code custom field, as the last push found it (build plan
    § 7d.2). Read from the stored summary — the panel never calls the vendor."""
    state = str(summary.get("customField") or "")
    if not state:
        return {"kind": "connection", "label": "custom field cbm_lead_code", "ok": None,
                "detail": "not checked yet — the next mailing push checks it"}
    if state.startswith("missing"):
        return {"kind": "connection", "label": "custom field cbm_lead_code", "ok": False,
                "detail": "custom field missing" + state[len("missing"):]}
    if state.startswith("the CRM"):
        return {"kind": "connection", "label": "custom field cbm_lead_code", "ok": None,
                "detail": f"not used — {state}"}
    if state == "recreated":
        return {"kind": "connection", "label": "custom field cbm_lead_code", "ok": True,
                "detail": "custom field missing at the last push — it was deleted at the mailing "
                          "service and the push made it again; links in notices sent before then "
                          "carry no code"}
    return {"kind": "connection", "label": "custom field cbm_lead_code", "ok": True, "detail": state}


async def _mailing_block(settings: Settings, mailing_store: Any) -> dict[str, Any]:
    """The connection state and the redirect address the panel shows (plan § 11.4).

    The connection is a grant, so no other feature has this line. ``connection``
    is never a token — ``Connection.as_dict`` carries none.
    """
    redirect = settings.mailing_redirect_uri
    block: dict[str, Any] = {
        "redirectUri": redirect,
        "connection": None,
        "storeAvailable": mailing_store is not None,
    }
    if mailing_store is None:
        block["check"] = {"kind": "connection", "label": "connection", "ok": None,
                          "detail": "no database, or no encryption key — cannot hold a connection"}
        return block
    try:
        conn = await mailing_store.get()
    except Exception as exc:  # noqa: BLE001 — best effort, never an error page
        log.debug("readiness: mailing connection unreadable: %s", exc)
        block["check"] = {"kind": "connection", "label": "connection", "ok": None,
                          "detail": "could not be read"}
        return block
    if conn is None:
        block["check"] = {"kind": "connection", "label": "connection", "ok": False,
                          "detail": "not connected"}
    elif conn.usable:
        block["fieldCheck"] = _code_field_check(conn.last_push_summary or {})
        block["connection"] = conn.as_dict()
        block["check"] = {"kind": "connection", "label": "connection", "ok": True,
                          "detail": "connected as " + (conn.account_label or "the mailing account")}
    else:
        block["connection"] = conn.as_dict()
        block["check"] = {"kind": "connection", "label": "connection", "ok": False,
                          "detail": "needs re-authorisation"
                                    + (f": {conn.last_error}" if conn.last_error else "")}
    return block


async def central_block(settings: Settings, link: Any = None) -> dict[str, Any]:
    """This chapter's link to the central system, in words (central services
    phase 1): what the Feature readiness card shows. Never the token.

    ``production`` is the second connection's block
    (prds/169-central-modes-plan.md): there only while that connection is
    switched on, or while reports saved for it still wait."""
    from reporting import service as reporting
    from reporting.store import FIRST, PRODUCTION

    block = await _connection_block(settings, FIRST, link)
    try:
        from comms import template_sync

        block["templates"] = await template_sync.status(settings)
    except Exception as exc:  # noqa: BLE001 — best effort, never an error page
        log.debug("readiness: shared email templates unreadable: %s", exc)
    production = await _connection_block(settings, PRODUCTION)
    if reporting.switched_on(settings, PRODUCTION) or production["reportsWaiting"]:
        block["production"] = production
    return block


async def _connection_block(settings: Settings, connection: str, link: Any = None) -> dict[str, Any]:
    """One connection's part of :func:`central_block`."""
    from reporting import service as reporting
    from reporting.store import FIRST, PRODUCTION, link_store

    if link is None and (connection == FIRST or reporting.switched_on(settings, connection)):
        store = link_store(settings, connection)
        try:
            link = await store.get() if store is not None else None
        except Exception as exc:  # noqa: BLE001 — best effort, never an error page
            log.debug("readiness: central link unreadable: %s", exc)
            link = None
    block = reporting.status(settings, link, connection)
    # Phase 3 (CS8, CS20): whether Help's report buttons go to the central
    # system, and how many reports wait here to be sent.
    from reporting import delivery
    from reporting.store import queue_store

    block["reportsOn"] = delivery.can_report(settings, link, connection)
    block["reportsWaiting"] = None
    queue = queue_store(settings)
    if queue is not None:
        try:
            block["reportsWaiting"] = await queue.waiting(connection)
        except Exception as exc:  # noqa: BLE001 — best effort, never an error page
            log.debug("readiness: report queue unreadable: %s", exc)
    detail = block["summary"] + (f" {block['message']}" if block.get("message") else "")
    label = "production central system" if connection == PRODUCTION else "central system"
    block["check"] = {"kind": "connection", "label": label, "ok": block["ok"],
                      "detail": detail}
    return block


async def readiness_payload(
    settings: Settings, store: Any = None, mailing_store: Any = None
) -> dict[str, Any]:
    """One row per feature: flag, requirements, CRM prerequisites, component."""
    crm = await _crm_snapshot(settings)
    mailing = await _mailing_block(settings, mailing_store)
    central = await central_block(settings)

    heartbeat_age: Optional[float] = None
    if store is not None:
        try:
            metrics = await store.metrics()
            heartbeat_age = metrics.get("workerHeartbeatAgeSeconds")
        except Exception as exc:  # noqa: BLE001 — best effort
            log.debug("readiness: worker heartbeat unavailable: %s", exc)

    worker_stale = (
        heartbeat_age is None or heartbeat_age > settings.worker_heartbeat_alert_seconds
    )

    # What the worker itself runs with (plan § 8 item 1): a switch can be on for
    # the web part and off for the worker, which this page could not see.
    from core import worker_switches

    worker_report: Optional[dict[str, Any]] = None
    if store is not None and hasattr(store, "worker_report"):
        try:
            worker_report = await store.worker_report()
        except Exception as exc:  # noqa: BLE001 — best effort
            log.debug("readiness: worker report unavailable: %s", exc)
    mismatched = {
        row["key"]: row
        for row in worker_switches.mismatches(settings, (worker_report or {}).get("switches"))
    }

    features = []
    for feature in FEATURES:
        on = bool(getattr(settings, feature.flag, False)) if feature.flag else True
        checks = _requirement_rows(feature, settings) + _crm_rows(feature, crm)
        if feature.flag in mismatched:
            row = mismatched[feature.flag]
            row.setdefault("cards", []).append(feature.name)
            checks.append({"kind": "worker", "label": "the worker",
                           "ok": True if row["expected"] else False,
                           "detail": worker_switches.words(row)})
        if feature.key == "central_reporting" and on:
            checks.append(central["check"])
            if central.get("production", {}).get("on"):
                checks.append(central["production"]["check"])
        if feature.key == "terms_at_sign_in":
            from core import terms

            missing = terms.documents_to_set(settings)
            checks.append({"kind": "setting", "label": "this chapter's own documents",
                           "ok": not missing,
                           "detail": "set" if not missing else "not set: " + "; ".join(missing)})
        if feature.key == "mailing":
            checks.append(mailing["check"])
            if settings.campaign_list_sync and mailing.get("fieldCheck"):
                checks.append(mailing["fieldCheck"])
        unmet = [c for c in checks if c["ok"] is False]
        unknown = [c for c in checks if c["ok"] is None]
        # A worker feature that is ON with no live worker is the exact shape of
        # "the flag is set but nothing happens" — call it out explicitly.
        worker_warning = (
            on and feature.component in ("worker", "both") and worker_stale
        )
        features.append({
            "key": feature.key,
            "name": feature.name,
            "flag": feature.flag,
            "on": on,
            "component": feature.component,
            "note": feature.note,
            "checks": checks,
            "unmet": len(unmet),
            "unknown": len(unknown),
            "status": (
                "off" if not on
                else "blocked" if unmet
                else "unknown" if unknown
                else "ready"
            ),
            "workerWarning": worker_warning,
        })

    features.insert(0, await _event_hosting_row(settings, worker_report, worker_stale))

    payload: dict[str, Any] = {
        "features": features,
        "crmReachable": crm is not None,
        "crm": settings.espo_base_url,
        "dryRun": settings.espo_dry_run,
        "workerHeartbeatAgeSeconds": heartbeat_age,
        "workerStale": worker_stale,
        "workerThresholdSeconds": settings.worker_heartbeat_alert_seconds,
        "mailing": mailing,
        "central": central,
        "workerSwitchMismatches": [worker_switches.words(r) for r in mismatched.values()],
        # Every difference, drawn on its own at the top of the page, whether or
        # not a card carries its switch (#133: the nightly sandbox wipe has no
        # card, so its line reached the API and never the page).
        "workerSwitches": [
            {"key": r["key"], "label": r["label"], "text": worker_switches.words(r),
             "expected": r["expected"], "cards": r.get("cards", [])}
            for r in mismatched.values()
        ],
    }
    if settings.integrations_tab:
        _add_integrations(payload, settings)
    return payload


async def _event_hosting_row(
    settings: Settings, worker_report: Optional[dict[str, Any]], worker_stale: bool,
) -> dict[str, Any]:
    """The Event hosting card (plan § 8 item 2, ruling R1): live, read-only
    checks that event hosting can work — the worker's switches, the email
    templates, the CRM's options, the Zoom host's settings."""
    from events import readiness as hosting_readiness

    def crm_factory() -> EspoClient:
        return EspoClient(settings.espo_base_url, settings.espo_api_key,
                          min(10, settings.request_timeout_seconds))

    on = bool(settings.events_enabled)
    try:
        checks = await hosting_readiness.checks(
            settings, worker=worker_report, crm_factory=crm_factory)
    except Exception as exc:  # noqa: BLE001 — never an error page
        log.warning("readiness: event hosting checks failed: %s", exc)
        checks = [{"kind": "hosting", "label": "Event hosting", "ok": None,
                   "detail": "the checks could not be run"}]
    unmet = [c for c in checks if c["ok"] is False]
    unknown = [c for c in checks if c["ok"] is None]
    return {
        "key": "event_hosting",
        "name": "Event hosting",
        "flag": "events_enabled",
        "on": on,
        "component": "both",
        "note": ("Whether an online event can take registrations, confirm them and "
                 "run: read live from the worker, the CRM and Zoom. Read-only."),
        "checks": checks,
        "unmet": len(unmet),
        "unknown": len(unknown),
        "status": ("off" if not on else "blocked" if unmet
                   else "unknown" if unknown else "ready"),
        "workerWarning": on and worker_stale,
    }


def _add_integrations(payload: dict[str, Any], settings: Settings) -> None:
    """With the Integrations tab on: each row names its integration's sub-tab,
    and a not-in-use integration's warnings leave the counts (ruling I5).

    Only while ``INTEGRATIONS_TAB`` is on, so the switch-off payload is exactly
    as before. The row keeps its checks — an administrator can still read them —
    but its status reads "not used" and it adds nothing to ``counts``.
    """
    from integrations.registry import in_use, integration_of_feature

    counts = {"blocked": 0, "unknown": 0, "workerWarnings": 0, "notUsed": 0}
    for row in payload["features"]:
        integ = integration_of_feature(row["key"])
        if integ is not None:
            row["integration"] = integ.key
            row["integrationName"] = integ.name
        if integ is not None and not in_use(integ, settings):
            row["notInUse"] = True
            row["excludedNote"] = (
                f"{integ.name} is marked not used by this chapter, so this row's "
                "warnings are left out of the counts."
            )
            row["status"] = "not used"
            row["unmet"] = 0
            row["unknown"] = 0
            row["workerWarning"] = False
            counts["notUsed"] += 1
            continue
        if row["status"] == "blocked":
            counts["blocked"] += 1
        elif row["status"] == "unknown":
            counts["unknown"] += 1
        if row["workerWarning"]:
            counts["workerWarnings"] += 1
    payload["counts"] = counts
    payload["integrationsTab"] = True
