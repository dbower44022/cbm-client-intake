"""The pieces every account script shares (#130, task 1 "common").

``prds/130-no-hand-made-accounts-scripts.md``, "Rules every task keeps". The
three account scripts (``crm.config``, the agreed administrators, the per-team
test users) import this module, so the rules below are kept in one place:

- **Dry run by default.** A script takes ``--apply`` to write. Its output is a
  :class:`Plan`, one line per change, which is what Doug reads before his go.
- **The chapter is named by its values file** (the chapter information form,
  ``prds/chapter-network/chapters/SHORT-LABEL-values.yaml``), read by
  :func:`load_chapter`. Its credential file is
  ``~/.config/cbm-SHORT-LABEL/SHORT-LABEL.env`` unless ``--env-file`` names
  another.
- **The CRM address is checked before any sign-in** (:func:`check_crm`): only
  the exact address the values file gives passes, and crm-test is refused
  whatever any file says.
- **The credential file is read by a parser, never a shell**
  (:func:`read_credential_file`). It must be a plain file of the person
  running the script, mode 600 or 400. No value from it is ever printed, and
  the process environment is not consulted, so a stale export cannot redirect
  a run.
- **A minted password is a** :class:`Secret` (the tester's own class, whose
  ``str`` and ``repr`` are a placeholder) and goes straight into a credential
  file through :func:`append_secrets`. It is never printed, logged or returned
  as text. :func:`hide` takes it out of any error text, and every plan line
  passes through it.
- **Run again, a script changes nothing.** :func:`find_user` finds an existing
  account; :func:`differences` says how it differs from the wanted one; the
  script reports a difference with :meth:`Plan.differs` and never alters it.
- **Exit codes** (as ``scripts/tester/make_tester_admin.py``): 0 nothing to do
  or done; 1 the dry run found work, or an account differs; 2 refused or
  failed; 3 the CRM could not be reached. :func:`run_script` maps the
  exceptions to them.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import re
import secrets
import stat
import string
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Awaitable, Callable, Iterable
from typing import Any, TextIO
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scripts.tester.credentials import CredentialError, Secret  # noqa: E402

__all__ = [
    "EXIT_OK", "EXIT_WORK", "EXIT_REFUSED", "EXIT_UNREACHABLE",
    "Refused", "Secret", "Chapter", "AdminCredentials", "Plan",
    "load_chapter", "default_credential_file", "check_crm",
    "read_credential_file", "credential_keys", "read_admin",
    "sign_in_admin", "connect_admin", "find_user", "differences",
    "generate_password", "append_secrets", "hide",
    "add_common_arguments", "credential_file_for", "run_script",
]

EXIT_OK, EXIT_WORK, EXIT_REFUSED, EXIT_UNREACHABLE = 0, 1, 2, 3

#: The credential file's keys for the administrator the scripts sign in as.
ADMIN_BASE_KEY = "ESPO_ADMIN_BASE"
ADMIN_USER_KEY = "ESPO_ADMIN_USER"
ADMIN_PASS_KEY = "ESPO_ADMIN_PASS"

#: crm-test is never upgraded and is to be shut down (root ``CLAUDE.md``):
#: no account script may change it, whatever a values file says.
_CRM_TEST_MARK = "crm-test"

_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


class Refused(Exception):
    """The run stops here. The message says why and never carries a secret."""


# --- the chapter -------------------------------------------------------------

@dataclass(frozen=True)
class Chapter:
    """A chapter as its values file names it."""

    slug: str
    name: str
    crm_base: str          # ``https://host``, no trailing slash
    values_path: Path
    values: dict[str, Any] = field(repr=False, compare=False)


def load_chapter(values_path: str | Path) -> Chapter:
    """Read the chapter values file; refuse one without a short label, a name
    or a CRM address, and one whose CRM is crm-test."""
    import yaml

    path = Path(values_path).expanduser()
    if not path.is_file():
        raise Refused(f"No chapter values file at {path}.")
    try:
        values = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise Refused(f"{path} could not be read as YAML ({type(exc).__name__}).") from None
    if not isinstance(values, dict):
        raise Refused(f"{path} is not a chapter values file (no sections).")
    chapter = values.get("chapter") or {}
    crm = values.get("crm") or {}
    slug = str(chapter.get("slug") or "").strip()
    name = str(chapter.get("name") or "").strip()
    if not re.fullmatch(r"[a-z][a-z0-9-]*", slug):
        raise Refused(f"{path}: chapter.slug is missing or not a short label ({slug!r}).")
    if not name:
        raise Refused(f"{path}: chapter.name is missing.")
    base = _https_origin(str(crm.get("base_url") or ""), f"{path}: crm.base_url")
    return Chapter(slug=slug, name=name, crm_base=base, values_path=path, values=values)


def default_credential_file(chapter: Chapter) -> Path:
    """``~/.config/cbm-SHORT-LABEL/SHORT-LABEL.env``."""
    return Path.home() / ".config" / f"cbm-{chapter.slug}" / f"{chapter.slug}.env"


def _https_origin(text: str, what: str) -> str:
    """``https://host`` from an address with no user name, port other than 443,
    path, query or fragment; crm-test refused."""
    text = (text or "").strip()
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise Refused(f"REFUSING: {what} {text!r} is not an address.") from None
    host = (parts.hostname or "").lower().rstrip(".")
    if _CRM_TEST_MARK in host:
        raise Refused(f"REFUSING: {what} is crm-test ({host}). crm-test is never changed "
                      f"by an account script.")
    if (parts.scheme != "https" or not host or port not in (None, 443)
            or "@" in parts.netloc or parts.path not in ("", "/")
            or parts.query or parts.fragment):
        raise Refused(f"REFUSING: {what} {text or '(empty)'!r} is not a plain "
                      f"https://host address.")
    return f"https://{host}"


def check_crm(base_url: str, chapter: Chapter) -> str:
    """Return the CRM address when it is exactly the chapter's; raise
    :class:`Refused` otherwise. Called before any sign-in."""
    base = _https_origin(base_url, "the credential file's CRM address")
    if base != chapter.crm_base:
        raise Refused(f"REFUSING: the credential file names {base}, but "
                      f"{chapter.values_path.name} names {chapter.crm_base} for "
                      f"{chapter.name}. Nothing was signed in to or changed.")
    return base


# --- the credential file -----------------------------------------------------

def _check_own_private_file(path: Path) -> None:
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise Refused(f"No credential file at {path}.") from None
    if not stat.S_ISREG(st.st_mode):
        raise Refused(f"{path} is not a plain file (a link or a folder).")
    if st.st_uid != os.getuid():
        raise Refused(f"{path} belongs to another user. It must be your own file, mode 600.")
    mode = stat.S_IMODE(st.st_mode)
    if mode & 0o077:
        raise Refused(f"{path} can be read or changed by others (mode {mode:03o}). "
                      f"Fix it with: chmod 600 {path}")


def _parse_env_text(text: str) -> dict[str, str]:
    env: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        env[key] = value
    return env


def read_credential_file(path: Path) -> dict[str, str]:
    """The file's ``KEY=value`` lines as a dict. For this module's own use and
    for a script that must read one named key; never print the result."""
    _check_own_private_file(path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise Refused(f"{path} could not be read as text.") from None
    return _parse_env_text(text)


def credential_keys(path: Path) -> set[str]:
    """The key names the credential file holds (names only, no values).
    An absent file holds none."""
    if not (path.exists() or path.is_symlink()):
        return set()
    return set(read_credential_file(path))


@dataclass(frozen=True)
class AdminCredentials:
    base: str
    user: str
    password: Secret


def read_admin(path: Path, chapter: Chapter) -> AdminCredentials:
    """The administrator's sign-in from the credential file, its CRM address
    checked against the chapter's. No value is printed."""
    env = read_credential_file(path)
    base = check_crm(env.get(ADMIN_BASE_KEY, ""), chapter)
    user = env.get(ADMIN_USER_KEY, "").strip()
    password = env.get(ADMIN_PASS_KEY, "")
    if not (user and password):
        raise Refused(f"{path} names no CRM administrator "
                      f"({ADMIN_USER_KEY} and {ADMIN_PASS_KEY}).")
    return AdminCredentials(base=base, user=user, password=Secret(password))


