"""Central services — the central role (prds/central-services-plan.md): the
chapter record, enrollment and the API chapters call."""

from .router import chapter_router, router as api_router

__all__ = ["api_router", "chapter_router"]
