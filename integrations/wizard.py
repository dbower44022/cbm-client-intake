"""The setup wizard of each integration (prds/integrations-tab-plan.md § 10,
rulings W1 to W6; Zoom's screens approved by Doug 11-14-26).

**The guide chooses the steps** (W2): a step in the deployment guide's step
files carries a ``wizard:`` list of screens, beside its ``actions:``; the
renderer never prints it. A screen is one action (W3) with ``what``, ``why``
and ``how``, and one of:

* ``ask:`` — a question; each answer may ``sets:`` settings and says
  ``then:`` (``next``, ``end``, or a screen id);
* ``enters:`` — a box for one setting, saved through the checked save path;
  ``sets:`` beside it saves further settings with it (phase 9);
* ``runs:`` — a button that runs a phase 7 coded action (``integrations/
  actions.py``), saving what it proposes (phase 9);
* ``connect: mailing`` — the mailing service's Connect button; the person
  returns to the same screen and clicks Done (phase 9);
* none of these — a vendor-console action, confirmed with Done.

A ``copy:`` value may hold ``{APP_BASE_URL}``, filled in from the setting
when the screen is drawn.

``check:`` is what proves the screen done: ``decided:<setting>``,
``setting_set:<key>``, ``test:<integration>`` or
``test:<integration>/<check>`` (several checks joined by commas must all
pass; a check skipped because its feature is off counts as passing, since
there is nothing to prove); none means Done. ``when:`` (``<screen>=<answer>``)
skips a screen unless an earlier answer matches. A question not answered in
this run counts, for ``when:`` only, as the one answer whose settings match
the settings now (:func:`when_answers`), so Start again keeps the branch a
saved answer chose (phase 9: Zoom Webinars' same-account question).

**Where it starts** (W5): at the first screen whose check fails, judged from
the settings and the last stored integration test — opening the wizard never
calls an outside service. A Done screen never fails on its own, so screens
before the first failing one are taken as done. Every check passing: the
integration is set up. A run in progress resumes where it was left.
**Back** revisits any earlier screen, shown in this run or taken as done
(:func:`previous_screen`), and **Review the screens** opens the first one
when every check passes (:func:`first_screen`; phase 11, Doug's option A,
11-15-26).

**Progress** is kept for the whole deployment (one row per integration, in
``integration_wizard``), so a second administrator sees the same place.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Column, DateTime, Float, Index, String, Table, Text, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.store import metadata, shared_engine

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"
END = "end"

integration_wizard = Table(
    "integration_wizard",
    metadata,
    Column("integration", String(40), primary_key=True),
    Column("progress", JSONB, nullable=False),
    Column("updated_by", String(128)),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

#: One row per call to Claude from the wizard ("Ask Claude about this"),
#: with its cost: the monthly budget counts them with the diagnoses.
integration_agent_call = Table(
    "integration_agent_call",
    metadata,
    Column("id", String(36), primary_key=True),
    Column("integration", String(40), nullable=False),
    Column("screen", String(64)),
    Column("status", String(16), nullable=False),     # running | answered | failed
    Column("answer", Text),
    Column("cost", Float, nullable=False),
    Column("asked_by", String(128)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index("ix_integration_agent_call_month", "created_at"),
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- the screens ------------------------------------------------------------------------

@dataclass(frozen=True)
class Screen:
    id: str
    step: str
    title: str
    what: str = ""
    why: str = ""
    how: str = ""
    see: str = ""
    if_not: str = ""
    ask: tuple[dict[str, Any], ...] = ()
    enters: str = ""
    check: str = ""
    copy: tuple[str, ...] = ()
    when: str = ""
    runs: str = ""
    connect: str = ""
    sets: tuple[tuple[str, str], ...] = ()

    @property
    def kind(self) -> str:
        if self.ask:
            return "question"
        if self.enters:
            return "enter"
        if self.runs:
            return "action"
        if self.connect:
            return "connect"
        return "done"

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "step": self.step, "title": self.title, "what": self.what,
                "why": self.why, "how": self.how, "see": self.see, "ifNot": self.if_not,
                "answers": [str(a.get("answer")) for a in self.ask], "enters": self.enters,
                "check": self.check, "copy": list(self.copy), "kind": self.kind,
                "runs": self.runs, "runLabel": _action_label(self.runs), "connect": self.connect}


def _action_label(name: str) -> str:
    if not name:
        return ""
    from integrations.actions import ACTIONS

    action = ACTIONS.get(name)
    return action.label if action is not None else name


_cache: dict[Any, Any] = {}
#: Each step file's parsed content, by path and modification stamp. Every
#: integration reads the same files, so a file is parsed once, not once per
#: integration: the first load of System Settings used to parse the whole
#: guide eleven times inside the request (measured 12-14-26, 4 to 5 seconds
#: on a desktop, 17 to 32 on a live system).
_parsed: dict[Any, Any] = {}


def _step_file(path: Any, stamp: int) -> dict[str, Any]:
    """One step file's content, parsed once per change of the file."""
    import yaml

    key = (str(path), stamp)
    if key not in _parsed:
        for old in [k for k in _parsed if k[0] == key[0]]:
            del _parsed[old]
        _parsed[key] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return _parsed[key]


