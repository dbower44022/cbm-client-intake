"""Which application may show which Analytics system page, and to whom
(Doug's rulings AA1, AA2 and AA4, 12-19-26, topic 124;
``prds/124-analytics-access-plan.md``).

Doug's ruling of 12-13-26 (option C) keeps the Analytics application to the
Analytics team and CRM administrators. Two teams lost overview figures with
it, and AA2 gives them back by drawing the whole system page inside each
team's own screen, by the same engine. This module is the ONE list of those
places, a **host**: an application, the one system page it shows, and the
team setting that gates it.

- ``mentoradmin``: the Feedback page, gated by *Mentor Administration teams*
  (``MENTOR_ADMIN_ALLOWED_TEAMS``);
- ``ops``: the Feedback page, gated by *Submission Admin teams*
  (``OPS_ALLOWED_TEAMS``);
- ``ambassador-review``: the Ambassador Program page, gated by *Ambassador
  review teams* (``AMBASSADOR_REVIEW_TEAMS``).

The host's team gate is the boundary, as the Analytics team gate is in the
application: built-in figures compute under the organisation-wide key. The
Analytics view team is never consulted, and nothing about opening
``/analytics`` changes. The page's own switch, each panel's Visible to and
the named-figure rule (``named.py``) all still apply.

A fourth host is a new topic (the plan's *Deliberately left out*). The
endpoints are ``router.hosted_view`` and ``router.hosted_refresh``, and the
drill-down and the downloads accept ``host``; all answer 404 while
``HOSTED_FIGURES`` is off.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class Host:
    """One application that shows one Analytics system page."""

    key: str
    #: The system page's key (``PageSpec.key``) this host shows, and only it.
    page: str
    #: The ``Settings`` property listing the teams that may open it.
    teams_setting: str
    #: The application's name, as its header shows it.
    app: str
    #: What the host's page is called on its toolbar button (AA4).
    title: str

    def teams(self, settings: Any) -> list[str]:
        return list(getattr(settings, self.teams_setting, None) or [])


HOSTS: dict[str, Host] = {
    h.key: h for h in (
        Host("mentoradmin", "feedback", "mentor_admin_allowed_teams_list",
             "Mentor Administration", "Feedback figures"),
        Host("ops", "feedback", "ops_allowed_teams_list",
             "Submission Admin", "Feedback figures"),
        Host("ambassador-review", "ambassador", "ambassador_review_teams_list",
             "Ambassador Review", "Program figures"),
    )
}


def host_for(key: str, page: str) -> Optional[Host]:
    """The host ``key`` when it shows ``page``; None for an unknown host, or
    a page that host does not show (both answer as an unknown page)."""
    host = HOSTS.get(key)
    if host is None or host.page != page:
        return None
    return host
