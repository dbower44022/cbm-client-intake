"""A local copy of the central system's Courses tab (prds/145-course-editor-plan.md,
task 5), for checking the course editor and the approval screen on screen.

It runs the real application with ``CENTRAL_SERVICES`` and ``CENTRAL_COURSES``
on, its stores in memory (``tests/central_fakes``), the repository's courses
copied in by the real import, and one enrolled chapter. No database, no CRM,
no sign-in, no central system: nothing here touches a live system, and
everything is forgotten when it stops.

Two people, each opened by a link that sets the central session directly
(the hand-off of CS7 is skipped):

- ``/central/dev/as/trainer``: Pat Trainer, Trainer.
- ``/central/dev/as/approver``: Ann Approver, Course approver.

Start it (from the repository root)::

    uv run python scripts/dev/course_editor_preview.py

It prints its links.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import Request  # noqa: E402  (module level: the route's annotation is read from here)

PORT = 9063
PEOPLE = {"trainer": ("u-pat", "pat.trainer", "Pat Trainer", ["trainer"]),
          "approver": ("u-ann", "ann.approver", "Ann Approver", ["course_approver"])}


def build():
    # The UI switches on, as the Association's system has them.
    os.environ.update(SESSION_SECRET="local-preview-only", CENTRAL_SERVICES="true", CENTRAL_COURSES="true",
                      ORGANIZATION_NAME="Riverside Business Mentors", ORGANIZATION_ABBREVIATION="RBM",
                      UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true", UI_GRIDS="true",
                      # The central system alone, as bma-central runs: the header reads the central session.
                      CENTRAL_ONLY="true")
    from fastapi.responses import RedirectResponse

    from central import access, service
    from central import store as central_store
    from central.courses import service as courses
    from central.courses import store as course_store_mod
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from tests.central_fakes import MemoryChapterStore, MemoryCourseStore, MemoryPeopleStore

    get_settings.cache_clear()
    chapters, people, store = MemoryChapterStore(), MemoryPeopleStore(), MemoryCourseStore()
    central_store.use(chapters)
    central_store.use_people(people)
    course_store_mod.use(store)

    async def seed():
        c = await service.add_chapter(chapters, {"name": "Riverside Business Mentors", "abbreviation": "RBM"}, "Ada")
        _, code, _ = await service.issue_code(chapters, c["id"], "Ada")
        await service.enroll(chapters, {"code": code}, {})
        # An administrator is listed, so the page does not offer to claim the role.
        await people.seen(c["id"], "u-ada", "ada.admin", "Ada Admin", "ada.admin@example.org")
        await people.set_roles(c["id"], "u-ada", ["administrator"], by="Ada")
        for uid, user, name, roles in PEOPLE.values():
            await people.seen(c["id"], uid, user, name, f"{user}@example.org")
            await people.set_roles(c["id"], uid, roles, by="Ada")
        await courses.import_courses(store, apply=True, actor="The deployment's console")
        return c

    chapter = asyncio.run(seed())
    app = create_app([info_request.SPEC])

    @app.get("/central/dev/as/{who}")
    async def dev_as(who: str, request: Request):
        uid, user, name, _ = PEOPLE[who]
        now = time.time()
        request.session[access.SESSION_KEY] = {
            "chapterId": chapter["id"], "userId": uid, "userName": user, "name": name,
            "email": f"{user}@example.org", "chapterName": chapter["name"], "signedInAt": now,
            "endsAt": now + 8 * 3600}
        return RedirectResponse(f"/central/?view=courses{'&' + request.url.query if request.url.query else ''}",
                                status_code=303)

    # Ahead of the static mount at /central, which would answer first.
    app.router.routes.insert(0, app.router.routes.pop())
    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    app = build()
    base = f"http://127.0.0.1:{args.port}"
    print(f"Trainer:  {base}/central/dev/as/trainer")
    print(f"Approver: {base}/central/dev/as/approver")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
