"""The course editor's model of a course (prds/145-course-editor-plan.md CE3,
CE4, CE5, CE8, D1, D4 to D8; task 5).

A course is stored as the two texts a chapter serves, ``course.yaml`` and
the Markdown ``courses/render.py`` reads (CE2). The editor shows it as a
form (CE3): the details at the top, then the body as cards. This module turns
the two texts into that form, :func:`to_model`, and the form back into the
two texts, :func:`to_texts`. It decides nothing about who may do what; that
is ``workflow.py``.

- **The numbers follow the cards (CE3).** Sections are numbered 1, 2, … in
  order and steps N.1, N.2, …; a move renumbers them.
- **Each step and checkpoint keeps its key (D1).** A course copied in from
  the repository takes its numbers as its keys, so progress already saved
  still matches. A new card is given a key here, never reused. The key is
  written in the Markdown, as ``{#key}``, only where it differs from the
  number.
- **The checks at save (D7)**, :func:`checks`: each a message beside the box
  it concerns. ``blocks`` says whether it stops *Publish* and *Ask for
  approval*; a draft is saved whatever they say.
- **The preview (D6)**, :func:`preview_html`: the course as a member sees
  it, drawn by the reader every chapter uses, with the tokens shown as words.
- **The revision is never typed (D4).** :func:`next_revision` gives the
  number, :func:`stamp` writes it on the ``Last Updated`` line with its
  change log row.
"""

from __future__ import annotations

import difflib
import html
import re
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

import yaml

from courses import render

#: The five lines of a step (CE3), in the order they are written, with the
#: label each carries in the Markdown.
FIELDS = (("where", "Where"), ("action", "Action"), ("see", "You should see"),
          ("ifnot", "If not"), ("why", "What it does"))
LABEL_KEY = {label: key for key, label in FIELDS}
#: Tokens the reader fills in (``courses/render.py``, ``core/branding``).
TOKEN_NAMES = ("training_url", "app_url", "training_crm_url", "org", "abbr")
TOKEN_RE = re.compile(r"\{\{([^{}]*)\}\}")
#: The training sign-ins the courses use (training/CLAUDE.md § Tokens); the
#: editor offers them with any other a course on the central system uses (D5).
STANDARD_ROLES = ("Client Administration", "Mentor", "Mentor Administration",
                  "Ambassador program team", "Analytics author")
#: The onboarding choice (TR10): blank, or the mentor onboarding course.
ONBOARDING = ("", "mentor")
#: The course pages' times are the chapters' local time (as courses/onboarding.py).
TZ = ZoneInfo("America/New_York")
#: Limits that keep one save a sensible size.
MAX_MARKDOWN = 400_000
MAX_FIELD = 2_000
SECTION_NUM_RE = re.compile(r"^(\d+)\.\s+(.*)$")
FIELD_RE = re.compile(r"^\*\*([^*]+?):\*\*\s*(.*)$")
CHANGE_HEADER = "| Rev | Date (MM-DD-YY HH:MM) | Author | Change |\n|---|---|---|---|"
REPO = Path(__file__).resolve().parents[2]
COURSE_CSS = REPO / "courses" / "frontend" / "assets" / "styles.css"


# --- reading the texts into the form ---------------------------------------------------------


def _join(blocks: list[tuple[str, str]]) -> str:
    """Blocks as ``render.blocks`` reads them, written back as Markdown."""
    out: list[str] = []
    prev = ""
    number = 0
    listy = ("li", "sub", "oli")
    for kind, text in blocks:
        if kind == "li":
            line = "- " + text
        elif kind == "sub":
            line = "  - " + text
        elif kind == "oli":
            number = number + 1 if prev == "oli" else 1
            line = f"{number}. {text}"
        elif kind == "code":
            line = "```\n" + text + "\n```"
        else:
            line = text
        if out:
            together = (kind in listy and prev in listy) or (kind == "table" and prev == "table")
            out.append("\n" if together else "\n\n")
        out.append(line)
        prev = kind
    return "".join(out)


def _trim(lines: list[str]) -> str:
    return "\n".join(lines).strip("\n")


def _split(markdown: str) -> dict[str, Any]:
    """The Markdown's parts, read as ``render.parse`` reads them."""
    title, updated, intro = "", "", []
    sections: list[dict[str, Any]] = []
    cur: Optional[dict[str, Any]] = None
    step: Optional[dict[str, Any]] = None
    for line in markdown.split("\n"):
        if line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        if line.startswith("Last Updated:") and not updated:
            updated = line.strip()
            continue
        if line.startswith("## "):
            cur = {"title": line[3:].strip(), "head": [], "steps": []}
            sections.append(cur)
            step = None
            continue
        if line.startswith("### ") and cur is not None:
            m = re.match(r"^(\d+\.\d+)\s+(.*)$", line[4:].strip())
            num, name = (m.group(1), m.group(2)) if m else ("", line[4:].strip())
            name, key = render.split_key(name)
            step = {"num": num, "title": name, "key": key, "lines": []}
            cur["steps"].append(step)
            continue
        if step is not None:
            step["lines"].append(line)
        elif cur is not None:
            cur["head"].append(line)
        else:
            intro.append(line)
    return {"title": title, "updated": updated, "intro": intro, "sections": sections}


