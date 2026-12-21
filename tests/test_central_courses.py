"""Courses held on the central system (prds/145-course-editor-plan.md, task 3):
the store, the Trainer and Course approver roles, the chapter API's course
endpoints at 1.5 behind CENTRAL_COURSES, and the one-time import, whose
imported course read back gives the repository text."""

from __future__ import annotations

import asyncio
import io
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from central import access, contract, service
from central import store as central_store
from central.courses import service as courses
from central.courses import store as course_store_mod
from central.courses.store import Conflict
from courses import catalog
from tests.central_fakes import MemoryCourseStore
from tests.test_central_signin import BASE, DOUG, MARK, World

ROOT = Path(__file__).resolve().parent.parent
TRAINING = ROOT / "training"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _clear(monkeypatch):
    from core.config import get_settings

    get_settings.cache_clear()

    async def _no_refresh(store, settings):
        return False

    monkeypatch.setattr("core.settings_store.refresh_into_config", _no_refresh)
    yield
    get_settings.cache_clear()
    central_store.use(None)
    central_store.use_people(None)
    course_store_mod.use(None)
    from reporting import store as link_store_mod

    link_store_mod.use(None)


def _real_folders() -> list[str]:
    return sorted(p.parent.name for p in TRAINING.glob("*/course.yaml")
                  if catalog.load_course(p.parent) and catalog.load_course(p.parent).id
                  not in courses.TEST_COURSES)


# --- the import, and its round trip -------------------------------------------------------


def test_the_dry_run_writes_nothing_and_names_every_folder():
    store = MemoryCourseStore()
    lines = run(courses.import_courses(store, TRAINING, apply=False))
    assert store.courses == {} and store.revisions == {}
    by = {line["folder"]: line for line in lines}
    assert sorted(by) == sorted(p.parent.name for p in TRAINING.glob("*/course.yaml"))
    for folder in _real_folders():
        assert by[folder]["result"] == "would import", by[folder]
    for test in ("reminder-test", "onboarding-test"):
        assert by[test]["result"] == "left out" and "test course" in by[test]["reason"]


def test_the_import_copies_every_real_course_and_reads_back_as_the_repository_text(tmp_path):
    store = MemoryCourseStore()
    lines = run(courses.import_courses(store, TRAINING, apply=True, actor="The deployment's console"))
    imported = [line for line in lines if line["result"] == "imported"]
    assert len(imported) == len(_real_folders()) >= 9
    assert not set(store.courses) & set(courses.TEST_COURSES)
    pictures = {d: p["data"] for d, p in store.pictures.items()}
    for course, rev in run(store.published()):
        folder = TRAINING / course["folder"]
        files = courses.files_of(rev, pictures)
        assert files["course.yaml"] == (folder / "course.yaml").read_bytes()
        assert files[rev["markdown_name"]] == (folder / rev["markdown_name"]).read_bytes()
        assert rev["kind"] == "import" and course["published_by"] == "The deployment's console"
        # Written out, the reader every chapter uses reads the same course.
        out = tmp_path / course["folder"]
        for name, data in files.items():
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_bytes(data)
        a, b = catalog.load_course(folder), catalog.load_course(out)
        assert (a.id, a.title, a.revision, a.applications, a.teams, a.summary, a.doc) == \
               (b.id, b.title, b.revision, b.applications, b.teams, b.summary, b.doc)
    # A second run changes nothing.
    again = run(courses.import_courses(store, TRAINING, apply=True))
    assert not [line for line in again if line["result"] == "imported"]
    assert len(store.revisions) == len(imported)


def _course_with_picture(root: Path, cid="picture-course", picture=PNG, name="screen.png") -> Path:
    src = TRAINING / "ambassador-course"
    folder = root / cid
    shutil.copytree(src, folder)
    meta = (folder / "course.yaml").read_text().replace("id: ambassador-demo", f"id: {cid}")
    assert f"id: {cid}" in meta
    (folder / "course.yaml").write_text(meta)
    md_path = next(folder.glob("*.md"))
    md = md_path.read_text()
    first = md.index("- **You should see:**")
    end = md.index("\n", first)
    md = md[:end] + f"\n- **Picture:** ![The page, as it should look](pictures/{name})" + md[end:]
    md_path.write_text(md)
    (folder / "pictures").mkdir()
    (folder / "pictures" / name).write_bytes(picture)
    return folder


