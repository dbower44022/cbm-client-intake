"""The shared templates' released wording as this release carries it
(prds/179-review-email-templates-plan.md, task 5; RT8).

``released_templates.json`` holds ``{name: {"subject", "body", "revision"}}``,
written at each release by ``scripts/export_templates_from_central.py``, never
by hand. The wording in ``events/email_templates.py`` and
``resources/client_link.py`` gives way to it, so a chapter that is not
connected to the central system starts from approved wording too. A connected
chapter receives the templates themselves (``comms/template_sync.py``).
"""

from __future__ import annotations

import json
from pathlib import Path

PATH = Path(__file__).with_name("released_templates.json")
RELEASED: dict[str, dict] = json.loads(PATH.read_text(encoding="utf-8"))


def wording(name: str, subject: str, body: str) -> tuple[str, str]:
    """The released subject and body of the template ``name``, else these."""
    got = RELEASED.get(name) or {}
    return got.get("subject", subject), got.get("body", body)
