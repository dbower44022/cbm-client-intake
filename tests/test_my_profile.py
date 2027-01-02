"""My Profile (prds/my-profile-plan.md, rulings MP1 to MP7; Doug, 12-13-26).

One profile page for every signed-in member. What it shows and what a save
may write follow the member's own record: a mentor, a member typed Member,
or a sign-in with no member record at all.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import member_kinds
from core.app import create_app
from core.config import Settings, get_settings
from core.espo import EspoError
from forms import info_request
from mentorprofile import service
from tests import pictures

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "mentorprofile" / "frontend"
HEADER_JS = (ROOT / "frontend" / "shared" / "header.js").read_text()
HOME_JS = (ROOT / "portal" / "frontend" / "home.js").read_text()


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class Crm:
    """A member's own CRM calls. ``forbid`` names the entities whose writes
    (or, as ``read:Entity``, reads) the member's role refuses."""

    def __init__(self, *, mentor_type=None, profile=True, linked="c1", user_edit="own", forbid=()):
        self.profiles = ([{"id": "other", "assignedUserId": "someone-else"},
                          {"id": "m1", "assignedUserId": "u1"}] if profile else
                         [{"id": "other", "assignedUserId": "someone-else"}])
        self.records = {
            "CMentorProfile": {"m1": {
                "id": "m1", "name": "Pat Person", "mentorType": mentor_type, "contactRecordId": "c1",
                "profilePhotoId": None, "mentorTitle": "A headline", "publicProfile": True,
                "mentorProfessionalBio": "<p>Bio</p>", "maximumClientCapacity": 3,
                "mentorStartDate": "2022-01-01", "yearsOfExperience": 20,
                "description": "Gardening."}},
            "Contact": {
                "c1": {"id": "c1", "firstName": "Pat", "lastName": "Person", "emailAddress": "pat@example.com",
                       "phoneNumber": "+12165550100", "addressCity": "Lakewood", "cBirthday": "1960-05-04",
                       "cSpouseName": "Sam", "cLinkedInProfile": "linkedin.com/in/pat"},
                "c-victim": {"id": "c-victim", "firstName": "Vic", "lastName": "Tim"}},
            "User": {"u1": {"id": "u1", "firstName": "Pat", "lastName": "Person",
                            "phoneNumber": "+12165550100", "avatarId": None, "cLinkedContactId": linked}},
        }
        self.user_edit, self.forbid = user_edit, set(forbid)
        self.updates, self.uploads, self.reads = [], [], []

    async def list(self, entity, **kw):
        assert entity == "CMentorProfile"
        return {"list": self.profiles[kw.get("offset", 0):], "total": len(self.profiles)}

    async def get(self, entity, record_id, select=None):
        self.reads.append((entity, record_id))
        if f"read:{entity}" in self.forbid:
            raise EspoError(f"GET {entity}/{record_id} failed: HTTP 403 {{}}")
        return dict(self.records[entity][record_id])

    async def update(self, entity, record_id, payload):
        if entity in self.forbid:
            raise EspoError(f"PUT {entity}/{record_id} failed: HTTP 403 {{}}")
        self.updates.append((entity, record_id, dict(payload)))
        self.records[entity][record_id].update(payload)
        return {"id": record_id}

    async def metadata(self, key):
        return {"lastName": {"required": True}, "mentorTitle": {"required": True},
                "areaOfExpertise": {"options": ["Marketing"]}}

    async def action(self, method, path, payload=None):
        assert (method, path) == ("GET", "App/user")
        return {"user": dict(self.records["User"]["u1"]),
                "acl": {"table": {"User": {"read": "own", "edit": self.user_edit}}}}

    async def upload_attachment(self, **kw):
        self.uploads.append(kw)
        return "att1"

    async def download_attachment(self, attachment_id):
        return pictures.PNG, "image/png"


def _groups(fields):
    seen = []
    for f in fields:
        if f["type"] != "image" and f["group"] not in seen:
            seen.append(f["group"])
    return seen


# --- MP1: one page, named My Profile, at the same address --------------------------------------

def test_the_page_is_named_my_profile_and_keeps_its_address(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    with TestClient(create_app([info_request.SPEC])) as c:
        page = c.get("/mentorprofile/")
        assert page.status_code == 200
        assert "<h1>My Profile</h1>" in page.text and "— My Profile</title>" in page.text
        assert "My Mentor Profile" not in page.text
        script = c.get("/mentorprofile/app.js").text
    # No words a member reads still carry the old name (a comment may say what the page was).
    spoken = re.sub(r"/\*.*?\*/|//[^\n]*", "", script, flags=re.S)
    assert "My Mentor Profile" not in spoken
    # No page names the organisation in its text (UI-3), new words included.
    assert "Cleveland" not in spoken and "{{" not in page.text


def test_no_guide_or_course_still_calls_it_my_mentor_profile():
    """The name is retired wherever a member or an administrator reads it:
    the guides at the repository root, the courses and the deployment guide.
    Plans keep their history, and the two files a build session may not edit
    are left to the coordinator."""
    left_alone = {"CLAUDE.md", "CHANGELOG.md", "OPEN-ITEMS.md"}
    found = []
    files = [p for p in ROOT.glob("*.md") if p.name not in left_alone]
    files += [p for p in (ROOT / "training").rglob("*") if p.suffix in (".md", ".yaml") and p.name != "CLAUDE.md"]
    files += list((ROOT / "prds/chapter-network/deployment-guide").rglob("*.md"))
    files += list((ROOT / "prds/chapter-network/deployment-guide").rglob("*.yaml"))
    for path in files:
        # A document's own change log (a table row) says what the page was
        # called; a name split over two lines is still the name.
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if not ln.startswith("|")]
        if "My Mentor Profile" in " ".join(" ".join(lines).split()):
            found.append(str(path.relative_to(ROOT)))
    assert not found, found


