"""V2 Phase 2: the ops console router — auth gating, list, re-drive."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import get_settings
from forms import info_request

_USER = {"userName": "staffer", "name": "Staff Person", "isAdmin": True,
         "userId": "u-staff", "token": "tok-staff"}


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class FakeOpsStore:
    def __init__(self):
        self.rows = {
            "abc12345": {
                "id": "abc12345", "form_slug": "info-request", "status": "needs_attention",
                "attempt_count": 2, "last_error": "boom", "email": "a@b.com",
                "payload": {"first_name": "Ada", "email": "a@b.com"},
                "progress": None, "result": None, "thread_ids": None,
            }
        }
        self.redriven = []
        self.anchored = []
        self.comments = {}
        self.activity = []
        self.presence = {}

    async def list_submissions(self, *, status=None, form=None, limit=200):
        rows = list(self.rows.values())
        if status:
            rows = [r for r in rows if r["status"] == status]
        if form:
            rows = [r for r in rows if r["form_slug"] == form]
        return rows

    async def get_submission(self, submission_id):
        return self.rows.get(submission_id)

    async def known_gmail_threads(self, thread_ids):
        wanted = set(thread_ids)
        known = set()
        for row in self.rows.values():
            known.update(t for t in (row.get("thread_ids") or []) if t in wanted)
        return known

    async def counts_by_status(self):
        return {"needs_attention": 1}

    async def redrive(self, submission_id, *, acted_by=None):
        if submission_id in self.rows:
            self.redriven.append((submission_id, acted_by))
            return True
        return False

    async def discard(self, submission_id, *, acted_by=None, reason=None):
        row = self.rows.get(submission_id)
        if row is None or row["status"] == "completed":
            return False
        row["status"] = "discarded"
        row["acted_by"] = acted_by
        row["close_reason"] = reason
        return True

    async def set_notes(self, submission_id, notes, *, acted_by=None):
        row = self.rows.get(submission_id)
        if row is None:
            return False
        row["notes"] = notes
        row["acted_by"] = acted_by
        return True

    async def set_resolved(self, submission_id, resolved, *, acted_by=None):
        row = self.rows.get(submission_id)
        if row is None:
            return False
        row["resolved_at"] = "2026-07-19 12:00:00" if resolved else None
        row["resolved_by"] = acted_by if resolved else None
        return True

    async def set_request_status(self, submission_id, request_status, *, acted_by=None):
        row = self.rows.get(submission_id)
        if row is None:
            return False
        row["request_status"] = request_status
        row["acted_by"] = acted_by
        return True

    async def add_thread_id(self, submission_id, thread_id):
        row = self.rows.get(submission_id)
        if row is None:
            return False
        threads = list(row.get("thread_ids") or [])
        if thread_id not in threads:
            threads.append(thread_id)
        row["thread_ids"] = threads
        self.anchored.append((submission_id, thread_id))
        return True

    async def add_comment(self, submission_id, *, author, author_name, body):
        row = self.rows.get(submission_id)
        if row is None:
            return None
        c = {"id": f"c{len(self.comments.get(submission_id, []))}", "author": author,
             "author_name": author_name, "body": body, "created_at": "2026-07-22 12:00:00"}
        self.comments.setdefault(submission_id, []).append(c)
        row["last_activity_at"] = c["created_at"]; row["last_activity_by"] = author
        return c

    async def list_comments(self, submission_id):
        return list(self.comments.get(submission_id, []))

    async def add_activity(self, submission_id, *, kind, actor, actor_name, summary, bump=True):
        self.activity.append({"submission_id": submission_id, "kind": kind, "actor": actor,
                              "actor_name": actor_name, "summary": summary,
                              "created_at": "2026-07-22 12:00:00"})

    async def list_activity(self, submission_id, *, limit=100):
        return [a for a in self.activity if a["submission_id"] == submission_id]

    async def close_submission(self, submission_id, *, reason, note="", closed_by, closed_by_name):
        row = self.rows.get(submission_id)
        if row is None:
            return False
        row.update(closed_at="2026-07-22 12:00:00", closed_by=closed_by, close_reason=reason,
                   close_note=note or None, resolved_at="2026-07-22 12:00:00",
                   resolved_by=closed_by, request_status="Closed")
        return True

    async def reopen_submission(self, submission_id, *, acted_by=None):
        row = self.rows.get(submission_id)
        if row is None or not row.get("closed_at"):
            return False
        row.update(closed_at=None, closed_by=None, close_reason=None, resolved_at=None,
                   resolved_by=None)
        return True

    async def record_presence(self, submission_id, *, user_name, display_name):
        self.presence.setdefault(submission_id, {})[user_name] = {
            "user_name": user_name, "display_name": display_name,
            "viewed_at": "2026-07-22 12:00:00"}

    async def recent_presence(self, submission_id, *, exclude, within_seconds=900):
        return [v for k, v in self.presence.get(submission_id, {}).items() if k != exclude]

    async def metrics(self):
        return {"counts": {"needs_attention": 1}, "needsAttention": 1,
                "backlog": 0, "oldestPendingAgeSeconds": None, "avgLatencySeconds": None}


def _app(monkeypatch, store):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")  # enables session + ops router
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    app.state.submission_store = store
    return app


def _authed(monkeypatch):
    monkeypatch.setattr("ops.router.current_user", lambda request: _USER)


def test_requires_auth(monkeypatch):
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        assert c.get("/ops/api/submissions").status_code == 401


def test_gated_to_marketing_admin_team(monkeypatch):
    """/ops has its own request-time gate (Marketing Admin Team by default) —
    membership in the other staff teams is not enough."""
    outsider = {"userName": "cc", "name": "C", "isAdmin": False,
                "teams": ["Client Administration Team"], "roles": []}
    monkeypatch.setattr("ops.router.current_user", lambda request: outsider)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        r = c.get("/ops/api/submissions")
    assert r.status_code == 403
    assert "Marketing Admin Team" in r.json()["detail"]

    member = dict(outsider, teams=["Marketing Admin Team"])
    monkeypatch.setattr("ops.router.current_user", lambda request: member)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        assert c.get("/ops/api/submissions").status_code == 200


def test_lists_submissions_and_counts(monkeypatch):
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        data = c.get("/ops/api/submissions").json()
    assert data["counts"] == {"needs_attention": 1}
    assert [r["id"] for r in data["submissions"]] == ["abc12345"]


def test_503_when_store_not_configured(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, None)) as c:
        assert c.get("/ops/api/submissions").status_code == 503


def test_redrive(monkeypatch):
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.post("/ops/api/submissions/abc12345/redrive")
        missing = c.post("/ops/api/submissions/nope/redrive")
    assert ok.status_code == 200 and ok.json()["status"] == "requeued"
    # P1-11: the acting username is recorded on the row.
    assert store.redriven == [("abc12345", _USER["userName"])]
    assert missing.status_code == 404


def test_discard_requires_a_reason(monkeypatch):
    """A discard is a business decision — no reason, no discard (the receipt
    redesign's audit requirement)."""
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        bare = c.post("/ops/api/submissions/abc12345/discard", json={})
        blank = c.post("/ops/api/submissions/abc12345/discard", json={"reason": "  "})
    assert bare.status_code == 422 and "reason" in bare.json()["detail"].lower()
    assert blank.status_code == 422
    assert store.rows["abc12345"]["status"] != "discarded"


def test_discard(monkeypatch):
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.post("/ops/api/submissions/abc12345/discard",
                    json={"reason": "Spam", "note": "obvious bot"})
        missing = c.post("/ops/api/submissions/nope/discard", json={"reason": "Spam"})
    assert ok.status_code == 200 and ok.json()["status"] == "discarded"
    assert store.rows["abc12345"]["status"] == "discarded"
    assert store.rows["abc12345"]["close_reason"] == "Spam — obvious bot"
    assert missing.status_code == 404


def test_detail(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        d = c.get("/ops/api/submissions/abc12345").json()
    assert d["payload"]["first_name"] == "Ada"
    assert d["status"] == "needs_attention"


def test_metrics(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        m = c.get("/ops/api/metrics").json()
    assert m["needsAttention"] == 1 and "backlog" in m


def test_session_carries_record_pages_and_comms_flag(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        data = c.get("/ops/api/session").json()
    # Delivered records open in the applications, never the CRM (#110 (4)).
    assert "crmUrl" not in data
    assert data["recordPages"]["Contact"] == "/directory/contacts/record/{id}"
    assert data["commsEnabled"] is False  # gmail off in tests


def test_save_notes(monkeypatch):
    """Staff triage notes (Submission Admin rebuild): stored with acted_by."""
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.put("/ops/api/submissions/abc12345/notes", json={"notes": "called them"})
        missing = c.put("/ops/api/submissions/nope/notes", json={"notes": "x"})
    assert ok.status_code == 200
    assert store.rows["abc12345"]["notes"] == "called them"
    assert store.rows["abc12345"]["acted_by"] == _USER["userName"]
    assert missing.status_code == 404


def test_messages_degrade_readably(monkeypatch):
    """The conversation endpoint degrades to a reason (never a 500): gmail off
    on this deployment, and a submission with no submitter email."""
    store = FakeOpsStore()
    store.rows["noemail01"] = {
        "id": "noemail01", "form_slug": "info-request", "status": "completed",
        "attempt_count": 1, "last_error": None, "email": None,
        "payload": {"first_name": "Nan"}, "progress": None, "result": None,
    }
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        off = c.get("/ops/api/submissions/abc12345/messages").json()
        noaddr = c.get("/ops/api/submissions/noemail01/messages").json()
        missing = c.get("/ops/api/submissions/nope/messages")
    assert off["messages"] == [] and "enabled" in off["reason"]
    assert noaddr["messages"] == [] and "no submitter email" in noaddr["reason"]
    assert missing.status_code == 404


def test_resolve_and_reopen(monkeypatch):
    """The staff resolution marker: resolved_at/resolved_by set and cleared,
    independent of the delivery status."""
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.put("/ops/api/submissions/abc12345/resolved", json={"resolved": True})
        assert ok.status_code == 200 and ok.json()["resolved"] is True
        assert store.rows["abc12345"]["resolved_by"] == _USER["userName"]
        assert store.rows["abc12345"]["resolved_at"] is not None
        undo = c.put("/ops/api/submissions/abc12345/resolved", json={"resolved": False})
        assert undo.status_code == 200
        assert store.rows["abc12345"]["resolved_at"] is None
        missing = c.put("/ops/api/submissions/nope/resolved", json={"resolved": True})
        assert missing.status_code == 404


def test_set_request_status(monkeypatch):
    """The staff request status (New/In Progress/Responded/Closed): stored with
    acted_by; bad values 422 with the vocabulary named; unknown id 404. No
    CInformationRequest on the row = app-only save (no crmUpdated)."""
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.put("/ops/api/submissions/abc12345/requeststatus",
                   json={"status": "In Progress"})
        bad = c.put("/ops/api/submissions/abc12345/requeststatus",
                    json={"status": "Sideways"})
        missing = c.put("/ops/api/submissions/nope/requeststatus",
                        json={"status": "Closed"})
    assert ok.status_code == 200
    assert ok.json()["requestStatus"] == "In Progress"
    assert "crmUpdated" not in ok.json() and "crmWarning" not in ok.json()
    assert store.rows["abc12345"]["request_status"] == "In Progress"
    assert store.rows["abc12345"]["acted_by"] == _USER["userName"]
    assert bad.status_code == 422 and "Responded" in bad.json()["detail"]
    assert missing.status_code == 404


class _FakeCrm:
    def __init__(self, fail=False, missing=False):
        self.fail = fail
        self.missing = missing
        self.updates = []
        self.creates = []

    async def update(self, entity, record_id, payload):
        from core.espo import EspoError

        if self.missing:
            raise EspoError(
                f"update {entity}/{record_id} failed: "
                f"HTTP 404 [Record {record_id} not found.]"
            )
        if self.fail:
            raise EspoError("update CInformationRequest: 403 Forbidden")
        self.updates.append((entity, record_id, payload))
        return {"id": record_id}

    async def create(self, entity, payload):  # stream note from record_action
        self.creates.append((entity, payload))
        return {"id": "note1"}


def test_request_status_writes_through_to_crm(monkeypatch):
    """When the delivery created a CInformationRequest, its requestStatus is
    written too (via the API-key client) so the CRM worklist stays in step."""
    store = FakeOpsStore()
    store.rows["abc12345"]["result"] = {"informationRequestId": "ir-77"}
    crm = _FakeCrm()
    monkeypatch.setattr("ops.router._api_client", lambda: crm)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.put("/ops/api/submissions/abc12345/requeststatus",
                  json={"status": "Responded"})
    assert r.status_code == 200 and r.json().get("crmUpdated") is True
    assert crm.updates == [("CInformationRequest", "ir-77", {"requestStatus": "Responded"})]
    assert store.rows["abc12345"]["request_status"] == "Responded"


def test_request_status_crm_failure_keeps_app_save(monkeypatch):
    """A CRM rejection never loses the app-side save — the response carries a
    readable crmWarning instead of an error status."""
    store = FakeOpsStore()
    store.rows["abc12345"]["result"] = {"informationRequestId": "ir-77"}
    monkeypatch.setattr("ops.router._api_client", lambda: _FakeCrm(fail=True))
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.put("/ops/api/submissions/abc12345/requeststatus",
                  json={"status": "Closed"})
    assert r.status_code == 200
    assert "couldn't be updated" in r.json()["crmWarning"]
    assert store.rows["abc12345"]["request_status"] == "Closed"


def test_request_status_crm_record_deleted_is_a_note_not_a_warning(monkeypatch):
    """A 404 means the CInformationRequest was DELETED in the CRM — there is
    nothing left to keep in step and no retry can help, so the response carries
    a plain crmNote rather than the drift warning (which sent staff hunting for
    a problem that does not exist)."""
    store = FakeOpsStore()
    store.rows["abc12345"]["result"] = {"informationRequestId": "ir-77"}
    monkeypatch.setattr("ops.router._api_client", lambda: _FakeCrm(missing=True))
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.put("/ops/api/submissions/abc12345/requeststatus",
                  json={"status": "Closed"})
    body = r.json()
    assert r.status_code == 200
    assert "crmWarning" not in body and "crmUpdated" not in body
    assert "no longer exists" in body["crmNote"]
    assert store.rows["abc12345"]["request_status"] == "Closed"


def test_close_when_crm_record_deleted_still_closes(monkeypatch):
    """Close is never blocked by the missing CRM record, and says so plainly."""
    store = FakeOpsStore()
    store.rows["abc12345"]["result"] = {"informationRequestId": "ir-9"}
    monkeypatch.setattr("ops.router._api_client", lambda: _FakeCrm(missing=True))
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.post("/ops/api/submissions/abc12345/close",
                   json={"reason": "Responded — resolved"})
    body = r.json()
    assert r.status_code == 200 and body["closed"] is True
    assert "crmWarning" not in body and "no longer exists" in body["crmNote"]
    assert store.rows["abc12345"]["closed_at"]


def test_reply_states_empty_when_gmail_off(monkeypatch):
    """The awaiting-reply column degrades to an empty map (never an error)
    when the deployment has no Gmail integration."""
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        r = c.post("/ops/api/replystates", json={"ids": ["abc12345"]})
    assert r.status_code == 200
    assert r.json() == {"states": {}}


def test_session_carries_reply_template(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        data = c.get("/ops/api/session").json()
    assert data["replyTemplate"] == "InfoRequestReply"


# --- shared info@ mailbox mode (OPS_MAILBOX, v0.110.0) ----------------------

_MAILBOX = "info@cbmentors.org"


def _b64(text):
    import base64
    return base64.urlsafe_b64encode(text.encode()).decode()


def _raw_msg(msg_id, thread_id, frm, *, subject="Hello", body="hi",
             internal="1753000000000", labels=("INBOX",)):
    return {
        "id": msg_id, "threadId": thread_id, "labelIds": list(labels),
        "internalDate": internal, "snippet": body,
        "payload": {
            "mimeType": "text/plain",
            "headers": [
                {"name": "From", "value": frm},
                {"name": "To", "value": _MAILBOX},
                {"name": "Subject", "value": subject},
                {"name": "Message-ID", "value": f"<{msg_id}@mail.test>"},
            ],
            "body": {"data": _b64(body)},
        },
    }


class FakeSharedGmail:
    def __init__(self, threads):
        self.mailbox = _MAILBOX
        self._threads = threads

    async def get_thread(self, thread_id, *, headers_only=False):
        return self._threads[thread_id]

    async def aclose(self):
        pass


def _shared_env(monkeypatch, gmail):
    monkeypatch.setenv("GMAIL_SYNC", "true")
    monkeypatch.setenv("OPS_MAILBOX", _MAILBOX)

    async def fake(settings, mailbox):
        assert mailbox == _MAILBOX
        return gmail

    monkeypatch.setattr("comms.service.gmail_for_shared_mailbox", fake)


def test_shared_conversation_shows_only_anchored_threads(monkeypatch):
    """With OPS_MAILBOX set, the conversation is exactly the submission's
    anchored threads — a submitter's unrelated mail can't appear because no
    address search happens at all."""
    store = FakeOpsStore()
    store.rows["abc12345"]["thread_ids"] = ["t1"]
    gmail = FakeSharedGmail({
        "t1": {"messages": [
            _raw_msg("m1", "t1", "Ada <a@b.com>", internal="1753000000000"),
            _raw_msg("m2", "t1", f"CBM Info <{_MAILBOX}>", internal="1753000600000"),
        ]},
    })
    _shared_env(monkeypatch, gmail)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        data = c.get("/ops/api/submissions/abc12345/messages").json()
    assert data["mailbox"] == _MAILBOX
    assert len(data["messages"]) == 2
    by_id = {m["id"]: m for m in data["messages"]}
    assert by_id["m1"]["direction"] == "received"
    assert by_id["m2"]["direction"] == "sent"  # written by the shared mailbox
    # newest first
    assert [m["id"] for m in data["messages"]] == ["m2", "m1"]


def test_shared_conversation_without_anchor_names_the_reason(monkeypatch):
    store = FakeOpsStore()
    _shared_env(monkeypatch, FakeSharedGmail({}))
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        data = c.get("/ops/api/submissions/abc12345/messages").json()
    assert data["messages"] == []
    assert "No conversation" in data["reason"] and _MAILBOX in data["reason"]


def test_shared_conversation_uses_payload_origin_thread(monkeypatch):
    """An email-originated submission carries its inbound thread in the
    payload — the conversation shows it even before any staff reply."""
    store = FakeOpsStore()
    store.rows["em1"] = {
        "id": "em1", "form_slug": "info-email", "status": "held_review",
        "attempt_count": 0, "last_error": None, "email": "j@x.test",
        "payload": {"email": "j@x.test", "gmail_thread_id": "t-in"},
        "progress": None, "result": None, "thread_ids": None,
    }
    gmail = FakeSharedGmail({
        "t-in": {"messages": [_raw_msg("m1", "t-in", "J <j@x.test>")]},
    })
    _shared_env(monkeypatch, gmail)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        data = c.get("/ops/api/submissions/em1/messages").json()
    assert [m["id"] for m in data["messages"]] == ["m1"]
    assert data["messages"][0]["direction"] == "received"


def test_shared_mailbox_endpoint_reports_info_identity(monkeypatch):
    """GET /ops/api/mailbox in shared mode: the info@ identity, no personal
    signature (the recipient sees the organization name, not a staffer's sign-off)."""
    _shared_env(monkeypatch, FakeSharedGmail({}))
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        data = c.get("/ops/api/mailbox").json()
    assert data["mailbox"] == _MAILBOX
    assert data["sendEnabled"] is True
    assert data["signature"] == ""


def test_send_anchors_thread_to_submission(monkeypatch):
    """POST /ops/api/sendmail with submissionId: sends as the shared mailbox
    and records the resulting Gmail thread on the submission."""
    store = FakeOpsStore()
    _shared_env(monkeypatch, FakeSharedGmail({}))
    _authed(monkeypatch)
    sent = {}

    async def fake_send(**kwargs):
        sent.update(kwargs)
        return {"gmailMessageId": "m9", "gmailThreadId": "t9",
                "writeBack": {"ok": True, "emailId": ""}}

    monkeypatch.setattr("comms.service.send_quick_message", fake_send)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.post("/ops/api/sendmail", json={
            "to": ["a@b.com"], "subject": "Hi", "body": "<p>hello</p>",
            "submissionId": "abc12345",
        })
    assert r.status_code == 200
    assert r.json()["gmailThreadId"] == "t9"
    assert sent["gmail"].mailbox == _MAILBOX
    assert sent["sender_name"] == "Cleveland Business Mentors"
    assert store.anchored == [("abc12345", "t9")]
    assert store.rows["abc12345"]["thread_ids"] == ["t9"]


def test_replystates_shared_mode_reads_anchored_threads(monkeypatch):
    """owed = the newest message on the submission's threads wasn't ours;
    waiting = it was; none = nothing anchored yet."""
    store = FakeOpsStore()
    store.rows["abc12345"]["thread_ids"] = ["t1"]
    store.rows["w1"] = dict(store.rows["abc12345"], id="w1", thread_ids=["t2"])
    store.rows["n1"] = dict(store.rows["abc12345"], id="n1", thread_ids=None)
    gmail = FakeSharedGmail({
        "t1": {"messages": [
            _raw_msg("m1", "t1", f"CBM Info <{_MAILBOX}>", internal="1"),
            _raw_msg("m2", "t1", "Ada <a@b.com>", internal="2"),
        ]},
        "t2": {"messages": [
            _raw_msg("m3", "t2", "Ada <a@b.com>", internal="1"),
            _raw_msg("m4", "t2", f"CBM Info <{_MAILBOX}>", internal="2"),
        ]},
    })
    _shared_env(monkeypatch, gmail)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.post("/ops/api/replystates", json={"ids": ["abc12345", "w1", "n1"]})
    states = r.json()["states"]
    assert states["abc12345"]["state"] == "owed"
    assert states["w1"]["state"] == "waiting"
    assert states["n1"]["state"] == "none"


def test_lifetime_query_time_boxes_legacy_search():
    """Without OPS_MAILBOX the per-admin search is bounded to the submission's
    lifetime: after received_at, and (once resolved) before resolved + grace."""
    from datetime import datetime, timezone

    from ops.router import _lifetime_query

    received = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)
    resolved = datetime(2026, 7, 10, 12, 0, tzinfo=timezone.utc)
    open_q = _lifetime_query("a@b.com", {"received_at": received})
    assert open_q.startswith("(from:a@b.com OR to:a@b.com)")
    assert f"after:{int(received.timestamp())}" in open_q
    assert "before:" not in open_q
    closed_q = _lifetime_query(
        "a@b.com", {"received_at": received, "resolved_at": resolved}
    )
    assert f"before:{int(resolved.timestamp()) + 2 * 86400}" in closed_q


# --- bounce visibility (info@ rollout Phase 4 follow-up, 2026-07-21) ---------
# A bounced reply threads with the original send; unclassified it reads as an
# ordinary received message and the admin believes the reply was delivered.


def test_looks_like_bounce_classifier():
    from core.gmail import looks_like_bounce

    assert looks_like_bounce("mailer-daemon@googlemail.com", "")
    assert looks_like_bounce("MAILER-DAEMON@x.test", "anything")
    assert looks_like_bounce("postmaster@corp.test", "")
    assert looks_like_bounce("odd@mta.test", "Undeliverable: Hello")
    assert looks_like_bounce("odd@mta.test", "Delivery Status Notification (Failure)")
    assert not looks_like_bounce("ada@b.com", "Re: Hello")
    assert not looks_like_bounce("info@cbmentors.org", "Following up")


def test_shared_conversation_marks_bounce_messages(monkeypatch):
    store = FakeOpsStore()
    store.rows["abc12345"]["thread_ids"] = ["t1"]
    gmail = FakeSharedGmail({
        "t1": {"messages": [
            _raw_msg("m1", "t1", f"CBM Info <{_MAILBOX}>", internal="1753000000000"),
            _raw_msg(
                "m2", "t1", "Mail Delivery Subsystem <mailer-daemon@googlemail.com>",
                subject="Delivery Status Notification (Failure)",
                body="Address not found", internal="1753000600000",
            ),
        ]},
    })
    _shared_env(monkeypatch, gmail)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        data = c.get("/ops/api/submissions/abc12345/messages").json()
    by_id = {m["id"]: m for m in data["messages"]}
    assert by_id["m2"]["bounce"] is True
    assert by_id["m2"]["direction"] == "received"
    assert by_id["m1"]["bounce"] is False  # our own send never marks


def test_replystates_bounced_when_newest_is_a_bounce(monkeypatch):
    store = FakeOpsStore()
    store.rows["abc12345"]["thread_ids"] = ["t1"]
    gmail = FakeSharedGmail({
        "t1": {"messages": [
            _raw_msg("m1", "t1", f"CBM Info <{_MAILBOX}>", internal="1"),
            _raw_msg(
                "m2", "t1", "mailer-daemon@googlemail.com",
                subject="Delivery Status Notification (Failure)", internal="2",
            ),
        ]},
    })
    _shared_env(monkeypatch, gmail)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.post("/ops/api/replystates", json={"ids": ["abc12345"]})
    assert r.json()["states"]["abc12345"]["state"] == "bounced"


# --- collaboration: comments, activity, presence, close-with-reason ----------


def test_session_carries_close_reasons(monkeypatch):
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        data = c.get("/ops/api/session").json()
    assert "Responded — resolved" in data["closeReasons"]
    assert "Spam / not legitimate" in data["closeReasons"]


def test_detail_includes_collaboration_and_presence(monkeypatch):
    """Opening a submission returns the discussion, the activity feed, the
    derived base state, and records/returns presence (excluding the caller)."""
    store = FakeOpsStore()
    # a second admin already looked
    store.presence["abc12345"] = {"other": {"user_name": "other",
                                            "display_name": "Other Admin",
                                            "viewed_at": "2026-07-22 11:00:00"}}
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        d = c.get("/ops/api/submissions/abc12345").json()
    assert d["comments"] == [] and d["activity"] == []
    assert d["baseState"] == "new"            # untouched
    assert d["viewers"] == [{"user_name": "other", "display_name": "Other Admin",
                             "viewed_at": "2026-07-22 11:00:00"}]
    # the caller's own view was recorded
    assert _USER["userName"] in store.presence["abc12345"]


def test_add_comment_touches_and_logs(monkeypatch):
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.post("/ops/api/submissions/abc12345/comments",
                    json={"body": "left a voicemail"})
        empty = c.post("/ops/api/submissions/abc12345/comments", json={"body": "  "})
        missing = c.post("/ops/api/submissions/nope/comments", json={"body": "x"})
    assert ok.status_code == 200
    assert ok.json()["comment"]["body"] == "left a voicemail"
    assert store.comments["abc12345"][0]["author"] == _USER["userName"]
    # base state moves off "new" and a comment_added activity was logged
    assert store.rows["abc12345"]["last_activity_by"] == _USER["userName"]
    assert any(a["kind"] == "comment_added" for a in store.activity)
    assert empty.status_code == 422
    assert missing.status_code == 404


def test_close_with_reason(monkeypatch):
    """Close sets closed/resolved/request_status together; a bad reason 422s."""
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.post("/ops/api/submissions/abc12345/close",
                    json={"reason": "Responded — resolved", "note": "done"})
        bad = c.post("/ops/api/submissions/abc12345/close",
                     json={"reason": "Whatever"})
        missing = c.post("/ops/api/submissions/nope/close",
                         json={"reason": "Duplicate"})
    assert ok.status_code == 200 and ok.json()["closed"] is True
    row = store.rows["abc12345"]
    assert row["closed_at"] and row["resolved_at"] and row["request_status"] == "Closed"
    assert row["close_reason"] == "Responded — resolved"
    assert bad.status_code == 422 and "Duplicate" in bad.json()["detail"]
    assert missing.status_code == 404


def test_close_writes_through_to_crm(monkeypatch):
    """Closing an info-request whose delivery made a CInformationRequest sets
    that record's requestStatus to Closed too."""
    store = FakeOpsStore()
    store.rows["abc12345"]["result"] = {"informationRequestId": "ir-9"}
    crm = _FakeCrm()
    monkeypatch.setattr("ops.router._api_client", lambda: crm)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.post("/ops/api/submissions/abc12345/close",
                   json={"reason": "Responded — resolved"})
    assert r.status_code == 200
    assert crm.updates == [("CInformationRequest", "ir-9", {"requestStatus": "Closed"})]


def test_reopen(monkeypatch):
    store = FakeOpsStore()
    store.rows["abc12345"]["closed_at"] = "2026-07-22 10:00:00"
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        ok = c.post("/ops/api/submissions/abc12345/reopen")
        again = c.post("/ops/api/submissions/abc12345/reopen")  # not closed now
    assert ok.status_code == 200 and ok.json()["closed"] is False
    assert store.rows["abc12345"]["closed_at"] is None
    assert again.status_code == 404


def test_presence_endpoint(monkeypatch):
    store = FakeOpsStore()
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        r = c.get("/ops/api/submissions/abc12345/presence")
    assert r.status_code == 200 and r.json() == {"viewers": []}
    assert _USER["userName"] in store.presence["abc12345"]


def test_list_carries_base_state(monkeypatch):
    store = FakeOpsStore()
    store.rows["abc12345"]["last_activity_at"] = "2026-07-22 12:00:00"
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        rows = c.get("/ops/api/submissions").json()["submissions"]
    assert rows[0]["baseState"] == "in_progress"


# --- Other correspondence (Phase 3, F15) ------------------------------------


class FakeCorrGmail(FakeSharedGmail):
    """FakeSharedGmail + a list_messages for the correspondence sweep."""

    def __init__(self, threads, listing):
        super().__init__(threads)
        self._listing = listing

    async def list_messages(self, query, page_token=None, max_results=100):
        return {"messages": self._listing}


def test_correspondence_lists_non_submission_reply_threads(monkeypatch):
    """The list shows a reply to a staff notice (info@ sent + a real inbound
    reply) but NOT a thread anchored to a submission, and NOT a brand-new
    inbound-only thread the poller will capture."""
    store = FakeOpsStore()
    store.rows["abc12345"]["thread_ids"] = ["t-sub"]  # anchored to a submission
    gmail = FakeCorrGmail(
        threads={
            # A staff notice reply: info@ sent, the recipient replied.
            "t-corr": {"messages": [
                _raw_msg("s1", "t-corr", f"CBM Info <{_MAILBOX}>", internal="1753000000000"),
                _raw_msg("r1", "t-corr", "Pat Vendor <pat@vendor.test>", internal="1753000600000"),
            ]},
            # An anchored submission thread (must be excluded).
            "t-sub": {"messages": [_raw_msg("m1", "t-sub", "Sub <sub@x.test>")]},
            # A brand-new inbound-only thread (no info@ send) — not correspondence.
            "t-new": {"messages": [_raw_msg("n1", "t-new", "New <new@x.test>")]},
        },
        listing=[
            {"id": "r1", "threadId": "t-corr"},
            {"id": "m1", "threadId": "t-sub"},
            {"id": "n1", "threadId": "t-new"},
        ],
    )
    _shared_env(monkeypatch, gmail)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, store)) as c:
        data = c.get("/ops/api/correspondence").json()
    assert data["mailbox"] == _MAILBOX
    assert [t["threadId"] for t in data["threads"]] == ["t-corr"]
    t = data["threads"][0]
    assert t["withAddress"] == "pat@vendor.test"
    assert t["awaitingReply"] is True   # the reply is the newest message


def test_correspondence_requires_shared_mailbox(monkeypatch):
    monkeypatch.setenv("GMAIL_SYNC", "true")
    monkeypatch.delenv("OPS_MAILBOX", raising=False)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        data = c.get("/ops/api/correspondence").json()
    assert data["threads"] == []
    assert "OPS_MAILBOX" in data["reason"]


def test_correspondence_thread_returns_cleaned_messages(monkeypatch):
    gmail = FakeCorrGmail(
        threads={"t-corr": {"messages": [
            _raw_msg("s1", "t-corr", f"CBM Info <{_MAILBOX}>", internal="1753000000000"),
            _raw_msg("r1", "t-corr", "Pat <pat@vendor.test>", internal="1753000600000"),
        ]}},
        listing=[],
    )
    _shared_env(monkeypatch, gmail)
    _authed(monkeypatch)
    with TestClient(_app(monkeypatch, FakeOpsStore())) as c:
        data = c.get("/ops/api/correspondence/t-corr").json()
    ids = [m["id"] for m in data["messages"]]
    assert ids == ["r1", "s1"]  # newest first
    by_id = {m["id"]: m for m in data["messages"]}
    assert by_id["s1"]["direction"] == "sent"
    assert by_id["r1"]["direction"] == "received"
    assert by_id["r1"]["rfcMessageId"]  # reply-threading field present