def test_a_course_with_a_picture_round_trips_with_its_picture(tmp_path):
    folder = _course_with_picture(tmp_path)
    store = MemoryCourseStore()
    lines = run(courses.import_courses(store, tmp_path, apply=True))
    assert [line["result"] for line in lines] == ["imported"] and lines[0]["pictures"] == 1
    (_, rev), = run(store.published())
    files = courses.files_of(rev, {d: p["data"] for d, p in store.pictures.items()})
    assert files["pictures/screen.png"] == PNG
    assert files[rev["markdown_name"]] == (folder / rev["markdown_name"]).read_bytes()


def test_a_course_with_a_bad_or_missing_picture_is_left_out_with_the_reason(tmp_path):
    _course_with_picture(tmp_path, picture=b"GIF89a....")
    missing = _course_with_picture(tmp_path, cid="missing-picture")
    (missing / "pictures" / "screen.png").unlink()
    lines = {line["folder"]: line for line in run(courses.import_courses(MemoryCourseStore(), tmp_path))}
    assert lines["picture-course"]["result"] == "left out"
    assert "not a PNG or a JPEG" in lines["picture-course"]["reason"]
    assert "is not in the folder" in lines["missing-picture"]["reason"]


def test_the_script_refuses_to_apply_while_courses_are_off_and_records_the_import(monkeypatch):
    import scripts.import_courses_to_central as script
    from core.config import get_settings
    from tests.central_fakes import MemoryPeopleStore

    store, people = MemoryCourseStore(), MemoryPeopleStore()
    out = io.StringIO()
    monkeypatch.setenv("CENTRAL_SERVICES", "true")
    get_settings.cache_clear()
    assert run(script.run(True, out=out, courses_store=store, people_store=people)) == 2
    assert "CENTRAL_COURSES" in out.getvalue() and store.courses == {}
    out = io.StringIO()
    assert run(script.run(False, out=out, courses_store=store, people_store=people)) == 0
    assert "Dry run: nothing was written" in out.getvalue() and store.courses == {}
    monkeypatch.setenv("CENTRAL_COURSES", "true")
    get_settings.cache_clear()
    out = io.StringIO()
    assert run(script.run(True, out=out, courses_store=store, people_store=people)) == 0
    n = len(_real_folders())
    assert f"{n} imported" in out.getvalue() and len(store.courses) == n
    assert people.history[-1]["action"] == "Import courses"
    assert people.history[-1]["actor_name"] == "The deployment's console"


class _StoredSettings:
    """A settings store holding System Settings overrides, or failing to read."""

    def __init__(self, rows=None, fail=False):
        self.rows, self.fail = rows or {}, fail

    async def load(self):
        if self.fail:
            raise OSError("the database refused the connection")
        return self.rows

    async def dispose(self):
        pass


def _stored(monkeypatch, store):
    from core import boot_overrides, settings_store

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://nobody@nowhere/none")
    monkeypatch.delenv("CENTRAL_SERVICES", raising=False)
    monkeypatch.delenv("CENTRAL_COURSES", raising=False)
    monkeypatch.setattr(settings_store, "make_settings_store", lambda settings: store)
    boot_overrides.reset()


def test_the_script_sees_the_courses_switched_on_at_system_settings(monkeypatch):
    """#145: the switches were on only as System Settings overrides at the
    Association, and the console's check read the environment alone."""
    import scripts.import_courses_to_central as script
    from core import boot_overrides
    from core.config import get_settings
    from core.settings_store import Override
    from tests.central_fakes import MemoryPeopleStore

    _stored(monkeypatch, _StoredSettings({
        "central_services": Override("central_services", "true"),
        "central_courses": Override("central_courses", "true")}))
    assert not get_settings().central_courses
    out = io.StringIO()
    try:
        assert script.load_stored_settings(out) == boot_overrides.BOOT_APPLIED
        assert "2 System Settings override(s)" in out.getvalue()
        store = MemoryCourseStore()
        assert run(script.run(True, out=out, courses_store=store,
                              people_store=MemoryPeopleStore())) == 0
        assert len(store.courses) == len(_real_folders())
    finally:
        boot_overrides.reset()