# --- MP2: the sections and the whitelist follow the type -----------------------------------------

def test_a_mentor_gets_every_section_and_a_blank_type_counts_as_mentor():
    for mentor_type in (None, "", "Mentor"):
        assert service.kind_of({"mentorType": mentor_type}) == service.KIND_MENTOR
    assert service.kind_of({"mentorType": member_kinds.MEMBER_TYPE}) == service.KIND_MEMBER
    assert service.fields_for(service.KIND_MENTOR) == service.PROFILE_FIELDS
    assert _groups(service.fields_for(service.KIND_MENTOR)) == [
        "Public profile", "Contact information", "Personal details", "Mentoring preferences",
        "More about you", "Personal interests"]


def test_the_type_is_decided_by_member_kinds_and_no_second_rule():
    src = (ROOT / "mentorprofile" / "service.py").read_text()
    assert "member_kinds.is_member(profile)" in src
    # No comparison with the type's values written here.
    assert '"Member"' not in src and "== MEMBER_TYPE" not in src and "mentorType" not in src


def test_a_member_gets_the_sections_about_the_person_and_the_photo_only():
    fields = service.fields_for(service.KIND_MEMBER)
    assert _groups(fields) == ["Contact information", "Personal details", "Personal interests"]
    assert [f["name"] for f in fields if f["type"] == "image"] == ["profilePhoto"]
    names = {f["name"] for f in fields}
    assert {"cBirthday", "cSpouseName", "description", "firstName", "phoneNumber"} <= names
    for mentoring in ("publicProfile", "acceptingNewClients", "mentorTitle", "aboutMentor",
                      "maximumClientCapacity", "mentorProfessionalBio", "mentoringWhyInterested",
                      "areaOfExpertise", "fluentLanguages"):
        assert mentoring not in names


@pytest.mark.asyncio
async def test_a_member_is_sent_no_mentoring_value_and_no_mentoring_field():
    crm = Crm(mentor_type="Member")
    result = await service.get_own_profile(crm, "u1")
    assert (result["profileFound"], result["kind"]) == (True, "member")
    rec = result["record"]
    assert rec["description"] == "Gardening." and rec["cSpouseName"] == "Sam"
    for hidden in ("mentorTitle", "publicProfile", "mentorProfessionalBio", "maximumClientCapacity",
                   "mentorStartDate"):
        assert hidden not in rec
    spec = await service.own_fields(crm, "u1")
    assert _groups(spec) == ["Contact information", "Personal details", "Personal interests"]


@pytest.mark.asyncio
async def test_a_members_smuggled_mentoring_field_is_never_saved():
    crm = Crm(mentor_type="Member")
    await service.update_own_profile(crm, "u1", {
        "mentorTitle": "Smuggled", "publicProfile": True, "acceptingNewClients": True,
        "maximumClientCapacity": 9, "aboutMentor": "<p>x</p>", "cLinkedInProfile": "x",
        "mentorType": "Mentor", "description": "Sailing.", "cSpouseName": "Robin"})
    assert crm.updates == [("CMentorProfile", "m1", {"description": "Sailing."}),
                           ("Contact", "c1", {"cSpouseName": "Robin"})]
    # The same save by a mentor writes the mentoring fields (never the type).
    mentor = Crm(mentor_type="Mentor")
    await service.update_own_profile(mentor, "u1", {"mentorTitle": "New", "mentorType": "Member"})
    assert mentor.updates == [("CMentorProfile", "m1", {"mentorTitle": "New"})]


@pytest.mark.asyncio
async def test_nothing_a_member_cannot_see_is_required_of_them():
    crm = Crm(mentor_type="Member")
    member = await service.field_required(crm, await service.own_fields(crm, "u1"))
    assert "mentorTitle" not in member and "lastName" in member
    mentor_crm = Crm()
    mentor = await service.field_required(mentor_crm, await service.own_fields(mentor_crm, "u1"))
    assert "mentorTitle" in mentor
    # A member's page asks the CRM for no mentoring list either.
    assert await service.field_options(crm, service.fields_for(service.KIND_MEMBER)) == {}


@pytest.mark.asyncio
async def test_a_member_cannot_store_an_image_in_a_mentoring_field():
    crm = Crm(mentor_type="Member")
    with pytest.raises(service.MentorProfileError):
        await service.upload_inline_image(crm, "u1", filename="x", content_type="image/png",
                                          data_base64=pictures.b64(pictures.PNG), field="mentorProfessionalBio")
    assert crm.uploads == []


def test_only_a_mentor_gets_the_website_preview():
    js = (PAGE / "app.js").read_text()
    assert 'hasPreview = kind === "mentor";' in js
    assert 'hide($("previewCol")); hide($("splitter"));' in js
    refresh = js[js.index("function refreshPreview()"):]
    assert refresh.index("if (!hasPreview) return;") < refresh.index("currentFormValues()")
    # The kind comes from the server's answer, never from the page or its address.
    assert 'kind = result.kind || "mentor";' in js and "location.search" not in js


