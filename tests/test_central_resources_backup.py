"""The nightly copy at the second provider and the restore (#158, task 5,
ruling RD3). Both providers, the records and the alert are stand-ins; the last
test runs on a real Postgres when TEST_DATABASE_URL is set."""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import tracemalloc
from datetime import datetime, timedelta, timezone

import httpx
import pytest

import worker
from central.resources import backup, files
from central.resources.files import PROBE_KEY, StorageError
from core.config import Settings, get_settings
from scripts import resources_restore as script
from tests.central_fakes import MemoryResourceStore
from tests.storage_standin import KEY_ID, REGION, SECRET, SecondStandIn, StandIn

PDF, MP4 = files.TYPES["pdf"], files.VIDEO
MB = 1024 * 1024
T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
COPIES = backup.copies


def run(work):
    return asyncio.run(work)


def settings(first, second, **kw):
    return Settings(_env_file=None, **{**dict(
        central_services=True, central_resources=True,
        resources_storage_region=REGION, resources_storage_bucket=first.bucket,
        resources_storage_key_id=KEY_ID, resources_storage_secret=SECRET,
        resources_backup_endpoint=f"https://{second.address}", resources_backup_bucket=second.bucket,
        resources_backup_key_id=KEY_ID, resources_backup_secret=SECRET), **kw})


class World:
    def __init__(self):
        self.store, self.first, self.second = MemoryResourceStore(), StandIn(), SecondStandIn()
        self.told, self.n = [], 0

    def main(self, stand=None, http=None):
        s = stand or self.first
        return files.Storage(region=REGION, bucket=s.bucket, key_id=KEY_ID, secret=SECRET,
                             http=http or s.client(), clock=s.clock)

    def copies(self, http=None):
        return COPIES(settings(self.first, self.second), http=http or self.second.client(),
                             clock=self.second.clock)

    async def file(self, state="passed", kind=PDF, body=None, stored=True, **more):
        self.n += 1
        body = body or f"file {self.n}".encode() * 50
        r = await self.store.add("resource", {"owner": "c", "title": f"Title {self.n}", "audience": "members",
                                              "created_at": T0})
        v = await self.store.add("version", {"resource_id": r["id"], "created_at": T0})
        key = files.file_key(r["id"], v["id"])
        if stored:
            self.first.files[key] = (body, kind, "private")
        f = await self.store.add("file", {
            "resource_id": r["id"], "version_id": v["id"], "role": "main", "state": state, "storage_key": key,
            "content_type": kind, "size": len(body), "etag": hashlib.md5(body).hexdigest(),
            "sha256": hashlib.sha256(body).hexdigest(), "created_at": T0 + timedelta(minutes=self.n), **more})
        return self.store.rows["file"][f["id"]]

    async def night(self, main=None, copies=None, **kw):
        async def tell(text):
            self.told.append(text)
        return await backup.run(self.store, main or self.main(), copies or self.copies(), tell=tell, **kw)

    @property
    def kept(self):
        return {k: v[0] for k, v in self.second.files.items() if k != PROBE_KEY}


@pytest.fixture
def w(monkeypatch):
    files.forget_proofs()
    monkeypatch.setattr(backup, "WAITS", (0, 0))
    yield World()
    files.forget_proofs()


# --- what is copied ---------------------------------------------------------------------------


def test_a_new_file_is_in_the_copy_after_one_pass_and_the_next_pass_only_reads_the_list(w):
    f = run(w.file())
    assert run(w.night()) == {"copied": 1, "proved": 0, "missing": 0, "wrong": 0, "failed": 0}
    assert w.kept == {f["storage_key"]: w.first.files[f["storage_key"]][0]}
    assert f["backed_up_at"] and w.second.files[f["storage_key"]][1:] == (PDF, "private")
    w.second.requests.clear()
    assert set(run(w.night()).values()) == {0} and not w.told
    assert [r.method for r in w.second.requests] == ["GET"], "one list and nothing more"


@pytest.mark.parametrize("state", ["uploading", "waiting", "refused", "replaced"])
def test_a_file_that_has_not_passed_is_never_copied(w, state):
    run(w.file(state=state))
    assert set(run(w.night()).values()) == {0} and not w.kept and not w.told