def test_an_unreadable_settings_database_falls_back_to_the_environment(monkeypatch):
    import scripts.import_courses_to_central as script
    from core import boot_overrides
    from core.config import get_settings
    from tests.central_fakes import MemoryPeopleStore

    _stored(monkeypatch, _StoredSettings(fail=True))
    monkeypatch.setenv("CENTRAL_SERVICES", "true")
    monkeypatch.setenv("CENTRAL_COURSES", "true")
    get_settings.cache_clear()
    out = io.StringIO()
    try:
        assert script.load_stored_settings(out) == boot_overrides.BOOT_FAILED
        assert "could not be read" in out.getvalue()
        assert "environment's values only" in out.getvalue()
        assert get_settings().central_courses  # the environment's value, not the code default
        store = MemoryCourseStore()
        assert run(script.run(True, out=out, courses_store=store,
                              people_store=MemoryPeopleStore())) == 0
    finally:
        boot_overrides.reset()


# --- the store ------------------------------------------------------------------------------


def test_a_draft_save_over_a_newer_one_is_refused_naming_who_saved_it():
    store = MemoryCourseStore()
    run(_store_body(store))


async def _store_body(store):
    """Shared with the Postgres test: what any course store must do."""
    await store.create_course("mentor-basics", "mentor-basics", created_by="Ada")
    text = {"course_yaml": "id: mentor-basics\n", "markdown_name": "m.md", "markdown": "# M\n",
            "pictures": {"a.png": "d1"}}
    one = await store.save_draft("mentor-basics", 0, text, {"chapterId": "c1", "userId": "u1",
                                                            "name": "Ann"})
    assert one["version"] == 1 and one["pictures"] == {"a.png": "d1"}
    two = await store.save_draft("mentor-basics", 1, {**text, "markdown": "# M2\n"},
                                 {"chapterId": "c2", "userId": "u2", "name": "Bob"})
    assert two["version"] == 2 and two["based_on"] == 1
    with pytest.raises(Conflict) as exc:
        await store.save_draft("mentor-basics", 1, text, {"chapterId": "c1", "userId": "u1", "name": "Ann"})
    assert exc.value.latest["saved_by_name"] == "Bob" and exc.value.latest["version"] == 2
    assert [d["version"] for d in await store.list_drafts("mentor-basics")] == [1, 2]
    course = await store.get_course("mentor-basics")
    assert course["draft_state"] == "open" and course["draft_version"] == 2
    # Nothing published yet: the set is empty.
    assert await store.published() == []
    rev = await store.add_revision({"course_id": "mentor-basics", "revision": "0.1", "kind": "minor",
                                   **text, "created_by": "Ann", "draft_version": 2})
    await store.publish("mentor-basics", rev["id"], by="Ann")
    (c, r), = await store.published()
    assert r["id"] == rev["id"] and r["pictures"] == {"a.png": "d1"} and c["published_by"] == "Ann"
    v1 = courses.set_version(await store.published())
    rev2 = await store.add_revision({"course_id": "mentor-basics", "revision": "0.2", "kind": "minor",
                                    **text})
    await store.publish("mentor-basics", rev2["id"], by="Ann")
    assert courses.set_version(await store.published()) != v1
    assert [x["revision"] for x in await store.list_revisions("mentor-basics")] == ["0.1", "0.2"]
    # A retired course leaves the set (D10); nothing is deleted.
    await store.update_course("mentor-basics", {"retired_at": rev2["created_at"], "retired_by": "Cy"})
    assert await store.published() == [] and await store.get_revision(rev2["id"])
    # A picture is kept once, by digest.
    await store.put_picture("d1", "image/png", PNG)
    await store.put_picture("d1", "image/png", PNG)
    pic = await store.get_picture("d1")
    assert bytes(pic["data"]) == PNG and pic["size"] == len(PNG)
    assert await store.count() == 1


