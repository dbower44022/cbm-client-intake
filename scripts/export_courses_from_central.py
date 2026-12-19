"""Write the central system's published courses into ``training/``
(prds/145-course-editor-plan.md, CE6, D9; task 7, ``write-back``).

Run at each release by the coordinator, on the computer that holds the git
checkout, from the repository's folder, dry run first:

    uv run python scripts/export_courses_from_central.py            # dry run: writes nothing
    uv run python scripts/export_courses_from_central.py --write    # writes training/

It reads the courses over the chapter API (1.5, ``courses`` and
``course_picture``), as every connected chapter does, so the repository gets
exactly what the chapters serve: published revisions only, never a draft or a
draft's picture. The central system's address is ``--central-url`` (the
production central system by default); the chapter token is read from the
environment variable ``CENTRAL_CHAPTER_TOKEN`` and is never printed.

Each published course is written to its folder, ``training/<folder>/``: its
``course.yaml``, its Markdown and the pictures it shows in ``pictures/``,
byte for byte. The script owns those folders: a file in one that the
published revision does not carry (an old picture, a renamed Markdown) is
removed by ``--write``. The two test courses (``reminder-test``,
``onboarding-test``) are never touched, whatever the central system sends. A
course folder in ``training/`` that the central system does not publish is
named and left as it is: removing it is the coordinator's decision.

One line per course says ``new``, ``changed`` (with the revisions), ``same``,
``refused`` (with the reason; nothing of that course is written) or ``not
published``; the last line gives the counts. Exit 0 when every course could
be written, 1 when one was refused, 2 when the script cannot run.
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Optional, TextIO

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx  # noqa: E402

from central import contract  # noqa: E402
from central.courses import service as central_courses  # noqa: E402
from core.version import __version__  # noqa: E402
from courses import catalog  # noqa: E402

#: The production central system (``bma-central``).
DEFAULT_URL = "https://central.businessmentorsassociation.org"
TOKEN_ENV = "CENTRAL_CHAPTER_TOKEN"
TIMEOUT_SECONDS = 60
#: A file name inside a course folder: no folder part, no leading dot.
FILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")


class CannotRun(Exception):
    """The words saying why the script cannot run at all."""


class Refused(ValueError):
    """The words saying why one course is not written."""


# --- reading the central system (the chapter API, 1.5) --------------------------------------


def _headers(token: str) -> dict[str, str]:
    return {contract.HEADER_VERSION: __version__, contract.HEADER_RELEASE: "",
            contract.HEADER_API: contract.API_VERSION, "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"}


def _detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        body = None
    if isinstance(body, dict) and isinstance(body.get("detail"), str):
        return body["detail"]
    return f"HTTP {resp.status_code}"


def _ask(client: httpx.Client, url: str, endpoint: str, token: str, **path: str) -> dict[str, Any]:
    address = url + contract.ENDPOINTS[endpoint]["path"].format(**path)
    try:
        resp = client.post(address, json={}, headers=_headers(token))
    except httpx.HTTPError as exc:
        raise CannotRun(f"The central system at {url} could not be reached "
                        f"({exc.__class__.__name__}).") from None
    if resp.status_code != 200:
        err = CannotRun(f"The central system refused {endpoint}: {_detail(resp)}")
        err.status = resp.status_code  # type: ignore[attr-defined]
        raise err
    try:
        return resp.json()
    except ValueError:
        raise CannotRun(f"The central system's answer to {endpoint} could not be read.") from None


def fetch(client: httpx.Client, url: str, token: str) -> tuple[dict[str, Any], dict[str, bytes]]:
    """The published set and the bytes of every picture it shows, by digest.
    A picture that cannot be fetched, or whose bytes do not match its
    digest, is left out of the map: the course that shows it is refused."""
    published = _ask(client, url, "courses", token)
    if not isinstance(published.get("courses"), list):
        raise CannotRun("The central system's answer carries no courses: it may run an API "
                        "older than 1.5.")
    pictures: dict[str, bytes] = {}
    for course in published["courses"]:
        for pic in course.get("pictures") or []:
            dig = str(pic.get("digest") or "")
            if dig in pictures or not re.fullmatch(r"[0-9a-f]{64}", dig):
                continue
            try:
                answer = _ask(client, url, "course_picture", token, digest=dig)
            except CannotRun:
                continue
            data_url = str((answer.get("picture") or {}).get("data") or "")
            try:
                data = base64.b64decode(data_url.split(",", 1)[1], validate=True)
            except (IndexError, ValueError):
                continue
            if central_courses.digest_of(data) == dig:
                pictures[dig] = data
    return published, pictures


# --- a published course as the files of its folder ------------------------------------------


def files_for(course: dict[str, Any], pictures: dict[str, bytes]) -> dict[str, bytes]:
    """The files of one published course's folder, by path inside it.
    Raises :class:`Refused` for anything that must not reach the repository."""
    folder = str(course.get("folder") or "")
    cid = str(course.get("id") or "")
    if folder in central_courses.TEST_COURSES or cid in central_courses.TEST_COURSES:
        raise Refused("a test course, kept in the repository only and never written back")
    if not FILE_NAME_RE.match(folder):
        raise Refused(f"its folder name {folder!r} is not a plain folder name")
    md = str(course.get("markdownName") or "")
    if not FILE_NAME_RE.match(md) or not md.endswith(".md") or md == "course.yaml":
        raise Refused(f"its Markdown name {md!r} is not a plain .md file name")
    names: dict[str, str] = {}
    for pic in course.get("pictures") or []:
        name, dig = str(pic.get("name") or ""), str(pic.get("digest") or "")
        if not FILE_NAME_RE.match(name):
            raise Refused(f"its picture name {name!r} is not a plain file name")
        if dig not in pictures:
            raise Refused(f"its picture pictures/{name} could not be fetched whole")
        names[name] = dig
    revision = {"course_yaml": str(course.get("courseYaml") or ""), "markdown_name": md,
                "markdown": str(course.get("markdown") or ""), "pictures": names}
    files = central_courses.files_of(revision, pictures)
    # The applications must read it as the course it is, under the same id.
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / folder
        _write_files(probe, files)
        loaded = catalog.load_course(probe)
    if loaded is None:
        raise Refused("the applications would leave it out: its course.yaml or Markdown is not "
                      "a valid course")
    if loaded.id != cid:
        raise Refused(f"its course.yaml gives the id {loaded.id}, not {cid}")
    return files


def _write_files(folder: Path, files: dict[str, bytes]) -> None:
    for rel, data in files.items():
        path = folder / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _existing(folder: Path) -> dict[str, bytes]:
    if not folder.is_dir():
        return {}
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def _revision_of(files: dict[str, bytes]) -> str:
    for rel, data in files.items():
        if rel.endswith(".md") and "/" not in rel:
            m = re.search(r"Revision\s+(\d+\.\d+)", data.decode("utf-8", "replace"))
            if m:
                return m.group(1)
    return "?"


# --- the export -----------------------------------------------------------------------------


def export(published: dict[str, Any], pictures: dict[str, bytes], root: Path,
           write: bool = False) -> list[dict[str, Any]]:
    """Compare (and with ``write``, write) every published course against
    ``root``. One line per course: ``{"folder", "id", "result", "detail"}``,
    ``result`` one of ``new``, ``changed``, ``same``, ``refused``, ``not published``."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for course in sorted(published.get("courses") or [], key=lambda c: str(c.get("folder") or "")):
        folder_name = str(course.get("folder") or "")
        line = {"folder": folder_name, "id": str(course.get("id") or ""), "result": "refused",
                "detail": ""}
        out.append(line)
        try:
            if folder_name in seen:
                raise Refused("a second published course names the same folder")
            seen.add(folder_name)
            files = files_for(course, pictures)
        except Refused as exc:
            line["detail"] = str(exc)
            continue
        folder = root / folder_name
        before = _existing(folder)
        new_rev = str(course.get("revision") or _revision_of(files))
        if not before:
            line.update(result="new", detail=f"revision {new_rev}")
        elif before == files:
            line.update(result="same", detail=f"revision {new_rev}")
            continue
        else:
            gone = sorted(set(before) - set(files))
            line.update(result="changed", detail=f"revision {_revision_of(before)} → {new_rev}"
                        + (f"; removes {', '.join(gone)}" if gone else ""))
        if write:
            for rel in set(before) - set(files):
                (folder / rel).unlink()
            _write_files(folder, files)
            pics = folder / "pictures"
            if pics.is_dir() and not any(pics.iterdir()):
                pics.rmdir()
    for meta in sorted(root.glob("*/course.yaml")):
        name = meta.parent.name
        if name in seen or name in central_courses.TEST_COURSES:
            continue
        out.append({"folder": name, "id": "", "result": "not published",
                    "detail": "the central system does not publish it; left as it is"})
    return out


