"""A local copy of User Administration, for checking the page on screen.

Runs the real application (``core.app.create_app``) with the real ``users/``
router, service and frontend, over an in-memory CRM of six accounts: two
regular, one administrator, one API user, one login that is on a mentor
profile, and one inactive. The signed-in person is a CRM administrator. No
CRM, no database, no sign-in: nothing here touches a live system, and every
change lasts only until the server stops.

Start it (from the repository root)::

    uv run python scripts/dev/user_admin_preview.py            # every UI switch on
    uv run python scripts/dev/user_admin_preview.py --ui off   # every UI switch off
    uv run python scripts/dev/user_admin_preview.py --accounts 260   # a long list, to see it scroll

Then open ``http://localhost:8991/users/``. ``/preview/log`` lists the writes
the page has sent (each ``PUT`` with its fields), newest last.

The account ``joe.mentor@rbm.test`` is on a mentor profile, so changing its
user name is refused in words (ruling U3). No account can be created: the page
has no control for it and ``POST /users/api/users`` answers 405.
"""
from __future__ import annotations

import argparse
import copy
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 8991
UI_SWITCHES = ("UI_LOOK", "UI_POPUPS", "UI_HEADER", "UI_GRIDS")
ADMIN = {"userId": "u-admin", "userName": "pat.admin@rbm.test", "name": "Pat Rivera",
         "isAdmin": True, "teams": ["System Management Team"], "token": "preview"}

TEAMS = [{"id": "t-mentor", "name": "Mentor Team"},
         {"id": "t-clientadmin", "name": "Client Administration Team"},
         {"id": "t-mentoradmin", "name": "Mentor Administration Team"},
         {"id": "t-marketing", "name": "Marketing Admin Team"},
         {"id": "t-system", "name": "System Management Team"}]
ROLES = [{"id": "r-mentor", "name": "Mentor Role"},
         {"id": "r-api", "name": "Intake API Role"},
         {"id": "r-marketing", "name": "Marketing Admin Role"}]
TEAM_NAME = {t["id"]: t["name"] for t in TEAMS}
ROLE_NAME = {r["id"]: r["name"] for r in ROLES}


def _user(uid: str, user_name: str, first: str, last: str, utype: str = "regular", *,
          active: bool = True, teams: tuple[str, ...] = (), roles: tuple[str, ...] = (),
          position: str = "", title: str = "", phone: str = "", **more: Any) -> dict[str, Any]:
    email = user_name if "@" in user_name else ""
    return {
        "id": uid, "userName": user_name, "firstName": first, "lastName": last,
        "name": (first + " " + last).strip(), "salutationName": "", "middleName": "",
        "title": title, "gender": "", "type": utype, "isActive": active,
        "teamsIds": list(teams), "teamsNames": {t: TEAM_NAME[t] for t in teams},
        "teamsColumns": {t: {"role": position if i == 0 else ""} for i, t in enumerate(teams)},
        "defaultTeamId": teams[0] if teams else None,
        "defaultTeamName": TEAM_NAME[teams[0]] if teams else None,
        "rolesIds": list(roles), "rolesNames": {r: ROLE_NAME[r] for r in roles},
        "emailAddress": email,
        "emailAddressData": ([{"emailAddress": email, "primary": True, "optOut": False, "invalid": False}]
                             if email else []),
        "phoneNumber": phone,
        "phoneNumberData": ([{"phoneNumber": phone, "type": "Mobile", "primary": True,
                              "optOut": False, "invalid": False}] if phone else []),
        "createdAt": "2026-10-02 14:00:00", "lastAccess": "2026-12-12 15:30:00",
        "apiKey": None, "authMethod": None, **more,
    }


FIRST = ("Ada", "Ben", "Carla", "Dev", "Elena", "Farid", "Grace", "Hugo", "Ines", "Jamal", "Kira", "Luis",
         "Mona", "Nico", "Olga", "Priya", "Quinn", "Rosa", "Sam", "Tara")
LAST = ("Alvarez", "Brooks", "Chen", "Dunn", "Eze", "Fischer", "Garcia", "Hale", "Ito", "Jensen", "Kovacs",
        "Lopez", "Meyer", "Novak", "Okafor", "Pratt", "Reyes", "Silva", "Tran", "Usman", "Vance", "Wu", "Young")