def test_a_picture_is_a_png_or_jpeg_of_two_megabytes_at_most():
    assert courses.picture_type(PNG) == "image/png"
    assert courses.picture_type(b"\xff\xd8\xff\xe0" + b"\x00" * 10) == "image/jpeg"
    with pytest.raises(ValueError, match="not a PNG or a JPEG"):
        courses.picture_type(b"GIF89a")
    with pytest.raises(ValueError, match="at most 2 MB"):
        courses.picture_type(PNG + b"\x00" * courses.MAX_PICTURE_BYTES)


def test_a_new_id_is_checked_and_never_a_test_course():
    assert courses.check_new_id("mentor-basics") == "mentor-basics"
    for bad in ("Mentor Basics", "", "report", "onboarding-test", "reminder-test"):
        with pytest.raises(ValueError):
            courses.check_new_id(bad)


def test_the_tables_are_kept_by_the_sandbox_reset_and_the_setting_is_registered():
    from core.sandbox_reset import KEEP_TABLES
    from core.settings_registry import BY_KEY

    assert {"central_course", "central_course_revision", "central_course_draft",
            "central_course_picture"} <= KEEP_TABLES
    assert "central_courses" in BY_KEY
    from core.config import Settings

    assert Settings().central_courses is False


def test_the_migration_id_fits_and_follows_the_last():
    path = ROOT / "alembic" / "versions" / "0071_central_courses.py"
    text = path.read_text()
    assert 'revision = "0071_central_courses"' in text and len("0071_central_courses") <= 32
    assert 'down_revision = "0070_feedback_seen"' in text
    for table in ("central_course", "central_course_revision", "central_course_draft",
                  "central_course_picture"):
        assert f'"{table}"' in text


# --- the roles (D2) -------------------------------------------------------------------------


def test_the_course_roles_are_offered_and_in_force_only_while_courses_are_on(monkeypatch):
    w = World(monkeypatch)
    w.browser(DOUG)
    assert w.bootstrap_grant(DOUG).status_code == 200
    admin = w.browser(DOUG)
    w.browser(MARK)
    keys = [r["key"] for r in admin.get("/central/api/people").json()["roles"]]
    assert keys == ["administrator", "support", "committee"]
    r = admin.post(f"/central/api/people/{w.chapter_id}/u-mark/grant", json={"role": "trainer"})
    assert r.status_code == 409 and r.json()["detail"] == (
        "Choose a role: Administrator, Support team or Committee.")
    # On: offered, granted, in force, and logged.
    monkeypatch.setenv("CENTRAL_COURSES", "true")
    from core.config import get_settings

    get_settings.cache_clear()
    people = admin.get("/central/api/people").json()
    assert [r["label"] for r in people["roles"]][-2:] == ["Trainer", "Course approver"]
    for role in ("trainer", "course_approver"):
        r = admin.post(f"/central/api/people/{w.chapter_id}/u-mark/grant", json={"role": role})
        assert r.status_code == 200, r.text
    assert r.json()["person"]["roleWords"] == ["Trainer", "Course approver"]
    mark = w.browser(MARK)
    me = mark.get("/central/api/session").json()
    assert me["roles"] == ["trainer", "course_approver"] and not me["isAdministrator"]
    assert courses.is_trainer(me) and not courses.is_trainer({"roles": ["administrator"]})
    history = run(w.people.list_history())
    assert any(h["category"] == "People" and "Course approver" in h["summary"] for h in history)
    # Off again: neither offered nor in force, and still held for when it is on.
    monkeypatch.delenv("CENTRAL_COURSES")
    get_settings.cache_clear()
    assert mark.get("/central/api/session").json()["roleWords"] == ["Member"]
    w.browser(MARK)
    r = admin.post(f"/central/api/people/{w.chapter_id}/u-mark/grant", json={"role": "support"})
    assert r.status_code == 200 and r.json()["person"]["roles"] == ["support"]
    assert run(w.people.get(w.chapter_id, "u-mark"))["roles"] == ["support", "trainer", "course_approver"]


def test_an_approver_never_approves_their_own_draft_and_administrator_alone_does_not():
    ann = {"chapterId": "c1", "userId": "u1", "roles": ["course_approver"]}
    assert not courses.may_approve(ann, {"chapterId": "c1", "userId": "u1"})
    assert courses.may_approve(ann, {"chapterId": "c2", "userId": "u1"})
    assert not courses.may_approve({"chapterId": "c9", "userId": "u9", "roles": ["administrator"]},
                                   {"chapterId": "c1", "userId": "u1"})


