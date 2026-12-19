"""#115: a funder manager whose CRM role cannot read CSession.

The CRM answers ``Metadata?key=entityDefs.CSession.fields`` with an empty body
for a user who cannot reach CSession, which ``EspoClient.metadata`` reads as
None. The field-definitions endpoint used to crash on it (HTTP 500), and the
record's refused session list was reported as a missing read on the funder
record itself (verified on the Association's web log, 12-18-26).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from core.espo import EspoError
from forms import info_request
from sessions import service

_USER = {"userId": "u1", "userName": "sally", "name": "Sally Sponsor", "isAdmin": True, "token": "tok"}


class _NoSessionMetadata:
    """Every metadata key reads as absent, as for a role with no CSession rights."""

    async def metadata(self, key):
        return None


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _app(monkeypatch, client):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setattr("sessions.router.current_user", lambda request, key=None: _USER)
    monkeypatch.setattr("sessions.router.client_for", lambda settings, user: client)
    get_settings.cache_clear()
    return create_app([info_request.SPEC])


@pytest.mark.asyncio
async def test_field_reads_tolerate_absent_session_metadata():
    client = _NoSessionMetadata()
    assert await service.transcript_field_exists(client) is False
    spec = await service.field_spec_live(client)
    assert spec and all(f["name"] != service.TRANSCRIPT_FIELD for f in spec)
    assert await service.field_options(client) == {}
    assert await service.field_required(client) == []


def test_fields_endpoint_answers_without_session_metadata(monkeypatch):
    with TestClient(_app(monkeypatch, _NoSessionMetadata())) as c:
        r = c.get("/sponsorsessions/api/fields")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["fields"] and body["options"] == {} and body["required"] == []
    assert body["defaultMeetingLink"] is None


def test_refused_session_list_names_csession_not_the_funder(monkeypatch):
    async def refused(cfg, client, parent_id):
        raise EspoError(
            f"list_related CSponsorProfile/{parent_id}/sponsorSessions failed: HTTP 403 "
        )

    monkeypatch.setattr("sessions.service.get_detail", refused)
    with TestClient(_app(monkeypatch, _NoSessionMetadata())) as c:
        r = c.get("/sponsorsessions/api/records/S1")
    assert r.status_code == 403
    detail = r.json()["detail"]
    assert "missing read access to CSession records" in detail
    assert "access to CSponsorProfile records" not in detail
