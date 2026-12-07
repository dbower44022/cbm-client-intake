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
from servers import cloud, releases, service, store as store_mod
from tests.servers_fakes import FakeDocker, MemoryServerStore

ROOT = Path(__file__).resolve().parent.parent
T0 = datetime(2026, 12, 2, 17, 0, tzinfo=timezone.utc)

_spec = importlib.util.spec_from_file_location("cbm_server_agent", ROOT / "server_agent" / "cbm_server_agent.py")
agent = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agent)


#: What the fake Docker Hub lists (phase 7): never a real network call in a test.
HUB_TAGS = ["10.1.5-fpm", "10.0.13-fpm", "10.0.12-fpm", "9.3.11-fpm", "9.3.10-fpm"]
_REAL_FETCH_TAGS = releases.fetch_tags


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    get_settings.cache_clear()
    store_mod.use(None)
    releases._reset()

    async def _hub():
        return list(HUB_TAGS)

    monkeypatch.setattr(releases, "fetch_tags", _hub)
    yield
    get_settings.cache_clear()
    store_mod.use(None)
    releases._reset()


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


# --- phase 2: alerts on readings -----------------------------------------------------------


def test_an_alert_is_sent_once_after_its_delay_and_once_when_resolved():
    store = MemoryServerStore()
    s = _connected(store, containers=[{"name": "espocrm-daemon", "state": "exited"}],
                   disks=[{"mount": "/", "percent": 90.0}])
    sent = []

    async def alert(text):
        sent.append(text)

    lim = service.Limits()
    at = lambda m: T0 + timedelta(minutes=m)  # noqa: E731
    store.servers[s["id"]]["last_report_at"] = at(1)
    assert run(service.alert_check(store, lim, "1.0.0", alert, now=at(1))) == 1  # the disk, at once
    assert "Disk / is 90% full." in sent[0]
    store.servers[s["id"]]["last_report_at"] = at(2)
    assert run(service.alert_check(store, lim, "1.0.0", alert, now=at(2))) == 0  # container: < 2 min
    store.servers[s["id"]]["last_report_at"] = at(3)
    assert run(service.alert_check(store, lim, "1.0.0", alert, now=at(3).replace(second=30))) == 1
    assert "Container espocrm-daemon is exited." in sent[1]
    store.servers[s["id"]]["last_report_at"] = at(4)
    assert run(service.alert_check(store, lim, "1.0.0", alert, now=at(4))) == 0  # never twice
    store.servers[s["id"]]["last_reading"]["containers"] = [{"name": "espocrm-daemon", "state": "running"}]
    assert run(service.alert_check(store, lim, "1.0.0", alert, now=at(4))) == 1
    assert "resolved. It was: Container espocrm-daemon is exited." in sent[2]


def test_security_updates_alert_only_after_the_days_set():
    store = MemoryServerStore()
    s = _connected(store, updates={"waiting": 3, "security": 2, "reboot_required": True})
    sent = []

    async def alert(text):
        sent.append(text)

    lim = service.Limits(update_days=7)
    for day in (0, 6, 7):
        when = T0 + timedelta(days=day)
        store.servers[s["id"]]["last_report_at"] = when
        store.servers[s["id"]]["last_reading"]["dump"]["newest_at"] = when.isoformat()
        store.servers[s["id"]]["last_reading"]["jobs"]["last_run_at"] = when.isoformat()
        run(service.alert_check(store, lim, "1.0.0", alert, now=when))
    assert sent == ["Server Administration: BMA CRM: 2 security updates are waiting."]


def test_the_thresholds_come_from_the_settings():
    s = Settings(server_disk_alert_percent=70, server_cert_alert_days=30)
    lim = service.Limits(s)
    server = _connected(MemoryServerStore(), disks=[{"mount": "/", "percent": 75.0}])
    reasons = service.judge(server, lim, "1.0.0", now=T0 + timedelta(minutes=1))["reasons"]
    assert "Disk / is 75% full." in reasons and any("expires in" in r for r in reasons) is False
    assert "The certificate expires in 68 days." not in reasons
    lim = service.Limits(s, cert_days=90)
    assert "The certificate expires in 68 days." in service.judge(
        server, lim, "1.0.0", now=T0 + timedelta(minutes=1))["reasons"]


def test_backups_switched_off_on_the_droplet_is_named():
    server = _connected(MemoryServerStore())
    cloud = {"droplet": {"backups_on": False}, "backups": []}
    j = service.judge(server, service.Limits(), "1.0.0", now=T0 + timedelta(minutes=1), cloud=cloud)
    assert j["level"] == "amber" and "server backups are switched off" in j["reasons"][0]


# --- phase 2: DigitalOcean ------------------------------------------------------------------


