"""C3, C4 and C5: rights, complaints to the Board, and a contact, with a scripted judge."""

import pytest

from fixture_sites import serve_pages
from test_scans import finish, scan_site, start

START = "<h1>Privacy policy</h1><p>We collect your name to deliver your order, and we keep it safe for you.</p>"
WITHDRAW = "You can withdraw your consent by writing to us."
RIGHTS = "You can ask us to correct or erase your data by writing to us."
BOARD = "You can complain to the Data Protection Board of India on its website."
HOME = '<h1>Shop</h1><footer><a href="/p">Privacy</a></footer>'


def outcome(client, check_id, notice, home=HOME, **pages):
    """What became of a check, and the finding or check itself."""
    pages = {f"/{path}": page for path, page in pages.items()}
    with serve_pages({"/": home, "/p": START + notice} | pages) as site:
        scan = finish(client, start(client, site))
    assert scan["status"] == "complete", scan["log"]
    for kind in ("findings", "passed", "notAssessed"):
        for item in scan[kind]:
            if item["id"] == check_id:
                return item["reason"] if kind == "notAssessed" else kind, item
    raise AssertionError(f"{check_id} has no outcome")


def says(*quotes):
    """A judge that answers each question with the quote about its subject, and finds nothing else."""

    def answer(question, passages):
        subject = next((s for s in ("withdraw", "erase", "Board", "contact") if s in question), None)
        quote = next((q for q in quotes if subject and subject in q and any(q in p for p in passages)), None)
        return {"verdict": "present", "quote": quote} if quote else {"verdict": "absent"}

    return answer


def test_c3_passes_a_notice_that_explains_withdrawal_and_rights(client, judge):
    judge.answer = says(WITHDRAW, RIGHTS)
    kind, check = outcome(client, "c3", f"<p>{WITHDRAW}</p><p>{RIGHTS}</p>")
    assert kind == "passed" and [e["marks"] for e in check["evidence"]] == [[WITHDRAW], [RIGHTS]]


def test_c3_reports_what_is_missing(client, judge):
    judge.answer = says(RIGHTS)
    kind, finding = outcome(client, "c3", f"<p>{RIGHTS}</p>")
    assert kind == "findings"
    assert (finding["severity"], finding["method"]) == ("high", "llm")
    assert finding["clauseIds"] == ["dpdp-5-1", "dpdp-6-4", "dpdpr-3", "dpdpr-14-1"]
    assert finding["title"] == "The privacy notice doesn't say how to withdraw consent"


def test_c3_is_one_finding_when_both_are_missing(client, judge):
    judge.answer = says()
    kind, finding = outcome(client, "c3", "")
    assert kind == "findings" and finding["title"].endswith("withdraw consent or exercise rights")


def test_c3_does_not_believe_that_a_notice_is_silent_on_what_it_mentions(client, judge):
    judge.answer = says(RIGHTS)
    assert outcome(client, "c3", f"<p>{WITHDRAW}</p><p>{RIGHTS}</p>")[0] == "unclear"


@pytest.mark.parametrize("wording", ["You can take back your permission.", "You can cancel your consent."])
def test_c3_knows_other_words_for_withdrawing(client, judge, wording):
    judge.answer = says(RIGHTS)
    assert outcome(client, "c3", f"<p>{wording}</p><p>{RIGHTS}</p>")[0] == "unclear"


def test_c4_passes_a_notice_that_names_the_board(client, judge):
    judge.answer = says(BOARD)
    kind, check = outcome(client, "c4", f"<p>{BOARD}</p>")
    assert kind == "passed" and check["evidence"][0]["marks"] == [BOARD]


@pytest.mark.parametrize("notice", ["", "<p>You can complain to your supervisory authority. Our board of directors met.</p>"])
def test_c4_needs_no_model_when_the_board_is_never_named(client, judge, notice):
    judge.answer = lambda question, _: pytest.fail("asked the model") if "Board" in question else {"verdict": "unclear"}
    kind, finding = outcome(client, "c4", notice)
    assert kind == "findings"
    assert (finding["severity"], finding["method"], finding["clauseIds"]) == ("medium", "rule", ["dpdp-5-1", "dpdpr-3"])


@pytest.mark.parametrize(
    "notice",
    [
        "You can complain to the Data Protection Authority under the DPDP Act, 2023.",
        "You may file a complaint with the regulator set up under the Digital Personal Data Protection Act.",
    ],
)
def test_c4_goes_to_review_when_the_board_may_have_a_wrong_name(client, judge, notice):
    judge.answer = lambda *_: {"verdict": "present", "quote": notice}
    assert outcome(client, "c4", f"<p>{notice}</p>")[0] == "unclear"


def test_c4_needs_a_quote_that_names_the_board(client, judge):
    other = "You can complain to our own support team."
    judge.answer = lambda *_: {"verdict": "present", "quote": other}
    assert outcome(client, "c4", f"<p>{other}</p><p>The Data Protection Board exists.</p>")[0] == "unclear"


