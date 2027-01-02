"""The mentor profile's designed View screen (UI-25, UI_PILOT; mentoradmin/views.py)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from mentoradmin import views

ROOT = Path(__file__).resolve().parent.parent

FDEFS = {n: {"type": t} for n, t in {
    "name": "varchar", "mentorStatus": "enum", "mentorType": "enum", "acceptingNewClients": "bool",
    "maximumClientCapacity": "int", "mentorPauseStartDate": "date", "mentorPauseEndDate": "date",
    "cbmEmail": "varchar", "areaOfExpertise": "multiEnum", "industryExperience": "multiEnum",
    "mentorStartDate": "date", "ethicsAgreementAccepted": "bool", "termsAccepted": "bool",
    "mentorCodeAccepted": "bool", "trainingCompleted": "bool", "trainingCompletionDate": "date",
    "duesStatus": "enum", "duesRenewalDate": "date", "recordStatus": "enum", "publicProfile": "bool",
    "felonyConfiction": "bool", "aboutMentor": "wysiwyg", "totalLifetimeSessions": "int",
    "totalSessionsLast30Days": "int", "totalMentoringHours": "float", "departureDate": "date",
    "departureReason": "enum", "resumeUpload": "file", "backgroundCheckCompleted": "bool",
}.items()}


def _rec(**over):
    rec = {
        "id": "m1", "name": "Joe Mentor", "mentorStatus": "Active", "mentorType": "Mentor",
        "acceptingNewClients": True, "maximumClientCapacity": 3,
        "clientCounts": {"activeClients": 2, "maxCapacity": 3},
        "cbmEmail": "", "emailAddress": "joe@example.org", "phoneNumber": "2165550100",
        "addressStreet": "1 Main St", "addressCity": "Lakewood", "addressState": "OH", "addressPostalCode": "44107",
        "areaOfExpertise": ["Finance"], "industryExperience": [],
        "mentorStartDate": "2023-03-09", "ethicsAgreementAccepted": True, "termsAccepted": True,
        "mentorCodeAccepted": False, "trainingCompleted": True, "trainingCompletionDate": "2026-12-02",
        "duesStatus": "Unpaid", "recordStatus": "Incomplete", "publicProfile": False, "felonyConfiction": False,
        "aboutMentor": "<p>Retired <b>CFO</b></p>", "totalLifetimeSessions": 120, "totalSessionsLast30Days": 8,
        "totalMentoringHours": 210, "completeness": {"status": "Incomplete", "issues": ["no CBM email address"]},
        "createdAt": "2026-01-01 10:00:00", "createdByName": "Admin",
    }
    rec.update(over)
    return rec


def _items(p):
    return {i["name"]: i for g in p["groups"] for i in g["items"]}


def test_header_facts_status_and_alerts():
    p = views.build_view(_rec(), FDEFS, "m1")
    assert p["name"] == "Joe Mentor" and p["status"]["value"] == "Active"
    assert [f["value"] for f in p["facts"]] == ["Mentor", "2 of 3 clients", "Accepting new clients"]
    texts = ["".join(x for x in a["parts"] if isinstance(x, str)) for a in p["alerts"]]
    assert "Incomplete: no CBM email address" in texts and "Dues unpaid" in texts
    assert p["photo"] is None


def test_groups_follow_the_approved_order():
    p = views.build_view(_rec(), FDEFS, "m1")
    titles = [g["title"] for g in p["groups"]]
    assert titles[:3] == ["Mentor Status", "Expertise", "Joining and compliance"]
    # The contact details are in the header (Doug, 12-13-26), the address
    # under the personal email.
    head = [(i["name"], i["col"]) for i in p["header"]]
    assert head[:4] == [("cbmEmail", 1), ("emailAddress", 1), ("phoneNumber", 1), ("address", 2)]
    assert p["compact"] and p["headerTitles"] == {"3": "Personal interests"}
    assert titles[-1] == "Record" and p["groups"][-1]["muted"]
    # Departure and Application outcome are empty, so they do not appear.
    assert "Departure" not in titles and "Application outcome" not in titles


def test_always_and_filled_marks():
    p = views.build_view(_rec(cBirthday="1961-04-23", cSpouseName="Pat"), FDEFS, "m1")
    items = {**_items(p), **{i["name"]: i for i in p["header"]}}
    assert items["cBirthday"]["value"] == "April 23" and items["cSpouseName"]["value"] == "Pat"
    # An Active mentor with no chapter email: Always, flagged.
    assert items["cbmEmail"]["value"] is None and items["cbmEmail"]["attention"] == "Missing: chapter email"
    # Industry experience is Always: shown empty.
    assert items["industryExperience"]["always"] and items["industryExperience"]["value"] is None
    # Felony conviction shows only when yes.
    assert "felonyConfiction" not in items
    assert items["address"]["value"] == ["1 Main St", "Lakewood, OH 44107"]


def test_combined_lines():
    p = views.build_view(_rec(felonyConfiction=True), FDEFS, "m1")
    items = {**_items(p), **{i["name"]: i for i in p["header"]}}
    assert items["totalLifetimeSessions"]["value"]["parts"] == ["120 sessions, 8 in the last 30 days, 210 hours"]
    assert items["ethicsAgreementAccepted"]["value"]["parts"] == ["Mentor code pending"]
    assert items["ethicsAgreementAccepted"]["tone"] == "amber"
    assert items["trainingCompleted"]["value"]["parts"] == ["Completed ✓", " ", {"date": "2026-12-02"}]
    assert items["mentorStartDate"]["value"]["parts"] == [{"since": "2023-03-09"}]
    assert items["duesStatus"]["tone"] == "amber"
    paid = _items(views.build_view(_rec(duesStatus="Paid", duesPaymentDate="2026-07-15"), FDEFS, "m1"))
    assert paid["duesStatus"]["value"]["parts"][:3] == ["Paid", " ", {"date": "2026-07-15"}]
    assert items["felonyConfiction"]["value"] == "Yes"
    assert (items["activeClients"]["value"], items["maximumClientCapacity"]["value"]) == ("2", "3")
    assert items["aboutMentor"]["value"] == "Retired CFO"


def test_the_groups_doug_asked_for():
    """#173, 12-25-26: what each of the three groups holds, and where it stands."""
    more = {n: {"type": t} for n, t in {
        "mentorStatusNotes": "text", "lastClientAssignedDate": "date", "mentorBusinessStagePref": "multiEnum",
        "clientPreferences": "text", "preferredMeetingProvider": "enum", "zoomPersonalLink": "url"}.items()}
    rec = dict(mentorBusinessStagePref=["Growth"], preferredMeetingProvider="Zoom", zoomPersonalLink="https://z.example",
               mentorPauseStartDate="2026-12-01")
    p = views.build_view(_rec(**rec), {**FDEFS, **more}, "m1")
    groups = {g["title"]: [i["label"] for i in g["items"]] for g in p["groups"]}
    assert list(groups)[:2] == ["Mentor Status", "Client Preferences"] and list(groups)[-2:] == ["Mentor Settings", "Record"]
    assert groups["Mentor Status"] == ["Status", "Type", "Accepting new clients", "Active clients",
                                       "Max active clients", "Last client assigned", "Pause date", "Status notes"]
    assert groups["Client Preferences"] == ["Preferred stages", "Client preference notes"]
    assert groups["Mentor Settings"] == ["Meeting provider", "Zoom personal room"]
    assert groups["Record"][0] == "Sessions"
    none = _items(views.build_view(_rec(), {**FDEFS, **more}, "m1"))
    assert none["mentorPauseStartDate"]["value"] is None and "zoomPersonalLink" not in none
    # Not said is said; a member who does not mentor has no such group.
    assert _items(p)["clientPreferences"]["value"] is None
    member = views.build_view(_rec(mentorType="Member"), {**FDEFS, **more}, "m1")
    assert "Client Preferences" not in [g["title"] for g in member["groups"]]
    odd = _items(views.build_view(_rec(clientCounts={"maxCapacity": -1}), FDEFS, "m1"))
    assert (odd["activeClients"]["value"], odd["maximumClientCapacity"]["value"]) == ("Not counted", "No limit")


