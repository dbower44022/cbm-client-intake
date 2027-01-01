"""The rules of a defect's verification and repair (#170,
prds/170-defect-resolution-plan.md, rulings DR1 to DR8).

Every rule is here; the router and the page decide nothing. The path of one
defect: a new problem waits for the program; the program verifies it from a
cleaned copy (``cleaning.py``) and writes its findings and, for a defect it
reproduced, a plan; a Developer approves that version of the plan; the program
makes the repair; a Developer approves that one commit for release. Nothing
here pushes, merges or releases anything, and nothing changes a report's
status: the program suggests one.

- **A Developer** holds the Developer role and the support team or the
  committee role (:func:`is_developer`). The role alone opens nothing (DR3).
- **An approval names exactly what it approves**: the version of the plan, the
  40-character commit of the repair. Anything newer, and it is refused (DR1, DR4).
- **The full report** goes only into a run a support team member released it
  for (DR6).
- **The month's limit** (DR8) is checked where the run is taken, inside
  ``store.unit``, with every other request waiting. What a run may cost is set
  aside when it starts; what it did cost takes its place when it ends. A run
  that never reported a cost counts in full.
- **Each refusal is asked once** (the ``_may_…`` functions): the page shows
  its words when the button is pressed, and the action itself refuses with them.
- **The central history names a report by its reference only.** Administrators
  read it, and an administrator may see no report (CS11): never a title, a
  finding or a comment there.
"""

from __future__ import annotations

import hmac
import logging
import math
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterable, Optional

from central import access, reports, triage
from central.service import Refused
from core.enrollment import digest, new_token

from . import cleaning, compare

log = logging.getLogger("cbm_intake.central.repairs")

OFF = "The verification of defects is not switched on at the central system."
CATEGORY = "Defects"
PROGRAM = "The repair program"
CENTRAL = "The central system"

#: How long the program keeps a run without a word. Each ``progress`` begins it again.
LEASE = timedelta(minutes=30)
#: A run taken this often and never finished is stopped: each time costs money.
MAX_ATTEMPTS = 3
#: Less than this left of a month is not worth starting a verification with.
SMALLEST_RUN = 1.0
WARN_AT = 0.8
SILENT_AFTER = timedelta(hours=24)
#: A plan is approved, and a repair started, only for a report a person confirmed.
APPROVABLE = ("confirmed", "scheduled")

RESULTS = {"reproduced": "Reproduced", "not_reproduced": "Not reproduced here", "duplicate": "Probably a duplicate",
           "already_fixed": "Already fixed in a later version", "needs_full": "Needs the full report"}
CONFIDENCE = {"verified": "Verified", "partly": "Partly verified", "uncertain": "Uncertain"}
SUGGESTED = ("confirmed", "cant_reproduce", "as_designed", "duplicate", "fixed", "needs_info")

TEXT_MAX = 20_000
LINE_MAX = 500
COMMENT_MAX = 4000
PATCH_MAX = 1_000_000
PICTURES_MAX = 8
#: The largest request the program may send: a repair with its pictures.
MAX_BODY_BYTES = 20 * 1024 * 1024


def _now() -> datetime:
    return datetime.now(timezone.utc)


def repairs_on(settings: Any) -> bool:
    """Whether the program may be given a repair to make (``DEFECT_REPAIRS``).
    Off, verifications and plans go on and an approved plan waits."""
    return bool(settings.defect_repairs)


# --- who may do what (DR3) -----------------------------------------------------------------------


def is_developer(who: dict[str, Any]) -> bool:
    return access.DEVELOPER in (who.get("roles") or []) and reports.sees_all(who)


def _need_developer(who: dict[str, Any], what: str) -> None:
    if not is_developer(who):
        raise Refused(403, f"{what} is for a Developer: a person who holds the Developer role and also the Support team "
                           "or the Committee role. Ask a central services administrator if you need it.")


def _need_support(who: dict[str, Any], what: str) -> None:
    if triage.SUPPORT not in triage.roles_of(who):
        raise Refused(403, f"{what} is for the support team. Ask a central services administrator if you need that role.")


def _person(who: dict[str, Any]) -> tuple[str, str]:
    return triage.person_key(who.get("chapterId") or "", who.get("userId") or ""), triage.actor_name(who)


# --- the program's key ----------------------------------------------------------------------------


NO_KEY = ("No key for the repair program has been issued on this central system. Issue one in the deployment's console "
          "with: python -m central.bootstrap repair-key")
WRONG_KEY = ("The key is not this central system's current key for the repair program: it is wrong, or a newer one "
             "replaced it.")


async def issue_key(store: Any, people: Any, now: Optional[datetime] = None) -> str:
    """A new key for the program, returned once. Only its hash is kept."""
    key = new_token()
    await store.set_key(digest(key), now or _now())
    await people.add_history({
        "actor_name": "The deployment's console", "category": CATEGORY, "action": "Issue the repair program's key",
        "summary": "Issued a new key for the repair program in the deployment's console; the previous key no longer works",
        "details": {}})
    return key


async def check_key(store: Any, authorization: str) -> None:
    row = await store.key()
    if not row:
        raise Refused(401, NO_KEY)
    raw = str(authorization or "")
    key = raw[7:].strip() if raw.lower().startswith("bearer ") else ""
    if not key or not hmac.compare_digest(digest(key), row["key_hash"]):
        raise Refused(401, WRONG_KEY)


# --- the central history ------------------------------------------------------------------------------


async def record(people: Any, who: Optional[dict[str, Any]], action: str, reference: str, summary: str,
                 fields: Optional[dict[str, Any]] = None, *, actor: str = PROGRAM) -> None:
    """One entry. Never a word of the report, the plan or a comment."""
    try:
        await people.add_history({
            "actor_chapter_id": (who or {}).get("chapterId") or "", "actor_user_id": (who or {}).get("userId") or "",
            "actor_name": (triage.actor_name(who) if who else actor)[:255], "category": CATEGORY, "action": action,
            "summary": summary, "details": {"report": reference, **({"fields": fields} if fields else {})}})
    except Exception as exc:  # noqa: BLE001 — the action itself is done
        log.warning("central history write failed (%s): %s", action, type(exc).__name__)


# --- money (DR8) --------------------------------------------------------------------------------------


def month_of(when: datetime) -> str:
    return when.astimezone(timezone.utc).strftime("%Y-%m")


def dollars(amount: float) -> str:
    return f"${amount:,.2f}"


def _limit(value: Any) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return 0.0
    return v if math.isfinite(v) and v > 0 else 0.0


