"""Give the Sponsor Manager Role the Partner Manager Role's session access (#115).

Funder Management runs as the signed-in funder manager, so a manager whose
role has no ``CSession`` entry cannot load or record a funder's sessions. The
Partner Manager Role has one (on the Association's CRM: create yes, read all,
edit team, delete no, stream all). Partner and Funder Management never differ
(Doug, 10-11-26), so the Sponsor Manager Role gets the same entry. Doug's go
for the Association, 12-18-26, applied 23:09 that day; Cleveland's production
waits on its dry run (Doug, 12-18-26 23:30).

**What it changes, and nothing else.** One key of one role: the Sponsor
Manager Role's ``data["CSession"]``. Every other entry in that role, its field
rules (``fieldData``) and every other role are left exactly as they are, and
the read-back after the write proves it.

**Copied, not hard-coded.** The new entry is the Partner Manager Role's own
``CSession`` entry on the same CRM, so the two managers' access cannot drift.
When that entry differs from the Association's, the dry run says so, and
``--apply`` refuses until ``--accept-different-source`` is given: a person
decides whether a different partner grant should be copied.

**Refuses rather than overwrites.** A Sponsor Manager Role that already holds
a ``CSession`` entry different from the source is left alone; a role missing,
or two roles with one name, stop the run before anything is written.

**The undo copy.** A production web console has no disk that outlives it, so
the run prints the role's previous ``data`` and ``fieldData`` in full, between
``BEGIN UNDO COPY`` and ``END UNDO COPY``, in the dry run and again in the
apply before it writes. Copy that block out of the console and keep it. The
undo itself needs only the previous ``CSession`` value, printed as one short
``--undo`` command.

Inside a deployed web container (where the administrator credential is)::

    cd /app && ESPO_ADMIN_BASE="$ESPO_BASE_URL" ESPO_ADMIN_USER="$ESPO_PROVISION_USERNAME" \\
      ESPO_ADMIN_PASS="$ESPO_PROVISION_PASSWORD" PYTHONPATH=/app .venv/bin/python \\
      scripts/grant_sponsor_session_access.py                                   # dry run
    ... scripts/grant_sponsor_session_access.py --apply --production --expect <fingerprint>
    ... scripts/grant_sponsor_session_access.py --undo absent                   # undo, dry run
    ... scripts/grant_sponsor_session_access.py --undo absent --apply --production

From a workstation, under ``scripts/run_with_admin.py --env <chapter env>``.

Exit codes (those of ``apply_crm_plan.py``)::

    0  done, already done, or a dry run that found work it may do
    1  refused (the role holds a different entry) or the read-back disagreed
    2  credential, usage or guard problem; nothing was written
    3  could not be checked (transport failure); state is UNKNOWN
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from core.espo import EspoClient, EspoError  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from espo_admin import connect, credentials, load_env  # noqa: E402

ENTITY = "CSession"
SOURCE_ROLE = "Partner Manager Role"
TARGET_ROLE = "Sponsor Manager Role"
# What the Partner Manager Role held on the Association's CRM, read 12-18-26.
# Used only to warn; the entry written is always the source role's own.
ASSOCIATION_ENTRY: dict[str, str] = {
    "create": "yes", "read": "all", "edit": "team", "delete": "no", "stream": "all",
}
ABSENT = "absent"
ENTITY_MISSING = object()   # the role has no key for the entity at all


class Refused(Exception):
    """A state this script will not act on. ``code`` is the exit code."""

    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


# --- Pure decisions (tested without a CRM) --------------------------------------

def is_gap(entry: Any) -> bool:
    """The role holds no access to the entity: no key, or EspoCRM's ``false``."""
    return entry is None or entry is False


