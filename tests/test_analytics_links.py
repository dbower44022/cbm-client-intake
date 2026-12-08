"""Analytics table rows link to pages in the applications, never the CRM
(Doug, 12-08-26, OPEN-ITEMS #110 (9), option A)."""
from pathlib import Path

from analytics import links
from analytics.registry import rows
from analytics.router import BUILDER_ENTITIES

ROOT = Path(__file__).resolve().parents[1]


def test_every_record_type_has_exactly_one_link_rule():
    named = {e for e, _ in BUILDER_ENTITIES} | {"CEvent"}
    groups = [set(links.PAGES), set(links.PARENTS), set(links.NO_PAGE)]
    for entity in named:
        assert sum(entity in g for g in groups) == 1, entity
    # A parent is always a record type with a page.
    for entity, parents in links.PARENTS.items():
        for _, parent in parents:
            assert parent in links.PAGES, (entity, parent)


def test_a_record_with_a_page_opens_it():
    out = rows([], [{"entity": "Contact", "recordId": "c1"},
                    {"entity": "CEngagement", "recordId": "e1"}]).data["rows"]
    assert out[0]["href"] == "/directory/contacts/record/c1"
    assert out[1]["href"] == "/assignments/?engagement=e1"
    assert (out[1]["pageEntity"], out[1]["pageId"]) == ("CEngagement", "e1")


def test_a_record_without_a_page_opens_its_parent():
    out = rows([], [
        {"entity": "CSession", "recordId": "s1", "engagementId": "e1"},
        {"entity": "CSession", "recordId": "s2", "partnerSessionId": "p1"},
        {"entity": "CContribution", "recordId": "k1", "sponsorProfileId": "f1"},
        {"entity": "CSurveyResponse", "recordId": "r1", "eventId": "v1"},
    ]).data["rows"]
    assert [r["href"] for r in out] == [
        "/assignments/?engagement=e1", "/partnersessions/record/p1",
        "/sponsorsessions/record/f1", "/events/?event=v1",
    ]


def test_no_page_and_no_parent_is_plain_text():
    out = rows([], [{"entity": "CSession", "recordId": "s3"},
                    {"entity": "CClientProfile", "recordId": "cp1"},
                    {"entity": "COutreachCampaign", "recordId": "oc1"}]).data["rows"]
    assert not any(r.get("href") for r in out)


def test_a_row_that_carries_its_own_link_keeps_it():
    out = rows([], [{"entity": "CMentorProfile", "recordId": "m1",
                     "href": "/mentoradmin/?mentor=m1"}]).data["rows"]
    assert out[0]["href"] == "/mentoradmin/?mentor=m1"


def test_the_chart_tables_never_build_a_crm_link():
    js = (ROOT / "frontend/shared/charts.js").read_text()
    assert "crmUrl" not in js
    assert '"/#"' not in js and "/view/" not in js
