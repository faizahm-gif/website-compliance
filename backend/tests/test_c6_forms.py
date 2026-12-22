"""C6 on the kinds of forms real sites have. A wrong finding is worse than "needs human review"."""

import pytest

from anupalan.forms import Choice, Field, leads_to_form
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
        form('<label>Name of the student <input name="s1"></label>', box(OFFERS, "checked")),
        f'<form id="f">{EMAIL}</form>{box(OFFERS, """checked form="f" """)}',
    ],
    ids=["data-use", "ticked-by-script", "switch", "styled-box", "radio", "no-form-element", "phone-placeholder", "student-name", "form-attribute"],
)
def test_pre_ticked_consent_is_found(client, page):
    assert c6(client, page)[0] == "findings"


@pytest.mark.parametrize(
    "consent",
    [
        box("I agree to the Terms of Use and to receive promotional emails"),
        "<p>By signing up, you agree to our <a href='/t'>Terms</a> and to receive marketing emails.</p>",
        "<p>Signing up on Shop.in means you agree to our Terms and to receive marketing emails.</p>",
        "</form><p>By signing up, you agree to our Terms and to receive marketing emails.</p><form>",
    ],
    ids=["box", "sentence", "site-name", "beside-the-form"],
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
        ([EMAIL, "<fieldset><legend>Offers and newsletters?</legend>", box("Yes", "checked", "radio"), "</fieldset>"], "unclear"),
        ([EMAIL, "<select><option>Yes, send me offers</option><option>No</option></select>"], "unclear"),
        ([EMAIL, "</form>", box(OFFERS, "checked")], "unclear"),
        ([EMAIL, box("मुझे ऑफ़र भेजें", "checked")], "language"),
        (['<label>ईमेल <input type="email"></label>', "<p>साइन अप करके आप हमारी शर्तों से सहमत हैं</p>"], "language"),
    ],
    ids=["terms-and-privacy", "ticked-terms", "order-updates", "department", "promise", "terms-apply", "no-label", "legend", "select", "outside-the-form", "hindi", "hindi-sentence"],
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


def test_many_form_links_leave_room_for_pages_that_lead_to_the_notice(client):
    agents = "".join(f'<a href="/contact/{i}">Contact us</a>' for i in range(10))
    pages = {f"/contact/{i}": form(EMAIL) for i in range(10)}
    pages |= {"/": f'<h1>Homes</h1>{agents}<footer><a href="/about">About</a></footer>', "/about": '<a href="/p">Privacy</a>'}
    pages["/p"] = "<h1>Privacy policy</h1><p>We collect your name and email.</p>"
    assert "c1" in {check["id"] for check in scan_pages(client, pages)["passed"]}


def test_links_that_may_change_something_are_not_followed(client):
    links = {"/cart?add=5": "Checkout", "/enquiry/send": "Enquiry", "/lenses": "Contact lenses", "/logout": "Sign in again"}
    page = "<h1>Shop</h1>" + "".join(f'<a href="{url}">{text}</a>' for url, text in links.items())
    assert scan_pages(client, page)["pagesVisited"] == ["/"]


@pytest.mark.parametrize("submit", ["document.forms[0].submit()", "document.querySelector('button').click()"])
def test_a_form_the_page_submits_by_itself_is_stopped(client, submit):
    # `scan_pages` checks that nothing was submitted.
    page = form(EMAIL, box(OFFERS, "checked")) + f"<script>onload = () => setTimeout(() => {submit}, 50)</script>"
    assert c6(client, page)[0] == "findings"


def test_a_form_page_that_cannot_be_read_leaves_the_check_open(client):
    home = '<h1>Shop</h1><a href="/join">Sign up</a>'
    assert c6(client, {"/": home, "/join": (500, "Error")})[0] == "unreachable"
    assert c6(client, {"/": home, "/join": form(EMAIL), "/robots.txt": "User-agent: *\nDisallow: /join"})[0] == "robots"


def test_a_form_embedded_from_a_form_service_goes_to_review(client):
    page = '<iframe src="https://docs.google.com/forms/d/x/viewform" width="400" height="300"></iframe>'
    assert c6(client, page)[0] == "unclear"