def _step(raw: dict[str, Any]) -> tuple[dict[str, Any], Optional[tuple[str, str]]]:
    """One step's card, and the checkpoint line it carries, if any."""
    step: dict[str, Any] = {"key": raw["key"] or raw["num"] or "", "title": raw["title"],
                            **{k: "" for k, _ in FIELDS}, "copies": [], "picture": None,
                            "other": ""}
    other: list[tuple[str, str]] = []
    label: Optional[str] = None
    checkpoint = None
    blocks = render.blocks(raw["lines"])
    notes: list[str] = []
    for i, (kind, text) in enumerate(blocks):
        if kind == "code":
            step["copies"].append({"label": label or "", "text": text, "note": "\n\n".join(notes)})
            label, notes = None, []
            continue
        if label is not None:
            # A paragraph between two copy boxes stays between them: it is
            # the next box's note.
            if step["copies"] and any(k == "code" for k, _ in blocks[i:]):
                notes.append(label)
            else:
                other.append(("p", label))
            label = None
        m = FIELD_RE.match(text)
        if kind == "li" and m and m.group(1) in LABEL_KEY and not step[LABEL_KEY[m.group(1)]]:
            step[LABEL_KEY[m.group(1)]] = m.group(2).strip()
            continue
        if kind == "li" and m and m.group(1) == "Picture" and step["picture"] is None:
            name, alt, _ = render.picture(m.group(2))
            if name:
                step["picture"] = {"name": name, "alt": alt}
                continue
        if kind == "p" and text.startswith("**Checkpoint:**") and checkpoint is None:
            checkpoint = render.split_key(text[len("**Checkpoint:**"):].strip())
            continue
        if kind == "p" and i + 1 < len(blocks) and blocks[i + 1][0] == "code":
            label = text
            continue
        if kind == "p" and step["copies"] and any(k == "code" for k, _ in blocks[i:]):
            notes.append(text)
            continue
        other.append((kind, text))
    if label is not None:
        other.append(("p", label))
    step["other"] = _join(other)
    return step, checkpoint


def read_details(course_yaml: str) -> dict[str, Any]:
    """The course details (D4) from ``course.yaml``; a value it cannot read is blank."""
    try:
        meta = yaml.safe_load(course_yaml or "") or {}
    except yaml.YAMLError:
        meta = {}
    if not isinstance(meta, dict):
        meta = {}

    def words(value: Any, commas: bool = False) -> list[str]:
        if isinstance(value, str):
            value = value.split(",") if commas else re.split(r"[,\s]+", value)
        return [str(v).strip().strip("/") if not commas else str(v).strip()
                for v in (value or []) if str(v).strip()]

    try:
        minutes = int(meta.get("minutes") or 0)
    except (TypeError, ValueError):
        minutes = 0
    return {"id": str(meta.get("id") or "").strip(), "title": str(meta.get("title") or "").strip(),
            "minutes": minutes, "markdown": str(meta.get("markdown") or "").strip(),
            "applications": words(meta.get("applications")),
            "teams": list(dict.fromkeys(words(meta.get("teams"), commas=True))),
            "guides": [g.strip() for g in words(meta.get("guides"))],
            "onboarding": str(meta.get("onboarding") or "").strip(),
            "summary": " ".join(str(meta.get("summary") or "").split())}


def to_model(course_yaml: str, markdown: str, pictures: Optional[dict[str, str]] = None
             ) -> dict[str, Any]:
    """The two texts as the editor's form. ``pictures`` maps a picture's file
    name to its digest."""
    parts = _split(markdown)
    details = read_details(course_yaml)
    if not details["title"]:
        details["title"] = parts["title"]
    sections: list[dict[str, Any]] = []
    change_log = ""
    for index, raw in enumerate(parts["sections"]):
        if raw["title"] == "Change log":
            change_log = _trim(raw["head"])
            continue
        if not raw["steps"]:
            sections.append({"kind": "text", "title": raw["title"], "text": _trim(raw["head"])})
            continue
        m = SECTION_NUM_RE.match(raw["title"])
        sec: dict[str, Any] = {"kind": "steps", "title": m.group(2) if m else raw["title"],
                               "text": _trim(raw["head"]), "steps": [], "checkpoint": None}
        for raw_step in raw["steps"]:
            step, cp = _step(raw_step)
            sec["steps"].append(step)
            if cp is not None and sec["checkpoint"] is None:
                default = f"cp-{m.group(1) if m else index + 1}"
                sec["checkpoint"] = {"text": cp[0], "key": cp[1] or default}
        sections.append(sec)
    return {"details": details, "title": parts["title"] or details["title"],
            "updated": parts["updated"], "revision": render.revision_number({"revision": parts["updated"]}),
            "intro": _trim(parts["intro"]), "sections": sections, "changeLog": change_log,
            "pictures": dict(pictures or {})}


