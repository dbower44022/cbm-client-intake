"""The mentor profile type rename, Volunteer to Member (Doug, 12-05-26)."""
from scripts.migrate_mentor_type_member import renamed_definition

FIELD = {
    "name": "mentorType", "isCustom": True, "type": "enum", "default": "Mentor",
    "options": ["", "Mentor", "Co-Mentor Only", "Subject Matter Expert", "Presenter",
                "Volunteer", "Other"],
    "style": {"": None, "Mentor": None, "Volunteer": None, "Other": None},
    "audited": True,
}


def test_member_takes_volunteers_place_and_nothing_else_moves():
    body = renamed_definition(FIELD)
    assert body["options"] == ["", "Mentor", "Co-Mentor Only", "Subject Matter Expert",
                               "Presenter", "Member", "Other"]
    assert "Volunteer" not in body["style"] and "Member" in body["style"]
    assert body["default"] == "Mentor" and body["audited"] is True
    assert "name" not in body and "isCustom" not in body


def test_already_renamed_is_nothing_to_do():
    done = dict(FIELD, options=["", "Mentor", "Member", "Other"])
    assert renamed_definition(done) is None


def test_both_present_drops_volunteer_only():
    both = dict(FIELD, options=["", "Mentor", "Volunteer", "Member"])
    assert renamed_definition(both)["options"] == ["", "Mentor", "Member"]


def test_a_translated_label_follows_the_rename():
    labelled = dict(FIELD, translatedOptions={"Volunteer": "Volunteer", "Mentor": "Mentor"})
    out = renamed_definition(labelled)["translatedOptions"]
    assert out == {"Mentor": "Mentor", "Member": "Member"}