def test_a_current_pause_is_flagged(monkeypatch):
    monkeypatch.setattr(views, "_today", lambda: dt.date(2026, 12, 13))
    p = views.build_view(_rec(mentorPauseStartDate="2026-12-01", mentorPauseEndDate="2027-01-15"), FDEFS, "m1")
    assert any(a["parts"] == ["Paused until ", {"date": "2027-01-15"}] for a in p["alerts"])
    assert _items(p)["mentorPauseStartDate"]["value"]["parts"] == [{"date": "2026-12-01"}, " – ", {"date": "2027-01-15"}]
    only = [_items(views.build_view(_rec(**{k: "2027-01-15"}), FDEFS, "m1"))["mentorPauseStartDate"]["value"]["parts"]
            for k in ("mentorPauseStartDate", "mentorPauseEndDate")]
    assert only == [[{"date": "2027-01-15"}, " onwards"], ["Until ", {"date": "2027-01-15"}]]


def test_a_field_the_crm_lacks_is_not_shown():
    fdefs = {k: v for k, v in FDEFS.items() if k != "publicProfile"}
    assert "publicProfile" not in _items(views.build_view(_rec(), fdefs, "m1"))


def test_extras_are_feature_detected():
    got = views.extra_select({"mentorTitle": {}, "resumeUpload": {}, "profilePhoto": {}})
    assert "mentorTitle" in got and "resumeUploadId" in got and "profilePhotoId" in got
    assert "mentoringSkills" not in got and "createdByName" in got


