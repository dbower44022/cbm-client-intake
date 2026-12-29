"""The Ambassador activity page's social media platforms and ZIP code
(Doug's rulings AP1 to AP8, 12-13-26).

A post report names the platforms it was liked or shared on; every other
report may carry a ZIP code. Both are dark until the CRM has their fields:
the page, the server's checks, the delivery and the lists all read the
field definitions from the CRM's metadata and behave as before without them.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from ambassador import config as cfg
from ambassador import delivery, platforms, service
from ambassador.router import CorrectIn, ReportIn, _validate
from core.espo import EspoClient, EspoError
from core.resumable import ResumableClient
from tests.ambassador_fakes import FakeCrm, MemoryReportStore, settings

ROOT = pathlib.Path(__file__).resolve().parent.parent
SIX = ["Facebook", "LinkedIn", "Instagram", "TikTok", "YouTube", "Other"]
BOTH = platforms.Detected(SIX, True)
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


@pytest.fixture(autouse=True)
def _fresh():
    service._available.update(ok=None, at=0.0)
    yield
    service._available.update(ok=None, at=0.0)


@pytest.fixture
def sent(monkeypatch):
    out: list = []

    async def fake_send(s, to, subject, body):
        out.append((list(to), subject))

    monkeypatch.setattr("ambassador.notify.send_shared", fake_send)
    return out


def _report(payload: dict, **kw) -> dict:
    base = {"id": "r1", "reference": "AMB-TEST0001", "user_id": "u-amb", "user_name": "Pat Ambassador",
            "mentor_profile_id": "mp-amb", "payload": payload,
            "created_at": datetime(2026, 12, 13, 15, 0, tzinfo=timezone.utc), "progress": {}}
    base.update(kw)
    return base


def _payload(**kw) -> dict:
    p = {"activityDate": "2026-12-13", "activityType": cfg.LIKED, "contact": {},
         "personKind": "", "marketingAgreed": False, "followUp": False, "note": "", "corrections": []}
    p.update(kw)
    return p


async def _deliver(crm, report):
    return await delivery.deliver(ResumableClient(crm, report.get("progress") or {}), settings(), report)


# --- the fields are found in the CRM's metadata, or the feature is dark (AP5) --------

@pytest.mark.asyncio
async def test_detect_present_absent_and_partial():
    assert await platforms.detect(FakeCrm(platforms=SIX, zip_field=True)) == BOTH
    assert await platforms.detect(FakeCrm()) == platforms.NOTHING
    assert await platforms.detect(FakeCrm(built=False)) == platforms.NOTHING   # metadata None
    assert await platforms.detect(None) == platforms.NOTHING
    assert await platforms.detect(FakeCrm(zip_field=True)) == platforms.Detected([], True)
    assert await platforms.detect(FakeCrm(platforms=SIX)) == platforms.Detected(SIX, False)
    # The options are the CRM's own, in the CRM's order.
    other = ["Threads", "Facebook", "Other"]
    assert await platforms.options(FakeCrm(platforms=other)) == other


@pytest.mark.asyncio
async def test_detect_needs_a_multi_value_list_with_options_and_the_other_field():
    class Crm:
        def __init__(self, fields):
            self.fields = fields

        async def metadata(self, key):
            assert key == "entityDefs.CAmbassadorActivity.fields"
            return self.fields

    text = {"type": "varchar"}
    assert (await platforms.detect(Crm({"socialPlatforms": {"type": "enum", "options": SIX},
                                        "socialPlatformOther": text}))).platforms == []
    assert (await platforms.detect(Crm({"socialPlatforms": {"type": "multiEnum", "options": SIX}})
                                   )).platforms == []
    assert (await platforms.detect(Crm({"socialPlatforms": {"type": "multiEnum"},
                                        "socialPlatformOther": text}))).platforms == []
    assert (await platforms.detect(Crm({"socialPlatforms": {"type": "multiEnum", "options": []},
                                        "socialPlatformOther": text}))).platforms == []
    assert await platforms.detect(Crm("wysiwyg")) == platforms.NOTHING
    assert await platforms.detect(Crm([])) == platforms.NOTHING


@pytest.mark.asyncio
async def test_an_empty_metadata_body_reads_as_absent_through_the_real_client():
    """A key the CRM lacks answers HTTP 200 with an EMPTY body."""
    client = EspoClient("https://crm.example", "key", 5)

    async def empty(method, url, op="", params=None, **kw):
        return SimpleNamespace(status_code=200, content=b"", json=lambda: json.loads(""))

    client._request = empty
    assert await platforms.detect(client) == platforms.NOTHING
    assert await platforms.detect(client, strict=True) == platforms.NOTHING


@pytest.mark.asyncio
async def test_a_failed_read_is_dark_for_a_display_and_raises_for_a_save():
    class Down:
        async def metadata(self, key):
            raise EspoError("metadata failed: HTTP 503")

    assert await platforms.detect(Down()) == platforms.NOTHING
    with pytest.raises(EspoError):
        await platforms.detect(Down(), strict=True)


# --- the server's own checks (AP3, AP8) -----------------------------------------------

def test_clean_keeps_the_crm_order_drops_unknown_values_and_names_what_is_missing():
    assert platforms.clean(["LinkedIn", "Facebook"], "", SIX) == (["Facebook", "LinkedIn"], "", "")
    assert platforms.clean(["Facebook", "Myspace"], "x", SIX) == (["Facebook"], "", "")
    assert platforms.clean([], "", SIX)[2] == cfg.PLATFORM_MISSING
    assert platforms.clean(None, "", SIX)[2] == cfg.PLATFORM_MISSING
    # Every value unknown to the CRM: the same words as nothing ticked.
    assert platforms.clean(["Myspace"], "", SIX)[2] == cfg.PLATFORM_MISSING
    assert platforms.clean(["Other"], "  ", SIX)[2] == cfg.PLATFORM_OTHER_MISSING
    assert platforms.clean(["Other", "TikTok"], " Nextdoor ", SIX) == (["TikTok", "Other"], "Nextdoor", "")
    # The wording is kept only with Other ticked.
    assert platforms.clean(["TikTok"], "Nextdoor", SIX) == (["TikTok"], "", "")


def test_clean_zip_takes_two_forms_and_nothing_else():
    assert platforms.clean_zip("") == ("", "")
    assert platforms.clean_zip(None) == ("", "")
    assert platforms.clean_zip(" 44113 ") == ("44113", "")
    assert platforms.clean_zip("44113-1234") == ("44113-1234", "")
    for bad in ("4411", "441133", "44113-12", "44113 1234", "441131234", "abcde", "44113-"):
        assert platforms.clean_zip(bad) == ("", cfg.ZIP_INVALID), bad


def test_the_zip_label_is_keyed_by_the_stored_activity_value():
    assert set(cfg.ZIP_LABELS) == set(cfg.ACTIVITY_TYPES) - {cfg.LIKED}
    # One word on every activity (Doug, 12-13-26 23:41); the event's ZIP code
    # is still never copied to a person or a company.
    assert set(cfg.ZIP_LABELS.values()) == {"Zipcode"}
    assert "Represented us at an event" in cfg.ZIP_LABELS
    assert cfg.ZIP_NOT_COPIED == {cfg.REPRESENTED}
    assert cfg.ZIP_INVALID == ("Enter the Zipcode as five digits, such as 44113, or as five digits, "
                               "a hyphen and four digits, such as 44113-1234.")


BASE = {"submissionToken": "x" * 16, "activityDate": "2026-11-20", "activityType": cfg.LIKED,
        "followUp": False}


def _refused(found, **fields) -> str:
    with pytest.raises(HTTPException) as e:
        _validate(ReportIn(**{**BASE, **fields}), settings(), found)
    assert e.value.status_code == 400
    return e.value.detail


def test_a_post_report_without_a_platform_is_refused_in_plain_words():
    assert _refused(BOTH) == "Tick at least one social media platform."
    assert _refused(BOTH, socialPlatforms=["Myspace"]) == cfg.PLATFORM_MISSING
    assert _refused(BOTH, socialPlatforms=["Other"]) == cfg.PLATFORM_OTHER_MISSING
    assert "Which one?" in cfg.PLATFORM_OTHER_MISSING
    got = _validate(ReportIn(**{**BASE, "socialPlatforms": ["Other", "Facebook", "Myspace"],
                                "socialPlatformOther": " Nextdoor "}), settings(), BOTH)
    assert got["socialPlatforms"] == ["Facebook", "Other"]      # the unknown value is dropped
    assert got["socialPlatformOther"] == "Nextdoor"
    assert "zipCode" not in got                                  # a post report holds no ZIP code


def test_platforms_on_another_activity_and_on_a_crm_without_the_field_are_ignored():
    other = {"activityType": cfg.REPRESENTED, "socialPlatforms": ["Facebook"],
             "socialPlatformOther": "x"}
    got = _validate(ReportIn(**{**BASE, **other}), settings(), BOTH)
    assert "socialPlatforms" not in got and "socialPlatformOther" not in got
    dark = _validate(ReportIn(**{**BASE, "socialPlatforms": ["Facebook"], "zipCode": "bad"}),
                     settings())
    assert "socialPlatforms" not in dark and "zipCode" not in dark
    # Exactly today's stored report on a CRM without the fields.
    assert set(dark) == {"activityDate", "activityType", "contact", "personKind",
                         "marketingAgreed", "followUp", "note", "corrections"}


def test_a_zip_code_is_optional_checked_and_never_kept_on_a_post_report():
    rep = {"activityType": cfg.REPRESENTED}
    assert _validate(ReportIn(**{**BASE, **rep}), settings(), BOTH)["zipCode"] == ""
    assert _validate(ReportIn(**{**BASE, **rep, "zipCode": " 44113 "}), settings(), BOTH)["zipCode"] == "44113"
    assert _validate(ReportIn(**{**BASE, **rep, "zipCode": "44113-1234"}), settings(),
                     BOTH)["zipCode"] == "44113-1234"
    assert _refused(BOTH, **rep, zipCode="4411") == cfg.ZIP_INVALID
    assert "44113" in cfg.ZIP_INVALID and "44113-1234" in cfg.ZIP_INVALID
    post = _validate(ReportIn(**{**BASE, "socialPlatforms": ["Facebook"], "zipCode": "nonsense"}),
                     settings(), BOTH)
    assert "zipCode" not in post
    only_platforms = platforms.Detected(SIX, False)
    assert "zipCode" not in _validate(ReportIn(**{**BASE, **rep, "zipCode": "bad"}), settings(),
                                      only_platforms)


# --- the delivery (AP4, AP8) -----------------------------------------------------------

@pytest.mark.asyncio
async def test_the_delivery_writes_the_platforms_the_crm_still_knows(sent):
    crm = FakeCrm(platforms=["Facebook", "Other"], zip_field=True)
    await _deliver(crm, _report(_payload(socialPlatforms=["Facebook", "TikTok", "Other"],
                                         socialPlatformOther="Nextdoor")))
    row = crm.rows(cfg.ACTIVITY)[0]
    assert row["socialPlatforms"] == ["Facebook", "Other"]
    assert row["socialPlatformOther"] == "Nextdoor"
    assert "zipCode" not in row


@pytest.mark.asyncio
async def test_the_delivery_on_a_crm_without_the_fields_sends_neither(sent):
    crm = FakeCrm()
    await _deliver(crm, _report(_payload(socialPlatforms=["Facebook"], zipCode="44113")))
    row = crm.rows(cfg.ACTIVITY)[0]
    assert "socialPlatforms" not in row and "socialPlatformOther" not in row and "zipCode" not in row
    # A report from before the fields existed, on a CRM that now has them.
    crm2 = FakeCrm(platforms=SIX, zip_field=True)
    await _deliver(crm2, _report(_payload()))
    assert "socialPlatforms" not in crm2.rows(cfg.ACTIVITY)[0]


@pytest.mark.asyncio
async def test_a_failed_metadata_read_leaves_the_report_for_a_retry(sent):
    crm = FakeCrm(platforms=SIX)

    async def down(key):
        raise EspoError("metadata failed: HTTP 503")
    crm.metadata = down
    with pytest.raises(EspoError):
        await _deliver(crm, _report(_payload(socialPlatforms=["Facebook"])))
    assert crm.rows(cfg.ACTIVITY) == []


def _referral(**kw) -> dict:
    return _payload(activityType=cfg.REFERRED, personKind=cfg.POTENTIAL_CLIENT,
                    contact={"firstName": "Ana", "lastName": "Ruiz", "email": "ana@ruizbakery.example",
                             "organization": "Ruiz Bakery"}, **kw)


@pytest.mark.asyncio
async def test_a_new_contact_and_company_take_the_zip_code(sent, monkeypatch):
    async def no_lead(*a, **k):
        return None
    monkeypatch.setattr("campaigns.attribution.record_lead", no_lead)
    crm = FakeCrm(zip_field=True)
    await _deliver(crm, _report(_referral(zipCode="44113")))
    assert crm.rows(cfg.CONTACT)[0]["addressPostalCode"] == "44113"
    assert crm.rows(cfg.ACCOUNT)[0]["billingAddressPostalCode"] == "44113"
    activity = crm.rows(cfg.ACTIVITY)[0]
    assert activity["zipCode"] == "44113"
    assert "Zipcode 44113 set on the contact" in activity["routedTo"]
    assert "Zipcode 44113 set on the company" in activity["routedTo"]


@pytest.mark.asyncio
async def test_a_matched_record_is_filled_only_where_its_postal_code_is_empty(sent):
    crm = FakeCrm(zip_field=True)
    crm.add(cfg.ACCOUNT, id="co1", name="Ruiz Bakery", billingAddressPostalCode="44101")
    crm.add(cfg.CONTACT, id="c1", name="Ana Ruiz", emailAddress="ana@ruizbakery.example",
            accountId="co1", cContactType=["Client"])
    await _deliver(crm, _report(_payload(
        activityType=cfg.INTRODUCTION, personKind=cfg.SOMEONE_ELSE, zipCode="44113-1234",
        contact={"email": "ana@ruizbakery.example", "firstName": "Ana", "lastName": "Ruiz"})))
    assert crm.data[cfg.CONTACT]["c1"]["addressPostalCode"] == "44113-1234"      # was empty
    assert crm.data[cfg.ACCOUNT]["co1"]["billingAddressPostalCode"] == "44101"   # never overwritten
    routed = crm.rows(cfg.ACTIVITY)[0].get("routedTo") or ""
    assert "set on the contact" in routed and "company" not in routed


@pytest.mark.asyncio
async def test_the_zip_code_of_an_event_is_never_copied(sent):
    crm = FakeCrm(zip_field=True)
    crm.add(cfg.CONTACT, id="c1", name="Ana Ruiz", emailAddress="ana@ruizbakery.example")
    await _deliver(crm, _report(_payload(
        activityType=cfg.REPRESENTED, personKind=cfg.SOMEONE_ELSE, zipCode="44113",
        contact={"email": "ana@ruizbakery.example"})))
    assert "addressPostalCode" not in crm.data[cfg.CONTACT]["c1"]
    assert crm.rows(cfg.ACTIVITY)[0]["zipCode"] == "44113"
    assert await delivery.fill_postal(crm, {"activityType": cfg.REPRESENTED, "zipCode": "44113"},
                                      "c1", "") == []


@pytest.mark.asyncio
async def test_a_refused_address_write_never_fails_the_report(sent):
    crm = FakeCrm(zip_field=True)
    crm.add(cfg.CONTACT, id="c1", name="Ana Ruiz", emailAddress="ana@ruizbakery.example")
    original = crm.update

    async def refusing(entity, rid, payload):
        if entity == cfg.CONTACT:
            raise EspoError("update Contact failed: HTTP 403 Forbidden")
        return await original(entity, rid, payload)
    crm.update = refusing
    activity_id = await _deliver(crm, _report(_payload(
        activityType=cfg.INTRODUCTION, personKind=cfg.SOMEONE_ELSE, zipCode="44113",
        contact={"email": "ana@ruizbakery.example"})))
    row = crm.data[cfg.ACTIVITY][activity_id]
    assert row["zipCode"] == "44113"
    assert "Zipcode not set on the contact: the CRM refused the change" in row["routedTo"]


@pytest.mark.asyncio
async def test_the_review_create_fills_the_new_records_too(sent, monkeypatch):
    async def no_lead(*a, **k):
        return None
    monkeypatch.setattr("campaigns.attribution.record_lead", no_lead)
    crm = FakeCrm(zip_field=True)
    a = crm.add(cfg.ACTIVITY, activityType=cfg.INTRODUCTION, enteredName="Ana Ruiz",
                enteredEmail="ana@ruizbakery.example", enteredOrganization="Ruiz Bakery",
                zipCode="44113", mentorProfileId="mp-amb", matchStatus=cfg.M_NOT_MATCHED)
    await service.create_from(crm, settings(), dict(a), "client")
    assert crm.rows(cfg.CONTACT)[0]["addressPostalCode"] == "44113"
    assert "Zipcode 44113 set on the contact" in crm.data[cfg.ACTIVITY][a["id"]]["routedTo"]


# --- the lists and the detail (AP6, AP8) ------------------------------------------------

def test_the_selects_name_the_fields_only_when_the_crm_has_them():
    assert service.mine_select() == service.MINE_SELECT
    assert service.activity_select() == service.ACTIVITY_SELECT
    assert service.mine_select(BOTH).endswith(",socialPlatforms,socialPlatformOther,zipCode")
    assert service.activity_select(platforms.Detected([], True)).endswith(",zipCode")
    assert "socialPlatforms" not in service.activity_select(platforms.Detected([], True))


def test_every_view_carries_the_platforms_and_the_zip_code():
    row = {"id": "a1", "activityType": cfg.LIKED, "socialPlatforms": ["Facebook", "Other"],
           "socialPlatformOther": "Nextdoor", "receivedAt": NOW}
    for view in (service.mine_view(row, 14), service.review_view(row)):
        assert view["platforms"] == ["Facebook", "Other"] and view["platformOther"] == "Nextdoor"
        assert view["zipCode"] == ""
    bare = service.mine_view({"id": "a2", "activityType": cfg.REFERRED, "zipCode": "44113"}, 14)
    assert bare["platforms"] == [] and bare["platformOther"] == "" and bare["zipCode"] == "44113"
    assert service.review_view({"zipCode": "44113"})["zipCode"] == "44113"
    saving = service.saving_view({"reference": "AMB-1", "status": "pending", "payload": _payload(
        socialPlatforms=["TikTok"], socialPlatformOther="")})
    assert saving["platforms"] == ["TikTok"] and saving["zipCode"] == ""


@pytest.mark.asyncio
async def test_my_activity_and_the_review_list_read_them():
    crm = FakeCrm(platforms=SIX, zip_field=True)
    crm.add(cfg.ACTIVITY, mentorProfileId="mp", activityType=cfg.LIKED, activityDate="2026-12-01",
            socialPlatforms=["YouTube"], followUpRequested=True, followUpDone=False, receivedAt=NOW)
    crm.add(cfg.ACTIVITY, mentorProfileId="mp", activityType=cfg.REPRESENTED,
            activityDate="2026-12-02", zipCode="44113", followUpRequested=True, followUpDone=False,
            receivedAt=NOW)
    mine = await service.my_activity(crm, "mp", 14, found=await platforms.detect(crm))
    assert [(r["platforms"], r["zipCode"]) for r in mine] == [([], "44113"), (["YouTube"], "")]
    review = await service.review_rows(crm)
    assert sorted((tuple(r["platforms"]), r["zipCode"]) for r in review) == [((), "44113"), (("YouTube",), "")]
    assert [r["zipCode"] for r in await service.for_mentor(crm, "mp")] == ["44113", ""]


# --- a member's correction (AP6, AP8) ----------------------------------------------------

def _saved(crm, **kw):
    return crm.add(cfg.ACTIVITY, activityDate="2026-12-10", receivedAt=NOW, **kw)


@pytest.mark.asyncio
async def test_a_member_changes_the_platforms_under_the_same_rules():
    crm = FakeCrm(platforms=SIX, zip_field=True)
    a = _saved(crm, activityType=cfg.LIKED, socialPlatforms=["Facebook"])
    before, after = await service.correct(
        crm, a["id"], {"socialPlatforms": ["Other", "Facebook", "Myspace"],
                       "socialPlatformOther": "Nextdoor"}, 14, found=BOTH)
    assert after == {"socialPlatforms": ["Facebook", "Other"], "socialPlatformOther": "Nextdoor"}
    assert before == {"socialPlatforms": ["Facebook"], "socialPlatformOther": None}
    # Unticking Other clears its wording.
    _b, after = await service.correct(crm, a["id"], {"socialPlatforms": ["Facebook"]}, 14, found=BOTH)
    assert after == {"socialPlatforms": ["Facebook"], "socialPlatformOther": None}
    for bad, words in (({"socialPlatforms": []}, cfg.PLATFORM_MISSING),
                       ({"socialPlatforms": ["Other"], "socialPlatformOther": ""},
                        cfg.PLATFORM_OTHER_MISSING)):
        with pytest.raises(service.CorrectionRefused) as e:
            await service.correct(crm, a["id"], bad, 14, found=BOTH)
        assert str(e.value) == words
    # Nothing but the whitelist is ever written.
    _b, after = await service.correct(crm, a["id"], {"note": "x", "matchStatus": "Matched",
                                                     "routedTo": "y"}, 14, found=BOTH)
    assert after == {"note": "x"}


@pytest.mark.asyncio
async def test_changing_the_activity_clears_what_the_new_activity_does_not_hold():
    crm = FakeCrm(platforms=SIX, zip_field=True)
    post = _saved(crm, activityType=cfg.LIKED, socialPlatforms=["Facebook", "Other"],
                  socialPlatformOther="Nextdoor")
    # Away from the post activity: the platforms are cleared, sent or not.
    _b, after = await service.correct(crm, post["id"], {
        "activityType": cfg.REPRESENTED, "socialPlatforms": ["Facebook"], "zipCode": "44113"},
        14, found=BOTH)
    assert after == {"activityType": cfg.REPRESENTED, "socialPlatforms": [],
                     "socialPlatformOther": None, "zipCode": "44113"}
    # To the post activity: a platform is needed, and the ZIP code is cleared.
    with pytest.raises(service.CorrectionRefused) as e:
        await service.correct(crm, post["id"], {"activityType": cfg.LIKED}, 14, found=BOTH)
    assert str(e.value) == cfg.PLATFORM_MISSING
    _b, after = await service.correct(crm, post["id"], {
        "activityType": cfg.LIKED, "socialPlatforms": ["TikTok"], "zipCode": "44113"}, 14, found=BOTH)
    assert after == {"activityType": cfg.LIKED, "socialPlatforms": ["TikTok"], "zipCode": None}
    assert crm.data[cfg.ACTIVITY][post["id"]]["zipCode"] is None


@pytest.mark.asyncio
async def test_a_member_changes_the_zip_code_and_it_stays_on_the_report():
    crm = FakeCrm(platforms=SIX, zip_field=True)
    crm.add(cfg.CONTACT, id="c1", name="Ana Ruiz")
    a = _saved(crm, activityType=cfg.REFERRED, contactId="c1", zipCode="44113")
    with pytest.raises(service.CorrectionRefused) as e:
        await service.correct(crm, a["id"], {"zipCode": "4411"}, 14, found=BOTH)
    assert str(e.value) == cfg.ZIP_INVALID
    before, after = await service.correct(crm, a["id"], {"zipCode": "44114"}, 14, found=BOTH)
    assert (before, after) == ({"zipCode": "44113"}, {"zipCode": "44114"})
    assert "addressPostalCode" not in crm.data[cfg.CONTACT]["c1"]     # curated data is not touched
    _b, after = await service.correct(crm, a["id"], {"zipCode": ""}, 14, found=BOTH)
    assert after == {"zipCode": None}
    # A correction that does not send it leaves it alone.
    assert await service.correct(crm, a["id"], {"note": ""}, 14, found=BOTH) == ({}, {})


@pytest.mark.asyncio
async def test_a_correction_on_a_crm_without_the_fields_is_as_before():
    crm = FakeCrm()
    a = _saved(crm, activityType=cfg.LIKED)
    _b, after = await service.correct(crm, a["id"], {
        "note": "fixed", "socialPlatforms": ["Facebook"], "zipCode": "44113"}, 14)
    assert after == {"note": "fixed"}
    _b, after = await service.correct(crm, a["id"], {"activityType": cfg.REFERRED}, 14)
    assert after == {"activityType": cfg.REFERRED}


@pytest.mark.asyncio
async def test_a_field_the_crm_drops_is_reported_and_the_rest_is_kept():
    """A field rule answers 200 and stores nothing (the Association, 11-21-26)."""
    crm = FakeCrm(platforms=SIX, zip_field=True)
    a = _saved(crm, activityType=cfg.LIKED, socialPlatforms=["Facebook"])
    crm.strip = {"socialPlatforms"}
    with pytest.raises(service.PlatformsDropped) as e:
        await service.correct(crm, a["id"], {"note": "new", "socialPlatforms": ["TikTok"]}, 14,
                              found=BOTH)
    assert "social media platforms" in str(e.value)
    assert e.value.after == {"note": "new"} and e.value.before == {"note": None}


def test_history_records_old_and_new_values_as_from_and_to():
    from core.history import field_details

    got = field_details({"socialPlatforms": ["Facebook"], "zipCode": None},
                        {"socialPlatforms": ["Facebook", "TikTok"], "zipCode": "44113"},
                        ["socialPlatforms", "zipCode"])
    assert got["socialPlatforms"] == {"from": ["Facebook"], "to": ["Facebook", "TikTok"]}
    assert got["zipCode"]["to"] == "44113" and "old" not in got["zipCode"]


# --- the routes, as a direct API call -----------------------------------------------------

MENTOR = {"userId": "u1", "userName": "pat", "name": "Pat", "token": "t", "teams": ["Mentor Team"]}


def _client(monkeypatch, crm, store=None):
    from fastapi.testclient import TestClient

    from core.app import create_app
    from core.config import get_settings
    from forms import info_request

    monkeypatch.setenv("SESSION_SECRET", "s")
    monkeypatch.setenv("AMBASSADOR_PROGRAM", "true")
    get_settings.cache_clear()
    app = create_app([info_request.SPEC])
    monkeypatch.setattr("ambassador.router.current_user", lambda r: MENTOR)
    monkeypatch.setattr("ambassador.service.key_client", lambda s: crm)
    monkeypatch.setattr("ambassador.router.client_for", lambda s, u: crm)
    monkeypatch.setattr("ambassador.router.report_store", lambda s: store)

    async def profile(settings, user):
        return "mp-amb"
    monkeypatch.setattr("ambassador.router._profile_id", profile)
    logged: list = []

    async def log(user, **kw):
        logged.append(kw)
    monkeypatch.setattr("ambassador.router._log", log)
    return TestClient(app), logged


def test_the_session_offers_them_only_when_the_crm_has_the_fields(monkeypatch):
    c, _ = _client(monkeypatch, FakeCrm(platforms=SIX, zip_field=True))
    body = c.get("/ambassador/api/session").json()
    assert body["platforms"]["options"] == SIX
    assert body["platforms"]["activity"] == cfg.LIKED and body["platforms"]["other"] == "Other"
    assert body["platforms"]["missing"] == cfg.PLATFORM_MISSING
    assert body["zip"]["labels"][cfg.REPRESENTED] == "Zipcode"
    assert cfg.LIKED not in body["zip"]["labels"] and len(body["zip"]["labels"]) == 5
    assert body["zip"]["invalid"] == cfg.ZIP_INVALID


def test_the_session_on_a_crm_without_the_fields_offers_neither(monkeypatch):
    c, _ = _client(monkeypatch, FakeCrm())
    body = c.get("/ambassador/api/session").json()
    assert body["built"] is True and body["platforms"] is None and body["zip"] is None


def test_a_direct_call_is_refused_in_the_same_words_and_a_good_one_is_recorded(monkeypatch, sent):
    crm = FakeCrm(platforms=SIX, zip_field=True)
    c, _ = _client(monkeypatch, crm, MemoryReportStore())
    post = {"submissionToken": "t" * 16, "activityDate": "2026-12-01", "activityType": cfg.LIKED,
            "followUp": False}
    r = c.post("/ambassador/api/reports", json=post)
    assert r.status_code == 400 and r.json()["detail"] == "Tick at least one social media platform."
    r = c.post("/ambassador/api/reports", json={**post, "socialPlatforms": ["Other"]})
    assert r.status_code == 400 and r.json()["detail"] == cfg.PLATFORM_OTHER_MISSING
    r = c.post("/ambassador/api/reports", json={**post, "activityType": cfg.REPRESENTED,
                                                "zipCode": "441"})
    assert r.status_code == 400 and r.json()["detail"] == cfg.ZIP_INVALID
    r = c.post("/ambassador/api/reports", json={**post, "socialPlatforms": ["LinkedIn", "Facebook"]})
    assert r.status_code == 200 and r.json()["recorded"] is True
    assert crm.rows(cfg.ACTIVITY)[0]["socialPlatforms"] == ["Facebook", "LinkedIn"]
    mine = c.get("/ambassador/api/mine").json()["rows"]
    assert mine[0]["platforms"] == ["Facebook", "LinkedIn"] and mine[0]["zipCode"] == ""


def test_a_correction_is_logged_with_what_changed_and_a_dropped_field_is_said(monkeypatch):
    crm = FakeCrm(platforms=SIX, zip_field=True)
    a = _saved(crm, activityType=cfg.LIKED, socialPlatforms=["Facebook"])
    c, logged = _client(monkeypatch, crm)
    r = c.put(f"/ambassador/api/mine/{a['id']}", json={"socialPlatforms": []})
    assert r.status_code == 400 and r.json()["detail"] == cfg.PLATFORM_MISSING
    r = c.put(f"/ambassador/api/mine/{a['id']}", json={"socialPlatforms": ["TikTok"]})
    assert r.json() == {"changed": ["socialPlatforms"]}
    assert logged[-1]["before"] == {"socialPlatforms": ["Facebook"]}
    assert logged[-1]["after"] == {"socialPlatforms": ["TikTok"]}
    crm.strip = {"socialPlatforms"}
    r = c.put(f"/ambassador/api/mine/{a['id']}", json={"note": "n", "socialPlatforms": ["YouTube"]})
    assert r.status_code == 502 and "social media platforms" in r.json()["detail"]
    assert logged[-1]["after"] == {"note": "n"}          # what did store is still logged
    assert CorrectIn().socialPlatforms is None and CorrectIn().zipCode is None


# --- the CRM change: authored, applied by the existing script (AP7, AP8) ----------------

def _plan() -> dict:
    return json.loads((ROOT / "crm-plans/ambassador.json").read_text())


def test_the_plan_adds_three_fields_none_read_only():
    fields = {f["name"]: f for f in _plan()["fields"] if f["entity"] == "CAmbassadorActivity"}
    assert fields["socialPlatforms"]["type"] == "multiEnum"
    assert fields["socialPlatforms"]["options"] == SIX
    assert fields["socialPlatformOther"]["type"] == "varchar"
    assert fields["socialPlatformOther"]["maxLength"] == cfg.PLATFORM_OTHER_MAX
    assert fields["zipCode"]["type"] == "varchar" and fields["zipCode"]["maxLength"] == 10
    assert (cfg.PLATFORMS_FIELD, cfg.PLATFORM_OTHER_FIELD, cfg.ZIP_FIELD) == (
        "socialPlatforms", "socialPlatformOther", "zipCode")
    for name in ("socialPlatforms", "socialPlatformOther", "zipCode"):
        assert not fields[name].get("readOnly") and not fields[name].get("required"), name
    assert len(fields) == 28


def _load(rel: str, name: str):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Resp:
    def __init__(self, status: int, body=None):
        self.status_code = status
        self.content = b"" if body is None else json.dumps(body).encode()
        self.text = self.content.decode()

    def json(self):
        return json.loads(self.content)


class _BuiltCrm:
    """A CRM that already holds the Ambassador Program's first build:
    everything in the plan but the fields named in ``missing``."""

    _base = "https://crm.example/api/v1"
    NATIVE = {"Contact", "Account"}
    CUSTOM = {"CAmbassadorActivity", "CMentorProfile", "CEngagement", "CPartnerProfile",
              "CSponsorProfile", "CSession", "CProspect"}

    def __init__(self, plan: dict, missing: set[str]):
        self.plan, self.missing = plan, set(missing)
        self.writes: list[tuple[str, str, dict]] = []

    def _field(self, entity: str, stored: str):
        for f in self.plan["fields"]:
            if f["entity"] == entity and f["name"] == stored:
                return None if stored in self.missing else dict(f)
        for o in self.plan["enumOptions"]:
            if o["entity"] == entity and o["field"] == stored:
                return {"type": "enum", "options": list(o["add"])}
        return None

    async def _request(self, method, url, op="", params=None, json_body=None):
        if method != "GET":
            self.writes.append((method, url, json_body))
            if "/Admin/fieldManager/" in url and method == "POST":
                self.missing.discard(json_body["name"])
            return _Resp(200, {})
        key = (params or {}).get("key", "")
        if key.startswith("scopes."):
            entity = key[len("scopes."):]
            if entity in self.NATIVE:
                return _Resp(200, {"entity": True})
            if entity not in self.CUSTOM:
                return _Resp(200)          # an unknown key: 200 with an EMPTY body
            return _Resp(200, {"isCustom": True, "entity": True, "assignedUsers": True,
                               "collaborators": True})
        if key.startswith("entityDefs.") and ".links." in key:
            _e, entity, _l, stored = key.split(".")
            for l in self.plan["links"]:
                near = "c" + l["link"][0].upper() + l["link"][1:] if l["entity"] in self.NATIVE else l["link"]
                if l["entity"] == entity and near == stored:
                    return _Resp(200, {"entity": l["entityForeign"]})
                far = ("c" + l["linkForeign"][0].upper() + l["linkForeign"][1:]
                       if l["entityForeign"] in self.NATIVE else l["linkForeign"])
                if l["entityForeign"] == entity and far == stored:
                    return _Resp(200, {"entity": l["entity"]})
            return _Resp(200)
        if key.startswith("entityDefs.") and key.endswith(".links"):
            entity = key.split(".")[1]
            names = ({l["link"] for l in self.plan["links"] if l["entity"] == entity}
                     | {l["linkForeign"] for l in self.plan["links"] if l["entityForeign"] == entity})
            return _Resp(200, {("c" + n[0].upper() + n[1:] if entity in self.NATIVE else n): {}
                               for n in names})
        if key.startswith("entityDefs.") and ".fields" in key:
            parts = key.split(".")
            if len(parts) == 4:
                have = self._field(parts[1], parts[3])
                return _Resp(200, have)
            have = {f["name"]: f for f in self.plan["fields"]
                    if f["entity"] == parts[1] and f["name"] not in self.missing}
            for o in self.plan["enumOptions"]:
                if o["entity"] == parts[1]:
                    have[o["field"]] = {"type": "enum", "options": list(o["add"])}
            return _Resp(200, have)
        if "/Admin/fieldManager/" in url:
            entity, stored = url.split("/Admin/fieldManager/")[1].split("/")
            have = self._field(entity, stored)
            return _Resp(200, have) if have else _Resp(404)
        if url.endswith("/I18n"):
            entity = (params or {}).get("scope")
            return _Resp(200, {entity: {"options": {o["field"]: o["labels"]
                                                    for o in self.plan["enumOptions"]
                                                    if o["entity"] == entity}}})
        return _Resp(200)


NEW = {"socialPlatforms", "socialPlatformOther", "zipCode"}


def test_the_applier_adds_only_the_three_fields_and_a_dry_run_writes_nothing():
    applier = _load("scripts/apply_crm_plan.py", "apply_crm_plan_for_platforms")
    crm = _BuiltCrm(_plan(), NEW)
    app = applier.Applier(crm, _plan(), apply=False)
    asyncio.run(app.run())
    assert not app.failed and crm.writes == []
    assert app.actions == [
        "create field CAmbassadorActivity.socialPlatforms (multiEnum)",
        "create field CAmbassadorActivity.socialPlatformOther (varchar)",
        "create field CAmbassadorActivity.zipCode (varchar)",
    ]


def test_the_applier_sends_the_six_options_in_order_and_a_second_run_does_nothing():
    applier = _load("scripts/apply_crm_plan.py", "apply_crm_plan_for_platforms_2")
    crm = _BuiltCrm(_plan(), NEW)
    app = applier.Applier(crm, _plan(), apply=True)
    asyncio.run(app.run())
    assert not app.failed
    posted = {b["name"]: b for m, u, b in crm.writes if "/Admin/fieldManager/" in u}
    assert set(posted) == NEW
    assert posted["socialPlatforms"]["options"] == SIX and posted["socialPlatforms"]["type"] == "multiEnum"
    assert not any(b.get("readOnly") for b in posted.values())
    again = _BuiltCrm(_plan(), set())
    app2 = applier.Applier(again, _plan(), apply=False)
    asyncio.run(app2.run())
    assert not app2.failed and app2.actions == [] and again.writes == []


def test_the_roles_script_leaves_the_mentor_free_to_edit_the_three_fields():
    roles = _load("scripts/migrate_ambassador_roles.py", "ambassador_roles_under_test")
    for name in NEW:
        assert name in roles.MENTOR_EDITABLE
        assert name not in roles.MENTOR_READ_ONLY and name not in roles.MENTOR_HIDDEN
    assert set(service.EDITABLE) <= set(roles.MENTOR_EDITABLE)
    merged, _changes = roles.wanted_field_data({})
    assert not NEW & set(merged)                       # no "no" is ever written for them
    # Every field of the record type is classified: a new one must be placed.
    plan_fields = {f["name"] for f in _plan()["fields"] if f["entity"] == "CAmbassadorActivity"}
    assert plan_fields <= (set(roles.MENTOR_EDITABLE) | set(roles.MENTOR_READ_ONLY)
                           | set(roles.MENTOR_HIDDEN))
    assert roles.blocked_edits({"zipCode": {"read": "yes", "edit": "no"},
                                "note": {"read": "yes", "edit": "yes"}}) == ["zipCode"]
    assert roles.blocked_edits({}) == []


def test_the_handoff_names_the_change_in_entity_manager_words():
    text = " ".join((ROOT / "ambassador-activity-crm-handoff.md").read_text().split())
    for words in ("socialPlatforms", "socialPlatformOther", "zipCode", "Multi-Enum", "Read-only",
                  "Facebook", "A lot of our analytics and funding are driven by geography.",
                  "GET /Metadata"):
        assert words in text, words


# --- the page ---------------------------------------------------------------------------

APP_JS = (ROOT / "ambassador/frontend/app.js").read_text()
REVIEW_JS = (ROOT / "ambassador/frontend/review/review.js").read_text()
INDEX = (ROOT / "ambassador/frontend/index.html").read_text()


def _function(src: str, name: str) -> str:
    start = src.index("function " + name + "(")
    i = src.index("{", start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError("unbalanced " + name)


def _node(source: str, expression: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-e", source + "\nconsole.log(JSON.stringify(" + expression + "));"],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


DEF = {"activity": cfg.LIKED, "options": SIX, "other": "Other",
       "missing": cfg.PLATFORM_MISSING, "otherMissing": cfg.PLATFORM_OTHER_MISSING}
ZIP_DEF = {"labels": cfg.ZIP_LABELS, "invalid": cfg.ZIP_INVALID}


def test_the_pages_own_checks_say_the_servers_words():
    src = "\n".join(_function(APP_JS, n) for n in ("platformProblem", "platformWords",
                                                    "zipLabel", "zipProblem"))
    d, z = json.dumps(DEF), json.dumps(ZIP_DEF)
    got = _node(src, f"""[
        platformProblem([], "", {d}), platformProblem(["Facebook"], "", {d}),
        platformProblem(["Other"], "  ", {d}), platformProblem(["Other"], "Nextdoor", {d}),
        platformProblem([], "", null),
        platformWords(["Facebook", "Other"], "Nextdoor", "Other"), platformWords(["Other"], "", "Other"),
        zipLabel({json.dumps(cfg.REPRESENTED)}, {z}), zipLabel({json.dumps(cfg.REFERRED)}, {z}),
        zipLabel({json.dumps(cfg.LIKED)}, {z}), zipLabel({json.dumps(cfg.REFERRED)}, null),
        zipProblem("", {z}), zipProblem(" 44113 ", {z}), zipProblem("44113-1234", {z}),
        zipProblem("4411", {z}), zipProblem("44113 1234", {z}), zipProblem("4411", null)]""")
    assert got == [cfg.PLATFORM_MISSING, "", cfg.PLATFORM_OTHER_MISSING, "", "",
                   "Facebook, Other: Nextdoor", "Other",
                   "Zipcode", "Zipcode", "", "",
                   "", "", "", cfg.ZIP_INVALID, cfg.ZIP_INVALID, ""]


def test_the_review_page_lists_one_platform_per_line():
    got = _node(_function(REVIEW_JS, "platformList"),
                'platformList(["Facebook", "Other"], "Nextdoor", "Other")')
    assert got == ["Facebook", "Other: Nextdoor"]
    assert '.join("\\n")' in REVIEW_JS and "S.zipLabels[r.activityType]" in REVIEW_JS


def test_the_page_draws_the_crm_options_and_never_disables_a_button():
    for block in ('id="platformQ"', 'id="platformOther"', 'id="editPlatformQ"', 'id="zipQ"',
                  'id="editZipField"'):
        assert block in INDEX, block
    assert ">Which one?<" in INDEX and "Which social media platform?" in INDEX
    # No platform name is written into the page: the tick boxes are the CRM's options.
    for name in SIX[:5]:
        assert name not in INDEX and f'"{name}"' not in APP_JS, name
    # Both blocks start hidden, so a CRM without the fields shows the page as it was.
    for tag in ('id="platformQ" hidden', 'id="zipQ" hidden', 'id="editPlatformQ" hidden',
                'id="editZipField" hidden'):
        assert tag in INDEX, tag
    assert "if (S.session.platforms)" in APP_JS
    for text in (INDEX, APP_JS, REVIEW_JS):
        assert ".disabled" not in text and "disabled=" not in text and "[disabled" not in text
        assert "alert(" not in text.replace("alertBox(", "") and "confirm(" not in text
    css = (ROOT / "ambassador/frontend/styles.css").read_text()
    assert ".am__platforms[hidden]" in css and ".am__zipfield[hidden]" in css


def test_the_zip_code_shares_the_title_and_phone_row():
    """Doug, 12-13-26: the ZIP code adds no row to the form. It sits in the
    contact block's grid, in one wrapper with Title and Phone, and without
    it the wrapper draws nothing, so the row is as it was."""
    start = INDEX.index('id="titlePhoneZip"')
    block = INDEX[start:INDEX.index('<ul class="am__suggest"')]
    assert block.index('id="cTitle"') < block.index('id="cPhone"') < block.index('id="zipCode"')
    assert INDEX.index('id="contactBlock"') < start
    assert INDEX.count('id="zipQ"') == 1 and INDEX.count('id="zipCode"') == 1
    css = (ROOT / "ambassador/frontend/styles.css").read_text()
    assert ".am__tpz { display: contents; }" in css
    rule = css[css.index("@container"):]
    assert "grid-column: span 2" in rule and ".am__tpz--zip > .am__zipfield { flex: 0 0 10rem; }" in rule
    # An event's Zipcode stands among the event's own questions (topic 172 item 3).
    assert 'classList.toggle("am__tpz--zip", !!label && !event)' in APP_JS
    assert 'classList.toggle("am__grid--zip", !!label && !event)' in APP_JS and ".am__grid--zip { align-items: end; }" in css
    # The box is named "Zipcode" and marked as Title and Phone are: no "(optional)".
    assert '>Zipcode</label>' in INDEX and INDEX.count(">Zipcode</label>") == 2
    assert "(optional)" not in block and '" (optional)"' not in APP_JS
    assert '"Zipcode " + r.zipCode' in APP_JS and '"Zipcode " + r.zipCode' in REVIEW_JS
    for text in (INDEX, APP_JS.split("(function () {", 1)[1], REVIEW_JS.split("(function () {", 1)[1]):
        shown = [l for l in text.splitlines() if "ZIP code" in l and not l.strip().startswith(("//", "<!--", "*"))
                 and "-->" not in l and "<!--" not in l]
        assert not [l for l in shown if '"' in l and "ZIP code" in l.split("//")[0]], shown
