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


# --- task 2: make_config_admin (crm.config) ------------------------------------------

from scripts.accounts import make_config_admin as mca  # noqa: E402

INSTALL_PW = "Fake-Install-pw-9Zx"


class LiveFakeCRM(FakeCRM):
    """A fake CRM whose sign-ins check each user's password, and whose create
    adds a user that can then sign in."""

    def __init__(self, users=None, passwords=None, *, fail_create=False):
        super().__init__(users)
        self.passwords = dict(passwords or {})
        self.fail_create = fail_create
        self.signed_in: list[str] = []
        self._me = None

    def signer(self):
        async def sign_in(base, user, password):
            assert isinstance(password, c.Secret)
            if self.passwords.get(user) != password.reveal():
                raise c.Refused("The CRM refused the administrator's sign-in "
                                "(Service account credentials were rejected.).")
            self.signed_in.append(user)
            self._me = user
            return self
        return sign_in

    async def app_user(self):
        return {"user": {"userName": self._me, "type": "admin"}}

    async def create(self, entity, payload):
        self.writes.append(("create", entity, {k: v for k, v in payload.items()
                                               if not k.startswith("password")}))
        if self.fail_create:
            raise RuntimeError(f"bad request near {payload['password']}")
        uid = f"u{len(self.users) + 1}"
        self.users[uid] = {"id": uid, **{k: v for k, v in payload.items()
                                         if not k.startswith("password")}}
        self.passwords[payload["userName"]] = payload["password"]
        return {"id": uid}


def _cfg_env(tmp_path, user, pw, extra=""):
    path = tmp_path / "demo.env"
    path.write_text(f"# demo chapter\nESPO_ADMIN_BASE={BASE}\nOTHER=keep me\n"
                    f"ESPO_ADMIN_USER={user}\nESPO_ADMIN_PASS={pw}\n{extra}",
                    encoding="utf-8")
    os.chmod(path, 0o600)
    return path


def _run_cfg(tmp_path, env, crm, apply=False):
    out = io.StringIO()
    args = mca.argparse.Namespace(values=str(_values(tmp_path)), env_file=str(env),
                                  apply=apply)
    code = asyncio.run(mca.run(args, out=out, sign_in=crm.signer()))
    return code, out.getvalue()


CONFIG = {"id": "cfg", "userName": "crm.config", "type": "admin", "isActive": True,
          "emailAddress": None, "cLinkedContactId": None}


def test_config_admin_new_chapter_dry_run_writes_nothing(tmp_path):
    env = _cfg_env(tmp_path, "admin", ADMIN_PW)
    before = env.read_text()
    crm = LiveFakeCRM(passwords={"admin": ADMIN_PW})
    code, text = _run_cfg(tmp_path, env, crm)
    assert code == c.EXIT_WORK
    assert crm.writes == [] and env.read_text() == before
    assert "would    create User crm.config" in text
    assert "admin moved to ESPO_INSTALL_ADMIN_USER" in text
    assert ADMIN_PW not in text


def test_config_admin_new_chapter_apply_moves_the_installer_and_reruns_clean(tmp_path):
    env = _cfg_env(tmp_path, "admin", ADMIN_PW)
    crm = LiveFakeCRM(passwords={"admin": ADMIN_PW})
    code, text = _run_cfg(tmp_path, env, crm, apply=True)
    assert code == c.EXIT_OK, text
    held = c.read_credential_file(env)
    assert held["ESPO_INSTALL_ADMIN_USER"] == "admin"
    assert held["ESPO_INSTALL_ADMIN_PASS"] == ADMIN_PW
    assert held["ESPO_ADMIN_USER"] == "crm.config"
    minted = held["ESPO_ADMIN_PASS"]
    assert minted != ADMIN_PW and len(minted) == 32
    assert crm.passwords["crm.config"] == minted
    lines = env.read_text().splitlines()
    assert lines[:3] == ["# demo chapter", f"ESPO_ADMIN_BASE={BASE}", "OTHER=keep me"]
    assert lines[3:5] == ["ESPO_ADMIN_USER=crm.config", f"ESPO_ADMIN_PASS={minted}"]
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    made = crm.writes[0][2]
    assert made["userName"] == "crm.config" and made["type"] == "admin" and made["isActive"]
    assert "emailAddress" not in made and "teamsIds" not in made
    assert minted not in text and ADMIN_PW not in text
    # A rerun signs in as crm.config and changes nothing.
    crm.writes.clear()
    before = env.read_text()
    code, text = _run_cfg(tmp_path, env, crm, apply=True)
    assert code == c.EXIT_OK and crm.writes == [] and env.read_text() == before
    assert "ok       User crm.config" in text
    assert minted not in text


