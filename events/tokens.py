"""Self-service cancellation tokens (EV-16).

A registrant must be able to cancel from a link in their email, with no login.
The link therefore carries a token that proves "the holder of this link was sent
it for this registration" — and nothing else.

**Derived, not stored.** The token is an HMAC of the registration id keyed by an
app secret, so there is no table to keep, nothing to expire, and no extra CRM
field.

**Which secret (12-07-26, Doug, option B).** Links are signed with a key
derived from ``APP_ENCRYPTION_KEY``, because both processes hold it: the worker
sends most event emails and never had ``SESSION_SECRET``, so every link it
signed came out empty (found in the Association's events check). Every key in
a ``NEW,OLD`` rotation verifies, and ``SESSION_SECRET`` still verifies the links
the web process signed before this change. :func:`signing_secrets` is the one
rule; use :func:`url_for` and :func:`read`, never the bare functions with a
setting of your own choosing.

Compared in constant time (EV-83), and the id is carried in the clear alongside
the signature so a tampered token fails signature verification rather than
resolving to someone else's registration.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any, Optional

_PURPOSE = b"cbm-event-registration-cancel-v1"
#: Separates the cancel-link key from every other use of APP_ENCRYPTION_KEY.
_DERIVE = b"cbm-cancel-link-signing-key-v2"
#: Enough to make guessing hopeless without making the URL unwieldy.
_DIGEST_CHARS = 32


class TokenError(ValueError):
    """The token is malformed, unsigned, or signed with a different secret."""


def _signature(registration_id: str, secret: str) -> str:
    mac = hmac.new(secret.encode(), _PURPOSE + registration_id.encode(), hashlib.sha256)
    return mac.hexdigest()[:_DIGEST_CHARS]


def make_cancel_token(registration_id: str, secret: str) -> str:
    """``<registration id>.<signature>`` — safe to put in a URL."""
    if not secret:
        raise TokenError("No app secret is configured; cancel links cannot be signed.")
    if not registration_id:
        raise TokenError("A registration id is required.")
    return f"{registration_id}.{_signature(registration_id, secret)}"


def read_cancel_token(token: str, secret: str) -> str:
    """The registration id a valid token refers to.

    Raises :class:`TokenError` for anything that doesn't verify — the caller
    turns that into the same generic "this link is not valid" response for every
    failure mode, so the endpoint can't be used to probe which ids exist.
    """
    if not secret:
        raise TokenError("No app secret is configured.")
    if not token or "." not in token:
        raise TokenError("Malformed cancellation link.")
    registration_id, _, signature = token.rpartition(".")
    if not registration_id or not signature:
        raise TokenError("Malformed cancellation link.")
    if not hmac.compare_digest(signature, _signature(registration_id, secret)):
        raise TokenError("This cancellation link is not valid.")
    return registration_id


def cancel_url(registration_id: str, secret: str, base_url: str) -> Optional[str]:
    """The full self-service cancel URL, or None when it can't be signed."""
    try:
        token = make_cancel_token(registration_id, secret)
    except TokenError:
        return None
    return f"{base_url.rstrip('/')}/api/events/registrations/{token}/cancel"


def _derived(encryption_key: str) -> str:
    return hmac.new(encryption_key.encode(), _DERIVE, hashlib.sha256).hexdigest()


def signing_secrets(settings: Any) -> list[str]:
    """Every secret a cancel link may be signed with, the signing one first:
    a key derived from each ``APP_ENCRYPTION_KEY`` entry (the first signs),
    then ``SESSION_SECRET`` for links signed before 12-07-26 (and the signer
    of last resort on a deployment with no encryption key)."""
    out: list[str] = []
    raw = (getattr(settings, "app_encryption_key", "") or "").strip()
    for key in (k.strip() for k in raw.split(",")):
        if key:
            out.append(_derived(key))
    session = (getattr(settings, "session_secret", "") or "").strip()
    if session:
        out.append(session)
    return out


def can_sign(settings: Any) -> bool:
    return bool(signing_secrets(settings))


def url_for(settings: Any, registration_id: str) -> Optional[str]:
    """The cancel link for one registration, or None when this process can
    sign nothing or has no address to put in front of it."""
    secrets = signing_secrets(settings)
    base = (getattr(settings, "app_base_url", "") or "").strip()
    if not secrets or not base:
        return None
    return cancel_url(registration_id, secrets[0], base)


def read(token: str, settings: Any) -> str:
    """The registration id a token refers to, under any accepted secret.
    Raises :class:`TokenError` with one message for every failure."""
    secrets = signing_secrets(settings)
    if not secrets:
        raise TokenError("No app secret is configured.")
    for secret in secrets:
        try:
            return read_cancel_token(token, secret)
        except TokenError as exc:
            if "Malformed" in str(exc):
                raise
    raise TokenError("This cancellation link is not valid.")
