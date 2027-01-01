"""The member form: a way in for a member who does not mentor (#130).

Rulings MR1, MR2, MR3 and MR9, decisions D4 to D7 of
``prds/130-member-registration-plan.md``, MR3 as changed by ruling TS3 of
topic 177. One public form for every member who
does not mentor (staff, managers, ambassadors), at ``/member/``. A submission
makes or reuses the Contact (typed Member) and makes one mentor profile typed
``Member``, status ``Candidate``, which Mentor Administration reviews. Built
dark behind ``MEMBER_REGISTRATION``: off, the page and its intake address
answer 404, as if absent.
"""

from __future__ import annotations

from pathlib import Path

from core.forms import FormSpec

from .orchestrator import submit_member_application
from .schemas import MemberApplication

SPEC = FormSpec(
    slug="member",
    title="Member",
    submission_model=MemberApplication,
    orchestrator=submit_member_application,
    frontend_dir=Path(__file__).resolve().parent / "frontend",
    enabled_flag="member_registration",
)