def test_config_admin_at_the_association_reports_present_and_changes_nothing(tmp_path):
    env = _cfg_env(tmp_path, "crm.config", ADMIN_PW)
    before = env.read_text()
    crm = LiveFakeCRM([CONFIG], {"crm.config": ADMIN_PW})
    for apply in (False, True):
        code, text = _run_cfg(tmp_path, env, crm, apply=apply)
        assert code == c.EXIT_OK, text
        assert "ok       User crm.config" in text
        assert ("Done: 0 change(s)" if apply else "Dry run: nothing to do.") in text
    assert crm.writes == [] and env.read_text() == before
    assert crm.signed_in == ["crm.config", "crm.config"]


@pytest.mark.parametrize("change,needle", [
    ({"type": "regular"}, "type is 'regular'"),
    ({"isActive": False}, "isActive is False"),
    ({"emailAddress": "x@example.org"}, "emailAddress is 'x@example.org'"),
])
def test_config_admin_that_differs_is_reported_never_altered(tmp_path, change, needle):
    env = _cfg_env(tmp_path, "crm.config", ADMIN_PW)
    before = env.read_text()
    crm = LiveFakeCRM([dict(CONFIG, **change)], {"crm.config": ADMIN_PW})
    code, text = _run_cfg(tmp_path, env, crm, apply=True)
    assert code == c.EXIT_WORK
    assert needle in text and "left as it is" in text
    assert crm.writes == [] and env.read_text() == before


def test_config_admin_existing_on_a_new_chapter_is_reported_never_altered(tmp_path):
    env = _cfg_env(tmp_path, "admin", ADMIN_PW)
    before = env.read_text()
    crm = LiveFakeCRM([CONFIG], {"admin": ADMIN_PW})
    code, text = _run_cfg(tmp_path, env, crm, apply=True)
    assert code == c.EXIT_WORK and "holds no password for it" in text
    assert crm.writes == [] and env.read_text() == before


def test_config_admin_after_a_restore_is_remade_with_the_installer(tmp_path):
    extra = f"ESPO_INSTALL_ADMIN_USER=admin\nESPO_INSTALL_ADMIN_PASS={INSTALL_PW}\n"
    env = _cfg_env(tmp_path, "crm.config", ADMIN_PW, extra)
    crm = LiveFakeCRM(passwords={"admin": INSTALL_PW})   # the restore removed crm.config
    code, text = _run_cfg(tmp_path, env, crm)
    assert code == c.EXIT_WORK and crm.writes == []
    assert "ESPO_ADMIN_PASS replaced" in text
    code, text = _run_cfg(tmp_path, env, crm, apply=True)
    assert code == c.EXIT_OK, text
    held = c.read_credential_file(env)
    assert held["ESPO_ADMIN_USER"] == "crm.config"
    assert held["ESPO_ADMIN_PASS"] not in (ADMIN_PW, INSTALL_PW)
    assert held["ESPO_INSTALL_ADMIN_PASS"] == INSTALL_PW
    assert crm.passwords["crm.config"] == held["ESPO_ADMIN_PASS"]
    for secret in (ADMIN_PW, INSTALL_PW, held["ESPO_ADMIN_PASS"]):
        assert secret not in text


def test_config_admin_after_a_restore_without_installer_keys_is_refused(tmp_path):
    env = _cfg_env(tmp_path, "crm.config", ADMIN_PW)
    before = env.read_text()
    crm = LiveFakeCRM(passwords={"admin": INSTALL_PW})
    with pytest.raises(c.Refused, match="ESPO_INSTALL_ADMIN_USER") as exc:
        _run_cfg(tmp_path, env, crm, apply=True)
    assert ADMIN_PW not in str(exc.value)
    assert crm.writes == [] and env.read_text() == before


