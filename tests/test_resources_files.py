"""The files of Resources in object storage (#158, task 2; rulings RD1, RD2)."""

from __future__ import annotations

import re
import uuid
from types import SimpleNamespace
from urllib.parse import unquote

import pytest

from central.resources import files
from central.resources.files import (
    TYPES, VIDEO, Storage, StorageChanged, StorageError, StorageNotFound, StoragePublic)
from core.config import Settings
from tests.storage_standin import KEY_ID, REGION, SECRET, StandIn

PDF = TYPES["pdf"]
MB = 1024 * 1024


@pytest.fixture(autouse=True)
def _forget(monkeypatch):
    files.forget_proofs()

    async def no_wait(_seconds):
        return None

    monkeypatch.setattr(files.asyncio, "sleep", no_wait)
    yield
    files.forget_proofs()


def make(*faults: str) -> tuple[StandIn, Storage]:
    s = StandIn(faults=faults)
    return s, Storage(region=REGION, bucket=s.bucket, key_id=KEY_ID, secret=SECRET,
                      http=s.client(), clock=s.clock)


# --- the signing standard's own worked examples ----------------------------
# "Authenticating Requests: Using Query Parameters" and "Signature Calculations
# for the Authorization Header", Amazon S3 API reference.

EXAMPLE = dict(key_id="AKIAIOSFODNN7EXAMPLE", secret="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
               region="us-east-1", host="examplebucket.s3.amazonaws.com")
EXAMPLE_NOW = 1369353600.0   # Fri, 24 May 2013 00:00:00 GMT


def test_the_signer_matches_the_published_link_example():
    url = files.presign(**EXAMPLE, method="GET", path="/test.txt", seconds=86400, now=EXAMPLE_NOW)
    assert url == (
        "https://examplebucket.s3.amazonaws.com/test.txt?X-Amz-Algorithm=AWS4-HMAC-SHA256"
        "&X-Amz-Credential=AKIAIOSFODNN7EXAMPLE%2F20130524%2Fus-east-1%2Fs3%2Faws4_request"
        "&X-Amz-Date=20130524T000000Z&X-Amz-Expires=86400&X-Amz-SignedHeaders=host"
        "&X-Amz-Signature=aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")


@pytest.mark.parametrize("method, path, params, headers, body, expected", [
    ("GET", "/test.txt", {}, {"Range": "bytes=0-9"}, b"",
     "f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41"),
    ("PUT", "/test$file.text", {}, {"Date": "Fri, 24 May 2013 00:00:00 GMT",
                                    "x-amz-storage-class": "REDUCED_REDUNDANCY"},
     b"Welcome to Amazon S3.",
     "98ad721746da40c64f1a55b78f14c238d841ea1380cd77a1b5971af0ece108bd"),
    ("GET", "/", {"lifecycle": ""}, {}, b"",
     "fea454ca298b7da1c68078a5d1bdbfbbe0d65c699e0f91ac7a200a0136783543"),
    ("GET", "/", {"max-keys": "2", "prefix": "J"}, {}, b"",
     "34b48302e7b5fa45bde8084f4b7868a86f0a534bc59db6670ed5711ef69dc6f7"),
])
def test_the_signer_matches_the_published_header_examples(method, path, params, headers, body,
                                                          expected):
    got = files.signed_headers(**EXAMPLE, method=method, path=path, params=params,
                               headers=headers, body=body, now=EXAMPLE_NOW)
    assert got["Authorization"].endswith(f"Signature={expected}")


# --- links ------------------------------------------------------------------

async def test_a_link_reads_one_file_until_it_expires():
    s, store = make()
    key = files.incoming_key()
    await store.write(key, b"%PDF body", PDF)
    link = await store.reading_link(key, name="Plan.pdf", content_type=PDF, seconds=300)
    http = s.client()
    r = await http.get(link.url)
    assert r.status_code == 200 and r.content == b"%PDF body"
    assert r.headers["content-disposition"].startswith('attachment; filename="Plan.pdf"')
    assert (await http.get(f"https://{s.host}/{key}")).status_code == 403
    assert (await http.put(link.url, content=b"x")).status_code == 403
    other = files.incoming_key()
    await store.write(other, b"other", PDF)
    assert (await http.get(link.url.replace(key, other))).status_code == 403
    s.clock.now += 301
    assert (await http.get(link.url)).status_code == 403


