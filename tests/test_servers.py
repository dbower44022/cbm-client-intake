"""Server Administration, phase 1 (prds/server-admin-plan.md)."""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import inspect
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core.app import create_app
from core.config import Settings, get_settings
from core.settings_registry import BY_KEY
from forms import info_request
from servers import service, store as store_mod
from tests.servers_fakes import MemoryServerStore

ROOT = Path(__file__).resolve().parent.parent
T0 = datetime(2026, 12, 2, 17, 0, tzinfo=timezone.utc)

_spec = importlib.util.spec_from_file_location("cbm_server_agent", ROOT / "server_agent" / "cbm_server_agent.py")
agent = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agent)


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    store_mod.use(None)
    yield
    get_settings.cache_clear()
    store_mod.use(None)


def run(coro):
    return asyncio.run(coro)


_MEMBER = {"userId": "u9", "userName": "s", "name": "Sam", "isAdmin": False,
           "teams": ["System Management Team"], "token": "t"}
_ADMIN = {**_MEMBER, "userId": "u1", "name": "Ada", "isAdmin": True}
_STAFF = {**_MEMBER, "teams": ["Mentor Administration Team"]}


def _app(monkeypatch, user, store=None, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("APP_BASE_URL", "https://apps.example.org")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("servers.router.current_user", lambda request, key=None: user)
    logged = []

    async def _log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("core.action_log.log_action", _log)
    store_mod.use(store if store is not None else MemoryServerStore())
    app = create_app([info_request.SPEC])
    app.state.logged = logged
    return app


def _reading(**kw):
    r = {"taken_at": "2026-12-02T17:00:00Z", "cpu_percent": 5.0,
         "host": {"hostname": "crm", "load": [0.3, 0.3, 0.3], "uptime_s": 86400},
         "memory": {"total_mb": 3915, "used_mb": 1163},
         "disks": [{"mount": "/", "percent": 11.0, "used_gb": 7.8, "total_gb": 77.0}],
         "containers": [{"name": "espocrm", "state": "running", "health": "healthy"}],
         "jobs": {"ok": True, "last_run_at": "2026-12-02T16:59:00Z", "overdue": 0},
         "certificate": {"files": [{"path": "x", "days_left": 68}]},
         "dump": {"count": 1, "newest_at": "2026-12-02T02:00:00Z", "newest_bytes": 5_000_000},
         "updates": {"waiting": 0, "security": 0, "reboot_required": False},
         "upload": {"ok": True, "uid": 33}}
    r.update(kw)
    return r


# --- settings, tables and the page ---------------------------------------------


def test_off_by_default_registered_and_the_tables_are_kept():
    from core.sandbox_reset import KEEP_TABLES, RESET_TABLES

    s = Settings()
    assert s.server_admin is False and s.server_silence_minutes == 5
    assert BY_KEY["server_admin"].component == "both"
    assert BY_KEY["server_silence_minutes"].component == "worker"
    tables = {"server", "server_reading", "server_reading_hourly", "server_action"}
    assert tables <= KEEP_TABLES and not tables & set(RESET_TABLES)


def test_the_page_follows_the_conventions():
    html = (ROOT / "servers" / "frontend" / "index.html").read_text()
    assert html.index("/shared/busy.js") < html.index("/shared/textsize.js") < html.index("app.js")
    assert '<meta name="cbm-org" content="{{org}}" />' in html
    js = (ROOT / "servers" / "frontend" / "app.js").read_text()
    assert ".disabled" not in js and "confirm(" not in js


def test_off_until_the_switch(monkeypatch):
    with TestClient(_app(monkeypatch, _MEMBER)) as c:
        assert c.get("/servers/api/session").status_code == 404
        assert c.post("/servers/api/agent/report", json={}).status_code == 404
        assert c.get("/servers/api/agent/install.sh").status_code == 404


def test_the_team_gate_and_only_an_administrator_changes_anything(monkeypatch):
    with TestClient(_app(monkeypatch, _STAFF, SERVER_ADMIN="true")) as c:
        r = c.get("/servers/api/session")
        assert r.status_code == 403 and "System Management Team" in r.json()["detail"]
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, _MEMBER, SERVER_ADMIN="true")) as c:
        assert c.get("/servers/api/servers").json()["servers"] == []
        r = c.post("/servers/api/servers", json={"name": "BMA CRM"})
        assert r.status_code == 403 and r.json()["detail"] == "Only a CRM administrator can add a server."


