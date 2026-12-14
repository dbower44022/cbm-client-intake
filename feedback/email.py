"""The feedback survey emails (decision 7, wording approved by Doug 11-20-26).

The wording lives in this repository, versioned, as the evaluation emails do
(ruling BE9). A wording change bumps ``VERSION``. Every value is escaped. Version 2
(11-21-26, Doug): no possessive of the organization's name ("the staff of
{org}", not "{org}'s staff").

The automatic emails go from the shared mailbox (decision 7). They promise
the client who reads the answers: "Your answers go to the staff of {org}
and to your mentor." Keep that line wherever a mentor will read the answers.

Two further fillings follow the approved wording for sends the decisions
placed but did not word (noted for Doug's review at the closing):

* a staff member's on-demand mentoring survey (Mentor Administration, from
  the shared mailbox) uses the session milestone email without "for a few
  sessions now";
* a mentor's own on-demand survey is in the mentor's voice, and says the
  answers go to the mentor and to staff.

Version 3 (12-14-26, rulings FS1 to FS4, ``prds/feedback-send-plan.md``): the
mentor's email is fixed. The mentor may add one plain-text personal note,
placed after the greeting and above the standard text (``note_html``); the
recipient, the subject, the link and the standard text are not theirs to
change. Two reminder wordings were added, one in the mentor's voice and one
in the organization's. ``PREVIEW_LINK`` and ``for_preview`` let the pop-up
show an email before any link exists.
"""

from __future__ import annotations

import html
from datetime import datetime
from typing import Optional

VERSION = "feedback.v3"

#: Stands in for the survey's address while an email is only being shown
#: (ruling FS1: nothing is created by opening the pop-up).
PREVIEW_LINK = "about:blank#survey-link"
#: Where the mentor's note goes in a shown email; the pop-up puts the typed
#: note here as the mentor types (``frontend/shared/feedback.js`` ``noteHtml``
#: is this module's ``note_html``, held equal by a test).
NOTE_SLOT = "<!--cbm-note-->"


def _greeting(first_name: str) -> str:
    name = (first_name or "").strip()
    return f"Hello {html.escape(name)}," if name else "Hello,"


def _link(url: str, label: str = "Answer the survey") -> str:
    return f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>'


def _body(paragraphs: list[str]) -> str:
    return "".join(f"<p>{p}</p>" for p in paragraphs)


