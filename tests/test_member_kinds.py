"""A member is never offered or counted as a mentor (Doug, 12-05-26, #102)."""
from pathlib import Path

from core import member_kinds as mk

ROOT = Path(__file__).resolve().parent.parent

#: Every module that offers or counts mentors. Each must go through
#: core/member_kinds; a new mentoring screen is added here.
MENTORING_MODULES = (
    "assignments/service.py",       # the Assign list, Assign, Reassign
    "evaluation/match.py",          # the mentor match (chooses from the Assign list)
    "sessions/service.py",          # Add Co-Mentors
    "website/content.py",           # the public website's mentor pages
    "forms/client_intake/router.py",       # the requested-mentor list
    "forms/client_intake/orchestrator.py",  # a submitted requested mentor
    "analytics/dashboard.py",       # Active Mentors
    "analytics/builder.py",         # builder metrics, rankings, co-mentor credit
    "directory/service.py",         # the Mentors grid
    "directory/router.py",          # mentoring availability
)


def test_mentoring_modules_use_the_rule():
    missing = [rel for rel in MENTORING_MODULES
               if "member_kinds" not in (ROOT / rel).read_text(encoding="utf-8")]
    assert not missing, f"offer or count mentors without core/member_kinds: {missing}"


def test_a_blank_type_is_a_mentor():
    assert mk.is_mentoring_profile({"mentorType": None})
    assert mk.is_mentoring_profile({"mentorType": ""})
    assert mk.is_mentoring_profile({"mentorType": "Subject Matter Expert"})
    assert not mk.is_mentoring_profile({"mentorType": "Member"})
    assert not mk.is_mentoring_profile(None)


def test_mentoring_only_drops_members():
    rows = [{"id": "a", "mentorType": "Mentor"}, {"id": "b", "mentorType": "Member"},
            {"id": "c", "mentorType": None}]
    assert [r["id"] for r in mk.mentoring_only(rows)] == ["a", "c"]


def test_the_where_keeps_blank_types():
    w = mk.where_mentoring_profile()
    assert w["type"] == "or"
    assert {"type": "isNull", "attribute": "mentorType"} in w["value"]
    assert {"type": "notEquals", "attribute": "mentorType", "value": "Member"} in w["value"]


# --- each mentoring screen leaves a member out ---------------------------------------
import asyncio  # noqa: E402

from tests.where_match import where_rows  # noqa: E402

MENTOR = {"id": "m1", "name": "Ann Mentor", "mentorType": "Mentor", "mentorStatus": "Active",
          "acceptingNewClients": True, "publicProfile": True, "assignedUserId": "u1"}
MEMBER = {"id": "m2", "name": "Bob Member", "mentorType": "Member", "mentorStatus": "Active",
          "acceptingNewClients": True, "publicProfile": True, "assignedUserId": "u2"}
BLANK = dict(MENTOR, id="m3", name="Cy Blank", mentorType=None, assignedUserId="u3")


class Fake:
    """Mentor profiles and one engagement, with the CRM's where rules."""

    def __init__(self, engagement=None):
        self.engagement = engagement or {}

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None, **kw):
        rows = where_rows([MENTOR, MEMBER, BLANK], where) if entity == "CMentorProfile" else []
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def get(self, entity, rid, select=None):
        if entity == "CMentorProfile":
            return next(dict(r) for r in (MENTOR, MEMBER, BLANK) if r["id"] == rid)
        return dict(self.engagement)

    async def metadata(self, key):
        return None


def _ids(rows):
    return sorted(r["id"] for r in rows)


def test_client_administration_lists_leave_members_out(monkeypatch):
    from assignments import service

    async def none(client):
        return None
    monkeypatch.setattr(service, "_metrics_or_none", none)
    eligible = asyncio.run(service.list_eligible_mentors(Fake()))["mentors"]
    assert _ids(eligible) == ["m1", "m3"]
    roster = asyncio.run(service.list_all_mentors(Fake(), exclude_members=True))["mentors"]
    assert _ids(roster) == ["m1", "m3"]
    # Mentor Administration's call keeps members.
    assert _ids(asyncio.run(service.list_all_mentors(Fake()))["mentors"]) == ["m1", "m2", "m3"]


def test_available_mentors_shows_members_only_when_browsing():
    """Doug, 12-05-26, option B: the roster endpoint keeps members; the page
    drops them only when Available Mentors was opened from an engagement."""
    router = (ROOT / "assignments/router.py").read_text(encoding="utf-8")
    assert "exclude_members=True" not in router
    app = (ROOT / "assignments/frontend/app.js").read_text(encoding="utf-8")
    assert "function mentorPool()" in app
    assert "var pool = mentorPool();" in app
    assert "return mentorReviewCtx\n      ? reviewMentors.filter(function (m) { return !isMember(m); })" in app


def test_assign_and_reassign_refuse_a_member():
    from assignments import service

    new = Fake({"engagementStatus": "Submitted", "mentorProfileId": None})
    try:
        asyncio.run(service.assign_engagement(new, "e1", "m2"))
    except service.AssignError as exc:
        assert "is a member, not a mentor" in str(exc)
    else:
        raise AssertionError("a member was assigned")
    held = Fake({"engagementStatus": "Active", "mentorProfileId": "m1", "assignedUsersIds": ["u1"]})
    try:
        asyncio.run(service.reassign_engagement(held, "e1", "m2"))
    except service.AssignError as exc:
        assert "is a member, not a mentor" in str(exc)
    else:
        raise AssertionError("a member was given an engagement on Reassign")


def test_the_website_never_publishes_a_member():
    from website.content import _visible
    assert _visible(MENTOR) and _visible(BLANK) and not _visible(MEMBER)


def test_the_intake_form_never_offers_or_takes_a_member():
    from forms.client_intake import orchestrator, router
    assert router._visible(MENTOR) and not router._visible(MEMBER)
    assert asyncio.run(orchestrator._valid_requested_mentor(Fake(), "m1")) == "m1"
    assert asyncio.run(orchestrator._valid_requested_mentor(Fake(), "m2")) is None


def test_the_mentors_grid_lists_members_too():
    """Doug, 12-06-26: the Mentors grid shows members under All types and
    Member; a member's profile page still shows no mentoring availability."""
    from directory.config import MENTORS
    assert MENTORS.mentoring_only is False
    assert "mentorType" in MENTORS.filters
    assert dict(MENTORS.filter_all_labels)["mentorType"] == "All types"


def test_a_ranking_never_credits_a_member():
    from analytics import builder

    async def run():
        return await builder._member_ids(Fake())
    assert asyncio.run(run()) == {"m2"}