# --- enrollment and reports ------------------------------------------------------------


def test_add_enroll_and_report(monkeypatch):
    store = MemoryServerStore()
    app = _app(monkeypatch, _ADMIN, store, SERVER_ADMIN="true")
    with TestClient(app) as c:
        r = c.post("/servers/api/servers", json={"name": "BMA CRM"}).json()
        code = r["code"]
        assert r["command"] == ("curl -fsSL https://apps.example.org/servers/api/agent/install.sh "
                                f"| bash -s -- {code}")
        assert app.state.logged[0]["action"] == "Add server"
        sid = r["server"]["id"]
        assert store.servers[sid]["enroll_code_hash"] == service.digest(code)
        assert code not in str(store.servers[sid])
        # The first report trades the code for a token.
        r = c.post("/servers/api/agent/report",
                   json={"agent_version": "1.0.0", "enrollment_code": code, "reading": _reading()})
        token = r.json()["token"]
        assert r.status_code == 200 and r.json()["actions"] == []
        assert store.servers[sid]["token_hash"] == service.digest(token)
        # The code is spent; the token works.
        assert c.post("/servers/api/agent/report",
                      json={"enrollment_code": code, "reading": _reading()}).status_code == 401
        r = c.post("/servers/api/agent/report", headers={"Authorization": f"Bearer {token}"},
                   json={"agent_version": "1.0.0", "reading": _reading()})
        assert r.status_code == 200 and "token" not in r.json()
        listed = c.get("/servers/api/servers").json()["servers"][0]
        assert listed["connected"] and "token_hash" not in listed
        # Removing it refuses the agent from then on.
        assert c.delete(f"/servers/api/servers/{sid}").status_code == 200
        assert c.post("/servers/api/agent/report", headers={"Authorization": f"Bearer {token}"},
                      json={"reading": _reading()}).status_code == 401


def test_an_expired_code_is_refused_and_a_new_one_works():
    store = MemoryServerStore()
    server, code = run(service.add_server(store, "BMA CRM", "Ada", now=T0))
    late = T0 + timedelta(minutes=31)
    with pytest.raises(service.ReportRefused) as exc:
        run(service.take_report(store, "", {"enrollment_code": code, "reading": {}}, now=late))
    assert exc.value.status == 401 and "expired" in exc.value.detail
    _, code2 = run(service.renew_code(store, server["id"], now=late))
    answer = run(service.take_report(store, "", {"enrollment_code": code2.lower(), "reading": {}}, now=late))
    assert answer["token"]
    with pytest.raises(ValueError):
        run(service.renew_code(store, server["id"]))


def test_names_are_required_and_unique():
    store = MemoryServerStore()
    run(service.add_server(store, "BMA CRM", "Ada"))
    with pytest.raises(ValueError):
        run(service.add_server(store, "  ", "Ada"))
    with pytest.raises(ValueError, match="already listed"):
        run(service.add_server(store, "bma  crm", "Ada"))


def test_error_lines_are_kept_once_and_not_in_every_reading():
    store = MemoryServerStore()
    server, code = run(service.add_server(store, "BMA CRM", "Ada", now=T0))
    reading = _reading(errors={"hash": "abc", "lines": ["crm: ERROR one"]})
    run(service.take_report(store, "", {"enrollment_code": code, "reading": reading}, now=T0))
    s = store.servers[server["id"]]
    assert s["last_errors"] == ["crm: ERROR one"]
    assert s["last_reading"]["errors"] == {"hash": "abc"}
    assert store.reading_rows[-1]["reading"]["errors"] == {"hash": "abc"}


