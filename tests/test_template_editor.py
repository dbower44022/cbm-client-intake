"""The email template editor (prds/email-template-editor-plan.md, phase 1):
the named-template guard, the double-curly-bracket refusal, the server's
reads and writes as the signed-in member, the action log, the switch, the
doors and the page's conventions."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from comms import template_editor as te
from core.app import create_app
from core.config import Settings, get_settings
from core.espo import EspoError
from forms import info_request

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clear():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


FIELDS = {"name": {"type": "varchar"}, "subject": {"type": "varchar"}, "body": {"type": "wysiwyg"},
          "category": {"type": "link"}, "attachments": {"type": "attachmentMultiple"}}


class Crm:
    """The slice of EspoClient the editor calls, acting as one member."""

    def __init__(self, *, fields=FIELDS, deny=(), cats_forbidden=False):
        self.fields = fields
        self.deny = set(deny)              # e.g. {"delete", "update"}
        self.cats_forbidden = cats_forbidden
        self.records = {
            "t1": {"id": "t1", "name": "EventReminder", "subject": "Reminder: [[eventName]]",
                   "body": "<p>Hi</p>", "categoryId": "", "categoryName": "", "attachmentsIds": [],
                   "attachmentsNames": {}},
            "t2": {"id": "t2", "name": "Welcome", "subject": "Welcome", "body": "<p>Hello</p>",
                   "categoryId": "c1", "categoryName": "Client Services", "attachmentsIds": ["a1"],
                   "attachmentsNames": {"a1": "guide.pdf"}},
        }
        self.updates, self.lists, self.uploads = [], [], []
        self.n = 2

    async def metadata(self, key):
        assert key == "entityDefs.EmailTemplate.fields"
        return self.fields

    async def list(self, entity, *, where=None, select=None, max_size=50, offset=0,
                   order_by=None, order=None):
        assert max_size <= 200, "a list above 200 is a 403 in EspoCRM"
        self.lists.append((entity, where, max_size))
        if entity == "EmailTemplateCategory":
            if self.cats_forbidden:
                raise EspoError("list EmailTemplateCategory failed: HTTP 403 Forbidden")
            return {"total": 1, "list": [{"id": "c1", "name": "Client Services"}]}
        if entity == "Contact":
            return {"total": 1, "list": [{"id": "k1", "name": "Dana Whitcomb", "emailAddress": "dana@example.com"}]}
        rows = list(self.records.values())
        for c in where or []:
            if c["type"] == "equals":
                rows = [r for r in rows if r.get(c["attribute"]) == c["value"]]
            elif c["type"] == "contains":
                rows = [r for r in rows if c["value"].lower() in r[c["attribute"]].lower()]
            elif c["type"] == "in":
                rows = [r for r in rows if r[c["attribute"]] in c["value"]]
        rows.sort(key=lambda r: r["name"])
        return {"total": len(rows), "list": rows[offset:offset + max_size]}

    async def get(self, entity, rid, select=None):
        if entity == "Contact":
            return {"id": rid, "name": "Dana Whitcomb", "emailAddress": "dana@example.com"}
        if rid not in self.records:
            raise EspoError(f"get {entity}/{rid} failed: HTTP 404 Not Found")
        return dict(self.records[rid])

    async def create(self, entity, payload):
        if "create" in self.deny:
            raise EspoError(f"create {entity} failed: HTTP 403 Forbidden")
        self.n += 1
        rid = f"t{self.n}"
        self.records[rid] = {"id": rid, "categoryName": "Client Services" if payload.get("categoryId") else "",
                             "attachmentsIds": [], "attachmentsNames": {}, "categoryId": "", **payload}
        return {"id": rid}

    async def update(self, entity, rid, payload):
        if "update" in self.deny:
            raise EspoError(f"update {entity}/{rid} failed: HTTP 403 Forbidden")
        self.updates.append((rid, payload))
        rec = self.records[rid]
        rec.update(payload)
        if "attachmentsIds" in payload:
            rec["attachmentsNames"] = {a: rec.get("attachmentsNames", {}).get(a, "new.pdf")
                                       for a in payload["attachmentsIds"]}
        return rec

    async def delete(self, entity, rid):
        if "delete" in self.deny:
            raise EspoError(f"delete {entity}/{rid} failed: HTTP 403 Forbidden")
        del self.records[rid]

    async def upload_attachment(self, **kw):
        self.uploads.append(kw)
        return "a9"

    async def email_template_prepare(self, template_id, **kw):
        self.prepared = (template_id, kw)
        rec = self.records[template_id]
        return {"subject": rec["subject"], "body": rec["body"] + "<p>{Person.title}</p>",
                "isHtml": True, "attachmentsIds": [], "attachmentsNames": {}}


# --- the named templates -----------------------------------------------------


def test_every_name_the_code_uses_is_protected():
    """A template a feature finds by its exact name is in the ONE list
    (plan decision 3); a name added to the code without it fails here."""
    from events import confirm, notify
    from scripts.preflight_crm import REQUIRED_EMAIL_TEMPLATES

    named = te.named_templates(Settings())
    used = set(confirm.TEMPLATES.values()) | {f.template for f in notify.FOLLOW_UPS}
    used |= set(REQUIRED_EMAIL_TEMPLATES)
    for path in ROOT.glob("*/frontend/*.js"):
        used |= set(re.findall(r'template:\s*"([A-Za-z][A-Za-z0-9 ]*)"', path.read_text(encoding="utf-8")))
    used.add(Settings().ops_reply_template)
    assert used - set(named) == set()
    assert len([n for n in named if n.startswith("Event")]) == 9   # EventCancelled, 12-09-26


def test_the_reply_template_name_is_read_per_call():
    assert "Our reply" in te.named_templates(Settings(ops_reply_template="Our reply"))
    assert "InfoRequestReply" not in te.named_templates(Settings(ops_reply_template="Our reply"))


def test_double_curly_brackets_are_named_with_their_square_form():
    got = te.double_brace_problems("Hello {{ firstName }}", "<p>{{eventName}} and {{eventName}}</p>")
    assert len(got) == 2
    assert "{{firstName}}" in got[0] and "[[firstName]]" in got[0]
    assert "[[eventName]]" in got[1]
    assert te.double_brace_problems("{Person.firstName} [[eventName]]") == []


def test_pictures_are_refused_but_a_public_one_may_stay():
    assert te.image_problems('<p><img src="data:image/png;base64,AAA"></p>')
    assert te.image_problems('<img src="?entryPoint=attachment&amp;id=x">')
    assert te.image_problems('<img src="https://crm.example.org/?entryPoint=attachment&id=x">')
    assert te.image_problems('<img src="https://example.org/logo.png">') == []


def test_fonts_are_dropped_on_save_as_on_use():
    assert te.clean_body('<p style="font-family: Verdana; font-weight: bold">Hi<script>x()</script></p>') == \
        '<p style="font-weight: bold">Hi</p>'


# --- the service -------------------------------------------------------------


async def test_list_marks_the_named_templates_and_pages_at_200_or_less():
    crm = Crm()
    got = await te.list_page(crm, limit=500, settings=Settings())
    rows = {r["name"]: r for r in got["templates"]}
    assert rows["EventReminder"]["protected"] and "Event emails" in rows["EventReminder"]["protectedReason"]
    assert not rows["Welcome"]["protected"]
    assert crm.lists[-1][2] == 200


async def test_the_events_door_lists_its_eight_and_names_the_missing():
    crm = Crm()
    got = await te.list_page(crm, which="events", settings=Settings())
    assert [r["name"] for r in got["templates"]] == ["EventReminder"]
    assert "EventConfirmation" in got["missing"] and "EventReminder" not in got["missing"]


async def test_create_refuses_double_brackets_and_a_taken_name():
    crm = Crm()
    with pytest.raises(te.EditorError) as e:
        await te.create(crm, {"name": "New", "body": "<p>{{eventName}}</p>"})
    assert "[[eventName]]" in str(e.value)
    with pytest.raises(te.EditorError) as e:
        await te.create(crm, {"name": "Welcome"})
    assert "already exists" in str(e.value)
    made = await te.create(crm, {"name": "DB Practice", "subject": "Hi", "body": "<p>Hi</p>", "categoryId": "c1"})
    assert made["name"] == "DB Practice" and crm.records[made["id"]]["isHtml"] is True


async def test_a_named_template_cannot_be_renamed_or_deleted():
    crm = Crm()
    with pytest.raises(te.EditorError) as e:
        await te.update(crm, "t1", {"name": "Reminder"}, Settings())
    assert "cannot be renamed" in str(e.value) and "Event emails" in str(e.value)
    with pytest.raises(te.EditorError) as e:
        await te.delete(crm, "t1", Settings())
    assert "cannot be deleted" in str(e.value)
    assert "t1" in crm.records and not crm.updates
    # Its subject and body may still change.
    _, after, sent = await te.update(crm, "t1", {"subject": "Soon: [[eventName]]"}, Settings())
    assert sent == ["subject"] and after["subject"] == "Soon: [[eventName]]"


async def test_save_sends_only_what_changed():
    crm = Crm()
    _, _, sent = await te.update(crm, "t2", {"name": "Welcome", "subject": "Welcome", "body": "<p>Hello</p>"}, Settings())
    assert sent == [] and not crm.updates
    _, after, sent = await te.update(crm, "t2", {"categoryId": ""}, Settings())
    assert sent == ["categoryId"] and crm.updates[-1] == ("t2", {"categoryId": None})


async def test_categories_say_why_when_the_role_cannot_read_them():
    got = await te.categories(Crm(cats_forbidden=True))
    assert not got["available"] and "read access to EmailTemplateCategory" in got["reason"]
    got = await te.categories(Crm(fields={"name": {}}))
    assert not got["available"] and "no category field" in got["reason"]
    assert (await te.categories(Crm()))["categories"] == [{"id": "c1", "name": "Client Services"}]


async def test_attachments_add_and_remove():
    crm = Crm()
    got = await te.add_attachment(crm, "t2", filename="map.pdf", content_type="application/pdf", data_base64="QUJD")
    assert crm.uploads[0]["related_type"] == "EmailTemplate" and crm.uploads[0]["field"] == "attachments"
    assert [a["id"] for a in got["attachments"]] == ["a1", "a9"]
    got = await te.remove_attachment(crm, "t2", "a1")
    assert [a["id"] for a in got["attachments"]] == ["a9"]


async def test_preview_fills_through_the_crm_and_lists_what_stayed(monkeypatch):
    crm = Crm()

    async def no_profile(client, **kw):
        return None
    monkeypatch.setattr("comms.templates.related_manager_profile", no_profile)
    out = await te.preview(crm, "t1", contact_id="k1", user_id="u1")
    assert crm.prepared == ("t1", {"parent_type": "Contact", "parent_id": "k1", "email_address": "dana@example.com",
                                   "related_type": None, "related_id": None})
    assert out["leftoverTokens"] == ["{Person.title}"]
    assert out["appTokens"] == ["[[eventName]]"] and out["contactName"] == "Dana Whitcomb"


# --- the routes --------------------------------------------------------------


_STAFF = {"userId": "u9", "userName": "mark.marketing", "name": "Mark Marketing", "isAdmin": False,
          "teams": ["Marketing Admin Team"], "token": "t"}
_MENTOR = {**_STAFF, "userName": "joe", "teams": ["Mentor Team"]}


def _app(monkeypatch, user, crm, logged=None, **env):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    monkeypatch.setattr("comms.template_editor_router.current_user", lambda request, key=None: user)
    monkeypatch.setattr("comms.template_editor_router.client_for", lambda settings, u: crm)

    async def capture(**kw):
        if logged is not None:
            logged.append(kw)
        return True
    monkeypatch.setattr("core.action_log.log_action", capture)
    return create_app([info_request.SPEC])


def test_off_until_the_switch_and_staff_only(monkeypatch):
    crm = Crm()
    with TestClient(_app(monkeypatch, _STAFF, crm)) as c:
        assert c.get("/email-templates/api/templates").status_code == 404
        assert c.get("/email-templates/api/door").json()["on"] is False
    with TestClient(_app(monkeypatch, _MENTOR, crm, EMAIL_TEMPLATE_EDITOR="true")) as c:
        r = c.get("/email-templates/api/templates")
        assert r.status_code == 403 and "Event Administration" in r.json()["detail"]
        assert c.get("/email-templates/api/door").json()["on"] is False
    with TestClient(_app(monkeypatch, _STAFF, crm, EMAIL_TEMPLATE_EDITOR="true")) as c:
        assert c.get("/email-templates/api/door").json() == {"on": True, "url": "/shared/template-editor.html"}
        assert c.get("/email-templates/api/templates").status_code == 200


def test_create_save_delete_are_recorded_with_from_and_to(monkeypatch):
    crm, logged = Crm(), []
    with TestClient(_app(monkeypatch, _STAFF, crm, logged, EMAIL_TEMPLATE_EDITOR="true")) as c:
        r = c.post("/email-templates/api/templates", json={"name": "DB Practice", "subject": "Hi", "body": "<p>x</p>"})
        assert r.status_code == 200
        tid = r.json()["id"]
        r = c.put(f"/email-templates/api/templates/{tid}", json={"changes": {"subject": "Hello", "body": "<p>y</p>"}})
        assert r.status_code == 200 and r.json()["saved"] == ["body", "subject"]
        assert c.delete(f"/email-templates/api/templates/{tid}").status_code == 200
    acts = [x["action"] for x in logged]
    assert acts == ["Template created", "Template saved", "Template deleted"]
    saved = logged[1]
    assert saved["details"]["fields"] == {"subject": {"from": "Hi", "to": "Hello"}}
    assert saved["details"]["bodyChanged"] is True and saved["actor_name"] == "Mark Marketing"
    assert all(x["parent_type"] == "" for x in logged)


def test_refusals_are_in_words(monkeypatch):
    crm = Crm(deny={"delete"})
    with TestClient(_app(monkeypatch, _STAFF, crm, EMAIL_TEMPLATE_EDITOR="true")) as c:
        r = c.put("/email-templates/api/templates/t1", json={"changes": {"name": "Other"}})
        assert r.status_code == 400 and "cannot be renamed" in r.json()["detail"]
        r = c.put("/email-templates/api/templates/t2", json={"changes": {"body": "<p>{{eventName}}</p>"}})
        assert r.status_code == 400 and "[[eventName]]" in r.json()["detail"]
        r = c.delete("/email-templates/api/templates/t2")
        assert r.status_code == 403 and "deletes only the templates assigned to you" in r.json()["detail"]
        r = c.get("/email-templates/api/templates/nope")
        assert r.status_code == 404 and "no longer in the CRM" in r.json()["detail"]


def test_a_new_template_is_assigned_to_its_creator(monkeypatch):
    """Stop 1, 12-08-26: the Marketing Admin Role deletes at *own*, so a
    template made with no assigned user could not be deleted by its maker."""
    crm = Crm(fields={**FIELDS, "assignedUser": {"type": "link"}})
    with TestClient(_app(monkeypatch, _STAFF, crm, EMAIL_TEMPLATE_EDITOR="true")) as c:
        r = c.post("/email-templates/api/templates", json={"name": "DB Practice", "subject": "Hi", "body": "<p>x</p>"})
        assert r.status_code == 200
        assert crm.records[r.json()["id"]]["assignedUserId"] == "u9"
    bare = Crm()  # a CRM without the field: nothing is sent
    with TestClient(_app(monkeypatch, _STAFF, bare, EMAIL_TEMPLATE_EDITOR="true")) as c:
        r = c.post("/email-templates/api/templates", json={"name": "DB Practice", "subject": "Hi", "body": "<p>x</p>"})
        assert "assignedUserId" not in bare.records[r.json()["id"]]


# --- the doors ---------------------------------------------------------------


def test_doors_in_the_three_staff_applications_only():
    for page, which in (("events", "events"), ("campaigns", "all"), ("ops", "all")):
        html = (ROOT / page / "frontend/index.html").read_text(encoding="utf-8")
        assert f'data-template-door="{which}" hidden' in html, page
        assert "/shared/template-door.js" in html, page
    for page in ("sessions", "directory", "mentorprofile", "myemail"):
        for f in (ROOT / page / "frontend").glob("*.html"):
            assert "data-template-door" not in f.read_text(encoding="utf-8"), f


def test_manage_templates_only_in_the_staff_email_windows():
    """Decision 12: Submission Admin, Client and Mentor Administration pass
    manage_templates; the session tools and the directory never do."""
    for path in ("ops/router.py", "assignments/router.py", "mentoradmin/router.py"):
        assert "manage_templates=True" in (ROOT / path).read_text(encoding="utf-8"), path
    for path in ("sessions/router.py", "directory/router.py"):
        assert "manage_templates" not in (ROOT / path).read_text(encoding="utf-8"), path
    assert "manageUrl" in (ROOT / "campaigns/outreach_router.py").read_text(encoding="utf-8")
    for js in ("quickmail.js", "compose.js"):
        assert "manageUrl" in (ROOT / "frontend/shared" / js).read_text(encoding="utf-8")


def test_the_page_follows_the_conventions():
    html = (ROOT / "frontend/shared/template-editor.html").read_text(encoding="utf-8")
    scripts = re.findall(r'<script src="([^"]+)"', html)
    assert scripts[:2] == ["/shared/busy.js", "/shared/textsize.js"]
    assert '<meta name="cbm-org" content="{{org}}"' in html
    assert "/shared/grid.js" in scripts and "/shared/richtext.js" in scripts
    js = (ROOT / "frontend/shared/template-editor.js").read_text(encoding="utf-8")
    assert "confirm(" not in js and "alert(" not in js and ".disabled" not in js
    assert "uploadImage" not in js  # pictures refused, as in the email signature
    css = (ROOT / "frontend/shared/template-editor.css").read_text(encoding="utf-8")
    assert not re.search(r"\d(vh|vw)\b", css.replace("1vh", "").replace("1vw", ""))


def test_the_rows_follow_the_sort_the_heading_shows():
    """Seen 12-13-26 (#110): "Sorted by Last changed ▲" over rows in name
    order. The grid remembers the member's sort (UI-31) and the page asked
    the server for name order whatever the grid showed."""
    js = (ROOT / "frontend/shared/template-editor.js").read_text(encoding="utf-8")
    # The order asked of the server is read from the grid, at the start too.
    assert "useSort(grid.keys());" in js
    assert "onSort: function (keys) { useSort(keys); loadList(); }" in js
    # A server-sorted grid is told when the member's remembered sort arrives.
    assert "serverSort: true" in js
    grid = (ROOT / "frontend/shared/grid.js").read_text(encoding="utf-8")
    assert "applySort(v.sort, !(opts.serverSort && sortParam(v.sort) !== sortParam(state.keys)))" in grid


def test_a_success_shows_on_the_pressed_button_and_moves_nothing():
    """UI-18. Seen 12-13-26 (#110): the green "Template created." line came
    and went above the buttons, moving them under the pointer; "Deleted" was
    written to the count line, which the list's redraw rewrote at once."""
    html = (ROOT / "frontend/shared/template-editor.html").read_text(encoding="utf-8")
    js = (ROOT / "frontend/shared/template-editor.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend/shared/template-editor.css").read_text(encoding="utf-8")
    assert "savedNote" not in html + js and "te__saved" not in html + css
    assert 'saved(btn, wasNew ? "Created" : "Saved")' in js
    assert "CBMDialog.done(btn, text)" in js
    # The delete says so on its own button, in the pop-up, before it closes.
    assert 'savedThenClose(m, go, "Deleted")' in js
    assert '$("count").textContent = "Deleted' not in js
    # Not a success: a save with nothing changed is a message, so a pop-up.
    assert 'notice("Nothing to save", "Nothing has changed since the last save.")' in js


def test_the_templates_list_has_the_directories_full_height_layout():
    """Doug's ruling 129 (a), 12-17-26: "give the email templates the
    Directories' full-height layout". While the list shows, the page is the
    window's height and the rows scroll inside their own box, so the header,
    the toolbar and the headings stay in sight (UI-22); the heights are
    written with --cbm-vh (UI-2). A template's page keeps the page's scroll."""
    css = (ROOT / "frontend" / "shared" / "template-editor.css").read_text()
    for text in ("body:has(> .te > #listView:not([hidden])) { display: flex; flex-direction: column; height: calc(100 * var(--cbm-vh, 1vh)); margin: 0; }",
                 "body:has(> .te > #listView:not([hidden])) > .te { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column;",
                 ".te > #listView:not([hidden]) { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; }",
                 "#listView > .te__gridwrap { flex: 1 1 auto; min-height: 0; overflow: auto; }",
                 "#listView .te__grid thead th { position: sticky; top: 0;"):
        assert text in css, text
    page = (ROOT / "frontend" / "shared" / "template-editor.html").read_text()
    view = page[page.index('<section id="listView"'):page.index('<section id="editView"')]
    assert view.index('id="tplBar"') < view.index('class="te__gridwrap"') < view.index('id="grid"')
    assert '<main class="cbm-container te">' in page