async def test_an_upload_link_fixes_the_size_the_type_and_private():
    s, store = make()
    http, key = s.client(), files.incoming_key()
    link = await store.upload_link(key, size=5, content_type=PDF, limit=MB, seconds=60)
    assert link.headers == {"content-type": PDF, "x-amz-acl": "private"}
    ok = dict(link.headers)
    for headers, body in ((ok, b"123456"), ({**ok, "content-type": "text/html"}, b"12345"),
                          ({**ok, "x-amz-acl": "public-read"}, b"12345"),
                          ({**ok, "x-amz-copy-source": f"/{s.bucket}/check/private"}, b"12345")):
        assert (await http.put(link.url, headers=headers, content=body)).status_code == 403
    assert key not in s.files
    assert (await http.put(link.url, headers=ok, content=b"12345")).status_code == 200
    assert s.files[key] == (b"12345", PDF, "private")
    assert (await http.get(link.url)).status_code == 403


async def test_links_refused_before_they_are_signed():
    _, store = make()
    key = files.incoming_key()
    good = dict(size=5, content_type=PDF, limit=10, seconds=60)
    for bad in (dict(size=11), dict(size=0), dict(content_type="text/html"), dict(seconds=0),
                dict(seconds=files.MAX_LINK_SECONDS + 1)):
        with pytest.raises(ValueError):
            await store.upload_link(key, **{**good, **bad})
    with pytest.raises(ValueError):   # only a video plays in the page
        await store.reading_link(key, name="a", content_type=PDF, seconds=60, play=True)
    with pytest.raises(ValueError):
        await store.reading_link("resources/plan.pdf", name="a", content_type=PDF, seconds=60)


async def test_nothing_shows_a_link_or_a_key():
    s, store = make()
    link = await store.reading_link(files.incoming_key(), name="a", content_type=PDF, seconds=60)
    assert "Signature" not in repr(link) and SECRET not in repr(store) and KEY_ID not in repr(store)
    s.faults.add("down")
    with pytest.raises(StorageError) as e:
        await store.stat(files.incoming_key())
    assert "https" not in str(e.value) and "incoming" not in str(e.value)
    assert e.value.__cause__ is None and e.value.__suppress_context__


# --- names --------------------------------------------------------------------

def test_a_key_is_made_from_record_numbers_only():
    one = uuid.uuid4()
    key = files.file_key(one, 7)
    assert re.fullmatch(rf"resources/{one.hex}/7/[0-9a-f]{{32}}", key)
    assert files.file_key(str(one), 7) != key
    for bad in ("Business plan.pdf", "../x", "", -1, True, None):
        with pytest.raises(ValueError):
            files.file_key(bad, 1)
    for bad in ("incoming/x", "../check/private", key + "/a", key + "\n", "check/private?acl", None):
        with pytest.raises(ValueError):
            files.check_key(bad)


@pytest.mark.parametrize("name, plain, full", [
    ("Plan.pdf", "Plan.pdf", "Plan.pdf"),
    ("Año 2026.pdf", "Ano 2026.pdf", "Año 2026.pdf"),
    ('a"; filename="evil.exe', "a-_ filename=-evil.exe", "a-; filename=-evil.exe"),
    ("a\r\nSet-Cookie: x=1.pdf", "a Set-Cookie- x=1.pdf", "a Set-Cookie- x=1.pdf"),
    ("../../etc/passwd", "-..-etc-passwd", "-..-etc-passwd"),
    ("\u202efdp.exe", "fdp.exe", "fdp.exe"),
    ("計画.pdf", "resource.pdf", "計画.pdf"),
    ("", "resource", "resource"),
    (" . ", "resource", "resource"),
    ("100%.pdf", "100_.pdf", "100%.pdf"),
])
def test_the_name_a_person_sees_is_escaped(name, plain, full):
    got = files.disposition(name)
    m = re.fullmatch(r"attachment; filename=\"([^\"\r\n]*)\"; filename\*=UTF-8''([A-Za-z0-9%._~-]*)", got)
    assert m, got
    assert (m[1], unquote(m[2])) == (plain, full)


