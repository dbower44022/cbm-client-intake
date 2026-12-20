"""Who sees a figure that names people (Doug's rulings 12-18-26, #133).

"Only the Analytics team and administrators see named rankings", and
"breakdowns by a name field follow the same rule". Two kinds of builder
metric put a person's or a record's name on every line:

- a ranking (the builder's ``rank`` measure, rulings RK1 to RK4), which
  always ranks by a link, so every line is a record's name;
- a breakdown (the builder's ``group_by``, one field or two) grouped by a
  field whose values can be a name.

This module is the ONE place that decides who may receive either, wherever
it is drawn: the Analytics application, the home page's Chapter Analytics
and My Analytics, a record's Analytics tab, a panel's download and its
drill-down.

Which grouping fields name people is read from the CRM's own field metadata
(``entityDefs.<Entity>.fields.<field>``, the dict, never its scalar ``type``
key: root ``CLAUDE.md``, the scalar metadata gotcha). A field whose values
are fixed by the CRM's definition never names anyone: an option list
(``enum``, ``multiEnum``), a yes-or-no (``bool``), a date and a number. Every
other type counts as naming, because its values are whatever was typed or
linked: a name or other text field (``varchar``, ``text``, ``personName``),
an email address, a phone number, a web address, a link to a record
(``link``, ``linkOne``, ``linkParent``, ``linkMultiple``), a field mirrored
from a linked record (``foreign``), and a record number
(``autoincrement``), which identifies one record. It fails closed: a field
the metadata does not describe (an ``…Name`` or ``…Id`` attribute, a field
since removed), a metadata read that fails, or no CRM to read counts as
naming.

``service.render_page`` leaves such a panel out for anyone else, so no name
reaches their browser in any answer, and ``router._drill_context`` refuses
the panel's records and download in the words it uses for a panel that is
not on the page. The panel is left out, not replaced by a line, exactly as a
panel whose Visible to leaves the member out (UI-38: a panel never shows an
empty box). A panel's Visible to cannot widen this: it only narrows. The
Analytics team and administrators are decided first, so their pages read no
metadata for this.

**A figure written in code declares what its lines name** (rulings AA3 and
AA7, 12-19-26, topic 124): ``MetricSpec.names``, one of
``registry.NAMES_KINDS``. A declaration is the whole answer for its figure;
with none, a code figure names nothing and a builder metric is judged by its
definition, as above. Who receives a declared figure:

- the Analytics team and CRM administrators, always;
- a figure that names mentors (``mentors``): also the teams in *Mentor
  Administration teams* (``MENTOR_ADMIN_ALLOWED_TEAMS``), "a ranking is shown
  to the team that administers what it ranks";
- one that names events (``events``): also the teams in *Event
  Administration teams* (``EVENTS_ALLOWED_TEAMS``);
- a work list (``work-list``), records waiting for work, which is not a
  ranking: whoever may see the page it is on;
- one that names people (``people``), or a value this module does not know:
  nobody else (fail closed), as ruling 133 has it.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from assignments.auth import is_member

from .registry import NAMES_EVENTS, NAMES_MENTORS, NAMES_NOTHING, NAMES_WORK_LIST

log = logging.getLogger(__name__)

#: The builder measure that ranks records by a link (``builder.AGG_KINDS``).
RANK = "rank"
#: The builder measure that counts records by one field, or by two.
GROUP_BY = "group_by"

#: Field types whose values never name a person or a record: option lists,
#: yes-or-no, dates and numbers. Every other type names (fail closed).
NOT_NAMING_TYPES = frozenset({
    "enum", "multiEnum", "bool",
    "date", "datetime", "datetimeOptional",
    "int", "float", "currency", "currencyConverted",
})


def _aggregation(spec: Optional[Any]) -> tuple[dict, dict]:
    """The builder row behind a metric and its aggregation; empty for a
    figure calculated in code, which is neither a ranking nor a breakdown."""
    if spec is None or not hasattr(spec, "drill_row"):
        return {}, {}
    row = spec.drill_row() or {}
    return row, ((row.get("definition") or {}).get("aggregation")) or {}


def is_ranking(spec: Optional[Any]) -> bool:
    """Whether a metric is a ranking, whose labels are records' names. Read
    from the builder definition behind it (a stored metric, or a built-in's
    ``builder_definition``)."""
    return _aggregation(spec)[1].get("kind") == RANK


async def field_names_people(espo: Any, entity: Optional[str], field: str) -> bool:
    """Whether grouping ``entity`` by ``field`` puts names on the lines.
    Read from the CRM's metadata; anything that cannot be read names."""
    if not entity or espo is None or not hasattr(espo, "metadata"):
        return True
    try:
        spec = await espo.metadata(f"entityDefs.{entity}.fields.{field}")
    except Exception as exc:  # noqa: BLE001 — fail closed, never fail the page
        log.warning("analytics: field metadata %s.%s unreadable, treated as naming: %s",
                    entity, field, exc)
        return True
    if not isinstance(spec, dict):
        return True
    return spec.get("type") not in NOT_NAMING_TYPES


def declared(spec: Optional[Any]) -> str:
    """What a metric declares its lines name (``MetricSpec.names``); empty
    when it declares nothing."""
    return str(getattr(spec, "names", NAMES_NOTHING) or NAMES_NOTHING)


async def names_people(spec: Optional[Any], espo: Any = None) -> bool:
    """Whether a metric's labels name people or records: a figure that
    declares it does (a work list included), a ranking, or a breakdown
    grouped (by either of its fields) by a field that names."""
    if declared(spec):
        return True
    row, agg = _aggregation(spec)
    kind = agg.get("kind")
    if kind == RANK:
        return True
    if kind != GROUP_BY:
        return False
    entity = row.get("entity")
    for field in (agg.get("field"), agg.get("field2")):
        if field and await field_names_people(espo, entity, str(field)):
            return True
    return False


def may_see_named(user: dict, settings: Any) -> bool:
    """The Analytics team (either setting that names it) and CRM
    administrators. ``is_member`` lets an administrator through."""
    teams = list(settings.analytics_view_allowed_teams_list) + list(
        settings.analytics_admin_allowed_teams_list)
    return is_member(user, teams)


async def withheld(user: dict, settings: Any, spec: Optional[Any], espo: Any = None) -> bool:
    """True when this member must not receive this metric's figures.
    ``espo`` reads the grouping field's type; without it a breakdown is
    withheld from anyone outside the Analytics team (fail closed)."""
    if may_see_named(user, settings):
        return False
    kind = declared(spec)
    if kind == NAMES_WORK_LIST:
        # Records waiting for work are not a ranking (AA7): the page's own
        # gate and the panel's Visible to decide, as for any panel.
        return False
    if kind == NAMES_MENTORS:
        return not is_member(user, list(settings.mentor_admin_allowed_teams_list))
    if kind == NAMES_EVENTS:
        return not is_member(user, list(settings.events_allowed_teams_list))
    if kind:
        # ``people``, or a declaration this module does not know: fail closed.
        return True
    return await names_people(spec, espo)
