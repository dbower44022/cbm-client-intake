"""Cancel links signed with a key both processes hold (found 12-07-26).

The worker sends most event emails and had no SESSION_SECRET, so every link it
signed was empty and its emails carried no Cancel or Leave the waiting list
link (the Association's events check). Links are now signed with a key derived
from APP_ENCRYPTION_KEY; SESSION_SECRET still verifies the links the web
process signed before (Doug, option B).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.worker_switches import snapshot
from events import readiness, tokens


def settings(enc="", session="", base="https://apps.example.org/"):
    return SimpleNamespace(app_encryption_key=enc, session_secret=session, app_base_url=base)


def test_a_worker_with_only_the_encryption_key_signs_and_the_web_reads_it():
    worker = settings(enc="fernet-key-1")
    web = settings(enc="fernet-key-1", session="session")
    url = tokens.url_for(worker, "reg1")
    assert url and url.startswith("https://apps.example.org/api/events/registrations/reg1.")
    token = url.split("/registrations/")[1].split("/cancel")[0]
    assert tokens.read(token, web) == "reg1"


def test_links_signed_the_old_way_still_verify():
    old = tokens.make_cancel_token("reg1", "session")
    assert tokens.read(old, settings(enc="fernet-key-1", session="session")) == "reg1"


def test_a_rotation_keeps_links_signed_with_the_old_key():
    before = tokens.url_for(settings(enc="old-key"), "reg1")
    token = before.split("/registrations/")[1].split("/cancel")[0]
    after = settings(enc="new-key,old-key")
    assert tokens.read(token, after) == "reg1"
    assert tokens.url_for(after, "reg1") != before, "the newest key signs"


def test_the_signing_key_is_not_the_encryption_key_itself():
    s = tokens.signing_secrets(settings(enc="fernet-key-1"))
    assert s and "fernet-key-1" not in s


@pytest.mark.parametrize("token", ["nonsense", "reg1.forged", "reg1."])
def test_a_bad_link_fails_under_every_key(token):
    with pytest.raises(tokens.TokenError):
        tokens.read(token, settings(enc="a,b", session="c"))


def test_nothing_to_sign_with_means_no_link():
    assert tokens.url_for(settings(), "reg1") is None
    assert tokens.url_for(settings(enc="k", base=""), "reg1") is None
    with pytest.raises(tokens.TokenError):
        tokens.read("reg1.abc", settings())


def test_the_worker_reports_it_and_the_card_names_it():
    assert snapshot(settings(enc="k"))["cancel_links"] is True
    assert snapshot(settings())["cancel_links"] is False
    base = {"events_enabled": True, "events_confirmations": True, "gmail_sync": True,
            "ops_mailbox": True, "espo_dry_run": False}
    bad = readiness.worker_rows({"switches": {**base, "cancel_links": False}})
    line = next(r for r in bad if r["label"] == "Cancel links, for the worker")
    assert line["ok"] is False and "APP_ENCRYPTION_KEY" in line["detail"]
    good = readiness.worker_rows({"switches": {**base, "cancel_links": True}})
    assert next(r for r in good if r["label"] == "Cancel links, for the worker")["ok"] is True
    older = readiness.worker_rows({"switches": base})
    assert not any(r["label"] == "Cancel links, for the worker" for r in older)