# --- MP3: Personal interests keeps its name and its place ----------------------------------------

def test_personal_interests_is_still_the_profiles_description():
    field = next(f for f in service.PROFILE_FIELDS if f["label"] == "Personal interests")
    assert (field["name"], field.get("entity")) == ("description", None)
    assert "description" in service.PROFILE_EDIT_NAMES


# --- MP5: a sign-in with no member record ---------------------------------------------------------

@pytest.mark.asyncio
async def test_a_sign_in_with_no_member_record_gets_its_contacts_sections():
    crm = Crm(profile=False)
    result = await service.get_own_profile(crm, "u1")
    assert (result["profileFound"], result["kind"], result["source"]) == (False, "signin", "contact")
    assert result["record"]["cBirthday"] == "1960-05-04" and result["record"]["firstName"] == "Pat"
    spec = await service.own_fields(crm, "u1")
    assert _groups(spec) == ["Contact information", "Personal details"]
    assert "description" not in {f["name"] for f in spec}          # no Personal interests box
    assert "yearsOfExperience" not in {f["name"] for f in spec}    # kept on a mentor profile
    assert not any("seen" in f for f in spec)                      # no directory page shows them
    # The Contact is the one the sign-in's own User record links, never a search by name.
    assert ("Contact", "c1") in crm.reads
    src = (ROOT / "mentorprofile" / "service.py").read_text()
    own = src[src.index("async def _own_signin"):src.index("async def own_fields")]
    assert "client.list(" not in own and "where" not in own


@pytest.mark.asyncio
async def test_a_sign_in_with_no_member_record_saves_to_its_own_contact_as_itself():
    crm = Crm(profile=False)
    result = await service.update_own_profile(crm, "u1", {
        "cSpouseName": "Robin", "phoneNumber": "(216) 555-0199", "description": "x",
        "mentorTitle": "x", "yearsOfExperience": 3, "id": "c-victim", "contactRecordId": "c-victim"})
    assert crm.updates == [("Contact", "c1", {"cSpouseName": "Robin", "phoneNumber": "+12165550199"})]
    assert result["record"]["cSpouseName"] == "Robin"


@pytest.mark.asyncio
async def test_no_contact_at_all_shows_the_sign_ins_own_name_and_phone():
    crm = Crm(profile=False, linked=None)
    result = await service.get_own_profile(crm, "u1")
    assert (result["kind"], result["source"]) == ("signin", "user")
    assert result["record"]["firstName"] == "Pat"
    spec = await service.own_fields(crm, "u1")
    assert [f["name"] for f in spec] == ["profilePhoto", "firstName", "lastName", "phoneNumber"]
    assert {f.get("entity") for f in spec if f["type"] != "image"} == {"User"}
    saved = await service.update_own_profile(crm, "u1", {"firstName": "Patricia", "cBirthday": "2000-01-01"},
                                             user={"isAdmin": False})
    assert crm.updates == [("User", "u1", {"firstName": "Patricia"})]
    # Old and new values for the action log, as from and to (ruling Q5.4).
    assert saved["userChanges"] == {"firstName": {"from": "Pat", "to": "Patricia"}}


@pytest.mark.asyncio
async def test_a_sign_in_the_crm_will_not_let_edit_itself_is_told_and_nothing_is_written():
    crm = Crm(profile=False, linked=None, user_edit="no")
    with pytest.raises(service.MentorProfileError) as e:
        await service.update_own_profile(crm, "u1", {"firstName": "X"}, user={"isAdmin": False})
    assert "administrator" in str(e.value) and crm.updates == []
    with pytest.raises(service.MentorProfileError):
        await service.set_own_photo(crm, "u1", filename="a.png", content_type="image/png",
                                    data_base64=pictures.b64(pictures.PNG), user={"isAdmin": False})
    assert crm.uploads == []


@pytest.mark.asyncio
async def test_the_photo_of_a_sign_in_with_no_member_record_is_its_own_picture():
    crm = Crm(profile=False)
    out = await service.set_own_photo(crm, "u1", filename="a.png", content_type="image/png",
                                      data_base64=pictures.b64(pictures.PNG), user={"isAdmin": False})
    assert out == {"profilePhotoId": "att1", "signin": True}
    assert crm.uploads[0]["related_type"] == "User" and crm.uploads[0]["field"] == "avatar"
    assert crm.updates == [("User", "u1", {"avatarId": "att1"})]
    assert await service.get_own_photo(crm, "u1") == (pictures.PNG, "image/png")
    assert await service.clear_own_photo(crm, "u1", user={"isAdmin": False}) is True
    # A member typed Member keeps the mentor profile's photo, as a mentor does.
    member = Crm(mentor_type="Member")
    out = await service.set_own_photo(member, "u1", filename="a.png", content_type="image/png",
                                      data_base64=pictures.b64(pictures.PNG))
    assert out == {"profilePhotoId": "att1"}
    assert member.updates == [("CMentorProfile", "m1", {"profilePhotoId": "att1"})]


def test_the_page_has_no_dead_end_for_a_sign_in_with_no_member_record():
    js = (PAGE / "app.js").read_text()
    assert "couldn't find a mentor profile" not in js and "have your profile connected" not in js
    assert "if (!result.profileFound)" not in js


