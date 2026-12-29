"""The public Resources page (#158, task 9; RS7, RS18): asked through its own
addresses, with the central system beside it."""

from __future__ import annotations

import json
import logging
import re

import httpx
import pytest

from resources import public, service
from tests.test_central_resources import CLIENT, UNKNOWN, VIDEO, _clear, run  # noqa: F401 — a fixture
from tests.test_resources_app import Chapter
from reporting import store as link_store_mod

PATH = public.PATH
JSON = {"accept": "application/json"}


@pytest.fixture
def ch(monkeypatch):
    for limit in (public.SEARCHES, public.VIEWS, public.OPENS, public.DAY):
        limit.forget()
    public.LIBRARY.forget()
    c = Chapter(monkeypatch, RESOURCES_PUBLIC_PAGE="true", APP_BASE_URL="https://apps.example.org",
                ORGANIZATION_WEBSITE_URL="https://www.example.org", CHAPTER_EMAIL="hello@example.org")
    c.http.follow_redirects = False
    yield c
    link_store_mod.use(None)
    public.LIBRARY.forget()


def get(ch, path="", status=200, **headers):
    r = ch.http.get(PATH + path, headers=headers)
    assert r.status_code == status, r.text
    return r


def press(ch, i, role="", headers=JSON):
    return ch.http.post(f"{PATH}{i}/open" + (f"?role={role}" if role else ""), headers=headers)


def everything(ch):
    """One resource of every audience, state and owner; the two a visitor may see first."""
    ours = ch.resource("Ours for all", audience="public", listed=True)
    network = ch.resource("The network's for all", owner="central", audience="public", listed=True)
    hidden = [ch.resource(f"Hidden {a} {o} {n}", audience=a, owner=o, listed=n) for a in ("members", "clients")
              for o in ("here", "central") for n in (True, False)]
    hidden += [ch.resource("Hidden not listed", audience="public"), ch.resource("Hidden central", owner="central", audience="public"),
               ch.resource("Hidden next door", owner="there", audience="public", listed=True),
               ch.resource("Hidden draft", audience="public", status="draft", listed=True),
               ch.resource("Hidden retired", audience="public", status="retired", listed=True)]
    return [ours, network], hidden


# --- the switches ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("off", ["RESOURCES", "RESOURCES_PUBLIC_PAGE", "version"])
def test_off_every_address_answers_404(ch, off):
    i = ch.resource("Plan", audience="public", listed=True)
    get(ch)
    if off == "version":
        run(ch.link_row.save(central_api_version="1.6"))
        public.LIBRARY.forget()
    else:
        ch.switch(off, "false")
    ch.sent.clear()
    assert ch.http.get(PATH).status_code == ch.http.get(PATH + i).status_code == press(ch, i).status_code == 404
    assert off == "version" or ch.http.get(PATH.rstrip("/")).status_code == 404
    assert ch.sent == []


def test_the_page_is_off_by_default():
    from core.config import Settings

    assert Settings.model_fields["resources_public_page"].default is False


def test_the_address_without_its_slash_keeps_the_search(ch):
    assert ch.http.get("/resources/public?q=loan").headers["location"] == PATH + "?q=loan"


# --- who sees what ----------------------------------------------------------------------------------------


def test_only_listed_public_resources_are_on_the_page_or_found(ch):
    seen, hidden = everything(ch)
    for where in ("", "?q=Hidden", "?q=plan", "?category=Planning"):
        assert "Hidden" not in re.sub(r'value="[^"]*"', "", get(ch, where).text), where
    html = get(ch).text
    assert re.findall(PATH + r"([0-9a-f-]{36})", html) == seen and "2 resources" in html


def test_a_guessed_address_answers_as_an_unknown_one_and_asks_nobody(ch):
    _, hidden = everything(ch)
    get(ch)
    ch.sent.clear()
    unknown = get(ch, UNKNOWN, 404).text
    assert "There is no such resource" in unknown and "noindex" in unknown
    for i in [*hidden, "x", CLIENT["linkHash"]]:
        assert get(ch, i, 404).text == unknown
        r = press(ch, i)
        assert (r.status_code, r.json()) == (404, {"detail": service.NOT_FOUND})
        assert press(ch, i, headers={}).text == unknown
    assert ch.sent == []


