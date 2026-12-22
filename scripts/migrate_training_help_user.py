"""The help agent's read-only sign-in on the training system's CRM.

prds/training-app-plan.md decision 15 and TR11; handoff
``training-help-api-user-crm-handoff.md``. Creates, on the training
system's CRM (the Business Mentors Association's):

* **Training Help Read Role**: *read all* on the record types the courses
  use (:data:`SCOPES`), and *no* for create, edit, delete and stream on each.
  Every other scope is left unset, which a role reads as no access. Every
  permission (assignment, user, export, mass update, portal, data privacy,
  follower management, group email account, message, audit, mention) is
  *no*.
* **traininghelp**, an API user (type *api*, authentication *API Key*)
  holding that role and no team.

Its API key is read from the user record and appended to the credential file
named by ``--key-file`` (default
``~/.config/cbm-bma/bma.env``, the Association's) as ``TRAINING_SYSTEM_API_KEY``. It is never printed.

Idempotent: an existing role is brought to the wanted levels (lowered too,
since this role must never grant a write), an existing user is left as it is
and its role attached if missing. Dry run by default::

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env \\
        scripts/migrate_training_help_user.py                 # dry run
    ... scripts/migrate_training_help_user.py --apply         # apply
    ... scripts/migrate_training_help_user.py --verify        # the two proofs

``--verify`` signs in with the minted key, never as the administrator: a
list of engagements must answer 200, a record type outside the role must
answer 403, and creating a Company must answer 403 (should it ever succeed,
the record is deleted at once with the administrator login and the run
fails).
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assignments.auth import login_token  # noqa: E402
from core.espo import EspoClient, EspoError  # noqa: E402
from scripts.espo_admin import save_role  # noqa: E402

ROLE = "Training Help Read Role"
API_USER = "traininghelp"
KEY_NAME = "TRAINING_SYSTEM_API_KEY"

#: The record types the courses use (evaluation demo, Ambassador Program
#: demo, feedback surveys' event moment).
SCOPES: tuple[str, ...] = (
    "Account", "Contact", "CClientProfile", "CEngagement", "CMentorProfile",
    "CSession", "CBusinessEvaluation", "CActionItem", "CSurveyResponse",
    "CIntakeSubmission", "CAmbassadorActivity", "CPartnerProfile",
    "CSponsorProfile", "CEvent", "CEventRegistration",
)
PERMISSIONS: tuple[str, ...] = (
    "assignmentPermission", "userPermission", "exportPermission",
    "massUpdatePermission", "portalPermission", "dataPrivacyPermission",
    "followerManagementPermission", "groupEmailAccountPermission",
    "messagePermission", "auditPermission", "mentionPermission",
)
#: The actions a scope's level map may carry; only those the CRM lists for
#: the scope are written.
ACTIONS: tuple[str, ...] = ("create", "read", "edit", "delete", "stream")


def _env_path() -> Path:
    argv = sys.argv[1:]
    if "--key-file" in argv:
        return Path(argv[argv.index("--key-file") + 1]).expanduser()
    return Path("~/.config/cbm-bma/bma.env").expanduser()


def _read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


async def _admin() -> EspoClient:
    base = (os.environ.get("ESPO_ADMIN_BASE") or os.environ.get("ADMIN_BASE", "")).rstrip("/")
    user = os.environ.get("ESPO_ADMIN_USER") or os.environ.get("ADMIN_USER", "")
    password = os.environ.get("ESPO_ADMIN_PASS") or os.environ.get("ADMIN_PASS", "")
    if not (base and user and password):
        raise SystemExit("Set ESPO_ADMIN_BASE, ESPO_ADMIN_USER, ESPO_ADMIN_PASS (use run_with_admin.py).")
    name, token = await login_token(base, user, password, 30)
    client = EspoClient.for_user_token(base, name, token)
    if (await client.app_user()).get("user", {}).get("type") != "admin":
        raise SystemExit("The login is not an Admin-type user.")
    return client


async def _find(client: EspoClient, entity: str, attr: str, value: str) -> dict[str, Any] | None:
    page = await client.list(entity, where=[{"type": "equals", "attribute": attr, "value": value}],
                             select=f"id,{attr}", max_size=5)
    for row in page.get("list", []):
        if row.get(attr) == value:
            return await client.get(entity, row["id"])
    return None


async def wanted_role(client: EspoClient) -> dict[str, Any]:
    """The role as it must be: read all on each scope, no everywhere else."""
    scopes = await client.metadata("scopes") or {}
    data: dict[str, Any] = {}
    for scope in SCOPES:
        meta = scopes.get(scope) or {}
        if not meta.get("acl"):
            raise SystemExit(f"{scope} is not an access-controlled record type on this CRM.")
        actions = meta.get("aclActionList") or ["create", "read", "edit", "delete", "stream"]
        data[scope] = {a: ("all" if a == "read" else "no") for a in ACTIONS if a in actions}
    want: dict[str, Any] = {"name": ROLE, "data": data, "fieldData": {}}
    want.update({p: "no" for p in PERMISSIONS})
    return want


def _differs(live: dict[str, Any], want: dict[str, Any]) -> list[str]:
    out = []
    live_data = live.get("data") or {}
    for scope, levels in want["data"].items():
        if (live_data.get(scope) or {}) != levels:
            out.append(f"data.{scope}")
    out += [f"data.{s}" for s in live_data if s not in want["data"] and live_data[s] not in (False, None)]
    out += [p for p in PERMISSIONS if live.get(p) != "no"]
    return out


async def apply(apply_: bool) -> int:
    client = await _admin()
    want = await wanted_role(client)
    print(f"CRM: {os.environ.get('ESPO_ADMIN_BASE')}")
    role = await _find(client, "Role", "name", ROLE)
    if role is None:
        print(f"role {ROLE!r}: would create" if not apply_ else f"role {ROLE!r}: creating")
        if apply_:
            role = await client.create("Role", want)
    else:
        diff = _differs(role, want)
        if diff:
            print(f"role {ROLE!r}: differs in {', '.join(diff)} — {'correcting' if apply_ else 'would correct'}")
            if apply_:
                await save_role(client, role, {k: v for k, v in want.items() if k != "name"})
        else:
            print(f"role {ROLE!r}: as wanted")
    for scope, levels in want["data"].items():
        print(f"    {scope}: {levels}")

    user = await _find(client, "User", "userName", API_USER)
    if user is None:
        print(f"API user {API_USER!r}: {'creating' if apply_ else 'would create'} (type api, API Key, role {ROLE!r}, no team)")
        if apply_ and role:
            user = await client.create("User", {
                "userName": API_USER, "type": "api", "authMethod": "ApiKey", "isActive": True,
                "lastName": "Training Help (read-only)", "rolesIds": [role["id"]],
            })
    else:
        print(f"API user {API_USER!r}: exists (type {user.get('type')}, active {user.get('isActive')})")
        if apply_ and role and role["id"] not in (user.get("rolesIds") or []):
            await client.relate("User", user["id"], "roles", role["id"])
            print(f"    role {ROLE!r} attached")
    if user and user.get("teamsIds"):
        print(f"    WARNING: the user sits in teams {user.get('teamsNames')}; it should sit in none")

    if apply_ and user:
        env_path = _env_path()
        if KEY_NAME in _read_env(env_path):
            print(f"{KEY_NAME}: already in {env_path}, left as it is")
        else:
            key = (await client.get("User", user["id"])).get("apiKey")
            if not key:
                print("FAIL: the API user carries no API key.")
                return 1
            with env_path.open("a", encoding="utf-8") as fh:
                fh.write(f"{KEY_NAME}={key}\n")
            print(f"{KEY_NAME}: stored in {env_path} (not printed)")
        back = await client.get("Role", role["id"])
        left = _differs(back, want)
        if left:
            print(f"FAIL: read back, the role still differs in {', '.join(left)}")
            return 1
        print("Read back: the role holds exactly what was wanted.")
    return 0


async def verify() -> int:
    """Signed in with the minted key: one read that must pass, two that must be refused."""
    admin = await _admin()
    base = (os.environ.get("ESPO_ADMIN_BASE") or os.environ.get("ADMIN_BASE", "")).rstrip("/")
    key = _read_env(_env_path()).get(KEY_NAME)
    if not key:
        print(f"{KEY_NAME} is not in {_env_path()}; run --apply first.")
        return 2
    agent = EspoClient(base, key)
    ok = True
    try:
        page = await agent.list("CEngagement", select="id,name", max_size=1)
        print(f"PASS  read: CEngagement list answered, total {page.get('total')}")
    except EspoError as exc:
        ok = False
        print(f"FAIL  read: CEngagement list refused: {exc}")
    try:
        await agent.list("CActionLog", select="id", max_size=1)
        ok = False
        print("FAIL  outside the role: CActionLog list answered")
    except EspoError as exc:
        print(f"PASS  outside the role: CActionLog refused ({str(exc)[:80]})")
    try:
        made = await agent.create("Account", {"name": "Training help write probe — delete"})
        ok = False
        print("FAIL  write: a Company was created; deleting it with the administrator login")
        await admin.delete("Account", made["id"])
    except EspoError as exc:
        print(f"PASS  write: creating a Company refused ({str(exc)[:80]})")
    return 0 if ok else 1


def main() -> int:
    if "--verify" in sys.argv:
        return asyncio.run(verify())
    return asyncio.run(apply("--apply" in sys.argv))


if __name__ == "__main__":
    sys.exit(main())