@pytest.mark.parametrize(
    "contact",
    [
        "Our Data Protection Officer, Asha Rao, answers on +91 98765 43210.",
        "Grievance Officer: Asha Rao, asha.rao@gmail.com",
        "Questions? Write to privacy.shop@gmail.com today.",
    ],
    ids=["officer-phone", "grievance-email", "mailbox"],
)
def test_c5_finds_a_contact_by_rule(client, judge, contact):
    judge.answer = lambda question, _: pytest.fail("asked the model") if "contact the site" in question else {"verdict": "unclear"}
    kind, check = outcome(client, "c5", f"<p>{contact}</p>")
    assert kind == "passed" and check["clauseIds"] == ["dpdp-8-9", "dpdpr-9"]
    assert check["evidence"][0]["marks"][0] in contact


def test_c5_finds_a_contact_on_another_page(client, judge):
    judge.answer = lambda *_: {"verdict": "unclear"}
    home = HOME + '<a href="/contact">Contact us</a>'
    page = "<h1>Contact</h1><p>Data Protection Officer: Asha Rao, 98765 43210</p>"
    kind, check = outcome(client, "c5", "", home, contact=page)
    assert kind == "passed" and check["evidence"][0]["url"] == "/contact"


def test_c5_asks_the_model_when_the_wording_is_not_enough(client, judge):
    quote = "For questions about your data, contact Asha at the address on your receipt."
    judge.answer = says(quote)
    assert outcome(client, "c5", f"<p>{quote}</p>")[0] == "passed"
    judge.answer = says()
    kind, finding = outcome(client, "c5", f"<p>{quote}</p>")
    assert kind == "findings" and (finding["severity"], finding["method"]) == ("medium", "llm")


@pytest.mark.parametrize(
    "contact",
    ["Data Protection Officer: Asha Rao, 12 MG Road, Bengaluru 560001", "WhatsApp us", "Write to privacy [at] shop [dot] in", ""],
)
def test_c5_is_never_a_finding_without_asking_the_model(client, judge, contact):
    judge.answer = lambda *_: {"verdict": "unclear"}
    assert outcome(client, "c5", f"<p>{contact}</p>")[0] == "unclear"


@pytest.mark.parametrize(
    ("home", "contact"),
    [
        (HOME + "<button>Contact us</button>", ""),
        (HOME + '<a href="/contact">Contact us</a>', (500, "<h1>Error</h1>")),
        (HOME + '<a href="/contact">Contact us</a>', "<h1>Contact</h1><p>Questions about privacy: help@gmail.com</p>"),
        (HOME + '<footer><a href="/contact">Grievance redressal</a></footer>', (500, "<h1>Error</h1>")),
        (HOME + '<a href="/contact">Contact us</a>', "<h1>Contact</h1><p>Data Protection Officer, 12 MG Road, Bengaluru</p>"),
    ],
    ids=["button", "broken-page", "privacy-contact", "broken-grievance-page", "postal-address"],
)
def test_c5_goes_to_review_when_another_page_may_have_the_contact(client, judge, home, contact):
    judge.answer = says()
    assert outcome(client, "c5", "", home, contact=contact)[0] == "unclear"


@pytest.mark.parametrize(
    "contact",
    [
        "We have no Data Protection Officer. Orders: asha.rao@gmail.com",
        "A Data Protection Officer is not required for us. Call sales on 98765 43210.",
        "Google's address is privacy@google.com.",
        "Data Protection Officer of Razorpay at 1800 123 4567",
        "The grievance officer of our payment partner can be called on +91 98765 43210.",
        "We are hiring a Privacy Officer. Send your CV to asha.rao@gmail.com",
        "Replies come from privacy-noreply@gmail.com",
        "Do not use privacy.shop@gmail.com, which is closed.",
    ],
)
def test_c5_does_not_take_any_address_for_a_contact(client, judge, contact):
    judge.answer = lambda *_: {"verdict": "unclear"}
    assert outcome(client, "c5", f"<p>{contact}</p>")[0] == "unclear"


def test_without_a_notice_none_of_the_three_is_a_finding(client):
    for check_id in ("c3", "c4", "c5"):
        assert outcome(client, check_id, "", home="<h1>Shop</h1><a href='/about'>About</a>")[0] == "unreachable"


def test_a_poor_site_has_a_finding_for_each_check(client, judge):
    judge.answer = lambda *_: {"verdict": "absent"}
    findings = {f["id"]: (f["severity"], f["method"]) for f in scan_site(client, "poor")["findings"]}
    assert findings == {
        "c2": ("high", "llm"),
        "c3": ("high", "llm"),
        "c4": ("medium", "rule"),
        "c5": ("medium", "llm"),
        "c6": ("high", "rule"),
    }
