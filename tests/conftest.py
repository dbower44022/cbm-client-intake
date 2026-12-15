"""Shared fixtures.

The CRM client keeps two pieces of process-wide state — the shared connection
pool and the metadata cache (v0.245.0 / v0.246.0). A test that builds an app
arms the cache for the whole process, so every test starts disarmed and empty
and leaves no pooled sockets behind.
"""

import pytest

from core import espo


@pytest.fixture(autouse=True)
def _isolate_crm_client_state():
    espo.arm_metadata_cache(False)
    espo.clear_metadata_cache()
    yield
    espo.arm_metadata_cache(False)
    espo.clear_metadata_cache()


@pytest.fixture(autouse=True)
def _isolate_settings_cache():
    """``get_settings()`` caches the Settings it builds from the environment.
    A test that sets a variable with ``monkeypatch.setenv`` and then reads the
    settings (``tests.test_campaigns.build`` sets ``CAMPAIGNS_ENABLED=true``)
    leaves that cached object behind when monkeypatch restores the
    environment, so the next test in the same pytest-xdist worker saw the
    switch still on — the partner and funder tab lists gained
    ``sponsoredCampaigns`` at random (#133). Every test starts and ends with
    the settings read afresh. Autouse, so it is set up before ``monkeypatch``
    and torn down after it has restored the environment."""
    from core.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
