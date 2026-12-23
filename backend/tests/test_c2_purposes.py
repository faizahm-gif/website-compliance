"""C2 with a scripted judge: what becomes of its answers, and of notices it can't judge."""

import pytest

from anupalan.judge import ModelUnavailable
from fixture_sites import serve_pages
from test_scans import finish, start

DATA = "We collect your name and phone number."
PURPOSE = "We use your phone number to send delivery updates."
NOTICE = f"<h1>Privacy policy</h1><p>{DATA}</p><p>{PURPOSE}</p>"
HOME = '<h1>Shop</h1><footer><a href="/p">Privacy</a></footer>'
FILLER = "".join(f"<p>Rug number {i} is woven by hand in Bhadohi from local wool. {'It lasts for many years. ' * 30}</p>" for i in range(30))


def c2(client, notice=NOTICE, home=HOME):
    """The outcome of C2, and the finding, check or reason itself, with the whole scan."""
    with serve_pages({"/": home, "/p": notice}) as site:
        scan = finish(client, start(client, site))
    assert scan["status"] == "complete", scan["log"]
    for outcome in ("findings", "passed", "notAssessed"):
        for item in scan[outcome]:
            if item["id"] == "c2":
                return item["reason"] if outcome == "notAssessed" else outcome, item, scan
    raise AssertionError("C2 has no outcome")


def says(data=None, purpose=None):
    """A judge that finds the given quotes in the passages, and nothing else."""

    def answer(question, passages):
        quote = data if "kind of personal data" in question else purpose
        found = quote and any(quote in passage for passage in passages)
        return {"verdict": "present", "quote": quote} if found else {"verdict": "absent"}

    return answer


def privacy_agent(scan):
    return next(agent for agent in scan["agents"] if agent["agent"] == "privacy")


def test_a_notice_that_says_both_passes(client, judge):
    judge.answer = says(DATA, PURPOSE)
    outcome, check, _ = c2(client)
    assert outcome == "passed" and check["clauseIds"] == ["dpdp-5-1", "dpdpr-3"]
    assert [evidence["marks"] for evidence in check["evidence"]] == [[DATA], [PURPOSE]]


@pytest.mark.parametrize(
    ("answer", "quote", "title"),
    [(says(data=DATA), DATA, "used for"), (says(purpose=PURPOSE), PURPOSE, "is collected")],
    ids=["no-purpose", "no-data"],
)
def test_a_partial_notice_is_a_finding_that_says_what_is_missing(client, judge, answer, quote, title):
    judge.answer = answer
    outcome, finding, _ = c2(client)
    assert outcome == "findings"
    assert (finding["severity"], finding["method"]) == ("high", "llm")
    assert finding["title"].endswith(title)
    said, unsaid = finding["evidence"]
    assert (said["kind"], said["url"], said["marks"]) == ("text", "/p", [quote]) and quote in said["excerpt"]
    assert (unsaid["kind"], unsaid["url"]) == ("absence", "/p")


def test_a_notice_that_says_neither_is_one_finding(client, judge):
    judge.answer = says()
    outcome, finding, _ = c2(client)
    assert outcome == "findings"
    assert [evidence["kind"] for evidence in finding["evidence"]] == ["absence", "absence"]


@pytest.mark.parametrize("quote", ["", "your name", "We collect your name and email address."], ids=["none", "too-short", "invented"])
def test_an_answer_without_a_real_quote_goes_to_review(client, judge, quote):
    judge.answer = lambda *_: {"verdict": "present", "quote": quote}
    assert c2(client)[0] == "unclear"


@pytest.mark.parametrize("verdict", ["partial", "unclear"])
def test_an_unsure_judge_sends_the_check_to_review(client, judge, verdict):
    judge.answer = lambda *_: {"verdict": verdict, "quote": DATA}
    assert c2(client)[0] == "unclear"


def test_a_quote_may_straighten_the_punctuation_of_the_page(client, judge):
    notice = "<h1>Privacy policy</h1><p>We don’t sell\n your <b>data</b> – ever.</p>"
    judge.answer = lambda question, _: (
        {"verdict": "present", "quote": "\"We don't sell your data - ever.\""} if "kind of" in question else {"verdict": "absent"}
    )
    outcome, finding, _ = c2(client, notice)
    assert outcome == "findings"
    assert finding["evidence"][0]["marks"] == ["We don’t sell your data – ever."]