def _ceiling(settings: Any, kind: str) -> float:
    return _limit(settings.defect_repair_ceiling if kind == "repair" else settings.defect_verify_ceiling)


def counted(attempt: dict[str, Any]) -> float:
    """What an attempt counts against its month: while it runs, all that was
    set aside for it; afterwards what it cost, or all of it if never told."""
    cost = attempt["cost"]
    if attempt["ended_at"] is None:
        return max(attempt["ceiling"], cost or 0.0)
    return attempt["ceiling"] if cost is None else cost


@dataclass(frozen=True)
class Money:
    month: str
    budget: float
    spent: float            # everything that counts, what is set aside included
    aside: float            # the part set aside for runs not yet ended
    one_more: Optional[dict[str, Any]]      # a permission not yet used

    @property
    def left(self) -> float:
        return max(0.0, round(self.budget - self.spent, 4))

    def sets_aside(self, kind: str, ceiling: float) -> float:
        """What a run of this kind may have now; 0 when it must wait. A repair
        starts only with its full ceiling; a verification takes what is left."""
        if ceiling <= 0:
            return 0.0
        if kind == "repair":
            return ceiling if self.left >= ceiling else 0.0
        return min(ceiling, self.left) if self.left >= min(SMALLEST_RUN, ceiling) else 0.0


async def money(reader: Any, settings: Any, now: datetime) -> Money:
    month = month_of(now)
    attempts = await reader.rows("attempt", month=month)
    free = [a for a in await reader.rows("allowance", month=month) if not a["attempt_id"]]
    return Money(month, _limit(settings.defect_monthly_budget), round(sum(counted(a) for a in attempts), 4),
                 round(sum(counted(a) for a in attempts if a["ended_at"] is None), 4), free[0] if free else None)


# --- a report's work ------------------------------------------------------------------------------------


@dataclass
class Work:
    """Everything kept about one report, oldest first."""
    report: dict[str, Any]
    runs: list[dict[str, Any]]
    plans: list[dict[str, Any]]
    repairs: list[dict[str, Any]]

    @property
    def status(self) -> str:
        return self.report.get("status") or "new"

    @property
    def last(self) -> Optional[dict[str, Any]]:
        return self.runs[-1] if self.runs else None

    @property
    def live(self) -> Optional[dict[str, Any]]:
        return self.last if self.last and self.last["state"] in ("waiting", "running") else None

    @property
    def plan(self) -> Optional[dict[str, Any]]:
        return self.plans[-1] if self.plans else None

    @property
    def repair(self) -> Optional[dict[str, Any]]:
        """The newest repair, while it is a repair of the newest plan."""
        r = self.repairs[-1] if self.repairs else None
        return r if r and self.plan and r["plan_id"] == self.plan["id"] else None


async def work_of(reader: Any, report: dict[str, Any]) -> Work:
    rid = report["id"]
    return Work(report, await reader.rows("run", report_id=rid), await reader.rows("plan", report_id=rid),
                await reader.rows("repair", report_id=rid))


def investigated(report: Optional[dict[str, Any]]) -> bool:
    """An open problem. Ideas are never investigated."""
    return bool(report) and report.get("kind") == "problem" and (report.get("status") or "new") not in triage.CLOSED


def _offerable(run: dict[str, Any], report: Optional[dict[str, Any]]) -> bool:
    return investigated(report) and (run["kind"] == "verify" or (report.get("status") or "new") in APPROVABLE)


#: Each stage: its words, and who acts next.
STAGES = {
    "none": ("Not verified", "none"),
    "closed": ("Closed", "done"),
    "waiting": ("Waiting to be verified", "program"),
    "verifying": ("Being verified", "program"),
    "needs_full": ("Needs the full report", "support"),
    "plan_early": ("Plan ready; confirm the report first", "support"),
    "plan_waits": ("Plan waits for a Developer", "developer"),
    "queued": ("Plan approved; the repair waits to start", "program"),
    "repairing": ("Being repaired", "program"),
    "repair_early": ("Repair ready; confirm the report first", "support"),
    "repair_waits": ("Repair waits for a Developer", "developer"),
    "release": ("Repair approved for release", "done"),
    "plan_rejected": ("Plan rejected", "done"),
    "repair_rejected": ("Repair rejected", "done"),
    "stopped": ("The verification stopped", "support"),
    "found": ("", "done"),
}


def stage(w: Work) -> tuple[str, str, str]:
    """Where the work stands: its key, its words and who acts next."""
    key = _stage(w)
    words, group = STAGES[key]
    if key == "found":
        words = RESULTS.get((w.last or {}).get("result") or "", "Verified")
        if (w.last or {}).get("result") == "reproduced":
            words += ", with no plan"
    return key, words, group


def _stage(w: Work) -> str:
    if not w.last:
        return "none"
    if not investigated(w.report):
        return "closed"
    if w.live:
        waiting = w.live["state"] == "waiting"
        return ("waiting" if waiting else "verifying") if w.live["kind"] == "verify" else "queued" if waiting else "repairing"
    early = w.status not in APPROVABLE
    if w.repair and w.repair["state"] == "waiting":
        return "repair_early" if early else "repair_waits"
    if w.plan and w.plan["state"] == "waiting":
        return "plan_early" if early else "plan_waits"
    if w.last["state"] == "stopped":
        return "stopped"
    if w.last["kind"] == "verify" and w.last["result"] == "needs_full":
        return "needs_full"
    if w.repair and w.repair["state"] in ("approved", "rejected") and w.last["kind"] == "repair":
        return "release" if w.repair["state"] == "approved" else "repair_rejected"
    if w.plan and w.plan["state"] == "rejected" and w.plan["run_id"] == w.last["id"]:
        return "plan_rejected"
    return "found"


# --- may this be done, and if not, why ---------------------------------------------------------------------


def _may_work(w: Work) -> None:
    if w.report.get("kind") != "problem":
        raise Refused(409, "This report is an idea, and only problems are verified.")
    if w.status in triage.CLOSED:
        raise Refused(409, f"This report is closed ({triage.status_words(w.status)}). Reopen it first, with Change status.")


def _may_run(w: Work) -> None:
    _may_work(w)
    if w.live:
        raise Refused(409, "The program already has this report to work on: " + stage(w)[1].lower() + ".")


def may_verify(w: Work, who: dict[str, Any]) -> None:
    _need_support(who, "Asking for a verification")
    _may_run(w)
    if w.repair and w.repair["state"] == "waiting":
        raise Refused(409, "A finished repair of this report waits for a Developer. They decide on it first.")


