"""scripts/count_missing_recovery_email.py against a fake directory (#149, task 1)."""

from __future__ import annotations

import json

from core.google_directory import DIRECTORY_WRITE_SCOPE
from scripts.count_missing_recovery_email import (
    Connection,
    connection_from,
    count,
    run,
)


def _u(email, recovery=None, *, admin=False, delegated=False, suspended=False, archived=False):
    u = {"primaryEmail": email, "isAdmin": admin, "isDelegatedAdmin": delegated,
         "suspended": suspended, "archived": archived}
    if recovery is not None:
        u["recoveryEmail"] = recovery
    return u


USERS = [
    _u("admin@ex.org", admin=True),                       # administrator, no recovery: left out
    _u("deleg@ex.org", delegated=True),                   # delegated administrator: left out
    _u("ann@ex.org", "ann@gmail.com"),                    # has one
    _u("bob@ex.org"),                                     # missing (field absent)
    _u("cat@ex.org", ""),                                 # missing (empty)
    _u("gone@ex.org", suspended=True),                    # suspended: left out
    _u("old@ex.org", archived=True),                      # archived: left out
] + [_u(f"m{i:02d}@ex.org") for i in range(12)]           # twelve more missing


class FakeGoogle:
    """Two pages of users, then one user read; records every call."""

    def __init__(self, users, *, page=10, list_status=200):
        self.users, self.page, self.list_status = users, page, list_status
        self.calls: list[tuple[str, dict | None]] = []

    async def get(self, url, token, params=None):
        assert token == "tok"
        self.calls.append((url, params))
        if url.endswith("/users"):
            if self.list_status != 200:
                return self.list_status, {"error": {"message": "Not Authorized to access this resource/api"}}
            start = int((params or {}).get("pageToken") or 0)
            chunk = self.users[start:start + self.page]
            body = {"users": chunk}
            if start + self.page < len(self.users):
                body["nextPageToken"] = str(start + self.page)
            return 200, body
        email = url.rsplit("/", 1)[-1]
        for u in self.users:
            if u["primaryEmail"] == email:
                return 200, u
        return 404, {"error": {"message": "Resource Not Found: userKey"}}


def _mint_ok(seen):
    def mint(info, scopes, subject):
        seen.append((info, scopes, subject))
        return "tok"
    return mint


CONN = Connection({"type": "service_account"}, "admin@ex.org", "the stored Email Setup")


def test_count_leaves_out_admins_suspended_and_archived():
    c = count(USERS)
    assert c.total == 19
    assert c.suspended_or_archived == 2
    assert c.administrators == 2
    assert c.active_members == 15
    assert len(c.missing) == 14
    assert "ann@ex.org" not in c.missing
    assert "bob@ex.org" in c.missing and "cat@ex.org" in c.missing


async def test_run_pages_counts_and_shows_first_ten():
    fake, seen, lines = FakeGoogle(USERS), [], []
    code = await run(CONN, mint=_mint_ok(seen), get=fake.get, out=lines.append)
    assert code == 0
    # One token, for the write permission only, as the delegated administrator.
    assert seen == [({"type": "service_account"}, [DIRECTORY_WRITE_SCOPE], "admin@ex.org")]
    list_calls = [p for url, p in fake.calls if url.endswith("/users")]
    assert len(list_calls) == 2 and list_calls[1]["pageToken"] == "10"
    assert all(p["customer"] == "my_customer" for p in list_calls)
    text = "\n".join(lines)
    assert "Accounts in the Workspace: 19" in text
    assert "of those, with no recovery email: 14" in text
    shown = [ln.strip() for ln in lines if ln.startswith("  ") and ln.strip().endswith("@ex.org")]
    assert len(shown) == 10
    assert shown[0] == "bob@ex.org"


async def test_fact_11_read_defaults_to_first_active_non_admin():
    fake, lines = FakeGoogle(USERS), []
    await run(CONN, mint=_mint_ok([]), get=fake.get, out=lines.append)
    text = "\n".join(lines)
    assert "Fact 11 read check for ann@ex.org" in text
    assert "recovery email: ann@gmail.com" in text
    assert "super administrator: no" in text
    assert "delegated administrator: no" in text


async def test_fact_11_read_of_a_named_admin_user():
    fake, lines = FakeGoogle(USERS), []
    code = await run(CONN, mint=_mint_ok([]), get=fake.get, user="admin@ex.org", out=lines.append)
    assert code == 0
    text = "\n".join(lines)
    assert "Fact 11 read check for admin@ex.org" in text
    assert "super administrator: yes" in text
    assert "(none set) (field absent from Google's answer)" in text


async def test_fact_11_read_of_an_unknown_user_is_refused():
    fake, lines = FakeGoogle(USERS), []
    code = await run(CONN, mint=_mint_ok([]), get=fake.get, user="nobody@ex.org", out=lines.append)
    assert code == 4
    assert "refused (HTTP 404: Resource Not Found: userKey)" in lines[-1]


async def test_unauthorized_client_says_the_grant_lacks_the_scope():
    def mint(info, scopes, subject):
        raise RuntimeError("('unauthorized_client: Client is unauthorized to retrieve access "
                           "tokens using this method', {'error': 'unauthorized_client'})")
    fake, lines = FakeGoogle(USERS), []
    code = await run(CONN, mint=mint, get=fake.get, out=lines.append)
    assert code == 3
    assert fake.calls == []
    assert "does not include admin.directory.user" in lines[-1]


async def test_a_refused_list_stops_with_googles_words():
    fake, lines = FakeGoogle(USERS, list_status=403), []
    code = await run(CONN, mint=_mint_ok([]), get=fake.get, out=lines.append)
    assert code == 4
    assert lines[-1] == ("Google refused the list of users (HTTP 403: "
                         "Not Authorized to access this resource/api).")


async def test_no_connection_reads_nothing():
    class S:
        google_service_account_json = ""
        google_delegated_admin = ""
    conn = connection_from(None, S())
    fake, lines = FakeGoogle(USERS), []
    code = await run(conn, mint=_mint_ok([]), get=fake.get, out=lines.append)
    assert code == 2
    assert fake.calls == []
    assert "no service account key and no delegated administrator" in lines[0]


def test_stored_email_setup_wins_over_settings():
    class S:
        google_service_account_json = json.dumps({"k": "env"})
        google_delegated_admin = "env@ex.org"
    stored = {"service_account_json": json.dumps({"k": "db"}), "delegated_admin": "db@ex.org"}
    conn = connection_from(stored, S())
    assert conn.info == {"k": "db"} and conn.admin == "db@ex.org"
    assert conn.source == "the stored Email Setup"
    conn = connection_from(None, S())
    assert conn.info == {"k": "env"} and conn.source == "the GOOGLE_* settings"


def test_bad_key_json_is_a_problem_not_a_crash():
    conn = connection_from({"service_account_json": "{not json", "delegated_admin": "a@ex.org"}, None)
    assert conn.info is None and "not valid JSON" in conn.problem


async def test_output_never_carries_a_password_field():
    users = [dict(_u("pw@ex.org"), password="SECRET-HASH", hashFunction="SHA-1")]
    fake, lines = FakeGoogle(users), []
    await run(CONN, mint=_mint_ok([]), get=fake.get, out=lines.append)
    assert "SECRET-HASH" not in "\n".join(lines)
