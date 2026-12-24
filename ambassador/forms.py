"""An event report and a success story each have a form of their own (topic
172 item 3; Doug chose option B, 12-24-26).

*I represented … at an event* asks for the event's name, who held it, its ZIP
code (``platforms.py``) and about how many people the member spoke to, and
opens the person block only for someone met. *I identified a success story*
asks whose it is, what happened, and whether they agreed that it may be
shared. The five answers are five fields on ``CAmbassadorActivity``.

**Dark, field by field, until the CRM has them.** :func:`of_fields` reads the
definitions :func:`ambassador.platforms.detect` fetched. While the event's
name or the story's text has no field, the note asks for the event or the
story instead.

**An answer is never silently dropped.** What was typed is kept in the
captured report whatever the CRM holds; :func:`split` puts in the note, in
words, whatever the CRM cannot keep in a field of its own (a field missing
since the page was drawn, a choice it no longer has, a text over its limit).
A too-long text is refused on the form, never cut.

**Only "Yes" is an agreement** (:func:`agreed`): a No, a Not asked, an empty
answer or a choice nobody here knows all read as "do not share".
"""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from . import config as cfg

#: The two activities, and the answers each one holds.
FIELDS_OF: dict[str, tuple[str, ...]] = {cfg.REPRESENTED: cfg.EVENT_FIELDS,
                                         cfg.SUCCESS_STORY: cfg.STORY_FIELDS}
#: The answers each form cannot be saved without, the main one first: the note
#: asks for that one while the CRM lacks its field. Whether a story may be
#: shared is required since Doug's ruling of 12-24-26 (172.5).
REQUIRED: dict[str, tuple[str, ...]] = {
    cfg.REPRESENTED: (cfg.EVENT_NAME,),
    cfg.SUCCESS_STORY: (cfg.STORY_TEXT, cfg.STORY_CONSENT)}
MISSING: dict[str, str] = {cfg.EVENT_NAME: cfg.EVENT_MISSING, cfg.STORY_TEXT: cfg.STORY_MISSING,
                           cfg.STORY_CONSENT: cfg.CONSENT_MISSING}
NOTE_MISSING: dict[str, str] = {cfg.REPRESENTED: cfg.EVENT_NOTE_MISSING,
                                cfg.SUCCESS_STORY: cfg.STORY_NOTE_MISSING}


def of_fields(fields: dict[str, Any]) -> tuple[dict[str, int], tuple[str, ...]]:
    """``({field: limit}, agreement choices)`` of a CRM's field definitions.
    A field of another type, or a Read-only one (the CRM drops every write to
    it with an HTTP 200), counts as absent."""
    answers: dict[str, int] = {}
    consent: tuple[str, ...] = ()
    for name in cfg.FORM_FIELDS:
        have = fields.get(name)
        if not isinstance(have, dict) or have.get("type") != cfg.FORM_FIELD_TYPES[name] \
                or have.get("readOnly"):
            continue
        if name == cfg.STORY_CONSENT:
            got = have.get("options")
            consent = tuple(o for o in (got if isinstance(got, list) else [])
                            if isinstance(o, str) and o.strip())
            if not consent:
                continue
            answers[name] = 0
            continue
        ours = cfg.FORM_LIMITS[name]
        theirs = have.get("max" if name == cfg.PEOPLE_REACHED else "maxLength")
        answers[name] = min(ours, theirs) if isinstance(theirs, int) and theirs > 0 else ours
    return answers, consent


def people(value: Any) -> tuple[Optional[int], str]:
    """``(number, problem)`` of the people answer; empty is allowed."""
    if value is None or isinstance(value, bool):
        return None, ""
    text = str(value).strip().replace(",", "")
    if not text:
        return None, ""
    if not (text.isascii() and text.isdigit()):
        return None, cfg.PEOPLE_INVALID
    return int(text), ""


def _too_much(field: str, limit: int) -> str:
    if field == cfg.PEOPLE_REACHED:
        return f"\"{cfg.FORM_LABELS[field]}\" takes a number up to {limit:,}."
    return f"\"{cfg.FORM_LABELS[field]}\" takes up to {limit:,} characters. Shorten it."


def clean(activity: str, sent: dict[str, Any], found: Any) -> tuple[dict[str, Any], str]:
    """``(answers, problem)`` for one report: the answers that belong to the
    activity, trimmed, only those that say something. A ``None`` is a question
    the browser did not ask. A required answer that was asked and left empty
    is a problem; so is one the CRM's field could not keep."""
    out: dict[str, Any] = {}
    for field in FIELDS_OF.get(activity, ()):
        value = sent.get(field)
        if value is None:
            continue
        limit = found.answers.get(field, cfg.FORM_LIMITS.get(field, 0))
        if field == cfg.PEOPLE_REACHED:
            value, problem = people(value)
            if problem:
                return {}, problem
            if value is None:
                continue
            if value > limit:
                return {}, _too_much(field, limit)
        else:
            value = str(value).replace("\r\n", "\n").strip()
            if not value:
                if field in found.answers and field in REQUIRED[activity]:
                    return {}, MISSING[field]
                continue
            if field == cfg.STORY_CONSENT:
                if found.consent and value not in found.consent:
                    return {}, cfg.CONSENT_INVALID
            elif len(value) > limit:
                return {}, _too_much(field, limit)
        out[field] = value
    return out, ""