def may_release_full(w: Work, who: dict[str, Any]) -> None:
    _need_support(who, "Releasing the full report")
    _may_run(w)
    if not (w.last and w.last["state"] == "done" and w.last["result"] == "needs_full"):
        raise Refused(409, "The program has not asked for the full report. It is released only when a verification ends "
                           "with “Needs the full report”.")


def _may_decide(w: Work, who: dict[str, Any], what: str, item: Optional[dict[str, Any]]) -> None:
    _need_developer(who, f"Deciding on a {what}")
    _may_work(w)
    if not item:
        raise Refused(409, f"There is no {what} to decide on.")
    if item["state"] != "waiting":
        words = {"approved": "approved", "returned": "returned", "rejected": "rejected"}.get(item["state"])
        raise Refused(409, f"This {what} was already {words} by {item['decided_by_name']}." if words
                      else f"This {what} was replaced by a newer one.")
    if w.live:
        raise Refused(409, "The program is working on this report again, and what it finds may change this "
                           f"{what}. Wait for it to finish.")


def may_decide_plan(w: Work, who: dict[str, Any]) -> None:
    _may_decide(w, who, "plan", w.plan)


def may_decide_repair(w: Work, who: dict[str, Any]) -> None:
    _may_decide(w, who, "repair", w.repair)


def may_approve(w: Work) -> None:
    if w.status not in APPROVABLE:
        raise Refused(409, f"This report is {triage.status_words(w.status)}. The support team confirms it first, with Change "
                           "status; then it can be approved.")


def _why_not(check: Callable[[], Any]) -> str:
    try:
        check()
    except Refused as exc:
        return exc.detail
    return ""


# --- asking for work -----------------------------------------------------------------------------------------


async def _ask(u: Any, report_id: str, kind: str, how: str, now: datetime, who: Optional[dict[str, Any]] = None,
               *, full: bool = False, comment: str = "", plan_id: str = "") -> dict[str, Any]:
    key, name = _person(who) if who else ("", "")
    return await u.add("run", {
        "report_id": report_id, "kind": kind, "state": "waiting", "how": how, "asked_at": now, "asked_by": key or None,
        "asked_by_name": name or None, "full_report": full, "comment": comment or None, "plan_id": plan_id or None})


async def arrived(store: Any, people: Any, report: dict[str, Any], now: Optional[datetime] = None) -> bool:
    """A new report arrived (DR5): a problem waits for a verification, once.
    An idea never does."""
    if not investigated(report):
        return False
    async with store.unit() as u:
        if await u.rows("run", report_id=report["id"]):
            return False
        await _ask(u, report["id"], "verify", "new", now or _now())
    await record(people, None, "Ask for a verification", report["reference"],
                 f"Report {report['reference']} arrived and waits to be verified", actor=CENTRAL)
    return True


async def verify_again(store: Any, people: Any, report: dict[str, Any], who: dict[str, Any],
                       now: Optional[datetime] = None) -> None:
    async with store.unit() as u:
        may_verify(await work_of(u, report), who)
        await _ask(u, report["id"], "verify", "again", now or _now(), who)
    await record(people, who, "Ask for a verification", report["reference"],
                 f"Asked for report {report['reference']} to be verified again")


async def release_full(store: Any, people: Any, report: dict[str, Any], who: dict[str, Any],
                       now: Optional[datetime] = None) -> None:
    """The full report, for the one verification this starts (DR6)."""
    async with store.unit() as u:
        may_release_full(await work_of(u, report), who)
        await _ask(u, report["id"], "verify", "full", now or _now(), who, full=True)
    await record(people, who, "Release the full report", report["reference"],
                 f"Released the full report {report['reference']} to Claude for one verification")


# --- a Developer decides (DR1, DR4) ------------------------------------------------------------------------------


DECISIONS = {"approve": "approved", "return": "returned", "reject": "rejected"}


def _decision(body: dict[str, Any]) -> tuple[str, str]:
    what = str(body.get("decision") or "")
    if what not in DECISIONS:
        raise Refused(400, "Choose to approve, return or reject.")
    comment = triage._text(body.get("comment"), COMMENT_MAX + 1)
    if len(comment) > COMMENT_MAX:
        raise Refused(400, f"The comment is longer than {COMMENT_MAX:,} characters.")
    if what != "approve" and not comment:
        raise Refused(400, "Write a comment: what should change." if what == "return" else "Write a comment: why not.")
    return what, comment


def _decided(what: str, comment: str, who: dict[str, Any], now: datetime) -> dict[str, Any]:
    key, name = _person(who)
    return {"state": DECISIONS[what], "decided_at": now, "decided_by": key, "decided_by_name": name,
            "comment": comment or None}


async def decide_plan(store: Any, people: Any, report: dict[str, Any], who: dict[str, Any], body: dict[str, Any],
                      now: Optional[datetime] = None) -> None:
    """``body``: ``decision``, ``version`` (the one the person read) and ``comment``."""
    when = now or _now()
    what, comment = _decision(body)
    async with store.unit() as u:
        w = await work_of(u, report)
        _need_developer(who, "Deciding on a plan")
        if w.plan and body.get("version") != w.plan["version"]:
            raise Refused(409, f"The plan has changed: version {w.plan['version']} is the newest, and your decision names "
                               "another. Close this and read the newest one.")
        may_decide_plan(w, who)
        if what == "approve":
            may_approve(w)
        await u.change("plan", w.plan["id"], _decided(what, comment, who, when))
        if what == "approve":
            await _ask(u, report["id"], "repair", "approved", when, who, comment=comment, plan_id=w.plan["id"])
        elif what == "return":
            await _ask(u, report["id"], "verify", "returned", when, who, comment=comment)
    version = w.plan["version"]
    await record(people, who, f"{what.capitalize()} a repair plan", report["reference"],
                 f"{DECISIONS[what].capitalize()} version {version} of the plan for report {report['reference']}",
                 {"plan": {"from": f"version {version}, waiting", "to": f"version {version}, {DECISIONS[what]}"}})


