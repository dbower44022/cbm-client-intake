"""The course editor and approval on the central system
(prds/145-course-editor-plan.md, task 5): the form read from and written back
to the course's texts, the checks at save (D7), the conflict refusal (D3),
the minor publish, the warning on added or removed steps (CE4), the approval
path, the approver never being an author (D2), and retirement (D10)."""

from __future__ import annotations

import asyncio
import copy
import re
import shutil
from pathlib import Path

import pytest

from central import store as central_store
from central.courses import editor
from central.courses import service as courses
from central.courses import store as course_store_mod
from courses import catalog, render
from tests.central_fakes import MemoryCourseStore
from tests.test_central_signin import DOUG, MARK, World

ROOT = Path(__file__).resolve().parent.parent
TRAINING = ROOT / "training"
ANN = {"userId": "u-ann", "userName": "ann.approver", "name": "Ann Approver",
       "email": "ann.approver@example.org"}
API = "/central/api/courses"

# The Ambassador course's revision, as its file says it now, and the numbers a
# minor and a significant publish must write after it. Read and worked out
# here, never with the code under test (editor.next_revision).
_REVISION = re.search(r"^Last Updated:.* Revision (\d+)\.(\d+)\b",
                      (TRAINING / "ambassador-course" / "ambassador-demo.md").read_text(encoding="utf-8"), re.M)
CURRENT = f"{int(_REVISION[1])}.{int(_REVISION[2])}"
NEXT_MINOR = f"{int(_REVISION[1])}.{int(_REVISION[2]) + 1}"
NEXT_MAJOR = f"{int(_REVISION[1]) + 1}.0"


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


class Net:
    """A central system with courses on: Doug the administrator, Mark a
    Trainer (and Course approver), Ann a Course approver; the Ambassador
    course imported."""

    def __init__(self, monkeypatch, tmp_path: Path):
        monkeypatch.setenv("CENTRAL_COURSES", "true")
        self.w = World(monkeypatch)
        self.store = MemoryCourseStore()
        course_store_mod.use(self.store)
        root = tmp_path / "training"
        shutil.copytree(TRAINING / "ambassador-course", root / "ambassador-course")
        lines = run(courses.import_courses(self.store, root, apply=True, actor="console"))
        assert [line["result"] for line in lines] == ["imported"]
        w = self.w
        w.browser(DOUG)
        assert w.bootstrap_grant(DOUG).status_code == 200
        self.admin = w.browser(DOUG)
        for who, roles in ((MARK, ("trainer", "course_approver")), (ANN, ("course_approver",))):
            w.browser(who)
            for role in roles:
                r = self.admin.post(f"/central/api/people/{w.chapter_id}/{who['userId']}/grant",
                                    json={"role": role})
                assert r.status_code == 200, r.text
        self.mark = w.browser(MARK)
        self.ann = w.browser(ANN)

    def open(self, client=None, cid="ambassador-demo"):
        r = (client or self.mark).get(f"{API}/{cid}")
        assert r.status_code == 200, r.text
        return r.json()

    def save(self, model, version, client=None, cid="ambassador-demo"):
        return (client or self.mark).put(f"{API}/{cid}/draft", json={"basedOn": version, "model": model})


@pytest.fixture
def net(monkeypatch, tmp_path):
    return Net(monkeypatch, tmp_path)


def _first_step(model):
    sec = next(s for s in model["sections"] if s["kind"] == "steps")
    return sec, sec["steps"][0]


# --- the form and the texts ------------------------------------------------------------------


def test_every_repository_course_reads_back_the_same_through_the_form():
    """The form loses nothing the reader shows: every step, its five lines,
    copy boxes, pictures and checkpoints, the free sections and the keys."""
    for meta in sorted(TRAINING.glob("*/course.yaml")):
        course = catalog.load_course(meta.parent)
        md, text = course.markdown.read_text(), meta.read_text()
        model = editor.normalise(editor.to_model(text, md))
        yaml_text, md2 = editor.to_texts(model, text, course.markdown.name)
        assert yaml_text == text, course.id
        a, b = render.parse(md), render.parse(md2)
        assert render.items(a) == render.items(b), course.id
        assert render.body_html(a) == render.body_html(b), course.id
        assert render.change_log(md) == render.change_log(md2)
        assert render.revision_number(a) == render.revision_number(b)


