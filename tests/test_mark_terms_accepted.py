"""``mark_terms_accepted.py``: the training people's acceptance of the terms in
the clean copy, and the one sign-in left without it (topic 177, ruling TS7).

Against a fake CRM, never a live one:

* every training person ends with one and the same date, the three consents and
  the three ticks; the chosen sign-in ends with no date and no consent;
* a sign-in that is not a training person is named and never written, and
  neither is a training profile that a real sign-in also holds;
* the members an exercise shows as incomplete are left as they are;
* a dry run writes nothing, a second run finds nothing to do, and a run after
  the nightly whole-week shift finds nothing to do either, with no date ahead
  of the day;
* without the CRM field, or on a CRM that is not the Association's, it stops
  before any write.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
from datetime import date, datetime, timedelta

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSOCIATION = "https://crm.businessmentorsassociation.org"
TODAY = date(2027, 1, 2)
DATE = "cTermsAcceptedOn"


def _load(name: str):
    sys.path.insert(0, str(ROOT / "scripts" / "sandbox"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "sandbox" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


terms = _load("mark_terms_accepted")
TARGET = terms.targets.TARGETS[1]
TOM = "tom.gold@bma.test"


class FakeCrm:
    """EspoClient's own signatures. The administrators are real people's."""

    def __init__(self, *, built: bool = True) -> None:
        self.rows: dict[str, dict[str, dict]] = {"User": {}, "Contact": {}, "CMentorProfile": {}}
        self.writes: list[tuple[str, str, dict]] = []
        self.drops: set[str] = set()       # fields the CRM answers 200 for and never stores
        self.fields = {
            "User": {DATE: {"type": "date"}} if built else {},
            "Contact": {**({DATE: {"type": "date"}} if built else {}),
                        **{f: {"type": "bool"} for f in terms.CONSENTS}},
            "CMentorProfile": {f: {"type": "bool"} for f in terms.TICKS},
        }
        for local, first, last, _teams in terms.LOGINS:
            self.user(TARGET.login(local), f"{first} {last}")
        self.user("tester.admin@bma.test", "Tester Admin", type="admin")
        self.user("admin", "Admin", type="admin")
        self.user("real.person@example.org", "Real Person")
        self.user("the.key", "The Key", type="api")
        tess = self.user(terms.TEST_MEMBER, "Tess Tester")
        owners = {u["name"]: u["id"] for u in self.rows["User"].values()}
        for name in sorted(terms.SEEDED):
            self.member(name, owners.get(name), ticks=name not in terms.HELD_OUT,
                        address=None if name == "Nora Quinn" else f"{name.lower().replace(' ', '.')}@bma.test")
        self.member("Tess Tester", tess["id"], address=terms.TEST_MEMBER,
                    email="tess@example.com", consents=True)

    def add(self, entity: str, **values) -> dict:
        row = {"id": f"{entity}-{len(self.rows[entity])}", **values}
        self.rows[entity][row["id"]] = row
        return row

    def user(self, user_name: str, name: str, type: str = "regular") -> dict:
        return self.add("User", userName=user_name, name=name, type=type, isActive=True)

    def member(self, name: str, user_id=None, *, ticks: bool = True, consents: bool = False,
               address=None, email=None) -> dict:
        contact = self.add("Contact", name=name, emailAddress=email or "x@bma.test",
                           **{f: consents for f in terms.CONSENTS})
        return self.add("CMentorProfile", name=name, cbmEmail=address, contactRecordId=contact["id"],
                        assignedUserId=None, assignedUsersIds=[user_id] if user_id else [],
                        **{f: ticks for f in terms.TICKS})

    def named(self, entity: str, name: str) -> dict:
        key = "userName" if entity == "User" else "name"
        return next(r for r in self.rows[entity].values() if r[key] == name)

    def shift(self, days: int) -> None:
        """The nightly restore's date shift, on the one field that matters here."""
        for entity in ("User", "Contact"):
            for row in self.rows[entity].values():
                if row.get(DATE):
                    row[DATE] = (date.fromisoformat(row[DATE]) + timedelta(days=days)).isoformat()

    async def metadata(self, key):
        return self.fields[key.split(".")[1]]

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        assert max_size <= 200
        keep = {"id", *select.split(",")}
        rows = [{k: v for k, v in r.items() if k in keep} for r in self.rows[entity].values()]
        return {"list": rows[offset:offset + max_size]}

    async def get(self, entity, record_id, select=None):
        return dict(self.rows[entity][record_id])

    async def update(self, entity, record_id, payload):
        self.writes.append((entity, record_id, dict(payload)))
        self.rows[entity][record_id].update(
            {k: v for k, v in payload.items() if k not in self.drops})
        return {}