async def decide_repair(store: Any, people: Any, report: dict[str, Any], who: dict[str, Any], body: dict[str, Any],
                        now: Optional[datetime] = None) -> None:
    """``body``: ``decision``, ``commit`` (all 40 characters) and ``comment``."""
    when = now or _now()
    what, comment = _decision(body)
    async with store.unit() as u:
        w = await work_of(u, report)
        _need_developer(who, "Deciding on a repair")
        if w.repair and str(body.get("commit") or "") != w.repair["commit_id"]:
            raise Refused(409, f"The repair has changed: commit {w.repair['commit_id'][:12]} is the newest, and your decision "
                               "names another. Close this and read the newest one.")
        may_decide_repair(w, who)
        if what == "approve":
            may_approve(w)
        await u.change("repair", w.repair["id"], _decided(what, comment, who, when))
        if what == "return":
            await _ask(u, report["id"], "repair", "returned", when, who, comment=comment, plan_id=w.repair["plan_id"])
    commit = w.repair["commit_id"]
    words = "Approved commit {} for release, for report {}" if what == "approve" else \
        DECISIONS[what].capitalize() + " the repair at commit {} of report {}"
    await record(people, who, f"{what.capitalize()} a finished repair", report["reference"],
                 words.format(commit, report["reference"]),
                 {"repair": {"from": f"commit {commit[:12]}, waiting", "to": f"commit {commit[:12]}, {DECISIONS[what]}"}})


# --- one more run (DR8) ---------------------------------------------------------------------------------------------


def _may_allow(who: dict[str, Any], m: Money, blocked: bool) -> None:
    _need_developer(who, "Allowing one more run")
    if m.budget <= 0:
        raise Refused(409, "The month's limit is set to $0 in System Settings, so nothing runs. Raise the limit there first.")
    if m.one_more:
        raise Refused(409, f"{m.one_more['given_by_name']} already allowed one more run, and it has not started yet.")
    if not blocked:
        raise Refused(409, "Nothing is waiting because of the month's limit, so no permission is needed.")


async def allow_one_more(store: Any, people: Any, report_rows: Iterable[dict[str, Any]], settings: Any,
                         who: dict[str, Any], now: Optional[datetime] = None) -> None:
    when = now or _now()
    by_id = {r["id"]: r for r in report_rows}
    async with store.unit() as u:
        m = await money(u, settings, when)
        _may_allow(who, m, bool(_blocked(await _queue(u, by_id, settings), m, settings)))
        key, name = _person(who)
        await u.add("allowance", {"month": m.month, "given_at": when, "given_by": key, "given_by_name": name})
    await record(people, who, "Allow one more run", "", f"Allowed one more run past the limit of {m.month}")


async def _queue(reader: Any, by_id: dict[str, dict[str, Any]], settings: Any) -> list[dict[str, Any]]:
    """The runs that could start now but for money: approved repairs first,
    then the oldest."""
    kinds = ("verify", "repair") if repairs_on(settings) else ("verify",)
    waiting = [r for r in await reader.rows("run", state="waiting")
               if r["kind"] in kinds and _offerable(r, by_id.get(r["report_id"]))]
    return sorted(waiting, key=lambda r: (r["kind"] != "repair", r["asked_at"]))


def _blocked(queue: list[dict[str, Any]], m: Money, settings: Any) -> list[dict[str, Any]]:
    return [r for r in queue if not m.sets_aside(r["kind"], _ceiling(settings, r["kind"]))]


# --- the program takes a run --------------------------------------------------------------------------------------------


async def _sweep(u: Any, now: datetime) -> list[tuple[str, str]]:
    """Runs whose program went silent wait again; the third time, they stop.
    What they spent still counts. Answers (report id, what happened)."""
    out = []
    for run in await u.rows("run", state="running"):
        attempts = await u.rows("attempt", run_id=run["id"])
        if attempts[-1]["lease_until"] > now:
            continue
        await u.change("attempt", attempts[-1]["id"], {"ended_at": now, "ended_how": "cut"})
        if len(attempts) < MAX_ATTEMPTS:
            await u.change("run", run["id"], {"state": "waiting"})
            out.append((run["report_id"], "was cut short and waits to be started again"))
        else:
            await _stop(u, run, now, f"The program stopped answering {MAX_ATTEMPTS} times while it worked on this.")
            out.append((run["report_id"], f"was cut short {MAX_ATTEMPTS} times and is stopped"))
    return out


async def _stop(u: Any, run: dict[str, Any], now: datetime, why: str) -> None:
    await u.change("run", run["id"], {"state": "stopped", "stopped_why": why, "ended_at": now})
    if run["kind"] == "repair":
        # The plan stands, but it takes a person's new approval to spend again.
        await u.change("plan", run["plan_id"], {"state": "waiting", "decided_at": None, "decided_by": None,
                                                "decided_by_name": None, "comment": None})


async def take(store: Any, people: Any, report_store: Any, chapters: dict[str, str], settings: Any,
               now: Optional[datetime] = None) -> dict[str, Any]:
    """The next run for the program, with its report; or no work, and why."""
    when = now or _now()
    by_id = {r["id"]: r for r in await report_store.list()}
    run, lease, aside = None, "", 0.0
    async with store.unit() as u:
        swept = await _sweep(u, when)
        queue, m = await _queue(u, by_id, settings), await money(u, settings, when)
        for r in queue:
            aside = m.sets_aside(r["kind"], _ceiling(settings, r["kind"]))
            if aside:
                run = r
                break
        one_more = False
        if run is None and m.one_more and m.budget > 0:
            run = next((r for r in queue if _ceiling(settings, r["kind"])), None)
            one_more = run is not None
            aside = _ceiling(settings, run["kind"]) if run else 0.0
        if run is not None:
            lease = new_token()
            number = len(await u.rows("attempt", run_id=run["id"])) + 1
            attempt = await u.add("attempt", {
                "run_id": run["id"], "number": number, "lease_hash": digest(lease), "started_at": when,
                "lease_until": when + LEASE, "month": m.month, "ceiling": round(aside, 4), "one_more": one_more})
            if one_more:
                await u.change("allowance", m.one_more["id"], {"attempt_id": attempt["id"]})
            await u.change("run", run["id"], {"state": "running"})
            w = await work_of(u, by_id[run["report_id"]])
    for report_id, what in swept:
        ref = (by_id.get(report_id) or {}).get("reference") or ""
        await record(people, None, "Cut short", ref, f"The work on report {ref} {what}", actor=CENTRAL)
    if run is None:
        if queue:
            return {"work": None, "why": "limit", "words": f"{dollars(m.spent)} of this month's {dollars(m.budget)} is spent "
                                                            "or set aside, so nothing new starts."}
        return {"work": None, "why": "nothing", "words": "Nothing is waiting."}
    report = by_id[run["report_id"]]
    ref = report["reference"]
    try:
        given = _given(w, run, await report_store.events(report["id"]), chapters.get(report["chapter_id"], ""))
    except Exception as exc:  # noqa: BLE001 — a report that cannot be cleaned is not handed out
        log.error("repairs: report %s could not be prepared (%s)", ref, type(exc).__name__)
        async with store.unit() as u:
            await u.change("attempt", attempt["id"], {"ended_at": when, "ended_how": "stopped", "cost": 0})
            await _stop(u, run, when, "The central system could not prepare a cleaned copy of this report, so nothing was "
                                      "given to Claude.")
        await record(people, None, "Stop a run", ref, f"Report {ref} could not be cleaned, so it was not handed out",
                     actor=CENTRAL)
        return {"work": None, "why": "nothing", "words": "Nothing is waiting."}
    words = "a repair" if run["kind"] == "repair" else "a verification"
    await record(people, None, "Start a run", ref, f"Started {words} of report {ref}"
                 + (", with the full report" if run["full_report"] else "") + f"; at most {dollars(aside)}"
                 + (", on a Developer's permission" if one_more else ""))
    return {"work": {"runId": run["id"], "kind": run["kind"], "attempt": number, "lease": lease,
                     "leaseUntil": (when + LEASE).isoformat(), "ceiling": round(aside, 4), **given}}


