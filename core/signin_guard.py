"""A page acts only as the person it was opened for (SIGNIN_GUARD, v0.403.0).

One browser holds one sign-in for every tab of a site. Signing in as someone
else in one tab used to make every other open tab act as that person on its
next request, silently: on 12-07-26 a tab opened for Joe Mentor showed
"Your CRM role can't view this" because another tab had signed in as a
different login. The fix has two halves (Doug's option A, 12-07-26):

* **The server names who it served.** Every staff API answer with a sign-in
  behind it carries ``X-CBM-Signin``: the user's id, login name and display
  name as URL-encoded JSON. An answer to a request that CHANGED the sign-in
  (a sign-in or a sign-out, anywhere) also carries ``X-CBM-Signin-Changed``.
* **The page sends it back.** ``frontend/shared/busy.js`` remembers the first
  name it is given and sends its id on every later request as
  ``X-CBM-As-User``. A request whose id is not the current sign-in's is
  refused here, 409 ``signed_in_elsewhere``, before any work is done.

A request with no ``X-CBM-As-User``, or with no sign-in behind it, passes
unchecked: an old cached page, a public form and a signed-out browser all
behave as before. A request that changes the sign-in (``…/login``,
``…/logout``) is never refused. Administrators are checked like anyone else:
the question is whose name a write is recorded under, not whether it is
allowed. Read per request, so ``/setup`` switches it without a restart.
"""

from __future__ import annotations

import json
from typing import Any, Optional
from urllib.parse import quote

#: The header a page sends: the user id it was opened for.
AS_USER_HEADER = "x-cbm-as-user"
#: The header every staff answer carries: who it served.
SIGNIN_HEADER = "X-CBM-Signin"
#: Present on the answer to a request that changed who is signed in.
CHANGED_HEADER = "X-CBM-Signin-Changed"
#: The refusal's machine reason, read by busy.js.
REASON = "signed_in_elsewhere"


def applies_to(path: str) -> bool:
    """Staff API requests only; the browser's own failure reports are left alone."""
    return "/api/" in path and not path.startswith("/api/client-errors")


def changes_signin(path: str) -> bool:
    """A sign-in or a sign-out: never refused, whoever the page was opened for."""
    tail = path.rstrip("/").rsplit("/", 1)[-1]
    return tail in ("login", "logout")


def who(user: Optional[dict[str, Any]]) -> Optional[dict[str, str]]:
    if not user or not user.get("userId"):
        return None
    return {
        "id": str(user.get("userId") or ""),
        "user": str(user.get("userName") or ""),
        "name": str(user.get("name") or user.get("userName") or ""),
    }


def header_value(user: Optional[dict[str, Any]]) -> str:
    """URL-encoded JSON (a header carries ASCII only); empty when signed out."""
    w = who(user)
    return quote(json.dumps(w, separators=(",", ":"))) if w else ""


def mismatch(user: Optional[dict[str, Any]], as_user: Optional[str]) -> bool:
    """True when the page names someone other than the current sign-in."""
    if not as_user:
        return False
    w = who(user)
    if not w:
        return False
    return as_user.strip() != w["id"]


def refusal(user: Optional[dict[str, Any]], opened_for: str) -> dict[str, Any]:
    """The 409 body. ``detail`` is the sentence every application already shows
    for a failed request; busy.js reads the rest to draw its pop-up."""
    now = (who(user) or {}).get("name") or "someone else"
    return {
        "detail": (f"This page was opened for another person, but this browser is now "
                   f"signed in as {now}. Nothing was done. Reload the page to carry on "
                   f"as {now}."),
        "reason": REASON,
        "signedInAs": who(user),
        "openedFor": opened_for,
    }
