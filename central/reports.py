"""Reports at the central system (prds/central-services-plan.md CS10, CS11,
CS20; phase 3).

A chapter's worker delivers each report once it is saved at the chapter
(``reporting/delivery.py``). :func:`receive` checks it, stores it once (the
chapter's own id for it, ``reportId``, makes a second delivery of the same
report a no-op that answers as the first did) and answers with the report's
reference.

**Who sees a report (CS11).** Its full details (the title, the answers, the
automatic context, the screenshot and the reporter) are shown only to the
reporter, the support team and the committee. :func:`can_see` is the one
rule, and every answer that shows a report goes through it: the Reports tab's
list, a report's pop-up and its screenshot. An administrator holds no right to
reports by that role alone: the administrator who is also on the support team
or the committee sees them (stop 3 has Doug grant himself the support team
role for that reason). A report someone may not see answers 404 in the same
words as one that does not exist.
"""

from __future__ import annotations

import base64
import binascii
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from . import contract
from .triage import STATUS_WORDS
from .service import Refused

KINDS = ("problem", "idea")
KIND_WORDS = {"problem": "Problem", "idea": "Idea"}
#: The reporter's answer to "How urgent is it?" (CS10). The support team sets
#: the real priority at triage (CS16, phase 4).
URGENCY_WORDS = {"stops": "It stops my work", "slows": "It slows me down", "can_wait": "It can wait"}
#: The roles that see every report in full (CS11).
STAFF_ROLES = ("support", "committee")

TITLE_MAX = 200
ANSWER_MAX = 4000
#: The browser's recent failures attached to a report (plan, detail 7).
MAX_FAILURES = 10
#: The tab's recent requests, failed or not (Doug, 12-12-26: "the more
#: information the better"): path, method, answer code and time only.
MAX_REQUESTS = 20
#: The values on the page when the report was made, passwords never.
MAX_FIELDS = 60
#: The largest screenshot kept, decoded (plan, detail 7). The page scales its
#: picture down to fit; a larger one is dropped and the report kept.
SCREENSHOT_MAX_BYTES = 1_500_000
#: The largest report request the central system reads: the screenshot,
#: base64-encoded, plus the words.
MAX_REPORT_BODY_BYTES = 2_400_000

_DATA_URL = re.compile(r"^data:(image/(?:png|jpeg));base64,([A-Za-z0-9+/=\s]+)$")
_MAGIC = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}
_CONTEXT_TEXT = {"app": 120, "page": 500, "recordId": 64, "version": 32, "releaseTag": 64,
                 "browser": 300, "chapterName": 120, "screenshotNote": 200}
_FAILURE_TEXT = {"kind": 20, "method": 7, "page": 300, "url": 300, "message": 300, "at": 40,
                 "id": 16}

#: More in a report (OPEN-ITEMS #121; CS10 widened 12-13-26, Doug's option B):
#: what the member did, the console, which form, and what the last requests
#: sent and got back. Sent only where the chapter's REPORT_DETAIL switch is on.
MAX_ACTIONS = 30
MAX_CONSOLE = 20
MAX_BODIES = 10
#: Each side of a request as the page kept it (8,000 characters), with room
#: for the page's own note that it cut the text.
BODY_TEXT_MAX = 8200
_SECRET_VALUE = re.compile(
    r'("[^"]*(?:pass(?:word|wd)?|token|secret|api_?key|apikey|authorization|cookie|signature)[^"]*"\s*:\s*)'
    r'"(?:[^"\\]|\\.)*(?:"|$)', re.IGNORECASE)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _line(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())[:limit]


def _text(value: Any, limit: int) -> str:
    """Multi-line text: line breaks kept, other control characters dropped."""
    s = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    s = "".join(ch for ch in s if ch == "\n" or ch == "\t" or ch.isprintable())
    return s.strip()[:limit]


def _int(value: Any) -> Optional[int]:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def clean_failures(raw: Any, limit: int = MAX_FAILURES) -> list[dict[str, Any]]:
    """The browser's recent failures (or requests), newest last: known fields
    only, each cut short, at most ``limit``."""
    if not isinstance(raw, list):
        return []
    out = []
    for f in raw[-limit:]:
        if not isinstance(f, dict):
            continue
        item: dict[str, Any] = {k: _line(f.get(k), n) for k, n in _FAILURE_TEXT.items() if f.get(k)}
        for k in ("status", "ms"):
            n = _int(f.get(k))
            if n is not None:
                item[k] = n
        if item:
            out.append(item)
    return out


