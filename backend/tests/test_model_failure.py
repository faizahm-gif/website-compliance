"""The real connection to Ollama, against a stand-in server. When it misbehaves, the rule results have to survive."""

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from anupalan.api import create_app
from conftest import LOCAL
from fixture_sites import serve_hanging_site, serve_pages
from test_scans import finish, start

# The form breaks C6, and the notice never names the Board, which breaks C4. Neither needs the model.
HOME = """<h1>Shop</h1><form><input type="email" name="email">
<label><input type="checkbox" checked> I agree to receive marketing emails</label></form><a href="/p">Privacy</a>"""
NOTICE = "<h1>Privacy policy</h1><p>We collect your name to deliver your order.</p>"
DATA = "We collect your name to deliver your order."


def scan_with(database_url, ollama_url, timeout=20):
    settings = replace(LOCAL, ollama_url=ollama_url, judge_timeout_seconds=timeout)
    with serve_pages({"/": HOME, "/p": NOTICE}) as site, TestClient(create_app(database_url, settings)) as client:
        return finish(client, start(client, site))


def assert_only_rules_decided(scan):
    assert scan["status"] == "complete"
    assert [check["id"] for check in scan["passed"]] == ["c1"]
    assert {finding["id"]: finding["method"] for finding in scan["findings"]} == {"c4": "rule", "c6": "rule"}
    assert {check["id"]: check["reason"] for check in scan["notAssessed"]} == dict.fromkeys(["c2", "c3", "c5"], "model")
    [agent] = [agent for agent in scan["agents"] if agent["agent"] == "privacy"]
    assert agent["status"] == "failed" and "language model" in agent["note"]


def reply(content):
    return json.dumps({"message": {"content": content}})


@pytest.mark.parametrize(
    "response",
    [
        (404, '{"error": "model not found"}'),
        (500, "crashed"),
        "<html>Not Ollama</html>",
        "[]",
        '{"message": null}',
        reply("I think the notice is fine."),
        reply('{"reason": "It names nothing at all.", "quote": "", "verdict": "maybe"}'),
        reply('{"verdict": "present"}'),
    ],
    ids=["no-model", "crash", "not-ollama", "list", "null", "prose", "unknown-verdict", "missing-fields"],
)
def test_the_rules_still_decide_when_the_model_answers_badly(database_url, response):
    with serve_pages({"/api/chat": response}) as ollama:
        assert_only_rules_decided(scan_with(database_url, ollama))


def test_the_rules_still_decide_when_ollama_is_not_running(database_url):
    with serve_pages({}) as ollama:
        pass  # Stopped again, so nothing answers at this address.
    assert_only_rules_decided(scan_with(database_url, ollama))


def test_a_model_that_hangs_is_waited_for_only_twice(database_url):
    with serve_hanging_site() as (ollama, _):
        scan = scan_with(database_url, ollama, timeout=5)
        assert len(ollama.requests) == 2  # Three checks need it.
    assert_only_rules_decided(scan)


def test_a_failed_answer_does_not_stop_the_other_checks_from_asking(database_url):
    with serve_pages({"/api/chat": (500, "crashed")}) as ollama:
        scan_with(database_url, ollama)
        assert len(ollama.requests) == 3


def test_a_working_model_decides_through_the_real_connection(database_url):
    good = {"reason": "The notice says so clearly.", "quote": DATA, "verdict": "present"}
    with serve_pages({"/api/chat": reply(json.dumps(good))}) as ollama:
        scan = scan_with(database_url, ollama)
    assert {"c2", "c3", "c5"} <= {check["id"] for check in scan["passed"]}


def test_a_missing_search_model_is_a_model_failure(client, monkeypatch):
    def missing(_):
        raise OSError("not downloaded")

    monkeypatch.setattr("anupalan.policy.embed_passages", missing)
    long = NOTICE + "".join(f"<p>Rug number {i} is made by hand for you. {'It is the best of our rugs. ' * 30}</p>" for i in range(8))
    with serve_pages({"/": HOME, "/p": long}) as site:
        assert_only_rules_decided(finish(client, start(client, site)))
