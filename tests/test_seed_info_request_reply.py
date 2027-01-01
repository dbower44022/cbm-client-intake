"""The ready-made answer to an information request (#157): created once, never changed."""
from __future__ import annotations

import asyncio

from scripts import seed_info_request_reply as s


class Crm:
    def __init__(self, rows=()):
        self.rows = list(rows)

    async def list(self, entity, *, where, select, max_size):
        return {"list": [r for r in self.rows if r["name"] == where[0]["value"]]}

    async def create(self, entity, payload):
        assert entity == "EmailTemplate"
        self.rows.append({"id": "t1", **payload})
        return self.rows[-1]

    async def get(self, entity, record_id, select=None):
        return self.rows[-1]


def test_dry_run_changes_nothing_and_shows_the_words():
    crm = Crm()
    out = asyncio.run(s.seed(crm, apply=False))
    assert crm.rows == [] and "would create" in out and s.SUBJECT in out


def test_apply_makes_it_once_under_the_name_submission_admin_looks_for():
    crm = Crm()
    assert "created" in asyncio.run(s.seed(crm, apply=True))
    assert crm.rows[0]["name"] == "InfoRequestReply" and "{{" not in crm.rows[0]["body"]
    assert "untouched" in asyncio.run(s.seed(crm, apply=True)) and len(crm.rows) == 1


def test_the_chapters_own_wording_stays():
    crm = Crm([{"id": "x", "name": "InfoRequestReply", "body": "ours"}])
    asyncio.run(s.seed(crm, apply=True))
    assert crm.rows == [{"id": "x", "name": "InfoRequestReply", "body": "ours"}]
