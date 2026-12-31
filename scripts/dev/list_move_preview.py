"""A local copy of Edit list's Move button (#141, 141.10).

The copy of ``list_columns_preview.py`` (the real Marketing Management page and
the REAL list code over an invented CRM), with lists made to move conditions
in. Nothing here touches a live system, and everything is forgotten when it
stops.

Start it (from the repository root)::

    uv run python scripts/dev/list_move_preview.py

It prints its links; ``/lists-preview`` lists them too.
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

import uvicorn

_spec = importlib.util.spec_from_file_location("list_columns_preview", Path(__file__).with_name("list_columns_preview.py"))
lc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lc)
lb = lc.lb

PORT = 9055


async def move_lists(w) -> dict[str, str]:
    """Lists to move conditions in: one simple, one with two groups of leads
    and one of contacts, and one whose sets stand as deep as they can."""
    au, c, out = lb.lists_mod.audience, lb.c, {}
    lead = lambda tree: {"kind": "match", "type": "lead", "conditions": [], "tree": tree}  # noqa: E731
    akron, parma = c("mailingAddressCity", "equals", "Lakewood"), c("mailingAddressCity", "equals", "Parma")
    status = c("leadStatus", "in", ["Qualified", "Unqualified"])
    deep: dict = {"any": [c("mailingAddressCity", "equals", "Euclid"), c("fitScore", "atLeast", 50)]}
    for i in range(18):
        deep = {("all" if i % 2 == 0 else "any"): [c("fitScore", "atLeast", i), deep]}
    wanted = {
        "simple": ("Leads in Lakewood or Parma", "Parma stands outside the set it belongs in.",
                   [lead({"all": [status, parma, {"any": [akron, c("mailingAddressCity", "equals", "Cleveland")]}]})], []),
        "groups": ("Leads and contacts, less a few", "Two groups of leads, one of contacts, and one under Leave out.",
                   [lead({"all": [status, {"any": [akron, c("industry", "in", ["Retail", "Food and drink"])]}]}), lead({"all": [c("fitScore", "atLeast", 80)]}),
                    {"kind": "match", "type": "contact", "conditions": [c("cContactType", "anyOf", ["Client"])]}],
                   [lead({"all": [c("isHomeBased", "isTrue"), c("createdAt", "olderDays", 365)]})]),
        "deep": ("Sets as deep as they go", "Twenty sets inside one another.",
                 [lead({"all": [{"any": [parma, akron]}, deep]})], []),
    }
    for key, (name, notes, include, exclude) in wanted.items():
        row = await w.store.create_list(name=name, notes=notes, kind="dynamic", actor="Pat Rivera",
                                        recipe=au.normalise_recipe({"include": include, "exclude": exclude}))
        out[key] = row["id"]
    return out


def build():
    ids: dict[str, str] = {}
    saved = lc._saved_lists

    async def both(w):
        ids.update(await move_lists(w))
        return await saved(w)
    lc._saved_lists = both
    try:
        app, _links, others = lc.build()
    finally:
        lc._saved_lists = saved
    edit = lambda rid: f"/campaigns/#lists?list={rid}&edit=1"  # noqa: E731
    links = [
        (edit(ids["simple"]), "1. Move \"City is Parma\" into the \"Any of\" set"),
        (edit(ids["groups"]), "2. Move between groups; the group of contacts says why it cannot"),
        (edit(ids["deep"]), "3. Twenty sets inside one another"),
        (edit(others["static"]), "4. A static list: Add people, By conditions, has the same button"),
        (f"/campaigns/?query=off#lists?list={others['flat']}&edit=1", "The switch off: no Move button (stays off until the last link is opened)"),
        (f"/campaigns/?query=on#lists?list={ids['simple']}&edit=1", "The switch on again"),
    ]

    from fastapi.responses import HTMLResponse
    app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != "/lists-preview"]
    rows = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in links)

    def index():
        return HTMLResponse("<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>Move a condition</title>"
                            "<style>body{font:16px/1.6 system-ui,sans-serif;margin:2rem}</style></head><body><h1>Move a condition</h1>"
                            f"<ul>{rows}</ul><p>Invented records only. Everything is forgotten when this copy stops.</p></body></html>")
    app.add_api_route("/lists-preview", index)
    app.router.routes.insert(0, app.router.routes.pop())      # before the pages mounted at /
    return app, links


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    lc.LEADS["n"] = 400
    lb.FLAGS["slow"] = False
    app, links = build()
    print(f"Move a condition:\n  http://localhost:{args.port}/lists-preview")
    for url, words in links:
        print(f"  http://localhost:{args.port}{url}   {words}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
