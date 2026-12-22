"""C6 on the kinds of forms real sites have. A wrong finding is worse than "needs human review"."""

import pytest

from anupalan.forms import Choice, Field
from fixture_sites import serve_pages
from test_scans import finish, start

EMAIL = '<label>Email <input type="email" name="email"></label>'
OFFERS = "Send me offers on WhatsApp and email"


def box(text, attributes="", kind="checkbox"):
    return f'<label><input type="{kind}" name="choice" {attributes}> {text}</label>'


def form(*parts):
    return f'<form method="post" action="/submit">{"".join(parts)}<button>Send</button></form>'


def scan_pages(client, pages):
    if isinstance(pages, str):
        pages = {"/": "<h1>Shop</h1><a href='/about'>About</a>" + pages}
    with serve_pages(pages) as site:
        scan = finish(client, start(client, site))
    assert scan["status"] == "complete", scan["log"]
    assert not [r for r in site.requests if r.path == "/submit" or r.method != "GET"]
    return scan


def c6(client, pages):
    """The outcome of C6, and the check, finding or reason itself."""
    scan = scan_pages(client, pages)
    for outcome in ("findings", "passed", "notAssessed"):
        for item in scan[outcome]:
            if item["id"] == "c6":
                return item["reason"] if outcome == "notAssessed" else outcome, item
    raise AssertionError("C6 has no outcome")


def test_a_pre_ticked_consent_box_is_a_cited_high_severity_finding(client):
    outcome, finding = c6(client, form(EMAIL, box(OFFERS, "checked")))
    assert outcome == "findings"
    assert (finding["severity"], finding["method"], finding["clauseIds"]) == ("high", "rule", ["dpdp-6-1"])
    [evidence] = finding["evidence"]
    assert (evidence["kind"], evidence["url"], evidence["count"]) == ("element", "/", 1)
    assert evidence["selector"] == 'input[name="choice"]'
    assert "checked" in evidence["snippet"] and OFFERS in evidence["snippet"]


@pytest.mark.parametrize(
    "page",
    [
        form(EMAIL, box("I consent to the use of my personal data", "checked")),
        form(EMAIL, box("Subscribe to our newsletter"), "<script>document.querySelector('[name=choice]').checked = true</script>"),
        form(EMAIL, f'<div role="switch" aria-checked="true" tabindex="0">{OFFERS}</div>'),
        form(EMAIL, f'<input type="checkbox" id="c" checked style="display: none"><label for="c">{OFFERS}</label>'),
        form(EMAIL, box("Yes, send me the newsletter", "checked", "radio"), box("No", "", "radio")),
        f"<div>{EMAIL}{box(OFFERS, 'checked')}</div>",
        form('<input name="phone" placeholder="Mobile number">', box(OFFERS, "checked")),
    ],
    ids=["data-use", "ticked-by-script", "switch", "styled-box", "radio", "no-form-element", "phone-placeholder"],
)
def test_pre_ticked_consent_is_found(client, page):
    assert c6(client, page)[0] == "findings"


@pytest.mark.parametrize(
    "consent",
    [
        box("I agree to the Terms of Use and to receive promotional emails"),
        "<p>By signing up, you agree to our <a href='/t'>Terms</a> and to receive marketing emails.</p>",
    ],
    ids=["box", "sentence"],
)
def test_terms_bundled_with_marketing_are_a_finding(client, consent):
    outcome, finding = c6(client, form(EMAIL, consent))
    assert outcome == "findings"
    assert "terms" in finding["evidence"][0]["snippet"].lower()


@pytest.mark.parametrize(
    "parts",
    [
        [EMAIL, box(OFFERS)],
        [EMAIL, box("Remember me", "checked")],
        [EMAIL, box("Billing address is the same as delivery address", "checked")],
        [EMAIL, box("Do not send me offers", "checked")],
        [EMAIL, box("I agree to the use of my email address to send me offers, as the privacy policy describes")],
        [EMAIL, box("I agree to the Terms of Use"), box(OFFERS)],
        [EMAIL],
    ],
    ids=["unticked", "remember-me", "same-address", "opt-out", "one-purpose", "separate", "no-consent-box"],
)
def test_clean_forms_pass(client, parts):
    outcome, check = c6(client, form(*parts))
    assert outcome == "passed"
    assert "found" not in check["title"]