def test_the_right_passage_of_a_long_notice_is_found(client, judge):
    judge.answer = says(DATA, PURPOSE)
    assert c2(client, f"<h1>Privacy policy</h1>{FILLER}<p>{DATA} {PURPOSE}</p>")[0] == "passed"


def test_a_notice_too_long_to_read_whole_is_not_a_finding(client, judge):
    judge.answer = says(data=DATA)
    outcome, _, scan = c2(client, f"<h1>Privacy policy</h1>{FILLER}<p>{DATA}</p>")
    assert outcome == "unclear"
    assert privacy_agent(scan)["status"] == "done"  # The model worked. It was the notice that was too long.


def test_without_a_notice_only_the_missing_notice_is_reported(client):
    outcome, _, scan = c2(client, home='<h1>Shop</h1><a href="/about">About</a>')
    assert outcome == "unreachable"
    assert [finding["id"] for finding in scan["findings"]] == ["c1"]


def test_a_notice_in_another_language_is_not_judged(client, judge):
    judge.answer = lambda *_: {"verdict": "absent"}
    outcome, _, scan = c2(client, "<h1>गोपनीयता नीति</h1><p>हम आपका नाम और फ़ोन नंबर एकत्र करते हैं।</p>")
    assert outcome == "language"
    assert {"c1", "c6"} == {check["id"] for check in scan["passed"]}
    assert {check["id"]: check["reason"] for check in scan["notAssessed"]} == dict.fromkeys(["c2", "c3", "c4", "c5"], "language")
    assert (scan["findings"], privacy_agent(scan)["status"]) == ([], "done")


def test_a_failing_model_leaves_the_other_results(client, judge):
    judge.answer = lambda *_: ModelUnavailable("offline")
    outcome, _, scan = c2(client)
    assert outcome == "model"
    assert {"c1", "c6"} == {check["id"] for check in scan["passed"]}
    agent = privacy_agent(scan)
    assert agent["status"] == "failed" and "language model" in agent["note"]


def test_a_policy_with_a_section_about_privacy_is_not_read_as_the_notice(client, judge):
    judge.answer = says(DATA, PURPOSE)
    home = '<h1>Shop</h1><a href="/p">Privacy</a> <a href="/rules">Acceptable use policy</a>'
    rules = f'<h1>Rules on privacy</h1><a href="#s">Invasion of privacy</a><p id="s">{DATA} {PURPOSE}</p>'
    with serve_pages({"/": home, "/p": "<h1>Privacy policy</h1><p>Your data matters.</p>", "/rules": rules}) as site:
        scan = finish(client, start(client, site))
    assert "/rules" in scan["pagesVisited"]
    assert "c2" in {finding["id"] for finding in scan["findings"]}


@pytest.mark.parametrize("quote", [DATA, "We never say what we collect."], ids=["real", "invented"])
def test_an_absent_answer_with_a_quote_contradicts_itself_and_goes_to_review(client, judge, quote):
    judge.answer = lambda *_: {"verdict": "absent", "quote": quote}
    assert c2(client)[0] == "unclear"


def test_a_quote_cut_from_a_denial_is_not_believed(client, judge):
    judge.answer = lambda *_: {"verdict": "present", "quote": "collect your name or phone number"}
    notice = "<h1>Privacy policy</h1><p>Read this. We do not collect your name or phone number from visitors.</p>"
    assert c2(client, notice)[0] == "unclear"


def test_a_finding_names_the_part_that_could_not_be_decided(client, judge):
    judge.answer = lambda question, _: {"verdict": "absent" if "kind of" in question else "unclear"}
    outcome, finding, _ = c2(client)
    assert outcome == "findings" and "could not tell whether it covers what the information is used for" in finding["explanation"]


