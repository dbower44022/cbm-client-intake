"""An in-memory twin of ``servers.store.ServerStore`` for tests."""

from __future__ import annotations

import copy
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional


def _now() -> datetime:
    return datetime.now(timezone.utc)


class MemoryServerStore:
    def __init__(self) -> None:
        self.servers: dict[str, dict[str, Any]] = {}
        self.reading_rows: list[dict[str, Any]] = []
        self.hour_rows: list[dict[str, Any]] = []
        self.cloud_rows: dict[str, dict[str, Any]] = {}
        self.action_rows: dict[str, dict[str, Any]] = {}

    async def create_server(self, name, code_hash, expires_at, created_by="", now=None):
        sid = str(uuid.uuid4())
        self.servers[sid] = {
            "id": sid, "name": name, "droplet_id": "", "created_at": now or _now(),
            "created_by": created_by, "enroll_code_hash": code_hash,
            "enroll_expires_at": expires_at, "token_hash": None, "enrolled_at": None,
            "removed_at": None, "last_report_at": None, "agent_version": "",
            "last_reading": {}, "last_errors": [], "silence_alerted_at": None,
            "alert_state": {}, "silence_hold_until": None}
        return copy.deepcopy(self.servers[sid])

    async def get_server(self, server_id):
        s = self.servers.get(server_id)
        return copy.deepcopy(s) if s else None

    async def list_servers(self):
        return [copy.deepcopy(s) for s in sorted(self.servers.values(), key=lambda s: s["name"])
                if s["removed_at"] is None]

    async def find_by_token(self, token_hash):
        for s in self.servers.values():
            if s["token_hash"] == token_hash and s["removed_at"] is None:
                return copy.deepcopy(s)
        return None

    async def find_by_code(self, code_hash):
        for s in self.servers.values():
            if s["enroll_code_hash"] == code_hash and s["removed_at"] is None:
                return copy.deepcopy(s)
        return None

    async def new_code(self, server_id, code_hash, expires_at):
        self.servers[server_id].update(enroll_code_hash=code_hash, enroll_expires_at=expires_at)

    async def enroll(self, server_id, token_hash, now=None):
        self.servers[server_id].update(token_hash=token_hash, enrolled_at=now or _now(),
                                       enroll_code_hash=None, enroll_expires_at=None)

    async def remove(self, server_id, now=None):
        s = self.servers.get(server_id)
        if not s or s["removed_at"]:
            return False
        s.update(removed_at=now or _now(), token_hash=None, enroll_code_hash=None)
        return True

    async def record_report(self, server_id, reading, agent_version, errors=None, now=None):
        when = now or _now()
        self.reading_rows.append({"server_id": server_id, "taken_at": when,
                                  "reading": copy.deepcopy(reading)})
        s = self.servers[server_id]
        s.update(last_report_at=when, agent_version=agent_version, last_reading=copy.deepcopy(reading))
        if errors is not None:
            s["last_errors"] = list(errors)

    async def set_silence(self, server_id, alerted_at):
        self.servers[server_id]["silence_alerted_at"] = alerted_at

    async def set_alert_state(self, server_id, state):
        self.servers[server_id]["alert_state"] = copy.deepcopy(state)

    async def set_droplet(self, server_id, droplet_id):
        self.servers[server_id]["droplet_id"] = droplet_id

    async def put_cloud(self, key, value, now=None):
        self.cloud_rows[key] = {**copy.deepcopy(value), "read_at": now or _now()}

    async def cloud(self):
        return copy.deepcopy(self.cloud_rows)

    async def set_silence_hold(self, server_id, until):
        self.servers[server_id]["silence_hold_until"] = until

    async def add_action(self, server_id, action, params, asked_by, state, now=None):
        aid = str(uuid.uuid4())
        when = now or _now()
        self.action_rows[aid] = {"id": aid, "server_id": server_id, "action": action,
                                 "params": copy.deepcopy(params), "asked_by": asked_by,
                                 "asked_at": when, "snapshot_id": "", "state": state,
                                 "finished_at": None, "output": "", "step_at": when,
                                 "do_action_id": "", "dump_path": ""}
        return copy.deepcopy(self.action_rows[aid])

    async def get_action(self, action_id):
        a = self.action_rows.get(action_id)
        return copy.deepcopy(a) if a else None

    async def actions(self, server_id=None, states=None, limit=200):
        rows = [a for a in self.action_rows.values()
                if (not server_id or a["server_id"] == server_id) and (not states or a["state"] in states)]
        return [copy.deepcopy(a) for a in sorted(rows, key=lambda a: a["asked_at"], reverse=True)][:limit]

    async def update_action(self, action_id, now=None, **values):
        values["step_at"] = now or _now()
        if "output" in values:
            values["output"] = str(values["output"] or "")[-20000:]
        self.action_rows[action_id].update(values)

    async def readings(self, server_id, since, until=None):
        return [copy.deepcopy(r) for r in self.reading_rows
                if r["server_id"] == server_id and r["taken_at"] >= since
                and (until is None or r["taken_at"] < until)]

    async def last_hour_rolled(self, server_id):
        hours = [h["hour"] for h in self.hour_rows if h["server_id"] == server_id]
        return max(hours) if hours else None

    async def save_hour(self, server_id, hour, figures):
        self.hour_rows.append({"server_id": server_id, "hour": hour, "figures": figures})

    async def hours(self, server_id, since):
        return [h for h in self.hour_rows if h["server_id"] == server_id and h["hour"] >= since]

    async def prune(self, now=None):
        when = now or _now()
        before = len(self.reading_rows), len(self.hour_rows)
        self.reading_rows = [r for r in self.reading_rows if r["taken_at"] >= when - timedelta(days=7)]
        self.hour_rows = [h for h in self.hour_rows if h["hour"] >= when - timedelta(days=365)]
        return before[0] - len(self.reading_rows), before[1] - len(self.hour_rows)


