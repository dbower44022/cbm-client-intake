"""Training course routes (prds/training-app-plan.md § 5.2, phase 1).

``/api/courses``: the member's list, one course's page material and saved
progress, saving a tick or an answer, and completing the course. Behind
``TRAINING_COURSES``, read per request: off, every route answers 404
(decision 11). Signed in, and able to open one of the course's applications
(TR2, TR3). An unknown id answers 404; a course the member may not take
answers 403 naming the applications it needs, the teams that open them and
who is signed in (open item 119, Doug's option A, 12-13-26). That is an
exception, for courses only, to the rule that a gated record answers in the
same words as a missing one: courses hold nothing private.

Ticks, answers and completions are the application's own data (decision
12): no CRM call and no action log entry. The one exception is the mentor
onboarding tick after a completion (TR10, ``onboarding.py``), which writes
the mentor profile and is recorded in the action log.

**A save is refused when the browser's sign-in is no longer the person the
page was opened for** (v0.362.2, found at stop 1, 11-21-26). One browser
holds one sign-in per site, and where the training system is this same
application (the Association), signing in to an exercise as a training
login used to send the course page's next save in as that login. Every
save and Complete course carry ``asUser``, the person the page was opened
for; a different session answers 409 and nothing is written.

**I need help** (phase 5, TR11, TR12): ``POST /{course}/help`` asks the help
agent (``helpagent.py``) one question about one step. Behind
``TRAINING_HELP`` and its monthly budget, read per request; unavailable, it
answers 200 with ``answered: false`` and words to show, so the button is
never a dead end. The question and answer are kept by course, revision and
step, never with the person, and the report reads them back
(``GET /report/help``).

**A step's picture** (prds/145-course-editor-plan.md, CE8, D8):
``GET /{course}/pictures/{file}`` serves a file from the course folder's
``pictures/``, gated as the course page is. Only a picture the course's
Markdown names is served; any other name answers 404, and the page then
keeps the picture's description in its place.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from assignments.auth import current_user, is_member
from core.config import Settings, get_settings

from . import render, service
from .catalog import Course
from .store import course_store

log = logging.getLogger("cbm_intake.courses")

router = APIRouter(prefix="/api/courses", tags=["courses"])

NOT_FOUND = "That course was not found."
MAX_ANSWER = 2000


def _member(request: Request) -> tuple[dict[str, Any], Settings]:
    settings = get_settings()
    if not settings.training_courses:
        raise HTTPException(status_code=404, detail="Not found.")
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user, settings


def _store(settings: Settings):
    store = course_store(settings)
    if store is None:
        raise HTTPException(status_code=503, detail=(
            "Training courses need the application's database, which this server does not have."))
    return store


def _course(course_id: str, user: dict[str, Any], settings: Settings) -> Course:
    course = service.courses(settings).get(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not service.may_take(course, service.routes_for(user, settings)):
        raise HTTPException(status_code=403, detail=service.refusal(course, user, settings))
    return course


def _uid(user: dict[str, Any]) -> str:
    return user.get("userId") or ""


def _name(user: dict[str, Any]) -> str:
    return user.get("name") or user.get("userName") or ""


def _same_person(user: dict[str, Any], as_user: Optional[str], as_name: Optional[str]) -> None:
    """409 unless the session is still the person the page was opened for."""
    if not as_user:
        raise HTTPException(status_code=409, detail=(
            "This course page is out of date. Reload it, then tick the step again."))
    if as_user != _uid(user):
        raise HTTPException(status_code=409, detail=(
            f"This course is {as_name or 'another person'}'s, but this browser is now signed in "
            f"as {_name(user) or 'someone else'}. Nothing was saved. Keep the course in a normal "
            "window and sign in to the exercises in a private window, then reload this page."))


def _completion_view(row: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not row:
        return None
    return {"revision": row["revision"], "attempt": int(row.get("attempt") or 1),
            "completedAt": row["completed_at"].isoformat(),
            "date": service._date(row["completed_at"])}


@router.get("/mine")
async def mine(request: Request, app: str = "") -> dict:
    """The member's courses (decision 8): those of ``app`` first, then the
    others they can take, each with its status and its ``reminder`` (due,
    due again, and the change log entry when due again; phase 2). The
    Training button and the reminder bar (``/shared/training.js``) read
    this once per page open."""
    user, settings = _member(request)
    store = _store(settings)
    routes = service.routes_for(user, settings)
    progress = await store.progress_counts(_uid(user))
    completions = await store.completions(_uid(user))
    dismissals = await store.dismissals(_uid(user))
    app = (app or "").strip().strip("/")
    first, rest = [], []
    for course in service.courses(settings).values():
        if not service.may_take(course, routes):
            continue
        row = {**service.summary(course, settings),
               "status": service.status(course, progress.get(course.id, []), completions),
               "reminder": service.due(course, completions, dismissals),
               # Don't remind me again was pressed at this revision: My
               # settings lists these with Remind me again.
               "dismissed": service.dismissed(course, dismissals),
               "forApp": bool(app) and app in course.applications}
        (first if row["forApp"] else rest).append(row)
    return {"user": {"id": _uid(user), "name": _name(user)},
            "app": app, "courses": first + rest,
            "reportAllowed": is_member(user, settings.training_report_allowed_teams_list)}


@router.get("/center")
async def center(request: Request, app: str = "") -> dict:
    """The Training center as one grid (prds/training-center-grid-plan.md
    § 5.4): every course the member may take as one flat list, each with its
    summary, status, reminder, markers, dismissal, history, applications (by
    name) and teams. ``app`` (a route, from the Training button's address,
    TCG1) is echoed back with its name for the page's starting filter; it
    never narrows the list. Same gate as ``/mine``, and behind
    ``TRAINING_CENTER`` too, read per request: off, 404."""
    from datetime import datetime, timezone

    from portal.router import ROUTE_TITLES

    user, settings = _member(request)
    if not settings.training_center:
        raise HTTPException(status_code=404, detail="Not found.")
    store = _store(settings)
    progress = await store.progress_counts(_uid(user))
    completions = await store.completions(_uid(user))
    dismissals = await store.dismissals(_uid(user))
    today = datetime.now(timezone.utc).date()
    app = (app or "").strip().strip("/")
    app = app if app in ROUTE_TITLES else ""
    return {"user": {"id": _uid(user), "name": _name(user)},
            "app": app, "appName": ROUTE_TITLES.get(app, ""),
            "courses": service.center(user, settings, progress, completions, dismissals, today),
            "newDays": settings.training_new_days,
            "reportAllowed": is_member(user, settings.training_report_allowed_teams_list)}


# --- my training record (prds/training-center-plan.md decision 10; phase 3) ----------------
# One path segment each, so both are registered before ``GET /{course_id}``
# ("record" is also a reserved course id). The member's own record only:
# neither takes a user id.


def _record_member(request: Request) -> tuple[dict[str, Any], Settings]:
    user, settings = _member(request)
    if not settings.training_center:
        raise HTTPException(status_code=404, detail="Not found.")
    return user, settings


@router.get("/record")
async def record(request: Request) -> dict:
    """The signed-in member's training record: every completion of every
    course, every attempt, newest first (``service.record``). Same gate as
    ``/mine``, behind ``TRAINING_CENTER`` too, read per request: off, 404."""
    user, settings = _record_member(request)
    store = _store(settings)
    return {"user": {"id": _uid(user), "name": _name(user)},
            "rows": service.record(await store.completions(_uid(user)), settings)}


def _zone(tz: str):
    """The member's time zone, sent by the page; anything unknown is UTC."""
    from datetime import timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    try:
        return (ZoneInfo(tz), tz) if tz else (timezone.utc, "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return timezone.utc, "UTC"


def _file_part(text: str) -> str:
    """A person's name as part of a file name: letters, digits and hyphens."""
    import re

    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:60] or "member"


