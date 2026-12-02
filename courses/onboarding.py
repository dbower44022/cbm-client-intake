"""Mentor onboarding: the Training completed tick (TR10, plan § 5.5, phase 4).

After a completion, when the course is marked ``onboarding: mentor`` and the
person has a ``CMentorProfile``, the application checks whether every mentor
onboarding course this deployment offers is completed at its current
significant revision (TR4). Hidden courses do not count: they are nobody's
(TR8). When all are complete and the box is not already ticked, it writes
``trainingCompleted = true`` and ``trainingCompletionDate`` (today, chapter
time) under the org-wide key, reads the record back, and records the change
in the action log with its old and new values (ruling Q5.4), so the
profile's History tab in Mentor Administration shows it as the
application's, never as "In the CRM directly".

**Only ever sets the box, never clears it** (TR10): a later significant
revision makes a course due again but never undoes an activation check.

**Best effort.** A refused or failed write never fails the completion. It
is told to the person in words, kept in ``training_onboarding_write``, and
tried again at their next completion of any course. A 404 (the profile is
gone) is a fact to state, not a warning, and is never retried.

**Feature-detected**: both fields must exist on ``CMentorProfile``, and
neither may be Read-only (a Read-only field drops every API write, root
``CLAUDE.md``). Otherwise the tick stays dark and the completion screen says
nothing about it.

The profile is found by its assigned user, matched in Python
(``sessions.service.resolve_manager_profiles``), never a ``where`` on
``assignedUserId``.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from core import action_log
from core.config import Settings
from core.espo import EspoClient, EspoError, is_forbidden, is_not_found
from core.history import field_details

from . import service
from .catalog import Course

log = logging.getLogger("cbm_intake.courses")

MENTOR = "mentor"
ENTITY = "CMentorProfile"
FIELDS = ("trainingCompleted", "trainingCompletionDate")
#: "Today" is the chapter's day. Every chapter is on Eastern time today; the
#: other date-keyed jobs in this application use the same zone.
CHAPTER_TZ = "America/New_York"
ACTOR = action_log.SYSTEM_ACTOR_PREFIX + "Training courses"

# Outcomes kept in ``training_onboarding_write.outcome``; the first word is
# the kind, the rest the CRM's words where there are any.
WRITTEN = "written"
ALREADY = "already ticked"
GONE = "gone"
NO_PROFILE = "no mentor profile"
REFUSED = "refused"
FAILED = "failed"
_RETRY = (REFUSED, FAILED)

WORDS_WRITTEN = ("You have completed every mentor onboarding course, so Training completed "
                 "is now ticked on your mentor profile, dated {date}.")
WORDS_ALREADY = "Training completed was already ticked on your mentor profile."
WORDS_INCOMPLETE = ("Training completed is ticked on your mentor profile when you have "
                    "completed every mentor onboarding course. Still to complete: {titles}.")
WORDS_GONE = ("Training completed could not be ticked: your mentor profile is no longer in "
              "the CRM. Your course completion is saved.")
WORDS_FAILED = ("Your course completion is saved, but Training completed could not be ticked "
                "on your mentor profile just now. It will be tried again the next time you "
                "complete a course. If this keeps happening, tell the Mentor Administration "
                "Team.")


def key_client(settings: Settings) -> Optional[EspoClient]:
    """The org-wide key, or None where there is no CRM (dry run)."""
    if settings.espo_dry_run or not settings.espo_api_key:
        return None
    return EspoClient(settings.espo_base_url, settings.espo_api_key,
                      settings.request_timeout_seconds)


def today(now: Optional[datetime] = None) -> str:
    """Today in chapter time, as the CRM stores a date."""
    now = now or datetime.now(timezone.utc)
    return now.astimezone(ZoneInfo(CHAPTER_TZ)).strftime("%Y-%m-%d")


def _shown(date: str) -> str:
    try:
        return datetime.strptime(date, "%Y-%m-%d").strftime("%m-%d-%y")
    except (TypeError, ValueError):
        return date or "today"


def onboarding_courses(settings: Settings) -> list[Course]:
    """Every mentor onboarding course this deployment offers (hidden ones
    left out, TR8)."""
    return [c for c in service.courses(settings).values() if c.onboarding == MENTOR]


def outstanding(courses: list[Course], completions: list[dict[str, Any]]) -> list[Course]:
    """The onboarding courses not completed at their current significant revision."""
    return [c for c in courses if service.current_completion(c, completions) is None]


async def fields_ready(client: Any) -> bool:
    """Both fields exist on CMentorProfile and neither is Read-only. The
    enclosing ``fields`` dict is read and indexed: a scalar metadata key
    comes back unquoted and reads as missing (root ``CLAUDE.md``)."""
    try:
        defs = await client.metadata(f"entityDefs.{ENTITY}.fields")
    except EspoError as exc:
        log.warning("onboarding: CMentorProfile's fields could not be read: %s", exc)
        return False
    if not isinstance(defs, dict):
        return False
    for name in FIELDS:
        d = defs.get(name)
        if not isinstance(d, dict):
            return False
        if d.get("readOnly"):
            log.warning("onboarding: CMentorProfile.%s is Read-only, so the tick stays off", name)
            return False
    return True


async def _profile(client: Any, user_id: str) -> Optional[str]:
    from sessions.service import choose_manager_profile, resolve_manager_profiles

    return choose_manager_profile(await resolve_manager_profiles(client, user_id))


def _pending(writes: list[dict[str, Any]]) -> bool:
    """The person's last recorded tick failed and is owed a retry."""
    if not writes:
        return False
    last = max(writes, key=lambda w: w["written_at"])
    return str(last.get("outcome") or "").split(":", 1)[0] in _RETRY


