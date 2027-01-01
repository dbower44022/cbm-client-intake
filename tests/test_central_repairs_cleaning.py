"""The copy of a report that Claude may read (#170, ruling DR6;
``central/repairs/cleaning.py``). Every person and company here is invented."""

from __future__ import annotations

import json
import time

import pytest

from central.repairs import cleaning
from central.repairs.cleaning import Cleaner

#: A person's own words -> what may never be left, and what should be.
AWKWARD = {
    "a name and a company in a sentence": (
        'I opened Client Management and pressed Save on a session for Jane Doe of Summit Bakery. It said "Failed to fetch".',
        ("Jane", "Doe", "Summit", "Bakery"), ("Client Management", "pressed Save", '"Failed to fetch"')),
    "a first name that begins the sentence": ("Margaret called me yesterday.", ("Margaret",), ("called me yesterday",)),
    "a name of several parts": ("Yesterday Priya Raghunathan-Smith and Mr. van der Berg left. Dr. J. Q. Adams too.",
                                ("Priya", "Raghu", "Smith", "Berg", "van der", "Adams", "J."), ("Yesterday", "left")),
    "a name with accents": ("When I click Assign for María José Carreño Quiñones, nothing happens.",
                            ("María", "José", "Carre", "Quiñ"), ("When I click Assign for", "nothing happens")),
    "a name in small letters": ("jane doe cannot save her session", ("jane", "doe"), ("cannot save her session",)),
    "a company in small letters": ("client xylotech llc gets a 403", ("xylotech", "llc"), ("gets a 403",)),
    "a name all in capitals": ("JANE DOE CANNOT SAVE THE SESSION", ("JANE", "DOE"), ("CANNOT SAVE THE SESSION",)),
    "names that are ordinary words": ("Green Valley Farms can't be opened. Will Smith told me. Mark told me. I asked Bill.",
                                      ("Green", "Valley", "Farms", "Will", "Smith", "Mark", "Bill"), ("can't be opened",)),
    "a company with a sign in it": ("Notes for O'Brien & Sons LLC were lost.", ("Brien", "Sons", "LLC"), ("were lost",)),
    "a name owned": ("Jane's session is gone", ("Jane",), ("session is gone",)),
    "a number with dots": ("Call 216.555.0123 now", ("216", "0123"), ("now",)),
    "a number with spaces in odd places": ("her number is 216 555 01 23 or (216)555-0199, or 2 1 6 5 5 5 0 1 2 3",
                                           ("216", "555", "01 23", "0199", "2 1 6"), ("her number is",)),
    "a number over three lines": ("216\n555\n0123", ("216", "555", "0123"), ()),
    "a short number": ("Call 555-0123", ("555", "0123"), ("Call",)),
    "a number in words": ("two one six five five five zero one two three", ("five", "zero"), ()),
    "a number in wide letters": ("２１６－５５５－０１２３", ("216", "２１６", "0123"), ()),
    "a number with hidden characters": ("216\u200b555\u200b0123", ("555", "0123"), ()),
    "numbers of a person": ("ssn 123-45-6789, born 3/4/61 and 12/23/1961", ("6789", "3/4/61", "1961"), ("born",)),
    "a number from abroad": ("+44 20 7946 0958", ("7946", "0958"), ()),
    "an email address": ("Her email is margaret.o'neil@green-valley.example.", ("margaret", "neil", "valley"), ("Her email is",)),
    "email addresses in disguise": ("jane at example dot com; jane (at) example.org; jane @ example.com; jane_doe@x",
                                    ("jane", "example", "doe"), ()),
    "a company's website": ("see www.summitbakery.com and summitbakery.net/about", ("summit",), ("see", "and")),
    "an address": ("They live at 45 W. Euclid Ave, Apt 3B, Lakewood, OH 44107-1234. PO Box 12.",
                   ("45", "Euclid", "3B", "Lakewood", "44107", "Box 12"), ("They live at",)),
    "an address in small letters": ("at 1234 main st suite 200, cleveland oh 44113 it fails",
                                    ("1234", "main", "200", "cleveland", "44113"), ("it fails",)),
    "a table from a spreadsheet": ("Look:\nName\tPhone\nJane Doe\t216-555-0123\nBob Ray\t330 555 0100\nAll fail.",
                                   ("Jane", "Ray", "216", "330", "\t"), ("Look:", "All fail.", "[pasted table, withheld]")),
    "a table with commas": ("The list:\nDoe, Jane, 12\nRay, Bob, 14\nthat is all.", ("Doe", "Jane", "Ray", "Bob"),
                            ("The list:", "that is all.", "[pasted table, withheld]")),
    "a table with bars": ("| Name | Visits |\n| jane | 1 |", ("jane", "Name"), ("[pasted table, withheld]",)),
    "a record pasted line by line": ("Name: jane doe\nPhone: none\nExpected: the session is saved",
                                     ("jane", "doe", "none"), ("Name: [value]", "Expected: the session is saved")),
    "pasted data": ('{"name":"jane","phone":"216"} came back', ("jane", "216"), ("[pasted data, withheld]",)),
    "a password": ("My password is hunter2 and the password is wrong", ("hunter2",), ("the password is wrong",)),
    "money": ("The grant was $12,500 or 40k dollars", ("12,500", "40k"), ()),
    "a record's id": ("Record 65a1b2c3d4e5f6a7b fails", ("65a1b2",), ("fails",)),
    "an address of the application": (
        "https://apps.example.org/api/sessions/65a1b2c3d4e5f6a7b/notes?q=jane+doe failed",
        ("apps.example", "65a1", "jane", "doe"), ("/api/sessions/[id]/notes?q=[value]", "failed")),
}