def test_a_long_name_keeps_its_ending():
    got = unquote(files.disposition("x" * 500 + ".pdf", play=True).split("''")[1])
    assert got.endswith("x.pdf") and len(got) == 144
    assert files.disposition("a.mp4", play=True).startswith("inline; ")


# --- the bucket is private ------------------------------------------------------

@pytest.mark.parametrize("fault", ["public-list", "public-files"])
async def test_a_public_bucket_is_refused_for_everything(fault):
    s, store = make(fault)
    key = files.incoming_key()
    calls = [
        lambda: store.upload_link(key, size=1, content_type=PDF, limit=1, seconds=60),
        lambda: store.reading_link(key, name="a", content_type=PDF, seconds=60),
        lambda: store.write(key, b"x", PDF), lambda: store.read(key),
        lambda: store.move(key, files.incoming_key(), etag="x"),
    ]
    for call in calls:
        with pytest.raises(StoragePublic):
            await call()
    with pytest.raises(StoragePublic):
        [c async for c in store.stream(key)]
    assert key not in s.files


async def test_the_proof_is_kept_for_a_while_then_made_again(monkeypatch):
    s, store = make()
    await store.ensure_private()
    n = len(s.requests)
    await store.ensure_private()
    assert len(s.requests) == n
    s.faults.add("public-files")
    with pytest.raises(StoragePublic):
        await store.ensure_private(again=True)
    with pytest.raises(StoragePublic):   # a failure is never remembered as a proof
        await store.ensure_private()


async def test_a_store_that_cannot_be_asked_is_not_called_private():
    _, store = make("down")
    with pytest.raises(StorageError) as e:
        await store.ensure_private()
    assert not isinstance(e.value, StoragePublic)


# --- files ------------------------------------------------------------------------

async def test_a_file_is_read_in_parts_and_as_a_stream():
    _, store = make()
    key, body = files.incoming_key(), bytes(range(256)) * 100
    there = await store.write(key, body, VIDEO)
    assert (there.size, there.content_type) == (len(body), VIDEO)
    assert await store.read(key, 300, 10) == body[300:310]
    assert await store.read(key, 25000) == body[25000:]
    pieces = [p async for p in store.stream(key, 1000)]
    assert b"".join(pieces) == body and max(map(len, pieces)) <= 1000
    with pytest.raises(StorageNotFound):
        [p async for p in store.stream(files.incoming_key())]


async def test_a_move_keeps_the_checked_file_and_may_run_again():
    s, store = make()
    source, target = files.incoming_key(), files.file_key(1, 2)
    there = await store.write(source, b"body", PDF)
    moved = await store.move(source, target, etag=there.etag)
    assert moved.key == target and source not in s.files and s.files[target][0] == b"body"
    assert await store.move(source, target, etag=there.etag) == moved      # interrupted, run again
    s.files[source] = (b"body", PDF, "private")                             # stopped before the delete
    assert await store.move(source, target, etag=there.etag) == moved and source not in s.files
    with pytest.raises(StorageNotFound):
        await store.move(source, files.file_key(1, 3), etag=there.etag)


async def test_a_replaced_file_is_not_moved_and_nothing_is_overwritten():
    s, store = make()
    source, target = files.incoming_key(), files.file_key(1, 2)
    checked = await store.write(source, b"checked", PDF)
    await store.write(source, b"swapped", PDF)
    with pytest.raises(StorageChanged):
        await store.move(source, target, etag=checked.etag)
    assert target not in s.files and source in s.files
    await store.write(source, b"checked", PDF)
    await store.write(target, b"another", PDF)
    with pytest.raises(StorageChanged):
        await store.move(source, target, etag=checked.etag)
    assert s.files[target][0] == b"another" and source in s.files


