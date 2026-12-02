"""The Server Administration store against real Postgres
(prds/server-admin-plan.md § 4.3). Skipped unless TEST_DATABASE_URL is set
(same Postgres as test_store_pg.py)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

from core.store import make_async_engine
from servers import service
from servers.store import (ServerStore, server, server_action, server_cloud, server_reading,
                           server_reading_hourly)

_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not _URL, reason="set TEST_DATABASE_URL to run")
_TABLES = (server, server_reading, server_reading_hourly, server_action, server_cloud)
T0 = datetime(2026, 12, 2, 17, 0, tzinfo=timezone.utc)


async def _fresh() -> ServerStore:
    engine = make_async_engine(_URL)
    async with engine.begin() as conn:
        for t in _TABLES:
            await conn.run_sync(lambda c, t=t: t.drop(c, checkfirst=True))
            await conn.run_sync(lambda c, t=t: t.create(c))
    await engine.dispose()
    return ServerStore(_URL)


async def test_enroll_report_silence_roll_up_and_remove():
    store = await _fresh()
    s, code = await service.add_server(store, "BMA CRM", "Ada", now=T0)
    assert (await store.find_by_code(service.digest(code)))["id"] == s["id"]
    answer = await service.take_report(
        store, "", {"enrollment_code": code, "agent_version": "1.0.0",
                    "reading": {"cpu_percent": 10.0, "errors": {"hash": "h", "lines": ["ERROR x"]}}},
        now=T0 + timedelta(minutes=1))
    token = answer["token"]
    row = await store.find_by_token(service.digest(token))
    assert row["last_errors"] == ["ERROR x"] and row["last_reading"]["errors"] == {"hash": "h"}
    assert row["enroll_code_hash"] is None and row["agent_version"] == "1.0.0"
    await service.take_report(store, f"Bearer {token}", {"reading": {"cpu_percent": 30.0}},
                              now=T0 + timedelta(minutes=2))
    sent = []

    async def alert(text):
        sent.append(text)

    assert await service.silence_check(store, 5, alert, now=T0 + timedelta(minutes=20)) == 1
    assert (await store.get_server(s["id"]))["silence_alerted_at"] is not None
    assert await service.roll_up(store, now=T0 + timedelta(hours=1, minutes=1)) == 1
    hours = await store.hours(s["id"], T0)
    assert hours[0]["figures"]["cpu_avg"] == 20.0
    assert await store.remove(s["id"]) is True
    assert await store.find_by_token(service.digest(token)) is None
    assert await store.list_servers() == []


async def test_cloud_reads_replace_by_key_and_alert_state_is_kept():
    store = await _fresh()
    s, _ = await service.add_server(store, "BMA CRM", "Ada", now=T0)
    await store.put_cloud("account", {"month_to_date_usage": "1.00"}, now=T0)
    await store.put_cloud("account", {"month_to_date_usage": "2.00"}, now=T0 + timedelta(minutes=5))
    cloud = await store.cloud()
    assert cloud["account"]["month_to_date_usage"] == "2.00"
    await store.set_alert_state(s["id"], {"disk:/": {"since": "x", "sent": True}})
    await store.set_droplet(s["id"], "42")
    row = await store.get_server(s["id"])
    assert row["alert_state"]["disk:/"]["sent"] is True and row["droplet_id"] == "42"


async def test_actions_are_stored_moved_and_listed():
    store = await _fresh()
    s, _ = await service.add_server(store, "BMA CRM", "Ada", now=T0)
    a = await store.add_action(s["id"], "crm_patch", {"tag": "10.0.13-fpm"}, "Ada", "waiting", now=T0)
    assert a["params"] == {"tag": "10.0.13-fpm"} and a["state"] == "waiting"
    await store.update_action(a["id"], now=T0 + timedelta(minutes=1), state="dumped",
                              dump_path="/var/backups/cbm-crm/x.sql.gz", output="x" * 30000)
    row = await store.get_action(a["id"])
    assert row["state"] == "dumped" and len(row["output"]) == 20000 and row["dump_path"].endswith("x.sql.gz")
    assert [r["id"] for r in await store.actions(s["id"], states=["dumped"])] == [a["id"]]
    assert await store.actions(states=["finished"]) == []
    await store.set_silence_hold(s["id"], T0)
    assert (await store.get_server(s["id"]))["silence_hold_until"] == T0
