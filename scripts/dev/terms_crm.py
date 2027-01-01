"""A small CRM that answers over HTTP, for the terms at sign-in (#177).

Used by the local copy ``scripts/dev/terms_at_sign_in_preview.py`` and by its
browser test, so that the application under review is the real one: it signs
people in, reads and writes through its own CRM client, and knows nothing of
this file. Records live in memory until the server stops.

It answers the sign-in (any password, and the name before the @ is enough), lists with the clauses the application
sends, single records, writes and field definitions. ``FAULTS`` switches on a
failure: ``"down"`` refuses everything but the sign-in, ``"user-write"``
refuses a write to a User, ``"contact-write"`` one to a Contact.

The people are invented; every address is on ``example.com``.
"""
from __future__ import annotations

import base64
import copy
import itertools
import re
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

FIELD = "cTermsAcceptedOn"
CONSENTS = ("cTermsOfUseAccepted", "cPrivacyPolicyAccepted", "cCodeOfConductAccepted")
TICKS = ("termsAccepted", "mentorCodeAccepted", "ethicsAgreementAccepted")
SERVICE = "service.account"
AT = "@example.com"
FAULTS: set[str] = set()

TEAMS = {"t-mentor": "Mentor Team", "t-mentoradmin": "Mentor Administration Team"}

#: (id, user name, name, administrator, teams, the User's date, the profile:
#: None, or (type, the Contact's date, the three consents, the three ticks)).
PEOPLE: tuple[tuple, ...] = (
    ("u-maya", "maya.owes", "Maya Osei", False, ("t-mentor", "t-mentoradmin"), None, ("Mentor", None, False, False)),
    ("u-ravi", "ravi.again", "Ravi Lindqvist", False, ("t-mentor",), "2026-03-15", ("Mentor", "2026-03-15", True, True)),
    ("u-ines", "ines.accepted", "Ines Calder", False, ("t-mentor",), "2026-12-20", ("Member", "2026-12-20", True, True)),
    ("u-otto", "otto.admin", "Otto Brandt", True, (), None, None),
    ("u-tess", "tess.form", "Tess Moreau", False, ("t-mentor",), None, ("Mentor", "2026-12-28", True, True)),
    ("u-gil", "gil.ticked", "Gil Navarro", False, ("t-mentor",), None, ("Mentor", None, True, True)),
)


def records() -> dict[str, dict[str, dict[str, Any]]]:
    out: dict[str, dict[str, dict[str, Any]]] = {
        "User": {}, "CMentorProfile": {}, "Contact": {}, "CActionLog": {}, "Note": {},
        "Team": {i: {"id": i, "name": n} for i, n in TEAMS.items()}}
    out["User"]["u-service"] = _user("u-service", SERVICE, "Service Account", True, (), "2026-01-02")
    for uid, user_name, name, admin, teams, day, profile in PEOPLE:
        out["User"][uid] = _user(uid, user_name + AT, name, admin, teams, day)
        if profile is None:
            continue
        kind, contact_day, consents, ticks = profile
        pid, cid = uid.replace("u-", "p-"), uid.replace("u-", "c-")
        first, last = name.split(" ", 1)
        out["CMentorProfile"][pid] = {
            "id": pid, "name": name, "mentorStatus": "Active", "mentorType": kind, "cbmEmail": f"{user_name}@example.com",
            "contactRecordId": cid, "contactRecordName": name, "assignedUserId": uid, "assignedUserName": name,
            "assignedUsersIds": [uid], "assignedUsersNames": {uid: name}, "recordStatus": "Complete",
            "createdAt": "2026-02-03 15:00:00", "modifiedAt": "2026-02-03 15:00:00", "trainingCompleted": True,
            **dict.fromkeys(TICKS, ticks)}
        out["Contact"][cid] = {
            "id": cid, "name": name, "firstName": first, "lastName": last, "emailAddress": f"{user_name}@example.com",
            "cContactType": [kind], FIELD: contact_day, **dict.fromkeys(CONSENTS, consents)}
    return out


def _user(uid: str, user_name: str, name: str, admin: bool, teams: tuple, day: Any) -> dict[str, Any]:
    first, last = name.split(" ", 1)
    return {"id": uid, "userName": user_name, "name": name, "firstName": first, "lastName": last,
            "type": "admin" if admin else "regular", "isActive": True, "emailAddress": user_name if AT in user_name else "",
            "teamsIds": list(teams), "teamsNames": {t: TEAMS[t] for t in teams}, "rolesIds": [], "rolesNames": {},
            "createdAt": "2026-02-03 15:00:00", "lastAccess": "2026-12-30 15:00:00", FIELD: day}


_DATE, _BOOL = {"type": "date"}, {"type": "bool"}
FIELDS: dict[str, dict[str, Any]] = {
    "User": {FIELD: _DATE, "type": {"type": "enum"}, "isActive": _BOOL},
    "Contact": {FIELD: _DATE, **{n: _BOOL for n in CONSENTS}},
    "CMentorProfile": {
        **{n: _BOOL for n in (*TICKS, "trainingCompleted")},
        "mentorStatus": {"type": "enum", "options": ["Candidate", "Provisional", "Approved", "Active", "Inactive"]},
        "mentorType": {"type": "enum", "options": ["Mentor", "Co-Mentor", "Member"]},
        "recordStatus": {"type": "enum", "options": ["Complete", "Incomplete"]}},
    "CActionLog": {"name": {"type": "varchar"}},
}