def _more_users(extra: int) -> list[dict[str, Any]]:
    """``extra`` further accounts, so the list is long enough to scroll and
    to filter: mostly regular and active, some inactive, a few of each other
    type. The same every run."""
    out = []
    team_ids = [t["id"] for t in TEAMS]
    for n in range(extra):
        first, last = FIRST[n % len(FIRST)], LAST[(n * 7 + n // len(FIRST)) % len(LAST)]
        utype = "admin" if n % 29 == 3 else "api" if n % 37 == 5 else "portal" if n % 41 == 7 else "regular"
        name = f"{first.lower()}.{last.lower()}{n}"
        out.append(_user(
            f"u-x{n:03d}", name if utype == "api" else name + "@rbm.test", first, last, utype,
            active=n % 6 != 4, teams=() if utype in ("api", "portal") else (team_ids[n % len(team_ids)],),
            title="Mentor" if n % 3 == 0 else ""))
    return out


def _users(extra: int = 0) -> dict[str, dict[str, Any]]:
    rows = [
        _user("u-admin", "pat.admin@rbm.test", "Pat", "Rivera", "admin", teams=("t-system",),
              title="Chapter administrator", phone="+12165550101"),
        _user("u-joe", "joe.mentor@rbm.test", "Joe", "Mentor", teams=("t-mentor",), position="Lead",
              phone="+12165550102", cLinkedContactId="c-joe", cLinkedContactName="Joe Mentor"),
        _user("u-dana", "dana.whitfield@rbm.test", "Dana", "Whitfield",
              teams=("t-clientadmin", "t-mentoradmin"), title="Client coordinator", phone="+12165550103"),
        _user("u-mark", "mark.marketing@rbm.test", "Mark", "Bell", teams=("t-marketing",),
              roles=("r-marketing",)),
        _user("u-api", "intake.api", "", "Intake API", "api", roles=("r-api",),
              authMethod="ApiKey", apiKey="PREVIEW-KEY-NEVER-SHOWN"),
        _user("u-old", "lee.former@rbm.test", "Lee", "Former", active=False, teams=("t-mentor",),
              lastAccess="2026-03-04 12:00:00"),
    ] + _more_users(extra)
    return {r["id"]: r for r in rows}


class Crm:
    """The slice of EspoClient that User Administration calls, in memory."""

    def __init__(self, extra: int = 0) -> None:
        self.users = _users(extra)
        self.profiles = [{"id": "m-joe", "name": "Joe Mentor", "mentorStatus": "Active",
                          "cbmEmail": "joe.mentor@rbm.test", "assignedUserId": "u-joe",
                          "assignedUsersIds": ["u-joe"], "contactRecordId": "c-joe"}]
        self.log: list[dict[str, Any]] = []

    # --- reads ---

    def _matches(self, row: dict[str, Any], where: list[dict[str, Any]]) -> bool:
        for w in where or []:
            kind, attr, value = w.get("type"), w.get("attribute"), w.get("value")
            if kind == "or":
                if not any(self._matches(row, [x]) for x in value):
                    return False
            elif kind == "and":
                if not self._matches(row, value):
                    return False
            elif kind == "notEquals":
                if row.get(attr) == value:
                    return False
            elif kind == "equals":
                if row.get(attr) != value:
                    return False
            elif kind == "in":
                if row.get(attr) not in value:
                    return False
            elif kind == "contains":
                if str(value).lower() not in str(row.get(attr) or "").lower():
                    return False
            elif kind == "isTrue":
                if not row.get(attr):
                    return False
            elif kind == "isFalse":
                if row.get(attr):
                    return False
        return True

    async def list(self, entity: str, **kw: Any) -> dict[str, Any]:
        rows: list[dict[str, Any]]
        if entity == "User":
            rows = [copy.deepcopy(u) for u in self.users.values()
                    if self._matches(u, kw.get("where") or [])]
            key = kw.get("order_by") or "name"
            rows.sort(key=lambda r: str(r.get(key) or "").lower(), reverse=kw.get("order") == "desc")
        elif entity == "Team":
            rows = copy.deepcopy(TEAMS)
        elif entity == "Role":
            rows = copy.deepcopy(ROLES)
        elif entity == "CMentorProfile":
            rows = copy.deepcopy(self.profiles)
        else:
            rows = []
        total = len(rows)
        offset = int(kw.get("offset") or 0)
        size = int(kw.get("max_size") or 200)
        return {"total": total, "list": rows[offset:offset + size]}

    async def get(self, entity: str, rid: str, select: Any = None) -> dict[str, Any]:
        if entity == "User" and rid.endswith("/acl"):
            return {"table": {
                "CEngagement": {"read": "team", "edit": "own", "create": "no", "delete": "no"},
                "Contact": {"read": "team", "edit": "team", "create": "yes", "delete": "no"},
                "Lead": {"read": "no", "edit": "no", "create": "no", "delete": "no"},
            }, "assignmentPermission": "team", "exportPermission": "no"}
        if entity == "User":
            return copy.deepcopy(self.users[rid])
        if entity == "Role":
            return {"id": rid, "name": ROLE_NAME.get(rid, "Mentor Role"), "assignmentPermission": "team",
                    "data": {"CEngagement": {"read": "team", "edit": "own"}}}
        if entity == "Contact":
            return {"id": rid, "name": "Joe Mentor", "firstName": "Joe", "lastName": "Mentor",
                    "phoneNumber": "+12165550102"}
        if entity == "Preferences":
            return {"id": rid, "timeZone": "America/New_York", "dateFormat": "MM/DD/YYYY",
                    "signature": ""}
        return {"id": rid}

    async def find_one(self, entity: str, field: str, value: Any, select: Any = None) -> Any:
        rows = self.users.values() if entity == "User" else self.profiles if entity == "CMentorProfile" else []
        return next((copy.deepcopy(r) for r in rows if r.get(field) == value), None)

    async def list_related(self, entity: str, rid: str, link: str, select: Any = None,
                           **kw: Any) -> dict[str, Any]:
        if entity == "Team" and link == "roles":
            return {"list": [{"id": "r-mentor", "name": "Mentor Role"}] if rid == "t-mentor" else []}
        return {"list": []}

    async def layout(self, entity: str, name: str = "list") -> Any:
        if entity == "Preferences":
            return [{"label": "Locale", "rows": [[{"name": "timeZone"}, {"name": "dateFormat"}]]},
                    {"label": "General", "rows": [[{"name": "signature"}]]}]
        if name == "list":
            return [{"name": "name", "link": True}, {"name": "userName"}, {"name": "isActive"},
                    {"name": "type"}, {"name": "teams", "notSortable": True}]
        return [{"rows": [[{"name": "userName"}, {"name": "cLinkedContact"}],
                          [{"name": "name"}, {"name": "title"}],
                          [{"name": "emailAddress"}, {"name": "phoneNumber"}]]}]

    async def metadata(self, key: str) -> Any:
        if key == "scopes":
            return {"CEngagement": {"entity": True, "tab": True}, "Contact": {"entity": True, "tab": True},
                    "Lead": {"entity": True, "tab": True}}
        if key.startswith("entityDefs.User.fields"):
            return {"name": {"type": "personName"}, "type": {"type": "enum"},
                    "isActive": {"type": "bool"}, "teams": {"type": "linkMultiple"},
                    "userName": {"type": "varchar"}, "title": {"type": "varchar"},
                    "emailAddress": {"type": "email"},
                    "phoneNumber": {"type": "phone", "typeList": ["Mobile", "Office", "Home", "Other"]},
                    "salutationName": {"type": "enum", "options": ["", "Mr.", "Ms.", "Mrs.", "Dr."]},
                    "gender": {"type": "enum", "options": ["", "Male", "Female", "Neutral"]},
                    "cLinkedContact": {"type": "link"}}
        if key.startswith("entityDefs.Preferences.fields"):
            return {"timeZone": {"type": "enum", "options": ["America/New_York", "America/Chicago"]},
                    "dateFormat": {"type": "enum", "options": ["MM/DD/YYYY", "YYYY-MM-DD"]},
                    "signature": {"type": "wysiwyg"}}
        return None

    async def i18n(self, scope: str) -> dict[str, Any]:
        if scope == "Global":
            return {"Global": {"scopeNamesPlural": {"CEngagement": "Engagements", "Contact": "Contacts",
                                                    "Lead": "Leads"}}}
        return {}

    # --- writes: kept in memory, and listed at /preview/log ---

    async def update(self, entity: str, rid: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.log.append({"call": "update", "entity": entity, "id": rid, "fields": copy.deepcopy(payload)})
        if entity == "User":
            row = self.users[rid]
            row.update(copy.deepcopy(payload))
            row["name"] = ((row.get("firstName") or "") + " " + (row.get("lastName") or "")).strip()
            row["teamsNames"] = {t: TEAM_NAME.get(t, t) for t in row.get("teamsIds") or []}
            row["rolesNames"] = {r: ROLE_NAME.get(r, r) for r in row.get("rolesIds") or []}
            row["defaultTeamName"] = TEAM_NAME.get(row.get("defaultTeamId") or "")
            if "emailAddressData" in payload:
                first = next((e for e in row["emailAddressData"] if e.get("primary")), None)
                row["emailAddress"] = (first or {}).get("emailAddress", "")
            return copy.deepcopy(row)
        return {"id": rid}

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        # User Administration creates nothing; a call here is a fault to see.
        self.log.append({"call": "create", "entity": entity, "fields": copy.deepcopy(payload)})
        raise AssertionError(f"the preview's CRM was asked to create a {entity}")

    async def delete(self, entity: str, rid: str) -> dict[str, Any]:
        self.log.append({"call": "delete", "entity": entity, "id": rid})
        self.users.pop(rid, None)
        return {}

    async def action(self, *args: Any, **kw: Any) -> Any:
        method, path = (str(args[0]) if args else ""), (str(args[1]) if len(args) > 1 else "")
        if method == "GET":                      # a read: the two-factor state, the CRM's settings
            return {"auth2FA": False} if path.startswith("UserSecurity/") else {}
        self.log.append({"call": "action", "method": method, "path": path})
        if path.endswith("apiKey/generate"):
            return {"apiKey": "preview-key-shown-once"}
        return {}


def build(ui: bool, accounts: int = 0) -> Any:
    """The real application, signed in as a CRM administrator over the
    in-memory CRM. Settings come from the environment set here, before the
    application's modules read them."""
    os.environ.update({"SESSION_SECRET": "preview-only", "USER_ADMIN": "true",
                       "ESPO_DRY_RUN": "true", "DATABASE_URL": "",
                       "ORGANIZATION_NAME": "Riverside Business Mentors",
                       "ORGANIZATION_ABBREVIATION": "RBM"})
    for name in UI_SWITCHES:
        os.environ[name] = "true" if ui else "false"

    import users.router as users_router
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request, volunteer

    get_settings.cache_clear()
    crm = Crm(accounts)
    users_router.current_user = lambda request, key=None: dict(ADMIN)
    users_router.client_for = lambda settings, user: crm

    async def no_log(**kw: Any) -> bool:
        crm.log.append({"call": "action-log", "action": kw.get("action"), "summary": kw.get("summary"),
                        "fields": (kw.get("details") or {}).get("fields")})
        return True

    import core.action_log as action_log

    action_log.log_action = no_log
    app = create_app([info_request.SPEC, volunteer.SPEC])

    @app.get("/preview/log")
    def preview_log() -> dict:
        return {"writes": crm.log}

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--ui", choices=("on", "off"), default="on",
                        help="every UI switch on (the default) or off, as Cleveland's production has them")
    parser.add_argument("--accounts", type=int, default=0,
                        help="further accounts beyond the six, so the list scrolls (try 260)")
    args = parser.parse_args()
    import uvicorn

    app = build(args.ui == "on", args.accounts)
    base = f"http://localhost:{args.port}"
    print(f"User Administration, signed in as the administrator Pat Rivera (UI switches {args.ui}):")
    print(f"  {base}/users/")
    print(f"  {base}/users/?user=u-joe      a login on a mentor profile")
    print(f"  {base}/users/?user=u-api      an API user")
    print(f"  {base}/preview/log            the writes the page has sent")
    print("Stop with Ctrl+C.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