@pytest.mark.parametrize("text, never, still", AWKWARD.values(), ids=list(AWKWARD))
def test_awkward_text_loses_what_it_must_and_keeps_the_rest(text, never, still):
    c = Cleaner()
    out = c.prose(text, "What happened?")
    for word in never:
        assert word not in out, out
    for word in still:
        assert word in out, out
    assert c.said() and all(x["where"] == "What happened?" and x["count"] > 0 for x in c.said())


@pytest.mark.parametrize("text", [
    "TypeError: Cannot read properties of undefined (reading 'name')",
    "Unexpected token '<', \"<!DOCTYPE \"... is not valid JSON",
    "On v0.525.1 the grid shows 12 rows and the API answers 500. CEngagement has no CSession.",
    "Max size should not exceed 200. Use offset and limit.",
    "The Partner Management page says Not found. I clicked Save, then Close, on Monday at 2:30 PM.",
])
def test_what_a_defect_is_found_by_stays(text):
    c = Cleaner()
    assert c.prose(text, "x") == text and c.said() == []


def test_a_value_on_the_page_is_taken_out_of_the_sentences_too():
    """In small letters no list knows it; the page gives it away."""
    text = "the notes of brightwater collective vanish when zanele opens them"
    assert Cleaner().prose(text, "x") == text
    out = Cleaner(["Brightwater Collective", "Zanele Mbeki"]).prose(text, "x")
    assert "brightwater" not in out and "zanele" not in out and "the notes of" in out
    # An ordinary word that is also a value on the page stays a word.
    assert Cleaner(["Active", "open", "Client Management"]).prose("It is active and open", "x") == "It is active and open"


def test_the_screens_own_words_stay_and_a_clients_name_there_does_not():
    c = Cleaner()
    assert c.label("Client Administration Team", "x") == "Client Administration Team"
    assert c.label("Edit Jane Doe", "x") == "Edit [withheld]"
    assert "alley" not in c.label("Green valley", "x") and "summit" not in c.label("open summit bakery", "x")


def test_what_was_sent_and_received_keeps_its_field_names_and_no_value():
    c = Cleaner()
    sent = {"name": "Jane Doe", "phone": "2165550123", "hours": 3, "done": False, "gone": None, "note": "",
            "list": [{"id": "65a1b2c3"}] * 5, "Jane Doe": 1, "detail": "Jane Doe is not assigned"}
    out = json.loads(c.body(json.dumps(sent), "What the page sent"))
    assert out["name"] == "[text, 8 characters]" and out["phone"].startswith("[number") and out["hours"] == "[number, 1 character]"
    assert out["done"] is False and out["gone"] is None and out["note"] == ""
    assert len(out["list"]) == 4 and out["list"][-1] == "[and 2 more]"
    assert out["detail"] == "[possible name] is not assigned" and "[name]" in out
    assert "Jane" not in json.dumps(out) and "65a1" not in json.dumps(out)


def test_what_cannot_be_read_as_whole_data_is_withheld_and_said():
    for text in ('{"name":"Jane Doe","phone":"21', "name=Jane+Doe&phone=2165550123", "<html>Jane</html>"):
        c = Cleaner()
        assert c.body(text, "What the page sent") == "[withheld]"
        (held,) = c.withheld
        assert held["what"] == "What the page sent" and "not whole data" in held["why"]