@pytest.mark.asyncio
async def test_a_login_on_several_profiles_is_never_taken_for_a_sign_in_with_no_record(monkeypatch):
    async def several(client, user_id):
        return None, [{"id": "m1"}, {"id": "m2"}]

    monkeypatch.setattr(service, "resolve_manager_profile_detail", several)
    crm = Crm()
    assert await service.get_own_profile(crm, "u1") == {"profileFound": False, "ambiguous": True}
    with pytest.raises(service.MentorProfileError):
        await service.update_own_profile(crm, "u1", {"firstName": "X"})
    assert crm.updates == []


# --- no widening of anyone's access ---------------------------------------------------------------

@pytest.mark.asyncio
async def test_no_record_id_from_the_page_is_ever_used():
    for crm in (Crm(), Crm(mentor_type="Member"), Crm(profile=False), Crm(profile=False, linked=None)):
        await service.update_own_profile(
            crm, "u1", {"id": "c-victim", "contactRecordId": "c-victim", "cLinkedContactId": "c-victim",
                        "userId": "u2", "firstName": "Pat2"}, user={"isAdmin": False})
        assert crm.updates and all(rid in ("m1", "c1", "u1") for _e, rid, _p in crm.updates), crm.updates
        assert all("c-victim" not in json.dumps(p) for _e, _r, p in crm.updates)


@pytest.mark.asyncio
async def test_a_sign_in_with_no_member_record_is_never_stamped_or_escalated(monkeypatch):
    """Its only proof of "own Contact" is a link on its own User record, so
    the write runs as the member and the CRM decides: no stamp, no key."""
    called = []

    async def heal(*a, **kw):
        called.append(a)

    monkeypatch.setattr(service, "heal_own_contact_stamp", heal)
    crm = Crm(profile=False, forbid={"Contact"})
    with pytest.raises(EspoError):
        await service.update_own_profile(crm, "u1", {"cSpouseName": "Robin"})
    assert called == [] and crm.updates == []
    # A member typed Member has a mentor profile, so the existing heal of
    # their own Contact applies exactly as it does for a mentor.
    member = Crm(mentor_type="Member")
    await service.update_own_profile(member, "u1", {"cSpouseName": "Robin"}, settings=object())
    assert called and {a[1:] for a in called} == {("c1", "u1", "m1")}


@pytest.mark.asyncio
async def test_a_linked_contact_the_role_may_not_read_is_an_error_naming_the_grant():
    crm = Crm(profile=False, forbid={"read:Contact"})
    with pytest.raises(EspoError):
        await service.get_own_profile(crm, "u1")


