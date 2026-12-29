"""A local copy of Resources with everything on (#158): the application, a
client's link, the public page and *Describe what you need*, for walking from
one to the next before a release.

It joins ``assistant_preview.py`` (which holds the client's link too) and
``public_resources_preview.py``. Everything is made up, Claude is a stand-in,
no email is sent, and nothing here touches a live system.

Start it (from the repository root)::

    uv run python scripts/dev/resources_all_preview.py

and open the address it prints. Its first page lists the cases of the link and
of the assistant; the public page is at ``/resources/public/``.
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

import assistant_preview as assistant  # noqa: E402
import public_resources_preview as public  # noqa: E402

PORT = 9211
_build = assistant.build


def build(port: int):
    os.environ.update({"RESOURCES_PUBLIC_PAGE": "true", "ORGANIZATION_WEBSITE_URL": "https://www.riversidementors.example"})
    made = _build(port)
    from central import store as central_store
    from central.resources import store as resource_store

    asyncio.run(public.seed(resource_store._override, made[3], next(iter(central_store._override.rows))))
    return made


if __name__ == "__main__":
    assistant.PORT, assistant.build = PORT, build
    assistant.main()