def test_a_moved_step_keeps_its_key_and_a_new_one_gets_a_key_never_a_number():
    text = (TRAINING / "ambassador-course" / "course.yaml").read_text()
    md = (TRAINING / "ambassador-course" / "ambassador-demo.md").read_text()
    model = editor.to_model(text, md)
    sec = next(s for s in model["sections"] if s["kind"] == "steps")
    first, second = sec["steps"][0], sec["steps"][1]
    assert (first["key"], second["key"]) == ("1.1", "1.2")
    new = copy.deepcopy(first)
    new.update(key="", title="A new first step")
    sec["steps"] = [new, second, first] + sec["steps"][2:]
    model = editor.normalise(model)
    out = editor.to_markdown(model)
    keys = [i["key"] for i in render.items(render.parse(out)) if i["kind"] == "step"]
    assert keys[1:3] == ["1.2", "1.1"] and keys[0].startswith("s-")
    assert "### 1.1 A new first step {#" + keys[0] + "}" in out
    assert "### 1.2 Sign in as the member {#1.2}" not in out  # 1.2 is still 1.2: no marker
    assert "{#1.1}" in out  # the step that moved to 1.3 keeps its key
    # The checkpoint keeps its key too.
    cps = [i["key"] for i in render.items(render.parse(out)) if i["kind"] == "checkpoint"]
    assert cps[0] == "cp-1"


def test_a_key_used_twice_or_unreadable_is_replaced():
    text = (TRAINING / "ambassador-course" / "course.yaml").read_text()
    md = (TRAINING / "ambassador-course" / "ambassador-demo.md").read_text()
    model = editor.to_model(text, md)
    sec = next(s for s in model["sections"] if s["kind"] == "steps")
    sec["steps"][1]["key"] = sec["steps"][0]["key"]
    sec["steps"][2]["key"] = "Not A Key!"
    model = editor.normalise(model)
    keys = [s["key"] for s in next(x for x in model["sections"] if x["kind"] == "steps")["steps"][:3]]
    assert keys[0] == "1.1" and keys[1].startswith("s-") and keys[2].startswith("s-")
    assert len(set(keys)) == 3


# --- the checks at save (D7) -----------------------------------------------------------------


def test_the_checks_name_each_box_and_never_stop_a_save_but_stop_publish(net):
    page = net.open()
    model = page["model"]
    _, step = _first_step(model)
    step["where"] = ""
    step["copies"].append({"label": "Then this", "text": "one\n\ntwo"})
    step["picture"] = {"name": "x.png", "alt": ""}
    model["details"]["teams"].append("Sponsor Management Team")
    model["details"]["summary"] = ""
    model["intro"] += " Sign in with {{signin:Brand new role}} or {{ org }}."
    r = net.save(model, page["version"])
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["version"] == page["version"] + 1
    by = {(c["where"], c["blocks"]) for c in saved["checks"]}
    assert ("step.1.1.where", True) in by
    assert ("copy.1.1.1.text", True) in by
    assert ("picture.1.1", True) in by
    assert ("details.summary", True) in by
    assert any(c["where"] == "details.teams" and "Sponsor Management Team" in c["text"] for c in saved["checks"])
    assert any(c["where"] == "intro" and not c["blocks"] and "Brand new role" in c["text"]
               for c in saved["checks"])
    assert any(c["where"] == "intro" and c["blocks"] is False and "{{ org }}" in c["text"]
               for c in saved["checks"])
    r = net.mark.post(f"{API}/ambassador-demo/publish",
                      json={"version": saved["version"], "kind": "minor", "change": "A fix."})
    assert r.status_code == 400 and "not ready to publish" in r.json()["detail"]
    assert {c["where"] for c in r.json()["checks"]} >= {"step.1.1.where", "details.summary"}
    # Nothing was published.
    assert run(net.store.published())[0][1]["revision"] == CURRENT


