#!/usr/bin/env python3
"""Make the configuration administrator ``crm.config`` on a chapter's CRM (#130, task 2).

``prds/130-no-hand-made-accounts-scripts.md``, task 2 "config-admin". The
admin scripts sign in to a chapter's CRM as ``crm.config``: an Admin-type
user with no email address, no linked Contact and no team, active, which User
Administration lists as "Not a person". No account is ever made by hand (root
``CLAUDE.md``), so this script makes it on a new chapter and remakes it the
same way after a CRM restore has removed it.

The credential file's key names (Doug's decision, 12-18-26): ``crm.config``
is kept under the administrator keys ``ESPO_ADMIN_USER`` / ``ESPO_ADMIN_PASS``,
which every admin script already reads, and the installer's administrator
moves to ``ESPO_INSTALL_ADMIN_USER`` / ``ESPO_INSTALL_ADMIN_PASS``.

What a run does, by what the credential file holds:

- **A new chapter** — the administrator keys name the installer's ``admin``
  and there are no installer keys. The script signs in as ``admin``. With no
  ``crm.config`` on the CRM, ``--apply`` mints a password, rewrites the file
  (``admin`` and its password move to the installer keys; ``crm.config`` and
  the minted password go under the administrator keys), then makes the user.
  A ``crm.config`` already on the CRM is reported and left as it is: the file
  holds no password for it, and this script never sets a password on an
  existing account.
- **Made already** (the Association today) — the administrator keys name
  ``crm.config`` and it signs in. The script compares it with the wanted
  account and reports; it changes nothing.
- **After a restore** — the administrator keys name ``crm.config`` but the CRM
  refuses the sign-in. The script signs in as the installer's administrator
  from the installer keys; with no ``crm.config`` on the CRM, ``--apply``
  mints a new password, replaces ``ESPO_ADMIN_PASS``, then makes the user.
  With no installer keys in the file it stops and says which two keys to add.

The file is written before the CRM, so a password set on the CRM is never one
nobody holds; if the create then fails, the next run signs in as the
installer and makes it again. A minted password is never printed, logged or
returned.

Run from the repository folder::

    uv run python scripts/accounts/make_config_admin.py \\
        --values prds/chapter-network/chapters/bma-values.yaml          # dry run
    uv run python scripts/accounts/make_config_admin.py \\
        --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml --apply

``--env-file`` overrides the credential file
(default ``~/.config/cbm-SHORT-LABEL/SHORT-LABEL.env``).

Undone by deactivating ``crm.config`` in User Administration and putting the
installer's lines back under the administrator keys.

Exit codes: 0 nothing to do or done; 1 the dry run found work, or the account
differs; 2 refused or failed; 3 the CRM could not be reached.
"""
from __future__ import annotations

import argparse
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any, TextIO

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scripts.accounts import common as c  # noqa: E402

CONFIG_USER = "crm.config"

INSTALL_USER_KEY = "ESPO_INSTALL_ADMIN_USER"
INSTALL_PASS_KEY = "ESPO_INSTALL_ADMIN_PASS"

#: The account as it is made.
WANTED: dict[str, Any] = {
    "userName": CONFIG_USER,
    "type": "admin",
    "isActive": True,
    "firstName": "CRM",
    "lastName": "Configuration",
}
#: What an existing account is judged on: Admin, active, and "Not a person"
#: in User Administration (no email address, no linked Contact;
#: ``users/health.kind_of``). Its name and teams are shown, not judged.
_JUDGED = {"type": "admin", "isActive": True, "emailAddress": None, "cLinkedContactId": None}


# --- the credential file ------------------------------------------------------

def _key_of(line: str) -> str | None:
    text = line.strip()
    if not text or text.startswith("#") or "=" not in text:
        return None
    key = text.split("=", 1)[0].strip()
    if key.startswith("export "):
        key = key[len("export "):].strip()
    return key