@router.get("/record.csv")
async def record_download(request: Request, tz: str = ""):
    """The training record as a CSV file, named for the member and the day,
    each cell written with ``_cell``. ``tz`` is the browser's time zone
    (``Intl``), so the file's dates and times read as the page's do; an
    unknown zone gives UTC, and the column heading names the zone used."""
    import csv
    import io
    from datetime import datetime

    from fastapi.responses import Response

    user, settings = _record_member(request)
    store = _store(settings)
    rows = service.record(await store.completions(_uid(user)), settings)
    zone, zone_name = _zone(tz.strip())
    buf = io.StringIO()
    out = csv.writer(buf)
    out.writerow(["Course", "Revision", "Attempt", f"Completed ({zone_name})", "Note"])
    for r in rows:
        at = datetime.fromisoformat(r["completedAt"]).astimezone(zone)
        out.writerow([_cell(x) for x in (r["title"], r["revision"], r["attempt"],
                                          at.strftime("%m-%d-%y %H:%M"), r["note"])])
    day = datetime.now(zone).strftime("%m-%d-%y")
    name = f"training-record-{_file_part(_name(user))}-{day}.csv"
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "Cache-Control": "no-store"})


# --- the training report (TR5, § 5.4; phase 3) -------------------------------------------
# Two path segments each, so ``GET /{course_id}`` never catches them. Read only;
# gated by TRAINING_REPORT_ALLOWED_TEAMS (administrators always pass).