def test_the_report_endpoint_refuses_junk(monkeypatch):
    with TestClient(_app(monkeypatch, None, SERVER_ADMIN="true")) as c:
        assert c.post("/servers/api/agent/report", content=b"not json").status_code == 400
        assert c.post("/servers/api/agent/report", content=b"x" * (600 * 1024)).status_code == 413
        assert c.post("/servers/api/agent/report", json={"reading": {}}).status_code == 401


# --- the state in words and the silence alarm -----------------------------------------------


def _connected(store, **reading):
    server, code = run(service.add_server(store, "BMA CRM", "Ada", now=T0))
    run(service.take_report(store, "", {"enrollment_code": code, "agent_version": "1.0.0",
                                        "reading": _reading(**reading)}, now=T0))
    return store.servers[server["id"]]


def test_a_healthy_server_is_green():
    s = _connected(MemoryServerStore())
    assert service.judge(s, 5, "1.0.0", now=T0 + timedelta(minutes=1)) == {
        "level": "green", "reasons": ["All readings are normal."]}


def test_the_reasons_are_named_worst_first():
    s = _connected(MemoryServerStore(),
                   disks=[{"mount": "/", "percent": 91.0}],
                   containers=[{"name": "espocrm-daemon", "state": "exited"}],
                   upload={"ok": False, "uid": 1000},
                   certificate={"files": [{"days_left": 9}]},
                   updates={"waiting": 32, "security": 9, "reboot_required": True})
    j = service.judge(s, 5, "1.1.0", now=T0 + timedelta(minutes=1))
    assert j["level"] == "red"
    assert j["reasons"][0] == "Container espocrm-daemon is exited."
    text = " ".join(j["reasons"])
    for words in ("Disk / is 91% full.", "expires in 9 days", "9 security updates",
                  "needs a reboot", "user 1000", "1.1.0 is available"):
        assert words in text


def test_silence_alarm_once_then_all_clear():
    store = MemoryServerStore()
    s = _connected(store)
    sent = []

    async def alert(text):
        sent.append(text)

    assert run(service.silence_check(store, 5, alert, now=T0 + timedelta(minutes=4))) == 0
    assert run(service.silence_check(store, 5, alert, now=T0 + timedelta(minutes=6))) == 1
    assert run(service.silence_check(store, 5, alert, now=T0 + timedelta(minutes=9))) == 0
    assert "BMA CRM has sent no report since 12-02-26 17:00 UTC" in sent[0]
    assert service.judge(store.servers[s["id"]], 5, now=T0 + timedelta(minutes=9))["level"] == "red"
    token_server = store.servers[s["id"]]
    # The next report clears it and says so.
    token = "tok"
    token_server["token_hash"] = service.digest(token)
    run(service.take_report(store, f"Bearer {token}", {"reading": _reading()}, alert=alert,
                            now=T0 + timedelta(minutes=10)))
    assert "BMA CRM is reporting again" in sent[1]
    assert store.servers[s["id"]]["silence_alerted_at"] is None


def test_a_server_waiting_for_its_agent_raises_no_alarm():
    store = MemoryServerStore()
    run(service.add_server(store, "BMA CRM", "Ada", now=T0))
    sent = []

    async def alert(text):
        sent.append(text)

    assert run(service.silence_check(store, 5, alert, now=T0 + timedelta(hours=3))) == 0


# --- the hourly roll-up --------------------------------------------------------------------


def test_complete_hours_are_averaged_once_and_old_readings_pruned():
    store = MemoryServerStore()
    s = _connected(store)
    for minute, cpu in ((10, 10.0), (20, 30.0)):
        run(store.record_report(s["id"], _reading(cpu_percent=cpu), "1.0.0",
                                now=T0 + timedelta(minutes=minute)))
    run(store.record_report(s["id"], _reading(), "1.0.0", now=T0 - timedelta(days=8)))
    assert run(service.roll_up(store, now=T0 + timedelta(hours=1, minutes=5))) == 1
    hour = store.hour_rows[0]
    assert hour["hour"] == T0 and hour["figures"]["count"] == 3
    assert hour["figures"]["cpu_avg"] == 15.0 and hour["figures"]["cpu_max"] == 30.0
    assert all(r["taken_at"] >= T0 - timedelta(days=7) for r in store.reading_rows)
    # The same hour is never rolled twice.
    assert run(service.roll_up(store, now=T0 + timedelta(hours=1, minutes=50))) == 0