def _result(state: str, words: str, **extra: Any) -> dict[str, Any]:
    return {"state": state, "words": words, **extra}


async def after_completion(user: dict[str, Any], course: Course, settings: Settings,
                           store: Any, *, client: Any = None,
                           now: Optional[datetime] = None) -> Optional[dict[str, Any]]:
    """The tick, run after any completion. Returns what the completion
    screen says (``{"state", "words"}``), or None when it says nothing: the
    course is not onboarding and no retry is owed, there is no CRM, the
    fields are missing, or the person has no mentor profile. Never raises
    for a CRM failure."""
    uid = user.get("userId") or ""
    if not uid:
        return None
    writes = await store.onboarding_writes(uid)
    pending = _pending(writes)
    if course.onboarding != MENTOR and not pending:
        return None
    courses = onboarding_courses(settings)
    if not courses:
        return None
    client = client if client is not None else key_client(settings)
    if client is None or not await fields_ready(client):
        return None

    async def keep(profile_id: str, outcome: str) -> None:
        await store.record_onboarding_write(uid, profile_id, outcome, now=now)

    try:
        profile_id = await _profile(client, uid)
    except EspoError as exc:
        log.warning("onboarding: %s's mentor profile could not be looked up: %s", uid, exc)
        await keep("", f"{FAILED}: {exc}"[:2000])
        return _result("failed", WORDS_FAILED)
    if not profile_id:
        if pending:
            await keep("", NO_PROFILE)
        return None

    left = outstanding(courses, await store.completions(uid))
    if left:
        titles = ", ".join(service.summary(c, settings)["title"] for c in left)
        return _result("incomplete", WORDS_INCOMPLETE.format(titles=titles))

    attrs = ("name",) + FIELDS
    try:
        before = await client.get(ENTITY, profile_id, select=",".join(attrs))
    except EspoError as exc:
        return await _failure(exc, profile_id, keep)
    before = dict(before or {})
    if before.get("trainingCompleted"):
        if pending:
            await keep(profile_id, ALREADY)
        return _result("already", WORDS_ALREADY)

    date = today(now)
    try:
        await client.update(ENTITY, profile_id, {"trainingCompleted": True,
                                                 "trainingCompletionDate": date})
        after = dict(await client.get(ENTITY, profile_id, select=",".join(attrs)) or {})
    except EspoError as exc:
        return await _failure(exc, profile_id, keep)
    if not after.get("trainingCompleted"):
        # HTTP 200 and nothing stored: a field rule stripped the write.
        log.warning("onboarding: the CRM accepted the tick on %s/%s but did not store it",
                    ENTITY, profile_id)
        await keep(profile_id, f"{FAILED}: the CRM accepted the change but did not store it")
        return _result("failed", WORDS_FAILED)

    await keep(profile_id, WRITTEN)
    name = after.get("name") or before.get("name") or user.get("name") or ""
    who = user.get("name") or user.get("userName") or name
    await action_log.log_action(
        app=action_log.APP_TRAINING, category=action_log.CAT_RECORD_EDIT,
        action=action_log.ACT_TRAINING_COMPLETED,
        parent_type=ENTITY, parent_id=profile_id,
        summary=f"Training completed ticked: {who} completed every mentor onboarding course",
        actor_name=ACTOR,
        details={"fields": field_details(before, after, FIELDS),
                 "courses": {c.id: c.revision for c in courses}},
    )
    log.info("onboarding: Training completed ticked on %s/%s for %s", ENTITY, profile_id, uid)
    return _result("written", WORDS_WRITTEN.format(date=_shown(after.get("trainingCompletionDate")
                                                               or date)))


async def _failure(exc: EspoError, profile_id: str, keep) -> dict[str, Any]:
    if is_not_found(exc):
        await keep(profile_id, GONE)
        return _result("gone", WORDS_GONE)
    kind = REFUSED if is_forbidden(exc) else FAILED
    log.warning("onboarding: the tick on %s/%s was %s: %s", ENTITY, profile_id, kind, exc)
    await keep(profile_id, f"{kind}: {exc}"[:2000])
    return _result("failed", WORDS_FAILED)