def test_the_list_is_read_to_its_end(w):
    fs = [run(w.file()) for _ in range(7)]
    run(w.night())
    w.second.page = 2
    listed = run(w.copies().listing())
    assert {f["storage_key"] for f in fs} | {PROBE_KEY} == set(listed)
    assert set(run(w.night()).values()) == {0} and not w.told


def test_a_list_cut_short_is_an_error_and_not_a_missing_copy(w):
    for _ in range(3):
        run(w.file())
    run(w.night())
    w.second.page = 1
    w.second.faults.add("no-token")
    assert run(w.night())["missing"] == 0
    assert len(w.told) == 1 and "did not run" in w.told[0]


# --- each copy is proved ------------------------------------------------------------------------


def test_a_store_that_says_yes_and_keeps_something_else_is_found_out(w):
    w.second.faults.add("corrupt")
    f = run(w.file())
    assert run(w.night())["wrong"] == 1
    assert f["backed_up_at"] is None and len(w.told) == 1 and "its copy is wrong" in w.told[0]


@pytest.mark.parametrize("fault", ["", "trusting"])
def test_a_main_file_that_is_not_the_checked_one_never_takes_the_copys_name(w, fault):
    w.second.faults.add(fault)   # the provider does not say whether it checks a fingerprint
    f = run(w.file())
    good = w.first.files[f["storage_key"]]
    for body in (b"x" * f["size"], good[0] + b"more", good[0][:-1]):
        w.first.files[f["storage_key"]] = (body, PDF, "private")
        assert run(w.night())["failed"] == 1 and not w.kept and f["backed_up_at"] is None
    w.first.files[f["storage_key"]] = good
    assert run(w.night())["copied"] == 1


def test_a_copy_never_proved_is_proved_and_not_sent_again(w):
    f = run(w.file())
    w.second.files[f["storage_key"]] = w.first.files[f["storage_key"]]   # sent, then the worker stopped
    assert run(w.night())["proved"] == 1 and f["backed_up_at"]


# --- a provider that answers 403 for a file that is not there ------------------------------------


class Forbidding(SecondStandIn):
    """As Backblaze answered on 01-01-27: 403 to a HEAD or a GET of a file that
    is not there. ``refused`` are the files it does not show though they are
    there; ``no-list`` refuses every list, ``no-search`` only one by prefix."""

    refused: frozenset[str] = frozenset()

    def _answer(self, r):
        key, prefix = r.url.path.lstrip("/"), r.url.params.get("prefix")
        signed = "authorization" in r.headers
        if signed and not key and ("no-list" in self.faults or (prefix and "no-search" in self.faults)):
            return self._error(403, "AccessDenied")
        if signed and r.method == "HEAD" and key in self.refused:
            return self._error(403, "AccessDenied")
        out = super()._answer(r)
        return self._error(403, "AccessDenied") if out.status_code == 404 else out

    def _list(self, query):
        every = self.files
        self.files = {k: v for k, v in every.items() if k.startswith(query.get("prefix", ""))}
        try:
            return super()._list(query)
        finally:
            self.files = every


@pytest.fixture
def strict(w):
    w.second = Forbidding()
    return w


def lists(stand):
    return [r.url.params.get("prefix") for r in stand.requests if r.url.path == "/" and "authorization" in r.headers]


def test_a_403_for_an_absent_file_copies_every_file_once(strict):
    w = strict
    fs = [run(w.file()) for _ in range(3)]
    assert run(w.night()) == {"copied": 3, "proved": 0, "missing": 0, "wrong": 0, "failed": 0}
    assert w.kept == {f["storage_key"]: w.first.files[f["storage_key"]][0] for f in fs} and not w.told
    asked = lists(w.second)
    assert asked[0] is None and None not in asked[1:], "the whole list is read once"
    assert set(asked[1:]) == {PROBE_KEY, *(f["storage_key"] for f in fs)}
    w.second.requests.clear()
    assert set(run(w.night()).values()) == {0} and not w.told and lists(w.second) == [None]


def test_a_missing_copy_is_made_again_where_absent_is_403(strict):
    w = strict
    f = run(w.file())
    run(w.night())
    del w.second.files[f["storage_key"]]
    assert run(w.night())["missing"] == 1 and f["storage_key"] in w.kept
    assert len(w.told) == 1 and "A new one was made" in w.told[0]


