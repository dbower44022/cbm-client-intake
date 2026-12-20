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


TOOLS_PAGE = """<!doctype html><html><head><title>Tools</title>
<style>#faults { height: 120px; overflow-y: auto; } #faults li { height: 40px; }
.dim { opacity: 0.4; cursor: not-allowed; } body { min-height: 3000px; }</style></head><body>
<h1>Tools</h1>
<section aria-label="Login faults"><ul id="faults">LIST</ul></section>
<button id="off" disabled>Off button</button>
<button id="soft" aria-disabled="true" class="dim">Soft button</button>
<label for="k">Key box</label><input id="k" name="keybox" value="secret-ish">
<label for="pw">Your password</label><input id="pw" name="pw" type="password">
<p id="keys"></p>
<a href="/other" target="_blank">New tab</a>
<a href="https://evil.example/" target="_blank">Away tab</a>
<script>document.addEventListener('keydown', function (e) {
  document.getElementById('keys').textContent = 'Last key ' + e.key; });</script>
</body></html>""".replace("LIST", "".join(f"<li>Fault {i}</li>" for i in range(1, 21)))

OTHER_PAGE = """<!doctype html><html><head><title>Other</title></head><body>
<h1>The other tab</h1></body></html>"""


# A column with a resize handle that, like frontend/shared/grid.js, answers only
# real pointer events and keeps its width over a reload.
GRID_PAGE = """<!doctype html><html><head><title>Grid</title>
<style>th { position: relative; width: 150px; } table { table-layout: fixed; }
.h { position: absolute; top: 0; right: 0; width: 12px; height: 100%; cursor: col-resize; }</style>
</head><body><p id="w"></p>
<table><thead><tr><th id="name">Name<span class="h" role="separator"
 aria-label="Resize the Name column"></span></th><th>Email</th></tr></thead>
<tbody><tr><td>Joe</td><td>joe@example.com</td></tr></tbody></table>
<script>
var th = document.getElementById('name'), h = th.querySelector('.h');
var kept = localStorage.getItem('nameWidth'); if (kept) th.style.width = kept + 'px';
function say() { document.getElementById('w').textContent = 'Page width ' + innerWidth; }
say(); addEventListener('resize', say);
h.addEventListener('pointerdown', function (e) {
  var x = e.clientX, w = th.getBoundingClientRect().width; h.setPointerCapture(e.pointerId);
  function move(ev) { th.style.width = Math.round(w + ev.clientX - x) + 'px'; }
  function up() { h.removeEventListener('pointermove', move); h.removeEventListener('pointerup', up);
    localStorage.setItem('nameWidth', Math.round(th.getBoundingClientRect().width)); }
  h.addEventListener('pointermove', move); h.addEventListener('pointerup', up);
});
</script></body></html>"""