class FakeDO:
    def __init__(self, forbid=()):
        self.forbid = set(forbid)

    def _check(self, what):
        from core.digitalocean import DOForbidden

        if what in self.forbid:
            raise DOForbidden(f"DigitalOcean refused /{what} (403): the token lacks the permission.")

    async def droplets(self):
        self._check("droplets")
        return [{"id": 11, "name": "other", "networks": {"v4": [{"type": "public", "ip_address": "1.2.3.4"}]}},
                {"id": 42, "name": "crm", "size_slug": "s-2vcpu-4gb", "region": {"slug": "nyc3"},
                 "features": ["backups", "monitoring"],
                 "networks": {"v4": [{"type": "private", "ip_address": "10.0.0.5"},
                                     {"type": "public", "ip_address": "104.131.180.52"}]}}]

    async def droplet(self, droplet_id):
        return next(d for d in await self.droplets() if str(d["id"]) == str(droplet_id))

    async def backups(self, droplet_id):
        self._check("backups")
        return [{"id": 1, "name": "b1", "created_at": "2026-12-01T05:00:00Z", "size_gigabytes": 8},
                {"id": 2, "name": "b2", "created_at": "2026-11-24T05:00:00Z", "size_gigabytes": 8}]

    async def snapshots(self, droplet_id):
        return []

    async def firewalls(self):
        return [{"name": "crm-fw", "droplet_ids": [42], "inbound_rules": [
            {"protocol": "tcp", "ports": "443", "sources": {"addresses": ["0.0.0.0/0"]}}]}]

    async def balance(self):
        self._check("balance")
        return {"month_to_date_usage": "31.20", "account_balance": "0.00"}

    async def apps(self):
        return [{"id": "app-1", "live_url": "https://bma-intake-x.ondigitalocean.app",
                 "spec": {"name": "bma-intake", "domains": [{"domain": "apps.example.org"}]},
                 "active_deployment": {"id": "d1", "phase": "ACTIVE", "cause": "commit pushed",
                                       "updated_at": "2026-12-02T18:00:00Z",
                                       "services": [{"source_commit_hash": "e20b5ffd1234567890"}]}}]


def test_the_poll_links_by_address_and_reads_the_droplet_account_and_hosting():
    store = MemoryServerStore()
    s = _connected(store, addresses=["104.131.180.52"])
    settings = Settings(do_api_token="x", app_base_url="https://apps.example.org")
    counts = run(cloud.poll(store, settings, client=FakeDO(forbid={"balance"}), now=T0))
    assert counts == {"servers": 1, "linked": 1}
    assert store.servers[s["id"]]["droplet_id"] == "42"
    d = store.cloud_rows["droplet:42"]
    assert d["droplet"]["backups_on"] and d["droplet"]["size"] == "s-2vcpu-4gb"
    assert d["backups"][0]["name"] == "b1" and d["firewalls"][0]["rules"] == ["TCP 443 from 0.0.0.0/0"]
    assert "lacks the permission" in store.cloud_rows["account"]["error"]
    hosting = store.cloud_rows["hosting"]
    assert hosting["name"] == "bma-intake" and hosting["active"]["commit"] == "e20b5ffd1234"


def test_no_token_reads_nothing_and_a_missing_scope_is_named():
    store = MemoryServerStore()
    _connected(store, addresses=["104.131.180.52"])
    assert run(cloud.poll(store, Settings(do_api_token=""))) == {"servers": 0, "skipped": 1}
    settings = Settings(do_api_token="x", app_base_url="https://elsewhere.org")
    run(cloud.poll(store, settings, client=FakeDO(forbid={"backups"}), now=T0))
    d = store.cloud_rows["droplet:42"]
    assert "backups" not in d and "lacks the permission" in d["errors"]["backups"]
    assert "No App Platform app" in store.cloud_rows["hosting"]["error"]


def test_linking_a_droplet_needs_an_administrator(monkeypatch):
    store = MemoryServerStore()
    s = _connected(store)
    with TestClient(_app(monkeypatch, _MEMBER, store, SERVER_ADMIN="true")) as c:
        r = c.put(f"/servers/api/servers/{s['id']}/droplet", json={"dropletId": "42"})
        assert r.status_code == 403 and "Only a CRM administrator" in r.json()["detail"]
        assert c.get("/servers/api/droplets").status_code == 409  # no token: said in words
    get_settings.cache_clear()
    with TestClient(_app(monkeypatch, _ADMIN, store, SERVER_ADMIN="true")) as c:
        assert c.put(f"/servers/api/servers/{s['id']}/droplet", json={"dropletId": "4x"}).status_code == 400
        assert c.put(f"/servers/api/servers/{s['id']}/droplet", json={"dropletId": "42"}).status_code == 200
        body = c.get("/servers/api/servers").json()
    assert store.servers[s["id"]]["droplet_id"] == "42" and body["tokenSet"] is False


def test_the_trends_average_readings_into_buckets(monkeypatch):
    store = MemoryServerStore()
    s = _connected(store)
    for minute, cpu in ((1, 10.0), (2, 30.0), (20, 50.0)):
        run(store.record_report(s["id"], _reading(cpu_percent=cpu), "1.0.0",
                                now=T0 + timedelta(minutes=minute)))
    t = run(service.trend(store, s["id"], "24h", now=T0 + timedelta(minutes=30)))
    cpu = t["series"]["cpu"]["points"]
    assert [p["value"] for p in cpu] == [15.0, 50.0] and cpu[0]["label"] == "17:00"
    run(service.roll_up(store, now=T0 + timedelta(hours=2)))
    t30 = run(service.trend(store, s["id"], "30d", now=T0 + timedelta(hours=2)))
    assert t30["series"]["cpu"]["points"][0]["value"] == 23.8  # (5 + 10 + 30 + 50) / 4
    with TestClient(_app(monkeypatch, _MEMBER, store, SERVER_ADMIN="true")) as c:
        assert c.get(f"/servers/api/servers/{s['id']}/trend?range=7d").status_code == 400


def test_the_agent_measures_network_traffic_in_megabits():
    # 1,250,000 bytes in and 125,000 out over 10 seconds: 1 and 0.1 Mbit/s.
    r = agent.net_rate((100.0, (1_000_000, 500_000)), (110.0, (2_250_000, 625_000)), "eth0")
    assert r == {"interface": "eth0", "in_mbps": 1.0, "out_mbps": 0.1}
    # The first sample has nothing to compare with; a counter going backwards
    # (a reboot) gives no figures rather than a negative rate.
    assert agent.net_rate(None, (1.0, (5, 5)), "eth0")["in_mbps"] is None
    assert agent.net_rate((1.0, (9, 9)), (2.0, (5, 5)), "eth0")["in_mbps"] is None
    assert agent.net_rate(None, None, None) is None
    assert agent.AGENT_VERSION >= "1.3.0"


