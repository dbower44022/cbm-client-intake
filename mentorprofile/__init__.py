"""My Profile app (``/mentorprofile``).

A self-service tool where every signed-in member edits their OWN record
(prds/my-profile-plan.md, rulings MP1 to MP7): a mentor their
``CMentorProfile`` + linked Contact, with a live preview styled like the
public website mentor page; a member typed Member the fields about the
person; a sign-in with no member record the details on its own Contact. The
package and the address keep the page's first name, My Mentor Profile. No
team gate; every operation is scoped server-side to the caller's own record,
and edits run as the logged-in user (their token) so EspoCRM enforces their
ACL.
"""

from .router import router as api_router

__all__ = ["api_router"]