REPORT_FORBIDDEN = ("The training report is for the {teams}. Ask an administrator to add "
                    "you to that team.")


def _reporter(request: Request) -> tuple[dict[str, Any], Settings]:
    user, settings = _member(request)
    teams = settings.training_report_allowed_teams_list
    if not is_member(user, teams):
        raise HTTPException(status_code=403, detail=REPORT_FORBIDDEN.format(
            teams=" or ".join(teams) or "report team"))
    return user, settings


def _report_course(course_id: str, settings: Settings) -> Course:
    course = service.courses(settings).get(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return course


async def _members(settings: Settings) -> list[dict[str, Any]]:
    """Every member, by Chapter News's rule (decision 10), read under the
    org-wide key: a member's own token cannot list the CRM's users."""
    from news import service as news_service

    client = news_service.key_client(settings)
    if client is None:
        raise HTTPException(status_code=503, detail=(
            "The training report needs the CRM, which this server does not reach."))
    return await news_service.members(client)


async def _report(course_id: str, settings: Settings) -> dict[str, Any]:
    from core.espo import EspoError

    store = _store(settings)
    course = _report_course(course_id, settings)
    try:
        members = await _members(settings)
    except EspoError as exc:
        log.warning("training report: the member list could not be read: %s", exc)
        raise HTTPException(status_code=502, detail=(
            "The list of members could not be read from the CRM just now. Try again in a minute."))
    return service.report(course, members, await store.course_records(course.id), settings)


@router.get("/report/courses")
async def report_courses(request: Request) -> dict:
    """The report's course picker: every course this deployment offers."""
    user, settings = _reporter(request)
    return {"user": {"id": _uid(user), "name": _name(user)},
            "courses": [service.summary(c, settings) for c in service.courses(settings).values()]}


@router.get("/report/people")
async def report_people(request: Request, course: str) -> dict:
    """One course's people and their statuses (decision 10)."""
    _, settings = _reporter(request)
    return await _report(course, settings)


@router.get("/report/answers")
async def report_answers(request: Request, course: str, user: str) -> dict:
    """One person's checkpoint answers in one course."""
    _, settings = _reporter(request)
    store = _store(settings)
    c = _report_course(course, settings)
    records = await store.course_records(c.id)
    progress = [r for r in records["progress"] if r["user_id"] == user]
    completions = [r for r in records["completions"] if r["user_id"] == user]
    return service.person_answers(c, progress, completions)


def _cell(value: Any) -> str:
    """A CSV cell that a spreadsheet will not read as a formula."""
    text = str(value or "")
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/report/download")
async def report_download(request: Request, course: str, state: list[str] = Query(default_factory=list)):
    """The grid as a CSV file (Doug's option B at stop 3a, 11-21-26): the
    statuses only, never the checkpoint answers. ``state``, given once per
    status, keeps the rows of the Status filter the page shows; with none,
    every row."""
    import csv
    import io
    from datetime import datetime, timezone

    from fastapi.responses import Response

    _, settings = _reporter(request)
    data = await _report(course, settings)
    wanted = {s for s in state if s}
    rows = [r for r in data["people"] if not wanted or r["state"] in wanted]
    buf = io.StringIO()
    out = csv.writer(buf)
    out.writerow(["Name", "Teams", "Status", "Revision completed", "Completed on",
                  "Last activity", "Note"])
    for r in rows:
        out.writerow([_cell(x) for x in (r["name"], ", ".join(r["teams"]), r["words"],
                                          r["revision"], r["completedOn"], r["last"], r["note"])])
    day = datetime.now(timezone.utc).strftime("%m-%d-%y")
    name = f"training-{data['course']['id']}-{day}.csv"
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "Cache-Control": "no-store"})