def screens_for(integration: str, steps_dir: Any = None) -> list[Screen]:
    """Every wizard screen of the integration, in guide order. Re-read when a
    step file changes; cached otherwise."""
    from integrations.checklist import STEPS_DIR, _order, _stage_number

    directory = steps_dir or STEPS_DIR
    files = sorted(directory.glob("stage-*.yaml"), key=_stage_number)
    stamps = tuple((f.name, f.stat().st_mtime_ns) for f in files)
    stamp = (str(directory), integration, stamps)
    if stamp in _cache:
        return list(_cache[stamp])
    found: list[tuple[tuple[int, ...], int, Screen]] = []
    for path, (_, mtime) in zip(files, stamps):
        data = _step_file(path, mtime)
        for raw in data.get("steps") or []:
            integ = raw.get("integration") or []
            if integration not in (integ if isinstance(integ, list) else [integ]):
                continue
            for n, w in enumerate(raw.get("wizard") or []):
                found.append((_order(str(raw["id"])), n, Screen(
                    id=str(w["id"]), step=str(raw["id"]), title=str(w.get("title") or ""),
                    what=str(w.get("what") or ""), why=str(w.get("why") or ""),
                    how=str(w.get("how") or ""), see=str(w.get("see") or ""),
                    if_not=str(w.get("if_not") or ""), ask=tuple(w.get("ask") or ()),
                    enters=str(w.get("enters") or ""), check=str(w.get("check") or ""),
                    copy=tuple(str(c) for c in (w.get("copy") or ())), when=str(w.get("when") or ""),
                    runs=str(w.get("runs") or ""), connect=str(w.get("connect") or ""),
                    sets=tuple((str(k), str(v)) for k, v in (w.get("sets") or {}).items()),
                )))
    found.sort(key=lambda x: (x[0], x[1]))
    out = [s for _, _, s in found]
    _cache[stamp] = tuple(out)
    return out


def _check_keys(integration: str) -> Optional[set[str]]:
    """The check keys of an integration's test, or None when it has none."""
    import importlib

    from integrations.registry import integration_for

    integ = integration_for(integration)
    if integ is None or not integ.test_module:
        return None
    module = importlib.import_module(integ.test_module)
    checks = getattr(module, "CHECKS", None)
    return None if checks is None else {c.key for c in checks}