# --- writing the form back as the texts ------------------------------------------------------


def _one_line(text: Any) -> str:
    return " ".join(str(text or "").split())[:MAX_FIELD]


def _block(text: Any) -> str:
    """A free text area's text: trailing spaces and surrounding blank lines off."""
    lines = [line.rstrip() for line in str(text or "").replace("\r\n", "\n").split("\n")]
    return "\n".join(lines).strip("\n")


def new_key(taken: set[str], prefix: str = "s") -> str:
    """A key for a new card (D1): never a number, never one the course holds."""
    while True:
        key = f"{prefix}-{secrets.token_hex(4)}"
        if key not in taken:
            taken.add(key)
            return key


def normalise(model: dict[str, Any]) -> dict[str, Any]:
    """The form as the browser sent it, tidied: every value the right type,
    one-line fields on one line, every step and checkpoint with a key (a new
    one where it had none or a key the reader cannot hold, or one already
    used). Raises ValueError for a form that is not a course at all."""
    if not isinstance(model, dict) or not isinstance(model.get("sections"), list):
        raise ValueError("The course could not be read: it has no sections.")
    d = model.get("details") or {}
    try:
        minutes = int(d.get("minutes") or 0)
    except (TypeError, ValueError):
        minutes = 0

    def strings(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return list(dict.fromkeys(_one_line(v) for v in value if _one_line(v)))

    details = {"id": _one_line(d.get("id")), "title": _one_line(d.get("title")), "minutes": minutes,
               "markdown": _one_line(d.get("markdown")), "applications": strings(d.get("applications")),
               "teams": strings(d.get("teams")), "guides": strings(d.get("guides")),
               "onboarding": _one_line(d.get("onboarding")), "summary": _one_line(d.get("summary"))}
    taken: set[str] = set()
    fresh: list[dict[str, Any]] = []
    sections = []
    for sec in model["sections"]:
        if not isinstance(sec, dict):
            continue
        if sec.get("kind") == "text":
            sections.append({"kind": "text", "title": _one_line(sec.get("title")),
                             "text": _block(sec.get("text"))})
            continue
        steps = []
        for st in sec.get("steps") or []:
            if not isinstance(st, dict):
                continue
            pic = st.get("picture") if isinstance(st.get("picture"), dict) else None
            step = {"key": _one_line(st.get("key")), "title": _one_line(st.get("title")),
                    **{k: _one_line(st.get(k)) for k, _ in FIELDS},
                    "copies": [{"label": _one_line(c.get("label")), "text": _block(c.get("text")),
                                "note": _block(c.get("note"))}
                               for c in (st.get("copies") or []) if isinstance(c, dict)],
                    "picture": ({"name": _one_line(pic.get("name")), "alt": _one_line(pic.get("alt"))}
                                if pic and _one_line(pic.get("name")) else None),
                    "other": _block(st.get("other"))}
            steps.append(step)
            fresh.append(step)
        cp = sec.get("checkpoint") if isinstance(sec.get("checkpoint"), dict) else None
        checkpoint = ({"text": _one_line(cp.get("text")), "key": _one_line(cp.get("key"))}
                      if cp and _one_line(cp.get("text")) else None)
        if checkpoint:
            fresh.append(checkpoint)
        sections.append({"kind": "steps", "title": _one_line(sec.get("title")),
                         "text": _block(sec.get("text")), "steps": steps, "checkpoint": checkpoint})
    # D1: keep each key the reader can hold and the course has not used twice;
    # give every other card a new one.
    for card in fresh:
        key = card["key"]
        if key and render.KEY_MARKER_RE.fullmatch("{#" + key + "}") and key not in taken:
            taken.add(key)
        else:
            card["key"] = ""
    for card in fresh:
        if not card["key"]:
            card["key"] = new_key(taken, "s" if "title" in card else "c")
    pictures = model.get("pictures") if isinstance(model.get("pictures"), dict) else {}
    return {"details": details, "title": details["title"], "updated": _one_line(model.get("updated")),
            "revision": _one_line(model.get("revision")), "intro": _block(model.get("intro")),
            "sections": sections, "changeLog": _block(model.get("changeLog")),
            "pictures": {str(k): str(v) for k, v in pictures.items()}}


def _step_lines(step: dict[str, Any]) -> list[str]:
    """A step's body as Markdown lines, in the order the reader draws it."""
    out: list[str] = []

    def field(key: str, label: str) -> None:
        if step.get(key):
            out.append(f"- **{label}:** {step[key]}")

    field("where", "Where")
    field("action", "Action")
    for copy in step.get("copies") or []:
        out.append("")
        if copy.get("note"):
            out += [copy["note"], ""]
        if copy.get("label"):
            out += [copy["label"], ""]
        out += ["```", copy.get("text") or "", "```"]
    if step.get("copies"):
        out.append("")
    field("see", "You should see")
    pic = step.get("picture")
    if pic and pic.get("name"):
        out.append(f"- **Picture:** ![{pic.get('alt') or ''}](pictures/{pic['name']})")
    field("ifnot", "If not")
    field("why", "What it does")
    if step.get("other"):
        out += ["", step["other"]]
    return out


def numbered(model: dict[str, Any]) -> list[dict[str, Any]]:
    """Each section with its number (steps sections only) and each step's
    number, as they will be written."""
    out = []
    n = 0
    for sec in model["sections"]:
        if sec["kind"] == "steps":
            n += 1
            out.append({**sec, "num": n, "steps": [{**st, "num": f"{n}.{m}"}
                                                   for m, st in enumerate(sec["steps"], 1)]})
        else:
            out.append({**sec, "num": 0})
    return out


def to_markdown(model: dict[str, Any]) -> str:
    lines = [f"# {model['details']['title'] or model.get('title') or 'Untitled course'}", ""]
    if model.get("updated"):
        lines += [model["updated"], ""]
    if model.get("intro"):
        lines += [model["intro"], ""]
    for sec in numbered(model):
        if sec["kind"] == "text":
            lines += [f"## {sec['title']}", ""]
            if sec["text"]:
                lines += [sec["text"], ""]
            continue
        lines += [f"## {sec['num']}. {sec['title']}", ""]
        if sec["text"]:
            lines += [sec["text"], ""]
        for i, step in enumerate(sec["steps"]):
            marker = f" {{#{step['key']}}}" if step["key"] != step["num"] else ""
            lines += [f"### {step['num']} {step['title']}{marker}", ""]
            lines += _step_lines(step)
            cp = sec.get("checkpoint")
            if cp and i == len(sec["steps"]) - 1:
                marker = f" {{#{cp['key']}}}" if cp["key"] != f"cp-{sec['num']}" else ""
                lines += ["", f"**Checkpoint:** {cp['text']}{marker}"]
            lines.append("")
    lines += ["## Change log", "", model.get("changeLog") or CHANGE_HEADER, ""]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text)


