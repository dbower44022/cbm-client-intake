#!/usr/bin/env python3
"""The tester's own browser (#144, ruling TR2; ``prds/144-tester-role-plan.md``).

A background Chromium, driven by Playwright, signed in as one training
sign-in. Each command below is one step, sent to that background browser over
a local socket; run them from the repository folder:

    uv run python scripts/tester/browser.py start --as joe.mentor@bma.test
    uv run python scripts/tester/browser.py open /mentorsessions
    uv run python scripts/tester/browser.py click "Save"
    uv run python scripts/tester/browser.py fill "Subject" "A test note"
    uv run python scripts/tester/browser.py choose "Status" "Completed"
    uv run python scripts/tester/browser.py wait "Saved"
    uv run python scripts/tester/browser.py text
    uv run python scripts/tester/browser.py shot home-page
    uv run python scripts/tester/browser.py as kitty.cat@bma.test
    uv run python scripts/tester/browser.py status
    uv run python scripts/tester/browser.py stop

``start`` takes ``--headed`` (a visible window, for Doug to watch) and
``--base-url http://localhost:8000`` (a local copy); the default is the
Association's applications. ``click`` and ``fill`` take ``--nth N`` when more
than one thing on the page matches; ``shot`` takes ``--full`` for the whole
page. Screenshots go to ``~/.cache/cbm-tester/shots/``.

Guards (the plan's "Guards"):

- the password is read through ``credentials.py`` inside the background
  browser and typed into the sign-in page's password box there; no command
  prints, logs or returns it, and ``start`` and ``as`` report only the name
  the application shows for the account;
- ``fill`` refuses any password box, and any value that is a stored password;
- every address but the Association's applications and a local copy is
  refused, both as a command's argument and as a page's own navigation;
- the signed-in state lives only in the background browser's memory and in
  ``~/.cache/cbm-tester/session/`` (mode 700; the browser's temporary profile
  is put there too), which ``stop`` deletes. A background browser left alone
  for ``--idle-minutes`` (60) stops itself the same way.

``CBM_TESTER_HOME`` names another folder than ``~/.cache/cbm-tester``; the
tests use it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.tester import credentials as creds  # noqa: E402

ENV_HOME = "CBM_TESTER_HOME"
START_TIMEOUT = 120.0     # seconds for the browser to start and sign in
STEP_TIMEOUT = 180.0      # seconds a client waits for one step
FIND_TIMEOUT_MS = 10_000  # how long a step waits for its target to appear


class ToolError(Exception):
    """A step that cannot be done; the message is shown to the tester."""


# --- folders ------------------------------------------------------------------

def tester_home() -> Path:
    named = os.environ.get(ENV_HOME, "").strip()
    return Path(named).expanduser() if named else Path.home() / ".cache" / "cbm-tester"


def session_dir() -> Path:
    """The signed-in state's folder; ``stop`` deletes it."""
    return tester_home() / "session"


def shots_dir() -> Path:
    return tester_home() / "shots"


def _sock_path() -> Path:
    return session_dir() / "browser.sock"


def _pid_path() -> Path:
    return session_dir() / "browser.pid"


def _private_dir(path: Path) -> Path:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


# --- the guards (pure, so the tests can reach them) ----------------------------

def is_password_box(info: dict[str, Any], label: str = "") -> bool:
    """True when a field is, or is named as, a password box.

    ``info`` is the field's tag, type, name, id and autocomplete, read from the
    page. The sign-in box's Show button turns a password box into a text box,
    so the name, id and autocomplete are checked as well as the type."""
    words = " ".join(str(info.get(k) or "") for k in ("type", "name", "id", "autocomplete"))
    words = (words + " " + (label or "")).lower()
    return (str(info.get("type") or "").lower() == "password"
            or "password" in words or "passwd" in words)


def target_url(base: str, where: str) -> str:
    """The address ``open`` goes to: a path on the signed-in system, or a whole
    address that passes :func:`credentials.check_address`."""
    where = (where or "").strip()
    if not where:
        raise ToolError("Name a page to open, such as /mentorsessions.")
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", where) or where.startswith("//"):
        try:
            return creds.check_address(where)
        except creds.AddressError as exc:
            raise ToolError(str(exc)) from None
    return base + (where if where.startswith("/") else "/" + where)


def _allowed(url: str) -> bool:
    if url.startswith(("about:", "data:", "blob:")):
        return True
    try:
        creds.check_address(url)
        return True
    except creds.AddressError:
        return False


