"""Action history + cross-record reporting — the ``record_action`` helper.

Two writes per staff action, from one call (plan: ``prds/action-history-plan.md``):

1. a **Stream note** on the primary record, posted **as the acting user**, so the
   record's own history reads naturally (``core.stream.post_stream_note``); and
2. a **``CActionLog``** row — one per action — written **via the shared API key**
   (not the user's token) so the reporting log never depends on each staff role
   having a Note/create grant. ``actorName``/``actorId`` are stored explicitly, so
   attribution stays exact regardless of who the row is created by. The native
   ``CActionLog`` list view then gives filter/sort/export reporting for free.

Both writes are **best-effort but never silent**: a failure warns with enough to
reconstruct the event and never breaks the operation it documents (the
``post_stream_note`` / ``submission_log`` contract).

``CActionLog`` is **feature-gated**: until the CRM entity exists the log write is
skipped (the stream note still posts), so this ships ahead of the CRM build and
activates automatically once ``CActionLog`` is created — the app's standard
gated-CRM pattern (cf. ``transcript_field_exists``).

Vocabulary (``category`` = small stable enum for report grouping; ``actionType`` =
free-text verb from the constants below, so a NEW action can never be rejected by
an enum — see the plan §4.3). Add new verbs here as new actions are wired.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

from .config import get_settings
from .espo import EspoClient
from .stream import post_stream_note

log = logging.getLogger("cbm_intake.action_log")

ACTION_LOG_ENTITY = "CActionLog"

# --- app identities (the `app` enum) ---------------------------------------
APP_CLIENT_ADMIN = "Client Administration"
APP_MENTOR_ADMIN = "Mentor Administration"
# My Profile's value keeps the page's first name: `app` is a list in the CRM,
# and a value outside it is refused (prds/my-profile-plan.md, MP1).
APP_MENTOR_PROFILE = "My Mentor Profile"
APP_CLIENT_MGMT = "Client Management"
APP_PARTNER_MGMT = "Partner Management"
APP_FUNDER_MGMT = "Funder Management"
APP_DIRECTORIES = "Directories"
APP_SUBMISSION_ADMIN = "Submission Admin"
APP_COMMUNICATIONS = "Communications"
APP_INTAKE = "Intake"
APP_ANALYTICS = "Analytics"
APP_SETUP = "System Settings"
APP_TRAINING = "Training courses"
# Background jobs (no person acted): the actor is "System: <job>", and the
# app names where the job lives (plan prds/mentor-login-integrity-plan.md § 4.1).
APP_SYSTEM = "System"
SYSTEM_ACTOR_PREFIX = "System: "

# --- categories (the `category` enum — small + stable) ----------------------
CAT_ASSIGNMENT = "Assignment"
CAT_STATUS = "Status Change"
CAT_RECORD_EDIT = "Record Edit"
CAT_CONTACT = "Contact & Company"
CAT_SESSION = "Session"
CAT_PROVISIONING = "Provisioning"
CAT_CONTRIBUTION = "Contribution"
CAT_COMMUNICATION = "Communication"
CAT_DOCUMENT = "Document"
CAT_INTAKE = "Intake"
CAT_CONFIG = "Config"

# --- action verbs (`actionType` — free-text over this vocabulary) -----------
ACT_MENTOR_ASSIGNED = "Mentor Assigned"
ACT_MENTOR_REASSIGNED = "Mentor Reassigned"
ACT_MENTOR_MATCH_RUN = "Mentor Match Run"
ACT_ASSIGNMENT_REPAIRED = "Assignment Repaired"
ACT_ENGAGEMENT_ACCEPTED = "Engagement Accepted"
ACT_ASSIGNMENT_DECLINED = "Assignment Declined"
ACT_ENGAGEMENT_ACTIVATED = "Engagement Activated"
ACT_COMENTOR_ADDED = "Co-mentor Added"
ACT_COMENTOR_REMOVED = "Co-mentor Removed"
ACT_COMANAGER_ADDED = "Additional Manager Added"
ACT_COMANAGER_REMOVED = "Additional Manager Removed"
ACT_MANAGER_SET = "Manager Set"
ACT_MANAGER_ACCESS = "Manager Access Changed"
ACT_STATUS_CHANGED = "Status Changed"
ACT_RECORD_CREATED = "Record Created"
ACT_RECORD_EDITED = "Record Edited"
ACT_NOTES_EDITED = "Notes Edited"
ACT_PHOTO_UPDATED = "Profile Photo Updated"
ACT_SIGNATURE_UPDATED = "Email Signature Updated"
ACT_CONTACT_LINKED = "Contact Linked"
ACT_CONTACT_UNLINKED = "Contact Unlinked"
ACT_CONTACT_CREATED = "Contact Created"
ACT_COMPANY_CREATED = "Company Created"
ACT_PARTNER_REFERRAL = "Referred to a Partner"
ACT_CONTACT_EMAIL_ADDED = "Contact Email Added"
# The nightly check of contact details and Check contact details now (#136):
# an edit made in the CRM directly, adopted as a change (ruling CD8).
ACT_CONTACT_DETAILS_ADOPTED = "Contact Details Adopted"
ACT_PRIMARY_CONTACT_SET = "Primary Contact Set"
ACT_SESSION_RECORDED = "Session Recorded"
ACT_SESSION_EDITED = "Session Edited"
ACT_CAL_EVENT_CREATED = "Calendar Event Created"
ACT_CAL_EVENT_UPDATED = "Calendar Event Updated"
ACT_CAL_EVENT_CANCELLED = "Calendar Event Cancelled"
ACT_MENTOR_APPROVED = "Mentor Approved"
ACT_LOGIN_PROVISIONED = "Login Provisioned"
ACT_MAILBOX_PROVISIONED = "Mailbox Provisioned"
ACT_USER_LINKS_RECONCILED = "User Links Reconciled"
ACT_TEAMS_CHANGED = "Teams Changed"
ACT_RECORD_STATUS_SYNCED = "Record Status Updated"
ACT_LOGIN_FAULT_ACKNOWLEDGED = "Login Fault Acknowledged"
# Written by the staff-notes build (not yet built); the History tab shows it
# only to the Mentor Administration and Client Administration teams
# (core/history.RESTRICTED_ACTIONS, plan § 4.5).
ACT_MENTOR_STATUS_ADMIN = "Mentor Status-Admin"
ACT_TEAM_STAMPED = "Team Added"
ACT_CONTRIBUTION_RECORDED = "Contribution Recorded"
ACT_CONTRIBUTION_EDITED = "Contribution Edited"
ACT_CONTRIBUTION_CANCELLED = "Contribution Cancelled"
ACT_EMAIL_SENT = "Email Sent"
ACT_CONVERSATION_LINKED = "Conversation Linked"
ACT_CONVERSATION_REMOVED = "Conversation Removed"
ACT_DOCUMENT_UPLOADED = "Document Uploaded"
ACT_DOCUMENT_ARCHIVED = "Document Archived"
ACT_DOCUMENT_RESTORED = "Document Restored"
ACT_ACCESS_GRANTED = "Drive Access Granted"
ACT_ACCESS_REVOKED = "Drive Access Revoked"
ACT_INTEGRATION_CONFIG = "Integration Config Changed"
ACT_EVALUATION_SENT = "Evaluation Sent"
ACT_EVALUATION_RESENT = "Evaluation Resent"
ACT_EVALUATION_EXPIRED = "Evaluation Expired"
ACT_EVALUATION_DECLINED = "Evaluation Declined"
ACT_EVALUATION_RETRIED = "Evaluation Analysis Retried"
ACT_EVALUATION_REPORT_SAVED = "Evaluation Report Edited"
ACT_EVALUATION_APPROVED = "Evaluation Approved"
ACT_EVALUATION_REVIEW_SESSION = "Evaluation Review Session Linked"
ACT_EVALUATION_RELEASED = "Evaluation Released"
# Feedback surveys (phases 8 and 9): a survey sent by hand, and a follow-up
# marked done (BE32, decision 4).
ACT_FEEDBACK_SENT = "Feedback Survey Sent"
ACT_FEEDBACK_REMINDED = "Feedback Survey Reminder Sent"
ACT_FEEDBACK_CANCELLED = "Feedback Survey Cancelled"
ACT_FEEDBACK_REPLACED = "Feedback Survey Replaced"
ACT_FEEDBACK_FOLLOW_UP_DONE = "Feedback Follow-up Done"
ACT_ACTION_ITEM_CREATED = "Action Item Agreed"
ACT_ACTION_ITEM_STATUS = "Action Item Status Changed"
ACT_ANALYTICS_METRIC_SAVED = "Analytics Metric Saved"
ACT_ANALYTICS_METRIC_DELETED = "Analytics Metric Deleted"
ACT_ANALYTICS_PAGE_SAVED = "Analytics Page Saved"
ACT_ANALYTICS_PAGE_DELETED = "Analytics Page Deleted"
# The analytics upgrade (prds/analytics-upgrade-plan.md): a baseline saved
# (AU4), a download (AU6), and the Analytics agent's questions and saved
# results (AU9).
ACT_ANALYTICS_BASELINE_SAVED = "Analytics Baseline Saved"
ACT_ANALYTICS_EXPORTED = "Analytics Exported"
ACT_ANALYTICS_AGENT_ASKED = "Analytics Agent Asked"
ACT_ANALYTICS_AGENT_SAVED = "Analytics Agent Result Saved"
ACT_SETTING_CHANGED = "Setting Changed"
ACT_SETTING_CLEARED = "Setting Reset to Default"
ACT_JOB_DRY_RUN = "Maintenance Job Dry Run"
ACT_JOB_APPLIED = "Maintenance Job Applied"
ACT_INTEGRATION_TESTED = "Integration Test Run"
# Training courses (TR10, phase 4): the mentor profile's Training completed box.
ACT_TRAINING_COMPLETED = "Training Completed Ticked"
# The terms page at sign-in (#177): the person's own acceptance.
ACT_TERMS_ACCEPTED = "Terms Accepted"

_NAME_MAX = 250  # CActionLog.name is a varchar — keep the one-liner within it.

# Feature-gate cache: {base_url: (checked_monotonic, exists)}. A True result is
# kept; a False is re-checked after _RECHECK_S so the log activates within a few
# minutes of the CRM entity being created, without a metadata GET per action.
_exists_cache: dict[str, tuple[float, bool]] = {}
_RECHECK_S = 300.0


def _actionlog_client() -> Optional[EspoClient]:
    """The shared-API-key client used to write CActionLog rows (None in dry-run).

    Its own function so tests can monkeypatch it and so the log write never
    borrows the per-user token (that is the whole reliability point)."""
    settings = get_settings()
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    return EspoClient(
        settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
    )


async def _entity_available(client: EspoClient) -> bool:
    """Whether the CRM has the CActionLog entity yet (cached, TTL on False)."""
    settings = get_settings()
    key = settings.espo_base_url
    now = time.monotonic()
    cached = _exists_cache.get(key)
    if cached and (cached[1] or now - cached[0] < _RECHECK_S):
        return cached[1]
    try:
        scopes = await client.metadata("scopes")
        exists = isinstance(scopes, dict) and ACTION_LOG_ENTITY in scopes
    except Exception as exc:  # noqa: BLE001 — feature probe: fail closed, retry later
        log.debug("CActionLog probe failed (will retry): %s", exc)
        exists = False
    _exists_cache[key] = (now, exists)
    return exists


def _clip(text: str, limit: int) -> str:
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1] + "…"


async def log_action(
    *,
    app: str,
    category: str,
    action: str,
    parent_type: str,
    parent_id: str,
    summary: str,
    actor_id: str = "",
    actor_name: str = "",
    details: Optional[dict[str, Any]] = None,
    outcome: str = "Success",
) -> bool:
    """Write ONE ``CActionLog`` row (the reporting half). Best-effort: returns
    True when stored, False on any skip/failure (dry-run, entity not built yet,
    a rejected write) — never raises. Written via the shared API key."""
    client = _actionlog_client()
    if client is None:
        return False
    try:
        if not await _entity_available(client):
            return False
        payload: dict[str, Any] = {
            "name": _clip(summary, _NAME_MAX),
            "app": app,
            "category": category,
            "actionType": action,
            "actorName": actor_name,
            "summary": summary,
            "details": json.dumps(details, default=str, ensure_ascii=False) if details else None,
            "outcome": outcome,
            # The CActionLog "belongs-to-parent" link is named `record`, not
            # `parent` (that name is reserved on the entity — it already has the
            # built-in activity parent/child links). So the record reference is
            # written as recordType/recordId. parentType/parentId are sent too so
            # this also works against a `parent`-named link; EspoCRM ignores an
            # attribute for a field that doesn't exist.
        }
        # An action on something with no CRM record (a campaign list lives in
        # the application database) carries no record reference: an empty
        # recordType fails the CRM's pattern check and the whole row is
        # refused (HTTP 400, every list action since v0.270.0, found 10-26-26).
        if parent_type and parent_id:
            payload.update({"recordType": parent_type, "recordId": parent_id,
                            "parentType": parent_type, "parentId": parent_id})
        if actor_id:
            payload["actorId"] = actor_id
        await client.create(ACTION_LOG_ENTITY, payload)
        return True
    except Exception as exc:  # noqa: BLE001 — reporting side channel: never break the op
        log.warning(
            "action-log write failed (%s on %s/%s by %s): %s",
            action, parent_type, parent_id, actor_name or actor_id or "?", exc,
        )
        return False


def _default_note(app: str, summary: str, actor_name: str) -> str:
    note = f"[{app}] {summary}"
    if actor_name:
        note += f" · by {actor_name}"
    return note


async def record_action(
    user_client: Any,
    *,
    app: str,
    category: str,
    action: str,
    parent_type: str,
    parent_id: str,
    summary: str,
    actor_id: str = "",
    actor_name: str = "",
    details: Optional[dict[str, Any]] = None,
    outcome: str = "Success",
    note: Optional[str] = None,
) -> None:
    """Record a staff action in BOTH places: a stream note on the record (posted
    as the acting user via ``user_client``) AND a ``CActionLog`` row (via the API
    key). Either failing is swallowed (logged) so the operation is never broken.

    ``note`` overrides the stream-note text (for a site whose existing wording we
    keep); otherwise a standard ``[App] <summary> · by <Actor>`` line is posted.
    """
    note_text = note if note is not None else _default_note(app, summary, actor_name)
    if parent_type and parent_id:  # no CRM record ⇒ no stream to post on
        try:
            await post_stream_note(user_client, parent_type, parent_id, note_text)
        except Exception as exc:  # noqa: BLE001 — post_stream_note already swallows, belt-and-suspenders
            log.warning("stream note failed (%s/%s): %s", parent_type, parent_id, exc)
    await log_action(
        app=app, category=category, action=action,
        parent_type=parent_type, parent_id=parent_id, summary=summary,
        actor_id=actor_id, actor_name=actor_name, details=details, outcome=outcome,
    )