def to_yaml(details: dict[str, Any], markdown_name: str) -> str:
    meta: dict[str, Any] = {"id": details["id"], "title": details["title"],
                            "minutes": int(details.get("minutes") or 0), "markdown": markdown_name,
                            "applications": list(details.get("applications") or [])}
    if details.get("onboarding"):
        meta["onboarding"] = details["onboarding"]
    if details.get("guides"):
        meta["guides"] = list(details["guides"])
    meta["summary"] = details.get("summary") or ""
    meta["teams"] = list(details.get("teams") or [])
    head = ("# Written by the course editor on the central system "
            "(prds/145-course-editor-plan.md). The revision is read from the Markdown's\n"
            "# Last Updated line, never written here.\n")
    return head + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True,
                                 default_flow_style=None, width=1000)


def same_details(a: dict[str, Any], b: dict[str, Any]) -> bool:
    keys = ("id", "title", "minutes", "applications", "teams", "guides", "onboarding", "summary")
    return all(a.get(k) == b.get(k) for k in keys)


def to_texts(model: dict[str, Any], base_yaml: str, markdown_name: str) -> tuple[str, str]:
    """The form as ``(course.yaml, Markdown)``. ``course.yaml`` keeps the
    base's own text, comments and all, while its details are unchanged."""
    yaml_text = base_yaml if same_details(read_details(base_yaml), model["details"]) \
        else to_yaml(model["details"], markdown_name)
    return yaml_text, to_markdown(model)


def skeleton(course_id: str, title: str, when: datetime) -> tuple[str, str]:
    """A new course at revision 0.1 (plan, *The Courses tab*): one section
    with one empty step, and the details a trainer fills in."""
    stamp_ = when.astimezone(TZ).strftime("%m-%d-%y %H:%M")
    model = {"details": {"id": course_id, "title": title, "minutes": 30, "applications": [],
                         "teams": [], "guides": [], "onboarding": "", "summary": ""},
             "title": title, "updated": f"Last Updated: {stamp_} · Revision 0.1 — see change log at the end.",
             "intro": "", "changeLog": CHANGE_HEADER, "pictures": {},
             "sections": [{"kind": "text", "title": "Before you start", "text": ""},
                          {"kind": "steps", "title": "First section", "text": "",
                           "steps": [{"key": "1.1", "title": "First step", "where": "", "action": "",
                                      "see": "", "ifnot": "", "why": "", "copies": [],
                                      "picture": None, "other": ""}],
                           "checkpoint": None}]}
    return to_yaml(model["details"], f"{course_id}.md"), to_markdown(model)


