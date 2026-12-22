"""scripts/migrate_chapter_news_schema.py: which CRMs it may build, and the
role save EspoCRM 10 accepts (#89, #115)."""

import asyncio
import copy

import pytest

from scripts import migrate_chapter_news_schema as m


@pytest.mark.parametrize("base", [
    "https://crm.businessmentorsassociation.org",
    "https://crm.bbmentors.org",
    "https://crm.clevelandbusinessmentors.org",
])
def test_the_ruled_crms_are_allowed(base):
    assert m.refusal_for(base) is None


@pytest.mark.parametrize("base", [
    "",
    "https://crm-test.clevelandbusinessmentors.org",
    "https://crm.clevelandbusinessmentors.org.evil.com",
    "https://crm.example.org/?next=https://crm.clevelandbusinessmentors.org",
])
def test_every_other_address_is_refused(base):
    assert "REFUSING" in m.refusal_for(base)


class _Resp:
    status_code = 200


class _Client:
    """A CRM that refuses list-shaped field rules, as EspoCRM 10 does."""

    _base = "https://crm.example.org/api/v1"

    def __init__(self):
        self.role = {"id": "r1", "name": m.API_ROLE, "data": {"Contact": {"read": "all"}},
                     "fieldData": {"Contact": [], "CEvent": {"slug": {"edit": "no"}}}}

    async def list(self, *a, **k):
        return {"list": [{"id": "r1", "name": m.API_ROLE}]}

    async def get(self, *a, **k):
        return copy.deepcopy(self.role)

    async def update(self, entity, rid, body):
        rules = body.get("fieldData", self.role["fieldData"])
        if any(isinstance(v, list) for v in rules.values()):
            raise RuntimeError("Bad field-level data. Should be object.")
        self.role.update(copy.deepcopy(body))

    async def _request(self, *a, **k):
        return _Resp()


def test_the_grant_is_saved_and_no_field_rule_changes():
    client = _Client()
    done, _, failed = asyncio.run(m.grants(client, True, {m.NEWS, m.RECEIPT}))
    assert failed == [] and any("verified" in d for d in done)
    assert client.role["fieldData"] == {"Contact": {}, "CEvent": {"slug": {"edit": "no"}}}
    assert client.role["data"]["Contact"] == {"read": "all"}
    assert client.role["data"][m.NEWS]["edit"] == "all"


def test_a_refused_grant_is_reported_and_never_listed_as_set():
    client = _Client()
    client.role["fieldData"] = {"Contact": [{"title": "no"}]}      # rules nobody understands
    done, _, failed = asyncio.run(m.grants(client, True, {m.NEWS, m.RECEIPT}))
    assert done == [] and "not confirmed" in failed[0]
    assert m.NEWS not in client.role["data"]


def test_an_empty_env_file_name_never_falls_back_to_the_environment(monkeypatch, capsys):
    """``--env-file "$UNSET"`` must not write to whatever CRM the terminal names."""
    async def connect(_env):
        raise AssertionError("signed in")

    monkeypatch.setattr(m, "connect", connect)
    monkeypatch.setattr("sys.argv", ["x", "--env-file", "", "--apply"])
    monkeypatch.setenv("ESPO_ADMIN_BASE", "https://crm.bbmentors.org")
    with pytest.raises(SystemExit) as exc:
        asyncio.run(m.main())
    assert exc.value.code == 2 and "empty name" in capsys.readouterr().err


def test_a_refused_address_is_named_without_any_sign_in_it_carries():
    text = m.refusal_for("https://admin:s3cret@crm.example.org")
    assert "crm.example.org" in text and "s3cret" not in text
    assert "Cleveland Business Mentors" in text and "Boston Business Mentors" in text


CLEVELAND = "https://crm.clevelandbusinessmentors.org"


def _run_main(monkeypatch, base, *argv):
    """main() up to the sign-in. "signed in" means every guard let it through."""
    class SignedIn(Exception):
        pass

    async def connect(_env):
        raise SignedIn

    for key in ("ESPO_ADMIN_BASE", "ADMIN_BASE", "ESPO_BASE_URL"):
        monkeypatch.delenv(key, raising=False)
    if base:
        monkeypatch.setenv("ESPO_ADMIN_BASE", base)
    monkeypatch.setattr(m, "connect", connect)
    monkeypatch.setattr("sys.argv", ["x", *argv])
    try:
        return asyncio.run(m.main())
    except SignedIn:
        return "signed in"
    except SystemExit as exc:
        return exc.code


@pytest.mark.parametrize("mode", [(), ("--apply",)], ids=["dry-run", "apply"])
def test_environment_credentials_need_the_crm_named(monkeypatch, capsys, mode):
    host = "crm.clevelandbusinessmentors.org"
    assert _run_main(monkeypatch, CLEVELAND, *mode) == 2
    assert "--crm HOST is required" in capsys.readouterr().err
    assert _run_main(monkeypatch, CLEVELAND, "--crm", "", *mode) == 2
    # A Boston sign-in left in the terminal, Cleveland named: both are allowed CRMs.
    assert _run_main(monkeypatch, "https://crm.bbmentors.org", "--crm", host, *mode) == 2
    assert "--crm does not name" in capsys.readouterr().err
    assert _run_main(monkeypatch, "", "--crm", host, *mode) == 2
    assert _run_main(monkeypatch, "https://crm.example.org", "--crm", "crm.example.org", *mode) == 2
    assert _run_main(monkeypatch, CLEVELAND, "--crm", host, *mode) == "signed in"


def test_a_credential_file_names_the_crm_and_crm_still_checks_it(monkeypatch, tmp_path):
    file = tmp_path / "bma.env"
    file.write_text("ESPO_ADMIN_BASE=https://crm.businessmentorsassociation.org\n")
    assert _run_main(monkeypatch, CLEVELAND, "--env-file", str(file)) == "signed in"
    assert _run_main(monkeypatch, CLEVELAND, "--env-file", str(file),
                     "--crm", "crm.clevelandbusinessmentors.org") == 2
