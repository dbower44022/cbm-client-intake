"""Which social media platform a post report names (rulings AP1 to AP7, Doug
12-13-26), and the ZIP code of every other report (ruling AP8, same day).

A report of the activity ``cfg.PLATFORM_ACTIVITY`` carries the platforms the
member ticked, in ``CAmbassadorActivity.socialPlatforms`` (a multi-value
list), and the wording typed beside *Other*, in ``socialPlatformOther``.

**Dark until the CRM has both fields.** :func:`options` reads the record
type's field definitions from the CRM's metadata; the options it returns are
the CRM's own, in the CRM's order, so the CRM stays the source of truth. A
CRM without the fields answers nothing, and every caller then behaves as it
did before the fields existed.

**A value outside the CRM's options is dropped, never sent**: EspoCRM refuses
a create or an update carrying an unknown multi-value option outright, so
one stale value would lose the whole report (the project's rule for list
drift, ``core/enum_filter``). A post report still needs one platform the CRM
knows, so a report whose every value was dropped is refused in the same
words as one with nothing ticked.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, NamedTuple

from . import config as cfg

_ZIP = re.compile(r"^\d{5}(-\d{4})?$")


class Detected(NamedTuple):
    """What this CRM's Ambassador Activity record type holds."""
    platforms: list[str]   # the CRM's own options; empty when the fields are absent
    zip: bool              # whether the ZIP code field exists
    #: The event and story answers this CRM can keep, each with its limit
    #: (0 where it has none), and the story's agreement choices (forms.py).
    answers: dict[str, int] = {}
    consent: tuple[str, ...] = ()


NOTHING = Detected([], False)


async def detect(client: Any, *, strict: bool = False) -> Detected:
    """One metadata read for every such field. ``strict`` lets a failed read
    raise, for a save: reading a failure as "no such field" would drop what
    the member entered. A key the CRM lacks answers an empty body, which
    ``EspoClient.metadata`` reads as None: absent, never an error."""
    if client is None:
        return NOTHING
    try:
        fields = await client.metadata(f"entityDefs.{cfg.ACTIVITY}.fields")
    except Exception:  # noqa: BLE001 — a display read: absent reads as absent
        if strict:
            raise
        return NOTHING
    if not isinstance(fields, dict):
        return NOTHING
    from . import forms

    answers, consent = forms.of_fields(fields)
    return Detected(_options(fields), isinstance(fields.get(cfg.ZIP_FIELD), dict), answers, consent)


async def options(client: Any, *, strict: bool = False) -> list[str]:
    """The CRM's platform options, or ``[]`` when this CRM does not have the
    two platform fields."""
    return (await detect(client, strict=strict)).platforms


def _options(fields: dict[str, Any]) -> list[str]:
    field = fields.get(cfg.PLATFORMS_FIELD)
    if not isinstance(field, dict) or field.get("type") != "multiEnum":
        return []
    if not isinstance(fields.get(cfg.PLATFORM_OTHER_FIELD), dict):
        return []
    found = field.get("options")
    if not isinstance(found, list):
        return []
    return [o for o in found if isinstance(o, str) and o.strip()]


def chosen(values: Iterable[Any] | None, known: list[str]) -> list[str]:
    """The ticked platforms the CRM knows, in the CRM's order."""
    ticked = {str(v).strip() for v in (values or []) if isinstance(v, str)}
    return [o for o in known if o in ticked]


def clean(values: Iterable[Any] | None, other: Any, known: list[str]
          ) -> tuple[list[str], str, str]:
    """``(platforms, other wording, problem)``: the problem is the plain
    message to show, or empty when the answer is complete (ruling AP3)."""
    picked = chosen(values, known)
    if not picked:
        return [], "", cfg.PLATFORM_MISSING
    if cfg.PLATFORM_OTHER not in picked:
        return picked, "", ""
    words = (other if isinstance(other, str) else "").strip()[:cfg.PLATFORM_OTHER_MAX]
    if not words:
        return picked, "", cfg.PLATFORM_OTHER_MISSING
    return picked, words, ""


def of_row(row: dict[str, Any]) -> tuple[list[str], str]:
    """A CRM row's platforms and Other wording, for a list or a detail."""
    got = row.get(cfg.PLATFORMS_FIELD)
    return ([v for v in got if isinstance(v, str)] if isinstance(got, list) else [],
            row.get(cfg.PLATFORM_OTHER_FIELD) or "")


# --- the ZIP code (ruling AP8) ------------------------------------------------------

def clean_zip(value: Any) -> tuple[str, str]:
    """``(ZIP code, problem)``. Empty is allowed: the box is optional. The
    two accepted forms are five digits, and five digits, a hyphen and four."""
    text = (value if isinstance(value, str) else "").strip()
    if not text:
        return "", ""
    if not _ZIP.match(text):
        return "", cfg.ZIP_INVALID
    return text, ""


def takes_zip(activity: str) -> bool:
    return activity in cfg.ZIP_LABELS
