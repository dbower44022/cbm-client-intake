"""The account scripts' shared module (#130, task 1 "common").

Every test uses a FAKE values file and a FAKE credential file in a temporary
folder, and a fake CRM; nothing here signs in to a real CRM or reads a real
credential file.
"""
from __future__ import annotations

import asyncio
import io
import logging
import os
import stat
from pathlib import Path

import pytest

from scripts.accounts import common as c

BASE = "https://crm.example-chapter.org"
ADMIN_PW = "Fake-Admin-pw-3K%q"


class FakeCRM:
    def __init__(self, users=None, *, me_type="admin"):
        self.users = {u["id"]: dict(u) for u in (users or [])}
        self.me_type = me_type
        self.writes: list[tuple] = []

    async def app_user(self):
        return {"user": {"userName": "crm.config", "type": self.me_type}}

    async def list(self, entity, *, where=None, select=None, max_size=50, **_):
        assert entity == "User"
        value = where[0]["value"].lower()
        return {"list": [{"id": u["id"], "userName": u["userName"]}
                         for u in self.users.values() if u["userName"].lower() == value]}

    async def get(self, entity, record_id, select=None):
        return dict(self.users[record_id])

    async def create(self, entity, payload):  # pragma: no cover - never reached here
        self.writes.append(("create", entity, payload))

    async def update(self, entity, rid, payload):  # pragma: no cover
        self.writes.append(("update", entity, rid, payload))


def _values(tmp_path: Path, base: str = BASE + "/", slug: str = "demo") -> Path:
    path = tmp_path / f"{slug}-values.yaml"
    path.write_text(f"chapter:\n  name: Demo Chapter\n  slug: {slug}\n"
                    f"crm:\n  base_url: {base}\n", encoding="utf-8")
    return path


def _env(tmp_path: Path, base: str = BASE, mode: int = 0o600, extra: str = "") -> Path:
    path = tmp_path / "demo.env"
    path.write_text(f"# demo\nESPO_ADMIN_BASE={base}\nESPO_ADMIN_USER=crm.config\n"
                    f"ESPO_ADMIN_PASS={ADMIN_PW}\n{extra}", encoding="utf-8")
    os.chmod(path, mode)
    return path


def _signer(crm: FakeCRM, calls: list):
    async def sign_in(base, user, password):
        calls.append((base, user))
        assert isinstance(password, c.Secret)
        return crm
    return sign_in


# --- the chapter and the address guard ----------------------------------------

def test_load_chapter_and_default_credential_file(tmp_path):
    ch = c.load_chapter(_values(tmp_path))
    assert (ch.slug, ch.name, ch.crm_base) == ("demo", "Demo Chapter", BASE)
    assert c.default_credential_file(ch) == Path.home() / ".config/cbm-demo/demo.env"


@pytest.mark.parametrize("base", [
    "https://crm-test.clevelandbusinessmentors.org/",
    "http://crm.example-chapter.org/",
    "https://crm.example-chapter.org:8443/",
    "https://user@crm.example-chapter.org/",
    "https://crm.example-chapter.org/espo",
])
def test_values_file_with_a_bad_crm_is_refused(tmp_path, base):
    with pytest.raises(c.Refused):
        c.load_chapter(_values(tmp_path, base=base))


@pytest.mark.parametrize("env_base", [
    "https://crm.other-chapter.org",
    "https://crm.example-chapter.org.evil.com",
    "https://crm-test.clevelandbusinessmentors.org",
    "",
])
def test_mismatched_or_crm_test_address_is_refused_before_any_sign_in(tmp_path, env_base):
    ch = c.load_chapter(_values(tmp_path))
    calls: list = []
    with pytest.raises(c.Refused) as exc:
        asyncio.run(c.connect_admin(ch, _env(tmp_path, base=env_base),
                                    sign_in=_signer(FakeCRM(), calls)))
    assert calls == []
    assert ADMIN_PW not in str(exc.value)


