"""User Administration phase 4: the account health report (plan § 6.4)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request
from users import health

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class CRM:
    def __init__(self):
        self.users = {
            "a": {"id": "a", "name": "Ann Fine", "userName": "ann", "type": "regular", "isActive": True,
                  "teamsIds": ["t"], "createdAt": "2026-01-01 00:00:00"},
            "b": {"id": "b", "name": "Bob Noteam", "userName": "bob", "type": "regular", "isActive": True,
                  "teamsIds": [], "createdAt": "2026-01-01 00:00:00"},
            "c": {"id": "c", "name": "Cat Idle", "userName": "cat", "type": "regular", "isActive": True,
                  "teamsIds": ["t"], "createdAt": "2026-01-01 00:00:00"},
            "d": {"id": "d", "name": "Dee Left", "userName": "dee", "type": "regular", "isActive": True,
                  "teamsIds": ["t"], "createdAt": "2026-01-01 00:00:00"},
            "e": {"id": "e", "name": "Eve New", "userName": "eve", "type": "regular", "isActive": True,
                  "teamsIds": ["t"], "createdAt": "2026-11-01 00:00:00"},
            "f": {"id": "f", "name": "Fay Fresh", "userName": "fay", "type": "regular", "isActive": True,
                  "teamsIds": ["t"], "createdAt": "2026-12-01 00:00:00"},
            "g": {"id": "g", "name": "Admin", "userName": "admin", "type": "admin", "isActive": True,
                  "teamsIds": [], "createdAt": "2025-01-01 00:00:00"},
            "h": {"id": "h", "name": "Old Token", "userName": "hal", "type": "regular", "isActive": True,
                  "teamsIds": ["t"], "createdAt": "2025-01-01 00:00:00"},
            "api": {"id": "api", "name": "API", "userName": "api", "type": "api", "isActive": True,
                    "teamsIds": []},
        }
        self.last = {"a": "2026-12-03 10:00:00", "b": "2026-12-03 10:00:00",
                     "c": "2026-06-01 10:00:00", "d": "2026-12-01 10:00:00",
                     "g": "2026-12-04 09:00:00"}
        # h's token is gone, but the sign-in log has it; e and f never signed in.
        self.log = {"h": "2026-11-20 08:00:00"}
        self.profiles = [
            {"id": "p1", "name": "Dee Left", "mentorStatus": "Resigned", "assignedUserId": "d"},
            {"id": "p2", "name": "Ann Fine", "mentorStatus": "Active", "assignedUserId": "a",
             "departureDate": "2027-01-31"},
        ]
        self.log_fails = False

    async def list(self, entity, *, select=None, max_size=50, offset=0, where=None, **kw):
        assert max_size <= 200
        if entity == "User":
            rows = list(self.users.values())
        elif entity == "CMentorProfile":
            rows = self.profiles
        elif entity == "AuthLogRecord":
            if self.log_fails:
                raise EspoError("403 forbidden")
            uid = where[0]["value"]
            assert where[1] == {"type": "isFalse", "attribute": "isDenied"}
            rows = [{"id": "x", "createdAt": self.log[uid]}] if uid in self.log else []
        else:
            raise AssertionError(entity)
        return {"list": rows[offset:offset + max_size]}

    async def get(self, entity, rid, select=None):
        return {"id": rid, "lastAccess": self.last.get(rid)}


def _report(crm):
    return asyncio.run(health.report(crm, now=NOW))


def _ids(rep):
    return {s["key"]: [r["id"] for r in s["rows"]] for s in rep["sections"]}


def test_the_five_sections():
    rep = _report(CRM())
    got = _ids(rep)
    assert got["noTeam"] == ["b"]  # an administrator needs no team
    assert got["admins"] == ["g"]
    assert got["idle"] == ["c"]
    assert got["left"] == ["d"]
    assert got["neverSignedIn"] == ["e"]  # f is under 14 days old
    assert rep["checked"] == 8  # the API account is left out
    assert rep["notes"] == []


def test_a_purged_token_falls_back_to_the_sign_in_log():
    rep = _report(CRM())
    hal = [r for s in rep["sections"] for r in s["rows"] if r["id"] == "h"]
    assert hal == []  # signed in 14 days ago: not idle, not never


def test_an_unreadable_log_is_never_called_never_signed_in():
    crm = CRM()
    crm.log_fails = True
    rep = _report(crm)
    got = _ids(rep)
    assert got["neverSignedIn"] == [] and "h" not in got["idle"]
    assert any("could not be read" in n for n in rep["notes"])


def test_a_departure_date_in_the_past_counts_as_left():
    crm = CRM()
    crm.profiles[1]["departureDate"] = "2026-11-30"
    assert set(_ids(_report(crm))["left"]) == {"a", "d"}


_ADMIN = {"userId": "u9", "userName": "s", "name": "S", "isAdmin": True, "token": "t"}


def _app(monkeypatch, user, crm, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("users.router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("users.router.client_for", lambda settings, u: crm)
    return create_app([info_request.SPEC])


def test_the_endpoint_is_for_administrators_behind_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, _ADMIN, CRM())) as c:
        assert c.get("/users/api/health").status_code == 404
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, {**_ADMIN, "isAdmin": False}, CRM(), USER_ADMIN="true")) as c:
        assert c.get("/users/api/health").status_code == 403
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, _ADMIN, CRM(), USER_ADMIN="true")) as c:
        body = c.get("/users/api/health").json()
    assert [s["key"] for s in body["sections"]] == ["noTeam", "admins", "idle", "left", "neverSignedIn"]


def test_the_page_follows_the_conventions():
    html = (ROOT / "users" / "frontend" / "health.html").read_text()
    assert html.index("/shared/busy.js") < html.index("/shared/textsize.js") < html.index("health.js")
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    # The accounts list declares the page in its Other Actions (UI-31, GS10).
    app = (ROOT / "users" / "frontend" / "app.js").read_text()
    assert '{ label: "Account health", run: function () { location.href = "/users/health.html"; } }' in app


def test_each_row_says_whether_it_is_a_person():
    """Doug, 12-04-26, stop 4 step 2.2: bma.provision and crm.config are
    administrators but not people."""
    from users.health import KIND_BUILT_IN, KIND_PERSON, KIND_PROGRAM, KIND_PROVISIONING, kind_of

    assert kind_of({"userName": "BMA.Provision"}, "bma.provision") == KIND_PROVISIONING
    assert kind_of({"userName": "crm.config"}, "bma.provision") == KIND_PROGRAM
    assert kind_of({"userName": "admin"}, "bma.provision") == KIND_BUILT_IN
    assert kind_of({"userName": "joe@bma.test", "emailAddress": "joe@bma.test"}) == KIND_PERSON
    assert kind_of({"userName": "sue", "cLinkedContactId": "c1"}) == KIND_PERSON