def problems(screens: list[Screen], setting_keys: set[str], integration_keys: set[str]) -> list[str]:
    """Everything wrong with the screens' keys."""
    out, ids = [], {s.id for s in screens}
    if len(ids) != len(screens):
        out.append("two screens share an id")
    for s in screens:
        kind, _, arg = s.check.partition(":")
        if s.check and kind not in ("decided", "setting_set", "test"):
            out.append(f"{s.id}: unknown check '{s.check}'")
        if kind in ("decided", "setting_set") and arg not in setting_keys:
            out.append(f"{s.id}: '{s.check}' names no setting")
        if kind == "test" and arg.split("/")[0] not in integration_keys:
            out.append(f"{s.id}: '{s.check}' names no integration")
        elif kind == "test" and "/" in arg:
            integ, _, checks = arg.partition("/")
            known = _check_keys(integ)
            for check in checks.split(","):
                if known is not None and check.strip() not in known:
                    out.append(f"{s.id}: '{s.check}' names no check '{check}' of {integ}'s test")
        if s.runs:
            from integrations.actions import ACTIONS

            if s.runs not in ACTIONS:
                out.append(f"{s.id}: runs '{s.runs}', which is no coded action")
        if s.connect and s.connect != "mailing":
            out.append(f"{s.id}: connect '{s.connect}' is not known")
        for key, _ in s.sets:
            if key not in setting_keys:
                out.append(f"{s.id}: sets '{key}', which is no setting")
        if s.sets and not s.enters:
            out.append(f"{s.id}: sets without a box (a question's answers carry their own)")
        if s.when:
            sid, _, answer = s.when.partition("=")
            target = next((t for t in screens if t.id == sid), None)
            if target is None or answer not in [str(a.get("answer")) for a in target.ask]:
                out.append(f"{s.id}: when '{s.when}' names no earlier question and answer")
        if s.enters and s.enters not in setting_keys:
            out.append(f"{s.id}: enters '{s.enters}', which is no setting")
        for a in s.ask:
            then = str(a.get("then") or "next")
            if then not in ("next", END) and then not in ids:
                out.append(f"{s.id}: answer '{a.get('answer')}' goes to unknown screen '{then}'")
            for key in (a.get("sets") or {}):
                if key not in setting_keys:
                    out.append(f"{s.id}: answer '{a.get('answer')}' sets '{key}', which is no setting")
    return out


# --- the checks ----------------------------------------------------------------------------

@dataclass
class State:
    settings: Any
    overrides: dict[str, Any] = field(default_factory=dict)
    test_runs: dict[str, dict[str, Any]] = field(default_factory=dict)
    answers: dict[str, str] = field(default_factory=dict)


def _set(value: Any) -> bool:
    from integrations.checklist import _is_set

    return _is_set(value)


def evaluate(screen: Screen, state: State) -> tuple[str, str]:
    """(pass | fail | unknown, the reason in words) for one screen's check,
    from what this application already holds."""
    import os

    from integrations.checklist import _label

    if not screen.check:
        return PASS, ""
    kind, _, arg = screen.check.partition(":")
    if kind == "decided":
        if arg in state.overrides or arg.upper() in os.environ or screen.id in state.answers:
            return PASS, "Answered."
        return FAIL, "Not answered yet."
    if kind == "setting_set":
        return (PASS, f"{_label(arg)} is set.") if _set(getattr(state.settings, arg, None)) \
            else (FAIL, f"{_label(arg)} is not set.")
    if kind == "test":
        integ, _, check = arg.partition("/")
        run = state.test_runs.get(integ)
        if not run:
            return FAIL, "The integration test has not been run yet."
        if not check:
            return (PASS, "The integration test passes.") if run.get("outcome") == "ok" \
                else (FAIL, "The integration test does not pass yet.")
        details = []
        for one in (c.strip() for c in check.split(",")):
            row = next((c for c in run.get("checks") or [] if c.get("key") == one), None)
            if row is None:
                return FAIL, "The integration test did not reach this check."
            # Skipped: the feature is switched off, so there is nothing to prove.
            if row.get("outcome") not in ("ok", "skipped"):
                return FAIL, str(row.get("detail") or row.get("label") or "")
            details.append(str(row.get("detail") or ""))
        return PASS, " ".join(d for d in details if d)
    return UNKNOWN, f"Unknown check '{screen.check}'."


def _setting_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value if value is not None else "").strip().lower()


def when_answers(screens: list[Screen], answers: dict[str, str], settings: Any) -> dict[str, str]:
    """The answers ``when:`` reads: this run's, and for a question not answered
    in it, the one answer whose ``sets`` all match the settings now. Never used
    for a ``decided:`` check, which must still be answered."""
    out: dict[str, str] = {}
    for s in screens:
        if not s.ask or s.id in answers:
            continue
        matching = [str(a.get("answer")) for a in s.ask if a.get("sets") and all(
            _setting_text(getattr(settings, k, None)) == _setting_text(v)
            for k, v in (a.get("sets") or {}).items())]
        if len(matching) == 1:
            out[s.id] = matching[0]
    out.update(answers)
    return out