# --- one draft at a time (D3) ----------------------------------------------------------------


def test_a_save_over_a_newer_version_is_refused_naming_who_saved_it(net):
    page = net.open()
    v = page["version"]
    model = page["model"]
    model["intro"] += " One."
    assert net.save(model, v).status_code == 200
    other = net.w.browser(MARK)
    model["intro"] += " Two."
    r = net.save(model, v, client=other)
    assert r.status_code == 409
    body = r.json()
    assert body["detail"].startswith("Mark Marketing (Business Mentors Association) saved this draft at ")
    assert "Nothing was overwritten" in body["detail"] and body["conflict"]["version"] == v + 1
    assert len(net.store.drafts) == 1


# --- publishing (CE4) ------------------------------------------------------------------------


def test_a_minor_revision_publishes_at_once_with_its_number_and_change_log_row(net):
    page = net.open()
    _, step = _first_step(page["model"])
    step["why"] = "This is the page a member bookmarks on a phone."
    saved = net.save(page["model"], page["version"]).json()
    before = run(courses.published_version(net.store))["version"]
    r = net.mark.post(f"{API}/ambassador-demo/publish",
                      json={"version": saved["version"], "kind": "minor", "change": "Step 1.1 reads better."})
    assert r.status_code == 200, r.text
    assert r.json()["result"] == "published" and r.json()["revision"] == NEXT_MINOR
    (_, rev), = run(net.store.published())
    assert rev["revision"] == NEXT_MINOR and rev["kind"] == "minor" and rev["approved_by"] == ""
    assert f"Revision {NEXT_MINOR}" in rev["markdown"].split("\n")[2]
    assert render.change_log(rev["markdown"])[NEXT_MINOR] == "Step 1.1 reads better."
    assert render.change_log(rev["markdown"])[CURRENT]  # the earlier rows are kept
    assert run(courses.published_version(net.store))["version"] != before
    assert net.open()["status"] == "published"
    # A chapter reads it as a course.
    doc = render.parse(rev["markdown"])
    assert render.revision_number(doc) == NEXT_MINOR
    history = run(net.w.people.list_history())
    assert any(h["category"] == "Courses" and h["action"] == "Publish minor revision" for h in history)


def test_a_minor_revision_that_adds_or_removes_steps_warns_first(net):
    page = net.open()
    sec, step = _first_step(page["model"])
    extra = copy.deepcopy(step)
    extra.update(key="", title="Read the page")
    sec["steps"].insert(1, extra)
    gone = sec["steps"].pop(3)
    saved = net.save(page["model"], page["version"]).json()
    body = {"version": saved["version"], "kind": "minor", "change": "A new step 1.2."}
    r = net.mark.post(f"{API}/ambassador-demo/publish", json=body)
    assert r.status_code == 409 and "adds or removes steps" in r.json()["detail"]
    assert r.json()["warning"]["added"] == ["1.2 Read the page"]
    assert r.json()["warning"]["removed"] == [f"1.{gone['key'].split('.')[1]} {gone['title']}"]
    assert run(net.store.published())[0][1]["revision"] == CURRENT
    r = net.mark.post(f"{API}/ambassador-demo/publish", json={**body, "confirmed": True})
    assert r.status_code == 200 and r.json()["revision"] == NEXT_MINOR
    # Renumbered steps kept their keys: the step that was 1.2 is 1.3 under {#1.2}.
    keys = editor.step_keys(run(net.store.published())[0][1]["markdown"])
    assert keys[:4][0] == "1.1" and keys[2] == "1.2"


# --- approval (CE4, D2) ----------------------------------------------------------------------


