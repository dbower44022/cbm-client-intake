"""What the tests of the repair program share (#170, tasks 4 and 5): a small
project in a real git repository, the central system of ``repairs_world``
reached through the program's own guarded client, and a stand-in for Claude
that does exactly what it is scripted to do. No call leaves the computer. Not a
test file."""

from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace as NS
from typing import Any, Callable

import httpx

from scripts.defects import keys, program, reach, sandbox
from scripts.defects.central import Central
from scripts.defects.repo import Repo
from scripts.tester.credentials import Secret

BASE = reach.CENTRALS[0]
CLAUDE_KEY = "invented-claude-key-0123456789"


def closed_space_works() -> bool:
    try:
        sandbox.check()
        return True
    except sandbox.NoSandbox:
        return False


FILES = {
    "pyproject.toml": '[project]\nname = "small"\nversion = "0.1.0"\n\n[tool.pytest.ini_options]\npythonpath = ["."]\n', "uv.lock": "one\n",
    "CHANGELOG.md": "# 0.1.0\n", "CLAUDE.md": "rules\n", "app/__init__.py": "",
    "app/lists.py": "def page(rows):\n    return rows[:200]\n",
    "tests/test_old.py": "from app.lists import page\n\n\ndef test_short():\n    assert page([1, 2]) == [1, 2]\n\n\ndef test_broken_already():\n    assert False\n"}
NEW_TEST = "from app.lists import page\n\n\ndef test_every_row():\n    assert len(page(list(range(300)))) == 300\n"
FIXED = "def page(rows):\n    return list(rows)\n"


def _git(where: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args], cwd=where, check=True,
                          capture_output=True, text=True).stdout.strip()


def project(where: Path) -> Path:
    """Versions 0.1.0 and 0.2.0 on main."""
    where.mkdir(parents=True)
    _git(where, "init", "-q", "-b", "main")
    for name, text in FILES.items():
        (where / name).parent.mkdir(parents=True, exist_ok=True)
        (where / name).write_text(text)
    _git(where, "add", "-A")
    _git(where, "commit", "-qm", "feat: the first version")
    (where / "pyproject.toml").write_text(FILES["pyproject.toml"].replace("0.1.0", "0.2.0"))
    (where / "uv.lock").write_text("two\n")
    _git(where, "commit", "-qam", "chore(release): 0.2.0")
    return where


# --- the stand-in for Claude -----------------------------------------------------------------------


def use(name: str, **given: Any) -> tuple[str, dict[str, Any]]:
    return name, given


class StandIn:
    """Plays ``turns`` in order. A turn is a list of tool calls (``use``) and
    texts, a dict to change the answer, or a function of the last results that
    gives one. It keeps every request, and fails on an edited history."""

    def __init__(self, *turns: Any, tokens: int = 10_000, usage: dict[str, int] | None = None) -> None:
        self.turns, self.tokens, self.requests, self.calls = list(turns), tokens, [], 0
        self.usage = {"input_tokens": 1000, "output_tokens": 1000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0, **(usage or {})}
        self.messages = NS(count_tokens=self._count, stream=self._stream)
        self.results: list[str] = []

    def _count(self, **request: Any) -> Any:
        assert "max_tokens" not in request
        return NS(input_tokens=self.tokens)

    def _stream(self, **request: Any) -> Any:
        now = [json.dumps(m, default=lambda o: vars(o), sort_keys=True) for m in request["messages"]]
        if self.requests:
            assert now[:len(self.requests[-1])] == self.requests[-1], "the conversation was edited"
        self.requests.append(now)
        self.last = copy.copy(request)
        self.results = [r["content"] for r in request["messages"][-1]["content"] if isinstance(r, dict) and r.get("type") == "tool_result"] \
            if isinstance(request["messages"][-1]["content"], list) else []
        turn = self.turns.pop(0) if self.turns else []
        turn = turn(self.results) if isinstance(turn, Callable) else turn
        extra, parts = (turn, []) if isinstance(turn, dict) else ({}, turn)
        content = []
        for p in parts:
            self.calls += 1
            content.append(NS(type="text", text=p) if isinstance(p, str)
                           else NS(type="tool_use", id=f"t{self.calls}", name=p[0], input=p[1]))
        stop = "tool_use" if any(c.type == "tool_use" for c in content) else "end_turn"
        answer = NS(**{"content": content, "stop_reason": stop, "stop_details": None, "usage": NS(**{**self.usage, "output_tokens": min(self.usage["output_tokens"], request["max_tokens"])}), **extra})
        return _Stream(answer)


class _Stream:
    def __init__(self, answer: Any) -> None:
        self._answer = answer

    def __enter__(self) -> "_Stream":
        return self

    def __exit__(self, *a: Any) -> None:
        pass

    def get_final_message(self) -> Any:
        if isinstance(self._answer.stop_reason, Exception):
            raise self._answer.stop_reason
        return self._answer


# --- the program, on a Shop -----------------------------------------------------------------------------


class ToShop(httpx.BaseTransport):
    """The central system of ``repairs_world.Shop``, behind the program's guard."""

    def __init__(self, shop: Any) -> None:
        self.shop, self.seen = shop, []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(str(request.url))
        r = self.shop.program.request(request.method, request.url.raw_path.decode(), content=request.read(),
                                      headers={k: v for k, v in request.headers.items() if k in ("authorization", "content-type")})
        return httpx.Response(r.status_code, content=r.content, headers={"content-type": r.headers.get("content-type", "")})


class NoCopies:
    """In place of the local copy, where a test is not about it."""

    def __init__(self, folder: Path, trees: Any, gate: Any, password_file: Path, alive: Any = None) -> None:
        self.trees, self.running = trees, ""

    def start(self, name: str) -> str:
        self.running = name
        return "Runs."

    def browser(self) -> Any:
        from scripts.defects.local_copy import Browser

        b = Browser.__new__(Browser)
        b._ask = lambda req: {"asked": req}                                    # type: ignore[method-assign]
        b.shot = lambda whole_page=False: b"\x89PNG\r\n\x1a\n" + b"0" * 20     # type: ignore[method-assign]
        return b

    def log(self, last: int) -> str:
        return "quiet"

    def stop(self) -> None:
        self.running = ""


class Bench:
    """A program whose central system is ``shop`` and whose Claude is ``claude``."""

    def __init__(self, shop: Any, folder: Path, claude: Any, crm: httpx.BaseTransport | None = None, **kw: Any) -> None:
        self.shop, self.home, self.claude = shop, folder / "home", claude
        self.origin = folder / "origin" if (folder / "origin").exists() else project(folder / "origin")
        self.central_wire = ToShop(shop)
        self.crm_seen: list[tuple[str, str]] = []

        def answer(request: httpx.Request) -> httpx.Response:
            self.crm_seen.append((request.method, request.url.path))
            return httpx.Response(200, json={"id": "new0000000000001"})

        central_key = Secret(shop.key)
        self.program = program.Program(
            Central(BASE, central_key, reach.client(self.central_wire), sleep=lambda s: None), claude, Repo(self.home, str(self.origin)),
            reach.client(crm or httpx.MockTransport(answer)), self.home, keys.Scrubber(central_key, Secret(CLAUDE_KEY)),
            folder / "passwords.json", **{"copies": NoCopies, **kw})

    def once(self) -> str:
        return self.program.once()