#: A field called "key", or whose name ends in "key", with a text value.
_KEY_VALUE = re.compile(r'("[^"]*key"\s*:\s*)"((?:[^"\\]|\\.)*)("|$)', re.IGNORECASE)
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:[_.\-][A-Za-z0-9]+)*$")


def looks_like_name(value: str) -> bool:
    """Whether a value under a field called "key" is plainly a name, such as
    ESPO_BASE_URL, grid.setup.settings or event_hosting: short words of
    letters joined by _ . or -. A real key is long, or mixes in digits and
    symbols. The same rule as ``looksLikeName`` in frontend/shared/busy.js
    (12-13-26, #121: a setting's name read "key":"(hidden)" in a report)."""
    if not value or len(value) > 64 or not _NAME.match(value):
        return False
    return all(len(w) <= 15 and sum(ch.isdigit() for ch in w) <= 2
               for w in re.split(r"[_.\-]", value))


def _mask_key(m: "re.Match[str]") -> str:
    # Shown only when the value is whole (its closing quote is there) and is
    # plainly a name; anything else stays hidden.
    if m.group(3) and looks_like_name(m.group(2)):
        return m.group(0)
    return m.group(1) + '"(hidden)"'


def mask_secrets(text: str) -> str:
    """A second guard behind the page's own: any JSON value whose key names a
    password, token, secret or key is replaced, even in text cut short. A
    field called "key" is replaced unless its value is plainly a name."""
    text = _SECRET_VALUE.sub(lambda m: m.group(1) + '"(hidden)"', text)
    return _KEY_VALUE.sub(_mask_key, text)


#: A secret sent under an ordinary field name, by where it was sent: a
#: setting's new value, a setup wizard's answer, a new password typed twice.
#: The same list as SECRET_BY_PATH in frontend/shared/busy.js.
_SECRET_BY_PATH = (
    (re.compile(r"^/setup/api/"), re.compile(
        r'("(?:value|answer)"\s*:\s*)"(?:[^"\\]|\\.)*(?:"|$)', re.IGNORECASE)),
    (re.compile(r"^/api/passwords/"), re.compile(
        r'("confirm"\s*:\s*)"(?:[^"\\]|\\.)*(?:"|$)', re.IGNORECASE)),
)


def mask_sent(url: str, text: str) -> str:
    """``mask_secrets`` for the side a request SENT, which also hides the
    fields that hold a secret at that address."""
    for where, field in _SECRET_BY_PATH:
        if where.match(url or ""):
            text = field.sub(lambda m: m.group(1) + '"(hidden)"', text)
    return mask_secrets(text)


def clean_actions(raw: Any) -> list[dict[str, Any]]:
    """What the member did in the tab, oldest first."""
    if not isinstance(raw, list):
        return []
    out = []
    for a in raw[-MAX_ACTIONS:]:
        if isinstance(a, dict) and _line(a.get("what"), 60):
            out.append({k: _line(a.get(k), n) for k, n in
                        (("what", 60), ("detail", 120), ("page", 300), ("at", 40)) if a.get(k)})
    return out


def clean_console(raw: Any) -> list[dict[str, Any]]:
    """The browser's console errors and warnings, oldest first."""
    if not isinstance(raw, list):
        return []
    out = []
    for c in raw[-MAX_CONSOLE:]:
        if isinstance(c, dict) and _line(c.get("message"), 300):
            level = _line(c.get("level"), 8).lower()
            out.append({"level": level if level in ("error", "warn") else "error",
                        **{k: _line(c.get(k), n) for k, n in (("message", 300), ("page", 300), ("at", 40))
                           if c.get(k)}})
    return out


def clean_bodies(raw: Any) -> list[dict[str, Any]]:
    """What the last requests sent and got back, secrets masked again."""
    if not isinstance(raw, list):
        return []
    out = []
    for b in raw[-MAX_BODIES:]:
        if not isinstance(b, dict) or not _line(b.get("url"), 300):
            continue
        item: dict[str, Any] = {k: _line(b.get(k), n) for k, n in
                                (("id", 16), ("method", 7), ("url", 300), ("at", 40)) if b.get(k)}
        for k in ("status", "ms"):
            n = _int(b.get(k))
            if n is not None:
                item[k] = n
        if b.get("sent"):
            item["sent"] = mask_sent(item["url"], _text(b.get("sent"), BODY_TEXT_MAX))
        if b.get("received"):
            item["received"] = mask_secrets(_text(b.get("received"), BODY_TEXT_MAX))
        out.append(item)
    return out