def test_the_trend_carries_each_disk_and_the_network(monkeypatch):
    store = MemoryServerStore()
    s = _connected(store)
    disks = [{"mount": "/", "percent": 40.0}, {"mount": "/mnt/data", "percent": 70.0}]
    for minute, net in ((1, {"in_mbps": 2.0, "out_mbps": 1.0}), (2, {"in_mbps": 4.0, "out_mbps": 3.0})):
        run(store.record_report(s["id"], _reading(disks=disks, network=net), "1.3.0",
                                now=T0 + timedelta(minutes=minute)))
    t = run(service.trend(store, s["id"], "24h", now=T0 + timedelta(minutes=30)))
    assert t["networkCollected"] is True and t["labels"] == ["17:00"]
    assert t["series"]["net_in"]["points"][0]["value"] == 3.0
    assert sorted(t["series"]["disks"]) == ["/", "/mnt/data"]
    assert t["series"]["disks"]["/mnt/data"]["points"][0]["value"] == 70.0
    run(service.roll_up(store, now=T0 + timedelta(hours=2)))
    t30 = run(service.trend(store, s["id"], "30d", now=T0 + timedelta(hours=2)))
    assert t30["series"]["net_out"]["points"][0]["value"] == 2.0
    assert t30["series"]["disks"]["/mnt/data"]["points"][0]["value"] == 70.0


def test_an_older_agent_says_the_network_is_not_collected():
    store = MemoryServerStore()
    s = _connected(store)
    run(store.record_report(s["id"], _reading(), "1.2.0", now=T0 + timedelta(minutes=1)))
    t = run(service.trend(store, s["id"], "24h", now=T0 + timedelta(minutes=30)))
    assert t["networkCollected"] is False and t["series"]["net_in"] == {"points": []}


def test_the_agent_reads_ports_and_addresses(monkeypatch):
    ss = ('LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:* users:(("docker-proxy",pid=1,fd=8))\n'
          'LISTEN 0 4096 127.0.0.53%lo:53 0.0.0.0:* users:(("systemd-resolve",pid=2,fd=1))\n'
          'LISTEN 0 4096 [::]:22 [::]:* users:(("sshd",pid=3,fd=4))\n')
    ipj = '[{"addr_info":[{"local":"104.131.180.52"},{"local":"10.17.0.5"}]}]'
    monkeypatch.setattr(agent, "run", lambda args, **kw: (0, ss if args[0] == "ss" else ipj))
    assert agent.ports() == [{"port": 22, "program": "sshd"}, {"port": 8080, "program": "docker-proxy"}]
    assert agent.addresses() == ["104.131.180.52"]


# --- phase 3: the action menu ---------------------------------------------------------------

from servers import actions as acts  # noqa: E402

_ALL = list(agent.ALL_ACTIONS)


def _ready(store, **reading):
    reading.setdefault("actions_allowed", _ALL)
    reading.setdefault("containers", [{"name": "espocrm", "state": "running", "health": "healthy",
                                       "image": "espocrm/espocrm:10.0.12-fpm"},
                                      {"name": "espocrm-daemon", "state": "running"}])
    s = _connected(store, **reading)
    s["droplet_id"] = store.servers[s["id"]]["droplet_id"] = "42"
    return store.servers[s["id"]]


class FakeSnap:
    def __init__(self, status="completed", refuse=False):
        self.status, self.refuse, self.taken = status, refuse, []

    async def snapshot_droplet(self, droplet_id, name):
        from core.digitalocean import DOError

        if self.refuse:
            raise DOError("DigitalOcean refused /droplets/42/actions (403)")
        self.taken.append((droplet_id, name))
        return {"id": 777, "status": "in-progress"}

    async def action(self, action_id):
        return {"id": action_id, "status": self.status}

    async def snapshots(self, droplet_id):
        return [{"name": n} for _, n in self.taken] if self.status == "completed" else []


def test_a_request_is_refused_in_words():
    store = MemoryServerStore()
    s = _ready(store)
    req = lambda a, conf="BMA CRM", tok="t", p=None: run(acts.request(store, s, a, p or {}, conf, "Ada", tok))  # noqa: E731
    for args, words in (
        (("format_disk",), "not an action on the menu"),
        (("reboot", "bma"), "Type the server's name, BMA CRM"),
        (("reboot", "BMA CRM", ""), "No snapshot token is set"),
        (("restart_container", "BMA CRM", "", {"container": "postgres"}), "Choose one of this server's CRM containers"),
        (("crm_patch", "BMA CRM", "t", {"tag": "11.0.1-fpm"}), "a new major version"),
        (("crm_patch", "BMA CRM", "t", {"tag": "10.0.12-fpm"}), "already runs 10.0.12-fpm"),
        (("crm_patch", "BMA CRM", "t", {"tag": "latest"}), "such as 10.0.13-fpm"),
        (("os_updates", "BMA CRM", "t", {"mode": "dist"}), "security updates only"),
    ):
        with pytest.raises(acts.ActionRefused, match=words):
            req(*args)
    # Off on the server itself (SA8), and an agent too old for the menu.
    s["last_reading"]["actions_allowed"] = ["restart_container"]
    with pytest.raises(acts.ActionRefused, match="switched off on BMA CRM itself"):
        req("clean_disk")
    del s["last_reading"]["actions_allowed"]
    with pytest.raises(acts.ActionRefused, match="too old to run actions"):
        req("clean_disk")


