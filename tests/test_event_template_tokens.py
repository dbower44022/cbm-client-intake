"""The event emails' placeholders survive the CRM (found 12-07-26).

EspoCRM 10 renders ``{{…}}`` as its own template syntax and erases every name
it does not know, so ``{{eventName}}`` reached the application blank and the
Association's confirmations went out with no date, join link or cancel link.
The application's placeholders are written ``[[eventName]]`` now (Doug,
option A); the old spelling is still filled where the CRM leaves it.
"""

from __future__ import annotations

from events import confirm, email_templates
from events import readiness as hosting_readiness



def test_both_spellings_are_filled_and_unknown_names_stay():
    tokens = {"eventName": "Fish & Chips", "joinBlock": "<p>Join</p>"}
    out = confirm.apply_app_tokens("[[eventName]] {{eventName}} [[ joinBlock ]] [[nope]]",
                                   tokens, as_html=True)
    assert out == "Fish &amp; Chips Fish &amp; Chips <p>Join</p> [[nope]]"


def test_the_default_wording_uses_square_brackets_only():
    for spec in email_templates.TEMPLATES:
        for field in ("subject", "body"):
            assert "{{" not in spec[field], (spec["name"], field)
    assert "[[eventName]]" in email_templates.TEMPLATES[0]["subject"]


def test_convert_touches_only_the_applications_names():
    text = "Hi {{firstName}}, {{ eventName }} {{#if x}} {Contact.name} {{other}}"
    assert email_templates.convert_tokens(text) == (
        "Hi [[firstName]], [[eventName]] {{#if x}} {Contact.name} {{other}}")


class Crm:
    def __init__(self, rows):
        self.rows = {r["id"]: dict(r) for r in rows}
        self.updates = []

    async def list(self, entity, **kw):
        assert entity == "EmailTemplate"
        return {"total": len(self.rows),
                "list": [{"id": r["id"], "name": r["name"]} for r in self.rows.values()]}

    async def get(self, entity, record_id, **kw):
        return dict(self.rows[record_id])

    async def update(self, entity, record_id, data):
        self.updates.append((record_id, data))
        self.rows[record_id].update(data)
        return {}


def _all_eight(old: set[str]):
    rows = []
    for i, spec in enumerate(email_templates.TEMPLATES):
        subject, body = spec["subject"], spec["body"]
        if spec["name"] in old:
            subject = subject.replace("[[", "{{").replace("]]", "}}")
            body = body.replace("[[", "{{").replace("]]", "}}")
        rows.append({"id": f"t{i}", "name": spec["name"], "subject": subject, "body": body})
    rows.append({"id": "other", "name": "Somebody else's", "subject": "{{eventName}}", "body": ""})
    return rows


async def test_the_rewrite_changes_only_old_event_templates_and_a_dry_run_nothing():
    crm = Crm(_all_eight({"EventConfirmation", "EventWaitlisted"}))
    dry = await email_templates.rewrite_tokens(crm, apply=False)
    assert dry["rewritten"] == ["EventConfirmation", "EventWaitlisted"]
    assert crm.updates == []
    done = await email_templates.rewrite_tokens(crm)
    assert done["rewritten"] == ["EventConfirmation", "EventWaitlisted"]
    assert "{{" not in crm.rows["t0"]["subject"] + crm.rows["t0"]["body"]
    assert crm.rows["other"]["subject"] == "{{eventName}}", "not an event template"
    again = await email_templates.rewrite_tokens(crm)
    assert again["rewritten"] == []


async def test_the_card_flags_old_placeholders_and_offers_the_rewrite():
    row = await hosting_readiness.template_row(Crm(_all_eight({"EventConfirmation"})))
    assert row["ok"] is False
    assert "erases" in row["detail"]
    assert row["fix"]["action"] == hosting_readiness.FIX_TEMPLATE_TOKENS
    clean = await hosting_readiness.template_row(Crm(_all_eight(set())))
    assert clean["ok"] is True and clean["detail"] == "all 9 present"


async def test_the_fix_rewrites_through_the_administrator():
    crm = Crm(_all_eight({"EventReminder"}))

    async def factory():
        return crm

    out = await hosting_readiness.fix(hosting_readiness.FIX_TEMPLATE_TOKENS, object(),
                                      admin_factory=factory)
    assert out["ok"] is True and "EventReminder" in out["message"]
    assert await email_templates.old_style(crm) == []