def note_html(note: str) -> str:
    """The mentor's personal note as it is placed in the email (ruling FS2):
    plain text only. Every character is escaped, a blank line starts a new
    paragraph, a single line break is kept, and nothing is made a link."""
    text = (note or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ""
    out = []
    for para in text.split("\n\n"):
        lines = [html.escape(line.strip()) for line in para.split("\n") if line.strip()]
        if lines:
            out.append("<p>" + "<br>".join(lines) + "</p>")
    return "".join(out)


def for_preview(body_html: str) -> str:
    """An email as the pop-up shows it: the link as its words, with nowhere
    to go, because no link exists yet (ruling FS1)."""
    import re

    return re.sub(r'<a href="' + re.escape(html.escape(PREVIEW_LINK, quote=True)) + r'">(.*?)</a>',
                  r'<span style="color:#1a56b0;text-decoration:underline">\1</span>', body_html)


def _sign_off(signature_html: str, name: str) -> str:
    """The mentor's own signature when they have one, else their name."""
    if (signature_html or "").strip():
        return signature_html
    who = (name or "").strip()
    return f"<p>Thank you,<br>{html.escape(who)}</p>" if who else ""


def long_date(at: datetime) -> str:
    """"November 10"."""
    return f"{at:%B} {at.day}"


def _with(mentor_first: str, company: str) -> str:
    parts = []
    if (mentor_first or "").strip():
        parts.append(f"with {html.escape(mentor_first.strip())}")
    if (company or "").strip():
        parts.append(f"on {html.escape(company.strip())}")
    return " ".join(parts)


def session_milestone(*, org: str, first_name: str, mentor_first: str, company: str,
                      link_url: str, on_demand: bool = False) -> dict[str, str]:
    """The session milestone email; ``on_demand`` drops "for a few sessions
    now" for a staff member's send."""
    esc = html.escape
    working = _with(mentor_first, company)
    working = f" {working}" if working else ""
    when = "" if on_demand else " for a few sessions now"
    paragraphs = [
        _greeting(first_name),
        f"You have been working{working}{when}, and we would like to know how it is going. "
        "The survey takes about two minutes, and only the first question is needed.",
        _link(link_url),
        f"Your answers go to the staff of {esc(org)} and to your mentor.",
        f"Thank you,<br>{esc(org)}",
    ]
    return {"subject": "How is your mentoring going?", "bodyHtml": _body(paragraphs),
            "version": VERSION}


def engagement_closed(*, org: str, first_name: str, mentor_first: str, company: str,
                      link_url: str) -> dict[str, str]:
    esc = html.escape
    working = _with(mentor_first, company)
    working = f" {working}" if working else ""
    paragraphs = [
        _greeting(first_name),
        f"Your mentoring{working} has come to an end, and we would like to know how it went. "
        "The survey takes about two minutes, and only the first question is needed.",
        _link(link_url),
        f"Your answers go to the staff of {esc(org)} and to your mentor.",
        f"Thank you,<br>{esc(org)}",
    ]
    return {"subject": f"How was your mentoring with {org}?", "bodyHtml": _body(paragraphs),
            "version": VERSION}


def evaluation_released(*, org: str, first_name: str, mentor_first: str,
                        link_url: str) -> dict[str, str]:
    esc = html.escape
    who = esc(mentor_first.strip()) if (mentor_first or "").strip() else "Your mentor"
    paragraphs = [
        _greeting(first_name),
        f"{who} recently went through your business evaluation with you, and we would like "
        "to know how useful it was. The survey takes about two minutes, and only the first "
        "question is needed.",
        _link(link_url),
        f"Your answers go to the staff of {esc(org)} and to your mentor.",
        f"Thank you,<br>{esc(org)}",
    ]
    return {"subject": "How useful was your business evaluation?",
            "bodyHtml": _body(paragraphs), "version": VERSION}


def event(*, org: str, first_name: str, event_name: str, event_date: Optional[datetime],
          link_url: str) -> dict[str, str]:
    esc = html.escape
    name = (event_name or "").strip() or "our event"
    on = f" on {long_date(event_date)}" if event_date else ""
    paragraphs = [
        _greeting(first_name),
        f"Thank you for attending {esc(name)}{on}. Tell us what was useful and what we "
        "should cover next. It takes about two minutes.",
        _link(link_url),
        f"Thank you,<br>{esc(org)}",
    ]
    return {"subject": f'How was "{name}"?', "bodyHtml": _body(paragraphs),
            "version": VERSION}


def mentor_on_demand(*, org: str, first_name: str, company: str, link_url: str,
                     note: str = "", signature_html: str = "", mentor_name: str = "",
                     note_slot: bool = False) -> dict[str, str]:
    """The mentor's own mentoring survey, from their own mailbox (rulings FS1
    and FS2). Fixed, but for the personal note, which follows the greeting.
    It ends with the mentor's signature, else their name. ``note_slot`` leaves
    ``NOTE_SLOT`` where the note goes, for the pop-up."""
    esc = html.escape
    on = f" on {esc(company.strip())}" if (company or "").strip() else ""
    paragraphs = [
        f"I would like to know how our work together{on} is going. The survey takes about "
        "two minutes, and only the first question is needed.",
        _link(link_url),
        f"Your answers go to me and to the staff of {esc(org)}.",
    ]
    body = (_body([_greeting(first_name)]) + (NOTE_SLOT if note_slot else note_html(note))
            + _body(paragraphs) + _sign_off(signature_html, mentor_name))
    return {"subject": "How is your mentoring going?", "bodyHtml": body, "version": VERSION}


def _about(survey_key: str, mentor_voice: bool, mentor_first: str, company: str) -> str:
    """What the survey being reminded about asked, in a few words."""
    if survey_key == "evaluation-feedback":
        return "your business evaluation"
    esc = html.escape
    on = f" on {esc(company.strip())}" if (company or "").strip() else ""
    if mentor_voice:
        return f"our work together{on}"
    with_ = f" with {esc(mentor_first.strip())}" if (mentor_first or "").strip() else ""
    return f"your mentoring{with_}{on}"


def reminder_mentor(*, org: str, first_name: str, company: str, survey_key: str,
                    sent_on: datetime, open_until: datetime, link_url: str, note: str = "",
                    signature_html: str = "", mentor_name: str = "",
                    note_slot: bool = False) -> dict[str, str]:
    """A mentor's reminder about a survey that is still open (ruling FS4): the
    same link again, from the mentor's own mailbox. It may carry the note."""
    esc = html.escape
    paragraphs = [
        f"A short survey about {_about(survey_key, True, '', company)} went to you on "
        f"{long_date(sent_on)}. If you have two minutes, I would still like to hear from you. "
        "Only the first question is needed.",
        _link(link_url),
        f"The survey stays open until {long_date(open_until)}. Your answers go to me and to "
        f"the staff of {esc(org)}.",
    ]
    body = (_body([_greeting(first_name)]) + (NOTE_SLOT if note_slot else note_html(note))
            + _body(paragraphs) + _sign_off(signature_html, mentor_name))
    return {"subject": "A reminder: a short survey about your mentoring", "bodyHtml": body,
            "version": VERSION}


def reminder_staff(*, org: str, first_name: str, mentor_first: str, company: str,
                   survey_key: str, sent_on: datetime, open_until: datetime,
                   link_url: str) -> dict[str, str]:
    """A staff member's reminder (ruling FS4), from the shared mailbox, in the
    organization's voice."""
    esc = html.escape
    paragraphs = [
        _greeting(first_name),
        f"A short survey about {_about(survey_key, False, mentor_first, company)} went to you "
        f"on {long_date(sent_on)}. If you have two minutes, we would still like to hear from "
        "you. Only the first question is needed.",
        _link(link_url),
        f"The survey stays open until {long_date(open_until)}. Your answers go to the staff of "
        f"{esc(org)} and to your mentor.",
        f"Thank you,<br>{esc(org)}",
    ]
    subject = ("A reminder: a short survey about your business evaluation"
               if survey_key == "evaluation-feedback"
               else "A reminder: a short survey about your mentoring")
    return {"subject": subject, "bodyHtml": _body(paragraphs), "version": VERSION}


def alert(*, org: str, survey_title: str, about: str, score: Optional[int],
          reasons: list[str], who: str, link_url: str) -> dict[str, str]:
    """The follow-up alert to the responsible team (decision 4). Internal."""
    esc = html.escape
    shown = f"{score} out of 10" if score is not None else "not given"
    paragraphs = [
        f"A {esc(survey_title.lower())} response needs follow-up.",
        f"<strong>About:</strong> {esc(about)}<br><strong>From:</strong> {esc(who)}<br>"
        f"<strong>Recommendation score:</strong> {esc(shown)}<br>"
        f"<strong>Why:</strong> {esc('; '.join(reasons))}.",
        _link(link_url, "Open the response"),
        "Mark the follow-up done there, with a note, once someone has acted on it.",
        esc(org),
    ]
    subject = f"Feedback to follow up: {about}" if about else "Feedback to follow up"
    return {"subject": subject, "bodyHtml": _body(paragraphs), "version": VERSION}
