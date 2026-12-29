"""The one way the application writes a CSV line: text is written as text.

Every export goes through :func:`line`. A text cell a spreadsheet program
would otherwise read as something to work out is written with a leading
apostrophe, so it shows as the text it is. Numbers, dates and telephone
numbers are written as they are stored, because staff paste them elsewhere.

``frontend/shared/csvsafe.js`` is the same rule for the files a page builds
itself; the two are kept alike by ``tests/test_csv_safe.py``, which also fails
on an export that does not use them.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Any, Iterable

#: Blank and invisible characters a spreadsheet may skip before the text.
_LEAD = re.compile("[\x00-\x20\x7f-\xa0\u1680\u2000-\u200f\u2028-\u202f\u205f-\u2064\u3000\ufeff]*")
#: The four signs, and their full-width forms.
_SIGNS = "=+-@\uff1d\uff0b\uff0d\uff20"
#: -5, +5, -1234.50, -1,234.50
_NUMBER = re.compile(r"[+-](?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?")
#: +12165550123, +1 216 555 0123, +1 (216) 555-0123. A number written with
#: hyphens alone (+1-216-555-0123) is left out on purpose: a spreadsheet does
#: the subtraction and the number is lost.
_PHONE = re.compile(r"\+(?:[0-9]{7,15}"
                    r"|[0-9]{1,3}(?: [0-9]{2,4}){2,4}"
                    r"|[0-9]{1,3} ?\([0-9]{2,4}\) ?[0-9]{3,4}[ -]?[0-9]{3,4})")


def cell(value: Any) -> Any:
    """``value`` as an export holds it: None as an empty cell, text that
    needs it with a leading apostrophe, anything else unchanged."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set, dict)):
        value = str(value)
    if not isinstance(value, str):
        return value
    lead = _LEAD.match(value).group()
    text = value[len(lead):]
    if "\t" in lead or "\r" in lead:
        return "'" + value
    if text[:1] and text[0] in _SIGNS:
        body = text.rstrip(" ")
        if not (_NUMBER.fullmatch(body) or _PHONE.fullmatch(body)):
            return "'" + value
    return value


def line(values: Iterable[Any]) -> str:
    """One CSV line, its line ending included."""
    buf = io.StringIO()
    csv.writer(buf).writerow([cell(v) for v in values])
    return buf.getvalue()