def _applies(screen: Screen, answers: dict[str, str]) -> bool:
    if not screen.when:
        return True
    sid, _, answer = screen.when.partition("=")
    return answers.get(sid) == answer


def start(screens: list[Screen], state: State) -> Optional[str]:
    """The first screen whose check fails (W5), or None: every check passes."""
    branch = when_answers(screens, state.answers, state.settings)
    for s in screens:
        if not _applies(s, branch):
            continue
        if evaluate(s, state)[0] != PASS:
            return s.id
    return None


def next_screen(screens: list[Screen], current: str, answers: dict[str, str],
                then: str = "next") -> Optional[str]:
    """The screen after ``current``, following ``then``; None at the end."""
    if then == END:
        return None
    ids = [s.id for s in screens]
    if then not in ("next", "") and then in ids:
        return then
    i = ids.index(current) + 1 if current in ids else 0
    for s in screens[i:]:
        if _applies(s, answers):
            return s.id
    return None


def previous_screen(screens: list[Screen], current: str, answers: dict[str, str]) -> Optional[str]:
    """The applicable screen before ``current``, or None at the first (W5:
    **Back** revisits any screen taken as done, shown in this run or not)."""
    ids = [s.id for s in screens]
    if current not in ids:
        return None
    for s in reversed(screens[:ids.index(current)]):
        if _applies(s, answers):
            return s.id
    return None


def first_screen(screens: list[Screen], answers: dict[str, str]) -> Optional[str]:
    """The first applicable screen: where **Review the screens** opens."""
    return next((s.id for s in screens if _applies(s, answers)), None)


def shown(screens: list[Screen], state: State, progress: dict[str, Any]) -> Optional[str]:
    """The screen the page shows now, as :func:`view` works it out; None when
    the wizard is done or ended."""
    p = dict(blank(), **(progress or {}))
    if p.get("ended") or p.get("finished"):
        return None
    ids = [s.id for s in screens]
    if p["current"] in ids:
        return p["current"]
    return start(screens, state)


# --- progress ----------------------------------------------------------------------------------

#: Kept through Review and Start again: whether this integration's setup was
#: ever completed (Doug's ruling 11-15-26, option A).
KEPT = ("completed", "credsAtStart")


def credentials_set(integration: str, settings: Any) -> bool:
    """Every credential of the integration is set (the status line's rule)."""
    from integrations.registry import integration_for

    integ = integration_for(integration)
    if integ is None:
        return False
    if integ.key == "zoom":
        from core.zoom import webinars_account

        account = webinars_account(settings)
        if account.shared:
            return bool(account.host)
    return all(getattr(settings, k, None) for k in integ.credentials)


def completed(integration: str, progress: dict[str, Any], settings: Any,
              last_run: Optional[dict[str, Any]] = None) -> bool:
    """Was this setup ever completed? Any one of: it reached its last step; the
    integration's test has passed (stored as a marker, or the last run now);
    every credential was set when the setup was first opened, which covers an
    integration the deployment guide set up before the setup dialog existed.
    A row from before the marker reads the credentials as they are now."""
    if progress.get("completed") or (last_run or {}).get("outcome") == "ok":
        return True
    if "credsAtStart" in progress:
        return bool(progress["credsAtStart"])
    return credentials_set(integration, settings)


def blank() -> dict[str, Any]:
    return {"current": None, "history": [], "answers": {}, "done": [], "finished": False,
            "ended": "", "failure": None, "help": None}