def test_a_minor_version_needs_agent_1_4_0():
    """SA15: the button takes a later minor version, once the server's agent
    can install one."""
    store = MemoryServerStore()
    s = _ready(store)
    s["agent_version"] = "1.3.0"
    with pytest.raises(acts.ActionRefused, match="needs agent 1.4.0"):
        run(acts.request(store, s, "crm_patch", {"tag": "10.1.5-fpm"}, "BMA CRM", "Ada", "t"))
    s["agent_version"] = "1.4.0"
    a = run(acts.request(store, s, "crm_patch", {"tag": "10.1.5-fpm"}, "BMA CRM", "Ada", "t"))
    assert a["params"] == {"tag": "10.1.5-fpm"}
    s2 = _ready(MemoryServerStore())
    s2["agent_version"] = "1.3.0"
    assert acts.check_params("crm_patch", {"tag": "10.0.13-fpm"}, s2["last_reading"], "1.3.0")


def test_one_action_at_a_time_and_no_snapshot_needed_starts_ready():
    store = MemoryServerStore()
    s = _ready(store)
    a = run(acts.request(store, s, "restart_container", {"container": "espocrm"}, "bma crm", "Ada", ""))
    assert a["state"] == "ready" and a["params"] == {"container": "espocrm"}
    with pytest.raises(acts.ActionRefused, match="still under way"):
        run(acts.request(store, s, "fix_upload_owner", {}, "BMA CRM", "Ada", ""))


def test_the_safety_copy_then_the_snapshot_then_the_run():
    store = MemoryServerStore()
    s = _ready(store)
    sent = []

    async def alert(text):
        sent.append(text)

    a = run(acts.request(store, s, "clean_disk", {}, "BMA CRM", "Ada", "t", now=T0))
    assert a["state"] == "waiting"
    handed = run(acts.hand_out(store, s, now=T0))
    assert handed == [{"id": a["id"], "action": "clean_disk", "params": {}, "step": "dump"}]
    assert run(acts.hand_out(store, s, now=T0)) == []  # never handed twice
    run(acts.take_results(store, s, [{"id": a["id"], "step": "dump", "state": "finished",
                                      "dump_path": "/var/backups/cbm-crm/x.sql.gz"}], alert, now=T0))
    assert store.action_rows[a["id"]]["state"] == "dumped"
    snap = FakeSnap(status="in-progress")
    run(acts.advance(store, snap, alert, now=T0))
    row = store.action_rows[a["id"]]
    assert row["state"] == "snapshotting" and snap.taken[0][0] == "42"
    assert row["snapshot_id"] == "sa-bma-crm-20261202-1700-clean-disk"
    snap.status = "completed"
    run(acts.advance(store, snap, alert, now=T0 + timedelta(minutes=4)))
    assert store.action_rows[a["id"]]["state"] == "ready"
    handed = run(acts.hand_out(store, s, now=T0 + timedelta(minutes=5)))
    assert handed[0]["step"] == "run"
    run(acts.take_results(store, s, [{"id": a["id"], "step": "run", "state": "finished",
                                      "output": "Freed 1.2 GB on /."}], alert))
    assert store.action_rows[a["id"]]["state"] == "finished" and sent == []


def test_a_failed_copy_or_snapshot_runs_nothing_and_alerts():
    store = MemoryServerStore()
    s = _ready(store)
    sent = []

    async def alert(text):
        sent.append(text)

    a = run(acts.request(store, s, "os_updates", {"mode": "security"}, "BMA CRM", "Ada", "t", now=T0))
    run(acts.hand_out(store, s, now=T0))
    run(acts.take_results(store, s, [{"id": a["id"], "step": "dump", "state": "failed",
                                      "output": "Access denied"}], alert, now=T0))
    row = store.action_rows[a["id"]]
    assert row["state"] == "failed" and row["output"].startswith("The database copy failed")
    assert "nothing was changed" in sent[0]
    b = run(acts.request(store, s, "reboot", {}, "BMA CRM", "Ada", "t", now=T0))
    run(acts.hand_out(store, s, now=T0))
    run(acts.take_results(store, s, [{"id": b["id"], "step": "dump", "state": "finished"}], alert, now=T0))
    run(acts.advance(store, FakeSnap(refuse=True), alert, now=T0))
    assert store.action_rows[b["id"]]["state"] == "failed"
    assert "refused the snapshot, so the action was not run" in sent[1]


def test_take_snapshot_ends_with_its_snapshot():
    store = MemoryServerStore()
    s = _ready(store)
    a = run(acts.request(store, s, "take_snapshot", {}, "BMA CRM", "Ada", "t", now=T0))
    run(acts.hand_out(store, s, now=T0))
    run(acts.take_results(store, s, [{"id": a["id"], "step": "dump", "state": "finished"}], now=T0))
    snap = FakeSnap()
    run(acts.advance(store, snap, now=T0))
    run(acts.advance(store, snap, now=T0 + timedelta(minutes=2)))
    assert store.action_rows[a["id"]]["state"] == "finished"


def test_a_reboot_holds_the_silence_alarm_and_a_stalled_step_is_given_up():
    store = MemoryServerStore()
    s = _ready(store)
    a = run(acts.request(store, s, "reboot", {}, "BMA CRM", "Ada", "t", now=T0))
    store.action_rows[a["id"]]["state"] = "ready"
    run(acts.hand_out(store, s, now=T0))
    assert store.servers[s["id"]]["silence_hold_until"] == T0 + timedelta(minutes=10)
    sent = []

    async def alert(text):
        sent.append(text)

    assert run(service.silence_check(store, 5, alert, now=T0 + timedelta(minutes=8))) == 0
    reasons = service.judge(store.servers[s["id"]], 5, now=T0 + timedelta(minutes=8))["reasons"]
    assert reasons[0].startswith("Rebooting: reports are expected again by")
    run(acts.advance(store, None, alert, now=T0 + timedelta(hours=3)))
    assert store.action_rows[a["id"]]["state"] == "failed" and "given up" in sent[0]


