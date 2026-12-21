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
#: 1.1 (phase 2): the sign-in hand-off, ``handoff``.
#: 1.2 (phase 3): a report, ``report``.
#: 1.3 (phase 4): what phase 5's *My reports* reads and writes: a person's own
#: reports, the triaged summaries, a reply, and "the reporter has seen it".
#: 1.4 (phase 5): following and support (``report_follow``, ``reports_following``);
#: ``following`` and ``supporting`` on each summary, ``milestone`` and
#: ``updatedAt`` on each of a person's own reports.
#: 1.5 (prds/145-course-editor-plan.md D12): the published courses
#: (``courses_version``, ``courses``, ``course_picture``), answered only while
#: ``CENTRAL_COURSES`` is on (404 otherwise, as for a central system that is off).
#: 1.6 (prds/132-release-notes-plan.md, task 1, RN4): the published release
#: notes (``release_notes``), answered only while ``CENTRAL_RELEASE_NOTES`` is on.
API_VERSION = "1.6"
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
    # Added in 1.1 (phase 2, CS7): a one-time ticket that signs one of the
    # chapter's people in to the central screens. ``userId`` is the chapter's
    # internal user id, never the user name.
    "handoff": {
        "method": "POST", "path": PREFIX + "/handoff",
        "requires": ("userId",),
        "optional": ("userName", "name", "email"),
        "answers": ("apiVersion", "majors", "ticket", "url", "expiresAt"),
        "since": "1.1",
    },
    # Added in 1.2 (phase 3, CS10, CS20): one report, delivered by the
    # chapter's worker. ``reportId`` is the chapter's own id for it, so a
    # report delivered twice is stored once. ``screenshot`` is a data address
    # (``data:image/png;base64,…`` or JPEG). ``context`` is an object: the
    # application, page address, record id, version, release tag, browser and
    # the browser's recent failures; ``reporter`` names the person by the
    # chapter's internal user id.
    "report": {
        "method": "POST", "path": PREFIX + "/reports",
        "requires": ("reportId", "kind", "title", "reporter.userId"),
        "optional": ("trying", "happened", "expected", "urgency", "filedAt", "context",
                     "reporter.userName", "reporter.name", "reporter.email", "screenshot"),
        "answers": ("apiVersion", "majors", "reportId", "reference", "receivedAt"),
        "since": "1.2",
    },
    # Added in 1.3 (phase 4, CS13, CS18, CS19): for phase 5's *My reports*.
    # Each names the person by the chapter's internal user id; the central
    # system shows them only what ``reports.can_see`` or the summary rule
    # (``triage.summarised``) allows, and never an internal note.
    "reports_mine": {
        "method": "POST", "path": PREFIX + "/reports/mine",
        "requires": ("userId",),
        "optional": (),
        "answers": ("apiVersion", "majors", "reports"),
        "since": "1.3",
    },
    "report_summaries": {
        "method": "POST", "path": PREFIX + "/reports/summaries",
        "requires": ("userId",),
        "optional": (),
        "answers": ("apiVersion", "majors", "reports"),
        "since": "1.3",
    },
    "report_reply": {
        "method": "POST", "path": PREFIX + "/reports/{report_id}/reply",
        "requires": ("userId", "text"),
        "optional": (),
        "answers": ("apiVersion", "majors", "report"),
        "since": "1.3",
    },
    "report_seen": {
        "method": "POST", "path": PREFIX + "/reports/{report_id}/seen",
        "requires": ("userId",),
        "optional": (),
        "answers": ("apiVersion", "majors", "report"),
        "since": "1.3",
    },
    # Added in 1.4 (phase 5, CS19): follow a triaged report, support it, or
    # stop; and the reports a person follows. A member is told only of their
    # own following, never a count (stop 5a, decision 1).
    "report_follow": {
        "method": "POST", "path": PREFIX + "/reports/{report_id}/follow",
        "requires": ("userId",),
        "optional": ("following", "supporting"),
        "answers": ("apiVersion", "majors", "report"),
        "since": "1.4",
    },
    "reports_following": {
        "method": "POST", "path": PREFIX + "/reports/following",
        "requires": ("userId",),
        "optional": (),
        "answers": ("apiVersion", "majors", "reports"),
        "since": "1.4",
    },
    # Added in 1.5 (prds/145-course-editor-plan.md D9, D12): the courses the
    # central system holds. ``courses_version`` is what a chapter's check-in
    # asks; it fetches ``courses`` only when ``version`` changed, then each
    # picture it does not hold by its digest. A chapter that finds no 1.5, or
    # a 404 (``CENTRAL_COURSES`` off), keeps serving its repository copy.
    "courses_version": {
        "method": "POST", "path": PREFIX + "/courses/version",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "version", "count"),
        "since": "1.5",
    },
    "courses": {
        "method": "POST", "path": PREFIX + "/courses",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "version", "courses"),
        "since": "1.5",
    },
    "course_picture": {
        "method": "POST", "path": PREFIX + "/courses/pictures/{digest}",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "picture", "picture.digest", "picture.contentType",
                    "picture.data"),
        "since": "1.5",
    },
    # Added in 1.6 (prds/132-release-notes-plan.md, task 1, RN4): every
    # published release note, executive and technical, with its Markdown. The
    # chapter's own server decides which a member may read (task 3); a chapter
    # that finds no 1.6, or a 404 (``CENTRAL_RELEASE_NOTES`` off), shows none.
    "release_notes": {
        "method": "POST", "path": PREFIX + "/release-notes",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "notes"),
        "since": "1.6",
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


def offers(central_version: str, endpoint: str) -> bool:
    """Whether a central system answering at ``central_version`` serves
    ``endpoint``: the chapter's side asks before using anything added after
    1.0, and keeps the feature dark while the central system is older (rule 4).
    An empty version is a central system not heard from yet: it offers nothing
    new."""
    if not str(central_version or "").strip():
        return False
    major, minor = parse(central_version)
    since = parse(ENDPOINTS[endpoint].get("since", "1.0"))
    return major in MAJORS and (major, minor) >= since
