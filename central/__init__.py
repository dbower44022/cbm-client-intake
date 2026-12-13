"""Central services — the central role (prds/central-services-plan.md): the
chapter record, enrollment, the API chapters call, and the sign-in hand-off
from a chapter's application with the people list and its roles."""

from .router import chapter_router, handoff_router, router as api_router

__all__ = ["api_router", "chapter_router", "handoff_router"]
