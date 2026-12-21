"""Compare the release notes in ``release-notes/`` with a central system, and publish them.

Plan ``prds/132-release-notes-plan.md``, task 2 (rulings RN4 and RN5). The
folder is the source of every note; the central system holds the published
copy and each chapter reads it from there. This script lists each note as
**new** (not on the central system), **changed** (published, but the file
differs) or **same**, and publishes on request. Nothing is published without
Doug's yes (RN5): the dry run is the default.

A note's week and kind come from its file name,
``YYYY-MM-DD-to-MM-DD-executive.md`` or ``…-technical.md``: the first date is
the week's Monday, the second its Sunday (in the next year when the week
crosses New Year). Its title is the file's first ``# `` heading, its revision
the number after ``Revision`` near the top, and its Markdown the whole file.

**The publishing key.** Each central system issues its own key in its
deployment's console (``python -m central.bootstrap publish-key``), printed
once. Both keys live in one file outside git, ``~/.config/cbm-central/publish.env``,
one line per central system::

    CENTRAL_PUBLISH_KEY_ASSOCIATION=<the Association's key>
    CENTRAL_PUBLISH_KEY_BMA_CENTRAL=<bma-central's key>

An environment variable of the same name overrides the file. The script never
prints, logs or echoes a key; a refused key is reported by the central
system's own words, which name no key.

Usage::

    uv run python scripts/publish_release_notes.py --target association            # dry run, exit 1 on a difference
    uv run python scripts/publish_release_notes.py --target association --apply    # publish every new or changed note
    uv run python scripts/publish_release_notes.py --target bma-central --publish release-notes/2026-12-07-to-12-13-executive.md

Exit status: 0 nothing differs (or everything asked was published), 1 the dry
run found a difference, 2 the script could not do its work (no key, a refused
request, a badly named file).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable, Optional

REPO = pathlib.Path(__file__).resolve().parent.parent
NOTES_DIR = REPO / "release-notes"
KEY_FILE = pathlib.Path("~/.config/cbm-central/publish.env")
ENDPOINT = "/central/api/release-notes"
KINDS = ("executive", "technical")


@dataclass(frozen=True)
class Target:
    name: str
    url: str
    key_var: str


#: The central systems a note is published to (README "The Monday routine",
#: step 6): first the Association's, the test central system, then production's.
TARGETS: dict[str, Target] = {
    "association": Target("association", "https://apps.businessmentorsassociation.org",
                          "CENTRAL_PUBLISH_KEY_ASSOCIATION"),
    "bma-central": Target("bma-central", "https://central.businessmentorsassociation.org",
                          "CENTRAL_PUBLISH_KEY_BMA_CENTRAL"),
}

_NAME = re.compile(r"^(\d{4})-(\d{2})-(\d{2})-to-(\d{2})-(\d{2})-(executive|technical)\.md$")
_REVISION = re.compile(r"\bRevision\s+(\d{1,4}(?:\.\d{1,4}){0,2})\b")


class Problem(Exception):
    """Something the script cannot get past, in words; exit status 2."""


@dataclass(frozen=True)
class Note:
    path: pathlib.Path
    week_start: date
    week_end: date
    kind: str
    title: str
    revision: str
    markdown: str

    @property
    def key(self) -> tuple[str, str]:
        return (self.week_start.isoformat(), self.kind)

    def body(self) -> dict[str, str]:
        return {"weekStart": self.week_start.isoformat(), "weekEnd": self.week_end.isoformat(),
                "kind": self.kind, "title": self.title, "revision": self.revision,
                "markdown": self.markdown}


# --- reading the folder ----------------------------------------------------------------------


def week_of(name: str) -> Optional[tuple[date, date, str]]:
    """The week's Monday, its Sunday and the kind, from a file name; None when
    the name is not a note's. Raises :class:`Problem` for a note's name whose
    dates are not a Monday-to-Sunday week."""
    m = _NAME.match(name)
    if not m:
        return None
    year, month, day, end_month, end_day, kind = m.groups()
    try:
        start = date(int(year), int(month), int(day))
    except ValueError:
        raise Problem(f"{name}: {year}-{month}-{day} is not a date.")
    if start.weekday() != 0:
        raise Problem(f"{name}: {start.isoformat()} is not a Monday; a week runs Monday to Sunday.")
    end = start + timedelta(days=6)
    if (end.month, end.day) != (int(end_month), int(end_day)):
        raise Problem(f"{name}: the week of Monday {start.isoformat()} ends on Sunday "
                      f"{end.isoformat()}, so the name should end -to-{end:%m-%d}-{kind}.md.")
    return start, end, kind


def read_note(path: pathlib.Path) -> Optional[Note]:
    week = week_of(path.name)
    if week is None:
        return None
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), "")
    if not title:
        raise Problem(f"{path.name}: no title (a first line starting '# ').")
    head = "\n".join(text.splitlines()[:10])
    m = _REVISION.search(head)
    return Note(path, week[0], week[1], week[2], title, m.group(1) if m else "", text)


def read_folder(folder: pathlib.Path = NOTES_DIR) -> list[Note]:
    """Every note in the folder, oldest week first, the executive note first."""
    notes = [n for n in (read_note(p) for p in sorted(folder.glob("*.md"))) if n]
    return sorted(notes, key=lambda n: (n.week_start, KINDS.index(n.kind)))


# --- the key ---------------------------------------------------------------------------------


def _parse_env(text: str) -> dict[str, str]:
    """``NAME=value`` lines, read as data (never run by a shell)."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name.startswith("export "):
            name = name[7:].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[name] = value
    return out