def test_a_significant_revision_waits_and_a_second_person_approves_it(net):
    page = net.open()
    page["model"]["intro"] += " Updated for the new screens."
    saved = net.save(page["model"], page["version"]).json()
    r = net.mark.post(f"{API}/ambassador-demo/publish",
                      json={"version": saved["version"], "kind": "significant", "change": "The new screens."})
    assert r.status_code == 200 and r.json()["result"] == "waiting" and r.json()["revision"] == NEXT_MAJOR
    assert run(net.store.published())[0][1]["revision"] == CURRENT
    page = net.open(net.ann)
    assert page["status"] == "waiting" and page["request"]["revision"] == NEXT_MAJOR
    assert page["request"]["significant"] and page["request"]["change"] == "The new screens."
    assert page["request"]["askedBy"].startswith("Mark Marketing") and not page["isAuthor"]
    # A waiting draft is not edited.
    r = net.save(page["model"], page["version"])
    assert r.status_code == 409 and "Withdraw the request first" in r.json()["detail"]
    # Mark holds the approver role too, but saved the draft: he cannot approve it.
    r = net.mark.post(f"{API}/ambassador-demo/approve", json={"version": page["version"]})
    assert r.status_code == 403 and "another Course approver" in r.json()["detail"]
    r = net.mark.post(f"{API}/ambassador-demo/return", json={"reason": "No."})
    assert r.status_code == 403
    # The approval screen: what changed, section by section.
    ch = net.ann.get(f"{API}/ambassador-demo/changes").json()
    assert ch["from"] == CURRENT and ch["to"] == NEXT_MAJOR
    assert ch["changes"]["sections"][0]["title"] == "Introduction"
    r = net.ann.post(f"{API}/ambassador-demo/approve", json={"version": page["version"]})
    assert r.status_code == 200 and r.json()["revision"] == NEXT_MAJOR
    (_, rev), = run(net.store.published())
    assert rev["revision"] == NEXT_MAJOR and rev["kind"] == "significant"
    assert rev["approved_by"].startswith("Ann Approver") and rev["created_by"].startswith("Mark Marketing")
    assert render.change_log(rev["markdown"])[NEXT_MAJOR] == "The new screens."
    assert net.open()["status"] == "published"


def test_an_approver_who_saved_the_draft_never_approves_it(net):
    # Ann is given the Trainer role too and saves one version of Mark's draft.
    r = net.admin.post(f"/central/api/people/{net.w.chapter_id}/u-ann/grant", json={"role": "trainer"})
    assert r.status_code == 200
    page = net.open()
    page["model"]["intro"] += " Mark's change."
    v = net.save(page["model"], page["version"]).json()["version"]
    page["model"]["intro"] += " Ann's change."
    v = net.save(page["model"], v, client=net.ann).json()["version"]
    r = net.mark.post(f"{API}/ambassador-demo/publish",
                      json={"version": v, "kind": "significant", "change": "Both."})
    assert r.json()["result"] == "waiting"
    v = net.open()["version"]
    for client in (net.mark, net.ann):
        r = client.post(f"{API}/ambassador-demo/approve", json={"version": v})
        assert r.status_code == 403, r.text
    # An administrator alone approves nothing.
    r = net.admin.post(f"{API}/ambassador-demo/approve", json={"version": v})
    assert r.status_code == 403
    assert courses.may_approve({"chapterId": "x", "userId": "y", "roles": ["course_approver"]},
                               {"chapterId": net.w.chapter_id, "userId": "u-mark"})