async def go(crm: FakeCrm, apply: bool = True, today: date = TODAY, leave_out: str = TOM) -> int:
    return await terms.run(crm, TARGET, leave_out=leave_out, apply=apply, today=today)


async def test_every_training_person_ends_accepted_on_one_date():
    crm = FakeCrm()
    assert await go(crm) == 0
    for user in crm.rows["User"].values():
        training = user["userName"] == terms.TEST_MEMBER or user["userName"].endswith("@bma.test")
        expected = "2027-01-01" if training and user["userName"] != TOM else None
        assert user.get(DATE) == expected, user["userName"]
    for profile in crm.rows["CMentorProfile"].values():
        contact = crm.rows["Contact"][profile["contactRecordId"]]
        if profile["name"] in terms.HELD_OUT or profile["name"] == "Tom Gold":
            assert not contact.get(DATE) and not any(contact[f] for f in terms.CONSENTS)
        else:
            assert contact[DATE] == "2027-01-01", profile["name"]
            assert all(contact[f] for f in terms.CONSENTS) and all(profile[f] for f in terms.TICKS)


def test_the_members_held_out_are_the_ones_the_exercises_show():
    assert terms.HELD_OUT == {"Claudia Reinhart", "Owen Pryce", "Yusuf Karim", "Nora Quinn"}
    with_logins = {f"{first} {last}" for _l, first, last, _t in terms.LOGINS}
    assert not terms.HELD_OUT & with_logins


def test_the_tester_accounts_are_the_ones_the_tester_scripts_name():
    from scripts.tester import credentials, set_member_password

    assert terms.TEST_MEMBER == set_member_password.TEST_MEMBER
    # The tester signs in as these six; the one left out must not be one of them.
    assert TOM not in credentials.TRAINING_SIGNINS[:6]


async def test_the_chosen_sign_in_is_emptied_and_keeps_its_ticks():
    crm = FakeCrm()
    crm.named("User", TOM)[DATE] = "2026-12-30"
    contact = crm.named("Contact", "Tom Gold")
    contact.update({DATE: "2026-12-30", **{f: True for f in terms.CONSENTS}})
    assert await go(crm) == 0
    assert crm.named("User", TOM)[DATE] is None and contact[DATE] is None
    assert not any(contact[f] for f in terms.CONSENTS)
    assert all(crm.named("CMentorProfile", "Tom Gold")[f] for f in terms.TICKS)
    # Its date is not taken for the others' date.
    assert crm.named("User", "joe.mentor@bma.test")[DATE] == "2027-01-01"


async def test_a_real_sign_in_is_named_and_never_written(capsys):
    crm = FakeCrm()
    crm.member("Real Person", crm.named("User", "real.person@example.org")["id"],
               address="real.person@example.org", consents=True)
    crm.user("someone.admin@bma.test", "Someone", type="admin")
    before = {u: dict(crm.named("User", u)) for u in
              ("admin", "real.person@example.org", "the.key", "someone.admin@bma.test")}
    assert await go(crm) == 0
    for name, row in before.items():
        assert crm.named("User", name) == row
    assert not crm.named("Contact", "Real Person").get(DATE)
    out = capsys.readouterr().out
    assert "admin (admin): NOT ACCEPTED" in out
    assert "someone.admin@bma.test (admin): NOT ACCEPTED" in out
    assert "real.person@example.org (regular): accepted: the three consents are ticked" in out
    assert "the.key (api): never signs in" in out
    assert "members who are not training people: Real Person" in out


async def test_a_real_sign_in_that_accepted_reads_accepted(capsys):
    crm = FakeCrm()
    crm.named("User", "admin")[DATE] = "2027-01-02"
    assert await go(crm, apply=False) == 0
    assert "admin (admin): accepted 2027-01-02" in capsys.readouterr().out


async def test_a_training_profile_a_real_sign_in_also_holds_stops_the_apply(capsys):
    crm = FakeCrm()
    crm.named("CMentorProfile", "Marta Delgado")["assignedUsersIds"] = [
        crm.named("User", "real.person@example.org")["id"]]
    assert await go(crm) == 1
    assert crm.writes == []
    assert "Marta Delgado: the profile is also assigned to real.person@example.org" in capsys.readouterr().out


async def test_a_contact_on_a_real_address_stops_the_apply():
    crm = FakeCrm()
    crm.named("Contact", "Matt Mentor")["emailAddress"] = "matt@example.org"
    assert await go(crm) == 1
    assert crm.writes == []