def set_credentials(path: Path, entries: dict[str, str | c.Secret]) -> list[str]:
    """Set ``KEY=value`` lines in a credential file and return the key names.

    A key the file holds has its line replaced where it stands (every line of
    it, should it appear twice, the first replaced and the rest removed); a
    key it does not hold is appended. Every other line is kept as it is. The
    file is written whole to a temporary file of mode 600 beside it and put in
    its place. A password is passed as a :class:`Secret`; nothing written is
    printed or returned."""
    path = Path(path).expanduser()
    for key, value in entries.items():
        raw = value.reveal() if isinstance(value, c.Secret) else value
        if not isinstance(raw, str) or not raw or raw != raw.strip() or any(
                ch in raw for ch in "\r\n\0"):
            raise c.Refused(f"The value for {key} cannot be written on one line.")
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
        raise c.Refused(f"{path} is not a plain file of your own. Nothing was written.")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        raise c.Refused(f"{path} could not be read as text. Nothing was written.") from None

    def line_for(key: str) -> str:
        value = entries[key]
        return f"{key}={value.reveal() if isinstance(value, c.Secret) else value}"

    done: set[str] = set()
    out: list[str] = []
    for line in lines:
        key = _key_of(line)
        if key in entries:
            if key not in done:
                out.append(line_for(key))
                done.add(key)
            continue
        out.append(line)
    out += [line_for(k) for k in entries if k not in done]
    text = "\n".join(out) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    os.chmod(path, 0o600)
    return list(entries)


# --- signing in -----------------------------------------------------------------

async def _sign_in_as_admin(sign_in: c.SignIn, base: str, user: str,
                            password: c.Secret) -> Any:
    client = await sign_in(base, user, password)
    me = (await client.app_user()).get("user") or {}
    if not (me.get("isAdmin") or me.get("type") in ("admin", "super-admin")):
        raise c.Refused(f"The credential file's CRM sign-in {user} is not an "
                        f"Admin-type user.")
    return client


def _judge(user: dict[str, Any]) -> list[str]:
    diffs = []
    for key, wanted in _JUDGED.items():
        have = user.get(key)
        if wanted is None:
            if have not in (None, "", []):
                diffs.append(f"{key} is {have!r}, wanted none")
        elif have != wanted:
            diffs.append(f"{key} is {have!r}, wanted {wanted!r}")
    return diffs


def _describe(user: dict[str, Any]) -> str:
    teams = user.get("teamsNames") or {}
    team_text = ", ".join(sorted(map(str, teams.values()))) if isinstance(teams, dict) else ""
    return (f"exists (id {user.get('id')}, type {user.get('type')}, "
            f"active {user.get('isActive')}, teams {team_text or 'none'})")


# --- the run -----------------------------------------------------------------------

