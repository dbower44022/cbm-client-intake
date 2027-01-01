#!/usr/bin/env python3
"""Puts one of the program's two keys in its file (#170, task 6). Doug runs it
through ``sudo python3 scripts/defects/set_up.py key claude`` (or ``central``),
which starts it as the program's own account.

What is pasted is not shown, only how many characters it has. It is written to
``~/.config/cbm-defects/`` of that account, mode 600, and nowhere else."""

from __future__ import annotations

import getpass
import os
import re
import sys
from pathlib import Path
from typing import Callable

FOLDER = Path.home() / ".config" / "cbm-defects"
KINDS = {
    "claude": ("claude-key", "the Claude key", re.compile(r"sk-ant-[\w\-]{30,300}"), "A Claude key begins with sk-ant-."),
    "central": ("central-key", "the repair program key", re.compile(r"(?!sk-)[\w\-]{43}"), "That key has 43 characters.")}


def store(which: str, ask: Callable[[str], str] = getpass.getpass, folder: Path = FOLDER) -> int:
    name, words, shape, hint = KINDS[which]
    value = ask(f"Paste {words} and press Enter. Nothing shows while you paste: ").strip()
    if not shape.fullmatch(value):
        print(f"FAILED. That does not look like {words}: it has {len(value)} characters. {hint} Nothing was saved.")
        return 1
    new = folder / (name + ".new")
    try:
        fd = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(value + "\n")
        os.replace(new, folder / name)
    except OSError as exc:
        print(f"FAILED. The key could not be written in {folder} ({type(exc).__name__}). Nothing was saved.")
        return 1
    print(f"SAVED. {words[0].upper()}{words[1:]}, {len(value)} characters, is in its file. It is not shown.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in KINDS:
        sys.exit("Say which key: claude or central.")
    raise SystemExit(store(sys.argv[1]))
