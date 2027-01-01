"""Topic 177, task 2: the registration forms record the date of acceptance,
and every member's code of conduct is the mentor code of ethics (TS3, TS4)."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

import worker
from core import terms
from core.config import get_settings
from core.crm_upsert import find_create_or_fill
from core.espo import EspoError
from core.store import Claimed
from forms import SPECS_BY_SLUG
from forms.member.orchestrator import submit_member_application
from forms.volunteer.orchestrator import submit_application
from tests.test_campaign_attribution import Crm
from tests.test_member_form import _BASE as MEMBER
from tests.test_member_form import _sub as member_sub
from tests.test_volunteer import _application as volunteer_sub
from tests.test_volunteer_add_mentoring import MemberCrm, applied  # noqa: F401 — a fixture
from tests.test_volunteer_add_mentoring import _sub as mentoring_sub

ROOT = Path(__file__).resolve().parent.parent
FIELD = terms.FIELD
#: Three in the morning in UTC on the 5th: still the evening of the 4th at the chapter.
EVENING = datetime(2026, 12, 5, 3, 0, tzinfo=timezone.utc)

FORMS = [(submit_member_application, member_sub), (submit_application, volunteer_sub)]


class DatedCrm(Crm):
    """A CRM that has the date on the Contact, unless told otherwise."""

    definition: object = {"type": "date"}

    async def metadata(self, key):
        if key == "entityDefs.Contact.fields":
            if isinstance(self.definition, Exception):
                raise self.definition
            return {FIELD: self.definition} if self.definition else {}
        return await super().metadata(key)


@pytest.fixture(autouse=True)
def _settings(monkeypatch):
    monkeypatch.delenv("VOLUNTEER_PROFILE_HOLD", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.parametrize("submit, make", FORMS)
async def test_the_date_is_the_day_the_form_was_submitted_not_delivered(submit, make):
    sub = make()
    sub._received_at = EVENING
    crm = DatedCrm()
    await submit(sub, crm)
    assert crm.created("Contact")[0][FIELD] == "2026-12-04"


@pytest.mark.parametrize("submit, make", FORMS)
async def test_a_form_delivered_as_it_arrives_has_today(submit, make):
    crm = DatedCrm()
    await submit(make(), crm)
    assert crm.created("Contact")[0][FIELD] == terms.day_of(get_settings())


@pytest.mark.parametrize("submit, make", FORMS)
@pytest.mark.parametrize("definition", [
    None, {"type": "date", "readOnly": True}, {"type": "varchar"}, EspoError("metadata failed: HTTP 500")])
async def test_no_field_in_the_crm_means_no_write_and_no_failure(submit, make, definition):
    crm = DatedCrm()
    crm.definition = definition
    ids = await submit(make(), crm)
    contact, = crm.created("Contact")
    assert ids["contactId"] and FIELD not in contact and contact["cTermsOfUseAccepted"] is True


@pytest.mark.parametrize("submit, make", FORMS)
@pytest.mark.parametrize("stored, after", [
    (None, "2026-12-04"), ("2025-01-31", "2026-12-04"),
    ("2026-12-04", "2026-12-04"), ("2026-12-20", "2026-12-20")])
async def test_a_repeat_submitter_s_older_date_is_replaced_never_a_newer_one(submit, make, stored, after):
    sub = make()
    sub._received_at = EVENING
    crm = DatedCrm()
    crm.add("Contact", {"id": "c-1", "emailAddress": str(sub.email), "firstName": "Kept", FIELD: stored})
    await submit(sub, crm)
    assert crm.rows["Contact"]["c-1"][FIELD] == after
    assert crm.rows["Contact"]["c-1"]["firstName"] == "Kept"


async def test_adding_mentoring_to_a_profile_records_the_date(applied):  # noqa: F811
    class Dated(MemberCrm):
        async def metadata(self, key):
            return {FIELD: {"type": "date"}} if key == "entityDefs.Contact.fields" else None
    crm = Dated(contact={FIELD: "2026-01-01"})
    sub = mentoring_sub()
    sub._received_at = EVENING
    await submit_application(sub, crm)
    assert crm.contact[FIELD] == "2026-12-04"


async def test_a_date_the_payload_does_not_carry_is_never_read():
    seen = []

    class Client:
        async def find_one(self, entity, attr, value, select="id"):
            seen.append(select)
            return {"id": "c-1"}
    await find_create_or_fill(Client(), "Account", match_attr="name", match_value="x",
                              create_payload={"name": "x"}, fill_keys=[], later_wins=(FIELD,))
    assert seen == ["id"]


async def test_the_worker_hands_the_delivery_the_day_of_capture(monkeypatch):
    got = []

    async def orchestrator(submission, client):
        got.append(submission._received_at)
        raise worker.HoldForReview("stop here")

    class Store:
        async def mark_failed(self, *a, **k): ...

    async def touch(*a, **k): ...
    spec = SPECS_BY_SLUG["member"]
    monkeypatch.setitem(worker.SPECS_BY_SLUG, "member",
                        type(spec)(**{**spec.__dict__, "orchestrator": orchestrator}))
    monkeypatch.setattr(worker.receipts, "touch_safe", touch)
    await worker.process_one(Store(), get_settings(), Claimed(
        id="s-1", form_slug="member", submission_token="tok-12345", payload=dict(MEMBER),
        progress=None, attempt_count=3, received_at=EVENING))
    assert got == [EVENING]


def test_the_day_is_never_taken_from_the_post_nor_kept_in_the_payload():
    sub = member_sub(_received_at="2020-01-01T00:00:00Z", received_at="2020-01-01T00:00:00Z")
    assert sub._received_at is None
    sub._received_at = EVENING
    assert "received" not in sub.model_dump_json()


def test_the_store_reads_the_day_of_capture_with_the_claim():
    source = (ROOT / "core/store.py").read_text()
    claim = source.rsplit(".with_for_update(skip_locked=True)", 1)[1].split("async def mark_retry", 1)[0]
    assert "submission.c.received_at,\n" in claim and "received_at=r[7]" in claim


# --- the code of conduct each form opens (TS3) ------------------------------------------

@pytest.mark.parametrize("slug, code", [
    ("volunteer", "mentor"), ("member", "mentor"),
    ("client-intake", "client"), ("partner", "client"), ("sponsor", "client")])
def test_which_code_of_conduct_each_form_opens(tmp_path, slug, code):
    node = shutil.which("node")
    if not node:
        pytest.skip("no node runtime")
    script = (ROOT / "frontend/shared/legal-links.js").read_text()
    script = script.replace("{{policyClientConduct}}", "client").replace("{{policyMentorEthics}}", "mentor")
    harness = """
    var links = [];
    var text = { nodeType: 3, nodeValue: "I agree to the Code of Conduct, Terms of Use, and Privacy Policy.",
                 parentNode: { replaceChild: function () {} } };
    global.location = { pathname: "/%s/" };
    global.document = {
      getElementById: function () { return { closest: function () { return { childNodes: [text] }; } }; },
      createDocumentFragment: function () { return { appendChild: function () {} }; },
      createTextNode: function () { return {}; },
      createElement: function () { var a = {}; links.push(a); return a; } };
    """ % slug
    path = tmp_path / "links.js"
    path.write_text(harness + script + "\nconsole.log(JSON.stringify(links.map(function (a) { return [a.textContent, a.href]; })));")
    out = json.loads(subprocess.run([node, str(path)], capture_output=True, text=True, check=True).stdout)
    assert out[0] == ["Code of Conduct", code]
