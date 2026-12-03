"""The DigitalOcean integration test (prds/server-admin-plan.md phase 5a)."""

from __future__ import annotations

import asyncio

from core.config import Settings
from core.digitalocean import DOError, DOForbidden
from integrations.checks import digitalocean as do_check
from integrations.registry import BY_KEY


class FakeDO:
    """One token's view of DigitalOcean; ``forbid`` names the reads refused."""

    def __init__(self, forbid=(), apps=None, snapshot=None):
        self.forbid = set(forbid)
        self._apps = apps if apps is not None else [
            {"live_url": "https://x.ondigitalocean.app", "spec": {"name": "bma-intake",
             "domains": [{"domain": "apps.example.org"}]}}]
        self.snapshot = snapshot
        self.snapshots_asked = []

    def _check(self, what):
        if what in self.forbid:
            raise DOForbidden(f"DigitalOcean refused /{what} (403): the token lacks the permission.")

    async def droplets(self):
        self._check("droplets")
        return [{"name": "crm"}, {"name": "docs"}]

    async def get(self, path, params=None):
        self._check(path.strip("/"))
        return {}

    async def firewalls(self):
        self._check("firewalls")
        return []

    async def balance(self):
        self._check("balance")
        return {"month_to_date_usage": "12.40"}

    async def apps(self):
        self._check("apps")
        return self._apps

    async def snapshot_droplet(self, droplet_id, name):
        self.snapshots_asked.append((droplet_id, name))
        if self.snapshot:
            raise self.snapshot
        return {"id": 1}


def _run(settings, clients):
    deps = do_check.Deps(client=lambda token: clients[token])
    return asyncio.run(do_check.run(settings, deps))


def _by_key(result):
    return {c["key"]: (c["outcome"], c["detail"]) for c in result["checks"]}


def _settings(**kw):
    base = dict(do_api_token="read", app_base_url="https://apps.example.org")
    base.update(kw)
    return Settings(**base)


def test_the_registry_entry():
    integ = BY_KEY["digitalocean"]
    assert integ.name == "DigitalOcean" and integ.in_use_setting == "digitalocean_in_use"
    assert [s.key for s in integ.switches] == ["do_api_token"]
    assert integ.test_module == "integrations.checks.digitalocean"
    assert Settings().digitalocean_in_use is True


def test_every_permission_present_and_no_snapshot_token():
    result = _run(_settings(), {"read": FakeDO()})
    checks = _by_key(result)
    assert all(checks[k][0] == "ok" for k in
               ("settings", "droplets", "images", "snapshots", "firewalls", "billing", "hosting"))
    assert checks["snapshot_token"][0] == "skipped"
    facts = {f["label"]: f["value"] for f in result["facts"]}
    assert facts["Droplets"] == "2: crm, docs" and facts["Spend this month"] == "$12.40"
    assert facts["This application"] == "bma-intake"


def test_a_missing_permission_is_named():
    result = _run(_settings(), {"read": FakeDO(forbid={"images", "balance"})})
    checks = _by_key(result)
    assert checks["images"][0] == "failed" and "image:read" in checks["images"][1]
    # Billing is optional: DigitalOcean did not offer it to every team member.
    assert checks["billing"][0] == "skipped" and "Spend not shown" in checks["billing"][1]
    assert checks["droplets"][0] == "ok"


def test_no_token_blocks_the_reads():
    checks = _by_key(_run(_settings(do_api_token=""), {}))
    assert checks["settings"][0] == "failed" and checks["droplets"][0] == "unknown"


def test_the_application_in_another_account():
    clients = {"read": FakeDO(apps=[]), "app": FakeDO()}
    assert _by_key(_run(_settings(), clients))["hosting"][0] == "failed"
    assert _by_key(_run(_settings(do_app_api_token="app"), clients))["hosting"][0] == "ok"


def test_the_snapshot_token_is_probed_without_making_anything():
    ok = FakeDO(snapshot=DOError("DigitalOcean answered 404 for /droplets/1/actions. not found"))
    checks = _by_key(_run(_settings(do_snapshot_token="snap"), {"read": FakeDO(), "snap": ok}))
    assert checks["snapshot_token"][0] == "ok" and ok.snapshots_asked[0][0] == "1"
    refused = FakeDO(snapshot=DOForbidden("DigitalOcean refused /droplets/1/actions (403)"))
    checks = _by_key(_run(_settings(do_snapshot_token="snap"), {"read": FakeDO(), "snap": refused}))
    assert checks["snapshot_token"][0] == "failed" and "image:create" in checks["snapshot_token"][1]
    odd = FakeDO(snapshot=DOError("DigitalOcean answered 500 for /droplets/1/actions."))
    checks = _by_key(_run(_settings(do_snapshot_token="snap"), {"read": FakeDO(), "snap": odd}))
    assert checks["snapshot_token"][0] == "unknown"


def test_no_token_value_reaches_the_result():
    result = _run(_settings(do_api_token="dop_v1_secretvalue"), {"dop_v1_secretvalue": FakeDO()})
    assert "dop_v1_secretvalue" not in repr(result)
