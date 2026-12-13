"""The UI standards gate (``.claude/hooks/ui_standards_gate.py``, UI-STANDARDS.md).

A Claude Code session may not change a user interface file until it has read
UI-STANDARDS.md in that session. These tests run the hook exactly as Claude
Code does — JSON on stdin, JSON (or nothing) on stdout — with its marker
folder pointed at a temporary directory.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "ui_standards_gate.py"
SETTINGS = ROOT / ".claude" / "settings.json"
STANDARDS = str(ROOT / "UI-STANDARDS.md")


@pytest.fixture
def run(tmp_path, monkeypatch):
    def _run(tool, tool_input, session="s1", raw=None):
        env = {"XDG_RUNTIME_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"}
        stdin = raw if raw is not None else json.dumps(
            {"session_id": session, "hook_event_name": "PreToolUse",
             "tool_name": tool, "tool_input": tool_input}
        )
        done = subprocess.run(
            [sys.executable, str(HOOK)], input=stdin, capture_output=True,
            text=True, env=env, timeout=10,
        )
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout) if done.stdout.strip() else None

    return _run


def denied(answer):
    return bool(answer) and answer["hookSpecificOutput"]["permissionDecision"] == "deny"


def read_standards(run, session="s1"):
    assert run("Read", {"file_path": STANDARDS}, session) is None


def test_a_ui_edit_before_the_read_is_refused_and_names_the_file(run):
    answer = run("Edit", {"file_path": str(ROOT / "events/frontend/app.js")})
    assert denied(answer)
    assert "UI-STANDARDS.md" in answer["hookSpecificOutput"]["permissionDecisionReason"]


def test_the_read_unlocks_ui_edits_for_that_session(run):
    read_standards(run)
    assert run("Edit", {"file_path": str(ROOT / "events/frontend/app.js")}) is None
    assert run("Write", {"file_path": str(ROOT / "frontend/shared/new.css")}) is None


def test_the_unlock_belongs_to_one_session(run):
    read_standards(run, "s1")
    assert denied(run("Edit", {"file_path": str(ROOT / "portal/frontend/home.js")}, "s2"))


@pytest.mark.parametrize("path", [
    "portal/frontend/home.js",
    "frontend/shared/grid.css",
    "prompts/some-runbook.html",
    "website/templates/page.css",
])
def test_every_ui_path_is_gated(run, path):
    assert denied(run("Write", {"file_path": str(ROOT / path)}))


@pytest.mark.parametrize("path", ["core/espo.py", "CHANGELOG.md", "tests/test_x.py"])
def test_a_non_ui_edit_passes(run, path):
    assert run("Edit", {"file_path": str(ROOT / path)}) is None


@pytest.mark.parametrize("command", [
    "sed -i 's/a/b/' events/frontend/app.js",
    "cat > frontend/shared/x.css <<'EOF'\na{}\nEOF",
    "python3 - <<'EOF'\nopen('portal/frontend/home.js','w')\nEOF",
    "cp /tmp/a.html prompts/b.html",
])
def test_a_bash_command_writing_ui_is_gated(run, command):
    assert denied(run("Bash", {"command": command}))


@pytest.mark.parametrize("command", [
    "grep -n busy events/frontend/app.js",
    "ls frontend/shared 2>/dev/null",
    "sed -n '1,20p' portal/frontend/home.js",
    "git diff --stat",
])
def test_a_bash_command_reading_ui_passes(run, command):
    assert run("Bash", {"command": command}) is None


def test_a_broken_event_fails_open(run):
    assert run(None, None, raw="not json") is None


def test_the_project_settings_register_the_gate_before_these_tools():
    hooks = json.loads(SETTINGS.read_text())["hooks"]["PreToolUse"]
    entry = next(h for h in hooks if "ui_standards_gate.py" in h["hooks"][0]["command"])
    assert set(entry["matcher"].split("|")) >= {"Read", "Edit", "Write", "MultiEdit", "Bash"}