def report(lines: list[dict[str, Any]], write: bool, out: TextIO) -> int:
    for line in lines:
        text = f"{line['folder']}: {line['result']}"
        if line["detail"]:
            text += f" ({line['detail']})"
        print(text, file=out)
    counts = Counter(line["result"] for line in lines)
    summary = ", ".join(f"{counts[k]} {k}" for k in
                        ("new", "changed", "same", "refused", "not published") if counts[k])
    print(f"{len(lines)} courses: {summary or 'none'}."
          + ("" if write else " Dry run: nothing was written; add --write to write training/."),
          file=out)
    return 1 if counts["refused"] else 0


def run(write: bool, url: str, token: str, root: Path = catalog.TRAINING_DIR,
        client: Optional[httpx.Client] = None, out: TextIO = sys.stdout) -> int:
    """The script; tests pass ``client`` (the central application under test)."""
    if not token:
        print(f"No chapter token: set {TOKEN_ENV} in this terminal first. Nothing was read.",
              file=out)
        return 2
    url = url.rstrip("/")
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT_SECONDS)
    try:
        published, pictures = fetch(client, url, token)
    except CannotRun as exc:
        print(f"{exc} Nothing was written.", file=out)
        return 2
    finally:
        if own:
            client.close()
    print(f"The central system at {url} publishes {len(published.get('courses') or [])} courses "
          f"(set version {published.get('version') or '?'}).", file=out)
    return report(export(published, pictures, root, write=write), write, out)


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Write the central system's published courses into "
                                            "training/.")
    p.add_argument("--write", action="store_true",
                   help="Write training/. Without it, a dry run that writes nothing.")
    p.add_argument("--central-url", default=DEFAULT_URL,
                   help=f"The central system's address (default {DEFAULT_URL}).")
    args = p.parse_args(argv)
    return run(args.write, args.central_url, os.environ.get(TOKEN_ENV, "").strip())


if __name__ == "__main__":
    raise SystemExit(main())
