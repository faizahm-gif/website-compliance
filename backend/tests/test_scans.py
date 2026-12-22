"""Scans through the HTTP API, against fixture sites served locally."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from anupalan.api import create_app
from anupalan.settings import Settings
from conftest import FakeJudge
from fixture_sites import serve_hanging_site, serve_redirect, serve_site

DPDP = ["dpdp-act-2023", "dpdp-rules-2025"]


def start(client, url):
    response = client.post("/api/scans", json={"url": url, "lawIds": DPDP})
    assert response.status_code == 202, response.text
    return response.json()["id"]


def finish(client, scan_id):
    deadline = time.monotonic() + 90  # Several browsers at once can be slow to start.
    while time.monotonic() < deadline:
        scan = client.get(f"/api/scans/{scan_id}").json()
        if scan["status"] != "running":
            return scan
        time.sleep(0.05)
    raise AssertionError(f"Scan still running: {scan['log']}")


def scan_site(client, name):
    with serve_site(name) as url:
        return finish(client, start(client, url))


def test_a_reachable_privacy_notice_passes(client):
    scan = scan_site(client, "compliant")
    assert scan["status"] == "complete"
    assert scan["findings"] == []
    assert [(c["id"], c["clauseIds"]) for c in scan["passed"]] == [("c1", ["dpdp-5-1"]), ("c6", ["dpdp-6-1"]), ("c2", ["dpdp-5-1", "dpdpr-3"]), ("c3", ["dpdp-5-1", "dpdp-6-4", "dpdpr-3", "dpdpr-14-1"]), ("c4", ["dpdp-5-1", "dpdpr-3"]), ("c5", ["dpdp-8-9", "dpdpr-9"])]
    assert scan["pagesVisited"] == ["/", "/legal/privacy", "/about"]
    assert scan["finishedAt"] >= scan["startedAt"]


def test_a_missing_privacy_notice_is_a_cited_high_severity_finding(client):
    scan = scan_site(client, "no-notice")
    [finding] = scan["findings"]
    assert (finding["id"], finding["severity"], finding["method"]) == ("c1", "high", "rule")
    assert [e["kind"] for e in finding["evidence"]] == ["absence"]
    stored = {c["id"] for law in client.get("/api/laws").json() for c in law["clauses"]}
    assert finding["clauseIds"] == ["dpdp-5-1"] and set(finding["clauseIds"]) <= stored
    assert "c1" not in {c["id"] for c in scan["passed"]}


def test_a_notice_link_to_a_missing_page_is_a_finding_that_names_the_page(client):
    [finding] = scan_site(client, "broken-notice")["findings"]
    assert finding["id"] == "c1"
    assert "/privacy" in finding["evidence"][0]["searched"]
    assert "404" in finding["evidence"][0]["searched"]


def test_pages_built_by_javascript_are_rendered_before_reading(client):
    scan = scan_site(client, "js-notice")
    assert "c1" not in {finding["id"] for finding in scan["findings"]}
    assert "c1" in {c["id"] for c in scan["passed"]}


def test_a_site_that_redirects_to_another_host_is_crawled_there(client):
    with serve_site("compliant") as www, serve_redirect(www) as bare:
        scan = finish(client, start(client, bare))
    assert scan["pagesVisited"] == ["/", "/legal/privacy", "/about"]


def test_areas_v1_does_not_check_are_skipped(client):
    agents = {a["agent"]: a["status"] for a in scan_site(client, "compliant")["agents"]}
    assert agents == {
        "crawler": "done",
        "privacy": "done",
        "cookies": "skipped",
        "accessibility": "skipped",
        "ecommerce": "skipped",
        "report": "done",
    }


def test_an_unreachable_site_needs_review_and_is_not_called_clean(client):
    with serve_site("compliant") as url:
        pass  # Stopped again, so nothing answers at this address.
    scan = finish(client, start(client, url))
    assert (scan["status"], scan["findings"], scan["passed"]) == ("complete", [], [])
    assert [(c["id"], c["reason"]) for c in scan["notAssessed"]] == [(check, "unreachable") for check in ("c1", "c6", "c2", "c3", "c4", "c5")]
    [privacy] = [a for a in scan["agents"] if a["agent"] == "privacy"]
    assert privacy["note"] == "0 potential issues, 6 to review"


def test_empty_optional_fields_are_left_out(client):
    with serve_hanging_site() as (url, _):
        assert "finishedAt" not in client.get(f"/api/scans/{start(client, url)}").json()


def test_a_scan_interrupted_by_a_restart_is_marked_failed(database_url):
    settings = Settings(allowed_local_hosts=frozenset({"127.0.0.1"}))
    with serve_hanging_site() as (url, requested):
        with TestClient(create_app(database_url, settings, FakeJudge())) as client:
            scan_id = start(client, url)
            assert requested.wait(20)
            assert client.get(f"/api/scans/{scan_id}").json()["status"] == "running"
        with TestClient(create_app(database_url, settings, FakeJudge())) as client:
            scan = client.get(f"/api/scans/{scan_id}").json()
    assert scan["status"] == "failed"
    assert "running" not in {a["status"] for a in scan["agents"]}


def test_progress_is_streamed_until_the_scan_ends(client):
    with serve_site("compliant") as url:
        scan_id = start(client, url)
        response = client.get(f"/api/scans/{scan_id}/events")
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(e.removeprefix("data: ")) for e in response.text.split("\n\n") if e.startswith("data: ")]
    assert len(events) > 1
    assert {e["status"] for e in events[:-1]} == {"running"}
    assert events[-1] == client.get(f"/api/scans/{scan_id}").json()
    assert events[-1]["status"] == "complete"


def test_the_stream_of_a_finished_scan_sends_it_once(client):
    scan = scan_site(client, "compliant")
    assert client.get(f"/api/scans/{scan['id']}/events").text.startswith("data: ")
    assert client.get(f"/api/scans/{scan['id']}/events").text.count("\n\ndata: ") == 0


def test_an_unknown_scan_is_not_found(client):
    assert client.get("/api/scans/nope/events").status_code == 404
    assert client.get("/api/scans/nope").status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"url": "https://example.com", "lawIds": ["gdpr"]},
        {"url": "https://example.com", "lawIds": [*DPDP, "gdpr"]},
        {"url": "https://example.com", "lawIds": []},
        {"url": "not an address", "lawIds": DPDP},
        {"url": "ftp://example.com", "lawIds": DPDP},
        {"url": "https://user:secret@example.com", "lawIds": DPDP},
    ],
)
def test_invalid_requests_are_rejected(client, body):
    assert client.post("/api/scans", json=body).status_code == 422


def test_local_addresses_are_refused_unless_a_setting_allows_them(database_url):
    with serve_site("compliant") as url, TestClient(create_app(database_url, judge=FakeJudge())) as client:
        for local in (url, "http://localhost", "http://10.0.0.1", "http://169.254.169.254", "http://[::1]"):
            assert client.post("/api/scans", json={"url": local, "lawIds": DPDP}).status_code == 422, local
