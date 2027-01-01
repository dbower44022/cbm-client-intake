"""Write the released shared email templates into the repository
(prds/179-review-email-templates-plan.md, task 5; RT8), as
``scripts/export_courses_from_central.py`` does the courses.

Run at each release by the coordinator, from the repository's folder, dry run
first:

    uv run python scripts/export_templates_from_central.py            # dry run: writes nothing
    uv run python scripts/export_templates_from_central.py --write    # writes the file

It asks the production central system over the chapter API (1.8,
``email_templates``), with the chapter token in ``CENTRAL_CHAPTER_TOKEN``, which
is never printed, and writes ``comms/released_templates.json``: the subject and
body of each released template that the program holds a wording of (the event
emails and the resources link). Every other shared template reaches a chapter
only through its connection, so it is named and not written. A template that is
no longer released keeps the wording written last. One whose wording would
break its feature is refused.

Exit 0 when every one could be written, 1 when one was refused, 2 when the
script cannot run.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Optional, TextIO

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx  # noqa: E402

from comms import released_templates, template_editor  # noqa: E402
from events.email_templates import NAMES  # noqa: E402
from resources import client_link  # noqa: E402
from scripts.export_courses_from_central import DEFAULT_URL, TIMEOUT_SECONDS, TOKEN_ENV, CannotRun, _ask  # noqa: E402

HELD = (*NAMES, client_link.TEMPLATE)


def problem(t: dict[str, Any]) -> str:
    """Why this wording cannot be carried, or ``""``."""
    try:
        template_editor._check_content(t["subject"], t["body"])
    except template_editor.EditorError as exc:
        return str(exc).replace("\n", " ")
    if t["name"] == client_link.TEMPLATE and f"[[{client_link.LINK_TOKEN}]]" not in t["body"]:
        return f"it does not hold [[{client_link.LINK_TOKEN}]], where the client's link goes"
    return ""


def run(client: httpx.Client, url: str, token: str, *, write: bool, path: Path = released_templates.PATH,
        out: TextIO = sys.stdout) -> int:
    got = _ask(client, url, "email_templates", token).get("templates")
    if not isinstance(got, list):
        raise CannotRun("The central system's answer carries no templates.")
    held: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    after, refused = dict(held), 0
    for t in sorted(got, key=lambda t: t["name"]):
        name = t["name"]
        if name not in HELD:
            print(f"{name}: not carried, chapters receive it over their connection", file=out)
            continue
        why = problem(t)
        if why:
            refused += 1
            print(f"{name}: refused ({why})", file=out)
            continue
        after[name] = {"subject": t["subject"], "body": template_editor.clean_body(t["body"]), "revision": t["revision"]}
        was = (held.get(name) or {}).get("revision")
        said = "same" if after[name] == held.get(name) else f"changed, revision {was} to {t['revision']}" if was else "new"
        print(f"{name}: {said}", file=out)
    if write and after != held:
        path.write_text(json.dumps(after, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("Written." if write and after != held else "Nothing to write." if after == held else
          "Dry run: nothing was written; add --write to write the file.", file=out)
    return 1 if refused else 0


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Write the released shared email templates into the repository.")
    p.add_argument("--write", action="store_true", help="Write the file. Without it, a dry run.")
    p.add_argument("--central-url", default=DEFAULT_URL)
    args = p.parse_args(argv)
    token = os.environ.get(TOKEN_ENV, "").strip()
    try:
        if not token:
            raise CannotRun(f"Set {TOKEN_ENV} to the chapter token first.")
        with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
            return run(client, args.central_url.rstrip("/"), token, write=args.write)
    except CannotRun as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
