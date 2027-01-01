"""What the tests of a defect's verification and repair share (#170): the
central system with the switch on, four people, and the program with its key.
Every report, person and company is invented. Not a test file."""

from __future__ import annotations

import base64
import uuid
from datetime import datetime, timezone
from typing import Any

from central import store as central_store
from central.repairs import service
from central.repairs import store as repair_store
from tests.central_fakes import MemoryReportStore
from tests.test_central_signin import DOUG, MARK, World, run

API = "/central/api/repairs"
SUE = {"userId": "u-sue", "userName": "sue.support", "name": "Sue Support", "email": "sue@example.org"}
DEV = {"userId": "u-dev", "userName": "dev.eloper", "name": "Devon Eloper", "email": "devon@example.org"}
#: A 1 by 1 PNG.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
SHOT = "data:image/png;base64," + base64.b64encode(PNG).decode()

PLAN = {"first": ["It changes who can save."], "cause": "The list asks for too many rows.",
        "files": [{"path": "sessions/service.py", "why": "It asks."}], "notice": "Nothing.",
        "test": "A list of 201 fails today.", "risks": "Every picker uses it.", "cost": 6.5}
FOUND = {"result": "reproduced", "did": "Opened the list.", "saw": "It was empty.", "confidence": "verified", "plan": PLAN,
         "testedVersion": "0.525.1", "suggestedStatus": "confirmed", "testRecords": ["Test AB12, a session"]}


def repair(commit: str = "a" * 40, **more: Any) -> dict[str, Any]:
    return {"branch": "fix/list", "commit": commit, "patch": "diff --git a/x b/x\n-<b>1</b>\n+2\n", "changed": "The list pages.",
            "files": [{"path": "sessions/service.py"}, {"path": "tests/test_x.py"}], "commits": ["fix(sessions): page the list"],
            "notice": "Nothing.", "test": {"name": "test_x", "before": "AssertionError: empty", "after": "1 passed"},
            "suite": {"passed": 9000, "failed": 0, "skipped": 12}, "reproduction": "The list shows its rows.",
            "confidence": "verified", "pictures": [{"moment": "before", "label": "Empty", "data": SHOT},
                                                   {"moment": "after", "label": "Full", "data": SHOT}], **more}


class Shop(World):
    """Sue is the support team; Devon a Developer on the committee; Doug an
    administrator; Mark a Developer with no other role, and the reporter."""

    def __init__(self, monkeypatch):
        monkeypatch.setenv("DEFECT_VERIFICATION", "true")
        super().__init__(monkeypatch)
        self.defects, self.reports = repair_store.MemoryDefectStore(), MemoryReportStore()
        repair_store.use(self.defects)
        central_store.use_reports(self.reports)
        self.seats = {w["userId"]: self.browser(w) for w in (SUE, DEV, DOUG, MARK)}
        for who, roles in ((SUE, ["support"]), (DEV, ["committee", "developer"]), (DOUG, ["administrator"]), (MARK, ["developer"])):
            self.role(who, roles)
        self.key = run(service.issue_key(self.defects, self.people))
        self.program = self.browser()

    def role(self, who, roles):
        run(self.people.set_roles(self.chapter_id, who["userId"], roles, by="Ada"))

    # --- reports ---

    def file(self, kind: str = "problem", title: str = "The list is empty", status: str = "new", **more) -> dict[str, Any]:
        """A report as a chapter sends it."""
        from core.crypto import SecretCipher
        from tests.test_central_signin import KEY

        token = SecretCipher(KEY).decrypt(self.link.row["token"])
        body = {"reportId": str(uuid.uuid4()), "kind": kind, "title": title, "happened": "It was empty for Jane Doe.",
                "reporter": {"userId": "u-mark", "userName": "mark.marketing", "name": "Mark Marketing",
                             "email": "mark.marketing@example.org"},
                "context": {"app": "Client Management", "version": "0.525.1"}, "screenshot": SHOT, **more}
        r = self.program.post("/central/api/v1/reports", json=body, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, r.text
        self.answer = r.json()
        row = next(x for x in self.reports.rows.values() if x["reference"] == self.answer["reference"])
        row["status"] = status
        return row

    def status(self, row, status):
        self.reports.rows[row["id"]]["status"] = status

    # --- the program ---

    def ask(self, path: str, body: dict | None = None, status: int = 200, key: str | None = None, raw: bool = False):
        r = self.program.post(API + path, json=body or {}, headers={"Authorization": f"Bearer {key or self.key}"})
        assert r.status_code == status, r.text
        return r if raw else r.json() if status == 200 else r.json()["detail"]

    def take(self):
        return self.ask("/work")["work"]

    def tell(self, work, what: str, body: dict, status: int = 200, cost: float = 1.0):
        return self.ask(f"/runs/{work['runId']}/{what}", {"lease": work["lease"], "cost": cost, **body}, status)

    def planned(self, status: str = "confirmed") -> dict[str, Any]:
        row = self.file(status=status)
        self.tell(self.take(), "findings", FOUND)
        return row

    # --- people ---

    def call(self, who, method: str, path: str, body: dict | None = None, status: int = 200, raw: bool = False):
        r = self.seats[who["userId"]].request(method, API + path, json=body)
        assert r.status_code == status, r.text
        return r if raw else r.json() if status == 200 else r.json()["detail"]

    def view(self, row, who=SUE):
        return self.call(who, "GET", f"/reports/{row['id']}")

    def act(self, who, row, what: str, status: int = 200, **body):
        return self.call(who, "POST", f"/reports/{row['id']}/{what}", body, status)


def at(day: int, hour: int = 12, month: int = 1) -> datetime:
    return datetime(2027, month, day, hour, tzinfo=timezone.utc)
