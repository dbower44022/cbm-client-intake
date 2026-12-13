#!/usr/bin/env python3
"""UI standards gate — a Claude Code PreToolUse hook (UI-STANDARDS.md).

A session may not change a user interface file until it has read
``UI-STANDARDS.md`` with the Read tool in that session. The first such change
is refused with a message saying so; the read unlocks every later change in
the same session.

- A user interface file is any path with a ``frontend/`` folder in it, or any
  ``.html`` or ``.css`` file.
- Edit, Write, MultiEdit and NotebookEdit are judged by their ``file_path``.
- A Bash command is refused when it names a user interface file AND carries a
  writing pattern (``sed -i``, a ``>`` redirect, ``tee``, ``cp``, ``mv``,
  ``rm``, ``patch``, ``git apply``, an inline Python or Perl script). Reading
  commands (``grep``, ``cat``, ``ls``) pass.
- The unlock is a marker file named after the session id, in
  ``$XDG_RUNTIME_DIR`` (else the system temporary folder), so parallel
  sessions each read for themselves and nothing lands in the repository.

It fails open: any error in the hook lets the tool run, so a broken gate can
never stop all work. ``tests/test_ui_standards_gate.py`` checks it.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

STANDARDS_NAME = "UI-STANDARDS.md"
FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

UI_PATH = re.compile(r"(^|[/\s'\"])frontend/|\.(html|css)\b")
BASH_WRITES = re.compile(
    r"sed\s+(-[a-zA-Z]*\s+)*-i|perl\s+-[a-zA-Z]*i|(^|[^0-9&>])>{1,2}(?!&)|\btee\b"
    r"|\bcp\b|\bmv\b|\brm\b|\bpatch\b|\bgit\s+apply\b|\bpython3?\b|\bperl\b"
)

REASON = (
    "UI standards gate: this session has not read UI-STANDARDS.md yet. "
    "Read the whole of UI-STANDARDS.md at the root of this repository with the "
    "Read tool, follow its rules, then retry this change. The read unlocks user "
    "interface changes for the rest of this session."
)


def marker_dir() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    return Path(base) / "cbm-ui-standards-gate"


def marker(session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id) or "unknown"
    return marker_dir() / safe


def touches_ui(tool: str, tool_input: dict) -> bool:
    if tool in FILE_TOOLS:
        path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
        return bool(UI_PATH.search(path))
    if tool == "Bash":
        command = str(tool_input.get("command") or "")
        return bool(UI_PATH.search(command) and BASH_WRITES.search(command))
    return False


def decide(event: dict) -> dict | None:
    """Return the hook's JSON answer, or None to let the tool run untouched."""
    tool = event.get("tool_name") or ""
    tool_input = event.get("tool_input") or {}
    session_id = str(event.get("session_id") or "")

    if tool == "Read":
        if str(tool_input.get("file_path") or "").endswith("/" + STANDARDS_NAME):
            m = marker(session_id)
            m.parent.mkdir(parents=True, exist_ok=True)
            m.touch()
        return None

    if not touches_ui(tool, tool_input) or marker(session_id).exists():
        return None

    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": REASON,
        }
    }


def main() -> int:
    try:
        answer = decide(json.load(sys.stdin))
    except Exception:  # fail open: a broken gate must never stop all work
        return 0
    if answer is not None:
        print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main())
