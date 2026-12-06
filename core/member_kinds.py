"""Which mentor profiles are mentors (Doug's rulings 12-05-26, `OPEN-ITEMS.md` #102).

The mentor profile (``CMentorProfile``) is every chapter member's record, not
only every mentor's. A member who does not mentor is a profile typed
**Member** (``mentorType``). A member uses the applications like anyone else,
so member-facing places keep them: Mentor Administration, My Mentor Profile,
the directory's people pages, birthdays, events, courses, email, documents,
Partner and Funder managers. **A member is never offered or counted as a
mentor**: the screens that do mentoring go through this module.

Those screens: Client Administration (the Assign list, Available Mentors when
opened from an engagement, Assign and Reassign; Available Mentors opened from
Review Mentors shows members, Doug 12-05-26), the mentor match, Add Co-Mentors, the public website's mentor
pages, the client intake form's requested mentor, Analytics (Active Mentors,
every builder metric on mentor profiles, rankings and co-mentor credit) and
the mentor directory's availability card. The directory's Mentors grid lists
members too, under All types and Member (Doug, 12-06-26).

``tests/test_member_kinds.py`` lists those modules and fails when one stops
using this module. A blank type counts as Mentor, the field's default, so no
existing mentor disappears.
"""

from __future__ import annotations

from typing import Any, Iterable

MEMBER_TYPE = "Member"
FIELD = "mentorType"


def is_member(profile: dict[str, Any] | None) -> bool:
    """True for a member who does not mentor."""
    return bool(profile) and (profile.get(FIELD) or "") == MEMBER_TYPE


def is_mentoring_profile(profile: dict[str, Any] | None) -> bool:
    """True for a profile a mentoring screen may offer or count."""
    return bool(profile) and not is_member(profile)


def mentoring_only(profiles: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The profiles that are mentors, members left out. The rows must carry
    ``mentorType``: select it."""
    return [p for p in profiles if not is_member(p)]


def where_mentoring_profile() -> dict[str, Any]:
    """A CRM ``where`` item that leaves members out.

    ``notEquals`` alone would also drop every profile whose type is empty
    (SQL compares NULL as unknown), so empty types are kept explicitly."""
    return {"type": "or", "value": [
        {"type": "notEquals", "attribute": FIELD, "value": MEMBER_TYPE},
        {"type": "isNull", "attribute": FIELD},
    ]}


def where_members() -> dict[str, Any]:
    """A CRM ``where`` item that selects members only (to drop their ids)."""
    return {"type": "equals", "attribute": FIELD, "value": MEMBER_TYPE}


def refusal(name: str | None) -> str:
    """The words a mentoring action uses to refuse a member."""
    who = name or "This person"
    return (f"{who} is a member, not a mentor (their mentor profile's Type is Member). "
            "Change the Type in Mentor Administration first if they are to mentor.")
