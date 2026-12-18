"""Who sees a ranking that names people (Doug's ruling 12-18-26, #133).

"Only the Analytics team and administrators see named rankings." A ranking
(the builder's ``rank`` measure, rulings RK1 to RK4) always ranks by a link,
so every line of it is a record's name: a mentor, a partner, a company. This
module is the ONE place that decides who may receive one, wherever it is
drawn: the Analytics application, the home page's Chapter Analytics and My
Analytics, a record's Analytics tab, a panel's download and its drill-down.

``service.render_page`` leaves such a panel out for anyone else, so no name
reaches their browser in any answer, and ``router._drill_context`` refuses
the panel's records and download in the words it uses for a panel that is
not on the page. The panel is left out, not replaced by a line, exactly as a
panel whose Visible to leaves the member out (UI-38: a panel never shows an
empty box). A panel's Visible to cannot widen this: it only narrows.
"""
from __future__ import annotations

from typing import Any, Optional

from assignments.auth import is_member

#: The builder measure that ranks records by a link (``builder.AGG_KINDS``).
RANK = "rank"


def names_people(spec: Optional[Any]) -> bool:
    """Whether a metric is a ranking, whose labels are records' names. Read
    from the builder definition behind it (a stored metric, or a built-in's
    ``builder_definition``); a figure calculated in code is not a ranking."""
    if spec is None or not hasattr(spec, "drill_row"):
        return False
    row = spec.drill_row() or {}
    agg = ((row.get("definition") or {}).get("aggregation")) or {}
    return agg.get("kind") == RANK


def may_see_named(user: dict, settings: Any) -> bool:
    """The Analytics team (either setting that names it) and CRM
    administrators. ``is_member`` lets an administrator through."""
    teams = list(settings.analytics_view_allowed_teams_list) + list(
        settings.analytics_admin_allowed_teams_list)
    return is_member(user, teams)


def withheld(user: dict, settings: Any, spec: Optional[Any]) -> bool:
    """True when this member must not receive this metric's figures."""
    return names_people(spec) and not may_see_named(user, settings)