@router.get("/report/help")
async def report_help(request: Request, course: str) -> dict:
    """The help questions asked in one course, by step, newest first, with
    no name beside them (TR12)."""
    _, settings = _reporter(request)
    store = _store(settings)
    c = _report_course(course, settings)
    labels = {i["key"]: i["label"] for i in c.items if i["kind"] == "step"}
    steps: dict[str, list[dict[str, Any]]] = {}
    for r in await store.help_for_course(c.id):
        steps.setdefault(r["step"], []).append({
            "question": r["question"], "answer": r["answer"], "status": r["status"],
            "revision": r["revision"], "askedAt": r["asked_at"].isoformat(),
            "date": service._date(r["asked_at"])})
    order = [i["key"] for i in c.items if i["kind"] == "step"]
    keys = sorted(steps, key=lambda k: order.index(k) if k in order else len(order))
    return {"course": service.summary(c, settings),
            "steps": [{"key": k, "label": labels.get(k, k), "questions": steps[k]} for k in keys]}


# --- I need help (TR11, TR12, decisions 13 to 15; phase 5) ---------------------------------

MAX_QUESTION = 1000


def _anthropic(request: Request, settings: Settings):
    factory = getattr(request.app.state, "anthropic_client", None)
    if factory is not None:
        return factory()
    import anthropic

    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key, timeout=120.0, max_retries=1)


async def _help_state(request: Request, settings: Settings, store: Any) -> dict[str, Any]:
    """Whether I need help can answer now, and the words when it cannot."""
    from . import helpagent

    words = helpagent.unavailable_reason(
        settings, has_client=getattr(request.app.state, "anthropic_client", None) is not None)
    if not words:
        try:
            spent = await store.help_spent_this_month()
        except Exception:  # noqa: BLE001 — a database fault never opens the budget
            log.exception("training help: the month's spend could not be read")
            return {"available": False, "words": helpagent.UNAVAILABLE}
        if spent >= float(settings.training_help_monthly_budget or 0):
            words = helpagent.SPENT
    return {"available": not words, "words": words,
            "notice": ("Your questions and the answers are kept, without your name, and read "
                       "by the team that runs the training report, so they can see where "
                       "trainees get stuck. A question that names your own client could "
                       "still identify you.")}


class HelpIn(BaseModel):
    step: str = Field(max_length=32)
    question: str = Field(max_length=MAX_QUESTION)
    asUser: Optional[str] = Field(default=None, max_length=64)
    asName: Optional[str] = Field(default=None, max_length=255)


@router.post("/{course_id}/help")
async def ask_help(course_id: str, body: HelpIn, request: Request) -> dict:
    """One question about one step (§ 5.6). Never stores the person (TR12)."""
    from . import helpagent

    user, settings = _member(request)
    _same_person(user, body.asUser, body.asName)
    store = _store(settings)
    course = _course(course_id, user, settings)
    step = (body.step or "").strip()
    if step not in {i["key"] for i in course.items if i["kind"] == "step"}:
        raise HTTPException(status_code=404, detail="That step is not in this course.")
    question = (body.question or "").strip()
    if not question:
        raise HTTPException(status_code=422, detail="Type a question first.")
    state = await _help_state(request, settings, store)
    if not state["available"]:
        return {"answered": False, "words": state["words"]}
    secrets = helpagent.secrets_for(settings)
    course_md = helpagent.course_text(course, settings)
    material = helpagent.Material(
        course_id=course.id, title=course.title, step=step, course_md=course_md,
        step_md=helpagent.step_text(course_md, step), guides=helpagent.guides_of(course),
        initials=helpagent.initials(_name(user)), records=helpagent.records_client(settings),
        secrets=secrets)
    outcome = await helpagent.answer(_anthropic(request, settings), material, question,
                                     model=settings.training_help_model or "claude-opus-5-5")
    stored_question = helpagent.mask(question, secrets)
    try:
        await store.record_help(course.id, course.revision, step, stored_question,
                                outcome.answer or outcome.error,
                                "answered" if outcome.answer else "failed", outcome.cost)
    except Exception:  # noqa: BLE001 — the trainee still gets the answer
        log.exception("training help: the question on %s %s could not be kept", course.id, step)
    log.info("training help: %s step %s, %s, $%.4f", course.id, step,
             "answered" if outcome.answer else "failed", outcome.cost)
    if outcome.answer:
        return {"answered": True, "answer": outcome.answer}
    return {"answered": False, "words": ("Help could not answer. Try again in a "
                                         "minute, or ask your trainer.")}


#: A picture's content type, by its file's extension (D8: PNG or JPEG).
PICTURE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


