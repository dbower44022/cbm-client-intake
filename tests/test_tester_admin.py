"""The tester's administrator script (#144, task 2 "admin"; ruling TR4).

Every test uses a FAKE credential file in a temporary folder
(``CBM_TESTER_CREDENTIALS``), a fake administrator's credential file and a fake
CRM client; nothing here signs in to a real CRM or reads a real file.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import stat
from pathlib import Path

import pytest

from scripts.tester import credentials as creds, make_tester_admin as mta

ASSOCIATION = "https://crm.businessmentorsassociation.org"
ADMIN_PW = "Fake-Admin-pw-3K!q"
OTHER = {"joe.mentor@bma.test": "Fake-Joe-pw-7Q!x"}


class FakeCRM:
    """Answers like an EspoClient acting as an administrator."""

    def __init__(self, users: list[dict] | None = None, *, me_type: str = "admin",
                 create_error: Exception | None = None) -> None:
        self.users = {u["id"]: dict(u) for u in (users or [])}
        self.me_type = me_type
        self.create_error = create_error
        self.creates: list[tuple[str, dict]] = []
        self.updates: list[tuple[str, str, dict]] = []

    async def app_user(self):
        return {"user": {"userName": "crm.config", "type": self.me_type}}

    async def list(self, entity, *, where=None, select=None, max_size=50, **_):
        assert entity == "User"
        value = where[0]["value"]
        return {"list": [{"id": u["id"], "userName": u["userName"]}
                         for u in self.users.values() if u["userName"] == value]}

    async def get(self, entity, record_id, select=None):
        return dict(self.users[record_id])

    async def create(self, entity, payload):
        self.creates.append((entity, dict(payload)))
        if self.create_error:
            raise self.create_error
        uid = f"u{len(self.users) + 1}"
        self.users[uid] = {"id": uid, **{k: v for k, v in payload.items()
                                         if not k.startswith("password")}}
        return self.users[uid]

    async def update(self, entity, record_id, payload):
        self.updates.append((entity, record_id, dict(payload)))
        return self.users[record_id]


def _conformant(uid: str = "u1") -> dict:
    return {"id": uid, "userName": mta.USER_NAME, "type": "admin", "isActive": True,
            "firstName": "Tester", "lastName": "Admin", "emailAddress": mta.USER_NAME}


@pytest.fixture
def cred_file(tmp_path, monkeypatch) -> Path:
    path = tmp_path / "cfg" / "tester-credentials.json"
    monkeypatch.setenv(creds.ENV_PATH, str(path))
    return path


def _env_file(tmp_path: Path, base: str = ASSOCIATION) -> Path:
    path = tmp_path / "bma.env"
    path.write_text(f"ESPO_ADMIN_BASE={base}\nESPO_ADMIN_USER=crm.config\n"
                    f"ESPO_ADMIN_PASS={ADMIN_PW}\n")
    os.chmod(path, 0o600)
    return path


def _run(tmp_path: Path, crm: FakeCRM, *args: str, base: str = ASSOCIATION,
         sign_in_ok: bool = True):
    out = io.StringIO()
    seen = {"connect": [], "sign_in": []}

    async def connect(b, user, password):
        seen["connect"].append(b)
        return crm

    async def check_sign_in(b, user, password):
        seen["sign_in"].append((user, password.reveal()))
        return sign_in_ok

    # The shared credential loading refuses an unsafe or missing address itself,
    # on standard error and with the same exit code (#159).
    with contextlib.redirect_stderr(out):
        try:
            code = mta.main(["--env-file", str(_env_file(tmp_path, base)), *args], out=out,
                            connect=connect, check_sign_in=check_sign_in)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), seen


def _stored(path: Path) -> dict:
    return json.loads(path.read_text())


def _no_secret_in(text: str, *secrets: str) -> None:
    for s in (ADMIN_PW, *secrets):
        assert s not in text


# --- the boundary --------------------------------------------------------------

@pytest.mark.parametrize("base", [
    "https://crm-test.clevelandbusinessmentors.org",
    "https://crm.clevelandbusinessmentors.org",
    "https://crm.bbmentors.org",
    "http://crm.businessmentorsassociation.org",
    "https://crm.businessmentorsassociation.org.evil.example",
    "https://crm.businessmentorsassociation.org:8443",
    "https://user@crm.businessmentorsassociation.org",
    "https://crm.businessmentorsassociation.org/other",
    "",
])
def test_every_other_crm_is_refused_before_any_sign_in(tmp_path, cred_file, base):
    crm = FakeCRM()
    code, out, seen = _run(tmp_path, crm, "--apply", base=base)
    assert code == mta.EXIT_REFUSED
    assert "REFUSING" in out
    assert seen["connect"] == [] and crm.creates == [] and crm.updates == []
    assert not cred_file.exists()
    _no_secret_in(out)


def test_the_association_passes(tmp_path):
    assert mta.check_crm(ASSOCIATION + "/") == ASSOCIATION


def test_a_non_admin_sign_in_is_refused(tmp_path, cred_file):
    crm = FakeCRM(me_type="regular")
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert code == mta.EXIT_REFUSED and crm.creates == []
    assert not cred_file.exists()


# --- the dry run ---------------------------------------------------------------

def test_dry_run_writes_nothing(tmp_path, cred_file):
    crm = FakeCRM()
    code, out, seen = _run(tmp_path, crm)
    assert code == mta.EXIT_WORK
    assert "would create" in out and "Dry run: nothing changed" in out
    assert crm.creates == [] and crm.updates == [] and seen["sign_in"] == []
    assert not cred_file.exists()
    _no_secret_in(out)


def test_dry_run_new_password_writes_nothing(tmp_path, cred_file):
    creds.store({mta.USER_NAME: "Fake-old-pw-1", **OTHER})
    before = cred_file.read_bytes()
    crm = FakeCRM([_conformant()])
    code, out, _ = _run(tmp_path, crm, "--new-password")
    assert code == mta.EXIT_WORK and "would replace" in out
    assert crm.updates == [] and cred_file.read_bytes() == before


# --- apply ---------------------------------------------------------------------

def test_apply_creates_the_admin_and_stores_its_password_unprinted(tmp_path, cred_file):
    creds.store(OTHER)
    crm = FakeCRM()
    code, out, seen = _run(tmp_path, crm, "--apply")
    assert code == mta.EXIT_OK
    [(entity, payload)] = crm.creates
    assert entity == "User"
    for k, v in mta.WANTED.items():
        assert payload[k] == v
    assert payload["type"] == "admin" and payload["userName"] == "tester.admin@bma.test"
    assert "teamsIds" not in payload and "rolesIds" not in payload
    password = payload["password"]
    assert payload["passwordConfirm"] == password and len(password) >= 32
    stored = _stored(cred_file)
    assert stored[mta.USER_NAME] == password
    assert stored["joe.mentor@bma.test"] == OTHER["joe.mentor@bma.test"]  # others kept
    assert stat.S_IMODE(cred_file.stat().st_mode) == 0o600
    assert seen["sign_in"] == [(mta.USER_NAME, password)]
    assert "sign-in with it succeeded" in out
    _no_secret_in(out, password, *OTHER.values())


def test_a_rerun_changes_nothing(tmp_path, cred_file):
    crm = FakeCRM()
    assert _run(tmp_path, crm, "--apply")[0] == mta.EXIT_OK
    before, mtime = cred_file.read_bytes(), cred_file.stat().st_mtime_ns
    for args in ((), ("--apply",)):
        code, out, seen = _run(tmp_path, crm, *args)
        assert code == mta.EXIT_OK and "Nothing to do." in out
        assert len(crm.creates) == 1 and crm.updates == [] and seen["sign_in"] == []
        assert cred_file.read_bytes() == before and cred_file.stat().st_mtime_ns == mtime
        _no_secret_in(out, _stored(cred_file)[mta.USER_NAME])


def test_new_password_replaces_it_and_prints_nothing(tmp_path, cred_file):
    creds.store({mta.USER_NAME: "Fake-old-pw-1", **OTHER})
    crm = FakeCRM([_conformant()])
    code, out, seen = _run(tmp_path, crm, "--new-password", "--apply")
    assert code == mta.EXIT_OK and crm.creates == []
    [(entity, uid, payload)] = crm.updates
    assert entity == "User" and uid == "u1"
    assert set(payload) == {"password", "passwordConfirm"}
    new = payload["password"]
    assert new != "Fake-old-pw-1" and _stored(cred_file)[mta.USER_NAME] == new
    assert seen["sign_in"] == [(mta.USER_NAME, new)]
    _no_secret_in(out, new, "Fake-old-pw-1")


def test_existing_account_without_a_stored_password_is_reported(tmp_path, cred_file):
    crm = FakeCRM([_conformant()])
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert code == mta.EXIT_WORK and "--new-password" in out
    assert crm.creates == [] and crm.updates == [] and not cred_file.exists()


def test_a_differing_account_is_reported_never_altered(tmp_path, cred_file):
    creds.store({mta.USER_NAME: "Fake-old-pw-1"})
    user = dict(_conformant(), type="regular", isActive=False)
    crm = FakeCRM([user])
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert code == mta.EXIT_WORK
    assert "differs: type" in out and "differs: isActive" in out
    assert crm.creates == [] and crm.updates == []


def test_a_failed_create_never_shows_the_password(tmp_path, cred_file):
    from core.espo import EspoError

    class Echo(FakeCRM):
        async def create(self, entity, payload):
            self.creates.append((entity, dict(payload)))
            raise EspoError(f"create User failed: HTTP 400 {payload['password']}")

    crm = Echo()
    code, out, seen = _run(tmp_path, crm, "--apply")
    assert code == mta.EXIT_REFUSED and seen["sign_in"] == []
    password = crm.creates[0][1]["password"]
    assert password not in out and creds.Secret.PLACEHOLDER in out


def test_a_refused_sign_in_after_create_is_reported(tmp_path, cred_file):
    code, out, _ = _run(tmp_path, FakeCRM(), "--apply", sign_in_ok=False)
    assert code == mta.EXIT_REFUSED and "was refused" in out


def test_a_credential_file_open_to_others_stops_the_run(tmp_path, cred_file):
    creds.store(OTHER)
    os.chmod(cred_file, 0o644)
    crm = FakeCRM()
    code, out, _ = _run(tmp_path, crm, "--apply")
    assert code == mta.EXIT_REFUSED and "chmod 600" in out
    assert crm.creates == []


def test_generated_passwords_are_strong_and_hidden():
    seen = set()
    for _ in range(50):
        pw = mta.generate_password()
        value = pw.reveal()
        assert len(value) == 32 and value not in seen
        seen.add(value)
        assert any(c.isupper() for c in value) and any(c.islower() for c in value)
        assert any(c.isdigit() for c in value) and any(not c.isalnum() for c in value)
        assert value not in f"{pw} {pw!r}"