def decide(source_entry: Any, target_data: dict[str, Any]) -> str:
    """``"grant"`` or ``"done"``; raises :class:`Refused` otherwise."""
    if not isinstance(source_entry, dict) or not source_entry:
        raise Refused(f"The {SOURCE_ROLE} has no {ENTITY} entry to copy "
                      f"({source_entry!r}). Nothing was changed.", code=2)
    current = target_data.get(ENTITY)
    if current == source_entry:
        return "done"
    if is_gap(current):
        return "grant"
    raise Refused(
        f"The {TARGET_ROLE} already holds a different {ENTITY} entry:\n"
        f"  {TARGET_ROLE}: {json.dumps(current, sort_keys=True)}\n"
        f"  {SOURCE_ROLE}: {json.dumps(source_entry, sort_keys=True)}\n"
        "This script never overwrites one. Nothing was changed; a person decides.")


def granted_data(target_data: dict[str, Any], source_entry: dict[str, Any]) -> dict[str, Any]:
    data = dict(target_data)
    data[ENTITY] = dict(source_entry)
    return data


def parse_undo(value: str) -> Any:
    """``absent`` removes the key; anything else is the JSON of the old entry."""
    if value.strip() == ABSENT:
        return ABSENT
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise Refused(f"--undo takes '{ABSENT}' or the old entry as JSON "
                      f"(false, or an object): {exc}", code=2) from exc
    if parsed is not False and not isinstance(parsed, dict):
        raise Refused(f"--undo takes '{ABSENT}', false or an object, not {parsed!r}.", code=2)
    return parsed


def restored_data(target_data: dict[str, Any], previous: Any) -> dict[str, Any]:
    data = dict(target_data)
    if previous == ABSENT:
        data.pop(ENTITY, None)
    else:
        data[ENTITY] = previous
    return data


def undo_argument(entry: Any) -> str:
    """The ``--undo`` value that puts ``entry`` back, shell-quoted."""
    if ENTITY_MISSING is entry:
        return ABSENT
    return "'" + json.dumps(entry, sort_keys=True, separators=(",", ":")) + "'"