# --- signing in (replaced by fakes in the tests) -----------------------------

async def sign_in_admin(base: str, user: str, password: Secret) -> Any:
    """Sign in to the CRM and return a client acting as that user."""
    from assignments.auth import AuthError, login_token
    from core.espo import EspoClient

    try:
        name, token = await login_token(base, user, password.reveal(), 30)
    except AuthError as exc:
        raise Refused(f"The CRM refused the administrator's sign-in "
                      f"({hide(str(exc), password)}).") from None
    return EspoClient.for_user_token(base, name, token, timeout=60)


SignIn = Callable[[str, str, Secret], Awaitable[Any]]


async def connect_admin(chapter: Chapter, credential_file: Path, *,
                        sign_in: SignIn = sign_in_admin) -> tuple[Any, AdminCredentials]:
    """Read and check the administrator's credentials, sign in, and confirm the
    sign-in is an Admin-type user. The address is checked before the sign-in."""
    admin = read_admin(credential_file, chapter)
    client = await sign_in(admin.base, admin.user, admin.password)
    me = (await client.app_user()).get("user") or {}
    if not (me.get("isAdmin") or me.get("type") in ("admin", "super-admin")):
        raise Refused(f"The credential file's CRM sign-in {admin.user} is not an "
                      f"Admin-type user.")
    return client, admin