def test_config_admin_failed_create_hides_the_password_and_heals_on_rerun(tmp_path):
    env = _cfg_env(tmp_path, "admin", ADMIN_PW)
    crm = LiveFakeCRM(passwords={"admin": ADMIN_PW}, fail_create=True)
    code, text = _run_cfg(tmp_path, env, crm, apply=True)
    assert code == c.EXIT_REFUSED and "FAILED" in text
    minted = c.read_credential_file(env)["ESPO_ADMIN_PASS"]
    assert minted not in text
    crm.fail_create = False
    code, text = _run_cfg(tmp_path, env, crm, apply=True)
    assert code == c.EXIT_OK, text
    held = c.read_credential_file(env)
    assert crm.passwords["crm.config"] == held["ESPO_ADMIN_PASS"]
    assert held["ESPO_INSTALL_ADMIN_PASS"] == ADMIN_PW


@pytest.mark.parametrize("env_base", ["https://crm-test.clevelandbusinessmentors.org",
                                      "https://crm.other-chapter.org"])
def test_config_admin_refuses_a_wrong_crm_before_any_sign_in(tmp_path, env_base):
    env = _cfg_env(tmp_path, "admin", ADMIN_PW)
    env.write_text(env.read_text().replace(BASE, env_base))
    crm = LiveFakeCRM(passwords={"admin": ADMIN_PW})
    with pytest.raises(c.Refused):
        _run_cfg(tmp_path, env, crm, apply=True)
    assert crm.signed_in == [] and crm.writes == []


def test_config_admin_refuses_an_ambiguous_file(tmp_path):
    env = _cfg_env(tmp_path, "admin", ADMIN_PW,
                   f"ESPO_INSTALL_ADMIN_USER=admin2\nESPO_INSTALL_ADMIN_PASS={INSTALL_PW}\n")
    crm = LiveFakeCRM(passwords={"admin": ADMIN_PW})
    with pytest.raises(c.Refused):
        _run_cfg(tmp_path, env, crm, apply=True)
    assert crm.signed_in == [] and crm.writes == []