def fingerprint(mode: str, source: dict[str, Any] | None, target: dict[str, Any],
                new_data: dict[str, Any]) -> str:
    """A hash of the work and of the role it lands on: a change to either
    between the dry run and the apply (someone editing the role in the CRM)
    gives a different fingerprint, and ``--expect`` refuses."""
    blob = json.dumps({
        "mode": mode,
        "source": None if source is None else {"id": source.get("id"),
                                                ENTITY: (source.get("data") or {}).get(ENTITY)},
        "target": {"id": target.get("id"), "data": target.get("data") or {},
                   "fieldData": target.get("fieldData")},
        "new": new_data,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def undo_copy(role: dict[str, Any]) -> str:
    body = json.dumps({"role": role.get("name"), "id": role.get("id"),
                       "data": role.get("data") or {}, "fieldData": role.get("fieldData")},
                      indent=2, sort_keys=True)
    return f"----- BEGIN UNDO COPY: {role.get('name')} before this run -----\n{body}\n" \
           f"----- END UNDO COPY -----"


# --- The CRM -------------------------------------------------------------------

async def find_role(client: EspoClient, name: str) -> dict[str, Any]:
    page = await client.list("Role", where=[{"type": "equals", "attribute": "name", "value": name}],
                             select="id,name", max_size=5)
    rows = [r for r in page.get("list", []) if r.get("name") == name]
    if not rows:
        raise Refused(f"There is no role named '{name}' on this CRM. Nothing was changed.", code=2)
    if len(rows) > 1:
        raise Refused(f"There are {len(rows)} roles named '{name}' on this CRM; this script "
                      "will not guess which one. Nothing was changed.", code=2)
    return await client.get("Role", rows[0]["id"])


def object_field_data(field_data: Any) -> Any:
    """The role's field rules as EspoCRM 10 accepts them on a save.

    A role whose rules were last saved by an older EspoCRM stores an entity
    with no field rules as an empty list (``"CSession": []``), and the whole
    ``fieldData`` as ``[]`` when it has none at all. EspoCRM 10 validates the
    stored field rules on every save of the role, even one that sends only
    ``data``, and refuses a list: HTTP 400 "Bad field-level data. Should be
    object." (Cleveland's production, 12-19-26 01:44). Each empty list becomes
    an empty object; no rule's content changes. A list with something in it is
    not a field rule this script understands, so it refuses.
    """
    if field_data is None:
        return None
    if isinstance(field_data, list):
        if field_data:
            raise Refused(f"The {TARGET_ROLE}'s field rules (fieldData) are a non-empty "
                          "list, not an object. Nothing was changed; a person looks.", code=2)
        return {}
    if not isinstance(field_data, dict):
        raise Refused(f"The {TARGET_ROLE}'s field rules (fieldData) are "
                      f"{type(field_data).__name__}, not an object. Nothing was changed.", code=2)
    out: dict[str, Any] = {}
    for scope, rules in field_data.items():
        if isinstance(rules, list):
            if rules:
                raise Refused(f"The {TARGET_ROLE}'s field rules for {scope} are a non-empty "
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


async def write_and_verify(client: EspoClient, role: dict[str, Any],
                           new_data: dict[str, Any]) -> list[str]:
    """Write the role's data, read it back, and return what disagrees.

    The role's own field rules go with the data, as objects
    (:func:`object_field_data`), because EspoCRM 10 refuses a save while the
    stored rules hold an empty list. Their content is sent unchanged."""
    payload: dict[str, Any] = {"data": new_data}
    field_data = object_field_data(role.get("fieldData"))
    if field_data is not None:
        payload["fieldData"] = field_data
    await client.update("Role", role["id"], payload)
    after = await client.get("Role", role["id"])
    problems = []
    adata = after.get("data") or {}
    if adata.get(ENTITY) != new_data.get(ENTITY):
        problems.append(f"{ENTITY} read back as {adata.get(ENTITY)!r}, "
                        f"wanted {new_data.get(ENTITY)!r}")
    before = role.get("data") or {}
    moved = sorted(k for k in set(before) | set(adata)
                   if k != ENTITY and before.get(k) != adata.get(k))
    if moved:
        problems.append(f"other entries changed: {moved}")
    if not same_field_data(after.get("fieldData"), role.get("fieldData")):
        problems.append("the role's field rules (fieldData) changed")
    return problems


async def rebuild(client: EspoClient) -> int:
    resp = await client._request("POST", f"{client._base}/Admin/rebuild", op="rebuild", json_body={})
    return resp.status_code


async def run(client: EspoClient, args: argparse.Namespace, out=print) -> int:
    target = await find_role(client, TARGET_ROLE)
    tdata = dict(target.get("data") or {})
    object_field_data(target.get("fieldData"))   # refuses, in the dry run too, rules it cannot send
    current = tdata.get(ENTITY, ENTITY_MISSING)
    shown = "(no entry)" if current is ENTITY_MISSING else json.dumps(current, sort_keys=True)

    if args.undo is not None:
        previous = parse_undo(args.undo)
        source, differs = None, False
        new_data = restored_data(tdata, previous)
        out(f"UNDO: {TARGET_ROLE} {ENTITY}")
        out(f"  now:   {shown}")
        out(f"  after: {'(no entry)' if previous == ABSENT else json.dumps(previous, sort_keys=True)}")
        if new_data == tdata:
            out("\nNothing to do: the role already holds that value.")
            return 0
    else:
        source = await find_role(client, SOURCE_ROLE)
        sentry = (source.get("data") or {}).get(ENTITY)
        out(f"{SOURCE_ROLE} {ENTITY}: {json.dumps(sentry, sort_keys=True)}")
        out(f"{TARGET_ROLE} {ENTITY}: {shown}")
        verdict = decide(sentry, tdata)
        if verdict == "done":
            out(f"\nNothing to do: the {TARGET_ROLE} already holds the {SOURCE_ROLE}'s entry.")
            return 0
        differs = sentry != ASSOCIATION_ENTRY
        if differs:
            out(f"\nNOTE: this {SOURCE_ROLE}'s {ENTITY} entry differs from the Association's "
                f"({json.dumps(ASSOCIATION_ENTRY, sort_keys=True)}).\n"
                "The entry copied is this CRM's own. --apply needs --accept-different-source.")
        new_data = granted_data(tdata, sentry)
        out(f"\nWOULD set {TARGET_ROLE} {ENTITY} -> {json.dumps(sentry, sort_keys=True)}"
            if not args.apply else
            f"\nSetting {TARGET_ROLE} {ENTITY} -> {json.dumps(sentry, sort_keys=True)}")
        out("Every other entry and the field rules stay as they are.")

    mode = "undo" if args.undo is not None else "grant"
    fp = fingerprint(mode, source, target, new_data)
    out("\n" + undo_copy(target))
    out(f"\nTo undo, keep the copy above, and run with:  --undo {undo_argument(current)}")

    if not args.apply:
        flags = " --accept-different-source" if args.undo is None and differs else ""
        undo = f" --undo {args.undo!r}" if args.undo is not None else ""
        out(f"\nDry run only. Nothing changed.\nFingerprint: {fp}\n\nTo apply exactly this:\n"
            f"  ... scripts/grant_sponsor_session_access.py{undo} --apply --production "
            f"--expect {fp}{flags}")
        return 0
    if args.undo is None and differs and not args.accept_different_source:
        raise Refused("The source entry differs from the Association's; pass "
                      "--accept-different-source once a person has read it. Nothing was changed.",
                      code=2)
    if args.expect and args.expect != fp:
        raise Refused(f"The work has moved: expected {args.expect}, now {fp}. Nothing was "
                      "changed. Run the dry run again and read it.", code=2)

    problems = await write_and_verify(client, target, new_data)
    if problems:
        out("\nREAD-BACK DISAGREES:\n  ! " + "\n  ! ".join(problems))
        out("Put the role back with the undo command above, then look.")
        return 1
    out(f"\nWritten and read back: {ENTITY} as intended, every other entry and the "
        "field rules unchanged.")
    status = await rebuild(client)
    out(f"rebuild -> HTTP {status}")
    if status >= 300:
        return 1
    out("\nStill owed: check Funder Management as a real funder manager (not an "
        "administrator,\nwho bypasses every role).")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="write (default: dry run)")
    parser.add_argument("--production", action="store_true",
                        help="acknowledge that the target is not crm-test")
    parser.add_argument("--expect", metavar="FINGERPRINT",
                        help="refuse unless the dry run printed this fingerprint")
    parser.add_argument("--accept-different-source", action="store_true",
                        help="copy a Partner Manager Role entry that differs from the Association's")
    parser.add_argument("--undo", metavar="ENTRY",
                        help=f"put back the old {ENTITY} entry: '{ABSENT}', false or its JSON")
    return parser.parse_args(argv)


def production_guard(base: str, args: argparse.Namespace) -> str | None:
    if args.apply and "crm-test" not in base and not args.production:
        return (f"Target is {base}, which is not crm-test. A change to a live CRM is "
                "made on Doug's go,\nfrom inside the deployed web container. If that "
                "is where you are, pass --production.")
    return None


async def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    env = load_env()
    base, _, _ = credentials(env)
    refusal = production_guard(base, args)
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    try:
        client, profile = await connect(env)
    except SystemExit as exc:
        return int(exc.code or 2)
    if profile.get("type") != "admin":
        print(f"{profile.get('userName')} is type={profile.get('type')}; role changes "
              "need an Admin-type account.", file=sys.stderr)
        return 2
    print(f"CRM:  {base}\nUser: {profile.get('userName')} (type=admin)")
    print(f"Mode: {'APPLY' if args.apply else 'DRY RUN - nothing will change'}\n")
    try:
        return await run(client, args)
    except Refused as exc:
        print(f"\nREFUSED: {exc}", file=sys.stderr)
        return exc.code
    except EspoError as exc:
        print(f"\nCould not complete: {exc}\nState is UNKNOWN - run the dry run again to "
              "see where it got to.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