# --- users -------------------------------------------------------------------

async def find_user(client: Any, user_name: str) -> dict[str, Any] | None:
    """The full User record whose user name is ``user_name`` (case ignored),
    or None."""
    wanted = (user_name or "").strip().lower()
    if not wanted:
        raise Refused("A user name is empty.")
    page = await client.list(
        "User", where=[{"type": "equals", "attribute": "userName", "value": user_name}],
        select="id,userName", max_size=5)
    for row in page.get("list", []):
        if (row.get("userName") or "").strip().lower() == wanted:
            return await client.get("User", row["id"])
    return None


def differences(user: dict[str, Any], wanted: dict[str, Any],
                fields: Iterable[str] | None = None) -> list[str]:
    """How an existing user differs from the wanted one, one text per field.
    ``fields`` limits the comparison; password fields are never compared or
    named."""
    keys = list(fields) if fields is not None else list(wanted)
    return [f"{k} is {user.get(k)!r}, wanted {wanted[k]!r}"
            for k in keys if not k.startswith("password") and user.get(k) != wanted.get(k)]


# --- passwords ---------------------------------------------------------------

#: Punctuation safe in a ``KEY=value`` line and in any parser of one.
_PUNCT = "-_.%+"


def generate_password(length: int = 32) -> Secret:
    """A random password with at least two each of upper and lower case
    letters, digits and punctuation, so any CRM strength rule is met."""
    if length < 16:
        raise ValueError("A generated password is at least 16 characters.")
    rng = secrets.SystemRandom()
    pools = (string.ascii_uppercase, string.ascii_lowercase, string.digits, _PUNCT)
    chars = [rng.choice(pool) for pool in pools for _ in range(2)]
    everything = "".join(pools)
    chars += [rng.choice(everything) for _ in range(length - len(chars))]
    rng.shuffle(chars)
    return Secret("".join(chars))


def hide(text: str, *hidden: Secret | None) -> str:
    """``text`` with every given secret's value replaced by the placeholder."""
    for secret in hidden:
        if secret is not None:
            text = text.replace(secret.reveal(), Secret.PLACEHOLDER)
    return text


def append_secrets(path: Path, entries: dict[str, Secret]) -> list[str]:
    """Append ``KEY=value`` lines to a credential file and return the key names.

    Every existing line is kept as it is. A key the file already holds is
    refused (nothing is written), so no secret is silently shadowed. The file
    is written whole to a temporary file of mode 600 beside it and then put in
    its place, so it is never seen half written or with a wider mode; its
    folder is made with mode 700 when absent."""
    if not entries:
        return []
    for key, value in entries.items():
        if not _KEY_RE.match(key or ""):
            raise Refused(f"Not a credential file key: {key!r}.")
        if not isinstance(value, Secret):
            raise Refused(f"The value for {key} is not a Secret; refusing to write it.")
        raw = value.reveal()
        if raw != raw.strip() or any(c in raw for c in "\r\n\0"):
            raise Refused(f"The value for {key} cannot be written on one line.")
    path = Path(path).expanduser()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    existing = ""
    if path.exists() or path.is_symlink():
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            raise Refused(f"{path} is not a plain file of your own. Nothing was written.")
        try:
            existing = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            raise Refused(f"{path} could not be read as text. Nothing was written.") from None
        held = sorted(set(entries) & set(_parse_env_text(existing)))
        if held:
            raise Refused(f"{path} already holds {', '.join(held)}. Nothing was written.")
    text = existing
    if text and not text.endswith("\n"):
        text += "\n"
    text += "".join(f"{key}={value.reveal()}\n" for key, value in entries.items())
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