def test_the_report_carries_results_and_hands_out_actions():
    store = MemoryServerStore()
    s = _ready(store)
    token = "tok"
    store.servers[s["id"]]["token_hash"] = service.digest(token)
    a = run(acts.request(store, s, "fix_upload_owner", {}, "BMA CRM", "Ada", ""))
    answer = run(service.take_report(store, f"Bearer {token}", {"reading": _reading(actions_allowed=_ALL)}))
    assert answer["actions"][0]["id"] == a["id"] and answer["actions"][0]["step"] == "run"
    run(service.take_report(store, f"Bearer {token}", {
        "reading": _reading(), "action_results": [{"id": a["id"], "step": "run", "state": "finished",
                                                   "output": "done"}]}))
    assert store.action_rows[a["id"]]["state"] == "finished"


def test_running_an_action_needs_an_administrator(monkeypatch):
    store = MemoryServerStore()
    s = _ready(store)
    body = {"action": "fix_upload_owner", "confirm": "BMA CRM"}
    with TestClient(_app(monkeypatch, _MEMBER, store, SERVER_ADMIN="true")) as c:
        r = c.post(f"/servers/api/servers/{s['id']}/actions", json=body)
        assert r.status_code == 403 and r.json()["detail"] == "Only a CRM administrator can run an action on a server."
    get_settings.cache_clear()
    app = _app(monkeypatch, _ADMIN, store, SERVER_ADMIN="true")
    with TestClient(app) as c:
        r = c.post(f"/servers/api/servers/{s['id']}/actions", json={**body, "confirm": "x"})
        assert r.status_code == 400 and "Type the server's name" in r.json()["detail"]
        assert c.post(f"/servers/api/servers/{s['id']}/actions", json=body).status_code == 200
        listed = c.get(f"/servers/api/servers/{s['id']}/actions").json()["actions"]
        menu = c.get("/servers/api/servers").json()["menu"]
    assert listed[0]["label"] == "Fix upload folder ownership" and listed[0]["state"] == "ready"
    assert [m["key"] for m in menu] == list(acts.MENU)
    assert app.state.logged[-1]["action"] == "Fix upload folder ownership"


# --- phase 3: the agent's menu -------------------------------------------------------------


def test_the_agent_honours_its_actions_file(monkeypatch, tmp_path):
    conf = tmp_path / "actions.conf"
    monkeypatch.setattr(agent, "ACTIONS_CONF", str(conf))
    assert agent.allowed_actions() == _ALL  # no file: every action
    conf.write_text("# comment\nrestart_container\n# reboot\nclean_disk  # tidy\nmystery\n")
    assert agent.allowed_actions() == ["restart_container", "clean_disk"]

    class Ctx:
        cdir = data_dir = None

    r = agent.execute({"id": "a1", "action": "reboot", "step": "run"}, Ctx())
    assert r["state"] == "refused" and "switched off on this server" in r["output"]


def test_the_agent_refuses_a_patch_that_is_not_one(monkeypatch):
    monkeypatch.setattr(agent, "_image_tag", lambda name: "10.0.12-fpm")

    class Ctx:
        cdir = "/var/www/espocrm"
        data_dir = None

    for tag in ("11.0.0-fpm", "10.0.12-fpm", "10.0.11-fpm", "9.4.0-fpm", "fpm"):
        ok, out = agent.act_crm_patch({"tag": tag}, Ctx())
        assert not ok and out.startswith("Refused:"), tag


# --- phase 8: Apply a CRM patch fixed (agent 1.4.0) ----------------------------------------


def _patch(monkeypatch, tmp_path, tag="10.1.6-fpm", **docker):
    """Run act_crm_patch against a fake server; (ok, output, fake, folders)."""
    cdir = tmp_path / "espocrm"
    cdir.mkdir()
    (cdir / "docker-compose.yml").write_text(
        "services:\n  espocrm:\n    image: espocrm/espocrm:10.1.5-fpm\n"
        "  espocrm-daemon:\n    image: espocrm/espocrm:10.1.5-fpm\n"
        "  espocrm-websocket:\n    image: espocrm/espocrm:10.1.5-fpm\n"
        "  espocrm-db:\n    image: mariadb@sha256:b1c7bf836e64\n")
    data = tmp_path / "persistent" / "data"
    (data / "cache" / "application").mkdir(parents=True)
    (data / "cache" / "application" / "x.php").write_text("<?php")
    (data / "config.php").write_text("<?php")
    fake = FakeDocker(**docker)
    fake.new_version = tag.split("-")[0]
    monkeypatch.setattr(agent, "run", fake)
    monkeypatch.setattr(agent, "_wait", lambda s: None)

    class Ctx:
        pass

    ctx = Ctx()
    ctx.cdir, ctx.data_dir = str(cdir), str(data)
    ok, out = agent.act_crm_patch({"tag": tag}, ctx)
    return ok, out, fake, cdir, data


def test_a_patch_finishes_on_a_server_without_a_health_check(monkeypatch, tmp_path):
    """Fault 1: Cleveland's production has no health check; 12-06-26 11:32
    read Failed after a working patch."""
    ok, out, fake, cdir, data = _patch(monkeypatch, tmp_path, health="")
    assert ok, out
    assert "The CRM runs EspoCRM 10.1.6." in out and "Cron is enabled: FAIL" in out
    assert "image: espocrm/espocrm:10.1.6-fpm" in (cdir / "docker-compose.yml").read_text()
    assert "mariadb@sha256:b1c7bf836e64" in (cdir / "docker-compose.yml").read_text()
    assert list((data / "cache").iterdir()) == [] and (data / "config.php").exists()


