"""Mentor login integrity, step 3 (prds/mentor-login-integrity-plan.md § 4.4):
the CBM email locks once a login exists, and is checked before then.

Permanent since topic 149 (ruling TP3, 12-21-26): ``CBM_EMAIL_LOCK`` is
removed, the lock holds on every system, and a stored override for the old
switch changes nothing."""

from __future__ import annotations

import pytest

from pathlib import Path

from core import config, login_guard, settings_areas, settings_registry
from core.config import get_settings
from core.settings_store import global_overrides, Override
from mentoradmin import service
from tests.test_mentoradmin import ProvisionClient


@pytest.fixture
def old_switch_off(monkeypatch):
    """A system where the removed switch is set off, as Cleveland's production
    and the chapters had it: the lock holds there now too."""
    monkeypatch.setenv("CBM_EMAIL_LOCK", "false")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Directory(ProvisionClient):
    """ProvisionClient plus the two lookups the check makes."""

    def __init__(self, *, logins=(), other_profiles=None, **kw):
        super().__init__(**kw)
        self.logins = {l: {"id": f"u-{l}", "userName": l} for l in logins}
        self.other_profiles = dict(other_profiles or {})   # address -> {id, name}

    async def find_one(self, entity, attribute, value, select="id"):
        if entity == "User":
            return self.logins.get(value)
        if entity == "CMentorProfile":
            return self.other_profiles.get(value)
        return await super().find_one(entity, attribute, value, select)

    async def get(self, entity, record_id, select=None):
        if entity == "User":
            return {"id": record_id, "userName": "jane.doe@cbmentors.org"}
        return await super().get(entity, record_id, select)


def _no_login(**kw):
    return Directory(profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Approved",
                              "assignedUserId": None, "cbmEmail": "", "contactRecordId": "c1"}, **kw)


def _cbm_writes(c):
    return [u[2]["cbmEmail"] for u in c.updates if "cbmEmail" in u[2]]


async def test_an_address_off_the_domain_is_refused_with_no_switch(old_switch_off):
    c = _no_login()
    with pytest.raises(service.MentorAdminError, match="must be an address on @cbmentors.org"):
        await service.update_mentor(c, "m1", {"cbmEmail": "Anything@Example.com"})
    assert c.updates == []


async def test_with_a_login_the_field_cannot_change(old_switch_off):
    c = Directory(profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Active",
                           "assignedUserId": "u1", "cbmEmail": "jane.doe@cbmentors.org",
                           "contactRecordId": "c1"})
    with pytest.raises(service.MentorAdminError, match="has a login"):
        await service.update_mentor(c, "m1", {"cbmEmail": "Doug.Bower@cbmentors.org"})
    assert c.updates == []                                   # nothing written


async def test_before_a_login_a_good_address_is_saved_in_lower_case():
    c = _no_login()
    await service.update_mentor(c, "m1", {"cbmEmail": " Jane.Doe@CBMentors.org "})
    assert _cbm_writes(c) == ["jane.doe@cbmentors.org"]


@pytest.mark.parametrize("address, kwargs, words", [
    ("jane.doe@gmail.com", {}, "must be an address on @cbmentors.org"),
    ("doug.bower@cbmentors.org", {"logins": ["doug.bower@cbmentors.org"]}, "already a login"),
    ("sam.lee@cbmentors.org", {"other_profiles": {"sam.lee@cbmentors.org": {"id": "m9", "name": "Sam Lee"}}},
     "another mentor profile (Sam Lee)"),
])
async def test_before_a_login_a_bad_address_is_refused(address, kwargs, words):
    c = _no_login(**kwargs)
    with pytest.raises(service.MentorAdminError, match=words.replace("(", r"\(").replace(")", r"\)")):
        await service.update_mentor(c, "m1", {"cbmEmail": address})
    assert c.updates == []


async def test_the_profiles_own_address_is_not_a_conflict():
    c = _no_login(other_profiles={"jane.doe@cbmentors.org": {"id": "m1", "name": "Jane Doe"}})
    await service.update_mentor(c, "m1", {"cbmEmail": "jane.doe@cbmentors.org"})
    assert _cbm_writes(c) == ["jane.doe@cbmentors.org"]


async def test_a_lookup_that_fails_stores_nothing():
    class Down(Directory):
        async def find_one(self, entity, attribute, value, select="id"):
            raise RuntimeError("CRM down")
    c = Down(profile={"id": "m1", "name": "J", "assignedUserId": None, "cbmEmail": "",
                      "contactRecordId": "c1"})
    with pytest.raises(service.MentorAdminError, match="nothing was saved"):
        await service.update_mentor(c, "m1", {"cbmEmail": "jane.doe@cbmentors.org"})
    assert c.updates == []


async def test_lock_state_for_the_page(monkeypatch):
    with_login = Directory(profile={"id": "m1", "assignedUserId": "u1"})
    monkeypatch.setattr(login_guard, "reader", lambda: with_login)
    assert await service.cbm_email_lock(with_login, "m1") == {
        "locked": True, "login": "jane.doe@cbmentors.org"}
    assert await service.cbm_email_lock(_no_login(), "m1") == {"locked": False}


async def test_lock_state_is_always_given(old_switch_off):
    assert await service.cbm_email_lock(_no_login(), "m1") == {"locked": False}


def test_the_page_locks_the_field_and_says_why():
    js = open("mentoradmin/frontend/app.js").read()
    assert "current.cbmEmailLock" in js and "input.readOnly = true" in js
    assert "An administrator changes the login, the Google mailbox and this field together." in js


def test_the_switch_is_gone():
    assert not hasattr(config.Settings(_env_file=None), "cbm_email_lock")
    assert "cbm_email_lock" not in {s.key for s in settings_registry.SETTINGS}
    assert "cbm_email_lock" not in Path(settings_areas.__file__).read_text()
    fixture = Path("tests/fixtures/setup_payload_before_integrations.json").read_text()
    assert "cbm_email_lock" not in fixture and "Lock the mentor CBM email" not in fixture
    assert not hasattr(service, "cbm_email_lock_on")


def test_a_stored_override_for_the_old_switch_is_ignored(monkeypatch):
    """A row left in ``app_setting`` from before TP3: applied like any other
    override, it is an unknown key to ``Settings`` (``extra="ignore"``), so
    the live configuration is unchanged and nothing raises."""
    get_settings.cache_clear()
    before = get_settings().model_dump()
    row = Override(key="cbm_email_lock", value="false")
    config.apply_overrides(global_overrides({"cbm_email_lock": row}))
    try:
        assert get_settings().model_dump() == before
        assert not hasattr(get_settings(), "cbm_email_lock")
    finally:
        config.apply_overrides({})
        get_settings.cache_clear()


async def test_a_stored_override_does_not_unlock(monkeypatch):
    config.apply_overrides({"cbm_email_lock": "false"})
    try:
        c = Directory(profile={"id": "m1", "name": "Jane Doe", "mentorStatus": "Active",
                               "assignedUserId": "u1", "cbmEmail": "jane.doe@cbmentors.org",
                               "contactRecordId": "c1"})
        with pytest.raises(service.MentorAdminError, match="has a login"):
            await service.update_mentor(c, "m1", {"cbmEmail": "doug.bower@cbmentors.org"})
        assert c.updates == []
    finally:
        config.apply_overrides({})
