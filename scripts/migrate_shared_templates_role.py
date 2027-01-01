"""Let the applications' own CRM account put shared email templates into the CRM
(prds/179-review-email-templates-plan.md, task 5).

With ``TEMPLATES_FROM_CENTRAL`` on, the worker writes each released shared
template into this CRM under the applications' API key, whose role is
``CustomAppAPIRole``. It needs create, read all and edit all on
``EmailTemplate``, and read all on ``EmailTemplateCategory`` to put a new one in
its category. Merge-only, nothing lowered; no delete: the worker never deletes
a template. Handoff: ``shared-templates-api-role-crm-handoff.md``.

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env <credential file> \\
        scripts/migrate_shared_templates_role.py            # dry run: also how to read what it holds
    ... scripts/migrate_shared_templates_role.py --apply    # apply

The engine is ``scripts/migrate_template_delete_role.py``; only the grant
list differs.
"""
from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts import migrate_template_delete_role as engine  # noqa: E402

ROLE_SCOPE_GRANTS: list[tuple[str, str, dict[str, str]]] = [
    ("CustomAppAPIRole", "EmailTemplate", {"create": "yes", "read": "all", "edit": "all"}),
    ("CustomAppAPIRole", "EmailTemplateCategory", {"read": "all"}),
]


if __name__ == "__main__":
    engine.ROLE_SCOPE_GRANTS = ROLE_SCOPE_GRANTS
    engine.ROLE_PERMISSIONS = []
    raise SystemExit(asyncio.run(engine.main()))
