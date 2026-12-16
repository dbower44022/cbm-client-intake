"""``scripts/sandbox/census_read.py`` (topic 142, repair R5).

Proven against a fake: it issues GET requests only, refuses a chapter's
production CRM before any request, never writes its copy inside the
repository, prints counts and no record's content, and holds no credential.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "sandbox" / "census_read.py"
sys.path.insert(0, str(ROOT / "scripts" / "sandbox"))

ASSOCIATION = "https://crm.businessmentorsassociation.org"
SINCE = "2026-12-08 02:46:17"


def _load():
    spec = importlib.util.spec_from_file_location("census_read", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["census_read"] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


class _Response:
    def __init__(self, status, body=None, reason=""):
        self.status_code = status
        self._body = body
        self.content = b"x" if body is not None else b""
        self.headers = {"x-status-reason": reason} if reason else {}

    def json(self):
        return self._body


class FakeHttp:
    """Has ``get`` and nothing else: any other verb is an AttributeError."""

    def __init__(self):
        self.requests: list[tuple[str, dict]] = []
        contacts = [{"id": f"c{i}", "name": f"Private Person {i}", "createdAt": "2026-11-12 10:00:00",
                     "modifiedAt": "2026-11-12 10:00:00"} for i in range(250)]
        contacts[0]["modifiedAt"] = "2026-12-10 09:00:00"          # older, changed since
        contacts += [{"id": "new1", "name": "Secret Name", "createdAt": "2026-12-11 08:00:00",
                      "modifiedAt": "2026-12-11 08:00:00"}]
        self.rows = {"Contact": contacts, "CIntakeSubmission": []}

    def get(self, url, params=None):
        self.requests.append((url, dict(params or {})))
        entity = url.rsplit("/", 1)[1]
        if entity == "Metadata":
            return _Response(200, {"Contact": {"entity": True}, "CIntakeSubmission": {"entity": True},
                                   "ActionHistoryRecord": {"entity": True}, "Global": {"entity": False}})
        if entity == "Role":
            return _Response(403, None, "No read access")
        rows = self.rows.get(entity, [])
        offset, size = params.get("offset", 0), params["maxSize"]
        return _Response(200, {"total": len(rows), "list": rows[offset:offset + size]})


def _connect(module, monkeypatch, base):
    monkeypatch.setattr(module.targets, "api_connection", lambda path: (base, "NOT-A-REAL-KEY", 30))


@pytest.mark.parametrize("base", ["https://crm.clevelandbusinessmentors.org", "https://crm.bbmentors.org",
                                  "https://crm-test.example.org", ""])
def test_a_production_crm_is_refused_before_any_request(base, monkeypatch, tmp_path, capsys):
    module = _load()
    _connect(module, monkeypatch, base)
    http = FakeHttp()
    assert module.main(["--env-file", "x", "--out", str(tmp_path / "copy")], http=http) == 2
    assert http.requests == []
    assert not (tmp_path / "copy").exists()
    assert capsys.readouterr().out.startswith("REFUSING")


@pytest.mark.parametrize("inside", ["", "scripts/sandbox/data", "prds/142-association-baseline/census"])
def test_the_copy_is_never_written_inside_the_repository(inside, monkeypatch, capsys):
    module = _load()
    _connect(module, monkeypatch, ASSOCIATION)
    http = FakeHttp()
    assert module.main(["--env-file", "x", "--out", str(ROOT / inside)], http=http) == 2
    assert http.requests == []
    assert "inside this repository" in capsys.readouterr().out
    assert not (ROOT / "scripts" / "sandbox" / "data").exists()


def test_it_reads_with_get_only_counts_and_prints_no_record(monkeypatch, tmp_path, capsys):
    module = _load()
    _connect(module, monkeypatch, ASSOCIATION)
    http = FakeHttp()
    out = tmp_path / "copy"
    assert module.main(["--env-file", "x", "--out", str(out), "--since", SINCE], http=http) == 0

    assert http.requests, "it read"
    assert all(url.startswith(ASSOCIATION + "/api/v1/") for url, _ in http.requests)
    read = {url.rsplit("/", 1)[1] for url, _ in http.requests}
    assert "ActionHistoryRecord" not in read
    assert {"Contact", "CIntakeSubmission", "Role", "Email"} <= read

    summary = json.loads((out / "summary.json").read_text())
    assert summary["since"] == SINCE
    contact = summary["types"]["Contact"]
    assert (contact["total"], contact["read"]) == (251, 251), "paged past 200"
    assert (contact["madeSince"], contact["changedSince"]) == (1, 1)
    assert summary["types"]["CIntakeSubmission"]["total"] == 0
    assert summary["types"]["Role"]["error"] == "403 No read access"
    assert len(json.loads((out / "Contact.json").read_text())) == 251

    printed = capsys.readouterr().out
    assert re.search(r"^Contact\s+251\s+1\s+1\s*$", printed, re.M)
    assert re.search(r"^CIntakeSubmission\s+0\s+0\s+0\s*$", printed, re.M)
    assert "Secret Name" not in printed and "Private Person" not in printed
    assert "NOT-A-REAL-KEY" not in printed


def test_a_since_that_is_not_a_time_is_refused(monkeypatch, tmp_path, capsys):
    module = _load()
    _connect(module, monkeypatch, ASSOCIATION)
    http = FakeHttp()
    assert module.main(["--env-file", "x", "--out", str(tmp_path / "c"), "--since", "12-08-26"],
                       http=http) == 2
    assert http.requests == []


def test_the_source_issues_one_kind_of_request_and_holds_nothing_private():
    source = SCRIPT.read_text()
    code = source.split('"""', 2)[2]                      # the code, without the header
    assert len(re.findall(r"\bhttp\.\w+\(", code)) == 2   # http.get( once, http.close( once
    assert code.count("http.get(") == 1
    for verb in (".post(", ".put(", ".patch(", ".delete(", ".request(", ".create(", ".update("):
        assert verb not in code
    assert not re.search(r"[\w.+-]+@[\w-]+\.\w+", source), "no address of any person"
    assert "ESPO_API_KEY" not in code and "password" not in code.lower()