# --- the background browser ----------------------------------------------------

class Server:
    """One Chromium, one signed-in page; one step at a time."""

    def __init__(self, base: str, headed: bool, idle_minutes: float) -> None:
        from playwright.sync_api import sync_playwright

        self.base = base
        self.idle = idle_minutes * 60
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=not headed)
        self._context = None
        self.page = None
        self.signed_in_as = ""
        self.name_shown = ""
        self.dialogs: list[str] = []
        self.blocked: list[str] = []
        self._hidden: set[str] = set()   # passwords typed this run, kept out of every answer

    # -- helpers
    def redact(self, obj: Any) -> Any:
        """``obj`` with every password typed this run replaced, at any depth."""
        if isinstance(obj, str):
            for value in self._hidden:
                if value:
                    obj = obj.replace(value, creds.Secret.PLACEHOLDER)
            return obj
        if isinstance(obj, dict):
            return {k: self.redact(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [self.redact(v) for v in obj]
        return obj

    def _guard(self, route, request) -> None:
        if request.is_navigation_request() and not _allowed(request.url):
            self.blocked.append(request.url)
            route.abort("blockedbyclient")
            return
        route.continue_()

    def _dialog(self, dialog) -> None:
        self.dialogs.append(f"{dialog.type}: {dialog.message}")
        dialog.dismiss()

    def _settle(self) -> None:
        from playwright.sync_api import TimeoutError as PWTimeout
        try:
            self.page.wait_for_load_state("load", timeout=15_000)
            self.page.wait_for_load_state("networkidle", timeout=5_000)
        except PWTimeout:
            pass

    def _where(self) -> dict[str, Any]:
        out = {"url": self.page.url, "title": self.page.title()}
        if self.dialogs:
            out["dialogs"] = self.dialogs
            self.dialogs = []
        if self.blocked:
            out["refused"] = self.blocked
            self.blocked = []
        return out

    def _need_page(self) -> None:
        if self.page is None:
            raise ToolError("Not signed in. Use: as <sign-in>")

    def _one(self, candidates, what: str, nth: int | None):
        """The first kind of match that finds something visible; refuse when it
        finds several and no --nth names one."""
        deadline = time.monotonic() + FIND_TIMEOUT_MS / 1000
        while True:
            for loc in candidates:
                visible = loc.filter(visible=True)
                n = visible.count()
                if n == 1 and nth in (None, 1):
                    return visible.first
                if n > 1:
                    if nth is None:
                        raise ToolError(f"{n} things match {what}. Add --nth 1 to {n} to choose one.")
                    if not 1 <= nth <= n:
                        raise ToolError(f"{n} things match {what}; --nth must be 1 to {n}.")
                    return visible.nth(nth - 1)
                if n == 1:
                    raise ToolError(f"Only 1 thing matches {what}; --nth must be 1.")
            if time.monotonic() >= deadline:
                raise ToolError(f"Nothing visible on the page matches {what}.")
            self.page.wait_for_timeout(250)

    # -- steps
    def sign_in(self, name: str) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise ToolError("Name the sign-in, such as joe.mentor@bma.test.")
        try:
            secret = creds.password_for(name)
        except creds.CredentialError as exc:
            raise ToolError(str(exc)) from None
        self._hidden.add(secret.reveal())
        if self._context is not None:
            try:
                self.page.request.post(self.base + "/api/portal/logout")
            except Exception:
                pass
            self._context.close()
        self._context = None
        self.page = None
        self.signed_in_as = self.name_shown = ""

        context = self._browser.new_context(viewport={"width": 1440, "height": 900})
        context.route("**/*", self._guard)
        page = context.new_page()
        page.on("dialog", self._dialog)
        self._context, self.page = context, page
        page.goto(self.base + "/", wait_until="load")
        user_box = page.locator("input[name=username]").first
        pass_box = page.locator("input[name=password]").first
        user_box.wait_for(state="visible", timeout=30_000)
        user_box.fill(name)
        pass_box.fill(secret.reveal())
        with page.expect_response(
                lambda r: r.url.endswith("/api/portal/login") and r.request.method == "POST",
                timeout=60_000) as info:
            page.get_by_role("button", name="Sign in", exact=True).first.click()
        resp = info.value
        if resp.status != 200:
            try:
                detail = (resp.json() or {}).get("detail") or ""
            except Exception:
                detail = ""
            pass_box.fill("")
            raise ToolError(f"The sign-in refused {name} (HTTP {resp.status}). {detail}".strip())
        me = page.request.get(self.base + "/api/portal/me")
        shown = ""
        if me.ok:
            try:
                shown = (me.json() or {}).get("name") or ""
            except Exception:
                shown = ""
        self._settle()
        self.signed_in_as, self.name_shown = name, shown
        return {"signedInAs": name, "name": shown, **self._where()}

    def open(self, where: str) -> dict[str, Any]:
        self._need_page()
        url = target_url(self.base, where)
        try:
            resp = self.page.goto(url, wait_until="load")
        except Exception as exc:
            if self.blocked:
                raise ToolError(f"Refused: {url}. The tester reaches only "
                                f"{creds.ASSOCIATION_APPS} and a local copy.") from None
            raise ToolError(f"Could not open {url}: {exc}") from None
        self._settle()
        out = self._where()
        if resp is not None:
            out["status"] = resp.status
        return out

    def click(self, text: str, nth: int | None) -> dict[str, Any]:
        self._need_page()
        p = self.page
        target = self._one([
            p.get_by_role("button", name=text, exact=True),
            p.get_by_role("link", name=text, exact=True),
            p.get_by_role("tab", name=text, exact=True),
            p.get_by_role("menuitem", name=text, exact=True),
            p.get_by_role("option", name=text, exact=True),
            p.get_by_label(text, exact=True),
            p.get_by_text(text, exact=True),
            p.get_by_role("button", name=text),
            p.get_by_role("link", name=text),
            p.get_by_text(text),
        ], f'"{text}"', nth)
        target.click()
        self._settle()
        return {"clicked": text, **self._where()}

    def _field(self, label: str, nth: int | None):
        p = self.page
        return self._one([
            p.get_by_label(label, exact=True),
            p.get_by_placeholder(label, exact=True),
            p.get_by_label(label),
            p.get_by_placeholder(label),
        ], f'the field "{label}"', nth)

    def fill(self, label: str, value: str, nth: int | None) -> dict[str, Any]:
        self._need_page()
        if is_password_box({}, label):
            raise ToolError("Refused: the tester never types into a password box.")
        if value in self._hidden:
            raise ToolError("Refused: that value is a stored password.")
        field = self._field(label, nth)
        info = field.evaluate(
            "e => ({tag: e.tagName.toLowerCase(), type: (e.type || ''), name: (e.name || ''),"
            " id: (e.id || ''), autocomplete: (e.getAttribute('autocomplete') || '')})")
        if is_password_box(info):
            raise ToolError("Refused: the tester never types into a password box.")
        field.fill(value)
        return {"filled": label, **self._where()}

    def choose(self, label: str, option: str, nth: int | None) -> dict[str, Any]:
        self._need_page()
        field = self._field(label, nth)
        try:
            chosen = field.select_option(label=option, timeout=FIND_TIMEOUT_MS)
        except Exception:
            try:
                chosen = field.select_option(value=option, timeout=FIND_TIMEOUT_MS)
            except Exception:
                raise ToolError(f'"{label}" has no choice "{option}".') from None
        self._settle()
        return {"chose": option, "values": chosen, **self._where()}

    def wait(self, text: str, seconds: float) -> dict[str, Any]:
        self._need_page()
        from playwright.sync_api import TimeoutError as PWTimeout
        try:
            self.page.get_by_text(text).filter(visible=True).first.wait_for(
                state="visible", timeout=seconds * 1000)
        except PWTimeout:
            raise ToolError(f'"{text}" did not appear within {seconds:g} seconds.') from None
        return {"appeared": text, **self._where()}

    def text(self) -> dict[str, Any]:
        self._need_page()
        return {"text": self.page.inner_text("body"), **self._where()}

    def shot(self, name: str, full: bool) -> dict[str, Any]:
        self._need_page()
        folder = _private_dir(shots_dir())
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name or "").strip("-")[:60] or "page"
        path = folder / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slug}.png"
        self.page.screenshot(path=str(path), full_page=full)
        return {"shot": str(path), **self._where()}

    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"base": self.base, "signedInAs": self.signed_in_as,
                               "name": self.name_shown}
        if self.page is not None:
            out.update(self._where())
        return out

    def close(self) -> None:
        try:
            if self.page is not None:
                try:
                    self.page.request.post(self.base + "/api/portal/logout")
                except Exception:
                    pass
            if self._context is not None:
                self._context.close()
            self._browser.close()
        finally:
            self._hidden.clear()
            self._pw.stop()

    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        cmd = req.get("cmd")
        nth = req.get("nth")
        if cmd == "as":
            return self.sign_in(req.get("signin", ""))
        if cmd == "open":
            return self.open(req.get("where", ""))
        if cmd == "click":
            return self.click(req.get("text", ""), nth)
        if cmd == "fill":
            return self.fill(req.get("label", ""), req.get("value", ""), nth)
        if cmd == "choose":
            return self.choose(req.get("label", ""), req.get("option", ""), nth)
        if cmd == "wait":
            return self.wait(req.get("text", ""), float(req.get("seconds") or 30))
        if cmd == "text":
            return self.text()
        if cmd == "shot":
            return self.shot(req.get("name", ""), bool(req.get("full")))
        if cmd == "status":
            return self.status()
        raise ToolError(f"Unknown step: {cmd}")


