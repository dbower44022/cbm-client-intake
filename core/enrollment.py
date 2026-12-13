"""One-time enrollment codes and the tokens they are traded for.

Shared by Server Administration (an agent enrolls a CRM server) and central
services (a chapter's application enrolls in the central system,
prds/central-services-plan.md CS5). Neither stores a code or a token: only
the SHA-256 hash from :func:`digest`.
"""

from __future__ import annotations

import hashlib
import secrets

#: No 0/O and no 1/I, so a code read aloud or typed from a message is not misread.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def digest(secret: str) -> str:
    """The stored form of a code or a token."""
    return hashlib.sha256(secret.strip().encode("utf-8")).hexdigest()


def new_code() -> str:
    """A one-time enrollment code: three groups of four, such as K7QM-2XPA-9RTE."""
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(12))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def clean_code(code: str) -> str:
    """A typed or pasted code as it was issued: capitals, spaces dropped."""
    return "".join(str(code or "").split()).upper()


def new_token() -> str:
    """The long-lived secret a code is traded for."""
    return secrets.token_urlsafe(32)
