"""Who may see an event, where, and when — the ONE visibility rule (F2 + F3).

Design: ``prds/events/CBM_Events_Audience_and_Display_Design.md``. Every public
read, the public registration form, the Zoom provisioning check and the portal
calendar decide visibility here. ``tests/test_events_visibility.py`` fails if
any of them reads ``publishToWebsite`` for themselves.

The rule, in Doug's rulings (Finalization Plan F2/F3):

* **Nothing is shown unless "Show this event" is ticked** (the CRM field is
  still ``publishToWebsite``). The audience decides *where*, never *whether*.
* **Nothing is shown before its display time** (``eventReleaseDate``), on any
  page, whatever its audience. Empty means "as soon as it is ticked".
* **Public** events show on the public pages and the portal. **Internal**
  events show on the portal only, to every signed-in member unless the event
  is limited to named teams — a DISPLAY filter, not confidentiality: every role
  that reads events reads all of them in the CRM itself (design D4).
* **An empty audience is the carry-over rule**: empty and ticked reads as
  Public, empty and unticked as Internal — exactly how Doug ruled existing
  events carry over, so no back-fill is needed and a CRM without the field
  behaves exactly as before. A value the code does not recognise is read as
  Internal: an unknown audience must never make an event public.
* **A public online event needs a join link until it has been held** (D3-1).
  Once held it invites nobody, and a recorded one shows without a link: that is
  the recorded library (#160).

The reach (which chapters) needs no check on this chapter's own pages: the
creating chapter is always in its own reach (F3-6), and every event in this CRM
was created by this chapter. The future list shared across chapters is where a
reach check belongs.

Pure functions only — no CRM calls — so every rule here is testable directly.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from . import config as cfg

SURFACE_PUBLIC = "public"
SURFACE_PORTAL = "portal"


def _parse(value: Any) -> Optional[datetime]:
    # Local import: service imports this module.
    from .service import parse_crm_datetime

    return parse_crm_datetime(value) if value else None


def is_ticked(event: dict[str, Any]) -> bool:
    """"Show this event" — the one switch that decides whether anything shows."""
    return bool(event.get(cfg.SHOW_FIELD))


def effective_audience(event: dict[str, Any]) -> str:
    """Internal or Public, with the carry-over rule for an empty value."""
    value = (event.get(cfg.AUDIENCE_FIELD) or "").strip()
    if value in (cfg.AUDIENCE_INTERNAL, cfg.AUDIENCE_PUBLIC):
        return value
    if value:
        # Drifted or unknown: never public by accident.
        return cfg.AUDIENCE_INTERNAL
    return cfg.AUDIENCE_PUBLIC if is_ticked(event) else cfg.AUDIENCE_INTERNAL


def display_time(event: dict[str, Any]) -> Optional[datetime]:
    return _parse(event.get(cfg.DISPLAY_FROM_FIELD))


def display_time_passed(event: dict[str, Any], now: Optional[datetime] = None) -> bool:
    when = display_time(event)
    return when is None or when <= (now or datetime.now(timezone.utc))


def is_held(event: dict[str, Any], now: Optional[datetime] = None) -> bool:
    """Over: its end, or its start when it has no end, has passed. An event
    with neither is never read as held."""
    over = _parse(event.get("dateEnd")) or _parse(event.get("dateStart"))
    return over is not None and over <= (now or datetime.now(timezone.utc))


def _has_recording(event: dict[str, Any]) -> bool:
    return bool((event.get("recordingUrl") or "").strip())


def _lacks_join_link(event: dict[str, Any]) -> bool:
    """A Public event in an online format with no Join URL, held or not."""
    return (
        effective_audience(event) == cfg.AUDIENCE_PUBLIC
        and (event.get("format") or "") in cfg.ONLINE_FORMATS
        and not (event.get("virtualMeetingUrl") or "").strip()
    )


def shown_for_recording(event: dict[str, Any], now: Optional[datetime] = None) -> bool:
    """A held public online event with no join link that has a recording: shown
    for the recording alone (#160), and never open for registration."""
    return _lacks_join_link(event) and is_held(event, now) and _has_recording(event)


def needs_join_link(event: dict[str, Any], now: Optional[datetime] = None) -> bool:
    """D3-1 (Doug, 10-22-26): a Public ONLINE event is never offered to the
    public without its webinar. True while such an event has no Join URL —
    Zoom fills it at publish once Track C is on. Internal events are exempt
    (their link is typed by staff, and a meeting without one is an ordinary
    calendar entry). An Outside host event (D3-3) is held by the same rule
    until staff type the host's link.

    The ruling is about inviting people, so a held event that has a recording
    is not under it (#160): from v0.277.0 to 0.512.1 it was, and the recorded
    library was empty. A held event with neither link nor recording stays
    hidden, as before: there is nothing on its page to see."""
    return _lacks_join_link(event) and not shown_for_recording(event, now)


def hosted_outside(event: dict[str, Any]) -> bool:
    """D3-3 (Doug, 11-12-26): a Public online event run by someone else on
    their own platform. Its Join URL is the host's link, typed by staff; Zoom
    webinar provisioning stands down; and the Register button goes straight
    to the host (D3-4). The choice counts only where it is offered — a Public
    event in an online format — so a stale value on an Internal or in-person
    event changes nothing. Empty, or a CRM without the field, is CBM Zoom."""
    return (
        (event.get(cfg.HOSTED_BY_FIELD) or "") == cfg.HOSTED_OUTSIDE
        and effective_audience(event) == cfg.AUDIENCE_PUBLIC
        and (event.get("format") or "") in cfg.ONLINE_FORMATS
    )


def host_url(event: dict[str, Any]) -> str:
    """The Outside host's link for the Register button, or "" when the event
    is ours to register for."""
    if not hosted_outside(event):
        return ""
    return (event.get("virtualMeetingUrl") or "").strip()


def team_limit(event: dict[str, Any]) -> list[str]:
    teams = event.get(cfg.INTERNAL_TEAMS_FIELD) or []
    return [t for t in teams if isinstance(t, str) and t.strip()]


def is_shown(
    event: dict[str, Any],
    surface: str,
    *,
    now: Optional[datetime] = None,
    user: Optional[dict[str, Any]] = None,
    ignore_cancelled: bool = False,
) -> bool:
    """May ``event`` be shown on ``surface`` (``public`` or ``portal``) now?

    ``user`` is the portal session user (``teams``, ``isAdmin``); it matters
    only for an Internal event limited to teams, and administrators pass, as
    they do every other team gate. ``ignore_cancelled`` lets the registration
    form tell a visitor "that event has been cancelled" about an event they
    could otherwise see, instead of "not found".
    """
    if not is_ticked(event):
        return False
    if event.get("status") == cfg.STATUS_CANCELLED and not ignore_cancelled:
        return False
    if not display_time_passed(event, now):
        return False
    if needs_join_link(event, now):
        # D3-1: on every surface — the portal rail hands a Public event to the
        # public page, which would refuse it.
        return False
    audience = effective_audience(event)
    if surface == SURFACE_PUBLIC:
        return audience == cfg.AUDIENCE_PUBLIC
    if surface != SURFACE_PORTAL:
        return False
    if audience == cfg.AUDIENCE_PUBLIC:
        return True
    limit = team_limit(event)
    if not limit:
        return True
    user = user or {}
    if user.get("isAdmin"):
        return True
    return bool(set(user.get("teams") or []) & set(limit))


def public_where_clauses(
    fields: Iterable[str], now: Optional[datetime] = None, *, surface: str = SURFACE_PUBLIC
) -> list[dict[str, Any]]:
    """The same rule as :func:`is_shown` for the public surface, as CRM
    ``where`` clauses — so a list read does not fetch what it must not show.

    A clause is only added for a field the live CRM has: EspoCRM refuses a
    ``where`` on an attribute it does not know (HTTP 400, verified on crm-test
    2026-09-29), whereas an unknown ``select`` attribute is silently ignored.
    Callers still apply :func:`is_shown` to what comes back; the filter is the
    efficiency, the predicate is the rule.
    """
    from .service import to_crm_datetime

    present = set(fields)
    where: list[dict[str, Any]] = [
        {"type": "isTrue", "attribute": cfg.SHOW_FIELD},
        {"type": "notEquals", "attribute": "status", "value": cfg.STATUS_CANCELLED},
    ]
    # The portal shows both audiences; only the public pages filter on it.
    if surface == SURFACE_PUBLIC and cfg.AUDIENCE_FIELD in present:
        where.append({"type": "or", "value": [
            {"type": "equals", "attribute": cfg.AUDIENCE_FIELD, "value": cfg.AUDIENCE_PUBLIC},
            {"type": "isNull", "attribute": cfg.AUDIENCE_FIELD},
            {"type": "equals", "attribute": cfg.AUDIENCE_FIELD, "value": ""},
        ]})
    # D3-1, for the public surface only (an Internal event is exempt, and the
    # portal lists both audiences); the predicate above is the rule, this only
    # spares the read. Only when the CRM has the attribute, like every clause.
    # It cannot tell held from upcoming, so it lets every recorded event through.
    if surface == SURFACE_PUBLIC and {"virtualMeetingUrl", "recordingUrl"} <= present:
        where.append({"type": "or", "value": [
            {"type": "notIn", "attribute": "format", "value": list(cfg.ONLINE_FORMATS)},
            {"type": "isNotNull", "attribute": "virtualMeetingUrl"},
            {"type": "isNotNull", "attribute": "recordingUrl"},
        ]})
    if cfg.DISPLAY_FROM_FIELD in present:
        moment = now or datetime.now(timezone.utc)
        where.append({"type": "or", "value": [
            {"type": "isNull", "attribute": cfg.DISPLAY_FROM_FIELD},
            {"type": "before", "attribute": cfg.DISPLAY_FROM_FIELD,
             "value": to_crm_datetime(moment)},
        ]})
    return where


def staff_state(event: dict[str, Any], now: Optional[datetime] = None) -> dict[str, str]:
    """What Event Administration's grid shows for an event.

    ``key`` is stable (for filtering and sorting); ``label`` is what staff read.
    "Appears" is the scheduled state F2 recorded: ticked, but its display time
    has not come yet.
    """
    if not is_ticked(event):
        return {"key": "hidden", "label": "Hidden"}
    if not display_time_passed(event, now):
        when = display_time(event)
        return {"key": "scheduled",
                "label": "Appears " + (when.strftime("%Y-%m-%d") if when else "")}
    if needs_join_link(event, now):
        if is_held(event, now):
            # A join link is no use now; the recording is what would show it.
            return {"key": "awaiting_recording", "label": "Awaiting recording"}
        return {"key": "awaiting_link", "label": "Awaiting join link"}
    if hosted_outside(event):
        return {"key": "public", "label": "Public, outside host"}
    if (event.get(cfg.HOSTED_BY_FIELD) or "") == cfg.HOSTED_OTHER and (
            effective_audience(event) == cfg.AUDIENCE_PUBLIC
            and (event.get("format") or "") in cfg.ONLINE_FORMATS):
        return {"key": "public", "label": "Public, other platform"}
    if effective_audience(event) == cfg.AUDIENCE_PUBLIC:
        return {"key": "public", "label": "Public"}
    if team_limit(event):
        return {"key": "internal", "label": "Internal, limited"}
    return {"key": "internal", "label": "Internal"}


def save_warnings(event: dict[str, Any], now: Optional[datetime] = None) -> list[str]:
    """Warnings shown after a save — never blocking (F2-2, F2-5). The team
    limit's "not private" note (D4) is the field's own help text, not a warning
    repeated on every save."""
    moment = now or datetime.now(timezone.utc)
    warnings: list[str] = []
    when = display_time(event)
    start = _parse(event.get("dateStart"))
    if when and not is_ticked(event):
        warnings.append(
            "A display time is set, but “Show this event” is not ticked, "
            "so the event will not appear at that time."
        )
    if when and start and when > start and start > moment:
        warnings.append(
            "The display time is after the event starts, so nobody will see it "
            "or be able to register before it begins."
        )
    waiting = is_ticked(event) and needs_join_link(event, moment)
    if waiting and is_held(event, moment):
        warnings.append(
            "This event has been held and has no join link, so it is not shown. "
            "It will be shown once its recording is added."
        )
    elif waiting and hosted_outside(event):
        warnings.append(
            "This event is run by an outside host and has no host's link yet, so "
            "it is not shown until the link is filled in."
        )
    elif waiting:
        # Local import: hosting imports this module.
        from . import hosting

        method = hosting.method(event)
        if method == hosting.OTHER:
            warnings.append(
                "This event is hosted on another platform and has no join link "
                "yet, so it is not shown and takes no registrations until the link "
                "is filled in."
                + ("" if hosting.other_platform_on() else
                   " Events on another platform are switched off in System "
                   "Settings, so the link cannot be filled in yet.")
            )
        else:
            kind = "Zoom meeting" if method == hosting.MEETINGS else "Zoom webinar"
            warnings.append(
                "This is an online public event with no join link yet, so it is "
                f"not shown and takes no registrations until its {kind} exists."
            )
    return warnings
