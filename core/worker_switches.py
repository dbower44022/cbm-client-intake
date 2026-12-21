"""The switches the worker runs with, as it reports them in its heartbeat
(prds/events/event-hosting-plan.md § 8, item 1).

A switch can be on for the web part and off for the worker, because a
deployment's specification sets environment values per component. System
Settings reads the web part's settings, so it showed Events as on while the
worker that sends every confirmation had it off (the Business Mentors
Association, 11-18-26). The worker writes :func:`snapshot` beside each beat;
Feature readiness reads it back and :func:`mismatches` names any difference in
words.

Values only: a mailbox is reported as set or not, never its address.
"""

from __future__ import annotations

from typing import Any, Optional

#: (key, what staff read). The key is the Settings attribute, except where noted.
SWITCHES: tuple[tuple[str, str], ...] = (
    ("events_enabled", "Events & Webinars"),
    ("events_confirmations", "Registration confirmation emails"),
    ("events_reminders", "Event reminder emails"),
    ("gmail_sync", "Gmail conversation sync"),
    ("ops_mailbox", "Shared mailbox set"),          # reported as a bool
    ("zoom_events", "Zoom webinar provisioning"),
    ("zoom_meetings_events", "Zoom meeting provisioning"),
    ("events_attendance", "Attendance pull"),       # events_attendance_seconds > 0
    ("news_digest", "Chapter News weekly digest"),
    ("espo_dry_run", "CRM dry run"),
    ("cancel_links", "Cancel links can be signed"),  # events/tokens.py, 12-07-26
    ("central_reporting", "Central services connection"),
    ("sandbox_nightly_reset", "Nightly sandbox wipe"),  # the worker runs it (#133)
)
LABELS = dict(SWITCHES)

#: Switches only the worker reads (their System Settings entry says
#: ``component="worker"``; a test keeps the two in step). The web part's value
#: of such a switch is never used, so the worker on and the web part off is the
#: normal case, not a fault (#133: on the Association ``SANDBOX_NIGHTLY_RESET``
#: is set on the worker component alone, by design). The worker off and the web
#: part on is still a fault: the page then says on while nothing runs.
WORKER_ONLY: frozenset[str] = frozenset({
    "events_reminders", "events_attendance", "sandbox_nightly_reset",
})


def _value(settings: Any, key: str) -> bool:
    if key == "ops_mailbox":
        return bool(str(getattr(settings, "ops_mailbox", "") or "").strip())
    if key == "events_attendance":
        try:
            return int(getattr(settings, "events_attendance_seconds", 0) or 0) > 0
        except (TypeError, ValueError):
            return False
    if key == "cancel_links":
        from events import tokens

        return tokens.can_sign(settings) and bool(
            str(getattr(settings, "app_base_url", "") or "").strip())
    return bool(getattr(settings, key, False))


def snapshot(settings: Any) -> dict[str, bool]:
    """This process's switches, as booleans."""
    return {key: _value(settings, key) for key, _ in SWITCHES}


def mismatches(web: Any, worker: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every switch whose value differs between the web part (``web``, a
    Settings) and the worker's reported ``worker`` snapshot. Empty when the
    worker has not reported, or a key is absent from its report (an older
    build)."""
    if not worker:
        return []
    out = []
    for key, label in SWITCHES:
        if key not in worker:
            continue
        mine, theirs = _value(web, key), bool(worker[key])
        if mine != theirs:
            out.append({"key": key, "label": label, "web": mine, "worker": theirs,
                        "expected": key in WORKER_ONLY and theirs and not mine})
    return out


def words(row: dict[str, Any]) -> str:
    """'Events & Webinars is on for the web part and off for the worker.'

    A switch only the worker reads says so: the worker on is named as
    expected, the worker off as the reason it does not run."""
    def on(v: bool) -> str:
        return "on" if v else "off"
    label = row["label"]
    if row["key"] in WORKER_ONLY:
        if row["worker"] and not row["web"]:
            return (f"{label} is on for the worker, which runs it. Only the worker "
                    "reads this switch, so off for the web part is expected; "
                    "System Settings shows the web part's value.")
        if row["web"] and not row["worker"]:
            return (f"{label} is on for the web part and off for the worker. Only "
                    "the worker runs it, so it is not running.")
    return (f"{label} is {on(row['web'])} for the web part and "
            f"{on(row['worker'])} for the worker.")
