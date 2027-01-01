"""The starting templates that come with the software, as the first shared
templates to be reviewed (prds/179-review-email-templates-plan.md, RT8).

The event emails and the resources link are read from the code that uses them,
never retyped. The mentor assignment notice has no wording in the code: each
CRM holds its own, and a new chapter's is empty. Its text below was written for
the group to work from, and is in use nowhere until they release it.
"""

from __future__ import annotations

import uuid

from events.email_templates import TEMPLATES as EVENT_TEMPLATES
from resources import client_link

#: A loaded draft's id follows from the template's first name, so a second run
#: knows it again, renamed, released or discarded.
_IDS = uuid.UUID("5b0d6a52-6d1c-4f43-9a3e-1790a1b7c179")

ASSIGNMENT_NOTICE = {
    "name": "MentorAssignmentNotice",
    "subject": "A new client is assigned to you",
    "category": "Engagement",
    "body": "".join(f"<p>{p}</p>" for p in (
        "Hello {Person.firstName},",
        "[[orgName]] has assigned a new client to you.",
        "Open Client Management to read who they are and what they ask for, then accept or decline the assignment. "
        "When you have accepted, write to the client to arrange your first meeting.",
        "If you cannot take this client, decline the assignment and give the reason, so that we can find them another "
        "mentor.",
    )),
}


def draft_id(name: str) -> str:
    return str(uuid.uuid5(_IDS, name))


def templates() -> list[dict[str, str]]:
    """Each as ``{"name", "subject", "body", "category"}``."""
    return [
        ASSIGNMENT_NOTICE,
        {"name": client_link.TEMPLATE, "subject": client_link.SUBJECT, "body": client_link.BODY,
         "category": "Engagement"},
        *({"name": t["name"], "subject": t["subject"], "body": t["body"], "category": ""} for t in EVENT_TEMPLATES),
    ]
