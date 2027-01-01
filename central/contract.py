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
#: 1.7 (prds/158-resources-design-plan.md, task 3): Resources, every endpoint of
#: the whole plan, answered only while ``CENTRAL_RESOURCES`` is on.
#: 1.8 (prds/179-review-email-templates-plan.md, task 4): the shared email
#: templates, answered only while ``CENTRAL_TEMPLATES`` is on.
API_VERSION = "1.8"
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
def _resources(path: str, requires: tuple[str, ...], optional: tuple[str, ...],
               answers: tuple[str, ...], sometimes: tuple[str, ...] = ()) -> dict:
    """An endpoint of Resources, added in 1.7. ``sometimes`` names fields that
    an answer carries only at times; a chapter never waits for one."""
    return {"method": "POST", "path": f"{PREFIX}/resources{path}", "requires": requires,
            "optional": optional, "answers": ("apiVersion", "majors", *answers),
            "sometimes": sometimes, "since": "1.7"}


#: What the chapter tells its own administrators, the first time in a month that
#: 80 percent of its limit is spent (RD7): ``month``, ``limit`` and ``spent``.
_WARNING = ("chapterWarning",)


#: Who is asking (#158). ``kind`` is member, client or public. A member is named
#: by the chapter's internal user id, and ``committee`` says that they are in
#: the chapter's resources committee, which only the chapter can check. A client
#: is named by ``linkHash``, the SHA-256 of their link's token, and by nothing
#: else. **A client's name is never sent.**
_PERSON = ("person.kind",)
_PERSON_MAY = ("person.userId", "person.name", "person.committee", "person.linkHash")
_MEMBER = ("person.kind", "person.userId")
_MEMBER_MAY = ("person.name", "person.committee")
_COMMITTEE = ("person.kind", "person.userId", "person.committee")
_NAME = ("person.name",)
_R = "/{resource_id}"
_V = "/{resource_id}/versions/{version_id}"
_CARD = ("resource", "resource.id", "resource.title", "resource.status", "resource.versions")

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
    # Added in 1.7 (prds/158-resources-design-plan.md, task 3): Resources. What
    # each does is in ``central/resources/router.py``. Every endpoint of the
    # whole plan is declared here at once. ``resource_ask`` and the draft of
    # ``resource_summary`` ask Claude: only with an AI key and within the
    # chapter's limit; otherwise the answer's ``message`` says why not. A chapter
    # that finds no 1.7, or a 404 (``CENTRAL_RESOURCES`` off), shows no resources.
    #
    # For everyone: what ``central.resources.service.visible`` allows.
    "resources": _resources("", _PERSON, _PERSON_MAY + ("words", "categoryId", "audience", "scope"),
                            ("resources",)),
    "resource_categories": _resources("/categories", (), (), ("categories",)),
    "resource": _resources(_R, _PERSON, _PERSON_MAY, (
        "resource", "resource.id", "resource.title", "resource.description", "resource.category",
        "resource.audience", "resource.owner", "resource.listed", "resource.rating.average",
        "resource.rating.count", "resource.type", "resource.version", "resource.summary",
        "resource.yourStars", "resource.yourFlags", "resource.versions")),
    # ``version`` (a member only) is an earlier version's number; ``versionId``
    # a draft, for the people working on it; ``role`` may be ``transcript``.
    "resource_open": _resources(_R + "/open", _PERSON, _PERSON_MAY + ("version", "versionId", "role"), (
        "link", "link.url", "link.seconds", "link.play", "link.site", "link.type", "link.version")),
    "resource_rate": _resources(_R + "/rate", _PERSON + ("stars",), _PERSON_MAY,
                                ("yourStars", "rating.average", "rating.count")),
    "resource_flag": _resources(_R + "/flag", _PERSON + ("note",), _PERSON_MAY,
                                ("flag.id", "flag.status")),
    # ``questionLimit``: the chapter's number of questions per client a month
    # (RD7). ``available`` is false when the question was not answered.
    "resource_ask": _resources("/ask", _PERSON + ("question",), _PERSON_MAY + ("questionLimit",),
                               ("available", "message", "recommendations"), _WARNING),
    "resource_usage": _resources("/usage", (), (), ("month", "limit", "spent", "warning")),
    # A member's suggestion. The answer's ids take the file, by ``resource_upload``.
    "resource_suggest": _resources("/suggest", _MEMBER + ("title",), _MEMBER_MAY + (
        "description", "categoryId", "note"), ("resourceId", "versionId")),
    "resources_own": _resources("/own", _MEMBER, _MEMBER_MAY, ("resources",)),
    "resource_own": _resources(_R + "/own", _MEMBER, _MEMBER_MAY, _CARD),
    # The chapter committee's work.
    "resource_queues": _resources("/queues", _COMMITTEE, _NAME, ("suggestions", "flags", "submissions")),
    "resource_new": _resources("/new", _COMMITTEE + ("title",), _NAME + (
        "description", "categoryId", "audience"), ("resourceId",)),
    "resource_edit": _resources(_R + "/edit", _COMMITTEE, _NAME + (
        "title", "description", "categoryId", "audience"), _CARD),
    "resource_list": _resources(_R + "/list", _COMMITTEE + ("listed",), _NAME, ("resourceId", "listed")),
    "resource_submit": _resources(_R + "/submit", _COMMITTEE, _NAME + ("versionId", "note"),
                                  ("submission.id", "submission.status")),
    "resource_retire": _resources(_R + "/retire", _COMMITTEE, _NAME, _CARD),
    "resource_suggestion_decide": _resources(_R + "/suggestion", _COMMITTEE + ("decision",),
                                             _NAME + ("reply",), _CARD),
    "resource_flag_decide": _resources("/flags/{flag_id}/decide", _COMMITTEE + ("status", "reply"), _NAME,
                                       ("flag.id", "flag.status", "flag.reply")),
    # Versions. ``resource_upload`` gives the link by which the browser sends
    # the file to the storage; ``resource_uploaded`` says it was sent; its
    # check is read in ``resource_own``.
    "resource_version_new": _resources(_R + "/versions/new", _COMMITTEE + ("changeNote",),
                                       _NAME + ("videoUrl",), ("versionId",)),
    "resource_upload": _resources(_V + "/upload", _MEMBER + ("contentType", "size"),
                                  _MEMBER_MAY + ("role",),
                                  ("upload.fileId", "upload.url", "upload.headers", "upload.seconds")),
    "resource_uploaded": _resources(_V + "/uploaded", _MEMBER + ("fileId",), _MEMBER_MAY,
                                    ("file.id", "file.state", "file.message")),
    "resource_summary": _resources(_V + "/summary", _COMMITTEE, _NAME + ("summary",),
                                   ("summary", "drafted", "message"), _WARNING),
    "resource_publish": _resources(_V + "/publish", _COMMITTEE, _NAME, _CARD),
    # The client's link (RS2). The chapter makes the token and sends its hash.
    # ``resource_link_check`` answers for a link that is off or has expired too,
    # so the client's page can say so; every other endpoint refuses it (403).
    "resource_links": _resources("/links", _MEMBER + ("engagementId",), _MEMBER_MAY, ("links",)),
    "resource_link_new": _resources("/links/new", _MEMBER + ("engagementId", "contactId", "tokenHash"),
                                    _MEMBER_MAY + ("expiresOn",), ("link.id", "link.status")),
    "resource_link_check": _resources("/links/check", ("linkHash",), ("expiresOn",), (
        "link.id", "link.status", "link.offReason", "link.engagementId", "link.contactId",
        "link.sentByUserId", "link.sentAt", "link.expiresOn")),
    "resource_link_off": _resources("/links/{link_id}/off", _MEMBER, _MEMBER_MAY,
                                    ("link.id", "link.status")),
    # Who opened what (RS21).
    "resource_access_client": _resources("/access/client", _MEMBER + ("engagementId",), _MEMBER_MAY,
                                         ("accesses",)),
    "resource_access_member": _resources("/access/member", _MEMBER + ("userId",), _MEMBER_MAY,
                                         ("accesses",)),
    # Added in 1.8 (prds/179-review-email-templates-plan.md, task 4): the shared
    # email templates. ``email_templates_version`` is what a chapter's check-in
    # asks; it fetches ``email_templates`` only when ``version`` changed, then
    # each file it does not hold by its id. Each template carries id, name,
    # subject, body, category, revision, releasedAt and attachments (id, name,
    # contentType, size, digest); ``retired`` lists id, name and retiredAt: the
    # chapter keeps such a template as its own. A chapter that finds no 1.8, or
    # a 404 (``CENTRAL_TEMPLATES`` off), keeps what it has.
    "email_templates_version": {
        "method": "POST", "path": PREFIX + "/email-templates/version",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "version", "count"),
        "since": "1.8",
    },
    "email_templates": {
        "method": "POST", "path": PREFIX + "/email-templates",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "version", "templates", "retired"),
        "since": "1.8",
    },
    "email_template_file": {
        "method": "POST", "path": PREFIX + "/email-templates/files/{file_id}",
        "requires": (),
        "optional": (),
        "answers": ("apiVersion", "majors", "file", "file.id", "file.name", "file.contentType",
                    "file.size", "file.digest", "file.data"),
        "since": "1.8",
    },
    # The chapter's whole list of local versions, each ``{"id", "madeAt"}``:
    # the shared template's id and when the chapter made its own wording of it.
    # Never the wording. It replaces the list sent before.
    "email_templates_local": {
        "method": "POST", "path": PREFIX + "/email-templates/local",
        "requires": ("templates",),
        "optional": (),
        "answers": ("apiVersion", "majors", "count"),
        "since": "1.8",
    },
    # Who in this chapter a review waits for, for the chapter's own Reminders
    # and email (RT7): ``people``, each with ``userId``, ``waiting`` (drafts
    # the person may approve; ``named`` where the author asked that they be
    # emailed as well) and ``decided`` (their own drafts, approved or returned). ``userId`` in the request keeps it to one person.
    "email_template_reviews": {
        "method": "POST", "path": PREFIX + "/email-templates/reviews",
        "requires": (),
        "optional": ("userId",),
        "answers": ("apiVersion", "majors", "people"),
        "since": "1.8",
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