def test_every_crm_field_is_placed_or_left_out():
    """The field check over the Association's mentor profile fields, as read 12-13-26."""
    from scripts.check_view_fields import unplaced
    crm = ["aboutMentor", "acceptingNewClients", "areaOfExpertise", "assignedUsers", "availableCapacity",
           "backgroundCheckCompleted", "backgroundCheckDate", "boardPosition", "cbmEmail", "contactCity",
           "contactPhone", "contactRecord", "contactStreet", "createdAt", "createdBy", "currentActiveClients",
           "declinedReason", "departureDate", "departureReason", "description", "duesPaymentDate",
           "duesRenewalDate", "duesStatus", "engagements1", "ethicsAgreementAcceptanceDateTime",
           "ethicsAgreementAccepted", "felonyConfiction", "fluentLanguages", "howDidYouHearAboutCBM",
           "industryExperience", "industrySector", "lastClientAssignedDate", "lastName", "maximumClientCapacity",
           "mentorBusinessStagePref", "mentorCodeAccepted", "mentorPauseEndDate", "mentorPauseStartDate",
           "mentorProfessionalBio", "mentorStartDate", "mentorStatus", "mentorStatusNotes", "mentorSummary",
           "mentorTitle", "mentorType", "mentoringFocusAreas", "mentoringSkills", "mentoringWhyInterested",
           "modifiedAt", "modifiedBy", "name", "onboardingNotes", "personalEmail", "postalCode",
           "preferredMeetingProvider", "profilePhoto", "publicProfile", "recordStatus", "rejectionReason",
           "resumeUpload", "teams", "termsAccepted", "totalLifetimeSessions", "totalMentoringHours",
           "totalSessionsLast30Days", "trainingCompleted", "trainingCompletionDate", "yearsOfExperience",
           "zoomPersonalLink"]
    fields = {n: {"type": "linkMultiple" if n in ("assignedUsers", "teams", "engagements1") else "varchar"} for n in crm}
    assert unplaced(fields, views.MENTOR_VIEW) == []


def test_the_page_uses_the_view_screen():
    app = (ROOT / "mentoradmin" / "frontend" / "app.js").read_text()
    for text in ("CBMView.render(panel, current.view, { onEdit: pilotOpen", 'dbtn.dataset.tab = "__details"',
                 'foot.appendChild($("saveBtn")); foot.appendChild(cancel);', "if (pilotPop) pilotAfterSave(Object.keys(changes), current);",
                 'bar.appendChild($("saveBtn"))'):
        assert text in app, text
    router = (ROOT / "mentoradmin" / "router.py").read_text()
    assert 'rec["view"] = await _mentor_view(client, mentor_id, rec)' in router
    assert '@router.get("/mentors/{mentor_id}/photo")' in router and '@router.get("/mentors/{mentor_id}/resume")' in router


def test_client_administration_pop_up_uses_the_same_screen():
    router = (ROOT / "assignments" / "router.py").read_text()
    assert '@router.get("/mentors/{mentor_id}/view")' in router
    assert 'mentor_views.load_view(client, mentor_id, rec, base="/assignments/api")' in router
    assert '@router.get("/mentors/{mentor_id}/photo")' in router and '@router.get("/mentors/{mentor_id}/resume")' in router
    app = (ROOT / "assignments" / "frontend" / "app.js").read_text()
    for text in ("if (mentorViewOn()) { await openMentorView(m); return; }", "Open in Mentor Administration",
                 "CBMView.render($(\"mentorDetailPanels\"), v, { extraActions: open });"):
        assert text in app, text
    css = (ROOT / "assignments" / "frontend" / "styles.css").read_text()
    assert ".mentor-detail-panels:has(> .cbm-view)" in css
    # Available Mentors: only the table scrolls (Doug, 12-13-26).
    assert "#mentorModal .modal__dialog > .mentor-tablewrap { flex: 1 1 auto; min-height: 0; overflow: auto; }" in css


def test_the_photo_and_resume_follow_the_calling_application():
    p = views.build_view(_rec(profilePhotoId="a1", resumeUploadId="f1", resumeUploadName="cv.pdf"),
                         {**FDEFS, "resumeUpload": {"type": "file"}}, "m1", base="/assignments/api")
    assert p["photo"] == "/assignments/api/mentors/m1/photo"
    assert _items(p)["resumeUpload"]["href"] == "/assignments/api/mentors/m1/resume"
