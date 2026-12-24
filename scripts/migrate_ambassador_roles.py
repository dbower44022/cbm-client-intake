"""Role grants for the Ambassador Program — ``CAmbassadorActivity``
(prds/Ambassador Program/ambassador-program-prd.md § 7.4; handoff
ambassador-activity-crm-handoff.md):

* **CustomAppAPIRole** (the org-wide API key the application runs on) creates,
  reads and edits Ambassador Activity records, and creates the ambassador
  contact sessions (``CSession``) the delivery records on partners, funders
  and engagements.

* **Mentor Role**: read own, edit own — no create (the worker creates every
  activity under the key), no delete. "Own", with Multiple Assigned Users, is
  every record carrying the mentor in ``assignedUsers``: each activity is
  assigned to its mentor's login. Field rules keep the mentor to the three
  fields they may correct and hide what the delivery found, so the CRM never
  tells a mentor who is a client (decision AM3 item 3): ``routedTo``,
  ``matchStatus``, ``corrections`` and the review fields read "no".
  The fields the mentor corrects (``MENTOR_EDITABLE``: the date, the
  activity, the note and, since 12-13-26, the post activity's
  ``socialPlatforms`` and ``socialPlatformOther`` and every other activity's
  ``zipCode``, and since 12-24-26 an event's and a story's five answers) carry NO field rule: the
  role's "edit own" is their grant. This script never lifts a rule, so a
  rule found forbidding one of them is reported as a failure to fix by hand:
  the CRM would drop the mentor's correction and still answer 200.

* **Marketing Admin Role** (the program team's default,
  ``AMBASSADOR_REVIEW_TEAMS``): read all, edit all, no delete.

Idempotent and merge-only: a level already at or above the wanted one is left
alone, nothing is lowered or removed — except the Mentor Role's field rules,
which only ever add a "no". Needs an Admin-type login::

    PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_ambassador_roles.py           # dry run
    PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/migrate_ambassador_roles.py --apply   # apply

Order: the Business Mentors Association's system first (the test system,
11-14-26), then crm-test, then production at the Sunday 17:00 UTC slot from
inside the deployed web container, then the chapters. Run after
``crm-plans/ambassador.json``.
"""
from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assignments.auth import login_token  # noqa: E402
from core.espo import EspoClient  # noqa: E402
from scripts.espo_admin import save_role  # noqa: E402

ENTITY = "CAmbassadorActivity"
#: (entity, role, wanted levels).
GRANTS: list[tuple[str, str, dict[str, str]]] = [
    (ENTITY, "CustomAppAPIRole", {"create": "yes", "read": "all", "edit": "all"}),
    ("CSession", "CustomAppAPIRole", {"create": "yes", "read": "all", "edit": "all"}),
    (ENTITY, "Mentor Role", {"read": "own", "edit": "own"}),
    (ENTITY, "Marketing Admin Role", {"read": "all", "edit": "all"}),
]
#: Fields the Mentor Role may not read (what the delivery found) and may not
#: edit (everything but the three corrections).
MENTOR_HIDDEN = ("routedTo", "matchStatus", "corrections", "reviewOutcome", "reviewNote",
                 "reviewedBy", "reviewedAt")
MENTOR_READ_ONLY = ("name", "mentorProfile", "contact", "company", "personKind", "enteredName",
                    "enteredEmail", "enteredOrganization", "enteredTitle", "enteredPhone",
                    "marketingAgreed", "followUpRequested", "followUpDone", "followUpDoneAt",
                    "followUpNote", "followUpBy", "referralOutcome", "receivedAt",
                    "submissionReference")
#: Fields the mentor corrects on their own report, as themselves
#: (``ambassador/service.correct``). No field rule is written for them; a
#: rule that forbids one is reported (``blocked_edits``).
MENTOR_EDITABLE = ("activityDate", "activityType", "note", "socialPlatforms",
                   "socialPlatformOther", "zipCode", "eventName", "eventHost", "peopleReached",
                   "storyText", "storyConsent")
#: Fields added after the first build, each with the plan that adds it.
LATER_FIELDS = {**dict.fromkeys(("socialPlatforms", "socialPlatformOther", "zipCode"),
                                "crm-plans/ambassador.json"),
                **dict.fromkeys(("eventName", "eventHost", "peopleReached", "storyText",
                                 "storyConsent"), "crm-plans/ambassador-forms.json")}
LEVEL_RANK: dict[str, int] = {"no": 0, "not-set": 0, "own": 1, "team": 2, "all": 3, "yes": 3}


def _rank(level: Any) -> int:
    return LEVEL_RANK.get(level, 0) if isinstance(level, str) else 0


async def _find_role(client: EspoClient, name: str) -> dict[str, Any] | None:
    page = await client.list("Role", where=[{"type": "equals", "attribute": "name", "value": name}],
                             select="id,name", max_size=5)
    for row in page.get("list", []):
        if row.get("name") == name:
            return await client.get("Role", row["id"])
    return None