@router.get("/{course_id}/pictures/{name}")
async def course_picture(course_id: str, name: str, request: Request) -> FileResponse:
    """One picture of a course's steps (CE8), from its folder's ``pictures/``.
    Only a file the course names, by a name the reader accepts; a missing
    file answers 404 and the page shows the description in its place."""
    user, settings = _member(request)
    course = _course(course_id, user, settings)
    if name not in render.pictures(course.doc):
        raise HTTPException(status_code=404, detail="That picture is not in this course.")
    folder = (course.markdown.parent / "pictures").resolve()
    path = (folder / name).resolve()
    if path.parent != folder or not path.is_file():
        raise HTTPException(status_code=404, detail="That picture is not in this course.")
    return FileResponse(path, media_type=PICTURE_TYPES.get(path.suffix.lower(), "image/png"),
                        headers={"Cache-Control": "private, max-age=300"})


@router.get("/{course_id}/outline")
async def course_outline(course_id: str, request: Request) -> dict:
    """The preview pane's outline (prds/training-center-grid-plan.md § 5.4):
    the course's section and step headings and its change log. A course the
    member may not take answers the course page's 404. Behind
    ``TRAINING_CENTER`` too, read per request: off, 404."""
    user, settings = _member(request)
    if not settings.training_center:
        raise HTTPException(status_code=404, detail="Not found.")
    return service.outline(_course(course_id, user, settings), settings)


@router.get("/{course_id}")
async def course_page(course_id: str, request: Request) -> dict:
    """The course page's material and this member's saved progress. Ticks
    made against an earlier significant revision are cleared here, and the
    page is told so (decision 6)."""
    user, settings = _member(request)
    store = _store(settings)
    course = _course(course_id, user, settings)
    rows = await store.progress(_uid(user), course.id)
    stale = service.stale_keys(course, rows)
    notice = ""
    if stale:
        await store.clear_items(_uid(user), course.id, stale)
        notice = (f"This course changed significantly (it is now revision {course.revision}), "
                  "so your earlier ticks and answers were cleared. Please start again.")
    live = service.live_progress(course, rows)
    completion = service.current_completion(course, await store.completions(_uid(user)))
    if completion and completion.get("restarted_at"):
        # A retake (training center phase 2): the page is worked again from
        # its first step, and says the earlier completion is kept.
        notice = notice or (f"You are taking this course again. Your completion of revision "
                            f"{completion['revision']} on {service._date(completion['completed_at'])} "
                            "is kept in your history.")
        completion = None
    return {
        **service.page(course, settings),
        "user": {"id": _uid(user), "name": _name(user)},
        "progress": {r["item_key"]: {"answer": r.get("answer"), "at": r["done_at"].isoformat()}
                     for r in live},
        "completion": _completion_view(completion),
        "notice": notice,
        "help": await _help_state(request, settings, store),
    }


class ItemIn(BaseModel):
    done: bool = True
    answer: Optional[str] = Field(default=None, max_length=MAX_ANSWER)
    asUser: Optional[str] = Field(default=None, max_length=64)
    asName: Optional[str] = Field(default=None, max_length=255)


class CompleteIn(BaseModel):
    asUser: Optional[str] = Field(default=None, max_length=64)
    asName: Optional[str] = Field(default=None, max_length=255)


@router.put("/{course_id}/items/{item_key}")
async def save_item(course_id: str, item_key: str, body: ItemIn, request: Request) -> dict:
    """Save one tick (``done``) or one checkpoint answer (``answer``; blank
    clears it) as the trainee goes (decision 6)."""
    user, settings = _member(request)
    _same_person(user, body.asUser, body.asName)
    store = _store(settings)
    course = _course(course_id, user, settings)
    item = next((i for i in course.items if i["key"] == item_key), None)
    if item is None:
        raise HTTPException(status_code=404, detail="That step is not in this course.")
    if item["kind"] == "checkpoint":
        answer = (body.answer or "").strip()
        if not answer:
            await store.clear_item(_uid(user), course.id, item_key)
            return {"key": item_key, "saved": False}
        row = await store.save_item(_uid(user), course.id, course.revision, item_key, answer)
        return {"key": item_key, "saved": True, "at": row["done_at"].isoformat()}
    if not body.done:
        await store.clear_item(_uid(user), course.id, item_key)
        return {"key": item_key, "saved": False}
    row = await store.save_item(_uid(user), course.id, course.revision, item_key, None)
    return {"key": item_key, "saved": True, "at": row["done_at"].isoformat()}


