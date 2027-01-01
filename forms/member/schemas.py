"""The member application (#130, ruling MR3).

What the form asks, and no more: the person's name, email typed twice, street,
ZIP code, phone, phone type and contact preference; a required "How would you
like to help?"; a required "Tell us about yourself and who at the chapter you
have spoken to"; an optional "How did you hear about us?"; and one required
consent box for the terms of use, the privacy policy and the code of conduct.
The code of conduct is the mentor code of ethics, as for every member (ruling
TS3 of topic 177, which changes MR3).
"""

from __future__ import annotations

from typing import Optional

from pydantic import Field, model_validator

from core.forms import BaseSubmission, RegistrationEmail

# Policy (Doug, 2026-07-06): a list-backed field never blocks a submission over
# a value the CRM does not know. contact_preference and how_did_you_hear are
# free strings the orchestrator sanitizes against the live CRM lists; help_with
# is the form's own list (options.js), stored as words in a text field (MR9),
# so it is a free string too.


class MemberApplication(BaseSubmission):
    # Identity & contact (the volunteer form's shared part).
    first_name: str = Field(min_length=1, max_length=100)
    middle_initial: Optional[str] = Field(default=None, max_length=1)
    last_name: str = Field(min_length=1, max_length=100)
    preferred_name: Optional[str] = Field(default=None, max_length=100)
    email: RegistrationEmail
    confirm_email: RegistrationEmail
    street: Optional[str] = None
    zip_code: str = Field(min_length=1, max_length=10)
    phone: str = Field(min_length=1, max_length=40)
    phone_type: Optional[str] = Field(default=None, max_length=40)
    # Required on the page only, as on the volunteer form.
    contact_preference: Optional[str] = Field(default=None, max_length=100)

    # How they would help (MR3, MR9).
    help_with: str = Field(min_length=1, max_length=100)
    about_yourself: str = Field(min_length=1, max_length=10000)
    how_did_you_hear: Optional[str] = Field(default=None, max_length=100)

    # Consent: one box for the terms of use, the privacy policy and the code
    # of conduct. Consent to TEXTS is its own optional tick (ruling 9).
    terms_accepted: bool
    sms_consent: bool = False

    @model_validator(mode="after")
    def _cross_field(self) -> "MemberApplication":
        if self.email.lower() != self.confirm_email.lower():
            raise ValueError("email and confirm_email must match")
        if not self.terms_accepted:
            raise ValueError("terms_accepted must be true")
        if not self.help_with.strip():
            raise ValueError("help_with is required")
        if not self.about_yourself.strip():
            raise ValueError("about_yourself is required")
        return self