def test_a_longer_name_in_the_list_is_not_the_file(strict):
    strict.second.files[PROBE_KEY + "x"] = (b"another", PDF, "private")
    assert run(strict.copies()._stat_or_none(PROBE_KEY)) is None


@pytest.mark.parametrize("fault, words", [("no-list", "did not run"), ("no-search", "could not be copied")])
def test_a_key_that_may_not_list_is_told_and_nothing_is_sent(strict, fault, words):
    w = strict
    f = run(w.file())
    w.second.faults.add(fault)
    assert run(w.night())["failed"] == 1 and not w.second.files and f["backed_up_at"] is None
    assert len(w.told) == 1 and words in w.told[0] and "(403" in w.told[0]
    assert not [r for r in w.second.requests if r.method == "PUT"]


def test_a_file_there_that_is_not_shown_is_told_and_never_sent_again(strict):
    w = strict
    f = run(w.file())
    w.second.files[f["storage_key"]] = (b"already here", PDF, "private")
    w.second.refused = frozenset({f["storage_key"]})
    assert run(w.night())["failed"] == 1 and w.kept == {f["storage_key"]: b"already here"}
    assert len(w.told) == 1 and "refused a HEAD request (403)" in w.told[0]
    assert not [r for r in w.second.requests if r.method == "PUT" and f["storage_key"] in str(r.url)]