def test_config_admin_main_prints_no_password(tmp_path, capsys, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    env = _cfg_env(tmp_path, "admin", ADMIN_PW)
    crm = LiveFakeCRM(passwords={"admin": ADMIN_PW})
    real_run = mca.run

    async def run(args, *, out, sign_in=None):
        return await real_run(args, out=out, sign_in=crm.signer())
    monkeypatch.setattr(mca, "run", run)
    code = mca.main(["--values", str(_values(tmp_path)), "--env-file", str(env), "--apply"])
    assert code == c.EXIT_OK
    minted = c.read_credential_file(env)["ESPO_ADMIN_PASS"]
    captured = capsys.readouterr()
    for secret in (ADMIN_PW, minted):
        assert secret not in captured.out + captured.err and secret not in caplog.text

# === task 4: the per-team test users (make_test_users.py) =========================

from scripts.accounts import make_test_users as mtu  # noqa: E402

TEAMS = {"Client Administration Team": "t-ca", "Mentor Administration Team": "t-ma",
         "Partner Management Team": "t-pm", "Sponsor Management Team": "t-sm",
         "Marketing Admin Team": "t-mk", "Analytics Admin Team": "t-an",
         "Mentor Team": "t-mt", "Other Team": "t-x"}


class FakeFullCRM:
    """A CRM of Users, Teams, Contacts and mentor profiles, with every write kept."""

    def __init__(self):
        self.records = {"User": {}, "Contact": {}, "CMentorProfile": {},
                        "Team": {tid: {"id": tid, "name": n} for n, tid in TEAMS.items()}}
        self.writes: list[tuple] = []
        self.created_passwords: list[str] = []
        self._n = 0

    async def app_user(self):
        return {"user": {"userName": "crm.config", "type": "admin"}}

    async def list(self, entity, *, where=None, select=None, max_size=50, **_):
        rows = list(self.records[entity].values())
        for clause in where or []:
            a, v = clause["attribute"], clause["value"]
            rows = [r for r in rows if (str(r.get(a) or "").lower() == v.lower()
                                        if a == "userName" else r.get(a) == v)]
        return {"total": len(rows), "list": [dict(r) for r in rows[:max_size]]}

    async def get(self, entity, rid, select=None):
        return dict(self.records[entity][rid])

    async def create(self, entity, payload):
        self._n += 1
        rid = f"{entity.lower()}-{self._n}"
        rec = {k: v for k, v in payload.items() if not k.startswith("password")}
        if entity == "User":
            self.created_passwords.append(payload["password"])
        self.records[entity][rid] = {"id": rid, **rec}
        self.writes.append(("create", entity, rid))
        return {"id": rid}

    async def update(self, entity, rid, payload):
        self.records[entity][rid].update(payload)
        self.writes.append(("update", entity, rid, dict(payload)))
        return dict(self.records[entity][rid])


def _run_mtu(tmp_path, crm, *flags, slug="demo"):
    values = _values(tmp_path, slug=slug) if not (tmp_path / f"{slug}-values.yaml").exists() \
        else tmp_path / f"{slug}-values.yaml"
    env = tmp_path / "demo.env"
    if not env.exists():
        env = _env(tmp_path)
    args = mtu.parse_args(["--values", str(values), "--env-file", str(env), *flags])
    out = io.StringIO()
    code = asyncio.run(mtu.run(args, sign_in=_signer(crm, []), out=out))
    return code, out.getvalue(), env


def _users(crm):
    return {u["userName"]: u for u in crm.records["User"].values()}


def test_test_users_dry_run_plans_seven_and_writes_nothing(tmp_path):
    crm = FakeFullCRM()
    code, text, env = _run_mtu(tmp_path, crm)
    assert code == c.EXIT_WORK
    assert crm.writes == []
    assert "TEST_CLIENTADMIN_PASS" not in c.credential_keys(env)
    for role in ("clientadmin", "mentoradmin", "partner", "funder", "marketing",
                 "analytics", "mentor"):
        assert f"would    create User demo.test.{role}" in text
    assert "would    create CMentorProfile Test Mentor demo" in text
    assert "would    create Contact Test Mentor demo" in text


def test_test_users_apply_makes_seven_one_team_each_and_the_mentor_records(tmp_path, capsys):
    crm = FakeFullCRM()
    code, text, env = _run_mtu(tmp_path, crm, "--apply")
    assert code == c.EXIT_OK, text
    users = _users(crm)
    assert len(users) == 7
    for u in mtu.TEST_USERS:
        rec = users[f"demo.test.{u.role}"]
        assert rec["type"] == "regular" and rec["isActive"] is True
        assert rec["teamsIds"] == [TEAMS[u.team]]
        assert "emailAddress" not in rec
    held = c.read_credential_file(env)
    assert [held[u.env_key] for u in mtu.TEST_USERS] == crm.created_passwords
    (profile,) = crm.records["CMentorProfile"].values()
    mentor = users["demo.test.mentor"]
    assert profile["name"] == "Test Mentor demo"
    assert profile["assignedUserId"] == mentor["id"] and profile["assignedUsersIds"] == [mentor["id"]]
    assert (profile["mentorType"], profile["mentorStatus"], profile["acceptingNewClients"]) == \
        ("Mentor", "Active", True)
    assert "cbmEmail" not in profile
    (contact,) = crm.records["Contact"].values()
    assert profile["contactRecordId"] == contact["id"]
    assert contact["cContactType"] == ["Mentor"]
    printed = text + capsys.readouterr().out
    for pw in crm.created_passwords:
        assert pw not in printed


def test_test_users_rerun_changes_nothing(tmp_path):
    crm = FakeFullCRM()
    _run_mtu(tmp_path, crm, "--apply")
    before = len(crm.writes)
    for flags in ((), ("--apply",)):
        code, text, _ = _run_mtu(tmp_path, crm, *flags)
        assert code == c.EXIT_OK, text
        assert "Dry run: nothing to do." in text or "Done: 0 change(s)" in text
    assert len(crm.writes) == before


def test_test_users_differing_user_is_reported_and_left(tmp_path):
    crm = FakeFullCRM()
    crm.records["User"]["u9"] = {"id": "u9", "userName": "demo.test.partner", "type": "admin",
                                 "isActive": True, "teamsIds": ["t-pm", "t-x"]}
    code, text, _ = _run_mtu(tmp_path, crm, "--apply")
    assert code == c.EXIT_WORK
    assert "differs  User demo.test.partner" in text
    assert "type is 'admin'" in text and "wanted only Partner Management Team" in text
    assert ("update", "User", "u9") not in [w[:3] for w in crm.writes]
    assert crm.records["User"]["u9"]["type"] == "admin"


def test_test_users_deactivate_then_reactivate_returns_the_same_state(tmp_path):
    crm = FakeFullCRM()
    _run_mtu(tmp_path, crm, "--apply")
    snapshot = {e: {k: dict(v) for k, v in recs.items()} for e, recs in crm.records.items()}
    code, text, _ = _run_mtu(tmp_path, crm, "--deactivate")
    assert code == c.EXIT_WORK and all(u["isActive"] for u in _users(crm).values())
    code, text, _ = _run_mtu(tmp_path, crm, "--deactivate", "--apply")
    assert code == c.EXIT_OK, text
    assert not any(u["isActive"] for u in _users(crm).values())
    (profile,) = crm.records["CMentorProfile"].values()
    assert profile["mentorStatus"] == "Inactive"
    code, text, _ = _run_mtu(tmp_path, crm)
    assert code == c.EXIT_WORK and "--reactivate" in text
    assert _run_mtu(tmp_path, crm, "--reactivate", "--apply")[0] == c.EXIT_OK
    assert crm.records == snapshot
    assert _run_mtu(tmp_path, crm, "--reactivate")[0] == c.EXIT_OK


def test_test_users_deactivate_and_reactivate_together_is_refused():
    with pytest.raises(SystemExit):
        mtu.parse_args(["--values", "v", "--deactivate", "--reactivate"])


def test_test_users_missing_team_fails_that_user_only(tmp_path):
    crm = FakeFullCRM()
    del crm.records["Team"]["t-an"]
    code, text, _ = _run_mtu(tmp_path, crm, "--apply")
    assert code == c.EXIT_REFUSED
    assert "FAILED   User demo.test.analytics: the CRM has no team named" in text
    assert len(_users(crm)) == 6


def test_test_users_password_already_held_is_reused_not_reminted(tmp_path):
    crm = FakeFullCRM()
    env = _env(tmp_path, extra="TEST_FUNDER_PASS=Held-pw-from-a-stopped-run-9Z\n")
    code, text, _ = _run_mtu(tmp_path, crm, "--apply")
    assert code == c.EXIT_OK, text
    assert "Held-pw-from-a-stopped-run-9Z" in crm.created_passwords
    assert "Held-pw-from-a-stopped-run-9Z" not in text
    assert "already held" in text


def test_test_users_create_failure_hides_the_password_and_keeps_it(tmp_path):
    from core.espo import EspoError

    crm = FakeFullCRM()

    async def refusing(entity, payload):
        raise EspoError(f"400 bad password {payload.get('password')}")
    crm.create = refusing
    code, text, env = _run_mtu(tmp_path, crm, "--apply")
    assert code == c.EXIT_REFUSED
    held = c.read_credential_file(env)
    for u in mtu.TEST_USERS:
        assert held[u.env_key] not in text
    assert "used on the next run" in text


def test_test_users_at_the_association_go_to_the_tester_file(tmp_path, monkeypatch):
    import json

    tester = tmp_path / "tester-credentials.json"
    tester.write_text(json.dumps({"joe.mentor@bma.test": "keep-me-1X"}), encoding="utf-8")
    os.chmod(tester, 0o600)
    monkeypatch.setenv("CBM_TESTER_CREDENTIALS", str(tester))
    crm = FakeFullCRM()
    code, text, env = _run_mtu(tmp_path, crm, "--apply", slug="bma")
    assert code == c.EXIT_OK, text
    data = json.loads(tester.read_text(encoding="utf-8"))
    assert data["joe.mentor@bma.test"] == "keep-me-1X"
    assert [data[f"bma.test.{u.role}"] for u in mtu.TEST_USERS] == crm.created_passwords
    assert not any(k.startswith("TEST_") for k in c.credential_keys(env))
    assert stat.S_IMODE(tester.stat().st_mode) == 0o600
    for pw in crm.created_passwords:
        assert pw not in text
