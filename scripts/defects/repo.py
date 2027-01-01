"""The program's own copy of the code, and the only git commands it runs.

The code comes from one public address (``reach.CODE``), with no sign-in and no
credential helper, so there is nothing to push with. :data:`COMMANDS` names
every git command used; ``push`` is not one, and the remote's push address is a
word that leads nowhere. Each tree's git folder is named on every command, so a
``.git`` file inside a tree is never believed, and no hook runs.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import reach

COMMANDS = frozenset({"init", "fetch", "worktree", "branch", "rev-parse", "show", "log", "diff", "grep", "ls-files", "ls-tree",
                      "add", "commit", "apply", "bundle", "config", "checkout", "status"})
NOWHERE = "no-push://this-program-never-pushes"
_SAFE = ("-c", "credential.helper=", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "protocol.allow=never",
         "-c", "protocol.https.allow=always", "-c", "http.followRedirects=false", "-c", "core.attributesFile=/dev/null",
         "-c", "core.pager=cat", "-c", "commit.gpgSign=false", "-c", "gc.auto=0")
VERSION = re.compile(r"^\d{1,3}\.\d{1,4}\.\d{1,4}$")
TRIAL = re.compile(r"^trial/170-[a-z0-9-]{1,40}$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")


class GitError(Exception):
    """Git answered with an error."""


def _run(args: list[str], *, cwd: Path, env: Optional[dict[str, str]] = None, allow: tuple[str, ...] = (), data: str | None = None,
         ok: tuple[int, ...] = (0,)) -> str:
    if args[0] not in COMMANDS:
        raise GitError(f"The program never runs git {args[0]}.")
    clean = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
             "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "/bin/false", "SSH_ASKPASS": "/bin/false", "GIT_SSH_COMMAND": "/bin/false",
             **(env or {})}
    done = subprocess.run(["git", *_SAFE, *allow, *args], cwd=cwd, env=clean, capture_output=True, input=data, text=True,
                          errors="replace", timeout=900, stdin=subprocess.DEVNULL if data is None else None)
    if done.returncode not in ok:
        raise GitError(f"git {args[0]}: {done.stderr.strip()[-500:]}")
    return done.stdout


@dataclass(frozen=True)
class Tree:
    """One checked-out copy of the code."""
    path: Path
    git_dir: Path
    commit: str

    def git(self, *args: str, data: str | None = None, ok: tuple[int, ...] = (0,)) -> str:
        who = {f"GIT_{x}_{k}": v for x in ("AUTHOR", "COMMITTER")
               for k, v in (("NAME", "CBM repair program"), ("EMAIL", "repair-program@localhost"))}
        return _run(list(args), cwd=self.path, data=data, ok=ok,
                    env={"GIT_DIR": str(self.git_dir), "GIT_WORK_TREE": str(self.path), **who})

    def inside(self, name: str, *, writing: bool = False) -> Path:
        """A file of this tree by its path, and never one outside it. Raises
        ValueError in words."""
        text = str(name or "").strip()
        parts = Path(text).parts
        if not text or text.startswith(("/", "~")) or "\x00" in text or ".." in parts:
            raise ValueError("Give a file's path inside the code, such as sessions/service.py.")
        if any(p.startswith((".git", ".env")) or p == ".do" for p in parts):
            raise ValueError("That part is never opened.")
        if writing and (parts[0].startswith(".") or parts[0] == "coordination" or text in COORDINATORS):
            raise ValueError("That file is the coordinator's. Put what should change there in your report.")
        found = self.path / text
        real, root = Path(os.path.realpath(found)), Path(os.path.realpath(self.path))
        if real != root and root not in real.parents or found.is_symlink():
            raise ValueError("That leads outside the code.")
        return found


#: Written by the coordinator alone (coordination/defect-repair.md).
COORDINATORS = frozenset({"CLAUDE.md", "CHANGELOG.md", "OPEN-ITEMS.md", "pyproject.toml", "uv.lock", "release-tag.txt"})


class Repo:
    """The program's copy of the repository, in ``home``."""

    def __init__(self, home: Path, origin: str = reach.CODE, branch: str = "main") -> None:
        """``branch``: main, or the trial's own, whose defect was put there on
        purpose (prds/170-defect-resolution-trial.md). It then stands for main
        in everything below, so a trial's repair is never one of main's."""
        if branch != "main" and not TRIAL.match(branch):
            raise GitError("The program works on main, or on a branch named trial/170-….")
        self.home, self.origin, self.branch = home, origin, branch
        self.store = home / "code.git"

    def _git(self, *args: str, **kw: object) -> str:
        return _run(list(args), cwd=self.store, env={"GIT_DIR": str(self.store)}, **kw)  # type: ignore[arg-type]

    def refresh(self) -> str:
        """Fetches the newest code; answers the commit of ``main``."""
        if not self.store.exists():
            self.store.mkdir(parents=True)
            self._git("init", "--bare", "--quiet")
            self._git("config", "remote.origin.pushurl", NOWHERE)
        # A folder as the origin is for the tests; the program itself never names one.
        allow = () if self.origin == reach.CODE else ("-c", "protocol.file.allow=always")
        self._git("fetch", "--quiet", "--no-tags", "--force", self.origin, f"+refs/heads/{self.branch}:refs/heads/main", allow=allow)
        return self._git("rev-parse", "refs/heads/main").strip()

    def version_commit(self, version: str) -> Optional[str]:
        """The commit of ``main`` that first carried ``version``."""
        if not VERSION.match(version or ""):
            return None
        at, found = "", None
        for line in self._git("log", "--first-parent", "-m", "-p", "--unified=0", "--format=commit:%H", "refs/heads/main", "--",
                              "pyproject.toml").splitlines():
            if line.startswith("commit:"):
                at = line[7:]
            elif line == f'+version = "{version}"':
                found = at          # the log runs backwards: the last one met is the first
        return found

    def tree(self, commit: str, folder: Path, branch: str = "") -> Tree:
        """A new copy of the code at ``commit``, on ``branch`` when one is named."""
        full = self._git("rev-parse", "--verify", commit + "^{commit}").strip()
        self._git("worktree", "add", "--quiet", "--force", *(("-B", branch) if branch else ("--detach",)), str(folder), full)
        git_dir = Path(_run(["rev-parse", "--absolute-git-dir"], cwd=folder).strip())
        if self.store.resolve() not in git_dir.resolve().parents:
            raise GitError("The new copy's git folder is not where it should be.")
        return Tree(folder, git_dir, full)

    def forget(self, tree: Tree, branch: str = "") -> None:
        shutil.rmtree(tree.path, ignore_errors=True)
        self._git("worktree", "prune")
        if branch:
            self._git("branch", "--quiet", "-D", branch, ok=(0, 1))

    def hand_over(self, branch: str, base: str, file: Path) -> None:
        """One file with exactly this branch, for the coordinator to fetch from."""
        file.parent.mkdir(parents=True, exist_ok=True)
        self._git("bundle", "create", "--quiet", str(file), f"{base}..refs/heads/{branch}", f"refs/heads/{branch}")
        file.chmod(0o644)