def _serve(base: str, headed: bool, idle_minutes: float) -> int:
    run = session_dir()
    sock_path = _sock_path()
    _pid_path().write_text(str(os.getpid()))
    server = Server(base, headed, idle_minutes)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    old_umask = os.umask(0o077)
    try:
        listener.bind(str(sock_path))
    finally:
        os.umask(old_umask)
    listener.listen(1)
    listener.settimeout(30)
    print("ready", flush=True)
    last = time.monotonic()
    try:
        while True:
            try:
                conn, _ = listener.accept()
            except socket.timeout:
                if time.monotonic() - last > server.idle:
                    print("idle: stopping", flush=True)
                    break
                continue
            last = time.monotonic()
            with conn:
                conn.settimeout(STEP_TIMEOUT)
                req = _read_line(conn)
                cmd = req.get("cmd")
                print(f"step: {cmd}", flush=True)   # the step's name only, never its values
                if cmd == "stop":
                    _send(conn, {"ok": True, "stopped": True})
                    break
                try:
                    reply = {"ok": True, **server.handle(req)}
                except ToolError as exc:
                    reply = {"ok": False, "error": str(exc)}
                except Exception as exc:  # a Playwright failure: say what, never a value typed
                    reply = {"ok": False, "error": f"{type(exc).__name__}: {exc}".splitlines()[0]}
                _send(conn, server.redact(reply))
    finally:
        try:
            server.close()
        finally:
            listener.close()
            shutil.rmtree(run, ignore_errors=True)
    return 0


