"""scripts/add_training_signin.py: one role changes, every other survives."""
from __future__ import annotations

import pytest

from scripts.add_training_signin import changed_value
from courses.render import parse_signins

CURRENT = "Client Administration | ca | p1; Mentor | m | p2; Ambassador program team | a | p3"


def test_a_new_role_is_added_and_the_others_kept():
    new, action = changed_value(CURRENT, "Marketing Admin", "mark", "pw")
    assert action == "added"
    got = parse_signins(new)
    assert set(got) == {"client administration", "mentor", "ambassador program team", "marketing admin"}
    assert got["marketing admin"][1:] == ("mark", "pw")
    assert got["mentor"][1:] == ("m", "p2")


def test_an_existing_role_is_replaced_whatever_its_spelling():
    new, action = changed_value(CURRENT, "mentor", "m2", "new")
    assert action == "replaced"
    got = parse_signins(new)
    assert len(got) == 3 and got["mentor"][1:] == ("m2", "new")


def test_an_empty_setting_gets_its_first_role():
    new, action = changed_value("", "Marketing Admin", "mark", "pw")
    assert action == "added" and list(parse_signins(new)) == ["marketing admin"]


@pytest.mark.parametrize("bad", ["has;semicolon", "has|bar"])
def test_a_password_that_would_break_the_line_is_refused(bad):
    with pytest.raises(ValueError):
        changed_value(CURRENT, "Marketing Admin", "mark", bad)