def test_connect_admin_signs_in_and_requires_an_admin(tmp_path):
    ch = c.load_chapter(_values(tmp_path))
    calls: list = []
    _client, admin = asyncio.run(c.connect_admin(ch, _env(tmp_path),
                                                sign_in=_signer(FakeCRM(), calls)))
    assert calls == [(BASE, "crm.config")]
    assert admin.password.reveal() == ADMIN_PW
    assert ADMIN_PW not in repr(admin) and ADMIN_PW not in str(admin)
    with pytest.raises(c.Refused):
        asyncio.run(c.connect_admin(ch, _env(tmp_path),
                                    sign_in=_signer(FakeCRM(me_type="regular"), [])))


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o604])
def test_credential_file_readable_by_others_is_refused(tmp_path, mode):
    ch = c.load_chapter(_values(tmp_path))
    calls: list = []
    with pytest.raises(c.Refused, match="chmod 600"):
        asyncio.run(c.connect_admin(ch, _env(tmp_path, mode=mode),
                                    sign_in=_signer(FakeCRM(), calls)))
    assert calls == []


def test_credential_file_ignores_the_process_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("ESPO_ADMIN_BASE", "https://crm-test.clevelandbusinessmentors.org")
    ch = c.load_chapter(_values(tmp_path))
    admin = c.read_admin(_env(tmp_path), ch)
    assert admin.base == BASE


# --- users ---------------------------------------------------------------------

def test_find_user_and_differences():
    crm = FakeCRM([{"id": "u1", "userName": "Crm.Config", "type": "regular",
                    "isActive": True}])
    user = asyncio.run(c.find_user(crm, "crm.config"))
    assert user["id"] == "u1"
    assert asyncio.run(c.find_user(crm, "nobody")) is None
    wanted = {"userName": "crm.config", "type": "admin", "isActive": True,
              "password": "x"}
    assert c.differences(user, wanted, ("type", "isActive")) == [
        "type is 'regular', wanted 'admin'"]
    assert all("password" not in d for d in c.differences(user, wanted))


# --- passwords -------------------------------------------------------------------

def test_generated_password_is_a_secret_and_never_shown():
    pw = c.generate_password()
    raw = pw.reveal()
    assert len(raw) == 32 and raw == raw.strip()
    assert raw not in (str(pw), repr(pw), f"{pw}", "%s" % pw)
    assert sum(ch.isupper() for ch in raw) >= 2 and sum(ch.isdigit() for ch in raw) >= 2
    assert c.generate_password().reveal() != raw
    assert c.hide(f"error near {raw}!", pw) == f"error near {c.Secret.PLACEHOLDER}!"


def test_append_keeps_every_line_and_sets_mode_600(tmp_path):
    path = _env(tmp_path, mode=0o644, extra="# keep me\nOTHER_KEY=\"quoted value\"\n")
    before = path.read_text(encoding="utf-8")
    pw = c.generate_password()
    assert c.append_secrets(path, {"DEMO_TEST_PASS": pw}) == ["DEMO_TEST_PASS"]
    after = path.read_text(encoding="utf-8")
    assert after.startswith(before)
    assert after[len(before):] == f"DEMO_TEST_PASS={pw.reveal()}\n"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []
    assert c.credential_keys(path) >= {"ESPO_ADMIN_PASS", "OTHER_KEY", "DEMO_TEST_PASS"}


def test_append_adds_a_newline_to_an_unterminated_file_and_makes_a_new_one(tmp_path):
    path = tmp_path / "f.env"
    path.write_text("A=1", encoding="utf-8")
    c.append_secrets(path, {"B": c.Secret("two-two-2X")})
    assert path.read_text(encoding="utf-8") == "A=1\nB=two-two-2X\n"
    fresh = tmp_path / "new" / "x.env"
    c.append_secrets(fresh, {"C": c.Secret("three-3X")})
    assert stat.S_IMODE(fresh.stat().st_mode) == 0o600
    assert stat.S_IMODE(fresh.parent.stat().st_mode) == 0o700


def test_append_refuses_a_key_already_held_and_writes_nothing(tmp_path):
    path = _env(tmp_path)
    before = path.read_text(encoding="utf-8")
    pw = c.generate_password()
    with pytest.raises(c.Refused) as exc:
        c.append_secrets(path, {"NEW_KEY": pw, "ESPO_ADMIN_PASS": pw})
    assert path.read_text(encoding="utf-8") == before
    assert pw.reveal() not in str(exc.value) and ADMIN_PW not in str(exc.value)