def test_a_patch_finishes_the_same_way_with_a_health_check(monkeypatch, tmp_path):
    ok, out, *_ = _patch(monkeypatch, tmp_path, health="starting")
    assert ok and "its health check reads starting" in out


def test_a_minor_version_is_installed_by_the_agent(monkeypatch, tmp_path):
    ok, out, *_ = _patch(monkeypatch, tmp_path, tag="10.2.0-fpm")
    assert ok, out


def test_the_database_is_never_started_by_a_patch(monkeypatch, tmp_path):
    """Fault 2: every compose up and run carries --no-deps and never names
    the database."""
    ok, out, fake, *_ = _patch(monkeypatch, tmp_path)
    assert ok and fake.ups()
    for c in fake.ups() + [c for c in fake.calls if c[:3] == ["docker", "compose", "run"]]:
        assert "--no-deps" in c and "espocrm-db" not in c, c
    assert not any("espocrm-db" in c for c in fake.calls if "config" not in c)


def test_nginx_is_restarted_after_the_crm_is_ready(monkeypatch, tmp_path):
    """Fault 3: nginx keeps the old address and answers 502 until restarted."""
    ok, out, fake, *_ = _patch(monkeypatch, tmp_path)
    order = [" ".join(c) for c in fake.calls]
    ready = max(i for i, c in enumerate(order) if c.startswith("docker logs"))
    nginx = order.index("docker restart espocrm-nginx")
    up_crm = order.index("docker compose up -d --no-deps espocrm")
    assert ok and up_crm < ready < nginx


def test_the_cache_is_emptied_and_the_crm_proven_installed_before_the_start(monkeypatch, tmp_path):
    ok, out, fake, *_ = _patch(monkeypatch, tmp_path)
    order = [" ".join(c) for c in fake.calls]
    stop = next(i for i, c in enumerate(order) if c.startswith("docker compose stop"))
    check = next(i for i, c in enumerate(order) if c.startswith("docker compose run"))
    up_crm = order.index("docker compose up -d --no-deps espocrm")
    assert ok and stop < check < up_crm
    assert order[check].endswith("--entrypoint bin/command espocrm config:get isInstalled")


def test_a_crm_not_reported_installed_is_never_started_on_the_new_release(monkeypatch, tmp_path):
    ok, out, fake, cdir, _ = _patch(monkeypatch, tmp_path, installed="false")
    assert not ok and "did not report the CRM installed" in out and "started again" in out
    assert "10.1.5-fpm" in (cdir / "docker-compose.yml").read_text()
    assert "docker compose up -d --no-deps espocrm" not in [" ".join(c) for c in fake.calls]


def test_a_new_release_that_does_not_run_is_not_called_an_install(monkeypatch, tmp_path):
    """Stop 8.3, 12-06-26: the copy's 10.1.5 image had a 0-byte bin/command."""
    ok, out, fake, cdir, _ = _patch(monkeypatch, tmp_path, installed="exec bin/command: exec format error")
    assert not ok and "did not run here" in out and "exec format error" in out
    assert "install action" not in out and "started again" in out
    assert "10.1.5-fpm" in (cdir / "docker-compose.yml").read_text()


def test_a_failed_migration_is_reported_in_words(monkeypatch, tmp_path):
    """Fault 4: the image's entrypoint prints this and restarts in a loop."""
    log = ('info: Running "migrate" action.\nerror: Migration failed: customizations may be '
           'incompatible with the new version.\n')
    ok, out, fake, *_ = _patch(monkeypatch, tmp_path, start_log=log)
    assert not ok and "could not move the database to 10.1.6-fpm" in out
    assert "docker restart espocrm-nginx" not in [" ".join(c) for c in fake.calls]


def test_an_install_action_is_reported_in_words(monkeypatch, tmp_path):
    ok, out, *_ = _patch(monkeypatch, tmp_path, start_log='info: Running "install" action.\n')
    assert not ok and "ran its install action" in out


def test_app_check_decides_but_never_on_cron(monkeypatch, tmp_path):
    """SA16: the cron line is shown, never decides; any other failing line does."""
    bad = "Migration not needed: OK\nDatabase: \x1b[31mFAIL\x1b[0m\nCron is enabled: OK\n"
    ok, out, *_ = _patch(monkeypatch, tmp_path, app_check=bad)
    assert not ok and "app-check failed: Database: FAIL." in out
    assert agent.app_check_failures("Cron is enabled: FAIL\nDatabase: OK")[1] == []


def test_a_version_that_reads_back_wrong_fails(monkeypatch, tmp_path):
    ok, out, *_ = _patch(monkeypatch, tmp_path, version="10.1.5")
    assert not ok and "reports version 10.1.5, not 10.1.6" in out


def test_a_compose_file_that_does_not_parse_is_put_back(monkeypatch, tmp_path):
    ok, out, fake, cdir, _ = _patch(monkeypatch, tmp_path, config_ok=False)
    assert not ok and out.splitlines()[-1].startswith("Refused:")
    assert "10.1.5-fpm" in (cdir / "docker-compose.yml").read_text()
    assert not fake.ups() and not any(c[:3] == ["docker", "compose", "stop"] for c in fake.calls)


def test_every_command_has_its_standard_input_closed(monkeypatch):
    """Fault 5: a command never reads or waits on the agent's own input."""
    seen = []

    class R:
        returncode, stdout = 0, b""

    def fake_run(args, **kw):
        seen.append(kw)
        return R()

    monkeypatch.setattr(agent.subprocess, "run", fake_run)
    agent.run(["true"])
    agent.run(["cat"], input_bytes=b"x")
    assert seen[0]["stdin"] is agent.subprocess.DEVNULL and "input" not in seen[0]
    assert seen[1]["input"] == b"x" and "stdin" not in seen[1]
    src = (ROOT / "server_agent" / "cbm_server_agent.py").read_text()
    assert src.count("subprocess.Popen(") == src.count("stdin=subprocess.DEVNULL, stdout=subprocess.PIPE")