def test_taken_off_the_list_it_is_gone_although_the_list_is_held(ch):
    i = ch.resource("Plan", audience="public", listed=True)
    get(ch)
    run(ch.store.set_listed(ch.ids["here"], i, False, {}))
    r = press(ch, i)
    assert (r.status_code, r.json()["detail"]) == (404, service.NOT_FOUND)
    assert "Plan</a>" not in get(ch).text, "the refusal makes the list be read again"


# --- a file is asked for at the press -----------------------------------------------------------------------


def test_no_page_carries_the_address_of_a_file(ch):
    film = "https://films.example.org/watch/42"
    ids = [ch.resource("Plan", audience="public", listed=True), ch.resource("Film", audience="public", listed=True, kind=VIDEO),
           ch.resource("On a site", audience="public", listed=True, url=film)]
    for html in [get(ch).text, *(get(ch, i).text for i in ids)]:
        assert film not in html and ch.files.bucket not in html and "X-Amz" not in html
        assert "<a" not in "".join(re.findall(r'[^>]*/open"', html)), "an opening is never a link a search engine follows"
    link = press(ch, ids[0]).json()["link"]
    assert ch.get(link["secretUrl"]).status_code == 200
    assert press(ch, ids[1]).json()["link"]["play"] is True and press(ch, ids[2]).json()["link"]["secretUrl"] == film
    assert ch.http.get(f"{PATH}{ids[0]}/open").status_code in (404, 405)


def test_without_scripts_the_browser_is_sent_to_the_file_or_told_why_not(ch):
    i = ch.resource("Plan", audience="public", listed=True)
    r = press(ch, i, headers={"accept": "text/html"})
    assert r.status_code == 303 and ch.get(r.headers["location"]).status_code == 200
    assert "no-store" in r.headers["cache-control"]
    r = press(ch, i, "transcript", headers={"accept": "text/html"})
    assert r.status_code == 409 and service.NO_TRANSCRIPT in r.text and "Download</button>" in r.text


# --- a visit is a count -----------------------------------------------------------------------------------


def test_a_visit_is_counted_and_names_nobody(ch):
    i = ch.resource("Plan", audience="public", listed=True)
    who = {"x-forwarded-for": "203.0.113.9", "user-agent": "Ann's own browser", "referer": "https://ann.example.org/",
           "cookie": "name=Ann"}
    r = [get(ch, "?q=plan", **who), get(ch, i, **who), press(ch, i, headers={**who, **JSON})]
    assert all("set-cookie" not in x.headers for x in r)
    rows = ch.rows("access")
    assert [(a["action"], a["resource_id"], a["person_kind"]) for a in rows] == [("view", i, "public"), ("download", i, "public")]
    assert all(a["person_id"] == a["engagement_id"] == a["link_id"] == "" for a in rows)
    assert {json.dumps(b["person"]) for _, b in ch.sent} == {'{"kind": "public"}'}
    kept = json.dumps([rows, ch.sent, list(public.VIEWS._by), list(public.OPENS._by)], default=str)
    assert not any(w in kept for w in ("203.0.113", "Ann", "ann.example"))


def test_every_visit_counts_and_a_search_engine_does_not(ch):
    i = ch.resource("Plan", audience="public", listed=True)
    for _ in range(3):
        get(ch, i)
    for agent in ("Mozilla/5.0 (compatible; Googlebot/2.1)", "bingbot/2.0", "facebookexternalhit/1.1"):
        assert "Summary 1" in get(ch, i, **{"user-agent": agent}).text
    get(ch, i, **{"sec-purpose": "prefetch"})
    assert len(ch.rows("access")) == 3


def test_the_web_log_keeps_neither_the_address_nor_the_words():
    def line(path):
        r = logging.LogRecord("uvicorn.access", 20, "", 0, '%s - "%s %s HTTP/%s" %d', ("203.0.113.9:5", "GET", path, "1.1", 200), None)
        assert all(f.filter(r) for f in logging.getLogger("uvicorn.access").filters)
        return r.getMessage()
    assert line(PATH + "?q=my+divorce") == f'- - "GET {PATH} HTTP/1.1" 200'
    assert "203.0.113.9" in line("/webinars/")