# --- the client -----------------------------------------------------------------

def _send(conn: socket.socket, obj: dict[str, Any]) -> None:
    conn.sendall((json.dumps(obj) + "\n").encode("utf-8"))


def _read_line(conn: socket.socket) -> dict[str, Any]:
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = conn.recv(65536)
        if not chunk:
            break
        buf += chunk
    return json.loads(buf.decode("utf-8") or "{}")


def _ask(req: dict[str, Any], timeout: float = STEP_TIMEOUT) -> dict[str, Any]:
    if not _sock_path().exists():
        raise ToolError("No tester browser is running. Start one with: start --as <sign-in>")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(timeout)
        try:
            conn.connect(str(_sock_path()))
        except OSError:
            raise ToolError("The tester browser does not answer. Use: stop") from None
        _send(conn, req)
        return _read_line(conn)


def _server_pid() -> int | None:
    """The background browser's process id, only when that process is ours."""
    try:
        pid = int(_pid_path().read_text().strip())
    except (OSError, ValueError):
        return None
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return None
    if any(a.endswith(b"browser.py") for a in cmdline) and b"_serve" in cmdline:
        return pid
    return None


def _start(signin: str, base_url: str, headed: bool, idle_minutes: float) -> dict[str, Any]:
    try:
        base = creds.check_address(base_url)
    except creds.AddressError as exc:
        raise ToolError(str(exc)) from None
    try:
        known = creds.signins()
    except creds.CredentialError as exc:
        raise ToolError(str(exc)) from None
    if signin not in known:
        raise ToolError(f"The credential file holds no password for {signin}. Doug adds it with: "
                        f"{creds.SET_COMMAND} --only {signin}")
    if _server_pid() is not None:
        raise ToolError("A tester browser is already running. Use: as <sign-in>, or stop it first.")
    run = session_dir()
    shutil.rmtree(run, ignore_errors=True)   # what a crashed run left behind
    _private_dir(run)
    _private_dir(run / "tmp")
    if len(str(_sock_path())) > 100:
        raise ToolError(f"The folder {run} is too deep for a local socket; set {ENV_HOME} shorter.")
    env = {k: v for k, v in os.environ.items() if k not in ("DEBUG", "PWDEBUG", "DEBUG_FILE")}
    env["TMPDIR"] = str(run / "tmp")   # the browser's temporary profile lives here, deleted by stop
    cmd = [sys.executable, str(Path(__file__).resolve()), "_serve", "--base-url", base,
           "--idle-minutes", str(idle_minutes)] + (["--headed"] if headed else [])
    with open(run / "browser.log", "ab") as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                env=env, start_new_session=True, cwd=str(REPO))
    deadline = time.monotonic() + START_TIMEOUT
    while not _sock_path().exists():
        if proc.poll() is not None or time.monotonic() > deadline:
            _stop()
            raise ToolError("The tester browser did not start (is Playwright's Chromium installed? "
                            "uv run playwright install chromium).")
        time.sleep(0.2)
    reply = _ask({"cmd": "as", "signin": signin}, timeout=START_TIMEOUT)
    if not reply.get("ok"):
        _stop()
    return reply