def test_the_agents_safety_copy_step(monkeypatch):
    monkeypatch.setattr(agent, "write_dump", lambda st, reason: {"ok": True, "path": f"/x/{reason}.sql.gz",
                                                                 "bytes": 31_000_000})

    class Ctx:
        cdir = data_dir = None

    r = agent.execute({"id": "a2", "action": "clean_disk", "step": "dump"}, Ctx())
    assert r == {"id": "a2", "step": "dump", "state": "finished", "dump_path": "/x/before-clean-disk.sql.gz",
                 "output": "Database copy /x/before-clean-disk.sql.gz (31 MB)."}


def test_a_snapshot_name_always_fits_its_column():
    long = {"name": "Business Mentors Association CRM — the main one in New York"}
    for action in acts.MENU:
        name = acts.snapshot_name(long, action, T0)
        assert len(name) <= acts.SNAPSHOT_NAME_MAX, name
        assert name.endswith("-20261202-1700-" + action.replace("_", "-"))


def test_a_failed_write_after_the_snapshot_never_asks_twice():
    """Stop 3, 12-02-26: the write after DigitalOcean accepted the snapshot
    failed (a name too long for its column), the row stayed dumped, and the
    next pass asked again — 20 snapshots in 20 minutes."""
    store = MemoryServerStore()
    s = _ready(store)
    a = run(acts.request(store, s, "take_snapshot", {}, "BMA CRM", "Ada", "t", now=T0))
    store.action_rows[a["id"]]["state"] = "dumped"
    real = store.update_action

    async def flaky(action_id, now=None, **values):
        if "do_action_id" in values:
            raise RuntimeError("value too long for type character varying(32)")
        await real(action_id, now=now, **values)

    store.update_action = flaky
    snap = FakeSnap(status="in-progress")
    for minute in range(5):
        run(acts.advance(store, snap, now=T0 + timedelta(minutes=minute)))
    assert len(snap.taken) == 1
    assert store.action_rows[a["id"]]["state"] == "snapshotting"
    snap.status = "completed"  # found by its name, though its id was never stored
    run(acts.advance(store, snap, now=T0 + timedelta(minutes=6)))
    assert store.action_rows[a["id"]]["state"] == "finished" and len(snap.taken) == 1


def test_a_stale_copy_is_never_followed_by_a_snapshot():
    store = MemoryServerStore()
    s = _ready(store)
    a = run(acts.request(store, s, "take_snapshot", {}, "BMA CRM", "Ada", "t", now=T0))
    store.action_rows[a["id"]].update(state="dumped", step_at=T0)
    snap = FakeSnap()
    run(acts.advance(store, snap, now=T0 + timedelta(minutes=11)))
    assert snap.taken == [] and store.action_rows[a["id"]]["state"] == "failed"
    assert "more than 10 minutes old" in store.action_rows[a["id"]]["output"]


# --- phase 5b: the Set up panel -------------------------------------------------------------


def test_the_set_up_steps_in_order():
    store = MemoryServerStore()
    steps = service.setup_steps(Settings(), [])
    assert [(s["key"], s["done"]) for s in steps] == [
        ("read_token", False), ("snapshot_token", False), ("server", False)]
    s, _ = run(service.add_server(store, "BMA CRM", "Ada"))
    steps = service.setup_steps(Settings(do_api_token="r", do_snapshot_token="s"), run(store.list_servers()))
    assert [(x["key"].split(":")[0], x["done"]) for x in steps] == [
        ("read_token", True), ("snapshot_token", True), ("server", True), ("connect", False)]
    assert "BMA CRM" in steps[-1]["text"]
    # Not hosted at DigitalOcean: no token steps.
    assert [x["key"] for x in service.setup_steps(Settings(digitalocean_in_use=False), [])] == ["server"]


def test_the_page_carries_its_set_up(monkeypatch):
    with TestClient(_app(monkeypatch, _MEMBER, SERVER_ADMIN="true", INTEGRATIONS_TAB="true")) as c:
        body = c.get("/servers/api/servers").json()
    assert body["setupLink"] == "/setup/#integrations/digitalocean/wizard"
    assert [x["key"] for x in body["setup"]] == ["read_token", "snapshot_token", "server"]


def test_a_refused_digitalocean_read_is_a_reason():
    server = _connected(MemoryServerStore())
    cloud = {"errors": {"droplet": "DigitalOcean refused /droplets/42 (401)", "backups": "x"}}
    j = service.judge(server, service.Limits(), "1.0.0", now=T0 + timedelta(minutes=1), cloud=cloud)
    assert j["level"] == "amber" and j["reasons"][0].startswith("DigitalOcean could not be read (backups, droplet)")


# --- freshness: never show an old DigitalOcean read as current ------------------------------


def test_the_page_reads_digitalocean_when_its_read_is_old_or_missing():
    store = MemoryServerStore()
    s = _connected(store)
    store.servers[s["id"]]["droplet_id"] = "42"
    calls = []

    async def poller(st, settings):
        calls.append(1)

    tok = Settings(do_api_token="t")
    assert run(cloud.refresh_if_stale(store, Settings(), now=T0, poller=poller)) is False  # no token
    assert run(cloud.refresh_if_stale(store, tok, now=T0, poller=poller)) is True          # nothing stored
    for key in ("account", "hosting", "droplet:42"):
        run(store.put_cloud(key, {"x": 1}, now=T0))
    assert run(cloud.refresh_if_stale(store, tok, now=T0 + timedelta(seconds=30), poller=poller)) is False
    assert run(cloud.refresh_if_stale(store, tok, now=T0 + timedelta(seconds=61), poller=poller)) is True
    assert len(calls) == 2