# --- the central system is asked little ----------------------------------------------------------------------


def test_the_list_is_held_as_long_as_the_setting_says(ch, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(public.time, "monotonic", lambda: clock[0])
    ch.switch("RESOURCES_PUBLIC_CACHE_SECONDS", "90")
    asked = lambda: len([p for p, _ in ch.sent if p.endswith("/resources")])  # noqa: E731
    for at, n in ((0, 1), (89, 1), (91, 2)):
        clock[0] = 1000 + at
        get(ch)
        assert asked() == n, at
    ch.switch("RESOURCES_PUBLIC_CACHE_SECONDS", "0")
    clock[0] = 3000
    get(ch), get(ch)
    assert asked() == 3, "a crowd within one second asks once"
    clock[0] += 1.1
    get(ch)
    assert asked() == 4


def test_searches_beyond_the_limit_answer_from_the_list(ch):
    ch.resource("Plan", audience="public", listed=True)
    n = public.SEARCHES.each
    for k in range(n + 5):
        assert "Plan</a>" in get(ch, f"?q=plan&x={k}").text   # the same words ask once
        get(ch, f"?q=word{k}")
    assert len([1 for _, b in ch.sent if "words" in b]) == n
    assert "Plan</a>" in get(ch, "?q=pla").text, "the words the list shows still answer"


def test_views_beyond_the_limit_are_shown_and_not_asked_for(ch):
    i = ch.resource("Plan", audience="public", listed=True)
    for _ in range(public.VIEWS.each + 5):
        assert "Summary 1" in get(ch, i).text
    assert len(ch.rows("access")) == public.VIEWS.each
    get(ch, i, **{"x-forwarded-for": "198.51.100.7"})
    assert len(ch.rows("access")) == public.VIEWS.each + 1, "another visitor's still count"


def test_one_visitor_and_everybody_can_open_only_so_much(ch):
    i = ch.resource("Plan", audience="public", listed=True)
    for _ in range(public.OPENS.each):
        assert press(ch, i).status_code == 200
    r = press(ch, i)
    assert r.status_code == 429 and "Wait 10 minutes" in r.json()["detail"]
    r = press(ch, i, headers={})
    assert r.status_code == 429 and "Wait 10 minutes" in r.text and "Download</button>" in r.text
    k = 0
    while k < public.OPENS.everybody and press(
            ch, i, headers={**JSON, "x-forwarded-for": f"198.51.100.{k % 250}"}).status_code == 200:
        k += 1
    assert public.OPENS.each + k == public.OPENS.everybody == len(ch.rows("access"))


def test_a_day_gives_links_to_so_many_bytes(ch, monkeypatch):
    i = ch.resource("Plan", audience="public", listed=True)   # 100 bytes
    monkeypatch.setattr(public, "DAY", public.Limit(0, 0, 250, 86400))
    assert [press(ch, i).status_code for _ in range(4)] == [200, 200, 429, 429]
    assert "tomorrow" in press(ch, i).json()["detail"] and len(ch.rows("access")) == 2


def test_a_limit_lets_go_when_its_time_has_passed(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(public.time, "monotonic", lambda: clock[0])
    x = public.Limit(2, 10, 3, 100)
    assert [x.wait("a") for _ in range(3)] == [(0, False), (0, False), (10, False)]
    assert x.wait("b") == (0, False) and x.wait("c") == (100, True)
    clock[0] = 10
    assert x.wait("a") == (90, True)
    clock[0] = 100
    assert x.wait("a") == (0, False)


# --- the central system is down --------------------------------------------------------------------------------


def _off(request):
    raise httpx.ConnectError("no route", request=request)


@pytest.mark.parametrize("fault", [_off, lambda r: httpx.Response(502, text="<html>bad gateway"),
                                   lambda r: httpx.Response(401, json={"detail": "The chapter's token is not known."}),
                                   lambda r: httpx.Response(403, json={"detail": "This chapter is suspended."})])
def test_down_it_says_so_with_the_websites_menu(ch, fault):
    i = ch.resource("Plan", audience="public", listed=True)
    get(ch)
    ch.down = fault
    r = press(ch, i)
    assert (r.status_code, r.json()["detail"]) == (503, public.DOWN)
    assert "unavailable for the moment" in get(ch, i, 503).text
    public.LIBRARY.forget()
    ch.sent.clear()
    for _ in range(5):
        r = get(ch, "", 503)
    html = r.text
    assert "Resources are unavailable for the moment" in html and "Try again" in html and "hello@example.org" in html
    assert 'href="https://www.example.org/about/"' in html and r.headers["retry-after"]
    assert not any(w in html for w in ("chapter's token", "suspended", "central system", "gateway"))
    assert len(ch.sent) == 1, "a system that is down is left alone for a while"


# --- the page itself -----------------------------------------------------------------------------------------------


def test_it_wears_the_websites_menu_with_its_own_entry_marked(ch):
    i = ch.resource("Plan", audience="public", listed=True)
    for html in (get(ch).text, get(ch, i).text, get(ch, UNKNOWN, 404).text):
        assert re.findall(r'<a[^>]*aria-current="page"[^>]*>([^<]*)', html) == ["Resources"]
    ch.switch("ORGANIZATION_SITE_NAV", "Home|/,Library|https://apps.example.org/resources/public/")
    assert re.findall(r'<a[^>]*aria-current="page"[^>]*>([^<]*)', get(ch).text) == ["Library"]
    assert ch.http.get(PATH + "site.css").status_code == ch.http.get(PATH + "assets/public.js").status_code == 200


def test_it_reads_whole_without_scripts_and_names_itself_to_a_search_engine(ch):
    i = ch.resource("Plan", audience="public", listed=True, versions=2, description="How to plan.\n\nSlowly.")
    run(ch.store.rate(i, {"chapter_id": "c", "person_kind": "member", "person_id": "u", "engagement_id": ""}, 4))
    html = get(ch, "?q=plan&category=Planning").text
    assert f'rel="canonical" href="https://apps.example.org{PATH}"' in html and html.count("<h1") == 1
    assert "4.0 of 5 stars, 1 rating<" in html and '<option value="Planning" selected>' in html
    one = get(ch, i).text
    assert f'rel="canonical" href="https://apps.example.org{PATH}{i}"' in one and one.count("<h1") == 1
    assert "<title>Plan — " in one and 'name="description" content="How to plan. Slowly."' in one
    assert "Summary 2" in one and "Change 1" in one and "Version 2, Dec 3, 2026" in one
    assert "/rate" not in one and "noindex" not in one


def test_whatever_a_resource_says_is_text(ch):
    bad = '<img src=x onerror=alert(1)>" [[body]] {{org}} [[nothing]]'
    i = ch.resource(bad, audience="public", listed=True, description=bad)
    for html in (get(ch).text, get(ch, i).text, get(ch, "?q=" + '"><script>x').text):
        assert "<img src=x" not in html and "<script>x" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;&quot; [[body]] {{org}} [[nothing]]" in get(ch, i).text


def test_a_search_finds_what_is_inside_and_puts_the_best_first(ch):
    a = ch.resource("Aaa", audience="public", listed=True, description="A plan")
    b = ch.resource("Bbb", audience="public", listed=True)
    first = [b, a]

    async def found(settings, endpoint, body=None, **ids):
        return {"resources": [{"id": x} for x in [UNKNOWN, *first]]}
    get(ch)
    ch.mp.setattr(public, "_ask", found)
    assert re.findall(PATH + r"([0-9a-f-]{36})", get(ch, "?q=nowhere").text) == first
    assert "2 resources" in get(ch, "?category=No+such").text


def test_the_webinars_pages_still_mark_their_own_entry():
    from core.config import Settings
    from events.pages import _nav_html

    marked = re.findall(r'aria-current="page">([^<]*)', _nav_html(Settings(_env_file=None)))
    assert marked == ["Webinars"]
