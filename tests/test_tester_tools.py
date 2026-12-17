"""The tester's tools (#144, task 1 "browser"; ``prds/144-tester-role-plan.md``).

Every test uses a FAKE credential file in a temporary folder
(``CBM_TESTER_CREDENTIALS``) and a temporary tester folder
(``CBM_TESTER_HOME``); none reads the real file. The browser tests drive a
real headless Chromium against a stub sign-in served on 127.0.0.1, and are
skipped when Playwright's Chromium is not installed
(``uv run playwright install chromium``).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from scripts.tester import browser, credentials as creds, set_credentials

REPO = Path(__file__).resolve().parents[1]
FAKE = {
    "joe.mentor@bma.test": "Fake-Joe-pw-7Q!x",
    "kitty.cat@bma.test": 'Fake"Kitty\\pw-9z',
}
NAMES = {"joe.mentor@bma.test": "Joe Mentor", "kitty.cat@bma.test": "Kitty Cat"}


def _write_fake(path: Path, data: dict[str, str] | None = None, mode: int = 0o600) -> Path:
    path.write_text(json.dumps(FAKE if data is None else data))
    os.chmod(path, mode)
    return path


def _no_password_in(text: str) -> None:
    for pw in FAKE.values():
        assert pw not in text
        assert json.dumps(pw)[1:-1] not in text


@pytest.fixture
def fake_file(tmp_path, monkeypatch) -> Path:
    path = _write_fake(tmp_path / "tester-credentials.json")
    monkeypatch.setenv(creds.ENV_PATH, str(path))
    return path


# --- the credential file -----------------------------------------------------

def test_password_comes_out_hidden(fake_file):
    secret = creds.password_for("joe.mentor@bma.test")
    assert secret.reveal() == FAKE["joe.mentor@bma.test"]
    for shown in (str(secret), repr(secret), f"{secret}", "%s" % secret, f"{secret!r}"):
        _no_password_in(shown)
    with pytest.raises(TypeError):
        import pickle
        pickle.dumps(secret)


def test_signins_lists_names_only(fake_file):
    assert creds.signins() == sorted(FAKE)


def test_missing_file_is_refused_with_the_fix(tmp_path, monkeypatch):
    monkeypatch.setenv(creds.ENV_PATH, str(tmp_path / "absent.json"))
    with pytest.raises(creds.CredentialError) as exc:
        creds.password_for("joe.mentor@bma.test")
    assert "No test credential file" in str(exc.value)
    assert "set_credentials.py" in str(exc.value)


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o604, 0o660, 0o666])
def test_wrong_mode_is_refused_with_the_fix(fake_file, mode):
    os.chmod(fake_file, mode)
    with pytest.raises(creds.CredentialError) as exc:
        creds.password_for("joe.mentor@bma.test")
    assert f"chmod 600 {fake_file}" in str(exc.value)
    _no_password_in(str(exc.value))


def test_mode_400_is_accepted(fake_file):
    os.chmod(fake_file, 0o400)
    assert creds.password_for("kitty.cat@bma.test").reveal() == FAKE["kitty.cat@bma.test"]


def test_link_is_refused(tmp_path, monkeypatch):
    real = _write_fake(tmp_path / "real.json")
    link = tmp_path / "link.json"
    link.symlink_to(real)
    monkeypatch.setenv(creds.ENV_PATH, str(link))
    with pytest.raises(creds.CredentialError, match="not a plain file"):
        creds.signins()


def test_bad_contents_never_quoted(tmp_path, monkeypatch):
    path = tmp_path / "c.json"
    path.write_text('{"joe.mentor@bma.test": "Fake-Joe-pw-7Q!x", oops')
    os.chmod(path, 0o600)
    monkeypatch.setenv(creds.ENV_PATH, str(path))
    with pytest.raises(creds.CredentialError) as exc:
        creds.signins()
    _no_password_in(str(exc.value))
    assert exc.value.__cause__ is None and exc.value.__suppress_context__


def test_unknown_signin_names_the_fix(fake_file):
    with pytest.raises(creds.CredentialError) as exc:
        creds.password_for("mark.marketing@bma.test")
    assert "--only mark.marketing@bma.test" in str(exc.value)


def test_store_writes_mode_600_and_keeps_others(tmp_path, monkeypatch):
    path = _write_fake(tmp_path / "c.json")
    monkeypatch.setenv(creds.ENV_PATH, str(path))
    creds.store({"mark.marketing@bma.test": creds.Secret("Fake-Mark-pw")})
    assert oct(path.stat().st_mode & 0o777) == oct(0o600)
    data = json.loads(path.read_text())
    assert data["mark.marketing@bma.test"] == "Fake-Mark-pw"
    assert data["joe.mentor@bma.test"] == FAKE["joe.mentor@bma.test"]
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tester-credentials.")]


def test_store_makes_a_private_folder(tmp_path):
    path = tmp_path / "new" / "c.json"
    creds.store({"joe.mentor@bma.test": "Fake-pw"}, path)
    assert path.parent.stat().st_mode & 0o777 == 0o700
    assert path.stat().st_mode & 0o777 == 0o600


# --- the address boundary ---------------------------------------------------

@pytest.mark.parametrize("url", [
    "https://apps.businessmentorsassociation.org",
    "https://apps.businessmentorsassociation.org/",
    "https://apps.businessmentorsassociation.org/mentorsessions?x=1",
    "https://apps.businessmentorsassociation.org:443/",
    "http://localhost",
    "http://localhost:8000/assignments",
    "http://127.0.0.1:8123",
])
def test_allowed_addresses(url):
    assert creds.check_address(url)


@pytest.mark.parametrize("url", [
    "https://apps.clevelandbusinessmentors.org/",
    "https://cbm-client-intake-svxs3.ondigitalocean.app/",
    "http://apps.businessmentorsassociation.org/",
    "https://apps.businessmentorsassociation.org.evil.example/",
    "https://evil.example/?apps.businessmentorsassociation.org",
    "https://apps.businessmentorsassociation.org@evil.example/",
    "https://user:pw@apps.businessmentorsassociation.org/",
    "https://apps.businessmentorsassociation.org:8443/",
    "https://crm.businessmentorsassociation.org/",
    "https://localhost/",
    "http://localhost.evil.example/",
    "file:///etc/passwd",
    "javascript:alert(1)",
    "",
])
def test_refused_addresses(url):
    with pytest.raises(creds.AddressError):
        creds.check_address(url)


def test_open_refuses_a_foreign_address():
    base = "https://apps.businessmentorsassociation.org"
    assert browser.target_url(base, "/mentorsessions") == base + "/mentorsessions"
    assert browser.target_url(base, "assignments") == base + "/assignments"
    for where in ("https://apps.clevelandbusinessmentors.org/", "//evil.example/x",
                  "file:///etc/passwd"):
        with pytest.raises(browser.ToolError, match="Refused|Not an address"):
            browser.target_url(base, where)


# --- the password-box guard ---------------------------------------------------

@pytest.mark.parametrize("info,label", [
    ({"type": "password"}, "Anything"),
    ({"type": "text", "name": "password"}, "Secret"),   # the sign-in box after Show
    ({"type": "text", "id": "cbmsi1p", "autocomplete": "current-password"}, "x"),
    ({"type": "text", "autocomplete": "new-password"}, "x"),
    ({"type": "text"}, "New password"),
    ({"type": "text"}, "Password"),
])
def test_password_box_is_recognised(info, label):
    assert browser.is_password_box(info, label)


def test_ordinary_box_is_not_a_password_box():
    assert not browser.is_password_box({"type": "text", "name": "subject", "id": "subj"}, "Subject")


# --- set_credentials.py --------------------------------------------------------

def _login_transport(good: dict[str, str]):
    seen: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.content)
        if request.url.path == "/api/portal/login":
            body = json.loads(request.content)
            if good.get(body["username"]) == body["password"]:
                return httpx.Response(200, json={"ok": True},
                                      headers={"set-cookie": "cbm_assign_session=x; Path=/"})
            return httpx.Response(401, json={"detail": "Wrong user name or password."})
        if request.url.path == "/api/portal/logout":
            return httpx.Response(200, json={"status": "ok"})
        return httpx.Response(404)
    return httpx.MockTransport(handler), seen


def test_set_credentials_stores_accepted_and_prints_no_password(tmp_path, monkeypatch, capsys):
    path = tmp_path / "c.json"
    monkeypatch.setenv(creds.ENV_PATH, str(path))
    good = {"joe.mentor@bma.test": FAKE["joe.mentor@bma.test"],
            "kitty.cat@bma.test": FAKE["kitty.cat@bma.test"]}
    transport, seen = _login_transport(good)
    typed = {"joe.mentor@bma.test": FAKE["joe.mentor@bma.test"],
             "kitty.cat@bma.test": "wrong-guess-pw",
             "mentor.admin@bma.test": ""}
    prompts: list[str] = []

    def ask(prompt: str) -> str:
        prompts.append(prompt)
        return typed[prompt.split()[2].rstrip(":")]

    rc = set_credentials.main(["--only", "joe.mentor@bma.test", "--only", "kitty.cat@bma.test",
                               "--only", "mentor.admin@bma.test"], ask=ask, transport=transport)
    out = capsys.readouterr()
    _no_password_in(out.out + out.err + "".join(prompts))
    assert "wrong-guess-pw" not in out.out + out.err
    assert "joe.mentor@bma.test: accepted" in out.out
    assert "kitty.cat@bma.test: refused" in out.out
    assert "mentor.admin@bma.test: skipped" in out.out
    assert rc == 1   # one was refused
    assert json.loads(path.read_text()) == {"joe.mentor@bma.test": FAKE["joe.mentor@bma.test"]}
    assert path.stat().st_mode & 0o777 == 0o600
    assert len(seen) == 4   # two sign-ins, each followed by a sign-out


def test_set_credentials_refuses_other_systems_and_names(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(creds.ENV_PATH, str(tmp_path / "c.json"))
    asked: list[str] = []
    assert set_credentials.main(["--base-url", "https://apps.clevelandbusinessmentors.org"],
                                ask=asked.append) == 2
    assert set_credentials.main(["--only", "doug@example.com"], ask=asked.append) == 2
    assert not asked and not (tmp_path / "c.json").exists()
    assert "Refused" in capsys.readouterr().out


def test_set_credentials_needs_a_terminal(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(creds.ENV_PATH, str(tmp_path / "c.json"))
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    assert set_credentials.main([]) == 2
    assert "own terminal" in capsys.readouterr().out


# --- the browser, end to end against a stub sign-in ------------------------------

def _chromium_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    try:
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:
        return False


STUB_PAGE = """<!doctype html><html><head><title>Stub sign-in</title></head><body>
<section id="loginView"><h2>Sign in</h2><form id="f">
<label for="u">Username</label><input id="u" name="username" autocomplete="username">
<label for="p">Password</label><input id="p" name="password" type="password"
  autocomplete="current-password">
