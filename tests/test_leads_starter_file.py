"""The leads course's starter file (#156): what the import makes of it, run through the import's own code
with the training system's one template. The course's steps quote the numbers below."""

from __future__ import annotations

import asyncio
from pathlib import Path

from campaigns import config as cfg
from campaigns import import_templates as tpl
from campaigns import imports
from campaigns.sandbox_demo import DEMO_TEMPLATE
from tests.test_campaign_import_templates import Crm, TemplateStore

FILE = Path(__file__).resolve().parents[1] / "frontend" / "shared" / "training" / "leads-starter.csv"


def run(coro):
    return asyncio.run(coro)


def _file(initials: str) -> dict:
    """The file after the course's Find and Replace, which ignores capitals."""
    text = FILE.read_text(encoding="utf-8").replace("XX", initials).replace("xx", initials)
    return imports.read_file("leads-starter.csv", text)


def _import(store, crm, template, initials, name):
    settings = tpl.plan_settings(template, door=cfg.SOURCE_FILING)
    batch = run(imports.queue_plan(store, name=name, settings=settings, table=_file(initials),
                                   file_sha256="sha-" + name, file_name="leads-starter.csv", created_by="Mark"))
    run(imports.plan_batch_now(crm, store, batch["id"], ladder=True))
    batch = run(store.get_batch(batch["id"]))
    result = run(imports.apply_import(crm, crm, store, batch, user_name="Mark"))
    return run(store.get_batch(batch["id"])), batch["plan"]["counts"], result


def _world():
    store, crm = TemplateStore(), Crm()
    template = run(store.create_template({**DEMO_TEMPLATE}, actor="reset"))
    crm.add(cfg.ACCOUNT, {"name": "Brightline Bakehouse", "billingAddressPostalCode": "44113"})
    return store, crm, template


def test_the_headings_are_the_training_templates_exactly():
    assert _file("JS")["columns"] == DEMO_TEMPLATE["header_signature"]
    assert len(_file("JS")["rows"]) == 5


def test_the_course_step_1_numbers():
    store, crm, template = _world()
    _, counts, result = _import(store, crm, template, "JS", "JS practice leads")
    assert (counts["rows"], counts["create"], counts["alreadyKnown"], counts["qualified"], counts["unqualified"],
            counts["identified"]) == (5, 4, 1, 3, 1, 3)
    leads = {p["businessName"]: p for p in crm.rows[cfg.PROSPECT].values()}
    assert {n: p["leadStatus"] for n, p in leads.items()} == {
        "JS Practice Bakery": "Qualified", "JS Practice Plumbing": "Qualified", "JS Practice Tailors": "Qualified",
        "JS Practice Florist": "Unqualified", "Brightline Bakehouse": "Unqualified"}
    assert leads["Brightline Bakehouse"]["sideExit"] == "Duplicate"
    print(result)


def test_undo_then_the_same_file_again_makes_five_leads_again():
    store, crm, template = _world()
    batch, _, _ = _import(store, crm, template, "JS", "JS practice leads")
    undone = run(imports.undo_import(crm, store, batch, actor="Mark"))
    assert len(undone["deleted"]) == 5 and undone["touched"] == []
    _, counts, _ = _import(store, crm, template, "JS", "JS practice leads again")
    assert counts["create"] + counts["alreadyKnown"] == 5


def test_two_trainees_rows_never_meet():
    store, crm, template = _world()
    _import(store, crm, template, "JS", "JS practice leads")
    _, counts, _ = _import(store, crm, template, "AB", "AB practice leads")
    assert counts["knownRow"] == 0 and counts["create"] + counts["alreadyKnown"] == 5


def test_nothing_in_it_can_reach_anybody():
    for row in _file("JS")["rows"]:
        assert not row["agent_email"] or row["agent_email"].lower().endswith("@bma.test")
        assert not row["web_site"] or row["web_site"].endswith(".example")
