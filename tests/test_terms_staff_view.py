"""Who has accepted the terms, for staff (#177, task 4, ruling TS6): the filter
and the date in Mentor Administration and User Administration, by the page's
own rule in ``core/terms.py``."""

from __future__ import annotations

from pathlib import Path

import pytest

from core import terms
from core.config import get_settings
from core.espo import EspoError
from mentoradmin import router as mentoradmin
from mentoradmin import views
from tests.test_terms_at_sign_in import CASES, Crm, F, _on_joes_profile
from users import router as users
from users import service as users_service

ROOT = Path(__file__).resolve().parent.parent
OTTO = {"userId": "u-9", "userName": "otto", "name": "Otto", "isAdmin": True, "token": "t", "teams": []}
Y, N = terms.Standing(True, "2026-12-20"), terms.Standing(False)


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("TERMS_CHANGED_ON", "")
    get_settings.cache_clear()
    live = get_settings()
    monkeypatch.setattr(terms, "active", lambda settings, user=None: live.terms_at_sign_in)
    live.terms_at_sign_in = True
    terms._ask_again.clear()
    yield live
    get_settings.cache_clear()


def _case(user, contact):
    crm = Crm(user=user.get(F), contact=contact, profile=contact is not None)
    crm.rows["User"]["u-1"]["type"] = "regular"
    return crm


@pytest.mark.parametrize("user, contact, changed, accepted, on, again", CASES)
async def test_staff_see_what_the_page_decides(settings, monkeypatch, user, contact, changed, accepted, on, again):
    crm = _case(user, contact)

    async def factory():
        return crm
    monkeypatch.setattr(terms, "_admin", lambda settings: factory)
    settings.terms_changed_on = changed
    page = await terms._ask(settings, "u-1")
    people = await terms.everyone(settings)
    one = await terms.of_user(settings, crm, "u-1")
    assert page.accepted == people.users["u-1"].accepted == accepted
    assert people.users["u-1"] == one == terms.Standing(accepted, on, again)
    if crm.rows["CMentorProfile"]:
        assert people.profiles["p-1"] == one
        assert await terms.of_profile(settings, crm.rows["CMentorProfile"]["p-1"]) == one


async def test_a_member_with_no_sign_in_stands_by_their_contact_and_a_machine_by_nothing(settings, monkeypatch):
    crm = _case({}, {F: "2026-12-20"})
    crm.rows["CMentorProfile"]["p-1"]["assignedUsersIds"] = []
    crm.rows["User"]["u-api"] = {"id": "u-api", "type": "api"}

    async def factory():
        return crm
    monkeypatch.setattr(terms, "_admin", lambda settings: factory)
    people = await terms.everyone(settings)
    assert people.profiles["p-1"].on == "2026-12-20" and not people.users["u-1"].accepted
    assert set(people.users) == {"u-1"}
    assert (await terms.of_profile(settings, crm.rows["CMentorProfile"]["p-1"])).accepted


async def test_staff_on_somebody_else_s_profile_are_not_mistaken_for_them(settings, monkeypatch):
    crm = _on_joes_profile({F: "2026-12-20"})
    for row in crm.rows["User"].values():
        row["type"] = "regular"

    async def factory():
        return crm
    monkeypatch.setattr(terms, "_admin", lambda settings: factory)
    people = await terms.everyone(settings)
    assert people.users["u-joe"].accepted and not people.users["u-1"].accepted and people.profiles["p-1"].accepted
    assert (await terms.of_profile(settings, crm.rows["CMentorProfile"]["p-1"])).accepted
    assert not (await terms.of_user(settings, crm, "u-1")).accepted


def test_the_words():
    def text(found):
        return terms.words(found)["parts"]
    assert text(Y) == [{"date": "2026-12-20"}] and text(terms.Standing(True)) == ["Yes, on no recorded day"]
    assert text(N) == ["No"] and text(None) == ["Could not be read"]
    assert text(terms.Standing(False, "2026-03-15", True)) == [
        "Not since the terms changed", ". Last accepted ", {"date": "2026-03-15"}]


# --- Mentor Administration ------------------------------------------------------------------

@pytest.fixture
def roster(monkeypatch, settings):
    async def listed(client):
        return {"mentors": [{"id": "p-1"}, {"id": "p-2"}]}

    async def everyone(settings, client=None):
        return terms.Everyone(profiles={"p-1": Y, "p-2": N})
    monkeypatch.setattr(mentoradmin, "_require_user", lambda request: OTTO)
    monkeypatch.setattr(mentoradmin.assign_service, "list_all_mentors", listed)
    monkeypatch.setattr(terms, "everyone", everyone)
    return settings


async def test_the_roster_says_who_has_accepted(roster):
    got = await mentoradmin.mentors(None)
    assert got["termsAvailable"] and [m["termsAccepted"] for m in got["mentors"]] == ["Yes", "No"]


