"""How courses are declared (prds/training-center-grid-plan.md § 5.5, rulings
TCG6 and TCG7, decision 7): over every folder under ``training/``.

1. Every course has a non-empty ``summary:``.
2. Every course has a ``teams:`` line.
3. No mismatch: each named team opens at least one of the course's
   applications by the default team settings (``portal.router.route_teams``);
   an application for administrators only counts as opened by the *CRM
   administrators* group.
4. Every folder under ``training/`` holds a ``course.yaml``, apart from the
   folders listed below as not courses.

A chapter that renames a team in its settings can still make a mismatch these
tests cannot see; access still follows the applications (TR2).
"""
from __future__ import annotations

import pathlib

import yaml

from core.config import Settings
from courses.catalog import TRAINING_DIR, discover
from courses.service import ADMIN_GROUP
from portal.router import ROUTE_TEAM_SETTINGS, route_teams

#: Folders under training/ that are not courses, each with its reason.
NOT_COURSES = {
    "prompts": "kickoff prompts for writing courses",
}

#: Folders awaiting Doug's answer at stop 1 of the grid plan (decision 7):
#: each becomes a served course or moves out of training/. Empty this set
#: when the answer is applied; never add a folder to it.
AWAITING_STOP_1 = {
    "chapter-news-course",
    "events-marketing-manager",
}


def _course_folders() -> list[pathlib.Path]:
    return sorted(p for p in TRAINING_DIR.iterdir()
                  if p.is_dir() and not p.name.startswith((".", "__")))


def _metas() -> dict[str, dict]:
    out = {}
    for folder in _course_folders():
        meta_path = folder / "course.yaml"
        if meta_path.is_file():
            out[folder.name] = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
    return out


def test_every_folder_is_a_course_or_listed_as_not_one():
    missing = [f.name for f in _course_folders() if not (f / "course.yaml").is_file()
               and f.name not in NOT_COURSES and f.name not in AWAITING_STOP_1]
    assert not missing, (f"{missing} under training/ hold no course.yaml: make each a served "
                         "course or move it out of training/ (decision 7)")


def test_the_not_courses_lists_name_real_folders_that_are_not_courses():
    names = {f.name for f in _course_folders()}
    for name in NOT_COURSES.keys() | AWAITING_STOP_1:
        assert name in names, f"{name} is listed but is not a folder under training/"
        assert not (TRAINING_DIR / name / "course.yaml").is_file(), f"{name} is a course now"


def test_every_course_yaml_is_served():
    """A course.yaml the catalog refuses (a missing line, a bad id) fails here
    rather than vanishing from the Training center with only a log line."""
    served = {c.markdown.parent.name for c in discover().values()}
    assert set(_metas()) == served, f"not served: {sorted(set(_metas()) - served)}"


def test_every_course_has_a_summary():
    for folder, meta in _metas().items():
        summary = " ".join(str(meta.get("summary") or "").split())
        assert summary, f"training/{folder}/course.yaml has no summary: line (TCG7)"
        assert len(summary) <= 300, f"training/{folder}: the summary is one or two sentences"


def test_every_course_has_a_teams_line():
    for folder, meta in _metas().items():
        assert meta.get("teams"), f"training/{folder}/course.yaml has no teams: line (TCG6)"


def _openers(route: str, settings: Settings) -> set[str]:
    if route not in ROUTE_TEAM_SETTINGS:
        return set()
    return set(route_teams(route, settings)) or {ADMIN_GROUP}


def test_no_team_is_a_mismatch():
    settings = Settings()
    for course in discover().values():
        opened = set().union(*(_openers(r, settings) for r in course.applications))
        for team in course.teams:
            assert team in opened, (
                f"{course.id} names {team!r}, which opens none of {list(course.applications)} "
                f"by the default settings: its members could not take the course (TCG6)")


def test_the_admin_group_counts_only_for_an_application_with_no_team_gate():
    settings = Settings()
    assert _openers("users", settings) == {ADMIN_GROUP}
    assert ADMIN_GROUP not in _openers("servers", settings)
    assert _openers("no-such-application", settings) == set()