def test_return_and_withdraw_reopen_the_draft(net):
    page = net.open()
    page["model"]["intro"] += " Change."
    v = net.save(page["model"], page["version"]).json()["version"]
    net.mark.post(f"{API}/ambassador-demo/publish", json={"version": v, "kind": "significant", "change": "X."})
    r = net.ann.post(f"{API}/ambassador-demo/return", json={"reason": ""})
    assert r.status_code == 400 and "reason" in r.json()["detail"]
    r = net.ann.post(f"{API}/ambassador-demo/return", json={"reason": "Step 1.1 needs its picture."})
    assert r.status_code == 200
    page = net.open()
    assert page["status"] == "draft"
    assert any(e["action"] == "Return to the trainer" and "picture" in e["summary"] for e in page["events"])
    # Asked again, then withdrawn by the trainer, then published as minor:
    # the stale significant row is not left in the change log.
    net.mark.post(f"{API}/ambassador-demo/publish",
                  json={"version": page["version"], "kind": "significant", "change": "X."})
    assert net.mark.post(f"{API}/ambassador-demo/withdraw").status_code == 200
    page = net.open()
    assert page["status"] == "draft"
    r = net.mark.post(f"{API}/ambassador-demo/publish",
                      json={"version": page["version"], "kind": "minor", "change": "Only a word."})
    assert r.status_code == 200 and r.json()["revision"] == NEXT_MINOR
    md = run(net.store.published())[0][1]["markdown"]
    assert NEXT_MAJOR not in render.change_log(md) and f"Revision {NEXT_MINOR}" in md


def test_a_change_of_the_onboarding_choice_waits_for_approval_even_when_minor(net):
    page = net.open()
    page["model"]["details"]["onboarding"] = "mentor"
    v = net.save(page["model"], page["version"]).json()["version"]
    r = net.mark.post(f"{API}/ambassador-demo/publish", json={"version": v, "kind": "minor", "change": "Onboarding."})
    assert r.json()["result"] == "waiting" and r.json()["revision"] == NEXT_MINOR
    page = net.open(net.ann)
    assert not page["request"]["significant"]
    r = net.ann.post(f"{API}/ambassador-demo/approve", json={"version": page["version"]})
    assert r.status_code == 200
    rev = run(net.store.published())[0][1]
    assert rev["kind"] == "minor" and "onboarding: mentor" in rev["course_yaml"]


def test_a_new_course_starts_at_0_1_publishes_minor_alone_and_reaches_1_0_by_approval(net, tmp_path):
    r = net.mark.post(API, json={"id": "Bad Id", "title": "X"})
    assert r.status_code == 400
    r = net.mark.post(API, json={"id": "reminder-test", "title": "X"})
    assert r.status_code == 400 and "test course" in r.json()["detail"]
    r = net.mark.post(API, json={"id": "first-steps", "title": "First steps"})
    assert r.status_code == 200, r.text
    assert net.mark.post(API, json={"id": "first-steps", "title": "Again"}).status_code == 409
    page = net.open(cid="first-steps")
    assert page["status"] == "draft" and page["model"]["revision"] == "0.1" and page["version"] == 1
    m = page["model"]
    m["details"].update(summary="Take the first steps. For new members.", applications=["mentorsessions"],
                        teams=["Mentor Team"], minutes=20)
    _, step = _first_step(m)
    step.update(where="The home page.", action="Click **Client Management**.", see="The list of clients.",
                ifnot="Stop and tell the trainer.", why="It opens the application.")
    saved = net.save(m, page["version"], cid="first-steps").json()
    assert editor.blocking(saved["checks"]) == [], saved["checks"]
    r = net.mark.post(f"{API}/first-steps/publish",
                      json={"version": saved["version"], "kind": "minor", "change": "The first draft."})
    assert r.status_code == 200 and r.json()["revision"] == "0.1"
    page = net.open(cid="first-steps")
    page["model"]["intro"] = "Welcome."
    v = net.save(page["model"], page["version"], cid="first-steps").json()["version"]
    r = net.mark.post(f"{API}/first-steps/publish", json={"version": v, "kind": "significant", "change": "Ready."})
    assert r.json()["result"] == "waiting" and r.json()["revision"] == "1.0"
    r = net.ann.post(f"{API}/first-steps/approve", json={"version": net.open(cid="first-steps")["version"]})
    assert r.status_code == 200
    by_id = {c["id"]: rev for c, rev in run(net.store.published())}
    rev = by_id["first-steps"]
    assert rev["revision"] == "1.0"
    # The published course is one a chapter serves.
    folder = tmp_path / "first-steps"
    folder.mkdir()
    for name, data in courses.files_of(rev, {}).items():
        (folder / name).write_bytes(data)
    course = catalog.load_course(folder)
    assert course and course.id == "first-steps" and course.revision == "1.0"
    assert course.teams == ("Mentor Team",) and course.applications == ("mentorsessions",)