def load_key(target: Target, key_file: pathlib.Path = KEY_FILE,
             environ: Optional[dict[str, str]] = None) -> str:
    """The target's publishing key, from the environment or the key file. The
    key itself never appears in a message."""
    environ = os.environ if environ is None else environ
    if environ.get(target.key_var, "").strip():
        return environ[target.key_var].strip()
    path = key_file.expanduser()
    if not path.is_file():
        raise Problem(f"No publishing key: {key_file} does not exist. Put the line "
                      f"{target.key_var}=<key> in it, with the key printed by "
                      "'python -m central.bootstrap publish-key' in the console of "
                      f"{target.name}.")
    key = _parse_env(path.read_text(encoding="utf-8")).get(target.key_var, "").strip()
    if not key:
        raise Problem(f"No publishing key: {key_file} has no {target.key_var} line. Add "
                      f"{target.key_var}=<key>, with the key printed by "
                      "'python -m central.bootstrap publish-key' in the console of "
                      f"{target.name}.")
    return key


# --- talking to the central system -----------------------------------------------------------

#: ``send(method, url, headers, body) -> (status, json)``; urllib by default,
#: a test client in the tests.
Send = Callable[[str, str, dict[str, str], Optional[bytes]], tuple[int, Any]]


def urllib_send(method: str, url: str, headers: dict[str, str], body: Optional[bytes]) -> tuple[int, Any]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    except urllib.error.URLError as exc:
        raise Problem(f"Could not reach {url}: {exc.reason}.")
    try:
        return status, json.loads(raw or b"null")
    except ValueError:
        return status, None


class Central:
    def __init__(self, url: str, key: str, send: Send = urllib_send) -> None:
        self.url = url.rstrip("/") + ENDPOINT
        self._key = key
        self._send = send

    def _call(self, method: str, payload: Optional[dict] = None) -> Any:
        headers = {"Authorization": f"Bearer {self._key}", "Accept": "application/json",
                   "User-Agent": "cbm-publish-release-notes"}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload).encode("utf-8")
        status, answer = self._send(method, self.url, headers, body)
        if status != 200:
            detail = answer.get("detail") if isinstance(answer, dict) else None
            raise Problem(f"{method} {self.url} answered {status}: {detail or 'no explanation given'}")
        return answer

    def published(self) -> dict[tuple[str, str], dict]:
        answer = self._call("GET")
        return {(n["weekStart"], n["kind"]): n for n in (answer or {}).get("notes", [])}

    def publish(self, note: Note) -> str:
        return str((self._call("POST", note.body()) or {}).get("result", ""))


# --- comparing -------------------------------------------------------------------------------


def state(note: Note, published: Optional[dict]) -> str:
    """``new``, ``changed`` or ``same``, compared as the central system stores
    a note (title spaces collapsed, line endings normalised)."""
    if published is None:
        return "new"
    same = (" ".join(note.title.split()) == published.get("title")
            and note.revision == (published.get("revision") or "")
            and note.markdown == str(published.get("markdown") or "").replace("\r\n", "\n"))
    return "same" if same else "changed"


def _label(note: Note) -> str:
    return f"{note.path.name} (rev {note.revision or 'none'})"


def run(argv: Optional[list[str]] = None, *, send: Send = urllib_send,
        key_file: pathlib.Path = KEY_FILE, folder: pathlib.Path = NOTES_DIR,
        environ: Optional[dict[str, str]] = None, out=None) -> int:
    out = out or sys.stdout
    args = parser().parse_args(argv)
    target = TARGETS[args.target]
    url = args.url or target.url
    try:
        notes = read_folder(folder)
        if args.publish:
            wanted = {pathlib.Path(p).name for p in args.publish}
            chosen = [n for n in notes if n.path.name in wanted]
            missing = wanted - {n.path.name for n in chosen}
            if missing:
                raise Problem("Not a release note in release-notes/: " + ", ".join(sorted(missing)))
        central = Central(url, load_key(target, key_file, environ), send)
        published = central.published()
        print(f"Release notes: release-notes/ compared with {target.name} ({url})", file=out)
        differ = 0
        for n in notes:
            s = state(n, published.get(n.key))
            differ += s != "same"
            print(f"  {s:<8} {_label(n)}", file=out)
        local = {n.key for n in notes}
        for k, p in sorted(published.items(), reverse=True):
            if k not in local:
                print(f"  only on {target.name}: week of {k[0]}, {k[1]} (rev {p.get('revision') or 'none'})",
                      file=out)

        if args.publish or args.apply:
            todo = chosen if args.publish else [n for n in notes if state(n, published.get(n.key)) != "same"]
            if not todo:
                print("Nothing to publish.", file=out)
            for n in todo:
                print(f"  published {n.path.name}: {central.publish(n)}", file=out)
            return 0
        if differ:
            print(f"{differ} note(s) differ. Dry run: nothing was published. Publish with --apply "
                  "(every new or changed note) or --publish <file>.", file=out)
            return 1
        print("Every note is the same on the central system.", file=out)
        return 0
    except Problem as exc:
        print(f"Stopped: {exc}", file=out)
        return 2


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Compare release-notes/ with a central system; publish on request.")
    p.add_argument("--target", required=True, choices=sorted(TARGETS),
                   help="the central system: association (test) or bma-central (production)")
    p.add_argument("--url", help="another address for the target's central system (its key is still "
                                 "the target's)")
    act = p.add_mutually_exclusive_group()
    act.add_argument("--apply", action="store_true", help="publish every new or changed note")
    act.add_argument("--publish", action="append", metavar="FILE",
                     help="publish this note (repeatable), whatever the comparison says")
    return p


if __name__ == "__main__":
    sys.exit(run())
