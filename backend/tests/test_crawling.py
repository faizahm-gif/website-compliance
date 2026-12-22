"""How the crawler behaves towards other people's sites, seen from the fixture sites' request logs."""

import re
import time

import pytest
from fastapi.testclient import TestClient

from anupalan.api import create_app
from anupalan.settings import Settings
from conftest import FakeJudge
from fixture_sites import serve_hanging_site, serve_pages, serve_site
from test_scans import finish, scan_site, start

NOTICE = "<h1>Privacy policy</h1><p>We collect your name to deliver your order.</p>"
HOME = '<h1>Shop</h1><footer><a href="/privacy">Privacy</a> <a href="/about">About</a></footer>'


def robots(rules):
    return {"/robots.txt": f"User-agent: *\n{rules}"}


def scan(client, pages):
    with serve_pages(pages) as site:
        return finish(client, start(client, site)), [request.path for request in site.requests]


def reasons(scan):
    return {c["id"]: c["reason"] for c in scan["notAssessed"]}


def test_a_site_that_disallows_crawling_is_left_alone(client):
    result, paths = scan(client, {"/": HOME, "/privacy": NOTICE} | robots("Disallow: /"))
    assert paths == ["/robots.txt"]
    assert (result["status"], result["findings"], result["pagesVisited"]) == ("complete", [], [])
    assert reasons(result)["c1"] == "robots"


def test_a_disallowed_notice_is_not_opened_or_reported_missing(client):
    result, paths = scan(client, {"/": HOME, "/privacy": NOTICE, "/about": HOME} | robots("Disallow: /priv*"))
    assert "/privacy" not in paths and "/about" in paths
    assert result["findings"] == [] and reasons(result)["c1"] == "robots"


def test_rules_for_other_crawlers_do_not_apply(client):
    rules = "User-agent: OtherBot\nDisallow: /\n\nUser-agent: AnupalanBot\nAllow: /\n"
    result, _ = scan(client, {"/": HOME, "/privacy": NOTICE, "/robots.txt": rules})
    assert "c1" in {c["id"] for c in result["passed"]}


def test_a_failing_robots_file_stops_the_crawl(client):
    result, paths = scan(client, {"/": HOME, "/robots.txt": (503, "busy")})
    assert paths == ["/robots.txt"]
    assert reasons(result)["c1"] == "unreachable"


def test_a_robots_file_with_a_byte_order_mark_is_obeyed(client):
    _, paths = scan(client, {"/": HOME, "/robots.txt": "\ufeffUser-agent: *\nDisallow: /"})
    assert paths == ["/robots.txt"]


def test_a_redirect_into_a_disallowed_page_is_not_followed(client):
    pages = {"/": HOME, "/privacy": (302, "/secret/p"), "/secret/p": NOTICE, "/about": "<h1>About</h1>"}
    result, paths = scan(client, pages | robots("Disallow: /secret"))
    assert "/secret/p" not in paths and "/about" in paths
    assert reasons(result)["c1"] == "robots"


def test_a_redirect_to_a_host_with_a_failing_robots_file_is_not_followed(client):
    with serve_pages({"/": "<h1>Shop</h1><a href='/x'>x</a>", "/robots.txt": (503, "busy")}) as www:
        result, _ = scan(client, {"/": (302, www + "/")})
        assert [request.path for request in www.requests] == ["/robots.txt"]
    assert result["findings"] == [] and reasons(result)["c1"] == "unreachable"


def test_a_page_that_hangs_the_browser_does_not_hold_up_the_scan(database_url):
    settings = Settings(allowed_local_hosts=frozenset({"127.0.0.1"}), delay_seconds=0, visit_timeout_seconds=4)
    trap = '<a href="/x" id="x">x</a><script>Object.defineProperty(x, "title", {get() { while (true); }})</script>'
    with serve_pages({"/": trap}) as site, TestClient(create_app(database_url, settings, FakeJudge())) as client:
        assert reasons(finish(client, start(client, site)))["c1"] == "unreachable"


def test_at_most_ten_pages_are_visited(client):
    links = "".join(f'<a href="/p{i}">Page {i}</a>' for i in range(30))
    pages = {"/": f"<h1>Shop</h1><footer>{links}</footer>"} | {f"/p{i}": "<h1>Page</h1>" for i in range(30)}
    result, paths = scan(client, pages)
    assert len(result["pagesVisited"]) == 10
    assert len([p for p in paths if p == "/" or re.fullmatch(r"/p\d+", p)]) == 10


