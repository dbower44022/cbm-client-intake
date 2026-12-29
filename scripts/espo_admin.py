"""Identify and probe an EspoCRM administrative credential.

**Why this exists.** EspoCRM returns the same shapes for "you may not do this"
and "this does not exist" often enough that a credential problem gets diagnosed
as a configuration problem, and vice versa. Before planning any structural
change, establish what you are actually authenticated as and which
administrative endpoints answer for it. That takes seconds and saves an hour.

There is no partial administrator in EspoCRM: the org-wide API key is refused on
every ``Admin/*`` endpoint and on ``Role`` — measured on crm-test 2026-08-26 —
so structural work needs an Admin-type user login. See this skill's ``SETUP.md``.

Usage::

    # who am I, and which administrative endpoints answer?
    PYTHONPATH=. uv run python scripts/espo_admin.py whoami

    # can this credential reach a particular endpoint? (read-only)
    ... espo_admin.py probe Role
    ... espo_admin.py probe Admin/fieldManager/CEngagement/engagementStatus

    # read a metadata key, e.g. to check a name actually landed
    ... espo_admin.py metadata entityDefs.CEngagement.links

Credentials come from the environment or ``.env`` and are never logged::

    ESPO_ADMIN_BASE / ESPO_ADMIN_USER / ESPO_ADMIN_PASS
    (ADMIN_BASE / ADMIN_USER / ADMIN_PASS are accepted as the older spelling)

Exit codes::

    0  fine — an Admin-type credential that can reach the admin endpoints
    2  credential problem — rejected, or not admin-type
    3  could not be checked — transport failure, instance unreachable
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from assignments.auth import AuthError, login_token  # noqa: E402
from core.espo import EspoClient, EspoError  # noqa: E402

# Endpoints worth knowing about before planning a change. Each is a read.
PROBES: tuple[tuple[str, str], ...] = (
    ("Metadata", "read the configuration at all"),
    ("Admin/fieldManager/Contact/name", "create and alter fields"),
    ("Role?maxSize=1", "read and alter permissions"),
    ("Team?maxSize=1", "read teams"),
    ("Contact/layout/list", "read and alter screen layouts"),
)


#: The names a CRM's address goes by, in a credential file and in the environment.
ADDRESS_KEYS = ("ESPO_ADMIN_BASE", "ADMIN_BASE", "ESPO_BASE_URL")


def _stop(message: str) -> SystemExit:
    print(message, file=sys.stderr)
    return SystemExit(2)


def checked_address(base: str) -> str:
    """``base`` unchanged, or exit 2 when a credential may not be sent to it.

    Refused: anything but ``https://`` (the password or key would travel
    unencrypted; no script needs an ``http://`` CRM, not even a local one) and
    an address that carries a sign-in, which every "CRM: …" line would print.
    The message names the host alone. An empty address passes: each caller
    says for itself that nothing is configured."""
    text = (base or "").strip()
    if not text:
        return base
    has_sign_in = "@" in text
    try:
        parts = urlsplit("https://" + text.rsplit("@", 1)[1] if has_sign_in else text)
        scheme, host = parts.scheme.lower(), parts.hostname or ""
    except ValueError:
        scheme, host = "", ""
    shown = host or "(no host could be read)"
    if has_sign_in:
        raise _stop(f"REFUSING: the CRM address for {shown} contains a sign-in. Give the address "
                    "alone, https://HOST. Nothing was sent.")
    if scheme != "https" or not host:
        raise _stop(f"REFUSING: the CRM address for {shown} does not begin with https://. "
                    "Nothing was sent.")
    return base


def load_env(path: Path | None = None, *, prefer_file: bool = False) -> dict[str, str]:
    """Read ``.env`` directly. These are developer credentials, deliberately
    absent from ``core.config.Settings`` — the application itself must never be
    able to change the CRM's structure.

    ``path`` names another chapter's credential file (``~/.config/cbm-boston/boston.env``)
    in place of the repository's ``.env``; with ``prefer_file`` its values beat
    the process environment, so a stale export cannot silently redirect a run
    at crm-test. The CRM's address then comes from the file or not at all: a
    file that names none is refused, never completed from the environment
    (#159). A run with no file named (a web console) is unchanged."""
    env = dict(os.environ)
    if prefer_file:
        for key in ADDRESS_KEYS:
            env.pop(key, None)
    path = path or REPO / ".env"
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                key, value = key.strip(), value.strip().strip('"').strip("'")
                if key.startswith("export "):
                    key = key[len("export "):].strip()
                if prefer_file:
                    env[key] = value
                else:
                    env.setdefault(key, value)
    if prefer_file and not any(env.get(key) for key in ADDRESS_KEYS):
        raise _stop(f"REFUSING: {path} names no CRM address (ESPO_ADMIN_BASE). It is never "
                    "taken from the environment instead. Nothing was sent.")
    return env


def credentials(env: dict[str, str]) -> tuple[str, str, str]:
    """(CRM address, user name, password); the address is checked here, before
    any caller can print it or sign in to it (:func:`checked_address`)."""
    base = env.get("ESPO_ADMIN_BASE") or env.get("ADMIN_BASE") or ""
    user = env.get("ESPO_ADMIN_USER") or env.get("ADMIN_USER") or ""
    password = env.get("ESPO_ADMIN_PASS") or env.get("ADMIN_PASS") or ""
    return checked_address(base.rstrip("/")), user, password


async def connect(env: dict[str, str]) -> tuple[EspoClient, dict[str, Any]]:
    """Log in and return the client plus the account's own profile.

    Raises SystemExit with the documented exit codes rather than a traceback,
    because the caller is usually a person trying to find out why something is
    refused and a stack trace answers nothing.
    """
    base, user, password = credentials(env)
    if not (base and user and password):
        print(
            "No admin credential configured. Set ESPO_ADMIN_BASE, ESPO_ADMIN_USER\n"
            "and ESPO_ADMIN_PASS (in .env for crm-test) — see SETUP.md in this\n"
            "skill directory for creating the account itself.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    # Catch an unsubstituted example before spending a login on it. Otherwise the
    # CRM rejects the placeholder as a password and the message sends you hunting
    # for two-factor authentication, which is a genuinely expensive wrong turn.
    placeholders = [
        name if name == "ESPO_ADMIN_PASS" else f"{name}={value}"
        for name, value in (("ESPO_ADMIN_BASE", base), ("ESPO_ADMIN_USER", user),
                            ("ESPO_ADMIN_PASS", password))
        if value.startswith("<") and value.endswith(">")
    ]
    if placeholders:
        print(
            "These are still the example placeholders, not real values:\n  "
            + "\n  ".join(placeholders)
            + "\n\nPut real values in .env rather than on the command line — "
              "that keeps\nthe password out of your shell history and out of "
              "anything this prints.\nSee SETUP.md in this skill directory.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    try:
        name, token = await login_token(base, user, password, 30)
    except AuthError as exc:
        print(
            f"{base}: login rejected for {user} ({exc}).\n"
            "If the password is definitely right, check two-factor "
            "authentication — a service account cannot answer a challenge, and "
            "the failure looks identical to a bad password.",
            file=sys.stderr,
        )
        raise SystemExit(2) from exc
    except EspoError as exc:
        print(f"{base}: could not be reached ({exc}).", file=sys.stderr)
        raise SystemExit(3) from exc
    client = EspoClient.for_user_token(base, name, token)
    profile = (await client.app_user()).get("user", {})
    return client, profile


class Refused(Exception):
    """A state a script will not act on; nothing was written. ``code`` is the exit code."""

    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


class RoleRulesChanged(EspoError):
    """A role was saved, but its field rules read back with another meaning.
    ``after`` is the role as read back."""

    def __init__(self, message: str, after: dict[str, Any]) -> None:
        super().__init__(message)
        self.after = after


def object_field_data(field_data: Any, role_name: str = "role") -> Any:
    """A role's field rules as EspoCRM 10 accepts them on a save.

    A role whose rules were last saved by an older EspoCRM can store an entity
    with no field rules as an empty list (``"CSession": []``), and the whole
    ``fieldData`` as ``[]`` when it has none at all. EspoCRM 10 validates the
    stored field rules on every save of the role, even one that sends only
    ``data``, and refuses a list: HTTP 400 "Bad field-level data. Should be
    object." (Cleveland's production, 12-19-26 01:44 and 12-22-26; #115, #159).
    Each empty list becomes an empty object; no rule's content changes. A list
    with something in it is not a field rule these scripts understand, so it
    refuses.
    """
    if field_data is None:
        return None
    if isinstance(field_data, list):
        if field_data:
            raise Refused(f"The {role_name}'s field rules (fieldData) are a non-empty "
                          "list, not an object. Nothing was changed; a person looks.", code=2)
        return {}
    if not isinstance(field_data, dict):
        raise Refused(f"The {role_name}'s field rules (fieldData) are "
                      f"{type(field_data).__name__}, not an object. Nothing was changed.", code=2)
    out: dict[str, Any] = {}
    for scope, rules in field_data.items():
        if isinstance(rules, list):
            if rules:
                raise Refused(f"The {role_name}'s field rules for {scope} are a non-empty "
                              "list, not an object. Nothing was changed; a person looks.", code=2)
            rules = {}
        out[scope] = rules
    return out


def same_field_data(a: Any, b: Any) -> bool:
    """Field rules compared by meaning: an entity with no rules is the same
    whether stored as ``[]``, ``{}``, ``null`` or not at all."""
    def rules(fd: Any) -> dict[str, Any]:
        if not isinstance(fd, dict):
            return {}
        return {k: v for k, v in fd.items() if v not in (None, [], {})}
    if isinstance(a, list) and a or isinstance(b, list) and b:
        return a == b
    return rules(a) == rules(b)


async def save_role(client: Any, role: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """Save ``body`` on ``role`` and return the role as read back.

    **Every script that updates a Role saves it through here** (#159;
    ``tests/test_role_scripts.py`` fails on one that does not). ``role`` is the
    role as ``client.get("Role", id)`` returned it. Its field rules go with
    every save, as objects (:func:`object_field_data`): the ones in ``body``
    when the caller changes them, else the role's own, unchanged in meaning.

    Raises :class:`Refused` before writing when the rules cannot be sent
    safely, and :class:`RoleRulesChanged` when they read back with another
    meaning. The caller checks the part it changed on the returned role.
    """
    name = role.get("name") or "role"
    if "fieldData" not in body and "fieldData" not in role:
        raise Refused(f"The {name} was read without its field rules (fieldData), so it "
                      "cannot be saved safely. Nothing was changed.", code=2)
    payload = dict(body)
    field_data = object_field_data(body.get("fieldData", role.get("fieldData")), name)
    if field_data is None:
        payload.pop("fieldData", None)
    else:
        payload["fieldData"] = field_data
    await client.update("Role", role["id"], payload)
    after = await client.get("Role", role["id"])
    if not same_field_data(after.get("fieldData"), field_data):
        raise RoleRulesChanged(f"the {name} was saved, but its field rules (fieldData) "
                               "read back changed; a person looks", after)
    return after


async def probe(client: EspoClient, path: str) -> int:
    resp = await client._request(
        "GET", f"{client._base}/{path}", op=f"probe {path}"
    )
    return resp.status_code


async def cmd_whoami(env: dict[str, str]) -> int:
    base, _, _ = credentials(env)
    client, profile = await connect(env)
    kind = profile.get("type")
    print(f"CRM:  {base}")
    print(f"User: {profile.get('userName')} (type={kind})\n")

    worst = 0
    for path, meaning in PROBES:
        try:
            code = await probe(client, path)
        except EspoError as exc:
            print(f"  ???  {path:44} {exc}")
            worst = max(worst, 3)
            continue
        mark = "ok " if code == 200 else "NO "
        print(f"  {mark} {code}  {path:40} — {meaning}")

    if kind != "admin":
        print(
            f"\nThis is a {kind}-type account, so structural changes will be "
            "refused.\nEspoCRM has no partial administrator: a regular user with "
            "every role\nattached is still 403 on Admin/*. See SETUP.md.",
            file=sys.stderr,
        )
        return 2
    print("\nAdmin-type credential. Structural changes can be applied with this.")
    return worst


async def cmd_probe(env: dict[str, str], path: str) -> int:
    client, profile = await connect(env)
    code = await probe(client, path)
    print(f"{code}  GET {path}   (as {profile.get('userName')}, type={profile.get('type')})")
    if code == 403:
        print(
            "\n403 is a refusal, not an absence. Read it as 'this credential may "
            "not',\nnever as 'this does not exist' — the two are indistinguishable "
            "at the\ntransport layer and confusing them has cost this project real time."
        )
    return 0 if code < 400 else 1


async def cmd_metadata(env: dict[str, str], key: str) -> int:
    client, _ = await connect(env)
    print(json.dumps(await client.metadata(key), indent=2, sort_keys=True))
    return 0


async def main() -> int:
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    env = load_env()
    command, rest = args[0], args[1:]
    if command == "whoami":
        return await cmd_whoami(env)
    if command == "probe" and rest:
        return await cmd_probe(env, rest[0])
    if command == "metadata" and rest:
        return await cmd_metadata(env, rest[0])
    print(f"Unknown command {command!r}. Try --help.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