# --- the revision (D4, CE4) ------------------------------------------------------------------


def major(revision: str) -> int:
    try:
        return int(str(revision or "0").split(".", 1)[0])
    except ValueError:
        return 0


def next_revision(published: str, kind: str) -> str:
    """The number a publish writes: N.(M+1) for a minor revision, (N+1).0 for
    a significant one. A course never published starts at 0.1, or 1.0."""
    if not published:
        return "1.0" if kind == "significant" else "0.1"
    n, _, m = published.partition(".")
    if kind == "significant":
        return f"{int(n) + 1}.0"
    return f"{int(n)}.{int(m or 0) + 1}"


def _cell(text: str) -> str:
    return " ".join(str(text or "").replace("|", "/").split())


def stamp(markdown: str, revision: str, when: datetime, author: str, change: str,
          published: str = "") -> str:
    """The Markdown with its ``Last Updated`` line at ``revision`` and that
    revision's change log row first in the table (replacing a row already
    written for it, and any row above ``published`` never published)."""
    day = when.astimezone(TZ).strftime("%m-%d-%y %H:%M")
    line = f"Last Updated: {day} · Revision {revision} — see change log at the end."
    lines = markdown.split("\n")
    for i, text in enumerate(lines):
        if text.startswith("Last Updated:"):
            lines[i] = line
            break
    else:
        at = 1 if lines and lines[0].startswith("# ") else 0
        lines[at:at] = ["", line]
    row = f"| {revision} | {day} | {_cell(author)} | {_cell(change)} |"
    try:
        start = lines.index("## Change log")
    except ValueError:
        lines += ["", "## Change log", "", *CHANGE_HEADER.split("\n")]
        start = len(lines) - 4

    def stale(text: str) -> bool:
        cells = [c.strip() for c in text.strip().strip("|").split("|")]
        if not re.fullmatch(r"\d+\.\d+", cells[0] if cells else ""):
            return False
        num = tuple(int(x) for x in cells[0].split("."))
        top = tuple(int(x) for x in published.split(".")) if published else (-1, -1)
        return cells[0] == revision or num > top

    body = lines[start + 1:]
    end = next((j for j, t in enumerate(body) if t.startswith("## ")), len(body))
    table = [t for t in body[:end] if not (t.strip().startswith("|") and stale(t))]
    sep = next((j for j, t in enumerate(table) if re.match(r"^\|\s*-", t.strip())), None)
    if sep is None:
        table = ["", *CHANGE_HEADER.split("\n"), *[t for t in table if t.strip()]]
        sep = 2
    table.insert(sep + 1, row)
    return "\n".join(lines[:start + 1] + table + body[end:])


def change_of(markdown: str, revision: str) -> dict[str, str]:
    """The author and Change of ``revision``'s change log row."""
    inside = False
    for line in markdown.split("\n"):
        if line.startswith("## "):
            inside = line[3:].strip() == "Change log"
            continue
        if inside and line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and cells[0] == revision and len(cells) >= 4:
                return {"author": cells[2], "change": cells[-1]}
    return {"author": "", "change": ""}


# --- what changed (CE4's warning, the approval screen) ---------------------------------------


def step_keys(markdown: str) -> list[str]:
    return [i["key"] for i in render.items(render.parse(markdown)) if i["kind"] == "step"]


def added_removed(old_markdown: str, new_markdown: str) -> dict[str, list[str]]:
    """The steps a revision adds and removes, by their labels (CE4's warning).
    A renumbered step keeps its key, so it is neither."""
    old = {i["key"]: i["label"] for i in render.items(render.parse(old_markdown)) if i["kind"] == "step"}
    new = {i["key"]: i["label"] for i in render.items(render.parse(new_markdown)) if i["kind"] == "step"}
    return {"added": [label for k, label in new.items() if k not in old],
            "removed": [label for k, label in old.items() if k not in new]}


def _lines(a: list[str], b: list[str]) -> list[dict[str, str]]:
    out = []
    for line in difflib.ndiff(a, b):
        op = line[:1]
        if op in ("+", "-", " "):
            out.append({"op": op, "text": line[2:]})
    return out


DETAIL_WORDS = {"title": "Title", "minutes": "Minutes", "applications": "Applications",
                "teams": "Teams", "guides": "Guides", "onboarding": "Onboarding",
                "summary": "Summary"}