@pytest.mark.parametrize(
    ("parts", "reason"),
    [
        ([EMAIL, box("I agree to the Terms and Privacy Policy")], "unclear"),
        ([EMAIL, box("I agree to the Terms of Use", "checked")], "unclear"),
        ([EMAIL, box("Send me order updates by SMS", "checked")], "unclear"),
        ([EMAIL, box("Marketing", "checked", "radio"), box("Sales", "", "radio")], "unclear"),
        ([EMAIL, box("I agree to the Terms. We will never send you promotional emails")], "unclear"),
        ([EMAIL, box("Send me offers. I agree to receive them, terms and conditions apply")], "unclear"),
        ([EMAIL, '<input type="checkbox" checked>'], "unclear"),
        ([EMAIL, box("मुझे ऑफ़र भेजें", "checked")], "language"),
    ],
    ids=["terms-and-privacy", "ticked-terms", "order-updates", "department", "promise", "terms-apply", "no-label", "hindi"],
)
def test_what_cannot_be_decided_goes_to_review(client, parts, reason):
    assert c6(client, form(*parts))[0] == reason


def test_a_hidden_form_goes_to_review(client):
    page = f'<div style="display: none">{form(EMAIL, box(OFFERS, "checked"))}</div>'
    assert c6(client, page)[0] == "unclear"


@pytest.mark.parametrize(
    "page",
    ["", '<form><input type="search" name="q" placeholder="Search by name or phone"></form>', form(box(OFFERS, "checked"))],
    ids=["none", "search", "no-personal-data"],
)
def test_no_personal_data_form_passes_with_a_title_that_says_so(client, page):
    title = "No form that collects personal data was found on the pages visited"
    scan = scan_pages(client, page)
    assert title in [check["title"] for check in scan["passed"]]
    assert f"{title}: passed" in [line["text"] for line in scan["log"]]


def test_pages_likely_to_have_a_form_are_visited_before_other_footer_pages(client):
    footer = "".join(f'<a href="/c{i}">Rugs {i}</a>' for i in range(12))
    pages = {"/": f'<h1>Shop</h1><nav><a href="/join">Sign up</a></nav><footer>{footer}</footer>'}
    pages |= {f"/c{i}": "<h1>Rugs</h1>" for i in range(12)} | {"/join": form(EMAIL, box(OFFERS, "checked"))}
    outcome, finding = c6(client, pages)
    assert outcome == "findings" and finding["evidence"][0]["url"] == "/join"


def test_a_form_repeated_on_every_page_is_reported_once(client):
    page = '<h1>Shop</h1><footer><a href="/about">About</a></footer>' + form(EMAIL, box(OFFERS, "checked"))
    assert len(c6(client, {"/": page, "/about": page})[1]["evidence"]) == 1


def test_forms_on_an_unreachable_site_are_not_assessed(client):
    assert c6(client, {"/": (500, form(EMAIL, box(OFFERS, "checked")))})[0] == "unreachable"


@pytest.mark.parametrize(
    ("ticked", "text", "expected"),
    [
        (True, "Get exclusive offers", "pre-ticked"),
        (True, "I agree to the privacy policy", "pre-ticked"),
        (True, "Yes, I have a promotion code", None),
        (True, "Keep me signed in", None),
        (True, "I do not want to receive offers", None),
        (True, "I want a quote for promotional products", "unclear"),
        (True, "Uncheck this box if you do not want to receive offers", "unclear"),
        (True, "I don't want to miss out on offers, sign me up", "unclear"),
        (True, "Allow my data to be shared with partners", "unclear"),
        (True, "I am over 18 and accept the terms", "unclear"),
        (False, "I agree with T&C and consent to promotional SMS", "bundled"),
        (False, "I accept the Terms & Conditions and Privacy Policy and agree to receive offers", "bundled"),
        (False, "I agree to receive offers by email and accept the terms", "bundled"),
        (False, "I agree to the terms and conditions of the newsletter competition", "unclear"),
        (False, "I agree to receive newsletters under the terms of the privacy policy", "unclear"),
        (False, "Get offers. Conditions apply", "unclear"),
        (False, "I agree to the terms of the promotion", None),
    ],
)
def test_consent_wordings(ticked, text, expected):
    """Wordings are many and quick to judge, so these go straight to the rule instead of through a scan."""
    assert Choice(selector="", html="", text=text, ticked=ticked, shown=True).judge() == expected


@pytest.mark.parametrize(
    ("name", "label", "expected"),
    [
        ("firstName", "", True),
        ("PANNumber", "", True),
        ("contact_no", "", True),
        ("", "Name *", True),
        ("customer_name", "Enter Name", True),
        ("companyName", "Company name", False),
        ("username", "Username", False),
        ("coupon", "Name your price", False),
    ],
)
def test_personal_fields(name, label, expected):
    assert Field(type="text", autocomplete="", name=name, label=label, shown=True).is_personal is expected