def clean_form(raw: Any) -> dict[str, Any]:
    """Which form: its name, the fields changed, the field last used and the
    messages showing on the page."""
    raw = raw if isinstance(raw, dict) else {}
    out: dict[str, Any] = {k: _line(raw.get(k), n) for k, n in (("name", 200), ("field", 120)) if raw.get(k)}
    for k, most, n in (("changed", 30, 120), ("messages", 10, 300)):
        if isinstance(raw.get(k), list):
            got = [_line(x, n) for x in raw[k][:most] if _line(x, n)]
            if got:
                out[k] = got
    return out


_STATE_TEXT = {"tab": 200, "dialog": 200, "selected": 200, "sort": 200, "textSize": 20,
               "window": 20, "scroll": 30}


def clean_state(raw: Any) -> dict[str, Any]:
    """What was on the screen: the open tab and pop-up, the selected row, the
    sort, the searches, the text size, the window, and the values on the page."""
    raw = raw if isinstance(raw, dict) else {}
    out: dict[str, Any] = {k: _line(raw.get(k), n) for k, n in _STATE_TEXT.items() if raw.get(k)}
    if isinstance(raw.get("searches"), list):
        out["searches"] = [_line(x, 200) for x in raw["searches"][:10] if _line(x, 200)]
    fields = []
    raw_fields = raw.get("fields") if isinstance(raw.get("fields"), list) else []
    for f in raw_fields:
        if isinstance(f, dict) and _line(f.get("value"), 500):
            fields.append({"label": _line(f.get("label"), 120), "value": _text(f.get("value"), 500)})
        if len(fields) >= MAX_FIELDS:
            break
    if fields:
        out["fields"] = fields
    return out


def clean_access(raw: Any) -> dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    teams = raw.get("teams") if isinstance(raw.get("teams"), list) else []
    return {"teams": [_line(t, 120) for t in teams[:40] if _line(t, 120)],
            "isAdmin": bool(raw.get("isAdmin")), "training": bool(raw.get("training"))}


def clean_context(raw: Any) -> dict[str, Any]:
    """The automatic context (CS10): known fields only. A field this central
    system does not know is ignored (central/CLAUDE.md, rule 4)."""
    raw = raw if isinstance(raw, dict) else {}
    out: dict[str, Any] = {k: _line(raw.get(k), n) for k, n in _CONTEXT_TEXT.items() if raw.get(k)}
    out["failures"] = clean_failures(raw.get("failures"))
    out["requests"] = clean_failures(raw.get("requests"), MAX_REQUESTS)
    out["state"] = clean_state(raw.get("state"))
    out["access"] = clean_access(raw.get("access"))
    out["actions"] = clean_actions(raw.get("actions"))
    out["console"] = clean_console(raw.get("console"))
    out["bodies"] = clean_bodies(raw.get("bodies"))
    out["form"] = clean_form(raw.get("form"))
    age = _int(raw.get("pageAgeMs"))
    if age is not None and age >= 0:
        out["pageAgeMs"] = age
    if raw.get("bodiesNote"):
        out["bodiesNote"] = _line(raw.get("bodiesNote"), 200)
    return out


def read_screenshot(value: Any) -> tuple[Optional[tuple[str, bytes]], str]:
    """The screenshot as (content type, bytes), or None with the reason in
    words. A screenshot that cannot be read never loses the report."""
    if not value:
        return None, ""
    m = _DATA_URL.match(str(value).strip())
    if not m:
        return None, "The screenshot was not a PNG or JPEG picture, so it was not kept."
    try:
        data = base64.b64decode("".join(m.group(2).split()), validate=True)
    except (binascii.Error, ValueError):
        return None, "The screenshot could not be read, so it was not kept."
    if not data.startswith(_MAGIC[m.group(1)]):
        return None, "The screenshot was not a PNG or JPEG picture, so it was not kept."
    if len(data) > SCREENSHOT_MAX_BYTES:
        return None, (f"The screenshot was larger than {SCREENSHOT_MAX_BYTES / 1_000_000:g} MB, "
                      "so it was not kept.")
    return (m.group(1), data), ""