@router.post("/{course_id}/complete")
async def complete(course_id: str, request: Request, body: Optional[CompleteIn] = None) -> dict:
    """Complete the course (TR1). Pressed early, nothing is written and the
    answer names the steps not ticked and the checkpoints not answered
    (decision 7)."""
    user, settings = _member(request)
    body = body or CompleteIn()
    _same_person(user, body.asUser, body.asName)
    store = _store(settings)
    course = _course(course_id, user, settings)
    rows = await store.progress(_uid(user), course.id)
    gaps = service.missing(course, rows)
    if gaps["steps"] or gaps["checkpoints"]:
        return {"completed": False, "missing": gaps}
    row, created = await store.complete(
        _uid(user), _name(user), course.id, course.revision,
        service.answers(course, rows))
    if created:
        log.info("courses: %s completed %s at %s", _uid(user), course.id, course.revision)
    return {"completed": True, "completion": _completion_view(row),
            "onboarding": await _onboarding(user, course, settings, store)}


async def _onboarding(user: dict[str, Any], course: Course, settings: Settings,
                      store: Any) -> Optional[dict[str, Any]]:
    """The TR10 tick (phase 4), best effort: nothing it meets fails the
    completion, which is already saved."""
    from . import onboarding

    try:
        return await onboarding.after_completion(user, course, settings, store)
    except Exception:  # noqa: BLE001 — the completion is saved; say so and move on
        log.exception("courses: the onboarding tick after %s's completion of %s failed",
                      _uid(user), course.id)
        return {"state": "failed", "words": onboarding.WORDS_FAILED}


RESTART_REFUSED = ("{title} can be restarted only once you have completed it at its current "
                   "revision ({revision}). {why}")


@router.post("/{course_id}/restart")
async def restart(course_id: str, request: Request, body: Optional[CompleteIn] = None) -> dict:
    """Restart a completed course (prds/training-center-plan.md, decision 6):
    the member's ticks and answers in it are cleared and every completion is
    kept; finishing it again records the next attempt. Same gate as
    ``/mine``, behind ``TRAINING_CENTER`` too, read per request: off, 404.
    Refused (409, with the reason) unless the course is completed at its
    current significant revision and not already restarted. No CRM call and
    no action log entry (decision 12)."""
    user, settings = _member(request)
    if not settings.training_center:
        raise HTTPException(status_code=404, detail="Not found.")
    body = body or CompleteIn()
    _same_person(user, body.asUser, body.asName)
    store = _store(settings)
    course = _course(course_id, user, settings)
    title = service.summary(course, settings)["title"]
    completion = service.current_completion(course, await store.completions(_uid(user)))
    why = ""
    if completion is None:
        why = "You have not completed it at this revision yet."
    elif completion.get("restarted_at"):
        why = "You have already restarted it; continue it from the Training center."
    if not why and not await store.restart(_uid(user), course.id, completion["id"]):
        why = "It was restarted a moment ago, perhaps in another window."
    if why:
        raise HTTPException(status_code=409, detail=RESTART_REFUSED.format(
            title=title, revision=course.revision, why=why))
    log.info("courses: %s restarted %s (from %s attempt %s)", _uid(user), course.id,
             completion["revision"], completion.get("attempt") or 1)
    return {"restarted": True, "course": course.id, "revision": course.revision}


@router.post("/{course_id}/dismiss")
async def dismiss(course_id: str, request: Request, body: Optional[CompleteIn] = None) -> dict:
    """Don't remind me again: the reminder stops, in every application the
    course lists (TR3), until the course's next significant revision (TR4).
    Carries the same-person check as every save."""
    user, settings = _member(request)
    body = body or CompleteIn()
    _same_person(user, body.asUser, body.asName)
    store = _store(settings)
    course = _course(course_id, user, settings)
    await store.dismiss(_uid(user), course.id, course.major)
    log.info("courses: %s dismissed %s at %s", _uid(user), course.id, course.major)
    return {"dismissed": True, "course": course.id, "revision": course.revision}


@router.post("/{course_id}/remind")
async def remind(course_id: str, request: Request) -> dict:
    """Remind me again (My settings, prds/member-settings-plan.md, MS7): the
    member's dismissal at the course's current revision is removed, so the
    reminder shows again wherever it is due. Earlier revisions' dismissals
    stay, because they are what makes the course read "due again". No
    same-person check: the settings page names no course owner, and the
    change is only ever to the signed-in member's own reminder."""
    user, settings = _member(request)
    store = _store(settings)
    course = _course(course_id, user, settings)
    removed = await store.undismiss(_uid(user), course.id, course.major)
    log.info("courses: %s asked to be reminded of %s again (%s removed)",
             _uid(user), course.id, removed)
    return {"dismissed": False, "course": course.id, "removed": removed}
