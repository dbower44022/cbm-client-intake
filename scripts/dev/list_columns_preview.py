"""A local copy of a list's own columns: choosing them in Edit list, and the members page (#141, task 5).

The copy of ``list_builder_preview.py`` (the real Marketing Management page
and the REAL list code over an invented CRM, its queries run on an in-memory
database), with more invented leads, lists that are already run and counted,
and links to the members page. Nothing here touches a live system, and
everything is forgotten when it stops.

Start it (from the repository root)::

    uv run python scripts/dev/list_columns_preview.py

It prints its links; ``/lists-preview`` lists them too. On a link to
``/campaigns/``:

- ``?query=off``  the switch "Campaign list query" off: no Columns button, and
  the members page with its twelve columns and today's limits
- ``?query=on``   on again (the default)
- ``?ui=off`` / ``?ui=on``  the shared look, pop-ups and grids off or on

``--leads N`` sets how many invented leads the big list holds (6,000).
"""
from __future__ import annotations

import argparse
import asyncio
import functools
import importlib.util
import random
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import uvicorn

_spec = importlib.util.spec_from_file_location("list_builder_preview", Path(__file__).with_name("list_builder_preview.py"))
lb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lb)

PORT = 9054
LEADS = {"n": 6000}
# As in a real CRM: a person's name is not stored, the first and last name are.
for _person in ("Contact", "User"):
    lb.ENTITIES[_person]["fields"]["name"] = {"type": "personName"}
lb.ENTITIES["Account"]["fields"]["cYearFounded"]["disableFormatting"] = True
_world, _saved_lists = lb.world, lb.saved_lists


@functools.lru_cache(maxsize=4096)
def _pattern(pattern: str, escape: str) -> re.Pattern:
    out, taken = "", False
    for ch in lb.lists_mod.audience_sql._folded(pattern):
        if not taken and ch == escape:
            taken = True
            continue
        out += re.escape(ch) if taken or ch not in "%_" else ".*" if ch == "%" else "."
        taken = False
    return re.compile(out, re.DOTALL)


def _like(pattern: str | None, value: str | None, escape: str = "\\") -> int | None:
    if pattern is None or value is None:
        return None
    return int(bool(_pattern(pattern, escape).fullmatch(lb.lists_mod.audience_sql._folded(value))))


def world() -> SimpleNamespace:
    """The builder's world, and enough leads for a list of several thousand."""
    w, rnd = _world(), random.Random(5)
    # The CRM's database finds "Café" for "cafe"; SQLite's own LIKE does not.
    w.db.sql.create_function("like", 2, _like, deterministic=True)
    w.db.sql.create_function("like", 3, _like, deterministic=True)
    now = datetime.now(timezone.utc)
    stamp = lambda days: (now - timedelta(days=days, minutes=rnd.randint(0, 1400))).strftime("%Y-%m-%d %H:%M:%S")  # noqa: E731
    accounts = [r[0] for r in w.db.sql.execute("SELECT id FROM account")]
    streets = ["Lake", "Main", "Detroit", "Euclid", "Pearl", "Madison"]
    for i in range(LEADS["n"]):
        rid, (city, code) = f"bulk{i:09d}", rnd.choice(lb.CITIES)
        name = f"{rnd.choice(['Lake', 'North', 'Café', 'River', 'Corner', 'Bright'])} {rnd.choice(['Print', 'Tailors', 'Garage', 'Deli', 'Studio', 'Supply'])} {i + 1}"
        f = dict(name=name, businessName=name, firstName="Alex", lastName=rnd.choice(["Stone", "Reed", "Vance"]), leadStatus=rnd.choice(["Unqualified", "Qualified", ""]),
                 leadSource="State filing", industry=rnd.choice(lb.INDUSTRY), mailingAddressStreet=f"{rnd.randint(1, 999)} {rnd.choice(streets)} Ave",
                 mailingAddressCity=city, mailingAddressPostalCode=code, importBatch="County register", fitScore=rnd.choice([None, *range(0, 101)]),
                 isHomeBased=rnd.random() < .4, createdAt=stamp(rnd.randint(0, 500)), modifiedAt=stamp(rnd.randint(0, 120)),
                 notes=rnd.choice(["", "Asked for a call in the spring.", "Met at the chamber breakfast. Wants help with pricing, hiring a first employee and finding a second location before the lease ends; call after 3 PM."]))
        company = rnd.choice(accounts) if i % 3 == 0 else None
        w.db.record("CProspect", rid, **f, promotedCompany=company)
        email = f"owner{i + 1}@example.com" if i % 2 else None
        if email:
            w.db.email("CProspect", rid, email)
        w.crm.add("CProspect", {"id": rid, **f, "email": email, "promotedCompanyId": company})
    return w


