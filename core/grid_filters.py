"""The "Not set" choice of a grid's filter, on the server (#137, ruling FC4;
``prds/137-filter-consistency-plan.md``).

The shared toolbar (``frontend/shared/gridbar.js``) offers one more choice in
a list filter, "Not set", while some record's value for that filter is blank.
On a grid the server filters, the choice arrives as the one reserved value
:data:`NOT_SET`, alone or among the values of a several-value filter, and the
server turns it into an "is empty" condition for the chapter's system of
record. This module is the one place that knows the value and the conditions.

Behind the ``FILTER_FORMS`` switch: off, :func:`on` is false, the page never
sends the value, and a server that receives it by hand reads it as any other
value, so no "is empty" condition is ever sent.

The conditions are EspoCRM ``where`` items. They follow what
``campaigns/audience.py`` already sends for "is empty" (in use since 10-21-26):
an untyped several-value field is stored either as an empty list or as a list
holding one blank value, and a blank single value either as null or as an
empty text, so each condition asks for both.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

#: The reserved value of the "Not set" choice. The same text as
#: ``CBMGridBar.NOT_SET`` in ``frontend/shared/gridbar.js``; a test compares
#: the two. It is never a record's own value: a real choice named "Not set"
#: has the value ``Not set``.
NOT_SET = "__cbm_not_set__"


def on(settings: Optional[Any] = None) -> bool:
    """Whether "Not set" is read at all: the ``FILTER_FORMS`` switch."""
    if settings is None:
        from core.config import get_settings

        settings = get_settings()
    return bool(getattr(settings, "filter_forms", False))


def split(values: Iterable[Any]) -> tuple[list[Any], bool]:
    """The real values of a filter, and whether "Not set" is among them."""
    real: list[Any] = []
    blank = False
    for v in values:
        if v == NOT_SET:
            blank = True
        elif v not in (None, ""):
            real.append(v)
    return real, blank


def empty_value(attribute: str) -> dict[str, Any]:
    """A field holding one value (an enum, a text) is empty."""
    return {"type": "or", "value": [{"type": "isNull", "attribute": attribute},
                                    {"type": "equals", "attribute": attribute, "value": ""}]}


def empty_list(attribute: str) -> dict[str, Any]:
    """A field holding several values (a multiEnum, an array) is empty."""
    return {"type": "or", "value": [{"type": "arrayIsEmpty", "attribute": attribute},
                                    {"type": "arrayAnyOf", "attribute": attribute, "value": [""]}]}


def empty_link(attribute_id: str) -> dict[str, Any]:
    """A link to one record is not set: ``attribute_id`` is the link's id
    attribute, such as ``categoryId``."""
    return {"type": "isNull", "attribute": attribute_id}


def either(*conditions: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """One condition that holds when any of ``conditions`` does."""
    parts = [c for c in conditions if c]
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else {"type": "or", "value": parts}