@pytest.mark.parametrize(
    ("more", "reason"),
    [
        ('<a href="/full-privacy">Full privacy notice</a>', "unreachable"),
        ('<a href="/privacy/data">Data we collect</a>', "unclear"),
        ("<button>Read the full privacy notice</button>", "unclear"),
        ("<details><summary>More</summary><p>We collect your name and email address.</p></details>", "unclear"),
        ('<div style="display:none"><p>We collect your name and email address.</p></div>', "unclear"),
    ],
    ids=["broken-page", "other-page", "button", "details", "hidden"],
)
def test_nothing_is_called_missing_when_part_of_the_notice_was_not_read(client, judge, more, reason):
    judge.answer = says()
    pages = {
        "/": HOME,
        "/p": f"<h1>Privacy policy</h1><p>We care about your personal data and your trust in us.</p>{more}",
        "/full-privacy": (500, "<h1>Error</h1>"),
        "/privacy/data": "<h1>Data we collect</h1><p>Your name and your email address.</p>",
    }
    with serve_pages(pages) as site:
        scan = finish(client, start(client, site))
    assert [check["reason"] for check in scan["notAssessed"] if check["id"] == "c2"] == [reason]


HINDI = "हम आपका नाम और फ़ोन नंबर एकत्र करते हैं ताकि हम आपका ऑर्डर पहुंचा सकें।"
ROMAN_HINDI = "Hum aapka naam aur phone number lete hain taaki hum aapka order aap tak pahuncha saken."


ENGLISH = "<p>We care about your personal data and your trust in us.</p>" * 5
LANGUAGES = "English हिन्दी தமிழ் తెలుగు বাংলা मराठी ગુજરાતી ಕನ್ನಡ മലയാളം ਪੰਜਾਬੀ ଓଡ଼ିଆ"


@pytest.mark.parametrize("verdict", ["absent", "unclear"])
@pytest.mark.parametrize(
    "text",
    [
        f"<p>{ROMAN_HINDI}</p>",
        f"<ul>{'<li>Shop for rugs</li>' * 40}</ul><p>{HINDI}</p>",
        f"{ENGLISH}<p>आप भारतीय डेटा संरक्षण बोर्ड से शिकायत कर सकते हैं।</p>",
        f"{ENGLISH}<p>{'डेटा ' * 25}</p>",
        f"{ENGLISH}<p>Aap Data Protection Board se shikayat kar sakte hain, aur hum madad karenge.</p>",
        f"{'<p>हम आपका नाम लेते हैं</p>' * 8}<p>Sign up for our newsletter and get the best of our offers.</p>",
    ],
    ids=["roman-hindi", "hindi-under-an-english-menu", "one-hindi-line", "one-long-hindi-line", "one-roman-hindi-line", "one-english-line"],
)
def test_a_notice_partly_in_another_language_has_no_findings_but_c1_and_c6(client, judge, text, verdict):
    judge.answer = lambda *_: {"verdict": verdict}
    _, _, scan = c2(client, f"<h1>Privacy policy</h1>{text}")
    assert scan["findings"] == []
    assert {check["id"]: check["reason"] for check in scan["notAssessed"]} == dict.fromkeys(["c2", "c3", "c4", "c5"], "language")


def test_a_menu_of_languages_does_not_make_a_notice_foreign(client, judge):
    judge.answer = lambda *_: {"verdict": "absent"}
    menu = "".join(f"<li>{name}</li>" for name in LANGUAGES.split())
    for text in (f"<p>{LANGUAGES}</p>", f"<ul>{menu}</ul>"):
        assert c2(client, f"<h1>Privacy policy</h1>{text}{ENGLISH}")[0] == "findings"


def test_a_list_cut_between_passages_keeps_its_introduction(client, judge):
    seen = []
    judge.answer = lambda question, passages: seen.extend(passages) or {"verdict": "absent"}
    items = "".join(f"<li>Kind of data number {i}</li>" for i in range(30))
    filler = "Our rugs are woven by hand for you. " * 26
    c2(client, f"<h1>Privacy policy</h1><p>{filler}</p><p>We collect these kinds of your personal data:</p><ul>{items}</ul>")
    assert any("We collect these kinds" in p and "number 0" in p for p in seen)
