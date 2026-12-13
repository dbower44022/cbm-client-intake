"""The central API's contract with chapters (prds/central-services-plan.md CS2,
CS4). The rule it encodes is written out in ``central/CLAUDE.md``, § "How the
API is versioned"; ``tests/test_central_contract.py`` holds this module, and
the endpoints, to it against the frozen record ``tests/fixtures/central_api_v1.json``.

In short: the major version is in the path (``/central/api/v1/…``); inside a
major only additions are made; the central system ignores what it does not
know and supplies a default for what an older chapter does not send; an
answer field is retired only through :data:`RETIRED`, never by deletion.
"""

from __future__ import annotations

#: The majors this central system serves, each at /central/api/v<major>/.
MAJORS: tuple[int, ...] = (1,)
#: The newest version served: major.minor. The minor counts additions.
API_VERSION = "1.0"
PREFIX = "/central/api/v1"

#: The headers every chapter request carries (the handshake). Each is optional
#: to the central system: an older chapter that does not send one is still served.
HEADER_VERSION = "X-CBM-Version"
HEADER_RELEASE = "X-CBM-Release-Tag"
HEADER_API = "X-CBM-Central-API"
HEADERS: tuple[str, ...] = (HEADER_VERSION, HEADER_RELEASE, HEADER_API)

#: Every endpoint chapters call. ``requires``: body fields a request must carry
#: (never grows inside a major). ``optional``: body fields it may carry.
#: ``answers``: fields every answer carries (never shrinks inside a major,
#: except through RETIRED). A dotted name is a field inside an object.
ENDPOINTS: dict[str, dict] = {
    "enroll": {
        "method": "POST", "path": PREFIX + "/enroll",
        "requires": ("code",),
        "optional": (),
        "answers": ("apiVersion", "majors", "token", "chapter", "chapter.name",
                    "chapter.abbreviation", "chapter.shortName", "chapter.status", "heardAt"),
    },
    "handshake": {
        "method": "POST", "path": PREFIX + "/handshake",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "chapter", "chapter.name", "chapter.abbreviation",
                    "chapter.shortName", "chapter.status", "heardAt"),
    },
}

#: Answer fields retired inside major 1: name -> (endpoint, the version of
#: this application that stopped reading it on the chapter side). The central
#: system keeps sending a retired field until every enrolled chapter reports
#: that version or later; then a later release may stop sending it and record
#: it here as gone. Empty: nothing retired yet.
RETIRED: dict[str, tuple[str, str]] = {}


def parse(version: str) -> tuple[int, int]:
    """``"1.4"`` -> (1, 4). A missing or unreadable version is 1.0: the first
    chapters sent no header, and they speak 1.0."""
    try:
        major, _, minor = str(version or "").strip().partition(".")
        return int(major), int(minor or 0)
    except ValueError:
        return 1, 0


def relation(chapter_version: str) -> str:
    """Where a chapter's API version stands against this central system:
    ``same``, ``behind`` or ``ahead`` (a later minor of a served major), or
    ``unserved`` (a major this central system does not serve)."""
    major, minor = parse(chapter_version)
    ours_major, ours_minor = parse(API_VERSION)
    if major not in MAJORS:
        return "unserved"
    if major < ours_major or (major == ours_major and minor < ours_minor):
        return "behind"
    if major == ours_major and minor > ours_minor:
        return "ahead"
    return "same"