class WizardStore:
    def __init__(self, database_url: str) -> None:
        self._engine = shared_engine(database_url)

    async def get(self, integration: str) -> Optional[dict[str, Any]]:
        t = integration_wizard
        async with self._engine.begin() as conn:
            row = (await conn.execute(select(t).where(t.c.integration == integration))).mappings().first()
        return dict(row["progress"]) if row else None

    async def all(self) -> dict[str, dict[str, Any]]:
        t = integration_wizard
        async with self._engine.begin() as conn:
            rows = (await conn.execute(select(t))).mappings().all()
        return {r["integration"]: dict(r["progress"]) for r in rows}

    async def put(self, integration: str, progress: dict[str, Any], *, by: str = "") -> None:
        t = integration_wizard
        stmt = pg_insert(t).values(integration=integration, progress=progress, updated_by=by or None,
                                   updated_at=_now())
        stmt = stmt.on_conflict_do_update(index_elements=[t.c.integration],
                                          set_={"progress": progress, "updated_by": by or None,
                                                "updated_at": _now()})
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def record_call(self, *, call_id: str, integration: str, screen: str, status: str,
                          answer: str = "", cost: float = 0.0, asked_by: str = "") -> None:
        t = integration_agent_call
        values = {"integration": integration, "screen": screen, "status": status, "answer": answer,
                  "cost": float(cost or 0), "asked_by": asked_by or None}
        stmt = pg_insert(t).values(id=call_id, created_at=_now(), **values)
        stmt = stmt.on_conflict_do_update(index_elements=[t.c.id], set_=values)
        async with self._engine.begin() as conn:
            await conn.execute(stmt)

    async def spent_this_month(self, *, now: Optional[datetime] = None) -> float:
        now = now or _now()
        first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        t = integration_agent_call
        async with self._engine.begin() as conn:
            total = (await conn.execute(
                select(func.coalesce(func.sum(t.c.cost), 0.0)).where(t.c.created_at >= first))).scalar()
        return float(total or 0.0)


def make_wizard_store(settings: Any) -> Optional[WizardStore]:
    if not getattr(settings, "store_enabled", False):
        return None
    return WizardStore(settings.database_url)


# --- what the page shows ----------------------------------------------------------------------

def _prefill(screen: Screen, settings: Any) -> dict[str, Any]:
    """The box's current value; a secret only as set or not set."""
    from core.settings_registry import is_secret

    if not screen.enters:
        return {}
    value = getattr(settings, screen.enters, None)
    if is_secret(screen.enters):
        return {"secret": True, "isSet": _set(value), "value": ""}
    return {"secret": False, "isSet": _set(value), "value": "" if value is None else str(value)}


def view(integration: str, settings: Any, overrides: dict[str, Any],
         test_runs: dict[str, dict[str, Any]], progress: Optional[dict[str, Any]],
         screens: Optional[list[Screen]] = None) -> Optional[dict[str, Any]]:
    """The wizard as the page draws it, or None when the integration has no
    screens yet. Never calls an outside service."""
    screens = screens if screens is not None else screens_for(integration)
    if not screens:
        return None
    p = dict(blank(), **(progress or {}))
    state = State(settings=settings, overrides=overrides, test_runs=test_runs, answers=p["answers"])
    ids = [s.id for s in screens]
    current = p["current"] if p["current"] in ids else None
    status = "running"
    if p.get("ended"):
        status, current = "ended", None
    elif p.get("finished"):
        status, current = "done", None
    elif current is None:
        current = start(screens, state)
        if current is None:
            status = "done"
    back_to = previous_screen(screens, current, when_answers(screens, p["answers"], settings)) \
        if current else None
    # A setup someone started and left partway (the status screen's "Continue
    # setup"): a screen chosen by an action, not one worked out from the checks.
    # Only a setup never completed continues; once completed, a failure is Fix.
    in_progress = status == "running" and p["current"] in ids and bool(p["history"] or p["answers"]) \
        and not completed(integration, p, settings, test_runs.get(integration))
    out: dict[str, Any] = {"status": status, "total": len(screens), "ended": p.get("ended") or "",
                           "canBack": bool(p["history"]) or back_to is not None, "help": p.get("help"),
                           "inProgress": in_progress}
    if current:
        screen = screens[ids.index(current)]
        result, reason = evaluate(screen, state)
        drawn = dict(screen.as_dict(), **_prefill(screen, settings))
        base = str(getattr(settings, "app_base_url", "") or "").strip().rstrip("/") or "https://APP-ADDRESS"
        drawn["copy"] = [c.replace("{APP_BASE_URL}", base) for c in drawn["copy"]]
        out.update(position=ids.index(current) + 1, screen=drawn,
                   failure=p.get("failure") if (p.get("failure") or {}).get("screen") == current else None,
                   checkNow={"result": result, "reason": reason} if screen.check else None)
    return out
