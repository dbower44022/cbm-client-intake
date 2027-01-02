"""Copy today's repository courses into the central system, once
(prds/145-course-editor-plan.md, CE2, task 3).

Run in the central deployment's console (the web component), dry run first:

    .venv/bin/python scripts/import_courses_to_central.py            # dry run: writes nothing
    .venv/bin/python scripts/import_courses_to_central.py --apply    # imports

Each folder under ``training/`` with a ``course.yaml`` becomes a course whose
live revision is its repository text, exactly, with its pictures. The two test
courses (``reminder-test``, ``onboarding-test``) are never copied (D9). A
course the central system already holds is left as it is, so a second run
changes nothing. Every line says what happened to one folder, and the last
line gives the counts, to compare with ``training/``.

Needs the database, ``CENTRAL_SERVICES`` and ``CENTRAL_COURSES``; the dry run
needs only the database. The two switches are read as the running application
reads them: the deployment's environment with the System Settings overrides
(the ``app_setting`` rows) installed over it, by the same
``core.boot_overrides.load_at_boot`` that ``create_app`` calls. When the
stored settings cannot be read, the script says so and goes on with the
environment's values, never the code defaults. The import is recorded in the central system's
history as the deployment's console. Rollout and Doug's go for each step:
``prds/145-course-editor-central-rollout.md``.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from central.bootstrap import CONSOLE, load_stored_settings  # noqa: E402
from central.courses import service  # noqa: E402
from courses.catalog import TRAINING_DIR  # noqa: E402


async def run(apply: bool, root: Path = TRAINING_DIR, out=sys.stdout,
              courses_store=None, people_store=None) -> int:
    """The import; 0 on success, 2 when it cannot run here. Tests pass stores."""
    from core.config import get_settings

    settings = get_settings()
    if courses_store is None:
        from central.courses.store import course_store
        from central.store import people_store as _people

        courses_store, people_store = course_store(settings), _people(settings)
    if courses_store is None:
        print("This deployment has no database (DATABASE_URL is empty), so there is nowhere to "
              "import the courses to.", file=out)
        return 2
    if apply and not (settings.central_services and settings.central_courses):
        print("Central services and its courses must both be switched on here (CENTRAL_SERVICES "
              "and CENTRAL_COURSES, in the environment or at System Settings) before the import. Nothing was written.", file=out)
        return 2
    lines = await service.import_courses(courses_store, root, apply=apply, actor=CONSOLE)
    for line in lines:
        what = f"{line['folder']}: {line['result']}"
        if line["id"]:
            what += f" — {line['id']} revision {line['revision']}, {line['pictures']} pictures"
        if line["reason"]:
            what += f" ({line['reason']})"
        print(what, file=out)
    counts = Counter(line["result"] for line in lines)
    total = len(lines)
    print(f"{total} course folders in training/: " + ", ".join(
        f"{counts[k]} {k}" for k in ("imported", "would import", "held", "left out") if counts[k])
        + ("." if apply else ". Dry run: nothing was written; add --apply to import."), file=out)
    if apply and counts["imported"] and people_store is not None:
        await people_store.add_history({
            "actor_name": CONSOLE, "category": service.CATEGORY, "action": "Import courses",
            "summary": f"Imported {counts['imported']} courses from the repository in the "
                       "deployment's console",
            "details": {"courses": [line["id"] for line in lines if line["result"] == "imported"]}})
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Copy the repository's courses into the central system, once.")
    p.add_argument("--apply", action="store_true", help="Import. Without it, a dry run that writes nothing.")
    args = p.parse_args(argv)
    load_stored_settings()

    async def go() -> int:
        from core.store import dispose_shared_engines

        try:
            return await run(args.apply)
        finally:
            await dispose_shared_engines()

    return asyncio.run(go())


if __name__ == "__main__":
    raise SystemExit(main())
