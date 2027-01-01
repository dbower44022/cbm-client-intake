"""The test credential file, and the addresses the tester may reach (#144).

This module is the ONLY code that reads the test credential file
(``prds/144-tester-role-plan.md``, "The credential file"). The file is

    ~/.config/cbm-bma/tester-credentials.json      mode 600

one JSON object, sign-in name to password, and nothing else. A session never
reads, prints or copies it (``coordination/README.md`` rule 4); it only runs
the scripts that import this module.

Rules this module keeps:

- a password leaves it only as a :class:`Secret`, whose ``str`` and ``repr``
  are a placeholder, so a password printed or logged by mistake shows nothing;
- no message it raises carries a password or any other value from the file;
- the file is refused, with a message naming the fix, when it is missing, not
  a plain file, not owned by the person running the script, or readable or
  writable by anyone else (any mode but 600 or 400);
- :func:`store` writes the file whole, mode 600, in a folder of mode 700.

``CBM_TESTER_CREDENTIALS`` names another file; the tests use it with a fake
file in a temporary folder.

The tester's address boundary lives here too, because every script that signs
in needs it: :func:`check_address` refuses everything but the Association's
applications and a local copy.
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ENV_PATH = "CBM_TESTER_CREDENTIALS"
DEFAULT_PATH = Path.home() / ".config" / "cbm-bma" / "tester-credentials.json"

#: The Association's applications: the one live system the tester may reach.
ASSOCIATION_APPS = "https://apps.businessmentorsassociation.org"
_ASSOCIATION_HOST = "apps.businessmentorsassociation.org"
_LOCAL_HOSTS = ("localhost", "127.0.0.1")

#: The six training sign-ins (``training/association-training-guide.md``,
#: section 4; ruling TR3), in the guide's order.
TRAINING_SIGNINS = (
    "joe.mentor@bma.test",
    "kitty.cat@bma.test",
    "mentor.admin@bma.test",
    "partner.manager@bma.test",
    "sally.sponsor@bma.test",
    "mark.marketing@bma.test",
    "tom.gold@bma.test",
)

SET_COMMAND = "uv run python scripts/tester/set_credentials.py"


class CredentialError(Exception):
    """The credential file cannot be used. The message names the fix and never
    carries a value from the file."""


class AddressError(ValueError):
    """An address outside the tester's boundary."""


class Secret:
    """A password. ``str()``, ``repr()`` and formatting show a placeholder;
    only :meth:`reveal` gives the value, at the one place it is typed into a
    password box or sent to the sign-in."""

    __slots__ = ("_value",)
    PLACEHOLDER = "<hidden>"

    def __init__(self, value: str) -> None:
        if not isinstance(value, str) or not value:
            raise CredentialError("A password must be a non-empty text.")
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return f"Secret({self.PLACEHOLDER})"

    def __str__(self) -> str:
        return self.PLACEHOLDER

    def __format__(self, spec: str) -> str:
        return self.PLACEHOLDER

    def __reduce__(self):  # never pickled, so never copied to a file by accident
        raise TypeError("A Secret cannot be pickled.")


# --- the file -----------------------------------------------------------------

def credential_path() -> Path:
    """The credential file's path: ``CBM_TESTER_CREDENTIALS`` or the default."""
    named = os.environ.get(ENV_PATH, "").strip()
    return Path(named).expanduser() if named else DEFAULT_PATH


def _check_file(path: Path) -> None:
    try:
        st = path.lstat()
    except FileNotFoundError:
        raise CredentialError(
            f"No test credential file at {path}. Doug stores the training passwords "
            f"by running, in his own terminal: {SET_COMMAND}") from None
    if not stat.S_ISREG(st.st_mode):
        raise CredentialError(
            f"{path} is not a plain file (a link or a folder). Remove it, then "
            f"store the passwords again with: {SET_COMMAND}")
    if st.st_uid != os.getuid():
        raise CredentialError(
            f"{path} belongs to another user. It must be your own file, mode 600.")
    mode = stat.S_IMODE(st.st_mode)
    if mode & 0o077:
        raise CredentialError(
            f"{path} can be read or changed by others (mode {mode:03o}). "
            f"Fix it with: chmod 600 {path}")


def _parse(path: Path) -> dict[str, str]:
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        # The exception's own text may quote the file: never pass it on.
        raise CredentialError(
            f"{path} could not be read as one JSON object. Store the passwords "
            f"again with: {SET_COMMAND}") from None
    if not isinstance(data, dict) or not all(
            isinstance(k, str) and isinstance(v, str) and k and v for k, v in data.items()):
        raise CredentialError(
            f"{path} must hold one JSON object of sign-in name to password, and "
            f"nothing else. Store the passwords again with: {SET_COMMAND}")
    return data


def _load(path: Path | None) -> tuple[Path, dict[str, str]]:
    path = path or credential_path()
    _check_file(path)
    return path, _parse(path)


def signins(path: Path | None = None) -> list[str]:
    """The sign-in names the file holds a password for (names only)."""
    return sorted(_load(path)[1])


def password_for(signin: str, path: Path | None = None) -> Secret:
    """The password for ``signin``, as a :class:`Secret`."""
    path, data = _load(path)
    key = (signin or "").strip()
    if key not in data:
        raise CredentialError(
            f"The credential file {path} holds no password for {key or '(no name)'}. "
            f"Doug adds it with: {SET_COMMAND} --only {key or '<sign-in>'}")
    return Secret(data[key])


def store(entries: dict[str, Secret | str], path: Path | None = None) -> list[str]:
    """Write ``entries`` into the file, keeping every other sign-in it holds.

    The file is written whole to a temporary file of mode 600 beside it and
    then put in its place, so it is never seen half written or with a wider
    mode. Its folder is made with mode 700. Returns the names written."""
    path = path or credential_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    existing: dict[str, str] = {}
    if path.exists() or path.is_symlink():
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            raise CredentialError(
                f"{path} is not a plain file of your own. Remove it, then run again.")
        existing = _parse(path)
    for name, value in entries.items():
        name = (name or "").strip()
        if not name:
            raise CredentialError("A sign-in name is empty.")
        existing[name] = value.reveal() if isinstance(value, Secret) else Secret(value).reveal()
    fd, tmp = tempfile.mkstemp(prefix=".tester-credentials.", dir=str(path.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(existing, fh, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    return sorted(n.strip() for n in entries)


# --- the address boundary ----------------------------------------------------

def check_address(url: str) -> str:
    """Return ``url`` (without a trailing slash) when it is the Association's
    applications or a local copy; raise :class:`AddressError` otherwise.

    Allowed: ``https://apps.businessmentorsassociation.org`` (port 443 only)
    and ``http://localhost`` or ``http://127.0.0.1`` on any port. An address
    carrying a user name or password is refused whatever its host."""
    text = (url or "").strip()
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise AddressError(f"Not an address the tester may use: {text!r}.") from None
    host = (parts.hostname or "").lower()
    refused = AddressError(
        f"Refused: {text!r}. The tester reaches only {ASSOCIATION_APPS} "
        f"and a local copy at http://localhost.")
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise refused
    if parts.scheme == "https" and host == _ASSOCIATION_HOST and port in (None, 443):
        return text.rstrip("/")
    if parts.scheme == "http" and host in _LOCAL_HOSTS:
        return text.rstrip("/")
    raise refused


def origin_of(url: str) -> str:
    """``scheme://host[:port]`` of an allowed address."""
    parts = urlsplit(check_address(url))
    return f"{parts.scheme}://{parts.netloc}"
