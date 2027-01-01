"""The program's own two keys: the central system's and the Claude API's.

Each is one line in a file of the program's account, mode 600, in
``~/.config/cbm-defects/``. They are read here, held as
``scripts.tester.credentials.Secret`` (whose text shows nothing), and never put
into an environment variable, a command line or a file. The training members'
passwords are the third secret: ``scripts/tester/credentials.py`` alone reads
them, inside the browser's own closed space.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

from scripts.tester.credentials import Secret

FOLDER = Path.home() / ".config" / "cbm-defects"
CENTRAL, CLAUDE = "central-key", "claude-key"


class KeyProblem(Exception):
    """A key cannot be used. The words never hold a value."""


def read(name: str, folder: Path | None = None) -> Secret:
    path = (folder or FOLDER) / name
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise KeyProblem(f"There is no key at {path}.") from None
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077:
        raise KeyProblem(f"{path} must be a plain file of this account that nobody else can read. Fix it with: chmod 600 {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text or len(text.split()) != 1:
        raise KeyProblem(f"{path} must hold the key on one line, and nothing else.")
    return Secret(text)


class Scrubber:
    """Takes the keys' values out of anything that leaves the program."""

    def __init__(self, *secrets: Secret) -> None:
        self._values = [s.reveal() for s in secrets]

    def __call__(self, text: str) -> str:
        for v in self._values:
            text = text.replace(v, Secret.PLACEHOLDER)
        return text