# --- retirement (D10) ------------------------------------------------------------------------


def test_a_retirement_is_asked_by_a_trainer_and_approved_by_another_approver(net):
    r = net.mark.post(f"{API}/ambassador-demo/retire", json={"reason": ""})
    assert r.status_code == 400
    r = net.mark.post(f"{API}/ambassador-demo/retire", json={"reason": "The program has ended."})
    assert r.status_code == 200
    page = net.open(net.ann)
    assert page["status"] == "retiring" and page["request"]["kind"] == "retire"
    assert page["request"]["reason"] == "The program has ended."
    assert net.open()["isRetireAsker"]
    r = net.mark.post(f"{API}/ambassador-demo/approve", json={})
    assert r.status_code == 403 and "You asked for this retirement" in r.json()["detail"]
    r = net.ann.post(f"{API}/ambassador-demo/approve", json={})
    assert r.status_code == 200 and r.json()["result"] == "retired"
    assert run(net.store.published()) == []
    course = run(net.store.get_course("ambassador-demo"))
    assert course["retired_at"] and course["retired_by"].startswith("Ann Approver")
    assert net.open()["status"] == "retired"
    page = net.open()
    r = net.save(page["model"], page["version"])
    assert r.status_code == 409 and "retired" in r.json()["detail"]


# --- who, and the switch ---------------------------------------------------------------------


def test_only_trainers_and_approvers_see_courses_and_only_trainers_edit(net):
    assert net.admin.get(API).status_code == 403
    assert "Trainer" in net.admin.get(API).json()["detail"]
    listed = net.ann.get(API).json()
    assert [c["id"] for c in listed["courses"]] == ["ambassador-demo"]
    assert listed["courses"][0]["statusWords"] == "Published" and not listed["mayEdit"]
    page = net.open(net.ann)
    r = net.save(page["model"], page["version"], client=net.ann)
    assert r.status_code == 403 and "Only a Trainer" in r.json()["detail"]
    assert net.mark.get("/central/api/session").json()["coursesOn"] is True


def test_the_courses_tab_answers_404_while_courses_are_off(net, monkeypatch):
    from core.config import get_settings

    monkeypatch.delenv("CENTRAL_COURSES")
    get_settings.cache_clear()
    assert net.mark.get(API).status_code == 404
    assert net.mark.get("/central/api/session").json()["coursesOn"] is False


def test_the_preview_is_the_reader_with_tokens_as_words_and_pictures_served_to_readers(net):
    page = net.open()
    _, step = _first_step(page["model"])
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
    import base64

    up = net.mark.post(f"{API}/ambassador-demo/pictures",
                       json={"name": "screen.png", "data": "data:image/png;base64," + base64.b64encode(png).decode()})
    assert up.status_code == 200, up.text
    pic = up.json()
    assert pic["name"].startswith("screen-") and pic["name"].endswith(".png")
    step["picture"] = {"name": pic["name"], "alt": "The Ambassador Activity page"}
    page["model"]["pictures"][pic["name"]] = pic["digest"]
    saved = net.save(page["model"], page["version"]).json()
    assert not [c for c in saved["checks"] if c["where"].startswith("picture")]
    html = net.mark.get(f"{API}/ambassador-demo/preview?version={saved['version']}").text
    assert "the Mentor sign-in" in html and "{{signin" not in html
    assert "the training system's address" in html
    assert f'/central/api/courses/pictures/{pic["digest"]}' in html
    assert net.ann.get(f"{API}/pictures/{pic['digest']}").content == png
    assert net.admin.get(f"{API}/pictures/{pic['digest']}").status_code == 403
    bad = net.mark.post(f"{API}/ambassador-demo/pictures", json={"name": "x.gif", "data": "R0lGODlh"})
    assert bad.status_code == 400 and "PNG" in bad.json()["detail"]