def test_the_crawler_names_itself_on_every_request(client):
    with serve_pages({"/": HOME, "/privacy": NOTICE, "/about": HOME}) as site:
        finish(client, start(client, site))
    assert {"/robots.txt", "/", "/privacy"} <= {request.path for request in site.requests}
    assert all("AnupalanBot/0.1" in request.user_agent for request in site.requests)


@pytest.mark.parametrize(("rules", "delay"), [("Allow: /", 1), ("Crawl-delay: 2", 2)])
def test_pages_are_spaced_out_by_default(database_url, rules, delay):
    settings = Settings(allowed_local_hosts=frozenset({"127.0.0.1"}))
    with serve_pages({"/": HOME, "/privacy": NOTICE, "/about": HOME} | robots(rules)) as site:
        with TestClient(create_app(database_url, settings, FakeJudge())) as client:
            finish(client, start(client, site))
    times = [request.at for request in site.requests if request.path in ("/robots.txt", "/", "/privacy", "/about")]
    assert len(times) == 4
    assert all(later - earlier >= delay for earlier, later in zip(times, times[1:]))


@pytest.mark.parametrize("route", ["redirect", "link", "image", "script"])
def test_private_addresses_cannot_be_reached_through_a_public_site(database_url, route):
    settings = Settings(allowed_local_hosts=frozenset({"127.0.0.1"}), delay_seconds=0)
    with serve_pages({"/privacy": NOTICE, "/": NOTICE}) as private:
        private_url = private.replace("127.0.0.1", "localhost")  # Not on the allowed list.
        pages = {
            "redirect": {"/": (302, private_url + "/")},
            "link": {"/": f'<h1>Shop</h1><a href="{private_url}/privacy">Privacy</a>'},
            "image": {"/": f'<h1>Shop</h1><img src="{private_url}/a.png"><a href="/x">x</a>'},
            "script": {"/": f'<h1>Shop</h1><a href="/x">x</a><script>fetch("{private_url}/", {{mode: "no-cors"}})</script>'},
        }[route]
        with serve_pages(pages) as site, TestClient(create_app(database_url, settings, FakeJudge())) as client:
            result = finish(client, start(client, site))
        assert private.requests == []
    assert result["status"] == "complete" and "c1" not in {c["id"] for c in result["passed"]}


def test_other_companies_are_not_visited(client):
    """Notices list suppliers' policies, and adverts can have "privacy" in their address."""
    with serve_pages({"/privacy": NOTICE, "/privacy-ad": NOTICE}) as other:
        advert = f'<a href="{other}/privacy-ad">Try our widgets</a>'
        notice = NOTICE + f'<p>Payments: <a href="{other}/privacy">Stripe privacy policy</a></p>'
        result, _ = scan(client, {"/": HOME + advert, "/privacy": notice, "/about": "<h1>About</h1>"})
        assert other.requests == []
    assert result["pagesVisited"] == ["/", "/privacy", "/about"]
    assert "c1" in {c["id"] for c in result["passed"]}


def test_cookies_and_requests_are_recorded_without_findings(client):
    page = HOME + '<script>document.cookie = "visitor=1"; fetch("/track")</script>'
    result, _ = scan(client, {"/": page, "/privacy": NOTICE, "/about": "<h1>About</h1>"})
    [crawler] = [a for a in result["agents"] if a["agent"] == "crawler"]
    assert re.fullmatch(r"3 pages, 1 cookie, \d+ requests", crawler["note"])
    assert {finding["area"] for finding in result["findings"]} <= {"privacy"}


def test_only_a_few_scans_run_at_once(database_url):
    settings = Settings(allowed_local_hosts=frozenset({"127.0.0.1"}), max_running_scans=1)
    with serve_hanging_site() as (first, requested), serve_site("compliant") as second:
        with TestClient(create_app(database_url, settings, FakeJudge())) as client:
            start(client, first)
            assert requested.wait(20)
            waiting = start(client, second)
            deadline = time.monotonic() + 5
            while "note" not in (crawler := client.get(f"/api/scans/{waiting}").json()["agents"][0]):
                assert time.monotonic() < deadline
                time.sleep(0.05)
            assert crawler == {"agent": "crawler", "status": "queued", "note": "Waiting for another scan to finish"}
            assert second.requests == []
