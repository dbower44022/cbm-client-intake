"""One daily run of the login integrity check — plan § 4.2, steps 4a and 4b.

Called by the worker once a day (``LOGIN_INTEGRITY_CHECK``). Reads the CRM,
records the faults, writes one summary line to the worker log, and — only
with ``INTEGRITY_DIGEST`` on — sends the integrity digest. A failed read
changes nothing: the faults stay as the last complete run left them.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from core.config import Settings
from core.sandbox_reset import is_sandbox

from .check import CONDITIONS, find_faults, read_crm

log = logging.getLogger("cbm_intake.integrity")

#: How long after the application half of the reset the quiet hours last.
QUIET_AFTER_APP_HALF = timedelta(hours=1)


def quiet_hours_end(settings: Settings, when: datetime, next_local_hour) -> Optional[datetime]:
    """When the sandbox's quiet hours that hold ``when`` end, or None when
    ``when`` is outside them (and always None off a sandbox).

    On a training sandbox the CRM is restored at ``SANDBOX_CRM_RESET_HOUR_UTC``
    and the application's own record tables are emptied at
    ``SANDBOX_RESET_HOUR`` in ``SANDBOX_RESET_TZ``; between the two the data
    disagrees by design. The quiet hours run from the CRM half to one hour
    after the first application half that follows it (topic 142, draft D3).
    With every default that is 04:00 UTC to one hour after 01:00 Eastern:
    06:00 UTC in summer, the fixed hours this replaced, and 07:00 UTC in
    winter, when 01:00 Eastern is 06:00 UTC.

    ``next_local_hour`` is the worker's scheduler (``worker._next_local_hour``).
    """
    if not is_sandbox(settings):
        return None
    when = when.astimezone(timezone.utc)
    crm_hour = max(0, min(23, int(settings.sandbox_crm_reset_hour_utc)))
    # The quiet hours that hold ``when`` began today or, when they cross
    # midnight UTC, yesterday.
    for days_back in (0, 1):
        start = (when - timedelta(days=days_back)).replace(
            hour=crm_hour, minute=0, second=0, microsecond=0)
        app_half = next_local_hour(
            settings.sandbox_reset_hour, settings.sandbox_reset_tz,
            start - timedelta(seconds=1), label="sandbox reset")
        end = app_half + QUIET_AFTER_APP_HALF
        if start <= when < end:
            return end
    return None


def next_run_time(settings: Settings, after: datetime, next_local_hour) -> datetime:
    """The next run, at ``LOGIN_INTEGRITY_HOUR`` local time, never inside a
    sandbox's quiet hours. ``next_local_hour`` is the worker's scheduler."""
    when = next_local_hour(settings.login_integrity_hour, settings.login_integrity_tz,
                           after, label="login integrity check")
    moved = quiet_hours_end(settings, when, next_local_hour)
    if moved is not None:
        log.warning("login integrity check: %s UTC falls in the sandbox restore window; "
                    "running at %s UTC instead", when.strftime("%H:%M"), moved.strftime("%H:%M"))
        when = moved
    return when


def summary_line(result: dict[str, Any], counts: dict[str, int], seconds: float) -> str:
    open_rows = result["open"]
    per = " ".join(
        f"c{c}={sum(1 for r in open_rows if r['condition'] == c)}" for c in sorted(CONDITIONS))
    return (f"login integrity check: {len(open_rows)} open ({per}), "
            f"{len(result['new'])} new, {len(result['closed'])} closed; read "
            f"{counts['profiles']} mentor profiles, {counts['users']} logins, "
            f"{counts['contacts']} mentor contacts in {seconds:.1f}s")


async def run_integrity_check(settings: Settings, client: Any, store: Any, *,
                              now: Optional[datetime] = None,
                              send: Any = None) -> Optional[dict[str, Any]]:
    """One complete run. Returns the store's result, or None when the CRM
    read failed (nothing changed)."""
    started = time.monotonic()
    try:
        snap = await read_crm(client, settings)
    except Exception as exc:  # noqa: BLE001 — a partial read must close nothing
        log.warning("login integrity check: the CRM read failed, nothing changed: %s", exc)
        return None
    found = find_faults(snap)
    from .signin import _day

    when = now or datetime.now(timezone.utc)
    result = await store.apply_run(found, now=now, today=_day(settings, when))
    counts = {"profiles": len(snap.profiles), "users": len(snap.users),
              "contacts": len(snap.contacts)}
    log.info(summary_line(result, counts, time.monotonic() - started))
    if settings.integrity_digest:
        from .digest import send_integrity_digest

        try:
            await send_integrity_digest(settings, store, result, send=send)
        except Exception as exc:  # noqa: BLE001 — the digest never fails the check
            log.warning("integrity digest failed: %s", exc)
    return result