async def receive(store: Any, chapter: dict[str, Any], body: dict,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """Store one report from an authenticated chapter, once. Raises
    :class:`Refused` (400) for a report missing what the contract requires."""
    when = now or _now()
    report_id = _line(body.get("reportId"), 64)
    if not report_id:
        raise Refused(400, "The report carries no report id.")
    kind = _line(body.get("kind"), 16).lower()
    if kind not in KINDS:
        raise Refused(400, "A report is a problem or an idea; this one is neither.")
    title = _line(body.get("title"), TITLE_MAX)
    if not title:
        raise Refused(400, "The report has no title.")
    reporter = body.get("reporter") if isinstance(body.get("reporter"), dict) else {}
    user_id = _line(reporter.get("userId"), 64)
    if not user_id:
        raise Refused(400, "The report names no reporter: it carries no user id.")
    shot, note = read_screenshot(body.get("screenshot"))
    context = clean_context(body.get("context"))
    if note:
        context["screenshotNote"] = note
    filed = None
    try:
        if body.get("filedAt"):
            filed = datetime.fromisoformat(str(body["filedAt"]).replace("Z", "+00:00"))
            if filed.tzinfo is None:
                filed = filed.replace(tzinfo=timezone.utc)
    except ValueError:
        filed = None
    new_id = str(uuid.uuid4())
    urgency = _line(body.get("urgency"), 32)
    row, added = await store.add({
        "id": new_id, "chapter_id": chapter["id"], "chapter_report_id": report_id,
        "reference": new_id[:8].upper(), "kind": kind, "title": title,
        "trying": _text(body.get("trying"), ANSWER_MAX),
        "happened": _text(body.get("happened"), ANSWER_MAX),
        "expected": _text(body.get("expected"), ANSWER_MAX),
        "urgency": urgency if urgency in URGENCY_WORDS else "",
        "context": context, "reporter_user_id": user_id,
        "reporter_user_name": _line(reporter.get("userName"), 255),
        "reporter_name": _line(reporter.get("name"), 255),
        "reporter_email": _line(reporter.get("email"), 255).lower(),
        "status": "new", "filed_at": filed, "received_at": when,
    }, shot)
    return {"apiVersion": contract.API_VERSION, "majors": list(contract.MAJORS),
            "reportId": row["chapter_report_id"], "reference": row["reference"],
            "receivedAt": row["received_at"].isoformat(), "stored": "new" if added else "already"}


# --- who sees a report (CS11) ------------------------------------------------------------

NOT_FOUND = "This report does not exist or you do not have access to it."


def sees_all(who: dict[str, Any]) -> bool:
    """The support team and the committee see every report in full."""
    return any(r in STAFF_ROLES for r in who.get("roles") or [])


def can_see(who: dict[str, Any], report: dict[str, Any]) -> bool:
    """The one rule (CS11): the support team, the committee, and the reporter."""
    if sees_all(who):
        return True
    return bool(who.get("chapterId") and who.get("userId")
                and report.get("chapter_id") == who["chapterId"]
                and report.get("reporter_user_id") == who["userId"])


def public_report(report: dict[str, Any], chapter_names: dict[str, str]) -> dict[str, Any]:
    """A report's full details, for someone :func:`can_see` allows."""
    ctx = report.get("context") or {}
    return {
        "id": report["id"], "reference": report["reference"], "kind": report["kind"],
        "kindWords": KIND_WORDS.get(report["kind"], report["kind"]),
        "title": report["title"], "trying": report.get("trying") or "",
        "happened": report.get("happened") or "", "expected": report.get("expected") or "",
        "urgency": report.get("urgency") or "",
        "urgencyWords": URGENCY_WORDS.get(report.get("urgency") or "", ""),
        "status": report.get("status") or "new",
        "statusWords": STATUS_WORDS.get(report.get("status") or "new", report.get("status") or ""),
        "chapterId": report["chapter_id"],
        "chapterName": chapter_names.get(report["chapter_id"], "") or ctx.get("chapterName", ""),
        "reporter": {"userId": report["reporter_user_id"],
                     "userName": report.get("reporter_user_name") or "",
                     "name": report.get("reporter_name") or "",
                     "email": report.get("reporter_email") or ""},
        "context": {"app": ctx.get("app", ""), "page": ctx.get("page", ""),
                    "recordId": ctx.get("recordId", ""), "version": ctx.get("version", ""),
                    "releaseTag": ctx.get("releaseTag", ""), "browser": ctx.get("browser", ""),
                    "screenshotNote": ctx.get("screenshotNote", "")},
        "failures": ctx.get("failures") or [],
        "requests": ctx.get("requests") or [],
        "state": ctx.get("state") or {},
        "access": ctx.get("access") or {"teams": [], "isAdmin": False, "training": False},
        "actions": ctx.get("actions") or [],
        "console": ctx.get("console") or [],
        "bodies": ctx.get("bodies") or [],
        "form": ctx.get("form") or {},
        "pageAgeMs": ctx.get("pageAgeMs"),
        "bodiesNote": ctx.get("bodiesNote", ""),
        "hasScreenshot": bool(report.get("has_screenshot")),
        "filedAt": report.get("filed_at"), "receivedAt": report.get("received_at"),
    }
