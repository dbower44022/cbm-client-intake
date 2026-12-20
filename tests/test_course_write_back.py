"""The write-back (prds/145-course-editor-plan.md CE6, D9; task 7):
``scripts/export_courses_from_central.py`` reads the published courses over
the chapter API (1.5) and writes them into ``training/``. The export of an
imported course gives the repository's text back byte for byte; the two
test courses are never touched."""

from __future__ import annotations

import io
import shutil

import pytest

import scripts.export_courses_from_central as script
from central.courses import service as courses
from courses import catalog
from tests.test_central_courses import (PNG, TRAINING, _clear, _course_with_picture,  # noqa: F401
                                        _real_folders, central, run)

URL = "http://testserver"


@pytest.fixture
def on(central, monkeypatch):  # noqa: F811
    from core.config import get_settings

    monkeypatch.setenv("CENTRAL_COURSES", "true")
    get_settings.cache_clear()
    return central


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file()}


def _export(client, token, root, write):
    out = io.StringIO()
    code = script.run(write, URL, token, root=root, client=client, out=out)
    return code, out.getvalue()


def _repo_copy(tmp_path):
    root = tmp_path / "training"
    shutil.copytree(TRAINING, root)
    return root


def test_the_export_of_the_imported_courses_gives_the_repository_back_byte_for_byte(on, tmp_path):
    client, store, token = on
    run(courses.import_courses(store, TRAINING, apply=True))
    root = _repo_copy(tmp_path)
    before = _tree(root)
    code, text = _export(client, token, root, write=False)
    assert code == 0, text
    for folder in _real_folders():
        assert f"{folder}: same" in text, text
    assert "Dry run" in text and "new" not in text.split("courses:")[-1]
    code, text = _export(client, token, root, write=True)
    assert code == 0 and _tree(root) == before, text
    # Into an empty training/: every course written, its files exactly the repository's.
    empty = tmp_path / "empty"
    empty.mkdir()
    code, text = _export(client, token, empty, write=True)
    assert code == 0, text
    for folder in _real_folders():
        assert _tree(empty / folder) == _tree(TRAINING / folder), folder
    assert not (empty / "reminder-test").exists() and not (empty / "onboarding-test").exists()


def test_the_dry_run_writes_nothing_and_names_new_and_changed(on, tmp_path):
    client, store, token = on
    run(courses.import_courses(store, TRAINING, apply=True))
    root = _repo_copy(tmp_path)
    shutil.rmtree(root / "chapter-news-course")
    md = root / "ambassador-course" / "ambassador-demo.md"
    md.write_bytes(md.read_bytes() + b"\nedited by hand\n")
    before = _tree(root)
    code, text = _export(client, token, root, write=False)
    assert code == 0 and _tree(root) == before
    assert "chapter-news-course: new" in text and "ambassador-course: changed" in text
    code, text = _export(client, token, root, write=True)
    assert code == 0
    assert _tree(root / "chapter-news-course") == _tree(TRAINING / "chapter-news-course")
    assert md.read_bytes() == (TRAINING / "ambassador-course" / "ambassador-demo.md").read_bytes()


def test_pictures_are_written_and_a_picture_no_longer_shown_is_removed(on, tmp_path):
    client, store, token = on
    src = tmp_path / "src"
    src.mkdir()
    folder = _course_with_picture(src)
    run(courses.import_courses(store, src, apply=True))
    root = tmp_path / "training"
    root.mkdir()
    code, text = _export(client, token, root, write=True)
    assert code == 0 and "picture-course: new" in text, text
    assert (root / "picture-course" / "pictures" / "screen.png").read_bytes() == PNG
    assert _tree(root / "picture-course") == _tree(folder)
    (root / "picture-course" / "pictures" / "old.png").write_bytes(PNG)
    code, text = _export(client, token, root, write=True)
    assert "picture-course: changed" in text and "removes pictures/old.png" in text, text
    assert _tree(root / "picture-course") == _tree(folder)


def test_the_two_test_courses_are_never_touched(on, tmp_path):
    client, store, token = on
    run(courses.import_courses(store, TRAINING, apply=True))
    # Even if the central system held one, by id or by folder, it is refused, never written.
    for test in courses.TEST_COURSES:
        course = catalog.load_course(TRAINING / test)
        run(store.create_course(test, test))
        rev = run(store.add_revision({
            "course_id": test, "revision": course.revision, "kind": "import",
            "course_yaml": "id: changed-at-central\n", "markdown_name": course.markdown.name,
            "markdown": "changed at central\n", "pictures": {}}))
        run(store.publish(test, rev["id"], by="test"))
    root = _repo_copy(tmp_path)
    before = {t: _tree(root / t) for t in courses.TEST_COURSES}
    code, text = _export(client, token, root, write=True)
    assert code == 1
    for test in courses.TEST_COURSES:
        assert f"{test}: refused (a test course" in text
        assert _tree(root / test) == before[test]
        assert f"{test}: not published" not in text


def test_a_course_folder_the_central_system_does_not_publish_is_named_and_left(on, tmp_path):
    client, store, token = on
    root = _repo_copy(tmp_path)
    before = _tree(root)
    code, text = _export(client, token, root, write=True)
    assert code == 0 and _tree(root) == before
    for folder in _real_folders():
        assert f"{folder}: not published" in text
    assert "reminder-test" not in text and "onboarding-test" not in text


def test_an_invalid_or_unsafe_course_is_refused_and_nothing_of_it_written(on, tmp_path):
    client, store, token = on
    for cid, folder, md in (("bad-yaml", "bad-yaml", "bad.md"), ("escape", "../escape", "x.md"),
                            ("sneaky", "sneaky", "../../x.md")):
        run(store.create_course(cid, folder))
        rev = run(store.add_revision({"course_id": cid, "revision": "1.0", "kind": "import",
                                      "course_yaml": "not: [a course", "markdown_name": md,
                                      "markdown": "# nothing\n", "pictures": {}}))
        run(store.publish(cid, rev["id"], by="test"))
    root = tmp_path / "training"
    root.mkdir()
    code, text = _export(client, token, root, write=True)
    assert code == 1 and text.count(": refused (") == 3, text
    assert list(root.iterdir()) == [] and not (tmp_path / "escape").exists()


def test_without_a_token_or_a_central_system_nothing_is_read_or_written(central, tmp_path):
    client, _, token = central
    code, text = _export(client, "", tmp_path, write=True)
    assert code == 2 and script.TOKEN_ENV in text
    # Courses switched off at the central system: the endpoint answers 404, in words.
    code, text = _export(client, token, tmp_path, write=True)
    assert code == 2 and "Courses are not switched on" in text and "Nothing was written" in text
    code, text = _export(client, "not-a-token", tmp_path, write=True)
    assert code == 2 and list(tmp_path.iterdir()) == []