async def saved_lists(w: SimpleNamespace) -> dict[str, str]:
    out, au, rnd = await _saved_lists(w), lb.lists_mod.audience, random.Random(9)
    group = lambda kind, *conds: {"kind": "match", "type": kind, "conditions": list(conds)}  # noqa: E731
    wanted = {
        "big": ("Every lead on file", "Several thousand people, with the standard columns.", [group("lead", lb.c("leadSource", "in", ["State filing"]))], None),
        "own": ("Leads to call, with columns of its own", "Its columns were chosen for calling.", [group("lead", lb.c("leadSource", "in", ["State filing"]))],
                ["name", "lead:industry", "lead:fitScore", "city", "phone", "email", "lead:promotedCompany", "lead:promotedCompany.cYearFounded", "lead:isHomeBased", "lead:createdAt", "lead:notes"]),
        "mixed": ("Leads, contacts, clients and funders together", "Four kinds of member on one list.",
                  [group("lead", lb.c("leadStatus", "in", ["Qualified"]), lb.c("mailingAddressCity", "equals", "Lakewood"), lb.c("importBatch", "contains", "filings")),
                   group("contact", lb.c("cContactType", "anyOf", ["Client"])), group("client", lb.c("engagementStatus", "in", ["Active"])), group("funder", lb.c("totalContribution", "atLeast", 1))],
                  ["name", "type", "company", "email", "contact:cContactType", "client:mentorProfile", "client:engagementStartDate", "funder:totalContribution", "broughtInBy"]),
    }
    for key, (name, notes, include, columns) in wanted.items():
        row = await w.store.create_list(name=name, notes=notes, kind="dynamic", recipe=au.normalise_recipe({"include": include, "exclude": []}), actor="Pat Rivera")
        out[key] = row["id"]
        if columns:
            await w.store.set_list_columns(row["id"], columns, "Pat Rivera")
    cat = await au.catalogue(w.crm, lb.engine_tests.on())
    for key in (*wanted, "flat"):
        row = await w.store.get_list(out[key])
        recipe = au.normalise_recipe(row["recipe"])
        got = await au.run_recipe(w.crm, recipe, cat, store=w.store)
        await w.store.replace_recipe_members(out[key], got["keys"], run={"total": got["total"], "version": 1, "include": recipe["include"]}, actor="Pat Rivera")
        reach = {k: "".join(x for x, odds in (("e", .6), ("t", .2), ("p", .9)) if rnd.random() < odds) for k in got["keys"]}
        n = lambda x: sum(x in v for v in reach.values())  # noqa: E731
        await w.store.record_counts(out[key], {"people": len(reach), "email": n("e"), "text": n("t"), "postcard": n("p"), "notReachable": sum(not v for v in reach.values())}, reach)
    await w.store.hand_add_many(out["static"], ["lead:" + r[0] for r in w.db.sql.execute("SELECT id FROM c_prospect LIMIT 2600")], "Pat Rivera")
    return out


def build():
    ids: dict[str, str] = {}

    async def keep(w):
        ids.update(await saved_lists(w))
        return ids
    crm_query = lb.crm_db.query

    def loaded():
        w = world()
        lb.crm_db.query = w.db.query        # the lists are run before the page is served
        return w
    lb.world, lb.saved_lists = loaded, keep
    try:
        app, _links = lb.build()
    finally:
        lb.world, lb.saved_lists = _world, _saved_lists
        assert lb.crm_db.query is not crm_query
    edit, view = (lambda k: f"/campaigns/#lists?list={ids[k]}&edit=1"), (lambda k: f"/campaigns/lists/{ids[k]}/members")
    links = [
        (edit("big"), "1. Edit list: press Columns, beside View members"),
        (view("big"), "2. Members, the standard columns, several thousand people"),
        (view("own"), "3. Members of a list with columns of its own"),
        (edit("own"), "4. Edit list for that list: change its columns"),
        (view("mixed"), "5. Members of four kinds on one list"),
        (edit("static"), "6. A static list of 2,600 people: its members sort and search by name"),
        (f"/campaigns/?query=off#lists?list={ids['own']}&edit=1", "The switch off (stays off until the last link here is opened): no Columns button; then open links 2 and 3"),
        (f"/campaigns/?query=on#lists?list={ids['own']}&edit=1", "The switch on again"),
    ]

    from fastapi.responses import HTMLResponse
    app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != "/lists-preview"]
    rows = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in links)

    def index():
        return HTMLResponse("<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><title>A list's own columns</title>"
                            "<style>body{font:16px/1.6 system-ui,sans-serif;margin:2rem}</style></head><body><h1>A list's own columns</h1>"
                            f"<ul>{rows}</ul><p>Invented records only. Everything is forgotten when this copy stops.</p></body></html>")
    app.add_api_route("/lists-preview", index)
    app.router.routes.insert(0, app.router.routes.pop())      # before the pages mounted at /
    return app, links, ids


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--leads", type=int, default=LEADS["n"])
    parser.add_argument("--fast", action="store_true", help="answer at once, without the CRM's own delay")
    args = parser.parse_args()
    LEADS["n"] = args.leads
    lb.FLAGS["slow"] = False
    app, links, _ids = build()
    lb.FLAGS["slow"] = not args.fast
    print(f"A list's own columns:\n  http://localhost:{args.port}/lists-preview")
    for url, words in links:
        print(f"  http://localhost:{args.port}{url}   {words}")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