async def test_a_file_swapped_during_the_copy_does_not_stay_at_the_new_place():
    s, store = make("loose-copy", "swap-during-copy")
    source, target = files.incoming_key(), files.file_key(1, 2)
    checked = await store.write(source, b"checked", PDF)
    with pytest.raises(StorageChanged):
        await store.move(source, target, etag=checked.etag)
    assert target not in s.files and source in s.files


async def test_a_copy_that_failed_inside_a_200_leaves_the_file_where_it_was():
    s, store = make("failed-copy")
    source = files.incoming_key()
    there = await store.write(source, b"body", PDF)
    with pytest.raises(StorageError):
        await store.move(source, files.file_key(1, 2), etag=there.etag)
    assert source in s.files


async def test_delete_and_a_busy_store():
    s, store = make()
    key = files.incoming_key()
    await store.write(key, b"x", PDF)
    s.faults.add("busy")
    assert await store.delete(key) is False and key not in s.files
    assert await store.delete(key) is False
    s.faults.add("versions")
    assert await store.delete(key) is True


async def test_a_wrong_key_is_refused_in_words():
    s, _ = make()
    store = Storage(region=REGION, bucket=s.bucket, key_id=KEY_ID, secret="wrong",
                    http=s.client(), clock=s.clock)
    with pytest.raises(StorageError, match="refused a HEAD request \\(403\\)"):
        await store.ensure_private()


# --- the settings -------------------------------------------------------------------

SECRETS = {"resources_storage_key_id", "resources_storage_secret", "resources_backup_key_id",
           "resources_backup_secret"}


def test_every_switch_is_off_and_there_is_no_store_by_default():
    s = Settings(_env_file=None)
    assert not any((s.central_resources, s.resources, s.resources_public_page,
                    s.resources_client_links))
    assert s.resources_assistant_default_budget == 0
    assert files.storage(s) is None
    keys = [k for k in Settings.model_fields if k.startswith("resources_storage_")]
    full = dict(zip(sorted(keys), ("a-test-bucket", "id", "nyc3", "secret")))
    assert files.storage(Settings(_env_file=None, **full)).host.startswith("a-test-bucket.nyc3.")
    for k in keys:
        assert files.storage(Settings(_env_file=None, **{**full, k: " "})) is None


def test_every_setting_is_on_the_page_and_the_keys_are_secret():
    from core.settings_registry import BY_KEY, is_editable, is_secret

    mine = {k for k in Settings.model_fields if k.startswith("resources")} | {"central_resources"}
    assert mine <= set(BY_KEY) and all(is_editable(k) for k in mine)
    assert {k for k in mine if is_secret(k)} == SECRETS


@pytest.mark.parametrize("key", sorted(SECRETS))
def test_a_key_is_refused_without_a_cipher(key):
    from core.settings_store import SettingsStore

    store = SettingsStore.__new__(SettingsStore)
    store._cipher = None
    with pytest.raises(Exception, match="(?i)encrypt"):
        store._encode(key, "a-key")


def test_link_times_and_limits_come_from_the_settings_and_are_held():
    s = SimpleNamespace(resources_file_link_minutes=5, resources_video_link_hours=4,
                        resources_upload_link_minutes=0, resources_file_max_mb=50,
                        resources_video_max_mb=9000)
    assert files.reading_seconds(s, PDF) == 300 and files.reading_seconds(s, VIDEO) == 14400
    assert files.upload_seconds(s) == 1
    s.resources_video_link_hours = 1000
    assert files.reading_seconds(s, VIDEO) == files.MAX_LINK_SECONDS
    assert files.upload_limit(s, PDF) == 50 * MB
    assert files.upload_limit(s, VIDEO) == files.MAX_UPLOAD_BYTES