def of_row(row: dict[str, Any]) -> dict[str, Any]:
    """A CRM row's, or a captured report's, five answers for a view."""
    n = row.get(cfg.PEOPLE_REACHED)
    return {**{f: row.get(f) or "" for f in cfg.FORM_FIELDS if f != cfg.PEOPLE_REACHED},
            cfg.PEOPLE_REACHED: n if isinstance(n, int) and not isinstance(n, bool) else None}


def answered(row: dict[str, Any]) -> bool:
    return any(row.get(f) not in (None, "") for f in cfg.FORM_FIELDS)


def split(payload: dict[str, Any], found: Any) -> tuple[dict[str, Any], list[str]]:
    """``(fields to write, lines for the note)`` of a captured report."""
    body: dict[str, Any] = {}
    rest: dict[str, Any] = {}
    for field in FIELDS_OF.get(payload.get("activityType") or "", ()):
        value = payload.get(field)
        if value in (None, ""):
            continue
        limit = found.answers.get(field)
        size = value if isinstance(value, int) else len(str(value))
        fits = limit is not None and (value in found.consent if field == cfg.STORY_CONSENT
                                      else size <= limit)
        (body if fits else rest)[field] = value
    return body, lines(rest)


def lines(row: dict[str, Any]) -> list[str]:
    """The answers in words, one line each, for a note, an email or a list."""
    out = []
    for field in cfg.FORM_FIELDS:
        value = row.get(field)
        if value in (None, ""):
            continue
        label = cfg.FORM_LABELS[field]
        out.append(f"{label}{'' if label.endswith('?') else ':'} {value}")
    return out


def with_note(row: dict[str, Any]) -> str:
    """A report's answers and its note as one text: what a manager, a mentor
    or the program team reads where only a note is shown."""
    own = [f for f in FIELDS_OF.get(row.get("activityType") or "", ())]
    return "\n".join([*lines({f: row.get(f) for f in own}),
                      *([n] if (n := (row.get("note") or "").strip()) else [])])


# --- the agreement to share a story ------------------------------------------------

class Share(NamedTuple):
    allowed: bool
    words: str      # beside the row, in the review list
    sentence: str   # in the report itself


def agreed(value: Any) -> Share:
    if value == cfg.CONSENT_YES:
        return Share(True, "Agreed to share", "They have agreed that we may share it.")
    if value == cfg.CONSENT_NO:
        return Share(False, "Do not share: they said no",
                     "Do not share this story. They have not agreed to it.")
    if value == cfg.CONSENT_NOT_ASKED:
        return Share(False, "Do not share yet: not asked",
                     "Do not share this story yet. They have not been asked.")
    if value:
        return Share(False, f"Do not share yet: {value}",
                     f"Do not share this story yet. The member answered: {value}.")
    return Share(False, "Do not share yet: no agreement recorded",
                 "Do not share this story yet. The report does not say whether they agreed.")


# --- what the page needs to ask them ------------------------------------------------

def offer(found: Any) -> dict[str, Any]:
    """The two forms for the browser: which questions this CRM can keep, their
    limits and words, and what the note asks for in place of a missing one."""
    def one(activity: str, note_help: str) -> dict[str, Any]:
        asked = [f for f in FIELDS_OF[activity] if f in found.answers]
        required = REQUIRED[activity]
        dark = required[0] not in asked
        return {"activity": activity, "fields": asked, "required": [f for f in required if f in asked],
                "limits": {f: found.answers[f] for f in asked},
                "missing": {f: MISSING[f] for f in required},
                "noteHelp": note_help if dark else "",
                "noteMissing": NOTE_MISSING[activity] if dark else ""}

    story = one(cfg.SUCCESS_STORY, cfg.STORY_NOTE_HELP)
    return {"event": {**one(cfg.REPRESENTED, cfg.EVENT_NOTE_HELP),
                      "peopleInvalid": cfg.PEOPLE_INVALID},
            "story": {**story, "consent": list(found.consent), "care": cfg.STORY_CARE}}


def person_block(activity: str, found: Any) -> dict[str, Any]:
    """How the person block behaves on this activity: behind a question
    (``ask``), its heading, and whether it asks who the person is to us."""
    if activity == cfg.REPRESENTED:
        return {"ask": cfg.EVENT_PERSON_ASK, "askMissing": cfg.EVENT_PERSON_MISSING,
                "legend": "Who did you meet?", "kinds": True}
    if activity == cfg.SUCCESS_STORY:
        dark = cfg.STORY_TEXT not in found.answers
        return {"ask": cfg.STORY_PERSON_ASK if dark else "",
                "askMissing": cfg.STORY_PERSON_MISSING if dark else "",
                "legend": "Whose story is it?" + ("" if dark else " (optional)"), "kinds": False}
    return {"ask": "", "askMissing": "", "kinds": True,
            "legend": "Who did you refer?" if activity in cfg.CONTACT_REQUIRED
            else "Who did you talk to? (optional)"}
