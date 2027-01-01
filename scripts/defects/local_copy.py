"""The local copy: the application at one version of its code, as a training
member uses it, in closed spaces (``sandbox.py``).

Two spaces. The application has a PostgreSQL of its own, made new each time, and
one way out, the gate to the Association's CRM (``crm_gate.py``). The browser is
``scripts/tester/browser.py``, unchanged; its space holds the training members'
passwords and one address, the local copy's. That tool also accepts the
Association's live application, but in this space there is no network to reach
it with, and :class:`Browser` never asks for it.

**What the local copy is not** (:data:`CANNOT`): it has no email, calendar,
documents, Zoom, or organisation-wide CRM key, and no worker. It runs every
version of the code with the program's own Python packages, because no package
site is among the program's addresses.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import time
from pathlib import Path
from typing import Any, Mapping, Optional

import httpx

from scripts.tester import browser as tester
from scripts.tester import credentials

from . import crm_gate, sandbox
from .repo import Tree
from .tools import ToolRefusal

PAGE = "http://localhost:8000"
#: The six it signs in as. Never Tom Gold: he has no acceptance on purpose and
#: meets the terms page (#177), so the program holds no password of his.
MEMBERS = tuple(m for m in credentials.TRAINING_SIGNINS if m != "tom.gold@bma.test")

CANNOT = ("The local copy has no email, calendar, documents or Zoom, no organisation-wide CRM key and no background worker. So it "
          "cannot show the delivery of a public form, the action history, partner and funder ties, Analytics' system figures, "
          "provisioning, or anything sent or synchronised. It changes only records it made in the same run, so a fault that appears when "
          "an existing record is saved, or when a user, an email, a stream note or a member's profile is made or changed, cannot be "
          "shown. It uses the switches the training system has on, not those of the reporter's chapter, so a fault that needs another "
          "switch on or off does not show.")

#: The switches the training system has on, from scripts/local_association.sh.
#: A version that does not know one ignores it.
SWITCHES = tuple("""UI_LOOK UI_POPUPS UI_HEADER UI_GRIDS UI_PILOT UI_SESSIONS UI_COURSES UI_HELP FILTER_SEVERAL HOME_V2
MEMBER_SETTINGS SIGNIN_GUARD CHAPTER_NEWS PORTAL_CALENDAR TRAINING_COURSES TRAINING_CENTER AMBASSADOR_PROGRAM BUSINESS_EVALUATION
INTAKE_SURVEY MENTOR_MATCH FEEDBACK_SURVEYS RECORD_HISTORY_TAB ACTIVITY_PAGE USER_ADMIN EMAIL_TEMPLATE_EDITOR CAMPAIGNS_ENABLED
EVENTS_ENABLED ANALYTICS_ENABLED ASSIGNMENTS_ENABLED SETUP_ENABLED HOME_OVERDUE_SESSIONS RECORD_QUICK_ADD""".split())


def environment() -> dict[str, str]:
    """Everything the application is told. No credential is among it: the CRM
    key is a sentence, because the application will not start with none, and the
    gate refuses every request that carries one."""
    return {
        "ESPO_DRY_RUN": "false", "ESPO_BASE_URL": "http://127.0.0.1:7001", "ESPO_API_KEY": "none-the-local-copy-has-no-key",
        "DATABASE_URL": "postgresql://cbm@127.0.0.1:5432/cbm", "APP_BASE_URL": PAGE, "SESSION_COOKIE_SECURE": "false",
        "SESSION_SECRET": secrets.token_hex(32), "ORGANIZATION_NAME": "Business Mentors Association",
        "ORGANIZATION_ABBREVIATION": "BMA", "SANDBOX_ADDRESS_DOMAIN": "bma.test", **{s: "true" for s in SWITCHES}}


class Browser:
    """``scripts/tester/browser.py`` in its own closed space, held to the local copy."""

    def __init__(self, home: Path, page: Path, password_file: Path) -> None:
        self._home, self._proc = home, None
        os.environ[tester.ENV_HOME] = str(home)          # where its own functions look
        shutil.rmtree(tester.session_dir(), ignore_errors=True)
        for p in (home, tester.session_dir(), tester.session_dir() / "tmp", tester.shots_dir()):
            tester._private_dir(p)
        script = Path(tester.__file__).resolve()
        self._proc = sandbox.start(
            [str(sandbox.python()), str(sandbox.INSIDE), f"--relay=8000:{page}", "--", str(sandbox.python()), str(script),
             "_serve", "--base-url", PAGE, "--idle-minutes", "180"],
            home / "browser.log", cwd=Path("/tmp"), readable=[script.parent, page.parent, password_file, sandbox.browsers()], writable=[home],
            env={tester.ENV_HOME: str(home), credentials.ENV_PATH: str(password_file), "TMPDIR": str(tester.session_dir() / "tmp"),
                 "PLAYWRIGHT_BROWSERS_PATH": str(sandbox.browsers())})
        _wait(lambda: tester._sock_path().exists(), self._proc, 60, "The browser did not start.")

    def _ask(self, req: Mapping[str, Any]) -> dict[str, Any]:
        reply = tester._ask(dict(req))
        if not reply.get("ok"):
            raise ToolRefusal(str(reply.get("error")))
        return {k: v for k, v in reply.items() if k != "ok"}

    def sign_in(self, member: str) -> dict[str, Any]:
        if member not in MEMBERS:
            raise ToolRefusal("Sign in as one of the training members: " + ", ".join(MEMBERS))
        return self._ask({"cmd": "as", "signin": member})

    def step(self, do: str, text: str = "", value: str = "", nth: Optional[int] = None, role: Optional[str] = None,
             pixels: int = 0) -> dict[str, Any]:
        if do == "open":
            if not text.startswith("/") or text.startswith("//") or "\\" in text:
                raise ToolRefusal("Open a path of the local copy, such as /mentorsessions. No other address is opened.")
            return self._ask({"cmd": "open", "where": text})
        req: dict[str, Any] = {
            "click": {"cmd": "click", "text": text, "role": role}, "attrs": {"cmd": "attrs", "text": text, "role": role},
            "fill": {"cmd": "fill", "label": text, "value": value}, "choose": {"cmd": "choose", "label": text, "option": value},
            "press": {"cmd": "press", "key": text}, "wait": {"cmd": "wait", "text": text, "seconds": 30},
            "scroll": {"cmd": "scroll", "target": text or "page", "by": pixels or None}, "width": {"cmd": "width", "pixels": pixels},
            "drag": {"cmd": "drag", "text": text, "by": pixels}, "read": {"cmd": "text"}}[do]
        return self._ask({**{k: v for k, v in req.items() if v is not None}, **({"nth": nth} if nth is not None else {})})

    def shot(self, whole_page: bool = False) -> bytes:
        said = Path(self._ask({"cmd": "shot", "name": "look", "full": whole_page})["shot"])
        if said.parent != tester.shots_dir() or said.is_symlink():
            raise ToolRefusal("The picture is not where it should be.")
        return said.read_bytes()

    def close(self) -> None:
        sandbox.stop(self._proc)
        shutil.rmtree(self._home, ignore_errors=True)


def _wait(ready: Any, proc: Any, seconds: float, words: str) -> None:
    end = time.monotonic() + seconds
    while not ready():
        if proc.poll() is not None or time.monotonic() > end:
            raise ToolRefusal(words)
        time.sleep(0.25)


class Copies:
    """The run's copies of the code, one of them running at a time."""

    def __init__(self, folder: Path, trees: Mapping[str, Tree], gate: crm_gate.Gate, password_file: Path,
                 alive: Any = lambda: None) -> None:
        self._folder, self._trees, self._gate, self._passwords, self._alive = folder, dict(trees), gate, password_file, alive
        self._app: Any = None
        self._browser: Optional[Browser] = None
        self._server: Any = None
        self.running = ""
        self._n = 0

    def _dir(self, name: str) -> Path:
        return self._folder / f"c{self._n}" / name

    def start(self, name: str) -> str:
        tree = self._trees[name]
        self.stop()
        self._n += 1
        if (tree.path / ".env").exists():
            raise ToolRefusal("This copy of the code holds a settings file, so it is not run.")
        for d in ("page", "gate", "data"):
            self._dir(d).mkdir(parents=True, mode=0o700)
        self._server = crm_gate.serve(self._gate, self._dir("gate") / "crm.sock")
        page = self._dir("page") / "app.sock"
        py = str(sandbox.python())
        self._app = sandbox.start(
            [py, str(sandbox.INSIDE), f"--relay=7001:{self._dir('gate') / 'crm.sock'}", f"--postgres={self._dir('data') / 'pg'}", "--",
             py, "-m", "uvicorn", "main:app", "--uds", str(page)],
            self._dir("app.log"), cwd=tree.path, readable=[tree.path, self._dir("gate"), *_postgres()],
            writable=[self._dir("page"), self._dir("data")], env={**environment(), **_postgres_env()})
        try:
            _wait(lambda: self._alive() or _answers(page), self._app, 180, "The local copy did not start. Its last words:\n")
        except ToolRefusal as exc:
            words = str(exc) + self.log(40)
            self.stop()
            raise ToolRefusal(words) from None
        self.running = name
        return f"The copy named {name} runs. Sign in next."

    def browser(self) -> Browser:
        if not self.running:
            raise ToolRefusal("No local copy runs. Start one with start_copy.")
        if self._browser is None:
            self._browser = Browser(self._dir("b"), self._dir("page") / "app.sock", self._passwords)
        return self._browser

    def log(self, last: int) -> str:
        found = self._dir("app.log")
        lines = found.read_text(errors="replace").splitlines()[-last:] if found.exists() else ["Nothing has run."]
        refused = self._gate.refused[-20:]
        return "\n".join(lines) + ("\n\nThe gate to the training CRM refused:\n" + "\n".join(refused) if refused else "")

    def stop(self) -> None:
        if self._browser:
            self._browser.close()
        sandbox.stop(self._app)
        if self._server:
            self._server.shutdown()
            self._server.server_close()
        self._app = self._browser = self._server = None
        self.running = ""


def _answers(page: Path) -> bool:
    if not page.exists():
        return False
    try:
        with httpx.Client(transport=httpx.HTTPTransport(uds=str(page)), timeout=5) as c:
            return c.get("http://local/healthz").status_code == 200
    except (httpx.HTTPError, json.JSONDecodeError):
        return False


def _postgres() -> list[Path]:
    """Another place for PostgreSQL than /usr/lib/postgresql, when one is named."""
    named = os.environ.get("DEFECTS_POSTGRES_ROOT")
    return [Path(named)] if named else []


def _postgres_env() -> dict[str, str]:
    named = os.environ.get("DEFECTS_POSTGRES_ROOT")
    return {"DEFECTS_POSTGRES": named + "/usr/lib/postgresql/*/bin", "LD_LIBRARY_PATH": named + "/lib"} if named else {}
