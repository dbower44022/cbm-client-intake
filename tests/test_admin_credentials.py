"""#159: which CRM a script's credentials go to. The address is https and
carries no sign-in, and a named credential file supplies it or the run stops;
it is never completed from the environment. No CRM is reached."""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import espo_admin  # noqa: E402
from sandbox import targets  # noqa: E402

GOOD = "https://crm.businessmentorsassociation.org"
STALE = "https://crm.clevelandbusinessmentors.org"
SECRET = "s3cret"


@pytest.fixture(autouse=True)
def _nothing_is_sent(monkeypatch):
    async def login(*_a, **_k):
        raise AssertionError("a credential was sent")

    monkeypatch.setattr(espo_admin, "login_token", login)
    for key in ("ESPO_ADMIN_BASE", "ESPO_ADMIN_USER", "ESPO_ADMIN_PASS",
                "ADMIN_BASE", "ADMIN_USER", "ADMIN_PASS", "ESPO_BASE_URL", "ESPO_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def _file(tmp_path, *lines) -> Path:
    path = tmp_path / "chapter.env"
    path.write_text("\n".join(lines) + "\n")
    return path


BAD = [
    "http://crm.example.org",
    "HTTP://crm.example.org/",
    "http://localhost:8080",
    "crm.example.org",
    f"https://admin:{SECRET}@crm.example.org",
    f"https://admin:{SECRET}/x@crm.example.org",      # a slash hides it from a URL parser
    f"http://{SECRET}@crm.example.org",
]


@pytest.mark.parametrize("base", BAD)
def test_an_unsafe_address_is_refused_before_anything_is_sent(base, capsys):
    env = {"ESPO_ADMIN_BASE": base, "ESPO_ADMIN_USER": "admin", "ESPO_ADMIN_PASS": "pw"}
    with pytest.raises(SystemExit) as exc:
        asyncio.run(espo_admin.connect(env))
    shown = "".join(capsys.readouterr())
    assert exc.value.code == 2 and "REFUSING" in shown
    assert SECRET not in shown and "admin" not in shown and "://crm" not in shown


@pytest.mark.parametrize("base", [BAD[0], BAD[4]])
def test_the_applications_key_is_never_sent_to_one_either(base, tmp_path, monkeypatch):
    path = _file(tmp_path, f"ESPO_ADMIN_BASE={base}", "ESPO_API_KEY=k")
    with pytest.raises(SystemExit):
        targets.api_connection(str(path))
    settings = SimpleNamespace(espo_base_url=base, espo_api_key="k", request_timeout_seconds=9)
    monkeypatch.setattr("core.config.get_settings", lambda: settings)
    with pytest.raises(SystemExit):
        targets.api_connection(None)


def test_a_safe_or_missing_address_passes():
    assert espo_admin.credentials({"ESPO_ADMIN_BASE": GOOD + "/"})[0] == GOOD
    assert espo_admin.credentials({}) == ("", "", "")


def test_a_file_without_an_address_is_never_completed_from_the_environment(
        tmp_path, monkeypatch, capsys):
    for key in espo_admin.ADDRESS_KEYS:
        monkeypatch.setenv(key, STALE)
    path = _file(tmp_path, "ESPO_ADMIN_USER=admin", "ESPO_ADMIN_PASS=pw", "ESPO_ADMIN_BASE=")
    for read in (lambda: espo_admin.load_env(path, prefer_file=True),
                 lambda: targets.load_env_file(str(path)),
                 lambda: targets.api_connection(str(path))):
        with pytest.raises(SystemExit) as exc:
            read()
        assert exc.value.code == 2
    shown = capsys.readouterr().err
    assert str(path) in shown and "ESPO_ADMIN_BASE" in shown and STALE not in shown


def test_the_files_own_address_wins_whichever_name_it_uses(tmp_path, monkeypatch):
    monkeypatch.setenv("ESPO_ADMIN_BASE", STALE)
    monkeypatch.setenv("ESPO_BASE_URL", STALE)
    path = _file(tmp_path, f"ADMIN_BASE={GOOD}")          # the older spelling
    assert espo_admin.credentials(targets.load_env_file(str(path)))[0] == GOOD
    path = _file(tmp_path, f"ESPO_ADMIN_BASE={GOOD}", "ESPO_API_KEY=k")
    assert targets.api_connection(str(path)) == (GOOD, "k", 30)


def test_a_web_console_with_no_file_still_works(tmp_path, monkeypatch):
    """No file named and no .env in the container: the environment is used."""
    monkeypatch.setattr(espo_admin, "REPO", tmp_path)
    for key, value in (("BASE", STALE), ("USER", "admin"), ("PASS", "pw")):
        monkeypatch.setenv(f"ESPO_ADMIN_{key}", value)
    assert espo_admin.credentials(espo_admin.load_env()) == (STALE, "admin", "pw")


def test_the_launcher_starts_nothing_without_the_files_own_address(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("launcher_test", ROOT / "scripts/run_with_admin.py")
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    started = []
    monkeypatch.setattr(launcher.subprocess, "call",
                        lambda argv, env, cwd: started.append(env["ESPO_ADMIN_BASE"]) or 0)
    monkeypatch.setenv("ESPO_ADMIN_BASE", STALE)
    sign_in = ("ESPO_ADMIN_USER=admin", "ESPO_ADMIN_PASS=pw")
    for lines in (sign_in, (*sign_in, "ESPO_ADMIN_BASE=http://crm.example.org")):
        monkeypatch.setattr(sys, "argv", ["x", "--env", str(_file(tmp_path, *lines)), "child.py"])
        with pytest.raises(SystemExit):
            launcher.main()
    assert started == []
    path = _file(tmp_path, *sign_in, f"ESPO_ADMIN_BASE={GOOD}")
    monkeypatch.setattr(sys, "argv", ["x", "--env", str(path), "child.py"])
    assert launcher.main() == 0 and started == [GOOD]