def test_an_old_read_is_shown_as_not_current_never_as_fact():
    fresh = {"droplet": {"backups_on": False}, "read_at": T0}
    assert cloud.mark_stale(fresh, now=T0 + timedelta(seconds=100)) is fresh
    old = cloud.mark_stale(fresh, now=T0 + timedelta(seconds=121))
    assert old == {"stale": True, "read_at": T0}
    server = _connected(MemoryServerStore())
    reasons = service.judge(server, service.Limits(), "1.0.0", now=T0 + timedelta(minutes=1), cloud=old)["reasons"]
    assert reasons[0].startswith("DigitalOcean's view is not current: last read 12-02-26 17:00 UTC")
    assert not any("backups are switched off" in r for r in reasons)


# --- Phase 7: the CRM version and newer releases (SA14) ------------------------

def _crm_reading(image):
    return {"containers": [{"name": "espocrm", "image": image, "state": "running"},
                           {"name": "espocrm-db", "image": "mariadb:latest", "state": "running"}]}


def test_release_kinds_are_told_apart():
    r = releases.compare("10.0.12-fpm", HUB_TAGS)
    assert (r["version"], r["patch"], r["minor"], r["major"]) == ("10.0.12", "10.0.13", "10.1.5", None)
    r = releases.compare("9.3.10-fpm", HUB_TAGS)
    assert (r["patch"], r["minor"], r["major"]) == ("9.3.11", None, "10.1.5")
    r = releases.compare("10.1.5-fpm", HUB_TAGS)
    assert (r["patch"], r["minor"], r["major"]) == (None, None, None)
    assert r["checked"] is True


def test_moving_tags_never_count():
    # A moving tag on the server is not a version, and moving tags on Docker Hub are ignored.
    r = releases.compare("fpm", ["10-fpm", "10.1-fpm", "10.1.5-fpm"])
    assert r["exact"] is False and r["version"] is None and r["patch"] is None
    r = releases.compare("10.0.12-fpm", ["10-fpm", "10.0-fpm", "11-fpm"])
    assert (r["patch"], r["minor"], r["major"]) == (None, None, None)


def test_unknown_list_shows_no_release():
    r = releases.compare("10.0.12-fpm", None)
    assert r["checked"] is False and r["version"] == "10.0.12" and r["patch"] is None


def test_crm_image_reads_the_espocrm_container():
    assert releases.crm_image(_crm_reading("espocrm/espocrm:10.0.12-fpm")) == "10.0.12-fpm"
    assert releases.crm_image({"containers": [{"name": "espocrm-db", "image": "mariadb:latest"}]}) == ""
    assert releases.crm_image(None) == ""


def test_docker_hub_is_read_at_most_every_six_hours():
    calls = []

    async def hub():
        calls.append(1)
        return ["10.0.13-fpm"]

    run(releases.refresh_if_stale(now=T0, fetcher=hub))
    run(releases.refresh_if_stale(now=T0 + timedelta(hours=5), fetcher=hub))
    assert len(calls) == 1
    run(releases.refresh_if_stale(now=T0 + timedelta(hours=6, seconds=1), fetcher=hub))
    assert len(calls) == 2
    assert releases.page_state()["error"] is None


def test_a_failed_read_says_so_and_never_shows_an_old_list_as_current():
    async def good():
        return ["10.0.13-fpm"]

    async def bad():
        raise RuntimeError("no route")

    run(releases.refresh_if_stale(now=T0, fetcher=good))
    run(releases.refresh_if_stale(now=T0 + timedelta(hours=7), fetcher=bad))
    state = releases.page_state()
    assert state["error"] == "Could not check for newer releases"
    assert state["checkedAt"] == (T0 + timedelta(hours=7)).isoformat()
    # Retried after ten minutes, not six hours.
    run(releases.refresh_if_stale(now=T0 + timedelta(hours=7, minutes=11), fetcher=good))
    assert releases.page_state()["error"] is None


def test_a_newer_release_never_turns_a_server_amber():
    # SA14: page only. Nothing about releases is a condition, so no reason and no alert.
    src = inspect.getsource(service)
    assert "releases" not in src and "crm_release" not in src


def test_the_page_carries_each_servers_release(monkeypatch):
    store = MemoryServerStore()
    sid = run(store.create_server("BMA CRM", "x" * 64, T0 + timedelta(days=1), "Ada"))["id"]
    run(store.record_report(sid, _crm_reading("espocrm/espocrm:10.0.12-fpm"), "1.3.0"))
    with TestClient(_app(monkeypatch, _MEMBER, store, SERVER_ADMIN="true")) as c:
        body = c.get("/servers/api/servers").json()
    rel = body["servers"][0]["crm_release"]
    assert (rel["version"], rel["patch"], rel["minor"]) == ("10.0.12", "10.0.13", "10.1.5")
    assert body["releases"]["error"] is None and body["releases"]["checkedAt"]



def test_fetch_tags_pages_and_keeps_only_exact_releases():
    import httpx

    pages = {
        None: {"results": [{"name": "10-fpm"}, {"name": "10.1.5-fpm"}, {"name": "10.1.5-apache"}],
               "next": "https://hub.docker.com/v2/next-page"},
        "next-page": {"results": [{"name": "9.3.11-fpm"}, {"name": "fpm"}], "next": None},
    }

    def handler(request):
        key = "next-page" if request.url.path.endswith("next-page") else None
        return httpx.Response(200, json=pages[key])

    tags = run(_REAL_FETCH_TAGS(transport=httpx.MockTransport(handler)))
    assert tags == ["10.1.5-fpm", "9.3.11-fpm"]
