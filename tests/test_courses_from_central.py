"""Courses from the central system (prds/145-course-editor-plan.md D9, D12, CE6;
task 4): the chapter's check-in fetches the published set, skips an unchanged
version, keeps what it has when the central system cannot be reached, and
serves the repository copy with the switch off, without a connection, or
from a central system that offers no courses; a trainee's ticks survive the
switch."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx
import pytest

from central.courses import service as central_courses
from central.courses import store as central_course_store
from core.config import get_settings
from courses import catalog, service, sync
from courses import store as course_store_mod
from reporting import service as reporting
from reporting import store as link_store_mod
from tests.central_fakes import MemoryCourseStore
from tests.courses_fakes import MemoryCopyStore
from tests.test_central_courses import PNG, _course_with_picture
from tests.test_central_signin import World

ROOT = Path(__file__).resolve().parent.parent
TRAINING = ROOT / "training"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _clear(monkeypatch, tmp_path):
    get_settings.cache_clear()
    monkeypatch.setattr(sync, "COPY_DIR", tmp_path / "copies")

    async def _no_refresh(store, settings):
        return False

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    sync.reset()
    yield
    sync.reset()
    get_settings.cache_clear()
    from central import store as central_store

    central_store.use(None)
    central_store.use_people(None)
    central_course_store.use(None)
    course_store_mod.use_copies(None)
    link_store_mod.use(None)


class Chapter:
    """One central system holding the repository's courses and one more with
    a picture, and one enrolled chapter with the switch on."""

    def __init__(self, monkeypatch, tmp_path):
        monkeypatch.setenv("CENTRAL_COURSES", "true")
        self.world = World(monkeypatch)
        self.central = MemoryCourseStore()
        central_course_store.use(self.central)
        src = tmp_path / "extra"
        _course_with_picture(src)
        run(central_courses.import_courses(self.central, TRAINING, apply=True))
        run(central_courses.import_courses(self.central, src, apply=True))
        self.copies = MemoryCopyStore()
        course_store_mod.use_copies(self.copies)
        link_store_mod.use(self.world.link)
        self.asked: list[str] = []
        real = reporting.ask_central

        async def _counted(settings, store, endpoint, body, **kw):
            self.asked.append(endpoint)
            return await real(settings, store, endpoint, body, **kw)

        monkeypatch.setattr(reporting, "ask_central", _counted)

    def settings(self, **kw):
        return self.world.settings(courses_from_central=True, **kw)

    def check(self, transport=None, **kw):
        return run(reporting.run_once(self.settings(**kw), self.world.link, None, force=True,
                                      transport=transport or self.world.transport))

    def serve(self, **kw):
        return run(sync.reload(self.settings(**kw), self.world.link))


def _real_ids() -> set[str]:
    return {cid for cid in catalog.repository() if cid not in central_courses.TEST_COURSES}


# --- the fetch ------------------------------------------------------------------------------


def test_the_check_in_fetches_the_published_courses_and_their_pictures(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    assert ch.asked == ["courses_version", "courses", "course_picture"]
    state = ch.copies.state_row
    assert state["offered"] and state["result"] == "ok" and state["count"] == len(_real_ids()) + 1
    assert len(ch.copies.pics) == 1 and next(iter(ch.copies.pics.values()))["data"] == PNG
    served = ch.serve()
    # Every repository course, the new one, and the two test courses beside them.
    assert set(served) == set(catalog.repository()) | {"picture-course"}
    for cid in central_courses.TEST_COURSES:
        assert served[cid] is catalog.repository()[cid]
    # The same course, read by the same reader, wherever it came from.
    for cid in _real_ids():
        a, b = catalog.repository()[cid], served[cid]
        assert (a.title, a.revision, a.applications, a.teams, a.summary, a.doc) == \
               (b.title, b.revision, b.applications, b.teams, b.summary, b.doc), cid
        assert b.markdown != a.markdown and b.markdown.is_file()
    # The picture sits where the course page serves it from.
    pc = served["picture-course"]
    assert (pc.markdown.parent / "pictures" / "screen.png").read_bytes() == PNG


def test_the_catalog_serves_the_copy_only_while_the_switch_is_on(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    ch.serve()
    monkeypatch.setenv("COURSES_FROM_CENTRAL", "true")
    get_settings.cache_clear()
    assert "picture-course" in catalog.catalog()
    assert "picture-course" in service.courses(get_settings())
    monkeypatch.setenv("TRAINING_HIDDEN_COURSES", "picture-course")
    get_settings.cache_clear()
    assert "picture-course" not in service.courses(get_settings())
    monkeypatch.setenv("COURSES_FROM_CENTRAL", "false")
    get_settings.cache_clear()
    assert catalog.catalog() is catalog.repository()


def test_an_unchanged_version_fetches_nothing(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    ch.asked.clear()
    ch.check()
    assert ch.asked == ["courses_version"]
    # Not yet due: not even the version is asked.
    ch.asked.clear()
    run(reporting.run_once(ch.settings(), ch.world.link, None, transport=ch.world.transport))
    assert ch.asked == []


def test_a_new_publish_is_fetched_and_served(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    first = ch.serve()
    course = run(ch.central.get_course("picture-course"))
    rev = run(ch.central.get_revision(course["published_revision_id"]))
    md = rev["markdown"].replace("Revision " + rev["revision"], "Revision 9.1")
    new = run(ch.central.add_revision({**rev, "revision": "9.1", "markdown": md, "kind": "minor"}))
    run(ch.central.publish("picture-course", new["id"], by="Trainer"))
    ch.asked.clear()
    ch.check()
    assert ch.asked == ["courses_version", "courses"]      # the picture is held already
    second = ch.serve()
    assert first["picture-course"].revision != "9.1" and second["picture-course"].revision == "9.1"


def test_an_unreachable_central_system_keeps_the_courses_fetched_last(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    version = ch.copies.state_row["version"]

    def _down(request):
        raise httpx.ConnectError("down", request=request)

    ch.check(transport=httpx.MockTransport(_down))
    state = ch.copies.state_row
    assert state["result"] == "unreachable" and state["offered"] and state["version"] == version
    assert "fetched last are still shown" in state["message"]
    assert "picture-course" in ch.serve()


def test_a_picture_that_does_not_match_its_digest_keeps_the_set_fetched_last(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    real = reporting.ask_central

    async def _bad(settings, store, endpoint, body, **kw):
        answer = await real(settings, store, endpoint, body, **kw)
        if endpoint == "course_picture":
            answer["picture"]["data"] = "data:image/png;base64,iVBORw0KGgo="
        return answer

    monkeypatch.setattr(reporting, "ask_central", _bad)
    ch.check()
    state = ch.copies.state_row
    assert state["result"] == "error" and "does not match its digest" in state["message"]
    assert ch.copies.rows == [] and ch.copies.pics == {}
    assert ch.serve() is None


# --- the fallback ---------------------------------------------------------------------------


def test_courses_switched_off_at_the_central_system_serve_the_repository_copy(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    assert ch.serve() is not None
    monkeypatch.setenv("CENTRAL_COURSES", "false")
    get_settings.cache_clear()
    ch.check()
    state = ch.copies.state_row
    assert state["result"] == "off" and state["offered"] is False
    assert ch.serve() is None
    # Switched on again there: the copy held is served with nothing fetched.
    monkeypatch.setenv("CENTRAL_COURSES", "true")
    get_settings.cache_clear()
    ch.asked.clear()
    ch.check()
    assert ch.asked == ["courses_version"] and ch.serve() is not None


def test_a_central_system_older_than_1_5_serves_the_repository_copy(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    run(ch.world.link.save(central_api_version="1.4"))
    assert ch.serve() is None
    ch.asked.clear()
    run(sync.check_in(ch.settings(), ch.world.link, force=True, transport=ch.world.transport))
    assert ch.asked == [] and ch.copies.state_row["result"] == "older"


def test_no_connection_or_the_switch_off_serves_the_repository_copy(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    assert ch.serve() is not None
    assert ch.serve(central_reporting=False) is None
    assert ch.serve(central_services_url="https://elsewhere.example.org") is None
    assert run(sync.reload(ch.world.settings(), ch.world.link)) is None
    assert sync.served(ch.world.settings()) is None
    # The switch off: the check-in asks nothing about courses.
    ch.asked.clear()
    run(reporting.run_once(ch.world.settings(), ch.world.link, None, force=True,
                           transport=ch.world.transport))
    assert ch.asked == []


def test_an_empty_published_set_serves_the_repository_copy(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    central_course_store.use(MemoryCourseStore())
    ch.check()
    assert ch.copies.state_row["count"] == 0 and ch.serve() is None


def test_without_a_database_nothing_is_fetched(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    course_store_mod.use_copies(None)
    ch.check(database_url="")
    assert ch.asked == []


# --- a trainee's ticks ----------------------------------------------------------------------


def test_a_trainees_ticks_survive_the_switch(monkeypatch, tmp_path):
    ch = Chapter(monkeypatch, tmp_path)
    ch.check()
    served = ch.serve()
    for cid in _real_ids():
        repo, fetched = catalog.repository()[cid], served[cid]
        assert [i["key"] for i in repo.items] == [i["key"] for i in fetched.items], cid
        rows = [{"user_id": "u1", "course_id": cid, "revision": repo.revision,
                 "item_key": i["key"], "answer": "typed" if i["kind"] != "step" else None}
                for i in repo.items[: max(1, len(repo.items) // 2)]]
        assert service.live_progress(repo, rows) == service.live_progress(fetched, rows) == rows
        assert service.missing(repo, rows) == service.missing(fetched, rows)
        assert not service.stale_keys(fetched, rows)


# --- the store, the migration and the switch ------------------------------------------------


def test_the_tables_are_kept_the_migration_follows_task_3_and_the_switch_is_off_by_default():
    from core.config import Settings
    from core.sandbox_reset import KEEP_TABLES
    from core.settings_registry import BY_KEY

    assert {"course_copy", "course_copy_picture", "course_copy_state"} <= KEEP_TABLES
    assert "courses_from_central" in BY_KEY and Settings().courses_from_central is False
    text = (ROOT / "alembic" / "versions" / "0072_course_copies.py").read_text()
    assert 'revision = "0072_course_copies"' in text and len("0072_course_copies") <= 32
    assert 'down_revision = "0071_central_courses"' in text
    for table in ("course_copy", "course_copy_picture", "course_copy_state"):
        assert f'"{table}"' in text