def changes(old: Optional[dict[str, Any]], new: dict[str, Any]) -> dict[str, Any]:
    """What changed from the published revision's form ``old`` to ``new``,
    section by section (the approval screen). Steps are matched by key."""
    details = []
    for key, words in DETAIL_WORDS.items():
        a = (old or {}).get("details", {}).get(key) if old else None
        b = new["details"].get(key)
        if old is None or a != b:
            details.append({"field": words, "from": a, "to": b})
    old_secs = numbered(old) if old else []
    old_steps = {st["key"]: (sec, st) for sec in old_secs if sec["kind"] == "steps" for st in sec["steps"]}
    old_text = {sec["title"]: sec for sec in old_secs if sec["kind"] == "text"}
    seen: set[str] = set()
    sections = []
    if old is None or (old.get("intro") or "") != (new.get("intro") or ""):
        sections.append({"title": "Introduction", "status": "changed" if old else "added", "items": [
            {"label": "Introduction", "status": "changed" if old else "added",
             "lines": _lines((old or {}).get("intro", "").split("\n") if old else [],
                             (new.get("intro") or "").split("\n"))}]})
    for sec in numbered(new):
        if sec["kind"] == "text":
            before = old_text.get(sec["title"])
            if before and before["text"] == sec["text"]:
                continue
            sections.append({"title": sec["title"], "status": "changed" if before else "added", "items": [
                {"label": sec["title"], "status": "changed" if before else "added",
                 "lines": _lines(before["text"].split("\n") if before else [], sec["text"].split("\n"))}]})
            continue
        items = []
        for st in sec["steps"]:
            seen.add(st["key"])
            mine = [f"{st['num']} {st['title']}"] + _step_lines(st)
            prior = old_steps.get(st["key"])
            if prior is None:
                items.append({"label": f"{st['num']} {st['title']}", "status": "added",
                              "lines": _lines([], mine)})
                continue
            theirs = [f"{prior[1]['num']} {prior[1]['title']}"] + _step_lines(prior[1])
            if theirs != mine:
                items.append({"label": f"{st['num']} {st['title']}",
                              "status": "moved" if theirs[1:] == mine[1:] and prior[1]["title"] == st["title"]
                              else "changed", "lines": _lines(theirs, mine)})
        cp = sec.get("checkpoint")
        before_cp = next((s.get("checkpoint") for s in old_secs if s["kind"] == "steps"
                          and s.get("checkpoint") and cp and s["checkpoint"]["key"] == cp["key"]), None)
        if cp and (before_cp is None or before_cp["text"] != cp["text"]):
            items.append({"label": f"Checkpoint of section {sec['num']}",
                          "status": "changed" if before_cp else "added",
                          "lines": _lines([before_cp["text"]] if before_cp else [], [cp["text"]])})
        if items:
            sections.append({"title": f"{sec['num']}. {sec['title']}", "status": "changed", "items": items})
    removed = [(sec, st) for key, (sec, st) in old_steps.items() if key not in seen]
    if removed:
        sections.append({"title": "Removed steps", "status": "removed", "items": [
            {"label": f"{st['num']} {st['title']}", "status": "removed",
             "lines": _lines([f"{st['num']} {st['title']}"] + _step_lines(st), [])}
            for sec, st in removed]})
    return {"details": details, "sections": sections}


# --- the checks at save (D7) -----------------------------------------------------------------


def roles_in(markdown: str) -> list[str]:
    return [m.group(1).strip() for m in render.SIGNIN_RE.finditer(markdown or "")]


def _texts(model: dict[str, Any]) -> list[tuple[str, str]]:
    """Every text a trainee reads, with the box it sits in."""
    out = [("intro", model.get("intro") or ""), ("details.title", model["details"]["title"]),
           ("details.summary", model["details"]["summary"])]
    for i, sec in enumerate(model["sections"]):
        out += [(f"section.{i}.title", sec.get("title") or ""), (f"section.{i}.text", sec.get("text") or "")]
        for st in sec.get("steps") or []:
            k = st["key"]
            out.append((f"step.{k}.title", st["title"]))
            out += [(f"step.{k}.{f}", st[f]) for f, _ in FIELDS]
            out.append((f"step.{k}.other", st["other"]))
            for n, c in enumerate(st["copies"]):
                out += [(f"copy.{k}.{n}.label", c["label"]), (f"copy.{k}.{n}.text", c["text"])]
            if st.get("picture"):
                out.append((f"picture.{k}", st["picture"].get("alt") or ""))
        if sec.get("checkpoint"):
            out.append((f"checkpoint.{i}", sec["checkpoint"]["text"]))
    return out


def team_openers(route: str) -> set[str]:
    """The teams that open ``route`` by the default settings, as the
    governance test reads them (tests/test_course_governance.py)."""
    from core.config import Settings
    from courses.service import ADMIN_GROUP
    from portal.router import ROUTE_TEAM_SETTINGS, route_teams

    if route not in ROUTE_TEAM_SETTINGS:
        return set()
    return set(route_teams(route, Settings())) or {ADMIN_GROUP}