def test_field_names_that_hide_browser_functions_do_not_stop_the_scan(client):
    fields = "".join(f'<input name="{name}">' for name in ("tagName", "getAttribute", "matches", "closest", "innerText", "id"))
    assert c6(client, form(EMAIL, fields) + form(EMAIL, box(OFFERS, "checked")))[0] == "findings"


def test_every_kind_of_problem_has_evidence(client):
    ticked = "".join(box(f"Send me offers by {way}", "checked") for way in ("email", "SMS", "WhatsApp", "email and SMS", "SMS and email", "SMS or email"))
    _, finding = c6(client, form(EMAIL, ticked, box("I agree to the Terms and to receive promotional emails")))
    assert len(finding["evidence"]) == 5 and "2 more" in finding["explanation"]
    assert any("Terms" in evidence["snippet"] for evidence in finding["evidence"])
    assert finding["evidence"][0]["count"] == 7


def test_a_form_repeated_on_every_page_is_reported_once(client):
    page = '<h1>Shop</h1><footer><a href="/about">About</a></footer>' + form(EMAIL, box(OFFERS, "checked"))
    assert len(c6(client, {"/": page, "/about": page})[1]["evidence"]) == 1


def test_forms_on_an_unreachable_site_are_not_assessed(client):
    assert c6(client, {"/": (500, form(EMAIL, box(OFFERS, "checked")))})[0] == "unreachable"


@pytest.mark.parametrize(
    ("ticked", "text", "expected"),
    [
        (True, "Yes! Email me exclusive offers and deals", "pre-ticked"),
        (True, "Get exclusive offers", "unclear"),
        (True, "Get offers at checkout", "unclear"),
        (True, "Add me to your mailing list", "unclear"),
        (False, "By continuing, you accept our terms. Get our newsletter by subscribing below", "unclear"),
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
        (False, "By subscribing to our newsletter, you agree to our Terms of Service and Privacy Policy", "unclear"),
        (False, "By signing up to receive our newsletter, you agree to our Terms", "unclear"),
        (False, "I agree to the Terms and Conditions for the newsletter", "unclear"),
        (False, "By signing up you agree to our Terms, and you can opt in to newsletters later in settings", "unclear"),
        (False, "I agree to the Terms and authorise ABC Bank and its partners to call, SMS or WhatsApp me", "unclear"),
        (False, "I agree to the Terms, Privacy Policy and Cookie Policy", "unclear"),
        (False, "I agree to the Terms, Cookie Policy and to receive marketing emails", "bundled"),
        (False, "Tick this box if you do not want to receive offers", "unclear"),
        (True, "I agree to marketing cookies and to receive newsletters", "pre-ticked"),
        (True, "Allow analytics cookies", None),
        (True, "I would prefer not to receive offers", None),
        (True, "Unsubscribe me, I no longer want newsletters", None),
        (True, "No, send me order updates only, no offers", None),
        (True, "Get instant discount with bank offers", "unclear"),
        (True, "Yes, add shipping protection (offers cover up to 5,000 rupees)", "unclear"),
        (True, "I confirm my details are correct and agree to pay the consultation fee", "unclear"),
        (True, "I want to know about current offers", "unclear"),
        (True, "Subscribe to our weekly newsletter", "pre-ticked"),
        (True, "Keep me updated about new products and offers", "pre-ticked"),
    ],
)
def test_consent_wordings(ticked, text, expected):
    """Wordings are many and quick to judge, so these go straight to the rule instead of through a scan."""
    assert Choice(kind="checkbox", selector="", count=1, html="", text=text, group="", ticked=ticked, shown=True).assess() == expected


@pytest.mark.parametrize(
    ("name", "label", "expected"),
    [
        ("firstName", "", True),
        ("PANNumber", "", True),
        ("contact_no", "", True),
        ("", "Name *", True),
        ("customer_name", "Enter Name", True),
        ("", "Father's Name", True),
        ("", "Mob. No.", True),
        ("", "Patient Name", True),
        ("companyName", "Company name", False),
        ("username", "Username", False),
        ("coupon", "Name your price", False),
    ],
)
def test_personal_fields(name, label, expected):
    assert Field(type="text", autocomplete="", name=name, label=label, shown=True).is_personal is expected


def test_links_to_forms_are_told_from_links_that_act():
    assert leads_to_form("Register", "https://x.in/address/register")
    assert not leads_to_form("Register", "https://x.in/add/register")