def _stop() -> dict[str, Any]:
    stopped = False
    if _sock_path().exists():
        try:
            stopped = bool(_ask({"cmd": "stop"}, timeout=30).get("stopped"))
        except (ToolError, OSError, ValueError):
            stopped = False
    pid = _server_pid()
    if pid is not None:
        deadline = time.monotonic() + 15
        while _server_pid() is not None and time.monotonic() < deadline:
            time.sleep(0.2)
        if _server_pid() is not None:
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            time.sleep(1)
            if _server_pid() is not None:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    shutil.rmtree(session_dir(), ignore_errors=True)
    left = session_dir().exists()
    return {"ok": not left, "stopped": stopped or pid is not None,
            "signedInStateLeft": left, "folder": str(session_dir())}


def _print(reply: dict[str, Any]) -> None:
    if not reply.get("ok"):
        print(f"Error: {reply.get('error')}")
        return
    if "text" in reply:
        print(reply["text"])
        print(f"--- {reply.get('url', '')}")
    else:
        for key, value in reply.items():
            if key == "ok":
                continue
            print(f"{key}: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The tester's own browser (#144).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("start", help="start the background browser signed in as a sign-in")
    p.add_argument("--as", dest="signin", required=True)
    p.add_argument("--base-url", default=creds.ASSOCIATION_APPS)
    p.add_argument("--headed", action="store_true")
    p.add_argument("--idle-minutes", type=float, default=60.0)
    p = sub.add_parser("_serve")
    p.add_argument("--base-url", required=True)
    p.add_argument("--headed", action="store_true")
    p.add_argument("--idle-minutes", type=float, default=60.0)
    p = sub.add_parser("as", help="sign out, then sign in as another sign-in")
    p.add_argument("signin")
    p = sub.add_parser("open", help="open a page: a path such as /mentorsessions")
    p.add_argument("where")
    p = sub.add_parser("click", help="click a button, link, tab or text")
    p.add_argument("text")
    p.add_argument("--nth", type=int)
    p = sub.add_parser("fill", help="type into a field named by its label (never a password box)")
    p.add_argument("label")
    p.add_argument("value")
    p.add_argument("--nth", type=int)
    p = sub.add_parser("choose", help="pick an option in a drop-down named by its label")
    p.add_argument("label")
    p.add_argument("option")
    p.add_argument("--nth", type=int)
    p = sub.add_parser("wait", help="wait for text to appear")
    p.add_argument("text")
    p.add_argument("--seconds", type=float, default=30.0)
    sub.add_parser("text", help="the page's visible text")
    p = sub.add_parser("shot", help="a screenshot, saved under ~/.cache/cbm-tester/shots/")
    p.add_argument("name", nargs="?", default="page")
    p.add_argument("--full", action="store_true")
    sub.add_parser("status", help="who is signed in, and where")
    sub.add_parser("stop", help="sign out, close the browser and delete the signed-in state")
    args = parser.parse_args(argv)

    if args.cmd == "_serve":
        try:
            base = creds.check_address(args.base_url)
        except creds.AddressError as exc:
            print(exc)
            return 2
        return _serve(base, args.headed, args.idle_minutes)
    try:
        if args.cmd == "start":
            reply = _start(args.signin.strip(), args.base_url, args.headed, args.idle_minutes)
        elif args.cmd == "stop":
            reply = _stop()
        else:
            req = {k: v for k, v in vars(args).items() if v is not None}
            reply = _ask(req)
    except ToolError as exc:
        reply = {"ok": False, "error": str(exc)}
    _print(reply)
    return 0 if reply.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