class FakeDocker:
    """Stands in for the agent's ``run`` during *Apply a CRM patch* (plan
    phase 8): answers each Docker command as a server would, and records
    every command in ``calls``."""

    def __init__(self, tag="10.1.5-fpm", installed="true", start_log=None, health="",
                 app_check=None, version=None, config_ok=True):
        self.tag, self.installed, self.health = tag, installed, health
        self.start_log = start_log if start_log is not None else (
            'info: Running "migrate" action.\nCompleted.\n'
            "[06-Dec-2026 20:55:01] NOTICE: fpm is running, pid 1\n"
            "[06-Dec-2026 20:55:01] NOTICE: ready to handle connections\n")
        self.app_check = app_check if app_check is not None else (
            "Migration not needed: \x1b[32mOK\x1b[0m\nDatabase: \x1b[32mOK\x1b[0m\n"
            "Not in maintenance mode: \x1b[32mOK\x1b[0m\nCron is enabled: \x1b[31mFAIL\x1b[0m\n")
        self.version, self.config_ok = version, config_ok
        self.calls: list[list[str]] = []

    def __call__(self, args, timeout=20, input_bytes=None, cwd=None, env=None):
        self.calls.append(list(args))
        a = list(args)
        if a[:3] == ["docker", "inspect", "--format"] and "Health" in a[3]:
            return 0, self.health
        if a[:3] == ["docker", "inspect", "--format"]:
            return 0, f"espocrm/espocrm:{self.tag}"
        if a[:3] == ["docker", "compose", "config"]:
            if "--services" in a:
                return 0, "espocrm-db\nespocrm\nespocrm-daemon\nespocrm-websocket\nespocrm-nginx\n"
            return (0, "") if self.config_ok else (1, "yaml: line 3: mapping values are not allowed")
        if a[:3] == ["docker", "compose", "run"]:
            return 0, self.installed + "\n"
        if a[:2] == ["docker", "logs"]:
            return 0, self.start_log
        if a[:3] == ["docker", "exec", "espocrm"] and "app-check" in a:
            return (0 if "FAIL" not in self.app_check else 1), self.app_check
        if a[:3] == ["docker", "exec", "espocrm"] and "version" in a:
            return 0, (self.version or self.new_version) + "\n"
        return 0, ""

    new_version = ""

    def ups(self):
        return [c for c in self.calls if c[:3] == ["docker", "compose", "up"]]
