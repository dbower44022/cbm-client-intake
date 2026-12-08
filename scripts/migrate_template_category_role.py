"""Let the Marketing Admin Role read email template categories.

The email template editor (v0.410.0, ``EMAIL_TEMPLATE_EDITOR``) offers a
category drop-down read from ``EmailTemplateCategory`` as the signed-in
member. The Marketing Admin Role has no grant on that scope, so its members
cannot choose a category: the editor says so and saves without one (found on
the Business Mentors Association's CRM 12-08-26, plan § 5). Grants
``EmailTemplateCategory.read = all``, merge-only, nothing lowered. Creating a
category stays administrator configuration (plan decision 7).
Handoff: ``emailtemplatecategory-read-crm-handoff.md``.

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env \\
        scripts/migrate_template_category_role.py            # dry run
    ... scripts/migrate_template_category_role.py --apply    # apply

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
    ("Marketing Admin Role", "EmailTemplateCategory", {"read": "all"}),
]


if __name__ == "__main__":
    engine.ROLE_SCOPE_GRANTS = ROLE_SCOPE_GRANTS
    engine.ROLE_PERMISSIONS = []
    raise SystemExit(asyncio.run(engine.main()))