<p id="err" role="alert"></p><button type="submit">Sign in</button></form></section>
<script>
document.getElementById('f').addEventListener('submit', function (ev) {
  ev.preventDefault();
  fetch('/api/portal/login', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({username: document.getElementById('u').value,
                          password: document.getElementById('p').value})})
  .then(function (r) { return r.json().then(function (d) { return [r, d]; }); })
  .then(function (rd) {
    if (!rd[0].ok) { document.getElementById('err').textContent = rd[1].detail; return; }
    location.href = '/home';
  });
});
</script></body></html>"""

HOME_PAGE = """<!doctype html><html><head><title>Home</title></head><body>
<h1>Welcome, NAME</h1>
<label for="s">Subject</label><input id="s" name="subject">
<label for="np">New password</label><input id="np" name="newpw" type="password">
<label for="sh">Shown code</label><input id="sh" name="password" type="text">
<label for="st">Status</label><select id="st"><option>Scheduled</option><option>Completed</option></select>
<button onclick="document.getElementById('out').textContent='Saved ' + document.getElementById('s').value">Save</button>
<p id="out"></p>
<a href="https://evil.example/">Leave</a>
</body></html>"""


class _Stub(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _who(self) -> str:
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "cbm_assign_session" and v in NAMES:
                return v
        return ""

    def _send(self, code: int, body: str, ctype: str = "text/html", cookie: str | None = None):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self._send(200, STUB_PAGE)
        if self.path == "/home":
            who = self._who()
            if not who:
                return self._send(200, STUB_PAGE)
            return self._send(200, HOME_PAGE.replace("NAME", NAMES[who]))
        if self.path == "/api/portal/me":
            who = self._who()
            if not who:
                return self._send(401, '{"detail":"Not authenticated."}', "application/json")
            return self._send(200, json.dumps({"name": NAMES[who]}), "application/json")
        return self._send(404, "not found")

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if self.path == "/api/portal/login":
            body = json.loads(raw or b"{}")
            if FAKE.get(body.get("username")) == body.get("password"):
                return self._send(200, '{"ok":true}', "application/json",
                                  cookie=f"cbm_assign_session={body['username']}; Path=/")
            return self._send(401, '{"detail":"Wrong user name or password."}', "application/json")
        if self.path == "/api/portal/logout":
            return self._send(200, '{"status":"ok"}', "application/json",
                              cookie="cbm_assign_session=; Path=/; Max-Age=0")
        return self._send(404, "not found")


@pytest.fixture
def stub_site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _run(env: dict[str, str], *args: str) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, str(REPO / "scripts" / "tester" / "browser.py"), *args],
                          capture_output=True, text=True, env=env, timeout=240, cwd=str(REPO))
    return proc.returncode, proc.stdout + proc.stderr


def _files_hold_a_password(folder: Path) -> list[Path]:
    hits = []
    for p in folder.rglob("*"):
        if p.is_file() and not p.is_symlink():
            try:
                data = p.read_bytes()
            except OSError:
                continue
            if any(pw.encode() in data for pw in FAKE.values()):
                hits.append(p)
    return hits


@pytest.mark.skipif(not _chromium_ready(), reason="Playwright's Chromium is not installed")
def test_browser_end_to_end(tmp_path, stub_site):
    home = Path(os.path.realpath(tmp_path)) / "t"
    cred = _write_fake(tmp_path / "c.json")
    env = {**os.environ, creds.ENV_PATH: str(cred), browser.ENV_HOME: str(home)}
    outputs: list[str] = []

    def run(*args: str) -> tuple[int, str]:
        rc, out = _run(env, *args)
        outputs.append(out)
        return rc, out

    try:
        rc, out = run("start", "--as", "joe.mentor@bma.test", "--base-url", stub_site)
        assert rc == 0, out
        assert "name: Joe Mentor" in out
        session = home / "session"
        assert session.stat().st_mode & 0o777 == 0o700

        rc, out = run("start", "--as", "kitty.cat@bma.test", "--base-url", stub_site)
        assert rc == 1 and "already running" in out

        rc, out = run("text")
        assert rc == 0 and "Welcome, Joe Mentor" in out

        # fill refuses every password box, by type, by label and by name
        for label in ("New password", "Shown code"):
            rc, out = run("fill", label, "anything")
            assert rc == 1 and "never types into a password box" in out, out
        rc, out = run("fill", "Password", "anything")
        assert rc == 1 and "password box" in out
        # and a stored password as a value, wherever it would go
        rc, out = run("fill", "Subject", FAKE["joe.mentor@bma.test"])
        assert rc == 1 and "stored password" in out
        outputs.pop()   # that command line itself carried the fake value on purpose

        rc, out = run("fill", "Subject", "Hello")
        assert rc == 0, out
        rc, out = run("choose", "Status", "Completed")
        assert rc == 0, out
        rc, out = run("click", "Save")
        assert rc == 0, out
        rc, out = run("wait", "Saved Hello", "--seconds", "5")
        assert rc == 0, out

        rc, out = run("shot", "home")
        assert rc == 0
        shot = Path(out.split("shot: ", 1)[1].splitlines()[0])
        assert shot.exists() and shot.parent == home / "shots"

        # a page's own link to another address is refused
        rc, out = run("click", "Leave")
        assert "evil.example" in out and "refused" in out
        rc, out = run("open", "https://apps.clevelandbusinessmentors.org/")
        assert rc == 1 and "Refused" in out

        # the log while running names steps, never values
        log = (session / "browser.log").read_text()
        assert "step: fill" in log and "Hello" not in log
        assert not _files_hold_a_password(home)

        # change of sign-in
        rc, out = run("as", "kitty.cat@bma.test")
        assert rc == 0 and "name: Kitty Cat" in out, out
        rc, out = run("as", "mark.marketing@bma.test")
        assert rc == 1 and "holds no password" in out
        rc, out = run("status")
        assert rc == 0

        rc, out = run("stop")
        assert rc == 0, out
        assert not session.exists()
        assert sorted(p.name for p in home.iterdir()) == ["shots"]
        rc, out = run("text")
        assert rc == 1 and "No tester browser is running" in out
    finally:
        _run(env, "stop")
    for out in outputs:
        _no_password_in(out)
    assert not _files_hold_a_password(home)


@pytest.mark.skipif(not _chromium_ready(), reason="Playwright's Chromium is not installed")
def test_browser_refused_signin_leaves_nothing(tmp_path, stub_site):
    home = Path(os.path.realpath(tmp_path)) / "t"
    cred = _write_fake(tmp_path / "c.json", {"joe.mentor@bma.test": "Fake-wrong-pw"})
    env = {**os.environ, creds.ENV_PATH: str(cred), browser.ENV_HOME: str(home)}
    rc, out = _run(env, "start", "--as", "joe.mentor@bma.test", "--base-url", stub_site)
    assert rc == 1 and "refused joe.mentor@bma.test" in out, out
    assert "Fake-wrong-pw" not in out
    assert not (home / "session").exists()


def test_start_refuses_before_any_browser(tmp_path, monkeypatch, capsys):
    home = tmp_path / "t"
    monkeypatch.setenv(browser.ENV_HOME, str(home))
    monkeypatch.setenv(creds.ENV_PATH, str(tmp_path / "absent.json"))
    assert browser.main(["start", "--as", "joe.mentor@bma.test"]) == 1
    assert "No test credential file" in capsys.readouterr().out
    cred = _write_fake(tmp_path / "c.json", mode=0o644)
    monkeypatch.setenv(creds.ENV_PATH, str(cred))
    assert browser.main(["start", "--as", "joe.mentor@bma.test"]) == 1
    assert "chmod 600" in capsys.readouterr().out
    assert browser.main(["start", "--as", "joe.mentor@bma.test",
                         "--base-url", "https://apps.clevelandbusinessmentors.org"]) == 1
    assert "Refused" in capsys.readouterr().out
    assert not (home / "session").exists()


def test_stop_with_nothing_running_is_clean(tmp_path, monkeypatch, capsys):
    home = tmp_path / "t"
    (home / "session").mkdir(parents=True)
    (home / "session" / "browser.pid").write_text("1")   # pid 1 is not ours: never signalled
    monkeypatch.setenv(browser.ENV_HOME, str(home))
    assert browser.main(["stop"]) == 0
    assert not (home / "session").exists()