async def test_a_dry_run_writes_nothing_and_names_everyone(capsys):
    crm = FakeCrm()
    assert await go(crm, apply=False) == 0
    assert crm.writes == []
    out = capsys.readouterr().out
    for local, *_ in terms.LOGINS:
        name = TARGET.login(local)
        assert (f"would mark {name} " in out) == (name != TOM), name
    assert f"on purpose: {TOM}" in out


async def test_a_second_run_finds_nothing_to_do(capsys):
    crm = FakeCrm()
    assert await go(crm) == 0
    crm.writes.clear()
    capsys.readouterr()
    assert await go(crm, today=TODAY + timedelta(days=1)) == 0
    assert crm.writes == []
    assert "0 change(s)." in capsys.readouterr().out


async def test_twelve_weeks_of_the_nightly_shift():
    """Counted by the reset script's own function: the date is never ahead of
    the day, at most a week and a day behind it, and never work for a rerun."""
    reset = _load("reset_crm_sandbox")
    captured = "2027-01-02_020000"
    for night in range(0, 85):
        now = datetime(2027, 1, 2, 9) + timedelta(days=night)
        crm = FakeCrm()
        assert await go(crm) == 0
        crm.shift(7 * reset.weeks_since(captured, now))
        held = date.fromisoformat(crm.named("User", "joe.mentor@bma.test")[DATE])
        assert timedelta(days=1) <= now.date() - held <= timedelta(days=8)
        crm.writes.clear()
        assert await go(crm, today=now.date()) == 0
        assert crm.writes == []


async def test_a_person_added_later_gets_the_date_the_others_hold():
    crm = FakeCrm()
    assert await go(crm) == 0
    crm.user("new.trainee@bma.test", "New Trainee")
    assert await go(crm, today=TODAY + timedelta(days=5)) == 0
    assert crm.named("User", "new.trainee@bma.test")[DATE] == "2027-01-01"


async def test_another_choice_marks_the_first_and_empties_the_second():
    crm = FakeCrm()
    assert await go(crm) == 0
    assert await go(crm, leave_out="jim.beem@bma.test") == 0
    assert crm.named("User", TOM)[DATE] == "2027-01-01"
    assert crm.named("User", "jim.beem@bma.test")[DATE] is None
    assert not any(crm.named("Contact", "Jim Beem")[f] for f in terms.CONSENTS)


async def test_without_the_field_it_stops_and_says_so(capsys):
    crm = FakeCrm(built=False)
    assert await go(crm) == 2
    assert crm.writes == []
    out = capsys.readouterr().out
    assert f"User has no field {DATE}" in out and f"Contact has no field {DATE}" in out
    assert "STOPPED" in out


async def test_a_read_only_field_stops_it():
    crm = FakeCrm()
    crm.fields["User"][DATE]["readOnly"] = True
    assert await go(crm) == 2
    assert crm.writes == []


async def test_a_write_the_crm_drops_is_reported(capsys):
    crm = FakeCrm()
    crm.drops = {DATE}
    assert await go(crm) == 1
    assert "! not stored: joe.mentor@bma.test — User" in capsys.readouterr().out


async def _main(monkeypatch, base: str, *flags: str) -> int:
    monkeypatch.setattr(terms.targets, "load_env_file", lambda path: {
        "ESPO_ADMIN_BASE": base, "ESPO_ADMIN_USER": "u", "ESPO_ADMIN_PASS": "p"})

    async def no_sign_in(env):
        raise AssertionError("signed in to a refused CRM")

    monkeypatch.setattr(terms, "connect", no_sign_in)
    monkeypatch.setattr(sys, "argv", ["mark_terms_accepted.py", "--env-file", "x.env", *flags])
    return await terms.main()


@pytest.mark.parametrize("base", ["https://crm.clevelandbusinessmentors.org", "https://crm.bbmentors.org",
                                  "https://crm-test.clevelandbusinessmentors.org"])
async def test_every_other_crm_is_refused_before_any_sign_in(base, monkeypatch, capsys):
    assert await _main(monkeypatch, base, "--apply") == 2
    assert capsys.readouterr().out.startswith("REFUSING")


@pytest.mark.parametrize("name", ["tester.admin", "tess.tester", "admin", "nobody"])
async def test_only_a_listed_training_sign_in_can_be_left_out(name, monkeypatch, capsys):
    assert await _main(monkeypatch, ASSOCIATION, "--leave-out", name) == 2
    assert capsys.readouterr().out.startswith("REFUSING")