@pytest.mark.parametrize("key,value", [
    ("lower", c.Secret("abc")), ("A B", c.Secret("abc")),
    ("KEY", "plain-text"), ("KEY", c.Secret("two\nlines")), ("KEY", c.Secret(" pad")),
])
def test_append_refuses_bad_keys_and_values(tmp_path, key, value):
    path = tmp_path / "f.env"
    with pytest.raises(c.Refused) as exc:
        c.append_secrets(path, {key: value})
    assert not path.exists()
    raw = value.reveal() if isinstance(value, c.Secret) else value
    assert raw.strip() not in str(exc.value)


def test_append_refuses_a_link(tmp_path):
    real = tmp_path / "real.env"
    real.write_text("A=1\n")
    link = tmp_path / "link.env"
    link.symlink_to(real)
    with pytest.raises(c.Refused):
        c.append_secrets(link, {"B": c.Secret("bee-bee-1X")})
    assert real.read_text() == "A=1\n"


# --- the plan and the exit codes ----------------------------------------------------

def test_dry_run_plan_writes_nothing_and_exits_1(tmp_path):
    out = io.StringIO()
    crm = FakeCRM()
    plan = c.Plan(apply=False, out=out)
    plan.present("User admin")
    plan.change("create", "User crm.config", "type Admin, active")
    assert plan.finish() == c.EXIT_WORK
    assert crm.writes == []
    text = out.getvalue()
    assert "would    create User crm.config — type Admin, active" in text
    assert "--apply" in text


def test_plan_exit_codes():
    assert c.Plan(apply=False, out=io.StringIO()).finish() == c.EXIT_OK
    p = c.Plan(apply=True, out=io.StringIO()); p.change("create", "x")
    assert p.finish() == c.EXIT_OK
    p = c.Plan(apply=True, out=io.StringIO()); p.differs("User x", "type is 'regular'")
    assert p.finish() == c.EXIT_WORK
    p = c.Plan(apply=True, out=io.StringIO()); p.failed("User x", "refused")
    assert p.finish() == c.EXIT_REFUSED


def test_plan_never_shows_a_guarded_password():
    out = io.StringIO()
    pw = c.generate_password()
    plan = c.Plan(apply=True, out=out)
    plan.guard(pw)
    plan.failed("User x", f"CRM said: bad value {pw.reveal()}")
    plan.change("set", "password", f"{pw}")
    assert pw.reveal() not in out.getvalue()
    assert all(pw.reveal() not in line for line in plan.lines)


def test_run_script_maps_exceptions_to_exit_codes():
    import httpx

    from core.espo import EspoError, EspoTransportError

    async def ok():
        return 0

    def raising(exc):
        async def f():
            raise exc
        return f

    out = io.StringIO()
    assert c.run_script(ok, out=out) == c.EXIT_OK
    assert c.run_script(raising(c.Refused("no")), out=out) == c.EXIT_REFUSED
    assert c.run_script(raising(EspoTransportError("down")), out=out) == c.EXIT_UNREACHABLE
    assert c.run_script(raising(httpx.ConnectError("down")), out=out) == c.EXIT_UNREACHABLE
    assert c.run_script(raising(EspoError("403")), out=out) == c.EXIT_REFUSED


def test_nothing_logs_or_prints_a_password(tmp_path, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    ch = c.load_chapter(_values(tmp_path))
    env = _env(tmp_path)
    asyncio.run(c.connect_admin(ch, env, sign_in=_signer(FakeCRM(), [])))
    pw = c.generate_password()
    c.append_secrets(env, {"DEMO_PASS": pw})
    c.credential_keys(env)
    captured = capsys.readouterr()
    for secret in (ADMIN_PW, pw.reveal()):
        assert secret not in caplog.text
        assert secret not in captured.out + captured.err


def test_common_arguments_and_credential_file_for(tmp_path):
    import argparse

    parser = argparse.ArgumentParser()
    c.add_common_arguments(parser)
    ch = c.load_chapter(_values(tmp_path))
    args = parser.parse_args(["--values", str(ch.values_path)])
    assert args.apply is False
    assert c.credential_file_for(args, ch) == c.default_credential_file(ch)
    args = parser.parse_args(["--values", "v", "--env-file", str(tmp_path / "x.env"), "--apply"])
    assert args.apply and c.credential_file_for(args, ch) == tmp_path / "x.env"
