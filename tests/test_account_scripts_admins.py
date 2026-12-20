"""The agreed administrators script (#130, task 3 "admins").

Every name and address here is invented, at example.com; nothing signs in to a
real CRM or reads a real credential file or a real list of administrators
(ruling 130.8: that list lives only in a private file, never the repository).
"""
from __future__ import annotations

import asyncio
import io
import os
from pathlib import Path

import pytest

from scripts.accounts import common as c
from scripts.accounts import make_admins as m

BASE = "https://crm.example-chapter.org"
ADMIN_PW = "Fake-Admin-pw-3K%q"

TECH = "pat.example@demo.example.com"
SUPPORT = "sam.sample@association.example.com"


class FakeCRM:
    def __init__(self, users=None):
        self.users = {u["id"]: dict(u) for u in (users or [])}
        self.writes: list[tuple] = []
        self._n = 0

    async def app_user(self):
        return {"user": {"userName": "crm.config", "type": "admin"}}

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0, **_):
        assert entity == "User" and max_size <= 200
        cond = where[0]
        if cond["type"] == "in":
            rows = [u for u in self.users.values() if u.get("type") in cond["value"]]
        else:
            value = str(cond["value"]).lower()
            rows = [u for u in self.users.values()
                    if str(u.get(cond["attribute"]) or "").lower() == value]
        rows = sorted(rows, key=lambda u: u["userName"])
        return {"total": len(rows), "list": [dict(u) for u in rows[offset:offset + max_size]]}

    async def get(self, entity, record_id, select=None):
        return dict(self.users[record_id])

    async def create(self, entity, payload):
        self.writes.append(("create", entity, dict(payload)))
        self._n += 1
        rid = f"new{self._n}"
        self.users[rid] = dict(payload, id=rid)
        return {"id": rid}

    async def update(self, entity, rid, payload):  # pragma: no cover - must never run
        self.writes.append(("update", entity, rid, payload))


def _user(rid, name, type_="admin", active=True, email=None):
    return {"id": rid, "userName": name, "type": type_, "isActive": active,
            "emailAddress": email}


SYSTEM = [_user("u1", "admin"), _user("u2", "crm.config"), _user("u3", "demo.provision")]


def _values(tmp_path: Path) -> Path:
    path = tmp_path / "demo-values.yaml"
    path.write_text(f"chapter:\n  name: Demo Chapter\n  slug: demo\n"
                    f"crm:\n  base_url: {BASE}/\n", encoding="utf-8")
    return path


def _env(tmp_path: Path) -> Path:
    path = tmp_path / "demo.env"
    path.write_text(f"ESPO_ADMIN_BASE={BASE}\nESPO_ADMIN_USER=crm.config\n"
                    f"ESPO_ADMIN_PASS={ADMIN_PW}\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return path


MULTI = f"""\
association:
  support_administrator:
    name: Sam Sample
    chapter: elsewhere
    email: {SUPPORT}
  technical_person:
    name: Pat Q Example
    email: {TECH}
other:
  technical_person:
    name: Nobody Else
    email: nobody@other.example.com
"""


def _admins(tmp_path: Path, text: str = MULTI, mode: int = 0o600) -> Path:
    path = tmp_path / "administrators.yaml"
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)
    return path


def _run(tmp_path, crm, *extra, admins_text=MULTI, section="association"):
    out = io.StringIO()
    calls: list = []

    async def sign_in(base, user, password):
        calls.append((base, user))
        return crm

    argv = ["--values", str(_values(tmp_path)), "--env-file", str(_env(tmp_path)),
            "--admins", str(_admins(tmp_path, admins_text))]
    if section:
        argv += ["--section", section]
    args = m.argparse.ArgumentParser()
    c.add_common_arguments(args)
    args.add_argument("--admins")
    args.add_argument("--section")
    ns = args.parse_args(list(argv) + list(extra))
    code = c.run_script(lambda: m.run(ns, out=out, sign_in=sign_in), out=out)
    return code, out.getvalue(), calls


# --- the private list --------------------------------------------------------

def test_read_agreed_picks_the_section_and_splits_names(tmp_path):
    ch = c.load_chapter(_values(tmp_path))
    agreed = m.read_agreed(_admins(tmp_path), ch, "association")
    assert [(a.role, a.email, a.first_name, a.last_name) for a in agreed] == [
        ("support administrator", SUPPORT, "Sam", "Sample"),
        ("technical person", TECH, "Pat Q", "Example")]


def test_read_agreed_single_chapter_file_and_slug_section(tmp_path):
    ch = c.load_chapter(_values(tmp_path))
    one = f"technical_person:\n  name: Pat Example\n  email: {TECH}\n"
    assert [a.email for a in m.read_agreed(_admins(tmp_path, one), ch)] == [TECH]
    by_slug = f"demo:\n  technical_person:\n    - name: Pat Example\n      email: {TECH}\n" \
              f"other:\n  technical_person:\n    name: X Y\n    email: x@other.example.com\n"
    assert [a.email for a in m.read_agreed(_admins(tmp_path, by_slug), ch)] == [TECH]


def test_several_sections_and_none_named_is_refused_without_values(tmp_path):
    ch = c.load_chapter(_values(tmp_path))
    with pytest.raises(c.Refused) as exc:
        m.read_agreed(_admins(tmp_path), ch)
    assert "--section" in str(exc.value)
    assert TECH not in str(exc.value) and "Sam" not in str(exc.value)