# Like sessions/frontend/app.js uiMenuButton: an Other Actions menu that shuts
# on any scroll, below the fold; and a partner's name link beside a button of
# the same name, the link opening a new tab.
MENU_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Partners</title>
<style>body { min-height: 3000px; } .menu { position: fixed; background: #eee; }</style>
</head><body><h1>Partners</h1><p id="log"></p>
<button onclick="document.getElementById('log').textContent='Company button pressed'">Acme
 Partners</button> <a href="/other" target="_blank">Acme Partners</a>
<div style="height: 1800px"></div>
<button id="m" aria-haspopup="menu" aria-expanded="false">Other Actions \u25be</button>
<script>
var open_ = null, btn = document.getElementById('m');
function shut() { if (!open_) return; open_.remove(); open_ = null;
  btn.setAttribute('aria-expanded', 'false'); }
document.addEventListener('click', function (e) {
  if (open_ && !open_.contains(e.target) && e.target !== btn) shut(); });
window.addEventListener('scroll', shut, true);
btn.addEventListener('click', function (e) {
  e.stopPropagation(); if (open_) { shut(); return; }
  var l = document.createElement('div'); l.className = 'menu'; l.setAttribute('role', 'menu');
  var b = document.createElement('button'); b.setAttribute('role', 'menuitem');
  b.textContent = 'Mark inactive'; l.appendChild(b); document.body.appendChild(l);
  open_ = l; btn.setAttribute('aria-expanded', 'true'); });
</script></body></html>"""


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
        if self.path in ("/tools", "/other", "/grid", "/menu"):
            if not self._who():
                return self._send(200, STUB_PAGE)
            return self._send(200, {"/tools": TOOLS_PAGE, "/other": OTHER_PAGE,
                                    "/grid": GRID_PAGE, "/menu": MENU_PAGE}[self.path])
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
def test_browser_press_scroll_attrs_and_new_tab(tmp_path, stub_site):
    home = Path(os.path.realpath(tmp_path)) / "t"
    cred = _write_fake(tmp_path / "c.json")
    env = {**os.environ, creds.ENV_PATH: str(cred), browser.ENV_HOME: str(home)}
    outputs: list[str] = []

    def run(*args: str) -> tuple[int, str]:
        rc, out = _run(env, *args)
        outputs.append(out)
        return rc, out

    def field(out: str, key: str) -> str:
        return next(line.split(": ", 1)[1] for line in out.splitlines()
                    if line.startswith(key + ": "))

    try:
        rc, out = run("start", "--as", "joe.mentor@bma.test", "--base-url", stub_site)
        assert rc == 0, out
        rc, out = run("open", "/tools")
        assert rc == 0 and "title: Tools" in out, out

        # press: a key on whatever has the focus
        rc, out = run("click", "Key box")
        assert rc == 0, out
        rc, out = run("press", "Escape")
        assert rc == 0 and "pressed: Escape" in out and "Key box" in field(out, "focus"), out
        rc, out = run("wait", "Last key Escape", "--seconds", "5")
        assert rc == 0, out
        rc, out = run("press", "NotAKey")
        assert rc == 1 and "Could not press" in out
        rc, out = run("press", "Tab")   # on to the password box
        assert rc == 0 and "Your password" in field(out, "focus"), out
        assert "secret-ish" not in out   # never a field's value
        # in a password box only Tab, Shift+Tab and Escape
        rc, out = run("click", "Your password")
        assert rc == 0, out
        rc, out = run("press", "a")
        assert rc == 1 and "password box has the focus" in out, out
        rc, out = run("press", "Enter")
        assert rc == 1 and "password box" in out
        rc, out = run("press", "Shift+Tab")
        assert rc == 0, out

        # scroll: a named list (the part that scrolls around the match), then the page
        rc, out = run("scroll", "Fault 1", "--to", "end")
        assert rc == 0, out
        assert field(out, "scrolled") == "ul#faults"
        top = int(field(out, "scrollTop"))
        assert top > 0 and field(out, "atEnd") == "True", out
        assert "pageScrollY" in out
        rc, out = run("scroll", "Fault 1", "--to", "top")
        assert rc == 0 and int(field(out, "scrollTop")) == 0, out
        rc, out = run("scroll", "Fault 1", "--by", "50")
        assert rc == 0 and int(field(out, "scrollTop")) == 50, out
        rc, out = run("scroll", "page", "--by", "400")
        assert rc == 0 and int(field(out, "pageScrollY")) == 400, out
        rc, out = run("scroll", "Tools")
        assert rc == 1 and "Nothing that scrolls" in out
        rc, out = run("scroll", "Fault", "--to", "end")
        assert rc == 1 and "--nth" in out   # the same matching as click

        # attrs: drawn state, never a value
        rc, out = run("attrs", "Off button")
        assert rc == 0 and field(out, "disabled") == "True" and field(out, "tag") == "button", out
        rc, out = run("attrs", "Soft button")
        assert rc == 0, out
        assert field(out, "disabled") == "False" and field(out, "ariaDisabled") == "true"
        assert field(out, "opacity") == "0.4" and field(out, "cursor") == "not-allowed"
        assert field(out, "hidden") == "False"
        rc, out = run("attrs", "Key box")
        assert rc == 0 and "secret-ish" not in out and field(out, "tag") == "input", out

        # a link that opens a new tab: the tester moves into it
        rc, out = run("click", "New tab")
        assert rc == 0, out
        assert field(out, "newTab").endswith("/other") and field(out, "previousTab").endswith("/tools")
        rc, out = run("text")
        assert "The other tab" in out
        # a new tab to a refused address is closed; the tester stays put
        rc, out = run("open", "/tools")
        rc, out = run("click", "Away tab")
        assert "evil.example" in out and "refused" in field(out, "newTab"), out
        rc, out = run("text")
        assert "Tools" in out
    finally:
        _run(env, "stop")
    for out in outputs:
        _no_password_in(out)
    assert not _files_hold_a_password(home)


@pytest.mark.skipif(not _chromium_ready(), reason="Playwright's Chromium is not installed")
def test_browser_width_and_drag(tmp_path, stub_site):
    home = Path(os.path.realpath(tmp_path)) / "t"
    cred = _write_fake(tmp_path / "c.json")
    env = {**os.environ, creds.ENV_PATH: str(cred), browser.ENV_HOME: str(home)}
    outputs: list[str] = []

    def run(*args: str) -> tuple[int, str]:
        rc, out = _run(env, *args)
        outputs.append(out)
        return rc, out

    def field(out: str, key: str) -> str:
        return next(line.split(": ", 1)[1] for line in out.splitlines()
                    if line.startswith(key + ": "))

    try:
        rc, out = run("start", "--as", "joe.mentor@bma.test", "--base-url", stub_site)
        assert rc == 0, out
        rc, out = run("open", "/grid")
        assert rc == 0 and "title: Grid" in out, out

        # width: the page sees it, its own resize handler runs, the height stays
        rc, out = run("width", "900")
        assert rc == 0 and field(out, "innerWidth") == "900", out
        assert field(out, "innerHeight") == "900"
        rc, out = run("wait", "Page width 900", "--seconds", "5")
        assert rc == 0, out
        rc, out = run("width", "200")
        assert rc == 1 and "320 to 3840" in out
        rc, out = run("width", "600")
        assert rc == 0 and field(out, "innerWidth") == "600", out
        # and it lasts over a change of sign-in
        rc, out = run("as", "kitty.cat@bma.test")
        assert rc == 0, out
        rc, out = run("open", "/grid")
        assert rc == 0, out
        rc, out = run("wait", "Page width 600", "--seconds", "5")
        assert rc == 0, out
        rc, out = run("width", "1440")
        assert rc == 0, out

        # drag: real pointer events on a column's edge; the width is kept over a reload
        rc, out = run("drag", "Resize the Name column", "--by", "120")
        assert rc == 0, out
        before, after = int(field(out, "headingWidthBefore")), int(field(out, "headingWidthAfter"))
        assert abs(after - (before + 120)) <= 2, out
        rc, out = run("open", "/grid")
        assert rc == 0, out
        rc, out = run("drag", "Resize the Name column", "--by", "0", "--steps", "1")
        assert rc == 0 and abs(int(field(out, "headingWidthBefore")) - after) <= 2, out
        # one way only, and the same matching as click
        rc, out = run("drag", "Resize the Name column", "--by", "5", "--to", "Email")
        assert rc != 0 and "not allowed with" in out, out
        rc, out = run("drag", "Nothing like this", "--by", "5")
        assert rc == 1 and "Nothing visible" in out, out
        rc, out = run("drag", "Resize the Name column", "--to", "Email")
        assert rc == 0 and int(field(out, "headingWidthAfter")) > after, out
    finally:
        _run(env, "stop")
    for out in outputs:
        _no_password_in(out)
    assert not _files_hold_a_password(home)


@pytest.mark.skipif(not _chromium_ready(), reason="Playwright's Chromium is not installed")
def test_browser_click_by_role_and_menu_below_the_fold(tmp_path, stub_site):
    home = Path(os.path.realpath(tmp_path)) / "t"
    cred = _write_fake(tmp_path / "c.json")
    env = {**os.environ, creds.ENV_PATH: str(cred), browser.ENV_HOME: str(home)}

    def field(out: str, key: str) -> str:
        return next(line.split(": ", 1)[1] for line in out.splitlines()
                    if line.startswith(key + ": "))

    try:
        rc, out = _run(env, "start", "--as", "joe.mentor@bma.test", "--base-url", stub_site)
        assert rc == 0, out
        rc, out = _run(env, "open", "/menu")
        assert rc == 0 and "title: Partners" in out, out

        # the menu below the fold opens on the first press, without a retry
        rc, out = _run(env, "click", "Other Actions \u25be")
        assert rc == 0 and field(out, "menuOpen") == "True", out
        assert "retried" not in out, out
        rc, out = _run(env, "attrs", "Mark inactive", "--role", "menuitem")
        assert rc == 0 and field(out, "tag") == "button", out
        rc, out = _run(env, "press", "Escape")   # the stub keeps it open; a click outside shuts it
        rc, out = _run(env, "scroll", "page", "--to", "top")
        assert rc == 0, out

        # without --role the button wins, as before
        rc, out = _run(env, "click", "Acme Partners")
        assert rc == 0 and "newTab" not in out, out
        rc, out = _run(env, "wait", "Company button pressed", "--seconds", "5")
        assert rc == 0, out
        rc, out = _run(env, "click", "Acme Partners", "--role", "nothing")
        assert rc != 0
        # --role link reaches the link; its new tab is followed
        rc, out = _run(env, "click", "Acme Partners", "--role", "link")
        assert rc == 0 and field(out, "role") == "link", out
        assert field(out, "newTab").endswith("/other") and field(out, "previousTab").endswith("/menu")
        rc, out = _run(env, "click", "Acme Partners", "--role", "tab")
        assert rc == 1 and 'the tab "Acme Partners"' in out, out
    finally:
        _run(env, "stop")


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