async def test_the_roster_opens_when_that_cannot_be_read(roster, monkeypatch):
    async def fails(settings, client=None):
        raise EspoError("HTTP 503")
    monkeypatch.setattr(terms, "everyone", fails)
    got = await mentoradmin.mentors(None)
    assert got["termsAvailable"] is False and len(got["mentors"]) == 2


async def test_off_neither_screen_changes(roster):
    roster.terms_at_sign_in = False
    assert await mentoradmin.mentors(None) == {"mentors": [{"id": "p-1"}, {"id": "p-2"}]}
    rec: dict = {}
    await mentoradmin._add_terms(OTTO, rec)
    assert rec == {}
    assert "terms" not in users_service.list_filters()


def test_the_view_screen_shows_the_day_after_the_agreements():
    fields = {"ethicsAgreementAccepted": {"type": "bool"}, "trainingCompleted": {"type": "bool"}}
    rec = {"ethicsAgreementAccepted": True, "trainingCompleted": True}

    def names(rec):
        return [i["name"] for g in views.build_view(rec, fields, "p-1")["groups"] for i in g["items"]]
    assert "termsAcceptedOn" not in names(rec)
    shown = names({**rec, "terms": terms.words(Y)})
    assert shown.index("termsAcceptedOn") == shown.index("ethicsAgreementAccepted") + 1


# --- User Administration ----------------------------------------------------------------------

class Accounts:
    """450 accounts; the CRM refuses a page over 200."""

    def __init__(self):
        self.rows = [{"id": f"u-{i}", "name": f"{i:03}", "type": "regular", "isActive": True} for i in range(450)]

    async def list(self, entity, *, max_size=50, offset=0, **kw):
        assert max_size <= 200
        return {"list": self.rows[offset:offset + max_size], "total": len(self.rows)}


async def test_the_filter_covers_the_whole_list_and_counts_it(settings, monkeypatch):
    async def everyone(settings, client=None):
        return terms.Everyone(users={f"u-{i}": (N if i % 3 else Y) for i in range(440)})    # ten are not people
    monkeypatch.setattr(terms, "everyone", everyone)
    monkeypatch.setattr(users, "_require_admin", lambda request: OTTO)
    monkeypatch.setattr(users, "client_for", lambda settings, user: Accounts())

    async def ask(**kw):
        return await users.users(None, **{"q": "", "filter": "", "page": 1, "sort": "", "status": "", "type": [],
                                          "offset": 0, "limit": 100, "accepted": "", **kw})
    yes, no, last = await ask(accepted="yes"), await ask(accepted="no"), await ask(accepted="no", offset=200)
    assert (yes["total"], no["total"], yes["allTotal"]) == (147, 293, 450)
    assert len(no["rows"]) == 100 and no["hasMore"] and len(last["rows"]) == 93 and not last["hasMore"]
    assert (await ask())["total"] == 450
    settings.terms_at_sign_in = False
    assert (await ask(accepted="no"))["total"] == 450


async def test_an_unreadable_answer_is_said_never_shown_as_nobody(settings, monkeypatch):
    from fastapi import HTTPException

    async def fails(settings, client=None):
        raise terms.CannotSay("no field")
    monkeypatch.setattr(terms, "everyone", fails)
    monkeypatch.setattr(users, "_require_admin", lambda request: OTTO)
    monkeypatch.setattr(users, "client_for", lambda settings, user: Accounts())
    with pytest.raises(HTTPException) as said:
        await users.users(None, q="", filter="", page=1, sort="", status="", type=[], offset=0, limit=50, accepted="no")
    assert said.value.status_code == 502 and "could not be read" in said.value.detail


async def test_an_account_shows_the_day_and_an_api_account_does_not(settings, monkeypatch):
    async def detail(client, user_id):
        return {"type": user_id, "sections": [{"key": "security", "fields": [{"label": "Two-factor authentication"}]}]}

    async def of_user(settings, client, user_id):
        return Y
    monkeypatch.setattr(users.service, "user_detail", detail)
    monkeypatch.setattr(terms, "of_user", of_user)

    async def labels(kind):
        return [f["label"] for f in (await users._detail(OTTO, None, kind))["sections"][0]["fields"]]
    assert "Terms accepted on" in await labels("admin") and "Terms accepted on" in await labels("regular")
    assert "Terms accepted on" not in await labels("api")
    settings.terms_at_sign_in = False
    assert "Terms accepted on" not in await labels("admin")


@pytest.mark.parametrize("script", ["mentoradmin/frontend/app.js", "users/frontend/app.js"])
def test_both_filters_are_declared_as_a_yes_or_no_question(script):
    text = (ROOT / script).read_text(encoding="utf-8")
    declared = text[text.index('key: "terms"'):][:300]
    assert 'label: "Terms accepted", kind: "one", why: "yes-no"' in declared and "when:" in declared