DB: dict[str, dict[str, dict[str, Any]]] = {}
_ids = itertools.count(1)


def reset() -> None:
    DB.clear()
    DB.update(copy.deepcopy(records()))
    FAULTS.clear()


reset()


def _clauses(params: Any) -> list[dict[str, Any]]:
    """``where[0][value][1][attribute]=x`` back into nested clauses."""
    root: dict[str, Any] = {}
    for key, value in params:
        if not key.startswith("where["):
            continue
        node, path = root, re.findall(r"\[([^\]]*)\]", key)
        for i, part in enumerate(path):
            part = part or str(len(node))
            if i == len(path) - 1:
                node[part] = value
            else:
                node = node.setdefault(part, {})

    def listed(node: Any) -> Any:
        if not isinstance(node, dict):
            return node
        if node and all(k.isdigit() for k in node):
            return [listed(node[k]) for k in sorted(node, key=int)]
        return {k: listed(v) for k, v in node.items()}
    got = listed(root)
    return got if isinstance(got, list) else []


def _matches(row: dict[str, Any], c: dict[str, Any]) -> bool:
    kind, have, want = c.get("type"), row.get(c.get("attribute") or ""), c.get("value")
    if kind in ("or", "and"):
        return (any if kind == "or" else all)(_matches(row, x) for x in want or [])
    if kind == "isTrue":
        return have is True
    if kind == "isFalse":
        return have is not True
    if kind == "isNull":
        return have in (None, "")
    if kind == "isNotNull":
        return have not in (None, "")
    if kind in ("in", "notIn"):
        return (str(have) in (want or [])) == (kind == "in")
    if kind in ("equals", "notEquals"):
        return (str(have) == str(want)) == (kind == "equals")
    if kind == "contains":
        return str(want).lower() in str(have or "").lower()
    if kind in ("before", "after"):
        return bool(have) and ((str(have) < str(want)) if kind == "before" else (str(have) > str(want)))
    return False


def _who(request: Request) -> dict[str, Any] | None:
    raw = request.headers.get("espo-authorization")
    if not raw:
        return None
    name = base64.b64decode(raw).decode().split(":", 1)[0]
    return next((u for u in DB["User"].values() if name.lower() in (u["userName"].lower(), u["userName"].lower().removesuffix(AT))), None)


app = FastAPI()


@app.middleware("http")
async def _faults(request: Request, call_next):
    path, writes = request.url.path, request.method in ("PUT", "POST")
    sign_in = path.endswith("/App/user") and not request.headers.get("espo-authorization-by-token")
    if ("down" in FAULTS and not sign_in
            or "user-write" in FAULTS and writes and "/User/" in path
            or "contact-write" in FAULTS and writes and "/Contact/" in path):
        return JSONResponse({}, status_code=503)
    return await call_next(request)


@app.get("/api/v1/App/user")
async def app_user(request: Request):
    user = _who(request)
    if user is None:
        raise HTTPException(401)
    return {"user": user, "token": "token-" + user["id"], "acl": {"table": {}}}


@app.get("/api/v1/Metadata")
async def metadata(key: str = ""):
    if key == "scopes":
        return {e: {"entity": True} for e in DB}
    part = key.split(".")
    if part[0] != "entityDefs" or len(part) < 2:
        return JSONResponse({})
    have: Any = {"fields": FIELDS.get(part[1], {}), "links": {}}
    for name in part[2:]:
        have = (have or {}).get(name) if isinstance(have, dict) else None
    return JSONResponse(have)


@app.get("/api/v1/{entity}")
async def listing(entity: str, request: Request):
    params = list(request.query_params.multi_items())
    clauses = _clauses(params)
    rows = [r for r in DB.get(entity, {}).values() if all(_matches(r, c) for c in clauses)]
    by = request.query_params.get("orderBy")
    if by:
        rows.sort(key=lambda r: str(r.get(by) or ""), reverse=request.query_params.get("order") == "desc")
    start, size = int(request.query_params.get("offset", 0)), int(request.query_params.get("maxSize", 50))
    return {"total": len(rows), "list": rows[start:start + size]}


@app.get("/api/v1/{entity}/{record_id}")
async def single(entity: str, record_id: str):
    row = DB.get(entity, {}).get(record_id)
    if row is None:
        raise HTTPException(404)
    return row


@app.put("/api/v1/{entity}/{record_id}")
async def update(entity: str, record_id: str, request: Request):
    row = await single(entity, record_id)
    row.update(await request.json())
    return row


@app.post("/api/v1/{entity}")
async def create(entity: str, request: Request):
    row = {"id": f"{entity.lower()}-{next(_ids)}", **(await request.json())}
    DB.setdefault(entity, {})[row["id"]] = row
    return row


@app.get("/api/v1/{entity}/{record_id}/{link}")
async def related(entity: str, record_id: str, link: str):
    if record_id == "layout":
        return []
    return {"total": 0, "list": []}