def test_the_role_words_and_access_lists():
    assert access.offered(False) == ("administrator", "support", "committee")
    assert access.offered(True)[-2:] == ("trainer", "course_approver")
    assert access.role_words(["course_approver", "administrator"]) == ["Administrator", "Course approver"]


# --- the chapter API at 1.5 (D9, D12) -------------------------------------------------------


def test_the_api_is_at_1_5_and_the_course_endpoints_are_added_there():
    assert contract.parse(contract.API_VERSION) >= (1, 5)
    for name in ("courses_version", "courses", "course_picture"):
        assert contract.ENDPOINTS[name]["since"] == "1.5"
        assert contract.offers("1.5", name) and not contract.offers("1.4", name)
        assert contract.ENDPOINTS[name]["requires"] == ()


def _chapter_token(store) -> str:
    c = run(service.add_chapter(store, {"name": "Cleveland", "abbreviation": "CBM"}, "Ada"))
    _, code, _ = run(service.issue_code(store, c["id"], "Ada"))
    return run(service.enroll(store, {"code": code}, {}))["token"]


@pytest.fixture
def central(monkeypatch):
    from core.app import create_app
    from core.config import get_settings
    from forms import info_request
    from tests.central_fakes import MemoryChapterStore

    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("CENTRAL_SERVICES", "true")
    get_settings.cache_clear()
    chapters, store = MemoryChapterStore(), MemoryCourseStore()
    central_store.use(chapters)
    course_store_mod.use(store)
    token = _chapter_token(chapters)
    yield TestClient(create_app([info_request.SPEC]), base_url=BASE), store, token


def _post(client, name, token, digest="", **headers):
    path = contract.ENDPOINTS[name]["path"].replace("{digest}", digest)
    return client.post(path, json={}, headers={"Authorization": f"Bearer {token}", **headers})


def test_the_course_endpoints_answer_404_while_courses_are_off(central):
    client, _, token = central
    for name in ("courses_version", "courses", "course_picture"):
        r = _post(client, name, token, digest="0" * 64)
        assert r.status_code == 404 and "Courses are not switched on" in r.json()["detail"], name


def test_an_enrolled_chapter_fetches_the_published_set_and_its_pictures(central, monkeypatch, tmp_path):
    from core.config import get_settings

    client, store, token = central
    monkeypatch.setenv("CENTRAL_COURSES", "true")
    get_settings.cache_clear()
    assert _post(client, "courses", "not-a-token").status_code == 401
    empty = _post(client, "courses_version", token).json()
    assert empty["count"] == 0 and empty["apiVersion"] == contract.API_VERSION
    _course_with_picture(tmp_path)
    run(courses.import_courses(store, TRAINING, apply=True))
    run(courses.import_courses(store, tmp_path, apply=True))
    r = _post(client, "courses_version", token, **{contract.HEADER_API: "1.9"})
    for field in contract.ENDPOINTS["courses_version"]["answers"]:
        assert field in r.json(), field
    assert r.json()["count"] == len(_real_folders()) + 1 and r.json()["version"] != empty["version"]
    body = _post(client, "courses", token).json()
    assert body["version"] == r.json()["version"]
    ids = [c["id"] for c in body["courses"]]
    assert "ambassador-demo" in ids and "picture-course" in ids
    assert not set(ids) & set(courses.TEST_COURSES)
    pc = next(c for c in body["courses"] if c["id"] == "picture-course")
    (pic,) = pc["pictures"]
    assert pic["name"] == "screen.png" and pic["contentType"] == "image/png"
    got = _post(client, "course_picture", token, digest=pic["digest"]).json()["picture"]
    assert got["data"].startswith("data:image/png;base64,") and got["size"] == len(PNG)
    # A picture no live revision shows (a draft's) is never served.
    run(store.put_picture("f" * 64, "image/png", PNG))
    r = _post(client, "course_picture", token, digest="f" * 64)
    assert r.status_code == 404 and r.json()["detail"] == courses.NOT_FOUND