def _given(w: Work, run: dict[str, Any], events: list[dict[str, Any]], chapter: str) -> dict[str, Any]:
    """What goes to the program: the report, cleaned unless this very run was
    given the full one; what came before; and a repair's approved plan."""
    r, full = w.report, bool(run["full_report"])
    if full:
        report = {"full": True, "chapter": chapter, "summary": r.get("summary") or "",
                  **reports.public_report(r, {r["chapter_id"]: chapter}),
                  "conversation": [{"at": e["at"], "from": "reporter" if e["side"] == "reporter" else "support",
                                    "question": bool((e.get("details") or {}).get("question")), "text": e["text"]}
                                   for e in events if e["kind"] == "message"]}
        said = run["comment"] or ""
    else:
        report = cleaning.cleaned(r, events, chapter)
        said = cleaning.Cleaner(cleaning.known_values(r)).prose(run["comment"], "", names=False)
    done = [x for x in w.runs if x["kind"] == "verify" and x["state"] == "done"]
    out: dict[str, Any] = {"report": report, "comment": said, "before": None}
    if run["kind"] == "repair":
        plan = next(p for p in w.plans if p["id"] == run["plan_id"])
        out["plan"] = {"version": plan["version"], **plan["plan"]}
        if run["how"] == "returned" and w.repairs:
            old = w.repairs[-1]
            out["before"] = {"repair": old["repair"], "branch": old["branch"], "commit": old["commit_id"]}
    elif done:
        out["before"] = {"result": done[-1]["result"], "findings": done[-1]["findings"],
                         "plan": {"version": w.plan["version"], **w.plan["plan"]} if w.plan else None}
    return out


# --- the program reports back ------------------------------------------------------------------------------------------------


