"""Every CRM field is placed on its View screen or deliberately left out
(UI-STANDARDS.md UI-25; prds/ui-standards-build-plan.md phase 5).

For each designed View screen in ``directory/views.py``, reads the entity's
fields from the CRM's metadata (read only) and lists any field the screen
neither shows nor names in ``left_out``. Exits 1 when there is one, so a field
added in the CRM is noticed rather than silently missing.

    uv run python scripts/check_view_fields.py

Uses the deployment's CRM settings (``ESPO_BASE_URL`` / ``ESPO_API_KEY``); run
it where those are set (a deployed container, or a local run against a CRM).
"""

from __future__ import annotations

import asyncio
import sys

#: Plumbing every entity has, never information for a reader.
SYSTEM = {
    "id", "deleted", "createdById", "modifiedById", "assignedUserId", "assignedUsersIds",
    "teamsIds", "streamUpdatedAt", "versionNumber", "followers", "followersIds",
    "isFollowed", "emailAddressData", "phoneNumberData", "emailAddressIsOptedOut",
    "emailAddressIsInvalid", "phoneNumberIsOptedOut", "phoneNumberIsInvalid",
}


def unplaced(fields: dict, arrangement) -> list[str]:
    shown = arrangement.names()
    left = {name for name, _ in arrangement.left_out}
    # An address's parts and map, and a currency's companions, belong to the
    # field they make up.
    whole = shown | left
    covered = {name for name in fields if any(
        name == w + p for w in whole for p in ("Street", "City", "State", "PostalCode", "Country", "Map",
                                                "Currency", "Converted"))}
    out = []
    for name, fdef in sorted(fields.items()):
        if not isinstance(fdef, dict) or fdef.get("disabled") or name in SYSTEM:
            continue
        if fdef.get("type") in ("linkMultiple", "linkParent", "attachmentMultiple") and name not in shown:
            # Related records are summed up, not placed as fields.
            continue
        if name not in shown and name not in left and name not in covered:
            out.append(f"{name} ({fdef.get('type')})")
    return out


async def main() -> int:
    from core.config import get_settings
    from core.espo import EspoClient
    from directory.views import VIEWS
    from mentoradmin.views import MENTOR_VIEW
    from directory.views import CONTACT_DETAIL_VIEW
    VIEWS = {**VIEWS, "mentors (Mentor Administration)": MENTOR_VIEW,
             "a contact's details (every screen's lists)": CONTACT_DETAIL_VIEW}

    s = get_settings()
    if s.espo_dry_run:
        print("This deployment is a dry run: there is no CRM to read.")
        return 2
    client = EspoClient(s.espo_base_url, s.espo_api_key, s.request_timeout_seconds)
    failed = False
    for slug, arrangement in VIEWS.items():
        fields = await client.metadata(f"entityDefs.{arrangement.entity}.fields") or {}
        if arrangement is CONTACT_DETAIL_VIEW and not fields:
            # A CRM that does not have the record type has no lists to check.
            print(f"{slug} ({arrangement.entity}): this CRM does not have the record type.")
            continue
        missing = unplaced(fields, arrangement)
        if missing:
            failed = True
            print(f"{slug} ({arrangement.entity}): {len(missing)} field(s) not on the View screen and not left out:")
            for m in missing:
                print("  " + m)
        else:
            print(f"{slug} ({arrangement.entity}): every field is placed or left out.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