def choices(known_roles: list[str]) -> dict[str, Any]:
    """What the details offer (D4, D5): applications by their on-screen names,
    the team names, the repository's guides, the onboarding choice and the
    training sign-ins the courses use."""
    from portal.router import ROUTE_TITLES

    teams: set[str] = set()
    for route in ROUTE_TITLES:
        teams |= team_openers(route)
    skip = {"CLAUDE.md", "CHANGELOG.md", "OPEN-ITEMS.md", "README.md", "UI-STANDARDS.md"}
    guides = sorted(p.name for p in REPO.glob("*.md") if p.name not in skip)
    roles = list(dict.fromkeys([*STANDARD_ROLES, *known_roles]))
    return {"applications": [{"key": k, "label": v} for k, v in ROUTE_TITLES.items()],
            "teams": sorted(teams), "guides": guides,
            "onboarding": [{"key": "", "label": "Not an onboarding course"},
                           {"key": "mentor", "label": "Mentor onboarding"}],
            "roles": roles,
            "tokens": [{"token": "{{training_url}}", "label": "The training system's address"},
                       {"token": "{{app_url}}", "label": "This chapter's address"},
                       {"token": "{{org}}", "label": "The organisation's name"},
                       {"token": "{{abbr}}", "label": "The organisation's abbreviation"}]}


def checks(model: dict[str, Any], known_roles: Optional[list[str]] = None,
           pictures_held: Optional[set[str]] = None) -> list[dict[str, Any]]:
    """The checks at save (D7, CE7): those of tests/test_course_governance.py
    and of the reader's own shape. Each ``{"where", "text", "blocks"}``:
    ``where`` names the box, ``blocks`` whether *Publish* and *Ask for
    approval* refuse while it stands. A checkpoint's wording is left to the
    review (D7)."""
    from portal.router import ROUTE_TITLES

    out: list[dict[str, Any]] = []

    def say(where: str, text: str, blocks: bool = True) -> None:
        out.append({"where": where, "text": text, "blocks": blocks})

    d = model["details"]
    if not d["title"]:
        say("details.title", "Write the course's title.")
    if not (1 <= int(d.get("minutes") or 0) <= 600):
        say("details.minutes", "Give the course's length in minutes, between 1 and 600.")
    if not d["summary"]:
        say("details.summary", "Write the summary: what the course teaches, then who it is for.")
    elif len(d["summary"]) > 300:
        say("details.summary", "The summary is one or two sentences, at most 300 characters.")
    if not d["applications"]:
        say("details.applications", "Choose at least one application whose work the course teaches.")
    for app in d["applications"]:
        if app not in ROUTE_TITLES:
            say("details.applications", f"{app} is not an application the chapters have. Remove it.")
    if not d["teams"]:
        say("details.teams", "Choose the teams the course is for.")
    opened: set[str] = set()
    for app in d["applications"]:
        opened |= team_openers(app)
    for team in d["teams"]:
        if d["applications"] and team not in opened:
            names = [ROUTE_TITLES.get(a, a) for a in d["applications"]]
            say("details.teams", f"The {team} opens none of the course's applications "
                                 f"({', '.join(names)}), so its members could not take the course. "
                                 "Remove the team or add an application it opens.")
    for guide in d["guides"]:
        if not (REPO / guide).is_file():
            say("details.guides", f"{guide} is not one of the guides. Choose it from the list.")
    if d["onboarding"] not in ONBOARDING:
        say("details.onboarding", "Choose whether this is the mentor onboarding course.")
    steps_seen = 0
    for i, sec in enumerate(model["sections"]):
        if not sec.get("title"):
            say(f"section.{i}.title", "Give the section a title.")
        if sec["kind"] != "steps":
            continue
        if not sec["steps"]:
            say(f"section.{i}.title", "A section of steps needs at least one step. Add a step or "
                                      "remove the section.")
        for st in sec["steps"]:
            steps_seen += 1
            k = st["key"]
            if not st["title"]:
                say(f"step.{k}.title", "Give the step a title.")
            for f, label in FIELDS:
                if not st[f]:
                    say(f"step.{k}.{f}", f"Fill in {label}: every step has the five lines.")
            for n, c in enumerate(st["copies"]):
                if not c["text"].strip():
                    say(f"copy.{k}.{n}.text", "The copy box is empty. Type its entry, or remove the box.")
                elif "\n\n" in c["text"].strip():
                    say(f"copy.{k}.{n}.text", "A copy box holds one entry. Put each entry in its own "
                                              "copy box.")
            pic = st.get("picture")
            if pic:
                if not pic.get("alt"):
                    say(f"picture.{k}", "Describe the picture: a screen reader says the description, "
                                        "and help reads it.")
                if not render.PICTURE_NAME_RE.match(pic.get("name") or ""):
                    say(f"picture.{k}", "Upload the picture again: its file name cannot be used.")
                elif pictures_held is not None and pic["name"] not in pictures_held:
                    say(f"picture.{k}", "The picture is not held on the central system. Upload it again.")
    if not steps_seen:
        say("sections", "Add a section with at least one step.")
    known = {render._norm_role(r) for r in (known_roles or STANDARD_ROLES)}
    for where, text in _texts(model):
        for m in TOKEN_RE.finditer(text or ""):
            name = m.group(1).strip()
            if name.startswith("signin:"):
                role = name[len("signin:"):].strip()
                if not role:
                    say(where, "A training sign-in names its role. Choose it from Insert.")
                elif m.group(1) != name or name != "signin:" + role:
                    say(where, f"Write the sign-in as {{{{signin:{role}}}}}, with no spaces inside the "
                               "braces. Choose it from Insert.")
                elif render._norm_role(role) not in known:
                    say(where, f"The {role} sign-in is new. Every chapter's Training sign-ins setting "
                               "must gain it before trainees can use it.", blocks=False)
            elif name not in TOKEN_NAMES or m.group(1) != name:
                # A course may show such text on purpose (the email templates
                # course teaches that {{eventName}} is wrong): a note, not a stop.
                say(where, f"{m.group(0)} is not a word the course pages fill in, so trainees see it "
                           "as written. If you meant an address, a name or a sign-in, choose it from "
                           "Insert.", blocks=False)
        if re.search(r"\{\{(?![^{}]*\}\})", text or ""):
            say(where, "Two opening braces have no closing pair, so trainees see them as written. If you "
                       "meant an address, a name or a sign-in, choose it from Insert.", blocks=False)
    return out


