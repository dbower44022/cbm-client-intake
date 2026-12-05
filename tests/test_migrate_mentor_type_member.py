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


def test_labels_from_the_translations_follow_the_rename():
    labels = {"": "", "Mentor": "Mentor", "Volunteer": "Volunteer", "Other": "Other"}
    out = renamed_definition(FIELD, labels=labels)["translatedOptions"]
    assert "Volunteer" not in out and out["Member"] == "Member" and out["Mentor"] == "Mentor"


def test_options_done_but_member_label_missing_still_writes():
    done = dict(FIELD, options=["", "Mentor", "Member", "Other"])
    labels = {"": "", "Mentor": "Mentor", "Volunteer": "Volunteer", "Other": "Other"}
    body = renamed_definition(done, labels=labels)
    assert body["options"] == ["", "Mentor", "Member", "Other"]
    assert "Volunteer" not in body["translatedOptions"] and "Member" in body["translatedOptions"]
    tidy = {"": "", "Mentor": "Mentor", "Member": "Member", "Other": "Other"}
    assert renamed_definition(done, labels=tidy) is None
    # EspoCRM never drops a label, so a leftover Volunteer label is not a write.
    assert renamed_definition(done, labels=dict(tidy, Volunteer="Volunteer")) is None