def wanted_field_data(current: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The Mentor Role's field rules on the activity, merged: only a "no" is
    ever added. Returns the new map and what changed."""
    new = {k: dict(v) for k, v in (current or {}).items() if isinstance(v, dict)}
    changes: list[str] = []
    for field in MENTOR_HIDDEN:
        rule = new.setdefault(field, {})
        if rule.get("read") != "no" or rule.get("edit") != "no":
            rule.update({"read": "no", "edit": "no"})
            changes.append(f"{field}: read no, edit no")
    for field in MENTOR_READ_ONLY:
        rule = new.setdefault(field, {})
        if rule.get("edit") != "no":
            rule.setdefault("read", "yes")
            rule["edit"] = "no"
            changes.append(f"{field}: edit no")
    return new, changes


def blocked_edits(current: dict[str, Any]) -> list[str]:
    """The fields a mentor corrects that a field rule on the role forbids
    reading or editing. Reported, never changed here."""
    out: list[str] = []
    for field in MENTOR_EDITABLE:
        rule = (current or {}).get(field)
        if isinstance(rule, dict) and "no" in (rule.get("read"), rule.get("edit")):
            out.append(field)
    return out


async def main() -> int:
    apply = "--apply" in sys.argv
    base = (os.environ.get("ESPO_ADMIN_BASE") or os.environ.get("ADMIN_BASE", "")).rstrip("/")
    user = os.environ.get("ESPO_ADMIN_USER") or os.environ.get("ADMIN_USER", "")
    password = os.environ.get("ESPO_ADMIN_PASS") or os.environ.get("ADMIN_PASS", "")
    if not (base and user and password):
        print("Set ESPO_ADMIN_BASE, ESPO_ADMIN_USER, ESPO_ADMIN_PASS.", file=sys.stderr)
        return 2
    name, token = await login_token(base, user, password, 30)
    client = EspoClient.for_user_token(base, name, token)
    profile = (await client.app_user()).get("user", {})
    if profile.get("type") != "admin":
        print(f"{user} is type={profile.get('type')} - role changes need an Admin-type account.", file=sys.stderr)
        return 2
    print(f"CRM:  {base}\nUser: {name} (type={profile.get('type')})")
    print(f"Mode: {'APPLY' if apply else 'DRY RUN - nothing will change'}\n")
    meta = await client.metadata(f"entityDefs.{ENTITY}")
    if not (isinstance(meta, dict) and meta.get("fields")):
        print(f"{ENTITY} does not exist on this CRM - apply crm-plans/ambassador.json first.",
              file=sys.stderr)
        return 2

    done: list[str] = []
    skipped: list[str] = []
    failed: list[str] = []
    touched = False
    for entity, role_name, wanted in GRANTS:
        role = await _find_role(client, role_name)
        if role is None:
            failed.append(f"role '{role_name}' does not exist on this instance")
            continue
        data: dict[str, Any] = dict(role.get("data") or {})
        current = dict(data.get(entity) or {}) if isinstance(data.get(entity), dict) else {}
        new_map = dict(current)
        changes = []
        for action, level in wanted.items():
            if _rank(current.get(action)) >= _rank(level):
                skipped.append(f"{role_name}: {entity}.{action} already '{current.get(action)}'")
                continue
            new_map[action] = level
            changes.append(f"{action}: {current.get(action, '(not set)')} -> {level}")
        body: dict[str, Any] = {}
        if changes:
            for action in ("create", "read", "edit", "delete", "stream"):
                new_map.setdefault(action, "no")
            data[entity] = new_map
            body["data"] = data
        if role_name == "Mentor Role" and entity == ENTITY:
            field_data = dict(role.get("fieldData") or {})
            for field in blocked_edits(field_data.get(ENTITY) or {}):
                failed.append(
                    f"Mentor Role: a field rule forbids reading or editing {ENTITY}.{field}; "
                    "the mentor's correction would be dropped with an HTTP 200. In the role's "
                    "field-level rules set read yes and edit yes for it (this script never "
                    "lifts a rule)")
            for field, plan in LATER_FIELDS.items():
                if field not in (meta.get("fields") or {}):
                    skipped.append(f"{ENTITY}.{field} is not on this CRM yet: apply "
                                   f"{plan} first")
            merged, field_changes = wanted_field_data(field_data.get(ENTITY) or {})
            if field_changes:
                field_data[ENTITY] = merged
                body["fieldData"] = field_data
                changes.append(f"field rules: {len(field_changes)} added")
        if not body:
            continue
        label = f"{role_name}: {entity} {{{', '.join(changes)}}}"
        if not apply:
            done.append(f"WOULD set {label}")
            continue
        try:
            stored_role = await save_role(client, role, body)
            stored = (stored_role.get("data") or {}).get(entity) or {}
            short = [a for a, lv in wanted.items() if _rank(stored.get(a)) < _rank(lv)]
            if short:
                failed.append(f"{label} - read-back is missing {short}: {stored}")
            else:
                done.append(f"set {label} - read back OK: {stored}")
                touched = True
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{label} - {exc}")

    if touched:
        resp = await client._request("POST", f"{client._base}/Admin/rebuild", op="rebuild", json_body={})
        (done if resp.status_code < 300 else failed).append(f"rebuild -> HTTP {resp.status_code}")
    elif not apply and done:
        done.append("WOULD rebuild")
    for title, rows in (("CHANGES", done), ("SKIPPED (already correct)", skipped), ("FAILED", failed)):
        if rows:
            print(f"{title}:")
            for row in rows:
                print(f"  {'!' if title == 'FAILED' else '-'} {row}")
            print()
    if not apply:
        print("Dry run only. Re-run with --apply to make these changes.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
