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

    async def create_server(self, name, code_hash, expires_at, created_by="", now=None):
        sid = str(uuid.uuid4())
        self.servers[sid] = {
            "id": sid, "name": name, "droplet_id": "", "created_at": now or _now(),
            "created_by": created_by, "enroll_code_hash": code_hash,
            "enroll_expires_at": expires_at, "token_hash": None, "enrolled_at": None,
            "removed_at": None, "last_report_at": None, "agent_version": "",
            "last_reading": {}, "last_errors": [], "silence_alerted_at": None,
            "alert_state": {}}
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
