"""Feature readiness shows every worker switch that differs (#133, 12-21-26).

Seen on the Association 12-21-26 03:55 UTC: ``/setup/api/readiness`` returned
"Nightly sandbox wipe is off for the web part and on for the worker." in
``workerSwitchMismatches``, and the page said nothing. A mismatch line was
attached only to a card with the same switch, no card has
``sandbox_nightly_reset``, and the page script never drew the list.

Two repairs: the page draws every difference at the top, from the payload's
``workerSwitches``; and a switch only the worker reads names the worker on and
the web part off as expected, since there the web part's value is never used.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from core import settings_registry, worker_switches
from core.config import Settings, get_settings
from setup import readiness as setup_readiness

ROOT = Path(__file__).resolve().parents[1]
SETUP_JS = (ROOT / "setup" / "frontend" / "app.js").read_text()


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Store:
    def __init__(self, switches):
        self.switches = switches

    async def metrics(self):
        return {"workerHeartbeatAgeSeconds": 5}

    async def worker_report(self):
        return {"beatAt": None, "ageSeconds": 5, "switches": self.switches}


async def _none(settings):
    return None


# --- which switches only the worker reads ---------------------------------------

_SETTING_OF = {"events_attendance": "events_attendance_seconds"}


def test_worker_only_follows_the_settings_registry():
    """A switch is worker-only exactly when its System Settings entry says the
    worker reads it, so a change of component there cannot leave this stale."""
    components = {spec.key: spec.component for spec in settings_registry.SETTINGS}
    from_registry = {
        key for key, _ in worker_switches.SWITCHES
        if components.get(_SETTING_OF.get(key, key)) == "worker"
    }
    assert from_registry == set(worker_switches.WORKER_ONLY)
    assert "sandbox_nightly_reset" in worker_switches.WORKER_ONLY


# --- the words -------------------------------------------------------------------


def _row(web: Settings, **worker_values):
    worker = {**worker_switches.snapshot(web), **worker_values}
    [row] = worker_switches.mismatches(web, worker)
    return row


def test_the_wipe_on_the_worker_alone_is_named_as_expected():
    row = _row(Settings(sandbox_nightly_reset=False), sandbox_nightly_reset=True)
    assert row["expected"] is True
    assert worker_switches.words(row) == (
        "Nightly sandbox wipe is on for the worker, which runs it. Only the worker "
        "reads this switch, so off for the web part is expected; System Settings "
        "shows the web part's value.")


def test_the_wipe_on_the_web_part_alone_is_a_fault():
    row = _row(Settings(sandbox_nightly_reset=True), sandbox_nightly_reset=False)
    assert row["expected"] is False
    assert worker_switches.words(row) == (
        "Nightly sandbox wipe is on for the web part and off for the worker. Only "
        "the worker runs it, so it is not running.")


def test_a_switch_both_parts_read_keeps_its_words():
    row = _row(Settings(gmail_sync=False), gmail_sync=True)
    assert row["expected"] is False
    assert worker_switches.words(row) == (
        "Gmail conversation sync is off for the web part and on for the worker.")


# --- the payload -----------------------------------------------------------------


async def test_a_mismatch_with_no_card_reaches_the_payload_as_a_row(monkeypatch):
    monkeypatch.setattr(setup_readiness, "_crm_snapshot", _none)
    settings = Settings(sandbox_nightly_reset=False)
    worker = {**worker_switches.snapshot(settings), "sandbox_nightly_reset": True}
    payload = await setup_readiness.readiness_payload(settings, Store(worker), None)
    [row] = payload["workerSwitches"]
    assert row["key"] == "sandbox_nightly_reset"
    assert row["expected"] is True
    assert row["cards"] == []
    assert row["text"].startswith("Nightly sandbox wipe is on for the worker")
    assert payload["workerSwitchMismatches"] == [row["text"]]
    # No card turns red over an expected difference.
    assert not any(c.get("kind") == "worker" and c["ok"] is False
                   for f in payload["features"] for c in f["checks"])


async def test_a_mismatch_on_a_card_is_listed_too_and_names_the_card(monkeypatch):
    monkeypatch.setattr(setup_readiness, "_crm_snapshot", _none)
    settings = Settings(events_enabled=True, gmail_sync=True,
                        ops_mailbox="info@example.org", events_confirmations=True)
    worker = {**worker_switches.snapshot(settings), "events_enabled": False}
    payload = await setup_readiness.readiness_payload(settings, Store(worker), None)
    [row] = payload["workerSwitches"]
    assert row["key"] == "events_enabled" and row["expected"] is False
    events = next(f for f in payload["features"] if f["key"] == "events")
    assert row["cards"] == [events["name"]]


async def test_no_worker_report_means_no_rows(monkeypatch):
    monkeypatch.setattr(setup_readiness, "_crm_snapshot", _none)
    payload = await setup_readiness.readiness_payload(Settings(), None, None)
    assert payload["workerSwitches"] == []


# --- the page script ---------------------------------------------------------------


def _js_function(src: str, name: str) -> str:
    start = src.index("function " + name + "(")
    depth = 0
    for j in range(src.index("{", start), len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError("unbalanced " + name)


def _node(tmp_path: Path, code: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    script = tmp_path / "run.js"
    script.write_text(code)
    out = subprocess.run([node, str(script)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_the_page_draws_every_row_in_the_servers_words(tmp_path):
    code = "\n".join(_js_function(SETUP_JS, n)
                     for n in ("esc", "checkIcon", "renderWorkerSwitches")) + """
console.log(JSON.stringify([
  renderWorkerSwitches([]),
  renderWorkerSwitches(undefined),
  renderWorkerSwitches([{text: "Nightly sandbox wipe is on for the worker <x>.", expected: true}]),
  renderWorkerSwitches([
    {text: "Nightly sandbox wipe is on for the worker.", expected: true},
    {text: "Events & Webinars is on for the web part and off for the worker.", expected: false},
  ]),
]));
"""
    empty, missing, expected_only, both = _node(tmp_path, code)
    assert empty == "" and missing == ""
    assert "su__feature--ready" in expected_only
    assert "su__ok" in expected_only and "su__bad" not in expected_only
    assert "&lt;x&gt;" in expected_only
    assert "su__feature--blocked" in both
    assert "Events &amp; Webinars is on for the web part" in both
    assert both.count("<li>") == 2


def test_load_readiness_draws_the_rows_first():
    body = _js_function(SETUP_JS, "loadReadiness")
    assert 'renderWorkerSwitches(data.workerSwitches) + data.features.map' in body
