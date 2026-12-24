"""An event report and a success story each have a form of their own (topic
172 item 3; Doug chose option B, 12-24-26).

Each question is asked only when the CRM has its field, no answer is lost when
it does not, every story waits on the review list until it is marked Seen, and
only "Yes" reads as an agreement to share.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import pathlib
import sys
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from ambassador import config as cfg
from ambassador import forms, platforms, service
from ambassador.router import ReportIn, _validate
from tests.ambassador_fakes import FORM_DEFS, FakeCrm, MemoryReportStore, settings
from tests.test_ambassador_platforms import NOW, _client, _deliver, _payload, _report, sent  # noqa: F401

ROOT = pathlib.Path(__file__).resolve().parent.parent
FULL = platforms.Detected([], True, *forms.of_fields(FORM_DEFS))
BASE = {"submissionToken": "x" * 16, "activityDate": "2026-12-01", "followUp": False}
EVENT = {"eventName": "Spring Fair", "eventHost": "The chamber", "peopleReached": 40}
STORY = {"storyText": "They opened a second shop.", "storyConsent": "No"}


@pytest.fixture(autouse=True)
def _fresh():
    service._available.update(ok=None, at=0.0)
    yield
    service._available.update(ok=None, at=0.0)


def _crm(**kw) -> FakeCrm:
    return FakeCrm(zip_field=True, form_fields=dict(FORM_DEFS), **kw)


def _ok(activity, found=FULL, **kw):
    return _validate(ReportIn(**{**BASE, "activityType": activity, **kw}), settings(), found)


def _refused(activity, found=FULL, **kw):
    with pytest.raises(HTTPException) as e:
        _ok(activity, found, **kw)
    assert e.value.status_code == 400
    return e.value.detail


# --- found in the CRM, field by field -----------------------------------------------------

def test_a_field_absent_of_another_type_or_read_only_is_not_offered():
    answers, consent = forms.of_fields(FORM_DEFS)
    assert set(answers) == set(cfg.FORM_FIELDS) and consent == ("Yes", "No", "Not asked")
    assert forms.of_fields({}) == ({}, ())
    odd = {**FORM_DEFS, "eventName": {"type": "text"}, "eventHost": {"type": "varchar", "readOnly": True},
           "storyConsent": {"type": "enum", "options": [""]}}
    assert set(forms.of_fields(odd)[0]) == {"peopleReached", "storyText"}


def test_a_smaller_limit_in_the_crm_wins_and_the_plans_limits_are_ours():
    small = {**FORM_DEFS, "eventName": {"type": "varchar", "maxLength": 100}}
    assert forms.of_fields(small)[0]["eventName"] == 100
    for name, limit in cfg.FORM_LIMITS.items():
        assert FORM_DEFS[name]["max" if name == "peopleReached" else "maxLength"] == limit, name


def test_the_session_offers_each_question_only_with_its_field(monkeypatch):
    c, _ = _client(monkeypatch, _crm())
    body = c.get("/ambassador/api/session").json()
    assert body["forms"]["event"]["fields"] == ["eventName", "eventHost", "peopleReached"]
    assert body["forms"]["story"]["consent"] == ["Yes", "No", "Not asked"]
    assert body["forms"]["event"]["noteHelp"] == body["forms"]["story"]["noteHelp"] == ""
    person = {a["value"]: a["person"] for a in body["activities"]}
    assert person[cfg.REPRESENTED]["ask"] == "Did you meet someone we should record?"
    assert person[cfg.SUCCESS_STORY]["ask"] == "" and person[cfg.SUCCESS_STORY]["kinds"] is False
    for other in (cfg.LIKED, cfg.REFERRED, cfg.INVITED, cfg.INTRODUCTION):
        assert person[other]["ask"] == "" and person[other]["kinds"] is True
    assert person[cfg.REFERRED]["legend"] == "Who did you refer?"
    assert person[cfg.INVITED]["legend"] == "Who did you talk to? (optional)"


def test_a_crm_without_the_fields_folds_the_person_away_and_asks_in_the_note(monkeypatch):
    c, _ = _client(monkeypatch, FakeCrm())
    body = c.get("/ambassador/api/session").json()
    for k in ("event", "story"):
        assert body["forms"][k]["fields"] == []
        assert body["forms"][k]["noteHelp"] and body["forms"][k]["noteMissing"]
    asks = {a["value"]: a["person"]["ask"] for a in body["activities"] if a["person"]["ask"]}
    assert set(asks) == {cfg.REPRESENTED, cfg.SUCCESS_STORY}


# --- the server's checks ---------------------------------------------------------------------

def test_the_event_name_and_the_story_are_required_once_asked():
    assert _refused(cfg.REPRESENTED, eventName=" ") == cfg.EVENT_MISSING
    assert _refused(cfg.SUCCESS_STORY, storyText="") == cfg.STORY_MISSING
    assert _refused(cfg.SUCCESS_STORY, storyText="s", storyConsent="") == cfg.CONSENT_MISSING
    assert _ok(cfg.SUCCESS_STORY, storyText="s", storyConsent="Not asked")["storyConsent"] == "Not asked"
    # A CRM without the sharing field never asks for it.
    dark = platforms.Detected([], True, {"storyText": 4000}, ())
    assert "storyConsent" not in _ok(cfg.SUCCESS_STORY, dark, storyText="s", storyConsent="")
    assert forms.offer(dark)["story"]["required"] == ["storyText"]
    # A page opened before the CRM had the field did not ask.
    assert "eventName" not in _ok(cfg.REPRESENTED)
    got = _ok(cfg.REPRESENTED, **EVENT)
    assert {k: got[k] for k in EVENT} == EVENT and got["contact"] == {}


def test_a_wrong_or_too_long_answer_is_refused_never_cut():
    for bad in ("about forty", "40.5", "-3", "½"):
        assert _refused(cfg.REPRESENTED, eventName="F", peopleReached=bad) == cfg.PEOPLE_INVALID
    assert _ok(cfg.REPRESENTED, eventName="F", peopleReached=" 1,200 ")["peopleReached"] == 1200
    assert _ok(cfg.REPRESENTED, eventName="F", peopleReached=0)["peopleReached"] == 0
    assert "100,000" in _refused(cfg.REPRESENTED, eventName="F", peopleReached="100001")
    assert "255 characters" in _refused(cfg.REPRESENTED, eventName="x" * 256)
    assert "4,000 characters" in _refused(cfg.SUCCESS_STORY, storyText="x" * 4001)
    assert _refused(cfg.SUCCESS_STORY, storyText="s", storyConsent="Maybe") == cfg.CONSENT_INVALID


def test_answers_belong_to_their_own_activity():
    got = _ok(cfg.INTRODUCTION, **EVENT, **STORY)
    assert not set(got) & set(cfg.FORM_FIELDS)


def test_a_story_may_name_a_business_alone_and_never_says_who_they_are_to_us():
    got = _ok(cfg.SUCCESS_STORY, **STORY, contact={"organization": "Harbor Bakery"})
    assert got["contact"]["organization"] == "Harbor Bakery" and got["personKind"] == ""
    assert _ok(cfg.SUCCESS_STORY, **STORY, contact={"firstName": "Ana"})["contact"]["firstName"] == "Ana"
    # Every other choice still asks.
    assert "This person is" in _refused(cfg.REPRESENTED, eventName="F", contact={"firstName": "Ana"})


# --- the delivery: no answer is dropped -----------------------------------------------------

@pytest.mark.asyncio
async def test_the_answers_are_stored_in_their_fields(sent):  # noqa: F811
    crm = _crm()
    await _deliver(crm, _report(_payload(activityType=cfg.REPRESENTED, **{**EVENT, "peopleReached": 0})))
    row = crm.rows(cfg.ACTIVITY)[0]
    assert (row["eventName"], row["eventHost"], row["peopleReached"]) == ("Spring Fair", "The chamber", 0)
    assert "note" not in row and "storyText" not in row


@pytest.mark.asyncio
async def test_what_the_crm_cannot_keep_goes_into_the_note(sent):  # noqa: F811
    crm = FakeCrm()
    await _deliver(crm, _report(_payload(activityType=cfg.REPRESENTED, note="Nice people.", **EVENT)))
    row = crm.rows(cfg.ACTIVITY)[0]
    assert not set(row) & set(cfg.FORM_FIELDS)
    assert row["note"] == ("Event name: Spring Fair\nWho held it: The chamber\n"
                           "About how many people did you speak to? 40\nNice people.")
    # A choice the CRM no longer has, and a text over a limit made smaller.
    crm = FakeCrm(form_fields={**FORM_DEFS, "storyText": {"type": "text", "maxLength": 5},
                               "storyConsent": {"type": "enum", "options": ["Yes"]}})
    await _deliver(crm, _report(_payload(activityType=cfg.SUCCESS_STORY, **STORY)))
    row = crm.rows(cfg.ACTIVITY)[0]
    assert STORY["storyText"] in row["note"] and row["note"].endswith("may share it? No")
    assert "storyConsent" not in row and "storyText" not in row


@pytest.mark.asyncio
async def test_a_follow_up_email_and_a_session_carry_the_answers(sent, monkeypatch):  # noqa: F811
    bodies = []

    async def keep(s, to, subject, body):
        bodies.append(body)
    monkeypatch.setattr("ambassador.notify.send_shared", keep)
    crm = _crm()
    crm.add(cfg.CONTACT, id="c1", name="Ana Ruiz", emailAddress="ana@x.example")
    crm.add(cfg.PARTNER, id="p1", name="Ruiz", primaryPartnercontactId="c1")
    await _deliver(crm, _report(_payload(activityType=cfg.REPRESENTED, followUp=True, note="Call them.",
                                         personKind=cfg.EXISTING_ORG, contact={"email": "ana@x.example"},
                                         **EVENT)))
    assert "Spring Fair" in bodies[-1] and "Call them." in bodies[-1]
    [session] = crm.rows(cfg.SESSION)
    assert "Spring Fair" in session["sessionNotes"]
    assert session["sessionType"] == "Ambassador Contact"      # never mentoring


# --- the review list --------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_every_story_waits_until_it_is_marked_seen(sent):  # noqa: F811
    crm = _crm()
    await _deliver(crm, _report(_payload(activityType=cfg.SUCCESS_STORY, **STORY)))
    # An unknown "someone else" is marked Seen by the delivery, a story never.
    await _deliver(crm, _report(_payload(activityType=cfg.SUCCESS_STORY, personKind=cfg.SOMEONE_ELSE,
                                         contact={"firstName": "Lu"}, **STORY), id="r2"))
    await _deliver(crm, _report(_payload(activityType=cfg.REPRESENTED, **EVENT), id="r3"))
    rows = await service.review_rows(crm)
    assert [r["kinds"] for r in rows] in ([["story"], ["story", "contact"]], [["story", "contact"], ["story"]])
    assert (await service.oldest_story(crm))["total"] == 2
    first = rows[0]["id"]
    # Placing or dismissing the person does not take the story away.
    for outcome in (cfg.R_LINKED, cfg.R_CREATED, cfg.R_DISMISSED):
        await service.set_review(crm, first, outcome, "x", "Rae")
        [row] = [r for r in await service.review_rows(crm) if r["id"] == first]
        assert row["kinds"] == ["story"], outcome
    await service.set_review(crm, first, cfg.R_SEEN, "", "Rae")
    assert first not in [r["id"] for r in await service.review_rows(crm)]
    assert (await service.oldest_story(crm))["total"] == 1


def test_marking_a_story_seen_is_logged_as_a_story(monkeypatch):
    crm = _crm()
    a = crm.add(cfg.ACTIVITY, activityType=cfg.SUCCESS_STORY, mentorProfileId="mp-amb")
    c, logged = _client(monkeypatch, crm)
    monkeypatch.setattr("ambassador.router.current_user", lambda r: {
        "userId": "u2", "userName": "rae", "name": "Rae", "token": "t", "teams": ["Marketing Admin Team"]})
    assert c.post(f"/ambassador/api/review/{a['id']}/seen").status_code == 200
    assert crm.data[cfg.ACTIVITY][a["id"]]["reviewOutcome"] == "Seen"
    assert "success story" in logged[-1]["summary"] and logged[-1]["after"]["reviewOutcome"] == "Seen"


@pytest.mark.parametrize("value, allowed", [("Yes", True), ("No", False), ("Not asked", False),
                                            ("", False), (None, False), ("yes please", False)])
def test_only_yes_is_an_agreement(value, allowed):
    share = service.review_view({"activityType": cfg.SUCCESS_STORY, "storyConsent": value})["share"]
    assert share["allowed"] is allowed
    assert share["words"].startswith("Do not share") is not allowed
    assert share["sentence"].startswith("Do not share") is not allowed
    assert service.review_view({"activityType": cfg.REPRESENTED})["share"] is None


@pytest.mark.asyncio
async def test_the_home_page_counts_the_stories_in_a_row_of_their_own(monkeypatch):
    from portal import router as portal

    crm = _crm()
    crm.add(cfg.ACTIVITY, id="s1", activityType=cfg.SUCCESS_STORY, createdAt="2026-12-01")
    crm.add(cfg.ACTIVITY, id="s2", activityType=cfg.SUCCESS_STORY, createdAt="2026-12-02", reviewOutcome="Linked")
    crm.add(cfg.ACTIVITY, id="s3", activityType=cfg.SUCCESS_STORY, reviewOutcome="Seen")
    crm.add(cfg.ACTIVITY, id="e1", activityType=cfg.REPRESENTED)
    monkeypatch.setattr(service, "key_client", lambda s: crm)
    user = {"userName": "rae", "teams": ["Marketing Admin Team"]}
    [row] = await portal._ambassador_items(settings(), user)
    assert (row["label"], row["count"], row["url"]) == (
        "Success stories to read", 2, "/ambassador/review/?activity=s1")
    s = SimpleNamespace(**{**vars(settings()), "integrity_digest": False, "feedback_surveys": False,
                           "assign_allowed_teams_list": [], "assign_allowed_roles_list": [],
                           "mentor_admin_allowed_teams_list": ["x"], "session_partner_allowed_teams_list": ["x"],
                           "session_sponsor_allowed_teams_list": ["x"], "ops_allowed_teams_list": ["x"]})
    assert await portal._queue_ids(None, user, s, "ambassador-stories") == {"s1", "s2"}
    crm.add(cfg.ACTIVITY, id="f1", activityType=cfg.LIKED, followUpRequested=True)
    assert [r["label"] for r in await portal._ambassador_items(settings(), user)] == [
        "Ambassador follow-up", "Success stories to read"]


# --- a member's correction --------------------------------------------------------------------

def _saved(crm, **kw):
    return crm.add(cfg.ACTIVITY, activityDate="2026-12-10", receivedAt=NOW, **kw)


@pytest.mark.asyncio
async def test_a_correction_changes_clears_and_requires_the_answers():
    crm = _crm()
    a = _saved(crm, activityType=cfg.REPRESENTED, **EVENT)
    before, after = await service.correct(crm, a["id"], {**EVENT, "eventName": "Fall Fair",
                                                         "peopleReached": ""}, 14, found=FULL)
    assert before == {"eventName": "Spring Fair", "peopleReached": 40}
    assert after == {"eventName": "Fall Fair", "peopleReached": None}
    with pytest.raises(service.CorrectionRefused, match="event's name"):
        await service.correct(crm, a["id"], {"eventName": " "}, 14, found=FULL)
    with pytest.raises(service.CorrectionRefused) as e:
        await service.correct(crm, a["id"], {"activityType": cfg.SUCCESS_STORY}, 14, found=FULL)
    assert str(e.value) == cfg.STORY_MISSING
    with pytest.raises(service.CorrectionRefused) as e:
        await service.correct(crm, a["id"], {"activityType": cfg.SUCCESS_STORY, "storyText": "s"}, 14, found=FULL)
    assert str(e.value) == cfg.CONSENT_MISSING
    b = _saved(crm, activityType=cfg.SUCCESS_STORY, **STORY)
    with pytest.raises(service.CorrectionRefused) as e:
        await service.correct(crm, b["id"], {"storyConsent": ""}, 14, found=FULL)
    assert str(e.value) == cfg.CONSENT_MISSING
    _b, after = await service.correct(crm, a["id"], {"activityType": cfg.SUCCESS_STORY, **STORY}, 14, found=FULL)
    assert after == {"activityType": cfg.SUCCESS_STORY, "eventName": None, "eventHost": None, **STORY}


@pytest.mark.asyncio
async def test_a_report_from_before_the_fields_is_corrected_without_them():
    crm = _crm()
    a = _saved(crm, activityType=cfg.SUCCESS_STORY, note="old")
    _b, after = await service.correct(crm, a["id"], {"note": "new", "storyText": "", "storyConsent": ""},
                                      14, found=FULL)
    assert after == {"note": "new"}
    # Its story can be told without the answer it never had.
    _b, after = await service.correct(crm, a["id"], {"storyText": "s", "storyConsent": ""}, 14, found=FULL)
    assert after == {"storyText": "s"}
    dark = FakeCrm()
    b = _saved(dark, activityType=cfg.REPRESENTED)
    with pytest.raises(service.CorrectionRefused, match="Write it in the note"):
        await service.correct(dark, b["id"], {"eventName": "Fair"}, 14)


@pytest.mark.asyncio
async def test_an_answer_the_crm_drops_is_said_and_one_it_tidies_is_not():
    crm = _crm()
    a = _saved(crm, activityType=cfg.SUCCESS_STORY, **STORY)
    crm.strip = {"storyConsent"}
    with pytest.raises(service.PlatformsDropped, match="sharing the story"):
        await service.correct(crm, a["id"], {"storyConsent": "Yes"}, 14, found=FULL)
    crm.strip = set()
    plain = crm.get

    async def tidied(entity, rid, select=None):
        row = await plain(entity, rid, select)
        return {**row, "storyText": (row.get("storyText") or "").replace("\n", "\r\n") + "\n"}
    crm.get = tidied
    _b, after = await service.correct(crm, a["id"], {"storyText": "One.\nTwo."}, 14, found=FULL)
    assert after == {"storyText": "One.\nTwo."}


def test_a_story_corrected_after_it_was_seen_comes_back_and_history_has_both_values(monkeypatch):
    crm = _crm()
    a = _saved(crm, activityType=cfg.SUCCESS_STORY, reviewOutcome="Seen", storyText="s", storyConsent="Yes")
    c, logged = _client(monkeypatch, crm)
    url = f"/ambassador/api/mine/{a['id']}"
    assert c.put(url, json={"note": "n"}).status_code == 200
    assert crm.data[cfg.ACTIVITY][a["id"]]["reviewOutcome"] == "Seen"
    r = c.put(url, json={"storyConsent": "No"})
    assert r.json() == {"changed": ["storyConsent"]}           # the member is told nothing of the review
    assert crm.data[cfg.ACTIVITY][a["id"]]["reviewOutcome"] is None
    assert logged[-1]["before"] == {"storyConsent": "Yes", "reviewOutcome": "Seen"}
    assert logged[-1]["after"] == {"storyConsent": "No", "reviewOutcome": None}


def test_a_report_is_saved_and_listed_with_its_answers(monkeypatch, sent):  # noqa: F811
    crm = _crm()
    c, _ = _client(monkeypatch, crm, MemoryReportStore())
    r = c.post("/ambassador/api/reports", json={**BASE, "activityType": cfg.SUCCESS_STORY, **STORY,
                                                "contact": {"organization": "Harbor Bakery"}})
    assert r.status_code == 200 and r.json()["recorded"] is True
    [mine] = c.get("/ambassador/api/mine").json()["rows"]
    assert mine["storyText"] == STORY["storyText"] and mine["contact"] == "Harbor Bakery"
    assert "share" not in mine and "matchStatus" not in mine


# --- the figures --------------------------------------------------------------------------------

def test_the_people_are_added_up_over_events_alone():
    from analytics.ambassador import people_reached

    assert people_reached([{"activityType": cfg.REPRESENTED, "peopleReached": 40},
                           {"activityType": cfg.REPRESENTED, "peopleReached": None},
                           {"activityType": cfg.REPRESENTED, "peopleReached": 5},
                           {"activityType": cfg.INVITED, "peopleReached": 9}]) == 45


# --- the CRM change --------------------------------------------------------------------------------

def _load(rel, name):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _plan():
    return json.loads((ROOT / "crm-plans/ambassador-forms.json").read_text())


def test_the_plan_is_five_fields_the_application_and_the_member_can_write():
    plan = _plan()
    assert set(plan) == {"name", "description", "fields"}
    assert {f["name"]: f["type"] for f in plan["fields"]} == cfg.FORM_FIELD_TYPES
    assert not any(f.get("readOnly") or f.get("required") for f in plan["fields"])
    [consent] = [f for f in plan["fields"] if f["name"] == cfg.STORY_CONSENT]
    assert consent["options"] == ["", cfg.CONSENT_YES, cfg.CONSENT_NO, cfg.CONSENT_NOT_ASKED]
    roles = _load("scripts/migrate_ambassador_roles.py", "amb_roles_forms")
    assert set(cfg.FORM_FIELDS) <= set(roles.MENTOR_EDITABLE) & set(roles.LATER_FIELDS)


class _Crm:
    """Just enough of the CRM's administration to add and remove fields."""
    _base = "https://crm.example/api/v1"

    def __init__(self, held=0):
        self.fields, self.writes, self.held = {"activityType": {"type": "enum"}}, [], held

    async def _request(self, method, url, op="", params=None, json_body=None):
        def answer(status, body=None):
            text = "" if body is None else json.dumps(body)
            return SimpleNamespace(status_code=status, content=text.encode(), text=text,
                                   json=lambda: json.loads(text))
        if "/Admin/fieldManager/" in url:
            name = url.rsplit("/", 1)[1]
            if method == "GET":
                return answer(200, self.fields[name]) if name in self.fields else answer(404)
            self.writes.append((method, name))
            if method == "POST":
                self.fields[json_body["name"]] = json_body
            else:
                self.fields.pop(name)
            return answer(200, {})
        key = (params or {}).get("key", "")
        if key.startswith("scopes."):
            return answer(200, {"isCustom": True})
        if key.endswith(".fields"):
            return answer(200, self.fields)
        if ".fields." in key:
            have = self.fields.get(key.rsplit(".", 1)[1])
            return answer(200, have)
        return answer(200, {})

    async def metadata(self, key):
        return self.fields

    async def list(self, entity, *, where, **kw):
        return {"total": self.held if where[0]["attribute"] == "storyText" else 0, "list": []}


def test_the_plan_is_applied_twice_and_undone():
    applier = _load("scripts/apply_crm_plan.py", "apply_forms")
    undo = _load("scripts/remove_ambassador_form_fields.py", "undo_forms")
    crm, specs = _Crm(), _plan()["fields"]

    def run(apply):
        app = applier.Applier(crm, _plan(), apply=apply)
        asyncio.run(app.run())
        assert not app.failed
        return app.actions
    assert len(run(False)) == 5 and crm.writes == []
    run(True)
    assert len(crm.writes) == 5 and run(False) == []

    def back(**kw):
        return asyncio.run(undo.remove(crm, specs, **{"apply": False, "with_answers": False, **kw}))
    crm.held = 2
    done, stopped = back(apply=True)
    assert done == [] and "storyText holds an answer on 2" in stopped[0] and len(crm.writes) == 5
    crm.held = 0
    assert len(back()[0]) == 5 and len(crm.writes) == 5          # a dry run removes nothing
    assert back(apply=True)[1] == [] and set(crm.fields) == {"activityType"}
    assert back(apply=True) == ([], [])
    crm.fields["eventName"] = {"type": "text"}                    # not the plan's own field
    assert "not the plan's field" in back(apply=True, with_answers=True)[1][0]