@pytest.mark.parametrize("status", [400, 401, 405, 410])
def test_no_other_refusal_asks_the_list(w, status):
    asked = []

    def answer(r):
        asked.append(r.method)
        return httpx.Response(status)

    copies = w.copies(http=httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    with pytest.raises(StorageError, match=str(status)):
        run(copies._stat_or_none(PROBE_KEY))
    assert asked == ["HEAD"]


def test_a_404_is_still_enough_and_the_main_storage_still_takes_a_403_as_a_refusal(w):
    assert run(w.copies()._stat_or_none(PROBE_KEY)) is None
    assert [r.method for r in w.second.requests] == ["HEAD"]
    asked = []

    def answer(r):
        asked.append(r.method)
        return httpx.Response(403)

    with pytest.raises(StorageError, match="403"):
        run(w.main(http=httpx.AsyncClient(transport=httpx.MockTransport(answer)))._stat_or_none(PROBE_KEY))
    assert asked == ["HEAD"]


# --- missing and wrong copies -------------------------------------------------------------------


def test_a_missing_copy_is_told_once_and_made_again(w):
    f, _ = run(w.file()), run(w.file())
    run(w.night())
    del w.second.files[f["storage_key"]]
    assert run(w.night())["missing"] == 1
    assert len(w.told) == 1 and "Title 1" in w.told[0] and "A new one was made" in w.told[0]
    assert "Title 2" not in w.told[0]
    assert f["storage_key"] in w.kept
    run(w.night())
    assert len(w.told) == 1


@pytest.mark.parametrize("body", [b"short", None], ids=["another size", "the same size"])
def test_a_wrong_copy_is_told_and_left_as_it_is(w, body):
    f = run(w.file())
    run(w.night())
    bad = body or b"z" * f["size"]
    w.second.files[f["storage_key"]] = (bad, PDF, "private")   # the stand-in fails on a second upload
    assert run(w.night())["wrong"] == 1 and w.kept[f["storage_key"]] == bad
    assert len(w.told) == 1 and "is wrong" in w.told[0] and f["backed_up_at"] is None


def test_many_problems_are_one_message(w):
    for _ in range(9):
        run(w.file(stored=False))
    assert run(w.night())["failed"] == 9
    assert len(w.told) == 1 and w.told[0].count("\n- ") == backup.NAMED and "…and 4 more" in w.told[0]


def test_a_file_replaced_while_the_pass_runs_is_no_problem(w):
    f, gone = run(w.file()), run(w.file())
    good = w.main()
    stream = good.stream

    async def meanwhile(key, *a):
        if key == gone["storage_key"]:
            gone.update(state="replaced")
            del w.first.files[key]
        async for piece in stream(key, *a):
            yield piece

    good.stream = meanwhile
    assert run(w.night(good)) == {"copied": 1, "proved": 0, "missing": 0, "wrong": 0, "failed": 0}
    assert not w.told and list(w.kept) == [f["storage_key"]]


def test_a_provider_that_is_down_is_told_once_and_the_pass_gives_up(w):
    for _ in range(12):
        run(w.file())
    w.second.faults.add("down")
    run(w.night())
    assert len(w.told) == 1 and "did not run" in w.told[0]
    w.second.faults.clear()
    w.first.faults.add("down")
    assert run(w.night())["failed"] == backup.GIVE_UP
    assert len(w.told) == 2 and "The pass stopped" in w.told[1]


def test_a_busy_provider_is_tried_again(w):
    run(w.file())
    copies = w.copies()
    answer, busy = w.second.answer, [2]

    def often(r):
        if r.method == "PUT" and PROBE_KEY not in str(r.url) and busy[0]:
            busy[0] -= 1
            return httpx.Response(503, text="<Error><Code>ServiceUnavailable</Code></Error>")
        return answer(r)

    copies._http = httpx.AsyncClient(transport=httpx.MockTransport(often))
    assert run(w.night(copies=copies))["copied"] == 1 and not w.told


def test_a_public_bucket_at_the_second_provider_is_not_used(w):
    run(w.file())
    w.second.faults.add("public-files")
    assert run(w.night())["failed"] == 1 and not w.kept and "is public" in w.told[0]


# --- interruption -------------------------------------------------------------------------------


class Killed(BaseException):
    """The worker's process is gone."""


def test_a_pass_cut_off_anywhere_goes_on_the_next_night(w, monkeypatch):
    def fresh():
        w.first.files.clear(), w.second.files.clear(), w.store.rows["file"].clear()
        files.forget_proofs()
        return [run(w.file()), run(w.file(kind=MP4))]

    def counted(at=None):
        steps = [0]

        def step():
            steps[0] += 1
            if steps[0] == at:
                raise Killed

        def transport(stand):
            def answer(r):
                step()
                out = stand.answer(r)
                step()
                return out
            return httpx.AsyncClient(transport=httpx.MockTransport(answer))

        change = MemoryResourceStore.change

        async def changed(self, *a, **kw):
            step()
            out = await change(self, *a, **kw)
            step()
            return out

        monkeypatch.setattr(MemoryResourceStore, "change", changed)
        try:
            run(w.night(w.main(http=transport(w.first)), w.copies(http=transport(w.second))))
        except Killed:
            pass
        finally:
            monkeypatch.setattr(MemoryResourceStore, "change", change)
        return steps[0]

    fresh()
    total = counted()
    assert total > 20
    for at in range(1, total + 1):
        fs = fresh()
        counted(at)
        files.forget_proofs()
        run(w.night())
        assert all(f["backed_up_at"] for f in fs) and len(w.kept) == 2, at
        assert not w.told, at


# --- a large video ------------------------------------------------------------------------------


class Film(httpx.AsyncByteStream):
    def __init__(self, size):
        self.size = size

    async def __aiter__(self):
        for _ in range(self.size // (64 * 1024)):
            yield b"\7" * (64 * 1024)


def test_a_2_gb_video_is_copied_without_being_held_in_memory_and_others_go_on_meanwhile(w):
    size, sha = 2048 * MB, hashlib.sha256()
    for _ in range(2048):
        sha.update(b"\7" * MB)
    f = run(w.file(kind=MP4))
    f.update(size=size, sha256=sha.hexdigest())
    arrived, longest = [0], [0.0]

    class Through(httpx.AsyncBaseTransport):
        def __init__(self, stand):
            self.stand = stand

        async def handle_async_request(self, r):
            film = f["storage_key"] in str(r.url)
            if film and r.method == "PUT":
                assert r.headers["content-length"] == str(size) and "transfer-encoding" not in r.headers
                assert r.headers["x-amz-content-sha256"] == f["sha256"]
                async for piece in r.stream:
                    arrived[0] += len(piece)
                return httpx.Response(200)
            if film and r.method == "GET":
                return httpx.Response(200, stream=Film(size))
            await r.aread()
            return self.stand.answer(r)

    async def go():
        loop, over = asyncio.get_running_loop(), asyncio.Event()

        async def delivery():
            while not over.is_set():
                at = loop.time()
                await asyncio.sleep(0.005)
                longest[0] = max(longest[0], loop.time() - at)

        other = asyncio.create_task(delivery())
        done = await w.night(w.main(http=httpx.AsyncClient(transport=Through(w.first))),
                             w.copies(http=httpx.AsyncClient(transport=Through(w.second))))
        over.set()
        await other
        return done

    tracemalloc.start()
    done = run(go())
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert done["copied"] == 1 and arrived[0] == size, w.told
    assert peak < 16 * MB, f"{peak / MB:.1f} MB"
    assert longest[0] < 1.0, "the event loop was held up"


# --- the settings, the key and the words --------------------------------------------------------


def test_the_second_store_has_no_way_to_delete_or_replace(w):
    f = run(w.file())
    run(w.night())
    c, key = w.copies(), f["storage_key"]
    for call in (lambda: c.delete(key), lambda: c.move(key, key, etag="x"), lambda: c.write(key, b"x", PDF),
                 lambda: c.upload_link(key, size=1, content_type=PDF, limit=1, seconds=1)):
        with pytest.raises(NotImplementedError):
            run(call())

    async def again():
        async def pieces():
            yield b"x"
        await c.fill(key, pieces(), size=1, sha256=hashlib.sha256(b"x").hexdigest(), content_type=PDF)

    with pytest.raises(files.StorageChanged):
        run(again())


@pytest.mark.parametrize("address, host", [
    ("https://s3.us-east-005.backblazeb2.com", "b-copy.s3.us-east-005.backblazeb2.com"),
    ("s3.eu-central-003.backblazeb2.com/", "b-copy.s3.eu-central-003.backblazeb2.com"),
    ("http://s3.us-east-005.backblazeb2.com", None), ("https://example.com", None),
    ("https://s3.us-east-005.backblazeb2.com/b-copy", None), ("https://s3.x.y@evil.example", None)])
def test_the_address_is_the_one_the_providers_console_shows(address, host):
    def make():
        return backup.Copies(endpoint=address, bucket="b-copy", key_id="k", secret="s")
    if host is None:
        with pytest.raises(StorageError):
            make()
    else:
        assert make().host == host and make().region == host.split(".")[2]


OFF = [{"central_services": False}, {"central_resources": False}, *(
    {f"resources_backup_{k}": " "} for k in ("endpoint", "bucket", "key_id", "secret"))]


@pytest.mark.parametrize("off", OFF, ids=lambda x: next(iter(x)))
def test_it_runs_only_with_every_setting_and_the_switch(w, monkeypatch, off):
    began = []

    async def nightly(s, *, on):
        began.append(on)

    monkeypatch.setattr(backup, "nightly", nightly)

    async def go():
        past = datetime.now(timezone.utc) - timedelta(seconds=1)
        s = settings(w.first, w.second, **off)
        assert worker._start_resources_backup(s, None, (7, past)) == (None, None)
        s = settings(w.first, w.second)
        task, booked = worker._start_resources_backup(s, None, None)
        assert task is None and booked[0] == 7 and booked[1].hour == 7, "it waits for its hour"
        assert worker._start_resources_backup(s, None, booked) == (None, booked)
        moved = worker._start_resources_backup(settings(w.first, w.second, resources_backup_hour_utc=3), None, booked)
        assert moved[0] is None and moved[1][1].hour == 3
        task, booked = worker._start_resources_backup(s, None, (7, past))
        assert booked[1] > datetime.now(timezone.utc), "once a night"
        assert worker._start_resources_backup(s, task, (7, past))[0] is task, "one at a time"
        await task
        assert len(began) == 1

    run(go())


def test_the_switch_turned_off_stops_the_pass_before_the_next_file(w):
    run(w.file()), run(w.file())
    answers = iter([True, False])
    assert run(w.night(on=lambda: next(answers)))["copied"] == 1 and len(w.kept) == 1


def test_the_worker_runs_the_copy_and_stops_it_at_the_end(w, monkeypatch):
    """The worker itself, as the central system alone runs it."""
    for k, v in {"CENTRAL_ONLY": "true", "CENTRAL_SERVICES": "true", "CENTRAL_RESOURCES": "true",
                 "ESPO_DRY_RUN": "true", "WORKER_POLL_SECONDS": "0", "RESOURCES_BACKUP_BUCKET": "b-copy",
                 "RESOURCES_BACKUP_ENDPOINT": w.second.address, "RESOURCES_BACKUP_KEY_ID": "k",
                 "RESOURCES_BACKUP_SECRET": "s"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    beats, stops, state = [0], [], []

    class Store:
        async def heartbeat(self, **kw):
            await asyncio.sleep(0.01)
            beats[0] += 1
            if state and beats[0] > state[0] + 5:
                stops[0]()

        def __getattr__(self, name):
            async def nothing(*a, **kw):
                return None
            return nothing

    async def nightly(s, *, on):
        state.append(beats[0])
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            state.append("stopped")
            raise

    async def main():
        loop = asyncio.get_running_loop()
        monkeypatch.setattr(loop, "add_signal_handler", lambda sig, stop: stops.append(stop), raising=False)
        await asyncio.wait_for(worker.main(), 20)
        state.append("over")

    async def swept(s):
        return datetime.max.replace(tzinfo=timezone.utc)

    monkeypatch.setattr(backup, "nightly", nightly)
    monkeypatch.setattr(worker, "_next_local_hour", lambda *a, **kw: datetime.now(timezone.utc))
    monkeypatch.setattr(worker, "_central_sweep", swept)
    monkeypatch.setattr(worker.store_mod, "make_store", lambda s: Store())
    try:
        run(main())
    finally:
        get_settings.cache_clear()
    assert state[1:] == ["stopped", "over"] and beats[0] > state[0] + 5


@pytest.mark.parametrize("fault", ["", "down", "corrupt", "public-files"])
def test_no_key_and_no_link_is_ever_logged_or_sent(w, monkeypatch, caplog, fault):
    f = run(w.file())
    w.second.faults.add(fault)
    told = []

    async def send(s, text):
        told.append(text)

    monkeypatch.setattr("core.monitoring.send_alert", send)
    monkeypatch.setattr(backup, "resource_store", lambda s: w.store)
    monkeypatch.setattr(backup, "storage", lambda s: w.main())
    monkeypatch.setattr(backup, "copies", lambda s: w.copies())
    with caplog.at_level(logging.DEBUG):
        run(backup.nightly(settings(w.first, w.second), on=lambda: True))
    words = "\n".join([*told, caplog.text])
    assert len(told) == (1 if fault else 0) and (fault or f["backed_up_at"])
    assert words and not any(x in words for x in (SECRET, KEY_ID, "Signature=", "X-Amz"))


def test_a_fault_of_ours_is_told_and_does_not_stop_the_worker(w, monkeypatch):
    told = []

    async def send(s, text):
        told.append(text)

    class Broken:
        async def find(self, *a, **kw):
            raise RuntimeError(f"postgres://user:{SECRET}@host")

    monkeypatch.setattr("core.monitoring.send_alert", send)
    monkeypatch.setattr(backup, "resource_store", lambda s: Broken())
    monkeypatch.setattr(backup, "storage", lambda s: w.main())
    monkeypatch.setattr(backup, "copies", lambda s: w.copies())
    run(backup.nightly(settings(w.first, w.second), on=lambda: True))
    assert len(told) == 1 and "RuntimeError" in told[0] and SECRET not in told[0]


# --- the restore --------------------------------------------------------------------------------


KINDS = [PDF, MP4, files.TYPES["docx"], files.TYPES["pptx"], files.TYPES["xlsx"], files.TYPES["png"],
         files.TYPES["jpg"], files.TYPES["vtt"]]


def back(w, target, *, apply=True, **kw):
    out = io.StringIO()
    code = run(script.restore(settings(w.first, w.second), w.store, w.copies(), w.main(target),
                              apply=apply, http=target.client(), out=out, **kw))
    text = out.getvalue()
    assert not any(x in text for x in (SECRET, KEY_ID, "X-Amz", "https://"))
    return code, text


def backed_up(w):
    fs = [run(w.file(kind=k)) for k in KINDS]
    run(w.night())
    files.forget_proofs()
    return fs, StandIn("bma-resources-restore-test")


def test_the_restore_rebuilds_an_empty_bucket_and_every_fingerprint_matches(w):
    fs, empty = backed_up(w)
    code, text = back(w, empty)
    assert code == 0, text
    assert {f["storage_key"] for f in fs} == set(empty.files) - {PROBE_KEY}
    for f in fs:
        body, kind, acl = empty.files[f["storage_key"]]
        assert (hashlib.sha256(body).hexdigest(), kind, acl) == (f["sha256"], f["content_type"], "private")
    assert text.count("pass  ") == len(KINDS) and "8 of 8" in text and "The restore is complete" in text


def test_the_dry_run_writes_nothing_and_names_what_has_no_copy(w):
    fs, empty = backed_up(w)
    del w.second.files[fs[0]["storage_key"]]
    w.second.files["someone/else"] = (b"x", PDF, "private")
    empty.requests.clear(), w.second.requests.clear()
    code, text = back(w, empty, apply=False)
    assert code == 0 and "Dry run: nothing was written" in text and not empty.files
    assert {r.method for r in empty.requests + w.second.requests} == {"GET"}
    assert "Title 1 (main" in text and text.count("HAS NO COPY") == 1 and "1 that no record names" in text


def test_a_bucket_that_is_not_empty_is_refused_unless_told_in_words(w):
    fs, target = backed_up(w)
    target.files["resources/other"] = (b"theirs", PDF, "private")
    for words in ("", "yes", script.NOT_EMPTY.upper()):
        code, text = back(w, target, not_empty=words)
        assert code == 2 and "refused" in text and len(target.files) == 1
    code, text = back(w, target, not_empty=script.NOT_EMPTY)
    assert code == 0 and target.files["resources/other"][0] == b"theirs" and len(target.files) == len(fs) + 2


def test_a_restore_goes_on_after_an_interruption_and_never_replaces_a_file(w):
    fs, target = backed_up(w)
    target.files[fs[0]["storage_key"]] = w.first.files[fs[0]["storage_key"]]
    target.files[fs[1]["storage_key"]] = (b"n" * fs[1]["size"], MP4, "private")
    code, text = back(w, target, not_empty=script.NOT_EMPTY)
    assert code == 1 and "6 were copied now" in text and "NOT complete" in text
    assert text.count("FAIL") == 1 and target.files[fs[1]["storage_key"]][0] == b"n" * fs[1]["size"]


def test_a_wrong_or_missing_copy_fails_the_restore_and_is_not_written(w):
    fs, empty = backed_up(w)
    w.second.files[fs[0]["storage_key"]] = (b"n" * fs[0]["size"], PDF, "private")
    del w.second.files[fs[1]["storage_key"]]
    code, text = back(w, empty)
    assert code == 1 and text.count("FAIL") == 2 and "6 of 8" in text
    assert not {fs[0]["storage_key"], fs[1]["storage_key"]} & set(empty.files)


def test_without_records_or_settings_nothing_is_restored(w):
    empty, out = StandIn(), io.StringIO()
    assert back(w, empty)[0] == 2 and not empty.files
    s = settings(w.first, w.second)
    assert run(script.restore(s, None, w.copies(), w.main(), apply=True, out=out)) == 2
    assert run(script.restore(s, w.store, None, w.main(), apply=True, out=out)) == 2


def test_a_file_that_does_not_open_by_a_link_fails_the_restore(w):
    _, empty = backed_up(w)
    empty.faults.add("no-parts")
    code, text = back(w, empty)
    assert code == 1 and "NOT complete" in text


# --- real Postgres ------------------------------------------------------------------------------

from tests.test_central_resources_store_pg import pytestmark as _needs_postgres  # noqa: E402
from tests.test_central_resources_store_pg import store  # noqa: E402,F401 — a fixture


@_needs_postgres
async def test_the_pass_and_the_restore_on_real_records(w, store):  # noqa: F811
    w.store.rows, memory = {k: {} for k in w.store.rows}, w.store
    w.store = store
    real_add = store.add

    async def add(table, values):
        row = await real_add(table, values)
        memory.rows[table][row["id"]] = row
        return row

    store.add = add
    w.store.rows = memory.rows
    f, _ = await w.file(), await w.file(state="refused")
    assert (await w.night())["copied"] == 1
    assert (await store.get("file", f["id"]))["backed_up_at"] is not None
    assert set((await w.night()).values()) == {0}
    del w.second.files[f["storage_key"]]
    assert (await w.night())["missing"] == 1 and len(w.told) == 1
    files.forget_proofs()
    empty, out = StandIn("bma-resources-restore-test"), io.StringIO()
    assert await script.restore(settings(w.first, w.second), store, w.copies(), w.main(empty), apply=True,
                                http=empty.client(), out=out) == 0, out.getvalue()