# --- what the agent is served --------------------------------------------------------------


def test_the_install_script_names_this_application_and_the_agents_checksum(monkeypatch):
    with TestClient(_app(monkeypatch, None, SERVER_ADMIN="true")) as c:
        script = c.get("/servers/api/agent/install.sh").text
        program = c.get("/servers/api/agent/agent.py").content
    assert 'APP_URL="https://apps.example.org"' in script
    assert f'AGENT_SHA256="{hashlib.sha256(program).hexdigest()}"' in script
    assert "__APP_URL__" not in script and program == service.agent_source()
    assert service.agent_version() == agent.AGENT_VERSION


# --- the agent's own rules ------------------------------------------------------------------


def test_the_agent_uses_the_standard_library_only():
    import ast

    tree = ast.parse((ROOT / "server_agent" / "cbm_server_agent.py").read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    import sys

    assert names - {"__future__"} <= set(sys.stdlib_module_names)


def test_the_agent_never_runs_a_shell_command_line():
    src = (ROOT / "server_agent" / "cbm_server_agent.py").read_text()
    assert "shell=True" not in src and "os.system" not in src


def test_processor_share_and_the_nightly_copy_time():
    assert agent.cpu_percent(None, (100, 50)) is None
    assert agent.cpu_percent((100, 50), (200, 125)) == 25.0
    night = datetime(2026, 12, 3, 2, 0)
    assert agent.dump_due({}, night) is True
    assert agent.dump_due({"dump_day": "2026-12-03"}, night) is False
    assert agent.dump_due({}, datetime(2026, 12, 3, 1, 59)) is False


def test_the_agent_refuses_actions_until_the_menu_is_built(monkeypatch, tmp_path):
    monkeypatch.setattr(agent, "post", lambda url, payload, token: {
        "actions": [{"id": "a1", "action": "reboot"}]})

    class C:
        def reading(self, state):
            return {}

        def sent(self, reading):
            pass

    state = {}
    agent.once({"app_url": "https://x", "token": "t"}, state, C())
    assert state["pending_results"][0]["state"] == "refused"


def test_the_agent_keeps_the_newest_seven_copies(monkeypatch, tmp_path):
    monkeypatch.setattr(agent, "DUMP_DIR", str(tmp_path))
    for i in range(9):
        (tmp_path / f"crm-2026110{i}-020000-nightly.sql.gz").write_bytes(b"x")

    class P:
        def __init__(self, *a, **k):
            import io

            self.stdout = io.BytesIO(__import__("os").urandom(8000))
            self.stderr = io.BytesIO(b"")

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(agent.subprocess, "Popen", P)
    state = {}
    result = agent.write_dump(state)
    assert result["ok"], result
    assert len(agent.dumps()) == 7 and agent.dumps()[-1] == result["path"]


def test_a_failed_copy_is_reported_and_leaves_nothing_behind(monkeypatch, tmp_path):
    monkeypatch.setattr(agent, "DUMP_DIR", str(tmp_path))

    class P:
        def __init__(self, *a, **k):
            import io

            self.stdout = io.BytesIO(b"")
            self.stderr = io.BytesIO(b"Access denied")

        def wait(self, timeout=None):
            return 2

    monkeypatch.setattr(agent.subprocess, "Popen", P)
    state = {}
    assert agent.write_dump(state)["ok"] is False
    assert "Access denied" in state["dump_error"] and list(tmp_path.iterdir()) == []
    assert inspect.isfunction(agent.main)