REPORT = {
    "id": "r1", "reference": "AB12CD34", "kind": "problem", "status": "new", "title": "Cannot save Jane Doe's session",
    "trying": "Save the session of summit bakery", "happened": "It said: Not saved. Call me on 216.555.0123",
    "expected": "It saves", "summary": "", "urgency": "stops", "has_screenshot": True, "chapter_id": "c1",
    "reporter_user_id": "u-zora", "reporter_user_name": "zora.quill", "reporter_name": "Zora Quill",
    "reporter_email": "zora.quill@example.org", "filed_at": None, "received_at": None,
    "context": {
        "app": "Client Management", "page": "/mentorsessions/?record=65a1b2c3d4e5f6a7b&tab=sessions", "recordId": "65a1b2c3d4e5f6a7b",
        "version": "0.525.1", "releaseTag": "v0.525.1", "browser": "Mozilla/5.0 (X11; Linux x86_64) Chrome/141.0.7390.54",
        "state": {"tab": "Sessions", "dialog": "Edit Summit Bakery", "selected": "Summit Bakery", "searches": ["jane"],
                  "fields": [{"label": "Session notes", "value": "she will divorce in May"}, {"label": "Jane Doe", "value": "Yes"}]},
        "access": {"teams": ["Mentor Team"], "isAdmin": False, "training": False},
        "actions": [{"what": "Clicked", "detail": "Summit Bakery", "page": "/mentorsessions/"}],
        "console": [{"level": "error", "message": "TypeError: x is undefined for Jane Doe"}],
        "failures": [{"kind": "http", "method": "POST", "url": "/api/sessions/65a1b2c3d4e5f6a7b", "status": 500,
                      "message": "Jane Doe is not assigned"}],
        "requests": [], "form": {"name": "Edit Jane Doe", "changed": ["Session notes"], "messages": ["Not saved for Jane Doe"]},
        "bodies": [{"url": "/api/sessions/65a1b2c3d4e5f6a7b", "method": "POST", "status": 500,
                    "sent": '{"notes":"she will divorce in May","client":"Summit Bakery"}', "received": '{"detail":"Not saved"}'}]}}
EVENTS = [{"kind": "message", "side": "support", "text": "Was it Jane Doe's?", "details": {"question": True}, "at": ""},
          {"kind": "message", "side": "reporter", "text": "yes, zora here, summit bakery", "details": {}, "at": ""},
          {"kind": "note", "side": "staff", "text": "SECRETNOTE", "details": {}, "at": ""}]


def test_a_cleaned_report_carries_no_screenshot_person_or_value_and_says_what_was_removed():
    out = cleaning.cleaned(REPORT, EVENTS, "Lakeside Mentors")
    text = json.dumps(out, ensure_ascii=False).lower()
    for gone in ("jane", "doe", "summit", "bakery", "zora", "quill", "216", "65a1b2", "divorce", "secretnote", "@", "image/"):
        assert gone not in text, gone
    assert out["full"] is False and "reporter" not in out and "screenshot" not in out
    # What finds a defect is still there.
    assert (out["app"], out["version"], out["access"]["teams"]) == ("Client Management", "0.525.1", ["Mentor Team"])
    assert out["page"] == "/mentorsessions/?record=[value]&tab=sessions"
    assert out["failures"][0]["url"] == "/api/sessions/[id]" and out["failures"][0]["status"] == 500
    assert out["bodies"][0]["received"] == '{"detail": "Not saved"}' and "Not saved" in out["happened"]
    assert out["state"]["fields"][0] == {"label": "Session notes", "value": "[text, 23 characters]"}
    assert "typeerror" in out["console"][0]["message"].lower() and len(out["conversation"]) == 2
    held = {x["what"] for x in out["withheld"]}
    assert {"The screenshot", "The selected row", "What was searched for", "The support team's internal notes"} <= held
    assert {"where": "What happened?", "what": "a telephone number", "count": 1} in out["removed"]
    assert {x["where"] for x in out["removed"]} >= {"The title", "What the page sent", "The conversation"}


def test_another_report_is_cleaned_the_same_way():
    out = cleaning.other({**REPORT, "summary": "Saving fails for Jane Doe"})
    assert "Jane" not in json.dumps(out) and "zora" not in json.dumps(out)
    assert out["summary"] == "Saving fails for [possible name]" or "[value from the page]" in out["summary"]


@pytest.mark.parametrize("piece", ["a ", "1 ", "12 aa ", "a-", "a.b.", "at dot ", "Jane ", "a", "@ ", "one ", '"', "a:b\n", "/a-", "1-", "a, "],
                         ids=lambda p: repr(p))
def test_no_text_can_hold_the_server_up(piece):
    started = time.perf_counter()
    Cleaner(["x" + str(i) for i in range(50)]).prose(piece * (8000 // len(piece)), "x")
    assert time.perf_counter() - started < 3


def test_a_reports_own_placeholder_characters_are_not_read_as_replacements():
    assert Cleaner().prose("\ue000 and \U000f0000 stay out", "x") == "and  stay out"
