"""The storage trial (#158, task 2), against the stand-in."""

from __future__ import annotations

import io

import pytest

from central.resources import files
from core.config import Settings
from scripts import resources_storage_trial as trial
from tests.storage_standin import KEY_ID, REGION, SECRET, StandIn


@pytest.fixture(autouse=True)
def _forget():
    files.forget_proofs()
    yield
    files.forget_proofs()


async def go(s: StandIn, *, apply: bool = True, bucket: str = "", **settings) -> tuple[int, str]:
    out = io.StringIO()
    values = dict(resources_storage_region=REGION, resources_storage_key_id=KEY_ID,
                  resources_storage_secret=SECRET)
    code = await trial.run(Settings(_env_file=None, **{**values, **settings}),
                           bucket=bucket or s.bucket, origin=s.origin + "/", apply=apply, out=out,
                           http=s.client(), clock=s.clock, sleep=s.clock.sleep)
    text = out.getvalue()
    assert SECRET not in text and KEY_ID not in text and "X-Amz" not in text
    return code, text


def fails(text: str) -> set[str]:
    words = {w: name for name, w in trial.CHECKS}
    return {next(n for w, n in words.items() if line[6:].startswith(w))
            for line in text.splitlines() if line.startswith("FAIL")}


async def test_the_dry_run_contacts_nothing():
    s = StandIn()
    code, text = await go(s, apply=False)
    assert code == 0 and not s.requests and "Dry run: nothing was contacted" in text
    assert all(words in text for _, words in trial.CHECKS)


async def test_every_check_passes_on_a_store_that_behaves_and_nothing_is_left():
    s = StandIn()
    code, text = await go(s)
    assert code == 0, text
    assert text.count("pass  ") == len(trial.CHECKS) and "FAIL" not in text
    assert not s.files


@pytest.mark.parametrize("fault, expected", [
    ("no-expiry", {"expires", "upload-expires"}),
    ("late-expiry", {"expires", "upload-expires"}),
    ("ignore-size", {"size", "type", "public"}),
    ("loose-headers", {"copy"}),
    ("no-name", {"opens"}),
    ("no-parts", {"seek"}),
    ("no-cors", {"origin"}),
    ("wide-cors", {"origin", "stranger"}),
    ("failed-copy", {"move"}),
    ("ignore-altered", {"altered", "size", "type", "public", "one"}),
])
async def test_each_fault_is_noticed_and_the_files_still_deleted(fault, expected):
    s = StandIn(faults=(fault,))
    code, text = await go(s)
    assert code == 1 and fails(text) >= expected, text
    if fault not in ("ignore-size", "ignore-altered"):
        assert fails(text) == expected, text
    assert (trial.BACK_TO_DOUG in text) is (fault in ("no-expiry", "late-expiry"))
    assert not s.files


async def test_a_store_that_ignores_the_copy_condition_passes_because_the_move_catches_it():
    """The real store does this (12-23-26): it copies a file replaced since it was read."""
    s = StandIn(faults=("loose-copy",))
    code, text = await go(s)
    assert code == 0, text
    assert not s.files


@pytest.mark.parametrize("faults, words", [
    ((), "refused, but not because the file was replaced"),
    (("loose-copy",), "moved a file that had been replaced"),
])
async def test_a_move_that_trusts_its_first_look_is_noticed(faults, words, monkeypatch):
    async def careless(self, source, target, *, etag):
        there = await self.stat(source)
        try:
            await self._request("PUT", target, headers={
                "x-amz-copy-source": f"/{self.bucket}/{source}",
                "x-amz-copy-source-if-match": f'"{etag}"', "x-amz-acl": "private"})
        except files.StorageChanged:
            raise files.StorageError("something else")
        await self.delete(source)
        return there

    monkeypatch.setattr(files.Storage, "move", careless)
    s = StandIn(faults=faults)
    code, text = await go(s)
    assert code == 1 and "replaced" in fails(text) and words in text, text
    assert not s.files


async def test_a_refused_move_that_leaves_the_file_behind_is_noticed(monkeypatch):
    right = files.Storage.move

    async def untidy(self, source, target, *, etag):
        try:
            return await right(self, source, target, etag=etag)
        except files.StorageChanged:
            await self.write(target, b"left behind", trial.PDF)
            raise

    monkeypatch.setattr(files.Storage, "move", untidy)
    code, text = await go(StandIn())
    assert code == 1 and fails(text) == {"replaced"} and "left at the new place" in text, text


@pytest.mark.parametrize("fault", ["public-list", "public-files", "down"])
async def test_a_bucket_not_proved_private_stops_the_trial(fault, monkeypatch):
    async def no_wait(_s):
        return None

    monkeypatch.setattr(files.asyncio, "sleep", no_wait)
    code, text = await go(StandIn(faults=(fault,)))
    assert code == 1 and "Nothing else was tried" in text and "pass" not in text.split("\n")[0]
    assert trial.BACK_TO_DOUG not in text


async def test_kept_versions_are_said():
    _, text = await go(StandIn(faults=("versions",)))
    assert "keeps versions" in text


async def test_it_refuses_another_bucket_and_a_missing_key():
    s = StandIn()
    code, text = await go(s, bucket="bma-resources")
    assert code == 2 and 'contains "test"' in text
    code, text = await go(s, resources_storage_secret="")
    assert code == 2 and "key is not set" in text and not s.requests
