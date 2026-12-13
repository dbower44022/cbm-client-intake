"""A refusal names the team once (seen on screen 12-11-26: "requires the
Partner Management Team team")."""

from pathlib import Path

from assignments.auth import team_requirement

ROOT = Path(__file__).resolve().parents[1]


def test_team_named_once():
    assert team_requirement(["Partner Management Team"]) == "the Partner Management Team"
    assert team_requirement(["Mentor"]) == "the Mentor team"
    assert team_requirement([]) == "an administrator's account"
    assert team_requirement(["A Team", "B Team"]) == "the A Team or the B Team"


def test_no_router_writes_team_team():
    for p in ROOT.glob("*/router.py"):
        assert "or 'admin'} team)" not in p.read_text(), p