def blocking(found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [c for c in found if c["blocks"]]


def own_chapter(markdown: str) -> bool:
    """CE5: a course taken on the trainee's own chapter (``{{app_url}}``),
    whose trainer publishes after the release that changes its screens."""
    return render.APP_URL_TOKEN in (markdown or "")


# --- the preview (D6) ------------------------------------------------------------------------


def words_sub(text: str) -> str:
    """The tokens as words: the central system holds no chapter's sign-ins (D6)."""
    def tok(words: str) -> str:
        return f'<span class="tok">{words}</span>'

    text = text.replace(render.TRAINING_URL_TOKEN, tok("the training system's address"))
    text = text.replace(render.APP_URL_TOKEN, tok("this chapter's address"))
    text = text.replace(render.CRM_URL_TOKEN, tok("the training system's CRM address"))
    text = text.replace("{{org}}", tok("the organisation's name"))
    text = text.replace("{{abbr}}", tok("the organisation's abbreviation"))
    return render.SIGNIN_RE.sub(lambda m: tok(f"the {m.group(1).strip()} sign-in"), text)


_FIGURE_RE = re.compile(r'(<figure class="step-picture" data-picture="([^"]+)" data-alt="([^"]*)">)')


def preview_html(markdown: str, picture_url: Callable[[str], Optional[str]], label: str) -> str:
    """The course page as a member sees it, through the reader every chapter
    uses (``courses/render.py``), styled by the course page's own sheet."""
    doc = render.parse(markdown)
    body = render.body_html(doc, words_sub)

    def figure(m: re.Match) -> str:
        url = picture_url(html.unescape(m.group(2)))
        if not url:
            return m.group(1)
        return (f'{m.group(1)}<img class="step-picture-img" src="{html.escape(url, quote=True)}" '
                f'alt="{m.group(3)}">')

    body = _FIGURE_RE.sub(figure, body)
    css = COURSE_CSS.read_text(encoding="utf-8") if COURSE_CSS.is_file() else ""
    title = render.inline(doc["title"], words_sub)
    revision = render.inline(doc["revision"], words_sub) if doc["revision"] else ""
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"UTF-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
            f"<title>Preview · {html.escape(plain_title(doc['title']))}</title>"
            "<link rel=\"stylesheet\" href=\"/shared/tokens.css\">"
            "<link rel=\"stylesheet\" href=\"/shared/panel.css\">"
            f"<style>{css}\n"
            ".tok { font-style: italic; }\n"
            ".pv-note { margin: 0 0 1rem; padding: .5rem .8rem; background: #EEF3F9; border-radius: 6px; "
            "color: #4B5563; font-size: .92rem; }\n"
            ".course .step-picture-img + .step-picture-text { display: none; }\n"
            ".course .step-picture-img { max-width: 100%; border: 1px solid #d7dce2; border-radius: 6px; }"
            "</style></head><body class=\"cbm-ui-courses\"><main class=\"cbm-container tc\">"
            f"<header class=\"tc__header\"><div><h1>{title}</h1><p class=\"tc__sub\">{revision}</p>"
            "</div></header>"
            f"<p class=\"pv-note\">{html.escape(label)} The sign-ins and addresses each chapter fills in "
            "are shown as words.</p>"
            f"<div class=\"course\">{body}</div></main></body></html>")


def plain_title(title: str) -> str:
    return render.plain(title)