def test_a_crm_refusal_names_the_missing_grant_for_any_member(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    staff = {"userId": "u1", "userName": "sam", "name": "Sam Staff", "isAdmin": False,
             "token": "t", "teams": ["Client Administration Team"], "roles": []}
    crm = Crm(profile=False, forbid={"Contact"})
    monkeypatch.setattr("mentorprofile.router.current_user", lambda request, key=None: staff)
    monkeypatch.setattr("mentorprofile.router.client_for", lambda settings, user: crm)
    with TestClient(create_app([info_request.SPEC])) as c:
        assert c.get("/mentorprofile/api/profile").json()["kind"] == "signin"
        fields = c.get("/mentorprofile/api/fields").json()["fields"]
        assert "cBirthday" in [f["name"] for f in fields]
        r = c.put("/mentorprofile/api/profile", json={"changes": {"cSpouseName": "Robin"}})
    assert r.status_code == 403 and "Could not save your profile" in r.json()["detail"]


def test_the_sign_ins_own_changes_are_recorded_with_old_and_new_values(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    get_settings.cache_clear()
    staff = {"userId": "u1", "userName": "sam", "name": "Sam Staff", "isAdmin": False,
             "token": "t", "teams": [], "roles": []}
    crm, logged = Crm(profile=False, linked=None), []

    async def _log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("mentorprofile.router.current_user", lambda request, key=None: staff)
    monkeypatch.setattr("mentorprofile.router.client_for", lambda settings, user: crm)
    monkeypatch.setattr("mentorprofile.router.action_log.log_action", _log)
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.put("/mentorprofile/api/profile", json={"changes": {"lastName": "Persons"}})
        assert r.status_code == 200 and "userChanges" not in r.json()
        png = {"filename": "a.png", "contentType": "image/png", "dataBase64": pictures.b64(pictures.PNG)}
        assert c.post("/mentorprofile/api/photo", json=png).json() == {"profilePhotoId": "att1"}
        assert c.delete("/mentorprofile/api/photo").status_code == 200
    assert [x["action"] for x in logged] == ["Own details changed", "Own picture changed",
                                             "Own picture removed"]
    assert logged[0]["details"]["fields"] == {"lastName": {"from": "Person", "to": "Persons"}}
    assert logged[0]["summary"] == "Sam Staff changed their own details in My Profile"


# --- MP6: which fields fellow members can see -----------------------------------------------------

def test_every_field_the_directorys_member_page_shows_says_so_beside_the_field():
    from directory import service as directory

    shown = set(directory._MENTOR_PROFILE_SELECT.split(",")) | set(directory._MENTOR_CONTACT_SELECT.split(","))
    # A name is plainly visible; the photo's field is named for its attachment there.
    shown = {("profilePhoto" if n == "profilePhotoId" else n) for n in shown} - {"firstName", "lastName"}
    marked = {f["name"] for f in service.PROFILE_FIELDS if f.get("seen")}
    editable_and_shown = shown & {f["name"] for f in service.PROFILE_FIELDS}
    assert editable_and_shown == marked, (editable_and_shown ^ marked)
    by = {f["name"]: f.get("seen") for f in service.PROFILE_FIELDS}
    assert by["cBirthday"] == "Fellow members can see the month and day, never the year."
    assert by["addressCity"] == "Fellow members can see your city, and nothing else of your address."
    assert by["cSpouseName"] == "Fellow members can see this."
    assert by["description"].startswith("Fellow members can see this.")
    for private in ("addressStreet", "addressState", "addressPostalCode", "mentoringWhyInterested",
                    "mentorPauseStartDate"):
        assert by[private] is None
    # A member typed Member keeps the lines on the fields they have.
    member = {f["name"]: f.get("seen") for f in service.fields_for(service.KIND_MEMBER)}
    assert member["cBirthday"] and member["description"] and member["profilePhoto"]


def test_the_line_sits_with_its_field_and_never_under_a_panel_title():
    js = (PAGE / "app.js").read_text()
    assert "function seenLine(wrap, f, input)" in js and "GROUP_HINTS" not in js
    assert 'input.setAttribute("aria-describedby", line.id)' in js
    build = js[js.index("function buildGroup(group)"):js.index("var consumed = {};")]
    assert "mp__hint" not in build                     # nothing between a title and its content (UI-7)
    css = (PAGE / "styles.css").read_text()
    assert re.search(r"\.mp__seen \{[^}]*font-size: 13px", css)   # UI-34's floor


# --- MP7: opened from the menu, above My Settings, and never in the row of applications --------

def test_the_shared_menu_puts_my_profile_above_my_settings():
    fill = HEADER_JS[HEADER_JS.index("function fillMenu"):HEADER_JS.index("// The application's own items")]
    order = [fill.index(s) for s in ('"cbm-hdr__who"', "opts.appItems", '"Help"', '"My Profile"',
                                     '"My Settings"', '"Sign Out"')]
    assert order == sorted(order)
    # Its own named tab from the home page, the same tab inside an application.
    item = fill[fill.index('"My Profile"'):fill.index('"My Settings"')]
    assert 'realOpen.call(window, me.links.myProfile, "cbm-mentorprofile")' in item
    assert "location.href = me.links.myProfile" in item


def test_the_older_menu_puts_my_profile_above_my_settings_too():
    old = HOME_JS[HOME_JS.index("// My Profile (prds/my-profile-plan.md, MP7)"):HOME_JS.index("// UI-30 (with UI_HEADER on)")]
    order = [old.index(s) for s in ("data.myProfile.title", '"My settings"', '"Sign out"')]
    assert order == sorted(order)
    assert "prof.href = data.myProfile.url; prof.target = data.myProfile.target;" in old


def test_every_signed_in_member_is_given_the_link(monkeypatch):
    from portal import router as portal

    assert portal.MY_PROFILE == {"title": "My Profile", "url": "/mentorprofile/",
                                 "target": "cbm-mentorprofile"}
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    get_settings.cache_clear()
    for teams in (["Mentor Team"], ["Marketing Admin Team"], []):
        user = {"userId": "u", "userName": "u", "name": "U", "isAdmin": False, "teams": teams,
                "roles": [], "token": "t"}

        async def auth(settings, username, password, *, gate=True, **kw):
            return user

        async def refresh(settings, session_user):
            return dict(session_user)

        monkeypatch.setattr("portal.router.authenticate", auth)
        monkeypatch.setattr("portal.router.refresh_membership", refresh)
        with TestClient(create_app([info_request.SPEC])) as c:
            data = c.post("/api/portal/login", json={"username": "x", "password": "y"}).json()
            me = c.get("/api/portal/me").json()
        # In the payload for the menu, and never among the applications.
        assert data["myProfile"] == portal.MY_PROFILE
        assert all(a["url"] != "/mentorprofile/" for a in data["apps"])
        assert me["links"]["myProfile"] == "/mentorprofile/"


def test_the_page_left_the_tables_of_applications():
    from portal.router import ROUTE_TEAM_SETTINGS, ROUTE_TITLES

    assert "mentorprofile" not in ROUTE_TITLES and "mentorprofile" not in ROUTE_TEAM_SETTINGS


def test_the_home_page_bar_never_lists_my_profile():
    # The bar and its drop-downs are drawn from the applications alone.
    assert "data.myProfile" not in HOME_JS[:HOME_JS.index("// The member's own things in one menu")]
    app_js = (ROOT / "portal" / "frontend" / "app.js").read_text()
    # Signing in on the way to the page still lands on it.
    assert "(!!data.myProfile && data.myProfile.url === path)" in app_js


def test_the_team_setting_is_retired():
    from core import settings_registry

    assert not hasattr(Settings(_env_file=None), "mentor_profile_allowed_teams")
    assert "mentor_profile_allowed_teams" not in {s.key for s in settings_registry.SETTINGS}
    fixture = (ROOT / "tests/fixtures/setup_payload_before_integrations.json").read_text()
    assert "mentor_profile_allowed_teams" not in fixture and "My Mentor Profile" not in fixture
    # A deployment that still sets the variable starts as before.
    assert Settings(_env_file=None, mentor_profile_allowed_teams="Mentor Team") is not None
    router = (ROOT / "mentorprofile" / "router.py").read_text()
    assert "is_member" not in router and "allowed_teams" not in router


def test_ui_30_names_the_new_order():
    text = (ROOT / "UI-STANDARDS.md").read_text()
    rule = text[text.index("### UI-30"):text.index("### UI-31")]
    assert "A line, then **My Profile**, **My Settings** and **Sign Out**." in rule
    assert "My Mentor Profile" not in rule


# --- MP4: My Settings links to My Profile and edits none of it ------------------------------------

def test_my_settings_links_to_my_profile_and_has_no_details_form():
    html = (ROOT / "mysettings" / "frontend" / "index.html").read_text()
    panel = html[html.index('id="hDetails"'):html.index('id="hNotify"')]
    assert '<a class="cbm-button cbm-button--secondary" id="openProfile" href="/mentorprofile/">Open My Profile</a>' in panel
    assert "target=" not in panel and "<input" not in panel and "<button" not in panel
    js = (ROOT / "mysettings" / "frontend" / "app.js").read_text()
    assert "/details" not in js and "drawDetails" not in js and "My Mentor Profile" not in js


# --- the local copy for review ---------------------------------------------------------------------

def test_the_preview_serves_the_sample_members_through_the_real_rules():
    spec = importlib.util.spec_from_file_location("my_profile_preview", ROOT / "scripts/dev/my_profile_preview.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.PORT == 8941
    want = {"mentor": ("mentor", 6), "member": ("member", 3), "marketing": ("signin", 2), "admin": ("signin", 1)}
    with TestClient(mod.build()) as c:
        for who, (kind, groups) in want.items():
            page = c.get(f"/mentorprofile/?as={who}")
            assert page.status_code == 200 and "cbm-ui-header" in page.text and "{{org}}" not in page.text
            assert c.get("/mentorprofile/api/profile").json()["kind"] == kind
            assert len(_groups(c.get("/mentorprofile/api/fields").json()["fields"])) == groups
        assert c.get("/mentorprofile/app.js").status_code == 200
        assert c.get("/mysettings/?as=mentor").status_code == 200
        assert c.get("/api/portal/me").json()["links"]["myProfile"] == "/mentorprofile/"
        session = c.get("/api/portal/session").json()
        assert session["myProfile"]["url"] == "/mentorprofile/"
        assert all(a["url"] != "/mentorprofile/" for a in session["apps"])


# --- #125: a member whose role has no CMentorProfile grant -----------------------------------------
# My Profile has no team gate (MP7). A member on, say, the Sponsor Management
# Team alone must still find, read and save their own profile: the CMentorProfile
# calls the role refuses are made again under the organization-wide key, and
# nothing else is (service.OwnProfileClient).

class NoProfileGrant(Crm):
    """A member's role that refuses every CMentorProfile call."""

    def __init__(self, **kw):
        super().__init__(forbid={"CMentorProfile", "read:CMentorProfile"}, **kw)
        self.downloads = []

    async def list(self, entity, **kw):
        raise EspoError(f"GET {entity} failed: HTTP 403 {{}}")

    async def metadata(self, key):
        return None if key.startswith("entityDefs.CMentorProfile") else await super().metadata(key)

    async def upload_attachment(self, **kw):
        if kw.get("related_type") == "CMentorProfile":
            raise EspoError("upload attachment failed: HTTP 403 {}")
        return await super().upload_attachment(**kw)

    async def download_attachment(self, attachment_id):
        raise EspoError(f"GET Attachment/file/{attachment_id} failed: HTTP 403 {{}}")


def _with_key(member, **kw):
    key = Crm(**kw)
    key.records = member.records  # one CRM, two identities
    key.profiles = member.profiles
    return service.OwnProfileClient(member, key=key), key


class NoKey:
    """Fails the test if anything asks the organization key."""

    def __getattr__(self, name):
        raise AssertionError(f"the key was used for {name}")


@pytest.mark.asyncio
async def test_a_member_whose_role_cannot_read_profiles_still_gets_and_saves_their_own():
    member = NoProfileGrant()
    client, key = _with_key(member)
    result = await service.get_own_profile(client, "u1")
    assert (result["profileFound"], result["kind"]) == (True, "mentor")
    assert result["record"]["description"] == "Gardening."
    assert result["record"]["cSpouseName"] == "Sam"  # the Contact is read as the member
    assert ("Contact", "c1") in member.reads
    spec = await service.own_fields(client, "u1")
    assert "description" in {f["name"] for f in spec}
    assert (await service.field_options(client, spec))  # options came under the key

    saved = await service.update_own_profile(client, "u1", {
        "description": "Chess.", "cSpouseName": "Robin",
        # smuggled: administrative fields and another record's id
        "mentorStatus": "Active", "cbmEmail": "x@example.com", "id": "other",
        "contactRecordId": "c-victim"})
    assert key.updates == [("CMentorProfile", "m1", {"description": "Chess."})]
    assert member.updates == [("Contact", "c1", {"cSpouseName": "Robin"})]  # Contact stays the member's
    assert saved["record"]["description"] == "Chess." and client.used_key

    out = await service.set_own_photo(client, "u1", filename="a.png", content_type="image/png",
                                      data_base64=pictures.b64(pictures.PNG))
    assert out == {"profilePhotoId": "att1"}
    assert key.uploads[0]["related_type"] == "CMentorProfile"
    assert key.updates[-1] == ("CMentorProfile", "m1", {"profilePhotoId": "att1"})
    assert await service.get_own_photo(client, "u1") == (pictures.PNG, "image/png")
    assert await service.clear_own_photo(client, "u1") is False
    assert key.updates[-1] == ("CMentorProfile", "m1", {"profilePhotoId": None})


@pytest.mark.asyncio
async def test_a_sign_in_with_no_record_and_no_profile_grant_gets_the_mp5_page():
    member = NoProfileGrant(profile=False)
    client, _key = _with_key(member, profile=False)
    result = await service.get_own_profile(client, "u1")
    assert (result["profileFound"], result["kind"], result["source"]) == (False, "signin", "contact")
    assert "ambiguous" not in result


@pytest.mark.asyncio
async def test_a_member_with_the_grant_is_never_escalated():
    crm = Crm()
    client = service.OwnProfileClient(crm, key=NoKey())
    await service.get_own_profile(client, "u1")
    await service.update_own_profile(client, "u1", {"description": "Chess."})
    await service.set_own_photo(client, "u1", filename="a.png", content_type="image/png",
                                data_base64=pictures.b64(pictures.PNG))
    assert await service.get_own_photo(client, "u1") == (pictures.PNG, "image/png")
    assert crm.updates[0] == ("CMentorProfile", "m1", {"description": "Chess."})
    assert not client.used_key


@pytest.mark.asyncio
async def test_only_a_refused_profile_call_goes_to_the_key():
    """A Contact or User refusal is the member's grant to make; a refusal with
    no key configured (dry run, no API key) is still the CRM's answer."""
    client = service.OwnProfileClient(Crm(forbid={"Contact"}), key=NoKey())
    with pytest.raises(EspoError):
        await service.update_own_profile(client, "u1", {"cSpouseName": "Robin"})
    with pytest.raises(EspoError):  # an attachment the page names is never read under the key
        await service.OwnProfileClient(NoProfileGrant(), key=NoKey()).download_attachment("a1")
    dry = Settings(espo_dry_run=True)
    with pytest.raises(EspoError):
        await service.get_own_profile(service.OwnProfileClient(NoProfileGrant(), dry), "u1")


def test_my_profile_opens_for_a_member_on_no_mentoring_team(monkeypatch):
    """Sally Sponsor on the Association (12-20-26): Sponsor Management Team
    only, and the page answered 403 "missing read access to CMentorProfile"."""
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    get_settings.cache_clear()
    sally = {"userId": "u1", "userName": "sally", "name": "Sally Sponsor", "isAdmin": False,
             "token": "t", "teams": ["Sponsor Management Team"], "roles": []}
    member = NoProfileGrant()
    key = Crm()
    key.records, key.profiles = member.records, member.profiles
    monkeypatch.setattr("mentorprofile.router.current_user", lambda request, key=None: sally)
    monkeypatch.setattr("mentorprofile.router.client_for", lambda settings, user: member)
    monkeypatch.setattr("assignments.stamps.system_client", lambda settings: key)
    monkeypatch.setattr(service, "heal_own_contact_stamp", _no_heal)
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.get("/mentorprofile/api/profile")
        assert r.status_code == 200 and r.json()["kind"] == "mentor"
        assert c.get("/mentorprofile/api/fields").status_code == 200
        r = c.put("/mentorprofile/api/profile", json={"changes": {"description": "Chess."}})
        assert r.status_code == 200 and r.json()["record"]["description"] == "Chess."
    assert key.updates == [("CMentorProfile", "m1", {"description": "Chess."})]


async def _no_heal(*a, **kw):
    return None


# --- Topic 149, task 4 (TP4): a member's own change of personal email keeps -------
# Google's recovery email in step, behind TEMP_PASSWORD_EMAIL. Best-effort: a
# failure warns and the save stands. Staff saves in Mentor Administration never
# write it (TP2).

class RecoveryDir:
    def __init__(self, *, recovery="pat@example.com", found=True, admin=False, error=None):
        from core.google_directory import DirectoryUser
        self.user = DirectoryUser(found=found, recovery_email=recovery, is_admin=admin)
        self.error, self.writes = error, []

    async def get_user(self, email):
        return self.user

    async def set_recovery_email(self, email, recovery):
        from core.google_directory import GoogleDirectoryError
        if self.error:
            raise GoogleDirectoryError(self.error)
        self.writes.append((email, recovery))


def _recovery_app(monkeypatch, crm, gdir, *, on=True, sandbox="", training=False):
    monkeypatch.setenv("SESSION_SECRET", "test-secret")
    monkeypatch.setenv("TEMP_PASSWORD_EMAIL", "true" if on else "false")
    monkeypatch.setenv("SANDBOX_ADDRESS_DOMAIN", sandbox)
    monkeypatch.setenv("TRAINING_MENTORS", "true" if training else "false")
    get_settings.cache_clear()
    pat = {"userId": "u1", "userName": "pat", "name": "Pat Person", "isAdmin": False,
           "token": "t", "teams": ["Mentor Team"], "roles": []}
    from core.google_directory import ResolvedGoogle

    async def resolved(settings):
        return ResolvedGoogle(gdir, True, True, "")

    logged = []

    async def _log(**kw):
        logged.append(kw)
        return True

    monkeypatch.setattr("mentorprofile.router.current_user", lambda request, key=None: pat)
    monkeypatch.setattr("mentorprofile.router.client_for", lambda settings, user: crm)
    monkeypatch.setattr("core.google_directory.resolve_google_stored", resolved)
    monkeypatch.setattr("mentorprofile.router.action_log.log_action", _log)
    monkeypatch.setattr(service, "heal_own_contact_stamp", _no_heal)
    return logged


def _with_cbm(crm, cbm="pat.person@cbmentors.org"):
    crm.records["CMentorProfile"]["m1"]["cbmEmail"] = cbm
    return crm


def _save_email(monkeypatch, crm, gdir, email="pat.new@example.com", **kw):
    logged = _recovery_app(monkeypatch, crm, gdir, **kw)
    with TestClient(create_app([info_request.SPEC])) as c:
        r = c.put("/mentorprofile/api/profile", json={"changes": {"emailAddress": email}})
    return r, logged


def test_a_changed_personal_email_writes_googles_recovery_email_once(monkeypatch):
    crm, g = _with_cbm(Crm()), RecoveryDir()
    r, logged = _save_email(monkeypatch, crm, g)
    assert r.status_code == 200
    assert g.writes == [("pat.person@cbmentors.org", "pat.new@example.com")]
    assert "recoveryEmailChange" not in r.json() and not r.json().get("warnings")
    assert [x["summary"] for x in logged] == [
        "Recovery email for pat.person@cbmentors.org updated in Google."]
    assert logged[0]["actor_name"] == "Pat Person" and logged[0]["parent_id"] == "m1"


def test_switch_off_writes_nothing_to_google(monkeypatch):
    crm, g = _with_cbm(Crm()), RecoveryDir()
    r, logged = _save_email(monkeypatch, crm, g, on=False)
    assert r.status_code == 200 and g.writes == [] and logged == []


def test_a_save_without_an_email_change_writes_nothing(monkeypatch):
    crm, g = _with_cbm(Crm()), RecoveryDir()
    logged = _recovery_app(monkeypatch, crm, g)
    with TestClient(create_app([info_request.SPEC])) as c:
        assert c.put("/mentorprofile/api/profile",
                     json={"changes": {"cSpouseName": "Robin"}}).status_code == 200
        assert c.put("/mentorprofile/api/profile",
                     json={"changes": {"emailAddress": "PAT@example.com"}}).status_code == 200
    assert g.writes == [] and logged == []


def test_skipped_silently_with_no_chapter_email_a_training_mentor_or_a_sandbox_address(monkeypatch):
    g = RecoveryDir()
    r, _ = _save_email(monkeypatch, Crm(), g)                          # no chapter email
    assert r.status_code == 200 and not r.json().get("warnings")
    r, _ = _save_email(monkeypatch, _with_cbm(Crm(), "pat.person@bma.test"), g,
                       sandbox="bma.test", training=True)               # a training mentor
    assert r.status_code == 200 and not r.json().get("warnings")
    r, _ = _save_email(monkeypatch, _with_cbm(Crm()), g, email="pat@bma.test",
                       sandbox="bma.test")                              # a sandbox address
    assert r.status_code == 200 and not r.json().get("warnings")
    assert g.writes == []


def test_a_google_failure_warns_and_the_save_stands(monkeypatch):
    crm, g = _with_cbm(Crm()), RecoveryDir(error="HTTP 503")
    r, logged = _save_email(monkeypatch, crm, g)
    assert r.status_code == 200
    assert crm.records["Contact"]["c1"]["emailAddress"] == "pat.new@example.com"
    assert r.json()["warnings"] == [service.RECOVERY_EMAIL_WARNING]
    assert service.RECOVERY_EMAIL_WARNING == (           # Doug's answer 149.4, 12-21-26
        "Your email is saved here, but Google still has your old address for password "
        "emails. Ask your chapter's administrator to update it in Google.")
    assert logged == []


def test_an_administrator_account_is_never_changed_from_my_profile(monkeypatch):
    crm, g = _with_cbm(Crm()), RecoveryDir(admin=True)
    r, _ = _save_email(monkeypatch, crm, g)
    assert r.status_code == 200 and g.writes == []
    assert r.json()["warnings"] == [service.RECOVERY_EMAIL_WARNING]


def test_the_sync_works_for_a_member_whose_role_cannot_read_profiles(monkeypatch):
    """#125: the chapter email is read under the organization key."""
    monkeypatch.setenv("ESPO_DRY_RUN", "false")
    monkeypatch.setenv("ESPO_API_KEY", "k")
    member = _with_cbm(NoProfileGrant())
    key = Crm()
    key.records, key.profiles = member.records, member.profiles
    monkeypatch.setattr("assignments.stamps.system_client", lambda settings: key)
    g = RecoveryDir()
    r, logged = _save_email(monkeypatch, member, g)
    assert r.status_code == 200
    assert g.writes == [("pat.person@cbmentors.org", "pat.new@example.com")]
    assert len(logged) == 1


def test_staff_saves_in_mentor_administration_never_write_googles_recovery_email():
    for path in (ROOT / "mentoradmin").glob("*.py"):
        assert "set_recovery_email" not in path.read_text(), path