@pytest.mark.parametrize("mode", [0o644, 0o640])
def test_private_list_readable_by_others_is_refused_before_sign_in(tmp_path, mode):
    ch = c.load_chapter(_values(tmp_path))
    with pytest.raises(c.Refused, match="chmod 600"):
        m.read_agreed(_admins(tmp_path, mode=mode), ch, "association")


def test_bad_email_is_refused_without_printing_it(tmp_path):
    ch = c.load_chapter(_values(tmp_path))
    bad = "technical_person:\n  name: Pat Example\n  email: not-an-address\n"
    with pytest.raises(c.Refused) as exc:
        m.read_agreed(_admins(tmp_path, bad), ch)
    assert "not-an-address" not in str(exc.value)


def test_default_private_file_is_outside_the_repository(tmp_path):
    ch = c.load_chapter(_values(tmp_path))
    path = m.default_admins_file(ch)
    assert path == Path.home() / ".config/cbm-admins/administrators-demo.yaml"
    assert m.REPO not in path.parents


# --- the run -------------------------------------------------------------------

def test_dry_run_plans_both_and_writes_nothing(tmp_path):
    crm = FakeCRM(SYSTEM)
    code, out, calls = _run(tmp_path, crm)
    assert code == c.EXIT_WORK
    assert crm.writes == []
    assert out.count("would    create Admin") == 2
    assert "no password" in out and ADMIN_PW not in out
    assert "Dry run: nothing changed. 2 change(s)" in out
    assert calls == [(BASE, "crm.config")]


def test_apply_makes_admins_with_no_password_and_rerun_changes_nothing(tmp_path):
    crm = FakeCRM(SYSTEM)
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert code == c.EXIT_OK, out
    made = [w[2] for w in crm.writes]
    assert [p["userName"] for p in made] == [SUPPORT, TECH]
    for p in made:
        assert p["type"] == "admin" and p["isActive"] is True
        assert p["emailAddress"] == p["userName"]
        assert not any(k.startswith("password") for k in p)
        assert "teamsIds" not in p and "rolesIds" not in p
    assert (made[1]["firstName"], made[1]["lastName"]) == ("Pat Q", "Example")
    crm.writes.clear()
    code, out, _ = _run(tmp_path, crm)
    assert code == c.EXIT_OK and crm.writes == []
    assert "Dry run: nothing to do." in out


def test_a_person_already_present_by_email_is_not_duplicated(tmp_path):
    crm = FakeCRM(SYSTEM + [_user("p1", "pat", email=TECH),
                            _user("p2", SUPPORT.upper(), email=None)])
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert crm.writes == []
    assert code == c.EXIT_OK, out
    assert out.count("ok       Admin") == 2


def test_present_but_not_an_active_admin_is_reported_never_changed(tmp_path):
    crm = FakeCRM(SYSTEM + [_user("p1", TECH, type_="regular", email=TECH),
                            _user("p2", SUPPORT, active=False, email=SUPPORT)])
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert code == c.EXIT_WORK
    assert crm.writes == []
    assert "type is 'regular', wanted 'admin'" in out
    assert "isActive is False, wanted True" in out


def test_an_admin_not_on_the_list_is_flagged_and_left(tmp_path):
    crm = FakeCRM(SYSTEM + [_user("x1", "someone@demo.example.com"),
                            _user("x2", "old.admin", active=False),
                            _user("r1", "regular.person", type_="regular")])
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert code == c.EXIT_WORK
    assert [w[0] for w in crm.writes] == ["create", "create"]
    assert "differs  Admin someone@demo.example.com: active, not on the agreed list" in out
    assert "differs  Admin old.admin: inactive, not on the agreed list" in out
    for system in ("Admin admin:", "Admin crm.config:", "Admin demo.provision:",
                   "regular.person"):
        assert system not in out


def test_provisioning_user_named_in_the_credential_file_is_not_flagged(tmp_path):
    crm = FakeCRM(SYSTEM + [_user("u9", "custom.provisioner")])
    env = _env(tmp_path)
    env.write_text(env.read_text() + "ESPO_PROVISION_USERNAME=custom.provisioner\n")
    out = io.StringIO()

    async def sign_in(base, user, password):
        return crm

    ns = m.argparse.Namespace(values=str(_values(tmp_path)), env_file=str(env),
                              admins=str(_admins(tmp_path)), section="association",
                              apply=False)
    code = c.run_script(lambda: m.run(ns, out=out, sign_in=sign_in), out=out)
    assert code == c.EXIT_WORK
    assert "custom.provisioner" not in out.getvalue()
    assert "Admin demo.provision" in out.getvalue()  # the default name is flagged now


def test_mismatched_crm_is_refused_before_sign_in(tmp_path):
    crm = FakeCRM(SYSTEM)
    env = _env(tmp_path)
    env.write_text(env.read_text().replace(BASE, "https://crm.other.example.com"))
    out = io.StringIO()
    calls: list = []

    async def sign_in(base, user, password):  # pragma: no cover - must not run
        calls.append(base)
        return crm

    ns = m.argparse.Namespace(values=str(_values(tmp_path)), env_file=str(env),
                              admins=str(_admins(tmp_path)), section="association",
                              apply=True)
    assert c.run_script(lambda: m.run(ns, out=out, sign_in=sign_in), out=out) == c.EXIT_REFUSED
    assert calls == [] and crm.writes == []