# --- the plan ----------------------------------------------------------------

class Plan:
    """The run's report, one line per account looked at, printed as it goes.

    ``present`` — an account is as wanted; ``change`` — a change the dry run
    would make, or the apply run makes; ``differs`` — an existing account
    differs and is left as it is; ``failed`` — a change was refused. Every
    line passes through :func:`hide` with the secrets :meth:`guard` names."""

    def __init__(self, apply: bool, out: TextIO | None = None) -> None:
        self.apply = apply
        self.out = out or sys.stdout
        self.lines: list[str] = []
        self.changes = 0
        self.diffs = 0
        self.failures = 0
        self._secrets: list[Secret] = []

    def guard(self, *hidden: Secret) -> None:
        self._secrets.extend(hidden)

    def say(self, text: str) -> None:
        line = hide(text, *self._secrets)
        self.lines.append(line)
        print(line, file=self.out)

    def present(self, target: str, detail: str = "as wanted") -> None:
        self.say(f"ok       {target}: {detail}")

    def change(self, verb: str, target: str, detail: str = "") -> None:
        self.changes += 1
        tail = f" — {detail}" if detail else ""
        self.say(f"{'apply' if self.apply else 'would':<8} {verb} {target}{tail}")

    def differs(self, target: str, detail: str) -> None:
        self.diffs += 1
        self.say(f"differs  {target}: {detail} — left as it is")

    def failed(self, target: str, detail: str) -> None:
        self.failures += 1
        self.say(f"FAILED   {target}: {detail}")

    def exit_code(self) -> int:
        if self.failures:
            return EXIT_REFUSED
        if self.diffs or (self.changes and not self.apply):
            return EXIT_WORK
        return EXIT_OK

    def finish(self) -> int:
        """Print the closing line and return the exit code."""
        if self.apply:
            self.say(f"Done: {self.changes} change(s), {self.diffs} differing, "
                     f"{self.failures} failed.")
        elif self.changes:
            self.say(f"Dry run: nothing changed. {self.changes} change(s) to make; "
                     f"run again with --apply to make them.")
        else:
            self.say("Dry run: nothing to do." if not self.diffs
                     else "Dry run: nothing to make; differences above are left as they are.")
        return self.exit_code()


# --- the command line --------------------------------------------------------

def add_common_arguments(parser: argparse.ArgumentParser) -> None:
    """``--values`` (required), ``--env-file`` and ``--apply``."""
    parser.add_argument("--values", required=True,
                        help="the chapter values file, e.g. "
                             "prds/chapter-network/chapters/bma-values.yaml")
    parser.add_argument("--env-file", default=None,
                        help="the chapter's credential file (read, never printed); "
                             "default ~/.config/cbm-SHORT-LABEL/SHORT-LABEL.env")
    parser.add_argument("--apply", action="store_true",
                        help="make the changes (a dry run without)")


def credential_file_for(args: argparse.Namespace, chapter: Chapter) -> Path:
    return (Path(args.env_file).expanduser() if getattr(args, "env_file", None)
            else default_credential_file(chapter))


def run_script(main: Callable[[], Awaitable[int]], *, out: TextIO | None = None) -> int:
    """Run an account script's coroutine and map its exceptions to the exit
    codes. No message printed here carries a secret: :class:`Refused` and
    :class:`CredentialError` never do, and CRM errors carry no password the
    scripts send (passwords travel only in a create or update body, whose
    errors the scripts catch and pass through :func:`hide`)."""
    import httpx

    from core.espo import EspoError, EspoTransportError

    out = out or sys.stdout
    try:
        return asyncio.run(main())
    except (Refused, CredentialError) as exc:
        print(exc, file=out)
        return EXIT_REFUSED
    except (EspoTransportError, httpx.HTTPError) as exc:
        print(f"Could not reach the CRM: {type(exc).__name__}.", file=out)
        return EXIT_UNREACHABLE
    except EspoError as exc:
        print(f"The CRM refused a request: {exc}", file=out)
        return EXIT_REFUSED