async def _held(reader: Any, run_id: str, lease: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """The run and the attempt a lease belongs to."""
    lease = str(lease or "")
    found = [a for a in await reader.rows("attempt", lease_hash=digest(lease))] if lease else []
    if not found or found[0]["run_id"] != run_id:
        raise Refused(403, "This request does not carry the lease of that run.")
    runs = [r for r in await reader.rows("run", id=run_id)]
    return runs[0], found[0]


def _cost(body: dict[str, Any]) -> float:
    v = body.get("cost")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 100_000:
        raise Refused(400, "Say what the run has cost so far, in dollars: cost must be a number.")
    return round(float(v), 4)


async def _spend(store: Any, run_id: str, body: dict[str, Any], now: datetime) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write down what the run has cost, whatever else becomes of the request:
    money spent counts, also when its lease has ended. The cost never falls."""
    cost = _cost(body)
    async with store.unit() as u:
        run, attempt = await _held(u, run_id, body.get("lease"))
        values: dict[str, Any] = {"cost": max(cost, attempt["cost"] or 0.0)}
        if attempt["ended_at"] is None:
            values["lease_until"] = now + LEASE
        await u.change("attempt", attempt["id"], values)
        attempt.update(values)
    return run, attempt


ENDED = ("This run has ended: its lease ran out, and the work was offered again. What it cost is written down; its result "
         "is not used.")


async def progress(store: Any, run_id: str, body: dict[str, Any], now: Optional[datetime] = None) -> dict[str, Any]:
    """Still working. ``stop`` says the run has reached its ceiling."""
    _, attempt = await _spend(store, run_id, body, now or _now())
    if attempt["ended_at"] is not None:
        raise Refused(409, ENDED)
    return {"leaseUntil": attempt["lease_until"].isoformat(), "ceiling": attempt["ceiling"],
            "stop": attempt["cost"] >= attempt["ceiling"]}


async def _finish(store: Any, run_id: str, lease: Any, kind: str, now: datetime,
                  write: Callable[[Any, dict[str, Any]], Any]) -> bool:
    """End the run with what ``write`` keeps. False when this same request had
    been received before: the program asks again when an answer is lost."""
    async with store.unit() as u:
        run, attempt = await _held(u, run_id, lease)
        if attempt["ended_how"] == "done" and run["kind"] == kind:
            return False
        if attempt["ended_at"] is not None or run["state"] != "running":
            raise Refused(409, ENDED)
        if run["kind"] != kind:
            raise Refused(400, f"This run is a {'repair' if run['kind'] == 'repair' else 'verification'}.")
        await u.change("attempt", attempt["id"], {"ended_at": now, "ended_how": "done"})
        await write(u, run)
    return True


def _words(body: dict[str, Any], key: str, said: str, *, need: bool = True, limit: int = TEXT_MAX) -> str:
    """A text of the program's. Never cut short: a person decides on it."""
    raw = body.get(key)
    if raw is not None and not isinstance(raw, str):
        raise Refused(400, f"{key} must be text.")
    text = triage._text(raw, limit + 1)
    if need and not text:
        raise Refused(400, f"Say {said} ({key}).")
    if len(text) > limit:
        raise Refused(400, f"{key} is longer than {limit:,} characters.")
    return text


def _lines(body: dict[str, Any], key: str, most: int = 50) -> list[str]:
    raw = body.get(key) or []
    if not isinstance(raw, list) or len(raw) > most or not all(isinstance(x, str) and len(x) <= LINE_MAX for x in raw):
        raise Refused(400, f"{key} must be a list of at most {most} lines of at most {LINE_MAX} characters.")
    return [t for t in (triage._line(x, LINE_MAX) for x in raw) if t]


def _files(body: dict[str, Any], *, need: bool) -> list[dict[str, str]]:
    raw = body.get("files") or []
    if not isinstance(raw, list) or len(raw) > 200 or not all(isinstance(f, dict) for f in raw):
        raise Refused(400, "files must be a list of at most 200 files, each with its path and why.")
    out = [{"path": _words(f, "path", "the file's path", limit=LINE_MAX), "why": _words(f, "why", "why", need=False, limit=2000)}
           for f in raw]
    if need and not out:
        raise Refused(400, "Name the files (files).")
    return out


def _one_of(body: dict[str, Any], key: str, known: Iterable[str], *, need: bool = True) -> str:
    v = body.get(key) or ""
    if not v and not need:
        return ""
    if v not in tuple(known):
        raise Refused(400, f"{key} must be one of: {', '.join(known)}.")
    return v


def read_plan(body: dict[str, Any]) -> dict[str, Any]:
    cost = body.get("cost")
    if isinstance(cost, bool) or not isinstance(cost, (int, float)) or not 0 <= cost <= 10_000:
        raise Refused(400, "Say what the repair should cost, in dollars (plan.cost).")
    return {"first": _lines(body, "first"), "cause": _words(body, "cause", "the cause"), "files": _files(body, need=True),
            "notice": _words(body, "notice", "what members will notice"), "test": _words(body, "test", "the test"),
            "risks": _words(body, "risks", "the risks"), "cost": round(float(cost), 2)}


def read_findings(body: dict[str, Any]) -> tuple[str, dict[str, Any], Optional[dict[str, Any]]]:
    """What a verification found: its result, the findings and the plan."""
    result = _one_of(body, "result", RESULTS)
    found = {
        "did": _words(body, "did", "what you did"), "saw": _words(body, "saw", "what you saw"),
        "testedVersion": _words(body, "testedVersion", "the version tested", need=False, limit=40),
        "confidence": _one_of(body, "confidence", CONFIDENCE),
        "confidenceWhy": _words(body, "confidenceWhy", "why", need=False, limit=2000),
        "notVerified": _words(body, "notVerified", "what you could not verify", need=False),
        "testRecords": _lines(body, "testRecords"),
        "duplicateOf": _words(body, "duplicateOf", "the reference of the report it repeats", need=result == "duplicate", limit=16).upper(),
        "fixedIn": _words(body, "fixedIn", "the version that fixed it", need=result == "already_fixed", limit=40),
        "missing": _words(body, "missing", "what is missing from the cleaned report", need=result == "needs_full"),
        "suggestedStatus": _one_of(body, "suggestedStatus", SUGGESTED, need=False),
        "question": _words(body, "question", "the question", need=False, limit=COMMENT_MAX),
        "noPlanWhy": "",
    }
    plan = body.get("plan")
    if plan is not None and (result != "reproduced" or not isinstance(plan, dict)):
        raise Refused(400, "Only a defect that was reproduced has a plan.")
    if result == "reproduced" and plan is None:
        found["noPlanWhy"] = _words(body, "noPlanWhy", "why there is no plan")
    return result, found, read_plan(plan) if plan is not None else None


async def findings(store: Any, people: Any, report_store: Any, run_id: str, body: dict[str, Any],
                   now: Optional[datetime] = None) -> dict[str, Any]:
    when = now or _now()
    run, attempt = await _spend(store, run_id, body, when)
    result, found, plan = read_findings(body)
    if result == "needs_full" and run["full_report"]:
        raise Refused(400, "This verification was given the full report. Say what you found with it.")
    made: dict[str, Any] = {}

    async def write(u: Any, run: dict[str, Any]) -> None:
        # What was not decided yet is no longer the newest word on this report.
        plans = await u.rows("plan", report_id=run["report_id"])
        for name, rows in (("plan", plans), ("repair", await u.rows("repair", report_id=run["report_id"]))):
            for row in rows:
                if row["state"] == "waiting":
                    await u.change(name, row["id"], {"state": "replaced"})
        await u.change("run", run["id"], {"state": "done", "result": result, "findings": found, "ended_at": when})
        if plan:
            made.update(await u.add("plan", {"report_id": run["report_id"], "run_id": run["id"], "state": "waiting",
                                             "version": plans[-1]["version"] + 1 if plans else 1, "plan": plan, "made_at": when}))

    if not await _finish(store, run_id, body.get("lease"), "verify", when, write):
        return {"recorded": "already"}
    ref = await _reference(report_store, run)
    await record(people, None, "Report findings", ref, f"Verified report {ref}: {RESULTS[result]}"
                 + (f", with version {made['version']} of a plan" if made else "") + f". It cost {dollars(attempt['cost'])}")
    return {"recorded": "new", "planVersion": made.get("version")}


def read_repair(body: dict[str, Any]) -> dict[str, Any]:
    test = body.get("test") if isinstance(body.get("test"), dict) else {}
    suite = body.get("suite") if isinstance(body.get("suite"), dict) else {}
    counts = {}
    for k in ("passed", "failed", "skipped"):
        v = suite.get(k)
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise Refused(400, f"Give the full test suite's counts (suite.{k}).")
        counts[k] = v
    return {"changed": _words(body, "changed", "what changed"), "files": _files(body, need=True),
            "commits": _lines(body, "commits"), "notice": _words(body, "notice", "what members will notice"),
            "test": {"name": _words(test, "name", "the test's name", limit=LINE_MAX),
                     "before": _words(test, "before", "how the test failed before the repair"),
                     "after": _words(test, "after", "how it passes now")},
            "suite": counts, "reproduction": _words(body, "reproduction", "what the same steps show now"),
            "notVerified": _words(body, "notVerified", "what you could not verify", need=False),
            "confidence": _one_of(body, "confidence", CONFIDENCE),
            "confidenceWhy": _words(body, "confidenceWhy", "why", need=False, limit=2000),
            "testRecords": _lines(body, "testRecords")}


def _pictures(body: dict[str, Any]) -> list[dict[str, Any]]:
    raw = body.get("pictures") or []
    if not isinstance(raw, list) or len(raw) > PICTURES_MAX or not all(isinstance(p, dict) for p in raw):
        raise Refused(400, f"pictures must be a list of at most {PICTURES_MAX}.")
    out = []
    for i, p in enumerate(raw):
        shot, why = reports.read_screenshot(p.get("data"))
        if not shot:
            raise Refused(400, f"Picture {i + 1}: " + (why or "it is empty."))
        out.append({"position": i, "moment": _one_of(p, "moment", ("before", "after")), "content_type": shot[0], "data": shot[1],
                    "label": _words(p, "label", "what the picture shows", limit=LINE_MAX)})
    return out


async def repaired(store: Any, people: Any, report_store: Any, run_id: str, body: dict[str, Any],
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """A finished repair: one branch, one commit, and everything a Developer
    decides on. It is compared with the original report first
    (``compare.py``): one that repeats any of it is never offered, and neither
    its change nor its words are kept."""
    when = now or _now()
    run, attempt = await _spend(store, run_id, body, when)
    repair, pictures = read_repair(body), _pictures(body)
    commit, patch = str(body.get("commit") or ""), body.get("patch")
    branch = _words(body, "branch", "the branch", limit=200)
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise Refused(400, "commit must be the commit's 40 characters.")
    if not isinstance(patch, str) or not patch.strip() or len(patch) > PATCH_MAX or "\x00" in patch:
        raise Refused(400, f"patch must be the whole change as text, at most {PATCH_MAX:,} characters.")
    if re.search(r"^(?:GIT binary patch|Binary files .* differ)$", patch, re.M):
        raise Refused(400, "A change to a file that is not text cannot be compared with the report.")
    report = await report_store.get(run["report_id"])
    repeats = compare.found(report or {}, await report_store.events(run["report_id"]), patch, repair["commits"], branch)
    if repeats and attempt["ended_at"] is None:
        return await _repeats(store, people, report or {}, run, body.get("lease"), repeats, when)
    made: dict[str, Any] = {}

    async def write(u: Any, run: dict[str, Any]) -> None:
        repairs = await u.rows("repair", report_id=run["report_id"])
        if [r for r in repairs if r["commit_id"] == commit]:
            raise Refused(409, "That commit was offered before. A repair that was returned needs a new commit.")
        plan = next(p for p in await u.rows("plan", report_id=run["report_id"]) if p["id"] == run["plan_id"])
        planned = {f["path"] for f in plan["plan"]["files"]}
        kept = {**repair, "outside": [f["path"] for f in repair["files"] if f["path"] not in planned]}
        await u.change("run", run["id"], {"state": "done", "ended_at": when})
        made.update(await u.add("repair", {
            "report_id": run["report_id"], "run_id": run["id"], "plan_id": run["plan_id"], "state": "waiting",
            "version": repairs[-1]["version"] + 1 if repairs else 1, "branch": branch, "commit_id": commit,
            "repair": kept, "patch": patch, "made_at": when}))
        for p in pictures:
            await u.add("picture", {"repair_id": made["id"], **p})

    if not await _finish(store, run_id, body.get("lease"), "repair", when, write):
        return {"recorded": "already"}
    ref = await _reference(report_store, run)
    await record(people, None, "Finish a repair", ref, f"Finished a repair of report {ref} at commit {commit}. It cost "
                                                        f"{dollars(attempt['cost'])}")
    return {"recorded": "new", "repairVersion": made["version"]}


async def _repeats(store: Any, people: Any, report: dict[str, Any], run: dict[str, Any], lease: Any, repeats: list[str],
                   when: datetime) -> dict[str, Any]:
    """Stops a repair that would publish something of the report."""
    why = "The repair repeats something of the report, and the repository is public: " + "; ".join(repeats) + "."
    async with store.unit() as u:
        run, attempt = await _held(u, run["id"], lease)
        if attempt["ended_at"] is not None or run["state"] != "running":
            raise Refused(409, ENDED)
        if run["kind"] != "repair":
            raise Refused(400, "This run is a verification.")
        await u.change("attempt", attempt["id"], {"ended_at": when, "ended_how": "stopped"})
        await _stop(u, run, when, why)
    ref = report.get("reference") or ""
    await record(people, None, "Stop a run", ref, f"Stopped the repair of report {ref}: it repeated something of the report",
                 actor=CENTRAL)
    return {"recorded": "stopped", "why": why}


async def approved(store: Any, report_rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The repairs approved for release, for the coordinator: the one commit of
    each and who approved it, and nothing of the report but its reference. One
    leaves the list when its report is closed or a newer plan or repair stands."""
    out = []
    for report in report_rows:
        if not investigated(report) or (report.get("status") or "new") not in APPROVABLE:
            continue
        w = await work_of(store, report)
        if w.repair and w.repair["state"] == "approved" and not w.live and _stage(w) == "release":
            r = w.repair
            out.append({"reference": report["reference"], "branch": r["branch"], "commit": r["commit_id"], "repairVersion": r["version"],
                        "planVersion": w.plan["version"], "files": [f["path"] for f in r["repair"]["files"]],
                        "outsideThePlan": r["repair"]["outside"], "notice": r["repair"]["notice"],
                        "approvedBy": r["decided_by_name"], "approvedAt": r["decided_at"]})
    return out


async def stopped(store: Any, people: Any, report_store: Any, run_id: str, body: dict[str, Any],
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """The program ends a run without a result, such as at its ceiling.
    ``soFar`` is what it has; a stopped repair's plan waits for a Developer again."""
    when = now or _now()
    run, attempt = await _spend(store, run_id, body, when)
    why, so_far = _words(body, "why", "why the run stopped", limit=2000), _words(body, "soFar", "", need=False)
    records = _lines(body, "testRecords")
    async with store.unit() as u:
        run, attempt = await _held(u, run_id, body.get("lease"))
        if attempt["ended_how"] == "stopped":
            return {"recorded": "already"}
        if attempt["ended_at"] is not None or run["state"] != "running":
            raise Refused(409, ENDED)
        await u.change("attempt", attempt["id"], {"ended_at": when, "ended_how": "stopped"})
        await _stop(u, run, when, why)
        await u.change("run", run["id"], {"findings": {"soFar": so_far, "testRecords": records}})
    ref = await _reference(report_store, run)
    await record(people, None, "Stop a run", ref, f"Stopped the work on report {ref} without a result. It cost "
                                                   f"{dollars(attempt['cost'])}")
    return {"recorded": "new"}


async def _reference(report_store: Any, run: dict[str, Any]) -> str:
    return ((await report_store.get(run["report_id"])) or {}).get("reference") or ""


async def _working(store: Any, run_id: str, lease: Any, now: datetime) -> dict[str, Any]:
    run, attempt = await _held(store, run_id, lease)
    if attempt["ended_at"] is not None or attempt["lease_until"] <= now:
        raise Refused(409, ENDED)
    return run


async def others(store: Any, report_store: Any, run_id: str, lease: Any, now: Optional[datetime] = None) -> list[dict[str, Any]]:
    """The other problems, newest first, to look for a duplicate in: always
    cleaned, also in a run that was given one full report."""
    run = await _working(store, run_id, lease, now or _now())
    rows = [r for r in await report_store.list() if r["kind"] == "problem" and r["id"] != run["report_id"]]
    return [cleaning.other(r) for r in rows[:300]]


async def screenshot(store: Any, report_store: Any, run_id: str, lease: Any, now: Optional[datetime] = None) -> tuple[str, bytes]:
    """The screenshot, only for a run the full report was released for."""
    run = await _working(store, run_id, lease, now or _now())
    if not run["full_report"]:
        raise Refused(403, "The full report was not released for this run, so its screenshot is withheld.")
    shot = await report_store.screenshot(run["report_id"])
    if not shot:
        raise Refused(404, "This report has no screenshot.")
    return shot


# --- what the support team and the committee see ------------------------------------------------------------------------------


def badge(w: Work) -> dict[str, str]:
    """One report's state in the list of reports."""
    key, words, group = stage(w)
    return {"stage": key, "words": words, "group": group}


async def badges(store: Any, rows: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    runs, plans, repairs = [_by_report(await store.rows(n)) for n in ("run", "plan", "repair")]
    return {r["id"]: badge(Work(r, runs.get(r["id"], []), plans.get(r["id"], []), repairs.get(r["id"], []))) for r in rows}


def _by_report(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        out.setdefault(r["report_id"], []).append(r)
    return out


async def overview(store: Any, rows: list[dict[str, Any]], settings: Any, who: dict[str, Any],
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """The Reports screen's own part: the month's spending, what waits for a
    Developer, and when the program was last heard from."""
    when = now or _now()
    m, key = await money(store, settings, when), await store.key() or {}
    queue = await _queue(store, {r["id"]: r for r in rows}, settings)
    blocked = _blocked(queue, m, settings)
    states = await badges(store, rows)
    # Never heard from: the silence began when the oldest waiting run was asked for.
    since = key.get("last_heard_at") or min((r["asked_at"] for r in queue), default=when)
    return {
        "month": m.month, "budget": m.budget, "spent": m.spent, "aside": m.aside, "left": m.left,
        "warning": m.budget > 0 and m.spent >= WARN_AT * m.budget, "blocked": len(blocked),
        "oneMore": m.one_more["given_by_name"] if m.one_more else "",
        "oneMoreWhyNot": _why_not(lambda: _may_allow(who, m, bool(blocked))),
        "queued": len(queue), "repairsOn": repairs_on(settings),
        "program": {"keyIssued": bool(key), "lastHeardAt": key.get("last_heard_at"), "version": key.get("program_version") or "",
                    "silent": bool(queue) and when - since >= SILENT_AFTER},
        "isDeveloper": is_developer(who),
        "waiting": [{"id": r["id"], "reference": r["reference"], "title": r["title"], "words": states[r["id"]]["words"]}
                    for r in rows if states[r["id"]]["group"] == "developer"],
    }


def _plan_view(p: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    return p and {"version": p["version"], "state": p["state"], "madeAt": p["made_at"], "decidedAt": p["decided_at"],
                  "decidedBy": p["decided_by_name"] or "", "comment": p["comment"] or "", **p["plan"]}


async def view(store: Any, report: dict[str, Any], who: dict[str, Any], settings: Any, now: Optional[datetime] = None) -> dict[str, Any]:
    """One report's findings, plan and repair, for a person who sees every
    report (the router checks that first)."""
    when = now or _now()
    w = await work_of(store, report)
    key, words, group = stage(w)
    m = await money(store, settings, when)
    done = [r for r in w.runs if r["kind"] == "verify" and r["state"] == "done"]
    attempts = {r["id"]: await store.rows("attempt", run_id=r["id"]) for r in w.runs}
    live, repair = w.live, w.repair

    def run_view(r: dict[str, Any]) -> dict[str, Any]:
        mine = attempts[r["id"]]
        return {"id": r["id"], "kind": r["kind"], "state": r["state"], "how": r["how"], "askedAt": r["asked_at"],
                "askedBy": r["asked_by_name"] or "", "full": r["full_report"], "comment": r["comment"] or "",
                "result": r["result"] or "", "resultWords": RESULTS.get(r["result"] or "", ""), "stoppedWhy": r["stopped_why"] or "",
                "findings": r["findings"] or {}, "endedAt": r["ended_at"], "attempts": len(mine),
                "startedAt": mine[-1]["started_at"] if mine else None,
                "silent": r["state"] == "running" and mine[-1]["lease_until"] <= when,
                "cost": round(sum(a["cost"] or 0.0 for a in mine), 2),
                # A cost never told counts in full, and the page says so.
                "costKnown": all(a["cost"] is not None for a in mine if a["ended_at"])}

    return {
        "stage": key, "words": words, "group": group,
        "waitsForMoney": bool(live and live["state"] == "waiting" and not m.one_more
                              and not m.sets_aside(live["kind"], _ceiling(settings, live["kind"]))),
        "repairsOn": repairs_on(settings), "repairCeiling": _ceiling(settings, "repair"),
        "runs": [run_view(r) for r in reversed(w.runs)], "found": run_view(done[-1]) if done else None,
        "plan": _plan_view(w.plan), "olderPlans": [_plan_view(p) for p in reversed(w.plans[:-1])],
        "repair": repair and {
            "id": repair["id"], "version": repair["version"], "state": repair["state"], "branch": repair["branch"],
            "commit": repair["commit_id"], "madeAt": repair["made_at"], "decidedAt": repair["decided_at"],
            "decidedBy": repair["decided_by_name"] or "", "comment": repair["comment"] or "", **repair["repair"],
            "pictures": [{"id": p["id"], "moment": p["moment"], "label": p["label"]}
                         for p in await store.rows("picture", repair_id=repair["id"])]},
        "olderRepairs": [{"version": r["version"], "state": r["state"], "commit": r["commit_id"], "madeAt": r["made_at"],
                          "decidedBy": r["decided_by_name"] or "", "comment": r["comment"] or "", "changed": r["repair"]["changed"]}
                         for r in reversed(w.repairs) if not repair or r["id"] != repair["id"]],
        # Why each button cannot act now; empty when it can (UI-8).
        "whyNot": {"verify": _why_not(lambda: may_verify(w, who)), "full": _why_not(lambda: may_release_full(w, who)),
                   "plan": _why_not(lambda: may_decide_plan(w, who)), "repair": _why_not(lambda: may_decide_repair(w, who)),
                   "approve": _why_not(lambda: may_approve(w))},
    }


def checked_id(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise Refused(404, reports.NOT_FOUND)