async def run(args: argparse.Namespace, *, out: TextIO,
              sign_in: c.SignIn = c.sign_in_admin) -> int:
    chapter = c.load_chapter(args.values)
    path = c.credential_file_for(args, chapter)
    env = c.read_credential_file(path)
    base = c.check_crm(env.get(c.ADMIN_BASE_KEY, ""), chapter)  # before any sign-in
    admin_user = env.get(c.ADMIN_USER_KEY, "").strip()
    admin_pass = env.get(c.ADMIN_PASS_KEY, "")
    install_user = env.get(INSTALL_USER_KEY, "").strip()
    install_pass = env.get(INSTALL_PASS_KEY, "")
    if not (admin_user and admin_pass):
        raise c.Refused(f"{path} names no CRM administrator "
                        f"({c.ADMIN_USER_KEY} and {c.ADMIN_PASS_KEY}).")
    if bool(install_user) != bool(install_pass):
        raise c.Refused(f"{path} holds only one of {INSTALL_USER_KEY} and "
                        f"{INSTALL_PASS_KEY}. Nothing was signed in to or changed.")
    file_names_config = admin_user.lower() == CONFIG_USER
    if not file_names_config and install_user:
        raise c.Refused(
            f"{path} names {admin_user} under {c.ADMIN_USER_KEY} and also holds "
            f"{INSTALL_USER_KEY}. Only one installer administrator can be kept; "
            f"nothing was signed in to or changed.")

    plan = c.Plan(apply=args.apply, out=out)
    plan.guard(c.Secret(admin_pass))
    if install_pass:
        plan.guard(c.Secret(install_pass))
    plan.say(f"CRM: {base} ({chapter.name}) — {'apply' if args.apply else 'dry run'}")
    plan.say(f"Credential file: {path}")
    target = f"User {CONFIG_USER}"

    # --- the file already names crm.config ---------------------------------
    if file_names_config:
        try:
            client = await _sign_in_as_admin(sign_in, base, admin_user, c.Secret(admin_pass))
        except c.Refused as exc:
            refused = str(exc)
        else:
            user = await c.find_user(client, CONFIG_USER)
            if user is None:  # pragma: no cover - it has just signed in
                plan.failed(target, "signed in, but the CRM lists no such user")
                return plan.finish()
            diffs = _judge(user)
            if diffs:
                for d in diffs:
                    plan.differs(target, d)
            else:
                plan.present(target, f"{_describe(user)}; the credential file's "
                                     f"password signs in; as wanted")
            return plan.finish()

        plan.say(f"{CONFIG_USER} could not sign in ({refused})")
        if not install_user:
            raise c.Refused(
                f"{CONFIG_USER} does not sign in and {path} holds no installer "
                f"administrator to remake it with. Add the installer's {INSTALL_USER_KEY} "
                f"and {INSTALL_PASS_KEY} to the file, then run this again. "
                f"Nothing was changed.")
        client = await _sign_in_as_admin(sign_in, base, install_user, c.Secret(install_pass))
        plan.say(f"Signed in as the installer's administrator {install_user} "
                 f"({INSTALL_USER_KEY}).")
        user = await c.find_user(client, CONFIG_USER)
        if user is not None:
            plan.differs(target, f"{_describe(user)}, but the credential file's password "
                                 f"does not sign in; this script never sets a password "
                                 f"on an existing account")
            return plan.finish()
        file_change = f"{c.ADMIN_PASS_KEY} replaced by a new password"
        password = c.generate_password()
        plan.guard(password)
        entries: dict[str, str | c.Secret] = {c.ADMIN_PASS_KEY: password}
        return await _make(client, plan, path, entries, password, file_change)

    # --- a new chapter: the file names the installer's administrator --------
    client = await _sign_in_as_admin(sign_in, base, admin_user, c.Secret(admin_pass))
    plan.say(f"Signed in as {admin_user} ({c.ADMIN_USER_KEY}).")
    user = await c.find_user(client, CONFIG_USER)
    if user is not None:
        plan.differs(target, f"{_describe(user)}, but the credential file holds no "
                             f"password for it; this script never sets a password on "
                             f"an existing account")
        return plan.finish()
    file_change = (f"{admin_user} moved to {INSTALL_USER_KEY} / {INSTALL_PASS_KEY}; "
                   f"{CONFIG_USER} and a new password under "
                   f"{c.ADMIN_USER_KEY} / {c.ADMIN_PASS_KEY}")
    password = c.generate_password()
    plan.guard(password)
    entries = {INSTALL_USER_KEY: admin_user, INSTALL_PASS_KEY: c.Secret(admin_pass),
               c.ADMIN_USER_KEY: CONFIG_USER, c.ADMIN_PASS_KEY: password}
    return await _make(client, plan, path, entries, password, file_change)


async def _make(client: Any, plan: c.Plan, path: Path,
                entries: dict[str, str | c.Secret], password: c.Secret,
                file_change: str) -> int:
    target = f"User {CONFIG_USER}"
    plan.change("rewrite", f"credential file {path}", file_change + "; never printed")
    plan.change("create", target, "type Admin, active, no email address, no Contact, "
                                  "no team, no role")
    if not plan.apply:
        return plan.finish()
    # The file first, so a password set on the CRM is never one nobody holds.
    set_credentials(path, entries)
    try:
        await client.create("User", dict(WANTED, password=password.reveal(),
                                         passwordConfirm=password.reveal()))
    except Exception as exc:  # noqa: BLE001 — reported without the password
        plan.failed(target, f"the create failed ({c.hide(str(exc), password)}). The "
                            f"credential file already names {CONFIG_USER}; run this "
                            f"again with --apply to make it.")
    return plan.finish()


def main(argv: list[str] | None = None, *, out: TextIO | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    c.add_common_arguments(parser)
    args = parser.parse_args(argv)
    out = out or sys.stdout
    return c.run_script(lambda: run(args, out=out), out=out)


if __name__ == "__main__":
    sys.exit(main())
