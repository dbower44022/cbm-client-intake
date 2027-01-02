"""No test leaves its signed-in person behind for the tests after it."""

from __future__ import annotations

import sys

from fastapi.testclient import TestClient

from assignments import auth
from core.app import create_app
from forms import info_request


def test_building_the_application_while_signed_in_as_somebody_leaves_nothing_behind(monkeypatch):
    real = auth.current_user
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    with monkeypatch.context() as patched:
        patched.setattr("assignments.auth.current_user", lambda request: {"userId": "u"})
        with TestClient(create_app([info_request.SPEC])):
            pass
    keeping = {name: vars(module)["current_user"] for name, module in list(sys.modules.items())
               if name.endswith(("router", "myevents", "member")) and "current_user" in vars(module)}
    assert "portal.terms_router" in keeping
    assert [name for name, held in keeping.items() if held is not real] == []
